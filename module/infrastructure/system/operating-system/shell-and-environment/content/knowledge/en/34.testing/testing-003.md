# Testing Paths with Spaces, Special Characters, or Unicode

A script that handles `report.txt` cleanly can fail when given `Báo cáo quý 1.txt`, `-draft.txt`, `[final].txt`, or a filename containing a newline. The bug may lie in **shell parsing**, **argument splitting**, **wildcards**, **character encoding**, **filesystem rules**, **working directory**, or **the target program**, rather than in the file itself. To avoid fixing the wrong layer, we must test **actual paths passed and used**, not merely try a few strings that look "special".

The lesson **"Testing Paths with Spaces, Special Characters, or Unicode"** belongs to the **Testing** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module builds mastery of the command-line environment via shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; practicing script writing, process control, `PATH` configuration, and distinguishing Bash from PowerShell for safe, testable automation. This lesson focuses on designing **reproducible, OS-conditional test cases that never corrupt real data**.

**Learning objectives:**

- Separate **path string**, **shell token**, **process argument**, **filesystem path**, and **file identity**.
- Build a test matrix covering whitespace, quotes, wildcards, leading hyphens, Unicode, relative/absolute paths, and separators.
- Know how to preserve filenames intact in **Bash**, POSIX `sh`, **PowerShell**, and the limits of **CMD/batch**.
- Distinguish shell command injection, option confusion, wildcard matching, path traversal, and Unicode normalization.
- Create fixtures inside **privately owned temporary directories**, avoiding writes or deletions in project or production areas.
- Verify exact **argument counts**, **individual argument values**, **file contents**, **sizes**, **exit codes**, **stdout/stderr**, and error cases.
- Understand POSIX filename bytes and Windows Unicode pathname semantics, forbidden characters, and filesystem differences.
- Write Python tests using `pathlib`, `tempfile`, `unittest`, and `subprocess` without concatenating command strings into a shell.
- Set up cross-platform tests in CI with transparent skip conditions, never claiming support without running on that platform.
- Read failure results to pinpoint which boundary lost data and choose a durable fix.

> **Safety scope:** This lesson requires no Administrator/root privileges, does not alter system `PATH`, and deletes nothing outside the temporary directory created by the test itself. Examples may require adjustments for your shell/runtime; do not assume every filename is valid on every system.

## 1. Which layers does a path pass through?

When a script receives `"Dữ liệu quý 1/report final.csv"`, that value can pass through several layers before an actual file is opened:

~~~text
Input source (CLI, env, API, config, stdin)
                 |
                 v
           Shell parser
       quoting / expansion
                 |
                 v
       Process argument list
      count and bytes/characters
                 |
                 v
          Program parser
      flags / positional paths
                 |
                 v
          Filesystem API
     path, cwd, encoding, links
                 |
                 v
     Concrete file/dir on disk
~~~

**Checkpoint:** a string displaying correctly on the console does not prove the subsequent layers received it intact.

### 1.1. A path string is not yet a file

The string `./reports/a b.txt` is a value. It is interpreted according to working directory, separators, operating system, mount/drive, symlinks, and process permissions at access time.

### 1.2. A shell token is not the same as a process argument

In Bash, `"$file"` can produce one intact argument; unquoted `$file` can undergo word splitting and pathname expansion. In PowerShell, native argument passing also depends on the version. A string displayed on screen does not reveal the exact `argv` count.

### 1.3. A process argument does not mean an authorized file

The name `-report.txt` may be **one** argument yet be treated as a flag by a CLI parser. The path `../private.txt` is still one argument yet may point outside the permitted directory. Quoting does not replace option parsing, authorization, or filesystem containment.

### 1.4. The same path string in different processes can point to different files

If working directories differ, `./data/report.csv` can resolve to different locations. Containers, WSL, Windows PowerShell, Bash in a VM, and remote SSH shells each have their own filesystem views.

### 1.5. Tests must name the layer being verified

A test saying "the script ran successfully" is insufficient to prove the path was transmitted accurately. Write tests for each layer: inspect `argv`, verify files via APIs, check contents, exit status, and business results.

## 2. Mandatory path matrix in testing

No single "tricky" filename represents all bugs. Design the matrix by **independent risk classes**.

| Group | Illustrative value | What to verify |
| --- | --- | --- |
| No spaces | `report.txt` | Baseline case |
| Space in filename | `Q1 Report.txt` | Word splitting and quoting |
| Space in parent directory | `My Workspace/report.txt` | Quote the full path, not just basename |
| Multiple consecutive spaces | `a  b.txt` | Preserves both spaces |
| Leading/trailing spaces | ` report .txt` | Does not auto-trim data |
| Tab in name | `a<TAB>b.txt` | Splitting, log rendering; invalid on typical Windows |
| Newline in name | `a<LF>b.txt` | Do not parse filename lists by line; unsupported on typical Windows |
| Single quote | `O'Brien.txt` | Bash source quoting and parser layers |
| Double quote | `a"b.txt` | Native argv/Windows quoting; Windows forbids `"` in filenames |
| Shell metacharacters | `a;b&c.txt` | Data is not parsed as command source |
| Wildcard-looking | `[draft]*?.txt` | Distinguish glob/pattern from literal path |
| Leading hyphen | `-draft.txt` | CLI option parsing |
| Accented Unicode | `Báo cáo.txt` | UTF-8/Unicode, locale/console |
| CJK characters | `資料/報告.txt` | Encoding and display fonts |
| Emoji | `📁 Tệp thử.txt` | Supplementary code points, Unicode APIs |
| Precomposed/decomposed | `é.txt` and `e◌́.txt` | Unicode normalization/collisions |
| Mixed case | `Report.txt` / `report.txt` | Case sensitivity/collisions |
| Deep path | `a/b/c/.../report.txt` | Length and path components |
| Root-relative | `./reports/report.txt` | CWD and relative resolution |
| Parent traversal | `../reports/report.txt` | Path containment and permissions |
| Trailing separator | `reports/` | Directory vs. file |
| Missing | `reports/missing.txt` | `ENOENT`/`FileNotFoundError` |
| Insufficient permissions | ACL-blocked path | `EACCES`/permission; lab never `chmod`s broadly |
| Symlink/reparse point | Link pointing elsewhere | Real path, race, file identity |
| Windows drive/UNC | `C:\Work\file.txt` / `\\server\share\file.txt` | Drive/mount/network policy |

`<TAB>` and `<LF>` in the table are **descriptive notation**, not literal tab/newline characters inside the table itself. Do not attempt to create every case on Windows: several characters are forbidden by the filesystem or Win32 APIs.

### 2.1. Grouping by expectation

Each case should fall into one of three groups:

1. **Valid and must be processed intact** on supported platforms.
2. **Unsupported on a specific platform** and must be skipped with a reason or return a clear error.
3. **Invalid by business contract** (e.g., names starting with `-` if forbidden by app policy) and must be rejected consistently.

### 2.2. Do not call "skip" a "pass"

If a test is skipped because Windows forbids `"` in filenames, the report must cite **platform limitation** as the reason. Never count that skipped test as evidence that the app handles that filename on Windows.

### 2.3. Use real non-ASCII character data

Writing `"unicode_test"` alone does not test Unicode. Use real accented or multilingual characters such as `Đường dẫn Việt.txt` and `報告書.txt` in fixtures where the platform allows.

## 3. Windows and POSIX have different filename domains

Values valid as paths on one system may be invalid on another.

### 3.1. Common POSIX/Linux

On many Unix/Linux filesystems, each **filename component** is a byte sequence containing neither NUL (`\0`) nor forward slash `/`. Thus quotes, `*`, `?`, colons, newlines, or backslashes can appear as characters in a name; however, locale, filesystem, and program APIs still affect representation.

### 3.2. Common Windows pathnames

Windows via standard Win32 APIs enforces different rules, including special meaning for `\` and `:`, disallowing characters such as `< > : " / \ | ? *` in component names; control characters and device names like `CON`, `NUL`, `AUX`, `PRN`, `COM1`, or `LPT1` carry special rules.

### 3.3. Filesystem rules depend on more than just the OS

NTFS can be case-sensitive or case-insensitive depending on directory/subsystem settings. macOS filesystems exhibit volume-dependent normalization and case-sensitivity behavior. Network shares, WSL, and container mounts add another layer. Never claim "Windows is always case-insensitive" or "every macOS filesystem normalizes identically".

### 3.4. Separators are only part of path syntax

Bash on Linux uses `/` to separate path components. Windows supports backslashes across many APIs and uses drive/UNC syntax; a file containing a literal backslash on POSIX cannot be represented the same way on Windows. Do not build cross-platform paths merely by concatenating separators manually; use proper filesystem APIs.

### 3.5. Valid characters do not guarantee a file can be created

Limits still apply to component length, total path length, filesystem encoding, permissions, mount flags, quotas, and reserved device names. Tests should catch real errors and report **unsupported**, rather than passing them along to the next parser and silently losing data.

## 4. Design safe fixtures before writing tests

A fixture is a set of paths, file contents, and expected results making a test repeatable.

### 4.1. Operate only inside a test-owned sandbox

Use a temporary directory created specifically for **each run**; do not create test files in `/etc`, real user folders, production repositories, system `PATH`, or shared mounts. In Python, `tempfile.TemporaryDirectory()` creates and cleans up a dedicated temporary directory.

### 4.2. Every case needs a clear oracle

A test must not only "run without error" — it must verify:

- The exact **path** opened or exact file ID inside the sandbox.
- Read-back contents match the exact **bytes/text** written.
- Both **argument count** and every argument were neither split nor stripped of characters.
- Appropriate exit status, with stdout and stderr unmixed.
- No files outside the sandbox modified, and no wrong files opened due to globbing or traversal.

### 4.3. Do not use real data to trigger error cases

To test "permission denied", instead of changing ACLs on a user project or running `chmod 000` on an important folder, use **mocks/stubs** of filesystem APIs in unit tests, or a dedicated sandbox permitted to adjust permissions with controlled cleanup. Under root or Windows Administrator accounts, permission results may differ from expectations.

### 4.4. Name tests to describe the scenario

For example, `test_whitespace_preserves_single_argument`, `test_leading_dash_is_positional`, `test_unicode_nfc_roundtrip`, `test_newline_filename_posix_only`, `test_windows_reserved_name_rejected`. When something fails, operators know **which property** lacks support.

### 4.5. Use distinct file contents to tell two files apart

If multiple files all contain the text `hello`, the program might open the wrong one while the test still passes. Write distinct content bearing a **case ID** and verify it, such as `id=space-file`, `id=unicode-nfc`; keep test data small and non-sensitive.

### 4.6. Do not assume all cases are universally valid

A test creating `a:b.txt` is valid on many POSIX filesystems yet invalid under typical Windows pathname rules. Check platform support first, clearly recording skips or expected failures. Do not alter inputs just to "make the test pass" and lose sight of the original goal.

### 4.7. Cleanup must have a guaranteed scope

The test harness should hold handles/temporary directories it created itself and clean them up at teardown, even when assertions fail. Never take a user-provided path, concatenate it with a potentially empty variable, and run `rm -rf`/`Remove-Item -Recurse`. When cleanup fails, log it instead of silently ignoring all errors.

## 5. Bash: keeping one path in one shell word

In Bash, `"$path"` is the standard form for data paths, preserving parameter expansion as a single argument and avoiding word splitting and pathname expansion.

### 5.1. Classic bug: unquoted variable expansion

~~~bash
file='Báo cáo quý 1.csv'

# Wrong if you want to pass ONE path:
# mytool --input $file

# Preserves as one argument:
# mytool --input "$file"
~~~

In the first case, the shell can split it into multiple arguments. In the second, spaces remain inside a single argument. The lines invoking `mytool` are commented out to avoid executing an unverified binary.

### 5.2. Quote the parent directory path too

~~~bash
root='/tmp/My Workspace'
name='Kết quả 1.txt'
file="$root/$name"

printf 'Path: %s\n' "$file"
~~~

If you quote only `"$name"` and write `$root/"$name"`, expanding `root` can still undergo word splitting. Build **the complete path value** and quote it where used.

### 5.3. Quotes are shell syntax, not characters to add to the value

~~~bash
file='Quarter One.txt'

# Correct:
printf '%s\n' "$file"

# Avoid:
bad='"Quarter One.txt"'
printf '%s\n' "$bad"
~~~

The value `bad` literally contains `"` characters; the shell does not treat them as quotes a second time. Never wrap literal quotes around data to try to fix argument splitting.

### 5.4. Distinguish literal shell syntax from data inside a variable

~~~bash
file='report; $(date) *.txt'
printf '%s\n' "$file"
~~~

Bash **does not execute** `date` from text inside a variable during normal expansion; `;` is not re-parsed as a command separator. The primary bug when forgetting quotes is splitting/globbing; **actual command injection** happens if you use `eval` or construct source code for `bash -c`.

