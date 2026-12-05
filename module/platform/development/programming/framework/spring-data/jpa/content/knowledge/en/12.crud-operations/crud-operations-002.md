# Detecting new entities via version, id, and Persistable

`repository.save(entity)` does not simply execute "INSERT if absent, UPDATE if present." First, Spring Data JPA must decide whether the instance is considered new in order to choose the right JPA call: `persist` or `merge`.

That decision is normally based on metadata and state on the Java object, not an existence-check query run automatically for every save. With pre-assigned keys, early-generated UUIDs, or improperly initialized versions, the chosen branch can differ from the business author's intent.

This lesson explains the detection order, how to use `Persistable`, and limitations related to lifecycle, transactions, rollback, and testing. Examples use Jakarta Persistence together with Spring Data JPA's standard detection mechanism.

## 1. isNew determines the API, not directly a SQL statement

You can picture the behavior of `save` as:

```text
Entity được xem là mới?
  ├─ Có    → EntityManager.persist(entity)
  └─ Không → EntityManager.merge(entity)
```

This is an explanatory model, not a claim that a `save` always runs SQL immediately at that line.

`persist` makes a new entity managed and schedules it for writing according to lifecycle. `merge` copies new/detached state onto an appropriate managed instance; it does not strictly mean only UPDATE runs. Actual INSERT/UPDATE is still determined by provider, mapping, and persistence state. [EntityManager API](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/EntityManager.html)

Do not treat `save` or `merge` as an atomic upsert equivalent to a database-specific SQL statement. They carry entity and persistence context semantics along with corresponding version/cascade rules.

## 2. Detection order in Spring Data JPA

With standard repository configuration, you can use the following decision tree:

```mermaid
flowchart TD
    A[Entity được truyền vào save] --> B{Implement Persistable?}
    B -->|Có| C[Dùng entity.isNew]
    B -->|Không| D{Có Version kiểu không primitive?}
    D -->|Có| E{Version có null?}
    E -->|Có| F[Xem là mới]
    E -->|Không| G[Xem là không mới]
    D -->|Không| H{ID có null?}
    H -->|Có| F
    H -->|Không| G
```

The diagram focuses on object IDs such as `Long`, `String`, and `UUID`. For primitive ID types or specialized mappings, check the metadata and version in use; choosing wrappers generally expresses the absent-ID state more clearly.

Key points:

- `Persistable` provides custom detection via `isNew()`.
- By default, the JPA module prioritizes a **non-primitive** version.
- Only when no suitable version exists does it fall back to checking the ID.
- This does not verify whether a corresponding row exists in the database.

The mechanism and primitive-version exception are described in Spring Data JPA documentation. [Persisting entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html)

## 3. Null ID: the simple case of generated keys

Example:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

If the entity has no wrapper version and does not yet have an ID:

```text
id = null → được xem là mới → persist
```

After the provider supplies a key, the ID is no longer null. A reloaded or detached instance with an existing ID is normally considered not new under the ID branch.

Do not deliberately assign an arbitrary value to an ID field with `@GeneratedValue` to steer the save branch. Provider-managed keys must be used per the generator contract; combining "generated ID yet application pre-assigns it" can create invalid state.

`id != null` also does not prove commit. A generator can issue an ID before INSERT, or an INSERT can occur and the transaction subsequently roll back.

## 4. Wrapper version is evaluated before ID

Example with an application-assigned key:

```java
@Id
@Column(name = "customer_id", length = 40)
private String id;

@Version
private Long version;
```

A new instance can have:

```text
id = "C-001"
version = null
```

Even though the ID already has a value, the null wrapper version causes Spring Data JPA to treat the entity as new. This is useful for entities with assigned IDs that genuinely use optimistic locking.

After the provider handles persistence, the version is initialized by the corresponding mechanism. A non-null version, including `0L`, is a "not new" signal in this detection branch.

Do not manually initialize:

```java
@Version
private Long version = 0L;
```

and expect a new entity to still be detected via `id == null`. When a wrapper version is present, a non-null value decides the branch before inspecting the ID.

