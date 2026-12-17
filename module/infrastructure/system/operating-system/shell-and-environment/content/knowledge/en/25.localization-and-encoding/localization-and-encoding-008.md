# CRLF, LF, and Data Through Pipelines

## 1. Why Do Two Identical-Looking Lines Behave Differently Through a Pipeline?

Imagine you have two text files that both display:

~~~text
alpha
beta
~~~

One file was created on Linux with **LF**, and the other was created by a Windows application with **CRLF**. Opened in an editor, they may look identical. Yet in the actual files, the bytes differ:

~~~text
LF:
61 6C 70 68 61 0A 62 65 74 61 0A
 a  l  p  h  a LF  b  e  t  a LF

CRLF:
61 6C 70 68 61 0D 0A 62 65 74 61 0D 0A
 a  l  p  h  a CR LF  b  e  t  a CR LF
~~~

If a line-reading program strips only byte <code>0A</code> and leaves <code>0D</code> intact, the first line from the CRLF file becomes the string **<code>alpha\r</code>**, not <code>alpha</code>. Consequently:

- String comparisons against <code>alpha</code> can fail.
- A path variable may hold an invisible trailing CR character.
- An end-of-line anchored regex may fail to match as expected.
- A CSV report may contain extra blank lines or CRs inside values, depending on the library.
- A Bash script using CRLF can fail to execute because CR sits on the shebang line.

Crucially, **pipelines do not automatically “fix” newlines**. When two native programs connect via a Unix pipe, the pipe transports **bytes**; yet whenever a command or shell introduces a **line reader, text decoder, or re-encoder**, data can change. There is no universal rule that “pipes always preserve CRLF” or “pipes always convert CRLF to LF” without knowing *who* reads, processes, writes, and on which runtime.

This lesson belongs to the **Localization and Encoding** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module aims to master shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, exit codes, and safe, testable automation while distinguishing Bash from PowerShell. Within that scope, **“CRLF, LF, and Data Through Pipelines”** explains how **line terminators**, **byte encodings**, and **inter-process streams** interact in scripts and command-line tools.

**Learning objectives:**

1. Distinguish CR (<code>0D</code>), LF (<code>0A</code>), CRLF (<code>0D 0A</code>), and final lines lacking a terminator.
2. Understand that EOL (end of line) and encoding are **two independent dimensions**.
3. Distinguish byte-transporting native pipes from text/object processing layers in shells and applications.
4. Inspect exact bytes using <code>od</code>, <code>xxd</code>, <code>Format-Hex</code>, or byte-reading APIs.
5. Handle CRLF safely in Bash, CMD, PowerShell, and line-oriented utilities.
6. Avoid unintended newline changes when reading/writing CSV, JSON, logs, or signed/hashed data.
7. Configure Git and CI so LF scripts are not checked out as CRLF or churned in diffs.
8. Diagnose each pipeline layer and design controlled conversions without corrupting binary data.

## 2. What Are CR, LF, and CRLF?

| Control character | Name | Unicode code point | Byte in UTF-8/ASCII | Common escape |
| --- | --- | --- | --- | --- |
| CR | Carriage Return | U+000D | <code>0D</code> | <code>\r</code> |
| LF | Line Feed | U+000A | <code>0A</code> | <code>\n</code> |
| CRLF | CR followed by LF | U+000D U+000A | <code>0D 0A</code> | <code>\r\n</code> |

Historically CR and LF come from typewriter/teletype paper-feed and carriage mechanics, yet when handling modern files, what matters is the **line-ending convention of the format and software**:

- On Unix/Linux systems, text files typically use **LF**.
- On Windows, many tools and storage conventions typically use **CRLF**.
- Not **every** file on Windows is CRLF, and not **every** file on Linux is LF. IDEs, Git, runtimes, and file formats may deliberately pick another EOL.
- Some legacy formats use lone CR; specific protocols mandate exact EOLs.

### 2.1. “Has two lines” differs from “has exactly two LF bytes”

Consider three strings:

~~~text
A: "red\nblue\n"
B: "red\nblue"
C: "red\nblue\n\n"
~~~

- **A** has two text segments and ends with LF.
- **B** has two text segments yet **no trailing terminator at EOF**.
- **C** has an extra **empty line terminated by LF**.

Many viewers display them similarly, yet <code>wc -l</code> on Unix generally **counts LF bytes**, not the reader's intuitive “visible line count”. Thus A has 2 LFs, B has 1 LF, and C has 3 LFs. With CRLF, each terminator contains **one LF**, so <code>wc -l</code> usually returns the same count as the equivalent LF version.

### 2.2. A lone CR can be display data, not an EOL

In a terminal or progress display, CR can be used to **return the cursor to the start of the line** and overwrite displayed text:

~~~text
Progress 10%\rProgress 20%\rProgress 100%\n
~~~

A log capture may preserve these CR bytes. Replacing **every** CR with LF turns progress updates into many separate lines, misrepresenting the original structure. Deleting **every** CR can alter data that was not designed around CRLF.

**Rule:** convert newlines only when you know CR acts as a **line terminator**, not payload content in the format or protocol.

## 3. Encoding and Newlines Are Two Distinct Layers

Newlines define how **lines are separated**; encoding defines how **characters become bytes**. Both affect the file yet are independent properties.

Examples with characters <code>A</code>, <code>CR</code>, and <code>LF</code>:

| Encoding / representation | How “A” followed by CRLF is stored |
| --- | --- |
| UTF-8 without BOM | <code>41 0D 0A</code> |
| UTF-8 with BOM | <code>EF BB BF 41 0D 0A</code> |
| UTF-16 little-endian with BOM | <code>FF FE 41 00 0D 00 0A 00</code> |
| UTF-16 big-endian with BOM | <code>FE FF 00 41 00 0D 00 0A</code> |

That is why **searching for bytes <code>0D 0A</code> in a file is not always enough to find all line boundaries**. In UTF-16LE, code units appear as <code>0D 00 0A 00</code>. A tool assuming UTF-8 input will misparse UTF-16 or see interleaved NUL bytes.

### 3.1. A UTF-8 file can use CRLF or LF

Two files with identical Vietnamese text can share UTF-8 encoding while differing in newlines:

~~~text
UTF-8 + LF:   encoded character bytes ... 0A
UTF-8 + CRLF: encoded character bytes ... 0D 0A
~~~

Never call CRLF an “encoding”, and never call UTF-8 a “line ending type”. When debugging, identify **independently**:

1. Encoding: UTF-8, UTF-16LE, or another code page?
2. EOL: LF, CRLF, lone CR, or mixed?
3. BOM: present or absent?
4. Is there a trailing newline at EOF?
5. Do read/write text commands perform conversions?

### 3.2. Files with a BOM differ from files without a BOM

A BOM marks encoding at the start of certain files. The UTF-8 BOM is <code>EF BB BF</code>; it is neither CR nor LF.

Some parsers strip BOMs automatically, while others treat it as a `U+FEFF` character at the start of the first line. Thus, even after fixing CRLF properly, a CSV header or shebang can still fail if the file carries an unsupported BOM.

**Never blame every first-line error on CRLF.** Check BOM and encoding as well.

### 3.3. Strings and bytes are not equivalent

Inside a program, a string may contain a single <code>\n</code> character, yet when writing a text file, a library may:

- Keep LF as is.
- Translate LF to CRLF per runtime/platform text mode.
- Write UTF-8 or UTF-16 per chosen encoding.
- Add or omit a BOM.
- Append a trailing terminator when calling a “write line” API.

Never assume a string value seen in a debugger equals the exact bytes on disk. To be sure, **read the file back as bytes**.

## 4. Data Flow: Bytes, Decode, Line Handling, Encode

Real pipelines can span multiple layers:

~~~mermaid
flowchart LR
    A["File/producer has CRLF bytes"] --> B["Read bytes"]
    B --> C{"How does the app handle it?"}
    C -->|Preserve bytes| D["Write bytes unchanged"]
    C -->|Decode to text| E["In-memory text/strings"]
    E --> F{"Split lines or normalize EOL?"}
    F -->|No| G["Re-encode with chosen config"]
    F -->|Yes| H["Produce new content / new EOL"]
    H --> G
    D --> I["stdout/file/pipe"]
    G --> I
~~~

Key point: **pipes are transport channels**, while **producing/consuming programs can generate new byte representations**. A plain pipe does not “heal” CRLF, yet if producers or consumers work line-by-line, they can **strip CR, append LF, normalize Unicode, or switch encodings**.

### 4.1. Native Unix pipes typically transport raw bytes

