# Batch Parameters and Path Information Expansion

In Windows **Command Prompt (CMD)**, a `.bat` or `.cmd` file can accept parameters when invoked from a terminal, shortcut, another application, or an automated task. For example:

~~~bat
inspect-file.cmd "C:\Work\My Project\report final.csv"
~~~

How does the script extract the exact filename, parent directory, extension, absolute path, or file size without manually splitting strings on `\` or dots? CMD provides **positional parameters** like `%1` and **modifiers** like `%~f1`, `%~dp1`, `%~nx1` to solve this problem.

However, CMD has quirks that make handling paths and arguments error-prone: parameters can carry quotes, `%0` differs from `%1`, `%*` does not change with `SHIFT`, `%VAR%` expansion in parenthesized blocks can happen **before individual commands execute**, and filenames with special characters are not always safe if embedded directly into a command string.

The lesson **"Batch Parameters and Path Information Expansion"** belongs to the **CMD and Batch** chapter of module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Its content connects shells, quoting, paths, environment variables, I/O, and exit codes with safe batch-scripting practice; it also contrasts PowerShell and Bash so you know when to choose a better tool.

> **Scope:** Examples inside `bat` blocks are **contents of a `.cmd` or `.bat` file** unless noted otherwise. `C:\...` paths are illustrative and do not imply existence on your machine. The lesson uses `cmd.exe` features and generally assumes **command extensions are enabled**; managed Windows environments may alter that setting. Do not use the path-handling examples below as a security parser for untrusted input or filenames containing arbitrary combinations of special characters.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain parameters `%0`, `%1` through `%9`, and `%*` when running batch files.
- Distinguish **raw parameters**, **outer-quote stripping** (`%~1`), and **path attribute expansion** (`%~f1`, `%~dp1`, `%~nx1`).
- Extract drive, directory portion, base name, extension, full path, file attributes, modification time, and file size.
- Use `%~dp0` to reference files bundled alongside the script without relying on the caller's working directory.
- Distinguish absolute, relative, UNC, and `C:relative` paths on Windows.
- Know the limits of short paths `%~s1` and searching along `PATH` with `%~$PATH:1`.
- Use `SHIFT`/`SHIFT /1` to process many arguments, understanding why `%*` does not reflect those shifts.
- Distinguish **batch argument** modifiers (`%~f1`) from **`FOR` variable** modifiers (`%%~fF`).
- Avoid errors with quoting, echo, spaces, `%`, `!`, `&`, `|`, `^`, and parentheses.
- Understand CMD's **parse-time** variable expansion and choose delayed expansion by context.
- Verify a path exists and is the right file/directory type before reading metadata or performing tasks.
- Return meaningful error codes with `EXIT /B` and check `ERRORLEVEL` at the right time.
- Compare accessing parameters/script directories in PowerShell and Bash.
- Write a read-only path-diagnostic batch script handling ordinary names with spaces.
- Know when complex inputs, Unicode, JSON, or security requirements call for PowerShell/.NET/APIs.

## 2. How Is a Batch File Invoked and How Are Parameters Passed In?

When a shell or program launches a batch script, `cmd.exe` parses its command line and supplies positional parameters to the script.

~~~text
cmd.exe
  └── call inspect-file.cmd "C:\Lab Files\report.csv" verbose
                            │                       │
                            ▼                       ▼
                           %1                      %2

%0 refers to the currently running batch command
%* represents the entire arguments portion per CMD rules
~~~

Example saved as `show-args.cmd`:

~~~bat
@echo off
echo Script: %0
echo First: %1
echo Second: %2
echo All: %*
~~~

Invoked from Command Prompt:

~~~bat
show-args.cmd "C:\Lab Files\report.csv" verbose
~~~

Illustrative output:

~~~text
Script: show-args.cmd
First: "C:\Lab Files\report.csv"
Second: verbose
All: "C:\Lab Files\report.csv" verbose
~~~

**Note:** `%0` can be the invoked name, a relative path, or a quoted form depending on how the script was invoked. Do not assume `%0` itself is an absolute path. `%~f0` is what requests expansion to full path form per CMD rules.

## 3. Positional Parameter Table: `%0` Through `%9`

| Token in batch | Common meaning |
| --- | --- |
| `%0` | Information about the current batch command/invocation itself |
| `%1` | First argument |
| `%2` | Second argument |
| `%3` through `%9` | Subsequent arguments in the current positional window |
| `%*` | Entire argument list per batch rules; excludes `%0` |
| `SHIFT` | Shifts positional parameters to access subsequent arguments |
| `%~1` | Argument 1 after stripping matching outer quotes |
| `%~f1` | Interpret argument 1 in full path form |
| `%~dp0` | Drive + directory portion of the batch file's path |

### Why Is There `%9` Yet `%10` Does Not Mean "Tenth Argument"?

In standard batch syntax, `%10` is not valid syntax for the tenth position; it can be parsed as parameter `%1` followed by the character `0`. To iterate beyond nine parameters, use **`SHIFT`** or choose a different interface.

### Arguments May Be Omitted

If the caller only passes:

~~~bat
show-args.cmd alpha
~~~

then `%2` is empty under normal expansion. A batch script must **validate required arguments** rather than assuming every positional variable holds valid content.

## 4. `%*` Is Not Equivalent to a Typed Array of Arguments

In a batch script:

~~~bat
@echo off
echo First=%1
echo All=%*
~~~

`%*` represents the argument portion supplied by CMD. It is **not** a collection API guaranteeing preserved types or exact `argv` reconstruction across all combinations of quotes and special characters.

This differs from Bash `"$@"` or an argument array already tokenized by another parser into discrete elements.

### Several Scenarios

~~~bat
demo.cmd alpha beta
demo.cmd "alpha beta" gamma
demo.cmd "" gamma
~~~

These invocations differ in whitespace and quoted arguments. When evaluating:

- Which position holds which argument?
- Are quotes present inside `%1`?
- Is an empty argument `""` distinguished from a missing argument?
- Is the actual caller `cmd.exe`, PowerShell, or the `CreateProcess` API?

Answer these questions **before** designing parsing logic or reconstructing a command line from `%*`.

## 5. `%1` and `%~1`: Input Quotes

If invoked as:

~~~bat
demo.cmd "C:\Work Area\report.csv"
~~~

then in normal batch execution:

~~~text
%1     → "C:\Work Area\report.csv"
%~1    → C:\Work Area\report.csv
~~~

The `~` modifier removes outer quotes per parameter-expansion syntax. It does **not** make arbitrary strings safe paths, strip mid-string quotes, or validate filenames.

### Do Not Write Commands Using Unquoted Stripped Values

Unsuitable when the path contains spaces:

~~~bat
type %~1
~~~

Prefer with **ordinary path names properly quoted by the caller**:

~~~bat
type "%~1"
~~~

**Reason:** `%~1` extracts the path without wrapper quotes; the new quotes wrap **the entire expanded value** when passed as a command argument.

### This Is Not an Anti-Injection Mechanism

If data comes from untrusted sources and contains embedded quotes/metacharacters, `type "%~1"` does not guarantee escaping every case. Never concatenate data unconditionally into `cmd /c` or `CALL` assuming quotes make it safe.

## 6. The Batch Path Modifier Set

Suppose the first argument is:

~~~text
"C:\Projects\Sample Folder\logs\report.final.txt"
~~~

Expressions:

| Expression | Requested component | Illustrative example |
| --- | --- | --- |
| `%~1` | Strip wrapper quotes | `C:\Projects\Sample Folder\logs\report.final.txt` |
| `%~f1` | Full path | `C:\Projects\Sample Folder\logs\report.final.txt` |
| `%~d1` | Drive | `C:` |
| `%~p1` | Directory portion | `\Projects\Sample Folder\logs\` |
| `%~n1` | Filename without final extension | `report.final` |
| `%~x1` | Final extension | `.txt` |
| `%~s1` | Path using short names when available | System-dependent |
| `%~a1` | File attributes | Attribute flag string when file exists |
| `%~t1` | File modification time | Locale-dependent date/time string |
| `%~z1` | File size | Byte count, if matching file exists |
| `%~$PATH:1` | Search filename in `PATH` directories | Found full path, or empty if not found |

Modifiers can be combined. Among them, `%~dp1`, `%~nx1`, `%~dpnx1`, and `%~ftza1` are useful combinations.

### A Drive Does Not Necessarily Exist

A network UNC path like `\\server\share\folder\file.txt` has no drive letter such as `C:`. Therefore, never build paths from `%~d1` and `%~p1` assuming every input belongs to a lettered drive.

## 7. Combining Modifiers: `%~dp1`, `%~nx1`, `%~dpnx1`

With input:

~~~text
D:\Backup Jobs\weekly.report.csv
~~~

we can view it as:

~~~text
%~d1       D:
%~p1       \Backup Jobs\
%~n1       weekly.report
%~x1       .csv

%~dp1      D:\Backup Jobs\
%~nx1      weekly.report.csv
%~dpnx1    D:\Backup Jobs\weekly.report.csv
~~~

### When to Use Combinations?

- `%~nx1`: only the final path name with extension, for display/logging.
- `%~dp1`: the containing location, per CMD's drive/directory split.
- `%~n1`: base name for creating labels or related output names.
- `%~x1`: check extension by **name**, not actual content.
- `%~dpnx1`: reconstruct drive + directory + filename + extension.

**Warning:** Concatenating components does not turn a path into a unique canonical form; paths with `..`, UNC, symlinks/reparse points, special namespaces, or spaces must be handled per filesystem/API contracts.

## 8. `%~f1` and Relative Paths

Caller runs the batch from:

~~~text
C:\Work\Case
~~~

with:

~~~bat
inspect.cmd .\input\records.csv
~~~

then `%~f1` normally expands to the full path based on the effective working directory:

~~~text
C:\Work\Case\input\records.csv
~~~

### Full Path Does Not Mean the File Exists

`%~f1` formats/resolves to a full path per CMD rules. It is **not an existence check**, nor does it confirm the file is readable or the right resource type.

Check as needed:

~~~bat
@echo off
if "%~1"=="" (
    echo Usage: inspect.cmd FILE 1>&2
    exit /b 2
)
if not exist "%~f1" (
    echo File not found: "%~f1" 1>&2
    exit /b 3
)
echo Found: "%~f1"
~~~

This example suits ordinary paths properly quoted by the caller; for risky inputs containing quotes/metacharacters, CMD is not the strongest parsing tool.

### Actual On-Disk Paths Can Differ

The filesystem may contain symlinks, junctions, reparse points, or multiple names pointing to the same resource. `%~f1` is not a general replacement for `GetFinalPathNameByHandle` or canonical file-identity APIs.

## 9. `%~n1` and `%~x1` Are Based Solely on Name

With:

~~~text
archive.backup.2026.tar.gz
~~~

following the last-extension split rule:

~~~text
%~n1 → archive.backup.2026.tar
%~x1 → .gz
~~~

Never assume `%~x1` reveals **content format**. A file named `data.csv` might contain non-CSV data or a malicious payload.

### Files Without an Extension

For a name like:

~~~text
README
~~~

`%~x1` may be empty. If a script requires an extension, specify clearly:

- Are extensionless files accepted?
- Is checking case-insensitive?
- Are you checking the name or actually parsing the contents?
- What about `.gitignore` or dot-prefixed names?

Avoid using extensions as the sole security boundary; they are merely a filename convention.

## 10. `%~dp0`: Directory Containing the Batch Script

`%0` is special because it identifies the running script itself. Very common pattern:

~~~bat
@echo off
echo Script directory: "%~dp0"
echo Script full path: "%~f0"
echo Script name: "%~nx0"
~~~

In common invocations, `%~dp0` yields the **drive and path of the batch file**, normally ending with `\`. This enables referencing files sitting beside the script:

~~~bat
@echo off
type "%~dp0README.txt"
~~~

**Condition:** `README.txt` must actually sit next to the script, match the name, and have read permission.

### Why Not Use `.\README.txt`?

`.\` relies on the CMD process's **current working directory**; the caller might run the script from any directory. For example:

~~~text
Script: C:\Tools\Inspect\inspect.cmd
Caller cwd: D:\Projects\Alpha
~~~

`.\README.txt` points to `D:\Projects\Alpha\README.txt`; whereas `%~dp0README.txt` resolves relative to the script's own directory.

### Should You Add a `\`?

Commonly `%~dp0` already ends with a backslash. Write `"%~dp0README.txt"` rather than `"%~dp0\README.txt"` to avoid extra separators. With root/UNC locations, test actual behavior if high portability is required.

## 11. Avoid Changing the Working Directory Unnecessarily

Some batch scripts run:

~~~bat
cd /d "%~dp0"
~~~

`/d` lets `cd` switch both drive and directory on drive-letter paths per CMD rules. This can help workflows designed to operate in the script directory, **yet it alters the executing shell's working directory** and affects subsequent relative paths.

If the script is called from another batch or must preserve caller context, consider:

~~~bat
@echo off
setlocal
pushd "%~dp0" || exit /b 1
rem Work inside script directory when genuinely required.
popd
endlocal
~~~

`PUSHD`/`POPD` can save/restore the working directory and, with suitable command extensions, support some UNC paths by assigning temporary drives. However, network/share permissions and environment policies still affect behavior.

### Usually Better Alternative: Absolute Paths from the Script Directory

~~~bat
type "%~dp0config\defaults.txt"
~~~

There is no need to change CWD if commands/APIs accept absolute paths. This reduces side effects and makes scripts easier to embed in other workflows.

## 12. `%~dp0` Differs from `%CD%`, `%0`, and `%~f1`

Four commonly confused expressions:

| Expression | Content | Governed by |
| --- | --- | --- |
| `%0` | How the current script was referenced on the command line | How the batch was invoked |
| `%~dp0` | Drive + directory of the script | Script location |
| `%CD%` | Current working directory of `cmd.exe` | Caller, `CD`, `PUSHD` |
| `%~f1` | Full path derived from the first argument | `%1` value and current directory if relative |

Example: batch at `C:\Tools\inspect.cmd` run from `D:\Reports` with `input.csv`:

~~~text
%~dp0   C:\Tools\
%CD%    D:\Reports
%~f1    D:\Reports\input.csv
~~~

### Script Paths Can Be Affected by Invocation Style

If a script is found via `PATH`, launched from a UNC share, or invoked through a shortcut, test how `%~f0`/`%~dp0` resolve in that context. While very useful, modifiers do not replace full file-identity APIs and do not bypass access permissions.

### Never Arbitrarily Change the Caller's CWD

If a batch uses `CALL other.cmd`, directory changes inside the called script can affect the calling workflow unless properly bounded by `SETLOCAL`/`PUSHD`/`POPD`. Design scripts as components with an explicit **working-directory contract**.

## 13. `%~a1`: File Attributes

When an argument points to an existing file, CMD can display attributes via:

~~~bat
@echo off
echo Attributes: %~a1
~~~

Depending on the filesystem, the attribute string can reflect flags like read-only, hidden, system, archive, or directory.

### Points to Remember

- If the file does not exist, metadata results are unreliable as verification data; check path existence first.
- Attribute representation is `cmd.exe`-formatted output, **not a JSON schema** for automation.
- The read-only attribute is not equivalent to full NTFS ACLs/permissions.
- Junctions/symlinks/reparse points and differing filesystems have additional semantics to consider.
- Never treat `%~a1` as the sole basis for a critical security decision.

When handling permissions and multiple attribute types with structured APIs, PowerShell `Get-Item` or .NET filesystem APIs are usually easier to verify.

## 14. `%~t1`: File Modification Time

~~~bat
@echo off
echo Modified: %~t1
~~~

The `t` modifier returns the file's modification time in system format, typically tied to Windows environment date/time formatting.

### Why Not Use It Directly as a Portable Timestamp?

Results can vary with:

- User locale and date/time settings.
- Display time and time zone.
- Filesystem timestamp granularity.
- Whether the file exists.
- Network share synchronization and semantics.

Do not slice `%~t1` at fixed offsets to build an ISO 8601 timestamp. For machine-readable data, use typed datetime APIs and serialize in an explicit standard format.

### Files Modified After Inspection

Even when metadata was accurate at one moment, a file can change before the next step opens it. This is a form of **time-of-check/time-of-use (TOCTOU)**; command scripts must never assume data is immutable.

## 15. `%~z1`: File Size in Bytes

~~~bat
@echo off
echo Size: %~z1 bytes
~~~

For an existing regular file, `%~z1` provides its size in bytes. Never infer that this equals **the number of Unicode characters** or lines in the file.

A UTF-8 file containing Vietnamese accents can contain more bytes than visible characters.

### Read-Only Example

~~~bat
@echo off
if "%~1"=="" (
    echo Usage: file-size.cmd FILE 1>&2
    exit /b 2
)

if not exist "%~f1" (
    echo Input not found: "%~f1" 1>&2
    exit /b 3
)

echo Path: "%~f1"
echo Bytes: %~z1
exit /b 0
~~~

This example does not modify files. However, `IF EXIST` can also match a directory; if a **regular file** is required, add a specific file/directory check instead of assuming every existing path is a regular file.

### Batch Arithmetic Limits

`SET /A` uses CMD's integer range, not arbitrary-precision big integers. For very large files, do not use `SET /A` to sum byte sizes directly if the total could overflow. PowerShell/.NET provide far better large-number arithmetic.

## 16. `%~s1`: Short Paths Are Not a Stable Standard

~~~bat
@echo off
echo Short path when available: "%~s1"
~~~

`%~s1` requests short-name form (typically related to 8.3 names) when supported by the system.

### Do Not Assume Every File Has an 8.3 Name

On many Windows volumes, short-name generation may be disabled or depend on how the volume/file was created. Files on network shares, different filesystems, or special paths may not provide short names as expected.

Therefore:

- `%~s1` is not a portable tool to "remove spaces" from filenames.
- Do not use short paths to skip quoting.
- Do not treat short paths as stable identities across machines.
- Do not use short names to work around programs lacking Unicode/space support if you can fix how arguments are passed.

**Proper approach:** Pass paths as quoted arguments or via APIs accepting proper string paths; do not force data through short names unnecessarily.

## 17. `%~$PATH:1`: Searching for a File in `PATH` Directories

A special modifier:

~~~bat
@echo off
echo Search result: %~$PATH:1
~~~

It searches for the filename associated with parameter `%1` across **directories listed in the `PATH` environment variable** per batch expansion rules. If not found, the result can be empty.

Example call:

~~~bat
find-in-path.cmd notepad.exe
~~~

on a machine with `notepad.exe` in a searched directory, it can return the full path.

### Watch the `$` and `:` Placement

General syntax:

~~~text
%~$ENVVAR:1
~~~

The `$` and environment variable name must sit in the exact positions. For instance, `%~$PATH:1` is unlike `%PATH%`:

- `%PATH%`: current **directory list** value of `PATH`.
- `%~$PATH:1`: asks to search for **argument 1** within those directories.

### Not Equivalent to `WHERE` or All Windows Command-Lookup Mechanisms

- `where.exe` has its own handling of names/extensions/wildcards.
- `cmd.exe` also has rules for current directory and `PATHEXT`.
- PowerShell has its own alias/function/cmdlet/command lookup.
- `ShellExecute` can consult App Paths and file associations.
- Windows App Execution Aliases can affect CLI names.

For automation demanding the exact binary, verify **absolute executable path** and version rather than relying solely on "its name is in `PATH`".

## 18. Combining `PATH` Search with Other Modifiers

CMD supports combining path modifiers where appropriate, for example:

~~~bat
@echo off
echo Found path: %~$PATH:1
echo Drive and directory of found path: %~dp$PATH:1
~~~

When the file is found, `%~dp$PATH:1` can represent the drive + path of the located file.

### When Is This Useful?

- Reporting the executable location resolved via `PATH`.
- Comparing CMD's environment before and after a launcher alters `PATH`.
- Locating helper files across a directory list specified by an environment variable.

### Do Not Arbitrarily Redefine `PATH`

`PATH` governs native command lookup across the CMD process and its children. If you need to search a custom directory list, you can use **a different environment variable** with `%~$MYSEARCH:1`, while checking how CMD performs the search and protecting values against untrusted inputs.

A search result does not authenticate an executable, its ACLs, or its provider; choosing a command to run still requires provenance control.

## 19. `SHIFT`: Handling More Than Nine Arguments

CMD directly exposes `%1`..`%9`. `SHIFT` shifts positional parameters so you can keep accessing later arguments.

Illustrative example:

~~~bat
@echo off
echo Before: first=%1 second=%2
shift
echo After:  first=%1 second=%2
~~~

If invoked as:

~~~bat
shift-demo.cmd alpha beta gamma
~~~

then after `SHIFT`, normally:

~~~text
Before: first=alpha second=beta
After:  first=beta second=gamma
~~~

### A Sequential Iteration Loop

~~~bat
@echo off
:next
if "%~1"=="" goto done
echo Argument: "%~1"
shift
goto next

:done
echo Completed
exit /b 0
~~~

This pattern **stops at an empty argument** and may misrepresent an interface that permits `""` as a valid argument in the middle. If you need to preserve all arguments including empty ones and arbitrary special characters, CMD's batch parameter parser is limited; choose PowerShell parameter binding or a program with an explicit `argv` parser.

### `SHIFT` Does Not Modify `%*`

Inside a batch, `SHIFT` moves positional parameters yet **`%*` does not reflect that shift**. Therefore, never use `%*` as a list of "remaining arguments" after `SHIFT`.

## 20. `SHIFT /1`: Preserving `%0` Under Command Extensions

When command extensions are enabled, CMD supports:

~~~bat
shift /1
~~~

This starts shifting from position 1, typically **preserving `%0`** while `%1` receives the next value.

Example:

~~~bat
@echo off
echo Script before: "%~f0"
echo First before: "%~1"

shift /1

echo Script after: "%~f0"
echo First after: "%~1"
~~~

### Why Care?

`SHIFT` without parameters can start shifting from position 0, changing `%0` per CMD rules. If the script still needs `%~dp0` after shifting multiple times, either:

- Save the script directory into a variable at the top of the file before shifting, or
- Use `SHIFT /1` if command extensions are enabled and you know the environment supports it.

~~~bat
@echo off
setlocal DisableDelayedExpansion
set "SCRIPT_DIR=%~dp0"

rem Can now SHIFT without losing the captured SCRIPT_DIR value.
shift
echo Script directory: "%SCRIPT_DIR%"
~~~

Do not treat `%0` as immutable metadata in a batch that uses `SHIFT`. Capturing the value early avoids hard-to-diagnose bugs.

## 21. `SHIFT` Cannot Replace an Arbitrary Option Parser

A batch script may want to accept:

~~~text
tool.cmd --input "C:\Work A\file.csv" --format csv --verbose
~~~

Then:

- Named options must be recognized.
- An option may require a following value argument.
- Boolean options take no value.
- Filenames may contain `-`, spaces, `!`, or shell characters.
- Repeated options or empty inputs may occur.
- Exit codes must catch invalid options.

A simple `SHIFT` loop walks the list yet **does not guarantee safe, complete parsing of these cases**.

### Pattern for a Constrained Contract

~~~bat
@echo off
setlocal DisableDelayedExpansion

if "%~1"=="" goto usage

if /I "%~1"=="--help" goto usage

echo Input: "%~1"
exit /b 0

:usage
echo Usage: tool.cmd FILE 1>&2
exit /b 2
~~~

This pattern is only for **one ordinary file path** and a simple help option. For untrusted parameters or complex syntax, use PowerShell `param(...)` or a dedicated parser rather than stacking `CALL`, `ECHO`, `FOR /F`, and hard-to-audit escapes.

## 22. Modifiers with `FOR` Variables: `%%~fF` Differs from `%~f1`

A crucial point in batch:

- `%~f1`: modifier on **the first batch argument**.
- `%%~fF`: modifier on **the `FOR` loop variable named F inside a batch file**.

Batch example:

~~~bat
@echo off
for %%F in ("C:\Example Folder\report.csv") do (
    echo Full: "%%~fF"
    echo Name: "%%~nxF"
    echo Folder: "%%~dpF"
)
~~~

The path in the example does not have to exist; `%%~fF` produces full-path form per CMD rules, while metadata like size requires an actual file.

### In Interactive Command Prompt

If typing `FOR` directly at the `cmd.exe` prompt (outside a batch file), `FOR` variables normally use **one** `%` sign:

~~~bat
for %F in ("C:\Example Folder\report.csv") do @echo %~nxF
~~~

Inside a `.cmd` file you must type **two** `%` signs on the `FOR` variable:

~~~bat
for %%F in ("C:\Example Folder\report.csv") do @echo %%~nxF
~~~

**Never change `%~f1` into `%%~f1`** when handling arguments; `%%` in the example is how `FOR` variables are referenced, not a way to "add extra escaping" to batch parameters.

## 23. Path Metadata via `FOR`

When a `FOR` variable represents a file path, similar modifiers can be used:

~~~bat
@echo off
for %%F in ("C:\Example Folder\report.csv") do (
    echo Full path: "%%~fF"
    echo Drive: "%%~dF"
    echo Directory: "%%~pF"
    echo Name: "%%~nF"
    echo Extension: "%%~xF"
    echo File name and ext: "%%~nxF"
    echo Size when available: %%~zF
)
~~~

### Why Use `FOR` When `%~...1` Already Exists?

- Batch arguments only cover positional slots, whereas `FOR` handles **lists of files/paths** generated by the script.
- `FOR` can iterate over multiple items in one statement.
- `FOR` modifiers work when the path comes from a `FOR` variable, not necessarily from `%1`.

### Do Not Assume `FOR` Lists Every File Uniformly

`FOR` has variants `/D`, `/R`, `/F` with different rules; it also involves expansion, wildcards, parsing, and data-type quirks. Do not assume `FOR %%F in ("input")` performs the exact same filesystem operation as PowerShell's `Get-ChildItem`.

## 24. `FOR /F` Is a Text Tokenizer, Not a General Path Parser

`FOR /F` is commonly used to read lines of a file or command output, for example:

~~~bat
@echo off
for /f "usebackq delims=" %%L in ("C:\Example Folder\list.txt") do (
    echo Line: "%%L"
)
~~~

**Meaning:**

- `usebackq` lets a file path with spaces be enclosed in double quotes per `FOR /F` syntax.
- `delims=` clears default delimiters so each line is kept intact rather than split at spaces/tabs.
- `FOR /F` still has limitations on blank lines, encoding, line lengths, special characters, and CMD's lexer syntax.

### Distinguish Two Things

- `%~f1`, `%%~fF`: expand path information of **one path value**.
- `FOR /F`: reads/parses **text content** to produce tokens/lines.

When needing to iterate over paths containing Unicode, special characters, or untrusted data, PowerShell/.NET filesystem APIs usually offer a clearer, safer data interface.

## 25. Parenthesized CMD Blocks Are Parsed Before Executing Individual Lines

In CMD, a `(...)` block can be **read and percent-expanded** before the commands inside execute.

Batch example:

~~~bat
@echo off
set "COUNT=0"

(
    set "COUNT=1"
    echo Percent expanded COUNT=%COUNT%
)
~~~

A typical result is:

~~~text
Percent expanded COUNT=0
~~~

Because `%COUNT%` in **the same block** was expanded to its value at the moment CMD parsed the block, before the `SET` line changed it.

### Why Does This Affect Parameter/Path Handling?

A script might:

1. Read a path from `%~1`.
2. Assign it to a variable.
3. Inside the same `(...)` block, read `%NEWPATH%`.
4. Be surprised the variable still holds an old or empty value.

This is a property of **the parse/expansion phase**, not the disk or filesystem failing to update.

### Not Everything Expands the Same Way

Percent `%VAR%`, `FOR` variable `%%F`, delayed variable `!VAR!`, and parameter modifiers have different processing stages. CMD does not follow a simple "run line by line and expand everything just-in-time" model. For complex blocks, reduce parsing levels and use subroutines to separate contexts.

## 26. `EnableDelayedExpansion`: Seeing Updated Values Inside a Block

When needing to read a variable that changes inside a loop or block, CMD provides **delayed expansion**:

~~~bat
@echo off
setlocal EnableDelayedExpansion

set "COUNT=0"

for %%N in (1 2 3) do (
    set /a COUNT+=1 >nul
    echo Iteration %%N count=!COUNT!
)

endlocal
~~~

Expected: `1`, `2`, `3` displayed respectively.

### Two Different Syntaxes

| Syntax | Typical timing |
| --- | --- |
| `%COUNT%` | Expanded during CMD parse phase, easily "stale" in blocks |
| `!COUNT!` | Expanded late when delayed expansion is enabled |
| `%%N` | `FOR` variable in batch, changes per iteration |
| `%~1` | Batch argument after modifier |
| `%%~fN` | `FOR`-variable path modifier |

**Do not use delayed expansion to "fix all path problems".** It solves reading changing variables inside blocks, yet introduces a different risk for exclamation marks `!` in data.

## 27. Paths Containing `!` and Delayed Expansion

Windows permits many special characters in filenames, including `!`. A path like:

~~~text
C:\Reports\important!draft.txt
~~~

can be altered or misinterpreted when CMD processes commands under `EnableDelayedExpansion`, especially when data passes through `FOR` or environment variables at the wrong expansion point.

### Ways to Reduce Risk

- When only processing a path from a parameter, start with `setlocal DisableDelayedExpansion`.
- Do not keep delayed expansion active on lines reading **arbitrary filenames** via `FOR` when unnecessary.
- Enable delayed expansion only inside a **bounded scope** for counters/states you control.
- For inputs with many special characters or requiring injection defense, prefer PowerShell/.NET APIs over complex CMD parsers.
- If you must support all valid Windows filenames, write test cases on the exact `cmd.exe` version and encoding/filesystem rather than claiming one general quoting trick covers everything.

### Tricky Paths to Test Separately

~~~text
C:\Data\has spaces\item.txt
C:\Data\save!now.txt
C:\Data\percent%name.txt
C:\Data\(draft)\a.txt
C:\Data\A&B\input.txt
C:\Data\caret^name.txt
~~~

These names are **path-string illustrations**, not created files. Characters `%`, `!`, `^`, `&`, and parentheses have meanings across multiple CMD parse phases; keeping strings intact is not as simple as wrapping in quotes once.

## 28. Quoting and Metacharacters on the Windows Command Line

CMD uses several characters to control the shell:

| Character | Common meaning in CMD |
| --- | --- |
| Space/tab | Separates tokens in relevant contexts |
| `"` | Quoting/grouping text per CMD syntax |
| `&` | Chains commands |
| `&&` / `||` | Conditional command chaining by result |
| `|` | Pipeline |
| `>` / `<` | Redirection |
| `^` | Escape in CMD contexts |
| `%` | Variable/parameter expansion |
| `!` | Delayed expansion when enabled |
| `(` / `)` | Command grouping |
| `,` / `;` / `=` | Can participate in token separation in specific commands/syntaxes |

