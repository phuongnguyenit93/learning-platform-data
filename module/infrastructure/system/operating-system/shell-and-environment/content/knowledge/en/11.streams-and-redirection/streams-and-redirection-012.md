# Text and Byte Redirection Differences Across PowerShell Versions

> **Chapter:** Streams and Redirection
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice scripting, process control, PATH configuration, and distinguishing Bash from PowerShell for safe, verifiable automation.

When a program prints lines of text, using `>` to save output to a file is very convenient. Yet what happens if that program emits **binary bytes** of a ZIP archive, image, or compressed payload? In Windows PowerShell 5.1 and many PowerShell 7 releases prior to 7.4, a native program's stdout flowing through PowerShell redirection could be **decoded into text and re-encoded**, altering the original bytes. Starting in **PowerShell 7.4**, a special byte-preserving path was introduced for native program stdout when redirected directly to a file or piped to another native program's stdin. However, **this is not a promise that every pipeline, stream, and operator in PowerShell becomes a raw byte channel**.

This lesson focuses on differences among **PowerShell objects**, **formatted text**, **character strings**, **byte arrays**, and **native program byte streams**, along with choosing the right solution per PowerShell version. Examples avoid modifying system settings; file-writing steps use dedicated practice paths.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **PowerShell cmdlets/functions** from **native commands** and understand they emit different types of output.
2. Identify the PowerShell version running a script and explain differences between **Windows PowerShell 5.1**, **PowerShell 6–7.3**, and **PowerShell 7.4 and later**.
3. Understand why PowerShell `>` and `>>` can **format and encode text** rather than always copying bytes.
4. Explain accurately the **native stdout → file** and **native → native pipeline** byte-preservation behavior added in PowerShell 7.4.
5. Recognize scenarios where **merging stderr with `2>&1`** loses byte preservation.
6. Distinguish **UTF-16LE with BOM**, **UTF-8 without BOM**, `-Encoding`, `$OutputEncoding`, and arbitrary byte payloads.
7. Use `.NET` to read/write exact bytes and verify using length, hex values, or hashes.
8. Pick safe approaches for ZIP, PDF, images, CSV/JSON data, and logs, including checking program exit codes.
9. Distinguish PowerShell's object-passing pipeline from Bash/POSIX byte pipes and avoid cross-platform misjudgments.

## 2. Three Data Layers to Distinguish Before Redirecting

Not everything flowing through `|` or `>` is the same kind of data.

| Data Layer | Examples | Risk If Misunderstood |
| --- | --- | --- |
| **PowerShell Objects** | Results of `Get-Process`, `Get-Date`, `Get-Item` | `>` can write **formatted display text** instead of all properties and object types. |
| **Text Strings** | `"Hello"`, results of `Write-Output` | Saving to a file requires an **encoding**, which can add a BOM/newline or alter character representations. |
| **Raw Bytes** | ZIP, GZIP, images, PDFs, bytes `00`, `FF` | If decoded as strings and re-encoded, contents can be **corrupted**, even when looking fine visually. |

A **byte** is a value from `0` to `255`. A Unicode **character** does not always map to one byte; UTF-8, UTF-16LE, and other code pages use different encodings. Therefore, "the file is still readable by `Get-Content`" does not prove bytes were preserved intact.

### Two Examples for Two Different Goals

```powershell
# Goal A: save readable TEXT.
'Hello PowerShell' | Out-File -FilePath .\message.txt

# Goal B: save EXACT bytes, bypassing formatting.
[byte[]] $payload = 0, 10, 13, 128, 255
[System.IO.File]::WriteAllBytes('.\payload.bin', $payload)
```

Both examples use different mechanisms:

- `Out-File` turns pipeline values into text and writes using an encoding.
- `WriteAllBytes` takes a `byte[]` directly and writes those exact bytes sequentially, adding neither newlines nor a BOM.

**Attention:** paths are examples only. Practice in a directory dedicated to this lesson to avoid overwriting important files.

## 3. PowerShell Pipelines Are Not Byte Pipes by Default

In Bash/POSIX, many pipelines between native programs operate directly on OS byte channels:

```bash
# Example on a Unix machine with printf and suitable tools.
printf 'abc\n' | wc -c
```

In PowerShell, pipelines **between cmdlets** transfer **.NET objects**. For example:

```powershell
Get-Process |
    Select-Object -First 3 -Property ProcessName, Id
```

What moves between `Get-Process` and `Select-Object` are objects with properties, not three pre-formatted lines of text.

```mermaid
flowchart TD
    A["PowerShell cmdlet"] -->|.NET objects| B["Another PowerShell cmdlet"]
    B -->|Format and encode if saved to file| C["Text file"]
    D["Native command stdout"] --> E{"Version and pipeline structure"}
    E -->|Pre-7.4 or via text processing| F["Decoded to strings / objects"]
    E -->|7.4+ eligible raw native path| G["Bytes preserved"]
    F --> H["Original bytes may change"]
    G --> I["File or native stdin"]
```

The crux is **whether a data-to-text/object conversion step sits between source and destination**. Seeing `|` or `>` alone is never enough to conclude byte integrity.

## 4. Checking PowerShell Version and Environment

