# Transaction requirements for modifying queries

A bulk update statement can be declared very concisely in a repository, yet a correct outcome still depends on the transaction surrounding it. In Spring Data JPA, `@Modifying` indicates that a query must be executed as data-modifying; this annotation does not open a transaction on its own. Misplacing the transaction boundary can prevent the statement from running, cause two business steps to commit separately, or make rollback bugs appear only when integrated into a larger flow.

This lesson belongs to the **Batch and Bulk Operations** group of Spring Data JPA. The running scenario is expiring course access rights: updating multiple `AccessGrant` rows with JPQL, keeping persistence context state consistent, and verifying commit, rollback, and missing-transaction errors. Examples use Java 17, Spring Boot 3.x, and `jakarta.persistence`; the project requires Spring Data JPA, a JDBC driver, and a dedicated test database.

## 1. Three distinct decisions in one repository method

Consider the declaration:

```java
@Modifying
@Query("update AccessGrant g set g.status = :status where g.courseId = :courseId")
int changeStatus(@Param("courseId") Long courseId,
                 @Param("status") GrantStatus status);
```

Three separate questions must be answered:

| Question | Deciding component |
| --- | --- |
| Which records to update, what values to change? | JPQL in `@Query` |
| Must call the data-modifying query API rather than reading results? | `@Modifying` |
| Who opens the transaction, when to commit or roll back? | `@Transactional` boundary or programmatic transaction |

JPA requires an active transaction and a persistence context joined to the transaction when executing `executeUpdate()`. Without these conditions, the API may throw `TransactionRequiredException`. With Spring, the exception seen outside the repository may be wrapped or translated into the `DataAccessException` hierarchy. Therefore, inspect the entire cause chain when diagnosing. [Jakarta Persistence Query API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/query)

`@Modifying` does not replace `@Transactional`, does not create a connection with a separate auto-commit mode, and does not turn an invalid query syntax into a valid statement. Adding annotations by guesswork can mask the real issue: the call is running outside a transaction, going through the wrong proxy, or joining a transaction with different characteristics than expected.

## 2. Why does `save()` work while a new `@Query` fails?

CRUD methods inherited from the repository have transaction configuration provided by Spring Data JPA. However, additionally declared query methods, including methods using `@Query`, do not automatically get a transaction simply by sitting in an interface extending `JpaRepository`. Application-written `default` methods should also not be assumed to represent a transaction boundary. [Spring Data JPA: Transactionality](https://docs.spring.io/spring-data/jpa/reference/jpa/transactions.html)

For example, two consecutive lines in a class without a transaction:

```java
grants.save(grant);
grants.expireBefore(courseId, GrantStatus.ACTIVE, GrantStatus.EXPIRED,
                    cutoff, changedAt);
```

do not mean both execute inside the same transaction. `save()` can open and finish its own transaction; that transaction ends before the second line is called. If `expireBefore()` only has `@Modifying` and `@Query`, the second line still lacks a transaction.

Even if separate `@Transactional` annotations are added to both repository methods, they can still commit independently when the caller opens no shared transaction. If step two fails, data from step one may already have been committed. For a business operation requiring atomicity, the transaction should start at the service method encompassing all related steps.

## 3. Placing transactions by unit of work

A unit of work is a set of operations that must succeed together or be canceled together. When expiring access rights for a course, the service determines the conditions and timestamp for the change; the repository simply runs the corresponding statement.

```mermaid
sequenceDiagram
    participant C as Bên gọi
    participant P as Proxy giao dịch
    participant S as GrantExpiryService
    participant R as AccessGrantRepository
    participant D as Cơ sở dữ liệu
    C->>P: expireCourse(...)
    P->>D: Bắt đầu hoặc tham gia transaction
    P->>S: Gọi phương thức service
    S->>R: expireBefore(...)
    R->>D: Flush nếu cấu hình, rồi bulk update
    D-->>R: Số entity bị cập nhật
    R-->>S: int
    S-->>P: Trả kết quả
    P->>D: Commit nếu không có lỗi
    P-->>C: Trả kết quả sau khi hoàn tất giao dịch
```

The diagram depicts a call opening a new transaction. If the service joins an existing outer transaction, the final commit belongs to that outer boundary. An inner method returning normally does not prove the whole business operation committed.

### 3.1. Minimal entity for the example

Each public class below resides in its corresponding Java file, in the application's package or a scanned package. The example omits HTTP APIs to focus on the persistence layer.

```java
public enum GrantStatus {
    ACTIVE,
    EXPIRED
}
```

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "access_grant")
public class AccessGrant {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "course_id", nullable = false)
    private Long courseId;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 16)
    private GrantStatus status;

    @Column(name = "valid_until", nullable = false)
    private Instant validUntil;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @Version
    @Column(nullable = false)
    private Long version;

    protected AccessGrant() {
    }

    public AccessGrant(Long courseId, Instant validUntil, Instant createdAt) {
        this.courseId = Objects.requireNonNull(courseId);
        this.validUntil = Objects.requireNonNull(validUntil);
        this.updatedAt = Objects.requireNonNull(createdAt);
        this.status = GrantStatus.ACTIVE;
    }

    public Long getId() {
        return id;
    }

    public Long getCourseId() {
        return courseId;
    }

    public GrantStatus getStatus() {
        return status;
    }

    public Instant getValidUntil() {
        return validUntil;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }

    public Long getVersion() {
        return version;
    }
}
```

`validUntil <= cutoff` is the business condition: grants expiring right at the cutoff must also be processed. `changedAt` is passed in rather than reading a clock in multiple places, giving one update batch a consistent timestamp and making tests deterministic.

### 3.2. Modifying repository

```java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.time.Instant;

