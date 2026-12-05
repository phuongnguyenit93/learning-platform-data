# Transaction Boundaries for a Single Command or a Batch of Records

A CLI command might update multiple tables, import hundreds of records, or create related data in a single operation. If the program stops partway through, data could be only partially written. Spring transaction management helps define which unit of work must commit together and which parts can commit independently.

With Spring Shell, a command is the point that receives input and returns output to the terminal. Transaction boundaries should be designed around a clearly identifiable business unit: an entire command execution, a chunk of records, or an individual record. This article explains how to choose boundaries, use `@Transactional` and `TransactionTemplate`, handle rollbacks, and write tests to verify that data is actually committed or rolled back.

## 1. What do transactions protect?

A transaction groups multiple data operations into a single unit. For relational database transactions, the goals are commonly described by the four ACID properties:

- **Atomicity:** either all operations in the transaction are committed, or all are rolled back.
- **Consistency:** data constraints hold after the transaction completes.
- **Isolation:** concurrent transactions do not observe intermediate state in a way that violates the chosen isolation level.
- **Durability:** committed data is durably persisted according to the guarantees of the database management system.

For example, an `account-transfer` command needs to debit a source account and credit a destination account. If only one operation is persisted, the total balance will be wrong. Both operations must run inside the same transaction:

```text
account-transfer
       |
       v
  BEGIN TRANSACTION
       |
       +---- debit source account
       |
       +---- credit destination account
       |
       v
  COMMIT if everything succeeds
  ROLLBACK if a rollback-triggering error occurs
```

Transactions do not automatically guarantee business correctness. They only manage committing/rolling back participating resources. The command must still validate amounts, access permissions, account existence, and other rules.

## 2. Spring Shell commands and service transactions

In Spring Shell 4, commands are declared with `@Command` on methods of a Spring bean, typically a class annotated with `@Component`. Command methods receive arguments/options, invoke services, and return content to the shell.

Responsibilities should be divided as follows:

```text
User / script
        |
        v
Spring Shell command bean
  - reads options and arguments
  - reads/parses input files
  - invokes service
  - presents result or error
        |
        v
Application service (@Transactional)
  - validates business rules
  - writes to multiple repositories
  - returns business result
        |
        v
TransactionManager
  - BEGIN / COMMIT / ROLLBACK
```

The command is the terminal adapter. The service defines the business unit requiring consistency. Placing `@Transactional` on a public service method lets the same logic be called from Spring Shell, REST APIs, schedulers, or tests without depending on the caller interface.

Technically, a command class is also a Spring bean and could participate in a transaction proxy if the method were invoked through a proxy. However, data boundaries should not depend on how Spring Shell invokes command methods. Isolating transactions in the service clarifies business scope and avoids holding transactions open during input parsing or output printing.

## 3. Choosing scope: one command, one chunk, or one record

There is no single boundary suitable for every command. Choose based on consistency requirements and data volume.

| Boundary | How it works | When suitable | Trade-offs |
|---|---|---|---|
| Entire command | All changes from one invocation commit together | Small business operation requiring all-or-nothing | Transaction can be long if processing large amounts of data |
| A chunk of N records | Each group commits independently | Large imports where earlier committed groups are acceptable if a later group fails | Requires progress reporting and safe rerun support |
| Per record | Each record has its own transaction | Independent records where per-item failure isolation is desired | Many begin/commit cycles, higher overhead |

Example importing 1,000 rows:

- One transaction for all 1,000 rows: if row 999 fails, all 1,000 rows roll back.
- Chunks of 100 rows: 10 transactions; if chunk 7 fails, the first 6 chunks remain committed and chunk 7 rolls back.
- One transaction per row: up to 1,000 transactions; a failing row does not affect rows committed earlier.

Agree on this policy with command users. An “import failed” message must make clear whether earlier chunks were saved or the entire run was rolled back.

## 4. Boundary for an entire command

For commands with moderate data volume requiring all-or-nothing semantics, create a public service method annotated with `@Transactional`.

