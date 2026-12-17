# PowerShell on Windows, Linux, and macOS

You write a PowerShell script on a Windows machine, run it successfully, and commit it to the repository. In Linux CI, the script fails to locate an executable, writes a file to the wrong path, and breaks when calling a Windows-only cmdlet. On macOS, the same script opens a different file because the filesystem isn't case-sensitive the way you expected. The syntax of `Get-ChildItem`, `Where-Object`, `ForEach-Object`, and `$env:NAME` looks identical, yet **PowerShell running cross-platform does not mean the operating system and surrounding tools are identical**.

PowerShell 7+ (`pwsh`) is a cross-platform command-line shell and automation language. Windows PowerShell 5.1 (`powershell.exe`) is a separate product/edition tied to Windows and .NET Framework. Across Windows, Linux, and macOS, differences in shells, filesystems, environments, encodings, permissions, processes, modules, and actual executables often matter more than syntax differences in a single PowerShell command.

This lesson belongs to the **Portability** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The goal is mastering shells, paths, quoting, environment variables, I/O, pipelines, exit codes, scripting, and process management to **design, run, and verify** a single PowerShell workflow across multiple systems. The content clearly separates *syntax portability*, *runtime portability*, *data portability*, and *dependency portability*.

> **Safety scope:** all illustrative commands by default only read or alter the test process environment. Do not modify system-wide `PATH`, registry, execution policy, ACLs, profiles, repositories, or real services while practicing. Commands requiring permissions or creating files clearly note where/when to run and must execute inside a test workspace you control.

## 1. Same language, different execution environment

A PowerShell script can use the same object pipeline across systems, yet the moment it leaves the runtime to access the filesystem or native executables, it obeys host rules.

```mermaid
flowchart TD
    A["Script .ps1"] --> B["PowerShell engine: parser, objects, cmdlets"]
    B --> C[".NET APIs and PowerShell providers"]
    B --> D["Native executable / subprocess"]
    C --> E["Windows / Linux / macOS OS APIs"]
    D --> E
    E --> F["Filesystem, accounts, locale, permissions, terminals"]
```

| Layer | Usually consistent in PowerShell 7+ | Can differ across systems |
| --- | --- | --- |
| Parser | `$x` variables, pipelines, `if`, `foreach`, functions, script modules. | Features tied to engine **version**, not just OS. |
| PowerShell objects | `Select-Object`, `Where-Object`, `Sort-Object`, property access. | Available object/cmdlet data and native output. |
| Built-in providers | `FileSystem`, `Environment`, and applicable providers. | Paths, permissions, case sensitivity, registry provider. |
| Native commands | Call operator `&`, `$LASTEXITCODE`. | `.exe`/ELF/Mach-O, flags, command lookup, code pages. |
| Modules | `Import-Module`, `Get-Module`. | Windows-only modules, .NET/OS/architecture dependencies. |
| Script lifecycle | `-File`, `-NoProfile`, `exit`, exceptions. | Shebang, execute bit, execution policy, schedulers. |
| Text and bytes | `string`, `[byte[]]`, .NET APIs. | Native tool default encodings, line endings, locale. |

**The portability bar is not "runs on the author's machine," but "data paths and dependencies hold an explicit contract across each supported system."**

## 2. Windows PowerShell 5.1 differs from PowerShell 7+

The word "PowerShell" usually refers to at least two distinct generations:

| Property | Windows PowerShell 5.1 | PowerShell 7+ |
| --- | --- | --- |
| Common executable | `powershell.exe` | `pwsh` / `pwsh.exe` per OS. |
| Operating systems | Windows. | Windows, Linux, macOS in supported releases. |
| Underlying runtime | .NET Framework. | Modern .NET per release. |
| `$PSVersionTable.PSEdition` | Usually `Desktop`. | Usually `Core`. |
| `$IsWindows`, `$IsLinux`, `$IsMacOS` | Not standard automatic variables in 5.1. | Available for platform branching. |
| Default text file encoding | Many cmdlets use UTF-16LE or ANSI per command; inconsistent. | Many cmdlets default to UTF-8 without BOM. |
| Native argument passing | Legacy mechanism. | Improved, especially in PowerShell 7.3+. |
| Certain WMI/EventLog/Windows modules | Present on Windows per OS components. | May be absent or require different modules/approaches. |

### 2.1. Inspecting the running engine

In a PowerShell session:

```powershell
$PSVersionTable
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PSHOME
```

`$PSHOME` gives the engine installation directory, **not the user's home directory**. `$HOME` is a separate variable.

You can also inspect executables discoverable via the current shell:

```powershell
Get-Command pwsh -All -ErrorAction SilentlyContinue
Get-Command powershell.exe -All -ErrorAction SilentlyContinue
```

Missing one of them does not automatically mean the current engine isn't running; the program could have been started via an absolute path or a launcher outside `PATH`.

### 2.2. Windows can run both editions side-by-side

On a Windows machine, `powershell.exe` and `pwsh.exe` can coexist. Installing PowerShell 7 is not an **in-place upgrade** of Windows PowerShell 5.1, nor does it automatically switch Scheduled Tasks or IDEs to `pwsh`.

If a script uses syntax introduced in PowerShell 7, declare the requirement explicitly:

```powershell
#requires -Version 7.0
```

This directive rejects engines that are too old, yet **does not check OS, modules, or dependent executables**.

### 2.3. Why can the same PowerShell 7 version still behave differently?

- Windows PowerShell 7 runs atop Windows APIs, drive letters, and NTFS ACLs.
- Linux PowerShell 7 runs atop POSIX permissions, Linux paths, and ELF executables.
- macOS PowerShell 7 runs atop APFS, Mach-O/dyld, launchd, and macOS permissions.
- CPU architectures (x64/ARM64), .NET versions, runtime dependencies, and shell environments also vary.

**Engine version is a necessary condition**, not a sufficient condition for portability.

## 3. Obtaining reliable platform information

In PowerShell 7+:

```powershell
$IsWindows
$IsLinux
$IsMacOS

$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
[System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture
```

On a standard system, exactly one of `$IsWindows`, `$IsLinux`, `$IsMacOS` is `True`. These are **automatic variables** for cross-platform PowerShell; never reassign them in scripts.

### 3.1. Branch explicitly by OS

```powershell
# Example for PowerShell 7+.
if ($IsWindows) {
    'Windows branch'
}
elseif ($IsLinux) {
    'Linux branch'
}
elseif ($IsMacOS) {
    'macOS branch'
}
else {
    throw 'Unsupported platform'
}
```

Never infer platform solely from `\` in a path, the presence of `$env:HOME`, `uname` output, or username.

### 3.2. Does code still need to run on Windows PowerShell 5.1?

If both 5.1 and 7+ must be supported, identify the engine before referencing newer features:

```powershell
if ($PSVersionTable.PSEdition -eq 'Desktop') {
    # Windows PowerShell 5.1 branch.
    'Windows PowerShell Desktop'
}
else {
    # PowerShell Core; can use $IsWindows/$IsLinux/$IsMacOS
    # when supported by the version.
    "PowerShell Core: $($PSVersionTable.PSVersion)"
}
```

Not every older PowerShell Core version shares features added in 7.3/7.4/7.5. If a script depends on newer native argument handling, check the **version feature** before calling it.

### 3.3. Distinguish OS from host shell or terminal channel

A PowerShell session may launch from Windows Terminal, VS Code, SSH, Docker, WSL, or a headless process. These hosts **do not alter the OS kernel** PowerShell runs on.

For instance, PowerShell inside WSL is a Linux process when `pwsh` is installed in the distro; whereas Windows PowerShell invoking `wsl.exe` is a Windows process launching an external Linux environment.

## 4. PowerShell commands and native commands resolve differently

PowerShell has multiple command types: aliases, functions, cmdlets, scripts, and applications. Matching names do not guarantee the same entity.

```powershell
Get-Command Get-ChildItem -All
Get-Command python -All -ErrorAction SilentlyContinue
Get-Command git -All -ErrorAction SilentlyContinue
```

`Get-Command` can return multiple commands across scopes and locations. `Get-Command tool` does not automatically mean "a binary file named `tool` exists and executes successfully."

### 4.1. Commonly colliding names

- `ls` can be an alias for `Get-ChildItem` in PowerShell, not GNU/BSD `ls`.
- `cat` can be an alias for `Get-Content`, not Unix `cat`.
- `where` is usually an alias for `Where-Object` in PowerShell, distinct from Windows `where.exe`.
- `curl` or `wget` historically aliased `Invoke-WebRequest` in Windows PowerShell 5.1; PowerShell 7 and native environments may differ.
- `find` on Windows may resolve to Windows' `find.exe` rather than Unix `find`.

Therefore:

```powershell
Get-Command ls -All
Get-Command curl -All -ErrorAction SilentlyContinue
```

Invoke the **exact binary** when relying on native semantics. For example, on Windows `where.exe` specifies the executable explicitly, whereas on Linux/macOS `where.exe` may not exist at all.

### 4.2. Use portable cmdlets where appropriate

To list files and filter by properties:

```powershell
Get-ChildItem -LiteralPath . -File |
    Where-Object { $_.Length -gt 0 } |
    Select-Object Name, Length
