# Diagnosing Cases Where Terminal Receives Different Configuration from IDE or Service

> **Chapter:** Troubleshooting
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment across shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice scripting, process control, PATH configuration, and distinguishing Bash from PowerShell for safe, testable automation.

A `python app.py` command succeeds in a terminal yet reports `ModuleNotFoundError` when clicking **Run** in an IDE. A `node` command works in the integrated terminal yet is not found in an automated task. A Linux service runs after logging in via SSH, yet when started by `systemd` it lacks `JAVA_HOME`. On Windows, PowerShell receives a new environment variable, yet a previously opened service or IDE still uses the old value. These symptoms are usually not "terminal right, IDE wrong," but because **the processes have different startup conditions**.

Every process has its own environment: environment variables, executable path, working directory, identity/permissions, input/output streams, launcher configuration, and how the shell (if any) is invoked. On typical systems, a newly created process receives a **copy of the environment at creation time** from its parent, which the launcher may adjust further. Editing `PATH` in one terminal tab **does not retroactively update** the environment of a previously started IDE or service.

This lesson guides diagnostics by **process tree and startup contract**: identify the exact failing command, which process launched it, which shell/interpreter it uses, which user/cwd/env, and compare using **minimal, secret-safe measurements**. Examples span POSIX sh/Bash/Zsh, PowerShell/CMD, IDE Run/Debug/tasks, Linux `systemd`, macOS GUI/`launchd`, Windows Services/Task Scheduler, and containers. Labs are designed to be harmless, requiring no system config changes, production service restarts, or dumping full environments containing secrets.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why terminals, IDEs, and services have different environments even under the same account.
2. Distinguish **process environment**, shell variables, configuration files, and persistent settings.
3. Describe the **inheritance/snapshot** mechanism when a process is created.
4. Draw a minimal process tree for the operation under investigation.
5. Determine the actual command, shell/interpreter, `cwd`, identity, and environment of the **failing process**.
6. Distinguish interactive, login, and noninteractive shells.
7. Understand the differences among Bash `.bashrc`, `.bash_profile`, `BASH_ENV`, and POSIX sh.
8. Understand Zsh's startup file groups, and why Fish does not read Bash files.
9. Distinguish an IDE's integrated terminal from Run/Debug configurations and task runners.
10. Explain why a GUI-launched IDE differs from an IDE launched from a terminal.
11. Identify `PATH`/`JAVA_HOME`/venv/Conda/Node version manager mismatches.
12. Distinguish "executable not found" from "executable found but wrong version."
13. Separate shell startup, script runtime, and application `.env` configuration.
14. Know why editing a profile does not auto-update running services.
15. Diagnose `systemd` units with `ExecStart`, `WorkingDirectory`, `User`, environment, and permissions.
16. Distinguish system services from `systemd --user` contexts.
17. Recognize limitations of macOS GUI apps, `launchd`, and login shell profiles.
18. Diagnose Windows user/process environments, Explorer-launched IDEs, Windows Services, and Scheduled Tasks.
19. Distinguish PowerShell profiles, CMD AutoRun, and native-executable argument passing.
20. Verify interpreter/`pip`/package context for Python, Node, Java, and build tools.
21. Identify locale, timezone, proxy, TLS certificate, filesystem, and stdin/TTY issues.
22. Build a structured environment comparison table **without dumping secrets**.
23. Separate configuration differences from permission errors or startup crashes.
24. Distinguish host/container environments, SSH interactive/remote commands, and CI runners.
25. Run a read-only **minimal reproducible probe** in the exact right process.
26. Choose fixes at the **launcher/service/IDE configuration** rather than blindly editing shell profiles.
27. Control impacts on secrets, credential providers, and environment forwarding.
28. Design tests, regression checks, and a cross-platform operational checklist.

## 2. Principle: Environment Belongs to the Process

A simple mental model:

```text
Desktop session / login manager
    ├── IDE (opened from desktop)
    │    ├── Integrated terminal -> shell -> command A
    │    ├── Run/Debug launcher -> interpreter -> program B
    │    └── Background language server / task runner
    ├── Terminal application -> interactive shell -> command C
    └── Other GUI applications

Service manager
    └── Service process D -> child process E
```

A, B, C, D, and E can each have **different PATH, different cwd, different user, and different shell startup**. An integrated terminal may load shell configuration itself, making it differ from the program launched by clicking Run **inside the very same IDE window**.

Do not ask "is PATH configured properly on the machine?" before answering "**which process** is running, who created it, and what values did it receive?"

## 3. Diagnostic Decision Flow Diagram

```mermaid
flowchart TD
    A["Command works in terminal\nyet fails in IDE/service"] --> B["Collect message, exit code,\ntimestamp, and failing process"]
    B --> C["Map launcher/parent and actual command"]
    C --> D["Measure interpreter, user, cwd,\nPATH, executable, permitted env"]
    D --> E{"Same executable/version?"}
    E -->|No| F["Fix PATH/interpreter pinning\nin the right launcher"]
    E -->|Yes| G{"Same cwd/inputs/config?"}
    G -->|No| H["Pin WorkingDirectory,\nrelative paths, and config selection"]
    G -->|Yes| I{"Same identity/rights/secrets?"}
    I -->|No| J["Fix service identity/permissions\nvia controlled policy"]
    I -->|Yes| K["Check startup mode, TTY,\nlocale, network, dependencies"]
    F --> L["Rerun the exact failing launcher"]
    H --> L
    J --> L
    K --> L
    L --> M["Verify output/status,\nkeep only minimal fix"]
```

**Do not just "source `.bashrc`" before knowing which layer is failing.** That can mask symptoms while introducing side effects, unwanted stdout output, or interactive-only logic into services.

## 4. Four Configuration Layers Easily Confused

| Layer | Target | Example | Who Reads It? |
| --- | --- | --- | --- |
| **Persistent user/system settings** | Values stored in OS/configuration. | Windows User PATH, service unit environment. | Launchers or new processes, depending on refresh mechanism. |
| **Process environment** | Key/value pairs of one specific process. | `PATH`, `HOME`, `JAVA_HOME`, `TMPDIR`. | Current process and children via inheritance. |
| **Shell state** | Shell-only vars, aliases, functions, options, cwd. | Bash `alias`, unexported `x=1`, `shopt`. | Running shell; not auto-passed intact to other processes. |
| **Application configuration** | Settings read by the app. | `.env`, JSON/YAML config, IDE launch profile. | Application/framework when programmed to read it. |

**Conclusion:** A line in `.bashrc` does not become Windows persistent environment; a key in `.env` does not become process environment unless loaded by the app/launcher; a shell alias does not become an executable for `systemd`.

## 5. Environment Inheritance: A Snapshot at Child Creation

On typical OSes, a newly created process receives its environment from its parent/launcher, which the caller may adjust or filter before spawning.

```text
Process P PATH=/opt/tools/bin:/usr/bin
      |
      +-- spawn process C  -> PATH received from P at creation time
P changes PATH=/new/bin:...
      |
      +-- spawn process D  -> new PATH
```

Already-running C does not change its PATH just because P changed afterward. An IDE opened from the desktop before you configured a version manager in a terminal normally **does not update** along with that terminal.

### Points to Consider

- On Unix, environments are typically passed via `execve`/process-launch APIs.
- On Windows, processes typically receive an environment block from the parent or a separate block built by the launcher.
- IDEs/service managers can **override** certain values.
- Shell startup files can modify the environment **after the shell is created**.
- A running process may reload its application config itself, yet that is a separate mechanism, not automatic shell env synchronization.

**Diagnostics must measure in the failing process itself**, rather than reading configuration elsewhere and guessing.

## 6. Shell Variables Differ from Exported Environment Variables

In a POSIX-like shell:

```sh
LOCAL_ONLY=alpha
export EXPORTED_VALUE=beta

printf 'shell local=<%s>\n' "$LOCAL_ONLY"
printf 'exported=<%s>\n' "$EXPORTED_VALUE"
```

`LOCAL_ONLY` exists inside the shell yet is not passed as an environment entry to native children; `EXPORTED_VALUE` is marked for export.

### Testing in a Child Shell

```sh
LOCAL_ONLY=alpha
EXPORTED_VALUE=beta
export EXPORTED_VALUE

sh -c 'printf "child local=<%s>\n" "${LOCAL_ONLY-}"'
sh -c 'printf "child exported=<%s>\n" "${EXPORTED_VALUE-}"'
```

**Expected:** Assuming the variables were not previously exported from the environment, the child will not see `LOCAL_ONLY`, yet will see `EXPORTED_VALUE`. If a variable already had the export attribute earlier, reassigning it may retain that attribute; use fresh test names to avoid confusion.

### Another Pitfall

Bash or Zsh aliases/functions **are not passed automatically** into non-shell native children. Bash-specific function export mechanisms carry other risks and limits and are not a foundation for portability.

## 7. Do Not Confuse Current Shell with Login Shell

On Unix-like systems, `$SHELL` usually represents the login shell or user preference:

```sh
printf 'SHELL env: %s\n' "${SHELL-<unset>}"
```

Yet a script invoked with:

```sh
sh script.sh
```

is still processed by the invoked `sh`, even when `$SHELL` contains `/bin/zsh` or `/bin/bash`.

### Distinctions

- **User-configured shell:** a config value.
- **Actual shell processing code:** interpreter launched by the caller.
- **Shell mode:** interactive/login/noninteractive.
- **Shell version:** affects syntax and startup rules.
- **Resolved command:** could be an alias, function, builtin, or executable.

If Bash is needed, shebang and launcher must pick Bash explicitly; if portable sh is needed, code must match the target shell. Do not change the system default shell just to fix an IDE run configuration.

## 8. Three Bash Axes: Interactive, Login, and Invoked-as-sh

Bash has multiple startup modes. Do not treat "opening a terminal" and "running a script" as the same mode.

| Common Situation | Primary Startup Files | Remarks |
| --- | --- | --- |
| Bash **interactive login** | `/etc/profile` then the first file found among `~/.bash_profile`, `~/.bash_login`, `~/.profile` per Bash rules. | Each file may source additional logic. |
| Bash **interactive non-login** | `~/.bashrc` and, depending on system, `/etc/bash.bashrc` or equivalent config. | Common in integrated terminals. |
| Bash **noninteractive** running a script or `bash -c` | Does not read `~/.bashrc` by default; has `BASH_ENV` mechanism per Bash rules. | Startup behavior depends on invocation/environment. |
| Bash invoked as `sh` | Compatibility mode/different startup rules. | Do not treat default Bash as standard for every `/bin/sh`. |
| Bash over SSH/remote command | Special conditions regarding noninteractive remote shells. | Do not hard-assume; verify exact session and config. |

### Warning

