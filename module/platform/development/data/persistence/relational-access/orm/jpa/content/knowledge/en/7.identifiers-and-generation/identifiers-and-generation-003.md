# Using Application-Assigned Keys Before Persist

In JPA, every entity needs an **identifier** to distinguish records. Many basic examples use `@GeneratedValue` so the database or persistence provider generates keys automatically. However, some systems must **know the ID as soon as the Java object is created**, before calling `EntityManager.persist(...)`: for example, needing to attach the ID to an event, build links between unsaved objects, or use an ID issued by an external system.

In such cases, the application can **self-assign the primary key (assigned identifier)** and set the value on the `@Id` field. The key exists prior to the `persist` call; JPA accepts and uses that value to write the record. This lesson in the **Identifiers and Generation** chapter explains how to implement it, what key types can be chosen, the semantics of `persist` and `merge`, key-collision risks, and provides a complete Java SE example alongside Spring Data JPA considerations.

## 1. What Is an Application-Assigned Key?

With an application-assigned key, **Java code determines and assigns the identifier value before the entity enters the persistence context**.

Example:

```java
UUID orderId = UUID.randomUUID();               // 1. Application creates ID.
PurchaseOrder order = new PurchaseOrder(
        orderId, "ORD-2026-0001", new BigDecimal("125000")
);                                              // 2. Entity already has an ID.
entityManager.persist(order);                   // 3. JPA manages the entity.
```

In this example, `orderId` has a value before `persist` is called. JPA does not need to wait for an `INSERT` statement to retrieve a new key from the database.

ID assignment timeline diagram:

```mermaid
flowchart TD
    A["Application generates or receives ID"] --> B["new PurchaseOrder(id, ...)"]
    B --> C["Entity in new state, already has ID"]
    C --> D["em.persist(entity)"]
    D --> E["Entity becomes managed"]
    E --> F["Flush / INSERT with existing ID"]
    F --> G["Commit transaction"]
```

**Having an ID does not mean it has been saved.** Before calling `persist`, the entity is still a new (*new/transient*) object; a corresponding database row does not exist merely because an `id` field is non-null.

### Comparison with Other Key Generation Approaches

| Approach | Who determines the ID? | When does the app know the ID? | Notes |
|---|---|---|---|
| `@Id` without `@GeneratedValue` | Application code or external source | **Before `persist`** if designed properly | Assigned identifier: focus of this lesson |
| `@GeneratedValue(strategy = IDENTITY)` | Database | Usually when provider executes `INSERT` to get ID | Depends on provider and flush timing |
| `@GeneratedValue(strategy = SEQUENCE)` | Database sequence, provider requests value | Possibly before `INSERT` | Still provider-managed ID generation |
| `@GeneratedValue(strategy = UUID)` (Jakarta Persistence 3.1+) | JPA provider | Usually when provider performs ID generation | Different from calling `UUID.randomUUID()` before `persist` |
| ID from external system | Another service or controlled input data | Upon receiving the ID | Requires source constraints and duplicate prevention |

Using `UUID` does not automatically mean "application-assigned key". The difference lies in **who generates the value** and **whether the value is assigned prior to `persist`**.

## 2. JPA Syntax: `@Id` Without `@GeneratedValue`

