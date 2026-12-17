# WSL environment and Windows environment

You open PowerShell on Windows, run `python --version`, and get Python 3.x. Then you open an Ubuntu tab in Windows Terminal, run `python3 --version`, and get a different version. When looking for `C:\Projects\demo\app.py` inside Ubuntu, the path looks like `/mnt/c/Projects/demo/app.py`. A script that works in PowerShell reports `command not found` in Bash; an `.sh` file received from Windows fails with `/bin/bash^M: bad interpreter`. Those differences result from **two coexisting execution environments**, not a "broken" terminal.

In the **Remote Environments** chapter, this lesson examines the boundary between **Windows** and **Windows Subsystem for Linux (WSL)**. It is part of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: mastering shells, paths, quoting, environment variables, I/O, pipelines, and exit codes, while distinguishing Bash from PowerShell to automate work safely and testably.

**Learning objectives:**

- Distinguish the **Windows host**, the **Linux distribution inside WSL**, and **execution processes** in each environment.
- Understand WSL 1 vs. WSL 2 at a high level without conflating WSL with containers or Windows CMD.
- Invoke Linux commands from PowerShell/CMD and Windows executables from WSL while controlling shell parsing, quoting, argv, and exit codes.
- Distinguish `C:\...` and `/mnt/c/...` paths, use `wslpath`, and recognize filesystem/permission boundaries.
- Understand `PATH`, environment variables, `WSLENV`, CWD, Linux users, Windows accounts, `sudo`, and UAC.
- Diagnose encoding/CRLF, file performance, network ports, stdin/stdout/stderr, processes, terminals, and CI.
- Write automation that never assumes both systems share the same executables, shells, permissions, or configs.

> **Safety scope:** Observational examples use read-only commands. Commands modifying distributions, config files, packages, network ports, or elevated processes are described only and must be run on authorized test machines with appropriate administrative control, never copied blindly onto production systems.

## 1. What WSL is and what it is not

**Windows Subsystem for Linux (WSL)** lets you run a Linux environment and many Linux command-line tools on a supported Windows machine. Users can open Bash inside a Linux distribution, use that distribution's package manager, and interact with Windows resources through integration mechanisms.

However:

| Concept | Actual environment |
| --- | --- |
| PowerShell/CMD running directly | **Windows process**, governed by Windows rules |
| Bash inside Ubuntu on WSL | **Linux process** with Linux semantics |
| `wsl.exe` | **Windows executable** used to interact with WSL |
| `bash` inside WSL | **Linux shell**, not a PowerShell parser |
| Docker container | Separate runtime/container; may use WSL 2 as a backend, yet not identical to a WSL distro |
| Terminal UI | Display application; does not decide whether the process inside is Windows or Linux |

Windows Terminal can display PowerShell, CMD, and Ubuntu tabs side by side. **Tab names and colors are not proof of a process's OS, user, or privileges.** Always inspect inside the exact running session.

## 2. System model: same physical machine, two process worlds

```mermaid
flowchart TD
    A["Windows host"] --> B["Windows Terminal / PowerShell / CMD"]
    A --> C["wsl.exe: launch bridge"]
    C --> D["Linux distro in WSL"]
    D --> E["Bash / zsh / sh"]
    E --> F["Linux executable & process"]
    D --> G["Linux filesystem"]
    A --> H["Windows filesystem"]
    G <-->|"Mounts / interoperability"| H
    D <-->|"Integration mechanism"| I["Windows executables / network"]
```

Invoking `wsl.exe` passes a request from Windows to the Linux environment; it **does not turn the current PowerShell session into Bash**. Likewise, running `notepad.exe` from WSL Bash (when interop is enabled) spawns a **Windows process** without turning that application into a Linux executable.

Before answering "where does this command run?", determine **which process parses the command**, **which OS executes the binary**, and **which filesystem/environment is visible**.

## 3. WSL 1 and WSL 2 differ in architecture

| Characteristic | WSL 1 | WSL 2 |
| --- | --- | --- |
| Linux foundation | System call translation/compatibility layer | Linux kernel running in an optimized virtualized environment |
| Kernel semantics | Does not behave identically to a full Linux kernel | Broader Linux kernel compatibility |
| Linux filesystem | Model integrated with Windows filesystem | Usually uses a Linux filesystem on a virtual disk |
| Network interaction | Depends on WSL 1 model | Own networking model; NAT/mirrored settings vary by version |
| I/O performance | Workload- and path-dependent | Often advantageous for file operations inside the Linux filesystem |

**Do not conclude "WSL 2 is always faster at everything".** Accessing thousands of small files under `/mnt/c` can behave differently from working inside `~/project` on the Linux filesystem, and performance also depends on Windows/WSL versions, storage drives, antivirus, and mount settings.

One machine can host **multiple distros**, each running WSL 1 or 2 with its own packages, users, and config.

## 4. Inspecting installed WSL distros from Windows

In **PowerShell or CMD on Windows**, read-only command:

```powershell
wsl.exe --list --verbose
```

Output normally lists distro names, states, and versions, though formatting varies by WSL version. If `wsl.exe` is missing or the subsystem is disabled, check installation state and machine policy; **never enable/modify Windows features on corporate machines without authorization**.

Some WSL versions support:

```powershell
wsl.exe --status
wsl.exe --version
```

`--version` is not uniformly supported on older WSL builds; an "invalid option" error does not mean the Linux distro is broken. Verify the specific tool/Windows version.

## 5. Checking whether you are in Linux or Windows

In **WSL Bash**, run:

```bash
uname -s
uname -r
id
pwd
printf 'SHELL=%s\n' "${SHELL-}"
```

`uname` reports Linux kernel/OS info; `id` reports Linux UID/GID; `pwd` reports the Linux current working directory. `SHELL` is only an environment variable stating the default login shell, **not necessarily the executable parsing the current command**.

In **Windows PowerShell**:

```powershell
$PSVersionTable.PSVersion
[Environment]::OSVersion.VersionString
[Security.Principal.WindowsIdentity]::GetCurrent().Name
(Get-Location).Path
```

These two sets of commands inspect **two security contexts and two shell environments**—never assume "the Linux user is the same security principal as the Windows user".

## 6. A WSL distro does not imply a single uniform Linux environment

You might have Ubuntu, Debian, or other distributions, each with its own packages, shells, home directories, locales, and filesystems. A tool installed in distro A **does not automatically exist** in distro B.

Example:

```powershell
# List distros without modifying anything:
wsl.exe --list --quiet
```

In automation, **specify the distro explicitly** instead of relying blindly on the "default distro". If the default changes between runs, the exact same `wsl.exe --exec ...` can start a tool in a different environment.

Application policy should state: distro, Linux user, tool version, working directory, required environment variables, and exit-code handling.

## 7. Windows accounts and Linux users in WSL are distinct concepts

On Windows, identities look like `MACHINE\Alice` or `DOMAIN\Alice`. Inside a Linux distro, users have UID/GID values such as `uid=1000(alice)`, `/home/alice`, and POSIX permission rules.

```bash
id -u
id -un
id -G
printf 'HOME=%s\n' "$HOME"
```

All values come from **inside the distro**. Linux root `uid=0` is not the Windows Administrator account; conversely, opening PowerShell with **Run as administrator** does not automatically make WSL Bash run as root.

