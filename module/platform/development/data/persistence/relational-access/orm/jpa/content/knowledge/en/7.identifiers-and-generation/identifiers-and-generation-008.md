# UUID Key Generation by Specification Version Used in JPA

**UUID (Universally Unique Identifier)** is a popular choice for primary keys when a system needs to generate identifiers on the application side, avoid relying on a single integer counter in the database, or exchange IDs across multiple services. However, writing `@GeneratedValue(strategy = GenerationType.UUID)` **has a version boundary**: this syntax was standardized in **Jakarta Persistence 3.1** and does not exist in older JPA or Jakarta Persistence versions.

This lesson guides you on choosing a UUID key generation strategy based on **the persistence API version being compiled**, **the runtime JPA provider**, **the Java key type**, and **the database column type**. The same "UUID key" idea can be implemented with the newer standard API, Hibernate-specific annotations, or application-assigned values prior to saving.

## 1. What Is a UUID, and How Does It Differ from Auto-Incrementing Numeric Keys?

A UUID is typically represented in 128 bits; its human-readable string format has 36 characters including hyphens, for example:

~~~text
550e8400-e29b-41d4-a716-446655440000
~~~

In Java, the `java.util.UUID` class represents this value:

~~~java
import java.util.UUID;

UUID id = UUID.randomUUID();
System.out.println(id); // Example: 550e8400-e29b-41d4-a716-446655440000
~~~

Java's `UUID.randomUUID()` creates a random version 4 (v4) UUID. Each run prints a different value. Using UUIDs reduces the need to ask the database "what is the next ID?" at object creation time, yet it does not mean UUIDs can never collide; the system must still maintain **primary key / unique constraints** in the database.

Comparison from a persistence perspective:

| Characteristic | Auto-Incrementing Numeric Key, e.g. `BIGINT IDENTITY` | UUID Key |
| --- | --- | --- |
| Value type | Usually `Long` or `Integer` | Usually `UUID`, sometimes `String` |
| Generation site | Usually in the database via identity or sequence | Can be provider, application, or database depending on design |
| Predictability of next ID | Sequential increments are usually predictable | Random UUIDs are hard to infer from another ID |
| Storage size | `BIGINT` is typically 8 bytes | Binary UUID is typically 16 bytes; text is 36 characters before overhead |
| Index locality | Usually favorable for B-trees | Random UUIDs can cause scattered inserts, depending on UUID variant/index |
| Merging multi-source data | Requires range/identifier coordination when ingesting data | Can issue IDs independently with very low collision probability |
| Security properties | Not an authorization mechanism | Hard-to-guess UUIDs still do not replace authorization |

A UUID is an **identifier value**, not an authorization system or secret token. Whenever an API receives an entity ID, the application must still check permissions to access the record.

## 2. Core Issue: Specification Version Determines Available APIs

JPA underwent a notable namespace transition:

- **JPA 2.x**, including JPA 2.2, uses the `javax.persistence` package.
- **Jakarta Persistence 3.0** switched to the `jakarta.persistence` package, yet **did not yet include** the `GenerationType.UUID` enum constant in the standard API.
- **Jakarta Persistence 3.1** added the UUID strategy to `GenerationType`.
- **Jakarta Persistence 3.2** continues to include the UUID strategy, so standard 3.1 UUID key generation code remains a sound baseline when using 3.2.

Selection table:

| Specification API | Namespace | Standard `GenerationType.UUID`? | UUID Key Implementation Approach |
| --- | --- | --- | --- |
| JPA 2.0 / 2.1 / 2.2 | `javax.persistence.*` | **No** | Application-assigned IDs; or provider-specific generators |
| Jakarta Persistence 3.0 | `jakarta.persistence.*` | **No** | Self-assigned IDs; or compatible provider-specific generators |
| Jakarta Persistence 3.1 | `jakarta.persistence.*` | **Yes** | Prefer `@GeneratedValue(strategy = GenerationType.UUID)` |
| Jakarta Persistence 3.2 | `jakarta.persistence.*` | **Yes** | Can use standard UUID strategy just like 3.1 |

**Renaming `javax.persistence` to `jakarta.persistence` does not automatically add UUID generation.** If your application uses Jakarta Persistence **3.0**, writing `GenerationType.UUID` is still a compile error, even though imports already start with `jakarta`.

