# Persisting a New Entity with persist in JPA

In the Java Persistence API (JPA), a Java object created with `new` does not automatically become a row in the database. When an application wants to **create a new entity**, the central method is **`EntityManager.persist(entity)`**. This call is the transition point from the **new/transient** state to **managed** within a **persistence context**.

However, the following three events are **not synonymous**:

1. `persist`: JPA takes management of a new entity.
2. `INSERT`: the provider sends the data write statement to the database at an appropriate time.
3. `COMMIT`: the transaction is confirmed successfully.

Understanding the difference correctly helps avoid common mistakes: assuming having an ID means the row is saved, forgetting to open a transaction, calling `persist` on a detached entity, failing to save child entities due to missing cascade, or emitting a success notification before the database commits.

This lesson belongs to the **Entity Lifecycle** chapter in the *Data Persistence Relational Access ORM JPA* topic, focusing on using `persist` with new entities, identifier generation, transactions, the persistence context, relationships, and real-world deployment scenarios.

## 1. From a Java Object to a Managed Entity

Suppose the application creates a customer:

```java
Customer customer = new Customer(
    "Nguyễn An",
    "an@example.com"
);
```

After the `new` statement:

- Java has allocated an object on the heap.
- Fields hold the name and email data.
- No persistence call has been made to manage the object yet.
- There is no basis to conclude the database has a corresponding row.
- If using an auto-generated ID, `customer.getId()` is usually `null`.

When calling:

```java
entityManager.persist(customer);
```

the new object transitions to the **managed** state if the operation is valid. The provider knows it must save the persistent state of the object in an appropriate transaction.

```text
             new Customer(...)
                    |
                    v
              NEW / TRANSIENT
           Not yet managed by JPA
                    |
                    | em.persist(customer)
                    v
                 MANAGED
           Belongs to persistence context
           May be waiting for INSERT
                    |
                    | flush / INSERT (timing depends on provider)
                    v
          ROW IN TRANSACTION
                /        \
               /          \
          rollback       commit
             |              |
             v              v
        Changes not      Data confirmed
        confirmed        in the DB
```

**Key takeaway:** `persist` describes **entity lifecycle** behavior, not merely another way to write SQL `INSERT INTO`.

## 2. Declaring a Persistable Customer Entity

### 2.1. Complete Entity

```java
package com.example.shop.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 150)
    private String fullName;

    @Column(name = "email", nullable = false, unique = true, length = 254)
    private String email;

    protected Customer() {
        // No-arg constructor for JPA.
    }

    public Customer(String fullName, String email) {
        if (fullName == null || fullName.isBlank()) {
            throw new IllegalArgumentException(
                "Invalid customer name"
            );
        }
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException(
                "Invalid email"
            );
        }

        this.fullName = fullName;
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public String getEmail() {
        return email;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException(
                "Invalid customer name"
            );
        }
        this.fullName = newName;
    }
}
```

Each annotation has a specific role:

| Annotation | Meaning |
|---|---|
| `@Entity` | Class mapped as a JPA entity |
| `@Table` | Target table name |
| `@Id` | Entity identifier attribute |
| `@GeneratedValue` | ID generated according to the configured strategy |
| `@Column(nullable = false)` | Expresses non-null constraint for mapping/schema |
| `@Column(unique = true)` | Expresses uniqueness on the column during schema generation |
| Constructor `protected Customer()` | Allows JPA to instantiate the entity |
| Business constructor | Ensures valid initial data |

With `@Id` placed on a field, the entity defaults to **field access**; JPA can access persistent fields directly instead of requiring public setters. A public/protected no-argument constructor is a basic part of the standard class-based JPA entity contract.

### 2.2. Illustrative SQL Schema

```sql
CREATE TABLE customer (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(254) NOT NULL,
    CONSTRAINT uq_customer_email UNIQUE (email)
);
```

This is **conceptual DDL**. Identity syntax, sequence generation, column types, and SQL details vary by database and dialect. In projects using migrations (Flyway/Liquibase), the actual schema must match the entity mapping.

When saved successfully, a row might look like:

| id | full_name | email |
|---:|---|---|
| 101 | Nguyễn An | an@example.com |

The ID value 101 is illustrative only; there is no guarantee JPA will assign that exact number.

## 3. Persisting with a Resource-Local Transaction

A Java SE application using an application-managed `EntityManager` might write:

```java
package com.example.shop.service;

import com.example.shop.persistence.Customer;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public class CustomerService {

    private final EntityManagerFactory emf;

    public CustomerService(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public Long register(String name, String email) {
        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                Customer customer = new Customer(name, email);
                em.persist(customer);

                // Intentional synchronization in the example.
                em.flush();
                Long createdId = customer.getId();

                tx.commit();
                return createdId;
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        } finally {
            em.close();
        }
    }
}
```

The flow proceeds as follows:

1. `EntityManagerFactory` creates an `EntityManager` for the unit of work.
2. `tx.begin()` opens a resource-local transaction.
3. The constructor creates `Customer` in the **new** state.
4. `em.persist(customer)` puts `Customer` into the **managed** state.
5. `em.flush()` synchronizes pending changes in the transaction with the database.
6. `customer.getId()` reads the ID assigned by the provider according to the mapping.
7. `tx.commit()` confirms the transaction.
8. `em.close()` ends the lifecycle of the application-managed `EntityManager`.

