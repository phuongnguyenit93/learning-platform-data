# Diagnosing a Tool Running Different Versions Between Two Terminals

You open two terminals on the same machine. Terminal A runs `python --version` and reports Python 3.12, while Terminal B reports Python 3.11. A colleague concludes “Python is broken on this machine” and proposes editing the system-wide `PATH`. Yet the cause could equally be a virtual environment activated in only one terminal, a shadowing shell function, command lookup caching, a version manager, startup profiles, different environments inherited from an IDE, or the two terminals actually running inside **two different OSes/containers**.

The hands-on exercise **“Diagnosing a Tool Running Different Versions Between Two Terminals”** belongs to the **Hands-On Exercises** chapter in module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. The module develops command-line mastery through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; scripting, process control, `PATH` management, and distinguishing Bash from PowerShell for safe, verifiable automation. Here, you practice **evidence-first diagnosis, then scoped remediation**.

**Objectives after this lesson:**

- Collect comparable evidence from **Terminal A** and **Terminal B** without installing, uninstalling, or modifying tools.
- Distinguish shell aliases/functions/builtins from executables resolved via `PATH`.
- Identify discrepancies caused by `PATH` order, shell command hashing, working directory, startup profiles, environment inheritance, or version-manager shims.
- Read Bash `type`/`command -v`, PowerShell `Get-Command`, and Windows `where.exe`/`PATHEXT` accurately.
- Verify the actual runtime interpreter in Python, Node.js, and Java, plus relationships with `pip`/npm/build tools.
- Distinguish local terminals, WSL, SSH, containers, CI, and IDE integrated terminals.
- Formulate falsifiable hypotheses tested by read-only probes rather than throwing a list of configuration edits at the wall.
- Apply fixes at the right scope (process, shell, project, service, container, or CI) and re-verify with the exact same measurement.
- Produce a safe incident record without leaking secrets or accidentally executing untrusted binaries.

**Safety convention:** Diagnostic commands prioritize **read-only** inspection. Commands like `tool --version` actually execute the binary; run them only once the tool is authorized and verified trustworthy. Actions like `hash -r`, editing `PATH`, activating a venv, or modifying profiles are presented as **controlled optional steps**, never initial steps. No root/Administrator privileges, software downloads, or production file edits are needed to complete this lesson.

## 1. Running scenario throughout the lesson

You receive a support request:

> “In Terminal A, `python` reports the newer version. When I open Terminal B inside my IDE, it still outputs the older version. Both windows are on the same laptop—how do I tell which one is actually running?”

### 1.1. Initial facts

| Property | Terminal A | Terminal B |
| --- | --- | --- |
| Typed command | `python --version` | `python --version` |
| **Hypothetical** output | `Python 3.12.4` | `Python 3.11.9` |
| Where opened | Standalone terminal | IDE integrated terminal |
| Actual OS | Unverified | Unverified |
| Shell/process | Unverified | Unverified |
| Process `PATH` | Unverified | Unverified |
| Command definition | Unverified | Unverified |
| Interpreter path | Unverified | Unverified |

All paths and versions in the scenario are **illustrative data**. Do not assume those versions are installed on the learner's machine.

### 1.2. What conclusions are premature?

- “System `PATH` is broken” — you haven't inspected each terminal process's `PATH`.
- “Old Python wasn't uninstalled” — having multiple versions installed side-by-side is often intentional.
- “Reinstall the IDE” — the IDE may simply have inherited an older environment when opened.
- “Whatever path `which` prints is definitely the file the process runs” — aliases, functions, or shims can intervene.
- “`python --version` is read-only so it carries zero risk” — executing any untrusted binary can run arbitrary code.

### 1.3. Investigation rule

Every conclusion requires three items: **observation**, **hypothesis**, and **a falsifiable check**.

~~~text
Version mismatch observed
       |
       v
Do both terminals share the same OS/shell/process context?
       |
       +--- NO  ---> Compare each environment properly; do not blame global PATH
       |
       +--- YES ---> Does the command name resolve to the same definition?
                            |
                            +--- NO  ---> Alias / function / builtin / module?
                            |
                            +--- YES ---> Do PATH/cached path and launcher match?
                                             |
                                             +--- NO  ---> Trace config sources
                                             |
                                             +--- YES ---> Shim / venv / toolchain / runtime?
                                                              |
                                                              v
                                                   Verify actual running process
~~~

### 1.4. Completion criterion

You must explain **why** A and B differ, cite evidence from both sides, identify the fix scope, and outline rollback. Both terminals do not have to end up reporting the same version: Project A might require Python 3.11 while Project B requires Python 3.12.

## 2. Distinguishing six layers when typing a command

A bare word `python` passes through several layers:

~~~text
Text: "python"
       |
       v
Shell command discovery
(alias / function / builtin / cmdlet / executable)
       |
       v
PATH search (if needed) + cache + extension rules
       |
       v
Selected file (binary / symlink / wrapper / shim)
       |
       v
Spawned runtime or process
       |
       v
Actual application and loaded dependencies
~~~

### 2.1. A command name is not an execution path

`python` is merely the name the caller asks the shell to resolve. `/home/dev/.venv/bin/python` or `C:\Tools\Python\python.exe` is a concrete path candidate. An alias or function can select an entirely different program.

### 2.2. The discovered file is not necessarily the final runtime

A pyenv/asdf shim, npm `.cmd` shim, shell wrapper, or symlink can launch a different interpreter underneath. An answer from `command -v python` or `where.exe python` alone does not prove which final interpreter executes.

### 2.3. Command version differs from dependency/toolchain version

`python --version` may look right while the IDE runs your app with a different interpreter. `java -version` may look right while a Gradle daemon runs an older JDK. `node --version` may look right while an npm script invokes a version-manager path or package-local binary.

### 2.4. Environment belongs to a process, not to “one machine-wide terminal”

A process inherits an environment from its parent at creation and can modify its own copy. Changing `PATH` in Terminal A never updates `PATH` in Terminal B, running services, CI runners, or an already-open IDE.

### 2.5. Files on PATH and running processes exist at different points in time

`PATH` lookup occurs when a command launches in its context. A service started before `PATH` changed still runs its earlier process image. Inspect the running process rather than querying lookup in a brand-new terminal.

### 2.6. The real goal is the project contract

Never assume “newer is always right.” A project may pin Python 3.11, Node 20, or JDK 17. Success means **the terminal/app uses the exact version mandated by the project and policy**, not merely forcing identical version numbers everywhere.

## 3. Hands-on Step 1 — recording the A/B evidence sheet

Before changing anything, open the **exact two affected terminals** and record their details. Avoid opening a third terminal to substitute for either one, since a fresh window can inherit a different environment and startup profile.

### 3.1. Evidence capture form

| Item | Terminal A | Terminal B |
| --- | --- | --- |
| Observation date/time | ... | ... |
| Window/host | ... | ... |
| Shell and version | ... | ... |
| OS and architecture | ... | ... |
| User/identity | ... | ... |
| Working directory | ... | ... |
| Exact command typed | ... | ... |
| Command type | ... | ... |
| Resolved path or definition | ... | ... |
| Other candidates | ... | ... |
| Any differing `PATH` precedence? | ... | ... |
| Shim/symlink/function | ... | ... |
| Executing runtime | ... | ... |
| Printed version | ... | ... |
| Exit status | ... | ... |
| Current hypothesis | ... | ... |

Ellipses represent fields to measure, **not verified parameters**.

### 3.2. Comparable collection rules

Run **equivalent checks at roughly the same time**, inside each exact shell/context, using the exact same command name. If A is Bash and B is PowerShell, use semantically equivalent diagnostic tools rather than forcing identical syntax.

### 3.3. Never paste the entire environment into a ticket

`PATH` can disclose usernames, project paths, or internal mounts; other variables can hold tokens. Share only relevant redacted `PATH` entries and **relative ordering**, never raw `env` or `Get-ChildItem Env:` dumps in public systems.

### 3.4. Identify the shell before the tool

A terminal app's name (Windows Terminal, iTerm, GNOME Terminal, VS Code) does not identify the shell inside. One tab may run Bash, another PowerShell, WSL, or SSH.

### 3.5. Collecting evidence does not mean executing unknown binaries

If a command candidate lives inside a shared writable directory or untrusted source, stop at metadata inspection and alert the security owner per policy. Never run `--version` on a suspicious binary just to fill in a form row.

### 3.6. Minimum output of Step 1

Capture **two independent snapshots** for A and B; mark anything unmeasured as “unverified,” never filling blanks with guesses like “same laptop so same `PATH`.”

## 4. Hands-on Step 2 — identifying shell and working directory

### 4.1. Bash

~~~bash
# Read-only inspection of current shell state.
printf 'Bash version: %s\n' "$BASH_VERSION"
printf 'Shell PID: %s\n' "$$"
printf 'Working directory: %s\n' "$PWD"
printf 'PATH: %s\n' "$PATH"
~~~

`$BASH_VERSION` reports this shell's Bash version. `$$` gives the shell PID in most Bash contexts (with nuances inside subshells); never treat a lone PID as proof of the whole launcher chain. `$PWD` can be a logical path; `pwd -P` shows the physical directory when needed.

### 4.2. POSIX `sh`

~~~sh
# Do not use BASH_VERSION or Bash arrays in /bin/sh scripts.
printf 'Shell argv0: %s\n' "$0"
pwd
printf 'PATH=%s\n' "$PATH"
~~~

`$0` does not conclusively prove which `sh` implementation is running; on multi-shell hosts, inspect the process executable or documented launcher if needed.

### 4.3. PowerShell

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
Get-Location
[System.Environment]::ProcessId
$env:PATH
~~~

`[System.Environment]::ProcessId` exists in modern .NET and is **not guaranteed** on Windows PowerShell 5.1/.NET Framework; on legacy systems, use `$PID` for PowerShell's process ID. Lab fallback:

~~~powershell
$PID
~~~

### 4.4. CMD

~~~bat
@echo off
ver
cd
echo PATH=%PATH%
echo PATHEXT=%PATHEXT%
~~~

`ver` prints the Windows version from CMD and `cd` prints the current directory, without identifying the exact `cmd.exe` path or parent environment. None of these mutate configuration.

