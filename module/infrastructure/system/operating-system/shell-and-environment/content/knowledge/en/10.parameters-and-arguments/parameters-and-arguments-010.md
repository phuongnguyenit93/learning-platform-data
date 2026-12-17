# PowerShell Version Differences When Calling Native Programs

## 1. Context: Same Syntax, Different `argv` Possible

A PowerShell script works well on PowerShell 7.4 yet fails when run with Windows PowerShell 5.1. The command author wants to pass three values: a name containing a space, an empty string, and a label with an embedded double quote:

~~~powershell
$tool = 'C:\Tools\demo.exe'
$arguments = @('--name', 'Lan Anh', '--optional', '', '--label', 'a"b')
& $tool @arguments
~~~

At the PowerShell layer, the array contains **six values** with clear boundaries. However, when PowerShell invokes a **native program** (a standalone executable), it must translate those values into the operating system's process-launch mechanism. How that translation works changed across PowerShell versions, especially for **empty arguments** and **double quotes inside data**.

Within the **Parameters and Arguments** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this topic helps you control how the shell passes parameters, distinguish quoting from `argv`, locate the right program on `PATH`, handle I/O streams and exit codes, and thereby write safe, verifiable Bash/PowerShell scripts.

After this lesson, you will be able to:

- Distinguish Windows PowerShell 5.1 from PowerShell 7.0–7.2 and PowerShell 7.3+ regarding native program invocation mechanisms.
- Understand the role of <code>$PSNativeCommandArgumentPassing</code> along with its three modes <code>Legacy</code>, <code>Standard</code>, and <code>Windows</code>.
- Identify the exact processing order: PowerShell parses syntax, builds values, passes to the native process, and then the target program receives arguments.
- Test tricky cases: empty strings, spaces, embedded quotes, Windows paths, and CMD/batch wrappers.
- Use the call operator <code>&amp;</code>, arrays, and splatting instead of concatenating command strings.
- Capture native exit codes accurately so CI or parent scripts receive reliable results.

## 2. How Do Native Programs Differ from Cmdlets?

In PowerShell, commands can belong to several categories:

| Command Type | Example | How Parameters Are Processed |
| --- | --- | --- |
| **Cmdlet** | <code>Get-ChildItem -LiteralPath ...</code> | PowerShell binds parameters by name, position, and data type |
| **Function** | Function with a <code>param(...)</code> block | PowerShell binds values to the function's parameters |
| **PowerShell script** | <code>&amp; ./build.ps1 -Mode Release</code> | PowerShell processes the script and parameters under PowerShell semantics |
| **Native application** | <code>git.exe</code>, <code>python.exe</code>, <code>git</code> on Unix | PowerShell must spawn an external process and pass arguments across the OS boundary |
| **CMD/batch wrapper** | <code>tool.cmd</code>, <code>build.bat</code> | May pass through the <code>cmd.exe</code> mechanism and batch parser |

Example calling a cmdlet:

~~~powershell
Get-ChildItem -LiteralPath './data[backup].txt'
~~~

Example calling a native program (assuming Git is installed):

~~~powershell
git --version
$code = $LASTEXITCODE
Write-Output "ExitCode=$code"
~~~

For a cmdlet, `-LiteralPath` is recognized and bound by PowerShell as a meaningful parameter. For Git, `--version` is an **argument passed to the Git program**, and Git itself decides how to interpret it.

Do not assume that how cmdlets handle quotes, empty arguments, and errors applies identically to native applications.

### 2.1. Four Layers in a Native Invocation

~~~mermaid
flowchart TD
    A["PowerShell command text"] --> B["PowerShell parser and expansions"]
    B --> C["Argument values"]
    C --> D["Version-specific native argument passing"]
    D --> E{"Operating System"}
    E -->|Windows| F["Command-line string and target program parser"]
    E -->|Linux/macOS| G["argv via Unix process creation mechanism"]
    F --> H["Program receives actual arguments"]
    G --> H
~~~

On Unix, standard process creation passes an `argv` array. On Windows, the common process-creation API takes a **command-line string**, after which the target runtime or application parses that string into `argv`. Because Windows programs are not forced to use a single parser, the same command-line string can be interpreted differently by different programs.

Therefore, **reading the command from the caller's side is not enough**. The surest way is to observe the **count and values of arguments on the target program's side**.

## 3. Identifying the Exact Running Version

On Windows, both Windows PowerShell 5.1 and PowerShell 7.x may be installed side by side:

