# Safe Operation Boundaries Inside Callbacks Under the JPA Specification

In the Java Persistence API (JPA), a **lifecycle callback** is a method invoked by the persistence provider when an entity is loaded, prepared for saving, updated, or deleted. The annotations `@PrePersist`, `@PostPersist`, `@PreUpdate`, `@PostUpdate`, `@PreRemove`, `@PostRemove`, and `@PostLoad` make it convenient to keep small tasks close to the entity lifecycle.

However, **a callback is not a miniature application service**. It executes inside the provider's machinery for managing the persistence context, identity, cascades, dirty checking, SQL ordering, and flushing. If a callback calls `EntityManager` directly, runs queries, accesses another entity, or mutates relationships between entities, the program can end up depending on Hibernate/EclipseLink-specific behavior, emitting unexpected SQL, or running into reentrant persistence operations.

The crucial portability principle in the JPA specification is:

> A lifecycle callback should not invoke `EntityManager` or query operations, should not access other entity instances, and should not modify relationships within the same persistence context. A callback is permitted to modify **non-relationship state of the entity itself** receiving the callback.

This is the core boundary when designing callbacks. A particular provider may allow some cases beyond that boundary, yet **working on one provider does not mean it is guaranteed portable by JPA**.

This lesson focuses on distinguishing safe from unsafe operations, explaining when callbacks run, working with basic fields, generated IDs, `@Version`, `@Transient`, errors, rollbacks, and better alternatives for tasks spanning multiple entities or external systems.

---

## 1. At what stage are callbacks triggered?

| Callback | JPA milestone | Typically appropriate local task |
|---|---|---|
| `@PrePersist` | Before the corresponding persist/INSERT operation | Populate `createdAt`, normalize basic fields |
| `@PostPersist` | After the corresponding INSERT/persist operation executes | Observe generated ID value if available |
| `@PreUpdate` | Before the corresponding database UPDATE | Populate `updatedAt`, check scalar invariant |
| `@PostUpdate` | After the corresponding database UPDATE | Observe state; do not assume committed |
| `@PreRemove` | Before the corresponding remove/DELETE operation | Check local scalar state |
| `@PostRemove` | After the corresponding remove/DELETE operation | Do not treat as an after-commit event |
| `@PostLoad` | After the entity is loaded or refreshed per lifecycle | Compute derived `@Transient` value |

One method can share logic across multiple events:

```java
@PrePersist
@PreUpdate
void normalizeCode() {
    if (code != null) {
        code = code.trim().toUpperCase(Locale.ROOT);
    }
}
```

**Note:** JPA callbacks occur according to the entity lifecycle rather than how many times callers invoke setters, HTTP requests, or application services.

### 1.1. A callback is not a field-change observer

```java
order.setDescription("Updated description");
```

This line does not mean `@PreUpdate` is called immediately. Providers normally evaluate dirty state and decide whether an UPDATE is needed at flush.

### 1.2. A callback is not an after-commit hook

`@PostPersist`, `@PostUpdate`, and `@PostRemove` do not mean the database transaction has committed. They can run before encountering another constraint failure, an optimistic locking conflict, or an incident forcing transaction rollback.

### 1.3. Flush timing is not fixed to a single point

Providers may synchronize SQL at `em.flush()`, at commit, or before certain JPQL operations depending on flush mode. Do not write code assuming a SQL statement always runs immediately after a setter, or that `PostUpdate` is always the final step of a transaction.

---

## 2. Illustrative entity model

Suppose an e-commerce application has entity `CatalogCategory`:

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.Locale;

@Entity
@Table(name = "catalog_category")
public class CatalogCategory {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 50)
    private String code;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @Version
    private long version;

    protected CatalogCategory() {}

    public CatalogCategory(
            String code,
            String displayName) {
        this.code = code;
        this.displayName = displayName;
    }

    @PrePersist
    void beforeInsert() {
        normalizeLocalState();

        Instant now = Instant.now();
        if (createdAt == null) {
            createdAt = now;
        }
        updatedAt = now;
    }

    @PreUpdate
    void beforeUpdate() {
        normalizeLocalState();
        updatedAt = Instant.now();
    }

    private void normalizeLocalState() {
        if (code != null) {
            code = code.trim().toUpperCase(Locale.ROOT);
        }

        if (displayName != null) {
            displayName = displayName.trim();
        }
    }

    public Long getId() { return id; }
    public String getCode() { return code; }
    public String getDisplayName() { return displayName; }
}
```

Both callbacks modify only basic fields of **the entity receiving the event itself**. They do not invoke EntityManager, repositories, or HTTP clients, do not access associations, and do not modify relationships.

This example stays well within the scope intended by the specification. Even with this style of callback, however, the application still needs to define its time source, DB constraints, and how to handle update paths that skip JPA callbacks.

---

## 3. Boundary table: Safe, conditional, and avoid

| Operation inside callback | Classification | Explanation |
|---|---|---|
| Normalizing a String on the current entity | Usually appropriate | Modifies basic/non-relationship state |
| Populating `createdAt` or `updatedAt` | Usually appropriate | Does not depend on other entities |
| Checking `quantity > 0` | Can be appropriate | Local scalar invariant |
| Computing `@Transient` value from basic fields | Usually appropriate | No queries or lazy loading |
| Writing a short debug log | Acceptable | Do not treat as a post-commit event |
| Throwing unchecked exception on invalid state | Permitted | Transaction may roll back |
| Calling `em.persist()` | Avoid | Nested persistence operation |
| Calling `em.merge()` or `em.remove()` | Avoid | Can alter the action graph |
| Calling `em.flush()` | Avoid | Reentrant flush |
| Running JPQL/Criteria/native SQL queries | Avoid | Query may auto-flush and load additional entities |
| Calling a Spring Data repository to query | Avoid | Still an indirect persistence operation |
| Reading another managed `Customer` | Avoid | Exceeds the current entity's scope |
| Adding `OrderLine` to `@OneToMany` | Avoid | Mutates the relationship graph |
| Reassigning `@ManyToOne customer` | Avoid | Mutates an association |
| Accessing a lazy collection in PostLoad | Avoid | Extra SQL/N+1/recursive callbacks |
| Calling a payment provider over HTTP | Inappropriate | Side effect outside DB transaction |
| Publishing Kafka/RabbitMQ message | Inappropriate if commit consistency is needed | Message does not roll back with DB |
| Spawning threads or async tasks | Avoid | No guaranteed transaction/context propagation |
| Incrementing `@Version` manually | Wrong responsibility | Version is managed by the provider |

The "Avoid" classifications are not mere style preferences. They are how you keep behavior within what JPA guarantees. When intentionally relying on a vendor extension, document it and test against the specific provider version.

---

## 4. Why is `EntityManager` inside a callback dangerous?

The provider may currently be executing:

```text
Service mutates managed entity
           |
           v
