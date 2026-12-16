# Identifying Limits of Fakes Against Real-Infrastructure Transactions and Concurrency

## 1. Fakes Help Test Use Cases, but Cannot Simulate Databases

A learning platform allows learners to reserve seats in a class. The use case must validate inputs, request a seat reservation, create a `Reservation`, and return the appropriate result.

In unit tests, a fake repository can answer "seat available" or "sold out" to test the use case's decisions. However, an in-memory fake does not prove that a real database rolls back two changes together, enforces unique constraints, locks rows, or handles two concurrent transactions.

A passing test with a fake only proves behavior inside the fake model that was programmed. It is not evidence of PostgreSQL semantics, isolation levels, or the transaction manager.

This lesson belongs to the **Use Case Testing** chapter of Clean Architecture. After this lesson, learners can:
- Decide what should be tested with fakes at the application boundary.
- Recognize what fakes cannot prove regarding transactions and concurrency.
- Design integration tests using the same database engine as production.
- Test rollbacks, unique constraints, and two requests competing for the last seat.
- Combine unit, integration, and concurrency tests without turning every test into an end-to-end test.

## 2. Distinguishing What Needs Proof

| Testing question | Is a fake suitable? | Is real infrastructure needed? |
| --- | --- | --- |
| Does the use case reject commands missing data? | Yes | No |
| When sold out, does the use case skip creating a `Reservation`? | Yes | Not required |
| When the repository returns an error, does the use case handle/propagate it properly? | Yes | May need separate adapter tests |
| Do two writes execute inside the same transaction? | Insufficient | Yes |
| Does rollback undo both inventory and `Reservation`? | Insufficient | Yes |
| Does a unique index prevent duplicates under concurrency? | Insufficient | Yes |
| Do row locks/isolation handle two requests competing for the last seat? | Insufficient | Yes |
| Does the driver/ORM map SQL and constraints properly? | Insufficient | Yes |

A fake can simulate transactions via snapshot/restore, yet the test then only verifies **a transaction model written by the test itself**. If snapshot logic diverges from the database, tests pass while production fails.

## 3. Placing Explicit Transaction Boundaries in Application

Consider a use case reserving a seat in a course. Application owns the ports and does not depend on JDBC or an ORM:

~~~java
// application/TransactionRunner.java
package com.acme.enrollment.application;

import java.util.function.Supplier;

public interface TransactionRunner {
    <T> T required(Supplier<T> work);
}
~~~

A Spring adapter can implement the port using `TransactionTemplate`:

~~~java
// Imports: org.springframework.transaction.support.TransactionTemplate,
// java.util.function.Supplier and application TransactionRunner.
public final class SpringTransactionRunner implements TransactionRunner {
    private final TransactionTemplate template;

    public SpringTransactionRunner(TransactionTemplate template) {
        this.template = template;
    }

    @Override
    public <T> T required(Supplier<T> work) {
        return template.execute(status -> work.get());
    }
}
~~~

This example uses unchecked exceptions to trigger rollback under Spring's default behavior. If the contract permits checked exceptions, configure rollback rules accordingly. `InventoryRepository` and `ReservationRepository` must share the same transaction manager.

~~~java
// application/InventoryRepository.java
package com.acme.enrollment.application;

import java.util.UUID;

public interface InventoryRepository {
    // Atomic operation: increments reserved count if capacity remains.
    boolean reserveOneIfAvailable(UUID offeringId);
}
~~~

~~~java
// application/ReservationRepository.java
package com.acme.enrollment.application;

public interface ReservationRepository {
    void save(Reservation reservation);
}
~~~

Use case:

~~~java
package com.acme.enrollment.application;

import java.util.UUID;

public final class ReserveCourseSeat {
    private final TransactionRunner transactions;
    private final InventoryRepository inventory;
    private final ReservationRepository reservations;
    private final ReservationIdGenerator ids;

    public ReserveCourseSeat(
        TransactionRunner transactions,
        InventoryRepository inventory,
        ReservationRepository reservations,
        ReservationIdGenerator ids
    ) {
        this.transactions = transactions;
        this.inventory = inventory;
        this.reservations = reservations;
        this.ids = ids;
    }