When accessing Windows files through a mount, **Windows ACLs, access context, and mount permission mappings** also apply. Never assume `sudo` fixes every `Access is denied` error on a Windows filesystem.

## 8. Opening a distro and invoking a Linux executable from PowerShell

From Windows PowerShell, for example:

```powershell
# Valid when a default distro is installed; modifies no files:
wsl.exe --exec uname -s
wsl.exe --exec id -u
```

`--exec` (shortened forms exist in supported versions) runs the Linux command **directly**, without invoking the default shell to parse a command string. This matters greatly for pipes, wildcards, `$HOME` variables, and redirections.

To select a specific distro listed by `wsl.exe --list --verbose`:

```powershell
# Replace <DistroName> with an actually installed distro name.
# wsl.exe --distribution <DistroName> --exec uname -s
```

The distro name is just a selector, not a Linux account. The Linux user can be selected separately with `--user` where supported and permitted.

**Do not auto-provision missing distros:** commands installing WSL, importing/exporting distros, or deleting/unregistering distros modify data and are outside this read-only exercise.

## 9. Which shell processes pipelines and wildcards?

In PowerShell:

```powershell
wsl.exe --exec printf 'hello\n'
```

PowerShell parses the command line before calling `wsl.exe`, then WSL launches Linux `printf` with argv forwarded per launcher rules. **Bash might not even be invoked.**

To have a Linux shell expand variables and pipelines, **explicitly invoke Bash**:

```powershell
# Single quotes prevent PowerShell from expanding variables inside the string.
wsl.exe --exec bash -lc 'printf "%s\n" "$HOME"'
```

In this case:

1. PowerShell handles quoting for the Windows command.
2. `wsl.exe` spawns the Linux `bash` process.
3. Bash receives the argument after `-c` as a **script string** and expands `$HOME` in the Linux environment.

**Two parser layers** complicate quoting. Use a script string only with trusted content; never concatenate raw user input into `bash -lc "...` to avoid shell injection.

## 10. `--exec` does not parse Bash operators by itself

Example without a Linux shell to parse:

```powershell
# Does NOT run ls + grep in a Linux pipeline:
# wsl.exe --exec ls -la '|' grep '.txt'
```

When `--exec` runs directly, a `|` passed as an argument is merely **data** to the program (unless an earlier shell processed the pipeline). For a Linux pipeline, invoke Bash explicitly:

```powershell
wsl.exe --exec bash -lc 'printf "%s\n" alpha beta | grep beta'
```

Conversely, if you write a pipeline in PowerShell:

```powershell
wsl.exe --exec printf 'alpha\nbeta\n' | Select-String beta
```

the `|` operator is **PowerShell's** pipeline, passing output from the native Windows process `wsl.exe` to `Select-String` on Windows. Syntax looks similar, yet **different sides own the pipeline**.

## 11. Invoking Windows executables from WSL Bash

When Windows interoperability is enabled and the program is compatible, from WSL:

```bash
# Read-only check of Windows CMD version if cmd.exe is reachable:
cmd.exe /C ver
```

`cmd.exe` is a **Windows executable**; calling it from Bash does not make CMD understand Bash tokens like `$HOME`, `~`, or `/home/user` paths. Bash prepares its argv; the Windows executable then interprets arguments per its own rules.

You can also run:

```bash
# Read-only; depends on application and interoperability settings:
where.exe cmd.exe
```

If `cmd.exe` or `where.exe` is not found, inspect Linux `PATH` and interop settings before assuming Windows lacks the command. Distinguish **whether the Windows executable exists** from **whether Linux `PATH` includes its directory**.

## 12. Calling Windows applications does not make them Linux processes

Example execution chain:

```text
Bash inside WSL
   |
   +-- cmd.exe /C ver
           |
           +-- Windows command processor
                 |
                 +-- Windows console output
```

When running a Windows CLI from WSL, the application still uses:

- **Windows access tokens, ACLs, and UAC** rules for Windows resources.
- That executable's **Windows process argument/command interpretation** rules.
- The **Windows environment** forwarded via interop and related settings.
- Windows paths, unless the tool specifically supports Linux paths.

Never assume `sudo cmd.exe ...` grants UAC elevation; `sudo` changes the Linux user/token and **never grants a Windows administrator token** to Win32 executables.

## 13. Windows paths and Linux paths use different syntax

| Meaning | On Windows | Inside WSL distro with default mounts |
| --- | --- | --- |
| C drive folder | `C:\` | `/mnt/c/` |
| Source file | `C:\Projects\demo\app.py` | `/mnt/c/Projects/demo/app.py` |
| Home directory | `C:\Users\Alice` (Windows profile) | `/home/alice` (Linux home, example) |
| Separator | Backslash `\` is standard | Forward slash `/` |
| Root | Drive letters/volumes per Windows | `/` of the Linux filesystem |

`/mnt/c` is a **common default configuration**; DrvFs automount can be disabled or use a custom mount root. `C:\Projects\...` is normally **not a valid Linux path** to pass straight to `cat` or `gcc`.

Linux example:

```bash
# Only checks whether entry exists; modifies no files:
ls -ld /mnt/c
```

On a machine not mounting drives there, `No such file or directory` may simply mean a **different mount configuration**, not that drive C: vanished.

## 14. `wslpath` converts paths between both forms

Inside a WSL distro, the `wslpath` utility converts paths, e.g.:

```bash
# Convert a Windows path to a Linux path:
wslpath -u 'C:\Windows'

