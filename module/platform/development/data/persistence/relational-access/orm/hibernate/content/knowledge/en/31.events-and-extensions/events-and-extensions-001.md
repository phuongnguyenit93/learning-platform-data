# Jakarta Persistence Lifecycle Callbacks and Invocation Timing

In Hibernate ORM, an entity is not merely a Java object mapped to a table. It goes through multiple **lifecycle events**: being brought into the persistence context, being read from the database, being modified, being removed, and sometimes being synchronized again via `refresh()`. Jakarta Persistence defines a set of **lifecycle callbacks** so an application can perform certain operations right at these moments.

For example, before an INSERT, an entity can populate `createdAt`; before an UPDATE, populate `updatedAt`; after an entity is loaded, compute a `@Transient` field for display purposes.

The standard annotations:

- `@PrePersist` and `@PostPersist`.
- `@PreUpdate` and `@PostUpdate`.
- `@PreRemove` and `@PostRemove`.
- `@PostLoad`.

The difficult part is not remembering the annotation names, but understanding **when they are invoked relative to `persist()`, `merge()`, `remove()`, `flush()`, the actual SQL, and `commit()`**. A callback may run before the SQL statement is sent, after an INSERT but **before the transaction commits**, or when Hibernate has just materialized an entity from the L2 cache without issuing a new SELECT.

This lesson analyzes the exact role of each callback, how to declare them in entities and entity listeners, invocation order in an inheritance hierarchy, the effects of lazy loading, cascading, and dirty checking, and how to avoid dangerous side effects.

## 1. Callbacks in the Entity Lifecycle Picture

Hibernate manages entities through a `Session` or `EntityManager`. An entity can be in the following general states:

| State | Meaning | Example |
|---|---|---|
| New/transient | Java object not yet managed | `new Customer(...)` |
| Managed/persistent | Resides in the persistence context | `em.persist(customer)` or `em.find(...)` |
| Detached | No longer managed by the persistence context | After `em.detach`, `em.clear`, or closing the Session |
| Removed | Managed entity marked for deletion | `em.remove(customer)` |

Callbacks are not annotations for individual states, but are attached to specific **operations/lifecycle events**:

```text
                 new Java object
                       |
                 persist/cascade
                       v
                 @PrePersist
                       |
               SQL INSERT at flush
                       v
                 @PostPersist
                       |
                    managed
                       |
       +---------------+----------------+
       |               |                |
  load/refresh      modify state     remove/cascade
       |               |                |
   @PostLoad       dirty checking    @PreRemove
                       |                |
                  @PreUpdate       SQL DELETE
                       |                |
                   SQL UPDATE       @PostRemove
                       |
                  @PostUpdate
```

The diagram shows the typical flow, which does not mean every callback executes on the exact Java line calling the operation. For example, `@PreUpdate` usually only runs when flush detects that the entity needs an UPDATE; `@PostPersist` may run at flush or earlier if ID generation forces an early INSERT.

## 2. Overview Table of the Seven Lifecycle Callbacks

| Annotation | Event | Timing to Remember | Use Case |
|---|---|---|---|
| `@PrePersist` | Persisting a new entity, including via cascade | Before INSERT; not necessarily at flush | Populate `createdAt`, normalize scalar fields |
| `@PostPersist` | Entity INSERT completed according to the provider | After INSERT; ID assigned; not necessarily committed | Read generated ID, handle internal state |
| `@PreUpdate` | Managed entity is updated | Before SQL UPDATE, typically during flush | Populate `updatedAt`, check certain scalar invariants |
| `@PostUpdate` | Entity UPDATE completed | After UPDATE, before commit is guaranteed | Record operation within transaction, compute temporary state |
| `@PreRemove` | Entity requested for deletion | Before DELETE; possibly right upon `remove` | Check simple deletion conditions |
| `@PostRemove` | Entity DELETE completed | After DELETE; transaction can still roll back | Clean up internal state, do not emit external events immediately |
| `@PostLoad` | Entity loaded into context or refreshed | After load/refresh; not on every `find` | Compute `@Transient`, populate derived in-memory state |

An application does not necessarily use all seven callbacks. Only declare the events genuinely needed to avoid mixing too much implicit logic into the persistence layer.

## 3. Two Ways to Declare Callbacks

There are two common Jakarta Persistence forms:

**Option 1 — callback method inside the entity itself:**

```java
@Entity
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    private Instant createdAt;

    @PrePersist
    void assignCreatedAt() {
        if (createdAt == null) {
            createdAt = Instant.now();
        }
    }
}
```

**Option 2 — callback in a separate entity listener:**

```java
@Entity
@EntityListeners(PurchaseOrderListener.class)
public class PurchaseOrder {
    @Id
    private Long id;
}
```

```java
public class PurchaseOrderListener {

    @PostLoad
    public void afterLoad(PurchaseOrder order) {
        // Processing related only to the newly loaded entity.
    }
}
```

The first option places logic very close to the data. The second option separates a shared concern out of the entity, which is convenient when multiple entities share the same audit/normalization pattern.

**Do not confuse Jakarta Persistence `@EntityListeners` with Spring application events or Hibernate native event listeners.** They have distinct lifecycles and contracts.

## 4. Method Signature Rules

A callback method in an entity typically has the form **`void method()`, taking no parameters**:

```java
@PrePersist
private void beforePersist() {
    // ...
}
```

A callback method in an entity listener takes **one entity parameter** or a compatible type such as `Object`:

```java
public class AuditListener {

    @PrePersist
    public void beforePersist(Object entity) {
        // Can apply to multiple entity types.
    }
}
```

Basic rules:

- Return type is `void`.
- Entity callbacks take **no** parameters.
- Listener callbacks take **one** parameter representing the entity being processed.
- For portable usage, use an **instance method**, non-static, non-final.
- Visibility can be public, protected, package-private, or private for entity callbacks according to the appropriate JPA contract.
- A class must not declare **two methods for the same lifecycle event**; JPA allows at most one callback method per event in the same class.
- Entity listeners must be declared so the provider can instantiate/manage them, including via CDI in environments that support it.

Examples of **invalid signatures**:

```java
@PrePersist
public boolean verifyBeforeInsert() { // Not void.
    return true;
}

@PreUpdate
public void touch(EntityManager em) { // Entity callback takes no parameters.
    // ...
}
```

Callback metadata errors may surface when Hibernate bootstraps, without waiting until an INSERT is executed.

## 5. Complete Entity Example with Timestamps

A simple auditing problem:

```java
import jakarta.persistence.*;
import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Version
    private long version;

    protected PurchaseOrder() {}

    public PurchaseOrder() {
        this.status = OrderStatus.NEW;
    }

    @PrePersist
    private void onCreate() {
        Instant now = Instant.now();
        if (createdAt == null) {
            createdAt = now;
        }
        updatedAt = now;
    }

    @PreUpdate
    private void onUpdate() {
        updatedAt = Instant.now();
    }

    public void confirm() {
        if (status != OrderStatus.NEW) {
            throw new IllegalStateException("Order not NEW");
        }
        status = OrderStatus.CONFIRMED;
    }

    public Long getId() { return id; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }
    public OrderStatus getStatus() { return status; }
}

enum OrderStatus {
    NEW, CONFIRMED, CANCELLED
}
```

This is a complete example illustrating the callback auditing idea, though it still depends on the database sequence generator, schema DDL, and system time requirements. In production projects, you may need a testable `Clock`, database-sourced timestamps, a timezone policy, or optimistic locking.

### Key Takeaways

- `@PrePersist` prepares both timestamps **before INSERT**.
- `@PreUpdate` only assigns `updatedAt` when the entity enters the UPDATE flow; it does not run every time a getter is called.
- `@Version` is managed by the provider for versioning and should not be updated manually in a callback.
- `updatable=false` prevents Hibernate from including `createdAt` in regular UPDATEs, not a Java-level immutability guarantee.

