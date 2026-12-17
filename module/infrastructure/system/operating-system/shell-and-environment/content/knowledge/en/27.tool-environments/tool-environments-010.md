# Project Environments, Virtual Environments, and Activation

A Python project runs fine on a personal laptop yet reports missing libraries in CI; opening a fresh terminal points `python` to a different version; activating a virtual environment in Bash and then switching to PowerShell causes `pip` to install packages into an unintended location. A Node project requires a different Node version from the project next door, while a Java application needs its own `JAVA_HOME` and `PATH`. These are not merely "package installation bugs": they are problems of **selecting the right tool, process environment, dependency set, and activation mechanism**.

This lesson belongs to the **Tool Environments** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module's goal is mastering shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, and safe automation across Bash and PowerShell. In this lesson, we build a clear model for **project environments**, **virtual environments**, and **activation**, then apply it to Python, Node.js, version managers, CI, and containers without confusing which layer is actually active.

> **Core point:** "Activation" usually means **modifying the current shell's state**—primarily `PATH`, the prompt, and a few variables. It **does not move the whole OS into a new environment**, does not install dependencies, does not update other open shells, and does not replace version pinning or verifying the real executable.

## 1. A Project Environment Is Not a Single Concept

A project can depend on multiple layers:

| Layer | Question to answer | Example |
| --- | --- | --- |
| OS and architecture | Which platform does the binary run on? | Linux x86-64, Windows ARM64 |
| Shell / terminal | Which parser reads the command string? | Bash, POSIX `sh`, PowerShell, CMD |
| Interpreter / runtime | Which version of the execution engine? | Python 3.x, Node.js, Java JDK |
| Tools on `PATH` | Which executable does typing `python`/`node` pick? | `.venv/bin/python`, `node.exe` |
| Dependency environment | Which packages are available to that runtime? | Python `site-packages`, `node_modules` |
| Environment variables | How is runtime config passed? | `APP_ENV`, `JAVA_HOME`, `VIRTUAL_ENV` |
| Working directory | Where do relative paths resolve? | Repository root or test directory |
| Lockfiles / build metadata | How are identical dependencies reproduced? | `requirements.txt`, `package-lock.json` |
| Credentials / secrets | Where is sensitive data supplied? | Secret manager / CI secrets |
| Container / runner | Under which identity and filesystem does the real process run? | Container image, CI worker |

A **project environment** is the intentional composition of all layers required by a project—not simply a `.venv` folder or a colored terminal prompt.

### 1.1. Purpose of Isolating Environments per Project

Suppose Project A requires library v1 while Project B requires v2. Installing everything globally means installing for B can break A. Isolated environments help:

- Reduce conflicts across dependency sets.
- Make each project's interpreter and tools explicit.
- Avoid polluting system Python or global toolchains.
- Reproduce environments in CI and on teammates' machines.
- Wipe and rebuild an environment cleanly from declarations when corrupted.
- Reduce reliance on personal profiles and user `PATH`.

**Limitation:** An isolated environment does not automatically protect against malicious packages, dependency vulnerabilities, filesystem permissions, or network access.

## 2. Comparing Project Environments, Virtual Environments, and Containers

| Concept | Primary boundary | What is normally isolated? | What is not automatically isolated |
| --- | --- | --- | --- |
| Python `venv` | Interpreter + Python package install location | `python`/`pip` inside venv, `site-packages` | Operating system, network, user privileges |
| Conda environment | Packages/runtimes managed by Conda | Python and native libraries/dependencies | Host kernel, OS permissions |
| Node project-local install | Project package tree | `node_modules`, executables under `node_modules/.bin` | Node runtime itself, unless a manager picks versions |
| Runtime version manager | Selected executable version | Python/Node/Java per project or shell | Application dependencies unless paired with a package manager |
| Container | Filesystem/process/network namespaces per runtime config | Image, binaries, libraries, process view | Host kernel; not automatically an absolute security sandbox |
| Shell activation | Variables/state in the open shell | Typically `PATH` and prompt | Packages, OS, running processes, other shells |

### 2.1. A Virtual Environment Is Not a Virtual Machine

A Python `venv` does not boot a separate kernel or use a hypervisor. Python processes inside a venv still run with **the invoking user/service process's OS privileges**, able to access the filesystem and network per normal permissions.

### 2.2. Containers Do Not Replace Version Pinning Either

A container image provides a more deterministic base runtime, yet if a Dockerfile installs packages with `latest` tags or unlocked version ranges, a later rebuild can produce different artifacts. **Isolation** and **reproducibility** are related yet distinct goals.

### 2.3. Activation Differs from Package Installation

`source .venv/bin/activate` downloads no libraries. `python -m pip install ...` is the operation that modifies dependencies (given the right environment, network/cache, and permissions). Never call activation "installing the environment" when it only adjusts shell state.

## 3. Shells, Processes, and Scope of Environment Changes

Each process receives an **environment block** at creation time. A shell can modify its own environment and pass a copy to child processes spawned **afterward**. A child modifying its own environment never updates the parent or sibling shells already running.

```text
Terminal / IDE launcher
          |
          +-- Shell A  [PATH=system]
          |       |
          |       +-- activate  -> Shell A [PATH=project-first]
          |       |
          |       +-- python    -> child inherits PATH from A
          |
          +-- Shell B  [PATH=system] (does not inherit edits in A)
```

Therefore, activating a venv in Tab A normally **does not** activate Tab B, task runners, services, or an already-open IDE integrated terminal.

### 3.1. Local Shell Variables vs. Exported Environment in Bash

```bash
PROJECT_MODE=dev

# Child programs receive the variable only if exported,
# unless already exported earlier or prefixed directly before the command.
export PROJECT_MODE

bash -c 'printf "child PROJECT_MODE=%s\n" "$PROJECT_MODE"'
```

In Bash, `source file` (or `. file`) executes contents **inside the current shell**; running `bash file` spawns a **child shell/process**, whose assignments never propagate back to the parent shell.

### 3.2. PowerShell Uses Different Environment Syntax

```powershell
$env:PROJECT_MODE = 'dev'
$env:PROJECT_MODE
```

PowerShell uses the `Env:` provider / `$env:NAME`, not Bash's `export PROJECT_MODE=dev`. In CMD:

```bat
set "PROJECT_MODE=dev"
echo PROJECT_MODE=%PROJECT_MODE%
```

Never copy one shell's activation syntax to another shell; script paths and execution policies also differ.

## 4. `PATH` Is the Main Mechanism, Yet Not the Whole Story

Many activation scripts prepend the project environment's binary directory to `PATH`. When typing a bare command name, the shell/OS finds the binary in the project directory before system directories.

```text
Before:
  /usr/local/bin : /usr/bin : /bin

After activating a Python venv (illustration):
  /work/app/.venv/bin : /usr/local/bin : /usr/bin : /bin
```

On Windows, `PATH` entries are separated by `;` instead of `:`, and Python venvs typically contain `Scripts\python.exe`.

### 4.1. Why Does `PATH` Order Matter?

A project needs `python` from `.venv`. If `/usr/bin` precedes it in `PATH`, bare `python` picks system Python, while `python -m pip install` installs packages somewhere unexpected.

Conversely, if a directory writable by an untrusted user sits at the front of `PATH`, someone can place a matching executable there to **hijack command lookup**. Activation has security implications; use only environments and scripts from trusted projects.

### 4.2. Shell Command Lookup Has Multiple Layers

Bash checks aliases, functions, builtins, and its hash table; PowerShell checks aliases, functions, cmdlets, and applications; CMD checks builtins, current directory, and `PATHEXT`. Thus, **identical `PATH` values do not guarantee the same command name resolves to the same executable**.

### 4.3. Inspecting `PATH` Without Modifying It

In Bash:

```bash
printf '%s\n' "$PATH"
type -a python
command -v python
```

In PowerShell:

```powershell
$env:PATH
Get-Command python -All -ErrorAction SilentlyContinue
```

In CMD:

```bat
echo %PATH%
where.exe python
```

These inspect a snapshot of the **current process/shell**. `where.exe` does not list PowerShell aliases/functions; `command -v` in Bash can match shell commands rather than files on `PATH`. Inspect the resolution kind relevant to what you need to verify.

## 5. Python `venv`: Layout and Operating Principles

With a Python interpreter providing the `venv` module, create an isolated environment at a project path:

```bash
# Example: run inside a test project where creating directories is permitted.
python3 -m venv .venv
```

In Windows PowerShell, when the `py` launcher is installed and configured:

```powershell
py -m venv .venv
```

This command **creates real files and directories**. It is not read-only. Some Linux distros require installing a separate system package for `venv`; on Windows, `py` is not guaranteed to be installed.

### 5.1. Illustrative Structure

