# Passing Arguments to Native Programs on Windows

## 1. Goal and Real-World Scenario

On Windows, calling a program from PowerShell can look very simple:

```powershell
git.exe status
```

Yet when arguments contain **spaces, double quotes, special characters, empty strings, or trailing backslashes**, what the program receives may differ from the strings we see. The issue arises especially when porting a command from CMD to PowerShell, calling `.exe` applications from scripts, or upgrading from Windows PowerShell 5.1 to PowerShell 7.

This lesson belongs to the **Parameters and Arguments** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. It ties together shell skills, paths, quoting, environment variables, pipelines, exit codes, and testable automation. Content focuses on **passing arguments to native programs on Windows**, with PowerShell, CMD, and Win32 examples.

After this lesson, you will be able to:

1. Distinguish **PowerShell cmdlets**, **native programs**, and **CMD internal commands**.
2. Explain why the Windows API accepts a command-line string while programs normally build their own `argv` list.
3. Pass an argument containing spaces or quotes, and preserve empty arguments on supported PowerShell versions.
4. Use the call operator `&`, argument arrays, splatting, and inspect `$LASTEXITCODE`.
5. Recognize differences between PowerShell 5.1 and 7.3+, `$PSNativeCommandArgumentPassing`, `--%`, and commands routed via `cmd.exe`.
6. Know when to use `Start-Process` or `ProcessStartInfo.ArgumentList`, and when to pass data via files/stdin instead of oversized command lines.

## 2. Identifying the Exact Command Being Called

PowerShell supports multiple kinds of commands. They look similar on the surface yet have different parameter-passing rules:

| Type | Examples | How Parameters Are Processed |
|---|---|---|
| **Cmdlet** | `Get-ChildItem`, `Select-String`, `Get-Content` | PowerShell parameter binder: parameter names, .NET values, types, object pipeline |
| **PowerShell function/script** | `function Invoke-Test { ... }`, `.ps1` files | PowerShell binder and the script's own syntax |
| **Native application** | `git.exe`, `python.exe`, `robocopy.exe`, `where.exe` | PowerShell prepares arguments then OS launches process; target app/runtime parses command line |
| **CMD internal command** | `dir`, `copy`, `set`, `for` | `cmd.exe` parser; to use CMD syntax from PowerShell, you must explicitly invoke CMD |
| **Batch file** | `build.cmd`, `legacy.bat` | Processed through `cmd.exe`, with `%VAR%`, `^`, `&`, pipeline, and redirection rules |

Inspect the current command before using it:

```powershell
# Command type, path, and source
Get-Command git -All
Get-Command where -All
Get-Command where.exe -CommandType Application

# Running PowerShell version
$PSVersionTable.PSVersion
```

For example, `where` in PowerShell is usually an alias for `Where-Object`, whereas `where.exe` is the Windows program. `dir` in CMD and `dir` in PowerShell also differ fundamentally: PowerShell typically maps `dir` to `Get-ChildItem`.

**Rule:** specify the `.exe` extension when a name collides with an alias/cmdlet, and verify which shell you are running before copying commands.

## 3. Execution Model: PowerShell → Win32 → Native Program

On Unix, programs typically launch via `execve` with an `argv` string array. On Windows, the `CreateProcessW` API takes a **command-line string** (`lpCommandLine`) along with the target program details. It **does not provide a pre-split OS-level `argv` array**. The C/C++ runtime, .NET, or a custom parser written by the program decides how to turn that string into arguments.

```mermaid
flowchart TD
    A["Command in PowerShell"] --> B["PowerShell parses syntax, variables, arrays"]
    B --> C["Native argument passing of the running version"]
    C --> D["Win32 CreateProcessW: command-line string"]
    D --> E["Application runtime / parser"]
    E --> F["argv or argument structure the app actually receives"]
    F --> G["Application executes and returns exit code"]
```

Suppose you want an argument with value `C:\Program Files\Demo\data.txt`. At the PowerShell layer, you create **one string value**. PowerShell/the runtime must then serialize that value into a properly quoted command line for the child process. The child program then parses that command-line string under its own rules. Thus there can be **two parsing layers**; routing through `cmd.exe /c` adds yet another layer.

