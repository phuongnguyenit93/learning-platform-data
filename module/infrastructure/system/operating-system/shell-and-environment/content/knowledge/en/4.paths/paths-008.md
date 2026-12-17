# Case Sensitivity Across Filesystems and Platforms

Why does a project run smoothly on Windows yet report `No such file or directory` when deployed to Linux? A common cause is **path casing mismatch**: code references `Config.json` while the actual file is named `config.json`. On some filesystems, both names resolve to the same file; on others, they are **two distinct names**.

In the **Paths** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson teaches you how to determine how a filesystem handles case, distinguish traits of Linux, Windows, macOS, WSL, and external drives, and apply them to shells, scripts, `PATH`, module naming, Git, and application deployment. Mastering these rules makes automation reliable and simplifies debugging across environments.

## 1. Learning Objectives

After this lesson, you will be able to:

- Accurately explain **case-sensitive**, **case-insensitive**, and **case-preserving** for file/directory names.
- Recognize typical defaults of ext4, NTFS, APFS, FAT/exFAT and why **you cannot draw absolute conclusions from the OS alone**.
- Directly test how a **specific directory** handles case using Bash or PowerShell.
- Analyze differences when crossing WSL, containers, network drives, and shared folders.
- Avoid filename pitfalls when writing scripts, using wildcards, configuring `PATH`, naming modules, committing with Git, or deploying applications.

## 2. Three Core Concepts

Suppose a directory contains a file named `Report.txt`. When accessed as `report.txt`, what happens?

| Concept | Meaning | Consequence for `Report.txt` vs. `report.txt` |
| --- | --- | --- |
| **Case-sensitive** | Uppercase and lowercase letters differ during name lookup | Both names can coexist as two separate files; wrong casing usually fails to find the file |
| **Case-insensitive** | Name lookup accepts case differences | Both spellings typically refer to the same name; you cannot ordinarily create another file differing only in case |
| **Case-preserving** | System remembers the casing used when the name was created | Directory listings still show `Report.txt` with its original capitalization |

Both **case-insensitive** and **case-preserving** can hold simultaneously. This is the common situation on Windows: accessing `report.txt` opens `Report.txt`, while directory listing tools still display the real name `Report.txt`.

```text
Directory contains: Report.txt
             │
       ┌─────┴──────────────────┐
       ▼                        ▼
Case-sensitive             Case-insensitive
filesystem                 filesystem
       │                        │
Open report.txt:           Open report.txt:
not found                  usually still opens Report.txt
       │                        │
Can simultaneously hold    Both names typically conflict,
report.txt and Report.txt  yet original casing is preserved
```

This is an aspect of **filesystem name lookup**. It is not the same as whether a programming language compares strings case-sensitively, nor whether a shell lets you type command names in uppercase.

### 2.1. Case Sensitivity Applies to Every Path Component

Consider the path:

```text
project/Assets/Logo.PNG
```

On a case-sensitive filesystem, all three names—`project`, `Assets`, and `Logo.PNG`—must match reality. `Project/assets/logo.png` may point somewhere **completely different** or not exist at all. Even if the final filename is right, wrong casing on a **parent directory** is enough to make the whole path fail.

## 3. Common Defaults by Filesystem

| Environment / filesystem | Typical behavior | Key note |
| --- | --- | --- |
| Linux with standard ext4 | **Case-sensitive**, case-preserving | `a.txt` and `A.txt` are usually two separate files |
| Linux with standard XFS | **Case-sensitive**, case-preserving | Follows common Linux behavior |
| Windows with standard NTFS | **Case-insensitive**, case-preserving | NTFS supports per-directory case sensitivity in certain configs, notably with WSL |
| Windows with common FAT32/exFAT | **Case-insensitive**, case-preserving | USB drives / SD cards can behave differently from Linux drives on the same machine |
| macOS with default APFS on many Macs | **Case-insensitive**, case-preserving | APFS also has a **case-sensitive** option when creating volumes |
| macOS with case-sensitive APFS | **Case-sensitive**, case-preserving | Two names differing only in case can be separate files |
| SMB/NFS shares, network drives, mounts | **Depends on server, mount options, and config** | Do not infer from the client OS alone |

**Key takeaway:** the operating system is only a hint. Case sensitivity depends on the **filesystem**, **volume/directory configuration**, and sometimes the access layer such as drivers, mounts, or network sharing services.

A Windows machine can access a case-insensitive NTFS drive while simultaneously using WSL with a case-sensitive Linux filesystem. A macOS machine can have two APFS volumes with different options.

### 3.1. Do Not Confuse Filesystem Type with an Absolute Fixed Rule

