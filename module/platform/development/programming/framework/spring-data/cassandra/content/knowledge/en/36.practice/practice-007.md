# Simulating Two Competing Seat-Hold Requests with LWT

In a ticketing system, two users can click **Hold seat A12** almost simultaneously. If the application merely reads the seat state and writes with `Repository.save(...)`, both requests might see the seat available and both report success. This practice uses Apache Cassandra's **Lightweight Transaction (LWT)** to simulate that exact race condition and verify that **only one request wins the same seat**.

This exercise belongs to the **Practice** chapter of `SPRING_DATA_CASSANDRA`. We will use CQL, a `CqlSession` managed by Spring Boot/Spring Data Cassandra, a JUnit 5 test with two concurrent threads, and verification queries. Through this, learners practice query-driven partition key design, distinguishing regular consistency from *serial consistency*, handling `[applied]` results, controlling retries, and observing LWT costs in a distributed data store.

## 1. Objectives and Expected Outcomes

After completing this exercise, you must be able to prove the following:

1. Given two requests with **different `request_id`s** attempting to hold **one** `(show_id, seat_id)` pair, only **one** request receives `[applied] = true`.
2. The other request receives `[applied] = false`; "hold succeeded" must never be returned to both.
3. The Cassandra table ultimately contains only **one owner** for the seat, matching the winning request's `request_id` and `user_id`.
4. Retrying **the same request** does not create a second owner; the application knows how to distinguish *already held previously by this request* from *seat already held by someone else*.
5. Can explain why `SELECT` followed by regular `INSERT`, `ALLOW FILTERING`, `LOCAL_QUORUM`, or `Repository.save(...)` alone **cannot replace** an LWT condition.

**Exercise scope:** each seat is held by a single record; payment, atomic multi-seat reservations, and automatic expiration are not yet implemented. The advanced section explains adding TTL/expiration and the risks that must be addressed before production use.

## 2. Why Is LWT Needed When Two Requests Compete?

Suppose you implement a check-then-write approach:

```text
Request A: SELECT seat A12 -> no record yet
Request B: SELECT seat A12 -> no record yet
Request A: INSERT owner A -> succeeds
Request B: INSERT owner B -> succeeds
```

In Cassandra, a normal `INSERT` has *upsert* semantics: if the primary key matches, values can overwrite each other by timestamp; both callers can still think they succeeded in holding the seat. Raising consistency levels on two separate statements **does not** create an atomic check-and-write.

LWT provides a conditional **compare-and-set** (CAS) operation:

```sql
INSERT INTO practice_lwt.seat_holds_by_show_and_seat
    (show_id, seat_id, request_id, user_id, held_at)
VALUES (?, ?, ?, ?, ?)
IF NOT EXISTS;
```

For **the same primary key**, Cassandra coordinates conditional queries using the Paxos consensus protocol. When only two requests compete for the same seat and both complete normally, **one request is applied**, while the other receives a result indicating the condition was not met. LWT is generally more expensive than unconditional writes because it requires extra round-trips among replicas; use it only when contention semantics genuinely require it.

```mermaid
sequenceDiagram
    participant A as Request A
    participant C as Cassandra (same seat key)
    participant B as Request B
    par Two competing requests
        A->>C: INSERT ... IF NOT EXISTS (request A)
    and
        B->>C: INSERT ... IF NOT EXISTS (request B)
    end
    Note over C: LWT arbitrates one winning value
    C-->>A: [applied] = true or false
    C-->>B: [applied] = false or true
    Note over A,B: Exactly one true barring errors/other actors
```

**Do not try to predict whether A or B wins.** Thread scheduling, driver timing, network latency, and coordinator state do not enforce a fixed order that tests can rely on.

## 3. Preparing the Practice Environment

Suggested environment:

| Component | Purpose |
| --- | --- |
| Apache Cassandra 4.x / compatible | Executes CQL and LWT on a real database. |
| Java 17+, Spring Boot 3.x, Spring Data Cassandra | Builds the application and injects a configured `CqlSession`. |
| Cassandra Java Driver 4.x | Sets consistency levels and reads conditional results. |
| JUnit 5 | Runs tests simulating two competing requests. |
| Docker / Testcontainers or test cluster | Runs Cassandra isolated from production. |

Quick setup with a Cassandra container for practice:

```bash
docker run --name cassandra-lwt-practice -p 9042:9042 -d cassandra:4.1

# Once the node is ready for connections:
docker exec -it cassandra-lwt-practice cqlsh
```

