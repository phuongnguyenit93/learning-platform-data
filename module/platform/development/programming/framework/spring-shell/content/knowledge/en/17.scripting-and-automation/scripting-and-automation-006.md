# Determining a Stop-or-Continue Policy After Errors

A Spring Shell script file can execute multiple commands sequentially. However, when a command fails, should the workflow stop immediately, continue with the remaining steps, or skip only the steps that depend on the failed result? The answer depends on the business logic and the consequences of each step.

Spring Shell provides command execution mechanisms, `ExitStatus`, and exception mapping. These components help report structured errors, but they do not replace designing a policy for the overall workflow. This lesson guides you through choosing a policy, distinguishing command errors from process exit codes, implementing workflows that can stop or continue, and testing automation behavior.

This lesson uses the Spring Shell 4.x API and version 4.0.4 documentation.

## 1. Identify What an Error Means Before Choosing a Policy

Not all errors should be handled the same way. Classify errors by recoverability and impact on subsequent steps:

| Error type | Example | Typically appropriate handling |
|---|---|---|
| Input error | Missing option, malformed UUID, invalid date | Stop the current step; require fixing input |
| Configuration error | Missing endpoint, invalid credentials, unreadable config file | Usually stop the workflow because later steps cannot run properly |
| Dependency error | Unable to connect to the database before migrating | Stop dependent steps; independent steps may continue |
| Transient error | Timeout, remote service returning a temporary error | May retry with limits; apply stop/continue policy only after retries fail |
| Business error | Record does not exist, state forbids operation | Stop or log and continue depending on the batch's goal |
| Unexpected error | Null pointer, programming bug, broken invariant | Usually stop to avoid unpredictable side effects |

One failing command does not automatically mean the whole script must stop. For instance, when importing a list of 100 accounts, you may need to skip 3 invalid accounts and process the remaining 97. Conversely, if a backup step fails, a step that deletes old data must not continue.

## 2. Choose a Policy for the Workflow

Three common policies:

| Policy | Behavior | Use cases |
|---|---|---|
| `STOP_ON_ERROR` (fail-fast) | Stop at the first error; do not run subsequent steps | Deployments, migrations, operations with tight dependencies or risk of data corruption |
| `CONTINUE_ON_ERROR` | Record the current step's error and run the remaining steps | Independent batches, checking multiple objects, or collecting results from multiple sources |
| `CONTINUE_INDEPENDENT` | Continue steps independent of the failed step; skip dependent steps | Workflows with multiple branches or a dependency graph |

Do not choose `CONTINUE_ON_ERROR` just because you want the script to "finish running." If a later step uses data that an earlier step failed to produce, continuing can make things worse. Build a dependency table before deciding.

Example deployment workflow:

```text
validate configuration
          |
          v
       backup
          |
          v
      migrate DB
          |
          v
      deploy app
          |
          v
      smoke test
```

If `backup` fails, `migrate DB` and `deploy app` should not run. For a batch sending notifications to multiple independent recipients, an error for one recipient can be logged and processing can move on to the next recipient.

## 3. Spring Shell Executes Scripts Sequentially

The built-in `script --file` command reads commands from a file, one command per line, and executes them in the order they appear. Comment lines starting with `//` are ignored. You can invoke it inside an interactive shell:

```text
script --file ./scripts/maintenance.shell
```

Or run the file via `NonInteractiveShellRunner` using the `@file` argument when starting the application:

```bash
java -jar admin-cli.jar \
  --spring.shell.interactive.enabled=false \
  @./scripts/maintenance.shell
```

The Spring Shell 4.0.4 documentation describes sequential execution of script lines, but does not advertise a built-in option to select `stop-on-error` or `continue-on-error`. Therefore, do not assume a flag like `--continue-on-error` exists or that all error types are handled identically. If this policy matters in production, test the exact version and invocation method used by your application; when deterministic behavior is required, implement a dedicated workflow command or orchestrator.

Distinguish the two invocation modes:

- `script --file` runs inside the current shell session.
- `@file` runs the file via `NonInteractiveShellRunner` when the application starts; interactive mode must be disabled in Spring Shell 4.

Neither approach creates a shared transaction across the entire file. If the first line updates a database or remote system and the next line fails, Spring Shell does not automatically undo earlier side effects.

