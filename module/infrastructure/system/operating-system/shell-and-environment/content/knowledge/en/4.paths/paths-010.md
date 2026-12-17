# Verifying Paths Before Data-Modifying Operations

Paths are how shells and programs identify the object to read, write, copy, move, change permissions on, or delete. A wrong character, an unexpected current directory, an unintended wildcard expansion, or a symbolic link pointing elsewhere can cause an operation to affect data outside its intended scope. Therefore, **before modifying data, you must verify the input path, the actual target object, and the scope the command will affect**.

This lesson belongs to the **Paths** chapter of the module on mastering shells and the command-line environment. Examples combine Bash, PowerShell, quoting, environment variables, `PATH`, I/O streams, exit codes, and safe, verifiable scripting practices. The material also explains why an initial check is not an absolute guarantee in environments where multiple processes modify the filesystem concurrently.

> Commands such as `rm`, `mv`, `cp`, `chmod`, `Remove-Item`, `Move-Item`, and `Set-Content` can alter data or permissions. Even `> file.txt` redirection can overwrite an existing file's contents.

## 1. What Does Path Verification Actually Verify?

Distinguish three questions:

1. **Was the path string passed intact?** Could there be issues with spaces, quotes, empty variables, wildcards, special characters, or command parameters?
2. **Which object does that string currently point to?** Which working directory does a relative path depend on? Does it pass through a symlink, junction, mount point, or network share?
3. **How will the command act?** Does it only inspect, create a new file, overwrite, recursively delete, change permissions, or affect multiple objects? Does the target already exist and who has permission to modify it?

A check like `-e` in Bash or `Test-Path` in PowerShell answers only part of these questions.

| Scenario | Common confusion | Risk |
| --- | --- | --- |
| `mv report.csv archive/` | `archive` depends on working directory | Moves into an unintended directory |
| `cp input.csv output.csv` | Assumes output does not exist yet | Overwrites data if the tool permits |
| `rm *.log` | Shell expands glob to multiple names | Deletes more files than expected |
| `rm $target` | Unquoted and unvalidated variable | Splits into multiple arguments or parsed as option |
| `/srv/data/current` | A component is a symlink | Acts on a real path located elsewhere |
| Commands run in SSH, WSL, container | Wrong execution environment | Modifies another machine's filesystem or mounted volume |
| Check first, then write | Object can change between steps | Race condition, writing to wrong object |

Verification depth should match impact: viewing a file carries lower risk than overwriting, bulk deleting, or changing permissions with administrative privileges.

## 2. Relative Paths, Absolute Paths, and Working Directory

### 2.1. Relative Paths Depend on Where Execution Happens

Suppose a shell is at `/home/learner/project`. `./data/report.csv` points to a file inside that directory. If a script runs via a scheduler with working directory `/home/learner`, the exact same input string may point to a different file or fail to exist.

In Bash:

~~~bash
pwd
pwd -P
printf 'PWD variable: %s\n' "$PWD"
~~~

`pwd -P` reports the physical path of the current directory on supporting systems. `PWD` is a shell variable that can differ due to how the shell tracks symlinks or manual edits; do not rely on it as sole security proof.

In PowerShell:

~~~powershell
Get-Location
(Get-Location).Path
~~~

PowerShell has multiple providers; the current location is not necessarily a filesystem path. For file work, verify you are on the right filesystem drive and directory.

**Rule:** before data-modifying operations, establish the working directory or construct paths from an explicit root directory. Scripts running in CI, cron, scheduled tasks, or IDEs should not implicitly rely on wherever the author happened to stand.

### 2.2. Absolute Paths Reduce Confusion, Yet Are Not Enough

`/srv/app/data/report.json` is an absolute path on Unix-like systems. `C:\Work\Reports\report.json` is a drive-absolute path on Windows. They do not depend on the working directory, yet **can still contain symlinks, junctions, or mount points**, meaning the real object resides elsewhere.

Several Windows forms to distinguish:

| Form | Example | Meaning |
| --- | --- | --- |
| Drive-absolute | `C:\Work\report.csv` | Has drive letter and path from drive root |
| Drive-relative | `C:Work\report.csv` | Based on current directory associated with drive C, unlike `C:\Work...` |
| Rooted to current drive | `\Work\report.csv` | Missing drive letter |
| Relative | `.\report.csv` | Based on current location |
| UNC | `\\server\share\report.csv` | Resource on a network server/share |

In WSL, containers, or SSH, the same path string can belong to **different filesystem namespaces**. Verify where you are running before verifying the object.

## 3. Checklist Before Any Modifying Command

A practical workflow consists of:

1. **Identify the environment:** host, account, shell, active privileges, and current directory.
2. **Set the allowed scope:** pick the exact root directory permitted for operations; avoid filesystem roots or overly broad directories by default.
3. **Display source/destination:** print paths from variables to cross-check, especially names with spaces and special characters.
4. **Check path and object type:** file, directory, symlink, non-existent target, parent directory.
5. **Check physical scope:** handle `.`, `..`, symlinks, and mounts/reparse points per OS.
6. **Preview the result set:** list affected files, count, sizes, and destination name collisions.
7. **Define data policy:** is overwriting allowed, is backup/rollback present, and is the operation idempotent?
8. **Execute with controls:** use dry-run or `-WhatIf` if available, apply least privilege, check exit codes.
9. **Verify post-execution:** confirm target/files, log results, and handle errors or partial completion.

For critical data or directories modifiable concurrently by other processes, stronger filesystem mechanisms than ordinary shell preflight checks are required.

## 4. Read-Only Path Checks in Bash

Start with commands that do not modify data:

~~~bash
target='./reports/summary 2026.csv'

printf 'Current directory: %s\n' "$(pwd -P)"
printf 'Target supplied: <%s>\n' "$target"

if [[ -L "$target" ]]; then
    printf 'Target is a symbolic link\n'
elif [[ -f "$target" ]]; then
    printf 'Target is a regular file\n'
elif [[ -d "$target" ]]; then
    printf 'Target is a directory\n'
elif [[ -e "$target" ]]; then
    printf 'Target exists, other type\n'
else
    printf 'Target absent or inaccessible\n'
fi
~~~

`[[ ... ]]` is Bash syntax; in POSIX `sh`, use `[ ... ]` with corresponding syntax. `-f` checks regular files, `-d` checks directories, and `-L` checks symlinks. `-e` can return false for a broken symlink; thus `-L` is checked first. If access permissions are missing, test results may not fully distinguish the failure reason.

Inspect metadata in GNU/Linux environments:

~~~bash
ls -ld -- "$target"
stat -- "$target"
~~~

`ls -ld` shows the target entry itself rather than listing directory contents. `stat` displays metadata, though flags/formats vary between GNU and BSD/macOS; `--` also varies by program. When scripts run cross-platform, check tool syntax in the target environment.

When creating a new file, **you cannot directly check a non-existent file as an existing object**. Instead, check the parent directory, permissions, naming collision policy, and non-overwriting creation mechanisms.

## 5. Quoting, Wildcards, and Leading Hyphens

### 5.1. Quote Path Variables

~~~bash
report_file='./reports/annual summary.csv'

# Correct: keeps entire string as a single argument.
printf '%s\n' "$report_file"

# Wrong if passed to a command expecting a single pathname:
# cp $report_file ./backup/
~~~

In Bash, double quotes prevent *word splitting* and *pathname expansion* on variable values. However, `"$report_file"` can still be an empty string or invalid path: **quoting does not replace validation**.

Tilde `~` also requires care:

~~~bash
printf '%s\n' ~/Documents
printf '%s\n' "~/Documents"        # Literal ~, not HOME
printf '%s\n' "$HOME/Documents"
~~~

If `HOME` is misconfigured or empty, never use it as the root for batch operations before verifying.

### 5.2. Globbing Can Expand to Many Files

