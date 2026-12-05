# Automating in CI and Non-TTY Environments

A Spring Shell application can run in an operator's terminal, inside a CI/CD pipeline, in a container, or under a scheduler. Automated environments typically lack an interactive terminal (TTY), cannot answer prompts, and need to know accurately whether a command succeeded or failed to decide the next step.

To run reliably in these environments, select non-interactive mode right at startup, pass all required inputs via arguments or configuration, standardize output, and check exit codes at the process level. Do not rely on Spring Shell guessing whether the environment has a TTY.

This article uses Spring Shell 4.0.4 as the primary example, while highlighting important differences when operating Spring Shell 3.3.x.

## 1. What Do TTY and Non-Interactive Mean?

A TTY (teletypewriter) is a terminal interface that a program can use to read keystrokes, control the cursor, display prompts, or update the screen. CI runners, pipes, cron jobs, and background containers usually do not allocate an interactive terminal to the process.

Signs of a non-TTY environment include:

- `System.console()` may return `null`.
- `stdin` may be a pipe or at end-of-file (EOF), with no user waiting to type.
- `stdout` may be redirected to a file, artifact collector, or another command.
- ANSI sequences, spinners, and cursor movements can make logs hard to read.
- Confirmation or password prompts can hang the job indefinitely.

Having no TTY does not mean the process cannot read data. A command can still read files, environment variables, or stdin if the application is explicitly designed for it. What must be avoided is requiring an interactive user when the pipeline has no user.

## 2. Selecting Non-Interactive Mode in Spring Shell 4

Spring Shell 4 enables interactive mode by default, even when the process is launched with command-line arguments. Therefore, the following command may still open a prompt instead of running the command and exiting:

```bash
java -jar app.jar customer validate --file customers.csv
```

To select `NonInteractiveShellRunner`, set the property:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

In CI, this can be set via an environment variable:

```bash
export SPRING_SHELL_INTERACTIVE_ENABLED=false
java -jar app.jar customer validate --file customers.csv
```

On PowerShell:

```powershell
$env:SPRING_SHELL_INTERACTIVE_ENABLED = "false"
java -jar app.jar customer validate --file .\customers.csv
```

`NonInteractiveShellRunner` executes the command passed via process arguments and exits. It is the appropriate runner for scripts and automation. The property must be applied before Spring Shell selects a runner at startup.

Do not use `TERM=dumb`, `CI=true`, or `System.console()` checks alone as a substitute for this property. Those variables do not automatically switch Spring Shell 4 to `NonInteractiveShellRunner`.

## 3. Configuring a Dedicated Profile for CI

To avoid passing the property on every invocation, create a `ci` profile:

`application-ci.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

Launch:

```bash
SPRING_PROFILES_ACTIVE=ci java -jar app.jar customer validate --file customers.csv
```

Or combine the profile and property in the pipeline:

```bash
export SPRING_PROFILES_ACTIVE=ci
export SPRING_SHELL_INTERACTIVE_ENABLED=false
java -jar app.jar customer validate --file customers.csv
```

The profile can hold other CI-specific settings such as test endpoints, logging, temporary databases, or timeout limits. Never commit real credentials into profile files stored in the repository.

## 4. Differences Between Spring Shell 3.3 and 4.0

The two generations have different runner selection rules:

| Aspect | Spring Shell 3.3.x | Spring Shell 4.0.4 |
|---|---|---|
| Default runner | `NonInteractiveShellRunner` is enabled by default | Interactive mode is enabled by default |
| Selecting non-interactive | `spring.shell.interactive.enabled=false` and enable `spring.shell.noninteractive.enabled` per runner configuration | `spring.shell.interactive.enabled=false` |
| Script runner | Has `ScriptShellRunner`, enabled via `spring.shell.script.enabled=true` | `NonInteractiveShellRunner` supports scripts via `@file`; built-in `script` command can also run files |
| Command model | 3.x APIs such as `@ShellComponent`, `@ShellMethod` | 4.x APIs such as `@Command`, `@Option` |
| Exception/exit status | `CommandExceptionResolver` and `CommandHandlingResult` | `ExitStatusExceptionMapper` and `ExitStatus` |

Starting with Spring Shell 3.3, only `NonInteractiveShellRunner` is enabled by default; interactive and script runners have separate properties. In Spring Shell 4, the application chooses one mode from the start. Do not copy 3.3 runner configuration directly into 4.0 without checking properties and dependencies.

Example 3.3 configuration when enabling the script runner:

```yaml
spring:
  shell:
    interactive:
      enabled: false
    noninteractive:
      enabled: true
    script:
      enabled: true
