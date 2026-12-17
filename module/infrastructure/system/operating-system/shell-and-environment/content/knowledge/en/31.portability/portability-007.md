# Differences between Windows PowerShell and modern PowerShell

## 1. Two PowerShell windows look alike yet don't necessarily run the same script

A Windows engineer runs familiar commands:

~~~powershell
Get-ChildItem
Get-Process
Get-Content -LiteralPath '.\settings.txt'
~~~

These commands can work in both **Windows PowerShell 5.1** and **PowerShell 7.x**. Yet when moving the script to CI, servers, or Linux hosts, subtle problems begin surfacing:

- The script writes text files with a different **encoding/BOM**, causing downstream parsers to misread Vietnamese text.
- A native executable receives **arguments with spaces or double quotes** differently than before.
- Windows administration modules work only with **.NET Framework/Windows PowerShell**.
- A statement using <code>??</code> or <code>ForEach-Object -Parallel</code> runs in PowerShell 7 yet fails to parse in 5.1.
- <code>powershell.exe</code> and <code>pwsh.exe</code> have **independent profiles, PSModulePath, runtimes, and versions**.
- Commands managing the registry or Windows services cannot run identically on Linux.
- <code>curl</code> resolves to a PowerShell alias in one environment yet to a native executable in another.
- CI finishes with status 0 even though a native tool failed, because the script didn't handle <code>$LASTEXITCODE</code>.

The lesson **"Differences between Windows PowerShell and modern PowerShell"** belongs to the **Portability** chapter in the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Per module objectives, learners master the command-line environment, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, and exit codes; practicing scripting, PATH, processes, and distinguishing Bash from PowerShell for safe, testable automation. Accordingly, this lesson focuses on **differences that alter execution outcomes** rather than merely comparing UIs.

**Learning objectives:**

1. Identify Windows PowerShell 5.1 and modern PowerShell (primarily PowerShell 7.x) by **actual process, version, and edition**.
2. Understand why both can be installed on the same machine while **not sharing all profiles, modules, or runtimes**.
3. Analyze differences between **.NET Framework** and **modern .NET**, Windows-only APIs, and running on Linux/macOS.
4. Use version-appropriate PowerShell language features: new operators, pipeline chaining, parallelism, and feature detection.
5. Preserve **native arguments, stdout/stderr, and exit codes** across versions.
6. Choose explicit encoding/BOM, newlines, culture, and serializers when exchanging data files.
7. Evaluate module compatibility and limitations of **Windows PowerShell Compatibility**.
8. Design controlled scripts, CI, and migration tests without breaking production systems.

**Version scope:** Windows PowerShell 5.1 is compared against the modern PowerShell 7.x line. At the time of writing in December 2026, Microsoft documentation has announced **PowerShell 7.6 (LTS)** on .NET 10; 7.5 on .NET 9 and 7.4 (LTS) on .NET 8 are other meaningful reference points. Newer releases may continue to evolve. **Every conclusion about features and OS support must be verified against the exact version installed on the target host**, rather than inferred from terminal window titles.

## 2. Naming: Windows PowerShell, PowerShell Core, and PowerShell 7

| Name | Version / branch | Primary runtime | Operating systems |
| --- | --- | --- | --- |
| **Windows PowerShell** | Primarily 5.1 on modern Windows | .NET Framework 4.x | Windows |
| PowerShell Core | Common name when PowerShell 6 launched | .NET Core | Windows, Linux, macOS |
| **PowerShell** (without "Windows") | 7.x | Modern .NET releases | Windows, Linux, macOS per supported release |
| PowerShell 7.4 | 7.x LTS branch on .NET 8 | .NET 8 | Cross-platform |
| PowerShell 7.5 | Stable branch on .NET 9 | .NET 9 | Cross-platform |
| PowerShell 7.6 | 7.x LTS branch on .NET 10 | .NET 10 | Cross-platform |

**Never confuse Windows PowerShell 5.1 with PowerShell 7 running on Windows.** Both processes can access drive C:, the registry, and services while displaying familiar prompts, yet they do not share a .NET runtime or the same set of cmdlets/modules.

A PowerShell script **does not automatically become portable** simply because PowerShell 7 runs on Linux; the script can still invoke Windows-only commands, Win32 COM, native EXEs, the registry, or Windows-style paths.

### 2.1. Most core syntax remains familiar

~~~powershell
$items = Get-ChildItem -LiteralPath '.'
$items | Where-Object { -not $_.PSIsContainer } |
    Select-Object Name, Length
~~~

Pipelines **pass objects** between cmdlets, and many core constructs predate 7.x. Yet "still parses" does not prove identical behavior: providers, file encodings, .NET APIs, module implementations, and executable resolution can all differ.

### 2.2. "Modern PowerShell" is not a separate binary named PowerShellNew

In practice, "modern PowerShell" refers to **PowerShell 7.x**, invoked as <code>pwsh</code>/<code>pwsh.exe</code>. Never determine the runtime from a "Windows Terminal" UI tab label: **Windows Terminal is only a terminal host**, capable of running Windows PowerShell, PowerShell 7, CMD, or WSL.

## 3. Identifying the right process: powershell.exe and pwsh.exe

On Windows, the two common executables are:

~~~powershell
# Windows PowerShell 5.1:
powershell.exe -NoProfile -Command '$PSVersionTable.PSVersion.ToString()'

# PowerShell 7+:
pwsh.exe -NoProfile -Command '$PSVersionTable.PSVersion.ToString()'
~~~

These commands only work when the respective executable is installed and resolvable via PATH. To avoid picking the wrong version accidentally, critical automation should verify the **exact path** of the deployed executable.

### 3.1. Verification commands from inside a session

~~~powershell
$PSVersionTable |
    Select-Object PSVersion, PSEdition, OS, Platform

$PSVersionTable.PSVersion.ToString()
$PSVersionTable.PSEdition
$PSHOME
(Get-Process -Id $PID).Path
~~~

Values to inspect:

- <code>PSVersion</code>: actual engine version.
- <code>PSEdition</code>: normally <code>Desktop</code> on Windows PowerShell 5.1, <code>Core</code> on PowerShell 7.x.
- <code>PSHOME</code>: installation directory of the running PowerShell edition.
- <code>PID</code> and process path: verify the actual executing process, not just profile/terminal icons.

**Note:** not every property on <code>$PSVersionTable</code> exists or appears identically across every version. Scripts should check property presence before printing portable diagnostic data.

### 3.2. Checking which command resolves from PATH

~~~powershell
Get-Command powershell.exe -ErrorAction SilentlyContinue
Get-Command pwsh.exe -ErrorAction SilentlyContinue
Get-Command pwsh -All -ErrorAction SilentlyContinue
~~~

These commands separate current-shell program resolution from the **job's runtime configuration**. Under CI or Task Scheduler, PATH can differ from an interactive terminal; pinning a managed executable path/version is more reliable.

### 3.3. On Linux and macOS

Normally only <code>pwsh</code> exists if PowerShell is installed for that platform. <code>powershell.exe</code> is the Windows PowerShell binary name, not a portable alias.

~~~sh
# Only if PowerShell is installed:
pwsh -NoProfile -Command '$PSVersionTable.PSVersion.ToString()'
~~~

In a Unix shell, outer single quotes protect <code>$PSVersionTable</code> so **PowerShell** evaluates it rather than local Bash/zsh. When invoking from CMD or another PowerShell, caller-layer quoting follows its own rules.

## 4. Side-by-side installation: upgrading PowerShell does not replace Windows PowerShell

PowerShell 7 is designed to install **side-by-side** with Windows PowerShell 5.1. On Windows, a system commonly has:

~~~text
Windows PowerShell 5.1
  powershell.exe
  C:\Windows\System32\WindowsPowerShell\v1.0\

PowerShell 7.x
  pwsh.exe
  C:\Program Files\PowerShell\7\
~~~

These are **common** locations, not guarantees for every ZIP install, architecture, or packaging method. PowerShell 7 may be installed via MSI, winget, Microsoft Store, or ZIP per policy.

### 4.1. Why does side-by-side matter?

- Legacy Windows apps and management tools can keep calling <code>powershell.exe</code>.
- Newer scripts can target <code>pwsh.exe</code> and modern features.
- There is no need to "swap DLLs inside" Windows PowerShell to upgrade 5.1 to 7.
- You can test migrations on the newer engine and compare outputs before switching launchers/schedulers.
- However, **the two processes do not share session state** just because they live on the same host.

### 4.2. Task Scheduler and CI must explicitly choose the engine

A Windows scheduled task may configure:

~~~text
Program: powershell.exe
Arguments: -NoProfile -NonInteractive -File C:\Jobs\run.ps1
~~~

If you install PowerShell 7 yet leave Program set to <code>powershell.exe</code>, the task **still invokes Windows PowerShell**. To use PowerShell 7, Program/script must switch to <code>pwsh.exe</code> or its explicit path after compatibility testing.

**Never bulk-update Task Scheduler jobs** via find-and-replace. Verify module dependencies, argument parsing, execution policies, credentials, code pages, and status propagation.

## 5. Why changing runtimes is a major shift

Windows PowerShell 5.1 is tied to **.NET Framework 4.x**. PowerShell 7.x runs on **modern .NET** and advances alongside its runtime branch. This is more than bumping an engine version number.

~~~mermaid
flowchart TD
    A["PowerShell script"] --> B{"Engine?"}
    B --> C["Windows PowerShell 5.1 / Desktop"]
    B --> D["PowerShell 7.x / Core"]
    C --> E[".NET Framework 4.x"]
    D --> F["Modern .NET"]
    E --> G["Windows-specific assemblies / COM"]
    F --> H["Cross-platform APIs / library differences"]
    G --> I["Module, file, network, OS outcomes"]
    H --> I
~~~

