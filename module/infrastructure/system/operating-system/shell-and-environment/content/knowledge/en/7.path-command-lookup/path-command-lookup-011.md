# Checking Tool Versions When Multiple Installations Exist

> **Chapter:** PATH and Command Lookup  
> **Scope:** Clarifying **which installation** the shell is running when a machine has multiple Python, Node.js, Java, Git, or same-named tools. The focus is on command name resolution, PATH ordering, aliases/functions, symbolic links, version-manager shims, and verifying the **exact executable + exact version + exact environment** in Bash/POSIX shells and PowerShell. The goal is accurate diagnosis without arbitrarily modifying system configuration.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish the **installed tool**, the **typed command name**, the **shell-resolved command**, the **final executable file**, and the **reported version**.
2. Explain why the same `python`, `node`, or `java` command can run different versions when changing PATH, switching terminals, or using IDEs, virtual environments, or CI.
3. Properly use `command -v`, `command -V`, `type -a`, and `hash` in appropriate Bash/POSIX environments; know the limitations of `which`.
4. Use `Get-Command`, `Get-Command -All`, `$env:PATH`, `where.exe` on Windows, and PowerShell's call operator `&`.
5. Cross-check the **executable path** against version info reported by the tool itself, rather than relying solely on a single `--version` output.
6. Inspect special cases: symbolic links, wrappers, shims, multi-architecture executables, Python/pip mismatches, and PATH differences between terminals and jobs.
7. Write repeatable checklists and checks before running scripts, builds, or automation tasks.

**Prerequisites:** Familiarity with CWD, absolute/relative paths, environment variables, and quoting syntax. The labs use **mock tools** created in a dedicated directory; no real software is installed or removed.

## 2. Core problem: “Version X is installed” does not mean “Version X is running”

Suppose a machine has:

~~~text
/opt/tools/python-3.12/bin/python3
/usr/local/bin/python3
/usr/bin/python3
~~~

Each path may point to a different Python build. When you type:

~~~sh
python3 --version
~~~

The shell must decide **which command `python3` means** before running it. Therefore, investigation does not stop at “what version did the command report?”; it includes:

1. Which shell is this, and in which session/process is it running?
2. Does `python3` resolve to an alias, function, builtin, script, shim, or external program?
3. If an external program, which path is chosen?
4. Is that path a symbolic link or wrapper forwarding to another version?
5. When invoking that exact target, which version does the tool **actually** report?
6. Does the job/IDE/script use the same PATH and executable as the terminal?

~~~text
User types:  tool --version
                 |
                 v
      Shell looks up "tool"
                 |
     +-----------+-------------------+
     |           |                   |
  Alias/func  Builtin/cmdlet   Search in PATH
     |           |                   |
     +-----------+-------------------+
                 |
                 v
       Selected command / wrapper
                 |
             (possibly)
                 v
      Symlink / shim / launcher
                 |
                 v
          Actual program
                 |
                 v
           Version output
~~~

**No single lookup command** verifies all of these layers across every operating system and shell. A reliable workflow is to **check command name resolution**, **confirm the path**, and then **query the running program itself**.

### 2.1. Five labels to distinguish

| Concept | Question | Example |
|---|---|---|
| **Command name** | What word did the user type? | `python`. |
| **Resolution result** | What does the shell interpret that name as? | Alias, function, script, executable. |
| **Selected path** | If using the filesystem, which file does the shell point to? | `/usr/local/bin/python3`. |
| **Final execution target** | Does it forward through a symlink, shim, or launcher? | Wrapper selecting a virtualenv's Python. |
| **Version and runtime environment** | Which program actually runs and which libraries does it load? | Python 3.x in the project environment. |

Software can be installed completely properly yet **not be the version selected**. Therefore, “installation finished” is not proof that the project environment uses the intended build.

## 3. What does PATH decide, and what does it not decide?

`PATH` is an environment variable holding a list of directories used to locate **programs by name**. On Unix/POSIX systems, elements are typically separated by `:`; on Windows, typically by `;`. Directory order affects which path gets selected when multiple executables share the same name.

Illustrative example on Unix:

~~~text
PATH=/opt/team/bin:/usr/local/bin:/usr/bin
~~~

If `/opt/team/bin/tool` and `/usr/bin/tool` both exist, are executable, and no alias/function/builtin overrides them, the shell typically finds the copy **earlier** in PATH.

~~~text
PATH:
  1. /opt/team/bin     --> tool (selected)
  2. /usr/local/bin    --> no tool
  3. /usr/bin          --> tool (also installed, not selected)
~~~

### 3.1. PATH order is not the only rule

Several shell constructs can take precedence over executables in PATH:

- An **alias** can substitute the command word per shell rules.
- A **function** can share the name of an external program.
- A **builtin** or **cmdlet** can be matched first or via its own rules.
- The shell may maintain a **hash table / command cache**; a version manager may use a **shim**.
- When you invoke by **explicit path**, name lookup through PATH may be bypassed.

