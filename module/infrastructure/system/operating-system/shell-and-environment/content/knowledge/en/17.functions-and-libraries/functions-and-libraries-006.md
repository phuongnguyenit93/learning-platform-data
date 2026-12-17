# Dot-Sourcing and Modules in PowerShell

> **Chapter:** Functions and Libraries
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Mastering the command-line environment across shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practicing script writing, process control, `PATH` configuration, and distinguishing Bash from PowerShell for safe, testable automation.

As a PowerShell script grows, you will want to split shared functions into separate files: parameter validation, path resolution, logging, invoking native programs, or generating reports. Two common approaches exist for code reuse:

- **Dot-sourcing** a `.ps1` file with the dot operator `.`, executing the file's contents **in the current scope** and generally making declared functions available in that scope.
- **Loading a module** with `Import-Module`, usually from a `.psm1` file or `.psd1` manifest, to organize functionality into a unit with **module session state**, **exported** commands, and an explicit usage contract.

Both approaches are useful, yet they are **not equivalent**. Dot-sourcing pulls code into the current scope; `Import-Module` manages a packaged unit of functionality. Choosing the wrong one can leak variables, overwrite existing function names, trigger import-time side effects, or make scripts work only from one specific working directory.

This lesson covers PowerShell dot-sourcing and modules from syntax, scoping, paths, and versioning to testing, packaging, and operational safety, alongside a brief comparison with POSIX shell `source`/`.`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish running a file with `&` from dot-sourcing a file with `.` in PowerShell.
2. Understand **current scope**, script scope, function scope, module scope, and code-loading effects.
3. Use `$PSScriptRoot`, `$PSCommandPath`, `Join-Path`, and `Test-Path -LiteralPath` when loading helper files.
4. Extract shared functions into `.ps1` files without depending on the current working directory.
5. Understand the roles of `.psm1`, `.psd1`, module directories, and `PSModulePath`.
6. Write a simple script module with public functions, internal helpers, and `Export-ModuleMember`.
7. Use `Import-Module`, `Get-Module`, `Get-Command`, `Remove-Module`, and `Test-ModuleManifest` appropriately.
8. Identify command name collisions, autoloading, import side effects, and the limits of `-Force`.
9. Choose between dot-sourcing, script modules, and manifest-backed modules based on maintenance and distribution needs.
10. Understand module-qualified command invocation and dependency/version management.
11. Verify script/module outcomes and error codes without conflating `$?` with `$LASTEXITCODE`.
12. Avoid executing untrusted PowerShell code simply because a file is labeled a "library."

## 2. Three Forms to Distinguish Upfront

Suppose you have a file `Shared.ps1` containing:

```powershell
function Get-LabGreeting {
    param([string] $Name)

    "Hello, $Name"
}
```

These three operations differ:

```powershell
# A. Run the file as a script in its own script scope.
& './Shared.ps1'

# B. Dot-source the file into the current scope.
. './Shared.ps1'

# C. Import a script module; do not treat arbitrary .ps1 files as modules.
Import-Module -Name './MessageTools.psm1'
```

| Method | Purpose | Notable Outcome |
| --- | --- | --- |
| `& './Shared.ps1'` | **Execute** a script. | Functions/variables declared in script scope normally **do not persist** in the caller's scope. Pipeline output still flows to the caller. |
| `. './Shared.ps1'` | **Dot-source** a script. | Contents execute in the **current scope**; created functions/variables remain usable after dot-sourcing in that scope. |
| `Import-Module -Name './MessageTools.psm1'` | **Load a module**. | The module has its own session state; exported functions/cmdlets/aliases become callable externally per import rules. |

These differences concern **scope and code lifecycle**, not merely three ways of writing a path to a file.

## 3. Dot-Sourcing Uses a Dot Followed by Whitespace

Basic syntax:

```powershell
. './Shared.ps1'
```

The leading `.` is the **dot-sourcing operator**, followed by **whitespace**, and then a file path expression or scriptblock.

Compare:

```powershell
. './Shared.ps1'     # Dot-source: executes in current scope.
& './Shared.ps1'     # Call operator: executes script in script scope.
.\Shared.ps1         # Relative path to execute script, NOT dot-sourcing.
```

The last line `.\Shared.ps1` uses dot + backslash to denote a relative Windows path. It is **not** dot-sourcing because **there is no whitespace after the dot**.

### Dot-Sourcing a Path Stored in a Variable

```powershell
$libraryPath = 'C:\Work\My Project\Shared.ps1'

. $libraryPath
```

The variable's value is passed as a **single path argument**, without POSIX-style word splitting. For dynamically computed paths, this is clean and readable. Never concatenate untrusted paths into command strings for `Invoke-Expression`.

### Files Can Emit Output When Dot-Sourced

Dot-sourcing **executes** all top-level statements in the file, not only function imports:

```powershell
# Library file contents should not include unneeded side effects:
Write-Output 'Initializing library'
function Get-LabGreeting { 'Hello' }
```

When dot-sourcing that file, the string `Initializing library` enters the caller's pipeline. If the caller is generating JSON/CSV, unexpected output corrupts the result. Therefore, a library file should normally **only declare functions and minimal required setup**.

## 4. Scope Is the Key to Understanding Dot-Sourcing

PowerShell has scopes such as **global**, **script**, **local**, and **private**, alongside module session state. Calling a script normally creates a **script scope**; dot-sourcing runs statements inside the **caller's scope at the call site**.

Example:

```powershell
# File Library.ps1
$LabStatus = 'Ready'

function Get-LabStatus {
    $LabStatus
}
```

When a calling script dot-sources it:

```powershell
. './Library.ps1'

$LabStatus
Get-LabStatus
```

Inside that caller scope, both `$LabStatus` and `Get-LabStatus` remain available.

If replaced with:

```powershell
& './Library.ps1'
```

variables and functions defined in the invoked script's scope normally **do not appear in the caller's scope** after the script ends.

### Current Scope Is Not Necessarily Global

If you dot-source inside a function:

```powershell
function Invoke-LabJob {
    . './Library.ps1'
    Get-LabStatus
}
```

the functions load into the **function's execution scope**, not `global:` across the entire PowerShell session by default. When `Invoke-LabJob` returns, its local definitions do not automatically become session-wide public APIs.

**Lesson:** Dot-sourcing does not mean "global import." It means **running code in the current scope where dot-sourcing occurs**.

## 5. Comparing `.` with the Call Operator `&`

A practical question: do you want to **run a script** or **keep the functions the script declares**?

```powershell
# Used to execute a task and obtain output/status.
& './Build-Report.ps1'

# Used to load definitions into the caller scope.
. './Library.ps1'
Get-LabGreeting -Name 'Lan'
```

`&` is the **call operator**. It executes a script file by path or a scriptblock. For `.ps1` files, local variables and definitions normally remain inside a dedicated script scope—the right behavior when a file represents a **complete task**.

Dot-sourcing fits files designed as **collections of declarations**. Never dot-source merely to "run a script conveniently," as side effects linger in the caller scope.

### With Scriptblocks