| Layer | Diagnostic Question | Failure Sign |
|---|---|---|
| PowerShell parser | Are `$`, `'`, `"`, `&`, or pipeline symbols carrying PowerShell meaning? | Variables fail to expand, pipeline misbehaves |
| Native argument passing | Does each element keep its boundaries, quotes, and empty strings? | Dropped `""`, merged/split arguments |
| Win32 | Is the command-line string valid and within size limits? | Process fails to launch |
| Target program | What parameters does its parser extract from the string? | App sees wrong `argv` or rejects options |

### Size Limits Worth Remembering

`CreateProcessW` has an `lpCommandLine` limit of **32,767 UTF-16 code units**, including the terminating NUL character. `cmd.exe` has a command-line limit of roughly **8,191 characters** per Microsoft documentation. These are two distinct thresholds; when invoking through CMD, you hit the lower cap first. Target applications may impose smaller limits of their own.

## 4. Calling Native Applications from PowerShell

### 4.1. Passing Each Argument as a Value

In PowerShell, enclose space-containing paths in quotes:

```powershell
# Run application by name if already on PATH
git.exe -C 'C:\Work Projects\Demo' status

# Locate a program by name using Windows where.exe
where.exe 'notepad.exe'
```

Arguments inside single quotes `'...'` do not expand PowerShell variables. Double quotes `"..."` expand variables, for example:

```powershell
$projectDir = 'C:\Work Projects\Demo'
git.exe -C $projectDir status
git.exe -C "$projectDir" status
```

For a string variable containing spaces, both commands aim to pass a single value to `-C` under modern native argument passing. Unlike POSIX sh/Bash, PowerShell **does not split string variables on `IFS`**. Quotes are still useful to express intent and handle complex expressions. Examples are illustrative: the directory must exist and Git must be installed.

### 4.2. The Call Operator `&` for Application Paths

When the application path lives in a string or variable, use the **call operator** `&`:

```powershell
$tool = 'C:\Program Files\Example Tool\tool.exe'
$inputFile = 'D:\Bao cao\quarter 4.txt'

# Run the app and pass each argument separately
& $tool '--input' $inputFile
```

`&` executes only the **program path/name**; it does not split a concatenated string into program name + parameters. Wrong example:

```powershell
$commandText = 'C:\Program Files\Example Tool\tool.exe --input D:\Bao cao\quarter 4.txt'
& $commandText   # looks for a program whose name is the entire string; usually fails
```

Avoid switching to `Invoke-Expression` or `iex` to "fix" commands concatenated from data. They **re-parse content as PowerShell code**, which is dangerous if paths/arguments come from untrusted sources. Keep the **program path** and **each argument** as separate values.

### 4.3. Using Argument Arrays and Splatting

Arrays allow building commands with variable parameter counts without string concatenation:

```powershell
$tool = (Get-Command git.exe -CommandType Application).Source
$arguments = @(
    '-C'
    'C:\Work Projects\Demo'
    'status'
    '--short'
)

& $tool @arguments
if ($LASTEXITCODE -ne 0) {
    throw "Git failed; exit code: $LASTEXITCODE"
}
```

`@arguments` is **array splatting**: PowerShell passes each array element as one call-site argument, useful when paths contain spaces or option counts vary. Do not stringify with `"$arguments"` and pass one string: boundaries will be lost.

Splatting **does not magically fix** every version compatibility issue: Windows PowerShell 5.1 still has legacy native argument passing behavior for embedded quotes and empty arguments.

## 5. Quotes and Special Characters Have Two Layers of Meaning

### 5.1. PowerShell Quoting Rules

```powershell
$name = 'Lan'

'Hello $name'               # literal string, no expansion
"Hello $name"               # expandable string: Hello Lan
'Path C:\new\file.txt'      # backslash is an ordinary character
```