Example:

~~~sh
./tool --version
/usr/local/bin/tool --version
~~~

In these commands, `tool` is part of a path containing `/`; Bash/POSIX shells do not need to search `PATH` directories for `tool` as they would when typing just `tool`.

### 3.2. Changing current directory does not mean changing PATH

If PATH does not contain CWD, `cd`ing into a directory holding an executable does not ensure typing just the tool name will run it. On Unix, you normally write `./tool` to specify the file in the current directory.

**Never prepend `.` to PATH as a default fix.** Doing so can cause a same-named executable in an untrusted directory to run in place of a system tool.

### 3.3. PATH is a launch-time snapshot

Terminal A, terminal B, an IDE, a task scheduler, a CI job, and a service can start with different environments. Changing `PATH` inside the current shell session typically affects only that session and child processes created afterward. It does not auto-sync to already-running terminals or jobs.

## 4. Bash and POSIX shell: checking which command the shell picks

### 4.1. Start with `command -v` and `command -V`

~~~sh
command -v python3
command -V python3
~~~

`command -v` and `command -V` are POSIX-specified forms, useful for writing portable scripts:

| Command | What does it provide? |
|---|---|
| `command -v NAME` | Brief description of how the shell resolves NAME. |
| `command -V NAME` | More verbose description of how the shell interprets NAME. |

Output is **not always an executable path**. If NAME is a function, alias, or builtin, the output can be its name, description, or definition. Never take `command -v` output and assume it is always the absolute path of a binary file.

Example checking an optional tool without aborting the script:

~~~sh
if command -v python3 >/dev/null 2>&1; then
    printf '%s\n' 'python3 command is available'
else
    printf '%s\n' 'python3 command is not available in this environment'
fi
~~~

This checks only whether **the command can be resolved**, not whether the version fits or the executable is the intended build. To check the real version, invoke it using the tool's supported version syntax.

### 4.2. Bash: `type -a` to see multiple resolutions

In Bash:

~~~bash
type -a python3
type -a node
type -a git
~~~

`type -a` lists matches Bash knows by name: aliases, functions, builtins, and multiple executable paths found along PATH. If a name does not exist, the command reports an error.

Illustrative example (not a fixed output on real machines):

~~~text
python3 is /home/lan/.local/shims/python3
python3 is /usr/local/bin/python3
python3 is /usr/bin/python3
~~~

The leading `shims` entry may be only a wrapper. After seeing the list, inspect the selected entry and its behavior.

**Compatibility note:** `type -a` is a Bash feature; POSIX requires `command -v`/`command -V`, not the `-a` option of `type` across every `/bin/sh`.

### 4.3. Use `which` only as a secondary signal

You may encounter:

~~~bash
which python3
~~~

However, `which` is often an external program or utility whose behavior varies across systems. It may not know about aliases, functions, the hash table, or internal resolution rules of the active shell. Therefore:

**Prefer `type` / `command` to see how the shell interprets a command name; use `which` only when you understand the limitations of the installed `which` implementation.**

### 4.4. The shell remembers paths in a hash table

Bash can remember previously located program paths to speed up subsequent calls.

~~~bash
hash
hash -t python3
hash -r
~~~

| Bash command | Meaning |
|---|---|
| `hash` | View commands currently remembered in the shell's hash table. |
| `hash -t NAME` | Display the remembered path for NAME, if present. |
| `hash -r` | Clear remembered locations so the shell searches again. |

If PATH, a symlink, or an executable just changed and results appear mismatched, inspect the hash table and retry lookup. **Do not assume caching causes every bug:** Bash normally clears hashed entries when PATH is reassigned; exact rules depend on the shell and operation performed.

In portable POSIX scripts, `hash -r` is a standard way to refresh remembered command locations where supported, though it cannot resolve aliases, functions, wrappers, or an IDE running in a separate process.

### 4.5. Checking the version after knowing which name is selected

~~~sh
python3 --version
git --version
node --version
java -version
~~~

Not every tool accepts `--version`. For instance, Java typically uses `-version` and may print to stderr; do not conclude “tool missing” merely because a particular version flag is unsupported.

A sensible workflow:

~~~bash
type -a git
git --version
~~~

If you have a specific executable path, invoke it directly to verify it individually:

~~~bash
/usr/bin/git --version
~~~

The `/usr/bin/git` example is valid only if the file actually exists there. Never assume every OS stores tools in the same directory.

## 5. PowerShell: from command name to executable

### 5.1. `Get-Command` reveals command type

In PowerShell:

~~~powershell
Get-Command python -ErrorAction SilentlyContinue
Get-Command git -ErrorAction SilentlyContinue
Get-Command node -ErrorAction SilentlyContinue
~~~

`Get-Command` results can have types such as `Alias`, `Function`, `Cmdlet`, `ExternalScript`, or `Application`. Command resolution is not just finding files in PATH.

When multiple commands share a name, use:

~~~powershell
Get-Command -Name python -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source, Path
~~~