## 4. Distinguish Exceptions, ExitStatus, and Process Exit Code

Spring Shell 4 uses `ExitStatus` to represent the outcome of a command. It contains a code and a description. If a command throws an exception, the exception propagates to the shell by default; an `ExitStatusExceptionMapper` can map the exception to an appropriate `ExitStatus`.

Three concepts to distinguish:

| Outcome | Scope | Consumer |
|---|---|---|
| Exception | A single command execution | Shell or exception mapper |
| `ExitStatus` | Command outcome inside Spring Shell | Command execution pipeline and error reporting |
| Process exit code (JVM process exit code) | The entire application run | Bash, PowerShell, CI/CD, scheduler, or program invoking the JAR |

`ExitStatusExceptionMapper` only maps exceptions to command status. Configuring a mapper does not automatically configure the JVM's exit code. If external automation needs to know whether the process succeeded or failed, the application must bridge the workflow outcome to Spring Boot's exit code mechanism and verify the actual return code.

In addition, do not assume that merely returning a non-zero `ExitStatus` from a command automatically halts the built-in script. The `script` documentation describes execution order; test separately how your running version handles non-zero statuses and exceptions.

## 5. Mapping Exceptions to Command Status

For annotation-based commands, you can reference an `ExitStatusExceptionMapper` bean via the `exitStatusExceptionMapper` attribute:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
class WorkflowErrorConfiguration {

    @Bean
    ExitStatusExceptionMapper workflowFailureMapper() {
        return exception -> {
            if (exception instanceof WorkflowFailedException) {
                return new ExitStatus(20, exception.getMessage());
            }
            return new ExitStatus(30, "Workflow execution error");
        };
    }
}
```

The command references the mapper by bean name:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ReleaseCommands {

    private final ReleaseWorkflow workflow;
    private final WorkflowExitCode workflowExitCode;

    ReleaseCommands(ReleaseWorkflow workflow, WorkflowExitCode workflowExitCode) {
        this.workflow = workflow;
        this.workflowExitCode = workflowExitCode;
    }

    @Command(
        name = "release run",
        description = "Run the release workflow",
        exitStatusExceptionMapper = "workflowFailureMapper"
    )
    public String run(
            @Option(longName = "on-error", defaultValue = "STOP_ON_ERROR") FailurePolicy policy) {
        WorkflowReport report = workflow.run(policy);
        if (report.hasFailures()) {
            throw new WorkflowFailedException(report.summary());
        }
        return report.summary();
    }
}
```

In this example, the command throws `WorkflowFailedException` only after the workflow has aggregated results. The mapper converts that failure into a status with code `20`; other execution errors map to `30`. Numeric codes are an application convention—define a stable code table and avoid exposing secrets in error descriptions.

The business exception can be a dedicated type:

```java
class WorkflowFailedException extends RuntimeException {

    WorkflowFailedException(String message) {
        super(message);
    }
}
```

## 6. Implementing `STOP_ON_ERROR` and `CONTINUE_ON_ERROR` in a Custom Workflow

When you need a deterministic policy, place the business steps into an orchestration service. Each step either succeeds or throws an exception; the service records the outcome and decides whether to run the next step.

Define the policy and result types:

```java
import java.util.List;

enum FailurePolicy {
    STOP_ON_ERROR,
    CONTINUE_ON_ERROR
}

record StepResult(String name, boolean successful, String detail) {
}

record WorkflowReport(List<StepResult> steps) {

    boolean hasFailures() {
        return steps.stream().anyMatch(step -> !step.successful());
    }

    String summary() {
        return steps.stream()
                .map(step -> (step.successful() ? "OK " : "FAILED ")
                        + step.name() + " - " + step.detail())
                .collect(java.util.stream.Collectors.joining(System.lineSeparator()));
    }
}
```

The service executes steps according to the policy:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.stereotype.Service;

@Service
class ReleaseWorkflow {

    private record Step(String name, Runnable action) {
    }

    public WorkflowReport run(FailurePolicy policy) {
        List<Step> steps = List.of(
                new Step("validate", this::validate),
                new Step("backup", this::backup),
                new Step("migrate", this::migrate),
                new Step("deploy", this::deploy),
                new Step("verify", this::verify)
        );

        List<StepResult> results = new ArrayList<>();
        for (Step step : steps) {
            try {
                step.action().run();
                results.add(new StepResult(step.name(), true, "completed"));
            } catch (RuntimeException exception) {
                results.add(new StepResult(
                        step.name(), false, safeMessage(exception)));
                if (policy == FailurePolicy.STOP_ON_ERROR) {
                    break;
                }
            }
        }
        return new WorkflowReport(List.copyOf(results));
    }

