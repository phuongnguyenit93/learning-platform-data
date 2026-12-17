# Distinguishing Byte-Level, Line-Level, and Object-Level Processing

## 1. Why Can Three Ways of Processing the Same Data Yield Different Results?

Suppose a file contains three records:

~~~text
INFO startup
ERROR disk full
ERROR timeout
~~~

You can ask three completely different kinds of questions:

1. **By byte:** How many bytes does the file have, what are the specific bytes, and did they change when copied?
2. **By line:** How many lines start with <code>ERROR</code>, what is the line order, and which line does not end with a newline?
3. **By object:** Which <code>Level</code>, <code>Message</code>, and <code>Timestamp</code> properties does each record have, and can you filter/sort by those properties?

All three are “data processing”, but they use different **units of information**. A pipeline can chain multiple commands, yet you still must know whether each stage interprets its input as bytes, text lines, or typed objects.

This lesson belongs to the **Data Processing** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Distinguishing these three levels is the foundation for mastering shells, paths, quoting, environment variables, stdin/stdout, pipelines, exit codes, and the differences between Bash and PowerShell. It is also how you avoid losing binary data, misinterpreting Unicode characters, or corrupting structure when automating work.

**Objectives after this lesson:**

- Explain the unit of processing at the **byte**, **line**, and **object** levels, along with the limitations of each level.
- Understand that Unix pipes transmit bytes, while programs such as <code>grep</code> interpret line boundaries themselves.
- Distinguish the stream of objects in a PowerShell pipeline from the text on stdout of a native program.
- Choose the right tool for binary files, logs, CSV, JSON, and PowerShell objects.
- Recognize the impact of UTF-8, BOM, LF/CRLF, the NUL byte, buffering, and a final line without a newline.
- Design conversion steps between levels with error checking, proper quoting, and no data loss.

## 2. The Three-Layer Model: Byte → Text/Line → Object

A text file typically starts as **bytes stored on disk**, is decoded according to an **encoding**, split into **lines or records**, and can then be parsed further into **objects with properties**.

~~~mermaid
flowchart LR
    A["Bytes: 45 52 52 4F 52 ..."] -->|"Encoding decoding"| B["Characters / text"]
    B -->|"Delimiter convention"| C["Line: ERROR disk full"]
    C -->|"Parser / schema"| D["Object: Level=ERROR, Message=disk full"]
    D -->|"Serializer + encoding"| E["Bytes to store / send"]
~~~

These layers are **not automatically identical**:

- **Bytes** do not know characters, lines, or data fields. The bytes <code>0D 0A</code> are just two numeric values until a reader agrees by convention that they are CRLF.
- **Lines** are units based on a delimiter. A line can be arbitrary text; it does not necessarily have <code>Level</code> or <code>Message</code> fields.
- **Objects** have structure, types, and properties. To write an object to a file or send it over a network, it still needs to be **serialized** into a format such as JSON/CSV, and then encoded into bytes.

The conversion process is also not always strictly reversible. For example, a cmdlet reading a file line-by-line may strip newline characters, making joining the lines back together insufficient to restore the original bytes intact. A CSV parser may normalize quotation marks or data formatting; exporting CSV again is not guaranteed to produce a byte-for-byte identical file.

| Criterion | Byte-level | Line-level | Object-level |
| --- | --- | --- | --- |
| Unit | Byte values 0–255 | Strings between record delimiters | Objects/properties/types |
| Understands encoding? | Not required | Usually needed when processing text | Needed at parse or serialize step |
| Preserves original bytes? | Possible, if untransformed | Not by default | Not by default |
| Typical queries | Size, checksum, magic bytes | Matching lines, line count | Properties, types, grouping, sorting |
| Illustrative tools | <code>od</code>, <code>cmp</code>, <code>wc -c</code> | <code>grep</code>, <code>awk</code>, <code>sed</code> | <code>Get-Process</code>, <code>Where-Object</code>, <code>ConvertFrom-Json</code> |
| Main risks | Wrong offset, lost bytes | Newline/encoding, multi-line data | Lost types, wrong schema, incompatible serialization |

## 3. Byte-Level Processing: Working with Raw Data

A **byte** typically consists of 8 bits. Byte-level tools care about byte values and positions, and do not assume by default that they are letters, digits, or newlines.

On Unix systems, common utilities include:

~~~bash
printf 'ABC' | wc -c
printf 'ABC' | od -An -tx1
~~~

The output is typically:

~~~text
3
 41 42 43
~~~

<code>wc -c</code> counts bytes. <code>od -An -tx1</code> displays bytes in hexadecimal. The three bytes <code>41 42 43</code> are the ASCII codes for <code>A</code>, <code>B</code>, and <code>C</code>, but the pipe itself only carries bytes.

### 3.1. One Unicode Character Is Not Necessarily One Byte

In UTF-8, the character <code>é</code> is typically encoded as two bytes <code>C3 A9</code>.

~~~bash
printf 'é\n' | od -An -tx1
printf 'é\n' | wc -c
~~~

With a script file saved as UTF-8 and an environment passing the corresponding bytes intact, the output is:

~~~text
 c3 a9 0a
3
~~~

The byte <code>0A</code> is LF (line feed). Therefore:

- **2 characters**: <code>é</code> and the newline character.
- **3 UTF-8 bytes**: <code>C3</code>, <code>A9</code>, <code>0A</code>.
- **1 newline marker**: because there is only one LF byte.

On Unix, <code>wc -m</code> can count characters instead of bytes, but the result depends on locale and valid encoding. Do not use <code>wc -c</code> as a substitute for character length, and do not assume “one visible character to a human reader” always equals one Unicode code point.

### 3.2. Binary Bytes Are Not Text

~~~bash
printf 'A\000B\n' | od -An -tx1
printf 'A\000B\n' | wc -c
~~~

Byte output:

~~~text
 41 00 42 0a
4
~~~

The byte <code>00</code> is **NUL**, which is valid in binary files but is not a normal character to store directly in a Bash variable: shell variables and C-string-style process arguments cannot contain embedded NULs. Bash command substitution is also not a safe interface for storing raw binary bytes.

Process binary files with tools that accept **file descriptors, byte stdin/stdout, or byte-array APIs**, instead of loading them into string variables and treating them as text.

### 3.3. When Should You Choose the Byte Model?

It is suitable for:

- Verifying whether a file has changed using **checksums/hashes**.
- Copying images, compressed files, executables, archives, or binary formats.
- Finding file signatures (*magic bytes*), offsets, and header structures.
- Identifying exact CR, LF, BOM, or NUL bytes.
- Ensuring data transfer does not alter encoding or line endings.

A pipeline like the following keeps the goal at the byte layer:

~~~bash
cat -- './sample.bin' | wc -c
~~~

It counts the bytes passing through stdout of <code>cat</code>, rather than “counting characters” or “counting lines”. This example is for Unix with a file named <code>sample.bin</code>; if checking an existing file, you can also use <code>wc -c < './sample.bin'</code> to avoid an unnecessary <code>cat</code> process.

## 4. Bash Pipelines Transmit Bytes; Line Boundaries Are Created by Programs

In Bash on Unix systems, a pipe between external programs is a mechanism for connecting byte streams:

~~~bash
producer | consumer
~~~

The shell connects **stdout** of <code>producer</code> to **stdin** of <code>consumer</code>. The operating system does not automatically attach labels such as “this is the first line” or “this is a JSON object” to those bytes.

~~~mermaid
flowchart LR
    A["Producer writes bytes"] --> B["Kernel pipe: ordered byte stream"]
    B --> C["Consumer reads block-by-block / line-by-line depending on program"]
    C --> D["Results / arguments / records"]
~~~

A single <code>write()</code> call may be read across multiple <code>read()</code> calls, or a single read may collect data from multiple writes. **Read/write call boundaries** are not record boundaries. If a program needs “one record per line”, it must locate newline characters itself.

### 4.1. Pipes Do Not Automatically Decode Data

For example:

~~~bash
printf 'INFO start\nERROR disk\n' | grep -F 'ERROR'
~~~

Bash connects bytes, while <code>grep</code> interprets the input as text lines and checks for the fixed string <code>ERROR</code>. This is **line-based processing by grep**, not a built-in “line object” feature of the OS pipe.

Another program can read the **same bytes** as binary data, for example:

~~~bash
printf 'INFO start\nERROR disk\n' | od -An -tx1
~~~

Here <code>od</code> displays bytes and does not search for lines containing <code>ERROR</code>.

### 4.2. stdout and stderr Are Separate Channels

~~~bash
some_tool | grep -F 'ERROR'
~~~

In this illustrative command, only stdout of <code>some_tool</code> is piped to stdin of <code>grep</code>. Stderr usually remains separate. If you intentionally want to send stderr of the first stage into the pipe as well, in Bash you can write:

~~~bash
some_tool 2>&1 | grep -F 'ERROR'
~~~

However, this **mixes data with diagnostics**, which can easily corrupt output files or machine-readable data structures. Only use it when the actual goal is to analyze both streams. For automated jobs, it is usually better to log errors separately and keep stdout as the data channel.

## 5. Line-Level Processing: Newlines Are Delimiters, Not Inherent “Lines” in Bytes

A line-processing tool typically receives a sequence of bytes, interprets them according to an appropriate encoding, and splits them into records by newline characters. On Unix, the common line terminator is **LF** (byte <code>0A</code>).

For example:

~~~bash
printf 'INFO start\nERROR disk\nERROR timeout\n' |
    grep -F 'ERROR'
~~~

Output:

~~~text
ERROR disk
ERROR timeout
~~~

<code>grep</code> selects matching lines; its stdout is still **bytes** representing the resulting lines.

### 5.1. wc -l Counts Newlines, Not Necessarily Perceived Lines

~~~bash
printf 'one\ntwo\nthree' | wc -l
~~~

The result is usually **2**, because there are only two LF characters. A human reader sees three text segments (<code>one</code>, <code>two</code>, <code>three</code>), but the last segment does not end with a newline.

Compare with:

~~~bash
printf 'one\ntwo\nthree\n' | wc -l
~~~

Now the result is **3**. The general rule of <code>wc -l</code> is to count newline characters, not to count all logical records in every format.

### 5.2. Reading Line-by-Line in Bash Without Corrupting Whitespace or Backslashes

Common line-reading pattern:

~~~bash
while IFS= read -r line; do
    printf 'Line=<%s>\n' "$line"
done < './input.txt'
~~~

Meaning:

- <code>IFS=</code> prevents <code>read</code> from stripping leading/trailing whitespace according to the default IFS.
- <code>read -r</code> preserves literal backslashes instead of treating them as escape characters for the read operation.
- <code>"$line"</code> keeps the value as a single argument even if the line contains spaces or asterisks.
- Using <code>< './input.txt'</code> reads from a file without creating an extra pipeline stage for the <code>while</code> loop.

**Limitation:** The pattern above may skip the final line if the file does not end with a newline. When you need to preserve the final record as well:

~~~bash
while IFS= read -r line || [[ -n $line ]]; do
    printf 'Line=<%s>\n' "$line"
done < './input.txt'
~~~

The condition <code>|| [[ -n $line ]]</code> handles the case where <code>read</code> received bytes but returned a non-zero status because it hit EOF before a newline. This example is still **text-line** processing and does not handle NUL bytes as an intact byte record.

### 5.3. Newlines Inside Data Are a Formatting Problem

If a field can contain newlines, the rule “each line is one record” no longer holds unless the format explicitly specifies how to escape or quote newlines.

For instance, valid CSV can contain a field with commas or newlines inside double quotes. In that case:

~~~bash
cut -d, -f2 './people.csv'
~~~

is **not a full CSV parser**. The <code>cut</code> command only splits on comma characters; it does not understand CSV rules for quotes and multi-physical-line rows. For real CSV data, you must use a format-compliant CSV parser.

## 6. PowerShell: Pipelines Between Cmdlets Typically Pass Objects

PowerShell has a pipeline model different from treating every stage purely as a byte filter. Between many PowerShell cmdlets, the pipeline can pass **.NET objects** with properties, methods, and data types.

For example:

~~~powershell
Get-Process -Id $PID |
    Select-Object -Property ProcessName, Id
~~~

<code>Get-Process</code> produces objects describing processes. <code>Select-Object</code> extracts the <code>ProcessName</code> and <code>Id</code> properties to create result objects. There is no mandatory step to “print a line of text containing the PID and then parse it back by splitting on spaces”.

### 6.1. Using Get-Member to See Types and Properties

~~~powershell
Get-Process -Id $PID | Get-Member
~~~

The output shows the object type and the members PowerShell can access. You can use **data types** instead of relying on printed columns:

~~~powershell
Get-Process |
    Where-Object { $_.Id -eq $PID } |
    Select-Object -Property ProcessName, Id
~~~

In <code>Where-Object</code>, <code>$_</code> is the current object. The expression <code>$_.Id</code> accesses a property, rather than slicing a text column by character offset.

### 6.2. Objects Do Not Mean Never Becoming Text

When displaying to the terminal, PowerShell uses a **formatting** mechanism to create readable tables or lists. However, the displayed table **is not the entire source object**.

~~~powershell
Get-Process -Id $PID | Format-List ProcessName, Id
~~~

Human-readable output is the final presentation step. If you intend to process data further, prefer operating on object properties **before** formatting:

~~~powershell
Get-Process -Id $PID |
    Select-Object -Property ProcessName, Id |
    ConvertTo-Json
~~~

<code>ConvertTo-Json</code> serializes the data into a JSON string. At this point the data can be saved/transmitted as **text**, and is no longer a live .NET object at a receiver outside PowerShell.

### 6.3. Lines in PowerShell Are Still String Objects

~~~powershell
'alpha', 'beta' |
    ForEach-Object { "Value=<$_>; Type=$($_.GetType().Name)" }
~~~

These values are **string objects**. Therefore, you need to distinguish:

- A PowerShell pipeline can pass objects, **including** string objects.
- Each object being a string corresponding to one line is a **convention of the cmdlet/data source**, not a mandatory property of an object pipeline.
- A PowerShell object can contain dozens of properties or an array, not restricted to a single line of text.

## 7. PowerShell Get-Content: By Line, Whole String, or By Byte?

In modern PowerShell, the same file can be read under different models depending on cmdlet parameters.

### 7.1. Default: Get-Content Typically Emits Each Line of Text

~~~powershell
Get-Content -LiteralPath './app.log' |
    ForEach-Object { "Line=<$_>" }
~~~

For text files with ordinary lines, <code>Get-Content</code> typically emits one string per line, **without the line-ending characters** in that string value.

For example:

~~~powershell
$lines = @(Get-Content -LiteralPath './app.log')
Write-Output "So chuoi dong: $($lines.Count)"
~~~

When you want to **count records as read by Get-Content**, the number of string elements has a different meaning from Unix <code>wc -l</code>, which counts LF characters. Also note that empty files, trailing newlines, and blank lines can affect counting.

### 7.2. -Raw: Reading Content as One Large String

~~~powershell
$text = Get-Content -LiteralPath './app.log' -Raw
Write-Output "So ky tu trong chuoi: $($text.Length)"
~~~

<code>-Raw</code> requests reading the content into one large string instead of one string object per line; newline characters in the text are preserved in the string according to how the cmdlet reads the file. In .NET, <code>$text.Length</code> is the number of **UTF-16 code units**, not the byte count of the file and not always equal to the number of visible characters a user sees.

For large files, reading everything into a single string can consume significantly more RAM than streaming line-by-line. Do not choose <code>-Raw</code> merely because the syntax looks shorter if you do not need the entire text at once.

### 7.3. -AsByteStream: Reading as Bytes in Modern PowerShell

