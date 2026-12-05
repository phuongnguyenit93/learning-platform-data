# Distinguishing the CRUD Contract from Each Store's Insert/Update/Merge Mechanisms

## 1. Calling `save` Does Not Mean One Universal Write Mechanism Across Stores

A service might call:

```java
Product saved = products.save(product);
```

From this call, you know the application is requesting to save a `Product` and receiving the result. Yet looking only at the name `save` is not enough to know:

- Whether an insert or an update occurs in the database.
- How the store detects whether the object is new.
- Whether current state is loaded before writing.
- Whether the input instance becomes a managed object.
- Whether null fields overwrite existing data.
- At what moment changes are flushed or committed.

The **SPRING_DATA_COMMONS** module provides shared abstractions such as repositories and CRUD. Store modules bring those contracts to a concrete storage technology. The provider, driver, and data store then determine the execution underneath.

This lesson helps you read that boundary accurately, avoiding treating `save` as another name for a SQL UPDATE or a universal upsert command.

## 2. CRUD Contracts and Physical Operations Live at Two Different Layers

### 2.1. The Contract of `save`

In `CrudRepository<T, ID>`:

```java
<S extends T> S save(S entity);
```

At the application level:

- The passed object must be non-null.
- The caller receives the post-save object per the repository's mechanism.
- Use the return value because the instance or state may differ from the input.
- Constraint errors, concurrency conflicts, or infrastructure errors can still occur.

The signature has no "insert only" or "update only" parameter. Nor does it promise a single statement or a single network round-trip.

### 2.2. Terms Easily Conflated

| Concept | Meaning |
| --- | --- |
| CRUD | Group of create, read, update, delete capabilities at the contract level |
| `save` | Repository method requesting to persist an object |
| Insert | Creating new data according to the store's mechanism |
| Update | Modifying existing data under the store's conditions and semantics |
| Upsert | Combined mechanism to update or insert per rules defined by the API/store |
| JPA `persist` | Placing a new entity into the persistence context's managed lifecycle |
| JPA `merge` | Merging object state into a managed entity and returning that managed entity |
| SQL MERGE | A database statement with engine-specific semantics |

JPA `merge` does not mean the SQL `MERGE` statement. The provider may execute multiple operations to satisfy a `merge` call.

Similarly, one save path being able to insert when absent does not turn the entire `CrudRepository` contract into an upsert API with identical guarantees across all stores.

### 2.3. Four Layers to Trace

```text
Business intent
  "create product" or "change product price"
              |
              v
Repository contract
  save(product)
              |
              v
Store module and metadata
  detect state, choose write path, apply mapping
              |
              v
Provider/driver and data store
  statements, concurrency control, constraints, commit
```

Do not jump straight from the word `save` to "this definitely runs an UPDATE."

## 3. Detecting New Objects Does Not Always Query Existence in the Database

### 3.1. Why Detect State?

A store module may need to choose between different execution paths for:

- Objects treated as new.
- Objects treated as already having persistence state.

To do that, infrastructure inspects metadata and state-detection rules. Common signals are ID, version, or `Persistable.isNew()`.

Do not assume every `save` call runs an existence query first to decide.

### 3.2. ID Is a Signal, Not Absolute Proof

| Situation | Why ID alone is not enough to infer |
| --- | --- |
| Null ID | May fit a new object, yet still requires a valid ID-generation strategy |
| Populated ID | May be an application-assigned ID for a new object |
| ID already allocated, then transaction rolled back | The Java object has an ID, yet data may not have committed |
| ID coming from a request | The sender may specify a record that does not exist |
| Valid ID with stale version | The record exists, yet the update may be rejected |

"Non-null ID" and "the record definitely exists" are two different statements.

### 3.3. Per-Module Rules Must Be Read Individually

Do not assume ID, version, and state-flag precedence is identical across all stores.

For example, Spring Data JPA typically prioritizes a non-primitive version property if present; if no suitable version type exists, it falls back to the ID under its default mechanism. A domain implementing `Persistable` can supply its own `isNew` decision.

Other modules have corresponding integration mechanisms, yet still require checking the rules and supported types in your exact version.

Understanding this prevents writing a generic base repository carrying the wrong assumption that "whenever `getId()` is non-null, it is always an update."