## 6. `@PrePersist`: Before INSERT

When the application calls:

```java
PurchaseOrder order = new PurchaseOrder();
entityManager.persist(order);
```

`@PrePersist` is invoked as part of the persist lifecycle, including when the persist operation is cascaded from another entity. It occurs **before INSERT**; in many implementations, close to when `persist()` is called.

Suitable tasks:

- Populating the created timestamp.
- Populating scalar defaults if not already set.
- Normalizing strings, such as trimming non-relationship fields.
- Checking simple invariants verifiable from the entity itself.
- Generating a business code independent of the database ID if there is a clear contract.

Example:

```java
@PrePersist
void normalizeBeforeInsert() {
    if (code != null) {
        code = code.trim().toUpperCase(Locale.ROOT);
    }
    if (createdAt == null) {
        createdAt = Instant.now();
    }
}
```

### Do Not Rely on Generated IDs in `@PrePersist`

Some generation strategies assign the ID before INSERT; some require the database to execute the INSERT before an ID exists. Therefore, a **generated identifier is not guaranteed to be available in `@PrePersist`** under the portability contract.

Do not write:

```java
@PrePersist
void buildExternalReference() {
    reference = "ORDER-" + id; // ID may still be null.
}
```

If the reference requires a database-generated ID, resolve it after INSERT, or change the business ID generation design from the start.

## 7. `@PostPersist`: After INSERT, Not After Commit

`@PostPersist` is invoked after the INSERT operation completes according to the provider lifecycle. This is the point where the generated primary key already has a value under the JPA contract.

Example:

```java
@PostPersist
void afterInsert() {
    // getId() can now provide the generated identifier.
    Long generatedId = id;
}
```

However, the transaction can still roll back:

```text
BEGIN
persist(order)
  -> @PrePersist
flush
  -> SQL INSERT
  -> @PostPersist
... other business logic fails ...
ROLLBACK
```

`@PostPersist` does **not** mean "the record has committed successfully and definitely exists for every other transaction."

### IDENTITY Can Cause POST to Occur Early

With:

```java
@GeneratedValue(strategy = GenerationType.IDENTITY)
```

the database generates the ID upon INSERT. Hibernate may need to execute the INSERT earlier rather than waiting for a final flush, because it needs the ID to manage the entity. In that case, `@PostPersist` may run right along the `persist()` path or at another point depending on the provider/flush context.

With sequence-based generation, the identifier can typically be allocated before INSERT and the INSERT can wait for flush. Do not hardcode logic based on the exact timing between `persist()` and `@PostPersist`.

## 8. `@PreUpdate`: Before UPDATE, Typically Triggered at Flush

A managed entity is modified:

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, id);

order.confirm();
```

Hibernate does not necessarily issue SQL when `confirm()` runs. At flush, dirty checking compares state and decides whether an UPDATE is needed.

```text
find -> @PostLoad
order.confirm()
  -> changes Java state only
flush / auto-flush / commit
  -> dirty checking
  -> @PreUpdate
  -> SQL UPDATE
  -> @PostUpdate
```

Example:

```java
@PreUpdate
void assignUpdatedAt() {
    updatedAt = Instant.now();
}
```

The callback is suitable for scalar audit state. However, you should not place critical logic that must run **every time an application method is called** inside `@PreUpdate`, because it depends on whether a database UPDATE occurs.

### `@PreUpdate` Is Not Triggered Just Because a Getter Is Called

```java
PurchaseOrder order = em.find(PurchaseOrder.class, id);
String label = order.toString();
em.flush();
```

If no persistent state changed, Hibernate normally does not need an UPDATE, and therefore does not need `@PreUpdate`.

## 9. `@PostUpdate`: After UPDATE, Still Not Guaranteed Committed

```java
@PostUpdate
void afterUpdate() {
    // Do not use as proof that the transaction committed.
}
```

After `@PostUpdate`:

- Another transaction may not see the new data yet, depending on isolation.
- The current transaction may fail on a subsequent SQL operation.
- The application may explicitly roll back.
- A network call already sent in the callback is not rolled back with the database.

Therefore, `@PostUpdate` is suitable for **internal** lifecycle-related processing, not for sending emails, publishing Kafka messages, or calling payment APIs on the assumption that the update has committed.

If post-commit notification is needed, design a transactional outbox or transaction synchronization in the service layer.

## 10. When Do `@PreUpdate` and `@PostUpdate` Not Run?

Several confusing situations:

1. The entity is loaded but not modified.
2. Assigning the same value back so dirty checking determines no change occurred.
3. Only modifying a join table/collection without a corresponding entity-table UPDATE; exact behavior depends on mapping and versioning.
4. Calling a bulk JPQL/HQL UPDATE instead of entity-level dirty checking.
5. Writing directly via JDBC/native SQL.
6. The object is detached, so setters only mutate a Java object outside the persistence context.
7. The entity is marked immutable and the provider does not perform a normal UPDATE.

Do not use `@PreUpdate` as a meter for "any business logic touching the entity." It reflects the **database update lifecycle**, not individual Java mutations.

### New Entity Modified in the Same Transaction

```java
PurchaseOrder order = new PurchaseOrder();
em.persist(order);
order.confirm();
em.flush();
```

An implementation may perform a single INSERT containing the final state, or other SQL operations depending on timing. Jakarta Persistence allows non-fully-portable aspects when combining persist and update in one transaction; **do not rely on `@PreUpdate` definitely running** in this case. Design `@PrePersist` to prepare the state needed for INSERT.

## 11. `@PreRemove`: When Deleting an Entity via Lifecycle

```java
PurchaseOrder order = em.find(PurchaseOrder.class, id);
em.remove(order);
```

`@PreRemove` is invoked before the entity is deleted in the persistence lifecycle, possibly near when `remove` is requested. The SQL DELETE is typically executed at flush.

Example:

```java
@PreRemove
void beforeRemove() {
    if (status == OrderStatus.CONFIRMED) {
        throw new IllegalStateException(
            "Cannot remove confirmed order"
        );
    }
}
```

This is a self-contained validation on the entity, but it does not replace concurrency checks or DB constraints. In systems with multiple write paths, a bulk DELETE or native SQL can bypass this method entirely.

### With Cascade Remove

If `CascadeType.REMOVE` or `CascadeType.ALL` is configured, JPA may invoke the remove lifecycle on related entities via cascade and their corresponding callbacks will run.

**Do not rely on a rigid global ordering** among callbacks of multiple entities in a graph. The provider is permitted to reorder SQL actions to satisfy foreign keys/batching. If business logic requires a strict event order, orchestration belongs in the service, not scattered as implicit dependencies across parent/child callbacks.

## 12. `@PostRemove`: After DELETE, Not Transaction Completion

```java
@PostRemove
void afterRemove() {
    // Java callback after the delete event completes.
}
```

However, the transaction can still roll back:

```text
BEGIN
find(order) -> @PostLoad
remove(order) -> @PreRemove
flush -> DELETE -> @PostRemove
another operation fails
ROLLBACK
```

After rollback, the database row may still exist even though `@PostRemove` ran. Thus, do not use `@PostRemove` for irreversible actions like deleting actual storage files, calling a billing API, or announcing "permanently deleted."

### Soft Delete Is Another Case

If Hibernate uses `@SoftDelete` or custom SQL delete mapping like `@SQLDelete`, a `remove()` call may result in a SQL UPDATE/flag instead of a physical DELETE. The callback lifecycle still depends on the entity remove operation/provider behavior, but "PostRemove" in that case does not mean the row was removed from the table.

Read the actual mapping and verify via SQL capture.

## 13. `@PostLoad`: After Load or Refresh

`@PostLoad` is invoked after the entity is loaded by Hibernate/JPA into the persistence context or after `refresh()`. An application can use it to compute nonpersistent state:

```java
@Entity
public class Product {