The container can take some time to start; if `cqlsh` cannot connect yet, check container status/logs rather than blaming the CQL right away. On machines using Testcontainers, the framework can manage container lifecycle; importantly, **DDL must run before Spring creates a session bound to a non-existent keyspace**.

Before creating the keyspace, check the actual datacenter name:

```sql
SELECT data_center FROM system.local;
```

Subsequent examples assume the datacenter name is `datacenter1`. If your node returns a different name, replace `datacenter1` **consistently** across `CREATE KEYSPACE`, driver configuration, and test setup. Never use production keyspaces or accounts for practice exercises.

## 4. Creating the Keyspace and Table Around the Contention Key

Run in `cqlsh` using an account with schema creation privileges:

```sql
CREATE KEYSPACE IF NOT EXISTS practice_lwt
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'datacenter1': 1
};

CREATE TABLE IF NOT EXISTS practice_lwt.seat_holds_by_show_and_seat (
    show_id uuid,
    seat_id text,
    request_id uuid,
    user_id uuid,
    held_at timestamp,
    PRIMARY KEY ((show_id, seat_id))
);
```

This creates **one partition per seat per show**, with exactly one row identified by `(show_id, seat_id)`. Because two requests for the same seat share the exact same key, they contend on the same `IF NOT EXISTS` condition. Choosing the wrong key—such as adding `request_id` to the primary key—gives each request **a different key**, allowing both to succeed; LWT would then fail to protect seat uniqueness.

| Column | Role | Rule |
| --- | --- | --- |
| `show_id` | Show identifier | Part of partition key. |
| `seat_id` | Seat code within show | Part of partition key; must be canonicalized (`A12` differs from `a12`). |
| `request_id` | Unique, stable ID for the hold intent | Used for reconciliation on timeout/retry. |
| `user_id` | Requester identity | Attribute of the winning hold. |
| `held_at` | Time hold was recorded | For display/inspection; does not auto-expire rows. |

This key serves the exact access path *check one seat in one show*. If you need to list **all seats** of a show, the application may require a separate read table or different design; never pick one huge partition just to share across every query.

`IF NOT EXISTS` in DDL avoids errors if the table already exists, but **does not verify** whether an existing table has the right primary key. When practicing for the first time, use a fresh keyspace; if reusing one, inspect the actual schema before running tests.

## 5. Testing LWT Manually Before Writing Java

Use a sample seat and two distinct requests:

```sql
-- Request A: hold seat A12 in the sample show.
INSERT INTO practice_lwt.seat_holds_by_show_and_seat
    (show_id, seat_id, request_id, user_id, held_at)
VALUES (
    4ec9db10-1aa5-4b1d-aeba-9c9476eb54d5,
    'A12',
    1269719e-9c12-414a-8454-6381a51c16c4,
    a9352a53-b92f-40cd-bb52-b569fd41cc7d,
    '2026-11-25T08:00:00Z'
)
IF NOT EXISTS;

-- Request B: same seat key, different owner.
INSERT INTO practice_lwt.seat_holds_by_show_and_seat
    (show_id, seat_id, request_id, user_id, held_at)
VALUES (
    4ec9db10-1aa5-4b1d-aeba-9c9476eb54d5,
    'A12',
    3865a602-d2e0-4df8-9915-e50e5a6c4e2f,
    cd6ea90c-aa93-4e65-aa94-af78aab30dc7,
    '2026-11-25T08:00:01Z'
)
IF NOT EXISTS;
```

When run **sequentially** as shown, A normally receives:

```text
 [applied]
-----------
      True
```

B receives `[applied] = False` along with the existing row details. This verifies syntax and key design. It is **not yet** a concurrency race test; the JUnit section below synchronizes two requests waiting on a start signal.

Read final state:

```sql
SELECT show_id, seat_id, request_id, user_id, held_at
FROM practice_lwt.seat_holds_by_show_and_seat
WHERE show_id = 4ec9db10-1aa5-4b1d-aeba-9c9476eb54d5
  AND seat_id = 'A12';
```

The query must return one row with A's `request_id`. To repeat the manual step, delete **this specific key** or pick a new `show_id`. Never `TRUNCATE` if other test suites share the table.

## 6. Configuring Spring Data Cassandra Connection