PowerShell uses the **backtick (ASCII 0x60)** as its escape character in many PowerShell contexts; `\` is not PowerShell's general escape character. To put a literal double quote **inside** a PowerShell string, you can double the quote inside double quotes, escape with a backtick, or use a single-quoted string:

```powershell
$one = 'a"b'
$two = "a`"b"
$three = "a""b"
$one -eq $two -and $two -eq $three  # True
```

The snippet above governs **string values inside PowerShell**. How the native program receives that string depends on the argument-passing mode and the program's parser.

### 5.2. MSVC C Runtime Rules for Windows Command Lines

Many native applications written in C/C++ use the Microsoft C runtime's rules for turning a command-line string into `argv`:

- Spaces and tabs separate arguments **outside** segments enclosed in `"`.
- Double quotes generally group characters containing spaces into a single argument.
- Backslashes are literal in most positions, yet **receive special treatment immediately preceding a double quote**.
- For `2n` backslashes immediately before `"`, the runtime emits `n` backslashes and treats `"` as a quoting delimiter; for `2n+1` backslashes, the runtime emits `n` backslashes and one literal `"`.
- A path ending with a backslash and wrapped in `"..."` must be escaped properly at the **command-line construction layer**, or the trailing backslash will affect the closing quote.

These are rules of the **Microsoft C runtime**, not mandatory universal laws for all Windows programs. An application might use `CommandLineToArgvW` or a custom parser, with differences that must be tested.

**Do not try to build Win32 command-line strings manually** from unverified values. PowerShell 7.3+ or `ProcessStartInfo.ArgumentList` normally handles escaping through supported layers; when forced to route through `cmd.exe`, CMD syntax introduces yet another layer to consider.

## 6. Differences Between Windows PowerShell 5.1 and PowerShell 7.3+

Prior to PowerShell 7.3, when invoking native commands, PowerShell used a historical mechanism (*Legacy*) turning arguments into **one string** passed to the process. In certain situations, embedded quotes were stripped or empty arguments `''` disappeared before reaching the target app.

Starting in **PowerShell 7.3**, the new native argument passing mechanism better preserves **empty arguments** and **literal double quotes**. Control preference:

```powershell
$PSVersionTable.PSVersion
$PSNativeCommandArgumentPassing
```

`$PSNativeCommandArgumentPassing` is a feature of PowerShell **7.3 and later**; do not assume it exists or is supported in Windows PowerShell 5.1.

| Mode | Behavior to Remember |
|---|---|
| `Legacy` | Old behavior; escaping workarounds used for 5.1 may still apply |
| `Standard` | Passes arguments using the new mechanism, preserving embedded quotes and empty strings better |
| `Windows` | Default of PowerShell 7.3+ **on Windows**; like `Standard` but automatically falls back to `Legacy` for certain commands needing compatibility |

In `Windows` mode, Microsoft docs list compatibility exceptions routed to Legacy such as `cmd.exe`, `cscript.exe`, `wscript.exe`, and `.bat`, `.cmd`, `.js`, `.vbs`, `.wsf` files. Specific exceptions can vary by version; consult documentation for your exact PowerShell version, especially for `find.exe` or `sqlcmd.exe`. Selecting `Standard` or `Legacy` disables automatic `Windows`-mode exception switching.

On PowerShell 7.3+, you can change the mode **scoped to a script or session** when compatibility genuinely requires it:

```powershell
# PowerShell 7.3+; save original setting
$originalMode = $PSNativeCommandArgumentPassing
try {
    $PSNativeCommandArgumentPassing = 'Standard'
    # Call and check a known program
    & 'C:\Tools\myapp.exe' 'text with spaces'
    if ($LASTEXITCODE -ne 0) {
        throw "myapp.exe returned code $LASTEXITCODE"
    }
}
finally {
    $PSNativeCommandArgumentPassing = $originalMode
}
```

This illustrates **configuration management**; the application path is illustrative. Do not set `Legacy` globally just to dodge a bug without inspecting what the program actually receives. Scripts that previously added multi-layer manual escaping for PowerShell 5.1 must be re-tested after upgrading because identical strings may now be interpreted differently.

## 7. Verifying Argument Boundaries Accurately

