# Splatting and Parameter Binding in PowerShell

A PowerShell command often takes many parameters:

~~~powershell
Get-ChildItem -LiteralPath 'C:\Work\My Project' -Recurse -File -ErrorAction Stop
~~~

When you need to reuse the same set of options in multiple places, or build parameters from configuration, you can place them into a **hashtable** and use **splatting**:

~~~powershell
$options = @{
    LiteralPath = 'C:\Work\My Project'
    Recurse     = $true
    File        = $true
    ErrorAction = 'Stop'
}

Get-ChildItem @options
~~~

The `@options` syntax in command-invocation position instructs PowerShell to **splat the hashtable entries as named parameters**. This is not command-line string concatenation: the values remain PowerShell data—paths containing spaces, numbers, Booleans, arrays, or objects.

However, splatting is only **how arguments are supplied**. PowerShell still performs **parameter binding**: deciding which argument maps to which parameter, converting types when needed, enforcing constraints, and resolving the *parameter set*. If a parameter name does not exist, a mandatory parameter is missing, or parameters conflict, the command can fail before its body runs.

This lesson belongs to the **Parameters and Arguments** chapter in the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The goal is to help you write maintainable PowerShell scripts, pass paths and CLI options safely, inspect errors/exit codes, and contrast this with how Bash forwards arguments via `"$@"`.

> **Scope:** PowerShell examples use core syntax available in both Windows PowerShell 5.1 and PowerShell 7+, except where version differences are explicitly noted. Certain FileSystem commands depend on the OS or provider; substitute real paths on your machine for illustrative paths.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the meaning of **parameter**, **argument**, **parameter binding**, and **splatting**.
- Use **hashtable splatting** `@options` for named parameters and **array splatting** `@arguments` for positional arguments.
- Distinguish `@options` from `$options`, `@{...}` from `@(...)`, and an array variable from splatting its elements.
- Understand binding rules for names, positions, data types, mandatory parameters, switch parameters, and *parameter sets*.
- Use `param(...)`, `[CmdletBinding()]`, `[Parameter(...)]`, `[ValidateSet(...)]`, and `$PSBoundParameters` in functions.
- Forward parameters intentionally to other cmdlets/functions without forwarding stray keys or mutating caller state.
- Recognize the limits of splatting when invoking **native executables** such as `git`, `python`, or Windows tools.
- Diagnose errors using `Get-Command -Syntax`, `Get-Help`, `Trace-Command`, and binder error messages without using `Invoke-Expression` to build commands.

## 2. Four Concepts to Distinguish

### Parameter

A **parameter** is part of a **command's declared contract** for receiving data. For example, the `Get-ChildItem` cmdlet has `-LiteralPath` and `-Recurse` parameters. A PowerShell function can likewise declare its own parameters using `param(...)`.

### Argument

An **argument** is the value you **supply when invoking the command**:

~~~powershell
Get-ChildItem -LiteralPath 'C:\Work\My Project'
~~~

Here `-LiteralPath` is the parameter name; `'C:\Work\My Project'` is the argument value passed to that parameter.

### Parameter Binding

PowerShell's **parameter binder** determines how arguments match declared parameters. It can:

- Recognize **parameter names**, unambiguous prefixes, or parameter aliases.
- Bind **positional arguments** to parameters that permit positional binding.
- Perform supported type conversions, such as a numeric string to `[int]`.
- Resolve a valid **parameter set** when the command has multiple parameter sets.
- Enforce mandatory checks, validation attributes, and related rules.
- Combine **pipeline** binding where supported by the command.

This process can fail; a command line parsing cleanly at syntax level does not guarantee every argument is valid.

### Splatting

**Splatting** is the syntax for supplying **a collection of arguments/values stored in a variable** into a command invocation:

~~~powershell
Get-ChildItem @options
Join-Path @parts
~~~

This is a **PowerShell call-site operation**, not an OS-level mechanism that understands `@`. If the target command ends up being a native executable, PowerShell still has to translate the values into the arguments that executable receives.

## 3. Model from Data to Function Invocation

~~~mermaid
flowchart TD
    A["PowerShell data collection: hashtable or array"] --> B["Splatting at call site"]
    B --> C["PowerShell parameter binder"]
    C --> D{"Name / position / parameter set valid?"}
    D -->|No| E["Binding error: command body may not run"]
    D -->|Yes| F["Type conversion and validation checks"]
    F --> G{"Value valid?"}
    G -->|No| E
    G -->|Yes| H["Function or cmdlet receives bound parameters"]
    H --> I["Executes and produces output / errors"]
~~~

Separate three layers:

1. **PowerShell syntax:** recognizes expressions, variables, hashtables, arrays, and `@options`.
2. **Parameter binder:** interprets **PowerShell cmdlet/function parameters** using rules for names, positions, types, validation, and parameter sets.
3. **Target program:** a cmdlet/function runs its logic, or a native executable receives `argv` under its own rules.

When a command fails, pinpoint the exact failing layer instead of assuming quoting or environment variables are wrong by default.

## 4. Hashtable Splatting: Passing Parameters by Name

PowerShell hashtables use `@{ key = value }`. When splatted, keys act as **parameter names**:

~~~powershell
$searchOptions = @{
    LiteralPath = (Get-Location).Path
    File        = $true
    Recurse     = $true
    ErrorAction = 'Stop'
}

Get-ChildItem @searchOptions
~~~

In this example:

- `LiteralPath` takes the path **literally**, ideal when paths contain wildcard characters like `[`, `]`, or `*`.
- `File = $true` filters for file objects in the FileSystem provider.
- `Recurse = $true` searches recursively.
- `ErrorAction = 'Stop'` turns *non-terminating errors* emitted by the cmdlet into terminating errors in supported cases, which works well with `try/catch`.

PowerShell treats keys as parameter names. **Do not include `-` in the key name**:

~~~powershell
$options = @{
    LiteralPath = '.'
    Recurse     = $true
}

Get-ChildItem @options
~~~

Do not write `'-LiteralPath' = '.'` out of habit from raw CLI tokens; normally use the declared name key `LiteralPath`.

### Values Inside a Hashtable Retain Their Types

~~~powershell
$options = @{
    LiteralPath = (Get-Location).Path   # String
    Recurse     = $true                # Boolean for switch
    Depth       = 2                    # Integer
}

Get-ChildItem @options
~~~

You do not need to build a string of the whole command like `'-Recurse -Depth 2'`. The binder receives each name–value pair and checks types against `Get-ChildItem`'s contract.

Some parameters cannot be used together in the same parameter set or provider. Check the actual command syntax before assuming all keys are compatible.

## 5. `@options` Is Not `$options`

These two forms mean different things:

~~~powershell
$options = @{ LiteralPath = '.'; Recurse = $true }

Get-ChildItem @options
~~~

`@options` in argument position is **splatting**. By contrast:

~~~powershell
Write-Output $options
~~~

`$options` is a **variable holding a hashtable**, passed as a single value in this invocation. It **does not turn into two parameters `-LiteralPath` and `-Recurse`**.

Similarly:

| Syntax | Role |
| --- | --- |
| `@{ Name = 'demo' }` | Creates a **hashtable literal** |
| `$options` | References the hashtable **variable value** |
| `@options` | **Splats** variable contents into arguments at call site |
| `@('a', 'b')` | Creates an **array expression** with elements |
| `$parts` | References the array value |
| `@parts` | **Splats** array elements into positional arguments |

The `@` sigil is not an all-purpose "unpack object" operator everywhere. Splatting works in **command-invocation context**. Do not put `@options` inside an arbitrary expression expecting the same behavior.

## 6. Array Splatting: Passing Arguments Positionally

If a command allows positional parameters, you can store those arguments in an array:

~~~powershell
$parts = @(
    (Get-Location).Path
    'reports'
)

Join-Path @parts
~~~

This aims to be parameter-equivalent to:

~~~powershell
Join-Path -Path (Get-Location).Path -ChildPath 'reports'
~~~

Each element of `$parts` is passed at the call site in **array order**. The binder decides which element matches each valid positional parameter of `Join-Path`.

### Array Order Is Part of the Contract

~~~powershell
$parts = @('reports', (Get-Location).Path)
Join-Path @parts
~~~

This swaps `Path` and `ChildPath`, producing an unintended result. Array splatting is usually **less self-documenting** than hashtable splatting for cmdlets with many parameters.

Therefore:

- Use a **hashtable** when passing multiple named parameters or optional switches.
- Use an **array** when passing an **ordered** argument list, especially for native executables.
- When an API is complex or has parameter sets, prefer **explicit parameter names** to avoid positional dependence.

### Empty Arrays Differ from Arrays with Empty Elements

~~~powershell
$noArguments = @()
$oneEmptyArgument = @('')

Write-Output $noArguments.Count
Write-Output $oneEmptyArgument.Count
~~~

Outputs are `0` and `1` respectively. With native executables, **one empty-string element** differs from **zero elements**. Whether an empty string is forwarded accurately to native `argv` depends on the PowerShell version and argument-passing mode.

## 7. Named Parameters, Positional Parameters, and the Binder

A PowerShell function can declare parameters explicitly:

~~~powershell
function Get-TaskLabel {
    param(
        [Parameter(Position = 0, Mandatory = $true)]
        [string]$Name,

        [Parameter(Position = 1)]
        [int]$Attempt = 1
    )

    "Task=$Name; Attempt=$Attempt"
}
~~~

Two ways to call it:

~~~powershell
Get-TaskLabel -Name 'backup' -Attempt 2
Get-TaskLabel 'backup' 2
~~~

When the binder resolves the parameters cleanly, both output:

~~~text
Task=backup; Attempt=2
~~~

Hashtable splatting:

~~~powershell
$named = @{ Name = 'backup'; Attempt = 2 }
Get-TaskLabel @named
~~~

Array splatting:

~~~powershell
$positional = @('backup', 2)
Get-TaskLabel @positional
~~~

Both succeed, yet binding comes from **different information**: keys by name versus elements by position.

### Parameter Name Abbreviations: Convenient but Fragile

PowerShell accepts abbreviated parameter names when **unique enough to disambiguate**. However, a future version of a function or cmdlet may add a new parameter, turning a previously valid abbreviation ambiguous.

In maintainable scripts, prefer **full parameter names** as splatting keys—e.g., `LiteralPath` instead of `Lit`—so intent is clear and collisions are avoided.

### Type Conversion Is Not Complete Business Validation

~~~powershell
Get-TaskLabel -Name 'backup' -Attempt '2'
~~~

The binder can convert `'2'` to an integer because the parameter is typed `[int]`. Non-numeric strings will fail; and `-Attempt -10` is still a valid integer even if nonsensical for business logic. Add explicit validation when tighter bounds are needed.

## 8. Validation: Right Type Alone Is Not Enough

You can declare constraints for the binder to validate:

~~~powershell
function Invoke-TaskPreview {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [ValidateNotNullOrEmpty()]
        [string]$Name,

        [ValidateRange(1, 10)]
        [int]$Attempt = 1,

        [ValidateSet('Short', 'Detailed')]
        [string]$Format = 'Short'
    )

    "Name=$Name; Attempt=$Attempt; Format=$Format"
}
~~~

Successful invocation:

~~~powershell
$options = @{
    Name    = 'backup'
    Attempt = 3
    Format  = 'Detailed'
}

Invoke-TaskPreview @options
~~~

Expected failures:

~~~powershell
# Value out of range:
# Invoke-TaskPreview -Name backup -Attempt 99

# Value outside allowed set:
# Invoke-TaskPreview -Name backup -Format Unknown

# Missing mandatory parameter in non-interactive environment:
# Invoke-TaskPreview -Attempt 2
~~~

Depending on interactive context, PowerShell may **prompt for mandatory parameters** rather than failing immediately. In CI or automated scripts, never rely on interactive prompts; supply all required parameters and validate data before calling.

**Splatting does not bypass validation.** Every value passed via `@options` must still satisfy the function/cmdlet constraints.

## 9. Switch Parameters: Present, Absent, and Boolean Values

A **switch parameter** has type `[switch]`, typically toggling behavior on or off:

~~~powershell
function Show-Status {
    param(
        [string]$Name = 'demo',
        [switch]$VerboseLine
    )

    if ($VerboseLine) {
        "Details: $Name"
    } else {
        "Brief: $Name"
    }
}
~~~

Direct calls:

~~~powershell
Show-Status -Name 'api'
Show-Status -Name 'api' -VerboseLine
Show-Status -Name 'api' -VerboseLine:$false
~~~

Using a hashtable:

~~~powershell
$options = @{
    Name        = 'api'
    VerboseLine = $true
}

Show-Status @options

$options.VerboseLine = $false
Show-Status @options
~~~

When splatting, attaching a Boolean value to a switch key expresses on/off intent cleanly. Never use the string `'false'` or manually append `'-VerboseLine'` into a command string.

### Pitfall When Reading String Configuration from the Environment

~~~powershell
$env:ENABLE_DETAILS = 'false'
~~~

Environment values are **strings**. In PowerShell, any non-empty string converts to Boolean true in standard coercion contexts. Therefore **do not** cast text configuration ambiguously like `[bool]$env:ENABLE_DETAILS`:

~~~powershell
# Not recommended for "false" text:
# $enabled = [bool]$env:ENABLE_DETAILS
~~~

Validate or parse according to your allowed contract:

~~~powershell
$enabled = $false

if (-not [string]::IsNullOrEmpty($env:ENABLE_DETAILS)) {
    $enabled = [System.Boolean]::Parse($env:ENABLE_DETAILS)
}

$options = @{ Name = 'api'; VerboseLine = $enabled }
Show-Status @options
~~~