## 4. Spring Data JPA: `save` Chooses `persist` or `merge`

### 4.1. Conceptual Flow

In a typical base JPA implementation, you can picture it as:

```java
if (entityInformation.isNew(entity)) {
    entityManager.persist(entity);
    return entity;
}

return entityManager.merge(entity);
```

This is abbreviated code to explain execution-path selection, not a replacement implementation to copy into a shared repository.

Spring Data JPA chooses the path based on entity information. A JPA provider such as Hibernate handles entity lifecycle and generates SQL based on mapping, state, and dialect.

### 4.2. `persist` Does Not Just Mean "Execute INSERT Right Now"

`persist` places a new entity into the persistence context. The insert statement may execute at a point dictated by the provider and identifier strategy.

Some strategies must interact with the database early to obtain an ID; other changes may wait until flush.

Therefore:

- Calling `persist` does not mean committed.
- Having an ID does not mean the transaction finished.
- When SQL appears is not determined solely by the repository method name.

### 4.3. `merge` Does Not Automatically Turn a Detached Object into Managed

Suppose you have a detached object:

```java
Product detached = ...;

Product managed = products.save(detached);
```

If the save path uses `merge`, state from `detached` is merged into a managed instance. The caller must use `managed` as the result of the save operation.

The two references can differ:

```text
detached ── copy/merge state ──> managed
                                    |
                                    v
                       managed by persistence context
```

Continuing to mutate `detached` afterward does not guarantee further changes are tracked merely because you called `save` earlier.

If the object was already managed in the context, reference identity behavior may differ. Do not use an observation from that case to deduce a rule for all inputs.

### 4.4. `merge` Does Not Guarantee UPDATE Only

The provider may need to read data, obtain a managed entity, handle associations, and synchronize changes.

If the ID does not exist, the outcome depends on the state the system determines, ID/version mapping, and JPA provider rules. Some situations can lead to creating data; situations identifying a detached entity whose row is gone can fail with an error.

Do not rely on `merge` as a universal way to "update if present, insert if absent." If business logic requires exactly one of those behaviors, design the API and constraints accordingly.

## 5. Reading JPA Entity States to Understand `save` Behavior

| Conceptual state | Characteristics | What to keep in mind |
| --- | --- | --- |
| New, unmanaged | Object created in application, not yet in context | Must be detected as new properly |
| Managed | Managed by the persistence context | Changes may be tracked by dirty checking |
| Detached | Previously had persistence state, no longer managed by current context | Save may go through merge; use the returned result |
| Removed | Marked for deletion in context | Do not treat as a new object to save again |

These are JPA concepts. Do not carry the managed/detached model and dirty checking verbatim over to MongoDB or Spring Data JDBC.

### 5.1. Modifying a Managed Entity

Inside an appropriate JPA transaction:

```java
Product product = products.findById(id)
        .orElseThrow();

product.changePrice(newPrice);
```

If `Product` is managed, the provider can detect the change and write at flush without needing a `save` call just to trigger dirty checking.

An application may still keep the `repository.save` call as a matter of structuring the contract, while understanding that change tracking comes from JPA/the provider.

This does not mean mutating an object read from a repository is enough to persist changes in every store.

### 5.2. Constructing an Entity from a Partial Update Request

Suppose the database currently holds:

```text
id = 42
sku = KEY-001
name = Mechanical keyboard
price = 1200000
```

A request only wants to change the price. If a mapper constructs a `Product` with id 42, the new price, and `null` for `name` and `sku`, then calls `save`, `merge` does not automatically interpret `null` as "unchanged."

Those values can participate in the merged state, overwriting old data or violating constraints.

For partial updates, distinguish "field omitted" from "intentionally set field to null." Domain/service logic or the store's update API must enforce that rule properly.

## 6. Version and `Persistable` Affect Save-Path Selection

### 6.1. Version Does More Than Just Concurrency Control

In JPA, a non-primitive version property can be used in the default new-object detection rule:

```java
import jakarta.persistence.Version;

@Version
private Long version;
```

Under Spring Data JPA's usual mechanism:

- If a suitable version property exists and its value is null, the entity is considered new.
- If no version type usable for that decision exists, the ID is inspected.
- A primitive version cannot express null and therefore is not used the same way to distinguish new state.

