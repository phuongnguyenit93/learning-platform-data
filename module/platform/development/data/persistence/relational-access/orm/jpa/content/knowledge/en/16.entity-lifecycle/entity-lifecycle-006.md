# Distinguishing the Source Object and the Return Object from merge

> **Topic:** Data Persistence – Relational Access, ORM, JPA  
> **Knowledge Group:** Entity Lifecycle

A common misconception when using JPA is assuming that **EntityManager.merge(entity)** turns the passed-in object itself into a managed entity. In reality, **merge copies the state of the source object into a managed object in the persistence context**, and then **returns that managed object**.

~~~java
Customer source = ...; // A detached entity from a previous transaction.

Customer managed = entityManager.merge(source);

System.out.println(entityManager.contains(source));  // false.
System.out.println(entityManager.contains(managed)); // true.
System.out.println(source == managed);                // false.
~~~

For a **detached source** example, `source` and `managed` may have the same entity type and the same database ID yet are **two distinct Java instances**, subject to different dirty-checking behavior.

If you call merge and then keep modifying **source**, those changes **do not automatically appear in the managed result**. Conversely, modifying **managed** while it remains in the persistence context and an appropriate transaction can be written to the DB at the next flush.

This lesson covers: the entity lifecycle; merge semantics for **new, managed, detached, and removed**; the identity map; distinguishing source vs. return value; SQL and flush; cascade merge; null overwrites and relationship graphs; optimistic locking; Spring Data JPA save; plus practical scenarios and exercises.

## 1. Entity Lifecycle and Persistence Context

JPA manages an entity based on the **relationship between the Java instance and the persistence context**, not solely on whether the ID attribute is null.

| State | Characteristics | Automatic dirty checking |
|---|---|---|
| **New / transient** | Newly created object, not yet managed by a context | No |
| **Managed / persistent** | Instance belongs to an active persistence context, has managed identity | Yes, when changes are synchronized in an appropriate transaction |
| **Detached** | Previously managed instance no longer belonging to the context under consideration | No |
| **Removed** | Entity marked for deletion in the persistence context | Not used as a normal updated object |

Conceptual diagram:

~~~mermaid
flowchart LR
    N["New"] -->|"persist"| M["Managed"]
    N -->|"merge creates managed copy"| M
    M -->|"detach, clear, close"| D["Detached"]
    D -->|"merge returns managed target"| M
    M -->|"remove"| R["Removed"]
    M -->|"flush / commit"| DB[("Database")]
    R -->|"flush / commit"| DB
~~~

The merge arrow in the diagram does not mean the source object itself changes state. It expresses that **a managed instance receives the state and is returned**.

### 1.1. Identity Map

Within the same persistence context, JPA keeps one managed instance corresponding to one entity identity:

~~~java
Customer a = em.find(Customer.class, 10L);
Customer b = em.find(Customer.class, 10L);

System.out.println(a == b);       // true in the same context.
System.out.println(em.contains(a)); // true.
~~~

Another `EntityManager` has a different persistence context:

~~~java
Customer fromEm1 = em1.find(Customer.class, 10L);
Customer fromEm2 = em2.find(Customer.class, 10L);

// They can be different Java references despite the same DB ID.
~~~

Use **==** to compare Java references; use ID/entity identity to refer to a DB row. These two concepts are not identical.

### 1.2. Operations Affecting State

| Operation | Result |
|---|---|
| **new Customer(...)** | New object, not yet managed |
| **em.persist(entity)** | New entity becomes managed; INSERT per lifecycle |
| **em.find(Customer.class, id)** | Returns managed entity or null |
| **em.detach(entity)** | Detaches one instance from the context |
| **em.clear()** | Detaches managed instances from the context |
| **em.close()** | Closes EntityManager, ending management by that context |
| **em.merge(source)** | Returns managed result receiving source state per merge rules |
| **em.remove(entity)** | Marks managed entity for deletion |
| **em.flush()** | Synchronizes pending changes to the DB within transaction |
| **transaction.commit()** | Attempts to complete the transaction; may trigger flush/errors |

**Commit does not always mean detach.** With an application-managed resource-local `EntityManager` still open, entities can remain managed after commit. A transaction-scoped context managed by a container/framework has a different lifecycle. When determining state, check the current context and **em.contains()**, rather than relying on whether a commit occurred.

## 2. The Contract of merge: Takes Source, Returns Managed Target

The method:

~~~java
<T> T merge(T entity)
~~~

involves two concepts to distinguish:

1. **Source/argument:** the object passed into **merge**. It may be detached, new, or managed.
2. **Target/return value:** the instance belonging to the current persistence context that receives the corresponding state from source and is returned.

For a detached source:

~~~text
SOURCE (detached)                         TARGET (managed)
  id = 10                                    id = 10
  displayName = "Lan edited offline"         displayName = "Lan edited offline"
  belongs to old object graph                belongs to current persistence context

                   em.merge(source)
                   copies state      ─────────►

        source != target (two distinct Java references).
        source stays detached; target is dirty-checked.
~~~

Do not view **merge** as an operation that "reattaches the source object". It does not establish a bidirectional sync link between source and result.

### 2.1. Conceptual Processing Flow

~~~mermaid
sequenceDiagram
    participant App as Application
    participant S as Detached source
    participant EM as EntityManager
    participant PC as Persistence context
    participant DB as Database

    App->>EM: merge(S)
    EM->>PC: find managed target with same entity identity
    alt Target not yet in context
        PC->>DB: may SELECT by ID
        DB-->>PC: row data/version
    end
    PC->>PC: copy appropriate attributes from S
    PC-->>EM: managed target
    EM-->>App: return managed target
    Note over S,App: S remains detached
    App->>EM: flush / commit
    EM->>DB: required INSERT/UPDATE
~~~

This is a logical description, not a promise about the number of SELECT/UPDATE statements. Providers may optimize SQL, reuse existing instances, cascade, version-check, and flush per configuration. The key point is that **the return value is the managed instance**.

### 2.2. Merge Does Not Mean Immediate UPDATE

~~~java
Customer managed = em.merge(source);
// Right at this line, you cannot assert a SQL UPDATE has committed.
~~~

JPA may have to load the instance with the same ID and copy state; UPDATE is normally sent at flush. For a new source, INSERT can occur according to the ID strategy. Certain constraints or optimistic locking errors may appear at merge, flush, or commit.

