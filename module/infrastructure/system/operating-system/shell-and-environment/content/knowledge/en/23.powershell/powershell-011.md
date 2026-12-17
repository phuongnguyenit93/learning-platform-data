# Distinguishing Windows PowerShell and Cross-Platform PowerShell

A `.ps1` script may run cleanly in **Windows PowerShell 5.1** yet fail when opened in **PowerShell 7+**. Conversely, a script using newer PowerShell 7 syntax may fail to parse in Windows PowerShell 5.1, even on the exact same Windows machine. When moving scripts to Linux or macOS, further differences emerge in paths, filesystems, OS command suites, text encoding, modules, and native tools.

The root cause is that **Windows PowerShell** and **cross-platform PowerShell** are two related yet **distinct product lines**:

- **Windows PowerShell 5.1**: the classic Windows-only PowerShell line built on **.NET Framework**, typically launched via `powershell.exe`.
- **PowerShell 7+**: the modern PowerShell line built on cross-platform **.NET**, running on Windows, Linux, and macOS, launched via `pwsh` (commonly `pwsh.exe` on Windows). It inherits much of the syntax and core cmdlets, yet does not guarantee compatibility with every Windows PowerShell module, API, or legacy behavior.

This lesson belongs to the **PowerShell** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, focused on mastering command-line environments, paths, quoting, environment variables, I/O streams, pipelines, exit codes, and safe automation. Its goal is **identifying the exact running runtime, choosing compatible scripting patterns, and verifying cross-platform compatibility**, rather than guessing from terminal icons or the `.ps1` file extension.

## 1. Distinguish the Terms Before Comparing Features

In technical writing, three phrases are frequently conflated:

| Term | Exact Meaning | Do Not Confuse With |
| --- | --- | --- |
| **Windows PowerShell** | The 5.1 (and historical) line tied to Windows and .NET Framework. | Not a generic name for any PowerShell running on Windows. |
| **PowerShell 7+** | The modern PowerShell line built on modern .NET supporting multiple platforms. | Not Bash, zsh, or CMD merely because it runs on Linux/macOS. |
| **PowerShell on Windows** | Could be Windows PowerShell **or** PowerShell 7+ installed on Windows. | Insufficient to identify edition or runtime. |

Therefore, saying "running PowerShell on Windows" **does not answer** whether the process uses `.NET Framework` or `.NET`, supports PowerShell 7 syntax, or loads specific modules.

### 1.1. Two Executables on Windows

In environments where both lines are installed:

```powershell
# Windows PowerShell 5.1 (when present on Windows):
powershell.exe -NoProfile -Command '$PSVersionTable'

# PowerShell 7+ (if installed and on PATH):
pwsh.exe -NoProfile -Command '$PSVersionTable'
```

`-NoProfile` only skips loading PowerShell startup profiles. It **creates no sandbox**, alters no permissions, and disables no security policies.

If `pwsh.exe` is missing, **do not conclude Windows PowerShell is broken**: PowerShell 7+ is typically installed or provisioned separately depending on host policy and Windows edition. Similarly, `powershell.exe` being absent on Linux/macOS does not imply `pwsh` is missing.

### 1.2. On Linux and macOS

When PowerShell 7+ is installed via a supported method:

```bash
pwsh
```

`pwsh` launches interactive PowerShell; it is **not** a Bash builtin. Once inside PowerShell, inspect the runtime using PowerShell syntax such as `$PSVersionTable` rather than Bash syntax.

Whether PowerShell 7+ is installed on Linux/macOS depends on the environment; never assume `pwsh` exists solely because a terminal is open.

## 2. Platform and Architecture Comparison Table

| Criterion | Windows PowerShell 5.1 | PowerShell 7+ |
| --- | --- | --- |
| Operating systems | **Windows**. | **Windows, Linux, macOS**, with distribution/architecture support varying by release. |
| Runtime | **.NET Framework**. | Modern cross-platform **.NET**. |
| Primary executable | `powershell.exe`. | `pwsh` / `pwsh.exe`. |
| Typical Edition | `Desktop`. | `Core`. |
| Major version | `5.1`. | `7.x` and corresponding branches. |
| Module ecosystem | Modules built for Windows PowerShell and legacy Windows tooling. | Modules compatible with modern PowerShell/.NET, including many shared modules. |
| Classic GUI/Windows APIs | Access to .NET Framework/Windows APIs as supported by environment. | Only when matching modules/APIs exist; Windows-only features **do not become cross-platform**. |
| Newer language syntax | **Lacks** PowerShell 7 language additions. | Includes newer language operators and cmdlets. |
| Default text encoding | Legacy defaults vary across commands, frequently UTF-16LE/ANSI/BOM. | More consistently UTF-8 across many operations, still check cmdlet and version. |
| Native command passing | Legacy mechanism with quoting limits. | Improved, notably native argument passing modes in newer 7.x builds. |
| Installation on Windows | Typically built in as a Windows component depending on OS/config. | Typically installed and updated **side-by-side**, not replacing 5.1 by default. |
| Update lifecycle | Tied to Windows/.NET Framework component and Windows support policies. | Separate PowerShell/.NET release channels; check official lifecycle schedules. |

Do not read this table as a promise that **every** PowerShell 7 version supports **every** Linux/macOS distro, or that every Windows PowerShell module runs under PowerShell 7 on Windows. Compatibility depends on version, runtime, OS, and module maintainers.

### 2.1. `.NET Framework` and `.NET` Are Not Two Names for One Runtime

Windows PowerShell 5.1 runs on **.NET Framework**; assemblies compiled for it may depend on Windows Registry, WMI, COM, Windows Forms, WPF, or Windows-only DLLs.

PowerShell 7+ runs on modern **.NET**. That runtime offers cross-platform APIs, yet:

- An assembly built solely against legacy **.NET Framework** may fail to load directly in modern `.NET`.
- A .NET API may exist yet be supported only on Windows.
- A PowerShell module using only portable cmdlets/scripts can run cleanly on both lines.
- Another module may work on Windows PowerShell 5.1 while requiring an updated build or compatibility layer in PowerShell 7.

**Identical PowerShell syntax does not guarantee identical runtime or OS capabilities.**

## 3. Identifying the Exact Running PowerShell Version

The first step is querying **the current PowerShell process itself**, rather than guessing from Windows Terminal tabs, VS Code, or prompts.

```powershell
$PSVersionTable
```

