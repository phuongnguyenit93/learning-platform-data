# Optimistic Locking, Retries, and Store-Specific Idempotency Requirements

## 1. Three Mechanisms Solving Three Different Problems

A service receives a request to reserve the last remaining spot in a course. Both requests read the remaining spots as 1, and both write the result as 0. If both report success, the application has sold two spots even though the final data still looks valid.

Optimistic locking detects that data has changed since it was read. Retries allow re-executing an attempt when that type of error is recoverable. Idempotency ensures a retried logical request does not produce duplicate business effects. The three mechanisms must work together, not substitute for one another.

| Mechanism | Main question | Does not guarantee on its own |
| --- | --- | --- |
| Optimistic locking | Is the record still at the version I read? | That the same request is processed only once |
| Retry | Can the work be re-executed after a transient error? | That the previous attempt definitely did not commit |
| Idempotency | Does resending the same request create extra business effects? | That two different requests do not contend over the same data |

In Spring Data Commons, repositories, CRUD, and metadata provide a shared way to organize data access. The semantics of versioning, transactions, conditional writes, and error reporting still depend on the specific Spring Data module and datastore. Never infer that an annotation or a `save()` method carries the same guarantees across every store.

## 2. How Does Version-Based Optimistic Locking Work?

### 2.1. From Read to Conditional Write

Suppose an inventory record has the state:

```text
id = 42
available = 1
version = 7
```

Two processes both read version 7. On write, the condition is not just matching the ID, but also matching the version that was read:

```sql
-- Illustrating compare-and-set for a relational database.
UPDATE stock
SET available = :new_available,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
```

A contention flow can unfold as follows:

```text
A reads: available=1, version=7
B reads: available=1, version=7
A writes with condition version=7 -> succeeds, version becomes 8
B writes with condition version=7 -> no longer matches
```

In a write path supporting optimistic locking, the mismatch is interpreted as a conflict, typically via an exception in the `OptimisticLockingFailureException` hierarchy after appropriate exception translation by the integration layer.

The SQL only illustrates the mechanism. Column names, how versions are updated, and how errors are detected are determined by the provider or module. Do not write similar SQL manually and assume it automatically produces the repository's exact exception.

### 2.2. Conflicts Protect Data; They Do Not Make Business Decisions for the Application

When B encounters a conflict, the application must re-read the new state. If no spots remain, the valid business outcome is rejecting the registration, not forcing the write at all costs.

For profile details edited on a screen, automatic retries can even be inappropriate. A user editing from stale data needs to know another change occurred in order to decide how to merge. Silently re-reading and overwriting with the entire payload from an old form can clobber the newer change that optimistic locking just detected.

Therefore, distinguish:

- **Recomputable commands:** reserve a spot if still available, add an amount to a counter, transition state while a condition still holds.
- **Updates based on a user's snapshot:** replace content with values from a previously opened form; usually must return a conflict or use an explicit merge policy.

## 3. Versions Must Be Mapped and Managed Per Module

### 3.1. Spring Data JPA-Specific Example

In modern JPA using Jakarta Persistence, the version field uses `jakarta.persistence.Version`:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
class Stock {

    @Id
    private Long id;

    @Version
    private Long version;

    private int available;

    protected Stock() {
    }