You cannot verify a command passed arguments properly just by printing the string beforehand. You need a target program that **prints each `argv` element** and its length. If `python.exe` is installed and you run PowerShell 7.3+ in `Standard`/`Windows` mode where the app is not routed to `Legacy`, for example:

```powershell
python.exe -c 'import sys; print(repr(sys.argv[1:]))' 'bao cao.txt' '' 'a"b'
```

Expected output after the script/snippet has **three elements**:

```text
['bao cao.txt', '', 'a"b']
```

Do not assume Python is present on every machine; run this only when `Get-Command python.exe -CommandType Application` locates the real program, distinguishing a real installation from store stubs/aliases. Results on Windows PowerShell 5.1 may differ for empty arguments or embedded quotes.

Another example inspecting array splatting:

```powershell
$arguments = @(
    '-c'
    'import sys; print(repr(sys.argv[1:]))'
    'ho so 2026.txt'
    ''
    'a"b'
    'C:\Data\'
)

& python.exe @arguments
$nativeExitCode = $LASTEXITCODE
if ($nativeExitCode -ne 0) {
    throw "python.exe returned code $nativeExitCode"
}
```

In the modern mode, the array has six elements, where `-c` and the Python code are two control parameters; inside `sys.argv[1:]`, there are **four** user values: a space-containing name, an empty string, a quote-containing string, and a path ending with a backslash. Testing confirms they are not merged or split incorrectly.

## 8. When Commands Must Go Through CMD or Batch Files

Calling a `.cmd` file is not like calling an `.exe` directly. CMD has its own syntax: `&` chains commands, `|` builds pipelines, `>` redirects, `^` escapes in many contexts, and `%NAME%` expands variables. `(`, `)`, `!`, and `"` also obey batch/delayed-expansion rules.

In CMD:

```bat
rem Run an application with a path containing spaces
"C:\Tools\report.exe" "D:\Bao cao\thang 12.txt"

rem CMD internal command
dir "C:\Program Files"
```

In PowerShell, if you need **CMD's** `dir`:

```powershell
cmd.exe /d /c dir "C:\Program Files"
```

Everything after `cmd.exe /c` is still subject to **CMD's parsing rules**. User-supplied data can introduce characters carrying syntactic meaning to CMD:

```powershell
# Example of what NOT to do with untrusted input
$userInput = 'report.txt & echo SECOND_COMMAND'
$command = "type $userInput"
cmd.exe /c $command
```

The string above can cause CMD to run an extra command because of `&`. If the goal is merely reading a file, use a cmdlet with `-LiteralPath`:

```powershell
Get-Content -LiteralPath $userInput
```

This only reads if a file with that exact name exists, without re-parsing the path value as CMD syntax. Similarly, **batch files are still re-parsed by CMD** even when initially invoked from modern PowerShell. Use `cmd.exe /c` only when CMD features are genuinely required; for `.exe` files, prefer calling them directly.

## 9. Stop-Parsing Token `--%`: Use Within Its Proper Scope

On Windows, PowerShell has the `--%` token for native invocations. It causes the remainder of the command to be passed mostly as **literal text** so PowerShell does not interpret special characters:

```powershell
# Keep the | character inside CMD's parameter
cmd.exe /c --% echo "a|b"
```

Everything after `--%` still carries important limits:

- **Windows-only native calls**, unnecessary for cmdlets.
- PowerShell **does not expand PowerShell expressions or variables** like `$file` normally; it only expands Windows-style `%NAME%` environment variable references under the token's special rules.
- The token stays in effect only until the next **newline or pipeline character**. Backtick line continuations cannot extend it.
- Redirections like `>output.txt` after the token may be passed **verbatim to the program** rather than acting as PowerShell redirections.
- CMD or the target application's parser **can still interpret those literal characters as its own syntax**.
- The token does not lift CMD or Win32 command-line length limits.

Thus `--%` suits **static, controlled parameters**, not general dynamic data passing. For user-supplied values, prefer direct `.exe` invocation with individual argument strings.

### Do Not Confuse `--` and `--%`