Useful properties:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PSVersionTable.PSCompatibleVersions
```

Available properties vary slightly across versions. Two standard indicators:

- Windows PowerShell 5.1: `PSVersion` in `5.1`, `PSEdition` is `Desktop`.
- PowerShell 7+: `PSVersion` in `7.x`, `PSEdition` is `Core`.

Here **`Core` does not mean "Windows Server Core"** or "cannot run on Windows"; it is simply the **edition** name for modern cross-platform PowerShell.

### 3.1. Inspecting Host and Process

```powershell
$Host.Name
$Host.Version
[System.Diagnostics.Process]::GetCurrentProcess().ProcessName
```

`$Host` describes the **PowerShell host**, such as `ConsoleHost` or an IDE host. Host version is **not** PowerShell engine version. A host can alter display or input behavior without changing core cmdlet semantics.

`ProcessName` alone also cannot determine every capability: an IDE or remote session may host PowerShell in custom ways. Use `$PSVersionTable` to inspect **the executing engine**.

### 3.2. Read-Only Diagnostic Script

This sample works across standard concepts of Windows PowerShell 5.1 and PowerShell 7+:

```powershell
[pscustomobject]@{
    EngineVersion = $PSVersionTable.PSVersion.ToString()
    Edition       = [string]$PSVersionTable.PSEdition
    HostName      = $Host.Name
    ProcessName   = [System.Diagnostics.Process]::GetCurrentProcess().ProcessName
    ModulePath    = $env:PSModulePath
}
```

This only inspects state and **modifies no configuration**. `ModulePath` may expose usernames, application directories, or organizational paths; **never post raw results publicly** without redacting private details.

### 3.3. Never Rely Casually on `$PSVersionTable.PSVersion -eq '7'`

`PSVersion` is a version object with major/minor/patch components. When gating features, check:

```powershell
if ($PSVersionTable.PSVersion.Major -ge 7) {
    'PowerShell 7+ engine'
}
else {
    'Older engine'
}
```

Still, **sufficient version does not guarantee required APIs or modules**. A Windows-only module remains unavailable on PowerShell 7 Linux, and an external executable may be uninstalled even when PowerShell 7 is present.

**Check version to guard syntax**, and check **platform and actual command/module availability** to guard environment dependencies.

## 4. Separating Engine, Host, Terminal, and Operating System

Four distinct layers are frequently lumped together:

```mermaid
flowchart TD
    T["Terminal application<br/>Windows Terminal / Linux terminal / VS Code"] --> H["PowerShell host"]
    H --> E["PowerShell engine<br/>5.1 Desktop or 7+ Core"]
    E --> R["Underlying .NET runtime"]
    R --> O["Operating system and system libraries"]
    E --> M["Modules / cmdlets / scripts"]
    E --> N["Native executables"]
```

- **Terminal** captures keystrokes and renders characters.
- **Host** provides the interactive interface/channel into the engine.
- **Engine** parses PowerShell syntax and runs cmdlets/functions/scripts.
- **Runtime** and **OS** determine which APIs exist.
- **Modules** and **native executables** determine which specific commands can run.

Opening Windows Terminal does not magically turn `powershell.exe` into `pwsh`. A VS Code profile may launch a different engine from your regular terminal. And running `pwsh` on Linux never creates `reg.exe` or a Windows Registry.

### 4.1. The `.ps1` Extension Does Not Declare a Version

Two `.ps1` files can target entirely different runtimes. PowerShell parses according to **the engine version actually executing the file**. Document minimum version and OS requirements explicitly in project docs and CI.

Example script header:

```powershell
#requires -Version 7.0
```

This states a **minimum PowerShell version**. If a script contains PowerShell 7-only syntax, Windows PowerShell 5.1 **cannot run that file** simply by setting an environment variable.

**A version requirement does not check all dependencies.** A PowerShell 7 script can still depend on Windows, a specific module, or an external executable.

## 5. Both PowerShell Lines Can Coexist on Windows

On many Windows systems, `powershell.exe` 5.1 and `pwsh.exe` 7+ are installed **side-by-side**. Installing PowerShell 7 does not replace Windows PowerShell 5.1 because legacy administrative tools still depend on Windows PowerShell.

### 5.1. Check Which Executable Actually Resolves

In PowerShell:

```powershell
Get-Command powershell.exe -All -ErrorAction SilentlyContinue
Get-Command pwsh.exe -All -ErrorAction SilentlyContinue
```

In CMD:

```bat
where powershell
where pwsh
```

If one executable is missing, possible causes include:

- The program is not installed.
- Its installation directory is not on `PATH`.
- Custom launcher or permission settings apply.
- You are on an OS that does not support that executable.

**Never edit system-wide `PATH` before identifying the cause.** Some tools are installed intentionally outside `PATH`; check trusted install locations per machine policy.

### 5.2. Separate Profiles and Module Paths

Inside each engine, inspect:

```powershell
$PROFILE
$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
$env:PSModulePath
```

Windows PowerShell and PowerShell 7+ use **different profile paths**, such as `Documents\WindowsPowerShell` versus `Documents\PowerShell` under default Windows layouts. On Linux/macOS, PowerShell 7+ uses platform-specific profile locations.

Exact paths depend on OS, host, Documents folder redirection, and user configuration. **Never hardcode** a profile path when `$PROFILE` is provided by PowerShell.

An alias or function added to your Windows PowerShell 5.1 profile **will not automatically appear** in PowerShell 7, and vice versa. `PSModulePath` also differs, so a module visible in engine A may be absent in engine B.

### 5.3. Inspect Profiles Without Executing Them

```powershell
Get-Help about_Profiles
Test-Path -LiteralPath $PROFILE
```

To read a trusted profile's contents:

```powershell
if (Test-Path -LiteralPath $PROFILE) {
    Get-Content -LiteralPath $PROFILE
}
```

Reading profiles can still expose paths, hostnames, or misplaced secrets. **Never share raw profile files** publicly. Never dot-source another engine's profile just to "sync aliases": that **executes code** and may be runtime-incompatible.

## 6. Syntax Differences Between PowerShell 5.1 and 7+

A large core of syntax is shared: `$name` variables, `@(...)` arrays, `@{...}` hashtables, `|` pipelines, `if`, `foreach`, functions, `try/catch`, `Get-ChildItem`, `Where-Object`, and `Select-Object`.

Language-portable example:

```powershell
$names = @('alpha', 'beta', 'gamma')

$names |
    Where-Object { $_ -like 'b*' } |
    ForEach-Object { $_.ToUpperInvariant() }
```

However, PowerShell 7+ adds features that **Windows PowerShell 5.1 cannot parse or lacks APIs for**.

### 6.1. Null-Coalescing Operator `??`

In PowerShell 7+:

```powershell
$value = $null
$result = $value ?? 'fallback'
$result
```

`??` evaluates to the right operand when the left is `$null`. Windows PowerShell 5.1 **lacks this operator**, triggering a **parser error** before the script can even reach a runtime `if` guard.

Portable form working in both Windows PowerShell 5.1 and PowerShell 7+:

```powershell
$value = $null