Example invoice management application. The command reads and parses the file first; the service validates the whole batch and persists the invoices in one transaction.

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class InvoiceCommands {

    private final InvoiceCsvReader csvReader;
    private final InvoiceImportService importService;

    public InvoiceCommands(
            InvoiceCsvReader csvReader,
            InvoiceImportService importService) {
        this.csvReader = csvReader;
        this.importService = importService;
    }

    @Command(name = "invoice-import", description = "Import invoices from a CSV file")
    public String importInvoices(@Option(longName = "file") String file) {
        try {
            List<InvoiceInput> rows = csvReader.read(Path.of(file));
            ImportSummary summary = importService.importAll(rows);
            return "Imported " + summary.importedCount() + " invoices.";
        }
        catch (IOException ex) {
            throw new IllegalArgumentException("Cannot read input file: " + file, ex);
        }
        catch (ImportRejectedException ex) {
            return "Import rejected: " + ex.getMessage();
        }
    }
}
```

Exception type:

```java
public class ImportRejectedException extends Exception {
    public ImportRejectedException(String message) {
        super(message);
    }
}
```

Service:

```java
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InvoiceImportService {

    private final InvoiceRepository invoiceRepository;
    private final InvoiceValidator validator;

    public InvoiceImportService(
            InvoiceRepository invoiceRepository,
            InvoiceValidator validator) {
        this.invoiceRepository = invoiceRepository;
        this.validator = validator;
    }

    @Transactional(rollbackFor = ImportRejectedException.class)
    public ImportSummary importAll(List<InvoiceInput> rows)
            throws ImportRejectedException {

        validator.validateAll(rows);
        List<Invoice> invoices = rows.stream()
                .map(Invoice::from)
                .toList();

        invoiceRepository.saveAll(invoices);
        invoiceRepository.flush();

        return new ImportSummary(invoices.size());
    }
}
```

`InvoiceRepository` in this example can be a Spring Data `JpaRepository<Invoice, Long>`. `flush()` pushes pending ORM changes to the database so some constraint errors surface earlier; the actual commit is still performed by the transaction interceptor after the method finishes.

Key points to note:

1. File reading and CSV parsing happen before opening the transaction, reducing connection and lock hold time.
2. `importAll()` is a public method on a Spring bean called from another bean through a proxy.
3. All repository operations inside the method participate in the same default transaction.
4. If validation throws `ImportRejectedException`, `rollbackFor` triggers rollback even though it is a checked exception.
5. When the service returns normally through the proxy, the transaction has been committed; if commit fails, an error may be thrown at the service call site.

For small datasets requiring command-wide atomicity, this is usually the clearest choice.

## 5. Enabling transaction management and the transaction manager

`@Transactional` is metadata. It takes effect only when the application has transaction infrastructure and a matching transaction manager.

In Spring Boot applications using JDBC or Spring Data JPA, starters and datasources typically enable Boot to auto-configure the corresponding transaction manager. If configuring Spring Framework manually, you can enable annotation-driven transaction management and declare a `PlatformTransactionManager`:

```java
import javax.sql.DataSource;

import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
public class TransactionConfiguration {

