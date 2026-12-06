# Atomic conditional updates and checking affected row counts

When multiple requests simultaneously enroll in a class, code that "reads remaining seats, checks, and writes back" can operate on stale data. Wrapping that code in `@Transactional` does not by itself prove the class will not be overbooked.

For certain rules residing on the same data row, you can move the business condition directly into the UPDATE statement. The database both checks the condition and modifies the value in the same operation; the application uses the **updated row count** to know whether the operation was accepted.

This lesson uses Spring Data JPA in a Spring Boot 3, Java 17, and `jakarta.persistence` application. The main example is reserving seats in a class; the concurrency explanation uses PostgreSQL under Read Committed isolation to provide a concrete database mechanism.

## 1. The problem with read-then-write

Suppose a class has one seat remaining. Two requests both execute:

```java
CourseOffering offering = repository.findById(id)
    .orElseThrow();

if (offering.getRemainingSeats() >= quantity) {
    // Trừ quantity rồi lưu lại.
}
```

A possible execution schedule:

| Time | Request A | Request B |
| --- | --- | --- |
| 1 | Reads 1 seat left | |
| 2 | | Reads 1 seat left |
| 3 | Checks enough seats | |
| 4 | | Checks enough seats |
| 5 | Writes result and reports success | |
| 6 | | Writes result and reports success |

Without an appropriate concurrency-control mechanism, both can be reported as successful even though only one seat existed. A final value of 0 does not prove correctness: two acceptances with only one decrement is a form of lost update.

There are multiple solutions, such as optimistic locking, pessimistic locking, or appropriate isolation. This lesson focuses on **conditional update**: changing state only when the condition still holds at the update operation.

## 2. Putting the check and the change into a single UPDATE

SQL idea:

```sql
update course_offerings
set remaining_seats = remaining_seats - :quantity,
    version = version + 1
where id = :offeringId
  and open_for_registration = true
  and :quantity > 0
  and remaining_seats >= :quantity;
```

Two parts have distinct roles:

- `SET` describes the transformation based on the value in the database.
- `WHERE` describes the condition under which the transformation is allowed to occur.

Do not take `remainingSeats` read in Java and send a stale absolute value:

```sql
-- Dễ dùng dữ liệu đã cũ nếu giá trị này do Java tính từ lần đọc trước.
set remaining_seats = :previousValueMinusQuantity
```

In the proper UPDATE statement, subtraction uses the row's own value as updated by the database. The sufficient-seats condition sits inside that same statement.

```text
Request
   |
   v
UPDATE có điều kiện
   |
   +-- 1 dòng -> thao tác được chấp nhận trong transaction
   |
   +-- 0 dòng -> không có hàng thỏa điều kiện
   |
   +-- exception -> lỗi thực thi, không phải kết quả nghiệp vụ 0 dòng
```

"Row count equals 1" does not mean the transaction has committed. If subsequent steps fail and the transaction rolls back, the seat decrement must also be undone.

## 3. Data model for the example

```java
package com.example.learning;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "course_offerings")
public class CourseOffering {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private int capacity;

    @Column(name = "remaining_seats", nullable = false)
    private int remainingSeats;

    @Column(
        name = "open_for_registration",
        nullable = false
    )
    private boolean openForRegistration;

    @Version
    @Column(nullable = false)
    private Long version;

    protected CourseOffering() {
    }

    public CourseOffering(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException(
                "Sức chứa phải lớn hơn 0"
            );
        }

        this.capacity = capacity;
        this.remainingSeats = capacity;
        this.openForRegistration = true;
    }

    public Long getId() {
        return id;
    }

    public int getCapacity() {
        return capacity;
    }

    public int getRemainingSeats() {
        return remainingSeats;
    }

    public boolean isOpenForRegistration() {
        return openForRegistration;
    }

    public Long getVersion() {
        return version;
    }
}
```

Saved rows must have a non-null version. In a project using migrations to manage schema, create the corresponding columns and constraints rather than waiting for annotations to alter the schema automatically.

You can add a database constraint:

```sql
alter table course_offerings
add constraint ck_course_offering_seats
check (
    capacity > 0
    and remaining_seats >= 0
    and remaining_seats <= capacity
);
```

This is illustrative SQL to place into a migration tailored to your database. The constraint preserves the invariant for other write paths as well; the conditional update executes one specific business operation properly.

Do not rely on a simple single-row CHECK to assume all enrollment-counting rules across multiple tables are enforced.

