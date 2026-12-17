# Symbolic Links and Path Normalization

> **Chapter:** Paths
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice scripting, process control, PATH configuration, and distinguishing Bash from PowerShell for safe, verifiable automation.

A project may place its release at `releases/v3` while providing a fixed path `current` for deployment tools. If `current` is a **symbolic link** (often called a *symlink*), reading `current/config.yml` can actually lead to `releases/v3/config.yml`. Meanwhile, "path normalization" might simply mean stripping `.` components and resolving `..` in a string; that operation does not necessarily discover where a link points.

This lesson focuses on how symlinks work, how to distinguish logical paths from physical paths, and how to validate paths before using them in a shell or script.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what a symlink is and how it differs from ordinary paths and hard links.
2. Create, inspect, use, and detect broken links on Unix-like systems; know how to perform corresponding checks in PowerShell.
3. Distinguish **lexical path normalization** from **filesystem-based resolution/canonicalization**.
4. Explain the difference between logical and physical paths when using `pwd -L`, `pwd -P`, and `cd -P` in Bash.
5. Avoid dangerous assumptions about `..`, `PATH`, symlinks, target directories, access permissions, and externally supplied paths.
6. Choose appropriate tools when checking files, navigating directories, or automating cross-platform tasks.

## 2. What Is a Symbolic Link?

A **symlink** is an entry in the filesystem containing reference information pointing to another path, called the **target**. When accessed through the link, the operating system typically continues resolving the path to the target, depending on the operation and API used.

Example project model:

```text
project/
├── releases/
│   ├── v1/
│   │   └── config.yml
│   └── v2/
│       └── config.yml
└── current -> releases/v2
```

Here, `current` is a symlink located inside `project`; `releases/v2` is the relative path it stores. Reading `project/current/config.yml` typically accesses the contents of `project/releases/v2/config.yml`. Users or scripts can keep the `current` path unchanged when switching release versions.

```mermaid
flowchart LR
    A["Application opens project/current/config.yml"] --> B["current: symlink"]
    B --> C["Target: releases/v2/"]
    C --> D["config.yml of release v2"]
    E["Fixed path for scripts"] -.-> A
```

Symlinks have key properties:

- **The link itself is a separate entry**, not a copy of the target file's or directory's contents.
- The target can be a **file or a directory**. The link does not necessarily verify whether the target exists at creation time.
- The stored target can be an **absolute path** or a **relative path**.
- A symlink can **point across filesystems/volumes**, within platform and permission limits.
- Moving, renaming, or deleting the target can turn the link into a **broken symlink** (*dangling/broken symlink*).
- Properly deleting the link itself normally removes **the link entry**, without automatically deleting the target file. However, accessing through the link path to **write to the target file** can modify the real data.

> **Point to remember:** Seeing two paths lead to the same content does not mean the file was copied. One of them could be a symlink, hard link, mount point, or another mechanism.

## 3. Distinguishing Symlinks, Hard Links, and UI Shortcuts

| Property | Symbolic link (symlink) | Hard link | Application shortcut |
| --- | --- | --- | --- |
| Points to | A **target path** stored inside the link entry. | The same underlying file object (e.g., same inode on Unix-style filesystems). | Information interpreted by an application or desktop environment. |
| When target is renamed or moved | Can break if the path stored in the link is no longer valid. | Still points to the same file data if another name is renamed/deleted. | Depends on how the application handles shortcuts. |
| When link name is deleted | Usually deletes only the symlink. | Only decrements one name reference to the file; data may remain via other hard links. | Usually deletes only the shortcut file. |
| Can link directories? | Yes, depending on OS and permissions. | Typically restricted/forbidden for directories to prevent loops. | Depends on application. |
| Crosses filesystem boundaries? | Yes, because it stores a path. | Usually no, because hard links belong to the same filesystem. | Depends on application. |
| Do apps reading paths follow it automatically? | Most file-open operations follow symlinks unless explicitly operating on the link itself. | No "following" mechanism needed: names point to the same file. | Usually not a kernel-level path resolution mechanism. |

On Windows, an **NTFS junction** is also a directory linking mechanism based on *reparse points*. It has different characteristics and limitations from a symlink; do not treat junctions, symlinks, hard links, and `.lnk` files as the same thing.

## 4. From Where Is a Relative Target Resolved?

A common misconception is that a symlink's relative target is computed from **the directory you are standing in when creating or accessing the link**. In reality, for Unix-style symlinks, a relative target path is interpreted from **the directory containing the symlink itself**.