`-All` displays all candidates PowerShell recognizes instead of only the first match. Some properties, especially `Path`, may be empty or not apply to aliases, functions, and cmdlets; do not interpret blank cells as a missing executable.

### 5.2. `where.exe` is not PowerShell's `where`

On Windows, you can use the OS utility:

~~~powershell
where.exe python
where.exe git
~~~

`where.exe` typically lists files according to the Windows utility's search rules and does not reflect all PowerShell aliases/functions/cmdlets. Typing `where` **without `.exe`** in PowerShell is normally an alias for `Where-Object`, which serves a completely different purpose.

Therefore, when you need to know **what PowerShell will run**, ask `Get-Command` first. When you want to check which executables Windows can locate, `where.exe` is a helpful additional signal.

On PowerShell running on Linux/macOS, `where.exe` normally does not exist; use `Get-Command -All` and appropriate OS tools.

### 5.3. Checking PATH in PowerShell

~~~powershell
$env:PATH

$env:PATH -split [regex]::Escape(
    [string][IO.Path]::PathSeparator
)
~~~

`[IO.Path]::PathSeparator` gives the platform's path separator (`;` on Windows, `:` on Unix). Splitting PATH onto separate lines lets you observe which directories precede or follow others, though it **does not check whether executables exist** inside each directory.

### 5.4. Using the call operator with a specific path

PowerShell lets you run an executable by quoted path:

~~~powershell
& 'C:\Program Files\Example Tool\bin\tool.exe' --version
~~~

The path above is illustrative only; substitute a verified real executable. `&` is the **call operator**, required when the expression following it is a string/variable holding a command name or path.

~~~powershell
$toolPath = 'C:\Program Files\Example Tool\bin\tool.exe'
& $toolPath --version
~~~

Writing `$toolPath` alone returns the string value without executing it. Never use `Invoke-Expression` to turn a path/parameter string into PowerShell code when you can invoke it explicitly with `&`.

### 5.5. Verifying which PowerShell version is running

If PowerShell itself has multiple versions installed (Windows PowerShell 5.1 and PowerShell 7+), check:

~~~powershell
$PSVersionTable.PSVersion
$PSHOME
Get-Command pwsh, powershell -All -ErrorAction SilentlyContinue
~~~

`$PSVersionTable.PSVersion` is the PowerShell version of the **current process**, not all versions installed on the machine. `$PSHOME` shows the installation/runtime directory of this session. `pwsh` is typically PowerShell 7+, while `powershell.exe` on Windows is typically Windows PowerShell, though confirm strictly by inspecting the actual executable and runtime.

## 6. Windows, Unix, and additional resolution layers

### 6.1. Windows: names without extensions

On Windows, names like `python`, `python.exe`, `tool.cmd`, `tool.bat`, or `tool.ps1` can involve different command/extension lookup rules. `PATHEXT` and shell semantics can affect which file is considered runnable.

~~~powershell
$env:PATHEXT
Get-Command python -All -ErrorAction SilentlyContinue
~~~

Do not infer that `python` definitely runs `python.exe` in a fixed directory from the name alone. Check `CommandType`, `Path`, and actual execution behavior.

### 6.2. App execution aliases and launchers

On Windows, a name like `python.exe` can point to an **app execution alias** instead of a full Python installation, depending on OS settings. `where.exe python` or `Get-Command python` results should be paired with running the command to see what actually happens: does it print a version, open an installer, or report not installed?

When the Python Launcher for Windows is installed, the `py` utility can list registered interpreters:

~~~powershell
py -0p
~~~

**Note:** `py` and `-0p` exist only when the launcher supports them; not every machine has them. This is an additional source of info, not a replacement for testing the exact command used by your project/CI.

### 6.3. Unix: symbolic links and physical paths

An executable in PATH may be a symbolic link:

~~~text
/usr/local/bin/tool  -->  /opt/team/tool-2/bin/tool
~~~

In that case PATH picks `/usr/local/bin/tool`, while the physical executable sits at `/opt/team/tool-2/bin/tool`. To inspect links, use tools like `ls -l` or `readlink` depending on the platform:

~~~sh
ls -l /usr/local/bin/tool
~~~

Do not assume `readlink -f` exists on every Unix system: it is common in GNU/coreutils yet not portable POSIX across all systems. Finding the final symlink target also does not prove the program loads the libraries or version you expect.

### 6.4. Architecture and runtime environment also matter

On machines with multiple architectures, ARM/x86 runtimes, containers, or virtual environments, a path may point to an incompatible build. Two binaries can report the same version number yet belong to different architectures, library sets, or configurations.

When encountering “right version yet still fails to run”, also check **operating system, architecture, virtual environment, linked libraries, and where the project actually runs**. Those are separate dimensions from which executable PATH selects.

## 7. Shims, wrappers, and version managers

Version managers typically prepend a directory to PATH containing **shims** or **wrappers** instead of the final runtime binary.

~~~text
PATH:
  ~/.tool-manager/shims
  /usr/local/bin
  /usr/bin
        |
        v
