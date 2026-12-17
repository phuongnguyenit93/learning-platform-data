# The Shell's Command Location Cache

You just installed a new tool, updated a symlink to a new release, or replaced an executable, yet typing the command name in Bash still runs the old version or reports file not found. One cause to investigate is the shell's **command location cache (command hash table)**: after locating the path of an external program, Bash can remember that path so subsequent invocations do not have to scan every directory in `PATH` again.

This lesson belongs to the **PATH and Command Lookup** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. Understanding command lookup caching helps you diagnose “installed it yet still runs the old version” scenarios, distinguish aliases/functions/builtins from external programs, use `hash` and `PATH` deliberately, and write verifiable automation scripts in Bash and PowerShell.

> **Scope limitation:** Commands such as `hash -t`, `hash -d`, `hash -r`, `hash -p`, and `shopt -s checkhash` in this lesson are **Bash** mechanisms. Zsh, POSIX `sh`, PowerShell, and `cmd.exe` have their own command lookup rules or caching mechanisms. Do not apply Bash cache-clearing operations to every shell.

## 1. Learning objectives

After this lesson, you can:

- Describe how Bash looks up commands and why it remembers the paths of **external programs**.
- Distinguish the command location cache from **shell history**, **aliases**, **functions**, operating system file caches, and program runtime data.
- Use `type`, `command -v`, `hash`, and `PATH` to determine which program is actually invoked.
- Inspect, delete one entry, clear all entries, or pre-populate a path in the hash table using Bash options.
- Explain what happens when `PATH` changes, when an executable is moved, or when a symlink is updated.
- Reproduce and resolve a stale command path error in an isolated test environment.
- Compare troubleshooting approaches in PowerShell/Windows and avoid confusing the `where` command with Bash's lookup tools.

## 2. Before caching, the shell must locate the command

When entering:

~~~bash
git status --short
~~~

Bash does not simply take the string `git` and hand it straight to the operating system. First it must determine **what kind of command `git` is**.

A high-level model for a typical command:

1. The shell parses the command line; aliases may be expanded while **reading** the statement.
2. If syntax and name match, the shell may execute a defined **function**.
3. The shell checks for a matching **builtin**, such as `cd`, `export`, `hash`, or `printf`.
4. If it needs to run an external program using a name **without `/`**, Bash applies search rules involving `PATH`, and when hashing is enabled, may use a **remembered path**.
5. The shell creates or replaces the appropriate process context and passes arguments to the selected program.

This order is an educational model of typical Bash behavior; reserved keywords, shell functions, aliases, disabled builtins, explicit-path invocations, and shell options have more detailed rules. Do not assume every leading word forces the shell to scan `PATH`.

**`PATH`** is an environment variable typically containing a list of directories to search for programs, separated by `:` on Unix:

~~~bash
printf '%s\n' "$PATH"
~~~

Illustrative example:

~~~text
/home/lan/.local/bin:/usr/local/bin:/usr/bin:/bin
~~~

When looking up an external command named `mytool`, Bash can check locations in `PATH` directory order. The first eligible entry usually determines which program runs.

### What is recorded in the cache?

For external programs, Bash's cache primarily maps:

~~~text
Command name      Resolved path
-----------------------------------------------
git               /usr/bin/git
python3           /usr/local/bin/python3
mytool            /home/lan/.local/bin/mytool
~~~

This is the **path to the program**, not a copy of the executable file, not the output of `git`, and not the PID of a running process.

## 3. What is the command cache and how does it help?

If every invocation of `git` had to scan numerous directories in `PATH`, the shell would repeat the search even though the program's location rarely changes. **Command hashing** is an optimization: after the first match, the shell can store the name and resolved path for fast lookup on subsequent calls.

~~~mermaid
flowchart TD
    A["Bash receives external command by name: mytool"] --> B{"Valid entry in hash table?"}
    B -->|Yes| C["Use remembered path"]
    B -->|No| D["Search across PATH directories"]
    D --> E{"Matching program found?"}
    E -->|Yes| F["May save name → path in hash table"]
    E -->|No| G["Report command not found / handle per config"]
    C --> H["Attempt to launch program"]
    F --> H
~~~

In Bash, command hashing is enabled by default in standard configurations. You can check its status via the `hashall` option (the `-h` flag of `set`):

~~~bash
set -o | grep '^hashall'
~~~

If you see `hashall on`, remembering program locations is enabled. Do not confuse `hashall` with cryptographic hash functions or `git hash-object`: here “hash” refers to the data structure used to look up command names.