In production code, `EntityManagerFactory` is usually shared long-term; do not create/close the factory for every customer registration.

### 3.1. Should You Always Call flush Before commit?

**No.** In normal CRUD transactions, JPA/the provider synchronizes data when the transaction commits appropriately. Manual `flush` is used when an explicit synchronization point is needed, such as detecting a constraint violation earlier or fetching database-generated state before subsequent operations.

With `GenerationType.IDENTITY`, the provider may have to **INSERT early** to retrieve the auto-generated ID. Thus, in some environments, SQL INSERT can appear immediately at or near the `persist` call without waiting for `flush`.

Conversely, with sequence or pre-allocation mechanisms, the provider may know the ID while still not having inserted the row yet.

### 3.2. Why Must Error Handling Encompass commit?

A SQL or constraint error is **not necessarily thrown at the `persist` line**. It may surface at `flush` or `commit`, so the error-handling boundary must cover the entire transaction.

After a transaction rolls back due to a persistence error, you should not keep the same `EntityManager` and assume the old state remains safe for a new write attempt. End the unit of work and create a new transaction/context according to your design.

## 4. Distinguishing New, Managed, and Committed Data

### 4.1. Timeline Milestones

```text
T0: customer = new Customer(...)
    -> NEW / TRANSIENT

T1: em.persist(customer)
    -> MANAGED in persistence context

T2: Provider executes SQL INSERT
    -> Change processed by DB within transaction

T3: tx.commit() succeeds
    -> Transaction is confirmed
```

| Milestone | What Can Be Affirmed | What Cannot Yet Be Affirmed |
|---|---|---|
| After `new` | Java instance has been created | A new row exists in the database |
| After `persist` | New instance becomes managed if valid | SQL has run and been committed |
| After `flush` | Pending data is synchronized within the transaction | Transaction has committed |
| After `commit` | Transaction is confirmed successfully | External side effects outside the DB are automatically synchronized |

Example:

```java
tx.begin();

Customer customer = new Customer("An", "an@example.com");
em.persist(customer);
em.flush();

tx.rollback();
```

Even though `INSERT` may have executed, **rollback cancels the write result in the transaction**. Thus `flush()` is not `commit()`.

### 4.2. EntityManager.contains Checks Managed State

```java
Customer customer = new Customer("An", "an@example.com");

System.out.println(em.contains(customer)); // false.

em.persist(customer);

System.out.println(em.contains(customer)); // true.
```

`contains` answers the question **does this instance belong to the current persistence context?**; it does not verify that the transaction has committed.

Another object, even with identical data, is not automatically managed:

```java
Customer a = new Customer("An", "an@example.com");
Customer b = new Customer("An", "an@example.com");

em.persist(a);

System.out.println(em.contains(a)); // true.
System.out.println(em.contains(b)); // false.
```

Do not confuse equality of email or name with JPA entity identity.

### 4.3. Identity Map After ID Assignment

```java
em.persist(customer);
em.flush();

Customer found = em.find(Customer.class, customer.getId());

System.out.println(found == customer); // true.
```

Within the same persistence context, each persistent identity has one managed Java instance. `find` can return the exact persisted entity rather than creating another object.

However, re-reading immediately in the **same context** is not proof that the row is committed. To verify durable data, commit and then read from a new context.

## 5. Dirty Checking After Persist

An important advantage of the managed state:

```java
tx.begin();

Customer customer = new Customer(
    "An",
    "an@example.com"
);

em.persist(customer);

customer.rename("Nguyễn An");

tx.commit();
```

After `persist`, `Customer` is managed. When the application changes `fullName`, the provider can recognize the new state and synchronize it at flush/commit. There is no need to call `persist` again after every setter.

The SQL may vary depending on INSERT timing:

```text
Case A: Delayed INSERT
    persist -> rename -> INSERT with final full_name

Case B: IDENTITY requiring early INSERT
    persist -> initial INSERT -> rename -> UPDATE if needed
```

Do not assume a single `persist` call definitely emits exactly one SQL statement. **The behavior that matters is that the final state is validly synchronized**, not a fixed number of INSERT/UPDATE statements.

### 5.1. After Detach, Edits Are Not Automatically Saved

```java
em.persist(customer);
em.flush();
em.detach(customer);

System.out.println(em.contains(customer)); // false.

customer.rename("Name while detached");
// Old context does not automatically dirty-check this change.
```

Similarly, `em.clear()` detaches all managed entities; when an application-managed `EntityManager` closes, instances are no longer managed by that context. To update a detached entity, find a managed instance or use `merge` intentionally.

## 6. Identifiers and Key Generation Strategies

The ID is mapped with `@Id`. `@GeneratedValue` specifies how the provider generates IDs for new entities.

### 6.1. IDENTITY

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

Typically uses the database's identity/auto-increment mechanism. A sequence of events might be:

```text
new Customer(id = null)
       |
       | persist
       v
INSERT into database -> database generates id
       |
       v
customer.id = 101
```

The provider may need to issue INSERT early to obtain the ID. This can affect JDBC batch insert capabilities.

### 6.2. SEQUENCE