When connecting native programs with <code>|</code> in Bash/Unix:

~~~bash
producer | consumer
~~~

The OS passes a byte stream between producer stdout and consumer stdin. **There is no inherent record/line framing at the pipe layer**: one <code>write</code> call may arrive across multiple reads; write boundaries do not map 1:1 to read boundaries.

If bytes change, check:

- Did the producer emit CRLF or LF?
- Did the shell invoke a **builtin** or output path that transformed text?
- Did the consumer use a line reader or text-mode API?
- Is an intermediate filter like <code>tr</code>, <code>awk</code>, <code>sed</code>, or <code>iconv</code> present?
- Was the final output written in text mode or binary mode?

### 4.2. stdout, stderr, and stdin can differ

A program may write **stdout** with LF for machine data while writing **stderr** with CR for progress updates. In a normal Unix pipeline:

~~~bash
producer | consumer
~~~

only producer **stdout** connects to consumer stdin. Stderr travels separately unless redirected:

~~~bash
producer 2>&1 | consumer
~~~

Merging streams can inject error/progress lines (including CRs) into parsed data. When debugging newlines, inspect **each stream** before choosing conversions, rather than checking only a combined log file.

### 4.3. There is no “one read = one line”

A consumer may receive a buffer chunk splitting right between <code>0D</code> and <code>0A</code>—CR arrives in read 1 and LF in read 2. Custom protocol parsers must maintain state across reads; never assume CRLF always lands inside one buffer.

Across network streams, named pipes, and inter-process pipes, this matters too. Use a reliable line-reading library for text; if writing a custom parser, handle terminators split across chunks.

## 5. Inspect Bytes Instead of Guessing from Editors

### 5.1. Creating two small files in Bash/Linux/macOS

Practice only inside a test directory you own:

~~~bash
lab_dir=$(mktemp -d) || exit 1
printf 'alpha\nbeta\n'   > "$lab_dir/lf.txt"
printf 'alpha\r\nbeta\r\n' > "$lab_dir/crlf.txt"

printf 'LF bytes:\n'
od -An -tx1 "$lab_dir/lf.txt"

printf 'CRLF bytes:\n'
od -An -tx1 "$lab_dir/crlf.txt"
~~~

You will typically see:

~~~text
LF:
 61 6c 70 68 61 0a 62 65 74 61 0a

CRLF:
 61 6c 70 68 61 0d 0a 62 65 74 61 0d 0a
~~~

Here <code>printf</code> deliberately writes ASCII bytes containing CR/LF. <code>od</code> displays hex without trying to “redraw” text. <code>lab_dir</code> is an isolated directory created via <code>mktemp -d</code> so project files remain untouched.

### 5.2. Using `xxd` if installed

~~~bash
xxd -g1 "$lab_dir/crlf.txt"
~~~

<code>xxd</code> displays offsets, hex bytes, and ASCII; not every Unix host installs it. If absent, <code>od</code> is usually available.

### 5.3. Inspecting directly in Windows PowerShell

~~~powershell
# Read only files you created or control.
Format-Hex -Path 'C:\Temp\example.txt'
~~~

<code>Format-Hex</code> reveals real file bytes independently of editor EOL display. For sensitive data, **never print full hex dumps** to shared logs: hex still reveals file contents.

To verify via .NET APIs:

~~~powershell
$bytes = [System.IO.File]::ReadAllBytes('C:\Temp\example.txt')
[BitConverter]::ToString($bytes)
~~~

This reads **the entire file into memory**. For huge files, prefer streaming/hex tools instead of loading every byte into RAM.

## 6. Commands That Easily Deceive the Human Eye

~~~bash
cat "$lab_dir/lf.txt"
cat "$lab_dir/crlf.txt"
~~~

Both outputs can look nearly identical in a terminal. CR may simply return the cursor to column 0; editors may also normalize visual display.

### 6.1. `cat -v` shows `^M`, yet is not a hex dump

On many Unix implementations:

~~~bash
cat -v "$lab_dir/crlf.txt"
~~~

you may see:

~~~text
alpha^M
beta^M
~~~

<code>^M</code> is <code>cat -v</code>'s visual notation for the **CR character**, not two literal characters <code>^</code> and <code>M</code> stored in the file. Behavior of <code>cat</code> flags can differ across platforms; for hard cases, rely on <code>od</code> or a byte reader.

### 6.2. `grep`, `sort`, `uniq`, and `wc` may read “lines” differently than expected

Some Unix tools split lines on LF while **keeping CR** at the end of each CRLF line's text:

- <code>grep</code> substring match for <code>alpha</code> may still succeed.
- Anchored regex <code>^alpha$</code> may **fail to match** <code>alpha\r</code> if the matcher sees CR as the last character before LF.
- <code>sort</code>/<code>uniq</code> may treat <code>alpha</code> and <code>alpha\r</code> as two distinct values.
- <code>wc -l</code> typically counts LF, so it does not tell CRLF apart from LF.

Never rely on <code>wc -l</code> alone to identify a file's EOL, and never infer from “`grep` found it” that the file is normalized.

### 6.3. Terminal wrapping is not a newline

A terminal **visually wraps** long lines even when the byte stream has no LF. Conversely, a line containing CR can overwrite itself on a single visual row.

Separate terminal **visual lines** from **line terminators** in the byte stream. When in doubt, use a byte dump as ground truth.

## 7. Bash `read`: Why Does a Variable Keep CR After “Reading a Line”?

In Bash, a common line-reading loop is:

~~~bash
while IFS= read -r line; do
    printf 'Read: <%s>\n' "$line"
done < "$lab_dir/crlf.txt"
~~~

Conceptually, the <code>read</code> builtin waits for LF (<code>\n</code>) as its default delimiter. It **strips the LF delimiter**, yet **does not automatically remove a CR immediately preceding LF**. For a CRLF file, <code>line</code> holds <code>alpha\r</code> and <code>beta\r</code>.

### 7.1. Why are both `IFS=` and `-r` essential?

~~~bash
IFS= read -r line
~~~

- <code>IFS=</code> before <code>read</code> preserves leading/trailing whitespace instead of letting word splitting trim it.
- <code>-r</code> prevents <code>read</code> from interpreting backslashes as escapes by default.
- Neither option **automatically converts CRLF to LF**.

A bare <code>while read line</code> missing <code>IFS=</code>/<code>-r</code> alters whitespace and backslashes, masking CRLF bugs behind other text mangling.

### 7.2. Seeing CR by printing an escaped representation

~~~bash
while IFS= read -r line; do
    printf 'Raw Bash value: %q\n' "$line"
done < "$lab_dir/crlf.txt"
~~~

Bash's <code>printf '%q'</code> prints strings in shell-reusable escaped form, e.g.:

~~~text
Raw Bash value: $'alpha\r'
Raw Bash value: $'beta\r'
~~~

Exact escape syntax can vary by Bash version and content. This displays **variable values**, not a hex dump of the original file; to prove raw bytes, run <code>od</code> on the source file or stdout stream.

### 7.3. Strip a single trailing CR only if that matches the file contract

Once input is confirmed as **LF or CRLF text lines** and you want <code>line</code> without trailing CR:

~~~bash
while IFS= read -r line || [[ -n $line ]]; do
    line=${line%$'\r'}
    printf 'Normalized line: <%s>\n' "$line"
done < "$lab_dir/crlf.txt"
~~~

Explanation:

1. <code>read -r</code> reads text and strips the LF delimiter if present.
2. <code>${line%$'\r'}</code> uses Bash parameter expansion to **remove a single trailing CR if present**.
3. If a line is LF-only, with no trailing CR, it stays untouched.
4. <code>|| [[ -n $line ]]</code> handles trailing text at EOF **lacking a final newline** (when non-empty).

**Limitation:** this strips a trailing CR even if that CR was **meaningful payload** in a non-CRLF format. Apply only when the input format is confirmed.

### 7.4. A final line without LF differs from a trailing blank line

The loop:

~~~bash
while IFS= read -r line; do
    ...
done < file.txt
~~~

can **skip the final text segment lacking an LF** because <code>read</code> returns non-zero at EOF even after populating <code>line</code> partially. Using:

~~~bash
while IFS= read -r line || [[ -n $line ]]; do
    ...
done < file.txt
~~~

retains the remaining final segment. Yet it still does not turn Bash into a NUL-safe or binary parser: Bash variables **cannot hold NUL bytes inside strings**.

### 7.5. Why avoid `for word in $(cat file)`?

~~~bash
# Do not use this to read text lines:
for word in $(cat file.txt); do
    printf '%s\n' "$word"