Example:

```text
demo/
├── releases/
│   └── v1/
│       └── note.txt
└── aliases/
    └── current -> ../releases/v1
```

Because `current` resides in `demo/aliases/`, the string `../releases/v1` is interpreted relative to `demo/aliases/`, leading to `demo/releases/v1`. Regardless of which directory you are in when running `cat /.../demo/aliases/current/note.txt`, the link target is still resolved from the link's location.

Compare two ways of creating it:

```bash
# Suppose you are in the parent directory of demo
ln -s ../releases/v1 demo/aliases/current
# Target stored in symlink: ../releases/v1 (relative to demo/aliases)

ln -s /opt/app/releases/v1 /opt/app/current
# Target stored in symlink: /opt/app/releases/v1 (absolute)
```

These two commands only illustrate syntax; they will fail if the destination name already exists or the directory containing the link has not been created. **Absolute** links easily break when moving the entire directory tree to another machine. **Relative** links generally move better along with a project structure, but must be calculated accurately relative to the link's location.

## 5. Creating and Inspecting Symlinks in Bash

The example below uses Bash on Linux, macOS, or a Unix-like environment with `mktemp`, `ln`, `readlink`, and `ls`. The entire exercise creates data inside a **new temporary directory** and does not modify system directories.

Save this snippet as `symlink-lab.sh` and run `bash symlink-lab.sh`:

```bash
#!/usr/bin/env bash
set -e

lab_dir="$(mktemp -d)"
mkdir -p "$lab_dir/releases/v1" "$lab_dir/aliases"
printf 'version=1\n' > "$lab_dir/releases/v1/info.txt"

# Relative target is computed from the directory containing the symlink.
ln -s ../releases/v1 "$lab_dir/aliases/current"

printf 'Lab directory: %s\n' "$lab_dir"
printf 'Link target string: '
readlink "$lab_dir/aliases/current"

printf 'Reading file via link: '
cat "$lab_dir/aliases/current/info.txt"

# Change directory in a subshell so the parent script's cwd does not change.
(
  cd "$lab_dir/aliases/current"
  printf 'Logical path: '
  pwd -L
  printf 'Physical path: '
  pwd -P
)

# Check the symlink before concluding its target exists.
if [ -L "$lab_dir/aliases/current" ]; then
  printf 'current is a symbolic link\n'
fi

if [ -e "$lab_dir/aliases/current" ]; then
  printf 'Target of current exists\n'
fi

printf 'Temp directory for manual inspection: %s\n' "$lab_dir"
```

Expected observations:

1. `readlink` prints `../releases/v1`: this is **the target string stored in the symlink**, not necessarily a resolved absolute path.
2. `cat` reads `info.txt` through `aliases/current/info.txt` because the link leads to the release directory.
3. In Bash, `pwd -L` typically shows the path passing through `aliases/current` (logical), whereas `pwd -P` shows the physical path leading to `releases/v1`.
4. `[ -L ... ]` checks whether the entry is a symlink; `[ -e ... ]` checks whether the path traverses through the link to an existing object. The two conditions can return different results for a broken link.

**Cleaning up test data:** The script intentionally does not auto-delete data. Once you verify that the printed `lab_dir` value is indeed the exercise's temporary directory, you can clean it up using your file manager. Avoid recursive delete commands on unverified variables.

### Inspecting a Symlink with Familiar Commands

```bash
# -l shows link details; -d shows the directory/link entry itself.
ls -ld "$lab_dir/aliases/current"

# Reads only the target string stored by the symlink.
readlink "$lab_dir/aliases/current"

# GNU/macOS may have realpath, though versions/options differ.
if command -v realpath >/dev/null 2>&1; then
  realpath "$lab_dir/aliases/current"
fi
```

Commands using `lab_dir` should be run **in the same script or shell session holding that variable**. If you ran the exercise via `bash symlink-lab.sh`, variables declared inside the script do not automatically appear in the parent shell session. Use the temporary directory path printed by the script to inspect afterward.

On GNU/Linux, `readlink -f` often resolves links to a full path. The `-f` option of `readlink` **does not share identical compatibility across all Unix-like systems**, especially macOS builds; therefore, do not copy that command verbatim into cross-platform scripts without testing.

## 6. Broken Links and Symlink Loops

A symlink can exist even if its target does not. This commonly happens after moving a directory or renaming a release.

Theoretical example:

```text
project/
└── latest -> releases/v9

# Yet project/releases/v9 does not exist.
```

