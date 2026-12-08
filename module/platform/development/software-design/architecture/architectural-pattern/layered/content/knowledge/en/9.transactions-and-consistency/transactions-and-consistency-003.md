# Understanding Unit of Work, Write Timing, Commit, and Rollback

When a use case modifies data, calling `save()` or mutating an object in memory does not necessarily mean the data has been durably written to the database. An ORM may track changes in a working area, batch multiple operations, and send SQL at an appropriate moment. Afterward, the database transaction commits to confirm the changes. If the transaction rolls back, changes whose SQL was already sent within that transaction can still be canceled.

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, focusing on organizing software with layered architecture. In the **Transactions and Consistency** chapter, we examine Unit of Work, write timing, commit, and rollback through Java examples with JPA and Spring. Understanding this lifecycle helps place transaction boundaries properly in the application layer and prevents reporting success before data is actually confirmed.

## What Is Unit of Work?

Unit of Work is a design pattern that tracks changes to be made within a scope of work, then coordinates writing those changes to storage. Rather than having every object immediately fire an independent SQL statement upon modification, a Unit of Work can record:

- New objects to be added (new/insert).
- Managed objects that changed and need updating (dirty/update).
- Objects to be deleted (removed/delete).

When the work finishes, the Unit of Work coordinates the write operations. If the operations belong to the same database transaction, they can be committed together or rolled back together.

In JPA, `EntityManager` manages a persistence context. The persistence context typically fulfills the Unit of Work role: it tracks managed entities, detects changes, and synchronizes them with the database. Implementation details such as how changes are detected may vary across providers, but the core idea is that changes are managed within a scope prior to flushing.

The persistence context also commonly maintains an identity map: within the same context, looking up the same entity by the same primary key returns the same managed instance. Consequently, operations within the same use case can work on a consistent representation of that entity.

## From In-Memory Changes to Database Records

Consider confirming an order. The order is in `PENDING` status; the use case checks conditions and transitions it to `CONFIRMED`.

```java
@Service
class ConfirmOrderService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void confirm(UUID orderId) {
        Order order = entityManager.find(Order.class, orderId);
        if (order == null) {
            throw new OrderNotFoundException(orderId);
        }

        order.confirm();
        // The entity is managed; JPA tracks the change.
    }
}
```

In this example, `find` loads the entity into the persistence context. When `order.confirm()` changes state, JPA can detect the change via dirty checking. Calling `save()` is unnecessary solely to update a managed entity inside an active JPA transaction. When the transaction synchronizes changes, the provider generates the appropriate SQL.

The lifecycle can be visualized as follows:

```mermaid
flowchart TD
    A[Application service starts transaction] --> B[EntityManager manages entity]
    B --> C[Mutate object in memory]
    C --> D[Unit of Work tracks changes]
    D --> E[Flush: send SQL within transaction]
    E --> F{Transaction commits?}
    F -->|Yes| G[Database confirms changes]
    F -->|No| H[Rollback: discard transaction changes]
```

These steps represent a general model. Certain persist/remove operations may be queued; SQL may be sent prior to method completion if the provider needs an early flush. What matters is distinguishing managed in-memory state, SQL sent within a transaction, and a committed transaction.

## Flush Is Not Commit

Flushing is the operation of synchronizing the state managed by the persistence context with the database by sending the necessary SQL statements. For example:

```java
@Transactional
public void confirmAndCheck(UUID orderId) {
    Order order = entityManager.find(Order.class, orderId);
    order.confirm();

    entityManager.flush();

    // Update SQL has been sent in the current transaction.
    // The transaction has still not committed at this line.
}
```

After `flush()`, the database has received the SQL statements within the current transaction, but the changes are not yet finally confirmed. The transaction can still roll back. Other transactions normally do not see uncommitted changes yet, depending on the isolation level and database mechanism.

JPA may flush at several common points:

- When the application explicitly calls `EntityManager.flush()`.
- Before a transaction commits.
- Before a query under `AUTO` flush mode if the provider determines pending changes could affect the query result.

With `FlushModeType.COMMIT`, the provider may delay flushing until near commit time; however, the application should not rely on a specific SQL ordering unless guaranteed by the JPA contract or current configuration. Automatic flushes may also occur at other times depending on the provider and operation.

Flushing is useful when you need to catch SQL or constraint errors early before proceeding to another step in the same transaction, or when ensuring changes are synchronized so a subsequent query sees them within the current transaction. Still, calling flush frequently can diminish batching benefits and does not replace proper transaction design.