```powershell
& {
    $labValue = 10
}

# $labValue is not automatically propagated out of child scope.

. {
    $labValue = 20
}

# Now the variable is assigned in the current scope.
$labValue
```

This illustrates the same rule for scriptblocks. In real environments, if a variable of the same name already exists, examine scope and variable-lookup rules rather than assuming all assignments behave identically.

## 6. Visualizing the Three Scope Layers

```mermaid
flowchart TB
    P["PowerShell session / caller scope"]
    D["Dot-source . ./Library.ps1"]
    C["Call & ./Task.ps1"]
    M["Import-Module MessageTools.psm1"]
    F["Functions and variables in caller scope"]
    S["Task.ps1's own script scope"]
    MS["Module session state"]
    EX["Exported commands"]

    P --> D --> F
    P --> C --> S
    P --> M --> MS
    MS --> EX --> P
```

Key takeaways:

- Dot-sourcing runs execution inside the **calling scope**.
- Invoking a file with `&` normally creates a separate **script scope** for local variables/functions.
- A module has **its own session state**, yet can **export commands** for callers to invoke.
- Inside a module's exported functions, internal functions and variables remain accessible under **module scope** rules without necessarily appearing in the user's scope.

The diagram shows the core model; PowerShell also has rules for classes, nested modules, scriptblocks, runspaces, and scope modifiers.

## 7. `$PSScriptRoot`: Loading Libraries Independent of CWD

A common mistake:

```powershell
. './lib/Shared.ps1'
```

This searches for `./lib/Shared.ps1` relative to the caller's **current location**. Running the script from another directory breaks the path.

Inside a **`.ps1` file**, `$PSScriptRoot` normally supplies the directory containing the currently executing script file:

```powershell
# File Main.ps1, with a lib subdirectory.
$libraryPath = Join-Path -Path $PSScriptRoot -ChildPath 'lib/Shared.ps1'

. $libraryPath
Get-LabGreeting -Name 'Lan'
```

Even when `Main.ps1` runs from elsewhere, `$PSScriptRoot` stays anchored to the script's location instead of the caller's arbitrary working directory.

### CWD and Script Directory Differ

```powershell
Write-Output "Current location: $((Get-Location).Path)"
Write-Output "Script root: $PSScriptRoot"
Write-Output "Script file: $PSCommandPath"
```

| Variable / Expression | Meaning |
| --- | --- |
| `$PWD` | PowerShell's current location as a `PathInfo` object. |
| `(Get-Location).Path` | String representation of the current location. |
| `$PSScriptRoot` | Directory containing the script in file-script context. |
| `$PSCommandPath` | Path to the current script file in context. |
| `$HOME` | Home directory, **not** the project root. |

When typed directly at an interactive prompt, `$PSScriptRoot` can be empty because no script file is running. **Do not test `$PSScriptRoot` snippets by pasting lines at a prompt and concluding the file is broken.** Run them **inside a `.ps1` file**.

## 8. `Join-Path` and Paths with Spaces

Projects often have folder names with spaces:

```text
C:\Projects\Internal Tools\
├── Main.ps1
└── lib\
    └── Shared.ps1
```

In `Main.ps1`:

```powershell
$libraryPath = Join-Path -Path $PSScriptRoot -ChildPath 'lib/Shared.ps1'

if (-not (Test-Path -LiteralPath $libraryPath -PathType Leaf)) {
    throw "Missing library file: $libraryPath"
}

. $libraryPath
```

- `Join-Path` combines components according to provider/path rules.
- `Test-Path -LiteralPath` tests a **literal path** rather than a wildcard pattern.
- `-PathType Leaf` requires the target to be a file/leaf item, not a directory.
- `throw` raises a terminating error if the file is missing.

Paths quoted in PowerShell syntax **do not suffer POSIX-style word splitting** when passed via variables. Still, if paths contain characters special to cmdlets, prefer `-LiteralPath` parameters wherever supported.

### Existence Checks Do Not Replace Actual Error Handling

A file can change after `Test-Path`; thus dot-sourcing or `Import-Module` can still fail. When strict error handling is required, use `try`/`catch` and `-ErrorAction Stop` on supporting cmdlets, logging error context without exposing sensitive data.

## 9. Dot-Sourcing Is Not Passive Data Reading

The statement:

```powershell
. $libraryPath
```

**executes PowerShell code** in that file. If the file contains:

```powershell
Set-Location -LiteralPath 'C:\Somewhere'
$ErrorActionPreference = 'SilentlyContinue'
function Get-Item { 'unexpected replacement' }
```

then dot-sourcing in the active scope can **change location, alter preference variables, or shadow built-in command names**. A `.ps1` extension never guarantees a "harmless declarations-only" file.

### Rules for Writing Dot-Sourced Files

1. Keep the file focused on function declarations and required configuration variables.
2. Avoid `Set-Location`, modifying `PATH`, altering profiles, or reading/writing files at load time unless part of a published contract.
3. Never emit pipeline data during the load phase.
4. Never call `exit` from a library file, as it can terminate the caller.
5. Do not define functions shadowing common cmdlets without an explicit reason.
6. Follow consistent Verb-Noun function naming.
7. Raise contextual errors if dependencies are missing; never swallow errors and report "loaded successfully."

**Security:** dot-source only files of **trusted origin**, especially in elevated PowerShell sessions. Dot-sourcing code from shares or directories writable by others lets attackers execute unintended code in the caller.

## 10. Example `.ps1` Library Declaring Functions Only

Layout:

```text
ReportApp/
├── Main.ps1
└── lib/
    └── Greeting.ps1
```

Contents of `lib/Greeting.ps1`:

```powershell
function Get-LabGreeting {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $Name
    )

    "Hello, $Name"
}

function Test-LabName {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $Name
    )

    -not [string]::IsNullOrWhiteSpace($Name)
}
```

Contents of `Main.ps1`:

```powershell
$library = Join-Path -Path $PSScriptRoot -ChildPath 'lib/Greeting.ps1'

if (-not (Test-Path -LiteralPath $library -PathType Leaf)) {
    throw "Cannot find library: $library"
}

. $library

if (Test-LabName -Name 'Lan') {
    Get-LabGreeting -Name 'Lan'
}
```

Output:

```text
Hello, Lan
```

This is a sound pattern when a single **application script** uses a handful of internal helpers without needing separate module packaging. As file counts grow, multiple consumers share code, or public API control matters, modules become a better fit.

## 11. Dot-Sourcing Inside a Function: Shorter Definition Lifecycle

Suppose you write:

```powershell
function Invoke-LabDemo {
    $library = Join-Path -Path $PSScriptRoot -ChildPath 'lib/Greeting.ps1'

    . $library
    Get-LabGreeting -Name 'Mai'
}

Invoke-LabDemo
```

Because dot-sourcing runs inside the function's scope, `Get-LabGreeting` is loaded **within that scope** and does not leak into the global scope after `Invoke-LabDemo` finishes.

This helps when only one function needs auxiliary helpers and you want to **limit function-name leakage**. Note, however, that dot-sourcing on every invocation redefines functions, adding overhead and repeating any top-level side effects.

### Do Not Default to `global:` to Fix Scope Errors

