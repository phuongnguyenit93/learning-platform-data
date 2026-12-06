# Modifying Properties of a Managed Entity in Hibernate

When an entity is in the **managed** state, Hibernate tracks its state within the **persistence context**. The developer only needs to make valid modifications to the Java object's properties; within an appropriate transaction, Hibernate can detect those changes and generate an `UPDATE` statement on flush without needing to call `update()` for each setter.

Example:

```java
@Transactional
public void renameCustomer(Long customerId, String newName) {
    Customer customer =
        entityManager.find(Customer.class, customerId);

    if (customer == null) {
        throw new NoSuchElementException("Customer not found");
    }

    customer.rename(newName);

    // No need for entityManager.persist(customer).
    // Hibernate will check for changes at flush time.
}
```

However, saying "Hibernate automatically saves every change" can be misleading if you overlook **managed state**, **transactions**, **dirty checking**, **flush timing**, **mapping rules**, and **concurrency**.

This lesson thoroughly explains modifying properties of a managed entity: changing simple values, mutating mutable values, updating relationships, collections, optimistic locking, SQL execution timing, and situations where Hibernate does not automatically synchronize, such as detached entities, bulk JPQL, or native SQL.

## 1. What Is a Managed Entity?

JPA/Hibernate distinguishes key states in the entity lifecycle:

| State | Meaning | Are Property Changes Tracked Automatically? |
|---|---|---|
| **New/transient** | Newly created Java object, not yet managed and not attached to the database | Not yet; when persisted, its state will be used for insert |
| **Managed/persistent** | Object belonging to an active persistence context | Yes, according to mapping and dirty checking mechanisms |
| **Detached** | Object that was previously managed but no longer belongs to the current persistence context | No; modifying a detached object does not automatically generate SQL |
| **Removed** | Entity still managed but marked for deletion | Hibernate executes deletion at flush; should no longer be treated as a normal record update |

```mermaid
stateDiagram-v2
    [*] --> New: new Entity()
    New --> Managed: persist()
    Managed --> Removed: remove()
    Removed --> [*]: flush / commit
    Managed --> Detached: detach(), clear(), close()
    Detached --> Managed: merge() returns managed object
    Managed --> Managed: modify property + dirty checking
    New --> [*]: not persisted
```

The diagram simplifies certain cases of `merge`, `remove`, and rollback; specific operations follow the JPA contract and the entity's state at call time.

An entity becomes managed when:

- Loaded by `entityManager.find(Entity.class, id)`.
- Returned in entity query results via JPQL, Criteria, or other valid queries.
- It is a new entity on which `entityManager.persist(entity)` is called inside the persistence context.
- It is the **managed instance returned by `merge`** when merging state from an appropriate detached/new entity.

### 1.1. The Persistence Context as Identity and State Manager

A persistence context tracks managed entities, typically accessed via `EntityManager` or Hibernate `Session`. For the same **entity type + identifier** within one context, Hibernate maintains a single managed instance at the identity map level.

```java
Customer first = entityManager.find(Customer.class, 42L);
Customer second = entityManager.find(Customer.class, 42L);

System.out.println(first == second); // true within the same context
```

As a result, Hibernate has a single centralized place to detect changes and avoid having two different managed objects representing the same row in the same context.

Key distinction: **an object still held in a Java variable does not mean the object is still managed**. After closing the `EntityManager`, calling `clear()`, or `detach(entity)`, the same object may still exist in memory, but it is no longer dirty-checked in the old context.

### 1.2. How to Know Whether an Entity Is Managed

JPA provides:

```java
boolean managed = entityManager.contains(customer);
```

`contains` returns `true` if that specific object is a managed entity of the current persistence context. It does not return true merely because another object has the same ID.

During debugging, an object freshly deserialized from an HTTP request or read from a cache outside the ORM **does not magically become a managed entity** just because it has an `id` matching a database row.

## 2. Foundational Example: Modifying Properties of a Managed Entity

Consider an order entity:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(name = "row_version", nullable = false)
    private long version;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status;

    @Column(name = "delivery_note", length = 500)
    private String deliveryNote;

    @Column(
        name = "total_amount",
        nullable = false,
        precision = 19,
        scale = 2
    )
    private BigDecimal totalAmount;

    protected PurchaseOrder() {
        // Constructor for Hibernate.
    }

    public PurchaseOrder(BigDecimal totalAmount) {
        if (totalAmount == null || totalAmount.signum() < 0) {
            throw new IllegalArgumentException("Invalid total");
        }
        this.totalAmount = totalAmount;
        this.status = OrderStatus.DRAFT;
    }

    public void changeDeliveryNote(String note) {
        if (note != null && note.length() > 500) {
            throw new IllegalArgumentException("Note is too long");
        }
        this.deliveryNote = note;
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only draft orders can be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }

    public Long getId() { return id; }
    public long getVersion() { return version; }
    public OrderStatus getStatus() { return status; }
    public String getDeliveryNote() { return deliveryNote; }
    public BigDecimal getTotalAmount() { return totalAmount; }
}
```

Enum:

```java
public enum OrderStatus {
    DRAFT, CONFIRMED, CANCELLED
}
```

A service performing modifications:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import java.util.NoSuchElementException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCommandService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void confirm(Long orderId, String deliveryNote) {
        PurchaseOrder order =
            entityManager.find(PurchaseOrder.class, orderId);

        if (order == null) {
            throw new NoSuchElementException("Order not found");
        }

        order.changeDeliveryNote(deliveryNote);
        order.confirm();

        // Do not call persist(order) or merge(order).
        // order is a managed entity in this transaction.
    }
}
```

General sequence:

1. `find` loads the record and places `PurchaseOrder` into the persistence context.
2. `changeDeliveryNote` and `confirm` make valid Java state changes.
3. Hibernate recognizes the new state at dirty checking time.
4. On flush, Hibernate can issue an `UPDATE` with the managed identifier and version.
5. The database validates constraints and updates the row; the transaction is committed only when it finishes successfully.

An illustrative SQL statement:

```sql
UPDATE purchase_orders
SET delivery_note = ?,
    status = ?,
    total_amount = ?,
    row_version = ?
WHERE id = ?
  AND row_version = ?;
```

This is only a **conceptual illustration** of the SQL; Hibernate may include more or fewer columns depending on mapping, `@DynamicUpdate`, writable fields, Dialect, and ORM version. Do not assume that a Java setter always produces one immediate `UPDATE` statement.

## 3. How Does Dirty Checking Work?

**Dirty checking** is the mechanism that determines which entity or attribute has changed compared to the state Hibernate knew previously, in order to synchronize with the database.

In the common snapshot-based mental model, when Hibernate loads a managed entity, the persistence context can retain its **original state**. On flush, Hibernate compares the current state against the original state according to each attribute's metadata.

```mermaid
sequenceDiagram
    participant A as Application
    participant PC as Persistence context
    participant H as Hibernate
    participant DB as Database

    A->>H: find(PurchaseOrder, 42)
    H->>DB: SELECT ...
    DB-->>H: status=DRAFT, version=3
    H->>PC: Managed entity and original state
    H-->>A: order (managed)
    A->>A: order.confirm()
    Note over A,PC: Java state changes immediately; DB not necessarily changed yet
    A->>H: flush / commit
    H->>PC: Check dirty state
    H->>DB: UPDATE ... WHERE id=42 AND version=3
    DB-->>H: Affected row count
    H->>PC: Synchronize version / saved state
    Note over A,DB: Commit completes only if transaction succeeds
```

### 3.1. From Snapshot to UPDATE

Consider an initial entity:

```text
ID:              42
status:          DRAFT
deliveryNote:    null
totalAmount:     800.00
version:         3
```

After calling business methods:

```text
ID:              42             (unchanged)
status:          CONFIRMED       (changed)
deliveryNote:    "Deliver during business hours" (changed)
totalAmount:     800.00         (unchanged)
version:         3              (managed by Hibernate)
```

At flush, Hibernate identifies writable changes per mapping, schedules SQL updates, and manages the version if the entity has `@Version`.

In practice, Hibernate may use **bytecode enhancement** to optimize change tracking instead of scanning and comparing every field in all cases. Regardless of internal strategy, the external principle remains: **managed state changes → Hibernate detects dirty → SQL is synchronized to the database**.

### 3.2. Does a Setter Have to Be Called for Detection?

Not necessarily. With field access, Hibernate can track changes directly via field state on flush; with property access, the framework uses the corresponding mapping rules. What matters is that the entity is managed, the field is mapped, and the change is recognized by the tracking mechanism.

Nevertheless, **modify state via business methods** rather than allowing every layer to assign fields directly. Methods such as `confirm()` preserve business invariants and avoid turning entities into uncontrolled bags of setters.

### 3.3. Reassigning the Same Value: Does It Issue an UPDATE?

You cannot conclude from "a method was called" that a SQL update will occur. For example:

```java
order.changeDeliveryNote(order.getDeliveryNote());
```

If the value equals the state Hibernate already knows and there is no other tracking or force-increment factor, the ORM can conclude the attribute is **not dirty** and omit an update just for the setter call. With bytecode enhancement or special mappings, dirty marking can behave differently; inspect actual SQL if behavior matters.

This is why callbacks such as `@PreUpdate` should not be relied upon to assume that calling any setter will definitely update a modification timestamp.

## 4. Managed Does Not Mean SQL Runs Immediately

Three points in time must be distinguished:

- **Modifying the Java object:** running `order.confirm()`; getters on the same object can immediately observe `CONFIRMED`.
- **Flush:** Hibernate synchronizes pending state with the database via the required SQL `INSERT`, `UPDATE`, `DELETE` statements.
- **Commit:** the transaction is confirmed successfully; changes become durable per the DBMS contract.

```java
order.confirm();

System.out.println(order.getStatus()); // CONFIRMED

entityManager.flush(); // Requests pushing pending SQL to the DB.

// The transaction is still open and can roll back.
```

### 4.1. Flush Is Not Commit

A successful flush operation can later be rolled back due to an exception or because the transaction is marked rollback-only. Do not treat reading entity state after flush as proof that data has been committed for other transactions to see.

```text
Java object dirty
      ↓
flush → UPDATE sent to DB
      ↓
database validates statement
      ↓
commit succeeds → changes confirmed
     or
rollback → database changes undone
```

Java objects after rollback do not automatically revert every field to its pre-transaction value. After a transaction failure, you usually need to handle the persistence context lifecycle properly and reload data in a new transaction if you want reliable state.

### 4.2. When Does Hibernate Auto-Flush?

Depending on flush mode, transaction, and query type, Hibernate can flush:

- Before transaction commit.
- Before a query if related changes need synchronization so the query sees appropriate data under the flush mode.
- When the application calls `entityManager.flush()`.
- When the framework decides a synchronization point aligns with the JPA/Hibernate contract.

JPA defines `FlushModeType.AUTO` and `COMMIT`. Hibernate has additional native modes when using the Session API. Do not infer that every SELECT flushes or that no SELECT ever flushes; behavior depends on the query, flush mode, and involved tables.

### 4.3. Example of Querying After Modification

```java
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class, 42L);

order.confirm();

Long confirmedCount = entityManager.createQuery(
    "select count(o) from PurchaseOrder o where o.status = :status",
    Long.class
)
.setParameter("status", OrderStatus.CONFIRMED)
.getSingleResult();
```

