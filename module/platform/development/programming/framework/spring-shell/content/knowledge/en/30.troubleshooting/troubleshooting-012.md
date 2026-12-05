# Scripts Stop, Continue, or Return Unexpected Exit Codes

When running a Spring Shell CLI inside a script, three separate outcomes must be verified: whether the command executed, whether subsequent lines kept running, and which exit code the Java process returned to the operating system. A command can print an error in the terminal yet exit with a success code; conversely, a script can stop at the right time yet have its exit code overwritten by a later command.

To locate the root cause, identify which layer determines the outcome:

1. Which runner Spring Shell selects and how it reads the command or script.
2. What status a command returns or what exception it throws.
3. How Spring Boot maps failures into the JVM process exit code.
4. How Bash, PowerShell, or Windows Command Prompt captures and propagates that exit code to subsequent steps.

## 1. Distinguish Three Layers of Status

Not every error message means the process failed. Distinguish:

| Layer | Value to Inspect | Meaning |
|---|---|---|
| Spring Shell command | Command result or `ExitStatus` | Whether the business command succeeded, failed syntax, or failed execution |
| Spring Shell script/runner | Whether subsequent lines run, whether the runner throws | How multiple commands are orchestrated |
| JVM process | Process exit code | Status code received by the OS and calling program |

By OS convention, `0` represents success and non-zero represents failure. An `ERROR` log line does not automatically make the process exit code non-zero; the application must translate the failure into an exit status and the runner must propagate it out of the process.

For example, a command may print `Project not found` and return normally. Unless it throws an exception or returns an error status per the runner's contract, the process can still terminate with a success exit code.

## 2. Identify the Spring Shell Runner by Version

Spring Shell has runners for interactive, non-interactive, and script modes. Runner selection rules changed across versions:

| Version | Default | How Commands/Scripts Run |
|---|---|---|
| 3.2.x | Interactive, non-interactive, and script runners are enabled by default | Can run REPL, argument commands, or script runner |
| 3.3.x–3.4.x | Only `NonInteractiveShellRunner` is enabled by default | Enable `spring.shell.interactive.enabled` or `spring.shell.script.enabled` when needed |
| 4.0.x | Interactive mode is enabled by default, even when command-line arguments are passed | Set `spring.shell.interactive.enabled=false` to execute arguments or scripts via the non-interactive runner |

For Spring Shell 3.3.x and 3.4.x, enable interactive and script runners in `application.yml`:

~~~yaml
spring:
  shell:
    interactive:
      enabled: true
    script:
      enabled: true
~~~

If you only want to run commands passed after the JAR name, use `NonInteractiveShellRunner`. If passing a file to `ScriptShellRunner` in 3.x, enable `spring.shell.script.enabled` and pass an argument beginning with `@`.

For Spring Shell 4, configure non-interactive mode:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
~~~

Then `NonInteractiveShellRunner` can run a single command or a script file prefixed with `@`. Without disabling interactive mode, the application can open a REPL and wait for input instead of running the command and exiting.

Do not infer the active runner solely from whether arguments were passed. Check `spring.shell.interactive.enabled`, `spring.shell.script.enabled`, and the actual Spring Shell version at runtime.

## 3. Distinguish the script Command from the @file Runner

Spring Shell offers two common ways to read multiple commands from a file. They differ in syntax and lifecycle.

### Using the script --file Command

The built-in `script` command reads a file and executes commands sequentially, one command per line:

~~~text
script --file /absolute/path/to/deploy.shell
~~~

Example `deploy.shell` file:

~~~text
// Prepare environment
login --profile production
project validate --all
project deploy --name api
report export --format json --output build/report.json
~~~

In Spring Shell 4.0.4 documentation, `script --file` accepts absolute paths or resource references such as `classpath:` and `file:`:

~~~text
script --file classpath:scripts/deploy.shell
script --file file:/opt/admin-cli/deploy.shell
~~~

Comment lines beginning with `//` are skipped. Each command must sit on a single line and use valid Spring Shell parser syntax.

### Using @file with a Runner

