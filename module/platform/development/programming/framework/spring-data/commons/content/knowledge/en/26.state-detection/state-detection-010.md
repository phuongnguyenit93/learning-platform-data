# Verifying insert/update/merge Behavior in the Active Module

A method named `save` does not guarantee identical behavior across all Spring Data repositories. Depending on the module, entity state, and mapping configuration, it may go through an insert, update, merge branch, or an operation with upsert semantics.

Spring Data Commons supplies shared repository abstractions and state detection infrastructure. The integration module decides how to turn those abstractions into persistence operations. When an ORM sits underneath, the ORM also decides how to synchronize state and emit SQL.

Therefore, proper verification must connect three kinds of evidence: how the repository detects state, which operation it chooses, and what data actually exists in the store after the appropriate execution boundary.

## 1. Distinguish Four Terms Before Observing

| Term | Meaning to Identify | What Not to Assume |
| --- | --- | --- |
| Insert | Creates a new record or document per the operation's contract | Always succeeds if the application thinks the entity is new |
| Update | Modifies existing data; may include ID/version conditions | Every update creates data when not found |
| Merge in JPA | Merges state into a managed instance and returns that instance | A direct SQL UPDATE statement |
| Upsert | Updates when a condition matches, creates when it does not per a specific contract | Synonymous with JPA merge or every `save` method |

In particular, JPA `merge` is an operation on entity state. The ORM may need to read data first, detect changes, or raise an error due to version. Behavior when the record has already been deleted also depends on detached entity detection and the provider's contract.

Do not use "merge" as a generic name for all update operations in JDBC or MongoDB. A database `MERGE` statement is also a different concept from `EntityManager.merge`.

## 2. Three Layers of Evidence to Collect

```mermaid
flowchart TD
    A[Entity before save] --> B[State detection strategy]
    B --> C[Operation chosen by module]
    C --> D[Persistence API or ORM]
    D --> E[Command sent to store]
    E --> F[Flush or execution]
    F --> G[Commit]
    G --> H[Reload in a fresh context]
```

Stores do not share the same flush model. The diagram shows boundaries to look for, rather than forcing every module to follow the JPA lifecycle.

### Layer 1: State Detection Decision

Record at minimum:

- The repository module actually in use.
- ID: declared type and value.
- Version: declared type and value, if present.
- Whether the entity implements `Persistable`.
- Whether any custom repository, callback, or detection strategy alters behavior.

The "new" or "not new" result is usually computed from the object and metadata. It is not yet the result of querying existence in the store.

### Layer 2: Persistence Branch

Identify which API the module calls. For a standard JPA repository, the simplified model is:

```java
// Conceptual code; implementation and transaction details omitted.
if (entityInformation.isNew(entity)) {
    entityManager.persist(entity);
    return entity;
}

return entityManager.merge(entity);
```

Do not apply this snippet to every module just because repositories all extend `CrudRepository`.

### Layer 3: Data and Transactions

Observe actual commands, force deferred operations to execute when needed, and reload data through a context that no longer relies on the old instance.

If you only observe `save` returning without flushing or committing, the check may not have crossed the point where errors surface.

## 3. Preparing an Interpretable Verification

Before writing assertions, describe the environment:

| Information | Why It Affects the Outcome |
| --- | --- |
| Module and repository implementation | Determines how `save` translates into store operations |
| Provider or driver | Can affect merging, batching, versioning, and returned errors |
| Store type and schema config | Constraints, ID types, and actual statements may differ |
| Transaction manager | Determines boundaries and which resource types are managed |
| ID/version mapping | Affects new-entity detection and optimistic locking |
| Callbacks, auditing, listeners | Can mutate state during the save process |
| Flush config, write concern, or corresponding acknowledgment | Affects timing and level of result confirmation |

Use an isolated test store and configuration representative of the environment you need to confirm. If running against a different kind of database, explicitly note that the results prove behavior only in that environment.

Do not treat a mock repository as proof that insert/update occurred. Mocks can test collaborator call logic, but they do not execute mapping, constraints, transactions, or store concurrency.

## 4. Minimum Scenario Matrix