```java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "customer_gen"
)
@SequenceGenerator(
    name = "customer_gen",
    sequenceName = "customer_sequence",
    allocationSize = 50
)
private Long id;
```

With databases supporting sequences, the provider can allocate IDs before INSERT, sometimes pre-allocating a block of IDs to reduce round trips.

`allocationSize` must match the actual schema/sequence. Gaps in the ID sequence after rollbacks or due to provider pre-allocation are normal; do not use IDs as contiguous business sequence numbers.

### 6.3. TABLE

```java
@Id
@GeneratedValue(strategy = GenerationType.TABLE)
private Long id;
```

The provider uses an identifier-generation table; this approach can introduce extra contention and database operations compared to sequence/identity, depending on the DBMS.

### 6.4. AUTO

```java
@Id
@GeneratedValue(strategy = GenerationType.AUTO)
private Long id;
```

The provider chooses an appropriate strategy. You cannot accurately predict DDL, ID assignment timing, or SQL without knowing the provider/dialect.

### 6.5. UUID

In Jakarta Persistence versions supporting the UUID strategy, such as Jakarta Persistence 3.1 and later, you can use:

```java
@Id
@GeneratedValue(strategy = GenerationType.UUID)
private java.util.UUID id;
```

Do not assume `GenerationType.UUID` exists in older JPA/`javax.persistence` projects. A UUID ID may appear in Java before SQL INSERT, yet the entity still needs `persist` and a successful commit to save data.

### 6.6. Comparison Table

| Strategy | Typical ID Source | Impact on persist |
|---|---|---|
| `IDENTITY` | DB generates at INSERT | May require early INSERT; may limit insert batching |
| `SEQUENCE` | DB sequence / pre-allocation | ID may be available before INSERT; supports batching in some environments |
| `TABLE` | ID generation table | Additional operations / potential contention |
| `AUTO` | Chosen by provider | Behavior varies across DBs |
| `UUID` | Provider generates UUID | Depends on version, column type, and mapping |

**A non-null ID does not mean the transaction has committed.** Even an application pre-assigned ID does not make an entity automatically managed.

## 7. Saving an Entity with an Application-Assigned ID

Not all IDs need to be auto-generated. For example, a country code:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "country")
public class Country {

    @Id
    @Column(length = 2)
    private String code;

    @Column(nullable = false)
    private String displayName;

    protected Country() {
    }

    public Country(String code, String displayName) {
        this.code = code;
        this.displayName = displayName;
    }
}
```

Creating a new one:

```java
Country country = new Country("VN", "Vietnam");
em.persist(country);
```

The `persist` call is still required, because an object with a manual ID **does not automatically become managed**.

If the database already contains `Country(code="VN")`, persisting a new entity with the same ID may cause the provider to throw `EntityExistsException` immediately or `PersistenceException` on flush/commit due to a primary key constraint. Do not use `persist` as an "insert if absent, update if present".

Note that a business key like `code` should be designed to be **immutable/stable**; arbitrarily changing the primary key of a managed entity is not a normal attribute modification.

## 8. How Do Persist and Merge Differ?

### 8.1. Input State and Output Instance

| Operation | Typical Input | Managed Instance After Call | Purpose |
|---|---|---|---|
| `em.persist(x)` | New entity | **x itself** | Starts the persistent lifecycle of a new entity |
| `em.merge(x)` | Detached or new entity | **Returned instance**, may differ from x | Copies state to a managed instance |
| `em.find(T.class, id)` | Entity type + ID | Returned instance | Loads/finds a managed entity |
| `em.remove(x)` | Managed entity | Moved to removed lifecycle | Requests row deletion |

`EntityManager.persist` has a **`void`** return type:

```java
em.persist(customer);

// Invalid: persist does not return Customer.
// Customer saved = em.persist(customer);
```

Unlike `merge`:

```java
Customer managed = em.merge(detached);
```

`merge` does not generally "turn the input detached instance itself into managed", but rather returns a managed instance for further operations.

### 8.2. Why Not Use Merge as a Default Upsert?

`merge` can take a new entity and create a managed copy, but that does not turn merge into an atomic upsert in all situations. For a detached object with an ID, the provider must resolve identity and existing state. Cascade graphs can also affect multiple entities.

A service whose purpose is **creating a new customer** should use `persist` to express intent clearly. A service whose purpose is **editing an existing customer** should usually load the managed entity by ID and apply the permitted fields.

### 8.3. Persisting a Detached Entity Can Fail

```java
Customer detached = loadInPreviousRequest();

em.persist(detached); // Not a portable reattach approach.
```

The provider may throw an exception because a detached entity already has a persistent identity. To update, use:

```java
Customer managed = em.find(
    Customer.class,
    detached.getId()
);

managed.rename(newName);
```

or `merge` when copying detached state is truly needed, without bypassing validation, authorization, and optimistic locking.

### 8.4. Spring Data save Is Not EntityManager.persist

`customerRepository.save(customer)` belongs to Spring Data JPA, not the standard `EntityManager` API. Depending on the new-entity detection strategy (ID, version, `Persistable`, etc.), the repository may choose persist or merge.

Therefore, do not equate:

```java
repository.save(customer);
```

with:

```java
em.persist(customer);
```

in every case. If using self-assigned IDs or entities without a version, check how the repository detects new entities.

## 9. Transactions in Spring or Jakarta EE

### 9.1. Jakarta EE and JTA

In a container-managed JTA environment:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.transaction.Transactional;

public class CustomerRegistrationService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public Long register(String fullName, String email) {
        Customer customer = new Customer(fullName, email);
        em.persist(customer);

        // Can flush if the use case requires early synchronization.
        em.flush();

        return customer.getId();
    }
}
```

