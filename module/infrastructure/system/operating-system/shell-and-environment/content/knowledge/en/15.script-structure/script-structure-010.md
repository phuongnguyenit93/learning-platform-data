# CRLF, LF, BOM, and Interpreter Errors

## 1. The Problem: A File Looks Right Yet Fails to Run

A Bash script has visible content like this:

~~~bash
#!/usr/bin/env bash
printf 'Hello from Bash\n'
~~~

On the development machine, <code>./hello.sh</code> runs cleanly. Once moved to Linux CI, the exact same command may fail with:

~~~text
/usr/bin/env: 'bash\r': No such file or directory
~~~

Or another file reports a similar message:

~~~text
./hello.sh: /bin/bash^M: bad interpreter: No such file or directory
~~~

In an editor, both files may appear normal. The root cause lies in **the actual bytes**: CRLF pushes a carriage return character into the interpreter name; a BOM at the start of the file prevents the OS from recognizing the shebang. Invoking the interpreter explicitly removes some symptoms, yet remaining CR or BOM bytes in the body can still trigger other failures.

This lesson belongs to the **Script Structure** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Understanding CRLF, LF, BOM, and how interpreters read files helps you master shells, paths, quoting, environment variables, stdin/stdout, pipelines, exit codes, PATH, and running Bash/PowerShell in CI or schedulers. The goal is not merely "make the file run," but to **pinpoint the exact failing layer while keeping intended contents intact**.

After this lesson, you will be able to:

- Identify LF (<code>0A</code>), CRLF (<code>0D 0A</code>), and UTF-8 BOM (<code>EF BB BF</code>) by inspecting raw bytes.
- Explain the Unix shebang mechanism and why <code>#!</code> must sit at byte 0 for direct execution.
- Distinguish <code>bash\r</code>, <code>/bin/bash^M</code>, <code>$'\r': command not found</code>, and BOM errors.
- Understand the differences among <code>./script.sh</code>, <code>bash ./script.sh</code>, and <code>sh ./script.sh</code>.
- Diagnose and convert line endings/encoding safely without corrupting unrelated files.
- Explain how Windows PowerShell 5.1 and PowerShell 7+ differ regarding script encoding.
- Configure file conventions for editors, Git, and CI; check exit codes accurately.

## 2. Separating Three Layers: Bytes, Operating System, Interpreter

Every script launch involves three processing layers:

1. **Reading file bytes:** are BOM, encoding, CR, and LF in the right positions?
2. **Selecting the execution program:** does the shell ask the OS to execute the file directly, or launch Bash/PowerShell first?
3. **Interpreter parser:** does the chosen program parse those bytes as Bash, POSIX sh, or PowerShell?

~~~mermaid
flowchart TD
    A["Script file: encoding, BOM, newline"] --> B{"Launch command"}
    B -->|"./job.sh"| C["Unix exec: permissions + shebang"]
    B -->|"bash ./job.sh"| D["Bash invoked explicitly"]
    B -->|"pwsh -File ./job.ps1"| E["PowerShell invoked explicitly"]
    C --> F["Interpreter chosen by shebang if valid"]
    F --> G["Parser receives file contents"]
    D --> G
    E --> G
    G --> H["Execution / syntax error / exit code"]
~~~

A <code>bad interpreter</code> error happens **before Bash even reads the script lines**. Conversely, <code>$'\r': command not found</code> appears once **Bash has opened the file** and treats CR inside the code as part of a token.

Changing execute permission does not strip a BOM. Editing PATH does not remove CR bytes. Calling Bash explicitly bypasses shebang-based interpreter lookup yet does not convert CRLF to LF. Choose a fix targeting the exact failing layer.

## 3. Which Bytes Are LF and CRLF?

Common line terminators:

| Name | Hex Bytes | Escape Form | Common Context |
| --- | --- | --- | --- |
| LF – line feed | <code>0A</code> | <code>\n</code> | Unix/Linux, many repositories |
| CR – carriage return | <code>0D</code> | <code>\r</code> | Control character, part of CRLF |
| CRLF | <code>0D 0A</code> | <code>\r\n</code> | Many Windows text files |

Two files both displaying <code>OK</code> may hold:

~~~text
LF:    4F 4B 0A
CRLF:  4F 4B 0D 0A
~~~

Observe directly in Bash on Unix with <code>od</code>:

~~~bash
printf 'A\nB\n' | od -An -tx1
printf 'A\r\nB\r\n' | od -An -tx1
~~~

Corresponding bytes:

~~~text
41 0a 42 0a
41 0d 0a 42 0d 0a
~~~

An editor may render CRLF and LF as identical line breaks, yet interpreters do not necessarily ignore CR.

### 3.1. Line Endings Are Not Character Encoding

A file can be UTF-8 **without BOM** using LF; it can also be UTF-8 **without BOM** using CRLF. A UTF-16 LE file with BOM can also use CRLF. Thus "the file is UTF-8" and "the file uses LF" answer **two independent questions**.

If a script has CRLF in its shebang, asking to "convert encoding to UTF-8" while keeping CRLF **will not fix the failure**. Conversely, if Unicode characters are misread due to encoding, changing CRLF to LF alone will not fix character decoding.

## 4. What Is a BOM? Identifying by Bytes Instead of Visual Text

A **BOM** (byte order mark) is a leading byte sequence placed at the start of a file to help identify encoding. Common markers:

| Text Format | Leading Bytes |
| --- | --- |
| UTF-8 with BOM | <code>EF BB BF</code> |
| UTF-16 little-endian with BOM | <code>FF FE</code> |
| UTF-16 big-endian with BOM | <code>FE FF</code> |
| UTF-8 without BOM | No BOM prefix; first byte is file content |