A filename containing `&` can be treated as a **command separator** if you fail to quote the argument properly.

### Ordinary Paths Containing Spaces

~~~bat
type "%~f1"
~~~

In a batch invoked with a standard, properly quoted path argument, this keeps the path as one argument instead of splitting on spaces.

### Names Containing Quotes or Untrusted Data

Windows does not allow `"` in normal filenames; however, an **input string** passed to a batch can still contain misplaced quotes. Users cannot treat every input string as a valid file path. CMD lacks strong argument binding and validation APIs like PowerShell/.NET; do not trust a pair of quotes to prevent all injection.

## 29. `CALL` and Batch Arguments: An Extra Expansion Layer

When a batch file invokes **another batch file** and needs to continue afterward, `CALL` is normally used:

~~~bat
@echo off
call "%~dp0helper.cmd" "C:\Lab Files\input.txt"
if errorlevel 1 (
    echo Helper failed 1>&2
    exit /b 1
)
echo Helper returned successfully.
~~~

The example requires `helper.cmd` to exist next to the script and return meaningful status.

### Why Is `CALL` Sensitive?

`CALL` has its own parsing/expansion mechanics, and in many contexts can cause **an extra expansion pass**. Batch authors sometimes write:

~~~bat
rem Syntax example prone to harm when receiving untrusted data:
rem call echo %%SOME_VARIABLE%%
~~~

