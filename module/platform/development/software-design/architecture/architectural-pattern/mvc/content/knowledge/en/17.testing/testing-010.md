# Testing Concurrent Updates and Duplicate Submissions

In a Model–View–Controller (MVC) application, multiple requests can read and modify the same data nearly simultaneously. A user might open an order in two browser tabs, two staff members might edit the same record concurrently, or a browser might re-send a command due to an interrupted network connection. An action can also be submitted twice when a user double-clicks a button, a client retries automatically, or a proxy replays a request after a timeout.

These issues cannot be solved merely by disabling a button in the View. The server must protect data at the business and database layers, and tests must reproduce real contention to prove only one valid outcome is persisted. This lesson explains how to identify race conditions, choose synchronization mechanisms, and write reliable tests for concurrent or duplicate requests.

## 1. Two distinct problems: concurrent updates and duplicate submissions

These two situations frequently appear together yet must be distinguished:

- **Concurrent update:** two or more requests operate on the same data in overlapping time windows. Results may overwrite one another or violate invariants.
- **Duplicate submission:** the exact same business intent is sent multiple times. The system could create two orders, charge twice, or send duplicate notifications.

Consider an order in the `DRAFT` state:

1. Staff members A and B both open the detail page.
2. Both see the `DRAFT` status.
3. A confirms the order.
4. B also sends a confirm command from the previously opened page.

This is a concurrent update on the same state. If B clicks the button twice or B's client retries the POST, the system also faces a duplicate submission.

| Scenario | Primary risk | Common mechanism |
|---|---|---|
| Two users edit the same record | Lost update, overwriting newer data | Optimistic locking, pessimistic locking |
| Two requests book the last available slot | Exceeding remaining capacity | Atomic update, row lock, constraint |
| Same payment command re-sent | Double charge or duplicate transaction | Idempotency key, unique transaction reference |
| Consumer re-processes a message | Repeated external side effects | Deduplication, inbox/outbox, idempotent handler |
| Client times out after server commit | User retries despite prior success | Idempotency and status inquiry |

A request that passes structural validation and authorization can still be invalid at write time. Consequently, Controller validation never replaces concurrency control in application services, Models, and the database.

## 2. Understanding race conditions and lost updates

A race condition arises when the outcome depends on the relative ordering or timing of concurrent operations. A classic example is two requests reading inventory count simultaneously:

```text
Initial stock: 1

Request A reads stock = 1
Request B reads stock = 1
Request A checks stock sufficient
Request B checks stock sufficient
Request A writes stock = 0
Request B writes stock = 0

Result: two orders accepted even though only one item existed.
```

The final database value is still `0`, so inspecting the stock count alone can hide the defect. The bug is that two orders succeeded based on the same stale read.

### Lost updates

A lost update occurs when two requests read the same version, each computes a new value, and the later write overwrites the earlier write.

Suppose the initial balance is 100:

```text
Request A reads 100, wants to add 20, computes 120
Request B reads 100, wants to subtract 10, computes 90
Request A writes 120
Request B writes 90

Final result: 90
Expected result if both applied: 110
```

This is why "read, compute in Java, write back" cannot be relied upon when concurrent requests are possible. You need a mechanism ensuring mutations operate only on still-valid state.

### Define the invariants to protect

Before picking a locking strategy, state explicitly which conditions must never break:

- Inventory count must never go negative.
- A reservation code can belong to at most one customer.
- An order can be confirmed only from an eligible state.
- A registration token can be redeemed only once.
- A payment intent creates at most one successful charge.
- Total confirmed seats never exceed capacity.

Tests must verify invariants and final business side effects, not just HTTP status codes.

## 3. Optimistic locking with version fields

Optimistic locking fits scenarios where conflicts are infrequent. Each record carries a version field. On read, the ORM fetches the current version; on update, SQL succeeds only if the version still matches what was read. If another request updated first, the later request fails with a conflict instead of silently overwriting.

Example with JPA:

```java
@Entity
public class Order {
    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Version
    private long version;

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new InvalidOrderStateException();
        }
        status = OrderStatus.CONFIRMED;
    }
}
```

