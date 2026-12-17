# Terminal, File, and Program Encodings Do Not Have to Match

A colleague sends a CSV file with the header `Họ tên,Địa chỉ`. You open the file in an editor and the Vietnamese text looks normal. Yet when you run a command to read it in the terminal, the screen displays `Há»  tÃªn` or `�` marks. Conversely, the same program prints Vietnamese properly when run directly, yet produces garbled output when redirected to a file and reopened. The root cause is **not necessarily corrupted original data**: each point along the path may be using a different **encoding**.

In the **Localization and Encoding** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson focuses on the differences between **terminal encoding, file encoding, and program encoding**. This foundational knowledge enables stable use of shells, paths, quoting, environment variables, stdin/stdout, pipelines, and scripts across Windows, Linux/macOS, Bash, and PowerShell.

> **Practice scope:** Observational examples using PowerShell/.NET, `locale`, `chcp`, `od`, or `Format-Hex` are explained per platform. File-writing or transcoding examples must be performed on **authorized copies**; never overwrite work data merely to test an encoding. PowerShell versions, code pages, locale environments, and native programs can differ, so always verify on the target runtime.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **bytes**, Unicode code points, rendered characters, and how data is encoded/decoded.
- Map boundaries across **file → program → pipe → terminal** and pinpoint where encodings must align.
- Explain **mojibake**, the replacement character `�`, missing-font boxes, and cases where data is intact despite garbled rendering.
- Identify UTF-8, UTF-8 with BOM, UTF-16LE/BE, and certain legacy code pages using appropriate indicators, while understanding the limits of encoding guessing.
- Distinguish terminal encoding, Windows console code pages, Unix locale, and encodings chosen by programs.
- Understand how Bash pipes bytes whereas PowerShell passes objects and text across processing layers, and why redirection can alter encoding.
- Recognize common differences between **Windows PowerShell 5.1** and **PowerShell 7+**, including native redirection changes starting in PowerShell 7.4.
- Use **read-only** commands to inspect bytes, environment, and configuration before deciding to transcode.
- Design consistent UTF-8 read/write workflows that preserve bytes when required and back up files before converting.
- Avoid confusing **encoding** with **newlines**, **locale**, **fonts**, **Unicode normalization**, and **permissions**.

## 2. Overall Model: A Line of Text Passes Through Multiple Layers

Suppose an application reads `names.txt` and prints its contents to the screen:

```text
  File on disk
  +---------------------+
  | Specific BYTES      |
  | (e.g., UTF-8)       |
  +---------------------+
            |
            | file reader CHOOSES encoding to decode
            v
  Program
  +---------------------+
  | Character string /  |
  | Unicode text in RAM |
  +---------------------+
            |
            | stdout writer CHOOSES encoding to encode
            v
  Stdout / pipe / console
  +---------------------+
  | Bytes or objects    |
  | depending on layer  |
  +---------------------+
            |
            | Terminal / shell / host decodes, renders
            v
      Displayed characters
```

**There is no mandatory rule** forcing the file reader, stdout writer, and terminal to pick the same encoding automatically. An application might read UTF-8, print in a Windows legacy code page, while the terminal expects UTF-8—or vice versa.

### 2.1. Four questions to answer when you see garbled text

1. **Byte source:** Which encoding did the file or upstream program use to produce the data?
2. **Byte reader:** Which encoding does the program use to decode the source?
3. **Byte writer:** When writing to stdout, a file, or a pipe, which encoding does the program use to encode?
4. **Receiver/renderer:** Which encoding/font does the terminal, editor, or consumer use to interpret and draw the content?

Even **one mismatched encode/decode pair** can garble text. Changing fonts when the decoder already misread the bytes will not fix mojibake.

### 2.2. Three ways of connecting programs behave differently

| Path | Data form at the boundary | Encoding decision point |
| --- | --- | --- |
| Native program A → Unix pipe → native B | Primarily a **byte stream** | A's encoding and B's decoding |
| PowerShell cmdlet → PowerShell cmdlet | Primarily **.NET objects**, not raw bytes | When reading/writing files, console, or native apps |
| Native app → shell redirect → file | May be raw bytes or decoded/re-encoded depending on shell/version | How the shell implements redirection |

This explains why identical `>` syntax does not guarantee **identical output bytes** across Bash, Windows PowerShell 5.1, and PowerShell 7.4.

## 3. Bytes, Unicode, and Glyphs: Three Different Concepts

A phrase like `Đà Nẵng` is text recognized by a reader. Machines represent it across layers:

- **Unicode code point:** an abstract character identifier, such as `U+00E9` for `é`.
- **Encoding:** rules converting a sequence of code points to bytes and back, such as UTF-8 or UTF-16.
- **Glyph/font:** the visual shape drawn on screen, which can vary by font or be missing altogether.

Example:

```text
Abstract character:          é (U+00E9)
UTF-8 bytes:                 C3 A9
UTF-16LE bytes:              E9 00
Windows-1252 byte:           E9  (in that mapping)
```

Not every encoding can represent every Unicode character. For instance, Windows-1252 cannot represent the full Vietnamese alphabet or many other scripts.

### 3.1. UTF-8 is variable-length

UTF-8 encodes a Unicode scalar value in **1 to 4 bytes**. Ordinary ASCII characters share ASCII byte values; non-ASCII characters may require multiple bytes:

```text
"A"      → UTF-8: 41
"é"      → UTF-8: C3 A9
"Đ"      → UTF-8: C4 90
"😀"     → UTF-8: F0 9F 98 80
```

**Counting bytes is not counting characters.** Even code point count may not match *grapheme clusters* (clusters a user sees as a single character). This matters when slicing strings, bounding filename lengths, or aligning terminal columns.

### 3.2. One visible character can have multiple Unicode representations

These two strings usually **look identical**:

```text
é             U+00E9              (precomposed)
e + ◌́         U+0065 U+0301       (combining sequence)
```

They have **different code point sequences and UTF-8 bytes**. Unicode normalization like NFC/NFD produces a canonical form when needed, yet **normalization is not encoding conversion**.

A byte comparison, hash, or byte-exact filename lookup can distinguish them despite visual similarity; comparison/canonicalization behavior also depends on filesystem, locale, and program.

### 3.3. Missing font glyphs differ from mis-decoding

- **Missing glyph:** data was decoded properly, yet the font cannot draw the character, typically showing empty boxes/squares or the font's missing-glyph symbol.
- **Mojibake:** bytes were decoded with the wrong encoding, producing **different yet valid** characters, such as `Ã©` instead of `é`.
- **Replacement character:** the decoder encountered bytes invalid under the chosen encoding and substituted `�` (`U+FFFD`) in replacement mode.

Do not blindly change encodings just because you see boxes in a terminal: inspect code points/bytes and font coverage first.

## 4. Why Can UTF-8 Bytes Become `Ã©`?

The character `é` is UTF-8 encoded into two bytes:

```text
UTF-8 encode:
  é → C3 A9

RIGHT: UTF-8 decode
  C3 A9 → é

WRONG: Windows-1252 decode
  C3    → Ã
  A9    → ©
  Result → Ã©
```

This is **mojibake**: the bytes are not necessarily corrupted, but the reader applied the wrong character table. For Vietnamese, the garbled output often grows longer because many characters take two or three UTF-8 bytes.

### 4.1. In-memory experiment using PowerShell/.NET

```powershell
$text = 'é'
$bytes = [Text.Encoding]::UTF8.GetBytes($text)
$hex = ($bytes | ForEach-Object { $_.ToString('X2') }) -join ' '

$correct = [Text.Encoding]::UTF8.GetString($bytes)
$wrong = [Text.Encoding]::GetEncoding(1252).GetString($bytes)

[pscustomobject]@{
    BytesHex = $hex
    Correct  = $correct
    Wrong    = $wrong
}
```

Result **when Windows-1252 is supported**: `BytesHex = C3 A9`, `Correct = é`, `Wrong = Ã©`. This experiment converts only an **in-memory byte array**, without reading or writing files.

### 4.2. Mis-encoding can destroy data