Some filesystems support optional features such as **case folding** or path-dependent settings, so claiming "every ext4 is always case-sensitive" goes too far. In real work, test **the actual target directory where the script will run**, especially before moving code to CI, containers, or servers.

## 4. Hands-On Check on Linux/macOS with Bash

First, navigate to **a writable filesystem directory on the exact volume/mount you want to test** (verify with `pwd`). The example below creates **a new test directory inside the current directory**, creates `ReadMe.txt`, and tests whether `readme.txt` reaches that file:

```bash
demo_dir="$(mktemp -d './.case-demo.XXXXXXXX')" || exit 1
file_path="$demo_dir/ReadMe.txt"
lower_path="$demo_dir/readme.txt"

printf 'Case sensitivity test\n' > "$file_path"

if [ -e "$lower_path" ]; then
  printf 'This directory allows access using different casing.\n'
else
  printf 'This directory distinguishes the two spellings by case.\n'
fi

printf 'Actual filename in directory:\n'
ls -la "$demo_dir"

# Clean up only the file and directory created by the test
rm -f -- "$file_path"
rmdir -- "$demo_dir"
```

**Explanation:**

1. `mktemp -d` creates an isolated test directory in the current directory, reducing collision with existing data and testing the exact target filesystem.
2. `"$file_path"` is always the file path created as `ReadMe.txt`.
3. `-e "$lower_path"` asks the filesystem whether the `readme.txt` path exists.
4. `ls -la` reveals **the stored name spelling**, which may still preserve `ReadMe.txt` even when lowercase lookup succeeds.
5. Paths are **quoted** to avoid errors with spaces and special characters in temporary directories.

**Expected results:**

- On standard Linux ext4: `readme.txt` **does not exist**, while `ReadMe.txt` exists.
- On case-insensitive macOS APFS: both spellings typically **access the same file**.
- On case-sensitive APFS: result matches standard ext4.

This test applies **to the current directory where `demo_dir` was created**. Switching to a directory on another mount and re-running may give a different result.

### 4.1. Can Two Files Differing Only in Case Be Created?

To observe the difference, continue using an **isolated temporary directory**, without writing to existing files:

```bash
demo_dir="$(mktemp -d './.case-demo.XXXXXXXX')" || exit 1
printf 'A\n' > "$demo_dir/ReadMe.txt"
printf 'B\n' > "$demo_dir/readme.txt"
ls -la "$demo_dir"

# Remove only the two names inside the newly created test directory
rm -f -- "$demo_dir/ReadMe.txt" "$demo_dir/readme.txt"
rmdir -- "$demo_dir"
```

If the filesystem is case-sensitive, you see **two files**; otherwise, the second write usually **overwrites the contents of the first test file itself**, leaving only one file in the listing. This example intentionally writes two names differing only in case, so run it only inside the temporary directory created for testing.

## 5. Testing with PowerShell on Windows, Linux, or macOS

PowerShell runs on multiple operating systems, so **do not draw conclusions from the shell name**. Before running, pick a **writable FileSystem directory on the volume to test**. The snippet below creates an isolated test directory in the current directory and checks alternate casing:

```powershell
$baseDir = (Get-Location).ProviderPath
$demoDir = Join-Path -Path $baseDir -ChildPath (
    'case-demo-' + [guid]::NewGuid().ToString('N')
)

New-Item -ItemType Directory -Path $demoDir | Out-Null
$filePath = Join-Path $demoDir 'ReadMe.txt'
$lowerPath = Join-Path $demoDir 'readme.txt'

try {
    [IO.File]::WriteAllText($filePath, 'demo')

    Test-Path -LiteralPath $filePath
    Test-Path -LiteralPath $lowerPath

    Get-ChildItem -LiteralPath $demoDir |
        Select-Object -ExpandProperty Name
}
finally {
    # Delete only the temporary file and directory created by this example
    Remove-Item -LiteralPath $filePath -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $demoDir -ErrorAction SilentlyContinue
}
```

If `Test-Path -LiteralPath $lowerPath` returns `True`, that temporary directory allows accessing the file via lowercase spelling. If `False`, the name must match more strictly.

In PowerShell:

- `-LiteralPath` is used **not to interpret wildcard characters** in the path. It **does not** turn on case-sensitive matching.
- `Get-ChildItem` returns the actual filename as stored in the directory; compare it against the input value rather than relying solely on `Test-Path`.
- Even when running PowerShell on Windows, results can differ across normal NTFS folders, NTFS folders with case sensitivity enabled, network drives, or WSL Linux filesystems.

On Windows with NTFS, administrators can also inspect a directory's case-sensitivity status using the system utility:

```powershell
fsutil.exe file queryCaseSensitiveInfo 'C:\path\to\folder'
```

The path above is a **placeholder**; replace it with a real path if desired. Do not modify case-sensitivity flags on system directories or active project directories just to experiment; changing that setting can affect Windows applications and colliding filenames.

## 6. WSL and Containers: Where Files Live Matters More Than the Terminal

**WSL (Windows Subsystem for Linux)** enables the same machine to apply two different sets of rules:

```text
Windows Terminal
      │
      └── WSL / Bash
            ├── /home/user/project
            │     └── Distro's Linux filesystem:
            │         typically case-sensitive
            │
            └── /mnt/c/Users/.../project
                  └── Windows drive mounted via WSL:
                      usually depends on NTFS behavior and
                      the directory's case-sensitive flag
```

Do not take a result from `/home/user` and apply it to every directory under `/mnt/c`. Inside the same WSL Bash session, operations on the Linux filesystem are usually case-sensitive, while operations on Windows volumes can follow different rules.

When an NTFS directory is configured as case-sensitive, it can hold filenames differing only in case. However, some Windows software may not handle such names as expected; weigh compatibility before enabling this mode.

**Containers** also have distinct cases:

- Files inside a Linux container's own filesystem normally follow Linux filesystem rules.
- Directories **bind-mounted** from the host can inherit characteristics of the source filesystem or mount layer.
- Containers running in a Windows/macOS dev environment vs. Linux CI may observe different behavior for the same project.

In every case, **run the test from Section 4 or 5 directly inside the directory actually holding the data**. The Docker image name, host OS, or terminal used is insufficient to deduce the result.

## 7. Wildcards and String Comparison Are Not Path Lookup

Three distinct questions are often mixed together:

1. **Path lookup:** Will the filesystem open a file named `Report.TXT` when asked for `report.txt`?
2. **Filename pattern matching:** Will the shell or tool select `Report.TXT` when given the pattern `*.txt`?
3. **String comparison:** Does the program consider `"Report.TXT"` equal to `"report.txt"`?

These three operations can use **three different rule sets**.

### 7.1. Bash Globbing Is a Shell Mechanism

```bash
# Bash: filenames matching *.txt under current glob rules
printf '%s\n' ./*.txt

# Check whether Bash has case-insensitive glob matching enabled
shopt -p nocaseglob
```

By default, Bash normally matches globs case-sensitively; the `nocaseglob` option can change pattern matching:

```bash
# Run in a subshell so current Bash settings are unchanged
(
  shopt -s nocaseglob
  printf '%s\n' ./*.txt
)
```

In a directory backed by a **case-insensitive** filesystem, glob patterns still depend on Bash options and how the shell compares names returned by the directory. Conversely, `-e "$path"` queries **path existence** via filesystem lookup. Therefore, never use glob output to definitively claim a filesystem is case-sensitive.

If nothing matches, Bash by default **keeps the literal pattern `./*.txt`** instead of returning an empty list. Options like `nullglob`/`failglob` alter this behavior; keep that in mind when writing glob-dependent scripts.

### 7.2. `find` Distinguishes `-name` and `-iname` Patterns

On environments where `find` supports `-iname`:

```bash
find . -type f -name '*.txt'
find . -type f -iname '*.txt'
```

- `-name` matches filename patterns case-sensitively.
- `-iname` matches patterns case-insensitively.

This is **`find`'s result-filtering rule**, and does not change how the filesystem looks up paths. In portable scripts, verify whether your `find` implementation supports `-iname`.

### 7.3. PowerShell and String Comparison Operators

In PowerShell:

```powershell
'Report.txt' -eq  'report.txt'  # Usually True
'Report.txt' -ceq 'report.txt'  # False: case-sensitive comparison
```

The `-ceq` operator controls **PowerShell string comparison**; it does not alter how `Test-Path` or the filesystem locates names. `Get-ChildItem -Filter` or `-Include` also have their own file-selection rules that can depend on provider and platform.

When you need an **exact** filename, obtain the real name from directory enumeration and access it with `-LiteralPath` where supported. Avoid equating `-eq` with filesystem behavior.

## 8. Distinguishing Path Names from Environment Variable Names

These two topics interact in scripting yet follow **different** rules:

| Topic | Common on Linux/Bash | Common on Windows/PowerShell |
| --- | --- | --- |
| Filenames `Config.json` and `config.json` | Distinct on standard Linux filesystems | Usually reference the same file on default NTFS |
| Shell variables `$HOME` and `$home` | Bash treats them as two different variable names | PowerShell is usually case-insensitive for ordinary PowerShell variable names |
| Env variable names `PATH` and `Path` | Unix environments are typically case-sensitive | Windows process environments typically look up variable names case-insensitively |
| Accessing `PATH` | `"$PATH"` | `$env:Path` / `$env:PATH` on Windows usually point to the same variable |