| Aspect | Windows PowerShell 5.1 | PowerShell 7.x |
| --- | --- | --- |
| Typical launch command | <code>powershell.exe</code> | <code>pwsh.exe</code> on Windows; <code>pwsh</code> on Unix |
| Typical edition | <code>Desktop</code> | <code>Core</code> |
| Common environment | Legacy Windows systems and compatibility tasks | Windows, Linux, macOS |
| New native argument passing from 7.3 | Not supported as a default feature | Supported in 7.3 and later |

Check right inside the failing session:

~~~powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$PSHOME
~~~

Some PowerShell versions also provide OS details via <code>$PSVersionTable.OS</code>. Do not infer the version solely from the prompt or terminal name: Windows Terminal is merely a terminal application and can host multiple shells.

Locate actual executables present on `PATH`:

~~~powershell
Get-Command powershell.exe -ErrorAction SilentlyContinue
Get-Command pwsh -ErrorAction SilentlyContinue
Get-Command git -CommandType Application -All -ErrorAction SilentlyContinue
~~~

If Git or PowerShell 7 is not installed, those checks may return no matching candidates. That is normal status, not proof that the software automatically falls back to another version.

## 4. Map of Differences by PowerShell Version

| Version | Mechanism to Note | Empty Arguments and Embedded Quotes |
| --- | --- | --- |
| **Windows PowerShell 5.1** | **Legacy** | May not be preserved accurately when passed to native processes |
| **PowerShell 6.x, 7.0–7.2** | Mostly legacy compatibility behavior; some improvements appeared experimentally | Do not expect stable 7.3+ features by default |
| **PowerShell 7.3+ on Linux/macOS** | Default is typically **Standard** | Improved mechanism preserving argument boundaries better |
| **PowerShell 7.3+ on Windows** | Default is typically **Windows** | Improved for many executables, with a Legacy compatibility branch for certain program types |

**PowerShell 7.3** is a key milestone because improved native argument passing became stable behavior, controlled by <code>$PSNativeCommandArgumentPassing</code>. Do not lump all PowerShell 7 versions together and claim identical behavior.

There are three independent variables:

1. **PowerShell version** making the call.
2. **Platform**: Windows or Linux/macOS.
3. **Target program type**, e.g., an ordinary `.exe` versus a `.cmd` wrapper.

The exact same call can produce different outcomes when any one of these three variables changes.

## 5. Windows PowerShell 5.1 and the Legacy Mechanism

The Legacy mechanism produces familiar issues when preserving values containing **literal double quotes** or **empty arguments**.

Consider the array:

~~~powershell
$values = @('one two', '', 'a"b')
Write-Output "Element count in PowerShell: $($values.Count)"
~~~

The array holds three elements. When passing this array to a native program in Windows PowerShell 5.1, the program may **fail to receive all three values intact**. Some situations cause the empty string to disappear or the embedded double quote to be mishandled.

This differs from Bash's **word splitting**. PowerShell does not split a string variable into multiple arguments merely because it contains spaces per a Bash-style `IFS`. The issue occurs at the **step translating PowerShell values into a native call** and inside the target program's command-line parser.

### 5.1. Not Every Space Causes Failure

~~~powershell
$name = 'Lan Anh'
& $exe --name $name
~~~

In many cases, even Legacy mode passes `Lan Anh` cleanly. Do not conclude from one space-containing example that every native argument in older versions fails, nor conclude from one successful case that empty strings and embedded quotes are preserved.

### 5.2. Why Can Old Escaping Tricks Break in Newer Versions?

Some older scripts insert extra double quotes or backslashes to adapt to Windows command-line construction. They may simultaneously depend on:

- Windows PowerShell 5.1's Legacy behavior.
- How the target program's runtime interprets quotes and backslashes.
- Whether it routes through <code>cmd.exe</code> or not.
- How many shell layers parse the string before reaching the final program.

A trick that works for an `.exe` may fail for a `.cmd` file or after upgrading to PowerShell 7.3+.

When writing new code, prefer describing arguments with **arrays**, verify actual `argv` at the destination, and maintain old-version escaping tricks only where explicit compatibility requires them.

## 6. PowerShell 7.3+ and `$PSNativeCommandArgumentPassing`

In PowerShell 7.3 and later, the variable:

~~~powershell
$PSNativeCommandArgumentPassing
~~~

controls how arguments are passed to native commands. Main values:

| Value | Meaning |
| --- | --- |
| <code>Legacy</code> | Uses legacy argument passing for compatibility |
| <code>Standard</code> | Uses the improved mechanism to preserve empty strings, embedded quotes, and argument boundaries |
| <code>Windows</code> | On Windows, uses the improved mechanism when appropriate while falling back to Legacy for certain compatibility targets such as batch/CMD |

Typical defaults starting in PowerShell 7.3+:

- **Windows:** <code>Windows</code>.
- **Linux/macOS:** <code>Standard</code>.