In Spring Shell 3.3.x–3.4.x, `ScriptShellRunner` looks for process arguments starting with `@` and treats the remainder as the script file path:

~~~bash
java --disable-@files -jar target/admin-cli.jar @deploy.shell
~~~

In Spring Shell 3.x, ensure `spring.shell.script.enabled=true`. In Spring Shell 4, `NonInteractiveShellRunner` supports running a `@`-prefixed script file when non-interactive mode is enabled:

~~~bash
java --disable-@files -jar target/admin-cli.jar @deploy.shell
~~~

`--disable-@files` is a Java launcher flag. Java also uses `@file` syntax for JVM argument files; this flag prevents Java from expanding `@deploy.shell` before Spring Shell receives the argument. Place it before `-jar`.

### Do Not Confuse the Two Invocation Forms

| Invocation | Who Reads the File | Purpose |
|---|---|---|
| `script --file deploy.shell` | Built-in `script` command | Run a file from within an active shell session |
| `java ... -jar app.jar @deploy.shell` | `ScriptShellRunner` in 3.x or `NonInteractiveShellRunner` in 4.x | Run a script non-interactively and exit |

If the `script` command reports not found, check whether built-in commands are packaged/registered. If `@file` fails to run, check the runner and properties for your exact version.

## 4. Understand Stop-or-Continue Behavior After Errors

Spring Shell documentation states that scripts run sequentially line by line, but do not generalize that into a guarantee equivalent to Bash `set -e` across every version and error type.

At least three distinct cases exist:

1. Command succeeds and returns status `0`: the script proceeds to the next line.
2. Command runs yet returns an error status or throws an exception: the runner may halt script execution and report failure.
3. The parser fails to parse a line, or the script file cannot be opened/read: the runner may handle this differently from exceptions thrown inside command bodies.

Because behavior depends on version and runner, test using a file containing a pre-error marker command, a failing command, and a post-error marker command. Do not rely on a single log line to assume whether subsequent lines executed.

### Create an Ordering Probe Script

Register three simple test commands:

~~~java
@ShellComponent
class ScriptProbeCommands {

    @ShellMethod("Marker before failure")
    public String probeBefore() {
        return "PROBE_BEFORE";
    }

    @ShellMethod("Intentionally fail")
    public void probeFail() {
        throw new IllegalStateException("PROBE_FAILURE");
    }

    @ShellMethod("Marker after failure")
    public String probeAfter() {
        return "PROBE_AFTER";
    }
}
~~~

Create `probe.shell`:

~~~text
probe-before
probe-fail
probe-after
~~~

Run the script using your version's exact runner. Then verify:

- Does `PROBE_BEFORE` appear?
- Does `PROBE_FAILURE` appear?
- Does `PROBE_AFTER` appear?
- What is the process exit code?

Repeat with a nonexistent command or syntax error line. The results separate parser errors from exceptions thrown by commands.

### Decide on a Continuation Policy

A workflow typically needs one of two policies:

| Policy | Desired Behavior | How to Implement |
|---|---|---|
| Fail-fast | Stop immediately on the first failed command | Check exit status after each command; skip next step on non-zero |
| Continue-and-report | Continue independent steps, summarize failures at the end | Wrap each step, record error codes, and return a non-zero aggregate code if any failed |

If the built-in script runner does not provide the policy required by operations, orchestrate each command from Bash/PowerShell or write a dedicated orchestration command. When continuing after failures, continue only independent steps and record every error; never swallow errors and exit `0`.

## 5. Exit Code Behavior Across Spring Shell Versions

### Spring Shell 3.4.x

The 3.4 docs specify default exit codes:

| Case | Default Code |
|---|---:|
| Option/command parsing error | `2` |
| General error | `1` |
| Success | `0` |

With programmatic command registration, you can map exceptions to exit codes via `withExitCode()`:

~~~java
CommandRegistration.builder()
        .command("project deploy")
        .withExitCode()
            .map(ProjectNotFoundException.class, 4)
            .map(ProjectPermissionException.class, 5)
            .and()
        .build();
~~~