For a Unix Bash script:

~~~bash
#!/usr/bin/env bash
~~~

when saved as UTF-8 **without BOM**, the opening bytes are:

~~~text
23 21 2f 75 73 72 2f 62 69 6e 2f 65 6e 76 ...
 #  !  /  u  s  r  /  b  i  n  /  e  n  v
~~~

If a UTF-8 BOM is added:

~~~text
ef bb bf 23 21 2f 75 73 72 ...
         #  !
~~~

An editor can **hide the BOM** and show a normal-looking shebang line. At the kernel level, however, the file **no longer starts with bytes <code>23 21</code>** as the shebang mechanism expects.

UTF-8 does not mandate a BOM; a BOM does not mean "more standard" or "safer." Depending on the tool, some hosts need a BOM for Unicode detection while Unix direct execution needs no BOM. Never strip BOMs indiscriminately from every file type.

## 5. How Does a Unix Shebang Work During Direct Execution?

On Unix systems supporting shebangs, a script with appropriate permissions:

~~~bash
#!/usr/bin/env bash
printf 'Running\n'
~~~

invoked via:

~~~bash
./job.sh
~~~

normally goes through:

1. The shell asks the OS to execute <code>./job.sh</code>.
2. The OS checks permissions and file format.
3. If the first two bytes are <code>#!</code>, the OS reads the interpreter path and shebang argument per system rules.
4. That interpreter is launched to execute the file.

Conditions to check:

- **File has execute permission** and path/directories/mounts permit execution.
- Shebang sits **at the very start of the file**, with no preceding BOM or characters.
- Interpreter path actually exists; if using <code>/usr/bin/env bash</code>, both <code>env</code> and Bash in PATH must be usable.
- The shebang line has no CR parsed into the program name.

Some shells fall back when the OS returns <code>ENOEXEC</code>, attempting to read the file as a shell script. That behavior depends on the shell and context, **not a guarantee that scripts lacking a valid shebang will always work**. For CI, use explicit, verified paths on the target OS.

## 6. `/usr/bin/env` Searching for `bash` with a Trailing CR Character

Suppose the file's shebang contains bytes equivalent to:

~~~text
#!/usr/bin/env bash\r\n
~~~

In the real file, <code>\r\n</code> represents bytes <code>0D 0A</code>, not four printable characters. Under many Unix shebang mechanisms, the argument passed to <code>env</code> becomes **<code>bash</code> plus the CR byte**. The system looks for that non-existent command name and reports:

~~~text
/usr/bin/env: 'bash\r': No such file or directory
~~~

How CR renders in logs depends on the <code>env</code> version, locale, and terminal: it may appear as <code>\r</code>, <code>^M</code>, or return the cursor to column 0. Inspect raw bytes instead of guessing from terminal formatting.

### 6.1. Why Fixing PATH Misses the Point

Check:

~~~bash
command -v bash
bash --version
od -An -tx1 -N 64 ./job.sh
~~~

If normal Bash is on PATH yet the end of line 1 has <code>0d 0a</code>, the issue is not missing <code>bash</code>, but **a CR byte inside the interpreter argument**. Adding Bash directories to PATH will never create a program literally named <code>bash\r</code>.

### 6.2. `env` Behavior Across Platforms

Not every Unix system places <code>/usr/bin/env</code> in the same path or supports identical long shebang options. Also distinguish missing <code>/usr/bin/env</code> from <code>env</code> running yet failing to find <code>bash\r</code>. Full error messages and raw bytes reveal which side failed.

## 7. `/bin/bash^M: bad interpreter` Errors

When a shebang uses an absolute path:

~~~bash
#!/bin/bash
~~~

yet ends in CRLF, Unix may attempt to execute an interpreter named <code>/bin/bash</code> **plus CR**:

~~~text
/bin/bash\r
~~~

Common message:

~~~text
./job.sh: /bin/bash^M: bad interpreter: No such file or directory
~~~

This differs from missing execute permission. Without the execute bit, the shell usually reports <code>Permission denied</code> before reaching shebang interpreter lookup.

Do not merely swap <code>#!/bin/bash</code> for <code>#!/usr/bin/env bash</code> while leaving CRLF intact: CR will simply attach to <code>bash</code>. Fix **line endings**, then check permissions and the interpreter.

## 8. How Does a BOM Before the Shebang Cause Errors?

If the first three bytes are:

~~~text
ef bb bf 23 21 ...
~~~

Unix kernels normally **fail to recognize the shebang** because <code>#!</code> is not at byte 0. Depending on shell/OS:

- Direct invocation may fail with an exec format error.
- Some shells may fall back and parse the file as a script, folding the BOM into line 1's first token and reporting <code>command not found</code>.
- Launchers without fallback stop immediately.

For instance, a UTF-8 BOM file that looks like a normal shebang in an editor can produce an error like:

~~~text
line 1: $'\357\273\277#!/usr/bin/env': command not found
~~~

Do not assume all shells emit the exact same message. The key point is that **a BOM preceding <code>#!</code> shifts it out of Unix shebang recognition**.

### 8.1. BOM and CRLF Can Coexist

A file can both start with <code>ef bb bf</code> and end line 1 with <code>0d 0a</code>. Stripping only the BOM exposes <code>bash\r</code>; fixing only CRLF still leaves the shebang offset from byte 0.

Inspect **both places**: the start of the file and the end of the shebang line. Never stop investigating after fixing just one symptom.

### 8.2. UTF-16 LE Does Not Become a Bash Script via `chmod`