**flush ≠ commit**: flush sends SQL to the database inside the transaction, whereas commit completes the transaction successfully. The transaction can still roll back after flush.

### 2.3. Merge Has No Reverse Copy Step

~~~java
Customer managed = em.merge(source);

source.changeDisplayName("A");
managed.changeDisplayName("B");
~~~

The two calls modify **two different objects** if `source` is detached. JPA does not treat `"A"` as the latest change to automatically copy back into `managed`.

## 3. Sample Entity for Experimentation

~~~java
package com.example.persistence;

import jakarta.persistence.*;
import java.util.Objects;

@Entity
@Table(
    name = "customers",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_customer_email",
        columnNames = "email"
    )
)
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    @Column(name = "email", nullable = false, length = 200)
    private String email;

    @Column(name = "display_name", nullable = false, length = 120)
    private String displayName;

    protected Customer() { }

    public Customer(String email, String displayName) {
        this.email = Objects.requireNonNull(email);
        this.displayName = Objects.requireNonNull(displayName);
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getEmail() { return email; }
    public String getDisplayName() { return displayName; }

    public void changeDisplayName(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Name cannot be blank");
        }
        this.displayName = newName;
    }

    public void changeEmail(String newEmail) {
        this.email = Objects.requireNonNull(newEmail);
    }
}
~~~

Illustrative PostgreSQL schema:

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    version BIGINT NOT NULL,
    email VARCHAR(200) NOT NULL,
    display_name VARCHAR(120) NOT NULL,
    CONSTRAINT uk_customer_email UNIQUE (email)
);
~~~

**@Version** supports optimistic locking. Specific initial version values depend on provider/version type and should not be hard-coded in services. The unique constraint must actually exist via migrations if you want the database to block duplicate emails.

The following snippets assume **EntityManagerFactory emf** is configured and the application uses an appropriate database.

## 4. Experiment: Detached Source and Managed Result

### 4.1. Saving Customer Initially

~~~java
Long customerId;

EntityManager em1 = emf.createEntityManager();
EntityTransaction tx1 = em1.getTransaction();

try {
    tx1.begin();

    Customer original = new Customer(
        "lan@example.com", "Lan initial");

    em1.persist(original);
    tx1.commit();

    customerId = original.getId();
} catch (RuntimeException ex) {
    if (tx1.isActive()) {
        tx1.rollback();
    }
    throw ex;
} finally {
    em1.close();
}
~~~

With **GenerationType.IDENTITY**, the ID is usually created on INSERT; after a successful commit in this example, the ID can be read.

### 4.2. Creating a Detached Source

~~~java
Customer detached;

EntityManager readEm = emf.createEntityManager();
try {
    detached = readEm.find(Customer.class, customerId);
} finally {
    readEm.close(); // detached no longer belongs to readEm.
}

detached.changeDisplayName("Lan edited offline");
~~~

**detached** was once a managed instance in `readEm`. Once the context closes, changing `displayName` occurs only in RAM and is not automatically tracked by the DB.

### 4.3. Merging in a New EntityManager

~~~java
EntityManager em2 = emf.createEntityManager();
EntityTransaction tx2 = em2.getTransaction();

try {
    tx2.begin();

    Customer managed = em2.merge(detached);

    System.out.println(em2.contains(detached)); // false.
    System.out.println(em2.contains(managed));  // true.
    System.out.println(detached == managed);     // false.

    System.out.println(
        detached.getId().equals(managed.getId())); // true.

    System.out.println(managed.getDisplayName());
    // "Lan edited offline"

    tx2.commit();
} catch (RuntimeException ex) {
    if (tx2.isActive()) {
        tx2.rollback();
    }
    throw ex;
} finally {
    em2.close();
}
~~~

**Same ID, different Java instances.** This is the classic symptom when merging a detached entity.

### 4.4. Editing Further After Merge: Which Object Gets Written?

~~~java
Customer managed = em.merge(detached);

detached.changeDisplayName("A on source");
managed.changeDisplayName("B on managed");

em.flush();
~~~

If the transaction commits successfully and there are no other write paths, the DB will hold the value from **managed**, **"B on managed"**, rather than automatically picking the latest state on `source`.

| Milestone | detached source | managed result | State ORM Will Write |
|---|---|---|---|
| Before merge | "Offline" | Not yet present | Old data |
| After merge | "Offline" | "Offline" | Copied state |
| Edit source | "A" | "Offline" | Does not automatically pick "A" |
| Edit managed | "A" | "B" | "B" on flush/commit |
| Commit succeeds | "A" | "B" | "B" |

### 4.5. Common Bug: Ignoring the Return Value

~~~java
public void updateCustomer(Customer detached) {
    em.merge(detached);
    detached.changeDisplayName("Approved");
}
~~~

If `detached` is genuinely detached, the `changeDisplayName` call after merge has no effect on the managed result. Fix:

~~~java
public void updateCustomer(Customer detached) {
    Customer managed = em.merge(detached);
    managed.changeDisplayName("Approved");
}
~~~

Or when only changing one field, it is usually easier to control:

~~~java
public void updateCustomer(long id, String displayName) {
    Customer managed = em.find(Customer.class, id);
    if (managed == null) {
        throw new IllegalArgumentException("Customer not found");
    }
    managed.changeDisplayName(displayName);
}
~~~

With a managed entity, dirty checking works within an appropriate transaction without any extra merge.

## 5. Merging a Managed, New, or Removed Source

Do not treat "merge always returns a different object" as an absolute rule. The result depends on **source state**.

| Source at Call Time | Conceptual Processing | Source After Merge | Return Value |
|---|---|---|---|
| **Detached** | Copies state into managed instance with same identity or a newly managed instance | Remains detached | Managed target, different reference from source |
| **New** | Creates a managed copy, copies state, and will INSERT per lifecycle | Remains new per merge semantics | Managed copy |
| **Managed** | Already managed; no need to copy into another instance; may cascade merge | Remains managed | The same managed instance |
| **Removed** | Merge is invalid on a removed entity | Not restored by merge | `IllegalArgumentException` per JPA (may be detected at call/flush) |

### 5.1. Merging an Already-Managed Entity

~~~java
Customer alreadyManaged = em.find(Customer.class, customerId);
Customer result = em.merge(alreadyManaged);

System.out.println(em.contains(alreadyManaged)); // true.
System.out.println(em.contains(result));         // true.
System.out.println(result == alreadyManaged);    // true.
~~~

