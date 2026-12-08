# Testing Concurrency, Resources, and Side Effects

A test suite can confirm “order placed successfully” hundreds of times, yet the system still oversells inventory when two users order concurrently. A file-writing task returns the right output, yet forgets to close a stream and slowly leaks resources. An order is rejected as expected, yet the system already sent a confirmation email before rejecting it.

These three scenarios share a lesson: checking **return values alone** is insufficient to conclude software is reliable. In the **Test Evidence** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we learn how to gather evidence for **concurrency**, **resource lifecycles**, and **side effects**. Such evidence helps assess whether code is correct, understandable, and safe to change.

## 1. Evidence must cover more than a single output

Establish an observable contract before designing tests. For example, for an operation reserving one unit of inventory:

- If stock remains, the operation succeeds and inventory decreases by **exactly one**.
- If out of stock, the operation fails in the defined manner and inventory stays **non-negative**.
- Under multiple concurrent calls, total successful calls **never exceed** initial inventory.
- Operational resources such as database connections must be managed, even when exceptions occur.
- When an order is rejected, no order-confirmation event may be emitted.

We can split evidence across these axes:

| Verification axis | What to observe | Example assertion | Defects missed if omitted |
| --- | --- | --- | --- |
| **Output** | Return value or published error | Successful reservations equal available slots | Wrong business rule returns |
| **State** | Data and invariants post-call | `remaining >= 0` and `successes + remaining == initial` | Lost updates, partial updates |
| **Concurrency** | Multiple actors accessing state together | No two users claim the single last slot | Race conditions, check-then-act |
| **Resources** | Lifecycle-managed objects requiring closure | Stream closes even on write error | Stream, connection, lock leaks |
| **Side effects** | External calls or mutations to other systems | Rejected order sends no confirmation email | Accidental payment, email, or event triggers |
| **Recoverability** | Behavior after timeout, retry, or mid-step failure | Same request ID does not reapply side effects | Duplicate processing, uncertain outcomes |

**Unit tests**, **integration tests**, and **end-to-end tests** collect different kinds of evidence. No single test level replaces all the others.

### 1.1. Evidence must attach to a scoped claim

Saying “concurrency was tested” is too vague. More concretely:

> For `Inventory` inside **one JVM**, 20 tasks simultaneously request to reserve one unit starting from stock 7; all 20 calls terminate, exactly 7 succeed, and remaining stock is 0 in the observed run.

That claim states **conditions**, **scope**, **observed quantities**, and **expected results**. It still does not prove safety across all interleavings, arbitrary thread counts, or multiple JVMs. When reporting, distinguish **what tests observed** from **what design and reasoning guarantee**.

## 2. Concurrency testing: catching bugs absent on sequential paths

A **race condition** occurs when outcomes depend on timing or interleaving of operations that the program fails to coordinate properly. Common bugs:

- **Check-then-act:** reading “in stock” before subtracting, while another actor read the same value.
- **Lost update:** two threads read the old value, compute new values, and one write overwrites the other.
- **Stale visibility:** one thread fails to observe another thread's update due to missing proper synchronization.
- **Non-atomic multi-step updates:** updating one field then another, letting another thread see an invalid intermediate state.
- **Deadlock or lack of progress:** tasks wait on each other or hold locks, preventing operations from finishing.

### 2.1. Buggy code: non-atomic check-then-decrement

The following Java example is **unsafe under concurrency**:

```java
// Bug illustration only; do not use in production.
final class UnsafeStock {
    private volatile int available;

    UnsafeStock(int available) {
        this.available = available;
    }

    boolean reserveOne() {
        if (available <= 0) {
            return false;
        }
        available--;
        return true;
    }
}
```

`volatile` establishes certain memory-visibility rules, yet **does not make check-then-decrement an atomic operation**. With `available = 1`:

```text
Thread A: reads available == 1, passes check.
Thread B: reads available == 1, passes check.
Thread A: decrements available, returns true.
Thread B: decrements available, returns true.
```

Both customers can receive success even though only one slot existed. Final stock may end up 0 or -1 depending on read/write interleaving. Single-threaded tests cannot expose this class of bug.

### 2.2. Design with atomic operations in one JVM

For this lesson, we use `AtomicInteger` and a **compare-and-set (CAS)** loop to guard stock decrement:

```java
package com.example.evidence;

import java.util.concurrent.atomic.AtomicInteger;

public final class Inventory {
    private final AtomicInteger available;

    public Inventory(int initialQuantity) {
        if (initialQuantity < 0) {
            throw new IllegalArgumentException("initialQuantity must be non-negative");
        }
        this.available = new AtomicInteger(initialQuantity);
    }

    public boolean reserveOne() {
        while (true) {
            int current = available.get();
            if (current == 0) {
                return false;
            }
            if (available.compareAndSet(current, current - 1)) {
                return true;
            }
            // Value changed: re-read and retry against new state.
        }
    }

    public int remaining() {
        return available.get();
    }
}
```

**Contract:** `reserveOne()` returns `true` and decrements stock by exactly one; if none remain, returns `false` without making stock negative. CAS updates only if the value still equals `current`, preventing a task from acting on stale counts already altered by another task.

This is a **local guarantee** for one `Inventory` inside one JVM process. If multiple servers access inventory in a database, atomicity must be enforced **at the data store or service owning inventory**, not via per-JVM `AtomicInteger`.

### 2.3. JUnit 5: creating controlled contention

One way to increase odds of observing concurrency bugs is preparing multiple tasks first, then releasing them together. Use `CountDownLatch` rather than `Thread.sleep(...)` to coordinate the starting point:

```java
package com.example.evidence;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static java.util.concurrent.TimeUnit.SECONDS;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.junit.jupiter.api.Test;

class InventoryTest {
    @Test
    void concurrentReservationsNeverExceedInitialStock() throws Exception {
        int workers = 20;
        int initialStock = 7;
        Inventory stock = new Inventory(initialStock);

        ExecutorService executor = Executors.newFixedThreadPool(workers);
        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);

        try {
            List<Future<Boolean>> futures = new ArrayList<>();
            for (int i = 0; i < workers; i++) {
                futures.add(executor.submit(() -> {
                    ready.countDown();
                    start.await();
                    return stock.reserveOne();
                }));
            }

            assertTrue(ready.await(10, SECONDS),
                    "All tasks should be ready");
            start.countDown();

            int successes = 0;
            for (Future<Boolean> result : futures) {
                if (result.get(10, SECONDS)) {
                    successes++;
                }
            }

            assertEquals(initialStock, successes);
            assertEquals(0, stock.remaining());
            assertEquals(initialStock,
                    successes + stock.remaining());
        } finally {
            // Release waiting tasks even if assertions fail.
            start.countDown();
            executor.shutdownNow();
            executor.awaitTermination(10, SECONDS);
        }
    }
}
```

**Key points of this test:**

1. `ready` brings tasks to the waiting point before opening `start`. This increases contention probability, though it **does not guarantee every call executes at the exact same instant**.
2. `Future.get(timeout)` catches tasks failing to finish within test limits instead of hanging forever. Timeout is a **problem-detection threshold**, not proof that deadlock was the sole cause.
3. Checks **both success count and remaining stock**. Checking only `remaining >= 0` can miss a bug where two customers receive success while stock stays non-negative due to a lost update.
4. The `finally` block releases the latch and shuts down the executor on assertion failures or timeouts, preventing background tasks from outliving the test.

Do not rely on one passing run to conclude “proven free of race conditions”. Repeat runs, vary task counts, add database-level tests, and combine with atomicity reasoning. **Concurrency tests sample a subset of interleavings**, without exhausting all possible schedules.

### 2.4. Designing concurrency cases around invariants

| Scenario | Invariant/contract to confirm | Defects likely exposed |
| --- | --- | --- |
| Two requests claim one last slot | At most one succeeds | Check-then-act and lost updates |
| Multiple requests update a balance | Total delta matches successful calls | Overwrites or lost updates |
| One thread reads while another updates multiple fields | Reader sees no forbidden intermediate state | Missing sync, non-atomic multi-step updates |
| Two requests share an idempotency key | Business side effect executes only once | Non-atomic duplicate checks |
| Two tasks acquire locks in opposite orders | Terminates or reports wait/timeout per policy | Deadlocks |
| Request cancelled mid-way | Leaves no leaked resources or dangling state per contract | Missing cleanup, ignored interruption |