A UTF-16 LE file with BOM normally begins with:

~~~text
ff fe 23 00 21 00 2f 00 ...
~~~

The <code>00</code> bytes interleaved between characters signal an encoding other than UTF-8. Kernels do not parse UTF-16 shebang lines as ASCII shebangs, and Bash does not automatically convert UTF-16 into shell code. Convert the **encoding** first before checking newlines and permissions.

## 9. Does Invoking Bash Explicitly Fix Every Error?

Compare:

~~~bash
./job.sh
bash ./job.sh
sh ./job.sh
~~~

- <code>./job.sh</code>: on Unix, relies on direct execution, execute permission, and shebang.
- <code>bash ./job.sh</code>: invokes Bash explicitly; Bash opens and reads the file, **without using the file's shebang to re-select an interpreter**.
- <code>sh ./job.sh</code>: invokes <code>sh</code>, which may lack Bash-only syntax support.

Running Bash explicitly sometimes hides the shebang interpreter-selection error, yet **CRLF/BOM bytes inside the file remain**.

### 9.1. Remaining CR Characters Can Break Tokens or Keywords

In a CRLF file, Bash sees CR before LF in the script body. Depending on the line, CR can:

- Become part of a variable value or argument.
- On an otherwise blank line, form a stray command name reporting <code>$'\r': command not found</code>.
- Attach to keywords like <code>then</code>, <code>do</code>, <code>done</code>, or <code>fi</code>, causing confusing syntax errors.

Those errors indicate **Bash already started reading and parsing the file**. Changing interpreter paths or execute bits does not remove these CRs.

### 9.2. A Leading BOM Can Still Break Bash Parsing

With <code>bash ./job.sh</code>, the kernel does not parse the shebang, yet Bash still reads the contents. BOM bytes can merge into the first token of line 1 and trigger an error. Never rely on Bash ignoring a BOM; for standard Unix Bash scripts, save as **UTF-8 without BOM, LF**.

### 9.3. `sh` Is Not a Guaranteed Alias for Bash

On some Linux distros, <code>/bin/sh</code> is <code>dash</code>; elsewhere it may be Bash or another shell. If a script uses arrays, <code>[[ ... ]]</code>, <code>source</code>, or process substitution, running under <code>sh</code> fails **independently** of line endings. Verify which interpreter the script requires before editing bytes.

## 10. Inspecting Bytes on Unix Without Running the Script

For files of unknown origin, **inspect first, execute later**. A script can alter the system; reading BOM/CRLF never requires running it.

### 10.1. `od`: Inspecting the Opening Bytes

~~~bash
od -An -tx1 -N 96 './job.sh'
~~~

- <code>-An</code>: omits address offsets.
- <code>-tx1</code>: prints each byte in hex.
- <code>-N 96</code>: reads up to the first 96 bytes, usually enough to see the shebang.
- The filename is quoted to prevent word splitting or globbing.

Interpretation:

| Observed Bytes | Question to Ask |
| --- | --- |
| Starts with <code>23 21</code> | Is <code>#!</code> at byte 0? |
| Starts with <code>ef bb bf</code> | Is there a UTF-8 BOM before the shebang? |
| First line ends with <code>0d 0a</code> | Does the interpreter name carry a trailing CR? |
| First line ends with <code>0a</code> | Does the shebang use LF? |
| Starts with <code>ff fe</code> or many <code>00</code> bytes | Is this UTF-16 or binary? |

Never assume any file without a BOM is valid UTF-8. If non-ASCII characters are present, verify encoding too.

### 10.2. `sed` and `file` Give Hints, Yet Do Not Replace Byte Checks

Where <code>sed</code> supports the <code>l</code> command:

~~~bash
LC_ALL=C sed -n '1l' './job.sh'
~~~

This displays printable representations of control characters in **line 1**. CR may appear as <code>\r</code>, <code>^M</code>, or another form depending on implementation.

The <code>file</code> utility reports guesses about encoding and CRLF:

~~~bash
file './job.sh'
~~~

Treat this as heuristic metadata, **not a substitute for actual bytes**. If outputs conflict or errors are subtle, verify with <code>od</code>.

### 10.3. Checking Permissions, Interpreter, and Syntax Separately

~~~bash
ls -l './job.sh'
command -v bash
bash --version
bash -n './job.sh'
~~~

<code>bash -n</code> parses without executing ordinary commands, useful for syntax checks. Still, it **does not test kernel shebang handling** and does not prove direct execution will work. A BOM token might not even fail parsing if treated as part of a command name.

Short diagnostic checklist:

1. Is the file path right?
2. Does the file have required read/execute permissions?
3. Do the first three bytes hold a BOM?
4. Does the shebang line end in LF or CRLF?
5. Does the interpreter exist at the expected path / PATH?
6. Does the body use syntax unsupported by the selected interpreter?
7. Was the error generated by the kernel, shell, or running script?

## 11. Checking File Bytes in PowerShell

On Windows, do not read decoded text to guess raw bytes when checking for a BOM. Use .NET raw byte APIs:

~~~powershell
$path = (Resolve-Path -LiteralPath './job.sh').ProviderPath
[byte[]]$bytes = [System.IO.File]::ReadAllBytes($path)

$limit = [Math]::Min(32, $bytes.Length)
if ($limit -gt 0) {
    $head = ($bytes[0..($limit - 1)] |
        ForEach-Object { '{0:X2}' -f $_ }) -join ' '
    Write-Output "First bytes: $head"
}
~~~

This avoids <code>Get-Content</code> guessing encodings when building strings, and handles empty files cleanly without negative array indexing.