Do not apply these defaults to Windows PowerShell 5.1. Version 5.1 does not provide this new preference configuration by default.

### 6.1. Checking the Mode in the Current Session

~~~powershell
Write-Output "Version: $($PSVersionTable.PSVersion)"

if ($PSVersionTable.PSVersion -ge [version]'7.3') {
    Write-Output "Passing mode: $PSNativeCommandArgumentPassing"
} else {
    Write-Output 'Must verify native arguments under older version behavior.'
}
~~~

Checking the version before relying on the new preference variable prevents scripts from assuming a feature unavailable on older hosts.

### 6.2. Temporarily Changing and Restoring the Mode

With PowerShell 7.3+:

~~~powershell
$previousMode = $PSNativeCommandArgumentPassing

try {
    $PSNativeCommandArgumentPassing = 'Standard'
    & $exe @arguments
    $exitCode = $LASTEXITCODE
}
finally {
    $PSNativeCommandArgumentPassing = $previousMode
}
~~~

In the example, <code>$exe</code> and <code>$arguments</code> are assumed already declared. <code>try/finally</code> guarantees the mode is restored even if an exception occurs.

**Do not force every Windows job to `Standard`** without testing the target software. Some wrappers depend on Legacy behavior or use custom command-line parsers.

### 6.3. `Windows` Mode Is Not `Standard` Mode Under Another Name

`Windows` mode is designed to balance **improvements** with **Windows application compatibility**. For certain file types and applications—especially when going through <code>cmd.exe</code>, <code>.bat</code>, or <code>.cmd</code>—PowerShell may pick Legacy-compatible passing.

Thus, even though the calls look identical, the two files below do not necessarily take the same `argv` delivery path:

~~~powershell
& 'C:\Tools\tool.exe' '--label' 'a"b'
& 'C:\Tools\tool.cmd' '--label' 'a"b'
~~~

These paths are illustrative and will not run without corresponding files. Beyond these common cases, PowerShell has specific compatibility handling for certain other Windows applications. Verify on your actual version rather than relying on a fixed mental list.

## 7. Verifying with an `argv`-Printing Program

Do not just inspect PowerShell logs or a formatted command string. Use a program that prints **the exact argument list it receives**.

If Python is installed:

~~~powershell
python -c 'import sys; print(repr(sys.argv[1:]))' '' 'one two' 'a"b'
$code = $LASTEXITCODE
Write-Output "ExitCode=$code"
~~~

In an environment preserving `argv` as desired, Python prints a list equivalent to:

~~~text
['', 'one two', 'a"b']
~~~

Under Legacy mode, results can differ: the empty string may vanish or the double quote in <code>a"b</code> may be altered. This is an **experiment to observe**, not a guaranteed result across every runtime.

If Python is not installed, substitute any utility that **prints real `argv`** available in your environment; never guess results without running the probe tool.

### 7.1. Comparing Modes on Windows PowerShell 7.3+

~~~powershell
$previousMode = $PSNativeCommandArgumentPassing

try {
    foreach ($mode in @('Legacy', 'Standard', 'Windows')) {
        $PSNativeCommandArgumentPassing = $mode
        Write-Output "=== $mode ==="
        python -c 'import sys; print(repr(sys.argv[1:]))' '' 'one two' 'a"b'
        Write-Output "ExitCode=$LASTEXITCODE"
    }
}
finally {
    $PSNativeCommandArgumentPassing = $previousMode
}
~~~

This example targets **PowerShell 7.3+ on Windows** with Python installed. On Linux/macOS, the focus is comparing <code>Legacy</code> with <code>Standard</code>, rather than assuming `Windows` mode carries identical semantics.

### 7.2. What to Record from the Experiment

| Case | Expected on Application Side |
| --- | --- |
| <code>''</code> | One existing argument with length 0 |
| <code>'one two'</code> | One argument containing an interior space |
| <code>'a"b'</code> | One argument containing a literal double quote |
| Filename with spaces | One path, not split into two arguments |
| Unicode string | Correct character content, no encoding corruption |

Test directly with a native executable first, then test again through a <code>.cmd</code> wrapper if the project genuinely uses one. Results can differ because of the CMD/batch parser path.

## 8. Proper PowerShell Quoting Still Does Not Solve Everything

For passing native arguments, separate two questions:

1. **What string value does PowerShell produce?** This is handled by PowerShell quoting, variable interpolation, and syntax parsing.
2. **What string does the native program receive?** This is governed by version/platform argument passing and the target application's parser.

### 8.1. PowerShell Single Quotes and Double Quotes

~~~powershell
$name = 'Lan Anh'
Write-Output 'Hello $name'
Write-Output "Hello $name"
~~~