The transaction is managed by the container. Do not call `em.getTransaction().begin()/commit()` or `em.close()` on a container-managed `EntityManager` as you would in resource-local mode.

Even when the method returns the ID, the commit may happen in the interceptor/container after the method body finishes. If commit fails, exceptions must be handled according to the service contract.

### 9.2. Spring Service

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerRegistrationService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public Long register(String fullName, String email) {
        Customer customer = new Customer(fullName, email);
        em.persist(customer);
        return customer.getId();
    }
}
```

`@Transactional` here is a Spring annotation, not a JPA method. The framework coordinates the transaction and the `EntityManager`/context.

In a Spring setup using proxy-based transactions, **self-invocation** (one method in the same bean directly calling another `@Transactional` method) may bypass the transaction interceptor. In that case, code appears to have a transaction but it is not activated as intended. This is a transaction boundary issue, not a special behavior of persist.

### 9.3. Transaction Scope and Lifetime of Managed Entities

An entity persisted in a transaction-scoped persistence context may become detached when the transaction/context ends. If you return the entity out of the service, modifying it in another request is no longer automatically dirty-checked by the old context.

Do not keep an application-managed `EntityManager` as a singleton across multiple requests. `EntityManager` is not designed to be thread-safe like `EntityManagerFactory`; in Spring/Jakarta EE, an injected proxy coordinates the context per transaction/thread, unlike holding a shared `EntityManager` instance.

## 10. Cascade PERSIST: Saving a New Entity with Child Entities

Suppose the system creates a `PurchaseOrder` along with `OrderLine` items. When an order is created, the new lines belong to that order.

### 10.1. PurchaseOrder Entity

```java
package com.example.shop.persistence;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_code", nullable = false, unique = true)
    private String orderCode;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String orderCode) {
        this.orderCode = Objects.requireNonNull(orderCode);
    }

    public void addLine(OrderLine line) {
        Objects.requireNonNull(line);

        if (line.getOrder() != null && line.getOrder() != this) {
            throw new IllegalStateException(
                "Order line already belongs to another order"
            );
        }

        if (!lines.contains(line)) {
            lines.add(line);
        }
        line.assignOrder(this);
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }
}
```

### 10.2. OrderLine Entity

```java
package com.example.shop.persistence;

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
@Table(name = "order_line")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {
    }

    public OrderLine(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException(
                "Invalid order line data"
            );
        }
        this.sku = sku;
        this.quantity = quantity;
    }

    public PurchaseOrder getOrder() {
        return order;
    }

    void assignOrder(PurchaseOrder order) {
        this.order = order;
    }
}
```

Analysis:

- `OrderLine.order` is the **owning side** of the `order_id` foreign key.
- `PurchaseOrder.lines` is the inverse side with `mappedBy = "order"`.
- `cascade = PERSIST` allows persisting `Order` to propagate to new `OrderLine` instances.
- Cascade does **not** mean JPA automatically assigns the owner. The `addLine` helper must set `line.order`.

### 10.3. Persisting a New Aggregate

```java
PurchaseOrder order = new PurchaseOrder("PO-001");

OrderLine line1 = new OrderLine("BOOK-01", 2);
OrderLine line2 = new OrderLine("PEN-02", 4);

order.addLine(line1);
order.addLine(line2);

em.persist(order);

// Cascade PERSIST brings both new line1 and line2
// into the managed lifecycle per mapping.
```

Conceptual SQL:

```sql
INSERT INTO purchase_order(order_code)
VALUES ('PO-001');

INSERT INTO order_line(order_id, sku, quantity)
VALUES (?, 'BOOK-01', 2);

INSERT INTO order_line(order_id, sku, quantity)
VALUES (?, 'PEN-02', 4);
```

The provider coordinates SQL ordering and IDs to satisfy FKs, rather than necessarily running INSERTs in the exact order Java constructors appeared.

If `cascade = PERSIST` is omitted, calling `em.persist(order)` **does not by default** persist new `OrderLine` instances. In that case, each child must be persisted individually or cascade must be configured appropriately for the business lifecycle.

## 11. Do Not Place Cascade Indiscriminately on Every Association

Suppose `OrderLine` references `Product`:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "product_id")
private Product product;
```

`Product` is usually an **existing** catalog entity. Creating a new `OrderLine` does not mean creating a new `Product`.

A clear approach:

```java
Product product = em.find(Product.class, productId);

if (product == null) {
    throw new IllegalArgumentException("Product not found");
}

// Create OrderLine referencing product, then persist Order/Line.
// No need to re-persist an already managed Product.
```

Do not add `cascade = PERSIST` onto `Product` just to "avoid transient errors", because it can cause the provider to attempt creating unintended `Product` rows. For shared entities such as `Product`/`Role`/`Category`, independent lifecycle management is usually safer.

