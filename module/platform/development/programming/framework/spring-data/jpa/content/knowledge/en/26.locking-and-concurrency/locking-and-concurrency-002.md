# Optimistic locking with @Version

When two transactions read the same entity and then update it based on their own read, the second write can overwrite the first transaction's change. Optimistic locking uses a version value to detect stale updates instead of silently overwriting them.

In JPA, `@Version` tells the provider which attribute represents the entity's revision. With Spring Data JPA, this mechanism works within the persistence lifecycle; you do not need to call a special repository method for ordinary updates.

This lesson explains the conceptual SQL, transactions, conflict handling, and testing with two transactions. It also distinguishes single-entity protection from multi-row rules, long-editing clients, and direct write paths outside the ORM.

## 1. The lost update problem

Suppose initial stock is `10`. Two transactions both read that value:

| Step | T1 | T2 |
|---:|---|---|
| 1 | Reads quantity=10 | |
| 2 | | Reads quantity=10 |
| 3 | Reserves 3, computes quantity=7 | |
| 4 | | Reserves 4, computes quantity=6 |
| 5 | Writes 7 and commits | |
| 6 | | Writes 6 and commits if no appropriate detection mechanism exists |

The outcome `6` lost T1's decrement of `3`. If both reservations succeeded, the right result for both intents would have to be `3`.

Exact behavior also depends on isolation, SQL statements, and the engine. However, you should not rely on "usually two people do not edit at the same time" to protect data that can be updated concurrently.

`@Version` adds a condition: a write succeeds only if the revision in the database is still the revision the transaction based its update on.

## 2. Mechanism of comparing and incrementing version

Suppose each transaction reads:

```text
id = 100
available_quantity = 10
version = 7
```

Conceptual SQL of T1:

```sql
update inventory_item
set available_quantity = 7,
    version = 8
where id = 100
  and version = 7;
```

If one row is updated, T1 succeeds and the row has version `8`. T2 then still relies on version `7`:

```sql
update inventory_item
set available_quantity = 6,
    version = 8
where id = 100
  and version = 7;
```

No matching row remains, so the provider detects a conflict instead of allowing a lost update.

These SQL statements are explanatory models. A provider may use parameters, update additional columns, or handle versions differently depending on the mapping. What must be protected is checking the old revision and updating the new revision according to the lifecycle. [Jakarta Persistence version attributes](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)

Do not write `entity.setVersion(entity.getVersion() + 1)` yourself to enable the mechanism. The version on the object is managed by the provider.

## 3. Mapping a versioned entity

```java
package com.example.inventory;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "inventory_item")
public class InventoryItem {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "available_quantity", nullable = false)
    private int availableQuantity;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected InventoryItem() {
    }

    public InventoryItem(int initialQuantity) {
        if (initialQuantity < 0) {
            throw new IllegalArgumentException("initial quantity must not be negative");
        }
        this.availableQuantity = initialQuantity;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (availableQuantity < quantity) {
            throw new IllegalStateException("not enough stock");
        }
        this.availableQuantity -= quantity;
    }

    public Long getId() {
        return id;
    }

    public int getAvailableQuantity() {
        return availableQuantity;
    }

    public Long getVersion() {
        return version;
    }
}
```

The example uses numeric `Long` because revisions are easy to interpret and can be null on an unpersisted entity. On initial persist, the provider initializes the version according to its mechanism; do not set an arbitrary initial value just to control new-entity detection.

According to Jakarta Persistence 3.1, portable version types include specified integral numeric types and `java.sql.Timestamp`. Each entity/hierarchy should have an appropriate version mapping, placed on the primary table per portable rules. [Version API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/Version.html)

Specific versions/providers may support additional types. If you choose an extension capability, document the dependency and test the real combination instead of assuming it is portable across all JPA implementations.

## 4. Using in Spring Data JPA

Repository:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface InventoryRepository extends JpaRepository<InventoryItem, Long> {
}
```

Service:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {
    private final InventoryRepository repository;

    public InventoryService(InventoryRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void reserve(Long id, int quantity) {
        InventoryItem item = repository.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("item not found"));
        item.reserve(quantity);
    }
}
```