Type: tool --version
        |
        v
Shim: ~/.tool-manager/shims/tool
        |
        +--> reads session/project configuration
        +--> picks tool 1.8 or tool 2.1
        |
        v
Final executable reports actual version
~~~

Examples of ecosystems with similar (though not identical) mechanisms: `pyenv`, `asdf`, `nvm`, certain Node/Python managers, `Corepack`, and virtual environments.

### 7.1. Why is a shim path not enough?

Suppose `type -a python` prints:

~~~text
python is /home/lan/.local/share/tool-manager/shims/python
python is /usr/bin/python
~~~

The leading command may pick Python based on project directory, config files, environment variables, or global manager config. Thus “I found this shim” **does not mean** “a single fixed Python version sits inside the shim”.

You also need to:

1. Identify which version manager owns the shim.
2. Check the version configuration active in the working directory, using commands provided by that manager.
3. Run the exact command in the exact CWD and environment, then query its version.
4. Inspect the actual underlying interpreter/executable directly if the manager provides a command to print its path.

Never manually edit or delete shims merely because output differs from expectations; doing so can break multiple projects' configurations.

### 7.2. Project-local overrides differ from global defaults

A project can declare its own version via config files such as `.python-version`, `.nvmrc`, or `.tool-versions` (tool-dependent). The version manager can select a runtime based on CWD.

Therefore:

~~~text
Terminal in project-A  --> tool 1.x
Terminal in project-B  --> tool 2.x
Terminal in home       --> default tool
~~~

If you check only in your home directory and conclude what the project version is, you can miss directory-based version selection rules. Before running builds or scripts, **enter the exact workspace**, inspect the resolved command, and record the version in the execution environment.

### 7.3. Python virtual environments

When activating a virtualenv, the activation script typically updates PATH so the virtual environment's `bin` (on Unix) or `Scripts` (on Windows) directory precedes other Python installations.

~~~bash
command -v python
python --version
python -m pip --version
~~~

After properly activating a virtual environment, these commands generally refer to that environment's interpreter and pip. Still verify, because aliases, functions, or wrappers can affect results.

### 7.4. Note that PATH is not the only place choosing tools

An IDE can configure a specific interpreter, a build tool can use an absolute path, Java can use `JAVA_HOME`, a project can configure a toolchain, and a launcher can pick its own runtime. Thus **fixing PATH** does not necessarily make an IDE or CI switch interpreters.

## 8. Checking whether related toolsets match

### 8.1. Python and pip: avoid installing libraries into the wrong interpreter

A common bug:

~~~text
python --version   --> Python A
pip --version      --> pip of Python B
~~~

Because `python` and `pip` are **two independently resolved command names**, they can live in two different directories.

In an environment with Python:

~~~sh
python --version
python -m pip --version
~~~

`python -m pip` asks the interpreter selected by `python` to run the `pip` module of that exact interpreter environment. This is usually a safer way to inspect and install packages for the right interpreter, for example:

~~~sh
python -m pip list
~~~

No need to run `pip install` just to verify versions: that step could alter the environment. If the project uses `python3`, consistently use `python3 -m pip`.

In PowerShell, the same principle applies:

~~~powershell
Get-Command python, pip -All -ErrorAction SilentlyContinue
python --version
python -m pip --version
~~~

Run the last two commands only when `python` is actually available and points to a valid interpreter; pay special attention to Windows app execution aliases.

### 8.2. Node.js and npm

~~~sh
node --version
npm --version
~~~

These are versions of **two separate programs**, not two ways of querying one version. `npm` can be managed or installed separately. When using `nvm` or other shims, confirm both `node` and `npm` resolve from the intended environment.

### 8.3. Java: runtime, compiler, and toolchain configuration

~~~sh
java -version
javac -version
~~~

`java` is the runtime launcher; `javac` is the compiler. Both commands can belong to different JDK installations if PATH is inconsistent. Also inspect `JAVA_HOME` and application/build toolchain configs if used by the project.

### 8.4. Git and tools without unified version flags

~~~sh
git --version
~~~

Git normally supports `--version`. Yet other programs use `-V`, `version`, `-version`, or subcommands like `tool version`. Consult the actual tool's help instead of assuming a single pattern.

## 9. Paths, aliases, and explicit executables in scripts

### 9.1. Pick an explicit strategy

| Strategy | Example | Pros | Cons |
|---|---|---|---|
| **Rely on PATH** | `python3 script.py` | Flexible across environments/projects. | Can pick wrong version if PATH differs from expectations. |
| **Absolute path** | `/opt/app/bin/python3 script.py` | Selects one specific executable. | Less portable; path may change at deploy time. |
| **Version manager/toolchain** | Command run inside project with activated environment. | Easy per-project version pinning. | Depends on manager and shell initialization. |
| **Runner-provided environment** | CI/container holding only the right runtime. | More reproducible with strict image/runner config. | Requires managing image versions and job environment. |