### 11.1. Detecting UTF-8 BOM

~~~powershell
$hasUtf8Bom = $bytes.Length -ge 3 -and
    $bytes[0] -eq 0xEF -and
    $bytes[1] -eq 0xBB -and
    $bytes[2] -eq 0xBF

Write-Output "UTF-8 BOM: $hasUtf8Bom"
~~~

If false, the file could be UTF-8 without BOM, UTF-16, another encoding, or binary. Never conclude "UTF-8 without BOM" from a BOM check alone.

### 11.2. Counting CRLF Pairs

~~~powershell
$crlfCount = 0
for ($i = 0; $i -lt ($bytes.Length - 1); $i++) {
    if ($bytes[$i] -eq 0x0D -and $bytes[$i + 1] -eq 0x0A) {
        $crlfCount++
    }
}
Write-Output "CRLF byte pairs: $crlfCount"
~~~

This is a **byte counter** for single-byte/UTF-8 text, not a general line parser. In binary files, <code>0D 0A</code> may just be data; in UTF-16, CR/LF bytes include interleaved <code>00</code> bytes.

### 11.3. Why `Get-Content -Raw` Is Insufficient

~~~powershell
$text = Get-Content -LiteralPath './job.sh' -Raw
~~~

This reads **decoded text**. PowerShell can strip a BOM while reading, and default encodings differ across editions. Thus <code>$text</code> cannot prove which raw bytes existed on disk. Inspecting raw bytes is the clearest way to verify <code>EF BB BF</code>, <code>0D 0A</code>, and <code>23 21</code>.

## 12. Converting CRLF/BOM to Suitable Unix Format

Before modifying anything, confirm the file is a **text script** you are permitted to edit. Some data formats require CRLF and some files intentionally embed CRLF in payloads; never run line-ending converters on binaries or signed files.

### 12.1. Making a Backup and Using `dos2unix`

If <code>dos2unix</code> is installed:

~~~bash
cp './job.sh' './job.sh.bak'
dos2unix './job.sh'
od -An -tx1 -N 96 './job.sh'
~~~

<code>cp</code> creates a backup for recovery. <code>dos2unix</code> converts DOS/Windows line endings on text files per its version rules; check docs and inspect bytes afterward to confirm how it handles BOM/Unicode.

**Mutating action:** this overwrites <code>job.sh</code> and creates <code>job.sh.bak</code>. Run only in a practice folder or on authorized files.

### 12.2. Using Perl to Replace Only CRLF Pairs

Where Perl is installed:

~~~bash
perl -pi.bak -e 's/\r\n/\n/g' './job.sh'
~~~

This replaces CRLF with LF and saves a <code>.bak</code> backup. It **does not remove a UTF-8 BOM**, so inspect the opening three bytes separately.

For a **verified UTF-8 Bash script** containing both BOM and CRLF:

~~~bash
perl -pi.bak -e 's/^\xEF\xBB\xBF// if $. == 1; s/\r\n/\n/g' './job.sh'
~~~

This handles **one file**: stripping a leading UTF-8 BOM on line 1 and converting CRLF to LF. Never apply it to UTF-16 or binary files. If intentional CRLF data exists inside payloads, edit using a format-aware tool rather than replacing blindly.

### 12.3. Verifying After Conversion

~~~bash
od -An -tx1 -N 96 './job.sh'
bash -n './job.sh'
~~~

If direct execution is required, also verify:

~~~bash
ls -l './job.sh'
command -v bash
~~~

Run <code>./job.sh</code> only after reviewing the script's source and effects. Never treat <code>dos2unix</code> returning 0 as proof the script's logic is valid or ran cleanly.

### 12.4. Preserving Standalone CRs When Needed

Replacing only <code>\r\n</code> leaves standalone CR characters untouched. Files mixing LF, CRLF, and lone CR require deciding **which are line endings and which are data**, rather than wiping every <code>0D</code> byte. If exact bytes must remain intact, adjust the reader instead.

## 13. PowerShell: Converting UTF-8 with BOM/CRLF to UTF-8 Without BOM + LF

When working on Windows to prepare a **Bash script for direct Unix execution**, the goal is typically:

- Keep valid source code and Unicode characters intact.
- Start byte 0 with <code>#!</code>, with no UTF-8 BOM.
- Use LF line endings, with no trailing CRs.
- Keep a backup before transforming.

The example below is strictly for **verified UTF-8 text files**, never UTF-16, binary, or unknown encodings:

~~~powershell
$path = (Resolve-Path -LiteralPath './job.sh').ProviderPath

# Preserve original before modifying.
[byte[]]$original = [System.IO.File]::ReadAllBytes($path)
[System.IO.File]::WriteAllBytes("$path.bak", $original)

# Strict UTF-8: throws on invalid byte sequences.
$strictUtf8 = [System.Text.UTF8Encoding]::new($false, $true)
$text = $strictUtf8.GetString($original)

# Strip leading U+FEFF if decoded from BOM.
if ($text.Length -gt 0 -and $text[0] -eq [char]0xFEFF) {
    $text = $text.Substring(1)
}

# Convert CRLF to LF without removing lone CRs.
$text = $text.Replace("`r`n", "`n")

$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText($path, $text, $utf8NoBom)
~~~

For valid UTF-8 files, this is transparent: strict decoding, stripping U+FEFF only at index 0, replacing CRLF with LF, and writing UTF-8 without BOM. Lone CR characters stay intact.

**Never run this on files not known to be UTF-8**, as the strict decoder will error on invalid bytes. Never run it on text files whose intentional CRLF data must be preserved. Because it overwrites the target file, backups and comparisons are mandatory in practice.