An entity with an application-assigned key must declare its identifier field with `@Id` while **not declaring `@GeneratedValue`** on that field.

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    @Column(name = "id", nullable = false, updatable = false)
    private UUID id;

    @Column(name = "email", nullable = false)
    private String email;

    protected Customer() {
        // No-arg constructor for JPA.
    }

    public Customer(UUID id, String email) {
        if (id == null) {
            throw new IllegalArgumentException("id is required");
        }
        this.id = id;
        this.email = email;
    }

    public UUID getId() {
        return id;
    }
}
```

`@Column(updatable = false)` expresses the intent that the ID is not updated like an ordinary data column. Even with that annotation, **entity identity must still be treated as immutable once managed**. Directly changing the primary key of a managed entity is not supported by JPA as a normal state update.

Conditions to uphold:

- The ID must be validly assigned before `em.persist(entity)`.
- The ID must be **unique within the table/primary key scope**; the database needs a `PRIMARY KEY` constraint.
- The ID must remain stable throughout the entity's entire lifecycle.
- Never issue a new key when an entity has already been saved, reloaded, or merged.
- Self-assigned keys do not alter transaction, data validation, or DB error-handling requirements.

JPA takes the existing key value to write to the database. It **does not automatically scan the entire system** to check whether a random ID collides; conflicts must ultimately be caught by the database via uniqueness constraints.

## 3. Choosing an Application-Assigned Key Type

### 3.1. Random UUID (Common When Multiple Places Create Data)

Java's `UUID.randomUUID()` creates a random version 4 UUID. The standard text representation has 36 characters, for example:

```text
0f8fad5b-d9cb-4c8e-9a27-4d6e8f2f116a
```

This is just a format example, not an actual freshly generated ID.

Strengths:

- Can be created directly in the Java process without a round trip to fetch a sequence or ID from the DB.
- Multiple application instances can generate IDs without sharing a central counter.
- Easy to pass the ID to queues, structured logs, or related requests before the save transaction completes.

Points to consider:

- UUID v4 collision probability is tiny under normal use, but **does not replace a `PRIMARY KEY` constraint**.
- Random UUIDs are not time-ordered; with some index structures and workloads, inserting random keys can be less favorable than sequential keys.
- UUIDs have different storage/index overhead and visual readability compared to sequential `BIGINT` numbers.
- UUIDs **are not an authorization mechanism**; permission checks must never be skipped just because an ID is hard to guess.

Time-ordered ID families (such as UUIDv7, ULID) can be helpful for indexing and tracing. However, choose a reliable library, verify actual sorting behavior by column type/collation, and manage timestamp resolution and uniqueness rules; JDK's `UUID.randomUUID()` does not generate UUIDv7.

### 3.2. `String` Keys

When an ID already comes as a unique string, JPA can map it directly:

```java
@Id
@Column(name = "product_code", length = 40, nullable = false, updatable = false)
private String productCode;
```

For example: `SKU-ABC-001` or an identifier from an integrated system. This choice makes sense when the code is truly **stable, unique, and never needs to change**. If product codes can change due to business rules, consider another immutable technical ID and make `productCode` a column with a separate unique constraint.

With string keys, consistency is needed regarding Unicode normalization, whitespace, case sensitivity, collation, and key-comparison rules. Two different Java strings may compare as equivalent in the DB depending on collation.

### 3.3. Application-Assigned Integers

A system may use `Long` from a centralized ID-issuing service or a coordinated distributed algorithm. In that case, the entity declares `@Id Long id` and receives the issued number in its constructor. Example illustrating an `Invoice` entity defined this way:

```java
Long assignedId = identifierService.nextId();
Invoice invoice = new Invoice(assignedId, "INV-2026-0002");
entityManager.persist(invoice);
```

`identifierService` is a hypothetical component implemented or integrated by the application; the snippet only illustrates the flow of **obtaining the ID first and persisting afterward**, not a standalone runnable example. In distributed designs, the ID source must ensure instances do not issue duplicates and handle restarts, number-space exhaustion, and clock skew if the algorithm depends on time.

Integer allocation must be part of the system architecture. **Never use `SELECT MAX(id) + 1`** to generate keys when multiple transactions can write concurrently; two transactions can easily read the same maximum value and generate the same ID.

### 3.4. Pre-Assigned Composite Keys

If an identifier genuinely consists of two or more components (e.g., `tenantId` and `externalOrderId`), `@EmbeddedId` or `@IdClass` can be used. Component values are assigned before `persist`. This is still an assigned identifier, though it makes FK relationships and mapping operations more complex, so use it only when the data model truly requires it.

## 4. Complete Example: Order Using an Application-Generated UUID

The Java SE example below uses Jakarta Persistence 3.1, Hibernate ORM 6.x, and H2 so learners can observe the ID before saving and read back the same ID after commit.

### 4.1. Project Structure

```text
assigned-id-demo/
├── pom.xml
└── src/main/
    ├── java/demo/
    │   ├── PurchaseOrder.java
    │   └── Main.java
    └── resources/
        └── META-INF/
            └── persistence.xml
```

### 4.2. Maven Dependencies

`pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>assigned-id-demo</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>jakarta.persistence</groupId>
            <artifactId>jakarta.persistence-api</artifactId>
            <version>3.1.0</version>
        </dependency>

        <dependency>
            <groupId>org.hibernate.orm</groupId>
            <artifactId>hibernate-core</artifactId>
            <version>6.6.4.Final</version>
        </dependency>

        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <version>3.13.0</version>
                <artifactId>maven-compiler-plugin</artifactId>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.4.1</version>
                <configuration>
                    <mainClass>demo.Main</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