    private void validate() { /* validate configuration */ }
    private void backup() { /* create backup */ }
    private void migrate() { /* migrate database */ }
    private void deploy() { /* deploy application */ }
    private void verify() { /* post-deployment verification */ }

    private static String safeMessage(RuntimeException exception) {
        return exception.getMessage() == null
                ? exception.getClass().getSimpleName()
                : exception.getMessage();
    }
}
```

This is a structural example: the `validate`, `backup`, `migrate`, `deploy`, and `verify` methods must be implemented with real services. `Runnable` fits when steps throw unchecked exceptions; if services throw checked exceptions, declare a custom functional interface with `throws Exception` and catch the appropriate exception types.

With `STOP_ON_ERROR`, the loop stops immediately after the first failing step. With `CONTINUE_ON_ERROR`, the service records the error and runs the remaining steps. Finally, `WorkflowReport` contains both succeeded and failed outcomes so the command can display a summary report.

Do not use this continue behavior for steps with hard dependencies. For instance, if `backup` fails, `migrate` and `deploy` must not proceed merely because the policy is `CONTINUE_ON_ERROR`. For workflows with dependencies, add a `SKIPPED` status and check each step's preconditions.

## 7. Recording Errors Without Losing Outcomes of Later Steps

When continuing after an error, the report must clearly indicate which steps ran, which failed, and which were not executed. Do not merely print a generic message like "workflow had errors."

Example output:

```text
OK      validate - completed
FAILED  backup   - destination is not writable
SKIPPED migrate  - prerequisite backup failed
SKIPPED deploy   - prerequisite migrate not completed
SKIPPED verify   - deployment did not run

Workflow completed with 1 failure and 3 skipped steps.
```

For an independent batch, output might look like:

```text
OK      account-001 - synchronized
FAILED  account-002 - remote service timeout
OK      account-003 - synchronized
OK      account-004 - synchronized

Processed 4 accounts: 3 succeeded, 1 failed.
```

Record at least these fields: step/item identifier, timestamp, status, safe message, and error code. Never write passwords, tokens, or secret content to logs.

## 8. Using `ExitCodeGenerator` to Return a Process Exit Code

If the workflow runs inside a Spring Boot application and CI needs to inspect the process exit code, you can store the aggregated outcome in a bean implementing `ExitCodeGenerator`:

```java
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.boot.ExitCodeGenerator;
import org.springframework.stereotype.Component;

@Component
class WorkflowExitCode implements ExitCodeGenerator {

    private final AtomicInteger code = new AtomicInteger(0);

    void record(WorkflowReport report) {
        code.set(report.hasFailures() ? 20 : 0);
    }

    @Override
    public int getExitCode() {
        return code.get();
    }
}
```

The command records the outcome before throwing an exception so the mapper can report the command status:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ReleaseCommands {

    private final ReleaseWorkflow workflow;
    private final WorkflowExitCode workflowExitCode;

    ReleaseCommands(ReleaseWorkflow workflow, WorkflowExitCode workflowExitCode) {
        this.workflow = workflow;
        this.workflowExitCode = workflowExitCode;
    }

    @Command(
        name = "release run",
        exitStatusExceptionMapper = "workflowFailureMapper"
    )
    public String run(
            @Option(longName = "on-error", defaultValue = "STOP_ON_ERROR") FailurePolicy policy) {
        WorkflowReport report = workflow.run(policy);
        workflowExitCode.record(report);
        if (report.hasFailures()) {
            throw new WorkflowFailedException(report.summary());
        }
        return report.summary();
    }
}
```

To return that code to the operating system, the Spring Boot entry point can use `SpringApplication.exit` and pass its result to `System.exit`:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.ConfigurableApplicationContext;

@SpringBootApplication
class AdminCliApplication {