```

Despite high syntactic portability, `-File`/provider behavior still depends on PowerShell version, filesystem, and permissions; hidden/system files, symbolic links, and reparse points require extra care.

### 4.3. Never assume native utilities exist

Minimal Linux containers may lack `bash`, `find`, `grep`, `sed`, `awk`, `ps`, or `python`. macOS supplies BSD-derived tools that may differ from GNU options. Windows provides CMD utilities and its own executables.

A portable script should:

1. Prefer suitable cmdlets/.NET APIs when behavior is portable.
2. When a native program is needed, verify availability and version.
3. Pass arguments per **that CLI's contract**, rather than copying flags from another OS.
4. Emit clear errors when dependencies are missing.
5. Pin the toolchain in CI if logic depends on specific output/flags.

## 5. Filesystem: paths are OS data, not command strings

Example paths:

```text
Windows: C:\Users\sample\Reports\Q4.csv
Linux:   /home/sample/reports/q4.csv
macOS:   /Users/sample/Reports/Q4.csv
```

Paths differ in more than `/` vs. `\`; they can differ in case sensitivity, drive letters, mount points, symbolic links, permissions, Unicode normalization, and disallowed characters.

### 5.1. Prefer `Join-Path` over string concatenation

```powershell
$reportDir = Join-Path -Path $HOME -ChildPath 'reports'
$csvPath   = Join-Path -Path $reportDir -ChildPath 'q4.csv'
$csvPath
```

`Join-Path` understands PowerShell providers and appropriate separators better than:

```powershell
# Avoid as a general rule:
# $csvPath = "$HOME\reports\q4.csv"
```

Just because PowerShell accepts backslashes in some providers/OSes **does not guarantee native Linux programs treat `\` as a directory separator**.

### 5.2. Two different path separators

```powershell
[IO.Path]::DirectorySeparatorChar
[IO.Path]::PathSeparator
```

- **Directory separator:** separates components *within a single path* (`/`, `\`).
- **Path-list separator:** separates **multiple directories** in an executable search list (`PATH`), typically `;` on Windows and `:` on Unix-like systems.

Never use `DirectorySeparatorChar` to join `PATH`; never use `PathSeparator` to join directory and filename segments.

### 5.3. Relative paths depend on working directory

```powershell
Get-Location
Get-ChildItem -LiteralPath .
```

`.` is the current working directory of the PowerShell runspace/process, **not necessarily** the directory containing the script. A script invoked from cron, SSH, Task Scheduler, or VS Code has a different CWD.

Inside a script:

```powershell
$PSScriptRoot
$PSCommandPath
```

`$PSScriptRoot` is the directory containing the script file when run from a script file; in an interactive console without a script file, it may be empty or not what you expect. `$PSCommandPath` reflects the full script path in supporting contexts.

### 5.4. Mind PowerShell providers

PowerShell has **provider paths**; not every path is a filesystem path:

```powershell
Get-PSDrive
Get-PSProvider
```

`Env:\` is the environment provider. On Windows, registry providers such as `HKLM:`/`HKCU:` exist. Passing `Env:\PATH` to a native utility expecting a filesystem pathname makes no sense compared to `/etc/hosts`.

Use `-LiteralPath` when a path is concrete data, especially if names contain `[ ]`, `*`, or `?`; `-Path` usually interprets wildcard semantics.

## 6. Case sensitivity: language and filesystem are two layers

PowerShell defaults many string comparisons to **case-insensitive**:

```powershell
'Abc' -eq 'abc'    # True in standard PowerShell comparison
'Abc' -ceq 'abc'   # False: explicitly case-sensitive comparison
'Abc' -ieq 'abc'   # True: explicitly case-insensitive
```

Yet this **does not decide** whether the filesystem treats filenames as case-sensitive.

### 6.1. OS filesystems have different configurations

| Platform | Common tendency | Must not be assumed |
| --- | --- | --- |
| Typical Windows NTFS | Many directory lookups are case-insensitive by default. | Every volume/folder behaves the same; per-directory case sensitivity exists. |
| Typical Linux ext4 | Filenames are normally case-sensitive. | Every filesystem/mount obeys one rule. |
| Typical macOS APFS | Case-insensitive configuration is common. | Every APFS volume is case-insensitive; case-sensitive variants exist. |

Two files `config.json` and `Config.json` can coexist in one environment and collide in another. A repository with inconsistent casing can pass on default Windows/macOS and fail on Linux.

### 6.2. Check files by exact name, never guess

```powershell
$path = Join-Path $PSScriptRoot 'config.json'

if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
    throw "Required file was not found: $path"
}
```

This snippet belongs in a **script file context with `$PSScriptRoot`**. Never treat `Test-Path` as guaranteeing the file cannot change before opening it; where races or attackers exist, use safe open APIs and permissions.

### 6.3. PowerShell hashtable keys and casing

Standard PowerShell hashtable literals use case-insensitive key lookups unless constructed with a specific comparer. Never use a default hashtable to faithfully model a **case-sensitive** set of Linux filenames or environment variable names when case distinctions must be preserved.

When a case-sensitive dictionary is required, pick an explicit .NET comparer:

```powershell
$map = [System.Collections.Generic.Dictionary[string,string]]::new(
    [System.StringComparer]::Ordinal
)
$map.Add('Name', 'one')
$map.Add('name', 'two')
$map.Count
```

This uses .NET APIs available in supporting environments; if strict compatibility with Windows PowerShell 5.1 is needed, test the specific overload first.

## 7. Home directory, temp, and user environment variables

`$HOME` in PowerShell represents the runtime-determined home directory. Each OS follows different conventions:

| Target | Common on Windows | Common on Linux/macOS |
| --- | --- | --- |
| User home | `$HOME`, `$env:USERPROFILE` in some contexts. | `$HOME`, `$env:HOME` per launcher. |
| Temporary directory | `$env:TEMP`, `$env:TMP`, or OS temp API. | `$env:TMPDIR` when set, or OS temp API. |
| App config | AppData/config policies. | XDG variables on Linux if app supports them; macOS conventions. |
| Executable search | `$env:PATH`, `;` separator. | `$env:PATH`, `:` separator. |

### 7.1. Use .NET APIs for temp paths

```powershell
[IO.Path]::GetTempPath()
[Environment]::GetFolderPath('UserProfile')
```

However, **a temp path does not automatically guarantee a unique filename or secure file creation**. For sensitive data, use OS APIs that create temporary files/directories safely against races/permissions with explicit cleanup policies.

### 7.2. Never use Unix-style variable names to infer Unix

Windows can have `$env:HOME` created by Git Bash/WSL/apps; a Linux process can receive `$env:USERPROFILE` from a launcher. Environment variables are **process-received data**, not proof of the OS.

## 8. Environment variables: names, scopes, and inheritance

In PowerShell, the environment provider is accessed via `$env:NAME`:

```powershell
$env:PATH
$env:HOME
$env:LANG
```

Child processes launched afterward normally inherit the environment from the PowerShell parent per launcher/API rules.

### 8.1. Distinct from ordinary PowerShell variables

```powershell
$demo = 'internal-variable'
$env:DEMO_MODE = 'child-visible'

$demo
$env:DEMO_MODE
```

`$demo` is a PowerShell session variable; `$env:DEMO_MODE` is a process environment variable, normally passed to children per OS rules.

### 8.2. Environment names differ in casing

- On Windows, environment variable names are normally **case-insensitive** in common APIs.
- On Unix-like systems, environment variable names can be **case-sensitive** in the OS/process environment.
- PowerShell's environment provider on Unix follows rules matching the platform/version.

Never create two keys `Path` and `PATH` expecting them to work portably as two independent settings across all OSes.

### 8.3. Empty values and unset variables

Different PowerShell versions handle assigning `''` or `$null` to `$env:NAME` differently, especially Windows PowerShell 5.1 vs. PowerShell 7.5+. Never rely purely on `$env:NAME -eq ''` to distinguish **unset** from **set to empty string**.

Use an appropriate API and check version if exact distinction is required, e.g.:

```powershell
Get-Item -LiteralPath Env:DEMO_MODE -ErrorAction SilentlyContinue
```

This test only reads variable metadata. Setting empty environment variables must be tested on the target PowerShell version and OS.

### 8.4. Windows User/Machine persistence vs. process-scoped environment

Windows supports persisting environment variables at User/Machine scope (with appropriate privileges and registry policies). On Linux/macOS, shell profile files and service configs belong to the launcher environment rather than sharing a registry mechanism.

Modifying `$env:PATH` inside a PowerShell session **does not automatically update**:

- Other open terminals.
- Running services.
- Previously spawned child processes.
- Cron/systemd/launchd jobs.
- Persisted Windows User/Machine environment settings.

Never run `setx`/registry edits or edit system profiles to patch a single job before diagnosing the real process.

## 9. `PATH` and OS-specific separators

PowerShell reads `$env:PATH` for environment executable search, yet OS rules for separators, executable extensions, and current directory differ.

```powershell
[IO.Path]::PathSeparator
$env:PATH
Get-Command git -All -ErrorAction SilentlyContinue
```

On Windows, `PATHEXT` affects resolving extensionless command names. On Linux/macOS, executable files depend on name/path, execute permissions, and shebangs, not CMD-style `PATHEXT` rules.

### 9.1. Temporarily prepending to PATH only in the current process and restoring

```powershell
$before = $env:PATH