Also distinguish **Java version** from **Jakarta Persistence version**. Using Java 17 or 21 does not prove the project's persistence dependency is 3.1+. The `java.util.UUID` class has existed for a long time; what changed here is **the enum and key generation contract in the JPA API**.

### 2.1. API and Provider Must Be Compatible

The runtime architecture consists of two layers:

~~~text
Entity source code
    |
    | imports javax.persistence.* or jakarta.persistence.*
    v
Persistence API (specification, enums, annotations)
    |
    | implemented by
    v
Provider (Hibernate, EclipseLink, ...)
    |
    | maps and generates SQL
    v
JDBC / database
~~~

The API determines **whether code compiles** with `GenerationType.UUID`. The provider determines **whether the system can execute that strategy**. Manually adding an API 3.1 jar does not guarantee an older provider supports 3.1 features fully.

Therefore, when choosing a UUID strategy, verify both **the actual specification version used at compile time** and **a compatible provider version at runtime**. Frameworks like Spring Boot or Jakarta EE manage these dependencies together; consult your framework's supported dependency bill of materials instead of upgrading a single jar in isolation without checking compatibility.

## 3. Standard Approach from Jakarta Persistence 3.1: GenerationType.UUID

When a project compiles against **Jakarta Persistence 3.1 or 3.2** and runs a compatible provider, declare it as follows:

~~~java
package com.example.shop.domain;

import java.util.UUID;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    @Column(name = "id", nullable = false, updatable = false)
    private UUID id;

    @Column(name = "description", nullable = false, length = 200)
    private String description;

    protected PurchaseOrder() {
        // No-arg constructor for JPA.
    }

    public PurchaseOrder(String description) {
        this.description = description;
    }

    public UUID getId() {
        return id;
    }

    public String getDescription() {
        return description;
    }
}
~~~

Meaning of each part:

1. `@Entity` turns `PurchaseOrder` into an entity within an appropriate persistence unit.
2. `@Id` marks `id` as the JPA identifier.
3. `@GeneratedValue(strategy = GenerationType.UUID)` tells the **persistence provider to allocate a UUID** for the primary key.
4. `UUID` is the Java type holding the ID value, giving APIs a strongly typed identifier.
5. `@Column(nullable = false, updatable = false)` expresses intent for a non-null, non-updatable column; a primary key constraint at the database is still required.

The application creates entities without filling in IDs manually:

~~~java
PurchaseOrder order = new PurchaseOrder("Tomorrow delivery order");

em.getTransaction().begin();
em.persist(order);
em.getTransaction().commit();

UUID generatedId = order.getId();
System.out.println("New order ID = " + generatedId);
~~~

This manual transaction example assumes `EntityManager em` is application-managed with `RESOURCE_LOCAL` transactions. In JTA environments, transactions are typically coordinated by the container or transaction manager.

**When the ID becomes populated** depends on the key generation lifecycle and provider. Do not expect `new PurchaseOrder(...)` to already have an ID, because the constructor itself does not generate a UUID in this example. After successful persist/flush per provider mechanics, the entity will have a key ready for use; if you need the ID at a specific moment prior to transaction completion, design and verify key allocation timing for your active provider.

### 3.1. Can You Use `String` Instead?

Jakarta Persistence 3.1 supports UUID generation for IDs of type `java.util.UUID` **or** `java.lang.String`. Example:

~~~java
@Entity
public class ApiClient {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    @Column(length = 36, nullable = false, updatable = false)
    private String id;

    protected ApiClient() {
    }

    public String getId() {
        return id;
    }
}
~~~

With `String`, pay close attention to how the provider maps it to columns and column lengths storing text representations. In projects using databases with a native UUID type, `java.util.UUID` usually makes the Java model clearer and prevents accidentally passing arbitrary strings.

Both ID types can be valid, yet **you should never unilaterally change an active production key's type** without planning column migrations, referencing data, and API contracts.

### 3.2. Does the Spec Require UUID Version 4?

**Do not assume `GenerationType.UUID` always generates UUID v4.** The specification mandates a UUID strategy; the choice of specific UUID algorithm or version can depend on the provider and provider version within the supported standard contract.

If a system strictly requires "must be v4", "time-ordered UUID", or "a specific UUID standard", inspect your provider's configuration options, or proactively assign IDs using a controlled application mechanism. Do not write tests or business logic relying on a default UUID version without verifying and explicitly defining that requirement.

