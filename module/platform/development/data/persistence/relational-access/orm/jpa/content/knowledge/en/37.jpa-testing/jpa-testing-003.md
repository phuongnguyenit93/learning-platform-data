# Testing persist, find, merge, remove, and the Entity Lifecycle in JPA

The Java Persistence API (JPA) provides more than commands to save, find, update, and delete data. It maintains a **persistence context**, tracks Java entity instances, decides when to issue SQL, and coordinates with database transactions. Consequently, a test that merely calls `persist()` and checks `id != null` may look as if it proved data was saved, even though the transaction has not committed and could still roll back. Likewise, `find()` in the same persistence context may immediately return the already-managed instance without re-reading the row from the database.

This lesson, part of the **JPA Testing** chapter, demonstrates how to properly verify the four core operations:

- `EntityManager.persist(entity)`: admits a new entity into the persistence context.
- `EntityManager.find(EntityClass, id)`: looks up an entity by primary key.
- `EntityManager.merge(entity)`: copies state from a new/detached entity into a **returned managed instance**.
- `EntityManager.remove(entity)`: marks a managed entity for deletion upon transaction synchronization.

We also test **new, managed, detached, and removed** states, flush/commit/rollback, dirty checking, lifecycle callbacks, `@Version`, cascade, `orphanRemoval`, lazy loading, database constraints, and Spring Data JPA. The goal is to distinguish guarantees made by the **JPA contract** from implementation-specific behavior of Hibernate, EclipseLink, or the database.

---

## 1. Three Questions That Determine the Quality of a JPA Test

Before writing an assertion, answer:

1. Is the entity currently **new, managed, detached, or removed**?
2. Are we in the **same EntityManager/transaction** or a fresh persistence context and transaction?
3. Does the assertion aim to prove **Java state**, **flushed SQL**, or **committed database state**?

Example:

~~~java
Document document = new Document("D-001", "Draft");
em.persist(document);
assertNotNull(document.getId());
~~~

This does not prove the transaction committed. The ID may be assigned by the provider or database before commit. A constraint failure or error on a later statement can still roll back the entire transaction.

Comparison table:

| Verification method | What it proves | What it does NOT prove |
|---|---|---|
| `assertEquals` on getter | Value of the current Java object | Database received an UPDATE |
| `em.contains(entity)` | Entity belongs to current persistence context | Row has committed |
| `em.flush()` returns normally | Provider synchronized pending operations within transaction | Transaction has committed |
| `tx.commit()` returns normally | Transaction confirmed complete by manager/database | External events also succeeded |
| `find()` in same EM | Identity map or database returned a managed entity | A fresh transaction sees the data |
| Fresh EM + new transaction readback | Verifies DB state after prior transaction | All replicas are synchronized |

A good test places assertions at the **exact right boundary**.

---

## 2. The Four Entity States

~~~text
           new / transient
                |
             persist()
                v
             MANAGED
             /     \
         detach()  remove()
           |         |
           v         v
        DETACHED   REMOVED
           |         |
         merge()    flush/commit
           |         |
           v         v
      managed COPY  DELETE

close()/clear() also transition managed entities to detached.
find() normally loads an entity into the managed state.
~~~

### 2.1. New/Transient

A newly instantiated object created via a Java constructor, not yet managed by the JPA provider.

~~~java
Document doc = new Document("DOC-1", "Draft");
assertFalse(em.contains(doc));
~~~

### 2.2. Managed

After a successful `persist`, the new object is typically managed in the persistence context. Any changes to persistent fields of a managed entity are tracked for dirty checking.

### 2.3. Detached

After `detach`, `clear`, or `close`, the object leaves the persistence context. Setters still modify Java state, yet do not automatically write to the database.

### 2.4. Removed

Calling `remove` on a managed entity marks it for deletion. SQL DELETE may execute at flush/commit; durable deletion is only confirmed upon successful commit.

### 2.5. Note on Cascade

State transitions can cascade to related entities if mappings specify `CascadeType.PERSIST`, `MERGE`, `REMOVE`, `DETACH`, or `ALL`. Testing a single entity alone does not verify the full graph.

---

## 3. What to Test with Mocks vs. a Real Database?

| Level | Used to test | Insufficient for testing |
|---|---|---|
| Unit test with mock repository | Validation, error mapping, service orchestration | Actual entity mapping/SQL |
| JPA integration test | persist/find/merge/remove, L1 context, callbacks, constraints | End-to-end external API |
| Spring repository slice test | Repository methods, JPQL, Hibernate integration | Real commits if test rolls back by default |
| Full integration test | HTTP, security, service transactions, database | Race timing without controlled concurrency |
| Concurrency/fault test | Optimistic locks, retries, DB transaction behavior | Untested topologies |

A mock:

~~~java
when(repository.findById(42L))
    .thenReturn(Optional.empty());
~~~

helps test how a service reacts to an empty result. It cannot prove `@Version` or foreign keys work. To verify those semantics, you need a running JPA provider and database.

If production uses PostgreSQL, MySQL, Oracle, or SQL Server, testing on H2 has limited value: syntax, collation, isolation, constraints, and generated IDs may differ.

---

## 4. Sample Entity for Testing

~~~java
package com.example.jpa.domain;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(
    name = "test_document",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_test_document_code",
        columnNames = "code"
    )
)
public class Document {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(nullable = false, unique = true)
    private String code;

    @Column(nullable = false)
    private String title;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "updated_at")
    private Instant updatedAt;

    @Version
    private long version;

    @Transient
    private int postLoadCalls;

    @Transient
    private int preUpdateCalls;

    @Transient
    private int preRemoveCalls;

    protected Document() {}

    public Document(String code, String title) {
        this.code = code;
        this.title = title;
    }

    public Long getId() { return id; }
    public String getCode() { return code; }
    public String getTitle() { return title; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }
    public long getVersion() { return version; }
    public int getPostLoadCalls() { return postLoadCalls; }
    public int getPreUpdateCalls() { return preUpdateCalls; }
    public int getPreRemoveCalls() { return preRemoveCalls; }

    public void rename(String newTitle) {
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException("Title required");
        }
        title = newTitle.strip();
    }

    @PrePersist
    void beforePersist() {
        title = title.strip();
        if (createdAt == null) {
            createdAt = Instant.now();
        }
    }

    @PreUpdate
    void beforeUpdate() {
        updatedAt = Instant.now();
        preUpdateCalls++;
    }

    @PostLoad
    void afterLoad() {
        postLoadCalls++;
    }

    @PreRemove
    void beforeRemove() {
        preRemoveCalls++;
    }
}
~~~

### 4.1. Why Are These Fields Included?

- `id`: tests generated keys and the identity map.
- `code`: UNIQUE business key, tests DB constraints.
- `title`: persistent field to test dirty checking/merge.
- `createdAt/updatedAt`: callback-controlled local state.
- `version`: optimistic locking.
- Three `@Transient` counters: observe callbacks without persisting them to the database.

### 4.2. Database/Provider

`GenerationType.SEQUENCE` fits databases supporting sequences. If the DB lacks sequence support, adjust the strategy in the test persistence unit. Do not treat key generator differences as a lifecycle operation failure.

### 4.3. @Transient Counters Are Not Persistent

After loading from a fresh transaction, counters start at Java defaults and may be updated by callbacks. Never assert that a counter from a previous transaction was preserved in the DB.

---

## 5. RESOURCE_LOCAL Test Fixture

A JUnit 5 integration test can create `EntityManagerFactory` in `@BeforeAll` and close it in `@AfterAll`. Each test uses a new EntityManager.

~~~java
import jakarta.persistence.*;
import org.junit.jupiter.api.*;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

class DocumentJpaTest {

    static EntityManagerFactory emf;

    @BeforeAll
    static void init() {
        emf = Persistence.createEntityManagerFactory(
            "jpa-lifecycle-test"
        );
    }

