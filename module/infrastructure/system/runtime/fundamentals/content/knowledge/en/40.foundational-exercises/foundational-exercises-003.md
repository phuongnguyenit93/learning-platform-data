# Inspecting Arguments, Environment Variables, Working Directory, and Standard Streams

> **Chapter:** Foundational Exercises
> **Scope:** Runtime of programs and software in general, independent of programming language. This lab uses any program to inspect four critical inputs when a process launches: command-line arguments, environment variables, current working directory, and standard streams.

## 1. Lab Objectives

A program may run properly when started from a developer's terminal yet fail when invoked by a service manager, scheduler, IDE, container, or deployment script. Sometimes the root cause lies not in the algorithm, but in how the process receives inputs and communicates with its surrounding environment.

This lab helps you systematically verify:

1. **Command-line arguments:** which arguments the program receives, in what order, and with what string boundaries.
2. **Environment variables:** which values the process inherits, which values are overridden, and what the effective configuration is.
3. **Working directory:** where the process starts and how relative paths are resolved.
4. **Standard streams:** how data enters through `stdin`, how results exit through `stdout`, and how errors exit through `stderr`.

Upon completion, you will be able to construct a reproducible run, collect sufficient evidence to compare two environments, and determine whether a difference originates from the launcher, shell, process, or the program itself.

## 2. Input Model of a Process

When a process is created, the runtime and operating system initialize several pieces of startup information. Conceptual model:

~~~mermaid
flowchart TD
    A[Shell / service / scheduler / IDE] --> B[Initialize process]
    B --> C[Command-line arguments]
    B --> D[Environment variables]
    B --> E[Current working directory]
    B --> F[Standard handles]
    C --> G[Running program]
    D --> G
    E --> G
    F --> G
    G --> H[stdout]
    G --> I[stderr]
    J[stdin / pipe / file / terminal] --> F
~~~

These four input groups are related yet independent. For example, a path passed via an argument may still be a relative path resolved against the current working directory. An environment variable may point to a config file, yet that file still requires read permissions. `stdout` may be a terminal during manual runs and a file or pipe when run as a service.

### 2.1. Distinguishing Shell from Process

A shell reads a command line and processes quoting, variables, wildcards, pipes, and redirections before asking the operating system to create a process. The program receives the arguments after shell processing, not necessarily the literal text string the user typed.

Therefore, when investigating, record both the command entered and the actual argument list received by the process if tools allow.

### 2.2. Launch Environment Is Part of the Runtime

A process may be created by a terminal, service manager, task scheduler, container runtime, orchestrator, IDE, or another parent process. Each launcher may establish a different environment, working directory, standard handles, and security identity.

Do not assume a process is always launched from a terminal or always has an interactive `stdin`.

## 3. Inspecting Command-Line Arguments

Command-line arguments are input strings passed to a process at launch. A program may use them to choose execution modes, file paths, log levels, endpoints, or specific behaviors.

### 3.1. Arguments Are Discrete Elements

For example, consider a run expressed as:

~~~text
runtime-probe --mode inspect --input 'sample data.txt' --verbose
~~~

The program expects to receive the corresponding argument elements:

| Illustrative position | Value |
|---|---|
| 1 | `--mode` |
| 2 | `inspect` |
| 3 | `--input` |
| 4 | `sample data.txt` |
| 5 | `--verbose` |

Whether the program name or first element is included in the argument list depends on the API/runtime. When reading platform documentation, verify that convention explicitly.

Quotes in the example tell the shell to preserve spaces inside a single argument. The quotes themselves typically do not become part of the argument value after shell parsing.

### 3.2. Checking Argument Boundaries

Test the following cases:

- A simple argument without spaces.
- An argument containing spaces.
- An empty argument if supported by the application.
- A path containing spaces or Unicode characters.
- A value starting with a hyphen.
- Multiple arguments with the same option name.

Do not inspect only the displayed string. Verify argument count, order, and individual element values. Two commands that look nearly identical can produce different argument lists.

### 3.3. Shell-Dependent Quoting and Escaping

Shells have their own quoting rules. POSIX shells, PowerShell, and Windows Command Prompt do not process every string identically. Some runtimes on Windows also parse a raw command-line string into arguments using runtime-specific rules.

POSIX shell example:

~~~sh
./runtime-probe --input 'data files/input one.txt' --label 'nightly run'
~~~

PowerShell example:

~~~powershell
.\runtime-probe.exe --input 'data files/input one.txt' --label 'nightly run'
~~~

Use quoting appropriate for the shell in use. Do not copy syntax verbatim from one shell to another without checking the resulting argument list.

### 3.4. End-of-Options Separator

Many command-line parsers treat `--` as the end-of-options marker. Elements after it are treated as positional arguments even if they start with a hyphen. This is a common convention rather than a universal requirement across all programs; check the application's contract.

~~~sh
./runtime-probe --mode inspect -- -input-file
~~~

### 3.5. Missing, Repeated, and Invalid Values

A good parser needs clear rules for options without values, repeated options, unknown options, mismatched types, and out-of-range values. Verify whether the program reports clear errors, returns an appropriate exit status, and avoids continuing with a half-valid configuration.

### 3.6. Paths in Arguments

An argument may be an absolute path or a relative path. If relative, check which working directory the process resolves it against. Do not assume a path is relative to the executable's location or a script file's location unless the application explicitly defines that behavior.

## 4. Inspecting Environment Variables

Environment variables are name/value pairs provided to a process at launch. They are commonly used to configure execution mode, endpoints, locale, data directories, proxies, or logging levels.

### 4.1. Where Does a Process Inherit Its Environment From?

When creating a process, the launcher typically provides an environment block. The process receives an initial copy of the environment according to platform mechanisms. Environment modifications made inside a process generally do not automatically update the parent process's environment or previously spawned processes.

A new child process may receive an environment modified by its parent before the child is spawned. Therefore, identify which process sets the variable, when it is set, and which process actually receives that value.

### 4.2. Checking the Effective Value

Do not only check whether a variable exists. Record the exact variable name, whether it is defined, the effective value after launcher and config overrides, the source setting it, and cases with empty values or leading/trailing spaces.

POSIX shell example:

~~~sh
printenv APP_MODE
~~~

PowerShell example:

~~~powershell
$env:APP_MODE
Get-Item Env:APP_MODE
~~~

Shell inspection commands show only the current shell's environment. To learn what a service process receives, inspect the service configuration or use the process's own diagnostics; do not assume an interactive shell and a service share the same environment.

### 4.3. Environments Can Be Overridden

A value can come from multiple sources. For example, a shell might set `APP_MODE=dev`, the service manager might set `APP_MODE=production`, and application config might default to `local`. The effective value depends on precedence rules defined by the application and launcher.

Map out the sources and precedence order. If precedence is unknown, change one source at a time in a test environment and observe which value the process actually uses.

### 4.4. Variable Names and Platform Differences

Environment variable names are conventionally uppercase with underscores, though this is a convention rather than a universal requirement. On POSIX systems, variable names are case-sensitive; on Windows, environment variable names are typically case-insensitive. This can cause a configuration to work on one OS and fail on another.

Environment values are fundamentally string data under platform mechanisms. The application must parse numbers, booleans, lists, or paths itself and handle malformed formats.

### 4.5. Environment Variables Are Not a Secure Secret Store

Environments can be exposed via process inspection, diagnostic reports, crash dumps, logs, or administration tools. Avoid placing long-lived credentials in environment variables if the platform provides a secret store or safer credential delivery mechanism.

Do not dump the entire environment into logs for debugging. Print only an allowlist of non-sensitive variables; for secrets, log only the variable name or configured status without printing the value.

### 4.6. Practice Inspecting Environment

1. Pick a non-sensitive variable such as `APP_MODE`.
2. Set its value in the shell or launcher.
3. Launch the process and observe the value reported by the application.
4. Change the value and launch a new process.
5. Compare the old and new processes to see that the environment is captured at process creation time.
6. Test cases where the variable is unset, empty, contains whitespace, or has the wrong type.

## 5. Inspecting Current Working Directory

Current working directory (CWD) is the process's current directory. Many filesystem APIs resolve relative paths against CWD.

### 5.1. CWD Differs from Executable Location

CWD is not necessarily the directory containing the binary, script, or config file. A launcher may set CWD to a home directory, service directory, temporary directory, or elsewhere.

For example, the same program opening `data/input.txt`: if CWD is `/srv/app`, the path resolves to `/srv/app/data/input.txt`; if CWD is `/`, it may resolve to `/data/input.txt`. Results differ even though arguments are unchanged.

### 5.2. Checking CWD

POSIX shell:

~~~sh
pwd
~~~

PowerShell:

~~~powershell
Get-Location
~~~

This is the CWD of the current shell. When inspecting an already-running process, use process diagnostics or OS tools to read that process's actual CWD.

### 5.3. Relative Paths and Absolute Paths

An absolute path specifies a location from the root or volume according to OS rules. A relative path requires a base directory. Identify the base directory for each path: arguments, config files, log files, temporary files, and data files.

An application may intentionally resolve configs relative to the executable while resolving data relative to CWD. Do not collapse these rules into a single assumption.

### 5.4. Permissions and Mounts

CWD existing is not enough for a process to use it. The process needs directory traverse permissions, appropriate read/write permissions, and the mount must exist in the process's namespace. A service account or container may see a different filesystem than a terminal session.

### 5.5. Launchers Can Set CWD

Scripts, service managers, schedulers, IDEs, and container runtimes can set CWD before launch. Record that setting in your reproduction recipe. If the program depends on CWD, declare it explicitly rather than relying on whatever directory a launcher happens to choose.

### 5.6. Practice Inspecting CWD

1. Run the program from the project directory.
2. Run it again from another directory using an absolute path to the executable.
3. Pass the same relative path and observe the result.
4. Convert the relative path to an absolute path and compare.
5. Test under a service account or container with a separate working directory in a test environment.

## 6. Inspecting Standard Input, Output, and Error

Many processes are created with three standard streams:

| Stream | Role | Common sources/destinations |
|---|---|---|
| `stdin` | Data entering the process | Terminal, file, pipe, or launcher-provided stream |
| `stdout` | Normal output | Terminal, file, pipe, or collector |
| `stderr` | Diagnostics and error messages | Terminal, separate file, or collector |

These are handles/descriptors received by the process at launch. They are not necessarily terminals; they may be connected to files, pipes, sockets, or other devices.

### 6.1. Checking stdin

A program may read `stdin` until EOF, read line-by-line, or wait interactively. If the launcher does not provide a terminal, an interactive read wait may hang or immediately receive EOF.

Example feeding a file to `stdin` in a POSIX shell:

~~~sh
./runtime-probe < input.txt
~~~

PowerShell example:

~~~powershell
Get-Content input.txt | .\runtime-probe.exe
~~~

These two methods of passing data are not always equivalent regarding encoding, newlines, buffering, and stream type. Check the contracts of both the program and the shell.

### 6.2. Distinguishing stdout and stderr

`stdout` is typically intended for results processed by the user or a downstream pipeline. `stderr` is typically for progress messages, warnings, and errors. Writing diagnostics to `stdout` can cause downstream programs to misread them as data.

Test a successful run and a failing run: what output appears on `stdout`, what content appears on `stderr`, and what is the exit status?

### 6.3. Redirecting Output

POSIX shell example:

~~~sh
./runtime-probe > result.txt 2> error.txt
~~~

This command separates `stdout` and `stderr` into two files. Redirection order matters. In POSIX shells, syntax directing `stderr` to `stdout`'s current destination yields different results from redirecting `stdout` first and then redirecting `stderr`.

PowerShell example:

~~~powershell
.\runtime-probe.exe 1> result.txt 2> error.txt
~~~

PowerShell has its own shell streams in addition to a process's native `stdout`/`stderr`. For native programs, understand the PowerShell version and stream conversion rules before concluding two redirection commands have identical semantics.

### 6.4. Pipes and Backpressure

When `stdout` is connected to a pipe, the writing process may have to wait if the consumer reads slowly or stops reading. Pipes have finite buffers. A stalled pipeline can occur because the producer is blocked on write while the consumer waits on another condition.

Check both ends of the pipe, read/write rates, exit status, and how errors propagate through the pipeline. Some shells have specific rules for preserving or combining exit statuses across multiple pipeline commands.

### 6.5. Buffering and Flushing

`stdout` connected to a terminal may be buffered differently from `stdout` connected to a file or pipe. Consequently, log lines may appear immediately in a terminal yet appear late in a file. If a process crashes or is killed, data still in user-space buffers may not have been flushed.

`stderr` is often configured with less buffering than `stdout` in many runtimes, though you should not rely on this as a universal assumption. Verify buffering and flush behavior for the specific application/runtime.

### 6.6. Encoding and Newlines

Terminals, files, and pipes may use different encodings or newline conventions. Unicode characters, invalid byte sequences, and CRLF/LF newlines can cause parsers to receive different data. Specify input/output encoding and format in your reproduction recipe.