done
~~~

Command substitution strips trailing LFs; unquoted expansion triggers **word splitting and globbing**. Lines, spaces, and special characters are corrupted. Use <code>IFS= read -r</code> or a format-aware tool instead.

## 8. Pipeline Normalization: Removing CR in the Right Place

A common task is converting CRLF to LF for text files.

### 8.1. Using a dedicated tool

When <code>dos2unix</code> is installed:

~~~bash
# Run only on test copies, never directly on unbacked production data.
cp "$lab_dir/crlf.txt" "$lab_dir/converted.txt"
dos2unix "$lab_dir/converted.txt"
od -An -tx1 "$lab_dir/converted.txt"
~~~

Keep in mind:

- <code>dos2unix</code> is not installed on every host.
- Modes vary by input encoding and flags.
- It modifies files in place by default; check docs and test on copies to protect originals.
- **Never** run it blindly across an entire repository without filtering file types: binary and text files differ.

### 8.2. Line-by-line conversion in Bash

For inputs confirmed as NUL-free LF/CRLF text files:

~~~bash
input="$lab_dir/crlf.txt"
output="$lab_dir/normalized.txt"

while IFS= read -r line || [[ -n $line ]]; do
    line=${line%$'\r'}
    printf '%s\n' "$line"
done < "$input" > "$output"
~~~

**Changes actively made by this script:**

- Strips one trailing CR from each read segment if present.
- Writes **LF** as terminator for **every segment read**, including a final segment that originally lacked LF.
- Does not preserve every exact byte if the file diverges from this text convention.

When **trailing EOF newline matters** (signed files, byte-exact fixtures, formats forbidding trailing newlines), do not use this script as “lossless conversion”. Use byte-level tooling or libraries preserving EOF terminator state.

### 8.3. Using `sed` to strip CR before LF

In **GNU `sed`**, a common pattern is:

~~~bash
sed 's/\r$//' "$lab_dir/crlf.txt" > "$lab_dir/normalized-sed.txt"
~~~

This replaces CR at the end of a **logical line** per GNU `sed`'s handling of <code>\r</code>. Do not assume every <code>sed</code> implementation interprets regex <code>\r</code> identically, especially when POSIX portability is required.

In cross-Unix scripts, verify the target OS's <code>sed</code> or choose a tool with an explicit contract. Never apply arbitrary byte-level regexes to binary files.

### 8.4. Why can `tr -d '\r'` be wrong?

~~~bash
# Warning: deletes EVERY CR, not just trailing line-ending CR!
tr -d '\r' < input.txt > output.txt
~~~

This **deletes every CR** in the stream, including lone CRs used for progress bars, CRs inside data fields, or special format markers. On simple CRLF text it happens to work, yet it is not semantically safe across arbitrary formats.

When the goal is “convert **CRLF** to **LF**”, line/byte-boundary-aware conversion is far more reliable than deleting all CR bytes.

## 9. When Pipes Do Not Preserve Bytes Because a Program Rebuilds Output

### 9.1. `cat` vs. a line-reading tool

On Unix, running:

~~~bash
cat "$lab_dir/crlf.txt" | od -An -tx1
~~~

<code>cat</code> in ordinary usage passes file bytes straight to stdout, so <code>od</code> reveals the original CRLF bytes.

In contrast:

~~~bash
while IFS= read -r line; do
    printf '%s\n' "$line"
done < "$lab_dir/crlf.txt" | od -An -tx1
~~~

behaves differently **depending on whether the script strips CR**. <code>read</code> removes LF and <code>printf '%s\n'</code> appends a new LF. If <code>line</code> retained trailing CR, output stays CRLF; if parameter expansion stripped CR, output becomes LF.

Takeaway: **pipes do not decide newlines**; the commands generating stdout do.

### 9.2. `read` and `echo` do not guarantee lossless preservation

<code>echo</code> has historical/implementation quirks with escapes and strings starting with <code>-</code>. For consistent output, prefer:

~~~bash
printf '%s\n' "$line"
~~~

Yet <code>printf '%s\n'</code> still **emits a new LF**, whether input ended in CRLF, LF, or no newline at all. Decide whether you need **normalized text** or a **byte copy** before using it.

### 9.3. Consumers may treat CR as part of a key

Suppose a script runs:

~~~bash
while IFS= read -r key; do
    case "$key" in
        alpha) printf 'match alpha\n' ;;
        *)     printf 'not matched\n' ;;
    esac
done < "$lab_dir/crlf.txt"
~~~

With CRLF input, <code>key</code> is <code>alpha\r</code>, missing the <code>alpha</code> branch. If the format is confirmed CRLF text, strip the trailing CR as shown earlier before comparing.

A similar bug hits when a <code>filename</code> variable is read from a CRLF list with an invisible CR: opening <code>report.csv\r</code> differs from opening <code>report.csv</code>. Never assume “file exists yet command says not found” is always a permissions or PATH bug; inspect the **bytes of the input value**.

## 10. Unix Shell Scripts with CRLF: Shebang Errors and `^M`

A script meant to run on Unix:

~~~bash
#!/usr/bin/env bash
printf 'hello\n'
~~~

If saved with CRLF, line 1 ends with bytes <code>0D 0A</code> instead of <code>0A</code>. When the OS parses the shebang or the shell parses the body, CR may be interpreted as **part of the interpreter name/argument or a token**.

Typical error messages depending on content and OS:

~~~text
/usr/bin/env: 'bash\r': No such file or directory

or

/bin/bash^M: bad interpreter
~~~

Error text varies across shells and OSes, yet this pattern strongly signals checking EOL.

### 10.1. Never try to fix a CR bug by toggling executable permissions

~~~bash
od -An -tx1 -N 48 ./script.sh
~~~

If you see <code>0d 0a</code> at the end of the shebang, fix EOL. Running <code>chmod +x</code> changes only execute permissions; it **never removes CR**.

Running <code>bash script.sh</code> directly instead of <code>./script.sh</code> bypasses OS shebang parsing, yet CRs on subsequent lines can still break commands. That is not a real fix for CRLF scripts.

### 10.2. Use LF for scripts executed on Unix

A common repository policy:

~~~gitattributes
*.sh text eol=lf
~~~

For Bash scripts deployed to Linux, LF prevents CRs from leaking into shebangs and shell tokens. The Git section below explains **working tree** vs. **index** behavior; adding a rule alone does not automatically rewrite existing working-tree bytes on disk.

### 10.3. Text edited on Windows does not have to be CRLF

Modern Windows editors handle LF cleanly, so you do not have to save CRLF merely because you develop on Windows. Conversely, many Windows/CMD tools accept either LF or CRLF depending on API; follow the tool's contract rather than the myth “Windows requires CRLF everywhere”.

## 11. Windows CMD: File Reading and Pipes Are Not Guaranteed Byte Copies

In CMD, reading a text file with <code>type</code> and piping it looks like “passing the raw file”:

~~~cmd
type example.txt | findstr /C:"alpha"
~~~

However:

- <code>type</code> is a CMD command with specific file reading/display behavior.
- <code>findstr</code> is a **line/text search tool** with its own encoding, regex, line-terminator, and length limits.
- Console **code pages** and decoding rules can affect visible output.
- CMD pipes pass streams across command contexts without guaranteeing identical file encoding assumptions on both sides.

**Never** use that command to prove byte-for-byte equality. To verify CRLF, use <code>Format-Hex</code> or a PowerShell byte reader rather than inspecting visually.

### 11.1. `FOR /F` is not a lossless line reader

Batch example:

~~~bat
@echo off
setlocal DisableDelayedExpansion