    @AfterAll
    static void stop() {
        if (emf != null) {
            emf.close();
        }
    }

    static String uniqueCode() {
        return "DOC-" + UUID.randomUUID();
    }
}
~~~

The test's `META-INF/persistence.xml` must properly define the persistence unit, datasource, provider, and schema setup. When using Spring/JTA, do not apply the `EntityTransaction` pattern below to a container-managed EntityManager.

### 5.1. Do Not Share an EntityManager Across Test Cases

EntityManager is not thread-safe and holds a first-level cache. Sharing one EM can hide bugs tests need to catch and cause hidden cross-test interference.

### 5.2. Fixture Data

Use random or isolated per-test codes, reset the schema, or use appropriate transaction cleanup. Avoid letting two tests collide on the same UNIQUE key unexpectedly.

---

## 6. Helper for Creating Independent Transactions

~~~java
import jakarta.persistence.*;
import java.util.function.Function;

public final class JpaTx {

    private JpaTx() {}

    public static <T> T execute(
            EntityManagerFactory emf,
            Function<EntityManager, T> work) {

        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            T result = work.apply(em);

            tx.commit();
            return result;
        } catch (RuntimeException | Error failure) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
            }
            throw failure;
        } finally {
            em.close();
        }
    }
}
~~~

Each call to `JpaTx.execute` typically has its own persistence context and `RESOURCE_LOCAL` transaction. The helper closes the EM after committing.

### 6.1. Why Return After Commit?

The `work` callback might return an ID while commit fails. The helper returns normally only after `tx.commit()` completes without throwing an exception.

### 6.2. Do Not Use the Helper as Proof of Rollback After Connection Loss

If the DB committed yet the ACK to the JDBC client was lost, an exception on commit is not sufficient to conclude rollback occurred. That scenario requires operation identity / idempotency / reconciliation, unlike normal CRUD tests.

### 6.3. Fixture Function

~~~java
static Long persistFixture() {
    return JpaTx.execute(emf, em -> {
        Document doc = new Document(
            uniqueCode(), "Initial title"
        );
        em.persist(doc);
        em.flush();
        return doc.getId();
    });
}
~~~

This function belongs inside the test class, uses the declared helper, and guarantees the transaction commits before returning the ID. Do not call it repeatedly expecting multiple fixtures to share the same code.

---

## 7. Testing persist: new → managed

~~~java
@Test
void persist_newEntity_becomesManaged() {
    JpaTx.execute(emf, em -> {
        Document doc = new Document(
            uniqueCode(), "  New title  "
        );

        assertFalse(em.contains(doc));
        assertNull(doc.getId());

        em.persist(doc);

        assertTrue(em.contains(doc));

        em.flush();

        assertNotNull(doc.getId());
        assertEquals("New title", doc.getTitle());
        assertNotNull(doc.getCreatedAt());

        return null;
    });
}
~~~

### 7.1. What Do the Assertions Prove?

`contains` proves managed state. The `title`/`createdAt` fields demonstrate `@PrePersist` handling local state. `id` after flush shows the entity received a key in the test setup.

### 7.2. Do Not Assert Commit Solely from contains

When calling `contains` inside the transaction, the provider manages the object, yet the transaction could still roll back. This test uses a committing helper, though assertions inside the lambda still reflect only the pre-commit point.

### 7.3. Do Not Assert Immediate ID Assignment Across All Strategies

With `IDENTITY`, the ID may require a database INSERT; with `SEQUENCE` or assigned UUIDs, the provider might know it sooner. Assert IDs after flush/commit to avoid unnecessary timing dependencies.

---

## 8. Testing persist–commit–find in a Fresh Context

~~~java
@Test
void persist_afterCommit_isVisibleInFreshContext() {
    String code = uniqueCode();

    Long id = JpaTx.execute(emf, em -> {
        Document doc = new Document(
            code, "  Contract  "
        );
        em.persist(doc);
        em.flush();
        return doc.getId();
    });

    Document loaded = JpaTx.execute(
        emf,
        em -> em.find(Document.class, id)
    );

    assertNotNull(loaded);
    assertEquals(id, loaded.getId());
    assertEquals(code, loaded.getCode());
    assertEquals("Contract", loaded.getTitle());
    assertNotNull(loaded.getCreatedAt());
}
~~~

Two calls create two contexts; the entity from the first transaction cannot be retrieved merely because it stayed in the first EM's identity map.

### 8.1. Why Is a Fresh Context Needed?

Calling `find` right after `persist` in the same EM may return the exact instance just persisted. Such a test does not prove the row was committed to the database.

### 8.2. After the Helper Returns

`loaded` is detached because the second EM closed. Already-loaded basic fields can still be read; uninitialized lazy associations may fail if accessed after close.

### 8.3. "Reading in a Fresh EM" Does Not Necessarily Mean "Reading via Physical SQL"

The provider may use an L2 cache. If asserting SQL SELECT counts, enable instrumentation or disable L2/query caches in the test. For critical DB state verification, configure an authoritative read source and clear transaction boundaries.

---

## 9. Testing find: Existing vs. Missing Row

~~~java
@Test
void find_existingId_returnsEntity() {
    Long id = persistFixture();

    JpaTx.execute(emf, em -> {
        Document doc = em.find(Document.class, id);

        assertNotNull(doc);
        assertEquals(id, doc.getId());
        assertTrue(em.contains(doc));

        return null;
    });
}

@Test
void find_missingId_returnsNull() {
    JpaTx.execute(emf, em -> {
        Document doc = em.find(
            Document.class, Long.MAX_VALUE
        );

        assertNull(doc);
        return null;
    });
}
~~~

`EntityManager.find` has an entity-or-null contract for PK lookup. It does not throw `NoResultException` when no record exists. `NoResultException` is typical of `Query.getSingleResult()`.

### 9.1. Be Careful with Nonexistent IDs

In a shared test database, a guessed ID value might exist by coincidence. Prefer a disposable schema/database or a fixture strategy that guarantees the ID does not exist.

### 9.2. Do Not Catch Every Exception and Treat It as Not Found

A connection/query/transaction failure is not proof of a missing row. `assertNull` should run on a successful `find` result.

---

## 10. Persistence Context Identity Map: Two Finds, One Instance

~~~java
@Test
void find_sameIdentityInOneContext_returnsSameInstance() {
    Long id = persistFixture();

    JpaTx.execute(emf, em -> {
        Document first = em.find(
            Document.class, id
        );

        Document second = em.find(
            Document.class, id
        );

        assertNotNull(first);
        assertSame(first, second);

        return null;
    });
}
~~~

### 10.1. assertSame Differs from assertEquals

`assertSame` checks whether two variables share the same Java reference. `assertEquals` might rely on the entity's `equals` method, such as comparing IDs.

### 10.2. Why Might a Second SELECT Not Fire?

The first-level cache maintains one managed instance per persistent identity. Calling `find` with the same ID in the same EM lets the provider return from context without re-querying the database.

### 10.3. Do Not Use This Test to Verify Committed Visibility

It proves identity map behavior, not that another transaction sees the data.

---

## 11. Dirty Checking: Managed Entities Synchronize Automatically

~~~java
@Test
void managedMutation_isPersistedWithoutMerge() {
    Long id = persistFixture();

    JpaTx.execute(emf, em -> {
        Document doc = em.find(
            Document.class, id
        );

        doc.rename("Updated while managed");

        assertTrue(em.contains(doc));

        // Do not call persist, merge, or repository.save.
        return null;
    });

    String title = JpaTx.execute(emf, em ->
        em.find(Document.class, id).getTitle()
    );

    assertEquals("Updated while managed", title);
}
~~~

This is an important example: when an entity is managed in a transaction, JPA typically detects changed persistent state at flush/commit.

### 11.1. Setters Do Not Emit SQL Immediately

