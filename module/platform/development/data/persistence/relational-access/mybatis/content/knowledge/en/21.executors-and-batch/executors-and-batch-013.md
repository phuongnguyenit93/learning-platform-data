# Managing the Batch Executor in Spring Transactions

MyBatis's batch executor combines multiple DML executions into JDBC batch commands. When an application uses Spring to manage transactions, command batching and transaction completion belong to two different layers: MyBatis manages the batch queue, while Spring's transaction manager decides whether to commit or roll back the connection.

Understanding this separation prevents three common mistakes: assuming a successful mapper call means data is written; assuming `flushStatements()` commits; and using BATCH and SIMPLE mappers in the same transaction without controlling how they acquire `SqlSession`.

This lesson focuses on Java applications using MyBatis-Spring or MyBatis Spring Boot Starter, a transaction-capable database, and Spring's JDBC transaction manager.

## 1. Four Components Working Together

| Component | Responsibility in the transaction |
|---|---|
| Mapper proxy | Translates Java method calls into mapped statements and SQL parameters |
| `SqlSessionTemplate` | Provides thread-safe `SqlSession` usage in Spring integration; acquires the session matching the active transaction |
| `ExecutorType.BATCH` | Holds update/insert/delete operations in a JDBC batch and executes them upon flush |
| Spring transaction manager | Manages the transaction-bound connection and performs physical commit/rollback |

`SqlSessionTemplate` can be shared across threads. A `SqlSession` obtained directly from `SqlSessionFactory.openSession()` does not carry that guarantee. With Spring integration, application code should use mappers through templates rather than manually opening, holding, and closing sessions.

Within a Spring transaction, MyBatis-Spring typically reuses a session bound by `SqlSessionFactory` and the current transaction. That session has a fixed executor type. It also uses the connection bound to the Spring transaction if the transaction factory and `DataSource` configuration are compatible.

```mermaid
sequenceDiagram
    participant Caller as Caller
    participant Proxy as Spring Transaction Proxy
    participant Service as ImportService
    participant Session as Mapper / SqlSessionTemplate BATCH
    participant DB as Database
    Caller->>Proxy: importProducts(rows)
    Proxy->>Service: start method in transaction
    loop Each product
        Service->>Session: insert(row)
        Note over Session: add parameters to JDBC batch
    end
    Service->>Session: flushStatements()
    Session->>DB: executeBatch()
    Note over DB: DML executed, transaction still open
    Service-->>Proxy: normal return
    Proxy->>Session: synchronize SqlSession completion
    Note over Session: flush remaining batch if any
    Proxy->>DB: commit connection
    Proxy-->>Caller: return success
```

The diagram shows the normal success path; errors during flush or transaction completion can cause the outer call to throw an exception rather than returning normally.

## 2. Distinguish Batching, Flushing, and Committing

These three milestones are not interchangeable.

| Milestone | What can be concluded | What cannot yet be concluded |
|---|---|---|
| Mapper `insert()` returned | MyBatis accepted the operation into the batch or finished needed preparation | SQL has definitely been sent and accepted by the database |
| `flushStatements()` succeeded | Pending batches were asked to execute; `BatchResult` can be read | Spring transaction has committed |
| Transactional method called via proxy returned normally | Spring completed normal commit before returning control to caller | Data cannot be modified afterward by another actor |

Under the BATCH executor, the `int` returned from a mapper update is not the final affected row count. MyBatis may return an internal marker because JDBC has not executed the batch yet. Do not sum these values to report successfully imported rows.

`flushStatements()` shrinks pending data on the executor/driver side and provides an error-detection point. It does not:

- Make earlier rows persist independently of rolling back the current transaction.
- Release all locks or resources attached to the database transaction.
- Split one large transaction into multiple smaller transactions.

For example, flushing every 500 rows in a 10,000-row transaction still yields one 10,000-row transaction. If row 9,999 fails and the whole transaction rolls back, DML executed in earlier flushes rolls back as well, provided the tables and operations are transactional.

## 3. Configuring a Clear BATCH Access Path

The following example dedicates package `com.example.importing.mapper` to mappers running with BATCH. `SqlSessionFactory` is configured by MyBatis Spring Boot Starter from the same `DataSource` used by the transaction manager.

