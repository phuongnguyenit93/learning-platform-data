# Diagnosing Encoding, Line-Ending, or Quoting Errors

A Bash script runs on Linux, but after being checked out on Windows and mounted back into a container it fails with `/usr/bin/env: 'bash\r': No such file or directory`. A Vietnamese CSV file opens normally in an editor, yet PowerShell prints `Tiáº¿ng Viá»‡t`. A path argument `"Báo cáo Q4.csv"` works when run manually, yet gets split into two arguments in CI. These three errors look like "the shell is broken", yet they have three distinct root causes: **line-ending bytes**, **misdecoded byte sequences**, and **data interpreted as syntax by a parser**.

You should not try to fix such errors blindly by adding more quotes, calling `chcp 65001`, running `dos2unix` over an entire directory, or converting every file to UTF-8. Before knowing at which layer the data changed, a fix can destroy bytes, hide the root cause, or break another program.

This lesson belongs to the **Troubleshooting** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. It applies knowledge of shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, exit codes, scripts, and differences among Bash, POSIX `sh`, PowerShell, and CMD to build a workflow to classify, reproduce, measure, and fix **encoding, line-ending, or quoting errors** across Linux, Windows, macOS, SSH, CI, and containers.

> **Safety scope:** the diagnostic commands in this lesson only read or operate on test data you own, unless explicitly noted as a conversion step writing a new file. Do not batch-convert encodings, do not run `sed -i` on production files, do not change system-wide code page/locale settings, and do not enable logging of argv/environment containing secrets. Before converting any original file, ensure you have a backup and understand the required format/encoding.

## 1. Separate six layers instead of calling everything a "character error"

```mermaid
flowchart TD
    A["File / stdin bytes"] --> B["Decoder: bytes → text"]
    B --> C["Shell parser: quoting / expansion"]
    C --> D["argv, environment, and process API"]
    D --> E["Native tool / application"]
    E --> F["Encoder: stdout, stderr, file"]
    F --> G["Terminal/editor/consumer decodes and displays"]
```

Errors can be grouped into distinct categories:

| Layer | Common symptoms | Evidence to capture |
| --- | --- | --- |
| **File bytes** | BOM, CRLF, `00` bytes, malformed file format. | Small hex dump, checksum, byte length. |
| **Decoding** | `�`, mojibake, invalid UTF-8 error. | Source/decoder encoding, strict decode check. |
| **Shell parsing** | Unclosed quote, variable expanded unexpectedly, too many arguments. | Actual shell, script bytes, minimal repro case. |
| **Process invocation** | Empty arguments dropped, paths with spaces split, Windows quoting differs from POSIX. | Child process safely recording received argv. |
| **Serialization/output** | CSV/JSON gets extra BOM, newlines, or re-encoding. | Output file bytes, exit code, consumer contract. |
| **Display** | Characters look wrong in terminal while underlying bytes are correct. | Re-read file with an independent decoder, check font/code page. |

**Core principle:** text looking right on screen does not prove the bytes are right; right bytes do not prove the shell passed the right argv; right argv does not prove the target program interpreted the option or file format properly.

## 2. Before fixing, capture a reproducible sample

Collect at minimum:

1. Where the failing file or string originated: Git checkout, upload, Windows file, log, SSH, pipe, or clipboard?
2. Which shell/interpreter runs it: Bash, POSIX `sh`, PowerShell 5.1/7+, CMD, Python, or a native tool?
3. How it is actually invoked: directly, via `sh -c`, `bash -c`, `pwsh -Command`, `cmd /c`, SSH, or a scheduler?
4. OS, shell version, working directory, locale/code page.
5. **Exact verbatim symptom and exit code**, not just a terminal screenshot.
6. The surrounding three characters/bytes at the failure site, including BOM, `0D`, `0A`, `00` when relevant.
7. The path the text took through intermediate decoders/encoders.
8. A small input **containing no secrets** that reproduces the error.

When reporting, include **the environment factors that matter**, without dumping full `env`, `$env:*`, argv, or files containing tokens.

## 3. Three concepts you must distinguish: character, code point, and byte

Unicode defines characters/code points and associated rules; UTF-8 and UTF-16 are **ways to encode** them into bytes.

Vietnamese example:

```text
Text:             Tiếng Việt
UTF-8:            a byte sequence longer than the number of visible characters
UTF-16LE:         a different byte sequence, where common letters often take 2 bytes/code unit
```

The count of *visible characters*, Unicode code points, UTF-16 code units, and bytes **need not be equal**. Tone marks can live in a precomposed accented code point or as a base letter + combining mark.

### 3.1. What is mojibake?

*Mojibake* is garbled text caused by **reading valid bytes with the wrong encoding**, or by text having been mis-transcoded at some intermediate step.

A familiar example:

```text
Expected: Tiếng Việt
Observed: Tiáº¿ng Viá»‡t
```

The exact garbled form depends on code pages, decoders, and the number of conversion passes. You cannot conclude solely from one rendered string that the source was definitely Windows-1252 or ISO-8859-1.

### 3.2. The replacement character `�`

The mark `�` (U+FFFD) can indicate that a decoder encountered an invalid byte sequence and chose to substitute it. **Once replaced by U+FFFD, the original bytes may be lost** if you no longer have the source file or stream.

Do not try to "fix" a string that already underwent character replacement by running blind string replacements. Go back to the **original source bytes** if available.

### 3.3. Font differs from encoding

If an editor and byte inspector verify that the Unicode data is valid yet the terminal renders squares/tofu, the font may lack glyphs or the terminal renderer may lack support. Adjusting the terminal/font can resolve the **display layer**, whereas changing the file's encoding corrupts the data.

## 4. Common encodings

| Encoding | Characteristics | Common misconceptions |
| --- | --- | --- |
| UTF-8 | Variable-length, ASCII-compatible for ASCII characters. | Not every file without a BOM is UTF-8. |
| UTF-8 with BOM | Typically starts with `EF BB BF`. | A BOM can break a Unix shebang and protocol headers. |
| UTF-16LE | Often uses 2 bytes/code unit for the BMP; may have BOM `FF FE`. | Contains many `00` bytes; incompatible with many Unix text tools. |
| UTF-16BE | Reverse byte order from LE; BOM may be `FE FF`. | Wrong endianness produces garbage text. |
| Windows legacy code pages | CP1252, CP1258, and many other code pages. | System/locale-dependent; do not blindly apply a UTF-8 decoder. |
| OEM console code pages | Rules for Windows console/legacy apps. | Not identical to the ANSI code page or PowerShell file encoding. |
| ASCII | Basic 7-bit encoding. | Cannot directly represent many Vietnamese letters. |
| Binary | Bytes are not necessarily text. | Must not be auto-transcoded like a text file. |

**A BOM is a strong signal when present**, but the absence of a BOM does not specify the encoding. Purely ASCII content can look identical across many encodings.

## 5. Use hex to inspect bytes instead of guessing by eye

Important control characters:

```text
LF       0A
CR       0D
CRLF     0D 0A
NUL      00
TAB      09
UTF-8 BOM EF BB BF
UTF-16LE BOM FF FE
UTF-16BE BOM FE FF
```

When reporting an error, a short hex dump of the first few dozen bytes and around the broken offset usually helps far more than a screenshot.

### 5.1. Linux/macOS: inspect bytes with `od`

In a Unix-like environment with `od`:

```sh
# Read only up to the first 64 bytes of a file you own.
od -An -tx1 -N 64 -- "./sample.txt"
```

`--` is supported by many `od` builds, **not every implementation**. If BSD/macOS or BusyBox reports an invalid option, use a path starting with `./` and check `od`'s help on that system:

```sh
od -An -tx1 -N 64 ./sample.txt
```

### 5.2. `xxd`, `hexdump`, and `file` are environment-dependent tools

```sh
# If these utilities are available:
xxd -l 64 ./sample.txt
file ./sample.txt
```

`xxd` may not be installed. `file` **guesses** type/encoding from signatures and heuristics, not as absolute proof.

### 5.3. PowerShell 7: inspect a file as bytes

```powershell
# Read only the specified file without modifying contents.
$path = './sample.txt'
$bytes = [System.IO.File]::ReadAllBytes(
    (Resolve-Path -LiteralPath $path -ErrorAction Stop).ProviderPath
)
$prefix = $bytes | Select-Object -First 64
($prefix | ForEach-Object { $_.ToString('X2') }) -join ' '
```

This **reads raw bytes** via .NET rather than going through `Get-Content`'s text decoder. For very large files, `ReadAllBytes` loads the entire file into memory; in production, use a `FileStream` reading a **bounded count**.

### 5.4. `Format-Hex` and compatibility

On many PowerShell versions:

```powershell
Format-Hex -Path './sample.txt'
```

This command can display bytes, though its parameters/behavior and output volume vary by version. When you need to inspect exactly the first 64 bytes, use a bounded `FileStream` or appropriate byte API instead of dumping an entire file that might contain secrets.

## 6. Distinguish a BOM from valid leading bytes

A standard Unix script with a shebang starts with:

```text
23 21
 #  !
```

A UTF-8 BOM script starts with:

```text
EF BB BF 23 21
         #  !
```

In many Unix kernel/shebang implementations, `#!` must appear **in the very first two bytes**. A BOM prevents the kernel from recognizing the shebang as expected.