Not every bug can be fixed by “reopening with another encoding”. If a program mis-decoded data and then **overwrote the file** with output containing `�`, the original bytes may already be lost. Likewise, encoding an unrepresentable character into a legacy encoding may substitute `?` via fallback.

Therefore:

1. **Never overwrite the source file** before confirming its encoding.
2. Keep the **original raw bytes** and record which tools/encodings were used.
3. Preview first using read-only inspection.
4. Transcode only on a **copy**, comparing bytes and content.

### 4.3. Correct decoding does not guarantee correct rendering

A program can decode bytes into valid Unicode yet print to a terminal whose font lacks the glyphs. In that case the in-memory text is right while the UI looks broken. Separate **data correctness** from **terminal rendering capability**.

## 5. File Encoding: Metadata Is Not Always Present in Bytes

An ordinary text file contains only bytes. **Most files lack a mandatory metadata field stating “I am UTF-8”.** Software selects an encoding via format contracts, parameters, BOMs when present, default rules, or heuristics.

| Data form | Common indicator | Limitations |
| --- | --- | --- |
| UTF-8 **without BOM** | Byte sequences valid under UTF-8 | Pure ASCII bytes are also valid in many other encodings; validity does not prove intent |
| UTF-8 **with BOM** | First three bytes `EF BB BF` | BOM is only a marker; programs may treat it as `U+FEFF` if unhandled |
| UTF-16LE **with BOM** | First two bytes `FF FE` | Do not confuse with UTF-32LE `FF FE 00 00`; inspect further structure |
| UTF-16BE **with BOM** | First two bytes `FE FF` | Not the default format of all software |
| Legacy single-byte code pages | May contain non-ASCII bytes such as `E9` | Usually **cannot be reliably distinguished** from bytes alone |
| Binary data | May contain `00` bytes, control sequences, or magic bytes | **Not every `00` byte proves a binary file**; UTF-16LE contains many `00`s |

### 5.1. What is a BOM?

A **Byte Order Mark** is a special signature at the beginning of some Unicode files:

```text
UTF-8 BOM     EF BB BF
UTF-16 LE     FF FE
UTF-16 BE     FE FF
UTF-32 LE     FF FE 00 00
UTF-32 BE     00 00 FE FF
```

In UTF-16/UTF-32, the BOM indicates byte order (*endianness*). UTF-8 has no endianness issue; its BOM is an **optional signature**, unnecessary and sometimes disruptive to programs not expecting it.

For example, a script or CSV reader that fails to strip a UTF-8 BOM may treat the first column header as containing `U+FEFF`:

```text
Assumed: "name"
Actual:  U+FEFF + "name"
```

Column lookups for `"name"` then fail even though the header looks right visually.

### 5.2. No BOM does not mean not UTF-8

Modern UTF-8 is usually **BOM-less**. A file containing only `A-Z`, digits, and ASCII punctuation has identical bytes in UTF-8 and many legacy code pages, making encoding impossible to prove conclusively from those bytes alone.

Format contracts are more authoritative: for instance, an API specifying `Content-Type ... charset=utf-8`, a repository standardizing on UTF-8, or a producer documenting its output encoding.

### 5.3. UTF-16LE is frequently misread when inspected raw

The ASCII string `AB` in BOM-less UTF-16LE has bytes:

```text
41 00 42 00
```

A tool implicitly assuming UTF-8/ASCII may display interleaved NUL characters or classify it as “binary”. That is a **wrong-encoding read**, not necessarily a corrupt file.

### 5.4. A file may not use one uniform encoding throughout

A broken file can be created by concatenating raw bytes from two different sources—for example, a UTF-8 prefix followed by Windows-1252 lines. Selecting a **single encoding for the whole file** cannot recover every segment accurately. Identify data sources and join boundaries, and fix the producer pipeline rather than just toggling encodings in an editor.

## 6. Terminal Encoding: Input and Output Paths

A terminal emulator or console host receives bytes/control sequences from a program and **renders** them as characters. The terminal layer also translates keyboard input into data sent to the process.

Two distinct directions:

```text
  Keyboard → terminal → program stdin
       input encoding / console input APIs

  program stdout → terminal → screen
       output encoding / console output APIs / font
```

**Input encoding does not have to match output encoding.** Traditional Windows environments also distinguish console input and output code pages; one native program may call wide-character APIs while another calls code-page-dependent byte APIs.

### 6.1. The terminal does not alter bytes stored in files

If an editor opens a UTF-8 file on disk, changing fonts or terminal settings **does not transcode the file**. Conversely, changing the save encoding of a file does not force an existing native program to change how it encodes stdout.

| Change | Direct effect | Does not automatically do |
| --- | --- | --- |
| Pick a font with Vietnamese glyphs | How already-decoded characters are drawn | Fix UTF-8 bytes decoded under the wrong code page |
| Pick an encoding when opening in an editor | How the editor decodes bytes | Change stdout encoding of a running program |
| Pick an encoding when **saving** a file | New bytes written to the file | Synchronize all terminals/consumers |
| Change console code page | Part of how console/apps handle text bytes | Transcode files on disk or fix every app |
| Change locale | Language rules; sometimes app charset selection | Force every program to use UTF-8 |

### 6.2. Modern terminals usually use UTF-8, yet programs might not

Many Linux/macOS terminals and modern terminal apps default to UTF-8. However, a C/native program may use another locale, hardcode a legacy encoding, or emit arbitrary raw bytes.

Example:

```text
Native tool → emits Windows-1252 byte E9
Terminal    → decodes as UTF-8
Result      → invalid UTF-8 or replacement character
```

Here, changing the font cannot turn a lone `E9` byte into UTF-8 `é`, because UTF-8 `é` requires `C3 A9`.

### 6.3. Control sequences are not ordinary text characters

Terminals process special bytes for display control (escape sequences, colors, line erasure, cursor motion). When stdout is redirected to a file, those control bytes may remain, looking like “garbage” in editors that do not interpret escape sequences.

This is not strictly an encoding error. Distinguish **terminal controls** from **character data**, and instruct programs to emit plain/no-color text when exchanging data.

## 7. Encoding Inside a Program: Reading and Writing Can Be Independent

A program has multiple encoding choice points:

```text
  File input     --decode A-->  In-memory strings
  Network input  --decode B-->  In-memory strings
  Stdin bytes    --decode C-->  In-memory strings

  In-memory strings --encode D--> Stdout bytes
  In-memory strings --encode E--> Stderr bytes
  In-memory strings --encode F--> File output
```

A through F **do not have to match**. For instance, a program might read a Windows-1258 CSV, process Unicode text internally, print UTF-8 to stdout, and write a UTF-16LE report. When integrating programs, determine the **contract at each boundary** rather than simply asking “does the app support Unicode?”.

### 7.1. In-memory Unicode strings do not equal UTF-8 bytes

PowerShell uses .NET strings (`System.String`), typically represented internally as **UTF-16 code units**. Yet when that string leaves for a **file, native pipe, or terminal**, an appropriate encoding/output API is applied.

Therefore:

```powershell
$message = 'Tiếng Việt'
```

does not automatically mean stdout or a file will be written as UTF-8. That depends on cmdlets, native redirection, PowerShell version, and encoding parameters.

### 7.2. File reader and file writer do not automatically coordinate

If a file holds UTF-8 bytes yet a program chooses Windows-1252 when opening it:

```text
UTF-8 file bytes → Decode Windows-1252 → Garbled text
                                          |
                                Encode UTF-8 → New file
```

The new file is UTF-8 **at the byte level**, yet the text content was already corrupted at the decode step. Simply “saving as UTF-8” cannot repair it.

### 7.3. Why can a bug appear only when redirecting?

Some programs inspect whether stdout is a **TTY/console** or a **pipe/file**:

- When attached to a terminal, it may call Unicode/console-specific APIs.
- When redirected to a pipe, it may encode using locale, a code page, or another configuration.
- It may disable colors, alter buffering, or switch to a machine-readable format.

Consequently, output from `tool` and `tool > output.txt` **can differ right at the source program**, before shell redirection semantics even apply. To diagnose, compare raw bytes across both invocation paths rather than assuming every tool emits an identical stream.