`Boolean.Parse` accepts only .NET-valid Boolean representations and throws on invalid input. If your application accepts `1/0`, `yes/no`, or custom strings, implement explicit conversion logic and error checking.

## 10. Parameter Sets: Not All Keys Can Be Used Together

Some commands have multiple **parameter sets**. Each call must match **one valid set**; you cannot arbitrarily mix all known options.

Self-contained example:

~~~powershell
function Show-Source {
    [CmdletBinding(DefaultParameterSetName = 'ByPath')]
    param(
        [Parameter(Mandatory = $true, ParameterSetName = 'ByPath')]
        [string]$LiteralPath,

        [Parameter(Mandatory = $true, ParameterSetName = 'ByName')]
        [string]$Name,

        [ValidateSet('Short', 'Detailed')]
        [string]$Format = 'Short'
    )

    "Set=$($PSCmdlet.ParameterSetName); Format=$Format"
}
~~~

Invoking one set:

~~~powershell
$byPath = @{
    LiteralPath = (Get-Location).Path
    Format      = 'Detailed'
}
Show-Source @byPath

$byName = @{
    Name   = 'daily-report'
    Format = 'Short'
}
Show-Source @byName
~~~

Invalid:

~~~powershell
# Two keys force mutually exclusive parameter sets:
# Show-Source -LiteralPath . -Name 'daily-report'
~~~

Because `LiteralPath` belongs only to `ByPath` and `Name` belongs only to `ByName`, both keys cannot simultaneously bind to a single parameter set in this example.

When splatting dynamically, **filter keys according to the selected set**, rather than dumping every configuration variable into one large hashtable hoping PowerShell picks a valid set.

## 11. `$PSBoundParameters`: Knowing What the Caller Actually Passed

Inside a PowerShell **advanced function or script**, the automatic variable `$PSBoundParameters` maps **parameters bound by the invocation** to their values.

~~~powershell
function Show-Binding {
    [CmdletBinding()]
    param(
        [string]$Name = 'default-name',
        [int]$Count = 1
    )

    "Name=$Name; Count=$Count"
    "Bound keys: $($PSBoundParameters.Keys -join ', ')"
}

Show-Binding -Name 'api'
~~~

Expected output:

~~~text
Name=api; Count=1
Bound keys: Name
~~~

Even though `Count` defaults to `1`, it is **normally absent from `$PSBoundParameters`** when the caller did not pass `-Count`. This is very useful when distinguishing **caller-provided parameters** from **default values**.

If called as:

~~~powershell
Show-Binding -Name 'api' -Count 1
~~~

then both `Name` and `Count` were explicitly supplied, even though `Count` equals its default.

### Using It to Forward Parameters

Suppose two functions share the same parameter names:

~~~powershell
function Write-TaskSummary {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name,

        [int]$Count = 1
    )

    "Summary: $Name x $Count"
}

function Invoke-TaskSummary {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name,

        [int]$Count = 1
    )

    Write-TaskSummary @PSBoundParameters
}

Invoke-TaskSummary -Name 'backup' -Count 2
~~~

When `Invoke-TaskSummary` runs, `@PSBoundParameters` forwards the parameters bound by the caller to `Write-TaskSummary`. The receiving function still applies its own parameter binding to validate inputs.

**Do not treat this as safe forwarding for every pair of functions.** If the outer function declares a parameter the inner function does not accept, splatting `$PSBoundParameters` verbatim can fail binding or change behavior.

## 12. Filtering and Adjusting Parameters Before Forwarding

Suppose the outer function has an option of its own, `-PreviewOnly`, which the inner cmdlet does not accept:

~~~powershell
function Invoke-Report {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name,

        [int]$Count = 1,

        [switch]$PreviewOnly
    )

    $forward = @{}

    foreach ($key in $PSBoundParameters.Keys) {
        if ($key -ne 'PreviewOnly') {
            $forward[$key] = $PSBoundParameters[$key]
        }
    }

    if ($PreviewOnly) {
        "Preview for $Name"
    } else {
        Write-TaskSummary @forward
    }
}
~~~

This example assumes `Write-TaskSummary` was already defined in the previous section.

Steps:

1. Create a separate `$forward` hashtable.
2. Copy only keys the target function accepts.
3. Do not mutate `$PSBoundParameters` directly without clear reason and contract.
4. Splat `@forward` to the target function after filtering.

If the outer function has many extra parameters, maintain an **allowlist** of forwardable parameter names rather than excluding just one name. This is especially important in multi-path wrappers where common parameters or user config keys may appear.

### Avoiding Duplicate Parameter Collisions