The 3.4 documentation notes that exit codes cannot be customized via annotation-based configuration. If commands use annotations, inspect your active exception-handling mechanism and test real process exit codes rather than assuming builder mappings apply automatically.

### Spring Shell 4.x

In the new command model, commands return `ExitStatus` or throw an exception. `ExitStatus` holds a code and description:

~~~java
return new ExitStatus(4, "Project was not found");
~~~

`ExitStatusExceptionMapper` can translate exceptions into command statuses. In non-interactive runs, the runner wraps execution errors into an exception carrying the code so Spring Boot handles it at the application level.

Distinguish a command's `ExitStatus` from the OS process exit code. When scripts or CI depend on the JVM exit code, verify the real process via `Process.waitFor()` or `$LASTEXITCODE`.

### Important Note for Spring Shell 4.0.4

Spring Shell 4.0.2 fixed the general bug where the non-interactive runner always returned `0` even when a command failed. However, in Spring Shell 4.0.4 issue #1391 remains open regarding exit codes when a command fails to parse.

As confirmed by maintainers in that issue:

- When the parser throws an exception, the runner logs it and returns without propagating an error to Spring Boot.
- With `@file`, the script loop stops at the line that failed to parse.
- Because the runner returns normally, the process can exit `0` even though the script did not finish.
- Missing, unopenable, or unreadable script files can similarly result in exit code `0`.
- The built-in `script` command also delegates line-by-line execution to the non-interactive runner; parse errors may therefore be ignored and the script still report success in affected versions.

PR #1393 proposed wrapping these failures in `CommandExecutionException` to produce a non-zero exit code, but that PR remained Open and unmerged in 4.0.4. Therefore, test parse errors, missing files, and unreadable files on your exact target release. To ensure CI never treats a failed run as green, use a wrapper that pre-checks the file, validates commands, and inspects output afterward.

## 6. Diagnosing When a Script Stops Early

When a file executes up to one line and terminates, check in order:

1. Confirm the runner is enabled. For Spring Shell 3.3.x–3.4.x, check `spring.shell.script.enabled`; for 4.x, check `spring.shell.interactive.enabled=false` when running `@file`.
2. Confirm the file path is valid, readable, and uses the expected encoding.
3. Check the line immediately before the stop point for exceptions or parser errors.
4. Check whether comment lines start with `//` at the beginning of the line.
5. Inspect options, quotes, and values containing spaces.
6. Run the failing command standalone with the same arguments.
7. Re-run the script with pre/post marker commands to verify exactly whether the next line executes.
8. Check your Spring Shell version and release notes for fixed bugs or open issues.

In Spring Shell 4, you can enable debug mode while investigating:

~~~yaml
spring:
  shell:
    debug:
      enabled: true
~~~

Debug mode prints stack traces for execution errors in interactive mode. For non-interactive scripts, still inspect runner logs and the process exit code.

## 7. Diagnosing When a Script Continues Despite Command Errors

If later lines continue executing after a failed command:

- Check whether the command actually returned an error status or threw an exception, rather than merely printing an error string and returning normally.
- Check whether the script runner catches exceptions and continues.
- Separate command errors from parser errors; they may follow different code paths.
- Never assume `script --file` behaves like Bash `set -e`.
- If fail-fast is required, execute each command through a wrapper that checks return codes.

One safe pattern is running each step in its own process:

~~~bash
run_step() {
  local command_name="$1"
  shift

  if java -jar target/admin-cli.jar "$command_name" "$@"; then
    printf 'OK: %s\n' "$command_name"
  else
    local rc=$?
    printf 'FAILED: %s (exit=%s)\n' "$command_name" "$rc" >&2
    return "$rc"
  fi
}

run_step "project validate" --all || exit $?
run_step "project deploy" --name api || exit $?
run_step "report export" --format json --output build/report.json || exit $?
~~~

This wrapper makes fail-fast explicit: the next step runs only if the previous step exited `0`. This works well when each command is self-contained. If steps must share state inside one Spring context, use a dedicated orchestration command or a controlled script runner instead of restarting the JVM per step. If you want to continue after errors, record error codes and summarize at the end instead of swallowing failures with `|| true`.