~~~bash
# Shell expands *.log into multiple paths before running ls.
ls ./logs/*.log

# find receives the pattern intact to match internally.
find ./logs -type f -name '*.log' -print
~~~

Behavior when a glob matches nothing can differ across Bash, zsh, and shell settings. Do not judge scope merely by reading the command; **inspect the actual result list**.

When iterating over multiple files, avoid:

~~~bash
# Fails on names containing spaces, tabs, or newlines.
for file in $(find ./logs -type f); do
    printf '%s\n' "$file"
done
~~~

In Bash and `find` supporting NUL, use `-print0`/`read -d ''` or pass directly via `find -exec ... {} +` when appropriate. For automated lists, newline is not a safe filename delimiter on Unix-like systems.

### 5.3. Filenames Starting with a Hyphen

~~~bash
# With tools supporting --, mark the end of options explicitly.
ls -l -- './-notes.txt'
~~~

`--` is supported by many tools, though not all CLIs. The `./` prefix also helps distinguish `-`-prefixed relative names from options in some cases. Check the conventions of the tool being called.

Never construct commands from user data and execute via `eval`:

~~~bash
# Unsafe with untrusted paths:
# eval "rm $untrusted_path"
~~~

Use quoted arguments and subprocess APIs taking argument lists where appropriate, so data is not re-parsed as shell syntax.

## 6. Symlinks, Canonical Paths, and Directory Boundaries

Suppose:

~~~text
/srv/app/reports/current -> /mnt/archive/2026

Logical path:
    /srv/app/reports/current/summary.csv
Resolvable path:
    /mnt/archive/2026/summary.csv
~~~

The path string looks like it resides under `/srv/app/reports`, yet operations can affect data in `/mnt/archive`. Checking `startswith("/srv/app/reports")` is therefore insufficient.

In environments with `realpath`:

~~~bash
# Example for an existing file with an environment-appropriate realpath.
realpath '/srv/app/reports/current/summary.csv'
~~~

The `realpath` tool and its flags differ across platforms; do not assume `realpath -m`, `readlink -f`, or `--` always exist in macOS/BSD/POSIX `sh`. Some modes require the object to exist; some modes allow non-existent components.

You must also account for **directory boundaries**: `/safe/report-old` shares the string prefix `/safe/report`, yet is not a child of it. When comparing after normalization, enforce a separator boundary and respect the filesystem's case-sensitivity rules.

| Mechanism | Impact on verification |
| --- | --- |
| Symbolic link | Name redirects to another path, possibly outside allowed root |
| Hard link | Two names point to the same inode; writing via one alters data visible from the other |
| Mount point | A directory may be an attachment point for another filesystem |
| Windows junction/reparse point | Can redirect paths at the OS level |
| UNC/network share | Depends on server, connectivity, and access permissions |
| Case sensitivity | Rules differ by OS/volume/directory |

For a destination file that **does not exist yet**, inspect the **real parent directory**, validate the basename, define the overwrite policy, and consider the possibility of another process creating the same filename.

## 7. Bash Example: Read-Only Check Within an Allowed Directory

The following script **neither deletes nor overwrites**. It accepts an allowed directory and a candidate file, resolves existing paths via `realpath`, and prints the result. Run on Bash with a compatible `realpath`; checks assume paths currently exist and the directory tree is not actively altered by an adversary during inspection.

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if (( $# != 2 )); then
    printf 'Usage: %s ALLOWED_DIR TARGET_FILE\n' "$0" >&2
    exit 2
fi

allowed_input=$1
target_input=$2

if [[ ! -d "$allowed_input" ]]; then
    printf 'Allowed directory unavailable: %s\n' "$allowed_input" >&2
    exit 1
fi

if [[ -L "$target_input" ]]; then
    printf 'Refusing symlink target: %s\n' "$target_input" >&2
    exit 1
fi

if [[ ! -f "$target_input" ]]; then
    printf 'Target must be a regular file: %s\n' "$target_input" >&2
    exit 1
fi

allowed_real=$(realpath "$allowed_input")
target_real=$(realpath "$target_input")

if [[ "$allowed_real" == '/' ]]; then
    printf 'Refusing filesystem root as allowed area\n' >&2
    exit 1
fi

# Require / after root to avoid falsely matching /safe-old.
case "$target_real" in
    "$allowed_real"/*) ;;
    *)
        printf 'Target outside allowed directory\n' >&2
        exit 1
        ;;
esac

printf 'Allowed root: %s\n' "$allowed_real"
printf 'Target file : %s\n' "$target_real"
printf 'Preflight passed; no file was modified\n'
~~~

Run with paths inside a prepared practice directory:

~~~bash
bash check_path.sh './practice-data' './practice-data/report.txt'
~~~

Limitations to understand:

- `-L` detects a symlink at the final input component; parent components may also be symlinks, which is why `realpath` is used to inspect the resolved path.
- `case "$target_real" in "$allowed_real"/*)` requires the file to lie **strictly beneath** the checked root, preventing prefix-matching bugs.
- `-f` and `realpath` operate at **call time**. Another process can alter paths right after the check.
- The script only prints results; **this preflight cannot be treated as a security boundary against race conditions**. When actually modifying sensitive data, use appropriate filesystem APIs that bind the opened object.
- `set -euo pipefail` aids certain Bash error checks yet has semantic exceptions; it does not replace explicit validation and error handling.

## 8. PowerShell: `LiteralPath`, `Resolve-Path`, and `WhatIf`

PowerShell has its own wildcard mechanisms:

- `-Path` can interpret wildcards such as `*`, `?`, and `[a-z]`.
- `-LiteralPath` treats the string as a literal path name on supporting cmdlets; useful when names contain square brackets.
- `Resolve-Path` locates paths through the provider. Results do not guarantee protection against symlinks, junctions, or changes between check and use.
- `-WhatIf` previews simulated effects for cmdlets supporting `ShouldProcess`; it is not a transaction or future-outcome guarantee.

Read-only example:

~~~powershell
$path = '.\reports\summary[final].csv'

if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
    throw "Target is absent or not a file: $path"
}

$item = Get-Item -LiteralPath $path -Force -ErrorAction Stop

$item | Select-Object FullName, Length, LastWriteTime, Attributes
Resolve-Path -LiteralPath $path
~~~

For files containing `[` or `]`, `-LiteralPath` prevents the name from being treated as a pattern. If the new destination does not yet exist, inspect the parent directory and file-creation rules instead of calling `Resolve-Path` on a non-existent file.

Previewing actions:

~~~powershell
# Only displays expected impact, does not delete.
Remove-Item -LiteralPath $item.FullName -WhatIf

# Only simulates moving.
Move-Item -LiteralPath $item.FullName -Destination '.\reviewed\summary[final].csv' -WhatIf
~~~

In real workflows, consider `-ErrorAction Stop` to catch cmdlet errors and `-Confirm` when confirmation is needed. Not every external command outside PowerShell supports `-WhatIf`.

**Boundary warning:** string comparison `$path.StartsWith($root)` can mistakenly accept `C:\Work\Project2` as a child of `C:\Work\Project`. Moreover, Windows junctions/reparse points can make a path look valid while going elsewhere. In directories exposed to adversarial changes, `Resolve-Path` plus string comparison alone is insufficient protection.

## 9. Previewing File Sets Before Batch Operations

For a task cleaning `.tmp` files, **inspect** the list first:

~~~bash
# Bash/GNU-like find: read-only.
root='./practice-logs'
find "$root" -type f -name '*.tmp' -print
~~~

If you expected 5 files and the command prints 500, re-check the root and filter conditions. With filenames containing newlines, `-print` makes record boundaries ambiguous; automated programs require NUL delimiters or directory-reading APIs.

In PowerShell:

~~~powershell
$root = '.\practice-logs'

Get-ChildItem -LiteralPath $root -File -Recurse |
    Where-Object { $_.Extension -eq '.tmp' } |
    Select-Object FullName, Length, LastWriteTime
~~~

To simulate:

~~~powershell
Get-ChildItem -LiteralPath $root -File -Recurse |
    Where-Object { $_.Extension -eq '.tmp' } |
    Remove-Item -WhatIf
~~~

Recursive traversal handles symlinks/junctions differently depending on PowerShell version, filesystem, and tool. Verify in your target environment. **Dry-run does not lock the file set:** another process can create or rename files after the preview step.

## 10. Verify Both Source and Destination When Copying/Moving

Checking only the source is not enough. You must know whether the destination is a file, directory, symlink, or non-existent name; whether it collides with important data; and whether permissions and storage location are right.

Bash preflight example for copying:

~~~bash
src='./data/input.csv'
dst='./output/input.csv'

printf 'Source: <%s>\n' "$src"
printf 'Destination: <%s>\n' "$dst"

if [[ ! -f "$src" ]]; then
    printf 'Source must be a regular file\n' >&2
    exit 1
fi

# Also consider a broken symlink at destination.
if [[ -e "$dst" || -L "$dst" ]]; then
    printf 'Destination already exists; stop for review\n' >&2
    exit 1
fi

if [[ ! -d "$(dirname "$dst")" ]]; then
    printf 'Destination parent unavailable\n' >&2
    exit 1
fi

printf 'Preflight only; no file copied\n'
~~~

This is only a point-in-time check, not yet checking symlinks in parent directories or races. For tasks requiring guaranteed non-overwriting, use **exclusive file-creation APIs** or appropriate transaction mechanisms rather than just running `Test-Path`/`-e` before operating.

Also decide upfront on overwriting, versioning, backups, hashes/checksums, disk capacity, and partial failure handling.

## 11. Exit Codes and Error Handling of Checks

In Bash:

~~~bash
if [[ -f "$target" ]]; then
    printf 'Target is a file\n'
else
    printf 'Target does not meet the expected condition\n' >&2
    exit 1
fi
~~~

`$?` holds the status of the most recent command and changes immediately after any subsequent command runs. For pipelines, exit code defaults to the last command; `pipefail` is supported in Bash and some shells, not universally in POSIX `sh`.

In PowerShell, use catchable errors when needed:

~~~powershell
try {
    $item = Get-Item -LiteralPath $path -ErrorAction Stop
    "Found: $($item.FullName)"
}
catch {
    Write-Error "Path inspection failed: $_"
    throw
}
~~~

`-ErrorAction Stop` promotes many non-terminating cmdlet errors into catchable terminating errors. When calling native executables, inspect `$LASTEXITCODE` according to the program's exit-code conventions; do not lump every non-zero code into one cause.

Audit logs should record host/environment, actor, source and destination paths, scope, file count, overwrite policy, and outcome. Protect logs if paths contain sensitive information.

## 12. Critical Limitation: TOCTOU

**Time-of-check to time-of-use (TOCTOU)** is a flaw where an object changes between check time and use time:

~~~text
T1: Script checks that /safe/data/file.txt is a regular file.
T2: Another process replaces a path component with a symlink.
T3: Script opens /safe/data/file.txt to write data.
~~~

The check result at T1 **does not guarantee** T3 accesses the same original object. Even a path passed through `realpath` can be swapped afterward.

For scenarios requiring safety against concurrent modification:

- Use APIs operating on **file descriptors/handles** bound to the opened object.
- When creating files without overwriting, use **exclusive** open/create flags if supported by the API.
- When strict confinement within a specific directory is required, use **directory-handle** APIs with appropriate no-symlink-follow policies.
- Use locking, snapshots, transactions, or versioning when operating on multiple objects where supported by the system.
- Run with least privilege to limit blast radius.

Preflights and previews remain operationally useful; they catch ordinary mistakes yet **do not by themselves provide atomic operations**.

## 13. Correctly Identifying Host, Shell, and Permissions

A path only has meaning within a specific execution environment. The same `/app/data` can be a host file, container filesystem, mounted volume, or remote SSH machine depending on context.

In Bash:

~~~bash
hostname
id
pwd -P
~~~

In Windows PowerShell:

~~~powershell
$env:COMPUTERNAME
[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
Get-Location
~~~

`WindowsIdentity` is Windows-specific. On PowerShell for Linux/macOS, use the platform's user-identification mechanisms. When dealing with WSL, containers, remote SSH, or UNC, inspect mount/share mappings and the executing account. A new shell tab or different `PATH` environment variable can also make a command invoke a different executable; use `command -v` or `Get-Command` to confirm which tool actually runs.

## 14. Mistakes to Avoid

| Mistake | Fix |
| --- | --- |
| Using empty/unvalidated variable as root for recursive commands | Validate inputs thoroughly, constrain directory, and print scope |
| Looking only at relative path string | Verify working directory where execution occurs |
| Omitting quotes on Bash pathnames | Quote variables and check wildcards/hyphen-prefixed names |
| Comparing only string prefix against allowed directory | Check canonical path, directory boundary, symlinks, and races |
| Using PowerShell `-Path` for names containing `[]` | Prefer `-LiteralPath` on supporting cmdlets |
| Assuming `-WhatIf` guarantees real execution | Treat preview as a check step, not an atomic commitment |
| Checking only the source file | Verify destination, parent, overwrite policy, and permissions |
| Using `eval` to concatenate paths into commands | Pass values as arguments, avoiding extra parsing passes |
| Forgetting current machine/container/SSH context | Verify host, user, namespace, and mounts |
| Failing to verify after operation | Cross-check data, exit codes, and logs |

## 15. Practice Scenarios

**Scenario A — Report with spaces.** You need to copy `./reports/annual summary.csv` to `./backup/annual summary.csv`. Outline checks for current directory, source, destination, quoting, and non-overwrite policy. Why is `-f` on the source file alone insufficient?

*Hint:* you must check the destination parent directory, colliding filenames, symlinks, permissions, and quote paths containing spaces.

**Scenario B — Cleaning temp files.** A script using `find ./logs -name '*.tmp'` works in the terminal, yet traverses the wrong directory when run on a schedule. How should root targeting be changed?

*Hint:* do not rely on an implicit working directory; pass/configure an explicit root, validate it, and print the list before acting.

**Scenario C — Symlink escaping root.** Given `/srv/safe/reports/latest -> /mnt/private` and `/srv/safe/reports/latest/summary.csv`. Why is checking that the string starts with `/srv/safe/reports` insufficient?

*Hint:* the physical path can traverse the symlink to `/mnt/private`; you must verify the real object and concurrent modification risks.

**Scenario D — PowerShell filename with square brackets.** Given `report[approved].csv`. Why can some commands with `-Path` pick the wrong target? Which parameter targets the exact file?

*Hint:* `-LiteralPath` avoids wildcard interpretation.

**Scenario E — Destination created between two steps.** A script checks that the destination file does not exist, yet another process creates it before the write command runs. Does the prior check protect the newly created data?

*Hint:* no; this is TOCTOU, requiring exclusive file-creation mechanisms or proper synchronization.

## 16. Short Checklist Before Pressing Enter

- [ ] Confirmed the exact **host, user, shell, and working directory**.
- [ ] Reviewed **source, destination, variable values, and wildcards**.
- [ ] Checked **file type, parent directory, existence, and permissions**.
- [ ] Considered **symlinks, junctions, mounts, recursive scope, and root boundaries**.
- [ ] Previewed **the exact target set** and understood whether the command overwrites or deletes.
- [ ] Established **backup, recovery, logging, and exit-code check policies** as needed.
- [ ] For sensitive data, accounted for **TOCTOU** and appropriate filesystem APIs.

**Conclusion:** a pathname is merely a reference to an object at one instant in time. Shells are effective for inspecting and orchestrating operations, but safety depends on verifying the environment, path, object, scope, and execution mechanism. For critical operations—especially in multi-process environments—combine explicit preflight checks with properly designed APIs and access controls.
