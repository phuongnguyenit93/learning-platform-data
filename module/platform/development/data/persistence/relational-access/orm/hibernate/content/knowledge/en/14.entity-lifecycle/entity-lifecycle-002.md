# persist and the Process of Bringing a New Entity into the Persistence Context

## 1. Why Creating a Java Object Is Not Equivalent to Saving an Entity

In a Java application using Hibernate ORM, creating an object with `new` only creates an object in Java memory:

```java
Customer customer = new Customer("lan@example.test", "Lan");
```

That object is not by default inside a **Persistence Context** and does not yet have a corresponding record in the database. Hibernate is not yet tracking its state to perform the necessary persistence operations.

To instruct Hibernate to manage a new entity, an application typically calls:

```java
session.persist(customer);
```

or uses the standard Jakarta Persistence interface:

```java
entityManager.persist(customer);
```

Calling `persist()` is a **state transition step in the entity lifecycle**, not simply an `INSERT` statement executed immediately at that line of code.

Understanding the exact difference between **creating an object**, **placing it into the Persistence Context**, **flushing SQL**, and **committing a transaction** is foundational for working with Hibernate ORM in a controlled manner.

### Lesson Objectives

After this lesson, you should understand:

- How a **transient/new** entity differs from a **managed/persistent** entity.
- How `persist()` makes a new entity become managed.
- Why `persist()` does not guarantee an `INSERT` has run or data has committed.
- How the Persistence Context identifies objects, stores state, and coordinates dirty checking.
- When an identifier key can be assigned depending on the ID generator strategy.
- How `CascadeType.PERSIST` affects the persisted entity graph.
- Common errors with detached entities, transient associations, constraints, and transaction rollbacks.

> The examples target modern Hibernate ORM using `jakarta.persistence.*`, such as Hibernate ORM 6.x. Some legacy APIs in Hibernate 5.x use `javax.persistence.*`; lifecycle ideas are similar, though imports, generators, and implementation details may differ.

## 2. The Four Common Entity States

An entity is typically described by these states:

| State | Inside the Persistence Context? | Does Hibernate Auto-Track Changes? | Characteristics |
|---|---|---|---|
| **Transient / New** | No | No | Newly created object, not yet managed; may not have an ID |
| **Managed / Persistent** | Yes | Yes | Managed by Session/EntityManager, has identity in the context |
| **Detached** | No | No, with respect to the old context | Was previously managed but underwent detach/clear/close; the Java object itself remains |
| **Removed** | In context lifecycle until processed | Marked for deletion | Managed entity on which `remove()` was called; actual deletion depends on flush/transaction |

Diagram of main state transitions:

```mermaid
flowchart LR
    N["Transient / New<br/>new Customer(...)"]
    M["Managed<br/>Tracked by Persistence Context"]
    D["Detached<br/>No longer managed"]
    R["Removed<br/>Deletion requested"]
    N -->|"persist()"| M
    N -->|"merge() returns managed instance"| M
    M -->|"detach(), clear(), close()"| D
    D -->|"merge() returns managed instance"| M
    M -->|"remove()"| R
    R -->|"deletion executed on flush/commit"| X["Record deleted<br/>if transaction commits"]
```

The diagram focuses on common flows; JPA/Hibernate states and specific processing timings have additional rules regarding callbacks, cascades, generated IDs, rollbacks, and provider behavior.

**`persist()` is used for new entities.** It is not an operation to "reattach" a detached entity that already has a database record. When handling detached data, `merge()` inside an appropriate transaction is typically considered.

## 3. What Actually Is a Persistence Context?

A Persistence Context is the scope Hibernate uses to manage a set of **entity instances** and their states. When using the native Hibernate API, a Persistence Context is usually tied to a `Session`. In Jakarta Persistence, it is tied to an `EntityManager` according to the configured context type and scope.

The Persistence Context performs several responsibilities:

1. **Identity map:** within the same context, the same entity type and identifier correspond to one managed instance.
2. **State management:** tracks entities that need to be inserted, updated, or deleted per ORM mechanics.
3. **Dirty checking:** detects changes on managed entities that need to be synchronized to the database on flush.
4. **Cascade coordination:** propagates operations according to relationship metadata when configured.
5. **Working with lazy associations:** initializes proxies/collections on access while the Session is still available.

Example:

```java
Customer first = session.find(Customer.class, customerId);
Customer second = session.find(Customer.class, customerId);

System.out.println(first == second); // Typically: true
```

Two lookups for the same entity in the **same Session/Persistence Context** typically yield the same Java object, because Hibernate uses an identity map to avoid keeping two independent managed versions for the same key.

**The Persistence Context is neither the database nor the second-level cache.** It has its own lifecycle, typically short, tied to a unit of work. Data held in the context may **not yet be committed** and may **not even have issued SQL**.

### SessionFactory vs. Session

`SessionFactory` is typically initialized once and shared across requests/threads. `Session` carries processing state, is **not thread-safe**, and should not be shared concurrently across multiple requests. For each unit of work, the application or framework manages an appropriate Session/Persistence Context.