    void decrease(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }
        if (available < quantity) {
            throw new IllegalStateException("Insufficient inventory");
        }
        available -= quantity;
    }

    int getAvailable() {
        return available;
    }
}
```

```java
interface StockRepository extends CrudRepository<Stock, Long> {
}
```

These snippets omit repository imports and application configuration. The JPA provider manages the version for the mapped entity. Do not manually increment version inside `decrease()` to mimic the provider's job.

In JPA's update path, a conflict may only surface at flush or commit time. Thus, a `save()` call returning does not prove the attempt succeeded. The error-catching scope for retries must include transaction completion.

### 3.2. Comparing Common Stores

| Module or access style | Mechanism to understand | Impact on retry design |
| --- | --- | --- |
| Spring Data JPA | Version managed by JPA provider via JPA annotation; checks can happen at flush/commit | Discard failed attempt; use a fresh persistence context and transaction for the next attempt |
| Spring Data MongoDB | Write paths supporting `org.springframework.data.annotation.Version` include version in the write condition | Verify the specific operation checks version and use an acknowledged write concern |
| Spring Data JDBC | Version on aggregate root is supported in the corresponding aggregate write path | Re-read aggregate and recompute command; do not assume custom SQL checks version |
| Spring Data R2DBC | Version supported in corresponding entity update path; results and errors flow through publishers | Retry must re-subscribe to an attempt with a fresh read and proper reactive transaction boundary |
| Key-value access like Redis | Do not infer repository optimistic locking solely from a shared annotation; may need store-specific conditional primitives | If using WATCH/MULTI/EXEC or equivalent, understand abort conditions, connection scope, and re-execution |

This table does not mean every version, API, or operation type in a module behaves identically. Before choosing a strategy, identify the exact write path: standard repository, template, custom query, bulk operation, or direct driver.

Key points to watch:

- With MongoDB, unacknowledged writes can prevent optimistic locking errors from being reliably observed. An acknowledged write concern and guarantees matching system requirements are needed.
- With MongoDB, single-document operation atomicity does not automatically cover multiple documents or a separate idempotency collection.
- With JPA, bulk updates or direct SQL can bypass per-entity versioning and lifecycle hooks if the statement does not handle them explicitly.
- With JDBC/R2DBC, custom statements also need a version condition and affected-row-count check if the design relies on compare-and-set.
- Initial version values and new-entity detection depend on the module, field type, and mapping. Do not assign an arbitrary initial value expecting it to work uniformly across all stores.

The object returned by `save()` must also be used properly. Some save paths may return a different instance or an instance with updated metadata; do not assume the input reference always reflects the latest version.

## 4. Scoped Retries: Re-Executing a Unit of Work

### 4.1. Why Simply Calling `save()` Again Is Usually Wrong

The following pattern keeps stale read data:

```text
read Stock version 7
subtract 1 on that object
save fails because current version is 8
call save again on that same version-7 object
```

Calling save again does not make a fresh business decision. It can keep failing or, if the author manually patches the version, overwrite the new state with data computed from an old snapshot.

A proper attempt typically includes:

1. Starting a new transaction if the unit of work needs a transaction.
2. Reading current state from a source with appropriate consistency.
3. Re-checking business conditions.
4. Computing changes from the newly read state.
5. Writing and completing the transaction.
6. Upon a retryable conflict, discarding that attempt and restarting from the beginning.

With an atomic write path on a single document, you do not necessarily have to open a multi-document transaction just to have optimistic locking. However, you still must re-read or recompute the command properly when the conditional write fails.

### 4.2. The Retry Loop Should Sit Outside the Transaction Boundary

```text
Retry orchestration
    -> attempt 1: begin -> read -> validate -> write -> commit/rollback
    -> if error is retryable: wait per policy
    -> attempt 2: begin -> fresh read -> re-validate -> write -> commit/rollback
```

If the retry loop sits inside the same failed transaction, that transaction may already be marked rollback-only or the persistence context may no longer be fit to continue. Catching an exception and continuing to write does not turn it into a new transaction.

If combining retry annotations with `@Transactional`, understand interceptor ordering, proxy invocation, and propagation. Two annotations placed next to each other do not by themselves prove each attempt gets a new transaction.

### 4.3. Imperative Example with `TransactionTemplate`

The example below is for an **independent business unit using JPA**. The retry loop sits outside `TransactionTemplate.execute()`, so it can also catch conflicts surfacing at commit time. Imports are omitted; the passed transaction manager must match the repository.

```java
@Service
class StockAdjustmentService {

    private final StockRepository stocks;
    private final TransactionTemplate transactions;

    StockAdjustmentService(
            StockRepository stocks,
            PlatformTransactionManager transactionManager) {
        this.stocks = stocks;
        this.transactions = new TransactionTemplate(transactionManager);
        this.transactions.setPropagationBehavior(
            TransactionDefinition.PROPAGATION_REQUIRES_NEW
        );
    }