An entity with an application-assigned ID and a null version can still take the `persist` path. Therefore, never look at the ID alone and assume `merge` is guaranteed.

Conversely, an update mapper that drops the version can cause state detection to diverge from the request's intent. Do not reconstruct an incomplete entity and expect `save` to infer the full context.

JPA uses the version annotation from its persistence API. Do not arbitrarily swap version annotations across stores merely because they share the same short name.

### 6.2. `Persistable` Supplies the `isNew` Decision

Commons provides the interface:

```java
import org.springframework.data.domain.Persistable;
```

When a store integrates this mechanism, the domain can supply `getId()` and `isNew()` instead of relying solely on default inference.

JPA example with application-assigned IDs:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.PostLoad;
import jakarta.persistence.PostPersist;
import jakarta.persistence.Transient;

import org.springframework.data.domain.Persistable;

@Entity
public class AssignedProduct implements Persistable<String> {

    @Id
    private String id;

    private String sku;

    @Transient
    private boolean newEntity = true;

    protected AssignedProduct() {
    }

    public AssignedProduct(String id, String sku) {
        this.id = id;
        this.sku = sku;
    }

    @Override
    public String getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return newEntity;
    }

    @PostPersist
    @PostLoad
    void markNotNew() {
        this.newEntity = false;
    }
}
```

The `newEntity` flag is not stored as a business property. Callbacks update it along the JPA lifecycle.

This pattern illustrates how an object with an ID can still be marked new. It is not a default strategy to add to every domain.

### 6.3. `isNew` Is a Responsibility That Must Stay Consistent

If you reconstruct `AssignedProduct` from a request carrying the ID of an existing record, the constructor still sets `newEntity` to `true`. Then the `persist` path may be chosen and fail instead of updating.

Callbacks also do not turn in-memory state into proof of commit. After an error or rollback, re-evaluate object lifecycle before reusing the instance.

Only use `Persistable` when you have a clear way to manage new/existing state across creation, loading, mapping, retries, and saving.

Do not make `isNew()` always return `true` just to force every call into an insert. When the domain object already exists, that strategy violates save intent and can raise duplicate-identifier errors.

## 7. MongoDB: `insert`, `save`, and Replacing Document State

### 7.1. No JPA-Style Persistence Context

Spring Data MongoDB maps domain objects to documents. You should not assume a document read back and mutated in memory will automatically be written by dirty checking like a JPA managed entity.

An explicit write operation is required to push changes to the store.

The repository can still expose `save` and `saveAll` under the familiar contract. However, the implementation does not go through `EntityManager` or JPA `merge`.

### 7.2. Distinguishing the `insert` and `save` Paths

In typical MongoDB repository mechanics, the new-object decision affects choosing the corresponding `insert` or `save` operation.

In Spring Data's MongoDB API:

- `insert` expresses creating a new document; duplicate identifiers or unique keys can raise errors.
- `save` with an existing identifier, on a non-versioned path as appropriate, can write state to the document by identifier and create the document if absent.
- Version mapping can turn the write path into a conditional update rather than an unguarded upsert.

These behaviors must be read under the specific API and mapping. Do not infer from one `save` path's create-if-absent capability that every repository `save` call across all stores works identically.

### 7.3. Example with Application-Assigned ID

Suppose a `ProductDocument` has:

```text
id = P-001
sku = KEY-001
name = Mechanical keyboard
price = 1200000
```

If the object has an ID, no version, and state rules select the `save` path, the ID not yet existing in the collection does not necessarily make the call fail. The corresponding `save` path may create the document under its mechanism.

If business logic says "create new only," pick the `insert` operation or design a corresponding create flow with appropriate identifier and unique-key constraints.

If business logic says "update only when the document already exists," you need an operation or update condition expressing that requirement, then check the result. Do not treat the presence of an ID on the object as an existence check.

### 7.4. `save` Is Not Automatic Patching

Suppose a document currently has `name`, `sku`, `price`, and other fields. A request supplies only the ID and a new price.

If you build an object missing the remaining fields and pass it into `save`, document state can be replaced or rewritten according to the mapped representation. Do not assume omitted fields are preserved.

When the requirement is updating a few fields, consider field-level updates using the store's API, such as supported criteria and update operations. That design differs from saving full object state.

Clarify explicitly:

- Fields omitted from the request.
- Fields intentionally set to null.
- Fields kept unchanged.
- Version or state conditions that must hold.

### 7.5. Version Changes the "Update if Present, Create if Absent" Expectation

With optimistic locking supported and properly configured, a `save` can require the current version to match the expected version.

If the document no longer exists or the version changed, the operation can report a conflict instead of silently creating a new document.

Error detection also depends on suitable MongoDB write settings. Therefore, do not use a non-versioned `save` experiment to draw conclusions about a versioned domain's behavior.

## 8. Spring Data JDBC: Saving Aggregates by New/Existing State

### 8.1. Not a Stripped-Down JPA

Spring Data JDBC also provides repositories and CRUD, yet does not use a JPA persistence context.

An aggregate read back does not automatically become a managed entity with Hibernate-style dirty checking. Mutating the object in memory must be followed by an explicit save or update operation.

### 8.2. `save` Chooses an Operation by State

Spring Data JDBC uses domain information to identify whether an aggregate is new or existing, and selects the insert or update path accordingly.

ID, version, or supported state mechanisms can influence this decision. Do not assume every `save` first runs a `SELECT` to check existence.

If an aggregate is deemed existing but the row to update does not exist, the store can report an error for an update failing expectations. Do not assume it automatically falls back to insert just because the row was not found.

If business logic needs insert-only, Spring Data JDBC offers specialized APIs such as `insert` on `JdbcAggregateTemplate`. That is a store-specific API, not a required method on `CrudRepository`.

### 8.3. Saving an Aggregate Can Affect Multiple Rows

An aggregate can consist of a root and mapped child components. Saving an aggregate does not necessarily emit just one `INSERT` or `UPDATE` on the root table.

How child elements are synchronized depends on mapping and implementation. An update path may need to delete, recreate, or update related rows according to the module's strategy.

Do not take a flat entity with a few columns as proof that every JDBC aggregate executes a single statement.

## 9. Comparing the Three Execution Paths

| Question | Spring Data JPA | Spring Data MongoDB | Spring Data JDBC |
| --- | --- | --- | --- |
| Primary infrastructure | `EntityManager` and JPA provider | MongoDB mapping/operations and driver | Relational aggregate mapping and JDBC |
| Typical `save` path | Chooses `persist` or `merge` | Chooses `insert`/`save` path by state and mapping | Chooses aggregate `insert`/`update` by state |
| Managed/detached like JPA? | Yes within JPA lifecycle | Does not apply JPA model verbatim | Does not apply JPA model verbatim |
| Does editing object auto-write via JPA dirty checking? | Possible when entity is managed and transaction fits | Do not assume JPA behavior | Do not assume JPA behavior |
| Does having an ID guarantee row/document exists? | No | No | No |
| Is `save` always a patch? | No | No | No |
| Is one call always one physical command? | No | No | No |

The table outlines mechanism boundaries; it does not replace documentation for your specific version and configuration.

Changes around projections, queries, or auditing can use shared Commons abstractions. However, those abstractions do not erase differences in how domain state is written to each store.

## 10. Expressing Create, Update, and Upsert Intent Clearly

### 10.1. Creating New Records

A product creation API should have a clear contract:

- Which fields are required.
- Who allocates the ID.
- Whether SKU duplicates are allowed.
- What error is reported when the identifier or business key already exists.

If JPA uses auto-generated IDs, creating a new entity without an arbitrary client-supplied ID usually fits the creation flow. A unique constraint on SKU must still be designed in the database.

If the store offers a dedicated insert API, you can use it to express create-only intent within the appropriate scope. `CrudRepository` is not required to provide an `insert` method across every store.

Do not declare a `createNew` method in an interface and assume Spring Data automatically understands that whole semantics. Custom methods still need an implementation or supported mechanism.

### 10.2. Updating an Existing Object

With a configured JPA service injected with `ProductRepository`, you can load the domain object first and modify only allowed fields:

```java
import java.math.BigDecimal;
import java.util.NoSuchElementException;