### 5.5. Filenames starting with a hyphen

~~~bash
file='-draft.txt'

# Many utilities accept -- to end options:
# cat -- "$file"

# When using a relative path inside cwd, you can use:
# cat -- "./$file"
~~~

`"$file"` keeps it as one argument, but does not stop `cat`'s parser from reading `-draft.txt` as an option. `--` depends on the target program; not every CLI supports it.

### 5.6. Absolute and relative paths

~~~bash
file='./reports/Báo cáo 2026.txt'
printf '%s\n' "$file"
~~~

Preserving the string does not guarantee the CWD is right. For scripts used in CI or called from elsewhere, resolve the root from the project/launcher rather than assuming CWD matches the script directory.

### 5.7. Single quotes in a basename

~~~bash
file="O'Brien.txt"
printf '%s\n' "$file"
~~~

The variable is wrapped in double quotes where used. A single quote **inside data** does not become a shell quote delimiter; there is no need to strip valid apostrophes from filenames.

### 5.8. Check argument count, not just a printed command line

~~~bash
path='Folder One/A B.txt'

printf 'argv count=%d\n' "$#"
# In an actual wrapper:
# trusted-inspector "$path"
~~~

`$#` in the snippet is the positional argument count of **the current shell/script**, not automatically the argument count received by `trusted-inspector`. To prove the latter, you need an inspector tool reading `argv` or a suitable testing API.

## 6. Bash arrays, globs, and paths with special characters

### 6.1. Arrays store multiple distinct paths

~~~bash
files=(
  'Report One.txt'
  'Báo cáo quý 2.txt'
  'O'\''Brien.txt'
  '-final.txt'
)

printf 'Count=%d\n' "${#files[@]}"
printf 'File: %s\n' "${files[@]}"
~~~

`"${files[@]}"` produces one argument per element; `${#files[@]}` is the element count. An apostrophe in single-quoted Bash source needs proper representation, yet **once the value is inside a variable**, you do not re-escape apostrophes when printing or passing via `"$var"`.

### 6.2. Glob expansion is an explicit operation

~~~bash
# Pattern in source, intentionally expanded if files match:
# for f in ./*.txt; do
#   ...
# done

# Literal path supplied by user:
name='[draft]*?.txt'
printf '%s\n' "$name"
~~~

If an actual filename contains `[`, `*`, and `?`, quote it to open the literal path. If you want globbing, **declare the glob feature explicitly**, control the directory, and handle the zero-match case.

### 6.3. Globbing behaves differently when nothing matches

By default, Bash keeps the wildcard pattern literally when nothing matches; `nullglob` produces an empty list, while `failglob` triggers an error. Test scripts must specify shell options and what "no files found" means, rather than treating a literal `*.txt` string as an existing file.

### 6.4. Leading-hyphen filenames in loops

~~~bash
for f in '-start.txt' 'Báo cáo.txt'; do
    printf 'Path: %s\n' "$f"
done
~~~

When passing `"$f"` to a CLI accepting options, use `--` if supported, or an appropriate `./`-prefixed path. Never assume quotes disable the executable's option parsing.

### 6.5. Never use `eval` to handle tricky filenames

~~~bash
# DO NOT build command strings from untrusted paths:
# eval "mytool --input $file"
~~~

`eval` forces Bash to re-parse text as source code. Whitespace issues must be solved with **quoted arguments/arrays**, not by adding another parser layer.

### 6.6. User-entered wildcards are not automatically glob patterns

~~~bash
user_filename='*.csv'

# Reads a file literally named "*.csv" if the filesystem supports it:
# mytool --input "$user_filename"
~~~

An application may **intentionally** support pattern matching, but must distinguish `FilePath` and `GlobPattern` input types in its API/schema; never silently change behavior via shell expansion.

### 6.7. Test verdicts must include intact `argv`

If the input is `-final.txt`, the test must confirm it reached the tool as a **positional filename**, not a flag. A test checking only exit 0 might miss that the tool read a different file. Use an inspector or an explicit output oracle.

## 7. Filenames with newlines and tabs: never split lists by line

On many POSIX filesystems, tabs and newlines are legal characters in filenames, even though they are hard to see and rejected by typical Windows pathname APIs. They make great test cases to catch code that **confuses data delimiters with record delimiters**.

### 7.1. Why parsing `ls` output corrupts filenames

~~~bash
# Anti-pattern; DO NOT use to process filename lists:
# for f in $(ls); do
#     mytool "$f"
# done
~~~

Command substitution strips trailing newlines and the shell then applies word splitting and globbing. Filenames containing spaces, tabs, or newlines get sliced into pieces, causing the script to operate on the wrong files.

### 7.2. NUL is an unambiguous delimiter for POSIX filenames

A POSIX filename component cannot contain NUL, so NUL can safely delimit filenames. Tools like `find -print0` and `xargs -0` preserve byte-string boundaries.

### 7.3. Bash `read` can preserve newlines inside data

~~~bash
# Prints fixed data only; does not read or delete files.
while IFS= read -r -d '' file; do
    printf 'Length=%d\n' "${#file}"
    printf 'Escaped: %q\n' "$file"
done < <(printf '%s\0' 'a b.txt' $'line1\nline2.txt' '-draft.txt')
~~~

`IFS=` prevents trimming whitespace, `read -r` preserves backslashes, and `-d ''` selects the NUL delimiter in Bash. `%q` is a Bash format specifier displaying an escaped representation; **do not feed this output into `eval`**.

### 7.4. `-print0` and `-0` are not strictly POSIX portable

~~~bash
# Pattern on supporting environments where $root is a verified sandbox:
# find "$root" -type f -print0 |
#   while IFS= read -r -d '' file; do
#       printf 'File: %q\n' "$file"
#   done
~~~

Verify `find`/Bash support on the target OS; if writing plain POSIX `sh`, use a programming language's filesystem API to avoid losing newline boundaries.

### 7.5. Embedded NUL must be rejected

If an input attempts to create a filename containing NUL, POSIX and Windows pathname APIs reject it. The right test asserts a clear error and **no file created**; do not mark this as a valid filename to support.

### 7.6. Do not collect file lists into a newline-delimited string

`files=$(find ... )` cannot reliably preserve boundaries of filenames containing newlines. Use arrays, NUL streams, or APIs like `Path.iterdir`/`os.scandir` that yield path objects.

### 7.7. Logging also needs escaping

Printing raw filenames with newlines produces multi-line log entries. Use JSON serialization, `printf %q` in Bash, or a well-defined escaping/repr encoding to inspect exact names during investigation.

## 8. Bash tests: change one variable at a time

To separate shell parser errors from filesystem errors, start by **printing only arguments**, then create sandbox files and open them via APIs.

### 8.1. A single-variable matrix with diverse characters

~~~bash
a='Q1 Report.txt'
b="O'Brien.txt"
c='[draft]*?.txt'
d='-draft.txt'
e='Báo cáo quý 1.txt'

printf 'A=%s\nB=%s\nC=%s\nD=%s\nE=%s\n' "$a" "$b" "$c" "$d" "$e"
~~~

This code prints strings only and opens no files. To prove the argument count in another process, use a real inspector reading `argv`.

### 8.2. Preserving positional arguments in a wrapper

~~~bash
#!/usr/bin/env bash

# If a trusted inspector has been created inside the sandbox:
# python3 ./inspect_argv.py "$@"
~~~

`"$@"` forwards each positional argument to the child as a separate argument, including empty strings. Never collapse `args` into a single command string.

### 8.3. Executable paths containing spaces

~~~bash
# When the executable genuinely exists and has been verified:
# "/opt/Approved Tools/report-cli" --version
~~~

Quotes must enclose the executable path in **shell source**. Do not put literal quotes inside a string variable and expect the shell to re-interpret them.

### 8.4. Using Bash arrays for arguments

~~~bash
tool='/opt/Approved Tools/report-cli'
args=(--format json --input 'Báo cáo quý 1.csv')

# Do not execute in the lab if the binary does not actually exist:
# "$tool" "${args[@]}"
~~~

`"$tool"` selects one executable path; `"${args[@]}"` preserves each argument. You neither need nor want `eval`.

### 8.5. Program exit status must be checked

~~~bash
# Demo using only a shell builtin; modifies no files:
false
rc=$?
printf 'Exit status=%d\n' "$rc"
~~~

`$?` changes after every command. A path test might pass `argv` accurately yet the tool fails because the file does not exist; the test must fail when status violates the contract.

### 8.6. Pipelines can mask producer failures

~~~bash
# Demo touching no files:
bash -c 'exit 7' | cat >/dev/null
statuses=("${PIPESTATUS[@]}")
printf 'left=%s right=%s\n' "${statuses[0]}" "${statuses[1]}"
~~~

In Bash, capture `PIPESTATUS` immediately after the pipeline. `set -o pipefail` alters aggregate status calculation; it is not a required feature of POSIX `sh`.

### 8.7. Record the case ID alongside attributes to compare

A good record includes `case=unicode-nfc`, expected/actual `argv` count, JSON-escaped filename, read-back contents, exit status, and platform. A single line `FAIL: not found` does not tell you whether `PATH`, quoting, or CWD failed.

## 9. POSIX `sh`: keep the portable scope explicit

A `#!/bin/sh` script does not have Bash arrays, `[[...]]`, `read -d`, `printf %q`, or process substitution by default. Tests must match the actual executing interpreter.

### 9.1. Quoting remains the foundational rule

~~~sh
#!/bin/sh
path='Dữ liệu 2026/report one.txt'
printf '%s\n' "$path"
~~~

`"$path"` preserves a single shell word during parameter expansion without relying on Bash arrays.

### 9.2. `"$@"` is the portable tool for positional parameters

~~~sh
#!/bin/sh
# Preserve positional arguments when invoking a real inspector:
# exec /path/to/inspector "$@"
~~~

Use `"$@"` in command wrappers, not `"$*"` when argument separation matters.

### 9.3. `set --` constructs test arguments

~~~sh
set -- 'Report One.txt' 'Báo cáo.txt' '-draft.txt' ''
printf 'Count=%s\n' "$#"
printf 'Argument=%s\n' "$@"
~~~

`$#` is 4. An empty element is not the same as a missing argument; the target program may distinguish the two states.

### 9.4. Do not use `echo` to inspect paths with backslashes or `-n`

`echo` behaves differently with `-n` and backslash escapes across implementations. Use `printf '%s\n' "$value"` with a fixed format string, or JSON serialization to inspect Unicode/newlines accurately.

### 9.5. Plain `sh` `read` typically splits by line

A POSIX `read` loop is unsuitable if filenames contain newlines. When arbitrary-byte POSIX filenames are required, use NUL-supporting tools or filesystem APIs in Python/Go/Java instead of forcing line-based text processing.

### 9.6. Command substitution does not preserve arbitrary filename lists

~~~sh
# Should not be used as a cleanly delimited file list:
# paths=$(find . -type f)
~~~

Command substitution and word splitting do not preserve arbitrary filename boundaries. For automation, choose structured interfaces; never parse `ls` output.

## 10. PowerShell: `-LiteralPath` vs. `-Path`

In PowerShell, many cmdlets treat `-Path` as a **wildcard pattern**. If the input is a concrete path containing `[`, `]`, `*`, or `?`, use `-LiteralPath` when supported by the cmdlet.

### 10.1. Filenames with square brackets

~~~powershell
$path = '.\reports\[draft].txt'

# May interpret [draft] as a wildcard:
# Get-Item -Path $path

# Preserves literal filename if file exists and access is allowed:
# Get-Item -LiteralPath $path
~~~

`-LiteralPath` prevents wildcard matching on that parameter, though it does not guarantee the file lies inside the right workspace or that process permissions are valid.

### 10.2. Paths are data; PowerShell eval is unnecessary

~~~powershell
$path = '.\Báo cáo quý 1.txt'
Write-Output $path
~~~

This command merely outputs a string. Never use `Invoke-Expression` to "handle paths with spaces": it parses input as PowerShell source code.

### 10.3. Single quotes and double quotes

~~~powershell
$single = 'a $(Get-Date) b'
$double = "a $(Get-Date -Format yyyy-MM-dd) b"

Write-Output $single
Write-Output $double
~~~

`$single` holds literal text; `$double` evaluates the subexpression because the syntax appears in source code. A string containing `$(...)` passed as data does not automatically execute code.

### 10.4. Cmdlets supporting `-LiteralPath`

Cmdlets like `Get-Item`, `Test-Path`, `Get-Content`, and `Set-Content` commonly offer `-LiteralPath`; verify help for the exact version. Do not assume every PowerShell command has that parameter.

### 10.5. `-LiteralPath` does not replace authorization