### 7.4. Stderr may use a different encoding than stdout

An application might write Vietnamese error messages through a different library than the one writing stdout data, or directly to the console. Merging via `2>&1` can force a single decoder to parse data from **two different encoding sources**.

Never treat “all output from the same program is UTF-8” as an absolute law. For scripts requiring clean logs, **publish the encoding and format of both stdout and stderr**, or emit logs via a unified protocol.

## 8. Bash and Unix: Pipes Carry Bytes, Locale Supplies Context

In the Unix model, a typical native pipeline:

```bash
producer | consumer
```

connects file descriptors via a pipe, transporting a **byte stream** without attaching “UTF-8” or “UTF-16” metadata or converting UTF-8 to ISO-8859-1.

```text
producer stdout [bytes] → kernel pipe [bytes] → consumer stdin
```

If `producer` emits UTF-8 while `consumer` decodes under a legacy locale, output still breaks even though **the pipe functioned flawlessly**.

### 8.1. Locale influences choices in some programs

On POSIX/Unix systems, variables such as:

```bash
printf 'LANG=%s\n' "${LANG-}"
printf 'LC_CTYPE=%s\n' "${LC_CTYPE-}"
printf 'LC_ALL=%s\n' "${LC_ALL-}"
```

provide locale context. `LC_CTYPE` governs **character classification and multibyte encoding**; `LC_COLLATE` governs sorting; `LC_MESSAGES` governs message language where supported.

Precedence generally gives `LC_ALL` priority over all `LC_*` categories, then specific category variables, then `LANG`. Details depend on the locale library and program. **An application may ignore locale or accept an explicit encoding option.**

### 8.2. Inspecting locale and charset

In an environment with the `locale` utility:

```bash
locale
locale charmap
```

`locale charmap` typically prints the charset name selected by the active locale (e.g., `UTF-8`), though it does not guarantee every program encodes stdout in that charset.

If an environment has only `C` or `POSIX`, programs may handle non-ASCII strings differently or raise errors. Many modern Linux systems include `C.UTF-8`, yet **not every Unix system provides that locale name**.

### 8.3. Scoping a locale to a single invocation

For a program whose behavior depends on locale:

```bash
LC_ALL=C some_command
```

sets `LC_ALL=C` for **that invocation** per shell rules, rather than permanently. It can alter **collation, messages, character classification, and encoding expectations**; do not treat it as a universal “fix all UTF-8 errors” trick.

When UTF-8 is needed, choose a **UTF-8 locale actually installed on the machine** and verify with `locale -a` (if supported). Avoid hardcoding `en_US.UTF-8` or `vi_VN.UTF-8` in cross-system scripts without sensible fallbacks.

### 8.4. `LC_COLLATE` affects ordering, not UTF-8 bytes

A `sort` command can produce different orders under different locales even on the exact same UTF-8 file. That reflects **text comparison/sorting rules**, not transcoding of input bytes.

Likewise, `grep`, regexes, `tr`, `awk`, or character-splitting tools may behave differently when locale defines multibyte character boundaries.

## 9. Windows: Console Code Pages and Application Code Pages

Windows has a long history of **legacy code pages**. Distinguish among:

- **Console input code page:** used by some APIs/programs to interpret console input.
- **Console output code page:** used by some APIs/programs to display byte text in the console.
- **Windows ANSI code page** (ACP) and **OEM code page:** tables that legacy applications may use for certain APIs or data.
- **File encoding** chosen by an application: may be UTF-8, UTF-16LE, or a distinct code page, not necessarily matching the console.

The term “ANSI” in Windows documentation generally refers to the **current Windows legacy code page**, **not a single universal encoding named ANSI**. Similarly, “OEM” refers to a legacy environment code page class, not UTF-8.

### 9.1. Checking the console code page from CMD

In Command Prompt:

```bat
chcp
```

Without arguments, `chcp` displays the **active console code page** via the Windows utility—for instance `437`, `850`, `1258`, or `65001` depending on environment. `65001` typically denotes UTF-8.

`chcp` **does not change file encodings**, read file contents, or reveal which code page every application uses.

### 9.2. Checking console encoding from PowerShell

In a PowerShell console with compatible streams:

```powershell
[Console]::InputEncoding.WebName
[Console]::InputEncoding.CodePage
[Console]::OutputEncoding.WebName
[Console]::OutputEncoding.CodePage
```

When PowerShell is hosted by an environment without a standard console, these properties may differ from expectations or fail to represent the real terminal completely. **Do not equate .NET console properties with every native executable's internal encoding.**

### 9.3. `chcp 65001` is not a data transcoder

Some guides suggest:

```bat
REM CHANGES THE ACTIVE CONSOLE CODE PAGE:
chcp 65001
```

This is an **illustrative example**, not something you must run in an active work session. It selects UTF-8 as the console code page in applicable environments, yet it:

- Does not convert a Windows-1258 or UTF-16 file to UTF-8.
- Does not force all native programs to switch internal encoding to UTF-8.
- Does not alter the Windows ANSI code page used by all applications.
- Can break legacy tools expecting another code page for input or display.
- Does not guarantee the console font has needed glyphs or that redirection through other shells preserves bytes.

When working with legacy tools, check **the tool's encoding documentation and actual code page**, and test in an isolated console before changing configuration.

### 9.4. CMD `type` and `echo` are not universal file decoders

In CMD:

```bat
type sample.txt
```

`type` essentially outputs file contents to console/stdout; do not treat it as an **automatic multi-encoding detector**. UTF-16LE files, BOM-less UTF-8 files, legacy code pages, and files with control bytes may render inconsistently or remain ambiguous under `type`.

`echo` in CMD emits text from the command processor via its output path; when redirected, emitted bytes can depend on **how CMD and console APIs encode text**. Never assume `echo Tiếng Việt > output.txt` always produces UTF-8.

## 10. PowerShell: Same Text-Writing Intent, Different Defaults

PowerShell both processes **objects** and provides multiple file-reading/writing cmdlets. Encoding rules vary by **version** and **cmdlet**.

### 10.1. Windows PowerShell 5.1: inconsistent defaults

According to Microsoft's `about_Character_Encoding` documentation, common defaults in **Windows PowerShell 5.1** include:

| Operation | Typical default when creating a new file |
| --- | --- |
| `Out-File` and PowerShell `>`/`>>` | UTF-16LE **with BOM** |
| `Set-Content` / `Add-Content` to new or empty file | Windows legacy **ANSI** code page (`Default`) |
| `Export-Csv` default | ASCII |
| `-Encoding UTF8` across many PS5.1 cmdlets | UTF-8 **with BOM** |
| `Get-Content` reading **BOM-less** file | Usually assumes Windows ANSI code page |

This explains why two seemingly similar commands may produce different bytes in PS5.1:

```powershell
# ILLUSTRATIVE ONLY: creates/overwrites files if executed.
'Tiếng Việt' | Out-File -FilePath 'a.txt'
'Tiếng Việt' | Set-Content -LiteralPath 'b.txt'
```

`a.txt` may be UTF-16LE with BOM; `b.txt` may use a legacy code page unable to represent all characters. **Never run on paths with important files**, as both can overwrite.

### 10.2. PowerShell 7+: UTF-8 without BOM is the default direction

In modern PowerShell 7+, text-writing cmdlets generally default to **UTF-8 without BOM** (`utf8NoBOM`). The command:

```powershell
# ILLUSTRATIVE ONLY: creates a file if executed.
'Tiếng Việt' | Set-Content -LiteralPath 'message.txt'
```

can produce **different bytes** than the identical syntax on Windows PowerShell 5.1. Thus, a script that works on PS7 is not guaranteed to write the right encoding on PS5.1 if it relies on defaults.

### 10.3. `-Encoding utf8` also varies by version

| Goal | Windows PowerShell 5.1 | PowerShell 7+ |
| --- | --- | --- |
| `-Encoding UTF8` | Typically writes UTF-8 **with BOM** | Typically writes UTF-8 **without BOM** |
| `-Encoding Unicode` | UTF-16LE | UTF-16LE |
| `-Encoding Default` | Windows ANSI code page | Do not assume identical meaning/options in modern versions |
| `-Encoding utf8BOM` | No built-in enum value by default | Explicit option available |
| `-Encoding utf8NoBOM` | No built-in enum value by default | Explicit option available |

