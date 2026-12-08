# Reviewing Data, State, Concurrency, and Resources When Relevant

A pull request adds a “Register” button for a class. On the normal path, the code works: a student clicks the button, the remaining seat count decreases, and a notification is sent. Seeing clear method names, neat formatting, and green unit tests, the reviewer approves. Yet after deployment, two students book the last seat simultaneously, a failing request still sends a success notification, and database connections are not returned to the pool when an operation throws an exception.

Such issues are hard to spot if you only read code line by line or inspect **the output of the success case**. In the **Code Review** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, this lesson teaches how to ask deliberate questions about **data, state, concurrency, and resource lifecycles**, so source code becomes increasingly **reliable, understandable, and easy to change**.

The key lies in **“when relevant.”** A pure function summing two numbers does not need reviews of DB connections, threads, and transactions. Conversely, a small change in payment processing or seat booking may require examining all of those boundaries, even if the diff is only a few lines.

## 1. Code Review Checks Contracts and Risks, Not Just Style

Code review answers the question: **does this change deliver what it promised and preserve critical properties when operating in a real system?**

Formatters, linters, compilers, and unit tests are helpful evidence, but they cannot replace reading and evaluating a change in context.

| Review Perspective | Core Question | When Is It Especially Important? |
| --- | --- | --- |
| **Data** | Where do values come from, when are they valid, and how are they represented and converted? | APIs, user input, money, time, DB mapping, external data |
| **State** | After success, failure, and retries, what state must be true? | Write operations, workflows, transactions, caches, queues |
| **Concurrency** | Which state or resources can two actors observe, edit, or contend over simultaneously? | Inventory, bookings, payments, counters, message handling |
| **Resources** | Who opens, who owns, and who closes or releases on error? | Files/streams, connections, sockets, threads, locks, transactions |
| **Side effects** | Are data written, external APIs called, events emitted, or notifications sent at the wrong time? | Any operation with I/O or effects on other systems |
| **Evidence** | Which tests and observations prove the critical contracts? | PRs changing rules, data, infrastructure, or error paths |

A good review does not need to comment on every brace or every cell in the table. It must **prioritize high-consequence scenarios** and clarify when existing evidence is insufficient.

### 1.1. Start from the Change and Affected Boundaries

Before diving into details, the reviewer should know:

1. What problem or requirement does the change address?
2. Where do old and new behaviors differ?
3. Which points receive untrusted data or change how data is interpreted?
4. Which components can mutate state?
5. Can multiple requests, threads, processes, or workers touch that data concurrently?
6. Are resources opened or external side effects triggered?
7. What needs protection via tests, contracts, or operational evidence?

If a PR only renames a private variable inside a pure calculation, several questions can be answered “not applicable.” If a PR adds a class-registration endpoint, nearly every question needs consideration.

## 2. Map the Data Before Judging the Logic

Many bugs live not in an `if` statement, but in **how values are interpreted**: a pre-discount amount used as a post-discount amount, UTC time interpreted as local time, a customer ID mistaken for an order ID, or a `null` field carrying two different meanings.

### 2.1. Trace Data from Source to Destination

Consider an order request:

```text
JSON from client
  → HTTP adapter: parse, validate data shape
  → Application service: business orchestration
  → Domain policy: compute with semantically typed values
  → Repository: persist data
  → Event publisher: announce outcome
```

Reviewing along this flow catches unit conversions, normalization, defaults, and lost information.

| Checkpoint | Question to Ask | Risk Example |
| --- | --- | --- |
| **Data source** | Client, DB, cache, message, or config? Is it trustworthy? | Trusting product prices sent by the client |
| **Type and domain** | Are negative, zero, huge, `null`, or empty strings valid? | Negative voucher increasing the total |
| **Units** | VND, cents, seconds, milliseconds, or days? | Confusing `timeoutSeconds` with `timeoutMillis` |
| **Meaning** | Pre/post discount, finalized price or provisional quote? | Evaluating free shipping on the wrong monetary amount |
| **Encoding/normalization** | Whitespace, Unicode, timezones, external codes? | Treating two IDs as identical without a rule |
| **Size limits** | Are payloads, lists, batches, or strings bounded? | Reading a huge file entirely into RAM |
| **Point in time** | Which snapshot does the value reflect? Can it change between steps? | Quoting with old voucher, finalizing with new voucher |
| **Update ownership** | Who is authorized to modify this value? | Two services updating the same balance |

