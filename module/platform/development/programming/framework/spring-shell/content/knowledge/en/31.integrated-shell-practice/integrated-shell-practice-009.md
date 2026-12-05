# Running Non-Interactively with Consistent Exit Codes

A CLI is often invoked from a terminal, deployment script, or CI pipeline. Those environments need to know whether a command succeeded or failed in order to decide the next step. On-screen messages are not enough for automation; the process must return a stable, meaningful exit code.

In this practice exercise, we build a catalog import CLI using Spring Shell 3.4.3. The command runs non-interactively, validates input, invokes the business service, prints output, and returns exit codes following a consistent convention. At the end, we verify actual exit codes from Bash, PowerShell, and Docker.

## 1. Expected Outcome

After this practice exercise, you can:

- Run a Spring Shell command from application arguments without opening a prompt.
- Distinguish displayed output from process exit codes.
- Map syntax errors, data errors, and external dependency errors to stable codes.
- Propagate exit codes through Spring Shell and Spring Boot to the operating system.
- Write scripts that inspect exit codes and stop when a step fails.
- Verify behavior by running the JAR as a standalone process.

## 2. Understanding the Non-Interactive Execution Flow

In non-interactive mode, the caller passes the command name and options at launch time:

```bash
java -jar catalog-cli.jar catalog import --file fixtures/catalog.csv
```

Spring Shell starts the application context, selects `NonInteractiveShellRunner`, parses the command line, executes the command, and exits. A command's exit code is meaningful in this mode. When running interactively, the shell keeps waiting for the next command, so one command's exit status does not terminate the process at that moment.

Starting from Spring Shell 3.3.x, only `NonInteractiveShellRunner` is enabled by default. You can enable or disable runners via `spring.shell.interactive.enabled`, `spring.shell.noninteractive.enabled`, and `spring.shell.script.enabled`. <Link url="https://docs.spring.io/spring-shell/reference/3.3/execution.html" title="Execution and Shell Runners — Spring Shell 3.3"/>.

## 3. Designing the Exit Code Contract

Exit codes are part of the CLI's public interface. Define a small table, keep meanings consistent across versions, and document it in operations guides.

| Code | Meaning | Example |
| ---: | --- | --- |
| `0` | Success | Catalog imported completely |
| `1` | Unexpected execution error | Uncategorized internal error |
| `2` | Syntax or option error | Missing required option, unknown option |
| `3` | Invalid input data | Malformed CSV or missing column |
| `4` | Resource not found | Input file does not exist |
| `5` | External dependency unavailable | Catalog API or database unreachable |

Spring Shell has default codes: option parsing errors return `2`, general errors return `1`, and successful commands return `0`. Codes `3`, `4`, and `5` in this exercise are application conventions. <Link url="https://docs.spring.io/spring-shell/reference/3.4/commands/exceptionhandling/mappings.html" title="Exit Code Mappings — Spring Shell 3.4"/>.

Keep codes within `0–255` so they work cleanly with shells and Unix tools. Never use negative codes, never reuse one code for unrelated failures, and never return `0` when the command merely prints a failure message.

## 4. Configuring the Non-Interactive Runner

In `application.yml`, explicitly declare the CLI's execution mode:

```yaml
spring:
  main:
    banner-mode: off
  shell:
    interactive:
      enabled: false
    noninteractive:
      enabled: true
    script:
      enabled: false

logging:
  level:
    root: WARN
```

Disabling the banner and lowering startup logging keeps command output clean, especially when a script needs to parse output. In development environments, you can use another profile to enable verbose logs.

If you need to execute a file containing multiple commands, you can enable `spring.shell.script.enabled` and pass `@file.commands`. However, for pipelines that need to know exactly which command failed, run each command as its own process or have an external script check the exit code after each step. Do not assume an internal script file will aggregate exit codes according to your pipeline's specific policy.

## 5. Declaring an Application Exit Code Enum

Create an enum so all business layers share the same set of codes:

```java
public enum CliExitCode {

    SUCCESS(0),
    GENERAL_ERROR(1),
    USAGE_ERROR(2),
    VALIDATION_ERROR(3),
    NOT_FOUND(4),
    DEPENDENCY_UNAVAILABLE(5);

    private final int value;

    CliExitCode(int value) {
        this.value = value;
    }

    public int value() {
        return value;
    }
}
```

A successful command does not need to throw an exception or return `SUCCESS`; Spring Shell defaults to `0` when no error occurs. The enum primarily defines the application's error codes.

## 6. Creating an Exception Carrying Business Error Codes

Do not scatter raw numbers `3`, `4`, `5` across commands and services. Create a dedicated exception carrying `CliExitCode`:

```java
public final class CliFailure extends RuntimeException {

    private final CliExitCode exitCode;

    public CliFailure(CliExitCode exitCode, String message) {
        super(message);
        this.exitCode = exitCode;
    }

    public CliExitCode exitCode() {
        return exitCode;
    }

    public static CliFailure invalidData(String message) {
        return new CliFailure(CliExitCode.VALIDATION_ERROR, message);
    }

    public static CliFailure notFound(String message) {
        return new CliFailure(CliExitCode.NOT_FOUND, message);
    }

    public static CliFailure dependencyUnavailable(String message) {
        return new CliFailure(
                CliExitCode.DEPENDENCY_UNAVAILABLE, message);
    }
}
```

Business services simply throw meaningful exceptions:

```java
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.stereotype.Service;

@Service
public class CatalogImportService {

    private final CatalogRepository catalogRepository;

    public CatalogImportService(CatalogRepository catalogRepository) {
        this.catalogRepository = catalogRepository;
    }

    public ImportSummary importCsv(Path file) {
        if (!Files.exists(file)) {
            throw CliFailure.notFound(
                    "File not found: " + file.getFileName());
        }

        if (!Files.isRegularFile(file)) {
            throw CliFailure.invalidData(
                    "Input path is not a regular file");
        }

        try {
            return catalogRepository.importCsv(file);
        }
        catch (IllegalArgumentException ex) {
            throw CliFailure.invalidData(
                    "Invalid CSV content: " + ex.getMessage());
        }
        catch (CatalogApiUnavailableException ex) {
            throw CliFailure.dependencyUnavailable(
                    "Catalog service is currently unavailable");
        }
    }
}
```

CatalogRepository, ImportSummary, and CatalogApiUnavailableException are application types. The CSV adapter can return ImportSummary and throw CatalogApiUnavailableException when the target API is unreachable. Example adapter contract:

```java
public interface CatalogRepository {
    ImportSummary importCsv(Path file)
            throws CatalogApiUnavailableException;
}

public final class CatalogApiUnavailableException extends Exception {
    public CatalogApiUnavailableException(String message) {
        super(message);
    }
}
```

Do not catch every Exception and convert it into a data error; programming bugs or unknown errors must remain general errors so Spring Shell handles them with code 1.

Example result type:

```java
public record ImportSummary(int importedCount) {
}
```

## 7. Mapping Exceptions to Messages and Exit Codes

In Spring Shell 3.4, an `@ExceptionResolver` method inside a `@ShellComponent` class can return `CommandHandlingResult`. This result contains both the display message and the exit code:

```java
import java.nio.file.Path;

import org.springframework.shell.command.CommandHandlingResult;
import org.springframework.shell.command.annotation.ExceptionResolver;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class CatalogCommands {

    private final CatalogImportService importService;

    public CatalogCommands(CatalogImportService importService) {
        this.importService = importService;
    }

    @ShellMethod(
            key = "catalog import",
            value = "Import catalog from a CSV file")
    public String importCatalog(
            @ShellOption(value = "--file") String file) {

        ImportSummary summary =
                importService.importCsv(Path.of(file));
        return "Imported " + summary.importedCount() + " records.";
    }

    @ExceptionResolver
    public CommandHandlingResult handleCliFailure(CliFailure failure) {
        return CommandHandlingResult.of(
                "Error: " + failure.getMessage(),
                failure.exitCode().value());
    }
}
```