```text
project/
├── app/
├── tests/
├── pyproject.toml
└── .venv/
    ├── pyvenv.cfg
    ├── bin/              # POSIX: python, pip, activate
    └── ...               # packages and metadata
```

On Windows, the executables/scripts folder is typically `.venv\Scripts` instead of `.venv/bin`. Do not assume identical layouts across all Python versions and OSes.

### 5.2. Is `.venv` Source Code or an Artifact?

The `.venv` directory is typically a **regenerable artifact**, not primary source code. Usually `.venv` is excluded from Git because it holds OS-specific binaries, paths, and installed dependencies. However, dependency declarations, lockfiles, and setup docs **should be tracked** so fresh environments can be rebuilt.

### 5.3. Using a `venv` Without Activation

A Python interpreter inside a `venv` can be invoked directly:

```bash
.venv/bin/python -V
.venv/bin/python -m pip --version
```

In Windows PowerShell:

```powershell
& '.\.venv\Scripts\python.exe' -V
& '.\.venv\Scripts\python.exe' -m pip --version
```

This is often cleaner in automation: you pick the **exact executable by path**, independent of whether the shell ran an activation script beforehand.

## 6. Activating a Python `venv` in Bash and POSIX Shells

In Bash, the familiar command is:

```bash
# Run when the project has a trusted .venv and you are at the project root:
source .venv/bin/activate
```

In POSIX shells supporting dot syntax:

```sh
. .venv/bin/activate
```

`activate` runs **inside the current shell**, typically adjusting `PATH`, setting `VIRTUAL_ENV`, saving state for restoration, and modifying the prompt. Running:

```bash
bash .venv/bin/activate
```

spawns a **child shell** that immediately exits: environment changes in the child never flow back to the parent shell, failing to activate your current prompt.

### 6.1. What to Check Before and After Activation

In Bash:

```bash
printf 'VIRTUAL_ENV=%s\n'  "${VIRTUAL_ENV-<unset>}"
command -v python
python -V
```

After successful activation, `command -v python` typically points to the executable inside `.venv/bin`. Still, if the shell defines a `python` function or alias, run `type -a python` and test the absolute interpreter path to be certain.

### 6.2. Why `(.venv)` in the Prompt Is Insufficient Proof

Prompts are controlled by scripts and themes. Someone can customize a prompt to show `(.venv)` without activating anything, or activation can be configured **not to change the prompt**—for instance via `VIRTUAL_ENV_DISABLE_PROMPT` where supported.

Therefore, `(.venv)` is only a visual hint, **not a substitute** for checking the resolved executable path and `sys.prefix`.

### 6.3. Returning the Shell to Pre-Activation State

```bash
deactivate
```

When an activation script defines a `deactivate` helper, it normally restores `PATH`, unsets `VIRTUAL_ENV`, and resets the prompt from saved state. However, it **does not undo** packages installed into the venv, files written to disk, or background child processes launched while active.

To leave a demo environment cleanly, you can start a **separate child shell**, activate there, and `exit` when done—keeping your main terminal pristine.

### 6.4. Activation Does Not Change the Working Directory

```bash
pwd
source .venv/bin/activate
pwd
```

Activation does not `cd` to the project root by default. Any command using a relative path like `./config.toml` still resolves against your actual current working directory, not the venv's name. IDEs, CI, and launchers can pick different working directories.

## 7. Activating a Python `venv` in PowerShell and CMD on Windows

A single Python venv on Windows provides distinct activation scripts for each shell inside `Scripts`.

| Shell | Common activation call | How to inspect executable |
| --- | --- | --- |
| Bash/`sh` on POSIX | `. .venv/bin/activate` | `command -v python` |
| PowerShell on Windows | `.\.venv\Scripts\Activate.ps1` | `Get-Command python -All` |
| CMD on Windows | `.venv\Scripts\activate.bat` | `where.exe python` |
| PowerShell direct call | `& '.\.venv\Scripts\python.exe'` | No activation needed |
| CMD direct call | `".venv\Scripts\python.exe"` | No activation needed |

### 7.1. PowerShell

```powershell
# Run from project root when PowerShell policy permits:
.\.venv\Scripts\Activate.ps1

$env:VIRTUAL_ENV
Get-Command python -All -ErrorAction SilentlyContinue
```

PowerShell runs `Activate.ps1` under its script rules. Process environment edits persist after the script finishes, and the activation script typically defines a deactivation helper.

**Note:** PowerShell enforces **Execution Policy** on Windows. Failure to run `Activate.ps1` may reflect script execution policy rather than a broken Python venv. Never disable Machine-level policy or override organizational policies just to run a venv. Calling `.\.venv\Scripts\python.exe` directly avoids running activation scripts altogether.

### 7.2. CMD

```bat
rem Run in CMD from project root:
.venv\Scripts\activate.bat

echo VIRTUAL_ENV=%VIRTUAL_ENV%
where.exe python
```

`%VIRTUAL_ENV%` syntax is CMD-specific. If your CMD batch script invokes an activation batch file **from inside another batch file** and expects execution to return to the next line, `CALL` is required under CMD semantics:

```bat
@echo off
call ".venv\Scripts\activate.bat"
python -V
```

Typing `activate.bat` interactively at a prompt does not need `call`: the difference is **calling one batch file from another**.

### 7.3. Do Not Use Windows Activation Inside WSL

Bash inside WSL runs a Linux environment. A Windows Python venv (`Scripts\python.exe`) is not interchangeable with a Linux Python venv (`bin/python`), even though both see the same mounted repository. Reliable practice is **creating separate environments per OS/runtime** rather than sharing binary venv directories across Windows, WSL, and containers.

### 7.4. Paths with Spaces Need Shell-Appropriate Quoting

In PowerShell:

```powershell
& 'C:\Work Projects\Demo\.venv\Scripts\python.exe' --version
```

In CMD:

```bat
"C:\Work Projects\Demo\.venv\Scripts\python.exe" --version
```

These paths are examples; the executable must actually exist. `&` in PowerShell is the **call operator** for a string/path with spaces—not CMD's `&` command-chaining operator.

## 8. Verifying Python Is Actually Using the `venv`

A stronger check than prompt text is asking the **running interpreter directly**:

```python
import sys

print("Executable:", sys.executable)
print("Prefix:", sys.prefix)
print("Base prefix:", sys.base_prefix)
print("Inside standard venv:", sys.prefix != sys.base_prefix)
```

Run via a `diagnose.py` script or `-c` with proper shell quoting. `sys.prefix != sys.base_prefix` is a reliable indicator of standard `venv` environments in CPython, though not an exhaustive detector for Conda or every custom Python distribution.

### 8.1. One-Liner in Bash

```bash
python -c 'import sys; print(sys.executable); print(sys.prefix); print(sys.base_prefix)'
```

### 8.2. One-Liner in PowerShell

```powershell
python -c 'import sys; print(sys.executable); print(sys.prefix); print(sys.base_prefix)'
```

Single quotes work similarly for this simple case in both Bash and PowerShell; **do not assume** commands with nested quotes are portable across both parsers.

### 8.3. Evidence Checklist to Cross-Check

1. Does `sys.executable` point to the intended interpreter?
2. Is `sys.prefix` inside the expected environment?
3. Does `python -m pip --version` report the matching pip and module path?
4. Does `python -c 'import package; ...'` import the required package?
5. Do actual runners (IDE task, CI, cron) use the **same interpreter path**?

`VIRTUAL_ENV` can be set manually and prompts can be customized; **the live interpreter and its import path** are the authoritative evidence.

## 9. `pip` Can Belong to a Different Python Than `python`

A classic mistake:

```bash
pip install example-package
python app.py
```

You may accidentally run `pip` from one environment while `python` runs from another. Bare `pip` resolves via `PATH` like any executable, and the `pip` script's wrapper may even hard-code a different interpreter path.

### 9.1. Invoke the `pip` Bound to Your Interpreter

```bash
python -m pip --version
python -m pip list
```

`python -m pip` executes the `pip` module using **the exact interpreter resolved by `python`** (when `pip` is installed there). This eliminates mismatch between `pip` and `python`, though you must still verify `python` itself picks the right interpreter via `PATH` or direct path.

### 9.2. Calling `pip` in a `venv` Without Activation

```bash
.venv/bin/python -m pip --version
```

In Windows PowerShell:

```powershell
& '.\.venv\Scripts\python.exe' -m pip --version
```

If `pip` is not installed in the venv, the command reports a missing module. Creating a venv with `--without-pip` or certain distributions produces an environment without `pip`.

### 9.3. Cross-Checking Executable Locations and Versions

In Bash:

```bash
type -a python pip
python -V
python -m pip --version
```

In PowerShell:

```powershell
Get-Command python,pip -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source
python -V
python -m pip --version
```