**The cache belongs only to the corresponding shell session.** Two terminals running two different Bash processes can store different entries. Clearing the hash table in one shell does not clear the tables of other shells, does not change `PATH`, and does not alter executable files on disk.

## 4. Checking whether a command is an alias, function, builtin, or file

Before suspecting a stale cache, identify the **command type**. In Bash:

~~~bash
type -a git
type -a cd
type -a python3

command -v git
command -V git
~~~

| Tool | Question it helps answer |
| --- | --- |
| `type -a NAME` | All ways Bash recognizes `NAME`: alias, function, builtin, files across found locations |
| `type NAME` | How Bash classifies the command in its current state; can indicate a hashed path |
| `command -v NAME` | How the shell recognizes the command; useful for availability checks, though it can reflect alias, function, builtin, or hash |
| `command -V NAME` | More verbose description of how the command is recognized |
| `hash -t NAME` | Prints the **stored path** for `NAME` in Bash's hash table, if present |

Example:

~~~bash
type -a git
hash -t git
~~~

If `hash -t git` reports no entry, that **does not prove** Git is not installed or missing from `PATH`. Bash might not have executed the command yet, the entry may have been cleared, hashing may be disabled, or the command may be resolved via another mechanism.

### Why is `which` not the final answer?

On many Unix systems, `which git` is a separate program searching paths according to its own environment. It may **not understand** aliases, functions, or Bash's internal hash table. Thus:

~~~bash
which git
type -a git
hash -t git
~~~

can display different results without any system error. When the question is “**What will the current Bash session actually run?**”, builtins like `type` and `command -V` generally reflect Bash's state better than `which`.

## 5. Bash's `hash` command

Bash provides the `hash` builtin to inspect and manage the command location cache.

### Viewing all stored entries

~~~bash
hash
~~~

With no arguments, `hash` usually displays remembered program paths along with hit counts in Bash's format. If the table has no entries yet, Bash may report the hash table is empty. Exact output depends on the session and Bash version.

### Viewing the stored location of one name

~~~bash
hash -t git
~~~

`hash -t NAME` displays the path associated with an **existing entry in the table**. It does not guarantee a fresh scan of `PATH` from scratch.

### Proactively adding a location via command lookup

~~~bash
hash git
hash -t git
~~~

`hash git` instructs Bash to remember the resolved path under current rules. This is useful when you want to observe cache state even before executing Git in the session.

### Removing a single entry

~~~bash
hash -d git
~~~

`hash -d NAME` removes `NAME` from the table. If no such entry exists, the command may return an error status. After removal, the next invocation of Git by name may search `PATH` again.

### Clearing the entire location table

~~~bash
hash -r
~~~

`hash -r` **forgets all remembered program locations in the current Bash session**. It does not clear command history, does not modify `PATH`, does not reinstall programs, and does not clear caches of other terminals.

### Associating a name with a path you specify

~~~bash
hash -p /opt/tools/mytool mytool
hash -t mytool
~~~

`hash -p PATHNAME NAME` adds a mapping with a path you supply **without requiring Bash to search `PATH` order**. This is a diagnostic and deliberate control tool; it can cause a command name to run a path other than the first match in `PATH`. Do not use it as an unverified “quick fix”, especially for sensitive commands.

| Command | Meaning |
| --- | --- |
| `hash` | List recorded entries |
| `hash git` | Look up and record Git's location |
| `hash -t git` | View the path currently recorded for Git |
| `hash -d git` | Remove only the Git entry |
| `hash -r` | Clear all recorded mappings |
| `hash -p /path/tool tool` | Map `tool` to a pre-selected path |

## 6. What happens when `PATH` changes?

In Bash, **changing the value of the `PATH` variable causes Bash to clear hashed paths**. Therefore, the claim “every time you edit PATH you must run `hash -r`” is **not accurate as a mandatory Bash rule**.

Example:

~~~bash
PATH="$HOME/.local/bin:$PATH"
export PATH
~~~

Bash normally updates PATH while clearing the path hash table upon noticing that PATH's value changed. The next invocation by program name can then be resolved using the new order.

Still, separate these situations:

1. **`PATH` changed:** Bash normally clears the hash table automatically; remaining errors may be a wrong PATH, a missing command, or another same-named program preceding it.
2. **An executable in a `PATH` directory was moved or deleted:** `PATH` did not necessarily change, so the old mapping may no longer be valid.
3. **A symlink at the same hashed path was updated:** the cache still stores the **path**, yet the target that path points to may have changed; `hash -r` does not revert to the old version.
4. **An external program's contents were modified at the same path:** the cache is still accurate regarding the path string; the issue lies in the file itself or its runtime.
5. **An alias or function shares the same name:** prioritized alias/function matching can make clearing the hash table **irrelevant to which command runs**.

When a command still runs the wrong version after editing PATH, check both directory order and the alias/function layer rather than merely repeating `hash -r`.

### Current directory in PATH

In Bash/Unix, putting an empty element or `.` in PATH can make the shell look for programs in the **current directory**. This creates risk when you `cd` into an untrusted directory and invoke a common command name.

Never routinely add `.` to PATH, especially near the front of the list. Use `./script.sh` when you **intentionally** want to run a file in the current directory, and ensure that file is trustworthy.

## 7. When stale mappings cause errors: `hash -r` and `checkhash`

Suppose Bash previously cached:

~~~text
mytool -> /opt/app/old/bin/mytool
~~~

Later the old binary is deleted while a new version sits at `/opt/app/new/bin/mytool`, with both directories still present in `PATH`. Because `PATH` **did not change**, Bash may attempt to use the old path from its hash table, failing even though the new version is findable in a later directory.

How to diagnose:

~~~bash
type -a mytool
hash -t mytool
printf '%s\n' "$PATH"
~~~

Once you confirm the mapping is stale, you can drop just that entry:

~~~bash
hash -d mytool
mytool --version
~~~

Or forget everything:

~~~bash
hash -r
mytool --version
~~~

**These commands do not guarantee fixing every error.** If the new binary lacks execute permissions, `PATH` omits the right directory, or an alias/function claims the name, the problem will persist. When you need to pin a specific target, invoke the program via a **verified absolute path**.

### The `checkhash` option

Bash provides a shell option:

~~~bash
shopt -s checkhash
~~~

When enabled, Bash **checks whether a path found in the hash table still exists** before attempting execution. If the hashed file no longer exists, Bash can fall back to a normal PATH search.

Check status:

~~~bash
shopt -p checkhash
~~~

Keep in mind:

- `checkhash` helps handle a **hashed path that no longer exists**.
- It does not detect a **newer version in a higher-priority directory** if the old path still exists.
- It does not check signatures, trustworthiness, or execution outcome of the program.
- This option affects **only the Bash session where it is set**, not all shell sessions automatically.

## 8. Repeatable lab in a temporary directory

This exercise is for **Bash on Unix-like systems** with `mktemp`, `mkdir`, `chmod`, and `mv`. It creates two small same-named programs in an isolated test directory and does not alter user configuration files.

### Step 1: Create two versions of a tool

~~~bash
lab_root=$(mktemp -d) || exit 1

mkdir -p "$lab_root/first" "$lab_root/second" || exit 1

printf '#!/bin/sh\nprintf "from-first\\n"\n' > "$lab_root/first/demo-cache"
printf '#!/bin/sh\nprintf "from-second\\n"\n' > "$lab_root/second/demo-cache"

chmod +x "$lab_root/first/demo-cache" "$lab_root/second/demo-cache"

printf 'Lab directory: %s\n' "$lab_root"
~~~

Each file is named `demo-cache` and prints a short line. The file in `first` wins when `first` precedes `second` in PATH.

### Step 2: Run inside a subshell so the main session's PATH stays unchanged

~~~bash
(
  PATH="$lab_root/first:$lab_root/second:$PATH"
  export PATH
  hash -r

  printf 'First run: '
  demo-cache

  printf 'Bash remembered: '
  hash -t demo-cache

  printf 'Locations found:\n'
  type -a demo-cache
)
~~~

Typical expected output:

~~~text
First run: from-first
Bash remembered: /tmp/.../first/demo-cache
Locations found:
demo-cache is /tmp/.../first/demo-cache
demo-cache is /tmp/.../second/demo-cache
~~~

The `/tmp/...` path is illustrative; `mktemp` may use another temporary directory. Parentheses `( ... )` use a subshell environment so PATH and hash table changes inside the block do not affect the parent Bash session.

### Step 3: Simulate a cached path becoming stale