If a consumer requires **exact UTF-8 without BOM**, specify **supported PowerShell versions** or call .NET APIs with `UTF8Encoding(false)`; never rely blindly on identical parameter strings across PS5.1/PS7.

### 10.4. Checking the actual version

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition

Get-Command -Name Get-Content, Set-Content, Out-File
```

These commands are read-only. Seeing a cmdlet present does not guarantee identical parameters or encoding defaults: consult **version-specific documentation** and test on a copy.

### 10.5. PowerShell scripts containing Unicode also have source encoding

A `.ps1` file written in UTF-8 **without BOM** containing Vietnamese literals parses cleanly in PowerShell 7+, whereas **Windows PowerShell 5.1** may assume legacy ANSI encoding for BOM-less scripts and misinterpret literals.

If you must support **PS5.1 and non-ASCII source text**, a common compatibility choice is saving the script as **UTF-8 with BOM**. However, some Unix tools handle a leading BOM poorly, especially in scripts with shebangs. Decide based on the **target runtime**, rather than forcing one file style across all platforms.

### 10.6. Appending does not guarantee preserving existing encoding

In PS5.1, `Out-File -Append` and `>>` **do not automatically guarantee** matching the existing file's encoding. If an older file was created in UTF-8 and appended content is written in UTF-16LE, you can produce a **mixed-encoding** file.

Avoid appending to files with unknown encodings. Inspect bytes, choose append methods with explicit encoding parameters, and consider writing new files instead of interleaving into machine-parsed artifacts.

## 11. PowerShell with Native Programs: `$OutputEncoding` and Console Decoding

PowerShell pipelines between **cmdlets** generally pass objects. Yet when a stage is a native program, a **bytes ↔ .NET strings boundary** arises depending on version.

```text
 PowerShell objects/text --encode--> native stdin
 native stdout bytes       --decode--> PowerShell text
```

Those two steps can use **different encoding choices**.

### 11.1. `$OutputEncoding` typically governs data sent to native stdin

In PowerShell:

```powershell
$OutputEncoding.WebName
$OutputEncoding.CodePage
```

`$OutputEncoding` controls how PowerShell encodes **text piped to native applications' stdin** in many scenarios. It is **not a global parameter deciding the encoding of every `Out-File` or `Set-Content`**.

In Windows PowerShell 5.1, the default was historically ASCII, causing lost accents when piping PowerShell strings to an external program's stdin. In modern PowerShell 7+, defaults and integration typically align with UTF-8. This explains:

```powershell
# EXAMPLE ONLY; DO NOT ASSUME "native_filter" EXISTS ON YOUR HOST:
'Tiếng Việt' | native_filter
```

When PowerShell 5.1 sends Unicode text through an ASCII encoding incapable of representing Vietnamese, data can be replaced with fallback characters before the native app ever receives it.

### 11.2. `[Console]::OutputEncoding` can affect how native output is decoded

When PowerShell reads stdout bytes from a native application and turns them into strings, the console/output encoding may be used as part of the decoding path depending on runtime and invocation.

```powershell
# Read current configuration only:
$OutputEncoding.WebName
[Console]::OutputEncoding.WebName
```

**Do not set both to UTF-8 in a shared machine profile just because one tool broke.** A native application can still emit legacy bytes regardless of console settings, and changing the console output code page can affect other programs.

### 11.3. Key change starting in PowerShell 7.4

Starting in **PowerShell 7.4**, when a **native command's stdout** is redirected via `>` to a file or passed directly through a native-to-native byte pipeline, PowerShell supports **preserving the raw byte stream** rather than decoding and re-encoding as text by default as in earlier versions.

```text
PowerShell pre-7.4, typical native output path:
  native bytes → decode to string → encode → file/pipe

PowerShell 7.4+, applicable native stdout paths:
  native bytes → preserve bytes → file / another native stdin
```

This is a major improvement for **binary** data or non-UTF-8 byte encodings. However, **do not generalize this to every redirection path**:

- If native output passes through a **text-processing PowerShell cmdlet**, decoding/encoding still occurs per cmdlet semantics.
- When **merging stderr into stdout** (`2>&1`), byte-stream preservation has limitations; merged streams may be processed as text.
- PowerShell versions before 7.4 do not have this automatic byte-preserving behavior.

Therefore, whenever preserving raw bytes from a native program matters, verify **PowerShell version, pipeline topology, and whether any cmdlet sits in between**.

### 11.4. `Write-Output`, `>`, and native stdout differ

Compare:

```powershell
# PowerShell cmdlet emitting a string object:
Write-Output 'Tiếng Việt'

# Native application emitting bytes per its own logic:
& some-native-tool.exe
```

These two calls do not share the same data source model. From PowerShell 7.4 onward, `native.exe > output.bin` can preserve native bytes under applicable conditions, whereas `Write-Output ... > output.txt` follows **PowerShell formatting / `Out-File` semantics**.

**Do not conflate the two:** “PowerShell 7.4 preserves bytes on native redirection” **does not mean every PowerShell command using `>` bypasses encoding**.

## 12. Newlines, BOMs, Control Characters, and Encoding Are Distinct Issues

When a file looks “broken” in a terminal, the cause is sometimes not encoding at all:

| Symptom | Likely factor | What to distinguish |
| --- | --- | --- |
| `^M` at line ends in some Unix tools | Windows CRLF (`0D 0A`) | This is a **newline convention**, not invalid UTF-8 |
| One line appears overwritten across multiple segments | Control characters, tabs, or terminal width | Not synonymous with a broken decoder |
| `ï»¿` at start of file | UTF-8 BOM decoded as Windows-1252 | Leading-byte encoding mismatch |
| Hidden `U+FEFF` in first column header | UTF-8 BOM decoded as a character and not stripped | BOM handling issue, not just font |
| Many interleaved `00` bytes | Possibly UTF-16LE | Do not blindly assume the whole file is binary |
| Boxes when emojis appear | Font or terminal lacks glyphs | Bytes and Unicode may still be valid |
| `�` in text after reading | Decoder hit invalid bytes / replacement already saved | Inspect raw bytes to find when data loss occurred |

### 12.1. CRLF and LF are line-ending byte sequences

Systems follow common conventions:

```text
Unix/Linux line ending:    LF      0A
Windows line ending:       CRLF    0D 0A
Legacy single CR:          CR      0D
```

In UTF-8, those bytes represent the respective line break characters. In UTF-16LE, however, CR/LF bytes are accompanied by `00`.

**Converting CRLF to LF is not converting Windows-1258 to UTF-8.** A tool might do both, yet they are **two independent operations** that should be specified explicitly.

### 12.2. A file can have valid encoding yet the wrong newline

For example, a UTF-8 shell script with CRLF can break a Unix shebang because CR may be parsed as part of the interpreter path. Fixing newlines appropriately resolves it **without changing encoding**.

Conversely, a UTF-8 CSV using LF is still valid Unicode; do not convert it to UTF-16LE merely because a Windows tool expects CRLF.

### 12.3. `UTF-8 BOM` in shell scripts with shebangs

For Unix scripts:

```bash
#!/usr/bin/env bash
printf 'hello\n'
```

The OS expects **`#!` at the very start of the file** for a shebang. If the file starts with UTF-8 BOM `EF BB BF` before `#!`, the kernel may fail to recognize the shebang when executed directly.

Some interpreters/editors strip a BOM when reading source files themselves; that is **interpreter behavior**, not a guarantee that the OS kernel recognizes a BOM at the start of an executable script.

## 13. Distinguishing Vietnamese Display Failure Patterns

### 13.1. Consistent mojibake

Example:

```text
Intended:  Tiếng Việt
Displayed: Tiáº¿ng Viá»‡t
```

Patterns like `Ã`, `Â`, `á»`, `áº` often suggest **UTF-8 bytes decoded as a legacy code page**. That is only a **clue**, not sufficient proof of exactly which code page was used.