In particular, tests should check **global invariant outcomes** rather than counting calls to synchronization helpers. A new implementation might swap `synchronized` for CAS or transactions while upholding the same contract.

## 3. Limits of concurrency evidence: from memory to database

`AtomicInteger` atomicity does not automatically extend across two database tables, multiple JVMs, or a chain of HTTP calls.

For example, two processes handling the last seat reservation:

```text
Process A: SELECT remaining = 1
Process B: SELECT remaining = 1
Process A: INSERT reservation
Process B: INSERT reservation
```

Checking “seats left” in Java and writing in two separate operations can grant two seats. One fix is using a **conditional update** in the database and verifying affected row counts, paired with appropriate transactions and data constraints.

Conceptual SQL example:

```sql
-- Execute inside a transaction suited to the storage design:
UPDATE course_capacity
SET remaining = remaining - 1
WHERE course_id = :courseId
  AND remaining > 0;

-- Proceed to create enrollment only when exactly 1 row was updated.
-- On enrollment failure: roll back both updates in the same transaction.
-- UNIQUE(course_id, student_id) constraint prevents duplicate registration.
```

This is **not a complete standalone SQL implementation**: you must determine isolation levels, numeric bounds, duplicate request handling, DBMS-specific behavior, and placing enrollment creation inside the same transaction. Integration tests must show **two competing requests at the real adapter** never violate capacity or uniqueness constraints.

If storage is distributed or spans multiple services, revisit eventual-state contracts, retries, and reconciliation. Never infer “the entire flow is atomic” because one Java method used a lock.

## 4. Testing resources: closing on time, even on failure

Resources like **file streams, database connections, sockets, executors, locks, and transactions** have lifecycles requiring management. Leaks may stay invisible in a single unit test: the system returns right results while slowly exhausting file descriptors, pool connections, or threads.

A **resource-management contract** should state:

- Who **owns** the resource and holds responsibility for closing it?
- **When is it opened and closed**, including when operations throw exceptions?
- Is ownership **transferred** to another party?
- If closing fails, how is the error handled or logged?
- If used concurrently, what are the synchronization mechanism and usage limits?

### 4.1. Using try-with-resources to express lifecycles

Example of a component writing audit entries to an `OutputStream` created per call:

```java
package com.example.evidence;

import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import java.util.function.Supplier;

public final class AuditWriter {
    private final Supplier<OutputStream> newStream;

    public AuditWriter(Supplier<OutputStream> newStream) {
        this.newStream = Objects.requireNonNull(newStream, "newStream");
    }

    public void write(String event) throws IOException {
        Objects.requireNonNull(event, "event");
        try (OutputStream stream =
                     Objects.requireNonNull(newStream.get(), "stream")) {
            stream.write(event.getBytes(StandardCharsets.UTF_8));
        }
    }
}
```

`try-with-resources` calls `close()` upon exiting the block, even if `write(...)` throws an exception. The example assumes **each call owns a new stream**, rather than closing a stream owned elsewhere or shared across callers.

If **both** writing and closing throw exceptions, Java preserves the primary exception from the body and attaches the close exception to **suppressed exceptions**. When investigating I/O failures, do not ignore suppressed exception details.

### 4.2. Unit tests checking resource release

File `AuditWriterTest.java`, same package, using JUnit 5:

```java
package com.example.evidence;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class AuditWriterTest {
    static final class TrackingStream extends ByteArrayOutputStream {
        boolean closed;

        @Override
        public void close() throws IOException {
            closed = true;
            super.close();
        }
    }

    static final class FailingStream extends OutputStream {
        boolean closed;

        @Override
        public void write(int value) throws IOException {
            throw new IOException("simulated write failure");
        }

        @Override
        public void close() {
            closed = true;
        }
    }

    @Test
    void writesExpectedBytesAndClosesStream() throws IOException {
        TrackingStream stream = new TrackingStream();
        AuditWriter writer = new AuditWriter(() -> stream);

        writer.write("ORDER_CONFIRMED");

        assertEquals("ORDER_CONFIRMED",
                stream.toString(StandardCharsets.UTF_8));
        assertTrue(stream.closed);
    }

    @Test
    void closesStreamEvenWhenWriteFails() {
        FailingStream stream = new FailingStream();
        AuditWriter writer = new AuditWriter(() -> stream);

        assertThrows(IOException.class,
                () -> writer.write("ORDER_CONFIRMED"));

        assertTrue(stream.closed);
    }
}
```