### 13.1. Verifying After Writing

~~~powershell
[byte[]]$after = [System.IO.File]::ReadAllBytes($path)

$hasShebang = $after.Length -ge 2 -and
    $after[0] -eq 0x23 -and $after[1] -eq 0x21

$hasBom = $after.Length -ge 3 -and
    $after[0] -eq 0xEF -and
    $after[1] -eq 0xBB -and
    $after[2] -eq 0xBF

Write-Output "Starts with #!: $hasShebang"
Write-Output "Has BOM: $hasBom"
~~~

For a Unix shebang file, expect <code>hasShebang</code> to be True and <code>hasBom</code> to be False. That checks only the **opening bytes**; also verify line endings, execute permission, and the target machine's interpreter.

### 13.2. Why Not Just Use `Set-Content`?

This command looks simple:

~~~powershell
Get-Content -LiteralPath './job.sh' |
    Set-Content -LiteralPath './job-copy.sh'
~~~

Yet it reads **text lines** and writes them back using PowerShell/cmdlet-chosen encoding and newlines. It can alter BOM, add or normalize newlines, and behave differently across editions.

When tight control over leading bytes and line endings is needed for Unix scripts, specify encoding explicitly and inspect bytes afterward. When making minor edits, a properly configured editor is also a sound choice.

## 14. Windows PowerShell 5.1 and PowerShell 7+ Read Scripts Differently

This matters whenever a team uses both Bash/Unix and Windows PowerShell machines.

### 14.1. Windows PowerShell 5.1 with Unicode Scripts

Windows PowerShell 5.1 typically assumes a **Windows ANSI code page** for certain text scripts **lacking a BOM**. When a <code>.ps1</code> file is saved as UTF-8 without BOM yet contains Vietnamese or non-ASCII characters, it can be misread.

For Windows PowerShell 5.1, **UTF-8 with BOM** is often the practical choice so the interpreter detects Unicode source cleanly. Yet that choice conflicts with **requiring the same file to begin with a Unix shebang at byte 0**.

Example:

~~~powershell
Set-Content -LiteralPath './message.ps1' -Value 'Write-Output "Xin chào"' -Encoding UTF8
~~~

In **Windows PowerShell 5.1**, <code>-Encoding UTF8</code> typically writes a file **with BOM**. That differs from PowerShell 7.

Certain Windows PowerShell 5.1 output commands such as <code>Out-File</code> or default redirection can even emit **UTF-16 LE with BOM**. Using them to generate Bash scripts without specifying encoding prevents direct execution on Unix.

### 14.2. PowerShell 7 and Later

PowerShell 7 uses **UTF-8 without BOM** by default for many text operations. With:

~~~powershell
Set-Content -LiteralPath './message.ps1' -Value 'Write-Output "Xin chào"' -Encoding utf8NoBOM
~~~

the file is saved as UTF-8 without BOM as specified.

In PowerShell 7, <code>-Encoding utf8</code> also generally means UTF-8 without BOM; when a BOM is wanted, specify <code>utf8BOM</code> on supporting versions. **Never copy that assumption to Windows PowerShell 5.1**.

On Unix, PowerShell 7 scripts can use a shebang:

~~~powershell
#!/usr/bin/env pwsh
param([string]$Name = 'World')
Write-Output "Hello, $Name"
~~~

To run directly via <code>./job.ps1</code>, the file needs <code>#!</code> at byte 0—typically **UTF-8 without BOM, LF**—along with execute permission and <code>pwsh</code> available.

### 14.3. What If One File Targets Both PowerShell 5.1 and Unix Direct Execution?

A **BOM conflict** arises:

| Requirement | Suitable Convention |
| --- | --- |
| Bash script <code>.sh</code> executed directly on Unix | UTF-8 without BOM, LF, shebang at byte 0 |
| PowerShell 7 <code>.ps1</code> executed directly on Unix | UTF-8 without BOM, LF, <code>pwsh</code> shebang |
| PowerShell 7 script run via <code>pwsh -File</code> | UTF-8, typically no BOM; test exact version |
| Windows PowerShell 5.1 with Unicode source | UTF-8 with BOM is generally more compatible |
| Batch/CMD Windows-only | CMD/code page conventions; usually CRLF |

Never claim there is **a single universal encoding optimal for every host**. For cross-platform scripts, define supported versions; consider separate entry points, standardize on PowerShell 7 where feasible, or choose compatibility based on actual content.

### 14.4. CRLF in PowerShell Does Not Mean `bad interpreter`

PowerShell on Windows generally handles both LF and CRLF in valid text files. That differs from **Unix kernels reading shebangs**. If <code>.\job.ps1</code> fails on Windows, check:

- Actual PowerShell version and encoding.
- Script syntax.
- Paths, modules, and permissions.
- Execution policy / organizational policy.
- Arguments and status of external programs.

Do not assume CRLF causes every PowerShell error. Likewise, "script execution is disabled" relates to execution policy, not CR bytes on a shebang. Check:

~~~powershell
Get-ExecutionPolicy
Get-ExecutionPolicy -List
~~~

Never disable execution policy as a workaround for encoding issues.

## 15. Git and Editors Can Reintroduce Byte Issues

### 15.1. Text Conventions by File Type in Git

Example <code>.gitattributes</code> contents (**configuration example**, not a command to apply blindly to every repo):

~~~gitattributes
*.sh   text eol=lf
*.ps1  text eol=lf
*.bat  text eol=crlf
*.cmd  text eol=crlf
*.png  binary
*.zip  binary
~~~