The single-quoted line prints literal <code>Hello $name</code>; the double-quoted line interpolates the variable to <code>Hello Lan Anh</code>.

To construct a value containing an interior double quote, single quotes are usually clearest:

~~~powershell
$label = 'a"b'
Write-Output $label
~~~

`$label` has exactly three characters: <code>a</code>, <code>"</code>, <code>b</code>. When passed to a native application:

~~~powershell
& $exe '--label' $label
~~~

PowerShell produced a valid **data value** on the caller side. However, Windows PowerShell 5.1 can still alter the quote when forwarding that value to a native process. Never equate "<code>Write-Output</code> prints properly" with "the native app receives properly."

### 8.2. Escaping with Backtick, Not Bash Backslash

PowerShell's primary escape character is the **backtick**. Inside a double-quoted string, it can protect a double quote:

~~~powershell
$label = "a`"b"
Write-Output $label
~~~

After PowerShell parses the syntax, the variable still holds <code>a"b</code>. The backtick before the quote acts as a **PowerShell parser escape**, not a guarantee about the native `argv` serializer.

To place a literal single quote inside a PowerShell single-quoted string, double the single quote:

~~~powershell
$label = 'It''s ready'
Write-Output $label
~~~

Do not mechanically copy Bash's <code>\"</code> syntax to escape quotes in PowerShell. Meanwhile, on Windows, backslashes in paths are normally **path data**, not PowerShell escape characters.

### 8.3. When Multiple Shell Layers Exist, Each Layer Has Its Own Parser

For example, a tool invoked through a chain:

~~~text
PowerShell
  → cmd.exe /c
    → tool.cmd
      → mytool.exe
        → mytool's argument parser
~~~

A string properly quoted for PowerShell still passes through the **CMD parser**, **batch expansion**, or custom rules of the final application. Characters like <code>%</code>, carets, quotes, and spaces may be processed further.

If you do not genuinely need a wrapper, prefer calling the final native file by explicit path. When forced to go through CMD/batch, write `argv` tests for the **exact real execution path**, not merely for the `.exe` alone.

## 9. Call Operator and Arrays: Expressing Parameter Boundaries

### 9.1. Keep the Program Path Separate from Arguments

~~~powershell
$exe = 'C:\Program Files\Demo Tool\demo.exe'
& $exe '--version'
~~~

The call operator <code>&amp;</code> invokes the program given by the string value of <code>$exe</code>. Paths containing spaces are stored as **one value**; do not embed extra quotes inside the path string.

Avoid doing this:

~~~powershell
$commandLine = 'C:\Program Files\Demo Tool\demo.exe --version'
# & $commandLine will not split into exe and --version.
~~~

The <code>&amp;</code> operator **does not parse a long string** into an executable name and arguments. To invoke cleanly, keep the program separate from `argv` data from the outset.

### 9.2. Use Arrays and Splatting Instead of Concatenated Strings

~~~powershell
$exe = 'C:\Tools\demo.exe'
$argv = @('--name', 'Lan Anh', '--label', 'a"b', '--optional', '')
& $exe @argv
$exitCode = $LASTEXITCODE
~~~

Each element of <code>$argv</code> describes one desired argument. In PowerShell 7.3+ with the appropriate mode, this is usually the cleanest way to preserve values.

**Limitation not to overlook:** arrays and splatting preserve **structure inside PowerShell**, yet do not upgrade Windows PowerShell 5.1's Legacy mechanism. If you must support 5.1, run an `argv`-printing tool to verify tricky values.

### 9.3. Do Not Confuse CLI `--` with PowerShell's `--%` Token

Some native applications follow the <code>--</code> convention to end options so filenames starting with a hyphen are not treated as options:

~~~powershell
$argv = @('--', '-report.txt')
& $exe @argv
~~~

This is a **convention supported by the target program**, not a feature fixing PowerShell's native argument passing. Not every application handles <code>--</code> the same way.

PowerShell's <code>--%</code> token serves a different purpose, covered in the next section.

### 9.4. Avoid `Invoke-Expression` with Dynamic Input

Do not build a code string from user data and invoke:

~~~powershell
# Avoid:
# Invoke-Expression "$exe --name $userInput"
~~~

That exposes data to **re-parsing as PowerShell syntax**, increasing command-injection risk, complicating escaping, and obscuring argument boundaries. Invoke directly instead:

~~~powershell
& $exe '--name' $userInput
~~~

Passing data via structured arguments is an important defensive layer. You must still verify the executable path, permissions, and the target application's own rules.

## 10. The `--%` Token on Windows: Uses and Boundaries

PowerShell has a **stop-parsing** token <code>--%</code> for Windows native contexts. It tells PowerShell to stop interpreting subsequent text using ordinary PowerShell syntax within its supported scope.