```

In Spring Shell 4, the minimal non-interactive configuration is:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

## 5. Designing Commands for Automation

A CI-friendly command needs to receive all required inputs through arguments or configuration. Never require the user to press `y` to confirm, type a password at a prompt, or pick an item from a menu.

Example CSV validation command in Spring Shell 4:

```java
import java.nio.file.Path;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class CustomerCommands {

    private final CustomerValidator validator;

    CustomerCommands(CustomerValidator validator) {
        this.validator = validator;
    }

    @Command(
            name = "customer validate",
            description = "Validate a customer file")
    public String validate(
            @Option(longName = "file", required = true) Path file) {

        ValidationSummary summary = validator.validate(file);
        return "Validated " + summary.totalRows()
                + " rows; errors: " + summary.errorCount();
    }
}
```

Invocation:

```bash
java -jar app.jar customer validate --file /workspace/input/customers.csv
```

The command handler accepts an explicit file path, delegates to the service, and returns the result. The service does not need to know whether it was called from CI, cron, or a terminal.

If an operation is destructive, provide explicit confirmation options such as `--confirm` or `--dry-run`. For example, a pipeline can run a dry check first:

```bash
java -jar app.jar customer delete --inactive-days 365 --dry-run
java -jar app.jar customer delete --inactive-days 365 --confirm
```

Never treat EOF or empty input as consent to execute a destructive operation.

## 6. Preventing Commands from Waiting on Prompts in CI

Interactive components such as `StringInput`, `ConfirmationInput`, selectors, or wizards require an input provider and interactive loop. An unattended pipeline cannot answer those prompts.

Design two invocation paths for the same use case when needed:

- Interactive: the command prompts for missing data and lets the operator review and confirm.
- Non-interactive: all required data is passed via options, configuration files, or environment variables.

If required input is missing, the command should terminate with an error message and a non-zero status. Never wait indefinitely on stdin.

Example checking an environment variable before executing:

```java
String apiToken = environment.getProperty("CUSTOMER_API_TOKEN");
if (apiToken == null || apiToken.isBlank()) {
    throw new IllegalStateException(
            "Missing CUSTOMER_API_TOKEN configuration for the current environment");
}
```

Never print tokens into error messages or logs. If the application needs a password, use a secret manager or protected input provider; avoid interactive prompts in CI.

## 7. Running One Command per Separate Process

In CI, the easiest approach to control is running each major step as a separate process. Example:

```bash
export SPRING_SHELL_INTERACTIVE_ENABLED=false

java -jar app.jar customer validate --file customers.csv
java -jar app.jar customer import --file customers.csv
java -jar app.jar customer report --format json
```

Each process has its own command, its own log, and its own exit code. The pipeline can halt immediately when any step fails. When using a shell script, enable fail-fast options:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

export SPRING_SHELL_INTERACTIVE_ENABLED=false

java -jar app.jar customer validate --file "$INPUT_FILE"
java -jar app.jar customer import --file "$INPUT_FILE"
java -jar app.jar customer report --format json
```

`set -e` causes the script to exit when a simple command returns a non-zero code; `-u` errors on unset variables; `pipefail` makes pipelines reflect errors from commands inside a pipe. When placing commands inside `if`, `||`, or other control structures, be aware of Bash's rules since `set -e` has exceptions.

## 8. Running Multiple Commands from a Script File

Spring Shell 4 offers two common ways to execute a sequence of commands.

**Option 1: `@file` with NonInteractiveShellRunner**

```bash
export SPRING_SHELL_INTERACTIVE_ENABLED=false
java -jar app.jar @/workspace/scripts/customer-release.txt
```

`NonInteractiveShellRunner` recognizes a leading `@` before the filename to treat it as a script. The script contains commands executed sequentially.

**Option 2: built-in `script` command**

```bash
java -jar app.jar script --file /workspace/scripts/customer-release.txt
```