**Good review question:** “Is `amountVnd` here pre-voucher or post-voucher? Which value does the free-shipping contract use, and do unit tests cover the exact threshold?” That checks semantics, not just variable renaming.

### 2.2. Java: Validate Data at Boundaries, Not Patching Everywhere

The illustrative policy takes amounts as whole VND integers. A Java 17 `record` can centralize validity conditions:

```java
package com.example.review;

import java.util.Objects;

public record QuoteRequest(
        long merchandiseSubtotalVnd,
        long voucherDiscountVnd,
        DeliverySpeed speed) {

    public QuoteRequest {
        Objects.requireNonNull(speed, "speed");

        if (merchandiseSubtotalVnd < 0
                || voucherDiscountVnd < 0
                || voucherDiscountVnd > merchandiseSubtotalVnd) {
            throw new IllegalArgumentException(
                    "invalid quote amounts");
        }
    }

    public enum DeliverySpeed {
        STANDARD, EXPRESS
    }
}
```

What is worth reviewing here is the **input contract**: non-negative voucher, not exceeding merchandise subtotal, delivery speed specified. Once a valid `QuoteRequest` exists, consumers can rely on those invariants instead of duplicating the same validation everywhere.

However, do not infer that this is all the validation needed. In a real system, **prices and promotions may need server-side verification**, never trusting a money field submitted by the client. Negative values and `null` are only part of a trustworthy data model.

### 2.3. Identify Meaningful Boundary Cases

For a business threshold of `500_000` VND, review should look for **499,999 / 500,000 / 500,001**. For a seat limit of `30`, ask about state at **0, 29, 30, 31** registrations, while clarifying whether the value checked is **before** or **after** writing.

Other boundary cases to select by risk:

- `null`, blank strings, empty arrays, or sets with duplicate elements.
- Negative numbers, zero, very large values, and `int`/`long` overflow.
- Timezone changes, month/year rollovers, expiration instants.
- Payloads near memory limits or API limits.
- Legacy data with a schema differing from the current version.
- Late-arriving, duplicate, or out-of-order data.

Do not write a giant list of boundary cases for every PR; choose **boundaries related to the conditions just changed**.

## 3. Reviewing State: Look After the Call, Not Just at the Return Value

A method can return `false` as tests expect yet still have subtracted inventory before rejecting. An API can report a timeout yet still have written successfully to the DB. Therefore, when mutable state exists, review must ask about **invariants, state transitions, and error-path postconditions**.

### 3.1. State Invariants as a Review Baseline

Suppose a simple seat pool has three quantities:

```text
capacity >= 0
available >= 0
held >= 0
available + held == capacity
```

Observing only `reserveOne() == true` does not tell the reviewer whether the total seat count was preserved properly. Tests should examine **remaining seats**, **count of successful calls**, and **the sum invariant**.

| Operation | Precondition | Success Postcondition | On Rejection |
| --- | --- | --- | --- |
| `hold(count)` | `count > 0` | `available -= count`; `held += count` | Insufficient seats: state unchanged |
| `release(count)` | `count > 0` and enough held seats | `available += count`; `held -= count` | Insufficient held seats: unchanged |
| `snapshot()` | Object exists validly | Returns consistent state | Does not mutate the pool |

This table is **an illustrative contract**. When reviewing a real system, verify whether operations support partial success, store owner IDs, enforce hold timeouts, and whether invariants hold within one instance or system-wide.

### 3.2. Inspect State Transition Tables in Workflows

Example order flow:

| Current State | Action | Next Valid State | What to Reject or Clarify |
| --- | --- | --- | --- |
| `DRAFT` | Confirm | `CONFIRMED` | Do not confirm when required data is missing |
| `CONFIRMED` | Start payment | `PAYMENT_PENDING` | Do not start twice for the same request ID |
| `PAYMENT_PENDING` | Confirmed payment success | `PAID` | Do not transition based on timeout alone |
| `PAYMENT_PENDING` | Confirmed payment decline | `PAYMENT_FAILED` | Distinguish declined from undetermined outcome |
| `PAID` | Refund per policy | `REFUND_PENDING` or specified state | Do not refund more than remaining refundable amount |
| `CANCELLED` | New payment request | Reject | Do not send charge requests violating contract |

A valuable review question could be: “If the payment gateway times out while the order is `PAYMENT_PENDING`, is this code transitioning to `PAYMENT_FAILED` without reconciling?” That checks **state semantics**.

### 3.3. Error Paths Must Preserve Promised Guarantees

For every mutating operation, inspect at least:

1. Failure **before modifying state**.
2. Failure **between two updates**.
3. Failure **after commit but before response**.
4. Failure in an **external system outside the transaction**.
5. Retries or duplicate handling after failure.

Not every system guarantees **all-or-nothing**. If partial results are permitted, the contract must specify which parts completed and how callers learn about them. If the system cannot confirm an outcome, an **UNKNOWN/PENDING** state may be more honest than asserting failure.

## 4. Reviewing Concurrency: Find Check-Then-Act and Atomic Scopes

Code that looks right sequentially can fail when two requests or two workers access state simultaneously.

### 4.1. Example with a Race Defect

```java
// Illustrates an anti-pattern: do not use in production.
final class UnsafeInventory {
    private volatile int available;

    UnsafeInventory(int available) {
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

Suppose `available = 1`. Two threads can both read 1 before either decrements. Both can return `true` even though only one slot existed. `volatile` helps visibility of fresh writes under Java memory rules, yet **does not make the sequence “read → check → decrement” atomic**.

One possible interleaving:

```text
Thread A: sees available = 1, passes condition.
Thread B: sees available = 1, passes condition.
Thread A: decrements and returns true.
Thread B: decrements and returns true.
Result: 2 successes for 1 initial slot.
```

The remaining count can end up as 0 or -1 depending on read/write scheduling of `--`. Thus **checking only that inventory is non-negative can still miss bugs** when both report success and one update is lost.

### 4.2. A Design Protecting Atomicity Within One JVM

For a single object inside **one Java process**, `AtomicInteger` and `compareAndSet` can be used:

```java
package com.example.review;

import java.util.concurrent.atomic.AtomicInteger;

public final class Inventory {
    private final AtomicInteger available;

    public Inventory(int initialQuantity) {
        if (initialQuantity < 0) {
            throw new IllegalArgumentException(
                    "initialQuantity must be non-negative");
        }
        this.available = new AtomicInteger(initialQuantity);
    }

    public boolean reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "quantity must be positive");
        }

        while (true) {
            int current = available.get();
            if (current < quantity) {
                return false;
            }
            if (available.compareAndSet(
                    current, current - quantity)) {
                return true;
            }
            // State changed; re-read before deciding.
        }
    }

    public int remaining() {
        return available.get();
    }
}
```

Points to check in review:

- **Invariant:** `remaining >= 0` given valid initial quantity.
- **Atomicity:** only one successful CAS can transition a specific `current` value to `current - quantity` when data has not changed.
- **Rejection path:** `current < quantity` returns `false` without updating.
- **Scope:** all threads access **the same `Inventory` object within the same JVM**.
- **Limitations:** does not solve shared inventory across multiple servers, does not store per-order identifiers, and does not ensure persistence.

### 4.3. Testing Two Requests Competing for the Last Slot

File `InventoryTest.java`, using JUnit 5:

```java
package com.example.review;

import static java.util.concurrent.TimeUnit.SECONDS;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.junit.jupiter.api.Test;

class InventoryTest {
    @Test
    void twoConcurrentRequestsCannotBothReserveLastSeat()
            throws Exception {

        Inventory inventory = new Inventory(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);

        try {
            Future<Boolean> first = executor.submit(() -> {
                ready.countDown();
                start.await();
                return inventory.reserve(1);
            });
            Future<Boolean> second = executor.submit(() -> {
                ready.countDown();
                start.await();
                return inventory.reserve(1);
            });

            assertTrue(ready.await(5, SECONDS));
            start.countDown();

            List<Boolean> results = List.of(
                    first.get(5, SECONDS),
                    second.get(5, SECONDS));

            long successes = results.stream()
                    .filter(Boolean::booleanValue)
                    .count();

            assertEquals(1L, successes);
            assertEquals(0, inventory.remaining());
        } finally {
            // Do not leave tasks waiting forever if an assertion fails.
            start.countDown();
            executor.shutdownNow();
            executor.awaitTermination(5, SECONDS);
        }
    }
}
```

`CountDownLatch` creates a controlled starting point, increasing contention likelihood, yet **does not guarantee the two calls execute in the exact same nanosecond**. One green run does not prove every interleaving was checked. CAS reasoning, diverse contention scenarios, and tests at real data boundaries complement one another.

For hard-to-reproduce race bugs, reviews can request tests with multiple workers, controlled repeated runs, checks on success counts, and checks on post-processing state. **Do not simply increase `Thread.sleep(...)`** hoping code runs “more concurrently.”

### 4.4. Valuable Concurrency Review Questions

| Question | What to Look For in Code and Tests |
| --- | --- |
| Who owns shared state? | Instance, singleton, DB, cache, broker, or external service? |
| Are there non-atomic multi-step operations? | `exists → insert`, `read → update`, `check → charge` |
| What does the lock/CAS/transaction protect? | Every relevant write path, or only one of the paths? |
| Are there invariants spanning multiple records? | Capacity, balance, uniqueness, order status |
| Is there a deadlock risk? | Multiple locks acquired in different orders, locks held across network calls |
| Could retries cause duplicate side effects? | Idempotency keys, durable recording, deduplication |
| Is ordered event handling required? | Versions, sequences, or state-transition checks |
| Do tests create contention at the right boundary? | Two real requests on the same DB vs. two threads on a fake |

## 5. Checking Concurrency in Databases and Across Multiple Processes

`synchronized` and `AtomicInteger` in Java do not protect two different instances writing to the same database. For example, two nodes running together:

```text
Node A: SELECT remaining = 1
Node B: SELECT remaining = 1
Node A: INSERT enrollment
Node B: INSERT enrollment
```

If each node checks and then writes independently, enrollments can exceed capacity. Reviews must inspect **atomicity where data is owned**, not merely an in-app lock.

An illustrative SQL approach:

```sql
-- Execute inside a transaction appropriate for the DBMS:
UPDATE course_capacity
SET remaining = remaining - 1
WHERE course_id = :courseId
  AND remaining > 0;