Provider begins flush
           |
           v
Iterates dirty managed entities
           |
           v
Invokes @PreUpdate
           |
           v
Callback runs JPQL query
           |
           v
Query demands flush/loading objects
           |
           v
Nested / reentrant persistence work
```

Depending on the provider, this can cause:

- Reentrant flushes or recursion.
- Unexpected SQL INSERT/UPDATE/DELETE ordering.
- The entity graph mutating after the provider already planned cascades.
- SELECTs emitted while the transaction holds multiple locks.
- Provider-dependent dirty-checking and snapshot inconsistencies.
- Exceptions surfacing only at flush/commit, hard to trace to their root cause.
- Behavior changes after upgrading Hibernate or EclipseLink.

### 4.1. Anti-pattern: Querying to generate an order number

```java
@PrePersist
void assignOrderNumber() {

    Long count = em.createQuery(
        "SELECT COUNT(o) FROM PurchaseOrder o",
        Long.class
    ).getSingleResult();

    orderNumber = "ORD-" + (count + 1);
}
```

Wrong on two levels: the callback invokes EntityManager/query and the concurrency logic is unsafe. Two transactions running COUNT concurrently can pick the same order number.

**Alternative:** use a database sequence, an appropriately locked allocator, or an application-generated business key with a UNIQUE constraint. Put the logic in a service/infrastructure layer before `persist`.

### 4.2. Anti-pattern: Persisting `AuditLog` from a listener

```java
public class AuditListener {

    @PersistenceContext
    private EntityManager em;

    @PostUpdate
    public void onUpdate(Object target) {
        em.persist(
            new AuditLog(target.toString())
        );
    }
}
```

Persisting another entity inside a callback creates additional persistence work at a moment when the provider is processing the original entity's lifecycle.

**Alternative:** have the application service create the audit record within the same transaction, or choose an auditing framework/integration with a clear contract.

### 4.3. Do not "work around" via a repository

```java
@PreRemove
void checkReferences() {
    long count = productRepository.countByCategoryId(id);
}
```

Even without a visible `EntityManager` field, the repository still executes JPA operations. Callback scope does not change simply because the query is hidden behind an abstraction.

---

## 5. Limits on accessing other entity instances

A `PurchaseOrder` entity has:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

The following callback does not touch only Order's own state:

```java
@PostLoad
void initializeCustomerName() {
    customerName =
        customer.getDisplayName();
}
```

It reads `Customer`'s state and can trigger lazy loading.

### 5.1. N+1 inside a callback

If 100 Orders are loaded, PostLoad calling a Customer getter on each Order can issue many extra SQL queries. With a warm cache, tests might hide the problem; with a cold cache, query count scales with entity count.

### 5.2. Recursive loading

If Customer has a PostLoad that reads Orders, callbacks can create mutually dependent loading chains before the provider has finished graph initialization.

### 5.3. Replace with a DTO projection

```java
public record OrderSummary(
    Long id,
    String orderNumber,
    String customerName
) {}
```

```java
List<OrderSummary> items = em.createQuery(
    """
    SELECT new com.example.shop.read.OrderSummary(
        o.id, o.orderNumber, c.displayName
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    """,
    OrderSummary.class
).getResultList();
```

The service/repository decides which data to read. The callback never needs to load Customer itself.

### 5.4. `EntityGraph` also belongs to the query layer

If both managed Order and Customer are needed, the service can use `JOIN FETCH` or an `EntityGraph` when loading. Do not let an entity callback dictate fetch plans via lazy getters.

---

## 6. Do not modify relationships from a callback

Suppose:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

Avoid:

```java
@PrePersist
void addDefaultLine() {
    lines.add(new OrderLine(...));
}
```

Also avoid:

```java
@PrePersist
void selectCustomer() {
    customer = someOtherManagedCustomer;
}
```

Because these operations alter the association graph, owning/inverse relationship state, or cascade targets right as the provider is preparing persistence operations.

### 6.1. Assemble the graph before persist

```java
@Transactional
public void createOrder(PlaceOrderCommand command) {

    Customer customer = em.find(
        Customer.class,
        command.customerId()
    );

    PurchaseOrder order =
        PurchaseOrder.createFor(customer);

    for (OrderLineInput input : command.lines()) {
        order.addLine(
            OrderLine.create(input)
        );
    }

    em.persist(order);
}
```

Domain methods keep both sides of relationships synchronized during application code. By the time `persist` is called, the graph is already assembled.

### 6.2. Do not rely on cascades to legitimize graph mutations

`cascade = PERSIST` does not mean a callback is permitted to add children once the provider has begun cascading. Establish transaction/service boundaries and entity helper methods prior to lifecycle callbacks.

### 6.3. Not only the owning side counts as relationship mutation

Adding a child to an inverse collection, swapping a `@ManyToOne`, removing an element from `@ManyToMany`, or changing an `@ElementCollection` all fall under association mapping scope. When in doubt, perform them before callbacks in domain/service code.

---

## 7. Modifying non-relationship state of the entity itself

This is the sweet spot for callbacks.

### 7.1. Normalizing Strings

```java
@Entity
public class ProductTag {