## Commit Confirms the Transaction

Commit is the operation that terminates a transaction by confirming its changes. When commit succeeds, the database accepts the transaction and the changes become committed data under the guarantees of the DBMS.

In a Spring application, `@Transactional` usually marks the transaction boundary on an application-layer method. When the method is called through a Spring proxy, the transaction interceptor starts or joins a transaction according to the configured propagation. When the method returns normally, the interceptor instructs the transaction manager to commit if this boundary owns the transaction.

```java
@Service
class TransferMoneyService {
    private final AccountRepository accounts;

    TransferMoneyService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional
    public void transfer(UUID fromId, UUID toId, Money amount) {
        Account from = accounts.getById(fromId);
        Account to = accounts.getById(toId);

        from.withdraw(amount);
        to.deposit(amount);
    }
}
```

Both balance changes belong to the same transaction. If commit succeeds, both changes are confirmed. If one operation causes the transaction to roll back, the database does not retain only the withdrawal or only the deposit. This protects the critical invariant of money transfer: money must neither vanish nor be created out of thin air due to only half the operation succeeding.

Normal method return allows Spring to proceed to commit, yet commit can still fail at the end of the method due to constraints, deadlocks, connection errors, or optimistic locking conflicts. Therefore, a call through a proxy is only considered complete once the interceptor finishes committing successfully. Do not send a "completed" notification before the transaction boundary returns successfully.

Note: Spring's `@Transactional` relies on proxies in common configurations. Calling another transactional method via `this.someMethod()` on the same object (self-invocation) usually bypasses the proxy, so the annotation on the called method may not establish a separate transaction boundary as expected. Place boundaries on public methods invoked from another bean or configure an appropriate mechanism.

## Rollback Cancels Transaction Changes

Rollback ends a transaction by discarding the uncommitted changes made by that transaction. For instance, if a transfer has deducted funds from the source account but crediting the target account fails, rollback returns the database to its pre-transaction state.

With Spring, the common default is to roll back when a transactional method exits via a `RuntimeException` or `Error`. Checked exceptions do not trigger rollback automatically by default; if you want rollback when a specific checked exception is thrown, declare `rollbackFor`:

```java
@Transactional(rollbackFor = PaymentRejectedException.class)
public void pay(Invoice invoice) throws PaymentRejectedException {
    invoice.markPaid();
    paymentRepository.record(invoice);
    paymentGateway.capture(invoice); // May throw a checked exception.
}
```

This is an example of rollback configuration, not a recommendation to call a payment service from inside a long-running database transaction. Calling external services can prolong a transaction and cannot be automatically rolled back with the database; a later section explains this limitation.

Rules can be customized using `rollbackFor` or `noRollbackFor`. Establish consistent conventions within the project so readers know when errors roll back a transaction. Do not assume every exception triggers a rollback.

### Catching an Exception and Continuing Can Allow the Transaction to Commit

A frequent error is catching an exception inside a transactional method and not rethrowing it:

```java
@Transactional
public void updateOrder(Order order) {
    try {
        order.updateAddress(...);
        orderRepository.save(order);
        auditRepository.save(...);
    } catch (RuntimeException ex) {
        log.warn("Could not update order", ex);
        // Not rethrown and not marked rollback-only.
    }
}
```

If the exception is swallowed and the method returns normally, Spring may commit the transaction. Certain persistence errors already mark the transaction rollback-only or prevent commit, but you should not depend on that. If an error means the entire use case must fail, let the exception propagate or deliberately mark the transaction rollback-only.

Conversely, returning a business result like `Rejected` is also a normal exit. If the use case already modified data before producing the rejection result, the transaction may commit those modifications. Validate rejection conditions before writing, or use an explicit rollback policy when the business requires discarding the whole operation.

Spring provides `TransactionAspectSupport.currentTransactionStatus().setRollbackOnly()` to mark the current transaction rollback-only when needed. This is a Spring-specific API; use it only when the use-case contract truly needs to return normally while still discarding the transaction. Another option is to throw a semantically clear exception and map it at the interface boundary.

## Where Should Unit of Work and Transaction Boundaries Be Placed?

A transaction boundary usually aligns with a use case requiring multiple data operations to succeed or fail together. The application layer understands the full sequence of work, making it the logical place for `@Transactional`.

For instance, an invoice-creation use case might load an order, compute totals, create an invoice, and save invoice lines. If these changes live in the same database and must remain consistent together, they usually belong in one transaction. A repository focuses on data access operations; it should not independently open and commit a separate transaction per save if doing so breaks use-case atomicity.