In `@ManyToMany` between independent entities, be even more cautious with `CascadeType.ALL` because `ALL` includes `REMOVE`: deleting a `User` should not delete a `Role` used by other users.

### 11.1. Cascade and Owning Side Answer Different Questions

| Mechanism | Question |
|---|---|
| Cascade PERSIST | Does persisting the parent entity propagate to the related entity? |
| Owning side | Which attribute determines the FK or join table when writing? |
| `optional = false` | Is the association required to exist in the mapping? |
| `nullable = false` | Does the FK column require non-null in the DB schema? |
| Orphan removal | Does removing a child entity from a lifecycle-owning relationship delete the child? |

`cascade = PERSIST` does not change ownership, does not fix a bidirectional object graph, and does not bypass FK/unique constraints.

## 12. Persisting with an Existing Associated Entity

Creating a new order for an existing `Customer`:

```java
Customer existingCustomer =
    em.find(Customer.class, customerId);

if (existingCustomer == null) {
    throw new IllegalArgumentException(
        "Customer does not exist"
    );
}

// Assumes Order has an appropriate constructor taking Customer.
Order order = new Order("PO-002", existingCustomer);

em.persist(order);
```

`existingCustomer` is managed; the new `order` needs to be persisted. Do not call `em.persist(existingCustomer)` again just to assign the FK.

When only the FK is needed and the ID is already known, you can use:

```java
Customer reference =
    em.getReference(Customer.class, customerId);
```

The provider may use a reference/proxy without immediately selecting the full `Customer`. However, `getReference` does not replace data/permission validation and may only report non-existence when the reference is accessed or the FK is flushed. If the business logic requires verifying the customer exists, use `find` or an explicit check.

## 13. `@PrePersist` and `@PostPersist` in the Creation Lifecycle

### 13.1. `@PrePersist` Populates Metadata Before Saving

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.PrePersist;

import java.time.Instant;

@Entity
public class Note {

    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false)
    private String content;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected Note() {
    }

    public Note(String content) {
        this.content = content;
    }

    @PrePersist
    void beforePersist() {
        if (createdAt == null) {
            createdAt = Instant.now();
        }
    }
}
```

`@PrePersist` can be used to initialize simple state such as `createdAt`. Do not write callbacks that depend on already having an ID from `IDENTITY`: a database-generated ID may not yet be available at callback time.

### 13.2. `@PostPersist` Is Not After Commit

```java
@PostPersist
void afterPersist() {
    // Post-persist lifecycle event,
    // DOES NOT guarantee the transaction has committed.
}
```

`@PostPersist` is invoked according to the persistence lifecycle, but its invocation timing may be tied to when the provider executes INSERT during `persist`, `flush`, or pre-commit processing. After the callback, the transaction can still roll back.

Therefore, do not use `@PostPersist` to send emails, execute payments, or publish external events while assuming they can roll back with the transaction. When post-commit execution is needed, use transaction synchronization, an outbox, or an appropriate event design.

Lifecycle callbacks are also not an appropriate place to perform queries or complex `EntityManager` operations. Keep callbacks simple and focused on the entity's own state.

### 13.3. Bean Validation Is a Separate Layer

If the application integrates Jakarta Bean Validation:

```java
@NotBlank
@Column(nullable = false)
private String fullName;

@Email
@Column(nullable = false, unique = true)
private String email;
```

constraints imported from `jakarta.validation.constraints` can help validate state. However:

- Bean Validation does not replace business authorization.
- `@Column(nullable = false)` does not automatically validate every request before persist.
- A database unique constraint is still needed to prevent race conditions.
- Errors may still surface only at flush/commit.

## 14. Common Persist Errors

### 14.1. Persisting an Already Existing Entity

```java
Country country = new Country("VN", "Vietnam");

// DB already has row Country("VN").
em.persist(country);
```

The provider may throw `EntityExistsException` immediately or `PersistenceException` on flush/commit. Do not use persist to overwrite an existing row.

### 14.2. Persisting a Detached Entity

```java
Customer detached = loadInOldContext();

em.persist(detached); // Not a portable reattach operation.
```

If you want to update, find a managed `Customer` and edit it, or use `merge` when appropriate.

### 14.3. Missing Transaction

```java
EntityManager em = emf.createEntityManager();
em.persist(new Customer("An", "an@example.com"));