## 8. Bash: Preserving Exit Status Properly

In Bash, `$?` holds the exit status of the most recently executed command. Capture it immediately after the command under test:

~~~bash
java -jar target/admin-cli.jar @deploy.shell
rc=$?

if [ "$rc" -ne 0 ]; then
  printf 'Spring Shell failed: exit=%s\n' "$rc" >&2
  exit "$rc"
fi

echo "Deploy completed"
~~~

Running another command before saving `$?` overwrites the original exit code. For instance, `java -jar ...; echo done` returns `echo`'s exit code, not Java's.

You can use an `if` statement to check without relying on `set -e`:

~~~bash
if java -jar target/admin-cli.jar project deploy --name api; then
  echo "Deploy completed"
else
  rc=$?
  echo "Deploy failed: $rc" >&2
  exit "$rc"
fi
~~~

### Using set -e and pipefail Properly

`set -e` causes Bash to exit when a command or pipeline fails in many contexts, but exceptions exist such as `if` conditions, `&&`/`||` lists, loops, and certain pipeline positions. Therefore, do not treat `set -e` as catching every error.

`pipefail` changes pipeline exit status so an upstream failure is not masked by the last command in the pipe:

~~~bash
set -euo pipefail

java -jar target/admin-cli.jar report export --format json |
  tee build/report.json
~~~

Without `pipefail`, the pipeline can return `0` if `tee` succeeds even when Java failed. When you need individual exit codes from each stage, save `PIPESTATUS` immediately after the pipeline:

~~~bash
java -jar target/admin-cli.jar report export --format json |
  tee build/report.json
statuses=("${PIPESTATUS[@]}")

cli_rc=${statuses[0]}
tee_rc=${statuses[1]}
if [ "$cli_rc" -ne 0 ]; then
  exit "$cli_rc"
fi
if [ "$tee_rc" -ne 0 ]; then
  exit "$tee_rc"
fi
~~~

Note: with `set -e`, a failing pipeline may cause the shell to exit before the lines reading `PIPESTATUS` run. When inspecting individual stage codes, place the pipeline inside `if` or temporarily disable `errexit` for that block and check explicitly.

## 9. PowerShell: Using LASTEXITCODE for Native Programs

When PowerShell invokes `java.exe`, the exit code is stored in `$LASTEXITCODE`. By default, a non-zero exit code does not raise a terminating exception for `catch`:

~~~powershell
& java -jar "target/admin-cli.jar" "@deploy.shell"
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    Write-Error "Spring Shell failed with exit code $rc"
    exit $rc
}

Write-Output "Deploy completed"
~~~

`$?` only indicates whether the previous operation succeeded or failed; `$LASTEXITCODE` holds the exact integer code from the native program. To report accurate error codes, read `$LASTEXITCODE` right after the Java command.

PowerShell 7.4 adds `$PSNativeCommandUseErrorActionPreference`. When enabled alongside `$ErrorActionPreference = 'Stop'`, non-zero native exit codes become PowerShell errors that `try/catch` can catch. Even so, checking `$LASTEXITCODE` explicitly remains more readable and portable across Windows PowerShell 5.1 and PowerShell 7.x.

## 10. Windows Command Prompt: Checking ERRORLEVEL

In `.bat` or `.cmd` scripts, check `ERRORLEVEL` immediately after running Java:

~~~bat
@echo off
java -jar target\admin-cli.jar @deploy.shell
set "rc=%ERRORLEVEL%"
if not "%rc%"=="0" exit /b %rc%

echo Deploy completed
~~~

You can also write:

~~~bat
if errorlevel 1 exit /b %ERRORLEVEL%
~~~

`if errorlevel N` evaluates true whenever the exit code is greater than or equal to `N`, not strictly equal to `N`. When matching a specific code exactly, use string comparison as in `if not "%rc%"=="0"`.