~~~powershell
# Use only with paths inside an authorized sandbox:
# Get-Content -LiteralPath $path -Raw -Encoding UTF8
~~~

A path can still traverse through a symlink/reparse point outside the root. Check containment/permissions at the filesystem layer.

### 10.6. Use distinct file contents to catch glob bugs

If a test tries to open `report[1].txt` while `-Path` accidentally matches `report1.txt`, a test checking only status yields a false positive. Give each file unique contents and assert **file identity and content**.

### 10.7. `Join-Path` only joins path syntax properly

~~~powershell
$root = 'C:\Lab Space'
$name = 'Báo cáo 2026.txt'
$full = Join-Path -Path $root -ChildPath $name
Write-Output $full
~~~

`Join-Path` handles provider/path syntax, yet does not block `..` or verify the path remains inside a trusted root.

## 11. PowerShell: passing paths to native executables

PowerShell cmdlets and native executables bind arguments differently. When testing paths with spaces, quotes, or empty strings, check **the arguments the target process actually receives**.

### 11.1. Call operator and executable paths with spaces

~~~powershell
$exe = 'C:\Approved Tools\report.exe'
$path = 'Q1 Report.csv'

# Invoke only when the executable genuinely exists and is verified:
# & $exe --input $path
~~~

`&` lets an executable path sit in a variable. Unlike `Invoke-Expression`, it does not parse a multi-command string, though you must still verify executable identity and CLI options.

### 11.2. Array arguments

~~~powershell
$values = @(
    'Report One.txt',
    'Báo cáo quý 1.txt',
    'a; b.txt',
    '-draft.txt'
)

# Only when a trusted inspector is present:
# & $exe @values
~~~

Modern PowerShell supports argument arrays, though native passing with empty strings or embedded quotes still depends on version and target executable.

### 11.3. `$PSNativeCommandArgumentPassing`

PowerShell 7.3+ introduces native argument-passing modes such as `Standard`, `Windows`, and `Legacy` (where supported). For batch/cmd files, behavior can differ from native `.exe` binaries and from Windows PowerShell 5.1.

### 11.4. `Start-Process -ArgumentList` does not unconditionally preserve boundaries

~~~powershell
# Illustrative interface; do not run:
# Start-Process -FilePath $exe -ArgumentList @('--input','Q1 Report.csv')
~~~

Do not assume an array passed to `-ArgumentList` always keeps one element as one distinct `argv` string; verify Windows command-line construction using an `argv` inspector.

### 11.5. `ProcessStartInfo.ArgumentList` in modern .NET

~~~powershell
# Initializes object only; does not Start a process.
$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = 'C:\Approved Tools\report.exe'
$psi.UseShellExecute = $false
$psi.ArgumentList.Add('--input')
$psi.ArgumentList.Add('Q1 Report.csv')
$psi.ArgumentList.Add('')
~~~

`ArgumentList` specifies each argument and lets the runtime handle escaping. This API is not uniformly available on Windows PowerShell 5.1/.NET Framework; do not use the `Arguments` string and `ArgumentList` simultaneously.

### 11.6. Stop-parsing token is not a general security tool

`--%` on Windows has specialized behavior for native commands. It is neither portable quoting nor an "injection shield", especially when scripts run on PowerShell for Linux or macOS.

### 11.7. Checking native command exit codes

~~~powershell
# After running an authorized tool:
# & $exe --input $path
# $rc = $LASTEXITCODE
~~~

`$LASTEXITCODE` is the numeric exit code of the latest updated native command, whereas `$?` is Boolean. A test must verify both status and expected outputs/files.

## 12. CMD/batch: test Windows's parser separately

CMD uses `%VAR%`, `!VAR!`, `^`, `&`, `|`, `>`, quotes, and `CALL` with semantics distinct from Bash and PowerShell. Never apply Bash escaping functions to data passed through `cmd /c`.

### 12.1. Executable path with spaces

~~~bat
@echo off
rem Illustrative; use only with verified executables:
rem "C:\Approved Tools\report.exe" "Q1 Report.csv"
~~~

Quotes affect CMD grouping, but do not guarantee characters like `%`, `!`, or double quotes in data are preserved. Windows native `.exe` programs parse the command line using their own runtime rules.

### 12.2. Do not concatenate input into command source

~~~bat
@echo off
rem Avoid constructing strings like:
rem cmd /c "<program> <untrusted-filename>"
~~~

If input is interpolated into CMD source, `&` or `|` can become syntax. You do not need destructive payloads to prove it: use a safe `argv`-inspector test.

### 12.3. Percent expansion inside blocks

~~~bat
@echo off
setlocal DisableDelayedExpansion
set "P=First"
rem %P% inside a (...) block is typically expanded when the block is parsed.
endlocal
~~~

`CALL` and delayed expansion can introduce additional interpretation passes; do not equate that with arbitrary CMD variables becoming command separators on their own.

### 12.4. Delayed expansion and exclamation marks

With `EnableDelayedExpansion`, a filename containing `!` can be mangled when passing through batch source. `a!b.txt` is worth testing on Windows (normally a valid name), distinguishing `DisableDelayedExpansion` and the exact processing path.

### 12.5. Batch files are not `.exe` executables

`.bat` and `.cmd` files are interpreted by CMD; a process launcher executing a batch file can still trigger CMD parsing. `shell=False` with `.cmd` does not provide the exact same guarantees as a native executable.

### 12.6. CMD `echo` is not an argument inspector

`echo` cannot reliably reveal trailing spaces, quotes, control characters, or `argv` boundaries. Use a native inspector that outputs JSON, then verify argument counts and individual values.

### 12.7. Exit codes and expansion

~~~bat
@echo off
setlocal DisableDelayedExpansion
rem After running the tool, capture exit code immediately:
rem if errorlevel 1 echo Tool returned nonzero
endlocal
~~~

In CMD, `if errorlevel N` means `>= N`; `%ERRORLEVEL%` has special semantics inside blocks and environment variables. Separate tool failures from batch parsing errors.

### 12.8. Windows Shell launch differs from command lookup

File associations, Windows App Execution Aliases, `ShellExecute`, and shortcuts follow separate rules. Passing tests calling an `.exe` by absolute path do not automatically represent double-clicking a file in Explorer.

## 13. What counts as a "special character" at each layer?

A character is not inherently dangerous; its meaning depends on **which parser reads it**.