These two cases verify **both the success path and failure path**, not just written bytes. They do not fully model real filesystems, file descriptors, or close-time I/O errors; add integration tests when risk warrants it.

### 4.3. Resources with different management patterns

| Resource | Safeguard in code | Useful test evidence |
| --- | --- | --- |
| `InputStream` / `OutputStream` | `try-with-resources` when method owns stream | Closed after success and after read/write error |
| JDBC `Connection` / `Statement` / `ResultSet` | Explicit scope, transactions, and close/return to pool | Pool does not exhaust; rollback/commit right |
| `ExecutorService` | `shutdown()`, await termination, or `shutdownNow()` per contract | Tests leave no hanging threads; cancelled tasks handled |
| `Lock` | `lock()` and `unlock()` in `finally` | Lock released when guarded block throws |
| Temp files | Deleted when unneeded; clear cleanup ownership | Temp files absent after error per policy |
| Transactions | Commit when valid; roll back when needed | No partial updates committed on error |

Lock example:

```java
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

This snippet assumes `lock` is a `java.util.concurrent.locks.Lock` and `updateSharedState()` is defined. What deserves verification is that **every exit path out of the guarded section releases the lock**, not the helper name used.

## 5. Testing side effects: observing what happened outside

A **side effect** is any change beyond a pure return value: persisting data, calling a payment gateway, sending email, emitting events, writing files, updating caches, or spawning background jobs. Many severe bugs lie in the **count**, **order**, and **conditions** of side effects.

Example order confirmation contract:

> Only when an order meets confirmation criteria does the system request sending a confirmation notification. If the order is rejected, no success notification is sent. When sending fails, retries and order status are defined separately.

You do not need to inspect every internal helper to verify this contract. You need to **observe messages at the outbound boundary**.

### 5.1. Using a recording fake for an external boundary

File `ConfirmationService.java`:

```java
package com.example.evidence;

import java.util.Objects;

public final class ConfirmationService {
    public interface NotificationPort {
        void sendConfirmation(String orderId);
    }

    private final NotificationPort notifications;

    public ConfirmationService(NotificationPort notifications) {
        this.notifications = Objects.requireNonNull(
                notifications, "notifications");
    }

    public boolean confirm(String orderId, boolean eligible) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId must not be blank");
        }
        if (!eligible) {
            return false;
        }

        notifications.sendConfirmation(orderId);
        return true;
    }
}
```

File `ConfirmationServiceTest.java`:

```java
package com.example.evidence;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ConfirmationServiceTest {
    @Test
    void rejectedOrderDoesNotSendConfirmation() {
        List<String> sent = new ArrayList<>();
        ConfirmationService service = new ConfirmationService(sent::add);

        assertFalse(service.confirm("ORDER-1", false));
        assertEquals(List.of(), sent);
    }

    @Test
    void eligibleOrderSendsOneConfirmationRequest() {
        List<String> sent = new ArrayList<>();
        ConfirmationService service = new ConfirmationService(sent::add);

        assertTrue(service.confirm("ORDER-2", true));
        assertEquals(List.of("ORDER-2"), sent);
    }

    @Test
    void invalidOrderIdDoesNotSendAnything() {
        List<String> sent = new ArrayList<>();
        ConfirmationService service = new ConfirmationService(sent::add);

        assertThrows(IllegalArgumentException.class,
                () -> service.confirm(" ", true));
        assertEquals(List.of(), sent);
    }
}
```

The tests confirm **side effects at the defined boundary**: right content, right condition, and right request count **per illustrative call**. They do not prove the email reached the user's inbox; the port models only the send request.

**Intentional limit:** `ConfirmationService` holds no durable state or idempotency. Calling `confirm("ORDER-2", true)` twice can send two requests. Guaranteeing “one notification per order lifecycle”, handling timeouts, or real delivery are **additional contracts** requiring durable recording and higher-level tests.

### 5.2. Verify ordering only when ordering is part of the contract

In an order placement workflow:

```mermaid
flowchart TD
    A["Validate order"] --> B{"Eligible?"}
    B -- "No" --> C["Reject, do not charge/send confirmation"]
    B -- "Yes" --> D["Reserve stock"]
    D --> E{"Reservation succeeded?"}
    E -- "No" --> F["Do not issue payment command"]
    E -- "Yes" --> G["Request payment"]
    G --> H{"Payment outcome clear?"}
    H -- "No" --> I["Await reconciliation by requestId"]
    H -- "Yes and succeeded" --> J["Persist status, request confirmation"]
    H -- "Yes and declined" --> K["Handle failure and release stock"]
