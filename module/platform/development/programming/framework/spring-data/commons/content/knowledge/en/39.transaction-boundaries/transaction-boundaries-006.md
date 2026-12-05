# Streams, Callbacks, Auditing, and Resource Access Timing

## 1. Why Execution Timing Matters

A repository call can return before the application finishes reading all data, before the provider sends all changes down to the store, or before the transaction commits. Therefore, placing `@Transactional` near a `save()` call or a method returning `Stream<T>` is not enough to determine where resources remain usable and when data becomes durable.

In the Transaction Boundaries chapter of Spring Data Commons, four questions must be connected:

1. Which code actually triggers reading or writing data?
2. Who manages resources such as cursors, connections, sessions, or persistence contexts?
3. At which stage of that access path do callbacks and auditing run?
4. Has the transaction ended by the time the application continues processing the result or triggers side effects?

Spring Data Commons provides shared abstractions such as repositories, entity callbacks, and auditing metadata. Opening cursors, flushing, transaction support, and firing each callback are determined by the specific module and datastore. Transaction management belongs to Spring Framework and each module's integration; you cannot infer uniform transaction behavior solely from repositories extending the same interface.

## 2. Distinguishing Commonly Confused Milestones

| Milestone | Meaning | Not enough to conclude |
| --- | --- | --- |
| Calling a repository method | Begins an operation per the repository contract | All data has been loaded into memory |
| Receiving `Stream<T>` | Provides an object to iterate over results | All elements have been read and resources have been closed |
| Before-convert or before-save callback | Currently at a step in the module-supported mapping/write pipeline | Arbitrary extra queries can be run or commit has already occurred |
| `save()` returns | The save call returned a result per the module's semantics | The outermost transaction has committed |
| Flush in JPA | Synchronizes pending changes to the database | The transaction has committed and cannot roll back |
| Successful commit | The transaction manager completed commit for participating resources | Email, HTTP, or another datastore also succeeded |
| Closing the stream | Ends usage and releases stream resources per the implementation | The transaction has definitely committed |

Flush is a prominent concept in JPA. Do not apply JPA's persistence context and flush model directly to MongoDB, JDBC, Redis, or reactive modules.

You must also distinguish **Java object lifetime** from **storage resource lifetime**. An entity or stream object still being referenced does not mean the underlying session, cursor, or connection is still usable.

## 3. `Stream<T>`: Deferred Processing Can Extend Resource Lifetime

### 3.1. Building a Pipeline Is Not Reading All Data

With Java Streams, intermediate operations such as `filter()` and `map()` build a pipeline. Traversal occurs when a terminal operation such as `forEach()`, `count()`, or `collect()` runs; the extent of traversal also depends on the operation and the stream source's optimization capabilities.

When the data source comes from a repository, depending on the module, the stream may be backed by a cursor or data-access resources. Part of the work may happen immediately when calling the method, and the rest when reading elements. Therefore, never assume queries only start at the terminal operation or always finish before the repository returns.

```text
Open resource/transaction scope if needed
    -> call repository
    -> receive Stream
    -> attach filter/map
    -> terminal operation reads elements
    -> close Stream
    -> complete transaction at its owning boundary
```

Some modules do not support repository methods returning `Stream<T>`, or support them with different requirements for transactions and cursors. This capability must be confirmed for the module in use; declaring a Java method signature does not automatically create datastore support.

### 3.2. Terminal Operations Do Not Auto-Close the Stream

Do not expect `count()`, `findFirst()`, or `forEach()` to call `close()` on a resource-backed stream. In particular, short-circuiting operations such as `findFirst()` may read only part of the results while the resource still needs to be released.

Use `try-with-resources` to make ownership explicit:

```java
try (Stream<Customer> customers = repository.streamAllByActiveTrue()) {
    return customers
        .map(Customer::getEmail)
        .filter(Objects::nonNull)
        .count();
}
```

This snippet illustrates closing the resource; it does not establish a transaction on its own. If the module requires a transaction while iterating the stream, place this entire block inside an appropriate transaction boundary.

Streams are typically single-use. If you want to run another query afterward, call the repository again or design a different query; do not reuse a closed stream.

### 3.3. The Transaction Boundary Must Enclose Consumption

The following example is for a **Spring Data JPA** application with supported repository streaming. Imports and `Customer` mapping are omitted:

```java
interface CustomerRepository extends Repository<Customer, Long> {
    Stream<Customer> streamAllByActiveTrue();
}
```

```java
@Service
class CustomerScanService {

    private final CustomerRepository customers;

    CustomerScanService(CustomerRepository customers) {
        this.customers = customers;
    }

    @Transactional(readOnly = true)
    public long countActiveCustomersWithEmail() {
        try (Stream<Customer> stream = customers.streamAllByActiveTrue()) {
            return stream
                .map(Customer::getEmail)
                .filter(Objects::nonNull)
                .count();
        }
    }
}
```

Assume the method is called from another bean through a transaction proxy, the right transaction manager is selected, and the repository participates in that transaction. With default configuration and no outer transaction, the usual sequence is: open transaction, run method body, iterate and close stream, then complete the transaction.

If an outer transaction already exists and this method joins it, actual commit may occur after this method returns. If called internally within the same object under standard proxy mode, the annotation may not be applied as expected.

The counting example above illustrates lifecycle. When you only need to count records matching queryable conditions, a datastore count query is usually more appropriate than loading each entity into Java.

`readOnly = true` expresses intent and may be used by the transaction manager/provider for optimization. It is not a Java object immutability mechanism or a universal guarantee that every datastore blocks writes.

### 3.4. Pitfall of Returning a Stream from a Service

```java
@Transactional(readOnly = true)
public Stream<Customer> openActiveCustomers() {
    return customers.streamAllByActiveTrue();
}
```

In proxy-based imperative transaction management, the transaction opened by this method typically completes when the method returns. A caller consuming the stream afterward may encounter closed resources or an error requiring an active transaction. The risk remains even if the caller closes the stream after use.

The case where an outer transaction encloses both the call and iteration can behave differently. Thus, the core issue is an unclear ownership contract: who owns the transaction and who closes the stream?

More manageable designs:

- Consume the stream inside the service that owns the transaction and return the computed result.
- Return DTOs or a materialized page of data, while considering memory footprint and generated queries.
- For APIs that intentionally return a stream, clearly document and enforce both transaction responsibility and closing responsibility on the caller.

With `Page<T>` or `Slice<T>`, the page's query results are generally fetched upon return, but lazy properties on entities inside may still require a persistence context. Converting to DTOs inside the appropriate boundary avoids serializers accidentally accessing lazy data afterward; this still requires selecting the right fields and queries.

## 4. Do Not Implicitly Hand Off Transactional Resources to Another Thread

A repository stream should not be switched to `.parallel()` just for speed without evaluating thread safety and resource lifecycle. Connections, cursors, or persistence contexts are not implicitly safe for concurrent multi-thread use. In the common imperative model, the transaction context is bound to the executing thread and does not automatically propagate to an executor or new `CompletableFuture`.

```java
// Error-prone pattern if tasks require the caller's session/transaction.
try (Stream<Customer> stream = customers.streamAllByActiveTrue()) {
    stream.forEach(customer -> executor.submit(() -> process(customer)));
}
```

When the `try` block finishes, the stream may already close while tasks have not finished running. If `process()` accesses lazy relationships or uses entities attached to the original persistence context, the required resources may no longer be valid.

If parallel processing is needed, read independent IDs or DTOs in batches, then let each task open its own access scope through an appropriate service. Bound the number of tasks according to connection pool and datastore capacity; spawning more threads does not infinitely scale datastore throughput.

Streaming reads also do not automatically guarantee flat memory usage. In JPA, the persistence context may retain read entities. When processing large datasets, consider fetch size, persistence context management, batching, or keyset pagination depending on the provider and requirements. Do not call clear/detach arbitrarily if pending changes remain or objects still need to be managed.

## 5. Entity Callbacks: A Save-Pipeline Milestone, Not a Commit Milestone

### 5.1. Callbacks Depend on the Module and Operation Path

Spring Data provides an entity callback mechanism to participate in stages such as conversion, saving, or loading in integrating modules. Supported interface names, signatures, and timing must be checked per specific module.

The example below is specific to **Spring Data MongoDB**, using `BeforeConvertCallback` in package `org.springframework.data.mongodb.core.mapping.event`:

```java
@Component
class CustomerCodeNormalizer implements BeforeConvertCallback<Customer> {

    @Override
    public Customer onBeforeConvert(Customer customer, String collection) {
        if (customer.getCode() != null) {
            customer.setCode(customer.getCode().trim());
        }
        return customer;
    }
}
```

The example assumes `Customer` is a mutable object with appropriate getters/setters. The callback normalizes the code before converting the object into storage form. It does not create a unique index, does not verify user permissions, and does not prove the transaction has committed.

For immutable objects, the callback may need to return a replacement object per the interface contract. Do not compute a new copy and ignore the return value that the write path needs to use.

Spring Data JPA has JPA lifecycle and auditing listener integration; do not attach a MongoDB callback interface to a JPA entity expecting it to be invoked similarly.

### 5.2. `BeforeSave` and `AfterSave` Must Be Understood Within the Operation Scope

An after-save callback, if supported by the module, marks a point after the save step in that processing path. If still inside an outer transaction, an operation after the callback can still fail and cause the transaction to roll back.

```text
Start outer transaction
    -> repository executes write path
    -> after-save callback runs
    -> subsequent business processing fails
    -> transaction rolls back per applicable rules
```

Therefore, sending an email or making an HTTP call from an after-save callback can notify an external system about a change that ultimately never commits. Those side effects typically do not participate in the datastore transaction.

Direct update commands, bulk updates, or operations below the repository layer may bypass the same callback and lifecycle chain. For example, a bulk update in JPA does not behave like loading each entity and modifying each object. Do not place a critical invariant inside a callback and assume every write path obeys it without verification.

### 5.3. Avoid Making Callbacks Heavily Dependent on Resource Access

A callback calling additional repositories can cause:

- Many extra queries during iteration or batch writes.
- Infinite loops if the callback re-saves the same entity type being processed.
- Flushes or queries occurring at hard-to-predict times, depending on the provider.
- Connection, lock, or transaction contention when opening extra work.
- Behavioral differences between transactional and non-transactional executions.

Callbacks are well suited for small, well-scoped object mutations, such as normalizing a field or setting already-available metadata. If complex business queries are needed, orchestrate them in the service so resource boundaries and ordering are explicit.

When multiple callbacks modify the same field, establish order via the ordering mechanism supported by the module. Do not rely on arbitrary bean initialization order. Auditing can also participate in callbacks or lifecycle hooks, so custom edits to audit fields must follow a consistent policy.

## 6. Auditing Records Lifecycle Points, Not Proof of Commit

### 6.1. Meaning of the Metadata

Common Spring Data auditing annotations include:

```java
class Customer {

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant lastModifiedAt;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String lastModifiedBy;

    // Business fields and datastore-dependent mapping.
}
```

This illustrates metadata, not a standalone runnable entity. Auditing must be enabled and mapping/listeners/callbacks configured as appropriate for the module. Adding annotations alone does not ensure values are populated automatically.

| Metadata | Question it addresses | What must not be inferred |
| --- | --- | --- |
| `@CreatedDate` | When was the object recorded as newly created? | That this is the exact database commit timestamp |
| `@LastModifiedDate` | When was the modification recorded in the lifecycle? | That every direct change outside the auditing path is tracked |
| `@CreatedBy` | Who did auditing identify as the creating actor? | That the actor was thoroughly checked for business authorization |
| `@LastModifiedBy` | Who did auditing identify as the modifying actor? | That an immutable history of every data version exists |

Determining whether an entity is new affects the create/modify branch and which fields are populated. Auditing configuration can also affect whether modification metadata is populated upon creation. Pre-assigned IDs, version fields, or `Persistable.isNew()` must be understood according to the actual module and configuration.

Current entity auditing typically retains only the latest metadata. It does not automatically replace an event log, history table, or full audit trail system.

### 6.2. Obtaining the Actor from an Appropriate Context

An `AuditorAware<String>` can supply the current actor's identifier. The example below uses an application abstraction to avoid tying the lesson to a specific authentication library:

```java
interface CurrentActor {
    Optional<String> id();
}
```

```java
@Bean
AuditorAware<String> auditorAware(CurrentActor currentActor) {
    return currentActor::id;
}
```

The `String` type must match the `@CreatedBy` and `@LastModifiedBy` fields. When there is no logged-in user, the application must decide whether to provide a technical actor for batch jobs or allow a missing auditor. Do not assign an arbitrary user account just to fill the field.

