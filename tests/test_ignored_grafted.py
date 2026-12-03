"""Files git ignores, grafted all the same when the scion declares them.

A scion lists them in ``scion/.scion/.scion.ignored.grafted``: one path per
line, relative to its ``scion/``, jokers in the last segment only. Only files
and links are released, never a directory; everything else git ignores stays
out, as before. Without the file, nothing changes.
"""

from __future__ import annotations

import os
from pathlib import Path

from support import make_fixture, oracle, run
from test_ignored import IgnoredCase

DECLARATION = "scion/.scion/.scion.ignored.grafted"


class DeclaredCase(IgnoredCase):
    """``beta`` -- ``scion/tools/`` at its root -- declares; its clone excludes ``*.json``."""

    declared = ""

    def seed_add(self, seed=None) -> None:  # the declaration is committed before cloning
        if self.declared:
            beta = self.fx.repos / "beta"
            (beta / DECLARATION).parent.mkdir(parents=True, exist_ok=True)
            (beta / DECLARATION).write_text(self.declared)
            make_fixture.commit_all(beta, "declaration")
        super().seed_add(seed)

    def put(self, clone: Path, *names: str) -> None:
        for name in names:
            path = clone / "scion" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"{name}\n")

    def linked(self, relative: str) -> bool:
        return (self.trunk / relative).is_symlink()

    def present(self, relative: str) -> bool:
        return os.path.lexists(self.trunk / relative)


def declared(text: str):
    """Class decorator: the declaration ``beta`` commits."""
    def wrap(cls):
        cls.declared = text
        return cls
    return wrap


class TestWithoutDeclaration(DeclaredCase):
    """As before 0.6.4.0: every ignored path stays out."""

    def setUp(self):
        super().setUp()
        self.exclude(self.beta, "*.json", "cfg/")

    def test_ignored_files_stay_out(self):
        self.put(self.beta, "tools/poste.json", "tools/cfg/poste.json")
        code, _, err = self.graft()
        self.assertEqual(code, 0, err)
        self.assertFalse(self.present("tools/poste.json"))
        self.assertFalse(self.present("tools/cfg"))
        self.assertEqual(self.real_paths(), oracle())

    def test_empty_directory_of_the_clone_still_kept_by_graft_scion(self):
        """As before 0.6.4.0: without a declaration, _prune is unchanged."""
        (self.beta / "scion/tools/vide").mkdir()
        (self.beta / "scion/tools/vide/run.log").write_text("log\n")
        self.graft()
        (self.beta / "scion/tools/vide/run.log").unlink()
        self.exclude(self.beta, "run.log")
        code, _, err = run("graft", "--scion", "beta@tools::bin", cwd=self.rootstock)
        self.assertEqual(code, 0, err)
        self.assertTrue((self.trunk / "tools/vide").is_dir())

    def test_purge_with_ignored_files_only(self):
        self.put(self.beta, "tools/poste.json")
        self.graft()
        code, _, err = run("graft-remove", "--purge", "beta@tools::bin", cwd=self.rootstock)
        self.assertEqual(code, 0, err)
        self.assertFalse(self.beta.exists())


@declared("# fichiers de poste\n"
          "tools/poste.json\n"
          "tools/cfg/poste.json   # dans un répertoire ignoré\n"
          "tools/*.local.json\n"
          "tools/absent.json\n"
          "tools/bin/tool.sh\n"
          "tools/libre.txt\n"
          "tools/build\n"
          "\n")