Structural example, run only if the corresponding tool exists:

~~~powershell
my-native-tool.exe --% /pattern:"a&b" /literal:$value
~~~

This token can help with Windows tools expecting intricate syntax that ordinary PowerShell parsing would reinterpret unexpectedly.

**However, <code>--%</code> is not a general solution:**

- It is primarily for Windows native invocations, not portable to Linux/macOS.
- It disables ordinary PowerShell variable interpolation in the stopped portion, making dynamic data passing inflexible.
- Windows-style environment variable patterns like <code>%NAME%</code> still expand under special stop-parsing rules.
- It does not disable CMD, batch, or native application parsers at subsequent layers.
- It does not turn a native program into a cmdlet with PowerShell parameter binding.

For automation scripts requiring long-term maintenance, `argv` arrays and appropriate native passing modes are usually much easier to test. Use <code>--%</code> only when you fully understand the contract of the specific Windows tool being called.

## 11. `Start-Process` Does Not Automatically Preserve `argv` Like Splatting

PowerShell provides the <code>Start-Process</code> cmdlet to spawn a process, optionally wait for completion, and retrieve a process object:

~~~powershell
$process = Start-Process -FilePath 'C:\Tools\demo.exe' -ArgumentList '--version' -Wait -PassThru
Write-Output "ExitCode=$($process.ExitCode)"
~~~

This example assumes an environment with the matching executable.

An easily misunderstood parameter is <code>-ArgumentList</code>. On common versions, if given a **string array**, the cmdlet may **join the elements with spaces** to form one command-line string. Hence:

~~~powershell
$argv = @('--name', 'Lan Anh')
# Start-Process -FilePath $exe -ArgumentList $argv
~~~

does not automatically guarantee the native app receives exactly **two** arguments <code>--name</code> and <code>Lan Anh</code>. The author must still account for string assembly, quoting, and the target app's parser.

Comparing goals:

| Need | Usually Suitable Approach |
| --- | --- |
| Run app immediately, preserve argument boundaries | <code>&amp; $exe @argv</code> in an appropriate native passing environment |
| Launch and manage a separate process | <code>Start-Process</code> with <code>-Wait</code>, <code>-PassThru</code> as needed |
| Run in background and inspect process state | Pick suitable job/process mechanism, plan logging and waiting |
| Pass complex arguments via `Start-Process` | Read <code>-ArgumentList</code> contract and verify `argv` at target program |

Do not use <code>Start-Process</code> assuming it automatically fixes all Windows PowerShell 5.1 quoting issues.

## 12. Parent PowerShell Calling Child PowerShell: `-File` and `-Command`

When invoking <code>pwsh</code> or <code>powershell.exe</code> from another shell, there can be **two parsing layers**:

1. The parent shell passes arguments to the child PowerShell executable.
2. The child PowerShell reads startup parameters and the requested script file or code snippet.

Example invoking a script file:

~~~powershell
pwsh -NoProfile -File ./build.ps1 -Configuration 'Release'
$exitCode = $LASTEXITCODE
~~~

This runs only when <code>build.ps1</code> exists. <code>-File</code> is usually simpler when the script already declares explicit parameters.

Example asking the child shell to run an inline snippet:

~~~powershell
pwsh -NoProfile -Command 'Write-Output "Hello from child"'
$exitCode = $LASTEXITCODE
~~~

With <code>-Command</code>, the child PowerShell must **parse the code string**. Concatenating untrusted input into this code string adds quoting and injection risk. Passing data via script parameters is normally much easier to control.

**Host note:** a command written for PowerShell cannot be copied verbatim into CMD or Bash expecting identical meaning. Quotes in the **parent** shell are processed according to that parent shell's rules before the child process receives anything.

## 13. Exit Codes, stderr, and `$LASTEXITCODE`

Calling the right program and passing full `argv` does not guarantee success. A native application can still fail due to missing files, permissions, `PATH` configuration, invalid parameter values, or business errors.

~~~powershell
& $exe @argv
$exitCode = $LASTEXITCODE

if ($exitCode -ne 0) {
    throw "Native tool failed with exit code $exitCode"
}
~~~

<code>$LASTEXITCODE</code> indicates the exit code of the most recent applicable native program. Save it immediately after the call before another native command runs.

Distinguish:

- **stdout:** normal application output data.
- **stderr:** diagnostic, error, or warning stream by program convention.
- **exit code:** integer indicating process termination status.
- **<code>$?</code>:** Boolean reflecting the latest operation's success per PowerShell; not a substitute for a specific native error code.

Some programs write warnings to stderr yet still exit `0`. Others exit non-zero without printing much to stderr. Therefore, never rely solely on "does the log contain the word Error" to determine job success or failure.