| Character / form | Bash | PowerShell | CMD | Filesystem |
| --- | --- | --- | --- | --- |
| Space | Word splitting if expansion is unquoted | Tokenization in source/native passing | Grouping/quotes | Usually valid in names |
| `*`, `?` | Globbing when unquoted | Wildcards in many cmdlets | Command-dependent file matching | Typically forbidden literal in Windows filenames |
| `[abc]` | Globbing character class | Wildcard pattern | Command-dependent | Literal name may be valid |
| `'` | Single quote syntax | Single quote syntax | Usually literal | Typically allowed in POSIX/Windows filenames |
| `"` | Double quote syntax | Double quote syntax | Quote/grouping | Typically forbidden in Windows filenames |
| `;` | Command separator in source | Statement separator in source | Usually not primary separator | Typically allowed in POSIX/Windows names |
| `&` | Background/control in source | Call operator in syntactic position | Command separator in source | Typically allowed in Windows names |
| `|` | Pipeline syntax | Pipeline syntax | Pipeline syntax | Typically forbidden literal on Windows |
| `$` | Expansion syntax | Variable syntax | Usually literal | Valid data character |
| `%` | Usually literal | Usually literal | Percent expansion syntax | Valid data character |
| `!` | Conditional history expansion in interactive Bash | Usually literal | Delayed expansion syntax | Valid data character |
| `\` | Escape in Bash source | Usually literal in PowerShell strings | Windows path separator | Valid filename char on POSIX |
| `:` | `PATH` separator on Unix | Drive/provider context | Windows drive syntax | Forbidden literal in Windows components |
| LF/newline | Command separator in source | Statement boundary | Command source boundary | Valid in POSIX names |

### 13.1. Double parsing is a major boundary

Even after a path in a variable is properly quoted, it might still be passed to `eval`, `Invoke-Expression`, or `cmd /c`, where another parser re-interprets it. Tests must describe each layer; being "escaped" at the first layer does not guarantee data stays intact at the next.

### 13.2. Option injection differs from shell injection

A path `-draft.txt` preserved as exactly one argument can still be interpreted as a flag by a CLI. Tests should cover both positional `--` invocations (when supported) and behavior without `--`.

### 13.3. Wildcard input has two distinct contracts

If an API expects `FilePath`, `*.txt` is either a literal path or rejected by policy; it does not auto-glob. If an API expects `GlobPattern`, matching multiple files is intentional behavior requiring root/scope validation.

### 13.4. Format strings are also parsers

Avoid `printf "$user_path"` because `%` and escapes can alter output. Use fixed format `printf '%s\n' "$user_path"`. In PowerShell, `-f` formatting and regex replacement have their own grammars; do not accidentally drop paths into format or pattern positions.

### 13.5. Passing parser tests does not excuse skipping file access checks

A valid Unicode value can still perform path traversal or hit a symlink, or the user may lack read permissions. Integration tests must verify **the actual opened file and actual permissions** after arguments are preserved.

## 14. Python `pathlib`: testing real files instead of concatenating command strings

In Python, `pathlib.Path` represents paths and performs filesystem operations. When a shell is unnecessary, open files directly via APIs instead of turning paths into source code.

### 14.1. Joining components with `Path`

~~~python
from pathlib import Path

root = Path("/tmp/Example Workspace")
name = "Báo cáo quý 1.txt"
candidate = root / name

print(candidate)
~~~

This constructs only a path object and **does not create a file**. On Windows, `Path` uses Windows semantics; `PurePosixPath` and `PureWindowsPath` can parse path syntax without touching the filesystem.

### 14.2. Do not build paths by arbitrary string concatenation

~~~python
# Error-prone with separators/drives/relative behavior:
# candidate = base + "/" + user_name

# Structural joining:
# candidate = Path(base) / user_name
~~~

Using `Path` does not automatically block `../private` from escaping root. Proper parsing is only one layer; authorization and containment are still required.

### 14.3. Explicit UTF-8 writes and reads

~~~python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="path-lab-") as root:
    path = Path(root) / "Báo cáo quý 1.txt"
    payload = "id=unicode-vi; nội dung tiếng Việt\n"
    path.write_text(payload, encoding="utf-8")
    observed = path.read_text(encoding="utf-8")
    assert observed == payload
~~~

This lab creates a file **solely inside a temporary directory it owns**, then cleans up on context exit. It never deletes external user-supplied paths.

### 14.4. Reading text back is not enough when byte verification is required

For applications that must preserve encoding, also verify `path.read_bytes() == payload.encode("utf-8")`. A decoder might apply error replacement or newline translation in certain modes; byte comparison verifies the exact serialization contract.

### 14.5. Distinguish path existence from open permission

`path.exists()` is no promise that `open` will succeed moments later. Files can change, permissions can differ; tests must catch errors at the **actual read/write operation**.

### 14.6. Relative paths depend on CWD

~~~python
from pathlib import Path

relative = Path("reports") / "Q1 Report.txt"
print(relative)
print(Path.cwd())
~~~

Two processes with different CWDs can open different files from the same relative string. In tests, use an absolute sandbox root or control `cwd` explicitly instead of implicitly relying on the test runner's directory.

### 14.7. Do not use string prefixes to prove containment

~~~text
Allowed root: /srv/reports
Candidate:    /srv/reports-old/private.txt
~~~

Both share a text prefix yet do not belong to the same subtree. Use path-component-aware operations and verify symlinks/races per threat model; never rely solely on `str(path).startswith(str(root))`.

## 15. Python `subprocess`: testing paths when invoking external tools

When an executable takes a file path, the goal is to pass **each argument separately** and confirm the target receives the exact value without adding a shell parser.

### 15.1. Use an argument list with `shell=False`

~~~python
import subprocess

path = "Báo cáo quý 1.csv"

# Only when a real trusted tool exists; do not run in theory-only labs:
# subprocess.run(
#     ["/opt/approved/bin/report-tool", "--input", path],
#     shell=False,
#     check=True,
# )
~~~

`path` is one argument. There is no need to add literal quotes to the string. On POSIX, the runtime passes arguments via `execve`; on Windows, the runtime serializes them to a command line and the target parser may differ.

### 15.2. Printing a command string does not prove `argv`

~~~python
path = "a  b.txt"

# Displays text only; DOES NOT prove argument count:
print("report-tool --input " + path)
~~~

Even if the app receives `a` and `b.txt` as two arguments, the printed command line looks plausible. Use an inspector reading `sys.argv` in the target process.

### 15.3. Avoid `shell=True` with external input paths

~~~python
name = "a; echo SECOND.txt"
cmd = "report-tool --input " + name

# Anti-pattern: DO NOT execute:
# subprocess.run(cmd, shell=True)
~~~

The `;` injected into the source string can be parsed as a command separator at runtime. With `subprocess.run([exe, "--input", name], shell=False)`, it stays data, though tool-specific option/path semantics still need testing.

### 15.4. Tool-specific argument parsing still applies

~~~python
name = "-draft.txt"

# If the tool supports end-of-options parsing:
# subprocess.run([tool, "--", name], check=True)
~~~

`--` ends options for many CLIs, **not every** tool. Test `-draft.txt` specifically to verify whether the CLI opens the file instead of reading it as a flag.

### 15.5. Specify `cwd` and environment for reproducibility

~~~python
from pathlib import Path
import subprocess

sandbox = Path("/tmp/Example Sandbox")
command = ["/path/to/approved/tool", "--input", "Q1 Report.txt"]

# Illustrative only; do not run:
# subprocess.run(command, cwd=sandbox, env=known_env, check=True)
~~~

In real tests, `sandbox` must be a created temporary directory and `known_env` must hold the minimal required configuration. Do not assume the CI runner's `PATH`/locale matches a local terminal.

### 15.6. Windows batch files are an exception requiring separate analysis

`.cmd`/`.bat` files may be executed by the OS/runtime through CMD even when the application does not request a shell; do not treat `shell=False` with a batch file the same as a native `.exe`. Prefer native executables or wrappers with clear input contracts, tested on the exact Windows version.

### 15.7. Capturing output, timeout, and status

~~~python
# With a trusted inspector created by the lab:
# result = subprocess.run(
#     [sys.executable, "inspect_argv.py", path],
#     capture_output=True, text=True, encoding="utf-8",
#     check=True, timeout=5,
# )
~~~

Distinguish process launch failures from child nonzero exits; avoid treating every exception as a bad path. After the test finishes, parse the JSON stdout, compare exact arguments, and check stderr/status per contract.

### 15.8. Never stuff huge binary data or NUL into `argv`

Process arguments have length limits, and NUL bytes cannot be passed through standard APIs. If a path/list is huge or a payload is binary, choose stdin, files, or an IPC schema instead of trying to solve it with extra quoting.

## 16. Unicode: visually identical characters may have different representations

Unicode supports multiple representations. An accented character can be written as **a single precomposed code point** or as a **base character + combining mark** sequence.

### 16.1. NFC and NFD illustrated

~~~python
import unicodedata

nfc = "\u00e9.txt"     # é.txt: U+00E9
nfd = "e\u0301.txt"    # e + COMBINING ACUTE ACCENT

print(nfc == nfd)
print(unicodedata.normalize("NFC", nfd) == nfc)
print([f"U+{ord(ch):04X}" for ch in nfc])
print([f"U+{ord(ch):04X}" for ch in nfd])
~~~

The initial string comparison returns `False`: Python stores two distinct code point sequences. After normalizing NFD to NFC, they match under Unicode canonical equivalence.

### 16.2. Do not assume two filenames exist independently

A filesystem may preserve or normalize Unicode forms, treating two name strings as the same entry or as distinct entries depending on OS, volume, mount, and API. Tests must observe actual file IDs/names; **never assert unconditionally that two separate files exist** across all platforms.

### 16.3. Case folding and normalization are distinct operations

`Report.txt` vs. `report.txt` involves case sensitivity; `é.txt` vs. `e + combining mark` involves normalization. Unicode `casefold()` is no substitute for the actual name-matching rules of every filesystem or security policy.

### 16.4. Do not normalize input silently unless contracted

If an API uses a literal user-chosen path, silently converting `NFD -> NFC` can redirect a lookup to a different file on filesystems that preserve both forms separately. Clearly define the name/path contract, purpose, and compatibility before transforming data.

### 16.5. Unicode tests must cover multiple character sets

Recommended minimum: accented Vietnamese (`Tài liệu_đã_duyệt.txt`), Japanese/CJK (`報告書.txt`), emoji (`📁-note.txt`), combining marks, and mixed Latin/Unicode names. You do not need every code point; test representatives across encoding and normalization classes.

### 16.6. Unicode lookalikes and invisible characters

A path may contain a zero-width joiner, non-breaking space, soft hyphen, or visually identical characters with different code points. When debugging, log an escaped representation and code point sequence **in an authorized environment**, instead of relying solely on terminal rendering.

### 16.7. Unicode paths are not UTF-8 bytes on all platforms

On POSIX, filesystem filenames are fundamentally byte sequences; Python converts Unicode paths using the filesystem encoding (usually UTF-8). On Windows, many pathname APIs use UTF-16. Tests should verify **the exact OS APIs and encodings**, never assuming a single byte representation applies universally.

### 16.8. Unicode decoding errors must be explicit, not silent replacements

If a program runs `encode/decode` with `errors="replace"`, path data can turn into ``, causing wrong lookups. Tests should require strict conversion or controlled error reporting, never treating output with replacement characters as the original name.

## 17. Locale, terminal encoding, and Unicode display

A filename can be passed cleanly to the filesystem yet **display incorrectly in the terminal** due to fonts, code pages, locales, or stdout/stderr encoding.

### 17.1. Separate display bugs from filesystem bugs

If `Báo cáo.txt` opens successfully via APIs yet the console prints `BÃ¡o cÃ¡o.txt`, that may be **mojibake** from misdecoding. Verify the actual argument and file bytes before renaming files or changing script quoting.

### 17.2. Linux/Unix locales

Variables like `LANG`, `LC_ALL`, and `LC_CTYPE` influence locale behavior in certain commands and libc operations. A minimal CI environment may use a different locale than a desktop. Never alter `LC_ALL` system-wide just to fix one test; configure it at the process/test scope.

### 17.3. Python filesystem encoding and stdout encoding

~~~python
import sys

print("filesystem_encoding:", sys.getfilesystemencoding())
print("stdout_encoding:", sys.stdout.encoding)
~~~

These two values can differ, especially between terminal and redirected output. This is a **diagnostic when the interpreter is permitted to run**, not proof that every POSIX filename byte maps cleanly to regular Unicode.

### 17.4. POSIX undecodable filenames and `surrogateescape`

Python on Unix can represent undecodable filename bytes via `surrogateescape` to round-trip with OS APIs. A program that blindly runs strict `encode("utf-8")` or JSON serialization without accounting for this can fail. Lesson: test **bytes/path APIs** per contract rather than arbitrarily replacing decode errors.

### 17.5. Windows console and code pages

Windows Console, PowerShell, CMD, and native tools can use different encodings. Switching code pages with `chcp 65001` affects a session but **does not guarantee** every tool reads and prints Unicode cleanly. For Windows native applications, test Unicode APIs and how they process `argv`/stdout.

### 17.6. Redirecting stdout can change encoding

A script printing to a terminal may behave differently when redirected to a file or CI log collector. Tests should save output using an explicit UTF-8 encoding and verify bytes/JSON parsing instead of just admiring nice glyphs.

### 17.7. Missing font glyphs do not mean broken paths

Emoji or CJK characters appearing as empty boxes can be due to font fallback; check code points in the inspector/JSON output and file read-back. Never use console glyph appearance as the sole test oracle.

### 17.8. Scripts with CRLF and shebang on Unix

A shell script checked out with CRLF can cause the shebang interpreter path to include `\r` on some Unix systems, triggering "bad interpreter" errors. That is a **script line-ending error**, not necessarily Unicode/quoting in filenames. CI should check line endings per target execution platform.

### 17.9. Safe log serialization

JSON with escape sequences is a helpful way to log Unicode paths and control characters; standardize encoding (e.g., UTF-8), apply redaction, and never inject raw inputs into log formats that could forge extra lines.

## 18. Windows: drives, UNC, reserved names, and long paths

On Windows, looking like a path string does not guarantee it behaves like POSIX or can become a normal file.

### 18.1. Drive-qualified, drive-relative, and root-relative

~~~text
C:\Work\report.txt   -> absolute path on drive C:
C:report.txt         -> drive-relative; depends on drive C:'s current directory
\Work\report.txt     -> root-relative on current drive
.\report.txt         -> relative to working directory
~~~

`C:report.txt` **is not equivalent to** `C:\report.txt`. When testing applications requiring absolute paths, verify `Path.is_absolute()`/the proper Windows path resolver rather than checking "contains a colon".

### 18.2. UNC paths are network paths

~~~text
\\server\share\folder\Báo cáo.txt
~~~

Success depends on share existence, user identity, connectivity, ACLs, SMB behavior, and latency. Never use production shares in labs; this is an **authorized simulation/integration test case**.

### 18.3. Extended-length path prefix

~~~text
\\?\C:\Work\Deep\report.txt
\\?\UNC\server\share\folder\report.txt
~~~

The `\\?\` prefix has special Windows API semantics and cannot be treated as an automatic cure-all for long paths. Long-path handling also depends on OS, application manifest, API, and filesystem. Do not blindly prepend this prefix to all inputs.

### 18.4. Reserved device names

Names like `CON`, `PRN`, `AUX`, `NUL`, `COM1`, and `LPT1` may be disallowed as normal filenames under Win32 rules, even with extensions in many cases. Tests must expect rejection when the platform forbids them instead of trying to create the file and crashing the suite.

### 18.5. Trailing periods and spaces

Win32 path normalization may strip or handle trailing periods/spaces along certain API paths. Filesystems and backends have edge cases, yet cross-platform tests should never assume `"name."` and `"name"` are always distinct on Windows.

### 18.6. NTFS alternate data streams and colons

On NTFS, `:` also relates to alternate data stream syntax on supporting APIs. Never feed user input containing colons into Windows path logic without validating intent and format. On POSIX, a colon can simply be an ordinary filename character.

### 18.7. Using `PureWindowsPath` to check syntax without opening files

~~~python
from pathlib import PureWindowsPath

path = PureWindowsPath(r"C:\Work Space\Báo cáo.txt")
print(path.drive)
print(path.parts)
~~~

`PureWindowsPath` parses path structure per Windows grammar without needing a real Windows filesystem. It **does not verify** whether the file exists, is readable, points to a reparse point, or violates reserved names.

### 18.8. Tests must distinguish files from directories

A path ending in a separator can imply a directory; a nonexistent path might also be created later. Assert the right operation type (`is_file`/`is_dir` when allowed), rather than comparing strings alone.

### 18.9. Length limits depend on filesystem and API

Component length is bounded by the filesystem; total path length depends on OS/API/runtime. Do not hardcode a single number across Windows, Linux, macOS, and SMB. Long-path test cases should **detect limits, skip/expect error with reason**, and avoid spawning thousands of nested directories.

## 19. Filesystem case, symlinks, mounts, and identity

A good test suite distinguishes a **text path** from the **filesystem object** it points to.

### 19.1. Case sensitivity varies across OSes and volumes

~~~text
Report.txt
report.txt
REPORT.txt
~~~

These may be three separate files on a case-sensitive filesystem; on a case-insensitive filesystem they can refer to the same entry. Tests must check the active volume's behavior before asserting file counts.

### 19.2. Do not lowercase all paths as generic normalization

`path.lower()` or `casefold()` breaks names on case-sensitive filesystems and does not match Windows/macOS case-comparison rules identically. Apply normalization only as specified by **the application and filesystem contract**.

### 19.3. Symlinks can point outside the expected directory

A path `sandbox/output.txt` may be a symlink pointing elsewhere. If an application writes data, it needs controls restricting symlink traversal and checking permissions on the actual file descriptor/operation. Never write a test that symlinks to real resources just to "see if it modifies them".

### 19.4. Reparse points/junctions on Windows

Windows has junctions and reparse points with behavior, creation privileges, and filesystem support distinct from POSIX symlinks. Path-sensitive tests on Windows need dedicated cases and skips when privileges are absent — never elevate to Administrator just to make a test pass.

### 19.5. Mount namespaces and container contexts

Host and container may see the same path string yet access different files due to mounts. If tests run inside a container, document **in-container paths**, mount sources, and CWD; do not assume host `/tmp` equals container `/tmp`.

### 19.6. Parallel tests can collide on names

Two jobs writing `/tmp/test/report.txt` can overwrite each other. Use `TemporaryDirectory` with per-run unique names and avoid shared mutable fixtures. When testing concurrency intentionally, define expected races/locks explicitly.

### 19.7. Avoid object changes between check and use

Checking `Path.exists()` while another process swaps the file/symlink before `open()` is a race (TOCTOU). In adversarial environments, use file descriptors, directory handles, and OS-specific secure-open primitives; tests should prove the behavior without staging live race attacks on real data.

### 19.8. Compare contents or file IDs depending on the goal

If you only need to verify the right content was read, assert bytes/case ID. If you must prove the same object was accessed, use OS-appropriate file identity APIs when allowed; filename or `stat().st_size` alone is insufficient (two files can share the same size).

## 20. Relative paths, CWD, and path traversal in tests

A path with spaces can be quoted properly yet still fail because the process ran in a different CWD.

### 20.1. Do not assume script directory equals CWD

~~~text
Project:
  /workspace/project/scripts/run.sh
  /workspace/project/data/Report One.csv

Invocation:
  cd /tmp
  /workspace/project/scripts/run.sh
~~~

In that situation, `./data/Report One.csv` resolves relative to `/tmp` unless the script changes CWD or anchors paths to the project root; a missing-file error there is not a Unicode bug.

### 20.2. Fix the base directory when designing tests

In Python, pass absolute paths to files inside `TemporaryDirectory`. When testing a CLI accepting relative paths, set the child's `cwd` explicitly and assert the program opens the right file inside the test sandbox.

### 20.3. Path traversal is a different bug from quoting

~~~text
Allowed root: /sandbox/data
Input path:   ../secrets.txt
~~~

The input is an intact `argv` element yet escapes the root. Test expected rejection or sandbox containment; never create files outside the sandbox to verify it.

### 20.4. Parent directories with spaces also need testing

Testing only a basename `"Q1 Report.txt"` inside an easy CWD is insufficient. Place the file inside `"My Workspace/Báo cáo 2026.txt"` and invoke from a different CWD to verify the full path is quoted and passed intact.

### 20.5. Absolute paths are not guaranteed immutable

Symlink targets, mounts, network shares, or file replacements can change the entity at the same path. For round-trip tests, keep a private sandbox; for sensitive use cases, file identity and provenance require tighter controls.

### 20.6. Trailing separators test resource types

`root/reports/` implies a directory, whereas `root/reports/file.txt` is a file. A file-reading CLI must return a clear error when given a directory, not exit 0 and emit empty data.

### 20.7. Check leading-hyphen filenames at the right layer

If an app uses `pathlib.Path.open` directly, `-draft.txt` is an ordinary basename. If the app passes it to a native CLI, check CLI option parsing. Tests must state **which API** is invoked.

### 20.8. Do not "fix" errors with process-wide `chdir`

`os.chdir` changes CWD for **the entire process**, impacting other code in the same process, especially under multithreading. For subprocesses, prefer `cwd=...`; for filesystem APIs, use absolute paths built from a fixed root.

## 21. Capstone lab: Python test suite using temporary directories

The following suite is **a standalone file** using Python 3.10+ and the standard library. Each test case gets a test-owned temporary directory, cleaned up after the test even if an assertion fails. It reads/writes files only inside the sandbox, never alters system `PATH`, installs no packages, and deletes nothing outside the sandbox.

### 21.1. Create `test_special_paths.py`

~~~python
#!/usr/bin/env python3
"""Safe path and argv checks using a private temporary directory."""

import json
import os
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path


class PathTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="path-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def assert_file_roundtrip(self, name: str, case: str):
        # These tests pass hard-coded fixture names, never external paths.
        target = self.root / name
        self.assertEqual(target.parent, self.root)
        payload = f"case={case}; tiếng Việt UTF-8\n"
        target.write_text(payload, encoding="utf-8")
        self.assertTrue(target.is_file())
        self.assertEqual(target.read_text(encoding="utf-8"), payload)
        self.assertEqual(target.read_bytes(), payload.encode("utf-8"))

    def test_space(self):
        self.assert_file_roundtrip("Q1 Report.txt", "space")

    def test_multiple_spaces(self):
        self.assert_file_roundtrip("a  b.txt", "two-spaces")

    def test_apostrophe(self):
        self.assert_file_roundtrip("O'Brien.txt", "apostrophe")

    def test_brackets_literal(self):
        self.assert_file_roundtrip("[draft].txt", "brackets")

    def test_leading_dash(self):
        self.assert_file_roundtrip("-draft.txt", "leading-dash")

    def test_unicode_vietnamese(self):
        self.assert_file_roundtrip("Báo cáo đã duyệt.txt", "vi")

    def test_unicode_cjk(self):
        self.assert_file_roundtrip("報告書.txt", "cjk")

    def test_unicode_emoji(self):
        self.assert_file_roundtrip("📁-note.txt", "emoji")

    def test_parent_directory_with_space(self):
        folder = self.root / "My Workspace"
        folder.mkdir()
        target = folder / "Báo cáo cuối.txt"
        target.write_bytes(b"test-id=parent-space\n")
        self.assertEqual(target.read_bytes(), b"test-id=parent-space\n")

    def test_nfc_and_nfd_individually(self):
        # Separate subdirectories avoid assuming both names can coexist.
        names = [
            unicodedata.normalize("NFC", "e\u0301.txt"),
            unicodedata.normalize("NFD", "\u00e9.txt"),
        ]
        for index, name in enumerate(names):
            with self.subTest(index=index):
                folder = self.root / f"variant-{index}"
                folder.mkdir()
                target = folder / name
                target.write_text(str(index), encoding="utf-8")
                self.assertEqual(target.read_text(encoding="utf-8"), str(index))

    @unittest.skipIf(os.name == "nt", "Win32 control-character filename limits")
    def test_newline_in_name_posix(self):
        self.assert_file_roundtrip("line1\nline2.txt", "newline")

    @unittest.skipIf(os.name == "nt", "Win32 forbids literal ? and * in names")
    def test_literal_metacharacters_posix(self):
        self.assert_file_roundtrip("a;[b]*?.txt", "metacharacters")

    def test_argument_boundaries(self):
        inspector = self.root / "inspect_argv.py"
        inspector.write_text(
            "import json, sys\n"
            "print(json.dumps(sys.argv[1:], ensure_ascii=True))\n",
            encoding="utf-8",
        )
        values = [
            "Q1 Report.txt",
            "Báo cáo quý 1.txt",
            "-draft.txt",
            "a; echo SECOND",
            "$(date)",
            "",
        ]
        # Windows native argv parsers differ in handling embedded newlines.
        # Test newline argv only on POSIX here; separate Windows test is needed.
        if os.name != "nt":
            values.append("line1\nline2")
        result = subprocess.run(
            [sys.executable, str(inspector), *values],
            cwd=str(self.root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="strict",
            check=True,
            timeout=5,
        )
        self.assertEqual(json.loads(result.stdout), values)
        self.assertEqual(result.stderr, "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
~~~

### 21.2. How to practice

Save the code as `test_special_paths.py` in a study directory containing no sensitive data. When a Python interpreter is verified and permitted, run with the appropriate interpreter:

~~~bash
# On Linux/macOS/WSL:
# python3 test_special_paths.py

# Windows PowerShell/CMD, if python is verified:
# python test_special_paths.py
~~~

These are instructions for the learner; this lesson **does not claim to have executed the suite on the user's machine**. No packages outside the Python standard library are required.

### 21.3. What do these tests actually prove?

- `test_space` and `test_multiple_spaces` verify that the filesystem API opens names containing whitespace accurately.
- `test_leading_dash` proves a name starting with `-` works as an ordinary file through filesystem APIs, without yet testing an external CLI with option parsing.
- `test_nfc_and_nfd_individually` does not force both variants to coexist; each variant round-trips in its own subdirectory.
- `test_newline_in_name_posix` and `test_literal_metacharacters_posix` run only on non-Windows, because Windows pathnames forbid those literal characters.
- `test_argument_boundaries` proves Python forwards each string intact as an argument to the inspector **without passing through a shell**.

### 21.4. Why doesn't the test use a fixed directory?

`tempfile.TemporaryDirectory` creates a new directory per test, avoiding collisions with existing files or concurrent jobs. Cleanup is registered via `addCleanup` so it does not depend on whether each test passes.

### 21.5. What this test does not prove

It does not prove another native CLI handles `--` properly, does not test every Windows/PowerShell/CMD parser, does not simulate permission denials or symlink races, and does not guarantee all Unicode strings can name files on every remote share.

### 21.6. Do not swallow all errors to turn the suite green

If a real environment does not support a case (e.g., a locale/filesystem incapable of representing emoji), report **platform limitation with the exception and OS/filesystem details**, instead of catching all `OSError`s and passing silently. Skip only explicitly justified cases.

### 21.7. `assert` statements do not substitute for checks when optimized

Python strips `assert` statements when run with `-O`. In `unittest`, `self.assertEqual`/`self.assertTrue` are checks enforced by the framework; in serious suites, prefer them over bare `assert`.

### 21.8. Reading back bytes helps catch mojibake

If a program alters UTF-8 content into different bytes whose text looks similar after replacement, `read_bytes() == payload.encode("utf-8")` catches it. Path tests and **file content encoding** tests are distinct checks that belong together whenever an application requires Unicode.

## 22. Testing argument boundaries through Bash and PowerShell

The previous Python suite tested `subprocess`. To test actual shell wrappers, you need a **target inspector** reporting `argv` count/elements and callers written in each shell.

### 22.1. Inspector prints JSON only, without executing input

~~~python
# inspect_argv.py - save in a lab directory you control.
import json
import sys

print(json.dumps({
    "count": len(sys.argv[1:]),
    "argv": sys.argv[1:],
}, ensure_ascii=True))
~~~

The program outputs JSON only; it opens no paths, executes no text as shell source, and makes no network calls.

### 22.2. Bash caller with array

~~~bash
#!/usr/bin/env bash

values=(
    'Q1 Report.txt'
    "O'Brien.txt"
    '[draft].txt'
    '-draft.txt'
    'Báo cáo quý 1.txt'
    ''
)

# Run only if Python/inspector are verified:
# python3 ./inspect_argv.py "${values[@]}"
~~~

In real tests, parse the JSON and assert `count=6` with each value preserved. Never use `eval` or print a command string as a substitute for assertions.

### 22.3. PowerShell caller with array

~~~powershell
$values = @(
    'Q1 Report.txt',
    "O'Brien.txt",
    '[draft].txt',
    '-draft.txt',
    'Báo cáo quý 1.txt'
)

# Run only if interpreter is verified:
# & $python .\inspect_argv.py @values
~~~

When testing empty strings/quotes, record the PowerShell version and native argument-passing mode. Windows PowerShell 5.1 can behave differently from PowerShell 7.3+.

### 22.4. Which parser owns `--`?

In Bash, `--` is a literal word passed to the tool; the target CLI parser may interpret it as "end of options". A `--` at the `kubectl exec --` layer is not automatically `--` for the executable run inside the container.

### 22.5. Compare JSON, do not just eyeball stdout

An inspector printing `"a\\nb"` may be misread when glancing at a console line. Tests should parse the JSON, compare strings containing newlines, and verify exact argument boundaries.

### 22.6. Path to the inspector must come from a trusted source

`./inspect_argv.py`/`.\inspect_argv.py` depends on CWD. In automation, resolve the inspector from a trusted test root so a rogue script with the same name in another CWD cannot be executed.

### 22.7. Use dummy data only

Never pass passwords, access tokens, or sensitive document paths to an `argv` inspector or log. Paths and arguments may be captured in telemetry or process listings.

## 23. Negative testing: invalid paths must fail properly

A test suite with only success cases easily misses an app **opening the wrong file**, **silently trimming names**, **swallowing errors**, or **modifying unexpected data**.

### 23.1. File does not exist

Given `sandbox/missing.txt`, the application should return a clear error (`ENOENT`, `FileNotFoundError`, or contracted exit code), not silently pick another `missing.txt` in CWD.

### 23.2. Path is a directory where the API expects a file

If given the directory `sandbox/reports/`, a file-reading program must report an appropriate error rather than treating the directory as an empty file.

### 23.3. Leading/trailing whitespace in names

On filesystems that allow it, test `" report.txt"` and `"report.txt "` alongside `"report.txt"`, verifying the application does not silently trim data. Windows has trailing-space/period normalization and API restrictions; document limitations explicitly.

### 23.4. Empty, missing, and null differ

`path=""`, an omitted `path` field, and JSON `path:null` have distinct semantics. If an empty path is interpreted as CWD, it may read the wrong resource. Schemas should define expected errors/defaults for each case.

### 23.5. Reserved Windows names

`CON.txt`, `NUL`, or `LPT1` hit special Windows pathname rules. Test that the application rejects or diagnoses them properly per platform instead of assuming normal file creation.

### 23.6. Unrepresentable Unicode input

When converting to a legacy encoding, some code points cannot be encoded; tools should raise an error or use Unicode APIs rather than silently replacing characters with `?` and looking up the wrong name.

### 23.7. Path traversal

An input `../outside.txt` can be a single intact argument yet escape the sandbox root. Tests must expect rejection/containment; never create files outside the sandbox to verify it.

### 23.8. Symlink/junction pointing outside the logical root

For security tests, create two folders **both inside `TemporaryDirectory`**, one as the allowed logical root and one as a target outside the logical root; use dummy files only and verify the application rejects the link per contract.

### 23.9. Permission denied

Use a mock filesystem API or a dedicated sandbox with cleanup; never `chmod`/`chown` real documents. Elevated accounts can access resources standard users cannot, so do not assert all OSes raise `PermissionError` with identical metadata.

### 23.10. Overly long component or path

Length tests must respect filesystem/API bounds without creating thousands of directories. Beyond the limit, the expected outcome is a clear error, never a crash or silent path truncation.

### 23.11. Case conflicts and Unicode normalization collisions

When creating `Report.txt`/`report.txt` or `é.txt`/`e◌́.txt`, observe actual filesystem behavior before demanding two separate files. Never assume every OS enforces a single rule.

### 23.12. Filenames containing newlines in logs

A tool might open the file accurately yet print the raw path across multiple lines, breaking log parsers. Test output/log encoding separately rather than checking file-read success alone.

### 23.13. Do not run destructive payloads to demonstrate injection

Strings like `a; echo SECOND` or `$(date)` suffice to observe `argv`; never use commands that delete files, alter permissions, make network calls, or read secrets. The test's goal is to prove **no out-of-contract commands are created from data**.

### 23.14. Avoid blanket skips or passes

Avoid `except Exception: pass` or skipping every `OSError`. Bugs must fail; skips belong solely to explicitly stated and reported platform limitations.

## 24. Diagnostic matrix: which layer produced the bug?

The same symptom ("file not found") can stem from the shell, CLI parser, CWD, encoding, or filesystem. Every failure should have a **falsifiable hypothesis** and targeted check.

| Symptom | Suspect layer | First check to run |
| --- | --- | --- |
| `Q1 Report.txt` gets split | Bash word splitting or native arguments | `argv` inspector, quote `"$path"` |
| `[draft].txt` picks the wrong file | Wildcard interpretation | PowerShell `-LiteralPath`/file ID |
| `-draft.txt` reports unknown option | CLI parser | `--` if tool supports it, positional contract |
| `a; b.txt` executes a new command | Data re-parsed as shell source | Search for `eval`, `-c`, `Invoke-Expression` |
| `;` prints verbatim | Intact literal data | Do not misclassify as injection |
| `O'Brien.txt` fails in script source | Quote parser | Use variables/argument lists, not source concatenation |
| Name with `*` opens multiple files | Pathname/glob expansion | Quote in Bash, distinguish `GlobPattern` vs `FilePath` |
| Name with newline appears as two records | Delimiters/logging | NUL streams, JSON serialization |
| Multiple spaces collapse to one | Split/trim/normalization | Assert exact string/bytes |
| UTF-8 text prints mojibake | Terminal/pipe encode/decode | Inspect code points/bytes, stdout encoding |
| Emoji renders as empty boxes | Font/console rendering | Check file read-back/`argv`, not just glyphs |
| `é` and `e◌́` collide as one name | Unicode normalization/filesystem | Observe behavior without forcing two files |
| `Report` and `report` collide | Case sensitivity/volume | Test on actual target filesystem |
| File exists yet fails to open | ACL, mount, file type | Actual open operation, identity, error |
| Path missing only in CI | CWD/mount/runner environment | Record CWD, base root, `PATH`, OS |
| Windows fails creating `a?b.txt` | Win32 filename rules | Expected reject/skip with reason |
| Windows `C:foo` points elsewhere | Drive-relative grammar | Use absolute paths and path resolver |
| UNC path slow or inaccessible | Network/share policy | Endpoint, auth, timeout, and ACLs |
| Tool opens same-size file with wrong data | Wrong path/glob match | Case ID inside file, compare bytes |
| Inspector sees right `argv`, app fails | CLI/file API/business layer | Verify file identity and tool contract |
| Bash pipeline returns 0 despite reader error | Pipeline status | `PIPESTATUS`/`pipefail` |
| File vanishes after preflight check | Race/TOCTOU | Handle errors at actual `open` |
| Script has CRLF and shebang fails | Line endings/interpreter | Verify line endings, shebang |
| Passes on Linux, fails on Windows | Different filenames/APIs/encodings | Platform-specific cases/skip reasons |
| Reads fine yet logs show forged lines | Newlines/control characters | Structured logging + escaping |