~~~bash
(
  PATH="$lab_root/first:$lab_root/second:$PATH"
  export PATH
  hash -r

  demo-cache
  hash -t demo-cache

  mv "$lab_root/first/demo-cache" "$lab_root/first/demo-cache.off"

  printf 'After renaming file (PATH unchanged):\n'
  demo-cache
  printf 'Call status: %s\n' "$?"

  printf 'Clear hash and retry:\n'
  hash -r
  demo-cache
)
~~~

At the `mv` step, the hashed path points to a file that no longer exists under the old name. In typical Bash configuration without `checkhash` enabled, the next call **may fail** because Bash tries the old path. After `hash -r`, Bash searches `PATH` for `demo-cache` again and can run the `second` version.

**Measurement note:** do not rely strictly on the exact error text, as it can vary by system. Observe the **exit code**, `hash -t` output, and PATH order. If `checkhash` was already enabled, Bash may automatically find the remaining valid binary without failing on the test step.

### Step 4: Observe that changing PATH refreshes the cache

~~~bash
(
  PATH="$lab_root/second:$PATH"
  export PATH
  hash -r

  demo-cache
  hash -t demo-cache

  # Change PATH; Bash will clear the previously recorded hash table.
  PATH="$lab_root/first:$lab_root/second:$PATH"
  type -a demo-cache
)
~~~

At this stage `first/demo-cache` was renamed to `demo-cache.off` in the previous step, so it is **no longer an executable candidate** under the old name. The example still shows that changing PATH is independent of whether `first` has a valid file; if you want to watch `first` take priority again, rename the file in the test directory back to `demo-cache` before running this step.

When finished, verify the exact `lab_root` path before removing the test directory to avoid deleting a mistyped path. This exercise requires no edits to `~/.bashrc`, `~/.bash_profile`, or system PATH.

## 9. Hash table vs. shell history, aliases, and OS caches

These concepts may all loosely be called “caches”, yet they store **different things**.

| Mechanism | Data stored | Adjustment |
| --- | --- | --- |
| **Bash command hash table** | Command name → external program path | `hash`, `hash -d`, `hash -r` |
| **Shell history** | Previously entered command lines | `history` and shell history settings |
| **Alias** | A substitution string when the shell reads a command | `alias`, `unalias` |
| **Shell function** | Command logic defined in shell language | `declare -f`, `unset -f` |
| **OS filesystem cache** | File data/metadata per OS mechanisms | Not managed by `hash -r` |
| **Application cache** | Downloaded data, computed results, internal state | Program-specific |

Example:

~~~bash
alias git='echo alias-git'
git status
hash -r
git status
~~~

If the alias is active in the current context, the `git` command is still substituted by the alias even after `hash -r`, because aliases belong to a **different layer**. In non-interactive Bash scripts, alias expansion is normally **disabled** by default; this lesson uses the example to highlight the distinction, not to recommend relying on aliases for automation.

When you need to invoke an external program explicitly, use an appropriate **absolute path**:

~~~bash
/usr/bin/git --version
~~~

This path is valid only on machines where Git resides at `/usr/bin/git`. It bypasses name lookup through PATH, yet does not replace checking execute permissions, symlinks, and the validity of that file.

## 10. Can Bash disable the hash mechanism?

Bash lets you control `hashall`:

~~~bash
set -o hashall   # Enable command hashing
set +o hashall   # Disable command hashing
~~~

You can also use the short form:

~~~bash
set -h   # Enable
set +h   # Disable
~~~

When hashing is disabled, Bash does not remember pathnames via this mechanism as it does when enabled. This toggle serves diagnostics or special environments; normally **you do not need to disable it** for day-to-day CLI usage.

To test without affecting your current session:

~~~bash
(
  set +h
  set -o | grep '^hashall'
)
~~~

**Do not use `set +h` as a default workaround for every stale-command case.** First verify the command's nature and path; if the cause is simply a stale mapping, `hash -d NAME` or `hash -r` is usually the right action.

## 11. When a command starts with a path, lookup behaves differently

Bash treats **bare names** differently from **names containing `/`**:

~~~bash
mytool
./mytool
/usr/local/bin/mytool
~~~

- `mytool`: the shell searches via command recognition mechanisms, then may use PATH/hash to locate an **external program**.
- `./mytool`: an **explicitly stated** relative path, requiring no PATH scan to resolve `mytool`.
- `/usr/local/bin/mytool`: an **explicitly stated** absolute path, likewise requiring no PATH scan to resolve the name.

If `hash -r` does not alter the outcome when running `./mytool`, that is expected: the statement specifies a **path** directly and does not depend on the `mytool` mapping table.