# Convert a Linux mount path to a Windows path:
wslpath -w /mnt/c/Windows
```

When paths contain spaces:

```bash
win_path='C:\Program Files'
linux_path=$(wslpath -u "$win_path")
printf '%s\n' "$linux_path"
```

**Always quote the resulting path** when passing to Linux commands. Never convert by naively replacing `C:` with `/mnt/c` for everything: other drives, UNC paths, casing, custom mount roots, and paths inside the Linux distro follow their own rules.

`wslpath` is WSL-specific; it is not a standard utility on regular Linux servers/containers.

## 15. Should files live on the Windows filesystem or Linux filesystem?

On WSL 2, Linux build/test workloads touching many small files often perform better when source resides on the **Linux filesystem**, such as `~/projects/my-app`, rather than directly under `/mnt/c/Projects/my-app`. Conversely, if you primarily use Windows tools, a Windows filesystem folder may fit better.

| Primary workflow | Location usually considered | Reason |
| --- | --- | --- |
| Linux toolchains, npm/pip/cmake/tests in WSL | Under Linux home | Reduces cross-filesystem overhead in many cases |
| Windows IDEs/compilers using Win32 filesystem APIs | Windows folder | Matches Windows paths and file watchers |
| Sharing specific inputs/artifacts | Explicit mounts, UNC, or explicit copies | Must weigh latency, encoding, and permissions |
| Sensitive secrets/configs | Location with proper permissions and lifecycle | Never choose merely because a path is "handy" |

Do not claim `/mnt/c` is always slow or the Linux filesystem fits every use case. **Benchmark your real workload**, checking which tools read/write, where antivirus/indexers run, and cross-boundary I/O volume.

## 16. Accessing Linux files from Windows applications

Some WSL versions support UNC paths like:

```text
\\wsl$\DistroName\home\user\project
```

or the corresponding namespace provided by Windows/WSL tools, such as `\\wsl.localhost\...` in supporting environments.

Important notes:

- **Never guess the distro name**; check the actual distro list.
- Filesystem access must go through **interfaces supported by WSL/Windows**.
- **Never edit Linux filesystem files inside the virtual disk directly via the physical VHDX path** using unsupported tools; doing so risks corrupting data and metadata.
- A Windows editor being able to open a Linux file does not mean Linux permissions, file-watch events, symlinks, and xattrs behave identically to regular NTFS files.

Many IDEs offer a **remote WSL** mode running language servers/build tools on the Linux side instead of doing Windows file operations alone. When picking modes, verify which process runs the toolchain and where the code lives.

## 17. Linux permissions and Windows permissions coexist without being identical

In the Linux filesystem:

```bash
id
umask
ls -ld "$HOME"
```

Linux normally uses UID/GID and `rwx` mode bits, plus ACLs/xattrs when supported. The Windows filesystem uses Windows security descriptors/ACLs and Windows account access tokens.

When WSL accesses Windows files over DrvFs, how Linux presents modes/owners **depends on mount options and metadata**. Without metadata enabled, `chmod` may not behave like ext4 `chmod`; even with metadata, it **never bypasses Windows ACLs** enforcing actual access.

Never run `sudo chmod -R 777 /mnt/c/...` as a blanket fix. It degrades security, fails to grant missing Windows permissions, and risks altering the wrong paths.

## 18. Distinguishing `sudo` from `Run as administrator`

| Action | Primary scope | What must not be inferred |
| --- | --- | --- |
| `sudo command` in WSL | Requests execution as another Linux user, usually root | Does not elevate the Windows token |
| Windows **Run as administrator** | Launches a Win32 process via UAC with elevated token | Does not make the WSL Linux shell root |
| `wsl.exe --user root` | Picks the Linux user when launching a distro per permissions/policy | Does not grant full Windows privileges |
| `chmod` on Linux filesystem | Adjusts POSIX permissions on authorized objects | Does not replace Windows security descriptors |

A script might have write access in `/home/user` while lacking write access in Windows `C:\Program Files`. When errors happen, ask **which filesystem/OS governs access**, which Windows token, and which Linux UID are involved.

**Never run untrusted tools with `sudo` just because files came from a cloned repo.** Elevated rights in either environment amplify side-effect risks.

## 19. Case sensitivity and filenames across the two systems

On Linux, `README.md` and `readme.md` are usually **two distinct filenames**. In many Windows NTFS folders, filename lookup is normally **case-insensitive** while case-preserving, though specific directories can be configured otherwise and WSL supports corresponding options.

Example:

```text
import "./Config.json"
file on disk: config.json
```

A build can pass on Windows yet fail under WSL/Linux due to mismatched casing. Likewise, Windows has reserved names, disallowed characters, and path parsing rules different from Linux; a valid Linux filename is not always valid inside a mounted Windows directory.

For portability:

- Match **exact casing** in imports and paths.
- Avoid names carrying special meaning on Windows.
- Never build tools that assume lowercasing filenames works on every OS.
- Test the source tree on the actual target filesystem/CI platform.

## 20. Symlinks and executable bits must be checked in the right place

On Linux:

```bash
ls -l ./script.sh
file ./script.sh
```

These are **read-only** commands requiring an existing file. On a Linux filesystem, the executable bit governs running `./script.sh`, and symlinks resolve targets under Linux filesystem semantics.

An `.sh` file created on NTFS and viewed from WSL may have mode bits and metadata mapped by DrvFs differently from ext4. To execute a script, inspect its **shebang**, verify the interpreter exists, check newlines, and verify actual permissions.

**Do not rely on file extensions alone**: on Linux, `script.sh` does not become executable just from `.sh`. On Windows, `script.ps1`, `script.cmd`, and `.exe` use distinct invocation rules governed by execution policy, file associations, and command processors.

## 21. Each environment has its own `PATH` and lookup

In Windows PowerShell:

```powershell
Get-Command python -All -ErrorAction SilentlyContinue |
    Select-Object Name, Source, CommandType
```

In WSL Bash:

```bash
type -a python3
command -v python3
printf 'PATH entries=%s\n' "${PATH-}" | cut -c 1-120
```

`cut` only trims **for display**, not secret sanitization; never dump real PATHs into public logs if sensitive paths exist. Bash may locate Linux `/usr/bin/python3`, whereas PowerShell finds `python.exe` in a Windows folder.

Some WSL setups **append Windows PATH** to Linux `PATH` for interoperability; that list can include converted Windows drive paths, though ordering, policy, and availability depend on distro/config.

**Never assume adding a Windows executable to Linux `PATH` makes it run like a Linux executable.** Win32 tools keep Windows OS, quoting, environment, and file-path semantics.

## 22. `PATH` and identical program names can launch the wrong tool

Suppose WSL sees both Linux `git` and Windows `git.exe`. The bare name:

```bash
git --version
```

searches executables per `PATH`/shell rules, whereas:

```bash
git.exe --version
```

can invoke the Windows executable when interop and lookup permit. They **do not necessarily share configs, credential stores, line endings, or file-path rules**.

To debug:

```bash
type -a git
type -a git.exe
```

If a command is absent, `type` reports not found—this is normal. In critical automation, choose **explicit executables, verified versions, and appropriate file storage** instead of depending accidentally on `PATH` ordering.

## 23. Environment variables do not automatically sync two ways

In Windows PowerShell:

```powershell
$env:DEMO_MODE = 'windows'
```

In WSL Bash:

```bash
export DEMO_MODE=linux
```

These are **two separate process environments**. Setting a variable in PowerShell does not automatically forward it into every Linux invocation; conversely, Bash `export` does not modify the existing Windows PowerShell environment.

**Environment copy on spawn** is a fundamental rule: a process receives a snapshot when created, and mutating a variable in process A never updates already-running process B.

WSL offers a mechanism to share select variables and translate paths via **`WSLENV`**. Use the documented mechanism for your WSL version rather than assuming a variable accidentally visible on both sides synced magically.

## 24. `WSLENV` is the allowlist of variables crossing the boundary

`WSLENV` uses a dedicated syntax listing **environment variable names** along with translation flags when processes cross from Windows to WSL or vice versa.

In Windows PowerShell, an example using dummy values only:

```powershell
$env:DEMO_MODE = 'test'
$env:WSLENV = 'DEMO_MODE'

