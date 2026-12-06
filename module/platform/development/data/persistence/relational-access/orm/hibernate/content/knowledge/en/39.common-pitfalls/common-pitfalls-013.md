# Swallowing Transaction Exceptions and Continuing to Use an Errored Session

A common mistake in Hibernate applications is catching an exception during data writes, logging it, and continuing to use the same `Session` or `EntityManager` as if the failed operation had never happened. For instance, a flush fails due to a unique constraint violation; code catches `PersistenceException`, skips the failed record, and proceeds to persist the next record inside the same transaction. The outcome can be a transaction already marked rollback-only, a JDBC transaction in an errored state, a persistence context out of sync with the database, or the original root exception masked by another exception at the end of the request.

**After an exception thrown by a Hibernate `Session` during persistence operations, roll back the transaction and discard that `Session`.** Do not keep using an errored `Session` to run queries, persist, merge, flush, or commit. If business logic needs to continue processing other work, start a fresh transaction and persistence context across a clear boundary.

This lesson explains:

- Why a `Session` may no longer be safe after a persistence exception.
- Distinguishing business errors before touching persistence from Hibernate/JDBC errors inside a transaction.
- Why flush can throw errors even when earlier code looked normal.
- Rollback-only transactions and database error states.
- Proper handling in plain Hibernate and Spring `@Transactional`.
- How to retry with fresh transactions/sessions and process batches per item.
- Anti-patterns such as catch-and-continue, committing after flush failure, or calling `clear()` on the `Session` to recover.
- How to test rollbacks, exception propagation, and transaction boundaries.

## 1. A Session Is a Unit of Work, Not a Simple Connection Wrapper

Hibernate `Session` manages the persistence context: identity map, managed/detached/removed states, snapshots for dirty checking, collection state, action queue, and JDBC interaction.

A typical transaction follows this sequence:

```text
Begin transaction
       |
       v
Load / persist / merge / remove entities
       |
       v
Modify managed state
       |
       v
Flush pending actions
       |
       v
Database executes SQL
       |
       v
Commit transaction
       |
       v
Session/context ends
```

Throughout this flow, Hibernate must keep persistence context state and database state synchronizable per transaction semantics.

If a persistence operation throws an exception, part of the SQL may already have been sent to the database, some actions may have executed while others have not, the database may have marked the transaction errored, and the `Session`'s internal state may no longer be trustworthy to continue.

Therefore, when a `Session` throws an exception, roll back the transaction and close/discard the `Session`. Do not attempt to salvage the `Session` by continuing to use it.

## 2. Why Can an Exception Render a Session Unusable?

Example:

```java
Session session = sessionFactory.openSession();
Transaction tx = session.beginTransaction();

try {
    Product product = new Product("SKU-100");
    session.persist(product);

    // Constraint violation may arise here.
    session.flush();

    tx.commit();
} catch (RuntimeException ex) {
    // Do not continue using session after a persistence operation fails.
}
```

Several layers of state are involved:

1. **Persistence context:** Hibernate already changed entity states and queued actions in the unit of work.
2. **Action queue:** some SQL actions may have executed while others have not.
3. **JDBC connection:** the driver/database may have reported an error or left the transaction in a failed state.
4. **Database transaction:** the DBMS may require a rollback before executing any subsequent statement.
5. **Transaction coordinator:** Hibernate/Spring may already have marked the transaction rollback-only.
6. **Application state:** Java objects still exist and may look saved even though the database never committed.

An exception does not guarantee everything prior was undone at the instant of the `catch`. Rollback is the operation that terminates the transaction cleanly. After rollback, do not reuse the errored `Session` to continue the unit of work.

## 3. Distinguishing Business Errors from Persistence Errors

Not every exception inside a service corrupts the `Session`.

For instance, an input validation error before touching the database:

```java
if (request.quantity() <= 0) {
    throw new InvalidQuantityException();
}
```

If this exception occurs before Hibernate performs persistence work, the `Session` has not necessarily failed. This is a business error handled per service contract.

Conversely:

```java
entityManager.persist(order);
entityManager.flush(); // Constraint violation
```

An exception from Hibernate/JDBC during flush is a different signal. The transaction may have failed and the persistence context is no longer safe.

| Scenario | Safe to continue same Session? | Handling |
|---|---|---|
| Input validation before persistence | Possibly, if no persistence failure occurred | Return validation error or handle business flow |
| Domain exception from business rule | Depends on transaction policy and persistence state | Define explicit rollback semantics |
| Hibernate/JDBC exception on persist/flush | No | Roll back and discard `Session` |
| Constraint violation at commit/flush | No | Roll back; new transaction if needed |
| Optimistic lock failure | Do not continue old unit of work | Roll back, reload in a new transaction |
| Connection failure/database unavailable | No | Roll back/close; retry per policy in a new transaction |
| Java exception after DB flush yet before commit | Transaction still needs error handling | Roll back if operation failed |

The key is identifying where the exception came from and which persistence operations the `Session`/transaction already crossed. Whenever unsure whether a persistence exception occurred, take the safe path: roll back and terminate the current unit of work.

## 4. Constraint Violations Often Surface Only at Flush

A developer might write:

```java
Product first = new Product("SKU-100");
Product second = new Product("SKU-100");

entityManager.persist(first);
entityManager.persist(second);
```

Both `persist` calls may only update the persistence context/action queue. The unique constraint violation may surface only when Hibernate sends `INSERT`s to the database.

Common flush points:

- Calling `entityManager.flush()` or `session.flush()`.
- Committing the transaction, as Hibernate usually flushes before commit.
- A query needing to auto-flush pending changes so the query sees consistent state.
- Certain operations or ID generation strategies requiring earlier SQL.
- Transaction manager/provider running pre-commit synchronization.

Thus, code can catch an exception on a different line from where the root cause was introduced. For example, an error from an earlier persisted entity can surface when running a JPQL query that triggers an auto-flush.

## 5. Auto-Flush Can Make Exceptions Surface on an Apparently Read-Only Query

Example:

```java
entityManager.persist(new Product("SKU-100"));
entityManager.persist(new Product("SKU-100"));

// Developer assumes this is just a SELECT.
long count = entityManager.createQuery(
    "select count(p) from Product p",
    Long.class
).getSingleResult();
```

Under an appropriate flush mode, Hibernate can flush pending changes before the query. A unique constraint violation from `INSERT` can be thrown at `getSingleResult()`.

Do not assume the `SELECT` query is the root cause merely because the stack trace points to the query line. Check SQL logs and earlier pending changes.

Once this exception occurs, do not catch it and run another query in the same `Session` to "check what is in the database." Roll back and open a fresh persistence context to inspect.

## 6. Database Transactions Can Enter a Failed State

Some DBMSs—most notably PostgreSQL—put the transaction into an aborted state after a statement error. Subsequent statements in the same transaction are rejected until a rollback or a valid savepoint rollback occurs.

Illustrative example:

```sql
begin;

insert into products(sku) values ('SKU-100');

-- Next INSERT violates unique constraint.
insert into products(sku) values ('SKU-100');

-- Transaction is now failed.
select * from products;

rollback;
```

The `SELECT` statement after the error fails with a message that the transaction is aborted. You cannot fix this by issuing a new query on the same connection while skipping rollback.

Other DBMSs have different transaction/statement failure semantics. Still, that does not change the rule on the Hibernate side: after a persistence exception, roll back and discard the `Session`. Do not assume a `Session` is safe just because one DBMS happens to let a subsequent statement execute in certain cases.

## 7. What Is a Rollback-Only Transaction?

A transaction can be marked **rollback-only**. That means the transaction is no longer permitted to commit successfully, even if application code keeps executing.

Example:

```java
try {
    repository.save(product);
    entityManager.flush();
} catch (PersistenceException ex) {
    log.warn("Could not save product", ex);
}

// Execution continues here, yet the transaction may already be rollback-only.
doMoreWork();
```

When the transaction manager attempts to commit, it can roll back and throw `UnexpectedRollbackException` or an equivalent exception.

Distinguish:

- **Rollback-only flag:** state on the transaction coordinator/transaction manager.
- **Session state:** the persistence context and `Session` after a persistence exception.

Merely marking rollback-only does not restore a `Session` to a usable state. It guarantees the transaction cannot commit; it is not a tool for repairing a persistence context.

## 8. Anti-Pattern: Catch Then Keep Persisting

Example to avoid:

```java
@Transactional
public void importProducts(List<ProductInput> inputs) {
    for (ProductInput input : inputs) {
        try {
            Product product = map(input);
            entityManager.persist(product);
            entityManager.flush();
        } catch (PersistenceException ex) {
            log.warn("Skip invalid product {}", input.sku(), ex);
        }
    }
}
```

Problems:

1. Flushing one item can put the transaction into a failed state.
2. The persistence context is no longer trustworthy.
3. The transaction may already be rollback-only.
4. The database transaction may be aborted.
5. The loop keeps reusing the same `EntityManager`/`Session`.
6. Subsequent errors may be side effects of the first failure.
7. The end of the method can throw another exception at commit.
8. Logs claim "skip," yet the entire transaction ends up rolling back.

Catching an exception does not turn a failed persistence operation into an automatic savepoint. To skip bad records and keep processing others, design separate transaction boundaries.

## 9. Anti-Pattern: Calling `clear()` and Continuing After a Persistence Exception

A common broken fix:

```java
try {
    entityManager.flush();
} catch (PersistenceException ex) {
    entityManager.clear();
    // Continue persisting another entity.
}
```

`clear()` only detaches managed entities from the persistence context. It does not:

- Roll back the database transaction.
- Clear the rollback-only flag.
- Recover a JDBC connection from an aborted state.
- Undo already-executed SQL.
- Restore internal invariants after a persistence failure.
- Turn an errored `Session` into a fresh `Session`.

After a persistence exception, never use `clear()` as a recovery mechanism. Roll back the transaction and close/discard the `Session`; subsequent work requires a fresh `Session`/transaction.

## 10. Anti-Pattern: Catch Then Commit

```java
try {
    session.flush();
} catch (RuntimeException ex) {
    log.error("Flush failed", ex);
}

tx.commit(); // Do not assume commit will succeed.
```

If flush failed, the transaction may be rollback-only or the DB transaction already aborted. Calling `commit` can throw another exception or end in rollback.

Never commit a transaction after a persistence operation failed just because code caught the exception. Rollback is the action to take.

## 11. Anti-Pattern: Ignoring Repository Exceptions and Returning Success

```java
public void createOrder(OrderRequest request) {
    try {
        orderRepository.save(map(request));
    } catch (DataIntegrityViolationException ex) {
        log.warn("Order was not saved", ex);
    }

    // Returns HTTP 200 even though the transaction may have failed.
}
```

This produces responses that do not reflect commit state. A transaction may already be rollback-only and fail when the interceptor commits after the method returns.

If the error means the request was not persisted, let the exception propagate past the transaction boundary or translate it into a failure response outside the transaction once rollback completes.

Never turn a persistence exception into "success with a warning" when the database did not commit.

## 12. Sessions and Transactions Need Clear Lifecycles

```text
One unit of work
   |
   +-- One transaction
   |
   +-- One Session / persistence context
   |
   +-- Success: flush + commit + close
   |
   +-- Persistence failure: rollback + close/discard
                                  |
                                  v
                       New transaction if needed
                       Fresh Session/persistence context
```

A `Session` is not an object to share across threads or reuse arbitrarily across transactions. A `Session` has a stateful lifecycle. Using a fresh `Session` for a fresh unit of work isolates state and prevents reusing a corrupted persistence context.

In applications with container-managed `EntityManager`s, the transaction manager/framework manages lifecycles. Do not manually close an injected shared-proxy `EntityManager`; let the transaction boundary finish and obtain a fresh transaction/persistence context via the framework.

## 13. Proper Handling in Plain Hibernate

With the native Hibernate API, the general pattern is:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        session.persist(new Product("SKU-100"));
        session.flush();

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

Key points:

- Catch at the unit-of-work boundary.
- If the transaction is still active, roll back.
- Rethrow so callers know the operation failed.
- Try-with-resources closes the `Session`.
- Never keep using `Session` after the `catch`.
- If retrying, retry outside this block so the next attempt opens a fresh `Session`.