As of Spring Shell 4.0.4, the `--file` option accepts absolute paths or Spring resource references such as `file:` and `classpath:`:

```bash
java -jar app.jar script --file file:/workspace/scripts/customer-release.txt
java -jar app.jar script --file classpath:scripts/customer-release.txt
```

A script file contains one command per line; commands execute in order of appearance. Comment lines start with `//`:

```text
// Prepare and validate data
customer validate --file /workspace/input/customers.csv
customer import --file /workspace/input/customers.csv
customer report --format json
```

The documentation describes execution ordering, but do not assume a script automatically halts on every type of error with exact Bash `set -e` semantics. If each step must act as an independent gate, invoke each command individually from the CI runner or thoroughly test script failure/stop behavior on the exact Spring Shell version deployed.

## 9. Command Exit Status vs. Process Exit Code

CI typically determines success from the process exit code. Distinguish between:

- **Command exit status:** the execution outcome of a command inside Spring Shell.
- **JVM process exit code:** the code the Java process returns to the operating system or CI runner.

In Spring Shell 4, `ExitStatusExceptionMapper` maps exceptions to an `ExitStatus` containing a code and description. Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
class ShellErrorConfiguration {

    @Bean
    ExitStatusExceptionMapper validationExitStatusMapper() {
        return exception -> {
            if (exception instanceof CustomerValidationException) {
                return new ExitStatus(2, "Invalid customer data");
            }
            return new ExitStatus(1, "Command could not complete");
        };
    }
}
```

Attach the mapper to a command by bean name:

```java
@Command(
        name = "customer import",
        description = "Import customer data",
        exitStatusExceptionMapper = "validationExitStatusMapper")
public String importCustomers(
        @Option(longName = "file", required = true) Path file) {
    importer.importFile(file);
    return "Data imported successfully";
}
```

`ExitStatusExceptionMapper` helps Spring Shell handle exceptions at the command level. Spring Shell 4 documentation notes that command status differs from the JVM process exit code; configuring this mapper alone does not automatically configure the process exit code.

If the process exit code must follow application rules, bridge business outcomes to Spring Boot's exit code mechanism such as `ExitCodeGenerator` or `ExitCodeExceptionMapper` at the application boundary. Ensure command failures are not turned into normal messages that discard error status before reaching the process orchestration layer. Verify the behavior by running the real JAR and inspecting `Process.exitValue()`.

Spring Boot provides `ExitCodeGenerator` to produce an exit code when `SpringApplication.exit(...)` is called; exceptions can also implement this interface. That mechanism must be wired properly into how the application boots and closes its context. Never inspect only console error text and conclude the pipeline will receive the right exit code.

## 10. Exit Code Conventions for Pipelines

Exit codes form a contract between the application and the calling system. Choose a small, documented table of codes and keep it stable:

| Example Code | Meaning | Suggested Pipeline Action |
|---:|---|---|
| `0` | Success | Proceed to the next step |
| `2` | Syntax error or missing input | Stop; fix command/options |
| `3` | Invalid business data | Stop; fix source data |
| `4` | Temporary dependency unavailable | Retry with limit if operation is safe |
| `10` | Unexpected internal error | Stop and investigate logs |

This is an illustrative application convention, not a mandatory table from Spring Shell or the operating system. Avoid returning `0` in all cases just to keep the pipeline moving.

In Spring Shell 4, `ExitStatus` provides standard statuses such as `OK`, `USAGE_ERROR`, `AVAILABILITY_ERROR`, and `EXECUTION_ERROR`. You can use these values as the foundation for a command-level convention; process-level mapping must still be verified separately.

## 11. Keeping stdout Clean for Machine-Readable Data

A command may return data for human users or for another command. If output is piped to `jq`, saved as a JSON artifact, or consumed by another program, never let banners, prompts, spinners, or logs contaminate the payload.

Conventions to follow:

- `stdout` contains command results according to the published contract.
- `stderr` or log files contain diagnostics, warnings, and debug details.
- Machine-readable output contains no ANSI colors or cursor movements.
- JSON/CSV has a stable schema, clear field names, and UTF-8 encoding.
- Do not vary record ordering across runs if ordering is insignificant.
- Date/time, locale, timezone, and decimal formatting are configured explicitly.

If using the default console logger, check which stream the logger writes to in the packaged JAR. When `stdout` carries a JSON payload, configure logging to write to `stderr` or a file to avoid corrupting the JSON.

Example JSON processing pipeline:

```bash
java -jar app.jar customer report --format json > report.json
jq '.customers | length' report.json
```

If the command prints logs or a banner into `report.json`, the `jq` step may fail even though the business logic succeeded. Test `stdout` and `stderr` separately.

## 12. Avoiding ANSI and Terminal Effects in CI

The following features are helpful when a human is watching directly but unnecessary in automated logs:

- ANSI colors and terminal control sequences.
- Spinners, progress animations, and overwriting a single line with carriage returns.
- Clearing the screen or moving the cursor.
- Input prompts, selection menus, and confirmation dialogs.

In CI, prefer one-line messages per milestone, such as `Processed 100/100 files`. If progress updates are needed, log snapshots by batch or percentage milestones rather than continuously redrawing the terminal.

Do not rely on `TERM=dumb` as the sole guarantee of clean output. Test command output in non-interactive mode and configure renderers/logging according to the contract.

## 13. Passing Configuration and Secrets Safely

Never hardcode API tokens, passwords, or private keys directly on the command line or in script files stored in a repository. Arguments can appear in process listings, shell history, or pipeline logs.

Prefer:

- The CI secret store or the deployment platform's secret manager.
- Environment variables injected into the process.
- Secret files mounted with minimal read permissions and short lifetimes.
- Spring configuration binding to pass secrets into the required services.

GitHub Actions example:

```yaml
env:
  SPRING_SHELL_INTERACTIVE_ENABLED: "false"
  CUSTOMER_API_TOKEN: ${{ secrets.CUSTOMER_API_TOKEN }}