Similarly, a shebang such as:

~~~bash
#!/usr/bin/env bash
~~~

uses a different mechanism: the OS runs the explicitly specified `/usr/bin/env` program, and then `env` looks up `bash` using its `PATH` environment. Clearing the hash table of the **calling shell** does not directly control how `env` looks up `bash` inside the `env` process.

## 12. How do PowerShell and Windows look up commands?

PowerShell provides **command discovery** across command types such as aliases, functions, cmdlets, scripts, and native applications. Diagnosis should begin with:

~~~powershell
Get-Command git
Get-Command git -All
Get-Command python -All

$env:PATH
$PSVersionTable.PSVersion
~~~

`Get-Command -All` lists multiple matching candidates under PowerShell's mechanism, helpful when names collide. On Windows, applications can also be resolved according to executable extension rules, including `PATHEXT`.

PowerShell **does not use Bash's `hash -t`/`hash -r` interface**. There may be internal caching mechanisms for command discovery depending on version/host, yet when inspecting, rely on `Get-Command`, `$env:PATH`, command type, and runtime environment—do not assume Bash commands are the corresponding cache-clearing method.

### `where` and `Where-Object` are two different things

In **PowerShell on Windows**:

~~~powershell
Get-Command git -All
where.exe git
~~~

`where.exe` is a Windows utility that searches for files along system search paths. Typing `where` without `.exe` inside PowerShell can invoke the **alias for `Where-Object`**, not the executable finder. Therefore, write `where.exe` when you actually want the Windows utility.

In **Command Prompt (`cmd.exe`)**:

~~~bat
where git
echo %PATH%
echo %PATHEXT%
~~~

`cmd.exe` has different command name, current directory, and executable extension lookup rules from Bash. `where.exe` output also does not reveal whether PowerShell has any prioritized alias, function, or cmdlet of the same name.

### Changing PATH in PowerShell

~~~powershell
$sep = [System.IO.Path]::PathSeparator
$env:PATH = 'C:\Tools' + $sep + $env:PATH
Get-Command mytool -All
~~~

The example uses `C:\Tools` for Windows; on Linux/macOS, use an appropriate directory such as `/opt/tools`. When changing PATH, do not overwrite essential system directories. If the wrong tool still runs, check aliases/functions, the active PowerShell version, extensions, filenames, and execute permissions.

## 13. Common failure scenarios

| Symptom | Possible causes | How to check / fix |
| --- | --- | --- |
| Installed new version, yet command name still runs old version | Old path precedes new one in PATH; cache holds old path; alias/function | `type -a`, `hash -t`, compare PATH order, clear mapping if stale |
| Changed PATH, yet command is still wrong | Multiple versions; alias/function; PATH set in a different shell; invalid new path | Verify `PATH` **in the exact shell**, `type -a`, absolute path |
| `hash -t NAME` reports no entry | Command not yet hashed, cache cleared, or hashing disabled | `type -a NAME`, `hash NAME` to record proactively |
| Moved/deleted executable causes “No such file” | Mapping points to a path that no longer exists | `hash -d NAME` or `hash -r`, then look up again |
| Cleared hash, yet alias still runs | Aliases expand before external program lookup | `type -a`, `alias`, adjust alias |
| CI script runs different version from terminal | Different PATH, env vars, shell type, or account | Log selected program path, PATH, and CI shell |
| `which git` differs from `type -a git` | `which` may miss Bash aliases/functions/hash | Clarify which question you are testing; prefer shell builtins |
| Hashed path is still right, yet behavior changed | Underlying file/symlink changed or different program config | Inspect actual file, symlink target, permissions, and version |
| PowerShell `where git` does not list files | `where` is an alias for `Where-Object` | Use `where.exe git` or `Get-Command git -All` |
| `hash -r` in child script does not fix parent terminal | Each shell process has its own table | Run in the shell needing adjustment; or fix PATH/launcher root cause |

### Quick diagnostic workflow in Bash

~~~bash
# 1. How is mytool currently recognized?
type -a mytool

# 2. Which PATH is the current shell using?
printf '%s\n' "$PATH"

# 3. Is there an entry in the hash table?
hash -t mytool

# 4. If you confirm the old mapping is invalid:
hash -d mytool

# 5. Re-invoke and check output via version/status.
mytool --version
printf 'exit=%s\n' "$?"
~~~

