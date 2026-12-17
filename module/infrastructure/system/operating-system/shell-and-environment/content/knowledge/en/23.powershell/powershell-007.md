# Native Argument Passing and Version Compatibility Modes

> **Chapter:** PowerShell
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Mastering the command-line environment across shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practicing scripting, process control, `PATH` configuration, and distinguishing Bash from PowerShell for safe, verifiable automation.

A PowerShell script invokes an `.exe` program with a spaced path, an empty argument, or a string containing double quotes. On a machine running Windows PowerShell 5.1, the program receives one list of arguments; when re-run under PowerShell 7.3 or later, the list can differ. On Windows, calling a `.cmd` file can even pass arguments differently from calling an `.exe` directly, **within the exact same PowerShell session**.

This is not necessarily a bug in the target program. PowerShell has **two processing layers**: PowerShell's parser analyzes the statement you write, and then the engine hands the parsed arguments to the native application launch mechanism. On Windows, native applications typically receive a **command-line string** via the process-creation API and parse it into arguments according to their own runtime; on Unix-like systems, processes usually receive an `argv` array from the OS. Consequently, a string-concatenation trick that "works on a laptop" may fail to preserve quotes, empty values, or argument boundaries in another environment.

Starting in PowerShell **7.3**, the `$PSNativeCommandArgumentPassing` preference variable lets you select `Legacy`, `Standard`, and `Windows` modes. This lesson shows how to choose modes deliberately, pass **each argument as a separate value** rather than assembling strings, inspect exact `argv` received by programs, distinguish `&`, `--%`, `--`, `Start-Process`, and `cmd.exe /c`, and handle exit codes afterward.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish PowerShell **cmdlets/functions/scriptblocks** from **native executables**.
2. Explain the two parsing layers: PowerShell tokenization and how the target app interprets command lines/`argv`.
3. Use the call operator `&` to execute an executable path stored in a variable.
4. Handle paths with spaces, double quotes, and trailing backslashes properly.
5. Use **argument arrays and splatting** instead of concatenating a command into one string.
6. Understand why `''` is **an empty argument**, distinct from passing no argument.
7. Distinguish quotes used as PowerShell syntax from literal `"` characters passed into a program.
8. Identify the native argument passing changes introduced in PowerShell 7.3.
9. Recognize the three modes `Legacy`, `Standard`, `Windows` and their OS defaults.
10. Explain automatic `Legacy` fallback behavior for certain Windows/batch programs.
11. Check `$PSVersionTable`, current mode, and feature support before relying on new capabilities.
12. Change modes **within an intentional scope**, never modifying global profiles recklessly.
13. Understand how `--%` differs from `--`, normal quoting, and app-defined end-of-options markers.
14. Recognize `Start-Process -ArgumentList` limitations with spaced and quoted strings.
15. Capture status via `$LASTEXITCODE`, distinguishing it from `$?` and the error stream.
16. Inspect Unicode/encoding handling and the difference between **arguments** and **stdin/stdout**.
17. Prevent injection caused by `Invoke-Expression`, `cmd /c`, or `.bat` files re-parsing untrusted data.
18. Design scripts compatible with both Windows PowerShell 5.1 and PowerShell 7 when required.
19. Build tests that observe actual `argv` for spaces, empty strings, quotes, and leading `-`.
20. Build a CI/CD troubleshooting workflow for native invocations without leaking secrets.

## 2. What Is a Native Command?

In PowerShell, you can invoke several command types:

| Type | Examples | Primary Mechanism |
| --- | --- | --- |
| Cmdlet | `Get-ChildItem -LiteralPath ...` | PowerShell parameter binding; input/output are typically objects. |
| Function | `function Test-Config { ... }` | PowerShell argument binding and scoping. |
| PowerShell Script | `.\build.ps1 -Target Debug` | Script run by PowerShell with parameter binding. |
| Native executable | `git.exe`, `python.exe`, `dotnet.exe`, `git`, `/usr/bin/grep` | PowerShell spawns a process; the program parses its own arguments. |
| Batch/command script | `.bat`, `.cmd` on Windows | Typically involves `cmd.exe`; adds parsing, expansion, and quoting layers. |

Key difference: native programs **do not automatically understand** PowerShell parameters like `-LiteralPath`, `-ErrorAction`, or pipeline objects. They receive values marshalled into the process and apply **the target program's own CLI contract**.

Example:

```powershell
Get-ChildItem -LiteralPath 'C:\My Project'
```

and:

```powershell
git -C 'C:\My Project' status
```

both contain a spaced path, yet the first is handled by the **cmdlet binder**, while the second performs a **native invocation** with Git's parser.

## 3. Argument Passing Flow Map

```mermaid
flowchart TD
    A["PowerShell code"] --> B["PowerShell parser\nquotes, variables, operators"]
    B --> C["Parsed argument values"]
    C --> D{"Version and passing mode"}
    D -->|"Legacy"| E["Legacy mechanism\ncan drop empty/quotes"]
    D -->|"Standard"| F["Modern mechanism\npreserves boundaries better"]
    D -->|"Windows"| G{"Target in fallback group?"}
    G -->|Yes| E
    G -->|No| F
    E --> H["Process-creation API / target runtime"]
    F --> H
    H --> I["Arguments actually received by program"]
```

A single value `"a b"` crosses at least two boundaries:

1. **PowerShell parser** resolves literals/variables to determine what values you intend to pass.
2. **Native argument passing** represents those values for the OS and target application.

On Windows there can also be a **second** `cmd.exe` parse step if you invoke `.bat`/`.cmd` or `/c`. Always diagnose which **layer** failed rather than adding backticks or quotes by guesswork.

## 4. Two Basic String Forms in PowerShell

Single-quoted strings:

```powershell
$who = 'Mai'
'Hello $who'
```

typically keep `$who` literal.

Double-quoted strings:

```powershell
$who = 'Mai'
"Hello $who"
```

expand variables to `Hello Mai`.

For paths needing no interpolation:

```powershell
'C:\Program Files\Example\tool.exe'
```

is a literal string. A single backslash does **not** act as an escape character as in many other programming languages.

### Arguments Containing Literal Quotes

```powershell
$literalQuote = 'a"b'
```

The value holds exactly three characters: `a`, `"`, `b`. The single quotes are **PowerShell delimiters**; they do not enter the value. If a native application must receive the literal `"` character, the argument passing engine must preserve it under the active mode.

## 5. Backtick Is PowerShell's Escape Character, Not Backslash