In Bash:

```bash
# Assuming the path below is an actual broken symlink.
if [ -L "./latest" ]; then
  printf 'latest is a symlink\n'
fi

if [ ! -e "./latest" ]; then
  printf 'Path latest does not reach an existing object\n'
fi
```

Note that `-e` can also return false when lacking access permissions to a path component, depending on the system. Do not conclude solely from one check that the target file was definitely deleted; read the error message and check permissions when needed.

If `a` points to `b` and `b` points back to `a`, resolution can hit a **symlink loop**. Some operations will report an error like "Too many levels of symbolic links". Do not solve it by arbitrarily appending `..`; determine the actual target chain and fix the misconfigured link in place.

## 7. "Path Normalization" Can Mean Two Different Operations

The term **path normalization** is often confused with **path canonicalization**. In practice, ask whether the program is working at the **character string** level or the **actual filesystem** level.

### 7.1. Lexical Normalization

Lexical normalization processes path structure **without requiring filesystem access**. Common steps:

- Remove `.` components, e.g., `logs/./today.txt` becomes `logs/today.txt`.
- Collapse `..` components according to library and OS rules.
- Normalize separators and relative/absolute representation per platform.
- Apply the current directory when computing an absolute path at the string level.

Conceptual example:

```text
Input:  /srv/app/cache/../logs/./today.txt
Output: /srv/app/logs/today.txt
```

If intermediate components are ordinary directories, the two forms usually lead to the same place. However, string-only manipulation **does not know** whether `cache` is a symlink, whether `logs` exists, or whether the account has access permissions.

### 7.2. Filesystem-Based Resolution (Physical Resolution)

Physical resolution inspects filesystem state: which components are symlinks, what the target strings are, whether the path currently exists, and whether permissions allow traversal. An input path like `/srv/app/current/config.yml` can resolve to `/srv/app/releases/v3/config.yml`.

In Bash, `pwd -P` shows the physical location of **the current working directory**. The `realpath` tool, if available, normally resolves a specified path and its symlinks. Some flags allow processing non-existent components; defaults and options depend on the implementation. When you need to verify that **every component truly exists**, choose the right tool mode and check its exit code rather than trusting any printed output.

| Task | Appropriate operation | What is not guaranteed |
| --- | --- | --- |
| Clean `.` and `..` in strings | Language/library lexical normalization function, per OS. | Does not check symlinks, existence, or permissions. |
| View target string stored in a symlink | `readlink LINK` on Unix-like systems. | May be a relative path; not yet the final physical target. |
| View working directory in physical form in Bash | `pwd -P`. | Only describes working directory, does not resolve arbitrary files. |
| Resolve a specific file/path | `realpath PATH` when available and suitable. | Behavior with missing targets, access errors, and flags varies across systems. |
| Confirm file existence | Check existence and access errors right when needed. | Does not guarantee the path won't change at subsequent use time. |

### 7.3. Why Can't `link/..` Always Be Simplified by String Substitution?

Suppose:

```text
/work/
├── aliases/
│   └── current -> ../releases/v1
└── releases/
    └── v1/
```

Merely simplifying the string `/work/aliases/current/..` yields `/work/aliases`. But when the filesystem **follows `current` to `/work/releases/v1` and then processes `..`**, the result can be `/work/releases`. Two different locations.

This is why string-only normalization tools can produce results **different from physical resolution**. Final behavior depends on how the shell or application interprets paths before calling the OS; do not assume all API results are identical.

## 8. Logical and Physical Paths in Bash

Bash can track the current path according to how the user entered the directory. When traversing a symlink, this display is called **logical**. Obtaining the position after resolving link components is **physical**.

```bash
# Assuming aliases/current points to releases/v1 and the path is valid.
cd /work/aliases/current

pwd -L      # Usually /work/aliases/current
pwd -P      # Usually /work/releases/v1
```

The `/work/...` paths are illustrative examples and are not assumed to exist on your machine.

In Bash:

- `pwd -L` selects the logical path, usually retaining symlink components from navigation.
- `pwd -P` gets the physical path, resolving symlinks in the current location.
- `cd -L PATH` uses logical resolution rules when changing directories, typically Bash's default behavior.
- `cd -P PATH` requests physical resolution when moving to a directory.
- `$PWD` is the shell variable maintained by Bash to represent the working path; in normal use it matches logical navigation, though it can differ if the environment or a program has altered related state.