Startup mechanisms have exceptions by OS, flags (`--noprofile`, `--norc`, `--login`), remote shell detection, and Bash version docs. The table is a starting point to **form hypotheses**, not a substitute for testing the exact failing invocation.

## 9. Determining Whether Current Bash Is Interactive

In Bash:

```bash
printf 'bash version: %s\n' "${BASH_VERSION-unknown}"
printf 'flags: %s\n' "$-"

case $- in
    *i*) printf 'interactive=yes\n' ;;
    *)   printf 'interactive=no\n' ;;
esac

if shopt -q login_shell; then
    printf 'login=yes\n'
else
    printf 'login=no\n'
fi
```

### Distinctions

- `$-` contains shell option flags; `i` indicates interactive in Bash and many POSIX shells.
- `shopt -q login_shell` is **Bash-specific**; do not copy it into POSIX sh, Zsh, CMD, or PowerShell.
- A noninteractive process can still be allocated a TTY, or interactive mode can have stdin that is not a real terminal depending on the launcher.
- `$0` and `$SHELL` are useful observations yet do not guarantee identity/version if arbitrarily set.

Do not use this script as a measurement of **IDE Run/Debug** environment if you only run it in an IDE terminal tab.

## 10. `.bashrc` Is Not Every Process's Global Configuration File

Suppose a user puts:

```sh
export JAVA_HOME="$HOME/.jdks/jdk-21"
export PATH="$JAVA_HOME/bin:$PATH"
```

in `~/.bashrc`. When opening interactive Bash, `java` works. Yet a GUI-launched IDE process or a service may **not run interactive Bash**, and therefore never reads those lines.

### Fix by Cause

- For IDE Run/Debug: configure JDK/interpreter/environment in the exact run configuration/project SDK.
- For services: configure environment/working directory in the service manager or application configuration.
- For interactive terminals: manage the right kind of shell startup.
- For CI: declare toolchains/environments in runner/job steps.
- For multi-environment systems: pin versions/toolchains and fail clearly if missing.

**Do not force a service to `source ~/.bashrc`** if the file contains aliases, prompts, interactive tools, or side effects never meant for automation.

## 11. Shell Startup Can Pollute stdout

Some profiles contain code like:

```sh
printf 'Welcome!\n'
stty sane
read -r confirmation
```

These may make sense in an interactive human terminal, yet break noninteractive scripts:

- Welcome lines corrupt a tool's JSON/protocol stdout.
- `stty` fails without a terminal.
- `read` can block or consume a child's stdin.
- Prompts containing ANSI sequences break CI parsers.
- A function altering `PATH` or `cd` shifts runtime expectations.

### Approach

Run interactive setup only in **confirmed** interactive sessions; avoid printing to stdout from startup files if the shell is used for toolchain automation. In POSIX shells, `case $- in *i*) ...;; esac` can guard when appropriate. Still, every startup file has its own semantics, and interactivity checks still require verification.

## 12. Zsh Reads Startup Files by Different Rules Than Bash

Common Zsh files:

| File | Primary Timing |
| --- | --- |
| `~/.zshenv` | Many Zsh invocations, including noninteractive; must be very lean and avoid output. |
| `~/.zprofile` | Login shell. |
| `~/.zshrc` | Interactive shell. |
| `~/.zlogin` | Login shell, after appropriate startup steps. |
| `~/.zlogout` | When a login shell exits per Zsh rules. |

These are not 1:1 renames of Bash files. Putting a critical service PATH in `.zshrc` still won't make a service see it if the service doesn't use Zsh.

### Fish Differs Too

Fish has its own configuration like `~/.config/fish/config.fish`, variable export syntax, and startup mechanism different from POSIX/Bash. A snippet like `export PATH=...` is not automatically valid Fish syntax.

**Do not guess the parser just because the machine runs macOS or Linux.**

## 13. POSIX `sh`, `dash`, `ash`, and Shell Scripts

A script with:

```sh
#!/bin/sh
```

must not rely on Bash arrays, `[[ ... ]]`, `source`, process substitution, or shell-specific startup files if targeting POSIX sh across multiple systems.

### IDE Scenario

- Integrated terminal runs Bash; you type `bash script.sh`: succeeds.
- Run configuration runs `sh script.sh`: parse error.
- Service runs the script via `ExecStart` with `/bin/sh` shebang: parse error.
- CI job default shell is `sh`: another error.

The solution is to **lock down the interpreter contract**, not add quotes to a command running under the wrong shell.

## 14. An IDE Does Not Have Just One "Environment"

An IDE can spawn many kinds of processes:

1. **IDE application process** — launched by desktop/launcher/terminal.
2. **Integrated terminal** — IDE spawns a shell per terminal profile.
3. **Run configuration** — IDE spawns an executable/interpreter directly or via its own launcher.
4. **Debug configuration** — has a debug adapter, wrapper, and separate variables.
5. **Task runner** — may use a different shell and `cwd` than Run/Debug.
6. **Build daemon** — may be long-lived and retain state/versions from an earlier time.
7. **Extensions/language servers** — managed by the IDE/plugin, not necessarily sharing PATH.
8. **Remote development/container sessions** — run in a different namespace and userland.

**"It works in the IDE" is not enough detail.** Specify **which feature and button**: Terminal, Run, Debug, Test, Task, Gradle, Maven, Extension, or Remote Container.

## 15. Integrated Terminal Does Not Represent Run/Debug

Suppose an IDE allows:

```text
Terminal panel:
  Shell: bash interactive
  PATH: /home/user/.local/bin:/usr/bin

Run:
  Interpreter: /usr/bin/python3
  Working directory: /project
  Environment: inherited from IDE process + run overrides
```

From the terminal, `python` may be the venv Python. Yet clicking Run may invoke `/usr/bin/python3` and lack dependencies.

### What to Compare

- Absolute path of the interpreter executable.
- Interpreter version/build.
- Working directory.
- Environment overrides.
- Arguments and quoting.
- `PYTHONPATH`/`sys.path` or module resolution.
- Selected project/package lock and venv.
- How the launcher creates child processes.

Do not run machine-wide `pip install` to paper over differences between two interpreters.

## 16. IDE Launched from Desktop Differs from IDE Launched from Shell

On Linux/macOS, an IDE opened from a desktop icon/Dock typically inherits the GUI session/launcher environment, **not from an interactive shell you open later**.

When launched from a terminal via its CLI, an IDE may inherit the terminal's environment **if a new process is actually created**. However, many applications use **single-instance** architecture: the CLI forwards the command to the already-running IDE without updating the old process's environment.

### Diagnosis

- When was the IDE started?
- Was an instance already running before PATH changed?
- Did the CLI just open a new window in the old instance or spawn a new process?
- Do settings/extensions override env?
- Do CWD and interpreter come from separate workspace/run configs?

**Do not conclude solely from opening a new IDE window.**

## 17. VS Code: Terminal, Task, and Debug Environments Are Separate Layers

In VS Code or similar tools, configuration groups include:

```text
terminal profile / default shell
terminal.integrated.env.<platform>
terminal.integrated.inheritEnv (if version supports)
tasks.json: shell/process task options, cwd, env
launch.json: debug configuration, env, cwd, program/interpreter
Extensions: language server / runtime discovery
```

### Key Points

- The integrated terminal can run an **interactive** shell and load profiles.
- A process task can spawn an executable directly, whereas a shell task goes through a shell.
- Debug adapters can choose the interpreter and inject environment.
- IDE variables like `${workspaceFolder}` are substituted by IDE rules, not Bash `$HOME`.
- Extensions can manage their own runtimes and PATH.
- `terminal.integrated.env` does not guarantee Run/Debug receives the same values.

Check the **documentation for your IDE/extension version** and measure in the exact failing launcher; do not expect one PATH setting to fix everything.

## 18. JetBrains and Other IDEs: Run Configurations Are Independent

IDEs such as IntelliJ IDEA, PyCharm, or WebStorm can have:

- Project SDK/interpreter.
- Run/Debug configuration environment.
- Per-configuration working directory.
- Build tool settings or external tool environment.
- Terminal shell path and shell integration settings.
- Remote/interpreter/container configurations.
- Long-lived background compilers or daemons.

### Common Error

Terminal uses `java` from a version manager while Run/Debug uses the selected Project SDK. **Both may be behaving accurately per their own configs**, just picking different versions.

Solution: pin runtime version in project/toolchain config, verify the command inside the exact Run/Debug process, and inspect existing daemons.

## 19. IDE Run/Debug: Four Questions to Answer

Before editing any config file:

1. **Which executable actually runs?** Absolute path, version, and architecture.
2. **Where does it start?** CWD, project root, source root, run directory.
3. **What does it receive?** Args, env overrides, config files, and secret providers.
4. **Under whom does it run?** User/account, permissions, sandbox/container/remote context.

An IDE screen may show an "Environment variables" field, yet **that describes only part of it**: launch adapters, plugins, `.env` loaders, language runtimes, or shell wrappers can continue altering the context afterward.

## 20. CWD Is an Independent Cause from PATH

A terminal at:

```text
/home/user/project
```

can run:

```sh
python3 scripts/check.py
```

and read `./config.yaml` relative to the terminal's `cwd`.

IDE Run might set `cwd` to `/home/user/project/scripts`, while a service might have a `cwd` outside the project altogether. With the exact same interpreter and PATH, the program can still fail with "file not found."

### Distinguish Two Paths

- **Script/module path**: where the executable/source resides.
- **Current working directory**: base for the process's relative paths.

Do not assume they are equal. In applications, determine config paths via appropriate APIs or explicitly configure working directory in the launcher/service.

## 21. `HOME`, `USERPROFILE`, Config Roots, and XDG

Applications can look up configs from:

- Unix `$HOME`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_CACHE_HOME`.
- Windows `%USERPROFILE%`, `%APPDATA%`, `%LOCALAPPDATA%`.
- Java `user.home`, Python `Path.home()`, runtime-specific paths.
- Directories passed via CLI arguments or app config.
- A container service account home differing from the terminal user.

### Consequence

The same executable can read **different config files** when home/config roots differ. A service running under a dedicated account should generally not rely on personal dotfiles.

Do not put all production application config in `~/.bashrc`; use deployment-managed config paths with appropriate access controls.

## 22. `PATH` Differs from Interpreter or Package Search Paths

Even after fixing `PATH`, Python can still hit import errors because packages live in a different environment.

| Concept | Role |
| --- | --- |
| `PATH` | Finds **executables** per process/OS/tool rules. |
| `PYTHONPATH`, `sys.path` | Python module import lookup, along with installation/site-packages. |
| `VIRTUAL_ENV` | Typically describes venv activation, not a mechanism for Python to auto-switch interpreters. |
| `JAVA_HOME` | Convention for many Java tools; the specific JVM may be picked by SDK/wrappers. |
| `NODE_PATH` | A specific Node module lookup mechanism, not replacing all `node_modules` rules. |
| `CLASSPATH`/classpath args | Java class resolution, separate from PATH. |
| `LD_LIBRARY_PATH`/platform loader config | Native library loading; carries specific security risks and policies. |

**"Command not found," "module not found," and "library load failed" are three distinct error classes.**

## 23. Python: Inspecting Interpreter and Package Context at the Failure Site

Run a **read-only** snippet inside the exact Run/Debug or service process under diagnosis:

```python
import os
import sys

