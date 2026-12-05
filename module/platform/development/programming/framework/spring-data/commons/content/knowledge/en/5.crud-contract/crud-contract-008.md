# New-Entity Detection, Versioning, and Optimistic Locking Capabilities

A Java object just created with `new` is not necessarily recognized by Spring Data as a new entity. An entity with a non-null ID does not necessarily already exist in the data store. And a `save` call succeeding in a single-threaded flow does not prove it is protected against concurrent updates.

In the **CRUD Contract** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), this lesson connects three related concepts with distinct responsibilities: **new-entity detection**, **version properties**, and **optimistic locking**. Commons supplies shared abstractions and metadata; how a module uses them to store data and detect conflicts must be understood in terms of the store's capabilities.

Concrete examples use Spring Data JPA with Jakarta Persistence. Parts involving `EntityManager`, `persist`, `merge`, or JPA annotations belong to the JPA implementation path. Do not carry those details wholesale over to JDBC, MongoDB, or reactive repositories merely because they appear in the Spring Data ecosystem.

## 1. Three Different Questions in One Save

Suppose an application manages reservable inventory for an item:

```text
StockItem
├── id: managed item identifier
├── sku: item code
├── available: quantity still available to reserve
└── version: version used for concurrency control
```

When calling `save(item)`, there are at least three distinct questions:

| Question | Responsibility |
| --- | --- |
| Is this object treated as new or already persisted? | The module's new-entity detection mechanism and model metadata. |
| Which version of the data does the object carry? | The version property and state read or assigned on save. |
| Has the data changed since the version the caller holds? | Write condition and optimistic locking enforced by the store. |

A version value can participate in both new-entity detection and conflict checking. That does not make the two steps the same:

- New-entity detection generally decides before or during choosing the save path.
- Optimistic locking checks must compare against stored state in a way that closes the race window on the write operation.

```mermaid
flowchart TD
    SAVE[Receive save request] --> NEW[Evaluate new status per module]
    NEW --> CREATE[Creation path]
    NEW --> UPDATE[Save path for existing state]
    CREATE --> RESULT[Save result or error]
    UPDATE --> CHECK[Check write condition and version if supported]
    CHECK --> RESULT
```

The diagram illustrates conceptual responsibilities. It does not claim every module executes exactly two database statements or uses the same internal algorithm.

## 2. A New Entity Is Not the Same as a Newly Created Java Instance

### 2.1. A New Instance Can Represent Existing Data

A request can be mapped into a freshly allocated Java instance holding the ID and version of previously read data. That instance is new in memory, yet business logic is requesting an update to an existing record.

Conversely, an application can assign a UUID to an aggregate right in its constructor. That instance already has a non-null ID before being saved for the first time.

```text
Scenario A: new object + empty ID          -> may be a creation request
Scenario B: new object + pre-assigned ID   -> can still be a creation request
Scenario C: new object + existing ID/ver   -> may represent existing data
```

Do not use Java object allocation timing in place of a persistence detection strategy.

### 2.2. ID Is a Signal, Not an Existence Proof Query

Spring Data infrastructure has metadata-based new-entity detection strategies, such as inspecting the ID, version, or delegating to `Persistable.isNew()`. Details and precedence must be checked for the module in use.

Under ID-based strategies, a null reference ID is typically a new-entity signal; when the ID is a numeric primitive, some infrastructure uses zero as the default signal. Do not equate a `Long` equal to `0L` with a primitive `long` ID equal to `0`, and do not generalize this rule across all mappings.

More importantly, metadata-based detection does not necessarily run `existsById` before every save. Being "not new" under the strategy is not proof that the record definitely still exists at write time.

### 2.3. Checking Existence Yourself Does Not Eliminate Races Either

```java
if (repository.existsById(id)) {
    repository.save(item);
}
```

Between the two calls, another thread can modify or delete the data. If the requirement is to write based on a previously read version, you need a write condition or proper concurrency control, not just a detached existence check.

## 3. How Does Spring Data JPA Detect New Entities?

Under Spring Data JPA's default strategy, a **non-primitive** version property is inspected first. If such a property exists and its value is null, the entity is considered new. When no version property qualifies for this check, ID inspection is used via the corresponding mechanism.

Example of an entity with:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;