-- Insert enrollment only when exactly 1 row was updated.
-- INSERT enrollment belongs to the same transaction.
-- UNIQUE(course_id, student_id) prevents duplicate enrollments.
-- If INSERT fails, roll back decrementing remaining as well.
```

This is **not yet a complete SQL program**; transaction boundaries, isolation, updated row counts, unique constraints, error mapping, and data types must be checked. Not every DBMS shares identical syntax or concurrency behavior.

Reviewers should ask:

- Are decrementing seats and creating the enrollment record in the **same transaction**?
- If a student submits registration twice, does the unique constraint protect **two concurrently arriving requests**?
- If `INSERT` fails after `UPDATE`, does the transaction roll back?
- If commit succeeds but the response is lost, which **request identifier** can the client use to query status?
- Are there integration tests against a **real adapter/DB** instead of only a fake repository?

**Correctness of an operation on one Java object does not imply correctness of a multi-node system.** Protection boundaries must match where data and transactions actually live.

## 6. Reviewing Resources: Look Beyond the Success Path

When code uses files, JDBC connections, sockets, locks, or executors, reviewers need to know **who owns the resource** and **which path releases it**. Leaks may not show up in a short unit test yet exhaust connections, file descriptors, or threads in long-running services.

### 6.1. Error-Prone Writing Style That Leaks

```java
// Illustrative anti-pattern; dataSource and query are assumed available.
Connection connection = dataSource.getConnection();
PreparedStatement statement = connection.prepareStatement(query);
ResultSet rows = statement.executeQuery();

while (rows.next()) {
    process(rows);
}

rows.close();
statement.close();
connection.close();
```

If `executeQuery()`, `process(rows)`, or even `rows.close()` throws an exception, subsequent close calls may be skipped. This snippet also leaves unclear **who owns the connection** and whether it belongs to an externally managed transaction.

### 6.2. Java: Managing Resources with try-with-resources

A pattern when the method **owns the connection**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class CourseReader {
    private final DataSource dataSource;

    public CourseReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long countCourses() throws SQLException {
        String sql = "SELECT COUNT(*) FROM courses";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql);
             ResultSet rows = statement.executeQuery()) {

            if (!rows.next()) {
                throw new SQLException("count query returned no row");
            }
            return rows.getLong(1);
        }
    }
}
```

This is a **self-contained JDBC example of resource lifecycles**, assuming the `courses` table exists and connection permissions are configured. `try-with-resources` closes resources in reverse order of declaration upon exiting the block, even if code inside throws an exception. For pooled connections, `close()` typically returns the connection to the pool per `DataSource` implementation, rather than closing the physical socket.

**Do not apply mechanically:** if a connection is passed in from an outer transaction, a data-reading method that is **not the owner** may not be permitted to close that connection. Reviews must clarify **ownership**, not just grep for `close`.

### 6.3. Other Resources Requiring Matching Release Mechanisms