`doc.rename` modifies Java state. The SQL UPDATE is issued when the provider synchronizes the persistence context, which may happen at flush or commit.

### 11.2. Do Not Call merge on a Managed Entity Just to "Save"

Merging an already-managed entity is generally unnecessary for updating basic state; use domain methods to update state and let dirty checking handle synchronization.

---

## 12. Flush and Commit Are Not Synonymous

~~~java
@Test
void flush_thenRollback_doesNotCommitRow() {
    String code = uniqueCode();

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Document doc = new Document(
            code, "Uncommitted"
        );
        em.persist(doc);
        em.flush();

        assertNotNull(doc.getId());

        tx.rollback();
    } finally {
        if (tx.isActive()) {
            tx.rollback();
        }
        em.close();
    }

    Long count = JpaTx.execute(emf, check ->
        check.createQuery(
            """
            SELECT COUNT(d) FROM Document d
            WHERE d.code = :code
            """,
            Long.class
        )
        .setParameter("code", code)
        .getSingleResult()
    );

    assertEquals(0L, count);
}
~~~

### 12.1. What Is Proven?

No row exists after rollback even though `flush()` and ID generation succeeded.

### 12.2. Sequence Gaps Are Normal

Allocated IDs may be skipped after rollback. Never assert sequential or gapless IDs.

### 12.3. Callbacks May Run Before Rollback

`@PostPersist` is not after-commit. A callback that ran can still correspond to a rolled-back DB transaction.

---

## 13. Rollback Due to an In-Transaction Error

~~~java
@Test
void exceptionBeforeCommit_discardsPersistedEntity() {
    String code = uniqueCode();

    assertThrows(
        IllegalStateException.class,
        () -> JpaTx.execute(emf, em -> {
            em.persist(
                new Document(code, "Rollback me")
            );
            em.flush();

            throw new IllegalStateException(
                "Simulated application failure"
            );
        })
    );

    Long count = JpaTx.execute(emf, em ->
        em.createQuery(
            """
            SELECT COUNT(d) FROM Document d
            WHERE d.code = :code
            """,
            Long.class
        )
        .setParameter("code", code)
        .getSingleResult()
    );

    assertEquals(0L, count);
}
~~~

This is a transaction test, not merely an exception test. The key assertion occurs in a **fresh transaction** after rollback.

### 13.1. Distinguishing Application Exceptions from Database Errors

A runtime exception thrown before commit is rolled back by the helper; a database constraint failure also typically causes the transaction to fail, though it may arise at flush or commit.

### 13.2. Do Not Keep a Broken EM to Verify Results

After a serious persistence exception, the transaction may already be marked rollback-only. Roll back/close and verify with a fresh EM.

---

## 14. Testing detach: Entity Is No Longer Managed

~~~java
@Test
void detach_mutationsAreNotAutomaticallyStored() {
    Long id = persistFixture();

    Document detached = JpaTx.execute(
        emf,
        em -> em.find(Document.class, id)
    );

    detached.rename("Changed only in Java");

    String stored = JpaTx.execute(emf, em ->
        em.find(Document.class, id).getTitle()
    );

    assertEquals("Initial title", stored);
}
~~~

The helper closes the EM after the first transaction, so `detached` is no longer managed.

### 14.1. Explicit detach

~~~java
Document doc = em.find(Document.class, id);
assertTrue(em.contains(doc));

em.detach(doc);
assertFalse(em.contains(doc));
~~~

### 14.2. close and clear

`em.close()` detaches all managed entities in that context. `em.clear()` likewise evicts all managed instances; `detach(entity)` targets a single entity, cascading `DETACH` if mapped.

### 14.3. Detached Setters Still Mutate Java State

Do not expect getters to revert automatically when an entity is detached. The database retains the old value until a managed instance is updated and committed.

---

## 15. Testing clear and Identity

~~~java
@Test
void clear_nextFindReturnsDifferentManagedInstance() {
    Long id = persistFixture();

    JpaTx.execute(emf, em -> {
        Document first = em.find(
            Document.class, id
        );

        em.clear();

        assertFalse(em.contains(first));

        Document second = em.find(
            Document.class, id
        );

        assertNotNull(second);
        assertNotSame(first, second);
        assertTrue(em.contains(second));
        return null;
    });
}
~~~

### 15.1. Clearing Before Flush Can Discard Pending State

If you mutate a managed Document and call `clear()` before flushing, unsynchronized changes may be dropped. Tests intending to preserve changes must explicitly flush before clearing or commit before opening a fresh context.

### 15.2. Do Not Use clear Instead of Rollback

`clear` only affects the persistence context; it does not abort the transaction or undo flushed SQL.

---

## 16. Testing merge: Detached → Managed Copy

~~~java
@Test
void merge_detachedStateIsCopiedToManagedInstance() {
    Long id = persistFixture();

    Document detached = JpaTx.execute(
        emf,
        em -> em.find(Document.class, id)
    );

    detached.rename("Edited offline");

    JpaTx.execute(emf, em -> {
        assertFalse(em.contains(detached));

        Document managed = em.merge(detached);

        assertTrue(em.contains(managed));
        assertFalse(em.contains(detached));
        assertNotSame(detached, managed);
        assertEquals(id, managed.getId());
        assertEquals(
            "Edited offline", managed.getTitle()
        );

        return null;
    });

    String stored = JpaTx.execute(emf, em ->
        em.find(Document.class, id).getTitle()
    );

    assertEquals("Edited offline", stored);
}
~~~

### 16.1. The Most Important Point About merge

`merge(detached)` **does not attach the detached argument**. The provider creates or finds a managed instance, copies state into it, and returns the managed instance to the caller.

### 16.2. Do Not Edit Detached After Merge

~~~java
Document managed = em.merge(detached);
detached.rename("Changed after merge"); // Not automatically synchronized.
managed.rename("The managed change");   // Tracked.
~~~

### 16.3. Result Also Depends on Dirty State and Version

If the detached snapshot did not actually alter persistent state, do not assume a SQL UPDATE will fire. With version conflicts, exceptions may arise at merge, flush, or commit.

---

## 17. Merge When Context Already Contains Managed Entity

~~~java
@Test
void merge_usesAlreadyManagedInstanceForSameIdentity() {
    Long id = persistFixture();

    Document detached = JpaTx.execute(
        emf,
        em -> em.find(Document.class, id)
    );

    detached.rename("Detached value");

    JpaTx.execute(emf, em -> {
        Document alreadyManaged =
            em.find(Document.class, id);

        Document result = em.merge(detached);

        assertSame(alreadyManaged, result);
        assertEquals(
            "Detached value", result.getTitle()
        );

        return null;
    });
}
~~~

### 17.1. Two Java Objects, One Persistent Identity

Detached and managed objects can share the same ID, yet only one is managed in the current context.

### 17.2. Stale Detached Snapshots Can Cause Lost Data

If a managed instance already holds newer changes and is merged with stale state from a detached object, the application risks overwriting data. `@Version` and command-specific patch logic help control this—do not turn `merge` into a generic "save any DTO" mechanism.

---

## 18. Merging a New Entity

~~~java
@Test
void merge_newEntity_returnsManagedCopy() {
    String code = uniqueCode();

    Long id = JpaTx.execute(emf, em -> {
        Document input = new Document(
            code, "Created through merge"
        );

        Document managed = em.merge(input);

        assertNotSame(input, managed);
        assertFalse(em.contains(input));
        assertTrue(em.contains(managed));

        em.flush();
        return managed.getId();
    });

    assertNotNull(id);

    Document loaded = JpaTx.execute(
        emf,
        em -> em.find(Document.class, id)
    );

    assertEquals(
        "Created through merge", loaded.getTitle()
    );
}
~~~

### 18.1. Why Is persist Usually Clearer?

For a new entity, `persist` manages the exact input instance; `merge` applies copy semantics. Performance/SQL of `merge` can differ because the provider has to determine entity state.