### 24.1. Evidence should not be only console screenshots

Screenshots hide trailing spaces, zero-width characters, Unicode normalization, and wrapped lines. For tricky cases, capture **escaped `repr`/JSON/code points**, length, and exact bytes where permitted.

### 24.2. Proving one right path differs from proving one right argument

An inspector might show an intact `argv` string while the target tool later trims or globs it. Add a file-content oracle/metadata check to confirm the operation used the right file.

### 24.3. A green test does not prove every platform

On Linux, literal `a*b.txt` can be a valid filename; Windows forbids literal `*` in normal file components. Passing on Linux **does not** prove Windows equivalence.

### 24.4. Proper error reporting matters more than silent ignoring

When a platform does not support a filename, the application should fail clearly with no partial side effects. Tests should not catch and accept any arbitrary exception, as that could mask an unrelated bug.

## 25. Runbook for investigating hard path bugs

This process prioritizes **capturing state -> reproducing in a sandbox -> comparing expected/actual -> fixing the right layer -> adding a regression test**.

### 25.1. Phase A — Record exact inputs and context

1. Record the path's source: CLI, env, config, API, directory scan, or stdin.
2. Record OS name, filesystem/mount/backend, shell, and runtime version if known.
3. Record CWD, permitted root directory, and user/process identity.
4. Record input in escaped JSON/`repr`, not just glyph screenshots.
5. Record code points or bytes if Unicode normalization/encoding is suspected.
6. Never write secret paths, tokens, or customer data to public output.
7. Classify conditions as **valid**, **expected reject**, or **platform-specific skip**.