    public static void main(String[] args) {
        ConfigurableApplicationContext context =
                SpringApplication.run(AdminCliApplication.class, args);
        int exitCode = SpringApplication.exit(context);
        System.exit(exitCode);
    }
}
```

This pattern is for a CLI application that runs and exits. For an interactive shell, `SpringApplication.run` only completes after the shell runner exits. Never call `System.exit` from a command method; keep process termination in the application entry point so commands remain testable and reusable.

`ExitCodeGenerator` determines the process exit code when `SpringApplication.exit` is invoked. Run the actual JAR in an integration test and verify the return code; do not infer the process exit code solely from the `ExitStatus` message printed on screen.

## 9. Using an External Orchestrator When Per-Process Control Is Needed

Another option is to have Bash, PowerShell, or CI invoke each command in a separate JVM. This allows the orchestrator to read the process exit code after each step and decide whether to stop or continue.

Bash example:

```bash
#!/usr/bin/env bash

JAR="target/admin-cli.jar"
POLICY="continue" # or stop
FAILURES=0

run_step() {
  java -jar "$JAR" --spring.shell.interactive.enabled=false "$@"
  code=$?

  if [ "$code" -ne 0 ]; then
    echo "FAILED (exit $code): $*" >&2
    FAILURES=$((FAILURES + 1))
    if [ "$POLICY" = "stop" ]; then
      exit "$code"
    fi
  fi
}

run_step user sync --tenant staging
run_step report export --format csv --output ./reports/users.csv
run_step cache refresh --region ap-southeast-1

if [ "$FAILURES" -gt 0 ]; then
  echo "$FAILURES step(s) failed" >&2
  exit 1
fi

echo "All steps completed successfully"
exit 0
```

Each `run_step` spawns a new JVM. Consequently, singleton state inside the Spring context is not shared between steps; if data must be passed along, use a file, database, artifact, or shared storage mechanism. This approach suits independent commands when the application already returns proper process exit codes.

On Windows, you can write the same logic in PowerShell by invoking `java.exe` and checking `$LASTEXITCODE` immediately after each call. Do not use `$?` instead of `$LASTEXITCODE` to inspect the exit code of a native program.

## 10. Retry, Continue, and Rollback Are Three Different Decisions

When a step errors, three actions can be considered:

- **Retry:** re-run the same step because the failure is likely transient. You must cap the attempt count, backoff duration, and eligible error types.
- **Continue:** run other steps even though the current step failed. Safe only when subsequent steps are independent or dependency-skipping rules are in place.
- **Rollback/compensation:** undo or perform a compensating action for changes that already succeeded earlier. Scripts do not automatically provide cross-command rollback.

Before retrying or allowing a whole script to re-run, check whether the command is idempotent. A command that creates a new user may create duplicate records on retry; a command that updates configuration to a target value may be safer. When idempotency cannot be guaranteed, store an execution ID or step status to avoid applying side effects twice.

For multi-step workflows, a compensation strategy may be needed:

```text
create deployment record  -> success
upload artifact           -> success
activate deployment       -> failure
          |
          v