# Inside WSL, invoke Linux command directly:
wsl.exe --exec printenv DEMO_MODE
```

If the WSL version and configuration support it, the Linux child receives `DEMO_MODE=test`. `WSLENV` **does not mean** every Windows variable crosses into WSL regardless of name; you must list the variables you genuinely want to share.

The snippet modifies only the **current PowerShell session's environment**; it does not write persistent User/Machine settings. In an interactive shell, if `WSLENV` was already set, **save and restore the previous value** or test in an isolated session. Never overwrite an existing enterprise `WSLENV` without understanding its entries.

## 25. Flags `/p`, `/l`, `/u`, and `/w` in `WSLENV`

Common flags:

| Flag | Meaning |
| --- | --- |
| `/p` | Interpret value as a **path** to translate between Windows and WSL forms |
| `/l` | Value is a **path list**, translating components/delimiters per supported mechanism |
| `/u` | Forward the variable only **from Windows to WSL** |
| `/w` | Forward the variable only **from WSL to Windows** |

Names and flags join with `/`, and entries separate with `:`:

```text
WSLENV=DEMO_MODE:PROJECT_DIR/p:LIB_DIRS/lp
```

Here `DEMO_MODE` is a plain string; `PROJECT_DIR` is a single path; `LIB_DIRS` is a path list to translate. **Never attach `/p` to arbitrary strings containing `:`**, such as URLs or tokens, or WSL may misinterpret them as paths.

`WSLENV` configures **future spawned processes**, never updating already-running ones. Check data direction, input format, delimiters, and WSL version when using flags.

## 26. Demo: `WSLENV` translating a path from Windows to WSL

From Windows PowerShell in a test session:

```powershell
$oldWslEnv = [Environment]::GetEnvironmentVariable(
    'WSLENV', [EnvironmentVariableTarget]::Process
)
$oldDemoDir = [Environment]::GetEnvironmentVariable(
    'DEMO_DIR', [EnvironmentVariableTarget]::Process
)
try {
    $env:DEMO_DIR = 'C:\Windows'
    $env:WSLENV = 'DEMO_DIR/p'
    wsl.exe --exec printenv DEMO_DIR
}
finally {
    [Environment]::SetEnvironmentVariable(
        'WSLENV', $oldWslEnv, [EnvironmentVariableTarget]::Process
    )
    [Environment]::SetEnvironmentVariable(
        'DEMO_DIR', $oldDemoDir, [EnvironmentVariableTarget]::Process
    )
}
```

On WSL with default DrvFs mounts, output may resemble `/mnt/c/Windows`. Custom automount configs can yield another path; check the **actual translated path** rather than hardcoding sample results.

The `try/finally` block **restores both variables at process scope** afterward; a prior `null` means unset and is restored via the API. Any child processes already spawned hold their own snapshot and do not change when PowerShell restores variables. Never use secrets to test path translation.

## 27. Not every environment value should cross WSL

Variables requiring **careful review** before sharing:

- `PATH` or executable search paths: easily alters lookup order and increases risk of running the wrong tool.
- Secret credentials: Linux processes may inherit them into logs/dumps.
- Runtime preload/module paths: can load unintended code.
- Proxy/CA settings: alter endpoints and trust stores.
- Home/config directories: a Windows path passed straight to a Linux tool can be invalid.

Sharing plain strings like `APP_MODE=test` via `WSLENV` when needed can be reasonable. For secrets, deliver them **only to the exact process needing them**, apply OS permissions, and never dump environments.

Never run `printenv` with no arguments or full `env` to debug in CI holding secrets. Inspect **a single test key** such as `printenv DEMO_MODE`, or check presence without printing values.

## 28. Windows and Linux differ on environment variable case sensitivity

On Unix/Linux, `CONFIG_PATH` and `config_path` can be **two distinct variables**:

```bash
CONFIG_PATH=/tmp/a
config_path=/tmp/b
printf '%s | %s\n' "$CONFIG_PATH" "$config_path"
```

On Windows, process environment names are normally treated as **case-insensitive**. To keep applications portable, avoid defining two keys differing only in case.

Practical convention: use `UPPER_SNAKE_CASE` config names, document sources and precedence, distinguish **unset** from empty string, and parse types after reading.

`WSLENV` does not merge the two systems' variable namespaces permanently; it acts only when environments are created/translated on qualifying invocations.

## 29. Configuration files and startup profiles differ between the two shells

| Context | Typical configuration locations |
| --- | --- |
| Bash login/interactive in WSL | `/etc/profile`, user profile files, `~/.bashrc` depending on mode |
| Windows PowerShell | PowerShell profile for corresponding host/user |
| Windows CMD | Process environment, AutoRun/launcher if present |
| WSL instance / mount behavior | `/etc/wsl.conf` inside the distro, when version supports |
| WSL 2 VM-level settings | `.wslconfig` in the Windows user profile, depending on version |

**Not every file is read on every terminal launch.** Bash login shells, interactive non-login shells, and non-interactive `bash -c` follow different startup paths; PowerShell `-NoProfile` skips profiles by design.

If a script depends on a `PATH` set in `~/.bashrc`, invoking `wsl.exe --exec tool` may miss it compared to an interactive Bash tab. Configure an **official job environment**, or explicitly invoke the right shell and mode deliberately.

Changing `wsl.conf` or `.wslconfig` may require restarting the WSL environment/instance and affects distros/jobs. This lesson only **explains their roles** and does not ask you to edit system files.

## 30. Windows CWD and Linux CWD are not the same variable

PowerShell:

```powershell
(Get-Location).Path
```

WSL Bash:

```bash
pwd -P
```

CWD is a property of the **process and filesystem namespace**. When PowerShell launches `wsl.exe`, WSL may pick a working directory based on caller location, config, and mappability, yet **do not rely on an implicit assumption**.

On supporting WSL versions, set CWD explicitly:

```powershell
# Uses an existing Linux path inside the distro:
wsl.exe --cd /tmp --exec pwd
```

Never run `cd C:\Projects` in Bash as if it were a Linux path. When code needs a project CWD, pass a **path converted via `wslpath`** or read CWD from a trusted config parameter.

## 31. Running a Linux script from Windows needs the right interpreter

Example—**do not execute nonexistent files**:

```powershell
# Illustrative only if /home/user/project/health.sh actually exists:
# wsl.exe --exec bash /home/user/project/health.sh
```

This asks Linux `bash` to read the `.sh` file, without requiring PowerShell to understand Bash syntax. Conversely:

```powershell
# Wrong intent:
# & 'C:\somewhere\health.sh'
```

does not turn Windows PowerShell into a Bash interpreter. Running `.ps1` requires the PowerShell runtime; `.cmd` requires CMD; Linux executables require running inside the matching WSL distro.

If an `.sh` file has the execute bit and a valid shebang, it can be invoked directly from Linux, yet **`bash script.sh` and `./script.sh` are not identical**: the latter depends on both shebang and execute permission.

## 32. Newline differences: `^M` errors when running shell scripts

An `.sh` file edited on Windows may use CRLF (`0D 0A`) line endings, yet the Linux shebang line expects `#!` plus interpreter path properly terminated.

Example:

```text
#!/usr/bin/env bash<CR><LF>
echo hello<CR><LF>
```

When executing `./script.sh`, the kernel or interpreter can read the CR character as part of the interpreter name/argument, failing with `/usr/bin/env: 'bash\r': No such file or directory` or messages showing `^M`.

Inspect bytes (inside WSL, read-only):

```bash
file ./script.sh
od -An -tx1 -N 64 ./script.sh
```

Save Linux scripts as **UTF-8 without BOM and LF**, enforced in editor/repository settings. Never run blind search-and-replace on newlines over files holding binary data or multiline secrets.

## 33. Encoding and locale can differ on both sides

Windows PowerShell 5.1, PowerShell 7+, and Bash/Unix tools can have different **default encodings**, especially when redirecting stdout to files. A **terminal rendering text cleanly** does not guarantee file bytes are valid UTF-8.

In Bash:

```bash
locale
printf 'Cà phê\n'
```

`locale` reports cultural/language settings inside the distro; in PowerShell, `Get-Culture` and `[Console]::OutputEncoding` reflect Windows/PowerShell aspects. The two environments **do not have to share locale, timezone, or code page**.