The main effect of <code>text eol=lf</code>/<code>eol=crlf</code> is instructing **line-ending normalization** in Git for matching files. It does not guarantee valid UTF-8 and **is not a BOM stripper**.

For <code>.ps1</code> supporting Windows PowerShell 5.1 with Unicode, BOM requires separate policy. When pipelines target only cross-platform PowerShell 7, UTF-8 without BOM + LF is convenient.

### 15.2. `core.autocrlf` Differs from `.gitattributes` and BOM

Git settings like <code>core.autocrlf=true</code>, <code>input</code>, or <code>false</code> affect line-ending conversion under their respective rules. When file-attribute rules exist, Git applies those as well.

Inside a Git repository, inspect index/working-tree line endings with:

~~~bash
git ls-files --eol -- './scripts/job.sh'
~~~

This helps diagnose, yet does not replace inspecting **actual file bytes** when shebang failures occur. Understand repo rules before introducing commits that touch every line of a file.

### 15.3. Editors: Watching Encoding and EOL Status

When editing scripts, check in your editor:

1. Is the file UTF-8, UTF-16, or another encoding?
2. Is a BOM present?
3. Are line endings LF, CRLF, or mixed?
4. Is the shebang truly on line 1 **and byte 0**?
5. Is the editor silently adding a BOM or converting line endings on save?
6. Does the diff contain unintended changes?

Never convert binaries, CRLF-required data files, or digitally signed scripts under the same blanket rule. Altering bytes breaks checksums/signatures and causes errors downstream.

## 16. Direct Execution vs. Interpreter Invocation: Which to Pick for Diagnosis?

Suppose <code>job.sh</code> fails:

| Test Method | What It Verifies | What It Does Not Prove |
| --- | --- | --- |
| <code>./job.sh</code> | Direct execute permission, shebang, interpreter, code | Does not isolate CRLF vs BOM |
| <code>bash ./job.sh</code> | Bash opens file and parses code directly | Does not test kernel shebang handling |
| <code>bash -n ./job.sh</code> | Some Bash syntax errors | Does not guarantee execution or shebang works |
| <code>od -An -tx1 ...</code> | Raw file bytes | Does not verify script functionality |
| <code>command -v bash</code> | Which Bash resolves on PATH | Does not guarantee a program named <code>bash\r</code> exists |
| <code>pwsh -File ./job.ps1</code> | Specific PowerShell reads <code>.ps1</code> | Does not test Unix execute bit/shebang directly |
| <code>./job.ps1</code> on Unix | OS honors PowerShell shebang and execute permission | Does not pin PowerShell version if PATH varies |

To avoid "fixing the wrong thing," test scripts only in controlled environments with trusted files. Inspect bytes first, then interpreter/paths, and finally run tests while measuring **stdout, stderr, and exit status** separately.

## 17. Lab: Creating Two Files with Byte Defects Yourself

The lab below is for **Bash on Unix** using standard tools like <code>printf</code>, <code>mktemp</code>, and <code>od</code>. It creates two scripts **under your control** inside a fresh temporary folder; never use scripts downloaded from the Internet.

### 17.1. Creating a CRLF File

~~~bash
lab_dir=$(mktemp -d) || exit 1
printf 'Thu muc thuc hanh: %s\n' "$lab_dir"

printf '#!/usr/bin/env bash\r\nprintf "OK\\n"\r\n' > "$lab_dir/crlf.sh"
chmod u+x "$lab_dir/crlf.sh"

od -An -tx1 -N 64 "$lab_dir/crlf.sh"
~~~

Look for bytes <code>0d 0a</code> at the end of line 1. Because the shebang specifies <code>/usr/bin/env bash</code> plus CR, compare:

~~~bash
"$lab_dir/crlf.sh"
direct_rc=$?
printf 'Direct status: %s\n' "$direct_rc"

bash "$lab_dir/crlf.sh"
explicit_rc=$?
printf 'Bash status: %s\n' "$explicit_rc"
~~~

Direct execution may fail because the interpreter name carries CR. Explicit Bash skips shebang-based interpreter lookup yet still parses CR characters on subsequent lines, so **success is not guaranteed**.

Exact exit codes vary by OS, calling shell, and interpreter error handling. Record exact observed results instead of expecting a single universal code across all machines.

### 17.2. Creating a UTF-8 BOM + LF File

Bash <code>printf</code> hex escapes let you simulate a BOM without an editor:

~~~bash
printf '\xEF\xBB\xBF#!/usr/bin/env bash\nprintf "OK\\n"\n' > "$lab_dir/bom.sh"
chmod u+x "$lab_dir/bom.sh"

od -An -tx1 -N 64 "$lab_dir/bom.sh"
~~~

Expect the opening three bytes to be <code>ef bb bf</code> followed by <code>23 21</code>. Compare:

~~~bash
"$lab_dir/bom.sh"
direct_rc=$?
printf 'Direct status: %s\n' "$direct_rc"

bash "$lab_dir/bom.sh"
explicit_rc=$?
printf 'Bash status: %s\n' "$explicit_rc"
~~~

Due to shell fallback behavior, direct execution failures differ by environment. Explicit Bash may fail on line 1's BOM-prefixed token. **Never substitute identical or differing error messages for a byte inspection.**

### 17.3. Creating a Clean Reference File

~~~bash
printf '#!/usr/bin/env bash\nprintf "OK\\n"\n' > "$lab_dir/lf.sh"
chmod u+x "$lab_dir/lf.sh"