### 13.1. Native Errors and `ErrorActionPreference` Differ from `argv` Passing

Some modern PowerShell versions add native error-handling preferences like <code>$PSNativeCommandUseErrorActionPreference</code> when supported. That preference affects how **non-zero exit codes** integrate into PowerShell's error stream; it does not equate to switching <code>Legacy</code>/<code>Standard</code>/<code>Windows</code> for native `argv`.

Do not infer that <code>$ErrorActionPreference</code> or <code>try/catch</code> always replaces reading <code>$LASTEXITCODE</code>. When writing CI wrappers, explicitly define which codes mean success and which indicate failure.

### 13.2. Scripts Returning Explicit Exit Codes to Callers

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$ToolPath
)

& $ToolPath '--version'
$exitCode = $LASTEXITCODE

if ($exitCode -ne 0) {
    [Console]::Error.WriteLine("Tool failed: exit code $exitCode")
    exit $exitCode
}

Write-Output 'Tool completed'
exit 0
~~~

In a standalone PowerShell process spawned for CI or a scheduler, <code>exit</code> returns an explicit status to the caller. When testing in an interactive session, **do not dot-source a script containing <code>exit</code>** if you do not want to terminate or affect your active session.

## 14. `PATH`, Encoding, and Pipelines Are Separate Failure Layers

### 14.1. Which Program Is Selected from `PATH`?

~~~powershell
Get-Command git -CommandType Application -All -ErrorAction SilentlyContinue
~~~

If multiple versions of a program share the same name on a machine, `PATH` or a wrapper can cause a job to pick an unintended executable. When seeing differing behavior, identify the **exact file invoked** before investigating native argument passing.

~~~powershell
$exe = (Get-Command git -CommandType Application -ErrorAction Stop |
    Select-Object -First 1).Source

& $exe --version
~~~

This runs only if Git is present. Invoking via explicit path reduces ambiguity caused by duplicate names.

### 14.2. Encoding Can Fail Even When `argv` Is Right

A tool may receive the **exact right number of arguments**, yet Vietnamese or Unicode characters get mangled due to encoding/code pages. PowerShell versions also differ in text handling and stream redirection.

Separate your hypotheses:

| Symptom | Layer to Inspect First |
| --- | --- |
| Empty argument disappears | Native argument passing |
| Embedded double quote disappears | Native serialization and target app parser |
| Wrong program version runs | `PATH`, filename, alias/function |
| Vietnamese characters garbled | Encoding and how target app reads data |
| stdout/stderr mixed or altered | Pipeline, redirection, encoding |
| Job reports success despite tool error | Exit code, <code>$LASTEXITCODE</code>, conditional checks |

Never change encoding, `PATH`, and native passing mode all at once without a minimal test proving the root cause.

### 14.3. Object Pipelines Differ from Native stdin/stdout Streams

~~~powershell
Get-Process | Select-Object -First 3
~~~

Between cmdlets, PowerShell typically passes **objects**. When piping data to a native process, an additional conversion to text/bytes occurs depending on version and platform. This issue is separate from passing **`argv`** at process launch time.

When data is large or full of special characters, consider passing it via stdin/files with a clear format instead of stuffing everything into a command-line argument.

## 15. Version-Aware Diagnostic Workflow

When the same script produces different results on two machines, avoid trial-and-error quote edits. Check layer by layer in order:

1. **Record PowerShell version:** <code>$PSVersionTable.PSVersion</code> and <code>$PSVersionTable.PSEdition</code>.
2. **Identify OS/host:** Windows, Linux/macOS, CI runner, IDE, Task Scheduler, or service.
3. **Identify invoked command type:** run <code>Get-Command command_name -All</code> to distinguish alias, function, cmdlet, PowerShell script, and native executable.
4. **Verify actual native file:** inspect full path; check whether it goes through <code>cmd.exe</code> or <code>.cmd</code>/<code>.bat</code>.
5. **Check passing mode:** on supported PowerShell versions only, inspect <code>$PSNativeCommandArgumentPassing</code>.
6. **Print `argv` at destination:** test empty strings, spaces, interior quotes, and Unicode characters.
7. **Reduce parser layers:** try invoking the executable directly rather than via <code>Invoke-Expression</code> or CMD wrappers.
8. **Check exit code:** read <code>$LASTEXITCODE</code> immediately after the native call, and check stdout/stderr.
9. **Choose a narrow fix:** configure the right PowerShell for the job, use splatting, or adjust mode for the specific tool.
10. **Re-run the same test on target hosts:** do not test solely in a developer terminal.