In PowerShell 7, <code>-AsByteStream</code> is supported:

~~~powershell
[byte[]]$bytes = Get-Content -LiteralPath './sample.bin' -AsByteStream -Raw
Write-Output "So byte: $($bytes.Length)"
~~~

The result is a byte array, not a decoded text string. You can inspect the first few bytes using array operations:

~~~powershell
[byte[]]$bytes = Get-Content -LiteralPath './sample.bin' -AsByteStream -Raw

if ($bytes.Length -gt 0) {
    Write-Output "Byte dau: $($bytes[0])"
}
~~~

**Version condition:** <code>-AsByteStream</code> is not an available parameter in Windows PowerShell 5.1. Legacy Windows PowerShell has a different byte-reading mechanism (such as <code>-Encoding Byte</code>), so you should not copy <code>-AsByteStream</code> commands from PowerShell 7 to 5.1 and assume they will work.

Also distinguish a **byte array** from that array being automatically enumerated by PowerShell into multiple objects when sent through a pipeline. A variable of type <code>[byte[]]</code> can hold the exact bytes of a file, but when passing it to other cmdlets, check whether they accept the whole byte array or element-by-element. Do not infer that every object pipeline is a byte-transparent channel.

## 8. Length, Newlines, and Encoding: Which Metric Is Being Counted?

Three seemingly similar questions actually yield different results.

| Question | Illustrative tool/expression | Unit to understand |
| --- | --- | --- |
| How many bytes are in the file? | <code>wc -c</code> or <code>[byte[]].Length</code> | Bytes |
| How many LFs are in the file? | <code>wc -l</code> | LF newline characters in the stream |
| How many lines does a text reader produce? | <code>@(Get-Content ...).Count</code> | Number of string objects from the cmdlet |
| How long is a .NET string? | <code>$text.Length</code> | UTF-16 code units |
| How many bytes is a UTF-8-encoded string? | <code>[Text.Encoding]::UTF8.GetByteCount($text)</code> | Bytes of the string after encoding |

### 8.1. LF and CRLF Change Byte Count Without Necessarily Changing Logical Line Count

On Unix, run:

~~~bash
printf 'A\nB\n' | od -An -tx1
printf 'A\r\nB\r\n' | od -An -tx1
~~~

The corresponding byte sequences:

~~~text
41 0a 42 0a
41 0d 0a 42 0d 0a
~~~

- LF is <code>0A</code>.
- CR is <code>0D</code>.
- CRLF is the pair <code>0D 0A</code>.

Both cases may be perceived by a user as **two lines**, but their sizes are 4 and 6 bytes respectively. If a Unix tool splits only on LF, a trailing CR character in the line content may remain when processing a CRLF file. A PowerShell text reader can recognize CRLF as a line terminator and omit that pair from the line object.

### 8.2. BOM and Decoding

Some UTF-8 files have a BOM prefix <code>EF BB BF</code>; some do not. Different PowerShell versions and tools have different **default encodings**, especially between Windows PowerShell 5.1 and PowerShell 7.

Therefore, “reading the same content” does not prove two files have identical bytes. When exact byte restoration is required, use byte-level tools or compare checksums. When text processing is required, determine the right encoding and test with UTF-8, newline variants, Vietnamese characters, and BOM when relevant.

### 8.3. Counting Bytes and Characters in PowerShell Are Not the Same

~~~powershell
$text = 'é'
Write-Output "UTF-16 code units: $($text.Length)"
Write-Output "UTF-8 bytes: $([Text.Encoding]::UTF8.GetByteCount($text))"
~~~

For a single standard character <code>é</code>, <code>.Length</code> is 1 and the UTF-8 byte count is 2. For emojis or combining characters, the relationship between grapheme count, Unicode code points, and UTF-16 code units is even more complex.

## 9. NUL Bytes and Filenames Containing Newlines

### 9.1. Do Not Assume Filenames Are Always Single-Line

On Unix, filenames can contain spaces, tabs, and newlines (except <code>/</code> within a path component and the NUL byte). Therefore:

~~~bash
find . -type f | while IFS= read -r file; do
    printf 'File: %s\n' "$file"
done
~~~

is not a method that fully preserves all filenames: a name containing a newline can be split into multiple false records.

If both tools support the NUL protocol, use **NUL-delimited records**:

~~~bash
find . -type f -print0 |
    while IFS= read -r -d '' file; do
        printf 'File: %q\n' "$file"
    done
~~~

In Bash, <code>read -d ''</code> uses NUL as the terminator; <code>-r</code> preserves backslashes. <code>printf '%q'</code> prints the path in an escaped form useful for inspection in Bash, not as a universal filename serializer for all programs.

This example shows that **records do not have to be delimited by newlines**. A pipeline still transmits bytes; both programs must agree on the record delimiter.

If you simply want to act on each file without parsing filenames as text, <code>find ... -exec command {} +</code> is also an appropriate approach when the tool and task allow.

### 9.2. Binary Data Containing NUL Requires Byte Tools

~~~bash
printf 'A\000B' | od -An -tx1
~~~

NUL bytes appearing in **binary content** also should not be passed through shell variables to preserve exact bytes. Quoting protects words/arguments, but **cannot make a Bash variable store embedded NULs**.