### 4.5. Are the terminals even on the same machine?

Clues of different contexts: prompts showing different hostnames; terminals over SSH; IDEs using remote extensions; WSL tabs; container shells; or Kubernetes `exec`. Record the remote OS/container image instead of assuming A and B share a filesystem.

### 4.6. Inspect PATH without losing order

Never sort `PATH` entries when comparing: **directory precedence** is essential evidence. If `PATH` is very long, normalize solely for diffing while preserving order and flagging duplicate or relative entries.

## 5. Hands-on Step 3 — querying Bash command resolution

If A/B run Bash, first ask **what kind of command Bash resolves the name to**.

### 5.1. Use `type` before `which`

~~~bash
type python
type -a python
command -v python
command -V python
~~~

- `type` sees aliases, functions, builtins, and file commands of the **active Bash session**.
- `type -a` lists all matching meanings/candidates in order.
- `command -v` resolves the command per shell rules, **not necessarily returning an absolute file path**.
- `command -V` prints a human-readable description of the resolved command type.

### 5.2. Example where A and B differ because of a function

~~~text
Terminal A (hypothetical):
python is /home/dev/.venv/bin/python

Terminal B (hypothetical):
python is a function
python ()
{
    /usr/bin/python3 "$@"
}
~~~

When B resolves to a function, comparing `PATH` files alone is insufficient. You must find where the function is defined and which binary it invokes.

### 5.3. Inspect aliases and functions without executing the program

~~~bash
# May exit nonzero if the name is not an alias/function.
alias python
declare -f python
type -t python
~~~

Reads only the active session's definitions. A function with conditional branches must be read alongside its invocation arguments and environment.

### 5.4. External `which` answers a different question

~~~bash
# Only when `which` exists in the environment:
which python
~~~

An external `which` normally searches `PATH` without knowing the parent Bash's functions/aliases. Never treat `which` as the sole ground truth. If the shell shadows `which` with an alias/function, run `type which` too.

### 5.5. Check cached paths when suspecting stale lookup

~~~bash
hash
hash -t python 2>/dev/null || :
~~~

Bash's hash table remembers previously resolved paths. `hash -t` returning nonzero simply means it is not cached yet—**not** that the binary is absent. Save evidence before running `hash -r` (which alters session lookup state).

### 5.6. Concluding Step 3

Only claim A and B “picked different files” after verifying the **name-resolution layer**. Even if both resolve to the same shim/symlink, do not immediately claim they run the same final runtime.

## 6. Hands-on Step 4 — compare PATH order, not just “whether PATH contains it”

`PATH` is an ordered list searched sequentially by command lookup implementations. Diagnosing version mismatches requires knowing which directory appears **first** in **each process**.

### 6.1. Bash: read PATH without editing it

~~~bash
printf '%s\n' "$PATH"
~~~

Hypothetical example:

~~~text
Terminal A: /home/dev/project/.venv/bin:/usr/local/bin:/usr/bin
Terminal B: /usr/local/bin:/usr/bin
~~~

If `python` exists in both `.venv/bin` and `/usr/bin`, this ordering is a strong hypothesis for why A picks the venv build. Still check aliases/functions/shims first.

### 6.2. Print each entry preserving order (Bash)

~~~bash
# Bash diagnostic only. One entry per line; paths containing
# newlines can make this ambiguous, so use JSON if absolute precision is needed.
IFS=: read -r -a path_entries <<< "$PATH"
printf 'entry: <%s>\n' "${path_entries[@]}"
~~~

This only reads the variable without verifying directory existence or editing `PATH`. `IFS=:` splits on the POSIX delimiter; for leading/trailing empty entries, use a dedicated parser when every empty slot matters.

### 6.3. Relative or empty entries

`PATH=.:/usr/bin` or `PATH=./bin:/usr/bin` makes command lookup depend on CWD; some POSIX searches treat empty entries as CWD. That poses a risk when CWD is externally writable. Never add `.` to “fix command not found.”

### 6.4. Duplicate entries do not automatically explain version differences

Having the same directory twice in `PATH` is suboptimal hygiene, yet if an earlier directory holds a different version, removing the duplicate **won't change which binary is picked**. Compare the “selected executable path,” not just `PATH` entry counts.

### 6.5. Trace each entry back to its launcher source

A directory may be added by venv activation, package managers, shell profiles, IDE integrations, terminal apps, version managers, or CI setup actions. Trace **where differing entries originated** rather than blindly editing multiple profiles and losing root-cause clarity.

### 6.6. Compare PATH within the same platform

Windows typically uses `;`, POSIX uses `:`. Never split a Windows PowerShell `PATH` on `:` or you will shatter drive paths like `C:\...`; use `[IO.Path]::PathSeparator` or a platform-aware parser.

## 7. Hands-on Step 5 — is Bash hash caching the culprit?

Command lookup hashing can make one shell keep using a remembered path while another performs a fresh search. Yet **not every version mismatch is a hash issue**.

### 7.1. Inspect hash state before intervening

~~~bash
type python
type -a python
hash -t python 2>/dev/null || :
~~~

If the cached path differs from the expected candidate, investigate further. If `python` is a function/alias, clearing the hash will not bypass that definition.

### 7.2. Know what invalidates the hash

Bash normally clears hashed paths when `PATH` is reassigned, and each Bash process holds its own hash table. A freshly opened terminal will not carry old entries. Never teach the myth that “Bash always keeps stale hashes after every `PATH` edit.”

### 7.3. Test clearing **only when authorized and after saving evidence**

~~~bash
# Optional diagnostic inside a test Bash session:
# hash -r
# type -a python
~~~

`hash -r` clears cached lookup entries **for the current session only**, touching no files on disk. Since it can alter the next command's resolved path, record before/after outputs.

### 7.4. When clearing the cache changes nothing

If `type -a python` and runtime stay unchanged after reset, move on to venv shims, functions/aliases, symlink targets, parent environments, and app-specific interpreter settings. Never repeat `hash -r` as a magic cure-all.

### 7.5. Use an explicit path to isolate the layer

If you know `/usr/bin/python3` is an authorized binary, invoking it by full path compares the runtime against bare `python`, yet still executes code. Run only on verified binaries; initial triage can stop at `type -a` and file metadata.

### 7.6. Distinguish shell path cache from other caches

Version-manager shims may cache version selections; IDEs may cache interpreter settings; the OS may already have a background daemon running. `hash -r` clears only **Bash's command hash**, not those mechanisms.

## 8. Hands-on Step 6 — startup profiles and terminals opened earlier

A frequent culprit: Terminal A opened **after** `PATH` changed, while Terminal B was opened by the IDE **before** tool installation, or launched with a different profile mode.

### 8.1. Login vs non-login Bash

Bash startup files depend on login/non-login, interactive/non-interactive, and invocation flags. One terminal may read `~/.bash_profile` while another reads `~/.bashrc`; non-interactive scripts normally read neither.

### 8.2. A single profile is not invoked in every environment

Never assume adding `export PATH=...` to `.bashrc` covers cron, CI, systemd services, SSH remote commands, or IDE sub-shells. Verify the entrypoint and startup behavior of the **exact target process**.

### 8.3. Parent process environment

A GUI app launched from the desktop receives `PATH` from the session manager; a terminal launching Bash gets profile edits. An IDE launched before a version manager was configured spawns integrated terminals carrying the older parent environment.

### 8.4. Pre-existing shells do not inherit later edits automatically

`export PATH=...` in Tab A alters only A and its future children, never Tab B or an already-running IDE process. Opening a new tab inside that IDE **still** inherits the IDE parent's environment, not Tab A's.

### 8.5. Never blindly `source` unfamiliar profiles to test

`source .bashrc` executes file contents inside your current shell, mutating state or triggering side effects. Gather evidence via shell/launcher inspection and authorized config reviews; reload profiles only once source trust and blast radius are verified.

### 8.6. Concluding Step 6

If A and B start with different `PATH`s from birth, trace the divergence source: profile file, GUI/IDE parent, process start time, or activation script. Fix the **environment provider**, rather than calling it “random shell flakiness.”

## 9. PowerShell exercise — `Get-Command` instead of `which`

PowerShell resolves more than native executables: a command name can point to an alias, function, cmdlet, or module script.

### 9.1. Inspect how the command is resolved

~~~powershell
Get-Command python
Get-Command python -All
~~~

`Get-Command -All` lists every candidate sharing the name. Never assume the first candidate is the final process image when it is an alias/function/shim.

### 9.2. Select only the relevant properties

~~~powershell
Get-Command python -All |
    Select-Object Name, CommandType, Definition, Path, Source
~~~

`CommandType` separates aliases, functions, cmdlets, and applications. `Path` applies mainly to application/script command info; `Definition` describes alias targets or function bodies; `Source` is not always an absolute executable path across all `CommandType`s.

### 9.3. Example of two differing PowerShell sessions

~~~text
A (hypothetical): CommandType=Application
                  Path=C:\Dev\Python312\python.exe

B (hypothetical): CommandType=Application
                  Path=C:\Dev\Python311\python.exe
~~~

When resolved paths differ, check process `PATH` and parent launcher first. If A and B show the identical path yet print different versions, inspect replaced binaries, launcher wrappers, version managers, or mismatched capture timestamps.

### 9.4. Filtering native applications only

~~~powershell
Get-Command python -All -CommandType Application |
    Select-Object Name, Path
~~~

This answers “which executable candidates exist on PowerShell's search path,” **not** “does calling the bare name bypass aliases/functions.” Always keep the unfiltered `Get-Command python -All` output too.

### 9.5. `where` is a classic source of confusion

~~~powershell
Get-Command where
Get-Command where.exe -ErrorAction SilentlyContinue
~~~

In many PowerShell sessions, `where` is an alias for `Where-Object`, not the Windows file locator. On Windows, invoke `where.exe` explicitly when searching files. On Linux/macOS PowerShell, `where.exe` does not exist.

### 9.6. Verify host and edition context

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PID
Get-Location
~~~

Windows PowerShell 5.1 and PowerShell 7+ differ in profile paths, native argument passing, and command discovery. Never compare two terminals while ignoring shell version differences.

## 10. PowerShell — comparing process `PATH` with User/Machine environments

### 10.1. Current PowerShell process `PATH`