(Wait — note the fence marker: VI used `~~~mermaid` at line 165 and `~~~` at line 176! Let's make sure we use `~~~` at both open and close, matching rule 4!)

### 5.1. Types of code likely affected

- Direct calls to <code>[System.*]</code> and .NET constructors/methods.
- Loading assemblies built exclusively for .NET Framework.
- COM automation on Windows.
- Reflection, serialization, and culture handling.
- TLS, HTTP APIs, certificate stores, and networking.
- Binary modules shipping DLLs dependent on Windows-only/Framework-only APIs.
- Native executables invoked through shells with differing quoting/encoding.

### 5.2. Identical type names do not mean binary compatibility

A script can parse identically yet fail at runtime on <code>Add-Type -AssemblyName ...</code>, DLL loading, or method overload resolution. Test **actual operations**, not merely whether <code>Import-Module</code> returns without error.

### 5.3. Never infer every feature from version strings

Do not write conditions assuming "if major = 7 then every API works." Engine version, OS, architecture, module version, host, runtime, and actual permissions all matter. Use **capability checks** whenever possible: does the command exist, does the module match versions, are parameters present, and does the target OS support the API?

## 6. Pick the right runtime instead of trying to make everything portable

Some scripts handle **pure Windows administration**: registry, Active Directory, COM automation, Event Log, Windows services, Group Policy. Those scripts do not need to run on Linux.

Conversely, general tasks like JSON transformation, report generation, REST API calls, text/path processing, and native-executable orchestration benefit substantially from PowerShell 7.

### 6.1. Initial selection matrix

| Need | Suggested runtime | What must be verified |
| --- | --- | --- |
| Legacy Windows module supporting only 5.1 | Windows PowerShell 5.1 or compatibility mode | Actual module and dependencies |
| Cross-platform script | PowerShell 7.x | OS APIs, native tools, encoding |
| Linux/macOS CI | Installed/pinned <code>pwsh</code> | Version, filesystem, Bash caller |
| Legacy COM/Framework-specific DLL | May require Windows PowerShell | Platform/runtime support |
| JSON/CSV/automated reporting | PowerShell 7.x is usually convenient | Schema, byte encoding, culture |
| PowerShell 7 script calling a 5.1 module | Windows Compatibility where appropriate | Implicit remoting, serialized results |
| Using newer 7.x syntax | PowerShell 7 at required minimum version | Actual runtime in CI/Task Scheduler |
| Script calling Windows-specific native tools | PowerShell per Windows policy | PATH, executables, cmd/argv semantics |

**Part 1 takeaway:** never assume "newer PowerShell runs everything old." Pick the engine per the **command/module/OS contract**, then test the real version with realistic data and permissions.

## 7. Profiles and startup: the two engines don't share one default config

When opening interactive PowerShell, each engine can load profile scripts scoped to user, host, or all users. Because both versions install separately, profile paths and contents **need not match**.

### 7.1. Inspect related profiles inside the target engine

~~~powershell
$PROFILE
$PROFILE.CurrentUserCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.AllUsersAllHosts
~~~

<code>$PROFILE</code> is a string object with extra note properties provided by PowerShell. Inspect these values strictly inside the **exact engine under investigation**. Files may not exist yet, and displaying a path does not mean the profile was auto-created.

### 7.2. Why does PowerShell 5.1 find a tool while pwsh doesn't?

Suppose the Windows PowerShell profile added an SDK to PATH and defined a <code>build</code> function. After installing PowerShell 7, a new <code>pwsh</code> terminal may:

- Not execute the same user profile.
- Not load the same module/tool integration.
- Inherit a different PATH from its launcher.
- Have different version managers, PSReadLine, or aliases.

Do not solve this by blindly copying the 5.1 profile into the 7 profile without review. Profiles can contain Windows-only commands, load legacy assemblies, draw terminal-dependent prompts, or emit stdout that corrupts CI logs.

### 7.3. `-NoProfile` does not clear the environment

~~~powershell
# Verify version in a process without loading PowerShell profiles.
pwsh -NoProfile -Command '$PSVersionTable.PSVersion.ToString()'
~~~

<code>-NoProfile</code> skips loading profile scripts per startup rules, yet the process **still inherits environment variables from its launcher**. In CI, use pinned executable versions and explicit job environments rather than relying on interactive profiles for dependencies.

### 7.4. Cwd and profiles are separate concerns

PowerShell starts in the current working directory set by its launcher. Installing the same engine in Windows Terminal or Task Scheduler does not make cwd the project root. Inside scripts:

~~~powershell
# Directory containing the running script file, when run as a script file.
$PSScriptRoot

# Session working directory:
Get-Location
~~~

<code>$PSScriptRoot</code> and cwd can differ. Use <code>Join-Path -Path $PSScriptRoot -ChildPath ...</code> for resources shipped alongside the script; for user-supplied inputs, define explicit path resolution rules.

## 8. PSModulePath and module discovery: same module name, different load locations

<code>$env:PSModulePath</code> lists directories where PowerShell searches for modules. Windows PowerShell and PowerShell 7 have **separate locations**; on Windows, PowerShell 7 may also include certain Windows PowerShell module paths for compatibility.

### 8.1. Compare module sources, not just names

~~~powershell
$env:PSModulePath -split [IO.Path]::PathSeparator

Get-Module -ListAvailable |
    Select-Object Name, Version, PSEdition, Path
~~~

<code>[IO.Path]::PathSeparator</code> splits PATH-like lists per OS/runtime: semicolons on Windows, colons on Unix. PowerShell modules also follow edition-specific module paths and autoload rules.

### 8.2. A discovered module isn't guaranteed to work

<code>Get-Module -ListAvailable</code> indicates a module was discovered on module paths; it **does not guarantee**:

- Binary DLLs load on the current runtime.
- The module supports that OS/architecture.
- Every cmdlet exists or has matching parameters.
- Backing applications/services are installed.
- Permission policies allow the command to run.
- Module version matches the script's expectations.

After <code>Import-Module</code>, verify actual commands, types, and execution results inside a **test environment**.

### 8.3. PowerShell Gallery and scoped module installation

Module installation can be scoped to <code>CurrentUser</code> or <code>AllUsers</code> depending on tool/version/OS. A module installed under Windows PowerShell is not automatically installed for PowerShell 7, or vice versa.

In automation, pin module versions and trusted repositories rather than relying on `Install-Module` working on a laptop. Installing modules modifies filesystems and shared environments, so never run it directly in production solely to test this lesson.

### 8.4. PSEdition does not prove every module is portable

A module manifest can declare <code>CompatiblePSEditions</code>. That metadata is useful, yet does not replace testing compatibility with runtime/OS and dependent DLLs. Omitting a property is not enough to infer automatic compatibility or incompatibility.

## 9. Feature detection: check real capabilities instead of guessing versions

A module may aim to run on both Windows PowerShell 5.1 and PowerShell 7.6. Proper design typically follows:

1. Pick a **minimum supported version**.
2. If new syntax fails to parse on 5.1, never place that syntax directly in a file parsed by 5.1.
3. Check runtime edition/platform, module, and command requirements.
4. Use tested legacy/fallback paths where needed.
5. Fail with a clear message when no safe execution path exists.

### 9.1. Checking engine version

~~~powershell
if ($PSVersionTable.PSVersion.Major -lt 7) {
    Write-Output 'Running Windows PowerShell or older engine'
}
else {
    Write-Output 'Running PowerShell 7 or newer'
}
~~~

This is easy to read yet insufficient to determine OS. A script can run in PowerShell 7 on **Windows, Linux, or macOS**; never assume major 7 implies the Registry provider or Windows COM exists.

### 9.2. Checking cmdlet and parameter availability

~~~powershell
$cmd = Get-Command -Name 'ForEach-Object' -ErrorAction SilentlyContinue

$hasParallel = $false
if ($null -ne $cmd) {
    $hasParallel = $cmd.Parameters.ContainsKey('Parallel')
}

[pscustomobject]@{
    PSVersion = $PSVersionTable.PSVersion.ToString()
    HasParallel = $hasParallel
}
~~~

This demonstrates checking parameter availability. In complex scenarios, dynamic parameters, module versions, and command shadowing/aliases may require deeper checks.

### 9.3. Never hide new syntax behind an if when the 5.1 parser rejects it

~~~powershell
# DO NOT put PowerShell 7 syntax inside a script that 5.1 must parse:
# if ($PSVersionTable.PSVersion.Major -ge 7) {
#     $value = $maybeNull ?? 'default'
# }
~~~

Windows PowerShell 5.1 **parses the entire file before executing conditional branches**, so <code>??</code> still causes a parse error even though that branch won't run.

If 5.1 compatibility is required, use syntax 5.1 parses in that file—or put PowerShell 7 code in a separate script/module invoked only by `pwsh` after launcher engine selection.

### 9.4. Capability checks must also consider permissions

A command may exist yet lack rights to access the registry, processes, or services. Automation success criteria must check **permissions**, input files, endpoints, and backend state—not merely whether `Get-Command` returns an object.

## 10. New language features absent in 5.1

PowerShell 7.x added several syntax constructs that **fail to parse** in Windows PowerShell 5.1.

| Feature | PowerShell 5.1 | PowerShell 7.x | Example |
| --- | --- | --- | --- |
| Ternary operator | Unsupported | Available since 7.0 | <code>$ok ? 'yes' : 'no'</code> |
| Null-coalescing | Unsupported | Available since 7.0 | <code>$x ?? 'default'</code> |
| Null-coalescing assignment | Unsupported | Available since 7.0 | <code>$x ??= 'default'</code> |
| Pipeline chain operators | Unsupported | Available since 7.0 | <code>command1 && command2</code> |
| <code>ForEach-Object -Parallel</code> | Not built-in by default | Available since 7.0 | Multi-runspace task |
| <code>??</code> null semantics | Absent | Present | Does not conflate with empty strings |
| Null-conditional operators | Absent | Available since PowerShell 7 | Null-safe member access |
| Newer .NET APIs | Not present by default | Depends on .NET and OS | Methods/types differ |

**Do not assume every PowerShell 7.0 feature behaves identically in 7.6.** Native argument passing, JSON formatting, error handling, and engine details evolved across minor releases.

### 10.1. Ternary operator in PowerShell 7

~~~powershell
$passed = $true
$message = $passed ? 'PASS' : 'FAIL'
$message
~~~

5.1-compatible equivalent:

~~~powershell
$passed = $true
if ($passed) {
    $message = 'PASS'
}
else {
    $message = 'FAIL'
}
$message
~~~

Both are readable; if 5.1 must be supported, use `if/else` to avoid newer parser syntax.

### 10.2. Null-coalescing is not truthiness checking

~~~powershell
# PowerShell 7+ only:
$value = $null
$effective = $value ?? 'fallback'
~~~

`??` triggers the fallback only when the value is **null**, not merely falsy in boolean conversion. Empty string `''`, `0`, and `$false` carry distinct meanings from null in many application contracts.

5.1-compatible form:

~~~powershell
$value = $null
if ($null -eq $value) {
    $effective = 'fallback'
}
else {
    $effective = $value
}
~~~

### 10.3. Pipeline chaining `&&` and `||` is not `cmd.exe`

~~~powershell
# PowerShell 7+, expresses running next step on success or failure.
Get-Item -LiteralPath '.' && Write-Output 'Exists'
~~~

Windows PowerShell 5.1 does not recognize `&&` or `||` as pipeline chain operators. In PowerShell 7, these operators rely on **PowerShell pipeline success/failure**, rather than matching Bash/`cmd.exe` exit status handling in every case.

Use `if`, `try/catch`, and explicit status checks when 5.1 compatibility is required.

### 10.4. PS7-only syntax belongs in separate files when supporting 5.1

Never generate PowerShell 7 code as strings and invoke `Invoke-Expression` as a "compatibility trick": it adds an extra parser layer and opens injection risks. Let the launcher select `pwsh` explicitly for PS7 scripts, or write scripts in the shared syntax subset.

## 11. `ForEach-Object -Parallel` and runspace boundaries

PowerShell 7 includes:

~~~powershell
# PowerShell 7+:
1..4 | ForEach-Object -Parallel {
    [pscustomobject]@{
        Item = $_
        Square = $_ * $_
    }
} -ThrottleLimit 2
~~~

In Windows PowerShell 5.1, `ForEach-Object -Parallel` is not present by default. External modules may offer different concurrency constructs, which do not turn the snippet above into a 5.1 built-in.

### 11.1. Parallelism is not automatically faster

If each task is tiny, creating/switching runspaces, scheduling, and serialization overhead can outweigh compute time. For I/O/network work, parallelism helps when paired with throttling, timeouts, and error collection.

### 11.2. Process environment is shared state

Parallel scriptblocks can execute across **runspaces inside the same OS process**. Variables like `$env:PATH` or `$env:APP_MODE` belong to the process environment and are visible/mutable across runspaces. Never treat `$env:` as thread-local state.

Pass configuration via immutable arguments or explicitly managed objects. When parallel tasks require differing environments and native executables, prefer **process isolation** instead of mutating PATH inside one PowerShell process.

### 11.3. Output order and aggregation

Under parallel execution, completion order need not match input order. If downstream requires ordering, attach a sequence/index and sort by key after collecting results rather than relying on timing luck. If jobs produce side effects, enforce locking/idempotence just as in Bash automation.

### 11.4. Do not confuse `ThreadJob` with `Start-Job`

`Start-Job` normally spawns separate processes per runtime; `Start-ThreadJob` uses in-process runspaces per module/version behavior. They differ in isolation, serialization, memory, and environment sharing. PowerShell 7.6 also adjusted packaging of the ThreadJob module; if scripts call module-qualified cmdlets, test against the exact version.

## 12. Native executables are where portability breaks most easily

PowerShell cmdlets receive arguments and objects via PowerShell parameter binding. Native executables receive **OS-level command-line arguments** and implement their own syntax/quoting rules.

Example:

~~~powershell
& 'C:\Tools\example.exe' '--name' 'A B' '--output' 'result.json'
~~~

In PowerShell 5.1, serializing PowerShell arguments into a native Windows command line suffers from historical quirks, especially with **empty strings** and **embedded double quotes**.

### 12.1. PowerShell 7.3 changed native argument passing

Starting in PowerShell 7.3, `$PSNativeCommandArgumentPassing` controls behavior:

| Value | Core meaning | Key note |
| --- | --- | --- |
| `Legacy` | Historical native argument passing | Can drop empty args/embedded quotes in certain cases |
| `Standard` | Modern argument passing preserving more edge cases | Still depends on target executable's parser |
| `Windows` | Like Standard, automatically falling back to Legacy for specific Windows legacy executables/file types | Falls back for `cmd.exe`, `.bat`, `.cmd`, etc. per PS version |

On Windows, modern PS7 defaults to `Windows`; on Linux/macOS it defaults to `Standard`. Check the exact list of fallback executables/extensions against the running PowerShell version, especially for `cmd.exe`, `.bat`, and `.cmd`.

### 12.2. Check version before reading the new preference

~~~powershell
if ($PSVersionTable.PSVersion -ge [version]'7.3') {
    $PSNativeCommandArgumentPassing
}
else {
    Write-Output 'Using older native argument behavior'
}
~~~

**Never** write a 5.1 script assuming the new preference alters behavior when the engine lacks it. If changing the preference, understand script/process impact and never overwrite a shared global session without restoring it.

### 12.3. Argument arrays help locally, not across every downstream parser

~~~powershell
$tool = 'C:\Tools\example.exe'
$arguments = @('--input', 'a b.txt', '--format', 'json')

# Run only when the executable is verified as the intended tool:
# & $tool @arguments
~~~

Arrays/splatting manage boundaries inside PowerShell source. Yet if the tool is a batch file/command processor, an extra **CMD parsing layer** still runs; for untrusted inputs containing metacharacters, use another API/data protocol or strict validation. Never claim arrays eliminate injection in every launcher.

### 12.4. Stop-parsing token `--%` is not a universal fix

On Windows, PowerShell provides the stop-parsing token `--%` in certain native invocations. It tells PowerShell not to interpret the remainder of the line under normal rules, yet carries severe limits (line-scoped, Windows-style env expansion).

Never treat `--%` as universal protection for arbitrary inputs or portable syntax on Unix. Simplify launchers and pass typed arguments, config files, or structured stdin where supported.

## 13. `$LASTEXITCODE`, `$?`, and error records are not interchangeable

In PowerShell, cmdlets, scriptblocks, and native executables signal errors through multiple mechanisms. Upgrading from 5.1 to 7.x does not remove the need to understand them.

### 13.1. Three distinct signals

| Signal | Purpose | Limitation |
| --- | --- | --- |
| `$LASTEXITCODE` | Numeric exit code from the last relevant native executable | Can be stale if a native tool wasn't just called |
| `$?` | Boolean success of the last PowerShell statement/pipeline | Does not hold numeric exit codes |
| PowerShell ErrorRecord/exception | Cmdlet errors and terminating errors | Non-terminating errors may not halt the script |

Windows example using a built-in native executable:

~~~powershell
& cmd.exe /d /c exit /b 7
$nativeCode = $LASTEXITCODE

Write-Output "Native code: $nativeCode"

if ($nativeCode -ne 0) {
    Write-Error "Native tool failed with code $nativeCode"
}
~~~

**In automation**, merely calling `Write-Error` while letting the launcher see exit 0 can give CI a false pass. Define the job contract: `exit $nativeCode` or `throw` with launcher-managed exit status.

### 13.2. `$ErrorActionPreference` does not automatically catch native failures

~~~powershell
$ErrorActionPreference = 'Stop'

# Do not assume a nonzero native tool automatically triggers try/catch
# like a terminating cmdlet error across every version:
# & some-native-tool.exe --check
~~~

PowerShell 7 added `$PSNativeCommandUseErrorActionPreference` in newer releases to integrate nonzero native exits into error handling. Yet behavior and defaults **depend on version/setting**, and tools like `robocopy` assign special meanings to nonzero codes.

**Most portable and diagnosable pattern:** capture the exit code right after the native command, map per tool documentation, and return exit statuses deliberately.

### 13.3. Non-terminating cmdlet errors still require handling

~~~powershell
try {
    Get-Item -LiteralPath '.\missing-file.txt' -ErrorAction Stop |
        Out-Null

    Write-Output 'Input exists'
}
catch {
    Write-Output 'Input is not available'
}
~~~

`-ErrorAction Stop` promotes compatible cmdlet errors into terminating errors catchable by `try/catch`. Without `-ErrorAction Stop`, some errors allow subsequent logic to continue. Conversely, never mutate `$ErrorActionPreference = 'Stop'` across a caller's whole session in dot-sourced scripts without proper scoping/restoration.

### 13.4. Pipelines and redirections change error visibility

~~~powershell
# 2>&1 merges the error stream into success output per PowerShell behavior.
# Never use a merged stream to emit machine-readable JSON.
# & some-native-tool.exe 2>&1 | Out-String
~~~

A native program can write progress to stderr while exiting 0. Never treat "any stderr text" as an automatic failure; rely on exit status and tool contracts. PowerShell 7 also changed aspects of native stderr handling compared to Windows PowerShell 5.1, so test against real commands rather than mock cmdlets.

## 14. Standardizing CI output: objects, strings, streams, transcripts

PowerShell is an **object pipeline shell**, while native tools and external consumers exchange text/bytes. A statement:

~~~powershell
Get-Process | Select-Object -First 2 Name, Id
~~~

sends objects to the formatting system, with no promise that text columns keep fixed spacing across different terminals.

### 14.1. Never parse `Format-Table` text

~~~powershell
# For human viewing only:
Get-Process | Select-Object -First 2 Name, Id | Format-Table
~~~

Table layout changes with terminal width, host, culture, object formatting, and version. When CI needs data, use `ConvertTo-Json`, `Export-Csv`, or an explicit schema.

~~~powershell
[pscustomobject]@{
    Status = 'ok'
    Items  = 2
    Engine = $PSVersionTable.PSVersion.ToString()
} | ConvertTo-Json -Compress
~~~

### 14.2. Never print debug text onto stdout meant for JSON

If the contract expects **a single JSON document on stdout**, a preceding `Write-Output 'Starting...'` breaks downstream parsing. Send diagnostics to an appropriate stream and let the caller collect status.

~~~powershell
# Machine-oriented output:
[pscustomobject]@{ Passed = $true } | ConvertTo-Json -Compress

# Error diagnostics must be handled separately from output data.
~~~

### 14.3. `Start-Transcript` is not a data serializer

Transcripts record interactive/session text for auditing/debugging, not byte-for-byte JSON artifacts. They can capture sensitive information and depend on host/culture. Never publish transcripts publicly or feed them to automated downstream parsers.

### 14.4. Byte streams from native output can be transformed

In Windows PowerShell 5.1, native stdout redirected through PowerShell passes through text decoding/encoding per runtime settings, potentially altering binary bytes. PowerShell 7.4 added improvements preserving raw bytes in specific **native stdout redirection** cases.

**Never infer that every native-to-cmdlet pipeline is byte-preserving on PowerShell 7.x.** When an executable emits tar/ZIP/image or binary payloads, use binary streaming APIs, native redirection, or checksummed file transfers, verifying hashes/lengths before and after.

## 15. Encoding/BOM: differences that corrupt Vietnamese files even when text looks identical

This is one of the highest-impact differences for portable scripts.

### 15.1. Default encodings differ

| Task | Common in Windows PowerShell 5.1 | Common in PowerShell 7.x |
| --- | --- | --- |
| <code>Out-File</code>, redirection <code>></code> | UTF-16LE with BOM | UTF-8 without BOM |
| <code>Set-Content</code> creating a new file | May default to ANSI/default code page | UTF-8 without BOM |
| <code>Export-Csv</code> | Often defaults to ASCII with legacy behavior | UTF-8 without BOM |
| <code>-Encoding UTF8</code> | Writes UTF-8 **with BOM** | UTF-8 **without BOM** in modern releases |
| <code>$OutputEncoding</code> piping to native | Often defaults to ASCII | Defaults to UTF-8 without BOM |
| Reading UTF-8 no-BOM script with non-ASCII | Can misread under legacy code page | Normally reads UTF-8 properly |

These rows describe **typical Microsoft-documented defaults** and do not replace checking exact cmdlets/versions/parameters. Existing files, appending, and pre-existing BOMs can alter results.

### 15.2. Why does encoding visibly break Vietnamese text?

`Tiếng Việt có dấu` contains non-ASCII code points. A file in UTF-8 without BOM, UTF-8 with BOM, or UTF-16LE BOM can look identical in Unicode-aware editors while having **different byte sequences**. Parsers expecting UTF-8 may trip on unexpected BOMs, NUL bytes, or mangled characters.

In shell scripting, failures look like:

- Failed JSON/CSV imports.
- Bash/Unix utilities encountering stray control characters.
- Checksum mismatches between Windows and Linux.
- Unicode turning into question marks or mojibake.
- 5.1 scripts misinterpreting Vietnamese string literals in UTF-8 no-BOM source files.

### 15.3. Writing UTF-8 without BOM compatibly across both 5.1 and 7

~~~powershell
# Run only in a test directory you own.
$path = Join-Path ([IO.Path]::GetTempPath()) 'lesson-utf8.txt'

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[IO.File]::WriteAllText($path, 'Tiếng Việt', $utf8NoBom)

[byte[]]$bytes = [IO.File]::ReadAllBytes($path)
[pscustomobject]@{
    Path   = $path
    Bytes  = $bytes.Length
    HasBom = (
        $bytes.Length -ge 3 -and
        $bytes[0] -eq 239 -and
        $bytes[1] -eq 187 -and
        $bytes[2] -eq 191
    )
}
~~~

<code>WriteAllText</code> calls the .NET API with an explicit encoding object, independent of edition-specific <code>Out-File -Encoding</code> defaults. However, script source files containing Vietnamese literals still must be **decoded properly by the engine**: in Windows PowerShell 5.1, saving the `.ps1` file as UTF-8 with BOM may be necessary for Unicode literals to parse properly.

**Never run the snippet above against someone else's files**: <code>WriteAllText</code> overwrites existing files. In practice, pick an isolated path/name, check for conflicts, and clean up per ownership.

### 15.4. BOM may be needed for PS5.1 source yet avoided for data

A **`.ps1` script** containing Unicode literals and targeting Windows PowerShell 5.1 may require UTF-8 **with BOM** so the engine detects UTF-8 properly. Conversely, a **JSON/CSV artifact exchanged with Unix tools** should normally be UTF-8 without BOM per consumer contract.

Thus **"UTF-8 is right" is incomplete**: specify *UTF-8 with or without BOM*, file role, parser version, and EOL.

### 15.5. LF/CRLF and code pages

BOM is only one piece. Windows uses CRLF in many text files while Unix uses LF. PowerShell scripts with CRLF generally run cross-platform when encoding is right, yet hashed, signed, or strictly parsed data can demand a specific EOL.

On Windows, <code>[Console]::OutputEncoding</code>, <code>$OutputEncoding</code>, and console code pages interact with terminals/pipes, yet do not replace specifying **file encoding**. Never modify machine-wide code pages to "fix Unicode" when the bug is in file reading/writing.

## 16. CSV: `#TYPE` headers, delimiters, and culture

A CSV-exporting script can succeed in both engines while generating **non-equivalent files**.

### 16.1. `-NoTypeInformation` for explicit formatting

Windows PowerShell 5.1 emits a <code>#TYPE ...</code> metadata header line at the top of CSVs by default; starting in PowerShell 6, <code>Export-Csv</code> omits it by default.

~~~powershell
# Cross-version compatible structure with explicit -NoTypeInformation.
$rows = @(
    [pscustomobject]@{ Name = 'alpha'; Count = 1 }
    [pscustomobject]@{ Name = 'beta';  Count = 2 }
)

# Write only to a new path inside a test directory you own.
# $rows | Export-Csv -LiteralPath './sample.csv' -NoTypeInformation
~~~

For real output, also specify encoding per version capability and consumer contract. In Windows PowerShell 5.1, <code>-Encoding UTF8</code> emits a BOM; PowerShell 7 treats <code>UTF8</code> as no-BOM. If consumers strictly require cross-version no-BOM, use an explicit encoding API like .NET or a verified conversion step.

### 16.2. Culture can change delimiters and number/date formatting

~~~powershell
Get-Culture
(Get-Culture).TextInfo.ListSeparator
~~~

<code>Export-Csv -UseCulture</code> selects the list separator from the active culture. CSVs created on a semicolon-locale machine vs. a comma-locale machine can break strict consumers.

Never treat a personal machine's delimiter as a protocol. Specify delimiter, quoting, newlines, encoding, and date/number formats in the data contract. To emit numeric text invariant across cultures, use explicit formatting options or .NET invariant culture per schema.

### 16.3. CSV does not preserve original object types

<code>Export-Csv</code> serializes property values as strings; upon <code>Import-Csv</code>, objects come back with string-typed properties. Never expect `DateTime`, `Int32`, or arrays to round-trip accurately without an explicit schema/parser.

## 17. JSON: depth, key casing, arrays, and version-dependent behavior

PowerShell has long included <code>ConvertTo-Json</code> and <code>ConvertFrom-Json</code>, yet details evolved across versions.

### 17.1. `ConvertTo-Json` has a default depth that must be controlled

~~~powershell
$data = [pscustomobject]@{
    Name = 'example'
    Config = [pscustomobject]@{
        Limits = [pscustomobject]@{ Max = 3 }
    }
}

$data | ConvertTo-Json -Depth 8 -Compress
~~~

Default <code>-Depth</code> can truncate or flatten nested data unexpectedly. Newer PowerShell emits warnings on insufficient depth where older versions stayed quieter. Pick an appropriate depth and validate JSON/schemas after serializing rather than guessing.

### 17.2. `-AsHashtable` is absent in Windows PowerShell 5.1

~~~powershell
# PowerShell 6+ only in versions supporting -AsHashtable:
# '{"Name":"A","name":"B"}' | ConvertFrom-Json -AsHashtable
~~~

Starting in PowerShell 6, <code>ConvertFrom-Json -AsHashtable</code> handles JSON keys differing only by case or special characters awkward for `PSCustomObject`. Starting in PowerShell 7.3, it returns an `OrderedHashtable` preserving insertion order per parser rules.

If scripts must run on 5.1, never call <code>-AsHashtable</code> without feature detection/fallback. Distinguish case-sensitive JSON schema keys from PowerShell's normally case-insensitive property binding.

### 17.3. Comments, dates, and single-element arrays

PowerShell 5.1 and 6/7 differ in handling **JSON comments**, date conversions, and advanced parameters. Standard JSON forbids comments, so avoid relying on parsers accepting them in shared formats.

A single-element JSON array can lose its array wrapper due to PowerShell pipeline enumeration during round-trips. Test array shapes and use options like <code>-NoEnumerate</code> where supported by version, or another JSON API with a strict contract.

### 17.4. Never treat JSON console display as proof of schema

Console output may format an object nicely as a table while serialization changes nested key casing, date strings, or escaping. During migrations, compare **parsed JSON values/schemas** and raw bytes when needed, not visual previews.

## 18. Locale, timezone, and normalization: differences beyond syntax

Scripts pulling dates, numbers, or paths from the environment are affected by:

- Current culture and UI culture.
- OS timezone, DST, locale data, and .NET globalization backends.
- Console and native tool process encodings.
- Filesystem case sensitivity and Unicode normalization.
- Windows/Linux/macOS platforms and permission policies.

### 18.1. Inspect culture without changing the machine

~~~powershell
[pscustomobject]@{
    Culture    = (Get-Culture).Name
    UICulture  = (Get-UICulture).Name
    TimeZone   = [TimeZoneInfo]::Local.Id
    PowerShell = $PSVersionTable.PSVersion.ToString()
}
~~~

Never serialize machine-readable dates via `(Get-Date).ToString()` without a format when downstream parsers expect a specific day/month order.

### 18.2. Use ISO 8601 and UTC/offsets in contracts

~~~powershell
$timestamp = [DateTimeOffset]::UtcNow.ToString('o')
$timestamp
~~~

.NET's <code>o</code> format is a round-trip ISO 8601 format preserving timezone info. Specify which fields use UTC vs. local offsets, and how DST is handled. Never mix offsetless local timestamps across hosts in different timezones.

### 18.3. Filesystem case sensitivity

On typical Windows NTFS, filenames are normally resolved case-insensitively by default; Linux filesystems are normally case-sensitive. A script referencing <code>Config.JSON</code> when the real file is <code>config.json</code> may fail only after migrating to Linux.

Never normalize paths by lowercasing everything: on case-sensitive filesystems that points to a **different** path. Use actual casing, <code>Join-Path</code>/<code>Resolve-Path</code> APIs, and test on the target filesystem.

## 19. Command aliases and shadowing: one command name, many possible targets

PowerShell resolves command names across aliases, functions, cmdlets, and external applications. This matters enormously when migrating between Windows PowerShell and PowerShell 7 or between Windows and Linux.

~~~powershell
Get-Command curl -All -ErrorAction SilentlyContinue
Get-Command wget -All -ErrorAction SilentlyContinue
Get-Command where -All -ErrorAction SilentlyContinue
Get-Command python -All -ErrorAction SilentlyContinue
~~~

In Windows PowerShell 5.1, <code>curl</code> and <code>wget</code> often aliased <code>Invoke-WebRequest</code>. In modern PowerShell, those aliases should not be assumed present as before; on Linux/macOS, <code>curl</code> usually resolves to the native program if installed.

### 19.1. Use `Get-Command` to tell them apart

If a native tool is needed, specify <code>curl.exe</code> on Windows when available at the right version. If a cmdlet is intended, call <code>Invoke-WebRequest</code> or <code>Invoke-RestMethod</code> directly instead of relying on aliases.

Never assume an external program resolved from PATH is trusted solely because command resolution returned a path: verify provenance, file permissions, and directory precedence.

### 19.2. `where` in PowerShell is not `where.exe`

In PowerShell, <code>where</code> is normally an alias for <code>Where-Object</code>; on Windows, <code>where.exe</code> is a separate native executable. Both differ in inputs, outputs, and statuses. A snippet copied from CMD to PowerShell can misbehave if using the short name.

### 19.3. On Unix, cmdlets do not replace all coreutils

PowerShell defines familiar aliases like <code>ls</code> and <code>cat</code> depending on version/OS, yet parameters of <code>Get-ChildItem</code>/<code>Get-Content</code> do not match GNU/BSD utilities. In cross-platform automation, use **full cmdlet names** for clarity, or invoke the exact installed/pinned native executable.

### 19.4. Diagnose with `Get-Command -All` and `PSModulePath`

A module or function loaded from a profile can shadow another command. In CI, <code>-NoProfile</code> reduces interactive state leakage, yet PATH and modules still need inspection per launcher. Never build shared scripts around short aliases across OSes/versions.

## 20. Removed or replaced cmdlets: upgrading to PowerShell 7 doesn't bring every 5.1 module

Certain cmdlets and technologies tightly bound to Windows PowerShell and .NET Framework were **removed from PowerShell 7**, or excluded from the default installation. Notable examples:

| Common in Windows PowerShell 5.1 | When moving to PowerShell 7 | Approach |
| --- | --- | --- |
| <code>Get-WmiObject</code> | WMI v1 cmdlet removed | Use <code>Get-CimInstance</code> where appropriate |
| <code>Invoke-WmiMethod</code> | WMI v1 cmdlet removed | Equivalent CIM/API method, tested |
| <code>Add-PSSnapin</code> | Legacy snap-in mechanism removed | Use PS7-compatible module or keep 5.1 process |
| <code>Get-EventLog</code> | Unavailable as before | <code>Get-WinEvent</code> on Windows per contract |
| <code>New-WebServiceProxy</code> | Unavailable | Suitable HTTP/API client, or keep legacy runtime |
| Certain transaction/system restore cmdlets | Unavailable as before | Redesign using modern admin APIs/services |
| Some legacy DSC cmdlets | Changed/moved packages | Use managed DSC version |
| Certain COM/GUI modules | Windows-only or .NET Framework-only | Test compatibility bridge or 5.1 process |

**Do not treat this table as exhaustive**; module/cmdlet availability depends on installation, OS, module version, compatibility layers, and privileges.

### 20.1. Example migrating `Get-WmiObject` to CIM

Windows PowerShell 5.1:

~~~powershell
# Read-only, works in Windows PowerShell 5.1:
Get-WmiObject -Class Win32_OperatingSystem |
    Select-Object Caption, Version
~~~

Modern PowerShell on Windows:

~~~powershell
# Read-only, requires suitable platform and permissions:
Get-CimInstance -ClassName Win32_OperatingSystem |
    Select-Object Caption, Version
~~~

**Never mechanically rename** <code>Get-WmiObject</code> to <code>Get-CimInstance</code> assuming identical semantics. Object types, methods, remote protocols, authentication, filtering, and performance differ. CIM on Linux/macOS does not automatically provide Windows WMI classes.

### 20.2. `Get-EventLog` vs. `Get-WinEvent`

On Windows, <code>Get-WinEvent</code> offers flexible filtering to read Windows Event Logs per permissions. Scripts relying on <code>Get-EventLog</code>'s output schema must verify property mappings, IDs, and formats.

Never read sensitive production logs for practice without authorization; use test event data or bounded queries.

## 21. Windows PowerShell Compatibility: a bridge, not native PS7 execution

On Windows, PowerShell 7 supports running certain Windows PowerShell modules via **implicit remoting into a Windows PowerShell process**. Usage when appropriate:

~~~powershell
# Illustration only when the module is approved and compatible:
# Import-Module -Name LegacyModule -UseWindowsPowerShell
~~~

Using <code>-UseWindowsPowerShell</code> does not run a .NET Framework DLL natively inside modern .NET. Instead, cmdlets execute through a **proxy** exchanging serialized data across processes.

### 21.1. What the compatibility bridge helps with

- Keeps certain legacy modules working while the main script runs in PS7.
- Isolates .NET Framework dependencies outside the PowerShell 7 process.
- Enables incremental migration instead of rewriting all modules at once.

### 21.2. What the bridge does not guarantee

- That every module is compatible.
- Returning original object types with working methods as in 5.1.
- Matching parameters, performance, streaming, and error behavior of native commands.
- Direct sharing of module session state with PS7.
- Avoiding serialization limits.
- Working on Linux/macOS (this compatibility bridge relies on Windows PowerShell).
- Running non-interactively if a module requires desktop/COM/Windows session state.

### 21.3. Deserialized objects are a major difference

When objects cross a remoting boundary, results are normally **serialized/deserialized representations**. Properties such as Name, Id, and Status remain visible, yet methods attached to the original .NET type may no longer function.

~~~powershell
# Conceptual illustration, requires no real module.
# Objects from a remote compatibility proxy may become
# Deserialized.Some.Namespace.Type rather than live runtime instances.
~~~

Therefore, scripts should rely on **documented data properties**, or perform operations requiring live objects inside the same Windows PowerShell process.

### 21.4. When is keeping 5.1 better?

If a module runs only on 5.1, needs COM/GUI, or depends on stateful .NET objects, it can be cleaner to:

1. Keep that segment in an explicitly invoked **Windows PowerShell 5.1 process**.
2. Define schema-backed JSON/file/argument inputs and outputs.
3. Run portable steps in PowerShell 7.
4. Check exit statuses, logs, security, timeouts, and permissions across both processes.

**Do not turn this into advice to "use 5.1 forever"**; maintain a roadmap to replace legacy modules/APIs within support lifecycles. Incremental migration can simply be safer than forcing unverified compatibility.

## 22. Remoting: WSMan/WinRM and SSH are not the same protocol

Windows PowerShell traditionally uses **WSMan/WinRM** for PowerShell Remoting on Windows. PowerShell 7 adds remoting over SSH on supporting platforms/releases while continuing to support compatible WSMan configurations.

| Model | Transport / endpoint | Things to inspect |
| --- | --- | --- |
| Windows PowerShell remoting | Typically WinRM/WSMan endpoint | OS policy, auth, endpoint version |
| PowerShell 7 remoting | WSMan where supported/configured; SSH transport | Endpoint process/runtime, credentials, serialization |
| SSH running remote commands | SSH exec via configured shell | Does not turn the command into a PS remoting session |
| CI calling `pwsh` on runner | Local process | No remoting session unless explicitly opened |

### 22.1. Remoting endpoints run their own engine

A PowerShell 7 client connecting to a WinRM endpoint configured for Windows PowerShell 5.1 can execute commands inside the **5.1 engine on the server**. Checking the client version does not identify the remote engine.

Inside the remote scriptblock, inspect:

~~~powershell
# Run only inside authorized sessions/remoting endpoints.
$PSVersionTable.PSVersion.ToString()
$PSVersionTable.PSEdition
~~~

### 22.2. SSH remoting is not `ssh host 'pwsh -c ...'`

PowerShell remoting over SSH uses the PowerShell Remoting Protocol (PSRP) over a properly configured SSH subsystem/endpoint, not merely passing a `pwsh -Command` string to SSH exec.

An SSH server may permit shell commands without configuring the PowerShell SSH subsystem, or vice versa per policy. Never alter SSH server configs or open firewall ports just to experiment.

### 22.3. Serialization alters object types

Over remoting, objects are serialized across the wire and deserialized on the client. Type-specific methods, live handles, and open connections do not travel with the object. Scripts needing server-side .NET object methods should execute those operations on the server and return **data results**.

### 22.4. Never use remoting to bypass authorization

PS remoting and SSH remoting do not elevate privileges automatically. Authorization rests on endpoints, user identities, OS policies, and authentication mechanisms. Never enable <code>AllowUnencrypted</code>, skip host-key verification, or widen endpoint permissions when a migration fails.

## 23. Windows-only APIs: registry, COM, service control, and GUI

PowerShell 7 still runs on Windows and can access many Windows-specific APIs, yet **cross-platform PowerShell** does not put a registry, Win32 process APIs, or COM onto Unix.

### 23.1. The Registry provider is a clear example

~~~powershell
if ($PSVersionTable.PSEdition -eq 'Desktop') {
    Write-Output 'Windows PowerShell edition'
}

# Only try reading the registry when running on Windows
# and the account has permission:
# Get-Item -LiteralPath 'HKLM:\SOFTWARE'
~~~

Never infer from `PSEdition=Core` that the registry is absent: PowerShell 7 **on Windows** can still load the Registry provider. Check OS/platform, provider, and permissions.

### 23.2. Detecting OS compatibly

PowerShell 7 provides automatic variables `$IsWindows`, `$IsLinux`, `$IsMacOS`. Windows PowerShell 5.1 **does not** define those variables by default.

If a script must parse and execute on both:

~~~powershell
$isWindowsHost = ($env:OS -eq 'Windows_NT')

# This is an environment heuristic, not
# security proof or absolute OS detection.
~~~

When accurate OS detection is needed, check runtime capabilities/APIs and concrete target conditions. After verifying Desktop edition on 5.1 you know it's Windows, and on PS7 use the automatic platform variables appropriately.

### 23.3. COM and Windows desktop automation

A script like:

~~~powershell
# Windows-specific pattern; do not execute in this lesson:
# $excel = New-Object -ComObject Excel.Application
~~~

depends on COM and the target application being installed and authorized. Even though PowerShell 7 runs on Windows, that does not mean **every COM automation behaves identically** or works in headless/server contexts. Desktop sessions, DCOM permissions, apartment models, and runtime support all matter.

### 23.4. Service management

`Get-Service`, `Stop-Service`, and service APIs are not universal portable abstractions for systemd on Linux or launchd on macOS across PowerShell versions. Use each platform's official service management tooling rather than calling Windows-specific cmdlets on Unix.

## 24. Filesystem and path portability: more than swapping slashes

Legacy Windows scripts often contain:

~~~powershell
$logPath = 'C:\Temp\reports\report.csv'
~~~

This is a Windows-style absolute path. On Linux/macOS, `C:` is not a Unix drive; an equivalent string has no matching meaning.

### 24.1. `Join-Path` instead of hardcoding separators

~~~powershell
$workingDirectory = [IO.Path]::GetTempPath()
$reportPath = Join-Path -Path $workingDirectory -ChildPath 'report.csv'
$reportPath
~~~

`Join-Path` joins provider-managed paths cleanly. It **does not verify** whether the file exists or is authorized; for untrusted inputs, resolve under a controlled root and check permissions/escapes.

### 24.2. Never assign `PWD` as a string to change cwd

~~~powershell
$before = Get-Location
$pushed = $false

try {
    Push-Location -LiteralPath ([IO.Path]::GetTempPath()) -ErrorAction Stop
    $pushed = $true
    Write-Output (Get-Location).Path
}
finally {
    if ($pushed) { Pop-Location }
}
~~~

Call `Pop-Location` only if `Push-Location` succeeded. Tracking `$pushed` keeps the directory stack intact if changing directories fails before pushing.

### 24.3. Drive letters and UNC paths

Windows has drive letters, UNC paths, and possibly mapped network drives in interactive user sessions. A Windows CI service account **may not see a developer's mapped drive**. On Unix, mount points and permissions follow a different model.

Never run scripts assuming drive `Z:` exists in a scheduled task, and never embed share credentials as plain text in scripts. Use runner-policy-compliant identities and paths.

### 24.4. Case sensitivity and permission bits

Linux filesystems normally distinguish `input.JSON` from `input.json`; Windows normally ignores case by default. Unix uses executable permission bits and shebangs; Windows relies on file extensions, execution policies, associations, and PE executables.

Never fix path casing by lowercasing everything when porting scripts. And never assume `chmod +x` makes a PowerShell script directly runnable on Windows.

## 25. Processes, child environments, and PATH

A PowerShell script calling native executables depends on more than PowerShell syntax:

1. Shell resolves the executable via PATH and command precedence.
2. OS spawns the process with platform argv/command line.
3. Child inherits a set of parent environment variables.
4. Program reads stdin, writes stdout/stderr, and returns an exit code.
5. PowerShell feeds status/output into its pipeline/runtime.

### 25.1. Comparing environments across both engines

~~~powershell
[pscustomobject]@{
    Edition     = $PSVersionTable.PSEdition
    Version     = $PSVersionTable.PSVersion.ToString()
    PSHome      = $PSHOME
    CurrentPath = (Get-Location).Path
    ToolFound   = [bool](Get-Command git -ErrorAction SilentlyContinue)
}
~~~

Never dump all of `Env:` into logs: secrets may reside there. PATH itself can expose internal directory layouts; sanitize if included in incident reports.

### 25.2. PATH separators vary by OS

On Windows, `$env:PATH` uses semicolons; on Unix it uses colons. Never hard-code `";"` as a cross-platform default:

~~~powershell
$separator = [IO.Path]::PathSeparator
$separator
~~~

Use the right separator and check for empty entries, duplicates, and writable directories. Never prepend untrusted directories onto PATH in a privileged process.

### 25.3. Process-level environment is shared across runspaces

In PowerShell 7, multiple runspaces/ThreadJobs can run inside one OS process. Modifying `$env:PATH` in one runspace affects commands spawned from sibling runspaces in the same process. `try/finally` does not provide thread isolation.

If workers need distinct native PATHs, prefer **separate processes** or launchers with explicit environment maps instead of mutating a shared process variable across parallel runspaces.

## 26. Security: execution policy, AMSI, signing, and trust are not identical

Windows PowerShell 5.1 and PowerShell 7 on Windows both integrate with security mechanisms: execution policy, code signing, Windows security features, constrained language/app control, and enterprise policies. Exact details vary by OS, engine, policy, and module.

### 26.1. ExecutionPolicy is not an absolute security boundary

`Get-ExecutionPolicy -List` inspects Windows execution policy scopes where applicable. Yet execution policy is primarily a policy control over script invocation, **not an unbreakable sandbox/authorization boundary**.

Never treat `-ExecutionPolicy Bypass` as a default migration step when a script is blocked. Investigate policy origins, file signatures, Zone.Identifier/MOTW, signers, and approved deployment workflows.

### 26.2. On Linux/macOS, execution policy behaves differently

PowerShell on non-Windows does not enforce Windows Group Policy or Windows execution policies the same way. Never claim "PowerShell 7 always ignores execution policy," because on **Windows**, the modern engine still participates in applicable mechanisms and policies.

### 26.3. PowerShell 7 does not create a sandbox

Running modern PowerShell on Linux or in containers does not prevent scripts from reading data, opening network sockets, or deleting files. Security rests on OS users, file permissions, MAC/sandboxing, container isolation, endpoint controls, and process privileges.

### 26.4. Authenticode and profile/module trust

Signed scripts, gallery modules, native executables on PATH, and user profiles are all code sources requiring evaluation. Enforce signature/trust policies, dependency provenance, and version pinning per organizational standards.

Never `Import-Module` from directories writable by untrusted users in privileged jobs, nor run scripts piped from URLs unverified just because they were "written for PowerShell 7."

## 27. A file-reading script compatible with Windows PowerShell 5.1 and PowerShell 7

Set a small, contracted goal: accept a UTF-8 file, verify it is readable, and emit JSON with character count, byte count, and engine name; **no user prompts, no file writes, no admin rights**.

Example intentionally written with syntax compatible with both Windows PowerShell 5.1 and PowerShell 7.x:

~~~powershell
param(
    [string] $InputPath
)

$ErrorActionPreference = 'Stop'

if ([string]::IsNullOrWhiteSpace($InputPath)) {
    [Console]::Error.WriteLine('Usage: script.ps1 -InputPath FILE')
    exit 2
}

try {
    $resolved = Resolve-Path -LiteralPath $InputPath -ErrorAction Stop
    $fullPath = $resolved.ProviderPath

    if (-not [IO.File]::Exists($fullPath)) {
        throw 'Input is not a regular file'
    }

    # Strict UTF-8 decoding; never accept corrupt bytes silently.
    $encoding = New-Object System.Text.UTF8Encoding($false, $true)
    $text = [IO.File]::ReadAllText($fullPath, $encoding)
    $bytes = [IO.File]::ReadAllBytes($fullPath)

    [pscustomobject]@{
        Status     = 'ok'
        Edition    = $PSVersionTable.PSEdition
        Version    = $PSVersionTable.PSVersion.ToString()
        Characters = $text.Length
        Bytes      = $bytes.Length
    } | ConvertTo-Json -Depth 4 -Compress

    exit 0
}
catch {
    [Console]::Error.WriteLine('Failed to inspect UTF-8 input')
    exit 1
}
~~~

### 27.1. Why is this pattern likely portable?

- Avoids `??`, ternary, `&&`, and `ForEach-Object -Parallel`.
- Avoids Windows-specific registry, COM, or service APIs.
- Uses `Resolve-Path -LiteralPath` so path data is not treated as wildcards.
- Uses .NET APIs present across relevant runtimes with explicit encoding.
- Does not rely on PowerShell default text-file encoding.
- Validates parameters early, returning code 2 on missing input instead of prompting.
- Success data goes to stdout as JSON; errors go to stderr.
- Avoids dumping environment or file contents to logs.

### 27.2. Limitations of this example

- `$text.Length` counts **.NET string UTF-16 code units**, not Unicode grapheme clusters or user-perceived characters. A single emoji can take two code units.
- `[IO.File]::ReadAllBytes` and `ReadAllText` load the entire file into memory. For large files, use streaming APIs and size limits.
- Files with a UTF-8 BOM are handled per API rules; if the contract forbids BOMs, check the first three bytes and reject if present.
- `Resolve-Path` does not prevent symlinks/reparse points from pointing outside an allowed root. For untrusted input, enforce filesystem security boundaries.
- `Exit 0` only confirms reading/serialization succeeded, not that all business rules were validated.
- Reading a `.ps1` source containing Vietnamese in comments/literals under 5.1 still depends on **source encoding**. Use an editor writing BOM when Windows PowerShell 5.1 compatibility is required.

### 27.3. Example invoking the same script from two processes

~~~powershell
# On Windows, if both engines are installed and PATH is configured:
# powershell.exe -NoProfile -NonInteractive -File .\inspect.ps1 -InputPath .\sample.txt
# pwsh.exe       -NoProfile -NonInteractive -File .\inspect.ps1 -InputPath .\sample.txt
~~~

In real workflows, capture **each process's** exit code, validate JSON output, and check discrepancies. Never reuse the same output file path so the second run silently overwrites the first result.

## 28. Designing a compatibility layer for existing scripts

A repository may not yet be ready to migrate every script to PowerShell 7. Instead of packing dozens of tangled branches into one script, separate responsibilities:

~~~text
Entrypoint / launcher
  |-- check engine, OS, permissions
  |-- select portable core (data/config)
  |-- invoke Windows PowerShell 5.1 adapter when needed
  |-- invoke PowerShell 7 adapter when needed
  |-- normalize output schema + exit status
  +-- test matrix and logging
~~~

### 28.1. Prefer interfaces at the data layer

For example, a portable core consumes `input.json` and emits `result.json`. A 5.1 adapter handles COM/legacy modules supported only in Windows PowerShell; a 7 adapter handles APIs, CSV/JSON, and modern orchestration.

Keep as much **business logic** as possible inside the portable core; isolate OS/runtime dependencies inside small, testable adapters.

### 28.2. Avoid passing live objects across process boundaries

If a Windows PowerShell 5.1 adapter yields a live COM object, PowerShell 7 cannot consume it directly as a cross-process reference. Return schema-defined data instead: names, IDs, timestamps, statuses, numeric values, and fields sufficient for downstream steps.

### 28.3. Keep exceptions and statuses explicitly mapped

An adapter should distinguish:

- Input/parameter errors: invalid file, missing path.
- Environment errors: missing module or runtime.
- Authorization errors: insufficient permissions.
- Domain errors: invalid business data.
- External tool failures: native exit codes.
- Transport/IPC failures: corrupted JSON or stdout.
- Cleanup failures: leftover resources.

Never collapse every error into `"Script failed"` and exit 0 to the caller. Across separate processes, clearly separate stdout data, stderr diagnostics, and exit statuses.

### 28.4. Never use `Invoke-Expression` to select version-specific code

Building PowerShell source code as strings based on version and calling `Invoke-Expression` is an anti-pattern: it is hard to test, defeats static analysis, and creates injection hazards.

Better: pick a reviewed script file, invoke it via the exact executable/runtime, and pass validated data via arguments, files, or streams.

## 29. Migration workflow from Windows PowerShell 5.1 to PowerShell 7

Installing PowerShell 7 does not obligate migrating everything overnight. A risk-reducing workflow can proceed in 8 phases.

### 29.1. Phase 1 — Inventory the real runtime

Record **non-sensitive** details:

- Which services, Task Scheduler tasks, or scripts invoke Windows PowerShell 5.1.
- Which PowerShell 7 versions and install locations exist.
- Which modules, DLLs, COM components, and native executables are actually used.
- Cwd, PATH, PSModulePath, and profiles needed by the application.
- For remoting calls, which engine runs on the remote endpoint.

Never rely on shortcut icons or "the tool is PowerShell" to guess the engine.

### 29.2. Phase 2 — Classify portability

| Category | Characteristics | Action |
| --- | --- | --- |
| Portable core | Data transforms, JSON, CSV, APIs using supported libraries | Test on both 5.1 and 7 |
| Windows-only yet PS7-compatible | Windows APIs/modules supported on PS7 | Run 7 on Windows, test permissions |
| .NET Framework/legacy modules | Binary assemblies or legacy cmdlets | Test compatibility bridge/dedicated adapter |
| Host/UI dependent | `Read-Host`, GUI, COM apps, transcripts | Redesign with a non-interactive contract |
| Native tool-dependent | Differing argv/encoding/versions | Pin executables, test special arguments |
| Security-policy dependent | Signing, Group Policy, service accounts | Review with system administrators |

### 29.3. Phase 3 — Pick minimum versions and platforms

Example organizational tiers:

~~~text
Script group A:
  Windows PowerShell 5.1 on Windows Server, no PS7 syntax

Script group B:
  PowerShell 7.4+ on Windows and Linux
  UTF-8 no BOM data, JSON schema v1

Script group C:
  Windows-only, PowerShell 7.6
  Requires approved module XYZ v3
~~~

This is an example **version contract**, not an instruction to install or use a real module XYZ. When picking LTS branches, verify current Microsoft support lifecycles and organizational OS policies.

### 29.4. Phase 4 — Audit parser/syntax

Separate new constructs: `??`, ternary, `&&`, parallel scriptblocks. If code must run on 5.1, stick to shared syntax or split engine-specific scripts.

A 5.1 file cannot "skip a parser error" with a false `if` branch. Static analysis and PSScriptAnalyzer with targeted rules help, yet do not replace executing tests on the real runtime.

### 29.5. Phase 5 — Audit I/O and encoding

Run identical fixtures (including Vietnamese text, emoji, CSV with commas, files lacking trailing newlines, and nested JSON):

- Compare raw bytes, BOM, and EOL.
- Compare parsed schemas and number/date formatting.
- Compare stdout/stderr and native exit codes.
- Compare command lookup, quoting, and whitespace handling.
- Test file access errors, missing configs, and non-interactive launches.

### 29.6. Phase 6 — Audit modules/runtimes

For each module:

- `Get-Module -ListAvailable` is discovery only.
- Test `Import-Module` on the real target engine.
- Exercise cmdlets/methods with realistic fixtures and permissions.
- When using `-UseWindowsPowerShell`, test serialization and type constraints.
- If a module is strictly 5.1-only, consider an explicit adapter process.

### 29.7. Phase 7 — Cut over launchers safely

Only after tests pass, update authorized tasks from `powershell.exe` to `pwsh.exe` or the managed versioned path. Verify:

- Program path and arguments.
- Service account, execution policy, and certificates.
- Working directory and environment.
- Remoting endpoints and scheduler retry/overlap settings.
- Output file paths and logging permissions.
- Backward compatibility with consumers.

### 29.8. Phase 8 — Canary, rollback, and release

Run canary tests on low-risk jobs, comparing outputs and SLOs. Keep a tested rollback path to the 5.1 launcher while legacy dependencies remain, and track security support lifecycles for every engine. Never keep an end-of-life runtime indefinitely just because migration tests were deferred.

## 30. Minimum portability test matrix

Do not cram everything into one smoke test. Build a **matrix covering the runtimes and scenarios actually supported**:

| Test dimension | Windows PowerShell 5.1 | PowerShell 7 on Windows | PowerShell 7 on Linux/macOS |
| --- | --- | --- | --- |
| Script parse | Legacy-compatible syntax | 7.x parser | 7.x parser |
| Required modules | Desktop/.NET Framework | Core + compat where suitable | Cross-platform modules |
| PATH/native tools | Windows resolution | Windows resolution + modern argv | POSIX filenames/argv |
| UTF-8/BOM | Verify BOM behavior | Default UTF-8 no BOM | Default UTF-8 no BOM |
| File permissions | ACL/Windows tokens | ACL/Windows tokens | POSIX modes/ACLs |
| Paths | Drive/UNC | Drive/UNC | Root paths/mounts |
| Registry/COM | Where module/OS supports | Conditionally on Windows | No |
| Dates/culture | Windows/.NET Framework | Windows/modern .NET | Unix/modern .NET |
| Web/TLS | .NET Framework stack | Modern .NET HTTP stack | Modern .NET + OS trust |
| JSON/CSV | 5.1 params/defaults | 7 params/defaults | Same engine family, different OS |
| Native exit status | Legacy behavior | Configured native behavior per version | Native POSIX process behavior |
| Background jobs | Process jobs | Process/thread jobs | Process/thread jobs |
| Remoting | Traditional WinRM/WSMan | Endpoints per deployment | SSH remoting/other supported modes |
| Scheduled automation | Task Scheduler | Task Scheduler/CI | cron/systemd/CI |
| Security policy | Windows-specific controls | Windows-specific + PS7 | Unix/OS-specific controls |

### 30.1. Skip inapplicable OS cells explicitly

If a module deploys only on Windows, **never run a registry test on Linux and treat its failure as a regression**. Instead, document in the compatibility contract that Linux is unsupported, and test that the launcher fails clearly when invoked on the wrong platform.

### 30.2. Test outputs, not just script exit codes

Every test should specify:

- Input fixture and expected result.
- Recorded engine/version/platform.
- Exit code/exception category.
- stdout/stderr schema.
- File bytes/encoding/EOL.
- Permissions and side effects if applicable.
- Timeout/deadline and cleanup.
- Policy checks if elevated privileges are involved.

For tasks touching external resources, tests must never mutate/delete production data. Use sandboxes or authorized read-only inputs.

## 31. Diagnostic table: common failures when migrating 5.1 to PowerShell 7

| Symptom | Likely cause | Diagnostic step |
| --- | --- | --- |
| Still running 5.1 after installing PS7 | Task invokes `powershell.exe` | Inspect launcher/executable path |
| `pwsh` not found | Not installed or missing from PATH | `Get-Command pwsh -All` |
| Vietnamese text mangled in script | Source BOM/encoding mismatch | Inspect script bytes/encoding |
| Output file size changed | UTF-16LE switched to UTF-8 | Inspect BOM/bytes rather than just size |
| CSV has `#TYPE` header in 5.1 | Legacy `Export-Csv` default | Add `-NoTypeInformation` |
| CSV delimiter differs | Culture/`UseCulture` | Pin delimiter/schema |
| Nested JSON drops object fields | Default Depth or serializer | Specify `-Depth`, validate JSON schema |
| Parser reports unexpected `??`/`&&` | PS7 script executed on 5.1 | Select right engine or shared syntax |
| `-Parallel` rejected | Cmdlet/engine lacks parameter | Check version/capability |
| `Import-Module` DLL error | .NET Framework vs. .NET runtime | Check module/assembly support |
| Legacy module objects lost methods | Implicit remoting/deserialization | Return data properties, not live objects |
| `Get-WmiObject` missing | WMI v1 cmdlet removed | Evaluate `Get-CimInstance` |
| `Get-EventLog` missing | Legacy cmdlet removed | Use `Get-WinEvent` on Windows |
| Registry provider missing | Unix/restricted endpoint | Check OS/provider/policy |
| Native tool gets wrong quotes | Argument passing changed | Check version and native preference |
| Native tool nonzero yet CI passes | `$LASTEXITCODE` unchecked | Capture code and exit per contract |
| Native tool emits new ErrorRecord | Native error preference changed | Check native error setting |
| `curl` behaves differently | Alias vs. executable | `Get-Command curl -All` |
| `where` filters objects instead of finding files | `Where-Object` alias | Use `where.exe` or proper cmdlet |
| Binary stdout bytes altered | Text encoding on redirect | Use byte-safe streams, verify checksums |
| File missing in CI | Different cwd/`PSScriptRoot` | Use explicit paths, inspect launcher |
| Module loads in terminal but not CI | Different profile/`PSModulePath` | Test process with `-NoProfile` |
| Mapped drive disappears | Drive mapping is user-session-scoped | Use proper network path/identity |
| HTTP request behaves differently | Different HTTP/TLS/cert stack | Check endpoint and trust store |
| Remote command runs wrong engine | Endpoint hosts another version | Inspect `PSVersionTable` remotely |
| JSON stdout contains debug lines | Logging mixed into data | Separate stdout data from diagnostics |
| Filename casing mismatch | Case-sensitive filesystem | Match exact casing on path |
| Culture shifts date/number formats | Differing OS/runtime/culture | Pin invariant format/schema |
| Concurrent tasks overwrite each other's PATH | Shared process env across runspaces | Process isolation or immutable configs |
| Execution policy reacts differently | Differing scope/OS/policy | Inspect policy from admin source |
| Signed file fails to run | Signing/zone/policy | Verify source and valid permissions |

### 31.1. Layered diagnostic order

1. **Process:** actual engine/version/edition, `PSHOME`, and executable path?
2. **Platform:** Windows/Linux/macOS, architecture, filesystem/permissions?
3. **Parser:** does the engine parse the newer syntax?
4. **Modules:** module paths, versions, DLL dependencies, and binary compatibility?
5. **Native:** executable, argv quoting, and exit codes?
6. **Streams:** stdout/stderr, object pipeline, and binary/text transforms?
7. **Files:** encoding/BOM/EOL, path casing, cwd?
8. **Schema:** CSV delimiter/`#TYPE`, JSON depth/dates/array shapes?
9. **Locale:** culture, timezone, and .NET globalization?
10. **Launcher:** profile, service identity, CI runner/Task Scheduler?
11. **Security:** policies, signatures, scopes, endpoint privileges?
12. **Regression:** identical fixtures across every supported engine?

Never run elevated commands or edit registries/profiles "for luck." Good diagnostics isolate **runtime, OS, parser, native tools, data, and launcher**.

## 32. End-to-end scenario: migrating a reporting job from 5.1 to PowerShell 7

A Windows Task Scheduler job uses Windows PowerShell 5.1 to read CSVs, gather inventory via a legacy module, and send a report to a Linux consumer. After changing Program from `powershell.exe` to `pwsh.exe`:

- The CSV loses its `#TYPE` header.
- Output encoding switches to UTF-8 without BOM, altering how the consumer reads it.
- A native signer receives a quoted argument differently than before.
- The inventory module targets .NET Framework and fails to load directly.
- The task occasionally reports success even when the native signer exits nonzero.

### 32.1. Diagram of layers to address

~~~mermaid
flowchart TD
    A["Task Scheduler / runner"] --> B{"powershell.exe 5.1 or pwsh.exe 7?"}
    B --> C["Startup: profile, cwd, PATH, module path"]
    C --> D["CSV reader + PowerShell transforms"]
    D --> E["Legacy inventory module"]
    E --> F["Native signer/compressor"]
    F --> G["Output writer: CSV/JSON"]
    G --> H["Linux consumer: bytes/schema/status"]
    E -.->|"Binary incompatible"| I["WinPS adapter/replacement module"]
    F -.->|"Native argv/exit"| J["Versioned tool interface"]
    G -.->|"BOM/culture"| K["Explicit writer/schema"]
~~~

Successful migration isn't merely clearing parser errors. It is **migrating a contract across runtimes, modules, OSes, native tools, and data**.

### 32.2. Seven controlled migration steps

1. **Verify the launcher.** Which tasks call `powershell.exe` vs. `pwsh.exe`? Record engine/version, service identity, cwd, `PSModulePath`, and profile mode.
2. **Define output schemas.** CSV header/delimiter/encoding/BOM/EOL, JSON shape, and expected file paths. If the Linux consumer expects UTF-8 without BOM, enforce the right writer and byte-level check.
3. **Evaluate modules.** Is there a native PS7 module? If not, consider WinPS Compatibility or a 5.1 adapter process emitting schema-validated JSON.
4. **Test native tools.** Use the pinned executable, testing args with whitespace, empty strings, and embedded quotes. Inspect `$PSNativeCommandArgumentPassing` on PowerShell 7.3+; avoid changing global mode when only one tool misbehaves.
5. **Preserve failures.** Capture `$LASTEXITCODE` immediately after the signer; fail whenever the native tool contract is violated.
6. **Compare actual outputs.** Run identical fixtures on both runtimes, comparing parsed values and file bytes (plus checksums if needed). Looking alike in an editor does not prove identical data.
7. **Canary and rollback.** Roll out to low-risk scope, monitor job statuses, module errors, permissions, and artifacts; keep a verified rollback path to the prior launcher if migration falls short.

### 32.3. Return data instead of live COM/.NET objects

~~~powershell
# Illustration inside an adapter with an authorized module:
# $raw = Get-LegacyInventory
# [pscustomobject]@{
#     DeviceId = [string]$raw.Id
#     State    = [string]$raw.State
# } | ConvertTo-Json -Depth 4 -Compress
~~~

PowerShell 7 parses the JSON schema without needing the original .NET Framework object type. Still verify encoding, schema version, status, and keep debug logs out of stdout.

### 32.4. When should migration not be forced immediately?

If a critical module lacks a PS7 release or safe adapter, desktop-bound COM/GUI dependencies exist, or native utility behavior remains untested, keeping that isolated job on Windows PowerShell 5.1 with a dependency replacement plan reduces risk compared to rushing an engine swap. Balance security support lifecycles against operational risk; never leave an unsupported legacy runtime unmaintained indefinitely.

### 32.5. Acceptance criteria

- Exact supported engine/version selected.
- Modules/assemblies compatible, with no over-privileged permissions.
- Native tools receive exact arguments and propagate nonzero statuses to the scheduler.
- CSV/JSON preserve schema/encoding/BOM/EOL expected by consumers.
- Job has zero dependence on interactive profiles, GUIs, or personal mapped drives.
- Deadlines, canary tests, safe logs, and clear rollback exist.
- Automated tests run across all still-supported runtimes.

**Scenario takeaway:** script migration is not just renaming the executable. It is testing a **contract spanning runtimes, modules, OSes, native tools, and data**.

## 33. Safe hands-on labs requiring no admin privileges

These labs use **read-only** commands or temporary files/directories owned by the learner. Run them in a test shell without modifying system PATH, registry, Task Scheduler, remoting endpoints, or production modules. If one engine isn't installed on your machine, complete only the applicable parts and note "runtime absent" rather than installing software with admin rights just for the exercise.

### 33.1. Lab A — Identify version and edition

~~~powershell
[pscustomobject]@{
    Version = $PSVersionTable.PSVersion.ToString()
    Edition = $PSVersionTable.PSEdition
    PSHome  = $PSHOME
    PID     = $PID
}
~~~

**Question:** if you open PowerShell 7 inside Windows Terminal, does `PSEdition` become `Desktop`?

**Answer:** no. The terminal host does not dictate engine edition; PowerShell 7 is normally `Core`, while Windows PowerShell 5.1 is `Desktop`.

### 33.2. Lab B — Command resolution

~~~powershell
Get-Command powershell.exe -All -ErrorAction SilentlyContinue
Get-Command pwsh.exe -All -ErrorAction SilentlyContinue
Get-Command curl -All -ErrorAction SilentlyContinue
~~~

**Expected:** lists actual executables/aliases present on the host. Absence of `pwsh.exe` on PATH does not mean the newer release isn't installed elsewhere. An alias like `curl` is not native curl in every edition.

### 33.3. Lab C — Profile paths

~~~powershell
[pscustomobject]@{
    CurrentUserCurrentHost = $PROFILE.CurrentUserCurrentHost
    CurrentUserAllHosts    = $PROFILE.CurrentUserAllHosts
    PSHome                 = $PSHOME
}
~~~

**Expected:** profile paths differ between Windows PowerShell 5.1 and PowerShell 7. Do not create files or dot-source profiles; observe only.

### 33.4. Lab D — Module discovery

~~~powershell
Get-Module -ListAvailable |
    Sort-Object Name, Version |
    Select-Object -First 12 Name, Version, Path
~~~

**Question:** does seeing a module in this list prove it imports and runs cleanly?

**Answer:** no. That is discovery only; binary dependencies, edition, OS, permissions, and runtime must still be tested.

### 33.5. Lab E — Detect the PS7-only parallel parameter

~~~powershell
$cmd = Get-Command ForEach-Object -ErrorAction Stop
[pscustomobject]@{
    Version     = $PSVersionTable.PSVersion.ToString()
    HasParallel = $cmd.Parameters.ContainsKey('Parallel')
}
~~~

**Expected:** Windows PowerShell 5.1 normally lacks the newer parameter, while supporting PS7 has it. Never judge purely by version numbers; this verifies the observed capability directly.

### 33.6. Lab F — Comparing null vs. empty (shared syntax)

~~~powershell
$value = ''
if ($null -eq $value) {
    Write-Output 'null'
}
else {
    Write-Output 'not null'
}
~~~

**Expected:** an empty string is not null. In PS7, `??` triggers fallback only on null; 5.1 scripts need shared syntax like this example.

### 33.7. Lab G — Pipeline objects vs. text tables

~~~powershell
$result = 1..3 | ForEach-Object {
    [pscustomobject]@{ Index = $_; Square = $_ * $_ }
}

$result | ConvertTo-Json -Depth 4 -Compress
~~~

**Expected:** JSON represents structured objects rather than `Format-Table` spacing. Always verify shapes (array/object) against real JSON consumers.

### 33.8. Lab H — Print native argument preference if available

~~~powershell
if ($PSVersionTable.PSVersion -ge [version]'7.3') {
    Write-Output $PSNativeCommandArgumentPassing
}
else {
    Write-Output 'Legacy native argument behavior'
}
~~~

**Expected:** PS7.3+ displays `Windows`/`Standard`/`Legacy` depending on OS and config; 5.1 does not depend on the new setting. Do not alter the global preference.

### 33.9. Lab I — Native exit code on Windows

~~~powershell
# Windows only (has cmd.exe):
cmd.exe /d /c exit /b 7
$code = $LASTEXITCODE

Write-Output "Exit code: $code"
~~~

**Expected:** numeric code 7. On PowerShell 7 under Linux/macOS, substitute a platform-appropriate executable/process while keeping the immediate capture principle.

### 33.10. Lab J — UTF-8 without BOM via .NET

~~~powershell
# Write only to a dedicated test file inside the user's temp dir.
$path = Join-Path ([IO.Path]::GetTempPath()) 'pwsh-encoding-lab.txt'
$encoding = New-Object System.Text.UTF8Encoding($false)
[IO.File]::WriteAllText($path, 'Unicode sample', $encoding)

[byte[]]$bytes = [IO.File]::ReadAllBytes($path)

$hasBom = ($bytes.Length -ge 3 -and
    $bytes[0] -eq 239 -and
    $bytes[1] -eq 187 -and
    $bytes[2] -eq 191)

Write-Output "UTF-8 BOM: $hasBom"

# Only delete the lab file after confirming you just created it.
~~~

**Expected:** `False`, because `UTF8Encoding($false)` omits the BOM. If this filename already existed before the lab, do not overwrite it; pick a fresh name inside your temp directory.

### 33.11. Lab K — Inspecting bytes instead of text previews

~~~powershell
# Only for the lab file from Lab J if present:
# $bytes = [IO.File]::ReadAllBytes($path)
# [BitConverter]::ToString($bytes)
~~~

**Answer:** raw bytes reveal BOMs, NULs, or differing encodings that text previews hide. Never dump files containing secrets to console/logs.

### 33.12. Lab L — CSV metadata

~~~powershell
$record = [pscustomobject]@{ Name = 'alpha'; Value = 42 }
$record | ConvertTo-Csv -NoTypeInformation
~~~

**Expected:** header plus one data line, with no `#TYPE`. Passing the explicit flag clarifies the contract across both 5.1 and 7.x. When writing files, explicitly select encoding and delimiter rather than relying on defaults.

### 33.13. Lab M — JSON nesting and depth

~~~powershell
$inputData = [pscustomobject]@{
    Settings = [pscustomobject]@{
        Connection = [pscustomobject]@{ TimeoutSeconds = 5 }
    }
}

$inputData | ConvertTo-Json -Depth 8 -Compress
~~~

**Expected:** JSON preserves `TimeoutSeconds` inside the nested structure. To verify portability, parse output back and compare schemas on the real runtime.

### 33.14. Lab N — Culture and timezone

~~~powershell
[pscustomobject]@{
    Culture     = (Get-Culture).Name
    Zone        = [TimeZoneInfo]::Local.Id
    UtcNow      = [DateTimeOffset]::UtcNow.ToString('o')
    PathSep     = [string][IO.Path]::PathSeparator
}
~~~

**Expected:** culture, timezone, and path separator can vary across OSes, accounts, or jobs even at the same engine version. Machine-readable jobs need explicit formats rather than display defaults.

### 33.15. Lab O — `Get-WmiObject` and `Get-CimInstance`

~~~powershell
Get-Command Get-WmiObject -ErrorAction SilentlyContinue
Get-Command Get-CimInstance -ErrorAction SilentlyContinue
~~~

**Question:** why isn't command availability proof that you can query `Win32_OperatingSystem` on Linux?

**Answer:** command presence does not prove Windows WMI classes, providers, or backing services exist on the OS. Where authorized, test classes only on Windows hosts supporting CIM.

### 33.16. Lab P — Keep stdout separate from debug output

~~~powershell
[pscustomobject]@{ Status = 'ok' } | ConvertTo-Json -Compress
[Console]::Error.WriteLine('Diagnostic example')
~~~

**Expected:** one JSON document on stdout and one diagnostic line on stderr. In an interactive terminal both may appear side-by-side; when redirected by a caller, verify each stream against the script interface.

### 33.17. Lab Q — Input path with spaces

~~~powershell
$path = Join-Path ([IO.Path]::GetTempPath()) 'example file name.txt'
Write-Output $path
~~~

**Expected:** `Join-Path` formats a path string matching the platform. When passing to cmdlets, use `-LiteralPath` or quoted arguments; never interpolate native commands into strings and pass to `Invoke-Expression`.

### 33.18. Lab R — Inspect module compatibility read-only

~~~powershell
$module = Get-Module -ListAvailable |
    Select-Object -First 1 Name, Version, Path

$module
~~~

**Question:** should you run `Import-Module -UseWindowsPowerShell` on an arbitrary module in production just to "test"?

**Answer:** no. Importing can run initialization code or create sessions and side effects. During migration, test approved modules in a staging/test environment with safe data.

### 33.19. Lab S — Non-interactive CLI and error paths

~~~powershell
# Only when pwsh is installed and CLI execution is permitted:
# pwsh -NoProfile -NonInteractive -Command 'exit 9'
# $rc = $LASTEXITCODE
# Write-Output "Child exit: $rc"
~~~

**Expected:** the launcher captures child exit code 9. This lab checks the engine/launcher rather than treating console `"Error"` text as a substitute for exit status.

### 33.20. Lab T — Inspect OS path differences

~~~powershell
[pscustomobject]@{
    DirectorySeparator = [string][IO.Path]::DirectorySeparatorChar
    PathSeparator      = [string][IO.Path]::PathSeparator
    TempDirectory      = [IO.Path]::GetTempPath()
}
~~~

**Expected:** Windows and Unix-like platforms differ in separators, root layout, and temp paths. Portable scripts must use platform-aware APIs and avoid hard-coding `C:\Temp` for Linux environments.

### 33.21. Lab U — Identifying script root in `.ps1` files

~~~powershell
# When placed inside a .ps1 file:
# Write-Output "Script root: $PSScriptRoot"
# Write-Output "Working dir: $(Get-Location)"
~~~

**Answer:** script root is the file's containing directory, whereas working directory is where the process is currently operating. In an interactive console, `$PSScriptRoot` won't hold the same value as when executing a file; never equate the two.

### 33.22. Lab V — Version comparison without lexicographic strings

~~~powershell
$current = $PSVersionTable.PSVersion
$minimum = [version]'7.3'

[pscustomobject]@{
    CurrentVersion = $current.ToString()
    MeetsMinimum   = ($current -ge $minimum)
}
~~~

**Expected:** version objects compare numeric components rather than lexicographically where `'7.10' < '7.9'`. Still, minimum version checks do not replace capability, module, and OS checks.

## 34. Twenty self-check questions with answers

### Question 1. Are Windows PowerShell 5.1 and PowerShell 7 two names for the same binary?

**Answer:** no. Windows PowerShell 5.1 normally uses `powershell.exe` and .NET Framework; PowerShell 7 uses `pwsh.exe` on Windows and modern .NET. Both can install and run side-by-side.

### Question 2. Does opening PowerShell 7 in Windows Terminal change `PSEdition` to Desktop?

**Answer:** no. Windows Terminal is a terminal host application; the PowerShell 7 engine keeps `Core` edition per its classification. Inspect `$PSVersionTable` inside the process.

### Question 3. Does installing PowerShell 7 automatically switch Task Scheduler from `powershell.exe` to `pwsh.exe`?

**Answer:** no. Task Scheduler runs whatever executable is configured. Update launchers deliberately and only after testing modules, encoding, native args, and exit statuses.

### Question 4. Can you put `??` inside a false `if` branch of a 5.1 script?

**Answer:** no. Windows PowerShell 5.1 parses the whole file before execution; unparsed syntax still fails even if the branch never executes. Use shared syntax or split out a `pwsh`-invoked file.

### Question 5. Why can a module appear in `Get-Module -ListAvailable` yet fail on `Import-Module`?

**Answer:** module discovery only confirms module files/metadata exist on search paths. DLLs may depend on .NET Framework, Windows-only APIs, specific OS/architecture, or versions; test actual imports and commands.

### Question 6. Does `-UseWindowsPowerShell` turn a .NET Framework DLL into a .NET 10 DLL?

**Answer:** no. On Windows, the compatibility layer normally spawns a Windows PowerShell process with proxy/implicit remoting, deserializing returned objects. The DLL does not execute directly inside PS7's runtime.

### Question 7. Can `Get-WmiObject` be called in PowerShell 7 the same way as in 5.1?

**Answer:** not by default. WMI v1 cmdlets like `Get-WmiObject` were removed from PS7. Evaluate `Get-CimInstance` while accounting for types, methods, OS/providers, and permissions.

### Question 8. Does `-Encoding UTF8` always produce identical bytes in 5.1 and 7?

**Answer:** no. In Windows PowerShell 5.1, `-Encoding UTF8` normally emits a BOM; modern PS7 treats `UTF8` as UTF-8 without BOM. For byte-level contracts, use explicit encoding APIs and verify bytes.

### Question 9. Why can a PS5.1 script containing Vietnamese text fail even when saved as UTF-8?

**Answer:** UTF-8 without BOM may be decoded by Windows PowerShell 5.1 using a legacy code page when non-ASCII characters appear. Certain 5.1 source workflows require UTF-8 with BOM; data files follow their own contracts.

### Question 10. Why can `Export-Csv` output differ between 5.1 and 7 for identical objects?

**Answer:** the default `#TYPE` header changed in PowerShell 6; encoding/culture/quoting defaults can also differ. Specify `-NoTypeInformation`, delimiter, encoding, and schema explicitly.

### Question 11. Is `ConvertFrom-Json -AsHashtable` available in 5.1?

**Answer:** no. This parameter arrived in PowerShell 6. Modern 7.x further improved key casing/order preservation. Choose a version-matched parser and test JSON keys/schemas.

### Question 12. Does setting `$ErrorActionPreference = 'Stop'` guarantee native tool exit 7 gets caught?

**Answer:** never assume so. Native exit codes and PowerShell error handling differ across engines/settings. Capture `$LASTEXITCODE` immediately after native tools and map per contract.

### Question 13. Do `$LASTEXITCODE` and `$?` hold the same value type?

**Answer:** no. `$LASTEXITCODE` normally holds the numeric exit code of the last relevant native call; `$?` holds a Boolean indicating success of the last PowerShell statement/pipeline. Never interchange them.

### Question 14. Why can native `.exe` calls receive empty strings/quotes differently after upgrading to PS7?

**Answer:** PowerShell 7.3 changed native argument passing, controlled via `$PSNativeCommandArgumentPassing` modes. Test real executables and argv; arrays alone do not fix CMD reparsing cases.

### Question 15. Does PowerShell 7 on Linux have the `HKLM:` Registry provider like Windows?

**Answer:** never assume so. PowerShell 7 is cross-platform, yet the Windows registry is OS-specific. Check platform/capabilities and permissions.

### Question 16. Does an object from Windows PowerShell Compatibility retain its original type methods?

**Answer:** never assume so. Across remoting/serialization, objects become deserialized representations retaining data properties without live methods. Run object-method operations inside the owning process and return schema data.

### Question 17. Does `ForEach-Object -Parallel` guarantee output order matches input order?

**Answer:** no. Parallel jobs do not necessarily finish in input order; attach sequence numbers and sort if order matters. Shared process environment can also race if workers mutate `$env:`.

### Question 18. Does `-NoProfile` spawn a process with a completely blank environment?

**Answer:** no. It only skips PowerShell startup profiles per rules. The process still inherits launcher environment variables and module/OS policies.

### Question 19. Will a script passing on Windows PowerShell 5.1 automatically run on PowerShell 7 Linux?

**Answer:** no. It may depend on Windows APIs, COM, registry, drive letters, executable names, case-insensitive filesystems, or .NET Framework assemblies. Define an OS/platform contract and test on a real Linux runner.

### Question 20. Is migration complete simply when there are no red errors in the console?

**Answer:** no. Verify engine/permissions, output/data schemas, encoding bytes, native exit statuses, modules, performance, security, CI schedulers, and rollback. A job exiting 0 while writing corrupted artifacts has not passed.

## 35. Checklist before deploying scripts to PowerShell 7

### 35.1. Runtime and installer

- **Identify whether the process is Windows PowerShell or PowerShell 7** via `$PSVersionTable`, `$PSHOME`, and executable path.
- **Never confuse Windows Terminal with the engine**; terminals do not dictate PowerShell versions.
- **Never assume installing PS7 replaces `powershell.exe`**; both normally run side-by-side.
- **Pin the exact executable in Task Scheduler/CI**, not an unqualified name that may resolve differently.
- **Select minimum version/LTS policies** and track active support lifecycles.
- **Never assume all PowerShell 7 releases share identical features**; distinguish 7.0, 7.3, 7.4, 7.5, and 7.6.

### 35.2. Syntax and modules

- **Avoid `??`, ternary, `&&`, `||`** inside files that Windows PowerShell 5.1 must parse.
- **Never hide newer syntax inside a false `if`**; the 5.1 parser still rejects it.
- **Check `Get-Command` and parameter availability**, not just major version numbers.
- **Audit `PSModulePath`** and module versions inside the exact target engine.
- **Never treat `Get-Module -ListAvailable` as a successful import test.**
- **Test DLL/.NET dependencies**, especially binary Framework modules.
- **When using `-UseWindowsPowerShell`, account for implicit remoting and object deserialization.**
- **Never assume `Get-WmiObject`/`Add-PSSnapin`/`Get-EventLog` exist in PS7.**
- **Use platform-specific adapters for Windows-only code** when needed.
- **Never import modules from untrusted sources** in privileged jobs.

### 35.3. Native commands and pipelines

- **Test native argv with whitespace, quotes, and empty strings** on the real engine.
- **Know `$PSNativeCommandArgumentPassing` modes on 7.3+** and Windows/Legacy fallbacks.
- **Never treat `--%` as general command-injection protection.**
- **Capture `$LASTEXITCODE` right after native executables** and propagate statuses per contract.
- **Distinguish `$?` (Boolean), `$LASTEXITCODE` (numeric), and `ErrorRecord`/exceptions.**
- **Never merge stderr into JSON stdout** unless permitted by the protocol.
- **Avoid routing binary streams through unverified text pipelines/redirections.**
- **Validate output schemas beyond exit codes**, not just console text.
- **Never assume aliases like `curl`, `wget`, `where` mean the same thing everywhere.**
- **Pin managed executable paths/versions** to prevent PATH hijacking.

### 35.4. Encoding, data, and operating systems

- **Specify UTF-8 BOM/no-BOM per file role and consumer.**
- **Remember Unicode `.ps1` source files on PS5.1 may need a BOM.**
- **Never rely on default `Out-File`/`Set-Content`/`Export-Csv` encodings across editions.**
- **Use `-NoTypeInformation`** if CSV consumers forbid `#TYPE` metadata.
- **Pin delimiters, newlines, culture, and date/number serialization.**
- **With `ConvertTo-Json`, pass adequate `-Depth` and verify schemas.**
- **With `ConvertFrom-Json`, check `-AsHashtable` support and array shapes.**
- **Never equate UTF-16 string character count with Unicode graphemes or bytes.**
- **Test paths with whitespace, symlinks, drive letters, UNC, and file casing.**
- **Use `Join-Path`/`-LiteralPath`**, not raw backslash concatenation.
- **Never expect Windows registry/COM/service APIs on Unix.**
- **Define timezone/UTC contracts**, especially when schedulers run on different hosts.

### 35.5. Automation, permissions, and migration

- **Never rely on interactive profiles** for PATH, functions, or secrets.
- **Know cwd, service account, permissions, and launcher context** on the target runtime.
- **Never bypass execution policy/signatures automatically** when scripts are blocked.
- **Never treat execution policy as a sandbox replacing OS credentials.**
- **When remoting, verify the remote endpoint's version**, not only the client's.
- **Protect host keys and credentials when using SSH remoting.**
- **Separate data from code at boundaries**, avoiding `Invoke-Expression` on inputs.
- **Never mutate system-wide `PSModulePath`/`PATH` to patch one command temporarily.**
- **Test on every supported runtime/platform** with bounded fixtures.
- **Test failure paths, encoding, secrets, and cleanup** in CI.
- **Maintain canary and rollback plans for Task Scheduler and services** before mass launcher swaps.
- **Monitor tool/module security support** so legacy runtimes aren't kept forever.
- **Never declare migration done just because the parser stops failing**; require output verification.

### 35.6. Seven review questions

1. **Right engine?** Windows PowerShell 5.1 or PowerShell 7.x, in the exact process/endpoint?
2. **Parses cleanly?** Any PS7-only syntax inside a file 5.1 must parse?
3. **Which modules actually run?** Are DLLs, providers, and permissions compatible?
4. **What does the native process receive?** Do arguments/streams/exit codes honor the contract?
5. **Are data bytes right?** BOM, EOL, JSON/CSV schemas, locale, and file paths?
6. **Which OS?** Are Windows-specific APIs or paths used out of scope?
7. **What happens on failure, concurrency, or redeployment?** Are logs, tests, rollback, and least privilege in place?

**A script meets the portability standard when it runs accurately across all environments declared as supported**, not when it tries to run on every PowerShell/OS with undefined boundaries.

## 36. Official documentation and keeping knowledge current

PowerShell is actively released and patched. For questions like "what is the latest PowerShell version?", "is this 7.x branch LTS?", or "is a parameter supported in a new patch?", consult **versioned documentation** and inspect the installed engine.

Microsoft Learn references:

1. [Differences between Windows PowerShell 5.1 and PowerShell 7.x](https://learn.microsoft.com/en-us/powershell/scripting/whats-new/differences-from-windows-powershell?view=powershell-7.6) — .NET scope, removed cmdlets, native behavior, and compatibility.
2. [Migrating from Windows PowerShell 5.1 to PowerShell 7](https://learn.microsoft.com/en-us/powershell/scripting/whats-new/migrating-from-windows-powershell-51-to-powershell-7?view=powershell-7.5) — side-by-side operation, module paths, and migration.
3. [PowerShell Support Lifecycle](https://learn.microsoft.com/en-us/powershell/scripting/install/powershell-support-lifecycle?view=powershell-7.6) — support windows for Stable and LTS branches.
4. [What's New in PowerShell 7.6](https://learn.microsoft.com/en-us/powershell/scripting/whats-new/what-s-new-in-powershell-76) — changes, .NET version, and breaking changes in 7.6.
5. [about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables?view=powershell-7.6) — preferences controlling native argument/error handling.
6. [about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing?view=powershell-7.6) — parser and argument passing.
7. [about_Character_Encoding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding?view=powershell-7.6) — BOM, UTF-8/UTF-16, and text I/O defaults.
8. [Export-Csv in Windows PowerShell 5.1](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/export-csv?view=powershell-5.1) — legacy metadata behavior and parameters.
9. [ConvertFrom-Json in PowerShell 7.6](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/convertfrom-json?view=powershell-7.6) — `-AsHashtable`, JSON keys, arrays, and version-dependent options.
10. [about_Pwsh](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pwsh?view=powershell-7.6) — invoking modern PowerShell and CLI options.

**When using docs:** note that pages may switch default version selectors when updated. Record <code>$PSVersionTable.PSVersion</code> and <code>$PSVersionTable.PSEdition</code> on the real host and match the corresponding doc version. Separate **engine features** from **installed/authorized modules**. Never infer support lifecycles from major version numbers alone or outdated blog posts.

---

**Takeaway:** **Windows PowerShell 5.1** and **PowerShell 7.x** share substantial syntax yet **are not the same engine or runtime**. Windows PowerShell 5.1 runs on .NET Framework and is normally invoked as <code>powershell.exe</code>; PowerShell 7 uses modern .NET, runs cross-platform, and is invoked as <code>pwsh</code>/<code>pwsh.exe</code>. They install side-by-side without sharing all profiles, module paths, cmdlets, or native argument behavior. The highest-impact differences sit in **module/.NET compatibility, PS7-only syntax, native arguments/exit statuses, UTF-8/BOM, JSON/CSV schemas, alias resolution, OS paths, and security/remoting policies**. To write resilient scripts, **declare the minimum runtime, check capabilities, isolate OS-dependent code, specify encodings and data schemas explicitly, check native exit codes/streams, test on the exact target engines, and keep a rollback plan**. Portability is not "runs everywhere," but **running accurately, safely, predictably, and verifiably on every platform committed as supported**.