od -An -tx1 -N 64 "$lab_dir/lf.sh"
"$lab_dir/lf.sh"
printf 'Exit status: %s\n' "$?"
~~~

With Bash and <code>env</code> properly on PATH, the clean file prints <code>OK</code> and returns 0. If the clean file still fails, check **permissions**, **`noexec` mounts**, **interpreter path**, and OS policies before blaming line endings.

Lab files remain in <code>$lab_dir</code>; clean up only after verifying it is the temp folder just created and holds nothing you need to keep. Never build delete commands with unverified variables.

## 18. Diagnosing Real-World Scenarios

### 18.1. Works with `bash script.sh` Yet Fails with `./script.sh`

Possibilities:

- File lacks execute permission.
- Shebang has CRLF, corrupting the interpreter.
- UTF-8 BOM precedes <code>#!</code>.
- Shebang points to a missing interpreter, or <code>env</code> cannot find it on PATH.
- File sits on a `noexec` mount even though readable.
- Script was written for Bash yet shebang specifies <code>sh</code> with incompatible parser rules.

**Reasonable order:** check permissions, opening bytes, end of shebang line, interpreter, and PATH; only then check syntax and script body. Never conclude a file is clean simply because `bash file.sh` avoided the shebang failure.

### 18.2. Errors Appear Only After Saving in a Windows Editor

An editor may convert UTF-8 without BOM + LF into UTF-8 with BOM + CRLF, or switch default encoding. Compare bytes before/after on a copy, inspect editor EOL/encoding settings, and check Git working-tree rules.

If both **encoding and EOL** changed, fix both. Avoid endlessly adding <code>chmod</code> or tweaking <code>#!/usr/bin/env bash</code> while leading bytes or line endings remain broken.

### 18.3. Vietnamese PowerShell Script Breaks in Windows PowerShell 5.1

If a <code>.ps1</code> script works in PowerShell 7 yet mangles Unicode characters in Windows PowerShell 5.1, check first:

- Actual version via <code>$PSVersionTable.PSVersion</code>.
- Whether the file is saved as UTF-8 with or without BOM.
- Whether Unicode strings appear directly inside source code.
- Whether an intermediate tool or interpreter reads the file.

For Windows PowerShell 5.1 with Unicode source, UTF-8 **with BOM** usually solves source decoding. If the same file must also run directly via Unix shebang, reconsider supported targets instead of toggling BOMs per run.

### 18.4. Linux CI Fails Even Though Local Terminal Works

In CI:

- The runner shell may be <code>/bin/sh</code> rather than Bash.
- Working directory may differ.
- PATH may omit Bash/pwsh at expected locations.
- Checkout may alter line endings per Git config or artifact packaging.
- Execute bits may be lost when extracting files from Git/zip/filesystems.
- Interpreter versions may differ in supported syntax.

Log **non-sensitive technical details**: shell/version, working directory, interpreter path, execute-bit status, opening file bytes, and command exit codes. Never log all environment variables since they may contain secrets.

## 19. Common Errors and Resolution Table

| Symptom | Failing Layer to Check | How to Verify |
| --- | --- | --- |
| <code>env: 'bash\r': No such file</code> | CRLF in shebang argument | <code>od</code> shows <code>0d 0a</code> at end of line 1 |
| <code>/bin/bash^M: bad interpreter</code> | CR in interpreter path | Check bytes at end of shebang |
| <code>line 1: ... command not found</code> with hidden prefix before <code>#!</code> | UTF-8 BOM not ignored during parse | Opening three bytes <code>ef bb bf</code> |
| <code>Exec format error</code> | Kernel does not recognize executable format/script | Opening bytes, shebang, executable format |
| <code>$'\r': command not found</code> | CR inside parsed Bash body | Check CRLF throughout file |
| <code>syntax error near unexpected token</code> | CR attached to keyword or wrong shell syntax | Bytes, syntax check, and interpreter |
| <code>Permission denied</code> | Execute bit, directories, ACLs, noexec | File permissions and mounts |
| <code>command not found</code> without slash | PATH lacks script directory | Use explicit path, check PATH |
| Vietnamese garbled when PowerShell 5.1 parses <code>.ps1</code> | Source encoding/BOM | Check bytes and PowerShell version |
| PowerShell script blocked by execution policy | PowerShell policy, not CRLF | <code>Get-ExecutionPolicy -List</code> |
| Script runs yet outputs garbled text | Encoding of stdout/stdin or output file | Check raw bytes and per-stream encoding |
| CI reports success despite first step failing | Exit code masked by trailing command or pipeline | Save status immediately, check each stage |

No single conversion command fixes every symptom above. First identify whether it is a **byte error**, **permission error**, **interpreter error**, or **script logic error**.

## 20. Self-Check Exercises with Answers

### Exercise 1. Reading Bytes of Two Files

File A begins with:

~~~text
23 21 2f 62 69 6e 2f 62 61 73 68 0a
~~~

File B begins with:

~~~text
ef bb bf 23 21 2f 62 69 6e 2f 62 61 73 68 0a
~~~

**Question:** Which file has the shebang at byte 0? When run directly on Unix, what risk does file B carry?

**Answer:** A starts with <code>23 21</code>, so the shebang is in the right place. B has BOM <code>EF BB BF</code> before <code>#!</code>; Unix kernels usually fail to recognize the shebang, risking execution failure or flawed fallback parsing.

### Exercise 2. Distinguishing CRLF from UTF-8 BOM

Suppose a file begins with:

~~~text
ef bb bf 23 21 2f 75 73 72 ... 62 61 73 68 0d 0a
~~~

**Question:** What issues does the file have if direct execution via Unix shebang is required?