### 18.2. Merge Is Not a Portable Upsert Contract

Do not rely on `merge` as an atomic `INSERT ... ON CONFLICT DO UPDATE` for business keys. It follows entity state/identity semantics and does not resolve duplicate creates or races on its own.

---

## 19. Persisting a Detached Entity Is Misuse

`persist` is intended for new entities. Calling it on a detached entity may throw `EntityExistsException` or a related `PersistenceException` at `persist`, `flush`, or `commit` depending on the provider and scenario.

~~~java
@Test
void persist_detachedIsNotAnUpdateOperation() {
    Long id = persistFixture();

    Document detached = JpaTx.execute(
        emf,
        em -> em.find(Document.class, id)
    );

    assertThrows(
        RuntimeException.class,
        () -> JpaTx.execute(emf, em -> {
            em.persist(detached);
            em.flush();
            return null;
        })
    );
}
~~~

The test intentionally catches a broad superclass to illustrate that exceptions may be wrapped; in a real suite, assert the exact exception/cause appropriate for the provider/DB in use.

### 19.1. Do Not Use persist to "Save Existing"

The simplest way to update is to load the managed entity within a transaction and mutate it. For detached graphs, use `merge` and verify optimistic concurrency and relationship semantics.

---

## 20. Removing a Managed Entity and Verifying Row Deletion

~~~java
@Test
void remove_managedEntity_deletesAfterCommit() {
    Long id = persistFixture();

    JpaTx.execute(emf, em -> {
        Document managed = em.find(
            Document.class, id
        );

        assertNotNull(managed);
        em.remove(managed);
        em.flush();

        assertTrue(
            managed.getPreRemoveCalls() >= 1
        );

        return null;
    });

    Document missing = JpaTx.execute(
        emf,
        em -> em.find(Document.class, id)
    );

    assertNull(missing);
}
~~~

### 20.1. Remove Does Not Necessarily DELETE Immediately

The provider may defer the statement until flush/commit. Do not treat the method returning as a guarantee the row is durably gone.

### 20.2. PreRemove Is Only a Callback

A `PreRemove` callback may run before transaction rollback. Never dispatch external notifications there as though deletion were finalized.

### 20.3. When Not Found

If `em.find` returns null, follow the service's delete contract (not-found error or idempotent success). Do not call `em.remove(null)` assuming standard handling.

---

## 21. Removing a Detached Entity Is Invalid

~~~java
@Test
void remove_detachedEntity_isRejected() {
    Long id = persistFixture();

    Document detached = JpaTx.execute(
        emf,
        em -> em.find(Document.class, id)
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> JpaTx.execute(emf, em -> {
            em.remove(detached);
            return null;
        })
    );
}
~~~

### 21.1. Recommended Practice

~~~java
Document managed = em.find(
    Document.class, detached.getId()
);

if (managed != null) {
    em.remove(managed);
}
~~~

### 21.2. Why Not Just Merge Then Remove?

`em.remove(em.merge(detached))` can trigger side effects from copying detached state and cascading `MERGE` right before removal. When business logic only requires deleting by ID, loading/locking the right row, checking authorization, and removing is usually clearer.

---

## 22. Remove Then Rollback

~~~java
@Test
void remove_thenRollback_keepsDatabaseRow() {
    Long id = persistFixture();

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Document doc = em.find(
            Document.class, id
        );

        em.remove(doc);
        em.flush();

        tx.rollback();
    } finally {
        if (tx.isActive()) {
            tx.rollback();
        }
        em.close();
    }

    Document stillPresent = JpaTx.execute(
        emf,
        check -> check.find(
            Document.class, id
        )
    );

    assertNotNull(stillPresent);
}
~~~

### 22.1. Test in a Fresh Transaction

Do not inspect the removed instance after rollback in the old EM to deduce DB state; in-memory object state may not automatically revert.

### 22.2. PostRemove Is Not After-Commit

A provider may invoke `PostRemove` after DELETE SQL yet before the transaction rolls back due to another error. For events that must only fire on committed deletions, use a transactional outbox or proper after-commit mechanism.

---

## 23. Lifecycle Callbacks: Test by Event, Not by Setter

Common annotations:

| Callback | Event | Testing note |
|---|---|---|
| `@PrePersist` | Before persist/INSERT lifecycle operation | IDENTITY ID may not be assigned yet |
| `@PostPersist` | After persist/INSERT lifecycle operation | Does not imply commit |
| `@PreUpdate` | Before UPDATE lifecycle operation | Does not run immediately on setter |
| `@PostUpdate` | After UPDATE lifecycle operation | Transaction can still roll back |
| `@PreRemove` | Before remove/DELETE lifecycle operation | May happen before flush |
| `@PostRemove` | After remove/DELETE lifecycle operation | Not after-commit |
| `@PostLoad` | After load/refresh per lifecycle | Not re-invoked on every L1 `find` |

### 23.1. @PrePersist

~~~java
Document doc = new Document(
    uniqueCode(), "  Padded title  "
);
em.persist(doc);
em.flush();

assertEquals("Padded title", doc.getTitle());
assertNotNull(doc.getCreatedAt());
~~~

After commit, read back to verify normalized title/createdAt persisted to the DB.

### 23.2. @PreUpdate

~~~java
Document doc = em.find(Document.class, id);
doc.rename("Changed");
em.flush();

assertTrue(doc.getPreUpdateCalls() >= 1);
assertNotNull(doc.getUpdatedAt());
~~~

Do not assert the callback ran merely from calling `rename()`; callbacks tie to the actual update lifecycle.

### 23.3. @PostLoad

~~~java
Document doc = em.find(Document.class, id);
assertTrue(doc.getPostLoadCalls() >= 1);

Document same = em.find(Document.class, id);
assertSame(doc, same);
~~~

A repeated `find` in the same context typically performs no new load, so do not expect `PostLoad` on "every `find` call."

### 23.4. @PreRemove

~~~java
Document doc = em.find(Document.class, id);
em.remove(doc);
em.flush();

assertTrue(doc.getPreRemoveCalls() >= 1);
~~~

### 23.5. Do Not Test Callbacks via External Side Effects

Inside callbacks, avoid calling networks, message brokers, or nested `EntityManager` queries just to count events. Use transient counters, isolated listener spies, or appropriate test instrumentation.

---

## 24. Lifecycle Callback Timing Is Not Commit Time

~~~text
BEGIN
  persist(Document)
  INSERT at flush
  @PostPersist
  INSERT another entity -> violation
ROLLBACK
~~~

Even though `@PostPersist` ran, `Document` was not committed. Likewise, `@PostUpdate` and `@PostRemove` must not be treated as after-commit confirmation.

### 24.1. Testing Rollback After Callback

Create an entity, flush so callbacks can execute, trigger an error before commit, roll back, and read back from a fresh context.

### 24.2. Do Not Use Callbacks to Persist Audit Entities via em.persist

In portable JPA lifecycle callbacks, avoid calling `EntityManager`/queries, accessing other entities, or mutating the relationship graph. Cross-entity auditing belongs in services or auditing infrastructure with explicit transaction contracts.

### 24.3. @PreUpdate Is Not a Field-Change Observer

A non-dirty managed entity may generate no UPDATE and never invoke `PreUpdate`. Do not use this callback as "lastSeenAt gets updated on every GET."

---

## 25. Cascade PERSIST: Parent and Children

Another model for testing graphs:

~~~java
@Entity
public class Project {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @OneToMany(
        mappedBy = "project",
        cascade = CascadeType.PERSIST
    )
    private List<ProjectTask> tasks =
        new ArrayList<>();

    protected Project() {}

    public void addTask(ProjectTask task) {
        tasks.add(task);
        task.setProject(this);
    }

    public Long getId() { return id; }
    public List<ProjectTask> getTasks() {
        return tasks;
    }
}
~~~