Also do not reset an existing entity's version to null to "force an insert" or suppress optimistic locking errors. Version belongs to concurrency control; altering it arbitrarily breaks both state detection and update protection.

## 5. Primitive versions do not have the same meaning

Compare:

```java
@Version
private Long version;  // Có thể null.
```

with:

```java
@Version
private long version;  // Luôn có một giá trị, mặc định là 0.
```

In JPA, the initial version value of a persisted entity can be zero. Thus a primitive `long version == 0` cannot distinguish new from already saved. Spring Data JPA does not treat a primitive version as "zero means new"; it falls back to ID-based detection.

Do not apply the rule table of another Spring Data module or generic Commons rules while overlooking JPA's specific difference.

Matrix for object-typed IDs without implementing `Persistable`:

| Mapping/state | ID | Version | Detection branch | Chosen API |
|---|---|---|---|---|
| No version | null | — | New by ID | persist |
| No version | Has value | — | Not new by ID | merge |
| `Long @Version` | null | null | New by version | persist |
| `Long @Version` | Has value | null | New by version | persist |
| `Long @Version` | Has value | `0L` | Not new by version | merge |
| `Long @Version` | null | `0L` | Not new by version | merge, though state may be invalid per mapping |
| `long @Version` | null | `0` | New by ID | persist |
| `long @Version` | Has value | `0` | Not new by ID | merge |

The table describes API selection in Spring Data JPA; it does not guarantee the provider will accept every one of those data combinations.

## 6. Example of assigned ID with a real version

```java
package com.example.customer;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "assigned_customer")
public class AssignedCustomer {
    @Id
    @Column(name = "customer_id", nullable = false, length = 40)
    private String id;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    @Column(name = "display_name", nullable = false, length = 200)
    private String displayName;

    protected AssignedCustomer() {
    }

    public AssignedCustomer(String id, String displayName) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id must not be blank");
        }
        this.id = id;
        rename(displayName);
    }

    public void rename(String displayName) {
        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException("displayName must not be blank");
        }
        this.displayName = displayName;
    }

    public String getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

Repository:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface AssignedCustomerRepository
        extends JpaRepository<AssignedCustomer, String> {
}
```

An instance created via the constructor has an ID yet a null version. When saving as new, the provider manages initializing the version; no setter is needed for clients to assign version in this example.

`@Column(nullable=false)` on version describes the DB column, while Java version can be null on an unpersisted instance. These two do not contradict: the provider must fill in an appropriate value before writing a valid row.

Add `@Version` only when the entity genuinely needs optimistic locking and the schema supports it. Do not treat version as an arbitrary flag just to reduce SELECTs in an import job.

## 7. Pre-assigned keys without a version

Common scenarios:

- The ID is a code supplied by a source system.
- A UUID is pre-generated by the application.
- A business key is already known when creating the entity.
- Some composite IDs are built before saving.

Without a wrapper version and with a non-null ID, the default branch is usually `merge`, even when business code knows this instance has never been saved.

This can trigger extra checking/copying/loading work depending on the provider. Do not claim every merge always executes exactly one SELECT followed by one INSERT; actual SQL depends on mapping, provider, cache, and version.

In particular, a pre-assigned ID colliding with an existing row should not be treated as "automatically update it" if the business API is creation. Creation, update, and upsert choices must be explicitly defined rather than accidentally depending on state detection.

## 8. Persistable: the entity supplies its own isNew answer

`Persistable<ID>` fits when you need custom new-entity detection for entities such as assigned-ID entities without a version. Spring Data JPA uses `isNew()` instead of default inference.

Example:

```java
package com.example.customer;

import java.util.UUID;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.PostLoad;
import jakarta.persistence.PostPersist;
import jakarta.persistence.Table;
import jakarta.persistence.Transient;
import org.springframework.data.domain.Persistable;

@Entity
@Table(name = "imported_customer")
public class ImportedCustomer implements Persistable<UUID> {
    @Id
    @Column(name = "customer_id", nullable = false)
    private UUID id;

    @Column(name = "display_name", nullable = false, length = 200)
    private String displayName;

    @Transient
    private boolean newEntity = true;

    protected ImportedCustomer() {
    }

    public ImportedCustomer(UUID id, String displayName) {
        if (id == null) {
            throw new IllegalArgumentException("id is required");
        }
        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException("displayName must not be blank");
        }
        this.id = id;
        this.displayName = displayName;
    }

    @Override
    public UUID getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return newEntity;
    }

    public String getDisplayName() {
        return displayName;
    }

    @PostPersist
    @PostLoad
    void markNotNew() {
        this.newEntity = false;
    }
}
```

Here:

- Newly created via constructor: `isNew()` returns true even though UUID is already present.
- After `@PostPersist` callback: flag flips to false.
- Loaded entity: `@PostLoad` flips flag to false.
- The flag has `jakarta.persistence.Transient`, so it does not become a DB column.

The transient-flag plus callback pattern is presented by Spring Data JPA for assigned identifiers. [Persistable and lifecycle callbacks](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html)

The entity uses field access in the example. If the project uses property access, ensure supporting properties like `isNew` are not mapped unintentionally.

## 9. isNew is a real application responsibility

A wrong implementation might be:

```java
@Override
public boolean isNew() {
    return true;
}
```

It routes even existing entities down the `persist` branch. The provider may then report detached entity, duplicate identity, or constraint errors at persist/flush/commit.

Conversely, always returning false pushes every entity into merge and defeats the purpose of distinguishing new creation.

Do not let an HTTP client directly dictate a `newEntity` flag to control persistence operations. Use DTOs and explicit business workflows; the flag is internal supporting state, not an external INSERT/UPDATE switch.

Nor should you call `repository.existsById(id)` inside `isNew()` on every save as a default pattern. That can create repeated per-row queries, hard-to-manage dependency cycles, and still leave a race between checking and writing.

If multiple transactions create the same ID concurrently, primary key/unique constraints and database error policies must still protect uniqueness. `isNew` does not replace them.

## 10. PostPersist does not mean the transaction committed

Callbacks are invoked according to persistence lifecycle, not as a successful-commit notification. `save()` might not run the callback immediately if the operation still awaits flush; with another strategy, INSERT/callback may happen early.

After a successful `flush`, you may already have:

```text
ID được cấp hoặc đã dùng
version được khởi tạo
newEntity chuyển false
```

Yet the transaction can still roll back afterward. The DB retains no row, while the Java object does not automatically revert to its pre-transaction state.

Jakarta Persistence notes that entity state, version, and generated values after rollback may be inconsistent for reuse. [Entity lifecycle and rollback](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)

Therefore, when retrying a rolled-back creation operation:

- Use a fresh transaction/persistence context.
- Reconstruct the command/entity according to determined business state.
- Check whether the row may have committed in another call or whether commit outcome was ambiguous.
- Apply appropriate idempotency/unique keys.

Do not just reset the flag to true or version to null on a leftover object and consider every case solved.

## 11. Distinguish isNew from managed/detached state

| Question | Appropriate tool/concept |
|---|---|
| Will Spring Data choose persist or merge? | `EntityInformation`/`isNew` |
| Does the instance belong to the current persistence context? | `EntityManager.contains(entity)` |
| Does the row exist in the DB per a query? | Query by ID/business key |
| Has the transaction committed? | Transaction boundary and commit outcome |

An entity with a non-null ID and `isNew=false` can still be either managed or detached. Those two states are not distinguished solely by the new/old flag.

A loaded managed entity can be modified and dirty-checked inside a transaction without calling save again. Picking merge on an unnecessary call does not turn it into an "old" object in any different business sense.

Conversely, a Java instance created with `new` to represent an existing row does not become a managed update simply because it shares the same ID.

## 12. Use save's return value properly when merge occurs

For detached entities, `merge` returns the managed instance receiving the state; the input object itself does not become that instance.

Inside an active transaction:

```java
AssignedCustomer managed = repository.save(detachedCustomer);
managed.rename("Tên mới");
```

Do not ignore the return value and keep modifying `detachedCustomer` if you expect dirty checking to track changes after merge.