In Java, `UUID.randomUUID()` generates UUID v4, which is a **Java UUID creation API**, distinct from what `GenerationType.UUID` promises across all providers.

## 4. JPA 2.2: Why Does GenerationType.UUID Not Work?

JPA 2.2's `GenerationType` enum has these standard options:

~~~java
// Typical values of javax.persistence.GenerationType in JPA 2.2:
AUTO
IDENTITY
SEQUENCE
TABLE
~~~

It **does not define** `UUID`, so the following code fails to compile under a JPA 2.2 dependency:

~~~java
import javax.persistence.GeneratedValue;
import javax.persistence.GenerationType;

@Id
@GeneratedValue(strategy = GenerationType.UUID) // Error: UUID does not exist.
private java.util.UUID id;
~~~

Similarly, Jakarta Persistence 3.0 also lacks `GenerationType.UUID`, even though its package is `jakarta.persistence`.

When encountering an error like:

~~~text
cannot find symbol
  symbol:   variable UUID
  location: class GenerationType
~~~

check **the version of the persistence API on your compile classpath**. Simply importing `java.util.UUID` cannot fix this because `GenerationType.UUID` is an enum constant of the persistence library.

### 4.1. Portable Solution: Application-Assigned Identifiers

If you want to preserve portability without relying on provider-specific UUID generators, you can create the ID yourself **before calling `persist()`**.

With JPA 2.2, using a `String` holding the UUID representation is a clear choice because `String` is a universally supported basic type:

~~~java
package com.example.shop.domain;

import java.util.UUID;
import javax.persistence.Column;
import javax.persistence.Entity;
import javax.persistence.Id;
import javax.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @Column(name = "id", length = 36, nullable = false, updatable = false)
    private String id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    protected Customer() {
    }

    public Customer(String fullName) {
        this.id = UUID.randomUUID().toString();
        this.fullName = fullName;
    }

    public String getId() {
        return id;
    }
}
~~~

Usage:

~~~java
Customer customer = new Customer("An");
// ID has already been assigned by the application in the constructor.
String idBeforePersist = customer.getId();

em.getTransaction().begin();
em.persist(customer);
em.getTransaction().commit();
~~~

In this design, the `id` key is an **assigned identifier**: assigned by the application prior to persist. **Do not declare `@GeneratedValue`**, because the ID is not supplied by a JPA generator.

Advantages: clear ID generation rules without relying on Hibernate-specific annotations. Limitations: application code is responsible for ensuring new entities always have IDs, avoiding overwriting IDs on updates, handling rare collisions, and ensuring every instantiation path enforces the rule.

**Why not put ID assignment in `@PrePersist` as the sole default?** Lifecycle callbacks and when providers validate assigned identifiers involve implementation details; if you need certainty that the entity has an ID before `persist()`, assigning it directly in the constructor/factory is clearer. Under JPA 2.2, `java.util.UUID` may be supported by providers as a basic ID in provider-specific ways, whereas `String` in this example reduces reliance on custom UUID mappings.

### 4.2. What If You Want a `UUID` Field in Java on Legacy JPA?

You can provide a domain helper returning `UUID` from the stored string:

~~~java
public java.util.UUID getUuid() {
    return java.util.UUID.fromString(id);
}
~~~

Or use `UUID` directly on the entity if your project's provider and DB mapping support it. When doing so, verify **that your active provider version supports UUID mapping**; do not take Hibernate's behavior as a guarantee across all JPA 2.2 implementations.

## 5. Hibernate with Older Specification Versions: Provider-Specific UUID Generators

Many projects generated UUIDs before Jakarta Persistence standardized `GenerationType.UUID`. For example, Hibernate offers its own UUID generators.

### 5.1. Hibernate 5.x and `javax.persistence`

A common legacy configuration in Hibernate 5.x projects:

~~~java
package com.example.shop.domain;

import java.util.UUID;
import javax.persistence.Entity;
import javax.persistence.GeneratedValue;
import javax.persistence.Id;
import org.hibernate.annotations.GenericGenerator;

@Entity
public class Invoice {

    @Id
    @GeneratedValue(generator = "invoice-uuid")
    @GenericGenerator(
        name = "invoice-uuid",
        strategy = "org.hibernate.id.UUIDGenerator"
    )
    private UUID id;