try {
    $privateTools = Join-Path $HOME 'tools'

    if (Test-Path -LiteralPath $privateTools -PathType Container) {
        $sep = [IO.Path]::PathSeparator
        $env:PATH = "$privateTools$sep$before"

        # Lookup only, do not execute the tool.
        Get-Command mytool -All -ErrorAction SilentlyContinue
    }
}
finally {
    $env:PATH = $before
}
```

**Security condition:** any directory prepended to PATH must be under your control and not writable by other users. Otherwise, a same-named executable can shadow legitimate tools.

### 9.2. `PATH` is not the module path

| Variable | Typical consumer | Not used for |
| --- | --- | --- |
| `PATH` | Shell/runtime executable lookup. | Resolving Python imports or PowerShell modules. |
| `PATHEXT` | Windows command extension lookup in applicable contexts. | Unix ELF/Mach-O rules. |
| `PSModulePath` | PowerShell module discovery. | Finding native `.exe`/ELF/Mach-O binaries. |
| `PYTHONPATH` | Python module resolver. | Finding the `python` executable. |
| `LD_LIBRARY_PATH` | Linux dynamic loader where permitted. | Shell executable lookup. |
| `DYLD_*` | macOS dyld within system restrictions. | Generic replacement for all DLL/ELF mechanisms. |

A tool resolved cleanly via `PATH` can still fail due to missing native libraries, modules, or permissions. Never try to fix every "not found" error by appending directories to PATH.

## 10. `PSModulePath` and module compatibility

```powershell
$env:PSModulePath
Get-Module -ListAvailable |
    Select-Object -First 15 Name, Version, Path
```

`PSModulePath` lists locations where PowerShell searches for modules. It **is not** the same variable as `PATH` and does not make native executables appear.

### 10.1. Discovered modules aren't guaranteed to run

A module may:

- Depend on registry, WMI, or Windows-only APIs.
- Depend on .NET Framework assemblies absent from PowerShell 7.
- Ship compiled binary modules built only for Windows/x64.
- Invoke `.exe` tools present only on one OS.
- Require specific permissions, certificate stores, or native libraries.
- Require a specific PowerShell edition/version.

`Get-Module -ListAvailable` is only **discovery**, not proof that cmdlets run cleanly.

### 10.2. Manifests and platform support

Module manifests may declare PowerShell version, compatible editions, and required assemblies/modules. Compatibility still requires testing **actual code paths** and native dependencies.

**Never import an untrusted module just to test it**: `Import-Module` can execute arbitrary code.

### 10.3. Keep module dependencies explicit in the project

For cross-platform automation, explicitly declare:

- Supported PowerShell and .NET versions.
- Module versions.
- Modules containing Windows-only code paths.
- Minimum OS/architecture.
- Package installation and source verification steps.

Dumping modules into global `PSModulePath` directories invites version shadowing and divergence between CI and developer machines.

## 11. Profiles: `$PROFILE` is not a shared startup config across hosts

PowerShell supports profile scripts scoped to current user/all users and current host/all hosts. Actual paths depend on **OS, PowerShell edition, and host**.

```powershell
$PROFILE
$PROFILE.CurrentUserAllHosts
$PROFILE.AllUsersAllHosts
Test-Path -LiteralPath $PROFILE
```

Some paths may not exist; that is not an error. On Windows, Windows PowerShell 5.1 and PowerShell 7 use different profile directories. On Linux/macOS, PowerShell follows user config path conventions; to match the active session, **read `$PROFILE`** rather than hard-coding directories.

### 11.1. Why shouldn't CI scripts rely on profiles?

- CI/cron/Task Scheduler may launch PowerShell with `-NoProfile`.
- SSH remote sessions, hosted runspaces, and IDE hosts differ from interactive consoles.
- Personal profiles can alter PATH, aliases, functions, or module versions.
- A profile may print banners/diagnostics to stdout and break machine protocols.
- No profile may exist on container images.

For reproducible automation, declare dependencies explicitly and avoid requiring user profiles.

### 11.2. Running without loading profiles

```powershell
# Example invoking PowerShell 7 when pwsh is on PATH.
# pwsh -NoProfile -File ./script.ps1
```

On Windows PowerShell 5.1, the executable is usually `powershell.exe`; yet if a script requires PS7, you cannot substitute `powershell.exe` for `pwsh` expecting identical results.

### 11.3. `-NonInteractive` and `-NoProfile` differ

- `-NoProfile` skips loading profile scripts.
- `-NonInteractive` affects interactive prompts per runtime rules.
- Neither option restricts file/network permissions or sandboxes the script.
- Under schedulers, also configure stdin/stdout, errors, and timeouts.

## 12. Can `.ps1` execute directly? It depends on OS and launcher

A `.ps1` PowerShell script is normally invoked through the engine:

```powershell
& './scripts/build.ps1'
```

That uses the **PowerShell call operator** inside an active PowerShell session; Bash does not natively understand `.ps1`.

In Bash on Linux/macOS:

```bash
# Only when pwsh is installed and the file exists:
# pwsh -NoProfile -File ./scripts/build.ps1
```

### 12.1. Windows Execution Policy

On Windows, PowerShell execution policies include `Restricted`, `RemoteSigned`, `AllSigned`, and `Bypass` across scopes and Group Policy. They are a **PowerShell-level script execution control**, **not a security boundary** preventing arbitrary code execution.

```powershell
Get-ExecutionPolicy -List
```

On Linux/macOS, PowerShell 7 handles execution policy differently than Windows and generally lacks the same policy controls/enforcement. Never use `Set-ExecutionPolicy` as a portable fix or a way to bypass security controls.

### 12.2. `-File`, `-Command`, and exit codes

`pwsh -File path.ps1` invokes a script file, whereas `pwsh -Command ...` evaluates command text under the PowerShell parser. **Never interpolate untrusted input into `-Command`.**

Each invocation form has return-code semantics depending on engine, exceptions/exit, and last command; in automation, set exit codes explicitly:

```powershell
try {
    # Do required work.
    exit 0
}
catch {
    [Console]::Error.WriteLine($_.ToString())
    exit 1
}
```

This only illustrates control flow; inside a function or sourced script, `exit` can terminate the host process depending on invocation context. Decide deliberately where to use `throw`, `return`, or `exit`.

## 13. Unix shebang, executable bit, and line endings

On Linux/macOS, a `.ps1` file can execute directly if OS/shebang/filesystem allow it. Example shebang:

```powershell
#!/usr/bin/env pwsh
param(
    [string]$Name = 'world'
)
"Hello, $Name"
```

External requirements:

1. `pwsh` exists in the launcher's `PATH`.
2. The script file has **executable permission**.
3. The filesystem/mount permits execution.
4. Line 1 truly begins with `#!` with compatible line ending/encoding.
5. Script body and dependencies match the running PowerShell version.

### 13.1. Running via the engine does not always need the executable bit

```bash
# On Unix-like systems: invoke pwsh directly with the file.
# pwsh -NoProfile -File ./hello.ps1
```

Here the engine reads the file via file APIs; that differs from asking the OS to execute the file directly via shebang.

### 13.2. BOM and shebang conflict in many Unix launchers

If a file begins with a **UTF-8 BOM**, the initial bytes are BOM rather than `#`, preventing the kernel/shebang loader from recognizing the interpreter. Therefore, scripts using shebangs normally require **UTF-8 without BOM**, LF, and `#!` at byte 0.

However, **Windows PowerShell 5.1** interprets UTF-8 **without BOM** differently from PowerShell 7 when files contain non-ASCII text. This creates a real tension when targeting both legacy Windows PowerShell 5.1 and Unix executable shebangs in a single source file.

The practical fix is usually standardizing on **PowerShell 7 as baseline**, or maintaining separate build/packaging for legacy engines rather than trusting "one default encoding works everywhere."

### 13.3. CRLF and LF

Windows files typically use CRLF while Unix uses LF; Git may auto-convert per configuration. With a Unix shebang, CRLF on line 1 can append `\r` to the interpreter path and fail.

When storing portable scripts, enforce line endings in repository config and CI. Keep this distinct from newlines in **business data**, where preserving raw bytes may be required.

## 14. Native argument passing: a crucial portability boundary