Before applying any version-specific rule, check the **current PowerShell process**:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PSVersionTable.OS
```

Some fields differ by version. For Windows PowerShell 5.1, `PSVersion` typically starts with `5.1` and `PSEdition` is typically `Desktop`. For PowerShell 7, `PSEdition` is typically `Core`.

To test the **7.4** milestone using familiar syntax:

```powershell
$v = $PSVersionTable.PSVersion

$preservesNativeBytes = (
    $v.Major -gt 7 -or
    ($v.Major -eq 7 -and $v.Minor -ge 4)
)

Write-Output "PowerShell version: $v"
Write-Output "Native byte-preserving path available: $preservesNativeBytes"
```

A result of `True` means the version belongs to the group with the **documented feature**; it **does not** mean every statement in the current session preserves bytes. Invocation syntax, data source type, stream merging, and intermediate steps must still be checked.

### Why Not Look Only at the Operating System?

PowerShell 7 runs on Windows, Linux, and macOS. On the same Windows machine, both `powershell.exe` (Windows PowerShell 5.1) and `pwsh.exe`/`pwsh` (PowerShell 7+) can coexist. Those two sessions can handle **the exact same `>` command differently** because the PowerShell version differs, not because the drive or terminal changed.

## 5. Version Comparison Table

The table below clearly separates **PowerShell sources** from **native sources**:

| Scenario | Windows PowerShell 5.1 | PowerShell 6–7.3 | PowerShell 7.4+ |
| --- | --- | --- | --- |
| `Write-Output 'abc' > file` | Writes **text**, typically UTF-16LE with BOM by default. | Writes **text**, UTF-8 without BOM by default. | Still writes **text**, UTF-8 without BOM by default. |
| `Get-Process > file` | Objects formatted as **text**. | Still formats objects as text. | **Still** formats objects as text. |
| `native-command > file` with binary stdout | **Text** processing path; bytes may change. | **Text** processing path; bytes may change. | **Preserves stdout bytes** on eligible direct redirection. |
| `native-A | native-B` with byte data | May decode/re-encode via PowerShell. | May decode/re-encode via PowerShell. | **Preserves bytes** on eligible native → native paths. |
| `native-command 2>&1 > file` | Not safe for binary streams. | Not safe for binary streams. | **Does not guarantee byte preservation** because merging stderr with stdout turns data into strings. |
| `Out-File -Encoding ...` | Writes text in chosen encoding; `utf8` produces BOM. | Writes text; `utf8` normally no BOM. | Writes text; `utf8` no BOM, `utf8BOM` available if wanted. |
| `[IO.File]::WriteAllBytes(...)` | Writes exact bytes. | Writes exact bytes. | Writes exact bytes. |

**Do not oversimplify the rule to "in 7.4+, `>` always writes bytes".** The accurate statement is: starting in **7.4**, PowerShell has a mechanism preserving raw bytes for **native program stdout** when redirected directly to a file, and for eligible raw native paths. **Cmdlets and object formatting** retain text/object semantics.

## 6. `>` from a Cmdlet: Still Equivalent to Writing Text via `Out-File`

A command such as:

```powershell
Get-Process | Select-Object -First 3 > .\processes.txt
```

passes objects through the formatting system to generate **presentational text**. For output from a **PowerShell cmdlet, function, or script**, `>` is functionally equivalent to calling `Out-File` without special parameters.

```powershell
Get-Process | Select-Object -First 3 |
    Out-File -FilePath .\processes.txt
```

Both approaches work well for **human-readable reports**, yet are not structured object-interchange formats or complete property preservation.

### Why Is This Not Accurate Object Storage?

`Get-Process` has many .NET properties and values; formatted text output may include only a few columns, add padding, truncate lines, or drop properties. When machine-readable data is needed:

```powershell
Get-Process |
    Select-Object -First 3 -Property ProcessName, Id |
    Export-Csv -Path .\processes.csv -NoTypeInformation
```

If you need to save PowerShell objects for reuse inside PowerShell, consider `Export-Clixml` and `Import-Clixml` with appropriate data-type limits, security, and compatibility checks.

**Conclusion:** Choose a structured export approach based on the **target data type**, not solely on redirection operators.

## 7. Encoding: A Major Difference Between Windows PowerShell 5.1 and PowerShell 7

When writing **text**, PowerShell must choose how characters are encoded into bytes.

### Windows PowerShell 5.1

With `Out-File`, `>`, and `>>` in typical text-writing contexts, the default encoding is **UTF-16LE**, usually with a **BOM** at the start of the file. This explains why a simple text file exported by Windows PowerShell 5.1 can be larger than expected or misread by Unix tools.

```powershell
# Text illustration only; does not preserve a native byte stream.
'ABC' > .\example.txt
```

On Windows PowerShell 5.1, this file usually begins with a UTF-16LE BOM (`FF FE`) and stores characters in UTF-16LE rather than just three ASCII bytes `41 42 43`.

### PowerShell 6 and Later

Modern PowerShell defaults to **UTF-8 without BOM** for text output of common cmdlets, including `Out-File` and `>` when applied to PowerShell output.

```powershell
'ABC' | Out-File -FilePath .\example.txt -Encoding utf8
```

In PowerShell 7+, `-Encoding utf8` normally means UTF-8 **without BOM**. In Windows PowerShell 5.1, `-Encoding utf8` on `Out-File` produces **UTF-8 with BOM**. Thus, the same `utf8` value does not guarantee identical bytes across all versions.

### What Is a BOM?

A *Byte Order Mark* (BOM) is a marker that may sit at the beginning of a text file:

| Encoding | Common Starting BOM Bytes |
| --- | --- |
| UTF-8 with BOM | `EF BB BF` |
| UTF-16 little-endian | `FF FE` |
| UTF-16 big-endian | `FE FF` |
| UTF-8 without BOM | **No** BOM bytes |

A BOM helps certain programs detect encoding yet can break tools expecting the first byte to be a data character. It **does not** turn a text file into an untouched binary file.

## 8. Why Can Pre-7.4 PowerShell Corrupt Binary Data?

Imagine a native program emitting these bytes:

```text
00 0A 0D 80 FF
```

This is not necessarily a valid text string under the encoding PowerShell uses to interpret stdout. When content goes through **decode bytes → character string → encode string to file**, several things can happen:

1. Invalid byte sequences in the source encoding can be replaced with replacement characters.
2. Line-ending characters can be normalized as text instead of keeping raw bytes.
3. Destination encoding can differ from source encoding, changing byte counts.
4. A BOM or extra trailing newline can be injected by text-writing mechanisms.
5. Payloads like ZIP archives or images become unreadable or invalid compared to the original.

Diagram:

```mermaid
flowchart LR
    A["Native stdout: raw bytes"] --> B["Decode per encoding"]
    B --> C["String / text values"]
    C --> D["Format or process characters"]
    D --> E["Encode per file encoding"]
    E --> F["Bytes may differ from source"]