Avoid splatting a hashtable containing `Name` while also passing `-Name` directly, as duplicate-key handling can vary across versions and parsing details.

Instead of writing:

~~~powershell
# Ambiguous when $options already contains key Name:
# Invoke-TaskSummary @options -Name 'new-name'
~~~

build one clear final parameter set:

~~~powershell
$options = @{
    Name  = 'old-name'
    Count = 2
}

$options.Name = 'new-name'
Invoke-TaskSummary @options
~~~

This makes it much clearer **which value is actually being passed**.

## 13. Pipeline Binding: Binding ByValue and ByPropertyName

PowerShell can pass **objects through a pipeline**. For parameters declared to accept pipeline input, the binder can attach data in two primary ways:

- **ByValue**: attempts to bind the object itself to a parameter accepting pipeline input.
- **ByPropertyName**: inspects object property names and binds matching property values to parameters marked for property-name binding.

This mechanism differs from splatting: **a pipeline supplies data from an upstream command**, whereas splatting supplies **a collection of parameters/arguments at the call site**.

Example of pipeline binding by property name:

~~~powershell
function Show-TaskName {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipelineByPropertyName = $true)]
        [string]$Name
    )

    process {
        "Task: $Name"
    }
}

[pscustomobject]@{ Name = 'backup' } | Show-TaskName
~~~

Output:

~~~text
Task: backup
~~~

PowerShell inspects the `Name` property of the pipeline object and binds it to the `Name` parameter marked `ValueFromPipelineByPropertyName`.

A **ByValue** example:

~~~powershell
function Show-InputWord {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipeline = $true)]
        [string]$Word
    )

    process {
        "Word: $Word"
    }
}

'alpha', 'beta' | Show-InputWord
~~~

The `Word` parameter receives each string sent down the pipeline, and the `process` block runs for each item.

**Do not equate pipelines with `argv`.** PowerShell pipelines between cmdlets normally pass .NET objects; native programs have their own stdin and `argv` mechanisms. Details of pipeline binding, type coercion, parameter selection, and precedence depend on each cmdlet/function's metadata.

## 14. Splatting with Native Executables: Preserving `argv` Boundaries

When calling external programs such as Git, there is no PowerShell parameter binder checking `-C`, `status`, or `--short` against cmdlet metadata. Those tokens are **Git's arguments**.

You can use **array splatting**:

~~~powershell
$repo = 'C:\Work\My Project'

$gitArgs = @(
    '-C'
    $repo
    'status'
    '--short'
)

& git @gitArgs
~~~

Here:

- `&` is PowerShell's *call operator*; it executes the designated program or command name.
- `@gitArgs` splats elements in order as call-site arguments.
- `$repo` is a single element holding the entire path; **do not embed quotes inside the variable's value**.
- Git parses `-C`, `status`, and `--short` under its own contract, not PowerShell's parameter table.

**Version note:** PowerShell 7.3+ uses an updated native argument-passing mechanism configured by `$PSNativeCommandArgumentPassing`; Windows PowerShell 5.1 and legacy modes have different limitations when passing embedded quotes or **empty arguments**. For real CLI tools, test with an `argv`-printing program and check the running version rather than assuming every string passes identically everywhere.

### Do Not Build a Command String and Try to Evaluate It

Wrong approach:

~~~powershell
# Avoid building an entire command line from data:
# $commandText = 'git -C "' + $repo + '" status --short'
# Invoke-Expression $commandText
~~~

`Invoke-Expression` tells PowerShell to **parse the string as code**, potentially turning untrusted data into statements or shell operators. When arguments are dynamic, keep the **executable name** and **arguments** in separate data structures, and invoke via `&` and an array.

### Select Only Trusted Executables

~~~powershell
$gitCommand = Get-Command git -CommandType Application -ErrorAction Stop
& $gitCommand.Source @gitArgs
~~~

This helps verify that Git resolves to an **application** in the current environment rather than an alias or function of the same name. When high trust is required, still verify the selected tool's **path and origin**.

## 15. Tracking Errors and Exit Status After Splatting

Splatting **does not change the nature** of errors in PowerShell:

- **Parameter binding** errors can prevent the function/cmdlet from executing.
- Cmdlet **runtime** errors can be terminating or non-terminating.
- **Native** programs have their own exit codes; check `$LASTEXITCODE` as appropriate.
- `$?` in PowerShell is a Boolean success indicator, not Bash's numeric exit code.

Example calling a cmdlet with error handling:

~~~powershell
$options = @{
    LiteralPath = (Get-Location).Path
    File        = $true
    ErrorAction = 'Stop'
}