~~~java
@Entity
public class ProjectTask {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(optional = false)
    @JoinColumn(
        name = "project_id", nullable = false
    )
    private Project project;

    protected ProjectTask() {}

    public void setProject(Project project) {
        this.project = project;
    }

    public Long getId() { return id; }
}
~~~

### 25.1. Testing Graph Persist

~~~java
Project project = new Project();
ProjectTask task = new ProjectTask();

project.addTask(task);

em.persist(project);
em.flush();

assertTrue(em.contains(project));
assertTrue(em.contains(task));
~~~

After commit, read back Task/Project and verify the FK is right.

### 25.2. Owning Side Matters

`ProjectTask.project` owns the FK. Adding Task to `project.tasks` without setting `task.project` can result in null/incorrect FKs.

### 25.3. Cascade Type Is an Explicit Contract

`cascade = PERSIST` does not mean `MERGE` and `REMOVE` also cascade. Test the exact operations actually declared.

---

## 26. Cascade MERGE and orphanRemoval

A mapping:

~~~java
@OneToMany(
    mappedBy = "project",
    cascade = {
        CascadeType.PERSIST,
        CascadeType.MERGE
    },
    orphanRemoval = true
)
private List<ProjectTask> tasks;
~~~

### 26.1. Testing Cascade MERGE

1. Persist Project with one Task, commit.
2. Load Project and initialize Tasks while EM is open.
3. Close EM so the graph detaches.
4. Modify persistent fields on parent and child.
5. Merge parent in a new EM.
6. Verify the returned managed graph.
7. Commit and verify DB state in another EM.

When a child is updated via cascade MERGE, the mapping must include `MERGE`—do not assume all associations cascade automatically.

### 26.2. Testing orphanRemoval

1. Persist Project with two persistent Tasks, commit.
2. Load Project and its collection in another transaction.
3. Call a domain helper to remove one task from the collection and clear the owning-side reference.
4. Flush/commit.
5. Fresh read: the removed task's row is gone; the remaining task still exists.

### 26.3. orphanRemoval Differs from CascadeType.REMOVE

`orphanRemoval` handles a child detached from its relationship with the parent. `CascadeType.REMOVE` applies when removing the parent. Do not write one test and assume both are covered.

### 26.4. Case Where the Child Is Still New

Do not assume `orphanRemoval` must emit DELETE for a newly created, unpersisted child. JPA lifecycle and child state dictate semantics.

---

## 27. Lazy Loading and Detached Entities

Suppose:

~~~java
@OneToMany(
    mappedBy = "project",
    fetch = FetchType.LAZY
)
private List<ProjectTask> tasks;
~~~

If `Project` becomes detached while its collection is uninitialized, accessing it after EM closes may raise a lazy initialization error depending on the provider.

### 27.1. Test Within the Proper Transaction Scope

Tests using graph data should actively fetch collections via `JOIN FETCH`, `EntityGraph`, or DTO queries inside the transaction before using them outside the transaction.

### 27.2. Do Not Assert Hibernate Exceptions Across All Providers

`LazyInitializationException` is Hibernate-specific, not a portable JPA-mandated exception for every detached lazy access scenario.

### 27.3. Open Session in View Does Not Replace Fetch Design

Keeping the context open through the view layer can hide N+1 queries and queries triggered during serialization. Integration tests should inspect fetch plans and SQL counts when performance matters.

---

## 28. refresh, detach, and clear

### 28.1. refresh

~~~java
Document managed = em.find(
    Document.class, id
);

managed.rename("Not yet flushed");

em.refresh(managed);
~~~

`refresh` reloads persistent state into the managed entity and can overwrite pending in-memory changes. Do not treat `refresh` as "commit guarantee."

### 28.2. detach

~~~java
Document managed = em.find(
    Document.class, id
);

em.detach(managed);

assertFalse(em.contains(managed));
~~~

### 28.3. clear

~~~java
em.clear();
~~~

Detaches all managed entities from the context. Unflushed pending changes may be discarded.

### 28.4. Tests Should Isolate Each Method

A test demonstrating that `refresh` overwrites state should not mix in `merge`/`remove` unnecessarily. Test each transition with appropriate data readback.

---

## 29. Optimistic Locking with @Version

A versioned entity prevents lost updates under JPA optimistic locking semantics.

~~~text
EntityManager A: load Document id=10, version=0
EntityManager B: load Document id=10, version=0

A: rename, commit -> version increments
B: rename, commit -> stale update rejected
~~~

### 29.1. Two Independent EntityManagers

~~~java
@Test
void version_rejectsStaleConcurrentUpdate() {
    Long id = persistFixture();

    EntityManager a = emf.createEntityManager();
    EntityManager b = emf.createEntityManager();

    try {
        a.getTransaction().begin();
        b.getTransaction().begin();

        Document left = a.find(
            Document.class, id
        );
        Document right = b.find(
            Document.class, id
        );

        left.rename("Winner");
        a.getTransaction().commit();

        right.rename("Stale");

        assertThrows(
            RuntimeException.class,
            () -> b.getTransaction().commit()
        );

        if (b.getTransaction().isActive()) {
            b.getTransaction().rollback();
        }
    } finally {
        if (a.getTransaction().isActive()) {
            a.getTransaction().rollback();
        }
        if (b.getTransaction().isActive()) {
            b.getTransaction().rollback();
        }
        a.close();
        b.close();
    }

    String title = JpaTx.execute(emf, em ->
        em.find(Document.class, id).getTitle()
    );

    assertEquals("Winner", title);
}
~~~

### 29.2. Exception Type/Timing

At commit, the provider may throw `OptimisticLockException` or a wrapper. Real suites should assert the exact optimistic-lock cause for their stack rather than accepting any unrelated failure.

### 29.3. Transaction Isolation Affects Concurrency Tests

A database with different snapshot/isolation semantics may trigger contention errors earlier or cause connection waits. Test on a production-equivalent DB and set timeouts.

### 29.4. Do Not Share an EM Across Threads

Each concurrent worker must use its own EntityManager/transaction; JPA `EntityManager` is not thread-safe.

---

## 30. Merging a Stale Detached Snapshot

A frontend request reads Document version 3. Another transaction updates it to version 4. The frontend submits the version 3 snapshot back for merging.

### 30.1. Test Setup

- Commit an entity with `@Version`.
- Load entity A in a separate EM and detach it.
- EM B modifies the entity and commits.
- Modify detached A.
- EM C merges A and flushes/commits.
- Assert version conflict per your stack.
- Fresh read confirms B's result was not overwritten.

### 30.2. Do Not Rely on ID Alone to Check Concurrency

The same primary key can still carry a stale snapshot. Version is the mechanism to detect stale state; ID merely identifies the row.

### 30.3. Arbitrary DTO Merging Risks Lost Updates

With a DTO containing nulls/defaults for omitted fields, merging can overwrite state. Use command-specific methods on managed entities along with explicit version/ETag checks.

---

## 31. Testing Constraints at Flush/Commit

The entity has a unique business key `code`. Two entities sharing the same code cannot both commit if the database UNIQUE constraint exists.

~~~java
@Test
void duplicateCode_failsAtFlushOrCommit() {
    String code = uniqueCode();

    JpaTx.execute(emf, em -> {
        em.persist(
            new Document(code, "First")
        );
        return null;
    });

    assertThrows(
        RuntimeException.class,
        () -> JpaTx.execute(emf, em -> {
            em.persist(
                new Document(code, "Duplicate")
            );
            em.flush();
            return null;
        })
    );

    Long count = JpaTx.execute(emf, em ->
        em.createQuery(
            """
            SELECT COUNT(d) FROM Document d
            WHERE d.code = :code
            """,
            Long.class
        )
        .setParameter("code", code)
        .getSingleResult()
    );

    assertEquals(1L, count);
}
~~~

### 31.1. Exceptions May Have Multiple Wrapper Layers