    public int decreaseAvailable(Long stockId, int quantity) {
        int maxAttempts = 3;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                Integer remaining = transactions.execute(status -> {
                    Stock stock = stocks.findById(stockId)
                        .orElseThrow(() ->
                            new IllegalArgumentException("Inventory not found"));

                    stock.decrease(quantity);
                    Stock saved = stocks.save(stock);
                    return saved.getAvailable();
                });

                return Objects.requireNonNull(remaining);
            } catch (OptimisticLockingFailureException conflict) {
                if (attempt == maxAttempts) {
                    throw conflict;
                }
            }
        }

        throw new IllegalStateException("Should not reach this branch");
    }
}
```

`REQUIRES_NEW` here ensures each attempt is an independent transaction. It also means an outer transaction, if present, is suspended and the attempt's result can commit before the outer transaction. Do not use this pattern to accidentally split inventory decrement out of a larger transaction that needs to be atomic with other changes. When a multi-step operation must succeed together, the entire unit must reside inside the retried scope.

The example limits attempts to three and catches only optimistic locking conflicts. It does not yet add backoff, observability, or idempotency for external requests. A fresh call after a previous call succeeded will still decrement inventory again; that must be solved separately in API design.

## 5. Classify Errors Before Deciding to Retry

| Scenario | Safe to auto-retry? | Required conditions |
| --- | --- | --- |
| Version conflict, attempt already rolled back | Usually yes for recomputable commands | Re-read data and re-check business rules |
| Insufficient stock after re-reading | Usually no | Return appropriate business outcome |
| Invalid input data | Should not | Fix request before resubmitting |
| Deadlock or serialization failure confirmed by store to have aborted transaction | Possibly, per specific error classification | New transaction, bounded attempts, and re-running the whole unit of work |
| Timeout or connection loss at commit | Must not blindly re-run by default | Outcome may be unknown; look up via operation ID or idempotency key |
| Conflict when editing a form from a stale snapshot | Should not auto-retry by overwriting | Let the user reload/merge per policy |
| Mapping error, bad schema, or missing permissions | Usually no | Fix configuration or data root cause |

Retrying all `Exception` types increases load and masks permanent errors. Duplicate-key errors also do not always mean the same thing: they could indicate a retried request by idempotency key or a violation of another business key. Classify the exact constraint and failing operation properly.

In particular, **not receiving a response** differs from **no business effect having occurred**. When the server committed and lost the connection before sending the response, the client only sees a network error. Safe retries require a way to recognize that the same request has already been executed.

## 6. Bounded Retry Policies

A policy should specify:

- Which specific error types are retryable.
- Maximum attempts, clearly distinguishing the initial attempt and retry count.
- Total time budget, deadlines, and how to stop when the request is canceled.
- Backoff with jitter so contending processes do not retry in lockstep.
- Transaction scope and data that must be re-read.
- How conflict rate, attempt counts, and final outcomes are observed.

Do not hold a transaction or connection open while sleeping during backoff. Complete the rollback and release the previous attempt's scope before waiting.

When a record becomes a hot contention point, increasing retry counts can worsen the situation. Consider changing aggregate modeling, using conditional atomic updates, reducing contention, or picking locking/isolation mechanisms appropriate for the datastore.

If failures keep occurring because reads hit a lagging replica, retrying immediately against the same stale source can keep causing conflicts. The read strategy for new attempts must match consistency requirements and the store's read/write mechanics.

## 7. Idempotency: Identifying the Same Logical Request

### 7.1. A Version Is Not an Idempotency Key

Suppose a client sends `reserve(42, 1)`. The server processes it successfully, but the response is lost. The client retries and the server reads the new version. The second command can pass optimistic locking cleanly and decrement another spot.

A version identifies the state of data. An idempotency key identifies a business request. These two identifiers serve different purposes.

For a reservation API, the client might send:

```http
POST /reservations
Idempotency-Key: reserve-request-8f2c
Content-Type: application/json

{
  "courseId": 42,
  "quantity": 1
}
```

The key value is illustrative. The server must scope the key clearly, such as by tenant, operation type, and authenticated client. A colliding key between two tenants must never leak or return another tenant's result.

If the same key arrives with a different payload, do not silently return the old result. Reject it per the API contract. You can store a normalized payload fingerprint covering relevant business fields; hashing raw JSON strings can differ merely due to field ordering or whitespace.

### 7.2. Storing the Result and Business Changes in the Same Atomic Scope

With a relational database supporting suitable transactions, a design can use a request record containing:

| Field | Role |
| --- | --- |
| `tenant_id`, `operation`, `request_key` | Identifies the request with an appropriate unique constraint |
| `payload_fingerprint` | Detects key reuse with different content |
| `result_reference` or stored response | Returns the outcome of a previously successful execution |
| Creation/completion timestamps | Tracking and lifecycle management |

General flow for one attempt:

```text
Begin transaction
    -> claim key processing via uniqueness-protected operation
    -> re-read business data
    -> check conditions and apply changes
    -> save result linked to the key
    -> save outbox if there are notifications to deliver reliably
