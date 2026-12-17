# Cmdlets, Functions, Aliases, Scripts, and Native Applications

When you type a command name in PowerShell, you may be invoking a **cmdlet**, a **PowerShell function**, an **alias**, a **`.ps1` script**, or a **native application** such as `git.exe`, `python.exe`, or `cmd.exe`. All of these command types can appear on the same input line, yet they **do not share the same way of accepting parameters, processing data, reporting errors, or sharing state**.

For example, `ls` in a PowerShell session may be an alias for `Get-ChildItem` rather than the GNU `ls` program; `where` may be an alias for `Where-Object` rather than Windows `where.exe`. Using `return 7` inside a PowerShell function is also **not equivalent** to `return 7` in a Bash function. And `git status` requires checking the native exit code differently from `Get-Item -ErrorAction Stop`.

This lesson belongs to the **PowerShell** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The goal is to distinguish the five command types, understand command lookup and `PATH`, grasp how data flows through the **object** pipeline, write safe functions and scripts, invoke external executables with accurate arguments, classify errors via `try/catch`, `$?`, and `$LASTEXITCODE`, and compare against Bash/CMD for testable automation.

## 1. Map of the Five Command Types

| Type | Common Examples | Implemented By | Primary Data/Result Channel |
| --- | --- | --- | --- |
| **Cmdlet** | `Get-ChildItem`, `Get-Item`, `Where-Object` | PowerShell command component, typically written in .NET and packaged in a module. | PowerShell parameters, success pipeline containing **objects**, error records/streams. |
| **Function** | `function Get-Report { ... }` | PowerShell script block defined by a user/module. | Can declare `param`, `process`, emit objects through the pipeline, `throw`. |
| **Alias** | `gci` for `Get-ChildItem` in many sessions | An **alternate name** pointing to another command. | An alias itself has no arbitrary processing body or fixed argument list. |
| **Script** | `.\scripts\audit.ps1` | PowerShell code file executed by the interpreter. | Parameters, script scope, output streams, errors/exit depending on execution context. |
| **Native application** | `git.exe`, `cmd.exe`, `python.exe`, `grep` if installed | Executable external to PowerShell. | **argv**, program-specific stdin/stdout/stderr, **numeric exit code**. |

Crucially, **the same name** can exist under multiple types. PowerShell follows **command discovery and precedence** rules to choose the execution target. Without identifying the target, you cannot be certain whether, for instance, `-Path`, `--help`, `/?`, or `-ErrorAction` applies.

```mermaid
flowchart TD
    A["User enters command name"] --> B["PowerShell resolves command"]
    B --> C["Alias"]
    B --> D["Function"]
    B --> E["Cmdlet"]
    B --> F["Script .ps1"]
    B --> G["Native application"]
    C --> H["Target command of alias"]
    D --> I["PowerShell objects/streams"]
    E --> I
    F --> I
    G --> J["argv + stdin/stdout/stderr + exit code"]
    J --> K["PowerShell converts output and receives status"]
```

The diagram illustrates the command branches that can be discovered, **not the order in which each type is always invoked**; the resolution order is explained in the next section.

### 1.1. Check the Environment First

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PSVersionTable.Platform
```

The returned properties depend on version and operating system; `Platform` may be absent or behave differently between Windows PowerShell 5.1 and PowerShell 7+. Do not assume every PowerShell runs on Windows: **PowerShell 7+** can run on Linux/macOS, while **Windows PowerShell 5.1** has different features and platform characteristics.

## 2. Discovering Command Types with `Get-Command`

Before executing a command whose source is uncertain, use:

```powershell
Get-Command Get-ChildItem
Get-Command Get-ChildItem -All
Get-Command Get-ChildItem -Syntax
```

`Get-Command` returns a **command description object**. Depending on the type, you can inspect properties such as `Name`, `CommandType`, `Source`, `Definition`, `Path`, or `ModuleName`.

```powershell
Get-Command -Name Get-ChildItem -All |
    Select-Object Name, CommandType, Source, Definition
```

`-All` lets you see commands sharing the same name, including those **shadowed** by a higher-precedence command. `-Syntax` is useful for inspecting cmdlet/function syntax; details vary by command.

### 2.1. Common `CommandType` Values

| `CommandType` | Meaning in Results |
| --- | --- |
| `Cmdlet` | PowerShell cmdlet. |
| `Function` | Function defined in a session, script, or module. |
| `Alias` | Alternate name for another command. |
| `ExternalScript` | Script file executed by PowerShell such as `.ps1`. |
| `Application` | Native executable found via the command discovery mechanism. |
| `Filter` | A PowerShell command form related to functions/filters. |

You can list currently available commands by type:

```powershell
Get-Command -CommandType Cmdlet, Function |
    Select-Object -First 10 Name, CommandType

Get-Command -CommandType Application |
    Select-Object -First 10 Name, Source
```

Results vary across machines, loaded modules, and `PATH`. Do not assume `git`, `python`, `curl`, or any specific tool is installed.

### 2.2. Precedence Rules on Name Collisions

In PowerShell, when invoking an **unqualified name (without a path)** and multiple commands compete, the typical precedence order is:

1. **Alias**
2. **Function**
3. **Cmdlet**
4. **External commands** such as scripts and executables, according to their respective search rules.

This is a useful mental model, though there are subtleties regarding imported/autoloaded commands, module commands, extensions, paths, and full qualification. **Do not assume you can determine every situation solely from the precedence list.** `Get-Command -All` is the verification tool on the real machine.

```powershell
Get-Command -Name where -All
Get-Command -Name where.exe -All
```

In many Windows PowerShell sessions, `where` is an alias for `Where-Object`, whereas `where.exe` is the Windows utility for locating files/executables. Calling the wrong name can cause the pipeline to behave completely differently.

### 2.3. Avoid Name Collisions with Important Commands

Suppose you write:

```powershell
function Get-Item {
    'My custom function'
}
```

This function can **shadow the `Get-Item` cmdlet** in unqualified calls, causing unpredictable consequences for other scripts in the session. This is a **collision example and should not be defined in a real working session**.

If you need to call a cmdlet belonging to a specific module, PowerShell provides the **module-qualified command name** syntax:

```powershell
Microsoft.PowerShell.Management\Get-Item -LiteralPath .
```

Qualifying by module reduces confusion with colliding aliases/functions. It does not replace verifying which module is loaded and whether the module source is trusted.

### 2.4. Aliases and Native Applications with the Same Name

One session may have a `curl` alias pointing to `Invoke-WebRequest`, while another runs the native `curl.exe` program. Differences across versions and configurations can cause options like `-H`, `--data`, `-OutFile`, or response handling to be misinterpreted.

Before copying examples from Bash/CMD:

```powershell
Get-Command curl -All
Get-Command curl.exe -All
```

If you intend to use a native executable on Windows and it actually exists, **calling the executable name explicitly** reduces ambiguity. However, multiple copies of `curl.exe` may also exist in `PATH`, so you still need to check `Source`/path.

## 3. Cmdlets: PowerShell Commands Working with Objects

Cmdlets usually follow a **Verb-Noun** naming pattern, for example:

```powershell
Get-ChildItem
Get-Item
Get-Process
Set-Location
Where-Object
Select-Object
```

Many cmdlets accept **named parameters** that PowerShell's binder can validate and convert by type.

```powershell
Get-ChildItem -LiteralPath . -File |
    Select-Object Name, Length