### 6.1. Why were BOMs in PowerShell files historically common?

Windows PowerShell 5.1 differs from PowerShell 7 in how it detects source file encoding when no BOM is present. Script files containing non-ASCII Unicode used to be saved with a UTF-8 BOM so the legacy engine would read them properly.

PowerShell 7+ generally defaults to UTF-8 without BOM for many text operations. A `.ps1` file aiming both for a Unix shebang and legacy PowerShell 5.1 can run into **conflicting encoding requirements**; you need to pick a baseline/runtime or use a separate build format.

### 6.2. BOM at the start of CSV/JSON

A consumer reading a CSV file might treat the BOM as metadata or accidentally include U+FEFF inside the first column header name; JSON/protocols have their own rules. Do not strip BOMs in bulk without knowing the consumer contract.

## 7. CR, LF, CRLF, and inspecting them in hex

A line of text:

```text
name=value
```

can have terminators:

```text
Unix style:    6E 61 6D 65 3D 76 61 6C 75 65 0A
Windows style: 6E 61 6D 65 3D 76 61 6C 75 65 0D 0A
Legacy CR:     6E 61 6D 65 3D 76 61 6C 75 65 0D
```

Many editors display all three identically. Shells, interpreters, parsers, and protocols can handle them differently.

### 7.1. Text line endings are not "ordinary printable characters"

CR typically moves the cursor back to the start of the line in terminal semantics, while LF advances to the next line. Strings with standalone CRs can make output **appear overwritten**, especially in progress updates.

Do not assume a file is corrupt merely because terminal output contains CR; progress-bar programs can intentionally emit `\r`.

### 7.2. Trailing newline at end of file

A text file may end with `0A`, `0D 0A`, or no trailing newline. This affects `read`, CSV line readers, diff/Git warnings, and shell scripts.

POSIX shell example reading a file whose last line has no newline:

```sh
# Example line-reading pattern: preserves the last line when EOF arrives mid-line.
while IFS= read -r line || [ -n "$line" ]; do
    printf 'line=%s\n' "$line"
done < ./sample.txt
```

This pattern is for valid text files; NUL bytes or special record formats require different handling.

## 8. `/usr/bin/env: 'bash\r'` or `bad interpreter` errors

A script has the line:

```sh
#!/usr/bin/env bash
```

but the file is saved with CRLF. The bytes at the end of the shebang line are:

```text
... 62 61 73 68 0D 0A
             b  a  s  h CR LF
```

On many Linux systems, the kernel passes `bash\r` as the interpreter name argument to `/usr/bin/env`, producing an error such as:

```text
/usr/bin/env: 'bash\r': No such file or directory
```

### 8.1. Diagnose in the right sequence

1. Inspect the **first line's bytes** in hex, not just characters in an editor.
2. Verify whether a BOM precedes `#!`.
3. Check that the actual interpreter path exists on the OS/container.
4. Verify the file has execute permission if invoked as `./script.sh`.
5. Distinguish `./script.sh` from `bash script.sh`: the latter selects Bash explicitly and **does not use the shebang to select the interpreter**.
6. Once the root cause is confirmed, convert the text script file to LF per repository policy.

### 8.2. `bash script.sh` may run even when `./script.sh` fails

This is useful diagnostic evidence: invoking Bash directly reads the file contents and ignores the `#!` line as Bash comment syntax, so an error purely inside **shebang interpreter lookup** might not trigger.

However, **CRLF on other lines can still break shell syntax**, because Bash does not automatically strip every `\r` the way a text editor does. Do not conclude a file is safe just because `bash script.sh` runs partially.

### 8.3. Do not fix with `chmod 777`

If the error is `bash\r`, granting broader permissions does not change the bytes. You must fix **line endings**, not grant root privileges or disable security controls.

## 9. CRLF can corrupt Bash/POSIX shell commands

In POSIX-like shells, CR can be an actual token character if not stripped by an interpreter. Therefore:

```text
echo ok<CR><LF>
```

is not strictly equivalent to `echo ok<LF>` across all parsers.

Symptoms:

- `$'\r': command not found` in Bash.
- `syntax error near unexpected token` at a location that looks normal.
- Variables containing `\r`, causing comparisons to fail.
- Filenames ending with `\r`, making `open()` report non-existent file.
- Here-document terminator failing to match.

### 9.1. `cat -v` has limitations

```sh
# If the utility is available:
cat -v ./sample.sh
```

Some tools display CR as `^M`, but `cat -v` is not a Unicode/encoding validator; it can make non-ASCII look garbled. **Hex bytes and parser tests** pinpoint CR locations reliably.

### 9.2. Here-documents and CRLF

The shell requires the closing delimiter to match its rules exactly. A trailing `\r`, space, or extra tab on the delimiter line can make the shell read until EOF and report an unterminated here-document.

```sh
cat <<'END'
Line of data without expanding $HOME
END
```

In this example, the closing `END` must match the exact token expected by the parser. Do not leave trailing spaces on the closing line. `<<'END'` **prevents variable/command substitution expansion in the body**, though it does not "scrub" CR or fix delimiter bytes.

## 10. CRLF is not always an error

- Many Windows tools use CRLF by convention.
- HTTP/SMTP have specific protocol requirements for CRLF.
- A legacy CSV file may require CRLF.
- A Unix script with a shebang should generally use LF.
- A binary protocol may contain `0D 0A` as data bytes.

**Do not run `dos2unix` across an entire repository** without knowing file types. Converting newlines in data/protocol files or binaries can invalidate checksums or corrupt files.

### 10.1. Define policy per file type

For example, a repository might choose:

```text
*.sh       UTF-8 no BOM + LF
*.ps1      UTF-8 no BOM + LF when PowerShell 7+ is the baseline
*.cmd      per tested encoding/newline for Windows CLI
*.csv      per consumer contract
*.bin      byte preserving
```

These rules should be expressed via `.gitattributes`, editor configuration, linting, and CI when required by the organization; **do not unilaterally modify repository policy** outside your authorized scope.

## 11. PowerShell: `Get-Content` has already decoded the data

```powershell
Get-Content -LiteralPath './sample.txt'
```

This command normally returns **line-by-line string objects** after the file bytes have passed through a decoder. At that point you are no longer looking at raw bytes; newline separators may have been stripped from the strings.

```powershell
Get-Content -LiteralPath './sample.txt' -Raw -Encoding UTF8
```

`-Raw` returns the content as a single string (preserving text newlines per behavior), yet it still **decodes using an encoding**. If the file uses a different encoding, reading `-Raw` can still produce mojibake.

### 11.1. PowerShell 7 and Windows PowerShell 5.1 differ in defaults

- PowerShell 7+ generally uses UTF-8 without BOM for many file text operations.
- Windows PowerShell 5.1 has differing defaults among `Out-File`, `>` redirection, `Set-Content`, `Add-Content`, and other cmdlets.
- `-Encoding UTF8` when **writing** in Windows PowerShell 5.1 can emit a BOM, whereas PowerShell 7 offers BOM-less options.
- `-AsByteStream` on many cmdlets exists in PowerShell 7, not with the same default syntax in 5.1.

Do not apply blanket advice like "add `-Encoding UTF8` everywhere" without knowing the engine/version and file contract.

### 11.2. `Out-File` vs `Set-Content` vs redirection

In Windows PowerShell 5.1, `>` commonly writes UTF-16LE due to `Out-File` semantics; PowerShell 7 has different defaults. PowerShell 7.4+ also introduced changes around redirecting native stdout to preserve bytes in supported scenarios.

Therefore **a command like `native-tool > output.bin` cannot be assumed byte-preserving across all PowerShell versions**.

## 12. PowerShell: read/write text with explicit encoding

When the source **has been verified** as UTF-8, you can use a strict decoder so corrupt bytes are not silently replaced:

```powershell
$path = (Resolve-Path -LiteralPath './sample.txt' -ErrorAction Stop).ProviderPath
$bytes = [System.IO.File]::ReadAllBytes($path)
$utf8Strict = [System.Text.UTF8Encoding]::new($false, $true)

try {
    $text = $utf8Strict.GetString($bytes)
    "Valid UTF-8; decoded UTF-16 code units: $($text.Length)"
}
catch [System.Text.DecoderFallbackException] {
    "Invalid UTF-8 input; inspect source bytes before converting."
}
```

This example **only reads** the file and does not log its contents.

### 12.1. Strict UTF-8 does not prove file format

An ASCII-only file or binary file whose bytes happen to be valid can decode under UTF-8 without error. Strict decoding only proves **valid byte sequences**, not that the data is valid JSON/CSV/source text.

### 12.2. BOM after decoding

A UTF-8 BOM can show up as U+FEFF if you decode raw bytes directly with `UTF8Encoding` as above; higher-level text-reading APIs may apply their own BOM handling. Do not compare strings without checking leading bytes.

### 12.3. Example creating new output (without overwriting source)

After confirming the source is valid, a test workflow can write a **new destination file** using an explicit .NET encoding inside a directory you own:

```powershell
# Use only in your test workspace; do not run by default.
# $dest = Join-Path $HOME 'utf8-demo-output.txt'
# $utf8NoBom = [System.Text.UTF8Encoding]::new($false, $true)
# [System.IO.File]::WriteAllText($dest, $text, $utf8NoBom)
```