If the **original raw bytes** remain intact, re-decoding with the right encoding recovers the text without data loss. Once garbled text has been re-encoded and overwritten multiple times, recovery grows much harder.

### 13.2. Replacement character `�` / U+FFFD

A decoder encountering an invalid byte sequence may emit `U+FFFD`. For instance, a lone `E9` byte is `é` in Windows-1252, yet **is not valid UTF-8** on its own. A UTF-8 decoder in replacement mode may render `�`.

Once replacement characters are **written back to disk**, original byte details may be permanently absent from the new copy. Switching fonts or re-encoding `�` as UTF-8 preserves only the replacement character, never reconstructing `é`.

### 13.3. Looks fine in an editor, breaks under `type` or `cat`

Analyze step by step:

1. Which file encoding did the editor choose? Is it displaying UTF-8, UTF-16, or a legacy code page?
2. Did `cat`/`type` emit raw bytes, or did an application decode/re-encode?
3. Which encoding does the terminal expect?
4. Does the file contain a BOM or control bytes?
5. Did any program insert conversion along a pipeline?

An editor may auto-detect encodings better than a terminal; that **does not prove the file uses the encoding the editor guessed**. For engineering decisions, inspect raw bytes and the format contract.

### 13.4. Prints fine directly, breaks when redirected with `>`

This can result from differences between:

- A native command printing to the console via wide-character APIs while writing to files via byte stdout.
- A shell capturing output and **decoding/re-encoding** on redirection.
- PowerShell versions differing in `Out-File` defaults or native byte-stream preservation.
- The program altering its encoding because stdout is not a terminal.

Never test fixes by running `>` repeatedly onto the **same source file**. Write separate test outputs in an authorized test directory and compare bytes.

### 13.5. Corrupted only in stderr or logs

Stderr may travel through a separate path than stdout, and logging libraries may pick their own encoding. An application printing UTF-8 data while logging exception messages in the Windows ANSI code page can certainly happen.

For machine-readable logs, check whether the tool offers an **explicit encoding flag**, **JSON/UTF-8 output**, or a documented output API, instead of trying to patch garbled bytes later in the terminal.

## 14. Observational Tools: Inspect Bytes Before Deciding Encoding

Safe diagnosis starts with **reading bytes**, not overwriting files with a guessed encoding.

### 14.1. PowerShell + .NET: inspecting prefix bytes

On a file you are authorized to read:

```powershell
$path = 'C:\Example\sample.txt'  # Placeholder, not a real file.

if (Test-Path -LiteralPath $path -PathType Leaf) {
    $bytes = [IO.File]::ReadAllBytes($path)
    $take = [Math]::Min(32, $bytes.Length)

    if ($take -gt 0) {
        ($bytes[0..($take - 1)] |
            ForEach-Object { $_.ToString('X2') }) -join ' '
    }
}
```

This snippet is **read-only**, yet it loads **the entire file into RAM**, making it **unsuitable for huge files**. For multi-GB logs, use an authorized streaming/partial-read tool instead of `ReadAllBytes`.

It also does not auto-detect encodings: it merely prints hex bytes for you to cross-check BOMs, byte patterns, and format specs.

### 14.2. Checking encodings in memory without touching files

```powershell
$sample = 'Đà Nẵng'
$utf8 = [Text.Encoding]::UTF8.GetBytes($sample)

[pscustomobject]@{
    Text       = $sample
    ByteCount  = $utf8.Length
    Hex        = ($utf8 | ForEach-Object {
        $_.ToString('X2')
    }) -join ' '
    RoundTrip  = [Text.Encoding]::UTF8.GetString($utf8)
}
```

`RoundTrip` should match the original string. Still, testing a Unicode string in memory **proves nothing about the encoding of an external file**.

### 14.3. `Format-Hex` in PowerShell

PowerShell provides the corresponding cmdlet:

```powershell
$path = 'C:\Example\sample.txt'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Format-Hex -Path $path
}
```

`Format-Hex` helps inspect byte/hex representations; **parameters and behavior vary by version**, especially `-Encoding` options and how byte input is accepted. Never infer encoding solely from the decoded ASCII column shown beside the hex dump.

### 14.4. Unix/Linux/macOS: `od`, `xxd`, `file`, `iconv`

In environments with these utilities:

```bash
# View only leading bytes of an authorized readable file.
od -An -tx1 -N32 sample.txt

# xxd (if installed) displays bytes alongside a text column.
xxd -l 32 sample.txt

# file makes a guess about file type/encoding.
file -bi sample.txt
```

`od` and `xxd` inspect raw bytes; `file` **guesses** via magic bytes/heuristics and is not the final authority. Unix/macOS variants may differ in tool versions/flags; check help pages before using in portable scripts.

`iconv` can convert encodings when you **know the exact input encoding**. Example writing to stdout:

```bash
# Hypothetical example: valid ONLY if sample.txt is TRULY ISO-8859-1.
iconv -f ISO-8859-1 -t UTF-8 sample.txt
```

Never redirect output back over the source file. If `-f` is wrong, the converter may fail or produce text that is syntactically valid yet semantically corrupted; transcoding is not a reliable encoding-guessing tool.

## 15. Intentional Transcoding: Decode Properly, Then Re-Encode

**Proper conversion** consists of two explicit steps:

```text
  BYTES in source encoding
              |
      [Decode properly]
              |
              v
     Valid Unicode text
              |
      [Encode to target]
              |
              v
  BYTES in target encoding
```

You cannot change a file's encoding merely by **renaming `.txt` to `.utf8`** or naming it `utf8_data.csv`. Filenames do not re-encode contents.

### 15.1. Validate decoding in error-throwing mode instead of silently substituting `�`

Purely in-memory example:

```powershell
$valid = [byte[]](0x43, 0x33, 0x20, 0xC3, 0xA9)
$invalid = [byte[]](0x43, 0x33, 0x20, 0xE9)

$strictUtf8 = [Text.UTF8Encoding]::new($false, $true)

try {
    'VALID: ' + $strictUtf8.GetString($valid)
}
catch [Text.DecoderFallbackException] {
    'VALID sample unexpectedly invalid'
}

try {
    'INVALID: ' + $strictUtf8.GetString($invalid)
}
catch [Text.DecoderFallbackException] {
    'INVALID sample rejected as expected'
}
```

Bytes `C3 A9` form `é` in UTF-8, whereas a lone `E9` byte **is not a valid UTF-8 sequence**. With `throwOnInvalidBytes = true`, the decoder does not silently insert a replacement character.

**Note:** A byte sequence that is **valid UTF-8** could still be text produced in another encoding or random bytes. Strict UTF-8 rejects malformed input; it **does not prove origin or meaning**.

### 15.2. Example converting a legacy file to UTF-8 without BOM

**File-writing example; use only on a copy in an authorized test folder; do not execute before confirming the source encoding.**

```powershell
$source = 'C:\Example\input-legacy.txt'
$target = 'C:\Example\output-utf8.txt'

if (-not (Test-Path -LiteralPath $source -PathType Leaf)) {
    throw 'Source file does not exist'
}
if (Test-Path -LiteralPath $target) {
    throw 'Target already exists; refusing to overwrite'
}

# Choose 1252 ONLY if you know the source file is actually Windows-1252.
$sourceEncoding = [Text.Encoding]::GetEncoding(1252)
$destinationEncoding = [Text.UTF8Encoding]::new($false, $true)

$sourceBytes = [IO.File]::ReadAllBytes($source)
$decodedText = $sourceEncoding.GetString($sourceBytes)
$outputBytes = $destinationEncoding.GetBytes($decodedText)

[IO.File]::WriteAllBytes($target, $outputBytes)
```

This snippet intentionally **does not overwrite the source**, though it does not cover every production concern: symlink/race checks on the target path, file size limits, permissions, BOM/line endings, legacy encoder fallbacks, and output validation. For critical files or shared environments, use a workflow with backups, temp files, and atomic replacement.

### 15.3. Transcoding does not normalize line endings automatically