Inside a parenthesized block, `%ERRORLEVEL%` is expanded before any line in the block runs. When reading updated values inside a block, use delayed expansion with `!ERRORLEVEL!` or move the check outside the block.

## 11. Distinguishing Java's Exit Code from the Parent Script's Code

Common patterns that lose exit codes:

| Pattern | Problem |
|---|---|
| `java -jar app.jar; echo done` in Bash | Final code belongs to `echo` |
| `java -jar app.jar \| tee output.log` without `pipefail` | Pipeline may return `0` from `tee` |
| Calling Java in PowerShell and checking only `$?` | Lacks the exact numeric code in `$LASTEXITCODE` |
| Running Java in batch then running `echo` before reading `ERRORLEVEL` | Code may be overwritten by the subsequent command |
| `try/catch` in PowerShell without checking `$LASTEXITCODE` | Non-zero native exit codes do not trigger `catch` by default |
| `|| true` after Java command | Intentionally turns failure into success for the calling shell |

If you need to log after running while preserving the exit code:

~~~bash
java -jar target/admin-cli.jar @deploy.shell
rc=$?
printf 'Spring Shell exit code: %s\n' "$rc" >&2
exit "$rc"
~~~

Do not place `exit 0` at the end of a wrapper if an earlier command can fail.

## 12. Verifying with ProcessBuilder

To verify process exit codes independently of any interactive terminal, launch the JAR in a subprocess:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

Path outputFile = Path.of("build", "script-output.log");
Files.createDirectories(outputFile.getParent());

Process process = new ProcessBuilder(
        "java",
        "--disable-@files",
        "-jar",
        "target/admin-cli.jar",
        "@deploy.shell"
).redirectErrorStream(true)
 .redirectOutput(outputFile.toFile())
 .start();

boolean finished = process.waitFor(60, TimeUnit.SECONDS);
if (!finished) {
    process.destroyForcibly();
    throw new IllegalStateException("CLI timed out");
}

int exitCode = process.exitValue();
String output = Files.readString(outputFile, StandardCharsets.UTF_8);

if (exitCode != 0) {
    throw new IllegalStateException(
            "CLI failed with exit code " + exitCode + "\n" + output);
}
~~~

This example uses `redirectErrorStream(true)` to merge stdout and stderr into a file, preventing child process pipe buffers from filling up during long runs. If you need to inspect the two streams separately, redirect stdout and stderr to two separate files.

Write tests covering at least four cases: valid commands, command throwing an exception, malformed command syntax, and nonexistent script file. Each test should assert both output and `exitCode`.

## 13. Quick Diagnostic Matrix

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| App opens REPL instead of running script | Interactive runner is enabled | Check `spring.shell.interactive.enabled` |
| `@file` ignored in Spring Shell 3.4 | `ScriptShellRunner` not enabled | Check `spring.shell.script.enabled=true` |
| Java reads `@deploy.shell` before Spring Shell | Java launcher expands argument file | Add `--disable-@files` before `-jar` |
| First command runs but script stops at next command | Exception, parser error, or invalid line in file | Run the failing line standalone and check logs |
| Script continues after failed command | Runner/script policy continues; command may only print text | Use probe commands and check `ExitStatus`/exceptions |
| Script stops yet process exits `0` | Parser/file error logged then returned normally | Check Spring Shell 4.0.4 issue #1391 |
| All failed commands return `0` in 4.0.0–4.0.1 | Non-interactive runner bug | Upgrade to at least 4.0.2 and retest |
| Comment line stops script | Comment handling bug in early 4.0.x | Upgrade version and check release notes; comments must begin with `//` |
| Command fails yet Bash script reports success | `$?` overwritten or pipeline masks code | Capture code immediately; use `pipefail` where needed |
| PowerShell misses catch block | Native exit code is not a PowerShell terminating error | Inspect `$LASTEXITCODE` |
| Batch continues despite Java failure | `ERRORLEVEL` not checked | Save code and `exit /b` on non-zero |
| Script returns last command's code instead of first error | Wrapper did not preserve earlier failure code | Store first failing code and exit with it at the end |

## 14. Version Notes and Release Notes