    protected Invoice() {
    }

    public UUID getId() {
        return id;
    }
}
~~~

Important points:

- `@Id` and `@GeneratedValue` here use the `javax.persistence` namespace matching JPA 2.x.
- `@GenericGenerator` **is not a standard JPA annotation**; it belongs to `org.hibernate.annotations`.
- `generator = "invoice-uuid"` references the declared generator name.
- This approach depends on Hibernate and should be treated as **provider-version-specific code**, not a portable solution across providers.

Some projects use legacy short strategy names like `uuid2`. When maintaining older projects, check the Hibernate version because APIs, generator names, and mapping mechanics evolved across Hibernate generations.

### 5.2. Hibernate 6.x and `@UuidGenerator`

Hibernate 6 provides `org.hibernate.annotations.UuidGenerator` to define a UUID generator using Hibernate's API:

~~~java
package com.example.shop.domain;

import java.util.UUID;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import org.hibernate.annotations.UuidGenerator;

@Entity
public class Shipment {

    @Id
    @GeneratedValue
    @UuidGenerator
    private UUID id;

    protected Shipment() {
    }

    public UUID getId() {
        return id;
    }
}
~~~

This remains a **Hibernate-specific feature**, even though `@GeneratedValue` comes from Jakarta Persistence. Some Hibernate setups allow selecting UUID generation styles via attributes on `@UuidGenerator`; look up supported options and enum values for your exact Hibernate version.

If you are already on **Jakarta Persistence 3.1+ with a provider supporting `GenerationType.UUID`**, consider using the standard annotation:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.UUID)
private UUID id;
~~~

Only use a provider-specific generator when you have explicit requirements around algorithms, UUID variants, or special provider capabilities.

**Never unconditionally mix Hibernate 5 examples using `javax.persistence` with Hibernate 6 examples using `jakarta.persistence`**. Project dependencies must align namespaces and providers consistently; mixing two annotation sets on the same entity cannot fix compatibility mismatches.

## 6. Jakarta Persistence 3.0: Already `jakarta`, Yet Still No Standard UUID

This is an easy pitfall when upgrading Java EE/JPA to Jakarta:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

@Entity
public class Payment {
    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;
}
~~~

If compiling against **Jakarta Persistence 3.0**, the `GenerationType.UUID` constant does not exist, so this code fails even with the right package namespace.

There are three paths:

1. **Upgrade to Jakarta Persistence 3.1+** with a compatible provider/framework, then use `GenerationType.UUID`.
2. **Stay on 3.0** and use a UUID generator supported by your active provider.
3. **Stay on 3.0** and let the application self-assign the UUID before calling `persist()`, without `@GeneratedValue`.

Not every project can upgrade immediately. A project that must preserve an older runtime and provider can still safely use UUID keys through active ID assignment, as long as schema and lifecycle rules stay consistent.

## 7. Are AUTO, IDENTITY, SEQUENCE, and UUID Interchangeable?

JPA provides several primary key allocation strategies:

| Strategy | Concept | Relation to UUID |
| --- | --- | --- |
| `AUTO` | Provider chooses an appropriate key mechanism based on ID type and environment | Behavior depends on spec and provider; avoid if an explicit UUID mechanism is required |
| `IDENTITY` | Relies on a database identity column | Usually for auto-incrementing numbers, not "enabling UUID" |
| `SEQUENCE` | Uses a database sequence | Usually issues numeric values; not equivalent to UUID |
| `TABLE` | Uses a table for key generation | Usually uses numeric counters; not equivalent to UUID |
| `UUID` (since Jakarta 3.1) | Tells provider to allocate a UUID | Direct standard option for UUID/String IDs |

Some providers may infer UUID generation from default `@GeneratedValue` or `AUTO` when the ID property has type `UUID`. That is **not enough to assume identical behavior across all versions**. If you are on Jakarta 3.1+, the clearest way to express intent is `@GeneratedValue(strategy = GenerationType.UUID)`.

Example:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.AUTO)
private UUID id;
~~~

This snippet may be accepted or inferred by a provider according to its version's rules. For clarity and fewer implicit dependencies, write `GenerationType.UUID` on supporting versions; on older versions, select an approach supported by your provider and document it in the project.

## 8. Where UUIDs Are Stored in the Database