for /F "usebackq delims=" %%L in ("example.txt") do (
    echo(%%L
)

endlocal
~~~

<code>FOR /F</code> can:

- Skip blank lines.
- Skip lines matching the default <code>eol</code> character.
- Split tokens when configured with delimiters.
- Depend on code page, encoding, line-length limits, and CMD parsing.
- Drop <code>!</code> characters if delayed expansion is enabled when variables expand.

Hence, **<code>FOR /F</code> output does not prove a file lacks CRLF**. It is text after CMD's parser applied its rules.

### 11.2. CMD `echo` normally emits CRLF, yet not all stdout does

On Windows, many line-oriented commands including CMD <code>echo</code> emit CRLF. Yet a native program invoked inside CMD may emit LF, CRLF, lone CR, or binary bytes.

Never conclude “in a CMD pipe, every program outputs CRLF”. Inspect stdout at the byte level for the exact program and version.

## 12. PowerShell Pipelines: Objects, Strings, and Native Bytes

PowerShell differs from Bash/CMD in a fundamental way: **between PowerShell cmdlets, pipelines transport objects**, not raw byte streams.

~~~powershell
Get-Process |
    Where-Object { $_.CPU -gt 1 } |
    Select-Object Name, CPU
~~~

Each stage passes **process objects/`PSCustomObject`s**; there is no CRLF or LF per object until output is **formatted and written as text**.

### 12.1. Native command output can be decoded into text

When piping a native executable into a PowerShell cmdlet:

~~~powershell
# Illustrative; requires a real executable in the environment.
# native-tool.exe | ForEach-Object { $_ }
~~~

PowerShell reads native stdout and converts bytes into **string objects** per version/platform encoding and line-splitting rules. Piping further to <code>Set-Content</code> or <code>Out-File</code> **rewrites text** using cmdlet/version defaults for encoding and newlines.

That can alter CRLF, BOMs, Unicode characters, or trailing EOF newlines even though you thought you were “just piping”.

### 12.2. Native-to-native pipelines and redirection depend on version

Byte-preserving behavior for native command redirection/pipelines changed across Windows PowerShell 5.1, PowerShell 7.x, and PowerShell 7.4+. Specifically, PowerShell 7.4 added **raw byte stream preservation** when redirecting native stdout directly to a file or piping native stdout directly to another native command's stdin.

However, **do not assume every PowerShell 7.4 pipeline is byte-preserving**:

- Inserting any **PowerShell cmdlet** converts data into objects/strings.
- Using <code>Out-File</code> or <code>Set-Content</code> applies text encoding/EOL rules.
- Merging native stderr can alter stream handling.
- Different versions or host modes behave differently.

**Testing rule:** when byte preservation matters (archives, checksums, protocols, binary fixtures), test a minimal case on the **exact PowerShell version** and compare raw bytes or hashes—never judge by terminal visuals.

## 13. PowerShell: Creating and Inspecting Exact Bytes of CRLF/LF Files

In PowerShell on Windows or Unix, .NET APIs let you create test files with **explicit EOL and encoding** rather than relying on defaults.

### 13.1. Creating BOM-less UTF-8 files in a fresh temporary directory

~~~powershell
$labDir = Join-Path ([IO.Path]::GetTempPath()) (
    'eol-lab-' + [guid]::NewGuid().ToString('N')
)
New-Item -ItemType Directory -Path $labDir | Out-Null

$utf8NoBom = [Text.UTF8Encoding]::new($false)
$lfPath    = Join-Path $labDir 'lf.txt'
$crlfPath  = Join-Path $labDir 'crlf.txt'

[IO.File]::WriteAllText($lfPath,   "alpha`nbeta`n",     $utf8NoBom)
[IO.File]::WriteAllText($crlfPath, "alpha`r`nbeta`r`n", $utf8NoBom)

Format-Hex -Path $lfPath
Format-Hex -Path $crlfPath
~~~

In PowerShell double-quoted strings, backtick-<code>r</code> denotes CR and backtick-<code>n</code> denotes LF. Both files hold identical text characters yet differ in line endings; BOM-less UTF-8 removes BOM variables from the test.

### 13.2. Inspecting bytes via .NET

~~~powershell
$lfBytes   = [IO.File]::ReadAllBytes($lfPath)
$crlfBytes = [IO.File]::ReadAllBytes($crlfPath)

'LF:   ' + [BitConverter]::ToString($lfBytes)
'CRLF: ' + [BitConverter]::ToString($crlfBytes)
~~~

Output is typically:

~~~text
LF:   61-6C-70-68-61-0A-62-65-74-61-0A
CRLF: 61-6C-70-68-61-0D-0A-62-65-74-61-0D-0A
~~~

<code>ReadAllBytes</code> loads the whole file into memory, suited for small fixtures. For large files, stream chunks or use hex tools that do not load entire files into RAM.

### 13.3. `Get-Content` can strip line terminators when emitting objects

~~~powershell
$lines = Get-Content -LiteralPath $crlfPath

$lines | ForEach-Object {
    "[$_]"
}
~~~

In default line mode, <code>Get-Content</code> emits **per-line string objects** without preserving line terminators as in a raw byte stream. Seeing two strings <code>alpha</code> and <code>beta</code> **does not prove** whether the file used CRLF or LF.

To read text as a single string retaining newlines and check for CRLF:

~~~powershell
$text = Get-Content -LiteralPath $crlfPath -Raw
$containsCrLf = $text.Contains("`r`n")
Write-Output "Contains CRLF: $containsCrLf"
~~~

**Quoting lesson:** shell quoting syntax affects newline checks. In PowerShell, backtick escapes expand inside **double-quoted strings** like <code>"`r`n"</code>, not inside **single-quoted strings** like <code>'`r`n'</code>. Single quotes make <code>Contains</code> search for literal backticks, <code>r</code>, and <code>n</code> instead of CRLF.

### 13.4. `-Raw` is still not a raw byte copy

Even though <code>-Raw</code> preserves CR/LF characters after decoding, PowerShell has already **decoded bytes into a string** under its inferred encoding. With BOMs, UTF-16, or special code pages, <code>$text</code> alone does not reveal original bytes.

Writing it back via another cmdlet can change encoding, BOM, or EOL. For checksums or binary fixtures, rely on byte APIs.

## 14. Controlled CRLF-to-LF Conversion in PowerShell

### 14.1. Convert exact CRLF pairs without deleting lone CRs

When the input is confirmed **UTF-8 text** and you want only **CRLF → LF**:

~~~powershell
$source = $crlfPath
$dest = Join-Path $labDir 'normalized-lf.txt'
$utf8NoBom = [Text.UTF8Encoding]::new($false)

$text = [IO.File]::ReadAllText($source, $utf8NoBom)
$normalized = $text.Replace("`r`n", "`n")

[IO.File]::WriteAllText($dest, $normalized, $utf8NoBom)
Format-Hex -Path $dest
~~~

Under this contract, replacement touches only CRLF pairs. If input ends with CRLF, output ends with LF; if input lacks a trailing newline, this **does not append LF** like some line writers do.

**Items to verify:**

- Is the source truly UTF-8?
- Does the file have a BOM, and should it be kept?
- Are lone CRs meaningful payload that must stay untouched?
- Do newlines inside CSV quoted fields require exact byte preservation?
- Is the file small enough to load safely into memory?

If source encoding differs from assumptions, reading/writing can alter encoding or lose data even though the CRLF replacement logic looks right.

### 14.2. Normalizing CRLF, lone CR, and LF is a different transformation

~~~powershell
# ONLY when the format defines lone CR as a line terminator too.
$allNormalized = $text -replace "`r`n|`r|`n", "`n"
~~~

This is a stronger transformation that turns lone CRs into LFs. Never use it on streams where CR drives progress bars or binary/protocol bytes must stay intact.

### 14.3. Avoid turning CRLF into CRCRLF

A common bug replaces every LF with CRLF on a file already using CRLF:

~~~powershell
# Wrong if input already has CRLF: can produce CRCRLF.
$wrong = $text.Replace("`n", "`r`n")
~~~

Where input has <code>CR LF</code>, output becomes <code>CR CR LF</code>. When mixed CRLF and LF may appear, normalize CRLF pairs to LF first, then emit CRLF:

~~~powershell
$lfText = $text.Replace("`r`n", "`n")
$crlfText = $lfText.Replace("`n", "`r`n")
~~~

This intentionally leaves lone CRs alone—an **explicit policy choice**, not an accidental omission.

### 14.4. Convert critical files via copies

For production files, generated artifacts, or files held open by applications:

1. Never overwrite the source file before verifying encoding and format.
2. Convert to a copy/temp file in an authorized directory.
3. Inspect bytes and run the consuming parser.
4. Check whether hashes, signatures, or checksums must remain valid.
5. Replace the original using a safe backup/rollback workflow without disrupting running processes.

## 15. PowerShell 5.1 vs. PowerShell 7+ File-Writing Differences

Identical PowerShell scripts can emit **different bytes** depending on version:

~~~powershell
# Illustrative only; test in an isolated directory.
'hello' | Out-File -FilePath './output.txt'
'hello' > './redirected.txt'
'hello' | Set-Content -LiteralPath './content.txt'
~~~

### 15.1. Orientation table

| Behavior | Windows PowerShell 5.1 typical default | PowerShell 7+ typical default |
| --- | --- | --- |
| <code>Out-File</code> | UTF-16LE with BOM | UTF-8 without BOM |
| <code>></code> for PowerShell output | Similar to <code>Out-File</code> in standard usage | UTF-8 without BOM in common cases |
| <code>Set-Content</code> for new text files | Usually Windows ANSI/code page | UTF-8 without BOM |
| <code>Get-Content</code> | Decodes via BOM/version default | Typically assumes UTF-8, handling BOM |
| Native stdout redirect/pipeline | May pass through text conversion | Improved byte preservation in PS 7.4+ for selected native-to-native paths |

This is **orientation**, not a guarantee for every flag/format combination. <code>Append</code>, existing files, <code>-Encoding</code>, native commands, and OS can alter behavior.

### 15.2. Why is this often misdiagnosed as a CRLF bug?

A UTF-8 LF file passed through <code>Get-Content</code> and <code>Out-File</code> in Windows PowerShell 5.1 gets rewritten as **UTF-16LE**, with writer newlines. Unix tools then see interleaved NUL bytes and fail to parse.

Running <code>dos2unix</code> just because the file “doesn't look like LF” misses the root cause when encoding changed. Verify **encoding, BOM, and EOL independently**.

### 15.3. When deterministic output is required

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
[Console]::OutputEncoding
$OutputEncoding
~~~

When PowerShell passes text to native programs or decodes native stdout, these encoding settings can behave differently by version. None is a single master switch selecting CRLF or LF for all files.

Use .NET APIs with explicit <code>UTF8Encoding(false)</code> and explicit line endings in the string whenever exact output bytes matter.

### 15.4. A string without newlines can still get a trailing newline from the writer

The string <code>'hello'</code> contains no LF. Yet when a line-oriented writer outputs each object as a line, it appends a line terminator. When a format requires “no trailing newline at EOF”, use a writer honoring that contract and verify raw bytes rather than assuming the input string lacked LF.

## 16. Git: Why Does One Host See CRLF and Another See LF in the Same Repo?

Across teams mixing Windows, Linux, and macOS, Git may normalize EOLs when storing blobs in the repository or checking them out to the **working tree**. Distinguish:

- **Working tree:** file bytes on your disk, directly executed by editors and shells.
- **Index and repository blobs:** Git-managed content, often stored with normalized newlines.
- **Checkout:** Git populating the working tree per repo/machine attributes and config.

~~~mermaid
flowchart LR
    A["Editor writes working-tree file"] --> B["git add / clean conversion"]
    B --> C["Git index and repository blob"]
    C --> D["git checkout / worktree conversion"]
    D --> E["File on another machine"]
~~~

Thus a blob stored with LF in Git can still appear as CRLF in the working tree if checkout policy converts it. Because **shells execute the working-tree file on disk** rather than “the LF blob in Git”, inspect the checked-out file whenever a Bash script hits a shebang error.

### 16.1. Example `.gitattributes` by file type

~~~gitattributes
# Policy example; review per repository needs.
* text=auto

# Scripts intended for Unix: keep LF in working tree.
*.sh text eol=lf

# Windows batch scripts per team convention.
*.bat text eol=crlf
*.cmd text eol=crlf

# Never run text EOL conversion on binaries.
*.png -text
*.jpg -text
*.zip -text
~~~

These rules are **illustrative**, not mandatory for every project. For signed text fixtures or raw-byte test assets requiring exact EOL preservation, applying `text` attributes may be inappropriate.

### 16.2. `core.autocrlf` and `.gitattributes` are not one single mechanism

| Git setting | General effect |
| --- | --- |
| <code>core.autocrlf=true</code> | Normalizes EOL on add for text files and converts to CRLF on checkout per Git rules |
| <code>core.autocrlf=input</code> | Typically converts CRLF → LF on add and leaves LF on checkout |
| <code>core.autocrlf=false</code> | Disables autocrlf, yet **repo attributes can still enforce conversion** |
| <code>*.sh text eol=lf</code> | File-specific rule keeping Unix scripts as LF |
| <code>*.bin -text</code> | Disables text EOL normalization for matching files |

When teams need shared consistency, version-controlled <code>.gitattributes</code> is far clearer than expecting every developer to maintain identical global Git configs.

### 16.3. Inspecting without modifying data

~~~bash
# Run inside a Git repo; read-only status/config inspection.
git config --get core.autocrlf
git ls-files --eol -- 'scripts/build.sh'
git diff --check
~~~

In <code>git ls-files --eol</code> output, tags like <code>i/lf</code>, <code>w/crlf</code>, and <code>attr/text eol=lf</code> distinguish **index**, **working tree**, and **attributes**.

If a file is untracked or paths differ, output differs. <code>git diff --check</code> flags certain whitespace errors; it is **not** a complete encoding/EOL verifier for the entire repository.

### 16.4. Never run `renormalize` unconditionally

After changing attributes, teams sometimes evaluate renormalizing the index:

~~~bash
# Do not run blindly in a repo with uncommitted work.
git add --renormalize .
~~~

This can stage changes across many tracked files, colliding with work in progress. In this lesson **you do not need to run it**. When needed in real repos, use a branch/backup, review diffs, align on policy, run CI checks, and keep rollback ready.

### 16.5. EOL policies also affect code reviews and merges

If each contributor's editor flips CRLF/LF across entire files, diffs show thousands of changed lines, causing merge conflicts and hiding real logic edits.

Align editor settings with <code>.gitattributes</code>, standardize UTF-8/BOM policy, and inspect Git EOL status after checkout to eliminate noisy diffs. Never use ignore-whitespace flags to **silently hide** newline changes when raw bytes matter.

## 17. Some Formats and Protocols Genuinely Require CRLF

There is no universal rule that “converting every newline to LF is always right”.

### 17.1. Protocol wire formats may mandate CRLF

In line-oriented protocols such as HTTP/1.x header framing or SMTP, CRLF is part of the standardized wire format. Converting CRLF to LF before sending can break client–server communication.

Meanwhile, the HTTP client's own source code can still use LF. **Source file newlines** and **wire-protocol message terminators emitted by the program** are two independent decisions.

When building network clients, use protocol libraries instead of hand-assembling strings and replacing newlines.

### 17.2. CSV can contain newlines inside a field

CSV dialects allow quoted fields containing embedded newlines:

~~~text
id,description
1,"first physical line
second physical line"
~~~

Visually this spans three physical lines, yet a CSV parser sees **one header and one record**. Splitting on every LF via <code>while read</code> breaks the record.

If a quoted field contains CRLF, converting newlines alters field content too. For cross-platform CSV, use a dialect- and encoding-aware CSV parser rather than assuming “one LF = one row”.

### 17.3. JSON and JSON Lines are two distinct layers

Inside a JSON string, the escape <code>\n</code> is two characters in JSON text representing a newline inside the parsed value; it is **not a literal LF byte** allowed unescaped mid-string.

In JSON Lines/NDJSON, each value sits on one text line, with LF acting as the record separator per contract. Never assume every NDJSON parser accepts identical EOLs without testing.

### 17.4. Binary formats must never pass through text line processing

PNGs, ZIPs, executables, binary protocols, and byte fixtures have no concept of “CRLF lines to normalize”. Any <code>0D</code> or <code>0A</code> byte in a binary file is **payload data**.

Never use default <code>Get-Content</code>, <code>FOR /F</code>, text <code>sed</code> regexes, or <code>tr -d '\r'</code> to copy binaries. When transferring binaries in PowerShell, use a version-verified byte-preserving mechanism and check hashes.

### 17.5. Hashes, signatures, and trailing EOF newlines

These three files differ in bytes:

~~~text
A: "payload\n"
B: "payload\r\n"
C: "payload"
~~~

They hold the same logical text, yet their raw-byte hashes **differ**. This is critical for digital signatures, checksums, manifests, lockfile fixtures, and byte-comparison tests.

If a system signs **canonicalized text**, canonicalization must be an explicit shared contract between producer and verifier. Never normalize newlines after signing and expect raw-byte signatures to remain valid.

## 18. Proving Differences: Hashing and Byte Comparison

### 18.1. SHA-256 hashes raw bytes without normalizing newlines

On systems with <code>sha256sum</code>:

~~~bash
sha256sum "$lab_dir/lf.txt" "$lab_dir/crlf.txt"
~~~

In PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath $lfPath
Get-FileHash -Algorithm SHA256 -LiteralPath $crlfPath
~~~

In the earlier examples, hashes differ because raw bytes differ. Hashes do not explain **which** bytes differ; hex dumps reveal whether the difference is CRLF, BOM, or encoding.

### 18.2. `cmp` and direct byte comparison

~~~bash
cmp "$lab_dir/lf.txt" "$lab_dir/crlf.txt"
~~~

<code>cmp</code> reports the first differing byte offset and exits non-zero when files differ. In PowerShell for small files:

~~~powershell
$a = [IO.File]::ReadAllBytes($lfPath)
$b = [IO.File]::ReadAllBytes($crlfPath)

$equal = $a.Length -eq $b.Length

if ($equal) {
    for ($i = 0; $i -lt $a.Length; $i++) {
        if ($a[$i] -ne $b[$i]) {
            $equal = $false
            break
        }
    }
}

Write-Output "Byte-identical: $equal"
~~~

This loads whole files into memory, suited only to small fixtures. For large files, use streaming comparisons or hashes with explicit policies instead of loading gigabytes into RAM.

### 18.3. Comparing normalized content is a different question

Normalizing CRLF → LF before comparing asks:

> “Do both contents match **under the chosen text normalization rule**?”

Comparing original hashes/bytes asks:

> “Do both files contain **the exact same byte sequence**?”

Both checks are valuable, yet **neither replaces the other**. In test reports, state clearly whether you verified raw bytes or normalized text.

## 19. Diagnostic Table: CRLF/LF Symptoms in Real Systems

| Symptom | Possible cause | Verification |
| --- | --- | --- |
| Bash script reports <code>bad interpreter: ^M</code> | Shebang has CR before LF | Run <code>od -tx1</code> to look for <code>0D 0A</code> |
| <code>/usr/bin/env</code> says <code>bash\r</code> not found | CR sits inside shebang argument | Inspect raw bytes of line 1 |
| File looks normal, string comparison fails | Trailing CR left on value | Bash <code>printf '%q'</code> or hex dump |
| <code>grep '^alpha$'</code> misses Windows file | CR sits before LF and regex sees it | Inspect hex dump; convert EOL per format if appropriate |
| <code>wc -l</code> matches, SHA-256 differs | One is CRLF and the other LF, or BOM/encoding differs | Compare actual bytes and BOM, not line counts |
| <code>tr -d '\r'</code> garbles progress logs | Lone CR had cursor-control display meaning | Convert only CRLF when format permits |
| UTF-8 file turns into UTF-16 after PowerShell pipeline | Writer/version chose another encoding | Check <code>Format-Hex</code> and <code>$PSVersionTable</code> |
| PowerShell <code>Get-Content</code> shows identical strings, file hashes differ | Line delimiters stripped during line-mode read | Read with <code>-Raw</code> or byte APIs as appropriate |
| CMD <code>FOR /F</code> skips blank lines | <code>FOR /F</code> parser rules | Use another reader when lines must stay intact |
| Unix native pipeline changed output EOL | Upstream/downstream split lines or rewrote text | Inspect each stage with <code>od</code> |
| PowerShell pipeline altered BOM/EOL | Cmdlets converted objects/strings and rewrote file | Separate native-native from cmdlet pipelines |
| JSON/CSV import fails despite clean editor view | BOM, encoding, embedded CRLF, or wrong terminator | Inspect schema/parser and raw bytes |
| Hash changed after Git checkout | Attributes, autocrlf, or working-tree EOL | Check <code>git ls-files --eol</code> and hex |
| Pull request touches almost every line | Editor converted EOL across file | Check <code>.gitattributes</code>, editor config, diff |
| Merged stdout+stderr log has overwritten lines | Stderr progress uses lone CR | Inspect both streams separately and check bytes |
| Windows tool emits CRLF, Unix tool expects LF | Tools have different text contracts | Normalize at a controlled boundary |
| Filename/argument has odd trailing character | CR from CRLF file was not stripped on read | Print shell-escaped form and strip trailing CR if valid |
| CSV “single record” splits into many lines under `read` | Quoted field contains newline | Use a dialect-aware CSV parser |
| Protocol client rejected by server | Wire protocol mandates CRLF | Use protocol library or inspect raw bytes |
| Signed file fails verification after “formatting” | Changing newline/BOM changed signed bytes | Restore original; apply contract canonicalization |
| UTF-16 file shows interleaved NULs in UTF-8 tool | Wrong encoding decoder | Inspect BOM/bytes first; convert encoding separately |
| File lacking trailing LF gains one | Line writer appended terminator | Write text/bytes intentionally; check EOF |
| Byte <code>0D</code> inside binary deleted | Text normalization misapplied to binary | Never pass binaries through text line filters |

### 19.1. Ordered investigation workflow

1. **Identify the failing artifact and stream:** source file, stdout, stderr, pipe, or output file?
2. **Determine whether data is text or binary:** is there a schema, encoding, or EOL contract?
3. **Inspect raw bytes as early as possible:** BOM, CR/LF, EOF newline, NULs.
4. **Identify every producer/consumer:** which program emitted bytes, and which decoded text?
5. **Check runtime/OS/version:** Bash/Linux, CMD/Windows, Windows PowerShell 5.1, PowerShell 7.4+?
6. **Distinguish pipes from text reserialization:** are cmdlets like <code>Get-Content</code>, <code>Out-File</code>, or <code>ForEach-Object</code> in between?
7. **Check line parsers:** <code>read</code>, <code>FOR /F</code>, CSV parser, JSON Lines parser?
8. **Check Git attributes/config if inside a repo:** do index and working tree EOLs match?
9. **Choose the minimal conversion:** CRLF → LF only, or all newlines? Keep BOM? Keep EOF state?
10. **Test on a copy** before altering sources, registry, or entire repositories, comparing bytes and consumer tests.
11. **Verify output bytes/hashes** and business results, not merely terminal text.
12. **Document EOL/encoding policies** where both producers and consumers can enforce them.

## 20. Self-Verifying Experiments

These experiments operate solely on **test files**. Bash commands target compatible Unix/WSL/Git Bash environments; PowerShell commands target runtimes with the cited APIs. Never run conversions on production files without knowing format and ownership.

### 20.1. Experiment A: Where do CRLF and LF bytes differ?

~~~bash
printf 'one\n' > lf.txt
printf 'one\r\n' > crlf.txt

od -An -tx1 lf.txt
od -An -tx1 crlf.txt
~~~

**Expected:** LF ends with <code>0A</code>, CRLF ends with <code>0D 0A</code>. Run inside a dedicated test folder so existing files with matching names are not overwritten.

### 20.2. Experiment B: How does Bash `read` preserve CR?

~~~bash
while IFS= read -r line; do
    printf '%q\n' "$line"
done < crlf.txt
~~~

**Expected:** escaped output reveals the trailing CR. Stripping via <code>line=${line%$'\r'}</code> and re-printing removes the trailing CR.

### 20.3. Experiment C: File without an EOF newline

~~~bash
printf 'one\ntwo' > no-final-newline.txt

od -An -tx1 no-final-newline.txt
wc -l no-final-newline.txt
~~~

**Expected:** the file holds two text segments yet only **one LF byte**. <code>wc -l</code> usually returns <code>1</code>. Never equate LF count with displayed logical line count.

### 20.4. Experiment D: Lone CR differs in meaning from CRLF

~~~bash
printf 'a\rb\n' > lone-cr.txt
od -An -tx1 lone-cr.txt
~~~

**Question:** does <code>tr -d '\r'</code> preserve non-newline byte content? **Answer:** no—it deletes the lone CR that was not part of CRLF, potentially altering stream semantics.

### 20.5. Experiment E: PowerShell writing both EOL styles

Using <code>$lfPath</code> and <code>$crlfPath</code> created in section 13:

~~~powershell
[BitConverter]::ToString([IO.File]::ReadAllBytes($lfPath))
[BitConverter]::ToString([IO.File]::ReadAllBytes($crlfPath))
~~~

**Expected:** the byte arrays differ precisely at CRLF <code>0D-0A</code> vs. LF <code>0A</code>. No PowerShell or registry changes are needed to run this check.

### 20.6. Experiment F: `Get-Content` strips delimiters when emitting objects

~~~powershell
$a = @(Get-Content -LiteralPath $lfPath)
$b = @(Get-Content -LiteralPath $crlfPath)

"LF objects: $($a.Count)"
"CRLF objects: $($b.Count)"
~~~

**Expected:** both produce the same count of string objects. That **does not prove** the two files have identical bytes.

### 20.7. Experiment G: Can Git create a working-tree EOL different from the index?

Inside a repository you are authorized to inspect:

~~~bash
git ls-files --eol -- 'scripts/build.sh'
~~~

If output contains <code>i/lf w/crlf</code>, Git reports **index LF** yet **working tree CRLF**. Do not run renormalize reflexively; report the finding and inspect attributes policy first.

### 20.8. Experiment H: Does a pipeline truly preserve data?

~~~bash
cat crlf.txt | od -An -tx1
~~~

Compare against passing through an **intentional filter**:

~~~bash
tr -d '\r' < crlf.txt | od -An -tx1
~~~

On pure CRLF text, outputs differ only by CR bytes. Yet the second pipeline actively **deletes every CR**, rather than the kernel pipe normalizing EOLs. Repeat with <code>lone-cr.txt</code> to see the risky difference.

## 21. Self-Check Exercises with Guided Answers

### Exercise 1. Which bytes are CR and LF?

**Question:** in UTF-8/ASCII, what byte sequences represent LF, CR, and CRLF?

**Answer:** LF is <code>0A</code>, CR is <code>0D</code>, and CRLF is <code>0D 0A</code>. In UTF-16LE, code units encode differently (e.g., CRLF becomes <code>0D 00 0A 00</code>).

### Exercise 2. Do two identical-looking files share identical raw bytes?

**Answer:** not necessarily. An LF file and a CRLF file can look identical in an editor yet have different bytes and therefore different hashes. Use hex dumps or byte comparison.

### Exercise 3. Does `wc -l` distinguish CRLF from LF?

**Answer:** no. It typically counts LF bytes, so both CRLF and LF contribute one LF per terminator. Never infer EOL type solely from <code>wc -l</code>.

### Exercise 4. File without a trailing newline

~~~bash
printf 'first\nsecond' > data.txt
wc -l data.txt
~~~

**Answer:** usually returns <code>1</code> even though viewers show two text lines, because the file contains only one LF.

### Exercise 5. Does Bash `read` automatically strip CR in CRLF?

**Answer:** <code>read</code> with LF delimiter strips LF yet keeps trailing CR inside the variable. Use <code>printf '%q'</code> to inspect representation and strip trailing CR only when the input format permits.

### Exercise 6. Why are `IFS= read -r` important?

**Answer:** <code>IFS=</code> preserves leading/trailing whitespace; <code>-r</code> prevents backslash escaping. Neither converts CRLF to LF.

### Exercise 7. Is `tr -d '\r'` safe for progress logs?

**Answer:** not by default. It removes every CR, including lone CRs used for cursor carriage return, altering stream semantics. Confirm whether CR belongs exclusively to CRLF terminators.

### Exercise 8. Is CRLF a different encoding from UTF-8?

**Answer:** no. CRLF is a line-ending convention; UTF-8 is a character encoding. A UTF-8 file can contain CRLF, LF, or mixed line endings.

### Exercise 9. Why do shell scripts fail with `bad interpreter ^M`?

**Answer:** CR in the shebang from CRLF files can be parsed as part of the interpreter name or argument. Inspect raw bytes and save Unix scripts with LF, instead of merely toggling executable bits.

### Exercise 10. Does default `Get-Content` preserve file CRLF/LF?

**Answer:** not at the raw-byte level: the cmdlet decodes and emits per-line string objects. Use <code>-Raw</code> to preserve newline characters inside a string, or byte APIs for exact raw bytes.

### Exercise 11. Does `Get-Content -Raw` preserve a file's BOM when rewritten?

**Answer:** not guaranteed. It decodes into a string; a subsequent writer may pick a different encoding/BOM. For byte-for-byte copying, use byte-preserving APIs.

### Exercise 12. Why can `Out-File` in PowerShell 5.1 differ from PowerShell 7?

**Answer:** Windows PowerShell 5.1 defaults <code>Out-File</code> to UTF-16LE with BOM, whereas PowerShell 7+ defaults to UTF-8 without BOM. EOL also depends on writer, version, and OS.

### Exercise 13. What bug can replacing every LF with CRLF introduce?

**Answer:** if input already uses CRLF, blind replacement produces CRCRLF. Apply a clear normalization policy and verify raw bytes.

### Exercise 14. How do native pipes differ from PowerShell object pipelines?

**Answer:** native pipes transport byte streams; PowerShell cmdlets pass objects. Whenever a cmdlet decodes and re-encodes text, EOL, BOM, and EOF newlines can change. Native-to-native behavior also varies by version.

### Exercise 15. Can `FOR /F` read CSV byte-for-byte?

**Answer:** no. CMD <code>FOR /F</code> skips blank lines, applies `eol`, tokenizes, and depends on code page; CSV dialects also allow embedded newlines inside quoted fields.

### Exercise 16. If a Git blob is LF while the working tree is CRLF, which script runs?

**Answer:** shells execute the working-tree file on disk. A Bash script in the working tree can still hit shebang failures even when the repository blob uses LF.

### Exercise 17. Does `core.autocrlf=false` ignore `.gitattributes`?

**Answer:** no. Repository attributes can still enforce per-file rules like <code>text eol=lf</code> or <code>eol=crlf</code>.

### Exercise 18. May you convert CRLF to LF in a protocol requiring CRLF?

**Answer:** no when wire format mandates CRLF. Source-code newlines and network-protocol terminators emitted on the wire are two independent layers.

### Exercise 19. Is a file signature still valid after changing EOL?

**Answer:** not guaranteed. When signed over raw bytes, changing CRLF/LF, BOM, or EOF newline alters signed content. Canonicalization works only when explicitly defined prior to both signing and verification.

### Exercise 20. When should you modify a source file directly?

**Answer:** for critical files, only after verifying format, encoding, EOL, and consumer impact. Test conversion on a copy, compare bytes/hashes, test the consumer, and keep rollback ready before replacing the source; never blindly normalize binaries or live production files.

## 22. Synthesis Scenario: Linux CI Consuming a Windows-Generated List

A CI workflow on Linux receives <code>jobs.txt</code> produced by a Windows tool. Visually:

~~~text
build
test
package
~~~

Yet actual bytes are UTF-8 CRLF:

~~~text
62 75 69 6C 64 0D 0A
74 65 73 74 0D 0A
70 61 63 6B 61 67 65 0D 0A
~~~

Initial Bash script:

~~~bash
while IFS= read -r job; do
    case "$job" in
        build)   printf 'Build job\n' ;;
        test)    printf 'Test job\n' ;;
        package) printf 'Package job\n' ;;
        *)       printf 'Unknown job: %q\n' "$job" >&2 ;;
    esac