deactivate partial record / mark deployment FAILED
```

This is business logic designed by the application. Do not mistake stopping a script for a rollback; changes already persisted to systems still remain.

## 11. Testing the Error Policy

Test both individual step results and the overall outcome. Minimum test suite:

| Test case | STOP_ON_ERROR | CONTINUE_ON_ERROR |
|---|---|---|
| All steps succeed | Run all; exit code 0 | Run all; exit code 0 |
| First step fails | Stop immediately; record error | Record error; continue next steps |
| Middle step fails | Do not run later steps | Continue remaining steps |
| Multiple steps fail | Record the first error encountered | Record all errors |
| Later step depends on failed step | Stop workflow | Must mark dependent step `SKIPPED` |
| Parse error / unknown command | Report input error; do not run business steps | Policy for parse errors must be tested separately |
| Exception handled by mapper | Verify command `ExitStatus` | Verify `ExitStatus` and whether workflow continues as designed |
| Process terminates | Verify actual exit code | Aggregated exit code must be non-zero if any step failed |

Beyond unit tests for the orchestration service, include integration tests running the exact Spring Shell version and intended startup mode:

1. Run `script --file` in an interactive shell with a failing command at the start, middle, and end of the file.
2. Run the same scenarios using `@file` and `NonInteractiveShellRunner`.
3. Separately test thrown exceptions and commands returning a non-zero status.
4. Verify `ExitStatusExceptionMapper` is invoked for the intended command.
5. Launch the JAR as a separate process and read the exit code from the OS.
6. Confirm side effects of earlier steps either remain or are compensated as designed.
7. Confirm no secrets appear in output or logs.

Spring Shell 4.0.2 fixed a bug that caused the non-interactive runner's exit code to always be 0. Even on newer versions, still test exit codes with the actual JAR to catch misconfigured bootstrap logic or exit-code bridges.

## 12. Process for Selecting a Policy

Before writing a production script, answer these questions in order:

1. Does this step have side effects? If so, can those side effects be repeated safely?
2. Which steps depend on the outcome of this step?
3. Which errors are retryable and what is the retry limit?
4. When an independent step fails, should the remaining items still be processed?
5. How should results be aggregated so operators see every error?
6. What exit code should CI receive if one or more steps fail?
7. If the workflow stops midway, is there a way to resume or compensate?

For a sequentially dependent workflow like backup → migrate → deploy, choose fail-fast with pre-flight validation steps. For a batch of independent records, choose continue-on-error, aggregate failures, and return a non-zero process exit code if any record failed. For a workflow with dependency branches, use `SUCCESS`, `FAILED`, and `SKIPPED` statuses instead of a single boolean flag.

## 13. Hands-On Exercise

Build a `release run` workflow consisting of `validate`, `backup`, `migrate`, `deploy`, and `verify` steps.

Complete these tasks:

1. Declare an `--on-error` option accepting `STOP_ON_ERROR` or `CONTINUE_ON_ERROR`.
2. Introduce an intentional failure in the `backup` step.
3. Run with `STOP_ON_ERROR`; verify `migrate`, `deploy`, and `verify` do not execute.
4. Run with `CONTINUE_ON_ERROR`; record the backup failure and run the remaining steps if they are independent.
5. Add dependencies so `migrate` and `deploy` are marked `SKIPPED` when backup fails.
6. Create a `WorkflowReport` containing step name, status, and error message.
7. Map `WorkflowFailedException` to `ExitStatus` via `ExitStatusExceptionMapper`.
8. Connect the aggregated result to Spring Boot's `ExitCodeGenerator`.
9. Run the JAR as a separate process and verify the exit code is 0 on success and non-zero when any step fails.
10. Write tests for first-step failure, multiple failures, retries, skipped steps, and side effects completed before the workflow stopped.

**Deliverables:** workflow source code, dependency table, two runs demonstrating both policies, summary report, test results, and process exit codes.

## 14. Pre-Release Checklist for Automation Scripts

- [ ] Classified input, configuration, dependency, transient, and unexpected errors.
- [ ] Explicitly selected `STOP_ON_ERROR`, `CONTINUE_ON_ERROR`, or `CONTINUE_INDEPENDENT`.
- [ ] Identified dependency relationships between steps.
- [ ] Did not assume built-in `script` has stop/continue flags unless documented by the version.
- [ ] Tested `script --file` and `@file` separately if the application uses both.
- [ ] Distinguished exceptions, `ExitStatus`, and process exit codes.
- [ ] Exception mapper provides safe messages and stable error codes.
- [ ] Workflow aggregates all succeeded, failed, and skipped steps.
- [ ] Retries are bounded and applied only to eligible errors.
- [ ] Commands with side effects are designed idempotently or guarded against duplicate runs.
- [ ] Rollback/compensation plan exists if required by business rules.
- [ ] JAR exit codes have been verified from CI or an OS shell.
- [ ] Logs contain no passwords, tokens, or sensitive data.

## References

- [Spring Shell Reference — Script](https://docs.spring.io/spring-shell/reference/commands/builtin/script.html)
- [Spring Shell Reference — Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html)
- [Spring Shell API — `CommandExecutor`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandExecutor.html)
- [Spring Shell API — `NonInteractiveShellRunner`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html)
- [Spring Shell v4 Migration Guide — Exception Handling](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Shell Releases — v4.0.2 exit-code fix](https://github.com/spring-projects/spring-shell/releases/tag/v4.0.2)
- [Spring Boot Reference — Application Exit](https://docs.spring.io/spring-boot/reference/features/spring-application.html#features.spring-application.exit)
- [Spring Boot API — `ExitCodeGenerator`](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/ExitCodeGenerator.html)