    @Id
    private Long id;

    @Column(nullable = false)
    private String tagCode;

    @PrePersist
    @PreUpdate
    void normalizeCode() {
        if (tagCode != null) {
            tagCode = tagCode.trim()
                .toUpperCase(Locale.ROOT);
        }
    }
}
```

### 7.2. Filling default values

```java
@PrePersist
void assignDefaultStatus() {
    if (status == null) {
        status = OrderStatus.DRAFT;
    }
}
```

This is local basic/enum state. Even so, if `status` is critical business state, a factory or constructor may be a clearer place to assign defaults prior to persist.

### 7.3. Checking scalar invariants

```java
@PrePersist
@PreUpdate
void validateQuantity() {
    if (quantity <= 0) {
        throw new IllegalStateException(
            "Quantity must be positive"
        );
    }
}
```

Callbacks can catch invalid state, yet service-layer validation and DB `CHECK (quantity > 0)` remain necessary because bulk/native SQL does not invoke callbacks by default.

### 7.4. Computing transient derived fields

```java
@PostLoad
void computeLineTotal() {
    lineTotal = quantity.multiply(unitPrice);
}
```

If `quantity` and `unitPrice` are basic values, the computation needs no access to other entities.

### 7.5. Non-relationship does not automatically mean good

A very heavy hash calculation or network-backed normalization—even if it only assigns a String on the entity—still incurs high cost, non-deterministic behavior, and external dependencies. Callbacks should be fast, small, predictable, and free of external I/O.

---

## 8. `@PrePersist`: What can be relied upon

Example:

```java
@PrePersist
void beforeInsert() {
    if (createdAt == null) {
        createdAt = Instant.now();
    }
}
```

### 8.1. An IDENTITY ID may not yet be assigned

With `GenerationType.IDENTITY`, the database typically generates the ID during the INSERT operation. Before INSERT, `@PrePersist` may not yet see the generated ID.

Do not write:

```java
@PrePersist
void wrong() {
    orderNumber = "ORD-" + id;
}
```

and assume `id` is populated.

### 8.2. Other generation strategies have different timings

With SEQUENCE or application-assigned IDs, the provider may know the key earlier. Still, a portable callback should not rely on a blanket assumption that all generated keys are ready in PrePersist.

### 8.3. Do not persist new children from PrePersist

If an entity needs default lines, create them in a factory or domain method before calling `em.persist`.

### 8.4. Do not assume invocation order across multiple entity instances

When persisting a graph containing parent and children, instance callbacks can follow cascade/provider ordering. Do not build invariants requiring a parent callback to finish querying/updating children before child callbacks run.

---

## 9. `@PostPersist`: Having executed INSERT does not mean committed

`@PostPersist` is a callback tied to the persist operation after the corresponding SQL, not an event after the transaction completes.

```text
BEGIN
    persist(PurchaseOrder)
    flush -> INSERT PurchaseOrder
    @PostPersist(PurchaseOrder)
    INSERT PaymentAttempt -> UNIQUE error