## 4. What Happens at session.persist(entity)?

For a new object, `persist()` instructs Hibernate to bring the object under management and prepare the necessary operations to store it.

```mermaid
sequenceDiagram
    participant App as Application
    participant S as Session
    participant PC as Persistence Context
    participant DB as Database
    App->>App: new Customer(...)
    App->>S: persist(customer)
    S->>PC: Register managed entity
    Note over S,DB: ID may be assigned; SQL INSERT may not run immediately
    App->>App: customer.rename(...)
    App->>S: flush() or commit()
    S->>DB: INSERT / SQL needing synchronization
    DB-->>S: Statement result
    App->>S: commit()
    S->>DB: COMMIT transaction
    Note over PC: Entity remains managed until Session ends
    App->>S: close()
    Note over App: Customer becomes detached
```

### Key Characteristics

- `persist()` **does not return a new entity**: the method returns `void` in Jakarta Persistence and Hibernate's `Session.persist()` API.
- The Java object passed in usually **is itself the managed instance** after a successful persist; Hibernate does not have to create and return a new managed copy the way `merge()` works.
- Assigning the ID and issuing `INSERT` can occur at different times depending on the generator and flush strategy.
- Calling `persist()` alone does not confirm the transaction; only a **successful commit** guarantees the changes are confirmed under the database contract.
- If `persist()` leads to an error or the transaction rolls back, you must end the transaction and discard the unusable Session; do not treat the in-memory entity as proof that the database saved it.

### Two Lines of Code with Different Meanings

```java
session.persist(customer); // Transitions new -> managed.
session.flush();            // Synchronizes pending SQL to JDBC/DB.
```

`flush()` is not `commit()`. After flush, the transaction can still roll back.

## 5. Complete Example: Saving a New Customer with Hibernate

### 5.1. Entity Mapping

This example uses PostgreSQL and a sequence. A sequence generator clearly distinguishes **ID allocation** from **when INSERT runs**:

```java
package com.example.crm;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;

@Entity
@Table(name = "app_customers")
public class Customer {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "customer_sequence_generator"
    )
    @SequenceGenerator(
        name = "customer_sequence_generator",
        sequenceName = "app_customer_seq",
        allocationSize = 1
    )
    private Long id;

    @Column(name = "email", nullable = false,
            unique = true, length = 200)
    private String email;

    @Column(name = "display_name", nullable = false, length = 120)
    private String displayName;

    protected Customer() {
        // JPA/Hibernate requires a no-arg constructor.
    }

    public Customer(String email, String displayName) {
        this.email = email;
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void rename(String newName) {
        this.displayName = newName;
    }
}
```

Meaning:

- `@Entity` declares that the class has an ORM mapping.
- `@Id` specifies the entity identifier.
- `@GeneratedValue` + `@SequenceGenerator` instruct Hibernate to use a sequence to allocate IDs.
- `@Column(nullable = false, unique = true)` describes desired constraints for schema generation. If the database is managed via migrations, you must ensure those constraints **actually exist**.
- The entity has a `protected` constructor for Hibernate and a domain constructor to create new objects.

### 5.2. Corresponding PostgreSQL Schema

```sql
CREATE SEQUENCE app_customer_seq
    START WITH 1
    INCREMENT BY 1;

CREATE TABLE app_customers (
    id BIGINT PRIMARY KEY,
    email VARCHAR(200) NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL
);
```

This DDL is an example for a mapping using `allocationSize = 1`. If the system uses a different allocation size, the sequence and allocation strategy must be designed consistently with the Hibernate version, generator optimizer, and actual schema.

### 5.3. Opening a Session and Persisting

```java
package com.example.crm;

import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public class CustomerService {

    private final SessionFactory sessionFactory;

    public CustomerService(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public Long createCustomer(String email, String displayName) {
        Customer customer = new Customer(email, displayName);
        // customer is currently transient/new.

        try (Session session = sessionFactory.openSession()) {
            Transaction tx = session.beginTransaction();
            try {
                session.persist(customer);
                // customer is now managed by the Persistence Context.

                System.out.println(
                    "Managed: " + session.contains(customer)
                );

                // Modify the same managed instance.
                customer.rename(displayName.trim());

                // With typical AUTO flush, commit will
                // synchronize the necessary INSERT/UPDATE and then commit.
                tx.commit();

                return customer.getId();
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        } // Session closes; customer is no longer managed.
    }
}
```

This example assumes `SessionFactory` has already been bootstrapped with `Customer.class`, a JDBC datasource, and appropriate transaction settings. With a resource-local transaction, `beginTransaction()` and `commit()` are managed by the application. When using Spring `@Transactional` or Jakarta Transactions, the framework/container may own the transaction and Session lifecycle.

### 5.4. Tracking the Lifecycle in the Example