`WriteAllText` **overwrites the destination file if it already exists**. In real workflows, choose a new filename, keep backups, verify permissions, and use atomic replacement when needed.

## 13. Windows code pages and terminals: three non-identical layers

In classic Windows environments, you may encounter:

- The Windows ANSI code page in legacy APIs/tools.
- Console input/output code pages.
- Text file encoding.
- The encoding PowerShell uses to receive or send bytes to native processes.
- Font/terminal rendering.

### 13.1. What does `chcp` report?

In CMD or an applicable Windows console:

```bat
chcp
```

It reports the active console code page in supported contexts. `chcp 65001` can change the console code page **for an applicable session**, yet it does not turn CP1258/UTF-16 files on disk into UTF-8 and does not force every native application to emit UTF-8.

**Do not blindly run `chcp 65001` as a cure-all**, especially in production scripts invoking legacy tools.

### 13.2. `[Console]::OutputEncoding` in PowerShell

```powershell
[Console]::InputEncoding
[Console]::OutputEncoding
$OutputEncoding
```

- `[Console]::OutputEncoding` describes console output encoding in the .NET/runtime context.
- `$OutputEncoding` affects how PowerShell sends text to native commands across the pipeline in corresponding versions/conditions.
- The two values are not necessarily the same thing, and neither determines the **encoding of source files**.

In Windows PowerShell 5.1, the default `$OutputEncoding` historically stripped/lost non-ASCII characters when piping text to native programs; PowerShell 7 has different defaults. Verify the version and test the exact pipeline instead of just mutating both variables.

### 13.3. Terminal looks right while the file is wrong

An application can print valid Unicode to the terminal yet write files in a legacy encoding, or vice versa. Compare **output file bytes** with stdout bytes and the consumer decoder, rather than judging only by terminal output.

## 14. Locale on Linux/macOS affects decoding and native tools

Commonly relevant variables:

```sh
printf 'LANG=%s\n' "${LANG-<unset>}"
printf 'LC_CTYPE=%s\n' "${LC_CTYPE-<unset>}"
printf 'LC_ALL=%s\n' "${LC_ALL-<unset>}"
```

In an appropriate environment:

```sh
locale
```

`locale` shows active locale categories, though its output reflects machine-specific settings. Limit logging if paths or locale values are sensitive.

### 14.1. Do not equate locale with file encoding

If a file contains UTF-8 bytes, changing a process's `LANG` does not alter the file's bytes. However, native utilities may pick their decoder, collation, character classification, or output encoding based on locale.

### 14.2. `LC_ALL=C` does not mean UTF-8

The historical `C` locale is ASCII/byte-oriented. Some runtimes provide `C.UTF-8`, though you should not assume every system has it. In minimal containers, locales might not even be installed.

When hitting Unicode issues on Linux CI, inspect the **actual installed locale and tool contract**, rather than copying `export LC_ALL=en_US.UTF-8` from a laptop when that locale does not exist there.

## 15. Reading stderr/pipes does not mean reading the same encoding

A native process may write stdout and stderr through different mechanisms:

```text
Native tool
    stdout: text/data stream
    stderr: diagnostics, possibly following locale/code page
```

Another program captures both streams, applies a version/runtime-specific decoder, and displays them in a web log viewer.

### 15.1. Check exit status alongside bytes

Sometimes logs show garbled characters only on stderr while the stdout artifact remains valid, or a tool emits valid JSON while displaying garbled warnings.

Always record the **exit code** and inspect the **exact stream** at fault. Do not merge `2>&1` from the outset and lose the ability to distinguish data sources when diagnostics need separation.

### 15.2. Pipes can lose record boundaries

A utility printing multiple lines does not automatically produce properly escaped JSON records or CSV rows. A newline inside data can be a valid part of a CSV/JSON field string rather than a record terminator.

### 15.3. Do not use `Format-Table` as a serializer

In PowerShell:

```powershell
Get-ChildItem | Select-Object Name, Length
```

returns objects; `Format-Table` produces human-oriented formatting output. Passing that formatted text to a custom parser is brittle due to column width, wrapping, locale, and newlines.

## 16. Quoting is not encoding

Quotes control **how the parser interprets a command string**, not whether that string is encoded as UTF-8 or UTF-16.

Example:

```bash
printf '%s\n' "Báo cáo Q4.csv"
```

The `"` characters keep spaces inside a single Bash argument, while the bytes/encoding written to stdout still depend on the executable, environment, and terminal.

Conversely, if input was already misdecoded as `Bá»‹`, adding quotes will not restore the original characters.

### 16.1. Two error families with similar-looking symptoms

| Symptom | Likely hypothesis to test |
| --- | --- |
| Filename with spaces gets split into two arguments. | Word splitting/quoting or native argument passing. |
| Filename stays one argument but Vietnamese characters are wrong. | Encoding/decoder/normalization. |
| `unexpected EOF while looking for matching quote` error. | Unclosed quote or parsed through multiple shells. |
| Filename looks right except for a trailing CR. | Line ending/record parsing. |
| Command containing `&` executes an extra command. | Unescaped metacharacter in the respective shell parser. |
| Text containing backslashes is altered. | Escape interpretation and differing JSON/PowerShell/CMD rules. |

Do not treat symptoms with a sweeping change; determine first **at which layer the data changed**.

## 17. POSIX/Bash: single quotes, double quotes, and unquoted

For POSIX-style shells:

| Construct | Key rule |
| --- | --- |
| `'literal $HOME *'` | Most characters stay literal; you cannot place a `'` directly inside single quotes. |
| `"$HOME"` | Variable expansion happens, while the result stays a single argument when appropriate. |
| Unquoted `$HOME` | Word splitting and pathname expansion may occur per shell rules. |
| `\ ` | Escapes a space within the corresponding parsing context. |
| `"$@"` | Expands each positional parameter into **a separate argument**, preserving spaces/empty strings. |
| `"$*"` | Joins positional parameters into a single string according to shell semantics and `IFS`. |

### 17.1. Quote a filename containing spaces

```bash
file='Báo cáo Q4.csv'
printf 'one argument: <%s>\n' "$file"
```

If quotes are omitted:

```bash
# DO NOT use as a safe pattern:
# some-tool $file
```

Bash can split on `IFS` and then glob. A file path with spaces becomes multiple arguments.

### 17.2. Keep `$` literal

```bash
printf '%s\n' 'price=$5'
printf '%s\n' "HOME is $HOME"
```

Single quotes keep `$5` as text. Double quotes allow variable expansion. Quote delimiters **do not appear in argv** after the shell strips quote syntax, unless you deliberately pass quote characters as data.

### 17.3. A single quote inside a single-quoted string

A POSIX shell technique:

```sh
printf '%s\n' 'It'"'"'s a file'
```

The three quoted segments are **concatenated into one argument** after parsing. The middle segment `"'"` produces a literal apostrophe character.

This is meant for understanding quoting, not as an instruction to manually concatenate strings around arbitrary input: it is best to store input in a variable and pass `"$value"`.

## 18. Bash: argument arrays and `"$@"` to avoid assembling command text

When you want to pass multiple arguments to an executable:

```bash
#!/usr/bin/env bash

args=(
    --input
    'Báo cáo Q4.csv'
    --label
    'value containing & and $'
)

printf 'argument count=%s\n' "${#args[@]}"
printf 'arg=<%s>\n' "${args[@]}"
```

This pattern only **prints test values** without invoking another executable.

### 18.1. Invoke an executable with an array

```bash
# Only when the command path is trusted and exists:
# "/trusted/bin/report-tool" "${args[@]}"
```

Each array element corresponds to one argument (in Bash), avoiding concatenating strings for `eval`.

### 18.2. `"$@"` for wrappers

```sh
#!/bin/sh
# Illustrative wrapper: replaces the shell with a caller-chosen command.
# Use ONLY if the executable and arguments are controlled by a trusted caller.
# exec "$@"
```

`"$@"` preserves argument boundaries; `"$*"` or unquoted `$@` can lose boundaries. However, `exec "$@"` **does not validate the executable**; do not use it with commands chosen arbitrarily by untrusted users.

### 18.3. Order of expansions matters

A string containing `$`, `*`, `?`, spaces, and backslashes can undergo different expansions if left unquoted. Do not hand-roll "escaping" by prepending `\` to characters once data is already in a variable; pass discrete array elements/arguments.

## 19. Bash `printf` and `echo`: use the right tool when bytes matter

`echo` is not completely uniform across shells on edge cases such as `-n` and `\c`/`\n` escapes.

To produce test output and control newlines:

```sh
printf '%s\n' 'a\b' 'c d'
printf '%s' 'no trailing newline'
```

`printf` still interprets a **format string**, so a fixed format like `'%s\n'` is safer for arbitrary input.

### 19.1. Never use user data as the format string

Wrong:

```sh
# Do not apply to untrusted input:
# printf "$user_input"
```

Here `%` or `\` may be interpreted as format specifiers or escapes depending on implementation. Right:

```sh
printf '%s\n' "$user_input"
```

### 19.2. Bash `%q` is escaped display output, not raw original data

Bash offers:

```bash
printf '%q\n' 'a b'
```

It emits a string formatted according to Bash escaping semantics in many cases; it is **not a byte dump**, not a portable escape format for CMD/PowerShell/JSON, and can output Bash-specific forms.

## 20. Here-documents: delimiters, expansion, and indentation

A here-document has its own parsing rules:

```sh
cat <<'DATA'
Path: $HOME
Literal: `cmd`
DATA
```

Quoting the delimiter `DATA` prevents the shell from expanding variables and command substitutions in the body under POSIX shell rules. Leaving the delimiter unquoted allows expansion.

### 20.1. Two forms commonly confused

```sh
cat <<EOF
The home is $HOME
EOF
```

and:

```sh
cat <<'EOF'
The home is $HOME
EOF
```

The first expands `$HOME` (when the shell executes); the second keeps it literal. **Do not test with untrusted content** if expansion could trigger command substitution.

### 20.2. The delimiter must match

Common failures:

- Missing closing marker.
- Trailing spaces or CR after the closing marker.
- Using `<<-` while indenting with spaces instead of tabs.
- Copy/paste substituting Unicode quotes `‘ ’` for ASCII `'`.
- A CRLF file where the shell does not strip CR as expected.