When diagnosing exit codes, record the exact Spring Shell version:

- Spring Shell 3.3.x: only `NonInteractiveShellRunner` is enabled by default; `ScriptShellRunner` must be enabled with `spring.shell.script.enabled`.
- Spring Shell 3.4.x: documented defaults are `2` for option parse errors, `1` for general errors, and `0` for success.
- Spring Shell 4.0.0–4.0.1: contained a bug where the non-interactive runner always returned `0` in certain cases.
- Spring Shell 4.0.2: fixed the general always-`0` exit code bug and several script execution bugs.
- Spring Shell 4.0.4: added classpath reference support for the built-in `script` command; issue #1391 regarding parse errors and unreadable script files remains Open, with PR #1393 not yet merged.

If actual behavior differs from documentation, reproduce on your exact running patch version and consult release notes/issue trackers before writing workarounds.

## 15. Script Operations Checklist

Before placing a script into CI or cron, verify:

1. Spring Shell version and active runner are explicitly known.
2. Script runner is enabled with the right property for your version.
3. Script file exists, is readable, and is not mistaken for a Java argument file.
4. Script uses one-command-per-line syntax with `//` comments properly placed.
5. Both syntax errors and runtime execution failures have been tested individually.
6. Verified whether the script stops or continues after each type of error.
7. Process exit code is checked, not only log output.
8. Bash captures `$?` immediately; pipelines use `pipefail` where appropriate.
9. PowerShell checks `$LASTEXITCODE`.
10. Batch checks `ERRORLEVEL` before executing any subsequent command.
11. Wrappers do not overwrite failure codes with a logging statement or `exit 0`.
12. CI includes tests for malformed commands and missing script files.

## 16. Practice Exercise

Create a `release.shell` script with these steps:

~~~text
project validate --all
project package --profile production
project publish --repository internal
report release --format json --output build/release.json
~~~

Complete the following:

1. Run the script using `script --file` inside an interactive session.
2. Run the script using `@release.shell` in non-interactive mode.
3. Intentionally misspell the command name on the second line.
4. Intentionally make `project publish` throw an exception.
5. Record which lines ran, which lines were skipped, and the process exit code.
6. Re-run in Bash, PowerShell, or `cmd.exe` and confirm the wrapper propagates the error code properly.
7. Build one fail-fast wrapper and one continue-and-report wrapper.
8. Test the missing script file scenario.
9. Repeat on the exact Spring Shell version your application deploys.

After completing this exercise, you should be able to explain why a command logs an error, the script stops, and the process still exits `0`, as well as how to prevent CI from misreporting a failed run as a success.

## References

- [Spring Shell 3.3 – Execution and Shell Runners](https://docs.spring.io/spring-shell/reference/3.3/execution.html)
- [Spring Shell 3.4 – Exit Code Mappings](https://docs.spring.io/spring-shell/reference/3.4/commands/exceptionhandling/mappings.html)
- [Spring Shell 3.4 API – Script](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/commands/Script.html)
- [Spring Shell 3.4 API – ScriptShellRunner](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/jline/ScriptShellRunner.html)
- [Spring Shell 4.0.4 – Built-in Script Command](https://docs.spring.io/spring-shell/reference/commands/builtin/script.html)
- [Spring Shell 4.0.4 API – NonInteractiveShellRunner](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html)
- [Spring Shell – Releases](https://github.com/spring-projects/spring-shell/releases)
- [Spring Shell Issue #1391 – Wrong exit value when commands cannot be parsed](https://github.com/spring-projects/spring-shell/issues/1391)
- [Spring Shell PR #1393 – Fail with non-zero exit code when a command cannot be parsed](https://github.com/spring-projects/spring-shell/pull/1393)
- [Spring Boot 3.5 – SpringApplication Exit Code](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html)
- [Bash Reference Manual – Exit Status and set](https://www.gnu.org/software/bash/manual/bash.html)
- [Microsoft Learn – PowerShell Error Handling](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_error_handling)
- [Microsoft Learn – cmd.exe IF and ERRORLEVEL](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/if)