With AUTO flush mode in a normal transaction, Hibernate/JPA must account for unflushed changes so the query reflects state as required. Yet exactly when the ORM sends `UPDATE` before `SELECT` depends on the specific Hibernate release and configuration. If the application requires a guaranteed SQL point before a DB-dependent step, `flush()` is the explicit choice.

### 4.4. Do Not Call flush After Every Setter

```java
// Usually avoid:
order.changeDeliveryNote("A");
entityManager.flush();

order.changeDeliveryNote("B");
entityManager.flush();

order.confirm();
entityManager.flush();
```

Doing so can create unnecessary SQL round-trips, reduce batching opportunities, and trigger constraint errors earlier than needed. In most short transactions, modifying the needed fields and letting the ORM flush once at the right time is cleaner.

Only call flush explicitly if you need DB results immediately within the transaction, want to validate constraints before another step, need DB-generated values, or intentionally control SQL boundaries.

## 5. Why a Managed Entity Does Not Need persist, merge, or save Again

### 5.1. persist Is for New Entities

```java
PurchaseOrder order = new PurchaseOrder(
    new BigDecimal("250.00"));

entityManager.persist(order);
```

`persist` transitions a suitable new entity into the managed state and prepares an insert. It is **not** an operation to "save all edited fields of a managed entity" like a document save command.

After `persist`, while the object remains managed, modifying additional valid fields before flush can affect the corresponding SQL insert/update. IDENTITY may cause an early insert to obtain the ID; do not assume persist is always completely SQL-free.

### 5.2. merge Is for Copying State into a Managed Instance

Example:

```java
PurchaseOrder detached = obtainDetachedOrder();

PurchaseOrder managed =
    entityManager.merge(detached);

// managed is the instance to use going forward;
// detached does not become managed just from being merged.
```

`merge` copies the state of the input object into a suitable managed instance and returns the managed instance. It may query and trigger other operations according to the graph/cascades. Do not use it as a default measure for already-managed objects.

In particular, **do not directly merge an entity deserialized from an HTTP request** and treat every field in the request as valid state. Omitted fields, forged IDs/versions, nested relationships, and sensitive fields can create unintended overwrite risks.

A safe design is typically:

```java
@Transactional
public void changeNote(Long id, String note) {
    PurchaseOrder managed =
        entityManager.find(PurchaseOrder.class, id);

    if (managed == null) {
        throw new NoSuchElementException("Not found");
    }

    managed.changeDeliveryNote(note);
}
```

The application service loads the real entity, checks permissions, and invokes business methods for permitted fields.

### 5.3. Repository save Is a Different Abstraction

In Spring Data JPA, `repository.save(entity)` is a convenience API that typically executes `persist` or `merge` based on the framework's new-entity detection. It is **not required** for Hibernate to dirty-check an entity that is already managed within a transaction.

```java
@Transactional
public void rename(Long id, String newName) {
    Customer customer = customerRepository.findById(id)
        .orElseThrow();

    customer.rename(newName);

    // Calling customerRepository.save(customer) is not required
    // just to flush changes on a managed entity.
}
```

Some codebases still call `save` to follow repository conventions, but you should understand its real behavior rather than treating it as a prerequisite for dirty checking.

## 6. How Property Types Affect Change Detection

### 6.1. Simple Properties and Immutable Values

Types such as `String`, `Integer`, `Long`, `UUID`, `BigDecimal`, and many `java.time` types are not mutated in place. When changing them, applications assign a new value:

```java
order.changeDeliveryNote("Call before delivery");

// With BigDecimal:
BigDecimal previous = new BigDecimal("100.00");
BigDecimal next = previous.add(new BigDecimal("20.00"));
// previous is still 100.00
```

Hibernate can compare the new state with the old state according to the Java type mapping.

### 6.2. Mutable Values: Same Reference, Changing Contents

A `Date`, `byte[]`, map, or mutable JSON object can change contents while the entity still points to the same instance.

```java
Date current = appointment.getScheduledAt();

current.setTime(current.getTime() + 3_600_000L);

// The scheduledAt field may still point to the same Date object.
```

Hibernate uses type metadata, snapshot/mutability strategies, and tracking mechanisms to detect changes. For built-in basic types, the ORM usually has suitable strategies. However, with converters or custom JSON types, **incorrectly marking a mutable type as immutable** or taking shallow snapshots can cause Hibernate to miss internal mutations.

Aliasing example:

```java
List<String> current = new ArrayList<>(List.of("EMAIL"));
List<String> wrongSnapshot = current; // Same reference.

current.add("SMS");

System.out.println(wrongSnapshot); // [EMAIL, SMS]
System.out.println(wrongSnapshot.equals(current)); // true
```

If the comparison snapshot shares the same reference as the mutable object, the "old" copy mutates along with it. For custom basic types, check `JavaType`, `MutabilityPlan`, deep copy, and equality appropriately. Bytecode enhancement tracking field assignments does not necessarily catch every nested mutation.

**Distinction:** a `List` stored as a Java basic value in **a single JSON column** is not the same as a `@OneToMany` collection managed by Hibernate via a collection wrapper and relational rows.

### 6.3. Embedded Values

`@Embeddable` is a group of value properties inside the owning entity's mapping:

```java
@Embeddable
public class ShippingAddress {
    @Column(name = "ship_city")
    private String city;

    @Column(name = "ship_street")
    private String street;

    protected ShippingAddress() {}

    public ShippingAddress(String city, String street) {
        this.city = Objects.requireNonNull(city);
        this.street = Objects.requireNonNull(street);
    }

    public String getCity() { return city; }
    public String getStreet() { return street; }
}

@Entity
public class Shipment {
    @Id
    private Long id;

    @Embedded
    private ShippingAddress destination;

    public void redirect(String city, String street) {
        destination = new ShippingAddress(city, street);
    }
}
```