PowerShell invokes native executables through OS APIs. The goal is normally passing **an exact argument array**, yet Windows mechanics and compatibility differ from POSIX.

```powershell
$exe = 'some-tool'
$argsForTool = @('--input', 'Báo cáo quý 4.csv', '--mode', 'strict')

# Only when the executable exists and its provenance is verified:
# & $exe @argsForTool
```

Using `&` with an array avoids building a shell command string. Yet the child program still has **its own parser**.

### 14.1. POSIX has an `argv` vector; Windows has a command-line string

- On Unix-like systems, process APIs pass an argument vector via `execve`.
- On Windows, `CreateProcessW` takes a UTF-16 command line; the runtime serializes/quotes it and the child may parse it with custom rules.
- Thus `@argsForTool` **does not promise every Windows executable receives identical argv** if the child uses a custom parser.
- For `.cmd`/`.bat` targets, CMD parsing runs as well, even when invoked from PowerShell.

### 14.2. PowerShell 7.3+ and `$PSNativeCommandArgumentPassing`

PowerShell 7.3+ introduced improved native argument passing controlled by modes such as `Legacy`, `Standard`, and `Windows` depending on platform/version.

```powershell
Get-Variable PSNativeCommandArgumentPassing -ErrorAction SilentlyContinue
```

In supporting environments, `Windows` mode includes legacy compatibility fallbacks for certain executables/scripts such as `.bat`/`.cmd`; non-Windows uses an `argv`-vector-friendly mode.

**Never unconditionally assign this variable in Windows PowerShell 5.1**, where it is not the same feature. If a script relies on empty arguments or literal quotes, document the required engine version and run real tests.

### 14.3. `Start-Process -ArgumentList` does not guarantee identical semantics

The `-ArgumentList` parameter of `Start-Process` **is not always equivalent** to `.NET ProcessStartInfo.ArgumentList` in modern .NET. In some cases PowerShell joins the list into a single command-line string.

When preserving embedded quotes, empty strings, or backslashes matters:

- Verify PowerShell/.NET versions.
- Use an API with the right contract.
- Run round-trip tests against an **argv-inspecting child program** on every OS.

### 14.4. Avoid `Invoke-Expression`

Wrong:

```powershell
# NEVER use with user-supplied filenames:
# Invoke-Expression ('tool --input ' + $fileName)
```

This turns **data into PowerShell code**. Pass separate argument elements instead of routing through shell text unnecessarily. If the target tool interprets filenames starting with `-` as options, use `--` **when the CLI supports it** or another operand strategy per CLI docs.

## 15. Argument round-trip test across three platforms

A practical test has a parent PowerShell invoke a **child `pwsh`** using an array and inspect the received arguments returned as JSON. Save both files into **the same isolated test directory** as UTF-8 without BOM; this example does not require creating files outside your test workspace.

**File `argv-child.ps1`:**

```powershell
#requires -Version 7.0

# No param block: operands arrive in $args.
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$json = ConvertTo-Json -InputObject @($args) -Compress -Depth 5
[Console]::Out.WriteLine($json)
```

**File `argv-parent.ps1`:**

```powershell
#requires -Version 7.3

$childPath = Join-Path $PSScriptRoot 'argv-child.ps1'
$pwsh = (Get-Command pwsh -CommandType Application -ErrorAction Stop).Source

$samples = @(
    'a b',
    '',
    'a"b',
    'C:\a\b',
    'alpha&beta|gamma',
    'dữ liệu tiếng Việt',
    'emoji 😀'
)

# Invoke via -File, never interpolating input into a -Command string.
$rawLines = @(& $pwsh -NoProfile -File $childPath @samples)
$code = $LASTEXITCODE
if ($code -ne 0) { throw "Child exited with $code" }

$received = @(ConvertFrom-Json -InputObject ($rawLines -join "`n"))
if ($received.Count -ne $samples.Count) {
    throw "Count mismatch: expected $($samples.Count), got $($received.Count)"
}

for ($i = 0; $i -lt $samples.Count; $i++) {
    if ([string]$received[$i] -cne $samples[$i]) {
        throw "Argument mismatch at index $i"
    }
}

'PASS: 7 arguments preserved, including the empty string'
```

### 15.1. What does this test prove?

If it prints `PASS`, you know that **on the tested PowerShell version and OS**, the child script received the exact count and values of all arguments—including empty string, embedded quote, backslash path, and Unicode. If it fails, investigate native argument passing rather than dropping hard samples.

Conditions and limits:

1. Parent intentionally requires **PowerShell 7.3+**, where native argument passing improvements are supported; under `Legacy` or older engines, the test may expose discrepancies.
2. The test uses **`pwsh` as child**; it does not replace testing custom parsers in other `.exe`, `.cmd`, or native tools.
3. The test checks normal Unicode strings, **not** NUL bytes or binary data via argv.
4. It must be run on **Windows, Linux, and macOS** if your project claims support for all three.
5. Both files must be saved with the right encoding; the code does not auto-fix files or install software.

If an engine drops the empty argument, never silently strip that sample from the test. For legacy Windows PowerShell 5.1, write a separate test suited to its engine limits rather than claiming it passed this check.

### 15.2. User-supplied script content must never enter `-Command`

A payload containing `&`, `|`, `$`, `;`, and quotes is **data**. Passing it inside a `-Command` string or CMD `/c` lets characters become syntax.

Verify this boundary in integration tests. Argument lists are a strong start, yet never overlook option injection or the target executable's own parser.

## 16. Native commands have exit codes; cmdlets have error records

In PowerShell:

```powershell
$ErrorActionPreference
$LASTEXITCODE
$?
```

- `$LASTEXITCODE` normally reflects the exit code of the most recent native executable or certain script invocations per runtime semantics.
- `$?` reflects success/failure of the most recent PowerShell statement/command, not a portable exit code for all commands.
- `$ErrorActionPreference` governs many **PowerShell non-terminating errors**, without automatically turning nonzero native exits into exceptions across all versions.

### 16.1. Capture exit code immediately after native commands

```powershell
# Only when the executable is verified:
# & $nativeTool @arguments
# $nativeCode = $LASTEXITCODE
# if ($nativeCode -ne 0) {
#     throw "Native tool failed with exit code $nativeCode"
# }
```

Never run another cmdlet first and then read `$LASTEXITCODE` expecting it to describe that cmdlet; cmdlets are not required to update `$LASTEXITCODE`.

### 16.2. Native code 1 may be business logic, not an infrastructure error

Some grep/search tools exit `1` when **no matches are found**; other programs use bitmasks. Read tool documentation before classifying every nonzero exit as failure.

Check **stdout, stderr, exit code, and executable contract** together.

### 16.3. PowerShell errors are objects, not just a line on stderr

```powershell
try {
    Get-Item -LiteralPath './not-a-real-file' -ErrorAction Stop
}
catch {
    "PowerShell error type: $($_.Exception.GetType().FullName)"
}
```

This only checks a dummy path and catches the error. Never confuse red PowerShell terminal output with a unified byte stream shared with all native stderr; PowerShell uses a structured **error stream of records**.

## 17. Text encoding: Windows PowerShell 5.1 vs. PowerShell 7

Encoding is a major cause of scripts that "run cleanly yet corrupt data."

PowerShell 7+ normally defaults to **UTF-8 without BOM** for text files written by many cmdlets. Windows PowerShell 5.1 has different defaults:

- `Out-File` and `>` redirection normally emit UTF-16LE in Windows PowerShell 5.1.
- Some cmdlets default to ANSI or Unicode depending on command.
- `-Encoding UTF8` in Windows PowerShell 5.1 normally writes a BOM when creating files.
- `-Encoding utf8NoBOM` is common in PowerShell 7, **not supported identically in 5.1**.

Never write a file-I/O pipeline assuming identical bytes across both editions.

### 17.1. When exact bytes are required, use explicit .NET APIs

Non-file-writing example:

```powershell
$payload = "Tiếng Việt 😀"
$utf8 = [System.Text.UTF8Encoding]::new($false, $true)
$bytes = $utf8.GetBytes($payload)
$recovered = $utf8.GetString($bytes)

if ($recovered -cne $payload) {
    throw 'UTF-8 round trip mismatch'
}