print("python executable:", sys.executable)
print("python version:", sys.version.split()[0])
print("cwd:", os.getcwd())
print("sys.prefix:", sys.prefix)
print("base prefix:", sys.base_prefix)
print("sys.path entries:", len(sys.path))
print("PATH configured:", bool(os.environ.get("PATH")))
```

### No Need to Dump Environment

- `sys.executable` shows the process's Python executable.
- `sys.prefix != sys.base_prefix` is often useful for recognizing a venv.
- `sys.path` can depend on launcher, `-m`, `cwd`, and site customization; print only the entry count in general logs and inspect specifics in protected environments.
- An interpreter of the right version can still lack packages.
- A right PATH does not prove Python is using the right packages.

To diagnose a specific package, use `importlib.util.find_spec()` or metadata APIs inside the **failing interpreter itself**, rather than running `pip` with a different Python.

## 24. `pip` and `python -m pip` Can Differ

In a terminal:

```sh
python3 -m pip --version
```

binds `pip` to the chosen `python3`. Invoking `pip` directly can pick an executable from another venv or installation.

### When the IDE Reports a Missing Package

1. Identify `sys.executable` of IDE Run/Debug.
2. Check the package inside that exact interpreter.
3. Cross-check project lockfile/dependency management and venv.
4. Do not install packages system-wide just to make the error disappear.
5. If the IDE uses a remote/container interpreter, install/test dependencies inside **that environment** per project workflow.
6. Re-run the exact Run/Debug action rather than just checking a new terminal.

**Python interpreter identity matters more than a `pip list` line of unknown origin.**

## 25. Venv, Conda, and Version Managers Vary per Process

Tools like venv, Conda, pyenv, asdf, mise, nvm, Volta, and SDKMAN! have their own toolchain-management mechanisms. Some edit `PATH` in the shell, some use shims, and some configure executables or project files directly.

### Common Scenario

```text
Terminal startup:
  nvm hook -> node v22
IDE Run:
  fixed node path -> node v20
Service:
  minimal PATH -> node missing
```

Typing `node --version` in a terminal **does not prove** which version Run/Service selects.

### Diagnose in Order

1. Measure executable path/version inside the exact child process.
2. Measure PATH **logged in redacted form if permitted**.
3. Locate where shim/version-manager initialization happens.
4. Compare with project-level toolchain declarations.
5. Pin the interpreter/runtime or configure environment in the official launcher.
6. Check whether long-lived processes are holding an old version.
7. Test via the exact failing launch path.

Do not "fix" by sourcing a user's profile in every process if that profile contains interactive setup and code with side effects.

## 26. Node.js: Runtime and Package Resolution

Inside the failing Node process itself:

```javascript
const process = require("node:process");

console.log({
  executable: process.execPath,
  nodeVersion: process.version,
  cwd: process.cwd(),
  platform: process.platform,
  pathConfigured: Boolean(process.env.PATH)
});
```

### Analysis

- `process.execPath` identifies the running Node binary.
- `process.version` is the runtime version, distinct from the package manager version.
- `process.cwd()` affects relative file reads and certain workflows.
- Node module resolution does not rely only on PATH; `node_modules`, package exports, ESM/CJS, working trees, and bundlers can all affect it.
- Package scripts can prepend `node_modules/.bin` to PATH **for subprocesses**, unlike regular terminals.
- Tools invoked via npm/pnpm/yarn scripts run in an environment adjusted by the package manager.

Do not conclude "Node is installed" from `node -v` in a terminal when the real failure happens in a debug adapter or another child process.

## 27. Java, Gradle, Maven, and Long-Running Daemons

Java workflows can select a JDK via:

- `JAVA_HOME`/PATH.
- Project SDK in the IDE.
- Build tool configuration.
- Toolchains managed by Gradle/Maven or wrappers.
- The IDE's bundled runtime.
- A previously started Gradle daemon/build server.

### A Seemingly Paradoxical Result

```text
Terminal: java -version -> JDK 21
IDE:      project SDK -> JDK 17
Build:    Gradle toolchain -> compiler JDK differs from daemon runtime
```

**The compiler/toolchain JDK does not necessarily match the JDK running the IDE or Gradle daemon.**

### When Diagnosing

Read official toolchain config, identify which JVM runs the failing process, inspect build/daemon logs, and test using the exact build launcher. If a daemon restart is needed, follow policy and never stop production jobs yourself; gather version/status evidence first.

## 28. Shell Startup and Wrapper Scripts Can Swap Executables

A `run.sh` script might contain:

```sh
#!/bin/sh

cd /opt/myapp || exit 1
exec /opt/myapp/bin/app --config /opt/myapp/config.json
```

The good thing is it specifies **cwd and executable explicitly**. Yet requirements remain:

- `/opt/myapp` actually exists and is accessible.
- Executable has the right version/architecture.
- Config file has right permissions and format.
- Shell syntax is compatible with `/bin/sh`.
- Args are never concatenated into a string to `eval`.
- Environment/secrets are supplied by the service/launcher per policy.

**Wrappers standardize the contract**, not serve as a catch-all place to source every operator profile.

## 29. Linux `systemd`: Services Are Not Login Terminals

A system service managed by `systemd` **does not normally run through interactive Bash** just because an admin SSH'd into the machine with Bash.

Commonly relevant settings:

```ini
[Service]
User=appuser
WorkingDirectory=/opt/myapp
Environment=APP_MODE=production
ExecStart=/opt/myapp/bin/app
```

**This is an illustrative unit example, not a request to create/edit units.**

### `systemd` Decisions

- Executable and arguments follow `systemd`'s `ExecStart=` semantics; **not arbitrary shell sourcing**.
- Identity comes from `User=`/`Group=` and sandbox settings.
- Working directory comes from `WorkingDirectory=` if configured.
- Environment comes from the manager/unit, via mechanisms like `Environment=`/`EnvironmentFile=` per policy.
- An SSH terminal's `PATH` is not automatically inherited by the service.
- Unit isolation can restrict filesystem/network/capabilities.
- Service start time may precede the operator's login session.

Do not edit `.bashrc` expecting a service to automatically pick up a version manager.

## 30. `ExecStart=` Is Not Automatically `bash -c`

A common mistake when writing units:

```ini
ExecStart=python app.py > output.log 2>&1
```

In a service unit, `ExecStart=` syntax is not simply a command parsed by an interactive shell. Shell redirections, pipelines, variables, and quoting must follow **`systemd` exec syntax**, which differs from Bash.

### How to Resolve

- Specify an explicit executable and use the service manager's logging mechanism when appropriate.
- If shell logic is genuinely needed, use a trusted script with an explicit shebang or invoke a shell deliberately.
- Never interpolate arbitrary data into `sh -c`.
- Never expect aliases/functions from `.bashrc`.
- If a binary is resolved via search path, know the exact `systemd` version/manager environment; use absolute executable paths for control.
- Inspect the exact active unit, not just a file you recently edited.

**A valid unit does not necessarily look like a copy-pasted terminal command.**

## 31. `WorkingDirectory=`: Resolving Relative Paths at the Source

If a service app opens:

```text
./config/settings.json
```

it needs to know **which cwd**. In a terminal, the operator may be at project root; a service has a different `cwd` unless explicitly set.

### Sound Practices

- Set `WorkingDirectory=` per deployment contract.
- Or use an absolute config path passed via command args/config.
- Ensure the service account has permissions to enter the directory and read the file.
- Avoid `cd` inside a shell startup file the service never reads.
- Do not assume the executable's directory is `cwd`.
- If the service is sandboxed/chrooted/namespaced, check actual path mappings.

In many service managers, `cwd` is not the project root unless you configure it or the app sets it itself.

## 32. `Environment=` and `EnvironmentFile=`: Configure for the Right Manager

`systemd` supports multiple ways to assign service environment, illustrated below:

```ini
[Service]
Environment=APP_MODE=production
EnvironmentFile=/etc/myapp/runtime.env
ExecStart=/opt/myapp/bin/app
```

### Key Facts

- An `EnvironmentFile=` **does not automatically support full Bash syntax**; do not source it directly from a shell expecting identical parsing.
- Unit config and service manager environments have their own precedence/escaping/variable rules per `systemd.exec`.
- A service may receive additional environment from the manager, unit drop-ins, or deployment tools.
- Secrets in unit properties/environments can leak via interfaces/logs/process inspection; **environment variables should not hold every kind of sensitive credential**.
- For secrets, prefer organization-approved credential/secret mechanisms, such as `systemd` credentials on supported targets.
- Verify the **process's effective values** with minimal diagnostic logs, without dumping all variables.

Do not modify `/etc` or production units in this lesson's labs.

## 33. Updating a Unit Does Not Update Old Processes

A service configuration change workflow may require:

1. Updating the unit/drop-in or deployment config per approved change.
2. Ensuring the manager reloads unit definitions when needed (typically `daemon-reload` in `systemd`).
3. Starting/restarting/recreating the right service per plan to get a **new process**.
4. Verifying the new process receives the right environment and executable.
5. Checking logs, health, and postconditions.

### What Not to Do

- Edit `Environment=` and conclude the running process already updated itself.
- Run `systemctl restart` in production just to "see if it still fails" without authorization, plan, and rollback.
- Treat `daemon-reload` as equivalent to restarting a running service.
- Ignore unit drop-ins and generated units.
- Edit an operator profile instead of the unit config.

**The process environment snapshot explains why changing settings does not immediately show up in a running service.**

## 34. System Units and `systemd --user` Are Two Different Contexts

`systemd` can manage **system services** and **user services**. These managers have different lifecycles, permissions, and environments.

A user service does not automatically inherit every shell variable from a newly opened terminal, even under the same user account.

### Questions to Establish

- Does the unit belong to the **system manager or user manager**?
- When did the user manager start, and where did it get its environment?
- Is session login/DBus environment forwarding configured?
- Where do `PATH`, `HOME`, `XDG_RUNTIME_DIR`, and working directory come from?
- Is the unit running under linger/other session conditions?
- Are manager sandboxes/restrictions blocking resources?

Do not run a blanket "import environment" command into the user manager just to fix one variable without assessing secret exposure and impact on other user services.

## 35. Reading Service Status Without Altering Configuration

On Linux machines you are authorized to administer, **read-only** inspection commands include:

```sh
systemctl status --no-pager myapp.service
systemctl cat myapp.service
systemctl show myapp.service -p User -p Group -p WorkingDirectory -p ExecStart
```

### Limitations

- `myapp.service` is a placeholder, not a verified service on your machine.
- Viewing permissions depend on host/policy.
- `systemctl cat` reflects unit files/drop-ins; some effective properties also depend on manager/runtime.
- `systemctl show` does not prove the full process environment and can reveal sensitive data if queried too broadly.
- For `systemctl --user`, target the right user manager and session.
- Parameters like `-p Environment` or dumping entire units can contain secrets—avoid pasting them directly into tickets/chat.
- These commands **do not restart**, yet must not be used on hosts without permission.

If you lack access/a real host, analyzing the sample configs in this lesson is sufficient.

## 36. `journalctl` Is Useful, Yet Logs Are Not Full Env Proof

An observation command on authorized machines:

```sh
journalctl -u myapp.service --since '30 minutes ago' --no-pager
```

Can help spot:

- Missing executables.
- Permission denied.
- Invalid working directory.
- Missing environment/config.
- Service exit status and restart loops.
- Port conflicts or network issues.

### Caution

- Logs can contain secrets, paths, and sensitive stack traces.
- "Command not found" may come from a wrapper script, not `systemd` directly.
- The service failure timestamp might be **before** you changed the config.
- During a restart loop, multiple processes may have had different environments.
- A single error line does not prove the root cause.

Correlating **timestamp, process ID, unit version, and deployment revision** prevents comparing environments from different runs by mistake.

## 37. macOS: GUI Apps and Login Shells Go Through Two Startup Systems

On macOS, apps launched from the Dock/Finder are typically created in the GUI/login-session environment via launch services/`launchd`, **not a shell running `.zprofile` or `.zshrc`**.

A macOS terminal may launch login/interactive Zsh per terminal app config; then `path_helper`, `.zprofile`, and `.zshrc` can modify PATH.

### Symptom

```text
Terminal:
  /opt/homebrew/bin:/usr/bin:...
