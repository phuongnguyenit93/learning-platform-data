# Distinguishing Display Formatting from Data Passed Downstream

When you run `Get-Process` in PowerShell, the screen displays a table of processes. Seeing that table, beginners often assume `Get-Process` "returns a text table." In reality, **PowerShell normally passes objects through the pipeline**; the table is simply rendered by the formatting system when results reach the end of the pipeline.

This distinction matters as soon as you attach another command. `Get-Process | Sort-Object CPU` sorts **process objects** by their `CPU` property. By contrast, `Get-Process | Format-Table | Sort-Object CPU` no longer means the same thing: `Format-Table` has already converted the objects into **formatting records** meant for the output system. The downstream command no longer sees the original process objects.

The lesson **"Distinguishing Display Formatting from Data Passed Downstream"**, in the **PowerShell** chapter, is part of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. Alongside paths, quoting, environment variables, stdin/stdout/stderr, pipelines, exit codes, and process control, learners must clearly understand **what actually travels through a pipeline** when automating PowerShell and integrating with Bash-style tools.

> **Core rule:** **Transform or select data first; format for human readers last.** `Select-Object`, `Where-Object`, `Sort-Object`, and `Group-Object` operate on objects. `Format-Table`, `Format-List`, and `Format-Wide` handle **presentation**, typically placed at the end of a chain targeting the screen. To export data, use `Export-Csv`, `ConvertTo-Json`, or an appropriate serializer; never mistake presentation text for structured data.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the difference between the **PowerShell object pipeline**, the **formatting system**, and **terminal/host rendering**.
- Distinguish objects carrying real properties from **displayed text** of those objects.
- Use `Get-Member`, `Select-Object`, and property expressions to inspect actual data.
- Explain why `Get-Process` prints a table yet `Get-Process | Where-Object ...` still filters by properties.
- Use `Format-Table`, `Format-List`, `Format-Wide`, and `Format-Custom` in the right places.
- Recognize internal formatting objects produced when `Format-*` is placed mid-pipeline.
- Sort, filter, group, measure, and calculate **before** formatting.
- Distinguish `Out-Host`, `Out-String`, `Out-File`, `Out-Null`, and `Write-Host`.
- Export CSV/JSON in the proper order, avoiding files filled with formatting metadata.
- Understand the difference between typed data and strings after serialization/stringification.
- Account for console width, ellipses, wrapping, and `-AutoSize`.
- Distinguish success output, error/warning/information streams, and native program output.
- Compare PowerShell's object pipeline with byte/text pipelines in Bash and `cmd.exe`.
- Build scripts that emit **machine-readable data** while printing **human-readable reports** without mixing them.
- Diagnose errors such as "cannot access property after `Format-Table`", "CSV contains `ClassId2e4f51ef...`", "JSON is just a table string", and "values truncated on screen."
- Complete exercises with answers and verify outputs at each pipeline boundary.

## 2. Three-Layer Model: Data, Formatting, Display

A PowerShell pipeline can pass through three layers:

~~~mermaid
flowchart LR
    A["Cmdlet produces objects"] --> B["Filter / select / compute / sort objects"]
    B --> C{"Destination?"}
    C -->|Data| D["Export-Csv / ConvertTo-Json / API"]
    C -->|Human reader| E["Format-Table / Format-List ..."]
    E --> F["Out-Host / screen / Out-String"]
    D --> G["Schema-structured file or string"]
    F --> H["Presentation text, width, and layout"]
~~~

| Layer | Purpose | Examples |
| --- | --- | --- |
| **Objects** | Data with properties, types, methods; processed by pipeline | `[pscustomobject]@{ Name='A'; Count=2 }` |
| **Formatting** | Decides visual arrangement for human readers | `Format-Table Name,Count` |
| **Rendering/output** | Sends formatted representation to host, text string, file, or device | `Out-Host`, `Out-String`, `Out-File` |

Crucially, **formatting** is not equivalent to "picking two properties for subsequent cmdlets." Even though the screen shows two columns, the pipeline stream after `Format-Table` no longer carries the same data properties preserved by `Select-Object`.

## 3. Consistent, Side-Effect-Free Sample Dataset

To distinguish formatting from data cleanly, use **in-memory data** rather than depending on live processes on the host.

~~~powershell
$items = @(
    [pscustomobject]@{
        Name = 'alpha'
        Category = 'api'
        Count = 12
        Enabled = $true
    }
    [pscustomobject]@{
        Name = 'beta'
        Category = 'worker'
        Count = 3
        Enabled = $false
    }
    [pscustomobject]@{
        Name = 'gamma'
        Category = 'api'
        Count = 25
        Enabled = $true
    }
)
~~~

Every object shares the same schema:

| Property | Expected Type | Role |
| --- | --- | --- |
| `Name` | String | Item identifier |
| `Category` | String | Group |
| `Count` | Integer | Quantity |
| `Enabled` | Boolean | Status |

Reusing this dataset throughout the lesson prevents confusion caused by `Get-Process` varying by OS, PowerShell version, permissions, or live process state.

### Printing to the Screen

~~~powershell
$items
~~~

PowerShell automatically renders the objects as an appropriate table or list. **You did not call `Format-Table`**, yet you see a tabular layout: this is **automatic formatting**.

## 4. When You Type a Variable in the Console, What Flows?

~~~powershell
$items
~~~

In PowerShell, a standalone expression in an output position sends its values to the **success output stream**. The console receives them at the end of the pipeline and formats them for reading.

Try:

~~~powershell
$items | Get-Member
~~~

You see the object type, properties, and members recognized by PowerShell. This proves what flows through the pipeline **is not three pre-columned lines of text**.

### Inspecting One Element's Type and Properties

~~~powershell
$items[0].GetType().FullName
$items[0].Count
$items[0].Enabled
~~~

For `[pscustomobject]`, the .NET wrapper type name and the properties you attached are two distinct aspects. To inspect the schema, `Get-Member` or enumerating `PSObject.Properties` is usually more informative than `.GetType()` alone.

~~~powershell
$items[0].PSObject.Properties |
    Select-Object Name, MemberType, TypeNameOfValue, Value
~~~

This inspects **property metadata** of an object. Its output is itself objects that PowerShell formats when displayed.

## 5. Object Pipelines vs. Text Pipelines

In Bash, pipelines typically pass **byte streams** across file descriptors:

~~~bash
printf '%s\n' alpha beta gamma | grep beta
~~~

`grep` reads bytes/text from stdin and writes bytes/text to stdout.

In PowerShell with cmdlets:

~~~powershell
$items |
    Where-Object { $_.Count -gt 10 } |
    Sort-Object Count |
    Select-Object Name, Count
~~~

`Where-Object` and `Sort-Object` receive **PowerShell objects** from the success stream, while `Select-Object` builds a new projection containing the selected properties. When the terminal displays a two-column table, that is handled by the formatting system at the **end** of the chain.

### Conceptual Comparison

| Aspect | Typical Bash Pipeline | PowerShell Pipeline Between Cmdlets |
| --- | --- | --- |
| Unit transferred | Byte stream / text lines parsed by apps | Object instances |
| Need text parsing for fields? | Usually yes, unless structured or binary protocol | Usually no, when cmdlets expose proper properties |
| Preserves Number/Boolean types? | Not by default across text streams | Preserves types/properties across stages |
| Table display means table is data? | Program-dependent, often text | **No** |
| Crossing to native executable | Native stdin/stdout streams | Requires bridging PowerShell/native conversion |

**Never claim PowerShell always passes objects across every process.** Whenever a pipeline crosses a **native executable**, a conversion boundary to text/byte streams occurs. That boundary is covered near the end of this lesson.

## 6. Automatic Formatting: A Table Is Not the Data

Example:

~~~powershell
Get-Process | Select-Object -First 3
~~~

You might see columns such as `Handles`, `CPU`, `Id`, or `ProcessName`. That is a **default view** selected by PowerShell for that object type and environment.

A process object typically has many more properties than the columns displayed:

~~~powershell
Get-Process |
    Select-Object -First 1 |
    Get-Member -MemberType Properties
~~~

### Default Views Are Not Schemas

PowerShell uses type names, format views, default display property sets, host width, and collection shape to choose rendering. Consequently:

- `Path` not appearing in the table does not mean the `Path` property is missing.
- A blank column value could be `$null`, access denied, or unformatted.
- A table may display only a subset of properties.
- Differing column widths between two terminals do not mean the underlying data differs.
- Running in a script/CI with redirected output can alter rendering.

**To know the actual data, inspect properties** rather than inferring from terminal-chosen columns.

## 7. `Get-Member`: Inspecting Data Before Formatting

~~~powershell
$items | Get-Member
~~~

`Get-Member` reveals the members on the objects **entering the cmdlet**, such as `NoteProperty`, `Property`, `ScriptProperty`, or `Method`.

### Inspecting the Collection Object Itself

~~~powershell
Get-Member -InputObject $items
~~~

With `-InputObject`, you inspect **the array itself** rather than elements enumerated by the pipeline. Compare:

~~~powershell
$items | Get-Member
Get-Member -InputObject $items
~~~

One describes the elements; the other describes the array/collection. This difference comes from **pipeline enumeration**, not the formatter.

### Inspect Suspect Boundaries Before Errors Appear

~~~powershell
$items | Select-Object Name, Count | Get-Member
~~~

and:

~~~powershell
$items | Format-Table Name, Count | Get-Member
~~~

The two outputs are **fundamentally different**, because `Format-Table` no longer emits the original data objects.

## 8. `Select-Object`: Selecting Data, Not Just Presentation

~~~powershell
$selected = $items | Select-Object Name, Count

$selected | Get-Member
$selected[0].Name
$selected[0].Count
~~~

`Select-Object` constructs new objects with the chosen properties. Downstream commands can still read `.Count`, sort numerically, or export to CSV.

~~~powershell
$selected |
    Where-Object { $_.Count -ge 10 } |
    Sort-Object Count -Descending
~~~

With calculated properties:

~~~powershell
$items | Select-Object Name, Category, @{Name='DoubleCount'; Expression={$_.Count * 2}}
~~~

`DoubleCount` remains **data**, not formatted table text.

### Do Not Misunderstand `Select-Object -ExpandProperty`

~~~powershell
$items | Select-Object -ExpandProperty Name
~~~

This emits **the string values** of the `Name` property, not `PSCustomObject` records retaining `Category` or `Count`. It is an intentional data transformation—distinct from `Format-Table`, yet it still drops other properties.

## 9. `Format-Table`: Turning Objects into Formatting Records

~~~powershell
$items | Format-Table Name, Count
~~~

At the end of a pipeline, this cleanly **displays a readable table**.

However:

~~~powershell
$formatted = @($items | Format-Table Name, Count)
$formatted | Get-Member
~~~

Now `$formatted` holds internal formatting objects, not data objects carrying the original `Name` and `Count` properties.

Typical type names seen include:

~~~text
Microsoft.PowerShell.Commands.Internal.Format.FormatStartData
Microsoft.PowerShell.Commands.Internal.Format.GroupStartData
Microsoft.PowerShell.Commands.Internal.Format.FormatEntryData
Microsoft.PowerShell.Commands.Internal.Format.GroupEndData
Microsoft.PowerShell.Commands.Internal.Format.FormatEndData
~~~

These are **inputs for PowerShell's output system**, not a business data schema to filter or serialize.

### Key Conclusion

`Format-Table` does not merely "tag objects with table mode" for downstream steps. It produces **layout-description data**. Almost no object-processing cmdlet **should appear after `Format-Table`**.

## 10. Mistake: Formatting Before Sorting

Wrong:

~~~powershell
$items |
    Format-Table Name, Count |
    Sort-Object Count
~~~

Here `Sort-Object` no longer sorts items by the dataset's `Count` property. It receives **formatting records**.

Right:

~~~powershell
$items |
    Sort-Object Count -Descending |
    Format-Table Name, Count
~~~

If machine-readable output is still needed:

~~~powershell
$sorted = $items | Sort-Object Count -Descending
$sorted | Export-Csv -LiteralPath './items.csv' -NoTypeInformation
~~~

**Rule:** Compute → filter → sort → select fields → export data or format last. Never start with a formatter and try to "recover" data by parsing text.

## 11. Mistake: Formatting Before Filtering with `Where-Object`

Wrong:

~~~powershell
$items |
    Format-Table Name, Count |
    Where-Object { $_.Count -gt 10 }
~~~

`$_.Count` here **is no longer each item's `Count` property**. The result is empty or nonsensical.

Right:

~~~powershell
$items |
    Where-Object { $_.Count -gt 10 } |
    Format-Table Name, Count
~~~

If you need both the item count and the list:

~~~powershell
$filtered = @($items | Where-Object { $_.Count -gt 10 })

$filtered | Format-Table Name, Count
$filtered.Count
~~~

`$filtered.Count` is the **array length**, whereas `$filtered[0].Count` is the business property on the first object. Keep both meanings clear when both variable and property are named `Count`.

## 12. Mistake: Formatting Before Measuring

Wrong:

~~~powershell
$items | Format-Table Name, Count | Measure-Object
~~~

`Measure-Object` ends up counting **formatting records** or inspecting objects without the business schema; the numbers no longer match your items.

Right:

~~~powershell
$items | Measure-Object
$items | Measure-Object -Property Count -Sum -Average -Maximum
~~~

Values like `Sum`, `Average`, and `Maximum` live on **the `Measure-Object` result object**:

~~~powershell
$summary = $items | Measure-Object -Property Count -Sum -Average

$summary.Count
$summary.Sum
$summary.Average
~~~

The console may print a property table for the summary, yet the result remains an object. Never parse a line like `Sum : 40` to extract the number 40.

## 13. Where Should `Format-Table` Live?

Pattern when **the consumer is a human**:

~~~powershell
$items |
    Where-Object { $_.Enabled } |
    Sort-Object Count -Descending |
    Select-Object Name, Category, Count |
    Format-Table -AutoSize
~~~

Pattern when **the consumer is another program**:

~~~powershell
$data = $items |
    Where-Object { $_.Enabled } |
    Sort-Object Count -Descending |
    Select-Object Name, Category, Count

$data | ConvertTo-Json -Depth 3
~~~

Note that `ConvertTo-Json` produces a **JSON string** at the end for output rather than keeping `PSCustomObject` instances afterward. Keep `$data` as live objects if further field operations remain, and serialize **at the transport/file boundary**.

### Putting Formatters Last Is Not Always About Screen Output Only

If your final deliverable is a **human-readable text report file** rather than structured data, `Format-Table | Out-String` or `Out-File` can be appropriate. At that point, however, you are generating a **presentation document**, not a machine-readable CSV/JSON schema.

## 14. The Four Common Formatting Cmdlets

PowerShell offers four cmdlets to prepare **presentation records** for the output system:

| Cmdlet | Purpose | When to Choose |
| --- | --- | --- |
| `Format-Table` | Columns, typically one row per item | Quick overview of objects with a few properties |
| `Format-List` | Each item as a name/value list | Viewing long properties or many fields |
| `Format-Wide` | Multiple columns, typically one property per item | Listing short names, labels, or paths |
| `Format-Custom` | Deep nested structure display | Visually inspecting complex object graphs |

Examples on the same dataset:

~~~powershell
$items | Format-Table Name, Category, Count
$items | Format-List Name, Category, Count, Enabled
$items | Format-Wide -Property Name -Column 2
$items | Format-Custom -Depth 2
~~~

### What Do They Have in Common?

**All four are for display.** After any `Format-*`, the pipeline no longer carries the original data objects for `Where-Object`, `Export-Csv`, or `Group-Object` to process normally.

### How Do They Differ from `Select-Object`?

~~~powershell
$items | Select-Object Name, Count
~~~

still emits data objects. By contrast:

~~~powershell
$items | Format-List Name, Count
~~~

emits layout instructions for the output system. Both can **look similar on screen** in some cases yet behave completely differently in terms of downstream pipeline data.

## 15. `Format-List` Is Not an Object "Converted to a Hashtable"

Running:

~~~powershell
$items[0] | Format-List *
~~~

may display:

~~~text
Name     : alpha
Category : api
Count    : 12
Enabled  : True
~~~

That is **displayed text**, not a dictionary/hashtable passed downstream. You cannot do:

~~~powershell
$items[0] | Format-List * | ForEach-Object { $_.Count }
~~~

expecting to extract the number 12 from formatting records.

Correct:

~~~powershell
$items[0].Count
~~~

or:

~~~powershell
$items | Select-Object -Property Name, Count
~~~

### When Is `Format-List *` Useful?

For quickly inspecting many properties of an object on screen or writing a **human-readable report** in a test environment. However, for objects holding tokens, credentials, or private info, `*` can expose fields you never meant to disclose. For shared logs, select safe properties explicitly.

## 16. `Format-Table -AutoSize` and Buffering Latency

~~~powershell
$items | Format-Table Name, Category, Count -AutoSize
~~~

`-AutoSize` lets the formatting system calculate column widths from the input data. The tradeoff: **it may have to buffer input before displaying anything**, increasing latency and memory usage, especially on very long or streaming pipelines.

### Long Stream Example

~~~powershell
1..1000 | ForEach-Object {
    [pscustomobject]@{
        Index = $_
        Label = ('item-{0}' -f $_)
    }
} | Format-Table -AutoSize
~~~

For an unbounded stream, `-AutoSize` is a poor choice if you want to watch items arrive immediately.

### `-Wrap` and Viewing Wide Columns

~~~powershell
$items | Format-Table Name, Category, Count -Wrap
~~~

`-Wrap` wraps long cell values across lines instead of truncating horizontally, depending on display context. It makes tables taller, **without changing property types or values**.

**Rule:** Never use `-AutoSize` to "fix a data-loss bug." When full data is required, access properties directly or serialize; a table is strictly presentation.

## 17. Screen Truncation Does Not Mean the Object Was Truncated

Suppose an item has a very long name:

~~~powershell
$longItem = [pscustomobject]@{
    Name = 'a-very-long-service-name-used-for-diagnostics'
    Count = 20
}

$longItem | Format-Table Name, Count
~~~

In a narrow terminal, PowerShell may truncate columns with ellipses or alter the layout.

Inspect the actual data:

~~~powershell
$longItem.Name
$longItem.Name.Length
~~~

Alternative display options:

~~~powershell
$longItem | Format-List Name, Count
$longItem | Format-Table Name, Count -Wrap
$longItem | Format-Table Name, Count | Out-String -Width 160
~~~