~~~powershell
$env:PATH
~~~

`$env:PATH` is **process-local**; it may have been altered by a parent launcher or profile after process creation. Never assume User/Machine registry values equal the process's actual `PATH`.

### 10.2. Split entries cleanly for the platform

~~~powershell
$separator = [Regex]::Escape([IO.Path]::PathSeparator)
$env:PATH -split $separator
~~~

Windows typically uses `;`, Unix-like systems use `:`. Preserve and note empty segments during analysis, as they can affect lookup.

### 10.3. Compare Windows scopes

~~~powershell
[Environment]::GetEnvironmentVariable('Path', 'Process')
[Environment]::GetEnvironmentVariable('Path', 'User')
[Environment]::GetEnvironmentVariable('Path', 'Machine')
~~~

On Windows, `User`/`Machine` hold persisted settings, while `Process` holds the active process's copy. They need not match; if a tool was installed after the IDE opened, a new terminal **inside that old IDE** still inherits the stale environment.

### 10.4. Two PowerShell instances from two different parents

A terminal launched from Start Menu and one inside VS Code can share the same PowerShell version yet differ in `PATH` because of their parent processes. Inspect terminal host settings, integrated terminal configuration, IDE launch origin, and process start times.

### 10.5. Profiles are code, not passive metadata

`$PROFILE` points to profile paths per host/scope; not every PowerShell session runs all profiles. Never run `. $PROFILE` on unreviewed files just to test: dot-sourcing **executes code in your session**. Read authorized files first, note discrepancies, and only then reload intentionally.

### 10.6. Editing process `PATH` does not update running services

~~~powershell
# Illustrates state mutation; do not execute in the lab:
# $env:PATH = 'C:\ApprovedTools;' + $env:PATH
~~~

Mutating `$env:PATH` affects only the current session and children spawned **afterward**; running services, existing processes, and separate terminals stay unchanged.

## 11. Windows CMD — `where.exe`, `PATHEXT`, and current directory

### 11.1. Capturing context in CMD

~~~bat
@echo off
ver
cd
echo PATH=%PATH%
echo PATHEXT=%PATHEXT%
where.exe python
~~~

These are primarily read-only checks. `where.exe` locates candidate files per its own rules; it cannot tell what a PowerShell alias/function would pick.

### 11.2. `PATHEXT` can change the selected file

~~~text
C:\Tools\report.exe
C:\Tools\report.cmd
C:\Tools\report.bat
~~~

Invoking without an extension can pick different files depending on shell, `PATHEXT`, and launcher. A `.cmd` file is interpreted by CMD and may invoke a real tool at yet another path, unlike a native `.exe`.

### 11.3. Record the current directory as well

Certain Windows/CMD lookup paths inspect the current directory. If Terminal A sits in a workspace containing `tool.cmd` while Terminal B sits elsewhere, results diverge even with identical `PATH`s. For critical automation, never rely on same-named executables inside untrusted directories.

### 11.4. WindowsApps aliases can shadow interpreters

`python.exe` inside a `WindowsApps` folder is often a Microsoft Store App Execution Alias rather than the intended Python installation. When `where.exe python` returns that path, inspect alias settings and approved installations before concluding root cause.

### 11.5. CMD internal commands cannot be located as files with `where`

`cd`, `dir`, and `set` are CMD builtins without requiring standalone executables. `where.exe dir` neither proves nor disproves whether `dir` works in CMD.

### 11.6. Command Prompt does not necessarily share PowerShell's environment

Two Windows consoles opened at different times or from different parents can inherit different `PATH` and `PATHEXT`. GUI launchers also consult App Paths and file associations; do not extrapolate every Windows launch mechanism from `where.exe`.

## 12. Python exercise — verifying the executing interpreter

Once an executable path is verified trustworthy and authorized to run, Python can report its own **in-process** interpreter identity.

### 12.1. Cross-check lookup before executing

Bash:

~~~bash
type -a python python3
command -v python
~~~

PowerShell:

~~~powershell
Get-Command python, python3 -All |
    Select-Object Name, CommandType, Path, Definition
~~~

Only after verifying the executable's source should you run the interpreter to inspect runtime details.

### 12.2. Query Python's own executable path

~~~bash
# Run only on verified Python:
python -c 'import sys; print(sys.executable)'
~~~

`sys.executable` prints the interpreter executable per the running Python runtime. This is far more informative than `python --version`, though it does not verify code signatures or resolve every symlink target by itself.

### 12.3. Inspect version and virtual environment prefixes

~~~bash
python -c 'import sys; print(sys.version); print(sys.prefix); print(sys.base_prefix)'
~~~

`sys.prefix` and `sys.base_prefix` normally differ inside a standard Python `venv`. That hints the process runs inside a virtual environment, though it does not replace checking other environment managers.

### 12.4. Hypothetical A and B example

~~~text
A:
sys.executable = /home/dev/project/.venv/bin/python
sys.prefix     = /home/dev/project/.venv
sys.base_prefix= /usr

B:
sys.executable = /usr/bin/python3
sys.prefix     = /usr
sys.base_prefix= /usr
~~~

Reasonable conclusion: A runs the venv interpreter while B runs the base interpreter. Next hypothesis: A activated the venv or had the IDE configured to the project interpreter; no Python reinstall needed.

### 12.5. Compare shell lookup with runtime

If `type -a python` points to a shim while `sys.executable` points to a real interpreter elsewhere, that is normal version-manager design. Never flag it as a bug solely because the two paths differ.

### 12.6. Python Windows launcher

On Windows, some installations provide the `py` launcher; interpreter selection syntax depends on launcher/version. Never treat `py` as a synonym for `python`. Run `Get-Command py -All` or `where.exe py` first, then consult the installed launcher's documentation if needed.

## 13. Python `pip` mismatch — installing into one environment, running another

A companion symptom: Terminal A runs `pip install` cleanly, yet Terminal B's `python` fails to import the package.

### 13.1. Why `pip`'s path can diverge from `python`'s path

`pip` is typically a wrapper/launcher resolved on `PATH`. `pip --version` may belong to interpreter A while shell-selected `python` belongs to interpreter B; aliases, functions, and venvs make this mismatch very common.

### 13.2. Invoke `pip` as a module on the target interpreter

~~~bash
# Use only with verified interpreter:
python -m pip --version
~~~

`python -m pip` binds the `pip` module to the exact `python` selected, rather than resolving an independent `pip` binary on `PATH`. If `pip` is missing in that interpreter, record that fact as evidence instead of masking it with a system-wide install.

### 13.3. Python `sys.path` is another layer

~~~bash
# Use only with verified, authorized Python:
python -c 'import sys; print(*sys.path, sep="\n")'
~~~

`sys.path` depends on interpreter, environment, CWD, startup hooks, and package config. A module can import from an unintended local directory or `PYTHONPATH` even when `sys.executable` matches.

### 13.4. Never mask root causes with global package installs

Avoid `sudo pip install` or altering OS Python directories simply because an IDE misses a package. Inspect the project/test-runner interpreter, lockfiles, environment manager, and permissions first.

### 13.5. Venv activation is not a global transformation

Bash activation typically edits the current shell's `PATH`. PowerShell/CMD activation uses separate scripts subject to profiles/policies. Terminal B will not automatically switch interpreters after Terminal A activates a venv.

### 13.6. Closing the diagnosis

If A and B show different `sys.executable`, document each project's intended path and environment. Fix the IDE interpreter selector, venv activation, or script runner at the right scope; never force every terminal on the machine onto a single Python.

## 14. Shims, version managers, and symlinks — same path can still run different versions

Sometimes `type -a node` or `Get-Command python` returns the **exact same path** in A and B, yet runtime versions still differ. That is no paradox if the resolved file is a **wrapper/shim**.

### 14.1. Shims are a runtime selection layer

Version managers like pyenv, asdf, rbenv, nvm, fnm, volta, or corporate wrappers can use shell functions, shims, and config files to select versions by directory, environment, or project pin file.

### 14.2. Same shim, different working directories

~~~text
Terminal A:
cwd=/workspace/project-a
shim=/home/dev/.tool-manager/shims/python
project target=3.12

Terminal B:
cwd=/workspace/project-b
shim=/home/dev/.tool-manager/shims/python
project target=3.11
~~~

Results are **hypothetical**. Both sessions hit the same shim, yet the shim picks an interpreter based on project config. Verify runtime via `sys.executable` and authorized manager/config sources.

### 14.3. Symlink chains can change after updates

On Linux, `/usr/local/bin/tool` may symlink to `/opt/tool/current/bin/tool`, where `current` switches versions over time. `type -P` reports only the initial path lookup, not the full link chain.

### 14.4. Use read-only metadata/link resolvers

~~~bash
# Substitute verified real absolute path; metadata only.
# ls -l -- /usr/local/bin/tool
# readlink -- /usr/local/bin/tool
~~~

`readlink` and `stat` flags vary across GNU/BSD/macOS; `readlink -f` is not universally portable. Pick the OS-appropriate tool and document which system was inspected.

### 14.5. Shim settings may live inside project files

Do not edit version-manager config files casually if teammates share the project. Compare the project's version pin against the running runtime; any edit needs review, scope, and rollback.

### 14.6. “Same command path” is never enough to close a diagnosis

When a launcher dispatches to a child/runtime, record **launcher path**, **target interpreter**, **working directory**, **environment**, **config**, and **actual version**. Record both path layers in the report.

## 15. Node.js/npm — why do two terminals run different versions?

Node.js frequently exhibits multi-version mismatches because projects pin versions, version managers alter `PATH` per shell, and npm scripts adjust their own environment.

### 15.1. First ask which command the shell picks

Bash:

~~~bash
type -a node npm
command -v node
~~~

PowerShell:

~~~powershell
Get-Command node, npm -All |
    Select-Object Name, CommandType, Path, Definition
~~~

`npm` can be a script wrapper or shim rather than the Node binary itself. Never infer from matching `npm` paths that the underlying Node interpreter matches.

### 15.2. Node runtime can report its own executable

~~~bash
# Run only after verifying node is authorized:
node -p 'process.execPath'
node -p 'process.version'
~~~

`process.execPath` identifies the running Node executable. Pair it with shell lookup to locate shims/managers and CWD-based switches.