ROLLBACK
```

If the callback sent an email as soon as it ran, the email would still reach the user even though the Order rolled back.

### 9.1. Generated ID is accessible after insert

A database-generated ID can usually be provided by the provider at PostPersist per lifecycle semantics. Yet **having an ID does not prove commit**.

### 9.2. Do not publish `OrderCreated` here

```java
@PostPersist
void wrong() {
    messageBroker.publish(
        new OrderCreatedEvent(id)
    );
}
```

Messages sent to a broker do not roll back with the database. Use an outbox or an after-commit integration if lower durability is acceptable.

### 9.3. Logging differs from business events

A brief debug log about lifecycle events can be useful, yet do not use it as a durable audit ledger or confirmation that an order succeeded.

---

## 10. `@PreUpdate`: Not a callback for every setter

```java
@PreUpdate
void beforeUpdate() {
    updatedAt = Instant.now();
}
```

The provider decides when a row must be updated. Calling a setter does not trigger PreUpdate immediately.

### 10.1. Clean entities do not have to call PreUpdate

If code only calls `find` and commits with no dirty state, the application must not expect PreUpdate to run to auto-update `updatedAt`.

### 10.2. New entity persisted and then modified

Within the same transaction, if a new entity is persisted and then has a field changed before SQL INSERT, the provider may write the final state directly in the INSERT. Do not rely on PreUpdate definitely firing too.

### 10.3. Dirty-checking timing depends on the provider

Callbacks are allowed to modify non-relationship state, yet you should not assert a SQL statement is generated an exact number of times or at the exact moment a field becomes dirty across all providers.

### 10.4. Heartbeats do not belong in PreUpdate

If the requirement is updating `lastViewedAt` after every read, PreUpdate is unsuitable. A read may leave the entity clean, and not every request causes an UPDATE.

### 10.5. Do not query the DB in PreUpdate to verify relationships

Validations involving Customer, Inventory, Payment, or child counts belong beforehand in the service under proper transaction/locking control.

---

## 11. `@PostUpdate`: Not a commit point

Wrong:

```java
@PostUpdate
void updateSearchIndex() {
    searchClient.index(this);
}
```

The search index may be updated while the DB transaction has not yet committed. A later constraint failure can roll back the DB and leave a nonexistent or stale search document.

### 11.1. Callbacks do not know domain intent

A SQL UPDATE may come from changing a description, version, or some other state. Just because PostUpdate ran does not mean a domain event like `OrderPaid` or `StockReserved` happened.

### 11.2. Network I/O prolongs transactions

Search indexing, HTTP, or broker calls can hold database transactions and row locks open longer. This increases latency, contention, and timeout risk.

---

## 12. `@PreRemove`: Check locally, do not manually delete graphs

A callback can check basic state if genuinely needed:

```java
@PreRemove
void validateRemoval() {
    if (protectedRecord) {
        throw new IllegalStateException(
            "Protected record cannot be removed"
        );
    }
}
```

However, do not use a callback to query Products referencing a Category:

```java
@PreRemove
void wrong() {
    long count = em.createQuery(
        "SELECT COUNT(p) FROM Product p " +
        "WHERE p.category = :category",
        Long.class
    )
    .setParameter("category", this)
    .getSingleResult();
}
```

### 12.1. Replace with services and DB constraints

The service checks references if early business feedback is desired, then removes within the transaction. Foreign key constraints protect against races where another writer inserts a reference after the check.

### 12.2. Do not call `em.remove(child)` from a callback

Cascade REMOVE/orphanRemoval and relationship mutations must be designed in mappings and domain/service code, rather than invoking EntityManager inside lifecycle hooks.

---

## 13. `@PostRemove`: Delete can still roll back

A PostRemove callback may run after an entity's DELETE operation, yet the transaction can still roll back.

Wrong:

```java
@PostRemove
void removeStoredFile() {
    objectStorage.delete(fileKey);
}
```

If the database rolls back, the record may still exist while the file is permanently deleted.

**Alternative:** store an outbox record or deferred cleanup command in the transaction, then perform the remote deletion idempotently after commit.

---

## 14. `@PostLoad`: When is it appropriate?

```java
@Entity
public class InvoiceLine {

    @Id
    private Long id;

    private BigDecimal quantity;

    private BigDecimal unitPrice;

    @Transient
    private BigDecimal computedTotal;

    @PostLoad
    void afterLoad() {
        computedTotal =
            quantity.multiply(unitPrice);
    }
}
```

The callback reads only basic fields of InvoiceLine and writes a transient field of the entity itself.

### 14.1. Do not traverse lazy associations

Avoid:

```java
@PostLoad
void wrong() {
    computedTotal = lines.stream()
        .map(OrderLine::getTotal)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
}
```

If `lines` is `@OneToMany`, the callback accesses other entities and can initialize a lazy collection.

### 14.2. Derived fields can become stale

If `quantity` is modified after PostLoad, `computedTotal` does not recompute automatically. If the value must always stay synchronized, a directly computed getter or domain method may be clearer.

### 14.3. Do not guarantee PostLoad on every `find`

If the entity is already managed in L1, `find` with the same identity typically returns the existing instance; with no new load, there is no reason for PostLoad to re-run.

### 14.4. Refresh differs from PostLoad

`em.refresh(entity)` can reload state and fire the appropriate lifecycle events, yet refresh can overwrite pending changes. Do not call refresh solely to "force callbacks to run".

---

## 15. How do entity callbacks and entity listeners differ?

A callback can sit right inside the entity:

```java
@Entity
public class ProductLabel {

    @Id
    private Long id;

    private String label;

    @PrePersist
    void onCreate() {
        if (label != null) {
            label = label.strip();
        }
    }
}
```

Or inside a separate listener:

```java
public class NameListener {

    @PrePersist
    public void beforeCreate(Object entity) {
        if (entity instanceof Normalizable n) {
            n.normalize();
        }
    }
}
```

```java
public interface Normalizable {
    void normalize();
}
```

```java
@Entity
@EntityListeners(NameListener.class)
public class ProductLabel implements Normalizable {

    @Id
    private Long id;

    private String label;

