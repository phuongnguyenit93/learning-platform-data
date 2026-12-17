# Object Pipeline and Parameter Binding

In Bash, a pipeline like `ps aux | grep python` typically passes **text bytes** from the stdout of the preceding command into the stdin of the following command. PowerShell makes a different design choice: when chaining **PowerShell cmdlets and functions** with `|`, .NET objects can be passed through the **success output stream**, preserving their data types and properties. As a result, instead of slicing text columns to find a process, you can work directly with properties such as `ProcessName`, `Id`, and `CPU`.

Because PowerShell also performs **parameter binding**, an object traveling through the pipeline can be bound to an input parameter of the downstream command **by the type of the whole object** or **by property name**. This is essential to understanding why `Get-Process | Stop-Process` works, whereas turning an object into a string can break the pipeline or bind the wrong parameter.

In the **PowerShell** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson places the object pipeline into the context of shell operations, environment variables, paths, quoting, I/O streams, exit codes, process control, and automation. The goal is to help you **design, observe, and test type-safe pipelines** that interact safely with external executables and are reusable across scripts, IDEs, and CI/CD.

After this lesson, you will be able to:

- Explain which segments of a PowerShell pipeline pass **objects** and which become text/byte streams.
- Use `Get-Member`, `Get-Command`, and `Get-Help` to determine types, properties, and cmdlet pipeline input capabilities.
- Distinguish `Where-Object`, `Select-Object`, `ForEach-Object`, `Sort-Object`, `Group-Object`, `Measure-Object`, and formatting commands.
- Understand the two parameter binding mechanisms: **`ValueFromPipeline` (ByValue)** and **`ValueFromPipelineByPropertyName` (ByPropertyName)**.
- Create advanced functions with `[CmdletBinding()]`, parameters annotated with `[Parameter(...)]`, and `begin`, `process`, and `end` blocks.
- Avoid confusing display column names with property names, command names with parameter names, output objects with strings, and `stdout` with the error stream.
- Identify cases where a pipeline passes objects into **side-effecting** cmdlets and apply `-WhatIf`/`-Confirm` or safety checks.
- Build predictable pipelines across PowerShell 5.1/7+, personal terminals, scripts, and CI.

## 1. Core Model: Pipelines Connect Commands While Preserving Objects

PowerShell example:

```powershell
Get-Process |
    Where-Object { $_.ProcessName -like '*power*' } |
    Select-Object ProcessName, Id, CPU
```

Step-by-step explanation:

1. `Get-Process` produces objects describing processes.
2. `Where-Object` receives each object, inspects its `ProcessName` property, and keeps matching objects.
3. `Select-Object` constructs result objects containing the selected properties.
4. **Only afterward** does the PowerShell host decide how to display them in the terminal.

Between these cmdlets, you do not have to turn each object into a line of text and split it on whitespace.

```mermaid
flowchart LR
    A["Get-Process: Process objects"] --> B["Where-Object: filter by property"]
    B --> C["Select-Object: create objects with selected properties"]
    C --> D["PowerShell host: display when no further processing remains"]
```

**Note:** A PowerShell pipeline does not mean *every* command exchanges .NET objects. When native programs such as `git.exe`, `python.exe`, or `find` are involved, data crossing the native boundary is generally handled as text or bytes depending on context and PowerShell version. That boundary is examined later.

## 2. Comparing Bash Pipelines and PowerShell Pipelines

| Aspect | Common Unix Shell Pipeline | Pipeline Between PowerShell Cmdlets |
| --- | --- | --- |
| Value passed downstream | Data from stdout (typically bytes/text) | Objects on the success output stream |
| Getting process name | Usually parse text or use structured API/tool | `$_.ProcessName` |
| Getting PID | Parse columns, use `pgrep`, or custom format | `$_.Id` |
| Filtering | `grep`, `awk`, `sed`, or other filters | `Where-Object` |
| Selecting fields | Parse or emit formats like JSON/TSV | `Select-Object` |
| Data type support | Defined by protocol, codec, and tool | .NET types of objects/properties |
| Native executable boundary | Natural via stdout/stdin | Requires understanding object ↔ text/argv conversion |

Bash example:

```bash
ps -eo pid=,comm= | grep -F python
```

PowerShell example:

```powershell
Get-Process |
    Where-Object { $_.ProcessName -eq 'python' } |
    Select-Object Id, ProcessName
```

The two examples share a similar intent, but **do not guarantee identical process sets, naming conventions, or access permissions** across OSes and runtimes. Never assume one pipeline is a token-for-token translation of the other.

## 3. PowerShell's Success Output Stream Carries Objects

In PowerShell, expressions that return values or `Write-Output` can send data to the **success output stream** (commonly called stream 1):

```powershell
42
'hello'
[pscustomobject]@{ Name = 'alpha'; Count = 3 }
```

These values can be `System.Int32`, `System.String`, and `System.Management.Automation.PSCustomObject`. When invoked at the end of an interactive command line, the host renders the values using its default formatting system.

Test passing an object downstream:

```powershell
[pscustomobject]@{ Name = 'alpha'; Count = 3 } |
    ForEach-Object {
        "Name=$($_.Name), Count=$($_.Count)"
    }
```

Here the object is read via its real properties, **without parsing a display string**.

The concept of "output" differs from "what gets printed on screen." A cmdlet can emit an object that PowerShell formats as a table, list, or text depending on the object type and display system.

## 4. `Get-Member`: Inspecting Real Types and Members

One of the most important tools when writing pipelines:

```powershell
Get-Process | Get-Member
```

`Get-Member` describes object types and members such as `Property`, `Method`, `ScriptProperty`, and `AliasProperty`. For dynamically processed data, this is how you check the **actual structure** instead of guessing from terminal display.

Example:

```powershell
$record = [pscustomobject]@{
    UserName = 'Linh'
    Score    = 82
    Active   = $true
}

$record | Get-Member
$record | Get-Member -MemberType NoteProperty
```

Observe the `UserName`, `Score`, and `Active` properties. An object may have **properties that are not formatted to the terminal** by default; conversely, a displayed column may come from a view/formatting rule rather than a simple property with that exact column name.

For a specific object:

```powershell
$record.GetType().FullName
```

reports its .NET type. When working with **arrays** or multi-object outputs, distinguish whether you are querying the type of **the container** or **each element**. `Get-Member` in a pipeline generally inspects elements flowing through the pipeline, whereas `.GetType()` acts directly on the object before the dot.

## 5. Screen Display Is Not Pipeline Data

PowerShell has a default formatting system. A command like:

```powershell
Get-Process | Select-Object -First 3
```

may display several columns. Yet the display **does not dictate** that the objects only have those columns. You can verify:

```powershell
Get-Process |
    Select-Object -First 1 |
    Get-Member
```