Replacing the entire embeddable with a new value object makes intent explicit. In mappings that allow mutating an embeddable in place, dirty checking also depends on access strategy, component mutability, and Hibernate version. For value objects, a replace-on-write design is usually easier to reason about to avoid aliasing.

## 7. Modifying @ManyToOne and @OneToOne Relationships of a Managed Entity

For entity relationships, what needs control is not just a Java reference, but also **the owning side of the relationship** and the database foreign key.

### 7.1. @ManyToOne: Changing the Owning Side

```java
@Entity
@Table(name = "employees")
public class Employee {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "department_id", nullable = false)
    private Department department;

    public void moveTo(Department next) {
        this.department = Objects.requireNonNull(next);
    }
}
```

If `Employee` is managed and `department` changes to a valid managed `Department`, Hibernate can update the foreign key `employees.department_id` on flush.

```java
Employee employee =
    entityManager.find(Employee.class, employeeId);

Department next =
    entityManager.find(Department.class, nextDepartmentId);

employee.moveTo(next);
```

The SQL involving the FK is determined by **the owning side**. In a bidirectional mapping, if `Department` also has an `employees` collection, the application should synchronize the object graph on both sides via helper methods so RAM does not become inconsistent, even though the FK is written from the `Employee` side.

### 7.2. @OneToOne Requires Knowing the Owning Side

```java
// One side:
@OneToOne
@JoinColumn(name = "profile_id")
private Profile profile;

// Inverse side:
@OneToOne(mappedBy = "profile")
private Account account;
```

Modifying only the `account` field on the inverse side does not guarantee Hibernate updates the FK. You must update the owning side and keep both sides consistent in bidirectional relationships. Do not assume field-level dirty checking overrides owning-side rules in JPA mappings.

### 7.3. Do Not Arbitrarily Assign a Detached Entity as Managed

A manually constructed object holding only an ID:

```java
Department placeholder = new Department();
// Suppose id is assigned manually and passed into employee.
employee.moveTo(placeholder);
```

may lack a valid lifecycle; Hibernate can hit a transient reference error or inappropriate cascade semantics. In application services, usually load the target entity via `find`, or obtain a managed reference via `getReference` deliberately after considering missing-ID errors.

Do not treat an entity deserialized from a request as a reliable managed target.

## 8. Modifying Managed Collections

`@OneToMany`, `@ManyToMany`, and `@ElementCollection` have specific rules. Hibernate typically uses a **persistent collection wrapper** to track additions/removals and can generate SQL for join tables, FKs, or element collection tables.

### 8.1. Use Helpers Instead of Modifying Only One Side

Example where `Department` holds an inverse collection:

```java
@Entity
public class Department {
    @Id
    private Long id;

    @OneToMany(mappedBy = "department")
    private Set<Employee> employees = new HashSet<>();

    public Set<Employee> getEmployees() {
        return Collections.unmodifiableSet(employees);
    }

    void addReference(Employee employee) {
        employees.add(employee);
    }

    void removeReference(Employee employee) {
        employees.remove(employee);
    }
}
```

`Employee` coordinates moving departments:

```java
public void moveTo(Department next) {
    Objects.requireNonNull(next);

    if (department == next) {
        return;
    }

    Department old = department;

    if (old != null) {
        old.removeReference(this);
    }

    department = next;
    next.addReference(this);
}
```

This keeps both Java sides consistent. SQL updating `department_id` still depends on `Employee.department` as the owning side. Do not treat calling `department.getEmployees().add(e)` on the inverse collection as sufficient to change the foreign key.

This example assumes `Department` and `Employee` have valid mappings, belong to the same persistence context, and entity equality is compatible with `Set`. If an entity's `hashCode` depends on an ID generated after persist, be very careful because `HashSet.remove` can fail when the hash changes.

### 8.2. Replacing the Entire Collection Reference Can Cause Problems

```java
// Error-prone on a collection managed by Hibernate:
this.lineItems = new ArrayList<>(incomingItems);
```

With orphan removal, cascades, or persistent collection wrappers, replacing the reference with a brand-new Java collection can make it difficult for Hibernate to track the lifecycle, lose relationships, or throw an error stating the collection is no longer referenced by the owning entity.

Depending on the mapping, the better approach is to modify **the contents of the managed collection** via domain helpers:

```java
public void addItem(OrderLine line) {
    lineItems.add(line);
    line.setOrder(this);
}

public void removeItem(OrderLine line) {
    lineItems.remove(line);
    line.setOrder(null);
}
```

Use this helper style only if ownership rules and nullable FK/orphan removal permit it. With inverse collections, updating the owning side remains essential. With large collections, each operation can trigger queries/lazy initialization; measure SQL counts instead of assuming every collection operation is free.

### 8.3. orphanRemoval Is Not Just a Field Update

`@OneToMany(orphanRemoval = true)` describes child entity lifecycle: when a child is removed from its owning association, Hibernate can delete the child row on flush rather than merely clearing the FK. This is an important business decision.

Do not enable `orphanRemoval=true` when the child entity has an independent lifecycle or must be transferred to another parent without being deleted.

## 9. Properties Not Updated by Hibernate Like Normal Fields

### 9.1. @Column(updatable = false)

```java
@Column(name = "created_at", updatable = false)
private Instant createdAt;
```

In SQL UPDATE statements generated by Hibernate per the mapping, this column is excluded from writes. Modifying `createdAt` in RAM does not make the mapping allow updating the column; the object can diverge from database data until reloaded.