```

Here `Get-ChildItem` returns **file objects**, rather than printing a text table as a mandatory intermediate step. `Select-Object` selects properties on those objects. Only when display is needed does the host format the output.

### 3.1. Cmdlets Are Not Executables Looked Up via `PATH`

`Get-ChildItem` does not require `Get-ChildItem.exe` to exist in `PATH`. It is resolved through PowerShell's command/module mechanism. An `.exe` file, by contrast, is located via paths and platform-appropriate command lookup.

Therefore, an error saying `Get-ChildItem` is not found may relate to modules/session/command shadowing, while an error saying `git` is not found may relate to installation, `PATH`, or executable name.

### 3.2. Named Parameter Syntax

```powershell
Get-ChildItem -LiteralPath . -File -Force
```

- `-LiteralPath`: treats the path **literally**, without applying wildcard interpretation like `-Path` on commands that support it.
- `-File`: filters to file items on a supporting file-system provider.
- `-Force`: alters inclusion of hidden items or special attributes depending on the provider.

**Do not assume** every cmdlet shares the same `-LiteralPath`, `-File`, and `-Force` parameters. Read the help for the specific cmdlet and parameter set.

### 3.3. Object Data Flowing Through the Pipeline

```powershell
Get-ChildItem -LiteralPath . -File |
    Where-Object { $_.Length -gt 0 } |
    Sort-Object Length -Descending |
    Select-Object -First 5 Name, Length
```

Explanation:

1. `Get-ChildItem` emits objects representing files.
2. `Where-Object` keeps only files with `Length` greater than 0.
3. `Sort-Object` sorts based on the `Length` property.
4. `Select-Object` selects the first five objects and the desired properties.

Data passing between cmdlets **is not text formatted into columns and then re-parsed**. This matters when pathnames contain spaces or when numeric comparisons are needed instead of string comparisons.

### 3.4. Discover Properties Instead of Guessing

```powershell
Get-Item -LiteralPath . | Get-Member
Get-Process | Select-Object -First 1 | Get-Member
```

`Get-Member` reveals an object's type, properties, and methods. Not every object has `Length`, `Name`, `Path`, or `ExitCode` with the same meaning.

Note that `Get-Process` observes system processes; a process being present does not prove your job has completed or that you have permission to manage it.

## 4. Cmdlet Help Lookup and Parameter Binding

PowerShell provides structured help:

```powershell
Get-Help Get-ChildItem
Get-Help Get-ChildItem -Syntax
Get-Help Get-ChildItem -Examples
Get-Help Get-ChildItem -Parameter LiteralPath
```

When you do not know the actual set of parameters:

```powershell
(Get-Command Get-ChildItem).Parameters.Keys
```

Commands may have different **parameter sets**; some parameters are valid individually but cannot be combined in the same call. `Get-Help -Full` or `Get-Command -Syntax` helps uncover these constraints.

### 4.1. Positional and Named Arguments

```powershell
Get-Item .
Get-Item -LiteralPath .
```

Some cmdlets support **positional parameters**, but for maintainable code, named parameters are usually clearer, especially when there are multiple parameters and data types.

In PowerShell, quotes protect strings containing spaces:

```powershell
Get-Item -LiteralPath '.\project data\input.txt'
```

The path above is an **example**; do not assume the file exists.

### 4.2. `-Path` May Interpret Wildcards, `-LiteralPath` Does Not

A file named `report[1].txt` contains square brackets. With cmdlets supporting wildcards, `-Path 'report[1].txt'` may be interpreted as a wildcard pattern rather than a literal name. `-LiteralPath` specifies not to interpret wildcards under the corresponding provider semantics.

Do not translate path quoting in Bash into a belief that PowerShell's `-Path` is always literal: **shell quoting** and **parameter wildcard parsing** are two separate layers.

### 4.3. `-WhatIf` and `-Confirm`

Some state-changing cmdlets support **common parameters** or the `ShouldProcess` mechanism such as `-WhatIf` and `-Confirm`:

```powershell
# Use only when the target cmdlet actually supports -WhatIf.
Get-Help Remove-Item -Parameter WhatIf
```

Do not assume every cmdlet/function supports `-WhatIf`; a custom function must be designed with `SupportsShouldProcess` to support it properly. `-WhatIf` is also not a sandbox replacing code review, access control, and backups.

## 5. Functions: Defining Behavior in PowerShell

A simple function:

```powershell
function Say-Hello {
    param(
        [string]$Name
    )

    "Xin chào, $Name"
}

Say-Hello -Name 'Lan'
```

The function is named `Say-Hello`, declares the `Name` parameter, and **emits a string to the success pipeline**. Unlike Bash, where you need `echo`/`printf` to produce output, in PowerShell an uncaptured or unsuppressed expression can become output.

### 5.1. A Function Should Have a Clear Contract

Before defining a function, determine:

- **Inputs:** named parameters, declared positional parameters, or pipeline objects.
- **Types:** string, integer, file object, or custom object?
- **Outputs:** which objects are emitted to the success pipeline?
- **Errors:** `throw`, `Write-Error`, `-ErrorAction`, or a business-status object?
- **Side effects:** modifying process environment, writing files, calling executables, or mutating scopes?
- **Reporting policy:** pure data function or workflow orchestrator function?

Do not name a function `Get-*` if it automatically **deletes data** or deploys infrastructure without stating the impact. Verb-Noun is a naming convention to help readers predict behavior, not a security guarantee.

### 5.2. `return` in PowerShell Is Not Like Bash

```powershell
function Get-Number {
    1
    return 2
}

Get-Number
```

The function above can emit **both `1` and `2`** into the success pipeline. `return 2` exits the function body and emits the value `2`; it does **not** set a numeric exit status of 2 like `return 2` in a Bash function.

Comparison:

| Behavior | Bash Function | PowerShell Function |
| --- | --- | --- |
| `return 2` | Function status `2`, not a data value. | Emits value `2` and exits the function. |
| Data to caller | Typically stdout, FD, caller variable by contract. | Objects on the success pipeline. |
| Typical errors | Nonzero exit status, stderr, trap. | Error records, terminating/non-terminating errors, exceptions. |
| Exit entire script/process | `exit N` at orchestrator point. | `exit N` at script/process depending on context; not function `return`. |

If a function must **return exactly one object**, avoid leaving debug expressions, side-effect commands, or method return values unintendedly on the pipeline.

### 5.3. Suppress Unwanted Extra Output

```powershell
function Set-DemoList {
    $items = [System.Collections.Generic.List[string]]::new()

    [void]$items.Add('alpha')
    [void]$items.Add('beta')

    return $items.ToArray()
}
```

`List.Add` returns void, so `[void]` here illustrates the rule of explicitly discarding output; for methods that actually return a value, `[void]`, `$null = ...`, or `| Out-Null` can help prevent output contamination.

When an expression returns an array, PowerShell may **enumerate its elements** into the pipeline. If the caller needs an array as **a single object**, you must explicitly design for `Write-Output -NoEnumerate`, a unary comma, or an appropriate object wrapper. Do not assume `return $array` always keeps the entire array as one record.

## 6. Advanced Functions: A Cmdlet-Like Experience

PowerShell supports **advanced functions** with `[CmdletBinding()]` and parameter metadata:

```powershell
function ConvertTo-Stage {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [ValidateSet('dev', 'test', 'prod')]
        [string]$Stage
    )

    $Stage.ToLowerInvariant()
}
```

Call:

```powershell
ConvertTo-Stage -Stage 'TEST'
```

On common PowerShell versions, `[ValidateSet()]` validates the allowed values and parameter binding. `$Stage.ToLowerInvariant()` emits the normalized string to output.

Benefits:

- **Named parameters** and type validation.
- **Common parameters** such as `-Verbose`, `-Debug`, and `-ErrorAction`.
- Integration with the pipeline, verbose messages, and help.
- Ability to structure `begin`, `process`, and `end` blocks for pipeline input.

### 6.1. `begin`, `process`, and `end` for Pipeline Input

```powershell
function Measure-PositiveNumber {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipeline = $true)]
        [int]$Number
    )

    begin {
        $count = 0
    }

    process {
        if ($Number -gt 0) {
            $count++
        }
    }

    end {
        [pscustomobject]@{ PositiveCount = $count }
    }
}