### 6.7. Exit Status

Exit status typically indicates whether a process succeeded or failed according to program and OS conventions. Do not check `stdout` alone; record exit code, `stderr`, and pipeline status. A process may print partial results and still exit with an error.

## 7. Procedure for a Reproducible Run Check

Use the same executable/package and identical inputs across all comparisons. Change only one factor at a time to identify which difference changes behavior.

### 7.1. Recording the Baseline

Before running, record the version/build ID or digest of the executable/package, exact command line, expected argument list, non-sensitive environment variables, actual CWD, `stdin` source, `stdout`/`stderr` destinations, user/identity, file permissions, resource limits, and exit status.

### 7.2. Performing a Baseline Run

Run the program with a small, controlled input. Capture `stdout` and `stderr` separately and record the exit code, rather than relying only on terminal display.

### 7.3. Varying One Input at a Time

Repeat the run changing one factor per iteration:

1. Add or remove an argument.
2. Change one environment variable.
3. Change CWD.
4. Switch `stdin` from terminal to file or pipe.
5. Switch `stdout`/`stderr` from terminal to file.
6. Run one controlled success case and one controlled failure case.

Hold all other factors constant. Changing arguments, environment, and CWD simultaneously makes it difficult to isolate which factor caused the difference.

### 7.4. Comparing Results

Compare `stdout` content, `stderr`, exit code, created files, execution duration, and side effects. If output differs, verify whether the difference stems from encoding, newlines, buffering, or timestamps before concluding program logic differs.

### 7.5. Writing a Reproduction Recipe

A reproduction recipe should include the command, shell/launcher, CWD, allowlisted environment, `stdin` fixture, `stdout`/`stderr` destinations, expected exit code, and cleanup steps. Do not include secrets or production data in recipes.

## 8. Combined Practical Example

Suppose there is an illustrative program named `runtime-probe`. This is a hypothetical name to demonstrate execution; substitute the executable or program under test. Assume the program supports `--mode`, `--input`, and reads from `stdin` if no input file is supplied.

### 8.1. POSIX Shell

~~~sh
cd /srv/runtime-lab
APP_MODE=diagnostic ./runtime-probe --mode inspect --input 'fixtures/input file.txt' < fixtures/stdin.txt > result.txt 2> error.txt
status=$?
echo exit_status=$status
~~~

In this example:

- `cd` sets the CWD for the run.
- `APP_MODE=diagnostic` supplies the environment variable for the process launched by that command.
- `--mode` and `--input` are arguments.
- `<` connects a file to `stdin`.
- `>` writes `stdout` to the result file.
- `2>` writes `stderr` to the error file.
- `$?` captures the exit status of the command just executed.

### 8.2. PowerShell

~~~powershell
Push-Location C:/runtime-lab
$env:APP_MODE = 'diagnostic'
Get-Content -Raw 'fixtures/stdin.txt' | ./runtime-probe.exe --mode inspect --input 'fixtures/input file.txt' 1> result.txt 2> error.txt
$code = $LASTEXITCODE
Write-Output ('exit_status=' + $code)
Pop-Location
~~~

In this example, `Push-Location`/`Pop-Location` manage the shell's CWD, `$env:APP_MODE` sets the environment for the child process, and `$LASTEXITCODE` retrieves the exit code of the last native program run. The `Get-Content -Raw` pipeline sends file contents to `stdin` via PowerShell mechanisms; encoding and transfer behavior may differ from raw byte redirection in a POSIX shell.

If you need to restore the original environment after testing, save the old value beforehand and reset or remove the variable afterward. This example uses a non-sensitive variable; never use real credentials in lab exercises.

## 9. Fault Isolation by Symptom

| Symptom | Check first | Evidence to collect |
|---|---|---|
| Wrong or missing argument | Shell quoting and option parser | Argument count, order, and values |
| File not found | CWD, relative path, and permissions | Actual CWD, resolved path, identity |
| Config differs between terminal and service | Launcher environment | Allowlisted values and setting sources |
| Program hangs indefinitely | `stdin`, EOF, and pipes | Handle type, input fixture, process state |
| Results mixed with error messages | `stdout`/`stderr` and redirection | Two separate output streams |
| Output appears late | Buffering and flushing | Destination, exit code, write timing |
| Pipeline hangs | Producer/consumer and pipe buffer | Read/write rates and process states |
| Wrong characters or parser failure | Encoding, newlines, and locale | Input encoding and newline convention |
| Output exists yet command failed | Exit status | Process and pipeline exit codes |