Be especially careful with `cd ..` after traversing a symlink. In logical mode, Bash can take you to **the parent directory along the logical path**. In physical mode, the operation follows the resolved directory tree. Thus, the outcome depends on **how the shell handled `cd`** before you queried the filesystem for your location.

> **Diagnostic tip:** If a script needs to know the physical location it is running in, use `pwd -P` rather than guessing by manually stripping `..` from `$PWD`.

## 9. Inspecting Symlinks and Normalization in PowerShell

PowerShell runs on Windows, Linux, and macOS. PowerShell commands operate against PowerShell **providers**; some provider mechanisms are not completely identical to filesystem APIs.

### 9.1. Inspecting Links

When you know the path:

```powershell
$link = 'C:\work\project\current'

# -LiteralPath does not interpret * or ? in the name as wildcards.
Get-Item -LiteralPath $link -Force |
    Format-List FullName, Name, LinkType, Target
```

On supported versions and providers, `LinkType` indicates the link type (e.g., `SymbolicLink` or `Junction`), while `Target` provides target information. Some displayed properties differ across Windows PowerShell 5.1, PowerShell 7+, link types, and platforms.

### 9.2. Creating a Symlink in a Test Environment

PowerShell example creating a new temporary directory; run on a system supporting symbolic link creation:

```powershell
$lab = Join-Path ([IO.Path]::GetTempPath()) ('symlink-lab-' + [guid]::NewGuid().ToString('N'))
$release = Join-Path $lab 'releases\v1'
$link = Join-Path $lab 'current'

New-Item -ItemType Directory -Path $release -Force | Out-Null
Set-Content -LiteralPath (Join-Path $release 'info.txt') -Value 'version=1'

# Absolute target so the example does not depend on relative path calculation.
New-Item -ItemType SymbolicLink -Path $link -Target $release | Out-Null

Get-Item -LiteralPath $link -Force |
    Format-List FullName, LinkType, Target

Get-Content -LiteralPath (Join-Path $link 'info.txt')
Write-Output "Test directory: $lab"
```

On Windows, permission to create symlinks can depend on policies, account privileges, Developer Mode, and how PowerShell is launched. If `New-Item -ItemType SymbolicLink` reports a permission error, stop to check environment prerequisites; do not alter machine settings solely for an exercise. The example does not auto-delete temporary data so you can inspect the exact printed path.

