# Empty Entries, Duplicate Entries, and Non-Existent Directories

A program may run in your personal terminal yet report `command not found` in CI. Conversely, a command like `python` may run the **wrong version** even after you installed a newer one. In many cases, the cause lies not in the command syntax, but in the **`PATH`** environment variable: containing empty entries, repeated entries, deleted directories, or directories ordered unexpectedly.

In the **PATH and Command Lookup** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson focuses on three conditions—**empty entries, duplicate entries, and non-existent directories**—how they affect external program lookup in Bash, PowerShell, and CMD, and how to inspect and fix them without breaking your active environment. These practices directly support writing shell scripts, managing processes, configuring `PATH`, checking exit codes, and building reproducible automation.

## 1. Learning objectives

After this lesson, you can:

- Describe how `PATH` stores **a list of directories** and why directory **order** determines which program takes priority.
- Identify **empty entries**, **duplicate entries**, **non-existent directories**, and **inaccessible directories** in `PATH`.
- Explain the specific risk of an **empty entry in a Unix shell's PATH**, which can cause the current working directory to participate in command lookup.
- Distinguish `PATH` notation on Unix (`:`) and Windows (`;`), as well as differences among Bash, PowerShell, and CMD.
- Check where a command name actually points using `type`, `command -v`, `Get-Command`, or `where.exe`.
- Clean up `PATH` deliberately, preserving useful ordering, and verify in a child session before applying persistent changes.

## 2. What is `PATH` and when is it used?

`PATH` is an environment variable holding directories to **look up programs invoked by name without an explicit path**. For example, when typing `git --version`, the shell may need to find the `git`/`git.exe` executable across directories per platform rules.

On many Linux machines, its value looks like:

```text
/usr/local/bin:/usr/bin:/bin
```

On Windows, it typically looks like:

```text
C:\Tools\bin;C:\Windows\System32;C:\Windows
```

When the same program name appears in multiple directories, **search order** matters:

```text
Request: run tool
         │
         ▼
Check syntax, aliases, functions, builtins/cmdlets
according to active shell's rules
         │
         ▼ (if external program lookup is needed)
PATH = directory_A : directory_B : directory_C
            │            │           │
            ▼            ▼           ▼
       check at A   check at B   check at C
            │
    first matching file found
            ▼
       run program
```

This is only a **simplified model**. Bash can remember previously invoked command paths in a hash table; PowerShell prioritizes aliases, functions, and cmdlets ahead of external programs; Windows has its own file and extension lookup rules, where `PATHEXT` may participate. Thus, **`PATH` is not the entire command resolution mechanism**.

A path containing `/` in Bash, such as `./tool` or `/opt/bin/tool`, **does not need to search `PATH` directories** to locate that file itself. In PowerShell, use `./tool` or `.\tool.exe` when intentionally invoking a file in the current directory. Calling by explicit path helps avoid certain name conflicts.

## 3. Three issues to distinguish

| Condition | Unix example | Core meaning | Common consequence |
| --- | --- | --- | --- |
| **Empty entry** | `:/usr/bin`, `/usr/bin:`, `/bin::/usr/bin` | A directory component containing zero characters | In many Unix shells, an empty entry denotes the **current directory**; risky when invoking commands by name |
| **Duplicate entry** | `/usr/bin:/bin:/usr/bin` | A directory appears multiple times | Usually redundant, harder to read, can waste lookup checks |
| **Non-existent entry** | `/opt/old-tool/bin:/usr/bin` | Value points to a deleted, moved, or unmounted directory | Programs will not be found there; previously installed tools may become unreachable |

All three issues can occur at once:

```text
PATH=/opt/old/bin::/usr/bin:/usr/bin:
     └─ missing ─┘ └ empty └──┬───┘
                              └ duplicate
                                      └ trailing empty entry
```

Note: a **non-existent directory** differs from an **existing directory that lacks the requested command**, and also differs from an **executable file that is present yet lacks permission to run**. The three cases require different checks and fixes.

## 4. Empty entries in `PATH`: why pay special attention on Unix?

In Bash and many Unix/POSIX environments, **an empty component** when splitting `PATH` is interpreted as the **current working directory** during external program lookup.