### 15.3. npm scripts have an augmented PATH

When running `npm run build`, npm typically prepends local `node_modules/.bin` to the script's `PATH`. Consequently, `tsc`, `eslint`, or a CLI plugin inside an npm script can resolve to a project-local dependency, while typing that same name in the terminal resolves globally or fails as not found.

### 15.4. Never treat `npx` as a harmless diagnostic probe

Package executors like `npx`/`npm exec` can download/install/execute packages depending on version/flags when absent locally. For read-only triage, check `Get-Command`/`type` and package metadata first; run execution tools only when authorized.

### 15.5. A version manager can be a shell function

Managers like nvm often hook into shell startup and mutate `PATH` via shell functions, rather than appearing as standalone binaries under `which`. If a terminal skipped initialization, `node` may fall back to a system installation. Never copy an entire profile wholesale from A to B.

### 15.6. Conclude according to scope

If A runs Node 22 for a new project and B runs Node 20 for a legacy project, both may be right. Check each project's pinned version, effective manager selection, and workflow command instead of forcing every terminal onto one version.

## 16. Java/JDK — terminal version differs from build process

Java commonly confuses at least three layers: `java` on `PATH`, `JAVA_HOME`, and the JVM/toolchain actually used by the IDE or build daemon.

### 16.1. Bash comparing `java` executable and `JAVA_HOME`

~~~bash
type -a java
printf 'JAVA_HOME=%s\n' "${JAVA_HOME-}"
printf 'PATH=%s\n' "$PATH"
~~~

A valid `JAVA_HOME` does not guarantee `java` on `PATH` comes from it. Conversely, `java -version` matching does not prove Gradle/Maven/IDE selected the same JDK.

### 16.2. PowerShell equivalent check

~~~powershell
Get-Command java -All |
    Select-Object Name, CommandType, Path
$env:JAVA_HOME
~~~

This step reads only environment and command discovery without needing to execute Java.

### 16.3. Build daemons have independent lifetimes

A Gradle daemon or IDE language server may have launched before `PATH`/`JAVA_HOME` changed; that background process keeps its own JVM. Diagnosis requires runtime metadata from the build process/settings or authorized process inspection—not merely checking a fresh terminal.

### 16.4. Wrapper scripts can choose their own JDK

`./gradlew` or `mvnw` are explicit paths to project wrappers. A wrapper can inspect environment/config and pick a specific Java binary, independent of `command -v java` in your terminal.

### 16.5. Never edit system-wide `JAVA_HOME` reflexively

Changing `JAVA_HOME` globally can break unrelated apps. Check project toolchain settings, service environments, and JDK compatibility requirements before proposing changes.

### 16.6. Closing evidence

Record the `java` command candidate, `JAVA_HOME`, build-tool/daemon JDK identity, and project version pin. Know **which job runs which runtime**.

## 17. IDEs and integrated terminals — same laptop does not guarantee same environment

A terminal inside VS Code, JetBrains IDEs, or remote workspaces can be a child of an earlier process and have different startup behavior than standalone terminals.

### 17.1. Parent → child chain

~~~text
Desktop / login manager
    +--> IDE process (launched at 09:00, older PATH)
    |       +--> integrated terminal B (opened at 11:00, inherits IDE env)
    |
    +--> standalone terminal A (opened at 11:00, newer PATH)
~~~

Illustrative sketch; some IDEs customize terminal environments via their own config logic. Do not assume every IDE inherits `PATH` untouched.

### 17.2. “Opening a new tab” does not equal “a new parent process”

While the IDE process stays running, new terminals inside it may inherit an environment snapshot captured earlier by the IDE. Inspect IDE version/settings, integrated terminal config, and supported environment-refresh mechanisms.

### 17.3. Selected interpreter differs from terminal command

An IDE can configure an explicit absolute Python interpreter for debuggers/linters/test runners while its integrated terminal still resolves `python` from a different `PATH`. Inspect the **exact failing invocation**: terminal command, Run button, debugger, or test runner.

### 17.4. Launching the IDE from a shell can alter results

An IDE launched from a terminal with an activated venv/version manager receives a different environment than one launched from a desktop icon. Treat this as a hypothesis to measure, not advice to run IDEs with elevated privileges or modify system profiles.

### 17.5. Remote development

An IDE may attach to WSL, SSH, dev containers, or remote workspaces; the integrated terminal runs **inside the remote OS/container** while a standalone terminal runs locally. “Two terminals on the same laptop” then describes only the UI, not where processes execute.

### 17.6. Inspecting without breaking state

In both terminals, record shell/OS/CWD and command discovery. For IDE app-runners, inspect authorized interpreter/executable config and app diagnostics. Never change project settings until you verify the source of truth.

## 18. WSL, SSH, and remote shells — different versions because they are different machines

Before comparing `PATH`, ensure **A and B run on the same OS instance**. Two terminal windows on your screen may connect one to a Linux VM, WSL distro, or SSH server.

### 18.1. WSL and Windows are separate command contexts

Windows PowerShell may pick `C:\...\python.exe`, whereas WSL Bash picks `/usr/bin/python3`. Paths, `PATH` separators, package managers, and binary lookups all differ. Installing Python on Windows **does not install Python inside WSL**.

### 18.2. WSL interop with Windows executables

Some WSL setups allow launching Windows executables from Linux shells and append Windows `PATH` entries, depending on distro/config. If `python.exe` shows up in WSL `PATH`, verify whether it is a Linux interpreter or Windows executable; never assume all distros/CI match.

### 18.3. SSH remote commands

~~~bash
# Illustrative only against an authorized host:
# ssh approved-host 'command -v python3; printf "%s\n" "$PATH"'
~~~

Single-quoted commands execute remotely; the remote server/shell evaluates them per its configuration. Output reflects the **remote command context**, not your local terminal and not necessarily an interactive remote login shell.

### 18.4. Non-interactive SSH may have different startup behavior

SSH interactive logins, non-interactive remote commands, forced commands, and remote IDE sessions can read different startup files. When hitting different versions on the same server, record **how the session started** before blaming packages.

### 18.5. Hostnames/OS names are only partial evidence

Hostnames can collide or be overridden in containers; prompts are customizable. Correlate launcher, remote connection settings, OS/platform, and filesystem mounts where permitted. Never trust matching prompts alone.

### 18.6. Practical takeaway

If A is Windows PowerShell and B is WSL Bash, do not force identical binary paths. Decide which target environment the project expects and configure the toolchain **inside that target environment**.

## 19. Containers, Kubernetes, and CI runners — a new terminal is not the app process

An application inside Docker/Kubernetes/CI has its own environment and filesystem separate from host shells. To diagnose the executing version, inspect the exact **image/container/step and process**.

### 19.1. Host and container have distinct PATHs

Node 22 on the host does not mean Node 22 inside a container image. The image might ship Node 20 or a distroless binary lacking a shell. When recording A/B, note clearly whether each runs on host or container.

### 19.2. `docker exec` spawns a fresh process

~~~bash
# Syntax sample, apply only to authorized containers:
# docker exec APPROVED_CONTAINER /bin/sh -c 'command -v node'
~~~

If `/bin/sh` exists in the image, this inspects `PATH` inside a **newly spawned exec shell**. It **does not automatically measure** the executable image or runtime-mutated environment of the older main application PID.

### 19.3. Dev containers and IDE integrated terminals

An IDE attached to a dev container uses pinned Node/Python inside the image, while your local standalone terminal uses host tools. That isolation is often intentional for reproducibility. Check devcontainer/image config instead of altering host `PATH`.

### 19.4. `kubectl exec` specifies exact namespace/container

~~~bash
# Syntax sample; do not run on production during the lesson:
# kubectl exec -n team-namespace POD -c app -- /bin/sh -c 'command -v java'
~~~

A Pod can run multiple containers/sidecars with different runtimes. Record Kubernetes context, namespace, Pod, container, and image. Minimal Pod images may lack a shell; that does not mean the app runtime is missing.

### 19.5. CI job/step `PATH` changes over steps

A setup action can prepend a toolchain directory for later steps; an earlier script runs the older version. Containerized steps use their own images. Record **which step invokes the executable**, runner shell/OS/version, and effective `PATH` at that exact step.

### 19.6. CI environments can reset between steps

`export PATH=...` inside Step A's shell process does not persist to Step B unless the CI provider offers explicit job-level environment propagation. Never assume “exported earlier means visible everywhere.”

### 19.7. Fix workflow for CI/containers

When root cause lies in an image or CI config, update the reviewed manifest/Dockerfile/setup action, rebuild/roll out via the pipeline, and verify actual runtime. Never manually tweak `PATH` inside an ephemeral container and call production fixed.

## 20. Security — avoiding PATH hijacking while diagnosing

A version mismatch is often benign configuration drift, yet can also signal an untrusted executable shadowing an approved binary.

### 20.1. Red flags to notice

~~~text
PATH=/home/shared/writeable-bin:/usr/bin:/bin
tool candidate #1 = /home/shared/writeable-bin/tool
tool candidate #2 = /usr/bin/tool
~~~

Hypothetical example. If an early directory is writable by untrusted actors and the tool runs with elevated privileges, **PATH hijacking** risk exists. Never execute suspicious candidates just to check `--version`.

### 20.2. Explicit paths are one defense layer

Critical automation should use approved absolute executable paths or explicit operation-to-binary mappings, paired with provenance and directory permission checks. Even an absolute path can traverse tampered symlinks or load unintended shared libraries.

### 20.3. Inspect metadata before executing

For unfamiliar binaries, inspect owner, permissions, size, package origin, digital signatures, or digests using authorized metadata tools. Never judge safety from `--version` output or a directory name containing “trusted.”

### 20.4. Do not alter permissions or delete candidates impulsively

If a suspicious file is found, preserve metadata evidence and alert the system/security owner. Never run `chmod 777`, `sudo mv`, delete someone else's files, or alter a privileged service's `PATH` just to make two terminals agree on a version.

### 20.5. Do not leak secrets via diagnostics

`env`, full `PATH`, command-line arguments, process listings, and tool logs can expose internal paths, URLs, or credentials. Collect only necessary details, redact before ticketing, and avoid dumping entire environments from production services.