With Spring Boot 3.x, an example `application.yml` for a local setup:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: practice_lwt
```

Add Spring Data Cassandra, JUnit 5, and compatible driver dependencies via your project's Spring Boot dependency management. If the cluster enables authentication/TLS, supply credentials and TLS settings from an appropriate secret source; the local example assumes the lab cluster accepts this connection.

`CqlSession` is the Java Driver interface underlying Spring Data Cassandra; you can inject the Spring-managed session directly. We use `CqlSession` directly in the LWT step so `IF NOT EXISTS`, consistency levels, and `[applied]` results are explicit, and we do not accidentally trigger a **regular upsert** via `Repository.save(...)`. Entity mapping and `CassandraTemplate` remain useful for unconditional CRUD paths, but seat-hold code must preserve CAS semantics.

## 7. Writing the Conditional Seat-Hold Service

Example with Java 17, Spring Boot 3.x, and Cassandra Java Driver 4.x:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.time.Instant;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class SeatHoldService {
    private final CqlSession session;

    public SeatHoldService(CqlSession session) {
        this.session = session;
    }

    public HoldAttempt tryHold(UUID showId, String seatId,
                               UUID requestId, UUID userId) {
        SimpleStatement statement = SimpleStatement.builder("""
                INSERT INTO seat_holds_by_show_and_seat
                    (show_id, seat_id, request_id, user_id, held_at)
                VALUES (?, ?, ?, ?, ?) IF NOT EXISTS
                """)
            .addPositionalValues(showId, seatId, requestId,
                                 userId, Instant.now())
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
            .setIdempotent(false)
            .build();

        Row result = session.execute(statement).one();
        if (result == null) {
            throw new IllegalStateException("LWT returned no result");
        }

        boolean applied = result.getBoolean("[applied]");
        return new HoldAttempt(applied, requestId, userId);
    }

    public record HoldAttempt(boolean applied, UUID requestId, UUID userId) {}
}
```

Key decisions to understand:

- **`IF NOT EXISTS`** is the contention condition; two normal `INSERT`s offer no comparable guarantee.
- **`[applied]`** is the CAS outcome: `true` means the conditional mutation was applied; `false` means the condition was not satisfied when evaluated. It **does not simply map 1:1 to HTTP 200 or 409**; the service layer must interpret it according to business rules.
- **`LOCAL_QUORUM`** is the normal write consistency after the condition passes; **`LOCAL_SERIAL`** governs the conditional Paxos consensus phase within the local datacenter. These two levels govern different phases of an LWT.
- **`setIdempotent(false)`** prevents the driver from speculatively or automatically retrying duplicate sends as safe unconditional writes. Conditional statements can return different `[applied]` values on retries, so handle timeouts and retries explicitly at the business layer.
- **`request_id`** is generated **once per hold intent** and kept stable across retries of the same intent; never generate a new ID on each retry of the same request.
- **`Instant.now()`** illustrates the write timestamp; if inputs must remain immutable across retries, pass a fixed `heldAt` alongside the request. Here, an already-held row is not overwritten by a retry anyway.

On a local single-datacenter cluster with RF = 1, `LOCAL_QUORUM` works but does not exercise the cost and fault tolerance of an RF = 3 cluster. When serving competing LWT writes across **multiple datacenters**, re-evaluate `LOCAL_SERIAL` vs. `SERIAL` and request routing architecture; never assume a local setup guarantees global consensus as required by production.

## 8. Test Simulating Two Real Competing Threads