```

Notice that **the file may still be created without error**, even though its contents are corrupted. An exit status of `0` on redirection does not prove byte-for-byte identity either. For integrity-critical data, verify length, bytes, or hashes.

## 9. The PowerShell 7.4 Milestone: Preserving Native stdout with `>`

Starting in PowerShell 7.4, native byte preservation became an officially supported capability. When a native command emits bytes on stdout, PowerShell can write them **directly** using suitable stdout redirection operators:

```powershell
# ILLUSTRATIVE SYNTAX — native-tool must exist and actually emit bytes.
& native-tool --emit-binary > .\output.bin
```

In PowerShell 7.4+, `native-tool`'s output does not have to be converted into strings and passed through `Out-File` as in older versions. This enables working directly with payloads such as archives or media emitted to stdout.

### Native Command Names Must Be Unambiguous

On **Windows PowerShell 5.1**, `curl` can be an alias for `Invoke-WebRequest`, not the `curl.exe` program. If you want a **native executable** on Windows, call it explicitly:

```powershell
# Native syntax example; use only when you have a valid URL and tool.
& curl.exe --fail --location --silent --show-error --output .\archive.zip $uri
```

Using `curl.exe`'s own `--output` flag lets the program write straight to disk and **does not depend** on PowerShell's `>` path to preserve data. This is a solid choice when a script must run across both Windows PowerShell 5.1 and PowerShell 7.

On Linux/macOS, the binary is usually named `curl` rather than `curl.exe`; check with `Get-Command curl` before use. Placeholder names in examples do not imply those tools are preinstalled on every machine.

## 10. Native → Native Pipelines Starting in PowerShell 7.4

A related improvement in PowerShell 7.4 is preserving bytes across eligible pipelines **when native stdout feeds directly into another native program's stdin**.

```powershell
# Structural illustration; not a command to run without real data.
& native-producer --write-binary |
    & native-consumer --read-stdin
```

When the path meets PowerShell 7.4+'s byte-preservation conditions, the second program receives the bytes emitted by the first, instead of decoded and re-encoded strings.

A common application is **native curl → native tar** to unpack a data stream, as documented by Microsoft for PowerShell 7.4+. However, extraction should only run on trusted files/sources into dedicated target directories, because archive contents can contain unexpected paths or dangerous files.

### What Can Break the Byte Path?

If a **PowerShell object or text processing** step sits between two native commands, never assume bytes remain intact:

```powershell
# DO NOT USE to forward an intact binary archive:
& native-producer --binary |
    ForEach-Object { $_ } |
    & native-consumer --stdin
```

Even though `ForEach-Object { $_ }` looks like a no-op, it receives and emits values inside the **PowerShell pipeline**. Passing data through string/object representation breaks the conditions that native byte-piping relies on.

**Remember the conditions**, not just the `|` symbol: the goal is a direct byte path between eligible source and target, not a normal text pipeline.

## 11. Critical Exception: `2>&1` Can Break Byte Integrity

PowerShell 7.4 **does not** guarantee byte-stream preservation when you **merge stderr into stdout**. Microsoft's documentation explicitly notes that merging these two streams handles data as **strings**.

Contrast intent:

```powershell
# In PowerShell 7.4+:
& native-tool --binary > .\raw.bin

# DO NOT use this when exact binary bytes must be preserved:
& native-tool --binary 2>&1 > .\mixed-output.bin
```

The first command uses the raw stdout path to file if `native-tool` is genuinely a native program with no intervening text transformation.

The second command merges **stderr** into the **Success stream**, changing the nature of the data; **do not expect the resulting file to be a byte-exact copy** of native stdout.

Forms intended to merge all streams such as `*>` are likewise unsafe substitutes for copying binary files. When exact binary data is needed, never mix logs into the same data channel.

### Solution: Separate Data and Errors

When a program sends bytes on stdout and logs on stderr, keep:

- **stdout** going to the data file;
- **stderr** recorded separately, inspected separately, or handled via logging mechanisms;
- **exit code** checked separately.

```powershell
# Intent illustration, independent of a specific program:
& native-tool --binary > .\payload.bin