| Point in Time | Java Object `customer` | Persistence Context | Database |
|---|---|---|---|
| After `new Customer(...)` | Transient | Not yet managed | No record yet |
| After `session.persist(customer)` | Managed | Registers and tracks entity | `INSERT` may not have run yet |
| After `customer.rename(...)` | Still managed | Can record new value for flush | Changes may not be present yet |
| During `flush()`/`commit()` | Managed | Coordinates SQL and state | SQL executed if no errors occur |
| After successful `tx.commit()`, Session still open | Managed | Still tracked in Session | Transaction committed |
| After `session.close()` | Detached | Old context ends | Committed data persists |

In a `SEQUENCE` mapping, Hibernate typically fetches the sequence value **before the `INSERT` statement**, so `customer.getId()` can already have a value after `persist()`. However, "having an ID" **does not prove a row has been written**, nor does it prove the transaction has committed.

## 6. Why persist() Usually Does Not Run INSERT Immediately

Hibernate uses a **write-behind** model: operations on managed objects are recorded in the Persistence Context and action queue, and Hibernate then synchronizes SQL at appropriate points.

A sequence of events might look like:

```text
new Customer()
    ↓
persist(customer)
    ↓
Hibernate allocates identifier (e.g., fetches sequence)
    ↓
Entity becomes managed
    ↓
Application continues modifying fields
    ↓
flush() or auto-flush or commit()
    ↓
INSERT INTO app_customers (...)
    ↓
COMMIT
```

**Not every mapping waits until commit**: the `IDENTITY` ID strategy may force Hibernate to INSERT early to obtain the database-generated key. Queries needing to see new data can also trigger auto-flush. Furthermore, flush mode and transaction configuration affect synchronization timing.

### How Does Persist Differ from Flush?

```java
session.persist(customer);
// Requests persisting and managing the entity.

session.flush();
// Synchronizes required SQL to the database, if transaction is valid.
```

`flush()` processes **multiple pending entities/collections**, not just the newly persisted entity. If the Session manages multiple changes, it can issue `INSERT`, `UPDATE`, and `DELETE` statements in an order determined by Hibernate to satisfy dependencies and constraints.

### How Does Flush Differ from Commit?

```java
session.flush(); // SQL has executed, but transaction is still active.
tx.commit();     // Confirms the transaction.
```

After flush, another transaction usually **cannot see** uncommitted data under common isolation levels, while the current transaction can read the newly written state. On `rollback`, flushed SQL statements are also undone per database transaction semantics.

### When Does Hibernate Auto-Flush?

With Hibernate's typical `FlushMode.AUTO`, auto-flush can occur:

- Before transaction commit.
- Before ORM queries whose results need to account for related pending DML.
- Before certain native queries depending on specific APIs and configurations.

Do not assume every `SELECT` flushes or every `persist()` immediately inserts. With `FlushMode.MANUAL` or other modes, the application must clearly understand its flushing responsibilities.

## 7. How the Persistence Context Identifies a Newly Persisted Entity

Once an entity is managed, Hibernate associates the object with its mapped **entity identity** and state in the context. This allows subsequent operations to use the same instance.

Example with `SEQUENCE` and an allocated identifier:

```java
Customer customer = new Customer("hoa@example.test", "Hoa");
session.persist(customer);

Long id = customer.getId();
Customer found = session.find(Customer.class, id);

System.out.println(found == customer); // Typically: true.
```

`find()` can immediately return the managed instance without a new `SELECT`. Therefore, reading back with the same Session **is not a reliable test** to verify whether data has been sent to the database or committed.

To verify committed data, you need to complete the transaction, use a new Session/transaction with an appropriate read mechanism, and consider isolation/caching. In integration tests, a real database can be used to observe this behavior.

### Modifying Properties After persist

```java
session.persist(customer);
customer.rename("Hòa Nguyễn");
```

For a new entity not yet inserted, Hibernate can use **the final value** when generating the INSERT. It does not necessarily issue an `INSERT` with the old name followed by an `UPDATE` with the new name. Exact SQL depends on flush timing, enhanced dirty tracking, generator, and mapping.

For an entity already flushed/inserted and then modified further within the same Session, Hibernate can issue an `UPDATE` on a subsequent flush if needed.

## 8. When Identifier Keys Are Assigned Depending on the Generator

A common mental mistake is equating **"has an ID" = "has been INSERTed"**. In Hibernate, the generator determines when the ID can be established.

| Strategy | Declaration Example | ID Source | Impact on INSERT Timing |
|---|---|---|---|
| `SEQUENCE` | `@GeneratedValue(strategy = SEQUENCE)` | Database sequence; Hibernate may allocate in blocks | Usually fetches/allocates ID before INSERT and can defer INSERT until flush |
| `IDENTITY` | `@GeneratedValue(strategy = IDENTITY)` | Database identity/auto-increment column | Usually needs early INSERT to know the ID; INSERT batching may be limited |
| `UUID` | `@GeneratedValue(strategy = UUID)` | Provider/Hibernate generates UUID | Can generate ID in application before INSERT; requires Jakarta Persistence 3.1+ |
| Assigned ID | `@Id`, without `@GeneratedValue` | Application assigns before persist | ID already exists in Java, though record may not be INSERTed yet |
| `TABLE` | `@GeneratedValue(strategy = TABLE)` | Identifier allocation table | Incurs extra ID-table access logic; behavior depends on provider |