Create an integration test with `@SpringBootTest`. The test assumes the keyspace/table from section 4 **already exists** and Spring can connect. Both tasks use the same `showId`/`seatId`, while each uses a distinct `requestId` and `userId`. `CountDownLatch` helps them **get ready before receiving a simultaneous start signal**.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class SeatHoldConcurrencyTest {
    @Autowired SeatHoldService holds;
    @Autowired CqlSession session;

    @Test
    void twoRequestsForSameSeatHaveExactlyOneWinner() throws Exception {
        // Random key so the test does not depend on previous runs.
        UUID showId = UUID.randomUUID();
        String seatId = "A12";
        UUID requestA = UUID.randomUUID();
        UUID requestB = UUID.randomUUID();
        UUID userA = UUID.randomUUID();
        UUID userB = UUID.randomUUID();

        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        Callable<SeatHoldService.HoldAttempt> taskA = () -> {
            ready.countDown();
            if (!start.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Task A did not receive start signal");
            }
            return holds.tryHold(showId, seatId, requestA, userA);
        };

        Callable<SeatHoldService.HoldAttempt> taskB = () -> {
            ready.countDown();
            if (!start.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Task B did not receive start signal");
            }
            return holds.tryHold(showId, seatId, requestB, userB);
        };

        try {
            Future<SeatHoldService.HoldAttempt> futureA = pool.submit(taskA);
            Future<SeatHoldService.HoldAttempt> futureB = pool.submit(taskB);
            assertTrue(ready.await(10, TimeUnit.SECONDS));

            // Release the starting gate for both tasks.
            start.countDown();
            var a = futureA.get(20, TimeUnit.SECONDS);
            var b = futureB.get(20, TimeUnit.SECONDS);

            long winners = (a.applied() ? 1 : 0) + (b.applied() ? 1 : 0);
            assertEquals(1L, winners, "Only one request may hold the seat");

            SimpleStatement check = SimpleStatement.builder("""
                    SELECT request_id, user_id
                    FROM seat_holds_by_show_and_seat
                    WHERE show_id = ? AND seat_id = ?
                    """)
                .addPositionalValues(showId, seatId)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .build();

            Row saved = session.execute(check).one();
            assertNotNull(saved);
            assertEquals(a.applied() ? requestA : requestB,
                         saved.getUuid("request_id"));
            assertEquals(a.applied() ? userA : userB,
                         saved.getUuid("user_id"));
        } finally {
            start.countDown(); // Prevent hanging threads if an earlier assertion fails.
            pool.shutdownNow();
        }
    }
}
```

The test verifies **exactly one winner regardless of whether it is A or B**. `CountDownLatch` increases the chance that calls overlap closely in time, but **does not guarantee both packets hit Cassandra in the exact same nanosecond**; this is a controlled contention simulation, not an LWT benchmark. The two tasks may still be scheduled slightly apart, and the correct outcome remains exactly one application for the same key.

If Cassandra is unavailable, lacks permissions, or cannot satisfy consistency, the test may throw an exception instead of returning a `true`/`false` pair. That is an environment or infrastructure failure to investigate separately; never change the expected result to "two falses" just to make the test pass. You can use Testcontainers to create the schema **before the Spring context initializes**, and use `UUID.randomUUID()` per run to isolate data. Avoid `TRUNCATE` on shared tables during parallel test execution.

## 9. Interpreting Results and Pass/Fail Criteria

When both calls **complete normally** and the seat was previously unheld, the possible outcomes are:

| Result A | Result B | Interpretation |
| --- | --- | --- |
| `true` | `false` | **PASS**: A held the seat; B failed because the seat already existed. |
| `false` | `true` | **PASS**: B held the seat; A failed because the seat already existed. |
| `true` | `true` | **FAIL**: requests likely used different keys, test bug, or flawed condition design. |
| `false` | `false` | **FAIL for empty-seat precondition**: a row already existed, wrong key checked, or a third actor interfered. |
| One or both time out | Do not declare a winner from exceptions alone | **INCONCLUSIVE**: inspect persisted row by key and reconcile `request_id`. |

The critical test condition is **same partition key and same logical seat**, not necessarily that both threads hit the exact same coordinator node. LWT ensures coordinators follow consensus for the same key under an appropriate cluster configuration.

To increase the odds of catching actual contention races, repeat the test with a **fresh key per iteration** in a bounded suite. LWT incurs multiple replica round-trips, so avoid stressing tens of thousands of iterations against a shared cluster solely to verify a functional invariant.

## 10. Timeouts and Retries: Distinguishing "Unknown" from "Failed"

An LWT request can **actually be applied** while its response back to the client is lost. For example, A's `INSERT IF NOT EXISTS` succeeds in Cassandra, yet A times out; when A retries, the second attempt receives `[applied] = false` because the row created by **A itself** already exists.

Therefore, the business layer should distinguish at least three states:

| State | Source of Truth | Action |
| --- | --- | --- |
| `HELD_BY_THIS_REQUEST` | LWT returns `true`, or a follow-up read shows `request_id` matches the original request. | Return success for that hold intent. |
| `HELD_BY_OTHER_REQUEST` | LWT returns `false` and the existing row belongs to a different `request_id`. | Return conflict (`409 Conflict` is an appropriate API choice). |
| `UNKNOWN` | Timeout/error leaves outcome unknown and verification read has not succeeded. | Do not assert held or not held; reconcile/retry safely using the same `request_id`. |

A simple flow when receiving `[applied] = false`:

```text
If the holding row has request_id == current call's request_id:
    treat as a duplicate retry of the same intent, report hold succeeded
