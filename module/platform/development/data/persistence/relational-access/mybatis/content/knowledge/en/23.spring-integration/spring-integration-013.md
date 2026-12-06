# Limitations on Switching Executor Types Within a Spring Transaction

In MyBatis-Spring, a `SqlSession` is bound to a transaction along with the `Executor` type selected when opening the session. If the same transaction already holds a session for a `SqlSessionFactory`, subsequent calls through that factory cannot request a different `ExecutorType`.

This restriction typically surfaces when an application has one `SqlSessionTemplate` using `SIMPLE` and another template using `BATCH`. Both can exist as beans, yet they cannot be used interchangeably for the same factory within an already established transactional session.

## 1. The Three Executor Types and Selection Timing

| Type | Primary Execution Mechanism | Key Note |
|---|---|---|
| `SIMPLE` | Creates statements per execution under the standard mechanism | Suits most everyday data access flows |
| `REUSE` | Reuses compatible statements within the session | Counts as a distinct type; cannot switch to it mid-session from another type |
| `BATCH` | Queues write operations and executes them in batch | SQL dispatch and error reporting may wait until flush or commit |

The executor is an internal component of the session. It is not a property that can be swapped arbitrarily per Mapper method once a session is open.

```text
Choose SqlSessionTemplate / ExecutorType
    --> open or obtain matching SqlSession
    --> use that session's Executor
    --> complete transaction and release session
```

`BATCH` does not mean every SQL statement is deferred equally. Read queries can flush pending batch writes before executing the read. Thus, how reads and writes are ordered within a batch flow still affects performance.

## 2. Where Is This Restriction Enforced?

When a Mapper invokes through `SqlSessionTemplate`, MyBatis-Spring looks up a session bound to `SqlSessionFactory` in the current transaction context.

If no matching session exists yet, the infrastructure opens one with the `ExecutorType` requested by the template and registers it with the transaction. If a session synchronized with the transaction already exists, the requested type must match the existing session's type.

```text
Transaction T is active
    |
    +-- first call via factory F requests SIMPLE
    |       --> opens session S with SIMPLE
    |       --> binds S to T under F
    |
    +-- later call via F requests SIMPLE
    |       --> reuses S
    |
    +-- later call via F requests BATCH
            --> Executor type mismatch
            --> raises error instead of changing S's Executor
```

A typical message is:

```text
Cannot change the ExecutorType when there is an existing transaction
```

Along the standard MyBatis-Spring execution path, this check failure may be represented by Spring's `TransientDataAccessResourceException`. Having `Transient` in the class name does not turn this call-flow configuration error into something to retry as-is.

The restriction applies to `SIMPLE` to `REUSE`, `REUSE` to `BATCH`, and the reverse directions—not just `SIMPLE` to `BATCH`.

## 3. Scope Is the Session Bound to a Factory, Not a Global Variable

To state it precisely: the check occurs when retrieving a session already bound to the **same `SqlSessionFactory`** within a transaction context. It does not mean an application can only have one `ExecutorType` across the entire process.

Two templates can share the same factory while carrying different Executor types:

```java
@Bean("simpleSqlSessionTemplate")
public SqlSessionTemplate simpleTemplate(
        @Qualifier("appSqlSessionFactory") SqlSessionFactory factory) {
    return new SqlSessionTemplate(factory, ExecutorType.SIMPLE);
}

@Bean("batchSqlSessionTemplate")
public SqlSessionTemplate batchTemplate(
        @Qualifier("appSqlSessionFactory") SqlSessionFactory factory) {
    return new SqlSessionTemplate(factory, ExecutorType.BATCH);
}
```

Both beans are valid. The issue arises when a single transaction acquires a session through one template and then tries to use a template with another type through the same factory.

When multiple factories exist, each factory can have separate session resources. Still, creating extra factories merely to dodge this check does not guarantee flush ordering, cache consistency, or atomicity across the data flow. Factories may still use the same connection or different resources depending on configuration, so they must be designed intentionally.

## 4. Configuration Example That Triggers an Executor Switch

Suppose two Mapper groups share `appSqlSessionFactory` but are bound to the two templates above:

```java
@Configuration
@MapperScans({
        @MapperScan(
                basePackages = "example.catalog.query",
                sqlSessionTemplateRef = "simpleSqlSessionTemplate"
        ),
        @MapperScan(
                basePackages = "example.catalog.batch",
                sqlSessionTemplateRef = "batchSqlSessionTemplate"
        )
})
public class MapperConfig {
}
```

The scan annotations belong to `org.mybatis.spring.annotation`; `SqlSessionTemplate` belongs to MyBatis-Spring and `ExecutorType` belongs to MyBatis. The example assumes the factory and transaction manager are already wired to the right data source.