    public ReserveResult execute(UUID offeringId, UUID studentId) {
        if (offeringId == null || studentId == null) {
            throw new IllegalArgumentException("INVALID_COMMAND");
        }

        return transactions.required(() -> {
            if (!inventory.reserveOneIfAvailable(offeringId)) {
                return new ReserveResult.SoldOut();
            }

            Reservation reservation =
                Reservation.create(ids.next(), offeringId, studentId);

            reservations.save(reservation);
            return new ReserveResult.Reserved(reservation.id());
        });
    }
}
~~~

Abbreviated data types used in the example (each public top-level type belongs in its own file):

~~~java
// domain/Reservation.java
// Imports: java.util.Objects and java.util.UUID.
public record Reservation(UUID id, UUID offeringId, UUID studentId) {
    public static Reservation create(
        UUID id, UUID offeringId, UUID studentId
    ) {
        return new Reservation(
            Objects.requireNonNull(id),
            Objects.requireNonNull(offeringId),
            Objects.requireNonNull(studentId)
        );
    }
}

// application/ReserveResult.java
public sealed interface ReserveResult {
    record Reserved(UUID reservationId) implements ReserveResult {}
    record SoldOut() implements ReserveResult {}
}

// application/ReservationIdGenerator.java
@FunctionalInterface
public interface ReservationIdGenerator {
    UUID next();
}
~~~

Key points:
- Application expresses a use case, knowing nothing about `BEGIN`, `COMMIT`, `SELECT FOR UPDATE`, or frameworks.
- `TransactionRunner` defines the boundary for multi-repository operations.
- `reserveOneIfAvailable` has an atomic contract: increment the counter only when capacity remains.
- Database adapters must execute ports within the same real transaction.

If saving the `Reservation` fails after inventory was incremented, the transaction must roll back both. Unit tests can verify the use case calls the right ports; integration tests must prove real rollback.

## 4. Unit Testing with Fakes: Verifying Decisions and Orchestration

Simple fake repositories:

~~~java
// Imports: java.util.*, java.util.function.Supplier,
// application ports and domain Reservation.
final class FakeInventoryRepository implements InventoryRepository {
    private boolean available = true;
    private int reserveCalls;

    void setAvailable(boolean value) {
        available = value;
    }

    int reserveCalls() {
        return reserveCalls;
    }

    @Override
    public boolean reserveOneIfAvailable(UUID offeringId) {
        reserveCalls++;
        if (!available) return false;
        available = false;
        return true;
    }
}

final class FakeReservationRepository implements ReservationRepository {
    private final List<Reservation> saved = new ArrayList<>();

    @Override
    public void save(Reservation reservation) {
        saved.add(reservation);
    }

    List<Reservation> all() {
        return List.copyOf(saved);
    }
}

final class DirectTransactionRunner implements TransactionRunner {
    @Override
    public <T> T required(Supplier<T> work) {
        return work.get();
    }
}
~~~

Unit tests:

~~~java
// Imports: java.util.*, java.util.function.Supplier,
// org.junit.jupiter.api.Test and org.junit.jupiter.api.Assertions.*
@Test
void createsReservationWhenASeatIsAvailable() {
    var inventory = new FakeInventoryRepository();
    var reservations = new FakeReservationRepository();
    var useCase = newUseCase(
        new DirectTransactionRunner(), inventory, reservations
    );

    ReserveResult result = useCase.execute(offeringId, studentId);

    assertInstanceOf(ReserveResult.Reserved.class, result);
    assertEquals(1, inventory.reserveCalls());
    assertEquals(1, reservations.all().size());
}

@Test
void doesNotCreateReservationWhenOfferingIsFull() {
    var inventory = new FakeInventoryRepository();
    inventory.setAvailable(false);
    var reservations = new FakeReservationRepository();
    var useCase = newUseCase(
        new DirectTransactionRunner(), inventory, reservations
    );

    ReserveResult result = useCase.execute(offeringId, studentId);

    assertInstanceOf(ReserveResult.SoldOut.class, result);
    assertTrue(reservations.all().isEmpty());
}
~~~