If you call `Format-Table` or `Format-List`, the result is no longer the original business objects in the same sense:

```powershell
# Do not use as input for property processing:
Get-Process |
    Format-Table ProcessName, Id |
    Get-Member
```

The objects produced in a formatting pipeline serve **the display system**, not downstream process manipulation.

Key rule: **filter, select, sort, aggregate, and export structured data first; format only at the end of the pipeline for human readers**.

## 6. `Where-Object` Keeps or Discards Individual Objects

`Where-Object` receives each object and tests a condition:

```powershell
1..10 |
    Where-Object { $_ -gt 5 }
```

The result is the integers `6` through `10`. `$_` represents **the current object** inside the pipeline script block.

Example with records:

```powershell
$records = @(
    [pscustomobject]@{ Name = 'A'; Score = 60 }
    [pscustomobject]@{ Name = 'B'; Score = 91 }
    [pscustomobject]@{ Name = 'C'; Score = 85 }
)

$records |
    Where-Object { $_.Score -ge 80 }
```

Objects with `Score` at least `80` are retained **with their original structure intact**. `Where-Object` does not rename properties or construct a new schema.

A shorthand syntax is available:

```powershell
$records | Where-Object Score -ge 80
```

However, for multi-step conditions, a script block is usually easier to read. Distinguish `-ge` (greater than or equal) from `-gt` (greater than), and avoid comparing string data as numbers when the schema type has not been validated.

## 7. `Select-Object` Chooses Properties and Creates New Objects

`Select-Object` picks only the needed properties:

```powershell
$records |
    Select-Object Name, Score
```

The new objects are typically `PSCustomObject` instances with the chosen set of properties. They **are no longer necessarily the same type** as the original objects and may not retain specialized methods.

You can add calculated properties:

```powershell
$records |
    Select-Object Name,
        @{ Name = 'Passed'; Expression = { $_.Score -ge 80 } }
```

`Name` specifies the resulting property name; `Expression` is evaluated for each input object. `Passed` is a Boolean, not a `'True'`/`'False'` string sliced from text.

Note that `Select-Object -First 2` limits the number of objects passed downstream in many cases and can signal upstream to stop early. If upstream has **side effects**, do not use `-First` assuming every upstream item has already been processed.

## 8. `-ExpandProperty` Differs from Selecting One Property as an Object

Compare:

```powershell
$records | Select-Object -Property Name
$records | Select-Object -ExpandProperty Name
```

The first call returns objects that have a `Name` property. The second returns **the values of the `Name` property**, such as the strings `'A'`, `'B'`, `'C'`.

This matters greatly for parameter binding:

```powershell
# Output still has the Name property:
$records | Select-Object -Property Name | Get-Member

# Output consists of string values:
$records | Select-Object -ExpandProperty Name | Get-Member
```

If a downstream cmdlet expects an object with a `Name` property, `-ExpandProperty` will break the required schema. If the downstream cmdlet expects raw strings directly, `-ExpandProperty` is usually the right choice.

When a property holds an **array**, expanding it can emit each array element into the pipeline; be clear whether you want a single collection or individual values.

## 9. `ForEach-Object` Transforms Each Pipeline Element

`ForEach-Object` is commonly used to apply logic to each object:

```powershell
$records |
    ForEach-Object {
        [pscustomobject]@{
            Name   = $_.Name
            Score  = $_.Score
            Grade  = $(if ($_.Score -ge 90) { 'A' } else { 'B-or-lower' })
        }
    }
```

On each iteration, `$_` is the current input object. The script block can produce one or more output objects; statements emitted to the success stream continue down the pipeline.

Compare two ways of looping:

```powershell
# Pipeline: each input object flows through the ForEach-Object cmdlet
$records | ForEach-Object { $_.Name }

# PowerShell language loop construct
foreach ($record in $records) {
    $record.Name
}
```

Both can yield similar output, yet differ in execution model, loop variable, streaming capability, and performance. The `foreach` statement generally fits collections already in memory; `ForEach-Object` fits direct pipeline streaming. Avoid using `ForEach-Object` merely to replace a simple property projection when `Select-Object -ExpandProperty` already states the intent clearly.

## 10. `Sort-Object`, `Group-Object`, and `Measure-Object` Change Output Shape

Sort records by score descending:

```powershell
$records |
    Sort-Object -Property Score -Descending
```

Group by pass status:

```powershell
$records |
    Group-Object -Property {
        if ($_.Score -ge 80) { 'pass' } else { 'retry' }
    }
```

`Group-Object` emits **group objects** with properties such as `Name`, `Count`, and `Group`, rather than simply returning the original records partitioned.

Compute statistics:

```powershell
$records |
    Measure-Object -Property Score -Average -Sum -Maximum -Minimum
```

`Measure-Object` emits a **statistics result object** whose properties can be read directly:

```powershell
$stats = $records |
    Measure-Object -Property Score -Average -Sum

Write-Output "Average=$($stats.Average); Sum=$($stats.Sum)"
```

**Not every cmdlet can stream an entire pipeline one object at a time immediately.** `Sort-Object` typically needs to collect input to sort; `Group-Object` needs to see all relevant elements; whereas filters like `Where-Object` can usually forward each object immediately.

## 11. `Format-Table` and `Format-List` Are for Display

Human-readable example:

```powershell
$records |
    Sort-Object Score -Descending |
    Format-Table Name, Score -AutoSize
```

However, do not continue business processing **after** `Format-Table`:

```powershell
# WRONG GOAL: after Format-Table, the original pipeline records are gone.
$records |
    Format-Table Name, Score |
    Export-Csv -Path './grades.csv' -NoTypeInformation
```

The snippet above illustrates a **mistake**, not how to export CSV. Formatting cmdlets produce internal data for the formatting system. Piping them into `Export-Csv` writes properties of formatting objects rather than the intended `Name`/`Score` columns.

Correct pattern:

```powershell
$records |
    Select-Object Name, Score |
    ConvertTo-Csv -NoTypeInformation
```

`ConvertTo-Csv` only emits **CSV text lines onto the pipeline**, so the example can be tested **without creating a file**. To save an actual file, use `Export-Csv -LiteralPath ...` at the final step and specify encoding, write permissions, and overwrite policy.

## 12. JSON/CSV Are the Boundary Between Objects and Text

PowerShell makes working with in-memory objects easy, but when communicating across networks, files, or external programs, you must **serialize/deserialize**:

```powershell
$records |
    Select-Object Name, Score |
    ConvertTo-Json -Depth 4
```

`ConvertTo-Json` returns a **JSON string**, not record objects. That JSON string can be saved, sent over stdout, or posted to an API, provided the receiver knows the **schema and encoding**.

In the reverse direction:

```powershell
$json = '[{"Name":"A","Score":60},{"Name":"B","Score":91}]'
$fromJson = $json | ConvertFrom-Json
$fromJson | Where-Object { $_.Score -ge 80 }
```

`ConvertFrom-Json` builds objects from the parsed data; types, nulls, arrays, and numbers may be represented differently from the original .NET objects. Do not treat JSON round-tripping as preserving all methods or exact object identity.

With CSV:

```powershell
$csv = @'
Name,Score
A,60
B,91
'@

$rows = $csv | ConvertFrom-Csv
$rows | Get-Member -MemberType NoteProperty
```

**Type trap:** `ConvertFrom-Csv` typically returns column values as **strings**. `Score='91'` looks numeric but is not necessarily `[int]91`; for numeric comparisons, parse and validate explicitly.

## 13. PowerShell Pipelines Have Collection Enumeration Rules

A script block emitting an array onto the success output stream normally causes PowerShell to **enumerate the elements**:

```powershell
function Get-Numbers {
    @(10, 20, 30)
}

Get-Numbers | ForEach-Object { "Item=$_" }
```

The output has three items, not one array object processed once (or three times as a whole). This is convenient for pipelines, though you must be careful when you want to send **a collection as a single data unit**.

Mechanisms such as the unary comma operator `,` or `Write-Output -NoEnumerate` help control enumeration in appropriate contexts:

```powershell
$array = @(10, 20, 30)

# Keep the array as one object when emitted directly from a function:
function Get-ArrayAsOneObject {
    ,@(10, 20, 30)
}
```

However, **subsequent** cmdlets may still actively enumerate the collection per their own contracts. When distinguishing "one array" from "multiple records," verify with `GetType()` and design explicit input/output types rather than relying on how the terminal prints output.

## 14. PowerShell Has Multiple Output Streams—Not Everything Is a Success Object

In PowerShell, the success output stream is what `|` normally connects. There are also diagnostic and control streams:

| Stream | Redirection Number | Example Mechanism |
| --- | ---: | --- |
| Success | `1` | Value-emitting expressions, `Write-Output` |
| Error | `2` | `Write-Error`, error records |
| Warning | `3` | `Write-Warning` |
| Verbose | `4` | `Write-Verbose` when enabled |
| Debug | `5` | `Write-Debug` |
| Information | `6` | `Write-Information`; `Write-Host` uses the Information mechanism in PowerShell 5+ |

Example:

```powershell
function Test-Streams {
    Write-Output 17
    Write-Warning 'Đây là cảnh báo'
    Write-Error 'Đây là lỗi minh họa'
}

Test-Streams | ForEach-Object { "Success item: $_" }
```

Normally only `17` enters `ForEach-Object` as success input. Warnings and errors go to the host via separate stream mechanisms, **not as business objects** in the pipeline above.

You can intentionally redirect streams—for example `2>&1` merges errors into the success stream—but **the error items may then be `ErrorRecord` objects**, not business records. Never merge streams merely to ignore errors and pretend the data is uniform.

## 15. Native Executables Are a Different Boundary from Cmdlet Pipelines

Executables such as `git.exe`, `python.exe`, or `curl.exe` typically communicate using **stdout/stderr as text or byte data**, rather than emitting `PSCustomObject` instances into PowerShell's success pipeline.

Example:

```powershell
# git must be installed and available on PATH:
git status --short | ForEach-Object { "Git line: $_" }
```

`git` outputs text according to its own protocol, which PowerShell passes along to the next command in the pipeline. You cannot write `$_.FileName` on each git line expecting a built-in property unless you have **parsed** the output.

When piping PowerShell objects into a native executable:

```powershell
# Illustrates an error-prone pattern:
# Get-Process | some-native-tool.exe
```

PowerShell has to **convert the input data** into a form the native program understands; .NET objects cannot automatically become strongly typed binary structs on the native side. For reliable communication, **serialize with a schema** (JSON/CSV/TSV) or pass a **structured argv list** matching the program's protocol.

PowerShell version, OS, and encoding/native-argument settings can affect this boundary. Especially with Unicode, empty strings, quotes, and binary output, never generalize behavior from a single ASCII example.

## 16. What Is Parameter Binding?

In PowerShell, each cmdlet/function declares a set of **parameters** with distinct names, types, attributes, and pipeline-input capabilities. When you call:

```powershell
Get-Process -Name 'pwsh'
```

`-Name` is explicitly bound via PowerShell syntax/arguments. When you call:

```powershell
Get-Process | Select-Object -Property Name, Id
```

`Select-Object` accepts input **from the pipeline** via a supported parameter. PowerShell's **parameter binder** tries to map objects from the upstream command to pipeline-accepting parameters on the downstream command.

Two primary mechanisms:

1. **ByValue (`ValueFromPipeline`):** the incoming object is considered as **one complete value** to bind to a matching parameter.
2. **ByPropertyName (`ValueFromPipelineByPropertyName`):** the binder checks whether **an object property name** matches the name or alias of an accepting parameter and uses that property's value.

**Not every parameter supports pipeline input.** A command having a `-Path` parameter does not mean piping an arbitrary object into `command | ...` will automatically bind `-Path`.

## 17. ByValue: Receiving the Incoming Object Itself

Create a side-effect-free advanced function:

```powershell
function Add-Label {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipeline = $true)]
        [string] $Text
    )

    process {
        "item: $Text"
    }
}

'alpha', 'beta' | Add-Label
```

The strings `'alpha'` and `'beta'` bind to `-Text` **by value**. The `process` block runs for each input object, emitting two output lines.

To observe the same mechanism on a built-in cmdlet **without modifying the system**:

```powershell
Get-Process |
    Select-Object -First 2 |
    Get-Member
```

`Get-Member` has a parameter accepting objects from the pipeline. The process objects are used to inspect types and members rather than parsing `Get-Process` display text.

The core of ByValue is whether **the input type matches the parameter type** under binder rules, not what the string looks like on screen.

## 18. ByPropertyName: Using the Value of a Property Matching the Parameter Name

The following function pulls name and count from **properties** of the input object:

```powershell
function Show-InventoryItem {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipelineByPropertyName = $true)]
        [string] $Name,

        [Parameter(ValueFromPipelineByPropertyName = $true)]
        [int] $Count
    )

    process {
        "Name=$Name; Count=$Count"
    }
}

$items = @(
    [pscustomobject]@{ Name = 'Keyboard'; Count = 2 }
    [pscustomobject]@{ Name = 'Mouse'; Count = 4 }
)

$items | Show-InventoryItem
```

The input consists of two objects with `Name` and `Count` properties. The binder finds parameters marked `ValueFromPipelineByPropertyName` and binds the corresponding property values.