Hibernate `ConstraintViolationException`, JPA `PersistenceException`/`RollbackException`, and Spring `DataIntegrityViolationException` differ across stacks. Tests should inspect the cause/constraint semantics matching the environment.

### 31.2. Do Not Just assertThrows

A fresh read guarantees the first committed row remains and the second failed transaction created no duplicate.

### 31.3. Foreign Keys Must Also Be Tested

When a Task references a nonexistent Project or omits setting the owning side, tests should verify database FK/NOT NULL constraints rather than Java annotations alone.

---

## 32. JPQL Bulk DML Bypasses Per-Entity Lifecycle Unlike remove

~~~java
int affected = em.createQuery(
    """
    UPDATE Document d
    SET d.title = :title
    WHERE d.id = :id
    """
)
.setParameter("title", "Bulk")
.setParameter("id", id)
.executeUpdate();
~~~

### 32.1. @PreUpdate May Not Fire Per Row

Bulk JPQL bypasses per-entity dirty checking and lifecycle callbacks. Do not use a `@PreUpdate` counter to test bulk updates.

### 32.2. The Persistence Context Can Become Stale

If `Document` was already loaded as managed, the Java object may retain old values after a bulk update.

~~~java
Document managed = em.find(
    Document.class, id
);

em.createQuery(
    "UPDATE Document d SET d.title = :t WHERE d.id = :id"
)
.setParameter("t", "Bulk")
.setParameter("id", id)
.executeUpdate();

em.clear();

Document fresh = em.find(
    Document.class, id
);

assertEquals("Bulk", fresh.getTitle());
~~~

### 32.3. Bulk DELETE Differs from remove

`DELETE FROM Document d ...` does not by default invoke `@PreRemove`/`@PostRemove` per entity or cascade like `em.remove`.

### 32.4. Bulk @Version

Version fields are not automatically incremented under the same semantics as managed entity UPDATEs. If business rules require optimistic locking, design explicit DML predicates/updates.

---

## 33. EntityManager.find vs. getReference

`find` returns the entity or null when no row matches the PK.

`getReference` may return a reference/proxy without immediately querying the DB; a missing row may only be discovered when state is accessed per implementation semantics.

### 33.1. Testing getReference by Contract

Do not require the provider to fire a SELECT immediately on `getReference`. Test object usage within transaction scope and stack exception semantics.

### 33.2. Do Not Use a Reference as Proof of Existence

Holding a Java reference does not prove the row exists or that the caller is authorized to access it.

### 33.3. Authorization Is Separate from Lifecycle

`em.find(Document.class, id)` does not enforce tenant/owner checks. Service-level tests must verify scoped queries and object authorization independently.

---

## 34. FlushMode AUTO and COMMIT

~~~java
em.setFlushMode(FlushModeType.AUTO);
~~~

With `AUTO`, the provider must preserve query consistency per JPA semantics and may flush before a query if pending changes affect results.

~~~java
em.setFlushMode(FlushModeType.COMMIT);
~~~

With `COMMIT`, the visibility of pending updates to queries prior to commit is not always guaranteed as with `AUTO`.

### 34.1. Why Can Tests Misbehave?

A test mutating a managed entity and immediately running a JPQL query may observe different results depending on flush mode and provider. That is not necessarily a dirty checking bug.

### 34.2. Do Not Mix Up find and JPQL Queries

`find` can return managed objects from L1; JPQL queries may trigger SQL/flushes. When verifying DB state, use flush/commit/clear/fresh EM appropriately.

---

## 35. Spring Data JPA: @DataJpaTest

With Spring Boot, a repository test can be written as:

~~~java
@DataJpaTest
class DocumentRepositoryTest {

    @Autowired
    TestEntityManager tem;

    @Autowired
    DocumentRepository repository;

    @Test
    void saveAndFind() {
        Document doc = new Document(
            "SPRING-" + UUID.randomUUID(),
            "Hello"
        );

        Document saved = repository.save(doc);

        tem.flush();
        tem.clear();

        Optional<Document> found =
            repository.findById(saved.getId());

        assertTrue(found.isPresent());
        assertEquals(
            "Hello",
            found.orElseThrow().getTitle()
        );
    }
}
~~~

`DocumentRepository` is an example interface extending `JpaRepository<Document, Long>`.

### 35.1. Important Warning About @DataJpaTest

Under Spring Boot defaults, `@DataJpaTest` typically runs inside a **test-managed transaction that rolls back** when the test finishes. `tem.flush()` does not commit; `tem.clear()` does not start a new transaction.

### 35.2. What Is Actually Tested?

Mapping, repository save/find, flush, and L1 behavior inside the test transaction. It does not by default verify committed data after the test.

### 35.3. Replaced Test DB

`@DataJpaTest` may substitute an embedded DB when dependencies/configuration permit. For production-like tests, disable replacement and configure a real datasource/Testcontainers.

---

## 36. Verifying Committed State in Spring with TransactionTemplate

A clean approach is disabling the test-managed transaction for a specific test and managing transactions explicitly:

~~~java
@DataJpaTest
@Transactional(
    propagation = Propagation.NOT_SUPPORTED
)
class CommittedDocumentTest {

    @Autowired
    EntityManager em;

    @Autowired
    PlatformTransactionManager manager;

    @Test
    void committedDocumentIsReadableNextTransaction() {
        TransactionTemplate tx =
            new TransactionTemplate(manager);

        String code =
            "TX-" + UUID.randomUUID();

        Long id = tx.execute(status -> {
            Document doc = new Document(
                code, "Committed"
            );
            em.persist(doc);
            em.flush();
            return doc.getId();
        });

        String title = tx.execute(status -> {
            em.clear();
            return em.find(
                Document.class, id
            ).getTitle();
        });

        assertEquals("Committed", title);
    }
}
~~~

### 36.1. Two tx.execute Calls Are Two Transaction Boundaries

With the test-level transaction suspended/disabled above, each template call opens and commits a transaction under Spring's transaction manager.

### 36.2. Cleanup

The test committed real data; do not expect the framework to roll back afterward. Use a disposable DB/schema or a cleanup transaction.

### 36.3. Do Not Call em.getTransaction with a Spring-Managed EntityManager

The Spring transaction manager owns the transaction. To catch exceptions occurring at commit, catch outside `TransactionTemplate.execute`.

---

## 37. Spring TestTransaction to Commit Mid-Test

When a Spring test is already running inside a test-managed transaction:

~~~java
@Test
void commitThenFindInNextTestTransaction() {
    Document doc = new Document(
        "TT-" + UUID.randomUUID(), "Saved"
    );

    em.persist(doc);
    em.flush();

    Long id = doc.getId();

    TestTransaction.flagForCommit();
    TestTransaction.end();

    TestTransaction.start();

    em.clear();

    Document found = em.find(
        Document.class, id
    );

    assertNotNull(found);
}
~~~

### 37.1. TestTransaction Requires Test Framework Support

This only works when the test is already managed by Spring TestContext transactions, not in pure JPA `RESOURCE_LOCAL`.

### 37.2. Committed Data Must Be Cleaned Up

`flagForCommit` persists the row past the first test transaction. Ensure test isolation via unique keys, test schemas, or cleanup.

### 37.3. Not Every Test Needs a Real Commit

For basic mapping tests, default rollback can be fast and sufficient. Explicit commits are only needed when testing transaction durability or visibility.

---

## 38. Testcontainers with a Production-Like Database

A Spring Boot test can use PostgreSQL Testcontainers:

~~~java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class DocumentPostgresTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void configure(
            DynamicPropertyRegistry registry) {

        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }
}
~~~

Spring Boot, JUnit 5, and Testcontainers imports/dependencies must match the project. Select the image/tag matching your target DB rather than assuming PostgreSQL 16 matches every production deployment.

### 38.1. Why Is It Worth Using?