You can add logging or translate exceptions into domain/application exceptions at an appropriate layer, while preserving transaction failure semantics.

### Do Not Mask the Original Exception with a Rollback Exception

Rollback/close can also throw errors. In production code, retain the original exception as the primary cause and attach cleanup failures as suppressed/secondary exceptions per framework conventions. Do not let a rollback failure hide the original constraint/connection error in logs.

## 14. Use Try-with-Resources for Session

Hibernate's `Session` implements `AutoCloseable` in modern versions, so try-with-resources ensures closing even when exceptions occur.

```java
try (Session session = sessionFactory.openSession()) {
    // One unit of work.
}
```

Closing a `Session` does not mean committing. Transactions must be committed or rolled back explicitly per contract.

If code uses `getCurrentSession()` with a framework-managed contextual session, do not apply try-with-resources mechanically; the framework/container may own the lifecycle. Follow your application's bootstrap/session-context conventions.

## 15. Proper Handling in Spring `@Transactional`

With Spring:

```java
@Service
public class ProductService {

    @Transactional
    public void create(ProductInput input) {
        Product product = map(input);
        repository.save(product);

        // Optionally flush early to surface constraint violations
        // inside this method.
        repository.flush();
    }
}
```

When an exception escapes the method through the Spring transaction interceptor, the transaction manager rolls back per rollback rules.

By default, Spring typically rolls back on `RuntimeException` and `Error`; checked exceptions do not trigger rollback by default unless configured via `rollbackFor` or project settings. Verify your project's rules.

Example:

```java
@Transactional(rollbackFor = Exception.class)
public void create(ProductInput input) throws Exception {
    // ...
}
```

Regardless of rollback rules, **never catch a persistence exception and keep using the same `EntityManager` inside the method**.

## 16. Spring `@Transactional`: Catching Inside the Method vs. Outside

Case A — exception escapes the transactional method:

```java
@Transactional
public void create(ProductInput input) {
    repository.save(map(input));
    repository.flush(); // Throws exception outward.
}
```

The Spring interceptor observes the exception and applies rollback rules.

Case B — exception is caught inside the same method:

```java
@Transactional
public void create(ProductInput input) {
    try {
        repository.save(map(input));
        repository.flush();
    } catch (DataIntegrityViolationException ex) {
        log.warn("Persistence failed", ex);
    }

    // Do not continue using this persistence context.
}
```

Because the exception did not leave the method, the interceptor may not see it to apply default rollback rules. Nevertheless, the transaction may already have been marked rollback-only by Hibernate/JPA/the transaction manager. The outcome can be `UnexpectedRollbackException` at commit time.

Do not rely on catching exceptions to control transactions. When a persistence error happens, end the failed transaction and handle the error in a caller outside that boundary.

## 17. Translating Exceptions to HTTP Responses Outside the Transaction

A clean structure:

```java
@Service
public class ProductService {

    @Transactional
    public void create(ProductInput input) {
        repository.save(map(input));
        repository.flush();
    }
}
```

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(DataIntegrityViolationException.class)
    ResponseEntity<ApiError> handleConstraint(
            DataIntegrityViolationException ex) {
        return ResponseEntity
            .status(HttpStatus.CONFLICT)
            .body(new ApiError("PRODUCT_CONFLICT"));
    }
}
```

The transaction boundary lives on the service. When a persistence exception escapes the service, the interceptor rolls back before the exception reaches the web exception handler. The handler simply maps the already-failed operation to an appropriate response.

If catching exceptions inside a service and returning an error object normally, be extra careful: the transaction interceptor may attempt to commit or fail with rollback-only after the method returns. Separate application results from transaction outcomes.

## 18. `noRollbackFor` Does Not Heal an Errored Session

Example:

```java
@Transactional(noRollbackFor = DataIntegrityViolationException.class)
public void create(ProductInput input) {
    repository.save(map(input));
    repository.flush();
}
```

This setting alters Spring's rollback rule for the specified exception. It does not guarantee:

- The Hibernate `Session` remains usable.
- The JDBC transaction can continue.
- The database transaction is not aborted.
- The persistence context holds consistent state.
- Commit will succeed.

Never use `noRollbackFor` to ignore persistence exceptions and keep running a transaction. It is intended only for exceptions where the application genuinely wants to commit despite the exception and transaction resources remain valid by design. Persistence failures rarely belong to that group.

## 19. Marking Rollback-Only When Handling Exceptions Locally

Sometimes an application must log/record details and return a controlled result to the caller while still rolling back the transaction.

With Spring:

```java
@Transactional
public ImportResult importOne(ProductInput input) {
    try {
        repository.save(map(input));
        repository.flush();
        return ImportResult.success();
    } catch (DataIntegrityViolationException ex) {
        TransactionAspectSupport
            .currentTransactionStatus()
            .setRollbackOnly();

        return ImportResult.failure("CONSTRAINT_VIOLATION");
    }
}
```

This explicitly marks the transaction rollback-only, though understand its limits:

- The method can return `ImportResult.failure`.
- The transaction will not commit.
- Callers must understand the transaction failed/rolled back.
- Do not continue using the errored `EntityManager`/`Session` inside the method.
- To process the next record, do so outside this transaction in a fresh transaction/persistence context.

An often cleaner option is letting the exception escape the transactional service and converting it to a result object in an orchestration layer outside that transaction.

## 20. Retries Must Use a Fresh Transaction and Session

Transient errors can be retried, yet retries must create a fresh unit of work.

Wrong:

```java
@Transactional
public void saveWithRetry(Product product) {
    for (int attempt = 0; attempt < 3; attempt++) {
        try {
            entityManager.persist(product);
            entityManager.flush();
            return;
        } catch (PersistenceException ex) {
            // Wrong: same EntityManager/session continues loop.
        }
    }
}
```

Structurally right:

```java
public void saveWithRetry(ProductInput input) {
    for (int attempt = 1; attempt <= 3; attempt++) {
        try {
            productWriter.saveInNewTransaction(input);
            return;
        } catch (TransientDataAccessException ex) {
            if (attempt == 3) {
                throw ex;
            }
            backoff(attempt);
        }
    }
}
```

```java
@Service
public class ProductWriter {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void saveInNewTransaction(ProductInput input) {
        repository.save(map(input));
        repository.flush();
    }
}
```

`ProductWriter` is a separate bean so invocations route through the Spring proxy. `REQUIRES_NEW` creates a new transaction and typically uses a persistence context bound to that new transaction per transaction manager configuration.

Retries only make sense when the exception can be transient and the operation is idempotent or guarded by an idempotency key. Unique constraint violations from duplicate input usually will not clear on retry; retrying only repeats the same error.

## 21. Watch Out for Self-Invocation in Spring

Misleading example:

```java
@Service
public class ProductService {