```java
package com.example.importing.config;

import javax.sql.DataSource;

import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@MapperScan(
    basePackages = "com.example.importing.mapper",
    sqlSessionTemplateRef = "batchSqlSessionTemplate"
)
public class ImportPersistenceConfig {

    @Bean("batchSqlSessionTemplate")
    public SqlSessionTemplate batchSqlSessionTemplate(
            SqlSessionFactory sqlSessionFactory) {
        return new SqlSessionTemplate(sqlSessionFactory, ExecutorType.BATCH);
    }

    @Bean("importTransactionManager")
    public PlatformTransactionManager importTransactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

If the application already has an appropriate transaction manager, reuse it and reference its bean name in `@Transactional`; there is no need to add another manager solely for BATCH. With multiple `DataSource`s or factories, add `@Qualifier` so relationships among factory, template, and transaction manager do not rely on default bean resolution.

Conditions to verify:

1. `SqlSessionFactory` and the transaction manager use the exact same `DataSource` for the transactional resource. Two pools pointing to the same database URL can still hand out two separate connections and two separate transactions.
2. The factory uses MyBatis-Spring's transaction integration, typically `SpringManagedTransactionFactory`. Do not replace it with a standalone JDBC transaction factory in this setup.
3. Import mappers are scanned with `batchSqlSessionTemplate`. Merely injecting a BATCH template into a service does not change the executor of mappers bound to a different template.
4. Do not scan the same mapper package across multiple configurations, causing duplicate mapper bean registrations or binding to the wrong template.

If an application has both SIMPLE and BATCH templates, give them clear names, declare corresponding scan paths, and inject via qualifiers. In Spring Boot, declaring a template manually can affect auto-configured beans; verify actual wiring instead of assuming a second default template always remains available.

## 4. An Import Service Within One Transaction

The sample data uses input-provided `sku` keys, avoiding dependence on retrieving auto-generated keys immediately after each insert.

```java
package com.example.importing.model;

import java.math.BigDecimal;

public record ImportProduct(String sku, String name, BigDecimal price) {
}
```

The mapper uses the same SQL shape for every row:

```java
package com.example.importing.mapper;

import com.example.importing.model.ImportProduct;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;

public interface ProductImportMapper {

    @Insert("""
        INSERT INTO product (sku, display_name, price)
        VALUES (#{row.sku}, #{row.name}, #{row.price})
        """)
    void insert(@Param("row") ImportProduct row);
}
```

The service controls flush timing while Spring manages transaction boundaries:

```java
package com.example.importing.service;

import java.util.List;

import com.example.importing.mapper.ProductImportMapper;
import com.example.importing.model.ImportProduct;
import org.mybatis.spring.SqlSessionTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductImportService {
    private static final int FLUSH_SIZE = 500;

    private final ProductImportMapper mapper;
    private final SqlSessionTemplate batchTemplate;

    public ProductImportService(
            ProductImportMapper mapper,
            @Qualifier("batchSqlSessionTemplate")
            SqlSessionTemplate batchTemplate) {
        this.mapper = mapper;
        this.batchTemplate = batchTemplate;
    }

    @Transactional(transactionManager = "importTransactionManager")
    public void importProducts(List<ImportProduct> rows) {
        int pending = 0;

        for (ImportProduct row : rows) {
            mapper.insert(row);
            pending++;

            if (pending == FLUSH_SIZE) {
                batchTemplate.flushStatements();
                pending = 0;
            }
        }

        if (pending > 0) {
            batchTemplate.flushStatements();
        }
    }
}
```

Java snippets use text blocks and records, assuming Java 17 or newer. `FLUSH_SIZE = 500` is purely illustrative; practical choices depend on parameter sizes, driver, memory limits, and database behavior.

The key point of the example is that the mapper and `flushStatements()` share a template with the same factory and the same BATCH executor. Accidentally using a SIMPLE template to flush can trigger an executor-switch error inside the transaction instead of flushing the import session.

The final flush is not strictly required for normal commit: MyBatis-Spring synchronizes the session and flushes remaining work when the transaction completes. Calling it explicitly places most batch execution errors at an easy-to-observe point in the service and lets you retrieve results when needed. It does not guarantee all errors surface before the service method exits; commit errors or deferred constraint checks can still surface at transaction completion.

Never call `commit()`, `rollback()`, or `close()` on `SqlSessionTemplate`. The template forbids application code from invoking those lifecycle methods manually. Spring and MyBatis-Spring manage them according to the transaction lifecycle.

## 5. Ensuring the Transaction Actually Takes Effect

### 5.1. Call Through a Spring Proxy

With Spring's standard proxy mode, `@Transactional` only takes effect when invoked through the proxy. The following does not create a transaction boundary as many expect:

```java
@Service
public class IncorrectImportService {
    public void runImport(List<ImportProduct> rows) {
        this.writeRows(rows); // Self-invocation: bypasses the proxy.
    }