`updatable=false` does not make the entire entity immutable: other fields are still dirty-checked and updated.

### 9.2. @Immutable on an Entity

Hibernate provides `org.hibernate.annotations.Immutable`:

```java
@Entity
@Immutable
@Table(name = "audit_events")
public class AuditEvent {
    @Id
    private Long id;

    private String eventType;
}
```

Hibernate treats this entity as immutable for state-update tracking. Modifying Java fields of a managed entity does not mean the ORM will update the record like a writable entity. This pattern suits history tables/read-only models, not as a fix for dirty checking issues.

`@Immutable` does not forbid all `DELETE` statements or native SQL in the database, does not protect against other writers, and does not replace read-only DB permissions when immutability must be guaranteed.

### 9.3. Read-Only Session and @Transactional(readOnly = true)

Hibernate `Session` can place an entity into read-only mode:

```java
Session session = entityManager.unwrap(Session.class);
PurchaseOrder order = session.find(PurchaseOrder.class, orderId);

session.setReadOnly(order, true);
```

This mode changes how Hibernate tracks/updates that entity within the appropriate Session; it is not a persistent annotation on the entity class.

Spring's `@Transactional(readOnly = true)` is a hint/optimization passed through the transaction manager/ORM/driver, **not a guarantee that every kind of write command is impossible**. If a business operation needs to modify entities, use a read-write transaction and appropriate permissions.

### 9.4. @Formula, Generated Fields, and Database-Owned Columns

A `@Formula` field or computed/generated column is not a value the application freely writes. If a column is populated by the database via defaults/triggers, use a read-only mapping and `@Generated` or `refresh` when you need to read it back at the right time.

Do not expect a Java setter on a formula-backed getter to make the DB update a derived column in the ordinary way.

## 10. How Does @DynamicUpdate Relate?

By default, Hibernate can use a relatively fixed SQL UPDATE shape per entity type assigning many updatable columns, not necessarily only those that just changed. In Hibernate, `@DynamicUpdate` allows generating SQL containing only the columns needing updates based on dirty state:

```java
import org.hibernate.annotations.DynamicUpdate;

@Entity
@DynamicUpdate
@Table(name = "purchase_orders")
public class PurchaseOrder {
    // ... mapped fields ...
}
```

For example, if only `deliveryNote` is modified, illustrative SQL is:

```sql
UPDATE purchase_orders
SET delivery_note = ?, row_version = ?
WHERE id = ? AND row_version = ?;
```

Potential benefits include updating fewer columns, especially on wide tables or when the DB has triggers/logic sensitive to updated columns. However, there are trade-offs:

- Hibernate must generate SQL variants according to the dirty field set.
- Varying SQL shapes can reduce prepared statement reuse and batching in some workloads.
- If dirty checking for a mutable custom type is misconfigured, `@DynamicUpdate` will not magically detect missed changes.
- Updates still obey `@Version`, optimistic locking, column writability, and lifecycle per mapping.
- Do not enable it by default on every entity without measuring SQL, column counts, performance, and actual need.

**`@DynamicUpdate` is a SQL rendering optimization after dirty fields are known, not a prerequisite for Hibernate dirty checking to work.**

## 11. @Version and Concurrent Modifications

A managed entity can be modified by multiple transactions. Dirty checking only says "this transaction's object differs from its initial state"; it does not itself guarantee another transaction hasn't modified the same record.

### 11.1. Optimistic Locking

```java
@Version
@Column(name = "row_version")
private long version;
```

When updating, Hibernate can add a version predicate:

```sql
UPDATE purchase_orders
SET status = ?, row_version = ?
WHERE id = ?
  AND row_version = ?;
```

If transactions T1 and T2 both read version 4:

```text
T1: reads order(version=4, status=DRAFT)
T2: reads order(version=4, status=DRAFT)
T1: confirm → flush/commit, version becomes 5
T2: confirm → UPDATE WHERE version=4, no longer matches
T2: receives optimistic locking error per provider/framework
```

This helps prevent **lost updates** at the entity/version level. Depending on API and provider, the error may be `OptimisticLockException` or a framework-translated exception.

### 11.2. Do Not Manually Edit @Version

`@Version` is managed by the ORM. Do not expose a public setter for users to alter the version or increment `version++` manually. If force-incrementing a version is needed, Hibernate/JPA provides appropriate lock APIs in certain contexts; you must understand their semantics and transactions.

### 11.3. @Version Does Not Replace All Constraints

For example, two different customers both registering the same unique booking code. `@Version` on each entity does not prevent them from picking the same code; you need a database unique constraint and conflict handling. Similarly, multi-row inventory rules require appropriate transactions/isolation or locking; per-entity dirty checking alone is insufficient.

### 11.4. Avoid Long-Running Transactions

Keeping a managed entity open while a user edits for minutes increases stale state risk, optimistic conflicts, and persistence context overhead. For web applications, generally keep transactions short per business unit of work and pass version in the API when handling long-lived UI edit flows.

## 12. Lifecycle Callbacks When an Entity Changes

JPA supports callbacks such as `@PreUpdate` and `@PostUpdate`:

```java
@PreUpdate
void beforeUpdate() {
    updatedAt = Instant.now();
}
```

Callbacks run within the ORM's update lifecycle, not every time a setter executes. If an entity is not determined to be dirty or no SQL update occurs for that situation, do not rely on the callback definitely running.

For common audit fields, you can use a mapped superclass containing callbacks; however, do not overlook write paths outside the entity lifecycle:

- Bulk JPQL/HQL updates.
- Direct native SQL/JDBC.
- Other services writing to the database.
- Database triggers or post-processing jobs.