A matrix should separate in-memory data from actual stored data:

| Scenario | Data in Object | Data in Store | What to Observe |
| --- | --- | --- | --- |
| Normal creation | ID/version carry newness signal | No record yet | Creation branch, ID/version after save |
| Pre-assigned ID | Non-null ID, version per design | No record yet | Does the strategy detect creation intent properly? |
| Updating a loaded entity | Valid ID/version | Record exists | Update path and modified data |
| Saving a JPA detached entity | ID/version from prior load | Record exists | Merge, returned instance, and version |
| Stale version | Right ID, outdated version | Record has newer version | Optimistic locking at execution |
| Duplicate ID on insert path | Entity treated as new | Record with same ID already exists | Constraint or corresponding error |
| ID has value yet record is gone | Entity treated as not new | No record | Error, insert, or other behavior per specific contract |
| Transaction rollback | Object may have changed ID/version | No committed changes | Store state differs from in-memory state |
| Second save | Uses result of previous save | Record exists | New-state flag, version, and subsequent behavior |

Do not pre-fill "every save row succeeds." A failure matching the contract is also a valuable verification result.

## 5. JPA Example: Model Used for Verification

The following snippets are for a Spring Boot application with Spring Data JPA, entity scanning, and repository scanning configured. The `repository-test` profile must point to a dedicated test database and prepare the appropriate schema. The example uses JUnit Jupiter, Spring Test, and the `jakarta.persistence` namespace.

Each public type is placed in a Java file of the same name under package `com.example.stateprobe`.

### Entity

```java
package com.example.stateprobe;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "state_probe_item")
public class ProbeItem {

    @Id
    @GeneratedValue
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false, length = 100)
    private String label;

    protected ProbeItem() {
    }

    public ProbeItem(String label) {
        rename(label);
    }

    public void rename(String label) {
        if (label == null || label.isBlank() || label.length() > 100) {
            throw new IllegalArgumentException("Invalid label");
        }

        this.label = label;
    }

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getLabel() {
        return label;
    }
}
```

### Repository

```java
package com.example.stateprobe;

import org.springframework.data.jpa.repository.JpaRepository;

public interface ProbeItemRepository
        extends JpaRepository<ProbeItem, Long> {
}
```

Both ID and version use wrappers to represent an unassigned state. With Spring Data JPA's default detection, the nullable version can serve to decide new entities.

The example assumes the repository uses the standard JPA implementation, without overriding `save` via a fragment or custom base class.

## 6. Verifying Creation: Save, Flush, Clear, Reload

```java
package com.example.stateprobe;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.annotation.Transactional;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@ActiveProfiles("repository-test")
@Transactional
class ProbeItemPersistenceIT {

    @Autowired
    private ProbeItemRepository repository;

    @PersistenceContext
    private EntityManager entityManager;

    @Test
    void savesNewItemAndReadsItAfterFlushAndClear() {
        ProbeItem input = new ProbeItem("before");

        assertNull(input.getId());
        assertNull(input.getVersion());

        ProbeItem saved = repository.save(input);

        // Expected behavior of the persist branch in a standard JPA repository.
        assertSame(input, saved);
        assertTrue(entityManager.contains(saved));

        entityManager.flush();

        Long id = saved.getId();
        assertNotNull(id);
        assertNotNull(saved.getVersion());

        entityManager.clear();

        ProbeItem reloaded = repository.findById(id).orElseThrow();

        assertEquals("before", reloaded.getLabel());
        assertNotSame(saved, reloaded);
    }
}
```

Meaning of the steps:

1. Check input state to ensure mappers or constructors did not unintentionally assign ID/version.
2. Save through the real repository.
3. `flush` forces the ORM to synchronize deferred changes in the persistence context.
4. `clear` evicts old managed instances from the first-level cache.
5. Reload to confirm data does not exist solely in the original object.

`clear` does not automatically clear the provider's second-level cache. If the test needs to prove a fresh SELECT hits the database, observe the statements or control the cache accordingly.

Spring Test `@Transactional` tests normally roll back upon completion. Thus, the example verifies synchronization and reloading within the transaction; it is not yet proof that data persists after commit.