The versions merely illustrate a compatible dependency set and are not claimed to be the latest. Hibernate provides the JPA provider, and H2 provides the JDBC driver and in-memory DB. The example uses `UUID` via Hibernate 6's mapping capabilities on H2; with other providers, check supported UUID data types or configure explicit conversion mappings.

### 4.3. `PurchaseOrder` Entity with Immutable ID

`src/main/java/demo/PurchaseOrder.java`:

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @Column(name = "id", nullable = false, updatable = false)
    private UUID id; // No @GeneratedValue.

    @Column(name = "order_number", nullable = false,
            unique = true, updatable = false, length = 64)
    private String orderNumber;

    @Column(name = "total_amount", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal totalAmount;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected PurchaseOrder() {
        // No-arg constructor for JPA.
    }

    public PurchaseOrder(
            UUID id,
            String orderNumber,
            BigDecimal totalAmount) {

        this.id = Objects.requireNonNull(id, "id");
        this.orderNumber = Objects.requireNonNull(
                orderNumber, "orderNumber");
        this.totalAmount = Objects.requireNonNull(
                totalAmount, "totalAmount");

        if (orderNumber.isBlank()) {
            throw new IllegalArgumentException(
                    "orderNumber must not be blank");
        }
        if (totalAmount.signum() < 0) {
            throw new IllegalArgumentException(
                    "totalAmount must not be negative");
        }
    }

    public UUID getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void changeTotalAmount(BigDecimal value) {
        Objects.requireNonNull(value, "value");
        if (value.signum() < 0) {
            throw new IllegalArgumentException(
                    "totalAmount must not be negative");
        }
        this.totalAmount = value;
    }
}
```

In this example:

1. `@Id` declares the identifier; **`@GeneratedValue` is not used**.
2. The constructor requires passing a `UUID` that already exists prior to `persist`.
3. There is no public setter for `id`, helping prevent changing identity after creation.
4. `@Version` serves optimistic locking when updating the entity; it is **not the primary key**.
5. `orderNumber` is a separate business code with a uniqueness constraint. A business code does not need to match the technical PK.

Setting `@Column(unique = true)` expresses the desired metadata. In a real database, create and manage the unique constraint via migrations rather than relying solely on startup schema generation.

### 4.4. Persistence Unit

Create `src/main/resources/META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="
                 https://jakarta.ee/xml/ns/persistence
                 https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
             version="3.1">

    <persistence-unit name="assignedIdPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>

        <class>demo.PurchaseOrder</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:ordersdb;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user"
                      value="sa"/>
            <property name="jakarta.persistence.jdbc.password"
                      value=""/>

            <property name="jakarta.persistence.schema-generation.database.action"
                      value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

`drop-and-create` **drops and recreates the schema** at bootstrap; only use this in examples, tests, or disposable environments. In production, use migrations/schemas managed by the application or a DBA.

### 4.5. Program Creating the ID Before Persist and Reading It Back

`src/main/java/demo/Main.java`:

```java
package demo;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

import java.math.BigDecimal;
import java.util.UUID;

public class Main {

    public static void main(String[] args) {
        UUID assignedId = UUID.randomUUID();

        PurchaseOrder order = new PurchaseOrder(
                assignedId,
                "ORD-2026-0001",
                new BigDecimal("125000.00")
        );

        System.out.println("ID before persist: " + order.getId());

        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory("assignedIdPU");

        try {
            persistOrder(emf, order);
            readOrder(emf, assignedId);
        } finally {
            emf.close();
        }
    }

    private static void persistOrder(
            EntityManagerFactory emf,
            PurchaseOrder order) {

        EntityManager em = emf.createEntityManager();
        try {
            EntityTransaction tx = em.getTransaction();
            try {
                tx.begin();
                em.persist(order);
                System.out.println("ID after persist: " + order.getId());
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
    }

    private static void readOrder(
            EntityManagerFactory emf,
            UUID id) {

        EntityManager em = emf.createEntityManager();
        try {
            PurchaseOrder loaded =
                    em.find(PurchaseOrder.class, id);

            if (loaded == null) {
                throw new IllegalStateException(
                        "Order not found: " + id);
            }

            System.out.println("ID read from DB: " + loaded.getId());
            System.out.println("Order number: " + loaded.getOrderNumber());
        } finally {
            em.close();
        }
    }
}
```