~~~mermaid
flowchart TD
    A["Same command, different results"] --> B{"Same actual executable?"}
    B -->|No| C["Check PATH, aliases, wrappers"]
    B -->|Yes| D{"Same PowerShell version and OS?"}
    D -->|No| E["Check Legacy / Standard / Windows mode"]
    D -->|Yes| F["Print argv on application side"]
    E --> F
    F --> G{"Is argv correct?"}
    G -->|No| H["Fix quoting, splatting, multi-layer parsers"]
    G -->|Yes| I["Check encoding, data, permissions, exit code"]
~~~

Failing on Windows PowerShell 5.1 while passing on PowerShell 7.3+ is a **strong clue**, not yet a sole conclusion. Compare the same executable, same data, and same environment to rule out `PATH` and target-program differences.

## 16. Practice Exercises

### Exercise 1. Identify Your Version and Mode

~~~powershell
[pscustomobject]@{
    PSVersion = $PSVersionTable.PSVersion.ToString()
    Edition   = $PSVersionTable.PSEdition
    PID       = $PID
}

if ($PSVersionTable.PSVersion -ge [version]'7.3') {
    Write-Output "Native passing = $PSNativeCommandArgumentPassing"
}
~~~

**Question:** Is the machine running Windows PowerShell or modern PowerShell? Is it eligible for the native argument passing preference variable? If not, how should the script handle compatibility?

**Guided answer:** determine based on the actual version number, not just the terminal title. On older hosts, test native behavior on that environment and avoid assuming modern modes exist.

### Exercise 2. Observe Empty Strings and Quotes

If Python is installed:

~~~powershell
python -c 'import sys; print(repr(sys.argv[1:]))' '' 'Lan Anh' 'a"b'
$code = $LASTEXITCODE
Write-Output "ExitCode=$code"
~~~

**Record:** argument count, empty elements, quote characters, and exit code. Test on both Windows PowerShell 5.1 and PowerShell 7.3+ if your machine or CI has both.

**Hint:** in an environment preserving intended values, the target program receives a list equivalent to <code>['', 'Lan Anh', 'a"b']</code>. If it differs, distinguish PowerShell caller bugs from Python launcher/OS parser behavior.

### Exercise 3. Where Are Arrays Better Than Command-Line Strings?

Suppose you have an `argv`-printing executable:

~~~powershell
$exe = 'C:\Tools\argv-printer.exe'
$arguments = @('--name', 'Lan Anh', '--tag', 'a"b', '--empty', '')
& $exe @arguments
~~~

**Question:** How many argument values is PowerShell holding? Why is a string like <code>'--name Lan Anh --tag a"b --empty'</code> insufficient to describe argument boundaries?

**Answer:** the array has six elements. A long string does not clarify which element contains spaces, where an empty string belongs, or which quote is literal. Note that the array still passes through the PowerShell version's native passing mode.

### Exercise 4. Comparing `Legacy`, `Standard`, and `Windows`

On Windows using PowerShell 7.3+ with Python:

~~~powershell
$oldMode = $PSNativeCommandArgumentPassing

try {
    foreach ($mode in @('Legacy', 'Standard', 'Windows')) {
        $PSNativeCommandArgumentPassing = $mode
        Write-Output "Mode=$mode"
        python -c 'import sys; print(repr(sys.argv[1:]))' '' 'a b' 'c"d'
        Write-Output "Exit=$LASTEXITCODE"
    }
}
finally {
    $PSNativeCommandArgumentPassing = $oldMode
}
~~~

**Observe:** is the empty argument dropped? Is the quote in <code>c"d</code> preserved? If calling a <code>.cmd</code> wrapper instead of the executable directly, do results change?

**Explanation:** `Standard` and `Windows` differ in the compatibility path for certain Windows program types. Never deduce `.cmd` file results by testing only an ordinary native executable.

### Exercise 5. Reading a Child Process's Exit Code

If PowerShell 7 is installed:

~~~powershell
pwsh -NoProfile -Command 'exit 7'
$exitCode = $LASTEXITCODE

if ($exitCode -eq 7) {
    Write-Output 'Caller received exact exit code 7'
}
~~~

**Expected:** the parent PowerShell process continues, and <code>$LASTEXITCODE</code> holds `7`. If `pwsh` is not installed on the machine, this exercise cannot run directly; use an actual available runner and verify the invocation.

### Exercise 6. Writing a Testable Native Wrapper

Write a PowerShell function taking an application path and an argument array, calling it directly and checking the exit code:

~~~powershell
function Invoke-NativeChecked {
    param(
        [Parameter(Mandatory = $true)]
        [string]$FilePath,

        [string[]]$ArgumentList = @()
    )

    & $FilePath @ArgumentList
    $exitCode = $LASTEXITCODE

    if ($exitCode -ne 0) {
        throw "Native command failed: exit code $exitCode"
    }
}
~~~