if ($LASTEXITCODE -ne 0) {
    throw "Native command failed with exit code $LASTEXITCODE"
}
```

In real workflows, make sure error messages are captured on their own channel before throwing. The purpose of this example is **not polluting the byte file** with diagnostic lines. Redirecting stderr to text does not carry the same byte-preservation guarantee as native stdout in 7.4+.

## 12. `Out-File` Is Always a Text-Writing Tool

`Out-File` serves **output formatted as text**. Even in PowerShell 7.4+, the command below is not equivalent to "copying native bytes to a file":

```powershell
# This is a text operation; DO NOT use to copy ZIP/image files.
& native-tool --binary |
    Out-File -FilePath .\output.bin
```

`Out-File` offers useful parameters for text:

```powershell
Get-Process |
    Select-Object -First 5 |
    Out-File -FilePath .\process-report.txt -Encoding utf8
```

Yet it can apply formatting, line breaks, column widths, and encodings. That is **appropriate for a text report**, yet **wrong** when byte-for-byte fidelity is required.

### Controlling Column Width

When printing wide text tables, `Out-File` can wrap or truncate representations according to display width:

```powershell
Get-Process |
    Select-Object -First 5 |
    Out-File -FilePath .\process-report.txt -Width 200
```

The `-Width` parameter affects text presentation; it **does not** turn the output into structured object storage or raw byte format.

## 13. `>>` and `-Append`: Appending Does Not Preserve Existing Encoding Automatically

The `>>` operator **appends** output to the end of a file. Yet when appending **text**, the encoding of the appended fragment still matters.

```powershell
'first'  > .\notes.txt
'second' >> .\notes.txt
```

If another tool created `notes.txt` with encoding A, and PowerShell appends using encoding B, the file can end up with **inconsistent byte segments**. This frequently happens when scripts run alternately under Windows PowerShell 5.1 and PowerShell 7, or when the initial file was created by another program.

In Windows PowerShell 5.1, `Out-File -Append` and `>>` do not automatically infer encoding from existing contents; they use default/configured encoding, which may clash with the original encoding. PowerShell 7 also requires intentional encoding alignment when appending to files created by other tools.

**Solution:** Check the file's encoding, specify encoding **explicitly** with suitable tools, and verify BOM/newlines. For binary files, never use `Out-File -Append` to concatenate bytes.

### PowerShell 7.4 and Appending Native Bytes

7.4's byte-preserving redirection applies to eligible native stdout redirection. However, appending two **raw byte** payloads via `>>` is only valid when the **file format itself** permits concatenation. Two complete ZIP files appended byte-by-byte do not automatically form a valid archive for all tools. Stream byte preservation is one question; data-format validity is another.

## 14. `$OutputEncoding` Does Not Control `>` Encoding the Way Many Expect

PowerShell has the automatic variable `$OutputEncoding`, yet it primarily governs **how PowerShell encodes text sent to a native program's stdin**. It is **not** a global switch selecting the file encoding written by `>` or `Out-File`.

```powershell
# Observe without modifying settings.
$OutputEncoding
[Console]::OutputEncoding
```

These two values should also not be assumed identical across all versions and environments.

If you want to influence **`Out-File`'s default encoding** for text, you can set a scoped preference in a script:

```powershell
$PSDefaultParameterValues['Out-File:Encoding'] = 'utf8'
```

However:

- In **Windows PowerShell 5.1**, `utf8` may include a BOM.
- In **PowerShell 7+**, `utf8` is normally without BOM.
- Setting text preferences **does not replace** PowerShell 7.4+'s native stdout byte-preservation feature.
- Profile-wide settings can affect other scripts; in automation, prefer specifying encoding explicitly at each write site when possible.

**Distinguish three concepts:** encoding when sending text to native stdin, encoding when writing text to a file, and bypassing text conversion to preserve raw bytes are three separate questions.

## 15. Writing UTF-8 Without BOM Consistently Across PowerShell 5.1 and PowerShell 7

If your goal is creating a **UTF-8 without BOM text file** with deterministic contents across versions, you can use .NET APIs instead of relying on `-Encoding utf8` differences.

The example below illustrates on a practice file:

```powershell
$text = "Hello`n"
$utf8WithoutBom = New-Object System.Text.UTF8Encoding($false)

[System.IO.File]::WriteAllText(
    '.\utf8-demo.txt',
    $text,
    $utf8WithoutBom
)
```

Because `UTF8Encoding($false)` is constructed to **omit the BOM**, the file is UTF-8 without BOM across PowerShell versions supporting this API. This is **intentionally encoded text**, distinct from copying a native program's raw bytes.

**Line-ending note:** this example uses PowerShell's `` `n `` escape to specify LF explicitly. If you use `[Environment]::NewLine` or cmdlets that append platform newlines, newline bytes can differ between Windows and Unix. To produce byte-identical files, specify **encoding, BOM, newlines, and content** together.

## 16. Reading and Writing Exact Bytes with .NET

The following .NET APIs exist in both Windows PowerShell 5.1 and PowerShell 7:

```powershell
[byte[]] $bytes = 0, 10, 13, 128, 255

[System.IO.File]::WriteAllBytes('.\sample.bin', $bytes)

[byte[]] $readBack = [System.IO.File]::ReadAllBytes('.\sample.bin')

Write-Output "Length: $($readBack.Length)"
Write-Output ([System.BitConverter]::ToString($readBack))
```

Expected output:

```text
Length: 5
00-0A-0D-80-FF
```

This lets you inspect **byte** data without depending on how PowerShell renders accented characters. `BitConverter.ToString(...)` returns a hex string suitable for lab checks and is available in both .NET Framework (used by Windows PowerShell 5.1) and modern .NET.

### Compare Bytes by Content, Not Just Length

Two files can have identical length yet different bytes. For small payloads, compare directly:

```powershell
$expected = [byte[]](0, 10, 13, 128, 255)
$actual = [System.IO.File]::ReadAllBytes('.\sample.bin')

$same = (
    [System.BitConverter]::ToString($expected) -eq
    [System.BitConverter]::ToString($actual)
)

Write-Output "Exact match: $same"
```

For large files, comparing hashes is better and avoids loading entire files into memory needlessly. `Get-FileHash` computes file hashes in PowerShell:

```powershell
Get-FileHash -LiteralPath .\sample.bin -Algorithm SHA256
```

Hashing is an integrity-comparison tool; it does not replace knowing a **trusted original** or verifying digital signatures when source authenticity is required.

## 17. Version Comparison Experiment: Native stdout Emitting 5 Arbitrary Bytes

This experiment is valuable because it **requires neither downloading files over the Internet nor preinstalled Python/curl**. It launches a **child PowerShell process** as a *native process* relative to the parent PowerShell session and instructs the child to write 5 bytes straight to **standard output** via .NET.

> **Run only in a test environment.** The script creates a randomly named directory under the temp folder and prints its path so you can inspect and clean up afterward. It does not touch project files.

```powershell
# 1. Select executable for the child PowerShell process.
if ($PSVersionTable.PSVersion.Major -le 5) {
    $childShell = 'powershell.exe'
} else {
    $childShell = 'pwsh'
}

# 2. Create a unique test directory.
$lab = Join-Path ([System.IO.Path]::GetTempPath()) (
    'ps-native-byte-' + [Guid]::NewGuid().ToString('N')
)
[System.IO.Directory]::CreateDirectory($lab) | Out-Null

$outputFile = Join-Path $lab 'native-output.bin'

# 3. Child writes exactly 5 bytes to stdout, without using Write-Output.
$childCode = '[Console]::OpenStandardOutput().Write([byte[]](0,10,13,128,255),0,5)'

# 4. This is a native program to the parent shell, using redirection.
& $childShell -NoProfile -NonInteractive -Command $childCode > $outputFile
$exitCode = $LASTEXITCODE

# 5. Inspect bytes on disk.
$actual = [System.IO.File]::ReadAllBytes($outputFile)
$expectedHex = '00-0A-0D-80-FF'
$actualHex = [System.BitConverter]::ToString($actual)

Write-Output "PowerShell version: $($PSVersionTable.PSVersion)"
Write-Output "Child exit code: $exitCode"
Write-Output "File bytes: $actualHex"
Write-Output "Exact bytes preserved: $($actualHex -eq $expectedHex)"
Write-Output "Lab directory: $lab"
```

### How to Read the Results

- **PowerShell 7.4+**, with eligible native stdout redirection: expect `File bytes: 00-0A-0D-80-FF` and `Exact bytes preserved: True`.
- **Windows PowerShell 5.1 or PowerShell 6–7.3**: you may see different bytes, more bytes, or altered characters due to text processing. This shows why **you should not use `>` to copy binary data** in those versions.
- If `Child exit code` is non-zero, or `pwsh`/`powershell.exe` is not found, **do not draw conclusions about byte preservation** from a failed test. Inspect the child command, version, and error message first.

The experiment uses `-NoProfile` so profile scripts do not pollute stdout. Even so, specific applications or hosts can introduce environmental factors; checking both exit code and byte integrity complement each other.

## 18. When Is Native `--output` Safer Than Shell Redirection?

Many native tools offer flags to **write files themselves**, such as `curl` with `-o`/`--output`, or archive tools accepting a destination path. When a script must run across multiple PowerShell versions, this is often the preferred choice:

```powershell
# Structural example: instruct native tool to write directly to a file.
& curl.exe --fail --show-error --silent --location `
    --output .\download.bin $uri