Run:

```bash
mvn compile exec:java
```

Expected output looks like:

```text
ID before persist: 3f5e4d8c-55ad-4bd5-a379-4f2a19ba2cb3
ID after persist: 3f5e4d8c-55ad-4bd5-a379-4f2a19ba2cb3
ID read from DB: 3f5e4d8c-55ad-4bd5-a379-4f2a19ba2cb3
Order number: ORD-2026-0001
```

The specific UUID changes on each run. The provider may print extra log lines. The key observation is that **the ID does not change** between before persist, after persist, and reading back from the DB.

Conceptually, the insert SQL statement carries the assigned ID value:

```sql
INSERT INTO purchase_orders (
    id, order_number, total_amount, version
) VALUES (?, ?, ?, ?);
```

Column order, SQL dispatch timing, JDBC types used to bind UUIDs, and auxiliary SQL statements depend on the provider/dialect. JPA may delay `INSERT` until flush/commit; thus, **having an ID upfront does not prove the SQL has run or the transaction has committed**.

## 5. Entity Lifecycle and the Meaning of `persist`

This is the part most easily misunderstood when using assigned IDs.

| Point in Time | Entity State | `id` Value | DB Row |
|---|---|---|---|
| Right after `new PurchaseOrder(id, ...)` | New/transient | Already present | Not yet created by this object |
| After `em.persist(order)` | Managed in current persistence context | Unchanged | SQL may not have been sent yet |
| After flush | Managed | Unchanged | SQL usually sent within the transaction |
| After commit | Managed if EM remains open | Unchanged | Data committed if no errors occurred |
| After `em.close()` | Detached | Unchanged | Still exists if transaction committed successfully |

Distinguish between:

- `new`: an object that already has an ID is **not yet** a managed entity.
- `persist`: requests making a new entity managed and writing data according to the transaction.
- `flush`: synchronizes pending changes to the DB; does not mean commit.
- `commit`: finalizes the transaction if there are no errors.
- `close`: ends the EntityManager's persistence context; the entity becomes detached.

Assigned IDs **do not alter** transaction rules or these lifecycle boundaries.

### Can You Obtain the ID to Link Entities Before Saving?

Yes. For example, application code may need to establish a foreign key for a child record or create an in-memory business event:

```java
UUID orderId = UUID.randomUUID();

PurchaseOrder order = new PurchaseOrder(
        orderId,
        "ORD-2026-0003",
        new BigDecimal("50000")
);

// orderId can be passed to logic creating related entities,
// or included in a message saved in the same transaction.
```

However, do not emit notifications to external systems assuming "the order has been saved" **before the transaction commits**. If you must send messages consistent with persisted data, consider a transactional outbox: save both the order and an outbox record in the same transaction, letting another process dispatch the message after commit.

## 6. Distinguishing `persist`, `merge`, and Key Existence

### `persist()` Is for New Entities

`em.persist(order)` expresses the intent to **create a new entity**. If the table already has a row with the same primary key, the transaction may fail due to a duplicate key; the error may surface at persist, flush, or commit depending on the provider.

```java
UUID id = UUID.randomUUID();

PurchaseOrder first = new PurchaseOrder(
        id, "ORD-2026-A", new BigDecimal("100")
);
em.persist(first);

// Within one persistence context, creating another instance
// with the same entity type and ID is an identity conflict.
PurchaseOrder another = new PurchaseOrder(
        id, "ORD-2026-B", new BigDecimal("200")
);
```

JPA guarantees that each persistence context manages at most one entity instance per identity (entity type + ID). Do not attempt to treat two distinct objects carrying the same ID as two independent rows.

### `merge()` Is for Merging State

`em.merge(detachedEntity)` copies the state of the passed object into a managed instance and **returns that managed instance**. The parameter object itself typically remains detached.

```java
PurchaseOrder managed = em.merge(detachedOrder);
// Use managed to continue updating within the persistence context.
```

For an entity with an already-assigned ID, the provider may need to look up the corresponding row to decide how to handle it. How it behaves when the row does not exist depends on the specification, provider, version mapping, and entity state. **Do not use `merge` as a universal "insert if not exists"** if business rules require strict uniqueness or duplicate-write protection.