In PowerShell, **backtick** (`` ` ``) is the syntactic escape character; for instance:

```powershell
"She said `"hello`""
```

creates a string containing double quotes.

Common points of confusion:

- `\` is not PowerShell's general escape character.
- Inside a single-quoted string, `$` needs no escaping to stay literal.
- To include a single quote inside a single-quoted string, use two consecutive single quotes.
- Quoting **PowerShell code** differs from quoting a **Windows command-line string** parsed by a native program.
- A native program with its own parser may not follow the same rules as the standard C/C++ runtime.

**Never turn all arguments into a multi-layer escaped string** when you can pass each value separately.

## 6. Executable Paths with Spaces: Use `&`

When an executable path is stored in a variable:

```powershell
$exe = 'C:\Program Files\Example Tool\tool.exe'
```

then:

```powershell
& $exe --version
```

is the proper invocation **if the target file exists**.

Do not write:

```powershell
# Does not invoke the program; only prints/evaluates a string:
$exe --version
```

as a "command string" expecting PowerShell to re-parse the variable into a command. **`&`** invokes a **resolved command** followed by its arguments.

### Paths with Spaces Need Two Separate Quoting Contexts

```powershell
$exe = 'C:\Program Files\Example Tool\tool.exe'
$inputFile = 'C:\Work Files\input data.csv'

& $exe '--input' $inputFile
```

- Quoting `$exe` keeps the executable path as a single value.
- `$inputFile` is **one argument value**, even with spaces.
- You do not need to manually embed literal `"` characters inside `$inputFile` just to protect spaces in normal PowerShell syntax.

## 7. `&` Does Not Execute Text as a Shell Script

The call operator is not `eval`.

```powershell
$program = 'git'
& $program --version
```

invokes the command resolved from `$program`.

By contrast:

```powershell
$commandLine = 'git --version'
& $commandLine
```

is not interpreted as "run `git` with `--version`" as when typed interactively; PowerShell looks for a command named **that entire string**.

Therefore, store:

```powershell
$program = 'git'
$nativeArgs = @('--version')
& $program @nativeArgs
```

instead of packing both command name and arguments into one string. This also avoids `Invoke-Expression`, which risks executing untrusted input.

## 8. One Argument or Two Arguments?

Compare:

```powershell
& $exe '--output' 'C:\Reports\annual report.csv'
```

with:

```powershell
& $exe '--output=C:\Reports\annual report.csv'
```

They represent two **different CLI contracts**:

- The first passes two arguments: `--output` and `C:\Reports\annual report.csv`.
- The second passes one argument: `--output=C:\Reports\annual report.csv`.

Both are valid if supported by the application. PowerShell does not guess the target application's parser.

### Do Not Append Quotes Unnecessarily

```powershell
# With PowerShell 7.3+ Standard, pass the real value:
$path = 'C:\Reports\annual report.csv'
& $exe '--output' $path
```

Do not wrap `$path` in extra `"` characters at start/end assuming they merely guard spaces. Under modern modes, the program can receive unwanted **literal quote characters**.

## 9. Arrays Are the Natural Unit for Passing Arguments

An array preserves argument boundaries:

```powershell
$nativeArgs = @(
    '--input'
    'C:\Work Files\data.csv'
    '--format'
    'json'
    '--quiet'
)

& $exe @nativeArgs
```

With splatting `@nativeArgs`, PowerShell passes each array element as **an ordered argument** to the call.

Benefits:

- Spaces stay inside one element without accidentally splitting into multiple arguments.
- Options can be added or omitted conditionally.
- Eliminates custom string-building parsers.
- Easy to unit-test element count and each argument's contents.
- Code reviews clearly show which flag pairs with which value.

**Caveat:** Argument arrays remain subject to your PowerShell version's **native argument passing** rules. Under legacy passing, empty strings or embedded quotes can still mutate in transit.

## 10. Splatting Is Not a Pre-Concatenated Command

Example:

```powershell
$nativeArgs = @('--name', 'Mai Nguyen', '--dry-run')
& $exe @nativeArgs
```

represents **three arguments**.

Do not confuse with:

```powershell
$joined = $nativeArgs -join ' '
& $exe $joined
```

The second form passes **one value** containing the string `--name Mai Nguyen --dry-run`, not three arguments.

A few applications accept a raw command-line string via custom syntax, but that is an exception, not the default for native executables.

## 11. An Empty String Is a Valid Argument

Suppose a tool distinguishes:

```text
tool --label ""
```

from:

```text
tool --label
```

At the `argv` level, these two cases differ:

| Case | Expected List |
| --- | --- |
| Pass an empty value | `["--label", ""]` |
| Omit the value | `["--label"]` |

In PowerShell:

```powershell
$nativeArgs = @('--label', '')
& $exe @nativeArgs
```

is intended to pass **two arguments**, with the second having length `0`.

**Compatibility issue:** Windows PowerShell 5.1 and PowerShell releases prior to 7.3 use historical native argument passing that can **drop empty strings** during native invocations. PowerShell 7.3+ in `Standard` mode (and non-fallback `Windows` paths) preserves empty arguments properly.

Thus, when a tool distinguishes empty from missing, **test against the exact engine, OS, and target executable**.

## 12. Embedded `"` Inside an Argument

Suppose an API accepts:

```text
title=He said "hello"
```

A PowerShell value:

```powershell
$value = 'title=He said "hello"'
& $exe $value
```

is intended to be **one argument** containing literal `"` characters.

PowerShell 7.3+ in `Standard` mode is designed to preserve **embedded quotes** and empty arguments much better. In `Legacy`, historical escaping workarounds depend on the target and may behave differently.

### Never Propose "One Escaped String That Works Everywhere"

Tools can parse arguments:

- per Windows C runtime conventions;
- via a custom parser;
- via `cmd.exe` if it is a batch file;
- via an intermediate wrapper or launcher;
- via Unix `argv` on Linux/macOS.

Therefore, the goal is **verifying the arguments the program actually receives**, rather than judging a PowerShell command string by eye.

## 13. Trailing Backslashes in Paths

A classic test case:

```powershell
$path = 'C:\Work Folder\'
& $exe '--directory' $path
```

The value has a space and ends with `\`. In Windows command-line representations, a backslash immediately preceding `"` triggers special escaping/counting rules. If you manually build:

```powershell
# Counterexample: manual quote concatenation breaks easily at boundaries.
$rawLine = '--directory "' + $path + '"'
```

the resulting string may be misparsed by the target program.

**Preference:** Keep `$path` as a standalone value and pass it directly in `Standard` mode when available. With `Start-Process -ArgumentList` or legacy Windows PowerShell, apply the **target API and parser's** exact quoting rules instead of naive `"` wrapping.

## 14. Options Starting with `-` Are Not Always PowerShell Parameters

Native CLI example:

```powershell
& $exe '--output' 'out.json' '--verbose'
```

PowerShell normally forwards these option tokens to the **native application** rather than binding `--output` as a cmdlet parameter.

However, the target application interprets `-` or `--` by its own rules. For instance, many Unix-style CLIs treat `--` as "end of options":

```powershell
& $exe '--' '-report.txt'
```

Here `--` is sent as an **argument** to the native executable; if the target honors it as end-of-options, `-report.txt` is treated as a filename. If the target does not support `--`, behavior differs.

### A Leading `-` in Data Does Not Mean Escaping PowerShell

When data sits inside an array element:

```powershell
$nativeArgs = @('--name', '-draft')
& $exe @nativeArgs
```

the issue is whether **the target app's parser** reads `-draft` as an option or a value. Consult the app's documentation and use syntax like `--name=-draft` if its contract supports it.

## 15. PowerShell 5.1: Historical Behavior

**Windows PowerShell 5.1** (`powershell.exe`) uses legacy native argument passing. For tricky cases:

- Empty arguments may be stripped.
- Embedded quotes may be lost or require special escaping.
- Windows command-line argument boundaries can break when PowerShell joins strings.
- Internet snippets using doubled backslashes/quotes may only work for one specific target runtime.
- This legacy path is not automatically upgraded simply by installing PowerShell 7 side-by-side.

In legacy scripts, you might encounter:

```powershell
& $exe '\"some quoted value\"'
```

or similar escaping variants. **Do not treat these as standard patterns in PowerShell 7.3+**: workaround characters can be delivered literally under modern modes and corrupt application input.

When supporting 5.1, document allowed argument shapes and test on that exact runtime.

## 16. PowerShell 7.0–7.2: Lacks the 7.3 Mode Mechanism

PowerShell 7 is cross-platform, yet the **major native argument passing overhaul** arrived in PowerShell **7.3**.

Do not write:

```powershell
$PSNativeCommandArgumentPassing = 'Standard'
```

assuming PowerShell 7.0/7.1/7.2 supports 7.3 semantics. On older builds, setting that variable does not enable the new engine behavior.

**Verification rule:** Check the host version **actually running the script**, rather than inferring from `pwsh` or having a newer PowerShell installed elsewhere on disk.

## 17. PowerShell 7.3+: The Three Modes `Legacy`, `Standard`, and `Windows`

PowerShell 7.3 introduced the preference variable:

```powershell
$PSNativeCommandArgumentPassing
```

Supported values:

| Value | Purpose | Primary Effect |
| --- | --- | --- |
| `Legacy` | Compatibility with historical argument passing. | Retains legacy limits on empty strings and quotes. |
| `Standard` | Passes arguments with modern semantics, preserving boundaries better. | Best suited for typical native executables parsing standard argv. |
| `Windows` | Uses the modern mechanism except for recognized Windows programs/scripts falling back to legacy. | Preserves compatibility with batch/command files and specific Windows hosts. |

Defaults documented by modern PowerShell:

- On **Windows**: `Windows`.
- On **Linux/macOS**: `Standard`.

This is a **PowerShell session preference**, not a Windows Registry environment variable named `PSNativeCommandArgumentPassing`. Never use `[Environment]::SetEnvironmentVariable` to change this mode.

## 18. `Windows` Mode Does Not Mean Every Executable Uses `Legacy`

The `Windows` default has **two paths**:

1. For standard native executables not in the fallback list, it uses behavior matching `Standard`.
2. For recognized legacy programs/batch files, it falls back to **Legacy** for compatibility.

Conceptual example on Windows:

```powershell
$PSNativeCommandArgumentPassing = 'Windows'

& 'C:\Tools\custom.exe' @nativeArgs
& $env:ComSpec '/d' '/c' 'echo demo'
```

The first call takes the modern path if `custom.exe` is not in the fallback group; the second invokes `cmd.exe`, which is in the fallback group. Both calls experience different argument marshalling within the same session.

**Therefore:** When reporting a bug, record **the target executable name/type**, not just `PowerShellVersion=7.5` and `Windows` mode.

## 19. Fallback Targets in `Windows` Mode

According to Microsoft Learn documentation for PowerShell 7.6, `Windows` mode uses the `Legacy` path for recognized commands/extensions including:

| Specific Program Name | File Extension |
| --- | --- |
| `cmd.exe` | `.bat` |
| `cscript.exe` | `.cmd` |
| `find.exe` | `.js` |
| `sqlcmd.exe` | `.vbs` |
| `wscript.exe` | `.wsf` |

This table **is split into two independent columns**: the executables on the left and the **file extensions** on the right both belong to the fallback list; they are not row-by-row mappings. The list can change across PowerShell versions, so verify the documentation for **the exact version running**.

### A Subtle Detail

Different documentation versions have listed slightly different sets of executable names. Consequently, when strict compatibility matters, **do not hardcode assumptions about every fallback name**. Use `Trace-Command` or an `argv` test to verify your exact target.

## 20. Where Does `Standard` Differ from `Windows`?

Comparing:

```powershell
$PSNativeCommandArgumentPassing = 'Standard'
```

with:

```powershell
$PSNativeCommandArgumentPassing = 'Windows'
```

the documented difference is **automatic `Legacy` fallback** for recognized Windows targets. For executables outside the fallback list, both modes share the same modern mechanism.

Implications:

- You do not need to switch to `Standard` merely to pass normal arguments to an unlisted `.exe`.
- If `.cmd`/`.bat` scripts depend on legacy parsing, `Windows` provides compatibility by default.
- If a batch wrapper receives quoted/empty data, **switching to `Standard` does not turn CMD into a safe argv parser**.
- On Unix/Linux, default `Standard` introduces no `cmd.exe` compatibility rules.

**Never generalize `Standard` as always "safe" and `Windows` as always "legacy"**: they are engine compatibility choices per target type.

## 21. Choose Modes by Target, Not by Guesswork

Decision table:

| Scenario | Recommended Approach |
| --- | --- |
| PowerShell 7.3+ calling normal `.exe` or Unix binary | Use argument arrays and default mode; test edge cases. |
| Windows calling `.cmd`/`.bat` | Account for `Windows` fallback; avoid untrusted data via CMD parser. |
| Legacy automation relying on old quote escaping | Keep tested behavior or refactor incrementally; avoid abrupt global changes. |
| CLI requiring empty args/embedded quotes on 7.3+ | Prefer `Standard` semantics on supporting executables; verify argv. |
| Must support Windows PowerShell 5.1 | Design/test explicitly for Legacy; do not require new mode variable. |
| Cross-platform execution | Pin `pwsh` version, use splatting and OS-verified native targets. |
| Untrusted input reaching `.bat` | Avoid CMD entirely when an API or direct executable exists. |

The key criterion is **the target program's contract** and **actual runtime version**, not "on PowerShell just add extra quotes."

## 22. Identify Version and Platform Before Invoking

In PowerShell:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PSVersionTable.Platform
$PSVersionTable.OS
```

Some properties differ or are absent on Windows PowerShell 5.1. For a more portable check:

```powershell
$PSVersionTable.PSVersion.ToString()
$PSVersionTable.PSVersion -ge [version]'7.3'
```

To detect Windows in code running on both **Windows PowerShell 5.1** and PowerShell 7:

```powershell
$isWindowsPlatform =
    [Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT
```

This identifies the OS sufficiently for examples; modern cross-platform PowerShell Core also provides dedicated variables like `$IsWindows`.

**Do not infer version from `$PSHOME` or `pwsh.exe` path alone** when multiple side-by-side versions may be installed.

## 23. Read Mode Without Creating a "Fake" Variable on Older Versions

Because the new mode arrived in 7.3, gate on version first:

```powershell
$isModernPassing = $PSVersionTable.PSVersion -ge [version]'7.3'

if ($isModernPassing) {
    Write-Output "Mode: $PSNativeCommandArgumentPassing"
}
else {
    Write-Output 'Legacy native argument behavior; mode preference not supported'
}
```

You can also inspect:

```powershell
Get-Variable -Name PSNativeCommandArgumentPassing `
    -ErrorAction SilentlyContinue
```

However, **seeing a variable with that name does not prove the engine supports the feature**: a user might have created a variable of the same name in an older version. **Version checking** is essential.

## 24. Test Changing Mode in a Narrow Scope

On PowerShell 7.3+:

```powershell
if ($PSVersionTable.PSVersion -lt [version]'7.3') {
    throw 'This experiment requires PowerShell 7.3 or newer'
}

$previousMode = $PSNativeCommandArgumentPassing

try {
    $PSNativeCommandArgumentPassing = 'Standard'

    # Call only verified native executables here.
    Write-Output "Testing mode: $PSNativeCommandArgumentPassing"
}
finally {
    $PSNativeCommandArgumentPassing = $previousMode
}
```

### Why Not Put It Straight Into `$PROFILE`?

Setting the preference session-wide changes how every tool is invoked, including tools depending on Windows compatibility fallback. A profile tweak can silently break unrelated installers, build scripts, or internal utilities.

Always **test inside a script block/isolated session** or save and restore the mode as shown. Keep experimental state from leaking into the rest of your terminal.

## 25. Lab: Reading Actual `argv` Instead of Guessing

To see the exact arguments a native process receives, use an **argv-observing program**. If Python 3 is installed and trusted on your machine:

```powershell
$python = (Get-Command python -ErrorAction Stop).Source

$probeArgs = @(
    'two words'
    ''
    'quote"inside'
    'C:\Folder With Spaces\'
    '-leading-dash'
)

& $python -c 'import sys; print(repr(sys.argv[1:]))' @probeArgs

$probeRc = $LASTEXITCODE
Write-Output "Probe exit: $probeRc"
```

This lab **only prints `argv`** without writing files. If the machine uses a Store alias/launcher or lacks Python, pick another suitable observer executable; **never install a new runtime solely to run a lab**.

### What to Verify

Under `Standard` in PowerShell 7.3+ calling a normal Python executable, expect five elements:

```text
1. "two words"
2. ""
3. "quote\"inside"
4. "C:\Folder With Spaces\"
5. "-leading-dash"
```

These are **illustrative values**, not verbatim Python `repr` output. Actual Python output formats strings per Python list representation. What matters is **element count and each element's content**.

Different output under Legacy or a non-direct Python launcher is a signal to analyze, not a reason to immediately stack extra quotes onto your data strings.

## 26. Lab: Comparing Modes Against One Executable

When PowerShell 7.3+ and a trusted Python executable are present:

```powershell
if ($PSVersionTable.PSVersion -lt [version]'7.3') {
    throw 'PowerShell 7.3+ required for this lab'
}

$python = (Get-Command python -ErrorAction Stop).Source
$probeArgs = @('a b', '', 'x"y', 'C:\A B\')
$oldMode = $PSNativeCommandArgumentPassing

try {
    foreach ($mode in 'Legacy', 'Standard', 'Windows') {
        $PSNativeCommandArgumentPassing = $mode
        Write-Output "Mode=$mode"

        & $python -c 'import sys; print(repr(sys.argv[1:]))' @probeArgs

        $rc = $LASTEXITCODE
        Write-Output "ExitCode=$rc"
    }
}
finally {
    $PSNativeCommandArgumentPassing = $oldMode
}
```

In `Windows` mode, if `python` resolves to a standard executable outside the fallback list, results match `Standard`, while `Legacy` may differ.

**Do not claim identical output across all Python launchers.** If `python` routes through a `.cmd` shim, alias/launcher, or version manager, that path can introduce **extra parsing layers**. Run `Get-Command -All python` and inspect `.Source`/`.CommandType` to confirm the actual executable.

## 27. Table of Cases You Must Test

When writing tests for native tool calls, never test only a single space-free parameter:

| Input Data | Expected Value | Bug Easily Missed |
| --- | --- | --- |
| `'hello'` | One argument `hello`. | Basic executable name lookup failures. |
| `'a b'` | One argument containing a space. | Split into two arguments. |
| `''` | One **empty** argument. | Silently dropped from list. |
| `'a"b'` | One argument with literal quote. | Quote dropped or extra quotes injected. |
| `'C:\A B\'` | Path with space and trailing backslash. | Broken quote/backslash escaping on Windows. |
| `'--flag=value'` | One option-value argument. | Incorrect splitting. |
| `'-starts-with-dash'` | Data beginning with `-`. | Target parser treats as an option. |
| `'x;y'` | One argument with `;`. | Re-parsed differently if routed through CMD/intermediate shell. |
| `'a&b'` | One argument with `&`. | Injection/re-parsing inside `.cmd` or `/c`. |
| `'Tệp có dấu'` | Unicode text. | Target encoding/normalization mismatch. |

**Security distinction:** `a&b` is data **when passed directly** as one argument to a proper native executable; however, if interpolated into command text for `cmd.exe /c`, `&` becomes shell syntax. Never conclude a CMD wrapper is safe from a direct-executable lab.

## 28. `Trace-Command`: Diagnose Before Guessing Escapes

PowerShell 7.3 added trace support for **native command parameter binding**. On supporting versions, you can observe:

```powershell
Trace-Command `
    -Name NativeCommandParameterBinder `
    -PSHost `
    -Expression {
        & $python -c 'import sys; print(repr(sys.argv[1:]))' @('a b', '')
    }
```

Trace output shows how the engine prepares arguments at the PowerShell layer. First verify the trace source exists in your running session:

```powershell
Get-TraceSource | Where-Object Name -Like '*Native*'
```

### Trace Limitations

- Internal trace format may change across versions.
- Does not replace **the target program printing/logging received argv**.
- May expose **secret arguments**. Never enable global tracing on commands passing tokens/passwords or expose trace output in public CI logs.
- Does not verify that the target application's own parser accepts business syntax.

A thorough debug workflow combines **trace + argv observer + exit code + version/target checks**.

## 29. `.cmd` and `.bat`: Involving the CMD Parser

On Windows, `.cmd`/`.bat` files run under **CMD** semantics rather than a simple Unix-like argv binary. PowerShell must interact with CMD's raw command-line handling, `%VAR%`, `&`, `|`, `^`, quotes, and special characters.

Harmless example:

```powershell
& $env:ComSpec '/d' '/c' 'echo demo'
```

This invokes `cmd.exe` (via `$env:ComSpec` on standard Windows) and CMD interprets the command string after `/c`.

### Why Never Pass Untrusted Text into `/c`?

```powershell
# Dangerous counterexample when $untrusted comes from a user:
# & $env:ComSpec '/c' "echo $untrusted"
```

If `$untrusted` contains CMD metacharacters, constructing a `/c` command string enables **command injection or unintended execution**. Never "fix" this by guessing string replacements for `&`.

**Preference:** Invoke the executable directly and pass values separately. When batch scripts are unavoidable, **restrict and validate inputs** strictly per batch contract, accept only trusted sources, and test exactly how CMD parses them.

## 30. PowerShell 7.3 `Standard` Does Not Eliminate CMD Injection

A common misconception:

> "If I set `$PSNativeCommandArgumentPassing = 'Standard'`, input into `.cmd` becomes as safe as pure argv."

This is **false**. `Standard` adjusts how PowerShell passes arguments to the target. Once the target or wrapper forwards data through the **CMD parser**, CMD metacharacters and expansions still apply.

Likewise, when calling:

```powershell
& $env:ComSpec '/c' $commandText
```

`$commandText` **is interpreted by CMD as commands**, not as a data-only argument.

Better options:

- Call the underlying `.exe` directly instead of its batch wrapper, if one exists.
- Use APIs or PowerShell cmdlets instead of building command text.
- Pass data via files or stdin under a strict contract rather than embedding it in CMD command lines.
- If CMD is required, strictly separate **fixed code** from **data** and test on the exact Windows/CMD build.

## 31. `--%`: Windows-Only Stop-Parsing Token

PowerShell supports the stop-parsing token:

```powershell
--%
```

when calling **native commands on Windows**. Example in a Windows utility context:

```powershell
icacls X:\Example --% /grant Example\User:(CI)(OI)F
```

This is a **syntax example only**; `icacls /grant` **modifies ACL permissions** and must never be run on real directories without proper scope and authorization.

After `--%`, PowerShell stops most token interpretation such as PowerShell expressions. That helps with characters like `(` and `)` that otherwise carry PowerShell syntax meaning.

### `--%` Is Not a General Solution

- Documented for **native commands on Windows**.
- Applies only through the end of the line or pipeline boundary per documented semantics.
- Prevents normal PowerShell variable expansion and command substitution after the token.
- Still performs Windows-style `%NAME%` environment expansion.
- Does not standardize how native programs parse arguments.
- Does not bypass **CMD's parser** downstream when the target is `cmd.exe`.

## 32. `%NAME%` After `--%` and Exceptions

When calling:

```powershell
& $exe --% %USERPROFILE%\Documents
```

PowerShell can replace `%USERPROFILE%` with its Windows environment value. This is a crucial exception to the idea that "everything after `--%` is always literal."

Per documentation:

- `%NAME%` is recognized and expanded if the variable exists.
- Undefined `%NAME%` tokens may remain unchanged.
- Do not use `%%` out of CMD batch habit expecting it to escape `%`.
- `$PowerShellVariable` cannot be interpolated normally after `--%`.
- Do not expect `>` to act as PowerShell redirection inside the stop-parsed portion.

**Conclusion:** `--%` is unsuitable as an API for arbitrary user-supplied data, especially when data contains `%`, quotes, or target-specific command syntax.

## 33. `--` Differs from `--%`

Two easily confused tokens:

| Token | Mechanism | Effect on Native Commands |
| --- | --- | --- |
| `--` | PowerShell end-of-parameters token, also a common CLI convention across native tools. | When calling a native executable, `--` is **passed as an argument**; the target app decides its meaning. |
| `--%` | PowerShell's Windows stop-parsing token. | Alters how PowerShell parses the trailing tokens, with its own restrictions. |

Example:

```powershell
& $exe '--' '-filename'
```

passes `--` and `-filename` to the target program. If the executable supports end-of-options, `-filename` is handled as data.

Do not write:

```powershell
& $exe '--%' '-filename'
```

assuming `--%` is always passed as a literal argument on Windows: **when used as an unquoted PowerShell token**, it switches parser mode; quoting also affects token recognition.

## 34. PowerShell Is Not Bash: Do Not Copy Escaping

Common Bash habits:

```bash
cmd --name="Mai Nguyen"
cmd --path="$HOME/a b"
```

and PowerShell:

```powershell
& $exe '--name=Mai Nguyen'
& $exe '--path' (Join-Path $HOME 'a b')
```

can achieve the same goal, yet shell parsing differs completely.

Specifically:

- Bash uses `\` for escaping outside quotes; PowerShell uses backtick for syntactic escapes.
- Bash single/double quotes follow different expansion rules.
- Unquoted Bash expansion triggers word splitting and pathname expansion; PowerShell uses a different token/argument model.
- PowerShell has version-dependent native argument modes; Bash has no equivalent preference variable.
- On Windows, CMD introduces yet another parser layer.

**Study rule:** Consult native argument passing docs for your **PowerShell version** instead of mechanically porting a Bash command by sprinkling backticks.

## 35. `Start-Process` Is a Different Launch API from Direct Invocation

PowerShell provides:

```powershell
Start-Process -FilePath $exe
```

useful when you need to:

- Launch a process more independently of the current statement.
- Specify a working directory.
- Wait for completion via `-Wait`.
- Retrieve the process object via `-PassThru`.
- Redirect standard streams via dedicated parameters.
- Configure environment/startup options supported by your PowerShell version.

However, **passing arguments via `Start-Process -ArgumentList` is not identical to direct splatting with `&`**.

If you only need to invoke a CLI synchronously, read stdout, and check exit status, **prefer direct invocation** for clearer boundaries and fewer translation layers.

## 36. Pitfall: `Start-Process -ArgumentList` Takes `string[]` Yet Joins Them

Per Microsoft Learn, `Start-Process -ArgumentList` accepts `string[]`, yet the cmdlet **joins elements into one string** separated by spaces.

Example:

```powershell
Start-Process -FilePath $exe -ArgumentList @(
    '--input'
    'C:\My Files\data.csv'
)
```

A reader might assume these always stay two intact arguments. **Never assume that**: if joined without embedded quotes, paths with spaces can be misread by the target program.

Microsoft Learn recommends considering **a single `-ArgumentList` string containing all required quoting** when using this cmdlet.

### Implications

- An array passed to `Start-Process -ArgumentList` **does not guarantee** each element becomes a separate argv like `ProcessStartInfo.ArgumentList`.
- Empty arguments and embedded quotes need dedicated testing.
- Never use `Start-Process` as an automatic fix for native quoting problems.
- `Start-Process` remains valuable for process lifecycle/object control; just never mistake its argument semantics.

## 37. When You Actually Need `Start-Process`, How Do You Get the Exit Code?

On supporting platforms and executables:

```powershell
$process = Start-Process `
    -FilePath $exe `
    -ArgumentList '--version' `
    -Wait `
    -PassThru

$rc = $process.ExitCode
Write-Output "ExitCode=$rc"
```

This illustrates a single simple argument. **`$LASTEXITCODE` is not the default way to get the exit code of a process launched with `Start-Process`**; read `.ExitCode` on the returned process object after waiting.

### About `-Wait`

`-Wait` waits on the launched process per cmdlet/OS semantics and may behave differently if the process spawns detached children. When a workload must manage entire process trees, timeouts, and cancellation, implement explicit lifecycle management.

Never rely on `Start-Process -Wait` in place of proper timeouts or resource monitoring.

## 38. `ProcessStartInfo.ArgumentList` and .NET Versions

Modern .NET provides:

```text
System.Diagnostics.ProcessStartInfo.ArgumentList
```

which builds an argument list as **individual values**, reducing the need to assemble raw command-line strings. It differs from the string `Arguments` property.

This fits well when **building a .NET program** or wrapper with strict process-creation requirements.

### Caution on Windows PowerShell 5.1

Windows PowerShell 5.1 runs on .NET Framework; not all modern .NET APIs exist there. When PowerShell code must support 5.1, check runtime API availability before calling `ProcessStartInfo.ArgumentList`.

Likewise, `Start-Process -ArgumentList` **does not automatically turn into** a discrete argv-list API merely because you run PowerShell 7.

## 39. When Should You Use Direct Invocation?

Prefer:

```powershell
$program = 'git'
$nativeArgs = @('--version')

& $program @nativeArgs
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    throw "git exited with $rc"
}
```

when you need to:

- Run a native command synchronously.
- Receive output in the PowerShell pipeline.
- Inspect exit status immediately.
- Pass arguments with clear boundaries.
- Run in terminals or CI with known dependencies.

Pick `Start-Process` or dedicated process APIs when you need separate lifecycles, file-based stream redirection, window/credential/process settings, or asynchronous control. No single tool is optimal for every case.

## 40. Never Use `Invoke-Expression` to "Preserve Quotes"

Counterexample:

```powershell
# Do not run with untrusted data:
# $line = "git -C `"$userPath`" status"
# Invoke-Expression $line
```

`Invoke-Expression` tells PowerShell to **parse and execute code from a string**. If `$userPath` contains syntactic characters or is improperly concatenated, its contents can execute unintended commands.

Replace with:

```powershell
$git = (Get-Command git -ErrorAction Stop).Source
& $git '-C' $userPath 'status'
```

In PowerShell 7.3+ with a proper direct executable, this cleanly passes `$userPath` as data.

**Security rule:** Never turn data into source code. `& $exe @args` expresses "call the selected command with these values," completely unlike `Invoke-Expression "$exe $args"`.

## 41. Executable Names and Command Precedence

A short name like:

```powershell
git
```

is resolved via PowerShell's command lookup rules, which involve functions, aliases, scripts, and executables. Therefore, in automation that must guarantee which binary runs, inspect:

```powershell
Get-Command -All git
```

and, where appropriate:

```powershell
$gitExe = (Get-Command git -CommandType Application -ErrorAction Stop).Source
& $gitExe --version
```

### Never Assume `.cmd` and `.exe` Are Equivalent

A tool might install both `tool.cmd` and `tool.exe`. Bare-name calls can resolve to different wrappers depending on `PATH`, `PATHEXT`, and PowerShell version. On Windows, `Windows` mode falls back to Legacy for `.cmd`, yet does not fall back identically for a same-named `.exe` outside the fallback list.

That makes **resolved executable path and type** part of your compatibility test matrix.

## 42. Where Are File Arguments with `*`, `?`, or `[` Processed?

With cmdlets:

```powershell
Get-ChildItem -Path '*.log'
```

the PowerShell provider can expand wildcards.

When calling a native command:

```powershell
& $exe '*.log'
```

the `*` is passed as data under PowerShell's native invocation rules; **the target program** may expand globs itself, or treat it literally. Never equate this with Bash's default pathname expansion.

If a CLI expects a literal filename:

```powershell
$path = 'C:\Data\[draft].txt'
& $exe '--input' $path
```

check that CLI's own parser. Never pass PowerShell's `-LiteralPath` parameter to a native command unless the executable **actually defines** an option of that name.

## 43. Native Programs Can Have Very Different Option Conventions

One tool might use:

```text
tool --output=FILE
```

another uses:

```text
tool /Out:FILE
```

or:

```text
tool -o FILE
```

PowerShell does not normalize those contracts. For example:

```powershell
$nativeArgs = @('--output', 'C:\Reports\result.csv')
```

is only valid if the native application expects **two arguments**.

For single combined option-value flags:

```powershell
$nativeArgs = @("--output=$outputFile")
```

PowerShell constructs **one value**. Controlled string interpolation is fine here, provided arbitrary user input cannot alter the target's option semantics.

### Arguments Starting with `-`

If the target program supports end-of-options, passing `--` protects filenames like `-draft.txt`. If unsupported, consult the tool's documentation.

## 44. Exit Codes: `$LASTEXITCODE` Differs from `$?`

After a native executable:

```powershell
& $exe '--check'
$rc = $LASTEXITCODE
```

`$LASTEXITCODE` is the **numeric exit code** of the native command per PowerShell rules; `$?` reflects **Boolean success/failure** of the most recent command/statement.

Safe Windows example:

```powershell
& $env:ComSpec '/d' '/c' 'exit 7'
$rc = $LASTEXITCODE

Write-Output "Native status: $rc"
exit $rc
```

The script exits with `7` when `cmd.exe` and PowerShell run normally.

### Capture the Code Immediately After the Command

If you run another native executable afterward, `$LASTEXITCODE` gets overwritten. Do not wait until the end of the script to read it. Run:

```powershell
$rc = $LASTEXITCODE
```

**immediately after** the invocation you want to check—before cleanup, logging, or other commands muddle status.

## 45. `$ErrorActionPreference` Does Not Handle All Native Exit Codes the Old Way

In many PowerShell scripts, authors write:

```powershell
$ErrorActionPreference = 'Stop'
```

assuming any executable returning nonzero will **throw a terminating exception** like a cmdlet. That **is not a universal contract across all PowerShell versions**.

Modern PowerShell also provides the preference:

```powershell
$PSNativeCommandUseErrorActionPreference
```

When supported and enabled, a native command returning nonzero can emit an error governed by `$ErrorActionPreference`. However:

- Older versions lack this feature/behavior.
- Some native executables use nonzero codes for **informational status** rather than fatal errors.
- Always consult the tool's docs to classify exit codes.
- `try/catch` is not a universal replacement for checking `$LASTEXITCODE` in every project.

For portable wrappers, inspect `$LASTEXITCODE` **explicitly**, then decide whether to throw or return a specific code.

## 46. Nonzero Does Not Always Mean "Failure"

Some tools define custom exit-code tables. For instance, `robocopy` on Windows uses several nonzero codes to report completed copies or differences; they must not all be lumped into a single failure bucket.

Therefore:

```powershell
& $exe @nativeArgs
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    throw "Nonzero exit: $rc"
}
```

is a **simple policy**, not a universal rule.

A production script should:

1. Read the target executable's exit-code contract.
2. Classify success, warning, retryable, and permanent failures.
3. Log the original numeric status appropriately.
4. Return a proper CI status or normalized exit code.
5. Never let cleanup or `Write-Output` overwrite job status.

## 47. Native Stderr Does Not Automatically Mean Nonzero Exit Code

A tool can print warnings to stderr yet exit `0`. Another can return nonzero without printing anything.

PowerShell has **multiple output streams**, while native processes use stdout/stderr. Redirection and how PowerShell surfaces native stderr in the error stream vary by version and context.

Therefore:

- Check the exit code for process outcome.
- Use stderr/stdout for diagnostics, rather than equating "red error text appeared" with failure.
- When suppressing output, never pipe errors into `Out-Null` and skip checking exit codes.
- Never log secrets merely because verbose or trace is enabled.
- Test under actual CI execution conditions, not only your interactive terminal.

## 48. Passing Arguments Differs from Passing Data via Stdin

Two independent channels:

```powershell
& $exe '--query' $query
```

passes `$query` as an **argument**.

Whereas:

```powershell
$query | & $exe '--read-stdin'
```

sends text through the PowerShell pipeline to **the native process's stdin** (assuming the app supports that flag).

### When Data Is Large or Arbitrary

Long JSON payloads, multi-line text, or strings with shell metacharacters are better passed via:

- Safely managed input files.
- Stdin with explicit protocol and encoding.
- Pipe/process APIs with defined contracts.

Never cram huge payloads into a command-line argument when the program officially supports files or stdin. Besides quoting issues, OS/APIs enforce **command-line length limits**.

## 49. Encoding Issues Cannot Be Fixed with Quote Escaping

A Unicode string can be an **argument** or **stdin data**. Both paths use different encoding mechanisms.

Example:

```powershell
$value = 'Tiếng Việt'
& $exe '--name' $value
```

and:

```powershell
'Tiếng Việt' | & $exe '--read-stdin'
```

can behave differently when converting text to bytes, especially if the native program uses legacy codepages/encodings on Windows.

PowerShell uses:

```powershell
$OutputEncoding
```

to govern text encoding when PowerShell **sends data into native applications' stdin** per applicable rules. It is **not** a switch for fixing argument-quoting bugs.

**Never alter session-wide encoding** to fix an argument split on whitespace. First determine whether the bug sits in parser/argv handling or stdin/stdout encoding.

## 50. PowerShell 7.4: Preserving Byte Streams in Certain Pipelines

PowerShell 7.4 improved **byte-stream preservation** when redirecting native command stdout to a file or piping from one native command to another in documented scenarios.

Conceptual example:

```powershell
& $nativeProducer | & $nativeConsumer
```

differs from:

```powershell
& $nativeProducer | ForEach-Object { $_ }
```

where a PowerShell cmdlet processes output as objects/text in the middle.

### Do Not Conflate with Argument Passing

- `$PSNativeCommandArgumentPassing` governs **argv and process launch**.
- `$OutputEncoding` governs **text sent to native stdin**.
- Byte-preserving pipelines govern **stdout/pipe data**.
- `$LASTEXITCODE` governs **exit codes**.

A change in one mechanism does not imply the others changed too. When transferring binary payloads, verify the PowerShell version and ensure no text-processing cmdlet sits in the pipeline.

## 51. A Simple PowerShell Wrapper Checking Exit Status

When a native executable is clearly resolved and not a CMD wrapper:

```powershell
function Invoke-NativeChecked {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $FilePath,

        [string[]] $ArgumentValues = @()
    )

    $command = Get-Command -Name $FilePath -ErrorAction Stop

    if ($command.CommandType -ne 'Application') {
        throw "Not a native application: $FilePath"
    }

    & $command.Source @ArgumentValues
    $rc = $LASTEXITCODE

    if ($rc -ne 0) {
        throw "Native command exited with code $rc"
    }
}
```

Example:

```powershell
Invoke-NativeChecked `
    -FilePath 'git' `
    -ArgumentValues @('--version')