### 9.1. Quick Verification Order

When a run behaves unexpectedly, check in order:

1. Is the executable/package the right version?
2. Did the process receive the right arguments?
3. Is the effective environment correct?
4. Are the CWD and resolved paths correct?
5. Does `stdin` have data and terminate properly?
6. Are `stdout`/`stderr` connected to the right places?
7. Are exit status and errors recorded?
8. Do identity, permissions, and resource limits differ from the reference environment?

## 10. Common Misconceptions

| Misconception | Appropriate understanding |
|---|---|
| If the command line looks right, arguments must be right. | The shell processes quoting and escaping before creating the process. |
| Terminal environment equals service environment. | Launchers may supply different environments. |
| CWD is always the executable's directory. | The launcher determines CWD; relative paths typically resolve from CWD. |
| `stdout` is always a terminal. | `stdout` may be a file, pipe, or collector. |
| Having output means the process succeeded. | Must check exit status and `stderr`. |
| Printing the full environment helps debugging. | Can leak tokens, passwords, and sensitive data. |

## 11. Process Verification Checklist

Before comparing two runs, confirm:

1. Does the executable or package have the right version/build ID?
2. Which shell or launcher created the process?
3. Does the actual argument list have the right count, order, and values?
4. Have whitespace, quotes, Unicode characters, and empty arguments been checked?
5. Which environment variables are used and what are their effective values?
6. Are there any override sources from the service, container, or parent process?
7. Have secrets been kept out of logs and diagnostics?
8. What is the process's actual CWD?
9. From which base directory are relative paths resolved?
10. Do identity and permissions allow file access?
11. Is `stdin` a terminal, file, pipe, or EOF?
12. Where are `stdout` and `stderr` connected?
13. Does redirection properly separate results and errors?
14. Do encoding, newlines, and buffering affect the output?
15. What are the process and pipeline exit codes?
16. Have inputs, commands, and run conditions been saved as a reproduction recipe?

## 12. Practice Exercises

### Exercise 1 — Arguments with Spaces

Run a program with an argument containing spaces. Verify the argument count and values received by the process in a POSIX shell and PowerShell. Explain why quotes do not necessarily appear in the final value.

### Exercise 2 — Options Starting with a Hyphen

Pass a filename beginning with a hyphen. Check whether the parser supports an end-of-options separator or requires another way to pass the path.

### Exercise 3 — Environment Inheritance

Set `APP_MODE` to two different values and launch two new processes. Compare the environment each process receives. Explain why changing a variable in the shell does not automatically change an already-running process.

### Exercise 4 — Working Directory

Run the same executable from two different directories and pass the same relative path. Record CWD, the resolved path, and the file open outcome. Then re-run using an absolute path.

### Exercise 5 — stdin and EOF

Run the program once with interactive `stdin`, once with a file, and once with a pipe. Observe when the program terminates, how it handles EOF, and whether it waits indefinitely.

### Exercise 6 — stdout, stderr, and Exit Code

Produce one successful run and one controlled failing run. Redirect `stdout` and `stderr` to separate files, record exit codes, and explain why content can still appear on one stream even when the process fails.

### Exercise 7 — Stalled Pipeline

Build a pipeline with a producer emitting large amounts of data and a slow-reading consumer. Observe backpressure and describe how to identify which process is blocked. Do not use sensitive data.

### Exercise 8 — Reproducing a Failure Across Two Launchers

Run the same package from a terminal and from another launcher such as a service, scheduler, or IDE in a test environment. Compare arguments, environment, CWD, `stdin`/`stdout`/`stderr`, identity, and exit status. Write a reproduction recipe highlighting the difference that caused the outcome.

## 13. Conclusion

Command-line arguments, environment variables, current working directory, and standard streams are part of process launch conditions. They can vary across terminals, service managers, schedulers, IDEs, and containers even when the executable is identical. Reliable investigation requires checking the actual values received by the process, not just looking at the typed command line or intended configuration.

A reproducible run keeps the executable and input fixed, records arguments, environment, CWD, `stdin`/`stdout`/`stderr`, and exit status, and then varies one factor at a time to isolate the cause. Following this process turns many seemingly mysterious failures into observable, comparable, and verifiable input differences.