If the source is already managed, there is no reason to make it managed again. JPA merge can still **cascade** for associations configured with `CascadeType.MERGE` or `ALL`.

Thus:

~~~java
Customer customer = em.find(Customer.class, customerId);
customer.changeDisplayName("New Name");
// No need for em.merge(customer) just to save this field.
~~~

is the normal update path via dirty checking.

### 5.2. Merging a New Entity

~~~java
Customer source = new Customer("new@example.com", "New Customer");

Customer managed = em.merge(source);

System.out.println(em.contains(source));  // false for a new source.
System.out.println(em.contains(managed)); // true.
~~~

JPA creates a **managed copy** and will INSERT when needed. Do not assume **source.getId()** or **source.getVersion()** is updated back by the provider. Use the **managed result** to read provider-managed identity/state.

If you need a generated ID immediately, consider the **ID generator**, INSERT/flush timing, and transaction. An ID may not yet be assigned when code reads before flush depending on strategy; with IDENTITY, the provider typically needs to INSERT early to obtain the key.

### 5.3. Comparing persist and merge

| | **persist(new)** | **merge(new)** |
|---|---|---|
| Return value | void | managed instance |
| Source object | Becomes managed | Is not the managed copy |
| Entity INSERTed | Instance passed to persist | Managed result |
| Useful when | Intentionally creating a new entity | Merging new/detached state |
| Need to keep return value? | None | Yes, to edit further or read ID |
| SQL timing | Per provider/transaction | Per provider/transaction |

Do not mechanically substitute merge for persist when you know the object is new. Even though both can result in an INSERT, reference semantics and entity state handling costs are not the same.

### 5.4. Removed Source

If an entity had **em.remove(managed)** called and merge is then called on the removed entity in the same context, merge is not a way to "undo delete". JPA can throw **IllegalArgumentException** for a removed entity. If business logic needs to restore a deleted record, design a new operation, soft-delete status, or re-creation flow instead of assuming merge restores the object.

### 5.5. A Non-Null ID Does Not Prove Detached

~~~java
Customer customer = ...; // Application may assign ID with an assigned identifier.
~~~

An object with an ID can still be new, detached, or fabricated from a request. Entities using assigned IDs and versions have different new-entity detection semantics from generated IDs. Do not choose merge solely because **id != null** while ignoring state, write permissions, and create/update design.

## 6. Merge Is Not an Atomic UPSERT Statement

"Upsert" in a database is usually an atomic operation like **INSERT ... ON CONFLICT ... DO UPDATE** or an equivalent DBMS capability. JPA merge **does not have equivalent semantics**:

- It may have to SELECT first and then decide INSERT/UPDATE.
- Unique constraints can be violated when two transactions create concurrently.
- Stale state can overwrite current fields.
- Optimistic locking can detect an outdated version.
- Cascade can create/update multiple entities.
- SQL may execute at flush/commit, not immediately at merge.

If the system needs an upsert by business key under high concurrency, design uniqueness, idempotency, and an appropriate transaction/SQL strategy instead of relying on merge as a default atomic solution.

## 7. Merge When Target with Same ID Is Already in the Persistence Context

An important case: `EntityManager` **already manages a Customer with the same ID** before merge is called.

~~~java
Customer managedBeforeMerge = em.find(Customer.class, customerId);
managedBeforeMerge.changeDisplayName("Change from service A");

// detachedCustomer was loaded in another context.
detachedCustomer.changeDisplayName("Data from screen B");

Customer result = em.merge(detachedCustomer);

System.out.println(result == managedBeforeMerge); // true.
System.out.println(result == detachedCustomer);   // false.
~~~

JPA does not create a second managed `Customer` with the same identity in the persistence context. Instead, state is merged **into the existing managed instance**. Fields already modified on `managedBeforeMerge` can be **overwritten in memory by the detached state of source**, if the corresponding fields are merged.

**merge is not an algorithm that compares two versions and keeps the newest value for each field**. It does not know which screen edited which field, nor does it automatically resolve conflicts between two data sources.

### 7.1. State Sequence

Suppose the database holds:

~~~text
Customer#10: email=lan@example.com, displayName="Lan original"
~~~

In the persistence context:

~~~java
Customer managed = em.find(Customer.class, 10L);
managed.changeDisplayName("Lan changed by A");
~~~

Meanwhile, the detached source has:

~~~text
Customer#10: email=lan@example.com, displayName="Lan from B"
~~~

After:

~~~java
Customer result = em.merge(detached);
~~~

**result == managed**, and `displayName` can become **"Lan from B"** because source state was copied into the managed target. This is a classic bug when calling merge after code has already updated a managed entity in the same transaction.

### 7.2. Distinguishing find, merge, and refresh

| API | Purpose |
|---|---|
| **em.find(Customer.class, id)** | Find/read a managed entity from context or DB |
| **em.merge(detached)** | Copy source state into an appropriate managed entity |
| **em.refresh(managed)** | Reload state from DB, potentially overwriting unflushed changes |
| **em.contains(object)** | Check whether this exact instance is managed in the context |

If you only want the latest data from the DB, use **find** or refresh as appropriate. Do not call merge with an old source, as it can do the opposite of what you want.

## 8. Risk: Nulls and Stale Snapshot Data Overwritten by Merge

Suppose an API only allows changing the name:

~~~json
{
  "id": 10,
  "displayName": "New Name"
}
~~~

If a mapper constructs a `Customer` object containing:

~~~text
id = 10
displayName = "New Name"
email = null
~~~

and the service calls:

~~~java
em.merge(requestMappedCustomer);
~~~

then **email=null** can be copied into the managed entity and lead to a null UPDATE, a NOT NULL violation, or losing the email if the DB allows nulls. Merge does not distinguish "JSON omitted email" from "user intentionally cleared email".

### 8.1. Merge Does Not Have HTTP PATCH Semantics

A PATCH command usually changes only certain attributes; merge operates at the **entity state** level. If source contains nulls/defaults treated as known values, they can become the target's state.

A safer, easier-to-control name update operation:

~~~java
@Transactional
public void updateName(long id, UpdateCustomerNameRequest request) {
    Customer customer = em.find(Customer.class, id);
    if (customer == null) {
        throw new IllegalArgumentException("Customer not found");
    }
    customer.changeDisplayName(request.displayName());
}
~~~