- Tests real DDL and unique/FK constraints.
- Verifies sequence/identity mappings under the right dialect.
- Reproduces optimistic locking and DB transaction semantics closer than H2.
- Catches native query/dialect issues.

### 38.2. Testcontainers Does Not Simulate Failover

A single database container will not expose replica lag, failover, or network partition bugs. Those require dedicated environment/fault-injection tests.

---

## 39. SQL Logging and Verifying JPA Behavior

To check SQL counts or N+1:

- Hibernate SQL logs/statistics or JDBC proxy.
- Database query logs/tracing.
- Query count assertions in integration tests with a stable setup.
- Controlled cache state during tests (L1/L2/query cache).
- Measure across flush/commit, not just `persist()`.

### 39.1. Do Not Assert Every persist Emits an Immediate INSERT

JPA uses write-behind; SQL timing depends on generators, flush mode, provider, and transactions.

### 39.2. Do Not Treat SQL Logging as a Portable API

Hibernate statistics are Hibernate-specific. Other providers expose different metrics. Tests solely verifying DB state should avoid brittle coupling to exact SQL statement ordering.

### 39.3. Batch Writes and Generated IDs

`IDENTITY` may require early INSERTs to retrieve keys, whereas `SEQUENCE` typically allocates IDs before INSERT. Do not generalize generated ID timing conclusions from one strategy to another.

---

## 40. Concurrency Tests Must Check Final Data

When two transactions update the same entity:

1. Both read the same initial version.
2. Transaction A updates and commits.
3. Transaction B attempts to commit stale state.
4. Assert optimistic locking conflict.
5. Use a fresh transaction to verify DB state holds A's outcome.

### 40.1. Avoid Thread.sleep to Orchestrate Races

Use `CountDownLatch`, `CyclicBarrier`, or explicit sequencing to ensure threads reach exact points.

### 40.2. Transaction per Thread

Each thread has its own EntityManager. Never share one EM across threads.

### 40.3. Timeouts and Cleanup

Concurrency tests can deadlock or wait on locks; include timeouts, roll back failed transactions, and clean up fixtures.

### 40.4. Concrete Exceptions

It may be `OptimisticLockException` or a Spring/Hibernate wrapper. Check root cause/correctness rather than treating any `RuntimeException` as a pass.

---

## 41. Authorization, Multi-Tenancy, and Lifecycle

A JPA service can load a Document by PK and modify it:

~~~java
Document doc = em.find(
    Document.class, id
);
doc.rename(title);
~~~

This does not enforce object-level authorization. If the entity belongs to another tenant/owner, the operation may be valid in JPA yet wrong for security.

### 41.1. Additional Tests

- User A cannot read User B's Document without permission.
- Tenant T1 cannot mutate/delete Tenant T2's entity.
- `merge` does not allow callers to override `tenantId`/`ownerId` from a DTO.
- Bulk UPDATE/DELETE preserves tenant/ACL predicates.
- Cascade associations do not link entities across tenants.

### 41.2. Do Not Confuse @Version with Authorization

Version manages concurrency control; it knows nothing about whether a caller has permission to edit a row.

---

## 42. Common Test Failures

| Symptom | Cause | Solution |
|---|---|---|
| Persist test passes yet row is absent after test | Test transaction rolled back or only asserted ID | Commit + fresh read when needed |
| Find returns same object after setter | L1 identity map | Clear / fresh EM |
| Merge test only checks detached argument | Merge copies into a different managed instance | Inspect returned managed instance |
| Detached setter does not write to DB | Object is unmanaged | Managed mutation or merge |
| Remove detached fails | API requires managed entity | Find/lock then remove |
| Remove returns normally yet row remains | DELETE deferred | Flush/commit + fresh read |
| @PreUpdate does not run right at setter | Lifecycle ties to UPDATE | Flush dirty entity |
| @PostPersist runs then rolls back | Callback runs before commit | Test durability separately |
| @PostLoad does not run on second find | L1 already caches instance | Fresh context if testing load |
| @Transient counter lost across transactions | Not persistent | Set right expectations |
| Hibernate lazy exception outside EM | Uninitialized detached association | Fetch plan / DTO |
| Cascade child not INSERTed | Missing cascade or owning side | Mapping + domain helper |
| Orphan child remains | Still unpersisted, wrong mapping/helper | Test state/relationship |
| Bulk update skips @PreUpdate | Bulk DML bypasses lifecycle | Test separately |
| Duplicate code fails at commit | Constraint checked late | Include commit in test scope |
| @Version stale test does not fail | Requests did not actually hold stale snapshots | Two EMs + distinct versions |
| H2 passes, PostgreSQL fails | Different DB behavior | Testcontainers target DB |
| Tests flake in parallel | Shared fixtures/EM/schema | Isolation and unique keys |
| ID gaps break assertions | Sequence caching/rollback | Do not assert gapless IDs |
| @DataJpaTest does not test commits | Framework rolls back by default | TransactionTemplate / TestTransaction |
| Unstable SQL count | L2 cache/flush/dialect | Controlled instrumentation |

---

## 43. Recommended Test Matrix

| Operation | Input state | Postcondition | Key assertion |
|---|---|---|---|
| persist | New | Managed | `contains == true` |
| persist | New + commit | Row exists | Fresh EM find |
| persist | New + rollback | No committed row | Fresh count=0 |
| persist | Detached | Misuse/exception | persist–flush–commit boundary |
| find | Existing PK | Managed instance | non-null, contains |
| find | Missing PK | Not found | null |
| find | Same PK in 1 EM | Identity map | assertSame |
| find | After clear | Different managed instance | assertNotSame |
| managed update | Managed | Dirty checking | Fresh title changed |
| detached update | Detached | No auto-save | Fresh title unchanged |
| merge | Detached | Managed copy | `contains(result)`, not input |
| merge | New | Managed copy/INSERT | Fresh row |
| merge | Stale version | Optimistic conflict | Cause + final DB state |
| remove | Managed | DELETE after commit | Fresh find=null |
| remove | Detached | Invalid | IllegalArgumentException |
| remove | Managed + rollback | Row remains | Fresh find non-null |
| callback | Persist | Local normalization | PrePersist + fresh read |
| callback | Dirty UPDATE | updatedAt populated | PreUpdate after flush |
| callback | Load | PostLoad local state | Fresh EM |
| callback | Remove | PreRemove called | Transient counter |
| cascade | New parent | Child persisted | Fresh FK read |
| orphanRemoval | Persistent child | Child DELETE | Fresh find child=null |
| bulk DML | Query update/delete | No per-entity lifecycle | SQL count/state |
| @Version | Two contexts | Reject stale write | Failure + winner retained |
| unique constraint | Duplicate key | No duplicate committed | Count=1 |
| @DataJpaTest | Default tx | Rollback test | Do not infer commit from flush |

---

## 44. Practice Exercises

### Exercise 1. New Entity

Is `new Document(...)` a managed entity?

**Answer:** Not yet. It is a transient/new entity until introduced into a persistence context via the JPA lifecycle.

### Exercise 2. Persist

Does `em.persist(doc)` commit automatically?

**Answer:** No. It changes persistence lifecycle state; transaction commit is separate.

### Exercise 3. ID

Does a non-null ID after persist/flush prove the row committed?

**Answer:** No. Rollback can still happen.

### Exercise 4. Find in Same EM

What do two `em.find(Document.class, id)` calls in the same context return?

**Answer:** The same managed instance for that persistent identity; verifiable with `assertSame`.

### Exercise 5. Find Missing

**Answer:** `em.find` returns null; `NoResultException` is `getSingleResult` behavior on a query with no result.

### Exercise 6. Dirty Checking

A managed entity changes title and commits; do you need to call `merge`?

**Answer:** No. The provider tracks state and synchronizes at flush/commit.

### Exercise 7. Detached Mutation

**Answer:** The Java object changes, yet the database does not auto-update.

### Exercise 8. Clear

**Answer:** Detaches all managed instances; pending unflushed state may be lost.