A hasty workaround:

```powershell
function global:Get-LabGreeting { ... }
```

leaves the function name lingering in global scope unexpectedly, causing collisions across projects or sessions. For reusable public commands, **module exports** give a far cleaner contract than scattering `global:` functions.

## 12. When Is a `.ps1` File a "Library" vs. a "Task"?

Filename conventions do not enforce behavior. Classify by **contract**:

| File Type | Intended Behavior | Appropriate Invocation |
| --- | --- | --- |
| Shared functions file | Declares functions; does not auto-run jobs. | Dot-source from calling script or place inside a module. |
| Task execution script | Takes parameters, performs work, returns output/status. | `& './Task.ps1'`, `pwsh -File ...`, or equivalent. |
| Script module `.psm1` | Has private state; exports public commands. | `Import-Module`. |
| Module manifest `.psd1` | Describes module, version, files, dependencies, export metadata. | `Import-Module` via manifest. |
| Config/data | Holds configuration data, not executable commands. | Parsers like `Import-PowerShellDataFile`, `ConvertFrom-Json`, `Import-Csv` per format. |

**Never dot-source an untrusted configuration file merely to load variables.** A `.ps1` is **executable code**. Pure data must be read with a parser suited to its format rather than loaded as source code.

## 13. What Is a PowerShell Module?

A **module** packages related commands and state into a reusable unit. Common types:

- **Script module** (`.psm1`): contains PowerShell functions, variables, and module initialization code.
- **Module manifest** (`.psd1`): data file describing metadata, version, root module, dependencies, and exports.
- **Binary module** (`.dll`): contains compiled cmdlets or providers.
- **Dynamic module**: created in memory with `New-Module` for specialized use cases.

This lesson focuses on **script modules (`.psm1`)** and **manifests (`.psd1`)**.

### Differences from Dot-Sourcing `.ps1` Files

When a module loads, functions and variables inside normally live in a dedicated **module session state**. Exported commands become public entry points without dumping every internal variable into the caller's scope.

This lets a module:

1. Keep internal helpers private.
2. Expose an explicit public API.
3. Manage versions and dependencies.
4. Be discovered via `PSModulePath`.
5. Be tested and distributed independently of calling scripts.

## 14. Module Scope Architecture

```mermaid
flowchart TB
    CALLER["Caller: Main.ps1"]
    IMP["Import-Module MessageTools"]
    MOD["Module session state"]
    PVT["Private helper: Format-LabLabel"]
    PUB["Public function: Get-LabGreeting"]
    EXP["Export-ModuleMember -Function"]
    CALL["MessageTools\\Get-LabGreeting"]

    CALLER --> IMP --> MOD
    MOD --> PVT
    MOD --> PUB
    PUB --> EXP --> CALL
    CALLER --> CALL
    PUB -.-> PVT
```

The key difference: the caller only needs to know **Get-LabGreeting** as a public command. The **Format-LabLabel** helper can be called internally by the module without exposing it outside.

Module scope is not a "security sandbox." Module code can still write files, call networks, spawn processes, or mutate external state. Scope helps **organize** code and prevent name collisions; it does not replace OS permissions or code review.

## 15. Writing a Minimal `.psm1` Script Module

Layout:

```text
MessageTools/
└── MessageTools.psm1
```

Contents of `MessageTools.psm1`:

```powershell
$script:LabPrefix = 'Hello'

function Get-LabGreeting {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $Name
    )

    "$script:LabPrefix, $Name"
}

function Format-LabLabel {
    param([string] $Text)
    "[$Text]"
}

Export-ModuleMember -Function 'Get-LabGreeting'
```

Explanation:

- `$script:LabPrefix` stores a value in **module-context script scope**, accessible to module functions.
- `Get-LabGreeting` is a **public function**.
- `Format-LabLabel` is an **internal helper**, unexported because `Export-ModuleMember` lists only `Get-LabGreeting`.
- `Export-ModuleMember` defines the API exposed outside the module.

Loading:

```powershell
$modulePath = 'C:\Work\MessageTools\MessageTools.psm1'

Import-Module -Name $modulePath -ErrorAction Stop

Get-LabGreeting -Name 'Lan'
```

Result:

```text
Hello, Lan
```

Replace the example path with a real path; never assume the module already exists on disk.

## 16. `Export-ModuleMember`: Controlling the Public API

Inside a `.psm1` module:

```powershell
Export-ModuleMember -Function 'Get-LabGreeting'
```

specifies which function to export. You can export multiple functions:

```powershell
Export-ModuleMember -Function @(
    'Get-LabGreeting',
    'Test-LabName'
)
```

PowerShell modules apply default export rules when `Export-ModuleMember` is omitted; in script modules, functions/aliases can be exported by default depending on configuration and manifests. **Never assume "if I don't explicitly export it, the helper is guaranteed private."** Explicitly list your public API.

### Export Only What Users Need

Helpers like `Read-InternalConfig` or `Convert-InternalValue` rarely belong in the public surface. A small API:

- Reduces command-name collisions in sessions.
- Simplifies documentation and contract testing.
- Prevents users from depending on internal functions that may change on upgrade.
- Clarifies compatible vs. breaking changes.

### Never Place `Export-ModuleMember` in Arbitrary `.ps1` Files

`Export-ModuleMember` belongs in a **module context**. Dot-sourcing a `.ps1` containing it directly inside a normal session scope fails because no module context exists. If a helper file is used both standalone and in a module, separate **function declarations** from **export statements** to avoid context coupling.

## 17. Splitting Public and Private Files in a Module

As a module grows, split files cleanly:

```text
MessageTools/
├── MessageTools.psm1
├── Private/
│   └── Format-LabLabel.ps1
└── Public/
    └── Get-LabGreeting.ps1
```

Contents of `Private/Format-LabLabel.ps1`:

```powershell
function Format-LabLabel {
    param([string] $Text)
    "[$Text]"
}
```

Contents of `Public/Get-LabGreeting.ps1`:

```powershell
function Get-LabGreeting {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $Name
    )

    Format-LabLabel -Text "Hello, $Name"
}
```

Contents of `MessageTools.psm1`:

```powershell
$privateFile = Join-Path -Path $PSScriptRoot -ChildPath 'Private/Format-LabLabel.ps1'
$publicFile = Join-Path -Path $PSScriptRoot -ChildPath 'Public/Get-LabGreeting.ps1'

. $privateFile
. $publicFile

Export-ModuleMember -Function 'Get-LabGreeting'
```

**Key point:** dot-sourcing **inside a module** defines the helper functions inside **module scope**, not directly in the importing user's scope.

Thus the two techniques **complement each other**:

- Inside `.psm1`, use dot-sourcing to split code across multiple files.
- Outside the module, use `Import-Module` to load the packaged functionality and exported public API.

### Do Not Blindly Dot-Source Every File in an Untrusted Directory

You may encounter this pattern:

```powershell
Get-ChildItem -Path './Private' -Filter '*.ps1' | ForEach-Object {
    . $_.FullName
}
```

This raises two issues: the path depends on CWD, and every `.ps1` placed in that directory gets **executed**. If someone drops an extra file there, importing the module executes unintended code.