public interface AccessGrantRepository
        extends JpaRepository<AccessGrant, Long> {

    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("""
        update AccessGrant g
           set g.status = :targetStatus,
               g.updatedAt = :changedAt,
               g.version = g.version + 1
         where g.courseId = :courseId
           and g.status = :sourceStatus
           and g.validUntil <= :cutoff
        """)
    int expireBefore(
        @Param("courseId") Long courseId,
        @Param("sourceStatus") GrantStatus sourceStatus,
        @Param("targetStatus") GrantStatus targetStatus,
        @Param("cutoff") Instant cutoff,
        @Param("changedAt") Instant changedAt
    );
}
```

This method intentionally has no `@Transactional`: the service in the next step owns the boundary. If called directly outside a transaction, it must be caught rather than silently becoming its own commit unit.

JPQL uses entity and Java property names: `AccessGrant`, `courseId`, `validUntil`. If switching to native SQL, you must use table names, column names, and the target DBMS's syntax. The transaction requirement for data-modifying queries through JPA still applies.

### 3.3. Service owning the transaction boundary

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.Objects;

@Service
public class GrantExpiryService {
    private final AccessGrantRepository grants;

    public GrantExpiryService(AccessGrantRepository grants) {
        this.grants = grants;
    }

    @Transactional
    public int expireCourse(Long courseId, Instant cutoff, Instant changedAt) {
        Objects.requireNonNull(courseId);
        Objects.requireNonNull(cutoff);
        Objects.requireNonNull(changedAt);

        return grants.expireBefore(
            courseId,
            GrantStatus.ACTIVE,
            GrantStatus.EXPIRED,
            cutoff,
            changedAt
        );
    }
}
```

Use `org.springframework.transaction.annotation.Transactional` in this example. Callers must receive the Spring-managed service; instantiating manually with `new GrantExpiryService(...)` provides no transaction proxy.

The service fixes the state transition from `ACTIVE` to `EXPIRED`, rather than letting callers pass arbitrary source and target statuses. The status condition in `WHERE` also keeps repeated runs from re-updating grants already expired in a prior run. That is idempotent safety for this specific statement, not a guarantee that all other side effects of the workflow are safe to repeat.

### 3.4. When to place `@Transactional` directly on the repository?

If the method is genuinely a standalone operation, you can declare:

```java
@Transactional
@Modifying
@Query("update AccessGrant g set g.status = :status where g.courseId = :courseId")
int changeStatus(@Param("courseId") Long courseId,
                 @Param("status") GrantStatus status);
```