If two environments return different answers, do not rush to reinstall Python globally. Inspect **process `PATH`, activation, version managers, and resolved executables**.

### 9.4. Never Install into System Python as a "Quick Fix"

On many Linux distros, system Python is managed by the OS package manager and rejects global `pip` installs under **externally managed environment** policies. Use a venv or appropriate package manager instead. Never use root privileges, override flags, or delete distro files just because activation failed.

## 10. Package Isolation Differs from Dependency Reproducibility

Having a `venv` does not guarantee that the same dependency specification installs identical versions and artifacts every time. Distinguish:

- **Isolation:** Project packages do not collide with global `site-packages` under standard setup.
- **Version constraints:** Permitted version ranges.
- **Locking:** Recording exact versions and, where appropriate, hashes, sources, and transitive dependencies.
- **Platform compatibility:** Binary wheels and native libraries vary across OS, architecture, and Python ABI.
- **Supply-chain trust:** Where packages originate, and whether they are verified and reviewed.
- **Rebuildability:** Can the environment be reconstructed with managed tools and versions?

Example command that mutates the project environment when run:

```bash
# Illustrative only; run inside an authorized test project:
python -m pip install -r requirements.txt
```

This command has **package-installation side effects**, may access networks/registries, and can run build hooks. Never run it on untrusted package files on machines holding sensitive credentials or elevated CI permissions.

### 10.1. `pip freeze` Is Not Complete Dependency Locking

```bash
python -m pip freeze
```

This lists installed packages in the interpreter environment. Output is useful for inspection, yet does not guarantee cross-OS reproducibility, does not replace lockfiles carrying hashes/metadata, and can dump transitive packages alongside direct dependencies.

### 10.2. `pyproject.toml` Is a Specification, Not a Running Environment

A repository can have `pyproject.toml` while the shell still runs system Python if no venv/interpreter was selected. Config declarations and live process state are separate layers: verify both.

### 10.3. When Should You Recreate a `venv`?

When a venv holds stale embedded paths (after moving the repo folder), the base Python was upgraded, or the binary environment broke, **deleting and recreating the managed venv** is often cleaner than trying to patch its `PATH`. Perform this only on the project's own venv once you confirm dependencies/lockfiles suffice to rebuild it; never delete arbitrary directories based on unvalidated env vars.

## 11. Conda: An Environment Manager Broader Than Python `venv`

Conda manages Python, native libraries, and non-Python runtime dependencies inside a **named environment** or prefix path. It does more than create an extra `site-packages` directory over an existing interpreter.

Common syntax examples:

```bash
conda env list

# Use only if project-env exists and Conda is configured:
conda activate project-env
python -V
conda list
```

`conda env list`/`conda list` are typically read-only; `conda activate` modifies the **current shell's state** when shell integration is configured.

### 11.1. Why Can `conda activate` Require `conda init`?

A child executable cannot directly modify its parent shell's environment. Conda typically installs a **shell hook/function** so `PATH` and env edits occur inside the open shell process. `conda init bash` or `conda init powershell` can edit startup profiles to load that hook.

**Caution:** `conda init` has side effects on user shell startup files. Never run it on centrally managed profiles without reviewing policy and docs first.

### 11.2. Running a Command in an Environment Without Activating the Terminal

On supporting Conda versions:

```bash
conda run -n project-env python -V
```

`conda run` executes a command inside the chosen environment. In CI, test output buffering and exit code propagation on your **exact Conda version**; do not assume this syntax exists in every environment manager.

### 11.3. Nesting Conda and `venv`

A `venv` can be created from a Python inside a Conda environment, yet that creates **two runtime/dependency selection layers**. Without a clear technical need, standardize on one Python environment strategy and document it. If nesting is unavoidable, verify interpreter path, `sys.prefix`, Conda prefix, and `PATH` order at execution time.

### 11.4. `conda deactivate` Does Not Delete the Environment

```bash
conda deactivate
```

This normally restores shell state per Conda's stack rules. It does not uninstall packages or delete project files. `venv`'s `deactivate` and `conda deactivate` do not necessarily manage the same activation stack.

## 12. Node.js: Local Packages and Node Runtime Are Two Layers

Node projects use `node_modules` for project-local packages and `package.json`/lockfiles to declare installs. That is **separate** from selecting the Node interpreter version.

```text
web-app/
├── package.json
├── package-lock.json
├── src/
└── node_modules/
    ├── package-a/
    └── .bin/
        └── my-tool
```

### 12.1. Local Binaries and `npm run`

When executing npm scripts, npm normally prepends `node_modules/.bin` to the script process's `PATH`. Thus a local CLI can be invoked by short name inside `scripts` even when an interactive terminal cannot find that name.

```json
{
  "scripts": {
    "test": "my-test-tool"
  }
}
```

`my-test-tool` is illustrative: the tool must be declared and installed properly. Never assume a sibling project's `node_modules` will be used.

### 12.2. `npm ci` and `npm install` Are Not Read-Only

```bash
# Run only in an authorized test project with a valid lockfile:
npm ci
```

`npm ci` installs cleanly from a lockfile in CI and can **delete/replace `node_modules`**; `npm install` can also alter the dependency tree and lockfile. Both can execute package lifecycle scripts and access networks/registries. Never run them on untrusted repositories when the process holds high-value credentials.

### 12.3. `npx`/`npm exec` Can Download Packages

Depending on flags and version, these commands can pick a local package **or download packages from the registry**. `npx unknown-name` should never be treated as "offline local-only execution." Pin versions, verify sources, and enforce policy in automation.

### 12.4. Which Node Runtime Is Running?

```bash
node --version
npm --version
node -p "process.execPath"
```

`process.execPath` shows the running Node executable path, while `node --version` reports the runtime version. Neither guarantees every package in `node_modules` is compatible or matches the lockfile.

## 13. Runtime Version Managers: `pyenv`, `nvm`, `asdf`, and `mise`

Version managers select interpreters/runtimes per project, typically via version files and shell integration.

| Tool | Commonly managed runtimes | Typical mechanism |
| --- | --- | --- |
| `pyenv` | Python | Shims and shell/project version selection |
| `nvm` on Unix-like | Node | Shell functions updating `PATH` for chosen runtime |
| `nvm-windows` | Node on Windows | Separate implementation, not identical to Unix `nvm` |
| `asdf` / `mise` | Multiple runtimes | Plugins/backends, shims, or activation hooks |
| Java version managers | JDK | Selects `JAVA_HOME` and `PATH` |

### 13.1. Version Files Do Not Activate Managers by Themselves

Common files:

```text
.python-version
.nvmrc
.tool-versions
```

Their presence does not automatically switch `python` or `node`. The corresponding manager must be **installed, hooked into the shell, or explicitly invoked**. Exact file syntax and selection rules depend on the manager and version.

### 13.2. A Shim Path Is Not the Final Interpreter

`command -v python` may return:

```text
/home/user/.pyenv/shims/python
```

This is a shim that dispatches to the real interpreter per config. To know which binary actually runs, verify version, `sys.executable`, and manager state—never stop at seeing `python` on `PATH`.

### 13.3. Multiple Managers Editing `PATH` Together

```text
project/.venv/bin : pyenv/shims : node-manager/bin : /usr/bin
```

Activating an environment prepends a directory; directory-change hooks may edit `PATH` again on `cd`. If two terminals in the same project select different runtimes, inspect the **actual `PATH` order and command lookup in each process** before reinstalling toolchains.

### 13.4. Avoid Hard-Coding `PATH` to "Override" Version Managers

Adding a fixed Python/Node directory to the front of `~/.bashrc` or Windows User `PATH` can silently neutralize project version files. Before editing startup config, check which manager owns the executable and when its hooks run.

## 14. Java and Other Toolchains: `JAVA_HOME`, `PATH`, and Wrappers

Java commonly uses `JAVA_HOME` for the JDK consulted by apps/build tools, while `PATH` lists `bin` directories resolving `java` and `javac`. **These two configurations can diverge.**

In Bash:

```bash
printf 'JAVA_HOME=%s\n' "${JAVA_HOME-<unset>}"
command -v java
java -version
```

In PowerShell:

```powershell
$env:JAVA_HOME
Get-Command java -All -ErrorAction SilentlyContinue
java -version
```

If `JAVA_HOME` points to JDK A while `java` on `PATH` points to JDK B, different build steps may run on different runtimes. Never conclude from `JAVA_HOME` alone that `java` invokes the same executable.

### 14.1. Build-Tool Wrappers Reduce Reliance on Global Installs

A repository may include Gradle Wrapper (`gradlew`/`gradlew.bat`), Maven Wrapper, or similar tools to pin the **build-tool version**. Wrappers do not automatically lock the JDK, plugins, or full dependency graph; you still need Java versions, checksums, repositories, and build configuration.