IDE from Dock:
  environment provided by GUI launcher, may differ
```

If IDE Run cannot find `python3`, `java`, `node`, or a Homebrew-installed tool, check the executable/run config and GUI launch context. Do not immediately edit every profile file.

### Do Not Over-Infer

Terminal apps, IDE versions, and shell environment loading mechanisms vary; **measure inside the failing process** and check current product docs.

## 38. `launchd` and Environment Should Not Be Modified Arbitrarily

macOS has `LaunchAgents` and `LaunchDaemons` with distinct contexts and policies. A job run by `launchd` may not receive shell login dotfiles.

### Must Distinguish

- User GUI apps.
- LaunchAgents tied to user/session.
- System-wide LaunchDaemons.
- Operator's terminal shell.
- Child processes spawned by an app itself.

`launchctl` has commands for working with manager/environment, yet **do not run `launchctl setenv` broadly just to fix one app** without understanding scope, active sessions, and security impact.

The sustainable approach is configuring environment/executables in the **official job definition/launcher**, verifying account, `cwd`, and secrets, and re-running via an authorized change process.

## 39. Windows Environment: `Process`, `User`, `Machine`

Windows has environment config sources at different scopes:

| Scope | Common Meaning | What Not to Infer |
| --- | --- | --- |
| **Process** | Environment block of the current process. | Not persistent for all future processes. |
| **User** | Persistent per-user configuration via Windows mechanism. | Does not immediately update already-running processes. |
| **Machine** | Persistent machine-level configuration, usually requiring admin rights. | Does not automatically make all current services see it immediately. |

In PowerShell:

```powershell
$env:APP_MODE
[Environment]::GetEnvironmentVariable('APP_MODE', 'Process')
[Environment]::GetEnvironmentVariable('APP_MODE', 'User')
[Environment]::GetEnvironmentVariable('APP_MODE', 'Machine')
```

### Warning

Use the commands above only for **non-sensitive variable names**. User/Machine values can hold internal data; never dump the entire registry environment into a ticket. Process env can also be overridden by launchers or applications per session.

## 40. PowerShell `$env:` Modifies Only the Current Process

A harmless example:

```powershell
$env:LAB_PROFILE = 'from-this-process'
Write-Output $env:LAB_PROFILE
```

This value can be inherited by child processes created with default APIs, yet:

- Does not change User/Machine persistent environment.
- Does not update IDEs/services running in other processes.
- Child launchers may override/filter environment.
- If a PS profile ran in a **different** PowerShell, it does not update the current PowerShell.
- Services usually run under a different identity.

**Editing `$env:PATH` in a terminal changes only that terminal session/its children**, not all of Windows.

## 41. `setx` Is Not a Command to Update the Current Process

On Windows, `setx` typically writes persistent environment settings for processes **started afterward**, without modifying the current shell's environment block.

### Risks

- Users think PATH changed immediately in the current terminal.
- It can overwrite/truncate User/Machine values unexpectedly.
- Variable expansion and length limits differ across tool versions.
- Long or complex PATHs can break if mishandled.
- Previously opened services/IDEs retain their old environments.
- A service account has its own environment unrelated to the user who ran `setx`.

**Do not use `setx PATH ...` as a diagnostic lab.** Inspect scopes and edit managed config sources only when truly needed.

## 42. Windows IDE Opened from Explorer and Stale PATH

An example:

```text
08:00 Explorer/IDE started with PATH old
09:00 User changes PATH in Settings
09:05 Existing IDE Run still uses old inherited PATH
09:10 New terminal may have newer environment
```

This is a plausible model, not a guarantee that every Windows session or launcher updates identically. Notifications, Explorer environment refreshes, and app lifecycles all matter.

### How to Confirm

- Measure PATH/executable **inside the IDE's Run process**.
- Check whether the IDE existed prior to the change.
- Is a single-instance process being reused?
- Does the Run configuration override PATH?
- Is a project interpreter pinned?
- When deciding to restart the IDE per policy, re-test in a **genuinely new** instance.

Do not infer from a newly opened IDE window that a fresh app process was created.

## 43. Windows Services: Dedicated Account and Launch Context

The Windows Service Control Manager starts services per service config, often under identities such as `LocalSystem`, `NetworkService`, or a dedicated service account depending on design.

### Common Differences

- Account is not an interactive user.
- User profile/home/config files differ.
- PATH and environment differ.
- Working directory may not be the `.exe` directory (some programs end up in `System32`; do not assume an absolute universal default).
- Network drives mapped in a desktop session may not exist in the service session.
- Credential access and filesystem ACLs differ.
- UI/interactive prompts may be blocked.
- Binary architecture and DLL search may differ.

**Editing the logged-in user's User PATH does not prove a Windows service receives that PATH.**

## 44. Windows Task Scheduler: `Start in`, Identity, and Session

A Scheduled Task has parameters such as:

```text
Program/script
Add arguments
Start in (optional)
Run as account / logon conditions
Triggers
Conditions
Settings / retries
```

### Common Bugs

- Empty `Start in`: script reads `.\config.json` from an unexpected `cwd`.
- Task runs under another account, lacking file or network permissions.
- Task runs while the user is not logged in, lacking an interactive desktop/TTY.
- Environment from a user terminal is not inherited.
- Executable specified via PATH, yet task does not see that PATH.
- Arguments with spaces/quotes parsed differently by the launcher.
- Script returns status `0` despite child failure due to batch/PowerShell wrapper.

### Remediation

Use absolute paths, explicitly set working directory, account, and env on the task/launcher itself, and test safely in the exact Scheduled Task context. Do not depend on desktop-only mapped drives if the service context lacks them.

## 45. PowerShell Profiles: Not a Startup File for Every Executable

PowerShell has multiple profile paths, inspectable via:

```powershell
$PROFILE
$PROFILE | Get-Member -MemberType NoteProperty
```

Profiles distinguish current user/all users and current host/all hosts per PowerShell edition and host.

### Do Not Assume

- A `pwsh` invoked with `-NoProfile` reads profiles.
- A native process spawned directly by an IDE reads PowerShell profiles.
- Windows PowerShell 5.1 and PowerShell 7+ share the same profile files.
- Terminal host and VS Code PowerShell host profiles match.
- A noninteractive script inherits aliases/functions just because a profile ran in an earlier terminal.

Measure the exact **host, edition, flags, and launcher**. Profiles can run arbitrary code; never source an untrusted profile to patch a service environment.

## 46. CMD `AutoRun`, `%VAR%`, and `setlocal`

CMD can run registry `AutoRun` settings when started in eligible ways; `cmd /d` disables AutoRun processing per CMD contract.

### Consequences

- An interactive CMD has an environment modified by AutoRun.
- A batch file called by an app via CMD with different flags may miss those changes.
- `%PATH%` expands in local CMD before child executables launch.
- `setlocal`/`endlocal` bounds environment changes inside batch scope.
- `call` can trigger an extra parse/expansion pass.
- `where.exe` is a PATH search utility, whereas `where` in PowerShell may be an alias for `Where-Object`.

Do not build dynamic raw CMD strings to "fix" paths with quotes/ampersands. Use direct process APIs or launchers with separated arguments whenever possible.

## 47. Docker: Host Terminal Is Not Container Environment

A Docker container has:

- Environment from image and container-creation configuration.
- Its own `WORKDIR`/entrypoint/command.
- UID/GID or Windows container identity.
- Volumes/mounts and filesystem namespace.
- Image-specific PATH/binaries/installed tools.
- Networking/certificates/timezone settings distinct from the host.
- Runtime overrides from Compose/orchestrator.

### Example of Confusion

```text
Host:
  NODE_ENV=development
  node installed via nvm

Container:
  image node:... with own PATH
  NODE_ENV only present if passed through intended mechanism