Conversely, a <code>[byte[]]</code> object in PowerShell can contain zero-valued elements; what needs checking is how cmdlets and native streams receive or write that array, not the ability to represent byte 0 itself.

## 10. Structured Data: CSV, JSON, and Object Boundaries

Not every text file is “one line equals one object”. Each format has **its own rules** for representing fields, data types, quotes, and records.

### 10.1. CSV: Needs a Parser, Not Just Splitting on Commas

Example CSV data:

~~~csv
Name,Department
"Lan, Anh",Engineering
Minh,"Research, Data"
~~~

If you use <code>cut -d, -f1</code>, the result for the <code>Name</code> field on the second line will be cut wrongly: the comma inside double quotes is **part of the value**, not a column delimiter.

In PowerShell:

~~~powershell
$rows = Import-Csv -LiteralPath './people.csv'
$rows | Where-Object { $_.Department -eq 'Engineering' } |
    Select-Object -Property Name, Department
~~~

<code>Import-Csv</code> parses CSV into objects with properties based on the header. With the sample data, <code>Name</code> will be <code>Lan, Anh</code> rather than being cut at the first comma.

**Limitation to know:** properties from CSV are usually imported as **strings**; a column containing <code>42</code> is not necessarily the integer 42. When calculations are needed, convert and validate types intentionally.

Encoding, column delimiter, and quote characters must match the actual file. Do not assume all CSVs use commas: some sources use semicolons or tabs and require configuring the reader accordingly.

### 10.2. JSON: Objects Are Not Equivalent to Individual Text Lines

Example JSON:

~~~json
{
  "service": "api",
  "enabled": true,
  "retry": 3,
  "tags": ["internal", "stable"]
}
~~~

JSON can be formatted across multiple lines. Thus, a pipeline operating purely as “one record per line” does not inherently know where a **JSON object** begins and ends.

In PowerShell:

~~~powershell
$data = Get-Content -LiteralPath './config.json' -Raw | ConvertFrom-Json
Write-Output "Service=$($data.service)"
Write-Output "Retry=$($data.retry)"
~~~

<code>Get-Content -Raw</code> produces a text string for the parser; <code>ConvertFrom-Json</code> decodes that string into structured data. The <code>service</code> and <code>retry</code> properties are accessed by name, without slicing character positions.

With Bash, you can use a JSON tool like <code>jq</code> if installed:

~~~bash
jq -r '.service' './config.json'
jq -r '.retry' './config.json'
~~~

In this case, the shell and pipe still work with **bytes**, while <code>jq</code> performs the **JSON semantic** parsing. The output of <code>jq -r</code> is emitted back as text; it does not automatically become a typed object in Bash.

### 10.3. NDJSON: One JSON Record Per Line by Agreement

**NDJSON** (*newline-delimited JSON*) uses a rule where each line is one complete JSON value, typically an object. Example:

~~~json
{"level":"INFO","message":"start"}
{"level":"ERROR","message":"disk full"}
{"level":"ERROR","message":"timeout"}
~~~

This is an example of a **structured line protocol**: newlines separate records, and each record in turn requires a JSON parser. Newlines inside a JSON string value must be escaped per the JSON standard, rather than being physical newlines that break the record.

If <code>jq</code> is available:

~~~bash
jq -c 'select(.level == "ERROR")' './events.ndjson'
~~~

<code>jq</code> parses each JSON value and applies the condition on the <code>level</code> property. This is handling **object semantics inside a native program**; the pipe between Unix processes still transmits bytes.

### 10.4. Exporting Objects Is Not Printing a Table for Another Machine to Parse

PowerShell:

~~~powershell
Get-Process -Id $PID |
    Select-Object ProcessName, Id |
    Export-Csv -LiteralPath './process.csv' -NoTypeInformation
~~~

It starts as .NET objects; <code>Export-Csv</code> serializes properties into CSV and writes a file. For data exchange between programs, CSV/JSON formats are more appropriate than attempting to parse display text from <code>Format-Table</code>.

However, **serialization does not preserve the entire object**: methods, many specialized types, runtime state, or references may be lost or change representation. When transferring data with a clear contract, define a schema and verify the import step at the receiver.

## 11. The Same Task at Three Levels

Suppose you have the following lines:

~~~text
INFO startup
ERROR disk full
ERROR timeout
~~~

### 11.1. Byte-Level Question: How Many Bytes?

In Bash on Unix:

~~~bash
printf 'INFO startup\nERROR disk full\nERROR timeout\n' | wc -c
~~~

The result is the number of UTF-8 bytes written by <code>printf</code>; for the ASCII characters in this example, there is no difference between bytes and ASCII character count, though newlines still occupy bytes.

If you want to inspect the exact ending:

~~~bash
printf 'INFO startup\nERROR disk full\nERROR timeout\n' |
    od -An -tx1
~~~

This helps check whether a trailing LF is present and whether the stream contains any control characters.

### 11.2. Line-Level Question: How Many Lines Contain ERROR?

~~~bash
printf 'INFO startup\nERROR disk full\nERROR timeout\n' |
    grep -F 'ERROR' |
    wc -l
~~~

The expected output is **2**, since two lines contain the string <code>ERROR</code>. If the requirement is **starts with** <code>ERROR</code>, you can use a line-anchored expression:

~~~bash
printf 'INFO startup\nERROR disk full\nERROR timeout\n' |
    grep '^ERROR ' |
    wc -l