"UTF-8 bytes: $($bytes.Length)"
```

- `$false`: encoder instance emits no BOM preamble.
- `$true`: strict encoding/decoding behavior per overload.
- Works purely in memory, independent of terminal code pages.

When actually writing files, use `[IO.File]::WriteAllBytes` or `[IO.File]::WriteAllText(path, content, encoding)` on program-controlled paths, then read back strictly to verify.

### 17.2. `Get-Content` is not a byte-preserving protocol

```powershell
Get-Content -LiteralPath './report.txt'
```

normally emits text lines, stripping newlines into string objects. To read full text:

```powershell
Get-Content -LiteralPath './report.txt' -Raw -Encoding UTF8
```

Yet **`-Raw` still performs text decoding**; for arbitrary binary data or byte-exact BOM/newline preservation, use byte APIs. PowerShell 7 provides `-AsByteStream` on supporting providers; Windows PowerShell 5.1 uses different options/syntax.

### 17.3. Native tools decide their own stdout encoding

A Linux command may write UTF-8 per locale; an older Windows tool may write OEM/ANSI code page or UTF-16LE. Even though PowerShell 7 defaults to UTF-8 in many text paths, it cannot recover characters a native tool already replaced with `?` before writing bytes.

Verify **producer encoding, decoder, and raw source data**, not just terminal fonts.

## 18. BOM, newlines, and Git: "looks right in text" yet wrong in bytes

UTF-8 with BOM and UTF-8 without BOM display identically in editors while differing in bytes:

```text
UTF-8 BOM: EF BB BF
CRLF:      0D 0A
LF:        0A
```

Differences affect:

- Unix shebangs.
- Checksums or file signatures.
- Byte-exact protocols.
- CSV/JSON parsers depending on BOM handling.
- Native shell tools checking line endings.
- Git `core.autocrlf` or `.gitattributes` during checkout.

### 18.1. Keep repository contracts explicit

For cross-platform PowerShell 7+:

- Scripts with shebangs: UTF-8 without BOM and LF.
- Data files: encoding/newline per defined protocol.
- Avoid relying on editors silently toggling CRLF/LF.
- Test checkouts across Windows/Linux/macOS.
- Never rewrite an entire repo just because one script had a BOM; keep changes scoped and reviewed.

### 18.2. `>` with native output varies across versions

In PowerShell 7.4+, native stdout redirection preserves raw byte streams in certain scenarios. Older versions may pass output through text decoding/re-encoding.

**Never claim** `native.exe > file.bin` is always byte-for-byte across all PowerShell versions. For critical binary payloads, use binary stream APIs and verify hashes on a pinned engine.

## 19. Object pipelines vs. native text pipelines

PowerShell primarily passes **objects** between cmdlets:

```powershell
Get-ChildItem -File |
    Where-Object { $_.Length -gt 1024 } |
    Select-Object Name, Length
```

Native commands normally exchange **bytes/text** via stdin/stdout and exit codes:

```powershell
# Illustrative only if the native executable exists and is trusted.
# & $nativeTool --list
```

### 19.1. `|` does not turn native output into structured .NET objects

When a native process prints JSON text, PowerShell does not automatically parse lines into `Name/Length` objects. Parse explicitly per protocol (e.g., `ConvertFrom-Json`), checking encoding, exit code, and output completeness.

### 19.2. Never parse `Format-Table`

```powershell
Get-Process | Format-Table Name, Id
```

`Format-Table` is for human display, not machine-readable serialization. For CI consumers, use `Select-Object`, `ConvertTo-Json`, contracted CSV, or an explicit data API.

### 19.3. JSON also needs a contract

Key details to watch:

- `ConvertTo-Json` has `-Depth`; deep objects can be truncated/simplified depending on version and warnings.
- Dates/times and numbers can serialize differently depending on input types.
- One tool may expect a single JSON document while another expects NDJSON.
- Newlines inside strings must never be treated as record boundaries.
- Output file encoding must be explicit if downstream consumers require it.

## 20. Locale, culture, dates/times, and numbers

A PowerShell script can run under different cultures:

```powershell
[Globalization.CultureInfo]::CurrentCulture.Name
[Globalization.CultureInfo]::CurrentUICulture.Name
[TimeZoneInfo]::Local.Id
```

Differences impact:

- Decimal number formatting and separators.
- Date/time strings, month/day order, and timezones.
- Culture-sensitive sorting/collation.
- Native tool message/output localization.
- How programs read/write CSV.

### 20.1. Never use default formatting as a protocol

Instead of serializing timestamps using local culture, choose an explicit standard such as UTC ISO 8601:

```powershell
[DateTimeOffset]::UtcNow.ToString('o', [Globalization.CultureInfo]::InvariantCulture)
```

Store timestamps in consistent formats with explicit timezones, avoiding UI-localized day/month names.

### 20.2. Comparisons and sorting

PowerShell string comparisons have specific case/culture semantics. For machine identifier keys, use **ordinal comparison** via .NET APIs rather than culture-sensitive sorting.

When respecting user linguistic conventions, specify the intended culture. **Never force ordinal sorting onto natural-language UIs** claiming it is universally right.

## 21. Execute, read, and write permissions across OSes

Windows and Unix-like OSes use different permission models:

| Concept | Windows | Linux/macOS |
| --- | --- | --- |
| File ACL | NTFS/Windows DACL/ACE, inherited permissions. | POSIX mode bits, optional filesystem ACLs. |
| Executable file | File type/extension, policy, and OS launcher. | Execute bit, interpreter/shebang, mount policy. |
| Directory traversal | DACL rights, plus share permissions over SMB. | Directory search/execute permission. |
| Elevated privilege | UAC/admin token, user rights. | UID/GID, sudo/capabilities/policies. |
| Script policy | Windows PowerShell execution policy and other controls. | Kernel exec permission and policy; PowerShell execution policy differs. |

`Test-Path` checks existence/visibility at that instant, not whether an executable can actually run.

### 21.1. A readable `.ps1` isn't automatically directly executable

On Linux:

- `pwsh -File script.ps1` requires the engine to **read** the file.
- `./script.ps1` also needs **execute permission, a valid shebang, and an exec-permitting mount**.

On Windows, `.ps1` does not behave like `.exe` by default; invocation through the PowerShell engine/host is what must be checked.

### 21.2. Never adjust permissions recklessly

Avoid `chmod -R 777`, disabling execution policy machine-wide, or running as Administrator/root just to get a test passing. First identify which file lacks permission and which account runs the job.

### 21.3. Symbolic links and reparse points

On Unix, symbolic links are common and obey target permissions; on Windows, symlinks/reparse points have their own permissions/policies. A path traversing a symlink can escape the project directory.

If a script runs privileged or handles untrusted input, never validate paths with a single string prefix check; use OS/path APIs, directory ownership checks, and race protections.

## 22. Registry, certificates, and non-1:1 providers

PowerShell providers make syntax look familiar:

```powershell
Get-PSDrive
Get-PSProvider
```

Yet the backing data varies across OSes.

### 22.1. Windows Registry

Windows has registry paths like:

```powershell
# Only exists in Windows PowerShell / PowerShell on Windows when provider is available.
# Get-Item -LiteralPath 'HKLM:\SOFTWARE'
```

There is no Windows Registry equivalent on Linux/macOS where `HKLM:` works identically. Scripts reading Windows configs from the registry need **platform branching or a portable config mechanism**.

### 22.2. Certificate stores

Windows certificate stores differ in layout and trust sources from Linux/macOS. PowerShell's `Cert:` provider and .NET certificate APIs vary in availability and semantics by OS.

Never map `Cert:\LocalMachine\My` straight to `/etc/ssl/certs` assuming equivalent permissions, trust anchors, keys, and APIs.

### 22.3. Service/process/firewall cmdlets

`Get-Service`, `Restart-Service`, `Get-NetTCPConnection`, `Get-WinEvent`, `Get-CimInstance`, and modules like `NetSecurity` vary across OS and PowerShell versions. Windows-only cmdlets do not magically appear on Linux/macOS just because `pwsh` is installed.

**Check real capabilities**:

```powershell
Get-Command Get-CimInstance -ErrorAction SilentlyContinue
Get-Command Get-Service -ErrorAction SilentlyContinue
```

Even command existence does not guarantee the backing OS API or permissions support the operation.

## 23. WMI, CIM, and platform-dependent management APIs

Windows PowerShell 5.1 includes legacy WMI cmdlets/mechanisms; PowerShell 7 and non-Windows differ in availability. Never use `Get-WmiObject` as a portable command.

Instead of forcing all OSes through one Windows-only cmdlet, clarify the goal:

- Need **CPU/RAM info**? Use a tested cross-platform .NET API or module, noting metric and container-scope differences.
- Need **service lists**? Windows SCM, systemd, and launchd are separate service managers.
- Need **event logs**? Windows Event Log, journald, and macOS Unified Logging use distinct mechanisms.
- Need **process lists**? `Get-Process` works cross-platform to a degree, though properties/permissions differ.

Seeing an API in editor autocomplete **does not prove** it returns the same schema or semantics on all three OSes.

## 24. Opening URLs, files, and GUI applications

Windows habit:

```powershell
# Windows-specific behavior:
# Start-Process 'C:\Reports\report.html'
```

Never assume opening a file with a default GUI app works identically on Linux desktops, macOS, containers, or headless servers.

- Windows relies on ShellExecute/file associations.
- macOS uses Launch Services and tools like `open` when a desktop session exists.
- Linux desktops may have `xdg-open`, whereas servers/containers usually lack GUIs or session buses.
- PowerShell `Start-Process` features/behaviors differ on Unix-like systems.

### 24.1. Separate "file processing" from "opening GUI"

If the goal is reading, parsing, converting, or uploading, use **headless APIs**. Only launch a GUI when business requirements genuinely require user interaction and a desktop session is verified.

### 24.2. Never rely on CMD `start`

In CMD, `start` is a builtin with quirky grammar (the title argument); in PowerShell, `Start-Process` is a cmdlet with a different contract; on Unix, `start` is not a universal standard command.

A portable script cannot simply swap casing among `start`, `Start-Process`, `open`, and `xdg-open`.

## 25. Spawning processes: parents, children, and cancellation

PowerShell normally invokes native executables as:

```powershell
# Only when the tool exists and is verified:
# & $tool @arguments
# $exitCode = $LASTEXITCODE
```

`.NET System.Diagnostics.Process` or `Start-Process` can be used when configuring stdin/stdout/stderr, environment, CWD, and timeouts.

### 25.1. Control working directory

A child running in an unexpected CWD misreads relative paths. In process APIs, set `WorkingDirectory` explicitly to the project directory or pass absolute operand paths.

**Script path, executable path, and working directory are three separate things.**

### 25.2. Stopping a direct child does not always stop the process tree

- Linux/Unix use process groups/sessions, cgroups, and signal semantics.
- Windows uses console control events, Job Objects, and process handles.
- `.NET Process.Kill()` overloads/semantics vary by version; `Kill(entireProcessTree: true)` is not a persistent cgroup or Job Object.
- `Stop-Process` targets the specified process, not automatically all descendants.

Never kill programs by user-supplied process name/PID on shared hosts. To manage an entire job lifecycle, create **owned process groups/jobs** at spawn time or use a supervisor.

### 25.3. `Start-Process -Wait` and `$proc.WaitForExit()` can differ

Certain behaviors of `Start-Process -Wait` and .NET `Process.WaitForExit` diverge around descendant processes. When managing subprocess trees, test the **exact API, version, and OS** rather than guessing from the word "wait."

## 26. Remote PowerShell over SSH and WSMan

PowerShell supports remoting, yet **transports and server setup** differ.

### 26.1. SSH-based PowerShell remoting

In supporting PowerShell 7 environments, SSH transport can run PowerShell remoting over SSH. This requires:

- Compatible OpenSSH server and SSH client.
- PowerShell subsystem configured on the host.
- Authentication/authorization/host keys.
- Version/protocol compatibility.
- Account, filesystem, environment, and execution-context permissions.

A successful SSH login **does not automatically mean** the PowerShell remoting subsystem is configured.

### 26.2. WSMan/WinRM

On Windows, traditional PowerShell remoting uses WSMan/WinRM. Do not assume a Linux/macOS host provides the same server transport, endpoints, and policies by default.

For portable scripting over SSH, clarify:

- Running **locally** or **remotely**?
- Is the remote shell `/bin/sh`, `bash`, CMD, Windows PowerShell, or `pwsh`?
- Which environment variables does the SSH server forward?
- Is there a TTY or interactive profile?
- On **which machine** are file paths resolved?
- Through which transport are output encoding and exit statuses serialized?

### 26.3. Never embed passwords on the command line

Credentials in argv, command strings, or logs leak through process listings, telemetry, and history. Use key-based authentication, secret managers, OS credential stores, and organization-managed remoting APIs.

## 27. Scheduled automation: each OS has its own scheduler

| Platform | Common scheduler/manager | Things to watch |
| --- | --- | --- |
| Windows | Task Scheduler, Windows Service, CI agent. | Account/logon rights, working dir, 5.1 vs. 7, execution policy. |
| Linux | cron, systemd timer/service, container orchestrator. | Non-interactive shell, minimal PATH, permissions, stdout/stderr. |
| macOS | launchd and system launch mechanisms. | User vs. system domain, GUI session, environment, sandbox. |
| Cross-platform CI | Runner/container jobs. | Pinned tool versions, OS matrix, secrets, artifacts/encoding. |

### 27.1. Scheduler executable paths

Never assume a scheduler finds `pwsh` like an interactive terminal. When deploying:

- Specify the absolute path to the installed `pwsh`.
- Pass `-NoProfile -NonInteractive -File ...` per version/host.
- Set working directory and config files explicitly.
- Run under a least-privilege service account.
- Capture stdout/stderr and return codes.
- Configure timeouts, retry policies, and overlap prevention for shared resources.

### 27.2. Never confuse "triggered" with "succeeded"

A task can trigger cleanly yet PowerShell fails to start, a module fails to import, a native tool exits nonzero, or an artifact isn't written. Monitor **exit status and business outcomes**, not just schedule triggers.

### 27.3. Cron/systemd/launchd do not share interactive environments

Never depend on `.bashrc`, `$PROFILE`, or an interactive `PATH` expecting schedulers to load them. Declare environment variables explicitly in the process/job configuration.

## 28. PowerShell in Linux containers and WSL

PowerShell 7 can run inside Linux container images and inside WSL distros with `pwsh` installed.

### 28.1. Containers impose many constraints

- Images may lack native shells, compilers, or diagnostic utilities.
- Container processes run with different UIDs/permissions than the host.
- Filesystem paths and volume mounts differ.
- PID namespaces and PID 1 signal handling require design.
- `PATH`, `$HOME`, locale/encoding, and certificate stores may be minimal.
- Host network/USB/desktop APIs are not automatically exposed inside containers.

If a script runs on a Linux laptop yet fails in a Linux container, that isn't necessarily a PowerShell bug: **the container is a different environment**.

### 28.2. WSL does not turn Windows PowerShell into Linux

Two common patterns are easily confused:

1. Running `pwsh` **inside a Linux distro**: PowerShell is a Linux process, `$IsLinux` is normally true.
2. Running `pwsh.exe`/`powershell.exe` **on Windows** and calling `wsl.exe`: the PowerShell process itself remains a Windows process.

`C:\...` and `/mnt/c/...` path translation follows WSL rules; never simply replace `\` with `/` assuming every path works.

### 28.3. When managing the host OS, never assume container privileges

Root inside a container does not guarantee root on the host; user namespaces, mounts, security profiles, macOS virtualization, and Windows isolation alter access.

Never elevate container privileges solely because a script failed to locate a host executable or file.

## 29. Designing a portable PowerShell script

The template below targets PowerShell 7+ on Windows/Linux/macOS. It:

- Verifies engine version.
- Locates project directories from **script location**, not CWD.
- Reads a UTF-8 file with explicit encoding.
- Avoids native dependencies when unnecessary.
- Uses `-LiteralPath` so wildcards in filenames do not expand.
- Uses controlled error exit codes.

```powershell
#requires -Version 7.0