These change **presentation** without lengthening the source value or restoring bytes already missing from the original string.

### Two Kinds of "Truncation"

1. **View-only truncation:** the original object remains intact and full values are accessible via properties.
2. **Truncation in input data/serializer/CLI:** data was already lost upstream; widening the table will not recover it.

To tell them apart, inspect the real property with `.Length` and `Get-Member`, compare values before formatting, or inspect structured output.

## 18. `Format-Table -GroupBy` Differs from `Group-Object`

Two commands that look similar yet serve different purposes.

Group formatting for human readers:

~~~powershell
$items |
    Sort-Object Category, Name |
    Format-Table Name, Count -GroupBy Category
~~~

The display shows group headers and tables, **without creating data group objects** for downstream commands.

Actual data grouping:

~~~powershell
$groups = $items | Group-Object Category

$groups | Get-Member
$groups | Select-Object Name, Count
~~~

`Group-Object` returns **group information objects** with properties such as `Name`, `Count`, and `Group`. You can process them further:

~~~powershell
$groups |
    ForEach-Object {
        [pscustomobject]@{
            Category = $_.Name
            ItemCount = $_.Count
        }
    }
~~~

### Avoid Confusing `Count` Across Layers

- `$items[0].Count`: business quantity of the first item.
- `$groups[0].Count`: number of items in the group.
- `$items.Count`: number of items in the array.

Identical property names can carry distinct meanings. Use descriptive names like `ItemCount`, `TotalCount`, or `Quantity` when shaping output schemas.

## 19. Calculated Properties in Formatters vs. `Select-Object`

Both accept `@{Name=...;Expression=...}` expressions, yet **their outputs differ**.

Presenting a virtual display column:

~~~powershell
$items | Format-Table Name, @{
    Label = 'Triple'
    Expression = { $_.Count * 3 }
}
~~~

Here the expression runs **inside the view**, adding no property to data objects for downstream steps.

Creating a real property:

~~~powershell
$withTriple = $items | Select-Object Name, @{
    Name = 'Triple'
    Expression = { $_.Count * 3 }
}

$withTriple | Get-Member
$withTriple | Where-Object { $_.Triple -ge 30 }
~~~

When formatting numbers for display:

~~~powershell
$items | Format-Table Name, @{
    Label = 'CountDisplay'
    Expression = { '{0:N0}' -f $_.Count }
}
~~~

`CountDisplay` here is a presentation string produced by the format expression. Keep `Count` numeric for calculations rather than parsing thousand-separated strings.

## 20. `Out-Host`: Displays Output Without Returning Pipeline Data

~~~powershell
$items | Out-Host
~~~

`Out-Host` sends formatted content to the host for display. It **does not forward data objects** down the success stream like `Select-Object`.

Example:

~~~powershell
$result = $items | Out-Host
$null -eq $result
~~~

`$result` is normally `$null` because the output was consumed for display.

### Never Place `Out-Host` Mid-Pipeline When Data Is Still Needed

Wrong:

~~~powershell
$items | Out-Host | Export-Csv -LiteralPath './items.csv'
~~~

You consumed the data into the host, leaving nothing for the exporter.

Right:

~~~powershell
$items | Export-Csv -LiteralPath './items.csv' -NoTypeInformation
$items | Format-Table Name, Count | Out-Host
~~~

Branch from a single stored dataset. This example creates/overwrites `items.csv` in the working directory; run only in a test folder and check permissions.

## 21. `Out-String`: Converts Presentation into Strings

~~~powershell
$text = $items | Format-Table Name, Count | Out-String
$text.GetType().FullName
~~~

`Out-String` renders a **text representation**, usually a multi-line string containing the table layout. Afterward:

~~~powershell
$text | Get-Member
~~~

inspects **String**, not items with `Name` and `Count` properties.

### `-Stream` Emits Separate Line Strings

~~~powershell
$lines = @(
    $items | Format-Table Name, Count | Out-String -Stream
)

$lines | Get-Member
~~~

`-Stream` emits each rendered line as an individual string. Yet those lines include headers, underline dashes, blank lines, and padding spaces; they are **not schema records** like CSV.

### `Out-String -Width`

~~~powershell
$text = $items |
    Format-Table Name, Category, Count |
    Out-String -Width 120
~~~

`-Width` requests a rendering line width; great for text reports, yet still not structured data. Never parse it with `-split '  +'` expecting reliability: column alignment and spacing vary with width, PowerShell version, and text values.

## 22. `Out-File` and `>` Redirection Create Text, Not CSV

To save a **tabular text report**:

~~~powershell
$items |
    Format-Table Name, Category, Count |
    Out-File -LiteralPath './items-report.txt' -Width 120 -Encoding utf8
~~~

This is a **human-readable text file**, not serialized objects with full properties.

Conversely, to save **data**:

~~~powershell
$items |
    Select-Object Name, Category, Count, Enabled |
    Export-Csv -LiteralPath './items-data.csv' -NoTypeInformation -Encoding utf8
~~~

### `>` in PowerShell

~~~powershell
$items > './display.txt'
~~~

Redirecting **PowerShell objects** writes formatted text through the output system, not a full-schema CSV/JSON file. Never rely on `>` to "export objects."

**Important version exception:** PowerShell 7.4+ changed native **command stdout** redirection to preserve raw bytes. That rule **does not turn an object pipeline into a structured file**; keep PowerShell commands and native executables distinct.

### Encoding Considerations

`-Encoding utf8` specifies encoding on many exporters/output cmdlets. BOM behavior and defaults differ between Windows PowerShell 5.1 and PowerShell 7+. If a downstream consumer requires a specific UTF-8 variant, verify on the exact PowerShell version rather than judging by file extension.

## 23. `Out-Null`: Discarding Success Objects Intentionally

~~~powershell
$items | Out-Null
~~~

`Out-Null` consumes success pipeline output and discards it without producing formatting records downstream.

Common usage:

~~~powershell
New-Item -ItemType Directory -Path './demo-output' -Force | Out-Null
~~~

This creates a directory; run only inside a chosen sandbox. `Out-Null` only discards the `New-Item` return object—it **does not suppress all warnings/errors**, prevent directory creation, or erase operation failure codes.

### Never Use `Out-Null` to Hide Failures

~~~powershell
# Discarding output does not turn an error into success:
# Invoke-SomeOperation | Out-Null
~~~

To react to failures, distinguish non-terminating errors, terminating exceptions, `-ErrorAction Stop`, and native exit codes. Never equate "nothing printed on screen" with task success.

## 24. `Write-Output` and `Write-Host` Have Different Contracts

~~~powershell
Write-Output 'hello'
~~~

`Write-Output` sends strings/objects into the **success output stream**. It can be captured in variables, piped to `ForEach-Object`, or redirected as data.

~~~powershell
Write-Host 'hello'
~~~

`Write-Host` primarily **displays messages to the user via the host**; in modern PowerShell it integrates with the **information stream**, yet is not intended to emit success objects for downstream cmdlets.

Example:

~~~powershell
$fromOutput = Write-Output 'alpha'
$fromHost = Write-Host 'beta'

$fromOutput
$null -eq $fromHost
~~~

Typically `$fromOutput` holds `'alpha'`, while `$fromHost` receives no data object on the success stream. `Write-Host` may still display text in the terminal.

### Usage Inside Functions

Wrong if the caller expects objects:

~~~powershell
function Get-StatusWrong {
    Write-Host 'ready'
}

$result = Get-StatusWrong
~~~

The caller receives no `'ready'` success data object.

Right:

~~~powershell
function Get-Status {
    [pscustomobject]@{
        State = 'ready'
        Ok = $true
    }
}

$result = Get-Status
$result.Ok
~~~

Log messages belong in `Write-Verbose`, `Write-Information`, or `Write-Warning`, rather than mixing log text into success data.

## 25. `Write-Host` Should Not Be Confused with Native Stdout

PowerShell has multiple **PowerShell-internal streams**: success (1), error (2), warning (3), verbose (4), debug (5), information (6), plus host/progress mechanisms.

Several cmdlets:

~~~powershell
Write-Output 'data'
Write-Warning 'warning'
Write-Verbose 'verbose detail' -Verbose
Write-Information 'information detail' -InformationAction Continue
Write-Host 'for human eyes'
~~~

These lines **do not share the same data semantics**.

### Why Does This Relate to Formatters?

- `Write-Output` emits objects formatted at the end of the pipeline.
- `Write-Host` targets display; it is not meant for `Where-Object`.
- `Write-Warning` and `Write-Error` send diagnostics on non-success streams.
- `Format-Table` formats success objects; it does not turn warnings, errors, or progress into data object fields.

You can redirect streams using `2>` or `6>` when needed. However, **merging streams** can mix error records or diagnostic text into machine-readable data; never dump merged streams into CSV assuming it stays valid.

## 26. `Tee-Object`: Keeps the Pipeline Going, Yet Its File Is Still Text

~~~powershell
$items |
    Tee-Object -FilePath './preview.txt' |
    Where-Object { $_.Count -gt 10 } |
    Select-Object Name, Count
~~~

`Tee-Object` writes a formatted/cmdlet-rendered copy to a file while **forwarding objects** downstream. Yet `preview.txt` **is not automatically a full-schema serialization**.

### If You Need CSV and Still Want to Continue the Pipeline

Branch explicitly:

~~~powershell
$data = @($items | Where-Object { $_.Count -gt 10 })