### SEQUENCE: ID Known Before the Row Exists

```java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE)
private Long id;
```

With this generator, Hibernate can usually fetch a sequence value or allocate from an existing pool. Even though `id` is already non-`null` after `persist()`, the `INSERT` statement may still sit in the queue.

For sequences, **allocated ID values can be skipped if a transaction rolls back**. Database sequences generally do not undo counter increments on rollback, so ID gaps are normal and should not be treated as data loss.

### IDENTITY: INSERT May Need to Run Early

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

Because the ID is generated by the database during the INSERT, Hibernate usually has to send the INSERT to obtain the ID before completing certain steps. Therefore, **you cannot promise that `persist()` always avoids a JDBC INSERT**.

Under certain circumstances (such as flush mode and an unstarted transaction), Hibernate has more complex rules for deferring IDENTITY handling. The safe approach is **not to depend on line-by-line SQL timing** unless there is an explicit control requirement.

### UUID: ID Can Be Generated Application-Side

With Jakarta Persistence 3.1 and supporting Hibernate:

```java
@Id
@GeneratedValue(strategy = GenerationType.UUID)
private UUID id;
```

The provider generates the UUID without needing an incrementing sequence. This decouples ID allocation from INSERT, though it does not eliminate transactions, unique/primary key constraints, or database foreign key checks.

### Assigned ID: Do Not Confuse with Generated ID

```java
@Id
private UUID id = UUID.randomUUID();
```

Here the application assigns the UUID itself. Do not use `@GeneratedValue` simultaneously for assigned ID logic. When calling `persist()`, the entity becomes managed and scheduled for saving, but the ID already existed as soon as the constructor/field initializer ran.

**Choosing a generator is an identity and performance decision**, not a substitute for the lifecycle management semantics of `persist()`.

## 9. CascadeType.PERSIST: Persisting an Entire Entity Graph

In real applications, a new entity often contains new child entities. For example, a customer is created along with initial notes:

```text
Customer (new)
  ├── CustomerNote("Contact in the morning") (new)
  └── CustomerNote("Prefer email")           (new)
```

If `CascadeType.PERSIST` is configured on the appropriate association, calling `persist(customer)` can propagate `persist` to the new notes.

### 9.1. Child Entity

```java
package com.example.crm;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer_notes")
public class CustomerNote {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(name = "note_text", nullable = false, length = 500)
    private String noteText;

    protected CustomerNote() {}

    public CustomerNote(Customer customer, String noteText) {
        this.customer = customer;
        this.noteText = noteText;
    }
}
```

### 9.2. Collection Declaration in Customer

Add to the `Customer` class in the example:

```java
import jakarta.persistence.CascadeType;
import jakarta.persistence.OneToMany;
import java.util.ArrayList;
import java.util.List;

@OneToMany(
    mappedBy = "customer",
    cascade = CascadeType.PERSIST
)
private List<CustomerNote> notes = new ArrayList<>();

public void addNote(String text) {
    notes.add(new CustomerNote(this, text));
}
```

Here `mappedBy = "customer"` points to the `CustomerNote.customer` attribute; the child is the owning side of the `customer_id` foreign key. The `addNote(...)` method ensures the child always knows its owner.

### 9.3. Persisting a New Aggregate

```java
Customer customer =
    new Customer("minh@example.test", "Minh");

customer.addNote("Contact in the morning");
customer.addNote("Prefer email");

session.persist(customer);
// CascadeType.PERSIST propagates to the new CustomerNote instances.
```

Within the transaction, Hibernate can execute:

```sql
INSERT INTO app_customers (...);
INSERT INTO customer_notes (customer_id, note_text) VALUES (...);
INSERT INTO customer_notes (customer_id, note_text) VALUES (...);
```

Exact statement order depends on generators and the action queue, but Hibernate must satisfy foreign key links during writes.

### Cascade Does Not Mean "Auto-Save Every Referenced Object"

Without `cascade = PERSIST` or `ALL` on the required association, calling `persist(customer)` **does not automatically persist every transient child** that customer points to. Specifically, when a new entity has a mandatory `@ManyToOne` relationship to another unsaved entity, Hibernate can report a transient association error.

For example, with an order pointing to an existing customer:

```java
Order order = new Order(existingCustomer);
session.persist(order);
```

If `existingCustomer` is an entity that already has a valid ID, the application can load it in the Session or use `getReference(...)` appropriately. Do not carelessly configure `CascadeType.PERSIST` on `@ManyToOne` to Customer just so Hibernate auto-saves everything, because `Customer` usually has an independent lifecycle shared across many orders.

### Cascade and Transactions

`CascadeType.PERSIST` only describes propagating **the persist operation**, not a mechanism that creates a new transaction for each child. The SQL statements belong to the same transaction when persisted in one unit of work. If the transaction rolls back, both parent and child changes in that transaction are undone.

## 10. How persist Differs from merge, remove, detach, and refresh

These methods all operate on the entity lifecycle, yet are not interchangeable.