import org.springframework.transaction.annotation.Transactional;

@Transactional
public Product changePrice(Long id, BigDecimal newPrice) {
    if (id == null) {
        throw new IllegalArgumentException(
                "Identifier must not be null"
        );
    }

    if (newPrice == null || newPrice.signum() < 0) {
        throw new IllegalArgumentException(
                "Invalid price"
        );
    }

    Product current = products.findById(id)
            .orElseThrow(
                    () -> new NoSuchElementException(
                            "Product not found"
                    )
            );

    current.changePrice(newPrice);

    return products.save(current);
}
```

This is a method inside a service. It assumes `Product` has a domain method `changePrice` and the repository manages the right entity.

This preserves other fields on the loaded object instead of building an incomplete entity from the request.

In JPA, a managed `current` can be synchronized by dirty checking even without calling `save` explicitly. The `save` call in the example keeps the service's use of the repository contract explicit and uses the returned object.

Transactions must be properly activated via Spring and an appropriate transaction manager. If an outer transaction exists, the final boundary also depends on that transaction.

### 10.3. Reading First Does Not Eliminate Concurrent Updates

Another request can modify or delete the product after the service reads it.

To prevent unwanted overwrites, consider:

- Optimistic locking with a version property.
- Conditional updates.
- Locks or appropriate isolation levels when business logic requires them.
- Handling the case where no matching record remains.

Calling `findById` before `save` clarifies intent and captures current state at read time. It does not by itself create a concurrency guarantee for the entire workflow.

### 10.4. Upsert Must Be Designed Explicitly

If the requirement is truly "insert if absent, update if present," specify:

| Decision | Examples to settle |
| --- | --- |
| Key used to determine existence | Persistence ID or SKU? |
| Fields set only on creation | Created timestamp, creator, default values |
| Fields changed on update | Price, name, status |
| Conflict policy | Overwrite, check version, or reject |
| Execution mechanism | Store's update/upsert API, conditional statement, or transaction |
| Required return value | Post-write object, matched count, or distinguishing created vs. updated |

An `exists` followed by `save` sequence does not automatically become an atomic upsert:

```text
A checks: SKU absent
B checks: SKU absent
A creates SKU
B also tries to create SKU
```

Unique constraints and appropriate write mechanisms determine how conflicts are resolved. Pre-checks can be helpful for messages, but they do not replace store-level guarantees.

## 11. Why Should You Not Hide All Differences Inside One Generic Base?

A rule such as:

```text
null ID     → definitely insert
non-null ID → definitely update
```

ignores assigned IDs, versions, `Persistable`, detached objects, and store-specific mechanics.

If you embed this rule in an application-wide base repository, you can accidentally:

- Pick the wrong creation path for a domain.
- Lose version checking.
- Turn a partial update into full-state replacement.
- Depend on JPA `merge` inside a supposedly store-agnostic contract.
- Promise upsert behavior that the store or mapping does not provide.

A shared base can unify signatures, missing-result handling, or result types. Operations that depend deeply on state and storage technology should have store-specific implementations or dedicated business contracts.

If you name a method `insertOnly` or `updateExisting`, ensure the implementation truly enforces that semantics. Calling `save` inside without adding the required mechanism is not enough to make the method name truthful.

## 12. Auditing, Projections, and Queries Do Not Alter `save` Semantics

### 12.1. Auditing Is Not a Report of Physical Statements

Creation/modification fields can be populated via auditing infrastructure and store callbacks/listeners.

Having `createdAt` or `lastModifiedAt` does not prove a specific `INSERT` or `UPDATE` ran and committed. Check the write path and data synchronization timing.

Nor should you use `version` as a replacement for full change history. Version primarily participates in state and concurrency control under supported mechanisms.

### 12.2. Projections Are Read Contracts

A projection containing only ID and price is not the full state of `Product`. Reconstructing an entity from that projection and calling `save` can drop unread fields.

If the need is changing price, use a fully loaded domain object per design or a field-update API with a clear contract. Do not treat a slim projection as a full entity to write back.

### 12.3. Derived Queries and QBE Do Not Decide the Save Path

`findBySku` or Query by Example expresses attribute-based read criteria. `save` still uses the object's state and metadata according to the store's mechanism.

Finding an object by SKU does not make every other object with the same SKU automatically treated as the same persistence entity. ID and mapping must still be preserved properly.

Similarly, finding nothing via a read query does not prove a subsequent insert cannot conflict with a concurrent request.

## 13. Practice Exercise: Observe Instead of Guessing from Method Names

### 13.1. Pick a Controllable Environment

Prepare `Product` with:

- Identifier matching your store's mapping.
- Unique SKU.
- Name and price.
- Version if the concurrency test requires it.

Seed a product with SKU `KEY-001`, name `Mechanical keyboard`, and price `1.200.000 VND`. Keep the ID and version from actual results rather than assuming the generator always assigns a fixed number.

Enable SQL or command logging appropriate for the store in your test environment. Separate fixture setup operations from the operations you want to observe.

### 13.2. Comparison Scenarios

| Scenario | Question to answer |
| --- | --- |
| New object, ID per generation strategy | Which signal did infrastructure use to detect it as new? |
| Load existing product and change price | Are name and SKU preserved properly? |
| Construct object with existing ID but missing fields | Do nulls overwrite data or trigger constraint errors? |
| Assigned ID where data does not yet exist | Which path does the store pick and what is the outcome? |
| Two state copies with the same version | After the first writes, is the second rejected? |
| Save then roll back | How do database state and object state diverge? |

Scenarios with missing fields and nonexistent IDs should be run on isolated test data. The goal is understanding the contract, not turning an accidental outcome into application write policy.

### 13.3. Observations Specific to JPA

Record:

1. Whether `isNew` chose `persist` or `merge`.
2. Whether the input instance and returned instance share the same reference.
3. Whether the entity is managed in the persistence context.
4. When select, insert, or update statements appear.
5. Where flush and commit happen.
6. At which step version or constraint errors appear.

Do not expect SQL to use a `MERGE` statement merely because Java code calls `EntityManager.merge`.

### 13.4. Observations Specific to MongoDB

Record:

1. Which path ID and version cause the repository to pick.
2. Whether the operation is insert, document save, or conditional update.
3. Which fields are written back.
4. Whether an ID absent from the collection leads to creation or an error under the tested setup.
5. Whether version and write configuration detect conflicts as required.

Compare full-state saving against multi-field updates. Do not treat these two approaches as synonyms.

### 13.5. Observations Specific to JDBC

Record:

1. How the aggregate is detected as new or existing.
2. Which insert or update runs.
3. How many operations the root and child components emit.
4. What happens if an aggregate is treated as existing while the row is missing.
5. Whether merely mutating the object in memory triggers a write without calling save.

Compare with JPA to see the differing roles of a persistence context and explicit aggregate saving.

### 13.6. Optimistic Locking Scenario Must Have Two Independent States

To test conflicts:

```text
Read A: version = v
Read B: version = v