DTO:

~~~java
public record UpdateCustomerNameRequest(String displayName) { }
~~~

The entity is managed, so there is no need to call merge just to change `displayName`.

### 8.2. Do Not Bind JSON Directly to an Entity and Merge

~~~java
Customer incoming = objectMapper.convertValue(payload, Customer.class);
em.merge(incoming);
~~~

This path can produce:
- **Mass assignment:** client sends fields they are not allowed to edit.
- **Null overwrite:** fields absent from the request become null.
- **Broken association:** client sends related IDs without permission checks.
- **Unexpected collection replacement:** missing or empty collections are misinterpreted.
- **Lost update:** stale source version overwrites newer data.
- **Unintended insert:** new/detached state is misclassified.

Use a DTO/command containing **the attributes allowed to be edited**, load the managed entity from a validated ID, and apply business methods. When requirements need to distinguish omitted fields from explicit nulls, design a DTO supporting tri-state fields or a dedicated endpoint to clear a field.

### 8.3. updatable=false Does Not Solve Everything

~~~java
@Column(name = "created_at", updatable = false)
private Instant createdAt;
~~~

The **updatable=false** flag prevents the mapping from writing the column in provider-generated UPDATEs for that property. It is **not a permission check**, does not stop native SQL, and does not prevent Java state from being assigned. A detached source with a read-only field differing from the DB can make managed state and database diverge if code misunderstands mapping/readback mechanics.

### 8.4. Unfetched LAZY vs. Null Assigned by a Mapper

JPA requires providers not to merge **unfetched lazy attributes** as if they were present state. This is an important difference from:

1. A field that was fetched and actually has a null value.
2. A field explicitly set to null by the application.
3. A DTO missing a field where the mapper initializes the field to null.
4. A lazy field recognized by the provider as **unfetched**.

The fourth case has tracking metadata/support from the provider. You cannot turn every null field into "unfetched" simply by omitting it from JSON. When mapping a DTO into a new object, **null is usually a value on the object**, not an unfetched lazy marker.

Therefore, **do not rely on the ignore-unfetched-lazy-state rule to implement automatic PATCH**.

## 9. Merging Relationship Graphs: CascadeType.MERGE

Real entities often have associations and collections. When merging a detached root, you must understand **which child entities are cascaded**, and the difference between the **source graph** and the **managed graph**.

Example `Order` and `OrderLine`:

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = {CascadeType.PERSIST, CascadeType.MERGE},
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() { }

    public Long getId() { return id; }
    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public void addLine(OrderLine line) {
        Objects.requireNonNull(line);
        if (line.getOrder() != null && line.getOrder() != this) {
            throw new IllegalStateException("Line belongs to another Order");
        }
        if (!lines.contains(line)) {
            lines.add(line);
        }
        line.assignOrder(this);
    }

    public void removeLine(OrderLine line) {
        if (lines.remove(line)) {
            line.assignOrder(null);
        }
    }
}
~~~

~~~java
@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "sku", nullable = false)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private Integer quantity;

    protected OrderLine() { }

    public OrderLine(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid OrderLine");
        }
        this.sku = sku;
        this.quantity = quantity;
    }

    public Long getId() { return id; }
    public PurchaseOrder getOrder() { return order; }

    void assignOrder(PurchaseOrder order) {
        this.order = order;
    }

    public void changeQuantity(int next) {
        if (next <= 0) {
            throw new IllegalArgumentException("Quantity must be > 0");
        }
        quantity = next;
    }
}
~~~

The snippets assume importing **jakarta.persistence.\*** and appropriate Java collection/`Objects` classes. When using **List.contains/remove** with entities, design `equals/hashCode` safely; this sample focuses on merge semantics.

### 9.1. What Does CascadeType.MERGE Do?

~~~java
PurchaseOrder managedOrder = em.merge(detachedOrder);
~~~

If **PurchaseOrder.lines** has `CascadeType.MERGE`, merge propagates to appropriate `OrderLine` instances, obtaining/copying state into **managed OrderLine targets**. **Detached OrderLine objects in the source graph do not themselves become managed.**

~~~java
em.merge(detachedOrder);

detachedOrder.getLines().get(0).changeQuantity(9);
// Edits only the source graph; not automatically dirty-checked after merge.
~~~

To continue editing via the managed graph:

~~~java
PurchaseOrder managedOrder = em.merge(detachedOrder);
managedOrder.getLines().get(0).changeQuantity(9);
~~~

With ordered data or unfetched collections, identify the right line properly instead of relying on **get(0)** arbitrarily in business code. You can query `OrderLine` by ID and `orderId` rather than loading a large collection.

### 9.2. Cascade MERGE Is Not PERSIST or REMOVE

| Configuration | Purpose |
|---|---|
| **CascadeType.PERSIST** | Propagates persist to related entities |
| **CascadeType.MERGE** | Propagates merge to related entities |
| **CascadeType.REMOVE** | Propagates remove when owning entity is removed |
| **CascadeType.ALL** | Includes multiple cascade types, including REMOVE |
| **orphanRemoval=true** | Deletes child when removed from owning relationship per appropriate semantics |

Do not enable **CascadeType.ALL** on independent entities like User–Role, Student–Course, or Employee–Department just to "merge conveniently", because removing one entity could cascade-delete shared entities. Determine cascade by true business lifecycle.

### 9.3. Owning Side Still Governs the FK

In the example, **OrderLine.order** is the owning side writing the `order_id` column; **PurchaseOrder.lines** is the inverse side using `mappedBy`. If a source graph has conflicting collection and owning references, write results may not match business expectations. Helpers **addLine/removeLine** should maintain both sides.

### 9.4. Partial Collections and Dangerous orphanRemoval

Suppose the DB stores `Order #5` with three Lines **A, B, C**. An API only wants to edit A's quantity, yet a mapper constructs a detached `Order` containing collection **[A]**.

If merge treats the source collection as the complete list, the result can remove B and C from the managed collection; with **orphanRemoval=true**, removed children can be **unintentionally DELETED**.

Therefore, do not merge a detached aggregate reconstructed from an incomplete JSON payload when updating a single field. Instead, query a managed `OrderLine` belonging to the `Order`, check permissions, and update the quantity directly:

~~~java
@Transactional
public void changeQuantity(long orderId, long lineId, int nextQty) {
    OrderLine managed = em.createQuery(
        """
        select l
        from OrderLine l
        where l.id = :lineId and l.order.id = :orderId
        """,
        OrderLine.class)
      .setParameter("lineId", lineId)
      .setParameter("orderId", orderId)
      .getResultStream()
      .findFirst()
      .orElseThrow(() ->
          new IllegalArgumentException("Line does not belong to Order"));

    managed.changeQuantity(nextQty);
}
~~~

This approach avoids loading and replacing the entire `Order` collection. The example uses Jakarta Persistence with Spring-managed transactions.

### 9.5. Independent Target Entities Should Not Be Accidentally Merged via Graph

If `Order` contains:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
~~~

and `Customer` has an independent lifecycle, **do not default to cascading MERGE from Order to Customer** if updating an Order is not allowed to modify Customer information. The service should load or reference `Customer` by ID after checking permissions. Only add cascade when an owner genuinely governs the target's lifecycle/update scope.

## 10. `@Version` and Conflicts from Stale Detached Snapshots

Detached entities can outlive short transactions. A user loads a form at 10:00 and submits an edit at 10:30. Meanwhile, another transaction may have modified the same row.

### 10.1. Lost Update

~~~text
10:00  User A reads Customer#10:
       email=lan@old.example, name="Lan", version=3

10:05  User B changes email to lan@new.example and commits:
       version=4

10:30  User A submits old detached snapshot:
       email=lan@old.example, name="Lan new", version=3

10:30  If merging old snapshot without version check,
       B's new email risks being overwritten.
~~~

Even though A only intended to edit name, the detached object may still hold the old email.

### 10.2. Optimistic Locking with @Version

~~~java
@Version
private Long version;
~~~

If the detached source holds version 3 while the DB is already at version 4, the provider can detect stale state and report **OptimisticLockException** at merge, flush, or commit depending on implementation.

Conceptual SQL:

~~~sql
UPDATE customers
SET email = ?,
    display_name = ?,
    version = 4
WHERE id = 10 AND version = 3;
~~~

When the DB no longer has version 3, no row is updated under that predicate and the conflict is detected.

After an optimistic locking failure:
- Roll back the transaction.
- Do not keep using the failed transaction.
- Read fresh state in a new transaction.
- Report the conflict, let the user compare, or retry the whole operation when safe.
- Do not manually overwrite the version field to "force merge to succeed".

### 10.3. Version Does Not Turn Merge into PATCH

If source contains `email=null` and its version happens to be the latest, merge can still apply the unintended null. **@Version** detects concurrent entity updates; it does not determine which fields a client is allowed to change. Separate DTOs/commands, domain validation, authorization, and DB constraints are needed.

### 10.4. Entity Deleted While Detached

If a `Customer` was deleted from the DB after source was loaded, merge is not a guaranteed way to "restore" it. For versioned entities, the provider may throw an optimistic locking exception. For other mappings, new/detached detection and errors depend on the provider. To restore deleted data, establish an explicit business workflow instead of relying on accidental merge behavior.

## 11. Flush, Commit, Rollback, and the Managed Reference

### 11.1. Merge Is Not Committed Yet

~~~java
tx.begin();

Customer managed = em.merge(detached);
managed.changeDisplayName("New Name");

em.flush();
// SQL may have executed, yet transaction has not committed.

tx.commit();
// Only when commit succeeds are changes finalized.
~~~

**flush** synchronizes pending SQL within the transaction; **commit** finishes the transaction if successful. Some constraints or errors may only trigger at commit, so do not treat "merge returned without error" as proof data was saved successfully.

### 11.2. Rollback Does Not Automatically Revert Java Fields

~~~java
Customer managed = em.merge(detached);
managed.changeDisplayName("Error Name");
em.flush();
tx.rollback();
~~~

After rollback:
- The DB does not keep uncommitted changes.
- Referenced Java objects are not guaranteed to revert to their old values.
- The persistence context may no longer be suitable for post-error workflows; reload state in a new context/transaction when needed.

### 11.3. Operation Comparison Table

| Operation | Effect | Auto-commits? |
|---|---|---|
| **merge(source)** | Copies state to managed target | No |
| **managed.changeName(...)** | Changes tracked Java state | No |
| **flush()** | Sends pending SQL | No |
| **commit()** | Completes transaction if successful | Yes |
| **refresh(managed)** | Reloads state from DB; may lose unflushed changes | No |
| **clear()** | Detaches managed entities | No |
| **detach(entity)** | Detaches one entity | No |
| **close()** | Closes EntityManager | Does not auto-commit |

### 11.4. Possible Exceptions

- **IllegalArgumentException** when the argument is not a valid entity or is already removed per JPA semantics.
- **OptimisticLockException** when version is stale.
- Database constraint violations at flush/commit.
- **PersistenceException** and provider/framework-specific exceptions.
- Errors from cascades or relationships to entities in invalid states.
- Errors from transactions marked rollback-only.

Handle these at transaction boundaries, roll back, and translate DB errors into business messages once the cause is identified. Do not catch all exceptions and keep writing with a failed transaction.

## 12. Spring Data JPA save and the Return Object

Many applications do not call **em.merge** directly, instead calling **JpaRepository.save(entity)**. Despite the name "save", typical Spring Data JPA implementations choose **persist or merge based on new-entity detection**:

- Entity considered new: calls **EntityManager.persist(entity)**.
- Entity not considered new: calls **EntityManager.merge(entity)** and returns the managed result.

How newness is determined depends on ID/version mappings, repository configuration, and potentially the **Persistable** interface. Do not assert that every `save` call invokes merge or always returns a different object from source.

### 12.1. When Repository Calls Persist

~~~java
Customer source = new Customer(
    "new@example.com", "New Person");

Customer saved = repository.save(source);
~~~

If `source` is considered new, **persist** makes `source` itself managed. `saved` may be `source`. Do not extrapolate from this case that saving a detached entity also shares the same reference.

### 12.2. When Repository Calls Merge

~~~java
Customer detached = ...; // Entity from previous context.
Customer saved = repository.save(detached);
~~~

If the repository chooses merge, `saved` is the managed result in the active persistence context; `detached` remains the source.

A bug:

~~~java
@Transactional
public void update(Customer detached) {
    repository.save(detached);
    detached.changeDisplayName("Name after save");
}
~~~

If `save` goes through merge, the change after save only happens on the detached source. Keep the return value:

~~~java
@Transactional
public void update(Customer detached) {
    Customer saved = repository.save(detached);
    saved.changeDisplayName("Name after save");
}
~~~

Even so, for APIs that only edit a few fields, consider loading the managed entity and calling a business method rather than merging an entire detached graph.

### 12.3. SaveAndFlush Does Not Auto-Commit

~~~java
Customer saved = repository.saveAndFlush(detached);
~~~

This method flushes SQL but does not mean the surrounding transaction has committed. A deferred constraint error or late error can still roll it back. Do not respond to the API as succeeded before the transaction completes.

### 12.4. Managed Entities Usually Do Not Need Save Again

~~~java
@Service
public class CustomerService {
    private final CustomerRepository customers;

    public CustomerService(CustomerRepository customers) {
        this.customers = customers;
    }

    @Transactional
    public void rename(long id, String displayName) {
        Customer managed = customers.findById(id)
            .orElseThrow(() ->
                new IllegalArgumentException("Customer not found"));

        managed.changeDisplayName(displayName);
        // Dirty checking will write within an appropriate transaction.
    }
}
~~~

**@Transactional** on a public service method takes effect when Spring's advice/proxy is applied. With self-invocation under standard Spring proxies, calling an annotated method from another method on the same instance may bypass the advice. Do not keep an `EntityManager` or managed entities in singleton fields shared across HTTP requests: `EntityManager` is not meant for concurrent access across multiple threads.

### 12.5. Returned Managed Entities Can Become Detached Later

Even when **save** returns a managed object inside a transaction, once the transaction-scoped context closes, the result can become detached. A return value is not guaranteed to remain managed **forever**, only within the scope of that persistence context. When returning data from an API, use DTOs/projections instead of returning entity graphs where serializers access lazy associations outside the context.

## 13. A Safer API Design Than Merging a Detached Entity from a Request

Bug-prone flow:

~~~text
GET /customers/10 returns full Customer
    ↓
Client edits one field
    ↓
PUT /customers/10 sends a partial snapshot
    ↓
Controller maps JSON to entity
    ↓
Service merges entire entity
    ↓
Absent fields/collections risk being overwritten
~~~

A flow with clearer responsibilities:

~~~text
HTTP Request DTO
    ↓
Controller validates request structure
    ↓
Service @Transactional
      ├─ check actor permissions
      ├─ find managed entity by ID
      ├─ apply only permitted fields
      ├─ verify business invariants
      └─ build response DTO
    ↓
flush / commit / rollback
~~~

### 13.1. Dedicated DTO

~~~java
public record RenameCustomerRequest(
    String displayName
) { }
~~~

Service:

~~~java
@Transactional
public CustomerResponse rename(
        long id, RenameCustomerRequest request) {

    Customer managed = em.find(Customer.class, id);
    if (managed == null) {
        throw new IllegalArgumentException("Customer not found");
    }

    managed.changeDisplayName(request.displayName());

    return new CustomerResponse(
        managed.getId(),
        managed.getDisplayName()
    );
}
~~~

Response:

~~~java
public record CustomerResponse(
    Long id,
    String displayName
) { }
~~~

If the response must include post-flush version or DB-generated columns, design flush/refresh timing and serialization per actual requirements. This sample only demonstrates updating the targeted field.

### 13.2. When Is Merge a Reasonable Choice?

Merge fits when:
- The application manages a **complete and trusted** detached entity graph outside a transaction.
- The caller knows exactly which fields and relationships source includes.
- The business contract genuinely requires copying that state into the context.
- Cascades, `orphanRemoval`, version, and transactions are properly designed.
- The service uses the return value for further operations.
- Conflicts are handled, not silently overwritten.

For instance, an offline editing tool saves an aggregate with its version, the user edits it completely, and submits the entire aggregate back to merge. That is a different use case from mapping an incomplete PATCH JSON into an entity and merging it.

### 13.3. Merge Does Not Protect Against Duplicate Requests Either

When a create request is sent twice due to a timeout, merge does not automatically guarantee idempotency or uniqueness by business key. You may need DB **UNIQUE** constraints, idempotency keys, transactions, and duplicate-handling logic. Do not equate "merge can INSERT" with "resubmitting a request will always create only one row".

## 14. Summary of Merge Cases and Which Instance to Use

| Scenario | Source Before Merge | Managed Return Value | Source After Merge |
|---|---|---|---|
| Entity from closed context | Detached | A managed target in current context | Remains detached |
| New unpersisted entity | New | A managed copy | Does not become the managed copy |
| Entity already found in same context | Managed | Same managed instance | Remains managed |
| Detached source, context already has same ID | Detached | Existing managed instance receives copied state | Remains detached |
| Removed entity | Removed | Merge is invalid | Not "rescued" by merge |
| CascadeType.MERGE across graph | New/detached graph | Managed root and appropriate related targets | Does not become a managed graph |
| Spring Data save calling persist | New | Usually same source | Source becomes managed |
| Spring Data save calling merge | Non-new/detached | Managed result | Detached source stays detached |

**Managed** is a property tied to a **specific instance and a specific persistence context**, not a permanent label on a database ID.

### 14.1. Three Distinct Checks

~~~java
Customer result = em.merge(source);

boolean sourceManaged = em.contains(source);
boolean resultManaged = em.contains(result);
boolean sameJavaObject = source == result;
~~~

For a detached source, you typically get **false, true, false**. For a source already managed in the current context, you get **true, true, true**.

~~~java
source.getId().equals(result.getId()); // May be true.
source == result;                       // May be false.
~~~

**Same ID does not mean same Java reference**. Even if **equals** is implemented by ID and returns true, two objects can have different managed/detached states. Do not use `equals` to determine whether `EntityManager` is tracking that exact instance.

### 14.2. Two EntityManagers Do Not Auto-Sync Objects

~~~java
Customer source = em1.find(Customer.class, id);
Customer target = em2.merge(source);
~~~

If both `em1` and `em2` remain open, each has its own persistence context. `source` may still be managed in `em1` yet not managed in `em2`; `target` is managed in `em2`. Modifying both has no two-way synchronization mechanism; transactions and `@Version` must protect overlapping writes.

Normally, a service should load and edit entities inside **one clear transaction/persistence context**, without holding managed entities across multiple requests or threads.

## 15. Integration Tests Observing Source and Result

A test that only compares attributes after merge does not prove data was saved successfully. Check **reference identity**, **em.contains**, and a **DB round trip** after flush/clear.