@Version
private Long version;
```

How to interpret common states:

| Model state | Interpretation under the JPA strategy above |
| --- | --- |
| `id == null`, `version == null` | Entity is detected as new. |
| ID already assigned by application, `version == null` | Nullable version can still mark it as new, if mapping uses assigned IDs properly. |
| ID present, version already set by persistence provider | Entity typically follows the non-new path. |
| ID present, no version declared usable for new detection | ID-based detection mechanism must be examined. |
| ID present, version stale compared to database | Not new; this may be a write conflict rather than a creation request. |

The assigned-ID row represents a different mapping strategy from the `@GeneratedValue` field in the initial snippet. Do not simultaneously ask the provider to generate an ID and arbitrarily assign an ID to test another strategy.

Spring Data JPA typically uses `EntityManager.persist` for the new path and `EntityManager.merge` for the non-new path. That is not a promise that `persist` always emits SQL immediately or that `merge` always issues exactly one `UPDATE`.

### 3.1. Why Is a Nullable Version Useful?

A `Long version` property can represent the "not yet set by the persistence provider" state using null. After saving and reloading state appropriately, it holds a provider-managed version value.

```java
@Version
private Long version;
```

Do not initialize this field to `0L` manually just to avoid null. Under the detection strategy above, a non-null value can cause a new entity to be detected as not new.

Nor should you write business logic assuming every provider and store assigns the same initial version number. In the update example, we only need to know that the version was set and is properly managed by the supporting mechanism.

### 3.2. Primitive Versions Must Be Distinguished

```java
@Version
private long version;
```

In JPA, zero can be a valid initial version. Spring Data JPA does not use a primitive version's null check to detect newness; it falls back to another suitable detection mechanism, such as the ID.

Therefore, do not apply a rule "zero version definitely means new" for JPA. This differs from metadata strategies that may treat zero as a default signal in certain other modules or property types.

### 3.3. What Can Mis-Detecting Newness Cause?

- A new entity with an assigned ID and no suitable strategy can unintentionally take the `merge` path, creating extra queries or mapping/provider-dependent behavior.
- An existing entity marked as new can take the creation path and fail with identifier or constraint errors.
- A reconstructed object missing its version can be treated as new instead of a valid update.

Do not fix these situations by manually tweaking version numbers until errors stop. Inspect where the object came from, the ID-allocation strategy, and the new-entity detection strategy.

## 4. When Is `Persistable.isNew()` Needed?

`Persistable<ID>` is a Commons abstraction allowing a model to provide its ID and newness signal. In modules supporting this mechanism, infrastructure can delegate detection to `isNew()`.

A common case is when IDs are assigned by the application before saving while the model does not use a nullable version to assist new-entity detection.

Example of a JPA-specific base class:

```java
import java.util.Objects;
import java.util.UUID;
import jakarta.persistence.Id;
import jakarta.persistence.MappedSuperclass;
import jakarta.persistence.PostLoad;
import jakarta.persistence.PostPersist;
import jakarta.persistence.Transient;
import org.springframework.data.domain.Persistable;

@MappedSuperclass
public abstract class AssignedIdEntity implements Persistable<UUID> {

    @Id
    private UUID id;

    @Transient
    private boolean newEntity = true;

    protected AssignedIdEntity() {
    }

    protected AssignedIdEntity(UUID id) {
        this.id = Objects.requireNonNull(id, "id");
    }