When tool A passes data to tool B across the WSL boundary, specify **encoding, newlines, schema, and exit status** rather than parsing human-formatted tables.

For JSONL/CSV containing Vietnamese text, ensure serializer and parser genuinely **use the same codec** and proper escaping; do not treat `chcp 65001` as a cure-all for every native executable.

## 34. Windows and Linux handle command arguments differently

A command in Bash:

```bash
printf '<%s>\n' "a b" 'c$d'
```

passes two arguments: `a b` and `c$d`. Quoting is handled by **Bash** before `printf` receives argv.

In PowerShell:

```powershell
@('a b', 'c$d') | ForEach-Object { '<{0}>' -f $_ }
```

this is a **PowerShell object** pipeline; it does not pass an array object straight into Bash across the WSL boundary.

For tools needing args with spaces, dollar signs, or quotes, inspect **two layers**:

1. Which arguments does the Windows shell or launcher pass to `wsl.exe`?
2. Does the Linux executable or `bash -c` actually receive the expected arguments?

Avoid `Invoke-Expression`/`eval` concatenating user input into commands. When a complex shell script is needed, place a **trusted script file** in the appropriate environment or pass an argument vector directly whenever possible.

## 35. Measuring actual argv received on the Linux side

Example with Python inside WSL (if `python3` is installed):

```powershell
wsl.exe --exec python3 -c 'import sys; print(repr(sys.argv[1:]))' 'a b' 'c$d'
```

Inspecting `repr` output shows what arguments the Linux program saw. Use dummy data, **never real tokens**: both argv and output can be logged by terminals/CI.

If output differs from expectations, inspect Windows shell quoting first, then Bash (if used), then the program's own parser.

This example **does not invoke `bash -c`**, so there is no Bash layer expanding `$HOME` inside the command. That is usually simpler and safer when invoking a specific executable directly.

## 36. stdout, stderr, and exit codes across the WSL boundary

In Windows PowerShell:

```powershell
wsl.exe --exec python3 -c 'import sys; print("data"); print("warning", file=sys.stderr); sys.exit(7)'
$rc = $LASTEXITCODE
Write-Output ("Linux command exit code: {0}" -f $rc)
```

If Python 3 is installed in the distro, the child writes `data` to stdout, `warning` to stderr, and exits `7`. `wsl.exe` typically forwards the command's exit code, yet **always check your exact WSL/launcher version's behavior** and `wsl.exe` internal errors.

In PowerShell, `$LASTEXITCODE` reads the exit code of the **most recent native command**; save it **immediately after the call**, with no intervening native command overwriting it.

PowerShell's `$?` **does not faithfully preserve** arbitrary native numeric exit codes. When business logic needs status, record exact codes/exceptions and distinguish **WSL launcher failed**, **Linux program exited nonzero**, **timeout**, and **cancellation**.

If stdout is JSONL, never merge stderr unconditionally into stdout: Linux process logs would corrupt Windows consumer input.

## 37. WSL 2 networking does not always match Windows loopback

WSL 2 runs a Linux kernel inside an optimized virtualized environment; network interfaces, IP addresses, NAT, and localhost forwarding depend on **Windows version, WSL version, and networking mode**.

High-level model:

```mermaid
flowchart LR
    W["Windows application"] <-->|"localhost forwarding / networking mode"| S["WSL 2 Linux service"]
    W --> N["Windows network stack"]
    S --> V["WSL virtual network"]
    V --> N
    N --> E["LAN / Internet"]
```

In many traditional NAT-based WSL 2 setups, Windows provides mechanisms to reach Linux services via `localhost` under suitable conditions, while **Linux reaching the Windows host via its own address** may work differently. Newer WSL versions support **mirrored networking** with different localhost behavior.

**Never promise bidirectional `localhost` always acts like a single process in one network namespace.** Check the exact WSL/network mode, server listen address, firewalls, VPNs, and port conflicts.

## 38. IP addresses inside WSL can change across restarts

In WSL:

```bash
# Read-only; tools may vary by distro:
hostname -I
ip addr show
```

If `ip` is not installed, do not immediately install packages on corporate machines; use available network tools or request a test environment.

In Windows PowerShell:

```powershell
# Read-only local address listing:
Get-NetIPAddress -AddressFamily IPv4 |
    Select-Object InterfaceAlias, IPAddress
```

An address inside the Linux VM is **not a durable endpoint** to hardcode into docs or application configs. After restarts, updates, or mode changes, the IP can change.

When serving applications across both environments, use supported hostname/port-forwarding mechanisms, pass config properly, and **re-verify network reachability after WSL restarts**.

## 39. `127.0.0.1`, `0.0.0.0`, and firewalls mean different things

For a Linux server inside WSL:

```text
listen 127.0.0.1:8080 -> loopback only in the applicable context
listen 0.0.0.0:8080 -> all IPv4 interfaces the process can bind
```

This is a **socket binding** difference, not a command to open firewall ports. If a server binds `0.0.0.0` and WSL/Windows forwarding exposes it more broadly on the network, risk increases.

In development, default to **minimal exposure**, enforce authentication where appropriate, and understand Windows/WSL firewalls. Never switch a server to `0.0.0.0` just because localhost failed without assessing who can reach it.

With VPNs, enterprise firewalls, or DNS policies, a service in WSL can behave differently from a Windows process; that is a network architecture issue, **not evidence of broken shell quoting**.

## 40. Checking a port without guessing network topology

**Read-only** check when you have an **authorized** test service on port 8080:

```powershell
Test-NetConnection -ComputerName 127.0.0.1 -Port 8080
```

In WSL (if `curl` is installed):

```bash
curl --max-time 3 -I http://127.0.0.1:8080/
```

Results can differ: **the two processes reside in two network contexts**. If a request fails, diagnose in order:

1. Is the service actually running, and on which address/port is it **listening**?
2. Is the system using WSL 1, WSL 2 NAT, or mirrored mode?
3. Are Windows firewall, Linux firewall, proxies, or VPNs interfering?
4. Is there a port conflict or is the app bound only to loopback?
5. Do hostnames/DNS resolve identically?

Never disable firewalls, rewrite all routes, or expose ports publicly just to "retry". A successful port connection also **does not prove** the HTTP API enforces proper authentication/authorization.

## 41. Windows and Linux processes have separate PID spaces

In WSL:

```bash
ps -o pid,ppid,comm -p 1
ps -o pid,ppid,comm -p "$$"
```

In Windows PowerShell:

```powershell
Get-Process -Id $PID | Select-Object Id, ProcessName, Path
```

PIDs on the two sides belong to **their respective process namespaces and management systems**. Linux PID `1234` does not refer to the same process as Windows PID `1234`.

When stopping a child, use the **handle/PID from the right OS** and job ownership. Never run Windows `taskkill /PID 1234` just because Linux `ps` printed `1234`; nor run `kill 1234` in WSL to kill a Windows PID.

A process started via `wsl.exe` can spawn descendants. Killing the Windows wrapper does not guarantee all Linux descendants stop per your policy; use Linux process groups, supervisors, or appropriate WSL/Windows job orchestration.

## 42. WSL instance lifecycle and operations with side effects

In some WSL versions, management commands can **shut down a distro or the entire WSL environment**:

```powershell
# ILLUSTRATIVE ONLY, DO NOT RUN in observational exercises:
# wsl.exe --terminate <DistroName>
# wsl.exe --shutdown
```

