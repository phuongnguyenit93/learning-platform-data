# Never Report Success When an Update Fails or Only Partially Completes

A data-updating command may process many records or resources in a single run. If some operations succeed while the rest fail, a message like `Update succeeded` misleads users, scripts, or pipelines about the real state. The same problem happens when a command catches an exception, prints only a warning, and finishes with a success code.

A command must report a result that accurately reflects what happened: full completion, total failure, partial completion, or an uncertain outcome. With Spring Shell, display output and exit status are both part of the command contract. Design both around verified business outcomes.

## Why must you never return success prematurely?

Suppose a command updates five configurations:

```text
config-update --file batch.yml
```

Actual outcomes:

| Record | Outcome |
|---|---|
| config-a | Update succeeded |
| config-b | Update succeeded |
| config-c | Failed due to invalid data |
| config-d | Update succeeded |
| config-e | Failed due to target service timeout |

If the command only counts iterations without throwing an exception and always returns `OK`, the calling system assumes all five records were updated. A pipeline might proceed to the next stage, delete the input file, or mark a release complete even though two configurations are still wrong or in an unknown state.

Never use a blanket message such as `Update complete` when the result contains errors. Distinguish clearly:

- **Complete success:** every target slated for update is confirmed in the desired state.
- **Total failure:** no changes were committed, or the operation failed before starting.
- **Partial completion:** some targets committed, while other targets failed.
- **Uncertain outcome:** the request was sent but the response was lost, so it cannot yet be concluded whether the target system updated.

Uncertain outcomes are critical for remote operations. A timeout does not prove a request failed; the server may have completed it while the response was lost. Query status or use an idempotency key before declaring definite failure or retrying an operation with side effects.

## Define the update contract before writing the command

Before deciding exit codes, determine how the business expects errors to be handled:

| Policy | Behavior | Appropriate outcome |
|---|---|---|
| All-or-nothing | All changes belong to one transaction; one error rolls back everything | Success or failure |
| Continue-on-error | Keep processing remaining items after one item fails | Can partially succeed; must report counts and a non-zero code |
| Stop-on-first-error | Stop on the first error; earlier items may already have committed | Report failure or partial depending on confirmed state |
| External operation | Calls APIs, services, or devices outside the local transaction | May require compensation/reconciliation; never claim a rollback occurred |

Do not pick a policy solely by how a loop is written. Check whether business requirements allow partial state, whether data can roll back inside one transaction, and whether target systems support compensating actions or status queries.

## Result model for a batch update

A batch service should return a structured result instead of just a `boolean` or a message string. At minimum, the result should state how many items were attempted, succeeded, and failed, plus a list of failures that can be acted upon.

```java
import java.util.List;

public record ItemFailure(String itemId, String reason) {
}

public record UpdateReport(
        int attempted,
        int succeeded,
        int failed,
        List<ItemFailure> failures) {

    public boolean isComplete() {
        return failed == 0 && succeeded == attempted;
    }

    public String summary() {
        return "Processed " + attempted + " items: "
                + succeeded + " succeeded, "
                + failed + " failed.";
    }
}
```

`UpdateReport` is the business result. It does not decide the exit code itself; the command adapter maps the result to an appropriate status. Separating them lets the service be reused in APIs, batch jobs, or commands without depending on Spring Shell.

Never set `succeeded = attempted` simply because the loop finished. Increment the success counter only after the service confirms the change committed or the target system returned a successful outcome per contract.

## All-or-nothing: use transactions and report success only after commit