Commit
```

If optimistic locking rolls back the transaction, the key record in the same transaction also rolls back. A new attempt can re-run the entire unit of work. If commit succeeds but the response is lost, a subsequent call finds the saved result and returns it without repeating the business effect.

Two requests with the same key can contend on the unique constraint. While one request is in progress, the other may need to wait or receive an in-progress status per contract. Never see no committed record yet and conclude the first request has not started.

After a duplicate-key error, some databases or transaction mechanisms do not allow continuing to use that transaction. Reading the existing result should occur after completing rollback, in an appropriate scope, rather than catching the error and immediately continuing to query inside the same transaction by default.

The model above describes storing successful outcomes. Policies for storing business errors, key retention periods, and handling expired keys must be decided separately. If keys are purged too early, a late retry may be executed again.

### 7.3. Do Not Assume Idempotency Logs Are Automatically Atomic with Business Data

If you store keys in Redis while reserving spots in another database, the two operations do not automatically form a shared transaction. Two failure modes can occur:

- Key saved without applying the business change, blocking the request even though work never completed.
- Business change applied without saving the result, causing a retried request to repeat the effect.

State transitions, leases, recovery, and reconciliation must be designed if choosing a separate coordination mechanism. An `IN_PROGRESS` record committed before the work also needs cleanup/timeout rules if the process dies; it is not equivalent to placing all changes inside one transaction.

In MongoDB, if deduplication info and business data can reside in the same document and be modified by one atomic operation, the design can leverage that scope. If they span multiple documents/collections, evaluate actual transaction or coordination support provided by the deployment.

## 8. Do Not Put External Side Effects Unconditionally Inside a Retry Loop

A flawed design example:

```text
attempt:
    read stock
    send confirmation email
    save changes
    commit hits optimistic conflict
retry:
    send email again
```

The datastore transaction does not automatically recall an already-sent email, HTTP request, or message. Moving the send immediately after `save()` is also not enough, because commit can happen afterward.

If reliable notification delivery is needed, write an outbox record alongside the business change in a transaction capable of covering both. A worker reads the outbox, sends notifications, and retries via its own mechanism. A worker can send duplicates if it crashes after sending but before marking sent, so the receiver or sender still needs an identifier and deduplication policy.

If a payment gateway or external service supports idempotency keys, pass a stable identifier for the same logical task across retries. Do not generate a new key on every retry, because the external system will treat them as different operations.

Never promise system-wide exactly-once processing solely from a retry loop or a local unique key. Explicitly document the guarantee scope: one datastore, one aggregate, one API, or the full integration chain.

## 9. Reactive Retries Must Enclose a Fresh Attempt's Pipeline

With Spring Data R2DBC or other reactive paths, retrying means re-subscribing to a publisher. The re-subscribed publisher must genuinely perform a fresh read, recompute, and have an appropriate transaction boundary.

Structural example, omitting the implementation of `reserveOnce()`:

```java
return Mono.defer(() ->
        transactionalOperator.transactional(reserveOnce(command))
    )
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(50))
            .filter(OptimisticLockingFailureException.class::isInstance)
    );
```

This assumes `reserveOnce(command)` constructs the entire read, check, and write flow; the operator uses the right reactive transaction manager; and there is no outer transaction causing attempts to accidentally join the same failed scope. Two retries here correspond to at most three execution subscriptions, including the first attempt.

`Mono.defer` constructs the work per subscription. It does not make data safe if `reserveOnce()` still uses an entity already read and mutated outside. Avoid reusing mutable state or publishers that cached stale read results across attempts.

Do not manually call `subscribe()` inside `reserveOnce()` to run a detached portion of work. Doing so can cause the outer pipeline's transaction, errors, and retries to no longer cover the detached work. External side effects in the pipeline also require idempotency policies just like in the imperative model.

## 10. Limits of Optimistic Locking for Business Invariants

### 10.1. Versions Usually Protect the Written Unit

Two transactions updating two different records can both pass version checks yet together violate an aggregate condition across multiple records. For example, each transaction reads the total spots across several groups and increments a different group, pushing the total past a shared limit.

This is not merely a lost update on a single row. You may need:

- An aggregate model or shared coordinator record for the invariant.
- Datastore constraints where expressible.
- Conditional atomic updates or appropriate locking.
- Stronger isolation and corresponding error handling if supported by the store.

The choice of safeguard must be based on actual access patterns, not just adding a version field to every entity.

### 10.2. Uniqueness Needs Its Own Mechanism

A derived query like `existsByEmail()` followed by `save()` still has a race window between check and write. Two new entities do not share an existing version to conflict on. A properly scoped constraint or unique index is still required if duplicate emails must be prevented.

Query by example, projections, and repository read operations do not automatically turn a check-then-write sequence into an atomic operation. Pagination or sorting also does not create locks or a consistent snapshot across the entire dataset if the store does not provide that guarantee.

### 10.3. Direct Updates Must Uphold the Same Convention

A custom SQL statement can combine business conditions with version checking:

```sql
UPDATE stock
SET available = available - :quantity,
    version = version + 1