`ImportSummary.importedCount()` is the accessor of the application-defined record or DTO.

Key points to remember:

- A `String` returned by a command is display output, not an exit code.
- `CommandHandlingResult.of(message, code)` supplies both the message and the exit code.
- An `@ExceptionResolver` returning a plain `String` uses the default code `1`; to return another code, use `CommandHandlingResult` or `@ExitCode`.
- A resolver on a command class handles exceptions from methods in that component. Unhandled exceptions fall through to the default resolver.

See [Exception Resolving](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/resolving.html) and [@ExceptionResolver](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/annotation.html).

## 8. Propagating the Exit Code Out of the JVM

Spring Shell integrates its exit code mechanism with Spring Boot. When launching the application as a packaged CLI, retrieve the code from `SpringApplication.exit(context)` and pass it to the operating system via `System.exit(...)`:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.ConfigurableApplicationContext;

@SpringBootApplication
public class CatalogCliApplication {

    public static void main(String[] args) {
        ConfigurableApplicationContext context =
                SpringApplication.run(CatalogCliApplication.class, args);

        int exitCode = SpringApplication.exit(context);
        System.exit(exitCode);
    }
}
```

Spring Boot collects codes from `ExitCodeGenerator` beans and mapped exceptions. `SpringApplication.exit(context)` executes context shutdown hooks and returns the code; `System.exit(exitCode)` turns that code into the process exit status observed by the shell or CI. <Link url="https://docs.spring.io/spring-boot/3.4/reference/features/spring-application.html" title="Application Exit — Spring Boot 3.4"/>.

Do not call `System.exit()` from a command or service. If a command calls it directly, it can terminate the JVM before Spring closes the context, releases resources, or flushes logs. Keep process termination in the `main` entry point.

## 9. Running a Single Command Directly

After packaging the JAR, run the command with application arguments placed after the JAR name:

```bash
java -jar catalog-cli.jar catalog import --file fixtures/catalog.csv
```

PowerShell example:

```powershell
java -jar .\catalog-cli.jar catalog import --file .\fixtures\catalog.csv
$exitCode = $LASTEXITCODE
Write-Host "CLI exit code: $exitCode"
```

To select Spring Boot profiles or configuration, prefer environment variables or config files. Keep application arguments after the JAR clear so Spring Shell recognizes the command and options.

## 10. Checking Exit Codes in Bash

In Bash, `$?` holds the exit code of the most recently executed command. Read it immediately after the command under test because any subsequent command overwrites it.

Example:

```bash
java -jar catalog-cli.jar catalog import --file fixtures/catalog.csv
exit_code=$?

if [ "$exit_code" -eq 0 ]; then
  echo "Import completed"
else
  echo "Import failed with exit code $exit_code" >&2
  exit "$exit_code"
fi
```

You can write a helper to verify multiple scenarios:

```bash
#!/usr/bin/env bash
set -u

expect_code() {
  expected="$1"
  shift

  if java -jar catalog-cli.jar "$@"; then
    actual=0
  else
    actual=$?
  fi

  if [ "$actual" -ne "$expected" ]; then
    echo "Expected $expected, received $actual: $*" >&2
    exit 99
  fi
}

expect_code 0 catalog import --file fixtures/valid.csv
expect_code 3 catalog import --file fixtures/invalid.csv
expect_code 4 catalog import --file fixtures/missing.csv
expect_code 2 catalog import --unknown-option
```

The script returns `99` if the actual result does not match expectations. This is the test script's code, not a CLI business error code.

## 11. Checking Exit Codes in PowerShell

PowerShell stores the exit code of the last native process in `$LASTEXITCODE`. Capture this value immediately after running Java:

```powershell
java -jar .\catalog-cli.jar catalog import --file .\fixtures\catalog.csv
$exitCode = $LASTEXITCODE

if ($exitCode -ne 0) {
    Write-Error "Catalog import failed with code $exitCode"
    exit $exitCode
}