| Resource | Common Mechanism | What to Check on Error Paths |
| --- | --- | --- |
| `InputStream` / `OutputStream` | `try-with-resources` if stream is owned | Closed when read/write throws? Accidentally closing caller-owned stream? |
| JDBC `Connection`/`Statement`/`ResultSet` | `try-with-resources` and clear transaction management | Returned to pool? Who owns commit/rollback? |
| `Lock` | `lock()` and `unlock()` in `finally` | Could an exception leave the lock held? |
| `ExecutorService` | `shutdown()`, await/cancel per policy | Are queued tasks drained/released? Is interruption handled? |
| Temp files | Delete per defined lifecycle | On failure, are leftover files or sensitive data left behind? |
| HTTP client/socket | Timeouts, close per API and ownership | Could connection resources be held indefinitely? |
| Transaction | Commit/rollback per contract | Can partial updates commit or miss rollback? |

For locks:

```java
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

This snippet assumes `lock` is a `java.util.concurrent.locks.Lock` and `updateSharedState()` exists. It illustrates one boundary: **every exit from the guarded region must release the lock**. If the method makes network calls inside the lock, review should ask whether the lock is held too long or causes contention.

### 6.4. Testing Resource Closure on Failure

A small example decoupled from JDBC to test an `OutputStream` lifecycle:

```java
package com.example.review;

import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import java.util.function.Supplier;

public final class AuditWriter {
    private final Supplier<OutputStream> streamFactory;

    public AuditWriter(Supplier<OutputStream> streamFactory) {
        this.streamFactory =
                Objects.requireNonNull(streamFactory, "streamFactory");
    }

    public void write(String event) throws IOException {
        Objects.requireNonNull(event, "event");
        try (OutputStream stream = Objects.requireNonNull(
                streamFactory.get(), "stream")) {
            stream.write(event.getBytes(StandardCharsets.UTF_8));
        }
    }
}
```

Test file `AuditWriterTest.java`, JUnit 5:

```java
package com.example.review;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.io.OutputStream;
import org.junit.jupiter.api.Test;

class AuditWriterTest {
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
    void closesOwnedStreamWhenWritingFails() {
        FailingStream stream = new FailingStream();
        AuditWriter writer = new AuditWriter(() -> stream);

        assertThrows(IOException.class,
                () -> writer.write("ENROLLMENT_CREATED"));
        assertTrue(stream.closed);
    }
}
```

This is **local** evidence: when `write()` throws `IOException`, `close()` is still invoked on the stream owned by `AuditWriter`. It does not itself prove real file closure, connection pools, or OS-level resource release across all systems. If risk is high, add integration tests and monitor open connections/file descriptors over time.

## 7. Side Effects and Retries Must Be Reviewed Alongside State

Sending events, emails, or payment commands are **side effects**, not merely method calls. This raises questions about **ordering**, **multiplicity**, **when confirmation is valid**, and **post-failure recovery**.

An illustrative registration flow:

```mermaid
flowchart TD
    A["Receive registration request"] --> B["Validate data and permissions"]
    B --> C{"Valid?"}
    C -- "No" --> D["Reject, create no registration"]
    C -- "Yes" --> E["Same transaction: reserve seat, create record and outbox"]
    E --> F{"Commit succeeded?"}
    F -- "No" --> G["Rollback / outcome per known state"]
    F -- "Yes" --> H["Worker reads committed publish intent in outbox"]
    H --> I["Publisher sends event / retries"]
    I --> J["Consumer processes by eventId"]