if ($LASTEXITCODE -ne 0) {
    throw "Download failed: $LASTEXITCODE"
}
```

The example uses `curl.exe` on Windows and assumes `$uri` holds a trusted URL. On Unix-like systems running PowerShell, use native `curl` if installed. **Do not run examples without verifying the download source, target path, and file-handling rules.**

Advantages of native `--output`:

- The tool knows it handles bytes and can write the exact format.
- Reduces reliance on `>` behavior in older PowerShell versions.
- May support TLS verification, HTTP error handling, resume, or temp-file writes depending on the program.
- Stderr or logging can stay separate from file data.

You must still check the **exit code, file length, checksum, and data source**. A tool writing directly to disk does not guarantee the downloaded file is what you expect if the URL returned an HTML error page or altered payload.

## 19. PowerShell Streams Are Not Identical to Unix File Descriptors

In POSIX shells, FD numbers `0`, `1`, and `2` represent stdin/stdout/stderr. PowerShell has a **language-level stream system** with more channels:

| PowerShell Stream Number | Name | Representative Command |
| --- | --- | --- |
| `1` | Success | `Write-Output` |
| `2` | Error | `Write-Error` |
| `3` | Warning | `Write-Warning` |
| `4` | Verbose | `Write-Verbose` |
| `5` | Debug | `Write-Debug` |
| `6` | Information | `Write-Information`, part of `Write-Host` behavior |
| `*` | All redirectable streams | `*>` |

PowerShell also has a Progress stream that is not redirected directly like the streams above.

```powershell
Write-Warning 'This is a warning' 3> .\warnings.txt
Write-Error 'This is an error' 2> .\errors.txt
Write-Output 'This is success' > .\success.txt
```

These examples are **PowerShell redirections**, not to be equated with opening OS file descriptor `3` like `exec 3>file` in Bash.

**Important note on stdin:** PowerShell pipelines between cmdlets are **object** pipelines. They do not attach a cmdlet's stdin in the simple POSIX sense of wiring FD `1` to FD `0`. When native programs are involved, PowerShell provides context-appropriate conversion/bridging layers.

## 20. Merging Streams for Text Logs: Valid for Text, Wrong for Binary

When the goal is saving a **text report containing both results and errors**, merging streams can fit:

```powershell
& {
    Write-Output 'Processed 10 items'
    Write-Warning 'One item was skipped'
    Write-Error 'Demo error'
} *>&1 | Out-File -FilePath .\combined-log.txt
```

This is a **text log**, intentionally merged, formatted, and encoded. It is not for storing raw binary data.

With a native program capable of emitting an archive on stdout, keep stderr separate. If errors and data are mixed before writing, searching a string for "did an error message appear" will never recover corrupted bytes.

### Errors Can Exist Even When an Output File Exists

In PowerShell, a native program's exit code can be read via `$LASTEXITCODE` after an eligible invocation:

```powershell
& native-tool --some-operation > .\result.txt

$code = $LASTEXITCODE
if ($code -ne 0) {
    Write-Error "Native tool failed: exit code $code"
}
```

`$LASTEXITCODE` pertains to the most recent native program; when code runs multiple native commands, save it **immediately after the command being checked**. PowerShell cmdlet errors follow different mechanisms, such as error records or exceptions; never use `$LASTEXITCODE` to infer every cmdlet's result.

## 21. Reading Bytes: Never Use Text Readers for Binary Data

`Get-Content` defaults to **text** rules, potentially splitting lines and stripping byte-level details. When you need raw bytes:

```powershell
# Available on both Windows PowerShell 5.1 and PowerShell 7:
$bytes = [System.IO.File]::ReadAllBytes('.\sample.bin')
```

Modern PowerShell also provides `Get-Content`'s `-AsByteStream` parameter:

```powershell
# PowerShell 7+; verify version before use.
$bytes = Get-Content -LiteralPath .\sample.bin -AsByteStream -Raw
```

On **Windows PowerShell 5.1**, you may encounter `Get-Content -Encoding Byte`, which has different syntax from modern versions. Therefore `.NET ReadAllBytes` is the simpler choice when code must run on both 5.1 and 7.

**Do not confuse:** `Get-Content -Raw` **without `-AsByteStream`** still reads **text** as one large string; `-Raw` alone does not guarantee bytes stay intact.

### Large Files Require Memory Care

`ReadAllBytes` loads the entire file into RAM. For large files, use `FileStream` to read/write in chunks, or use native tools supporting direct byte paths. This lesson uses tiny files to focus on redirection mechanics and discourages loading gigabytes into a byte array just for testing.

## 22. Verifying Bytes and Encoding with Hex, Hashes, and Size

When confirming a redirection did not alter contents, rely on **file evidence**, not just whether the file opens.

```powershell
# Inspect file info and hash.
Get-Item -LiteralPath .\sample.bin |
    Select-Object Name, Length

Get-FileHash -LiteralPath .\sample.bin -Algorithm SHA256
```

For small files, inspect hex:

```powershell
$bytes = [System.IO.File]::ReadAllBytes('.\sample.bin')
Write-Output ([System.BitConverter]::ToString($bytes))
```

To compare two files:

```powershell
$hash1 = (Get-FileHash -LiteralPath .\source.bin -Algorithm SHA256).Hash
$hash2 = (Get-FileHash -LiteralPath .\copy.bin -Algorithm SHA256).Hash

Write-Output "Same SHA-256: $($hash1 -eq $hash2)"
```

Matching hashes provide strong integrity evidence in practical verification; in security or software-distribution contexts, also verify a **trusted reference hash** and digital signatures where appropriate.

### Identifying a BOM from Leading Bytes

```powershell
$bytes = [System.IO.File]::ReadAllBytes('.\example.txt')

$first = $bytes | Select-Object -First 4
Write-Output ([System.BitConverter]::ToString([byte[]]$first))
```

If the file starts with `FF-FE`, that normally indicates UTF-16LE with BOM; `EF-BB-BF` normally indicates UTF-8 BOM. Absence of a BOM **does not prove** the encoding is UTF-8; many encodings omit BOMs.

## 23. Decision Flowchart for Choosing the Right File-Writing Method

```mermaid
flowchart TD
    A["What data must be saved?"] --> B{"Need byte-for-byte exactness?"}
    B -->|No, readable text only| C["Pick encoding, newlines, Out-File / Set-Content"]
    B -->|Yes| D{"What is the data source?"}
    D -->|Already have byte[]| E["WriteAllBytes or FileStream"]
    D -->|Native stdout| F{"PowerShell >= 7.4?"}
    F -->|Yes| G["Redirect native stdout directly; avoid 2>&1 / text steps"]
    F -->|No| H["Prefer native --output or direct byte APIs"]
    G --> I["Check exit code + hash/size"]
    H --> I
    E --> I
    C --> J["Check BOM / encoding / newlines if needed"]