$data | Export-Csv -LiteralPath './filtered.csv' -NoTypeInformation
$data | Sort-Object Count -Descending | Format-Table Name, Count
~~~

Storing `$data` as the single source of truth is clearer and easier to verify than parsing a `Tee-Object` file.

### Do Not Confuse `Tee-Object` with Bash `tee`

Bash `tee` reads and writes a **byte stream**; PowerShell `Tee-Object` reads and forwards **objects on the success stream**. Even when both write text files, their representations differ. Always check the input type each receives.

## 27. `Export-Csv`: Exports Object Properties, Not Formatted Tables

Correct pattern:

~~~powershell
$items |
    Select-Object Name, Category, Count, Enabled |
    Export-Csv -LiteralPath './items.csv' -NoTypeInformation -Encoding utf8
~~~

The CSV file contains headers and data columns matching the chosen schema, conceptually:

~~~csv
"Name","Category","Count","Enabled"
"alpha","api","12","True"
"beta","worker","3","False"
"gamma","api","25","True"
~~~

This is a **CSV text representation**, not live PowerShell objects. Re-importing:

~~~powershell
$restored = Import-Csv -LiteralPath './items.csv'
$restored | Get-Member
~~~

Properties returned by `Import-Csv` are **strings**, even though `Count` was an integer and `Enabled` was Boolean. For calculations, explicitly convert types with validation:

~~~powershell
$restored | ForEach-Object {
    [pscustomobject]@{
        Name = $_.Name
        Category = $_.Category
        Count = [int]$_.Count
        Enabled = [bool]::Parse($_.Enabled)
    }
}
~~~

With untrusted input, casting can throw; use explicit validation and error handling rather than blind casts.

## 28. Classic Pitfall: `Format-Table | Export-Csv`

Do not do:

~~~powershell
$items | Format-Table Name, Count | Export-Csv -LiteralPath './wrong.csv'
~~~

The exporter sees **formatting records** and exports their internal properties, yielding fields or values such as `ClassId2e4f51ef...`, `shapeInfo`, and formatting metadata instead of `Name` and `Count`.

### Why Does This Happen?

`Export-Csv` does not "look at the table on screen" and scrape the cells. It inspects the objects arriving from the pipeline and serializes their properties. After `Format-Table`, those objects are **format records**, not business data.

Correct:

~~~powershell
$items |
    Select-Object Name, Count |
    Export-Csv -LiteralPath './correct.csv' -NoTypeInformation
~~~

Similarly, `ConvertTo-Json` placed after `Format-Table` serializes presentation records instead of your intended JSON schema.

## 29. `ConvertTo-Json`: Schema-Structured Data, Not a Terminal Screenshot

To emit JSON for an API, another program, or tests:

~~~powershell
$exportData = @(
    $items |
        Select-Object Name, Category, Count, Enabled
)

$json = ConvertTo-Json -InputObject $exportData -Depth 4
$json
~~~

Expected JSON represents the data objects:

~~~json
[
  {
    "Name": "alpha",
    "Category": "api",
    "Count": 12,
    "Enabled": true
  },
  {
    "Name": "beta",
    "Category": "worker",
    "Count": 3,
    "Enabled": false
  },
  {
    "Name": "gamma",
    "Category": "api",
    "Count": 25,
    "Enabled": true
  }
]
~~~

`-InputObject $exportData` preserves **the data array** in this example. When piping objects through `|`, PowerShell unrolls collections; when only one item exists, check whether the consumer expects a **JSON object** or a **JSON array**.

### Why Does `-Depth` Matter?

`ConvertTo-Json` has a default serialization depth limit. For nested objects, insufficient depth turns deeper values into string descriptions instead of structured JSON. Specify an appropriate depth and inspect the output; avoid setting arbitrarily huge depths on complex or cyclic graphs.

### JSON Is Not a PowerShell Object

After `ConvertTo-Json`:

~~~powershell
$json.GetType().FullName
~~~

you hold a **`System.String`**. To recover objects:

~~~powershell
$parsed = $json | ConvertFrom-Json

$parsed[0].Name
$parsed[0].Count
~~~

`ConvertFrom-Json` constructs objects/collections from JSON text. Number and date types depend on parser and version; never assume exact restoration of every original .NET type or method.

## 30. Do Not Confuse `ConvertTo-Json` with `Format-List | Out-String`

Compare:

~~~powershell
# JSON data
$items | Select-Object Name, Count | ConvertTo-Json
~~~

and:

~~~powershell
# Presentation text for humans
$items | Format-List Name, Count | Out-String
~~~

Both produce a **String**, yet only the first follows **JSON serialization rules** with a key/value schema. The second depends on the **formatter**, line breaks, spacing, headers, and console width.

Never do:

~~~powershell
$text = $items | Format-List Name, Count | Out-String
$text | ConvertTo-Json
~~~

when you want a JSON array of records. That produces a **JSON string containing formatted text**, not a JSON array of items.

### Verify Structure Instead of Judging "It Looks Like JSON"

~~~powershell
$json = ConvertTo-Json -InputObject $items -Depth 4
$data = $json | ConvertFrom-Json

$data[0].Name
~~~

If you cannot access the expected properties after parsing back, inspect the serializer input **before** blaming the JSON formatter.

## 31. CSV and JSON Have Different Data-Type Contracts

| Aspect | CSV | JSON |
| --- | --- | --- |
| Schema | Header/column rows by convention | Keys and object/array structure |
| Numbers/Booleans | Typically re-imported as **strings** | Native numeric/Boolean/null literals |
| Nested objects | Require flattening or custom conventions | Supports nested arrays/objects |
| Human-readable form | Delimited/quoted text | JSON syntax text |
| PowerShell cmdlets | `Export-Csv` / `Import-Csv` | `ConvertTo-Json` / `ConvertFrom-Json` |
| Terminal width dependency | Should not depend | Should not depend |
| Live .NET method recovery | Not by default | Not by default |

### CSV and Locale Delimiters

CSV may use commas or another delimiter depending on system/consumer. PowerShell supports `-Delimiter` or `-UseCulture` where appropriate.

~~~powershell
$items |
    Select-Object Name, Category, Count |
    Export-Csv -LiteralPath './items-semicolon.csv' -Delimiter ';' -NoTypeInformation
~~~

When importing:

~~~powershell
Import-Csv -LiteralPath './items-semicolon.csv' -Delimiter ';'
~~~

Use the **exact same delimiter on both sides**, and confirm encoding/schema per the consumer's contract.

### CSV Formula Injection in Spreadsheets

Untrusted fields starting with characters like `=`, `+`, `-`, or `@` may be interpreted as formulas by spreadsheet apps when opened. `Export-Csv` is a CSV serializer—it **does not automatically solve spreadsheet application security**. For external data, apply escaping/sanitization appropriate **for spreadsheet consumers** without corrupting raw API data.

## 32. Preserving PowerShell Types: `Export-Clixml`

PowerShell also provides an XML serialization format tailored to PowerShell:

~~~powershell
$items | Export-Clixml -LiteralPath './items.clixml'

$restored = Import-Clixml -LiteralPath './items.clixml'
$restored | Get-Member
~~~

CLIXML works well for exchanging or storing data within the PowerShell ecosystem, preserving types better than plain CSV for supported objects.

However:

- Not every object preserves **methods, handles, open connections, or runspace state**.
- Many complex objects deserialize into property bags (deserialized representations).
- Not guaranteed portable across every PowerShell/.NET/OS version and object type.
- Never place CLIXML containing sensitive data in public locations.
- Never assume all CLIXML is "encrypted." Credential/secure-string protection depends on APIs, user context, and OS.

**Choose the serializer to match the consumer.** If the consumer is a web API, JSON fits naturally; if it is an internal PowerShell workflow with specific requirements, CLIXML may fit.

## 33. Data Types, Format Strings, and Culture

Example:

~~~powershell
$number = 1234.5

$number.GetType().FullName
'{0:N2}' -f $number
~~~

`$number` remains a numeric value, whereas the format expression returns a **presentation string** whose thousand/decimal separators depend on culture.

If you store:

~~~powershell
$display = '{0:N2}' -f $number
~~~

and feed `$display` into arithmetic or an API expecting a number, you force downstream consumers to handle **text** and risk locale bugs.

### Keep Raw Data Separate from Display Strings

~~~powershell
[pscustomobject]@{
    RawValue = $number
    DisplayValue = '{0:N2}' -f $number
}
~~~

`RawValue` serves calculations; `DisplayValue` serves UI. When exporting JSON/CSV, decide clearly which field consumers expect; never put a formatted string into an `Amount` field expecting a number.

### `ToString()` Is Not a General Data Serializer

Many .NET objects have a `ToString()` returning a short description or type name. An object with dozens of properties may render as a single summary string on `ToString()`.

~~~powershell
$items[0].ToString()
$items[0] | Get-Member
~~~

The outputs are not equivalent. **String representation does not guarantee preserving enough properties or types** to reconstruct the original object.

## 34. `Get-Content` Reads Text; `Import-Csv`/`ConvertFrom-Json` Read Structure

Reading a CSV file as plain text:

~~~powershell
$lines = Get-Content -LiteralPath './items.csv'

$lines | Get-Member
~~~

`Get-Content` defaults to emitting **String lines**. A comma-separated line **is not yet an object with fields**.