Helpers such as `newUseCase`, `offeringId`, and `studentId` are test fixtures. These tests prove:
- The use case calls the inventory port.
- When sold out, no `Reservation` is created.
- When conditions pass, the use case creates and saves a `Reservation`.

`DirectTransactionRunner` does not roll back. That is intentional: this test does not claim to prove transactions. Do not add a "rollback succeeded" assertion to a test that uses only a no-op runner.

## 5. What Can and Cannot a Fake Transaction Help With?

An `InMemoryTransactionRunner` can snapshot fake repositories' state before executing `work`, then restore on exception. It is useful if application behavior depends on the transaction boundary being invoked and you want fast tests for error flows.

However, it does not prove:
- Whether the real database rolls back all statements.
- Whether two repositories actually share the same connection/transaction manager.
- How the isolation level prevents dirty, non-repeatable, or phantom reads.
- Whether row locks, deadlock detection, and lock timeouts behave properly.
- Whether unique/check/foreign-key constraints work under concurrency.
- Whether ORM flush timing or transaction propagation matches expectations.

The more infrastructure semantics a fake simulates, the greater the risk it turns into an incomplete mock database. Keep fakes small, model only the contract the application needs, and move storage/locking questions to integration tests.

## 6. Integration Tests: Use the Same Database Engine as Production

If production uses PostgreSQL, prefer real PostgreSQL in Testcontainers instead of H2. SQL dialects, constraints, isolation, locking behavior, and drivers can differ between engines.

Example container declaration for JUnit 5 (requires Testcontainers PostgreSQL/JUnit Jupiter dependencies):

~~~java
// Imports: org.testcontainers.junit.jupiter.Testcontainers,
// org.testcontainers.junit.jupiter.Container,
// org.testcontainers.containers.PostgreSQLContainer.
@Testcontainers
class ReservationAdapterIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
~~~

Minimal schema:

~~~sql
CREATE TABLE course_inventory (
    offering_id UUID PRIMARY KEY,
    capacity INTEGER NOT NULL CHECK (capacity >= 0),
    reserved_count INTEGER NOT NULL DEFAULT 0,
    CHECK (reserved_count >= 0),
    CHECK (reserved_count <= capacity)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    offering_id UUID NOT NULL REFERENCES course_inventory(offering_id),
    student_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (offering_id, student_id)
);
~~~

The adapter uses a conditional update statement:

~~~sql
UPDATE course_inventory
SET reserved_count = reserved_count + 1
WHERE offering_id = :offering_id
  AND reserved_count < capacity
RETURNING offering_id;
~~~

In this example, the offering has already been verified to exist before calling `reserve`; no returned row means seats are sold out. If the port must also express `NOT_FOUND`, use a dedicated result type or an existence query under a consistent contract. PostgreSQL serializes competing updates on the same row and re-evaluates the condition after acquiring the lock. `CHECK` constraints act as an additional safeguard.

The reservation insert and inventory update must be in the same transaction. Never split them into two independent transactions.

## 7. Testing Rollback When the Second Write Step Fails

A critical test is proving that the database reverts the counter if inserting `Reservation` fails after reserving a seat succeeded.

A test-only `ReservationRepository` decorator can be injected inside the integration test:

~~~java
final class FailingReservationRepository
    implements ReservationRepository {

    @Override
    public void save(Reservation reservation) {
        throw new TestWriteFailure();
    }
}
~~~

Run the use case with the real `TransactionRunner` and real `InventoryRepository`, replacing the reservation repository with the decorator that intentionally throws. After the exception escapes, read using a fresh connection/transaction:

~~~java
@Test
void rollsBackInventoryWhenReservationInsertFails() {
    seedOffering(offeringId, 1, 0);

    var useCase = useCaseWith(
        realTransactionRunner,
        realInventoryRepository,
        new FailingReservationRepository()
    );

    assertThrows(
        TestWriteFailure.class,
        () -> useCase.execute(offeringId, studentId)
    );

    assertEquals(0, queryReservedCountInNewTransaction(offeringId));
    assertEquals(0, queryReservationCount(offeringId));
}
~~~