done < jobs.txt
~~~

Every line hits <code>Unknown job</code> because <code>job</code> holds a trailing CR. This is neither a <code>case</code> syntax error nor a PATH bug.

### 22.1. Layered diagnosis

1. Run <code>od -An -tx1 jobs.txt</code> on a test copy to inspect raw bytes.
2. Confirm the file is UTF-8 CRLF text rather than UTF-16LE/BOM or binary.
3. Verify whether the Windows producer intentionally wrote CRLF.
4. Define the consumer contract: job names are read one per line **without terminators**.
5. Strip **one trailing CR** before matching, preserving CR elsewhere if the data format allows.
6. Also test LF-only, missing trailing LF at EOF, blank lines, and invalid names.

### 22.2. A Bash script that validates input and returns proper exit codes

~~~bash
#!/usr/bin/env bash

input_file=${1:-jobs.txt}
failed=0

if [[ ! -r $input_file ]]; then
    printf 'Cannot read input: %s\n' "$input_file" >&2
    exit 2
fi

while IFS= read -r job || [[ -n $job ]]; do
    job=${job%$'\r'}

    case "$job" in
        build)
            printf 'Selected: build\n'
            ;;
        test)
            printf 'Selected: test\n'
            ;;
        package)
            printf 'Selected: package\n'
            ;;
        '')
            printf 'Empty job name is not allowed\n' >&2
            failed=1
            ;;
        *)
            printf 'Unknown job: %q\n' "$job" >&2
            failed=1
            ;;
    esac