~~~

The <code>grep</code> stage analyzes data by line; <code>wc -l</code> again counts LF bytes on grep's stdout. The two stages can run concurrently over time, yet they still exchange byte data through the pipe.

### 11.3. Object-Level Question: Level Equals ERROR?

In PowerShell:

~~~powershell
$entries = @('INFO startup', 'ERROR disk full', 'ERROR timeout') |
    ForEach-Object {
        $parts = $_ -split ' ', 2
        [pscustomobject]@{
            Level   = $parts[0]
            Message = $parts[1]
        }
    }

$errors = @($entries | Where-Object { $_.Level -eq 'ERROR' })
Write-Output "So doi tuong loi: $($errors.Count)"
$errors | Select-Object Level, Message
~~~

The resulting error object count is **2**. Here, <code>-split ' ', 2</code> is an **example convention**: each record has Level before the first space and Message as the remainder. Do not use this splitting approach in place of a parser when input has complex formatting or does not adhere to a strict contract.

Once you have objects, you can access <code>$_.Level</code> directly. If the data later adds <code>Timestamp</code> or <code>Source</code>, you can extend the schema and filters instead of counting columns by display position.

## 12. Converting from One Level to Another: Which Steps Can Lose Information?

When designing a data pipeline, pay attention to every **conversion boundary**:

~~~mermaid
flowchart TD
    A["Bytes from file / native stdout"] --> B{"Is encoding known?"}
    B -->|No| C["Keep bytes; do not auto-decode"]
    B -->|Yes| D["Decode to text"]
    D --> E{"Is record delimiter clear?"}
    E -->|No| F["Keep string / define framing"]
    E -->|Yes| G["Split records or lines"]
    G --> H{"Valid schema / parser?"}
    H -->|Yes| I["Build objects with properties"]
    H -->|No| J["Process only as line strings"]
    I --> K["Serialize to store / send to another system"]
~~~

Common mistakes:

1. **Reading binary as text:** invalid bytes under the encoding can be replaced by replacement characters or cause the parser to fail.
2. **Unintended newline normalization:** CRLF turning into LF, dropping a trailing LF, or appending a trailing LF.
3. **Wrong record splitting:** using newlines with Unix filenames, CSV with multi-line fields, or a non-newline protocol.
4. **Type loss:** integers or Booleans from JSON turning into strings when exported to CSV and re-imported.
5. **Argument boundary loss:** passing text into a shell without quoting, or building command strings via <code>eval</code>.
6. **Losing object structure on display:** using <code>Format-Table</code> and then parsing columns whose width depends on terminal size.
7. **Over-trusting pipes:** assuming every stage understands the same encoding or record format simply because stdin/stdout can be connected.

### 12.1. Logging Line-by-Line Does Not Mean Lines Always Arrive Immediately

Programs may **buffer stdout** when connected to a pipe, whereas when run interactively in a terminal they flush more frequently. A command like <code>sort</code> typically needs to collect substantial input before emitting results.

Consequently, a byte pipeline can **stream continuously**, yet emitting **lines** still depends on how each program flushes or processes data. In PowerShell, object pipelines also have stages that stream object-by-object and stages that must accumulate, such as <code>Sort-Object</code>.

Do not equate “pipeline stages can execute concurrently” with “every line or object is guaranteed to be processed immediately”.

### 12.2. Choosing Appropriate Size and Reading Strategy

- Processing large binary files: use **byte/block streaming** and avoid loading the entire file into RAM unnecessarily.
- Processing very large logs: use a **sequential line reader** instead of <code>Get-Content -Raw</code> holding one giant string.
- Processing CSV/JSON: choose a **streaming-capable parser** if the file is large and the tool supports it; a whole-document parser can require substantial memory.
- Processing PowerShell objects: many cmdlets stream, but sorting/grouping/aggregation operations may need to retain data.
- Measuring speed: examine throughput, latency, memory, and where the slow stage is, not merely the number of commands in the pipeline.

## 13. Controlling Errors When Passing Data Through Pipelines

### 13.1. Bash Defaults Can Mask Upstream Stage Failures

~~~bash
false | true
printf 'Trang thai mac dinh: %s\n' "$?"
~~~

In standard Bash, the pipeline can return **0** because the default status comes from the last stage, even though the first stage returned a non-zero code.

To inspect each stage's status:

~~~bash
false | true
codes=("${PIPESTATUS[@]}")

printf 'Trang thai chang 1: %s\n' "${codes[0]}"
printf 'Trang thai chang 2: %s\n' "${codes[1]}"
~~~

Bash provides the <code>PIPESTATUS</code> array containing the statuses of the just-completed pipeline. **Copy it immediately** before running any other command, because subsequent commands can overwrite those values.

To detect failures in earlier stages when using the overall status:

~~~bash
(
    set -o pipefail
    false | true
    rc=$?
    printf 'Voi pipefail: %s\n' "$rc"
)
~~~

The expected result is **1**. However, when using <code>grep</code>, exit code **1** may simply mean *no matching lines found*, rather than a corrupted file. Define what counts as “empty result” versus an actual error.

### 13.2. PowerShell: Distinguishing Cmdlet Errors from Native Exit Codes

For file-reading cmdlets, you can force read errors to become terminating errors for handling:

~~~powershell
try {
    $lines = @(Get-Content -LiteralPath './app.log' -ErrorAction Stop)
    Write-Output "Da doc $($lines.Count) dong"
}
catch {
    Write-Error "Khong doc duoc file: $($_.Exception.Message)"
}
~~~

For native executables, check the exit code:

~~~powershell
git --version
$exitCode = $LASTEXITCODE

if ($exitCode -ne 0) {
    throw "Git that bai voi exit code $exitCode"
}
~~~

The native example assumes Git is installed. <code>$LASTEXITCODE</code> is the exit code of the most recently invoked native process; <code>$?</code> only describes the most recent success status under PowerShell semantics. Native error handling also varies across PowerShell versions, so scripts must be tested on the exact target version.

Do not treat **stderr** as always synonymous with a non-zero exit code, because some programs write warnings or progress to stderr even when succeeding.

## 14. Path Safety, Quoting, and User Data

### 14.1. In Bash, Preserve Argument Boundaries

~~~bash
query='error text'
file='./log archive/app 2026.log'

grep -F -- "$query" "$file"
~~~

- <code>"$query"</code> keeps the search value as a single argument.
- <code>"$file"</code> keeps the path containing spaces as a single argument.
- <code>grep -F</code> searches for a **fixed string**, rather than interpreting input as a regular expression.
- <code>--</code> (if supported by the tool) terminates options, which is useful when a value might begin with <code>-</code>.

Quoting protects **shell syntax and argv boundaries**, but does not validate that a path resides inside an allowed directory or that text is valid CSV/JSON.

### 14.2. In PowerShell, Distinguish Path and LiteralPath

~~~powershell
$file = './log[backup].txt'
Get-Content -LiteralPath $file
~~~

Many PowerShell cmdlets treat wildcard characters as active on the <code>-Path</code> parameter. <code>-LiteralPath</code> explicitly tells the cmdlet that you are passing a **literal filename**. Wrapping a filename in quotes does not by itself stop a cmdlet from interpreting wildcards if that parameter is designed as a pattern.

### 14.3. Do Not Concatenate Data into Shell Code

Do not use <code>eval</code> in Bash or <code>Invoke-Expression</code> in PowerShell merely to work around spaces or quotes in data. They can cause untrusted data to be **re-parsed as code**, creating command injection risks.

Pass parameters as **independent values**, and use the parser/serializer matching the target data layer. For JSON, use a JSON library; for CSV, use a CSV parser; for binary files, use a byte stream. There is no single universal escape routine that works correctly for shell, regex, JSON, and CSV alike.

## 15. Decision Table: When to Choose Bytes, Lines, or Objects?

| Practical goal | Preferred unit | Tool/approach |
| --- | --- | --- |
| Check whether a compressed image changed bytes | Byte | Checksum/hash, byte comparison |
| Identify BOM, CRLF, or NUL | Byte | <code>od</code>, byte reader |
| Count LFs in a file | Byte/newline | <code>wc -l</code> understood as LF count |
| Filter “one record per line” logs | Line | <code>grep</code>, <code>awk</code>, <code>Get-Content</code> |
| Extract info from CSV with commas inside fields | Objects after CSV parse | <code>Import-Csv</code> or equivalent CSV parser |
| Filter JSON config by property name | Objects after JSON parse | <code>ConvertFrom-Json</code>, <code>jq</code> |
| Filter processes by PID | PowerShell objects | <code>Get-Process</code>, <code>Where-Object</code> |
| Pass arbitrary Unix filenames through a pipeline | NUL-delimited byte records or argv | <code>find -print0</code>, <code>read -d ''</code>, <code>find -exec</code> |
| Save a report for another system to read | Schema-backed format | CSV/JSON serializer, defined encoding |
| Transfer large binary files between programs | Byte stream | byte stdin/stdout, file descriptor |
| Display a table for humans | Objects → presentation | <code>Format-Table</code> at the final step |

**Selection rule:** start from the **data contract**. If the data is a PNG file, do not “process by line” just because you can run <code>cat</code>. If the source is PowerShell objects, do not serialize to text and re-parse unless communicating with another system. If the source is single-line log records, you do not necessarily need to construct objects just to grep a simple string.

## 16. Self-Check Practice

### Exercise 1. Bytes Differ from Character Count

On Unix with a UTF-8 locale/script file:

~~~bash
printf 'é\n' | wc -c
printf 'é\n' | od -An -tx1
~~~

**Question:** Why is the byte count 3 even though there is only the character <code>é</code> and one newline?

**Answer:** UTF-8 uses two bytes for <code>é</code>, plus one byte for LF.

### Exercise 2. Final Line Missing Newline

~~~bash
printf 'alpha\nbeta\ngamma' | wc -l
printf 'alpha\nbeta\ngamma\n' | wc -l
~~~

**Expected:** 2 and 3 respectively. Explain why <code>wc -l</code> is not a logical record counter for every file.

### Exercise 3. Identifying CRLF by Byte

~~~bash
printf 'A\r\nB\r\n' | od -An -tx1
~~~

**Expected:** see <code>0d 0a</code> twice. Explain why a two-line CRLF file has more bytes than its LF version.

### Exercise 4. PowerShell: Line-by-Line vs. Whole File

Suppose you have a multi-line file <code>app.log</code>:

~~~powershell
$lines = @(Get-Content -LiteralPath './app.log')
$raw   = Get-Content -LiteralPath './app.log' -Raw

Write-Output "Line objects: $($lines.Count)"
Write-Output "Raw string units: $($raw.Length)"
~~~

**Question:** Why do these two numbers not share the same unit? How can <code>-Raw</code> be unsuitable for very large files?

**Hint:** one number counts line objects, while the other counts UTF-16 code units in the decoded string; reading everything at once can use a lot of RAM.

### Exercise 5. Filtering and Counting by Line

~~~bash
printf 'INFO startup\nERROR disk full\nERROR timeout\n' |
    grep '^ERROR ' |
    wc -l
~~~

**Expected:** 2. Identify exactly which part processes lines and which part counts LF bytes.

### Exercise 6. Creating Objects from Convention-Based Records

~~~powershell
$record = 'ERROR disk full'
$parts = $record -split ' ', 2

$item = [pscustomobject]@{
    Level   = $parts[0]
    Message = $parts[1]
}

$item.Level
$item.Message
~~~

**Expected:** <code>ERROR</code> and <code>disk full</code>. Explain why this split approach only works when data follows the stated convention and does not replace a CSV/JSON parser.

### Exercise 7. CSV Is Not Simply Comma-Separated Strings

Given the record:

~~~csv
"Lan, Anh",Engineering
~~~

**Question:** If you split on every comma without understanding quotes, how is the name handled? Why is a CSV parser needed?

**Answer:** the comma inside the name is not a column separator. A CSV parser recognizes that quotes protect internal delimiters.

### Exercise 8. NUL Bytes and Record Boundaries

~~~bash
printf 'A\000B\n' | od -An -tx1
~~~

**Expected:** <code>41 00 42 0a</code>. Explain why you should not store these bytes in a Bash variable and expect to restore them intact.

### Exercise 9. Detecting Upstream Stage Errors in a Pipeline

~~~bash
false | true
codes=("${PIPESTATUS[@]}")

printf 'First=%s, Last=%s\n' "${codes[0]}" "${codes[1]}"
~~~

**Expected:** <code>First=1, Last=0</code>. Try adding <code>set -o pipefail</code> in a subshell and explain how it changes the overall pipeline status.

## 17. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| Bash pipes pass “lines” | OS pipes pass **bytes**; the reading stage decides how to split lines |
| Every character always equals one byte | Encodings like UTF-8 can use multiple bytes per character |
| <code>wc -l</code> counts all text lines | It counts **newlines**, so a final line missing LF is not counted as a newline |
| One line is always one complete record | CSV can have multi-line fields; JSON can span multiple lines |
| Native commands in PowerShell automatically produce schema objects | Native stdout usually crosses a text/byte boundary; getting objects requires an explicit parser |
| <code>Get-Content -Raw</code> returns raw bytes | It returns a decoded **text string**, not a byte array |
| An object displayed as a table is inherently a text table | Formatting is only presentation; the object still has properties/types |
| Exporting objects to CSV and re-importing preserves .NET types | Type information is often lost; in particular, CSV fields are read back as strings |
| Quoting filenames solves every risk | Quoting only protects shell boundaries/syntax; separate path and format validation are needed |
| A multi-stage pipeline runs everything in parallel | Streaming/concurrency does not imply parallelism; buffering can block output |
| No error in the final stage means the whole pipeline succeeded | Bash defaults can mask earlier stage errors; a status-checking policy is required |

## 18. Checklist When Building a Data-Processing Pipeline

1. **What is the unit of data?** Bytes, lines, NUL-delimited records, or schema-backed objects?
2. **Which encoding do source and destination use?** UTF-8, BOM, ANSI/code page, or binary data?
3. **What is the record boundary?** LF, CRLF, NUL, fixed length, or format parser?
4. **Can a record contain newlines, commas, or quotes?** If so, does a simple splitter still work?
5. **Do original bytes need to be preserved?** If yes, avoid automatic reading/rewriting through text encodings.
6. **Are you working with PowerShell objects?** Use properties and types before formatting/exporting.
7. **Which stage must serialize or parse?** Define the CSV/JSON step and schema contract explicitly.
8. **Is the data large?** Choose streaming and avoid accidentally holding the entire file in RAM.
9. **Are filenames with spaces or special characters handled?** Quote properly in Bash; use <code>-LiteralPath</code> properly in PowerShell.
10. **Are stdout, stderr, and exit codes checked?** Do not ignore file-read, parser, or upstream stage errors.
11. **Have boundary cases been tested?** Empty files, final line without LF, Unicode, CRLF, NUL, and CSV with commas inside values.
12. **Was it tested on the exact target shell/version?** Bash, Windows PowerShell 5.1, and PowerShell 7 can differ in encoding, native invocation, and data types.

---

**Remember:** **Byte-level** processing preserves and operates on raw data; **line-level** processing uses a text-delimiting convention; and **object-level** processing relies on structure, types, and properties. In Bash, pipelines between external programs transmit bytes, while <code>grep</code>/<code>awk</code> create line semantics themselves. In PowerShell, pipelines between cmdlets typically pass objects, yet reading files or communicating with native programs still involves text/byte and encoding boundaries. Choosing the right level, clarifying parse/serialize points, protecting paths, and checking exit codes make automation accurate, safe, and verifiable.