When suspecting a here-doc failure, compare the **bytes of the opening and closing lines**.

## 21. PowerShell: single quotes, double quotes, and backtick

PowerShell has its own parser; do not apply Bash rules verbatim:

| PowerShell | Meaning |
| --- | --- |
| `'literal $HOME'` | String literal that does not expand `$HOME`. |
| `"home=$HOME"` | Expands PowerShell variable `$HOME`. |
| `"$($obj.Name)"` | Subexpression expansion inside double quotes. |
| `'it''s okay'` | Two consecutive `'` characters represent one apostrophe in a single-quoted string. |
| ``"`n"`` | PowerShell newline escape in an expandable string. |
| ``"a`"b"`` | Literal quote character in an expandable string using PowerShell escape. |

In PowerShell, the **backtick** is an important escape character in applicable contexts; in Bash, backticks historically denote legacy command substitution. **Backslash is not PowerShell's general quote-escape character**.

### 21.1. Example without invoking a native executable

```powershell
$filename = 'Báo cáo Q4.csv'
"Name: $filename"
'Literal: $filename'
'it''s a file'
```

These examples construct PowerShell strings; they do not test Win32 native argument passing.

### 21.2. Saving `.ps1` as UTF-8 does not guarantee PowerShell 5.1 reads it properly

If a script contains literal Vietnamese characters, PowerShell 5.1 may require a BOM or an appropriate encoding strategy; PowerShell 7+ has different defaults. Therefore, when diagnosing a **PowerShell syntax error on accented text**, inspect both **source bytes/encoding** and grammar.

### 21.3. Backtick line continuation is fragile

PowerShell supports a trailing backtick for line continuation. A stray space after the backtick, CRLF handling, or copy/paste mistakes can break the continuation silently or cause errors.

Prefer:

- Line breaks at **places allowed by PowerShell grammar**, such as after a pipeline operator.
- Array/hashtable splatting or parentheses.
- Avoiding backtick line continuations in scripts intended to be portable.

## 22. PowerShell here-strings

PowerShell has literal here-strings and expandable here-strings:

```powershell
$literal = @'
$HOME is not expanded here.
A "quote" and a 'quote' are data.
'@

$expanded = @"
HOME=$HOME
"@
```

**Unlike Bash here-docs**: this syntax creates a **PowerShell string in memory**—it does not create a file, execute command substitution outside PowerShell rules, or feed stdin to an executable on its own.

### 22.1. Markers must follow exact syntax

A frequent error is omitting `@` or turning `@'` into a Unicode quote lookalike. If the parser reports a missing terminator, inspect **bytes and whitespace around the markers**, rather than assuming output encoding is wrong.

### 22.2. Double-quoted here-strings expand expressions

Inside `@" ... "@`, `$name` and `$()` can be evaluated. If the content needs literal `$` and subexpression text preserved, use literal `@' ... '@` per PowerShell grammar.

### 22.3. Here-string newline semantics need verification

The PowerShell parser enforces rules on newlines after the opening marker and immediately before the closing marker. When building exact-byte or protocol payloads, do not assume from source formatting that the string holds the exact desired newline bytes; measure string length and encoded bytes before writing.

## 23. PowerShell: `&`, splatting, and native argument passing

In PowerShell, the call operator `&` invokes the specified command; splatting passes separate argument elements instead of concatenating a string.

```powershell
$arguments = @(
    '--input',
    'Báo cáo Q4.csv',
    '--tag',
    'data with & $ quotes "'
)

"Count=$($arguments.Count)"
for ($i = 0; $i -lt $arguments.Count; $i++) {
    "arg[$i]=<$($arguments[$i])>"
}
```

This is an **internal array check**. It does not prove what argv a native program receives.

### 23.1. PowerShell version affects quoting to native executables

PowerShell 7.3+ includes improved native argument passing with modes such as `Standard`, `Windows`, and `Legacy` depending on OS/version. Windows PowerShell 5.1 uses different legacy behavior.

```powershell
Get-Variable PSNativeCommandArgumentPassing -ErrorAction SilentlyContinue
```

When you must pass **empty strings, literal quotes, or backslashes before quotes** to a native tool, test on the target engine/OS.

### 23.2. `Start-Process -ArgumentList` needs scrutiny

`Start-Process -ArgumentList` is a PowerShell parameter and **does not automatically prove** each element stays isolated like `.NET ProcessStartInfo.ArgumentList` across every version. Certain execution paths concatenate elements into a command-line string.

If a child parser requires exact arguments, test received argv and choose an API matched to the target version/OS.

### 23.3. Never pass data to `Invoke-Expression`

Wrong:

```powershell
# Do not run with user-supplied filenames:
# Invoke-Expression ('tool --input ' + $filename)
```

This turns data into PowerShell code, creating a command injection risk. Use a trusted executable path and an argument array; CLI option injection still needs `--` **if the CLI supports it**.

## 24. Windows: `CreateProcessW` and child argv parsing

Unix-like APIs pass an argument vector to a new process via mechanisms like `execve`. Windows `CreateProcessW`, by contrast, accepts a **command-line string**, which the runtime or child library parses on its own.

Therefore:

```text
Parent intends: ["--name", "a b", "a\"b"]
What does the Windows child receive? Depends on quoting policy and target parser.
```

PowerShell tries to translate arguments, yet `.exe`, `.bat`, `.cmd`, and tools with custom parsers **do not behave identically**.

### 24.1. When do you need an argv inspector?

If a bug appears only on Windows, check:

1. Whether the exact process launcher is PowerShell 5.1, 7+, CMD, or a custom API?
2. Whether the child is `.exe` or `.cmd`/`.bat`?
3. Special arguments: empty, `"`, `\`, trailing backslash, `&`, `%`, `!`.
4. What count, order, and values the child actually receives?
5. Whether `cmd /c` or `sh -c` sits in between?

Do not merely print the parent's command line and assume the child saw the same data.

## 25. CMD: `%`, `!`, `^`, `&`, `|`, `<`, `>` have their own parser

CMD uses different rules from Bash and PowerShell. Characters such as:

```text
%VAR%     environment expansion
!VAR!     delayed expansion when enabled
^         escape in certain CMD parsing contexts
&         command separator
|         pipeline separator
< >       redirection
( )       grouping with complex parsing rules
```

### 25.1. Single quotes do not quote in CMD like Bash

```bat
rem DO NOT assume single quotes protect spaces:
rem mytool 'Báo cáo Q4.csv'
```

This is not a universal operand-quoting mechanism in CMD. Double quotes as well as the target executable's grammar normally must be considered.

### 25.2. Delayed expansion gives `!` special meaning

In batch files when delayed expansion is enabled, inputs containing `!` can be altered by expansion rules. `%` also obeys batch vs interactive rules and its own escaping behavior.

**Do not invent a CMD quoting function by replacing every `"` with `\"` as in Bash/C/JSON**. Verify the exact parser boundary, use argument arrays/APIs whenever possible, and test real paths/values.

### 25.3. Caret is not a universal escape

`^` can escape metacharacters in one parse pass, yet when a command goes through `cmd /c` multiple times or batch blocks, it can be re-parsed. A string safe for one parser pass is not necessarily safe after a second pass.

### 25.4. `PATHEXT` and executable identity

When CMD resolves a command without an extension, `PATHEXT` and CWD/PATH can select a `.cmd` script instead of an `.exe`. A quoting bug can stem from **invoking the wrong file type**. Before adding more escapes, verify which actual executable is launched.

## 26. Multi-layer quoting: local shell, SSH, remote shell

A command can be parsed multiple times:

```mermaid
flowchart LR
    A["Local Bash"] --> B["ssh argument(s)"]
    B --> C["SSH server / remote command"]
    C --> D["Remote shell parser"]
    D --> E["Application receives argv"]
```

Descriptive flow:

```text
local Bash -> ssh host "some command" -> remote shell -> program
```

A `$` sign may be expanded by the **local shell** before the remote command is transmitted, or survive to be expanded by the remote shell depending on quoting. If the remote command runs `pwsh -Command`, a PowerShell parser layer is added too.

### 26.1. Why adding another backslash rarely guarantees correctness

Because you do not yet know **which layer** consumes the quote or backslash. One backslash might be:

- Consumed by local Bash.
- Treated as literal data over SSH transport.
- Consumed by the remote POSIX shell.
- Treated as literal by PowerShell.
- Interpreted differently by a Windows child parser.

Map every boundary and record **argv after each boundary** in a test environment.

### 26.2. Avoid building remote command strings from untrusted data

When processing user-supplied filenames, prefer an explicit data-transfer protocol/channel, or a trusted remote script receiving arguments through a defined contract, instead of interpolating input into `ssh host "..."`.

SSH does not automatically turn a remote command string into a safe argv protocol across arbitrary shells.

## 27. Quoting in YAML, JSON, and Dockerfiles

A single job can pass the same string through several formats:

```text
YAML workflow -> CI runner -> shell -c -> native CLI
Dockerfile -> JSON array/shell form -> process
JSON config -> app decoder -> child process
```

### 27.1. YAML quotes are not Bash quotes

```yaml
# YAML structure illustration only.
args:
  - "--name"
  - "Báo cáo Q4.csv"
```

The YAML parser produces strings; if the application passes them directly as `argv`, boundaries can stay intact. Conversely, if a runner joins everything into `sh -c '...'`, a shell parses it all over again.

### 27.2. Docker exec form differs from shell form

```dockerfile
ENTRYPOINT ["/usr/local/bin/mytool", "--name", "Báo cáo Q4.csv"]
```

Exec form passes arguments at the Docker API level without wrapping in `/bin/sh -c` in typical Linux containers.

```dockerfile
ENTRYPOINT mytool --name "Báo cáo Q4.csv"
```

Shell form typically runs through `/bin/sh -c` under Linux Dockerfile semantics, introducing a new parser and expansion layer.

### 27.3. JSON escaping differs from shell escaping

In JSON, `\"` represents a literal quote inside a JSON string. It does **not** carry the same meaning if the parsed string is fed verbatim into CMD, Bash, or PowerShell. Do not confuse "valid JSON" with "safely shell-escaped".

## 28. Identifying smart quotes and quote lookalikes

Copying from emails or word processors can replace ASCII quotes:

```text
ASCII apostrophe: '
ASCII double quote: "
Curly single:     ‘ ’
Curly double:     “ ”
```

Shell parsers require quotes **matching their specific grammar**; a `“` character is not treated as equivalent to `"` in Bash or CMD.

### 28.1. Do not judge by visual appearance alone

Fonts can make curly and straight quotes look nearly identical; inspect **Unicode code points/bytes** whenever a parser mismatch is suspected.

In-memory PowerShell check:

```powershell
$sample = '“hello”'
$sample.ToCharArray() |
    ForEach-Object { 'U+{0:X4}' -f [int][char]$_ }
```

This only inspects an in-memory string without modifying any file.

### 28.2. Unicode text can contain invisible characters

- Non-breaking space U+00A0.
- Zero-width space U+200B.
- Mid-file BOM/U+FEFF.
- Combining marks.
- Carriage return U+000D.
- Tabs vs spaces.

These characters can break command names, file paths, or delimiters. In diagnostic reports, display exact code points/hex rather than just telling someone to "look closely at the spaces".

## 29. Unicode normalization and filenames: distinct from encoding

Two names can **look identical** yet consist of different code points:

```text
é             U+00E9
e + ◌́        U+0065 U+0301
```

Unicode normalization (NFC/NFD and other forms) affects string comparisons and filesystem behavior, especially when files move across OSes, filesystems, and tools.

### 29.1. Do not blindly rename every file to NFC

On some filesystems, filenames may be normalized or compared according to filesystem-specific rules. A program that automatically normalizes strings can alter identifier keys, cause collisions, or change business metadata.

For filename bugs:

1. Read the **code points** of the filename returned by the API.
2. Check the filesystem and OS.
3. Check which normalization form the expected input uses.
4. Apply the canonical strategy defined for the system.
5. Do not use `ToLower()` by default as filename identity.

### 29.2. Quoting does not solve normalization mismatches

A properly quoted path still fails to locate a file if the **string uses different code points** or the path was decoded with the wrong encoding.

## 30. Reading line-by-line: `read`, `IFS`, backslashes, and CR

In POSIX shell:

```sh
IFS= read -r line
```

`IFS=` prevents `read` from trimming/splitting whitespace in that context; `-r` preserves backslashes instead of interpreting them as `read` escapes.

### 30.1. Example reading a final line without LF

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf '%s\n' "$line"
done < ./sample.txt
```

If the file uses CRLF, `$line` can still end with a **trailing CR character**, because `read` strips the LF delimiter but does not strip CR in standard shells/contexts.

### 30.2. Stripping trailing CR conditionally

Do not write logic that deletes **every** CR character in data; CR may be valid protocol data. If the contract defines the file as CRLF text, the parser can strip **a single trailing CR per record** after reading LF, with an explicit check.

In Bash you can use parameter expansion where permitted, whereas for portable POSIX `sh` you must design around actually supported features.

### 30.3. NUL differs from text lines

Shell variables and line-based utilities are unsuitable for arbitrary NUL bytes. For files containing `00` as a delimiter or binary payload, use byte-aware tools/APIs and proper record protocols; do not pipe them through text `read` expecting byte preservation.

## 31. `xargs`, spaces, newlines, and NUL

An error-prone pattern:

```sh
# DO NOT use with arbitrary filenames:
# find . -type f | xargs some-tool
```

Unix filenames can contain spaces, tabs, newlines, and other characters. By default `xargs` parses input using whitespace/quoting rules rather than treating each line safely as one filename.

### 31.1. Pattern for GNU/BSD tools supporting NUL

```sh
# Illustration only for a readable directory tree and verified tool.
# find ./data -type f -print0 | xargs -0 -r some-tool
```

- `-print0` emits NUL delimiters instead of newlines.
- `xargs -0` reads NUL-delimited records.
- `-r` (skip running on empty input) is common in GNU `xargs`, though portability differs on BSD/macOS; verify the tool first.
- `some-tool` must handle operands starting with `-`, or use `--` if supported by its contract.
- NUL preserves **filename boundaries**, not executable trust or protection against every CLI option.

### 31.2. `find -exec` as an alternative

```sh
# Illustration only; does not execute file-modifying operations:
# find ./data -type f -exec some-tool -- {} +
```

This pattern avoids many cases of passing filenames through a text stream, provided the `find` implementation and target CLI support it. File races, permissions, and option semantics still apply.

## 32. CSV: embedded newlines and header encoding

CSV can allow newlines inside fields when properly quoted under the dialect. A file:

```text
name,notes
Alice,"line one
line two"
```

does not have three records just because it spans three physical lines. A line-based `read` loop misparses it unless it understands CSV quoting.

### 32.1. Report CSV bugs with bytes and schema

Record:

- File encoding and BOM.
- CRLF/LF policy.
- CSV dialect/quote/delimiter/escape rules.
- Header text and code points.
- Data types/schema, not just visual lines.
- Consumer runtime/locale.

### 32.2. PowerShell CSV cmdlets

`Import-Csv`/`Export-Csv` vary in encoding, delimiter, and quoting behavior across versions and cultures. Windows PowerShell 5.1 and PowerShell 7 have differing defaults, so define an explicit CSV contract and run round-trip tests.

### 32.3. Do not blindly replace commas with semicolons

Some locales use `;` as list separator; however, CSV input may contain commas inside quoted fields. Replacing commas across the entire file corrupts data. Use a real CSV parser.

## 33. JSON/YAML: parser errors caused by intertwined encoding and quotes

JSON uses ASCII double quotes around strings and defines its own escape grammar. YAML has single/double quoted scalars, block scalars, indentation rules, and different escaping.

JSON example:

```json
{"path":"C:\\Reports\\Q4.csv","note":"Báo cáo quý 4"}
```

Two backslashes in JSON represent one literal backslash in the decoded string. If you pass **raw JSON source text** straight into a Bash or CMD command string, the next parser interprets `\` and `"` by its own rules.

### 33.1. Check the right layer

1. Are raw file bytes valid for the encoding the format requires?
2. Does the JSON/YAML parser decode them into the expected object/string?
3. Does the application accidentally interpolate that string into a shell command?
4. Does the child process receive the expected argv?
5. Does the native tool interpret paths or backslashes under a different OS convention?

### 33.2. Do not manipulate JSON with ad-hoc `grep` and `sed`

JSON strings can contain escaped quotes, backslashes, newlines, and Unicode escapes. Use a schema-aware JSON parser/serializer instead of blindly adding/removing backslashes with regex.

## 34. Code-page output cannot recover lost bytes

Suppose a legacy tool cannot represent `ắ` and emits an ASCII question mark `?` to stdout. Even if PowerShell then reads UTF-8 byte `3F` properly, it still only sees `?`.

**Once a producer replaces characters**, changing the terminal font or downstream decoder cannot reconstruct the original characters.

The fix must happen at the producer: pick a Unicode API, a capable encoding, or an appropriate byte protocol, and then ensure the consumer decodes accurately.

### 34.1. Why "re-encoding mojibake" risks data loss

Mojibake has already passed through one or more decode/encode cycles; occasionally it is reversible if you know the exact chain of transformations and no replacement or truncation occurred. Guessing heuristically can corrupt portions that were actually valid.

If recovery is unavoidable, work on a copy, preserve original bytes, and validate against ground truth instead of overwriting directly.