| Method | Purpose | Typical Input | Key Result |
|---|---|---|---|
| `persist(entity)` | Brings a **new** entity into the Persistence Context | Transient/new | The same instance becomes managed; method returns `void` |
| `merge(entity)` | Copies state from a new/detached object into a managed instance | New or detached per JPA rules | **Returns a managed instance**; passed-in object does not itself become managed |
| `remove(entity)` | Marks a managed entity for deletion | Managed | SQL DELETE may occur on flush |
| `detach(entity)` | Removes an entity from the Persistence Context | Managed | Hibernate stops tracking changes on the detached object |
| `clear()` | Clears all entities from the context | Session/EntityManager | All managed entities become detached; unflushed changes can be lost |
| `refresh(entity)` | Reloads a managed entity's state from the database | Managed | Can overwrite in-memory changes |

### Why Not Use persist for a Detached Entity?

Suppose:

```java
Customer customer;
try (Session session = factory.openSession()) {
    customer = session.find(Customer.class, existingId);
}
// Session closed. customer is now detached.
```

In a new Session, calling:

```java
session.persist(customer);
```

is **the wrong operation** if `customer` represents an existing row. In Hibernate, this case can lead to `PersistentObjectException` or an equivalent error, sometimes wrapped in a JPA exception. The JPA specification may report `EntityExistsException` at the `persist` call or at flush/commit time.

If the business logic wants to apply changes from a detached entity, it can:

```java
Customer managed = session.merge(customer);
// managed is the return value, not guaranteed to be the same object as customer.
```

However, `merge()` is not a "universally safe upsert command"; it carries cascade rules, version/concurrency behavior, and the risk of unintended data overwrites. Many applications prefer loading the managed entity by ID and applying valid changes from a DTO, rather than merging entire user-submitted data.

### Do Not Confuse persist with Legacy save()

Hibernate once popularized `session.save(...)`, which returned an identifier value in the older API. APIs such as `save`, `update`, and `saveOrUpdate` have been changed or deprecated/removed in newer Hibernate generations. For projects using modern Jakarta Persistence/Hibernate, **`persist()` is the standard operation** when saving a new entity.

Do not use "whether the method returns an ID" to deduce whether data has been committed. ID generation and transaction lifecycle remain independent.

## 11. Error Scenarios with persist()

### 11.1. Entity Without a Valid @Id

A class without an `@Entity` mapping or appropriate identifier cannot be managed by Hibernate as a normal entity:

```java
public class PlainCustomer {
    private String name;
}
```

Calling `session.persist(new PlainCustomer())` does not turn an arbitrary Java class into an entity. The provider requires valid mapping metadata.

### 11.2. Passing null to a NOT NULL Field

```java
Customer invalid = new Customer(null, "Lan");
session.persist(invalid);
```

With an `email NOT NULL` schema, the transaction can fail when Hibernate checks nullability/validation or when the database executes the INSERT. Do not assume the exception always appears right at the `persist()` line.

To fail earlier, you can validate in the constructor/service and use Jakarta Validation if configured in the project:

```java
if (email == null || email.isBlank()) {
    throw new IllegalArgumentException("Email is required");
}
```

Java-side checks support user experience; `NOT NULL` constraints in the database protect data when other writers exist.

### 11.3. Unique Constraint Violation

For example, two customers with the same email:

```java
session.persist(new Customer("lan@example.test", "Lan 1"));
session.persist(new Customer("lan@example.test", "Lan 2"));
```

If the database has a unique constraint on `email`, the second write will be rejected when the INSERT runs. With generators that can defer INSERT, the error may **only appear at flush/commit**, not immediately at `persist()`.

When catching a SQL/Hibernate exception inside a transaction, you should roll back and **not continue using the Session as if no error happened**.

### 11.4. Relationship to an Unpersisted Transient Entity

Example:

```java
Customer customer = new Customer("mai@example.test", "Mai");
PurchaseOrder order = new PurchaseOrder(customer);

session.persist(order);
// customer remains transient if not appropriately persisted/cascaded.
```

If the mapping requires a foreign key to an existing `Customer` and customer has not been saved, Hibernate can report `TransientPropertyValueException` or an error about an unsaved transient object. The solution is to design clear **aggregate boundaries and cascades**, or persist the customer before persisting the order.

Do not enable cascades everywhere to mask errors: a relationship to a shared catalog/customer should generally not automatically create the referenced record when another entity is persisted.

### 11.5. Attempting to Persist a Detached Entity as New

An entity that already has an identifier and corresponds to a database row should not be treated arbitrarily as transient. Hibernate can detect the detached state and reject it. When the state is unclear, use `session.contains(entity)` to know **whether the object is managed by the current Session**; note that `contains == false` can mean either **transient or detached**, without distinguishing the two.

### 11.6. Foreign Key Violation

Even when an ID is assigned, an association with an FK to a non-existent entity can still cause the INSERT to fail. `@ManyToOne(optional = false)` or `@JoinColumn(nullable = false)` does not automatically create the target record. You must ensure the referenced entity is valid and the FK constraint exists in the schema.