The entity is loaded and modified within the same transaction. Dirty checking synchronizes changes and applies the version check when the provider writes data; there is no mandatory save call needed to trigger the mechanism on a managed entity.

A service transaction also allows rolling back other DB changes belonging to the same unit of work when a conflict occurs. If reading and writing happen in separate transactions without preserving an appropriate revision, the contract differs and must be designed explicitly.

## 5. Optimistic locking does not mean zero DB locks

The name "optimistic" describes how the application assumes conflicts will not occur on most reads, then checks when writing or verifying the version.

It does not mean an UPDATE takes zero locks. The database still uses whatever locking/MVCC mechanism is needed for writes. The difference is that the application does not by default hold a long-lived pessimistic read/write lock starting at the plain entity read.

Comparison:

| Perspective | Optimistic with version | Pessimistic via DB mechanism |
|---|---|---|
| When concurrency is detected/coordinated | Checks revision at write/lock-check time | Requests a lock according to lock mode upon access |
| When encountering contention | May report conflict, requiring handling/retry | May wait, time out, or deadlock |
| Fits when | Contention is infrequent, transactions are short | Certain contended data regions need early coordination |
| Protects every invariant? | No, depends on version scope | No, depends on data/lock scope |

Do not choose a mechanism from a pros/cons table alone. Measure conflict rate, transaction hold time, and business retryability.

## 6. Conflicts can surface at flush or commit

The provider may defer SQL. Therefore:

```java
item.reserve(quantity);
```

is not necessarily the exact line where the error is thrown. Even the business method body may have finished while the transaction interceptor still has to flush/commit before returning the result to the caller.

JPA `OptimisticLockException` can occur on an API call, flush, or commit; the active transaction is marked for rollback. [OptimisticLockException API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/OptimisticLockException.html)

Through Spring integration, the error can be translated into Spring's optimistic locking exception hierarchy, such as `ObjectOptimisticLockingFailureException` or a matching subtype. Do not catch a Hibernate exception class on a fixed line and ignore errors at the transaction boundary.

If you need early detection at a specific point, you can flush explicitly. Yet flush does not commit and does not turn an already-failed transaction into one you can continue using normally.

## 7. Do not swallow conflicts to return success

Inappropriate handling pattern:

```text
bắt optimistic lock exception
  → log nhẹ
  → tiếp tục dùng entity/context cũ
  → trả kết quả thành công
```

The transaction may already be rollback-only, and in-memory state no longer represents committed data.

Common options:

- Return a conflict response per the API contract and ask to reload data.
- Retry the entire unit of work when the intent can be safely re-executed.
- Switch to another concurrency-control mechanism if conflict rates are high and retries do not fit.

Do not send a "reserved" notification or perform external side effects before knowing the transaction outcome if they cannot be undone. You can use an outbox/after-commit pattern with a policy suited to the system.

## 8. Retries must re-read in a fresh transaction

With the example where T1 reserves `3` and T2 reserves `4`:

```text
T1 commit: stock=7
T2 conflict
T2 thử lại với transaction mới:
  đọc stock=7 và version mới
  kiểm tra nghiệp vụ
  giữ 4 → stock=3 nếu vẫn hợp lệ
```

Do not just update T2's entity version from `7` to `8` and write the value `6` computed from the stale read. Doing so skips re-reading and can still lose updates.

A retry process needs:

1. End the failed transaction.
2. Open a fresh context/transaction.
3. Re-read all data needed to make the decision.
4. Re-execute the command according to the original intent.
5. Enforce attempt limits, time limits, and appropriate backoff.
6. Prevent duplicate business effects if needed.

Retries are typically placed in a layer outside the transactional attempt so each attempt genuinely gets a fresh transaction. Do not wrap a loop around `flush` inside the same transaction already marked for rollback.

Not every command should auto-retry. An edit form based on stale user-viewed data usually needs the user to review the new changes rather than silently overwriting after the server reloads.

## 9. Transaction version vs client-read version

Suppose a user opens a form at version `5`. Someone else modifies the data to version `6`. Then the first update request arrives at the server.