```

### Contract and Limitations

- This is a **basic** helper: it treats every nonzero code as an error, unsuitable for tools with non-failure nonzero codes.
- `Get-Command` resolves via `PATH`; production code should verify **the exact executable** and trusted source.
- Do not blindly apply to `.cmd`/`.bat` files because they involve CMD parsing even though PowerShell classifies them as `Application`.
- Failures where the **process cannot even start** may throw an exception before updating `$LASTEXITCODE`; callers need `try/catch` to normalize those errors.
- The wrapper still inherits the PowerShell version's native argument passing behavior.
- For large outputs, PowerShell pipeline capture can consume substantial memory; use file/stream redirection per contract.

## 52. Wrapper with Version Branching

A helper can **guard** requirements for preserving quotes and empty strings before running:

```powershell
function Assert-NativeArgumentSupport {
    param(
        [switch] $RequireModernPassing
    )

    if (
        $RequireModernPassing -and
        $PSVersionTable.PSVersion -lt [version]'7.3'
    ) {
        throw 'This invocation requires PowerShell 7.3+'
    }
}

Assert-NativeArgumentSupport -RequireModernPassing
```

However, never assume a version check guarantees `.cmd` files receive argv safely: in `Windows` mode with fallback targets, **Legacy semantics still apply**.

For tools with strict contracts:

1. Check PowerShell version.
2. Check platform.
3. Verify the exact resolved executable.
4. Verify the active mode.
5. Test target argv delivery.
6. Only then run the actual workload.

## 53. CI/CD: Log Versions and Targets Explicitly

In automated workflows, log these details in **secret-free logs**:

```powershell
Write-Output "PowerShell=$($PSVersionTable.PSVersion)"
Write-Output "Edition=$($PSVersionTable.PSEdition)"