if ($null -eq $value) {
    $result = 'fallback'
}
else {
    $result = $value
}
```

**Lesson:** When supporting older engines, never put newer syntax inside the same file an older engine must parse. A **runtime** version check cannot rescue a file that fails at parse time.

### 6.2. Ternary and Null-Conditional Operators

PowerShell 7+ added syntax such as **ternary** and null-related operators across releases. Windows PowerShell 5.1 does not support the same operator set. For multi-version scripts, **check minimum target version and parser support** before adopting newer operators.

When portability to 5.1 is needed, explicit `if`/`else` and `$null` checks remain clearer and easier to test.

### 6.3. `ForEach-Object -Parallel`

PowerShell 7 introduced parallel pipeline processing via `ForEach-Object -Parallel` in supporting releases:

```powershell
# PowerShell 7+ only; absent in Windows PowerShell 5.1.
1..3 | ForEach-Object -Parallel {
    "Item: $_"
}
```

This introduces runspace overhead, variable-transfer rules (`$using:`), and concurrency limits; it is **not equivalent** to Bash's `&` or `Start-Job`.

If a script must support 5.1, choose another design (such as sequential loops or appropriate job APIs). Never leave a `-Parallel` call in a 5.1 script expecting 5.1 to ignore the unknown parameter.

### 6.4. Cmdlets with Identical Names Can Differ in Parameters

Even shared cmdlets such as `Get-ChildItem`, `ConvertFrom-Json`, `Join-Path`, or `Invoke-WebRequest` have evolved **parameter sets and behaviors** across engine and module versions.

Never rely on a PowerShell 7 blog post assuming Windows PowerShell 5.1 has identical parameters. Verify directly:

```powershell
Get-Command ConvertFrom-Json -Syntax
Get-Help ConvertFrom-Json -Parameter *
```

A missing parameter on an older version is not "ignored" by the runtime—it raises a parameter binding error.

## 7. PowerShell-Compatible Modules Are Not Automatically Cross-Platform

A module can contain **script code**, **compiled cmdlets**, .NET assemblies, and native/OS dependencies. Portability depends on **every dependency**, not just having a `.psm1` file.

### 7.1. Classifying Modules by Dependency

| Module Category | Windows PowerShell 5.1 | PowerShell 7 on Windows | PowerShell 7 on Linux/macOS |
| --- | --- | --- | --- |
| Pure cmdlets and portable syntax, no OS dependency | Likely compatible. | Likely compatible. | Likely compatible. |
| Compiled module targeting .NET Framework only | Works on matching version. | May need updated .NET build or compatibility layer. | Usually incompatible as-is. |
| Module calling Windows Registry/WMI/COM/Win32 APIs | Likely compatible. | Module/API-dependent, still **Windows-only**. | Usually lacks underlying APIs. |
| Module wrapping Linux/macOS native tools | Usually not targeted. | May lack matching executables/tools. | Depends on distro, libraries, and permissions. |
| Module explicitly supporting PowerShell 7 cross-platform | Depends on version/module requirements. | Compatible. | Compatible on supported OSes. |

This table is a **dependency analysis guide**, not a certification list for specific modules.

### 7.2. Discovering Installed Modules in Each Engine

```powershell
Get-Module -ListAvailable |
    Select-Object -First 20 Name, Version, Path

Get-Module |
    Select-Object Name, Version
```

`Get-Module` with no arguments lists **currently loaded modules**; `-ListAvailable` discovers modules on the current configuration's paths. If a module is missing, inspect paths and versions—**never install modules blindly from the Internet onto shared hosts**.

### 7.3. Manifests and `CompatiblePSEditions`

Module manifests can declare metadata such as minimum engine version or compatible editions. You can check:

```powershell
# Run only if the module is trusted and already installed.
# Test-ModuleManifest -Path 'C:\Path\To\Module.psd1'
```

**Manifest metadata is a helpful signal, not a guarantee of runtime compatibility.** A module may declare compatibility yet depend on native binaries, DLLs, or OS APIs. Conversely, omitting metadata does not automatically mean it cannot run.

### 7.4. Windows PowerShell Compatibility in PowerShell 7 on Windows

PowerShell 7 on Windows provides **Windows PowerShell Compatibility** to run certain Windows PowerShell modules via a **compatibility session** (typically backed by Windows PowerShell 5.1). Where supported, you may see:

```powershell
# ILLUSTRATIVE ONLY; use only when module, OS, and config support it.
# Import-Module -Name SomeWindowsOnlyModule -UseWindowsPowerShell
```

Key caveats:

- It does **not** run .NET Framework modules natively inside PowerShell 7's .NET runtime.
- A session/proxy layer **serializes and deserializes** objects; returned objects can lose live methods and strong types compared to running directly in 5.1.
- Not all modules work, particularly those using UI, interactive prompts, or non-serializable objects.
- This feature is tied to **Windows** and never makes Windows-only modules run natively on Linux/macOS.
- Verify PowerShell version, policy, remoting, and host permissions rather than applying it blindly to every module.

When a task relies heavily on legacy Windows management modules, **running that isolated step in Windows PowerShell 5.1 on a proper Windows host** is often cleaner than forcing cross-engine proxying.

## 8. Windows-Only APIs: Registry, COM, WMI, GUI, and Native DLLs

A script can be "written in PowerShell" while relying on resources that exist only on Windows:

- Registry provider (`HKLM:`, `HKCU:`) and Windows Registry APIs.
- COM automation (`New-Object -ComObject ...`) for Windows components.
- WMI/CIM management interfaces and Windows Server admin modules.
- Windows Services / Event Log via Windows-specific APIs.
- Windows Forms, WPF, Windows UI automation, or desktop interaction.
- Windows-only DLLs, `.exe`, `.bat`, `.cmd` executables.
- Windows-specific paths and ACL/account policies.

**PowerShell 7 on Linux/macOS does not emulate these Windows subsystems.** On Windows, PowerShell 7 can still invoke many Windows APIs, provided the module/library supports modern .NET.

### 8.1. `HKLM:` Is Not a Filesystem Path

On Windows with the Registry provider active:

```powershell
Get-PSDrive
```

Drives like `HKLM:`/`HKCU:` are **PowerShell provider drives**, not physical filesystem disks. On Linux/macOS, they do not exist because there is no Windows Registry.

Read-only capability check:

```powershell
$registryDrive = Get-PSDrive -Name HKLM -ErrorAction SilentlyContinue