Using a stable identifier already present in context is usually easier to control than loading an entire user entity from a repository on every auditing run. Extra queries inside auditing can introduce overhead, lifecycle dependencies, or unpredictable interactions with the ongoing save path.

`AuditorAware` provides actor information, not authorization. Services must still check business permissions before writing data.

### 6.3. Audit Time and Transaction Outcome Can Differ

A transaction may unfold as follows:

```text
T1: application logic modifies object
T2: lifecycle/auditing assigns timestamp or actor
T3: provider performs write/flush per its mechanism
T4: another operation fails
T5: rollback if required by transaction rules
```

Exact timing and ordering between callbacks and writes depend on the module; the diagram only highlights that auditing can happen before the transaction's final outcome.

After a rollback, a Java object still held by the application may retain the assigned timestamp or auditor. Rolling back data in the store does not automatically revert every in-memory field to its prior value. Do not use an audit field having a value to conclude that saving succeeded.

In JPA, SQL may be deferred until flush. `save()` returning does not mean update callbacks, database constraint checks, and commit have all completed. If the provider supports explicit flushing, flushing surfaces certain write errors earlier, but still does not replace commit.

## 7. Domain Events and After-Commit Events Have a Different Scope from Callbacks

Entity callbacks, lifecycle events, aggregate domain events, and transactional event listeners are distinct mechanisms. They can appear in the same processing flow but do not share the same timing guarantee.

An aggregate publishing events via `@DomainEvents` does not automatically make a listener an after-commit listener. If handling must run only after a successful commit, use a mechanism tied to the active transaction manager.

Example in an imperative application using an appropriate transaction manager:

```java
@Component
class CustomerRegisteredListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(CustomerRegistered event) {
        // Use the snapshot data in the event for post-commit processing.
    }
}
```

The example assumes the event is published within a Spring transaction that the listener can bind to via a supported mechanism. With default configuration, when no suitable transaction is active, such a listener is not invoked; behavior can change if `fallbackExecution` is enabled.

Events should carry captured IDs and required values rather than carrying entities and expecting lazy relationship access after commit. Transactional resources at this stage should not be used as if a write transaction were still open. If new data must be written after commit, define a clear new transaction boundary in another service; for example `REQUIRES_NEW` when appropriate for the transaction manager and actual requirements.

`AFTER_COMMIT` also does not guarantee durable event delivery on its own. The process can crash after commit but before an email or message is sent. If notifications must be reliably replayed and tracked, consider a transactional outbox: write business changes and an outbox record in a transaction capable of covering both, then use a separate process to send and retry. Consumers still need to handle potential duplicate deliveries.

## 8. Reactive: Lifecycle Tied to Subscription and Reactor Context

Do not equate Java's `Stream<T>` with `Flux<T>` or `Mono<T>`. With reactive repositories, work is typically described via publishers and executed upon subscription; the transaction boundary must enclose the executing pipeline using an appropriate reactive transaction manager.

Key points to watch:

- Returning a publisher from a reactive transactional method can be a valid design; the transaction-completion model differs from an imperative method returning `Stream`.
- Do not call `subscribe()` manually inside a service merely to trigger one branch of work while returning another publisher. That branch can detach from the intended lifecycle and transaction context.
- Do not use `block()` as a default way to force a reactive repository into synchronous callbacks. It can break the execution model and cause issues on threads that forbid blocking.
- Use reactive callbacks and `ReactiveAuditorAware` if the module supports them and the active access path requires them. Actor information generally needs to flow through the Reactor context or an appropriate integration mechanism, rather than relying solely on thread-locals.
- Completion, error, or cancellation of a subscription must be considered when evaluating rollback and resource cleanup. Details depend on operators, transaction managers, and drivers.

A subscription completing does not mean asynchronous tasks detached from the pipeline have also finished. Work that needs to share the same lifecycle should be composed with appropriate operators so outcomes and errors remain observable.

## 9. Common Anti-Patterns and Design Fixes