1, -2, 3, 0 | Measure-PositiveNumber
```

`process` typically executes once per object bound from the pipeline; `begin` and `end` are suited for initialization/aggregation. This is an object-pipeline processing function, not a loop reading text lines from stdin like a traditional shell filter.

### 6.2. Validate Input Before Causing Side Effects

```powershell
function Assert-AllowedStage {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateSet('dev', 'test', 'prod')]
        [string]$Stage
    )

    return $Stage
}
```

This function only validates and emits data without touching files. A function that **performs a deployment** should separate input validation from applying changes and provide `-WhatIf`/`ShouldProcess` where appropriate.

### 6.3. Use Objects Instead of Column-Formatted Strings

```powershell
function Get-FileSummary {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateNotNullOrEmpty()]
        [string]$LiteralPath
    )

    $file = Get-Item -LiteralPath $LiteralPath -ErrorAction Stop

    if ($file.PSIsContainer) {
        throw "Expected a file, got a directory: $LiteralPath"
    }

    [pscustomobject]@{
        Name     = $file.Name
        Bytes    = $file.Length
        FullName = $file.FullName
    }
}
```

The function returns an object with `Name`, `Bytes`, and `FullName` properties. The caller can use:

```powershell
# Run only if the example path exists.
Get-FileSummary -LiteralPath '.\example.txt' |
    Select-Object Name, Bytes
```

`Get-Item -ErrorAction Stop` turns the corresponding non-terminating error into a terminating error so the caller can `catch` it. **Do not use `Format-Table` inside a data function**; format only at the final display layer of the pipeline.

## 7. Function and Variable Scopes in PowerShell

Scoping in PowerShell is not the same as Bash's `local` or dynamic scoping, despite some similarities in name lookup.

PowerShell commonly has scopes such as:

- **Global:** available across the broader PowerShell session, though unintended effects require caution.
- **Script:** state belonging to a script/module depending on context.
- **Local:** current scope of a function/script block.
- **Private:** rules restricting access to a name from child scopes.

Example:

```powershell
$Message = 'caller'

function Show-Message {
    $Message = 'inside-function'
    "Inside: $Message"
}

Show-Message
"Outside: $Message"
```

The function assigns the variable in its own function scope, so `$Message` in the caller **usually remains unchanged** by that assignment. However, a function can still **read variables from parent scopes** and can modify variables in other scopes using modifiers like `$global:...` or `$script:...`.

### 7.1. Do Not Implicitly Depend on Global Variables

Hard to test:

```powershell
function Get-ConfigName {
    $global:ConfigName
}
```

Clearer:

```powershell
function Get-ConfigName {
    param([string]$ConfigName)
    return $ConfigName
}

Get-ConfigName -ConfigName 'demo'
```

Passing dependencies as parameters makes the function contract readable and testable in a clean session without relying on global state loaded from a profile.

### 7.2. Functions in One Session Do Not Automatically Appear in Another

A function declared in PowerShell A is **not automatically shared** with PowerShell B or native processes. To reuse functions, place them in a **trusted script/module** and import or dot-source them by design. Environment variables also do not pass a PowerShell function to a child process as a directly callable object.

## 8. Aliases: Short Names, Not Parameter Macros

An alias in PowerShell maps a short name to a command; for example, some sessions have:

```powershell
Get-Alias -Name gci
Get-Alias -Name ls -ErrorAction SilentlyContinue
```

Do not assume `ls`, `curl`, or `wget` have identical aliases across Windows PowerShell 5.1, PowerShell 7+, and Linux/macOS systems. Inspect the actual session.

### 8.1. Create a Test Alias Scoped to the Session

```powershell
Set-Alias -Name listfiles -Value Get-ChildItem

Get-Command listfiles
```

`Set-Alias` can define or update an alias name in the appropriate scope. **Only do this with a test name that does not collide with an alias currently in use.**

You can verify with:

```powershell
Get-Alias -Name listfiles
```

If you created it yourself and no longer need it:

```powershell
Remove-Item Alias:listfiles
```

Do not run `Remove-Item Alias:...` on important aliases configured by the system or others without verifying ownership.

### 8.2. Aliases Do Not Store Arbitrary Parameters

Suppose you want to type `ll` to mean `Get-ChildItem -Force`. An alias pointing to `Get-ChildItem` **does not automatically store `-Force` as a fixed parameter**. Instead of trying to cram an entire command line into an alias, write a function:

```powershell
function Get-AllLocalItems {
    Get-ChildItem -LiteralPath . -Force
}

Get-AllLocalItems
```

When you need to pass parameters to a target command, a function is the proper wrapper layer. Do not use `Invoke-Expression` to simulate multi-word aliases with user input because it re-parses the string as code.

### 8.3. Aliases Suit Interactive Use Better Than Long-Lived Scripts

Aliases are convenient in the terminal but can be altered by profiles or modules. For maintainable scripts:

- Call full names such as `Get-ChildItem`, `Where-Object`, and `ForEach-Object`.
- Avoid relying on personal aliases like `gci`, `ls`, or `?`.
- If a name may collide with another command, verify with `Get-Command -All`.
- Do not assume an alias exists in CI sessions, containers, or other PowerShell versions.

## 9. `.ps1` Scripts: Running a PowerShell Code File

A PowerShell script typically has a `.ps1` extension. It can declare parameters, define functions, invoke cmdlets and native executables, and handle exit status.

Example `show-item.ps1` file that only reads metadata of a single file:

```powershell
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$LiteralPath
)