    @Id
    private Long id;

    private String name;

    private BigDecimal price;

    @Transient
    private String displayLabel;

    @PostLoad
    void prepareViewState() {
        displayLabel = name + " — " + price;
    }

    public String getDisplayLabel() {
        return displayLabel;
    }
}
```

This is a runnable example, but the derived `displayLabel` data will **not automatically update** if `name`/`price` is modified after loading, unless a domain method recalculates it.

If a value is easy to compute and depends on mutable state, a pure Java computed getter is usually simpler:

```java
public String getDisplayLabel() {
    return name + " — " + price;
}
```

### `@PostLoad` Does Not Run on Every `find()`

Within a single persistence context:

```java
Product first = em.find(Product.class, 7L);
Product second = em.find(Product.class, 7L);
```

`second` is typically the same managed object from the L1 identity map. There is no new load just because `find` is called a second time, so do not assume `@PostLoad` is invoked again.

### `@PostLoad` Can Run Even Without Issuing a SQL SELECT

If entity state is fetched from the L2 cache and materialized into a new persistence context, the provider still creates a new entity in the context and may trigger the load lifecycle. Hence `@PostLoad` is not a counter for SQL SELECTs.

## 14. `refresh()` and `@PostLoad`

`EntityManager.refresh(entity)` asks the provider to reload persistent state from the database for a managed entity under the appropriate contract.

```java
Product product = em.find(Product.class, id);
// Another transaction may have updated the data.

em.refresh(product);
// @PostLoad may be invoked again when refresh completes.
```

Keep in mind:

- `refresh` may overwrite unflushed changes on the entity.
- Refresh may cascade according to the mapping.
- Refresh must still adhere to the provider's transaction/locking requirements.
- `@PostLoad` does not mean all lazy associations have been initialized.

Do not call `refresh` inside `@PostLoad` of the entity itself: it risks recursion and does not belong to a safe callback model.

## 15. Lazy Loading and `@PostLoad` Timing

With a lazy association:

```java
@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @PostLoad
    void afterLoad() {
        // Do not deeply access customer.getOrders() here.
    }
}
```

When Hibernate loads `PurchaseOrder`, `customer` may still be an uninitialized proxy. `@PostLoad` only guarantees that the entity being loaded has gone through the load lifecycle; it **does not promise that the entire object graph is ready**.

If a callback accesses lazy collections, the consequences can include:

- Issuing extra SELECTs while the entity is being hydrated.
- N+1 queries when a query returns multiple parent entities.
- Unpredictable fetch plans.
- Association loops or accessing unready state.

Keep `@PostLoad` short, compute transient values only from already available scalar data, and avoid accessing repositories or other entities.

### Uninitialized Proxy

A `getReference` call may create a proxy with an ID without loading state:

```java
Customer customer = em.getReference(Customer.class, id);
```

Merely obtaining a proxy does not necessarily trigger `@PostLoad`. When the proxy is initialized and actual entity state is loaded, the load callback may be invoked.

## 16. Cascade `PERSIST` and Callbacks Across Multiple Entities

Example:

```java
@Entity
public class Invoice {

    @Id
    @GeneratedValue
    private Long id;

    @OneToMany(
        mappedBy = "invoice",
        cascade = CascadeType.PERSIST
    )
    private List<InvoiceLine> lines = new ArrayList<>();

    @PrePersist
    void prepareInvoice() {
        // Set Invoice's own scalar fields.
    }
}
```

When `em.persist(invoice)` is called, new `lines` entities are cascade-persisted and can receive their own `@PrePersist`.

However, you should not rely on:

```text
@PrePersist Invoice
-> @PrePersist all InvoiceLine in list order
-> @PostPersist Invoice
-> @PostPersist all InvoiceLine
```

as an absolute order guaranteed across all providers. The SQL action queue may reorder statements to satisfy constraints, dependency graphs, or JDBC batching; event ordering among related entities also has provider-specific details.

If business logic requires assigning line numbers in order, do it **before persist** in an aggregate factory/service, without depending on callback event order.

## 17. `merge()`: Callbacks Run on the Managed Copy, Not the Detached Object

A common mistake:

```java
PurchaseOrder detached = ...; // Detached object.
detached.confirm();

PurchaseOrder managed = em.merge(detached);
```

`merge()` does not mean the detached instance has become the managed object. JPA normally copies state into a managed instance and returns that **managed instance**. Therefore:

- Do not assume callbacks run on the original detached object.
- For an existing entity, the provider may load the managed copy first (`@PostLoad` if actually loaded).
- If the copied state results in an entity UPDATE, `@PreUpdate`/`@PostUpdate` may run at flush.
- If merge creates a new transient entity, the persist lifecycle/callbacks may apply.
- Timing details of merge + persist/update in the same transaction may vary.

Correct code pattern:

```java
PurchaseOrder managed = em.merge(detached);

// Continue operating on managed, not detached.
managed.confirm();
em.flush();
```

Do not use `@PreUpdate` to distinguish "update via merge" from "update via dirty checking": the same entity update lifecycle can lead to the callbacks.

## 18. `detach()`, `clear()`, and Closing Session Have No Corresponding Callbacks

Jakarta Persistence does not define:

- `@PreDetach`.
- `@PostDetach`.
- `@PreMerge`.
- `@PostMerge`.
- `@PreFlush`.
- `@PostFlush`.
- `@PostCommit`.

If you call:

```java
em.detach(order);
em.clear();
em.close();
```

none of the seven standard callbacks above are invoked simply because the object became detached.

Hibernate has other native event/interceptor APIs that can observe deeper points; however, those are extensions, not Jakarta Persistence lifecycle callbacks.

## 19. `flush()` Is an Important Boundary, Not Commit

Hibernate has an action queue and dirty checking. On flush, pending operations are synchronized with the database:

```java
em.persist(order);

order.confirm();

em.flush();
```

Flush can trigger SQL and related callbacks before the transaction ends.

Moments that cause a flush:

- Explicit `em.flush()`.
- `commit()` when pending changes need synchronization.
- Certain JPQL/HQL queries before execution depending on flush mode.
- Certain native queries or APIs based on provider-specific synchronization.
- Operations requiring an early INSERT to obtain a generated ID.

### FlushModeType.AUTO and COMMIT

`FlushModeType.AUTO` allows the provider to ensure necessary updates are reflected in query execution under the contract; this often causes auto-flush before relevant queries.

`FlushModeType.COMMIT` generally defers flush closer to commit, though the visibility of pending changes to certain queries may not be guaranteed in the way the application expects.

**Do not code logic assuming "callback X must run after query line Y" unless you have clearly designed the transaction/flush boundary and tested the actual provider.**

## 20. Callback Timing by Operation

| Java Operation | Potentially Related Callbacks | What Must Not Be Inferred |
|---|---|---|
| `new Entity()` | No automatic JPA callback | Constructor does not run `@PrePersist` |
| `persist(newEntity)` | `@PrePersist`; `@PostPersist` after INSERT | `@PostPersist` does not always run when `persist` returns |
| `find(id)` with L1 miss | `@PostLoad` if entity is actually loaded | Not every `find` issues a SELECT |
| `find(id)` with L1 hit | Typically no new load callback | Do not use callback as a getter counter |
| `getReference(id)` | Not necessarily immediate `@PostLoad` | Proxy may not be initialized |
| Setter on managed entity | No update callback yet | Setter does not auto-flush |
| `flush()` when dirty | `@PreUpdate`/`@PostUpdate` | Not every managed entity issues an UPDATE |
| `remove(managed)` | `@PreRemove`; `@PostRemove` after SQL | `@PostRemove` is not after commit |
| `refresh(managed)` | `@PostLoad` | Does not automatically eager-load all associations |
| `merge(detached)` | Depends on insert/update/load of managed copy | Detached source does not become managed |
| `clear()/detach()` | No standard detach callback | Does not automatically flush pending state |

## 21. Do Not Assume a Callback Is Invoked Only Once Per Business Request

If in the same request you:

1. Load an entity.
2. Refresh the entity.
3. Update and flush.
4. Update again and flush.
5. Retry the transaction due to optimistic locking.

then `@PostLoad`, `@PreUpdate`, or other callbacks can occur multiple times across the overall business flow.

```text
Business request "Confirm Order"
   |
   +-- Transaction attempt 1
   |       @PostLoad
   |       @PreUpdate
   |       ... transaction conflict -> rollback
   |
   +-- Transaction attempt 2
           @PostLoad
           @PreUpdate
           @PostUpdate
           commit