Reading as CSV:

~~~powershell
$rows = Import-Csv -LiteralPath './items.csv'

$rows | Get-Member
$rows[0].Name
~~~

Reading JSON as text and then parsing:

~~~powershell
$jsonText = Get-Content -LiteralPath './items.json' -Raw
$data = $jsonText | ConvertFrom-Json
~~~

`-Raw` keeps the JSON file as a single intact string instead of streaming line by line.

### Why Does Splitting Columns with `-split ','` Usually Fail?

CSV supports quoting/escaping rules, embedded commas inside fields, embedded newlines, and varying delimiters. Use `Import-Csv`, never naive `-split` calls, to parse real CSV schemas.

Likewise, never run regexes over a `Format-Table` layout and treat it as a stable data source.

## 35. Arrays, Pipeline Enumeration, and Output Shapes

PowerShell automatically enumerates many collections when sent down a pipeline. This affects **how many items the consumer sees**, independent of `Format-Table`.

~~~powershell
$array = @(1, 2, 3)

$array | Get-Member
Get-Member -InputObject $array
~~~

The first inspects the **elements**; the second inspects the **array object**.

### `Write-Output -NoEnumerate`

~~~powershell
$array = @(1, 2, 3)

Write-Output -InputObject $array -NoEnumerate |
    Get-Member
~~~

This keeps an array as **one input object** for the next cmdlet in this specific context. Downstream cmdlets may still enumerate or convert it per their contracts; verify in practice.

### Shape Differences for 0, 1, or Many Items

A PowerShell function emitting items individually can give a caller `$result` as:

- `$null` if zero items emitted.
- A scalar object if exactly one item emitted.
- An array if multiple items emitted.

To guarantee a uniform collection in the caller:

~~~powershell
$result = @( $items | Where-Object { $_.Count -gt 10 } )
$result.Count
~~~

For JSON APIs requiring an array, pass `ConvertTo-Json -InputObject $result` so output shape never flips based on item count.

## 36. PowerShell Functions: Every Uncaptured Expression Becomes Output

This is a bug source independent of formatting:

~~~powershell
function Get-DemoData {
    'starting'
    [pscustomobject]@{ Name = 'alpha'; Count = 12 }
}
~~~

Caller:

~~~powershell
$result = @(Get-DemoData)
$result.Count
~~~

`$result` holds **both `'starting'` and the data object**. PowerShell sends any uncaptured/unsuppressed expression value to the success stream.

### Writing Functions with Explicit Contracts

~~~powershell
function Get-DemoData {
    [CmdletBinding()]
    param()

    Write-Verbose 'Generating a data object'

    [pscustomobject]@{
        Name = 'alpha'
        Count = 12
    }
}
~~~

Caller:

~~~powershell
$data = Get-DemoData -Verbose
$data.Count
~~~

Verbose text goes to the verbose stream on demand, keeping the success output strictly as the **data object**.

### Multi-Step Functions Producing Stray Objects

~~~powershell
function New-ExampleDirectory {
    param([string]$Path)

    New-Item -ItemType Directory -Path $Path -Force
    [pscustomobject]@{ Path = $Path; Ok = $true }
}
~~~

This function emits both the `DirectoryInfo` object from `New-Item` and the result `PSCustomObject`. If the interface expects only one result record, explicitly discard intermediate output (e.g., `$null = New-Item ...`) and handle errors.

This is a **success-stream contract issue**, not something you fix by slapping `Format-Table` onto the end of the function.

## 37. `Return` and `Write-Output` Do Not Convert Objects to Text

Inside a PowerShell function:

~~~powershell
function Get-EnabledItems {
    param([object[]]$InputItems)

    foreach ($item in $InputItems) {
        if ($item.Enabled) {
            Write-Output $item
        }
    }
}
~~~

The caller receives data objects:

~~~powershell
$enabled = @(Get-EnabledItems -InputItems $items)
$enabled | Sort-Object Count -Descending
~~~

`return` controls function flow and optionally emits a value, rather than acting as a text-serialization boundary:

~~~powershell
function Get-OneItem {
    return [pscustomobject]@{ Name = 'one'; Count = 1 }
}
~~~

Audit **everything a function emits to the success stream across its whole body**. `Write-Host` emits nothing to the success stream, whereas any uncaptured expression emits output even without `return`.

## 38. Native Executables Are a Boundary Converting Objects to Text/Bytes

Example:

~~~powershell
$items | Select-Object Name, Count
~~~

Across cmdlets, objects keep their properties.

When piping input into a native executable like `findstr.exe` or `grep` (if installed), PowerShell must convert success objects into a **representation suited to the tool's stdin**.

~~~powershell
# Windows with findstr.exe:
'alpha', 'beta', 'gamma' | findstr.exe beta
~~~

Here the inputs are clean **strings**, so the native text filter works line by line.

### Never Feed Complex Objects Blindly to Native Text Parsers

Do not expect:

~~~powershell
$items | findstr.exe alpha
~~~

to use the exact console display table. The PowerShell/native bridge has its own conversion rules; text piped to a native command **is not guaranteed to match default table formatting**.

Instead, select the strings to filter:

~~~powershell
$items |
    Select-Object -ExpandProperty Name |
    findstr.exe alpha
~~~

Better yet, if filtering by property inside PowerShell, simply use:

~~~powershell
$items | Where-Object { $_.Name -like '*alpha*' }
~~~

### Passing Schema-Structured Data to Native Tools

If a native tool reads **CSV or JSON**, generate that format deliberately:

~~~powershell
$csvLines = $items | Select-Object Name, Count | ConvertTo-Csv -NoTypeInformation
$csvLines
~~~

`ConvertTo-Csv` emits **text lines** with CSV headers and quoting rather than `PSCustomObject` instances. When sending over stdin, verify encoding, newlines, and the native app's parser.

## 39. PowerShell on Windows, Linux, macOS: Object Pipelines Remain, Native Bridges Differ

PowerShell 7 runs cross-platform, while native executables, encodings, and terminal capabilities vary by OS.

| Context | What to Verify |
| --- | --- |
| Windows PowerShell 5.1 | Encoding/argument-passing behavior, cmdlets, .NET Framework runtime |
| PowerShell 7+ on Windows | Modern native argument passing and redirection behavior |
| PowerShell 7+ on Linux/macOS | POSIX executables, locale/terminal, `PATH` separator |
| WSL Bash | Bash text/byte pipeline, not a PowerShell object pipeline |
| PowerShell invoking Bash binary | JSON/CSV/text serves as the cross-process data boundary |
| Non-TTY CI/hosts | Width, ANSI rendering, encoding, and stdout handling may differ from interactive terminals |

### Never Assume Live PowerShell Objects Cross Process Boundaries

Example:

~~~text
PowerShell cmdlets → [object pipeline] → ConvertTo-Json → [UTF-8 text/bytes] → Bash/python/tool
~~~

On the receiving end, the app must **parse JSON** to reconstruct structured data.

Conversely, a native executable writes text/bytes to stdout; PowerShell surfaces lines/strings depending on invocation and version. It does not magically recognize CSV lines and rehydrate `PSCustomObject` instances automatically.

## 40. Native Stdout Redirection and PowerShell 7.4+

An easily misunderstood detail:

~~~powershell
& some-native-tool.exe > './native-output.bin'
~~~

In PowerShell 7.4+, redirecting **native command stdout** preserves byte streams in supported scenarios. Earlier versions may pass data through text encoding conversions.

**Do not overgeneralize** from this improvement to assume:

- `$items > file` writes raw .NET objects.
- `Format-Table` acts as a binary serializer.
- All mixed cmdlet/native pipelines preserve raw bytes.
- PowerShell 5.1 shares PowerShell 7.4+ behavior.
- Native tool file output automatically follows a schema.

When binary accuracy is critical, design a **byte-safe data path**, verify runtime version, and keep `Out-String`/`Format-Table` out of binary pipelines.

### Never Use Text Renderers on Binary Files

~~~powershell
# Wrong when intending to save binary data:
# Get-Content './input.bin' | Format-Table > './output.bin'
~~~

`Get-Content` lacks a single uniform byte-mode parameter across all PowerShell versions; when bytes are required, use appropriate file APIs or verified native redirection.

## 41. `$PSStyle`, ANSI Colors, and Output Rendering

PowerShell 7.2+ includes `$PSStyle` to control styling and ANSI output rendering, affecting whether ANSI sequences are preserved, stripped, or displayed across output contexts.

~~~powershell
if (Get-Variable -Name PSStyle -ErrorAction SilentlyContinue) {
    $PSStyle.OutputRendering
}
~~~

**Do not assume Windows PowerShell 5.1 defines `$PSStyle`** like PowerShell 7.

### Why Does This Matter for Data?

A string containing control characters or ANSI color sequences renders colored in terminals, yet when written to files or piped to native tools, escape codes may be stripped or retained depending on renderer and version.

For machine-readable data:

- Never embed color codes inside property fields.
- Keep object data clean and apply styling only at **host presentation**.
- Exchange data using JSON/CSV schemas.
- Verify actual output via parsers/tests rather than by eye.

### `Write-Host -ForegroundColor` Does Not Add Data Fields

~~~powershell
Write-Host 'OK' -ForegroundColor Green
~~~

That requests colored host output. It does not give a `PSCustomObject` a `StatusColor` property, return `Ok = $true`, or satisfy machine monitoring checks.