### 25.2. Phase B — Identify parser boundaries

8. Check whether shell source quotes properly (Bash `"$var"`, arrays, `"$@"`).
9. Check for `eval`, `bash -c`, `Invoke-Expression`, or `cmd /c` constructed from data.
10. Check whether PowerShell `-Path` is interpreting wildcards instead of literals.
11. Check whether names starting with `-` are parsed as CLI options.
12. Check whether filename lists are split by newlines or spaces.
13. Verify whether `subprocess` passes an `argv` list or a shell command string.
14. Check batch/CMD percent/delayed expansion on Windows.
15. Use a JSON inspector to compare **expected vs. actual `argv` arrays**.

### 25.3. Phase C — Verify the filesystem

16. Check whether the path resolved relative to the right CWD/root in **the right process**.
17. Check actual file/directory existence, resource kind, and permissions.
18. Check whether the path was unexpectedly normalized, trimmed, or case-folded.
19. Check symlinks/junctions/mounts and trusted-root containment.
20. Check whether the filename contains characters forbidden by the OS/API.
21. Check Unicode NFC/NFD, locale, and encoding pipeline if suspect.
22. Compare bytes/test IDs from the exact file, not just file size.
23. On network shares, separate network/auth errors from quoting.

### 25.4. Phase D — Evaluate and fix

24. Formulate a concrete testable hypothesis: "split by unquoted expansion", not just "Unicode broken".
25. Propose a fix at the right layer: argument list, `-LiteralPath`, path resolver, JSON encoder, data schema, or CLI parsing.
26. Never alter system `PATH`/CWD, widen ACLs, or rename real data to hide a bug.
27. Write a regression test with the failing case ID inside a private sandbox.
28. Re-run the test under **the exact shell, OS, CWD, and runner** that failed.
29. Verify exit code, stdout/stderr, content oracle, and zero operations outside the sandbox.
30. Document root cause, platform limitation, fix, owner, and reproduction steps.

### 25.5. Redacted bug report template

~~~text
case_id: unicode-nfd-on-shared-volume
platform: <verified OS>
shell: <Bash/PowerShell/CMD/version>
filesystem: <verified type/mount, if permitted>
launcher: <local/SSH/CI/container>
path_source: <CLI/env/API/config>
path_repr: <escaped value; no secrets>
unicode_form: <NFC/NFD/mixed/unknown>
cwd: <trusted path or redacted>
expected_argv_count: <integer>
actual_argv_count: <integer>
expected_file_case_id: <identifier>
actual_file_case_id: <identifier/error>
exit_status: <actual status>
stdout_schema: <valid/invalid>
stderr_redacted: <message without secrets>
classification: <shell/CLI/filesystem/encoding/security>
fix: <reviewed change>
retest_platforms: <observed environments>
~~~

Do not fill guessed values into the report. Any unverified field should read `unknown` rather than fabricating evidence.

## 26. Cross-platform testing in CI

A green test run on a Linux laptop does not prove path behavior on Windows, macOS, WSL, network shares, or containers. When an application truly supports those platforms, CI needs a corresponding **environment matrix**.

### 26.1. Define the axes of the test matrix

| Axis | Scenarios to consider |
| --- | --- |
| OS | Linux, Windows, macOS per support scope |
| Shell | Bash/POSIX `sh`, PowerShell 5.1/7+, CMD when used by the app |
| Python runtime | Versions committed by the application |
| Filesystem | Case-sensitive/insensitive, normalization behavior |
| Locale/encoding | UTF-8, Windows console/native tool behavior |
| Path type | Absolute, relative, parent with spaces, symlink/UNC |
| Process launcher | Direct argv, shell wrapper, CI step, service/container |
| Input category | Whitespace, quotes, glob, dash prefix, Unicode |
| Expected result | Pass, expected reject, documented skip |

You do not need every combination if the product does not support them. You must **state the supported scope explicitly** instead of letting a green badge hide untested environments.

### 26.2. Build a job with a clear contract

A test job can execute:

~~~text
Step 1: checkout source into workspace path with spaces (if supported)
Step 2: identify shell/OS/locale/runtime
Step 3: run filesystem unit tests in per-test TemporaryDirectory
Step 4: run argument-inspector tests on supported native process APIs
Step 5: run application integration tests with real CLI contract
Step 6: collect structured test report (redacted)
Step 7: report failures, skips and unsupported cases separately
~~~

### 26.3. CI workspace names should also be fixtures