```

Therefore, callbacks are not the right place for side effects that must happen **exactly once**, such as sending an SMS, transferring money, or issuing an invoice.

If retry/idempotency matters, use a business operation ID and database constraints/outbox.

## 22. Entity Listeners with `@EntityListeners`

Example extracting audit logic:

```java
public interface Auditable {

    Instant getCreatedAt();
    void setCreatedAt(Instant time);

    Instant getUpdatedAt();
    void setUpdatedAt(Instant time);
}
```

```java
public class TimestampListener {

    @PrePersist
    public void onCreate(Auditable entity) {
        Instant now = Instant.now();

        if (entity.getCreatedAt() == null) {
            entity.setCreatedAt(now);
        }
        entity.setUpdatedAt(now);
    }

    @PreUpdate
    public void onUpdate(Auditable entity) {
        entity.setUpdatedAt(Instant.now());
    }
}
```

```java
@Entity
@EntityListeners(TimestampListener.class)
public class Customer implements Auditable {

    @Id
    private Long id;

    private Instant createdAt;
    private Instant updatedAt;

    protected Customer() {}

    // Getters/setters implementing the Auditable interface.
}
```

The listener receives the entity as a parameter, so it can apply to multiple entity classes with a clear interface contract.

Make sure the method parameter type is compatible with the entity class according to the JPA contract/provider. If a listener is shared across multiple types without a common interface, an `Object` parameter is an option followed by an explicit type check.

## 23. Do Not Confuse Listeners with Automatic Dependency Injection

A plain entity listener is not automatically a Spring bean just because of `@EntityListeners`.

In Jakarta EE with proper CDI integration, the JPA provider has mechanisms to manage/inject dependencies into listeners. In a Spring application, injection support into entity listeners depends on Spring/Hibernate integration and how listeners are instantiated.

Error-prone example:

```java
public class OrderListener {

    @Autowired
    private NotificationService notificationService;

    @PostPersist
    public void onCreated(PurchaseOrder order) {
        notificationService.send(order.getId());
    }
}
```

There are at least two issues:

1. `notificationService` may be null if the listener is not injected by Spring under the current configuration.
2. Even if injected, `@PostPersist` does not guarantee the transaction has committed; sending a notification here creates a non-rollbackable side effect.

If notifications are needed, place orchestration in an application service or transactional outbox. Use DI in a listener only for short operations consistent with the lifecycle contract and officially supported by the provider.

## 24. Listener and Callback Invocation Order in an Entity Hierarchy

Example:

```java
@MappedSuperclass
@EntityListeners(BaseAuditListener.class)
public abstract class BaseEntity {

    @PrePersist
    void baseBeforeInsert() {
        // ...
    }
}

@Entity
@EntityListeners(OrderAuditListener.class)
public class PurchaseOrder extends BaseEntity {

    @PrePersist
    void orderBeforeInsert() {
        // ...
    }
}
```

Callbacks can come from:

- **Default listeners** declared in ORM XML metadata.
- Entity listeners declared on mapped superclasses/entity superclasses.
- Entity listeners declared on the concrete entity.
- Callback methods located in the mapped superclass/entity hierarchy.

Jakarta Persistence defines invocation rules based on inheritance and declarations; typically default listeners are called first, superclass listeners before subclass listeners, and callback methods in the class hierarchy after entity listeners, from superclass down to subclass.

### Order Within `@EntityListeners`

```java
@EntityListeners({
    FirstListener.class,
    SecondListener.class
})
```

In a listener list applying to the same event, declaration order is part of the ordering semantics.

### A Note on XML Mapping

ORM XML can declare default listeners, override/exclude certain metadata, or alter ordering compared to annotations. If a project uses `orm.xml`, you cannot infer the entire order solely from annotations.

### Do Not Build Business Correctness on Ordering Between Entities

Even though ordering **within a single entity hierarchy** has a contract, the order of callbacks between `Order`, `OrderLine`, `Customer`, and cascading associations should not be used to synchronize workflows outside the persistence layer.

## 25. `@ExcludeDefaultListeners` and `@ExcludeSuperclassListeners`

When an entity does not want to inherit listeners, Jakarta Persistence provides annotations:

```java
@Entity
@ExcludeDefaultListeners
@ExcludeSuperclassListeners
public class SpecialReportEntity extends BaseEntity {

    @Id
    private Long id;
}
```

- `@ExcludeDefaultListeners` excludes default listeners declared in persistence unit metadata.
- `@ExcludeSuperclassListeners` excludes listener classes inherited from superclasses according to JPA rules.

In particular, distinguish **listener classes** from **callback methods located directly in a mapped superclass/entity class**. Do not assume `@ExcludeSuperclassListeners` removes every inherited callback method. For callback methods overridden in Java, separate rules also apply.

When exact hierarchy behavior must be controlled, write tests for the specific entity rather than guessing from annotation names.

## 26. Method Overriding in Superclass Callbacks

Example:

```java
@MappedSuperclass
public abstract class BaseEntity {

    @PrePersist
    void initializeDefaults() {
        // Base logic.
    }
}

@Entity
public class Customer extends BaseEntity {

    @Override
    void initializeDefaults() {
        // Overrides superclass method.
    }
}
```

A callback method in a superclass can be overridden by a method with the same signature in a subclass; under Java/JPA rules, an overridden superclass callback is not always invoked as an independent callback. If the subclass method has no annotation, you still need to understand JPA rules and provider treatment rather than relying on an imagined invocation chain.

If both pieces of logic need to execute, the clear approach is to avoid ambiguous overrides or intentionally call `super.initializeDefaults()` from an appropriate implementation, combined with annotations per specification.

**A single class can only have one callback method per lifecycle event.** However, a superclass and subclass may each declare callbacks per the contract; use clear method names to avoid unintended overrides.

## 27. Can a Callback Method Be Private?

Inside an entity:

```java
@PrePersist
private void beforePersist() {
    createdAt = Instant.now();
}
```

JPA permits callback methods with various visibilities per the spec; Hibernate can use reflection/bytecode to invoke private methods when appropriate. There is no need to make the method a public domain API just so the lifecycle provider can call it.

However:

- Private methods are not overridden by Java subclasses; inheritance callback behavior differs from protected/package-private.
- Java modules (JPMS) may require `opens` on the package for the persistence provider.
- Build-time enhancement, runtime proxies, and reflection access must be configured appropriately.
- If an entity listener is managed by DI, constructor/visibility requirements must match provider integration.

Avoid static/final callback methods if portability is desired.

## 28. Limits on Logic Allowed Inside a Callback

Jakarta Persistence directs lifecycle callbacks toward logic involving **the entity's own state**. An important portability rule: callbacks should not invoke `EntityManager` or `Query` operations, access other entity instances, or modify relationships within the same persistence context; callbacks may modify **non-relationship state** of the entity itself.

### Good: Normalizing Scalar State

```java
@PrePersist
void normalize() {
    if (email != null) {
        email = email.trim().toLowerCase(Locale.ROOT);
    }
}
```

### Risky: Querying a Repository Inside a Callback

```java
@PrePersist
void calculateFromDatabase() {
    long next = entityManager.createQuery(
        "select count(o) from PurchaseOrder o",
        Long.class
    ).getSingleResult();

    sequenceNo = next + 1;
}
```

Issues:

- Non-portable under callback restrictions.
- Can cause reentrant flush/query and unpredictable errors.
- `count+1` is unsafe under concurrency.
- The listener may run before the transaction boundary the code expects.
- N+1 queries when persisting multiple entities.

Use a database sequence/unique constraint or a service-level operation with an explicit transaction.

## 29. Callbacks Are Not the Place to Mutate the Association Graph

A callback like the following looks convenient but easily breaks persistence action order:

```java
@PrePersist
void attachToCurrentUser() {
    currentUser.getOrders().add(this);
    this.user = currentUser;
}
```

If `currentUser` is another managed entity, the callback is modifying another entity's relationship and collection while the provider is processing the lifecycle. These side effects can be non-portable, cause cascade recursion, or generate unwanted SQL.

Better:

```java
PurchaseOrder order = new PurchaseOrder();
User user = em.find(User.class, userId);