```

This is a **conceptual diagram** using the **transactional outbox** pattern: the registration record and the event-publish intent record are written in the **same transaction**; the worker publishes only after the transaction commits. This avoids the dangerous gap of “commit order then write publish intent” where a process could crash between steps. It **does not automatically guarantee events are delivered only once**: the publisher might resend after a lost ACK, so consumers must deduplicate per contract.

### 7.1. What to Review When Responses Are Lost?

| Incident | Common Mistake | Right Review Question |
| --- | --- | --- |
| Client timeout after commit | Assuming order was definitely not created | Is there a `requestId` to query outcome? |
| Publisher loses ACK | Republishing and creating duplicate side effects | Does consumer recognize `eventId` and deduplicate? |
| Email fails after successful enrollment | Canceling order just because email failed | What is the retry contract and notification state? |
| Two requests share `requestId` | Checking “already exists?” in two separate steps | Is recording ID and outcome atomic? |
| Calling payment after rejecting order | Testing only returned error code | Do tests verify **no charge command was sent**? |

**Idempotency** must be defined around the side effects to avoid duplicating and the identifier scope, not merely from the name of a `requestId` parameter. Clarify how long keys persist, how mismatched payloads for the same key are handled, and what result is returned when two identical requests arrive concurrently.

### 7.2. Testing Interactions When They Are Part of the Contract

Verifying “helper `validate()` was called exactly once” usually hardcodes internal structure. Conversely, verifying “when enrollment is rejected, **no success notification is sent**” can be a vital behavioral test. When needed, use a **recording fake** at the notification port to capture requested dispatches.

Even if a test with a fake passes, it does not prove the real message broker handles redelivery or that the real consumer deduplicates properly. Testing levels must match the **boundaries and failure modes** under review.

## 8. Reviewing a Class-Registration PR by Risk

Suppose a PR adds `POST /enrollments` with hypothetical requirements:

- A class holds at most 30 seats.
- Each student can have at most one valid enrollment in the class.
- When eligible, create the enrollment and decrement remaining seats by one.
- When full or data is invalid, create no record.
- Once enrollment is recorded successfully, trigger confirmation notification.
- The system runs multiple application instances sharing a database.

### 8.1. Build a Verification Map Before Approving

| Risk | What Must Hold | Evidence to Request |
| --- | --- | --- |
| Invalid or missing class/student ID | No contract-violating enrollment saved | Invalid-input tests, HTTP contract |
| Class full | Do not decrement `remaining`, create no enrollment | Unit + integration tests for rejection path |
| Two people compete for last seat | Total successes do not exceed capacity | Concurrent integration test on real DB |
| One person submits twice | No two duplicate records | Unique constraint, concurrency and retry tests |
| Error after decrementing seat | Do not commit half-baked state | Transaction integration test, failure injection |
| Event dispatch fails | Do not lose committed notification intent | Outbox/publisher retry tests per design |
| Consumer processes repeatedly | Do not send duplicate notifications against contract | Deduplication tests with same event ID |
| Connection/worker unreleased | No resource buildup after errors | Cleanup tests and pool/thread observation |
| HTTP schema change | Clients receive right fields, status codes, meanings | Contract tests |

**Not every row needs a brand-new test in a single PR.** Existing tests can be reused, yet reviewers must know **which evidence protects which risk** and which gaps are acceptable within scope.

### 8.2. Review Order for a Multi-Layer Diff

1. **Read change description and contract:** on success/rejection, what do clients observe?
2. **Trace data:** where do `courseId`, `studentId`, `requestId`, and capacity come from, and how are they validated?
3. **Identify state owner:** DB or memory inside each instance?
4. **Look for non-atomic points:** check-then-write, decrement capacity then insert enrollment.
5. **Inspect transaction boundaries:** does commit/rollback encompass all data invariants?
6. **Inspect external side effects:** are events sent before or after commit, and is there outbox/retry?
7. **Check cleanup:** do connections, locks, executors, and files have clear lifecycles on error paths?
8. **Compare tests and limits:** which fake unit tests suffice, and which integration tests cannot be substituted?
9. **Leave actionable comments:** describe risk, scenario, and suggested proof criteria.

### 8.3. Choosing Priority Levels for Comments

| Severity | Example | How to Handle |
| --- | --- | --- |
| **Blocker — risks breaking key contract** | Two requests can book the same last seat; double charging | Require fix or convincing evidence before merge |
| **Needs addressing or alignment** | Unclear post-timeout outcome; missing rollback test | Clarify contract, add tests, or document decision |
| **Improvement suggestion** | Name `data` does not show it is pre-voucher price | Suggest meaningful naming balanced against PR scope |
| **Style nit** | Whitespace, line breaks per standard | Prefer automated formatters; avoid wasting review time |

**Prioritize comments by impact**, not by which brace placement a reviewer prefers. If the team has automated naming/formatting rules, let tools handle repetitive checks.

## 9. Writing Grounded, Actionable Review Comments

Good comments typically include **problem location + failure scenario + consequence + verification or fix suggestion**. Avoid overclaiming when information is incomplete.

**Example 1 — Data**

> This compares the threshold against `merchandiseSubtotalVnd`. Does the free-shipping policy apply to the **post-voucher** amount or pre-voucher amount? If post-discount, a 600,000 VND order with a 100,001 VND voucher should incur a fee. Can we add a test for this case and the 500,000 VND mark?

**Example 2 — Concurrency**

> Two requests can both read `remaining = 1` before updating. What mechanism in the database prevents both from creating an enrollment? I suggest a conditional update in the same transaction as `INSERT` plus an integration test with two requests competing for the last seat.

**Example 3 — Resources**

> `connection.close()` sits after `executeQuery()`. If the query throws `SQLException`, will the connection return to the pool? Could we use `try-with-resources` if this method owns the connection, or clarify where transaction/cleanup is managed?

**Example 4 — State and side effects**

> When the publisher times out after commit, this returns “enrollment failed” even though the DB may already have created the record. Does the client have a way to query via `requestId`? We should distinguish a rejected outcome from an unknown outcome and verify retries do not create another enrollment.

These comments focus on **failure possibilities and how to prove them**, without labeling the code author. Reviewers can ask questions when contracts are unclear rather than assuming the current design is definitely wrong.

### 9.1. When the Author Has a Different Solution

Do not force a single technique if multiple ways satisfy the same contract. For instance, if the reviewer suggests CAS while the author proves a DB transaction protects the invariant at the right boundary, evaluate **actual guarantees, scope, and tests**, not merely whether the suggested technique was used.

## 10. What Evidence Closes a Review?

A risk comment should have **closing criteria**. For example:

| Comment | Evidence Closing the Comment |
| --- | --- |
| Threshold compares wrong amount | Confirmed spec; tests at 499,999/500,000/500,001 and with voucher |
| Capacity can be exceeded | Constraints/transactions or atomic update, passing concurrent integration test |
| Connection could leak | Lifecycle fixed and exception-path test added; pool config understood |
| Timeout could be treated as decline | UNKNOWN state contract, idempotency, and reconciliation test |
| Event emitted before commit | Suitable design, rollback test, and redelivery mechanism |
| Change might break schema | Confirmed contract tests or migration/versioning |

Not every case requires **adding another tool**. Sometimes what is needed most is clarifying a business rule, writing one accurate test case, or identifying who owns state.

### 10.1. What Do Green Tests Prove?

- Unit tests with fakes prove rules **inside the fake model** and for the data range executed.
- Integration tests with a real DB can check constraints, transactions, and adapter behavior under the tested config.
- Contract tests protect published schemas/semantics at API boundaries.
- Concurrency tests observe some execution schedules, not all possible interleavings.
- Load/soak tests provide evidence on resources and performance under specific workloads.

A green test suite **does not automatically prove every production scenario is safe**. Yet combining invariant reasoning, real-boundary checks, and risk-driven tests builds grounded confidence far better than reading a coverage number alone.

## 11. Misconceptions That Cause Reviews to Miss Risks

| Misconception | Why It Is Insufficient | Better Mindset |
| --- | --- | --- |
| “This function is only ten lines so it's safe.” | One write or timeout can have major consequences | Look at contracts and boundaries, not just length |
| “Validation already exists on the client.” | The client is not the sole trusted data source | Validate at the server boundary owning the rules |
| “`volatile` eliminates all race conditions.” | Check-then-act is not atomic | Identify operations and synchronization scope |
| “With `synchronized`, the DB is safe across nodes.” | Java locks only protect matching scope inside one JVM | Guard at the DB/service owning the data |
| “Throwing an exception automatically rolls back the transaction.” | Depends on configuration, transaction scope, and error handling | Confirm commit/rollback via integration tests |
| “`close()` on the success path is enough.” | Exceptions can skip subsequent statements | Use proper resource management and test error paths |
| “Timeout means not executed.” | External service may already have committed | Idempotency, reconciliation, and unknown states |
| “Mock called once means the system is right.” | Mocks may only confirm a pre-scripted scenario | Check states and contract-defined side effects |
| “Every review must check DB and multithreading.” | Adds noise to pure I/O-free calculations | Pick questions by risk and scope of change |
| “Green unit tests prove the real repository is right.” | Fakes do not simulate all DB properties | Integration tests at real boundaries |
| “A vague comment is good enough.” | Fails to point out scenario, consequence, and fix criteria | Write comments backed by evidence and concrete scenarios |

## 12. A Short Checklist for Reviewing Pull Requests

Use the groups below as **question prompts**. Do not check “yes” for every group if that risk is absent from the change.

### Data

- Where does input come from? Are valid domains and size limits checked?
- Are units, timestamps, normalization states, and `null`/empty meanings clear?
- Do fields change meaning across HTTP, domain, and database?
- Are there boundary cases, huge values, or legacy data to test?
- Could sensitive data be logged or returned unintentionally?

### State

- Which invariants must hold after success and rejection?
- Which state transitions are valid or invalid?
- On errors mid-way through multiple steps, can the system end up in a half-done state?
- Can **success**, **definite rejection**, and **undetermined outcome** be distinguished?
- Is a version/snapshot needed when data changes over time?

### Concurrency

- Is state shared across requests/threads/processes/nodes?
- Which operations must be atomic? Is there check-then-act or lost update?
- Do locks/transactions/CAS cover all invariants and all update paths?
- Are seat limits, uniqueness, or balances enforced by DB constraints?
- Are retries, duplicate events, and repeated processing accounted for?

### Resources and Side Effects

- Who owns connections, streams, locks, and executors? Is there cleanup on error?
- Are locks held while calling external services or waiting too long?
- Do DB writes and event publishing need an outbox or recovery mechanism?
- Can a rejected operation still send payment commands or emails against contract?
- On shutdown or timeout, how are resources and incomplete work handled?

### Evidence and Decisions

- Are there tests for changed rules, boundaries, errors, and post-error state?
- Which tests must use a real DB/broker/adapter instead of a fake?
- If tests are missing, has the team explained scope and residual risks clearly?
- Do reviewer comments identify scenarios, impacts, and verification methods?

## 13. Applied Exercise: Reviewing an Order-Payment PR

**Context:** a ticketing system exposes `POST /orders`. An event goes on sale with 100 tickets. The API receives `eventId`, `customerId`, `quantity`, and `requestId`. After creating the order, the system calls the payment gateway and publishes `OrderPaid` once payment success is proven.

The new PR contains the following processing steps (pseudocode):

```text
if (quantity <= 0) reject();