    @Override
    public void normalize() {
        if (label != null) {
            label = label.strip();
        }
    }
}
```

### 15.1. Callback signatures must follow JPA

Entity callback methods take no arguments and usually return `void`; entity listener callbacks accept the entity instance. Callbacks must not be static/final under standard signature restrictions. Do not design callbacks to return DTOs, new entities, or query results for the provider to consume.

### 15.2. Listeners should be stateless

Do not store the entity being processed in a mutable `currentEntity` field on the listener, because callback instances may be reused by the provider and concurrency behavior can vary.

### 15.3. Callback ordering

JPA defines ordering for default listeners, superclass/entity-listener callbacks, entity callbacks, and metadata exclusions. Still, **do not rely on convenient ordering across callbacks of multiple entity instances** to enforce cross-entity business invariants.

### 15.4. Listener injection can depend on the environment

In some Jakarta EE/CDI environments, eligible entity listeners may support injection. In Java SE or other Spring/provider setups, verify the behavior. Even if a repository can be injected, that does not make querying inside a callback portable.

---

## 16. `@Version` and optimistic locking

An entity has:

```java
@Version
private long version;
```

This field is managed by the JPA provider to support optimistic locking.

Avoid:

```java
@PreUpdate
void wrong() {
    version++;
}
```

Incrementing `version` manually can break the provider's concurrency condition checks.

### 16.1. Want to increment root revision when modifying a child?

The service can load the managed root and call `em.lock(root, LockModeType.OPTIMISTIC_FORCE_INCREMENT)` inside the transaction if the domain contract requires it. Do not call EntityManager from a child callback.

### 16.2. Callback validation does not replace `@Version`

Even if PreUpdate validates `quantity`, another writer can modify the data concurrently. Optimistic/pessimistic locking, constraints, and isolation policies are separate concerns.

---

## 17. Merge and detached entities

`em.merge(detached)` typically copies state from the detached object into a managed instance. Do not assume the detached instance itself becomes managed, or that callbacks are guaranteed to run on the object reference the caller is holding.

### 17.1. Merge can involve multiple lifecycle paths

If the input represents a new entity, merge may lead to persist semantics on the managed copy. If an existing entity is not dirty, there may be no SQL UPDATE. Do not assume every merge always fires PostUpdate.

### 17.2. Do not re-merge from inside a callback

```java
@PreUpdate
void wrong() {
    em.merge(this);
}
```

This is a nested persistence operation and lies outside what should be done inside a callback.

### 17.3. Detached data should not be "silently repaired"

If a client sends a detached snapshot with an invalid basic field, validate at the DTO/command boundary. Do not rely on callbacks on the managed copy to update the detached reference the caller still holds.

---

## 18. `RuntimeException` and transaction rollback

A callback may throw an unchecked exception:

```java
@PrePersist
@PreUpdate
void validate() {
    if (quantity <= 0) {
        throw new IllegalStateException(
            "Quantity must be positive"
        );
    }
}
```

JPA defines rules for handling runtime exceptions from lifecycle callbacks; the transaction may be marked for rollback and the persistence operation will fail.

### 18.1. Failures can surface late

If the provider calls PreUpdate at flush/commit, service code may have already executed many lines past the setter before the exception appears. Error handlers must wrap the transaction boundary, not just the setter.

### 18.2. Do not swallow exceptions and continue

If an invariant check fails and the callback catches it and only logs, the DB update may proceed. For mandatory conditions, do not turn failures into silent successes.

### 18.3. Do not retry inside the same failed transaction

After rollback-only or failure, roll back and create a fresh transaction/context if the workflow needs a retry, then reload state and revalidate invariants.

---

## 19. Audit timestamps: A common case with limits

```java
@MappedSuperclass
public abstract class AuditableEntity {

    @Column(
        name = "created_at",
        nullable = false,
        updatable = false
    )
    private Instant createdAt;

    @Column(
        name = "updated_at",
        nullable = false
    )
    private Instant updatedAt;

    @PrePersist
    protected void beforeInsert() {
        Instant now = Instant.now();

        if (createdAt == null) {
            createdAt = now;
        }

        updatedAt = now;
    }

    @PreUpdate
    protected void beforeUpdate() {
        updatedAt = Instant.now();
    }
}
```

### 19.1. Why is this suitable?

The callbacks modify only basic state of the current entity. No database queries, no relationship manipulation.

### 19.2. Does not guarantee `updatedAt` changes when clean

If the entity needs no SQL UPDATE, PreUpdate is not required to run.

### 19.3. Application clock vs. DB clock

`Instant.now()` depends on the JVM system clock; multiple nodes can drift. For audits requiring authoritative database time, consider DB-generated timestamps or another mechanism with an explicit contract.

### 19.4. Bulk SQL skips callbacks

A native SQL job updating rows will not update `updatedAt` via the listener. If all writers must maintain the field, enforce the policy via a DB trigger or require every writer to participate.

### 19.5. Audit actors are harder than audit time

A callback reading `SecurityContextHolder` or a request ThreadLocal can fail during batch/async processing. When `createdBy`/`updatedBy` are required, the application service can pass the actor into the entity or use an appropriate auditing integration.

---

## 20. Bean Validation and database constraints

Some invariants do not need custom callbacks:

```java
@Entity
public class OrderLine {

    @Id
    private Long id;

    @Min(1)
    private int quantity;