class TestDeclared(DeclaredCase):
    def setUp(self):
        super().setUp()
        self.exclude(self.beta, "*.json", "cfg/", "build/")

    def test_declared_ignored_file_is_grafted(self):
        self.put(self.beta, "tools/poste.json")
        code, _, err = self.graft()
        self.assertEqual(code, 0, err)
        self.assertTrue(self.linked("tools/poste.json"))
        self.assertEqual((self.trunk / "tools/poste.json").resolve(),
                         (self.beta / "scion/tools/poste.json").resolve())

    def test_undeclared_ignored_file_stays_out(self):
        self.put(self.beta, "tools/poste.json", "tools/autre.json")
        code, _, err = self.graft()
        self.assertEqual(code, 0, err)
        self.assertFalse(self.present("tools/autre.json"))

    def test_joker_matches_the_last_segment_only(self):
        self.put(self.beta, "tools/a.local.json", "tools/sub/b.local.json")
        code, _, err = self.graft()
        self.assertEqual(code, 0, err)
        self.assertTrue(self.linked("tools/a.local.json"))
        self.assertFalse(self.present("tools/sub"))

    def test_declared_file_in_an_ignored_directory_goes_alone(self):
        self.put(self.beta, "tools/cfg/poste.json", "tools/cfg/autre.json")
        code, _, err = self.graft()
        self.assertEqual(code, 0, err)
        cfg = self.trunk / "tools/cfg"
        self.assertTrue(cfg.is_dir() and not cfg.is_symlink())
        self.assertTrue(self.linked("tools/cfg/poste.json"))
        self.assertFalse(self.present("tools/cfg/autre.json"))

    def test_line_covering_a_directory_grafts_nothing(self):
        self.put(self.beta, "tools/build/out.o")
        code, _, err = self.graft()
        self.assertEqual(code, 0, err)
        self.assertFalse(self.present("tools/build"))

    def test_missing_declared_file_is_no_error(self):
        code, _, err = self.graft()
        self.assertEqual(code, 0, err)
        self.assertFalse(self.present("tools/absent.json"))
        self.assertEqual(self.real_paths(), oracle())

    def test_tracked_and_untracked_declared_files_are_grafted_as_before(self):
        self.put(self.beta, "tools/libre.txt")
        code, _, err = self.graft()
        self.assertEqual(code, 0, err)
        self.assertTrue(self.linked("tools/bin/tool.sh"))
        self.assertTrue(self.linked("tools/libre.txt"))

    def test_declaration_is_never_grafted(self):
        code, _, err = self.graft()
        self.assertEqual(code, 0, err)
        self.assertFalse(self.present(".scion"))
        self.assertEqual(self.real_paths(), oracle())

    def test_declared_file_created_later_comes_with_the_next_graft(self):
        self.graft()
        self.put(self.beta, "tools/poste.json")
        self.assertFalse(self.present("tools/poste.json"))
        code, _, err = run("graft", "--scion", "beta@tools::bin", cwd=self.rootstock)
        self.assertEqual(code, 0, err)
        self.assertTrue(self.linked("tools/poste.json"))

    def test_declared_file_removed_loses_its_link_on_regraft(self):
        self.put(self.beta, "tools/cfg/poste.json")
        self.graft()
        (self.beta / "scion/tools/cfg/poste.json").unlink()
        code, _, err = run("graft", "--scion", "beta@tools::bin", cwd=self.rootstock)
        self.assertEqual(code, 0, err)
        self.assertFalse(self.present("tools/cfg"))
        self.assertTrue(self.linked("tools/bin/tool.sh"))

    def test_ignored_directory_still_leading_to_a_declared_file_stays(self):
        self.put(self.beta, "tools/cfg/poste.json", "tools/poste.json")
        self.graft()
        (self.beta / "scion/tools/poste.json").unlink()
        code, _, err = run("graft", "--scion", "beta@tools::bin", cwd=self.rootstock)
        self.assertEqual(code, 0, err)
        self.assertFalse(self.present("tools/poste.json"))
        self.assertTrue(self.linked("tools/cfg/poste.json"))

    def test_graft_remove_takes_the_declared_links_and_their_directories(self):
        self.put(self.beta, "tools/cfg/poste.json")
        self.graft()
        code, _, err = run("graft-remove", "beta@tools::bin", cwd=self.rootstock)
        self.assertEqual(code, 0, err)
        self.assertFalse(self.present("tools"))

    def test_purge_is_refused_while_a_declared_file_is_present(self):
        self.put(self.beta, "tools/cfg/poste.json")
        self.graft()
        code, _, err = run("graft-remove", "--purge", "beta@tools::bin", cwd=self.rootstock)
        self.assertNotEqual(code, 0)
        self.assertIn("--purge refusé", err)
        self.assertIn("scion/tools/cfg/poste.json", err)
        self.assertTrue((self.beta / "scion/tools/cfg/poste.json").is_file())
        self.assertTrue(self.linked("tools/cfg/poste.json"))

    def test_purge_goes_on_once_the_declared_file_is_gone(self):
        self.put(self.beta, "tools/autre.json")
        self.graft()
        code, _, err = run("graft-remove", "--purge", "beta@tools::bin", cwd=self.rootstock)
        self.assertEqual(code, 0, err)
        self.assertFalse(self.beta.exists())

    def test_grafted_declared_files_are_counted_and_logged(self):
        self.put(self.beta, "tools/poste.json", "tools/autre.json", "tools/build/out.o")
        with self.assertLogs("scion.graft", level="DEBUG") as logs:
            code, _, err = self.graft()
        self.assertEqual(code, 0, err)
        lines = "\n".join(logs.output)
        self.assertIn("1 fichier(s) ignoré(s) par git greffé(s) sur déclaration", lines)
        self.assertIn("2 chemin(s) ignoré(s) par git, non greffé(s)", lines)
        self.assertIn("greffé sur déclaration (ignoré par git) : beta/tools::bin tools/poste.json",
                      lines)
        self.assertIn("tools/build : répertoire, rien n'est greffé", lines)

    def test_clones_stay_clean(self):
        self.put(self.beta, "tools/poste.json")
        self.graft()
        self.assertEqual(self.dirty_clones(), {})