Never use **double-expansion** carelessly to process file paths or user data. An input containing shell characters can be interpreted as a command in the later pass, even if it looked quoted in the first pass.

### `CALL` Is Not Needed to Run Executables

For `.exe` files, invoke directly:

~~~bat
"C:\Tools\Example\checker.exe" "--version"
~~~

`CALL` is normally needed when transferring to another batch and returning. For running a single native command, adding `CALL` brings no benefit and complicates parsing.

## 30. Subroutine `CALL :label` and Subroutine Parameters

Batches can define subroutines:

~~~bat
@echo off
call :show_name "C:\Lab Files\report.csv"
echo Back in main.
exit /b 0

:show_name
echo Received: "%~1"
echo Base name: "%~nx1"
exit /b 0
~~~

`CALL :show_name ...` sets arguments for the subroutine; inside the subroutine, `%~1`/`%~nx1` refer to arguments of **that subroutine invocation** per CMD rules.

### Why Does This Help Organize Code?

- Centralizes a path operation in one place.
- Creates a convenient call boundary when a value must be checked in another parse pass.
- Helps return status via `EXIT /B`.
- Reduces duplicate logic across branches.

### What Not to Do

- Do not use `CALL :label` as an anti-injection parser.
- Do not build dynamic label names or dynamic commands from untrusted inputs.
- Do not create unbounded recursive subroutines.
- Do not `GOTO` into the middle of a subroutine without understanding control flow; end cleanly with `EXIT /B` or `GOTO :EOF`.