The examples assume JUnit, `EntityManager`, and test transactions are configured.

### 15.1. Detached Source Differs from Managed Result

~~~java
@Test
void detachedMergeReturnsAnotherManagedInstance() {
    Customer created = new Customer(
        "lan@example.com", "Lan initial");

    em.persist(created);
    em.flush();

    Long id = created.getId();
    em.clear(); // created becomes detached.

    created.changeDisplayName("Lan offline");

    Customer managed = em.merge(created);

    assertNotSame(created, managed);
    assertFalse(em.contains(created));
    assertTrue(em.contains(managed));
    assertEquals(id, managed.getId());

    em.flush();
    em.clear();

    Customer reloaded = em.find(Customer.class, id);
    assertEquals("Lan offline", reloaded.getDisplayName());
}
~~~

### 15.2. Changes to Source After Merge Are Not Automatically Saved

~~~java
@Test
void changingSourceAfterMergeDoesNotModifyManagedTarget() {
    Customer source = new Customer(
        "mai@example.com", "Mai initial");

    em.persist(source);
    em.flush();
    Long id = source.getId();

    em.clear();
    source.changeDisplayName("Name at merge time");

    Customer managed = em.merge(source);
    source.changeDisplayName("Name changed later on detached");

    assertEquals("Name at merge time",
                 managed.getDisplayName());

    em.flush();
    em.clear();

    Customer dbValue = em.find(Customer.class, id);
    assertEquals("Name at merge time",
                 dbValue.getDisplayName());
}
~~~

### 15.3. Target Already Present in Context

~~~java
@Test
void mergeUsesExistingManagedInstance() {
    Customer customer = new Customer(
        "test@example.com", "Original");

    em.persist(customer);
    em.flush();
    Long id = customer.getId();

    em.clear();
    Customer detached = em.find(Customer.class, id);
    em.detach(detached);

    Customer alreadyManaged = em.find(Customer.class, id);
    detached.changeDisplayName("From detached");

    Customer result = em.merge(detached);

    assertSame(alreadyManaged, result);
    assertNotSame(detached, result);
    assertEquals("From detached",
                 alreadyManaged.getDisplayName());
}
~~~

### 15.4. Already-Managed Source

~~~java
@Test
void mergeManagedEntityReturnsSameReference() {
    Customer managed = new Customer(
        "same@example.com", "Same");
    em.persist(managed);

    Customer result = em.merge(managed);

    assertSame(managed, result);
    assertTrue(em.contains(result));
}
~~~

### 15.5. New Source

~~~java
@Test
void mergeNewEntityReturnsManagedCopy() {
    Customer source = new Customer(
        "new@example.com", "New");

    Customer result = em.merge(source);

    assertNotSame(source, result);
    assertFalse(em.contains(source));
    assertTrue(em.contains(result));

    em.flush();
    assertNotNull(result.getId());
}
~~~

Do not assert that `source.getId()` must be populated. **result** is the identity source managed by JPA.

### 15.6. Testing Version Conflicts with Two Transactions

Workflow:
1. Transaction A loads `Customer` version V and detaches the entity.
2. Transaction B loads the same `Customer`, edits it, and commits version V+1.
3. A new Transaction A merges the version V entity.
4. Attempt flush/commit in Transaction A.
5. Expect optimistic locking failure at the provider-determined step.

Must run with two independent persistence contexts/transactions; using the same `EntityManager` would unify the instance via the identity map and fail to simulate the stale detached scenario.

### 15.7. Additional Cases to Cover

| Test | Expectation |
|---|---|
| Merge source with missing fields set to null | Observe overwrite/constraint risk rather than assuming PATCH |
| Merge parent with CascadeType.MERGE | Child state is brought into managed graph appropriately |
| Merge parent with orphanRemoval | Does not unintentionally delete children when updating one field |
| Merge removed entity | Rejected according to JPA semantics |
| Flush then roll back | DB does not keep changes; RAM objects are not assumed auto-reverted |
| save on persist branch | Source itself may be the managed instance |
| save on merge branch | Return value may differ from detached source |
| unique constraint | Database blocks duplicates even if app checks race |
| Unfetched lazy state | Not treated as explicit null created by a mapper |

## 16. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Edited field after merge yet DB unchanged | Edited detached source | Keep and edit the managed return value |
| Source and result have same ID but different references | Source detached/new, result managed | Normal semantics |
| Source does not receive generated ID | Merging new creates managed copy | Read ID from result at an appropriate point |
| Spring save returns a different instance | save went through EntityManager.merge | Use return value |
| Merging an already-found entity does not create a new object | Source already managed | No merge needed for dirty checking |
| Field being edited gets overwritten by old value | Merged stale detached snapshot onto modified managed target | Avoid merging stale state; use DTO + method |
| Null overwrite | DTO missing fields mapped to null | Load managed, edit permitted fields |
| Child collection deleted | Merged graph missing elements + orphanRemoval | Avoid merging partial graphs |
| Child relationship not saved | Cascade or owning side incorrect | Design cascade/helper properly |
| @Version reports stale | Another transaction modified data | Roll back and handle optimistic conflict |
| Merge did not error yet commit failed | Late SQL/constraint checks | Handle at transaction boundary |
| Object still holds new values after rollback | DB rollback does not auto-reset Java fields | Reload in a new context |
| JSON screen recursion | Serializing bidirectional entity graph | Use response DTO |
| Merge treated as UPSERT | No atomic upsert semantics | Clear uniqueness/idempotency/transactions |
| Cannot tell if source is managed | Looked only at ID or equals | Use em.contains and reference identity |
| Two EntityManagers editing simultaneously | Two independent persistence contexts | Use valid transactions/versions |
| Lazy field behaves unexpectedly | Confused unfetched state with explicit null | Understand fetch state and provider behavior |

A pragmatic diagnostic technique is inspecting **em.contains(source/result)**, ID/version, flush timing, and actual SQL. You can use **System.identityHashCode** in debug logs to distinguish Java instances, but never use it as a database identity or business key. Avoid logging PII and sensitive data in production.

## 17. Practice Exercises

### Exercise 1: Identifying Two Instances

~~~java
Customer detached = ...; // Loaded in a previous EntityManager.
Customer result = em.merge(detached);
~~~

Assume `detached` is not managed in `em`. Predict:
- **detached == result**?
- **em.contains(detached)**?
- **em.contains(result)**?
- **detached.getId().equals(result.getId())**?