If the requirement is that all records succeed together, place the transaction on the business service. When a step fails, let the exception escape the transactional method so the transaction manager can roll back.

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class CatalogUpdateService {

    private final CatalogRepository repository;

    CatalogUpdateService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public int updateAll(List<CatalogChange> changes) {
        int updated = 0;
        for (CatalogChange change : changes) {
            repository.apply(change);
            updated++;
        }
        return updated;
    }
}
```

If `repository.apply(...)` throws a `RuntimeException`, Spring's transaction support marks the transaction for rollback by default. The command should print a success message only after the service call returns; at that point the transaction proxy has committed successfully.

```java
@Command(name = "catalog-update")
public String update() {
    int updated = catalogUpdateService.updateAll(loadChanges());
    return "Updated " + updated + " items.";
}
```

If the service throws an exception, the success return line never runs. The exception travels up to the command handling layer to be displayed and mapped to a failure status.

### Watch checked exceptions and rollback rules

By Spring Framework defaults, `@Transactional` rolls back on `RuntimeException` or `Error`; checked exceptions do not trigger a rollback automatically. If business logic throws a checked exception and still requires rollback, declare `rollbackFor` explicitly:

```java
@Transactional(rollbackFor = Exception.class)
public int updateAll(List<CatalogChange> changes) throws Exception {
    int updated = 0;
    for (CatalogChange change : changes) {
        repository.apply(change);
        updated++;
    }
    return updated;
}
```

Never catch an exception inside a transactional method and return a success result or `UpdateReport` without marking rollback. Once the exception is caught and never crosses the transaction boundary, the transaction manager can commit earlier changes.

If you catch an error to log or add context, rethrow the exception or use an appropriate rollback rule. Use `setRollbackOnly()` only when you intentionally mark rollback inside a caught-exception flow and understand the active transaction's scope.

A database transaction covers only resources participating in that same transaction manager. It does not automatically roll back sent emails, remote API calls, written files, or another service outside a distributed transaction.

## Continue-on-error: clearly report partial results

If requirements allow continuing after an item fails, the service must record each item's outcome. Each item should be processed in its own transaction so one failure does not roll back previously succeeded items.

One implementation is a separate bean for per-item work using `REQUIRES_NEW`. Placing the transactional method on another bean ensures the call passes through the Spring proxy; calling another `@Transactional` method on the same object (`self-invocation`) normally bypasses proxy transaction handling.

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class CatalogItemUpdater {

    private final CatalogRepository repository;

    CatalogItemUpdater(CatalogRepository repository) {
        this.repository = repository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void updateOne(CatalogChange change) {
        repository.apply(change);
    }
}
```

The batch service catches errors per item and aggregates the report:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.stereotype.Service;

@Service
class CatalogBatchService {

    private final CatalogItemUpdater itemUpdater;

    CatalogBatchService(CatalogItemUpdater itemUpdater) {
        this.itemUpdater = itemUpdater;
    }

    public UpdateReport updateIndividually(List<CatalogChange> changes) {
        int succeeded = 0;
        List<ItemFailure> failures = new ArrayList<>();

        for (CatalogChange change : changes) {
            try {
                itemUpdater.updateOne(change);
                succeeded++;
            } catch (RuntimeException ex) {
                failures.add(new ItemFailure(change.id(), ex.getMessage()));
            }
        }

        return new UpdateReport(
                changes.size(), succeeded, failures.size(), List.copyOf(failures));
    }
}
```

Each `updateOne()` call has its own transaction. If one item fails, that item's transaction rolls back; earlier committed items are kept. This is an intentional partial update, not an all-or-nothing transaction.

If you prefer stopping after the first error, break out of the loop on failure and still report how many items already committed earlier. Never call that outcome a full rollback.

### Commands must return a non-zero status when any item fails

In Spring Shell 4.x, a programmatic command can extend `AbstractCommand` and return an `ExitStatus` from `doExecute()`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.AbstractCommand;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.ExitStatus;

@Bean
Command catalogUpdateCommand(CatalogBatchService batchService) {
    return new AbstractCommand("catalog-update", "Update catalog") {

        @Override
        public ExitStatus doExecute(CommandContext context) {
            List<CatalogChange> changes = loadChanges();
            UpdateReport report = batchService.updateIndividually(changes);

            context.outputWriter().println(report.summary());
            for (ItemFailure failure : report.failures()) {
                context.outputWriter().println(
                        "- " + failure.itemId() + ": " + failure.reason());
            }
            context.outputWriter().flush();

            if (!report.isComplete()) {
                return new ExitStatus(20, "PARTIAL_UPDATE");
            }
            return ExitStatus.OK;
        }
    };
}
```

`loadChanges()` represents the application's input-loading step. Code `20` is an application-chosen convention for a partial-update status; document that convention in the CLI docs so scripts calling the command know how to handle it.

Displayed output might look like:

```text
Processed 5 items: 3 succeeded, 2 failed.
- config-c: Invalid value.
- config-e: Target service timed out; status check required.
```

The `PARTIAL_UPDATE` exit status carries a non-zero code so pipelines do not confuse this state with complete success. At the same time, operators see exactly which items require inspection or rerun.

## Spring Shell 4.x: ExitStatus and exception mapping

`ExitStatus` in Spring Shell 4.x is a record with `code` and `description` in package `org.springframework.shell.core.command`. Built-in statuses include:

| Status | Purpose |
|---|---|
| `ExitStatus.OK` | Command completed successfully |
| `ExitStatus.EXECUTION_ERROR` | Error while executing command |
| `ExitStatus.USAGE_ERROR` | Command usage or input error |
| `ExitStatus.AVAILABILITY_ERROR` | Command is currently unavailable |
| `new ExitStatus(code, description)` | Application-defined code and description |

For programmatic commands that actively return statuses based on business outcomes, use `AbstractCommand.doExecute()` as shown above. For annotation-based commands, errors thrown inside methods are converted into `ExitStatus` via `ExitStatusExceptionMapper`.

### Mapping exceptions to status

When an exception represents a failed or partial update, create a mapper bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Bean
ExitStatusExceptionMapper updateExceptionMapper() {
    return exception -> {
        if (exception instanceof PartialUpdateException) {
            return new ExitStatus(20, "PARTIAL_UPDATE");
        }
        return ExitStatus.EXECUTION_ERROR;
    };
}
```

Attach the mapper to an annotated command by bean name:

```java
@Command(
        name = "catalog-update",
        exitStatusExceptionMapper = "updateExceptionMapper")
public void update() {
    UpdateReport report = catalogBatchService.updateIndividually(loadChanges());
    if (!report.isComplete()) {
        throw new PartialUpdateException(report);
    }
    System.out.println("Updated the entire catalog.");
}
```

`PartialUpdateException` should retain `UpdateReport` or enough error info for an error handler to print proper details. This example illustrates status mapping; if you need to print a failure list, write the summary through the output writer in the command adapter or build a dedicated handler that preserves failure details.

A simple exception can carry the succeeded/failed counts in its message:

```java
public class PartialUpdateException extends RuntimeException {

    public PartialUpdateException(UpdateReport report) {
        super("Updated " + report.succeeded() + "/" + report.attempted()
                + " items; " + report.failed() + " items failed.");
    }
}
```

The mapper runs only when an exception escapes the command. If a command catches the exception and returns normally, the mapper has no way to know the operation failed. In particular, never catch an exception and print `Updated successfully` or return `ExitStatus.OK`.

### Command status and process exit code are two distinct layers

Spring Shell 4.x describes `ExitStatus` as the command's status. Its exception-handling docs also distinguish command status from the JVM process exit code; configuring `ExitStatusExceptionMapper` by itself does not configure the process exit code.

When running the CLI in a pipeline, verify the real process exit code using integration tests or by running the application as a process. Never check only internal `ExitStatus` or terminal text and assume shell scripts will receive the right `$?` or `%ERRORLEVEL%`. Specifically, test the non-interactive runner and application shutdown behavior on your project's exact Spring Shell/Spring Boot version.

## Spring Shell 3.x: exit codes and exception resolvers

In Spring Shell 3.3.x/3.4.x, exception handling uses `CommandHandlingResult`, `CommandExceptionResolver`, `@ExceptionResolver`, and `@ExitCode`. This API differs from 4.x's `ExitStatusExceptionMapper`.

### Default codes and CommandRegistration

Spring Shell 3.3.4 docs list default codes:

| Case | Default exit code |
|---|---:|
| Command option parsing error | `2` |
| General error | `1` |
| No error | `0` |

For programmatically registered commands, configure exception-to-exit-code mappings with `CommandRegistration.Builder.withExitCode()`:

```java
CommandRegistration registration = CommandRegistration.builder()
        .command("catalog-update")
        .withExitCode()
            .map(PartialUpdateException.class, 20)
            .and()
        .build();
```

This example binds code `20` to `PartialUpdateException`. The newer 3.x annotation model does not provide the same `withExitCode()` configuration on annotations; for legacy annotations, use `@ExceptionResolver` and `@ExitCode`.

### Using @ExceptionResolver in legacy annotations

An `@ExceptionResolver` method can return `String`, `CommandHandlingResult`, or `void`. When handling errors, watch the exit code each return type produces. The 3.3.4 docs explicitly state that a `void` method is considered to have handled the exception and defaults to exit code `0`. If you use `void` to handle an error, attach a non-zero `@ExitCode`; otherwise scripts may see success even though the operation failed.

```java
@ShellComponent
class CatalogExceptionHandlers {