| Error-prone pattern | Root cause | Design direction |
| --- | --- | --- |
| Transactional service returns a stream for controller iteration | Iteration occurs after the service's transaction boundary | Consume in the service or establish an explicit caller ownership contract |
| Calling `findFirst()` and discarding the stream | Short-circuiting does not auto-close resources | Use `try-with-resources` |
| Using `.parallel()` on a datastore-backed stream | Resources and context are not implicitly thread-safe | Separate independent data, bound concurrency, and scope each task's transaction |
| Sending email inside an after-save callback | Finishing a save step does not mean commit | Handle after commit; use an outbox when durable replay is needed |
| Seeing an audit field populated and reporting save success | Auditing can run before a write error or rollback | Rely on the transaction boundary outcome and error propagation |
| Bulk update expecting full per-entity callbacks/auditing | Write path may bypass the corresponding lifecycle | Manage metadata explicitly in the statement or pick the appropriate write path |
| After-commit listener accessing a lazy entity | Entity depends on resources whose scope has ended | Capture needed payload or re-read in a separate transaction |
| Multiple repositories on different stores with only one manager | Manager does not automatically cover every resource | Identify each scope; design coordination or compensation when needed |

## 10. Analyzing a Complete Business Flow

Suppose the application needs to activate a customer and send a notification:

1. The service is invoked through an appropriate transaction proxy.
2. The repository reads the customer inside that transaction.
3. The service checks permissions and business conditions.
4. The entity is modified; the save/lifecycle path updates audit metadata per configuration.
5. If durable notification delivery is needed, the service writes an outbox record in the same supported transaction.
6. The provider sends changes to the datastore via its mechanism; errors can appear during write, flush, or commit.
7. Only when commit succeeds are business changes considered complete within the participating store's scope.
8. An outbox processor reads the notification, sends it externally, and records the result in its own transaction scope.

If step 6 fails and rollback is applied, both the customer change and outbox record must roll back together when they truly sit in one transaction covering both. If they live in two datastores that the transaction manager does not coordinate together, this guarantee no longer holds automatically.

To read a large number of customers for a separate reconciliation task, the service can use streaming or batching. Avoid keeping a stream and read transaction open while waiting on individual emails or HTTP responses unless there is an explicit operational need and clear limits.

## 11. How to Identify Boundaries in Design

When reading repository code, mark the milestones rather than looking only at annotations:

1. **Entry point:** does the call pass through the expected proxy or transaction operator?
2. **Ownership:** who opens and completes the transaction; who closes the stream/cursor?
3. **Consumption:** is data read inside the method, inside a serializer, on another thread, or upon subscription?
4. **Write path:** does the operation go through the mapping, callbacks, and auditing the design relies on?
5. **Final outcome:** can errors surface when calling the repository, while iterating, at flush, or at commit?
6. **Side effects:** are emails, messages, or HTTP calls coordinated properly, or happening before transaction outcome?

Useful scenarios to verify a design include full stream iteration, early termination, mid-iteration errors, rollback after a callback, lazy data access outside the service, and batch operations bypassing standard auditing. For reactive code, add error and subscription cancellation scenarios.

This is verification guidance for practitioners, not an assumption that every module yields identical results. Expected outcomes must derive from the chosen transaction manager, provider, driver, and API.

## 12. Self-Analysis Exercise

Consider the following method in an imperative service:

```java
@Transactional(readOnly = true)
public Stream<Customer> customersForReport() {
    return customers.streamAllByActiveTrue();
}
```

The controller receives the stream, iterates it to export a report, and passes each entity to an executor to enrich related data. Meanwhile, an after-save callback in another task sends an email and treats the `lastModifiedAt` field as proof that the operation completed.

Identify:

- Which transaction encloses report iteration and who closes the stream.
- Which resources the executor tasks might access after the service returns.
- Why the after-save callback and auditing timestamp do not prove commit.
- How to switch to DTOs/batching or consume inside the service to clarify lifecycle.
- When an after-commit listener suffices and when a retryable outbox is required.

A solid answer must describe both the success path and the failure path. Adding annotations without specifying execution timing and resource ownership does not solve the problem.

## 13. Key Points to Remember

A `Stream` can hold resources until closed, so its consumption scope must match the datastore access scope. Callbacks and auditing belong to stages in the processing pipeline and do not by themselves represent commit. Flush, when present in JPA, still differs from commit.

Safe repository design starts by identifying the actual module, transaction owner, when data is consumed, and where side effects occur. Spring Data's shared abstractions help structure code, while resource and transaction guarantees must always be verified against each datastore's capabilities.