    @NotNull
    private BigDecimal unitPrice;
}
```

Database:

```sql
ALTER TABLE order_line
ADD CONSTRAINT ck_order_line_quantity
CHECK (quantity > 0);
```

### 20.1. Role of each layer

- Request validation: catch bad input early.
- Domain methods: keep business state transitions valid.
- Bean Validation: declarative constraints on attributes/objects.
- Lifecycle callbacks: normalize/check local state when JPA processes the entity.
- Database constraints: protect against all writers, including native/external SQL.

### 20.2. Callbacks do not replace cross-entity validation

Conditions like "Customer is active", "Inventory has stock", or "no Product references Category" require services/repositories/transactions and proper constraints/locks. Do not query the DB from callbacks to perform cross-aggregate validation.

---

## 21. Do not use callbacks for network side effects

Operations that should not occur inside callbacks:

- Sending emails, SMS, push notifications.
- Calling other HTTP/gRPC services.
- Charging/refunding payments.
- Publishing broker events.
- Writing/deleting cloud storage files.
- Updating search indexes over the network.
- Triggering long workflows.
- Spawning threads, background jobs, or async tasks.

### 21.1. Why is it unsafe?

```text
BEGIN
    UPDATE Order
    @PostUpdate -> send email
    Another INSERT -> UNIQUE error
ROLLBACK
Sent email is not rolled back
```

Moreover, callbacks may re-run when transactions retry, causing duplicate notifications.

### 21.2. Do not hold network calls inside flush

A slow HTTP call inside a callback can hold DB connections and row locks while the provider waits. That causes contention and unpredictable latency.

### 21.3. Debug logs are not business events

Simple diagnostic logging may be acceptable, yet still does not prove commit. Do not use callback logs as an audit ledger or confirmation that an "order saved successfully".

---

## 22. Alternative 1: Application service

An application service owns the transaction, has full business context, and is permitted to coordinate multiple repositories and entities.

```java
@Service
public class OrderApplicationService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void addLine(
            long orderId,
            AddLineCommand command) {

        PurchaseOrder order = em.find(
            PurchaseOrder.class,
            orderId
        );

        Product product = em.find(
            Product.class,
            command.productId()
        );

        order.addLine(
            OrderLine.create(
                product,
                command.quantity()
            )
        );
    }
}
```

Relationships are updated via domain methods **before the provider executes callbacks**. If locking is needed, the service decides whether to use `@Version`, `PESSIMISTIC_WRITE`, or conditional SQL.

Entity callbacks should handle only local concerns such as normalizing a basic field.

---

## 23. Alternative 2: Transactional outbox

When an `OrderCreated` event must be emitted only for committed Orders, a transactional outbox is usually much better suited than lifecycle callbacks.

```text
@Transactional service
         |
         +--- persist(PurchaseOrder)
         |
         +--- persist(OutboxMessage)
         |
         v
       COMMIT
         |
         v
Outbox publisher reads committed rows
         |
         v