```

**Reserving stock before charging** can be a critical contract in this flow. Conversely, the call order of two independent pure calculation helpers may not affect behavior. Assert interaction sequences only when reordering has **business or safety significance**.

### 5.3. Checking side effects on mid-process failures

| Failure point | Evidence to look for | What NOT to assume |
| --- | --- | --- |
| Invalid input | No DB writes, no event emissions | “Throwing an error guarantees no side effects ran” |
| DB writes partially then fails | Updates inside transaction roll back per contract | “DB rollback also recalls sent emails” |
| Payment gateway times out | Request ID exists for status reconciliation | “Timeout definitely means no charge occurred” |
| Event published yet ack lost | Consumer handles duplicates by ID | “Republishing never duplicates side effects” |
| Email fails after order confirmed | Retry mechanism and order status are defined | “Every email error must cancel the order” |

For side effects outside a local transaction, consider **transactional outbox**, **idempotency keys**, and **reconciliation**. Yet pattern names do not replace evidence: test event recording, redelivery, deduplication, and crash recovery.

## 6. Designing tests independent of timing luck

Concurrency, resource, and side-effect tests are prone to **flakiness**: flipping green and red due to timing, CI load, or external services. Fix this by **controlling non-deterministic points** without erasing the behavior under test.

| Non-deterministic source | Proper control mechanism | Note |
| --- | --- | --- |
| Threads starting unevenly | `CountDownLatch`, barriers, configured executors | Increases contention only; does not exhaust all interleavings |
| Current wall time | Inject `Clock` or fake clock | Use real clock only when testing the clock wrapper itself |
| Async events | Wait on an observable event/condition with timeout | Avoid `Thread.sleep` as “synchronization” |
| External services | Stubs/fakes in unit, test environments in integration | Fakes do not replace real protocol checks |
| Random errors | Deterministic failure injection | Check both response and leftover state |
| Large task counts | Bound workers, set timeouts, clean up in `finally` | Prevent tests from exhausting CI resources |

Never fix flaky tests by raising `sleep` to several seconds. That slows suites and still breaks on slower machines. Wait on **an observable event or condition**, bounded by a timeout to catch lack of progress.

### 6.1. What do these tests prove and what do they not prove?

A `CountDownLatch` test proves **observed runs** did not violate assertions. Reasoning about CAS explains why concurrent threads on one object cannot both decrement a stale value. DB integration tests check real storage assumptions. All three **complement each other**; never turn one green run into an absolute claim.

When a concurrency test fails, log at least: task count, initial stock, success count, remaining state, exceptions, and timing conditions. In multi-service systems, add correlation IDs, request IDs, and step-by-step traces.

## 7. Verification matrix: behavior × environment × failure point

To avoid missing test paths, build a small matrix for critical features:

| Behavior axis | Unit test | Integration test | End-to-end or failure test |
| --- | --- | --- | --- |
| **Sequential success** | Return values and invariants | Real DB read/write | User journey completes |
| **Concurrency** | Multiple tasks on in-memory state | Two competing transactions at real DB | Multiple requests across nodes |
| **Pre-update error** | State unchanged, port uncalled | No stray records | Client receives right outcome |
| **Mid-update error** | Fake throws to test cleanup path | DB rollback/constraints | Recovery, compensation with external services |
| **Resource leak** | Streams/locks/executors closed or released | Pool stays unexhausted across errors | Monitor resource metrics under load |
| **Duplicate side effects** | Recording fake checks command count | Unique/idempotency constraints | Retry after lost response does not double-apply |

Not every cell requires a separate test. Pick high-risk scenarios and group assertions sensibly, while clearly noting **which cells lack evidence**. In particular, unit tests with fakes do not prove real transactions, and JDBC integration tests do not prove emails were delivered to recipients.

### 7.1. Example of review-ready evidence description

```text
Feature: reserveOne()
Contract: Never grant above initialStock;
          each success decrements by one; stock stays non-negative.