Example:

```bash
# Leading : creates a leading empty entry
PATH=':/usr/bin:/bin'

# Two consecutive : create an empty entry in the middle
PATH='/usr/bin::/bin'

# Trailing : creates a trailing empty entry
PATH='/usr/bin:/bin:'
```

In these examples, the empty entry does not mean “simply skip this slot”. It can cause the shell to treat the current directory as **a place to search for programs**. Position matters too: a leading empty entry can cause program names in the current directory to be tried **before** system directories.

**Risk:** if you are inside an untrusted directory and type a common command name, a same-named file in that directory could be selected depending on `PATH` order and execute conditions. Command lookup via `PATH` is one reason scripts should use a clearly chosen `PATH` value when running sensitive tasks.

Having an empty entry does not mean the wrong file will always run: aliases/builtins may take precedence, execute permissions are still checked, and lookup behavior depends on the shell. Still, **never introduce empty entries unintentionally**, especially in automation.

### 4.1. A dot `.` also puts the current directory in `PATH`

```bash
PATH='.:/usr/bin:/bin'
```

The `.` entry is not empty, yet it also represents the **current working directory**. Therefore, checking only for empty entries is not enough to conclude `PATH` has no current-directory-dependent search points.

Relative entries like `bin` or `../tools` can also shift lookup targets when a process changes directories. For scripts requiring reproducible behavior, prefer **verified absolute paths**.

### 4.2. Testing safely with a child Bash session

Do not modify the `PATH` of your active working terminal just to test. Use a non-interactive child Bash session:

```bash
# Resolve the Bash binary from the current environment first, avoiding
# re-looking up the program name under a test PATH with a leading empty entry.
bash_path=$(type -P bash) || exit 1

# PATH is set only for the child Bash session
PATH=':/usr/bin:/bin' "$bash_path" --noprofile --norc -c '
  printf "Child PATH: <%s>\n" "$PATH"
  printf "Current directory: %s\n" "$PWD"
'
```

This example **only prints information** and invokes Bash via a path determined **before** testing a `PATH` with an empty entry. `type -P bash` finds Bash under the initial `PATH`; when invoking a critical tool in automation, verify the real path and choose executables from trusted locations.

**Important:** single quotes around the script snippet prevent the parent shell from expanding `$PATH` and `$PWD` prematurely; they are evaluated **inside the child Bash**. Never use `eval` or concatenate untrusted input to construct test commands.

## 5. Windows: `;`, current directory, and `PATHEXT`

On Windows, directories in `PATH` are normally separated by a **semicolon `;`**, for example:

```text
C:\Tools\bin;;C:\Windows\System32;
```

This string has two **empty components**, yet **you must not apply Unix Bash's “empty entry = current directory” interpretation verbatim to every Windows tool**. CMD, PowerShell, Windows program lookup APIs, and individual applications can handle command lookup differently. CMD/Windows also has current-directory search rules **outside** normal `PATH` entries.

Therefore, treat empty entries in Windows `PATH` as **configuration worth inspecting and cleaning up if unintended**, without relying solely on them to infer exact `cmd.exe` or PowerShell search order.

In addition to `PATH`, Windows has **`PATHEXT`**, listing extensions that can be used when calling a program by short name, such as `.COM`, `.EXE`, `.BAT`, `.CMD`:

```powershell
$env:PATH
$env:PATHEXT
```

If two directories contain same-named files with different extensions, which tool gets selected can depend on path order, extension, invocation style, and shell rules. Never equate outputs of `where.exe`, `Get-Command`, and a Bash shell in WSL.

**In PowerShell**, the current directory is not automatically searched when typing just a filename like `mytool.exe`; normally `.\mytool.exe` is needed to run a file in the current directory. This helps prevent accidentally running duplicate-named files in the working directory.

## 6. Duplicate entries: easy to notice, yet not always the same directory

Example:

```text
/usr/local/bin:/usr/bin:/usr/local/bin:/bin
```

The `/usr/local/bin` entry appears twice verbatim. If lookup already selects programs at the earlier position, adding the exact same directory again **creates no new priority**.