Key generation strategy is one dimension; **database column type** is another. The fact that the application generates a UUID does not automatically ensure the database has a matching column.

### 8.1. PostgreSQL: Native `uuid` Type

Schema example:

~~~sql
CREATE TABLE purchase_orders (
    id UUID PRIMARY KEY,
    description VARCHAR(200) NOT NULL
);
~~~

For an entity using `UUID id` with a PostgreSQL-compatible provider, this is the standard choice. Notice the difference between:

~~~sql
-- When application/provider assigns the key and sends ID on INSERT:
INSERT INTO purchase_orders (id, description)
VALUES ('550e8400-e29b-41d4-a716-446655440000', 'Demo');
~~~

and:

~~~sql
-- When the database generates it via DEFAULT:
CREATE TABLE purchase_orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    description VARCHAR(200) NOT NULL
);
~~~

`DEFAULT gen_random_uuid()` only takes effect when the SQL INSERT **omits the ID value** or uses appropriate `DEFAULT` syntax. If the JPA provider generates the key from `GenerationType.UUID` and sends it to the database, the database default is not the source of the ID for that operation.

**`GenerationType.UUID` does not mean calling PostgreSQL's `gen_random_uuid()` function.** If you truly want the database to generate keys, you need a database-generated key retrieval mechanism compatible with your JPA provider and mapping; simply adding `DEFAULT` will not make `@GeneratedValue(strategy=UUID)` delegate everything to the database.

### 8.2. Databases Without a Native UUID Column

Depending on the database and provider, UUIDs can be stored as:

- **16-byte binary** (e.g., `BINARY(16)`).
- **36-character text** (e.g., `CHAR(36)`/`VARCHAR(36)`).
- A native DB UUID type, if offered by the DB.

Text storage schema example:

~~~sql
CREATE TABLE customers (
    id CHAR(36) PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);
~~~

Binary storage schema example:

~~~sql
CREATE TABLE customers (
    id BINARY(16) PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);
~~~

These two examples are **two distinct schema options**, not portable SQL across every database. Binary storage saves space compared to text, yet requires the driver/provider to convert 128 bits consistently. Text storage is human-readable, yet consumes more storage. For Java `UUID`, how a provider picks a default JDBC/SQL type can change across dialects and provider versions.

Never pair a migration creating `CHAR(36)` with an entity configured to write `BINARY(16)` without a matching conversion mapping.

### 8.3. Foreign Key Data Types Must Match

If `purchase_orders.id` is a UUID, tables referencing order IDs also need matching columns:

~~~sql
CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    purchase_order_id UUID NOT NULL,
    product_name VARCHAR(150) NOT NULL,
    CONSTRAINT fk_order_lines_order
        FOREIGN KEY (purchase_order_id)
        REFERENCES purchase_orders(id)
);
~~~

In the entity:

~~~java
@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "purchase_order_id", nullable = false)
    private PurchaseOrder order;

    protected OrderLine() {
    }
}
~~~

This example shows that **one system can use a numeric key for `OrderLine` and a UUID key for `PurchaseOrder`**. In associations, JPA uses the mapping of `PurchaseOrder.id` to link the foreign key. Adopting UUIDs does not force every entity to use the same key type.

## 9. UUID as Primary Key vs. UUID as Business Data

Not every UUID field is a primary key. For instance, an entity has a numeric key plus a `publicToken` UUID used in an integration protocol:

~~~java
@Entity
public class DeliveryRequest {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, updatable = false)
    private UUID publicToken;

    protected DeliveryRequest() {
    }

    public static DeliveryRequest createNew() {
        DeliveryRequest request = new DeliveryRequest();
        request.publicToken = UUID.randomUUID();
        return request;
    }
}
~~~

Here `publicToken` **does not carry `@Id`**, so `@GeneratedValue(strategy = GenerationType.UUID)` is not the appropriate mechanism for it. `@GeneratedValue` in JPA is primarily for generating **primary keys**. To populate a business column, the application can assign it in a constructor/factory, or use a provider/database mechanism when explicitly designed.

Using a UUID as an API token also does not automatically make it a cryptographically sufficient authentication secret. When used as credentials, randomness, storage, and access-control requirements must be designed separately.

## 10. Which UUID Version? v4, v1, v7, and Guarantee Scopes