done < "$input_file"

if (( failed )); then
    exit 1
fi

exit 0
~~~

**Design choices in this script:**

- <code>IFS= read -r</code> reads each text line without trimming whitespace or interpreting backslashes.
- <code>|| [[ -n $job ]]</code> handles a final line lacking a trailing newline.
- Parameter expansion removes only a trailing CR, **never** deleting CRs mid-data.
- <code>case</code> accepts only the three allowlisted job names; it never passes input to <code>eval</code>.
- Invalid lines write to stderr and trigger a nonzero exit code for CI detection.
- This is a parser for an **ultra-simple text list**, not a CSV or JSON parser.

### 22.3. Why never “fix” it with `eval`?

~~~bash
# Never execute job names read from a file as shell code:
# eval "$job"
~~~

Stripping CRLF does not make untrusted input safe. A string can still inject shell syntax, metacharacters, or command substitutions. Map allowlisted job names to **fixed** functions/commands inside the script, validate all arguments, and never execute raw input text.

### 22.4. Producing an LF artifact if downstream pipelines require it

Once the file is confirmed to be **LF/CRLF text**, write to a new output file:

~~~bash
input='jobs.txt'
output='jobs.normalized.txt'

while IFS= read -r job || [[ -n $job ]]; do
    job=${job%$'\r'}
    printf '%s\n' "$job"