This test is only valid when `realTransactionRunner` and `realInventoryRepository` use the same transaction manager and connection context. If each adapter opens its own connection or transaction, rollback will not span both.

## 8. Testing Two Requests Competing for the Last Seat

A single-threaded fake often answers "seat available" to both requests because it does not simulate database locks. Integration tests require two independent transactions and a real database.

To increase determinism, the test can wrap the real repository with a test-only gate. The gate waits until both requests enter the port; because the use case calls the port inside `TransactionRunner`, once both pass the gate, both transactions have begun and are ready to run the `UPDATE` statement simultaneously.

~~~java
final class GatedInventoryRepository implements InventoryRepository {
    private final InventoryRepository delegate;
    private final CountDownLatch bothTransactionsReady = new CountDownLatch(2);

    GatedInventoryRepository(InventoryRepository delegate) {
        this.delegate = delegate;
    }

    @Override
    public boolean reserveOneIfAvailable(UUID offeringId) {
        bothTransactionsReady.countDown();
        try {
            if (!bothTransactionsReady.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("SECOND_TRANSACTION_NOT_READY");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("TEST_INTERRUPTED", e);
        }
        return delegate.reserveOneIfAvailable(offeringId);
    }
}
~~~

Inject the same gate instance into both use cases, while each use case uses a transaction runner creating separate transactions. The gate does not simulate locks; it only synchronizes the starting point. Locking and contention outcomes are still decided by real PostgreSQL.

~~~java
var gatedInventory = new GatedInventoryRepository(realInventoryRepository);
var reserveUseCaseA = newUseCase(
    realTransactionRunner, gatedInventory, realReservationRepository, idsA
);
var reserveUseCaseB = newUseCase(
    realTransactionRunner, gatedInventory, realReservationRepository, idsB
);
~~~

The variables above are integration-test fixtures; `TransactionRunner` uses thread-bound transactions, while repository adapters share the same `DataSource`/transaction manager.

Suppose the offering has capacity 1, `reserved_count = 0`. Two students send concurrent requests:

~~~java
@Test
void onlyOneConcurrentRequestCanReserveTheLastSeat() throws Exception {
    seedOffering(offeringId, 1, 0);

    var ready = new CountDownLatch(2);
    var start = new CountDownLatch(1);

    Callable<ReserveResult> requestA = () -> {
        ready.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("START_GATE_TIMEOUT");
        }
        return reserveUseCaseA.execute(offeringId, studentA);
    };

    Callable<ReserveResult> requestB = () -> {
        ready.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("START_GATE_TIMEOUT");
        }
        return reserveUseCaseB.execute(offeringId, studentB);
    };

    var pool = Executors.newFixedThreadPool(2);
    try {
        Future<ReserveResult> a = pool.submit(requestA);
        Future<ReserveResult> b = pool.submit(requestB);

        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();

        List<ReserveResult> results = List.of(
            a.get(10, TimeUnit.SECONDS),
            b.get(10, TimeUnit.SECONDS)
        );

        assertEquals(
            1,
            results.stream()
                .filter(ReserveResult.Reserved.class::isInstance)
                .count()
        );
        assertEquals(
            1,
            queryReservedCountInNewTransaction(offeringId)
        );
        assertEquals(1, queryReservationCount(offeringId));
    } finally {
        pool.shutdownNow();
    }
}
~~~

The test requires:
- Each request runs in its own separate transaction/connection.
- Do not wrap the entire test method in a single outer transaction.
- Reset fixtures before the test.
- Wait for futures to complete and read results after commit.
- Use timeouts on latches and futures to prevent tests from hanging indefinitely.

This is concurrency testing of adapters and the database, not a use-case unit test.

## 9. Testing Unique Constraints and Idempotency

If the same student resends the same command, the unique constraint `(offering_id, student_id)` prevents two `Reservation` rows. However, the application must distinguish a retry of the same command from a new invalid request.

An idempotency table can be added:

~~~sql
CREATE TABLE command_results (
    idempotency_key TEXT PRIMARY KEY,
    request_hash TEXT NOT NULL,
    reservation_id UUID,
    result_code TEXT NOT NULL
);
~~~

