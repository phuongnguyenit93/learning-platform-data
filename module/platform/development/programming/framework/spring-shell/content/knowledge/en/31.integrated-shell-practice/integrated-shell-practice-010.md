# Handling Business Errors, Cancellation, and Partial Updates

In practice, a command may process hundreds or thousands of rows of data. One bad row should not discard valid results committed earlier; operators also need visibility into progress and a way to request stopping a long-running task. This practice exercise builds a CSV inventory import CLI that distinguishes business errors from technical errors, allows continuing or stopping on error, cancels tasks safely, and reports partial updates.

We use Spring Shell 3.x with the legacy annotation model (`@ShellComponent`, `@ShellMethod`, `@ShellOption`) to stay focused on the business workflow. Spring Shell 4 removed these legacy annotations; when using 4.x, migrate commands to `@Command`, `@Option`, and the corresponding APIs. The transaction, operation state, and cancellation principles still apply.

## Objectives and Practice Scenario

An operations engineer runs a command to import stock levels from a CSV file. Each row contains a SKU code, unit price, and new quantity. Some rows may be invalid because the SKU does not exist, the product is discontinued, the unit price is negative, or the quantity is negative. While the job runs, the user needs to check progress or request cancellation.

After this practice exercise, the application supports:

- Starting an import operation and receiving an `operation-id` for tracking.
- Selecting a `continue` or `stop` policy when a row fails.
- Distinguishing predictable business errors from unexpected technical failures.
- Committing each valid row in its own transaction so earlier rows are not rolled back by later failures.
- Recording each row's outcome in the same transaction as the inventory update.
- Sending a cancellation request that stops safely at a boundary between two rows.
- Reporting counts of rows read, applied, rejected, failed, and skipped.
- Providing a synchronous execution mode suitable for scripts and CI.

### Command Contract

| Command | Purpose | Example |
|---|---|---|
| `inventory-import-start` | Start a background task in the REPL | `inventory-import-start --file data/stock.csv --on-error continue` |
| `inventory-import-run` | Run synchronously and wait for completion | `inventory-import-run --file data/stock.csv --on-error stop` |
| `inventory-import-status` | View operation status and counters | `inventory-import-status --operation-id op-123` |
| `inventory-import-cancel` | Request cancellation of a running operation | `inventory-import-cancel --operation-id op-123` |
| `inventory-import-results` | View row-by-row outcomes | `inventory-import-results --operation-id op-123` |

`start` fits interactive REPL users because the command returns quickly so they can invoke `status` or `cancel`. `run` fits scripts and CI because the process waits for the final summary. If you invoke `run` directly in the REPL, the shell session stays busy during processing and the user cannot type `cancel` in that same session.

## Preparing CSV Data

Create `data/stock.csv`:

```csv
sku,unit_price,quantity
SKU-001,125000,10
SKU-002,-500,4
SKU-404,80000,2
SKU-003,95000,0
SKU-004,72000,-3
```

Assume the database contains `SKU-001`, `SKU-002`, `SKU-003`, and `SKU-004`; `SKU-404` does not exist. Business rules:

1. `sku` is required and must point to an active product.
2. `unit_price` must be greater than or equal to 0.
3. `quantity` must be greater than or equal to 0.
4. A row violating a rule is marked `REJECTED` and does not modify the product.
5. Database connection errors or programming bugs are recorded as technical errors (`FAILED`), never turned into validation errors.

With the sample data, `SKU-001` and `SKU-003` can be updated; `SKU-002`, `SKU-404`, and `SKU-004` are rejected. The final outcome depends on whether the `continue` or `stop` policy is chosen.

## Processing Architecture

Separate the command adapter, operation coordinator, worker, and per-row transaction processor:

```mermaid
flowchart TD
    A["Spring Shell commands"] --> B["ImportCoordinator"]
    B -->|"start async"| C["TaskExecutor"]
    B -->|"run sync"| D["ImportWorker"]
    C --> D
    D --> E{"Cancel requested?"}
    E -->|"Yes"| F["Finalize cancelled summary"]
    E -->|"No"| G["RowProcessor"]
    G --> H["Validate business rules"]
    H -->|"Rejected"| I["Persist REJECTED row result"]
    H -->|"Valid"| J["Update inventory + APPLIED result"]
    J --> K["Commit row transaction"]
    I --> L["Apply continue/stop policy"]
    K --> L
    L -->|"Next row"| E
    L -->|"Stop/end"| M["Persist operation summary"]
    F --> M
```