Hibernate provides `@UpdateTimestamp`, allowing you to choose an appropriate timestamp generation mechanism rather than manually assigning in callbacks. Do not stack multiple timestamp sources unintentionally.

### 12.1. Callbacks Are Not a Place to Freely Access Repositories

Within callbacks, avoid arbitrarily running queries/flushes or communicating with external systems not guaranteed by the JPA lifecycle. Place complex business behavior in domain methods/application services where transactions, permissions, and errors are explicitly controlled.

### 12.2. Flush Can Surface Errors Late

For example, a business method sets a non-null field to null:

```java
order.setRequiredCode(null); // Assuming mapping permits calling this setter.

// Constraint error may only surface at flush/commit.
```

Domain/service validation should reject early, while database constraints serve as the final safeguard. Do not rely solely on setter execution to assert transaction success.

## 13. Bulk JPQL/HQL and Native SQL Do Not Track Managed Entities Normally

### 13.1. Bulk Updates Bypass Per-Object Dirty Checking

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

int affected = entityManager.createQuery(
    """
    update PurchaseOrder o
    set o.status = :confirmed
    where o.status = :draft
    """
)
.setParameter("confirmed", OrderStatus.CONFIRMED)
.setParameter("draft", OrderStatus.DRAFT)
.executeUpdate();
```

This is a bulk query operating directly on database rows; it is not equivalent to iterating over each managed entity and calling `order.confirm()`. Therefore:

- Domain methods/validations on individual entities are not invoked.
- Corresponding per-entity lifecycle callbacks do not run like normal dirty-checking operations.
- Entities already managed in the persistence context may continue holding stale state.
- Optimistic locking/version does not automatically share the same semantics as normal updates unless the query handles version intentionally.
- Cache invalidation and pending unflushed operations must be considered.

For instance, `order.getStatus()` might still return `DRAFT` after the bulk update because the loaded object has not been refreshed.

If you need to read the fresh state:

```java
entityManager.flush();     // Synchronize pending ORM work appropriately.
entityManager.clear();     // Detach managed entities from the context.

PurchaseOrder reloaded =
    entityManager.find(PurchaseOrder.class, orderId);
```

`clear()` affects the **entire** persistence context and can discard unflushed changes if called at the wrong time. When only a single entity needs refreshing, `refresh(entity)` can be used per appropriate semantics.

### 13.2. Native SQL or External JDBC

A statement like:

```java
entityManager.createNativeQuery(
    "update purchase_orders set delivery_note = ? where id = ?")
    .setParameter(1, "Delivered")
    .setParameter(2, orderId)
    .executeUpdate();
```

can change the DB, yet a previously loaded managed `PurchaseOrder` **does not automatically update its fields** in RAM. Hibernate has no mechanism to instantaneously synchronize every object with arbitrary SQL.

If mixing ORM updates and native SQL in the same transaction, understand flush ordering, versions, and "last writer wins"; otherwise, a subsequent flush could accidentally write stale values over columns modified by native SQL.

### 13.3. Native SQL Is Not a Shortcut Around Business Logic

Use bulk/native operations only when the problem genuinely requires their performance and semantics. An operation such as confirming an order usually requires domain invariants and optimistic locking; if moved to bulk SQL, those checks must be redesigned into the query/transaction.

## 14. refresh, clear, detach: When Java Changes Are Lost or Stop Being Tracked

### 14.1. refresh Reloads Database State

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

order.changeDeliveryNote("Not sent yet");

// If refreshed immediately:
entityManager.refresh(order);
```

`refresh` can **overwrite unflushed changes** with the state currently in the database. This is crucial: do not use refresh as a "save" for a managed entity.

If you have just updated the database through an operation requiring SQL first and then want to reload DB-generated fields, the flow can be:

```java
order.changeDeliveryNote("Deliver Monday morning");
entityManager.flush();
entityManager.refresh(order);
```

However, if Hibernate already synchronizes generated fields automatically, refresh may be an unnecessary query. Identify clearly why a re-read is needed.

### 14.2. detach Stops Tracking a Specific Object

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

entityManager.detach(order);
order.changeDeliveryNote("Changed in memory only");
```

After `detach`, modifications on `order` are not tracked by the old persistence context. When changes need to be saved, the safe option is usually reloading the managed entity and applying a new authorized command, or using `merge` when genuinely appropriate and graph merge rules are understood.

### 14.3. clear Detaches All Managed Entities

```java
entityManager.clear();
```

`clear()` turns all managed entities in the persistence context into detached objects. If there were unflushed changes beforehand, they may **not be synchronized to the database**. Understand the current flow before calling it; usually flush changes intended to be saved before clearing.

### 14.4. close or Transaction Ending

With a transaction-scoped entity manager, once the transaction/context ends and objects leave the context, modifying objects outside the transaction does not automatically emit SQL. In some architectures such as extended persistence contexts or Open Session in View, context closing timing differs; do not rely on such mechanisms to stretch write transactions.

## 15. Read-Only Transactions Are Unsuitable for Write Use Cases

```java
@Transactional(readOnly = true)
public void confirm(Long id) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);

    order.confirm();
}
```

This code is contradictory in intent: a write business operation declared read-only. Spring may optimize the flush mode through Hibernate integration; thus dirty changes may not be flushed as expected. Conversely, `readOnly=true` is a hint in many setups, **not a guaranteed mechanism blocking DML on every DBMS**.

Rule:

- Read use cases: use read-only transactions and projections/DTOs where appropriate.
- Write use cases: use read-write transactions, managed entities, and domain methods.
- If writes must be forbidden at the DB layer: use database permissions, DB transaction modes, or corresponding connection architectures.

A method without `@Transactional` running inside a caller-opened transaction can still have managed entities; conversely, a closed entity manager or detached object is not automatically tracked. Understand your framework's actual transaction boundaries.

## 16. Database-Generated Attributes and When to Read Them Back

Not every field is assigned by Java before flush. The database may use:

- `DEFAULT CURRENT_TIMESTAMP` for creation time.
- Triggers to update `updated_at`.
- Generated/computed columns for totals or derived values.
- Identity/sequence for IDs.

If the DB generates a field on `INSERT` or `UPDATE`, Hibernate needs matching metadata to know how to read the value back. In Hibernate, `@Generated` mappings for insert/update or `@CreationTimestamp`/`@UpdateTimestamp` can handle respective cases depending on the time source and version.

Example:

```java
@Generated(event = {
    EventType.INSERT,
    EventType.UPDATE
})
@Column(name = "updated_at",
        insertable = false, updatable = false)