Choose the strategy suited to your operational environment; the essential condition is **verification**, not merely “it worked on my machine”.

### 9.2. Shebangs and PATH

On Unix, the first line of a script may be:

~~~sh
#!/usr/bin/env python3
~~~

When the environment supports `/usr/bin/env` and is invoked properly, it looks up `python3` in the process's PATH. That keeps the interpreter flexible yet lets PATH affect which version runs.

Compare:

~~~sh
#!/usr/bin/python3
~~~

This form points to a specific path, if the file exists there. No single shebang recipe is portable across all machines; pick the interpreter based on project requirements and deployment target.

### 9.3. Scripts run from IDE/CI may use a different PATH

~~~text
Personal terminal      CI job
PATH=A:B:C             PATH=C:B
tool --> /A/tool       tool --> /C/tool
version=2.0            version=1.7
~~~

Each process has its own PATH and CWD. When the same command reports different versions, record inside the **exact failing environment**:

- Running shell/runtime name.
- CWD and PATH (only non-sensitive parts; avoid dumping the full environment).
- How the command resolves.
- Version reported by the selected program.
- Version/manager/toolchain required by the project.

## 10. Diagnosing when PATH looks right yet the version is still wrong

### 10.1. Alias or function shadowing external command

In Bash:

~~~bash
type -a python3
~~~

If you see `python3 is a function` or an alias, a processing layer sits ahead of the executable in PATH.

In PowerShell:

~~~powershell
Get-Command python -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Definition, Path
~~~

If `CommandType` is not `Application`, inspect the corresponding mechanism before concluding which path runs.

### 10.2. Symlink or launcher pointing to a different target

A wrapper path can run another program based on configuration. Inspect the symlink/wrapper target and contents (if safe and trusted), then query the version of the real executable. Never run scripts of unknown origin merely to check a version.

### 10.3. Reported version and installed packages differ

If the runtime reports the right version yet libraries are missing, packages may be installed in a different interpreter or virtual environment. For Python, prefer `python -m pip`; for Java/Node, inspect the toolchain/package manager and actual workspace.

### 10.4. New PATH has not taken effect in old processes

User- or OS-level PATH changes do not update the environment of an **already-running** terminal, IDE, or service. Spawn a new process or use the application's config-reload mechanism. Inside the same shell, inspect current PATH and refresh command caches where appropriate.

### 10.5. Missing execute permission, wrong architecture, or missing interpreter

An existing path does not guarantee the executable runs: on Unix the file may lack execute permission, belong to an incompatible architecture, lack the interpreter named in its shebang, or miss library dependencies. In that case, name lookup **succeeds** while launch **fails**. Distinguish lookup errors, permission errors, and runtime errors.

### 10.6. New version installed yet old version still wins

When software is installed into a directory **later** in PATH, the shell continues picking the older version in an earlier directory. Do not uninstall the old version or edit system PATH right away; list all candidates first and identify which projects need each version.

## 11. Ordered investigation checklist

| Step | Bash / POSIX shell | PowerShell |
|---|---|---|
| 1. Confirm session | `printf '%s\n' "$0"`; verify actual shell in context if needed. | `$PSVersionTable.PSVersion`, `$PSHOME`. |
| 2. CWD | `pwd`. | `Get-Location`. |
| 3. PATH | `printf '%s\n' "$PATH"` (be cautious if logs expose internal paths). | `$env:PATH` (also assess sensitivity). |
| 4. First selected command | `command -v NAME`; `command -V NAME`. | `Get-Command NAME`. |
| 5. Same-named candidates | Bash: `type -a NAME`. | `Get-Command NAME -All`; Windows also `where.exe NAME`. |
| 6. Cache / wrapper | Bash: `hash`, `hash -r` when needed; check shim/symlink. | Inspect `CommandType`, `Path`, launcher, and version manager. |
| 7. Program version | Use tool's supported flag, e.g., `tool --version`. | Use supported flag; can run `& 'C:\path\tool.exe' --version`. |
| 8. Project-required version | Compare with selected project docs/toolchain/config. | Same; watch runtimes configured separately by IDE/CI. |
| 9. Reproduce in job | Run checks **directly inside the failing process/runner**. | Same; do not infer CI env from a desktop session. |

**Template for a brief diagnostic note:** “In shell X, CWD Y, name `tool` resolves to Z (command type T). Invoking Z directly reports version V. Project requires R. The mismatch stems from PATH/shim/toolchain ...”. No need to dump the entire environment, which may contain secrets.

## 12. Bash lab: creating two same-named versions and observing PATH

**Goal:** understand PATH ordering without installing real software. **Prerequisites:** Bash with `sh` and `chmod` in a suitable Unix/Git Bash environment. Pick a writable directory and confirm `version-lookup-lab` does not already exist. The lab block uses an **outer subshell** so it does not modify the calling terminal's PATH/CWD; do not auto-delete lab files.

