# Defining Transaction Boundaries

In an MVC application, a request typically flows through a Controller, application service, Model, and repository to perform a business operation. Some operations only read a single record, while others consist of multiple steps that must succeed together or fail together. A **transaction boundary** defines the span of work over which the system guarantees data consistency: when the transaction commits, changes are accepted; when it rolls back, changes belonging to the transaction are undone according to the storage system's mechanism.

This boundary should be defined around a **business use case**—an operation meaningful to a user or system—rather than placed arbitrarily around individual SQL statements or the entire HTTP request lifecycle. The Controller receives requests and produces responses; the application service typically orchestrates the use case and opens the transaction boundary; the Model protects invariants; repositories perform data access.

If a transaction is too small, a business operation may complete only halfway. If a transaction is too wide, the system holds locks and connections for too long, increasing contention, hurting scalability, and complicating external side effects. Good design determines which data must change atomically, when to commit, what must roll back, and what must execute after commit.

## 1. What Is a Transaction?

A transaction is a unit of work on data coordinated by a database management system or transaction manager according to configured consistency properties. In a relational database, a transaction typically includes one or more read/write operations. Changes are confirmed only on commit; if the transaction rolls back, the database discards uncommitted changes belonging to that transaction.

For example, transferring money between two accounts requires:

1. Reading balances of the source and destination accounts.
2. Verifying the source account has sufficient funds and both accounts are valid.
3. Debiting the source account.
4. Crediting the destination account.
5. Recording the transfer history.
6. Committing all changes.

If the debit is saved while the credit fails, the system must not lose money. Related modifications must reside within the same data transaction.

~~~mermaid
flowchart TD
    A["Begin transaction"] --> B["Read and validate data"]
    B --> C["Update source account"]
    C --> D["Update destination account"]
    D --> E["Record history"]
    E --> F{"All steps succeeded?"}
    F -->|Yes| G["COMMIT"]
    F -->|No| H["ROLLBACK"]
    G --> I["Outcome confirmed"]
    H --> J["Uncommitted changes discarded"]
~~~

A transaction is not another name for a service method. A method may open no transaction, join a caller's transaction, or start a new transaction depending on configuration. You must understand the actual boundaries created by the framework and transaction manager.

## 2. The Four ACID Properties

ACID refers to four properties commonly used to describe database transactions:

| Property | Meaning | Example |
|---|---|---|
| **Atomicity** | Changes in the transaction commit together or roll back according to transaction mechanics | Debit and credit must succeed together |
| **Consistency** | A transaction moves data from one valid state to another valid state according to defined constraints | Balance remains non-negative if business rules and constraints require it |
| **Isolation** | Concurrent transactions are observed according to the chosen isolation level | Two updates do not read/write data in a way that yields invalid results |
| **Durability** | Once committed successfully, data is stored durably per the DBMS guarantee | Order record persists after application restart |