```

Setting `NODE_ENV` in the host shell does not guarantee a running container sees it, especially if the container was not recreated. **Probes must run inside the container process**, checking the exact Docker/Compose config version.

## 48. Docker Compose `.env` Differs from `env_file` and `environment`

In Compose workflows, `.env` typically participates in **variable interpolation of the Compose configuration**, whereas `env_file`/`environment` relate to container environment per Compose rules and precedence.

### Key Points to Remember

- Having `.env` next to the compose file does not mean every variable automatically enters the app process.
- Values can be overridden by Compose/service/CLI/environment.
- Editing `.env` does not update an already-running container's environment.
- Container entrypoints/wrappers can add/modify env themselves.
- Secrets must never be printed raw to debug logs.
- If env changes require redeployment, apply changes per policy and verify the new process.

**Do not `source` a Compose `.env` as Bash `source`** and assume the two parsers match; syntax, quoting, and interpolation rules differ.

## 49. Kubernetes: Pod Environment Is a Configured Initialization

In Kubernetes, container processes can receive env from Pod specs, ConfigMap/Secret references, or other mechanisms, depending on setup.

### Key Differences

- `env`/`envFrom` are evaluated when the Pod/container is created per platform rules.
- Updating a ConfigMap/Secret does not automatically update all environment variables of already-running containers.
- Mounted configuration files may update differently from env vars, with eventual timing/limits.
- `command`/`args`, `workingDir`, `serviceAccount`, and `securityContext` define context.
- `kubectl exec` spawns a new process in the container and does not prove the full runtime state of PID 1.
- A shell may not even be installed in the image.
- Pod lifecycle and rollouts must be checked on the right deployment controller/version.

Use app-designed health/probes and check deployment metadata; do not dump all Pod secrets in tickets.

## 50. SSH Interactive Login Differs from Remote Command

Example:

```sh
ssh lab-host
```

versus:

```sh
ssh lab-host 'command'
```

can use different shell startup modes, environments, TTYs, and command parsers.

### Scenario

- Log in interactively over SSH and `which python` finds a version from profile.
- Run `ssh lab-host 'python --version'` and get command not found.
- Noninteractive remote commands do not load the same profile or PATH.
- The SSH server may have environment-forwarding/forced-command policies.
- The remote account has its own working directory and permissions.

**Do not arbitrarily copy local PATH into remote command strings.** Diagnose shell/identity/context in the actual remote invocation, or configure the remote app/service per policy.

## 51. CI Runners: Job Shell Is Not Necessarily Your Terminal

A CI pipeline may:

- Invoke Bash with `--noprofile --norc` or `/bin/sh` per image/runner.
- Run steps in separate processes, containers, or sessions.
- Add tool caches and setup actions to PATH per step.
- Have a working directory different from a developer's terminal.
- Inject environment/secrets via the CI engine rather than `.bashrc`.
- Run under a service account with restricted permissions.
- Lack a terminal/interactive prompt.
- Have a build daemon or cache from an earlier execution.

### Scenario

Step 1:

```sh
export APP_MODE=test
```

Step 2 in a **separate process**:

```sh
printf '%s\n' "${APP_MODE-<unset>}"
```

There is no guarantee the variable carries over to Step 2 unless the runner has an official state-passing mechanism. Different CI systems define distinct scopes and file/output contracts.

**Right fix:** configure job/step environment and toolchains via supported CI features, without sourcing profiles or writing secrets to stdout.

## 52. Remote IDEs, WSL, and Development Containers

An IDE on Windows may run its extension server or debugger on Linux inside WSL, an SSH host, or a dev container:

```text
IDE UI on host
    └── Remote extension server in container
         ├── terminal shell
         ├── language server
         ├── debugger
         └── background tools
```

Remote processes use a different filesystem, PATH, working directory, and user than the UI host. A path `C:\Users\...` does not automatically become `/workspace/...`; volume mappings must be defined.

### Ask Before Fixing

- Does the real process run on the host, container, or SSH server?
- In which namespace was the interpreter selected?
- Where is the project/config mounted?
- Are read permissions right for the remote account?
- Do IDE terminal and Run share the same remote extension process?
- Is a single-instance extension server/daemon holding an old environment?

**Do not edit the host's `.bashrc` when the real error lives inside the container.**

## 53. Command Lookup and Multiple Executable Versions

Bash/POSIX shell:

```sh
command -v python3
command -v node
```

Bash can inspect multiple candidates:

```bash
type -a python3
type -a node
```

PowerShell:

```powershell
Get-Command python -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source
```

### Limitations

- `command -v` can return an alias/function/builtin, not just a binary.
- `type -a` is Bash-specific, not a portable `sh` requirement.
- `Get-Command` has PowerShell-specific precedence and scopes.
- In PowerShell, `where` can be an alias for `Where-Object`; `where.exe` is a different tool.
- Multiple versions existing is not necessarily a bug; **which exact executable process B picks** is what matters.
- A resolved path does not prove the binary is trustworthy or runnable.

Do not delete other tools/versions merely because duplicate names appear.

## 54. Capturing a Minimal "Fingerprint"

| Field to Measure | Purpose | How to Report |
| --- | --- | --- |
| Process role, PID, timestamp | Tie logs to the exact run. | Per policy. |
| Launcher/parent type | Trace inheritance source. | Do not print raw command args containing secrets. |
| Runtime executable | Spot wrong binary selection. | Redact path if sensitive. |
| Runtime version | Spot toolchain drift. | Version or build ID. |
| Working directory | Explain relative paths. | Redact project path when needed. |
| Identity class | Distinguish user/service accounts. | Do not publish raw user IDs publicly. |
| PATH resolution | Explain command lookup. | Report only selected tool, do not dump PATH. |
| Relevant env keys | Distinguish set/unset. | Redact values. |
| TTY/stdin | Explain prompt/interactive failures. | Boolean. |
| Exit status + error class | Classify root cause. | Keep scrubbed info. |
| Container/host/deployment | Identify namespace/version. | Shortened ID. |

**Avoid dumping full `env`, `printenv`, `set`, `ps eww`, or `Get-ChildItem Env:` into issues.** They can expose tokens, credentials, database URLs, and private paths.

## 55. Read-Only POSIX `sh` Probe Without Leaking Env Values

When run inside the exact failing launcher:

```sh
#!/bin/sh

printf 'shell flags: <%s>\n' "$-"
printf 'cwd available: '

if pwd >/dev/null 2>&1; then
    printf 'yes\n'
else
    printf 'no\n'
fi

if [ "${HOME+x}" = x ]; then
    printf 'HOME defined: yes\n'
else
    printf 'HOME defined: no\n'
fi

for tool in python3 java node; do
    if command -v "$tool" >/dev/null 2>&1; then
        printf '%s resolves: yes\n' "$tool"
    else
        printf '%s resolves: no\n' "$tool"
    fi
done
```

### Proper Usage

- Measures the **process running the probe**, not inferring another process's environment.
- `command -v` does not verify version, executable integrity, or permissions.
- `HOME` defined does not guarantee the directory actually exists.
- Commands match the POSIX shell dialect in the target.
- If the exact interpreter is needed, log it from the **application** or spawned child.
- Do not modify config or services to run probes without permission.

## 56. Limited-Disclosure PowerShell Probe

Run inside the exact PowerShell session under diagnosis:

```powershell
$python = Get-Command python -ErrorAction SilentlyContinue

[pscustomobject]@{
    PID             = $PID
    PSVersion       = $PSVersionTable.PSVersion.ToString()
    PSEdition       = $PSVersionTable.PSEdition
    PythonFound     = $null -ne $python
    JavaHomeDefined = -not [string]::IsNullOrEmpty($env:JAVA_HOME)
    PathDefined     = -not [string]::IsNullOrEmpty($env:PATH)
}
```

### Limitations

- Measures PowerShell, **not** a native process spawned directly by an IDE.
- `$PID` does not by itself identify the parent process.
- Defined variable does not prove the path is valid.
- Host profile, edition, modules, and policies can differ.
- Do not print raw `JAVA_HOME`/`PATH`/credential variables to public logs.

If the Run process is Python/Node, using runtime APIs inside that process is more direct.

## 57. Comparing A and B by Hypothesis

Let **A = succeeding terminal**, **B = failing IDE Run or service**:

1. Record timestamp and deployment revision.
2. Identify exact entrypoint/launcher of A and B.
3. Compare interpreter path/version.
4. Compare `cwd` and how relative configs resolve.
5. Compare 2–3 genuinely relevant env keys, reporting only set/unset if sensitive.
6. Compare user/permissions and sandbox/container identity.
7. Compare stdin/TTY if the tool expects interactive input.
8. Compare exit code, stderr error class, and structured output.
9. Propose **one** change at the right config source.
10. Rerun **B**, not just A; collect regression verification evidence.

If A's PATH is longer than B's, **you cannot yet conclude** PATH is the root cause; executable selection or permissions must still be checked.

## 58. Secrets in Environment and Logs

Potentially sensitive variable groups:

```text
TOKEN / SECRET / PASSWORD / *_KEY
AWS-related, Azure-related, cloud service credentials
HTTP_PROXY, HTTPS_PROXY (may contain account in URL)
DATABASE_URL / REDIS_URL
SSH_AUTH_SOCK / credential helper configuration
CI provider tokens and service-specific credentials
```

These are examples only, not an exhaustive list of secret names.

### Safe Reporting

```text
DATABASE_URL: set (redacted)
HTTP_PROXY: set/unset
APP_CONFIG_PATH: set, resolved in approved workspace
JAVA_HOME: set; executable selection checked separately
```

If the terminal has the secret yet the service lacks it, the fix is the **secret provider/identity for the service** per policy. Never copy secrets from a terminal into `.bashrc`, unit files, committed Run configurations, or chat logs.

## 59. Classifying Errors by Layer

| Symptom | Candidate Layer | What to Measure in B |
| --- | --- | --- |
| `command not found` | PATH/executable/launcher. | Resolved executable and shell. |
| `No such file or directory` | `cwd`, shebang interpreter, loader, path. | Absolute path and dependencies. |
| `ModuleNotFoundError` | Python version/venv/imports. | `sys.executable`, `sys.prefix`, package metadata. |
| `ClassNotFoundException` | Java classpath/artifact. | Actual JVM and classpath. |
| `UnsupportedClassVersionError` | Java class/runtime mismatch. | JVM version and target bytecode. |
| `ERR_MODULE_NOT_FOUND` | Node resolution/project layout. | `process.execPath`, `cwd`, dependencies. |
| `Permission denied` | Identity/ACL/sandbox. | Account, path permissions, mounts. |
| `Connection refused` | Network/server endpoint. | Actual address and namespace. |
| `certificate verify failed` | Trust store/CA/proxy/time. | B's runtime TLS setup. |
| `not a TTY` | Noninteractive stdin. | TTY/input contract. |
| Config file missing | Relative path/`cwd`/config selection. | Resolved config path. |
| Fails only under different login | Shell profiles/session lifecycle. | Shell mode + parent chain. |
| Stops failing after IDE restart | Process snapshot/daemon cache. | Creation time and instance identity. |
| Fails only in container | Image/userland/mounts. | Probe inside container. |

A single stderr line does not prove root cause. Compare against actual launcher, environment, and timestamp.

## 60. Executable Not Found Differs from Cannot Execute

In many POSIX shells, status `127` is typically tied to command not found, whereas `126` typically means the command was found yet cannot be executed. Wrappers/runtimes/Windows have different codes; do not treat numbers as standalone proof.

### Check Next

- Does the exe path really exist?
- Are architecture/loader/shared libraries right?
- Does the script's shebang interpreter exist?
- Are there execute permissions/sandbox restrictions on the path?
- Does PATH point to a broken symlink?
- Is the mount `noexec`?
- Did the caller pass bad args?

An existing script pointing to a missing interpreter can also be reported like "file not found."

## 61. Identity and Filesystem Permissions

A developer terminal can access home, projects, SSH agents, network mounts, and credentials. Service accounts typically have tighter permissions.

**Check the right process:**

- UID/GID or Windows account/token and privileges.
- Read/execute permissions on config and parent directories.
- Working directory exists and is accessible.
- Certificate store/secret provider per identity.
- Network shares, mounts, and sandboxes.
- Quotas, read-only filesystems, `noexec` flags.

**Never use `sudo`, `chmod 777`, ACL edits, or admin tokens** just to make tests pass. Missing permissions must be fixed in deployment authorization, not by disabling protections.

## 62. TTY, stdin, stdout, and Prompts

A terminal can have a TTY and an interactive human. Services/CI/IDE Run usually do not:

- Stdin is closed or receives EOF.
- No TTY for `stty`, password prompts, or text UIs.
- Different buffering when stdout is a pipe/log.
- ANSI escape sequences breaking parsers.
- Parent process expecting clean JSON on stdout.
- CLI waiting on confirmation causing a timeout.
- stdout/stderr redirected or merged differently.

Harmless POSIX test:

```sh
if [ -t 0 ]; then
    printf 'stdin is a terminal\n'