try {
    $files = Get-ChildItem @options
    "Count: $(@($files).Count)"
}
catch {
    Write-Error "Unable to list files: $($_.Exception.Message)"
}
~~~

With `ErrorAction = 'Stop'`, many non-terminating errors from `Get-ChildItem` become terminating so `catch` catches them. However, this parameter **does not** act as a mechanism turning non-zero exit codes of native executables into exceptions across all PowerShell versions.

Native example:

~~~powershell
& git @gitArgs

$gitExitCode = $LASTEXITCODE
if ($gitExitCode -ne 0) {
    throw "Git failed with exit code $gitExitCode"
}
~~~

Do not run another native command before reading `$LASTEXITCODE`, as that variable is updated by the next native command.

### PowerShell and Bash Have Different Conventions

| Context | Bash | PowerShell |
| --- | --- | --- |
| Check exit status of last command | `$?` is numeric status code | `$?` is Boolean success/failure |
| Native exit code | `$?` right after command | `$LASTEXITCODE` |
| Cmdlet parameter binding | Not a built-in Bash mechanism | Binder reads metadata for name/position/type/validation |
| Forward multiple arguments | `"$@"` or `"${array[@]}"` | Array splatting `@args` |
| Forward named options | CLI-specific, usually manual `argv` | Hashtable splatting `@options` for cmdlets/functions |

## 16. Contrast with Bash: `argv` Has No PowerShell Parameter Binder

In Bash, you can hold an argument list in an array:

~~~bash
repo='/home/lan/My Project'
args=(-C "$repo" status --short)

git "${args[@]}"
~~~

`"${args[@]}"` preserves each `argv` element. This is **Bash array expansion**; Bash **does not** have a PowerShell-like mechanism where a hashtable is automatically bound to `-Name value` cmdlet parameters.

In PowerShell:

~~~powershell
$gitArgs = @('-C', '/home/lan/My Project', 'status', '--short')
& git @gitArgs
~~~

Both examples achieve the same goal: **preserving argument boundaries**. Yet the languages, sigils, and quoting mechanisms differ.

**Do not confuse hashtable splatting with process environment variables.** In PowerShell, `$options = @{ ... }` is a hashtable in PowerShell memory. It is not automatically exported to child process environments. Child process environment configuration still uses `$env:NAME` or process-creation APIs.

## 17. Building a PowerShell Tool with Clear Parameters

A combined example:

~~~powershell
function Find-ProjectLog {
    [CmdletBinding(DefaultParameterSetName = 'ByRoot')]
    param(
        [Parameter(Mandatory = $true, ParameterSetName = 'ByRoot')]
        [ValidateNotNullOrEmpty()]
        [string]$Root,

        [Parameter(Mandatory = $true, ParameterSetName = 'ByFile')]
        [ValidateNotNullOrEmpty()]
        [string]$LiteralFile,

        [ValidateSet('Info', 'Warn', 'Error')]
        [string]$Level = 'Error',

        [switch]$Recurse
    )

    $fileCandidates = @()

    if ($PSCmdlet.ParameterSetName -eq 'ByRoot') {
        if (-not (Test-Path -LiteralPath $Root -PathType Container)) {
            throw "Root directory does not exist: $Root"
        }

        $getOptions = @{
            LiteralPath = $Root
            Filter      = '*.log'
            File        = $true
            Recurse     = [bool]$Recurse
            ErrorAction = 'Stop'
        }

        $fileCandidates = @(Get-ChildItem @getOptions)
    }
    else {
        if (-not (Test-Path -LiteralPath $LiteralFile -PathType Leaf)) {
            throw "File does not exist: $LiteralFile"
        }

        $fileCandidates = @(Get-Item -LiteralPath $LiteralFile -ErrorAction Stop)
    }

    foreach ($file in $fileCandidates) {
        Select-String -LiteralPath $file.FullName -Pattern $Level -SimpleMatch |
            ForEach-Object {
                [pscustomobject]@{
                    File       = $file.FullName
                    LineNumber = $_.LineNumber
                    Text       = $_.Line
                }
            }
    }
}
~~~

Invoking with a hashtable:

~~~powershell
$search = @{
    Root    = (Get-Location).Path
    Level   = 'Error'
    Recurse = $true
}

Find-ProjectLog @search
~~~

Or with parameters from the other *parameter set*:

~~~powershell
$fileSearch = @{
    LiteralFile = './app.log'
    Level       = 'Warn'
}

# Only run when ./app.log actually exists.
# Find-ProjectLog @fileSearch
~~~

This structure illustrates:

1. Two parameter sets: `ByRoot` and `ByFile`.
2. Validation for paths and `Level`.
3. Splatting to invoke `Get-ChildItem`.
4. Using `-LiteralPath` to avoid accidental wildcard interpretation in filenames.
5. Output objects having `File`, `LineNumber`, and `Text` properties, convenient for PowerShell pipelines.
6. `ErrorAction='Stop'` so directory-listing errors are cleanly catchable by callers.

This example is **not a complete log parser**; `-SimpleMatch` performs plain text substring matching for `Info/Warn/Error`, without parsing log schemas. If an application uses JSON logs or multi-line logs, use an appropriate parser.

## 18. Debugging Parameter Binding and Inspecting Command Contracts

When a command reports errors such as "A parameter cannot be found", "Cannot bind parameter", "Parameter set cannot be resolved", or "Missing an argument", start with the **command's own metadata**:

~~~powershell
Get-Command Get-ChildItem -Syntax
Get-Help Get-ChildItem -Parameter LiteralPath
Get-Help Get-ChildItem -Examples
~~~

Some detailed help requires downloading/updating help files suitable for your environment; however, `Get-Command -Syntax` normally shows parameter structure directly from command metadata.

### Observing Binding with `Trace-Command`

PowerShell offers an advanced tracing tool to observe parameter binding:

~~~powershell
Trace-Command -Name ParameterBinding -PSHost -Expression {
    Get-ChildItem -LiteralPath (Get-Location).Path -File
}
~~~

Traces can be very verbose and may contain **sensitive data in parameters**, so enable them only in appropriate test environments. They are useful for seeing how the binder selects parameters, converts types, or processes pipeline input.

### Printing a Hashtable Before Splatting

~~~powershell
$options = @{
    LiteralPath = (Get-Location).Path
    Recurse     = $true
}

$options.GetEnumerator() |
    Sort-Object Key |
    ForEach-Object { '{0} = {1}' -f $_.Key, $_.Value }
~~~

This helps spot misspelled keys or unexpected values before execution. **Do not print the entire hashtable** if it contains tokens, passwords, or secret data.

### Checking Parameter Names at Runtime

~~~powershell
(Get-Command Get-ChildItem).Parameters.Keys |
    Sort-Object
~~~

This lists parameters advertised by command discovery. For functions/cmdlets with dynamic parameters, the parameter set may also depend on context and arguments; consult command documentation when needed.

## 19. Common Mistakes

| Mistake | Why It Happens | Fix |
| --- | --- | --- |
| Writing `Get-ChildItem $options` instead of `@options` | Hashtable is passed as one **value**, not splatted into parameters | Use `Get-ChildItem @options` |
| Writing key `'-LiteralPath'` out of CLI token habit | Hashtable splatting uses **parameter names**, without `-` | Use `LiteralPath = '...'` |
| Using array splatting with swapped order | Positional arguments depend on order | Use named hashtable splatting for complex cmdlets |
| Putting a non-existent parameter in hashtable | Binder finds no matching valid name | `Get-Command -Syntax`, fix key |
| Mixing parameters from two parameter sets | No single valid set contains all | Choose one parameter set and filter hashtable |
| Using string `'false'` as a switch value | Non-empty string is not Boolean false | Parse and store Boolean `$false` |
| Forwarding all of `$PSBoundParameters` | Target function may reject some keys | Build a new hashtable with an **allowlist** |
| Duplicating splatted key and direct parameter | Can be ambiguous or version-dependent | Build one final parameter set before calling |
| Using `Invoke-Expression` to build commands | Re-parses data as PowerShell code | Use `&` + `argv` array or hashtable splatting |
| Assuming native CLIs have PowerShell parameter sets | Native executables parse `argv` themselves | Check CLI docs and exit codes |
| Reading `$?` as a Bash numeric exit code | In PowerShell `$?` is Boolean | Read `$LASTEXITCODE` for native commands |
| Enabling trace and logging secrets | Traces can expose parameter values | Trace non-sensitive data only |

## 20. Practice Exercises with Answers

### Exercise 1 — Rewrite a Command Using a Hashtable

Original command:

~~~powershell
Get-ChildItem -LiteralPath '.' -Recurse -File
~~~

**Task:** Use hashtable splatting.

**Answer:**

~~~powershell
$params = @{
    LiteralPath = '.'
    Recurse     = $true
    File        = $true
}

Get-ChildItem @params
~~~

Do not prepend `-` to hashtable keys.

### Exercise 2 — Choosing Array Splatting in the Right Order

Given:

~~~powershell
$parts = @((Get-Location).Path, 'logs')
~~~

**Question:** Which parameters will `Join-Path @parts` attempt to bind the first and second elements to?

**Answer:** `Path` and `ChildPath` according to the positions defined by `Join-Path`. The result is the `logs` path beneath the current directory, not the reverse order.