    @ExceptionResolver
    @ExitCode(code = 20)
    String partialUpdate(PartialUpdateException exception) {
        return "Partial update: " + exception.getMessage();
    }
}
```

This way, the exception is turned into a user-facing message and exit code `20`. If you want to return both the message and code in one object, use `CommandHandlingResult`:

```java
@ExceptionResolver
CommandHandlingResult partialUpdate(PartialUpdateException exception) {
    return CommandHandlingResult.of(
            "Partial update: " + exception.getMessage(), 20);
}
```

This is the legacy 3.x API. In Spring Shell 4.x, the legacy model's `@ShellComponent`, `@ExceptionResolver`, `@ExitCode`, `CommandHandlingResult`, and `CommandExceptionResolver` were replaced in the new command programming model; use `ExitStatus` and `ExitStatusExceptionMapper`.

## Never hide errors when intending to report partial results

A common design mistake is catching all exceptions, logging them, and then returning `true` or a `Done` string:

```java
// Do not do this: the exception is swallowed and the caller never knows the update failed.
public String update() {
    try {
        updateService.updateAll();
        return "Updated successfully";
    } catch (Exception exception) {
        log.error("Update failed", exception);
        return "Updated successfully";
    }
}
```

If business rules require fail-fast behavior, let the exception propagate to the command handler layer. If business rules require continue-on-error, catch errors at each item's boundary, assemble a report, and make the command emit a non-zero partial status.

Do not use `catch (Exception)` to lump all errors into one result when callers need to distinguish:

- Validation error: the user must fix input.
- Authorization error: appropriate permissions must be granted.
- Transient infrastructure error: may be retried after checking state.
- Conflict: data was modified by another actor.
- Partial update: some items committed and require reconciliation.

Messages should report counts and scope of impact. Never write secrets, tokens, passwords, or sensitive raw payloads into terminals/logs when reporting error causes.

## Compensation when no encompassing transaction exists

A command may update multiple systems: database, resource management API, authorization system, and notification service. A database transaction cannot automatically roll back these independent systems.

If business logic needs to restore consistency after an error, design compensation or a saga:

1. Record each step and its confirmed outcome.
2. When a later step fails, determine whether earlier steps can be compensated.
3. Run compensating actions in the right order, idempotently and retryably.
4. If compensation also fails, explicitly record the state requiring manual intervention.
5. Return a non-zero status and clearly report which steps succeeded, which were compensated, and which remain unresolved.

Never call compensation a rollback if it is a new business action that can itself fail. For instance, deleting a newly created resource is a compensating action; if deletion fails, the resource still exists and the result must reflect that.

## Designing exit codes for scripts and CI/CD

Exit codes are the contract between the CLI and the program invoking it. Define codes that are clear, stable, and unambiguous:

| Example code | Meaning |
|---:|---|
| `0` | Complete success |
| `2` | Invalid syntax or parameters |
| `10` | Business failure, no confirmed changes |
| `20` | Partial completion; inspection/reconciliation required |
| `30` | Uncertain outcome after timeout; status query required |
| `40` | Compensation failed or manual intervention required |

This is an illustrative application convention, not a mandatory Spring Shell code table. Command docs and pipelines must agree on interpretation. If a pipeline only distinguishes zero from non-zero, any non-zero code can signal failure; if specific branches are needed, keep a dedicated code table and test every branch.

Shell script example:

```bash
./customer-cli catalog-update
status=$?

case "$status" in
  0)  echo "Update completed" ;;
  20) echo "Partial update; reconciliation needed"; exit 20 ;;
  30) echo "Uncertain outcome; check target status"; exit 30 ;;
  *)  echo "Update failed (code=$status)"; exit "$status" ;;