    @Transactional(transactionManager = "importTransactionManager")
    public void writeRows(List<ImportProduct> rows) {
        // Calling a BATCH mapper here does not guarantee a Spring transaction.
    }
}
```

Place the transactional method on a separate bean and invoke it through that bean, or use `TransactionTemplate` to express boundaries programmatically. Never instantiate a service with `new` and expect Spring to apply annotations.

### 5.2. Transactions Do Not Propagate Automatically to Other Threads

In the standard JDBC model, Spring transaction state is bound to the current thread. `parallelStream()`, `CompletableFuture`, or `@Async` tasks do not automatically inherit the calling thread's connection and session.

If chunks must run in parallel, each task must establish its own transaction through an appropriate Spring mechanism. Also bound concurrency to fit connection pool size, write load, and database locking capacity. Never pass a manually opened `SqlSession` across threads.

### 5.3. Do Not Run Imports Under Read-Only Transactions

Do not use `@Transactional(readOnly = true)` for batch write methods. Read-only enforcement varies by transaction manager, driver, and database; it may be a hint or may block writes. It is not a "dry run that auto-rolls back" mechanism.

If a BATCH method joins an existing transaction under default `REQUIRED` propagation, attributes of the outer physical transaction govern behavior. Inner method annotations do not turn an existing transaction into an independent writable transaction.

### 5.4. Without a Transaction, Batching Rarely Delivers Expected Value

When using `SqlSessionTemplate` outside a Spring transaction, each operation completes and closes its session per its own lifecycle, committing as needed. Consecutive mapper calls do not automatically share a long batch queue.

Hence, configuring `ExecutorType.BATCH` without a transaction boundary can leave the application executing nearly statement-by-statement. It also changes atomicity: an error mid-way cannot roll back earlier completed operations.

## 6. Do Not Switch Executors Mid-Transaction When a Session Is Bound

Suppose two templates share one `SqlSessionFactory`:

```java
SqlSessionTemplate simple =
    new SqlSessionTemplate(factory, ExecutorType.SIMPLE);

SqlSessionTemplate batch =
    new SqlSessionTemplate(factory, ExecutorType.BATCH);
```

If, within the same Spring transaction, an operation already bound a SIMPLE session for this factory, a subsequent operation requesting BATCH cannot change the executor of the active session. MyBatis-Spring rejects it and typically throws a clear error: `Cannot change the ExecutorType when there is an existing transaction`.

The reverse order causes trouble too: starting with BATCH and then calling a SIMPLE-bound mapper in the same transaction. Both mappers "just using MyBatis" does not make the two executors compatible.

Clean design options:

- Have all mappers participating in this use case use BATCH, including queries that must run inside that transaction.
- Place the import into its own transaction boundary if business rules permit independent commits.
- Use separate sequential transactions when a single atomic unit is unnecessary.

Do not mutate `defaultExecutorType` on the global configuration object at runtime to work around this error; shared configuration and already-created sessions are incompatible with switching that way.

A separate factory creates a distinct session key and avoids that exact executor-switch error, yet introducing extra factories is not a default architectural fix. It complicates transactions, caching, and wiring; design it deliberately if truly required.

`REQUIRES_NEW` is not an automatic fix for every executor error either. It opens a new physical transaction, suspends the outer one, and may require an extra connection while the outer connection stays held. An inner committed transaction will not roll back with the outer transaction.

## 7. Queries Inside BATCH Can Trigger Early Flushes

The BATCH executor still supports selects. When a query actually reaches the executor to read from the database, it flushes pending batches before executing the query. As a result, a query interleaved in a loop can fragment batches more than expected.

```java
for (ImportProduct row : rows) {
    mapper.insert(row);
    // If a SELECT goes to the DB here,
    // pending DML may be flushed on every iteration.
}
```

Do not use a select as an implicit way to say "flush now"; caching and query routing make that behavior hard to control. When an explicit flush point is needed, call `flushStatements()`.

If business logic needs pre-write checks, consider preloading needed reference keys before the loop or querying in batches. Keep database constraints to enforce correctness under concurrent operations; Java pre-checks do not eliminate race conditions.

For auto-generated keys, key assignment timing depends on the key-generation strategy. With JDBC generated keys, do not assume keys exist right after each BATCH mapper call; they are typically populated when the batch executes and depend on driver support. Mechanisms like `selectKey` running before insert behave differently. If parent keys are needed for child records, design appropriate ordering and flush points.

## 8. Multiple Flushes Still Form One Rollback Unit

In a 1,200-row example, suppose you flush every 500 rows:

```text
Begin transaction
  Rows 1–500     -> flush A succeeded
  Rows 501–1,000 -> flush B succeeded
  Rows 1,001–1,200 -> flush C failed due to duplicate SKU