done < "$input" > "$output"

od -An -tx1 "$output"
~~~

Note: this line writer **adds a trailing LF** even if the source lacked one at EOF. If the artifact requires byte identity or EOF-newline preservation, switch to a byte-level contract handler.

### 22.5. When is the CI issue truly resolved?

Consider it done only when:

- Both CRLF and LF inputs work properly.
- Wrong-encoding inputs are not silently misinterpreted.
- Blank lines and missing-EOF-newline lines have deterministic behavior.
- No command injection or secret leakage exists.
- stdout holds only expected data while stderr holds diagnostics.
- Exit status signals failures accurately.
- Git attributes on Bash scripts prevent CRLF checkout breaking shebangs.
- Any normalized artifact matches policy in bytes, hashes, and consumer tests.

## 23. Decision Matrix: When to Preserve Bytes vs. Normalize Text

| Goal | Usually appropriate approach | What to avoid |
| --- | --- | --- |
| Check whether a file is LF or CRLF | <code>od</code>, <code>Format-Hex</code>, byte reader | Looking solely at editor/terminal |
| Check if two files share identical raw bytes | <code>cmp</code>, hash/byte comparison | Comparing decoded text and assuming identical bytes |
| Count LFs in a file | <code>wc -l</code> on Unix | Treating that as proof of EOL type |
| Read CRLF lines in Bash | <code>IFS= read -r</code>, strip trailing CR if format allows | Blindly deleting all CRs in the stream |
| Keep a trailing line lacking LF | <code>read ... || [[ -n $line ]]</code> condition | Dropping trailing text at EOF |
| Write exact UTF-8 LF in PowerShell | .NET write API with explicit encoder/EOL | Relying on default <code>Out-File</code> across versions |
| Transfer binary artifacts through pipelines | Byte-preserving API/path, verify hash | Passing through text line parsing or object formatting |
| Process text via PowerShell cmdlet pipelines | Accept object/string semantics; choose explicit writer | Assuming raw bytes stay untouched |
| Convert CRLF → LF for text files | Tool/logic targeting CRLF pairs | <code>tr -d '\r'</code> on unverified data |
| Convert LF → CRLF | Normalize CRLF pairs first, then emit CRLF | Unconditionally replacing LF (creates CRCRLF) |
| Preserve multi-line CSV fields | Dialect- and encoding-aware CSV parser | Splitting records on every LF |
| Preserve HTTP/SMTP wire framing | Protocol library following CRLF spec | Arbitrarily normalizing wire format |
| Run Unix shell scripts from Windows | Git/editor keeps <code>*.sh</code> as LF | Checking out CRLF scripts and trying `chmod` |
| Sync EOLs across a Git team | <code>.gitattributes</code> and working-tree checks | Letting each dev's editor pick arbitrary EOLs |
| Modify signed/checksummed files | Keep raw bytes or official canonicalization | Reformatting before verification and expecting matching hashes |
| Debug stderr/progress output | Inspect streams separately and lone CRs | Merging stderr into structured stdout unchecked |
| Process small text fixtures | Simple bounded parser | Over-engineering complex frameworks |
| Process multi-GB binaries | Streaming byte APIs | <code>ReadAllText</code>/<code>ReadAllBytes</code> whole file |
| Convert both encoding and EOL | Two explicit steps: decode/encode + newline policy | Blaming “CRLF” without checking BOM |
| Pipeline behaves differently in PS 5.1 vs PS 7+ | Pin version, inspect bytes, specify encoding | Assuming all PowerShell pipelines behave identically |