If an object has a `ProductName` property instead of `Name`, the binder **does not guess** that `ProductName` means `Name`. You must reshape the input schema, declare a parameter alias, or map explicitly.

Non-pipeline calls can still pass parameters explicitly:

```powershell
Show-InventoryItem -Name 'Keyboard' -Count 2
```

## 19. ByValue vs. ByPropertyName in a Diagram

```text
Input object:
    [pscustomobject]@{
        Name  = 'Keyboard'
        Count = 2
    }

ByValue:
    passes the ENTIRE object to a parameter of compatible type

ByPropertyName:
    object.Name  -> parameter -Name
    object.Count -> parameter -Count
```

A parameter can declare **both flags**:

```powershell
[Parameter(
    ValueFromPipeline = $true,
    ValueFromPipelineByPropertyName = $true
)]
```

However, this **does not guarantee PowerShell picks your business intent in every case**. When multiple parameters, parameter sets, and type conversions match simultaneously, binding can become unpredictable if the function design is ambiguous.

**Practical rule:** accept objects ByValue when you have a **clear input object type**; use ByPropertyName when property schemas are stable and you want to reuse a function with discrete parameters.

## 20. Parameter Aliases Also Participate in ByPropertyName

You can declare an alias for a parameter:

```powershell
function Show-UserLabel {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipelineByPropertyName = $true)]
        [Alias('UserName')]
        [string] $Name
    )

    process {
        "Hello, $Name"
    }
}

[pscustomobject]@{ UserName = 'Linh' } |
    Show-UserLabel
```

Here the input has a `UserName` property while the parameter is named `Name`. Because `UserName` is declared as an alias on the parameter, the binder can bind **by the aliased property name**.

Do not pile on vague aliases just to make every schema "work": if an object carries both `Name` and `UserName` with differing values, your interface should clearly specify precedence or reject conflicting input.

## 21. Data Types and Type Conversion During Binding

The binder evaluates the input object's type alongside PowerShell's type conversion rules. Never assume an object is compatible with a pipeline parameter merely because it renders like a string.

A general model of the order PowerShell checks pipeline binding:

1. **ByValue**, no type conversion required.
2. **ByPropertyName**, no type conversion required.
3. **ByValue**, with type conversion.
4. **ByPropertyName**, with type conversion.

This is a high-level model and **does not replace** checking parameter sets, explicitly supplied arguments, and cmdlet-specific logic.

```powershell
function Show-Double {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipeline = $true)]
        [int] $Number
    )
    process {
        $Number * 2
    }
}

10 | Show-Double
'10' | Show-Double
```

`10` as `Int32` matches directly. `'10'` can be converted to an integer; `'ten'` is not a valid number and produces a binding error.

**Do not treat automatic type conversion as complete validation**: dates, floating-point numbers, and CSV/JSON inputs may require dedicated parsing and schema checks.

## 22. Explicit Parameters and Pipeline Parameters Serve Different Roles

```powershell
function Prefix-Text {
    [CmdletBinding()]
    param(
        [string] $Prefix = '[item]',
        [Parameter(ValueFromPipeline = $true)]
        [string] $Text
    )
    process {
        "$Prefix $Text"
    }
}

'alpha', 'beta' | Prefix-Text -Prefix '[test]'
```

`-Prefix` is the shared configuration for the invocation; `-Text` receives each object from the pipeline. If a parameter is passed **explicitly**, do not assume PowerShell will overwrite it with pipeline data to match an undeclared intent.

When designing a function, separate parameters that act as **one-time configuration for the whole pipeline** from parameters representing **per-item data**. That prevents multiple parameters from competing for the same input type.

## 23. Inspect Metadata and Help Before Wiring Pipelines

```powershell
Get-Help Get-Item -Parameter LiteralPath
Get-Help Stop-Process -Parameter InputObject
Get-Help Stop-Process -Parameter Id
```

Help reports **Accept pipeline input?** with **ByValue** or **ByPropertyName**. Use it to verify a cmdlet's contract instead of guessing from an example that happens to work.

```powershell
$command = Get-Command Show-InventoryItem
$parameter = $command.Parameters['Name']

$parameter.Attributes |
    Where-Object {
        $_ -is [System.Management.Automation.ParameterAttribute]
    } |
    Select-Object ParameterSetName,
                  ValueFromPipeline,
                  ValueFromPipelineByPropertyName
```

This snippet requires `Show-InventoryItem` from Section 18; it only reads metadata and **does not invoke** the function. Pay attention to parameter sets: a parameter may accept pipeline input in one set but not in another.

## 24. `Trace-Command` to Observe Parameter Binding

When an object does not bind as expected:

```powershell
Trace-Command -Name ParameterBinding -PSHost -Expression {
    [pscustomobject]@{ Name = 'Demo'; Count = 2 } |
        Show-InventoryItem
}
```

`Trace-Command` shows which parameters and values the binder evaluated. **Never enable tracing on sensitive data**, because logs can capture arguments and variable values. Reproduce issues using dummy objects.

Trace output is for debugging, not a stable application contract. Rely on help/metadata and tests to establish contracts across PowerShell versions.

## 25. Advanced Functions and `[CmdletBinding()]`

```powershell
function ConvertTo-TaggedRecord {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipeline = $true)]
        [psobject] $InputObject,

        [string] $Tag = 'default'
    )

    process {
        [pscustomobject]@{
            Tag   = $Tag
            Value = $InputObject
        }
    }
}

1, 2, 3 | ConvertTo-TaggedRecord -Tag 'number'
```

`[CmdletBinding()]` enables **advanced function** features such as common parameters and cmdlet-style parameter binding. `[Parameter(ValueFromPipeline = $true)]` declares that `InputObject` accepts input ByValue.

`[psobject]` is very broad. It works well for examples, but does not enforce business schemas: production modules should use more specific types or validation logic.

The function returns `PSCustomObject` items with `Tag` and `Value`; do not format them into strings before passing them downstream.

## 26. `begin`, `process`, and `end`

```powershell
function Measure-InputNumber {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipeline = $true)]
        [int] $Number
    )

    begin {
        $count = 0
        $sum = 0
    }

    process {
        $count += 1
        $sum += $Number
        [pscustomobject]@{
            Number = $Number
            Double = $Number * 2
        }
    }

    end {
        Write-Verbose "Đã xử lý $count số; tổng=$sum"
    }
}

1..4 | Measure-InputNumber -Verbose
```

- **`begin`:** runs once before input objects; initializes resources/state.
- **`process`:** processes each bound input object and emits output.
- **`end`:** runs after input completes; suited for summaries or closing resources.

`Write-Verbose` emits diagnostics on the verbose stream, keeping them from becoming business records on the success stream. If a pipeline terminates abnormally, do not assume `end` always runs cleanup; critical resources need `try/finally` or proper disposal management.