[CmdletBinding()]
param(
    [string]$InputName = 'input.txt'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Invoke-PortableRead {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$Root,

        [Parameter(Mandatory)]
        [string]$FileName
    )

    # Demo: accept only a filename, rejecting path segments from either OS.
    if ([string]::IsNullOrWhiteSpace($FileName) -or
        $FileName -in @('.', '..') -or
        $FileName.Contains('/') -or
        $FileName.Contains('\') -or
        [IO.Path]::GetFileName($FileName) -cne $FileName) {
        throw 'InputName must be a file name without path segments'
    }

    $inputPath = Join-Path -Path $Root -ChildPath $FileName

    if (-not (Test-Path -LiteralPath $inputPath -PathType Leaf)) {
        throw "Input file is missing: $inputPath"
    }

    $rawText = Get-Content -LiteralPath $inputPath -Raw -Encoding UTF8
    if ($null -eq $rawText) { $rawText = '' }

    $platformName = 'macOS'
    if ($IsWindows) { $platformName = 'Windows' }
    elseif ($IsLinux) { $platformName = 'Linux' }

    [pscustomobject]@{
        Platform  = $platformName
        InputName = $FileName
        Chars     = $rawText.Length
        IsEmpty   = ($rawText.Length -eq 0)
    }
}

try {
    if ([string]::IsNullOrWhiteSpace($PSScriptRoot)) {
        throw 'Run this example from a .ps1 script file'
    }

    $result = Invoke-PortableRead -Root $PSScriptRoot -FileName $InputName
    $result | Format-List
    exit 0
}
catch {
    # Avoid throwing another terminating error due to $ErrorActionPreference='Stop'.
    [Console]::Error.WriteLine($_.ToString())
    exit 1
}
```

### 29.1. The template is only a starting point

It **does not** fully protect against symlink/path-race attacks or files changing between `Test-Path` and `Get-Content`. For untrusted inputs or privileged execution, design stronger security controls: canonical path checks, directory trust, safe open APIs, and input limits.

When data must be preserved **byte-for-byte**, avoid `Get-Content -Raw -Encoding UTF8`: use byte APIs and a strict decoder when the protocol specifies UTF-8.

### 29.2. Why require `-Version 7.0`

The lesson targets a baseline available across Windows/Linux/macOS. To support Windows PowerShell 5.1, test syntax and encoding separately and replace missing APIs/features. Never delete `#requires` to "backport" without running tests on the older engine.

### 29.3. Why is `Format-List` acceptable at the end here?

This demo script outputs readable info for learners rather than a machine-readable JSON protocol. In CI needing stable parsing, replace it with `ConvertTo-Json` using an explicit `-Depth` and encoding/version contract; never parse `Format-List` output text.

## 30. Pattern for safely calling native tools in PowerShell

A function invoking a trusted native executable, passing **separate argument elements**, and checking the exit code immediately:

```powershell
function Invoke-CheckedNative {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$Executable,

        [string[]]$ArgumentList = @()
    )

    $command = Get-Command -Name $Executable `
        -CommandType Application -ErrorAction Stop

    # Allow only the verified application command itself.
    & $command.Source @ArgumentList
    $code = $LASTEXITCODE

    if ($code -ne 0) {
        throw "Native command failed with exit code $code"
    }
}
```

### 30.1. Additions needed for production

- `Get-Command` over PATH can resolve executables shadowed by untrusted directories; **absolute path/trust validation** is still necessary.
- If `Get-Command` returns multiple items, pick one deterministically and safely.
- CLIs may treat filenames starting with `-` as options.
- If the target is `.cmd`/`.bat` or a legacy parser, argument arrays still face Windows parsing limits.
- Native stdout/stderr have their own encodings and volumes; enforce buffers and deadlines.
- Some commands use nonzero exit codes for valid business outcomes; define a per-executable success-code policy.
- Never print raw argv/env containing credentials to logs.

## 31. CI matrix: verify instead of guessing

A portable script must be tested across **all claimed target systems**, not just a Windows dev box.

| Test layer | Windows | Linux | macOS |
| --- | --- | --- | --- |
| `pwsh` version | Exact PowerShell 7/architecture. | Exact PowerShell 7 and distro. | Exact PowerShell 7 and x64/arm64. |
| Parser/scripts | `#requires`, modules. | Shebang/LF/permissions if executed directly. | Shebang/LF/permissions if executed directly. |
| Paths | Drive letters/ACLs/case settings. | Mount paths/permissions/casing. | APFS casing/normalization/symlinks. |
| Environment | `PATH` `;`, `PATHEXT`. | `PATH` `:`, locale. | `PATH` `:`, launchd env. |
| Native args | Win32 command line, `.bat`/`.cmd`. | POSIX argv/ELF. | POSIX argv/Mach-O. |
| Encoding | Legacy native code pages. | UTF-8 locale/tool output. | UTF-8/locale/tool output. |
| Modules | Windows-only APIs may exist. | Module compatibility. | Module compatibility. |
| Processes | Job Objects, console events. | Signals, groups/cgroups. | Signals, launchd. |
| Schedulers | Task Scheduler. | cron/systemd. | launchd. |
| Security | UAC/DACLs/code-signing. | UID/GID/mounts/noexec. | UID/GID/TCC/Gatekeeper. |