**Completion criteria:** path may contain spaces; invoked via <code>&amp;</code> and splatting; tested with one empty argument and one literal quote; no <code>Invoke-Expression</code>; explicitly documents supported PowerShell versions.

**Note:** this is a basic wrapper example; it does not resolve all Legacy differences and omits timeouts, cancellation, logging, or retry policies. Add those per system requirements in real use.

### Exercise 7. Distinguishing Two Error Layers

A job reports:

~~~text
Tool exit=2
Usage: tool --input PATH --name NAME
~~~

On a developer machine, the call succeeds; in CI, usernames containing spaces are mishandled.

**Question:** What information should be collected before making fixes?

**Guided answer:** record PowerShell version, OS, executable path, native passing mode, target-received `argv`, parameter strings inside PowerShell, stderr, and exit code. From that, determine whether the bug sits in the caller parser, native passing mechanism, target parser, or input data.

## 17. Self-Check Questions

1. **Does Windows PowerShell 5.1 have the same default native argument passing mechanism as PowerShell 7.3+?** No. Version 5.1 uses Legacy behavior; newer versions have improved modes and compatibility options.
2. **Which two value types easily expose Legacy differences?** Empty strings and strings with literal double quotes.
3. **What variable controls native argument passing in PowerShell 7.3+?** <code>$PSNativeCommandArgumentPassing</code>.
4. **What are its three main mode values?** <code>Legacy</code>, <code>Standard</code>, <code>Windows</code>.
5. **What is the typical default mode on Windows in PowerShell 7.3+?** <code>Windows</code>.
6. **What is the typical default mode on Linux/macOS in PowerShell 7.3+?** <code>Standard</code>.
7. **Is `Windows` mode always identical to `Standard` for all applications?** No. There is a Legacy compatibility path for certain programs such as CMD/batch.
8. **Does splatting automatically fix Windows PowerShell 5.1's Legacy limitations?** No; it only expresses argument boundaries cleanly within PowerShell.
9. **Does <code>Start-Process -ArgumentList</code> guarantee a string array becomes separate `argv` entries?** Never assume so; check the cmdlet contract and target application.
10. **Why does <code>--%</code> not replace argument arrays?** It stops part of PowerShell's parsing in Windows contexts, yet restricts dynamic data passing and does not eliminate downstream parsers.
11. **Which variable should you inspect for the exact exit code of a native command?** <code>$LASTEXITCODE</code> right after the call.
12. **Why must you verify `argv` on the application side?** Because valid data strings in PowerShell do not guarantee the application's parser receives exact boundaries and values.

## 18. Checklist Before Deploying Scripts to CI or Production

- **State the target version explicitly.** Using <code>powershell.exe</code> or <code>pwsh</code>? Must Windows PowerShell 5.1 be supported?
- **Identify OS and host.** Default mode in PowerShell 7.3+ varies by platform.
- **Know the command type being called.** PowerShell cmdlets/functions/scripts do not use the same native passing mechanism as external executables.
- **Verify executable and `PATH`.** Prevent aliases, wrappers, or wrong tool versions from skewing tests.
- **Use arrays to represent `argv`.** Never concatenate data into code strings and call <code>Invoke-Expression</code>.
- **Test edge cases.** Empty strings, embedded quotes, space-containing paths, and Unicode.
- **Distinguish `.exe` from `.cmd`/`.bat`.** The parser path can differ under `Windows` mode.
- **Do not assume `--%` or `Start-Process` fixes every error.** Each has its own semantics and limits.
- **Read exit codes.** Save <code>$LASTEXITCODE</code> immediately after a native call.
- **Separate `argv` from encoding and data streams.** Check separately if Vietnamese names or stdout/stderr look corrupt.
- **Restore preferences if changing modes.** Use <code>try/finally</code> when modifying <code>$PSNativeCommandArgumentPassing</code>.
- **Test in the real environment.** Re-run the exact test inside the runner, service, or scheduler used in deployment.

---

**Key Takeaway:** Differences across PowerShell versions when calling **native programs** occur during the translation of PowerShell argument values into a process invocation. Windows PowerShell 5.1 uses Legacy behavior that can alter empty strings or embedded double quotes; PowerShell 7.3+ provides <code>Legacy</code>, <code>Standard</code>, and <code>Windows</code> modes via <code>$PSNativeCommandArgumentPassing</code>. Arrays and the call operator express `argv` structure properly, yet the **final proof remains the arguments the target program actually receives** together with its exit code after running. When automating, proactively check the exact version, OS, executable type, and parser layers rather than guessing at quoting fixes.
