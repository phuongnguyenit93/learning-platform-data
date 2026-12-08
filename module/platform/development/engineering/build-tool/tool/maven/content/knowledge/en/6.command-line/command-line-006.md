# Batch Mode, Reducing Download Logs, and Saving Logs to a File in Maven

## 1. The Real Problem: Running Maven Reliably and Keeping Logs Readable

When running Maven from the terminal, three distinct needs commonly arise:

1. **Automated execution without waiting for user input**: especially in CI/CD, containers, and pre-commit verification scripts.
2. **Keeping logs readable**: Maven can display download progress for every dependency and plugin; in a terminal or CI, those progress lines make logs long and hard to search for errors.
3. **Preserving build evidence**: when a job fails, the development team needs to reopen the full log after the process has finished.

Apache Maven directly supports three command-line options:

```text
-B,   --batch-mode            Run non-interactively
-ntp, --no-transfer-progress  Hide artifact download/upload progress
-l,   --log-file <file>       Write Maven output to a file
```

They can be combined:

```bash
mvn -B -ntp -l build-logs/verify.log clean verify
```

The example command uses a Maven project with a `pom.xml` and assumes the **`build-logs` directory already exists**. Maven executes the build phases up to `verify` in batch mode; artifact transfer progress is hidden; build output is written to `build-logs/verify.log`.

**The three flags solve three independent problems.** `-B` does not turn off all logging. `-ntp` does not stop downloading dependencies. `-l` does not guarantee that the build succeeds.

## 2. General Structure of a Maven Command

A common way to read a command:

```text
mvn [options] [lifecycle-phase/goal]
```

Examples:

```bash
mvn -B -ntp clean test
mvn --batch-mode --no-transfer-progress verify
mvn -B -ntp --log-file build-logs/maven.log package
```

- `mvn` is the Maven launcher installed on the machine.
- `-B`, `-ntp`, and `-l` are **Maven CLI options**, not goals.
- `clean`, `test`, `verify`, and `package` are the requested build lifecycle phases. In `clean test`, Maven runs the clean lifecycle and then the default lifecycle up to the test phase.
- `--log-file` and `-l` are the long and short forms of the same option. The file path must immediately follow the flag.

If the repository provides a **Maven Wrapper**, use `./mvnw` on Linux/macOS or `.\mvnw.cmd` on PowerShell/Windows instead of `mvn`. Wrapper aligns the Maven version between local machines and CI; the CLI options discussed here are still forwarded to the launched Maven process.

**Before running**, open the terminal in the directory containing `pom.xml`, or specify the POM explicitly with `-f` if needed. For example, `mvn -f project/pom.xml -B -ntp validate`. Do not run commands from an arbitrary directory assuming Maven will locate the right project on its own.

## 3. Batch Mode: `-B` and `--batch-mode`

`-B` instructs Maven to run in **non-interactive/batch mode**. This is especially important when scripts are executed by CI runners with no human available to answer prompts.

```bash
mvn -B clean verify
```

Main effects:

- Maven runs in **non-interactive** mode; Maven operations that require user input cannot wait for an interactive prompt.
- Automation stability improves because jobs will not hang waiting for input.
- In Maven 3.9.x, batch mode also **disables color output by default** on Maven's side, keeping CI/file logs free of ANSI color escape sequences.
- The build still emits `INFO`, `WARNING`, and `ERROR` messages at normal log levels; to hide transfer progress, also pass `-ntp`.

**Important limitation:** `-B` does not make every plugin or subprocess non-interactive. If a plugin, test, or invoked tool demands a password, answer, or confirmation on its own, it may still fail or block waiting for input. Configure those steps non-interactively using environment variables/secrets and the tool's official options.

Maven also does not skip tests just because `-B` is set. For example, `mvn -B verify` still runs the steps and tests defined by the lifecycle, POM, and project plugins.

### When Should You Use `-B`?