## 31. `ERRORLEVEL` and Variable Expansion Inside Blocks

After running a command, many programs return a process exit code. CMD has two common ways to check it:

~~~bat
if errorlevel 1 (
    echo Previous command returned a code >= 1
)
~~~

Key point: `IF ERRORLEVEL n` **checks whether the value is greater than or equal to n**, not **equal to n**.

Example:

~~~bat
@echo off
dir "C:\A-Path-That-Does-Not-Exist" >nul 2>&1
if errorlevel 1 (
    echo Directory query failed.
    exit /b 3
)
echo Directory query succeeded.
exit /b 0
~~~

### Why Does Check Order Matter Across Multiple Branches?

If you write:

~~~bat
if errorlevel 5 echo Code at least 5
if errorlevel 2 echo Code at least 2
if errorlevel 1 echo Code at least 1
~~~

a code of `5` makes **all three conditions** true. To classify uniquely, use proper order and control flow, or compare exact values after safely capturing them.

### `%ERRORLEVEL%` Pitfall Inside Blocks

~~~bat
@echo off
(
    cmd /c exit /b 7
    echo Expanded result=%ERRORLEVEL%
)
~~~

`%ERRORLEVEL%` can be expanded when the whole block is parsed, before the child process returns `7`. Do not use this pattern to retrieve exact status inside the same block.

If you only need to check whether the command failed:

~~~bat
cmd /c exit /b 7
if errorlevel 1 echo Failure was detected.
~~~

Place the check right after the command and avoid intermediate commands that could alter status.

## 32. `EXIT /B`: Exiting a Batch or Subroutine and Returning a Code

In batch:

~~~bat
@echo off
if "%~1"=="" (
    echo Missing required FILE argument 1>&2
    exit /b 2
)

if not exist "%~f1" (
    echo File not found 1>&2
    exit /b 3
)

echo OK: "%~f1"
exit /b 0
~~~

Example convention:

| Code | Script-defined meaning |
| --- | --- |
| `0` | Verification completed |
| `2` | Invalid syntax/missing parameter |
| `3` | Path not found |
| `1` | Other error if script chooses to use it |

Windows does not force every script to use the same business codes; **document the contract** so callers handle it properly.

### `EXIT` and `EXIT /B` Differ

- `EXIT` can close the entire CMD process/terminal depending on how it was invoked.
- `EXIT /B` exits the batch or subroutine, normally returning to the caller and setting the exit code appropriately.

When a script may be invoked via `CALL` from another batch or run inside an open CMD, `EXIT /B` is usually preferable to `EXIT` if you only want to finish **the script itself**.

## 33. Save Error Status Immediately When Needed

In Command Prompt/batch, another command running after the target command can change `ERRORLEVEL`.

Example on separate lines:

~~~bat
@echo off
"C:\Tools\Example\checker.exe" "--version"
set "RESULT=%ERRORLEVEL%"

echo Checker exit status: %RESULT%
exit /b %RESULT%
~~~

This illustrative snippet runs only if the executable exists. Assigning `RESULT` on **a separate line after the command** captures status at a clear point.

### Do Not Put It Inside the Same Block Expecting the Same Result

~~~bat
rem Prone to reading the wrong value due to %ERRORLEVEL% expansion at block parse:
rem (
rem    some-command
rem    set "RESULT=%ERRORLEVEL%"
rem )
~~~

If logic must live inside a block, use `IF ERRORLEVEL` right after the command, use delayed expansion **solely for controlled numeric values**, or move the check into a separate subroutine to reduce parse-time effects.

### Manage File Paths and Error Codes Separately

You can disable delayed expansion when receiving paths containing `!` while still checking `IF ERRORLEVEL 1`. You do not have to enable delayed expansion to perform all error checks.

## 34. `SETLOCAL`, `ENDLOCAL`, and Temporary Environment Variables

A batch script may need internal variables:

~~~bat
@echo off
setlocal DisableDelayedExpansion

set "SCRIPT_DIR=%~dp0"
set "REPORT_NAME=%~nx1"

echo Script directory: "%SCRIPT_DIR%"
echo Report name: "%REPORT_NAME%"

endlocal
exit /b 0
~~~

`SETLOCAL` helps scope changes to the environment and certain CMD states to the script; upon `ENDLOCAL`, the saved state is restored per CMD rules.

### This Is Not a Sandbox