user.addOrder(order);   // Maintain both sides in domain method.
em.persist(order);
```

Keep relationship management in domain/service code before the operation, rather than sneaking it into a callback.

## 30. Callback Exceptions and Transaction Rollback

If a callback throws a runtime exception:

```java
@PrePersist
void validateState() {
    if (totalAmount == null
            || totalAmount.signum() < 0) {
        throw new IllegalStateException(
            "totalAmount must be nonnegative"
        );
    }
}
```

The JPA operation may fail. When a callback exception occurs in an active transaction, the transaction normally must roll back / be marked rollback-only per JPA semantics. Do not catch the exception in the service and try to keep committing if the persistence context state has been affected.

### Exceptions Are Not the Only Validation Mechanism

Use:

- Bean Validation for constraints like `@NotNull`, `@Size`, `@Positive`.
- Domain methods/constructors to protect invariants when Java code creates or modifies an entity.
- DB NOT NULL/UNIQUE/CHECK/FK constraints to protect data in the database.
- Callbacks for simple defaults/normalization.

If there are bulk SQL, native JDBC, or external writers, callbacks will not protect those write paths. Important invariants must be protected at the appropriate layers, typically including database constraints.

## 31. Callbacks and Bean Validation Are Not the Same Mechanism

Example:

```java
@Entity
public class Customer {

    @Id
    private Long id;

    @NotBlank
    private String email;

    @PrePersist
    void normalizeEmail() {
        email = email == null
            ? null
            : email.trim().toLowerCase(Locale.ROOT);
    }
}
```

Bean Validation can be integrated with JPA lifecycle events to validate entities on persist/update/remove according to configuration, but validation callbacks/listeners are a different mechanism from custom `@PrePersist`/`@PreUpdate` methods.

The relative order between custom callbacks and validation listeners can be influenced by provider/config; do not rely on an unconfigured ordering. Also, only DB constraints protect writes outside JPA.

If direct error messages are needed at the API boundary, validate the DTO/request before persistence operations begin.

## 32. Callbacks and Database Triggers

These are two hooks at different layers:

| Aspect | JPA Callback | Database Trigger |
|---|---|---|
| Where does it run? | JVM/provider lifecycle | Database engine |
| Sees native SQL writers? | No | Yes, if SQL touches that table/event |
| Accesses managed entity fields? | Yes, on the entity instance | No, operates on row/SQL values |
| Configuration | Java annotations/XML | Database migration/DDL |
| Hibernate dependency? | JPA-portable at contract level | DBMS-specific syntax |
| Timing | Before/after ORM event, possibly around flush | Before/after DML per DBMS semantics |
| Has DB transaction? | Tied to ORM transaction if active | Usually part of the SQL transaction, barring special mechanisms |

If both `@PreUpdate` setting `updatedAt` and a DB trigger setting the same column exist, the value Hibernate holds in the persistence context may differ from the DB value after the trigger.

A design must pick the **authoritative source** for a column:

- Java callback populates the timestamp, DB does not alter it on its own.
- DB trigger/defaults populate it, Hibernate mapping knows to read back generated values when appropriate.
- Hibernate-specific `@CreationTimestamp`/`@UpdateTimestamp` per version contract.

Do not let three mechanisms compete for a value without testing.

## 33. `@CreationTimestamp` and `@UpdateTimestamp` Differ from JPA Callbacks

Hibernate has its own annotations:

```java
@CreationTimestamp
private Instant createdAt;

@UpdateTimestamp
private Instant updatedAt;
```

They can be more convenient than writing manual timestamp callbacks, but they are Hibernate-specific and version-dependent regarding the time source/generated value strategy.

`@PrePersist`/`@PreUpdate` are Jakarta Persistence callbacks, which are more portable across JPA providers; in return, the application decides `Clock`, timezone, and default logic itself.

Some projects use Spring Data JPA auditing such as `@CreatedDate`/`@LastModifiedDate`. That is yet another abstraction, typically based on listener/framework infrastructure.

**Do not lump all the annotations above into a single mechanism.** Check who writes the value, at what time, and whether Hibernate synchronizes state after a SQL trigger.

## 34. Timestamps and Clock: Testability

`Instant.now()` inside a callback is simple, but unit tests struggle to assert exact expected values and cannot easily simulate clock drift.

If a testable time source is needed, you can:

- Design the domain service to pass `Instant` when creating/updating an aggregate.
- Use a listener with an injectable `Clock` if JPA/CDI/Spring integration officially supports it.
- Use a DB-generated timestamp and read it back via mapped generation semantics.

A clearer domain-service-oriented example:

```java
Instant now = clock.instant();

PurchaseOrder order =
    PurchaseOrder.create(customerId, now);

em.persist(order);
```

This can eliminate the need for `@PrePersist` to generate timestamps when the business model actively manages time. Callbacks are useful when a unified policy is needed across multiple ORM write paths, though not always the only option.

## 35. Is `@PostPersist` Suitable for Emitting an "OrderCreated" Event?

No, if you need a guarantee that the event is published only after commit.

Wrong regarding atomicity:

```java
@PostPersist
void publishOrderCreated() {
    kafkaProducer.send(
        "orders.created",
        id.toString()
    );
}
```

Reasons:

- `@PostPersist` can run before commit.
- The transaction may subsequently roll back while the message was already sent.
- Retries can send duplicate messages.
- Network calls can slow down or fail the transaction.
- The callback may run during Hibernate flush, unsuitable for creating reentrant side effects.

### Transactional Outbox

A more reliable approach:

```text
Application service transaction
   |
   +-- persist Order
   |
   +-- persist OutboxEvent
   |
   +-- COMMIT both
            |
            v
Outbox dispatcher reads committed events
            |
            v
Send message, retry/idempotency
```

The outbox event should be created by the application/domain service in the same transaction, not by persisting another entity inside a JPA lifecycle callback. The dispatcher runs after commit, handling duplicates and failures.

If only simple post-commit handling within the same process is needed, Spring transaction synchronization or `@TransactionalEventListener(phase = AFTER_COMMIT)` can be useful, though it does not guarantee delivery after a crash. Outbox is suitable when the event represents critical business data.

## 36. `@PostRemove` Should Not Delete Files/Blobs Directly

Suppose the database holds metadata for a file, while the actual file resides in object storage. Deleting the file right in `@PostRemove`:

```java
@PostRemove
void deleteFile() {
    storageClient.delete(objectKey);
}
```

can create the following state:

```text
DELETE metadata in DB transaction
  -> @PostRemove deletes object on storage
  -> DB transaction rolls back
  -> metadata restored, but file is lost