Operations and per-row results must be persisted in a database. Do not store progress only in worker instance fields, because users need to inspect status after the command returns and the application may restart.

### Operation States and Row States

An operation can use these states:

| State | Meaning |
|---|---|
| `QUEUED` | Request accepted, waiting for a worker |
| `RUNNING` | Worker is actively processing |
| `CANCEL_REQUESTED` | Operator requested stop; worker checks at a safe boundary |
| `COMPLETED` | All rows finished with zero errors |
| `PARTIAL` | Some rows updated, some rejected/failed or skipped due to stop policy |
| `CANCELLED` | Stopped by request before any row was applied |
| `CANCELLED_PARTIAL` | Stopped by request after one or more rows were committed |
| `FAILED` | Operation could not proceed due to a severe technical error |

Each row has an independent outcome:

| Row Status | Meaning |
|---|---|
| `APPLIED` | Inventory change committed |
| `REJECTED` | Invalid data or business rule violation |
| `FAILED` | Technical error caused the row transaction to roll back |
| `SKIPPED` | Not processed because of `stop` policy or operation cancellation |

`CANCELLED_PARTIAL` is still a cancelled state, not a total failure. The summary must clearly report how many rows were committed before stopping.

Finalization rules should stay consistent:

- `COMPLETED`: all valid rows were applied, with zero rejected or skipped rows.
- `PARTIAL`: the operation processed at least one row, with some rows `REJECTED`, `FAILED`, or `SKIPPED`; this state still applies even if zero rows were `APPLIED` while the file produced business rejections.
- `FAILED`: the operation could not start or hit a severe technical error before any row result was recorded.
- `CANCELLED`/`CANCELLED_PARTIAL`: a cancellation request was honored; distinguished by whether any rows were `APPLIED`.

If a technical error occurs after some rows have already committed, keep those committed changes and finalize as `PARTIAL`. Never mark the whole operation `FAILED` in a way that misleads operators into thinking no data changed.

## Storage Design for Partial Updates

At minimum, two data entities are required:

**Import operation** stores `operation_id`, file name or checksum, policy, status, start/end timestamps, and the requesting actor.

**Import row result** stores `operation_id`, `row_number`, SKU, status, error code, sanitized message, and processing timestamp. Place a unique constraint on `(operation_id, row_number)` so the same row can never be applied twice if a worker recovers or re-claims the task.

Abbreviated schema example:

```sql
CREATE TABLE inventory_import_operation (
    operation_id   VARCHAR(80) PRIMARY KEY,
    file_name      VARCHAR(255) NOT NULL,
    file_sha256    VARCHAR(64) NOT NULL,
    error_policy   VARCHAR(16) NOT NULL,
    status         VARCHAR(32) NOT NULL,
    requested_by   VARCHAR(120) NOT NULL,
    created_at     TIMESTAMP NOT NULL,
    finished_at    TIMESTAMP
);

CREATE TABLE inventory_import_row_result (
    operation_id  VARCHAR(80) NOT NULL,
    row_number    INTEGER NOT NULL,
    sku           VARCHAR(80),
    status        VARCHAR(16) NOT NULL,
    error_code    VARCHAR(80),
    message       VARCHAR(500),
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (operation_id, row_number)
);
```

This is an illustrative schema; adjust timestamp types and foreign keys to match your database. File checksums confirm the input file did not change if an operation resumes after a restart. Avoid storing sensitive raw CSV row contents if only SKU and error code are needed for reconciliation.

## Distinguishing Business Errors from Technical Errors

Business errors are predictable outcomes from validating data or domain state. Examples: missing SKU, discontinued product, negative price, or invalid quantity. These should become `REJECTED` with a stable error code.

Technical errors are infrastructure incidents or unexpected failures: database timeouts, lost connections, serialization errors, files becoming unreadable mid-stream, or bugs. These should be recorded as `FAILED`, logged with sanitized exception details in technical logs, and handled according to the stop/continue policy.

| Scenario | Classification | Handling |
|---|---|---|
| SKU does not exist | Business | `REJECTED / SKU_NOT_FOUND` |
| Negative price | Business | `REJECTED / PRICE_MUST_BE_NON_NEGATIVE` |
| Discontinued product | Business | `REJECTED / PRODUCT_INACTIVE` |
| Duplicate SKU in the same file when disallowed | Business | `REJECTED / DUPLICATE_SKU` |
| Database timeout | Technical | Roll back current row, record `FAILED` if possible |
| File unreadable | Technical | Operation `FAILED`, or `PARTIAL` if some rows succeeded |
| `NullPointerException` from a bug | Technical | Log stack trace, halt or escalate for manual review |