    public void retry(ProductInput input) {
        saveInNewTransaction(input); // Internal call
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void saveInNewTransaction(ProductInput input) {
        // ...
    }
}
```

In proxy-based Spring transaction management, internal calls on the same object usually bypass the proxy. Thus `REQUIRES_NEW` may not apply as expected.

Use a separate collaborator bean or `TransactionTemplate` to enforce explicit boundaries. Do not assume adding the annotation alone is enough.

## 22. Using TransactionTemplate to Isolate Each Transaction

When processing multiple records and continuing after a failed record, `TransactionTemplate` lets you define boundaries in code:

```java
@Service
public class ProductImporter {

    private final TransactionTemplate transactionTemplate;
    private final ProductRepository repository;

    public ProductImporter(
            TransactionTemplate transactionTemplate,
            ProductRepository repository) {
        this.transactionTemplate = transactionTemplate;
        this.repository = repository;
    }

    public List<ImportResult> importAll(
            List<ProductInput> inputs) {

        List<ImportResult> results = new ArrayList<>();

        for (ProductInput input : inputs) {
            try {
                transactionTemplate.executeWithoutResult(status -> {
                    Product product = map(input);
                    repository.save(product);
                    repository.flush();
                });

                results.add(ImportResult.success(input.sku()));
            } catch (DataIntegrityViolationException ex) {
                results.add(
                    ImportResult.failure(
                        input.sku(),
                        "CONSTRAINT_VIOLATION"
                    )
                );
            }
        }

        return results;
    }
}
```

Each `executeWithoutResult` invocation creates a transaction boundary. When the callback throws an exception, `TransactionTemplate` rolls back that transaction before the outer loop catches the exception. The next iteration uses a fresh transaction.

Transaction manager/JPA integration must ensure each callback receives an appropriate transaction-scoped persistence context. Never hold an `EntityManager`/`Session` open externally and pass it into every callback.

## 23. Batch Imports: Transaction per File or per Record?

There are two distinct models:

**One transaction for the entire file:**

- All records commit together.
- One failed record rolls back the entire file.
- Fits when file-level atomicity is a requirement.
- Cannot simply catch a persistence exception and keep going in the same `Session`.

**One transaction per record/chunk:**

- Successful records or chunks can commit independently.
- One failed record does not necessarily roll back prior records.
- Requires managing partial success, ordering, and idempotency.
- Each unit of work needs its own transaction/persistence context.

| Criterion | Whole file | Per record/chunk |
|---|---|---|
| Atomicity | Entire file | Individual record/chunk |
| Rollback when one row fails | Rolls back whole file | Rolls back only failed unit |
| Transaction count | Few | Many |
| Persistence context memory | Can grow large | Can be bounded |
| Continue after error | Not inside errored transaction | Yes, in a fresh transaction |
| Suitable for | All-or-nothing imports | Partial acceptance/reconciliation |

Choose according to the business contract before tuning throughput.

## 24. Batch Processing with Chunk Boundaries

If a transaction per row adds too much overhead, split into chunks:

```text
Input file: 100,000 rows
      |
      +--> Chunk 1: rows 1..500
      |       transaction + Session A
      |       commit or rollback whole chunk
      |
      +--> Chunk 2: rows 501..1000
      |       transaction + Session B
      |       commit or rollback whole chunk
      |
      +--> ...
```

Inside each chunk, if a persistence exception occurs, roll back/discard that chunk's `Session`. If policy allows continuing, re-process the chunk cleanly:

- Retry the whole chunk with a fresh `Session`.
- Subdivide the chunk to isolate bad rows.
- Route failed rows to an error report/quarantine.
- Process remaining rows in fresh transactions.

Never continue looping inside the `Session` that just threw a persistence exception.

## 25. Retrying Is Not the Answer for Every Exception

Classify errors before retrying:

| Error type | Auto-retry? | Reason |
|---|---|---|
| Deadlock victim | Possibly | DBMS chose one competing transaction to roll back |
| Serialization failure | Possibly | Retry whole transaction with a fresh snapshot |
| Temporary connection failure | Possibly per policy | Needs fresh connection and backoff |
| Lock timeout | Conditionally | Must control load and cap retries |
| Unique constraint violation | Usually no | Input/business conflict will not disappear on its own |
| `NOT NULL`/FK violation | Usually no | Bad data or wrong operation order |
| Optimistic lock conflict | Possibly per business rules | Requires reload and conflict resolution |
| Mapping/SQL syntax error | No | Configuration/code bug |
| Unsupported operation | No | Fix implementation |

Retries should target transient failures identified via SQLState/vendor codes or reliable exception translation. Do not retry every `PersistenceException`.

## 26. Retry the Entire Transaction, Not Just the Final SQL

Serialization failures/deadlocks typically mean transaction logic must re-execute against fresh state.

```text
Attempt 1:
  New transaction + Session
  Read current state
  Apply business operation
  Flush/commit -> transient failure
  Rollback + discard Session

Attempt 2:
  New transaction + Session
  Read current state again
  Re-evaluate business operation
  Flush/commit
```

Do not reuse detached entity instances from the failed attempt as if they reflect latest state. Reload required data inside the new transaction, re-evaluate business invariants, and run the operation from the beginning.

## 27. Optimistic Locking Exceptions Also End the Unit of Work

Example versioned entity:

```java
@Entity
public class InventoryItem {