UUIDs have multiple versions and algorithms. Some systems choose random UUIDs, while others want time-ordered values to improve index write characteristics.

| Variant | General Characteristics | What to Remember in JPA |
| --- | --- | --- |
| UUID v4 | Random-based | `UUID.randomUUID()` creates v4 in Java; default providers do not necessarily promise v4 solely from `GenerationType.UUID` |
| UUID v1 | Based on timestamp and identifier rules per spec | Embedded metadata depends on algorithm; not suitable by default for privacy goals |
| UUID v7 | Designed to be time-ordered under modern UUID standards | `GenerationType.UUID` does not automatically promise v7; requires a specific generator if needed |
| Provider-specific algorithm | Provider may expose custom generator configs/types | Verify compatibility and behavior on your active version |

**The word "UUID" in an annotation does not imply an index-optimal layout on every database.** If you want better key locality, choose the algorithm and column type deliberately, and evaluate how the DB sorts bytes. Never assume all "time-based" UUIDs sort identically across all column encodings.

When the business only needs unique keys, ordinary random UUIDs may suffice. When strict index/insert throughput requirements apply, weigh UUID variant, data scale, actual indexes, and provider behavior. That evaluation is separate from checking whether the `GenerationType.UUID` API exists.

## 11. Comparing Three UUID Generation Styles on the Same Entity

Suppose you want to save `Order` with a UUID ID. Same goal, three approaches depending on version:

### 11.1. Standard Jakarta Persistence 3.1+ Approach

~~~java
import java.util.UUID;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

@Entity
public class OrderA {
    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    protected OrderA() {
    }
}
~~~

**Who generates:** the JPA provider per standard strategy.  
**Strength:** clear intent, no Hibernate-specific annotations needed.  
**Requirement:** API 3.1+ and compatible provider.

### 11.2. Hibernate Generator Approach When the API Lacks UUID

~~~java
import java.util.UUID;
import javax.persistence.Entity;
import javax.persistence.GeneratedValue;
import javax.persistence.Id;
import org.hibernate.annotations.GenericGenerator;

@Entity
public class OrderB {
    @Id
    @GeneratedValue(generator = "order-uuid")
    @GenericGenerator(
        name = "order-uuid",
        strategy = "org.hibernate.id.UUIDGenerator"
    )
    private UUID id;

    protected OrderB() {
    }
}
~~~

**Who generates:** Hibernate via the configured generator.  
**Strength:** allows Hibernate 5 / JPA 2.x projects to use UUIDs prior to standard 3.1.  
**Limitation:** tied to proprietary API and Hibernate version; this example uses the `javax.persistence` namespace.

### 11.3. Application-Assigned Approach Without a JPA Generator

~~~java
import java.util.UUID;
import javax.persistence.Entity;
import javax.persistence.Id;

@Entity
public class OrderC {
    @Id
    private String id;

    protected OrderC() {
    }

    public OrderC(String description) {
        this.id = UUID.randomUUID().toString();
    }
}
~~~

**Who generates:** the application via `UUID.randomUUID()`.  
**Strength:** avoids requiring `GenerationType.UUID` and supplies the ID right before persist.  
**Limitation:** all new-entity creation paths must ensure valid IDs; conversion/schema design must align.

These three snippets are **independent**, illustrating alternative choices. Never stack all three on a single `@Id` property. Pick **one authority responsible for generating the ID** per entity and apply it consistently.

## 12. Common Pitfalls During Version Upgrades

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `GenerationType.UUID` fails to compile | API is JPA 2.2 or Jakarta Persistence 3.0 | Upgrade both API **and provider** to a supporting branch, or use an alternative |
| Wrong package imports | Code still has `javax.persistence` after migrating to Jakarta, or vice versa | Align imports with your project's API/provider stack |
| `UUID` enum exists yet runtime generator fails | Provider/framework does not support it yet | Check actual dependency versions and combinations |
| `@GeneratedValue` with `UUID` works in env A but fails in B | Relying on implicit `AUTO` / provider-specific generator behavior | Declare explicit strategy and check runtime versions |
| Hibernate 5 `@GenericGenerator` code breaks on newer Hibernate | Generator APIs and mechanics changed across versions | Use standard 3.1+ API if available, or migrate to corresponding replacement |
| DB column is `VARCHAR(36)` yet ORM writes binary | JDBC type mapping mismatches schema | Align column type and provider conversion |
| Added `DEFAULT gen_random_uuid()` expecting DB to generate all IDs | Provider sends Java-generated ID in INSERT | Pick one ID source; do not assume DB default runs |
| Need ID before persist yet `getId()` is null | Provider has not invoked generator at that stage | Assign ID upfront before persist if business logic requires it |
| Expected time-ordered UUIDs yet IDs are random | Confused general UUID generation with sequential/v7 UUIDs | Choose a specific algorithm if ordering is required |
| Switching `Long id` to `UUID id` breaks associations | Foreign keys, DTOs, APIs, and migrations not updated together | Plan a full migration across the entire dependency chain |