`SETLOCAL` does not isolate the filesystem, network, user permissions, or total process state. A file-deletion command still deletes real files even inside `SETLOCAL`. It reduces **environment side effects**, rather than undoing system operations.

### Internal Names Can Collide with Caller Variables

Even with `SETLOCAL`, avoid overly generic names like `PATH`, `TEMP`, `NAME` when unnecessary. Use `SCRIPT_DIR`, `INPUT_FILE`, `RESULT_CODE` for easier review and lower risk of accidentally altering critical variables.

## 35. Drive-Relative and Absolute Paths Differ

Windows has these forms:

~~~text
C:\Reports\file.csv      Absolute path anchored at C: root
C:Reports\file.csv       Drive-relative path
\Reports\file.csv        Root-relative to current drive
.\Reports\file.csv       Relative to current directory
..\Reports\file.csv      Relative to parent directory
\\server\share\file.csv  UNC path
~~~

**Notably:** `C:Reports\file.csv` does not mean the same thing as `C:\Reports\file.csv`. The first can resolve relative to **the remembered current directory for drive C:** in CMD.

### Why Does This Matter for `%~f1`?

When a script receives `C:Reports\file.csv`, the "full path" result depends on the shell/process's current-directory state for drive C. Never blindly insert a `\` after `C:` without knowing the caller's intent.

### Input Design Standard

For complex automation, it is better to require **explicit absolute path** inputs or normalize paths via APIs and then verify existence, permissions, and resource type. CMD modifiers help in ordinary tasks yet fall short as a universal validator for all Windows path syntax.

## 36. UNC Paths and Network Access Permissions

A UNC path:

~~~text
\\fileserver\share\team\report.csv
~~~

has no drive letter like `D:`. If a batch attempts:

~~~bat
cd /d "\\fileserver\share\team"
~~~

CMD may refuse to use UNC as the current directory as you expect.

### When Temporarily Entering a Network Folder Is Needed

With command extensions and granted permissions, `PUSHD` can support some UNC directories by mapping a temporary drive within CMD's context:

~~~bat
@echo off
setlocal

pushd "\\fileserver\share\team"
if errorlevel 1 (
    echo Cannot access network folder 1>&2
    exit /b 4
)

rem Commands here operate in the pushed directory.
echo Current directory: "%CD%"

popd
endlocal
exit /b 0
~~~

This depends on network/credentials and should not be applied to shares without authorization.

### Avoid Hard-Coded Network Shares in Real Examples

If a workflow must run across multiple machines, pass UNC paths via parameters/config. Never embed credentials inside URLs, command lines, or path names to try bypassing access controls.

## 37. Paths with Spaces and Quoting the Entire Path

Both patterns:

~~~bat
type "%~dp0config\defaults.txt"
type "%~f1"
~~~

wrap quotes around **the entire path after expansion**. This is a vital habit to prevent spaces from splitting a path into multiple arguments.

Incorrect:

~~~bat
rem Quoting only part of a path can produce malformed arguments:
rem type "%~dp0"config\defaults.txt
~~~

In some commands/parsers, concatenating quoted/unquoted fragments may still yield one string, yet relying on that behavior is unclear and can break when multiple interpreters participate. Quote the entire path value consistently.

### Quotes Alone Do Not Handle All Characters

Distinguish:

- **Spaces** in paths: quotes keep the path as one argument.
- **Quotes embedded in input**: can break argument structure; require validation.
- **Percent signs**: involve environment expansion in CMD.
- **Exclamation marks**: involve delayed expansion.
- **Carets `^`**: involve escaping and parser pass count.
- **`&`/`|`/`(...)`**: can become control operators if left unquoted during a parse pass.

With external or untrusted user-supplied inputs, never consider `TYPE "%~1"` a complete security measure.

## 38. Target Filenames Should Not Be Constructed Unchecked

A script wants to create an output sharing the original name:

~~~text
Input:  C:\Work\report.csv
Output: C:\Work\report-checked.txt
~~~

One might think of writing:

~~~bat
set "OUTPUT=%~dp1%~n1-checked.txt"
~~~

However, this makes **several assumptions**:

- The input file has a valid name.
- Write permission exists in the input's directory.
- The output name does not collide with an important file.
- Extensionless files are acceptable.
- No concurrent runs target the same output.
- Folder paths are not swapped between check and write.
- Special characters do not break batch parsing.
- Output always belongs beside input, rather than a dedicated managed folder.

### Better Design

Create output files in a **caller-specified destination directory** or a script-managed workspace, check for overwrites, and avoid writing to real files without backups.

~~~bat
@echo off
rem Only displays proposed output name; creates no file.
if "%~1"=="" exit /b 2
echo Suggested name: "%~n1-checked.txt"
exit /b 0
~~~

For files requiring safe writes, use temp-file + validate + commit mechanisms. Generating names with `%~n1` provides neither atomicity nor race-condition protection.

## 39. Batch Parameters from `cmd.exe` and from PowerShell

A batch file can be invoked from **Command Prompt**:

~~~bat
inspect-input.cmd "C:\Work Area\report.csv"
~~~

or from **PowerShell**:

~~~powershell
& '.\inspect-input.cmd' 'C:\Work Area\report.csv'
$exitCode = $LASTEXITCODE
Write-Output "exit code=$exitCode"
~~~

The two calls use **two different parsers at the caller layer**. Even though the batch is ultimately interpreted by `cmd.exe`, how PowerShell passes arguments to native commands can depend on PowerShell and Windows versions.

### What Should Be Checked?

| Aspect | CMD caller | PowerShell caller |
| --- | --- | --- |
| Invoke batch command | `inspect.cmd ...` or `CALL ...` inside batch | `& '.\inspect.cmd' ...` |
| Batch parameters inside | `%1`, `%~f1` | Still `%1`, `%~f1` if file content is CMD batch |
| Process environment variables | `%NAME%` | `$env:NAME` |
| Current directory | `CD`/`%CD%` | `Get-Location` |
| Exit code after native program | `IF ERRORLEVEL` or `%ERRORLEVEL%` | `$LASTEXITCODE` |
| Quoting | CMD rules | PowerShell rules, then native bridge |

**Lesson:** Never copy `"%~1"` syntax into a `.ps1` script. That is `cmd.exe` syntax, not PowerShell.

### When Filenames Contain Many Special Characters

PowerShell has stronger argument models and filesystem APIs, yet when passing to a batch there remains a **PowerShell → native command-line → cmd.exe → batch expansion** boundary. If input is untrusted, writing the file-handling logic **directly in PowerShell** is usually safer and far less surprising than calling through a batch.

## 40. Script Directory in PowerShell Equivalent in Purpose to `%~dp0`

In a PowerShell `.ps1` script, automatic variables exist:

~~~powershell
$PSScriptRoot
$PSCommandPath
~~~

- `$PSScriptRoot` is normally the directory containing the currently executing script.
- `$PSCommandPath` is normally the full path of the currently executing script.

Example:

~~~powershell
$configFile = Join-Path -Path $PSScriptRoot -ChildPath 'config\defaults.json'
Get-Content -LiteralPath $configFile -Raw
~~~

This corresponds in intent to:

~~~bat
type "%~dp0config\defaults.json"
~~~

However, **their syntaxes are not interchangeable**: PowerShell `Join-Path` operates on strings/paths via cmdlet; CMD uses **parameter expansion** and passes a string to a command.

### Context Note

`$PSScriptRoot` and `$PSCommandPath` have meaning inside **script context**. When typing expressions directly at the prompt or running a command string without a script file, values may differ or be empty. Never assume `$PSScriptRoot` always points to the working directory.

## 41. Parameters and File Metadata in PowerShell

PowerShell has named parameters, validation, and filesystem objects:

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$Path
)

$item = Get-Item -LiteralPath $Path -ErrorAction Stop

[pscustomobject]@{
    FullName = $item.FullName
    Name = $item.Name
    Length = if ($item -is [System.IO.FileInfo]) { $item.Length } else { $null }
    LastWriteTimeUtc = $item.LastWriteTimeUtc
    Attributes = $item.Attributes
}
~~~

This snippet is `.ps1` script content. `Get-Item -LiteralPath` avoids wildcard interpretation, and files/directories receive proper typed objects.

Comparison:

| Need | CMD batch | PowerShell |
| --- | --- | --- |
| Parameter 1 | `%1` / `%~1` | `param([string]$Path)` / `$args[0]` |
| Script directory | `%~dp0` | `$PSScriptRoot` |
| File full path | `%~f1` | `Get-Item -LiteralPath ...` then `.FullName` |
| Filename | `%~nx1` | `$item.Name` |
| Extension | `%~x1` | `$item.Extension` |
| Size | `%~z1` | `$item.Length` for FileInfo |
| Last write | `%~t1` | `$item.LastWriteTimeUtc` |
| File attributes | `%~a1` | `$item.Attributes` |
| Path exists | `IF EXIST` | `Test-Path -LiteralPath` |
| Script exit status | `EXIT /B n` | `exit n` or error handling per context |

### Advantages of Object Data

`$item.Length` is a numeric value and `$item.LastWriteTimeUtc` is a `DateTime`; you can serialize them to JSON or evaluate predicates without parsing locale-specific text output like `%~t1`.

Do not assume PowerShell automatically handles every scenario safely either: inputs still need validation, permissions still need checking, and the filesystem can change after reading.

## 42. Parameters in Bash and Limits of Comparison

Bash also has positional parameters, though syntax and semantics differ:

~~~bash
#!/usr/bin/env bash

printf 'script invocation: %s\n' "$0"
printf 'first argument: %s\n' "${1-}"
printf 'argument count: %s\n' "$#"