WHERE id = :id
  AND version = :expected_version
  AND available >= :quantity;
```

If zero rows are updated, the cause could be a nonexistent ID, a changed version, or insufficient stock. Classify outcomes per the business contract; do not assume every zero-row result is the same retryable error.

This direct write path must also handle audit fields and loaded entity state if a persistence context exists. Do not assume repository callbacks/auditing automatically run for custom SQL. When multiple write paths coexist, all must uphold the version convention and invariants the system relies on.

## 11. Analyzing a Reservation Scenario with Duplicate Requests

Suppose a course has one remaining spot and two **different** requests arrive: `R-A` and `R-B`.

1. Both attempts read the same version.
2. `R-A` writes and commits successfully, saving its own idempotency outcome.
3. `R-B` hits a conflict; that attempt rolls back.
4. `R-B` re-reads in a new attempt, sees no spots remain, and returns a sold-out outcome.
5. `R-A`'s client loses the response and retries with the same key.
6. The server returns `R-A`'s saved result without reserving another spot.

Optimistic locking protects against contention between two different requests. Idempotency protects when the same request is resent. Retries let `R-B` make a decision from fresh state, rather than forcing that decision to be success.

If the client resends `R-A` with a different quantity under the same key, the server must reject the payload mismatch. If the key retention window has expired, the API contract must make deduplication limits and old-transaction lookup clear.

## 12. Design Verification Questions

Before adopting a design, document expected outcomes for these scenarios:

| Scenario | What to observe |
| --- | --- |
| Two processes update the same version | Only the condition-matching operation succeeds; conflict is detected |
| Retry after conflict | Data is re-read, business rules are re-evaluated, previous transaction has ended |
| Error only surfaces at commit | Retry loop catches the error at the right boundary |
| Same key sent concurrently | One business effect within the guaranteed scope; callers receive consistent results per contract |
| Same key with different payload | Rejected rather than silently reusing the old result |
| Response lost after commit | Resending with the same key retrieves the completed result |
| Process crashes before/after sending notification | Recovery mechanism and duplicate-delivery handling exist |
| Custom or bulk update | Version conventions, auditing, and constraints are not accidentally bypassed |

Useful operational telemetry includes operation name, safe request identifier, attempt count, error type, duration, and final outcome. Avoid logging sensitive payloads or credentials. Rising retry rates can signal data hotspots rather than merely a bug requiring higher retry limits.

## 13. Applied Exercise

A reservation API uses a repository with versioning and up to three attempts. On any exception, the system retries the entire job, including calling a payment gateway. Each attempt generates a new idempotency key. The deduplication record is stored in a different datastore after the reservation commits.

Identify:

1. Which error types should not be auto-retried.
2. Why commit-time errors must be caught and data re-read on new attempts.
3. Why generating a new key on each attempt fails to prevent duplicate effects in the external service.
4. The gap between committing the reservation and writing the deduplication record.
5. How to choose an atomic scope, idempotency result storage, and an outbox or reconciliation mechanism suited to the store.

A sound solution must address both dimensions: two distinct requests contending for the same resource, and the same request being sent multiple times. It must also describe how to handle uncertainty when it is unknown whether the previous attempt committed.

## 14. Key Points to Remember

Optimistic locking detects state conflicts; retries re-run a recoverable unit of work; idempotency controls the effects of a repeated request. Retries should use fresh state, fresh transaction boundaries when needed, and explicit bounded policies.

In Spring Data, version annotations, error-detection timing, transactions, and conditional writes must be understood per module and datastore. End-to-end guarantees hold only when every write path, side effect, and deduplication mechanism adheres to the boundaries defined by the design.