if ($PSVersionTable.PSVersion -ge [version]'7.3') {
    Write-Output "NativePassing=$PSNativeCommandArgumentPassing"
}
```

You can log the **resolved executable path** when non-sensitive, e.g., via `Get-Command -CommandType Application`. Additionally:

- Pin and log the native program version.
- Record OS/architecture per policy.
- Keep argument values separate from secrets.
- Use side-effect-free tests when validating quoting.
- Check `$LASTEXITCODE` at the exact point of call.
- Never let a trailing `Write-Host` turn a failed step into a "green pipeline."

### Never Rely on Personal Profiles

A developer might set `Standard` mode in `$PROFILE`, while CI runs `pwsh -NoProfile`. Scripts must enforce critical preconditions explicitly and test on the real engine.

## 54. Compatibility Matrix to Run Before Upgrading

| Environment | Cases to Test | Expected |
| --- | --- | --- |
| Windows PowerShell 5.1 | Spaces, quotes, empty arguments. | Understand Legacy limits; test workarounds if mandatory. |
| PowerShell 7.2 | Calling `.exe` and legacy scripts. | Do not assume 7.3 modes exist. |
| PowerShell 7.3+ Windows mode | Standard `.exe`. | Typically follows Standard semantics. |
| PowerShell 7.3+ Windows mode | `.cmd`, `.bat`, `cmd.exe`. | Verify Legacy fallback path and CMD parser. |
| PowerShell 7.3+ Standard mode | Embedded quotes, empty arguments. | Verify exact values received by target. |
| PowerShell 7.3+ Legacy mode | Legacy workarounds. | Confirm parity with previously tested targets. |
| PowerShell on Linux/macOS | Native Unix binaries. | Test argv and paths with spaces/Unicode. |
| `Start-Process` | `-ArgumentList` with spaced paths. | Ensure proper raw string/quoting; never assume array equals argv. |
| Profile-free CI | Default mode, `PATH`, executable. | Script has zero dependence on personal terminals. |
| Stdin-reading programs | UTF-8/binary/pipeline. | Matches data contract, distinct from argv. |

Every row can use an **argv observer** to measure real values before touching production tools. No destructive commands are required to test.

## 55. Common Errors

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Spaced path gets split. | Concatenated strings parsed by extra layer. | Use `& $exe @args` and verify argv. |
| `''` disappears. | Legacy passing. | Check version/mode; test Standard where supported. |
| Literal double quote gets dropped. | PowerShell/Legacy passing or target parser. | Separate syntax quotes from data quotes; use observer. |
| Trailing `\` breaks quoting. | Manually joined raw Windows command line. | Pass separate values; avoid string joining. |
| `.exe` works, `.cmd` fails. | `Windows` fallback and CMD parsing. | Check executable type; do not force one rule. |
| Setting Standard still leaves batch unsafe. | CMD still parses metacharacters. | Never pass untrusted data through `/c`/batch. |
| `$PSNativeCommandArgumentPassing` has no effect on 5.1. | Engine lacks feature. | Version-gate; do not create a "dummy" preference. |
| `Start-Process -ArgumentList @('a b','c')` splits wrong. | Cmdlet joins array into one string. | Quote explicitly for `Start-Process`, or call directly. |
| `$LASTEXITCODE` does not match `Start-Process`. | Wrong status channel. | Use `-Wait -PassThru` and read `.ExitCode`. |
| `--%` fails to expand `$name`. | PowerShell stop-parsing. | Use `&` and separate argument values instead of `--%` for dynamic data. |
| `%PATH%` after `--%` still expands. | Windows environment expansion exception. | Avoid `--%` for data containing `%...%`. |
| `--` does not stop PowerShell parsing. | Passed as a value to native command. | Do not confuse with `--%`. |
| `Invoke-Expression` runs unintended commands. | Turned data into PowerShell code. | Never eval; pass separate argv. |
| Wrong executable invoked. | `PATH`/alias/function/`PATHEXT`. | Run `Get-Command -All`, check `Source`/`CommandType`. |
| Console garbles Unicode. | Encoding in stdout/stdin or target runtime. | Separate byte streams from argv parsing. |
| Script prints stderr yet exits 0. | Program warnings or custom status policy. | Rely on exit-code contract, not log color. |
| `try/catch` misses native nonzero exit. | No terminating error per mode/version. | Save `$LASTEXITCODE` and classify explicitly. |
| Passing long JSON via CLI fails. | Command-line length or quoting limits. | Use file/stdin per contract. |
| Passes on laptop, fails in CI. | Different PS version/mode/OS/target path. | Pin versions and test across matrix. |

## 56. Self-Check Exercises

### Exercise 1 — Native or Cmdlet?

**Question:** Do `Get-ChildItem` and `git.exe` receive arguments through the same binder?

**Answer:** No. `Get-ChildItem` is a cmdlet using PowerShell parameter binding; `git.exe` is a native executable spawned by PowerShell that parses its own arguments.

### Exercise 2 — Spaces

**Question:** Given `$path = 'C:\Work Files\a.txt'`, which call passes a single path argument?

**Answer:**

```powershell
& $exe '--input' $path
```

You do not need to embed `"` characters inside `$path` merely to preserve spaces.