printf 'all arguments individually:\n'
printf '[%s]\n' "$@"
~~~

In Bash:

- `$0` is how the script/shell was invoked, not an immutable full path.
- `$1` is the first argument.
- `"$@"` expands each argument as a separate element in appropriate contexts.
- `$#` is the number of arguments.
- `shift` shifts the shell's positional parameters, not CMD's `SHIFT /1`.
- A Bash script's directory must be determined per filesystem capabilities and purpose, not `%~dp0`.

### Script Directory Example in Bash

~~~bash
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P) || exit 1
printf '%s\n' "$script_dir"
~~~

This is a common pattern for **Bash script files**. It has limitations with symlinks, relative invocation paths, and special environments; it does not replace verifying file identity when security matters.

### Comparison Table

| Feature | CMD batch | Bash |
| --- | --- | --- |
| First argument | `%1` | `$1` |
| Argument list | `%*` | `"$@"` |
| Argument count | No single built-in batch array/count equivalent | `$#` |
| Shifting positions | `SHIFT` / `SHIFT /1` | `shift` |
| Stripping wrapper quotes | `%~1` | Shell already parsed caller quotes; `"$1"` when used |
| Full path/filename | `%~f1`/`%~nx1` | Use pathname utilities/APIs |
| Exit status | `ERRORLEVEL`/`EXIT /B` | `$?`/`exit` |
| Quoting paths | `"%~1"` common | `"$1"` |
| Delayed expansion | `!VAR!` | No equivalent mechanism; shell expansion has its own rules |

**Never translate character-by-character** from one language to another. Translate according to process, argument, and filesystem contracts.

## 43. Windows Filenames, Unicode, and CMD Code Pages

Windows filenames can contain non-ASCII Unicode characters. CMD batches process command text/output through multiple factors:

- Code page and encoding of `cmd.exe`/console.
- Encoding of the `.cmd` file itself.
- How the launcher constructs the command line.
- Encoding of redirection and native commands.
- Terminal emulator/font rendering.
- Locale and Windows version.

### Why Not Just Run `CHCP 65001` and Call It Done?

`CHCP 65001` requests switching the active console code page to UTF-8 when supported. However, it:

- Does not guarantee every `.cmd` file is read correctly if file encoding/byte order mismatches.
- Does not make every legacy native executable UTF-8 aware.
- Does not fix quoting/expansion logic or special-character bugs.
- Can alter behavior of certain tools expecting a different code page.

If a workflow strictly requires full Unicode support in input filenames, output, and logs, PowerShell 7/.NET or an application using Unicode filesystem APIs usually offers a more verifiable model.

### Avoid Printing Sensitive Paths into Logs

A path can contain usernames, internal project names, or organizational details. Log only what is needed for diagnostics and restrict log file permissions; avoid printing the full environment/paths to public channels by default.

## 44. Read-Only Batch Template: Inspecting a File Path

Save as `inspect-input.cmd` in a study directory:

~~~bat
@echo off
setlocal DisableDelayedExpansion

rem Usage: inspect-input.cmd "C:\Lab Files\report.csv"
rem This diagnostic example never edits the input file.

if "%~1"=="" goto usage
if not "%~2"=="" goto usage

if not exist "%~f1" goto missing

rem Common directory detection by testing a trailing separator.
if exist "%~f1\" goto is_directory

echo Input value: "%~1"
echo Full path: "%~f1"
echo Directory: "%~dp1"
echo File name: "%~nx1"
echo Base name: "%~n1"
echo Extension: "%~x1"
echo Attributes: %~a1
echo Last modified: %~t1
echo Size in bytes: %~z1
exit /b 0

:usage
echo Usage: inspect-input.cmd FILE 1>&2
exit /b 2

:missing
echo File does not exist: "%~f1" 1>&2
exit /b 3

:is_directory
echo Expected a file, received a directory: "%~f1" 1>&2
exit /b 4
~~~

### What the Script Does

1. Never modifies the input file.
2. Uses `SETLOCAL` and disables delayed expansion to reduce impact on names containing `!` in typical cases.
3. Requires exactly one argument per simple contract.
4. Checks existence before querying metadata.
5. Attempts to distinguish directories from files using the trailing-separator test pattern.
6. Prints path/metadata fields to practice modifiers.
7. Returns meaningful status codes 0/2/3/4.

### What the Script Does Not Guarantee

- Not a security validator for arbitrary quote/metacharacter strings.
- `IF EXIST` and the trailing-separator trick do not replace structured file-type APIs across all filesystems/reparse points.
- The file may disappear or change between the existence check and metadata read.
- Date/time metadata is a locale-dependent display string.
- Does not handle recursion, symlink identity, ACLs, or complex network failures.
- Does not guarantee Unicode/encoding across every CMD session.
- Does not run in PowerShell by copying commands into a `.ps1`.

### Safe Manual Test

Create a dedicated test file in a directory you manage, such as `sample report.txt`, then run:

~~~bat
inspect-input.cmd "C:\Lab Files\sample report.txt"
echo Exit code: %ERRORLEVEL%
~~~

The path is illustrative. If the file does not exist, the script is expected to return code 3. Never create/overwrite a production file just to test a learning snippet.

## 45. Scenario: Calling a Script from a Different Directory

Suppose files and folders:

~~~text
C:\Tools\Inspector\
  inspect-input.cmd
  config\
    settings.ini

D:\Projects\Client A\
  report.csv
~~~

You are currently in:

~~~text
D:\Projects\Client A
~~~

and run:

~~~bat
"C:\Tools\Inspector\inspect-input.cmd" "report.csv"
~~~

Inside the batch:

- `%~dp0` points to `C:\Tools\Inspector\`.
- `%~f1` resolves to `D:\Projects\Client A\report.csv` via the working directory.
- `%~dp1` points to the folder containing `report.csv`.
- `%~nx1` is `report.csv`.
- `%CD%` is initially `D:\Projects\Client A` if the caller did not change CWD.

### Two Different Path Sources in the Same Script

~~~bat
@echo off
type "%~dp0config\settings.ini"
type "%~f1"
~~~

The first line reads **configuration located beside the script**. The second line reads **input chosen by the caller**. Never swap `%~dp0` with `%~dp1` or vice versa when their purposes differ.

### Why Is This a Good Pattern for Automation?

- The script can be invoked from CI/Task Scheduler/shortcuts at a different CWD and still locate config next to the script.
- Relative inputs still resolve against the caller's CWD, forming a clear, describable contract.
- The script does not need to alter the global CWD to find config files.
- Debugging is straightforward: you know the exact origin of each path.

When running via Task Scheduler, set **Start in / working directory** for relative inputs or prefer absolute input paths. Do not assume Task Scheduler shares the same CWD as a user's terminal.

## 46. Troubleshooting Table for Batch Parameter and Path Errors

| Symptom | Common cause | How to verify and fix |
| --- | --- | --- |
| `%1` has leading/trailing quotes | Caller quoted an argument with spaces | Use `%~1` when needing unquoted value; re-quote when passing path to commands |
| `TYPE %~1` reports bad path | Spaces split the path into multiple arguments | `TYPE "%~1"` in normal path contexts |
| `%~f1` points to wrong directory | Input is relative path; CWD differs from expected | Check `%CD%`, use absolute path or clear contract |
| `%0` is not an absolute path | Script was called by name/relative path | Use `%~f0` before `SHIFT`; do not assume `%0` is immutable |
| `%~dp0` does not equal `%CD%` | Script directory differs from working directory | Use the expression matching your goal |
| `%~dp0` vanishes after `SHIFT` | `SHIFT` can shift position 0 | Save script directory at the top, or use `SHIFT /1` when appropriate |
| `%*` still prints old arguments after `SHIFT` | `%*` does not reflect `SHIFT` | Iterate current positional parameters; never treat `%*` as remainder |
| `%10` is not the 10th parameter | CMD parses position differently than expected | Use `SHIFT` / redesign parser |
| `%~x1` is only `.gz` | Modifier extracts final extension | Never infer content format from filename |
| `%~z1` is empty/wrong | File missing, is a directory, or metadata unavailable | Verify existence, resource type, permissions |
| `%~t1` cannot be parsed | Date/time is a locale-dependent string | Use datetime objects in PowerShell/.NET |
| `%~s1` doesn't produce an 8.3 name | Volume/FS has short names disabled | Do not rely on short paths to avoid quoting |
| `%~$PATH:1` is empty | File not in `PATH` dirs, wrong name, or different env | Check `PATH`, absolute path, and actual shell lookup |
| CMD resolves a different tool than PowerShell | Different command resolution/alias/function/`PATHEXT` | Compare `where.exe` vs. `Get-Command` and absolute executable paths |
| `C:foo` differs from `C:\foo` | Drive-relative path | Require absolute input or check per-drive CWD |
| `CD /D` fails to enter UNC | CMD does not support UNC CWD that way | Consider `PUSHD`/`POPD` when policy and permissions allow |
| `echo %VAR%` in parentheses prints old value | Parse-time percent expansion | Use delayed expansion with controlled variables or split blocks |
| `!` disappears from filename | Delayed expansion interprets exclamation marks | Disable delayed expansion in path-handling sections |
| `&`/`|` splits command in half | Unquoted argument or double parse | Never embed inputs in command strings; validate/use APIs |
| `FOR %%F` errors at CMD prompt | Prompt normally uses one `%` | Use `%F` interactively; `%%F` in batch |
| `FOR /F` skips blank lines | Text parsing semantics of `FOR /F` | Use an appropriate parser or PowerShell/.NET |
| `CALL` changes meaning of special chars | Extra parse/expansion stage | Do not double-expand inputs; avoid `CALL` on untrusted data |
| `IF ERRORLEVEL 1` matches code 2 or 5 | Operator tests `>=` | Check descending order or capture status explicitly |
| `%ERRORLEVEL%` in block is stale | Percent expansion occurred before command ran | Use `IF ERRORLEVEL` at right point or move out of block |
| Script closes entire terminal | Used `EXIT` instead of `EXIT /B` | Exit batches with `EXIT /B` when returning to caller |
| Filename reported as existing yet unreadable | `IF EXIST` does not guarantee permissions/type | Handle errors at actual file-open step |
| Another file gets overwritten | Output name built and written unchecked | Use dedicated workspace, check overwrite, and commit safely |
| File changes between check and use | TOCTOU, concurrent writes, reparse points | Use handles/APIs and safe protocols when critical |
| Unicode garbled in CMD logs | Encoding/code page and terminal mismatch | Inspect pipeline; use PowerShell/.NET for complex Unicode |
| Batch from Task Scheduler misses config | Task CWD differs from terminal | Use `%~dp0` for bundled config; set Start in appropriately |
| PowerShell calling batch breaks quotes | Different parsers and native argument passing | Call `& 'script.cmd' 'path'`; verify version/`argv` |
| Empty arg stops `SHIFT` loop early | Loop uses `if "%~1"==""` as sentinel | Design interface without empty args or use another parser |
| Names containing `%` fail to pass cleanly | CMD has percent-expansion passes | Test each parse pass or move path handling to APIs |
| File has `.txt` yet is not text | Extension does not verify content | Validate file format when actually reading |

### A Repeatable Debugging Workflow

1. Record **exact invocation**: CMD prompt, another batch, PowerShell, shortcut, or scheduler.
2. Inspect `%0`, `%~f0`, `%~dp0`, `%1`, `%~1`, and `%CD%`—only in a sandbox, never logging sensitive paths publicly.
3. Compare `%~f1` full path against caller intent.
4. If `SHIFT` is used, verify shift timing and any use of `%*`.
5. If `FOR` is used, distinguish `%%F` from `%1` and expansion stages.
6. If `(...)` blocks exist, check percent expansion and delayed expansion.
7. If `CALL`/`cmd /c` is used, count **parser layers**.
8. When operating on the filesystem, check existence, file type, and error codes **at the actual operation**.
9. If inputs have complex special characters, reduce complexity with PowerShell/.NET.
10. Only after finding root cause modify the real script, with backup/review and regression tests.

## 47. Practice Exercises with Answers

The exercises below assume you are writing a **`.cmd` or `.bat` file**, unless explicitly marked as Command Prompt or PowerShell. Filenames/paths are illustrative; do not create or modify production files for testing.

### Exercise 1 — First Parameter

**Question:** When running `demo.cmd alpha beta`, what are `%1` and `%2`?

**Answer:** `%1` is `alpha`, `%2` is `beta`. `%0` refers to the current batch command.

### Exercise 2 — Remaining Parameters

**Question:** Does `%*` include `%0`?

**Answer:** No. `%*` represents the arguments passed to the batch per CMD rules, excluding position `%0`.

### Exercise 3 — Quotes from Caller

**Scenario:** `demo.cmd "C:\Project A\report.csv"`. How do `%1` and `%~1` differ?

**Answer:** `%1` normally keeps the surrounding quotes, whereas `%~1` removes the wrapper quotes. When passing the path to commands, use `"%~1"` in ordinary path contexts.

### Exercise 4 — Full Path

**Requirement:** Print the full path from the first argument.

**Answer:**

~~~bat
@echo off
echo Full: "%~f1"
~~~

The value alone does not prove the file exists.

### Exercise 5 — Name and Extension

**Requirement:** Print filename with extension, without directory.

**Answer:**

~~~bat
@echo off
echo File name: "%~nx1"
~~~

### Exercise 6 — Name Without Final Extension

**Scenario:** Input is `C:\Backup\archive.tar.gz`. What is `%~n1`?

**Answer:** Normally `archive.tar`; `%~x1` is `.gz`. Modifiers split at **the final extension**, unaware of multi-extension archive formats.

### Exercise 7 — Script Directory

**Requirement:** Find `config.ini` located next to the batch file without changing the current directory.

**Answer:**

~~~bat
type "%~dp0config.ini"
~~~

Runs only if the file exists and is readable. `%~dp0` is the script's directory, not the caller's CWD.

### Exercise 8 — Relative Path

**Scenario:** Currently in `D:\Reports`, you call `C:\Tools\inspect.cmd .\input.csv`. Where does `%~f1` normally point?

**Answer:** `D:\Reports\input.csv` based on the working directory at path resolution time, not `C:\Tools\input.csv`.

### Exercise 9 — `%CD%` and `%~dp0`

**Question:** Are the two expressions always equal?

**Answer:** No. `%CD%` is the current working directory; `%~dp0` is the script's location via path expansion.

### Exercise 10 — File Exists?

**Requirement:** Check whether argument 1 points to an existing path.

**Answer:**

~~~bat
if not exist "%~f1" (
    echo Not found 1>&2
    exit /b 3
)
~~~

`IF EXIST` does not guarantee it is a regular file or readable. If the interface requires a specific file, check further.

### Exercise 11 — File Size

**Requirement:** Print the byte size of argument 1's verified existing file.

**Answer:**

~~~bat
echo Bytes: %~z1
~~~

Do not use `SET /A` to sum very large file sizes without accounting for integer limits.

### Exercise 12 — Last Modified

**Requirement:** Print the file's last modified time.

**Answer:**

~~~bat
echo Modified: %~t1
~~~

This is a locale-dependent display string; if ISO timestamps and arithmetic are needed, use proper datetime APIs.

### Exercise 13 — Attributes

**Requirement:** Print attributes of argument 1.

**Answer:**

~~~bat
echo Attributes: %~a1
~~~

Do not treat it as full ACLs or access policies.

### Exercise 14 — Short Filename

**Question:** Does `%~s1` always remove spaces and produce a valid 8.3 name?

**Answer:** No. Short names may not exist depending on volume/filesystem/config. Use quoting/path APIs instead of relying on short names.

### Exercise 15 — Search Along `PATH`

**Requirement:** Locate the path of the filename passed in `%1` across directories in `PATH`.

**Answer:**

~~~bat
echo Path search result: %~$PATH:1
~~~

If not found, it can be empty; not identical to `ShellExecute` or all Windows lookup rules.

### Exercise 16 — Nine Parameters

**Question:** Is `%10` the 10th parameter in the same way `%9` is the 9th?

**Answer:** No. Use `SHIFT` or design a different parser/interface to access more parameters.

### Exercise 17 — `SHIFT`

**Requirement:** After handling `%1`, move the next argument into `%1`.

**Answer:**

~~~bat
shift
~~~

Or `SHIFT /1` in supporting environments if you want to preserve `%0`.

### Exercise 18 — `SHIFT` and `%*`

**Question:** After a `SHIFT`, does `%*` hold only the remaining unprocessed arguments?

**Answer:** No. `%*` is unchanged by `SHIFT`. Do not use it as a remainder list.

### Exercise 19 — Keeping Script Directory During `SHIFT`

**Requirement:** Preserve the script's location when calling `SHIFT` multiple times.

**Answer:**

~~~bat
@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
shift
echo Original directory: "%SCRIPT_DIR%"
~~~

Save before shifting; `SHIFT /1` is also an option when command extensions fit.

### Exercise 20 — `FOR` Variable in Batch

**Requirement:** Use `FOR` variable `F` to print filename without directory.

**Answer:**

~~~bat
for %%F in ("C:\Lab Files\demo.txt") do @echo %%~nxF
~~~

Use `%%F` in batch, not interactive CMD prompt's `%F`.

### Exercise 21 — `FOR` at Command Prompt

**Requirement:** Write the direct CMD prompt version of exercise 20.

**Answer:**

~~~bat
for %F in ("C:\Lab Files\demo.txt") do @echo %~nxF
~~~

### Exercise 22 — `%~f1` and `%%~fF`

**Question:** Do they come from the same data source?

**Answer:** Not necessarily. `%~f1` comes from **positional batch argument 1**; `%%~fF` comes from **the `FOR` loop variable `F`** inside the batch.

### Exercise 23 — Parse Time Inside a Block

**Scenario:**

~~~bat
set "N=old"
(
    set "N=new"
    echo %N%
)
~~~

**Answer:** The printed value can be `old` because `%N%` expands when CMD parses the whole block, before the `SET` inside executes.

### Exercise 24 — Delayed Expansion

**Requirement:** Print the new value of `N` inside a block when it changes continuously.

**Answer:**

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "N=old"
(
    set "N=new"
    echo !N!
)
~~~

However, delayed expansion risks corrupting file-path data containing `!`; use it within appropriate scopes.

### Exercise 25 — Paths Containing `!`

**Question:** Why not always enable `EnableDelayedExpansion` when processing filenames?

**Answer:** `!` signifies delayed variable expansion; a path containing that character can be altered during certain parsing stages, especially inside `FOR`. Enable only when needed, or use PowerShell/.NET for complex paths.

### Exercise 26 — `CALL` and Another Batch File

**Requirement:** Invoke `helper.cmd` and continue executing the current batch.

**Answer:**

~~~bat
call "%~dp0helper.cmd"
if errorlevel 1 exit /b 1
echo Helper finished successfully.
~~~

Pattern is only suitable when `helper` is trusted code and the file exists. Avoid double-expansion with untrusted data.

### Exercise 27 — Checking Error Codes

**Question:** Does `IF ERRORLEVEL 3` mean "status equals 3"?

**Answer:** No. It checks whether **status is greater than or equal to 3** per CMD rules.

### Exercise 28 — Returning an Error Code Without Closing CMD

**Requirement:** Batch must terminate with status 2 when input is missing.

**Answer:**

~~~bat
if "%~1"=="" exit /b 2
~~~

`EXIT /B` is normally appropriate for exiting a batch/subroutine, instead of `EXIT` which can close the CMD process.

### Exercise 29 — UNC Paths

**Question:** Why might `CD /D "\\server\share\dir"` fail to change directory as expected?

**Answer:** CMD generally does not support UNC as current directory that way. `PUSHD`/`POPD` can support shares using temporary drives when command extensions, permissions, and connectivity fit; it is not a bypass for network permissions.

### Exercise 30 — Drive-Relative Paths

**Question:** Are `C:folder\file.txt` and `C:\folder\file.txt` the same?

**Answer:** No. The form without `\` after the colon can be relative to drive C's current directory; the form with `C:\` is anchored at drive C's root.

### Exercise 31 — PowerShell Script Directory

**Requirement:** Inside a `.ps1` file, use the script directory to build a path to `config\defaults.json`.

**Answer:**

~~~powershell
$config = Join-Path $PSScriptRoot 'config\defaults.json'
~~~

`$PSScriptRoot` is the proper automatic variable in script context; never use `%~dp0` in PowerShell.

### Exercise 32 — PowerShell `Get-Item`

**Requirement:** Retrieve full path/size/last modified as object data for a real file.

**Answer:**

~~~powershell
$item = Get-Item -LiteralPath 'C:\Lab Files\demo.txt' -ErrorAction Stop
$item.FullName
$item.Length
$item.LastWriteTimeUtc
~~~

Run only when the file exists; `Length` represents file size for `FileInfo`.

### Exercise 33 — Bash Positional Parameters

**Requirement:** In Bash, print each argument without splitting on whitespace.

**Answer:**

~~~bash
printf '[%s]\n' "$@"
~~~

`"$@"` is not like CMD's `%*`; the two shells have different parsing/quoting.

### Exercise 34 — Extension Is Not Content Type

**Scenario:** `%~x1` returns `.json`. Is that enough to conclude the file is valid JSON?

**Answer:** No. You must open/parse/validate the file with an appropriate JSON parser when reliability is required.

### Exercise 35 — Safe Output Naming Design

**Requirement:** Form a proposed output name from `report.csv` as `report-checked.txt` without writing the file yet.

**Answer:**

~~~bat
echo Proposed output: "%~n1-checked.txt"
~~~

Before actually creating it, choose a target folder, check overwrite, permissions, and race conditions.

### Exercise 36 — Choosing the Right Tool

**Scenario:** A service receives filenames from the Internet containing Unicode and special characters, needing path validation and JSON output. Should `%~f1` and `FOR /F` serve as the main parser?

**Answer:** Unsuitable. Use an application framework or PowerShell/.NET filesystem APIs with input validation, path policies, access controls, and a JSON serializer; batch expansion is not a strong enough security boundary for arbitrary input.

## 48. Checklist for Writing Batches That Process Parameters and Paths

- [ ] I know the script is executed by **`cmd.exe`**, not Bash or PowerShell.
- [ ] I distinguish `%0` (batch command) from `%1`..`%9` (arguments).
- [ ] I understand `%*` represents arguments yet is not a typed array of elements.
- [ ] I do not use `%10` to directly access the tenth argument.
- [ ] I understand `%1` may carry wrapper quotes while `%~1` strips them per CMD rules.
- [ ] I **re-quote the entire path** when passing it as an argument to a command.
- [ ] I do not treat quotes as a general anti-injection mechanism for untrusted inputs.
- [ ] I know `%~f1` produces full-path form yet does not prove the file exists.
- [ ] I distinguish `%~d1`, `%~p1`, `%~n1`, and `%~x1`.
- [ ] I use `%~dp1` to extract drive + directory of the input when appropriate.
- [ ] I use `%~nx1` to extract filename with extension.
- [ ] I do not treat file extensions as content-format validators.
- [ ] I know `%~dp0` points to the script directory, not the caller's current directory.
- [ ] I check `%CD%` when inputs are relative paths.
- [ ] I save the script directory **before `SHIFT`** or use `SHIFT /1` if needed.
- [ ] I do not expect `%*` to change after `SHIFT`.
- [ ] I handle empty arguments properly if a `SHIFT` loop uses an empty sentinel.
- [ ] I use `%~a1`, `%~t1`, `%~z1` for metadata inspection when the file exists.
- [ ] I do not parse `%~t1` time as a portable timestamp format.
- [ ] I do not treat byte size as Unicode character count or line count.
- [ ] I do not use `SET /A` for total file sizes exceeding CMD integer capacity.
- [ ] I do not rely on `%~s1` as a standard way to remove spaces.
- [ ] I understand `%~$PATH:1` is only a specific search along environment `PATH`.
- [ ] I verify executable paths if the batch invokes critical tools.
- [ ] I distinguish batch modifier `%~f1` from `FOR` modifier `%%~fF`.
- [ ] I remember CMD prompt uses `%F` while batch files use `%%F` for `FOR` variables.
- [ ] I do not confuse `FOR /F` text parsing with structured filesystem handling.
- [ ] I check parse-time percent expansion inside `(...)` blocks.
- [ ] I use delayed expansion only when changing variable values inside blocks must be read.
- [ ] I consider turning off delayed expansion when handling paths containing `!`.
- [ ] I watch out for `&`, `|`, `^`, `%`, `!`, and parentheses.
- [ ] I do not use `CALL`/`cmd /c` to double-expand untrusted data.
- [ ] I understand `IF ERRORLEVEL n` checks **`>= n`**, not equality.
- [ ] I check exit status immediately after the command being tested.
- [ ] I do not read `%ERRORLEVEL%` inside the same block after a command expecting the new value.
- [ ] I use `EXIT /B` with explicit status to end batches/subroutines.
- [ ] I use `SETLOCAL` to limit caller environment modifications.
- [ ] I do not treat `SETLOCAL` as a transaction or security sandbox.
- [ ] I do not assume `C:relative` equals `C:\absolute`.
- [ ] I understand UNC paths lack drive letters like local-drive paths.
- [ ] I do not assume `CD /D` supports UNC as CWD.
- [ ] I only use `PUSHD`/`POPD` with authorized shares.
- [ ] I do not arbitrarily alter `PATH`/registry/mapped drives to fix one input path.
- [ ] I distinguish `%~dp0config.ini` and `%~f1` by file origin.
- [ ] I know PowerShell's launcher has different quote/`argv` rules than CMD.
- [ ] I understand PowerShell uses `$PSScriptRoot` and filesystem objects instead of `%~dp0`.
- [ ] I understand Bash uses `"$@"`, `$1`, `shift` rather than `%1`/`SHIFT`.
- [ ] I use PowerShell/.NET when needing Unicode, nested data, or strong path parsers.
- [ ] I do not print sensitive paths/credentials into public logs.
- [ ] I only operate on files/directories belonging to the right workflow and with a rollback plan.
- [ ] I check file existence, resource type, and permissions before risky actions.
- [ ] I understand TOCTOU and do not treat `IF EXIST` as a file lock.
- [ ] I do not overwrite real files merely to test a learning example.
- [ ] I have tests for paths with spaces, non-ASCII, and supported special characters.
- [ ] I can explain the exact output of every modifier before using it in automation.

## 49. Key Takeaways

**Batch parameters are positional variables provided by CMD**, with `%0` reserved for the batch command and `%1`..`%9` for arguments. `%*` represents all arguments per CMD rules, yet **does not change when `SHIFT` shifts positions**. In scripts handling more than nine arguments, use `SHIFT` per contract; if the script directory is still needed, save `%~dp0` upfront or use `SHIFT /1` with matching command extensions.

**CMD has expressive path-expansion syntax yet is not a typed filesystem API.** `%~1` strips wrapper quotes, `%~f1` forms a full path, `%~d1`/`%~p1`/`%~n1`/`%~x1` extract parts, and `%~dp1` and `%~nx1` combine common parts. `%~a1`/`%~t1`/`%~z1` supply metadata in CMD display format when the path is valid; `%~s1` relies on short-name support and `%~$PATH:1` only searches a directory list. **Never treat full paths, extensions, or text metadata as complete proof of file existence, permissions, or contents.**

**Script directory differs from current directory.** `%~dp0` opens configuration files sitting beside the batch, whereas `%~f1` resolves caller-supplied input, potentially relative to the current working directory. Place quotes around **the entire path** when invoking commands; distinguish drive-relative `C:foo`, absolute `C:\foo`, and UNC `\\server\share\foo`. Changing CWD via `CD /D`/`PUSHD` must be deliberate; passing absolute paths when tools permit is better.

**Batch hazards lie across multiple parsing stages.** `%VAR%` inside `(...)` blocks can expand before commands inside run; `!VAR!` enables delayed expansion yet can corrupt data containing `!`. `CALL` can trigger an extra expansion pass, `FOR` uses `%%F` in files versus `%F` at the CMD prompt, and `IF ERRORLEVEL n` tests **greater than or equal to n**. When handling untrusted inputs or complex filenames, the sustainable solution is usually **PowerShell parameter binding + `Get-Item -LiteralPath` or .NET filesystem APIs** rather than stacking escaping tricks.

A reliable batch script must answer: **how are input parameters parsed, which directory resolves each path, does the script alter CWD/environment, are files checked for proper type/permissions, and what exit code is returned to the caller?** Once these questions are clearly defined, `%~...` modifiers become handy tools for writing concise, readable, testable Windows automation.