### 20.6. The goal is right privilege and right version

A “correct” version launched through an unreviewed shell function or an overly privileged process still demands investigation. Close incidents with **binary provenance, process context, and authorization**, not merely a version string.

## 21. Lab 1 — two Bash terminals with different PATH ordering

This is a **simulated read-and-reason exercise**. You do not need to install two Python versions or edit real `PATH`. If two Bash terminals are available, you may run the **read-only** probes and swap your observed figures into the tables.

### 21.1. Hypothetical evidence from Terminal A

~~~text
$ type python
python is /home/dev/project/.venv/bin/python

$ type -a python
python is /home/dev/project/.venv/bin/python
python is /usr/bin/python

$ printf '%s\n' "$PATH"
/home/dev/project/.venv/bin:/usr/local/bin:/usr/bin

$ python -c 'import sys; print(sys.executable)'
/home/dev/project/.venv/bin/python

$ python --version
Python 3.12.4
~~~

Hypothetical output from trusted tools. `python -c` and `python --version` execute the interpreter and should run only after verifying file authorization.

### 21.2. Hypothetical evidence from Terminal B

~~~text
$ type python
python is /usr/bin/python

$ type -a python
python is /usr/bin/python

$ printf '%s\n' "$PATH"
/usr/local/bin:/usr/bin

$ python -c 'import sys; print(sys.executable)'
/usr/bin/python

$ python --version
Python 3.11.9
~~~

### 21.3. Learner tasks

1. Identify the **first divergence point** between A and B.
2. Explain how prepending `.venv/bin` to `PATH` changes the selected interpreter.
3. Determine whether `hash -r` is needed before checking the venv.
4. Propose one read-only/low-risk check confirming whether A is inside a standard venv.
5. State whether B must be forced to 3.12 or project requirements must be checked first.
6. Propose a scoped fix for Terminal B if it needs to run that project's app.

### 21.4. Analytical solution

**Evidenced cause:** A has `/home/dev/project/.venv/bin` ahead in `PATH` and runs Python from there; B lacks that entry and falls back to `/usr/bin/python`. This is a **process `PATH`/venv scope mismatch**, with zero evidence of a broken installer.

**Follow-up measurement:** `python -c 'import sys; print(sys.prefix); print(sys.base_prefix)'` in A and B once interpreters are verified trusted. Also check which interpreter path the IDE uses and where shell startup/venv activation runs.

**Scoped fix:** Point the project runner/IDE to the venv interpreter via absolute path, or activate the venv for that terminal. Do not alter global Python, run `sudo pip install`, or force every terminal on the machine to match when serving different projects.

### 21.5. Critical caveat

If `type -a` showed a `python` function, inspecting `PATH` alone would have been insufficient. Always inspect all evidence layers before stating root cause.

## 22. Lab 2 — command shadowing without PATH changes

A terminal can resolve a **shell function** sharing a command name ahead of any executable. The lab uses a synthetic name `demo_tool_for_shell_lab` to avoid touching real tools.

### 22.1. Testing in an authorized Bash child

~~~bash
# Illustrates defining a function only inside a fresh Bash child.
# Writes no files and leaves parent PATH untouched.
bash --noprofile --norc -c '
demo_tool_for_shell_lab() {
    printf "%s\n" "function version"
}
type demo_tool_for_shell_lab
demo_tool_for_shell_lab
'
~~~

Expected: the child Bash finds the function and prints `function version`. Parent Bash `PATH` and functions remain untouched. This **simulates command resolution**; it does not mean real Python was shadowed.

### 22.2. Testing in PowerShell scriptblock scope

~~~powershell
# Run only in authorized PowerShell; function stays in child scope.
& {
    function demo_tool_for_shell_lab { 'function version' }
    Get-Command demo_tool_for_shell_lab |
        Select-Object Name, CommandType, Definition
    demo_tool_for_shell_lab
}
~~~

Expected: `CommandType` is `Function` inside the block scope; the function lives in child scope, not as a file on `PATH`. Never use names like `python` or `git` so real tools are unaffected.

### 22.3. Questions

- Why does editing `PATH` fail to affect a function prioritized by the shell?
- Why might external `which` fail to see a function in the parent Bash?
- Why does `Get-Command -CommandType Application` list executables without revealing a shadowing function?
- Did this lab prove which runtime a real application invokes?

### 22.4. Answers

Functions live in the shell's namespace. `PATH` file lookup applies only when resolution reaches external executables. `type`/`Get-Command -All` inspect all command-name layers; external `which` lacks parent shell state. The lab has **not** inspected any external application's runtime.

### 22.5. Clues to look for in a real incident

When `type python` reports a function, run read-only `declare -f python`; in PowerShell, run `Get-Command python -All` and inspect `Definition`. Trace what the function/wrapper invokes and which trusted profile/module loaded it.

## 23. Lab 3 — PowerShell and CMD inspect the same name with different results

This lab simulates two Windows terminals: one PowerShell, one CMD. You do not need Python installed to interpret the evidence.

### 23.1. Evidence A: PowerShell

~~~text
PS> Get-Command python -All | Select Name,CommandType,Path

Name    CommandType  Path
----    -----------  ----
python  Alias
python  Application  C:\Tools\Python312\python.exe
python  Application  C:\Tools\Python311\python.exe
~~~

Hypothetical evidence: PowerShell has an **alias** named `python`, so file-only search results fail to explain what calling bare `python` runs.

### 23.2. Evidence B: CMD

~~~text
C:\> where.exe python
C:\Tools\Python312\python.exe
C:\Tools\Python311\python.exe
~~~

CMD's `where.exe` never lists PowerShell aliases. These two outputs do not contradict each other: they query **two distinct command-discovery mechanisms**.

### 23.3. Tasks

1. Which line proves PowerShell has an alias?
2. Does `where.exe` know about PowerShell aliases?
3. Which property must you query to see where the alias points?
4. Can you conclude the 3.12 file is the actual running executable in PowerShell yet?
5. What should you inspect if `python` in PowerShell opens Microsoft Store instead of an interpreter?

### 23.4. Answers

`CommandType=Alias` flags the need for further inspection. Query `Get-Command python -All | Select Name,CommandType,Definition,Path`. `where.exe` locates files only and ignores PowerShell aliases/functions. Inspect both the alias target and actual runtime before concluding. For WindowsApps App Execution Aliases, check alias settings and approved installations per policy.

### 23.5. Lesson learned

**Diagnostic tools answer specific, narrow questions.** Never claim “one tool is broken because they disagree” until you understand the shell, process environment, and lookup precedence.

## 24. Lab 4 — same shim path, different versions by project directory

This exercise practices distinguishing **launcher path** from **chosen interpreter**. No pyenv/asdf/nvm install is required; analyze the simulated data.

### 24.1. Evidence from Terminal A

~~~text
$ pwd
/workspace/project-a
$ type -a python
python is /home/dev/.manager/shims/python
$ python -c 'import sys; print(sys.executable)'
/opt/python/3.12/bin/python
$ python --version
Python 3.12.4
~~~

### 24.2. Evidence from Terminal B

~~~text
$ pwd
/workspace/project-b
$ type -a python
python is /home/dev/.manager/shims/python
$ python -c 'import sys; print(sys.executable)'
/opt/python/3.11/bin/python
$ python --version
Python 3.11.9
~~~

### 24.3. Investigation questions

1. Did `PATH` lookup actually differ?
2. Why is `type -a` identical while `sys.executable` differs?
3. Is there any evidence the package manager installation is corrupt?
4. Where do you check next: shim, project version config, CWD, or OS?
5. If both projects require different versions, is this difference a bug?

### 24.4. Answers

**Lookup candidates match:** both resolve to the shim path. **Runtimes differ:** `sys.executable` shows two separate interpreters. Strong hypothesis: the shim selects versions by CWD/config, though you should not assert the exact manager until reading its source/config. Check each project's pin files, approved manager status commands, and CWD. When requirements differ, this is **intended behavior**.

### 24.5. Falsifiable check

In Terminal A, without editing files, record the manager's configured/current version output (if authorized by tool docs and policy) alongside the project path; compare with B. If selection does **not** follow CWD/config, inspect environment variables, symlink targets, and wrapper logic.

### 24.6. Avoid a harmful “fix”

Never hardcode global `PATH` straight to a single Python binary just to make both print the same version, as that bypasses project-local version pinning and breaks reproducibility.

## 25. Lab 5 — IDE terminal, service, and CI run in three distinct contexts

A script prints the right version in the terminal, yet the IDE Run button or CI invokes a different build. Separate **which invocation** failed from **which window you are viewing**.

### 25.1. Template comparing three execution mechanisms

| Measurement | Standalone terminal | IDE Run/Debug | CI job |
| --- | --- | --- | --- |
| Invoked executable | Command discovery | IDE interpreter config | Runner/job config |
| Caller `PATH` | Terminal process | IDE/app child | CI step/process |
| CWD | Current terminal | Workspace/runtime settings | Job workspace |
| Toolchain setup | Shell profile/venv | IDE settings/plugins | Setup action/container image |
| Runtime evidence | `sys.executable`/`process.execPath` | App diagnostics/logs | Exact job-step logs |

This table is a measurement framework, not an assertion that values match or differ.

### 25.2. Exercise with dummy data

~~~text
Stand-alone Bash: node 22, cwd=/workspace/app
IDE Run button:  node 20, configured runtime=/opt/node20/bin/node
CI step:         node 18, container image=node:18
~~~

What they share is the project directory; what differs is the **launcher contract**. You cannot fix the CI image by editing `PATH` in your local Bash terminal.

### 25.3. Questions

- What controls the IDE Run button's runtime?
- What controls the CI step's runtime?
- Does a standalone terminal's `PATH` alter an already-started app/container process?
- If the project pins Node 20, which environment may currently be right?
- What measurement must be captured inside the actual process to avoid guesswork?

### 25.4. Answers

IDE runtime settings and CI image/setup actions are the first configs to check; standalone terminal `PATH` does not directly govern either. If the project pins Node 20, the IDE is likely right while terminal/CI drifted. Measure `process.execPath`/`process.version` from inside the exact process or authorized app diagnostics.

### 25.5. Advanced check: current session vs running process