### 14.2. Wrapper Scripts Are Executable Code

Running a wrapper from an untrusted repository can execute shell code, download runtimes/tools, and access the network. When workspaces hold credentials or sensitive files, review wrapper scripts, versions, and distribution policies before executing them.

### 14.3. Native Libraries Sit Outside Python `venv`

A Python wheel or Node native addon may require OS shared libraries or headers. A Python `venv`/`site-packages` does not encapsulate `LD_LIBRARY_PATH`, system libraries, C compilers, or drivers. When hitting shared-library load errors, inspect **ABI, architecture, OS package managers, and runtime images**, not just `pip list`.

## 15. `.env` Files, Project Environments, and `venv`s Are Different

A `.env` file typically stores key/value pairs for a tool or app to load into its process environment. It **does not create a Python venv**, does not select a Node version, and does not share identical syntax across all frameworks.

```text
# Secret-free .env example:
APP_MODE=development
API_BASE_URL=http://localhost:8080
```

### 15.1. `.env` Files Are Not Auto-Read by Shells

Some frameworks include a dotenv loader, some require explicit API calls, IDEs offer `envFile` settings, and container orchestrators have their own formats. Simply `cd`-ing into a directory containing `.env` **does not load its values into your shell**.

### 15.2. Never Run `source` on Unverified `.env` Files

```bash
# DO NOT run on .env files from untrusted sources:
# source .env
```

`source` executes shell code, not passive data parsing. A file with command substitutions or side-effecting commands runs under the activating user's privileges. The same warning applies to `Invoke-Expression` in PowerShell.

### 15.3. Environment and Config Files Follow Application-Defined Precedence

An app may prioritize CLI flags over environment, keep `.env` below process env, or read dedicated config files. **There is no single precedence across all frameworks.** Consult tool docs and verify inside the actual process.

### 15.4. Never Commit Secrets via `.env`

Common convention:

```text
.env.example     # Key names + non-sensitive placeholders
.env             # Local file, excluded from commits if holding secrets
```

`.gitignore` prevents future accidental staging only; if a credential was already committed, it remains in Git history and CI artifacts. For sensitive values, use secret managers, CI secret injection, and least-privilege file permissions. Never print full `env` into diagnostic logs.

## 16. `direnv` and Automatic Activation on Directory Change

Tools like `direnv` integrate with the shell so entering a project directory sets/unsets variables from directory config.

### 16.1. Auto-Activation Still Requires a Shell Hook

A child binary cannot directly modify its parent shell's `PATH`. Thus these tools install a shell hook/function in the active shell to apply edits. Having an `.envrc` file **does not guarantee the hook is active**.

### 16.2. `.envrc` Can Contain Executable Code

In systems like `direnv`, `.envrc` can execute shell logic. Therefore:

- Approve scripts only inside reviewed repositories.
- Never auto-`allow` every cloned directory.
- Inspect which directories get prepended to `PATH`.
- Never run untrusted project workflows with high-privilege secrets active.
- Check shell state after leaving the project or changing directories.

### 16.3. Do Not Mistake Auto-Activation for a Sandbox

Auto-activation streamlines switching projects, yet provides zero isolation over OS permissions, network calls, package lifecycle scripts, or malicious binaries. If a project prepends a directory writable by another user to `PATH`, `python`, `git`, or `curl` can resolve to a spoofed binary.

## 17. Activation "Vanishing" When Running a Script in a Child Shell

A common pitfall:

```bash
# setup.sh contains: source .venv/bin/activate
bash setup.sh

# Parent shell is still unactivated:
command -v python
```

`bash setup.sh` runs the script in a **child Bash process**. When the child exits, `PATH` edits inside the child never propagate back to the parent shell.

### 17.1. When the Intent Is Modifying the Current Shell

```bash
# Source only trusted files: they execute with your privileges and shell state.
source ./setup.sh
```

`source` also lets the script `cd`, alter variables, aliases/functions, traps, shell options, and run arbitrary commands. Use only on scripts you own or have reviewed—never `source` scripts from untrusted PRs.

### 17.2. When the Goal Is Running a Command, Avoid Forcing Parent Activation

```bash
.venv/bin/python -m pytest
```

If `pytest` is installed in the venv, this invokes it directly and verifies cleanly in CI. Note that running a test suite is real execution with potential test side effects; run only in appropriate environments. You do not need to modify the parent terminal's `PATH`.

### 17.3. Running Activation Inside a Subshell to Avoid Lingering State

```bash
(
  source .venv/bin/activate
  python -V
  python -m pip --version
)
```

A Bash subshell confines activation changes to the block; the parent remains unactivated. While this example modifies no Python packages, any file-writing commands inside the subshell **still affect the filesystem**.

### 17.4. `.` in Bash and PowerShell Is Not Identical Syntax

Bash uses:

```bash
. .venv/bin/activate
```

PowerShell supports **dot sourcing** when `.` and a path are separated by whitespace, yet the standard way to activate a Windows venv is calling `.\.venv\Scripts\Activate.ps1` directly. The two shells have distinct parsers, script types, and profiles. Never translate Bash syntax into PowerShell by guesswork.

## 18. Activation Lifecycle: Enter, Use, Leave, Re-Enter

A reliable local environment workflow:

1. Verify the right project root and interpreter version.
2. Create the `venv`/environment if missing using supported tooling.
3. Review package declarations and lockfiles.
4. Activate in the **current shell** or invoke via absolute interpreter path.
5. Verify executable path, version, and package manager binding.
6. Run tasks under appropriate permissions and credentials.
7. Check exit codes and stderr, not merely the prompt.
8. When finished, `deactivate` or exit the child shell.
9. When switching projects, **re-verify** `PATH`, active version managers, and CWD.
10. When an environment breaks, rebuild cleanly from trusted dependency specs instead of patching blindly.

### 18.1. Activations Can Nest

A user may activate Conda and then `venv`, or `venv` A and then `venv` B. Restoration and stack behavior **depend on each activation implementation**. There is no universal POSIX contract guaranteeing one `deactivate` restores the system completely.

### 18.2. Startup Files Can Override Activation

A shell profile may set `PATH`, choose a `pyenv` version, or run Conda hooks. If a newly spawned child shell sees a different Python, check **startup files, process spawn timing, and hook order**. Do not edit global `PATH` before identifying which layer altered it.

### 18.3. Commands Still Running After `deactivate` Can Be Normal

Commands using absolute interpreter paths continue working without activation. If packages are installed in system Python, bare tool names may also remain on `PATH`. `deactivate` neither deletes Python nor uninstalls dependencies nor blocks access to `.venv`.

## 19. Shells Can Cache Command Paths and Mask New `PATH` Entries

In Bash, the shell may hash external command paths from earlier lookups. Changing `PATH` triggers invalidation under Bash's rules, yet with multiple managers and hooks, **do not rely on unverified cache behavior**.

### 19.1. Observation Commands in Bash

```bash
type -a python
command -v python
hash
```

`hash` is a builtin in Bash and some other shells, though flags and semantics are not fully portable. If you suspect a stale lookup during testing:

```bash
hash -r
```

`hash -r` clears cached paths in supporting shells. It does **not** reset a venv, uninstall packages, or update other shells. Do not repeat it as a "magic fix for all `PATH` bugs"; check aliases, functions, and actual `PATH` values first.

### 19.2. Aliases and Functions Can Shadow `PATH` Executables

```bash
type -a python
```

If output shows an alias or function named `python`, you may be running custom shell logic rather than `.venv/bin/python`. In PowerShell, `Get-Command python -All` similarly exposes overlapping command types.

In critical automation, **invoking the exact interpreter by absolute/known project path** is usually far more reliable than depending on profile-defined aliases or functions.

### 19.3. `PATHEXT` and Windows App Execution Aliases

In CMD, `PATHEXT` governs how extensionless names expand to `.EXE`, `.CMD`, etc.; on Windows, App Execution Aliases/shims can cause `python` to hit a Store launcher/stub instead of your intended Python.

In Windows PowerShell:

```powershell
Get-Command python -All -ErrorAction SilentlyContinue
where.exe python
```

The two commands are not identical: `where.exe` searches filesystem executables under Windows rules and does not report PowerShell aliases, functions, or cmdlets.

## 20. Shebangs and Direct Executables Handle Activation Differently

A Unix script may begin with:

```sh
#!/usr/bin/env python3
```

When supported by the OS and launcher, `/usr/bin/env` looks up `python3` in the **invoking process's `PATH`**. If the venv is active and `.venv/bin` leads `PATH`, the script picks the venv's Python.

By contrast, a hard-coded shebang:

```sh
#!/usr/bin/python3
```

points directly to one fixed interpreter path and **never switches** to your venv when `PATH` changes. That path might not even exist on every host.