Do not assert that the ID must be `1L` or that the first version must be a fixed number if the contract under test does not require it. Sequences, fixture data, and providers can invalidate those assumptions.

## 7. Verifying Update of a Managed Entity

Add the following method to the transactional test class in the previous section:

```java
@Test
void updatesManagedItemAndAdvancesVersion() {
    ProbeItem initial = repository.saveAndFlush(new ProbeItem("before"));

    Long id = initial.getId();
    Long oldVersion = initial.getVersion();

    assertNotNull(oldVersion);

    entityManager.clear();

    ProbeItem managed = repository.findById(id).orElseThrow();
    assertTrue(entityManager.contains(managed));

    managed.rename("after");

    // Do not call save here: testing JPA dirty checking.
    entityManager.flush();

    Long newVersion = managed.getVersion();
    assertNotNull(newVersion);
    assertTrue(newVersion.longValue() > oldVersion.longValue());

    entityManager.clear();

    ProbeItem reloaded = repository.findById(id).orElseThrow();

    assertEquals("after", reloaded.getLabel());
    assertEquals(newVersion, reloaded.getVersion());
}
```

This verification demonstrates:

- An entity loaded in a transaction remains managed.
- The ORM can detect changes without needing to call repository `save` again.
- The numeric version advances on an update with changes in the example.
- Reloaded data matches the flushed state.

Dirty checking is a capability of the ORM in this JPA context. Do not transfer the assertion "saves without calling save" verbatim to Spring Data JDBC aggregates or ordinary documents.

If you want to verify `repository.save(managed)` separately, write a test case with a different name and goal. Do not mix proving dirty checking with proving which branch `save` selects for `merge`.

## 8. Verifying Merge of a Detached Entity

A detached entity was previously managed, yet no longer belongs to the active persistence context.

Add the following method to the same test class:

```java
@Test
void mergesDetachedStateIntoAnotherManagedInstance() {
    ProbeItem detached =
            repository.saveAndFlush(new ProbeItem("before"));

    Long id = detached.getId();
    Long oldVersion = detached.getVersion();

    assertNotNull(oldVersion);

    entityManager.clear();
    assertFalse(entityManager.contains(detached));

    detached.rename("from-detached");

    ProbeItem merged = repository.save(detached);

    assertNotSame(detached, merged);
    assertFalse(entityManager.contains(detached));
    assertTrue(entityManager.contains(merged));

    entityManager.flush();

    assertNotNull(merged.getVersion());
    assertTrue(merged.getVersion().longValue() > oldVersion.longValue());

    entityManager.clear();

    ProbeItem reloaded = repository.findById(id).orElseThrow();

    assertEquals("from-detached", reloaded.getLabel());
    assertEquals(merged.getVersion(), reloaded.getVersion());
}
```

For the JPA merge branch, the detached input object does not itself become managed. Its state is merged into another managed instance that gets returned.

Therefore, after:

```java
ProbeItem merged = repository.save(detached);
```

continue working with `merged` if further changes are needed in that persistence context. Do not assume subsequent changes to `detached` will be tracked automatically by dirty checking.

Assertions on instances combined with managed state and reloaded data are stronger evidence than merely checking the name `save`. However, if you need to confirm exactly which API is called, you must still observe at the `EntityManager` call site or inspect the active implementation's dispatch.

## 9. When Do You Need to Verify a Real Commit?

Flush and commit differ:

| Boundary | What Has Happened | What Is Not Yet Guaranteed |
| --- | --- | --- |
| `save` returns | Repository completed the synchronous portion of the call | All SQL has run and the transaction has committed |
| `flush` finishes | Changes needing synchronization were sent per ORM mechanism | Transaction can no longer roll back |
| Commit finishes | Transaction completed successfully across active resources | Every external system has already received the effects |
| Read in a new transaction | Observes data outside the original persistence context | Automatically eliminates all cache or replica effects if present |

To verify after commit, use a separate test class without an enclosing transaction and control each transaction with `TransactionTemplate`.