If the IDE debugger launched at 09:00 and a new terminal opened at 10:00, `Get-Command node` at 10:00 does not prove the debugger uses the newer binary. Check process start time and image/runtime identity with permitted metadata tools.

### 25.6. Never treat a console screenshot as complete evidence

A screenshot often omits CWD, shell, launcher, `PATH`, PID, or shows output from a different command than the failing app. Record structured metadata, versions, and timestamps from **where the command actually executes**.

## 26. Choosing a scoped fix with rollback

Once root cause is verified, the **smallest scoped fix** usually outperforms editing system-wide `PATH` or reinstalling tools.

### 26.1. If caused by shell process `PATH`

Update the **project's or relevant account's** shell/terminal launcher configuration, or use an approved absolute executable path in scripts needing determinism. Know where current `PATH` entries came from, insertion order, and side effects on other commands.

### 26.2. If caused by Bash command hash

After recording evidence, run `hash -r` in the **affected Bash session** to refresh the cache. Do not apply it to PowerShell/CMD as a generic fix. If nothing changes, the cache hypothesis is falsified.

### 26.3. If caused by an alias/function

Find where it is defined in startup profiles/modules, who owns it, and why it exists. Make only reviewed edits; never delete functions/aliases from someone else's global profile just to force binary lookup.

### 26.4. If caused by Python venv

Configure the IDE/test runner to use `/path/to/project/.venv/bin/python` (or the Windows venv interpreter path), or activate the venv for that project session. Ensure the **project job picks the right interpreter**; global Python needs no change.

### 26.5. If caused by a version-manager shim

Update the project version pin, manager config, or initialization when authorized and aligned with project requirements. Never bypass shims with global `PATH` overrides when projects rely on distinct versions.

### 26.6. If caused by IDE parent environment

Check how the IDE spawns terminals/debuggers and whether it supports environment refresh. A controlled IDE restart picks up updated `PATH`, though it does not fix an explicit project-runner config. Never discard unsaved work just to test a guess.

### 26.7. If caused by CI runner/container/service

Update the job config, setup action, image build, service unit, or manifest, then deploy via approved pipeline. `export PATH` on a laptop never alters CI or running services.

### 26.8. If an untrusted file exists

Treat as an integrity/security issue: **do not execute it**, widen permissions, or delete files impulsively. Alert the system owner, verify artifact/package provenance, and audit directory permissions.

### 26.9. Minimum rollback plan

~~~text
Cause: <evidence-backed source>
Intended scope: <project/shell/IDE/CI/service>
Change owner: <approved owner>
Before: <resolved command type/path/runtime/version>
Change: <one reviewed configuration update>
Expected after: <same invocation, correct runtime>
Rollback: <restore previous config/version image>
Verification: <same shell/cwd/launcher + business test>
~~~

Never list unverified assumptions as facts. In production, assess blast radius and maintenance windows before applying changes.

### 26.10. Re-measure inside the **exact failing context**

If the IDE Run button failed, do not test only `python --version` in Terminal A. If CI failed, verify the exact CI step; if a service failed, inspect the service runtime after approved rollout/restart. Compare **identical evidence types** before and after.

### 26.11. Do not equate “same version” with “right version”

A project may intentionally pin Python 3.11 while system Python is 3.12. A proper fix means the application uses its mandated runtime and tests pass—not forcing all shells onto one version.

### 26.12. Maintaining reproducibility

Prefer project-local version pins/toolchains, lockfiles, container image digests, trusted absolute tool paths in automation, and documented environment setups. Appending an undocumented `PATH` line to `.bashrc` almost guarantees the incident recurs in someone else's terminal.

## 27. 30-step diagnostic runbook for mismatched terminal versions

This runbook is a **decision sequence**, not 30 mandatory commands. Its purpose is gathering low-risk evidence, isolating the divergence layer, applying a controlled fix, and proving resolution.

### 27.1. Phase A — incident description

1. Record exact command names and arguments in A and B, not just error screenshots.
2. Record the printed version from each terminal and the observation timestamp.
3. Record the **project-required version** from a reviewed source.
4. Confirm whether both commands run on **the same OS/host/container**.
5. Identify terminal app, shell executable/version, and user identity.
6. Record CWD of each affected process/shell.
7. Do not edit `PATH`, profiles, venvs, or install packages before gathering evidence.
8. If a candidate executable looks untrusted, stop executing it and escalate per security workflow.

### 27.2. Phase B — command resolution

9. In Bash, run `type -a NAME` and `command -v NAME` in both A and B.
10. If Bash reports a function/alias, inspect its definition via `declare -f`/`alias`.
11. If suspecting Bash cache, record `hash -t NAME` before resetting.
12. In PowerShell, inspect `Get-Command NAME -All` and `CommandType`/`Definition`/`Path`.
13. In CMD, inspect `where.exe NAME`, current directory, `PATH`, and `PATHEXT`.
14. Distinguish command lookup results from the underlying process image/launcher.
15. On “not found,” check directory paths, execute permissions/ACLs, and command spelling before installing anything.

### 27.3. Phase C — PATH and environment origin

16. Capture `PATH` of the exact A/B processes preserving entry order; redact before sharing.
17. Compare higher-precedence directories containing same-named executables.
18. Record parent launcher: GUI/IDE, standalone terminal, SSH, WSL, container, CI, or service.
19. Determine login/interactive/non-interactive startup mode and profile scope.
20. Verify venv/version-manager activation, project CWD, and pin files where relevant.
21. If path candidates match, inspect symlink/shim/wrapper chains and trusted sources.
22. Never clear caches or reload profiles as your first diagnostic step, as that destroys evidence.

### 27.4. Phase D — executing runtime/process

23. Once the executable is verified authorized, inspect Python `sys.executable`, Node `process.execPath`, or app-specific runtime identity.
24. For long-running processes, check PID/start time/image path with permitted APIs rather than probing a new shell.
25. Compare the debugger/build-daemon/CI-job toolchain against the terminal command.
26. Verify dependencies from inside the exact runtime (e.g., `python -m pip` instead of standalone `pip`).

### 27.5. Phase E — conclusion and remediation

27. State root cause citing at least two comparative A/B observations and one falsifying check against alternative hypotheses.
28. Choose the smallest governed fix scope: project, shell profile, IDE, CI, image, or service.
29. Prepare rollback, apply through approved channels, and re-test in the exact same context.
30. Document before/after command type/path, actual runtime/version, exit status, and workflow tests, noting gaps or unverified areas.

### 27.6. Closing report template

~~~text
STATUS: <resolved / unresolved / blocked>
INCIDENT: <identifier>
EXPECTED_RUNTIME: <project requirement>
A: <shell, cwd, PATH precedence, resolved type/path, runtime/version>
B: <shell, cwd, PATH precedence, resolved type/path, runtime/version>
DIFFERENCE_LAYER: <name lookup / PATH / cache / shim / launcher / process>
ROOT_CAUSE: <evidence, not intuition>
CONFIDENCE_AND_GAPS: <what is not yet verified>
FIX_SCOPE: <reviewed config location>
ROLLBACK: <approved plan>
RETEST: <same invocation/runner, observed output and exit code>
SECURITY: <redacted paths; executable provenance checked if necessary>
~~~

Mark “resolved” only after the **exact failing workflow** passes verification—never merely because some terminal printed the desired version.

## 28. Symptom matrix: do not misdiagnose the divergence layer

| Symptom | Primary hypothesis | Evidence to inspect | What NOT to do immediately |
| --- | --- | --- | --- |
| Bash `type` reports function | Function shadows executable | `declare -f NAME`, `type -a` | Reinstall tool |
| Bash `which` differs from `type` | Alias/function/builtin | `type NAME`, `command -V` | Trust `which` alone |
| Bash `hash -t` shows old path | Cached lookup | Hash vs candidates/`PATH` | Delete external files |
| `PATH` A starts with `venv/bin`, B doesn't | Venv/activation scope | `type -a`, `sys.executable` | Alter system Python |
| Same `PATH` yet different runtime | Shim/config/parent/alias | Shim chain, CWD, runtime | Edit `PATH` blindly |
| Same shim, different project CWD | Project-specific version pin | Manager config + effective runtime | Remove manager |
| IDE terminal differs from standalone | Parent env/profile | IDE launch time/settings | Reinstall IDE |
| IDE Run button differs from IDE terminal | Interpreter selector/debugger | App-runner executable path | Change only terminal `PATH` |
| CMD `where.exe` differs from PowerShell | Different command discovery | `Get-Command -All` vs `where.exe` | Call wrong tool |
| PowerShell `where` finds no files | Alias to `Where-Object` | `Get-Command where` | Uninstall Windows tools |
| Windows `python` opens Store | App Execution Alias | `WindowsApps` candidate/alias | Manually delete `WindowsApps` files |
| PowerShell 5.1 vs 7 output differs | Host/profile/native binding | `$PSVersionTable`, lookup | Blindly copy profiles |
| CMD picks `.cmd` over `.exe` | `PATHEXT`/suffix/wrapper | `where.exe`, target extension | Edit machine `PATHEXT` |
| `pip` installs yet app fails import | Pip/interpreter mismatch | `python -m pip`, `sys.executable` | `sudo pip install` |
| `node` in npm script differs outside | Local `node_modules/.bin` | Script `PATH`/config | Arbitrary global installs |
| `java -version` right, Gradle wrong | Daemon/`JAVA_HOME`/toolchain | Build runtime settings | Change global JDK |
| SSH session differs from local | Remote OS/login config | Connection/remote shell/`PATH` | Edit laptop `PATH` |
| WSL Bash differs from Windows PS | Different OS instances | WSL distro and exe paths | Conflate directories |
| Docker shell differs from host | Separate image/FS/`PATH` | Image, container, process | Install on host |
| `kubectl exec` differs from app runtime | Exec is new process vs app PID | Container/image/app logs | Infer app env from exec |
| CI step B differs from step A | Setup action scope | Job/step environment | Export locally |
| Opening new tab changes nothing | Parent IDE env/config | IDE process lifetime | Spam new tabs |
| Right path yet wrong `--version` | Wrapper/symlink/runtime | File chain + process | Conclude from path alone |
| Binary on `PATH` yet won't run | Permissions/format/ABI | File metadata, OS errors | Re-add to `PATH` |
| Unfamiliar binary ahead on `PATH` | Shadowing/security | Directory ACL/provenance | Run `--version` on unknown file |
| `PATH` updated yet service old | Already-running process | PID/start/image identity | Edit profile only |
| Right version yet app test fails | Dependencies/runner/args | Actual workflow diagnostics | Mark resolved |
| Lacking permission to query info | OS privacy/security policy | Approved diagnostic channel | Elevate privileges improperly |