However, there are at least three notions of “duplicate”:

| Duplicate type | Example | What to consider |
| --- | --- | --- |
| **Verbatim duplicate** | `/usr/bin` and `/usr/bin` | Easy to detect; later occurrences can usually be removed |
| **Different spelling, possibly same location** | `/usr/bin` and `/usr//bin` | Requires path normalization to confirm |
| **Two different paths pointing to a shared place** | A real path and a symlink to it | Must resolve symlinks/mounts to know if physical location is identical |

On Windows, `C:\Tools\bin` and `c:\tools\BIN` typically point to the same place on standard NTFS filesystems, though exceptions exist depending on configuration and filesystem. **Do not blindly lowercase all paths on all platforms**, because some filesystems are case-sensitive.

### 6.1. Duplicates do not necessarily cause wrong results

Repeated directories may simply make `PATH` long and hard to read. In many cases, users **do not notice an error** because the program is still found at the first occurrence. Still, several consequences matter:

- Repeated `PATH` additions from profiles/scripts can accumulate more and more duplicate entries.
- Configuration history becomes hard to follow, especially when an old entry is prepended and a new one appended.
- If an application's `PATH`-handling logic differs from the shell's, duplicate lists complicate debugging.
- When `PATH` grows overly long in constrained environments, launching processes or updating variables can hit limits.

In a safe cleanup, **preserve the first occurrence** of each verified duplicate, because reordering or sorting alphabetically can change which program takes priority.

## 7. Non-existent entries: when configuration precedes or outlives installation

Common example:

```text
/opt/old-sdk/bin:/usr/local/bin:/usr/bin
```

If `/opt/old-sdk/bin` was deleted, that entry no longer provides any programs. Causes may include:

- An SDK/compiler was uninstalled or upgraded and the install path changed.
- The path belongs to a network share, WSL mount, USB drive, or directory present only when a service is running.
- A profile script adds a directory intended to **be created later**, yet it does not exist right now.
- A `PATH` config was copied from another machine with a different directory layout.
- Directory permissions changed so the directory exists yet the current user cannot traverse it.

**Do not automatically delete every non-existent entry immediately.** An entry may intentionally reference a tool directory created in a later step, or a network mount attached only when needed. Trace the configuration source and purpose before making permanent edits.

### 7.1. Directory exists yet cannot be used

An entry can pass a “directory exists” check yet still **lack the desired command**, or lack access permissions. On Unix:

```bash
directory='/opt/example/bin'

if [ -d "$directory" ]; then
  printf 'Directory exists: %s\n' "$directory"
else
  printf 'Not an existing directory: %s\n' "$directory"
fi
```

`-d` checks whether the path is recognized as a directory. It **does not prove files inside it are executable**, nor does it distinguish causes such as permissions, mounts, or broken symlinks. Check permissions and the actual command next when diagnosing.

## 8. Reading `PATH` in Bash without dropping empty entries

To detect leading, middle, and trailing empty entries, **never write a parser that splits on spaces**. Directories can contain spaces; `PATH` uses `:` as its separator on Unix.

An audit method in Bash (without modifying the variable):

```bash
# Iterate over each PATH component, preserving trailing empty entries
rest=$PATH
index=0

while :; do
  case "$rest" in
    *:*)
      entry=${rest%%:*}
      rest=${rest#*:}
      has_more=yes
      ;;
    *)
      entry=$rest
      has_more=no
      ;;
  esac

  index=$((index + 1))

  if [[ -z $entry ]]; then
    printf '[%02d] EMPTY ENTRY: searches current directory\n' "$index"
  elif [[ -d $entry ]]; then
    printf '[%02d] Directory exists: %q\n' "$index" "$entry"
  else
    printf '[%02d] Missing/inaccessible: %q\n' "$index" "$entry"
  fi

  [[ $has_more == yes ]] || break
done
```

Key points to understand:

1. `${rest%%:*}` extracts everything before the first `:`; `${rest#*:}` drops that prefix and the separator.
2. If the string ends with `:`, the loop runs one more iteration to capture the **trailing empty entry**.
3. `[[ -d $entry ]]` checks directory existence; test expressions inside `[[ ... ]]` do not undergo word splitting like regular commands.
4. `%q` in Bash's `printf` builtin prints paths in shell-escaped form, revealing spaces or hard-to-see characters.
5. If `PATH` is unset or empty, the script still reports one empty component; that is a **representation for auditing the string**, while actual behavior depends on the shell and context.

The code above uses **Bash** syntax, not pure POSIX `sh`. Run it in Bash when using `[[ ... ]]` and `%q`.

### 8.1. Detecting verbatim duplicates in Bash

In Bash, you can use an array to preserve both empty entries and spaces. The snippet below splits the string and flags entries appearing **a second or subsequent time**:

```bash
entries=()
rest=$PATH

while :; do
  case "$rest" in
    *:*) entry=${rest%%:*}; rest=${rest#*:}; more=yes ;;
    *)   entry=$rest;      more=no ;;
  esac
  entries+=("$entry")
  [[ $more == yes ]] || break
done

for ((i = 0; i < ${#entries[@]}; i++)); do
  for ((j = 0; j < i; j++)); do
    if [[ ${entries[i]} == "${entries[j]}" ]]; then
      printf 'Entry %d is a verbatim duplicate of entry %d: %q\n' \
        "$((i + 1))" "$((j + 1))" "${entries[i]}"
      break
    fi
  done
done
```

This result confirms only **string equality**, without checking symlinks, casing, or relative paths resolving to the same directory. It is suitable for a quick configuration scan before investigating trickier cases.

### 8.2. Bash checks you should know

```bash
# Inspect active PATH without modifying its value
printf 'PATH=%s\n' "$PATH"

# See all definitions Bash recognizes for git
type -a git

# See the prioritized Bash command type (if any)
type -t git

# Find external executable path along PATH in Bash
type -P git

# Shell lookup; may return builtin/function/alias name, not just a file
command -v git
```

`type -a`/`type -P` help when you suspect one program version is shadowed by another. `which git` does not always reflect shell aliases or functions, since `which` is often a standalone program with different lookup rules.

Some Bash sessions remember program locations in a **hash table** to speed up lookups. You can check with `hash` or refresh with `hash -r` when diagnosing changes to `PATH` or file locations. In Bash, reassigning `PATH` normally clears this table; do not blame every lookup failure on caching before checking `PATH` and real files.

## 9. PowerShell: inspecting PATH appropriately for the platform

PowerShell can run on Windows, Linux, or macOS. Obtain the path separator from the platform API:

```powershell
[IO.Path]::PathSeparator
$env:PATH
```

Typically, the result is `;` on Windows and `:` on Unix. Use `Test-Path -LiteralPath` to check **exact paths**, avoiding accidental interpretation of wildcard characters.

### 9.1. Listing empty, duplicate, and non-existent entries

The example below only reads the `PATH` value of the **current PowerShell process**:

```powershell
$rawPath = [Environment]::GetEnvironmentVariable('PATH', 'Process')
if ($null -eq $rawPath) { $rawPath = '' }

$separator = [IO.Path]::PathSeparator
$entries = $rawPath.Split(
    [char[]]@($separator),
    [StringSplitOptions]::None
)

$onWindows = [Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT
$comparer = if ($onWindows) {
    [StringComparer]::OrdinalIgnoreCase
} else {
    [StringComparer]::Ordinal
}
$seen = [System.Collections.Generic.HashSet[string]]::new($comparer)

$report = for ($index = 0; $index -lt $entries.Count; $index++) {
    $entry = $entries[$index]
    $isEmpty = $entry.Length -eq 0
    $isDuplicate = -not $seen.Add($entry)
    $exists = (-not $isEmpty) -and (Test-Path -LiteralPath $entry -PathType Container)

    [pscustomobject]@{
        Position  = $index + 1
        Directory = if ($isEmpty) { '<empty entry>' } else { $entry }
        Empty     = $isEmpty
        Duplicate = $isDuplicate
        Exists    = $exists
    }
}

$report | Format-Table -AutoSize
```

Meaning of results:

- `Empty=True`: component has zero characters, including at the start or end of the string.
- `Duplicate=True`: duplicate string per the chosen comparer; e.g., case-insensitive on Windows and case-sensitive on Unix.
- `Exists=True`: path checked is a directory in the current context.

This is an **audit report**, not an algorithm to auto-fix every environment. Windows can have case-sensitive directories on some filesystems; even a platform-appropriate comparer does not prove two physical directories are identical. Entries with unexpanded variables, relative paths, or symlinks require separate review.

### 9.2. How does PowerShell select a command name?

```powershell
# Inspect all same-named command types, including alias/function/cmdlet/application
Get-Command -Name git -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source

# View only external applications PowerShell finds
Get-Command -Name git -CommandType Application -ErrorAction SilentlyContinue |
    Select-Object Name, Source

# On Windows: where.exe searches files, does not replace Get-Command
where.exe git
```

`where.exe` is a Windows program; it may not exist in PowerShell on Unix. In PowerShell, typing `where` is usually an alias for `Where-Object`, not the executable finder. Use `Get-Command` to verify the **command actually resolved by the shell**.

### 9.3. Testing a new `PATH` without persistently editing the PowerShell session

To test a `PATH` change in the **same PowerShell process**, save the old value and restore it in `finally`:

```powershell
$oldPath = $env:PATH
try {
    # Example only: on Windows, these paths need to exist.
    $env:PATH = 'C:\Windows\System32;C:\Windows'
    Get-Command -Name where.exe -ErrorAction SilentlyContinue
}
finally {
    $env:PATH = $oldPath
}
```

This example is for Windows; it alters `PATH` **only during execution of the `try` block**. In an automated pipeline, a stricter approach is spawning a **child process with its own environment variables** rather than mutating the environment of a shell serving other tasks.

If you need to pass a short `PATH` to a child PowerShell process, configure `System.Diagnostics.ProcessStartInfo` and the child environment; this leaves the parent environment untouched. Never treat setting `$env:PATH` as a permanent profile edit.

## 10. CMD: reading PATH and cross-checking `where.exe` output

In Command Prompt (CMD) on Windows:

```bat
echo %PATH%
where.exe git
echo %PATHEXT%
```

`where.exe` reports matching files found by that utility along applicable paths; **it does not list CMD internal commands** like `cd`, `dir`, or `set`. If `where.exe git` returns multiple results, their order and filenames help investigate external program conflicts.

Inside a `.bat` or `.cmd` file, you can temporarily alter variables and restore prior state using:

```bat
@echo off
setlocal
set "PATH=C:\Windows\System32;C:\Windows"

echo Testing PATH: %PATH%
where.exe where.exe

endlocal
```

This snippet is for Windows with standard directories; `setlocal` scopes changes **to the batch session** and does not automatically clear all prior environment variables.

Note: CMD expands `%PATH%` at parse time. Inside parenthesized command blocks `(...)`, `%PATH%` can be captured **before statements inside execute**; that differs from how the OS consults `PATH` when launching programs. To inspect updated variables inside a block step by step, look into `EnableDelayedExpansion` and `!PATH!`, taking care with data containing `!`.

## 11. Cleaning up PATH: targeted fixes while preserving right order

A safe four-stage workflow:

1. **Observe:** record current `PATH` and where command names point; flag empty entries, duplicates, and missing directories.
2. **Verify:** trace where each entry is added (shell config, profile, installer, service, or CI); determine whether a missing directory is only temporarily absent.
3. **Test in a child session or reversible block:** construct the chosen directory list; avoid empty entries and verify key commands.
4. **Update the config source only after tests pass:** keep the prior config for rollback and launch a fresh session to verify.

When removing duplicates, **keep the earliest occurrence** if both entries are verified as truly equivalent. Never sort directories alphabetically; order is part of the program-selection policy.

### 11.1. Bash example: building a curated PATH for a single command

```bash
# Test inside a subshell; does not modify parent Bash PATH
(
  PATH='/usr/local/bin:/usr/bin:/bin'
  export PATH

  printf 'Test PATH: %s\n' "$PATH"
  type -a git || printf 'git not found in test PATH\n'
)
```

These paths are common Unix examples and may differ on your machine. Never copy values blindly into your profile if those directories do not match your tools.