## 42. Diagnostic Case Study: Table Looks Right, Yet Exported File Is Broken

A team wants to export service statuses to CSV and writes:

~~~powershell
Get-Service |
    Format-Table Name, Status |
    Export-Csv -LiteralPath './services.csv' -NoTypeInformation
~~~

On screen, `Get-Service | Format-Table Name,Status` looks completely normal. Yet `services.csv` contains **formatting metadata**, not the expected `Name` and `Status` list.

### Step 1: Confirm Input Objects

~~~powershell
Get-Service |
    Select-Object -First 1 |
    Get-Member
~~~

Properties returned by `Get-Service` are accessible through the pipeline. This command does not modify service state; however, available services and property permissions vary by host and PowerShell session.

### Step 2: Inspect the Formatting Boundary

~~~powershell
Get-Service |
    Select-Object -First 2 |
    Format-Table Name, Status |
    Get-Member
~~~

Object types after the formatter show they are no longer service objects. Hence `Export-Csv` serializes unintended objects.

### Step 3: Fix the Pipeline Order

~~~powershell
Get-Service |
    Select-Object Name, Status |
    Export-Csv -LiteralPath './services.csv' -NoTypeInformation -Encoding utf8
~~~

Run in a writable test directory. `Export-Csv` overwrites existing files, so avoid paths with unbacked-up data.

### Step 4: Verify with a Parser

~~~powershell
$rows = @(Import-Csv -LiteralPath './services.csv')

$rows | Select-Object -First 3
$rows | Get-Member
~~~

Confirm the CSV has `Name` and `Status` columns, a reasonable row count, and no `ClassId2e4f51ef...` metadata.

### Step 5: Branch If You Want Both Export and Display

~~~powershell
$services = @(Get-Service | Select-Object Name, Status)

$services | Export-Csv -LiteralPath './services.csv' -NoTypeInformation
$services | Format-Table Name, Status
~~~

This is not "calling `Format-Table` twice." It keeps **one data source** and feeds two separate consumers: the exporter and the human reader.

## 43. Complete Script Example: Exporting Data and Reports Without Mixing Pipelines

Suppose you write `format-demo.ps1`, taking an existing output directory and writing **three separate artifacts**: CSV data, JSON data, and a text report, while also emitting filtered data objects on the success stream for the caller.

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$OutputDirectory
)

if (-not (Test-Path -LiteralPath $OutputDirectory -PathType Container)) {
    throw "Output directory does not exist: $OutputDirectory"
}

$items = @(
    [pscustomobject]@{
        Name = 'alpha'
        Category = 'api'
        Count = 12
        Enabled = $true
    }
    [pscustomobject]@{
        Name = 'beta'
        Category = 'worker'
        Count = 3
        Enabled = $false
    }
    [pscustomobject]@{
        Name = 'gamma'
        Category = 'api'
        Count = 25
        Enabled = $true
    }
)

# Keep data objects. Do not convert to format records or strings yet.
$report = @(
    $items |
        Where-Object { $_.Enabled } |
        Sort-Object Count -Descending |
        Select-Object Name, Category, Count, Enabled
)

$csvPath = Join-Path -Path $OutputDirectory -ChildPath 'enabled-items.csv'
$jsonPath = Join-Path -Path $OutputDirectory -ChildPath 'enabled-items.json'
$textPath = Join-Path -Path $OutputDirectory -ChildPath 'enabled-items.txt'

# Branch 1: data in CSV form.
$report |
    Export-Csv -LiteralPath $csvPath -NoTypeInformation -Encoding utf8

# Branch 2: JSON array of objects, with schema and typed values.
$json = ConvertTo-Json -InputObject $report -Depth 4
Set-Content -LiteralPath $jsonPath -Value $json -Encoding utf8

# Branch 3: human-readable formatted text report.
$report |
    Format-Table Name, Category, Count -AutoSize |
    Out-String -Width 100 |
    Set-Content -LiteralPath $textPath -Encoding utf8

Write-Verbose "Wrote data files to $OutputDirectory"

# Return contract to caller: data objects, NOT format records.
$report
~~~

### Testing in a Sandbox Directory

Save the script first, then run against a test directory you own:

~~~powershell
$testDir = Join-Path -Path (Get-Location).Path -ChildPath 'format-demo-output'

$null = New-Item -ItemType Directory -Path $testDir -Force

$results = @(
    & './format-demo.ps1' -OutputDirectory $testDir -Verbose
)

$results | Get-Member
$results | Where-Object { $_.Count -ge 20 }
~~~

These commands **create or overwrite** `enabled-items.csv`, `enabled-items.json`, and `enabled-items.txt` in the test directory. Never point at a directory holding unbacked-up real data.

### Verify All Three Outputs Match Their Roles

~~~powershell
# Import CSV: objects with values mostly as strings.
$csvRows = Import-Csv -LiteralPath (Join-Path $testDir 'enabled-items.csv')

# Parse JSON: objects with supported JSON types.
$jsonRows = Get-Content -LiteralPath (Join-Path $testDir 'enabled-items.json') -Raw |
    ConvertFrom-Json

# Text: for reading only, not for schema-based table parsing.
$displayText = Get-Content -LiteralPath (Join-Path $testDir 'enabled-items.txt') -Raw

$csvRows.Count
$jsonRows.Count
$displayText.Length
~~~

### Expectations

- **Two** enabled items: `alpha` and `gamma`.
- `$report`/`$results` holds objects with `Name`, `Category`, `Count`, `Enabled`.
- CSV contains columns matching the schema.
- JSON contains an array with numbers/Booleans per JSON rules.
- Text contains a readable table, not used as a data source.
- Verbose logs never enter the caller's success output.
- Total `Count` is **37** (12 + 25), measurable via `Measure-Object` on the data objects.

### Limitations and Production Improvements

- Lacks atomic write/rollback. A failure mid-write leaves the three artifacts out of sync.
- Lacks multi-process concurrency protection; production needs run IDs, locks, or staged commits.
- `utf8` BOM differs between Windows PowerShell 5.1 and PowerShell 7; verify consumer expectations.
- `Format-Table -AutoSize` buffers input to compute column widths, so use only on bounded datasets.
- `Set-Content` and `Export-Csv` failures need `-ErrorAction Stop` and production error policies. Never assume file existence proves complete writes.
- With untrusted inputs, add validation and spreadsheet-safe CSV handling.
- Never write tokens/secrets into text reports/CSV/JSON merely because they sit on object properties.

**Value of this pattern:** Clearly separates **data source**, **serialization**, and **presentation**; callers still receive data objects rather than terminal-formatted records.

## 44. Decision Tree When Data Looks Wrong Downstream

~~~mermaid
flowchart TD
    A["Downstream lacks property or file is wrong"] --> B["Run Get-Member right before failing step"]
    B --> C{"Is input a data object?"}
    C -->|Yes| D["Check Select/Expand/ForEach and property types"]
    C -->|No| E{"Format-* / Out-String / native bridge upstream?"}
    E -->|Format-*| F["Move Format-* to the end or drop from data branch"]
    E -->|Out-String| G["Keep objects; build strings only for human reports"]
    E -->|Native| H["Use schema-clear JSON/CSV and parse on receiver"]
    D --> I["Export data with matching serializer"]
    F --> I
    G --> I
    H --> I
    I --> J["Re-import/parse and verify keys/types/counts"]
~~~

### Three Essential Verification Questions

**Question 1 — What type is the consumer actually receiving?**

~~~powershell
$items | Get-Member
$items | Select-Object Name, Count | Get-Member
$items | Format-Table Name, Count | Get-Member
~~~

**Question 2 — Do you want objects, structured text, or formatted text?**

| Goal | Choice |
| --- | --- |
| Continue filtering/sorting/computing | Objects with `Where-Object` / `Sort-Object` / `Select-Object` |
| JSON for an API | Objects → `ConvertTo-Json` |
| CSV for a consumer | Objects → `Export-Csv` |
| Text report | Objects → `Format-Table` → `Out-String`/`Out-File` |
| Terminal display | Objects → automatic formatting or trailing `Format-*` |
| Print a user notice | Appropriate `Write-Host`/`Write-Information` |
| Native text filter | Project/serialize to strings per contract |

**Question 3 — Was real data lost, or did only the view change?**

Inspect original properties (`$items[0].Name`), element counts, number/string types, and re-parsed outputs. Never widen the terminal assuming it fixes a broken CSV export.

## 45. Common Errors When Confusing Presentation with Data