if ($null -ne $registryDrive) {
    'Registry provider is available in this session'
}
else {
    'Registry drive is not available'
}
```

Never read or write the registry merely because `HKLM:` is present. Verify permissions and path validity separately.

### 8.2. Having a Command Does Not Guarantee It Can Run

A command or module may appear in `Get-Command` yet fail at runtime due to:

- Insufficient privileges.
- Missing native dependencies.
- Unsupported OS APIs.
- Unconfigured remote targets.
- Runtime assembly incompatibility.
- Profile or autoload shadowing.

Before coding, verify both **command availability** and the **operational contract** of the task.

## 9. Paths and Filesystems: Major Cross-Platform Differences

On Windows, paths typically include drive letters and backslashes:

```text
C:\Users\Example\Documents\report.txt
```

On Linux/macOS, paths typically look like:

```text
/home/example/reports/report.txt
```

or:

```text
/Users/example/reports/report.txt
```

These paths are **illustrative only** and not guaranteed to exist on your machine.

### 9.1. Do Not Hardcode Backslashes `\` When Joining Paths

Not portable:

```powershell
$path = "$HOME\reports\summary.json"
```

On Windows this constructs the expected path, whereas cross-platform scripts should avoid hardcoding separator characters.

Prefer:

```powershell
$reportsDir = Join-Path -Path $HOME -ChildPath 'reports'
$outputPath = Join-Path -Path $reportsDir -ChildPath 'summary.json'
```

`Join-Path` handles the active provider and platform separator. Note it does not create directories, verify permissions, or validate path safety.

### 9.2. `-Path` and `-LiteralPath`

Cmdlets such as `Get-Item` accept two path parameters with distinct semantics:

```powershell
Get-Item -LiteralPath '.'
```

`-LiteralPath` prevents PowerShell providers from parsing wildcards inside filenames—crucial for names like `report[1].txt`, `data*.csv`, or unnormalized user inputs.

Quoting a string **does not disable wildcard expansion** on `-Path`. Always read the target cmdlet's help.

### 9.3. Filesystem Case Sensitivity

Under standard Windows settings, filesystems are **case-insensitive** by default; Linux filesystems are normally **case-sensitive**. macOS volumes can be configured case-insensitive or case-sensitive.

Thus:

```powershell
Test-Path -LiteralPath './Readme.txt'
```

and:

```powershell
Test-Path -LiteralPath './README.txt'
```

can return different results across systems depending on actual filenames and filesystem settings. Never rely on the Windows habit of "wrong casing still opens the file."

### 9.4. Path Separators Inside `PATH`

On Windows, `Path` entries are separated by `;`. On Linux/macOS, they are separated by `:`. In cross-platform PowerShell, use:

```powershell
[System.IO.Path]::PathSeparator
```

instead of hardcoding `;` everywhere. Directory separators within a single path are a separate concept:

```powershell
[System.IO.Path]::DirectorySeparatorChar
```

**Never confuse `PathSeparator` (between `PATH` entries) with `DirectorySeparatorChar` (between path segments).**

## 10. Environment Variables: Cross-Platform PowerShell, Different Persistence Backends

Both PowerShell lines access **the current process's** environment variables via:

```powershell
$env:PATH
$env:TEMP
```

However, `TEMP` is typical on Windows and may be absent on Linux/macOS; variables like `HOME`, `USER`, and `TMPDIR` depend on launcher and OS.

A more portable way to retrieve the runtime's temp directory:

```powershell
[System.IO.Path]::GetTempPath()
```

### 10.1. `Process`, `User`, and `Machine` Are Not Identical Across OSes

On Windows, .NET's `System.Environment` supports `Process`, `User`, and `Machine` targets for reading/writing process and persistent Windows configuration. On Linux/macOS, calling `User`/`Machine` via .NET APIs **does not provide Windows Registry persistence semantics**.

Therefore, do not treat:

```powershell
[Environment]::SetEnvironmentVariable('DEMO', 'x', 'User')
```

as **a cross-platform way to persist variables across login sessions**. Even on Windows, it makes a persistent change affecting future processes and requires proper authorization—**never run it experimentally** on a working machine.

If you only need a value for the current script and its children:

```powershell
$env:DEMO_MODE = 'test'
```

modifies **Process** scope only; other already-open processes remain untouched.

### 10.2. Environment Variables and Case Sensitivity

On Windows, environment variable names are generally **case-insensitive**. On Linux/macOS, they are **case-sensitive**, so `PATH` and `Path` are two completely separate variables at the OS level.

When writing PowerShell scripts for Unix, match the exact casing expected by native tools:

```powershell
$env:PATH
```

Never carry over the Windows habit of writing `$env:Path` when targeting Unix executables.

### 10.3. Never Dump the Entire Environment to Logs

```powershell
Get-ChildItem Env:
```

is great for interactive exploration, yet can print tokens, internal endpoints, private paths, and credentials. In CI, log only **allowlisted variable names** or masked flags—never dump the entire environment into public artifacts.

## 11. Encoding: Silent Differences When Porting Scripts and Data

Windows PowerShell 5.1 and PowerShell 7+ have different **default text encodings**. This causes most issues with garbled Vietnamese text, corrupted JSON/CSV, unreadable scripts, or unexpected bytes sent to native pipelines.

### 11.1. Key Differences

| Case | Windows PowerShell 5.1 | PowerShell 7+ |
| --- | --- | --- |
| Default `Out-File` / `>` | Historically writes **UTF-16LE with BOM**. | Typically **UTF-8 without BOM**, with native byte redirection varying by version. |
| `Set-Content` creating a file | Legacy defaults vary by system encoding/code page; do not assume UTF-8 without BOM. | Typically defaults to **UTF-8 without BOM**. |
| `-Encoding utf8` | Writes **UTF-8 with BOM** in Windows PowerShell 5.1. | Typically writes UTF-8 without BOM in modern 7+ releases. |
| Reading a file without BOM | Affected by system ANSI/default code page depending on cmdlet/context. | Typically prefers UTF-8. |
| Native stdout/stderr | Text decoding affected by console encoding. | Version- and redirection-dependent; do not assume every pipe is byte-transparent. |

This table shows **important defaults**, not a replacement for each cmdlet/version's docs. Even the same `-Encoding utf8` flag **does not produce identical bytes** across PowerShell generations.

### 11.2. Example: Why Does a BOM Matter?

A UTF-8 file with a BOM starts with a special byte prefix. Many Unix tools and line-oriented parsers do not expect a BOM at byte 0.

For scripts executed directly via a Unix shebang, a BOM before `#!` prevents the kernel from recognizing `#!` as the first two bytes. Cross-platform projects therefore standardize on **UTF-8** and decide **with vs. without BOM** explicitly rather than trusting editor/PowerShell defaults.

**Specifically for `.ps1` source files:** Windows PowerShell 5.1 can interpret BOM-less UTF-8 files containing non-ASCII characters using the legacy system code page, garbling Vietnamese text. To run `.ps1` files containing Unicode on 5.1, choose an encoding the engine detects accurately (UTF-8 **with BOM** often helps); meanwhile, directly executable **Unix shebang** scripts require `#!` at byte 0. Those requirements conflict, so test each entry point explicitly and distribute intentionally rather than bulk-converting BOMs blindly.

### 11.3. Writing BOM-less UTF-8 Intentionally with .NET

This example uses a **temporary directory created by the test itself**, writes a short file, reads it back, and cleans up without touching real config files:

```powershell
$demoDir = Join-Path -Path ([IO.Path]::GetTempPath()) `
                     -ChildPath ([Guid]::NewGuid().ToString('N'))

New-Item -ItemType Directory -Path $demoDir -ErrorAction Stop |
    Out-Null