Publish broker (retry/idempotency)
```

Example:

```java
@Transactional
public void placeOrder(PlaceOrderCommand command) {

    PurchaseOrder order =
        orderFactory.create(command);

    em.persist(order);

    OutboxMessage event =
        OutboxMessage.orderCreated(
            order.getBusinessKey(),
            command.requestId()
        );

    em.persist(event);
}
```

### 23.1. Why is an outbox safer than PostPersist?

Both records reside in the same database transaction; on rollback, neither Order nor OutboxMessage is committed. The publisher processes the outbox after commit.

### 23.2. No automatic exactly-once

The publisher may send successfully and crash before marking sent. Consumers need idempotency/event IDs, and the system needs a retry/replay policy.

### 23.3. Do not create outbox records by calling `EntityManager` inside a callback

Even though outbox is the right pattern, calling `em.persist(outbox)` from `@PostPersist` is still a non-portable nested persistence operation. Outbox creation belongs in the service transaction.

---

## 24. Alternative 3: Spring after-commit listener

A Spring application can publish an application event in the service:

```java
@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void approveOrder(long orderId) {
        // Load, validate, mutate Order.
        events.publishEvent(
            new OrderApprovedEvent(orderId)
        );
    }
}
```

Listener:

```java
@Component
public class NotificationHandler {

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void onCommitted(OrderApprovedEvent event) {
        // Send notification per delivery policy.
    }
}
```

`@TransactionalEventListener` is a **Spring transaction event integration**, not a JPA lifecycle callback.

### 24.1. Benefits

The handler is bound to the post-commit transaction phase, avoiding sending success notifications when a normal transaction rolls back.

### 24.2. Limitations

If the process crashes after DB commit yet before the handler runs, the event can be lost. For high durability requirements, use a transactional outbox.

### 24.3. Writing to the DB in after-commit

If an after-commit handler needs to perform further DB writes, it must open an appropriate new transaction. Do not assume the just-committed transaction is still active for new writes.

---

## 25. Callbacks and transaction boundaries

### 25.1. `RESOURCE_LOCAL`

```java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    em.persist(order);

    tx.commit();
} catch (RuntimeException failure) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw failure;
}
```

Callbacks can run along the persist/flush/commit path. Exceptions in callbacks may surface at commit.

### 25.2. JTA/Spring-managed transactions

Transactions are owned by the container/framework. Callbacks must not start/commit another transaction or call `getTransaction()` to manage the EntityManager.

### 25.3. PostLoad can occur on read paths

Do not assume every callback runs with the same security principal, on the same HTTP request thread, or inside a writable transaction. If logic requires an actor, pass it from the application service or use an audited integration with an explicit contract.

---

## 26. Bulk JPQL and native SQL do not pass through the same lifecycle

JPQL bulk update:

```java
int affected = em.createQuery(
    """
    UPDATE CatalogCategory c
    SET c.archived = true
    WHERE c.id IN :ids
    """
)
.setParameter("ids", ids)
.executeUpdate();
```

Does not automatically invoke `@PreUpdate`/`@PostUpdate` on each entity row as modifying managed instances does.

Native SQL:

```sql
UPDATE catalog_category
SET archived = TRUE
WHERE id = 10;
```

also does not automatically invoke JPA entity callbacks. Likewise, scripts, ETL jobs, or other JDBC services sit outside the lifecycle callback mechanism.

### 26.1. Consequences

- Do not rely on callbacks as the sole data integrity layer.
- Use DB constraints for invariants applicable to all writers.
- Design auditing/invalidation covering non-JPA write paths.
- Be aware the persistence context may become stale after bulk DML.

---

## 27. Testing lifecycle callbacks

An integration test suite should include:

### 27.1. Testing PrePersist

Create a Category with an unnormalized code, persist/commit, and reload in a fresh EntityManager. Verify basic field values are saved properly. Do not assume an IDENTITY ID is ready in PrePersist.

### 27.2. Testing PreUpdate

Load a managed entity, modify a basic field, flush/commit, and reload `updatedAt`. Also test a clean entity; do not assert PreUpdate must run when no SQL UPDATE is needed.

### 27.3. Testing PostLoad

Load the entity in a fresh context and verify the derived transient field. Then modify a basic field and check whether the derived value goes stale.

### 27.4. Testing rollback

Trigger a callback and then cause a constraint failure afterward, roll back, and read data with a fresh EM. Confirm external side effects are not treated as proof of transaction success.

### 27.5. Testing merge

Merge a detached instance, check the managed copy and what was actually saved. Do not assume the detached input receives the same callback state.

### 27.6. Testing bulk DML

Run a JPQL bulk UPDATE and verify invariants remain enforced by DB constraints; do not depend on per-row callback invocations.

### 27.7. Testing SQL/N+1

Query multiple entities with SQL instrumentation. A PostLoad callback must not open lazy associations causing query counts to grow unexpectedly.

### 27.8. Testing provider portability

If the project must run on both Hibernate and EclipseLink, test invocation and transaction semantics on both. Do not treat a unit test mocking `EntityManager` as proof of portable behavior.

---

## 28. Common pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| `@PreUpdate` didn't run after setter | Callbacks are not setter observers | Validate in domain/service |
| `@PostPersist` sent email for rolled-back record | PostPersist is not after-commit | Outbox/after-commit |
| Callback calls repository then flush errors | Nested persistence operations | Query in service |
| `@PostLoad` causes N+1 | Accessing lazy association | Projection/fetch plan |
| Null ID in PrePersist | IDENTITY not generated until INSERT | Choose suitable key strategy |
| Callback adds child causing unexpected cascade | Mutating relationship during provider processing | Assemble graph before persist |
| Callback modifies `@ManyToOne` | Relationship mutation | Domain method/service |
| Manually incrementing `@Version` causes optimistic errors | Provider owns version | Let JPA increment |
| Listener injects Repository yet still fails | Injection does not lift callback limits | Move DB operations to service |
| SecurityContext null in batch | Relies on request ThreadLocal | Pass actor explicitly |
| `updatedAt` unchanged on clean entity | PreUpdate only runs on UPDATE | Do not use as `last-viewed` |
| Native SQL bypasses validation | Does not invoke JPA callbacks | DB constraints |
| Bulk DELETE doesn't run per-entity PreRemove | Bulk DML bypasses lifecycle | Services/constraints |
| Exception appears only at commit | Deferred flush | Handle at transaction boundary |
| Retries send duplicate messages | Callback has external side effects | Outbox/idempotency |
| PostLoad derived total becomes stale | Not recomputed after setter | Derived getter/domain method |
| Listener has mutable shared state | Not stateless | Stateless listener |
| Parent-child callback order differs across providers | Relied on graph ordering | Domain/service orchestration |

---

## 29. Practice exercises

### Exercise 1. Normalizing code

`@PrePersist` trims/uppercases a String on the entity itself.

**Answer:** Usually within portable non-relationship state boundaries.

### Exercise 2. Auditing a new entity

`@PreUpdate` calls `em.persist(new AuditLog(...))`.

**Answer:** Should not be done. Use an application service or an auditing framework with proper integration.

### Exercise 3. PostLoad reading Customer

Callback calls `customer.getDisplayName()`.

**Answer:** Accesses another entity/lazy association. Use a DTO projection or service mapping.

### Exercise 4. Adding an OrderLine

`@PrePersist` adds an OrderLine to `Order.lines`.

**Answer:** Modifying relationships in callbacks should be avoided; build the graph before persist.

### Exercise 5. Filling `updatedAt`

`@PreUpdate` populates a basic timestamp.

**Answer:** Can be appropriate, though the callback is not guaranteed to run on a clean entity.

### Exercise 6. Publishing to Kafka from PostUpdate

**Answer:** Wrong transaction semantics; DB can roll back. Use a transactional outbox.

### Exercise 7. Generating `orderNumber` from IDENTITY ID

Done inside `@PrePersist`.

**Answer:** ID may not be generated yet. Choose a suitable database sequence or application key strategy.

### Exercise 8. Does PostPersist equal commit?

**Answer:** No. The transaction can roll back after PostPersist.

### Exercise 9. Callback throws `IllegalStateException`

**Answer:** The transaction may roll back; the exception may surface at flush/commit.

### Exercise 10. JPQL bulk UPDATE

Bulk update 1,000 rows; does PreUpdate run 1,000 times?

**Answer:** Not under per-entity managed lifecycle. Do not rely on callbacks for bulk DML integrity.

### Exercise 11. Incrementing `@Version`

Callback executes `version++`.

**Answer:** No. Version is the provider's responsibility.

### Exercise 12. Listener injecting Repository

**Answer:** Having injection capability does not make querying inside a callback portable.

### Exercise 13. Computing transient total in PostLoad

**Answer:** Can work for basic fields, yet the total may go stale if `quantity` changes after load.

### Exercise 14. Deleting a cloud file in PostRemove

**Answer:** Unsafe on DB rollback. Use an outbox/idempotent external cleanup.

### Exercise 15. Spring AFTER_COMMIT

Is `@TransactionalEventListener(AFTER_COMMIT)` a JPA callback?

**Answer:** No; that is a Spring transaction event mechanism.

### Exercise 16. JDBC script

A script updates the DB directly.

**Answer:** JPA callbacks do not run automatically. DB constraints and writer audit policies must cover it.

### Exercise 17. Querying in PreRemove

The service wants to know whether a Category has child Products.

**Answer:** Query in the service, rely on FK constraints and concurrency control; do not query inside callbacks.

### Exercise 18. ThreadLocal principal

Callback reads SecurityContext inside a background job.

**Answer:** Non-portable and unstable. Have the service pass the actor or use a verified auditing integration.

### Exercise 19. Parent/child callback order

**Answer:** Do not design cross-entity invariants depending on callback ordering across instances.

### Exercise 20. Logging in PostUpdate

**Answer:** Useful for debugging, yet not proof that commit succeeded.

---

## 30. Checklist when deciding to create a lifecycle callback

1. Does the logic only touch **non-relationship state of the entity itself**?
2. Is a callback truly needed, or is a domain method clearer?
3. Does it call `EntityManager` or query operations?
4. Does it call a repository indirectly?
5. Does it read another managed entity?
6. Does it initialize lazy associations?
7. Does it modify `@ManyToOne`/`@OneToMany` or collection membership?
8. Does it persist/remove another entity itself?
9. Does it call `flush`/`clear`/`refresh`/`merge` from the callback?
10. Does it rely on an IDENTITY ID inside PrePersist?
11. Does it rely on PreUpdate running on a clean entity?
12. Does it treat PostPersist/PostUpdate/PostRemove as after-commit?
13. Are there network/email/broker side effects?
14. Does it increment `@Version` manually?
15. Does it rely on the callback running exactly once?
16. Is there mutable shared state inside the listener?
17. Does it rely on unverified CDI/Spring injection?
18. Does it use ThreadLocal actor or transaction assumptions?
19. Is there validation before service/Bean Validation/DB constraints?
20. Are exceptions handled at the flush/commit boundary?
21. Do external writers or bulk DML bypass callbacks?
22. Are rollback, merge, and lazy loading tested?
23. Is an outbox or after-commit integration needed?
24. Is behavior tested on the production provider and DB?
25. Are any forced vendor-specific exceptions documented?

---

## 31. Layer selection diagram

```text
                 Entity needs lifecycle handling
                              |
                              v
                    Only basic state of
                    the entity itself?
                       /          \
                      No          Yes
                      |            |
                      v            v
              Application service  Modifies relationships?
                                     /         \
                                   Yes          No
                                    |            |
                                    v            v
                                 Service     Queries/EM/
                                             external side effects?
                                                /      \
                                              Yes       No
                                               |         |
                                               v         v
                                         Service/outbox Callback
                                                        may be suitable
                                                             |
                                                             v
                                                   Test flush/rollback/
                                                   provider behavior