ACID does not mean every business rule is automatically protected. The database only enforces constraints that are modeled and executed, such as `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, `CHECK`, locks, and transactions. Rules like "a shipped order cannot be cancelled" still need to be checked in the Model or use case.

Isolation also comes in multiple levels. Lower isolation levels may allow certain concurrent read phenomena; higher levels often consume more resources or increase transaction retry rates. Choose a level suited to business requirements and actual database behavior.

## 3. Placing Transaction Boundaries Around Use Cases

In MVC, Controllers should not open a separate transaction for each repository and manually orchestrate commits/rollbacks. A business operation often involves multiple steps and needs one component that understands the full intent of the action. An application service or use case is the appropriate place for that boundary.

~~~mermaid
sequenceDiagram
    actor User as User
    participant C as Controller
    participant S as Application Service
    participant M as Model
    participant R as Repository
    User->>C: POST /orders/{id}/approve
    C->>S: approve(command)
    S->>R: begin transaction / load order
    R-->>S: Order
    S->>M: validate and transition state
    S->>R: save changes
    S->>R: commit
    S-->>C: use case result
    C-->>User: HTTP response
~~~

An order approval use case may need to load the order, check permissions, validate state, update the approver, and record history. Those writes must share a transaction boundary if business rules require them to succeed together.

Spring example:

~~~java
@Service
class ApproveOrderService {
    private final OrderRepository orders;
    private final ApprovalHistoryRepository history;

    ApproveOrderService(
        OrderRepository orders,
        ApprovalHistoryRepository history
    ) {
        this.orders = orders;
        this.history = history;
    }

    @Transactional
    public ApprovalResult approve(ApproveOrderCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(OrderNotFoundException::new);

        order.approve(command.approverId());

        history.save(new ApprovalHistory(
            order.getId(),
            command.approverId()
        ));

        return new ApprovalResult(order.getId(), order.getStatus());
    }
}
~~~

In this example, the transaction wraps the business operation of approving an order. If saving the history fails and an exception triggers rollback, the order status update is also not committed. This relies on repositories using the same transaction manager and transaction mechanism.

The Controller handles the HTTP layer:

~~~java
@PostMapping("/{id}/approval")
ResponseEntity<ApprovalResponse> approve(
    @PathVariable UUID id,
    @AuthenticationPrincipal AppPrincipal principal
) {
    ApprovalResult result = approveOrderService.approve(
        new ApproveOrderCommand(id, principal.userId())
    );

    return ResponseEntity.ok(
        new ApprovalResponse(result.orderId(), result.status())
    );
}
~~~

The Controller does not need to know when connections commit or roll back. It converts the request into a command and expresses the outcome as an HTTP response.

### 3.1. Not Every Read Operation Needs a Long Transaction

A simple read query can run in a short read-only transaction or under the repository/framework default. Placing `@Transactional(readOnly = true)` on a query service expresses intent and enables framework/ORM optimizations in certain cases.

However, `readOnly` is typically a hint or optimization configuration; do not treat it as a security mechanism guaranteeing all write statements are blocked. Actual behavior depends on the transaction manager, ORM, and database.

If a use case reads multiple pieces of data that require a single consistent snapshot, consider boundaries and isolation levels carefully. If separate queries observe different points in time, aggregated results might not reflect a coherent state.

### 3.2. Do Not Span Transactions Across User Think Time

Never open a transaction when displaying a form and hold it open until the user submits the form minutes later. The user may leave the page, lose connectivity, or open multiple tabs. Long transactions hold connections and locks, increasing contention.

Instead:
- `GET` reads data and returns the form in one short execution.
- The user edits outside any transaction.
- `POST` submits new data in a separate request.
- The update use case opens a short transaction, checks versions, and commits.

If you need to detect whether data changed between form display and submission, use optimistic locking, version numbers, or ETags rather than keeping a transaction open throughout user interaction.

## 4. Transaction Boundaries Do Not Necessarily Match HTTP Boundaries

One HTTP request might call a single use case, multiple use cases, or only read data. Conversely, a single use case might be invoked from HTTP, a message consumer, a scheduled job, or an internal task.

Therefore, wrapping the use case in a transaction keeps behavior consistent regardless of the entry point. If transactions are opened only in Controllers, other invocation channels may bypass transactions. If transactions wrap the entire HTTP request, duration expands across binding, response rendering, or work that does not touch the database.

Examples:
- A `GET` request calls a read-only query service.
- A `POST` order-creation request calls a transactional use case.
- A message consumer calls the same order-creation use case without going through a Controller.
- A background job invokes a status-update use case using the exact same transaction rules.

Boundaries should follow the atomicity of the business operation, not merely annotations on an endpoint.

## 5. How Does Spring `@Transactional` Work?

In Spring, `@Transactional` declares metadata for the transaction infrastructure. Under the common proxy-based configuration, Spring wraps the bean in a proxy and opens or joins a transaction when a method is invoked through the proxy. When the method completes normally, the transaction commits; when a matching exception escapes, the transaction rolls back according to rules.

~~~java
@Service
class TaskService {
    private final TaskRepository repository;

    TaskService(TaskRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void complete(UUID taskId) {
        Task task = repository.findById(taskId)
            .orElseThrow(TaskNotFoundException::new);

        task.complete();
    }
}
~~~

With JPA, entities are managed inside the persistence context. When properties change, the ORM can detect dirty state and emit SQL during flush or commit. Calling `repository.save` for every mutation on an already managed entity is not strictly required by JPA, though calling `save` may be part of the project's repository abstraction.

### 5.1. Self-Invocation and Proxies

An important limitation of proxy-based transactions is that internal method calls within the same object (self-invocation) typically bypass the proxy. Consequently, annotations on internally called methods may not take effect as expected.

For example:

~~~java
@Service
class ImportService {

    public void importAll(List<Row> rows) {
        for (Row row : rows) {
            importOne(row);
        }
    }

    @Transactional
    public void importOne(Row row) {
        // save one row
    }
}
~~~

If `importAll` is invoked through the proxy and calls `this.importOne` internally, the call to `importOne` does not go through the proxy; the transaction annotation on `importOne` may fail to start its own transaction. Design clearer boundaries—for example, place the transactional operation in another bean and invoke it via a dependency, or place the transaction on `importAll` if the whole batch is one atomic unit.

Do not split beans purely to work around a technical quirk without considering transaction semantics. Clarify the intent: should the entire batch succeed together, or is each row an independent transaction?

### 5.2. Visibility and Transactional Methods

Proxy behavior depends on proxy type and Spring configuration. With interface or class-based proxies, limitations regarding visibility and `final`/`private` methods vary by mechanism. In standard applications, place `@Transactional` on `public` methods of application services invoked via Spring bean proxies unless the project intentionally uses another mechanism.

### 5.3. Thread-Bound Transactions in Imperative Models

In standard Spring imperative/JDBC/JPA stacks, the transaction context is bound to the current thread. If a transactional method uses an executor or `CompletableFuture` to run work on another thread, the active transaction does not automatically propagate to that thread.

Do not assume:

~~~java
@Transactional
public void updateAndRunAsync() {
    repository.updateSomething();

    executor.execute(() -> {
        repository.updateSomethingElse();
    });
}
~~~

The two operations may run in separate transactions or without a transaction at all. If async work must execute after the main transaction commits, emit an event after commit or use an outbox. If a background task needs its own transaction, have the worker invoke an independent transactional use case.

In Spring reactive stacks, transaction context can be managed via Reactor Context rather than thread-local storage. Do not mechanically apply imperative JDBC/JPA assumptions to a reactive stack.

## 6. Propagation: New Transaction or Join the Current One?

Propagation defines what happens when a transactional method is invoked while a transaction already exists or does not yet exist.

| Propagation | Common Behavior | When to Consider |
|---|---|---|
| `REQUIRED` | Join current transaction; create a new one if none exists | Default suited for most use cases and sub-services |
| `REQUIRES_NEW` | Suspend current transaction and start a new one | Independent record that must commit even if outer transaction rolls back, after careful evaluation |
| `SUPPORTS` | Join if one exists; otherwise execute non-transactionally | Logic that works in either context |
| `MANDATORY` | Require an active transaction, else throw an error | Component that must only run inside a transactional use case |
| `NOT_SUPPORTED` | Suspend current transaction and execute non-transactionally | Work that should not run inside an open transaction |
| `NEVER` | Require no active transaction | Ensure an operation never executes inside a transaction |
| `NESTED` | Nested transaction typically based on savepoints if supported by transaction manager | Partial rollback within an outer transaction when properly supported |

The default `REQUIRED` is usually appropriate. If a Controller calls service A and service A calls service B, both typically participate in the same physical transaction. If B fails according to rollback rules, the shared transaction may be marked rollback-only.

### 6.1. Caution with `REQUIRES_NEW`

`REQUIRES_NEW` creates an independent transaction. It can be useful when recording an audit log independently of the main operation, but evaluate the consequences carefully: the audit may commit while the main business operation rolls back. This makes sense if the audit records "operation attempted," but is wrong if the audit claims the operation succeeded.

A new transaction may also require an additional connection while the outer transaction remains suspended. Overusing `REQUIRES_NEW` can exhaust the connection pool or cause lock waits.

### 6.2. `NESTED` Is Not a Distributed Transaction

A nested transaction typically relies on savepoints within the same physical transaction and is only supported by certain transaction managers and data sources. It does not turn two databases, or a database and a message broker, into a single atomic transaction.

Verify the actual transaction manager and its capabilities before relying on `NESTED`.

## 7. Isolation and Concurrent Read Phenomena

Isolation determines how one transaction can observe changes made by another. Common levels in JDBC/Spring:

| Level | General Characteristics | Risks/Trade-offs |
|---|---|---|
| `READ_UNCOMMITTED` | Can read uncommitted data | Dirty reads may occur if supported by the database |
| `READ_COMMITTED` | Reads only committed data | A repeated query may see new values after another transaction commits |
| `REPEATABLE_READ` | Previously read data generally stays stable within the transaction per database definition | Phantom reads and implementation details vary across DBMSs |
| `SERIALIZABLE` | Aims for equivalence to serial execution | May reduce concurrency and raise serialization/retry errors |
| `DEFAULT` | Uses transaction manager/database default | Requires knowing the actual configuration |

Common phenomena include:

- **Dirty read:** reading uncommitted changes from another transaction.
- **Non-repeatable read:** reading the same row twice and seeing different values because another transaction committed.
- **Phantom read:** executing the same query condition twice and getting a different set of rows because another transaction inserted/deleted matching rows.
- **Lost update:** two writes based on stale data overwrite one change; occurrence and handling depend on statements, locks, and isolation.

Isolation level names do not guarantee identical implementations across all databases. Some DBMSs use MVCC, others use different locking schemes; `READ_COMMITTED` on two engines may have different operational traits. Read your database documentation and test critical concurrent flows.

### 7.1. Choosing Isolation Based on Business Rules

Do not raise every transaction to `SERIALIZABLE` just to "be safer." High isolation can introduce contention or serialization failures. Instead:

- Use database constraints to protect simple rules like uniqueness.
- Use optimistic locking when conflicts are infrequent and clients can retry.
- Use pessimistic locking when operations on a specific resource must be serialized.
- Choose isolation appropriate for queries needing a consistent snapshot.
- Redesign operations into atomic statements where possible.

For example, reserving a seat must ensure only one person can claim it. A conditional update statement or unique constraint often protects better than reading status and updating without locks.

## 8. Rollback: When Is a Transaction Cancelled?

When errors occur, the application must decide whether changes should roll back. Under Spring transaction management's common default, `RuntimeException` and `Error` trigger rollback; checked exceptions usually do not roll back automatically unless configured otherwise.

For example:

~~~java
@Transactional
public void register(RegisterCommand command) throws DuplicateEmailException {
    userRepository.save(User.create(command.email()));

    if (command.requiresExternalCheck()) {
        throw new DuplicateEmailException();
    }
}
~~~

If `DuplicateEmailException` is a checked exception, the transaction may not roll back by default. You can declare it explicitly:

~~~java
@Transactional(rollbackFor = DuplicateEmailException.class)
public void register(RegisterCommand command)
        throws DuplicateEmailException {
    // ...
}
~~~

Alternatively, design business exceptions aligned with the application's rollback policy. Do not turn every exception into a `RuntimeException` solely to force rollback; categorize errors and specify clearly which failures prevent the transaction from continuing.

### 8.1. Catching Exceptions and Continuing Can Cause Unintended Commits

If a transactional method catches an exception internally and does not rethrow it, the transaction may complete normally and commit, depending on whether the transaction was already marked rollback-only.

~~~java
@Transactional
public void process() {
    try {
        repository.updateA();
        repository.updateB();
    } catch (DataAccessException exception) {
        log.warn("Update failed", exception);
        // Continuing normally may allow the transaction to commit if not marked rollback-only
    }
}
~~~

Do not swallow errors and return success. If execution cannot proceed, throw an appropriate exception or explicitly mark rollback via transaction APIs. If partial processing is acceptable, design each unit as a separate use case/transaction with clear semantics.

### 8.2. Errors Surfacing at Flush or Commit Time

With an ORM, some failures do not appear at the `save` call. SQL may only be sent during flush or commit. For example, a unique constraint violation may only be detected when the database executes the statement. Therefore, reaching the end of a service method without an exception does not always mean the transaction committed successfully; the transaction interceptor still has to complete commit.

## 9. Persistence Context and Transaction Boundaries

With JPA/Hibernate, the persistence context tracks managed entities. Within a transaction, changes to entities can be written to the database upon flush. Transaction boundaries affect:

- When entities are loaded and become managed.
- When changes are flushed.
- When lazy relationships remain accessible.
- When locks are held.
- When constraint violations are detected.
- When data is committed and visible to other transactions.

Do not rely on Views accessing lazy relationships after the transaction has closed. Query and prepare needed data inside the use case, then map it to a DTO/ViewModel before returning the response.

### 9.1. Flush Is Not Commit

Flushing synchronizes persistence context changes to the database within the current transaction. Changes are not yet finalized until commit. If the transaction rolls back after flush, those changes can still be undone.

Do not call `flush` mechanically after every operation. Flushing early can surface constraint errors before subsequent steps, but can also emit extra SQL and hurt performance.

### 9.2. Open Session in View Does Not Replace Transaction Boundaries

Some applications enable Open Session in View so the persistence context stays open during View rendering. While this allows lazy loading during template rendering, it does not mean write transactions should span the whole response, nor should the View drive database queries.

A cleaner design loads needed data in the application service/query service, creates a DTO for the View, and closes the transaction at the use case boundary.

## 10. External Side Effects Do Not Automatically Roll Back with the Database

A database transaction cannot automatically undo an email already sent, an HTTP request sent to another service, a file written to object storage, or a message already accepted by a broker. This is crucial whenever a use case both mutates data and interacts with external systems.

Unsafe example:

~~~java
@Transactional
public void approve(UUID orderId) {
    Order order = orderRepository.findById(orderId).orElseThrow();
    order.approve();

    emailClient.sendApproval(order); // Sent immediately
    // Database commit subsequently fails
}
~~~

If the email is sent and the commit fails, the recipient receives an approval notice while the database still shows the order pending approval. Rolling back the database does not unsend the email.

Also avoid keeping a transaction and database connection open while waiting on a slow network service whenever possible. Waiting outside the database prolongs connection/lock hold times and risks resource exhaustion when dependencies slow down.

### 10.1. Triggering Side Effects After Commit

For simple side effects, handlers can be registered to run after the transaction commits. In Spring, `@TransactionalEventListener(phase = AFTER_COMMIT)` listens to events only after the transaction succeeds.

~~~java
public record OrderApprovedEvent(UUID orderId) {}

@Service
class ApproveOrderService {
    private final ApplicationEventPublisher events;

    @Transactional
    public void approve(UUID orderId) {
        // update order and save history
        events.publishEvent(new OrderApprovedEvent(orderId));
    }
}

@Component
class ApprovalNotificationListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderApprovedEvent event) {
        // send notification after transaction has committed
    }
}
~~~

This avoids sending notifications before commit. However, in-memory after-commit listeners do not guarantee durable delivery if the process crashes right after commit and before the listener finishes. For critical side effects, durable event persistence is needed.

### 10.2. Transactional Outbox

The Transactional Outbox writes business changes and an event record into the same database transaction. A worker later reads the outbox and dispatches messages or calls external services. Thus, committing data and recording the intent to emit an event are atomic within the same database.

~~~mermaid
flowchart TD
    A["Use case starts transaction"] --> B["Update order"]
    B --> C["Insert Outbox record"]
    C --> D["COMMIT in same transaction"]
    D --> E["Worker reads Outbox"]
    E --> F["Send message / call service"]
    F --> G["Mark as processed"]
~~~

The worker may retry if it does not receive an acknowledgment, so consumers must process idempotently or deduplicate by event ID. Outbox avoids losing events between database commit and message publishing, though it does not make message delivery strictly exactly-once in all scenarios.

### 10.3. Saga for Multi-System Workflows

If a use case spans multiple independent services or databases, a single local ACID transaction cannot cover all of them. A Saga breaks the workflow into local transactions, where each step can have a compensating action if a later step fails.

For example, placing an order might:
1. Create the order in pending state.
2. Reserve inventory.
3. Request payment.
4. Confirm the order.

If payment fails after inventory reservation, a compensating step can release inventory and mark the order failed. Compensation is a new business operation, not a physical rollback of an already committed transaction.

## 11. Transactions and Concurrent Updates

A proper transaction boundary alone does not resolve every conflict between requests. Two transactions can still read the same state and attempt updates. Choose an appropriate concurrency control strategy.

### 11.1. Optimistic Locking

Optimistic locking assumes conflicts are infrequent. The entity carries a version field; on update, the ORM verifies the current version. If another transaction updated first, the operation fails rather than silently overwriting.

~~~java
@Entity
class InventoryItem {
    @Id
    private UUID id;

    @Version
    private long version;

    private int availableQuantity;
}
~~~

When the version no longer matches, the application can return a conflict error and ask the client to reload or retry per policy. Never retry blindly if the operation has side effects or is not idempotent.

### 11.2. Pessimistic Locking

Pessimistic locking acquires database locks to prevent other transactions from modifying the resource while locked. It fits scenarios with high contention requiring serialized operations.

For instance, a repository may use lock mode `PESSIMISTIC_WRITE` when loading the record to update. Keep transactions short because locks block other requests. Keep multi-resource lock acquisition order consistent to reduce deadlocks.

### 11.3. Database Constraints as the Last Line of Defense

A check in Java such as "email does not exist yet" can be bypassed by two concurrent requests:

1. Request A checks that email does not exist.
2. Request B checks that email does not exist.
3. A inserts.
4. B inserts.

A database unique constraint enforces uniqueness even under concurrent requests. The application must catch constraint errors and translate them into appropriate responses. Pre-checks in the application service remain helpful for user experience, but do not replace constraints.

## 12. Transaction Duration and Performance

The longer a transaction runs, the longer the system can hold connections, locks, and snapshots. This increases pressure on connection pools, lowers concurrency, and raises deadlock or timeout risks.

Do:
- Load required data within the scope of the use case.
- Avoid slow network calls inside database transactions.
- Never wait for user input while a transaction is open.
- Avoid heavy file processing or long computations inside transactions if unnecessary.
- Use sensible batching when business rules permit.
- Measure transaction durations and slow queries via logs/metrics.
- Maintain a consistent lock acquisition order when transactions share lock sets.

Do not split a use case into multiple tiny transactions solely to reduce duration if doing so breaks required atomicity. If a long workflow cannot fit inside a short transaction, consider intermediate states and a Saga model rather than pretending separate commits form a single transaction.

## 13. Testing Transaction Boundaries

Tests must verify both success outcomes and rollback behaviors. A test checking only HTTP 200 does not prove the database persisted accurately or that related steps roll back together.

| Scope | What to Verify |
|---|---|
| Application service | Use case opens the right transaction and coordinates required steps |
| Repository/persistence | Changes commit, constraints are enforced, rollback reverts data |
| Rollback policy | Runtime and checked exceptions are handled per configuration |
| Propagation | `REQUIRED`/`REQUIRES_NEW`/`NESTED` behave as intended |
| Concurrency | Optimistic/pessimistic locks and unique constraints handle conflicts |
| External side effects | Emails/messages are not sent before commit; outbox can retry |
| MVC Controller | HTTP responses reflect use case results and categorized errors |

### 13.1. Testing Rollbacks

A useful scenario:
1. Invoke a use case that performs two data modifications.
2. Intentionally cause the second step to fail.
3. Finish the transaction and inspect the database.
4. Verify the first modification is also absent if both steps share a transaction.

In Spring Test, test methods often run inside a transaction that rolls back at the end. While convenient for data tests, it can hide a use case's real commit behavior. When testing transaction boundaries, manage the test transaction explicitly and use `TransactionTemplate` or inspect from an independent transaction after the use case completes.

### 13.2. Testing Side Effects

Use test doubles for email clients or message publishers to verify:
- No notification is emitted if the transaction rolls back.
- Events are emitted after commit when using after-commit listeners.
- Outbox records are saved in the same transaction as business data.
- Workers can reprocess the same event without creating unintended duplicate side effects.

### 13.3. Testing Concurrency

Start two transactions reading the same version and updating concurrently to verify optimistic locking. For unique constraints, run two competing requests creating the same unique key and verify only one succeeds.

Concurrency tests need synchronized starting points and assertions on final database state. Avoid arbitrary `sleep` calls because timing varies with machine speed and thread scheduling.

## 14. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Each repository opens an independent transaction for a multi-step use case | One part of business logic commits while another fails | Place transaction around the use case |
| Opening a transaction for the entire duration of user form filling | Holds connections/locks too long | Use separate requests and optimistic locking |
| Calling email or HTTP services before commit | Side effects occur even when database rolls back | Run after commit or use an outbox |
| Using `REQUIRES_NEW` in every sub-service | Creates unintended independent commits, consumes connections | Use `REQUIRED` unless there is a clear reason |
| Catching exceptions and returning success | Transaction may commit incomplete data | Throw appropriate errors or mark rollback |
| Confusing flush with commit | Misunderstanding when data is finalized | Distinguish flush from commit |
| Using `SERIALIZABLE` for every operation | Reduces concurrency and increases retries/timeouts | Choose isolation based on requirements |
| Checking existence only in Java without a `UNIQUE` constraint | Concurrent requests still create duplicate data | Enforce at the database level |
| Using self-invocation with `@Transactional` | Annotation may not be applied through proxy | Call via bean proxy or put boundary on outer method |
| Keeping transactions across async tasks | Other threads do not join the active imperative transaction | Create a separate use case/transaction or publish events after commit |

## 15. Workflow for Defining Transaction Boundaries

When designing a use case, answer these questions in order:

1. Which data modifications must succeed or fail together?
2. Which invariants or constraints must be protected?
3. From which adapters besides HTTP can this use case be invoked?
4. Which application service should own the transaction boundary?
5. Do all required repositories use the same transaction manager and data source?
6. Which propagation is needed when services call other services?
7. Is default isolation sufficient; are versions, locks, or constraints needed?
8. Which exceptions must trigger rollback; which can be handled to proceed?
9. Are there side effects outside the database that should run after commit or via an outbox?
10. Does the transaction hold connections or locks for too long?
11. Are rollback, commit, concurrency, and retries tested?

A simple use case might need only a single `@Transactional` annotation on the application service. A complex workflow might need an outbox or Saga. Do not add propagation modes, locks, or coordination layers without a concrete requirement.

## 16. Key Takeaways

Transaction boundaries define the unit of data work that must commit or roll back together. In MVC, the application service is usually the right place to set boundaries per use case; Controllers handle HTTP, Models protect rules, and repositories perform persistence.

Boundaries that are too narrow risk partial data; boundaries that are too wide prolong connection and lock hold times. ACID, propagation, isolation, and rollback policies must be understood in light of your actual transaction manager and database. Flush is not commit; self-invocation can bypass proxies; imperative transactions do not automatically propagate across asynchronous threads.

Emails, messages, and external HTTP calls do not roll back with the database. Handle them after commit or use a transactional outbox; for multi-system workflows, consider Sagas and compensating actions. Combine transactions with optimistic locking, pessimistic locking, or constraints when protecting concurrent updates.

A well-chosen transaction boundary mirrors a real business use case, keeps related changes consistent, and can be clearly tested under success, failure, and contention.