### 20.1. Python Console Scripts Can Hard-Code Interpreter Shebangs

Installing a Python package with CLI entry points typically generates wrapper scripts embedding the installer environment's interpreter path. Thus a `pytest` executable on `PATH` may invoke a different Python than bare `python` if `PATH` points to an older wrapper.

Distinguish with:

```bash
command -v pytest
python -m pytest --version
```

`python -m pytest` invokes the module under the chosen Python if installed there. Not every CLI tool supports `python -m ...`; verify per package.

### 20.2. Virtual Environments Are Rarely Portable Across Copied Directories

A venv embeds shebangs, configs, and symlinks/launchers tied to an interpreter path and OS. Copying `.venv` from Linux to Windows, between absolute paths, or across architectures commonly fails. Reliable practice is **rebuilding the environment** from its spec on the target host.

### 20.3. Executable Bits Do Not Replace Interpreter Selection

On Unix, running `./tool.sh` requires execute permission and a valid shebang. Running `bash tool.sh` explicitly picks Bash as interpreter and requires read permission. Never `chmod 777` just to run an executable: check interpreter, shebang, `noexec` mounts, and file/directory permissions properly.

## 21. IDEs, Integrated Terminals, Debuggers, and Notebooks May Use Different Runtimes

An IDE often has **multiple independent runtime selectors**:

- Interpreter used for code completion/linting.
- Interpreter inside the integrated terminal.
- Interpreter used by debug configurations.
- Interpreter used by test runners/tasks.
- The Jupyter kernel actually executing a notebook.
- Python interpreter inside a remote environment/container.
- Runtimes used by individual extensions/plugins.

### 21.1. Selecting an Interpreter in the IDE Does Not Always Activate the Terminal

An IDE may use `.venv/bin/python` for its language server while a debug task still invokes `python` from `PATH`, or vice versa. Never rely on an IDE status-bar label as proof every component shares one interpreter.

### 21.2. Jupyter Kernels Are Separate Processes

A notebook may display a kernel labeled `Python 3` while the kernel actually runs with the executable/argv defined in its kernelspec or runtime config. Inside the notebook itself, verify:

```python
import sys
print(sys.executable)
print(sys.prefix)
```

If packages were installed into a terminal venv while the notebook kernel runs another Python, `import` fails even though `pip install` reported "success."

### 21.3. Integrated Terminals Can Inherit Stale Environments from the IDE

If an IDE launched before `PATH` or User Environment changed, new terminal tabs can inherit the still-running IDE parent's older environment. An IDE's terminal profile may also override `PATH`.

Workflow: inspect **IDE parent**, terminal shell, interpreter path, and task config, then relaunch the IDE per procedure. Never keep editing Machine `PATH` just because an integrated terminal looks stale.

### 21.4. Remote Development Uses a Remote Runtime

When an IDE connects over SSH, WSL, dev containers, or remote kernels, executables live on the remote filesystem. A local path like `C:\Projects\App\.venv\Scripts\python.exe` **is invalid** inside a Linux container even though the IDE displays the same project.

## 22. CI: Configure Environments per Job, Never from Developer Profiles

CI jobs generally run non-interactive shells with different users/service accounts, filesystems, `PATH`, and secrets from personal laptops. Reliable CI must never implicitly assume someone ran `source .venv/bin/activate` in another tab.

### 22.1. Bash Pattern Invoking the `venv` Interpreter Directly

```bash
#!/usr/bin/env bash
set -euo pipefail

# Assumes the job provisioned a suitable Python and checked out the project.
python3 -m venv .venv

# Run only when repository and dependency specs are trusted.
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest
```

This pattern **has side effects**: creates a venv, installs packages, and runs tests. `set -euo pipefail` is Bash-specific, not verbatim POSIX `sh` or PowerShell. It also assumes `pytest` is in dependencies and the CI runner has needed network/cache access.

### 22.2. Equivalent PowerShell Pattern on Windows

```powershell
# Illustrates a job with Python installed and trusted project source.
py -m venv .venv

$python = Join-Path (Get-Location) '.venv\Scripts\python.exe'
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $python -m pytest
exit $LASTEXITCODE
```

In production CI, verify `$python` exists, handle `py -m venv` errors before proceeding, and capture `$LASTEXITCODE` right after each native call. This is a teaching example, not a workflow guaranteed across all runners/versions.

### 22.3. Caches Are Optimizations, Not the Source of Truth

Caching pip/npm/Conda speeds up installs, yet a stale or corrupted cache must never replace lockfiles/constraints. Secure cache keys, isolation between untrusted PRs and protected branches, and artifact policies matter when jobs carry credentials.

### 22.4. Never Dump the Entire Environment to Logs

`env`, `printenv`, or bare `Get-ChildItem Env:` can leak tokens/secrets into logs. Inspect only non-sensitive metadata such as masked `PATH` or interpreter paths; never print `API_TOKEN` just to prove a package manager saw it.

## 23. Containers: Runtime Environment and Activation Are Separate Layers

A container image packages OS libraries, runtimes, and dependencies, yet processes inside the container still have their own `PATH`, working directory, user identity, and environment variables.

### 23.1. Putting a `venv` Interpreter in Container `PATH` Without Interactive Activation

Illustrative Dockerfile:

```dockerfile
FROM python:3.12-slim

WORKDIR /app
RUN python -m venv /opt/venv

ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN python -m pip install -r requirements.txt

COPY . .
CMD ["python", "-m", "myapp"]
```

This is an **illustration**, not a complete hardened production Dockerfile. It requires verified base images and package sources; `COPY . .` must exclude `.env`/secrets via build context rules; and production containers should generally run as non-root.

`ENV PATH=...` puts the venv interpreter ahead on `PATH` for container processes at startup—**no interactive shell needs to `source activate`**. Setting `PATH` in a Dockerfile differs from interactive tab activation.

### 23.2. Bind Mounts Can Shadow Dependencies Built Inside the Image

If an image installs packages into `/app/node_modules`, yet runtime bind-mounts the host project onto `/app`, the host folder hides the image's `node_modules`. That is **filesystem/mount behavior**, not merely `PATH`. Inspect volumes/bind mounts and where dependencies actually reside.

### 23.3. UID/GID and File Ownership Are Not Activation Issues

If a container fails to write caches, temp files, or environment directories, check process identity, mount permissions, and read-only filesystems. `conda activate` or `source .venv/bin/activate` grants no extra OS privileges.

### 23.4. Image Tags Are Mutable

Mutable tags like `latest` do not guarantee future builds pull identical binaries. For reproducibility and supply-chain assurance, pin image digests/runtime versions, dependency locks, and artifact verification per policy.

## 24. Security: Activation and Dependency Installation Execute Code

Isolated environments organize dependencies, yet **do not make packages or activation scripts inherently safe**.

### 24.1. Potential Code-Execution Vectors

- `source .venv/bin/activate` runs shell code in the current process.
- `source .env` can run shell expressions if the file contains more than plain data.
- `direnv allow` permits `.envrc` logic to run under direnv rules.
- `npm install` and package managers can execute lifecycle scripts.
- `pip install` from source distributions can execute build backends/hooks.
- `conda activate` can run package-provided activation scripts.
- Repository build wrappers can download and execute toolchains.
- Test runners and IDE tasks execute project code.

For third-party repositories, never run activation or installation with **production credentials or elevated privileges** before reviewing sources and policy.

### 24.2. `PATH` Hijacking

Projects sometimes prepend `./bin`, `node_modules/.bin`, or shims to `PATH`. If such a directory is writable by untrusted users, `python`, `git`, or `curl` can run a spoofed executable.

Audit ownership and write permissions on key `PATH` entries, invoke critical tools by absolute path, lock dependency sources, and run untrusted builds in restricted-privilege/restricted-network runners.

### 24.3. Virtual Environments Grant No OS Privileges

`venv` does not alter UID/GID/Windows access tokens. If a job cannot read config or write cache, inspect ACLs, mounts, permissions, and service accounts instead of running `sudo pip install` or `chmod -R 777`.

### 24.4. Never Dump Full Environments While Debugging

`env`, `printenv`, `set`, or bare `Get-ChildItem Env:` can leak tokens, passwords, and internal paths. Inspect only permitted variable names, and never enable `set -x` when commands touch secrets. Virtual environments do not block malicious dependency code from reading any file the user process can read.

## 25. Playbook: Wrong Tool Selected or Missing Package?

Start with **evidence from the exact failing process**.

### 25.1. Python: `pip` Reports Installed, Yet `import` Fails

In Bash:

```bash
pwd
type -a python pip
python -V
python -m pip --version
python -c 'import sys; print(sys.executable); print(sys.prefix); print(sys.base_prefix)'
```