If the input uses `CRLF`, decoding Windows-1252 and encoding UTF-8 will **preserve CR/LF characters** in the text unless your code explicitly alters newlines. Likewise, transcoding does not perform NFC/NFD normalization automatically.

When documenting files, state three properties **separately**:

```text
Encoding:       UTF-8 without BOM
Newlines:       LF
Normalization:  NFC (if actually required by contract)
```

Do not assume NFC is mandatory for every format: some data must preserve exact code points and must not be normalized automatically.

### 15.4. Transcoding to legacy encodings risks unrepresentable characters

A UTF-8 file containing emojis, Vietnamese letters, or math symbols may be **unrepresentable** in Windows-1252. When encoding, libraries may fall back to `?` or throw an error.

Therefore, converting to a restricted encoding requires:

- Knowing whether the input character repertoire fits the target.
- Preferring **strict encoders** or counting unrepresentable characters.
- Keeping input and converted copies for verification.
- Choosing UTF-8 whenever the target system allows it, rather than losing characters to satisfy a legacy format.

### 15.5. You cannot reliably “reverse-transcode” after multiple error passes

If text was mis-decoded into `Ã©`, in some simple cases you can **infer** the original bytes and reverse it. Yet once `U+FFFD`, `?`, byte truncation, or multiple re-encoding passes occur, original data may already be gone.

**Never deploy a “fix Vietnamese” function that blindly bulk-replaces `Ã`, `Â`, `á»` strings on production data.** It can corrupt legitimately valid strings. Locate the original raw bytes and fix the actual decode/encode mismatch in the pipeline.

## 16. Designing Encoding Contracts for Scripts and Pipelines

Instead of leaving encodings to OS defaults, scripts should declare contracts for each input and output:

| Boundary | Example contract | How to verify |
| --- | --- | --- |
| Input CSV | UTF-8 without BOM, delimiter `,`, LF newlines | Inspect byte prefix, strict UTF-8 decode |
| Native stdin | UTF-8 bytes | Inspect actual bytes sent to target program |
| Native stdout | UTF-8 plain text, no ANSI colors | Capture raw bytes with an appropriate tool |
| Native stderr | UTF-8 diagnostics, no embedded secrets | Test error paths with Vietnamese text |
| Output JSON Lines | UTF-8, one JSON object per line | Parse with real consumer |
| Shell script source | UTF-8, LF newlines, shebang at byte 0 | Test runtime and hex prefix |
| PowerShell `.ps1` for PS5.1 | Explicit BOM/Unicode compatibility | Test PS5.1 and PS7 independently |

This contract reduces reliance on the **incidental locale of a developer's machine**.

### 16.1. Separate human-readable output from machine-readable output

A CLI may offer two modes:

- **Human-readable:** locale-dependent, colors, progress bars, column-aligned tables for terminals.
- **Machine-readable:** fixed formats like JSON/CSV, documented encoding, no colors, no diagnostics mixed into stdout.

For automation, prefer machine-readable output whenever supported by the application. Never parse colored terminal tables and icons as production data sources.

### 16.2. Do not mix two encodings in the same pipe

A pipeline:

```text
producer A (UTF-8)   ↘
                      merge → consumer (UTF-8)
producer B (CP1252)  ↗
```

can create a heterogeneous byte stream. **Normalize both sources before merging**, or use structured formats with explicit encoding fields. `2>&1` only merges stream directions; it does not turn legacy error messages into UTF-8.

### 16.3. Preserve raw bytes when that is the contract

For binary data such as `.zip` archives, images, protobufs, or compressed files, **do not decode to text and re-encode**. In Bash/Unix, native pipes and redirections generally preserve bytes; in PowerShell, account for **7.4 native stdout byte preservation** or use explicit byte-stream APIs.

Never do this:

```powershell
# ANTI-PATTERN: do not convert binary data into strings and save as text.
Get-Content -LiteralPath 'archive.zip' |
    Set-Content -LiteralPath 'copy.zip'
```

That is **not how to copy binary files**. To copy files, use byte-preserving file-copy APIs/tools and verify hashes; for binary streams, use dedicated binary paths.

### 16.4. Scripts must state supported shell versions

A script executed under:

```text
Bash + GNU coreutils
Windows PowerShell 5.1
PowerShell 7.3
PowerShell 7.4+
CMD
```

can encounter **5 different behaviors** at text/byte boundaries. Never simply write `shell` in runbooks when encoding depends on version. Document **OS, shell version, runtime, native application, input charset, and output contract**.

### 16.5. Choosing UTF-8 does not replace real verification

UTF-8 is a strong compatibility choice for cross-platform exchange, yet:

- Legacy applications may demand another code page.
- A BOM may be required or forbidden by the target format.
- Terminals may lack glyphs for all Unicode characters.
- Content can still be semantically wrong even if bytes are valid UTF-8.
- Unicode normalization and newlines may still matter separately.

Thus, the sound strategy is **declare, configure, and test**—not merely saying “use UTF-8” and stopping there.

## 17. Filenames, Command-Line Arguments, and Environment Variables Are Affected Too

Encoding does not apply solely to file contents. **Filenames, arguments, environment variables, and error messages** are also passed through respective APIs.

### 17.1. Windows and Unix handle filenames differently

On Windows, many modern file APIs provide **wide-character** variants for Unicode filenames. On Unix, filenames at the filesystem API layer are **byte strings** (excluding forbidden characters such as NUL and `/`), and programs interpret those bytes per locale/encoding conventions.

Consequence: a Vietnamese filename may display nicely in an editor yet fail in a legacy tool calling a code-page-bound API. That does not necessarily indicate the **file contents** have the wrong encoding.

### 17.2. Quoting does not fix encoding

In Bash:

```bash
# EXAMPLE when the file actually exists with that exact name:
printf '%s\n' 'Đà Nẵng.txt'
```

Single quotes preserve spaces and shell metacharacters during **invocation**, yet **do not convert bytes from a legacy encoding to UTF-8**.

In PowerShell:

```powershell
$name = 'Đà Nẵng.txt'
$name
```

PowerShell holds the value as Unicode text in the session; when invoking a **native executable**, conversion to argv/console depends on runtime/OS/native program. Do not assume quoting solves legacy code page issues.

### 17.3. Unicode normalization and visually identical filenames

Two filenames can look identical while containing different code points. Filesystems differ in how they store, compare, and normalize filenames. Therefore:

- Never construct bulk delete/rename commands by visually matching glyphs.
- Inspect exact paths, code points, and actual directory listings.
- Document normalization requirements when designing pipelines.

Do not mass-normalize workspace filenames: doing so can break resource identifiers, links, and paths referenced by other systems.

### 17.4. Display width does not equal byte or string length

Terminal tables can misalign when containing combining marks, emojis, and East Asian characters with varying display widths. A function checking `string.Length` in .NET returns **UTF-16 code units**, not terminal screen columns.

This is a **rendering/wcwidth/grapheme cluster** issue, not a broken UTF-8 encoding. For machine-readable output, avoid screen-width column alignment as an interchange format.

## 18. Diagnostic Table and Fault-Isolation Workflow