    @Bean
    PlatformTransactionManager transactionManager(DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

With JPA, use `JpaTransactionManager` tied to an `EntityManagerFactory`; do not arbitrarily substitute `DataSourceTransactionManager` for JPA transactions. If the application has multiple datasources or multiple transaction managers, select the right manager via qualifier/name on `@Transactional`.

Do not declare a dummy transaction manager or merely add annotations without configuration. Verify the actual `PlatformTransactionManager`/`TransactionManager` bean in the application context.

## 6. `@Transactional` defaults and rollback rules

Important defaults of Spring `@Transactional`:

| Attribute | Default |
|---|---|
| `propagation` | `REQUIRED` |
| `isolation` | `DEFAULT` of the transaction manager/database |
| `readOnly` | `false` |
| `timeout` | Default of the transaction system or unlimited |
| Rollback | `RuntimeException` and `Error` |
| Checked exception | Does not roll back by default |

If a checked exception must also roll back, declare:

```java
@Transactional(rollbackFor = ImportRejectedException.class)
public ImportSummary importAll(List<InvoiceInput> rows)
        throws ImportRejectedException {
    // ...
}
```

`noRollbackFor` can be used for exception types where business logic intentionally commits anyway. Use this option sparingly because readers may mistakenly assume a failed run did not persist data.

For business errors requiring rollback, the clearest approach is throwing an appropriate exception so it passes through the transaction proxy. Do not catch the exception and return an error string inside a transactional method without marking rollback.

## 7. Why catching exceptions inside a transaction can commit data

The transaction interceptor decides whether to commit or roll back based on method outcome and rollback rules. If code catches an exception and returns normally, the interceptor may treat the method as having completed successfully.

Error-prone example:

```java
@Transactional
public ImportSummary importAll(List<InvoiceInput> rows) {
    try {
        invoiceRepository.saveAll(map(rows));
        riskyUpdate();
        return new ImportSummary(rows.size());
    }
    catch (RuntimeException ex) {
        return new ImportSummary(0); // Method returns normally
    }
}
```

When the exception has not marked the transaction rollback-only, returning normally can cause prior changes to commit. Some persistence errors mark the transaction rollback-only automatically; do not rely on that behavior as a general policy.

A clearer pattern is letting the exception exit the service, then turning it into a CLI message in the command layer:

```java
@Command(name = "invoice-import")
public String importInvoices(@Option(longName = "file") String file) {
    try {
        return importService.importAll(csvReader.read(Path.of(file))).message();
    }
    catch (ImportRejectedException ex) {
        // The service proxy already handled rollback before the exception reached here.
        return "Import rejected: " + ex.getMessage();
    }
}
```

If you need to record an error inside a transaction and intentionally continue, design an explicit rollback policy—such as using `TransactionStatus.setRollbackOnly()` with `TransactionTemplate`, or isolating each failing unit into its own transaction.

## 8. Understanding proxies and the self-invocation pitfall

In default mode, Spring applies `@Transactional` using an AOP proxy. Only calls passing through the proxy are handled by the transaction interceptor. One method calling another method on the same object (`this.otherMethod()`) does not go through the proxy.

Example that does not create a transaction as expected:

```java
@Service
public class ImportService {

    public void importCommand() {
        saveAll(); // self-invocation
    }

    @Transactional
    public void saveAll() {
        // Not intercepted by the proxy when called from importCommand() on the same object.
    }
}
```

Move the transactional method into a separate bean:

```java
@Service
public class ImportCommandService {

    private final InvoiceWriter invoiceWriter;

    public ImportCommandService(InvoiceWriter invoiceWriter) {
        this.invoiceWriter = invoiceWriter;
    }

    public void runImport(List<InvoiceInput> rows) {
        invoiceWriter.saveAll(rows); // Call goes through Spring proxy
    }
}

@Service
public class InvoiceWriter {

    @Transactional
    public void saveAll(List<InvoiceInput> rows) {
        // Write data inside transaction.
    }
}
```

Prefer public methods on concrete Spring beans and constructor injection. Never instantiate services manually with `new`, because that object lives outside the Spring container and has no transactional proxy.

## 9. Transaction boundaries for a chunk of records

For large files, holding one transaction for the entire file can make the transaction long-running, hold locks/connections for a long time, and grow persistence context memory. If business rules allow partial commits before a later chunk fails, split the file into chunks.

Example with a non-transactional orchestrator and a separate writer bean committing one chunk per call:

```java
@Component
public class CustomerImportCommands {

    private final CsvCustomerReader reader;
    private final CustomerChunkWriter chunkWriter;

    public CustomerImportCommands(
            CsvCustomerReader reader,
            CustomerChunkWriter chunkWriter) {
        this.reader = reader;
        this.chunkWriter = chunkWriter;
    }

    @Command(name = "customer-import")
    public String importCustomers(
            @Option(longName = "file") String file,
            @Option(longName = "chunk-size") int chunkSize) {

        int committed = 0;

        for (List<CustomerInput> chunk : reader.readChunks(Path.of(file), chunkSize)) {
            chunkWriter.writeChunk(chunk);
            committed += chunk.size();
        }

        return "Committed " + committed + " records.";
    }
}
```

Writer:

```java
@Service
public class CustomerChunkWriter {

    private final CustomerRepository repository;

    public CustomerChunkWriter(CustomerRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void writeChunk(List<CustomerInput> chunk) {
        repository.saveAll(chunk.stream()
                .map(Customer::from)
                .toList());
        repository.flush();
    }
}
```

In this example, each call to `writeChunk()` passes through the proxy and starts its own transaction because there is no outer transaction. The default `REQUIRED` propagation starts a transaction when none exists, commits when the chunk succeeds, and rolls back the current chunk when a rollback-triggering exception escapes the method.

Failure policy for a failing chunk must be defined:

- **Stop immediately:** earlier chunks remain committed; the failing chunk rolls back; subsequent chunks do not run.
- **Record and continue:** continue only if errors can be safely isolated and each chunk has an independent transaction. Clearly report succeeded/failed record counts.
- **Retry:** retry only when the operation is safe to repeat or uses an idempotency key.

Do not place `@Transactional` on the orchestrator if the goal is per-chunk commits; if the orchestrator opens an outer transaction, inner `REQUIRED` calls join that transaction and will not commit independently.

## 10. `REQUIRES_NEW` and when to use it

`Propagation.REQUIRED` is the default: join an existing transaction or create a new one if none exists.

`Propagation.REQUIRES_NEW` always creates a new physical transaction. If an outer transaction already exists, Spring suspends it while the new transaction executes.

```java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void writeAuditEntry(AuditEntry entry) {
    auditRepository.save(entry);
}
```

Situations where `REQUIRES_NEW` can be useful:

- Writing audit entries that must commit independently of the business transaction.
- Ensuring each chunk commits independently even when the caller holds a transaction.
- Recording failure status or progress under a separate policy.

In return, the outer transaction may continue holding a connection or locks while the new transaction runs. Overusing `REQUIRES_NEW` can exhaust the connection pool and cause resource contention. For chunked imports, it is usually better to keep the orchestrator non-transactional and use `REQUIRED` on the writer; use `REQUIRES_NEW` only when you truly need to isolate from an active outer transaction.

`NESTED` typically relies on savepoints and only works if the transaction manager/resource supports them. Do not assume `NESTED` works with every JPA provider or every database.

## 11. TransactionTemplate for dynamic boundaries

When transaction boundaries depend on loops or runtime configuration, `TransactionTemplate` is an explicit programmatic choice. Spring recommends it for imperative transaction management instead of calling `PlatformTransactionManager` directly in most cases.

```java
import java.util.List;

import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class CustomerChunkTransaction {

    private final TransactionTemplate transactionTemplate;
    private final CustomerRepository repository;

    public CustomerChunkTransaction(
            PlatformTransactionManager transactionManager,
            CustomerRepository repository) {
        this.transactionTemplate = new TransactionTemplate(transactionManager);
        this.transactionTemplate.setTimeout(30);
        this.repository = repository;
    }

    public void writeChunk(List<Customer> customers) {
        transactionTemplate.executeWithoutResult(status -> {
            repository.saveAll(customers);
            repository.flush();
        });
    }
}
```

Each call to `executeWithoutResult(...)` executes the callback inside a transaction managed by the template. If the callback throws a runtime exception, the template rolls back and rethrows the error to the caller.

You can also explicitly mark rollback-only:

```java
transactionTemplate.executeWithoutResult(status -> {
    repository.saveAll(customers);
    if (businessRuleFailed(customers)) {
        status.setRollbackOnly();
    }
});
```

When using `TransactionTemplate`, keep timeout/isolation settings fixed for shared instances. If different flows need different transaction settings, create separate templates instead of mutating a concurrently used instance.

Choose `@Transactional` when the boundary naturally aligns with a business method. Choose `TransactionTemplate` when wrapping dynamic code blocks, iterative loops, or transaction policies that vary per chunk.

## 12. When should you use Spring Batch?

A hand-written chunk loop may suffice for moderate files. When a large import process requires restartability, retries, skipping, checkpoints, progress tracking, and metrics, consider Spring Batch.

Spring Batch uses chunk-oriented processing: read and process items one by one, buffer up to the `commit-interval`, write the entire chunk using `ItemWriter`, and then commit the transaction. Example:

```java
@Bean
Step importCustomers(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<CustomerInput> reader,
        ItemProcessor<CustomerInput, Customer> processor,
        ItemWriter<Customer> writer) {

    return new StepBuilder("importCustomers", jobRepository)
            .<CustomerInput, Customer>chunk(100, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}
```

In this example, each chunk of 100 items is one step transaction. A `commit-interval` of 1 commits after every single item; that can incur higher begin/commit overhead than processing a reasonably sized batch.

Choose Spring Batch when a command effectively launches a lifecycle-managed batch job. Spring Shell can serve as the interface to launch jobs and display `JobExecution`/`ExitStatus`, while Spring Batch manages chunked reading, processing, writing, and committing.

## 13. Checking and validating data before the transaction

Not everything belongs inside a transaction. The following operations should normally happen before opening a write transaction:

- Verifying file existence and read permissions.
- Parsing CSV/JSON and determining encoding.
- Checking syntax, format, and required fields.
- Counting lines and computing file checksums.
- Pure data transformations that do not depend on the database.

Checks that need to read current database state or enforce constraints during writes may need to run inside the transaction. However, pre-write checks do not replace database constraints: two concurrent commands can still pass the check simultaneously and race to write data.

Use unique constraints, foreign keys, optimistic locking, or appropriate concurrency controls as the final safeguard. When a constraint is violated, the transaction must roll back according to the chosen policy.

## 14. Side effects outside the database transaction

`@Transactional` with `PlatformTransactionManager` generally manages database resources participating in the same transaction. It does not automatically undo:

- HTTP requests already sent to external systems.
- Emails already sent.
- Files already written or renamed.
- Messages already published to non-transactional brokers.
- Tasks already launched on another thread.

For example, a command updates the database and sends an email directly inside the transaction. If sending the email succeeds yet the database commit fails, the recipient still receives an email about an unsaved change.

For events that must be emitted after data commits, use transaction-bound event listeners or the transactional outbox pattern. An outbox writes events in the same database transaction as business data; a separate worker reads the outbox and dispatches messages with retry and idempotency.

Avoid long remote service calls inside transactions whenever possible. Holding connections and locks while waiting on the network increases contention and timeout risk.

## 15. Idempotency and rerunning commands

With independent chunk commits, a process might crash after one chunk commits but before progress is recorded elsewhere. When rerun, the same chunk may be processed again.

To make commands safe to retry:

- Accept a stable `run-id` for an import execution.
- Identify the business key of each record, such as `externalId`.
- Use unique constraints or explicit upsert rules.
- Record checkpoints/progress in the same transaction as chunk data when state consistency is required.
- Persist chunk status: pending, committed, failed.
- Avoid duplicate side effects on retry; use idempotency keys with external systems if their APIs support them.

For example, an import progress table can store `(run_id, chunk_number)` with a unique constraint. Within the same transaction that writes the chunk, update the corresponding chunk to `COMMITTED`. If the transaction rolls back, both data and chunk status roll back together.

Idempotency does not replace transactions. Transactions protect atomicity of a unit; idempotency makes re-processing the same unit safe.

## 16. Testing transaction boundaries

Do not just assert that the command prints a success message. Verify database state after both success and failure scenarios.

Example integration test for a command-wide transaction. This test does not annotate itself with `@Transactional`, so service commit/rollback outcomes can be observed directly:

```java
@SpringBootTest
class InvoiceImportServiceTests {

    @Autowired
    InvoiceImportService importService;

    @Autowired
    InvoiceRepository invoiceRepository;

    @Test
    void rejectsInvalidBatchBeforeWriting() {
        List<InvoiceInput> rows = List.of(
                new InvoiceInput("INV-001", 100),
                new InvoiceInput("INV-INVALID", -10));

        assertThrows(ImportRejectedException.class,
                () -> importService.importAll(rows));

        assertEquals(0, invoiceRepository.count());
    }
}
```

Real tests must initialize clean test data and choose an appropriate test database. If the test method itself carries `@Transactional`, the test framework may roll back the test transaction at the end; that can sometimes obscure whether the service committed an independent transaction as intended.

The test above verifies that an invalid batch is rejected before writing. To prove rollback of changes already written before a failure occurs, add a test using a test double/failure hook that throws an exception after `saveAll()` or after a first repository operation; after the service proxy throws, assert that the earlier operation's data is also absent from the database.

The test matrix should include:

| Case | Whole-command boundary | Chunk boundary |
|---|---|---|
| All data valid | All commit | All chunks commit |
| Error mid-write | Whole command rolls back | Current chunk rolls back; earlier chunks stay |
| Checked exception | Verify `rollbackFor` | Verify writer rollback policy |
| Runtime exception | Rolls back by default | Current chunk rolls back |
| Retry with same run ID | No duplicate records | Does not rewrite committed chunks |
| Two concurrent commands | Constraints/isolation protect data | Constraints/isolation protect each chunk |
| Event send fails after DB commit | Verify outbox/retry | Verify outbox inside chunk transaction |

In addition to integration tests, you can use `TransactionSynchronizationManager.isActualTransactionActive()` in tests or diagnostic logs to confirm code is executing within a transaction. Do not keep this internal check in regular business logic.

## 17. Common issues

| Symptom | Cause | Solution |
|---|---|---|
| `@Transactional` does not roll back | Missing transaction manager/infrastructure or call bypasses proxy | Check transaction configuration and Spring beans |
| Method is annotated transactional yet has no transaction | Self-invocation or object instantiated with `new` | Extract to another bean and call through proxy |
| Checked exception still commits data | Default only rolls back RuntimeException/Error | Declare `rollbackFor` or use an appropriate runtime exception |
| Exception caught yet data still commits | Transactional method returned normally | Let exception exit proxy or mark rollback-only |
| Earlier chunks saved even though command failed | Each chunk is an independent transaction | Clearly report partial progress and support resume/idempotency |
| `REQUIRES_NEW` exhausts connection pool | Outer transaction is suspended while still holding resources | Avoid long outer transactions; use only when isolation is required |
| Large import is slow or holds locks long | Single transaction for the entire file | Split into chunks or use Spring Batch |
| `saveAll()` assumed to commit | `saveAll` does not mean commit; flush and commit are separate steps | Understand transaction proxies and verify post-commit state |
| Email sent yet DB rolled back | Email does not participate in database transaction | Use outbox or post-commit processing with retries |
| Retry creates duplicate records | Missing idempotency key/unique constraint | Use run IDs, business keys, and governed upserts |
| Transaction does not cover new thread | Imperative transactions are typically bound to executing thread | Propagate work through proper transaction management; do not spawn threads inside a transaction |

## 18. Transaction design checklist for commands

- [ ] Identified the business unit that must commit together.
- [ ] Chose transaction scope: entire command, per chunk, or per record.
- [ ] Command handles only input/output; service owns business transactions.
- [ ] Transactional method is a public method on a Spring-managed bean invoked via proxy.
- [ ] Appropriate `PlatformTransactionManager` exists for JDBC/JPA resources.
- [ ] Rollback rules defined for checked and unchecked exceptions.
- [ ] Exceptions are not swallowed inside transactions when rollback is needed.
- [ ] File parsing and syntax checks happen before write transactions when possible.
- [ ] Chunk size chosen based on data volume, duration, and lock contention.
- [ ] When chunks commit separately, partial success, resume, and retry policies are defined.
- [ ] Unique constraints/idempotency keys exist to prevent duplicate writes.
- [ ] Non-database side effects are handled with outbox or proper consistency patterns.
- [ ] Database state tested after both commit and rollback.
- [ ] Command behavior verified when transaction commit fails.
- [ ] For large batches needing restart/retry/skip/checkpoint, Spring Batch has been considered.

## References

1. [Spring Shell 4 – Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html) – command methods declared on Spring beans.
2. [Spring Shell 4 – `@Command` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html) – annotation marking command methods and requiring the declaring class to be a Spring bean.
3. [Spring Framework – Using `@Transactional`](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html) – transaction proxies, propagation, isolation, timeout, and rollback defaults.
4. [Spring Framework – Rolling Back a Declarative Transaction](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html) – rollback rules for checked/unchecked exceptions.
5. [Spring Framework – Programmatic Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html) – `TransactionTemplate` and `PlatformTransactionManager`.
6. [Spring Framework – Transaction Abstraction](https://docs.spring.io/spring-framework/reference/data-access/transaction/strategies.html) – `PlatformTransactionManager` and `ReactiveTransactionManager`.
7. [Spring Batch – Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html) – reading, processing, and writing chunks inside transactions.
8. [Spring Batch – Commit Interval](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/commit-interval.html) – choosing item count before each commit.

Transaction boundaries determine how cleanly a command can recover when errors occur. For small operations needing atomicity, use a single transactional service method for the entire business operation. For large imports where partial progress is acceptable, commit in chunks and design idempotency, checkpoints, and partial success reporting. Let Spring's transaction proxy manage begin/commit/rollback, test actual database state, and handle side effects outside the database separately.