When file counts are small or high assurance is required, **list helper files explicitly** as shown above, store them in controlled source directories, and review changes before release.

## 18. `Import-Module`: Loading a Module by Name or Path

Two common forms:

```powershell
# Load by name if the module sits in a discoverable PowerShell path.
Import-Module -Name 'MessageTools' -ErrorAction Stop

# Load by explicit path.
$moduleFile = Join-Path -Path $PSScriptRoot -ChildPath 'MessageTools/MessageTools.psm1'
Import-Module -Name $moduleFile -ErrorAction Stop
```

In application scripts, using `$PSScriptRoot` avoids CWD dependence. If running independently of a `.ps1` file, pass the root path as an explicit parameter.

### Checking Whether a Module Is Imported

```powershell
Get-Module -Name 'MessageTools'
```

This lists modules loaded in the current session. To find modules available to load but not yet imported:

```powershell
Get-Module -ListAvailable -Name 'MessageTools'
```

`-ListAvailable` depends on search paths and module metadata. If a module resides outside `PSModulePath`, you can still import it by **direct path** without modifying machine-wide environment variables.

### Inspecting Exported Commands

```powershell
Get-Command -Module 'MessageTools'
```

This confirms you imported the right module and public API rather than calling a preexisting function of the same name.

## 19. Top-Level Module Code Runs at Import Time

Just like dot-sourcing, `Import-Module` is not "just loading definitions." A `.psm1` file can contain top-level code executed when the module loads:

```powershell
# Avoid excessive side effects at import time:
$script:Cache = @{}

function Get-LabGreeting {
    param([string] $Name)
    "Hello, $Name"
}

Export-ModuleMember -Function 'Get-LabGreeting'
```

Initializing a simple internal data structure is generally fine. However, think carefully before performing any of these during the **import phase**:

- Writing or deleting files on disk.
- Making network calls or contacting services requiring credentials.
- Running installers or native executables.
- Modifying `$env:PATH`, provider locations, or session-wide preferences.
- Writing text onto the Success pipeline.
- Setting global variables or modifying profiles.

Good design pattern: keep **imports cheap and predictable**; put costly or side-effecting operations into an explicit public function like `Initialize-LabWorkspace` so the caller chooses when to run it.

## 20. Name Collisions and Module-Qualified Commands

Multiple modules can export commands with the same name. PowerShell applies **command precedence** across aliases, functions, cmdlets, and native programs; later imports or local definitions can also affect which command runs.

To investigate:

```powershell
Get-Command -Name 'Get-LabGreeting' -All
```

To invoke a command from a specific module unambiguously, PowerShell supports module-qualified syntax:

```powershell
MessageTools\Get-LabGreeting -Name 'Lan'
```

The `\` here is **module qualification** separating module name and command name, not a filesystem path to a `.psm1` file.

### Preventing Overwrites at Import Time

`Import-Module` provides options like `-NoClobber` to avoid introducing exported commands that collide under its rules. A more sustainable strategy is:

1. Give modules and functions distinctive, consistent names.
2. Export only genuinely needed APIs.
3. Use `Get-Command -All` to inspect precedence when in doubt.
4. Use module-qualified invocation when collisions exist.
5. Write tests confirming the command originates from the intended module.

## 21. `PSModulePath` and Module Discovery

PowerShell discovers modules by searching directories listed in the environment variable:

```powershell
$env:PSModulePath
```

Its value holds directories separated by the OS **path-list separator**—typically semicolon `;` on Windows and colon `:` on Unix-like systems.

To inspect entries cross-platform:

```powershell
$separator = [regex]::Escape([string][System.IO.Path]::PathSeparator)
$env:PSModulePath -split $separator
```

Common layout when installing a module for lookup by name:

```text
SomeModuleDirectoryOnPSModulePath/
└── MessageTools/
    ├── MessageTools.psd1
    └── MessageTools.psm1
```

PowerShell discovers the `MessageTools` module by name when its folder sits under a `PSModulePath` entry and matches the expected layout.

### Avoid Editing System `PSModulePath` Just to Run One Script

If a module is packaged alongside an application, import it by **explicit path** instead of mutating machine-wide environment variables:

```powershell
$moduleFile = Join-Path $PSScriptRoot 'MessageTools/MessageTools.psm1'
Import-Module -Name $moduleFile -ErrorAction Stop
```

This keeps the app independent of global installs, simplifies CI execution, and avoids affecting other scripts. For long-term distribution, install modules into a standard directory and manage versions cleanly.

## 22. Autoloading Is Helpful, Not a Substitute for Explicit Dependencies

In modern PowerShell sessions, modules may be **autoloaded** when a user calls a command PowerShell discovers in an available module, subject to settings like `$PSModuleAutoLoadingPreference` and discovery paths.

For example:

```powershell
Get-Command -Name 'Get-LabGreeting'
```

can discover commands from available modules, yet relying on implicit autoloading is not a stable contract across all environments.

**When a script requires a module**, load it explicitly:

```powershell
Import-Module -Name 'MessageTools' -ErrorAction Stop
```

Advantages:

- Fails fast if the module is missing.
- Documents dependencies explicitly.
- Makes logging the loaded module version straightforward.
- Avoids scripts "working by accident" because a developer's profile preloaded something.

Especially in CI/containers, never assume modules installed on a developer laptop exist on the runner.

## 23. What Is a Module Manifest (`.psd1`) For?

A manifest describes a module's metadata and configuration. Common layout:

```text
MessageTools/
├── MessageTools.psd1
├── MessageTools.psm1
├── Private/
│   └── Format-LabLabel.ps1
└── Public/
    └── Get-LabGreeting.ps1
```

A manifest typically includes fields such as:

| Field | Role |
| --- | --- |
| `RootModule` | Primary module file, e.g., `MessageTools.psm1`. |
| `ModuleVersion` | Module version. |
| `GUID` | Module identifier. |
| `Author`, `Description` | Metadata for users and management tools. |
| `FunctionsToExport` | List of publicly exposed functions. |
| `CmdletsToExport`, `AliasesToExport`, `VariablesToExport` | Controls other exported command/member kinds. |
| `RequiredModules` | Required module dependencies. |
| `PowerShellVersion` | Minimum PowerShell version required when set appropriately. |

Not every manifest needs every field. A manifest is a **metadata model**, never a reason to load an arbitrary `.psd1` file of unknown origin.

### Creating a Manifest via Cmdlet

Inside a new module directory under your control:

```powershell
$moduleDir = 'C:\Work\MessageTools'
$manifest = Join-Path -Path $moduleDir -ChildPath 'MessageTools.psd1'

# Run only when the directory exists and manifest does not already exist.
if (Test-Path -LiteralPath $manifest) {
    throw "Manifest already exists: $manifest"
}

New-ModuleManifest `
    -Path $manifest `
    -RootModule 'MessageTools.psm1' `
    -ModuleVersion '1.0.0' `
    -Author 'Training Team' `
    -Description 'Demo module for shell lessons' `
    -FunctionsToExport @('Get-LabGreeting')