`--terminate` stops a specified distro; `--shutdown` stops the running WSL environment/VM more broadly. These actions **can kill active processes and lose unsaved data**.

Never use them as a casual "refresh terminal" command, especially when CI jobs, dev databases, or remote editors are using the distro. Before making config changes requiring a restart, identify affected processes/distros and notify owners.

Some distros/versions support systemd and background services. `wsl.exe` exiting does not always prove every service inside WSL stopped.

## 43. WSL is not a typical remote Linux machine over SSH

WSL resides on the same Windows host yet enforces OS/filesystem/network boundaries. This resembles several remote-environment problems (command execution, file paths, authentication), while differing from a **remote Linux server**:

| Property | WSL | SSH to Linux server |
| --- | --- | --- |
| Location | On the user's Windows host | On another host |
| Launch mechanism | `wsl.exe` or terminal integration | SSH client/server, keys/authentication |
| Windows files | Configurable WSL mounts/interop | No client Windows drives by default |
| Network | WSL-specific networking modes | Cross-host routing/firewalls |
| Identity | Windows account + distro Linux user | Server local user/identity |
| Lifecycle | Tied to WSL instance and Windows host | Tied to remote host/service |

Never apply a single `sudo`/`ssh` recipe blindly to WSL without checking **which host the process actually runs on**. Conversely, scripts written cleanly with explicit argv, explicit paths, and controlled environments migrate more smoothly between WSL and remote Linux.

## 44. Case study: Windows Python exists yet WSL reports `python: command not found`

**Context:** PowerShell finds `python.exe` and the Windows Python version. Inside WSL, typing `python` fails as missing or runs a different version.

**Analysis:**

- The Linux `python3` package and Windows `python.exe` are **two separate installations** with their own executables, libraries, and package paths.
- Even when Windows `python.exe` is visible from WSL Bash, it remains a **Windows process** and does not read `/usr/lib/python3...` like Linux Python.
- `PATH` differs between the two environments; locating Windows executables from WSL also depends on interop config.

**Diagnosis (read-only):**

```powershell
Get-Command python -All -ErrorAction SilentlyContinue |
    Select-Object Name, Source
wsl.exe --exec sh -c 'command -v python3; command -v python'
```

To build/test with Linux Python, **select the Linux interpreter and Linux package environment**; never create a "hybrid" by injecting Windows `site-packages` into Linux `PYTHONPATH`.

## 45. Case study: Bash script fails with `^M` after editing on Windows

**Context:** `run.sh` has `#!/usr/bin/env bash`, yet Linux reports `bad interpreter` or displays `^M`.

**Likely cause:** Line 1 ends with CRLF, or the file has an incompatible BOM/encoding. Steps:

1. Inspect initial bytes and line endings with `od`/a file viewer.
2. Confirm `/usr/bin/env` and `bash` exist in the target distro.
3. Normalize the **script text file** to UTF-8 without BOM and LF in editor/repo config.
4. Check execute bit/shebang when running `./run.sh`.
5. Test in both the target WSL distro and target Linux CI.

**Never run blind CRLF replacement across an entire repository**, especially on binary files, generated assets, and files requiring specific newline conventions.

## 46. Case study: `sudo` still fails to modify a Windows file

**Context:** A WSL user runs `sudo touch /mnt/c/Program Files/...` and gets permission errors, or accidentally creates files with unwanted ownership/modes.

**Cause:** `sudo` switches the Linux user, yet the target resides on a **Windows filesystem** governed by Windows ACLs and policies. Also, paths with spaces must be **quoted**:

```bash
# PATH ILLUSTRATION ONLY; DO NOT write to system files.
# ls -ld "/mnt/c/Program Files"
```

Diagnosis:

1. Verify the exact mount/path and quoting.
2. Inspect Linux permissions and **Windows ACLs** (read-only) if needed.
3. Confirm whether the task **genuinely needs to write** to a system location.
4. When modifying Windows system resources, use an **authorized Windows admin workflow** rather than treating Linux root as a substitute.

Never open system folder ACLs to Everyone or run `chmod -R 777` on mounts as a quick workaround.

## 47. Case study: Windows Git and Linux Git treat one workspace differently

**Context:** A project under `C:\Projects\demo` is accessed by Windows Git from an IDE and Linux Git inside WSL. After checkout, some scripts switch to CRLF, lose execute bits, or show case mismatches.

**What to check:**

- Which `git` executable and version ran?
- Does the repo sit on the Linux filesystem or a DrvFs mount?
- Do Git configs/editors enforce different line-ending rules?
- Does the filesystem support proper case sensitivity/mode bits?
- Which interpreter executes the scripts?

Avoid forcing both environments to share one user config untested. In automation, pick a **primary toolchain per workspace**, configure line endings via repo conventions, and avoid running conflicting tools concurrently on the same files.

## 48. Case study: Variable set in PowerShell yet missing in WSL

**Context:** PowerShell runs:

```powershell
$env:DEMO_MODE = 'staging'
wsl.exe --exec printenv DEMO_MODE
```

Output is empty because `DEMO_MODE` did not cross the boundary as expected. How to check:

1. Confirm `wsl.exe` was launched **from the exact PowerShell process** where the variable was set.
2. Check whether `WSLENV` lists the key, and whether direction flags match.
3. Check whether Bash startup/config files overwrite the variable.
4. Check for key case differences.
5. Test with a **dummy variable**, never pushing real tokens through WSL.

Never add all Windows variables to `WSLENV` just to fix one key; declare only the **exact set needing to be shared**.

## 49. Case study: Bash invokes a Windows command yet CMD receives the wrong path

**Context:** WSL Bash invokes a Windows `.exe` with `/home/alice/report.txt`; the Windows tool reports file not found. The same Windows tool works with `C:\...` or a supported UNC path.

**Cause:** Win32 tools generally do not understand **Linux filesystem path syntax**, even when launched from WSL.

**Solution:**

1. Check whether the tool expects a **Windows path** or supports Linux/WSL paths.
2. For files on Windows volumes, convert paths using `wslpath -w` where applicable.
3. For files in the Linux filesystem, use a **WSL-supported Windows UNC path** if the tool supports it, or copy data safely to a shared location.
4. Keep **arguments separate and properly quoted**; never concatenate raw filenames into a CMD `/C` string.
5. Verify access rights from the **actual Windows process**.

Never assume `/mnt/c/...` passed directly to any Windows `.exe` will always be translated automatically by the launcher.

## 50. Case study: HTTP server in WSL unreachable from a Windows client

**Context:** A Linux server listens on port 8080. `curl localhost:8080` works inside WSL, yet a Windows browser or `Test-NetConnection` fails.

Diagnose in order:

1. Check whether the server binds to `127.0.0.1`, `0.0.0.0`, or a specific IP.
2. Check **WSL 1/2 and NAT/mirrored mode** on the system.
3. Check whether port forwarding/localhost integration is supported and properly configured.
4. Check interference from Windows firewall, security software, VPNs, and proxies.
5. Check whether another process owns the port or the server crashed after launch.

**Do not expose the server network-wide by switching to `0.0.0.0` and disabling firewalls immediately.** For sensitive data, maintain controlled loopback/tunnels and proper authentication.

## 51. Case study: Windows CI calls WSL yet builds differently from developer laptops