## 4. Repository returning the affected row count

```java
package com.example.learning;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.transaction.annotation.Transactional;

public interface CourseOfferingRepository
        extends JpaRepository<CourseOffering, Long> {

    @Modifying(
        flushAutomatically = true,
        clearAutomatically = true
    )
    @Transactional
    @Query("""
        update CourseOffering o
        set o.remainingSeats =
                o.remainingSeats - :quantity,
            o.version = o.version + 1
        where o.id = :offeringId
          and o.openForRegistration = true
          and :quantity > 0
          and o.remainingSeats >= :quantity
        """)
    int tryReserveSeats(
        @Param("offeringId") Long offeringId,
        @Param("quantity") int quantity
    );
}
```

This is JPQL, so it uses entity and Java property names: `CourseOffering`, `remainingSeats`, and `openForRegistration`. The SQL statement in the previous section used table/column names to illustrate the database idea.

The annotations handle distinct responsibilities:

| Component | Responsibility |
| --- | --- |
| `@Query` | Supplies the JPQL statement |
| `@Modifying` | Executes the query as a data-modifying operation |
| `@Transactional` | Provides transaction scope when the method is called standalone |
| `@Param` | Binds values rather than concatenating caller-provided strings |

The method returns `int` so the application can check the UPDATE result. This is a modifying-query declaration supported by Spring Data JPA. [Modifying Queries](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.modifying-queries).

`@Modifying` does not replace `@Transactional`. If a service sets the transaction boundary, this method joins the outer transaction under default propagation.

## 5. Translating row count into a business outcome

A minimal service:

```java
package com.example.learning;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SeatReservationService {

    private final CourseOfferingRepository repository;

    public SeatReservationService(
            CourseOfferingRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void reserve(Long offeringId, int quantity) {
        if (offeringId == null) {
            throw new IllegalArgumentException(
                "offeringId không được null"
            );
        }

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Số chỗ cần giữ phải lớn hơn 0"
            );
        }

        int updated = repository.tryReserveSeats(
            offeringId,
            quantity
        );

        if (updated == 0) {
            throw new ReservationRejectedException(
                "Không thể giữ chỗ theo điều kiện hiện tại"
            );
        }

        if (updated != 1) {
            throw new IllegalStateException(
                "Số dòng cập nhật không hợp lệ: " + updated
            );
        }
    }
}
```

Business exception:

```java
package com.example.learning;

public class ReservationRejectedException
        extends RuntimeException {

    public ReservationRejectedException(String message) {
        super(message);
    }
}
```

Because the condition targets the primary key, only 0 or 1 matching rows are expected. The `updated != 1` branch guards the contract if the query is later modified incorrectly.

If the method only returns a boolean, convert from the row count after verifying the single-row contract. Never ignore the row count and assume success just because the query threw no exception.

### Why validate quantity in both places?

The service rejects invalid input with a clear message. The `:quantity > 0` condition inside the UPDATE also prevents the transformation from turning into "subtracting a negative number" if called through another path.

Do not use only `remainingSeats >= quantity`: with a negative quantity, that condition can hold and subtraction would increase the seat count.

If the design allows calling the repository directly, the persistence layer's contract still needs to protect the transformation.

## 6. What does 0 rows mean?

`updated == 0` can result from:

- No offering exists with that ID.
- The offering is closed for registration.
- Not enough seats for the requested quantity.
- Invalid quantity relative to the SQL condition.

It does not by itself tell you exactly which branch failed.

Do not return an "out of seats" message for every 0 result if the API needs to distinguish a missing or closed offering. You can read additional data to build an informative message, yet a subsequent SELECT only reflects state at the moment of reading; data may continue changing.

What determines whether seat reservation succeeded remains the UPDATE result. A pre-check SELECT can assist user experience, yet must never replace the conditions inside the UPDATE.

Some systems intentionally use a single generic rejection outcome to keep the contract simple. Classifying 0 rows into a specific API error is a business decision, not information the database automatically provides through a single number.

## 7. Mechanics under contention: PostgreSQL as an example

Under PostgreSQL Read Committed, an UPDATE encountering a row currently being updated by another transaction may have to wait. If the prior transaction commits, PostgreSQL re-evaluates the statement's conditions against the updated row version. [PostgreSQL: Read Committed Isolation](https://www.postgresql.org/docs/16/transaction-iso.html).

Suppose one seat remains and two requests each ask for one:

| Step | Transaction A | Transaction B |
| --- | --- | --- |
| 1 | UPDATE finds a row with enough seats | |
| 2 | Decrements to 0, uncommitted | UPDATE encounters row being updated |
| 3 | Commits | Proceeds after A completes |
| 4 | | Condition `remainingSeats >= 1` no longer holds |
| 5 | Receives 1 row | Receives 0 rows |

If A rolls back, B can proceed with the value still having seats and succeed.

This explains a specific database and isolation level, not a guarantee that every DBMS always returns the exact same outcome type. Under other isolation levels or different conflicts, serialization failures, deadlocks, or lock timeouts can occur.

**An atomic UPDATE statement does not mean zero locks are used.** The database still uses its concurrency mechanisms to guarantee the operation. You avoid splitting the check and write into two application-side decisions, not eliminating all waiting.

## 8. Row count is an execution result, not every business meaning

In PostgreSQL, UPDATE can count matched rows even when the assigned value did not change; triggers can also affect the actual updated row count. [PostgreSQL UPDATE: Outputs](https://www.postgresql.org/docs/17/sql-update.html).

The lesson's example decrements a positive quantity and increments version, so an accepted row clearly changes. Nevertheless, when applying this technique to another query, inspect:

- Can the query reassign the exact same old value?
- Do triggers intervene?
- With what semantics do the driver/database return row counts?
- Does the condition guarantee at most one row?
- Does the JPA entity have inheritance mappings or mechanisms where entity count and SQL row count differ?

Do not apply the rule "count = 1 means a new business change happened" to arbitrary UPDATEs. Design the statement so the row count reflects exactly what you want to know.

## 9. Bulk updates do not automatically synchronize the persistence context

The JPQL UPDATE here is a bulk operation even though the condition targets a single ID. It acts directly on the database via the query, bypassing the usual flow of mutating individual managed entities.

Error-prone example:

```java
CourseOffering old = repository.findById(id)
    .orElseThrow();

repository.tryReserveSeats(id, 1);

// old không tự được cập nhật remainingSeats theo bulk query.
int value = old.getRemainingSeats();
```

The options on the lesson's repository address part of the context lifecycle:

| Option | Effect |
| --- | --- |
| `flushAutomatically = true` | Flushes pending changes before the query |
| `clearAutomatically = true` | Clears the persistence context after the query |

Clearing detaches previously held entities; the variable `old` still points to the old object, yet the object does not automatically gain the new data. To read state after the update, reload via an appropriate context.

Both flush and clear apply to the entire associated persistence context, not just the offering. Therefore, do not add them mechanically to every query. The unit of work must account for other entities that may get flushed or detached.

Good design usually runs the conditional update in a short transaction and avoids preloading the offering when unnecessary. That reduces the chance of mixing stale managed state with bulk updates.

Bulk operations also do not automatically run full lifecycle callbacks/entity auditing like updating entities individually. If you need updated timestamps, actor info, or business events, handle them explicitly per the contract.

## 10. Why does the query increment version itself?

JPA bulk updates bypass standard automatic optimistic locking checks and do not synchronize the persistence context. If you need to guard interaction with write paths using `@Version`, the application must handle version deliberately. [Jakarta Persistence 3.1: Bulk Update and Delete Operations](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1#_bulk_update_and_delete_operations).

The example used:

```jpql
set o.remainingSeats = o.remainingSeats - :quantity,
    o.version = o.version + 1
```

Incrementing version prevents an older entity loaded earlier from silently overwriting this change when updated via JPA's version mechanism.

However, the main query does not contain:

```jpql
and o.version = :expectedVersion
```

so it **does not** require the caller to hold one specific stale version. Acceptance here depends on current state: open for registration and enough seats remaining.

These are two different contracts:

| Contract | Condition |
| --- | --- |
| Reserve if enough currently remain | Business condition on current seat count |
| Change only if data has not changed since caller read it | Add expectedVersion |

If you need version-based compare-and-set:

```sql
update course_offerings
set remaining_seats = remaining_seats - :quantity,
    version = version + 1
where id = :offeringId
  and version = :expectedVersion
  and open_for_registration = true
  and :quantity > 0
  and remaining_seats >= :quantity;
```

A 0 result in that case can also be due to a stale version. A custom query does not automatically throw OptimisticLockException simply because the version condition failed to match; the application must check the row count and translate it into an appropriate conflict outcome.

Do not modify the version of a managed entity via a setter just to simulate this technique. Updating version in a bulk statement is a different context from letting the application arbitrarily mutate `@Version` fields on objects.

## 11. One atomic UPDATE does not complete the entire enrollment use case

Decrementing seats may be only one step of creating a registration:

```text
Bắt đầu transaction
    |
Conditional UPDATE giữ chỗ
    |
Kiểm tra đúng 1 dòng
    |
Tạo bản ghi đăng ký hoặc reservation
    |
Commit cả hai thay đổi
```

If creating the registration fails, the transaction must roll back the seat decrement too. If the UPDATE commits on its own and the insert runs in another transaction, the application can lose seats without any registration.

Place the transaction at the service encompassing the use case when operations share the same resource/transaction manager. In `SeatReservationService`, you can add the registration-creation step right after checking the row count inside the same method.

Duplicate-prevention rules, such as one student having at most one registration per offering, require appropriate unique constraints. Checking with `exists` before inserting does not eliminate races between two requests.

If the business logic involves multiple rows, multiple offerings, or total quotas across multiple tables, a condition on a single row does not guarantee all invariants. You must additionally design update ordering, locks, constraints, isolation, or an appropriate data model.

## 12. Atomic updates do not make requests idempotent

Calling the same request twice:

```text
Lần 1: giảm 1 chỗ, commit
Lần 2: lại giảm 1 chỗ nếu vẫn còn đủ
```

The UPDATE statement may be atomically correct on both runs, yet the application still reserved seats twice for a single intent.

This is a separate problem: idempotency. You may need a request key, a command/reservation record with a unique constraint, and a mechanism to return the result of the prior execution.

In particular, when a client times out after the server might already have committed, never assume the operation did not happen and retry unconditionally. The application must know whether a retry is a new request or re-reading the outcome of the same command.

Also distinguish:

| Result | How to reason |
| --- | --- |
| 0 rows due to unmet condition | Business outcome, not a default transient error |
| Deadlock or serialization failure | May need bounded retry in a fresh transaction |
| Timeout with unknown commit status | Needs reconciliation/idempotency strategy |
| Invalid input | Fix input, do not retry |

Do not retry inside an already-failed transaction marked rollback-only. Retries must wrap an appropriate unit of work.

## 13. Applying to state transitions

This technique is not limited to quantities.

For example, transitioning a registration from PENDING to CONFIRMED:

```sql
update registrations
set status = 'CONFIRMED',
    version = version + 1
where id = :registrationId
  and status = 'PENDING';
```

- One row: transition from the expected state was applied in the transaction.
- Zero rows: the record may not exist or is no longer PENDING.

The old-state condition prevents two commands from both seeing themselves as performing the transition first. However, if the API wants to treat a repeated "already CONFIRMED" call as idempotent success, additional checks and interpretation per contract are required.

If the state transition must also create an audit entry or outbox record, write them in the same transaction. Do not emit external effects solely based on an earlier SELECT stating the status was PENDING.

## 14. Verifying concurrency with two independent transactions

A sequential test "decrement 1 then decrement again" only tests the query condition, not concurrency. You need at least two threads, each with its own transaction.

The example below assumes a **dedicated PostgreSQL test database** is configured alongside the entity/repository above. `replace = NONE` keeps the configured test datasource instead of automatically replacing it with an embedded database.

```java
package com.example.learning;

import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc
    .AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa
    .DataJpaTest;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class AtomicReservationConcurrencyTest {

    @Autowired
    CourseOfferingRepository repository;

    @Autowired
    PlatformTransactionManager transactionManager;

    @Test
    void onlyOneTransactionReservesTheLastSeat()
            throws Exception {

        Long offeringId = repository
            .save(new CourseOffering(1))
            .getId();

        ExecutorService pool =
            Executors.newFixedThreadPool(2);

        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);

        Callable<Integer> attempt = () -> {
            ready.countDown();

            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Không nhận được tín hiệu bắt đầu"
                );
            }

            TransactionTemplate transaction =
                new TransactionTemplate(transactionManager);

            transaction.setIsolationLevel(
                TransactionDefinition.ISOLATION_READ_COMMITTED
            );

            return transaction.execute(status ->
                repository.tryReserveSeats(offeringId, 1)
            );
        };

        try {
            Future<Integer> first = pool.submit(attempt);
            Future<Integer> second = pool.submit(attempt);

            assertThat(
                ready.await(5, TimeUnit.SECONDS)
            ).isTrue();

            start.countDown();

            Integer firstResult =
                first.get(15, TimeUnit.SECONDS);

            Integer secondResult =
                second.get(15, TimeUnit.SECONDS);

            assertThat(
                java.util.List.of(
                    firstResult,
                    secondResult
                )
            ).containsExactlyInAnyOrder(1, 0);

            CourseOffering reloaded =
                repository.findById(offeringId)
                    .orElseThrow();

            assertThat(reloaded.getRemainingSeats())
                .isZero();
        } finally {
            start.countDown();

            pool.shutdownNow();

            if (!pool.awaitTermination(
                    10,
                    TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Worker test chưa kết thúc"
                );
            }

            repository.deleteById(offeringId);
        }
    }
}
```

Key points:

- Do not use a single test transaction wrapping the whole test.
- `TransactionTemplate` runs inside each worker thread.
- The wait point sits before the UPDATE, not holding a lock while waiting for the other worker at a barrier.
- Each Future completes successfully only after `TransactionTemplate` completes its transaction.
- Re-read via a fresh repository call after both workers finish.
- Do not share an EntityManager or managed entity between the two threads.
- The datasource needs enough connections and must be an isolated test environment.

The test above focuses on the last row under Read Committed and a schema without triggers altering semantics. With a different database/isolation level, re-evaluate concurrency outcomes, possible exceptions, and retry policies.

## 15. Additional test cases needed

| Case | Outcome to verify |
| --- | --- |
| Quantity is 0 or negative | Input rejected; data unchanged |
| Request exact remaining seats | One row; 0 seats left |
| Request exceeding remaining seats | Zero rows; seats unchanged |
| Non-existent ID | Zero rows; no new data created |
| Closed offering | Zero rows |
| Failure after UPDATE succeeds | Whole transaction rolls back |
| Stale entity loaded before bulk update | Not used as the new state |
| Write through JPA with old version | Conflict detected per version design |
| Two requests with same command key | No duplicate effects if idempotency contract exists |
| Multiple related rows/counters | Overall invariants still preserved |

Do not assert that IDs must be contiguous or that a Java object automatically reverts its values after rollback. Assert durable state and the count of genuinely accepted commands/registrations.

One passing concurrency test run is not proof for all schedules. It is implementation evidence to be combined with knowledge of the database, queries, and invariants.

## 16. Comparison with other concurrency-control choices

| Approach | Fits when | Considerations |
| --- | --- | --- |
| Conditional UPDATE | Rule can be expressed directly on the current row | Row count, bulk state, idempotency |
| `@Version` and mutating entities | Need domain operations on entities and detecting stale reads | Conflicts at flush/commit, retries |
| Pessimistic lock | Need to hold locks across multi-step decisions | Lock waits, deadlocks, transaction duration |
| Stronger isolation | Need anomaly control broader than a single row | Overhead and potential transaction aborts |

Conditional update does not replace every kind of lock. It is a way to put an appropriate invariant into the write operation to eliminate the gap between check and mutation.

If combining multiple approaches on the same entity, ensure write paths are compatible, especially regarding versions and bulk updates.

## 17. Process for designing a conditional update

1. Write down the invariant to preserve, such as non-negative seats.
2. Determine whether the decision data resides on the same row.
3. Put acceptance conditions into WHERE.
4. Write SET relative to database values rather than stale values computed in Java.
5. Validate input and bound target row counts.
6. Check row count and distinguish business rejection from execution errors.
7. Define the transaction spanning related write steps.
8. Handle persistence context, version, auditing, and bypassed callbacks.
9. Inspect constraints, indexes, and execution plans.
10. Verify concurrency on the real database, then evaluate retry/idempotency.

## 18. Practice exercises

1. Create an offering with capacity 10 and run valid, invalid, and over-capacity quantity requests.
2. Write an unprotected read-subtract-save version and explain the execution schedule causing overbooking.
3. Use conditional update and verify the count of accepted calls along with remaining seats.
4. Test two competing transactions for the last seat.
5. Load the entity before the bulk query and observe both the stale object and the reloaded entity.
6. Add expectedVersion to the condition and test that a stale version returns 0 rows.
7. Add a reservation-creation step in the same transaction and trigger a failure afterward to verify seats are restored by rollback.
8. Design how to recognize a request resent after a timeout.

The goal is the ability to express a business rule via update conditions, use row count as the decision signal, and clearly identify what guarantees are still needed beyond a single UPDATE statement.