Checking out a project into `C:\CI Jobs\Dự án Demo\` or `/tmp/CI Work/Báo cáo/` catches scripts that quoted the **filename** yet forgot to quote **the project root or executable path**. Default CI paths often lack spaces, so set up a controlled workspace within the job scope.

### 26.4. Do not alter machine-wide `PATHEXT`/locale for tests

Configure environments at the process/job level within permitted CI scope. Altering system-wide locales or code pages can interfere with parallel jobs. Use isolated runners and record changes in job config.

### 26.5. Containers do not replace Windows tests

Linux containers on Docker Desktop still use a Linux kernel/VM backend with Linux filename semantics inside the container. They **do not replace** running native Windows processes on Windows filesystems/APIs.

### 26.6. WSL is not identical to all Linux production environments

WSL on a mounted Windows drive behaves differently from WSL's ext4 filesystem and Linux cloud VMs. If a bug involves Windows/Linux interoperability or file watching, verify the exact mount/backend instead of simply writing "tested on Linux".

### 26.7. Explicitly report skipped cases

~~~text
PASS: spaces-in-parent (Windows native)
PASS: Vietnamese NFC round-trip (Windows native)
SKIP: newline-filename (Win32 control character rules)
SKIP: literal-question-mark (Win32 filename rules)
FAIL: leading-dash through report-cli (CLI option parsing)
~~~

This is a **hypothetical report example**, not an actual run log. `SKIP` is valid only for verified platform limits; regressions on supported features must be `FAIL`.

### 26.8. Verify process exit/status and artifacts

CI checking only the exit code of a pipeline's last command can miss producer errors. Alongside exit codes, verify the JSON/JUnit report is completely generated, parses cleanly, and every expected case actually ran or skipped with a reason.

### 26.9. Never let tests alter another job's data

Use per-job `TemporaryDirectory`/sandboxes instead of a shared `/tmp/test`; avoid creating excessively long, unbounded, or disk-filling paths. Monitor runner cleanup and disk quotas when jobs are killed.

### 26.10. Reproducibility requires tool versions

Record Python/PowerShell/shell versions, OS image, runtime, filesystem mount, code page/locale, app/CLI version, and package lockfiles where applicable. A log saying only "Windows" or "Linux" is not enough to reproduce encoding or path-resolution bugs.

## 27. Security and data integrity in path tests

Filenames are **potentially external data**. Verifying proper quoting does not mean every path is authorized for read/write.

### 27.1. Write files only under temporary directories you created

Never practice `rm -rf "$path"`, `Remove-Item -Recurse`, or overwriting user-supplied files. In Python, the `TemporaryDirectory` context manager manages cleanup for the root it created.

### 27.2. Do not use Administrator/root privileges to mask errors

If a script runs only with elevated privileges, the true bug may be ACL, ownership, or mount policy. Check actual process permissions and design least-privilege tests rather than elevating by default.

### 27.3. Escaping does not replace containment

Bash `"$path"` and PowerShell `-LiteralPath` preserve literal values, yet **do not protect** against `../`, symlinks, junctions/reparse points, or paths inside unauthorized mounts.

### 27.4. CLI parser vs. shell parser boundaries

`--` can stop a CLI from reading `-draft.txt` as a flag when supported; it does not stop a path from targeting sensitive files. Never pass user input to `eval`, `Invoke-Expression`, or `cmd /c` command strings.

### 27.5. Control characters in logs

Filenames containing newlines, tabs, ANSI escapes, or invisible characters can cause log forging or unreadable reports. Use structured logs/JSON, length bounds, output-format escaping, and sensitive-data redaction.

### 27.6. Paths can reveal identity and topology

Full paths frequently contain usernames, home directories, customer names, share servers, or internal project names. Collect path metadata in CI/security reports under least privilege; replace paths with case IDs or redacted placeholders when sharing.

### 27.7. Test symlinks safely inside a sandbox

To test link traversal, create a dummy target **still inside `TemporaryDirectory`**, yet outside the logical allowed root. Never point test links to `/etc`, system registries, real network shares, or production files.

### 27.8. TOCTOU requires API solutions, not just preflight checks

An `exists`/`resolve` check before opening a file does not prevent an adversary from swapping a symlink between check and use. For applications with real threat models, use OS-specific file APIs/handles and operation-level access control.

### 27.9. Unicode confusables in security

Two visually similar filenames can have distinct code points (e.g., Latin letters vs. homoglyphs from another script). Never use displayed glyphs as identity, authorization, or unique keys; when needed, log Unicode code points or normalized forms per policy.

### 27.10. Never use destructive payloads when testing injection

Strings like `a; echo SECOND`, `$(date)`, and `-draft.txt` are enough to verify argument boundaries and option parsing. There is no need to execute delete commands, create backdoors, upload secrets, or touch resources outside the sandbox.

## 28. Twelve real-world testing scenarios

### 28.1. Case A — Report with a space in its basename

**Context:** A Bash script works on `report.csv` yet fails to read `Q1 Report.csv`.

**Analysis:** Check whether the caller uses `"$path"` or an array instead of renaming the file. The inspector test must observe **one argument** `Q1 Report.csv`, followed by comparing sandbox file contents.

### 28.2. Case B — Spaces in the executable's directory

**Context:** A Windows script invokes `C:\Program Files\Approved Tool\tool.exe` and reports command not found.

**Analysis:** Check that the executable path is quoted in CMD source or invoked with `& $exe` in PowerShell. Do not pack path + arguments into a single string for `Invoke-Expression`. Tests must cover absolute executable paths containing spaces.

### 28.3. Case C — PowerShell file containing square brackets

**Context:** Both `report[1].txt` and `report1.txt` exist. `Get-Content -Path $file` reads unexpected contents.

**Analysis:** `-Path` can interpret `[1]` as a wildcard. For a literal filename, use `-LiteralPath` and assert file contents carrying distinct case IDs.

### 28.4. Case D — Name starting with `-`

**Context:** Filename `-draft.csv` arrives as one `argv` element yet the tool reports "unknown option".

**Analysis:** Quoting preserved the shell boundary; the bug sits in **the CLI option parser**. Use `--` if supported by the tool, or use another path/flag contract. Test both accurate file opening and status.

### 28.5. Case E — Vietnamese prints as mojibake

**Context:** The app reads `Báo cáo.txt` successfully, yet CI logs display `BÃ¡o cÃ¡o.txt`.

**Analysis:** This may be a stdout encode/decode bug rather than a filesystem path bug. Inspect exact bytes/code points and JSON parsing before renaming files or changing system-wide locales.

### 28.6. Case F — Two visually identical Unicode names

**Context:** A user enters `é.txt`, yet the system produces `e + combining acute`.

**Analysis:** Compare `unicodedata.normalize`, path `repr`/code points, and actual volume behavior. Do not force both names to coexist on all filesystems; state the app's normalization contract clearly.

### 28.7. Case G — Newlines drop files when using `find`/`ls`

**Context:** A Bash script runs `for f in $(ls)` and mishandles filenames containing newlines.

**Analysis:** Filename boundaries were lost via command substitution and splitting. Use filesystem APIs or NUL-delimited tools like `find -print0` with Bash `read -d ''` on supporting systems. Tests must compare file counts and exact names.

### 28.8. Case H — Windows reserved filename

**Context:** A unit test tries creating `CON.txt` and fails on Windows while passing on a Unix filesystem.

**Analysis:** This is a platform path rule, not necessarily an app bug. Classify as expected reject/skip with reason while maintaining separate coverage for Windows-specific error handling.

### 28.9. Case I — CI CWD differs from laptop

**Context:** A script locates `./data/My Report.csv` locally, yet CI reports file missing.

**Analysis:** Identify `cwd` in the exact CI step and project root instead of assuming `./` is the script directory. Use absolute paths derived from a known workspace or a controlled subprocess `cwd`.

### 28.10. Case J — Impact of case sensitivity

**Context:** A test creates `Report.txt` and `report.txt` on Linux, yet file counts differ on a Windows/macOS volume.

**Analysis:** Record the specific filesystem's case-sensitivity behavior. If the app commits to cross-platform name management, add collision policies or expected rejections; never force all OSes to distinguish case identically.

### 28.11. Case K — Path containing a colon

**Context:** An application creates `a:b.txt` on Linux yet fails under Win32 path APIs.

**Analysis:** Colons have drive/stream semantics on Windows and are disallowed as literal characters; on POSIX they are typically valid. Test on the target OS and report platform constraints rather than silently stripping colons and opening a different name.

### 28.12. Case L — Proper quoting yet file outside sandbox

**Context:** A CLI uses a valid argument list, yet user path `../private/config` makes the app read outside the allowed root.

**Analysis:** This is path traversal/authorization, not a shell quoting bug. Test containment and symlink rules with dummy data inside a temporary root using OS permissions and proper app logic.

### 28.13. How to write a case conclusion

A good conclusion follows this template:

~~~text
Case: leading-dash
Input: "-draft.txt"
OS/shell: verified from test environment
Expected: CLI reads the sandbox file as positional path
Observed: argv preserved, CLI parser treated it as an option
Root cause layer: target CLI option parsing
Fix: use documented end-of-options behavior or path API
Regression: same file ID and content checked, status verified
~~~

This example is hypothetical, **not observed execution output**. A real test report must substitute actual evidence without exposing sensitive paths or tokens.

### 28.14. Do not confuse a workaround with a root-cause fix

Renaming `Q1 Report.csv` to `Q1_Report.csv` can make one test pass without proving the script handles spaces properly. Design tests around **the supported filename contract**, fix argument handling, and keep the triggering case in the regression suite.

## 29. Self-check exercises with answers

These questions focus on **the failing layer** and concrete test oracles. No real programs need to be run in production.

### Exercise A — Why test filenames with spaces?

**Q:** Does a script succeeding on `report.txt` prove it handles `Q1 Report.txt` properly?

**A:** No. If Bash expansion is unquoted, a name with spaces can split into multiple arguments. Add tests for exact `argv` count/value and sandbox file contents.

### Exercise B — Spaces in parent directories

**Q:** The basename is quoted, yet the parent path `My Workspace` remains unquoted. What test should be added?

**A:** Test **the full path** with spaces in parent directories, not just the filename. Build a single complete path string and quote it at use sites or use a `Path` API.

### Exercise C — Two consecutive spaces

**Q:** Input `a  b.txt` is written as `a b.txt`. What test catches this?

**A:** Compare exact strings/`argv` or the actual filename and contents, rather than merely checking that the tool returned exit 0.

### Exercise D — Filenames with apostrophes

**Q:** Is `O'Brien.txt` always forbidden on Linux/Windows?

**A:** No. It is normally valid filename data. What needs fixing is source quoting/parsing if the script builds literals improperly; use variables or argument lists to preserve it.

### Exercise E — Bash expansion of `;`

~~~bash
value='a; echo SECOND'
printf '%s\n' "$value"
~~~

**A:** Prints one string; `;` inside the value does not automatically become a command separator. Command injection risk arises when re-parsing data as source via `eval`/`bash -c`.

### Exercise F — Filename containing `*`

**Q:** An app must open the literal file `a*b.txt` on Linux; the author forgot to quote `$file`. What goes wrong?

**A:** Pathname expansion can match multiple files; quote `"$file"` or use a filesystem API. If the app actually expects a glob pattern, that is a different API contract.

### Exercise G — PowerShell `[draft].txt`

**Q:** `Get-Item -Path $file` picks the wrong file when `$file='[draft].txt'`. What should you use?

**A:** For supporting cmdlets, `-LiteralPath` preserves literal pathnames; add a content oracle to prove the right file was selected.

### Exercise H — Filename starting with `-`

**Q:** Bash uses `"$file"` yet the CLI still treats `-draft.txt` as a flag. Why?

**A:** The shell preserved the boundary; the bug is in the **CLI option parser**. Use `--` if the tool supports it or use another path-passing contract, and test the real CLI.

### Exercise I — Filenames with newlines

**Q:** Why does `for f in $(ls)` lose boundaries?

**A:** Command substitution, newline/word splitting, and globbing make the filename list unrecoverable. Use filesystem APIs or NUL-delimited streams on supporting platforms.

### Exercise J — Filenames containing NUL

**Q:** Should we test successfully creating a file whose name contains a NUL byte on Linux?

**A:** No; POSIX filename components cannot contain NUL. The expected outcome is explicit rejection with no unintended file created.

### Exercise K — Unicode NFC/NFD

**Q:** Are `é.txt` (NFC) and `e + combining acute` (NFD) guaranteed to create two distinct files?

**A:** No. It depends on filesystem normalization/equivalence. Test each form separately and observe collision behavior if needed by the use case.

### Exercise L — Garbled Unicode display

**Q:** The app reads the file cleanly yet the terminal prints `BÃ¡o cÃ¡o`. Should we immediately rename the file?

**A:** Not yet. It may be a stdout encoding/decoding bug. Check code points/bytes and filesystem read-back before touching the path.

### Exercise M — `a?b.txt` on Windows

**Q:** Why can a test creating this name fail on Windows even though it passes on Linux?

**A:** `?` is a forbidden character in standard Win32 filename components; do not mark this as a regression of Linux behavior. Configure expected rejection or a documented skip on Windows.

### Exercise N — Windows path `C:foo`

**Q:** Are `C:foo.txt` and `C:\foo.txt` identical?

**A:** No. The first is drive-relative in Windows path grammar; the second is an absolute path on drive C's root. Use a resolver/`Path` API and test CWD/drive state properly.

### Exercise O — Windows UNC paths

**Q:** If `\\server\share\Báo cáo.txt` fails, is it definitely a quoting bug?

**A:** No. It could be DNS, network, share, ACL, or credential failure. First verify proper path escaping and tool parsing, then verify share access in an authorized environment.

### Exercise P — Windows long paths