## 12. Transaction Rollback Does Not "Undo" Java Memory

Suppose:

```java
Customer customer = new Customer("test@example.test", "Test");

try (Session session = factory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        session.persist(customer);
        session.flush(); // INSERT may have already run.

        throw new IllegalStateException("Simulated failure");
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
    }
}
```

The database will roll back changes belonging to the transaction per database transactional mechanics. However, the Java object `customer` still exists in RAM and may **still hold an ID value assigned by Hibernate**.

**Transaction rollback does not rewind constructors, setters, or generator state on Java objects.** After rollback:

- Do not conclude a record exists solely because `customer.getId() != null`.
- Do not assume you can keep working with the same Session like a clean transaction.
- Generally, close the Session after an error and create a new unit of work if a retry is needed.
- If retrying entity creation, determine how application-assigned IDs, sequences, identities, and idempotency behave.

In particular, if a transaction rolls back after an ID was allocated via a sequence, the database may still increment the sequence; **ID gaps are normal**.

## 13. Lifecycle Callbacks Around persist()

Jakarta Persistence provides callbacks such as `@PrePersist` and `@PostPersist`.

Example of auto-assigning creation time:

```java
import jakarta.persistence.Column;
import jakarta.persistence.PrePersist;
import java.time.Instant;

@Column(name = "created_at", nullable = false)
private Instant createdAt;

@PrePersist
protected void onCreate() {
    if (createdAt == null) {
        createdAt = Instant.now();
    }
}
```

This snippet goes inside the `Customer` entity and requires the table to have an appropriate `created_at` column.

### Distinguishing the Two Callbacks

| Callback | Meaning |
|---|---|
| `@PrePersist` | Runs while processing the persist operation, before the new entity is inserted; commonly used to initialize data |
| `@PostPersist` | Runs after the corresponding INSERT has taken place; exact timing can be at persist/flush/commit depending on generator and provider |

With database-generated IDs via `IDENTITY`, when the ID is available and when callbacks fire can differ from `SEQUENCE`. Do not design callbacks that rely on an execution order not guaranteed by the specification across all providers.

Callbacks should keep logic concise and avoid calling HTTP services or creating external side effects outside the transaction without consistency guarantees. If you need to emit events to another system after data commits, consider a **transactional outbox** or an appropriate post-commit event mechanism instead of sending directly inside `@PrePersist`.

## 14. persist() and Dirty Checking: Changes Before/After INSERT

An important reason for the managed state is that Hibernate can track the object after persist.

Example:

```java
Customer customer = new Customer("hoa@example.test", "Hoa");
session.persist(customer);

customer.rename("Hoa Nguyễn");
session.flush();
```

On the first flush, Hibernate can generate a single INSERT containing `display_name = 'Hoa Nguyễn'`, depending on SQL execution timing. If already inserted earlier, another flush can emit an UPDATE to synchronize changes.

For an existing entity that is already managed:

```java
Customer customer = session.find(Customer.class, customerId);
customer.rename("New name");
// Calling session.persist(customer) again is not required.
```

Hibernate uses dirty checking to detect updates on flush. **`persist()` is not a "save changes" command to call after every setter**; its purpose is to transition a **new entity** into the managed state.

### Do Not Confuse clear with flush

```java
session.persist(customer);
session.clear();
```

If changes are still pending and unflushed, `clear()` can discard unsynchronized changes. Therefore, if you intentionally want to free the Persistence Context in batch processing, you usually use:

```java
session.flush();
session.clear();
```

aligned with designed transaction boundaries. `clear()` detaches all entities from the Session, ending automatic dirty checking for those objects.

## 15. When Does an Entity Become Detached?

After a successful `persist()` and transaction commit, an entity can remain **managed if the Session is still open**. An entity only becomes detached when it leaves the persistence context:

```java
Customer customer = new Customer("an@example.test", "An");

try (Session session = factory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        session.persist(customer);
        tx.commit();

        System.out.println(session.contains(customer));
        // Session still open: typically true.
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}

// Session closed: object is no longer managed by the old context.
customer.rename("New An");
// Only modifies the Java object; does not auto-emit UPDATE.
```

If you want to save changes from outside the context, do not blindly call `persist(customer)`. You can open a new transaction, load the Customer by ID, and modify state on the managed entity:

```java
try (Session session = factory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        Customer managed =
            session.find(Customer.class, customer.getId());

        if (managed == null) {
            throw new IllegalArgumentException("Customer not found");
        }

        managed.rename("New An");
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

Loading and applying changes to a managed entity gives the application control over which fields can be modified and takes advantage of optimistic locking if the model has `@Version`.

## 16. Creating a New Entity in Spring with @Transactional

In applications using Spring Data JPA or Spring ORM, you generally should not manually open/close a `Session` inside a service whose transactions are already managed by the framework.

Example using standard `EntityManager`:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerApplicationService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public Long register(String email, String displayName) {
        Customer customer = new Customer(email, displayName);
        entityManager.persist(customer);

        // With SEQUENCE, the ID is usually already assigned.
        return customer.getId();
    }
}
```