If `pip` and `python -m pip` point to different interpreters, suspect a package-manager mismatch. If `sys.executable` is outside the venv, suspect `PATH`/activation. If the interpreter matches yet `import` still fails, check package/import name, version, ABI, and upstream dependencies before reinstalling.

### 25.2. PowerShell: Wrong Python on Windows

```powershell
Get-Command python -All -ErrorAction SilentlyContinue
where.exe python
Get-Command py -All -ErrorAction SilentlyContinue
```

App Execution Aliases, shims, and `PATH` ordering can resolve `python` to a different executable. Never rewrite machine-wide `PATH` before seeing how the command resolves.

### 25.3. `conda activate` Does Nothing

Verify the shell type, whether hooks/functions are loaded, and whether configs are centrally managed. For one-off commands, `conda run -n env-name command` can be cleaner than modifying profiles with `conda init`.

### 25.4. Local Node CLI Works Only Inside `npm run`

`npm` scripts add `node_modules/.bin` to the child script's `PATH`. Invoke via `npm run` or manager-supported execution instead of installing global tools as a workaround.

### 25.5. Symptom Routing Table

| Symptom | Where to check first |
| --- | --- |
| `python: command not found` | Interpreter installation, `PATH`, activation |
| `ModuleNotFoundError` | Interpreter, import path, dependency list |
| `No module named pip` | Does interpreter have `pip`, or was venv built with `--without-pip`? |
| `externally-managed-environment` | System Python protected by distro policy |
| `Activate.ps1 cannot be loaded` | Execution Policy / script trust in Windows PowerShell |
| `conda activate` does not alter `PATH` | Shell integration and profile hooks |
| `node -v` disagrees with `.nvmrc` | Version manager has not selected the version |
| IDE imports fine, terminal fails | IDE interpreter vs. terminal interpreter |
| Notebook import fails, shell has package | Different Jupyter kernel interpreter |
| Bare command picks old CLI | `PATH`, aliases/functions/shims/hash table |
| CI misses package | Clean install, lockfile, runner environment |
| Container reports wrong library | Image, bind mount, OS libraries, architecture |
| `Permission denied` | Identity, ACLs, volume/writable directories |
| Command runs yet stdout looks garbled | Shell quoting, encoding, pipeline, profiles |

### 25.6. Compare Both Runtimes Properly

Record shell/version, process `PATH`, CWD, executable path, runtime version, package manager binding, toolchain manager, and dependency source **in both environments**. Never edit `PATH` or install extra packages before forming a testable hypothesis.

## 26. Bash Function to Read Python Environment Details

Primarily read-only helper that neither modifies the project nor activates environments:

```bash
check_python_env() {
  printf 'PWD: %s\n' "$PWD"
  printf 'VIRTUAL_ENV: %s\n' "${VIRTUAL_ENV-<unset>}"

  if command -v python >/dev/null 2>&1; then
    printf 'python: %s\n' "$(command -v python)"
    python -V
    python -c 'import sys; print("exe:", sys.executable); print("prefix:", sys.prefix); print("base:", sys.base_prefix)'
    python -m pip --version
  else
    printf 'python not found in this shell\n' >&2
    return 127
  fi
}

check_python_env
```

`python -V`/`python -c` **executes the interpreter** selected by `PATH`; if `PATH` is untrusted, inspect the executable source first. `python -m pip` may error when Python lacks `pip`; that alone does not prove activation failed.

### 26.1. Testing Activation Only Inside a Bash Subshell

```bash
(
  source .venv/bin/activate
  check_python_env
)
```

Run only with a venv inside a trusted project. When the subshell exits, parent `PATH`/`VIRTUAL_ENV` stay unchanged; any filesystem writes inside would still persist.

### 26.2. Do Not Extrapolate One Helper Across Other Runtimes

Output from a terminal tab does not prove VS Code debug tasks, CI runners, or Jupyter kernels use the same Python. Measure directly **where the failing program actually executes**.

## 27. Project Environment Contract

A solid project does not merely say "works on my machine." It defines a **setup and execution contract** usable by teammates and CI.

### 27.1. Fields to Document Explicitly

| Component | Example description | Verification question |
| --- | --- | --- |
| OS/platform | Linux or Windows, specific architecture | Do binaries and paths fit? |
| Shell | Bash 5.x, PowerShell 7, or CMD | Which parser/quoting rules apply? |
| Runtime | Pinned Python 3.x / Node version | What are the real interpreter path and version? |
| Manager | `venv`/Conda/`nvm`/`mise`/`pyenv` | Who controls version selection? |
| Dependencies | Lockfile/constraints and package source | Can it build from a clean checkout? |
| Working directory | Project root or declared path | How are relative paths resolved? |
| Variables | Names, types, required/default, precedence | Where do values come from; any secrets? |
| Executables | Direct CLI path or via wrapper | Could `PATH` hit an unexpected shim/global? |
| I/O | Encoding, input/output paths | Any overwrites or sensitive log leaks? |
| Exit contract | 0 for success; non-zero classified errors | Does CI capture statuses accurately? |
| Security | User, network, registry, secret injection | Are least-privilege controls enforced? |
| Cleanup/cache | Can venv be rebuilt? Where are artifacts? | Avoid deleting unrelated data on reset? |

### 27.2. Hypothetical Setup README

```text
Project: example-api
Platforms: Linux and Windows (tested separately)
Python: chosen compatible version according to project config
Environment: .venv per workspace
Dependency source: locked requirements + approved package index
Run:
  Linux:   .venv/bin/python -m myapp
  Windows: .venv\Scripts\python.exe -m myapp
Configuration:
  APP_ENV required; secrets supplied by runner, never committed
Validation:
  runtime Python executable/version and import check
```

This is an **illustrative contract**, not a suggestion to skip version pinning by writing "latest Python." Real projects should record exact tested toolchain versions and package integrity checks.

### 27.3. Rule of Thumb: "Rebuild, Don't Transplant"

When moving a repository to another machine, bring source code, version declarations, lockfiles, and setup instructions; **never copy a binary `venv` directory from another system** hoping shebangs, paths, and ABIs still match.

For Node, `node_modules` can likewise include OS/architecture-specific native addons. On errors, rebuild the dependency tree inside the target runtime from the lockfile instead of wiping global caches/toolchains.

### 27.4. Never Depend on Interactive Activation in Automation

A reliable CI script **selects interpreters via explicit path or dedicated tool actions**, never requiring someone to have run `source` in another tab first. Even a workflow intentionally using `conda activate` with pinned shell hooks can work cleanly—what matters is running **inside the right shell process** and verifying it.

## 28. Five Practical Scenarios and Solutions

### 28.1. "I installed the package, yet Python says it's missing"

**Observation:** `pip install` succeeded, yet `python -c 'import...'` still fails.

**Hypothesis:** `pip` belongs to Python A's wrapper, while `python` on `PATH` is Python B, or the project has multiple venvs.

**Investigation:** `type -a python pip`, `python -m pip --version`, `sys.executable`, `sys.prefix`. Do not reinstall global Python before locating the mismatch.

**Fix:** Invoke the right venv interpreter with `-m pip`; verify imports using the real application/job interpreter.

### 28.2. "PowerShell says `Activate.ps1` is blocked"

**Observation:** `.\.venv\Scripts\Activate.ps1` fails to run, yet `.\.venv\Scripts\python.exe` exists.

**Hypothesis:** Execution Policy or org policy blocks running the activation script.

**Minimal-impact fix:** Invoke the venv Python directly via `& '.\.venv\Scripts\python.exe'`; if Execution Policy genuinely needs adjustment, follow authorized change procedures rather than disabling protections machine-wide.

### 28.3. "Notebook differs from terminal even in the same project"

**Observation:** Terminal has `pandas`, yet the notebook kernel raises `ModuleNotFoundError`.

**Hypothesis:** The kernel runs a different Python from the terminal's venv.

**Investigation:** Print `sys.executable` inside the notebook and compare with `sys.executable` in the terminal. Check kernel config/registration.

**Fix:** Select or register a kernel pointing to the project's environment via Jupyter/IDE controls; avoid installing extra packages into the wrong interpreter.

### 28.4. "`npm` script finds the tool, yet CMD does not"

**Observation:** `npm run test` invokes a local CLI; typing that CLI directly in CMD gives "not recognized."

**Hypothesis:** `npm` adds `node_modules/.bin` only to the script child's `PATH`.

**Fix:** Run via the `npm` script or package manager per project contract. Do not default to `npm install -g`.

### 28.5. "CI runs the wrong Python after restoring cache"

**Observation:** A job restores a cached venv from an earlier run and crashes on the new runtime.

**Hypothesis:** The venv contains stale binaries/shebangs/paths tied to an older interpreter, OS, or Python ABI because the cache key omitted key dimensions.