```

If the goal is normalizing a String or filling a timestamp, a callback is often a reasonable extension point. If the goal is constructing object graphs, querying the DB, deciding business policies across multiple entities, or publishing notifications for committed transactions, use services, domain methods, events, or an outbox.

---

## 32. Summary

1. **Lifecycle callbacks are not application services** and should not orchestrate persistence operations.
2. **The portable boundary mainly permits modifying non-relationship state of the entity itself**.
3. **Avoid `EntityManager`/query/repository calls**, even when queries are hidden behind a service abstraction.
4. **Avoid accessing other entity instances, lazy loading, and relationship mutations**.
5. **PrePersist may run before an IDENTITY ID is assigned**.
6. **PreUpdate is not a field-change listener** and is not guaranteed to run on clean entities.
7. **PostPersist/PostUpdate/PostRemove are not after-commit hooks**; rollback can still happen.
8. **`@PostLoad` fits local derived state**, yet should not load associations, and derived fields can become stale after setters.
9. **`@Version` is managed by the JPA provider**, never arbitrarily incremented from callbacks.
10. **Validation must be layered**: service/domain, Bean Validation, and DB constraints.
11. **Bulk JPQL and native SQL do not guarantee per-entity callbacks**.
12. **Runtime exceptions can cause transactions to roll back**, and errors may surface only at flush/commit.
13. **Use application services for cross-entity operations, relationship construction, and locking**.
14. **Use a transactional outbox or after-commit integration for external side effects**, with proper idempotency and retries.
15. **Test directly against your active JPA provider**, covering dirty checking, rollback, merge, lazy loading, and SQL counts.

A trustworthy JPA callback is typically **small, local, query-free, and does not mutate graphs**. When coordination across multiple entities or external systems is needed, lifting that logic into application services and transaction-aware integrations not only improves portability, but prevents bugs that only appear during provider flushes, transaction commits, or rollbacks.