Else:
    treat seat as held by another request, report conflict
```

When inspecting the current row, read by exact key with appropriate consistency. In multi-node/multi-DC systems or when holds can expire, be deleted, and re-acquired, stricter reconciliation policies are required (lease version/lifecycle, payment status, expiration). **Never generate a new `request_id` for a retry**, because doing so destroys the application's ability to recognize whether the prior write was its own.

In Spring MVC/WebFlux, catching a Cassandra exception and blindly returning "seat unavailable" or immediately issuing a fresh request can lie to callers if the LWT committed while the ACK was lost. Persist or track correlation/request IDs, check state, and return an indeterminate outcome if unable to verify within the deadline.

## 11. Releasing a Seat: Also Must Be Conditional

If the application allows canceling a hold, do not issue an unconditional `DELETE` using only the seat key when concurrent actions or new holds may exist. For instance, allow release only if `request_id` matches the current holder:

```sql
DELETE FROM practice_lwt.seat_holds_by_show_and_seat
WHERE show_id = 4ec9db10-1aa5-4b1d-aeba-9c9476eb54d5
  AND seat_id = 'A12'
IF request_id = 1269719e-9c12-414a-8454-6381a51c16c4;
```

This is also an LWT and requires inspecting `[applied]`. If the seat has transitioned to a new holder, a stale cancellation must not delete the new owner's row. Never rely on a `SELECT` followed by an unconditional `DELETE`, because ownership can change between the two calls.

In production, authenticate the requester, verify ownership and business state, and never let clients arbitrarily supply someone else's `request_id`. Canceling a hold and refunding a payment are separate workflows; an LWT on one Cassandra row does not form an atomic transaction with an external payment gateway.

## 12. Advanced Exercise: Time-Limited Seat Holds

In practice, a seat hold typically remains valid for only a few minutes. Cassandra supports TTL:

```sql
INSERT INTO practice_lwt.seat_holds_by_show_and_seat
    (show_id, seat_id, request_id, user_id, held_at)