| Token | Meaning |
|---|---|
| `--` | For **PowerShell cmdlets**, can end named parameters. For **native apps**, the literal `--` string is passed to the app, which decides how to handle it. |
| `--%` | **Stop-parsing** token strictly for native calls on Windows, changing how PowerShell reads the remainder of the line. |

Git example:

```powershell
git.exe diff -- 'path with spaces.txt'
```

`--` is interpreted by Git per Git's pathspec syntax; it is not PowerShell's stop-parsing token.

## 10. `Start-Process -ArgumentList`: Arrays Do Not Automatically Preserve Boundaries

`Start-Process` is useful when managing separate processes, window control, waiting, or output redirection. Yet `-ArgumentList` takes a single string or a **string array whose elements are joined with spaces** into one command-line string.

```powershell
# Array has two elements, yet Start-Process joins them with spaces
$parts = @('--input', 'C:\Work Files\report.txt')
Start-Process -FilePath 'C:\Tools\report.exe' -ArgumentList $parts -Wait
```

The target application may receive the wrong argument count because `C:\Work Files\report.txt` contains spaces. When forced to use `Start-Process`, you must **prepare proper quoting yourself** for the target app:

```powershell
# Illustrates ordinary path with spaces only
# Does not handle arbitrary strings with embedded quotes/backslashes
$argumentText = '--input "C:\Work Files\report.txt"'
$process = Start-Process -FilePath 'C:\Tools\report.exe' -ArgumentList $argumentText -Wait -PassThru
if ($process.ExitCode -ne 0) {
    throw "report.exe returned code $($process.ExitCode)"
}
```

`report.exe` is an illustrative path. For straightforward native calls, **`& $exe @arguments`** is usually clearer. Never assume `-ArgumentList @('a b', 'c')` keeps two distinct elements on arbitrary native programs.

## 11. `ProcessStartInfo.ArgumentList` on Modern .NET

PowerShell 7 running on modern .NET provides `System.Diagnostics.ProcessStartInfo.ArgumentList`. This property accepts **each argument string independently**, letting .NET handle escaping at the command-line construction layer.

```powershell
# Example running on Windows with PowerShell 7 and where.exe
$exe = (Get-Command where.exe -CommandType Application).Source
$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = $exe
$psi.UseShellExecute = $false
$psi.ArgumentList.Add('notepad.exe')

$process = [System.Diagnostics.Process]::Start($psi)
$process.WaitForExit()
$code = $process.ExitCode
$process.Dispose()
if ($code -ne 0) {
    throw "where.exe returned code $code"
}
```

`where.exe` is built into many Windows versions; a non-zero code may simply mean the requested name was not found. If calling your own tool present on the machine, add each element:

```powershell
$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = 'C:\Tools\myapp.exe'     # Example; replace path
$psi.UseShellExecute = $false
$psi.ArgumentList.Add('--name')
$psi.ArgumentList.Add('Lan Nguyen')
$psi.ArgumentList.Add('')
$psi.ArgumentList.Add('a"b')
$psi.ArgumentList.Add('C:\Data\')
```

`ArgumentList` handles quoting at the Windows launch layer, yet **the target application's parser may still have its own rules**. It does not disable dangerous application options. `ProcessStartInfo.Arguments` (a single string) and `ProcessStartInfo.ArgumentList` (a list of values) are separate properties and should not be mixed. Windows PowerShell 5.1 runs on .NET Framework, which lacks this `ArgumentList` API.

## 12. Output, Errors, and Exit Codes of Native Tools

Native programs normally have stdin/stdout/stderr and return a **numeric exit code**. This differs from PowerShell cmdlets' `ErrorRecord` mechanism:

```powershell
# Requires Git installed on machine
git.exe --version
$code = $LASTEXITCODE
if ($code -ne 0) {
    throw "Git failed, code: $code"
}
```

`$LASTEXITCODE` holds the exit code of the **most recent native program** (or scripts using `exit` in some cases). A subsequent cmdlet does not necessarily update `$LASTEXITCODE`. `$?` is a Boolean for the most recent PowerShell operation and is easily overwritten. Therefore, **capture `$LASTEXITCODE` immediately after the native program**.