Also do not call `merge` merely because the key is non-null; a new object with an assigned ID should still be passed to `persist` to reflect creation intent.

## 7. Important Notes for Spring Data JPA `save()`

In Spring Data JPA applications, a common call is:

```java
repository.save(order);
```

However, `save()` must decide whether an entity is **new** or **already exists** to choose between calling `EntityManager.persist` or `EntityManager.merge`. With default configuration, Spring Data JPA prioritizes checking whether an object-typed `@Version` property is `null`; if there is no suitable version property, detection may fall back to checking `id == null`.

With an assigned ID, a new entity **already has a non-null ID**. Without an appropriate detection mechanism, Spring Data JPA may choose `merge` for a new entity. This can trigger unnecessary existence queries or behavior differing from creation intent.

### Option 1: Declare a Nullable Version Field

The entity example above has:

```java
@Version
@Column(name = "version", nullable = false)
private Long version;
```

When newly created, `version == null`. Spring Data JPA can rely on that to treat the entity as new and call `persist`. The provider manages the initial version value upon write. **Do not initialize `version = 0L` in the constructor** if you rely on nullness to detect new state.

This is a straightforward choice if the system also needs optimistic locking.

### Option 2: Implement `Persistable<ID>`

If you do not use versioning or want to declare newness explicitly, Spring Data JPA provides `Persistable`:

```java
package demo;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.PostLoad;
import jakarta.persistence.PostPersist;
import jakarta.persistence.Transient;
import org.springframework.data.domain.Persistable;

import java.util.UUID;

@Entity
public class ImportedRecord implements Persistable<UUID> {

    @Id
    private UUID id;

    private String source;

    @Transient
    private boolean isNew = true;

    protected ImportedRecord() {}

    public ImportedRecord(UUID id, String source) {
        this.id = java.util.Objects.requireNonNull(id);
        this.source = source;
    }

    @Override
    public UUID getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return isNew;
    }

    @PostPersist
    @PostLoad
    private void markNotNew() {
        this.isNew = false;
    }
}
```

Spring Data JPA uses `isNew()` to decide between `persist` and `merge`. `@Transient` in the example is the JPA annotation preventing the `isNew` flag from being mapped to a DB column. The `@PostPersist` and `@PostLoad` callbacks flip the flag to false once the entity has been persisted or loaded.

This snippet illustrates a **Spring Data JPA pattern**; it requires Spring Data JPA dependencies and configuration, unlike the plain Java SE program in Section 4.

Do not use an `isNew` flag carelessly on detached objects reconstructed from DTOs/imports; when loading an existing entity from an external source, represent its state accurately to avoid attempting to insert a duplicate record.

### Option 3: Call `EntityManager.persist()` When Certain of Creation

Inside a transactional service, calling `persist` explicitly makes creation intent clear:

```java
@Transactional
public void create(PurchaseOrder order) {
    entityManager.persist(order);
}
```

In Spring, `@Transactional` and `EntityManager` are container-provided; do not manually call `commit` when a transaction manager owns the transaction.

## 8. Business Keys, Technical Keys, and ID Mutability

A common situation is receiving `externalOrderId` from a partner. There are three approaches:

| Design | Suitable When | Risks to Consider |
|---|---|---|
| Use `externalOrderId` as `@Id` | Code is guaranteed unique, immutable, and controlled by the integrating system | Partner may change rules or reuse codes; long strings bloat FKs/indexes |
| App assigns `UUID` as `@Id`, stores `externalOrderId` as a unique business key | Want internal ID independent of partners | Must enforce uniqueness within the proper partner/tenant scope |
| Use `Long` ID issued by a numbering service, partner code as another attribute | System already has a distributed ID-issuing platform | Must operate a reliable ID service and avoid issuing duplicates |

For example, per-partner uniqueness may be the logical key `(partner_id, external_order_id)`, while JPA still uses `UUID` as the primary key:

```java
@Entity
@Table(
    name = "partner_orders",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_partner_external_order",
        columnNames = {"partner_id", "external_order_id"}
    )
)
public class PartnerOrder {
    @Id
    private UUID id;

    @Column(name = "partner_id", nullable = false)
    private String partnerId;

    @Column(name = "external_order_id", nullable = false)
    private String externalOrderId;

    // Constructor and other attributes omitted.
}
```