**Context:** On a laptop, `wsl.exe --exec bash ...` works; on a Windows CI runner, the job reports missing distro, missing `node`, or a different workspace CWD.

**Sources of divergence:**

- The runner may **not have WSL provisioned** or may lack the required distro.
- Default distro, Linux user, and package versions differ.
- The job runs under a Windows Service account with a different PATH/profile than an interactive user.
- The workspace is a Windows path while scripts use relative Linux paths.
- Developer `.bashrc` is not loaded in non-interactive shells.
- CI network/DNS/locale/permissions differ from laptops.

**Action:** pre-provision approved runners/images, select explicit distro/user/CWD, use managed executable versions, pass environment intentionally, log events/exit codes, and run a test matrix.

Never let CI trigger UAC prompts, toggle WSL features, or install arbitrary distros on shared runners just because developer workstations had them.

## 52. WSL security model: convenient integration, not a full sandbox

**WSL is a Linux development and execution environment integrated with Windows**, not a dedicated isolation boundary for running untrusted code.

With interop and filesystem mounts enabled, code inside WSL can:

- Read/modify Windows files allowed by the **Windows security context and mounts**.
- Access shared folders and Linux home data per Linux permissions.
- Launch permitted Windows executables under the corresponding Windows process token.
- Read environments/secrets passed into the Linux process.
- Open network connections permitted by network policy.

Therefore:

1. **Never run scripts from untrusted sources in WSL** assuming they cannot affect Windows.
2. Never use `sudo`, run elevated Win32 programs, or mount entire system drives writable just to bypass a single error.
3. Deliver **secrets only to the exact process**, rather than sharing all Windows variables into a distro via `WSLENV`.
4. Pass only genuinely needed paths and files; check permissions on both Linux and Windows.
5. When isolation for untrusted code is required, use an **assessed sandbox/container/VM with dedicated policy**, never treating a WSL distro as the sole defense.

On enterprise-managed machines, comply with policies governing distros, interop, network exposure, editor extensions, and package sources.

## 53. Checklist for diagnosing and designing Windows–WSL workflows

A workflow crossing WSL should answer these questions in order:

1. **Host:** is this PowerShell, CMD, a Windows Terminal profile, or Linux Bash?
2. **Runtime:** Windows executable, Linux binary, or a shell wrapper?
3. **Distro:** exact distro name and WSL 1/2 version?
4. **User:** which Windows account runs the launcher; which Linux UID/GID executes?
5. **Privilege:** does the failure stem from UAC/Windows ACLs or Linux permissions/`sudo`?
6. **CWD:** which directory do the Windows and Linux processes start in?
7. **Path:** is the argument a Windows path, Linux path, or UNC path? Was `wslpath` applied properly?
8. **Filesystem:** does data live on the Linux filesystem or a DrvFs-mounted Windows volume?
9. **Case:** do paths/imports match exact casing?
10. **Permission:** do file mode/ACLs, execute bit, shebang, and read/write rights match?
11. **Encoding:** is the script UTF-8 without BOM/LF, or does it contain CRLF/`^M`?
12. **Command lookup:** what do `Get-Command`, `type -a`, and executable paths actually resolve?
13. **Argument parsing:** is PowerShell, Bash, or CMD interpreting `$`, `%`, quotes, wildcards, and pipes?
14. **No-shell execution:** can `wsl.exe --exec` be used instead of `bash -c` with untrusted strings?
15. **Environment:** does the variable exist in the **target process**? Does `WSLENV` use the right flags/conversions?
16. **Startup files:** do login/interactive/noninteractive shells load profiles as assumed?
17. **Packages/toolchains:** are tools and versions on Windows or in which distro? Are libraries from two OSes mixed?
18. **Process tree:** are the Windows wrapper and Linux children tracked, timed out, and cleaned up properly?
19. **Streams:** are stdout, stderr, stdin, and exit codes governed by a clear contract without logs polluting JSONL?
20. **Network:** have WSL network mode, loopback, IPs, listen addresses, DNS, VPN, and firewalls been verified?
21. **Lifecycle:** what running services/jobs could a WSL restart/terminate stop?
22. **Security:** have interop, mount permissions, secrets, and log/artifact access been reviewed?
23. **CI:** does the runner have WSL/distro/toolchain provisioned without interactive prompts?
24. **Testing:** tested across PowerShell, CMD/terminal, WSL distro, and Linux CI/remote where relevant?
25. **Result:** are success, spawn error, path error, permission error, network error, and timeout cleanly distinguished?

Never dismiss issues with "it's the same machine so it should behave the same". **Sharing a physical host does not mean sharing namespaces, filesystems, security principals, shell parsers, or environments.** This checklist pinpoints the exact layer to fix instead of guessing at UAC, ACLs, or `PATH`.

## 54. Practice exercises

Exercises prioritize **read-only observation, dummy variables, and test directories you own**. Only run commands on machines with WSL installed and appropriate permission; if WSL is absent, describe expected output and explanations instead of installing or toggling Windows features unapproved. **Never run commands shutting down all of WSL**, altering ACLs, opening public network ports, or deleting distros for exercises.

**Exercise 1 — Identify execution location.** Distinguish Windows Terminal, PowerShell process, `wsl.exe`, and Bash process. Why is naming a tab "Ubuntu" insufficient proof that the next command runs a Linux binary?

**Exercise 2 — WSL version.** From PowerShell, run `wsl.exe --list --verbose` on a test machine. Distinguish a distro's WSL version (1/2) from the installed WSL runtime/tool version.

**Exercise 3 — Architecture.** Explain differences between WSL 1 and WSL 2 across kernel, filesystem, and network models. Why does WSL 2 not automatically guarantee faster access for all file patterns?

**Exercise 4 — Linux context.** In WSL, run `uname -s`, `id`, and `pwd`. State which OS/process context, account, and path each measures.

**Exercise 5 — Windows context.** In PowerShell, run `$PSVersionTable.PSVersion`, `[Environment]::OSVersion.VersionString`, and `Get-Location`. Compare their meaning with `uname`/`pwd` in WSL.

**Exercise 6 — Multiple distros.** Explain why the exact same `wsl.exe --exec python3` can invoke a different toolchain if the default distro changes. How do you specify a distro explicitly?

**Exercise 7 — Linux user.** Compare `id -u` in WSL with a Windows identity. Does Linux root automatically become Windows Administrator? Why or why not?

**Exercise 8 — Direct command invocation.** Run `wsl.exe --exec uname -s` on a test machine. Which command parses `--exec` and which executable actually runs inside Linux?

**Exercise 9 — Shell parsing.** Compare `wsl.exe --exec printf ...` and `wsl.exe --exec bash -lc '...'`. Which case performs Bash `$HOME` expansion and Linux pipelines?

**Exercise 10 — Which side owns the pipeline?** Compare `wsl.exe --exec bash -lc 'printf ... | grep ...'` with `wsl.exe --exec ... | Select-String ...`. Identify which shell/process owns the `|` operator.

**Exercise 11 — Windows executable inside WSL.** Explain the expected output of `cmd.exe /C ver` inside WSL. Why is it still a Windows process rather than a Linux kernel command?

**Exercise 12 — Paths.** Convert the dummy path `C:\Projects\demo\app.py` to Linux form under default mounts. When might `/mnt/c` not be the right prefix?