| Symptom | Possible cause | Low-impact check |
| --- | --- | --- |
| `Tiếng Việt` turns into `Tiáº¿ng Viá»‡t` | UTF-8 bytes decoded with a legacy code page | Read raw hex; identify reader encoding |
| `Ã©` appears instead of `é` | Bytes `C3 A9` decoded as Windows-1252 | Compare raw bytes `C3 A9` with decoder output |
| Many `�` appear | Data invalid for decoder, or replacement was saved | Inspect original file; test strict decode on a copy |
| Text renders as boxes | Font missing glyphs or renderer bug | Check code points and font before altering bytes |
| `ï»¿` at start of file | UTF-8 BOM read as legacy text | Check `EF BB BF` prefix |
| First column header fails to match `"name"` | `U+FEFF` retained in header | Check BOM/Unicode code points |
| Interleaved NUL bytes | Possibly UTF-16LE/BE | Check prefix, BOM, and byte patterns |
| PowerShell 5.1 `>` yields 2 bytes/char | `Out-File` defaults to UTF-16LE | Check `FF FE` BOM; specify explicit encoding |
| `Set-Content` in PS5.1 drops Vietnamese accents | ANSI legacy code page cannot represent characters | Inspect chosen encoding and source bytes |
| `-Encoding UTF8` adds BOM on PS5.1, omits on PS7 | Version-specific difference | Check `$PSVersionTable` and hex prefix |
| `native.exe > file` yields different bytes in PS7.3 vs 7.4 | Native redirection byte preservation added in 7.4 | Check PS version and actual output bytes |
| `2>&1` alters data compared to unmerged run | Merged native stderr/stdout may pass through text layer | Inspect streams separately; avoid merging for raw binary |
| PowerShell sends corrupted Vietnamese to native filter | Native stdin encoding mismatch (e.g., `$OutputEncoding`) | Inspect version, encoding, and filter input contract |
| Native tool works directly, breaks in pipe | TTY vs. pipe causes app or shell to pick different output | Compare raw bytes in both cases |
| `chcp 65001` still shows mojibake | App picks legacy encoding or file is not UTF-8 | Inspect app and file encoding, not just console CP |
| `locale charmap` is UTF-8, yet app prints legacy | App ignores locale or uses its own flag | Check app docs; capture raw stdout |
| Bash `sort` orders differ by locale | Collation difference, not necessarily encoding | Check `LC_COLLATE`; don't alter files unnecessarily |
| UTF-8 file on Unix shows `^M` | CRLF newlines | Check `0D 0A` bytes; keep encoding if valid |
| Bash script with shebang fails when BOM present | BOM precedes `#!` | Inspect first 3 bytes; test copy without BOM |
| File copied via `Get-Content`/`Set-Content` is corrupt | Binary data processed as text | Use byte-preserving copy; compare hashes |
| Editor reads fine, exported log is garbled | Log writer or shell redirection uses different encoding | Read raw source and raw log; compare boundaries |
| Visually identical names have different hashes | Unicode NFC/NFD or homoglyphs | Compare code points/bytes; avoid blind mass normalization |
| Terminal table columns misalign | Display width/glyphs/combining marks | Use structured formats for machine exchange |
| File opens fine, yet “Save as UTF-8” stays garbled | Text was mis-decoded before saving | Return to original raw bytes; fix source decoder |

### 18.1. Seven-step diagnostic workflow

1. **Isolate the failure point.** Is data already wrong in the source file, after decoding, after a pipe, or only during terminal rendering?
2. **Preserve raw evidence.** Do not modify the source file; take a copy or read an authorized leading byte sample.
3. **Identify the environment.** OS, Bash/CMD/PowerShell version, terminal/console host, locale, code page, and native tool.
4. **Verify the source format.** UTF-8/legacy/UTF-16 contract, BOM, newlines, protocol charset, or possibility of mixed encodings.
5. **Trace conversion directions.** Which decoder does the reader use? Which encoder does the writer use? Does the shell transcode on pipe/redirection?
6. **Fix the exact boundary.** Declare encoding at source/target, or convert on a controlled copy; never reflexively alter system-wide settings.
7. **Verify empirically.** Compare bytes, round-trips, Vietnamese diacritics, emojis (if in supported repertoire), exit codes, real consumers, and rollback plans.

### 18.2. When to fix the terminal vs. when to fix the program

| Investigation finding | Where to fix |
| --- | --- |
| Source bytes and decoded Unicode are right; only font fails to draw | Font/terminal rendering |
| File is UTF-8; reader uses Windows-1252 | Reader: select UTF-8 explicitly |
| Writer emits CP1252; consumer requires UTF-8 | Writer or explicit conversion boundary with contract |
| PowerShell 5.1 redirects as UTF-16LE; consumer needs UTF-8 | Choose explicit file writer/encoding; do not rely on default `>` |
| Need raw binary preservation, yet pipeline treats data as strings | Byte-preserving API/pipeline and verified shell version |
| Data corrupted at creation due to encoder fallback | Fix producer/protocol; changing fonts cannot recover it |
| Text is valid, yet sort order is unexpected | Locale collation / comparator |
| Bytes are valid, yet script has CRLF/BOM breaking shebang | Source script newlines/BOM |

### 18.3. In-memory only practice snippet

In a PowerShell console with .NET:

```powershell
$samples = @('ABC', 'Đà Nẵng', 'é', '😀')
$utf8 = [Text.UTF8Encoding]::new($false, $true)

foreach ($sample in $samples) {
    $bytes = $utf8.GetBytes($sample)
    $roundTrip = $utf8.GetString($bytes)

    [pscustomobject]@{
        Text       = $sample
        UTF8Bytes  = $bytes.Length
        Hex        = ($bytes | ForEach-Object {
            $_.ToString('X2')
        }) -join ' '
        EqualAfter = ($sample -ceq $roundTrip)
    }
}
```

This snippet uses only **in-memory strings/bytes in RAM**, without reading/writing files or changing console code pages. Note that UTF-8 byte counts differ from UTF-16 code unit counts and display widths. When copying examples from an environment already exhibiting mojibake, **confirm the original Unicode literals were preserved by your editor** before interpreting results.

## 19. Practice Exercises with Solutions

### Exercise 1 — Must all three encodings match?

**Question:** Must a UTF-8 file, the program reading it, and the terminal displaying it all “use UTF-8”?

**Answer:** Not strictly required technically. A program can **decode UTF-8 from the file** into Unicode text, then **encode** into another encoding agreed upon with the terminal or pipe. Problems arise when **the writer and reader at the same boundary disagree**. For maintainability, modern text-exchange boundaries typically standardize on UTF-8 when tools support it.

### Exercise 2 — Why can `é` turn into `Ã©`?

**Answer:** UTF-8 encodes `é` as bytes `C3 A9`. If a decoder interprets those two bytes as Windows-1252, it produces `Ã` and `©`. That is a **charset decoding mismatch**, not an alternate Unicode spelling of `é`.

### Exercise 3 — What is a lone `E9` byte under UTF-8?

**Answer:** A lone `E9` byte **is not a valid UTF-8 sequence**. It can represent `é` in Windows-1252; a UTF-8 decoder with replacement fallback may emit `�`, while a strict decoder throws an error. Always confirm source encoding before reading.

### Exercise 4 — What are the UTF-8 BOM bytes?

**Answer:**

```text
EF BB BF
```

A BOM is optional in UTF-8. If unhandled by a reader, it can prepend `U+FEFF` to the first header or render as `ï»¿` when mis-decoded under a legacy code page.

### Exercise 5 — Can UTF-16LE easily be mistaken for binary?

**Answer:** Yes. The string `AB` in BOM-less UTF-16LE is typically `41 00 42 00`. A program implicitly assuming ASCII/UTF-8 sees interleaved NUL bytes and may report binary data. Inspect BOM, format, and bytes before assuming file corruption.

### Exercise 6 — Distinguishing font bugs from mojibake

One terminal displays a box instead of an emoji; another renders the emoji properly, and a byte dump confirms both received the exact same valid UTF-8 sequence.

**Answer:** The likely culprit is **font/glyph/rendering**, not file encoding. Mojibake typically turns text into **different** letters/symbols via a wrong decoder. Check code points and fonts instead of reflexively transcoding the file.

### Exercise 7 — Does `chcp 65001` convert legacy files to UTF-8?

**Answer:** No. It changes the active console code page in applicable Windows environments. It **does not read and rewrite files**, fix every native application, or guarantee font glyph coverage. Converting a file requires knowing the source encoding and running a dedicated conversion.

### Exercise 8 — Inspecting the current code page without changing it

In CMD:

```bat
chcp
```

In an appropriate PowerShell console:

```powershell
[Console]::OutputEncoding.CodePage
```

**Answer:** These commands are **read-only**. They do not prove a native app uses that code page for file output, nor do they describe the encoding of files on disk.

### Exercise 9 — Does a Unix pipe auto-convert CP1252 bytes to UTF-8?

```bash
producer | consumer
```

**Answer:** No. A native Unix pipe carries **bytes**, carries no default encoding field, and performs no automatic transcoding. If `producer` emits CP1252 while `consumer` decodes UTF-8, the bug lies in the **contract between the two programs**.