Query Mapper:

```java
package example.catalog.query;

public interface ProductQueryMapper {
    long countByCode(@Param("code") String code);
}
```

Batch write Mapper:

```java
package example.catalog.batch;

public interface ProductBatchMapper {
    void insert(@Param("code") String code,
                @Param("name") String name);
}
```

Assume each method has corresponding SQL in XML or annotations. The following flow easily fails:

```java
@Transactional(transactionManager = "appTransactionManager")
public void importOne(String code, String name) {
    productQueryMapper.countByCode(code); // Acquires SIMPLE session first.
    productBatchMapper.insert(code, name); // Requests BATCH via the same factory.
}
```

The fact that the first statement is only a `SELECT` does not exempt it from the limit. A read query also establishes a session synchronized with the transaction.

Reversing the call order merely flips which type is locked in first. Calling BATCH first and SIMPLE second under the same conditions still produces a mismatch on the second call.

## 5. Splitting Into Two @Transactional Methods Is Not Enough

Suppose a service invokes another bean whose method has `@Transactional` with default `REQUIRED` propagation:

```java
@Transactional(transactionManager = "appTransactionManager")
public void runImport(...) {
    productQueryMapper.countByCode(...); // SIMPLE session.
    batchWriter.write(...);              // REQUIRED joins active transaction.
}
```

If `batchWriter.write` uses a BATCH Mapper through the same factory, it still joins the active transaction. A different Java method or a different bean does not automatically create a fresh transactional session merely because it carries an annotation.

Likewise, `NESTED` propagation typically relies on savepoints inside the active physical transaction when supported. It should not be treated as a way to obtain an independent session to switch `ExecutorType`.

Nor can `clearCache()` resolve this: it clears the local cache, without changing the session's Executor or unbinding the session from the transaction.

## 6. First Approach: Use One Executor Type for the Entire Unit of Work

If operations must commit or roll back together and need batching, the clearest approach is having all MyBatis calls for that factory in the unit of work use `BATCH`.

A Mapper backed by `BATCH` can still contain both read and write statements. There is no need to switch to a `SIMPLE` template just to run a `SELECT`.

```text
Product import transaction
    |
    +-- read required data using BATCH session
    |
    +-- write products using BATCH session
    |
    +-- flush at appropriate checkpoints or at completion
    |
    +-- commit / roll back entire unit of work
```

Be aware that interleaving reads between write batches can force batch flushes, reducing batching efficiency. When logic permits, organize lookup queries and write stages cleanly; still enforce database constraints to preserve correctness under concurrent access.

One implementation pattern is creating a dedicated Mapper group for the import flow—including the queries that flow needs—and binding that group to the batch template. Avoid letting low-level utility methods accidentally invoke a `SIMPLE` Mapper after the transaction has already entered `BATCH`.

Do not switch the entire application to `BATCH` just because one import job needs it. Configuration scope should match actual workflows while ensuring each transaction unit uses one consistent type per factory.

## 7. Second Approach: Separate an Independent Batch Transaction

When business rules accept completing the batch portion independently, `REQUIRES_NEW` can establish a new transaction boundary via a separate Spring bean:

```java
@Service
public class BatchWriter {
    private final ProductBatchMapper productBatchMapper;

    public BatchWriter(ProductBatchMapper productBatchMapper) {
        this.productBatchMapper = productBatchMapper;
    }

    @Transactional(
            transactionManager = "appTransactionManager",
            propagation = Propagation.REQUIRES_NEW
    )
    public void write(List<ProductInput> products) {
        for (ProductInput product : products) {
            productBatchMapper.insert(product.getCode(), product.getName());
        }
    }
}
```

Here `ProductInput` is an input model exposing `getCode()` and `getName()`; `Propagation` belongs to Spring's transaction infrastructure. Assume the method is called through its proxy and no `SIMPLE` call on the same factory precedes the `BATCH` Mapper inside the new transaction.

The outer transaction is suspended; the new transaction can open a session matching `BATCH`. However, this choice changes business semantics:

- The batch may already commit even if the outer transaction later rolls back.
- Uncommitted changes from the outer transaction are not automatically visible to the new transaction.
- The outer transaction may still hold resources while the inner transaction needs another connection; size the pool and evaluate lock interactions carefully.

Thus, `REQUIRES_NEW` is a decision about completion boundaries, not merely a trick to silence an error message.

Calling `this.write(...)` within the same object under standard proxies does not produce the same effect as calling through a bean proxy. Split into a separate bean or use programmatic transaction mechanisms when a true boundary is needed.

## 8. Third Approach: Make Each Chunk Its Own Transaction

For large import jobs, an orchestrator holding no long-lived MyBatis transaction can split inputs into chunks. Each chunk is passed to a `BATCH` service with its own transaction and consistent `ExecutorType`.