    @Override
    public UUID getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return newEntity;
    }

    @PostPersist
    @PostLoad
    private void markNotNew() {
        newEntity = false;
    }
}
```

This is a base class; concrete entities must extend it, be mapped, and satisfy JPA requirements. Because the ID field carries field annotations, the example uses JPA field access. `newEntity` is lifecycle helper state and is not mapped to a column.

The `PostPersist`, `PostLoad`, and `Transient` annotations in the example belong to JPA. For other modules, design the corresponding state-transition mechanism rather than copying JPA callbacks verbatim.

### 4.1. Responsibilities Accompanying the New Flag

- An entity created by the application for initial save carries a flag matching creation intent.
- An entity loaded from persistence transitions to non-new state.
- Do not return `true` forever merely to avoid the update path.
- When reconstructing an object from a request or message, do not assume a constructor setting the new flag reflects update intent accurately.

`PostPersist` is also not a notification that the entire transaction committed. If the transaction rolls back after the callback, the state on the instance may no longer reflect real database existence. Do not blindly reuse that instance for a subsequent attempt.

### 4.2. `isNew()` Does Not Provide Optimistic Locking

The new flag only helps choose the persistence state-handling path. It does not check whether someone else modified the data.

If an entity both implements `Persistable` and has a version, keep the two roles distinct: `isNew()` can drive new-entity detection under the module's mechanism, while `version` participates in update control when the store supports it. Do not add `Persistable` merely to "enable optimistic locking."

## 5. How Does Optimistic Locking Solve Lost Updates?

Suppose initial stock is `10` and the illustrative version is `7`. Two requests read the same state before either writes:

| Step | Request A | Request B | Database |
| --- | --- | --- | --- |
| 1 | Reads `available=10`, `version=7` | | `10`, version `7` |
| 2 | | Reads `available=10`, `version=7` | Unchanged |
| 3 | Reserves 3, wants to write remaining `7` | | Write succeeds, version changes |
| 4 | | Reserves 4 from stale read, wants to write remaining `6` | Version is no longer `7` |

If B overwrites without an appropriate condition, the database can end at `6`, losing the effect of A reserving 3. That is a form of lost update.

With version-based optimistic locking, the write idea typically takes the shape:

```sql
UPDATE stock_items
SET available = :new_available,
    version = :new_version
WHERE id = :id
  AND version = :expected_version;
```

This SQL only illustrates the write condition in a relational store, not mandatory exact SQL for every provider. If zero rows still match the expected version, the implementation has grounds to detect a conflict rather than treating the operation as a normal successful update.

The decisive factor is **attaching the version condition to the write operation**. Reading the version beforehand and then running an unconditional write does not create the same guarantee: changes can still slip in between.

### 5.1. Version Is Not How Many Times a User Clicked Save

Version serves persistence and concurrency control. Do not use it as an invoice number, business sequence, or a counter incremented arbitrarily by application logic.

One business operation can produce different synchronization paths. Version allocation and increments should be managed by the module-supported mechanism, unless you are intentionally building a custom operation with full corresponding conditions and responsibilities.

### 5.2. Conflicts Do Not Only Come from Two People Editing Simultaneously

An object can carry a stale version from sitting in memory for a long time, from a delayed message, or because the record was previously modified or deleted. The mechanism does not require two threads running at the exact same millisecond to detect stale state.

Version also differs from auditing: modification timestamps and actors help with traceability, but do not automatically create atomic update conditions the way version mechanisms support.

## 6. JPA Example: Saving Stock Quantities with Version

The following snippets belong to an application that already has Spring Data JPA, a JPA provider, a driver, and suitable database configuration. They illustrate the model and write path, not an entire project.

### 6.1. Entity with Provider-Managed Version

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
@Table(name = "stock_items")
public class StockItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int available;

    protected StockItem() {
    }

    public StockItem(String sku, int available) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU must not be blank");
        }
        if (available < 0) {
            throw new IllegalArgumentException("Stock quantity must not be negative");
        }
        this.sku = sku;
        this.available = available;
    }

    public void reserve(int quantity) {
        if (quantity <= 0 || quantity > available) {
            throw new IllegalArgumentException("Invalid reservation quantity");
        }
        available -= quantity;
    }

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getSku() {
        return sku;
    }

    public int getAvailable() {
        return available;
    }
}
```

Do not expose a business setter to arbitrarily modify `version`. A new object has null ID and version; the persistence provider manages those values according to mapping.

### 6.2. Repository and Service

```java
package com.example.inventory;

import org.springframework.data.repository.CrudRepository;

public interface StockItemRepository extends CrudRepository<StockItem, Long> {
}
```

```java
package com.example.inventory;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {

    private final StockItemRepository items;

    public InventoryService(StockItemRepository items) {
        this.items = items;
    }

    @Transactional
    public void reserve(Long id, int quantity) {
        StockItem item = items.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Item not found"));
        item.reserve(quantity);
        items.save(item);
    }
}
```

The service expresses business intent: read stock, validate the request, mutate, and save inside an appropriate transaction boundary. In JPA, managed entities also have dirty checking; the `save` call here keeps the orchestration path explicit without turning dirty checking into a universal Commons guarantee.