else
    printf 'stdin is not a terminal\n'
fi
```

**Fix:** use noninteractive mode, explicit inputs/timeouts, structured output, and policy-compliant credentials. Never fake a TTY to bypass authentication requirements.

## 63. Locale, Encoding, and Timezone

Important keys and settings:

```text
LANG
LC_ALL
LC_CTYPE
TZ
application locale / encoding
filesystem encoding and normalization
```

An app can behave differently due to:

- Regex/collation/sorting under a different locale.
- Parsing times in a different timezone.
- UTF-8 text mis-decoded by a debug adapter.
- Script writing filenames with Unicode under different filesystem semantics.
- Java/Python/Node applying separate default encodings.
- `LC_ALL=C` skewing multilingual business text processing.

Set a fixed locale **per business requirement** and test a known input fixture; do not force `LC_ALL=C` everywhere just to make symptoms vanish.

## 64. Proxy, TLS, and Credentials

Terminal API calls succeeding while services fail can stem from:

- Proxy-related environment variables set/unset.
- Different TLS CA/trust stores per runtime.
- SSH agent/credential helper absent in service session.
- VPN/proxy active only in desktop session.
- Different container DNS/network namespace.
- System clock/certificate validity.
- Endpoint URL loaded from a different config.
- Firewall/sandbox or identity restrictions.

`curl` succeeding in a terminal does not prove a Java HTTP client or container service uses the same proxy/trust store.

**Never disable TLS verification or SSH host-key checking** to work around a misconfigured environment. Find the exact trust/credential source in B.

## 65. A `.env` File Does Not Automatically Become Process Environment

A `project/.env` file only takes effect when a launcher/framework/app:

- Reads it per configuration.
- Parses the right dialect/escaping.
- Injects values into the process.
- Applies precedence against existing environment.

### Pitfalls

- Run `cwd` differs, looking for `.env` elsewhere.
- Production mode does not load `.env`.
- Compose `.env` serves interpolation per its own rules, not meaning full container env.
- Values overridden per policy.
- File edited, yet old process does not reload.
- File containing secrets printed to logs.

**Never `source` an untrusted `.env`**; sourcing executes the file as shell code.

## 66. Long-Lived Processes Can Hold Stale State

An IDE, build daemon, language server, or service may have started before the operator updated PATH/config.

```text
14:00 IDE started -> PATH=old
14:30 operator updates profile
14:35 new terminal -> PATH=new
14:40 existing IDE -> PATH=old
```

Beyond environment, processes can cache imported modules, class loaders, DNS, connections, credentials, or config objects.

**Restarting can clear an old snapshot, yet does not prove you fixed the right source of truth.** Before restarting a production service, get permission, impact assessment, and a rollback plan.

## 67. Measure Process Lifecycle, Not Just Env

Fields distinguishing "stale environment" from "stale app state":

- Process start time/PID.
- Parent/launcher identity.
- Executable build hash/version.
- Deployment revision.
- Config load timestamp.
- Toolchain cache/daemon creation.
- Credential expiration/refresh.
- Open files/mount namespace.
- Runtime current `cwd` if the app changed it.

Be careful with process introspection: command lines/environments of other processes can contain secrets. Never collect broader data than needed, and never inspect processes without authorization.

## 68. Minimal Reproduction at the Right Entrypoint

Do not edit global configuration first. Start with a **read-only** test:

```text
runtime executable/version
cwd, user identity class
one relevant env key: set/unset
one expected executable: resolvable yes/no
one nonsecret config fixture: readable yes/no
exit code + error category
```

Run through terminal A, IDE Run B, and service/test runner C per permissions and deployment process. Compare outputs at the same revision/timestamp, change **one condition**, and rerun B.

If the service needs diagnostic logging code, deploy via change process and clean up debug output after investigation. Do not modify production or open unauthorized remote sessions just to prove a hypothesis.

## 69. Right Place to Fix by Root Cause Category

| Confirmed Root Cause | Fix At | Do Not Blindly Edit |
| --- | --- | --- |
| IDE picks wrong Python. | Project interpreter/Run config. | Global system Python/PATH. |
| IDE Terminal differs from Debug. | Debug adapter/launch env. | Terminal profile alone. |
| Service lacks Java path. | Service manager/toolchain config. | Operator's `.bashrc`. |
| Service reads wrong config. | `WorkingDirectory`/absolute config. | Interactive `cd` aliases. |
| Windows Task lacks share access. | Task account/credential/UNC path. | Desktop user mapped drives. |
| CI step loses variable. | CI environment/output mechanism. | `export` in a non-shared step. |
| Container lacks tool. | Container image/entrypoint. | Installing on host. |
| SSH remote command lacks PATH. | Remote noninteractive env/tool path. | Local PATH. |
| TLS error. | Process CA/proxy/identity policy. | Disabling verification. |
| App uses old version. | Lifecycle/daemon/version-pinning. | Editing an unread profile file. |

**Right layer** means fixing at the source the real process actually uses on startup.

## 70. Verification and Rollback After Changes

1. Record the symptom and measurements confirming root cause.
2. Identify the owner/source-of-truth of the configuration.
3. Propose a small change; never change multiple layers at once.
4. Assess impact on other processes sharing the same launcher/account.
5. If a service requires restart/rollout, have a downtime and rollback plan.
6. Rerun the **exact failing Run/Debug/task/service/CI entrypoint**.
7. Check exit status, stdout/stderr, and postconditions.
8. Remove/redact sensitive debug logs afterward.
9. Record runtime/tool versions and the fix decision.
10. If the error persists, continue measuring the next layer.

**Terminal still working is not an acceptance test for a service.** Success criteria live in the exact context that failed.

## 71. Lab 1 — Child Process Receives an Environment Copy

POSIX-like shell lab, writes no files and changes no persistent settings:

```sh
(
    LAB_CHILD_ENV=alpha
    export LAB_CHILD_ENV

    sh -c 'printf "child 1: %s\n" "${LAB_CHILD_ENV-<unset>}"'

    LAB_CHILD_ENV=beta

    sh -c 'printf "child 2: %s\n" "${LAB_CHILD_ENV-<unset>}"'
)
```

### Prediction

- Child 1 prints `alpha`.
- Child 2 prints `beta`.
- All changes to `LAB_CHILD_ENV` stay inside subshell `(...)`; the parent shell is untouched by the lab.

### What It Proves

Each child spawned **after** the parent sets a value receives the corresponding environment. It does not cause an already-running child to update its environment when the parent changes the variable later.

**Question:** If an IDE already started before PATH was edited, what must be checked?

**Answer:** The IDE process may hold an old snapshot. Verify parent/launcher, instance lifecycle, and path inside the Run/Debug child; simply opening a new terminal is insufficient.

## 72. Lab 2 — Interactive vs Noninteractive Shell

On an authorized Bash terminal:

```bash
printf 'current flags: %s\n' "$-"

case $- in
    *i*) printf 'current shell interactive\n' ;;
    *)   printf 'current shell noninteractive\n' ;;
esac

bash -c 'printf "child flags: %s\n" "$-"'
```

### Observations

- A Bash terminal is normally interactive.
- `bash -c` normally runs noninteractively unless requested otherwise.
- `bash -c` can read `BASH_ENV` if configured; the lab should not set new values for it.
- Shell version/config can trigger startup files by specific rules; do not conclude from a single call.
- `shopt -q login_shell` is a Bash-only observation, not POSIX sh syntax.
- Do not test `bash -l` on a production account just to compare PATH if profiles are unreviewed, as profiles can run side-effectful commands.

**Lesson:** Match the mode/interpreter of the **real launcher**, rather than assuming every shell is a login terminal.

## 73. Lab 3 — Measuring Command Resolution by Context

On a POSIX-like shell, read-only:

```sh
for tool in python3 node java; do
    if resolved=$(command -v "$tool" 2>/dev/null); then
        printf '%s: found\n' "$tool"
        : "$resolved"
    else
        printf '%s: not found\n' "$tool"
    fi
done
```

### Analysis

- Does not print raw PATH, does not run unverified binaries.
- `command -v` can resolve builtins/functions/aliases; being present does not prove the right version.
- If terminal A finds it yet Run/Debug B does not, inspect path/interpreter/parent inside **B**.
- If both find it yet versions differ, measure the exact executable of the child.
- Do not edit system-wide PATH just to make everything print "found."

**Lesson:** "Whether an executable exists" is only the first step of diagnosis.

## 74. Lab 4 — Python Fingerprint Inside the Actual Runtime

Put test code inside a program authorized to run in **terminal and IDE Run/Debug**, requiring no file or network access:

```python
import os
import sys

info = {
    "python_executable": sys.executable,
    "python_version": sys.version.split()[0],
    "cwd": os.getcwd(),
    "venv_likely": sys.prefix != sys.base_prefix,
    "PATH_defined": "PATH" in os.environ,
    "APP_MODE_defined": "APP_MODE" in os.environ,
}

for key, value in info.items():
    print(f"{key}={value}")
```

### Question

What if terminal and IDE show the same `python_version` yet different `python_executable`?

**Answer:** They may be two different interpreter installations or virtual environments. Check package installation in **interpreter B**, not just version strings.

### Logging Rule

`cwd` and `python_executable` can contain user/project names; redact if exposed publicly.

## 75. Lab 5 — CWD Decided by the Launcher

Python lab creating a temporary directory and child process; modifies no real project:

```python
import os
import subprocess
import sys
from tempfile import TemporaryDirectory

probe = "import os; print(os.getcwd())"

with TemporaryDirectory(prefix="cwd-lab-") as directory:
    child = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=directory,
        capture_output=True,
        text=True,
        timeout=5,
        check=True,
    )

    print("parent cwd unchanged:", os.getcwd())
    print("child used temporary cwd:", child.stdout.strip())