### Exercise 3 — `&`

**Question:** Why does `& $exe --version` differ from `& "$exe --version"`?

**Answer:** The first invokes executable `$exe` with one argument; the second searches for a command whose name is **the entire combined string**, without splitting it into command name and options.

### Exercise 4 — Splatting

**Question:** How many arguments does `@('--name','Mai Nguyen')` represent?

**Answer:** Two. When invoking `& $exe @args`, array boundaries let PowerShell pass separate values (still subject to the engine's native passing mode).

### Exercise 5 — Empty String

**Question:** How does `['--label','']` differ from `['--label']`?

**Answer:** The first adds **one empty argument**, whereas the second omits the value. Legacy passing can drop the empty argument.

### Exercise 6 — Literal Quotes in Data

**Question:** Does `'a"b'` in PowerShell contain an actual quote character?

**Answer:** Yes. The outer single quotes delimit the string, while the middle `"` is literal data.

### Exercise 7 — Version

**Question:** Starting in which version does `$PSNativeCommandArgumentPassing` control the documented new modes?

**Answer:** PowerShell **7.3**.

### Exercise 8 — Default Modes

**Question:** What are the modern default native argument passing modes on Windows and Linux/macOS?

**Answer:** `Windows` on Windows and `Standard` on non-Windows platforms (for 7.3+ engines per documentation).

### Exercise 9 — Three Modes

**Question:** Which mode emulates historical behavior?

**Answer:** `Legacy`.

### Exercise 10 — `Windows` Mode

**Question:** Does `Windows` mode force every `.exe` to use `Legacy`?

**Answer:** No. It uses the modern mechanism by default and falls back only for recognized targets such as `.cmd`/`.bat` and specific Windows executables.

### Exercise 11 — Batch Injection

**Question:** Why does `Standard` not eliminate risk when concatenating user input into `cmd.exe /c`?

**Answer:** Because CMD still **parses command text** and metacharacters under its own rules; `Standard` only controls how PowerShell passes arguments to the child process.

### Exercise 12 — `--%`

**Question:** Does `--%` interpolate `$PowerShellVariable` like a double-quoted string?

**Answer:** No. It halts PowerShell parsing for the remainder per its rules, with the exception of Windows `%ENVVAR%` expansion.

### Exercise 13 — `--`

**Question:** In a native call, does PowerShell forward `--` unchanged as an argument?

**Answer:** Yes. The target program decides whether it signifies end-of-options.

### Exercise 14 — `Start-Process`

**Question:** Why does `-ArgumentList @('--input','C:\My Files\a.csv')` not guarantee two intact argv tokens?

**Answer:** `Start-Process` joins the array into a space-delimited string; quote per target/API requirements or use direct invocation where appropriate.

### Exercise 15 — `Start-Process` Exit Code

**Question:** How do you obtain the exit status of a process launched via `Start-Process`?

**Answer:** Typically pass `-Wait -PassThru` and read `.ExitCode`, rather than relying on `$LASTEXITCODE` as in direct calls.

### Exercise 16 — Native Exit Code

**Question:** Right after `& $exe ...`, what variable should you save immediately?

**Answer:**

```powershell
$rc = $LASTEXITCODE
```

to preserve the native command's numeric status.

### Exercise 17 — STDERR

**Question:** A tool prints a warning to stderr yet exits `0`. Did the job definitely fail?

**Answer:** No. Always check the program's exit-code contract rather than relying solely on stderr or colored output.

### Exercise 18 — `$OutputEncoding`

**Question:** Is `$OutputEncoding` meant to fix native arguments splitting on spaces?

**Answer:** No. It governs text encoding sent to native stdin, not argv boundaries.

### Exercise 19 — Investigation

**Question:** What are three minimum facts to record when a bug reproduces only in CI?

**Answer:** PowerShell version, native argument passing mode (if supported), and the resolved target executable/type. Adding OS and an argv observer confirms exact behavior.

### Exercise 20 — Security

**Question:** Why is `Invoke-Expression "$exe $userInput"` more dangerous than `& $exe $userInput` on untrusted input?

**Answer:** `Invoke-Expression` parses and executes the string as **PowerShell code**, whereas direct invocation selects the executable and passes data as arguments. Still, if the target is CMD/batch with its own parser, input must remain strictly controlled.

## 57. Checklist Before Going to Production

- [ ] Have I verified whether the command is a cmdlet, function, `.ps1`, `.exe`, or `.cmd`/`.bat`?
- [ ] Have I checked the real PowerShell version using `$PSVersionTable.PSVersion`?
- [ ] On 7.3+ engines, have I verified the active `$PSNativeCommandArgumentPassing`?
- [ ] In `Windows` mode, have I checked whether the target is in the Legacy fallback group?
- [ ] Have I resolved command lookup and verified the exact executable selected?
- [ ] Are spaced executable paths invoked cleanly with `&`?
- [ ] Are argument values kept separate, preferring `@nativeArgs` over `-join ' '`?
- [ ] Have I distinguished empty arguments from missing arguments?
- [ ] Have I tested embedded quotes and trailing backslashes in paths?
- [ ] Are Unicode or special characters in filenames/inputs handled?
- [ ] Do option syntaxes match the **executable's** contract?
- [ ] Have I avoided confusing an application's `--` with PowerShell's `--%`?
- [ ] Have I avoided `--%` for passing dynamic PowerShell variables?
- [ ] Have I kept untrusted input out of `cmd.exe /c` and `.bat` files unless strictly contracted?
- [ ] Have I avoided `Invoke-Expression` as a quoting workaround?
- [ ] If using `Start-Process`, do I account for `ArgumentList` joining into a string?
- [ ] If using `Start-Process`, do I capture `.ExitCode` via the process object?
- [ ] On direct invocations, do I save `$LASTEXITCODE` **immediately after** the command?
- [ ] Are nonzero codes classified per the tool's contract rather than treating every code as an absolute error?
- [ ] Have I separated argv issues from stdin/stdout encoding issues?
- [ ] Do traces and logs avoid exposing tokens, passwords, or secret arguments?
- [ ] Have I tested on Windows PowerShell 5.1 if that version is supported?
- [ ] Have I tested `.exe` and `.cmd` separately when both ship together?
- [ ] Have I tested PowerShell 7.3+ `Standard`/`Windows` on the target OS?
- [ ] Is CI independent of preferences set in personal profiles?
- [ ] Do I have an argv observer or integration test proving what the target receives?

## 58. Official References

The following sources document version-specific changes. For production systems, read **the documentation matching your deployed PowerShell version**:

1. [Microsoft Learn — `about_Parsing`: Passing arguments to native commands, stop-parsing token, and PowerShell 7.3](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing).
2. [Microsoft Learn — `about_Preference_Variables`: `$PSNativeCommandArgumentPassing` and `$PSNativeCommandUseErrorActionPreference`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables).
3. [Microsoft Learn — `Start-Process`: semantics of `-ArgumentList` and `-Wait -PassThru`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process).
4. [Microsoft Learn — `about_Special_Characters`: `--` and `--%`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_special_characters).
5. [Microsoft Learn — `about_Automatic_Variables`: `$LASTEXITCODE` and `$?`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables).
6. [Microsoft Learn — `Trace-Command`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/trace-command).
7. [Microsoft Learn — `about_Redirection`: binary/native stream behavior by version](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection).

**Documentation limits:** Executable names in `Windows` fallback and details of native error/stream handling can vary across releases; never assume all semantics of PowerShell 7.6 match 7.3 or Windows PowerShell 5.1 identically.

## 59. Summary

**Passing native arguments from PowerShell crosses two critical boundaries: PowerShell's parser and the command-line/argv mechanism to the target program.** Therefore, the safest and clearest pattern for standard executables is verifying the target file, holding each argument as **a separate value**, and invoking via `& $exe @nativeArgs`. Never concatenate an entire command into a string or use `Invoke-Expression` to "fix" quotes.

Starting in PowerShell **7.3**, `$PSNativeCommandArgumentPassing` selects `Legacy`, `Standard`, or `Windows`—defaulting to `Windows` on Windows and `Standard` on Unix-like systems. `Windows` includes a **Legacy fallback** for specific programs and extensions such as `.cmd`/`.bat`, so identical code can behave differently between an `.exe` and a batch file. `--%` is a Windows-specific stop-parsing token, distinct from `--` passed as an argument to native apps; `Start-Process -ArgumentList` also uses **string-joining** semantics distinct from direct invocation's argv array.

Finally, **measure actual received argv**, record PowerShell version/mode/target, capture `$LASTEXITCODE` immediately after commands, and separate argument-passing bugs from encoding or CLI-contract bugs. For CI/CD or supporting Windows PowerShell 5.1, a test matrix across **PowerShell version, OS, and target executable** is far more reliable than any manual quoting trick.