## 35. CI: checked-out line endings may differ from workstations

Git features like `core.autocrlf` and `.gitattributes` govern line-ending normalization/checkout per repo and environment. The logically identical committed script can end up with different line endings in a working tree.

### 35.1. A bug that appears only in containers

```text
Windows checkout: script.sh gets CRLF
Volume mounted into Linux container
ENTRYPOINT ["./script.sh"]
Kernel reads shebang containing CR
```

Another builder stage might copy a normalized LF copy of the script, making the bug reproduce in only one pipeline. Inspect **the bytes of the actual file at runtime**, not just how it looks in a Git hosting web UI.

### 35.2. Fix according to file-type policy

For shell scripts requiring a Unix shebang, enforce LF and UTF-8 without BOM via repository/CI policy. When converting:

- Keep a backup of the file.
- Do not touch binary files or files managed by other tools.
- Verify executable bit and shebang path.
- Review `git diff` to ensure only expected newline/encoding changes occurred.
- Verify on a real Linux runner, not solely in an editor.

### 35.3. Avoid unintended repo-wide changes

Do not run recursive line-ending conversion commands or `git add --renormalize .` on a shared branch when only one script needs fixing. Those actions create massive diffs and risk altering unrelated data.

## 36. Windows PowerShell 5.1, PowerShell 7, and CRLF

PowerShell 7+ runs cross-platform, yet the encoding used to save a script still matters:

| Scenario | What to verify |
| --- | --- |
| `.ps1` UTF-8 without BOM on PowerShell 7 | Normally read accurately under modern defaults. |
| `.ps1` UTF-8 without BOM on Windows PowerShell 5.1 | May misdecode non-ASCII if the engine applies legacy defaults. |
| `.ps1` UTF-8 with BOM on Unix with shebang | BOM can break OS `#!` recognition. |
| `.ps1` invoked via `pwsh -File` | Engine reads the file directly; unlike running `./file.ps1` via shebang. |
| Native stdout redirected with `>` | Depends on PowerShell version and native/text handling. |
| CRLF source file | Parser typically handles text newlines in supported contexts, though byte-level shebangs and some data/protocols may fail. |

Do not advise giving all PowerShell scripts a BOM—or stripping BOMs from all of them—**without specifying version and invocation method**.

## 37. SSH, terminals, proxies, and multi-layer decoding

A remote pipeline may look like:

```text
file bytes -> remote tool -> SSH byte stream -> local terminal decoder
```

Or involve additional layers:

```text
remote PowerShell -> Windows console/native tool -> SSH -> local web log viewer
```

### 37.1. Failures occurring only over SSH

Ask:

- What encoding does the remote process emit?
- What is the remote locale/code page?
- Which shell does the SSH subsystem use, and is a TTY allocated?
- Is there an intermediate logging/proxy/transcoding layer?
- Which encoding does the local terminal use to decode the stream?
- Does the PTY or tool perform newline transformations?
- Does output contain control sequences, progress CRs, or ANSI colors?

SSH is a transport; it does not automatically solve end-to-end application decoding.

### 37.2. `ssh host "command"` also introduces a quoting boundary

Remote commands can pass through local shell parsing and then remote shell parsing. If a filename contains quotes or `$`, the failure may be **arg parsing** rather than encoding.

Isolate the test in steps:

1. Pass an ASCII payload with spaces/quotes through explicitly constructed argv.
2. Pass Unicode without shell metacharacters.
3. Inspect stdout bytes.
4. Combine both test sets and compare.

Stepwise testing separates the two causes.

## 38. Docker, Compose, Kubernetes: file bytes vs parser layers

Inside Linux containers:

- Image layers may ship LF scripts, while host bind mounts may supply CRLF files.
- Dockerfile shell form introduces a `/bin/sh -c` parser compared to exec-form JSON arrays.
- Kubernetes `command`/`args` are arrays in the API, yet the application inside might still invoke `/bin/sh -c`.
- Environment variables/ConfigMaps/Secrets are decoded according to the consumer's format/encoding.
- Container runtimes capture stdout/stderr, and log UIs may render differently from a terminal.

### 38.1. Illustrative Dockerfile

```dockerfile
# Structure illustration only; executable and image are not supplied.
ENTRYPOINT ["/usr/local/bin/report-tool", "--input", "/data/Báo cáo Q4.csv"]
```

Exec form preserves arguments at the Docker API level. Switching to `ENTRYPOINT report-tool ...` typically introduces a shell parser (in common Linux images).

### 38.2. "File exists yet not found" errors

A script can exist on disk while the OS reports `not found` because **the interpreter in the shebang does not exist**, contains a CR character, or the executable loader lacks a shared library dependency. Do not assume the volume mount lost the file.

### 38.3. Do not debug by changing permissions everywhere

Separate:

- Permission denied.
- Bad interpreter/shebang.
- Missing executable/native loader.
- Wrong architecture.
- Quote/argv error.
- Invalid encoding.

Fix only the layer proven to be broken.

## 39. Building a minimal test matrix for encoding and quoting

A good test suite isolates distinct input classes:

| Category | Sample | Target check |
| --- | --- | --- |
| ASCII | `hello` | Baseline parser/transport. |
| Whitespace | `a b` | Argv boundary preservation. |
| Empty argument | `''` | Count and empty-argument preservation. |
| Quotes | `a"b` and `it's` | Literal quote vs syntax. |
| Metacharacters | `x&y`, `$HOME`, `a|b` | Parser expansion/injection. |
| Backslash | `C:\a\b\` | Windows quoting and JSON escaping. |
| Unicode | `Tiếng Việt`, `😀` | Encoding and console behavior. |
| Newlines | LF, CRLF, CR | Line readers and shebangs. |
| Unicode normalization | `é` vs `e` + combining acute | Identity/filenames. |
| BOM | UTF-8 BOM, UTF-16LE BOM | Source decoding and protocols. |
| Binary | Includes `00`, `FF` | Detecting unsuitable text pipelines. |

### 39.1. Define concrete PASS criteria

- Compare exact **bytes** when the contract is a byte stream.
- Compare exact **Unicode code points** when the contract is text normalized by defined rules.
- Compare **argc, argv order, and values** when the contract is process arguments.
- Compare **record count/schema** when the contract is CSV/JSON.
- Compare **exit code** and side effects when the contract is automation.
- Compare both stdout and stderr separately when the two streams carry distinct meaning.

Never mark a test PASS just because output looks readable by eye.

## 40. POSIX shell: testing argv without external tools

In a compatible POSIX shell:

```sh
set -- 'a b' '' 'a"b' 'Tiếng Việt' 'alpha&beta'
printf 'argc=%s\n' "$#"

index=1
for value do
    printf 'arg%d len=%d value=<%s>\n' \
        "$index" "${#value}" "$value"
    index=$((index + 1))