| Scenario | Should You Use It? | Reason |
| --- | --- | --- |
| Automated CI/CD | Yes | Avoids interactive dependencies; cleaner logs |
| Build scripts inside containers | Yes | Easier to control outcomes without an interactive terminal |
| Daily commands on a developer workstation | Optional | Useful when you want behavior matching CI |
| Goal requiring input from a custom plugin | Not enough by itself | Must configure the plugin/process not to prompt |

## 4. Reducing Transfer Logs: `-ntp` and `--no-transfer-progress`

Maven frequently downloads plugins, dependencies, metadata, or uploads artifacts to repositories. In Maven versions supporting this option, transfers can print byte/percentage progress updates, making CI logs long and repetitive.

Use:

```bash
mvn -ntp clean verify
```

Or:

```bash
mvn --no-transfer-progress clean verify
```

`-ntp` **suppresses transfer progress display** during downloads or uploads. It does **not**:
- prevent Maven from accessing the network;
- switch to offline mode;
- skip downloading missing dependencies or plugins;
- turn off errors, warnings, or regular build messages;
- guarantee faster test execution.

When an offline build is needed, Maven provides a separate option `-o`/`--offline`. Offline mode only works when the local cache already holds all build components; it fails if any artifact is missing. **Do not confuse `-ntp` with `-o`.**

Example running Maven with standard build logs and no download progress bars:

```bash
mvn -B -ntp clean verify
```

This is a sensible choice for many CI jobs because it preserves `INFO`, `WARNING`, and `ERROR` lines for investigation.

### Distinguishing `-ntp` from `-q` and `-X`

| Option | Purpose | Impact on Diagnostic Info |
| --- | --- | --- |
| `-ntp` / `--no-transfer-progress` | Hide download/upload progress | Preserves normal build logs |
| `-q` / `--quiet` | Heavily reduce logs, mostly leaving errors | May omit context, phase summaries, and build progress |
| `-e` / `--errors` | Show detailed execution errors | Helpful when error stack traces are needed |
| `-X` / `--debug` | Enable verbose debug logging | Large logs; may contain sensitive data or internal configuration |

Usually, **start with `-B -ntp`**, and only use `-q` when minimal logging is truly needed. When investigating tricky failures, drop `-q` and consider `-e` or `-X` for a controlled diagnostic run.

## 5. Saving Logs to a File with `-l` / `--log-file`

The Maven CLI option `-l` accepts a **log file path**:

```bash
mvn -B -ntp -l build-logs/verify.log clean verify
```

Equivalent:

```bash
mvn --batch-mode --no-transfer-progress --log-file build-logs/verify.log clean verify
```

Per the Maven CLI reference, `--log-file` redirects **build output** to a file and disables colored Maven output. In Maven 3.9.x implementations, CLI handling redirects both stdout and stderr of the Maven process to the specified file; as a result, the terminal no longer displays ordinary Maven log lines after redirection.

Points to note:

- `build-logs/verify.log` is a **file path**; Maven can create/overwrite the file, but **do not expect Maven to create every parent directory automatically**. Create `build-logs` first.
- Running multiple times with the same filename can **overwrite** older log contents. Use per-job/per-build names when history must be kept.
- Do not write under `target/` if the command includes the `clean` phase: `mvn clean` can delete the entire `target` directory while the process is running, losing or corrupting the already-opened log file.
- `-l` is the **Maven process's** logging mechanism. Output emitted by the shell, launcher, CI runner, or external tools **before Maven starts** may not appear in the file.
- A generated log file **does not prove the build succeeded**; always check the exit code and result message.

### Linux/macOS Example with Installed Maven

```bash
mkdir -p build-logs
mvn -B -ntp --log-file build-logs/verify.log clean verify
```

View the end of the file after running:

```bash
tail -n 60 build-logs/verify.log
```

If using a committed Wrapper in the project:

```bash
mkdir -p build-logs
./mvnw -B -ntp -l build-logs/verify.log clean verify
```

Do not combine `> build-logs/verify.log 2>&1` on the same command that already uses `-l`, because two mechanisms writing to the same file can produce unpredictable output.