Rollback transaction
```

If the exception propagates and the transaction manager rolls back the transaction, data from A and B rolls back too. The database may have executed part of C before JDBC raised the error; transactional changes in C belong to the same rollback.

This property does not cover non-transactional side effects: HTTP calls, emails, file writes, or operations on non-participating resources are not undone by JDBC rollback. For events that should fire post-commit, use post-commit event mechanisms or a transactional outbox pattern as system requirements dictate.

### 8.1. Do Not Swallow Batch Errors

The following code makes it look as though the service handled the error, when the transaction state may no longer be fit to continue:

```java
try {
    batchTemplate.flushStatements();
} catch (RuntimeException ex) {
    log.warn("Batch failed", ex);
    // Continuing and returning success violates the business contract.
}
```

Depending on error source and database, the transaction may already be marked rollback-only, have lost viability, or hold partially executed operations. Never rely on one uniform behavior across all drivers.

Normally, add context and rethrow so Spring decides rollback:

```java
try {
    batchTemplate.flushStatements();
} catch (RuntimeException ex) {
    throw new IllegalStateException(
        "Unable to execute current import chunk", ex);
}
```

MyBatis-Spring may translate persistence/JDBC exceptions into Spring's `DataAccessException` hierarchy. When diagnosing, examine root causes rather than only the outermost exception class.

By default, Spring rolls back on `RuntimeException` and `Error`. If a service uses a checked exception to represent a rollback-worthy failure, declare it explicitly, such as `@Transactional(rollbackFor = ImportRejectedException.class)`. Never convert batch errors into checked exceptions while forgetting to update rollback rules.

### 8.2. Errors Can Occur at the Commit Boundary

A `try/catch` inside the method body does not cover the commit performed by the proxy after the method returns. A failure during transaction completion may only be observed by the proxy's caller.

Therefore, announce job completion only after the transactional call finishes. When retrying, retry the appropriate transaction unit with an identifying key or duplicate-write protection. Do not blindly replay what "looks unexecuted" by guessing from an exception.

## 9. When Should Each Chunk Have Its Own Transaction?

If the requirement is "one bad row aborts the entire file", one shared transaction makes clear sense. If the requirement is "keep successfully imported chunks and report failed chunks for rerun", create a separate transaction per chunk.

| Design | Atomicity | Trade-offs to accept |
|---|---|---|
| One transaction, multiple flushes | Entire task | Transaction can run long, holding locks and resources longer |
| One transaction per chunk | Per chunk | Committed chunks remain if a later chunk fails |
| One transaction per row | Per row | High transaction overhead, little opportunity for multi-row batching |

An easy-to-reason-about design is a non-transactional coordinator invoking a transactional writer bean per chunk:

```java
@Service
public class ImportCoordinator {
    private final ProductImportService writer;

    public ImportCoordinator(ProductImportService writer) {
        this.writer = writer;
    }