```

### Significance

- Child receives `cwd` explicitly via the process API.
- Parent `cwd` does not change.
- Child needs no Bash, `cd`, or IDE terminal.
- The temporary directory created by Python is cleaned up upon normal context exit.
- `os.getcwd()` in logs can be sensitive outside labs.

**Lesson:** A Run/Debug configuration must pick the right `cwd`, not just tweak PATH.

## 76. Lab 6 — Environment Scopes in PowerShell

PowerShell lab **reading only a non-secret variable name**:

```powershell
$key = 'JAVA_HOME'

[pscustomobject]@{
    Name           = $key
    ProcessDefined = $null -ne [Environment]::GetEnvironmentVariable($key, 'Process')
    UserDefined    = $null -ne [Environment]::GetEnvironmentVariable($key, 'User')
    MachineDefined = $null -ne [Environment]::GetEnvironmentVariable($key, 'Machine')
}
```

### Analysis

- `User` scope may have a value while current process lacks it, or vice versa.
- `Machine` scope varies by platform/permissions.
- A service under another account does not automatically see the same `User` scope.
- Do not use `setx`, Registry writes, or persistent PATH edits in the lab.
- A variable being defined does not guarantee the path exists or the runtime uses the value.

**Question:** Why can `ProcessDefined=False` even when `UserDefined=True`?

**Answer:** The process may have been created before config was updated, the launcher may filter/override, or identity/context differs; measure the exact process/launcher.

## 77. Lab 7 — Node Runtime Fingerprint

If Node is available and authorized to run, use harmless code:

```javascript
console.log({
  nodeVersion: process.version,
  executable: process.execPath,
  cwd: process.cwd(),
  pathDefined: Object.hasOwn(process.env, "PATH"),
  appModeDefined: Object.hasOwn(process.env, "APP_MODE")
});
```

### Notes

- `Object.hasOwn` requires a compatible JS runtime; on older Node, replace with `Object.prototype.hasOwnProperty.call(...)`.
- Do not read/send tokens or print raw environments.
- `process.execPath` is more reliable than typing `node --version` in another terminal.
- If a package script prepends `node_modules/.bin` to PATH, a child npm script can differ from IDE Node Debug.
- Different `cwd` can alter module/file lookups.

**Lesson:** Use runtime metadata from the failing process itself.

## 78. Lab 8 — Distinguishing `.env` from Real Environment

Suppose a project has a file:

```text
APP_MODE=development
```

A `.env` file is only **data on disk** without a loader.

### Paper Analysis

A. `sh -c 'printf "%s\n" "${APP_MODE-<unset>}"'`

B. Running a framework that loads `.env` from project `cwd`.

C. IDE Run configuration injects `APP_MODE=testing`.

D. `systemd` service has `Environment=APP_MODE=production`.

**Question:** Are the four processes guaranteed to share the same `APP_MODE` just because they share a project folder?

**Answer:** No. Values depend on **load/injection**, precedence, working directory, and process creation; a `.env` file is not automatically read by shells.

**Do not `source` an untrusted `.env` to test**, because the shell will execute its contents as a script.

## 79. Lab 9 — Missing TTY Scenario

Imagine an interactive CLI:

```text
Terminal: tool asks "Continue? [y/N]" and succeeds
IDE Run:  tool reads EOF, exits nonzero
Service:  tool waits for password prompt and times out
```

### Exercise

1. Should you fake an interactive terminal for the service?
2. Which measurements are useful?
3. What is the desired fix?

**Answer:** (1) Do not rely on TTY as the default workaround, especially for authentication. (2) Identify stdin/TTY, exit code, prompt source, and timeout. (3) Use tool-supported noninteractive mode, pass inputs/credentials through official channels, and fail explicitly when unauthenticated.

## 80. Lab 10 — Case Study on Choosing the Right Layer to Fix

**Scenario:** `java -version` in a terminal reports JDK 21. IDE Run invokes the app with JDK 17. A Linux service fails with `JAVA_HOME not set`. A developer plans to edit `~/.bashrc`, restart every service, and reinstall the JDK.

### Systematic Analysis

| Context | Data to Measure | Reasonable Fix Location |
| --- | --- | --- |
| Terminal | Selected tool, startup mode, and PATH. | Shell profile if only terminal is wrong. |
| IDE Run | Run configuration, project SDK/JDK. | IDE project/toolchain config. |
| systemd service | Unit, `ExecStart`, account, env, working dir. | Unit/deployment config or managed wrapper. |
| Build daemon | Process lifecycle and actual JVM. | Toolchain/daemon management per policy. |

### Answer

Do not edit `~/.bashrc` and assume it fixes every place. Lock down JDK requirements, verify each process's executable, fix at the exact launcher, and rerun the corresponding entrypoint. Do not restart production services without approval; never log secrets or raw PATH into tickets.

## 81. Quick Troubleshooting Matrix

| Symptom | Hypothesis to Verify | Measurement in Failing Process | Fix Direction |
| --- | --- | --- | --- |
| Terminal Python works, IDE misses module. | Different interpreter/venv. | `sys.executable`, `sys.prefix`. | Project interpreter/dependency config. |
| `node` missing in IDE task. | Task/launcher PATH differs. | Task type, resolution, `cwd`. | Task/Run settings. |
| Service lacks `JAVA_HOME`. | Unit does not read login shell profile. | Unit env, actual service process. | Service manager config. |
| IDE JDK differs from terminal JDK. | Project SDK/Gradle daemon. | Executable and version of each JVM. | Pin project toolchain. |
| Config file missing only in service. | Different CWD or lacking permissions. | `cwd`, absolute path, identity. | `WorkingDirectory`/config path. |
| IDE fails when opened from Dock. | GUI launcher skips Zsh profile. | Parent, PATH, selected binary. | GUI/run configuration. |
| Changed PATH, IDE still stale. | Process started earlier. | PID, start time, IDE instance. | Restart right process per policy. |
| `ExecStart` treats `>` as an argument. | Confused `systemd` syntax with shell. | Unit config and stderr. | Proper logging/launcher. |
| Unit changed, process keeps old env. | Process was not recreated. | PID/start time/unit version. | Controlled reload/restart. |
| User service differs from system service. | Different manager/identity. | Unit scope and account. | Configure the right manager. |
| Windows Task misses config file. | Wrong `Start in`/identity. | Task action, `cwd`, account. | Task settings. |
| `.env` exists yet variable unset. | Loader didn't run or precedence differs. | App env set/unset, loader path. | App config/launcher. |
| Bash script fails under `sh`. | Different interpreter dialect. | Shebang and invocation. | Pin Bash or fix to POSIX. |
| Startup corrupts JSON stdout. | Profile prints banner/prompt. | Shell mode, startup output. | Separate interactive logic. |
| `stty` fails in CI. | No TTY. | stdin/TTY state. | Remove terminal-only code. |
| CLI in service hangs at password prompt. | Invalid interactive prompt. | Stdin, timeout, auth method. | Noninteractive credentials. |
| Terminal reads file, service denied. | Different account permissions. | UID/token and ACL/path. | Least-privilege access. |
| Connects to wrong DB endpoint. | Different env/config precedence. | Redacted endpoint class. | Pin config source. |
| `curl` works, Java TLS fails. | Different trust store/proxy/runtime. | CA/proxy presence, JVM config. | Trust/credential policy. |
| Vietnamese output garbled in CI. | Different encoding/locale. | LANG/LC, decode settings. | Explicit text encoding. |
| Log timestamps skewed. | Different timezone. | TZ and UTC timestamps. | Normalize time format. |
| New process right, old daemon wrong. | Stale snapshot/cache. | Creation time and runtime version. | Controlled lifecycle. |
| Container lacks host-installed tool. | Different image/userland. | In-container executable. | Image dependencies. |
| SSH login has tool, `exec` command lacks it. | Different remote startup mode/PATH. | Remote noninteractive context. | Pin remote executable/config. |
| CI loses env between steps. | Independent step processes. | Runner step scope. | CI output/env mechanism. |
| "file not found" despite path existing. | Missing interpreter/loader. | Shebang, binary, library deps. | Fix runtime/dependencies. |
| Unexpected exit code. | Wrapper/pipe masks status. | Exit code at call-site. | Capture status at right moment. |
| Debug works, Run fails. | Debug adapter differs from launcher. | Compare run/debug configs. | Align contracts. |
| IDE finds tool yet wrong version. | Alias/shim/absolute interpreter. | Executable from app process. | Pin SDK/tool version. |
| Restart fixes temporarily, recurs later. | Unstable config source. | Launcher, reload, revision. | Fix source of truth. |

**How to use:** Pick one hypothesis, measure inside **B – the failing process**, and verify output. Never declare root cause merely because an error string resembles a table row.

## 82. Self-Check Exercises and Answers

### Exercise 1 — Process Environment

**Question:** Does editing PATH in a terminal automatically update a running IDE?

**Answer:** No. The IDE usually holds an environment snapshot provided by its launcher, distinct from a new shell.

### Exercise 2 — Process Parent

**Question:** Why can an IDE opened from the desktop differ in env from one opened from a terminal?

**Answer:** Their parent/launchers provide different initial environments; single-instance apps may also reuse an older process.

### Exercise 3 — Integrated Terminal

**Question:** Is the shell in the IDE terminal definitely the launcher for IDE Run?

**Answer:** No. Run/Debug has its own interpreter, `cwd`, and env.

### Exercise 4 — Login Shell

**Question:** Do interactive login Bash and noninteractive Bash read the exact same startup files?

**Answer:** Not by default; rules depend on mode, flags, and environment.

### Exercise 5 — `.bashrc`

**Question:** Is `export JAVA_HOME` in `.bashrc` sufficient for a `systemd` service?

**Answer:** No. Services normally do not read interactive Bash profiles.

### Exercise 6 — `$SHELL`

**Question:** Does `$SHELL=/bin/bash` prove `sh script.sh` runs under Bash?

**Answer:** No. The interpreter is chosen by the `sh` invocation.

### Exercise 7 — Export

**Question:** Is an unexported shell variable normally passed to native children?

**Answer:** No; to pass it, export it or supply it in child env via the launcher.

### Exercise 8 — PATH vs Packages

**Question:** Does a right PATH prove Python imports all required packages?

**Answer:** No. Interpreter/venv/site-packages and `sys.path` govern imports.

### Exercise 9 — `python -m pip`

**Question:** Why use `python -m pip` when debugging dependencies?

**Answer:** It binds `pip` to the exact interpreter being selected.

### Exercise 10 — Node

**Question:** How does `process.execPath` differ from `node -v` in another terminal?

**Answer:** It describes the actual Node process's executable, not what the terminal picks.

### Exercise 11 — Java

**Question:** Can IDE Run and the Gradle daemon use different JVMs?

**Answer:** Yes; check each process and project toolchain.

### Exercise 12 — CWD

**Question:** Why does `./config.json` work only in the terminal?

**Answer:** Relative paths resolve against process `cwd`, not the script's directory by default.

### Exercise 13 — HOME

**Question:** Can the same executable read different configs under two accounts?

**Answer:** Yes. HOME/XDG/Windows profiles, ACLs, and secret stores can differ.

### Exercise 14 — `ExecStart`

**Question:** Does `systemd` handle pipes/redirections automatically like Bash?

**Answer:** No. `ExecStart` has its own parser; use service logging or an appropriate static wrapper.

### Exercise 15 — Working Directory

**Question:** Where should you fix it when a `systemd` service needs an explicit `cwd`?

**Answer:** `WorkingDirectory`/deployment config or explicit absolute paths in the app.

### Exercise 16 — `EnvironmentFile`

**Question:** Must an `EnvironmentFile=` file support full Bash syntax?

**Answer:** No. It uses a grammar defined by `systemd`.

### Exercise 17 — Reload

**Question:** Does `daemon-reload` change the env of an already-running service process?

**Answer:** Not automatically; the old process keeps its own environment.

### Exercise 18 — User Service

**Question:** Does the user manager auto-receive every variable newly exported in a terminal?

**Answer:** No. Lifecycles and forwarding policies differ.

### Exercise 19 — macOS GUI

**Question:** Does an IDE opened from the Dock definitely read `.zprofile`?

**Answer:** No. GUI launch context is usually not a Zsh login shell.

### Exercise 20 — Windows Scopes

**Question:** Does changing the User environment update all running processes?

**Answer:** No; each process has its own environment block.

### Exercise 21 — PowerShell

**Question:** Does `$env:PATH=...` modify the persistent Machine PATH?

**Answer:** No. It modifies only the current process environment.

### Exercise 22 — `setx`

**Question:** Why avoid using `setx PATH ...` as a quick test lab?

**Answer:** It makes persistent changes for future processes, does not update the current shell, and can corrupt PATH if misused.

### Exercise 23 — Task Scheduler

**Question:** What are two key properties when a task cannot find a relative file?

**Answer:** Program/script path and **Start in (working directory)**, alongside identity/permissions.

### Exercise 24 — Container

**Question:** If the host has `node`, does the container definitely have it too?

**Answer:** No. Containers have their own image, PATH, and userland.

### Exercise 25 — `.env`

**Question:** Does a `.env` file auto-inject environment into every process?

**Answer:** No. A config loader/launcher/app must actively read it.

### Exercise 26 — TTY

**Question:** Why does a CLI prompt for a password in a terminal yet time out in a service?

**Answer:** The service may lack a TTY/stdin; use a credential mechanism and noninteractive mode.

### Exercise 27 — Locale

**Question:** Why can the exact same `sort`/`date` executable yield different results?

**Answer:** Locale, timezone, encoding, and input contracts differ.

### Exercise 28 — TLS

**Question:** Should you disable certificate verification when a service fails while a terminal succeeds?

**Answer:** No. Inspect trust store/proxy/runtime context instead.

### Exercise 29 — Logs

**Question:** Should you dump the entire environment into an issue?

**Answer:** No. That can leak secrets; report only relevant variable names and set/unset status or redacted values.

### Exercise 30 — Acceptance Test

**Question:** After fixing, where do you verify success?

**Answer:** In the **exact entrypoint that failed**—IDE Run/Debug, task, CI, or service—with exit status and postconditions, not just in a terminal.

## 83. Diagnosis and Remediation Checklist

- [ ] Recorded error message, exit status, stderr, and timestamp?
- [ ] Know exactly which process failed and which succeeded?
- [ ] Distinguished IDE integrated terminal, Run, Debug, tasks, and daemons?
- [ ] Recorded launcher/parent and creation time?
- [ ] Verified executable/interpreter/version inside the failing process itself?
- [ ] Measured `cwd` and resolved config path?
- [ ] Verified identity/account, ACLs, sandbox, mounts?
- [ ] Distinguished shell variables from exported environment?
- [ ] Understood environment inheritance/snapshots?
- [ ] Avoided assuming `$SHELL` is the current interpreter?
- [ ] Checked interactive/login/noninteractive shell mode?
- [ ] For Bash, checked `.bashrc`, profiles, and `BASH_ENV` per context?
- [ ] For Zsh, checked `.zshenv`, `.zprofile`, `.zshrc`?
- [ ] Avoided sourcing untrusted profiles or `.env` into services?
- [ ] Prevented shell startup stdout from corrupting structured output?
- [ ] Cross-checked IDE project SDK/venv/Run config?
- [ ] Checked Python `sys.executable` and dependencies in Run?
- [ ] Checked Node `process.execPath` and `cwd` in the real process?
- [ ] Distinguished IDE, build daemon, and toolchain JVMs?
- [ ] Properly identified `systemd` system units vs user units?
- [ ] Inspected unit `ExecStart`, `WorkingDirectory`, `User`, environment?
- [ ] Checked unit drop-ins and manager lifecycle?
- [ ] Avoided unauthorized production service restarts?
- [ ] Distinguished macOS GUI/`launchd` context from login shells?
- [ ] Distinguished Windows `Process`/`User`/`Machine` env?
- [ ] Avoided using `setx PATH` as a harmless test?
- [ ] Checked account and `Start in` for Windows Services/Tasks?
- [ ] Properly checked PowerShell host/profile/edition/flags?
- [ ] Accounted for CMD AutoRun, `setlocal`, percent expansion?
- [ ] Verified whether CI steps use an explicit inter-process env-passing mechanism?
- [ ] Measured dev containers/WSL/remote IDEs inside the real namespace?
- [ ] Distinguished Docker/Compose `.env` from container `environment`?
- [ ] Checked Kubernetes Pod env/lifecycle against actual manifests?
- [ ] Compared SSH interactive vs remote noninteractive modes?
- [ ] Checked PATH resolution/aliases/functions/shims in the right context?
- [ ] Distinguished missing commands from missing interpreters/libraries?
- [ ] Checked permissions, filesystems, quotas, and mounts?
- [ ] Checked TTY/stdin/stdout/stderr, prompts, and buffering?
- [ ] Checked locale/TZ/encoding if relevant?
- [ ] Checked proxy, TLS CA/trust store, and credential providers?
- [ ] Avoided disabling TLS/SSH security controls to mask symptoms?
- [ ] Checked `.env` loaders and precedence?
- [ ] Ensured logs contain only necessary data with secrets redacted?
- [ ] Built a minimal read-only reproduction using the exact launcher?
- [ ] Changed only one proven differing source at a time?
- [ ] Applied the fix in the **source of truth of the failing process**?
- [ ] Assessed impact/rollback before rollout or restart?
- [ ] Re-ran the exact failing entrypoint B, verifying stdout/stderr/status?
- [ ] Cleaned up debug logs and documented root cause for future runs?

## 84. References

Always consult documentation for the **exact version of the shell, IDE, service manager, OS, and runtime**:

1. [GNU Bash — Startup Files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html): interactive/login/noninteractive and `BASH_ENV`.
2. [Zsh — Startup/Shutdown Files](https://zsh.sourceforge.io/Doc/Release/Files.html): `.zshenv`, `.zprofile`, `.zshrc`.
3. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): environment and command execution.
4. [Visual Studio Code — Terminal Profiles](https://code.visualstudio.com/docs/terminal/profiles): integrated terminal shell.
5. [Visual Studio Code — Tasks](https://code.visualstudio.com/docs/debugtest/tasks): task launcher/options.
6. [Visual Studio Code — Debugging](https://code.visualstudio.com/docs/debugtest/debugging): launch configurations.
7. [JetBrains — Run/Debug Configurations](https://www.jetbrains.com/help/idea/run-debug-configuration.html): SDK, cwd, and env.
8. [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): environment and service execution.
9. [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html): unit lifecycle and `ExecStart`.
10. [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html): manager/unit inspection and lifecycle.
11. [Apple launchd.plist manual](https://www.manpagez.com/man/5/launchd.plist/): job config per macOS version.
12. [Microsoft Learn — PowerShell Environment Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables): process/user/machine scope.
13. [Microsoft Learn — PowerShell Profiles](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_profiles): host and profile behavior.
14. [Microsoft Learn — Windows Service Programs](https://learn.microsoft.com/en-us/windows/win32/services/service-programs): service context.
15. [Microsoft Learn — Task Scheduler](https://learn.microsoft.com/en-us/windows/win32/taskschd/task-scheduler-start-page): Windows task launch.
16. [Docker Compose — Environment Variables](https://docs.docker.com/compose/how-tos/environment-variables/): interpolation and container env.
17. [Kubernetes — Define Environment Variables](https://kubernetes.io/docs/tasks/inject-data-application/define-environment-variable-container/): Pod process environment.
18. [Python — `sys`](https://docs.python.org/3/library/sys.html), [Python — `os`](https://docs.python.org/3/library/os.html), [Python — `subprocess`](https://docs.python.org/3/library/subprocess.html): interpreter, cwd, env.
19. [Node.js — Process](https://nodejs.org/api/process.html): runtime executable, cwd, environment.
20. [OpenSSH ssh manual](https://man.openbsd.org/ssh): remote commands, sessions, and environment policies.

**Limitations:** Startup behavior has exceptions depending on shell flags, remote sessions, and platforms. IDE extensions can add launch adapters; systemd/macOS/Windows/CI/containers each provide independent configuration/permission mechanisms. Read commands describe only the process **running them**, not automatically another process's environment. Accurate diagnosis demands probing at the right entrypoint with matching timestamps/deployment revisions, rather than merely copying output from a working terminal.

## 85. Summary

**Terminals, IDEs, and services do not necessarily share the same environment.** Each process is initialized by its launcher with its own environment, `cwd`, identity, and options; shell startup may later alter values for an interactive session, while Run/Debug, service managers, task schedulers, CI, or containers use separate mechanisms. Hence, a tool succeeding in a terminal **does not prove** it will run under a service account or IDE Run.

A reliable diagnostic sequence is **identify the failing process -> map parent/launcher -> measure executable/version, cwd, minimal env, permissions, and startup mode -> classify the error message -> fix at the right layer's source of truth -> rerun the exact failing entrypoint**. If two processes have different PATHs, verify whether that is the root cause or merely a symptom; Python packages, Java SDKs, `cwd`, file permissions, stdin/TTY, locales, TLS/proxies, and lifecycles can produce similar errors.

During investigation, use **read-only probes and redacted logs**; never dump secrets, source untrusted configs, disable security controls, or perform unplanned restarts of production services. A fix is confirmed only when the **exact Run/Debug, task, service, or CI step that failed** returns the right exit status and business outcome—not simply because the investigator's own terminal works.