// No resource-local transaction opened/committed.
```

This operation cannot be considered durably saved. In some lifecycles/contexts, calling persist may alter managed state without being synchronized; a valid transaction remains required to commit writes.

### 14.4. UNIQUE / NOT NULL Violation

Two Customers with the same email may both be accepted into the context by `persist`, and then only one INSERT succeeds when the DB checks uniqueness. Errors can occur at `flush` or `commit`, not necessarily at `persist`.

### 14.5. FK to an Unpersisted Entity

If a new `OrderLine` references a new `Product` without persisting/cascading `Product` appropriately, flush may report a transient reference or FK error. Determine whether `Product` is created in the same transaction or already exists in order to choose the right management approach.

### 14.6. Improper JPA Constructor

An entity lacking a public/protected no-arg constructor as required by the standard entity contract may not be instantiated properly by the provider. Keep an appropriate constructor, even when business constructors enforce their own validations.

### 14.7. Reusing the Old Context After Rollback

After a persistence/rollback error, context state may diverge from the DB. Do not assume retrying immediately on the same context and object graph is safe; create a new unit of work when designing retries.

### 14.8. Repeated `persist` on the Same Managed Instance

```java
em.persist(customer);
em.persist(customer);
```

If an entity is already managed, an extra call does not mean creating another row. However, cascade PERSIST may still be applied per mapping; there is no need to call persist repeatedly after every edit.

## 15. Unique Constraints and Concurrent Entity Creation

Suppose two requests concurrently create email `an@example.com`:

```text
Transaction A                  Transaction B
----------------------------   ----------------------------
SELECT checks email empty      SELECT checks email empty
new Customer A                 new Customer B
persist(A)                     persist(B)
INSERT duplicate email         INSERT duplicate email
commit                         commit or UNIQUE conflict
```

Checking `existsByEmail` before persist does not guarantee uniqueness under concurrency. You need:

1. A unique constraint in the DB.
2. Friendly validation in the service, without treating pre-checks as an absolute guarantee.
3. Handling constraint conflicts at the transaction boundary, translating them into business errors.
4. No blind retries on a failed context.
5. If true upsert is needed, use a dedicated DB/locking/transaction mechanism.

`persist` is not an atomic upsert. It means "create a new entity" in the JPA lifecycle.

## 16. Flush Mode and INSERT Timing

JPA provides:

```java
em.setFlushMode(FlushModeType.AUTO);
em.setFlushMode(FlushModeType.COMMIT);
```

Overview:

| Flush mode | Meaning |
|---|---|
| `AUTO` | Provider ensures relevant changes are reflected in appropriate queries; may flush before queries or use another mechanism |
| `COMMIT` | Synchronization at commit is the focus; whether queries before commit see unflushed changes is not fully portable |

Example:

```java
em.persist(new Customer("An", "an@example.com"));

long count = em.createQuery(
    "select count(c) from Customer c",
    Long.class
).getSingleResult();
```

Do not deduce precisely whether the query sees the new row or which SQL statements ran without knowing the transaction, strategy, flush mode, and provider. `FlushModeType.AUTO` helps guarantee query semantics per contract, but does not mandate a fixed SQL sequence.

**What never changes:** the transaction must commit successfully for changes to be confirmed; flush mode does not create autocommit for persist.

## 17. Persisting Large Volumes and Managing the Persistence Context

Importing tens of thousands of entities:

```java
for (int i = 0; i < 100_000; i++) {
    em.persist(new Customer(
        "Customer " + i,
        "user" + i + "@example.com"
    ));
}
```

If all are kept managed in one context, memory can grow due to entity instances, identity maps, snapshots, and pending operations.

One approach within an open transaction:

```java
int batchSize = 100;

for (int i = 1; i <= 10_000; i++) {
    em.persist(new Customer(
        "Customer " + i,
        "batch" + i + "@example.com"
    ));

    if (i % batchSize == 0) {
        em.flush();
        em.clear();
    }
}

em.flush();
em.clear();
```

`flush` synchronizes pending changes; `clear` detaches managed entities to bound context size. However:

- `clear` before flush can lose pending changes.
- `clear` detaches **every** entity, including other instances the service may still need.
- Flush/clear does not commit or shorten a long transaction.
- If splitting into multiple batch transactions, you must accept partial commits.
- `IDENTITY` may reduce JDBC insert batching benefits in some providers.
- Optimal batch size depends on database, driver, schema, and workload; measure rather than guess.

## 18. Creating Entities and External Side Effects Outside the Database

A risky example:

```java
em.persist(customer);
emailService.sendWelcome(customer.getEmail());
tx.commit();
```

An email sent to an external system does not roll back with the DB transaction. If commit fails, the email may still have been sent.

Solutions:

- Emit side effects after the transaction commits successfully using the framework's synchronization mechanism.
- Use a **transactional outbox**: write an event row to the DB in the same transaction that creates `Customer`; a worker publishes the message afterward.
- Use idempotency and retries to prevent duplicate sends.
- For complex distributed systems, design compensation/sagas according to business rules.

`@PostPersist` is not an after-commit hook; do not rely on callbacks to guarantee external systems synchronize atomically with the database.

## 19. Testing Managed State and Saved Data

### 19.1. Checking `contains` Alone Is Not Enough

```java
Customer customer = new Customer("An", "an@example.com");

boolean before = em.contains(customer); // false
em.persist(customer);
boolean after = em.contains(customer);   // true
```

This checks **lifecycle state**, not proof that the row committed.

### 19.2. Re-reading in the Same Context Can Hit the First-Level Cache

```java
em.persist(customer);
em.flush();

Customer same = em.find(Customer.class, customer.getId());
System.out.println(same == customer); // true
```

`find` can return the same managed instance from the persistence context. To verify durable persistence:

1. Commit the creation transaction.
2. End or clear the context appropriately.
3. Open a new `EntityManager`.
4. Read back by ID and compare data.
5. Check actual constraints and relationships when needed.

### 19.3. Post-Commit Verification Pattern

```java
Long createdId;
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();
    try {
        tx.begin();

        Customer customer =
            new Customer("An", "an@example.com");

        em.persist(customer);
        em.flush();

        createdId = customer.getId();
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
} finally {
    em.close();
}