| Symptom | Common Cause | How to Diagnose / Fix |
| --- | --- | --- |
| `Where-Object` misses `Count` after `Format-Table` | Pipeline carries formatting records | Move `Where-Object` before `Format-Table` |
| `Sort-Object` fails to sort table rows | Sorting applied to format records | Sort data objects before formatter |
| CSV contains `ClassId2e4f51ef...` | `Export-Csv` received format metadata | Remove `Format-*` before `Export-Csv` |
| JSON contains `shapeInfo`/internal metadata | `ConvertTo-Json` received format records | Serialize original objects |
| JSON is a single string containing a table | `Out-String` before serializer | Convert objects directly to JSON |
| `Export-Csv` has headers but missing expected rows | Upstream consumed output | Check `Out-Host`/`Out-Null`, `Get-Member` before export |
| `>` file holds a table instead of CSV | Redirected PowerShell objects rendered as text | Use `Export-Csv` for data |
| Text file wraps or breaks columns | Formatter affected by width | `Out-String -Width`/`Out-File -Width`, reports only |
| Screen displays `...` | Default table view truncated cell | Inspect raw property, `Format-List`/`-Wrap` |
| `-AutoSize` stalls before printing | Formatter buffers input to measure widths | Drop `-AutoSize` on streaming pipelines |
| `$variable = Write-Host ...` gets `$null` | `Write-Host` sends no data to success stream | Emit objects via `Write-Output`/expression |
| Function returns unexpected extra items | Uncaptured expressions wrote to success stream | Suppress intermediate output; use verbose/error streams |
| `Out-Host | ...` leaves no data | `Out-Host` consumed all objects | Branch before display output |
| `Out-String` leaves `Get-Member` showing `String` | Already rendered to text | Keep data before rendering; never parse tables |
| `Tee-Object` writes a file lacking schema | Tee writes presentation text | Use `Export-Csv`/JSON for structured files |
| `Import-Csv` breaks arithmetic | Imported properties are strings | Validate and parse `[int]`/`[decimal]` |
| `[bool]'False'` evaluates unexpectedly | Casting nonempty string differs from parsing literal | Use `[bool]::Parse('False')` for standard inputs |
| `Format-List` exposes sensitive properties | `Format-List *` leaks fields | Select safe properties explicitly |
| JSON drops nested fields | Insufficient `ConvertTo-Json -Depth` | Set proper depth/schema and test parsing |
| Single-item JSON is not an array | Pipeline enumeration changed shape | Wrap as explicit array and pass `-InputObject` |
| Native text filter sees weird type names | Object-to-string conversion across bridge | Select strings or `ConvertTo-Csv`/JSON before piping |
| PowerShell + Bash yield different data | Different pipeline, encoding, argv/culture | Define explicit boundary converters and parsers |
| `Get-Content` returns strings | Reads text lines, not CSV/JSON | Use `Import-Csv`/`ConvertFrom-Json` |
| ANSI color codes end up in file | Strings carry escape sequences | Keep styling out of data fields |
| ANSI colors vanish on redirect | Output rendering depends on host/file/version | Inspect `$PSStyle` and PowerShell version |
| Warning printed yet JSON file fails to parse | Merged streams or logs written to stdout | Separate logs, serialize cleanly, test parser |
| Process object shows fewer columns than expected | Default view shows a subset | Use `Get-Member`/`Select-Object` for needed properties |
| `Get-Member -InputObject $array` shows array members | Inspects collection rather than elements | Use `$array | Get-Member` for items |
| Same object displays differently across terminals | Different format view, width, host, culture | Compare raw properties and serializer output |
| `Format-Table` inside function hurts reusability | Function emits formatting records | Return data objects; let caller format |
| CSV triggers spreadsheet formula evaluation | Untrusted cells contain formula prefixes | Apply consumer-appropriate safety rules |

### Recovery Workflow Without Losing Data

1. Identify **the first cmdlet** converting data into strings or formatting records.
2. Run `Get-Member` immediately **before** that point.
3. Move formatters to **the final display branch**.
4. Keep the data branch on `Select-Object` and schema-appropriate serializers.
5. Re-import/parse the artifact and verify keys, item counts, types, and values.
6. If still wrong, inspect **the upstream data source** rather than tweaking display tables.

## 46. Practice Exercises with Answers

### Exercise 1 — Is the Default Table a String Output?

**Question:** `Get-Process` displays as a table. Do cmdlets after `Get-Process` receive that table's text?

**Answer:** No. In a PowerShell pipeline between cmdlets, `Get-Process` emits process objects. The table is **automatic formatting at the end of the pipeline** when output reaches the host.

### Exercise 2 — Filtering the Sample Dataset

**Task:** Keep only items with `Count` greater than 10, preserving full objects.

**Answer:**

~~~powershell
$items | Where-Object { $_.Count -gt 10 }
~~~

Returns `alpha` and `gamma`, retaining `Category` and `Enabled`.

### Exercise 3 — Selecting Properties as Data

**Task:** Keep only `Name` and `Count` in new objects.

**Answer:**

~~~powershell
$items | Select-Object Name, Count
~~~

`Select-Object` creates a projection with real properties, unlike `Format-Table`.

### Exercise 4 — Why Is This Expression Wrong?

~~~powershell
$items | Format-Table Name, Count | Where-Object { $_.Count -gt 10 }
~~~

**Answer:** `Where-Object` receives formatting records instead of original items. Fix:

~~~powershell
$items | Where-Object { $_.Count -gt 10 } | Format-Table Name, Count
~~~

### Exercise 5 — Sort Before Formatting

**Task:** Display two columns `Name`/`Count` sorted by `Count` descending.

**Answer:**

~~~powershell
$items | Sort-Object Count -Descending | Format-Table Name, Count
~~~

### Exercise 6 — `Format-List` and Data Types

**Question:** Does `$items | Format-List *` produce hashtables for the next pipeline stage?

**Answer:** No. It emits formatting information for the output system. For object data, use `$items` or `Select-Object`.

### Exercise 7 — Difference Between `Format-Wide` and `Select-Object`

**Task:** Display `Name` in two columns for human readers; then pass `Name` strings to another program.

**Answer:**

~~~powershell
# Human presentation:
$items | Format-Wide -Property Name -Column 2

# Data values:
$items | Select-Object -ExpandProperty Name
~~~

The second emits string values, not formatting records.

### Exercise 8 — Why Can `-AutoSize` Be Slow?

**Answer:** The formatting system may buffer/read all input to measure column widths. On large or continuous streams, this delays display and consumes memory.

### Exercise 9 — Display Truncation or Data Loss?

**Scenario:** A table displays `some-very-lo...`.

**Answer:** First inspect the source property:

~~~powershell
$longItem.Name
$longItem.Name.Length
~~~

If the full value is intact, it is view truncation. Adjust `Format-List`/`-Wrap`/`-Width` for reports rather than altering the source string.

### Exercise 10 — Grouping Data

**Task:** Count items per `Category`, keeping processable result objects.

**Answer:**

~~~powershell
$items |
    Group-Object Category |
    Select-Object Name, Count
~~~

`Group-Object` produces group info objects where `Count` is **the number of items in each group**.

### Exercise 11 — Real Calculated Properties

**Task:** Create a `Triple` property equal to `Count*3` that can be filtered on.

**Answer:**

~~~powershell
$items |
    Select-Object Name, @{Name='Triple'; Expression={$_.Count * 3}} |
    Where-Object { $_.Triple -gt 30 }
~~~

### Exercise 12 — Summing

**Task:** Sum the `Count` property across the three items without parsing a table.

**Answer:**

~~~powershell
$summary = $items | Measure-Object Count -Sum
$summary.Sum
~~~

Expected value is **40** (12 + 3 + 25).

### Exercise 13 — Never Use a Formatter to Create CSV

**Task:** Export `Name` and `Count` fields to `items.csv`.

**Answer:**

~~~powershell
$items |
    Select-Object Name, Count |
    Export-Csv -LiteralPath './items.csv' -NoTypeInformation
~~~

Run in a test folder because the file can be overwritten.

### Exercise 14 — CSV Containing `ClassId`

**Question:** A CSV file contains `ClassId2e4f51ef...` instead of `Name` and `Count`. Common cause?

**Answer:** `Format-Table`/`Format-List` sent formatting records into `Export-Csv`. Export data objects directly.

### Exercise 15 — Typed JSON Array

**Task:** Serialize the three items into a JSON array without converting a table to text first.

**Answer:**

~~~powershell
ConvertTo-Json -InputObject $items -Depth 4
~~~

Because the input is an array, the serializer builds a JSON array matching the item schema. Never put `Format-Table` before it.

### Exercise 16 — Is a JSON String Containing a Table Right or Wrong?

**Scenario:** An API expects a JSON array of records, yet receives a single JSON string of aligned table lines.

**Answer:** Contract violation. The pipeline likely ran `Format-Table | Out-String | ConvertTo-Json`. Remove the formatter and `Out-String`, serializing the data objects directly.

### Exercise 17 — `Import-Csv` and Booleans

**Scenario:** `Import-Csv` returns `Enabled` as the string `'False'`. Is casting `[bool]$row.Enabled` safe?

**Answer:** No. Any nonempty string such as `'False'` casts to `$true`. For standard Boolean literals, use:

~~~powershell
[bool]::Parse($row.Enabled)
~~~

For untrusted external data, use `TryParse`/validation and raise errors appropriately.

### Exercise 18 — `Out-String -Stream`

**Question:** Does `Out-String -Stream` return the original data objects?

**Answer:** No. It emits individual **text string lines**. Table rendering includes headers, underlines, blank lines, and padding spaces—no durable schema for parsing.

### Exercise 19 — `Write-Host` in Functions

**Task:** A function must return a data record with `Ok=$true` to its caller. Should you use `Write-Host 'OK'` instead?

**Answer:** No. Return an object:

~~~powershell
function Get-CheckStatus {
    [pscustomobject]@{ Ok = $true; Message = 'OK' }
}
~~~

`Write-Host` serves UI display and emits no success object for the caller to read `.Ok`.

### Exercise 20 — `Out-Host` Mid-Pipeline