**If you need to remove specifically empty entries**, remember these two configurations are not equivalent:

```text
# Has a leading empty entry
:/usr/bin:/bin

# Has no empty entry
/usr/bin:/bin
```

Blind transformations like `PATH="${PATH//::/:}"` can collapse some middle empty entries yet **fail to clean** leading and trailing empty entries properly; they also miss duplicates or missing directories. Base edits on per-entry audit results and use an intentional directory list.

### 11.2. Never blindly delete entries needed by system tools

An overly short `PATH` can break invocations of `git`, `python`, compilers, or system utilities by name. Windows typically needs system directories to run standard utilities; Unix shells may need `/usr/bin` and `/bin` (depending on layout).

Do not delete a `PATH` entry merely because a one-time check reported non-existent, if it is an intentional mount initialized on demand. Also never rely on one “standard” `PATH` template across all Windows, macOS, Linux, WSL, or container environments.

## 12. Bugs caused by multiple coexisting program versions

Suppose two directories contain the same program:

```text
/opt/tool-v1/bin:/opt/tool-v2/bin:/usr/bin
```

When invoking `tool`, the shell tends to find `/opt/tool-v1/bin` first, even though the user thinks they are running v2. **Changing the order** changes behavior; removing a verbatim duplicate of v1 will not help if v1 still sits at the front of the list.

To diagnose:

**Bash:**

```bash
type -a tool
type -P tool
```

**PowerShell:**

```powershell
Get-Command tool -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source
```

Once you know which binary is selected, check the **program's own version** using its syntax (e.g., `git --version`), then fix the configuration at the right source. Note that a version manager may place a **shim** (intermediary file) in `PATH`; in that case the found path is the shim, while the final program is chosen by another rule.

## 13. PATH in WSL, containers, and CI

Each environment can have a different `PATH`:

- **WSL:** Bash inside Linux sees `PATH` with `:`; some WSL setups may import converted Windows path entries. A non-existent Windows entry or unavailable mount does not automatically turn into a valid Linux directory.
- **Containers:** `PATH` can be configured in the image, Dockerfile, entrypoint, or runtime. A `PATH` directory on the host does not necessarily exist inside the container.
- **CI:** Runners, jobs, and individual steps can set separate `PATH` values. Tools installed in a previous step may need paths exported via the runner's mechanism; do not assume every step inherits every change from an earlier shell.
- **SSH:** Upon connecting to a remote host, the remote profile/login shell and OS determine that session's `PATH`; you cannot infer a server's `PATH` from your laptop's `PATH`.

A `command not found` error must be diagnosed **right where the command fails**, not only in your development terminal. Where possible, print a bounded report showing `PATH` entries and key command lookups; avoid dumping the full job environment, which may contain secrets.

## 14. Quick diagnostic table

| Symptom | Possibilities | Priority check |
| --- | --- | --- |
| Command runs wrong old version | Old directory precedes new directory in `PATH` | `type -a`, `Get-Command -All`, compare versions |
| `PATH` starts/ends with `:` on Unix | Empty entry present, may search current directory | Audit components, remove unintended empty entries |
| `PATH` has `::` on Unix | Middle empty entry | Split accurately per entry; never split on spaces |
| `PATH` has `;;` on Windows | Empty entry between `;` | Inspect per Windows separator; check shell lookup rules |
| Same directory appears multiple times | Profile, installer, or script adds repeatedly | Compare first occurrence, locate configuration source |
| Path of uninstalled SDK present | Stale entry in old config, directory gone | Check files/directories and SDK purpose |
| Works in terminal yet fails in CI | Different job `PATH` or install step did not export PATH | Print `PATH`/lookup inside failing job |
| `where.exe` finds a file yet PowerShell runs something else | Alias, function, cmdlet, or precedence rules | Use `Get-Command -All` |
| `command -v` succeeds yet prints no file path | Name is a builtin, function, or alias | Use `type -a` / `type -P` in Bash |
| Directory exists yet command still fails | No matching file, permissions, typo, or missing extension | Check actual file, permissions, `PATHEXT`/shell |
| After changing directory, same command name resolves differently | `PATH` contains empty entry, `.`, or relative path | Inspect working-directory-dependent entries |