### Windows PowerShell Example with Maven Wrapper

```powershell
New-Item -ItemType Directory -Force -Path .\build-logs | Out-Null
.\mvnw.cmd -B -ntp --log-file .\build-logs\verify.log clean verify
$exitCode = $LASTEXITCODE

Get-Content .\build-logs\verify.log -Tail 60
Write-Host "Maven exit code: $exitCode"
```

This example assumes `mvnw.cmd` is at the project root. In PowerShell, `$LASTEXITCODE` holds the exit code of the last native program executed; capture it immediately after the Maven command, before running another native program that might overwrite it.

If not using Wrapper, replace `.\mvnw.cmd` with `mvn` (or `mvn.cmd` matching `PATH`). If `Get-Content` reports the file is missing, check the path, write permissions, and startup failures before assuming Maven produced no logs.

## 6. Alternative: Redirecting stdout and stderr Using the Shell

Maven provides `-l`, while the shell can also capture the output of any program.

Bash example (Linux/macOS), **without using `-l`**:

```bash
mkdir -p build-logs
./mvnw -B -ntp clean verify > build-logs/verify.log 2>&1
```

Exact explanation:
- `> build-logs/verify.log` redirects **stdout (file descriptor 1)** to the file, replacing prior contents.
- `2>&1` redirects **stderr (file descriptor 2)** to wherever stdout is currently pointing.
- Order matters: `> file 2>&1` is the standard idiom to combine both streams of a command into **one file**.
- `>> file 2>&1` **appends** instead of overwriting; useful for concatenating logs, though multiple builds can mix together without headers/identifiers.
- The command still returns Maven's exit code; redirection does not turn a failure into success.

With `-l`, Maven handles log output itself. With shell redirection, the shell manages the process streams. Both approaches are useful; pick **one primary mechanism** suited to your script.

### Viewing on Screen While Saving to a File: `tee`

If logs must appear in the CI console **and** be saved as a downloadable file, use `tee` in Bash:

```bash
mkdir -p build-logs
set -o pipefail
./mvnw -B -ntp clean verify 2>&1 | tee build-logs/verify.log
```

- `2>&1` merges stderr into stdout.
- `tee` copies the stream to the screen and writes it to the file.
- `set -o pipefail` makes the pipeline report failure if Maven fails, instead of returning only `tee`'s exit code. This line targets **Bash and shells supporting `pipefail`**, not universal POSIX `sh` syntax.

In Bash-based CI scripts, this is a solid pattern for live console output alongside a log artifact. **Do not omit `pipefail`** if the pipeline status must reflect Maven errors. In PowerShell, `Tee-Object` can be used, though native exit code handling requires care; `--log-file` is often simpler for file logging and diagnostics.

## 7. A Small Self-Verifiable Practice Lab

The lab below focuses on the CLI, so only a basic POM is needed. Create a directory `maven-cli-log-demo` and `pom.xml` as follows:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>maven-cli-log-demo</artifactId>
    <version>1.0.0</version>
</project>
```

Open a terminal in this directory. To test POM parsing, **no Java source is required**: the `validate` phase only needs a valid Maven model.

Step 1 — Standard run:

```bash
mvn validate
```

Step 2 — Enable batch mode and hide transfer progress:

```bash
mvn -B -ntp validate
```

Step 3 — Save output to a file:

```bash
mkdir -p build-logs
mvn -B -ntp -l build-logs/validate.log validate
```

Step 4 — Open the file to inspect its contents:

```bash
cat build-logs/validate.log
```

In a working Maven environment, the log typically contains project information, goals/phases, and the build result. **Do not assume line counts, timings, or exact messages are always identical** because they vary by Maven version, plugins, cache, OS, and installation. If plugins must be downloaded on the first run, network access is still needed even with `-ntp`.

Step 5 — Try a failure case: intentionally run a non-existent goal (on this practice project only), for example:

```bash
mvn -B -ntp --log-file build-logs/failure.log definitely-not-a-goal
```

This command is expected to fail due to an invalid goal/phase request. Verify a **non-zero exit code** and open `build-logs/failure.log` to read the exact cause. Do not try to guess the full exception text in advance.

**Self-check takeaway:** `-B` keeps Maven non-interactive; `-ntp` suppresses artifact transfer progress when transfers occur; `-l` writes logs to a file you can inspect afterward; errors still cause Maven to return a failing exit code.

## 8. Preserving Success/Failure Status in Scripts and CI

An existing log file can contain **BUILD FAILURE**. Therefore, CI must check the exit code rather than merely checking whether the file exists.

Standard Maven CLI convention: **exit code 0** means build succeeded; **non-zero exit code** means build failed or could not complete as requested.

### Bash: Save Logs and Return the True Error Code

Example Bash script invoked by CI:

```bash
#!/usr/bin/env bash
set -euo pipefail
mkdir -p build-logs