**Fix:** Rebuild the venv on the target runner from dependency specs; include runtime/platform/lockfile in cache keys and never treat a cached venv folder as the source of truth.

## 29. Practice Exercises with Answers

**Principle:** Many exercises test **prediction and explanation**, without requiring installs or builds. For commands creating files, downloading packages, or running project code, execute only inside trusted, authorized test environments.

### Exercise A — Is Python `venv` a Virtual Machine?

**Answer:** No. A `venv` manages interpreter entry points and Python packages without creating a separate kernel or restricting OS permissions.

### Exercise B — What Does Activation Change?

```bash
source .venv/bin/activate
```

**Answer:** The script runs in the current shell, usually updating `PATH`, `VIRTUAL_ENV`, and prompt; it does not install dependencies or update other terminals.

### Exercise C — Why Does `bash activate` Usually Have No Effect?

**Answer:** `bash` spawns a child shell process; edits inside the child never flow back to the parent. To activate the current Bash shell, use `source` or `.` on a trusted script.

### Exercise D — Querying a `venv` Without Activation

```bash
.venv/bin/python -V
```

**Answer:** Yes—you can invoke the interpreter directly by path and still use that environment, provided the executable exists and is compatible.

### Exercise E — Does a Windows `venv` Have `bin` Like Linux?

**Answer:** Normally no; Windows uses `.venv\Scripts\python.exe`, whereas POSIX uses `.venv/bin/python`.

### Exercise F — PowerShell Rejects `source` Syntax

**Answer:** `source` is Bash-like; PowerShell uses `.\.venv\Scripts\Activate.ps1` or direct invocation `& '<path>'`. The two parsers are distinct.

### Exercise G — CMD Batch Calling an Activation Batch

```bat
@echo off
call ".venv\Scripts\activate.bat"
python -V
```

**Answer:** `CALL` lets the parent batch continue after the activation batch finishes; invoking another batch without `CALL` alters control flow without returning.

### Exercise H — Does `(.venv)` in the Prompt Prove the Right Interpreter?

**Answer:** No. Prompts can be customized; check executable path, `sys.prefix`, and package manager binding.

### Exercise I — `VIRTUAL_ENV` Non-Empty, Yet Python Is Still System?

**Answer:** `VIRTUAL_ENV` may have been set manually, or `PATH`/aliases/functions override it. Check `sys.executable` inside the running Python.

### Exercise J — `pip` and `python -m pip` Point to Different Places

**Answer:** Bare `pip` can resolve to a wrapper for another runtime. Run `python -m pip` with the target interpreter and verify actual paths/versions.

### Exercise K — Does `python -m pip` Guarantee Installing into the Right Project?

**Answer:** It binds `pip` to whichever Python was invoked, yet that `python` itself might still be the wrong interpreter for the project. Verify path/manager first.

### Exercise L — What Does `sys.prefix != sys.base_prefix` Indicate?

**Answer:** Normally indicates CPython is running inside a standard `venv`; do not treat it as a universal detector for every environment manager.

### Exercise M — Does Activating a `venv` Install `requirements.txt` Automatically?

**Answer:** No. Activation installs nothing; run the package installer in the right environment against trusted dependency specs.

### Exercise N — Is `pip freeze` a Complete Cross-OS Lockfile?

**Answer:** No; it mainly lists installed packages without guaranteeing hashes, platform/native wheel compatibility, or solver reproducibility.

### Exercise O — Why Might `conda activate` Leave `PATH` Unchanged?

**Answer:** Shell hooks/functions may not be loaded. `conda init` configures startup profiles, while `conda run` handles single commands where supported.

### Exercise P — Is a Conda Environment Identical to a `venv`?

**Answer:** No. Conda can manage both runtimes and native packages; `venv` primarily manages Python interpreter context and Python packages.

### Exercise Q — Does `conda deactivate` Delete Packages?

**Answer:** No. It deactivates the shell environment without uninstalling environments or deleting project files.

### Exercise R — Where Does `node_modules/.bin` Come From?

**Answer:** It typically holds executables provided by local packages. `npm run` adds this path to `PATH` for scripts it invokes.

### Exercise S — Is `npm ci` Read-Only?

**Answer:** No. It can replace/delete `node_modules` and execute lifecycle scripts during install; run only on trusted projects.

### Exercise T — Does `npx` Run Only Local Tools?

**Answer:** No. Depending on flags and version, it may locate or download packages from a registry. Verify versions, sources, and policy.

### Exercise U — Does `.nvmrc` Switch Node Runtime Automatically?

**Answer:** Not necessarily. A version manager must be installed, hooked, or invoked per that manager's contract.

### Exercise V — `command -v python` Points to a `pyenv` Shim

**Answer:** A shim is an intermediary executable. Check `sys.executable`, Python version, and manager config to see the real interpreter.

### Exercise W — If `JAVA_HOME` Is Right, Is `java` on `PATH` Always Right?

**Answer:** No. `PATH` may prioritize a different JDK; verify both `JAVA_HOME` and command lookup/version.

### Exercise X — Is `.env` a Virtual Environment?

**Answer:** No. `.env` typically stores key/value configuration; a Python `venv` is an interpreter/dependency environment. `.env` loaders and precedence depend on the framework.

### Exercise Y — Should You `source .env` from an Unreviewed PR?

**Answer:** No. `source` can execute shell code—including command substitutions—with the current process's privileges.

### Exercise Z — Should You Run `direnv allow` Automatically for Every Repo?

**Answer:** No. `.envrc` can contain executable code; review first and allow only trusted repositories.

### Exercise AA — Notebook Packages Differ from Terminal

**Answer:** The notebook kernel is a separate process and may use a different Python. Check `sys.executable` **inside the kernel**.

### Exercise AB — Which Interpreter Does `#!/usr/bin/env python3` Pick?

**Answer:** On supporting Unix systems, `env` looks up `python3` via the invoking process's `PATH`; that can be the venv Python if `PATH` is prepared accordingly.

### Exercise AC — CI Restores a `venv` from Another OS/Architecture

**Answer:** Can fail due to binary/shebang/ABI incompatibility. Rebuild the environment on the target runtime with appropriate dependency specs and cache keys.

### Exercise AD — Why Not Run `sudo pip install` to Fix a Project Error?

**Answer:** It can overwrite system Python, elevate package install hooks, and still leave an interpreter mismatch unresolved. Pick the right venv/manager with least privilege.

### Exercise AE — Dockerfile Sets `ENV PATH`, Yet App Lacks Module

**Answer:** `PATH` selects the interpreter, without installing packages. Check the container's exact executable, install/lockfile step, build layers, and bind mounts that may shadow files.

### Exercise AF — `venv` Copied to a New Directory Fails

**Answer:** Entry points, shebangs, or configs may embed old paths. Recreating the venv at the new location from dependency specs is standard practice.

### Exercise AG — Does `deactivate` Remove Python from the Machine?

**Answer:** No. It restores shell `PATH`/prompt without deleting runtimes or package files.

### Exercise AH — `PATH` Starts with an Untrusted Project Directory

**Answer:** Risks command hijacking on bare command names. Audit write permissions/sources, use absolute interpreter paths, and never run unreviewed code with high-value credentials.

### Exercise AI — Do Two Tabs in the Same IDE Share the Same Environment?

**Answer:** Not necessarily. IDE terminals, tasks, debuggers, and notebook kernels can each have separate configs, parents, and interpreter selectors.

### Exercise AJ — How Do You Confirm the Environment Is Properly Fixed?

**Answer:** Verify inside the target runtime: executable path/version, package imports, CWD, `PATH`, exit code, and real task output—never rely solely on prompt labels or "installed successfully."

## 30. Self-Check Questions