### 28.1. “Not found” does not mean “not installed”

A shell failing to resolve a command in one context can stem from `PATH`, permissions, spelling, aliases/modules, or script environments. The binary may exist outside `PATH` or under another name. Never run installers before verifying.

### 28.2. “Permission denied” is not a version problem

An executable at the right path lacking execute permission, blocked by OS policy, or missing its interpreter errors on launch. Adding its directory to `PATH` does not fix permissions or binary formats. Read file metadata and actual errors.

### 28.3. Two terminals printing the same version can still run different executables

A and B both printing Python 3.12 might use different executable paths or separate venvs. `--version` reveals only a version string, proving neither shared dependencies, CWD, nor file identity.

### 28.4. Bash `type -a` returning multiple files is not automatically abnormal

Multiple candidates are expected when a system hosts multiple tool versions or packages. What matters is which one gets selected, by which config, and for what purpose.

### 28.5. PowerShell `Get-Command` returning a module function

A module can expose a function sharing a native utility's name. Before invoking `where.exe` to dispute it, remember PowerShell discovery uses command-type precedence and module discovery.

### 28.6. Exit codes, stderr, and business output

A CLI can print a version string yet exit nonzero, or a wrapper can skip the actual operation. When verifying fixes, check exit status and workflow outcomes, not stdout alone. Capture Bash `$?` immediately; PowerShell native `$LASTEXITCODE` differs from Boolean `$?`.

### 28.7. When to stop investigating and report a blocker

If an executable path shows signs of tampering, process metadata permissions are restricted, remote environments are unreachable, or project requirements are undefined, document the **specific blocker** and owner needed. Never guess or bypass access controls.

### 28.8. Evidence quality and confidence

A solid root cause includes: lookup outputs from A and B, origin of the selected file/shim, runtime or process identity evidence, an explanation of **why** that origin caused the version difference, and a falsifying check. If any link is missing, label it a “hypothesis,” not “confirmed.”

## 29. Exercises A–Z with answers

All exercises use simulated data. Learners identify the **evidence type**, **probable cause**, and **safe next step**. No installing/removing packages, editing global `PATH`, or running unverified programs is needed.

### Exercise A — Two Python versions

**Facts:** A prints 3.12, B prints 3.11. Both on the same laptop.

**Answer:** Insufficient to conclude. Identify shell/OS/process `PATH`/CWD, command resolution, and interpreter path on both sides. Same laptop does not ensure same environment.

### Exercise B — PATH order

**Facts:** A has `/venv/bin:/usr/bin`, B has `/usr/bin`; both contain `python`.

**Answer:** A's leading venv path is a strong hypothesis; verify `type -a` and `sys.executable` before concluding. No Python reinstall needed.

### Exercise C — `which` differs from `type`

**Facts:** Bash `which python` prints `/usr/bin/python` while `type python` reports a function.

**Answer:** External `which` searches files on `PATH` without seeing the parent Bash's functions. Run `declare -f python`; never treat `which` as the single source of truth.

### Exercise D — Missing hash entry

**Facts:** `hash -t tool` exits nonzero, yet `type -a tool` finds the file.

**Answer:** Absence from the hash table only means the command hasn't been cached yet, not that it is uninstalled. Do not clear the hash just because the table is empty.

### Exercise E — Cache remembering an old path

**Facts:** Bash hash table points to `/old/bin/tool` while `PATH` now lists `/new/bin` first.

**Answer:** Record evidence, verify shell/cached path, and check whether `PATH` was reassigned. If permitted, test `hash -r` in the **test session** and re-check lookup; do not delete files.

### Exercise F — New tab still prints old version

**Facts:** Opening another IDE tab leaves the version old, while a standalone terminal shows the new version.

**Answer:** The IDE parent environment or terminal settings may retain the older `PATH`. Inspect launcher/IDE process/terminal config; never assume every new tab reads fresh OS environment settings.

### Exercise G — Python interpreter selector

**Facts:** IDE Run button uses Python 3.11; integrated terminal uses Python 3.12.

**Answer:** The Run button has its own interpreter setting independent of terminal `PATH`. Inspect runner/debugger config and app runtime `sys.executable`.

### Exercise H — Venv activation

**Facts:** Terminal A activated a venv; B did not.

**Answer:** Activation edits shell A's `PATH`; B does not inherit it. B needs the project's interpreter path or its own session activation—not a Python reinstall.

### Exercise I — `pip` mismatch

**Facts:** `pip --version` in A belongs to a venv, yet the app runs under another interpreter.

**Answer:** Run `/path/to/app/python -m pip --version` to check `pip` for the actual runtime. Global package installs normally fail to fix interpreter mismatches.

### Exercise J — `JAVA_HOME`

**Facts:** Terminal `java -version` shows JDK 21, yet the build tool still uses JDK 17.

**Answer:** Check `JAVA_HOME`, Gradle/Maven/IDE toolchain settings, and daemon/process runtimes; terminal `PATH` lookup does not determine the build JVM.

### Exercise K — Same shim, different runtime

**Facts:** `command -v python` prints `~/.manager/shims/python` in both terminals, yet `sys.executable` differs.

**Answer:** The shim may pick an interpreter by CWD/project config or environment. Check manager settings, runtime executable, and project pins rather than assuming identical shims run identical binaries.

### Exercise L — Node npm script

**Facts:** `eslint` inside `npm run lint` reports a different version than `eslint` in the terminal.

**Answer:** npm scripts prepend `node_modules/.bin` to `PATH`. Compare local dependencies and script environment; do not install globally reflexively.

### Exercise M — PowerShell `where`

**Facts:** A learner runs `where python` in PowerShell and concludes Python is absent.

**Answer:** `where` normally aliases `Where-Object`. Use `Get-Command python -All`; for the Windows file locator, run `where.exe python` explicitly on Windows.

### Exercise N — PowerShell `Get-Command -All`

**Facts:** `Get-Command foo -All` lists a function and an application, while `Get-Command foo -CommandType Application` lists only the executable.

**Answer:** Filtering by `Application` hides the function without proving bare `foo` bypasses it. Review full command discovery and the function's `Definition`.

### Exercise O — Windows `PATHEXT`

**Facts:** A folder contains `tool.cmd` and `tool.exe`. CMD and another launcher run different files.

**Answer:** Check `PATHEXT`, explicit extensions, shell/API search rules, and current directory. Never edit machine-wide `PATHEXT` before confirming the contract.

### Exercise P — Windows Store Python

**Facts:** Typing `python` in one terminal opens the Microsoft Store prompt; the other runs real Python.

**Answer:** A Windows App Execution Alias/launcher may be selected. Check `Get-Command python -All`/`where.exe python`, inspecting `WindowsApps` candidates and approved installations per permissions.

### Exercise Q — Old service

**Facts:** Terminal `PATH` was updated, yet a running service still uses old Java.

**Answer:** The service process started before the environment change and retains the old JVM. Inspect process image/start time and service configuration; perform an approved controlled rollout/restart.

### Exercise R — SSH remote command

**Facts:** Local Bash sees tool 2.0; an SSH remote command sees tool 1.0.

**Answer:** Different host/process and possibly different startup shell. Record remote `PATH`/shell/context; never edit local `PATH` to fix a remote environment.

### Exercise S — WSL

**Facts:** Windows PowerShell runs Python 3.12; WSL Bash runs Python 3.11.

**Answer:** Two OS contexts with separate filesystems and package managers. Verify which OS the project targets; do not treat the mismatch as a broken installation.

### Exercise T — Docker `exec`

**Facts:** `docker exec ... which node` reports v22 while app logs show v20.

**Answer:** `exec` creates a new process whose environment/path need not match the long-running app process. Inspect container/image/entrypoint, app runtime/start time, and whether multiple containers exist.

### Exercise U — CI setup action

**Facts:** CI step 1 has Node 18; step 3 after a setup action has Node 22.

**Answer:** The setup action modifies `PATH`/toolchain for later steps; steps need not share environments. Check job ordering and which step runs the app.

### Exercise V — Binary on `PATH` fails to run

**Facts:** `type -a tool` locates the file, yet running it returns permission denied.

**Answer:** Lookup and execution are distinct requirements. Check file/mount permissions, interpreter/shebang, OS loader/architecture, and user identity. Never re-add the directory to `PATH`.

### Exercise W — Suspicious file ahead on `PATH`

**Facts:** A high-privilege service's `PATH` starts with a shared writable directory holding a matching executable name.

**Answer:** `PATH` hijacking risk. Do not execute the suspicious candidate; capture metadata evidence, notify the security owner, and fix `PATH`/permissions via governed workflow.

### Exercise X — Matching version yet import fails

**Facts:** Both terminals report Python 3.12, yet one fails to import a package.

**Answer:** Version strings do not prove matching interpreter paths, `sys.path`, venvs, or packages. Compare `sys.executable`, prefixes, and module paths of the actual app processes.

### Exercise Y — Picking the “newest” version

**Facts:** B uses JDK 17 per project toolchain; A has JDK 21. Should B be changed to JDK 21?

**Answer:** Not without checking project requirements and build compatibility. Newest is not always right; inspect the real job and fix only if out of contract.

### Exercise Z — When is “resolved” justified?

**Facts:** Both Terminals A and B now show Node 22, yet CI builds still use Node 18.

**Answer:** The incident is unresolved if CI is the failing workflow. Update the right runner/job/image, re-run the approved pipeline, and record process/runtime/exit status/artifact evidence.

### 29.1. True/False reinforcement table