```

`New-ModuleManifest` generates default metadata fields including a fresh GUID; do not invent fake GUIDs or reuse one across modules.

**This is a file-creating example**: run it only after verifying the directory, write permissions, and manifest filename. Never overwrite an existing production module merely for practice.

## 24. Validating and Importing a Module via Its Manifest

Once you have the manifest and `.psm1`:

```powershell
$manifest = 'C:\Work\MessageTools\MessageTools.psd1'

Test-ModuleManifest -Path $manifest
Import-Module -Name $manifest -ErrorAction Stop

Get-Module -Name 'MessageTools'
Get-Command -Module 'MessageTools'
```

`Test-ModuleManifest` checks the manifest and module usability conditions; it **does not** prove the module's business logic is secure or bug-free.

### Two-Layer Exports

If you use both:

```powershell
# In .psm1:
Export-ModuleMember -Function 'Get-LabGreeting'
```

and:

```powershell
# In manifest:
FunctionsToExport = @('Get-LabGreeting')
```

keep both lists **consistent**. The manifest provides discovery and export-filtering metadata, while the module code determines what can be exported from within.

Do not expect adding a name to the manifest alone to conjure up a function that `.psm1` never defined or exported properly.

## 25. `Import-Module -Force` and `Remove-Module`

During development, you may edit `.psm1` and want to reload it:

```powershell
Import-Module -Name 'MessageTools' -Force
```

`-Force` re-imports the module per PowerShell rules, handy for testing changes. Still, it is **not** a "complete reset of everything":

- Previously created global variables or side effects can persist.
- Objects held by callers from the earlier module instance may still reference old state.
- Dependent or nested modules can retain their own lifecycles and versions.
- Functions or modules loaded through other paths can still collide.
- External resources outside the process are never automatically cleaned up.

You can unload a module from the session:

```powershell
Remove-Module -Name 'MessageTools' -ErrorAction Stop
```

This removes the module's exported commands from the session per PowerShell rules; it **does not delete module files from disk** and does not undo side effects such as file writes or network calls.

### Cleaner Testing Method

For tests requiring isolation:

```powershell
pwsh -NoProfile -File './Test-Module.ps1'
```

on machines with PowerShell 7 (`pwsh`). On Windows PowerShell 5.1, use `powershell.exe -NoProfile -File ...` where available.

Each fresh process gets an isolated session state, avoiding accidental reliance on functions or modules previously imported into your terminal.

## 26. Module Versioning and Dependencies

A script can accidentally run against a module with a different API if multiple versions are installed. Verify the loaded version:

```powershell
Get-Module -Name 'MessageTools' |
    Select-Object Name, Version, Path
```

PowerShell supports version constraints on `Import-Module` and inside manifests. For example, requiring a minimum version:

```powershell
Import-Module -Name 'MessageTools' -MinimumVersion '1.0.0' -ErrorAction Stop
```

This is a **minimum constraint**, not a guarantee that strictly `1.0.0` loads; if an application requires an exact version or upper bound, use the appropriate version constraint and test with the exact selected module.

### Versioned Module Distribution

Some module layouts place multiple version folders under the module directory:

```text
MessageTools/
├── 1.0.0/
│   ├── MessageTools.psd1
│   └── MessageTools.psm1
└── 1.1.0/
    ├── MessageTools.psd1
    └── MessageTools.psm1
```

Discovery and version selection depend on paths, PowerShell version, and import invocation. In CI environments, declare **required modules**, trusted distribution sources, pinned verified versions, and checksum/signature checks where appropriate.

## 27. `using module` Differs from `Import-Module`

PowerShell supports the keyword:

```powershell
using module MessageTools
```

It serves a special purpose when **classes or enums defined in a script module** must be visible at **parse time**. `using module` is processed during script parsing and carries strict placement and path rules.

By contrast:

```powershell
Import-Module -Name 'MessageTools'
```

is a **runtime command** normally used to load a module's functions, cmdlets, and aliases.

### When to Choose Which?

- Need **ordinary functions/cmdlets**: `Import-Module` is usually clearer.
- Need direct type-syntax references to **PowerShell classes/enums** in the parsed file: `using module` may be required.
- Never drop `using module` inside an `if` block or function expecting runtime import behavior; it must appear at the top of the script.

Because this lesson focuses primarily on **functions**, `Import-Module` is the central mechanism.

## 28. Scope Modifiers `global:`, `script:`, and `private:` Require Care

PowerShell lets you qualify variable or function scope explicitly:

```powershell
$global:SessionFlag = $true
$script:Cache = @{}
```

Scope modifiers are no substitute for proper module design:

- `global:` creates or mutates session-wide state, causing collisions.
- `script:` targets script scope by context; **inside a module**, it binds to module session state and fits internal module state.
- `private:` restricts scope visibility under PowerShell rules, which is not a security boundary against arbitrary same-privilege code.
- Public functions should be exposed via module exports, not by scattering `global:` in `.ps1` files.

Example of internal module state:

```powershell
$script:InvocationCount = 0

function Get-LabInvocationCount {
    $script:InvocationCount++
    $script:InvocationCount
}

Export-ModuleMember -Function 'Get-LabInvocationCount'
```

Callers invoke the exported function to read the value rather than reaching into module internals or mutating `InvocationCount` directly.

## 29. Distinguishing Output, `return`, and Error Codes in PowerShell Libraries

A PowerShell function produces output via expressions or `Write-Output`:

```powershell
function Get-LabSum {
    param(
        [int] $A,
        [int] $B
    )

    $A + $B
}
```

Invocation:

```powershell
$result = Get-LabSum -A 2 -B 3
```

`$result` receives `5`. That is **output data**, not an exit code.

### `return` Does Not Set a Native Exit Code

In PowerShell, `return $value` ends execution of the function context and sends the value onto the pipeline. It **does not** behave like `exit N` in a native/POSIX process.

```powershell
function Get-LabAnswer {
    return 42
}
```

This returns the **value `42`** to the caller; it does not set `$LASTEXITCODE=42`.

### Errors in Functions/Modules

You can use:

```powershell
function Get-LabConfig {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $Path
    )

    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "Configuration not found: $Path"
    }

    Get-Content -LiteralPath $Path -ErrorAction Stop
}
```

`throw` raises a terminating error. When calling a native program inside a function, read `$LASTEXITCODE` **immediately after** the native command if you need its numeric code. PowerShell's `$?` is a Boolean for the last command/statement, not a Bash-style numeric exit code.

## 30. Propagating Errors Between Modules and Application Scripts

Suppose `MessageTools` exports `Get-LabConfig`. A script consuming the module can do:

```powershell
$moduleFile = Join-Path $PSScriptRoot 'MessageTools/MessageTools.psm1'

try {
    Import-Module -Name $moduleFile -ErrorAction Stop
    $configFile = Join-Path $PSScriptRoot 'config/settings.txt'
    $config = Get-LabConfig -Path $configFile
}
catch {
    Write-Error "Cannot initialize report: $($_.Exception.Message)"
    exit 3
}