**Answer:** There are **two distinct issues**: BOM preceding <code>#!</code>, and CRLF at the end of the shebang injecting CR into the interpreter argument. Both must be fixed once confirmed to be a UTF-8 Bash script.

### Exercise 3. Explicit Bash Invocation

~~~bash
bash './job.sh'
~~~

**Question:** When the file lacks the execute bit, can this command run? When the file has CRLF, does it fix the bytes automatically?

**Answer:** It can run if Bash can read and open the file; the script's execute bit is not required the way direct execution is. However, Bash **does not convert CRLF**, so source lines can still fail parsing.

### Exercise 4. Explaining `bad interpreter` Cause

~~~text
./job.sh: /bin/bash^M: bad interpreter: No such file or directory
~~~

**Question:** Should you reinstall Bash first?

**Answer:** Do not rush. <code>^M</code> usually represents CR; inspect shebang bytes for <code>0D 0A</code>. If Bash exists at <code>/bin/bash</code> yet no path with CR exists, fixing line endings addresses the root cause.

### Exercise 5. Distinguishing Windows PowerShell 5.1 and PowerShell 7

A <code>.ps1</code> file containing Vietnamese text, saved as UTF-8 without BOM, runs cleanly in PowerShell 7 yet mangles characters in Windows PowerShell 5.1.

**Question:** Which hypothesis should you check first? Should you convert all files to UTF-8 BOM?

**Answer:** Check source encoding and PowerShell version. For Windows PowerShell 5.1, a BOM helps detect UTF-8; yet do not convert the entire repository because Bash/Unix shebangs break if a BOM precedes <code>#!</code>.

### Exercise 6. Choosing an Inspection Tool

You need to determine whether <code>script.sh</code> starts with <code>EF BB BF</code>, yet the script may contain dangerous operations.

**Question:** Should you run <code>./script.sh</code>, <code>bash -n script.sh</code>, <code>od</code>, or <code>grep</code> first?

**Answer:** Use a byte-reading tool like <code>od</code> first. Never execute contents just to inspect for a BOM.

### Exercise 7. Fixed CRLF Yet Retained BOM

You ran a tool replacing only <code>\r\n</code> with <code>\n</code>, and direct execution still fails at the shebang.

**Question:** What step might still be missing?

**Answer:** Check the opening three bytes; if BOM <code>EF BB BF</code> remains, the kernel still does not see <code>#!</code> at byte 0. Also check permissions and interpreter.

### Exercise 8. Diagnosing CI

A job runs:

~~~bash
./scripts/check.sh
printf 'Job finished\n'
~~~

<code>check.sh</code> has CRLF and the first command fails, yet the final log still prints <code>Job finished</code>.

**Question:** Can you conclude the job succeeded? What should change?

**Answer:** No. The trailing <code>printf</code> runs after the failure and exits 0, masking the real status. Capture/check <code>check.sh</code>'s exit status immediately, fix CRLF on the right file, and define CI failure conditions.

### Exercise 9. Converting a Trusted File

A UTF-8 Bash file has both BOM and CRLF. You want to prepare it for Linux.

**Task:** Describe a safe workflow.

**Suggested Answer:** verify file/encoding → backup → inspect bytes → strip BOM and convert CRLF on eligible text file → verify bytes show <code>23 21</code> with no CR at shebang end → Bash syntax check → verify interpreter/execute bit → test in controlled environment → inspect exit code.

## 21. Pre-Repository and Pre-CI Script Checklist

1. **Right script type?** Bash, POSIX sh, PowerShell 5.1, or PowerShell 7+?
2. **Confirmed encoding?** UTF-8 without BOM, UTF-8 BOM, UTF-16, or another code page?
3. **Line endings match target?** LF, CRLF, or data-specific rules?
4. **Unix shebang truly at byte 0?** No BOM or whitespace before <code>#!</code>.
5. **No CR at shebang line end?** Inspect bytes <code>0D 0A</code> when interpreter errors occur.
6. **Interpreter exists and matches version?** Check <code>/bin/bash</code>, <code>env</code>, <code>pwsh</code>, PATH.
7. **File/directory permissions permit execution?** Execute bit, ACLs, mounts, and OS policies.
8. **Direct execution or explicit interpreter?** The two paths verify different preconditions.
9. **Avoided parsing untrusted files?** Inspect bytes/metadata first.
10. **Backed up before transforming?** Avoid modifying binaries or intentional CRLF files.
11. **Editor and Git rules aligned?** Prevent silent EOL/BOM rewriting.
12. **Checked Windows PowerShell 5.1 separately?** BOM-less Unicode source can mis-decode.
13. **Checked stdout, stderr, and exit status?** Never treat printed text as proof of success.
14. **Tested on target host?** CI runners, schedulers, containers, Windows, and Linux can differ.
15. **Tested edge cases?** Empty files, simultaneous BOM+CRLF, mixed LF, spaced paths, missing interpreter.

---

**Summary:** **LF/CRLF describe line-ending bytes; BOM describes an encoding signature; the shebang identifies the interpreter when Unix runs a script directly.** These concepts are independent yet can combine to produce failures. For Unix Bash scripts meant to run directly, **UTF-8 without BOM + LF**, a shebang at byte 0, and proper execute permissions form the reliable baseline. On Windows PowerShell 5.1, UTF-8 with BOM may be required for Unicode source, whereas PowerShell 7 favors UTF-8 without BOM. Inspect bytes before fixing, convert only appropriate files/encodings, and verify interpreter and exit codes afterward; never alter PATH, permissions, or execution policies to mask encoding and line-ending defects.