```

In commands, pass only a file reference or environment variable name if needed. Never log secret values; avoid enabling shell tracing (`set -x`) around credential handling.

Never bake secrets into artifacts, image layers, Docker build arguments, or long-lived script files. Delete temporary files after execution if the pipeline must create them.

## 14. Retries, Timeouts, and Idempotency

CI may rerun a job when a worker disconnects or a pipeline restarts. Any command with side effects must define how it behaves when invoked multiple times.

- Set timeouts for HTTP clients, database operations, and the overall job.
- Only retry likely transient errors, such as timeouts or HTTP 503.
- Do not retry input or validation errors.
- Use idempotency keys, unique constraints, or checkpoints to avoid duplicate records.
- Log a request ID or task ID to trace each run.
- Distinguish completed states from unknown states caused by a mid-execution process kill.

For example, a pipeline may retry `customer import` after a timeout. If the command already persisted data before returning, the next run must recognize that the record was already imported or rely on an idempotency key. Never assume a non-zero exit code guarantees no side effects occurred.

## 15. Building the Executable JAR in CI

With Maven, use the wrapper and batch mode to build in non-interactive environments:

```bash
./mvnw -B clean verify
```

With Gradle:

```bash
./gradlew --no-daemon clean check bootJar
```

After building, run a smoke test against the generated artifact itself:

```bash
export SPRING_SHELL_INTERACTIVE_ENABLED=false
java -jar target/customer-cli.jar customer validate --file src/test/resources/customers.csv
```

Do not just run test classes inside an IDE and treat that as proof the JAR works. Post-packaging smoke tests catch missing dependencies, wrong profiles, runner misconfigurations, or classpath discrepancies.

For more reproducible builds, pin the Java distribution/version, use the Maven/Gradle wrapper, manage dependencies with a BOM or lockfile where appropriate, record artifact checksums, and retain build logs alongside test reports.

## 16. Complete CI Pipeline Example

GitHub Actions example using Java 21 and the Maven wrapper:

```yaml
name: customer-cli-ci

on:
  push:
  pull_request:

jobs:
  verify-cli:
    runs-on: ubuntu-latest
    env:
      SPRING_PROFILES_ACTIVE: ci
      SPRING_SHELL_INTERACTIVE_ENABLED: "false"

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Build and test
        run: ./mvnw -B clean verify

      - name: Validate fixture
        run: >-
          java -jar target/customer-cli.jar
          customer validate
          --file src/test/resources/customers.csv

      - name: Export report
        run: >-
          java -jar target/customer-cli.jar
          customer report
          --format json > customer-report.json

      - name: Upload report
        uses: actions/upload-artifact@v4
        with:
          name: customer-report
          path: customer-report.json