On flush, the JPA provider typically issues an update equivalent to:

```sql
UPDATE orders
SET status = ?, version = version + 1
WHERE id = ? AND version = ?;
```

If zero rows are updated because the version changed, the provider raises an optimistic locking failure. Depending on flush and commit timing, the error may surface on `flush()` or at transaction commit.

### Handling conflicts in MVC

Application services let the transaction roll back when an optimistic locking failure occurs. At the HTTP boundary, the application can map the conflict to `409 Conflict` and prompt the user to reload:

```java
@RestControllerAdvice
public class ApiConflictHandler {
    @ExceptionHandler({
        ObjectOptimisticLockingFailureException.class,
        OptimisticLockException.class
    })
    public ResponseEntity<ApiError> handleConcurrentUpdate() {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError(
                "CONCURRENT_UPDATE",
                "Data has changed. Please reload before trying again."
            ));
    }
}
```

This is a condensed example; real applications must account for exceptions wrapped by the transaction layer and avoid duplicate exception handlers. Never swallow an optimistic lock failure inside a transaction and continue writing as if the transaction were still valid.

For HTML forms, return a conflict page with a link to reload fresh data. When using ETags and `If-Match`, `412 Precondition Failed` is also appropriate when the HTTP precondition no longer holds. Keep the error contract consistent for clients.

## 4. Pessimistic locking and atomic updates

Pessimistic locking locks the row inside a transaction so competing requests wait or fail to acquire the lock. This fits high-contention hotspots or short-lived serialization on a single resource.

Spring Data JPA example:

```java
public interface InventoryRepository
        extends JpaRepository<Inventory, UUID> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select i from Inventory i where i.id = :id")
    Optional<Inventory> findForUpdate(@Param("id") UUID id);
}
```

The application service holds the lock within a transaction:

```java
@Transactional
public void reserve(UUID inventoryId, int quantity) {
    Inventory inventory = repository.findForUpdate(inventoryId)
        .orElseThrow(InventoryNotFoundException::new);

    inventory.reserve(quantity);
}
```

Use pessimistic locks deliberately:

- Keep transactions short; never call external network services while holding locks.
- Acquire multiple locks in a consistent order across flows to reduce deadlocks.
- Configure timeouts and handle lock timeouts/deadlocks properly.
- Lock semantics depend on database engine, isolation level, and actual query execution.
- Test against the same database engine used in deployment.

### Atomic updates

For simple operations like decrementing stock, a conditional update statement checks and mutates in one step:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE id = :inventoryId
  AND available >= :quantity;
```

The application checks the affected row count:

- `1`: update succeeded.
- `0`: record missing or insufficient stock; distinguish if business rules require.

Because check and update execute in one atomic statement, no gap opens between read and write. Validate `quantity > 0`, verify IDs, and handle the affected row count carefully. Atomic updates alone do not handle related writes such as creating order records, writing history, or emitting events; keep those inside a transaction or matching consistency mechanism.

### Database constraints as the final line of defense

Invariants expressible as constraints should be enforced in the database:

```sql
ALTER TABLE inventory
ADD CONSTRAINT chk_inventory_available_nonnegative
CHECK (available >= 0);