## 13. When Should You Self-Generate UUIDs Instead of Delegating to the Provider?

Self-assigning UUIDs can make sense when:

1. The application needs the identifier **before connecting to the database**, such as emitting events or attaching IDs to async requests.
2. The project runs on JPA 2.2 / Jakarta 3.0 and prefers not to depend on provider-specific generators.
3. There is a requirement for a **specific UUID version or algorithm**, implemented via a centralized ID factory.
4. Data created across multiple services needs an ID at creation time to serve as an idempotency key or event correlation ID.

Java UUID factory example:

~~~java
public final class OrderIds {
    private OrderIds() {
    }

    public static java.util.UUID newId() {
        return java.util.UUID.randomUUID();
    }
}
~~~

Entity using assigned ID:

~~~java
@Entity
public class PurchaseOrderDraft {
    @Id
    private String id;

    private String description;

    protected PurchaseOrderDraft() {
    }

    public PurchaseOrderDraft(String description) {
        this.id = OrderIds.newId().toString();
        this.description = description;
    }

    public String getId() {
        return id;
    }
}
~~~

This way, `id` is populated immediately upon object creation, even before calling `EntityManager.persist()`. In exchange, if there are multiple constructors, data imports, or entity cloning, ensure **IDs are never accidentally reused**. Publishing an "order saved" event must still synchronize with the transaction to avoid emitting events for data that ultimately rolls back; early UUID assignment alone does not solve that problem.

## 14. Changing Numeric Keys to UUIDs Requires Changing More Than Annotations

Suppose the legacy schema is:

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);
~~~

and the legacy entity is:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

You cannot just change it to:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.UUID)
private UUID id;
~~~

and expect the running database to convert columns and foreign keys automatically. Changing primary key types impacts at least these areas:

- The primary key column and every referencing foreign key column.
- Many-to-many join tables, audit/log tables, and queue/outbox tables storing IDs.
- Generic repository types, service APIs, DTOs, JSON schemas, and URL routing.
- Import/export jobs, search indexes, event schemas, and clients storing numeric IDs.
- Existing data: requires mapping numeric IDs → UUIDs while preserving relational integrity.
- Migrations may need a dual-key transition period to avoid breaking integrations.

Example high-level phased migration strategy:

~~~text
Phase 1: add new unique, nullable UUID column in DB
           -> backfill UUIDs for legacy rows
           -> add corresponding UUID FK columns to referencing tables

Phase 2: update services/APIs to understand both old and new IDs
           -> synchronize both identifier schemes during transition

Phase 3: cut all access and relationships over to UUID
           -> swap PK/FK constraints if needed, enforce constraints, clean up old columns
~~~

This is a **migration outline**, not a drop-in SQL script for every database. Table locks, column type changes, and index creation must be planned around data volume and downtime requirements.

If you only want unpredictable public IDs, it is sometimes far simpler to **keep the internal numeric primary key** and add a separate unique UUID column for public APIs. That decouples public ID exposure from the cost of migrating every foreign key in the system.

## 15. Version-Based Practice Scenarios

### Exercise 1: Can a JPA 2.2 Project Use `GenerationType.UUID`?

~~~java
import javax.persistence.GenerationType;

@GeneratedValue(strategy = GenerationType.UUID)
~~~

**Explanation:** No. JPA 2.2 does not define the `UUID` constant in `GenerationType`. You can use a Hibernate generator if the project depends on Hibernate, or assign IDs in the application; to use the standard UUID annotation, upgrade to Jakarta Persistence 3.1+ with a compatible provider.

### Exercise 2: Using Java 21 and Jakarta Persistence 3.0, Is This Statement Valid?

~~~java
import jakarta.persistence.GenerationType;