If the server simply loads the latest `6`, assigns fields from the stale form, and commits, the JPA check may pass because nobody changed version `6` inside the new transaction. The client's stale intent went undetected.

To protect this case, the API needs to carry the revision the client relied upon, such as `expectedVersion`. The server compares it against the loaded entity before applying the command. The JPA check on write must still remain to guard the race window after that comparison.

Abbreviated example inside a transactional service:

```java
if (!java.util.Objects.equals(expectedVersion, item.getVersion())) {
    throw new IllegalStateException("client revision is stale");
}
item.reserve(quantity);
```

This is a request-contract check, not an assignment to the `@Version` field. If expectedVersion is mandatory, validate it up front rather than letting null silently skip the check.

If the response needs to return the new version within the same method, you can flush before building the DTO so the provider updates the version on the instance. Keep in mind that commit can still fail after flush, and do not add flush to every path just because one example needs the revision for a response.

## 10. Detached entities and merge

An entity loaded in an old context carries its version. Upon merge, the provider must check the version to detect a stale copy per the JPA contract.

Remember:

- `save` on a detached entity may choose merge.
- Merge returns the managed instance receiving the state; the input does not automatically become that instance itself.
- A null version or one overwritten by the client can cause wrong state detection.
- Merge is not a partial update of only the fields the client truly meant to edit.

For APIs, a DTO command followed by load-and-modify usually controls allowed fields and expected version more clearly than deserializing an entire entity from a payload and calling save.

Do not expose a public version setter as a way to "solve" stale revision errors. Revisions exist to detect conflicts, not as a number for clients to bump in order to win writes.

## 11. Is @Lock also needed?

For a versioned entity edited normally, the provider already checks the version on write. You do not need `@Lock(OPTIMISTIC)` on every `findById` just to make UPDATE include a version predicate.

Explicit lock modes are useful when you need to check the version of an entity that was read even without modifying it, or when you need to actively increment the revision under a specific contract.

Repository method example:

```java
import java.util.Optional;
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

@Lock(LockModeType.OPTIMISTIC)
@Query("select i from InventoryItem i where i.id = :id")
Optional<InventoryItem> findForVersionCheck(@Param("id") Long id);
```