```java
package com.example.stateprobe;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@ActiveProfiles("repository-test")
class ProbeItemCommitIT {

    @Autowired
    private ProbeItemRepository repository;

    @Autowired
    private PlatformTransactionManager transactionManager;

    @Test
    void readsCommittedItemInAnotherTransaction() {
        TransactionTemplate tx =
                new TransactionTemplate(transactionManager);

        Long id = tx.execute(status ->
                repository.saveAndFlush(
                        new ProbeItem("committed")).getId());

        assertNotNull(id);

        try {
            String label = tx.execute(status ->
                    repository.findById(id).orElseThrow().getLabel());

            assertEquals("committed", label);
        } finally {
            tx.executeWithoutResult(status ->
                    repository.deleteById(id));
        }
    }
}
```

The example assumes `transactionManager` is the appropriate JPA manager. If the application has multiple managers, explicitly select the bean via configuration or the appropriate qualifier.

This class has no enclosing `@Transactional`. Thus, the two `TransactionTemplate` calls create independent boundaries under the example's normal conditions.

If you add an enclosing transaction and leave default propagation, the blocks may join the same transaction and defeat the goal of post-commit verification.

Cleaning up data by the newly created ID keeps the test isolated. The database and profile must be dedicated to testing because data here is actually committed.

## 10. Verifying Optimistic Locking with Two State Versions

A meaningful version test needs to produce two states that are not automatically synchronized together by one persistence context.

Execution schedule:

```text
Transaction A: creates record and commits, version = v

Transaction B: loads record as snapshot S, ends transaction
               S is now detached, still carrying version v

Transaction C: loads record, edits and commits, version increments to v'

Transaction D: saves S with version v
               → expects optimistic locking to reject the stale state
```

Do not use two variables pointing to the same managed instance and call that "two users updating concurrently." They may just be the same object in the first-level cache.

When writing assertions:

- Drive the operation to the point where the provider/store checks version.
- Identify whether the error surfaces at merge, flush, or commit.
- With Spring repositories that translate exceptions, you can check the `OptimisticLockingFailureException` family instead of locking onto a vendor SQL error.
- After the failed transaction, reload in a new transaction and confirm the successful update's data is still intact.
- Do not reuse the failed persistence context for subsequent assertions.

Do not "fix" the test by clearing the old snapshot's version. Doing so can alter state detection or destroy the information needed to detect conflicts.

## 11. Observe at the Right Point: SQL Logs Alone Cannot Distinguish persist from merge

Different observation tools provide different evidence:

| Tool or Observation Point | Can Show | Does Not Prove on Its Own |
| --- | --- | --- |
| Application log before `save` | Input ID, version, state flag | Which operation the repository actually calls |
| Trace or instrumentation at `EntityManager` | Whether `persist` or `merge` was called | That the transaction definitely committed |
| SQL logging or datasource instrumentation | SQL sent and matching parameters | Which JPA API originated that SQL |
| ORM statistics | Some entity/statement counts per provider | All business details and data correctness |
| Reloading in a fresh context | Observable persistence result | That no extra operations or wrong branches were masked |
| Post-commit assertion | Committed state within test scope | That the entire distributed system is consistent |

An INSERT statement does not prove the repository called `persist`: a merge path in some situations can also lead to creating a new row. A SELECT statement before an UPDATE is also not enough to deduce every internal decision accurately.

If using a spy or interceptor, it must wrap the exact object used by the real repository. Spying on a different `EntityManager` or a manually created repository instance outside the context can yield results unrelated to the real execution path.

When you only need to guarantee business behavior, prefer assertions on data and expected errors. Only lock onto exact SQL statement counts when that count is a performance requirement you need to control, taking provider and configuration into account.

## 12. Adapting Verification per Module

### 12.1. Spring Data JDBC

Spring Data JDBC manages aggregates according to the module's model, without relying on a JPA-style persistence context and dirty checking.

Points to verify:

- How ID/version determines whether an aggregate is considered new.
- Which operations on the root and components result from saving the aggregate.
- How the module handles an update matching no record.
- Whether version participates in update conditions and conflict detection.
- Whether all aggregate changes sit inside an appropriate transaction.