    @Id
    private Long id;

    @Version
    private long version;

    private int available;
}
```

Two transactions both load version 5. Transaction A commits version 6; transaction B attempts to update version 5 and receives an optimistic lock failure.

Do not catch it and keep mutating transaction B's managed object. Transaction B must roll back. If business rules permit retrying:

1. End the failed transaction.
2. Open a fresh transaction/session.
3. Load the latest `InventoryItem`.
4. Recompute quantity and business rules.
5. Re-attempt the update.
6. Cap retry attempts.

Never manually increment `version` on the object to bypass conflicts.

## 28. Do Not Retain Managed Entities Across a Failed Transaction

An entity object remains a Java object after rollback, yet its in-memory state may not match the database.

Example:

```java
Product product = new Product("SKU-100");
session.persist(product);
session.flush(); // Error
// product still exists on the heap.
```

After rollback, do not assume this object was saved or can be reused in another `Session` without inspection. A generated ID may already have been populated; field values/snapshots may no longer align with the database.

If retrying, instantiate a fresh entity from input/domain commands or reload state from the database in a new `Session`. Do not rely on rollback restoring every Java field on the object.

## 29. Commit Exceptions Can Occur After the Method Returns

With declarative transactions, method body code may finish normally while the transaction interceptor performs flush/commit after the method returns.

Example:

```java
@Transactional
public void create(ProductInput input) {
    repository.save(map(input));
    // Flush is not called here.
}
```

A constraint violation can surface only when Spring commits the transaction after the method exits. Thus callers may receive an exception even though the `save()` line threw nothing.

If you need to detect constraint failures inside the service method, flush explicitly. Still, early flushing does not remove the need to roll back on error.

Do not wrap only `repository.save()` in a `try/catch` assuming all persistence errors were caught.

## 30. Why Does `save()` Returning an Entity Not Prove Commit?

Spring Data JPA `save()` usually calls `persist` or `merge` based on entity state. It does not necessarily flush and commit at method return time.

```text
repository.save(entity)
       |
       v
Entity becomes managed / merge state copied
       |
       v
Method returns
       |
       v
Transaction interceptor flushes
       |
       v
Database constraint check
       |
       v
Commit or rollback
```

A success response constructed before the transaction actually commits may not reflect the final outcome. If an API must reply only after commit, place transaction boundaries properly and let commit exceptions propagate to callers/handlers.

## 31. Checked Exceptions and Rollback Rules

Spring defaults to rolling back on `RuntimeException` and `Error`, whereas checked exceptions do not trigger rollback by default in all setups.

Example:

```java
@Transactional
public void importOne(ProductInput input)
        throws IOException {
    repository.save(map(input));
    throw new IOException("file read failed");
}
```

Depending on rollback rules, the transaction may commit even when a checked exception escapes. You can configure:

```java
@Transactional(rollbackFor = IOException.class)
public void importOne(ProductInput input)
        throws IOException {
    // ...
}
```

Rollback rules only govern the transaction outcome when the interceptor processes the exit. They do not restore a `Session` after a Hibernate/JDBC exception.

Once a persistence exception occurs, roll back and discard the `Session` regardless of whether code catches it.

## 32. `UnexpectedRollbackException` Is Usually a Symptom, Not the Root Cause

A flow:

```text
Outer @Transactional method
       |
       v
Inner repository operation
       |
       v
Persistence exception
       |
       v
Exception caught/swallowed
       |
       v
Transaction marked rollback-only
       |
       v
Outer method returns normally
       |
       v
Spring attempts commit
       |
       v
UnexpectedRollbackException
```

When seeing `UnexpectedRollbackException`, search for the *first* exception inside the transaction, not just the final one. It may have been caught/logged deeper down.

Investigation steps:

- Find the earliest Hibernate/JDBC stack trace.
- Identify the SQL and bind parameters.
- Inspect constraints/database state.
- Check where the transaction was marked rollback-only.
- Check whether an exception was caught.
- Check nested `@Transactional` propagation.
- Check commit/flush boundaries.

Do not fix it by disabling rollback-only or adding `noRollbackFor` when the root cause is a persistence failure.

## 33. Nested Transactions Do Not Automatically Create a New Session

Spring propagation modes have distinct semantics:

| Propagation | General behavior |
|---|---|
| `REQUIRED` | Joins current transaction or creates a new one |
| `REQUIRES_NEW` | Suspends current transaction and starts a new one |
| `NESTED` | Uses a savepoint if transaction manager/resource supports it |
| `SUPPORTS` | Joins if active, otherwise runs non-transactionally |
| `NOT_SUPPORTED` | Suspends current transaction |
| `NEVER` | Requires no active transaction |
| `MANDATORY` | Requires an existing transaction |

`REQUIRED` does not start a new unit of work if a transaction is already active. A child method annotated `@Transactional` by default shares the caller's transaction and persistence context.

`NESTED` usually relies on savepoints and does not imply a fresh Hibernate `Session`. The JPA persistence context can still contain inconsistent state after an exception. Do not use `NESTED`/savepoints as a way to recover a `Session` that threw a persistence exception.

To continue independently, use a fresh transaction/persistence context by explicit design and catch errors outside the failed boundary.

## 34. Limitations of `REQUIRES_NEW`

`REQUIRES_NEW` can start a new transaction while suspending the outer one. However:

- It must pass through a Spring proxy or `TransactionTemplate` properly.
- The outer transaction still exists and may already be rollback-only.
- The outer persistence context is not automatically repaired.
- An errored outer `Session` still must not be reused.
- Connection pools need enough capacity for nested transactions.
- A committed inner transaction persists even if the outer transaction rolls back.

If a persistence exception already occurred in the outer transaction, do not catch it, invoke an inner `REQUIRES_NEW`, and then keep using the outer `Session`. End the outer transaction and continue in an outer orchestration layer.

## 35. Do Savepoints Replace Rollback and a Fresh Session?

Some JDBC/database workflows support savepoints. You can roll back part of a transaction to a savepoint in plain SQL/JDBC if driver/database and transaction manager support it.

However, savepoints do not automatically synchronize Hibernate's persistence context/action queue. Hibernate `Session` may hold state inconsistent with the database after rollback-to-savepoint. JPA provides no portable mechanism to restore all internal state in that scenario.

Do not use savepoints as a default answer to "catch persistence exception and reuse the same Session." For partial success, give each item/chunk an independent transaction/persistence context, or use a dedicated database/JDBC mechanism without mixing it with a managed `Session`.

## 36. Open Session in View Does Not Allow Reusing a Session After Failure

Open Session in View (OSIV) keeps the `EntityManager`/`Session` open across the web layer to support lazy loading during response rendering. That does not mean a `Session` can continue being used after a persistence exception.

If a service flush fails and the controller catches the exception, the OSIV filter may still leave the `Session` open for the remainder of the request. Yet that `Session` is not healthy merely because it has not been closed yet.

After a persistence failure:

- Let the transaction roll back.
- Do not run additional lazy loads/queries on that `Session`.
- Do not render an entity graph relying on the errored persistence context.
- Return a response via an independent DTO/error object.
- Let the framework finish the request/session lifecycle.

OSIV manages `Session` lifetime, not transaction recovery.

## 37. Do Not Run Diagnostic Queries on an Errored Session

Anti-pattern:

```java
try {
    entityManager.flush();
} catch (PersistenceException ex) {
    log.error("Save failed", ex);

    // Wrong: querying on the persistence context that just failed.
    Long count = entityManager.createQuery(
        "select count(p) from Product p",
        Long.class
    ).getSingleResult();
}
```

That query can hit transaction-aborted errors, rollback-only state, connection errors, `Session` state errors, or auto-flush pending actions again.

If you need to inspect database state, do so after rollback/transaction completion using a fresh transaction/session or an independent read tool. Never use an errored `Session` to verify fallout.

## 38. Logging Should Preserve Root Causes and Transaction Context

Useful logs should capture:

- Operation/business correlation ID.
- Entity type and identifier if available.
- Transaction boundary/attempt number.
- SQLState/vendor error code if available.
- Hibernate exception type.
- Root cause chain.
- Tenant/database context if appropriate and without leaking data.
- Whether rollback succeeded or rollback itself threw an error.
- Whether a retry will happen.

Avoid logging raw entity `toString()` if it can dereference lazy associations or expose PII. Avoid logging sensitive bind parameters in production.

Never log just "skip record" when the transaction actually rolled back the whole batch.

## 39. Do Not Send External Side Effects Before Transaction Commit

A transaction may persist data and then publish a message/email before committing:

```java
@Transactional
public void createOrder(OrderRequest request) {
    PurchaseOrder order = map(request);
    repository.save(order);

    eventPublisher.publishEvent(
        new OrderCreated(order.getId())
    );

    repository.flush(); // May fail after event was published.
}
```

If an event goes out externally before DB commit, consumers can observe an event for an `Order` that never existed or a transaction that eventually rolled back.

Persistence exceptions highlight this hazard. Use:

- Transactional event listeners at the after-commit phase if semantics fit.
- Transactional outbox to persist events in the same DB transaction and publish later.
- Idempotent consumers.
- Explicit retry/outbox status tracking.

Never assume a database rollback recalls an email, HTTP call, or already-published message.

## 40. Test Proving a Session Is Not Reused After a Persistence Exception

An integration test can deliberately trigger a constraint violation:

```java
@Test
void persistenceFailureEndsCurrentUnitOfWork() {
    Session session = sessionFactory.openSession();
    Transaction tx = session.beginTransaction();

    try {
        session.persist(new Product("DUPLICATE"));
        session.persist(new Product("DUPLICATE"));

        assertThrows(
            PersistenceException.class,
            session::flush
        );

        if (tx.isActive()) {
            tx.rollback();
        }
    } finally {
        session.close();
    }

    // Open a fresh Session only after the old unit of work ended.
    try (Session fresh = sessionFactory.openSession()) {
        Transaction freshTx = fresh.beginTransaction();

        long count = fresh.createQuery(
            "select count(p) from Product p where p.sku = :sku",
            Long.class
        ).setParameter("sku", "DUPLICATE")
         .getSingleResult();

        freshTx.commit();
        assertEquals(0L, count);
    }
}
```

Exact exception types may be wrapped by Hibernate/JPA/driver. In real tests, match exception assertions to your DBMS/version and verify the root cause SQLState.

This test proves the failed transaction does not commit data and verification queries run in a fresh `Session`.

## 41. Testing Spring Rollback When Exceptions Propagate

Integration test example:

```java
@SpringBootTest
class ProductTransactionTest {