Write-Output $config
```

**Note:** `exit 3` belongs in an **application script run as a task**, never copied into a library file intended for dot-sourcing at a prompt. A public module should **throw errors or return results per contract**, letting the caller decide whether to retry, report, or exit.

### When a Module Calls a Native Program

```powershell
function Invoke-LabNativeCheck {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string] $Executable)

    & $Executable '--version'
    $code = $LASTEXITCODE

    if ($code -ne 0) {
        throw "Native tool failed with code $code"
    }
}
```

This shows the API pattern. In production, validate the executable path, arguments, and diagnostics; never run an uncontrolled program name supplied from an untrusted source.

## 31. Module Naming and API Command Naming

PowerShell encourages **Verb-Noun** function names such as `Get-LabGreeting` or `Test-LabName`, using approved verbs.

```powershell
Get-Verb
```

lists recommended verbs. Clear names carry practical value:

- `Get-` for retrieving data.
- `Test-` for checking conditions.
- `Set-` for updating values.
- `Invoke-` for executing actions.
- `New-` for creating objects/resources.

Never name custom application functions `Get-Item` or `Select-Object`, which shadow standard cmdlets. Prefixing the noun with a domain identifier prevents accidental cmdlet shadowing.

### Designing Parameters to PowerShell Standards

Public functions should consider:

```powershell
function Get-LabGreeting {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateNotNullOrEmpty()]
        [string] $Name
    )

    "Hello, $Name"
}
```

`[CmdletBinding()]` turns the function into an **advanced function** supporting common parameters such as `-Verbose` and `-ErrorAction` per PowerShell conventions. Validation attributes enforce the contract before the body executes.

## 32. Module Paths Containing Special Characters

PowerShell uses wildcard syntax in many cmdlets. When handling paths containing `[` or `]`, using `-LiteralPath` for reads and checks is important:

```powershell
$moduleDir = 'C:\Projects\[Training]\MessageTools'
$moduleFile = Join-Path -Path $moduleDir -ChildPath 'MessageTools.psm1'

if (-not (Test-Path -LiteralPath $moduleFile -PathType Leaf)) {
    throw "Module file not found: $moduleFile"
}
```

When using `Import-Module -Name $moduleFile`, understand the **Name/path resolution rules of the cmdlet itself** in your target PowerShell version. Quoting a string protects only the **parser layer**; it does not automatically turn every cmdlet parameter into a literal-path parameter.

For paths with wildcard characters or unusual environments, test directly on the target version and avoid wildcard-meaningful characters in module directory layouts when feasible.

### Symlinks and Module Paths

`$PSScriptRoot` anchors paths to the script file in context, yet when a script or module is accessed via symlink, the observed path and target directory can differ depending on PowerShell and OS resolution. When an application needs a stable **install root**, configure or pass the root explicitly rather than guessing all symlink edge cases.

## 33. Libraries, Modules, and Security

Both statements can **execute arbitrary code**:

```powershell
. $libraryFile
Import-Module -Name $moduleFile
```

Therefore:

1. **Never dot-source files downloaded from the Internet or untrusted shares** without verifying provenance and contents.
2. **Never import modules purely by name** if `PSModulePath` includes directories writable by untrusted users or exposed to module spoofing.
3. Never let a module run `Invoke-Expression` on arbitrary input data.
4. Never use `Set-ExecutionPolicy Unrestricted` as a blanket fix for every script-loading error.
5. Remember that **execution policy is not a security boundary** against malicious code.
6. For trusted organizational code, use source control, code review, code signing/checksums, strict directory permissions, and controlled version distribution.
7. When debugging, log only paths/module versions and essential info; never log tokens, passwords, or connection strings.

### Checking Execution Policy

```powershell
Get-ExecutionPolicy -List
```

On Windows, policies may be governed by Group Policy and Mark-of-the-Web flags on downloaded files. If a trusted file is blocked, inspect the **cause and organizational policy** before changing settings. Never bypass security controls by default just to run practice snippets.

## 34. Modules Do Not Replace OS Access Controls

`Export-ModuleMember` only decides which commands are exported on the module API; it does not stop code running under the same user privileges from accessing files or launching native commands.

Likewise:

- `private` inside a module is not a sandbox.
- `Remove-Module` does not delete files created by the module.
- A read-only-looking function can still invoke a side-effecting helper if the helper performs writes.
- An imported module can register event handlers, open resources, or leave state needing explicit cleanup.
- Running as Administrator/Root grants every imported module those elevated privileges.

**Real security boundaries** come from OS permissions, isolation, distribution policy, trusted source management, and code review—not `.ps1`/`.psm1` filenames.

## 35. Testing Dot-Sourcing in a Clean Session

A basic test should confirm:

1. The library file dot-sources cleanly.
2. Public functions are declared properly.
3. Functions handle valid input correctly.
4. No unexpected output or side effects occur on import.
5. Invoking the file with `&` instead of `.` does not leak definitions into the caller scope.

A test written in `Test-DotSource.ps1`:

```powershell
$ErrorActionPreference = 'Stop'

$library = Join-Path $PSScriptRoot 'lib/Greeting.ps1'

if (-not (Test-Path -LiteralPath $library -PathType Leaf)) {
    throw "Missing library file: $library"
}

. $library

$actual = Get-LabGreeting -Name 'Lan'

if ($actual -ne 'Hello, Lan') {
    throw "Unexpected greeting: $actual"
}

Write-Output 'PASS: dot-sourcing and function output'
```

Run in a separate process if PowerShell 7 is installed:

```powershell
pwsh -NoProfile -File './Test-DotSource.ps1'
```

On Windows PowerShell 5.1, use `powershell.exe -NoProfile -File ...` if that is your target runtime. Tests must never rely on functions preloaded by a user's personal profile.

## 36. Testing Modules and Exported APIs

A minimal module test in `Test-Module.ps1`:

```powershell
$ErrorActionPreference = 'Stop'

$moduleFile = Join-Path $PSScriptRoot 'MessageTools/MessageTools.psm1'

Import-Module -Name $moduleFile -Force -ErrorAction Stop

$public = Get-Command -Name 'Get-LabGreeting' -Module 'MessageTools' -ErrorAction Stop

if ($public.Name -ne 'Get-LabGreeting') {
    throw 'Public command name mismatch'
}

$actual = MessageTools\Get-LabGreeting -Name 'Lan'

if ($actual -ne 'Hello, Lan') {
    throw "Unexpected output: $actual"
}

$allExports = @(Get-Command -Module 'MessageTools')

if ($allExports.Name -contains 'Format-LabLabel') {
    throw 'Private helper was unexpectedly exported'
}

Write-Output 'PASS: module public API'
```

**Configuration note:** this assumes the demo module has `.psm1` at the stated path, exports `Get-LabGreeting`, and leaves the helper unexported. With Section 15's `MessageTools.psm1` layout, `Get-LabGreeting` returns the expected string.

### Additional Cases Worth Testing

- Calling functions with missing mandatory parameters.
- Empty strings, Unicode, and filenames with spaces.
- Repeated imports matching how the application loads modules.
- Import failure when a helper file is missing.
- Ensuring public APIs do not collide with built-in cmdlets.
- Verifying module version / PowerShell version compatibility.
- Confirming no unwanted side effects occur during import.

## 37. Self-Contained Lab: Creating a Fresh Practice Directory

If you want to experiment without modifying an existing project, create a **unique new directory** under the system temp path:

```powershell
$labRoot = Join-Path ([System.IO.Path]::GetTempPath()) (
    'pwsh-library-lab-' + [guid]::NewGuid().ToString('N')
)