EntityManager verifyEm = emf.createEntityManager();

try {
    Customer reloaded =
        verifyEm.find(Customer.class, createdId);

    if (reloaded == null) {
        throw new AssertionError(
            "Customer not found after commit"
        );
    }
} finally {
    verifyEm.close();
}
```

This is illustrative code, not a replacement for a test framework, cleanup, or test environment transaction isolation. Real tests also need unique inputs across runs and intentional rollback handling.

### 19.4. Observing SQL Logs

SQL logging from Hibernate or another provider helps reveal:

- When the provider obtains the ID.
- Whether `INSERT` occurs at persist, flush, or commit.
- Whether extra sequence/table generator SQL is issued.
- Whether cascades write child entities.
- At which step constraint violations occur.

Log differences across Hibernate/EclipseLink, versions, and dialects are normal. Do not turn one environment's logs into a "universal rule" of JPA.

## 20. Common Misconceptions About Persist

### 20.1. "Persist Always INSERTs and Commits Immediately"

**False.** Persist puts a new entity into the managed lifecycle. SQL and commit are separate steps.

### 20.2. "Persist Returns the Saved Entity"

**False.** `EntityManager.persist` returns `void`; the passed-in instance itself becomes managed if valid.

### 20.3. "Having an ID Means It Is Committed"

**False.** An ID can come from a sequence, UUID, `IDENTITY` before commit, or application assignment.

### 20.4. "You Must Call Persist Every Time You Modify an Entity"

**False.** Managed entities are dirty-checked; there is no need to re-persist after each setter.

### 20.5. "You Can Use Persist to Update a Detached Entity"

**False.** Persist is for new entities; detached entities require `find`/`merge` and proper update logic.

### 20.6. "Persist and Merge Differ Only in Name"

**False.** Persist manages the new instance; merge returns a managed instance with copied state.

### 20.7. "Once Flushed, Rollback Cannot Cancel the Row"

**False.** Flush does not mean commit.

### 20.8. "No Transaction Is Needed When Persisting"

**False for durable results.** A valid transaction is required to write/commit data.

### 20.9. "Every Linked Object Automatically Persists"

**False.** Only explicitly persisted entities or appropriately cascaded ones enter the managed lifecycle through that operation.

### 20.10. "Cascade PERSIST Determines the FK Owning Side"

**False.** Cascade and owning side serve different purposes; the FK still depends on the owning association.

### 20.11. "CascadeType.ALL Is Always Convenient and Safe"

**False.** It includes `REMOVE`, which can accidentally delete independent entities like `Product`/`Role`.

### 20.12. "`@PrePersist` Definitely Has an IDENTITY-Generated ID"

**False.** With `IDENTITY`, the ID may not yet be ready in `@PrePersist`.

### 20.13. "`@PostPersist` Means After Commit"

**False.** Lifecycle callbacks can run before commit, and the transaction can still roll back.

### 20.14. "Unique Constraints Are Always Checked at the Persist Call"

**False.** Errors may only appear at flush/commit when SQL executes.

### 20.15. "`contains` True Proves the Row Exists"

**False.** `contains` checks whether the instance is managed in the context.

### 20.16. "Two New Customers with the Same Email Will Be Auto-Merged by JPA"

**False.** JPA does not merge new instances by email. Uniqueness belongs to DB constraints/business logic.

### 20.17. "After Rollback, Just Retry on the Same Context"

**Should not be assumed.** A persistence exception can leave the context/transaction in an unreliable state for a new write.

### 20.18. "Clear After Persist Saves Everything and Cleans Memory"

**False.** `clear` detaches entities; unflushed pending changes can be lost.

### 20.19. "You Can Call Persist Inside a Callback to Orchestrate a Whole Graph"

**Non-portable and hard to control.** Multi-entity orchestration belongs in the service/domain layer.

### 20.20. "A Test Calling Persist Without Errors Means Data Is Durably Saved"

**False.** You need to verify commit and read back from a new context when testing persistence.

## 21. Workflow for Creating a New Entity in a Real Application

```text
           Receive creation request
                    |
                    v
       Validate data and permissions
                    |
                    v
        Start appropriate transaction
                    |
                    v
         Load existing references
         (Customer/Product/Role...) if any
                    |
                    v
              new Entity(...)
                    |
                    v
         Set valid associations
         + update owning side
                    |
                    v
              em.persist(root)
                    |
           +--------+--------+
           |                 |
           v                 v
    cascade PERSIST    explicitly persist
    for same-lifecycle new independent
    components         entities if needed
           |                 |
           +--------+--------+
                    |
                    v
          flush if truly needed
                    |
                    v
             commit succeeded?
               /           \
             No            Yes
              |             |
              v             v
        rollback and     Return ID/DTO
        handle error     /emit post-commit event