**Question:** Why does `$items | Out-Host | Measure-Object` fail to count the items properly?

**Answer:** `Out-Host` consumes objects for display without forwarding them as success data. Measure `$items` first, then display in a separate branch.

### Exercise 21 — Keep Tables Out of Data Files

**Task:** Produce `report.txt` as a human-readable table and `data.csv` as data. How do you separate them?

**Answer:**

~~~powershell
$items | Export-Csv -LiteralPath './data.csv' -NoTypeInformation
$items | Format-Table Name, Category, Count | Out-File -LiteralPath './report.txt'
~~~

The two files follow **different usage contracts**.

### Exercise 22 — What Does `Tee-Object` Keep?

**Question:** Does `Tee-Object -FilePath` forward objects down the pipeline? Is its output file JSON by default?

**Answer:** It forwards objects along the success stream while writing a text file; that file is not JSON or schema-structured CSV by default.

### Exercise 23 — `Get-Content` vs. `Import-Csv`

**Question:** Why does `Get-Content items.csv` not let you access `$row.Name`?

**Answer:** `Get-Content` emits text lines as strings. Use `Import-Csv` to parse columns into object properties.

### Exercise 24 — Single-Element Arrays and JSON

**Scenario:** An API always requires an array even when only one item matches.

**Answer:** Keep an explicit collection and pass **the collection itself** to the serializer:

~~~powershell
$one = @( $items | Where-Object { $_.Name -eq 'alpha' } )
ConvertTo-Json -InputObject $one -Depth 4
~~~

Verify by parsing the JSON back that the client receives an array shape.

### Exercise 25 — `Get-Member -InputObject`

**Question:** Which two commands inspect elements versus the array itself?

**Answer:**

~~~powershell
$items | Get-Member
Get-Member -InputObject $items
~~~

The first inspects each `PSCustomObject` element; the second inspects the array object.

### Exercise 26 — Function Accidentally Emitting Two Objects

**Scenario:** A function creates a directory with `New-Item` and then emits a status object. The caller receives two objects unexpectedly.

**Answer:** `New-Item` also emits a success object. If the interface does not want it, discard it with `$null = New-Item ...`, handle errors, and emit only the intended status object.

### Exercise 27 — Native Text Filters

**Task:** Send only `Name` strings into `findstr.exe beta` on Windows.

**Answer:**

~~~powershell
$items |
    Select-Object -ExpandProperty Name |
    findstr.exe beta
~~~

Never expect native executables to understand `PSCustomObject` properties over a PowerShell pipeline. When filtering inside PowerShell, prefer `Where-Object`.

### Exercise 28 — Why Passing Objects to Bash Requires a Schema

**Answer:** Native stdin/stdout operate on text/byte representations; Bash cannot receive live PowerShell objects directly. Use schema-defined JSON/CSV at the boundary and parse on the receiving side whenever field types and structure matter.

### Exercise 29 — `$PSStyle`

**Question:** Does `Write-Host 'OK' -ForegroundColor Green` add a color property to data objects or alter a JSON schema?

**Answer:** No. It is host presentation only. In modern PowerShell, `$PSStyle` governs ANSI rendering without creating data fields.

### Exercise 30 — Choosing the Right Tools

**Scenario:** A script processes 1,000 records, saves them to CSV, and displays the top 10 to the user.

**Answer:**

~~~powershell
$data = @( $items | Sort-Object Count -Descending )

$data | Export-Csv -LiteralPath './records.csv' -NoTypeInformation
$data | Select-Object -First 10 | Format-Table Name, Count
~~~

This is a template; `$items` in the lesson dataset holds only three records. The principle is **export full data**, format only the display subset.

### Exercise 31 — `ConvertTo-Json -Depth`

**Question:** Why might a nested object fail to serialize with its expected schema?

**Answer:** Depth limit or unsuitable data shape. Specify sufficient depth, validate schema, and re-parse; never try to fix it with `Format-Custom`, which is a human formatter.

### Exercise 32 — Native Redirection in PowerShell 7.4

**Question:** Does byte-preserving native stdout redirection in PowerShell 7.4 make `$items > file` write structured object files?

**Answer:** No. Distinguish **native byte-stream redirection** from **PowerShell object formatting/serialization**.

## 47. Checklist to Avoid Confusing Formatting with Data

- [ ] Do I understand **PowerShell pipelines between cmdlets pass objects**, not text tables?
- [ ] Do I know automatic formatting happens at the end of the pipeline when output reaches the host?
- [ ] Do I use `Get-Member` to verify actual types and properties?
- [ ] Do I distinguish `Get-Member -InputObject $array` from enumerating items via `|`?
- [ ] Do I avoid treating default displayed columns as the complete schema?
- [ ] Do I place `Where-Object` and `Sort-Object` **before** formatters?
- [ ] Do I use `Select-Object` to choose data fields?
- [ ] Do I understand `Select-Object -ExpandProperty` emits scalar/string values?
- [ ] Do I use `Group-Object` to group data and `Format-Table -GroupBy` only for visual group headers?
- [ ] Do I keep `Format-Table`/`Format-List`/`Format-Wide` out of the middle of data pipelines?
- [ ] Do I know `Format-*` emits internal formatting records?
- [ ] Do I avoid `Format-* | Export-Csv` and `Format-* | ConvertTo-Json` for data?
- [ ] Do I use `Export-Csv`/`Import-Csv` when consumers need CSV?
- [ ] Do I use `ConvertTo-Json`/`ConvertFrom-Json` for JSON schemas?
- [ ] Do I check depth and array shape in JSON?
- [ ] Do I remember `Import-Csv` returns string properties needing validation and type parsing?
- [ ] Do I avoid `[bool]'False'` as a Boolean literal parser?
- [ ] Do I use `Out-String` only when text representation is wanted?
- [ ] Do I know `Out-String -Stream` emits strings rather than restoring data objects?
- [ ] Do I avoid treating `Out-File` or `>` redirection as CSV/JSON serializers?
- [ ] Do I use `Out-Host` strictly for display, not as input to downstream processing?
- [ ] Do I avoid treating `Out-Null` as error handling or side-effect rollback?
- [ ] Do I use `Write-Output`/expressions/objects for data and `Write-Host` for host messages?
- [ ] Do I route verbose/warning/error logs to their own streams rather than success data?
- [ ] Do I know `Tee-Object` forwards objects while its output file lacks a structured schema?
- [ ] Do I distinguish `-AutoSize`/`-Wrap`/`-Width` formatting options from data transformations?
- [ ] Do I avoid assuming `...` in a table means the source string itself was truncated?
- [ ] Do I keep numeric/Boolean types raw for math and reserve format strings for UI?
- [ ] Do I avoid using `ToString()` on complex objects as a general serializer?
- [ ] Do I distinguish collection enumeration from stringification?
- [ ] Do I preserve array shape intentionally when an API expects a JSON array?
- [ ] Am I aware uncaptured success expressions in functions can emit stray objects?
- [ ] Do I avoid assuming native executables accept live PowerShell objects?
- [ ] Do I deliberately format text/CSV/JSON when crossing into native commands or Bash?
- [ ] Do I verify PowerShell version for native byte redirection and encoding behavior?
- [ ] Do I keep ANSI colors and host styling out of data property fields?
- [ ] Do I avoid exposing sensitive properties via `Format-List *` or verbose logs?
- [ ] Do I verify structured files by re-importing/parsing and checking keys, types, and counts?
- [ ] Do I retain **one data source** and branch separately for export vs. presentation?
- [ ] Do I treat formatting strictly as **the final boundary for human reading**, never as business logic input?

## 48. Takeaways

**PowerShell objects and displayed tables are not the same thing.** Commands such as `Get-Process`, `Get-Service`, or functions returning `PSCustomObject` emit **data objects** for `Where-Object`, `Sort-Object`, `Group-Object`, `Measure-Object`, and `Select-Object`. Once objects reach the end of the pipeline, PowerShell automatically formats them as a table, list, or view. **Visible columns are not the full property set**, and terminal width does not govern underlying data.

**`Format-Table`, `Format-List`, `Format-Wide`, and `Format-Custom` create presentation**, not "field selection keeping objects" for downstream stages. After a formatter, `Export-Csv` or `ConvertTo-Json` receives **formatting records** carrying internal metadata; `Out-String` renders text, `Out-Host` consumes output for display, and `Write-Host` targets host UI rather than success data. To preserve real properties, use `Select-Object`; to build readable reports, place formatters **at the end of the presentation branch**.

**Machine-readable data requires proper schema serializers.** `Export-Csv` writes CSV with headers/columns, `ConvertTo-Json` writes JSON objects/arrays; when re-importing, account for type differences, array shapes, encoding, culture, and nested depth. Never parse tabular text for metrics, and never treat `ToString()` or `>` as object-preserving serialization. When integrating with Bash or native executables, remember the **object → text/bytes → parser** boundary instead of expecting live PowerShell objects to cross process boundaries intact.

The practical formula is: **receive objects → filter/transform/compute → keep raw data → branch**. One branch exports JSON/CSV or returns objects to the caller; the other uses `Format-*`, `Out-String`, `Out-File`, or the host for display. Before fixing a pipeline bug, ask three things: **What object type is the next command receiving? Is this data or presentation? Can the result be parsed and verified back against its schema?** Answering those three questions is the foundation for writing PowerShell scripts with clean, observable, and automatable data.