~~~bash
(
    if [ -e './version-lookup-lab' ]; then
        printf '%s\n' 'Lab directory already exists; choose another workspace' >&2
        exit 1
    fi

    mkdir -p './version-lookup-lab/v1/bin' './version-lookup-lab/v2/bin' || exit 1
    cd './version-lookup-lab' || exit 1

    cat > './v1/bin/version-demo' <<'SH'
#!/bin/sh
printf '%s\n' 'version-demo 1.0 (training)'
SH

    cat > './v2/bin/version-demo' <<'SH'
#!/bin/sh
printf '%s\n' 'version-demo 2.0 (training)'
SH

    chmod +x './v1/bin/version-demo' './v2/bin/version-demo' || exit 1

    old_path=$PATH
    PATH="$PWD/v1/bin:$PWD/v2/bin:$old_path"
    export PATH

    printf '%s\n' '--- PATH with v1 first ---'
    type -a version-demo
    version-demo

    PATH="$PWD/v2/bin:$PWD/v1/bin:$old_path"
    export PATH
    hash -r

    printf '%s\n' '--- PATH with v2 first ---'
    type -a version-demo
    version-demo

    printf '%s\n' '--- Explicit path ignores PATH preference ---'
    './v1/bin/version-demo'
    './v2/bin/version-demo'
)
~~~

### 12.1. Expected results

Depending on your system, `type -a` prints different full paths based on where the lab directory was created. The core output:

~~~text
--- PATH with v1 first ---
.../v1/bin/version-demo
.../v2/bin/version-demo
version-demo 1.0 (training)
--- PATH with v2 first ---
.../v2/bin/version-demo
.../v1/bin/version-demo
version-demo 2.0 (training)
--- Explicit path ignores PATH preference ---
version-demo 1.0 (training)
version-demo 2.0 (training)
~~~

`type -a` may also print `version-demo is` and other paths if the environment already has a same-named executable. What to observe is the order of the two lab directories and the two version lines.

**Explanation:** when `v1/bin` comes first, `version-demo` selects 1.0. When reversed, the same name selects 2.0. Invoking `./v1/bin/version-demo` and `./v2/bin/version-demo` by explicit path does not depend on which directory comes first in PATH. The outer subshell leaves the interactive shell's PATH untouched.

### 12.2. Follow-up questions

1. If you define a Bash function named `version-demo` in the subshell before running, will `type -a` and `version-demo` still choose the first executable from PATH?
2. If `v1/bin/version-demo` is a symbolic link to version 2.0, will the check output reflect the `v1` number in the directory name?
3. If the IDE environment has PATH with `v2/bin` first while the terminal has `v1/bin` first, will both environments report the same version?

Answers: (1) the function can shadow the same-named executable; verify with `type`; (2) not necessarily, because directory names do not determine the actual executable's version; (3) not necessarily, because each process resolves PATH differently.

## 13. PowerShell lab: simulating two versions without installing tools

**Goal:** use `Get-Command -All` and PATH to locate two same-named sample scripts. **Prerequisites:** open PowerShell in a writable directory without an existing `version-lookup-lab`. The scripts produce mock output and touch no other part of the system. **Do not alter execution policy** just to run this lab; if policy blocks running `.ps1` files, you can still inspect the contents and analyze lookup output.

~~~powershell
& {
    if (Test-Path -LiteralPath './version-lookup-lab') {
        throw 'Lab directory already exists; choose another workspace'
    }

    $oldPath = $env:PATH
    $locationBefore = Get-Location
    $pushed = $false

    try {
        New-Item -ItemType Directory -Path './version-lookup-lab' -ErrorAction Stop | Out-Null
        Push-Location -LiteralPath './version-lookup-lab' -ErrorAction Stop
        $pushed = $true

        New-Item -ItemType Directory -Path './v1' -ErrorAction Stop | Out-Null
        New-Item -ItemType Directory -Path './v2' -ErrorAction Stop | Out-Null
        New-Item -ItemType Directory -Path './v1/bin' -ErrorAction Stop | Out-Null
        New-Item -ItemType Directory -Path './v2/bin' -ErrorAction Stop | Out-Null

        Set-Content -LiteralPath './v1/bin/Version-Demo.ps1' -Value "Write-Output 'version-demo 1.0 (training)'"
        Set-Content -LiteralPath './v2/bin/Version-Demo.ps1' -Value "Write-Output 'version-demo 2.0 (training)'"

        $v1 = (Resolve-Path -LiteralPath './v1/bin').Path
        $v2 = (Resolve-Path -LiteralPath './v2/bin').Path
        $sep = [IO.Path]::PathSeparator

        $env:PATH = "$v1$sep$v2$sep$oldPath"
        Write-Output '--- PATH with v1 first ---'
        Get-Command -Name 'Version-Demo.ps1' -All -ErrorAction Stop |
            Select-Object Name, CommandType, Path

        $selected = Get-Command -Name 'Version-Demo.ps1' -ErrorAction Stop
        & $selected.Path

        $env:PATH = "$v2$sep$v1$sep$oldPath"
        Write-Output '--- PATH with v2 first ---'
        Get-Command -Name 'Version-Demo.ps1' -All -ErrorAction Stop |
            Select-Object Name, CommandType, Path

        $selected = Get-Command -Name 'Version-Demo.ps1' -ErrorAction Stop
        & $selected.Path
    }
    finally {
        $env:PATH = $oldPath
        if ($pushed) {
            Pop-Location
        }
    }
}
~~~