By default, a native program returning non-zero **does not throw an exception** for `try/catch` to catch. PowerShell 7.4+ adds `$PSNativeCommandUseErrorActionPreference` to alter this behavior, though it is not enabled by default everywhere.

```powershell
# Redirecting stdout/stderr in PowerShell
& 'C:\Tools\report.exe' '--input' 'D:\Bao cao\report.txt' 1> output.txt 2> errors.txt
$code = $LASTEXITCODE
if ($code -ne 0) {
    throw "report.exe failed: $code; see errors.txt"
}
```

This example illustrates syntax only. Check encoding when redirecting native output: how PowerShell writes bytes and transcodes text differs between Windows PowerShell 5.1 and PowerShell 7, especially for binary data.

Not every non-zero exit code indicates a fatal error: `where.exe` returns 1 when nothing is found; `robocopy.exe` uses status bitflags where codes 0 through 7 generally indicate success or warnings, while **8 or higher** generally indicate errors. Always consult the target application's exit-code documentation.

## 13. `PATH`, Options, and Untrusted Data

For paths containing spaces:

```powershell
$exe = 'C:\Program Files\Demo App\demo.exe'
$file = 'D:\Shared Files\report.csv'
& $exe '--input' $file
```

This is **one program name** and **two arguments**. Do not embed double quotes inside the **variable's value** to "protect" the filename. If the tool is not on `PATH`, use the full path; in PowerShell, executables in the current directory are normally invoked as `.\tool.exe`.

`PATH` on Windows normally separates directories with semicolons:

```powershell
$env:PATH -split ';'
Get-Command git.exe -CommandType Application

# Modifies PATH in the current PowerShell process only
$env:PATH = "C:\Tools;$env:PATH"
```

Filenames starting with `-` can still be treated as options by the target program even when quoted. For tools supporting `--` to end options, you can write:

```powershell
git.exe -C 'C:\Work Projects\Demo' diff -- '-ten-tep.txt'
```

That is **Git's** pathspec rule, not a guarantee that every native tool understands `--` identically. `-LiteralPath` is a parameter of **many cmdlets**, not a general rule for `.exe` files.

PowerShell quoting protects data at the PowerShell layer. However, **if the string enters CMD, another parser, or a code-execution mechanism in the target program**, characters like `&` and `|` can regain syntactic meaning. Avoid `Invoke-Expression`, manually assembled `cmd.exe /c` strings, and calls that re-parse unvalidated data.

## 14. Diagnosing Argument-Passing Issues

| Symptom | Possible Cause | Fix |
|---|---|---|
| `The term 'C:\Program ...' is not recognized` | Combined app path and arguments in one variable passed to `&` | Separate `$exe` and each parameter |
| App receives multiple arguments instead of one filename | Wrong quoting at native/CMD layer | Use an `argv`-printing helper, try array splatting |
| Empty argument `''` disappears | Legacy mode on older PowerShell | Check version; test 7.3+ modern mode |
| Double quotes disappear or multiply | Escaping rule mismatch across PowerShell/runtime/CMD | Check `$PSNativeCommandArgumentPassing` mode |
| `$variable` fails to expand after `--%` | Stop-parsing token | Call `.exe` directly with variables |
| `.cmd` behaves differently from `.exe` | CMD re-parses `&`, `%`, `^`, quotes | Check CMD syntax or avoid CMD |
| `Start-Process -ArgumentList` with array fails | Elements were joined with spaces | Use `&` or `ProcessStartInfo.ArgumentList` |
| `catch` does not run despite tool error | Non-zero exit code is not automatically an exception | Read `$LASTEXITCODE` right after command |
| Cannot spawn process with oversized arguments | API/CMD or app limit | Batch inputs, read list file, or use stdin |
| `where` runs wrong command | Alias `Where-Object` | Use `where.exe` |