remaining = repository.getRemaining(eventId);
if (remaining >= quantity) {
    repository.setRemaining(eventId, remaining - quantity);
    orderId = repository.insertOrder(customerId, eventId, quantity);
    paymentGateway.charge(orderId, price * quantity);
    eventPublisher.publish(OrderPaid(orderId));
    return SUCCESS;
}
return SOLD_OUT;
```

**Tasks:**

1. **Review data:** list at least six questions about `quantity`, `price`, currency units, `eventId`, `customerId`, client data, multiplication overflow, and per-order ticket limits.
2. **Review state:** state three invariants for ticket counts, orders, and payments; build a post-error state matrix for a failure at each operation.
3. **Review concurrency:** describe a scenario where two requests buy the last tickets simultaneously. Propose an atomic database mechanism and an integration test confirming no overselling.
4. **Review idempotency:** the client times out after payment is captured. How is `requestId` used to prevent double charging? When is reconciliation needed instead of immediately returning “payment failed”?
5. **Review resources:** where are transactions, connections, locks, or threads requiring management? What must be released if publisher or gateway throws an exception?
6. **Review side effects:** why is publishing `OrderPaid` right after calling `charge` not necessarily right if the payment gateway returns `PENDING`? What must an outbox design or reconciliation workflow protect?
7. **Write three review comments:** one blocker on atomicity, one on payment state after timeout, and one suggestion on readability, each with a scenario and verification criteria.
8. **Choose tests:** classify at least two unit tests, three integration/contract tests, and one failure-injection test, stating what each test does not yet prove.

**Self-check guidance:** prices and purchase permissions must be verified server-side; `price * quantity` can overflow and needs an appropriate money representation. `getRemaining → setRemaining` is a race-prone check-then-act requiring a conditional update/transaction or equivalent guard. Recording the order and reserving tickets must preserve invariants in the right transaction. Payment is an external side effect outside the DB; timeout does not prove no charge occurred. `OrderPaid` should only be published once payment status is confirmed per contract, with durable recording, retries, and deduplication. Test evidence must cover failures, concurrency, and resources—not only mock call counts.

## 14. Key Takeaways

- **Review by risk:** data, state, concurrency, and resources when the change actually touches those boundaries.
- **Follow the data:** understand source, meaning, units, valid domain, and conversions before evaluating formulas.
- **Inspect postconditions and invariants:** a right return value is insufficient if post-error state or side effects are wrong.
- **Question atomicity where data is owned:** JVM locks do not protect transactions across multiple nodes.
- **Manage resources by ownership:** error and timeout paths must have clear cleanup, not only success paths.
- **Distinguish rejection from unknown outcome:** retries, idempotency, and reconciliation are part of the contract whenever I/O is involved.
- **Anchor comments in evidence:** state the failure scenario, impact, and test or mechanism to verify.
- **Avoid mechanical checklists:** a pure function and a payment workflow do not need the same review depth.

Code review is valuable not because reviewers find lots of naming flaws or lines to rewrite. Its value lies in identifying **what can break under real data, real state, real contention, and real failure paths**, and then helping the team supply the right contracts and evidence to change code safely.