Do not look only at one UPDATE statement on the root table and conclude no other operations happened. An aggregate with collections or child components may issue multiple commands per the module's persistence strategy.

If using explicit insert/update APIs on template or aggregate operations, verify that API's contract separately from repository `save`.

### 12.2. Spring Data MongoDB

In MongoDB, examine the document ID, version, replacement/update, and upsert capability of the exact operation path.

Some `save` paths may use upsert behavior; when version is present, the write path and conflict checks may differ. Do not infer "ID already present so update only" from JPA rules.

Evidence should include:

- The document in the collection before and after the operation.
- The actual command if you need to distinguish insert, replace, or update.
- Whether upsert is enabled on that command.
- Whether the version condition is included in the write operation.
- Whether the acknowledgment/write concern level is sufficient to observe errors the test expects.

Receiving an object back from the repository does not necessarily prove the server acknowledged at the level the application needs. Driver/store acknowledgment contracts are part of verification.

### 12.3. Reactive Modules

If a publisher has not been subscribed to, the reactive operation may not have executed yet.

```java
// Creating the pipeline alone is not proof that data was written.
Mono<ProbeDocument> result = reactiveRepository.save(document);
```

In reactive tests, you must subscribe and assert completion signals with an appropriate tool, such as `StepVerifier`. Errors may arrive as error signals at execution time.

Reactive transactions tie to the pipeline's execution context. Do not place an imperative transaction outside and assume it covers the same reactive resource.

Do not add `.block()` to business code just to make verification look imperative. Verify according to the application's actual execution model.

## 13. Mistakes That Devalue Verification Results

| Mistake | Why It Misleads | Correction |
| --- | --- | --- |
| Only asserting `save` returns non-null | Deferred operations may not have executed yet | Check data, flush, or complete the pipeline appropriately |
| Reloading in the same persistence context without considering cache | May return the old object back | Clear or use a fresh context and observe properly |
| Seeing UPDATE and calling it merge | Mixes entity API with store command | Separate API observation from SQL observation |
| Using a mock repository to conclude insert succeeded | No real mapping or store involved | Use integration tests for persistence |
| Using a substitute database and generalizing to another environment | Syntax, constraints, and providers may differ | State scope clearly and test on representative config |
| Asserting error only at the `save` line | Error may occur at flush/commit | Place assertions around the required execution boundary |
| Reusing an object after rollback without evaluating state | In-memory ID/version/flag may have changed | Reconstruct or reload state per retry design |
| Checking existence and assuming race conditions are gone | Data can change between two operations | Use store constraints and concurrency mechanisms |
| Unintentionally initializing entity with wrapper version equal to zero | Can alter new-entity detection | Preserve proper null/zero semantics and fixtures |

A good verification test must fail when the guaranteed behavior is altered. If changing the persistence branch or removing version still leaves assertions green, re-examine the evidence being collected.

## 14. Hands-On Exercise and How to Record Results

Pick a real repository in the active module and run three scenarios:

1. Create new with ID/version carrying the newness signal.
2. Update an object that has been persisted and reloaded.
3. Write using a stale state after data was updated by another transaction.

With JPA, add a detached merge scenario and distinguish the input instance from the returned instance. With JDBC or MongoDB, choose the corresponding operation per the module's model rather than calling it merge.

You can record results using a template:

```text
Module:
Provider/driver and store:
Repository implementation:
Entity and ID/version mapping:

Input state:
Store data before operation:
Detection strategy:
Observed API/operation:

Execution boundary: flush / publisher completion / commit
Reloaded data:
ID/version after operation:
Exception or error signal if any:

Conclusion:
Scope not yet verified:
```

The conclusion should be specific, for example: "With the standard JPA repository and this mapping, the nullable version routes a new entity into the persist branch; data is flushed and reloaded accurately; transactional test still rolls back at the end." Do not generalize to "every `save` inserts when ID is null."

Verifying insert/update/merge is valuable when it connects metadata, module decisions, and store outcomes. That way, Spring Data's shared abstractions can be used properly without obscuring the capabilities and limits of the underlying persistence technology.