```

Instead:

- Within the DB transaction, mark deletion intent or write an outbox record.
- Commit the transaction.
- A worker performs storage deletion idempotently.
- Track retries and reconciliation.
- Specify eventual consistency requirements clearly if metadata and storage do not commit atomically.

This is an important example because **"Post" in callback names does not mean "after commit."**

## 37. Auditing: Callbacks Writing Scalar State Differ from a Full Audit Trail

`@PreUpdate` filling `updatedAt` is minimal auditing. A full audit log may require:

- Who made the change (actor).
- Entity ID and version.
- Old/new values.
- Business operation name.
- Correlation/request ID.
- Timestamp.
- Tenant/authorization context.
- Whether the transaction committed or rolled back.

A callback seeing only the current entity usually lacks request context or previous snapshots in a portable way. Moreover, bulk DML, JDBC, and external writers bypass it.

Other solutions:

- Hibernate Envers for entity audit histories depending on feature/provider capabilities.
- Audit service + outbox inside the transaction.
- DB triggers/CDC across all SQL writers.
- Application event log per domain operation.

Do not use `@PostUpdate` as the sole source of compliance auditing if the system also has write paths outside ORM.

## 38. Bulk JPQL/HQL UPDATE and DELETE Bypass Entity Callbacks

Example:

```java
int updated = em.createQuery("""
    update PurchaseOrder o
    set o.status = :expired
    where o.createdAt < :cutoff
    """)
    .setParameter("expired", OrderStatus.CANCELLED)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

A bulk UPDATE applies directly to multiple rows. Hibernate does not load each `PurchaseOrder` and invoke `@PreUpdate`/`@PostUpdate` per row.

Similarly:

```java
int deleted = em.createQuery("""
    delete from PurchaseOrder o
    where o.createdAt < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

Bulk DELETE does not invoke `@PreRemove`/`@PostRemove` on each entity and does not automatically trigger ORM cascade remove/`orphanRemoval`.

### Comparison

| Action | Entity Callbacks? | ORM Cascade? | Hibernate Dirty Checking? |
|---|---|---|---|
| `em.persist(entity)` | Yes, per lifecycle | Yes, if mapped | Per entity lifecycle |
| Modify managed entity then flush | Yes, if entity UPDATEs | Per mapping/flush | Yes |
| `em.remove(entity)` | Yes, per lifecycle | Yes, if mapped | ORM event/action |
| JPQL bulk UPDATE | No, not per entity | No | No, not per entity |
| JPQL bulk DELETE | No, not per entity | No | No, not per entity |
| Direct JDBC/native SQL | No, not per entity | No | No |
| DB trigger | Does not trigger Java callback | Separate DB FK/trigger semantics | No |

Therefore, if business logic requires a callback for every row, you cannot switch to bulk DML without redesigning auditing/validation/side effects.

## 39. Does JDBC Batching Bypass Callbacks?

**No**, when Hibernate executes entity operations through a stateful `Session`. JDBC batching merely groups SQL executions of the same shape; entities still go through the persistence lifecycle and corresponding callbacks.

Example:

```java
for (int i = 0; i < 1000; i++) {
    em.persist(new PurchaseOrder());
    if ((i + 1) % 50 == 0) {
        em.flush();
        em.clear();
    }
}
```

If Hibernate enables:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
```

INSERTs may be JDBC-batched if the ID generator/SQL shape/driver supports it. `@PrePersist` and `@PostPersist` remain tied to each entity insert lifecycle.

However, do not assume each `@PostPersist` callback occurs immediately after an individual physical network send in a JDBC batch. The provider may perform batching, queueing, and callback dispatch via internal algorithms; what matters is the callback lifecycle contract, not the number of network round trips.

## 40. `StatelessSession` and Paths Outside the Persistence Context

Hibernate provides `StatelessSession` with semantics different from a stateful `Session`: it does not use a persistence context and dirty checking like `EntityManager`.

When using it for bulk import/update, check the Javadocs of your actual Hibernate version regarding event listeners, interceptors, cascades, and batching. **Do not assume all JPA lifecycle callbacks still occur just like `em.persist()/em.remove()`.**

Similarly, code using:

```java
session.doWork(connection -> {
    // Raw PreparedStatement/CallableStatement SQL.
});
```

is direct JDBC execution; SQL inside a `doWork` callback does not trigger JPA entity callbacks for modified rows.

If a requirement depends on callbacks, you must choose the right ORM operation path rather than relying merely on an equivalent SQL statement.

## 41. Does `Spring Data JPA save()` Always Call `@PrePersist`?

No. Spring Data JPA `save(entity)` may choose JPA `persist` or `merge` based on new-entity detection and metadata.

Example:

```java
repository.save(customer);
```

If `Customer` is a new entity, `@PrePersist` may run. If `Customer` is an existing/detached entity being merged, the update lifecycle may occur later upon flush.

`saveAll` typically applies the operation per entity; if Hibernate has JDBC batching, SQLs may be grouped, while callbacks still follow the ORM entity lifecycle.

Methods with `@Modifying @Query("update ...")` or `deleteAllInBatch` (depending on API/version) use bulk DML and **must not be treated as equivalent** to entity-by-entity callbacks.

## 42. Entity Lifecycle Callbacks and JPA Auditing in Spring

Spring Data JPA provides auditing abstractions like `@CreatedDate`/`@LastModifiedDate`, typically paired with `AuditingEntityListener`.

Illustrative example:

```java
@Entity
@EntityListeners(AuditingEntityListener.class)
public class Customer {

    @Id
    private Long id;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant updatedAt;
}
```

To work, it also requires Spring Data JPA auditing configuration (e.g., `@EnableJpaAuditing`), dependencies, and appropriate audit time/actor sources.

The important thing is to separate:

- **JPA lifecycle callbacks** — persistence event contract.
- **Spring Data auditing** — framework feature typically built on listeners.
- **Hibernate Envers** — audit revision history via Hibernate integration.
- **Database triggers/CDC** — observing database writes.

They have different coverage scopes and portability.

## 43. Callbacks Do Not Manage Transactions Themselves

A listener method annotated with:

```java
@PrePersist
void beforePersist() {
    // ...
}
```

does not open a new transaction. It is invoked by the provider within the context of the operation. Do not put `@Transactional` on an entity method and assume a Spring proxy will intercept that callback method; entities are normally not Spring-managed service beans.

Transaction boundaries should be controlled in the application service:

```java
@Service
public class OrderApplicationService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public Long create() {
        PurchaseOrder order = new PurchaseOrder();
        em.persist(order);
        return order.getId();
    }
}
```

If ID generation causes `order.getId()` not to be ready at a particular point under your setup, the service may need to flush or establish appropriate ID generation semantics; do not force a flush solely to get an ID if unnecessary.

## 44. Entity Callbacks and Optimistic Locking

With:

```java
@Version
private long version;
```

Hibernate may issue SQL:

```sql
update purchase_orders
set status = ?, updated_at = ?, version = ?
where id = ? and version = ?;
```

`@PreUpdate` can run before the SQL is sent. If the UPDATE subsequently affects 0 rows because another transaction changed the version, Hibernate can throw an optimistic locking exception. Therefore:

- `@PreUpdate` may have run even if the transaction eventually rolls back.
- Do not treat the fact that a callback ran as proof that the update succeeded.
- `@PostUpdate` timing must be understood within the provider/flush lifecycle.
- Callbacks should not modify `@Version` themselves.
- Retrying a service operation can cause callbacks to run again.