## 27. Having a `process` Block Does Not Automatically Bind Parameters

```powershell
function Show-EachInput {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipeline = $true)]
        [string] $Text
    )

    process {
        "Received: $Text"
    }
}

'a', 'b', 'c' | Show-EachInput
```

PowerShell's binder assigns each object to `-Text` **before `process` uses it**. If you omit `ValueFromPipeline`, the `process` block does not automatically infer that `Text` should receive pipeline input.

The automatic `$input` variable plays a specific role in certain functions/script blocks; its enumeration behavior and scope are not equivalent to having a **typed pipeline parameter**. For public APIs, declaring explicit parameters and handling them in `process` is easier to verify.

## 28. Parameter Sets Express Valid Calling Combinations

```powershell
function Get-DemoValue {
    [CmdletBinding(DefaultParameterSetName = 'ByName')]
    param(
        [Parameter(ParameterSetName = 'ByName', Mandatory = $true)]
        [string] $Name,

        [Parameter(ParameterSetName = 'ById', Mandatory = $true)]
        [int] $Id
    )

    switch ($PSCmdlet.ParameterSetName) {
        'ByName' { "Find by Name: $Name" }
        'ById'   { "Find by Id: $Id" }
    }
}

Get-DemoValue -Name 'alpha'
Get-DemoValue -Id 42
```

`ParameterSetName` defines valid parameter combinations. Here `-Name` and `-Id` are treated as mutually exclusive lookup keys that cannot be passed together in one call.

When adding `ValueFromPipeline` or `ValueFromPipelineByPropertyName` to a function with multiple parameter sets, ensure an object binds cleanly to **one set**. If multiple sets match ambiguously, the binder throws an error instead of guessing intent.

## 29. Validation Attributes Do Not Replace Schema Checks

```powershell
function Show-ValidatedName {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipelineByPropertyName = $true)]
        [Alias('UserName')]
        [ValidateNotNullOrEmpty()]
        [string] $Name
    )

    process {
        if (-not $PSBoundParameters.ContainsKey('Name')) {
            throw 'Thiếu thuộc tính Name/UserName'
        }
        "Hello, $Name"
    }
}
```

`ValidateNotNullOrEmpty` validates **a value once bound**, but does not make the parameter mandatory. If a record lacks both `Name` and `UserName`, you need an explicit error policy or default value.

`$PSBoundParameters` holds the parameters bound for the current function/invocation; across multi-record pipelines, check presence and values on **every input** if schemas may vary. Never use a single check in `begin` to assume all subsequent records contain required properties.

If `Mandatory = $true` is set, PowerShell may interactively prompt when a parameter is missing. For CI and non-interactive scripts, design failures to be **explicit and immediate**, rather than silently hanging on an unanswered prompt.

## 30. Common Parameters and the Error Stream

Cmdlets and advanced functions generally support **common parameters** such as `-ErrorAction`, `-Verbose`, `-WarningAction`, `-OutVariable`, and `-ErrorVariable` as applicable.

```powershell
Get-Item -LiteralPath './missing-demo-file.txt' `
    -ErrorAction SilentlyContinue