```

The flowchart highlights two factors: **data source** and **byte requirements**, rather than simply asking whether you are on Windows or Linux.

## 24. Common Mistakes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| ZIP file written via `native > file.zip` fails to unzip in older PowerShell. | Native stdout was processed as text instead of preserving raw bytes. | Use native `--output`/`-o`, byte APIs, or PowerShell 7.4+ with a direct raw path. |
| `Get-Process > file` produces a text table rather than structured data. | `>` from a cmdlet formats output similarly to `Out-File`. | Use `Export-Csv`, `Export-Clixml`, or a suitable serializer. |
| Same `'text' > file` yields different bytes in 5.1 vs 7. | Different default encodings (UTF-16LE BOM vs UTF-8 no BOM). | Specify encoding explicitly; check BOM and newlines. |
| `Out-File -Encoding utf8` adds a BOM in 5.1 yet not in 7. | The `utf8` setting has version-dependent BOM semantics. | Use .NET `UTF8Encoding($false)` for consistent UTF-8 without BOM. |
| PowerShell 7.4 yet archive still corrupts when using `2>&1`. | Merging stderr causes the path to be processed as strings. | Keep native stdout separate; log stderr separately. |
| Inserting `ForEach-Object` in a native pipeline alters binary data. | Pipeline passes through object/text layer. | Keep eligible native→native byte pipeline or use a byte-copy tool. |
| Changed `$OutputEncoding` yet `Out-File` still writes another encoding. | `$OutputEncoding` does not control `Out-File`'s file encoding. | Use `-Encoding` or suitable text/byte writing APIs. |
| Appending to an old file garbles Vietnamese text. | Appended segment's encoding differs from original file's encoding. | Identify file encoding and use it consistently; avoid mixing encodings. |
| `Get-Content -Raw` assumed to read bytes. | Normal `-Raw` still combines **text** into one string. | Use `ReadAllBytes` or `-AsByteStream -Raw` where supported. |
| Native command returns error code yet output file exists. | File may have been partially written before failure. | Check `$LASTEXITCODE`, size/hash, and use temp files if needed. |
| Error logs mixed into CSV/JSON output. | Merged `2>&1` or `*>` into the data stream. | Keep data stdout separate from log stderr; manage exit status. |
| Script works in `pwsh` yet fails in `powershell.exe`. | Both executables use different versions and encoding rules. | Check `$PSVersionTable` and define the required engine. |

## 25. Applied Scenario: Downloading an Archive and Logging Properly

Suppose a system needs to download a binary archive from a trusted source while preserving error messages and keeping the payload intact during saving.

### Multi-Version Compatible Approach

To minimize reliance on PowerShell redirection behavior, pick a native tool that **writes the file itself** when available:

```powershell
# Illustrative variables; run only once source and destination are verified.
$uri = 'https://example.invalid/archive.zip'
$destination = Join-Path ([IO.Path]::GetTempPath()) 'example-archive.zip'

# On Windows, invoke curl.exe explicitly to avoid the alias in Windows PowerShell 5.1.
& curl.exe --fail --show-error --silent --location `
    --output $destination $uri

$code = $LASTEXITCODE
if ($code -ne 0) {
    throw "Download failed with native exit code $code"
}
```

The URL `example.invalid` is a **non-functional placeholder** illustrating argument passing only. In real systems, verify valid URLs, prevent unintended overwrites, verify checksums/signatures, and clean up temporary files safely. Never run `Expand-Archive` on unverified content.

### PowerShell 7.4+ Approach When a Tool Emits Bytes on stdout

```powershell
# ILLUSTRATIVE PATTERN — assumes native tool emits bytes on stdout.
& native-producer --archive > .\archive.bin

$code = $LASTEXITCODE
if ($code -ne 0) {
    throw "Producer failed: $code"
}

Get-FileHash -LiteralPath .\archive.bin -Algorithm SHA256
```

This is where 7.4+'s byte-preserving redirection truly shines. **Do not** casually insert `2>&1` or `| Out-File` in between, as they can switch processing back to strings.

### Never Treat "File Exists" as Success

A program can create a file and then return an error, write incomplete data, or write an HTML error message instead of an archive. A safe workflow combines:

1. Checking the **exit code** right after the native command.
2. Checking **data length and format**.
3. Comparing **checksums** when a trusted reference exists.
4. Unpacking/processing only after verifying source and integrity.

## 26. Self-Check Exercises

### Exercise 1 — Version Question

**Question:** What did PowerShell 7.4 change for `native-command > output.bin`?

**Suggested Answer:** PowerShell 7.4 added a byte-preserving path for **native** stdout when redirected directly to a file. This does not turn every PowerShell command using `>` into raw byte writing.

### Exercise 2 — Cmdlets vs Native Commands