try {
    $item = Get-Item -LiteralPath $LiteralPath -ErrorAction Stop

    if ($item.PSIsContainer) {
        throw 'Input must be a file'
    }

    [pscustomobject]@{
        Name  = $item.Name
        Bytes = $item.Length
        Path  = $item.FullName
    }
}
catch {
    Write-Error -ErrorRecord $_
    exit 1
}
```

The provided file path is data; the script does not create or delete files. **You must save the code to an actual `.ps1` file** before calling it; this is a learning sample, not a script pre-existing in the reader's workspace.

### 9.1. Executing a `.ps1` via an Explicit Path

In PowerShell, when the file exists:

```powershell
.\show-item.ps1 -LiteralPath '.\input data.txt'
```

Or use the **call operator** `&`:

```powershell
$scriptPath = '.\show-item.ps1'
& $scriptPath -LiteralPath '.\input data.txt'
```

`&` tells PowerShell to **invoke** the command represented by an expression or a path stored in a variable. If you only type `$scriptPath`, PowerShell usually **prints the string value** instead of executing it.

Do not confuse **PowerShell's `&`** with **Bash's background `&`**. In PowerShell, `&` in the call-operator position means **invoke**, not "put the process in the background" as in Bash.

### 9.2. The Current Directory Usually Requires `.\` or `./`

By default, PowerShell does not run executables/scripts in the current directory **by bare name alone** if that directory is not in the command search path. Thus:

```powershell
.\show-item.ps1
```

differs from:

```powershell
show-item.ps1
```

The second call may fail to find the file in the CWD. Specifying `.\` also prevents accidentally running a **same-named** executable elsewhere in `PATH`.

Quoting is required for paths containing spaces, for example:

```powershell
& '.\scripts\report monthly.ps1' -LiteralPath '.\sample.txt'
```

The path is only an example; real invocation requires the script/file to exist.

### 9.3. Script Scope When Invoked with `&`

When calling:

```powershell
& .\show-item.ps1 -LiteralPath '.\sample.txt'
```

PowerShell executes the script in an appropriate **script scope**, so script-local variables/functions normally do not persist in the caller after the script returns.

However, **this is not a sandbox**: a script can still write files, make network calls, modify `$env:PATH`, set global variables, or perform other actions permitted by the account. Scope only governs how PowerShell names/variables are resolved, not filesystem access permissions.

## 10. Dot-Sourcing: Running a Script in the Current Scope

In PowerShell, **dot-sourcing** syntax uses a dot followed by a space:

```powershell
. .\trusted-functions.ps1
```

It executes the file in the **current scope**, so functions defined inside remain available after the file finishes.

Compare:

```powershell
& .\trusted-functions.ps1
. .\trusted-functions.ps1
```

| Invocation | Typical Scope | Effect |
| --- | --- | --- |
| `& .\file.ps1` | Separate script scope per PowerShell context. | Script-local variables/functions generally do not remain in caller. |
| `. .\file.ps1` | Caller's scope. | Functions, variables, and state changes can persist in caller. |
| `pwsh -File .\file.ps1` | **New PowerShell process** when `pwsh` is available. | Child environment is separate from parent; produces process exit code. |

**Dot-sourcing executes code with the privileges of the current session**, not "static data import." Never dot-source an untrusted file just to load functions; it can call `exit`, alter `PATH`, delete files, or overwrite variables/traps.

### 10.1. When to Use a Module Instead of Dot-Sourcing?

When you have many functions, versioning, a manifest, dependencies, and explicit import needs, a **PowerShell module** is usually easier to manage than dot-sourcing a batch of `.ps1` files.

```powershell
Get-Module
Get-Module -ListAvailable
```

For an installed and trusted module:

```powershell
Import-Module -Name Microsoft.PowerShell.Management
```

This is an example built-in PowerShell module; `Import-Module` can alter command discovery in the session, though it **does not by default grant permission to install new packages**. Do not import unfamiliar modules or load code from unverified sources.

## 11. Native Applications: Executables External to PowerShell

A native application is an executable program outside PowerShell. On Windows this can be an `.exe`, `.com`, or an appropriate command wrapper/launcher; on Linux/macOS it is an executable with run permission, including ELF/Mach-O binaries or scripts with a valid shebang.

PowerShell **does not automatically understand option semantics** for a native command. It prepares arguments and standard streams, and the target program parses them according to its own rules.

An example available on almost all Windows systems:

```powershell
& $env:ComSpec /d /c 'echo Native CMD child'
```

`$env:ComSpec` typically points to `cmd.exe`. This line launches a **child CMD** process, using `/d` to disable AutoRun per CMD rules and `/c` to run the command and exit. This is a **Windows example**; do not assume `$env:ComSpec` exists on Linux/macOS.

### 11.1. Seeing the Difference Between a Cmdlet and a Native Command

Cmdlet:

```powershell
Get-ChildItem -LiteralPath .
```

Native Windows command:

```powershell
& $env:ComSpec /d /c 'dir'
```

Although both serve the goal of "listing a directory," they differ:

- `Get-ChildItem` emits **objects**; downstream stages can inspect `Length`, `LastWriteTime`, and `PSIsContainer`.
- `cmd.exe /c dir` typically prints **text**, formatted by CMD, locale, and command options.
- `Get-ChildItem` errors belong to the **PowerShell error records** model.
- Errors from `cmd.exe` require inspecting the **native exit code** and stderr according to the program's semantics.

Do not parse `dir` text into filenames by splitting on whitespace when `Get-ChildItem` can be used.

### 11.2. Storing an Executable Path in a Variable Before Calling It

```powershell
$exe = Join-Path $env:SystemRoot 'System32\where.exe'

if (Test-Path -LiteralPath $exe -PathType Leaf) {
    & $exe 'cmd.exe'
    $nativeStatus = $LASTEXITCODE
    "Native exit status: $nativeStatus"
}
```

This is a Windows-only sample looking up an executable. `& $exe` **does not execute an arbitrary shell expression string**: the path is treated as the program name, and arguments are passed separately.

Note that merely residing in `System32` does not guarantee a process cannot be subverted in a compromised environment; sensitive tasks still require software trust policies.

### 11.3. Difference Between an Application and a Script Wrapper

In a toolchain, the name `tool` might resolve to:

- A true native executable.
- A `.cmd`/`.bat` wrapper on Windows.
- A `.ps1` script.
- A user-defined PowerShell alias/function.
- A module cmdlet of the same name.

These forms differ in argument parsing, quoting, and exit status. Run:

```powershell
Get-Command tool -All
```

in an environment where `tool` is installed to **inspect the actual target**, rather than guessing from the name.

## 12. Passing Arguments Accurately to Native Commands

In PowerShell, a call like:

```powershell
& $exe $arg1 $arg2
```

passes through the PowerShell parser **before** arguments are handed to the target process. When the target program parses its own command line/argv, there is an additional layer of interpretation. This is the source of many bugs when data contains spaces, quotes, backslashes, or characters with special meaning to CMD.

### 12.1. Use a Separate Argument Array

```powershell
$arguments = @(
    '--name'
    'file with spaces.txt'
    '--mode'
    'test'
)

# Only invoke if the executable has been verified.
# & $exe @arguments
```

`@arguments` performs **array splatting** for positional arguments. It saves you from concatenating the whole list into a manually spaced string.

**Important:** the target program still interprets `--name` and `--mode` by its own rules; an array does not automatically validate option correctness. On Windows, converting an argument list into a native executable's command line has details that depend on PowerShell version and passing mode.

### 12.2. PowerShell Quoting Differs from CMD and Bash Quoting

In PowerShell:

```powershell
$literal = 'file with spaces.txt'
$expanded = "File: $literal"
```

- Single quotes produce a literal string under PowerShell rules (with single-quote escaping via doubled single quotes).
- Double quotes allow variable/expression expansion under PowerShell syntax.
- Backtick `` ` `` is PowerShell's escape character, not backslash as in many Bash contexts.
- When calling `cmd.exe /c`, **CMD itself re-parses the command string**; `&`, `|`, `%`, `!`, `^`, and quotes can carry special meaning at the CMD layer.

Example with a path containing spaces:

```powershell
& 'C:\Program Files\Example\tool.exe' '--input' 'C:\Data Files\in.txt'
```

This is illustrative syntax; the executable may not exist. Quotes tell PowerShell to treat **the command path as one string** and each argument as one item, but they do not automatically solve every parsing rule of the native program.

### 12.3. Do Not Use `Invoke-Expression` to Call an Executable from Input

Avoid:

```powershell
# BAD EXAMPLE: can turn data into PowerShell code
Invoke-Expression "$exe $userInput"
```

If `$userInput` contains `;`, pipes, command substitution, or other PowerShell syntax, this can cause data to be **interpreted as code**. Never concatenate untrusted input into a command string and pass it to `Invoke-Expression`, even if the variable is named `safeArgs`.

Prefer:

```powershell
# $exe is a verified path, not an arbitrary command string.
& $exe @arguments
```

For executables with complex parsing requirements, consult the documentation for both the **PowerShell version** and the application; do not manually build quotes by repeatedly replacing quote characters.

### 12.4. Native Argument Passing Differences Across Versions

PowerShell 7.3+ includes improvements for native argument passing and the `$PSNativeCommandArgumentPassing` preference variable with platform-dependent modes (`Standard`, `Windows`, `Legacy` in supporting versions). Windows PowerShell 5.1 and older PowerShell releases have different legacy behavior, especially for empty arguments and embedded quotes.