```

When building a service, clearly separate responsibilities:

- Constructors/factories create a valid initial state.
- Services check permissions and business invariants that require database queries.
- JPA manages managed state, cascades, and SQL synchronization.
- Database constraints protect integrity under concurrency.
- Transaction boundaries determine commit or rollback.
- APIs return a DTO or ID after a successful operation; do not rely on a persisted entity as proof of commit before the transaction finishes.

## 22. Practice Exercises

### Exercise 1: Choosing the Operation to Create a Customer

```java
Customer customer = new Customer(
    "Lan",
    "lan@example.com"
);
```

**Question:** Which JPA operation is appropriate to create a new row?

**Hint:** Within a valid transaction, call `em.persist(customer)`. After a valid persist, the `customer` instance becomes managed; commit confirms the row.

### Exercise 2: Does Having an ID Mean Committed?

```java
tx.begin();
Customer customer = new Customer("Lan", "lan@example.com");
em.persist(customer);
Long id = customer.getId();
tx.rollback();
```

**Hint:** No. An ID may exist before commit. Rollback does not confirm the row.

### Exercise 3: Two Customers with Duplicate Email

```java
em.persist(new Customer("Lan A", "lan@example.com"));
em.persist(new Customer("Lan B", "lan@example.com"));
```

**Hint:** A DB unique constraint may cause one INSERT to fail. JPA does not merge by email.

### Exercise 4: Persisting a Detached Entity

```java
Customer detached = loadInAnotherRequest();
em.persist(detached);
```

**Hint:** Persist is for new entities; update detached entities by finding a managed entity and applying changes, or merging appropriately.

### Exercise 5: Persisting Order with OrderLine

```java
@OneToMany(mappedBy = "order", cascade = CascadeType.PERSIST)
private List<OrderLine> lines;
```

**Question:** Why is `line.order = order` still needed when cascade is present?

**Hint:** Cascade propagates the persist lifecycle. The `order_id` FK is governed by the owning side `OrderLine.order`.

### Exercise 6: Existing Product

A new `OrderLine` references an existing `Product`.

**Hint:** Find a managed `Product`/reference by ID; do not cascade PERSIST onto catalog `Product` just to create a new `OrderLine`.

### Exercise 7: Number of INSERTs with IDENTITY

```java
em.persist(customer);
customer.rename("Final Name");
em.flush();
```

**Hint:** Not guaranteed to be just one INSERT. The provider may INSERT early to get the ID and then UPDATE after renaming; observe actual SQL.

### Exercise 8: Should `@PrePersist` Send Emails?

**Hint:** Should not. Callbacks do not guarantee transaction commit. Use after-commit hooks or a transactional outbox.

### Exercise 9: Is Checking exists Before Persist Enough?

Two transactions both see the email does not exist yet and both insert.

**Hint:** Not enough; a DB unique constraint and conflict handling are needed.

### Exercise 10: Re-reading in the Same Context

```java
em.persist(customer);
em.flush();
Customer same = em.find(Customer.class, customer.getId());
```

**Hint:** `find` can return the managed instance from the first-level cache. To prove commit, use a new context to read after commit.

### Exercise 11: Clear Before Flush

```java
em.persist(customer);
em.clear();
```

**Hint:** Clear can lose unflushed pending changes. In batch processing, flush then clear and manage the transaction.

### Exercise 12: Persist vs. Upsert

The database already has Country code `VN`; the application creates a new `Country` also with code `VN`.

**Hint:** Persist does not automatically update old rows; it can cause a primary key error. Upsert requires an appropriate workflow or DB mechanism.

### Exercise 13: Meaning of contains

```java
boolean before = em.contains(customer);
em.persist(customer);
boolean after = em.contains(customer);
```

**Hint:** For a valid new entity, false before and true after. This is managed state, not committed state.

### Exercise 14: Spring Data save

```java
customerRepository.save(customer);
```

**Hint:** `save` is not a standard `EntityManager` method; Spring Data may choose persist or merge based on new-entity detection metadata.

### Exercise 15: Emitting Notifications Before Commit

A service persists `Customer`, sends a welcome email, and then commit fails.

**Hint:** Emit after commit or write to an outbox in the same transaction, then publish the message with retry/idempotency.

## 23. Final Summary Notes

| Question | Answer |
|---|---|
| What state does a new object have? | New/transient |
| Which API saves a new entity? | `EntityManager.persist(entity)` |
| What does `persist` return? | `void` |
| Which instance becomes managed? | The persisted instance itself if valid |
| Does SQL INSERT always run at persist? | No; depends on ID strategy, provider, flush, and transaction |
| Can an ID exist before commit? | Yes |
| Does `contains(entity)` prove commit? | No |
| When is data confirmed? | Successful transaction commit |
| After persist, must you re-persist on field changes? | No, if the entity remains managed |
| Should persist be used to update a detached entity? | No; use appropriate find/merge |
| How are child entities persisted? | Explicit persist or properly configured cascade PERSIST |
| Does cascade automatically set the FK? | No; the owning side must be set properly |
| Is `@PostPersist` after commit? | No |
| Does `flush` replace commit? | No |
| Is a DB unique constraint needed despite validation? | Yes, to protect under concurrency |
| Can persisting many rows increase memory usage? | Yes; consider batched flush/clear |

**Conclusion:** `EntityManager.persist` is the core operation to **bring a new entity into a persistence context** and begin its managed lifecycle in JPA. From there, the provider can track state, generate IDs, and execute INSERTs according to mapping/transaction rules. However, **managed does not mean INSERT has run, INSERT does not mean committed, and having an ID does not mean successfully saved**. When combined with valid transactions, intentional cascades, consistent owning sides, database constraints, and post-commit verification, creating new entities with `persist` becomes clear, predictable, and safer.