| Statement | True/False | Explanation |
| --- | --- | --- |
| Two terminals on the same machine definitely share `PATH` | False | Process environments differ |
| Every new terminal tab automatically sees system-wide `PATH` edits | False | Depends on parent/launcher |
| Bash `type` can report aliases/functions | True | Shell-aware lookup |
| External `which` always sees Bash functions | False | Normally lacks shell state |
| `command -v` always returns an absolute executable path | False | May be builtin/function/alias |
| Empty Bash hash table proves tool isn't installed | False | Simply not cached yet |
| `hash -r` can refresh Bash cached paths | True | Inside that shell session |
| `hash -r` fixes every version mismatch | False | Does not fix venv/shim/IDE/service |
| An earlier `PATH` entry can change which command runs | True | Follows search precedence |
| Adding to `PATH` in shell A changes terminal B | False | Process-local |
| IDE Run button always uses the integrated terminal's Python | False | Uses separate interpreter settings |
| Python `sys.executable` helps verify the interpreter | True | Process runtime evidence |
| `pip` always belongs to the `python` on `PATH` | False | May come from another install |
| `python -m pip` ties `pip` to the invoked interpreter | True | When `pip` module is installed |
| Same shim path guarantees same runtime version | False | Depends on manager/project config |
| npm scripts can prepend local `node_modules/.bin` | True | Dedicated script `PATH` |
| `JAVA_HOME` always dictates which `java` runs from `PATH` | False | `PATH` and toolchain are separate |
| PowerShell `where` always invokes the Windows locator | False | Typically an alias |
| `Get-Command -All` can return multiple `CommandType`s | True | Alias/function/cmdlet/app |
| CMD `where.exe` lists all PowerShell aliases | False | File discovery only |
| Windows `PATHEXT` can influence command lookup | True | Depends on shell/API |
| SSH remote commands use the laptop's `PATH` | False | Remote process environment |
| `docker exec` always inspects the old app process | False | Creates a separate process |
| Matching version output proves a binary is trusted | False | Not provenance |
| A long-running service can keep using an older runtime | True | Process lifetime |
| A project requiring an older version can be intentional | True | Per contract |
| Fixed once an arbitrary terminal prints the new version | False | Re-test the failing workflow |

## 30. Practice completion checklist and lessons learned

Check off only after gathering **evidence in the two actual terminals/workflows**, never merely from reading commands. Mark non-applicable items `N/A` with a reason.

### 30.1. Context and requirements

- [ ] I know the exact command and arguments in Terminals A and B.
- [ ] I recorded observed versions in both at roughly the same time.
- [ ] I identified the approved project requirement or version pin.
- [ ] I distinguished “two windows on the same machine” from “two processes sharing OS/environment.”
- [ ] I verified the actual shell in each terminal (Bash/POSIX `sh`/PowerShell/CMD).
- [ ] I verified shell versions and where each terminal/app launched from.
- [ ] I recorded user identity and working directory appropriately.
- [ ] I identified remote SSH, WSL, container, IDE/CI/service layers if present.
- [ ] I did not guess another process's `PATH` from an unrelated open terminal.
- [ ] I did not alter profiles/`PATH` or reinstall tools before gathering evidence.

### 30.2. Command discovery

- [ ] Bash: I ran `type NAME` and `type -a NAME` where applicable.
- [ ] I know `command -v` does not always return a file path.
- [ ] I did not treat external `which` as sole evidence.
- [ ] I distinguished aliases/functions/builtins from file commands.
- [ ] I read function/alias definitions when shadowed.
- [ ] I checked Bash `hash -t` when suspecting command caching.
- [ ] I did not treat an empty hash table as proof a tool is absent.
- [ ] I did not run `hash -r` before capturing diagnostic state.
- [ ] I know Bash refreshes hashed paths when `PATH` is reassigned.
- [ ] I compared `PATH` entry ordering and duplicate-named candidates.
- [ ] I inspected relative, empty, or writable directories in `PATH`.
- [ ] I did not confuse the shell-resolved path with the final runtime process.
- [ ] I checked symlinks, wrappers, script shebangs, and version-manager shims.
- [ ] I checked whether a launcher/shim picks versions by CWD/config.

### 30.3. PowerShell, CMD, and Windows

- [ ] PowerShell: I inspected `Get-Command NAME -All`.
- [ ] I know `CommandType`, `Definition`, `Source`, and `Path` are not identical.
- [ ] I know `where` is normally PowerShell's `Where-Object` alias.
- [ ] I invoke `where.exe` explicitly for Windows file lookup, avoiding the alias.
- [ ] I recorded `$PSVersionTable` and distinguished Windows PowerShell from PowerShell 7.
- [ ] I know `$env:PATH` is Process-scoped, not automatically Machine/User.
- [ ] I used the OS-appropriate `PATH` separator when splitting entries.
- [ ] In CMD, I inspected `PATH`, `PATHEXT`, and current directory.
- [ ] I did not treat `where.exe` as evidence for PowerShell aliases/modules.
- [ ] I accounted for `.cmd`/`.bat` wrappers differing from native `.exe`.
- [ ] I know `WindowsApps` App Execution Aliases can intercept `python`.
- [ ] I did not edit `PATHEXT` or machine-wide registry settings just to experiment.
- [ ] I did not equate GUI ShellExecute/App Paths behavior with CMD lookup.

### 30.4. Runtime and ecosystem

- [ ] I distinguished `python`, `python3`, `py`, and `pip`/`pip3`.
- [ ] When authorized to run Python, I inspected `sys.executable` inside the right process.
- [ ] I checked venv `prefix`/`base_prefix` where relevant.
- [ ] I used `python -m pip` to check `pip` for the exact interpreter.
- [ ] I avoided editing global Python/packages when the fault was venv/IDE scope.
- [ ] For Node, I inspected `process.execPath` and `process.version` when authorized.
- [ ] I checked npm script `PATH` and `node_modules/.bin`.
- [ ] I avoided package executors that auto-download software as “harmless probes.”
- [ ] For Java, I separated `JAVA_HOME`, the `java` launcher, and build-tool JVMs.
- [ ] I checked daemons/test runners launched prior to `PATH` changes.
- [ ] I know IDE Run/Debug can use a different interpreter than the integrated terminal.
- [ ] I did not infer container/app process state from a fresh `docker exec` shell.
- [ ] I verified the exact CI step/image/runner where the error occurred.
- [ ] I confirmed executable trust and permissions before running `--version`.

### 30.5. Conclusion, fix, and re-test

- [ ] I compiled an A/B table covering shell, CWD, `PATH` precedence, and command type/path.
- [ ] I collected runtime/process identity evidence where authorized.
- [ ] I separated observed facts from hypotheses and unverified gaps.
- [ ] I ran at least one falsifying test against the root-cause hypothesis.
- [ ] I pinpointed the exact divergence layer: alias, `PATH`, cache, shim, launcher, or process.
- [ ] I defined a **properly scoped fix** with the approved owner.
- [ ] I prepared a rollback plan without impacting unrelated projects.
- [ ] I avoided privilege escalation or system edits when project config sufficed.
- [ ] I omitted secrets, full environments, and raw arguments from public tickets.
- [ ] I re-tested with the exact command, shell, CWD, and launcher after changes.
- [ ] I confirmed the actual runtime/version and business workflow match requirements.
- [ ] I documented untested environments or permission blockers.
- [ ] I captured diagnostic findings into a reproducible runbook.

### 30.6. Final self-check question

A colleague says: “`where.exe python` on Windows prints two paths, while the IDE terminal reports a different version than the Run button. So we just put the newer Python at the top of `PATH` and reboot the machine, right?”

**Passing answer:** Not yet. First check whether the Run button points to a fixed interpreter path; inspect the exact shell's command discovery with `Get-Command -All` and `where.exe` (two tools with different scopes), each process's `PATH`, app execution aliases/venvs/version managers, and `sys.executable` inside the actual process when permitted. Update only the IDE/project or parent environment if evidence supports it. Editing global `PATH` and rebooting without knowing root cause can break reproducibility for other projects.

### 30.7. Compact decision table

| Standout evidence | Working conclusion | Next check |
| --- | --- | --- |
| A/B differ in OS/remote/container | Different execution contexts | Inspect environment where code actually runs |
| A/B differ in alias/function | Command shadowing | Review definitions/startup sources |
| A/B differ in `PATH` order | Search precedence | Trace which owner added the entry |
| A/B differ in Bash hashed path | Possible cache | Capture evidence then reset in test session |
| Same shim yet different runtime | Manager/project selection | Check CWD/config/effective runtime |
| Different `sys.executable` | Different Python interpreter | Venv/runner/requirements |
| `Get-Command` differs from `where.exe` | Shell discovery vs file locator | Inspect `CommandType`/`Definition` |
| CLI works in terminal, fails in IDE Run | IDE-specific launcher | Runner/interpreter config |
| Local CLI works, CI fails | Different CI job/image/setup | Measure inside the actual step |
| Unusual file ahead on `PATH` | Executable integrity risk | Stop running it; security review |
| Same version yet app fails | Dependency/CWD/process mismatch | Verify workflow and output |

### 30.8. Five quick principles to remember

1. **Measure the right process:** terminal apps, tabs, IDE runners, containers, and services do not automatically share environments.
2. **Ask the shell first:** aliases/functions/builtins can shadow executables on `PATH`.
3. **Ask the runtime next:** shims/symlinks/launchers can dispatch to a different interpreter than the file found.
4. **Fix at the right layer:** profile, project pin, venv, IDE, CI, or service per evidence—never edit machine-wide `PATH` on gut feel.
5. **Re-test the right workflow:** success is not two matching version strings, but the application running the right toolchain and meeting its contract.

**Conclusion:** **Diagnosing a tool running different versions between two terminals** is a problem of **command resolution, process environments, config sources, and actual executing runtimes**. Bash provides `type`, `command -v`, and `hash`; PowerShell provides `Get-Command -All`; CMD provides `where.exe` and `PATHEXT`. Yet lookup tools explain only one layer: inspect aliases/functions, `PATH` ordering, symlinks/shims, venvs/version managers, IDE parent environments, CI/container/SSH contexts, and already-running processes. Collect parallel evidence from A and B, state falsifiable hypotheses, verify exact interpreter/file identity, apply a scoped configuration fix with clear rollback, and re-verify the real workflow. Two differing versions can be **completely valid behavior** when two projects demand different runtimes; the ultimate standard is always **right version, right process, right privilege, and right outcome**.