New-Item -ItemType Directory -Path $labRoot -ErrorAction Stop | Out-Null

$libraryFile = Join-Path $labRoot 'Greeting.ps1'
$moduleDir = Join-Path $labRoot 'MessageTools'

New-Item -ItemType Directory -Path $moduleDir -ErrorAction Stop | Out-Null

Write-Output "Lab root: $labRoot"
```

This **creates a real directory when you explicitly run it**, leaving other projects untouched. Using a fresh GUID prevents collisions. It does not auto-delete so you can inspect the files.

### Writing the Library into the Lab

```powershell
@'
function Get-LabGreeting {
    param([string] $Name)
    "Hello, $Name"
}
'@ | Set-Content -LiteralPath $libraryFile -Encoding utf8
```

The `@'` and `'@` delimiters form a **single-quoted here-string**: contents stay literal so `$Name` is **not expanded when creating the file**.

### Testing Dot-Sourcing

```powershell
. $libraryFile

Get-LabGreeting -Name 'Lan'
```

Expected output:

```text
Hello, Lan
```

### Testing a Standalone Module

```powershell
$moduleFile = Join-Path $moduleDir 'MessageTools.psm1'

@'
function Get-LabGreeting {
    param([string] $Name)
    "Module greets $Name"
}

function Format-LabLabel {
    param([string] $Text)
    "[$Text]"
}

Export-ModuleMember -Function 'Get-LabGreeting'
'@ | Set-Content -LiteralPath $moduleFile -Encoding utf8

Import-Module -Name $moduleFile -ErrorAction Stop