## 15. Worked exercises

### Exercise 1 — Counting empty entries on Unix

Given:

```text
PATH=:/usr/bin::/bin:
```

**Question:** How many entries are there, how many are empty, and at which positions?

**Answer:** There are **5 entries**: position 1 is empty, position 2 is `/usr/bin`, position 3 is empty, position 4 is `/bin`, and position 5 is empty. In Bash/Unix, these empty entries can bring the current directory into the search path.

### Exercise 2 — Distinguishing duplicates vs. order

Given:

```text
PATH=/opt/sdk/bin:/usr/bin:/opt/sdk/bin:/usr/local/bin
```

**Question:** If you remove the verbatim duplicate while keeping initial priority, what is the new PATH?

**Answer:**

```text
/opt/sdk/bin:/usr/bin:/usr/local/bin
```

Keep the first occurrence of `/opt/sdk/bin` and drop the second occurrence. You still cannot conclude whether `/opt/sdk/bin` exists or remains valid without checking the actual filesystem.

### Exercise 3 — Must a non-existent entry always be deleted?

`PATH` contains `/mnt/company-tools/bin`, yet at check time `-d` returns `false`.

**Question:** Should this entry be deleted from the profile automatically?

**Answer:** Not enough basis. It could be a network mount present only when connected to VPN or during a deployment stage. Verify the **configuration source and purpose**; only if the directory has been permanently removed should you edit the appropriate config source.

### Exercise 4 — Why is `which` not enough?

In Bash, a user has a function named `git` calling a wrapper script, yet `which git` returns `/usr/bin/git`.

**Question:** Which command reveals what `git` currently invokes?

**Answer:** Run `type -a git` to list the function along with external definitions/files recognized by Bash; use `type -t git` to inspect the prioritized type. As a separate program, `which` does not necessarily know the current shell's functions.

### Exercise 5 — Empty entries and the current directory

Given `PATH=':/usr/bin:/bin'` in Unix Bash. You change from a trusted project directory to a downloads folder.

**Question:** What changes even though the `PATH` value itself did not change?

**Answer:** **The directory represented by the leading empty entry changes with your working directory**. Consequently, a same-named program in the new directory can be tried before system directories. To reduce risk, remove unintended empty entries and use explicit paths for important tools.

### Exercise 6 — Do Bash and PowerShell use the same PATH separator?

On a Windows machine running PowerShell and a WSL Bash session, a user wants to split `PATH`.

**Question:** Should `-split ':'` be applied as-is in Windows PowerShell?

**Answer:** No. Windows uses `;` as its PATH separator in normal process environments; WSL/Linux Bash typically uses `:`. In PowerShell, use `[IO.Path]::PathSeparator` to pick the separator matching the active platform.

### Exercise 7 — Verifying configuration fixes

You remove verbatim duplicates and an empty entry from a test `PATH`. Afterward, `git --version` still works.

**Question:** Is that enough to confirm there are no side effects?

**Answer:** Not yet. Test the **full set of actually important commands** in the workflow, check resolved paths via `type`/`Get-Command`, test scripts invoking helper tools, and test in CI/production environments. One working command does not prove every required program is still discoverable.

## 16. Takeaways

- **Empty entries** can appear at the beginning, middle, or end of `PATH`; in Bash/Unix, they often cause the **current working directory** to participate in command lookup, so remove them when unintended.
- **Duplicate entries** are usually redundant; when deduplicating, preserve **order and the first occurrence**. String comparison alone does not prove two paths refer to the same physical directory.
- **Non-existent entries** may be stale config or temporary mounts. Verify their source before permanent removal; distinguish non-existence from lack of permissions or absence of the program.
- **Bash, PowerShell, and CMD have distinct lookup rules**; `PATH` uses `:` on Unix and `;` on Windows. Verify using `type -a`, `type -P`, `Get-Command -All`, or `where.exe` matching the shell.
- When modifying `PATH`, **test in a child environment, verify the resolved program, preserve required ordering**, and only then update the configuration source so scripts stay safe and reproducible.