A updates price and writes successfully
    → version in store changes per supported mechanism

B writes with stale version
    → expect conflict detection if configured properly
```

The two reads must produce two independent states, such as from two separate transactions/contexts. Inside the same JPA persistence context, two `findById` calls can return the very same instance and thus fail to simulate two concurrent editors.

After the error, verify state using a valid read at an appropriate boundary. Do not keep using a failed transaction to conclude the final outcome.

## 14. Misconceptions to Correct

| Misconception | More accurate phrasing |
| --- | --- |
| `save` always runs UPDATE | `save` is a persistence contract; write path depends on state and store |
| Non-null ID means record exists | ID is a metadata signal; interpret within state detection |
| JPA `merge` uses SQL MERGE | `merge` is a JPA lifecycle operation; provider decides SQL |
| Calling `save` makes a detached object managed | Use the instance returned by merge/save per execution path |
| Saving an incomplete object keeps old fields | Not by default; needs a patch contract or proper load-and-modify |
| Having an ID means committed | IDs can be allocated before commit and stay in memory after rollback |
| Same `CrudRepository` means every store writes identically | Shared contract does not unify underlying storage mechanics |
| Checking existence eliminates race conditions | Reads and writes still have a modification window without proper enforcement |

## 15. Takeaways When Designing Repositories

Start from business intent: create new, update existing object, partial edit, or upsert. Then determine domain metadata and state, pick the suitable store API, use the returned object, and check transaction boundaries.

Spring Data Commons lets applications use a consistent repository and CRUD vocabulary. That consistency lives at the contract level; insert, update, merge, document replacement, dirty checking, and aggregate persistence still must be understood in terms of the executing technology.