**Hint:** false, false, true, true for a valid detached entity merged successfully.

### Exercise 2: Fixing a Post-Merge Bug

~~~java
@Transactional
public void approve(Customer detached) {
    em.merge(detached);
    detached.changeDisplayName("APPROVED");
}
~~~

Why might the new value not be saved? Rewrite using the managed result. Then write another version using **em.find(id)** and changing only the required field.

### Exercise 3: Merging a New Object

~~~java
Customer source = new Customer("x@example.com", "X");
Customer managed = em.merge(source);
em.flush();
~~~

Explain:
- Which object is managed by JPA?
- Which object should be used to read the generated ID?
- What happens if `source.changeDisplayName` is called after merge?
- When you know the object is new, why does `persist` have clearer semantics?

### Exercise 4: Source and Target with Same ID but Different State

~~~java
Customer current = em.find(Customer.class, 10L);
current.changeDisplayName("A");

Customer detached = ...; // id=10, displayName="B"
Customer result = em.merge(detached);
~~~

Ask: Is `result` the same reference as `current`? What can `displayName` be after merge? Why aren't there two managed `Customer#10` instances in the context? If you needed to keep change A, was merging snapshot B appropriate?

### Exercise 5: Null Overwrite

An HTTP PATCH sends only **displayName**, yet a mapper builds an entity with **email=null**. Why is merge dangerous? Write a service method loading a managed `Customer` and only calling **changeDisplayName**. If clearing an optional field should be allowed, how do you distinguish **explicit null** from **omitted field**?

### Exercise 6: Cascade MERGE and orphanRemoval

`Order` has Lines A, B, C. A detached object from JSON only has A because the request omitted B/C. Mapping `Order.lines` has **orphanRemoval=true**.

Explain:
- Why can merge delete B/C?
- Does `CascadeType.MERGE` affect the managed graph or the source graph?
- Does source Line A itself become managed?
- How can you edit A's quantity using a managed `OrderLine` without replacing the entire collection?

### Exercise 7: Unfetched Lazy vs. Null

Compare:
- A detached `Order` with LAZY `lines` not yet fetched by the provider.
- A new `Order` object constructed from a DTO with `lines=null`.

Why are these two cases not equivalent when merging? What problem does the ignore-unfetched-lazy-state rule solve, and what does it not solve?

### Exercise 8: Version Conflict

T1 loads `Customer` version 5 and detaches. T2 edits `Customer`, commits version 6. T1 merges source version 5.

State where an optimistic locking exception can arise and how to handle it. Why shouldn't you set `source.version=6` just to make merge succeed?

### Exercise 9: Spring Data save

Analyze the two cases of **repository.save(customer)**: the persist branch when new and the merge branch when non-new. When can the return value be the same reference? When must you keep the return value for further edits? Has **saveAndFlush** definitely committed?

### Exercise 10: Equality and Managed State

Two `Customer` Java objects share the same ID, yet one is detached and one is managed. `equals` may return true. Why is **==** still false? Which object does **em.contains** return true for? Why can't `equals/hashCode` replace checking persistence state?

### Exercise 11: Rollback

Inside a transaction, code merges detached, edits result, flushes, and then rolls back. What are the states of the database and the remaining Java objects? Why is reloading needed after an error?

### Exercise 12: Writing an Integration Test

Create `Customer` with persist, flush/clear to detach; edit source; merge; `assertNotSame` and `em.contains`; edit source a second time; flush/clear; find from DB. Write assertions proving the DB does not automatically pick up changes made to the detached source after merge.

### Exercise 13: Endpoint Design

Propose an endpoint **PATCH /customers/{id}/display-name** receiving only `displayName`. Write the DTO, `@Transactional` service, and response DTO. Explain why merging a whole detached entity is unnecessary.

### Exercise 14: Two EntityManagers

EM1 loads `Customer#10`; EM2 also loads `Customer#10`, and then `EM2.merge(instance from EM1)`. How many contexts are there? How many Java references? Which changes can each context commit? How does `@Version` help detect conflicts?

## 18. Checklist for Using merge

When preparing to call **EntityManager.merge**, answer:

1. **Is source new, detached, or managed?** If managed, dirty checking suffices; if new, `persist` may fit.
2. **Is source complete and trustworthy?** A partial DTO is not a complete detached graph.
3. **Why copy the entire state?** If updating only a few fields, use `find` + domain methods.
4. **Are you keeping the return value?** Edit `result` after merge; do not edit detached source expecting auto-save.
5. **Is target already in the context?** Merge can overwrite fields currently being edited.
6. **Are cascades reasonable?** Do not let updating an Order accidentally update Customer or delete children.
7. **Are collections complete?** Merging a partial graph with `orphanRemoval` can unintentionally DELETE.
8. **Is there `@Version`?** Snapshots can be stale and cause conflicts.
9. **Are transaction boundaries clear?** Merge, flush, and commit are distinct.
10. **Are real DB constraints in place?** NOT NULL, UNIQUE, FK, and CHECK must exist in the schema.
11. **Is the request permitted to modify those fields?** Authorization and validation are not done automatically by merge.
12. **Did you verify with flush/clear/find?** Verify DB state, not just RAM objects.

Short reminder:

~~~text
persist(new)
  → the new object itself becomes managed.

merge(detached)
  → copies state to a managed target.
  → returns managed target.
  → detached source remains detached.

merge(new)
  → creates a managed copy.
  → source does not itself become the managed copy.

merge(managed)
  → source is already managed.
  → typically returns the same managed instance.

after merge(detached):
  must edit the return value if you want dirty checking.

flush ≠ commit.
same ID ≠ same Java reference.
equals true ≠ same managed state.
merge ≠ HTTP PATCH.
merge ≠ atomic UPSERT.
~~~

**Conclusion:** **merge** is an operation that **copies state from a source object into a managed instance and returns that instance**, not an operation that turns the detached source itself into managed. Distinguishing source from return value, persistent identity from Java reference identity, and merge from flush/commit helps avoid editing the wrong object, losing data via stale snapshots or nulls, deleting collections unintentionally, and misusing Spring Data `save`. When needing to update a few attributes within a transaction, **loading the managed entity and applying business methods** is usually clearer; when you genuinely need to merge a detached graph, keep the return value and control versions, cascades, relationships, and transactions.