Integration tests should verify:
- Same key, same payload: returns the stored result without incrementing `reserved_count` again.
- Same key, different payload: rejects without executing a new operation.
- Two concurrent requests with the same key: only one logical operation executes.
- Two different keys competing for the last seat: only one request succeeds.

Unique constraints protect data; the application adapter maps conflicts into appropriate business results. Never assert only driver exception classes, as those are infrastructure details.

## 10. Choosing Isolation Levels and Verifying Semantics

Do not assume every concurrency bug is solved by raising the isolation level. Identify the invariant first, then pick the mechanism:

| Mechanism | Suitable for |
| --- | --- |
| Conditional atomic `UPDATE` | Single-row counter/capacity |
| Unique constraint/index | Disallowing duplicates by business key |
| Row lock `FOR UPDATE` | Read-then-decide on rows requiring serialization |
| Optimistic version check | Detecting updates based on stale versions |
| `SERIALIZABLE` | Multi-row rules requiring serializable semantics; must handle serialization retries |

With a conditional update on a single row, `READ COMMITTED` is usually sufficient to prevent two requests from exceeding capacity if all write paths use that update and constraints guard the invariant. For invariants spanning multiple rows or complex predicates, analyze isolation and locking carefully.

Integration tests should run on the production database engine/version, verifying final state and retry behavior for deadlocks or serialization failures if the application supports them.

## 11. Contract Tests Between Fakes and Real Adapters

Use a shared contract test suite for implementations of the same port whenever possible:

- Both the fake and SQL adapter return `false` when the offering is sold out.
- Both prevent `reserved_count` from exceeding capacity per contract.
- Both handle non-existent offerings consistently.
- The SQL adapter is additionally tested for rollback, uniqueness, and concurrency on a real DB.

Do not force fakes to simulate every SQL detail. Contract tests should verify only the semantics the application requires; PostgreSQL-specific guarantees need separate integration tests.

## 12. Anti-Patterns and Checklist

| Anti-pattern | Risk | Remedy |
| --- | --- | --- |
| Trusting fakes to prove transactions | Misses rollback/commit bugs | Real DB integration tests |
| Faking concurrency with a simple boolean | Fails to simulate locks/races | Two real transactions |
| Substituting H2 for PostgreSQL without checking semantics | Different dialects/isolation | Testcontainers with the same engine |
| Wrapping integration tests in an outer transaction | Masks commit visibility | Each request uses its own transaction |
| Asserting only exceptions on constraint errors | Fails to check final state | Read data in a new transaction |
| Testing only via repository mocks | Never tests adapter mapping/SQL | Adapter integration tests |
| Using sleep to trigger races | Flaky, non-deterministic | Latches/barriers and timeouts |
| Testing every layer in one test | Hard to diagnose | Use-case unit tests + focused integration tests |

Checklist:
- Which application contract is the fake proving?
- Are we accidentally claiming the fake simulates ACID/concurrency?
- Does the transaction boundary cover all repository writes?
- Do adapters share the same transaction manager/connection?
- Is there a rollback test after one write succeeds?
- Is there a test running two concurrent requests with separate connections?
- Are unique/check constraints protecting invariants?
- Do tests run on the same database engine as production?
- Is post-commit state read back in a new transaction?
- Are retries for deadlocks/serialization failures tested if needed?
- Do concurrency tests synchronize with latches/barriers instead of sleep?
- Are fast unit tests separated from focused integration tests?

## 13. Summary

Fakes are well suited for testing **use-case decisions and orchestration**: validating commands, invoking ports, choosing results, and skipping subsequent steps when conditions are not met. Fakes do not prove the transaction manager, real rollbacks, unique constraints, isolation, row locks, or database contention behavior.

In Clean Architecture, use-case tests use fake ports to stay fast and focused on application behavior. Adapter/infrastructure tests use real databases to confirm SQL, mapping, and transaction semantics. Integration and concurrency tests prove that invariants hold under commits, rollbacks, and concurrent requests.

**Use fakes to verify what the application requires; use real infrastructure to verify what the database actually guarantees.**