CREATE UNIQUE INDEX uq_reservation_reference
ON reservations (external_reference);
```

Constraints protect data even across multiple application instances, admin scripts, or code paths that forgot an application check. Java checks provide friendly messages; constraints guarantee final correctness.

## 5. Duplicate submissions and idempotency

An idempotent operation produces the same business effect when executed multiple times with the same intent. Idempotency must be defined in business terms—returning the same HTTP status alone does not make an operation idempotent.

Examples:

- `GET /orders/42` is a read and should never mutate state.
- `PUT /profile/42` can be idempotent if identical payloads leave the resource in the same state.
- `POST /orders` normally creates a new resource each time, so re-sending can create two orders.
- `POST /payments` can double-charge unless duplicate protection exists.

### Why disabling buttons is not enough

A View can disable a submit button after the first click to prevent rapid double-clicks. Yet duplicate requests can still arrive because:

- A user opens multiple tabs.
- Unstable networks trigger client retries.
- The server committed, but the response was lost in transit.
- A client or proxy replays the request.
- Another user submits the same action.

Therefore, duplicate protection must live on the server and database. Disabling buttons is purely a UX improvement.

### Idempotency keys

For creation or payment operations, clients can attach a key representing one business intent:

```http
POST /api/payments
Idempotency-Key: 6b1b6f8c-7c9a-4e4a-a8b4-...
Content-Type: application/json
```

The server stores the key scoped to actor, operation, payload fingerprint, and outcome. A minimal schema might include:

| Field | Meaning |
|---|---|
| `actor_id` | User or tenant initiating the operation |
| `operation` | Action type, e.g., `CREATE_PAYMENT` |
| `idempotency_key` | Client-supplied unique key |
| `request_hash` | Canonicalized payload fingerprint |
| `status` | Processing status |
| `response_code` | Recorded HTTP status |
| `response_body` | Replayable response per contract |
| `created_at` / `expires_at` | Creation timestamp and key TTL |

The database needs a unique constraint over the key scope, such as `(actor_id, operation, idempotency_key)`. When the same key arrives again:

1. Same payload and operation finished: return the stored response.
2. Same key with a different payload: reject, because one key cannot represent two different intents.
3. First request still in progress: wait for completion, return an in-progress status, or apply the designed coordination strategy.
4. Expired key: handle according to retention policy and late-retry risk.

Never implement idempotency with just a `SELECT` followed by `INSERT`. Two concurrent requests can both see no existing key and both execute the business logic. Claiming the key must be guarded by a unique constraint or atomic database operation.

When a request loses the insert race due to a unique constraint violation, its transaction may already be marked rollback-only. Roll back that transaction first and read the stored result in a fresh transaction—never continue querying or writing inside a broken transaction.

### Transaction boundaries for idempotency

For side effects contained within a single database, recording the key, mutating business state, and saving the response should happen atomically in one transaction. If the transaction rolls back, never leave a "completed" key record behind when the business change rolled back.

For external side effects—such as calling a payment gateway, sending emails, or publishing messages—one database transaction alone cannot guarantee every external system executes exactly once. Use transactional outbox, unique external reference IDs, and consumer deduplication. Design safe retries at each boundary.

Avoid promising absolute "exactly once" across distributed systems. In practice, systems combine at-least-once delivery with idempotent processing and deduplication to achieve the desired business guarantee.

## 6. PRG, retries, and HTTP responses

Post/Redirect/Get (PRG) prevents browser page refreshes from re-sending POSTs in standard navigation. However, PRG neither stops two simultaneous POSTs nor resolves timeouts occurring after the server committed.

Common responses:

| Status | Meaning in context |
|---|---|
| `200 OK` | Read succeeded or replayed stored completed outcome |
| `201 Created` | Resource created successfully |
| `303 See Other` | After POST, browser continues with GET to target URL |
| `409 Conflict` | State conflict or unaccepted duplicate submission |
| `412 Precondition Failed` | Request's version/ETag precondition no longer holds |
| `422 Unprocessable Content` | Syntactically valid payload rejected by application rules, if API adopts this convention |

When a client hits a timeout, it should not blindly issue a new POST with a fresh key. The client should keep the same idempotency key when retrying the same intent. If keys are unsupported, the client should query resource status or guide the user to check before retrying.

## 7. Designing reliable concurrency tests

Concurrency tests must force deliberate overlap. Never rely on `Thread.sleep()` hoping two threads collide at the right moment—that breaks unpredictably across fast machines, slow machines, and CI runners.

Useful Java synchronization primitives:

- `CountDownLatch`: wait until multiple workers reach a point, then release them together.
- `CyclicBarrier`: synchronize a group of workers at a common barrier.
- `Phaser`: coordinate multi-phase synchronization.
- `ExecutorService` or virtual threads: execute requests/tasks in parallel.
- Timeouts on `await` and `Future.get`: prevent tests from hanging indefinitely.

Each worker must use its own transaction and persistence context. Never share an `EntityManager` or mutable JPA entity across threads. In Spring tests, call application services through their proxies or wrap each worker in its own `TransactionTemplate` so separate transactions genuinely open.

### Testing optimistic locking across two transactions

Suppose an entity carries `@Version`. The goal is ensuring two transactions read the same version, both attempt writes, and exactly one succeeds.

The test fixture must be committed before workers start, with an initial note different from `"updated"` and version `0`. That guarantees both transactions read the exact same version and the mutation produces dirty state.

Illustrative example with JUnit, `TransactionTemplate`, and latches:

```java
@Test
void onlyOneConcurrentUpdateWins() throws Exception {
    CountDownLatch bothLoaded = new CountDownLatch(2);
    CountDownLatch allowWrite = new CountDownLatch(1);

    Callable<Boolean> updateTask = () -> {
        try {
            transactionTemplate.executeWithoutResult(status -> {
                Order order = orderRepository.findById(orderId)
                    .orElseThrow();

                bothLoaded.countDown();
                await(allowWrite);

                order.changeNote("updated");
                entityManager.flush();
            });
            return true;
        } catch (RuntimeException ex) {
            if (hasOptimisticLockCause(ex)) {
                return false;
            }
            throw ex;
        }
    };

    ExecutorService pool = Executors.newFixedThreadPool(2);
    try {
        Future<Boolean> first = pool.submit(updateTask);
        Future<Boolean> second = pool.submit(updateTask);

        assertTrue(bothLoaded.await(5, TimeUnit.SECONDS));
        allowWrite.countDown();

        boolean firstWon = first.get(10, TimeUnit.SECONDS);
        boolean secondWon = second.get(10, TimeUnit.SECONDS);

        assertNotEquals(firstWon, secondWon);
    } finally {
        allowWrite.countDown();
        pool.shutdownNow();
    }

    Order saved = orderRepository.findById(orderId).orElseThrow();
    assertEquals(1L, saved.getVersion());
    assertEquals("updated", saved.getNote());
}
```

Adapt this test scaffold to your project's repositories, transaction manager, and entities. The `await` helper must enforce a timeout and fail the test on expiry; `hasOptimisticLockCause` must walk the cause chain since transaction proxies may wrap the root exception. `EntityManager` injected by Spring is usually a transaction-scoped proxy; each worker still requires its own transaction.

Example helper implementations:

```java
private static void await(CountDownLatch latch) {
    try {
        if (!latch.await(5, TimeUnit.SECONDS)) {
            throw new AssertionError("Timed out waiting for workers");
        }
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Worker interrupted", ex);
    }
}