Still, transaction scope matters. If only the repository method's own transaction existed and ended when `save` returned, a variable named `managed` does not ensure the object remains managed on lines outside the transaction.

A clearer update flow is usually:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerService {
    private final AssignedCustomerRepository repository;

    public CustomerService(AssignedCustomerRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void rename(String id, String newName) {
        AssignedCustomer customer = repository.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("customer not found"));
        customer.rename(newName);
    }
}
```

The entity is loaded and modified within the same transaction. The example does not need to reset version, create a new object and guess `isNew`, or force a save for dirty checking.

If the API also needs to guard against updates from clients that read stale data, design an expected-version contract as required. Simply loading the latest row and editing it does not solve every stale-command scenario from users.

## 13. Inspecting detection decisions in a real context

When diagnosing, you can query the metadata Spring Data JPA uses:

```java
import org.springframework.data.jpa.repository.support.JpaEntityInformation;
import org.springframework.data.jpa.repository.support.JpaEntityInformationSupport;

JpaEntityInformation<AssignedCustomer, ?> information =
        JpaEntityInformationSupport.getEntityInformation(
                AssignedCustomer.class, entityManager);

boolean newBeforeSave = information.isNew(customer);
```

This snippet needs `EntityManager` and real entities in a test/diagnostic context. It is useful to verify effective metadata, especially when `@MappedSuperclass`, access strategies, or inherited versions are involved.

Do not turn calls to this support API into a parallel business-logic layer alongside repositories. The goal is to understand and verify decisions, not invent a custom SQL-selection mechanism.

## 14. Testing assigned IDs with a version

Example using the entity/repository above:

```java
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.data.jpa.repository.support.JpaEntityInformationSupport;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
class AssignedCustomerStateTest {
    @Autowired
    AssignedCustomerRepository repository;

    @Autowired
    EntityManager entityManager;

    @Test
    void assignedIdWithNullVersionIsRecognizedAsNew() {
        AssignedCustomer customer = new AssignedCustomer("C-001", "Lan");
        var information = JpaEntityInformationSupport.getEntityInformation(
                AssignedCustomer.class, entityManager);

        assertThat(customer.getId()).isNotNull();
        assertThat(customer.getVersion()).isNull();
        assertThat(information.isNew(customer)).isTrue();

        AssignedCustomer saved = repository.saveAndFlush(customer);
        assertThat(saved.getVersion()).isNotNull();
        assertThat(information.isNew(saved)).isFalse();

        entityManager.clear();
        AssignedCustomer loaded = repository.findById("C-001").orElseThrow();
        assertThat(loaded.getDisplayName()).isEqualTo("Lan");
        assertThat(information.isNew(loaded)).isFalse();
    }