### 13.1. How to read the results

When PowerShell sees both scripts in PATH, `Get-Command -All` displays two `Version-Demo.ps1` paths. When `v1/bin` takes precedence, `$selected.Path` points to the 1.0 file; when `v2/bin` takes precedence, it points to the 2.0 file. Calling `& $selected.Path` runs **the exact selected script**.

In environments allowing script execution, the two runs print:

~~~text
version-demo 1.0 (training)
version-demo 2.0 (training)
~~~

If PowerShell cannot locate the scripts via PATH or execution policy blocks execution, record the **actual error** and inspect OS, PowerShell version, PATH, and active policy; never disable security controls to force an outcome. Sample files can still be inspected by explicit path without altering PATH. The `finally` block restores process PATH and PowerShell location even on error. The lab directory remains for review; delete it only after confirming the target explicitly.

## 14. Building version checks into scripts or build pipelines

A tool-dependent script should **verify prerequisites before performing impactful actions** such as installing packages, writing artifacts, or running migrations. There are two levels:

1. **Presence check:** can the tool be resolved?
2. **Version/capability check:** does the selected tool satisfy project requirements?

### 14.1. Safe POSIX sh template to report a tool

~~~sh
#!/bin/sh
# check-tool.sh: verification example; does not install or update software.

if ! command -v git >/dev/null 2>&1; then
    printf '%s\n' 'ERROR: git is not available' >&2
    exit 2
fi

printf '%s\n' 'git command found'

if ! git --version; then
    printf '%s\n' 'ERROR: git could not report its version' >&2
    exit 2
fi

exit 0
~~~

This template checks only **invocability** and **reading the version**; it does not enforce a specific project's version constraint. When a project requires a specific version, compare against an authoritative requirement and handle version formats properly rather than carelessly grepping a single digit.

### 14.2. PowerShell template verifying path and version info

~~~powershell
# Check-Git.ps1: does not install, remove, or modify PATH.
$git = Get-Command -Name 'git' -ErrorAction SilentlyContinue

if (-not $git) {
    [Console]::Error.WriteLine('ERROR: git is not available')
    exit 2
}

Write-Output "Command type: $($git.CommandType)"

if ($git.CommandType -ne 'Application') {
    [Console]::Error.WriteLine('NOTICE: git resolves to a non-application command')
    exit 2
}

Write-Output "Selected path: $($git.Path)"
& $git.Path --version
exit $LASTEXITCODE
~~~

This example intentionally accepts only `Application` to illustrate verifying an external executable; in real environments where `git` is a trusted wrapper script, you may need to validate the wrapper through an approved workflow instead of automatically rejecting it. The exit code of a native command is read via `$LASTEXITCODE`, not from `Get-Command`'s return value.

### 14.3. Version requirements must be explicit

A good requirement specifies:

- Which tool: `Python`, `Node.js`, `JDK`...
- Supported version range (e.g., minimum, major/minor branch, or exact pinned release).
- Environment source: container image, toolchain, version manager, virtualenv, runner.
- How to check the selected executable and version query command.
- Behavior on mismatch: fail early with remediation guidance; **never auto-upgrade** on a user's machine.

For reproducible automation, pinning the environment at project/runner level is usually more effective than ad-hoc PATH edits in interactive terminals.

## 15. Common mistakes and fixes

### 15.1. “I installed a new version yet `tool --version` still reports the old one”

List same-named candidates, inspect PATH order, command type, wrappers/shims, and the hash table. The new version may sit behind the old one in PATH, or an already-open shell/IDE session has not picked up the new configuration.

### 15.2. “`where.exe` outputs one file yet PowerShell runs another command”

`where.exe` does not show PowerShell aliases/functions/cmdlets. Use `Get-Command NAME -All` to see how **PowerShell** resolves the name, then inspect the first entry and remaining candidates.

### 15.3. “`which` reports the right path yet running it behaves wrongly”

`which` can miss aliases/functions/hash entries or forwarding shims. Use `type -a` and `command -V` in Bash; inspect wrappers/symlinks and check version using the selected command itself.

### 15.4. “Python is right yet pip installs elsewhere”

`python` and `pip` can come from two different environments. Run `python -m pip --version`, and when working with packages, continue using `python -m pip` to bind actions to the selected interpreter.

### 15.5. “Right version in terminal yet CI fails”

Terminal and CI have different PATH/CWD/toolchains. Run checks at the start of the **exact CI job** and inspect the selected runtime. Never use personal terminal output as evidence for a job's environment.