Write-Host "Catalog import completed"
```

When running multiple steps, check `$LASTEXITCODE` after each process. Do not inspect it after another PowerShell command has run, as by then it may no longer hold the Spring Shell command's exit code.

## 12. Running in Docker and CI Pipelines

With a Docker image using Java as its entry point:

```dockerfile
FROM eclipse-temurin:17-jre
WORKDIR /app
COPY target/catalog-cli.jar /app/catalog-cli.jar
ENTRYPOINT ["java", "-jar", "/app/catalog-cli.jar"]
```

Run the command:

```bash
docker run --rm \
  -v "$PWD/fixtures:/data:ro" \
  catalog-cli:latest \
  catalog import --file /data/catalog.csv
```

`docker run` returns the exit code of the container's main process. Therefore, if Java returns `4`, the script invoking Docker also receives `4`.

In a CI pipeline, use non-interactive mode and verify exit codes after every step:

```bash
set -euo pipefail

java -jar catalog-cli.jar catalog validate --file fixtures/catalog.csv
java -jar catalog-cli.jar catalog import --file fixtures/catalog.csv
java -jar catalog-cli.jar catalog report
```

With `set -e`, the script stops whenever any command returns a non-zero code. This prevents the pipeline from running the next step when data validation or import fails.

Do not enable the interactive runner in jobs without a TTY and do not prompt for user confirmation. When multiple steps are needed, let the CI script orchestrate separate invocations and inspect each step's exit code.

## 13. Keeping Output Clear for Humans and Machines

Command output and exit codes serve two different purposes. Operators need understandable messages; scripts need machine-readable codes.

| Scenario | Suggested Output | Exit Code |
| --- | --- | ---: |
| Successful import | `Imported 12 records.` | `0` |
| Malformed CSV | `Error: Missing column product_id.` | `3` |
| File not found | `Error: File not found: catalog.csv.` | `4` |
| Catalog API unavailable | `Error: Catalog service is currently unavailable.` | `5` |
| Internal error | Generic message and correlation ID | `1` |

Never include stack traces, credentials, or URLs containing tokens in public output. Write technical details to logs with a correlation ID for operators to look up. If a command supports `--output=json`, keep stdout as valid JSON and send diagnostics to stderr according to the result handler design.

## 14. Testing Exit Codes with a Real Process

Service unit tests are not enough to prove the operating system receives the right code. Run the JAR in a separate process and read `Process.exitValue()`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class CatalogCliProcessTests {

    private int runCli(String... arguments)
            throws IOException, InterruptedException {

        var command = new java.util.ArrayList<String>();
        command.add("java");
        command.add("-jar");
        command.add("target/catalog-cli.jar");
        command.addAll(java.util.List.of(arguments));

        Process process = new ProcessBuilder(command)
                .redirectOutput(ProcessBuilder.Redirect.INHERIT)
                .redirectError(ProcessBuilder.Redirect.INHERIT)
                .start();

        boolean finished = process.waitFor(30, TimeUnit.SECONDS);
        if (!finished) {
            process.destroyForcibly();
            throw new AssertionError("CLI did not finish within 30 seconds");
        }
        return process.exitValue();
    }

    @Test
    void successfulImportReturnsZero() throws Exception {
        assertEquals(0, runCli(
                "catalog", "import",
                "--file", "fixtures/valid.csv"));
    }

    @Test
    void missingFileReturnsFour() throws Exception {
        assertEquals(4, runCli(
                "catalog", "import",
                "--file", "fixtures/missing.csv"));
    }
}
```

This test assumes the JAR has already been built and fixture files exist in the test's working directory. In CI, add a packaging step before running process tests. Add tests for codes `2`, `3`, `5`, and general error `1`.

Do not check only the exit value. Confirm error messages are understandable, the command does not hang waiting for a prompt, and the process finishes within the timeout.

## 15. Compatibility and Runner Checks

With Spring Shell 3.4.3, use the `@ShellComponent`, `@ShellMethod`, `@ShellOption`, `@ExceptionResolver`, and `CommandHandlingResult` annotation model. Spring Shell 4 changed the command programming model and exception/exit-status mechanisms; do not copy v4's `ExitStatusExceptionMapper` directly into a 3.x application. <Link url="https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide" title="Spring Shell 4 Migration Guide"/>.