Here `@UniqueConstraint` describes the business constraint for schema generation. To enforce it reliably in production, migrations must create a real unique constraint on the DB table.

**A stable ID does not have to be a "human-readable code".** If a display order code can change, do not make it the PK and end up having to update all foreign keys afterward.

## 9. Pre-Assigned Composite Keys with `@EmbeddedId`

Another case is a natural key comprising `tenantId` and `documentNo`. You can create a value object as the ID.

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class DocumentId implements Serializable {

    @Column(name = "tenant_id", length = 40)
    private String tenantId;

    @Column(name = "document_no", length = 40)
    private String documentNo;

    protected DocumentId() {}

    public DocumentId(String tenantId, String documentNo) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.documentNo = Objects.requireNonNull(documentNo);
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof DocumentId other)) return false;
        return Objects.equals(tenantId, other.tenantId)
            && Objects.equals(documentNo, other.documentNo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, documentNo);
    }
}
```

Entity using it:

```java
@Entity
@Table(name = "documents")
public class Document {

    @EmbeddedId
    private DocumentId id;

    @Column(name = "title", nullable = false)
    private String title;

    protected Document() {}

    public Document(DocumentId id, String title) {
        this.id = Objects.requireNonNull(id);
        this.title = Objects.requireNonNull(title);
    }
}
```

How to create and save:

```java
DocumentId id = new DocumentId("tenant-A", "DOC-042");
Document document = new Document(id, "Invoice draft");

em.persist(document);
```

A composite key must have **all components upfront** and should be treated as immutable throughout its lifecycle. The key class should implement `Serializable` and define `equals/hashCode` over the key components. With composite keys, referencing tables will have multiple FK columns, so weigh schema and API costs carefully.

The entity snippet above additionally uses imports `jakarta.persistence.Entity`, `jakarta.persistence.Table`, `jakarta.persistence.EmbeddedId`, and `jakarta.persistence.Column`; the example focuses on how the key is represented.

## 10. Uniqueness, Concurrency, and Safe Data Creation

### 10.1. Checking for Duplicates in Java Is Not Enough

The following code does not fully protect against concurrent writes:

```java
if (em.find(PurchaseOrder.class, candidateId) == null) {
    em.persist(new PurchaseOrder(
            candidateId,
            "ORD-2026-X",
            new BigDecimal("100")
    ));
}
```

Between the check and the insert, another transaction can still write the same ID. This is a race condition (*time-of-check/time-of-use*). The database needs `PRIMARY KEY` and unique constraints to enforce uniqueness under concurrent load.

When a key collision occurs, the transaction may be marked rollback-only or fail. Normally, you must roll back and start a **new transaction** to retry with another ID, if the business strategy allows. Do not assume you can keep using the same EntityManager/transaction after a constraint violation error.

### 10.2. Retries Must Distinguish Key Collisions from Duplicate Requests

Two sources of conflict have different meanings:

- **Collision of a randomly generated ID:** if it truly occurs without a business conflict, a new ID can be generated and retried in another transaction.
- **Processing the same business request twice:** you should not simply swap the UUID and create two orders. You need an **idempotency key** or a unique constraint on the business request identifier to recognize an already-processed operation.

For example, an order creation command from an API carries `requestId`. Store `requestId` under an appropriate unique constraint; when the request is resent, the system looks up the prior result or resolves contention per business rules. Self-assigning a UUID only solves technical identification; **it does not create idempotency by itself**.

### 10.3. Do Not Use IDs as Proof of Access Rights

UUIDs are harder to guess than sequential numbers, yet an endpoint like `GET /orders/{id}` must still check that the user has permission to view that order. Security rules apply to all key types.

### 10.4. Indexes and ID Distribution

Increasing `BIGINT` keys are compact and easy to read while debugging; UUID v4 supports distributed allocation but is random in indexes. Performance outcomes depend on the DB engine, column type, write workload, cache levels, and index layout. Measure with realistic data and concurrency before changing key strategies.

Do not store binary UUIDs by truncating bytes or casting to `Long`: any conversion must preserve the full identifier space and remain consistent between Java and the DB. With PostgreSQL, the dedicated `UUID` type is usually appropriate; with other DBs, verify the provider's mapping.

## 11. How Assigned IDs Affect `equals/hashCode` and Associations

### 11.1. Java Identity and JPA Identity

JPA identifies an entity by **entity type + primary key** within a persistence context. Two Java variables can hold the same ID value without both being the same **managed instance**. Avoid creating two new instances with the same key inside a single context.

When an ID is assigned before `persist`, an advantage is that the ID is stable from object creation. This simplifies some `equals/hashCode` strategies compared to database-generated IDs that only appear after persist.

Still, when implementing `equals/hashCode` for JPA entities, account for provider proxies, inheritance hierarchies, entity type checks, and key immutability. Do not automatically include all mutable fields in `hashCode` and put entities into a `HashSet`: modifying a field will make elements hard to find again. Every project should pick and consistently follow one clear equality policy.

### 11.2. Creating Parent and Child When Both Need IDs Before Persist

Suppose a system has `OrderItem` and `PurchaseOrder`. Because the order's ID already exists prior to persist, code can establish links early:

```java
UUID orderId = UUID.randomUUID();