### 23.1. Short decision tree

~~~mermaid
flowchart TD
    A["Data changed unexpectedly across pipeline?"] --> B{"Binary or text format?"}
    B -->|Binary| C["Preserve byte stream; compare hashes/bytes"]
    B -->|Text| D["Identify encoding, BOM, EOL, EOF newline"]
    D --> E{"Does producer/consumer decode or line-parse?"}
    E -->|Yes| F["Inspect line-reading rules and writer output"]
    E -->|No| G["Inspect native byte pipes and redirects"]
    F --> H{"Does format permit changing EOL?"}
    G --> H
    H -->|No| I["Keep raw bytes; choose compatible tool"]
    H -->|Yes| J["Apply minimal conversion on a copy"]
    J --> K["Compare bytes + run consumer tests"]
    C --> K
    I --> K
~~~

This tree selects the **diagnostic layer**; it does not promise a text replacement is safe for every format. Always confirm the real format before altering data.

## 24. Checklist for Controlling CRLF, LF, and Pipelines in Automation

- **Know CR/LF bytes:** CR is <code>0D</code>, LF is <code>0A</code>, CRLF is <code>0D 0A</code> in UTF-8/ASCII.
- **Separate newlines from encoding:** UTF-8, UTF-16, BOM, and CRLF/LF are distinct properties.
- **Separate line terminators from visual lines:** terminal wrapping and overwriting CRs are not LF.
- **Never infer EOL from editor UI**; inspect raw bytes when needed.
- **Remember EOF trailing newlines matter** in hashes, text parsers, and fixtures.
- **Remember <code>wc -l</code> counts LFs**, not CRLF vs. LF directly.
- **In Bash use <code>IFS= read -r</code>** when reading text lines to preserve whitespace and backslashes.
- **With Bash CRLF, check trailing CR** before comparing strings or filenames.
- **Strip only one trailing CR when format allows**, rather than deleting all CRs.
- **If EOF lacks LF**, handle trailing text explicitly when business logic requires it.
- **Never treat Bash strings as binary containers**; NUL and arbitrary bytes require byte APIs.
- **Native pipes carry bytes**, yet producers and consumers can transform data.
- **Inspect stdout and stderr separately**; stderr progress may contain CRs.
- **Never assume one read returns one line** in unframed streams.
- **PowerShell cmdlet pipelines pass objects**, which can strip original terminators during line handling.
- **Use <code>Get-Content -Raw</code> for text needing newlines**, never mistaking it for raw bytes.
- **Use <code>Format-Hex</code>/<code>ReadAllBytes</code>** for exact byte evidence.
- **Remember PowerShell 5.1 and 7+ differ in encoding defaults**; test on the target version.
- **Never assume every native-to-native pipeline across PS versions is equally byte-preserving.**
- **For strict formats, specify encoding/BOM and EOL** via explicit APIs.
- **Avoid CRCRLF** when converting LF to CRLF; normalize existing pairs intentionally.
- **Never process binary files with line-oriented text tools.**
- **For CSV, use a dialect-aware parser** when fields may contain CRLF/LF.
- **For CRLF protocols, preserve wire framing per spec**; never normalize to LF.
- **For hashes and digital signatures, preserve raw bytes or official canonicalization.**
- **Use <code>.gitattributes</code> to manage per-type EOLs**, especially LF for Unix Bash scripts.
- **Use <code>git ls-files --eol</code>** to distinguish index vs. working tree.
- **Never run repo-wide renormalize** without reviewing impact and backups.
- **Run conversions on copies**, keeping rollback for critical sources.
- **Verify outputs via bytes/hashes and consumer tests**, not merely “success” messages.
- **Avoid exposing sensitive file contents in hex dumps/logs.**
- **Document the producer/consumer contract:** encoding, EOL, BOM, EOF newline, parser, and exit status.
- **For complex data, pick layer-appropriate tools** instead of blind string replacement.

---

**Takeaway:** **CRLF** and **LF** are line-ending conventions, whereas **UTF-8/UTF-16** encode characters into bytes. Two files can look identical while differing in raw bytes due to <code>0D</code>, BOM, encoding, or EOF newlines. Native pipes transport byte streams; **data changes occur when producers or consumers decode, split lines, mutate strings, or rewrite text**, not from some universal “auto-newline-normalizing pipe”. In Bash, <code>IFS= read -r</code> can retain trailing CRs from CRLF lines; in PowerShell, object pipelines, encoding defaults, and writers can drop terminators or alter bytes across versions. To fix reliably, **identify the format, inspect raw bytes, apply the minimal conversion on a copy, and verify with bytes/hashes alongside real consumer results**. Never blindly normalize newlines in binaries, wire protocols, complex CSVs, or digitally signed artifacts.