### 15.6. “Seeing the new version's path is enough”

The path could be a symlink, shim, wrapper, or wrong-architecture binary; the actual binary must be queried for its version. Verify **both lookup and execution**.

### 15.7. “Changing PATH did not take effect in an open IDE”

Environments are typically inherited at process creation. An already-running IDE may continue using the old PATH or a directly configured interpreter. Check IDE settings, integrated terminal environment, and how new processes are launched.

### 15.8. “Just put the current directory at the front of PATH to solve everything”

No. This increases the risk of running the wrong executable in CWD and makes other projects unstable. Prefer explicit paths, virtual environments, toolchain configs, or version managers.

### 15.9. “Every program supports `--version`”

No. Pick version syntax per tool. If `tool --version` errors, do not immediately assume the tool is missing; check that specific program's documentation/help.

### 15.10. “Edit PATH or uninstall the old version first, then investigate”

That can break other projects' environments. Start with read-only diagnostics: shell, PATH, candidates, version, version manager. Only after finding the cause should you apply a minimal, reversible change.

## 16. Self-check questions

1. Why does having Python 3.12 installed not guarantee `python3` always runs Python 3.12?
2. Does `command -v` always return an absolute file path?
3. In Bash, which command lists multiple same-named candidates and reveals aliases/functions?
4. When is `hash -r` useful, and why can it not fix every version-selection problem?
5. How does PowerShell's `Get-Command -All` differ from `where.exe` on Windows?
6. Why must you write `where.exe` instead of `where` when calling the Windows utility from PowerShell?
7. In PowerShell, what is `& $path` used for?
8. Does a shim at the front of PATH prove which final runtime version runs?
9. Can changing project directories change the version selected by a version manager? Why?
10. Why is `python -m pip` usually more reliable than bare `pip` when multiple Pythons exist?
11. What factors does the shebang `#!/usr/bin/env python3` depend on?
12. Why can two jobs calling `node --version` report different versions even on the same machine?
13. If an executable is in PATH yet still fails to run, what else must be checked beyond name lookup?
14. Why should incident reports record both the **selected path** and the **reported version**?
15. When changing a tool for one project, why prefer reproducible environments over system-wide PATH edits?

### 16.1. Suggested answers

1. Because the shell selects a command via lookup/alias/function/PATH rules, not from a list of all installed versions.
2. No; output can represent an alias, function, or builtin.
3. `type -a NAME` in Bash.
4. When suspecting the hash table holds a stale path; it does not alter aliases/functions, shims, or other processes' PATHs.
5. `Get-Command -All` reflects how PowerShell recognizes commands; `where.exe` searches files using the Windows utility's mechanism.
6. `where` in PowerShell is usually an alias for `Where-Object`.
7. Invoking a program/script from a path or expression stored in a variable.
8. No; a shim can choose a runtime version based on CWD and configuration.
9. Yes; some version managers apply configuration per project directory.
10. It runs the pip module bound to the interpreter selected by the `python` command.
11. Process PATH and the existence/behavior of `/usr/bin/env`.
12. Each job's environment, PATH, or runtime/runner configuration can differ.
13. Execute permissions, architecture, interpreter/shebang, runtime, and library dependencies.
14. Path shows **which target was picked**; version shows **which build actually ran**. Either piece alone can mislead.
15. To avoid breaking other projects' environments and ensure predictable build/script outcomes.

## 17. One-page cheat sheet

| Goal | Bash/POSIX | PowerShell |
|---|---|---|
| Check whether command exists | `command -v tool`. | `Get-Command tool`. |
| Check how command resolves | `command -V tool`. | `Get-Command tool | Select-Object CommandType, Source, Path`. |
| View multiple candidates | Bash: `type -a tool`. | `Get-Command tool -All`. |
| Inspect PATH order | `printf '%s\n' "$PATH"`, split on `:` if needed. | `$env:PATH`, split on `[IO.Path]::PathSeparator`. |
| Refresh lookup cache | Bash: `hash -r` if applicable. | Re-check process PATH, aliases, and launchers; do not assume Bash hashing. |
| Query version | `tool --version` or tool-supported syntax. | Same; can use `& $toolPath --version`. |
| Check executable by specific path | `/path/to/tool --version`. | `& 'C:\path\tool.exe' --version`. |
| Check interpreter's pip | `python -m pip --version`. | `python -m pip --version`. |
| Multiple versions via version manager | Check shim, project CWD, manager config, and actual running version. | Same, plus `Get-Command -All` and PowerShell scope. |
| Ensure right CI environment | Verify inside the job before build/install steps. | Same; do not infer from desktop terminal. |

**Final takeaway:** One machine can hold many versions of the same tool, yet **each command invocation executes strictly according to the resolution of the active environment**. Follow the sequence: identify shell/process → inspect PATH, aliases/functions, and candidates → identify chosen wrapper/shim/path → query version from that exact program → compare against project requirements. This keeps automation safe, reproducible, and free of guesswork-driven PATH edits or software removals.