If using bulk JPQL UPDATE, Hibernate does not apply optimistic version checks per entity like the normal entity lifecycle; callbacks do not run either.

## 45. Entity Callbacks and Dirty Checking

A method:

```java
@PreUpdate
void touch() {
    updatedAt = Instant.now();
}
```

is invoked when the provider has determined that the entity is in the update lifecycle. However, if you **want `updatedAt` to always change even without modifying any field**, `@PreUpdate` cannot do that under the standard contract, because without an UPDATE the callback does not necessarily occur.

Example:

```java
Product p = em.find(Product.class, id);
em.flush(); // No field modified.

 // Do not expect @PreUpdate to run automatically to update updatedAt.
```

If the domain needs a "touch" action, provide an explicit domain method that changes persistent state or execute an update command with a clear contract.

A callback may modify non-relationship state when invoked. However, the outcome of dirty detection and SQL column inclusion also depends on the Hibernate implementation, enhancement, `@DynamicUpdate`, and mapping. Test cases involving changing only `updatedAt`, version, and generated fields if needed.

## 46. SQL Triggers and Generated Values After Post Callbacks

If the database has a trigger:

```sql
-- Pseudocode: trigger automatically updates calculated_total on INSERT/UPDATE.
```

the Java entity object may not yet reflect the DB-generated value after SQL:

```java
em.persist(invoice);
em.flush();

// invoice.getCalculatedTotal() is not automatically the
// new value populated by the database trigger.
```

`@PostPersist`/`@PostUpdate` does not guarantee Hibernate has refreshed all DB-generated columns. You may need generated-value mapping appropriate for your Hibernate version or `em.refresh(entity)` at a valid boundary.

Do not call `em.refresh` inside a callback just to fix state: that can cause reentrant operations and violate portability rules against `EntityManager` calls inside lifecycle methods.

## 47. Be Careful with `equals()`, `hashCode()`, and `toString()` in Callbacks

Inside a callback, code might log the entity:

```java
@PostLoad
void logLoaded() {
    logger.debug("Loaded: {}", this);
}
```

If `toString()` traverses lazy associations, logging can trigger N+1 queries or recursive graph loops. `equals/hashCode` might read associations or use `getClass()` incompatible with proxies.

A callback should log minimally:

```java
@PostLoad
void logLoaded() {
    logger.debug("Loaded PurchaseOrder id={}", id);
}
```

Still consider sensitive data and logging volume, especially when querying tens of thousands of entities; `@PostLoad` can run for every materialized entity.

## 48. Performance: Callbacks Run Per Entity

Suppose a query loads 50,000 `PurchaseOrder`s. If each `@PostLoad` runs 1 separate SELECT:

```text
1 SELECT loading 50,000 orders
+ 50,000 SELECTs in callbacks
= massive N+1
```

Similarly, importing 200,000 entities with a CPU-heavy `@PrePersist` or external service calls can prevent JDBC batching from helping much.

Performance rules:

- Callbacks must be short and deterministic.
- Avoid I/O, network calls, and database queries.
- Avoid traversing lazy associations.
- Avoid allocating large objects on every callback.
- Avoid blocking calls under flush/transaction.
- Use SQL/batch operations with appropriate semantics when throughput is needed.
- Measure callback count and flush latency via instrumentation in tests.

If data is processed via bulk DML, callbacks do not run; ensure required side effects are not skipped.

## 49. Testing with a Recorder Listener

One of the clearest ways to learn is creating a listener that records events in tests. Frame example:

```java
public final class CallbackRecorder {

    private static final List<String> EVENTS =
        new CopyOnWriteArrayList<>();

    public static void clear() {
        EVENTS.clear();
    }

    public static void record(String event) {
        EVENTS.add(event);
    }

    public static List<String> snapshot() {
        return List.copyOf(EVENTS);
    }
}
```

```java
public class RecordingListener {

    @PrePersist
    public void prePersist(Object entity) {
        CallbackRecorder.record("prePersist");
    }

    @PostPersist
    public void postPersist(Object entity) {
        CallbackRecorder.record("postPersist");
    }

    @PreUpdate
    public void preUpdate(Object entity) {
        CallbackRecorder.record("preUpdate");
    }

    @PostUpdate
    public void postUpdate(Object entity) {
        CallbackRecorder.record("postUpdate");
    }

    @PreRemove
    public void preRemove(Object entity) {
        CallbackRecorder.record("preRemove");
    }

    @PostRemove
    public void postRemove(Object entity) {
        CallbackRecorder.record("postRemove");
    }

    @PostLoad
    public void postLoad(Object entity) {
        CallbackRecorder.record("postLoad");
    }
}
```

```java
@Entity
@EntityListeners(RecordingListener.class)
public class CallbackDemoEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    private String name;

    protected CallbackDemoEntity() {}

    public CallbackDemoEntity(String name) {
        this.name = name;
    }

    public void rename(String name) {
        this.name = name;
    }
}
```

This is **test-only instrumentation** and should not use a static mutable global list in production applications. When tests run in parallel, a shared recorder needs per-test/session isolation or thread-safe correlation to avoid interference.

## 50. Integration Test: Create → Load → Update → Delete

An illustrative test outline:

```java
@Test
void callbacksFollowEntityLifecycle() {
    CallbackRecorder.clear();

    Long id = transactionTemplate.execute(status -> {
        CallbackDemoEntity entity =
            new CallbackDemoEntity("before");
        em.persist(entity);
        em.flush();

        assertTrue(
            CallbackRecorder.snapshot().contains("prePersist")
        );
        assertTrue(
            CallbackRecorder.snapshot().contains("postPersist")
        );
        return entity.getId();
    });

    CallbackRecorder.clear();

    transactionTemplate.executeWithoutResult(status -> {
        em.clear();
        CallbackDemoEntity entity =
            em.find(CallbackDemoEntity.class, id);

        assertTrue(
            CallbackRecorder.snapshot().contains("postLoad")
        );

        entity.rename("after");
        em.flush();

        assertTrue(
            CallbackRecorder.snapshot().contains("preUpdate")
        );
        assertTrue(
            CallbackRecorder.snapshot().contains("postUpdate")
        );

        em.remove(entity);
        em.flush();

        assertTrue(
            CallbackRecorder.snapshot().contains("preRemove")
        );
        assertTrue(
            CallbackRecorder.snapshot().contains("postRemove")
        );
    });
}
```

The example requires `TransactionTemplate`, a transaction-scoped `EntityManager`, and appropriate test setup. If `EntityManager` is proxied per transaction, `clear()` in a callback test must be understood properly. Sequence/DDL support is needed, and tests must ensure no L1 entity is retained from a previous transaction.

You do not need to assert that each event occurred at an exact Java line beyond the contract; assert the callback's presence and observe timing before/after flush per your provider version.

## 51. Test "Not Dirty Means No Update Callback"

```java
@Test
void unchangedEntityDoesNotRequireUpdateCallback() {
    CallbackRecorder.clear();

    transactionTemplate.executeWithoutResult(status -> {
        CallbackDemoEntity entity = em.find(
            CallbackDemoEntity.class,
            existingId
        );

        em.flush();
    });

    assertFalse(
        CallbackRecorder.snapshot().contains("preUpdate")
    );
}
```

This test illustrates the normal expectation: an unchanged entity does not issue an entity UPDATE. However, if mapping/triggers/versioning/cascades indirectly trigger an UPDATE, you need to inspect the actual SQL and state.

The goal is to prove `@PreUpdate` is not a callback for every flush.

## 52. Test Bulk DML Bypasses Callbacks