private static boolean hasOptimisticLockCause(Throwable error) {
    for (Throwable cause = error; cause != null; cause = cause.getCause()) {
        if (cause instanceof OptimisticLockException
                || cause instanceof ObjectOptimisticLockingFailureException) {
            return true;
        }
    }
    return false;
}
```

Key mechanics of the test:

1. Both workers load the same record before either is allowed to write.
2. Latches guarantee both finished reading before releasing writes.
3. Each worker flushes inside its own transaction so version failures surface immediately.
4. Exactly one success and one conflict outcome are expected.
5. Re-reading after both transactions finish confirms final version and state.

The test connection pool must hold at least two connections. Never annotate the test method itself with an enclosing transaction when workers need independent transactions; commit initial seed data before launching workers.

### Do not assert which thread wins

Tests should never assume worker A always beats worker B. OS scheduling and database locking decide the winner. Assert only that one update commits and the other hits the conflict policy.

When both updates can legitimately succeed—such as two atomic increments—assert the combined final aggregate rather than forcing one worker to fail.

## 8. Testing duplicate submissions with idempotency keys

For a payment creation endpoint, send two concurrent requests sharing the same actor, operation, key, and payload. Verify:

- Only one business payment record is created.
- External side effects or outbox events are emitted at most once per rule.
- Both responses return consistent outcomes per contract.
- Requests reusing the same key with a different payload are rejected.
- Requests with a new key represent a new intent and create a new resource when allowed.

An integration test can dispatch two HTTP clients or two tasks calling the application service. Use a barrier so both start simultaneously; verify the unique constraint and record counts afterward. If testing through the service directly, ensure both calls cross real transaction boundaries.

Do not mock the repository to test idempotency. Mocks can test branching logic, yet cannot prove unique constraints, transaction isolation, or concurrent insert behavior. Write integration tests against a real database or container of the same engine.

### Testing same key with a different payload

```java
@Test
void rejectsReusingKeyForDifferentPayload() {
    PaymentResult first = paymentService.create(
        actorId, idempotencyKey, new CreatePaymentCommand(100_000)
    );

    assertThrows(IdempotencyPayloadMismatchException.class, () ->
        paymentService.create(
            actorId, idempotencyKey, new CreatePaymentCommand(200_000)
        )
    );

    assertEquals(1, paymentRepository.countByActorId(actorId));
}
```

This test verifies the key is bound to the canonicalized payload. Ensure the count scopes strictly to data created by this test and that the first transaction committed before asserting.

## 9. Testing atomic updates and data constraints

For inventory, test two concurrent requests booking one unit when only one unit remains. With a conditional atomic update, only one request sees an updated row count of `1`.

Key assertions:

- Only one reservation is created.
- Final `available` equals `0`, never negative.
- The losing request receives an out-of-stock or conflict response per contract.
- No partial order or line items remain if reservation fails.
- The transaction rolls back all related writes on error.

Beyond concurrent tests, test constraints directly by attempting invalid writes in integration tests. Database constraints are the last safeguard and cannot be proven by Model unit tests alone.

## 10. Testing across MVC layers

Not every test needs parallel threads. Pick the test layer based on what you need to prove:

| Layer | What to verify | Tools / suggestions |
|---|---|---|
| Model unit test | Invariants, valid states, repeated calls per domain rules | JUnit, assertions |
| Policy/service unit test | Authorization and orchestration | Mockito where appropriate |
| Repository integration | `@Version`, locks, unique/check constraints, atomic queries | Spring Boot Test, Testcontainers |
| Application service concurrency | Two real transactions updating concurrently | `ExecutorService`, latches/barriers |
| Controller test | Mapping conflict errors to `409`, `412`, redirects, or responses | MockMvc |
| HTTP integration | Two real requests passing through security, filters, and transactions | Test server + HTTP client |
| End-to-end | Double-clicks, two tabs, and conflict recovery UX | Browser automation |

### Testing Controller conflict handling

MockMvc verifies conflict exceptions map cleanly:

```java
mockMvc.perform(post("/api/orders/{id}/confirm", orderId)
        .with(user("employee"))
        .with(csrf()))
    .andExpect(status().isConflict())
    .andExpect(jsonPath("$.code").value("CONCURRENT_UPDATE"));