Therefore:

- If a script must run on both **Windows PowerShell 5.1** and **PowerShell 7+**, test cases with quotes, empty strings, trailing spaces, and complex paths.
- For `.bat`/`.cmd`, PowerShell 7 may use compatibility mode depending on version rules.
- Do not claim an `& $exe ...` call transmits identical bytes across all Windows/Unix environments.
- Avoid passing secrets in command-line arguments if the application supports a safer channel; process arguments can be observed by tools with appropriate privileges.

## 13. Executing a Native Command and Checking `$LASTEXITCODE`

Native executables typically report results via a **process exit code**. In PowerShell, `$LASTEXITCODE` stores the exit code of the most recent native application according to PowerShell rules.

Safe Windows example:

```powershell
& $env:ComSpec /d /c 'exit /b 7'
$code = $LASTEXITCODE

"Native exit code = $code"

if ($code -ne 0) {
    "Native application failed"
}
```

Under normal circumstances, `$code` is `7`. **Capture it immediately** after the native command, before another native invocation can overwrite the value.

### 13.1. `$?` Is Not `$LASTEXITCODE`

| Variable | Typical Type/Meaning | When to Use |
| --- | --- | --- |
| `$?` | Boolean: success status of the most recent PowerShell command/pipeline by context. | Quick check of a PowerShell call, though subject to context/version nuances. |
| `$LASTEXITCODE` | Integer status of the most recent native executable, or certain script runs per PowerShell rules. | **Classifying native command outcomes**. |

Do not use:

```powershell
& $env:ComSpec /d /c 'exit /b 7'
Write-Output 'Done'
if ($?) {
    'All succeeded'
}
```

to check a native command: `$?` after `Write-Output` typically reflects `Write-Output` itself, **not** the child CMD status. When you need the native code, save `$LASTEXITCODE` **immediately after** the call.

### 13.2. `$LASTEXITCODE` Can Retain an Old Value

A succeeding cmdlet such as `Get-Date` does not necessarily reset `$LASTEXITCODE`. Therefore, **never** use `$LASTEXITCODE` to infer the result of every cmdlet.

Reasonable pattern:

```powershell
try {
    $item = Get-Item -LiteralPath . -ErrorAction Stop
    "Found: $($item.FullName)"
}
catch {
    Write-Error -ErrorRecord $_
}
```

For cmdlets, use the **terminating/non-terminating error** model and `-ErrorAction` as appropriate.

### 13.3. When a Native Exit Code Represents a Business Outcome

Some CLIs use nonzero codes for normal outcomes such as "no match found," "changes present," or "condition not met." Do not automatically treat every nonzero code as an identical failure.

For instance, a search tool may use:

- `0`: match found.
- `1`: no match found.
- Other codes: error.

**You must read the exit-status documentation of the specific tool.** A PowerShell pipeline calling a native executable and classifying status must distinguish "no results" from I/O or syntax errors.

## 14. Terminating and Non-Terminating Errors in PowerShell

One difference from Bash/CMD: many cmdlets emit **non-terminating errors**, allowing the pipeline to continue. By contrast, `throw` or a terminating error transfers control to `catch` when an enclosing `try/catch` exists.

### 14.1. Use `-ErrorAction Stop` When Failing Fast

```powershell
try {
    $file = Get-Item -LiteralPath '.\missing-file.txt' -ErrorAction Stop
    "Found: $($file.FullName)"
}
catch {
    "Cannot read input: $($_.Exception.Message)"
}
```

The example assumes the file does not exist. `-ErrorAction Stop` forces the cmdlet's corresponding non-terminating errors to become terminating errors so `catch` can handle them.

**Do not treat `-ErrorAction Stop` as an option for native executables.** A native command parses `-ErrorAction` as its own argument or rejects it as invalid; it is not a common parameter of `git.exe`/`cmd.exe`.

### 14.2. `throw` and `Write-Error` Differ

```powershell
function Test-InputMode {
    param([string]$Mode)

    if ($Mode -notin @('dev', 'test', 'prod')) {
        throw "Invalid mode: $Mode"
    }

    return $Mode
}
```

`throw` creates a terminating error that the caller can `catch`. By contrast:

```powershell
Write-Error 'Something went wrong'
```

usually emits a **non-terminating error** by default under standard preferences/context. Callers may need `-ErrorAction Stop` or an explicit error mechanism to halt the workflow.

### 14.3. Do Not Assume `try/catch` Automatically Catches All Native Exit Codes

```powershell
try {
    & $env:ComSpec /d /c 'exit /b 7'
    'Native command finished'
}
catch {
    'PowerShell caught an error'
}
```

In many environments, exit code `7` **does not automatically become a terminating exception** for `catch` to handle. Newer PowerShell versions include preferences for native error handling, but **you should not rely on unverified defaults**.

Explicit pattern:

```powershell
& $env:ComSpec /d /c 'exit /b 7'
$code = $LASTEXITCODE

if ($code -ne 0) {
    throw "Native command failed with exit code $code"
}
```

If a **script** caller needs an exit code, decide `exit N` at the appropriate entry point; inside reusable functions, prefer `throw` or a well-defined result object.

## 15. Streams in PowerShell and Native Programs

PowerShell has logical streams:

| PowerShell Stream | Common Number | Examples |
| --- | --- | --- |
| **Success** | 1 | Objects emitted by `Write-Output` or expressions. |
| **Error** | 2 | Error records such as `Write-Error`. |
| **Warning** | 3 | `Write-Warning`. |
| **Verbose** | 4 | `Write-Verbose` when enabled. |
| **Debug** | 5 | `Write-Debug` when enabled. |
| **Information** | 6 | `Write-Information`, certain host output mechanisms. |

Example:

```powershell
function Get-DemoStatus {
    [CmdletBinding()]
    param()

    Write-Verbose 'Checking state'
    Write-Warning 'This is only a demonstration'

    [pscustomobject]@{
        Name = 'demo'
        Ok   = $true
    }
}

Get-DemoStatus -Verbose
```

The caller receives the object on the success pipeline. Warning and Verbose messages should not be mixed into data used for automation.

### 15.1. `Write-Host` Does Not Replace Structured Output

`Write-Host` targets display to the host (integrated with the information stream in modern PowerShell), not returning machine-processable objects.

If the caller needs to filter by property:

```powershell
[pscustomobject]@{ Name = 'demo'; Count = 3 }
```

is more useful than:

```powershell
Write-Host 'demo | 3'
```

Text lines force the caller to re-parse output, breaking easily when formatting or display language changes.

### 15.2. Redirection and Native Streams

PowerShell supports redirections such as:

```powershell
# Syntax example only; do not overwrite important files.
# & $exe @arguments > .\stdout.log 2> .\stderr.log
```

Operators like `1>`, `2>`, `2>&1`, and `*>` follow PowerShell stream semantics and do not always preserve objects/bytes like Bash. When native stdout/stderr enter PowerShell, conversion/encoding rules apply and have changed across versions, especially in PowerShell 7.4+ for certain redirection forms.

When you need **byte-exact binary output**, do not blindly use a text pipeline or `Out-File`; use appropriate binary redirection/process APIs and test against the target version. When logging, protect secrets and define permissions/retention before redirecting.

## 16. Same Pipeline, Yet Objects and Text Differ

PowerShell:

```powershell
Get-ChildItem -LiteralPath . -File |
    Where-Object Length -gt 0 |
    Measure-Object
```

PowerShell components exchange objects. `Measure-Object` receives objects and produces a statistics object.

When a native executable is in the pipeline:

```powershell
# Windows example
& $env:ComSpec /d /c 'echo alpha&echo beta' |
    Where-Object { $_ -match '^a' }
```