```

This pipeline selects non-interactive mode via an environment variable, builds and tests first, and then runs commands on the JAR. GitHub Actions `run` steps fail whenever a process returns a non-zero exit code; therefore, commands must produce reliable process exit codes.

If the report is machine-readable data, validate the JSON before uploading. You can add a `jq` or JSON schema validation step to ensure the artifact contains no stray logs or banners.

## 17. Running in Docker or Container Jobs

Background containers typically do not need a pseudo-TTY. Set non-interactive mode in the image:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY target/customer-cli.jar /app/customer-cli.jar

ENV SPRING_SHELL_INTERACTIVE_ENABLED=false

ENTRYPOINT ["java", "-jar", "/app/customer-cli.jar"]
CMD ["customer", "validate", "--file", "/data/customers.csv"]
```

Run the container:

```bash
docker run --rm \
  -v "$PWD/data:/data:ro" \
  customer-cli:latest
```

`-it` is unnecessary when a container runs automated commands. To override the default command:

```bash
docker run --rm \
  -v "$PWD/data:/data:ro" \
  customer-cli:latest \
  customer report --format json
```

When running on a Kubernetes Job or similar scheduler, configure commands/args, environment variables, and resource limits explicitly. Only enable a TTY when an operator is genuinely attaching to the container.

## 18. PowerShell Example for Windows Runners

In Windows CI, `$ErrorActionPreference = "Stop"` does not replace checking the exit code of native programs. Use `$LASTEXITCODE`:

```powershell
$ErrorActionPreference = "Stop"
$env:SPRING_SHELL_INTERACTIVE_ENABLED = "false"
$env:SPRING_PROFILES_ACTIVE = "ci"

java -jar target\customer-cli.jar customer validate --file data\customers.csv
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

java -jar target\customer-cli.jar customer import --file data\customers.csv
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
```

If you need to save the exit code for separate handling, assign `$LASTEXITCODE` immediately after the Java command; the next native command may overwrite this value.

## 19. Testing Real Processes, Not Just Methods

Unit tests for command handlers do not verify that the runner selected the right mode or that the JAR returns the proper exit code. Create integration tests that launch the artifact in a child process.