1. **What layers make up a project environment?** OS, shell, runtime, `PATH`, dependencies, configuration, CWD, runner, and permissions.
2. **Does a Python `venv` create a new kernel?** No.
3. **Are virtual environments and containers identical?** No; their isolation boundaries differ.
4. **What does activation typically modify?** `PATH`, `VIRTUAL_ENV`, prompt, and select variables per script/manager.
5. **Does activation install dependencies?** No.
6. **Can a child process directly alter its parent's environment?** Not under standard process mechanics.
7. **How does `source activate` differ from `bash activate`?** `source` runs inside the current shell; `bash` spawns a child shell.
8. **Do Bash and PowerShell share the same activation syntax?** No.
9. **Does `(.venv)` on the prompt prove the right Python is running?** No.
10. **Is `VIRTUAL_ENV` absolute proof?** No.
11. **Can you use a `venv` without activating it?** Yes, by invoking the interpreter path directly.
12. **What is `sys.executable` used for?** Identifying the running Python executable.
13. **What does `sys.prefix != sys.base_prefix` suggest?** Typically running inside a standard Python `venv`.
14. **Can `pip` and `python -m pip` differ?** Yes, due to `PATH`/wrappers/interpreters.
15. **Does `python -m pip` guarantee the right Python was chosen?** No; you must still verify `python`.
16. **Why avoid global installs when a project needs packages?** Risks conflicts and violating system Python policies.
17. **Is `pip freeze` a complete reproducibility solution?** No.
18. **Does `pyproject.toml` automatically activate a `venv`?** No.
19. **Is a `venv` portable between Windows and Linux?** Normally no; rebuild per OS.
20. **What does `conda activate` require from the shell?** Proper hooks/functions/integration.
21. **Is `conda init` read-only?** No; it can modify startup profiles.
22. **When is `conda run` useful?** Running one-off commands in a chosen environment.
23. **Does Conda manage only Python packages?** No; it can manage runtimes and native dependencies too.
24. **How does `npm run` resolve local CLIs?** Typically prepends `node_modules/.bin` for child scripts.
25. **Can `npm ci` replace `node_modules`?** Yes.
26. **Can `npx` download packages?** Yes, depending on version and flags.
27. **Does `.nvmrc` select a Node version on its own?** No; a manager is needed.
28. **What is a shim?** An intermediary executable that dispatches to a selected tool/runtime version.
29. **Must `JAVA_HOME` match `java` on `PATH`?** No.
30. **Does `.env` create a Python virtual environment?** No.
31. **Do shells auto-load every `.env` on `cd`?** No.
32. **What is the risk of `source .env` on untrusted files?** Arbitrary shell code execution.
33. **What does `direnv allow` do?** Permits approved configuration logic to run under `direnv` rules.
34. **Is auto-activation a security sandbox?** No.
35. **What does `hash -r` do in Bash?** Clears Bash's hashed command paths; does not reset packages.
36. **What does `Get-Command -All` show?** Command types and whether names are shadowed by aliases/functions.
37. **How does `#!/usr/bin/env python3` resolve?** Typically via `PATH` at runtime.
38. **Must an IDE terminal and debugger use the same interpreter?** Not necessarily.
39. **Does a Jupyter kernel have its own interpreter process?** Yes.
40. **Does CI rely on a developer activating a `venv` in a personal terminal?** No; the job must set up its own runtime.
41. **Does a container need `source activate` for `PATH` to pick a `venv`?** No; `ENV PATH` or explicit interpreter paths work directly.
42. **Does dependency isolation protect against malicious packages?** No.
43. **Why avoid dumping the entire environment while debugging?** Risk of leaking secrets and sensitive metadata.
44. **Does a version manager fully handle app dependencies?** No; it primarily selects the runtime.
45. **When is an environment considered verified?** When interpreter, packages, paths, permissions, and the real job pass under contract.

## 31. Checklist for Operating Project Environments and Activation

### 31.1. Identifying the Right Runtime

- [ ] Known whether the process runs in Bash, POSIX `sh`, PowerShell, CMD, WSL, or a container?
- [ ] Distinguished the terminal emulator from the actual shell interpreter?
- [ ] Identified required OS, architecture, and runtime versions for the project?
- [ ] Verified working directory and how relative paths resolve?
- [ ] Inspected `PATH` **inside the target process**, not just another terminal?
- [ ] Verified the real resolved executable for `python`, `node`, `java`, or relevant tools?
- [ ] Ruled out name-shadowing aliases, functions, cmdlets, or shims?
- [ ] Identified which version manager owns the runtime?
- [ ] Distinguished repo version files from the manager actually applying them?
- [ ] Checked executable and packages inside the **actual IDE task, Jupyter kernel, or CI job** if that is where it fails?

### 31.2. Python `venv` and Conda

- [ ] Created the `venv` with the exact intended interpreter version?
- [ ] Understood `venv` differs from containers/VMs and grants no extra OS privileges?
- [ ] Invoked the activation script matching the current shell?
- [ ] Understood `source`/`.` in Bash differs from running a script in a child shell?
- [ ] Distinguished PowerShell `Activate.ps1` from CMD `activate.bat`?
- [ ] Used `CALL` when a batch script invokes an activation batch and must return?
- [ ] Treated `VIRTUAL_ENV` as an indicator only, not sole proof?
- [ ] Verified `sys.executable`, `sys.prefix`, and `sys.base_prefix` where appropriate?
- [ ] Used `python -m pip` on the target interpreter instead of ambiguous `pip`?
- [ ] Checked whether `pip` exists in that interpreter?
- [ ] Avoided writing into system Python with elevated privileges unnecessarily?
- [ ] For Conda, verified shell hooks / `conda run` for the exact version?
- [ ] Understood `deactivate` deletes neither dependencies nor the `venv`?
- [ ] Avoided copying a `venv` across OS/architecture/path boundaries expecting portability?

### 31.3. Node and Other Toolchains

- [ ] Distinguished Node runtime version from local packages in `node_modules`?
- [ ] Understood `npm run` adds `node_modules/.bin` for child scripts?
- [ ] Used the project's declared lockfile and package manager/version?
- [ ] Recognized `npm ci` can replace `node_modules` and run lifecycle scripts?
- [ ] Verified `npx`/`npm exec` can fetch from a registry if local tools are missing?
- [ ] If using `nvm`/`pyenv`/`asdf`/`mise`, verified shell integration?
- [ ] Distinguished shim paths from real interpreter paths?
- [ ] For Java, compared `JAVA_HOME` against `java` resolved on `PATH`?
- [ ] Checked OS libraries / native ABI when packages require native extensions?
- [ ] Verified trusted build wrappers and pinned versions/distributions?

### 31.4. Configuration and Security

- [ ] Distinguished `.env` files from process environment and virtual environments?
- [ ] Verified whether the app actually loads `.env` and with what precedence?
- [ ] Avoided `source`/`eval` on config files from unreviewed repositories?
- [ ] Reviewed `.envrc` before allowing auto-activation to execute code?
- [ ] Verified who has write access to directories at the front of `PATH`?
- [ ] Kept untrusted directories out of `PATH` for jobs holding high-value credentials?
- [ ] Verified approved package sources/indexes and installation hooks?
- [ ] Executed installs/builds with minimal OS and network privileges?
- [ ] Never committed `.env` containing tokens, private keys, or credentials?
- [ ] Used `.env.example` with non-sensitive placeholders only?
- [ ] Never dumped entire environments or printed tokens in CI logs?
- [ ] Separated isolation/reproducibility from security sandboxing?

### 31.5. CI, Containers, and Reproducibility

- [ ] Documented clean-checkout setup in project docs?
- [ ] Pinned/locked runtime versions, package managers, and dependencies appropriately?
- [ ] Can rebuild `venv`/dependency trees rather than copying binaries from another machine?
- [ ] CI selects its interpreter explicitly without relying on personal shell tabs?
- [ ] If using absolute interpreter paths, verified they exist on the runner?
- [ ] If using activation, confirmed it runs in the right shell process with hooks loaded?
- [ ] Checked error statuses from install/build/test commands per shell rules?
- [ ] Scoped cache keys by runtime, platform, lockfile, and security policy?
- [ ] Pinned container images/runtimes appropriately rather than relying purely on `latest`?
- [ ] Checked bind mounts do not shadow `node_modules`/venv baked into the image?
- [ ] Checked writable directories and UID/GID when runners hit `Permission denied`?
- [ ] Checked the environment of services, SSH, and IDE runners **rather than** interactive logins alone?

### 31.6. Final Verification

- [ ] Recorded `python -V`/`node -v` and real executable path inside the exact process?
- [ ] Tested package imports / module resolution inside the live interpreter?
- [ ] Distinguished results via `PATH` from absolute executable paths?
- [ ] Tested clean setup when no pre-activated environment exists?
- [ ] Tested direct invocation fallback if policy blocks activation scripts?
- [ ] Verified commands after `deactivate` no longer rely on old state?
- [ ] Verified working directory, config paths, and expected input data?
- [ ] Checked stdout/stderr and exit codes of the **real job**, not just prompts?
- [ ] Fixed environment issues at the **narrowest scope**, avoiding global Machine/User `PATH` edits?
- [ ] Recorded evidence-backed root cause plus reproduction and rollback steps?

**Key takeaway:** A **project environment** is a contract covering interpreter, toolchain, dependencies, paths, configuration, permissions, and runtime—not just a `.venv` folder. **Virtual environments** isolate dependencies; **activation** typically modifies the current shell's `PATH` and variables; **version managers** pick runtime versions; **containers and CI runners** define distinct execution environments. To prevent "works on my machine," **verify the real executable, invoke package managers bound to the target interpreter, lock dependencies, never activate or install untrusted sources with high-privilege credentials, and verify directly inside the process running the workload**. In automation, calling an explicit interpreter path or wrapper is generally far easier to control than relying on a manually activated terminal.