MessageTools\Get-LabGreeting -Name 'Lan'
Get-Command -Module 'MessageTools'
```

Expected output from the module-qualified call:

```text
Module greets Lan
```

Because the earlier step dot-sourced a function with the same name into the session, calling `Get-LabGreeting` **without module qualification** could hit a name collision. Hence the lab uses `MessageTools\Get-LabGreeting` to target the module's function explicitly.

### Do Not Auto-Delete Learner Data

You may keep `$labRoot` to inspect its contents. When cleaning up afterward, verify the **exact path and contents** before running any removal command. This lesson discourages `Remove-Item -Recurse -Force` on an unverified root variable.

## 38. When Should You Choose Dot-Sourcing vs. Modules?

| Scenario | Generally Suitable Choice | Why |
| --- | --- | --- |
| One script with 2–3 internal helper functions. | Dot-source `.ps1`. | Simple, minimal boilerplate, easy to read. |
| Multiple scripts sharing an API. | Script module `.psm1`. | Reusable with explicit exports. |
| Need private helpers and internal state. | Module. | Module session state and API exports. |
| Need publishing, versioning, and dependencies. | Module + `.psd1` manifest. | Metadata and version management. |
| Need classes/enums available at script parse time. | `using module` when appropriate. | Distinct from runtime `Import-Module`. |
| Only need to execute a standalone task. | `& './Task.ps1'` or `pwsh -File`. | Avoids loading definitions into caller scope. |
| Input file is JSON/CSV/config data. | Data parser, never dot-source. | Avoids executing data as code. |
| Tool runs in CI without globally installed modules. | Import via path beside script or vendor dependencies. | Reduces environment coupling. |
| Code originates from an untrusted source. | Do not execute until verified. | Both dot-sourcing and importing run code. |

**You do not have to pick strictly one across an entire project.** A `.psm1` module frequently dot-sources multiple helper files **internally inside the module** and exports a clean, narrow API externally.

## 39. Common Mistakes

| Symptom | Typical Cause | Fix |
| --- | --- | --- |
| `. .\lib.ps1` works from repo root, fails elsewhere. | Relative path resolves against CWD. | Use `Join-Path $PSScriptRoot ...` inside scripts. |
| `& .\lib.ps1` runs yet functions never appear in caller. | Call operator creates a separate script scope. | Use dot-sourcing when definitions belong in current scope. |
| Dot-source works yet variables/functions leak session-wide. | File executes in caller scope. | Switch to a module or dot-source in a tighter scope. |
| Library file prints text breaking JSON output. | Top-level code writes to Success pipeline. | Keep imports clean; declare functions and minimal init only. |
| `Get-LabGreeting` invokes the wrong function. | Name collision between local function and module export. | Use `Get-Command -All` and module-qualified commands. |
| Helper shows up in `Get-Command -Module ...`. | Default module export or overly broad export list. | Set explicit `Export-ModuleMember -Function` and matching manifest. |
| `Import-Module` fails to find module though folder exists. | Folder is outside `PSModulePath` or layout is wrong. | Import by direct path or install into proper module layout. |
| `Export-ModuleMember` errors when dot-sourcing `.ps1`. | Export cmdlet used outside module context. | Keep exports in `.psm1`, never in standalone helper files. |
| Re-importing with `-Force` leaves side effects behind. | Reloading does not undo external mutations. | Test in fresh process; design explicit cleanup. |
| `Remove-Module` leaves module files on disk. | Unloading from session is not uninstalling. | Manage package/file removal through separate workflow. |
| `using module` fails inside a function. | Parse-time statement with placement restrictions. | Place at top of script or use runtime `Import-Module` for functions. |
| `$PSScriptRoot` is empty at interactive prompt. | No script file execution context. | Run inside a `.ps1` file or pass root explicitly. |
| Script works only on developer laptop. | Relies on user profile, global modules, or version differences. | Use `-NoProfile`, declare dependencies, test in clean env. |
| Dot-sourcing module helpers from a public writable folder. | Untrusted code may execute at import time. | Load only reviewed files from access-controlled directories. |
| PowerShell script reports success though native tool failed. | Did not check `$LASTEXITCODE` after native call. | Capture and classify exit code right away per tool contract. |

## 40. Self-Check Exercises

### Exercise 1 — Dot-Source Syntax

**Question:** In PowerShell, how does `. .\Shared.ps1` differ from `.\Shared.ps1`?

**Answer:** `. .\Shared.ps1` has the dot operator followed by whitespace, running the file in the current scope. `.\Shared.ps1` is a relative path to **execute** the script, not dot-sourcing.

### Exercise 2 — Call Operator

**Question:** Why can `& './Shared.ps1'` run fine while functions declared inside do not exist in the caller scope afterward?

**Answer:** The script runs in its own script scope; local functions are not retained in the caller scope. Use dot-sourcing when you want definitions added to the current scope.

### Exercise 3 — `$PSScriptRoot`

**Question:** A `Main.ps1` file lives in `C:\Work\ReportApp` but is invoked from `C:\Temp`. How should it find `lib/Greeting.ps1` beside the script?

**Answer:**

```powershell
$library = Join-Path $PSScriptRoot 'lib/Greeting.ps1'
. $library
```

### Exercise 4 — Function Scope

**Question:** Does dot-sourcing a file inside a function body automatically make the new functions global?

**Answer:** No. It executes in the scope at the dot-sourcing site—here, normally the function's scope.

### Exercise 5 — Modules vs. Dot-Sourcing

**Question:** What is the key difference between `. './Shared.ps1'` and `Import-Module './MessageTools.psm1'`?

**Answer:** Dot-sourcing executes code in the current scope; `Import-Module` loads a module with its own module session state and exported API. Both can execute top-level code.

### Exercise 6 — Private Helpers

**Question:** A module contains `Get-LabGreeting` and `Format-LabLabel`. How do you export only the first function?

**Answer:**

```powershell
Export-ModuleMember -Function 'Get-LabGreeting'
```

Place this inside `.psm1` and keep the manifest consistent if one exists.

### Exercise 7 — Module Import Path

**Question:** A module sits alongside a script, not in `PSModulePath`. Must you modify `PSModulePath` globally?

**Answer:** No. You can import via the `.psm1` or `.psd1` file path computed from `$PSScriptRoot`.

### Exercise 8 — Checking Exports

**Question:** Which command inspects commands exported from `MessageTools`?

**Answer:**

```powershell
Get-Command -Module 'MessageTools'
```

### Exercise 9 — Command Collisions

**Question:** When two modules export a `Get-LabGreeting` function, how do you invoke the one from `MessageTools`?

**Answer:**

```powershell
MessageTools\Get-LabGreeting -Name 'Lan'
```

Also use `Get-Command -All` to investigate command precedence.

### Exercise 10 — Module Manifests

**Question:** What are `RootModule` and `FunctionsToExport` in `.psd1` used for?

**Answer:** `RootModule` specifies the primary module file; `FunctionsToExport` declares/filters the list of functions exposed under the manifest rules.

### Exercise 11 — `Remove-Module`

**Question:** Does `Remove-Module MessageTools` delete the `.psm1` file or revert files overwritten by the module?

**Answer:** No. It unloads the module from the session per PowerShell rules; it neither uninstalls files nor rolls back external side effects.

### Exercise 12 — `using module`

**Question:** When is `using module` more appropriate than `Import-Module`?

**Answer:** Specifically when PowerShell classes or enums from the module must be available at script parse time. For ordinary functions and cmdlets, `Import-Module` suffices in most scenarios.

### Exercise 13 — Execution Policy

**Question:** Should you automatically run `Set-ExecutionPolicy Unrestricted` when a file downloaded from the Internet fails to run?

**Answer:** No. Verify origin, contents, permissions, and organizational policy. Execution policy is not a security boundary and should not be bypassed indiscriminately.

### Exercise 14 — Output on Import

**Question:** Why shouldn't a library file run `Write-Output 'Loading...'` at top level if the caller emits JSON?

**Answer:** That text line enters the Success pipeline, mixes into the JSON data, and breaks the output contract.

### Exercise 15 — Function Output vs. Exit Code

**Question:** Does `return 42` in a PowerShell function set the native `$LASTEXITCODE` to `42`?

**Answer:** No. `return` emits a value through the pipeline/function scope; `$LASTEXITCODE` holds exit codes from native commands or specific script contexts.

### Exercise 16 — Test Isolation

**Question:** Why can running `pwsh -NoProfile -File ./Test-Module.ps1` be more reliable than testing inside a session that already imported several modules?

**Answer:** It starts a fresh session/process, avoiding dependence on previously loaded functions/modules or user profile customizations. If targeting Windows PowerShell 5.1, test in that runtime too for compatibility.

## 41. Pre-Publish Checklist for Libraries and Modules

- [ ] Did I choose **dot-sourcing**, `&`, or `Import-Module` appropriately for the intent?
- [ ] Am I using `$PSScriptRoot` or an explicit root instead of an arbitrary CWD?
- [ ] Does the library file avoid top-level code with unwanted side effects?
- [ ] Could dot-sourcing leak variables or functions unexpectedly into caller scope?
- [ ] Is the module's public API explicitly exported and tested?
- [ ] Are helpers and private state kept inside the module rather than global scope?
- [ ] Are there any command name collisions with existing cmdlets or modules?
- [ ] Does `Get-Command -Module` list only the intended public commands?
- [ ] Does the module include version, manifest, and required modules when distributed?
- [ ] Do scripts load dependencies explicitly rather than relying on personal profiles or `PSModulePath`?
- [ ] Have I tested on both PowerShell 5.1 and PowerShell 7 if both must be supported?
- [ ] Have I verified source code/modules are trusted and stored in write-protected locations?
- [ ] Do tests check import failures, missing files, and native exit statuses?
- [ ] Have I avoided treating `-Force`/`Remove-Module` as a side-effect rollback?
- [ ] Were tests run in a clean session with `-NoProfile`?
- [ ] Do error messages and outputs preserve the contract expected by callers and CI?

## 42. Brief Comparison with Bash/POSIX Shell

In POSIX shell:

```sh
. ./library.sh
```

In Bash, you also have:

```bash
source ./library.sh
```

These commands execute a file's contents in the current shell environment, conceptually similar to PowerShell dot-sourcing. However, **scoping, variables, functions, modules, and file-loading rules differ from PowerShell**.

Key points to remember:

| Aspect | POSIX `sh` / Bash | PowerShell |
| --- | --- | --- |
| Load source into current shell | `. ./file.sh`; Bash also has `source`. | `. './file.ps1'`. |
| Execute script as task | `sh ./file.sh`, `./file.sh` per permissions/shebang. | `& './file.ps1'`, `pwsh -File`. |
| Built-in language module model | No uniform module system like PowerShell in POSIX shell. | `.psm1`, `.psd1`, `Import-Module`, API exports. |
| Passing data between commands | Typically **byte/text streams** via pipes. | Typically **.NET objects** between cmdlets. |
| Exit codes | `$?` is numeric status of last command. | `$?` Boolean; `$LASTEXITCODE` for native codes. |
| Script file location | `$0` / Bash `BASH_SOURCE`, with caveats. | `$PSScriptRoot`, `$PSCommandPath` in script context. |

**Never equate the two systems** merely because both start commands with a dot. When porting code between shells, re-verify scope, quoting, I/O streams, module discovery, and exit statuses.

## 43. Summary

**Dot-sourcing** with `. './Library.ps1'` loads **PowerShell code into the current scope**. It is convenient for small helper libraries, yet it can also modify the caller's variables, functions, location, and preferences. The `&` operator **executes a script** in its own scope, fitting files that represent complete tasks.

**PowerShell modules** (`.psm1`, optionally paired with a `.psd1` manifest) package reusable functionality with **module session state**, **exported public APIs**, version metadata, and discovery/loading mechanics. Dot-sourcing remains useful **inside a module** to organize code across helper files, while callers consume the exported commands.

In practice, resolve load paths via `$PSScriptRoot` or an explicit root, import only trusted code, minimize load-time side effects, check for command collisions, and test modules in clean sessions before deploying to CI/CD.

Choosing properly among `.`, `&`, and `Import-Module` gives your script suite **clear boundaries, stronger reuse, easier testing, and safer maintenance**.