JUnit example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class CustomerCliProcessTests {

    @Test
    void validatesFileWithoutInteractiveTerminal() throws Exception {
        Path jar = Path.of("target/customer-cli.jar").toAbsolutePath();
        Path stdout = Path.of("target/cli-stdout.log");
        Path stderr = Path.of("target/cli-stderr.log");

        ProcessBuilder processBuilder = new ProcessBuilder(
                "java", "-jar", jar.toString(),
                "customer", "validate",
                "--file", "src/test/resources/customers.csv")
                .redirectOutput(stdout.toFile())
                .redirectError(stderr.toFile());
        processBuilder.environment().put("SPRING_SHELL_INTERACTIVE_ENABLED", "false");
        Process process = processBuilder.start();

        if (!process.waitFor(30, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor();
            throw new AssertionError("CLI did not finish within the allowed time");
        }
        assertEquals(0, process.exitValue());
        assertTrue(Files.readString(stdout).contains("Validated"));
    }
}
```

The example uses files to separate `stdout` and `stderr`, preventing payload and diagnostics from mixing. In a real test suite, use a temporary directory and clean up files afterward. If the process does not finish within the timeout, destroy it during cleanup so no hung processes remain.

Recommended process-level test cases:

| Test Case | What to Verify |
|---|---|
| Valid command | Expected output and process returns `0` |
| Missing required option | Usage message and exit code per contract |
| Nonexistent file | Clear error reported without hanging for input |
| Validation failure | Non-zero error code; import step does not proceed |
| Unknown command | Parse/lookup error produces a verified exit code |
| Multi-line script | Execution order and error handling match the pinned version |
| Running without TTY | Process exits on its own without waiting at a prompt |
| JSON output | `stdout` parses cleanly; `stderr` does not leak into payload |
| Missing secret | Job fails fast without printing secret values |

Test command parse errors and option validation errors separately. Spring Shell release 4.0.2 fixed an issue where the non-interactive runner always returned `0` in one case; issue #1391 later noted an incorrect exit value when a command failed to parse. For your deployed version, maintain process-level regression tests rather than extrapolating from unit tests.

## 20. Logging and Error Diagnostics in Pipelines

A pipeline needs enough detail for diagnostics without exposing sensitive data.

- Log task ID, command name, execution duration, and error code.
- Write stack traces to logs on unexpected exceptions; keep `stdout`/`stderr` operator messages concise.
- Do not log tokens, passwords, personal data, or full payloads unnecessarily.
- Archive logs and reports as artifacts according to retention policies.
- When retrying, record the attempt number to distinguish initial runs from retries.
- Use correlation IDs to link CLI logs with external APIs or services.

Spring Shell provides `spring.shell.debug.enabled`; the 4.0.4 documentation describes this mode's extra stack trace support for interactive mode. In non-interactive CI, configure your application's logging and error handling to capture diagnostics rather than relying on the shell's debug mode. Avoid printing sensitive payloads or unnecessary stack traces to public job output.

## 21. Practice Exercise

Build a pipeline for the `customer-cli` application with three commands:

1. `customer validate --file ...` checks file structure and contents.
2. `customer import --file ...` writes valid records into the system.
3. `customer report --format json` generates a report after importing.

Requirements:

- Select non-interactive mode via a profile or environment variable.
- Include no interactive prompts or manual confirmations in the pipeline.
- Define an exit-code contract for success, input errors, validation errors, and dependency errors.
- Separate `stdout` payload from `stderr`/logging.
- Write Bash and PowerShell scripts that stop when a command fails.
- Package the executable JAR and run a post-packaging smoke test.
- Build a Docker image that runs jobs without `-it`.
- Test process exit codes for success, invalid options, unknown commands, and file errors.
- Use a secret store to pass the API token without writing it into scripts.
- Save reports and test logs as CI artifacts.

**Deliverables:** CI profile configuration, command code, pipeline YAML, Bash/PowerShell scripts, Dockerfile, process integration tests, and an exit-code table.

## 22. Checklist Before Deploying a CLI to CI/CD

- [ ] Spring Shell and Spring Boot versions are pinned.
- [ ] Spring Shell 4 has `spring.shell.interactive.enabled=false` set in CI.
- [ ] 3.3 configurations enable the required runners using that generation's properties.
- [ ] All required inputs are supplied via options, files, or environment variables.
- [ ] No prompts or confirmations wait for user input.
- [ ] Script command syntax and paths have been tested.
- [ ] Behavior when a script line fails is explicitly defined.
- [ ] Command status and JVM process exit codes are clearly distinguished.
- [ ] Process-level tests verify `exitValue()` for both success and failure.
- [ ] Parse errors and option validation errors have dedicated tests.
- [ ] `stdout` has a stable contract; `stderr`/logging do not corrupt payloads.
- [ ] Output does not depend on ANSI colors, terminal width, or cursor state.
- [ ] Secrets come from a secret store and never appear in logs, arguments, or scripts.
- [ ] Retries are bounded and operations with side effects are idempotent.
- [ ] Builds use wrappers, pinned versions, and produce archivable artifacts.
- [ ] The JAR or container is smoke-tested in a non-TTY environment.
- [ ] Timeouts and process cleanup are configured.

## References

- [Spring Shell 4.0.4 — Execution](https://docs.spring.io/spring-shell/reference/execution.html)
- [Spring Shell 4.0.4 — Script Command](https://docs.spring.io/spring-shell/reference/commands/builtin/script.html)
- [Spring Shell 4.0.4 — Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html)
- [Spring Shell 4.0.4 API — `NonInteractiveShellRunner`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html)
- [Spring Shell 4.0.4 API — `ExitStatus`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/ExitStatus.html)
- [Spring Shell 3.3 — Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html)
- [Spring Shell 3.3 — Exception Handling](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/index.html)
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Shell Releases](https://github.com/spring-projects/spring-shell/releases)
- [Spring Shell issue #1391 — NonInteractiveShellRunner exit value on parse errors](https://github.com/spring-projects/spring-shell/issues/1391)
- [Spring Boot 4.0 — Application Exit Codes](https://docs.spring.io/spring-boot/4.0/reference/features/spring-application.html)