    // Must be called from a path with no outer transaction
    // if each writer call is meant to be an independent transaction.
    public void importChunks(List<List<ImportProduct>> chunks) {
        for (List<ImportProduct> chunk : chunks) {
            writer.importProducts(chunk);
        }
    }
}
```

`ProductImportService` in the earlier example uses `REQUIRED`, so if the coordinator is actually invoked inside an outer transaction, chunks will join that transaction. Control this contract at the call path; if business rules demand independent chunks even inside an outer transaction, declare `REQUIRES_NEW` on the writer and evaluate connection usage, locking, and independent-commit consequences.

Chunk boundaries should pair with progress state and rerun capability. For example, an import ID plus row sequence number can form a unique key so retries do not insert duplicates. Recording chunk progress should stay consistent with committing that chunk's data.

## 10. Reading Batch Results Properly

`flushStatements()` returns `List<BatchResult>`. An element typically represents a statement group accumulated by MyBatis; it does not map statically to a business chunk.

MyBatis groups by mapped statement and contiguous identical SQL. If dynamic SQL varies SQL shape or statement types interleave, one flush can produce multiple batch groups.

```java
List<org.apache.ibatis.executor.BatchResult> results =
    batchTemplate.flushStatements();

for (org.apache.ibatis.executor.BatchResult result : results) {
    int[] counts = result.getUpdateCounts();
    for (int count : counts) {
        if (count == java.sql.Statement.SUCCESS_NO_INFO) {
            // JDBC confirmed success without giving an exact row count.
        } else if (count == java.sql.Statement.EXECUTE_FAILED) {
            // An item was marked failed if the driver supplies this status.
        } else if (count >= 0) {
            // Affected row count supplied by the driver.
        }
    }
}
```

When the driver throws `BatchUpdateException`, the flush call may throw before returning a normal result list. Partial update counts must be read from the JDBC cause chain during diagnostics, and how drivers stop or continue batches after errors can differ.

Do not equate "items processed by JDBC" with "records committed". If the transaction later rolls back, earlier execution results do not represent durably saved data.

## 11. Testing the Right Transaction Boundaries

Useful integration tests require a database behaving compatibly with the deployment environment. Embedded databases may not reproduce production driver batch support, generated keys, constraints, or limits accurately.

Important scenarios:

1. **Success across multiple flushes:** invoke the service via the Spring bean, import more than `FLUSH_SIZE`, wait for the call to return, and then query data from a fresh transaction.
2. **Failure after a successful flush:** trigger a constraint violation in a later group and verify the shared transaction leaves no data from earlier groups.
3. **Executor mixing:** reproduce SIMPLE then BATCH on the same factory in one transaction to verify current config/design does not fall into it unintentionally.
4. **Business checked exception:** raise the error per contract and test declared rollback rules.
5. **Per-chunk transactions:** fail the second chunk and verify the first chunk persists if that is the chosen commit policy.

If the test method itself is annotated `@Transactional`, calling a service with `REQUIRED` may join the test transaction instead of performing a real commit. The test may also roll back when it finishes. Therefore, to test the service's own commit or rollback, call from a test without an outer transaction, or explicitly end the test transaction before verifying from a fresh transaction.

Do not merely count mapper invocations in mock tests and conclude batching works. Observe batch dispatch, data state, and commit/rollback boundaries in integration tests.

## 12. Diagnosing Common Symptoms

| Symptom | Where to check |
| --- | --- |
| BATCH still behaves like row-by-row writes | Is the transaction really active, or are self-invocation or interleaved selects occurring? |
| Error saying `ExecutorType` cannot be changed | Which mapper opened the session first, which template binds to each mapper, and do they share a factory? |
| Errors appear after the loop | Batches execute only on flush or at transaction completion |
| Flush succeeded but data invisible on another connection | Transaction has not committed; visibility also depends on database isolation |
| Data remains after import failure | Are per-chunk transactions, non-transactional calls, swallowed errors, or non-transactional resources involved? |
| Connection exhaustion after adding `REQUIRES_NEW` | Outer transaction holds its connection while inner transaction needs an extra connection |
| Memory drops after flush yet locks stay held long | Flushing does not end the transaction; evaluate commit boundaries |
| IDs not populated right after insert | Check generated-key strategy, flush points, and driver support |

Useful logs should record the import job ID, chunk sequence number, input row range, and flush timing. Log `BatchResult` group counts and JDBC statuses if appropriate while avoiding raw sensitive data. Separating data-preparation time, flush time, and transaction-completion time pinpoints where latency sits.

## 13. Principles for Application

To manage the batch executor in Spring transactions, define the atomic unit first, bind mappers to an explicit BATCH template, and let the transaction manager own connections. Use flushes to control pending queue size and error-detection points; use transaction boundaries to decide which data commits together.

A consistent design can answer four questions: which executor each mapper uses, which transaction each session belongs to, what the latest flush executed, and how far a subsequent failure will roll back.