**Q:** Is prepending `\\?\` to every path string always the right solution?

**A:** No. That prefix carries special Windows semantics, and OS/application/filesystem long-path support still applies. Test the exact API rather than prepending the prefix unconditionally.

### Exercise Q — Filename case conflicts

**Q:** Are `Report.txt` and `report.txt` guaranteed to remain independent on macOS/Windows?

**A:** No. It depends on filesystem/volume/directory case sensitivity. Test actual behavior and design collision policies if cross-platform support is required.

### Exercise R — CWD in CI

**Q:** An app takes `./data/Q1 Report.csv`; when run from another CWD, which file does it open?

**A:** Relative paths resolve against the process CWD running the app, not automatically the script directory. Tests should set CWD explicitly or pass absolute paths inside a sandbox.

### Exercise S — PowerShell native args

**Q:** Does `Start-Process -ArgumentList @('--input','Q1 Report.txt')` always preserve exact `argv`?

**A:** Do not assume so universally, because versions/APIs may join arguments into a command-line string that the target parses differently. Use an `argv` inspector or the appropriate `ArgumentList` API.

### Exercise T — CMD exclamation marks

**Q:** In which batch context can the filename `a!b.txt` be mangled?

**A:** When delayed expansion `!VAR!` is enabled or CMD code parses values in a way that gives `!` special meaning. Test explicitly with both `EnableDelayedExpansion` and `DisableDelayedExpansion`.

### Exercise U — Double dash `--`

**Q:** Does `--` automatically protect every file path in every CLI?

**A:** No. It is a convention in many CLI parsers, not every tool. Nor does it guard against path traversal or filesystem permissions.

### Exercise V — `TemporaryDirectory`

**Q:** Why do tests use `TemporaryDirectory` instead of a fixed `/tmp/test`?

**A:** It creates an isolated space, reducing collisions and the risk of writing/deleting preexisting files; cleanup ties to the test lifecycle. All input filenames must still stay within the managed area.

### Exercise W — Wrong file read with identical size

**Q:** The app opens file A instead of B, and both are 10 bytes. Will checking only `stat().st_size` catch the bug?

**A:** Not reliably. Write case-specific contents and compare bytes or file identity per contract; never use size as sole proof.

### Exercise X — Pipeline exit status

**Q:** A reader returns 7, the final formatter in the pipeline returns 0; the script uses default pipeline status and reports success.

**A:** The reader's failure can be lost. In Bash, capture `PIPESTATUS` immediately after the pipeline or enable `pipefail` per contract; also verify valid output files/JSON.

### Exercise Y — Skipping all `OSError`s

**Q:** Why is `except OSError: skipTest("unsupported")` in every filename test a bad practice?

**A:** It can hide real permission or path-handling bugs that need fixing. Skip only explicitly identified unsupported conditions, and let unexpected errors fail loudly.

### Exercise Z — What truly proves end-to-end correctness?

**Q:** The inspector receives one intact Unicode `argv`, yet the CLI picks the wrong file. Has the test passed?

**A:** No. The inspector verifies argument transport only. End-to-end testing also requires CLI option behavior, CWD/path resolution, file contents/identity, exit code, and scoped side effects.

### 29.1. True/False table

| Statement | True/False | Reason |
| --- | --- | --- |
| "Unquoted Bash variables only fail when names have spaces" | False | Globbing, tabs/newlines, and more also trigger |
| "`"$path"` preserves one word from parameter expansion" | True | Prevents ordinary splitting/globbing |
| "A `;` inside a Bash variable automatically creates a new command" | False | Not re-parsed as syntax automatically |
| "`eval` can turn data into shell code" | True | Adds an extra parse pass |
| "PowerShell `-Path` always treats filenames literally" | False | Cmdlets apply wildcard semantics |
| "`-LiteralPath` prevents path traversal by itself" | False | Does not replace authorization |
| "A file starting with `-` can be parsed as a CLI option" | True | Tool option parsers read leading hyphens |
| "Every CLI supports `--`" | False | Depends on each tool's contract |
| "POSIX filenames can contain newlines" | True | When supported by filesystem/API |
| "POSIX filenames can contain NUL" | False | NUL terminators are invalid |
| "`ls` output is a safe filename list format" | False | Newline and escaping ambiguity |
| "NUL separators fit because POSIX filenames cannot contain NUL" | True | Preserves record boundaries |
| "Typical Windows allows literal `?` in filenames" | False | Win32 pathnames typically forbid it |
| "`C:foo` and `C:\foo` are identical" | False | Drive-relative vs. absolute |
| "All Win32 long paths work by prepending `\\?\`" | False | API/filesystem/app conditions apply |
| "An emoji showing as a box proves the path is broken" | False | Can be just a font issue |
| "UTF-8 bytes and Windows UTF-16 APIs share one representation" | False | Different encodings |
| "NFC/NFD are always two separate filenames on every FS" | False | Normalization/case rules vary by FS |
| "Case sensitivity must be tested on the real volume" | True | Cannot be hardcoded from OS name alone |
| "Path tests should use an isolated sandbox" | True | Reduces collisions and external impact |
| "If a file exists when checked, opening it will surely succeed" | False | Permissions and TOCTOU races exist |
| "Filenames can be read accurately yet stdout encoding fails" | True | Display layer differs from FS layer |
| "`shell=False` guarantees the target CLI uses the right path" | False | CLI parser and CWD still matter |
| "Process exiting 0 proves it opened the right file" | False | Requires a content oracle |
| "SKIP due to platform limitation counts as a passing test" | False | It marks an untested case |
| "Intact `argv` is only one part of end-to-end testing" | True | Still need actual files and side effects |

## 30. Pre-deployment checklist for testing tricky paths

- [ ] Have I identified supported operating systems, filesystems, runtimes, and shells?
- [ ] Do I separate **path string**, **shell word**, **process argument**, and **actual file**?
- [ ] Have I identified the path source: CLI, config, env, request, directory scan, or stdin?
- [ ] Do I understand quoting belongs to Bash/PowerShell/CMD parsers with no single universal escape?
- [ ] Do I have at least one baseline case `report.txt`?
- [ ] Have I tested a basename with spaces: `Q1 Report.txt`?
- [ ] Have I tested a parent directory with spaces: `My Workspace/Báo cáo.txt`?
- [ ] Have I tested multiple spaces and leading/trailing spaces where OS rules allow?
- [ ] Have I tested apostrophes in filenames?
- [ ] Have I tested double quotes where supported by the platform?
- [ ] Have I tested names with `[`, `]`, `*`, `?` where valid?
- [ ] Do I distinguish literal filename inputs from glob patterns?
- [ ] Have I tested filenames starting with `-` and CLI end-of-options behavior?
- [ ] Have I tested `;`, `&`, `$`, `%`, and `!` against the relevant parsers?
- [ ] Do I understand `$(...)` text inside a Bash variable does not auto-execute?
- [ ] Have I avoided `eval`, `Invoke-Expression`, or `cmd /c` to "fix" quoting?
- [ ] Have I tested Bash `"$var"` when passing literal paths?
- [ ] Have I tested Bash `"${args[@]}"` when forwarding multiple arguments?
- [ ] Have I tested Bash `"$@"` in wrapper scripts?
- [ ] Have I avoided parsing filename lists from `ls` output by whitespace/newlines?
- [ ] When handling newline-containing filenames on POSIX, do I use NUL delimiters or filesystem APIs?
- [ ] Do I know POSIX filenames cannot contain NUL?
- [ ] Have I avoided assuming `read -d` or Bash arrays work in every POSIX `sh`?
- [ ] For PowerShell cmdlets, did I check `-LiteralPath` when literal pathnames are desired?
- [ ] Do I distinguish PowerShell cmdlet parameter binding from native argument passing?
- [ ] Have I tested empty arguments/embedded quotes on the exact PowerShell version?
- [ ] Have I avoided treating `Start-Process -ArgumentList` as an absolute guarantee of `argv` boundaries?
- [ ] Do I know Windows batch/CMD has percent/delayed expansion distinct from Bash?
- [ ] Have I tested filenames containing `!` when batch uses delayed expansion?
- [ ] Have I avoided assuming `.cmd`/`.bat` files are native executables bypassing CMD?
- [ ] Do I pass executable paths and arguments separately without concatenating command source strings?
- [ ] Do I have an `argv` inspector or test oracle measuring exact counts and individual arguments?
- [ ] Have I compared exact values instead of just printing pretty command lines?
- [ ] Have I tested empty strings, missing fields, and nulls per schema?
- [ ] Have I verified CLI option parsers when filenames start with `-`?
- [ ] Have I used `Path`/filesystem APIs to join and open paths properly per OS?
- [ ] Do I distinguish relative paths, absolute paths, CWD, and script directories?
- [ ] Have I avoided assuming `C:foo` equals `C:\foo` on Windows?
- [ ] Do I understand UNC paths require network/share permissions, not just quoting?
- [ ] Have I avoided blindly prepending `\\?\` to all Windows paths?
- [ ] Have I tested Windows reserved names and forbidden characters for expected rejection?
- [ ] Have I accounted for Windows trailing-period/space behavior when relevant?
- [ ] Have I tested overly long filenames against actual filesystem/API limits?
- [ ] Have I tested real accented Vietnamese, CJK, and emoji?
- [ ] Have I tested NFC/NFD without assuming both forms are always independent on every FS?
- [ ] Have I tested mixed-case filenames on supporting volumes?
- [ ] Have I avoided using `lower()`/`casefold()` as a universal path comparator across OSes?
- [ ] Do I distinguish stdout encoding errors from filesystem path errors?
- [ ] Have I inspected locale/console encoding when Unicode renders incorrectly?
- [ ] Have I avoided using glyph/font appearance as the sole test oracle?
- [ ] Have I verified UTF-8 text and raw bytes if the application requires exact preservation?
- [ ] Do I use escaped JSON/`repr` to inspect newlines and invisible characters?
- [ ] Do I know `Path.exists()` does not replace error handling on the actual operation?
- [ ] Have I checked symlinks, Windows reparse points, and mount namespaces where relevant?
- [ ] Have I avoided using string prefixes to prove a path resides inside a trusted root?
- [ ] Have I tested path traversal with dummy data in a sandbox without touching real files?
- [ ] Have I verified process permissions without elevating privileges?
- [ ] Do I have tests for missing files, directories passed instead of files, and permission failures where appropriate?
- [ ] Have I placed distinct case ID contents inside files to catch opening the wrong file?
- [ ] Do I have assertions for exit codes, stdout/stderr, and result schemas?
- [ ] Have I prevented Bash pipeline status from masking producer failures?
- [ ] Do I distinguish true FAILs from SKIPs due to unsupported platforms?
- [ ] Have I avoided swallowing every `OSError` just to make tests green?
- [ ] Do I use `TemporaryDirectory` or a private test-owned sandbox?
- [ ] Have I avoided running `rm -rf`/`Remove-Item -Recurse` on user-supplied paths?
- [ ] Have I kept sensitive data/secrets out of `argv`, test filenames, and CI logs?
- [ ] Have I recorded OS/runtime/filesystem/shell versions for reproducibility?
- [ ] Have I tested in CI on the exact OSes/platforms the product supports?
- [ ] Do I distinguish Linux container tests from native Windows filesystem tests?
- [ ] Have I tested checking out the project into a workspace path containing spaces?
- [ ] Do I have dedicated regression tests for each historical failure case?
- [ ] Have I verified business outcomes and zero side effects outside the sandbox?
- [ ] Can I pinpoint whether a bug lies in the shell, `argv`, CLI parser, filesystem, encoding, or authorization?

### 30.1. Decision tree when a tricky-character path fails

~~~text
Input path (Unicode / spaces / special characters)
                     |
                     v
          Path allowed by schema?
                   /   \
                 No     Yes
                 |       |
           Explicitly    v
             reject    Does shell/source re-parse data?
                        /   \
                      Yes    No
                      |      |
               Fix quoting/  v
               API boundary  Exact argv at target process?
                               /  \
                             No    Yes
                             |      |
                      Fix caller    v
                                  CLI reads path as file or option/glob?
                                         /  \
                                      Wrong  Right
                                       |      |
                                  Fix CLI     v
                                  contract   Filesystem opens right object?
                                              /  \
                                            No    Yes
                                            |      |
                                   Fix cwd/OS/   v
                                   mount/path   Exact bytes/content/status?
                                                  /  \
                                                No    Yes
                                                |      |
                                           Fix encoding  PASS within tested
                                           /business     scope
~~~

### 30.2. Conclusion criteria table

| Conclusion | Minimum evidence required |
| --- | --- |
| **Path transmitted intact** | Exact `argv` count/values; no lost spaces/Unicode |
| **Path interpreted accurately** | CLI does not confuse options/globs; right CWD/root |
| **Right file opened** | File identity/case content; no unintended mount/symlink redirect |
| **Characters preserved accurately** | Unicode text/bytes per encoding contract |
| **Workflow succeeded** | Exit status, output schema, zero out-of-scope side effects |
| **Cross-platform supported** | Test evidence on every announced platform; explicit skips |

### 30.3. Five quick rules to remember

1. **Keep inputs as data:** never concatenate paths into shell code and re-parse them.
2. **Use structured interfaces:** arrays/`argv`, `-LiteralPath`, or filesystem APIs.
3. **Measure real outcomes:** never infer from displayed command lines; verify arguments, file contents, and exit codes.
4. **Acknowledge OS differences:** POSIX filenames, Windows reserved names, Unicode normalization, and case behavior are not identical.
5. **Test in a sandbox first:** open/write only temporary files owned by the test, with scoped cleanup and no elevated privileges.

**Conclusion:** Testing **paths with spaces, special characters, or Unicode** means testing **the boundaries among shells, argument parsers, filesystems, and encodings** — not merely "trying weird filenames". Bash requires quoted expansions, arrays, and NUL-delimited filenames when appropriate; PowerShell requires distinguishing `-Path` from `-LiteralPath` and testing native arguments per version; CMD/batch has its own percent/delayed expansion rules. In Python and languages with process APIs, prefer passing **the executable plus individual arguments** and using filesystem APIs to verify the actual file. A safe test suite needs a matrix of valid/invalid cases by OS, fixtures inside `TemporaryDirectory`, exact byte/content comparisons, status/stdout/stderr checks, Unicode NFC/NFD tests, and multi-platform CI results. When a bug appears, pinpoint **which layer broke the boundary or altered the path's meaning**, fix it at that layer, and keep a regression test; that is the foundation for reliable shell and OS-environment automation.