esac
```

Never let a pipeline ignore status codes when chaining commands with `;` or when a wrapper always finishes with `exit 0`. Enable an appropriate fail-fast mode or explicitly inspect the return code after each step.

## Testing to ensure false success is never reported

Tests should cover both data state and command status. A test checking only for the string `Updated` is insufficient if the exit status remains `0` on failure.

| Scenario | Expected data state | Expected status |
|---|---|---|
| All items update successfully | All items reach target state | `0` / `ExitStatus.OK` |
| Error inside all-or-nothing transaction | No changes committed | Non-zero |
| Continue-on-error with failed items | Successful items committed; failed items listed | Non-zero, e.g., `20` |
| Request timeout, outcome unknown | Inconclusive; query/reconciliation required | Non-zero, e.g., `30` |
| Compensation completed | System compensated per policy | Non-zero if original request failed; message notes compensation |
| Compensation failed | Inconsistent state requiring attention | Dedicated non-zero, e.g., `40` |
| Invalid input | Update never starts | Usage/validation error |

Key tests:

1. All-or-nothing service unit test: throw an error on a middle item and confirm transaction rollback.
2. Continue-on-error unit test: some items succeed, some fail; report has accurate attempted/succeeded/failed counts.
3. Command test: partial report must return an `ExitStatus` with a non-zero code.
4. Exception mapper test: `PartialUpdateException` maps to the expected code and description; unexpected errors never map to `OK`.
5. 3.x `@ExceptionResolver` test: error resolvers do not return `void` with default exit code `0`.
6. Rollback-rule test for checked exceptions if the service throws checked exceptions.
7. Integration test with `ShellTestClient`: verify output shows summary, failed items, and does not print a full-success message.
8. Process-level test: run the application as a child process and assert `Process.exitValue()` / the exit code CI receives.
9. Timeout-after-target-commit test: command must report uncertain or query status rather than asserting definite failure.
10. Script/pipeline test: non-zero status is never overwritten to `0` by a wrapper.

## Common pitfalls

| Symptom | Possible cause | Fix |
|---|---|---|
| Command prints success even though one item failed | Exception was caught and normal result returned | Aggregate a report and return a non-zero status or throw an exception with a mapper |
| Transaction still commits after error | Checked exception excluded from rollback rules or exception swallowed | Use appropriate `rollbackFor` and let errors cross the transaction boundary |
| Partial data updated yet code is `0` | Continue-on-error used while command always returns OK | Define a dedicated status for partial updates |
| 3.x resolver handles error yet exit code is `0` | `@ExceptionResolver` method returns `void` without `@ExitCode` | Return `CommandHandlingResult` or set a non-zero `@ExitCode` |
| 4.x ExitStatus not observed by pipeline | Confusing command status with JVM process exit code | Test non-interactive process exit codes on the target version |
| Mapper turns every exception into the same error | Errors unclassified or wrong status returned | Map exceptions by type; unknown errors must be non-zero |
| Reporting rollback even though remote API processed it | Assuming a local transaction covers external systems | Query state, use idempotency, and implement compensation |
| Reporting complete even though compensation failed | Compensation result omitted from the report | Return a status requiring intervention and list remaining steps |
| Tests pass yet CI still runs the next step | Only tested output text, not process code | Add process-level tests and inspect pipeline wrappers |

## Implementation workflow

1. Choose the update policy: all-or-nothing, stop-on-first-error, or continue-on-error.
2. Identify transaction boundaries and systems outside the transaction.
3. Define a business result type with counts, failure list, and uncertain state if needed.
4. Print a success message only after commit or target-state confirmation.
5. For partial updates, return an accurate summary and a non-zero exit code.
6. If errors must trigger rollback, let exceptions cross the transaction boundary or configure rollback rules.
7. In Spring Shell 4.x, return `ExitStatus` from programmatic commands or use `ExitStatusExceptionMapper` for exceptions.
8. In Spring Shell 3.x, configure `withExitCode()` or `@ExceptionResolver`/`@ExitCode` per the active command model.
9. For APIs/files/emails or out-of-transaction side effects, design compensation and reconciliation.
10. Test post-run data state, messages, command status, and process exit codes.

A reliable command must report only what the system has verified. When an update fails or only partially completes, both the returned content and the exit code must help callers recognize whether to stop, retry safely, or reconcile manually.

## References

- [Spring Shell 4.0.4 — Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html): `ExitStatusExceptionMapper`, registration with `Command.Builder` or `@Command`, and distinguishing command status from JVM process exit code.
- [Spring Shell 4.0.3 API — ExitStatus](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/ExitStatus.html): `code`, `description` record, and built-in statuses.
- [Spring Shell 4.0.3 API — AbstractCommand](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/AbstractCommand.html): `doExecute(CommandContext)` returning `ExitStatus`.
- [Spring Shell 4.0.3 API — Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html): `execute(CommandContext)` contract returning a status.
- [Spring Shell 3.3.4 — Exit Code Mappings](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/mappings.html): default codes and `CommandRegistration.Builder.withExitCode()`.
- [Spring Shell 3.3.4 — @ExceptionResolver](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/annotation.html): `CommandHandlingResult`, `@ExitCode`, and `void` resolver behavior.
- [Spring Framework — Rolling Back a Declarative Transaction](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html): default rollback rules and configuring rollback for checked exceptions.
- [Spring Framework — @Transactional Settings](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html): transaction attributes and `rollbackFor`.
- [Spring Shell 4.0.3 — Testing](https://docs.spring.io/spring-shell/reference/testing.html): `ShellTestClient`, `ShellScreen`, and `ShellAssertions` for testing commands/output.