### Exercise 3 — Passing a Switch Turned Off

Given function:

~~~powershell
function Show-Toggle {
    param([switch]$Enabled)
    "Enabled=$([bool]$Enabled)"
}
~~~

**Task:** Call the function via splatting such that `Enabled` is false.

**Answer:**

~~~powershell
$opts = @{ Enabled = $false }
Show-Toggle @opts
~~~

`$false` is a Boolean; do not pass the string `'false'` hoping the binder interprets it as off.

### Exercise 4 — Does `$PSBoundParameters` Include Defaults?

~~~powershell
function Show-Input {
    [CmdletBinding()]
    param(
        [string]$Name = 'default',
        [int]$Count = 1
    )
    $PSBoundParameters.Keys -join ','
}

Show-Input -Name 'demo'
~~~

**Answer:** The keys typically include `Name` and **not `Count`**, even though `$Count` inside the function has default value `1`. If the caller passes `-Count 1`, `Count` appears in `$PSBoundParameters`.

### Exercise 5 — Parameter Set Conflict

The `Show-Source` function in Section 10 has `-LiteralPath` in set `ByPath` and `-Name` in set `ByName`.

**Question:** Why does the following hashtable fail?

~~~powershell
$opts = @{
    LiteralPath = '.'
    Name        = 'daily-report'
}

# Show-Source @opts
~~~

**Answer:** The two keys select **two mutually exclusive parameter sets**. Remove the key not belonging to the desired set or construct two separate hashtables.

### Exercise 6 — Native CLI Containing Spaces

You have a repository at `C:\Work\My Project` and want to run Git status.

**Answer:**

~~~powershell
$repo = 'C:\Work\My Project'
$argsForGit = @('-C', $repo, 'status', '--short')
& git @argsForGit

if ($LASTEXITCODE -ne 0) {
    throw "Git failed: $LASTEXITCODE"
}
~~~

`$repo` is **one element** in the array; do not embed quotes into the variable's content.

### Exercise 7 — Which Statement Actually Splats?

~~~powershell
$opts = @{ Path = '.' }

Write-Output $opts
Get-ChildItem @opts
~~~

**Answer:** Only `Get-ChildItem @opts` uses splatting. `Write-Output $opts` passes the hashtable as an input value to `Write-Output` without turning `Path` into a parameter of that cmdlet.

### Exercise 8 — Identifying Errors Before Editing Source Code

When invoking `Get-ChildItem @params`, PowerShell reports that a key in the hashtable is not a valid parameter.

**Answer:** Run `Get-Command Get-ChildItem -Syntax` to inspect parameter metadata, inspect `$params.Keys` and each key's value, then fix the name or filter parameters. Never use `Invoke-Expression` as a workaround for the binder.

## 21. Checklist Before Moving to Automation

1. **Identify command type:** PowerShell cmdlet/function or native executable.
2. **Read the contract:** parameter names, mandatory parameters, data types, positions, parameter sets, and validation.
3. **Choose splatting type:** hashtable for named parameters, array for positional `argv`.
4. **Preserve proper value types:** real Booleans for switches; numbers for numeric parameters; never build command strings manually.
5. **Check paths:** prefer `-LiteralPath` when filenames containing wildcards must stay literal.
6. **Restrict forwarding:** forward only keys the target function accepts; avoid blindly forwarding all of `$PSBoundParameters`.
7. **Control errors:** distinguish binding errors, terminating/non-terminating errors, and native exit status.
8. **Check versions:** especially when native executables receive quotes, empty strings, or special characters.
9. **Avoid leaking secrets:** never print full hashtables or traces when parameters hold sensitive data.
10. **Test with small data:** confirm argument count, order, and output before deploying to CI or production.

## 22. Key Takeaways

**Splatting** lets you pass arguments organized into a **hashtable** or **array** instead of concatenating a command line. `@options` normally represents **named parameters** for a cmdlet/function; `@args` represents **positional arguments**. This syntax does not bypass **parameter binding**: PowerShell still checks names, positions, types, validation, switches, and parameter sets.

In advanced functions, `$PSBoundParameters` is useful for seeing **which parameters the caller actually passed** and forwarding selectively. When calling native executables, use a **separate argument array** and check `$LASTEXITCODE`, since native CLIs have their own parsers and `argv` passing can depend on PowerShell version.

Compared to Bash `"$@"`, PowerShell splatting adds **named-parameter** binding against cmdlet/function metadata. Understanding the boundary between **data**, **invocation syntax**, and the **binder** is foundational for writing PowerShell scripts that are readable, free of quoting bugs, testable, and safer.