class TestTwoScions(IgnoredCase):
    """``core::kernel`` and ``core::lib`` share ``sys/`` in the trunk."""

    def declare(self, scion: str, text: str) -> None:
        alpha = self.fx.repos / "alpha"
        (alpha / scion / DECLARATION).parent.mkdir(parents=True, exist_ok=True)
        (alpha / scion / DECLARATION).write_text(text)

    def seed_add(self, seed=None) -> None:
        self.declare("kernel", "sys/poste.json\n")
        self.declare("lib", "sys/poste.json\n")
        make_fixture.commit_all(self.fx.repos / "alpha", "declarations")
        super().seed_add(seed)

    def test_same_declared_file_in_two_scions_is_a_conflict(self):
        self.exclude(self.alpha, "poste.json")
        for scion in ("kernel", "lib"):
            (self.alpha / scion / "scion/sys/poste.json").write_text(f"{scion}\n")
        code, _, err = self.graft()
        self.assertNotEqual(code, 0)
        self.assertIn("conflit(s) de greffe", err)
        self.assertIn("sys/poste.json", err)

    def test_same_undeclared_ignored_file_in_two_scions_is_still_no_conflict(self):
        for scion in ("kernel", "lib"):
            (self.alpha / scion / "scion/sys/.DS_Store").write_text("finder\n")
        code, _, err = self.graft()
        self.assertEqual(code, 0, err)
        self.assertFalse(os.path.lexists(self.trunk / "sys/.DS_Store"))
        self.assertEqual(self.real_paths(), oracle())


class TestRefusedLines(DeclaredCase):
    """A refused line is an error: the trunk is put back, every error is named."""

    def setUp(self):
        super().setUp()
        self.graft()
        self.before = self.real_paths()
        self.declaration = self.beta / DECLARATION

    def test_each_refused_line(self):
        for line in ("../dehors.json", "/absolu.json", "tools/**", "**/poste.json",
                     ".scion/x", "tools/.scion/x", "tools//poste.json", "./poste.json",
                     "tools/./poste.json", "tools/../poste.json", "tools/*/poste.json",
                     "tools/", "deux champs.json autre"):
            with self.subTest(line=line):
                self.declaration.parent.mkdir(parents=True, exist_ok=True)
                self.declaration.write_text(f"tools/poste.json\n{line}\n")
                code, _, err = self.graft()
                self.assertNotEqual(code, 0)
                self.assertIn(".scion.ignored.grafted:2", err)
                self.assertEqual(self.real_paths(), self.before)
                code, _, err = run("graft", "--scion", "beta@tools::bin", cwd=self.rootstock)
                self.assertNotEqual(code, 0)
                self.assertEqual(self.real_paths(), self.before)

    def test_every_refused_line_is_reported(self):
        self.declaration.parent.mkdir(parents=True, exist_ok=True)
        self.declaration.write_text("../a\nok.json\n/b\n")
        code, _, err = self.graft()
        self.assertNotEqual(code, 0)
        self.assertIn(".scion.ignored.grafted:1", err)
        self.assertIn(".scion.ignored.grafted:3", err)


class TestOutsideGit(IgnoredCase):
    def test_scion_outside_git_follows_its_declaration(self):
        source = self.rootstock / "depots/generation/building"
        (source / ".gitignore").write_text("*.json\n")
        (source / DECLARATION).parent.mkdir(parents=True, exist_ok=True)
        (source / DECLARATION).write_text("building/output/poste.json\n")
        output = source / "scion/building/output"
        (output / "poste.json").write_text("poste\n")
        (output / "autre.json").write_text("autre\n")
        code, _, err = self.graft()
        self.assertEqual(code, 0, err)
        self.assertTrue((self.trunk / "building/output/poste.json").is_symlink())
        self.assertFalse(os.path.lexists(self.trunk / "building/output/autre.json"))


if __name__ == "__main__":
    import unittest

    unittest.main()