**Note on `\`:** On Windows, backslash is typically the directory separator; in PowerShell, it is **not** a string escape character as in many other languages. On Linux/macOS, the usual separator remains `/`; the `releases\v1` example above targets a Windows context. To write a cross-platform pattern, join each component with `Join-Path`:

```powershell
$release = Join-Path (Join-Path $lab 'releases') 'v1'
```

### 9.3. `Resolve-Path` Does Not Guarantee Following Every Symlink

`Resolve-Path -LiteralPath PATH` resolves **the path according to the provider**, confirms the path can be found, and returns path information in the PowerShell context. However, you should not assume the output is the final physical path after following symlinks across all versions, providers, and link types.

Similarly, `[System.IO.Path]::GetFullPath(...)` computes the full path form according to .NET string-handling rules; **it does not open links to inspect target files**. When you genuinely need a symlink's target, inspect the link object and use link-resolution APIs suited to your running platform version.

| Purpose | PowerShell/.NET | Notes |
| --- | --- | --- |
| Get working location | `Get-Location` | May be a logical location per provider. |
| Inspect link item | `Get-Item -LiteralPath PATH -Force` | Check `LinkType` and `Target` if available. |
| Check path in provider | `Resolve-Path -LiteralPath PATH` | Do not equate with absolute physical canonicalization. |
| Build path from components | `Join-Path BASE CHILD` | Joins using correct provider/platform syntax. |
| Get full path at string level | `[IO.Path]::GetFullPath(PATH)` | Does not check existence or resolve all symlinks. |

## 10. Windows: How Symlinks, Junctions, and PowerShell Differ from Bash

When porting scripts between Bash and PowerShell, differences go beyond `/` vs. `\`:

- On Unix-like systems, `ln -s TARGET LINK` is the common tool for creating symlinks. On Windows, PowerShell has `New-Item -ItemType SymbolicLink`; CMD has `mklink` with different options for files, directories, or junctions.
- Windows has **drive paths** like `C:\work\file.txt`, UNC paths like `\\server\share\file.txt`, and various reparse point types. On Unix-like systems, absolute paths usually start with `/`.
- Case comparison in filenames depends on filesystem, platform, and configuration. Do not blindly force all paths to lowercase just to consider them "normalized".
- PowerShell uses `$env:PATH` to read the environment variable; Bash usually uses `$PATH`. `PATH` holds a list of directories to search for programs per environment rules, not a single path.
- Bash pipelines usually carry text/byte streams between tools; PowerShell pipelines pass objects between cmdlets. When using commands to inspect symlinks, do not assume one side's output can be parsed identically to the other's.

For example, `Get-Item -LiteralPath $link` returns an object with properties, convenient for viewing `LinkType` and `Target`. In Bash, `readlink "$link"` usually prints a target string to stdout; the script must manage quoting, exit codes, and string handling itself.

## 11. Symlinks, PATH, and Invoked Programs

Symlinks are not only used for documents or releases. Executable programs can also be invoked through links.

For example, a Unix-like system might have `/usr/local/bin/tool` as a symlink pointing to `/opt/tools/tool-v2/bin/tool`. When running `tool`, the shell finds a matching command via command-name resolution, usually based on `PATH`. Output from `command -v tool` shows how the shell finds the command, but **does not guarantee it is the final physical path after all links**.

```bash
command -v tool
# If a specific path is found, inspect that exact path:
# ls -ld /usr/local/bin/tool
# readlink /usr/local/bin/tool
```

Depending on shell and environment, a command name may also match an alias, function, builtin, or external program. To check more thoroughly in Bash, use `type -a tool`. In PowerShell, use `Get-Command tool -All` to view all resolutions recognized by PowerShell.

**Practical application:** When updating `PATH` or switching a symlink to a new tool version, verify which command is actually invoked in **the target shell session and machine**; do not rely solely on matching command names.

## 12. Safety and Security Implications

A path that appears inside an allowed directory can still lead outside via a symlink:

```text
/var/app/uploads/
└── shared -> /home/another-user/private
```

A program that only checks whether the string starts with `/var/app/uploads/` might accept `/var/app/uploads/shared/file.txt` even though actual access goes elsewhere. **String prefix comparison is not a safe directory-boundary validation mechanism.**

Typical risks:

1. **Traversing a symlink outside the allowed directory:** an intermediate component points outside the expected data region.
2. **Race condition / TOCTOU:** the program checks the path first, but someone else swaps the link entry before the program opens or writes the file. Checking existence and then using it later does not guarantee the entry stays unchanged.
3. **Writing to the wrong target file:** using `>` or write commands through a symlink can alter **the real target file**, not the string stored in the link.
4. **Deleting the wrong directory tree:** some commands or trailing `/` syntax on a symlink path can change how the command follows the link entry; behavior depends on the tool and OS.
5. **False conclusions from string normalization:** stripping `..` without considering symlinks can yield a different location than the real operation.

Safe practice principles:

- Only operate on verified paths/targets; when learning, create temporary data you own.
- Use proper shell quoting: `"$path"` in Bash, `-LiteralPath` in PowerShell cmdlets that support it, especially for names containing spaces or wildcard characters.
- Do not rely on `[ -e ... ]` or `Test-Path` as lasting security proof. If handling untrusted paths in an application, use OS-level APIs with directory confinement and file-handle operations; avoid "check string then open by name" flows susceptible to mid-step changes.
- Carefully read docs for write/delete commands and verify target paths before executing; avoid concatenating external data directly into command strings to run via `eval` or `Invoke-Expression`.
- When automation scripts update shared deployment symlinks, consider concurrency with other processes, permissions, downtime, and rollback to the previous release.

## 13. Real-World Scenario: Managing Releases via `current`

An application has the structure:

```text
/srv/demo/
├── releases/
│   ├── 2026-11/
│   └── 2026-12/
└── current -> releases/2026-12
```

A backup script needs to fetch configuration from the active release. You must answer three questions:

**Question 1: Does `current` exist?** Check both the symlink entry and its target with appropriate tools. A symlink can exist while its target is invalid.

**Question 2: Where does `current` currently point?** `readlink /srv/demo/current` reveals the string stored in the link (perhaps `releases/2026-12`). If you need the final physical directory, use a suitable resolution tool like `realpath` when available, checking both exit code and output.

**Question 3: Which environment is the script running in?** `/srv/demo` inside a different container may point to a different filesystem. Verify the shell, host, container, working directory, and access permissions before modifying links or writing files.

Do not conclude "`current` is safe because it starts with `/srv/demo`" or "backup succeeded because the symlink exists". Real operations require verifying the target object, accessibility, and the backup tool's exit code.

## 14. Common Errors and Diagnostics

| Symptom | Possible cause | What to check first |
| --- | --- | --- |
| `ln -s` succeeds, but reading via the link fails | Relative target miscalculated from link's directory; target renamed; missing permissions. | `ls -ld LINK`, `readlink LINK`, check target relative to link's directory. |
| `readlink LINK` prints short path, `realpath LINK` prints long path | One reads the stored target string, the other resolves the path. | This is usually expected behavior, not necessarily an error. |
| `pwd` and `pwd -P` differ | Currently inside a directory accessed through a symlink. | Compare `pwd -L` and `pwd -P`; check how `cd` was called. |
| `ls LINK` lists directory contents, while `ls -ld LINK` shows `->` arrow | Command displays differently when following link to directory. | Use `-d` to inspect the link entry itself. |
| Error "Too many levels of symbolic links" | Symlink points to itself or forms a loop across multiple links. | Read each target string and find the cycle. |
| Works on one machine, not found on another | Symlink's absolute target does not exist on new machine, or policies/permissions differ. | Compare targets, mounts/volumes, and access permissions. |
| `Resolve-Path` looks "right" yet application still enters wrong folder | Provider normalization/resolution differs from physical resolution, or environment changed. | Inspect real symlink item, process, timing, and target path. |

## 15. Self-Check Exercises

### Exercise 1 — Relative Paths

Given the structure:

```text
/site/
├── data/
│   └── report.csv
└── links/
    └── latest -> ../data