```

This assumes the service is stubbed to throw a conflict error. It verifies the HTTP contract, not that a real race condition is handled—that requires application service/repository tests with real transactions and a real database.

### Testing UI behavior

In browser tests, verify:

- The button enters a submitting state after the first click.
- Users receive clear notification when the server returns a conflict.
- Fresh data is reloaded before the user retries.
- Clients preserve the same idempotency key when retrying the same intent.
- Clients generate a fresh key when initiating a new business intent.

Never treat a disabled button as proof that an action runs only once. Browser tests should observe actual network request counts and final server state.

## 11. Choosing an appropriate test database

Locking, isolation, unique constraints, and atomic updates vary across database engines. In-memory H2 is handy for quick tests, yet does not faithfully replicate PostgreSQL, MySQL, SQL Server, or Oracle in all cases.

For database-dependent concurrency tests:

- Use Testcontainers running the exact engine and version matching deployment.
- Use the real application schema migrations.
- Do not wrap the test method in an enclosing transaction if workers need to see seeded data.
- Size the connection pool to support concurrent transactions.
- Set explicit timeouts to catch deadlocks or hung tests.
- Clean up test data via isolated schemas/databases or deleting by test ID.

Testcontainers runs slower than unit tests, yet delivers trustworthy evidence for database-dependent semantics. Maintain a targeted set of integration tests in CI while keeping most business rules in fast unit tests.

## 12. Avoiding flaky concurrency tests

Common causes of flakiness:

- Using `Thread.sleep()` to guess when two threads read simultaneously.
- Sharing entities or `EntityManager` instances across threads.
- Running two tasks that accidentally share a single transaction.
- Forgetting to flush, causing conflicts to appear after test assertions finished.
- Testing lock semantics on an in-memory database that differs from production.
- Asserting only HTTP status without checking record counts and invariants.
- Assuming a particular thread always wins.
- Failing to release latches in `finally`, leaving workers hung when assertions fail.
- Running tests once instead of repeating them in CI to detect intermittency.

Synchronize at meaningful points in the execution flow, enforce finite timeouts, and verify final state after all workers finish.

## 13. Testing deadlocks, lock timeouts, and retries

When transactions acquire multiple locks in inconsistent orders, deadlocks can occur—for instance, transaction A locks X then Y while B locks Y then X. Databases typically pick one transaction as victim and roll it back.

Tests should verify:

- Deadlocks or lock timeouts are caught and mapped to appropriate errors.
- Failed transactions roll back completely.
- Retries run only for retryable errors and stop after a max attempt cap.
- Each retry starts a fresh transaction.
- Non-idempotent operations are never blindly retried.
- Users receive actionable feedback, such as trying again or reloading data.

Never hold transactions open while waiting on user input or external network calls—that prolongs lock duration and increases contention.

## 14. Essential test scenarios

| Scenario | Expected outcome |
|---|---|
| Two users edit the same version | One update succeeds; the other receives a conflict |
| Two operations book the last unit of stock | Only one reservation succeeds; stock never goes negative |
| Concurrent identical idempotency key and payload | Single business effect; consistent responses returned |
| Same key with a different payload | Second request rejected |
| Different keys for two distinct intents | Both can succeed if business rules allow |
| Client retries after timeout | No duplicate business effect created |
| Two requests confirm the same order | Valid final state; no duplicate side effects |
| Concurrent inserts of a unique reference | Database accepts only one unique entry |
| Transaction fails after partial updates | All writes within the transaction roll back |
| Deadlock/lock timeout | Error handled cleanly without partial state |
| Client sends stale version | Server returns conflict/precondition failure per contract |
| Unauthorized request | Zero data mutations even if structurally valid |

## 15. Design and testing checklist

- Have data invariants under concurrent load been written down?
- Have concurrent update conflicts been distinguished from duplicate submissions of one intent?
- Are optimistic locking, pessimistic locking, atomic updates, and constraints matched to the case?
- Are transactions kept short and scoped tightly to write boundaries?
- Are critical invariants protected by unique/check constraints in the database?
- Do operations with side effects use idempotency keys or deduplication?
- Are requests reusing a key with a different payload rejected?
- Do clients keep the same key when retrying the same intent?
- Do concurrency tests isolate transactions and persistence contexts per worker?
- Do tests use latches/barriers rather than sleeps for synchronization?
- Are record counts, versions, stock levels, and side effects verified after all workers complete?
- Do integration tests run on a database matching deployment?
- Do Controllers/APIs return consistent conflicts and messages?
- Are retries, timeouts, deadlocks, and rollbacks tested?

## Conclusion

Testing concurrent updates and duplicate submissions proves data correctness when multiple requests arrive together, including when browsers or clients retry. Optimistic locking detects overwrites via versions; pessimistic locking serializes access when needed; atomic updates and constraints enforce invariants in the database; and idempotency keys prevent a single intent from applying multiple times. Use separate transactions and latches or barriers to stage controlled contention, then verify final state and side effects. MockMvc verifies the HTTP contract, while integration tests against an appropriate database prove locking and constraints behave as expected.