    @Test
    void mergeReturnsManagedCopyForDetachedInstance() {
        AssignedCustomer original = repository.saveAndFlush(
                new AssignedCustomer("C-002", "Bình"));
        entityManager.clear();

        original.rename("Bình mới");
        AssignedCustomer saved = repository.save(original);

        assertThat(saved).isNotSameAs(original);
        assertThat(entityManager.contains(saved)).isTrue();
        assertThat(entityManager.contains(original)).isFalse();

        entityManager.flush();
        entityManager.clear();
        assertThat(repository.findById("C-002").orElseThrow().getDisplayName())
                .isEqualTo("Bình mới");
    }
}
```

`@DataJpaTest`'s default test wraps in a transaction to inspect managed state at the points above. It does not prove data committed for another client. If the goal is to test commit/rollback across transactions, design a test with appropriate boundaries instead of inferring from flush.

Do not hard-assert that the initial version must be a specific number if the contract under test is only that it is null before persistence and managed afterward.

## 15. Test matrix to cover for Persistable

For `ImportedCustomer`, cover:

| State | Expected `isNew` | What to verify |
|---|---|---|
| Newly created with assigned UUID | true | Repository recognizes new insert |
| After successful persist/flush | false after callback | Callback flips flag properly |
| Clear then reload | false | PostLoad does not leave initial true flag active |
| Detached loaded entity | false | Not forced through persist like a new entity |
| Another object created with duplicate ID | true per new factory | Duplicate handled per policy, not silently updated |
| Rollback after flush | Do not infer DB outcome from flag | Retry builds appropriate state/transaction |
| SaveAll with multiple new entities | Each entity detected properly | Do not let one shared flag represent the list |

For rollback, inspect the DB in a fresh transaction and do not reuse a failed persistence context. Depending on the test framework, prevent an enclosing test transaction from hiding the boundary under investigation.

When measuring performance, observe SQL and actual operations in the same provider/driver. `isNew=true` does not by itself guarantee JDBC batching, round-trip counts, or absence of SELECTs due to associations/cascades.

## 16. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Looking only at ID, ignoring wrapper version | Mispredicts save branch | Follow JPA module's metadata order |
| Initializing `Long version=0L` on new entities | Treated as not new | Let provider manage version per lifecycle |
| Treating primitive version zero as new | Wrong inference in Spring Data JPA | Use ID fallback or appropriate wrapper |
| Treating assigned ID as always detached in business terms | Conflates two concepts | Design explicit new detection for new entities |
| `isNew()` always true | Existing entities go to persist, causing duplicate/errors | Use proper flag and callbacks, test load/detach |
| Forgetting PostLoad | Loaded rows stay marked new | Flip flag on load |
| Transient flag saved as column | Unintended supporting-state column in schema | Check access strategy and right `@Transient` package |
| Ignoring save result after merge | Continuing to edit untracked detached object | Use returned value in transaction or load-and-modify |
| `existsById` then save to prevent races | Two transactions can still both see absent | Use constraints and concurrency/idempotency policy |
| Trusting current flag/version after rollback | Retry takes wrong branch or hits inconsistent state | Rebuild state per business outcome in a fresh context |

## 17. When is deeper customization needed?

Spring Data JPA allows customizing `EntityInformation`/repository factories, yet that is usually a specialized infrastructure choice, not the first step for handling a simple assigned ID.

Prioritize:

1. Understand the active mapping and default strategy.
2. Use a real version if the entity needs optimistic locking.
3. Use `Persistable` when an assigned-ID model needs an explicit lifecycle marker.
4. Use a dedicated `persist` path if an insert-only task has a strict contract and should not rely on repository auto-detection.
5. Customize the factory only when requirements cannot be met by the above and comprehensive tests exist.

Do not write a new detection layer just to mask a bug caused by resetting versions or deserializing entities improperly. Fixing creation/update boundaries and input data usually yields a clearer model.

## 18. Practice exercise

Create three test entities:

- An entity with generated `Long id`, no version.
- An entity with assigned ID and `Long @Version`.
- An entity with assigned UUID, no version, implementing `Persistable`.

Carry out:

1. Record ID/version/isNew before saving.
2. Save, flush, record state after callbacks/provider handling.
3. Clear and reload, comparing new-detection metadata.
4. Detach an entity, modify it, and use save's return value to verify merge.
5. In a separate test, create a duplicate ID to confirm create does not silently turn into update outside contract.
6. Test rollback after flush and write a retry flow that does not rely on leftover flags in the object.
7. Explain what changes if using a primitive version instead of a wrapper.

Record clearly which parts are Spring Data JPA choices, which are JPA/provider lifecycle, and which are database transaction outcomes.

## 19. Completion criteria

After this lesson, you should be able to:

- Predict persist/merge branches based on `Persistable`, wrapper version, and ID.
- Explain why primitive versions do not use zero to detect new entities in the JPA module.
- Distinguish `isNew` from managed/detached, DB existence, and committed state.
- Design assigned-ID entities without accidentally forcing every case through merge or persist.
- Manage transient flags via proper callbacks and understand post-rollback limits.
- Use `save`'s return value and transaction boundaries appropriately on merge.
- Test creation, load, detach, duplicate, and retry states.

New-entity detection is a decision at the boundary between repositories and JPA, not an absolute lookup of database state. When IDs, versions, and lifecycle markers have clear responsibilities, CRUD operations become predictable and safer against changes in how entities are created or imported.