**Question:** Why does `Get-Process > report.txt` still produce text output in PowerShell 7.4+?

**Suggested Answer:** Because the source is **PowerShell objects**; redirection for cmdlets formats output equivalently to `Out-File`, not raw bytes from a native program's stdout.

### Exercise 3 — Does `2>&1` Make Everything Easier?

**Question:** You want to capture a compressed stream from native stdout in PowerShell 7.4+. Should you run `native-tool 2>&1 > archive.gz` to make sure errors are saved too?

**Suggested Answer:** No. Merging stderr into stdout causes data to be processed as **strings**, risking loss of binary integrity. Keep raw stdout separate from stderr/logs, and inspect the exit code.

### Exercise 4 — Encoding in 5.1 vs 7

**Question:** What encoding does `'ABC' > example.txt` typically produce in Windows PowerShell 5.1 compared to PowerShell 7+?

**Suggested Answer:** Windows PowerShell 5.1 typically writes UTF-16LE with BOM; PowerShell 7+ typically writes UTF-8 without BOM for text.

### Exercise 5 — `$OutputEncoding`

**Question:** Does changing `$OutputEncoding` guarantee `Out-File` writes UTF-8 without BOM?

**Suggested Answer:** No. `$OutputEncoding` mainly affects text sent to **native stdin**. To control text file encoding, specify `-Encoding` per version or use `.NET UTF8Encoding($false)`.

### Exercise 6 — Reading Bytes

**Question:** Does reading a binary file with `Get-Content -Raw` guarantee returning exact original bytes?

**Suggested Answer:** No. Plain `-Raw` still reads text. Use `[IO.File]::ReadAllBytes(...)` on all versions or `Get-Content -AsByteStream -Raw` where supported.

### Exercise 7 — Checking Native → Native Streams

**Question:** Why can inserting `ForEach-Object { $_ }` between two native programs passing a ZIP file over a pipe be unsafe?

**Suggested Answer:** Because the middle stage passes through PowerShell's **object/text** pipeline, breaking the native→native byte-preservation path. For binary data, preserve a direct byte path or use byte-copying tools/APIs.

### Exercise 8 — Appending and Encoding

**Question:** Why can `>>` onto a file originally created by another program corrupt Vietnamese text?

**Suggested Answer:** The encoding used for the appended part can differ from the existing content's encoding. Identify the original encoding and use a consistent append method rather than assuming `>>` detects every case automatically.

### Exercise 9 — Writing Data Containing Byte `FF`

Given byte array `[byte[]](0,10,255)`. **Question:** Which method properly writes those exact three bytes in both PowerShell 5.1 and 7?

**Suggested Answer:**

```powershell
[byte[]] $raw = 0, 10, 255
[IO.File]::WriteAllBytes('.\bytes.bin', $raw)
```

This writes `byte[]` directly without going through text formatting.

### Exercise 10 — Exit Codes and Integrity

**Question:** A native tool creates `result.bin` yet returns `$LASTEXITCODE = 7`. Should you report "success" just because the file appeared?

**Suggested Answer:** No. Report failure, check for truncated/partial content, verify checksums, and use the file only after validating it.

## 27. Official Technical References

The following Microsoft Learn pages serve as reference sources for major version differences:

- [about_Redirection — PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection?view=powershell-7.5): streams, redirection operators, 7.4 native byte-preservation change, exception when merging stderr and stdout.
- [about_Character_Encoding — PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding?view=powershell-7.5): encoding defaults in Windows PowerShell and PowerShell 7, BOM, `Out-File`, `>>`, `$OutputEncoding`.
- [about_Pipelines — PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipelines?view=powershell-7.5): object pipeline model and native byte path.
- [Out-File — PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/out-file?view=powershell-7.5): `-Encoding`, `-Width`, `-Append` parameters and text-writing purpose.
- [What's New in PowerShell 7.4](https://learn.microsoft.com/en-us/powershell/scripting/whats-new/what-s-new-in-powershell-74): official introduction of the native byte pipeline feature.

When using a newer release or an environment with experimental features, consult documentation for **that exact version** and test with sample bytes rather than assuming behavior from another version.

## 28. Key Takeaways

- **PowerShell is not always a byte pipe:** pipelines between cmdlets pass objects; `Out-File` and `>` from cmdlets produce formatted text.
- **Windows PowerShell 5.1** normally writes text in **UTF-16LE with BOM** via `Out-File`/`>`; **PowerShell 7+** defaults to **UTF-8 without BOM** for text.
- **Starting in PowerShell 7.4**, stdout of **native programs** can be redirected directly to a file or native stdin **while preserving bytes** in supported constructs.
- **Raw byte guarantees do not apply** whenever steps turn data into text/objects—especially **merging native stderr into stdout via `2>&1`**.
- **`$OutputEncoding` differs from `Out-File` encoding**, and `Get-Content -Raw` does not mean reading bytes.
- **`ReadAllBytes`/`WriteAllBytes` provide a clear path for byte operations** across both Windows PowerShell 5.1 and PowerShell 7; use `FileStream` for large payloads.
- **Exit codes, sizes, checksums, and encodings** are distinct checks; never treat "file was created" as sufficient proof of success.

Understanding the exact boundary between **text, objects, and bytes**, as well as PowerShell's version milestones, helps you write stream-redirection and pipeline scripts that are accurate, safe, and verifiable on Windows, Linux, and macOS.