### Exercise 9. Merge Detached

**Answer:** Returns a managed copy; does not turn the input into a managed instance.

### Exercise 10. Mutating Input After Merge

**Answer:** Does not automatically affect the returned managed instance.

### Exercise 11. Merge New Entity

**Answer:** Can create a managed copy and INSERT; for new entities, `persist` is usually clearer.

### Exercise 12. Persist Detached

**Answer:** Not an update API; may throw EntityExists/PersistenceException at persist/flush/commit.

### Exercise 13. Remove Managed

**Answer:** Marks for deletion; commit + fresh read needed to confirm row removal.

### Exercise 14. Remove Detached

**Answer:** Invalid; load managed first, then remove.

### Exercise 15. Remove Rollback

**Answer:** Row persists after rollback; verify via a new transaction.

### Exercise 16. @PrePersist

**Answer:** Can normalize basic fields of the entity itself; callbacks are not commit confirmation.

### Exercise 17. @PreUpdate

**Answer:** Tied to the update lifecycle, does not run immediately at setter.

### Exercise 18. @PostLoad

**Answer:** Fires when an entity is loaded/refreshed per semantics, not by default on repeated finds from L1.

### Exercise 19. @PostRemove

**Answer:** Does not prove the database transaction committed.

### Exercise 20. Cascade PERSIST

**Answer:** Persists children when mapping includes `PERSIST` and the owning side is set properly.

### Exercise 21. OrphanRemoval

**Answer:** When a persistent child is detached from a collection with `orphanRemoval`, the provider can DELETE the child per lifecycle; do not confuse with cascade `REMOVE` when deleting the parent.

### Exercise 22. Merge Stale

**Answer:** `@Version` detects stale state according to provider/transaction semantics.

### Exercise 23. JPQL Bulk Update

**Answer:** Does not invoke `@PreUpdate` per managed row by default and does not auto-sync the L1 cache.

### Exercise 24. H2

Does H2 passing mean production PostgreSQL is guaranteed to pass?

**Answer:** No. Test on a database dialect/engine representative of production for critical semantics.

### Exercise 25. @DataJpaTest

Does flush followed by clear in a test mean the DB committed?

**Answer:** No; Spring Data slice tests typically roll back the test transaction at test completion.

### Exercise 26. Real Commit in Spring

**Answer:** Use separate transaction boundaries like `TransactionTemplate`/`TestTransaction` or a test outside a test-managed rollback transaction.

### Exercise 27. Persistence Exceptions

Should you continue using the same EM after a SQL constraint failure?

**Answer:** No. Roll back/close and open a new EM and transaction to verify.

### Exercise 28. Lazy Loading

Is a detached `Project` with uninitialized `Tasks` guaranteed to load outside the EM?

**Answer:** No. Use an appropriate fetch plan or DTO within scope.

### Exercise 29. Multi-Tenant

Can `em.find` by ID protect tenant isolation on its own?

**Answer:** No. Use scoped authorization queries or database RLS with an explicit contract.

### Exercise 30. Concurrency

Is sharing one `EntityManager` across two threads to test optimistic conflicts correct?

**Answer:** No. Use two independent EMs/transactions and explicit barriers/sequencing.

---

## 45. Final Test Suite Checklist

1. Does the test clearly define entity state before and after the operation?
2. Does it distinguish `persist` from `commit`?
3. Does it test generated IDs without treating ID presence as commit proof?
4. Does it check `em.contains` when verifying managed semantics?
5. Does it verify first-level cache identity with `assertSame`?
6. Does it reload in a fresh EM/transaction when verifying durable DB state?
7. Does it test `find` returning null on missing records?
8. Does it test managed dirty checking without `merge`?
9. Does it test detached mutations do not auto-save?
10. Does it assert the `merge` result is managed while input stays unattached?
11. Does it test `merge` when a managed instance already exists?
12. Does it test `merge` of a new entity if used in code?
13. Does it test stale merge / version conflicts?
14. Does it test persisting a detached entity as misuse?
15. Does it test removing managed vs. detached entities separately?
16. Does it test `remove` followed by rollback?
17. Does it test `flush` followed by rollback?
18. Does it test that callbacks do not equal after-commit?
19. Does it test `@PrePersist`/`@PreUpdate`/`@PostLoad`/`@PreRemove`?
20. Does it test cascade `PERSIST`/`MERGE`/`REMOVE` per actual mapping?
21. Does it test the owning side and FK integrity?
22. Does it test `orphanRemoval` with persistent children?
23. Does it test lazy access across detached boundaries?
24. Does it test bulk DML bypassing callbacks/dirty checking?
25. Does it test SQL constraints at flush/commit?
26. Does it use a production-like DB when relevant?
27. Does it account for Spring `@DataJpaTest` default rollback?
28. Does it commit genuinely when the test requires it?
29. Does it clean up committed fixtures?
30. Does it avoid sharing `EntityManager` across threads/tests?
31. Does it use timeouts/barriers for concurrency tests?
32. Does it verify final DB state after optimistic conflicts?
33. Does it avoid asserting unguaranteed exact SQL ordering?
34. Does it separate authorization testing from JPA lifecycle mechanics?
35. Do test names reflect state–operation–expected result?

---

## 46. Verification Selection Workflow

~~~text
             Need to verify a JPA operation
                           |
                           v
                   What must be proven?
             +-------------+-------------+
             |             |             |
             v             v             v
          Java state     SQL flush     Committed DB state
             |             |             |
             v             v             v
          contains/     em.flush()     tx.commit()
          same/getter   + exceptions        |
                                          v
                                  Fresh EntityManager
                                          |
                                          v
                                  find/query/constraints
                                          |
                                          v
                             Race, @Version, DB-specific?
                                   /          \
                                 Yes           No
                                  |             |
                                  v             v
                            Two contexts   Test complete
                            + real DB
                            + ordering
~~~

### 46.1. Do Not Cram Everything into One Test

One test for the identity map, one for committed readback, and one for rollback are far easier to diagnose than one long test doing everything.

### 46.2. The Goal Determines the Boundary

Assert `contains` inside an open context; assert persisted state after commit via a fresh context; optimistic concurrency requires at least two independent snapshots.

---

## 47. Conclusion

1. **`persist`** handles new entities and makes them managed; it does not replace commit.
2. **`find`** looks up by PK and returns a managed entity or null; within the same context, the identity map applies.
3. **`merge`** copies state into a **managed result**; the detached input remains detached.
4. **`remove`** requires a managed entity; DELETE may wait until flush/commit.
5. **`flush` differs from `commit`**: flush does not prove durable persistence.
6. **`detach`, `clear`, and `close`** remove entities from context; setters on detached objects do not auto-save.
7. **Dirty checking** writes persistent changes on managed entities inside a transaction without repeated `merge` calls.
8. **Lifecycle callbacks** must be tested at the right timing; `PostPersist`/`PostUpdate`/`PostRemove` do not imply after-commit.
9. **`@Version`** requires testing two persistence contexts and the final DB state.
10. **Cascades and `orphanRemoval`** depend on mappings, owning side, child state, and transactions.
11. **Bulk JPQL UPDATE/DELETE** does not match the per-entity managed lifecycle.
12. **Constraints** may fail at flush or commit; test both boundaries and read back.
13. **`@DataJpaTest` normally rolls back at test completion**, so `clear`/`find` inside the same test does not prove commit.
14. **Testcontainers / target DBs** test actual SQL, constraints, and locking that differ from in-memory databases.
15. **Never treat a unit mock as proof of persistence semantics.**

A reliable JPA test suite answers all three questions: **which state did the entity transition to; did the transaction genuinely complete; and what data does an independent persistence context observe after commit/rollback?** When these three points are separated, subtle bugs involving detached merges, delayed SQL, orphan removal, stale versions, cache false positives, and implicit test rollbacks become far easier to catch.