PowerShell can receive **text lines** from native stdout and filter them with regex. The string passed to `cmd /c` here is a CMD command string (`&` in CMD chains two commands), not Bash's background operator. This is a bounded example that only prints text.

### 16.1. Do Not Assume Native Output Automatically Becomes Strongly Typed Objects

If a native program prints:

```text
NAME SIZE
alpha 100
beta  20
```

PowerShell generally receives text, **not objects** with `NAME` and `SIZE` properties. Scripts needing structured data can prefer native commands supporting **JSON** or machine-readable formats, then parse with `ConvertFrom-Json` with error checking.

Even when using JSON, check the native exit status before trusting the output: a program may print partial data and then fail.

### 16.2. `Format-Table` Is for the Presentation Layer

```powershell
Get-ChildItem -LiteralPath . -File |
    Select-Object Name, Length |
    Format-Table
```

This pattern fits when **the final consumer is a human reading the terminal**. If the pipeline still needs to process data, do not place `Format-Table` in the middle: formatting commands emit **formatting objects** instead of the original file objects.

A library function should emit structured data; the **caller** decides whether to display a table, CSV, or JSON.

## 17. Running a Script vs. Launching an Executable in a New Process

A `.ps1` file can be executed in the **current PowerShell process** with `&`, which **differs** from spawning a new process:

```powershell
& .\show-item.ps1 -LiteralPath '.\sample.txt'
```

versus:

```powershell
pwsh -NoProfile -File .\show-item.ps1 -LiteralPath .\sample.txt
```

The second command only runs if `pwsh` (PowerShell 7+) is installed, creating **a new PowerShell process** with inherited environment depending on the launcher. On Windows PowerShell 5.1, the corresponding executable is typically `powershell.exe`.

### 17.1. Capturing the Exit Code of a Child PowerShell Process

If a script/process is actually run via `pwsh -File`, the calling shell observes the result through the native executable mechanism:

```powershell
# Illustration: use only when pwsh and the script actually exist.
# pwsh -NoProfile -File .\show-item.ps1 -LiteralPath .\sample.txt
# $code = $LASTEXITCODE
```

Do not over-infer from a script emitting an object or having `return 1`: the process exit code depends on `exit`, exceptions, and how PowerShell was invoked.

### 17.2. `Start-Process` Differs from `&`

On Windows, `Start-Process` can manage a process as an object and optionally wait:

```powershell
$process = Start-Process `
    -FilePath $env:ComSpec `
    -ArgumentList '/d', '/c', 'exit /b 7' `
    -PassThru `
    -Wait

"Process exit code = $($process.ExitCode)"
```

`& $exe args` runs a native command and typically **waits for it to finish within the running command line**. `Start-Process` launches a process managed via API and may not wait unless requested; with `-PassThru -Wait`, the caller reads `.ExitCode`.

Do not confuse `$LASTEXITCODE` from a recent direct native call with `.ExitCode` on a process object returned by `Start-Process`. For PowerShell jobs (`Start-Job`), `Wait-Job`/`Receive-Job` is yet another API.

## 18. Execution Policy and Trust for `.ps1` Files

On Windows, `.ps1` scripts may be governed by **PowerShell execution policy** across scopes such as Process, CurrentUser, LocalMachine, or Group Policy. You can inspect **read-only**:

```powershell
Get-ExecutionPolicy -List
```

Policies such as Restricted, RemoteSigned, AllSigned, and their scopes depend on version and platform. A script file may be blocked even when you provide the exact path.

Key points:

- **Execution policy is not a security boundary** sufficient to trust a script; it helps prevent accidental execution in common scenarios, not replace code review, signatures, and provenance checks.
- On Linux/macOS with PowerShell 7+, execution policy behavior does not match Windows registry policy.
- Do not change Machine policy, bypass policy, or modify Group Policy merely to run an unaudited example.
- `-NoProfile` only skips loading PowerShell profiles per command-line semantics; it does **not** disable all execution policies.

If a script is blocked, verify the file origin, organizational policy, and signing/approval process before running it. Do not automatically use policy-bypass commands without authorization.

## 19. Modules, `PSModulePath`, and `PATH`

Two easily confused variables:

| Name | Primarily Used to Locate | Examples |
| --- | --- | --- |
| **`PATH` / `Path`** | Native executables and certain OS command lookup mechanisms. | `git.exe`, `python.exe`, `cmd.exe`. |
| **`PSModulePath`** | Locations PowerShell searches for **modules** under import/autoload rules. | Modules providing cmdlets/functions. |

PowerShell:

```powershell
$env:Path
$env:PSModulePath
Get-Module -ListAvailable | Select-Object -First 10 Name, Version, Path
```

Values and path separators vary by operating system (Windows typically `;`, Unix typically `:`). Do not treat `PSModulePath` as if it were the executable `PATH` or vice versa.

### 19.1. `Import-Module` Alters Command Discovery

When a module is imported, its exported cmdlets/functions/aliases enter the session and affect how command names resolve. PowerShell also supports **module autoloading**, though not all modules are imported in every session.

To verify where a command comes from:

```powershell
Get-Command Get-ChildItem |
    Select-Object Name, CommandType, ModuleName, Source
```

Do not assume `Source` is always an executable file path. For a module cmdlet, `Source` may be the module name; for an application, it can be the file path.

### 19.2. Module Versions and Updates

If a command has an option on machine A but not on machine B:

1. Check PowerShell version/edition.
2. Check command type.
3. Check module name/version.
4. Check application version if native.
5. Read the installed help for that exact version.

**Do not install or update modules** just to run an exercise example; modules are executable code running in your session with corresponding privileges.

## 20. Comparison with Bash and CMD to Avoid Mistranslation

| Goal | PowerShell | Bash | CMD |
| --- | --- | --- | --- |
| List commands sharing a name | `Get-Command name -All` | `type -a name` | `where name` for executables, `help` for internals. |
| Define a function | `function Get-Thing { ... }` | `get_thing() { ...; }` | `call :label` in batch as a subroutine. |
| Alias | `Get-Alias`, `Set-Alias` | `alias`, `type` | No equivalent general shell alias system. |
| Execute script with interpreter | `& .\file.ps1` | `bash ./file.sh` (child Bash) or `./file.sh` via shebang | `call file.cmd` when calling from batch and returning. |
| Load code into current scope | `. .\file.ps1` | `source ./file.sh` or `. ./file.sh` | `call` follows batch rules, not the same scope model. |
| Call native with arguments | `& $exe @args` | `"$exe" "${args[@]}"` in Bash. | Invoke `program.exe` with CMD parser. |
| Native status | `$LASTEXITCODE` | `$?` immediately after command. | `%ERRORLEVEL%` or `if errorlevel N`. |
| Pipeline data | **Objects** for cmdlets/functions. | Byte streams over stdout/stdin. | Mostly text/byte streams via pipe. |
| Cmdlet/function errors | Error records, `try/catch`, `-ErrorAction Stop`. | Exit status, stderr, `trap`. | `ERRORLEVEL`, command checks. |
| Background & jobs | `Start-Job`, `Start-Process` by purpose. | `&`, `$!`, `wait`, job control. | `start`/`start /wait` per CMD. |

There is no exact one-to-one mapping:

- `&` at the start of a PowerShell invocation is the **call operator**; in Bash at the end of a command it is the **background operator**; in CMD it is typically a **command separator**.
- `return 1` in a PowerShell function emits data, whereas `return 1` in a Bash function sets status.
- `where` in PowerShell may be the `Where-Object` alias; in CMD `where` is an executable-lookup utility.
- `ls` in PowerShell may be the `Get-ChildItem` alias; in Bash it is typically native `ls`.
- `Get-ChildItem` emits objects; `ls -l` emits text. Do not parse PowerShell text using Bash logic when properties are available.