If two transactions read the same version and write concurrently, the JPA/version mechanism can cause one transaction to fail at synchronization or commit. Checking `quantity <= available` in memory alone is not enough to detect changes that occurred after the read.

Do not build responses assuming the new version is always immediately present right after `save` inside the transaction body. Synchronization and version increment timing can depend on the provider; if you need to publish post-write state, design the observation point around transaction completion boundaries.

## 7. Verifying Conflicts with Two Stale Reads

You do not need sleeps or hard-to-control two-thread timing to test the stale-version case. You can read two snapshots first, save snapshot A successfully, and then attempt to save snapshot B.

The test snippet below assumes:

- A JPA application context exists that scans the entity and repository above.
- Profile `test` connects to a dedicated test database with schema prepared.
- JUnit Jupiter, AssertJ, and appropriate Spring Boot test libraries are present.
- There is no outer test transaction; each `TransactionTemplate` call below creates a separate boundary in this context.
- No concurrent cleanup tasks run against the same database.

Example configuration for an embedded H2 database in the test environment could use `generate-unique-name: true` and `ddl-auto: create-drop`, with H2 on the test classpath and no external URL override. Only apply create/drop schema policies to disposable test data.

```java
package com.example.inventory;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.Objects;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@ActiveProfiles("test")
class StockOptimisticLockTest {

    @Autowired
    private StockItemRepository items;

    @Autowired
    private PlatformTransactionManager transactionManager;

    private TransactionTemplate tx;

    @BeforeEach
    void configureTransactions() {
        tx = new TransactionTemplate(transactionManager);
    }

    @AfterEach
    void removeTestData() {
        items.deleteAll();
    }

    @Test
    void rejectsAStaleSnapshotInsteadOfLosingAnUpdate() {
        StockItem created = Objects.requireNonNull(tx.execute(status ->
            items.save(new StockItem("BOOK-001", 10))
        ));
        Long id = created.getId();

        StockItem a = readInTransaction(id);
        StockItem b = readInTransaction(id);
        Long expectedVersion = b.getVersion();

        assertThat(expectedVersion).isNotNull();
        assertThat(a.getVersion()).isEqualTo(expectedVersion);

        a.reserve(3);
        tx.executeWithoutResult(status -> items.save(a));

        b.reserve(4);
        assertThatThrownBy(() ->
            tx.executeWithoutResult(status -> items.save(b))
        ).isInstanceOf(OptimisticLockingFailureException.class);

        StockItem current = readInTransaction(id);
        assertThat(current.getAvailable()).isEqualTo(7);
        assertThat(current.getVersion()).isNotEqualTo(expectedVersion);
    }

    private StockItem readInTransaction(Long id) {
        return Objects.requireNonNull(tx.execute(status ->
            items.findById(id).orElseThrow()
        ));
    }
}
```

In the example's standard JPA/Spring setup, provider errors are translated into Spring's exception hierarchy, so the assertion checks `OptimisticLockingFailureException`. When changing persistence configuration or invocation boundaries, verify the actual exception type exposed and when it occurs.

### 7.1. Why Not Put `@Transactional` on This Test?

If the test has an enclosing transaction and the transaction templates join it under default propagation, the steps may no longer be separate transactions as intended. The persistence context can also keep returning the same entity, preventing the two reads from producing two independent snapshots.

The example intentionally avoids an enclosing test transaction. Each read finishes its transaction before the next step; objects carrying stale state are used to deterministically reproduce the conflict.

This check verifies the stale-version handling path. It does not replace multi-threaded stress tests or testing different isolation levels.

### 7.2. Why Not Compare Version Against a Fixed Number?

The test captures the read version, then verifies the current version differs from it after the successful update. There is no need to assert that the initial version must be `0` or another fixed number to prove a conflict was detected.

At the same time, checking that remaining stock is `7` proves B's stale write did not overwrite A's result to `6`. Asserting only "an exception occurred" without re-reading state misses half the evidence about what data remained after failure.

### 7.3. Why Not Keep Inspecting A's Old Instance?

JPA may merge detached state into another managed instance. The result of `save` should be used if you want to continue with post-save state in the right context; do not assume the input instance already has the new version.

In this test, after saving A, we intentionally re-read the database in another transaction to observe the committed result. We do not use the version on A's detached instance as substitute evidence.