Not every read query requires a write transaction. For simple read flows, you can use a read-only transaction or omit opening a transaction depending on the technology and consistency needs. `readOnly = true` in Spring is primarily a hint to the transaction manager/provider; it is not an absolute security mechanism blocking every write statement across all databases.

Transactions should be short enough to minimize lock hold times and contention. Avoid keeping a transaction open while waiting for user input, uploading large files, or calling slow network services without specialized design. Long-running operations or those spanning multiple services may need multi-step workflows, sagas, or compensating mechanisms rather than a single database transaction.

## Commit and Rollback Do Not Automatically Undo External Side Effects

Database rollback only discards changes belonging to that database transaction. It does not automatically recall sent emails, HTTP requests sent to a payment service, messages published to a broker, or files written to external storage.

For example, if the application sends an "Order Confirmed" email before the transaction commits, and the database then rolls back, the customer still receives the email even though the order was not saved. A safer approach is writing an event record to publish (outbox) in the same transaction as the order. A separate process reads the outbox after commit and dispatches the event; it must handle duplicate deliveries via idempotency or processed-state tracking.

```mermaid
flowchart LR
    A[Application service] --> B[(Database transaction)]
    B --> C[Save order]
    B --> D[Save outbox event]
    C --> E[Commit]
    D --> E
    E --> F[Outbox publisher]
    F --> G[Message broker / Email service]
```

Another approach is registering a post-commit callback, such as `@TransactionalEventListener(phase = AFTER_COMMIT)`, to emit events only after the transaction succeeds. However, an in-memory callback alone does not guarantee event delivery if the process terminates right after commit. When events must not be lost, a transactional outbox usually offers higher reliability because event data is persisted durably within the same transaction.

## Flush, Commit, and Rollback in Practice

| Situation | State After Operation | Key Reminder |
|---|---|---|
| Mutating a managed entity before flush | Changes reside in persistence context | SQL may not have been sent yet |
| Calling `flush()` successfully | SQL has been sent inside the transaction | Does not mean the transaction has committed |
| Commit succeeds | Changes are confirmed by the database | Success can be reported after the transaction boundary finishes |
| Rollback after flush | SQL sent in the transaction is discarded with the transaction | Does not mean external non-database side effects are undone |
| Flush or commit hits constraint violation | Transaction may fail or be marked rollback-only | Handle error at the transaction boundary and do not proceed as if saved |

After a rollback, do not continue using the persistence context as if it still reflects database state. With JPA, a failed transaction can leave the persistence context unsuitable for further work; in-memory entities are also not automatically restored to their pre-edit values. You should typically close the persistence context scope, reload data in a new transaction, and reprocess from committed state.

## Testing the Transaction Lifecycle

Test both business outcomes and data state after the transaction finishes:

| Case | What to Verify |
|---|---|
| Use case completes normally | Changes are committed and readable in a new transaction |
| Runtime exception thrown | Changes within the transaction are rolled back |
| Checked exception thrown with `rollbackFor` | Transaction rolls back per declared configuration |
| Checked exception without rollback rule | Verify actual default behavior of current Spring configuration |
| Successful flush followed by rollback | SQL leaves no committed data behind |
| Constraint error at flush/commit | Use case does not report success; error handled at appropriate boundary |
| Exception caught and returned normally | Verify clearly whether transaction committed or was marked rollback-only |
| Post-commit event emission | Event is only emitted after successful commit; outbox handles duplicate sends |

Integration tests against an appropriate database help verify real constraints, transactions, and flush behavior. Tests running inside a transaction that the test framework automatically rolls back upon completion can obscure real commit behavior; for use cases verifying commit, inspect data from a new transaction or configure the test so the transaction terminates as needed for observation.

## Choosing the Right Level of Control

ORMs and Unit of Work reduce manual SQL, track changes, and batch write operations. In exchange, the moment SQL is issued may not match the `save()` line or entity mutation line visible to the reader. Understanding flush and commit enables proper use of dirty checking, deliberate flushing when needed, and handling transaction errors at the right boundary.

Not every application needs a hand-rolled Unit of Work class. With JPA, the persistence context and transaction manager usually already provide this mechanism. Only build a separate abstraction if it clarifies contracts or serves multiple storage technologies. Whether using an ORM or direct SQL, the principle remains: clearly define the scope of work, know when data is actually sent, consider an operation complete only after successful commit, and never confuse database rollback with undoing external side effects.