### 20.1. PowerShell Also Has Its Own Execution/Scope Semantics

`$env:NAME = ...` modifies the environment in the **current PowerShell process**; Bash's `export NAME=value` modifies exported variables in the current Bash process. The two statements share similar intent, but parsing, child execution, scoping, and quoting differ.

When PowerShell runs a `.cmd`/`.bat`, the **CMD parser** may get involved; do not apply PowerShell quoting rules to assume how CMD handles `%VAR%`, `^`, `!`, and delayed expansion.

## 21. Complete Example: Classifying a File with a PowerShell Function

Goal: inspect an **existing** file path, emit an object containing name and size, and return a clear error if the path cannot be read. This example writes no files, makes no network calls, and relies on no native commands.

```powershell
function Get-SafeFileInfo {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [ValidateNotNullOrEmpty()]
        [string]$LiteralPath
    )

    try {
        $file = Get-Item -LiteralPath $LiteralPath -ErrorAction Stop

        if ($file.PSIsContainer) {
            throw "Not a regular file: $LiteralPath"
        }

        [pscustomobject]@{
            Name         = $file.Name
            FullName     = $file.FullName
            SizeBytes    = $file.Length
            LastWriteUtc = $file.LastWriteTimeUtc
        }
    }
    catch {
        throw
    }
}

try {
    $report = Get-SafeFileInfo -LiteralPath '.\sample file.txt'

    $report |
        Select-Object Name, SizeBytes, LastWriteUtc
}
catch {
    Write-Error -ErrorRecord $_
}
```

Replace `.\sample file.txt` with a test file that actually exists. When the file is missing, `Get-Item -ErrorAction Stop` raises a terminating error and the caller catches it in `catch`.

### 21.1. Why Is This Pattern Maintainable?

- The function's responsibility is **reading metadata**, not modifying files.
- Input uses the named `-LiteralPath` parameter to prevent unintended wildcard parsing.
- Success data is an **object with explicit properties**, not a fixed text table.
- Errors can be handled by the caller as terminating errors.
- Presentation (`Select-Object`) lives **outside the function**, allowing callers to pick a different format.
- No dependency on `PATH`, `where.exe`, `cmd.exe`, or third-party software.

### 21.2. Known Limitations

- The file may change between `Get-Item` and subsequent use (TOCTOU).
- Reading metadata does not prove file contents are readable or validly formatted.
- The path could be a symlink/reparse point or a provider item with different behavior; if "regular file" is strictly required, perform tighter platform/policy checks than `PSIsContainer` alone.
- Permission exceptions should be classified per business requirements, rather than merely printing a message and treating it as success.

In production scripts, separate **validation**, **processing**, **output**, and **workflow policy** when they have distinct reasons to change.

## 22. Side-Effect-Free Testing and Output Observation

You can test a pure data function:

```powershell
function ConvertTo-UpperText {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$Value
    )

    return $Value.ToUpperInvariant()
}

$result = ConvertTo-UpperText -Value 'hello world'

if ($result -ceq 'HELLO WORLD') {
    'PASS'
}
else {
    throw 'Unexpected result'
}
```

Use `-ceq` when case-sensitive comparison is desired. Testing pure functions requires no external executables or `PATH` edits.

### 22.1. Inspect the Actual Output Type

```powershell
$result = ConvertTo-UpperText -Value 'test'
$result.GetType().FullName
```

For object output:

```powershell
Get-Item -LiteralPath . | Get-Member
```

Do not infer types solely from how data is **displayed**. An object can render as a table while remaining an object with properties and methods.

### 22.2. Testing Function Errors Semantically

```powershell
function Assert-PositiveInteger {
    param([int]$Value)

    if ($Value -le 0) {
        throw 'Value must be positive'
    }
}

$expectedErrorSeen = $false

try {
    Assert-PositiveInteger -Value 0
}
catch {
    if ($_.Exception.Message -eq 'Value must be positive') {
        $expectedErrorSeen = $true
    }
    else {
        throw
    }
}

if (-not $expectedErrorSeen) {
    throw 'FAIL: expected validation error was not raised'
}

'PASS: expected validation error observed'
```

This pattern reports **PASS** only if an error with the expected message is caught. The flag variable is initialized **before `try`** so that a missing exception fails the test; unexpected errors are rethrown rather than treated as success.

A good test checks the **exact message or exception type**, and fails **outside the generic catch block** when the expected error does not occur. Use Pester or an equivalent framework for real test suites.

## 23. Common Errors by Command Type