## 8. Optimistic Locking Capabilities Depend on Module and Write Path

Having a version annotation in the project is not enough to conclude every operation is protected equally.

| Storage path | What to verify |
| --- | --- |
| Spring Data JPA | `jakarta.persistence.Version` annotation, mapping/provider, managed vs. detached entity, and flush/commit timing. |
| Spring Data JDBC | Relational-module version metadata, aggregate persistence style, and corresponding write conditions; do not rely on a JPA persistence context. |
| Spring Data MongoDB | Module-supported version annotation, which operations participate in version checks, and appropriate write-acknowledgment configuration. |
| Reactive modules with version support | Module update mechanism, driver, and when the publisher executes and emits errors. |
| Direct access or custom bulk code | Does it include version in conditions, increment version, and handle affected-row counts properly? |

In modules using Spring Data annotations, you may encounter `org.springframework.data.annotation.Version`. It is different from `jakarta.persistence.Version`. Choose the import matching the module mapping your model, not whichever annotation the IDE suggests first.

In MongoDB, observing conflicts also relates to having an appropriately acknowledged write concern. Do not infer that an unacknowledged write path provides the same error-reporting guarantees required by the module for optimistic locking.

With reactive repositories, receiving a publisher is not proof the operation has finished. Version errors appear according to the reactive execution lifecycle, not necessarily on the line creating the publisher.

### 8.1. Bulk or Direct Updates Can Bypass Entity Mechanisms

A bulk JPQL query, direct SQL, or store bulk API may not go through the same version-checking, callback, and auditing lifecycle as saving a single entity.

If choosing a custom update path, decide clearly:

1. Is the expected version included as a condition in the write operation?
2. Is the version updated consistently per the design?
3. Is zero matching rows treated as nonexistence or a conflict?
4. Do entities currently in memory or a persistence context become stale?

Do not perform direct writes bypassing version and still expect other `save` calls to detect all of those modifications.

### 8.2. A Root Version Does Not Automatically Lock Every Aggregate Component

An aggregate can span multiple entities or multiple storage representations. A version on the root protects operations that the module and mapping actually tie to that root; it does not automatically ensure every change in child tables, documents, or child entities increments the root version.

If business rules require the whole aggregate to share one consistency boundary, inspect the write path of each component, transactions, and conflict detection. Do not merely spot a `version` field on the root and assume the design is finished.

## 9. Handling Conflicts Through Business Intent

When B fails in the reservation example, there are two distinct pieces of data:

```text
Stale state B computed: available = 6
B's intent:             reserve 4 more units
```

If you re-read stock `7` and re-apply the intent to reserve `4`, the result can be `3` after re-checking business rules. If you merely re-write the old number `6` with the new version, the application is continuing a calculation based on stale data.

A possible handling workflow is:

1. Let the failed transaction end and roll back according to its mechanism.
2. Classify the conflict and decide whether to allow a retry or ask the user to review the data.
3. If retrying, open a new transaction and read the current state.
4. Re-verify the business intent and rules against the fresh state.
5. Execute the write, with retry attempts bounded by application policy.

Do not continue a transaction already marked rollback-only as if tweaking the version field would allow it to commit. Do not blindly reuse an entity whose state or `isNew` flag already went through a failed save attempt.

### 9.1. Do Not Catch Errors Only Around `save` and Ignore Commit

In JPA, version errors can be detected at merge, flush, or transaction completion. If handling belongs at an orchestration layer, place the handler where it can observe the outcome of the entire transaction boundary.

A `try/catch` block inside a `@Transactional` method body may not see errors raised after the method body finishes. Any retry must ensure the next attempt has a fresh transaction and fresh state.

### 9.2. Avoid Assuming Every Operation Should Auto-Retry

Updating values from a stale screen may need to report a conflict so the user decides. A quantity adjustment request may fit re-reading and recomputing if business conditions allow.

If the use case has side effects outside the database, a database rollback does not automatically undo them. Retry policies must account for safe idempotency of the whole use case, not just whether `save` can run again.

### 9.3. Client-Supplied Versions Have a Distinct Role

Suppose a user reads a record and submits an edit several minutes later. If the server always reads the latest record and overwrites per request without checking the version the user saw, `@Version` can still guard against races during the server's read/write window, yet it will not catch decisions made on a stale screen.