Do not catch every `RuntimeException` and turn it into `REJECTED`. Doing so hides system bugs and misleads operators into blaming input data.

## Choosing Per-Row Transaction Boundaries

Wrapping the entire file in one large transaction lets a failure on the final row roll back every preceding row. This exercise chooses one transaction per row:

1. Read a row and perform basic format parsing.
2. Open the row transaction.
3. Validate business rules.
4. If valid, update the product and persist an `APPLIED` result.
5. If invalid, persist a `REJECTED` result without updating the product.
6. Commit the row transaction.
7. Move to the next row.

Crucially, the inventory update and the `APPLIED` record must commit inside the same transaction. If updating the product succeeds but writing the row result fails, the transaction rolls back both. That ensures the operation ledger never claims `APPLIED` when the mutation was not saved, and never loses a checkpoint when a mutation committed.

Spring supports `Propagation.REQUIRES_NEW` so each call creates a physical transaction independent of any outer transaction. Place this in a separate `RowProcessor` bean and call it through the Spring proxy; never call another `@Transactional` method inside the same object because self-invocation bypasses default transaction proxies.

### RowProcessor Example

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class InventoryRowProcessor {

    private final InventoryRepository inventoryRepository;
    private final ImportRowResultRepository resultRepository;
    private final InventoryRowValidator validator;

    InventoryRowProcessor(
            InventoryRepository inventoryRepository,
            ImportRowResultRepository resultRepository,
            InventoryRowValidator validator) {
        this.inventoryRepository = inventoryRepository;
        this.resultRepository = resultRepository;
        this.validator = validator;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public RowOutcome apply(String operationId, InventoryRow row) {
        var existing = resultRepository.findByOperationIdAndRowNumber(
                operationId, row.rowNumber());
        if (existing.isPresent()) {
            return RowOutcome.from(existing.get());
        }

        try {
            validator.validate(row);
            InventoryItem item = inventoryRepository.findBySku(row.sku())
                    .orElseThrow(() -> new BusinessRuleException(
                            "SKU_NOT_FOUND", "SKU not found."));

            if (!item.isActive()) {
                throw new BusinessRuleException(
                        "PRODUCT_INACTIVE", "Product is inactive.");
            }

            item.updateStock(row.unitPrice(), row.quantity());
            inventoryRepository.save(item);

            return RowOutcome.from(resultRepository.save(ImportRowResult.applied(
                    operationId, row.rowNumber(), row.sku())));
        } catch (BusinessRuleException ex) {
            return RowOutcome.from(resultRepository.save(ImportRowResult.rejected(
                    operationId, row.rowNumber(), row.sku(),
                    ex.code(), ex.safeMessage())));
        }
    }
}
```

`InventoryRowValidator`, `InventoryRepository`, `ImportRowResultRepository`, `InventoryItem`, and `ImportRowResult` are domain components to implement in the project. `BusinessRuleException` carries only an error code and a user-safe message. Technical errors are not caught here so the transaction rolls back and the worker can record the failure in a separate transaction.

Validation must finish before mutating the entity. `updateStock()` should check all preconditions before assigning fields so it cannot throw `BusinessRuleException` after partially modifying an object in the persistence context.

Checking for an existing row result before applying prevents the worker from re-applying the same row during recovery. The unique constraint `(operation_id, row_number)` is still required to guard against race conditions; a plain `find` check does not replace the constraint.

## The continue and stop Policies

The `continue` policy processes all readable rows when encountering business errors such as validation or missing SKUs. The failing row is marked `REJECTED`, and the worker advances to the next row. The final status is `PARTIAL` if any row was rejected. Unexpected technical errors stop the worker by default; retry only technical errors classified as transient with bounded retry attempts and deadlines.

The `stop` policy halts on the first row producing `REJECTED`. Remaining unprocessed rows are recorded as `SKIPPED` or explicitly represented as an unprocessed range in the operation summary. Never mark unexecuted rows as `REJECTED` because they were never validated.

| Policy | On Row Error | Remaining Rows |
|---|---|---|
| `continue` | Record `REJECTED` and continue | Continue processing |
| `stop` | Record `REJECTED` and halt | Mark as `SKIPPED` |

Accept only `continue` and `stop`; reject any other value before creating the operation. Never silently default an arbitrary string to `continue`.

## Cancelling an Operation at Safe Boundaries

Cancelling an operation is a coordination request, not a command to roll back already-committed rows. The `inventory-import-cancel` command simply updates the operation state to `CANCEL_REQUESTED`. The worker checks this flag before starting the next row.

Cancellation rules:

- If the worker has not yet started the next row, it stops immediately.
- If the worker is currently processing a row, that row's transaction is allowed to complete or roll back.
- Once the current row finishes, the worker checks the cancellation flag again and does not start another row.
- Already `APPLIED` rows remain intact.
- The operation ends as `CANCELLED` or `CANCELLED_PARTIAL` depending on how many rows committed.

Never call `Thread.stop()` or forcibly abort an active database write transaction. Cooperative cancellation at row boundaries keeps data from ending in a half-updated state.

### State Transitions

```text
QUEUED --> RUNNING --> COMPLETED
   |          |
   |          +------> PARTIAL
   |          |
   |          +------> FAILED
   |          |
   +----------+------> CANCEL_REQUESTED --> CANCELLED
                                      |
                                      +----> CANCELLED_PARTIAL
```

State transitions must use conditional updates so terminal states are never overwritten. The cancel command updates `QUEUED` or `RUNNING` to `CANCEL_REQUESTED`; if the operation is already terminal, the cancel request is rejected or reports that the operation has finished. `tryMarkRunning()` transitions only `QUEUED` to `RUNNING`. `claimNextRowUnlessCancelled()` uses the same locking/CAS mechanism to grant permission to start the next row only while state remains `RUNNING`. Thus, a cancel arriving after a row was claimed waits for that row to finish, whereas a cancel arriving before claiming prevents the worker from starting a new row.

### Worker Checking for Cancellation Between Rows

```java
@Service
class InventoryImportWorker {

    private final ImportOperationRepository operationRepository;
    private final InventoryRowProcessor rowProcessor;
    private final ImportResultRecorder resultRecorder;
    private final CsvInventoryReader csvReader;

    InventoryImportWorker(
            ImportOperationRepository operationRepository,
            InventoryRowProcessor rowProcessor,
            ImportResultRecorder resultRecorder,
            CsvInventoryReader csvReader) {
        this.operationRepository = operationRepository;
        this.rowProcessor = rowProcessor;
        this.resultRecorder = resultRecorder;
        this.csvReader = csvReader;
    }

    public void execute(String operationId, ImportRequest request) {
        if (!operationRepository.tryMarkRunning(operationId)) {
            if (operationRepository.isCancelRequested(operationId)) {
                operationRepository.finishCancelledBeforeStart(operationId);
            }
            return;
        }
        boolean stoppedByPolicy = false;
        boolean cancelled = false;
        boolean technicalFailure = false;

        try (var rows = csvReader.read(request.file())) {
            var iterator = rows.iterator();
            while (iterator.hasNext()) {
                if (!operationRepository.claimNextRowUnlessCancelled(operationId)) {
                    cancelled = true;
                    break;
                }

                InventoryRow row = iterator.next();
                RowOutcome outcome;
                try {
                    outcome = rowProcessor.apply(operationId, row);
                } catch (RuntimeException ex) {
                    resultRecorder.recordTechnicalFailure(
                            operationId, row.rowNumber(), row.sku(), ex);
                    resultRecorder.markRemainingSkipped(
                            operationId, row.rowNumber() + 1);
                    technicalFailure = true;
                    break;
                }

                if (request.errorPolicy() == ErrorPolicy.STOP
                        && outcome.isRejected()) {
                    stoppedByPolicy = true;
                    resultRecorder.markRemainingSkipped(
                            operationId, row.rowNumber() + 1);
                    break;
                }
            }

            ImportSummary summary = resultRecorder.summarize(operationId);
            operationRepository.finishFromCurrentState(
                    operationId, summary, cancelled, stoppedByPolicy, technicalFailure);
        } catch (Exception ex) {
            operationRepository.markFatalFailure(operationId, ex);
        }
    }
}
```

This is a coordination skeleton; CSV reading, operation persistence, and error handling should be completed to match your actual schema. `recordTechnicalFailure` must write in a separate transaction after the row transaction rolls back. In this example, technical errors halt the worker; `--on-error continue|stop` governs per-row business errors. Retry only technical errors classified as transient, with bounded attempts and deadlines. If the database connection drops and the row result cannot be saved, log the technical error with the operation ID and leave the operation in a state requiring reconciliation; never pretend a checkpoint was saved.

`tryMarkRunning()` transitions only `QUEUED` to `RUNNING`; if cancellation moved the operation to `CANCEL_REQUESTED` while the task sat in the queue, the worker exits without reading any rows. `claimNextRowUnlessCancelled()` must lock/update the operation atomically so it grants permission for a new row only when the state is still `RUNNING`. If cancellation arrives after a row is claimed, that row is treated as the current row and allowed to complete or roll back. `finishFromCurrentState()` must also read state and write the final status inside the same transaction so it does not overwrite a cancel request arriving near completion.

`markFatalFailure()` in the outer catch branch must recompute the summary before picking a final status: use `FAILED` if no row results were recorded yet, or `PARTIAL` if rows had already committed/recorded results before the file read or system failure occurred.

## Creating a TaskExecutor for Background Operations

So users can call `status` and `cancel` while an import is running, the `start` command submits work to a `TaskExecutor` with bounded thread and queue limits:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class ImportTaskConfiguration {

    @Bean("importTaskExecutor")
    ThreadPoolTaskExecutor importTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(20);
        executor.setThreadNamePrefix("inventory-import-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        return executor;
    }
}
```

The pool and queue sizes here are just examples for an internal CLI; size limits based on processing time, connection pool capacity, and concurrent operations. Never use an unbounded queue. When the application shuts down, the executor waits for a bounded time; unfinished operations must be reconciled on restart.

`TaskExecutor` is an abstraction accepting `Runnable`; `ThreadPoolTaskExecutor` configures core/max pool sizes and queue capacity. `@EnableAsync` is not required when the coordinator calls `taskExecutor.execute(...)` directly; `@EnableAsync` is only needed when using `@Async` proxy interception.

## Coordinator: Creating Operations and Submitting Workers

The coordinator persists the operation first and only then submits the task. If the executor rejects the task because the queue is full or shutting down, update the operation to `FAILED`/`REJECTED` rather than leaving a `QUEUED` record indefinitely.

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.core.task.TaskExecutor;
import org.springframework.core.task.TaskRejectedException;
import org.springframework.stereotype.Service;

@Service
class InventoryImportCoordinator {

    private final ImportOperationRepository operationRepository;
    private final InventoryImportWorker worker;
    private final TaskExecutor taskExecutor;

    InventoryImportCoordinator(
            ImportOperationRepository operationRepository,
            InventoryImportWorker worker,
            @Qualifier("importTaskExecutor") TaskExecutor taskExecutor) {
        this.operationRepository = operationRepository;
        this.worker = worker;
        this.taskExecutor = taskExecutor;
    }

    String start(ImportRequest request, String requestedBy) {
        ImportOperation operation = operationRepository.create(request, requestedBy);
        try {
            taskExecutor.execute(() -> worker.execute(operation.id(), request));
            return operation.id();
        } catch (TaskRejectedException ex) {
            operationRepository.markSubmissionFailed(operation.id());
            throw new ImportSubmissionException(
                    "Unable to queue operation. Please try again later.", ex);
        }
    }

    ImportSummary run(ImportRequest request, String requestedBy) {
        ImportOperation operation = operationRepository.create(request, requestedBy);
        worker.execute(operation.id(), request);
        return operationRepository.getSummary(operation.id());
    }
}
```

`ImportOperationRepository` must generate a unique ID and persist the file checksum and policy. `ImportSubmissionException` is a technical error meant for the command adapter. Never expose stack traces or sensitive internal paths to users; log details at the operations layer.

## Creating the Spring Shell Commands

The following commands use Spring Shell 3.x legacy annotations:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
class InventoryImportCommands {

    private final InventoryImportCoordinator coordinator;
    private final ImportOperationService operationService;

    InventoryImportCommands(
            InventoryImportCoordinator coordinator,
            ImportOperationService operationService) {
        this.coordinator = coordinator;
        this.operationService = operationService;
    }

    @ShellMethod(
            key = "inventory-import-start",
            value = "Start inventory import in the background.")
    public String start(
            @ShellOption(value = {"--file"}, help = "Path to the CSV file.") String file,
            @ShellOption(value = {"--on-error"}, defaultValue = "continue",
                    help = "Error handling policy: continue or stop.") String onError) {
        ImportRequest request = ImportRequest.from(file, onError);
        String operationId = coordinator.start(request, currentActor());
        return "Accepted operation " + operationId
                + ". Use inventory-import-status --operation-id " + operationId;
    }

    @ShellMethod(
            key = "inventory-import-run",
            value = "Run inventory import synchronously and wait for the result.")
    public String run(
            @ShellOption(value = {"--file"}, help = "Path to the CSV file.") String file,
            @ShellOption(value = {"--on-error"}, defaultValue = "continue",
                    help = "Error handling policy: continue or stop.") String onError) {
        ImportRequest request = ImportRequest.from(file, onError);
        return operationService.format(coordinator.run(request, currentActor()));
    }

    @ShellMethod(
            key = "inventory-import-status",
            value = "View the status of an inventory import operation.")
    public String status(
            @ShellOption(value = {"--operation-id"}) String operationId) {
        return operationService.format(operationService.getSummary(operationId));
    }

    @ShellMethod(
            key = "inventory-import-cancel",
            value = "Request stopping an inventory import operation.")
    public String cancel(
            @ShellOption(value = {"--operation-id"}) String operationId) {
        return operationService.requestCancel(operationId)
                ? "Requested cancellation for " + operationId
                : "Operation has already finished or cannot be cancelled: " + operationId;
    }

    @ShellMethod(
            key = "inventory-import-results",
            value = "View row-by-row results of an operation.")
    public String results(
            @ShellOption(value = {"--operation-id"}) String operationId) {
        return operationService.formatRows(operationId);
    }

    private String currentActor() {
        // Obtain actor from the application's authentication mechanism; do not accept an arbitrary actor from the command.
        return "operator-from-security-context";
    }
}
```

`currentActor()` is the integration point with actual authentication; the illustrative string is not a production identity. The command adapter does not modify the database directly or decide transaction boundaries. It passes parsed input to the coordinator/service and formats output.

`ImportRequest.from()` must parse the policy into an enum and validate the file before creating an operation:

```java
import java.util.Locale;

enum ErrorPolicy {
    CONTINUE, STOP;

    static ErrorPolicy parse(String value) {
        try {
            return ErrorPolicy.valueOf(value.trim().toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException(
                    "--on-error accepts only continue or stop.");
        }
    }
}
```

Verify that the file exists, is a regular file, is readable, stays within size limits, and resides within an allowed import directory. Normalize paths to prevent path traversal if users are not permitted to read arbitrary files on the host.

## Displaying the Summary and Per-Row Results

Example summary when using `continue`:

```text
Operation: op-123
Status: PARTIAL
File: stock.csv
Read: 5
Applied: 2
Rejected: 3
Failed: 0
Skipped: 0
Duration: 1.42s
```

Example result table:

| Row | SKU | Status | Error code |
|---:|---|---|---|
| 2 | SKU-001 | APPLIED | — |
| 3 | SKU-002 | REJECTED | PRICE_MUST_BE_NON_NEGATIVE |
| 4 | SKU-404 | REJECTED | SKU_NOT_FOUND |
| 5 | SKU-003 | APPLIED | — |
| 6 | SKU-004 | REJECTED | QUANTITY_MUST_BE_NON_NEGATIVE |

Never include stack traces in user-facing result tables. Stable error codes let scripts or support tooling categorize failures; short messages explain how to fix data. Stack traces and connection details belong strictly in secret-sanitized logs.

## Behavior by Scenario

### Scenario A: continue

```text
inventory-import-run --file data/stock.csv --on-error continue
```

The worker processes every row. Valid rows commit; invalid rows save `REJECTED`. The operation finishes as `PARTIAL` because both successful and rejected results occurred. Already `APPLIED` rows are not rolled back.

### Scenario B: stop

```text
inventory-import-run --file data/stock.csv --on-error stop
```

The worker stops after the first failure. With the sample data, row 2 is applied, row 3 is rejected, and remaining rows are marked `SKIPPED`. The operation finishes as `PARTIAL` because an update committed before stopping.

### Scenario C: Cancelling a Running Operation

In the REPL:

```text
inventory-import-start --file data/large-stock.csv --on-error continue
inventory-import-status --operation-id op-123
inventory-import-cancel --operation-id op-123
inventory-import-status --operation-id op-123
inventory-import-results --operation-id op-123
```

The worker completes the current row's transaction and then halts before the next row. If any rows committed, the final status is `CANCELLED_PARTIAL`; if none committed, it is `CANCELLED`.

Do not rely on `Ctrl+C` as the sole cancellation mechanism for background operations. Once `start` returns, the worker runs as a separate task; `Ctrl+C` may only interrupt shell input. Use the cancel command so the request carries state and can be audited.

### Scenario D: Technical Error Mid-Operation

Suppose row 4 hits a database timeout. Row 4's transaction rolls back; the worker records `FAILED` if the database remains reachable to persist the outcome. Under the `continue` policy, subsequent rows can proceed if the error is classified as transient and retry policy permits. Under the `stop` policy, the worker halts and marks remaining rows `SKIPPED`.

Never retry indefinitely. When retrying a row, reuse the same operation ID and row number, and check existing row results before re-applying. If it cannot be determined whether the previous transaction committed, transition the operation to a reconciliation-needed state rather than guessing.

## Integration Testing

Tests must verify transaction boundaries, policies, and cancellation behavior. Simply mocking repositories will not prove that row mutations and row results actually commit or roll back together.

| Test Scenario | What to Verify |
|---|---|
| All rows valid | All `APPLIED`, operation `COMPLETED` |
| One row fails business rule, continue policy | Failing row `REJECTED`; subsequent rows still processed |
| One row fails business rule, stop policy | Failing row `REJECTED`; subsequent rows `SKIPPED` |
| Technical error inside one row | That row's transaction rolls back; earlier committed rows remain |
| Saving row result fails after update | Both product update and row result roll back in the same transaction |
| Cancel requested before first row | Zero rows applied; operation `CANCELLED` |
| Cancel requested while a row is running | Current row finishes/rolls back; next row does not start |
| Cancel after operation is terminal | Request rejected or reports already finished |
| Same operation/row re-processed | Unique key and row result check prevent duplicate application |
| Executor queue full | Operation does not stay `QUEUED` indefinitely |
| File modified before resume | Checksum mismatch; requires reconciliation or a new operation |
| User lacks permission to cancel operation | Request rejected and state unchanged |

### Testing Per-Row Transactions

Use a real test database or Testcontainers to verify:

1. Call `rowProcessor.apply()` with a valid row and verify both the product and row result commit.
2. Call with a business-invalid row and verify the `REJECTED` row result is saved while the product remains unchanged.
3. Simulate a technical failure after modifying the entity but before saving the row result; verify both changes roll back.
4. Call again with the same `operationId` and `rowNumber`; verify no second update occurs.

Ensure tests invoke `InventoryRowProcessor` through a Spring bean/proxy so `@Transactional(REQUIRES_NEW)` actually applies. Never instantiate the object with `new` and expect transaction annotations to take effect.

### Testing Commands with ShellTestClient

With Spring Shell 3.x, `@ShellTest` and `ShellTestClient` test the command adapter without opening a real terminal:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
class InventoryImportCommandTests {

    @Autowired
    ShellTestClient client;

    @MockBean
    InventoryImportCoordinator coordinator;

    @MockBean
    ImportOperationService operationService;

    @BeforeEach
    void setUp() {
        when(coordinator.start(any(ImportRequest.class), anyString()))
                .thenReturn("op-123");
    }

    @Test
    void startCommandReturnsOperationId() {
        var session = client.nonInterative("inventory-import-start",
                "--file", "data/stock.csv",
                "--on-error", "continue").run();

        assertThat(session.screen().lines())
                .anyMatch(line -> line.contains("Accepted operation"));
        assertThat(session.screen().lines())
                .anyMatch(line -> line.contains("inventory-import-status"));
    }
}
```

In Spring Shell 3.4.2 and later, the method was renamed to `nonInteractive(...)`; earlier minor versions used `nonInterative(...)` (the older API spelling). Mock the coordinator or use a dedicated test fixture to test the command adapter without launching a real worker. Use separate integration tests to verify the executor, transactions, and database.

## Handling Shutdown and Recovery After Restart

An in-process CLI `TaskExecutor` is not a durable job queue. If the process is killed, power fails, or the container is removed, a running task can stop between rows. Therefore:

- Persist operations and row results in a database rather than keeping them only in heap memory.
- Write the `APPLIED` row result in the same transaction as the inventory mutation.
- On restart, find operations stuck in `RUNNING` or `CANCEL_REQUESTED` past a timeout and mark them for reconciliation.
- Resume only when the file checksum matches and row results clearly identify which rows committed.
- If jobs must survive restarts or span multiple instances, use a durable queue/job scheduler instead of an in-process CLI executor.

On shutdown, the executor can wait for a bounded interval. If the worker has not finished by the deadline, the process may still exit. Do not claim graceful shutdown guarantees every operation finishes; maintain a recovery procedure backed by the operation ledger.

## Security and Operations

- Only authorized users may view results or cancel operations.
- Verify file permissions and allowed import directories; disallow path traversal.
- Cap file size, row count, and concurrent operations.
- Never write full CSV payloads, personal data, or secrets to logs.
- Record actor, operation ID, file checksum, policy, and cancellation timestamp in audit logs.
- Never leak SQL, stack traces, or infrastructure details in business messages.
- Disallow cancelling terminal operations or operations belonging to another actor/tenant unless policy permits.
- Define retention policies for operations and row results; keep them long enough for reconciliation and auditing.

## Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| One failing row rolls back the entire file | Single transaction wrapping the whole batch | Split transactions per row or per intentional small batch |
| Rejected row has no recorded result | Business exception exits transaction without saving row result | Catch business exception and save `REJECTED` inside the row transaction |
| Database error recorded as validation | Catching every exception and treating it as a business error | Separate business exceptions from technical exceptions |
| Cancelled, yet worker updates many more rows | Cancellation flag checked only at operation start | Check between rows and before finalizing |
| Cancellation loses already-committed rows | Trying to roll back a giant transaction or delete old results | Use cooperative cancellation; preserve committed row transactions |
| Two workers apply the same row | Missing unique constraint/operation claim | Add unique key on operation/row and atomic claiming |
| Operation shows RUNNING after process died | State updated only in memory | Persist operation ledger and reconcile on restart |
| `@Transactional` has no effect | Self-invocation or object created with `new` | Call through a separate Spring proxy/bean |
| Executor rejects task while operation stays QUEUED | `TaskRejectedException` unhandled | Mark submission failed and return a clear message |
| Start command returns and script process exits | Background task tied to CLI process lifetime | Use synchronous `run` command for scripts or a separate durable worker |
| Ctrl+C does not cancel background operation | Interrupting the shell does not cancel the worker | Use `inventory-import-cancel` |
| File contents changed before recovery | Input checksum/identity not stored | Store SHA-256 and require file match on resume |

## Extension Exercises

1. Add `--dry-run` to validate the entire file without updating inventory.
2. Add `--max-errors` to halt once error counts exceed a threshold.
3. Add an `inventory-import-export-errors` command to export `REJECTED`/`FAILED` rows to CSV.
4. Add bounded retries for transient errors while keeping the same operation ID and row number.
5. Add optimistic locking to products to avoid overwriting concurrent user updates during an import.
6. Add an `inventory-import-reconcile` command for operations interrupted when the process stopped.
7. Add audit logging for the actor requesting cancellation and the final outcome.
8. Write concurrency tests where two operations update the same SKU simultaneously.

## Completion Criteria

- [ ] Can start imports with `inventory-import-start` in the REPL and receive an operation ID.
- [ ] Can run `inventory-import-run` synchronously for scripts and CI.
- [ ] Accepts `continue` and `stop`; rejects invalid policies.
- [ ] Distinguishes business errors (`REJECTED`) from technical errors (`FAILED`).
- [ ] Each valid row commits independently; later row failures do not roll back earlier rows.
- [ ] Inventory updates and `APPLIED` row results commit in the same transaction.
- [ ] Can inspect status, summary, and row-by-row results.
- [ ] Cancellation stops at safe boundaries while preserving committed rows.
- [ ] Tests cover partial updates, stop policy, cancellation, executor rejection, and duplicate row processing.
- [ ] A reconciliation mechanism exists for incomplete operations after restart.

## References

- [Spring Shell 3.3 — Legacy Annotation](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/legacyannotation.html): registering commands with `@ShellComponent`, `@ShellMethod`, and `@ShellOption`.
- [Spring Shell 3.4 — Options](https://docs.spring.io/spring-shell/reference/3.4/options/index.html): options, positional parameters, and command method binding.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): semantics of `REQUIRED`, `REQUIRES_NEW`, and independent transactions.
- [Spring Framework 6.2 — Propagation API](https://docs.spring.io/spring-framework/docs/6.2.7/javadoc-api/org/springframework/transaction/annotation/Propagation.html): `Propagation` enum used in `@Transactional`.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `TaskExecutor`, `ThreadPoolTaskExecutor`, pool configuration, and lifecycle.
- [Spring Framework 6.2 — ThreadPoolTaskExecutor API](https://docs.spring.io/spring-framework/docs/6.2.5/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html): core/max pool, queue capacity, task submission, and monitoring.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction abstraction and declarative transaction management.