try {
    $file = Join-Path -Path $demoDir -ChildPath 'demo.txt'
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)

    [IO.File]::WriteAllText(
        $file,
        'Xin chào PowerShell',
        $utf8NoBom
    )

    $bytes = [IO.File]::ReadAllBytes($file)
    $decoded = [Text.Encoding]::UTF8.GetString($bytes)

    "Read back: $decoded"
    "Byte count: $($bytes.Length)"
}
finally {
    Remove-Item -LiteralPath $demoDir -Recurse -Force `
        -ErrorAction SilentlyContinue
}
```

This demonstrates shared .NET APIs across runtimes; still check **write permissions on the temp directory**. `finally` cleans up on normal exits, though forced kills or host crashes can leave temp files behind.

**Never overwrite real files with `WriteAllText` without backups:** it creates or overwrites the target path, and does not guarantee crash-safe disk durability on power loss.

### 11.4. Line Endings and External Tools

Windows commonly uses CRLF (`\r\n`), while Linux/macOS use LF (`\n`). Cross-platform tooling should:

- Establish explicit encoding and newline policies.
- Never parse output using only `-split "\r\n"` when LF input is possible.
- Avoid mass line-ending churn across repositories unnecessarily.
- Test files with Vietnamese text, Unicode characters, and spaced paths.
- Never use `Format-Table` or display formatters to generate machine-readable data files.

## 12. Native Commands: Same PowerShell, Different Underlying Programs

PowerShell 7 on Linux does not magically provide Windows executables like `reg.exe`, `taskkill.exe`, or `cmd.exe`. Likewise, Windows PowerShell 5.1 does not ship with Unix utilities like `grep` or `sed` unless installed separately.

### 12.1. Verify Commands Before Calling Them

```powershell
$git = Get-Command git -CommandType Application `
    -ErrorAction SilentlyContinue

if ($null -eq $git) {
    'Git executable was not found'
}
else {
    "Git resolved to: $($git.Source)"
}
```

This **only looks up the command** without running `git`. If multiple Git installs exist in `PATH`, inspect `Get-Command git -All` to confirm which one resolves.

**Seeing `git` resolve does not prove it is the expected version or from a trusted location.**

### 12.2. PowerShell Object Pipelines vs. Native Stdout

```powershell
Get-ChildItem -LiteralPath . |
    Select-Object Name, FullName
```

Cmdlets emit **objects**. Native executables emit **stdout/stderr as bytes/text**, which PowerShell wraps into pipeline strings per engine/encoding rules.

When running:

```powershell
# Only when executable is installed.
# & $git.Source '--version'
```

output is plain text. **Never assume** native output carries a `Version` property like a PowerShell object.

If a native CLI supports JSON or machine-readable output, prefer that and parse explicitly while checking **exit status** and completeness before trusting data.

### 12.3. Argument Passing: 5.1 and 7+ Differ on Edge Cases

A PowerShell call:

```powershell
$arguments = @('--input', 'file with spaces.txt')
# & $exe @arguments
```

uses **array splatting** to separate each intended argument. On Windows, native arguments still pass through command-line construction and the target app's parser.

PowerShell 7.3+ added improvements and `$PSNativeCommandArgumentPassing` modes that handle **empty arguments and embedded quotes** differently from legacy Windows PowerShell 5.1.

Never assume complex arguments transmit **identical argv** across 5.1 and every PowerShell 7 release. Test edge-case CLI calls directly on all supported engines and OSes.

### 12.4. `--%` Is Not Portable

Windows PowerShell provides the **stop-parsing token `--%`** for certain Windows native invocations. It is not universal across shells/platforms and carries restrictions (notably variable expansion and line boundaries).

Never rely on `--%` as a standard pattern in scripts targeting Linux/macOS. Prefer:

- Keeping executable paths and arguments separate.
- Array splatting.
- Reading native command help to check how it parses argv.
- Avoiding `Invoke-Expression` on strings with untrusted input.
- Testing on target engines and platforms.

### 12.5. PowerShell Calling CMD Differs from PowerShell Calling Bash

On Windows:

```powershell
& $env:ComSpec /d /c 'echo One&echo Two'
```

PowerShell invokes a **child CMD**; the string after `/c` is parsed by CMD, where `&` chains CMD commands.

On Unix:

```powershell
# Only when bash is installed.
# & bash -c 'printf "%s\n" hello'
```

Bash uses the Bash parser on the `-c` string. **Never treat `&`, `|`, `$`, `%`, `^`, backticks, and quotes as equivalent across PowerShell, CMD, and Bash**.

## 13. Exit Status and Errors Across PowerShell 5.1 and 7+

Both PowerShell lines share core concepts:

- `$?`: Boolean status of the most recent PowerShell command/pipeline by context.
- `$LASTEXITCODE`: exit code of the most recent native executable per engine rules.
- `try/catch`, `throw`: handling **terminating errors**.
- `-ErrorAction Stop`: promoting cmdlet errors into terminating errors for `catch`.

### 13.1. Save Native Exit Codes Immediately

Windows-only example with CMD:

```powershell
& $env:ComSpec /d /c 'exit /b 7'
$nativeStatus = $LASTEXITCODE

if ($nativeStatus -ne 0) {
    "Native process returned: $nativeStatus"
}
```

Any subsequent PowerShell command can overwrite `$?`, and another native call overwrites `$LASTEXITCODE`. Always **capture status right after** the command being checked.

### 13.2. `try/catch` Does Not Catch Every Native Nonzero Exit by Default

```powershell
try {
    & $env:ComSpec /d /c 'exit /b 7'
    'Native command returned'
}
catch {
    'Caught a terminating error'
}
```

In many environments, native exit `7` **does not raise a terminating exception**. Newer PowerShell versions offer native error-handling preferences, yet defaults and availability depend on version. Clear cross-version pattern:

```powershell
& $env:ComSpec /d /c 'exit /b 7'
$code = $LASTEXITCODE

if ($code -ne 0) {
    throw "Native command failed: $code"
}
```

For cmdlets:

```powershell
try {
    Get-Item -LiteralPath '.\file-not-found.txt' `
        -ErrorAction Stop |
        Out-Null
}
catch {
    "Cmdlet error: $($_.Exception.Message)"
}
```

This example assumes the file does not exist. Never collapse both error mechanisms into "just wrap everything in `catch`."

### 13.3. `$?` Varies Across Contexts and Versions

PowerShell history includes subtle `$?` behavior changes across **subexpressions**, pipelines, grouping, and native commands. For reliable automation:

- Use `-ErrorAction Stop`/`try/catch` for cmdlet errors.
- Use `$LASTEXITCODE` for numeric native process codes.
- Save results **immediately after the command**.
- Never read `$?` after `Write-Output` or logging statements to check an earlier command.
- Test on both Windows PowerShell 5.1 and PowerShell 7+ when supporting both.

## 14. Execution Policy: Primarily a Windows Policy, Not a Sandbox

On Windows, PowerShell enforces **execution policies** across scopes such as `MachinePolicy`, `UserPolicy`, `Process`, `CurrentUser`, and `LocalMachine`. Inspect read-only with:

```powershell
Get-ExecutionPolicy -List
```

Policies affect running `.ps1` files on Windows. However:

- **Execution policy is not a complete security boundary**; it cannot block every form of code execution.
- Policies may be centrally managed and vary across engines, hosts, and scopes.
- PowerShell 7+ on Linux/macOS **lacks Windows Registry policy enforcement**; never apply Windows `Set-ExecutionPolicy` commands blindly on Unix.
- `-NoProfile` does not bypass execution policy or OS permissions.
- An allowed script can still be malicious; inspect provenance and code.

**Never alter Machine execution policy or advise bypassing Group Policy** just to run an exercise. If a script is blocked, verify trust, signatures, and organizational policy first.

## 15. OS Administration: Not Every Cmdlet Is Portable

Certain cmdlets and functions call OS-specific subsystems:

- Windows Services and Service Control Manager.
- Windows Event Log.
- Registry and Certificate providers.
- Windows Server management modules.
- Linux process/service tooling.
- macOS system utilities and permission models.

Even with the exact same PowerShell 7+ engine, **the administrative target differs completely**. On Linux, service control often uses `systemd`, though non-systemd distros exist; macOS uses its own service manager.

Never swap `Get-Service` for an arbitrary Linux executable without analyzing contracts: **returned objects, permissions, start/stop semantics, exit codes, and logs** all differ.

### 15.1. Check Command Availability Before Calling

```powershell
$command = Get-Command -Name Get-Service `
    -ErrorAction SilentlyContinue

if ($null -eq $command) {
    'Get-Service is unavailable in this environment'
}
else {
    "Command type: $($command.CommandType)"
}
```

Command presence alone does **not** guarantee compatibility with the host's service manager. For portable scripts, separate **business logic** from **OS adapters** and test explicitly.

### 15.2. Use Capability Detection Rather Than OS Name Alone

Instead of:

```powershell
# Weak logic example; OS alone does not guarantee module availability.
if ($IsWindows) {
    # assume a particular module is installed
}
```

verify **both platform and actual dependencies**:

```powershell
if ($PSVersionTable.PSEdition -eq 'Desktop') {
    $runningOnWindows = $true
}
else {
    $runningOnWindows = [bool]$IsWindows
}

$tool = Get-Command -Name 'git' -CommandType Application `
    -ErrorAction SilentlyContinue

[pscustomobject]@{
    Windows = $runningOnWindows
    HasGit  = ($null -ne $tool)
}
```

`$IsWindows` is an automatic variable in modern cross-platform PowerShell and **does not exist by default in Windows PowerShell 5.1**. Checking `Desktop` edition first makes this work across both PowerShell lines.

**Never infer capabilities solely from OS names**: even on Windows, modules or executables may be missing or unauthorized.

## 16. Remoting and Remote Connections Can Follow Different Paths

PowerShell supports multiple remoting transports, with **no single default shared across all OSes and editions**.

### 16.1. WinRM/WSMan and SSH Are Different Protocols

- **Traditional Windows PowerShell remoting** uses **WinRM/WSMan** on Windows with its own configuration and auth policies.
- **PowerShell 7+** supports remoting over **SSH** when configured; WSMan/WinRM support depends on OS, version, and components.
- PowerShell 7+ on Linux/macOS does not automatically run a WinRM server merely because `pwsh` is installed.
- A single Windows host can expose separate Windows PowerShell 5.1 and PowerShell 7 endpoints; **which endpoint you connect to** decides the remote engine.

Thus, `New-PSSession`, `Enter-PSSession`, or `Invoke-Command` may execute under **a different engine than your local shell**. Verify the **remote** runtime before sending PowerShell 7-only syntax.

### 16.2. Avoid Assuming Remoting from One Command

Never enable WinRM, open firewall rules, alter SSH daemon settings, or weaken execution policies in unapproved exercises. In organizations, those actions carry security impact and require infrastructure change control.

When remoting is active, returned objects are typically **serialized representations** lacking live methods and exact local types. Never write code blindly calling methods on objects returned from remote sessions.

## 17. Windows Terminal, VS Code, and Profiles Do Not Decide the Runtime

A single terminal app can host multiple **profiles**:

- Windows PowerShell (`powershell.exe`).
- PowerShell 7+ (`pwsh.exe`).
- CMD (`cmd.exe`).
- Bash via WSL or another shell.

"Opening Windows Terminal" only launches a **terminal emulator**, not PowerShell 7.

### 17.1. Quick Check Inside Any Terminal

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
```

If PowerShell fails to parse these commands, you may actually be in **CMD or Bash**; verify your shell before pasting commands.

### 17.2. VS Code Can Run a Different Engine from the Integrated Terminal

The PowerShell extension, integrated terminal, task runner, and debugger can each launch different processes/engines. When debugging mismatched behavior:

1. Check `$PSVersionTable` **inside the exact execution host**.
2. Check `$Host.Name` and loaded profiles.
3. Verify the real process, edition, and OS.
4. Inspect modules, `PSModulePath`, `PATH`, and encoding.
5. Re-run tests under the exact executable used by CI or production.

Never switch every terminal to 7+ blindly if a critical admin module only runs on 5.1.

## 18. Writing Scripts Compatible with Both Windows PowerShell 5.1 and PowerShell 7+

A dual-compatible script should target **PowerShell 5.1 syntax** as its baseline, using runtime checks for differences that still parse cleanly on 5.1.

### 18.1. Use Baseline-Compatible Syntax

Prefer:

```powershell
if ($null -eq $value) {
    $value = 'default'
}
```

over `??` whenever 5.1 must parse the file.

Prefer:

```powershell
$items = @('a', 'b', 'c')
foreach ($item in $items) {
    $item.ToUpperInvariant()
}
```

when `ForEach-Object -Parallel` is not required.

### 18.2. Avoid Depending Directly on 7+-Only Automatic Variables

`$IsWindows`, `$IsLinux`, and `$IsMacOS` are handy in modern PowerShell, yet **absent in Windows PowerShell 5.1**. A safe helper across both:

```powershell
function Get-OperatingSystemFamily {
    if ($PSVersionTable.PSEdition -eq 'Desktop') {
        return 'Windows'
    }

    if ($IsWindows) { return 'Windows' }
    if ($IsLinux)   { return 'Linux' }
    if ($IsMacOS)   { return 'macOS' }

    return 'Unknown'
}

Get-OperatingSystemFamily
```

This uses only baseline syntax and checks platform variables only on PowerShell 7+. Unrecognized environments return `Unknown` rather than guessing.

### 18.3. Isolate Windows-Specific Operations into Dedicated Functions

```powershell
function Test-WindowsRegistryAvailable {
    [CmdletBinding()]
    param()

    $drive = Get-PSDrive -Name HKLM `
        -ErrorAction SilentlyContinue

    return ($null -ne $drive)
}
```

This checks a **capability** without reading or writing registry values. Functions accessing the registry should verify `Test-WindowsRegistryAvailable` and permissions first.

Likewise, verify external executables via `Get-Command -CommandType Application`. Never run `reg.exe` on Linux hoping `try/catch` makes the script "portable."

### 18.4. Cross-Version Environment Summary Example

Self-contained script:

```powershell
#requires -Version 5.1

function Get-RuntimeSummary {
    [CmdletBinding()]
    param()

    $osFamily = if ($PSVersionTable.PSEdition -eq 'Desktop') {
        'Windows'
    }
    elseif ($IsWindows) {
        'Windows'
    }
    elseif ($IsLinux) {
        'Linux'
    }
    elseif ($IsMacOS) {
        'macOS'
    }
    else {
        'Unknown'
    }

    $git = Get-Command git -CommandType Application `
        -ErrorAction SilentlyContinue

    [pscustomobject]@{
        Version      = $PSVersionTable.PSVersion.ToString()
        Edition      = [string]$PSVersionTable.PSEdition
        OSFamily     = $osFamily
        HasGit       = ($null -ne $git)
        TempDir      = [System.IO.Path]::GetTempPath()
        PathDivider  = [string][System.IO.Path]::PathSeparator
    }
}

Get-RuntimeSummary
```

This **read-only** helper inspects runtime/environment and looks up `git` without running Git or modifying files. On Windows PowerShell 5.1, `$IsWindows` is undefined, yet the `Desktop` branch matches first so subsequent `elseif` branches are not evaluated. On PowerShell 7+, the platform variables are populated normally.

`#requires -Version 5.1` enforces only minimum engine version and **does not authorize** Windows-only commands. `Get-RuntimeSummary` returns structured objects rather than a hard-to-parse summary string.

## 19. Supporting Multiple Versions by Splitting Files When Needed

Some parser differences cannot be hidden behind `if` inside one file:

```powershell
# PowerShell 7+ syntax:
# $result = $value ?? 'fallback'
```

If you genuinely need 7+ syntax while keeping a workflow callable from Windows PowerShell 5.1:

1. Write a **shared entry point** strictly in 5.1 syntax.
2. In the entry point, inspect engine, OS, and dependencies.
3. Select separate implementation files/modules for PowerShell 5.1 vs. PowerShell 7+.
4. Load **only the compatible branch** under controlled paths.
5. Enforce identical input/output contracts across branches and test independently.

Diagram:

```mermaid
flowchart TD
    A["Entry point in 5.1 syntax"] --> B["Check PSVersion/Edition/OS"]
    B --> C{"Supported?"}
    C -->|"5.1 + Windows"| D["Windows PowerShell adapter"]
    C -->|"7+ Windows"| E["PowerShell 7 Windows adapter"]
    C -->|"7+ Linux/macOS"| F["Matching OS adapter"]
    C -->|"No"| G["Explicit error, never guess"]
    D --> H["Unified output contract"]
    E --> H
    F --> H
```

For greenfield projects targeting only PowerShell 7+, **drop 5.1 support** and use modern syntax—provided minimum version is documented and CI invokes `pwsh` rather than `powershell.exe`.

## 20. `pwsh` and `powershell.exe` in CI/CD

CI runners select the shell executable per pipeline configuration. Two steps both labeled "PowerShell" do not necessarily launch the same engine.

Conceptual pipeline steps:

```text
Windows runner:
  powershell.exe -NoProfile -File build.ps1   # Windows PowerShell 5.1
  pwsh.exe       -NoProfile -File build.ps1   # PowerShell 7+ if installed

Linux/macOS runner:
  pwsh           -NoProfile -File build.ps1   # PowerShell 7+ if installed
```

These illustrate **engine selection**, not YAML syntax for a specific CI vendor. Check runner docs to see how processes, shells, and environment variables are initialized.

### 20.1. Why `PATH`, `HOME`, and Profiles Differ in CI

- CI runners may run under a different service account than local terminals.
- `HOME`, `USERPROFILE`, `TEMP`, `PATH`, and `PSModulePath` can differ.
- `.ps1` scripts often run with `-NoProfile`, skipping developer modules and aliases.
- Required native executables or runtimes may be absent.
- Containers have different filesystems and network policies from hosts.

Reliable scripts declare **dependencies, versions, OS requirements, inputs, outputs, and exit status** explicitly rather than leaning on personal profiles.

### 20.2. Recommended Test Matrix

| Test Target | Focus |
| --- | --- |
| Windows + Windows PowerShell 5.1 | Legacy syntax, .NET Framework, legacy Windows modules, encoding. |
| Windows + PowerShell 7+ | Modern .NET, modules, native argv, different profile paths. |
| Linux + PowerShell 7+ | Path/case sensitivity, Unix executables, UTF-8 encoding, file permissions. |
| macOS + PowerShell 7+ | Filesystem, native tools, paths, modules, host differences. |

Not every project needs every cell. **Select only officially supported targets**, and document unsupported targets explicitly rather than silently skipping them.

## 21. Plan for Migrating Scripts from 5.1 to PowerShell 7+

A controlled migration proceeds in stages:

### Step 1 — Inventory What the Script Actually Uses

Categorize dependencies:

- Core PowerShell syntax.
- Core cmdlets and modules.
- Windows admin modules and compiled assemblies.
- Registry, COM, WMI, Windows Forms, or WPF.
- Native `.exe`/`.cmd`/`.bat` calls.
- Hardcoded paths, encoding/newlines, and locale assumptions.
- Remoting, credentials, and privilege requirements.
- Profiles, `PSModulePath`, and dynamic module loading.

Never start by blindly replacing every `powershell.exe` call with `pwsh.exe` in production.

### Step 2 — Verify Engine, OS, and Module Compatibility

In a test environment:

```powershell
$PSVersionTable
Get-Module -ListAvailable |
    Select-Object Name, Version, Path
```

Check each module's runtime and OS requirements. If a legacy module lacks direct 7+ support, choose between **upgrading the module**, **switching APIs**, **isolating that step in 5.1**, or **using a supported compatibility session**.

### Step 3 — Normalize Paths, Encoding, and Arguments

- Replace hardcoded `\` paths with `Join-Path` or appropriate file APIs.
- Eliminate case-insensitivity assumptions on filenames.
- Establish explicit UTF-8, BOM, and newline policies.
- Test Vietnamese text, Unicode, and spaced paths.
- Use argument arrays rather than concatenating native command lines into `Invoke-Expression`.
- Capture `$LASTEXITCODE` explicitly for native failures.

### Step 4 — Test Output Objects, Errors, and Exit Codes

Verify:

- Did object types change?
- Are errors terminating or non-terminating?
- Is `$LASTEXITCODE` captured properly?
- Did native stdout/stderr encoding change?
- Does CI receive nonzero exit codes on failures?
- Do remote or compatibility modules return **deserialized objects**?

A script printing `"Done"` at the end never proves all native children and pipeline stages succeeded.

### Step 5 — Roll Out with Rollback

Test on realistic sample data, comparing artifacts, logs, and exit codes across both engines. Keep a clean rollback path to the prior supported engine instead of rushing hotfixes in production.

Maintain clear policy on **when Windows PowerShell 5.1 is permitted**, when PowerShell 7+ is required, and who owns version and module dependencies.

## 22. Limitations PowerShell 7 Alone Cannot Erase

Cross-platform PowerShell 7+ is a **runtime portability advantage**, not a Windows emulation layer on Unix.

It **does not automatically**:

- Bring Windows Registry, COM, or WMI to Linux/macOS.
- Turn Windows `.exe` binaries into Unix executables.
- Make every .NET Framework DLL load on modern .NET.
- Create a Windows Service Control Manager on Linux.
- Unify filesystem case sensitivity across OSes.
- Install every module from Windows PowerShell 5.1.
- Preserve raw bytes when native stdout passes through text pipelines.
- Convert CMD batch scripts into PowerShell syntax.
- Elevate a regular user to administrator/root.
- Bypass execution policies, OS ACLs, or CI/SSH restrictions.
- Allow a script written with newer PowerShell syntax to run on older engines.

Treat PowerShell 7+ as the **shared language and runtime**, and isolate OS-specific work behind dedicated adapters.

## 23. Security and Reliability Across Multiple Engines

When migrating or supporting both Windows PowerShell 5.1 and PowerShell 7+:

1. **Verify executables**: check `Get-Command powershell.exe/pwsh` and trusted paths before launching.
2. **Never install unfamiliar modules just to silence an error**. Modules execute code with session privileges.
3. **Never dot-source unverified files** to "sync profiles."
4. **Never build shell strings and pass them to `Invoke-Expression`** with untrusted input.
5. **Never leak secrets to logs** via `Get-ChildItem Env:`, traces, or error dumps.
6. **Never overwrite real files during encoding tests**; use isolated temp directories you own.
7. **Check file permissions and case sensitivity**; valid Windows paths may fail or point elsewhere on Unix.
8. **Verify native command availability**, not PowerShell version alone.
9. **Capture `$LASTEXITCODE` immediately after native calls** and classify status per tool docs.
10. **Never treat execution policy as proof of safe code**; review code, provenance, and modules.
11. **Apply least privilege**, separating read-only diagnostics from configuration edits.
12. **Account for profile differences**: each engine/host loads separate startup files.
13. **Test in the target environment** for encoding, module, runtime, and OS differences.
14. **Pin supported versions and rollback paths** rather than running "whichever engine happens to be installed" for critical jobs.

## 24. Diagnostic Checklist for Differences Between 5.1 and 7+

When a script works on engine A yet fails on engine B:

1. **Which engine is running?** `$PSVersionTable.PSVersion` and `.PSEdition`.
2. **Which executable ran?** `powershell.exe` or `pwsh`? Does `Get-Command -All` show multiple hits?
3. **Which host and terminal?** Did VS Code or Windows Terminal pick another engine?
4. **Does the script use PowerShell 7-only syntax?** `??`, `ForEach-Object -Parallel`, or newer parameters?
5. **Which modules are loaded?** `Get-Module`, `Get-Module -ListAvailable`, `PSModulePath`.
6. **Does any module have .NET Framework/Windows binary dependencies?**
7. **Does the OS supply required capabilities?** Registry, COM, native executables, service manager?
8. **Are `C:` drive letters or `\` hardcoded in paths?**
9. **Is the filesystem case-sensitive?**
10. **What encoding and line endings do files use?** Is a BOM present?
11. **Do native args contain quotes or empty strings?** Do the versions differ in argument passing?
12. **Was `$LASTEXITCODE` captured promptly?** Did another native call run in between?
13. **Do cmdlet errors need `-ErrorAction Stop`?**
14. **Did a profile load custom aliases or functions?** Test `-NoProfile` in a controlled environment.
15. **Did it fail only over remoting?** Which engine runs on the remote endpoint?
16. **Are runner permissions or user accounts different?** Do not blame edition when the cause is ACLs.
17. **Was it tested across the platform matrix?** Add regression tests before changing production.

## 25. Practice Exercises

### Exercise A — Identifying the Engine

In two PowerShell terminals (if both lines are installed):

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
```

Record `Major`, `Minor`, `PSEdition`, and the process executable. Why is a **Windows Terminal** window insufficient to conclude the runtime is PowerShell 7?

### Exercise B — Side-by-Side PowerShell on Windows

If both `powershell.exe` and `pwsh.exe` exist, run `Get-Command ... -All` to inspect both paths. Compare `$PROFILE` and `$env:PSModulePath` across both engines. Why does an alias in your 5.1 profile not automatically appear in 7?

Do not edit real profile files in this exercise.

### Exercise C — `.NET Framework` vs. `.NET`

A PowerShell module uses a `.NET Framework` assembly and COM automation. Why can it run cleanly in Windows PowerShell 5.1 yet fail in PowerShell 7 on Linux? Name at least three dependencies to check before migrating runtimes.

### Exercise D — Parser Compatibility

Which snippet runs in Windows PowerShell 5.1?

```powershell
$result = $value ?? 'fallback'
```

```powershell
if ($null -eq $value) {
    $result = 'fallback'
}
else {
    $result = $value
}
```

Explain why wrapping the first snippet inside `if ($PSVersionTable.PSVersion.Major -ge 7)` **does not prevent** a 5.1 parse error when loading the whole file.

### Exercise E — Cmdlet Portability

In PowerShell, run:

```powershell
Get-Command Get-Service -ErrorAction SilentlyContinue
Get-Command ConvertFrom-Json -Syntax
```

Why does `Get-Service` appearing in the list not guarantee identical service manager APIs across OSes? Why must `ConvertFrom-Json` options also be checked per version?

### Exercise F — Paths and Filesystems

Write PowerShell using `Join-Path` to construct:

```text
HOME / reports / annual data.csv
```

without hardcoding `C:\` or `/home`. Explain the difference between **PathSeparator** and **DirectorySeparatorChar**, plus the risk of `Report.csv` vs. `report.csv` on Linux.

### Exercise G — Portable Environment Variables

In PowerShell on Windows, read `$env:Path`; on Linux/macOS, read `$env:PATH`. Why should you not assume .NET's `User`/`Machine` targets persist identically on Unix?

For a job needing `DEMO_MODE=test` solely inside the test process, which assignment should you choose and why?

### Exercise H — Encoding and BOM

Predict the differences in `Out-File` and `-Encoding utf8` between Windows PowerShell 5.1 and PowerShell 7+. Why can a UTF-8 file with a BOM break direct execution via a Unix shebang?

Run the temporary-directory example from Section 11.3 in a test environment if you have permission to create/delete temp folders; never overwrite real files.

### Exercise I — Native Arguments

A CLI accepts:

```text
--input "file with spaces.txt"
```

Represent the executable path and arguments using a PowerShell array. Why must you test empty strings and embedded quotes when supporting both Windows PowerShell 5.1 and PowerShell 7.3+?

### Exercise J — `$LASTEXITCODE` and Cmdlet Errors

On Windows, spawn a bounded child CMD exiting `7` and save `$LASTEXITCODE` immediately. Next write a `try/catch` around `Get-Item -LiteralPath ... -ErrorAction Stop`. Explain why both error styles cannot be handled identically by a single `catch`.

### Exercise K — Windows-Only Providers

Run:

```powershell
Get-PSDrive
```

Check whether `HKLM:` appears. Why does the Registry provider exist on Windows yet stay absent on Linux/macOS even with the same PowerShell 7+ engine name?

Do not modify the registry.

### Exercise L — Module Compatibility Layer

A legacy module runs only on Windows PowerShell 5.1. Compare: upgrading to a 7+-compatible module version, running that step in `powershell.exe`, or using a Windows compatibility session when supported. Why can objects returned across a compatibility session lose methods and strong types? Why does this not make Windows-only modules run natively on Linux?

### Exercise M — Checking the Target Engine in Remoting

An engineer runs `Invoke-Command` from PowerShell 7 against a remote Windows machine. Can you assume the remote process is PowerShell 7? How do you inspect the remote endpoint and `$PSVersionTable`? Why should you not enable firewall rules or WinRM yourself just to test?

### Exercise N — Designing Scripts Supporting Both 5.1 and 7+

Using `Get-RuntimeSummary` from Section 18.4, describe the object it returns. Why is `#requires -Version 5.1` not enough to prove the script runs on every OS? If Windows Registry access is needed, how should guards and adapters be structured?

### Exercise O — Designing a CI Matrix

A project must support **Windows PowerShell 5.1**, **PowerShell 7 Windows**, and **PowerShell 7 Linux**. Build a test matrix covering:

- Parser and edition.
- Module dependencies.
- Unicode encoding.
- Paths and case sensitivity.
- Native executables and argv.
- Exit status and error handling.
- Runner permissions and environment.

Why does running `pwsh` on a single Windows laptop fail to prove cross-platform portability?

### Exercise P — Porting a Windows-Only Script

A script currently uses:

```text
C:\Data\input.csv
COM automation
cmd.exe /c tool.cmd
Out-File output.txt
```

Classify each part: path, Windows API, Windows native command, encoding. Propose transformations **preserving business behavior**, separating OS adapters where needed, and documenting rollback if PowerShell 7 deployment fails.

### Exercise Q — Distinguishing Bash, CMD, and PowerShell

Explain the syntax and shell context of:

```powershell
& 'C:\Tools\app.exe' '--help'
```

```bash
command --help &
```

```bat
echo one & echo two
```

What does `&` mean in each shell? Why is PowerShell 7 on Linux still **not Bash**, even though both run inside Unix terminals?

### Exercise R — Choosing an Engine for a Workload

Given three needs:

1. A legacy Windows workflow using COM/WMI and `.NET Framework`-only modules.
2. A new script targeting Linux, macOS, and Windows processing objects and JSON.
3. A tool producing BOM-less UTF-8 logs and invoking native executables with Unicode arguments.

Choose the runtime or module/adapter split strategy, noting test conditions, supported versions, and remaining risks. Never choose an engine solely because it is "newer" or "already installed."

**Expected outcome:** Learners distinguish **Windows PowerShell 5.1** (`powershell.exe`, .NET Framework, `Desktop`, Windows-only) from **PowerShell 7+** (`pwsh`, modern .NET, `Core`, cross-platform), separate shell/host/terminal, recognize parser, module/API, filesystem, environment, encoding, and native command differences; choose appropriate runtimes, inspect `$PSVersionTable`, `Get-Command`, `$PROFILE`, `PSModulePath`, and `$LASTEXITCODE`, build guarded scripts and CI matrices, and never mistake **cross-platform PowerShell** for running Windows-specific features on every OS.