Setup: Inventory(7), 20 tasks waiting at start barrier.
Required observations: 7 true, 13 false, remaining=0,
                       all tasks finish within timeout.
Scope: One Inventory object inside one JVM.
Limits: Does not verify multiple nodes or database.

Additional verification needed for production:
- Atomicity/constraints of database adapter.
- API retry/idempotency and concurrent requests.
- State and log observability on transaction failure.
```

This template is a **test design and expected conditions**, not a report claiming the example code was run. Real run reports must record code version, environment, run command, iteration count, outcomes, and relevant log paths.

## 8. Common misconceptions

| Misconception | Why insufficient | Better verification |
| --- | --- | --- |
| “Single-threaded test is green, so multithreaded is safe.” | Reads/writes can interleave | Test concurrent operations and invariants |
| “`volatile` makes every operation atomic.” | Check-then-act and `++` remain multi-step | Use synchronization/CAS/transactions per scope |
| “100 runs with zero errors means no races remain.” | Fixed repetitions cannot cover all interleavings | Combine sound design, reasoning, and contention tests |
| “Calling `close()` on happy path is enough.” | Exception paths can bypass cleanup | Test closing on both success and failure |
| “Checking return value is enough.” | Side effects may have occurred wrongly | Check state and outbound boundary commands |
| “Mock email succeeding proves user received it.” | Fake observes only send request | Integration tests and delivery status tracking |
| “Timeout means definite failure.” | Service may have committed | Reconcile by ID before retrying |
| “Transaction rollback undoes all side effects.” | HTTP/email calls sit outside DB transaction | Define scope and recovery mechanisms |
| “More threads is always better.” | Tests turn slow and noisy, losing focus | Pick enough threads for contention with sync barriers |

## 9. Applied exercise

**Context:** A course registration API has a 30-seat cap. Each student may register only once. The system uses a database, and after creating a registration emits an `EnrollmentCreated` event to send a confirmation email.

Failures to prepare for: two people racing for the last seat, one person clicking register twice, DB connection dropping at commit, publisher failing post-commit, email worker redelivering the same event, and application shutdown mid-request.

Complete on your own:

1. **Concurrency:** write at least three invariants covering capacity, unique registration, and success counts. Propose a test for two callers racing for the last seat. Why is `synchronized` inside a single service instance insufficient in multi-node deployments?
2. **Resources:** list owners and cleanup points for DB connections/transactions, event executors, and broker sockets. Write a failure-injection case verifying no connection leak when a transaction throws.
3. **Side effects:** build an outcome table for success, full class, invalid input, post-commit timeout, publish failure, and duplicate event delivery. For each, specify which side effects must **occur or not occur**.
4. **Idempotency:** choose where to store request IDs and processing status, how to handle two identical requests arriving simultaneously, and how to reconcile when commit outcome is uncertain.
5. **Test layering:** classify which tests may use fakes and which require real database/broker or integration environments. State what evidence remains missing after all unit tests pass.

**Self-check guide:** a unique constraint on `(course_id, student_id)` plus conditional seat updates inside a proper transaction protects data under contention; integration-test those constraints. Connections and transactions must clean up on errors too. If DB commits while event publishing fails, a pattern like transactional outbox records publish intent atomically and enables retries; consumers must handle duplicates. After timeouts, clients query status by request ID instead of creating a second registration with a new ID.

## 10. Key takeaways

- **Concurrency checks:** use controlled coordination and measure invariants across concurrent calls, rather than just running sequential code repeatedly hoping to hit a race.
- **Resource checks:** observe lifecycles and cleanup ownership on both happy and error paths.
- **Side-effect checks:** verify exact actions, counts, and preconditions at external boundaries.
- **Choose right test levels:** in-memory logic, real databases, external services, and recovery flows demand different kinds of evidence.
- **State evidence scope accurately:** green tests are valuable observations, not absolute proof that every interleaving and every infrastructure component is safe.

A reliable feature does more than **return right values when everything goes smoothly**. It upholds its promises when multiple actors act concurrently, when resources fail, and when side effects cross into other systems. That is what test evidence must proactively clarify.