@GeneratedValue(strategy = GenerationType.UUID)
~~~

**Explanation:** No. Java 21 does not alter enums inside Jakarta Persistence 3.0. You must upgrade the persistence API/provider to a supporting version or choose another approach.

### Exercise 3: Already Using Jakarta Persistence 3.1—Which Approach Should You Pick?

~~~java
@Id
@GeneratedValue(strategy = GenerationType.UUID)
private UUID id;
~~~

**Explanation:** This is the standard expression and works well if the runtime provider supports it. There is no need to declare a Hibernate-specific generator unless an explicit custom algorithm is required.

### Exercise 4: Wanting Guaranteed UUID v4 Right in the Constructor?

~~~java
public PurchaseOrder(String description) {
    this.id = UUID.randomUUID();
    this.description = description;
}
~~~

**Explanation:** Java issues UUID v4 here. The entity should use an **assigned identifier** rather than also declaring `@GeneratedValue`, avoiding two competing key sources. You also need a database mapping compatible with `UUID` or convert to `String` per design.

### Exercise 5: PostgreSQL Has `DEFAULT gen_random_uuid()`—Does `GenerationType.UUID` Run Inside the Database?

**Explanation:** You cannot deduce that. The provider can generate the UUID in Java and send the ID in the SQL INSERT, bypassing `DEFAULT`. To make the DB generate the ID, configure an appropriate database-generated key mechanism and provider key-retrieval support.

### Exercise 6: Using `UUID` Type, Does Querying by ID Differ from `Long`?

~~~java
UUID orderId = UUID.fromString(
    "550e8400-e29b-41d4-a716-446655440000"
);

PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);
~~~

**Explanation:** `EntityManager.find()` still takes the entity class and primary key value; only the key argument type is `UUID` instead of `Long`. Pass the exact declared type of `@Id`, without assuming arbitrary strings automatically convert to UUID across all APIs.

## 16. Version-Based Decision Flow

~~~text
                Need UUID as @Id?
                        |
                        v
         Jakarta Persistence API >= 3.1 ?
                /                 \
              Yes                  No
               |                    |
               v                    v
      Compatible provider?     Willing to depend
        /          \             on provider?
      Yes           No           /       \
       |             |         Yes        No
       v             v          |          |
  GenerationType.UUID  Upgrade  Use        Self-assign
       |               deps     provider   ID in app
       |                        generator
       +---------------------------------------+
                           |
                           v
             Choose UUID/String in Java
                           |
                           v
              Match column type + foreign keys
                           |
                           v
              Enforce single ID source
                           |
                           v
            Persist, find, join, migration
~~~

Quick decision roadmap:

1. **Identify exact API version**: `javax.persistence` 2.x, `jakarta.persistence` 3.0, or `jakarta.persistence` 3.1+.
2. **Identify runtime provider** and its API support level.
3. **Choose one ID source**: standard provider, proprietary generator, application, or database.
4. **Pick matching Java and SQL types**: `UUID`/`String` and `uuid`/binary/text per database.
5. **Keep FK types, APIs, and migrations consistent** with the PK type.
6. **Do not assume UUID version or ID timing** beyond the actual guarantees of your chosen API and generator.

## 17. Conclusion

**Standard UUID generation capability depends on the JPA specification version in use:**

- On **JPA 2.2 and earlier**, `GenerationType.UUID` does not exist yet; use application-assigned IDs or a provider-specific generator.
- On **Jakarta Persistence 3.0**, the namespace changed to `jakarta.persistence`, yet **`GenerationType.UUID` still does not exist**.
- From **Jakarta Persistence 3.1** onward, `@GeneratedValue(strategy = GenerationType.UUID)` is the standard mechanism asking the provider to generate UUID keys; **Jakarta Persistence 3.2** continues supporting it.
- With **Hibernate**, proprietary generators exist per generation, such as `@GenericGenerator` in legacy code and `@UuidGenerator` in Hibernate 6; those APIs should not be assumed portable across all JPA providers.
- Regardless of approach, design **Java type, SQL column, foreign keys, transactions, and key-creation rules** consistently.

A practical principle: **pick your key generation strategy based on actual API/provider versions, then align who generates the UUID and how the database stores it**. That prevents compile errors, runtime failures, and subtle mismatches when switching environments or upgrading the ORM.