if ./mvnw -B -ntp --log-file build-logs/verify.log clean verify; then
  echo "Maven build completed successfully"
else
  exit_code=$?
  echo "Maven build failed (exit=$exit_code); inspect build-logs/verify.log" >&2
  exit "$exit_code"
fi
```

Using `if ...; then ... else ...` lets you capture the exit code even when `set -e` is enabled. This example requires Maven Wrapper and a Bash environment; if the project lacks Wrapper, use installed `mvn`.

### PowerShell: Save Logs and Propagate Errors to CI

```powershell
New-Item -ItemType Directory -Force -Path .\build-logs | Out-Null
.\mvnw.cmd -B -ntp -l .\build-logs\verify.log clean verify
$exitCode = $LASTEXITCODE

if ($exitCode -ne 0) {
    Write-Error "Maven build failed. See build-logs\verify.log"
    exit $exitCode
}
Write-Host "Maven build succeeded"
```

In CI, place these commands in the appropriate job/step. Log upload and storage mechanisms differ across CI platforms, and **files should only be published as build artifacts with proper access controls and retention policies**.

### Avoid Suppressing Failures

Do not use `-fn`/`--fail-never` to "make CI green": that option can stop Maven from returning an error when modules fail. If you need to build other modules and report an overall failure, examine `-fae`/`--fail-at-end` and verify proper failure reporting. Failure-policy options are separate from `-B`, `-ntp`, and `-l`.

## 9. What Should a Useful Log Contain? How Should Files Be Managed?

An actionable log should answer:

1. **Which project/module was built?** Look for project names, paths, or reactor summary info in the log.
2. **Which phase/goal ran?** Such as `clean verify` or `test`.
3. **How did the build succeed or fail?** Check the exit code and Maven summary line, if present.
4. **What was the first error?** On failure, trace the `ERROR` section and nearby root cause message, not just the final line.
5. **Which Maven/Java version ran?** For environment issues, run `mvn -version` or `./mvnw -version` as a separate diagnostic step.

A practical log layout convention:

```text
project-root/
├── pom.xml
├── mvnw
├── mvnw.cmd
├── build-logs/
│   ├── validate.log
│   ├── verify.log
│   └── verify-debug.log
└── target/
```

**This tree is illustrative**; log files only appear when you run the corresponding commands. Keep the log directory separate from `target` if the build includes `clean`; consider storing logs outside the workspace in CI.

If logs are only local artifacts, add them to the project's `.gitignore`:

```gitignore
/build-logs/
```

Logs are operational data that may contain internal repository URLs, machine paths, exception stack traces, usernames, or test/plugin output. Do not randomly commit logs to Git; when sharing in CI, set appropriate access permissions and retention limits.

### Keep Log Files Separate Per Run

Because writing to the same path overwrites the previous run's contents, avoid having concurrent jobs write to the same `build-logs/verify.log`. Each job should use a **unique path**: include a CI-provided build ID or job name after sanitizing it for filenames, or write to a job-specific directory. To retain multiple versions over time, use CI artifact/log retention features instead of letting logs accumulate indefinitely in the repository.

## 10. Troubleshooting When Using `-B`, `-ntp`, and `-l`

| Symptom | Possible Cause | Verification and Fix |
| --- | --- | --- |
| CI hangs despite `-B` | A plugin, test, or subprocess prompts for input on its own | Check what the process is waiting for; configure plugin/secrets non-interactively |
| Logs still have many dependency download lines | `-ntp` only hides **progress**, not all download info messages | Keep `-ntp` and evaluate actual log volume before considering `-q` |
| Maven cannot find dependencies offline | `-o` was used without a populated cache | Allow repository downloads in an appropriate build; `-ntp` does not enable offline mode |
| Cannot create `build-logs/verify.log` | Parent directory does not exist or lacks write permission | Create the directory, check permissions/path; avoid folders wiped by `clean` |
| No Maven output visible in console | `-l` redirects output to a file | Open the log after the build, or use `tee` if both are needed |
| Logs disappear during `mvn clean` | Log was placed inside `target` and clean deleted `target` | Move logs outside `target` |
| CI passes even though log reports failure | `tee` pipeline lacked `pipefail`, or script swallowed error code | Check Maven's exit code; enable `pipefail` in Bash pipelines |
| Important error context is missing | `-q` was used, or only the last few lines were kept | Remove `-q` and keep full logs; add `-e`/`-X` when needed |
| Log file is huge or contains sensitive data | `-X`, verbose tests, or tools printing secrets | Reduce debug logging, redact sensitive data, restrict sharing and retention |
| Logs from multiple builds mix together | Multiple jobs write to one file or append carelessly | Use unique filenames per run/job and enforce retention limits |

### Systematic Investigation Workflow

When a CI build fails, it is usually best to:

1. Verify whether the command ran `mvn` or Maven Wrapper, in the right directory with the POM, and with the right JDK.
2. Check the **exit code** of the command or pipeline.
3. Open the log file produced by `-l` or `tee`; search for `[ERROR]`, `BUILD FAILURE`, and preceding lines.
4. If messages are too brief, remove `-q`. Rerun with `-e` for stack traces, or `-X` when deep debugging is genuinely required.
5. If suspecting network, proxy, or repository errors, inspect HTTP/TLS messages and `settings.xml`; `-ntp` never makes dependencies vanish or forces offline mode.
6. After fixing, rerun the normal build with `-B -ntp` and verify both the exit code and the new log.

## 11. Commands Worth Remembering

| Need | Command |
| --- | --- |
| Run tests in batch mode with reduced transfer logs | `mvn -B -ntp test` |
| Verify with Wrapper on Linux/macOS | `./mvnw -B -ntp clean verify` |
| Verify with Wrapper on Windows | `.\mvnw.cmd -B -ntp clean verify` |
| Save all Maven build output | `mvn -B -ntp -l build-logs/verify.log clean verify` |
| Validate POM config and save log | `mvn -B -ntp --log-file build-logs/validate.log validate` |
| Show detailed error stack traces | `mvn -B -ntp -e verify` |
| Deep debug after a failure | `mvn -B -ntp -X verify` |
| Save to file and display in Bash console | `set -o pipefail` then `./mvnw -B -ntp verify 2>&1 | tee build-logs/verify.log` |

On the two lines using `build-logs/`, **create the parent directory before running**. The last line uses the Bash pipe symbol `|` (replace with a literal `|` when running) to describe a pipeline; when executing, use the complete `tee` block shown in section 6.

**Core knowledge:** `-B` defines **how Maven interacts**; `-ntp` defines **how artifact transfer progress is displayed**; `-l` defines **where output is saved**. Combining these flags properly keeps Maven jobs automated, logs concise, and failure evidence preserved; exit code remains the primary signal for CI to decide success or failure.

## Official References

- [Apache Maven 3.9.x — CLI Options Reference](https://maven.apache.org/ref/3.9.16/maven-embedder/cli.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven Wrapper](https://maven.apache.org/tools/wrapper/)