```

`SilentlyContinue` suppresses display of a **non-terminating error**, but does not mean the operation succeeded. **Never use it to pretend a missing file exists.**

To turn a non-terminating error into a handleable terminating error:

```powershell
try {
    $item = Get-Item -LiteralPath './missing-demo-file.txt' `
        -ErrorAction Stop
    $item
}
catch {
    Write-Error "Không đọc được tệp: $($_.Exception.Message)"
}
```

`throw` typically produces a terminating error, while `Write-Error` typically emits a non-terminating error. This affects `try/catch` and whether the pipeline stops. For CI, specify clearly whether **one failing record continues or halts the entire job**.

## 31. `$?` and `$LASTEXITCODE` with Native Commands

```powershell
# Run only when git is on PATH.
git --version
$nativeStatus = $LASTEXITCODE

if ($nativeStatus -ne 0) {
    throw "git thất bại với exit code $nativeStatus"
}
```

`$LASTEXITCODE` typically holds the exit code of the most recent native executable. `$?` reflects the success status of the most recent PowerShell command, with nuances across command types and versions. **Do not treat both variables as the same**; store `$LASTEXITCODE` immediately after the native command you want to inspect.

Cmdlet errors are represented via **error records**, not equivalent to a native program's exit code. When a pipeline combines both, define the **error source and exit-code contract** for the entire workflow.

## 32. `SupportsShouldProcess`, `-WhatIf`, and `-Confirm`

Pipeline objects can flow straight into cmdlets that **apply changes**. Before writing such functionality, provide preview and confirmation support where appropriate.

```powershell
function Invoke-DemoChange {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param(
        [Parameter(ValueFromPipelineByPropertyName = $true)]
        [string] $Name
    )

    process {
        if ($PSCmdlet.ShouldProcess($Name, 'Simulate update')) {
            # Demo only prints info, does not modify system.
            "Would update: $Name"
        }
    }
}

[pscustomobject]@{ Name = 'sample' } |
    Invoke-DemoChange -WhatIf
```

`-WhatIf` requests simulating the action guarded by `ShouldProcess`. In this example, **no real changes occur** even without `-WhatIf`, because the body only prints text.

**Do not treat `[CmdletBinding(SupportsShouldProcess = $true)]` as an absolute safety guarantee.** If code calls a file-deletion API outside the `ShouldProcess` branch, `-WhatIf` will not prevent that action.

`-Confirm` and `ConfirmImpact` affect confirmation prompts on supporting cmdlets. For non-interactive CI, define an explicit confirmation contract instead of letting commands prompt an absent user.

## 33. `Get-Process | Stop-Process` Shows Both the Power and Risk of ByValue

The pipeline:

```powershell
# DO NOT actually run in this lesson:
# Get-Process -Name 'some-app' | Stop-Process
```

can pass **Process objects** ByValue into `Stop-Process`'s `InputObject` parameter. This is a **side-effecting** operation: selecting the wrong processes can have severe consequences.

First preview the list:

```powershell
Get-Process |
    Where-Object { $_.ProcessName -eq 'some-app' } |
    Select-Object Id, ProcessName
```

To test termination targeting safely:

```powershell
Get-Process -Name 'some-app' -ErrorAction SilentlyContinue |
    Stop-Process -WhatIf
```

`'some-app'` is a placeholder name, not a real target process. Never substitute someone else's process or a system process to test.

In real tasks, verify **identity, owner, and timing**; PIDs can be reused and processes may exit between preview and execution. Never convert objects to text hoping the binder still matches them properly.

## 34. File Processing Plan: Properties vs. `-LiteralPath`

A read-only pipeline:

```powershell
Get-ChildItem -LiteralPath './reports' -File -ErrorAction Stop |
    Where-Object { $_.Extension -eq '.tmp' } |
    Select-Object FullName, Length, LastWriteTime
```

If the directory does not exist, the example errors; do not create dummy files just to force it to pass. The goal is inspecting the **exact list** before taking action.

When a filename contains `[`, `]`, `*`, or `?`, `-LiteralPath` keeps the path string literal instead of parsing wildcards:

```powershell
# Preview only, no deletion:
Get-ChildItem -LiteralPath './reports' -File |
    Where-Object { $_.Extension -eq '.tmp' } |
    ForEach-Object {
        Remove-Item -LiteralPath $_.FullName -WhatIf
    }
```

When converting this pattern to real operations, also verify **directory scope, reparse points, permissions, and race conditions**.

Never assume `FullName` or `PSPath` binds to **every** `Path` parameter on every cmdlet. Inspect ByPropertyName metadata, aliases, parameter types, and how each cmdlet handles wildcards.

## 35. Case Study: From CSV to ByPropertyName Parameters

Suppose a CSV file has two columns `Name` and `Count`. We use an **in-memory** string to avoid writing files:

```powershell
$csv = @'
Name,Count
Keyboard,2
Mouse,4
'@

$rows = $csv | ConvertFrom-Csv
$rows | Get-Member -MemberType NoteProperty
```

The input has property names matching `Show-InventoryItem` from Section 18. However, `Count` from CSV is typically a **string**, whereas the function expects `[int]`. While the binder may convert some values, explicit validation is safer:

```powershell
$validated = $rows | ForEach-Object {
    $countNumber = 0
    if (-not [int]::TryParse($_.Count, [ref]$countNumber)) {
        throw "Count không hợp lệ cho $($_.Name)"
    }
    if ($countNumber -lt 0) {
        throw "Count không được âm cho $($_.Name)"
    }

    [pscustomobject]@{
        Name  = $_.Name
        Count = $countNumber
    }
}

$validated | Show-InventoryItem
```

Each `PSCustomObject` is reconstructed with a string `Name` and an integer `Count`. When passed to `Show-InventoryItem`, the binder receives validated properties and types.

This is a major advantage of the object pipeline: a **schema parsing/validation** step can stay separate from **business execution**. In real applications, also define rules for missing columns, duplicate names, blank lines, and record limits.

## 36. Case Study: Renaming Properties Before Binding

Suppose a cmdlet/function expects a parameter named `-LiteralPath`:

```powershell
function Show-LiteralPath {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipelineByPropertyName = $true)]
        [string] $LiteralPath
    )

    process {
        "Path=<$LiteralPath>"
    }
}
```

`FileInfo` objects usually have a `FullName` property, which does **not automatically match** `LiteralPath`. You can map the property name explicitly:

```powershell
Get-ChildItem -LiteralPath '.' -File |
    Select-Object @{
        Name       = 'LiteralPath'
        Expression = { $_.FullName }
    } |
    Show-LiteralPath
```

`Select-Object` builds new objects with a `LiteralPath` property; the binder maps that property to `-LiteralPath` by name. The function only prints output and **modifies no files**.

If the property name is wrong or the value has an incompatible type, binding will not happen as intended; use `Get-Member` after `Select-Object` to verify:

```powershell
Get-ChildItem -LiteralPath '.' -File |
    Select-Object @{
        Name = 'LiteralPath'
        Expression = { $_.FullName }
    } |
    Get-Member -MemberType NoteProperty
```

## 37. Case Study: Strongly Typed Process Report

Suppose we want to inspect a few processes by reported total CPU time without stopping any process:

```powershell
$report = Get-Process |
    Where-Object { $null -ne $_.CPU } |
    Sort-Object -Property CPU -Descending |
    Select-Object -First 5 -Property ProcessName, Id, CPU

$report | Format-Table -AutoSize
```

`CPU` from `Get-Process` represents cumulative CPU time per the object/runtime contract, **not instantaneous CPU percentage**. Process access permissions and property availability vary across OSes; reports should handle missing data.

If you need to export the report for another program:

```powershell
$report | ConvertTo-Json -Depth 3
```

Do not place `Format-Table` before `ConvertTo-Json`. Separating the **display** and **machine-readable** outputs prevents turning data into formatting objects.

## 38. Case Study: Feeding Tabular Data into Typed Functions

In Bash, a TSV table often requires column-parsing tools. In PowerShell, you can represent each record as an object first:

```powershell
$data = @(
    [pscustomobject]@{ HostName = 'web-01'; Port = 8080; Enabled = $true }
    [pscustomobject]@{ HostName = 'web-02'; Port = 8081; Enabled = $false }
)

$data |
    Where-Object { $_.Enabled -eq $true } |
    Select-Object HostName, Port |
    ConvertTo-Json -Depth 3
```

Here `Enabled` remains Boolean and `Port` remains numeric rather than text columns. If the real source comes from CSV, both properties usually need explicit **type parsing** before filtering or API calls.

Never use `Invoke-Expression` to build objects from data strings: it can **execute arbitrary code**. For external input, use proper CSV/JSON parsers, schema validation, and trusted-source restrictions.

## 39. Performance and How Pipelines Process Many Records

Filters like `Where-Object` and projections like `ForEach-Object` can typically process **one object at a time as it arrives**, reducing the need to hold all data in a large array.

Conversely:

- `Sort-Object` generally needs to collect all input before sorting.
- `Group-Object` must maintain group state.
- `Measure-Object` aggregates statistics without re-emitting every object, though final results complete only after all input arrives.
- `Select-Object -First N` can stop upstream before intended upstream side effects finish.

Do not treat `Get-Content file | ForEach-Object {...}` as the default approach for **large binary files**: `Get-Content` reads under text/encoding rules and can allocate many objects. Use byte-streaming APIs for binary data.

When building pipelines for millions of records, analyze **memory usage, materialized object counts, processing order, and per-record failure policies**. Short code does not guarantee low resource usage or stateless execution.

## 40. Diagnostic Checklist When a Pipeline Gives Wrong Results

When `A | B` does not behave as expected:

1. **Identify runtime:** Windows PowerShell 5.1 or PowerShell 7+? Are modules different across OSes?
2. **Inspect mid-pipeline objects:** insert `Get-Member` to verify types and properties instead of relying on display columns.
3. **Check streams:** success output, error stream, or native stdout?
4. **Check formatting:** is `Format-Table`/`Format-List` placed before a step needing business objects?
5. **Check enumeration:** is the object an array, element, `$null`, or nested collection?
6. **Check schema:** are property names `Name`, `FullName`, `LiteralPath` exact; did `-ExpandProperty` change the output shape?
7. **Check types:** `Int32`, `String`, Boolean, DateTime? Were CSV/JSON values parsed properly?
8. **Check metadata:** `Get-Help -Parameter` shows ByValue or ByPropertyName and which parameter set?
9. **Check aliases and type conversion:** could multiple binding paths be ambiguous?
10. **Check explicit parameters:** is `-Name ...` conflicting with pipeline input?
11. **Check `begin/process/end`:** are parameters annotated with `ValueFromPipeline` or `ValueFromPipelineByPropertyName`?
12. **Check errors:** is `-ErrorAction SilentlyContinue` hiding errors, or are unhandled error records present?
13. **Check native exit status:** was `$LASTEXITCODE` saved right after the native command?
14. **Check side effects:** does the final cmdlet modify files, processes, or services? Have scope and `-WhatIf` been checked?
15. **Use test data:** trace/debug only with non-sensitive objects and avoid running destructive operations.

Example stepping through stages:

```powershell
$source = Get-Process | Select-Object -First 3
$source | Get-Member

$selected = $source | Select-Object ProcessName, Id
$selected | Get-Member -MemberType NoteProperty
$selected | ConvertTo-Json -Depth 3
```

These steps are read-only. **Inspecting types before and after transformations** usually pinpoints schema changes faster than guessing from formatted display.

## 41. Parameter Binding Test Matrix

Assuming the advanced functions from earlier sections are loaded:

| Input | Function | Expected Outcome |
| --- | --- | --- |
| `'alpha'` | `Add-Label` | Binds ByValue, outputs `item: alpha` |
| `'beta'` | `Add-Label` | Binds ByValue, outputs `item: beta` |
| Object `{Name='A';Count=2}` | `Show-InventoryItem` | Binds `Name` and `Count` by property |
| Object with only `ProductName` | `Show-InventoryItem` | `Name` does not map automatically |
| Object `{UserName='Linh'}` | `Show-UserLabel` | Binds `Name` via `UserName` alias |
| Number `10` | `Show-Double` | Binds `Int32` directly |
| String `'10'` | `Show-Double` | Converts to `Int32` |
| String `'abc'` | `Show-Double` | Type conversion error, not treated as `0` |
| CSV `Count='2'` | `Show-InventoryItem` | Must parse/validate source before business logic |
| Object after `Select-Object Name` | Function expecting `Name` property | Property still exists |
| Value after `-ExpandProperty Name` | Function expecting `Name` property | Input is a string; schema is gone |
| Object after `Format-Table` | Function expecting original record | Do not expect pre-format record |
| Line-based native stdout | Function expecting typed object | Needs a schema-aware parser |

For every case, verify not only displayed values but also **types, output objects, the error stream, and absence of side effects**.

## 42. Differences Between Windows PowerShell 5.1 and PowerShell 7+

The concepts of **object pipelines, ByValue/ByPropertyName, advanced functions, `Get-Member`, and `Get-Help`** exist in both PowerShell lines. However, do not assume every native example or module behaves identically.

| Area | What to Verify |
| --- | --- |
| Cmdlets/modules | Are they available on the runtime/OS and returning the same object types? |
| Native argument passing | Quoting, empty strings, and argument lists |
| Native stdout/stderr | Encoding, redirection, and error classification |
| `ForEach-Object -Parallel` | Available in supporting PowerShell 7+, not default PS 5.1 |
| File output | Default encoding of `Out-File`/`Export-Csv` |
| `Get-Process` | Available properties and process access permissions depend on OS |
| Help/modules | Are the installed help and module versions matching? |

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$Host.Name
```

When discrepancies happen in CI, an IDE, or a service, inspect **the exact process running the task**, rather than extrapolating from your personal terminal.

## 43. Designing Pipeline Contracts for Reusable Modules

An advanced function used in a project should clearly declare:

- **Input type/schema:** accepts whole objects or specific properties? Which properties are required?
- **Data types:** is `Count` `Int32`, `Name` string, `Enabled` Boolean—or must they be parsed from text?
- **Pipeline binding:** which parameters use `ValueFromPipeline` and which use `ValueFromPipelineByPropertyName`?
- **Output type/schema:** what object type is emitted per record? Is order preserved?
- **Errors:** are invalid records skipped, emitted as non-terminating errors, or fatal via terminating errors?
- **Side effects:** does it write files, stop processes, or call the network? Does it implement `ShouldProcess`/`-WhatIf` where appropriate?
- **Streaming:** processes record-by-record or buffers all input in memory?
- **Native boundaries:** where does it convert to JSON/CSV/text/argv; how are encoding and exit status handled?
- **Runtime:** supports Windows PowerShell 5.1, PowerShell 7+, or platform-specific constraints?

Function names should also communicate intent. `ConvertTo-ValidatedRecord` suggests a non-destructive transformation/check; `Set-...`, `Remove-...`, or `Stop-...` indicate potential state modification. Following conventions and documenting pipeline parameters helps users spot risks before chaining commands.

**Design rule:** use **properties and types** to represent data, **parameters** to declare calling contracts, and **streams** to separate results from errors. Never use terminal-formatted strings as an implicit protocol between stages.

## 44. Practice Exercises

**Exercise 1 — Concept.** Explain the difference between `ps ... | grep ...` in Bash and `Get-Process | Where-Object` in PowerShell. At which stages does PowerShell retain .NET objects?

**Exercise 2 — Success stream.** Pipe `42`, `'hello'`, and a `PSCustomObject` into `Get-Member`. Why are the outputs not all the same type?

**Exercise 3 — Do not guess from the screen.** Run `Get-Process | Select-Object -First 1 | Get-Member` to find properties not necessarily displayed by default. Explain the difference between a **member** and a **displayed column**.

**Exercise 4 — Where-Object.** Create three records with integer `Score` values. Filter `Score -ge 80` and verify that the retained records preserve their pre-filter properties.

**Exercise 5 — Select-Object.** Select only `Name` and `Score` from records, then add a calculated property `Passed`. Check the type of `Passed` with `Get-Member`.

**Exercise 6 — ExpandProperty.** Compare `Select-Object -Property Name` with `-ExpandProperty Name`. Which command still emits objects with a `Name` property?

**Exercise 7 — ForEach-Object.** Write a transformation that increments `Count` by 1 for each record, emitting new `PSCustomObject` instances without mutating the source.

**Exercise 8 — Sort/Group/Measure.** Sort by `Score`, group by pass/fail, and compute the average. Name the output object type of each cmdlet.

**Exercise 9 — Format at the end.** Explain why `Get-Process | Format-Table | Export-Csv` is not the right way to export process properties. Write the correct pipeline.

**Exercise 10 — JSON.** Create two records, serialize with `ConvertTo-Json`, then read back with `ConvertFrom-Json`. Identify when the value is a string and when it is an object.

**Exercise 11 — CSV and types.** Use `ConvertFrom-Csv` with a `Score=91` column. Why must you check types before performing arithmetic or numeric comparisons?

**Exercise 12 — Array enumeration.** Write a function emitting `@(1,2,3)` and observe three pipeline elements. Use the unary comma to illustrate emitting a collection as one object.

**Exercise 13 — Output streams.** Create a function calling `Write-Output` for a number and `Write-Warning` for a message. Verify which object reaches `ForEach-Object` across `|`.

**Exercise 14 — Error stream.** Use `Write-Error` in a side-effect-free test function. Why does an error printed on screen not become a record matching the normal output schema?

**Exercise 15 — Native boundary.** Run `git status --short` in a test repo if Git is installed, or pick another read-only native command. Inspect the output as strings and note the parsing required to create properties.

**Exercise 16 — ByValue.** Run `'a','b' | Add-Label`. Explain why PowerShell can bind the input to `[string]$Text`.

**Exercise 17 — ByPropertyName.** Create objects with `Name` and `Count` and pipe them into `Show-InventoryItem`. Why is it unnecessary to write `-Name ... -Count ...` per record?

**Exercise 18 — Wrong property name.** Rename `Name` to `ProductName`. Test and explain the difference; fix the schema with `Select-Object` or by intentionally adding a parameter alias.

**Exercise 19 — Parameter alias.** Create an object `UserName='Linh'` and pipe it into `Show-UserLabel`. Explain why the aliased property binds.

**Exercise 20 — Types and conversion.** Pipe `10`, `'10'`, and `'abc'` into `Show-Double`. Distinguish exact type match, convertible input, and conversion error.

**Exercise 21 — Metadata.** Use `Get-Help -Parameter` and `Get-Command` metadata to identify which parameters support ByValue or ByPropertyName. If there are multiple parameter sets, describe the differences.

**Exercise 22 — Trace.** Run `Trace-Command -Name ParameterBinding` with non-sensitive dummy objects and `Show-InventoryItem`. Why should tracing not be enabled on data containing secrets?

**Exercise 23 — Advanced function.** Write a function accepting `[Parameter(ValueFromPipeline = $true)]` and returning a `PSCustomObject` with the original input plus a label. Test with three values.

**Exercise 24 — begin/process/end.** Count inputs across `begin`/`process` and log the total using `Write-Verbose` in `end`. Why should verbose output not be mixed into the business object stream?

**Exercise 25 — Parameter sets.** Create a function allowing `-Name` **or** `-Id`. Try passing both and explain the binding error.

**Exercise 26 — Validation.** Write a function accepting a non-empty `Name` property. Distinguish an empty value from an object missing the property altogether.

**Exercise 27 — ErrorAction.** Compare `Get-Item` with `-ErrorAction SilentlyContinue` and `-ErrorAction Stop` inside `try/catch` when the test path does not exist. Describe how CI should report the failure.

**Exercise 28 — Native exit.** After a read-only native command, save `$LASTEXITCODE` and inspect it. Why may checking `$?` after subsequent PowerShell commands fail to give the information you need?

**Exercise 29 — WhatIf.** Create an advanced function with `SupportsShouldProcess` that only prints results. Test `-WhatIf` and confirm no side effects occur. State the risk when real code bypasses `ShouldProcess`.

**Exercise 30 — System-modifying pipelines.** Explain how `Get-Process | Stop-Process` binds `Process` objects and what preview checks are required. **Do not stop real processes** in this exercise.

**Exercise 31 — Literal paths.** Use `Get-ChildItem` to list test files and print `FullName`. Why is `-LiteralPath` better than `-Path` for filenames containing `[` or `]`?

**Exercise 32 — Property mapping.** Create an object `FullName='C:\Demo\a.txt'`. Write a projection to `LiteralPath` and pipe it into `Show-LiteralPath` (print-only).

**Exercise 33 — CSV to function.** Use dummy CSV `Name,Count`; parse `Count` as an integer, reject `abc` and negative values, then bind via ByPropertyName.

**Exercise 34 — Process report.** Select a few processes, filter/sort, project properties, then export JSON. Explain why `Format-Table` must not precede JSON serialization.

**Exercise 35 — Comprehensive testing.** Design a function accepting record objects from the pipeline, with a shared configuration parameter, per-record validation, success object emission, clear error reporting, and preview support if modifying state. Write a test table covering valid types, missing properties, CSV strings, parse errors, empty pipelines, multiple records, and native commands.

## 45. Takeaways

- **PowerShell pipelines between cmdlets/functions can transfer .NET objects**, not just text; across native executables, understand text/byte boundaries and encoding.
- **The success stream differs from error, warning, verbose, debug, and information streams**. A message displayed on screen is not necessarily a record passing through `|`.
- **`Get-Member`, `Get-Help`, and `Get-Command`** verify types, properties, parameter sets, and pipeline input support before chaining commands.
- **`Where-Object` filters, `Select-Object` shapes new schemas, `ForEach-Object` transforms**, and `Sort-Object`/`Group-Object`/`Measure-Object` order or aggregate per their own contracts.
- **`Select-Object -ExpandProperty` emits property values**, stripping the prior object schema; do not confuse it with `Select-Object -Property`.
- **`Format-Table`/`Format-List` belong at the end of display pipelines**, never before `Export-Csv` or `ConvertTo-Json` when business data is needed.
- **ByValue (`ValueFromPipeline`) binds the whole object**, while **ByPropertyName (`ValueFromPipelineByPropertyName`) binds properties matching parameter names or aliases**.
- **Parameter binding also depends on type conversion, explicitly passed parameters, and parameter sets**. Never design APIs assuming PowerShell will always guess intent.
- **Advanced functions use `[CmdletBinding()]`, `param`, and `begin/process/end`** to declare pipeline contracts; validation should apply explicitly to every record.
- **`Write-Error` and `throw` differ**, just like `$?` and `$LASTEXITCODE`; do not let errors be swallowed or lost before the runner/CI inspects them.
- **`-WhatIf` only guards actions executed inside `ShouldProcess`**. Pipelines can send objects straight to deletion/termination cmdlets, so verify scope and permissions first.
- **CSV/JSON can alter data types**. Parse and validate schemas before binding typed parameters, especially for external sources.
- **Test objects, properties, types, error streams, output schemas, and side effects** on the exact PowerShell version and OS where the tool will run.

Understanding **the object pipeline and parameter binding** helps you write PowerShell commands that are concise and structured—and more importantly, **easy to reason about regarding what data flows downstream, which parameter receives it, and whether the next stage causes side effects**. That is the foundation for moving from manual terminal work to safe, verifiable automation scripts and modules.