On Linux with PowerShell, the Environment provider can be case-sensitive per platform. This differs from **ordinary PowerShell variable** naming rules. Do not blindly translate `$env:Path` to `$PATH` when porting syntax between PowerShell and Bash.

For **directory entries inside `PATH`**, each path still must be resolved according to the rules of the filesystem where it resides. On Linux, if `/opt/Tools/bin` exists but you add `/opt/tools/bin`, command lookup may fail.

Bash example:

```bash
printf 'PATH=%s\n' "$PATH"
command -v git
```

`command -v git` shows how the shell would invoke the command; to find the exact external file in Bash, use `type -a git` or `type -P git`. Do not modify `PATH` just to mask a casing typo in a directory name.

## 9. Common Bugs in Code and Build Systems

### 9.1. Module/Import Name Mismatch Against Real Filename

Suppose a project has:

```text
src/
├── Config.js
└── main.js
```

In `main.js`:

```javascript
import { settings } from './config.js';
```

If the filesystem is case-sensitive, `config.js` **differs from** `Config.js`; the import can fail. On a case-insensitive filesystem, this bug is sometimes hidden during development and surfaces only in CI or Linux deployment.

Similarly, in Python, module names on the filesystem generally must match exact file/package names. Do not rely on a forgiving dev environment to conclude an import style is portable.

**How to prevent:** follow a consistent file-naming convention, match directory and imported names verbatim, and run checks in an environment matching your deployment target.

### 9.2. Path in Script Differs from Path on Disk

```bash
# Real file is ./scripts/Build.sh
./scripts/build.sh
```

On a case-sensitive filesystem, this example can report **file not found**. Additionally, a Bash script needs execute permission when invoked directly. "Wrong filename" and "missing execute permission" are **two separate causes**; do not run `chmod` to fix a misspelled path.

CI systems using Linux or Linux containers commonly expose discrepancies ignored on other dev machines. If the project uses Git, inspect exact filenames in the index rather than trusting IDE autocomplete alone.

## 10. Git: Case-Only Renames Can Be Subtle on Windows/macOS

Git stores path names in its **index and commits**. However, if the working tree sits on a case-insensitive filesystem, Git may detect or represent renaming `readme.md` to `README.md` differently than you expect.

```bash
# Check Git's configuration for ignoring case in the working tree
git config --get core.ignorecase

# View filenames Git is actually tracking
git ls-files
```

`core.ignorecase` is a **setting for how Git handles the working tree**; it does not make a filesystem case-sensitive. Git normally sets this based on the filesystem when creating the repository, though the actual config may have been modified by a user.

If you **intentionally** want to perform a case-only rename on a Git-tracked file, going through an intermediate name can help:

```bash
# Example: original file is actually named README.md
git mv README.md README-temp.md
git mv README-temp.md Readme.md

# Verify the change recorded by Git
git status --short
```

This is illustrative; run it only when **intentionally renaming a file in a real repository**. The temporary name must not already be in use. Before committing, review `git diff --cached --name-status` to confirm Git recorded the intended rename.

**Special caution:** On a case-insensitive filesystem, two names like `src/App.js` and `src/app.js` in the same commit may **not both check out properly** into one directory. Avoid placing files differing only in case under the same path when the project must run cross-platform.

## 11. Unicode: More Complex Than `A` vs. `a`

Ordinary case sensitivity only covers ASCII examples like `A` and `a`. With Unicode, additional factors exist:

- **Case conversion** can depend on Unicode rules and individual systems.
- **Unicode normalization**: a visually identical character can be represented by a single code point or multiple combining code points (e.g., `é` vs. `e` + acute accent).
- **Locale-dependent matching** in some libraries or tools can differ from filesystem path lookup.

This means two names that look **identical on screen** might not be the same byte sequence, and how filesystems handle them can vary across Linux, macOS, and Windows.

When building multi-language file storage systems, standardize name generation, handle normalization when the application compares strings itself, and use **stable identifiers** for resources instead of relying on users retyping visually matching names.

Do not blindly apply a `lowercase()` or `casefold()` algorithm to every path assuming it simulates all target filesystems accurately. Such rules can accidentally collapse two distinct names on the target system into one.

## 12. Troubleshooting "File Not Found" Casing Issues

When code or commands work on one machine yet break on another, check in this order:

1. **Verify current directory.** In Bash use `pwd`; in PowerShell use `Get-Location`. Relative paths always resolve against the current context.
2. **List original filenames.** In Bash use `ls -la` on the parent directory; in PowerShell use `Get-ChildItem -LiteralPath` to view the real spelling.
3. **Compare every path component.** Check parent directories, filename, extension (`.JSON` vs. `.json`), spaces, and Unicode.
4. **Test case sensitivity at the real location.** Use a temporary-file check instead of guessing from Windows/Linux/macOS.
5. **Identify the access layer.** Are you going through WSL `/mnt/c`, a network drive, a Docker mount, or another container?
6. **Check command quoting.** Bash should quote `"$path"`; PowerShell should use `-LiteralPath` on supporting cmdlets to preserve wildcard characters.
7. **Cross-check code and Git.** Inspect exact names in imports, scripts, manifests, CI pipelines, and `git ls-files`.
8. **Re-test in the target environment.** Verify after fixing filenames/imports instead of arbitrarily altering filesystem settings.

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Import succeeds on Windows, fails on Linux CI | Casing mismatch between import and file | Fix import/filename to match exactly |
| `Test-Path` accepts both spellings yet folder lists one file | Filesystem is case-insensitive but case-preserving | Check actual name; do not assume two files exist |
| `*.txt` misses `Report.TXT` | Tool's glob/matching rules | Check glob options or use appropriate pattern |
| WSL behaves differently on `/home` vs. `/mnt/c` | Different filesystems or directory flags | Test directly where the files reside |
| `git mv` case-only rename does not show as expected | Case-insensitive working tree / Git config | Rename via temporary name, inspect Git index |
| Accented filenames look alike yet fail to match | Different Unicode normalization | Inspect real name, Unicode rules, and how app stores names |
| Added `bin` to `PATH` yet command not found | Directory name casing differs on Linux | Inspect each `PATH` entry and actual folder name |

## 13. Guided Exercises

### Exercise 1 — Distinguishing Two Properties

A volume stores the exact name `Invoice.PDF`. You can open the same file using `invoice.pdf`, yet directory listings still show `Invoice.PDF`. What properties does that volume have?

**Suggested answer:** It is **case-insensitive** during lookup, while **case-preserving** when storing names. The two properties do not contradict each other.

### Exercise 2 — Predicting Outcomes Before Running

Suppose a directory resides on a case-sensitive filesystem and contains two files:

```text
notes.txt
Notes.txt
```

**Question:** Will `notes.txt` automatically open `Notes.txt`? Can the two files hold different contents?

**Answer:** Accessing `notes.txt` selects the `notes.txt` file, not `Notes.txt`. The two files are independent and can hold different contents.

### Exercise 3 — Fixing an Import Error for Linux Deployment

A project has `src/Config.js`, yet another file writes:

```javascript
import { config } from './config.js';
```

**Question:** What must change so the code does not depend on a case-insensitive filesystem?

**Answer:** Use the exact name matching the real file, such as `./Config.js`, or intentionally rename the file and update all references. Also inspect the tracked name in Git if using version control.

### Exercise 4 — Choosing the Right Check in PowerShell

```powershell
'Report.txt' -ceq 'report.txt'
Test-Path -LiteralPath './report.txt'
```

**Question:** Why can the first expression return `False` while the second command still returns `True`?

**Answer:** `-ceq` enforces **case-sensitive string comparison**. `Test-Path` looks up an actual path according to the filesystem rules at that location; on a case-insensitive filesystem, `./report.txt` can resolve to `Report.txt`.

### Exercise 5 — Diagnosing WSL

In WSL Bash, a script looking for `logo.png` in `/home/dev/project/assets` fails when only `Logo.png` exists; yet in another `/mnt/c/...` folder, the same spelling is accepted.

**Question:** Is this a random Bash bug?

**Answer:** No. The two directories belong to different filesystems or case-sensitivity settings. Test **each location** directly, then fix the path name in the script to be exact. You do not need to change system-wide configuration to work around a misspelled name.

## 14. Takeaways

- **Case-sensitive** determines whether uppercase/lowercase letters create distinct names during lookup; **case-preserving** determines whether original capitalization is retained.
- Behavior depends on **filesystem, volume, directory, mount, and access platform**. Linux is usually case-sensitive, Windows NTFS is usually case-insensitive, and default macOS APFS on many systems is case-insensitive; **all have exceptions**.
- **Glob rules, string comparisons, environment variables, and path lookup are not the same**. Do not use the result of one rule to infer the others.
- For cross-platform apps and scripts, **keep filenames and imports matched exactly**, quote paths, verify with a safe test in the target directory, and inspect names tracked by Git.