PurchaseOrder order = new PurchaseOrder(
        orderId, "ORD-2026-0004", new BigDecimal("300000")
);

OrderItem item = new OrderItem(
        UUID.randomUUID(), order, "SKU-001", 2
);
```

`OrderItem` here is an illustrative class; entity declarations, `@ManyToOne`/`@JoinColumn` mappings, constructors, and an appropriate transaction are needed for a runnable example. The parent having an ID does not mean the parent row exists in the DB yet; insert ordering, cascading, FKs, and flushing must still be handled by JPA/provider per the mapping.

Never assign foreign keys by guessing generated numbers. Assigned IDs are useful precisely because values are known upfront, yet **relationship and transaction rules remain unchanged**.

## 12. Common Mistakes

### Mistake 1: Forgetting to Assign the ID Before `persist`

```java
PurchaseOrder order = new PurchaseOrder(
        null, "ORD-ERROR", new BigDecimal("100")
);
```

The constructor in the example proactively throws an exception. If an entity allows `id == null` without `@GeneratedValue`, the provider may report that an identifier must be manually assigned before calling `persist`.

Fix: generate or obtain the ID at entity creation; enforce a valid non-null value in the constructor/factory.

### Mistake 2: Attaching `@GeneratedValue` While Still Manually Assigning IDs

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

This mapping describes a key generated by the provider/database. Manually assigning an ID value and expecting it to always be honored is an unsafe assumption, easily causing entity-state errors or differences across providers.

Fix: **choose one clear key-ownership strategy**. Assigned ID: declare `@Id` and assign manually; generated ID: let the provider manage it via the chosen strategy.

### Mistake 3: Assuming a Non-Null ID Means the Entity Already Exists

```java
UUID id = UUID.randomUUID();
PurchaseOrder newOrder = new PurchaseOrder(
        id, "ORD-NEW", new BigDecimal("100")
);