done
```

This checks **arguments inside the shell itself**, requiring no third-party executable and creating no files.

### 40.1. Measurement caveats

`${#value}` counts length under shell/locale semantics, not necessarily **UTF-8 byte count**. To verify bytes, pipe `printf '%s' "$value" | od ...` in a test environment while remaining mindful of locale.

### 40.2. Data containing newlines is not a second argument

If a single argument contains an embedded newline, `printf` prints across multiple output lines. Multiple **output lines** do not prove `argc` grew. Always check the argument count, and escape/hex-dump per argument when needed.

## 41. PowerShell: checking strings in-process before the native boundary

```powershell
$items = @(
    'a b',
    '',
    'a"b',
    'Tiếng Việt',
    'alpha&beta',
    'C:\a\b\'
)

"Count=$($items.Count)"

for ($i = 0; $i -lt $items.Count; $i++) {
    $value = [string]$items[$i]
    [pscustomobject]@{
        Index       = $i
        Utf16Units  = $value.Length
        Utf8Bytes   = [Text.Encoding]::UTF8.GetByteCount($value)
        Value       = $value
    }
}
```

### 41.1. Inspecting bytes and text together

A PowerShell/.NET string stores data as UTF-16 code units; `Length` is not the grapheme count, and Unicode emojis can span two UTF-16 code units. `UTF8.GetByteCount` returns the byte length when encoded as UTF-8.

### 41.2. Test the native child boundary separately

To verify the PowerShell → native program boundary, invoke an argv-inspector binary you control that emits a JSON array of received arguments and a clear exit code. Test against:

- PowerShell 5.1 (if supported).
- PowerShell 7.3+ with the active argument-passing mode.
- Both Windows `.exe` and `.cmd` if your product invokes both.
- Target Linux/macOS executables.
- Empty strings, literal quotes, trailing backslashes, and Unicode.

Do not treat an **in-process PowerShell array check** as proof that the child process received the right arguments.

## 42. Testing shell code safely: syntax check before running

In Bash:

```bash
# Syntax check only; does not execute the script body:
bash -n ./script.sh
```

With a known POSIX shell implementation:

```sh
# Example if /bin/sh exists on the environment:
# /bin/sh -n ./script.sh
```

`-n` catches certain parse errors, yet does not verify runtime errors, post-expansion quoting, permissions, file encoding, or native argv behavior.

### 42.1. Do not parse untrusted code in a privileged context

Some shells have startup behaviors and extensions; use a trusted interpreter and clean sandbox environment when inspecting untrusted repositories. `bash -n` is not a safety certification to execute code.

### 42.2. PowerShell parser API

PowerShell exposes parser APIs in `System.Management.Automation.Language` to retrieve parse errors without invoking the script, though initializing the engine/modules/environment and parser version still matter. When you only want syntax checks, use dedicated parser APIs rather than running `Invoke-Expression` as a "test".

## 43. Reading parser errors by byte offset and line number

Messages like:

```text
unexpected EOF while looking for matching quote
The string is missing the terminator
syntax error near unexpected token
```

usually mean **the parser saw a different string than you intended**.

### 43.1. Possible causes

- An opened quote left unclosed.
- A Unicode quote lookalike used instead of ASCII.
- Line continuation broken by a stray CR or trailing space.
- Misaligned here-doc delimiter.
- Command string parsed twice by nested shells.
- Bash-style escaping applied to PowerShell or CMD.
- A `\` consumed earlier by a JSON or YAML parser.
- Misdecoded source file.

### 43.2. Reduce to minimal input

Make a copy of the script in a test workspace and trim it down to one command and one argument. Inspect raw bytes of the **exact failing segment** before adding escapes.

### 43.3. Logging command text can leak secrets

Never print raw `ssh remote "$cmd"` or `pwsh -Command "$cmd"` when `$cmd` contains tokens. Log only argument counts, masked values, or a secret-free minimal repro payload.

## 44. Non-destructive workflow for fixing encoding

```mermaid
flowchart TD
    A["Display/parse error observed"] --> B["Preserve original bytes and hash"]
    B --> C["Identify format + source encoding"]
    C --> D{"Are bytes valid under confirmed encoding?"}
    D -->|"No"| E["Return to source / fix decoder"]
    D -->|"Yes"| F["Strict decode → process text"]
    F --> G["Encode explicitly to a new output file"]
    G --> H["Compare schema/bytes/records vs contract"]
    H --> I["Review diff, roll out per policy"]
```

### 44.1. Never convert based on guesswork

`iconv` or .NET libraries can transcode **correctly** once you know both source and target encodings. Choosing the wrong source produces valid bytes with **corrupted meaning**.

### 44.2. Keep the original intact

- Never overwrite without a backup.
- Never transcode binary files as text.
- For CSV/JSON, parse and verify schema after conversion.
- For scripts, check shebang, source encoding, LF policy, and syntax.
- For logs, verify timestamps/records after conversion.
- Record hashes/checksums before and after for auditability.
- Do not strip `00` bytes or CR globally via regex unless allowed by the format.

### 44.3. Write new output before replacing the source

With supporting tools, write to a new target file, re-read strictly, compare logical content, and replace via a versioned/atomic workflow when needed. Do not replace production files directly during troubleshooting exercises.

## 45. Converting with `iconv`: know both encodings

An **illustrative example** when input belongs to a verified code page and `iconv` is installed:

```sh
# DO NOT run on original production files.
# iconv -f WINDOWS-1258 -t UTF-8 ./source-legacy.txt > ./converted-utf8.txt
```

`WINDOWS-1258` is one example Vietnamese code page; do not assume every legacy Vietnamese file is CP1258. Supported encoding names vary by `iconv` implementation.

### 45.1. Post-conversion checks

- Exit code of `iconv`.
- Any substituted or dropped characters.
- Whether output bytes include a BOM.
- Whether newline policy was preserved or needs separate conversion.
- Any combining character or normalization differences.
- Whether the consumer parses the expected data format.

**Encoding conversion differs from newline normalization**: do not assume an `iconv` pass removes CRLF.

### 45.2. `//IGNORE` and transliteration can lose data

Some implementations support flags/suffixes that discard invalid bytes or transliterate Unicode. Those options can destroy data. Never use them to "force a command to succeed" on business data requiring integrity.

## 46. Scenario A: Bash script edited on Windows fails in Linux CI

**Symptom:**

```text
/usr/bin/env: bash\r: No such file or directory
```

Runbook:

1. Confirm whether CI runs `./script.sh` or `bash script.sh`.
2. Inspect the leading bytes: is `EF BB BF` present?
3. Check whether the shebang line ends with `0D 0A`.
4. Verify `/usr/bin/env` and Bash exist in the image at the expected version.
5. If the script needs a Unix shebang, use UTF-8 without BOM and LF per policy.
6. Verify executable permission and Git checkout behavior.
7. Run syntax check `bash -n` on the normalized file.
8. Test in a sandbox using the same container image and launcher.
9. Add a regression test checking BOM/CRLF.
10. Do not modify files across the repository beyond what needs fixing.

**Distinction:** `bash\r` here is a shebang-byte error, not a Bash version bug or `$HOME` quoting mistake.

## 47. Scenario B: PowerShell 5.1 exports garbled Vietnamese CSV

**Symptom:** CSV headers/values render differently between a Windows PowerShell 5.1 job and PowerShell 7.

Runbook:

1. Confirm engine/edition via `$PSVersionTable` **inside the job**.
2. Inspect bytes of both source and output files (BOM, UTF-16, legacy code page).
3. Identify which of `Import-Csv`/`Export-Csv`/`Out-File`/`>` are involved.
4. Define target encoding based on the consumer contract.
5. Test with accented Vietnamese text, commas, and newlines inside fields.
6. Do not convert CSV by intuitively doing `-replace ',' , ';'`.
7. Compare results using schema/row counts and strict byte checks.
8. If both 5.1 and 7 must be supported, write explicit compatibility handling or pin PowerShell 7.
9. Deploy only after confirming the consumer parses accurately.

**Distinction:** output like `Tiáº¿ng` indicates a decoder/encoder issue, not a CSV quoting error on its own.

## 48. Scenario C: path with spaces gets split in Bash

A command fails with:

```text
cannot open Báo
cannot open cáo
```

The script assigns:

```bash
file='Báo cáo Q4.csv'
```

yet passes unquoted `$file` to the tool.

Fix:

1. Check argv count with a simple test.
2. Switch to `"$file"` when **one argument** is desired.
3. Use an array for multiple arguments in Bash.
4. Verify the filename is decoded properly if Unicode is involved.
5. Guard against option injection if a filename can start with `-`.
6. Do not alter global `IFS` across the job to patch one unquoted variable.

This is primarily **word splitting/quoting**, not encoding.

## 49. Scenario D: PowerShell invokes `.cmd` and loses quotes

A PowerShell script passes an argument containing `"` and `&` to a `.cmd` file. The code works under PowerShell 7 on Linux with a similar native `.exe`, yet breaks when calling `.cmd` on Windows.

Investigate:

- PowerShell version and `$PSNativeCommandArgumentPassing` if present.
- Whether the target `.cmd` runs through the CMD parser.
- Whether the command string is assembled again via `cmd /c`.
- Whether `&` stays data or becomes a command separator.
- Whether `%` and `!` undergo CMD expansion.
- What argv/values the child actually receives.
- Whether the `.cmd` wrapper can be replaced by invoking a reliable executable/API directly.

**Never apply a single escaping formula across all native targets.**

## 50. Scenario E: SSH expands `$HOME` on the wrong host

A local shell constructs a remote command string containing `$HOME`; the result resolves to the **local** home directory instead of the remote one.

Likely cause: the local shell expanded `$HOME` inside a **double-quoted command string** before SSH transmitted it remotely.

Investigate:

1. Identify both the local shell and remote shell.
2. Mark at each boundary when `$` is evaluated by a parser.
3. Use a secret-free test payload.
4. Avoid nested command strings where possible.
5. Use a clear remote script/interface and document which side performs expansion.
6. Test inputs containing quotes, slashes, spaces, and Unicode.

**Do not "fix" by adding random backslashes** before mapping parser boundaries.

## 51. Scenario F: `Get-Content` shows correct characters yet file hash changes

A tool reads text and writes it back out, changing the file checksum even though the text looks virtually unchanged in an editor.

Possible causes:

- UTF-8 BOM added or removed.
- CRLF changed to LF or vice versa.
- UTF-16LE changed to UTF-8.
- Unicode normalization changed.
- Trailing newline added or removed.
- Text reader split and rejoined records.
- Serializers changed escape sequences or field ordering.

**When byte integrity is required, use byte streams and hashes**, not text read/write APIs to copy binary or protocol files.

## 52. Decision table by symptom

| Symptom | Check first | Avoid doing immediately |
| --- | --- | --- |
| `bash\r` / bad interpreter | Hex of shebang and CRLF/BOM. | `chmod -R 777`. |
| `Unexpected EOF` / quote terminator | Actual parser, raw quote bytes, here-doc. | Replacing every quote with an escape. |
| Filename split | Argc/argv and quoting context. | Changing file encoding. |
| `Tiáº¿ng` / mojibake | File bytes, decoder/producer encoding. | Running `chcp 65001` globally. |
| `�` in output | Source bytes, where replacement occurred. | Replacing U+FFFD to guess characters. |
| UTF-8 file with BOM fails to parse | Consumer BOM contract, leading bytes. | Stripping BOM from every file. |
| Hash changed after read/write | BOM/newline/normalization/serializer. | Comparing contents visually. |
| Native args wrong on Windows | Launcher/target parser, PS version, argv test. | Using `Invoke-Expression`. |
| PowerShell script fails Unicode on 5.1 | Script source encoding and engine version. | Assuming all PS versions treat UTF-8 identically. |
| CSV has wrong row count | CSV dialect and quoted newlines. | Splitting by `\n` and replacing commas. |
| Fails only over SSH/CI | Shell mode, locale, PTY, parser boundaries. | Sourcing all profiles or editing global PATH. |
| File contains `00` / `FF` | Is it binary, UTF-16, or mixed data? | Converting arbitrary bytes to UTF-8. |

## 53. Repeatable diagnostic checklist

- [ ] Do you know the actual byte origin and retain an unmodified copy?
- [ ] Do you know whether the file is text in a specific encoding or binary?
- [ ] Have you inspected BOM, CR, LF, and NUL in hex?
- [ ] Have you identified the **actual** shell/interpreter doing the parsing?
- [ ] Have you distinguished PowerShell 5.1 from PowerShell 7+?
- [ ] Have you identified `cmd /c`, `sh -c`, `pwsh -Command`, or SSH nested parsers?
- [ ] Did Unicode smart quotes replace ASCII quotes?
- [ ] Are hidden whitespace/control characters present in delimiters?
- [ ] Have you tested a clean ASCII input as baseline?
- [ ] Have you tested Unicode separately from whitespace/quotes?
- [ ] Have you tested argc/argv count, order, and values, including empty arguments?
- [ ] Did you use `"$@"` / arrays properly rather than assembling command text?
- [ ] Did you distinguish Bash quotes, PowerShell quotes, and CMD escapes?
- [ ] Did you avoid `eval`, `Invoke-Expression`, and redundant parser layers?
- [ ] Did you check for CLI option injection on filenames starting with `-`?
- [ ] Did you verify encoding for native stdout **and stderr**?
- [ ] Do you know the active locale/code page and its limits?
- [ ] Did you remember `Get-Content` decodes text rather than returning raw bytes?
- [ ] Did you confirm `Format-Hex`/`od` are reading the exact target file?
- [ ] Have you checked BOM/source encoding on Unix shebang scripts?
- [ ] Have you checked CRLF and trailing end-of-file newlines?
- [ ] Have you validated CSV/JSON/YAML with format-appropriate parsers?
- [ ] Have you avoided transcoding binaries or files of unknown encoding?
- [ ] Did you back up and convert into a new file before replacing the source?
- [ ] Have you compared bytes/hashes/schema/row counts after changes?
- [ ] Do you have regression tests covering Windows/Linux/macOS or CI/containers?
- [ ] Did you avoid logging secrets, raw env dumps, or sensitive command lines?
- [ ] Did you pinpoint the failing layer before altering machine-wide configs?

## 54. Practice exercises

### Exercise A — Classifying layers

A Vietnamese file displays garbled text in a terminal, yet the CSV parser reads the expected row count. State two hypotheses involving bytes/decoder/font and one check to distinguish them.

### Exercise B — Bytes vs characters

Why can the same text `Tiếng Việt` have more UTF-8 bytes than Unicode code points? Distinguish UTF-16 code units from grapheme clusters.

### Exercise C — UTF-8 BOM

A `.sh` file starts with bytes `EF BB BF 23 21`. Why can `./script.sh` fail on Unix while `bash script.sh` still parses the body? What should be verified before converting?

### Exercise D — CRLF on shebang

A script has `#!/usr/bin/env bash` with `0D 0A` at the end of the line. Explain why `/usr/bin/env` may look for `bash\r` instead of `bash`.

### Exercise E — CR in data

A shell uses `read -r` to read a CRLF file. Why might `$line` still hold a trailing `\r`? If the protocol specifies CRLF solely as line terminator, where should normalization happen?

### Exercise F — EOF without LF

Write the `while IFS= read -r line || [ -n "$line" ]; do ...` loop to retain a final line without a trailing newline. Does it work properly for arbitrary binary data?

### Exercise G — Here-documents

Compare `<<EOF` and `<<'EOF'` when the body contains `$HOME` and command substitution. What happens if the closing marker has a trailing CR or spaces?

### Exercise H — Strict UTF-8 decoder

Use `.NET UTF8Encoding(false,true)` to validate a test file confirmed to be UTF-8 text. Why does "valid UTF-8" still not prove the file is valid JSON?

### Exercise I — Windows code pages

Distinguish `chcp`, `[Console]::OutputEncoding`, `$OutputEncoding`, and file encoding. Why does changing the code page not repair a file already written with corrupted bytes?

### Exercise J — Mojibake and replacement

If source `Tiếng` became `Tiáº¿ng`, what must be checked? If it became `Ti�ng`, why may exact recovery from that output alone be impossible?

### Exercise K — Terminal font

A file has valid UTF-8 bytes yet the terminal renders squares. Why can changing the file encoding make matters worse? How should you verify the font/rendering layer?

### Exercise L — Bash quotes

Compare `'literal $HOME'`, `"$HOME"`, and unquoted `$HOME`. Distinguish variable expansion, word splitting, and pathname globbing.

### Exercise M — Literal apostrophes

Explain why `'It'"'"'s'` produces a single argument in a POSIX shell. When passing a variable `$value` containing an apostrophe, why is `"$value"` better than concatenating quoted fragments?

### Exercise N — Bash arrays

A CLI expects arguments `--name`, `a b`, `--tag`, `x&y`. Construct a Bash array and invoke a verified executable using `"${args[@]}"`. Why avoid `eval`?

### Exercise O — `printf` vs `echo`

How does `echo -e` vary across shells? Why is `printf '%s\n' "$value"` safer than `printf "$value"` with untrusted data?

### Exercise P — PowerShell quotes

Compare `'it''s okay'`, `"Hello $name"`, and PowerShell backtick escaping. Why is `\"` not a universal quote-escaping solution in PowerShell?

### Exercise Q — PowerShell here-strings

Distinguish `@' ... '@` from `@" ... "@`. Which form should be used for content with literal `$()`? Why inspect newlines when serializing exact bytes?

### Exercise R — Native argv on Windows

Why can a valid PowerShell argument array still arrive at a `.cmd` script with altered quotes or `!`? Distinguish `CreateProcessW`, PowerShell 7.3+ argument passing, and the CMD parser.

### Exercise S — Windows CMD metacharacters

A filename contains `&`, `%`, `!`, and spaces. Why shouldn't you apply Bash escaping for CMD? When does delayed expansion become an issue?

### Exercise T — Multi-layer SSH

Local Bash invokes a remote shell over SSH with `$HOME`. Depending on local/remote quoting, which host expands the variable? Map the parser boundary before proposing a fix.

### Exercise U — JSON with Windows paths

Why does a JSON string `"C:\\Reports\\Q4.csv"` contain doubled backslashes in source? After JSON parsing, how many backslashes remain? What happens if raw source text enters a shell command string?

### Exercise V — Multiline CSV

A quoted CSV field contains a newline. Why might a `for line in file` loop miscount records? How should you test dialect, encoding, and row count?

### Exercise W — Unicode normalization

Two filenames both look like `é.txt`, yet one uses U+00E9 and the other uses U+0065 U+0301. Does proper quoting fix the file-not-found error? How should you compare code points and normalization?

### Exercise X — Git checkout on Windows

A Linux repository has LF scripts, yet checkout/volume mounting turns them into CRLF inside a container. Describe how to inspect bytes and enforce a line-ending policy **only for shell scripts**, without altering binary files.

### Exercise Y — Artifact hash mismatch

A PowerShell job uses `Get-Content -Raw` and then `Set-Content` to copy a file, and the hash changes. Identify BOM, encoding, trailing newline, normalization, and decoder/encoder differences as factors to investigate.

### Exercise Z — Comprehensive runbook

A system combines Linux Bash CI, PowerShell on Windows, a `.cmd` wrapper, and a remote SSH job. Filenames contain spaces and Vietnamese characters; JSON/CSV artifacts contain newlines; some files were checked out with CRLF.

Build a plan to:

1. Capture the failing command and exit status in the exact context, without logging secrets.
2. Preserve original bytes and inspect hex for BOM/CR/LF/NUL.
3. Verify file format, expected encoding, and newline policy.
4. Identify actual interpreter/engine versions.
5. Map parser boundaries across Bash → CMD/PowerShell → native/SSH.
6. Test ASCII, Unicode, spaces, and quotes **as separate groups**.
7. Measure argc/argv count, order, and values with a safe inspector.
8. Inspect native output encoding, stderr, and the terminal renderer.
9. Validate using strict decoding and format-specific JSON/CSV parsers.
10. Convert text files into a **new destination file**, without touching binaries or production originals directly.
11. Compare schema, record counts, hashes, and code points afterward.
12. Add regression tests across Windows/Linux, CI/containers, and SSH.

Explain why **only adding quotes**, **only changing code pages**, or **only converting the entire repository to LF** can target the wrong layer and make the issue worse.

**Expected learning outcome:** learners can identify and isolate **encoding/decoding, newline, and quoting** errors, inspect bytes in hex rather than relying on visual terminal output, understand BOM/UTF-8/UTF-16/legacy code pages, CRLF/LF/CR and Unix shebangs, distinguish Bash/PowerShell/CMD syntax alongside parser boundaries across SSH/CI/Docker, verify argv and output bytes, handle CSV/JSON according to format rules, perform backed-up conversions, and build evidence-based, low-impact, testable remediation runbooks.