This is a **diagnostic template**, not a script guaranteed to succeed on machines lacking `mytool`. Some inspection commands in step 1 or 3 may return non-zero exit codes when the command or mapping does not exist; in a script with `set -e` enabled, handle those expected results conditionally so the script does not abort unexpectedly.

## 14. Security and reproducibility notes

Command caching improves performance, yet command correctness also depends on the **selected path** and **executable provenance**:

- Never add a directory modifiable by others to the front of `PATH` in privileged jobs. A same-named program could be chosen ahead of the trusted binary.
- Never use `hash -p` to pin a system command to an unverified path. Such a mapping can alter execution outcomes even when PATH looks reasonable.
- For CI or deployment scripts, verify the **program path** and required **version** before running critical tasks.
- In environments with multiple shells or containers, adjusting one shell's cache does not alter other processes' environments.
- Distinguish caching a **path** from executable contents. A symlink at the exact same pathname can point to a different binary without changing the hash entry.

A self-contained check for an explicitly supplied path:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

tool=/opt/tools/mytool

if [[ ! -x "$tool" ]]; then
  printf 'Program does not exist or is not executable: %s\n' "$tool" >&2
  exit 127
fi

"$tool" --version
~~~

The `/opt/tools/mytool` path is an example; replace it with the real path. Pick a fixed path when the deployment environment requires a specific version; if relying on PATH, inspect PATH and priority order explicitly.

## 15. Self-check exercises

### Exercise 1 — What gets stored?

**Question:** After running `git status` in Bash, does the `hash` table store a copy of Git, the status output, or the pathname to Git?

**Answer:** It primarily stores **command name → resolved pathname** for external programs. It does not store a file copy, PID, or Git output.

### Exercise 2 — Do two terminals share a cache?

**Question:** You run `hash -r` in terminal A while terminal B still runs its own Bash. Does B automatically forget all hashed entries?

**Answer:** No. The command hash table is per-process state of **each individual shell process**. Different shells may open with different PATHs or hold different mappings.

### Exercise 3 — Is `hash -r` required after changing PATH?

**Question:** In normal Bash, you run `PATH="/opt/new/bin:$PATH"`. Does the old hashed pathname table stay intact by default?

**Answer:** When PATH changes, Bash normally **clears hashed pathnames**. Any remaining issue may stem from another binary preceding it, an alias/function, wrong PATH, or a non-executable file. `hash -r` can be used for diagnostics, though it is not always mandatory after changing PATH.

### Exercise 4 — When does `hash -r` not help?

**Question:** `type -a mytool` shows `mytool is aliased to 'echo test'`. You run `hash -r` and then type `mytool` again. Why is the alias still used?

**Answer:** Because aliases are a **shell syntax expansion mechanism**, separate from the external program path cache. You must adjust the alias or invoke the exact pathname to the program rather than just clearing the hash table.

### Exercise 5 — Recovering from a non-existent path

**Question:** Bash cached `tool -> /opt/old/tool`. The file at `/opt/old/tool` is deleted, while a copy at `/opt/new/tool` remains in PATH. Name two ways to resolve this using Bash mechanisms.

**Answer:** You can run `hash -d tool` to remove one mapping or `hash -r` to clear the entire table; Bash then looks up the new command path via PATH. If `checkhash` is enabled, Bash can verify the old path and re-search when the file is missing. Also verify `PATH` contains `/opt/new` and the file is actually executable.

### Exercise 6 — Bash and PowerShell

**Question:** In PowerShell on Windows, `where git` gives unexpected results. Which tools should you use to identify native applications along PATH and see whether PowerShell has same-named command types?

**Answer:** Use `where.exe git` to invoke the Windows utility and `Get-Command git -All` to inspect PowerShell command discovery. Do not treat Bash's `hash -r` as a universal operation for PowerShell.

## 16. Takeaways

Bash's **command location cache** remembers **resolved paths for external programs**, avoiding repeated scans through PATH. When PATH changes, Bash normally clears the hash table; when a file is moved or deleted without changing PATH, a stored mapping can become stale. `hash -t` inspects, `hash -d` clears one name, `hash -r` clears all, and `shopt -s checkhash` helps verify that hashed paths still exist.

To troubleshoot errors, distinguish **aliases/functions/builtins** from **external programs**, inspect `PATH` and the actual executable location, and only then decide whether the hash table needs updating. In PowerShell/Windows, rely on `Get-Command`, `where.exe`, and that environment's own lookup mechanisms. These habits keep scripts predictable, explain discrepancies between terminal and CI sessions, and make automation safe.