In this situation:

1. The framework opens or joins a transaction per configuration.
2. `EntityManager` participates in the Persistence Context bound to the appropriate transaction.
3. `persist()` places the new entity into the context.
4. When the method finishes successfully, the transaction interceptor typically flushes and commits per framework rules.

Do not interpret `register()` returning an ID as meaning it committed right at the `return` statement. The commit happens in the transaction management wrapper outside the method and can still fail due to constraints or the database.

**Note:** Spring's `@Transactional` operates via proxies and has rules regarding self-invocation, propagation, and rollback rules. That pertains to Spring transaction management and does not change the core meaning of `EntityManager.persist()`.

## 17. Multiple New Entities and INSERT Ordering

Suppose you need to create a new order with multiple line items:

```text
PurchaseOrder (new)
    ├── PurchaseOrderLine (new)
    ├── PurchaseOrderLine (new)
    └── PurchaseOrderLine (new)
```

To write valid data, the foreign key of `PurchaseOrderLine` must reference the order. If `CascadeType.PERSIST` is used on a collection with properly owned relationships, Hibernate can organize writing parent/children within the same unit of work.

Principles:

- Ensure each child points to the parent on **the foreign-key owning side**, rather than only adding the child to the inverse collection.
- Only cascade PERSIST to entities that **truly belong to the lifecycle** of the aggregate and are newly created with it.
- Do not try to force INSERT ordering by calling `flush()` after every single entity without a clear requirement; doing so reduces JDBC batching opportunities and increases round-trips.
- Do not assume `persist(order)` automatically guarantees every FK in the entire graph is valid; Hibernate and the database can still reject invalid associations.

For large data volumes, batch processing needs to limit the number of managed entities in the context. Calling `persist()` on hundreds of thousands of entities and keeping them all managed until the end of a job can spike RAM and flush overhead. Design chunks, flush/clear, and transactions to align with atomicity requirements.

## 18. Illustrating with SQL Logs

To understand when `persist()` happens, you can observe Hibernate SQL while running a test application.

In Hibernate ORM 6.x, commonly used logging categories are:

```properties
# Example application-level logging configuration:
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

The example above uses Spring Boot properties syntax. In other systems, logger configuration depends on Log4j2, Logback, or the framework in use.

With `SEQUENCE`, a trace might look like:

```text
Application: new Customer(...)
Application: session.persist(customer)
SQL:         select nextval('app_customer_seq')
Application: customer.getId() -> 101
Application: customer.rename(...)
Application: tx.commit()
SQL:         insert into app_customers
             (display_name, email, id) values (?, ?, ?)
JDBC:        commit
```

This is an **illustrative trace**, not a fixed SQL schedule across all environments. ID generator optimizers may allocate from a pool without calling `nextval` on every entity, and Hibernate can auto-flush before commit or queries.

**Operational warning:** JDBC bind parameter logs can contain personal information or sensitive data. Enable them only in controlled test environments; do not leave verbose logging enabled indiscriminately in production.

## 19. Distinguishing the Effects of persist, flush, commit, and close

| Operation | Responsible Party | Primary Effect | Means Database Committed? |
|---|---|---|---|
| `new Entity(...)` | JVM/application | Creates transient object | No |
| `persist(entity)` | Hibernate/JPA | Brings new entity into Persistence Context and schedules save | No |
| `flush()` | Hibernate | Issues pending SQL within the transaction | No |
| `commit()` | Transaction manager/database | Confirms transaction after required operations complete | Yes, if commit actually succeeds |
| `close()` | Session/EntityManager lifecycle | Releases Persistence Context and resources | Does not substitute for commit |

Reading this table top to bottom is a quick way to separate "I called persist, why don't I see data?" errors from transaction, flush, or schema constraint issues.

## 20. Common Misconceptions

### "persist() is an immediate INSERT"

Not always true. With many generators, Hibernate can defer INSERT until flush. With `IDENTITY`, INSERT may occur early. Separate **managed transition** from **JDBC execution**.

### "A non-null ID means it was saved successfully"

False. `SEQUENCE`, UUID, or assigned IDs can all produce an ID **before INSERT or commit**.

### "persist returns the primary key"

False for Jakarta Persistence/Hibernate's `persist()` API: it returns `void`. You read the ID from the entity after the generator assigns it, or use a different API/strategy as needed.

### "After persist, you must call persist again every time you set a field"

No. While the entity is managed, Hibernate tracks changes; dirty checking/flush handles updates.

### "Persisting an entity with associations will always save the entire graph"

No. Cascade propagates only when **explicitly configured**; `@ElementCollection` value elements and entity associations have different lifecycle rules.

### "Persisting a detached entity is the same as merge"

No. `persist()` is for new entities; `merge()` copies state into a managed instance and returns that instance. The two methods have different semantics and risks.

### "Flush is commit"

No. Flush synchronizes SQL within the transaction; rollback can undo flushed changes.

### "Rollback clears the ID and returns the object to the exact state before persist"

No. Transaction rollback affects the database, not rewinding every value inside Java objects; generators like sequences may have already assigned an ID.

### "When the Session closes, the newly persisted record is lost"

Not if the transaction has committed successfully. `close()` only ends the Persistence Context; committed records remain in the database.

### "contains(entity) == false means the object does not exist in the DB"

No. `contains()` only tells you whether the entity is managed by **the current Persistence Context**. A detached entity may still exist in the database.

## 21. Hands-On Exercise: Tracking an Entity Through States

Design an exercise using the `Customer` entity from above.

### Part A — Bringing a New Entity into the Context

1. Create `Customer customer = new Customer(...)`.
2. Open a Session and transaction.
3. Call `session.contains(customer)` before `persist()`.
4. Call `session.persist(customer)`.
5. Call `session.contains(customer)` again.
6. Print `customer.getId()` to observe `SEQUENCE` generator behavior.

Expected managed state behavior: before persist, the entity is not in the context; after a successful persist, the entity is managed.

### Part B — Flush and Rollback

In a test transaction:

```java
Customer customer =
    new Customer("rollback@example.test", "Rollback Case");