```text
Orchestrator
    +-- chunk 1 --> BATCH transaction 1 --> commit
    +-- chunk 2 --> BATCH transaction 2 --> commit
    +-- chunk 3 --> BATCH transaction 3 --> roll back on error
```

This bounds in-memory state and transaction duration. In exchange, the whole import file is no longer a single transaction. Failure reporting, retries, and duplicate prevention for already-committed chunks must be designed explicitly.

If the orchestrator truly has no enclosing transaction, a `BATCH` method using `REQUIRED` can open a fresh transaction per call. If the orchestrator already runs inside a transaction, re-evaluate propagation rather than assuming each call still starts a new transaction.

Do not simply omit `@Transactional`, call a batch Mapper thousands of times, and expect the template to retain a single shared batch. Outside an enclosing Spring transaction, the template can complete each call under its own lifecycle, defeating the goal of batching multiple operations in one session.

## 9. Batching Changes When Results and Errors Arrive

With the `BATCH` Executor, write methods may merely add statements to the batch. An immediate `int` returned from a Mapper call should not be interpreted as the actual affected row count of each command.

```java
int rows = batchMapper.updatePrice(id, price);
if (rows != 1) {
    // Do not apply this inference to immediate BATCH return values.
}
```

A `void insert(...)` Mapper as in the example signals that callers do not inspect immediate row counts. If batch counts are needed, inspect the data returned on flush, accounting for the JDBC driver's update count conventions.

You can flush explicitly through the batch template participating in the transaction:

```java
List<BatchResult> results = batchSqlSessionTemplate.flushStatements();
```

`BatchResult` belongs to `org.apache.ibatis.executor`. Flushing dispatches pending statements to JDBC without committing the transaction. Constraint violations or SQL errors may surface at flush or transaction completion rather than during earlier individual Mapper calls.

Do not call `commit()` manually on `SqlSessionTemplate` to force a batch to finish. Under Spring integration, the transaction manager still controls commit or rollback.

## 10. Why Do Certain Workarounds Fail?

| Attempted Workaround | Problem |
|---|---|
| Calling `clearCache()` before switching to BATCH | Cache is cleared, yet `ExecutorType` and the transactional session stay unchanged |
| Mutating `defaultExecutorType` during a running transaction | Does not alter an already created Executor; factory configuration must not be mutated per request |
| Splitting methods while keeping `REQUIRED` | Methods can still share the active transaction's session |
| Using `NESTED` expecting an independent session | Savepoints do not create a new session with a different Executor type |
| Swapping order of SIMPLE and BATCH | The first call only changes which type locks in first; mismatch still occurs |
| Manually opening a session and committing inside the service | Creates a separate resource path and can break intended business transactions |
| Retrying the same call path after mismatch error | Call structure stays identical, so the cause remains unfixed |

To fix this properly, choose one of two paths: keep a single Executor type within the current transaction unit, or establish a new transaction boundary that makes business sense.

## 11. Verifying Configuration and Call Flows

First, inventory templates and Mappers:

| Information | What to Identify |
|---|---|
| Templates | `simpleSqlSessionTemplate`, `batchSqlSessionTemplate` |
| Underlying factory | Do both share `appSqlSessionFactory`? |
| Executor type | Each template's `getExecutorType()` value |
| Mapper groups | Which packages scan into which template |
| Transaction boundaries | Which service opens the transaction, which propagation applies |
| First call | Which Mapper actually acquires the session first in the transaction |

You can inspect template bean executor types:

```java
System.out.println(simpleSqlSessionTemplate.getExecutorType());
System.out.println(batchSqlSessionTemplate.getExecutorType());
```

Then build a small integration test using real Spring beans:

1. Start a transaction, call a SIMPLE Mapper then a BATCH Mapper via the same factory, and confirm the mismatch occurs.
2. Switch the test flow to use a single Executor type, verify it completes, and confirm data commits properly.
3. Inject an error at the end of the flow and verify changes within the same transaction roll back.
4. If choosing `REQUIRES_NEW`, explicitly test the case where the inner transaction succeeds while the outer transaction fails.

Do not use mock Mappers to demonstrate this restriction: session lookup and reuse only happen through real MyBatis-Spring infrastructure.

## 12. Design Principles

Choose the `ExecutorType` before the unit of work starts using a session and keep that choice consistent for the same factory throughout the transaction. When `BATCH` is needed, design reads, writes, flushes, and error handling around the batch lifecycle.

Split transactions only when independent completion satisfies business requirements. When transaction boundaries and Mapper–template bindings are explicit, the `ExecutorType` switching restriction becomes a predictable rule rather than an unexpected runtime failure between service layers.