```java
@Test
void bulkUpdateSkipsPerEntityCallbacks() {
    CallbackRecorder.clear();

    transactionTemplate.executeWithoutResult(status -> {
        em.createQuery("""
            update CallbackDemoEntity e
            set e.name = :newName
            where e.name = :oldName
            """)
            .setParameter("newName", "updated")
            .setParameter("oldName", "before")
            .executeUpdate();
    });

    assertFalse(
        CallbackRecorder.snapshot().contains("preUpdate")
    );
    assertFalse(
        CallbackRecorder.snapshot().contains("postUpdate")
    );
}
```

Test setup must ensure no other entity operations run callbacks during the same recorder window. After bulk DML, managed instances can be stale; `em.clear()` or a fresh context may be needed to verify DB state.

## 53. Test Rollback and Side-Effect Consequences

An important test:

1. Begin a transaction.
2. Persist an entity.
3. Flush so `@PostPersist` runs.
4. Explicitly roll back.
5. Use a new transaction to query the database; the entity does not exist.
6. Confirm that if the callback called an external service, the side effect would not be rolled back along with it.

No need to actually send an email in the test; substituting a fake service is enough to prove the ordering.

```text
@PostPersist happened
        !=
Database transaction committed
        !=
External message delivered exactly once
```

This test helps the team avoid confusing "post" callbacks with after-commit notifications.

## 54. Common Errors

### "@PreUpdate did not run after calling a setter"

The entity may not have been flushed yet, or dirty checking saw no persistent state change. Check that the entity is managed, a transaction is active, and a real SQL UPDATE occurs.

### "@PostPersist ran before persist returned"

With `IDENTITY` or provider-specific timing, INSERT may happen early to obtain the generated ID. This is not proof that the transaction committed.

### "@PrePersist did not see the generated ID"

ID generation timing is not guaranteed in pre callbacks. Use `@PostPersist` if you need the ID after INSERT, while avoiding external side effects before commit.

### "@PostLoad ran multiple times during a single request"

The entity may have been loaded in multiple persistence contexts, refreshed via `refresh()`, or a proxy was initialized at another time. It does not equate to the number of SELECTs.

### "@PostLoad did not run on the second find"

The L1 persistence context returned the same managed instance; there is no new load event.

### "Callback did not run on @Modifying update"

Bulk DML does not invoke entity callbacks per row. Use the entity lifecycle or design auditing/updates differently.

### "@PreRemove did not run when deleting via JDBC"

Raw SQL does not go through the `EntityManager.remove` lifecycle. Database triggers may run, JPA callbacks do not.

### "Listener dependency is null"

The listener may not be created/injected by Spring/CDI under your current setup. Verify integration; do not rely on implicit dependency injection.

### "Throwing an exception in a callback rolled back the transaction"

That is the proper behavior when a runtime exception occurs inside a transaction. Business validation should happen prior to persistence rather than relying solely on callbacks.

### "@PostUpdate sent Kafka message, then transaction rolled back"

Post-update is not after-commit. Use a transactional outbox or an appropriate post-commit notification mechanism.

### "Callbacks ran in an unexpected order between parent and children"

Do not build workflows relying on cross-entity cascade callback ordering. SQL/action queue ordering can differ due to FKs, batching, and mappings.

### "EntityListener ran twice for the same event"

Check callback declarations across the entity, mapped superclasses, default listeners in `orm.xml`, duplicate class registrations, or multiple listeners logging the same event. It is also possible the lifecycle event genuinely occurred twice across two flushes/transactions.

## 55. Lifecycle Callback Design Checklist

Before adding a callback, answer:

- Which event is actually needed? `@PrePersist`, `@PreUpdate`, or `@PostLoad`?
- Does the callback have the right signature `void method()`/`void method(entity)`?
- Are there duplicate event methods in the same class?
- Is the listener properly declared/inherited?
- Are there default listeners or additional XML metadata?
- Does hierarchy ordering need testing?
- Does the logic only modify non-relationship state of the entity itself?
- Does it access `EntityManager`, queries, or other entities?
- Could it trigger extra SQL/N+1 inside the callback?
- Does it depend on a generated ID before INSERT?
- Is after-SQL confused with after-commit?
- Does a runtime exception trigger rollback as intended?
- Are there external side effects needing outbox/idempotency?
- Will bulk JPQL, JDBC, stored procedures, or external systems bypass callbacks?
- Does the entity have `@Version` or immutable mapping?
- Do generated columns/triggers conflict with the callback?
- Could the callback run again on transaction retry?
- Does `merge` cause code to confuse the detached source with the managed copy?
- Is it tested on the actual DBMS/Hibernate version?
- Are SQL/flush observed in integration tests when timing matters?

## 56. Flowchart for Choosing Callbacks vs. Alternatives

```mermaid
flowchart TD
    A["Want to run logic when data changes"] --> B{"Does logic only need the entity's scalar state?"}
    B -->|Yes| C{"Need processing before INSERT/UPDATE?"}
    C -->|Yes| D["@PrePersist / @PreUpdate"]
    C -->|No| E{"Need derived transient state on load?"}
    E -->|Yes| F["@PostLoad or computed getter"]
    E -->|No| G["Domain method / service"]
    B -->|No| H{"External side effect or other entities involved?"}
    H -->|Yes| I["Service + transaction/outbox"]
    H -->|No| J{"Must cover all SQL writers?"}
    J -->|Yes| K["Appropriate DB constraints/trigger/CDC"]
    J -->|No| L["Entity listener per appropriate contract"]
    D --> M["Test flush/timing/rollback"]
    F --> M
    G --> M
    I --> M
    K --> M
    L --> M
```

The diagram focuses on **proper responsibility**, not advising that all logic be placed in callbacks. Callbacks are a convenient extension point, but with clear limits on portability, timing, and side effects.

## 57. Summary: Callbacks Belong to the Persistence Lifecycle, Not Business Transaction Outcomes

Remember the seven Jakarta Persistence callbacks:

1. **`@PrePersist`:** before INSERT of a new entity, suitable for normalizing/populating scalar fields; not guaranteed to have a generated ID.
2. **`@PostPersist`:** after INSERT, generated primary key is ready, but the transaction can still roll back.
3. **`@PreUpdate`:** before entity UPDATE, typically around flush/dirty checking; does not run if there is no UPDATE.
4. **`@PostUpdate`:** after the UPDATE lifecycle, but not after-commit.
5. **`@PreRemove`:** before the entity remove/DELETE operation; do not use as the sole validation if bulk SQL writers exist.
6. **`@PostRemove`:** after the DELETE lifecycle; the transaction can still roll back or soft-delete mapping may still keep the row.
7. **`@PostLoad`:** when the entity is loaded into the persistence context or refreshed; not on every `find` or every SQL SELECT.

Cross-cutting rules:

- **Entity callbacks take no parameters; listener callbacks take the entity.**
- **Inheritance/default listeners have ordering rules**, but you should not depend on ordering across entities in a cascade graph.
- **Do not invoke EntityManager/queries or modify relationships inside callbacks** if JPA portability is needed.
- **Handle only small, deterministic logic tied to the entity's state.**
- **Generated IDs, flush timing, and dirty checking** determine which callbacks run at what times.
- **Entity-by-entity JDBC batching still triggers callbacks; bulk DML/native SQL/JDBC do not trigger callbacks per row.**
- **Callbacks do not guarantee the transaction committed**; use service transactions, after-commit hooks, or transactional outbox depending on the required guarantee.
- **Test with independent EntityManagers/contexts and SQL inspection**, not solely by counting Java method calls.

In good Hibernate design, a lifecycle callback is a **narrow ORM extension point** for normalization, auditing scalar fields, and certain derived state. Large business workflows, cross-entity operations, network calls, and post-commit event publishing belong in service/domain infrastructure with explicit transaction boundaries and retry capabilities. Understanding this boundary makes callbacks useful without turning the entity lifecycle into a home for uncontrollable side effects.