### 31.1. Inputs that uncover portability bugs

- Paths with spaces.
- Filenames like `[draft] final.txt` used **literally**.
- Vietnamese Unicode and emoji.
- Filenames differing only by case.
- Leading `-` in filenames passed to native CLIs.
- Empty arguments.
- Paths traversing symlinks.
- Files in UTF-8 without BOM, UTF-8 with BOM, CRLF, and LF.
- Missing native dependency on PATH.
- Permission denied and missing files.
- Native command returning nonzero.
- Running with `-NoProfile`, headless, in CI/containers.
- Localized date/decimal settings.
- Tools emitting large stdout or warnings on stderr.

### 31.2. One matrix cannot cover every possible combination

Windows has multiple editions, Linux has many distros, and macOS has multiple architectures/versions. Select a **deliberate support matrix** and pin real versions; clearly document untested environments instead of claiming "runs everywhere."

## 32. Diagnosing failures in portable scripts

### Scenario 1: Works on Windows, Linux says module not found

Check:

1. Is the script running the right `pwsh` version?
2. Is the module present on the Linux runner's `PSModulePath`?
3. Does the module contain Windows-specific cmdlets/assemblies?
4. Does importing the module have native dependencies?
5. Are module/project manifests and versions pinned?
6. Is it importing from an untrusted directory or relying on `$PROFILE`?

Do not just add executable directories to `PATH`, as module search is a separate layer.

### Scenario 2: Path works on Windows, Linux says nonexistent

Check:

- Filename casing in Git/filesystem.
- `$PSScriptRoot` vs. `Get-Location`.
- `Join-Path` vs. string concatenation.
- `-Path` wildcard vs. `-LiteralPath`.
- Symlinks/mounts/permissions.
- Whether the file was actually checked out or generated.
- Whether the path goes to a **native Linux tool** or a PowerShell provider.

### Scenario 3: Vietnamese text gets corrupted

Check:

- Source file bytes for BOM and encoding.
- Whether the engine is Windows PowerShell 5.1 or PowerShell 7.
- Which encoding the native executable writes to stdout.
- Whether output went through text redirection/re-encoding.
- Whether only terminal rendering is broken or bytes already turned into `?`.
- Whether consumers enforce strict UTF-8 or locale encoding.
- Whether raw bytes must be preserved instead of decoded text.

### Scenario 4: `Get-Command tool` succeeds yet child fails

Check:

- Alias/function/application precedence.
- Command's absolute path/source.
- Native tool version.
- PATH shadowing.
- Whether Windows dropped quotes/empty strings from arguments.
- Whether CLI option parser/flags differ across GNU/BSD/Windows.
- Missing DLL/ELF loader dependencies.
- Exit status and permissions.

### Scenario 5: Runs in terminal yet fails under scheduler

Check:

- Does the scheduler call `powershell.exe` or `pwsh`?
- Account/service identity.
- `PATH`, `PSModulePath`, `$HOME`, `CWD`.
- `-NoProfile`/Windows execution policy.
- Credential availability.
- Lack of terminal/GUI or interactive input.
- Output and log encodings.
- Timeouts, exit statuses, and where files were written.

## 33. Anti-patterns to avoid

| Anti-pattern | Why unportable/unsafe | Better approach |
| --- | --- | --- |
| Hardcoding `C:\Users\...` in shared logic | Does not exist on Unix. | `$HOME`, `$PSScriptRoot`, `Join-Path`. |
| Joining `$PATH` with `;` on every OS | Linux/macOS normally use `:`. | `[IO.Path]::PathSeparator`. |
| Assuming `ls` is GNU `ls` in PowerShell | Often aliases `Get-ChildItem`. | `Get-Command -All`, explicit cmdlet, or native path. |
| Calling `Get-WmiObject` on all OSes | Windows/legacy dependent. | Platform capability branch. |
| Assuming filenames match case-insensitively on Linux | Linux FS is normally case-sensitive. | Consistent casing in repo. |
| Passing `[ ]` filenames to `-Path` | Triggers wildcard expansion. | `-LiteralPath` for concrete paths. |
| `Invoke-Expression` with filenames | Parses data as code. | `& $exe @args`, validate CLI options. |
| Assuming `Start-Process -ArgumentList` preserves boundaries | Has version/quoting nuances. | Integration-test argv, use appropriate API. |
| Relying on default encoding for artifacts | PS 5.1 and 7 differ. | Explicit encoding/byte protocol. |
| Using UTF-8 BOM for Unix shebangs | BOM hides `#!`. | UTF-8 without BOM + LF when using shebangs. |
| Testing only on Windows dev machine | Misses casing, POSIX permissions, native flags. | CI matrix across Windows/Linux/macOS. |
| Editing User/Machine PATH to fix one job | Impacts other processes, hard to roll back. | Process/job-scoped configuration. |
| Enabling system-wide policy bypass | Doesn't solve real permission/module deps. | Diagnose exact layer and follow official policy. |
| Logging all of `Get-ChildItem Env:` | Can leak tokens and sensitive paths. | Log variable names/masked metadata. |
| Assuming `Get-Process` returns identical properties everywhere | OS APIs/permissions differ. | Check capabilities and schemas. |
| Using `Stop-Process -Name python` for cleanup | Kills unrelated processes outside the job. | Track process handles/ownership. |
| `Format-Table` then parsing output | Presentation format is unstable. | Tested objects/JSON/schemas. |
| Relying on personal profile in CI | Profiles are normally skipped. | Project/toolchain config + `-NoProfile`. |

## 34. Checklist before declaring a PowerShell script portable