| Symptom | Possible Cause | How to Diagnose |
| --- | --- | --- |
| `ls` differs from expected Unix command | PowerShell alias or same-named function. | `Get-Command ls -All`; call intended command explicitly. |
| `where` does not find a file | Resolved to `Where-Object` alias. | `Get-Command where -All`, `where.exe` on Windows. |
| `.ps1` script not found even in CWD | PowerShell requires explicit path like `.\`. | `Test-Path`, invoke `.\script.ps1` or `& $path`. |
| Script uses `return 7` but caller does not get exit code 7 | `return` emits a value in PowerShell. | Use exceptions/results/`exit` per context. |
| Function emits an unexpected extra value | An uncaptured expression/call inside the function produced output. | Inspect all expressions writing to the success stream. |
| `catch` does not catch native exit 7 | Native status does not automatically become a terminating error. | Check `$LASTEXITCODE` immediately after native call. |
| `$LASTEXITCODE` stays 7 even after a cmdlet succeeds | Cmdlets do not update `$LASTEXITCODE` by default. | Do not use native exit code to judge cmdlet status. |
| `-ErrorAction Stop` fails on `.exe` | Native programs are not cmdlets. | Read the executable's help; check exit code. |
| `Get-ChildItem -Path` struggles with names containing `[]` | Wildcard parsing. | Use `-LiteralPath` when supported. |
| Path with spaces gets split | Improper quoting or native/CMD parser behavior. | Use `&` and separate argv; inspect target shell. |
| Function works in terminal but missing in CI | Function only lived in interactive session/profile. | Explicitly import module or load trusted script. |
| Module command missing | Module not installed/imported/autoloaded or different version. | `Get-Module -ListAvailable`, `Get-Command -All`. |
| `.ps1` refused to run | Execution policy, permissions, or script provenance. | `Get-ExecutionPolicy -List`, check trust/policy. |
| Native stdout is text, lacking properties | Native command does not emit PowerShell objects. | Use JSON/structured output or explicit parser. |
| `Format-Table` in middle breaks pipeline | Data converted into formatting records. | Format only at the end or keep objects until final step. |
| `PATH` looks right but wrong command version runs | Name collision, alias/function/extension, or different launcher. | `Get-Command -All`, inspect `Source` and version. |

## 24. Security When Invoking Commands in PowerShell

PowerShell is a programming language with access to the filesystem, registry, network, and process APIs. Command discovery and scopes **do not create a security sandbox**.

1. **Verify target commands** with `Get-Command -All` when name collisions or untrusted `PATH` entries are possible.
2. **Never dot-source or import untrusted scripts**; `.ps1` files and modules are **executable code**.
3. **Never call `Invoke-Expression` on strings containing user data**; pass the command path and separate arguments.
4. **Pass paths via `-LiteralPath`** when non-wildcard paths are needed; still check symlinks/reparse points and permissions.
5. **Do not confuse input validation with authorization**: a syntactically valid path can still point to a sensitive file.
6. **Do not treat execution policy as a sandbox**; signatures/provenance/trust and least privilege are separate layers.
7. **Never print the full environment or error dumps containing secrets** to public logs.
8. **For native executables, capture `$LASTEXITCODE`** and report success strictly per the application's contract.
9. **Do not rely on `-WhatIf` as a guarantee for every command**: it only works when the target implements it.
10. **Keep data as objects**, avoiding locale-dependent text parsing when strongly typed APIs exist.
11. **Separate task-runner scripts from function libraries** so importing does not accidentally trigger deployments or file deletions.
12. **Apply least privilege**: do not run PowerShell as Administrator merely to check `Get-Command` or inspect metadata.
13. **Do not modify global `PATH`/profile** just to force an example to work when a process-scoped test or explicit executable path suffices.
14. **Check versions** before relying on PowerShell 7+ native argument passing, encoding, or module syntax.

## 25. Checklist Before Automating a Command

1. **What kind of command is it?** Cmdlet, Function, Alias, ExternalScript, or Application?
2. **Is the name shadowed?** `Get-Command name -All`.
3. **Where does it come from?** Module, existing function, `.ps1`, or executable in `PATH`?
4. **What is the proper invocation?** PowerShell named parameters or native argv?
5. **Does any path contain spaces or wildcards?** `-LiteralPath` if supported by cmdlet; quote/splat args for native.
6. **Is the output objects or text?** Use `Get-Member` or format documentation.
7. **Is there stray function output?** Capture or suppress unintended debug expressions.
8. **Is the error terminating or non-terminating?** Use `-ErrorAction Stop` on cmdlets when required.
9. **Is native exit status checked?** Save `$LASTEXITCODE` immediately after the call.
10. **Does the task write or delete data?** Check `-WhatIf`/ShouldProcess, backups, and appropriate permissions.
11. **Which scope does the script run in?** `&` or dot-source, current process or `pwsh -File`?
12. **Does it depend on local profile/modules?** CI may lack them; explicitly import as needed.
13. **Are execution policy and trust valid?** Do not bypass security policies just to test.
14. **Are there native quoting differences across versions?** Test on both Windows PowerShell and PowerShell 7 if both are supported.
15. **Have output and error codes been verified with small tests?** Never let a `"Done"` log mask a failed child command.

## 26. Practice Exercises

### Exercise A — Classifying the Five Command Types

Given `Get-ChildItem`, `gci`, a user-defined `Get-Report`, `.\report.ps1`, and `git.exe` (if installed), identify each type and describe the data it accepts and returns.

Run `Get-Command -All` in a real PowerShell session; explain why the same command name can yield different results across two machines.

### Exercise B — Command Precedence and Aliases

In PowerShell:

```powershell
Get-Command ls -All
Get-Command where -All
Get-Command where.exe -All
```

Why can `where` and `where.exe` differ? What risk arises when a function shares a cmdlet's name? How do you use module-qualified syntax to invoke the exact cmdlet?

### Exercise C — Reading Help Before Running

Pick `Get-ChildItem` and perform these steps:

1. `Get-Command Get-ChildItem -Syntax`.
2. `Get-Help Get-ChildItem -Examples`.
3. Look up `-LiteralPath` and `-Path`.
4. Explain when `[]` wildcards can cause confusion.

Do not read or delete files outside a test directory.

### Exercise D — Object Pipeline vs. Native Text

Compare the output of `Get-ChildItem` with `cmd.exe /c dir` on Windows. Which command provides an object property named `Length`? Use `Get-Member` to verify instead of guessing from the displayed table.

### Exercise E — Functions and `return`

```powershell
function Get-Values {
    1
    return 2
}
Get-Values
```

Predict the output. Explain why this is not "returning exit code 2" as in Bash. Write a function that emits **only one object** and sends no log text to the success pipeline.

### Exercise F — Advanced Function with Validation

Write `ConvertTo-Stage` with `[CmdletBinding()]`, `[ValidateSet('dev','test','prod')]`, and a `Stage` parameter that normalizes to lowercase. Test valid and invalid inputs; describe the error type PowerShell raises.

### Exercise G — Aliases Are Not Macros

Create a temporary test alias whose name does not collide with existing commands, pointing to `Get-ChildItem`. Why can an alias not directly represent `Get-ChildItem -Force` with arguments? Write a replacement wrapper function and remove the alias you created.

### Exercise H — `&` vs. Dot-Sourcing

Given a trusted `.ps1` file defining `Get-Report`, compare:

```powershell
& .\helpers.ps1
. .\helpers.ps1
```

In which case does the function remain in the caller's scope? Why is dot-sourcing an unverified file risky? How does PowerShell's `&` here differ from Bash's `sleep 1 &`?

### Exercise I — Native argv

An executable accepts `--input "file with spaces.txt"` and `--mode test`. Write a PowerShell call using `$exe` and an `$arguments` array with `& $exe @arguments`; explain why concatenating the whole command into one string for `Invoke-Expression` is wrong when input is untrusted.

### Exercise J — `$LASTEXITCODE` vs. `$?`

On Windows, run:

```powershell
& $env:ComSpec /d /c 'exit /b 7'
$code = $LASTEXITCODE
"Saved: $code"
```

Predict `$code`. Why does checking `$?` **after** printing `Saved` fail to answer whether the native command succeeded? When can `$LASTEXITCODE` still hold a stale value?

### Exercise K — Cmdlet Errors and Native Errors

Write a `try/catch` block using `Get-Item -ErrorAction Stop` on a nonexistent path. Then write a snippet calling a native command that exits with `7`, inspect `$LASTEXITCODE`, and `throw`. Compare the two error mechanisms.

### Exercise L — PowerShell Streams

Write a function emitting a `[pscustomobject]` while also calling `Write-Verbose` and `Write-Warning`. When the caller only wants the object, why should you not print logs with `Write-Output`? Identify the appropriate streams and how to enable verbose output.

### Exercise M — Script Scope and Process Scope

Explain the difference between:

```powershell
& .\report.ps1
pwsh -NoProfile -File .\report.ps1
```

when `pwsh` is available. Which invocation spawns a new process? How should caller variables and `$LASTEXITCODE` be interpreted?

### Exercise N — Modules and `PATH`

On a machine with PowerShell, compare:

```powershell
$env:Path
$env:PSModulePath
Get-Module -ListAvailable
```

Why does adding a module directory to `PATH` not guarantee PowerShell can import the module? How do `Get-Command` and `ModuleName` help diagnose this?

### Exercise O — CI Scenario Combining Cmdlets and Native Tools

A CI job needs to:

1. Validate an input path using a cmdlet.
2. Call a native executable to run checks.
3. Capture stdout/stderr per logging policy.
4. Capture the **native exit code** before running another native command.
5. Emit a report object on success.
6. Return a failure status to CI if any mandatory step fails.

Design two functions `Test-Input` and `Invoke-NativeCheck` with clear data/error contracts, plus an orchestrating entry-point script. Explain why simply writing `Write-Output 'Done'` cannot prove the native check succeeded.

### Exercise P — Distinguishing Bash, CMD, and PowerShell

Explain the meaning of `&` in these three commands:

```powershell
& '.\tool with spaces.exe' '--help'
```

```bash
sleep 3 &
```

```bat
echo One & echo Two
```

Why can you not copy a single line verbatim across the three shells and expect equivalent parsing and semantics?

**Expected outcome:** Learners distinguish **cmdlets, functions, aliases, scripts, and native applications**, inspect resolved names with `Get-Command -All`, understand the difference between the **object pipeline** and native text, write functions/scripts with clear contracts, use `&` and dot-sourcing for their intended purposes, pass native arguments safely, distinguish `$?` from `$LASTEXITCODE` and `try/catch`, and avoid confusing PowerShell syntax with Bash or CMD.