try (Session session = factory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        session.persist(customer);
        session.flush();

        // Cancel changes even though INSERT may have executed.
        tx.rollback();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

Check the database in a new unit of work to see whether the record exists. Observe that `customer.getId()` may still hold an ID value. **Do not treat that ID as proof that persist committed.**

### Part C — Calling persist on a Detached Entity

1. Persist and commit a Customer.
2. Close the Session; keep the Java object.
3. Open a new Session and try calling `persist(...)` on the object that already has an ID.
4. Observe the provider's error/semantics.
5. Rewrite the service to load the managed entity by ID and update the fields that need changing.

Do not run this exercise directly against production data; transaction and unique constraint errors can occur intentionally during practice.

### Part D — Cascade PERSIST

1. Create a Customer and two new CustomerNotes.
2. Use `addNote(...)` to set both the list and the FK owning side.
3. Persist Customer in a transaction with `cascade = PERSIST`.
4. Verify after commit that there is one customer row and two note rows with the same `customer_id`.
5. Try removing cascade on the relationship, then observe the difference between the parent and the unsaved new children.

### Self-Check Questions

1. Why does `session.persist(customer)` not necessarily issue an `INSERT` immediately?
2. How does `session.contains(customer)` differ before and after persist?
3. With `GenerationType.SEQUENCE`, does already having an ID mean the transaction has committed?
4. When `flush()` succeeds but `rollback()` occurs, does the record still exist?
5. Why should a detached entity not be passed directly into `persist()`?
6. Does `CascadeType.PERSIST` cause every `@ManyToOne` to automatically persist the target entity?
7. After a Session closes, does modifying a field on the Java entity automatically issue SQL?
8. At what point can a unique constraint error appear if Hibernate defers INSERT?

**Hints:** (1) write-behind/flush; (2) from unmanaged to managed; (3) not yet; (4) changes in a rolled-back transaction are undone; (5) persist is for new entities, not reattaching detached ones; (6) only propagates on configured associations; (7) no; (8) possibly at flush/commit.

## 22. Key Principles to Remember

1. **`new` creates a transient object; `persist()` transitions a new entity to the managed state** inside the Persistence Context.
2. **`persist()` is neither `INSERT` nor `COMMIT`.** SQL may be emitted on flush or earlier depending on generator, queries, and flush mode.
3. **Managed entities are tracked by Hibernate**, with an identity map and dirty checking; there is no need to call persist again on every field edit.
4. **ID generation is a separate step.** `SEQUENCE` or UUID can assign an ID before INSERT; `IDENTITY` may require an early INSERT.
5. **The transaction must commit successfully** for changes in the database to be confirmed. Flush does not replace commit; rollback does not rewind Java objects.
6. **Cascade PERSIST is a choice for configured relationships**, not a way to auto-save every referenced object.
7. **Persist is only for new entities.** For detached data, understand `merge()` or load a managed entity and apply business changes.
8. **A Persistence Context has a finite lifetime.** After `detach/clear/close`, objects are no longer tracked automatically; `contains(false)` does not prove a record is absent from the DB.
9. **Exceptions can arrive late.** Constraints, FKs, and unique checks may only be evaluated when SQL runs at flush/commit, so transaction boundaries and rollback must be handled properly.
10. **Measure real behavior on your target Hibernate version and database**, especially when using IDENTITY, cascading, batching, or custom flush modes.

When faced with the question "I called `persist()`, why isn't the data showing up?", break the process into three questions: **Is the entity managed yet, has the SQL flushed yet, and has the transaction committed successfully?** That separation is the key to debugging the entity lifecycle in Hibernate ORM.

### Official Documentation for Further Reading

- [Hibernate ORM User Guide — Persistence Context](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#pc)
- [Hibernate ORM User Guide — Making entities persistent](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#pc-persist)
- [Hibernate ORM User Guide — Flushing](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#flushing)
- [Hibernate ORM User Guide — Identifier generation](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#identifiers)
- [Hibernate ORM Javadocs — Session](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/Session.html)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