Effective troubleshooting order: (1) check `$PSVersionTable.PSVersion`; (2) run `Get-Command name -All`; (3) count intended elements including empty strings/quotes; (4) check native argument passing mode; (5) use a target `argv` printer to verify; (6) inspect `$LASTEXITCODE`, stderr, and code meanings in app docs.

## 15. Practice Exercises with Answers

### Exercise A — Paths Containing Spaces

Run in PowerShell on Windows:

```powershell
$dir = Join-Path $env:TEMP 'shell args demo'
New-Item -ItemType Directory -Path $dir -Force | Out-Null
Set-Content -LiteralPath (Join-Path $dir 'bao cao.txt') -Value 'hello'
Get-ChildItem -LiteralPath $dir -File | Select-Object -ExpandProperty Name
```

**Expected:** `bao cao.txt`. The cmdlet example confirms a space-containing path stays a single value before passing it to a native tool.

### Exercise B — Viewing `argv` with Python (If Available)

Requirement: PowerShell 7.3+ and a real `python.exe` installation. Check `Get-Command python.exe -CommandType Application`.

```powershell
$toPass = @(
    '-c'
    'import sys; print(len(sys.argv)-1, repr(sys.argv[1:]))'
    'mot hai'
    ''
    'co"nhay'
    'C:\Folder\'
)
& python.exe @toPass
$code = $LASTEXITCODE
if ($code -ne 0) { throw "Python returned code $code" }
```

**Expected:** Python reports **4 data arguments**: the space-containing string, empty string, string with a double quote, and path ending with a backslash. If not, check `$PSNativeCommandArgumentPassing` or the running runtime/version.

### Exercise C — Choosing the Right Invocation

```powershell
$tool = 'C:\Program Files\Demo App\demo.exe'
$arguments = @('--input', 'D:\Bao cao\data.txt')
& $tool @arguments
```

**Question:** How many arguments are intentionally passed to the application? Why not use `& "$tool --input D:\Bao cao\data.txt"`? **Answer:** two arguments, `--input` and the data path; concatenating them causes `&` to treat the **entire** text as the command name to locate.

### Exercise D — Which Approach Fits Which Scenario?

| Scenario | Reasonable Solution |
|---|---|
| Calling `git.exe` with space-containing filename | `& git.exe` with separate strings, or array splatting |
| Waiting for a child process and reading `ExitCode` | `Start-Process -Wait -PassThru` with verified quoting, or `ProcessStartInfo` |
| Must preserve empty/quoted args for native apps | PowerShell 7.3+ modern mode or `ProcessStartInfo.ArgumentList` |
| Running a `legacy.cmd` script | Understand CMD parser, test with controlled data |
| Passing tens of thousands of filenames | Batching, list file, stdin, or app's directory-walking feature |

## 16. Practical Principles

To pass arguments reliably on Windows, keep the **program name** and **each argument** as explicit separate values; prefer `& $exe @arguments` with modern PowerShell. Always keep in mind the **PowerShell → Win32 → application runtime** layers, plus the CMD layer when running `.cmd` or `cmd.exe`. Verify versions, empty arguments, double quotes/backslashes, untrusted data, and exit codes with appropriate tools.

Automation scripts should be tested with space-containing paths, filenames starting with `-`, embedded quotes, and empty values. When forced to use Windows PowerShell 5.1 or legacy batch files, document the interpreter explicitly and verify `argv` boundaries rather than copying rules from Bash or PowerShell 7.

### Technical References

- [Microsoft Learn — about_Parsing and `--%`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing).
- [Microsoft Learn — `$PSNativeCommandArgumentPassing`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables).
- [Microsoft Learn — `CreateProcessW`](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw).
- [Microsoft Learn — Parsing C command-line arguments](https://learn.microsoft.com/en-us/cpp/c-language/parsing-c-command-line-arguments).
- [Microsoft Learn — `Start-Process -ArgumentList`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process).
- [Microsoft Learn — .NET `ProcessStartInfo.ArgumentList`](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.argumentlist).
- [Microsoft Learn — Command prompt (Cmd.exe) command-line string limitation](https://learn.microsoft.com/en-us/troubleshoot/windows-client/shell-experience/command-line-string-limitation).