private Instant updatedAt;
```

This assumes **the database actually has a default/trigger** populating `updated_at`. The annotation does not automatically create trigger logic in production schemas. When an update driven by dirty checking runs and generated values are synchronized, Hibernate can read the field back via SQL returning capabilities or an extra SELECT depending on Dialect.

Calling `order.setUpdatedAt(...)` on a DB-owned/read-only field does not make the database automatically use that value. For these fields, distinguish **Java-managed changes** from **database-generated changes**.

## 17. Performance Scenarios Related to Dirty Checking

### 17.1. Overly Large Persistence Context

Holding tens of thousands of managed entities in a single long transaction can consume significant memory and dirty-check scan time. For instance, reading data for export without modifying it usually does not require managing all entities as writable objects; consider projections, pagination, scroll/streaming, and appropriate read-only modes.

### 17.2. N+1 Is Not Directly Caused by Dirty Checking

Calling lazy relationship getters inside a loop can emit many SQL SELECTs:

```java
for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

If each `customer` is unloaded, there is a risk of N+1 queries. This is a fetch-plan issue, not because `order` was dirty. Choose DTO projections, join fetch, or entity graphs per read use case rather than turning every relationship to `EAGER`.

### 17.3. Updating All Columns Is Not Necessarily a Bug

Hibernate can use a SQL UPDATE with many columns to keep the SQL shape stable; that does not prove every column was modified in Java. If a table has very wide columns, special triggers, or sparse update rates, evaluate `@DynamicUpdate` with measurements. Distinguish the number of **dirty entities** from the number of **columns listed** in each SQL statement.

### 17.4. Deep Copying Custom Mutable Types

For a JSON attribute containing a large object graph, Hibernate may need snapshots/deep copies to detect changes. Immutable structures or replace-on-write can reduce aliasing risk, yet you must not misdeclare mutability just to save CPU. Lost updates due to faulty snapshots are more serious than an unmeasured optimization.

### 17.5. Continuous Flushing Inside a Loop

```java
for (Long id : orderIds) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);

    order.changeDeliveryNote("Batch update");
    entityManager.flush();
}
```

Flushing after every row can reduce batching and increase round-trips. In high-volume processing, you can process in reasonable batches with flush/clear aligned with transaction policy, while accounting for entity detachment effects, exceptions, versions, retries, and memory.

If the task is simply a uniform transformation over millions of records, bulk SQL can be more efficient, at the cost of explicitly managing lifecycle, caching, and optimistic locking.

## 18. Integration Example: Modifying a Managed Entity and Verifying Actual Data

Suppose an integration test runs in a transaction and the database already has a `PurchaseOrder` in `DRAFT` status:

```java
@Test
@Transactional
void managedChangesAreFlushed() {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, orderId);

    assertNotNull(order);
    assertTrue(entityManager.contains(order));

    order.changeDeliveryNote("Afternoon delivery");
    order.confirm();

    // SQL may not have been sent yet.
    assertEquals(OrderStatus.CONFIRMED, order.getStatus());

    entityManager.flush();

    // clear evicts managed instances, forcing the next find
    // to reload within the persistence context.
    entityManager.clear();

    PurchaseOrder reloaded =
        entityManager.find(PurchaseOrder.class, orderId);

    assertEquals(
        OrderStatus.CONFIRMED,
        reloaded.getStatus()
    );
    assertEquals(
        "Afternoon delivery",
        reloaded.getDeliveryNote()
    );
}
```

This snippet illustrates JUnit assertions; it assumes fixtures exist, a transaction is open, and `EntityManager` is injected. Some test frameworks roll back test transactions by default at the end of the test, so the test above proves data synchronized within the transaction on flush/reload, **not that the transaction committed**.

### 18.1. No-Change Scenario

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

order.changeDeliveryNote(order.getDeliveryNote());
entityManager.flush();
```

A real test can observe the count of SQL UPDATEs rather than only checking getters; do not treat calling a method as proof an update occurred.

### 18.2. Detached Does Not Auto-Update

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

entityManager.detach(order);
assertFalse(entityManager.contains(order));

order.changeDeliveryNote("Detached");
entityManager.flush();

// No UPDATE expected from the detached modification above.
```

### 18.3. Bulk Update Leaves Managed Objects Stale

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

entityManager.createQuery(
    """
    update PurchaseOrder o
       set o.deliveryNote = :note
     where o.id = :id
    """
)
.setParameter("note", "Updated via JPQL")
.setParameter("id", orderId)
.executeUpdate();

// order.getDeliveryNote() may still hold the old value.
entityManager.refresh(order);