```

**Question:** Where does `/site/links/latest/report.csv` lead? Why is `../data` not calculated from the terminal's current directory?

**Suggested answer:** It leads to `/site/data/report.csv`. The relative target string is computed from `/site/links`, which contains the `latest` symlink.

### Exercise 2 — Broken Symlink

A link `latest` points to `releases/v8`, but `releases/v8` was deleted.

**Question:** In Bash, what can `[ -L latest ]` and `[ -e latest ]` return?

**Suggested answer:** `-L` can be true because `latest` is still a symlink entry; `-e` is usually false because following the link does not reach an existing object. Keep permission-related limitations in mind.

### Exercise 3 — Logical and Physical

You enter `/work/aliases/current`, where `current` points to `../releases/v1`.

**Question:** Why can `pwd -L` and `pwd -P` differ?

**Suggested answer:** `pwd -L` keeps the logical path the shell used; `pwd -P` retrieves the location after resolving symlinks, usually `/work/releases/v1`.

### Exercise 4 — Normalization Without Filesystem Access

A program turns `/work/aliases/current/..` into `/work/aliases` simply by removing the last two components.

**Question:** Why is this not proof of the corresponding physical location?

**Suggested answer:** `current` could be a symlink leading to `/work/releases/v1`, causing the filesystem to process `..` after following the link to `/work/releases`. The outcome depends on the resolution mechanism and cannot be inferred purely from strings.

### Exercise 5 — PowerShell on Windows

You need to inspect a path containing `[` and `]` characters and also check whether it is a symlink.

**Question:** Why use `Get-Item -LiteralPath ...` and inspect `LinkType`/`Target` instead of just chaining strings with `Resolve-Path`?

**Suggested answer:** `-LiteralPath` does not treat wildcard characters as search patterns. `Get-Item` lets you inspect link object metadata when supported by the provider; `Resolve-Path` does not always guarantee returning the final physical target.

### Exercise 6 — Application Security

An application allows writing to `/var/app/uploads/`. A user creates `/var/app/uploads/other` pointing to a directory outside the allowed area.

**Question:** Why is checking only whether the path string starts with `/var/app/uploads/` insufficient?

**Suggested answer:** A symlink can lead elsewhere even if the string begins with the allowed directory. The system must enforce access controls and safe path/file-handle APIs, avoiding checking strings first and opening by name later.

## 16. Takeaways

**A symlink is a path entry pointing to another target**, not a copy of content. A Unix-style symlink's relative target is computed from **the directory containing the link**. `readlink` usually reads the target string stored in the link, whereas `realpath` and similar tools can resolve paths through the filesystem when supported.

**Lexical normalization and physical resolution are two different things.** Stripping `.` or `..` in a string does not confirm the file exists, does not reveal where symlinks point, and does not prove a path is safe. When using a shell for automation, always check the exact object, environment, quoting, `PATH`, error stream, and exit code before operating on important files.