    @Autowired ProductService service;
    @Autowired ProductRepository repository;
    @Autowired JdbcTemplate jdbc;

    @Test
    void constraintFailureRollsBackTransaction() {
        assertThrows(
            DataIntegrityViolationException.class,
            () -> service.createDuplicateProduct()
        );

        Integer count = jdbc.queryForObject(
            "select count(*) from products where sku = ?",
            Integer.class,
            "DUPLICATE"
        );

        assertEquals(0, count);
    }
}
```

Ensure the test itself is not wrapped in an outer test transaction that alters the semantics under test. If `@DataJpaTest` or `@Transactional` on the test class opens a transaction automatically, design explicit test transaction boundaries.

## 42. Testing Swallowed Exceptions and Rollback-Only

A test can demonstrate that catching exceptions does not guarantee commit:

```java
@Transactional
public void badImport() {
    try {
        repository.save(duplicateProduct());
        repository.flush();
    } catch (DataIntegrityViolationException ex) {
        // Intentionally swallowed to demonstrate anti-pattern.
    }
}
```

Call the method through the Spring proxy and verify that the commit boundary throws `UnexpectedRollbackException` or rolls back per provider/transaction manager.

Do not write tests expecting `badImport()` to succeed. This test illustrates regression guarding against the anti-pattern—or better yet, remove the broken method from production code entirely.

## 43. Batch Test: One Record Fails, Next Record Uses a Fresh Transaction

If the policy is partial success:

```java
@Test
void importerContinuesAfterFailedRecordInNewTransaction() {
    List<ImportResult> results = importer.importAll(List.of(
        validInput("SKU-1"),
        duplicateInput("SKU-1"),
        validInput("SKU-2")
    ));

    assertEquals(3, results.size());
    assertTrue(results.get(0).success());
    assertFalse(results.get(1).success());
    assertTrue(results.get(2).success());

    assertTrue(productExists("SKU-1"));
    assertTrue(productExists("SKU-2"));
}
```

Critical condition: `importer` catches exceptions **outside the rolled-back transaction callback**, never inside a record's transaction while continuing with the same persistence context.

This tests the business partial-success contract rather than merely Hibernate APIs.

## 44. Testing Optimistic Locking with Two Transactions

To verify concurrent failure:

1. Open two `EntityManager`s.
2. Transaction A and B both load the same row/version.
3. A updates and commits.
4. B updates and flushes/commits.
5. B receives an optimistic lock failure.
6. Roll back/close B.
7. A fresh transaction reads the final version and state.
8. If retrying, retry in a fresh transaction and verify business rules recompute.

Use latches/barriers to synchronize the two threads; avoid `Thread.sleep()` due to timing flakiness.

Run the test on a DBMS matching production isolation/locking.

## 45. Verifying Database State via a Fresh Connection

After rollback, inspect the database using a fresh transaction/session:

- Does the parent row exist or not?
- Do child rows remain?
- Was the unique key released?
- Do audit revisions exist for the failed transaction?
- Are there gaps in sequences/identities?
- Were outbox/event rows rolled back together?

Do not assert contiguous ID sequences; DBMSs can allocate sequence values even when transactions roll back.

When checking via JDBC, make sure the fresh connection does not share the old transaction or read uncommitted state. Use an independent transaction boundary and appropriate isolation.

## 46. Hibernate Batching and JDBC Batching Do Not Make Exceptions Safer

Hibernate JDBC batching groups multiple `INSERT`/`UPDATE` statements into batches. When flushing a batch fails, the driver may report an error on a single statement or the entire batch; some update counts may be unknown or a batch may partially execute depending on driver/database.

This makes attempting to reuse a `Session` after a batch exception even more hazardous.

You must:

- Roll back the transaction on batch persistence exceptions.
- Discard the `Session`.
- Never infer which rows in the batch succeeded or failed solely from an exception message.
- Use a fresh transaction for retries.
- Design batches to be idempotent.
- Test against the real JDBC driver/database.

Enabling `hibernate.jdbc.batch_size` is a throughput optimization, not an automatic per-entity partial-rollback mechanism.

## 47. Bulk DML and Native SQL Also Need Clear Transaction Boundaries

Bulk JPQL/native SQL may not keep the persistence context synchronized like entity operations. If a bulk statement fails, the transaction can fail as well.

After successful bulk DML, handle clearing/refreshing caches/persistence contexts per semantics. After failed bulk DML, roll back and terminate the transaction; do not reuse the same `Session` to run the next bulk statement.

Do not confuse stale state after bulk DML with an excuse to ignore persistence exceptions.

## 48. Entity Listeners/Callbacks Are Not the Place to Swallow Persistence Failures

If a callback or listener invokes a repository/`Session` and catches an exception:

```java
@PreUpdate
void beforeUpdate() {
    try {
        // Nested persistence work inside callback.
    } catch (RuntimeException ex) {
        // Swallow exception.
    }
}
```

This can trigger reentrant persistence operations, confusing transaction state, and masked exceptions. Keep entity lifecycle callbacks narrow, avoid unnecessary extra persistence work inside them, and never swallow database exceptions.

If a callback needs validation, prefer domain validation prior to persistence. For side effects, use application services/outboxes aligned with transaction lifecycles.

## 49. Transaction Timeouts and Connection Failures

A transaction timeout or connection failure can occur when:

- A query runs too long.
- A lock wait exceeds timeout.
- A connection suffers a network reset.
- The database fails over.
- The pool hands out a stale connection.
- The driver hits a socket timeout.

After errors like these, never reuse the old unit of work's `Session`/connection. Roll back/close as supported by the framework, let the pool evict broken connections per driver/provider semantics, and retry in a fresh transaction only if the error classifies as transient.

Never retry infinitely. Use exponential backoff with jitter, cap attempts, and guarantee idempotency.

## 50. Be Careful When Transaction Rollback Itself Fails

Rollback can fail if the connection dropped or the database became unreachable. When that happens:

- Keep the original persistence exception.
- Attach the rollback failure as a suppressed/secondary cause.
- Close/discard the `Session`.
- Let the connection pool handle the invalid connection per integration.
- Do not manually reuse the connection.
- Do not assume the database rolled back cleanly if connectivity dropped right during commit/rollback.

A network failure around commit creates an **uncertain outcome**: the client does not know whether the transaction committed or not. Never blindly retry a non-idempotent command. Use an idempotency key or a reconciliation query inside a fresh transaction to determine the outcome.

## 51. Idempotency When Retrying

Example API creating a payment/order:

- Request is submitted.
- Database commit may succeed.
- Network drops before the client receives the response.
- Client retries.
- Without an idempotency key, the system may create a duplicate.

Store a unique idempotency key durably inside the same transaction as the business result. On retry, a fresh transaction checks the key and returns the already-committed result if present.

This differs from retrying after a constraint violation, yet follows the same principle: every attempt uses a fresh transaction and handles uncertain outcomes per business contract.

## 52. Do Not Hold Transactions Open During Wait/Backoff

Wrong:

```java
@Transactional
public void retryOperation() {
    for (int attempt = 0; attempt < 3; attempt++) {
        try {
            doDatabaseWork();
            return;
        } catch (TransientException ex) {
            sleep(backoff(attempt));
        }
    }
}
```

Once an exception happens in a persistence operation, the transaction/`Session` may already be broken; sleeping does not heal it. Holding the transaction open during backoff also ties up connections, locks, and resources.

Retry orchestration belongs outside the transactional method:

```java
public void retryOperation() {
    for (int attempt = 1; attempt <= 3; attempt++) {
        try {
            writer.executeInNewTransaction();
            return;
        } catch (TransientDataAccessException ex) {
            if (attempt == 3) throw ex;
            backoff(attempt);
        }
    }
}
```

Each call to `writer` terminates its transaction before retry delay starts.

## 53. Logging Must Not Turn Catch into Continue

A safe pattern:

```java
try {
    writer.saveInNewTransaction(input);
} catch (DataIntegrityViolationException ex) {
    log.warn(
        "Import item rejected: correlationId={}, sku={}, cause={}",
        correlationId,
        input.sku(),
        rootCauseCode(ex)
    );

    results.add(ImportResult.failure(input.sku()));
}
```

Here, `writer.saveInNewTransaction` already ended/rolled back its transaction before the exception reached the caller. The caller does not hold `writer`'s `Session` to reuse.

Log only necessary data; avoid raw entities or sensitive bind values. If an error is fatal for the whole batch, stop the batch per policy instead of continuing.

## 54. Diagnostic Checklist When Seeing Session Exceptions

When logs show messages like "Session is closed", "transaction is marked rollback-only", "current transaction is aborted", or secondary persistence errors following an earlier exception, find the root cause:

1. What was the very first exception?
2. Did it originate in `persist`, `merge`, `flush`, auto-flush, or `commit`?
3. Which SQL statement just executed?
4. What is the SQLState/vendor error code?
5. Did the database transaction enter an aborted state?
6. Where did Hibernate/JPA/Spring mark rollback-only?
7. Was an exception caught and swallowed inside the transaction?
8. Did code continue using the same `EntityManager`/`Session`?
9. Is a nested `REQUIRED` method sharing the transaction?
10. Is `REQUIRES_NEW` bypassed by self-invocation?
11. Is a retry looping inside the same transaction?
12. Are bulk/native SQL or callbacks causing additional side effects?
13. Did rollback complete?
14. Are a fresh `Session` and transaction created before the next attempt?
15. Is the commit outcome uncertain due to a network failure?

Do not fix only the last exception in the log. Find the first failure that broke the unit of work.

## 55. Exception Handling Rules by Layer

```text
HTTP/controller or batch orchestrator
    |
    +-- validate request
    |
    +-- call transactional service
            |
            +-- begin transaction + persistence context
            |
            +-- perform ORM operations
            |
            +-- flush/commit
            |
            +-- success -> return result
            |
            +-- persistence exception
                    |
                    +-- rollback + close/discard context
                    |
                    +-- exception propagates
    |
    +-- map error / record failed item
    |
    +-- if retry/continue:
            call a NEW transactional unit of work
```

The transactional service owns one unit of work. The orchestration layer decides whether to stop, retry, or continue. The web layer translates application exceptions into HTTP responses. Never mix all three responsibilities inside a single method that catches exceptions and reuses the same `Session`.

## 56. Questions to Answer Before Designing Partial Success

When requirements say "import 10,000 rows, skip bad rows, and save the rest," clarify:

- Is a single row or a chunk the atomic unit?
- Should earlier successful rows stay committed if a later row fails?
- Are duplicate keys treated as errors or updates/upserts?
- Should transient DB errors be retried?
- Are there ordering dependencies across rows?
- Do foreign keys reference other rows in the same file?
- Should audit history capture individual rows or the entire batch?
- Are error reports and resume capabilities required?
- Is there an idempotency key to prevent duplicates on retry?
- Does connection/transaction throughput support per-row transactions?

Once answered, choose transaction boundaries and persistence context lifetimes accordingly. Never use catch-and-continue inside one `Session` as a substitute for batch design.

## 57. Quick Decision Table

| Situation | Don't do | Do instead |
|---|---|---|
| Unique constraint on flush | Catch and persist next row in same `Session` | Roll back/close; process next row in a fresh transaction |
| `UnexpectedRollbackException` | Disable rollback-only to force commit | Find first persistence exception and where it was swallowed |
| PostgreSQL "current transaction is aborted" | Run next `SELECT` on same connection | Roll back the transaction |
| Optimistic lock failure | Edit version on old object | Roll back, reload, and recompute in a fresh transaction |
| Batch insert failure | Keep flushing old batch/session | Roll back/discard; retry or subdivide into new chunks |
| Spring method catches exception | Assume transaction recovered | Let it roll back and exit the boundary |
| Need partial success | One transaction for all while swallowing errors | Separate transaction/session per row or chunk |
| Need retry | Loop inside the same `@Transactional` method | Retry outside the boundary with a fresh `Session` |
| Need to inspect DB after error | Query on the `Session` that just threw | Open a fresh transaction/session |
| Rollback hits network error | Assume it definitely didn't commit | Handle uncertain outcome via idempotency/reconciliation |

## 58. Conclusion

Swallowing a persistence exception and continuing to use the same Hibernate `Session` is a transaction lifecycle bug. Once a `Session` throws an exception during persistence operations, the persistence context may no longer be consistent, the transaction may be rollback-only, and the database transaction may already be in a failed state.

Principles to uphold:

1. **Distinguish business validation before persistence from Hibernate/JDBC exceptions.**
2. **Remember errors may surface only at flush, auto-flush, or commit**, not necessarily at `persist`/`save`.
3. **After a persistence exception, roll back the transaction and close/discard the `Session`.**
4. **Never use `clear()` or a new query to try recovering an errored `Session`.**
5. **Never catch and commit, swallow exceptions, or keep looping on the same persistence context.**
6. **In Spring, exceptions caught inside `@Transactional` may never reach the interceptor; the transaction may still be rollback-only.**
7. **`noRollbackFor`, `NESTED`, and savepoints are not ways to repair an errored `Session`.**
8. **Retry the entire unit of work in a fresh transaction and `Session`**, and only for transient errors with safe retry semantics.
9. **For partial success, split transactions per record/chunk** and catch errors outside the already-rolled-back boundary.
10. **Test on a production-compatible database**, covering flush failures, rollbacks, optimistic locking, batching, Envers/caching if applicable, and uncertain commit outcomes.

A `Session` represents a stateful persistence context. When a persistence operation puts that `Session` into an untrustworthy state, terminate that unit of work. Starting fresh with a new transaction and `Session` gives the application clean state to continue, retry, or fail cleanly without hiding uncommitted data.