When business logic requires that check, include the expected version or an equivalent condition in the update contract. Compare it against the read state to detect a stale view, while keeping the version mechanism on the write operation to guard against further changes after the comparison.

Do not copy a client-supplied version onto a managed entity merely to make an update look valid. Version is a condition to verify, not a value to tweak just to pass validation.

## 10. Scenarios to Verify Before Broader Use

| Scenario | Expectation to confirm |
| --- | --- |
| New entity with store-generated ID | Detected as new; post-save ID/version have proper state. |
| New entity with application-assigned ID | Creation path is chosen per an intentional strategy. |
| Loaded entity that is updated | ID keeps identity; version is managed properly per module. |
| Two snapshots with the same version saved sequentially | Stale write does not silently overwrite the newer result. |
| Record deleted after being read | Application handles absence or conflict per store capabilities. |
| Transaction rolls back after persistence callbacks | Instance flags are not treated as proof data persisted. |
| Direct or bulk update | Version condition and in-memory state are handled consistently if needed. |
| Write from a stale client view | Client's expected version is validated per update contract. |

Re-reading data in the right context helps distinguish in-memory state from state accepted by the store. Do not merely check that a version field changed on an object and conclude the whole transaction committed.

When testing JPA, watch the persistence context and outer test transactions. When using another module, substitute its corresponding observation mechanism; do not copy `EntityManager` flush/clear patterns to a non-JPA store.

## 11. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| Having an ID means it already exists in the database. | IDs can be assigned before the first save; existence still depends on actual stored data. |
| Version equal to zero always means new. | Rules depend on type and module; JPA primitive versions do not use a null check. |
| `isNew()` already checks for conflicts. | It serves new-state detection; optimistic locking is a separate responsibility. |
| Having a version annotation protects every update statement. | Check whether the operation actually goes through the version mechanism. |
| Incrementing version manually before `save` avoids errors. | Can break expected conditions and the persistence lifecycle. |
| `@Transactional` makes all lost updates disappear. | Transaction, isolation, and concurrency control must be chosen appropriately. |
| Auditing timestamps can replace version. | Tracking who/when does not create atomic write conditions. |
| Retry by re-saving the same stale snapshot. | Re-read and re-apply business intent on fresh state per policy. |
| Root version automatically covers every child entity. | Protection boundaries depend on write paths, mapping, and store. |
| Errors can only appear on the `save` line. | They can appear at synchronization or transaction completion. |

## 12. Scenario Exercises

### Exercise 1: UUID Already Set Before First Save

An entity is created with a non-null UUID, no nullable version, and does not implement `Persistable`. `save` unexpectedly takes the non-new path.

**Hint:** Check the module's detection mechanism, ID-allocation strategy, and whether a nullable version or `Persistable` fits. Do not assume having a UUID means it already exists.

### Exercise 2: Initializing `Long version = 0L`

A JPA model sets that default value to avoid nulls. What might change in new-entity detection?

**Hint:** Under the nullable-version strategy, a non-null value removes the "not yet set by the persistence provider" signal. Do not arbitrarily initialize the provider's version.

### Exercise 3: Stale Snapshot Wants to Write Stock Quantity

A and B both read quantity `10`. A reserves `3` successfully. B tries to reserve `4` from the stale snapshot and hits a version error. On retry, should B base its calculation on `6` or on the intent to reserve `4`?

**Hint:** Read current state and re-evaluate the intent. The number `6` was computed from stale state and would continue causing a lost update.

### Exercise 4: Test Sees No Conflict

Both reads run inside a single `@Transactional` test and share one persistence context. Why might the test fail to produce two independent snapshots?

**Hint:** The context can return the same managed entity, and default sub-transactions may join the test transaction. Design intentionally separate transaction boundaries.

### Exercise 5: Direct SQL Update

A tool updates `available` while leaving `version` unchanged. Will other `save` calls reliably detect all of those changes?

**Hint:** If a write path bypasses the version mechanism, version-based conflict assumptions can break. All relevant write paths must follow a consistent policy or be designed in coordination.

New-entity detection selects the save path; version describes the state to compare; optimistic locking protects the write paths the store genuinely supports. Keeping these three responsibilities distinct helps you apply the Commons CRUD contract accurately, especially with pre-assigned IDs, concurrent updates, or moving between storage modules.