- [ ] Decided between PowerShell 7+ baseline or supporting Windows PowerShell 5.1 too?
- [ ] Documented supported engine version, PSEdition, OSes, and architectures?
- [ ] Used `$IsWindows`/`$IsLinux`/`$IsMacOS` where appropriate?
- [ ] Resolved executables and modules via `Get-Command`/`Get-Module`?
- [ ] Avoided relying on aliases for native commands?
- [ ] Used the proper per-OS path-list separator for `PATH`?
- [ ] Avoided prepending untrusted directories to PATH?
- [ ] Kept `PSModulePath` distinct from executable PATH?
- [ ] Built file paths with `Join-Path` and `-LiteralPath` where applicable?
- [ ] Avoided assuming CWD equals the script directory?
- [ ] Avoided assuming filesystems are case-insensitive everywhere?
- [ ] Handled symlinks, permissions, and filename restrictions?
- [ ] Kept Windows Registry/WMI/SCM cmdlets out of Unix code paths?
- [ ] Applied execution policy only within its Windows scope?
- [ ] Saved shebang scripts as UTF-8 without BOM, LF, with Unix execute bit?
- [ ] Never interpolated untrusted input into `-Command`, `cmd /c`, or `Invoke-Expression`?
- [ ] Tested native arguments with quotes, spaces, empty strings, and Unicode?
- [ ] Checked `$LASTEXITCODE` immediately after native calls per contract?
- [ ] Distinguished cmdlet non-terminating errors from native exit codes?
- [ ] Defined file/stdout/stderr encodings and newlines?
- [ ] Kept binary streams out of text decoding when exact bytes matter?
- [ ] Used explicit culture/timezone for date/time/decimal serialization?
- [ ] Configured `pwsh -NoProfile`, explicit env, and working dir in scheduler/CI?
- [ ] Managed timeouts/child processes without killing unrelated apps?
- [ ] Built a CI matrix across Windows/Linux/macOS and supported versions?
- [ ] Tested from a clean, low-privilege environment without personal profiles?
- [ ] Logged useful diagnostics without leaking secrets?
- [ ] Defined rollback and handling when a module/native tool lacks OS support?

## 35. Practice exercises

### Exercise A — Identifying edition and OS

In an authorized PowerShell 7 environment, inspect `$PSVersionTable`, `$IsWindows`, `$IsLinux`, `$IsMacOS`, and `$PSHOME`. Which values identify the **engine**, the **host OS**, and the **engine directory**?

### Exercise B — Two PowerShells on Windows

Explain the difference between `powershell.exe` and `pwsh.exe` when both exist on Windows. Which edition does a Scheduled Task run if its command is `powershell.exe`? How do you confirm without guessing?

### Exercise C — `Get-Command` vs. aliases

In PowerShell, inspect `Get-Command ls -All`, `Get-Command where -All`, and `Get-Command curl -All`. Why doesn't a matching name guarantee GNU `ls` or Windows `where.exe`?

### Exercise D — Join-Path

Construct a logical path from `$HOME`, directory `reports`, and file `Báo cáo Q4.csv` using `Join-Path`. Why is manual `"$HOME\reports\..."` unsuitable as a contract for native Unix tools?

### Exercise E — Separators

Read `[IO.Path]::DirectorySeparatorChar` and `[IO.Path]::PathSeparator` on a real platform. What is each character used for? Give an example failure from joining PATH with `;` on Linux.

### Exercise F — Case sensitivity

A repo contains `Config.JSON`, and a script opens `config.json`. Why might the failure appear only on Linux? Does PowerShell's case-insensitive `-eq` make the filesystem ignore case differences?

### Exercise G — LiteralPath

A file is named `[draft] final.txt`. Why can `Get-Content -Path` interpret square brackets as wildcards, while `-LiteralPath` is usually better?

### Exercise H — Working directory

A script reads `./config.json`. Under Task Scheduler or cron, the file goes missing. Use `$PSScriptRoot` and `Join-Path` to locate a file next to the script; explain when `$PSScriptRoot` can be empty.

### Exercise I — Environment casing

Compare `Path` and `PATH` environment variable names on Windows and Linux. Why can a case-insensitive PowerShell hashtable fail to model a Linux environment?

### Exercise J — Process-scoped PATH

Write a `try/finally` block temporarily prepending `$HOME/tools` to `$env:PATH` for the current process using `[IO.Path]::PathSeparator`, then restoring it. Why should you avoid `setx PATH` or editing User/Machine PATH to test?

### Exercise K — PSModulePath

A module isn't found on Linux even though `pwsh` is on PATH. Diagnose `PSModulePath`, module manifest, binary dependencies, and PowerShell editions. Why isn't adding the module folder to executable PATH enough?

### Exercise L — Profiles

Inspect `$PROFILE` and `$PROFILE.CurrentUserAllHosts`. Explain why profiles differ by engine/host/OS and why CI scripts must run independently of personal profiles.

### Exercise M — Execution policy

Distinguish Windows execution policy from Unix execute bits/shebangs. Why won't `Set-ExecutionPolicy` fix a Linux file lacking execute permission or a Windows-only module?

### Exercise N — Shebang and BOM

A `.ps1` file has `#!/usr/bin/env pwsh` yet is saved as UTF-8 with BOM and CRLF. What errors can appear when executed directly on Unix? Why might `pwsh -File` behave differently? If Windows PowerShell 5.1 support is needed, what encoding conflict arises?

### Exercise O — Native arguments

Design a test passing an empty string, `a"b`, `a b`, `alpha&beta`, and Unicode to an argv-inspecting child. Compare PS7.3+ with Windows PowerShell 5.1; why can't you rely solely on logged command strings?

### Exercise P — CMD batch and PowerShell

A `.cmd` script receives filenames containing `&`, `%`, and `!` from PowerShell. Why do argument arrays still require checking the CMD parsing boundary? Why is `Invoke-Expression` a much more dangerous choice?

### Exercise Q — Exit status

A native tool returns exit code 2 while stdout contains data. Why are `$?` and stdout insufficient to judge job success? Write a pattern capturing `$LASTEXITCODE` immediately after native invocation.

### Exercise R — Bytes and text

A tool writes bytes `00`, `0D 0A`, and `FF` to stdout. Why can't this be assumed valid UTF-8 text? Compare `Get-Content -Raw -Encoding UTF8` with `[IO.File]::ReadAllBytes`.

### Exercise S — Windows PowerShell 5.1 encoding

Explain why `>` can emit UTF-16LE in Windows PowerShell 5.1 while PowerShell 7 uses a different default. Which API/config should you pick for artifacts requiring UTF-8 without BOM?

### Exercise T — Culture and timezone

A CSV stores `1.5` and a UTC timestamp. If a job runs under a comma-decimal culture and a local timezone, how must serializer/deserializer contracts be defined to avoid misinterpretation?

### Exercise U — Windows-only providers

A script uses `HKLM:`, `Get-WmiObject`, and `Get-WinEvent` and is run on macOS. Which parts are non-portable? Propose separating platform-specific adapters or capability checks.

### Exercise V — Schedulers

Compare jobs invoking `pwsh` from Windows Task Scheduler, Linux cron, and macOS launchd. How must executable path, account, working dir, environment, and logging/exit codes be configured?

### Exercise W — WSL and containers

Distinguish `pwsh` running inside WSL Linux from `pwsh.exe` on Windows invoking `wsl.exe`. Do `$IsLinux`/`$IsWindows`, path formats, and access rights match between the two processes?

### Exercise X — Security

A service script has a directory writable by multiple users in `$env:PATH`. What is executable shadowing risk? Why do absolute paths, directory permissions, and dependency verification matter more than `Get-Command`?

### Exercise Y — Comprehensive case study

A team wants **one PowerShell automation** for Windows laptops, Linux CI, and macOS developer machines. The current script invokes `powershell.exe`, hardcodes `C:\Temp`, calls `where`, `Get-WmiObject`, `Start-Process -ArgumentList`, writes reports with `>`, and relies on a personal profile.

Propose an improvement plan:

1. Adopt PowerShell 7+ baseline.
2. Use `$PSVersionTable` and `$IsWindows`/`$IsLinux`/`$IsMacOS`.
3. Separate OS-specific capabilities from shared logic.
4. Normalize paths with `Join-Path`, `$PSScriptRoot`, and `-LiteralPath`.
5. Pick safe temporary paths and permissions.
6. Verify native executable/module versions and trusted sources.
7. Pass argv as lists and test quotes/empty strings/Unicode.
8. Define UTF-8 encoding, BOM, and newline policies.
9. Check `$LASTEXITCODE`/PowerShell errors per command type.
10. Run a CI matrix across all three OSes without loading profiles.
11. Integrate logging, secrets redaction, timeouts, and rollback.

Explain why "PowerShell supports three OSes" **is not enough to prove** the script above is portable.

**Expected learning outcome:** learners distinguish **Windows PowerShell 5.1 from PowerShell 7+**, separate engine from operating system; write scripts with `Join-Path`, `$PSScriptRoot`, `-LiteralPath`, proper casing/permissions; scope `PATH`, `PSModulePath`, `$PROFILE`, and execution policy appropriately; invoke native commands and check `$LASTEXITCODE` safely; preserve Unicode/bytes/line endings and keep Windows-only modules off shared paths; and establish a Windows/Linux/macOS CI matrix while diagnosing environment, scheduler, or launcher-induced behavior shifts.