This is a different usage-contract choice. Do not add it to the service example merely to make a direct out-of-transaction call work. When the repository joins an existing transaction, the outer configuration still governs the effective transaction characteristics.

## 4. `readOnly`, propagation, and proxies can change outcomes

### 4.1. Outer read-only transaction

Suppose another service is declared as:

```java
@Transactional(readOnly = true)
public void inspectAndExpire(Long courseId, Instant cutoff, Instant changedAt) {
    expiryService.expireCourse(courseId, cutoff, changedAt);
}
```

With default `REQUIRED` propagation, `expireCourse()` joins the existing transaction. The write annotation on the inner method does not by default upgrade the outer transaction into a write transaction.

`readOnly` is a hint passed down to transaction components; exact effects depend on the transaction manager, JPA provider, and database. It can affect flush mode, dirty-checking optimizations, or cause the database to reject writes in some setups. Do not use `readOnly` as a data write-authorization mechanism. [Spring Data JPA: read-only transactions](https://docs.spring.io/spring-data/jpa/reference/jpa/transactions.html)

The primary fix is placing the data-modifying operation inside an appropriate write transaction boundary. Do not add `REQUIRES_NEW` out of habit. The new transaction can commit while the calling transaction rolls back afterward; that behavior is only correct when business logic accepts that independence.

### 4.2. Internal calls on the same object

In standard proxy mode, a method calling another method directly on the same object does not pass through the proxy again:

```java
public void runExpiry(Long courseId, Instant cutoff, Instant changedAt) {
    expireCourse(courseId, cutoff, changedAt);
}
```

If `runExpiry()` has no transaction, do not expect the annotation on `expireCourse()` to open a transaction for this internal call. You can put the boundary on a public method invoked via a Spring bean or extract the unit of work to another bean. Similarly, offloading work to an asynchronous thread does not automatically carry over the transaction bound to the current thread.

In applications with multiple data sources or multiple transaction managers, verify that the transaction is opened for the right persistence unit. Having some transaction somewhere in the application is not enough to prove the EntityManager executing the statement joined the right transaction.

## 5. Flush, clear, and commit solve different problems

Within a transaction two states can exist: data in the database and managed entities in the persistence context. Bulk queries act directly on the data without mutating loaded Java objects one by one.

| Operation | Meaning | What must not be inferred |
| --- | --- | --- |
| `flush()` | Pushes pending changes from persistence context as SQL statements | Does not mean committed |
| Bulk update/delete | Executes changes by query condition | Held objects are automatically synchronized |
| `clear()` | Detaches all managed entities from the persistence context | Does not start a new transaction |
| `commit()` | Completes the transaction successfully per database mechanics | Cannot no longer fail just because prior SQL ran |

In `@Modifying`, `flushAutomatically` requests a flush before executing the query and `clearAutomatically` requests a clear after execution. Both default to `false`. [Spring Data JPA: Modifying API](https://docs.spring.io/spring-data/jpa/docs/current/api/org/springframework/data/jpa/repository/Modifying.html)

### 5.1. Why does the example enable both?

Suppose the transaction modified an entity without flushing, then ran a bulk query followed by clear. If clear detaches the entity before its changes were synchronized, pending changes could be lost. Enabling flush beforehand synchronizes pending changes before clearing.

However, flush applies to the entire associated persistence context, which may include many entities beyond the `AccessGrant` set targeted by the statement. It can surface constraint violations early from other operations in the same transaction. Clear also affects all managed entities, not only the newly expired grants.

Therefore, this setting fits a well-defined unit of work. If a long flow holds many entities to continue mutating after a bulk operation, automatic clearing can detach them so subsequent edits are no longer tracked by dirty checking. Reorganize the flow or reload needed data; do not treat `clearAutomatically = true` as a harmless default for every repository method.

### 5.2. Already-loaded data can be stale

Suppose a `grant` was loaded while still `ACTIVE`. After the bulk statement, that Java variable does not automatically switch to `EXPIRED`. If the persistence context was not cleared, finding it again may return the exact same managed object. If cleared, the old variable still points to a detached object holding old values; you must re-read to get the new state.

Bulk updates do not synchronize the persistence context entity by entity. This is a property to design subsequent reads around, not a sign the transaction failed. [Jakarta Persistence specification, bulk update and delete](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)

Do not use `clear()` to explain refreshing all kinds of caches. Persistence context, second-level cache, and query cache are distinct layers; cache invalidation behavior also depends on the provider and query execution method, especially with SQL outside JPA.

## 6. Bulk still sits inside a transaction yet skips some entity mechanisms

A transaction guarantees atomicity within the scope it manages. It does not turn a bulk query into ordinary per-entity updates.

When choosing bulk, explicitly decide:

- Whether callbacks like `@PreUpdate` and `@PreRemove` are expected by business logic.
- Which statement updates auditing information, rather than expecting listeners to run per entity.
- For deletes, which other statements or database constraints handle child relationships.
- How optimistic locking rules should detect conflicts.

The example sets `updatedAt = :changedAt` and `version = version + 1` directly inside JPQL. Bulk updates skip the per-entity optimistic locking check that ordinary updates can perform. Incrementing version gives subsequent writes using an older version a chance to be detected as conflicts; it is not equivalent to checking `WHERE version = :expectedVersion` per record during the bulk batch itself. [Jakarta Persistence: CriteriaUpdate](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/criteria/CriteriaUpdate.html)

If business requirements demand validating rules, invoking callbacks, and checking versions individually per entity, consider loading and modifying entities in batches with appropriate batching. Saving SQL statement counts is not the sole criterion for choosing bulk.

Also distinguish derived delete methods from bulk delete queries declared with `@Query`: execution and lifecycle impact can differ. [Spring Data JPA: modifying queries and derived delete queries](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html)

## 7. Reading the returned count and rollback behavior properly

`@Modifying` methods typically return `int` for the updated/deleted count, or `void` when that number is unneeded. With JPQL, treat this as an execution result under JPA semantics, not a universal promise that only one physical SQL statement ran; mappings such as multi-table inheritance can lead to more complex execution.

Suppose `expireBefore()` returns `2`:

1. Two entities matching the statement's condition were processed at execution time.
2. The transaction may still be uncommitted.
3. A subsequent statement or the commit step itself can still fail.
4. If the transaction rolls back, `2` must not be recorded as durable completed changes.

A `0` value can also be completely valid: no active grants were due yet. If business logic requires at least one record, the service must turn that condition into an explicit decision. Do not by default throw an error whenever a statement returns `0`.

Under Spring's default rules, runtime exceptions and `Error` usually trigger rollback; checked exceptions need appropriate rollback rules to share the same behavior. When writing custom rules, choose exceptions that accurately represent business failure rather than broadening them indiscriminately. Rollback configuration at the transaction boundary must be considered alongside how callers handle exceptions.

A common bug is catching exceptions inside a transactional method and returning a success-looking value:

```java
try {
    // bulk update và các bước tiếp theo
} catch (RuntimeException ex) {
    return 0;
}
```

You cannot infer that the transaction can still commit or that rollback has completed cleanly. A persistence error may already have marked it rollback-only; the final outcome could be another exception when the transaction finishes. Handle exceptions only at a layer with enough context, preserve the root cause, and let the caller know the business operation failed. To retry, you generally must finish the failed transaction and start a fresh attempt at an appropriate boundary.

## 8. Testing transactions without accidentally masking bugs

An automated test wrapped in a transaction can let a repository succeed even though the service lacks `@Transactional`. In particular, `@DataJpaTest` is transactional by default and is insufficient to prove production transaction boundaries are right.

For this lesson, three key checks are:

| Scenario | Expected outcome |
| --- | --- |
| Call modifying repository directly, outside transaction | Missing-transaction error occurs |
| Call service via Spring bean | Two expired grants are updated and committed |
| Service joins outer transaction, then outer throws error | All bulk changes roll back |

The test below uses `@SpringBootTest` and deliberately avoids opening a transaction around each test. Fixtures are created and removed with `TransactionTemplate` for separate commits; the rollback test uses another explicit transaction. Run only on an isolated test database with a test-dedicated schema. Never run this data-writing test suite against an operational database.

```java
import jakarta.persistence.TransactionRequiredException;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.Instant;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class GrantExpiryTransactionTest {
    private static final Long COURSE = 51001L;
    private static final Long OTHER_COURSE = 51002L;
    private static final Instant CUTOFF =
        Instant.parse("2025-01-15T00:00:00Z");
    private static final Instant CHANGED_AT =
        Instant.parse("2025-01-15T00:00:05Z");

    @Autowired
    AccessGrantRepository grants;

    @Autowired
    GrantExpiryService service;

    @Autowired
    PlatformTransactionManager transactionManager;

    TransactionTemplate transactions;
    List<Long> ids = List.of();

    @BeforeEach
    void createCommittedFixtures() {
        transactions = new TransactionTemplate(transactionManager);
        ids = transactions.execute(status -> {
            Instant createdAt = CUTOFF.minusSeconds(86400);
            List<AccessGrant> fixtures = grants.saveAll(List.of(
                new AccessGrant(COURSE, CUTOFF.minusSeconds(1), createdAt),
                new AccessGrant(COURSE, CUTOFF, createdAt),
                new AccessGrant(COURSE, CUTOFF.plusSeconds(1), createdAt),
                new AccessGrant(OTHER_COURSE, CUTOFF.minusSeconds(1), createdAt)
            ));
            grants.flush();
            return fixtures.stream().map(AccessGrant::getId).toList();
        });
    }

    @AfterEach
    void deleteCommittedFixtures() {
        transactions.executeWithoutResult(status ->
            grants.deleteAllByIdInBatch(ids)
        );
    }

    @Test
    void repositoryRequiresAnExistingTransaction() {
        assertThatThrownBy(() -> grants.expireBefore(
            COURSE, GrantStatus.ACTIVE, GrantStatus.EXPIRED,
            CUTOFF, CHANGED_AT
        )).satisfies(error ->
            assertThat(hasCause(error, TransactionRequiredException.class))
                .isTrue()
        );

        assertThat(statusOf(ids.get(0))).isEqualTo(GrantStatus.ACTIVE);
    }

    @Test
    void serviceCommitsOnlyMatchingGrants() {
        int changed = service.expireCourse(COURSE, CUTOFF, CHANGED_AT);

        assertThat(changed).isEqualTo(2);
        assertThat(statusOf(ids.get(0))).isEqualTo(GrantStatus.EXPIRED);
        assertThat(statusOf(ids.get(1))).isEqualTo(GrantStatus.EXPIRED);
        assertThat(statusOf(ids.get(2))).isEqualTo(GrantStatus.ACTIVE);
        assertThat(statusOf(ids.get(3))).isEqualTo(GrantStatus.ACTIVE);
    }

    @Test
    void outerFailureRollsBackTheBulkUpdate() {
        assertThatThrownBy(() ->
            transactions.executeWithoutResult(status -> {
                int changed = service.expireCourse(COURSE, CUTOFF, CHANGED_AT);
                assertThat(changed).isEqualTo(2);
                throw new IllegalStateException("failure after bulk");
            })
        ).isInstanceOf(IllegalStateException.class)
         .hasMessage("failure after bulk");

        assertThat(statusOf(ids.get(0))).isEqualTo(GrantStatus.ACTIVE);
        assertThat(statusOf(ids.get(1))).isEqualTo(GrantStatus.ACTIVE);
    }

    private GrantStatus statusOf(Long id) {
        return transactions.execute(status ->
            grants.findById(id).orElseThrow().getStatus()
        );
    }

    private static boolean hasCause(Throwable error, Class<?> type) {
        for (Throwable current = error;
             current != null;
             current = current.getCause()) {
            if (type.isInstance(current)) {
                return true;
            }
        }
        return false;
    }
}
```

In the first test, `flushAutomatically = true` may cause the error to surface right at the flush step before the bulk statement is sent. What must be verified remains the contract: this repository method requires a caller transaction. Do not hardcode a single Spring wrapper exception name when the underlying JPA cause is what you intend to check.

The commit test re-reads using fresh transactions after the service returns. It does not rely on the state of old fixture objects. The rollback test also reads after the transaction was canceled; having received `changed == 2` inside is insufficient to conclude data was durably stored.

Two fixed course IDs are suitable only for a clean test database with non-overlapping fixtures. If running in parallel, generate distinct keys per test and clean up by created IDs. You should also run tests against the same database type as production when verifying locks, timeouts, native SQL, or DBMS-specific transaction characteristics.

## 9. Transaction size is an operational decision

A short bulk statement can still modify millions of rows. Large transactions can hold locks for a long time, generate heavy transaction logs, increase rollback duration, and make other threads wait. Do not infer that using bulk means all transaction costs are small.

When work must be split up, re-establish business guarantees:

- One transaction for the entire batch: easy to express all-or-nothing, yet lock scope and completion time can be large.
- One transaction per group of IDs: shrinks each commit scope, yet part of the work may already be finalized if a later group fails.
- Resuming from a checkpoint: requires persisting progress appropriately and keeping update conditions safe for re-execution.

JPQL bulk updates have no universal `LIMIT` syntax or `Pageable` parameter to automatically slice updated record counts. You can select a batch of IDs in a stable order and then update by that batch, while re-checking the status condition in the update statement. Concrete designs must also handle data changing between selection and update, as well as database parameter-count limits.

Transactions do not automatically resolve every race between two processes expiring grants concurrently. With a condition `status = ACTIVE`, the later run may return `0` because the other process updated first. If notifications or events follow, design how to bind side effects to the data commit, such as writing an outbox record in the same unit of work. Do not send success notifications solely based on a pre-commit return count.

A separate note for native SQL: DDL like `ALTER TABLE` has DBMS-dependent commit/rollback rules. Adding `@Modifying` and `@Transactional` does not make every DDL statement roll back like DML. The examples in this lesson focus on updating data with JPQL.

## 10. Diagnosing errors by execution boundary

| Symptom | Possibilities to check | Direction to address |
| --- | --- | --- |
| `TransactionRequiredException` | No transaction or EntityManager did not join the right transaction | Check invoked bean, proxy, transaction manager, and outermost method |
| `save()` succeeds yet bulk fails | `save()`'s transaction ended before the bulk call | Place transaction for the unit of work at the service |
| Works in tests, fails in real calls | Test transaction masked missing production boundary | Add a test calling the service outside test transactions |
| Re-read data is still stale | Observing stale entity in persistence context or detached variable | Check clear timing and re-read in an appropriate context |
| Statement returns positive count yet data unchanged afterward | Outer transaction rolled back or commit failed | Inspect transaction completion outcome and root exception |
| Inner method has `@Transactional` yet has no effect | Self-invocation, manual instantiation, or cross-thread call | Put boundary on call through an appropriate Spring bean |
| Writes inside a flow declared read-only | Outermost `readOnly` transaction is being reused | Fix read/write boundaries per business rules |
| Update batch causes long waits | Large record set, missing proper index, lock contention | Analyze execution plan and design transaction size |

When analyzing logs, correlate transaction start time, SQL statements, the first exception, and commit/rollback timestamps. Do not just look for an `UPDATE` line and conclude the business operation succeeded. Avoid logging all sensitive parameters merely to confirm a transaction exists.

## 11. Practice exercises

1. Keep the repository without `@Transactional`, temporarily remove the annotation from the service, and run a call outside a transaction. Identify the root exception, then restore the proper boundary.
2. Add an operation saving a statistics record after the bulk call inside the same service. Make this operation fail and verify both pieces of data roll back.
3. Load an `AccessGrant` before calling bulk in the same transaction; observe the loaded variable and the record re-read after clear. Explain why the two objects can have different states.
4. Test calling from an outer read-only transaction on the test database. Record the actual behavior of the current setup, without generalizing one provider's result to every environment.
5. Design batch processing for one million access grants. State clearly the scope of each commit, how to resume after failure, and protective conditions when re-running.

When explaining your design, point out who owns the transaction, who determines the final commit, which state lives in the persistence context, and which outcomes can only be confirmed after the transaction completes. Those four points turn a short bulk statement into a reliable part of the data-access layer.