This method snippet sits in the repository interface and is called within an appropriate transaction. `OPTIMISTIC_FORCE_INCREMENT` additionally requests incrementing the version even without ordinary business-field changes. Use the lock mode if you need that behavior; do not increment the version field manually. [Locking in Spring Data JPA](https://docs.spring.io/spring-data/jpa/reference/jpa/locking.html)

Do not interpret optimistic lock modes as `SELECT FOR UPDATE`. They are a different mechanism from pessimistic lock modes.

## 12. Version scope does not automatically propagate to all child entities

A version on `Order` does not by default increment for every direct change to an individual `OrderLine` across all mappings. Relationship ownership, which entity gets updated, and provider policies affect version increments.

If an invariant needs a shared aggregate revision:

- Identify all paths that mutate the relevant state.
- Choose the entity/version representing the invariant.
- Use an update/force-increment workflow or suitable locking mechanism for every participating writer.
- Test direct modifications to child entities or the inverse side as well.

Per-row `@Version` also does not prevent write skew when two transactions edit two different rows yet jointly violate a group-wide rule. Unversioned entities in a graph do not receive protection merely because the root of another graph has a version.

You need constraints, isolation/locking, or a coordination point matching the business scope.

## 13. Bulk updates, native SQL, and JDBC are separate paths

A JPQL bulk update or direct SQL statement normally does not run per-entity dirty checking. It does not automatically include the same version predicate/increment as updating a managed entity.

Example of a conditional update contract in SQL that may be needed:

```sql
update inventory_item
set available_quantity = :newQuantity,
    version = version + 1
where id = :id
  and version = :expectedVersion;
```

The application must check the affected row count and manage state/caches afterward. Do not copy this SQL everywhere while neglecting business rules or transactions.

If another writer changes quantity without changing version, a stale JPA entity might still use the old version to write and fail to detect that change. Therefore, all writers to the data must follow the same concurrency contract, or share another unified solution.

After bulk/native/JDBC operations, the persistence context and caches may hold stale state. Flush pending changes before needed, then refresh/clear/invalidate per design. Do not just add `@Modifying` to a query and treat all consistency concerns as handled.

## 14. Schema and existing data

An illustrative PostgreSQL table:

```sql
create table inventory_item (
    id bigint generated by default as identity primary key,
    available_quantity integer not null,
    version bigint not null,
    constraint ck_inventory_item_quantity check (available_quantity >= 0)
);
```

The JPA provider manages versions for new rows through the mapping. A database default matching the application's assumption is not mandatory if insert paths already provide the right value.

When adding a version column to an existing table:

1. Audit all existing writers and update paths.
2. Design column migration/backfill and non-null constraints.
3. Coordinate rollout so old writers do not silently bypass the version contract.
4. Test reading/writing legacy data and conflicts after the transition.

Simply adding a default `0` column is not enough. If old writers continue updating fields while keeping the version unchanged, optimistic locking protection on new writers can be bypassed.

Do not batch-update versions in production just to "sync numbers" without knowing which transactions currently hold which revisions. Versions are not sequence numbers for making reports look tidy.

## 15. Testing two EntityManagers reading the same revision

The following test illustrates a schedule with two independent persistence contexts. The environment needs an appropriate database/isolation so the schedule reaches the version check, such as PostgreSQL READ_COMMITTED. Running under stronger isolation may hit a different database concurrency error before seeing the exact illustrative exception.

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.OptimisticLockException;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest
class OptimisticVersionIntegrationTest {
    @Autowired
    EntityManagerFactory entityManagerFactory;

    @Test
    void rejectsTheSecondStaleWriter() {
        Long id = createCommittedItem();
        EntityManager first = entityManagerFactory.createEntityManager();
        EntityManager second = entityManagerFactory.createEntityManager();

        try {
            first.getTransaction().begin();
            second.getTransaction().begin();

            InventoryItem a = first.find(InventoryItem.class, id);
            InventoryItem b = second.find(InventoryItem.class, id);
            assertThat(a.getVersion()).isEqualTo(b.getVersion());

            a.reserve(3);
            first.getTransaction().commit();

            b.reserve(4);
            assertThatThrownBy(second::flush)
                    .isInstanceOf(OptimisticLockException.class);
        }
        finally {
            rollbackIfActive(first);
            rollbackIfActive(second);
            first.close();
            second.close();
        }

        EntityManager verification = entityManagerFactory.createEntityManager();
        try {
            InventoryItem loaded = verification.find(InventoryItem.class, id);
            assertThat(loaded.getAvailableQuantity()).isEqualTo(7);
        }
        finally {
            verification.close();
            deleteCommittedItem(id);
        }
    }

    private Long createCommittedItem() {
        EntityManager em = entityManagerFactory.createEntityManager();
        try {
            em.getTransaction().begin();
            InventoryItem item = new InventoryItem(10);
            em.persist(item);
            em.getTransaction().commit();
            return item.getId();
        }
        finally {
            rollbackIfActive(em);
            em.close();
        }
    }

    private void deleteCommittedItem(Long id) {
        EntityManager em = entityManagerFactory.createEntityManager();
        try {
            em.getTransaction().begin();
            InventoryItem item = em.find(InventoryItem.class, id);
            if (item != null) {
                em.remove(item);
            }
            em.getTransaction().commit();
        }
        finally {
            rollbackIfActive(em);
            em.close();
        }
    }

    private static void rollbackIfActive(EntityManager em) {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
    }
}
```

The test uses resource-local EntityManagers managed directly by the test and places no wrapping test transaction around it. It does not share a managed instance between the two sides, so matching versions genuinely come from two independent loads.

In a real suite, manage cleanup even for cases where the test fails before the verification block, for example with a fixture having independent teardown. The illustrative test focuses on the stale-writer schedule; it is not a full stress-test harness.

If you want to verify Spring's exception translation, call the service/repository through its proxy in a separate test with an appropriate transaction boundary. The raw EntityManager test mainly confirms JPA/provider semantics.

## 16. Genuine concurrency testing and API contracts

The test schedule above can be driven on a single thread because two transactions are opened separately and both read before the first commit. For stress/race tests or multiple lock types, add independent workers, latches/barriers, and deadlines.

Check:

- Both sides read the same revision before allowing writes.
- No shared first-level cache across threads.
- Pool has enough connections for the test schedule.
- Expected count of succeeded/failed transactions.
- Final state matches the committed commands.
- Retries do not repeat a business intent beyond allowed attempts.
- Expected version from stale clients is rejected per contract.

Do not use a long sleep and assume both threads have finished reading. At the same time, do not assert that the exception always fires on the exact same line if the provider/isolation permits deferring until commit.

## 17. Distinguishing normal conflicts from design issues

Some optimistic conflicts are expected outcomes under contention. Track conflict rates by use case or entity type with bounded values, along with retry counts and latency.

Signs requiring review:

- A hot row is updated very many times per second.
- Transactions hold entities too long while making network calls or waiting on users.
- Excessive retries increase load and trigger even more conflicts.
- Version is incremented for unrelated changes that do not share the same contention domain.
- Raw SQL writers do not coordinate with version.

Options can include shorter transactions, conditional updates, reducing contention, splitting the data model, or pessimistic locking in an appropriate scope. Do not simply increase retry counts to hide a bottleneck.

## 18. Common mistakes

| Misconception | Consequence | Direction to address |
|---|---|---|
| Having `@Version` means no transaction ever fails | Failing to handle valid conflicts | Design response/retry per business rules |
| Incrementing version manually in a setter | Breaks the provider contract | Only read version; use lock mode when intentionally incrementing |
| Save succeeding means committed | Reporting success before flush/commit errors | Handle at the right transaction boundary |
| Catching conflict and continuing the old context | Transaction/state no longer valid | Roll back and open a fresh transaction if retrying |
| Server loads latest so stale forms are detected | Client's stale intent still overwrites | Send and validate expected version |
| One root version protects all child entities | Graph/multi-row invariants can break | Design explicit aggregate revision/locking |
| Bulk updates automatically have optimistic checks | Writers skip or fail to increment version | Manage version and caches for bulk/raw paths |
| Calling find twice on the same EntityManager produces two competing copies | Actually the same managed instance | Use independent contexts/transactions |
| Optimistic means zero DB locks | Misunderstanding lock waits during UPDATE | Distinguish application strategy from DB write mechanics |
| Version is a sequential business code | Couples to runtime details | Use revision for concurrency, separate business identifier |

## 19. Practice exercises

With the versioned inventory entity:

1. Persist a row and observe the version managed by the provider.
2. Load the same row into two independent contexts and modify via two different commands.
3. Let the first side commit and confirm the second side does not silently overwrite the newer version.
4. Read the final state using a fresh context and match it against committed commands.
5. Add bounded retries outside the transactional attempt, re-read, and verify business logic.
6. Test a request with a stale expectedVersion to distinguish stale clients from in-transaction races.
7. Test a JDBC/bulk path in the lab and identify what must be added to preserve version and state/caches.
8. Give an example of a multi-row rule that a single row's version is insufficient to protect.

Record the provider, database, isolation, and where the error is detected. A proper concurrency exception can be proof that protection is working, yet it must be interpreted alongside data outcomes and the retry policy.

## 20. Completion criteria

After this lesson, you should be able to:

- Map version with the right type and placement and let the provider manage it.
- Explain the conceptual SQL checking the old revision and updating the new revision.
- Use a transaction to read/modify entities within the same unit of work.
- Handle conflicts at API calls, flush, or commit per infrastructure.
- Retry the entire work in a fresh transaction when safe to re-execute.
- Guard against stale clients using revisions in the request contract when needed.
- Understand limitations with relationships, multi-row invariants, and non-ORM writers.
- Test with two independent contexts and verify final state, not merely checking that an annotation exists.

`@Version` turns a stale overwrite into a detectable conflict. Business correctness still requires explicit decisions on when to reject, when to re-read and retry, and which writers must all adhere to that revision contract.