// newOrder is still a new object, not yet persisted.
```

Fix: distinguish `new`, `managed`, and `detached` lifecycles. In Spring Data JPA, configure new-entity detection when using assigned IDs.

### Mistake 4: Changing the ID After the Entity Is Saved

Changing an ID can leave referencing FKs, identity caches, and persistence contexts inconsistent. If business rules require changing a display code, store that code in a separate field. If you truly must "change a PK", treat it as a deliberate data migration, not a normal setter.

### Mistake 5: Using Unvalidated External Codes

Codes from partners or user input can be duplicated, malformed, too long, or belong to the wrong tenant. Validate, normalize, verify origin, and enforce uniqueness in the DB. Never accept a client-supplied ID as proof the client is authorized to update that record.

### Mistake 6: Regenerating IDs When Retrying the Same Business Operation

If a transaction commits successfully but the response is lost, the caller may resend the request. Generating a new UUID and persisting on every retry can create duplicate business records. Use an idempotency key, deduplication, or business key constraints independent of the UUID.

### Mistake 7: Confusing `@PrePersist` with Assigning Keys Before `persist`

The `@PrePersist` callback runs while the provider processes the persist operation. Although it can be used in some mechanisms to assign values prior to SQL, it **does not satisfy the requirement "the ID must exist before calling `persist`".** If other code needs the ID before that call, generate and assign it directly in the constructor/factory or an identifier service.

## 13. Key Strategy Selection Process

Answer these questions in order:

1. **Must the ID exist before saving?** If yes, an assigned ID is a natural choice.
2. **Where does the ID come from?** Application-generated UUID, number from an ID service, or stable business key?
3. **Do multiple processes create data concurrently?** Choose an ID source that avoids cross-process collisions; the DB must still enforce constraints.
4. **Can the ID change due to business rules?** If so, separate an immutable technical ID from the business code.
5. **Is time-ordering or index optimization required?** Consider key type, DB type, and actual workload.
6. **Does the application use `EntityManager.persist` or repository `save`?** Ensure new-entity detection works properly.
7. **Can retries replay the same request?** Design idempotency independent of the technical key.

Suggestion table:

| Context | Approach |
|---|---|
| Multi-instance system needing IDs immediately to link data | Application-generated UUID assigned before `persist` |
| Strictly immutable, globally unique business code | Can use the code as `@Id` if long-term coupling is acceptable |
| Mutable business code | Immutable technical PK; business code as a separate field |
| Need compact `Long`, issuing IDs across multiple nodes | Controlled distributed numbering service/algorithm |
| Already using DB sequences well, no need for ID before persist | Provider-managed `SEQUENCE` may be simpler |
| Spring Data JPA with assigned IDs | Nullable `@Version` or `Persistable<ID>` to support `isNew` |

## 14. Practical Exercises

**Exercise 1 — Prove When the ID Exists.** Run the `PurchaseOrder` example, printing the ID before `persist`, after `persist`, and after reloading via `em.find`. Explain why all three print the exact same value, even if SQL only runs at flush/commit.

**Exercise 2 — Test Missing Key.** Remove the `Objects.requireNonNull(id)` check from the constructor and pass `null` before `persist`. Observe the provider's exception; restore the constructor validation afterward.

**Exercise 3 — Test Duplicate Key.** Insert one order successfully, open a new transaction, and create another object reusing the same UUID with a different order code. Observe the primary key error. Explain why you should not automatically retry on the failed transaction.

**Exercise 4 — Add a Business Key.** Create a unique `externalRequestId` field to prevent duplicate processing of the same request. Try sending two requests with the same `externalRequestId` but two different generated UUIDs. Identify which constraint must block the second record.

**Exercise 5 — Create an Entity with a Composite Key.** Using `DocumentId(tenantId, documentNo)`, create two documents with the same `documentNo` but different `tenantId` values. Write the composite primary key in the schema and explain the uniqueness scope.

**Exercise 6 — Spring Data JPA.** Create a repository for an entity whose UUID ID is assigned in the constructor. Compare `save` behavior when the entity has `@Version Long version` (initially null), without version, and when implementing `Persistable<UUID>`. Observe provider SQL to see when existence check queries occur.

## 15. Self-Check Questions

1. **How does an assigned ID differ from IDENTITY?** An assigned ID is set by the application before `persist`; IDENTITY is usually created by the DB during insert.
2. **Is `@Id` without `@GeneratedValue` valid?** Yes. This is how you declare an identifier that the application is responsible for supplying.
3. **Does an entity with an ID before `persist` already exist in the DB?** Not necessarily. It remains a new object until entered into the persistence context and written by a committed transaction.
4. **If UUID collisions are extremely unlikely, can we drop the primary key constraint?** No. The DB constraint remains the final line of defense.
5. **Does `merge` always mean "INSERT if not exists"?** No. You must understand entity state and provider behavior; do not use it ambiguously as a creation contract.
6. **Why might Spring Data JPA mistake an assigned-ID entity for an existing one?** Because some new-entity detection strategies check whether the ID is non-null; use a nullable version or `Persistable`.
7. **Should email be used as a user's primary key?** Usually not if email can change. An immutable technical ID with a unique constraint on email is easier to maintain.
8. **Does `@PrePersist` satisfy knowing the ID before calling `persist`?** No; to have the ID beforehand, assign it upon object creation or via a service prior to calling persist.

**Takeaway:** When you want **the application to assign the key before `persist`**, declare `@Id` without `@GeneratedValue`, create the ID via a stable/unique mechanism, and pass the ID into the entity **before** calling `EntityManager.persist`. The ID must remain immutable over the entity lifecycle, the database must enforce a primary key constraint, and saving must still adhere to transaction, persistence context, and framework new-entity detection rules.