When a command runs in an interactive shell, the exception resolver still displays the error, yet the command's exit code does not immediately terminate the process. Exit code tests must run with the non-interactive runner. <Link url="https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/index.html" title="Exception Handling — Spring Shell 3.3"/>.

## 16. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Command prints an error message but process returns `0` | Exception handled as normal output or code not passed to `CommandHandlingResult` | Return `CommandHandlingResult.of(message, code)` from the resolver |
| Every error returns `1` | Resolver returns `String` or error is unmapped | Return `CommandHandlingResult` with the application code |
| Invalid option returns a code other than `2` | Parser error wrapped or intercepted by a custom resolver | Preserve the default parser resolver and test invalid options |
| `System.exit` does not receive command code | Exit code not fetched via Spring Boot or entry point omits `System.exit` | Use `SpringApplication.exit(context)` and pass code to the JVM |
| Script continues after a failed command | Script does not check exit codes | Use `set -e` or inspect `$LASTEXITCODE` |
| CI hangs waiting for prompt | Interactive runner enabled or command expects prompt input | Run non-interactively and supply all options |
| Docker always returns `0` | Entry point hides the Java process exit code | Make Java the main process and do not swallow exit status in wrappers |
| Error codes drift across versions | No documented exit code contract | Use an enum, code table, and process tests |

## 17. Integrated Practice Exercise

Complete a catalog import CLI with commands `catalog validate`, `catalog import`, and `catalog report`:

1. Configure `spring.shell.interactive.enabled=false` and `spring.shell.noninteractive.enabled=true`.
2. Create the `CliExitCode` enum with codes `0` through `5`.
3. Create `CliFailure` so services throw data, file-not-found, or dependency-unavailable errors.
4. Write `CatalogImportService` to validate the file and perform the import.
5. Create commands using `@ShellMethod` and the `--file` option.
6. Add `@ExceptionResolver` returning `CommandHandlingResult.of(message, code)`.
7. Configure `main` to use `SpringApplication.exit(context)` and `System.exit(exitCode)`.
8. Package the JAR and run both successful and failure scenarios.
9. Write Bash and PowerShell scripts verifying each exit code.
10. Run a Docker container and a CI pipeline without a TTY.
11. Write process tests for at least four codes: `0`, `2`, `3`, and `4`.
12. Document the exit code contract in the product's operations guide once finished.

## 18. Completion Criteria

| Competency | Criterion |
| --- | --- |
| Non-interactive runner | Runs commands directly from application arguments without opening a prompt |
| Exit code contract | Has a stable, understandable, documented code table |
| Exception mapping | Distinguishes parser errors, business errors, and general errors |
| Spring Shell | Uses `CommandHandlingResult` to return message and code |
| Spring Boot | Propagates exit code from context to the operating system |
| Bash/PowerShell | Scripts accurately read the Java process exit code |
| Docker/CI | Containers and pipelines receive the exact failure code |
| Process testing | Tests the real packaged JAR in a separate process |
| Output | Clear messages without exposing stack traces or secrets |
| Reliability | Commands never hang on prompts or swallow errors |

## References

- [Spring Shell 3.3 — Execution and Shell Runners](https://docs.spring.io/spring-shell/reference/3.3/execution.html)
- [Spring Shell 3.4 — Exit Code Mappings](https://docs.spring.io/spring-shell/reference/3.4/commands/exceptionhandling/mappings.html)
- [Spring Shell 3.3 — Exception Resolving](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/resolving.html)
- [Spring Shell 3.3 — @ExceptionResolver](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/annotation.html)
- [Spring Boot 3.4 — Application Exit](https://docs.spring.io/spring-boot/3.4/reference/features/spring-application.html)
- [Spring Boot 3.4 — ExitCodeGenerator API](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/ExitCodeGenerator.html)
- [Spring Shell — v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