assertEquals(
    "Updated via JPQL",
    order.getDeliveryNote()
);
```

When integrating bulk DML alongside managed entities, consider flushing pending changes before bulk operations and matching version/concurrency semantics. Do not call refresh blindly when the entity still has valid unflushed changes, as they could be overwritten.

## 19. Common Misconceptions

### "Calling a setter makes Hibernate immediately UPDATE"

No. Setters usually mutate Java state. SQL is scheduled/emitted at appropriate flush points. Transactions can still roll back after flush.

### "An entity with an ID must be managed"

No. Detached or manually instantiated objects can have an ID without being inside the persistence context. Use `entityManager.contains` to check a specific object.

### "To save a modified entity you must call persist/merge/save"

For **managed entities in a transaction**, dirty checking can synchronize directly on flush; there is no need to call persist/merge for every change. `persist` is for new entities; `merge` copies detached state into a managed instance.

### "Only scalar value changes are tracked"

No. Hibernate can track associations, collections, and mutable values per mappings and mutability plans. However, you must respect owning sides of relationships and avoid broken custom value copy/equality implementations.

### "Removing an item from an inverse collection always deletes the child row"

Not by default. FK updates, join tables, cascades, and orphan removal depend on mappings. Modifying an inverse collection is not necessarily equivalent to operating on the owning side.

### "Enabling @DynamicUpdate enables dirty checking"

No. Dirty checking is the change detection mechanism; `@DynamicUpdate` alters the SQL shape based on detected dirty fields.

### "@Column(updatable=false) makes the entire entity read-only"

No. Only that field/column is omitted from Hibernate's UPDATE per mapping; other fields can still update.

### "@Immutable protects the DB from all UPDATE/DELETE statements"

No. It changes how Hibernate tracks entity updates; it does not replace DB permissions, native SQL, or all delete operations.

### "@Transactional(readOnly=true) is fine if there is only one setter"

If it is a write business operation, a read-only transaction sends the wrong signal and can alter flush behavior. Use a read-write transaction and proper authorization.

### "Successful flush means committed"

No. Flush only synchronizes SQL inside the transaction, whereas commit can still fail or roll back.

### "Calling find again always gets data just modified by SQL outside the ORM"

Within the same persistence context, `find` typically returns the existing managed instance. When bulk/native SQL alters the DB, refresh/clear and transaction isolation must be considered.

### "@Version solves all concurrency conflicts"

No. Version supports entity-level optimistic locking. Unique constraints, cross-table rules, inventory invariants, and transaction isolation still require dedicated design.

### "@PreUpdate callback runs after every setter"

No. Callbacks are tied to the update lifecycle at flush, not setter events. Without a SQL update, update callbacks do not necessarily run.

### "Hibernate can roll back Java objects to their old state"

After rollback, Java objects can still hold assigned values. Do not reuse entities/contexts after a failed transaction without managing the lifecycle and reloading data properly.

## 20. Safe Workflow for Modifying a Managed Entity

A suitable pattern for an application service:

1. **Open a read-write transaction** at the business boundary.
2. **Verify identity and access rights** of the caller; do not use an ID from a request without checking authorization.
3. **Load the managed entity** from `EntityManager`/repository and handle the missing case.
4. **Call domain methods** such as `confirm()`, `rename()`, `moveTo()`; methods enforce invariants and update permitted fields.
5. **Maintain both sides of relationships** if bidirectional, and modify entities/collections only according to mapping-supported lifecycles.
6. **Let Hibernate dirty-check/flush** at the appropriate transaction point. Call `flush` explicitly only when genuinely needed.
7. **Rely on @Version/constraints/transaction isolation** to handle concurrent updates; design clear error responses or safe retries where appropriate.
8. **Do not mix bulk/native SQL** with managed objects without resolving stale state, versions, and flush order.
9. **End the transaction**, handle commit failures, and do not assume objects stay managed in subsequent requests.
10. **Observe SQL and reload when verifying**, rather than guessing from setters alone.

A consolidated service example:

```java
@Service
public class OrderManagementService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void confirmOrder(Long orderId, String note) {
        PurchaseOrder order =
            entityManager.find(PurchaseOrder.class, orderId);

        if (order == null) {
            throw new NoSuchElementException(
                "Order does not exist");
        }

        // Authorization placed at the appropriate service/security layer.

        order.changeDeliveryNote(note);
        order.confirm();

        // Hibernate automatically tracks managed state.
        // SQL is synchronized at appropriate flush/commit.
    }
}
```

This design avoids turning persistence code into a meaningless chain of `save` calls; every major change goes through business methods, while Hibernate handles state synchronization according to the mapping.

## 21. Conclusion

When an entity is in the **managed** state, Hibernate keeps it in the persistence context and can detect property changes through **dirty checking**. Applications do not have to call `persist` or `merge` after every field edit. Yet changes in **Java objects** and changes **executed/committed in the database** are separate stages: SQL is typically issued on flush, and transactions can still roll back.

Correctness also depends on property types, relationship ownership, collection management, read-only columns, generated values, `@Version`, and transaction state. For detached entities, bulk/native SQL, or custom mutable values, you cannot simply rely on "Hibernate saves everything automatically" while ignoring the underlying mechanics.

A practical rule to apply immediately: **load the managed entity within a transaction, modify it through domain methods, let Hibernate synchronize on flush, and enforce consistency with database constraints and proper transaction policies**.

### References

- [Hibernate ORM User Guide](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html) — persistence context, entity states, dirty checking, flush, bytecode enhancement, locking, and bulk queries.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — contract of `EntityManager`, `persist`, `merge`, `flush`, `refresh`, and lifecycle.
- [Hibernate ORM Javadocs](https://docs.jboss.org/hibernate/orm/current/javadocs/) — `@DynamicUpdate`, `@Immutable`, `@Generated` annotations, and Session APIs.
- [Spring Framework Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — semantics of transaction boundaries and `@Transactional`.

When implementing, cross-reference examples against your project's actual Hibernate/Jakarta Persistence version, Spring Framework version, and database management system.