VALUES (?, ?, ?, ?, ?)
USING TTL 300
IF NOT EXISTS;
```

This illustrates a 300-second TTL using bind markers for values. Once the row expires via TTL, a new request can claim the same seat. However, TTL introduces edge cases that must be handled:

- Actual expiration starts when written to Cassandra; the application should publish a deadline and account for clock skew and network latency.
- If a customer pays after their hold expires, someone else may already hold the seat. A proper business confirmation/commit step is needed; **TTL does not replace checkout completion workflows**.
- Retrying the same `request_id` after TTL expiration can create **a new hold**. To prevent this, maintain durable request state or an idempotency record outside the self-expiring row.
- Checking `request_id` alone without distinguishing hold versions/cycles can misidentify a stale request after a seat goes back on sale.
- TTL expirations and deletes create tombstones; monitor expired-data volume, compactions, and seat-reuse churn on a real cluster.

The core exercise **keeps TTL disabled** so verifying a single winner stays unambiguous. Add TTL only after the concurrency test passes and you have designed how to distinguish a new hold cycle from an old one.

## 13. Common Misconceptions About LWT

| Misconception | Reality |
| --- | --- |
| `SELECT` at `LOCAL_QUORUM` then `INSERT` prevents races | Two separate calls still leave a race window; an atomic conditional write is required. |
| `Repository.save(...)` guarantees only one winner | `save` is typically an upsert; only conditional CQL or explicit CAS APIs provide LWT semantics. |
| Having per-user `request_id` is enough | If `request_id` is part of the seat table's primary key, two requests insert two separate rows. The contention key must be **the seat**. |
| `[applied] = false` always means business failure | A prior request from **the same** caller may have succeeded before the response was lost. |
| A timeout means the LWT did not run | The client may lose the result even though the mutation applied; read and reconcile by `request_id`. |
| LWT on one seat makes a 4-seat cart atomic | LWT does not create ACID transactions across multiple partitions or services. |
| Raising consistency eliminates duplicate overwrites | Consistency levels and CAS conditions are distinct mechanisms. |
| `LOCAL_SERIAL` from a single-DC lab fits all multi-DC setups | Evaluate cross-DC contention requirements and use `SERIAL` when global semantics demand it. |
| More LWTs yield higher throughput | LWT requires extra coordination round-trips; measure `p95/p99` latency, contention, and replica load. |

## 14. Observing and Diagnosing Test Failures

If the test does not return one `true` and one `false`, check in order:

1. **DDL and primary key:** is `PRIMARY KEY ((show_id, seat_id))` correct? Do both tasks share `showId` and `seatId` while having distinct `requestId`/`userId`?
2. **Clean data:** was there a leftover hold from an earlier test? Does each test use a fresh `showId`?
3. **Conditional statement:** log the *query shape* (hiding bound values) to confirm CQL includes `IF NOT EXISTS` and reads `[applied]`.
4. **Connection and consistency:** is Spring targeting the right keyspace/datacenter? Do `LOCAL_QUORUM` and `LOCAL_SERIAL` match topology/replication?
5. **Exceptions:** were there timeouts, `WriteTimeout`, `Unavailable`, or network errors? Never interpret exceptions as `false`; inspect actual table rows and driver/node logs.
6. **Actual request count:** are retries or speculative executions enabled on this statement? Keep `setIdempotent(false)` and verify driver policies in the test environment.
7. **Performance:** record `p95/p99` latency for LWT under high contention; check CPU/network, Paxos contention, and queued requests. Never extrapolate production capacity limits from single-node tests.

A minimal log template suitable for investigation:

```text
operation=seat.hold show_id=<redacted> seat_id=A12
request_id=<correlation-id> outcome=applied|not_applied|unknown
latency_ms=<number> error_type=<class-if-any>
```

Never log Cassandra passwords, payment tokens, or PII. For metrics, attach only low-cardinality labels like `operation`, `outcome`, and error category; **never** use show, request, or user UUIDs as metric tags because they cause extreme cardinality explosion.

## 15. Extension Exercises for Learners

Once the core test passes, extend it in this order:

1. **Different seats:** send two requests with the same `showId` but `seatId` values `A12` and `A13`. Verify both succeed because they target **two distinct primary keys**.
2. **Idempotent retry:** invoke `tryHold` twice with identical `(showId, seatId, requestId, userId)`; verify the second call can return `false`, yet the stored row carries the same `requestId` so the API can return an idempotent success.
3. **Owner-only release:** add a method using `DELETE ... IF request_id = ?`. Verify another request cannot release the held seat.
4. **Indeterminate timeout:** simulate a client timeout in a controlled test environment; demonstrate the handler does not prematurely claim the seat was lost, and instead reads/reconciles state.
5. **300-second TTL:** add expiration, verify re-hold rules after expiration and idempotency records if needed. Use controlled clock/time infrastructure in tests; never rely on `Thread.sleep(300_000)` by default.
6. **Multi-datacenter:** discuss serial consistency levels and topology required when competing requests for the same seat can land in different datacenters; run real tests on a matching cluster before drawing conclusions.

## 16. Practice Acceptance Checklist

- [ ] Test Cassandra is connected and keyspace `practice_lwt` has the table with `PRIMARY KEY ((show_id, seat_id))`.
- [ ] CQL `INSERT ... IF NOT EXISTS` is sent with proper bind values, `LOCAL_QUORUM`, and `LOCAL_SERIAL` matching the local topology.
- [ ] Service inspects `[applied]` and does not substitute `Repository.save(...)` for CAS.
- [ ] Two JUnit tasks share `(showId, seatId)` with different `requestId/userId`, coordinated via `CountDownLatch` and `Future`.
- [ ] After both finish, **exactly one** reports `applied = true` and one `false`, regardless of whether A or B wins.
- [ ] `SELECT` by seat key returns the winner's `request_id`/`user_id`.
- [ ] Understand how to handle timeouts and retries using **the same `request_id`** without declaring two winners.
- [ ] Conditional release rules exist, and if TTL is added, plans cover expiration, checkout validation, and duplicate requests.
- [ ] Single-node tests are not treated as proof of multi-node/multi-DC performance or consensus.

**Takeaway:** when two requests race to hold the same seat, what decides correctness is **a primary key representing the contended seat itself** and a **`INSERT ... IF NOT EXISTS`** CQL statement. Spring Data Cassandra can use `CqlSession` to run the LWT and read `[applied]`, while JUnit verifies a single winner. Moving to production also requires handling indeterminate timeouts, idempotency, hold expiration, and external side effects outside Cassandra.