**Exercise 13 — `wslpath`.** Run `wslpath -u 'C:\Windows'` and `wslpath -w /mnt/c/Windows` in WSL with matching mounts. Why should you not blindly replace `C:` with `/mnt/c` for all paths?

**Exercise 14 — Home directories.** Distinguish Windows `%USERPROFILE%` from Linux `$HOME`. Does data written under `/home/user` automatically reside at `C:\Users\user`?

**Exercise 15 — Project location.** Recommend where to store a project for a Linux compile/test workflow touching tens of thousands of small files vs. a Windows IDE/toolchain workflow. Which factors should be benchmarked instead of guessed?

**Exercise 16 — WSL UNC.** Explain `\\wsl$\DistroName\...` syntax and why you must never edit files inside the Linux virtual disk directly with unsupported tools.

**Exercise 17 — File permissions.** Compare Linux `chmod` on ext4 with mode bits shown on `/mnt/c`. Why does `chmod` on DrvFs not replace Windows ACLs?

**Exercise 18 — `sudo` and UAC.** A user runs `sudo` and still cannot write under Windows Program Files. Explain where Linux and Windows permissions are enforced.

**Exercise 19 — Case sensitivity.** Source code imports `./Config.json` while the file is named `config.json`. Why might Windows run while WSL/Linux reports a missing file?

**Exercise 20 — Shebang.** Distinguish `bash script.sh` from `./script.sh` on Linux. Which executable bit and shebang conditions must be satisfied?

**Exercise 21 — `PATH`.** Compare `Get-Command python -All` on Windows with `type -a python3` in WSL. Why can they resolve two different interpreters?

**Exercise 22 — Cross-OS Git.** In a shared Windows–WSL workspace, identify risks when Windows Git and Linux Git differ in line endings, file modes, and case behavior.

**Exercise 23 — `WSLENV`.** Set dummy variable `DEMO_MODE=test` in a PowerShell process and `WSLENV=DEMO_MODE` for the test session; read it via `wsl.exe --exec printenv DEMO_MODE`. Then restore the variables.

**Exercise 24 — Path translation flags.** Distinguish `/p`, `/l`, `/u`, and `/w` in `WSLENV`. When must `/p` not be applied to a URL or secret?

**Exercise 25 — Case sensitivity of variables.** In WSL, create dummy variables `CONFIG_PATH` and `config_path`. Explain why they should not be treated as independent variables when crossing to Windows.

**Exercise 26 — Startup files.** A `PATH` entry exists in an interactive Bash tab yet disappears when calling `wsl.exe --exec tool`. Distinguish login, interactive, and non-interactive shells and how to specify a job environment.

**Exercise 27 — CWD.** Compare `(Get-Location).Path` in PowerShell with `pwd -P` in WSL. Use `wsl.exe --cd /tmp --exec pwd` on a supporting machine; why is an explicit CWD needed?

**Exercise 28 — CRLF.** A Bash script from a Windows editor fails with `^M`. Use a byte inspector on a dummy file to spot `0D 0A`, then state how to save UTF-8 without BOM and LF for Linux scripts.

**Exercise 29 — argv.** Run `wsl.exe --exec python3 -c 'import sys; print(repr(sys.argv[1:]))' 'a b' 'c$d'` in PowerShell. How many arguments should the Linux program receive and with which characters?

**Exercise 30 — Exit code.** A Linux child exits `7` when called from PowerShell; capture `$LASTEXITCODE` right after `wsl.exe`. Distinguish Linux process status from WSL launcher errors.

**Exercise 31 — Networking.** A WSL service listens on port 8080. Windows `Test-NetConnection` fails yet WSL `curl localhost` succeeds. List possibilities involving NAT/mirrored mode, listen address, forwarding, VPN, and firewalls.

**Exercise 32 — PID.** Why does Linux `ps` showing PID `1234` not allow running Windows `taskkill /PID 1234`? Propose how to manage child/descendant lifecycles per OS.

**Exercise 33 — WSL lifecycle.** Describe potential impacts of `wsl.exe --terminate <DistroName>` and `wsl.exe --shutdown` on editors, services, and unsaved data. Do not execute these on real machines in this exercise.

**Exercise 34 — CI.** A Windows runner invokes WSL yet lacks the developer's Linux distro. Propose a strategy for pre-provisioning distros, picking explicit user/working directory/toolchain, forwarding controlled environment, and checking exit status.

**Exercise 35 — Synthesis design.** Write a specification for a Windows tool invoking a Linux process via `wsl.exe`: explicit distro/user selection, trusted Linux executable, direct argv without shell strings where possible, CWD/path conversion, `WSLENV` allowlist, stdin/stdout/stderr, timeouts/cancellation, error reporting, file permissions, zero leaked secrets, case/encoding/line-ending checks, and network mode. Build a test matrix across Windows PowerShell, WSL 1/2 (if available), Windows/Linux filesystems, and CI. No system changes required.

## 55. Takeaways

- **WSL provides a Linux execution environment on Windows**, yet Bash, PowerShell, and CMD retain their own parsers, PATH, argv, environments, and error rules.
- **WSL 1 and WSL 2 differ in kernel/filesystem/network architecture**; always check the target machine's version and configuration.
- **Each distro is a distinct Linux environment** with its own users, packages, home, config, and storage; specify the distro explicitly in automation.
- **`wsl.exe --exec` invokes a Linux executable directly**, while `bash -lc` invokes the Linux shell to parse a script string; the Windows shell still parses the command first.
- **Win32 tools invoked from Bash remain Windows processes**, subject to Windows tokens, file paths, ACLs, and command interpretation; Linux `sudo` is not Windows UAC.
- **`C:\...` and `/mnt/c/...` belong to different path systems.** Use `wslpath` and the format expected by the consumer; never assume the automount root is always `/mnt`.
- **Linux filesystems and Windows filesystems differ in permissions, file modes, symlinks, case sensitivity, and performance**; place code according to your primary toolchain.
- **`PATH` and executable lookup differ between PowerShell and Bash**; Python/Git/Node on Windows do not equal Linux packages/tools.
- **Environment variables do not sync automatically**; use `WSLENV` and `/p`, `/l`, `/u`, `/w` flags for needed keys only, never sharing secrets or `PATH` indiscriminately.
- **CWD and startup files differ** across interactive terminals, `wsl.exe --exec`, and CI; set working directory, executable, and environment explicitly.
- **UTF-8/BOM/CRLF/LF are byte-level issues**, not font issues; Linux scripts need proper shebangs and line endings.
- **stdout/stderr, exit codes, and PIDs must be interpreted per process/OS**; the wrapper exiting does not guarantee the entire child tree stopped.
- **WSL 2 networking varies across NAT/mirrored modes and forwarding by version**, so check service listen address, localhost, IP, firewalls, and VPNs before opening ports wider.
- **WSL is an integration feature, not a complete sandbox** for untrusted code; assess interop, mounted filesystems, secrets, and permissions.
- **Reliable automation** tests the right distro/user, PATH, CWD, path conversion, encoding, security, networking, process lifecycle, and CI.

Mastering **WSL environments and Windows environments** helps you identify three boundaries before running any command: **which shell is parsing**, **which process is executing on which OS**, and **which paths/environment/permissions are supplied to it**. When those boundaries are verified and expressed as explicit contracts, scripts run predictably across Windows, WSL, IDEs, and CI rather than relying on coincidental overlap.