### Exercise 10 — What does `locale charmap` tell you?

**Answer:** It typically displays the charset name selected by the active locale, such as UTF-8. It **does not force every program to comply**, detect file encodings, or alter bytes inside pipes.

### Exercise 11 — `Out-File` and `Set-Content` in PowerShell 5.1

**Question:** Why can two cmdlets writing the same Unicode string create two files with different bytes?

**Answer:** In Windows PowerShell 5.1, `Out-File`/`>` defaults to UTF-16LE with BOM, whereas `Set-Content` creating a new file defaults to the Windows ANSI legacy code page. Use explicit encoding parameters suited to the runtime, verify BOMs, and avoid overwriting real files during tests.

### Exercise 12 — Does `-Encoding UTF8` always produce the same BOM?

**Answer:** No. Across many Windows PowerShell 5.1 cmdlets, `-Encoding UTF8` produces UTF-8 **with BOM**; in PowerShell 7+ it typically produces UTF-8 **without BOM**. When a target format requires byte-exactness, pick explicit APIs/options and documented PowerShell versions.

### Exercise 13 — What is `$OutputEncoding` used for?

**Answer:** It typically controls the encoding PowerShell uses when **sending text to native programs' stdin**. It is not the variable governing file encoding for `Out-File` or `Set-Content`. Its defaults can also differ between PS5.1 and PS7+.

### Exercise 14 — What changed in PowerShell 7.4?

**Answer:** For applicable **native command stdout → file redirection** and **native stdout → native stdin** paths, PowerShell 7.4+ supports **preserving the raw byte stream**. However, passing data through text-processing cmdlets or merging stderr into stdout may still trigger conversion, so never claim every 7.4 pipeline is universally byte-exact.

### Exercise 15 — Does CRLF in a Unicode file mean invalid UTF-8?

**Answer:** No. CRLF is a **line-ending** convention, not proof of wrong encoding. In UTF-8, CRLF is `0D 0A` and LF is `0A`. If a Unix script fails its shebang due to CR or BOM, fix the **newline or BOM** specifically instead of switching to a legacy encoding.

### Exercise 16 — Testing strict UTF-8 in memory

**Task:** Show how to verify that byte sequence `C3 A9` decodes cleanly as UTF-8 while a lone `E9` raises an error.

**Suggested answer:**

```powershell
$utf8 = [Text.UTF8Encoding]::new($false, $true)

$utf8.GetString([byte[]](0xC3, 0xA9))

try {
    $utf8.GetString([byte[]](0xE9))
}
catch [Text.DecoderFallbackException] {
    'Invalid under strict UTF-8'
}
```

No files written. Strict validation catches malformed byte streams, yet **cannot prove that any valid UTF-8 byte sequence carries semantically right text**.

### Exercise 17 — Why not use `Get-Content` to copy a `.zip` file?

**Answer:** Text-mode `Get-Content`/`Set-Content` can decode bytes into strings, alter newlines, add encoding/BOM bytes, or corrupt binary payloads. Always use a **byte-preserving** copy and verify hashes; while PowerShell 7.4 preserves bytes in specific native redirection cases, that does not apply across all cmdlets.

### Exercise 18 — Does transcoding repair text that was mis-decoded?

A program reads a UTF-8 file as Windows-1252, obtains `Ã©`, and writes that text back out as UTF-8.

**Answer:** The new file contains valid UTF-8 bytes **yet still holds `Ã©`**, never automatically reverting to `é`. Recovery requires returning to the original source bytes (if preserved) and decoding as UTF-8 before encoding to the target.

### Exercise 19 — Is Unicode normalization the same as encoding conversion?

**Answer:** No. `é` can be `U+00E9` or `U+0065 U+0301`; normalization converts between equivalent Unicode forms per defined rules. Encoding conversion maps a sequence of code points to bytes in UTF-8, UTF-16, or a legacy code page. Document them as **two separate operations** in data contracts.

### Exercise 20 — Designing a workflow to fix garbled Vietnamese logs

**Scenario:** A tool prints Vietnamese properly in Windows Terminal, yet when launched from PowerShell 5.1 with stdout saved via `>`, the resulting log opens garbled on Linux.

**Suggested workflow:**

1. **Preserve the original log and verify runtime**: check `$PSVersionTable`, terminal/console host, and native app version.
2. **Read raw bytes** of the redirected file; look for BOMs (`FF FE`, `EF BB BF`) or characteristic byte sequences.
3. Determine which bytes the native app emits on stdout, where PowerShell decoded/re-encoded them, and whether stderr was merged.
4. Confirm whether the Linux consumer expects UTF-8 with or without BOM, which newlines, and which log format.
5. Choose an **explicit UTF-8 write path** or byte-preserving approach for the supported runtime; never assume PS5.1 `>` emits UTF-8.
6. Test on a **copy or new log**, verifying Vietnamese text, bytes, BOM, and the Linux parser—without reflexively altering machine-wide settings.
7. Lock down the encoding contract in scripts/runbooks and test on **all target runtimes**.

The goal is not memorizing a `chcp` trick or a single conversion command, but locating and fixing the **exact boundary where encodings disagree**.

## 20. Takeaways

- **Files, programs, terminals, and pipes can use different encodings.** Encoding is not automatically transmitted across kernel pipes; byte writers and readers must share a contract.
- **Unicode code points differ from bytes and glyphs.** UTF-8 for `é` is `C3 A9`, UTF-16LE is `E9 00`; fonts govern drawing, not underlying bytes.
- **Mojibake differs from replacement characters.** `Ã©` suggests a wrong legacy code page decode; `�` typically indicates a decode error/fallback. Once original bytes are replaced and overwritten, recovery may be impossible.
- **UTF-8 BOM is optional; UTF-16 has endianness; BOM-less does not prove encoding.** Rely on data contracts, BOM/hex inspection, and controlled tests—not file extensions.
- **Bash/native Unix pipes primarily transfer bytes**, while locales such as `LC_CTYPE` only affect programs that consult them for text interpretation; `LC_COLLATE` governs sorting and does not transcode files.
- **Windows has console input/output code pages and legacy ANSI/OEM code pages.** `chcp 65001` does not transcode files or force all native applications to use UTF-8.
- **Windows PowerShell 5.1 has cmdlet-dependent encoding defaults; PowerShell 7+ generally prefers UTF-8 without BOM.** Even `-Encoding UTF8` does not guarantee identical BOM behavior across versions.
- **`$OutputEncoding` governs native input; PowerShell 7.4+ preserves native stdout bytes across certain redirection/pipeline paths.** Do not assume identical behavior for PowerShell cmdlets, merged stderr, or older versions.
- **Newlines (CRLF/LF), BOMs, terminal escape codes, Unicode normalization, and fonts** can all make text look wrong, yet require separate diagnosis.
- **Proper transcoding decodes with source encoding, then encodes with target encoding.** Keep raw originals, validate strictly where appropriate, test on copies, and never overwrite just to “see if it fixes it”.
- **Publish encoding contracts covering files/stdin/stdout/stderr, shell versions, and consumers.** When byte-exactness is needed, avoid text conversion steps and verify bytes/hashes in the real execution environment.

## References

These resources help verify **PowerShell version-specific defaults**:

- [Microsoft Learn — about_Character_Encoding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding): default encoding tables for Windows PowerShell 5.1 and modern PowerShell, `$OutputEncoding`, BOM, and `-Encoding`.
- [Microsoft Learn — about_Redirection](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection): streams, redirection operators, and raw native stdout byte preservation starting in PowerShell 7.4.
- [Microsoft Learn — about_Pipelines](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipelines): pipeline objects and native byte stream paths.
- [Microsoft Learn — Understanding file encoding in VS Code and PowerShell](https://learn.microsoft.com/en-us/powershell/scripting/dev-cross-plat/vscode/understanding-file-encoding): source encoding, BOM considerations, and Windows PowerShell 5.1 compatibility.

**Note:** PowerShell documentation spans multiple versions; do not apply 5.1 defaults to 7.4+ or vice versa. On real systems, prioritize version-specific docs, observed raw bytes, and consumer contracts.
