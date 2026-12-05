# Constructors, @PersistenceCreator, and Immutable Entities

When using **Spring Data Cassandra**, most introductory examples build entities with a no-arg constructor and setter methods. However, an entity can easily be designed to be **immutable**: every required field is passed through a constructor, declared `final`, and exposed with no setters that mutate state after creation.

This design helps when data is read from Apache Cassandra and passed into service layers, repositories, or `CassandraTemplate`. It keeps a Java object in a consistent state in memory and clarifies what data is required to construct a valid entity. However, the framework must know **which constructor to call** and **which parameter maps to which property**. The **`@PersistenceCreator`** annotation addresses this by designating the instantiation point for persistence.

This lesson belongs to the **Entity Mapping** chapter. We will cover constructor binding, `@PersistenceCreator`, mapping Cassandra primary keys, immutable entities, Java records, copy-style updates, testing, and constraints of distributed data modeling.

> **Important distinction:** An immutable Java entity does not mean the Cassandra record cannot change. Immutability here describes **object state in the JVM**; the database can still receive `INSERT`, `UPDATE`, `DELETE`, or upsert mutations by primary key.

## 1. How Does Spring Data Instantiate an Object When Reading a CQL Row?

Suppose Cassandra returns a row:

```text
tenant_id     = 11111111-1111-1111-1111-111111111111
order_id      = 22222222-2222-2222-2222-222222222222
status        = "PENDING"
total_amount  = 125000.00
created_at    = 2026-11-25T03:00:00Z
```

The framework must transform that row into an `OrderDetail`. There are two general approaches:

| Entity Creation Style | Idea | Characteristics |
| --- | --- | --- |
| **No-arg constructor + property population** | Create an empty object and populate properties via setters or field access | Easy to start with, though the object can briefly exist in an incomplete state |
| **Persistence constructor + constructor binding** | Extract property values and pass them into the constructor | Allows `final` fields and enforces immutability in object structure |

Mapping flow diagram:

```mermaid
flowchart LR
    C["CQL Result Row"]
    M["Cassandra Mapping Metadata"]
    P["Locate persistence constructor"]
    A["Convert types and bind parameters"]
    O["Java Entity"]
    C --> M
    M --> P
    P --> A
    A --> O
```

When a property appears in the constructor, Spring Data attempts to pass that property's value to the matching parameter. Remaining properties can be populated afterward via property population if metadata and entity design allow. For an immutable entity where all fields are `final`, include **all required persistent state** in the constructor so it never relies on post-construction field mutation.

This mapping mechanism is **distinct from Cassandra's data-reading logic**: the partition key locates the partition; clustering columns order rows within the partition; the consistency level sets replica confirmation requirements. Constructors only govern how a returned row is materialized into a Java object.

## 2. Why Consider Immutable Entities?

Consider an entity with an order status. In a mutable style:

```java
OrderDetail order = repository.findById(key).orElseThrow();

order.setStatus("PAID");
order.setTotalAmount(null); // Can accidentally create an invalid state.
```

An object shared across methods can be modified anywhere without expressing an explicit update through a dedicated API.

In an immutable style:

```java
OrderDetail order = repository.findById(key).orElseThrow();

OrderDetail paid = order.withStatus("PAID");
// order retains its original status; paid is a new object.
```

Some benefits:

- **Consistent state:** the constructor can validate invariants, such as ensuring an order ID is never `null`.
- **Easier reasoning:** a reference to an object cannot be silently altered by setters elsewhere.
- **Friendly to asynchronous processing:** sharing immutable objects reduces state-mutation race conditions in the JVM, provided nested objects are also handled properly.
- **Explicit update intent:** methods like `withStatus(...)` return a new instance and clearly signal a proposed state transition.
- **Simpler testing:** instantiate objects with complete inputs and compare before/after states cleanly.

Trade-offs:

- Constructors can become long if a row has many fields.
- Adding schema columns requires revisiting constructors and backward compatibility.
- Some libraries or serialization tools impose their own constructor/accessor rules.
- Changing one field yields a new object; saving to Cassandra remains an **explicit persistence operation**.
- Java immutability is only **shallow** if an object holds references to mutable `List`, `Map`, or child objects. Deep immutability requires copying and protecting nested collections.

**Not every entity must be immutable.** Base the choice on entity size, team conventions, and update patterns. What matters is understanding how the framework constructs objects and what your mapping layer supports.

## 3. Sample CQL: Table Accessed by Order Identifier

To focus on constructors, we use a simple read model with a composite partition key:

```sql
CREATE KEYSPACE IF NOT EXISTS orders_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc_hcm': 3
};

CREATE TABLE IF NOT EXISTS orders_ks.order_details_by_id (
    tenant_id uuid,
    order_id uuid,
    status text,
    total_amount decimal,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
```

DC names, RF, and keyspace names are **design examples**; match your real topology. A single-node lab cannot run RF 3 with the same availability guarantees as a three-node cluster. Assume the table was created ahead of the app by migrations or an appropriate schema tool.

In this table:

- `(tenant_id, order_id)` is the **composite partition key**.
- There are no clustering columns because each tenant–order pair identifies one logical row.
- `status`, `total_amount`, and `created_at` are regular columns.
- Querying a specific order requires both `tenant_id` and `order_id`.

```sql
SELECT tenant_id, order_id, status, total_amount, created_at
FROM orders_ks.order_details_by_id
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222;
```

We will map this row to an immutable entity with key `OrderKey` and payload `OrderDetail`.

## 4. Immutable Primary Key with @PrimaryKeyClass

Spring Data Cassandra represents a composite primary key using a `@PrimaryKeyClass` with `@PrimaryKeyColumn` fields.

Example:

```java
import java.io.Serializable;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public final class OrderKey implements Serializable {

    @PrimaryKeyColumn(
        name = "tenant_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private final UUID tenantId;

    @PrimaryKeyColumn(
        name = "order_id",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private final UUID orderId;

    @PersistenceCreator
    public OrderKey(UUID tenantId, UUID orderId) {
        this.tenantId = Objects.requireNonNull(tenantId, "tenantId");
        this.orderId = Objects.requireNonNull(orderId, "orderId");
    }

    public UUID getTenantId() {
        return tenantId;
    }

    public UUID getOrderId() {
        return orderId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderKey that)) return false;
        return tenantId.equals(that.tenantId)
            && orderId.equals(that.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, orderId);
    }
}
```

Key points to notice:

1. Both `tenantId` and `orderId` have `type = PrimaryKeyType.PARTITIONED`, corresponding to the two columns in the **same partition key**.
2. `ordinal` specifies the order of key components in mapping metadata.
3. `snake_case` CQL column names are specified via `name`; Java property names remain `tenantId` and `orderId`.
4. The constructor accepts both properties, checks for non-`null` values, and initializes the `final` fields.
5. `equals` and `hashCode` use all key components so Java key identity stays consistent.
6. `Serializable` is commonly implemented on key objects in Java/Spring examples; actual serialization needs depend on how your application uses them.

**Java version note:** `instanceof OrderKey that` requires pattern matching for `instanceof` (Java 17+). For older Java versions, use a standard cast.

### Why Include @PersistenceCreator When There Is Only One Constructor?

If a class has **only one suitable constructor**, Spring Data can usually pick it without an annotation. Here we add `@PersistenceCreator` to make the read-path constructor explicit. The annotation becomes essential when a class has multiple constructors or factory methods that introduce ambiguity.

Do not mistake `@PersistenceCreator` for an instruction to create a table in Cassandra. It is a **Java materialization hint**, completely separate from `SchemaAction`.

## 5. Immutable Entity with @PersistenceCreator

An entity mapping `order_details_by_id`:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("order_details_by_id")
public final class OrderDetail {

    @PrimaryKey
    private final OrderKey key;

    @Column("status")
    private final String status;

    @Column("total_amount")
    private final BigDecimal totalAmount;

    @Column("created_at")
    private final Instant createdAt;

    @PersistenceCreator
    public OrderDetail(
        OrderKey key,
        String status,
        BigDecimal totalAmount,
        Instant createdAt
    ) {
        this.key = Objects.requireNonNull(key, "key");
        this.status = Objects.requireNonNull(status, "status");
        this.totalAmount = totalAmount;
        this.createdAt = Objects.requireNonNull(createdAt, "createdAt");
    }

    public OrderKey getKey() {
        return key;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public OrderDetail withStatus(String newStatus) {
        return new OrderDetail(key, newStatus, totalAmount, createdAt);
    }
}
```

Class highlights:

- `@Table` declares the table name, `@PrimaryKey` marks the primary key property, and `@Column` maps the remaining columns.
- `@PersistenceCreator` marks the constructor used to materialize entities from Cassandra data.
- All persistent state is passed into the constructor; all fields are `private final`.
- There are no setters. `withStatus` creates a new instance keeping the key and other fields intact.
- `BigDecimal` maps naturally to CQL `decimal`; `Instant` converts to/from CQL `timestamp` via the configured conversion mechanism.

In this example, `totalAmount` is allowed to be `null` to illustrate an optional column; `key`, `status`, and `createdAt` are treated as required by class invariants. That is a **Java domain rule**, not a claim that Cassandra automatically rejects null values on regular columns.

### Minimum Requirements for Constructor Binding to Work

- Spring Data must **accurately identify the persistent properties** of the entity.
- **Constructor parameter names must match Java property names**: `totalAmount` matches the `totalAmount` property, not the CQL column name `total_amount`.
- Parameter types must be compatible with values converted by Cassandra converters.
- Required properties must have valid values in the read data.
- If a property is omitted from the constructor, a valid post-construction assignment path must exist; for `final` fields, the safest approach is passing them through the constructor.

In Java projects, compile with `-parameters` so parameter names are retained in bytecode, or use a metadata mechanism supported by your Spring Data version. If bytecode lacks parameter names and no other discovery mechanism applies, constructor binding cannot tell which value goes to which argument.

Example with Gradle Java:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += ['-parameters']
}
```

Example with Maven Compiler Plugin:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-compiler-plugin</artifactId>
  <configuration>
    <parameters>true</parameters>
  </configuration>
</plugin>
```

These are **sample build snippets**, not a requirement to change every project's build setup; check your Java version and existing build configuration before applying.

## 6. When Is @PersistenceCreator Truly Necessary?

Consider an entity with multiple ways to instantiate it:

```java
@Table("order_details_by_id")
public final class OrderDetail {

    // Fields and annotations as in the full example above.

    @PersistenceCreator
    public OrderDetail(
        OrderKey key,
        String status,
        BigDecimal totalAmount,
        Instant createdAt
    ) {
        // Assign all persistent properties.
    }

    public OrderDetail(
        OrderKey key,
        String status,
        Instant createdAt
    ) {
        this(key, status, null, createdAt);
    }
}
```

*The snippet above is an abridged constructor-selection illustration, not a standalone compilable class.*

Both constructors can build an object, so the framework needs to know **which constructor corresponds to rows read from Cassandra**. `@PersistenceCreator` designates the full constructor.

A design that is often easier to maintain keeps **one explicit persistence constructor** and turns convenience creators into static factory methods or service methods:

```java
public static OrderDetail pending(
    OrderKey key,
    Instant createdAt
) {
    return new OrderDetail(
        key,
        "PENDING",
        BigDecimal.ZERO,
        createdAt
    );
}
```

This static factory creates new domain instances in business code, while Spring Data continues using the annotated constructor when reading rows. Some Spring Data mechanisms also support annotating a persistence factory method; check usage and precedence rules for your framework version. For learners, an **annotated constructor** is the clearest starting point.

### Scenario Breakdown Table

| Scenario | Approach |
| --- | --- |
| Only one suitable constructor receiving all properties | Spring Data usually infers it; the annotation still clarifies intent |
| Both a no-arg constructor and an all-args constructor exist | Annotate the constructor intended for materialization |
| Multiple overloaded constructors exist | Use `@PersistenceCreator` to remove ambiguity |
| Using a Java record with a canonical constructor | Modern Spring Data usually infers the canonical constructor; verify per version |
| A `final` field is not supplied in the constructor | Redesign binding, since post-construction assignment may not work |
| Entity has multiple creation paths in services | Keep factories/helpers for domain logic, separate from the persistence constructor |

The **`@PersistenceConstructor`** annotation may appear in older codebases or documentation from earlier Spring Data releases. In modern Spring Data, `@PersistenceCreator` is the preferred annotation per current reference docs. Do not add both just as a precaution.

## 7. Constructor Parameter Names and Cassandra Column Names Are Separate Layers

This is a very common bug when an immutable entity uses camelCase names while CQL uses snake_case.

Suppose CQL has:

```sql
total_amount decimal
```

Java property:

```java
@Column("total_amount")
private final BigDecimal totalAmount;
```

Correct constructor:

```java
@PersistenceCreator
public OrderDetail(
    OrderKey key,
    String status,
    BigDecimal totalAmount,
    Instant createdAt
) {
    this.key = key;
    this.status = status;
    this.totalAmount = totalAmount;
    this.createdAt = createdAt;
}
```

Constructor binding typically matches by **Java property name** `totalAmount`, while `@Column("total_amount")` maps that property to the **CQL column name**.

Error-prone style:

```java
// Illustrative naming bug example; not recommended.
@PersistenceCreator
public OrderDetail(
    OrderKey key,
    String status,
    BigDecimal total_amount, // Does not match property totalAmount.
    Instant createdAt
) {
    this.key = key;
    this.status = status;
    this.totalAmount = total_amount;
    this.createdAt = createdAt;
}
```

The Java compiler accepts the parameter name `total_amount`, yet persistence mapping may fail to match it to a property when resolving by parameter name. The result is an entity instantiation error or broken field binding on read.

Some frameworks offer extra aliases/annotations; **do not assume `@Column` on a field automatically renames constructor parameters**. Match parameter names directly to property names and verify with integration tests reading real rows.

### When Parameter Metadata Is Lost

If the same class passes inside your IDE but fails in a production build, check:

1. Whether bytecode was compiled with `-parameters`.
2. Whether multiple modules, compiler settings, or build plugins override compiler flags.
3. Whether `@PersistenceCreator` is placed on the right constructor.
4. Whether parameter names match persistent properties.
5. Whether custom converters alter CQL ↔ Java type resolution.
6. Whether materialization exception logs report a missing constructor parameter or property.

Do not "fix" the error by stripping `final` off the entire entity before finding the root cause. Many failures stem from missing constructor metadata or inconsistent mappings.

## 8. Constructor Selection Order: What Should You Know?

Spring Data Commons uses a selection policy to pick the object creation entry point for persistent entities. Exact precedence rules vary by version, though the practical flow is usually:

1. If **one valid persistence creator** is explicitly annotated, use that creator.
2. With a **single constructor**, the framework can generally infer and use it.
3. With a **Java record**, the canonical constructor is the natural candidate.
4. With multiple constructors or a no-arg constructor present, selection depends on combinations and version rules. Annotate `@PersistenceCreator` explicitly to eliminate ambiguity.

Do not annotate multiple conflicting creators expecting the framework to guess. If a class has a no-arg constructor, an all-args constructor, and a factory method, keep **one unambiguous persistence creator**.

```mermaid
flowchart TD
    A["Spring Data needs to materialize a row"]
    B{"Explicit @PersistenceCreator present?"}
    C["Use selected persistence creator"]
    D{"Single suitable constructor?"}
    E["Use inferred constructor"]
    F["Check version rules or annotate creator"]
    G["Bind parameters from persistent properties"]
    H["Instantiate entity"]
    A --> B
    B -->|Yes| C
    B -->|No| D
    D -->|Yes| E
    D -->|No / ambiguous| F
    C --> G
    E --> G
    F --> G
    G --> H
```

This diagram illustrates practical selection behavior, not an exhaustive specification of every edge case across Spring Data Commons. Especially with records, factory methods, and inheritance, consult your version's docs and verify via integration tests.

## 9. Is a Java Record a Better Option?

In modern Java, `record` offers a concise syntax for immutable value carriers. Conceptual example for a table with a **simple primary key**:

```sql
CREATE TABLE IF NOT EXISTS orders_ks.customer_profiles (
    customer_id uuid PRIMARY KEY,
    display_name text,
    preferred_language text
);
```

A record-style mapping:

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("customer_profiles")
public record CustomerProfile(
    @PrimaryKey("customer_id") UUID customerId,
    @Column("display_name") String displayName,
    @Column("preferred_language") String preferredLanguage
) {}
```

Important notes on this example:

- A Java record has a **canonical constructor** matching all record components.
- Components are implicitly final; records have no setters.
- Annotations sit on record components; propagation to fields/accessors and mapping behavior depend on annotation targets and your Spring Data Cassandra version.
- Verify that your project's Spring Data Cassandra version **supports record materialization** and confirm the mapping with integration tests. If your version lacks full support or metadata is complex, use a final class with `@PersistenceCreator` as shown earlier.
- Records only provide shallow immutability: a component holding a mutable collection can still be mutated externally unless defensively copied.

### Comparing Records and Final Classes

| Criterion | Final Class + Constructor | Java Record |
| --- | --- | --- |
| Boilerplate | Verbose; requires fields/getters and usually `equals/hashCode` | Concise; compiler generates core members |
| Constructors | Full control over logic, overloads, and factories | Canonical constructor is central |
| Validation | Arbitrary constructor validation | Can use a compact constructor |
| Inheritance | `final class` prevents subclassing | Records also cannot extend another class |
| Cassandra mapping | Depends on annotations and creator | Depends on version's record support |
| Adding a property | Update constructor and class | Update record components and canonical constructor |
| Optional fields | Flexible via constructors/factories | Requires clear rules for nullable components |

If you plan to use records for rows with composite primary keys, start with a small integration test combining `@PrimaryKeyClass`/`@PrimaryKeyColumn` on your exact runtime version. Never assume every field annotation behaves identically on record components across all releases.

## 10. What Do Repositories and CassandraTemplate Do with Immutable Entities?

A basic repository:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderDetailRepository
        extends CassandraRepository<OrderDetail, OrderKey> {
}
```

Reading and creating an updated copy:

```java
OrderKey key = new OrderKey(tenantId, orderId);

OrderDetail original = repository.findById(key)
    .orElseThrow(() -> new IllegalArgumentException("Order not found"));

OrderDetail paid = original.withStatus("PAID");

repository.save(paid);
```

What happens:

1. The repository loads the row by primary key and materializes the entity via its constructor.
2. `withStatus("PAID")` returns a **new object** with the same key without mutating `original`.
3. `save(paid)` persists `paid`'s state to Cassandra using Spring Data Cassandra/driver semantics.

**Cassandra generally treats keyed writes as upserts**, using timestamp-based last-write-wins at the cell level. Calling `save` does not imply optimistic locking, relational transactions, or checking the prior `status` before overwriting. If two concurrent requests both read `PENDING` and write different statuses, design appropriate business safeguards: idempotency, conditional updates, LWT/CAS where genuinely needed, or another conflict-resolution model.

With `CassandraTemplate`, the copy-update pattern is the same:

```java
import org.springframework.data.cassandra.core.CassandraTemplate;

public class OrderService {

    private final CassandraTemplate template;

    public OrderService(CassandraTemplate template) {
        this.template = template;
    }

    public void markPaid(OrderKey key) {
        OrderDetail current = template.selectOneById(
            key, OrderDetail.class
        );
        if (current == null) {
            throw new IllegalArgumentException("Order not found");
        }

        OrderDetail paid = current.withStatus("PAID");
        template.update(paid);
    }
}
```

This illustrates common Spring Data Cassandra APIs; verify exact signatures and update semantics for your version. For critical business flows, isolate state checks and persistence calls inside services with clear concurrency policies.

### Changing the Primary Key Is Not a Regular Field Update

If a `with...` method changes `tenantId` or `orderId`, the new object has a **different primary key**. Cassandra treats that as a **different row identity**; saving the new object does not automatically delete the row at the old key.

In tables with clustering keys such as `created_at`, changing a clustering key value likewise alters the row's position/identity inside the partition. A migration workflow may need to insert the new row, delete the old row, and manage retries, consistency, and tombstones.

Therefore, **do not expose `withKey(...)` casually**. Treat the primary key as part of business identity that services cannot swap like a regular property.

## 11. Null Columns, Projections, and Immutable Constructors

Immutability raises an important question: what if CQL does not return enough columns to satisfy the constructor?

Consider:

```java
@PersistenceCreator
public OrderDetail(
    OrderKey key,
    String status,
    BigDecimal totalAmount,
    Instant createdAt
) {
    this.key = Objects.requireNonNull(key);
    this.status = Objects.requireNonNull(status);
    this.totalAmount = totalAmount;
    this.createdAt = Objects.requireNonNull(createdAt);
}
```

If a query only selects:

```sql
SELECT tenant_id, order_id, status
FROM orders_ks.order_details_by_id
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222;
```

then `created_at` and `total_amount` are absent from the result. Mapping a row **missing required columns** into a full entity constructor can yield null/missing values or materialization failures, depending on converters and mapping logic. Here, `createdAt` has a non-null check, making failure even more likely.

### Safe Approaches

- If you need to materialize the **full entity**, select all columns required by the constructor arguments.
- For screens needing only a few fields, use a **projection/DTO designed for that column subset**, following your Spring Data version's projection support.
- Never assume `SELECT status` can construct a complete immutable aggregate.
- Avoid primitive `int`/`long` for properties that may be missing/null unless conversion rules are explicit; choose wrappers and default handling intentionally.
- When adding a new column to a schema, plan backward compatibility: older rows may not have values for the new column yet.

Example simple API DTO:

```java
public record OrderSummary(
    OrderKey key,
    String status
) {}
```

This is an **illustrative response type**, not automatically a Spring Data Cassandra projection. Querying and transforming a CQL row into a DTO must be implemented and tested with your chosen framework APIs.

### Base Null Rules on the Real Schema

In Cassandra, regular columns may be absent in a row or hold null; never assume every Java `@Column` property is non-null simply because the class declares fields `final`. Validate at data/domain boundaries and account for historical rows or unbackfilled migrations.

## 12. Field Access, Property Access, and Final Fields

Spring Data can inspect annotations on fields or properties and populate properties after construction when needed. With immutable entities, the goal is minimizing any state assigned after instantiation.

Compare:

```java
// Mutable
@Table("customer_profiles")
public class CustomerMutable {
    @PrimaryKey("customer_id")
    private UUID customerId;

    @Column("display_name")
    private String displayName;

    public CustomerMutable() {}

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

against:

```java
// Immutable
@Table("customer_profiles")
public final class CustomerImmutable {

    @PrimaryKey("customer_id")
    private final UUID customerId;

    @Column("display_name")
    private final String displayName;

    @PersistenceCreator
    public CustomerImmutable(UUID customerId, String displayName) {
        this.customerId = customerId;
        this.displayName = displayName;
    }

    public UUID getCustomerId() { return customerId; }
    public String getDisplayName() { return displayName; }
}
```

These classes highlight core mapping mechanics; the mutable example still needs getters/setters per application conventions. Constructor binding does not necessarily make every workload faster, though it avoids a post-construction property population pass.

If you encounter errors failing to assign a `final` property, check:

- Does the constructor receive every persistent property?
- Did the framework actually pick that constructor?
- Were parameter names discovered properly?
- Are there inherited properties or annotations on accessors differing from fields?
- Does the entity have read-only/transient properties or special converters?

Do not resort to ad-hoc reflection hacks to mutate `final` fields as a permanent fix. The real issue usually lies in **persistent entity design** or metadata.

## 13. Designing Immutable Entities Across Data Types

### Timestamps and Time Zones

Cassandra `timestamp` represents an absolute instant in time. `Instant` is a natural choice in Java when supported by your version's converters. Using `LocalDateTime` without pinning a time zone can introduce ambiguity during serialization, display, or comparison.

Never use `Instant.now()` inside a persistence constructor to silently backfill nulls: that makes read-back objects stop reflecting what is actually stored in the database.

### UUIDs and Primary Keys

Java `UUID` maps cleanly to CQL `uuid`. Generate primary keys **before writing** when business rules call for application-assigned identifiers. Never generate a fresh ID inside a constructor during row materialization: that breaks identity for existing rows.

### Collections

If an entity has:

```java
private final List<String> tags;
```

`final` only prevents reassigning the `tags` reference, not calling `tags.add(...)`. You can write:

```java
this.tags = tags == null ? List.of() : List.copyOf(tags);
```

when domain rules permit treating null as an empty list. Account for CQL collection semantics, nullability, element ordering, and converter compatibility. For large datasets, copying collections also carries memory cost; do not turn immutable entities into holders of unbounded Cassandra collections.

### Nested Types and UDTs

With Cassandra UDTs, a nested object can be mapped to its own Java type. For deep immutability, that UDT class must also be immutable; otherwise a `final` field on the parent entity will not protect nested state.

Test custom converters in both directions—**CQL → Java** and **Java → CQL**—especially when constructors enforce non-null or type checks.

## 14. Impact on Paging, Performance, and Table Modeling

Java immutability does not alter how Cassandra reads or stores data. A repository returning `OrderDetail` lists still needs efficient queries by partition key, clustering keys, and proper page sizes.

| Issue | Do Constructors/Immutability Solve It? | What Is Actually Needed |
| --- | --- | --- |
| Query missing partition key, wide scan | No | Query-driven table design |
| Unpaginated result list | No | Driver paging or cursor |
| Sorting outside clustering key order | No | Dedicated read model and clustering order |
| Reading from non-converged replicas | No | Business-aligned consistency policy |
| Hot partition | No | Partition key/bucket design based on load distribution |
| Unintended object mutation in JVM | Can significantly reduce it | Final fields, constructors, deep immutability where needed |
| Materialization error from missing constructor params | Directly related | `@PersistenceCreator`, parameter metadata, and conversion |
| Lost updates from concurrent writes | No | Concurrency control, idempotency, or LWT where appropriate |

Reading 20 rows has vastly different materialization overhead than reading hundreds of thousands; measure realistically if mapping ever becomes a bottleneck. Never micro-optimize constructors before auditing partitioning, result sizes, paging, and cluster latency.

## 15. Testing Constructor Mapping with Real Data

Unit tests on constructors verify domain invariants, yet they are **insufficient** to prove that Spring Data actually binds parameters properly after reading from CQL.

### Unit Test: JVM Immutability

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.Test;

class OrderDetailTest {

    @Test
    void withStatusCreatesNewInstance() {
        OrderKey key = new OrderKey(
            UUID.randomUUID(),
            UUID.randomUUID()
        );

        OrderDetail pending = new OrderDetail(
            key, "PENDING",
            new BigDecimal("125000.00"),
            Instant.parse("2026-11-25T03:00:00Z")
        );

        OrderDetail paid = pending.withStatus("PAID");

        assertEquals("PENDING", pending.getStatus());
        assertEquals("PAID", paid.getStatus());
        assertEquals(key, paid.getKey());
        assertNotSame(pending, paid);
    }

    @Test
    void keyRequiresBothIds() {
        assertThrows(NullPointerException.class,
            () -> new OrderKey(null, UUID.randomUUID()));
    }
}
```

This unit test verifies that `withStatus` does not mutate the original instance and that the constructor rejects missing keys. It does **not yet test** reading/writing Cassandra.

### Integration Test: CQL ↔ Entity Round Trip

Against a test Cassandra instance with the proper schema, an integration test can:

1. Construct `OrderKey` and `OrderDetail` with sample data.
2. Save via the repository.
3. Read back via `findById`.
4. Verify every property, especially `totalAmount`, `createdAt`, and both key components.
5. Create a copy with `withStatus`, save again, and read back to confirm.
6. Test rows with nullable columns if the domain permits them.
7. Test failure modes like missing schema columns or misnamed constructor parameters to observe real errors.

Illustrative test body assuming repository and test Cassandra are configured:

```java
OrderKey key = new OrderKey(
    UUID.randomUUID(), UUID.randomUUID());

OrderDetail expected = new OrderDetail(
    key, "PENDING", new BigDecimal("125000.00"),
    Instant.parse("2026-11-25T03:00:00Z"));

repository.save(expected);

OrderDetail loaded = repository.findById(key).orElseThrow();

assertEquals(expected.getStatus(), loaded.getStatus());
assertEquals(expected.getTotalAmount(), loaded.getTotalAmount());
assertEquals(expected.getCreatedAt(), loaded.getCreatedAt());
assertEquals(expected.getKey(), loaded.getKey());
```

This shows the core test assertions; a complete test requires keyspace/table setup, repository injection, and cleanup. In multi-replica environments, read/write visibility also depends on consistency levels, not solely constructor mapping.

### Assertions Worth Including

| Area | What to Prove |
| --- | --- |
| Composite primary key | Every component maps cleanly to/from CQL values |
| Numeric/timestamp types | No unexpected conversion error or rounding |
| Selected constructor | Object instantiates cleanly with saved properties |
| Nullable columns | Domain rules handle missing values as expected |
| Immutable copies | Previous instance remains untouched |
| Full-column queries | No materialization failures in projections |
| Live schema | Table/column names and primary keys match metadata |
| Concurrent writes | Concurrency policy aligns with business rules rather than assuming JVM immutability handles it |

## 16. Common Pitfalls When Using @PersistenceCreator

| Symptom | Common Cause | How to Check / Fix |
| --- | --- | --- |
| Cannot locate a suitable constructor | Multiple constructors, missing annotation, or invalid creator | Designate one unambiguous `@PersistenceCreator` |
| Fails to bind `totalAmount` | Parameter named `total_amount` or bytecode lacks parameter names | Use the Java property name and check `-parameters` |
| Error instantiating object when column is missing | Constructor requires non-null for a property omitted by the query | Select all required columns or use a projection/DTO |
| Timestamp/decimal conversion error | Java/CQL type or custom converter mismatch | Check schema, converters, and integration tests |
| `@PersistenceCreator` added but table still missing | Confusing constructor annotation with schema creation | Check schema migrations/`SchemaAction` |
| Entity reads cleanly but `save` writes a different row | Primary key fields were changed | Keep keys stable or use a controlled move workflow |
| `withStatus` does not update the DB | Created a new Java object without calling repository/template save | Perform an explicit persistence call |
| Concurrent requests overwrite each other's status | Upserts/concurrent writes lack conflict control | Use idempotency, conditional updates, or LWT where appropriate |
| Java `final` list can still be mutated | Mutable collection stored by reference | Use defensive copying / immutable collections |
| Failure happens only in production build | Differing compiler flags, library versions, or converters | Compare `-parameters`, dependencies, and bytecode |

Never treat constructor errors as an excuse to widen reads with `ALLOW FILTERING` or alter consistency levels. Mapping sits in a separate layer from query routing and replication.

## 17. Hands-On Exercises

### Exercise 1 — Choosing the Persistence Constructor

Consider this hypothetical class:

```java
@Table("customer_profiles")
public class CustomerProfile {
    @PrimaryKey("customer_id")
    private final UUID customerId;

    @Column("display_name")
    private final String displayName;

    public CustomerProfile(UUID customerId) {
        this(customerId, "Unnamed");
    }

    public CustomerProfile(UUID customerId, String displayName) {
        this.customerId = customerId;
        this.displayName = displayName;
    }
}
```

**Question:** Which constructor should be annotated with `@PersistenceCreator` if the `display_name` column must be accurately restored from Cassandra?

<details>
<summary>Suggested Answer</summary>

Annotate the constructor taking **both `customerId` and `displayName`**. The single-argument `customerId` constructor would overwrite the value read from the database with `"Unnamed"` if used as the persistence creator, so the Java object would no longer reflect the CQL row.

</details>

### Exercise 2 — Spotting a Parameter Name Bug

Field:

```java
@Column("created_at")
private final Instant createdAt;
```

The constructor declares a parameter named `created_at`.

**Question:** What is the risk and how should it be fixed?

<details>
<summary>Suggested Answer</summary>

The parameter name `created_at` may fail to match Java property `createdAt` when the framework binds constructor arguments by persistent property name. Rename the parameter to `Instant createdAt`, keep `@Column("created_at")` for the CQL column name, and verify `-parameters` metadata and integration tests.

</details>

### Exercise 3 — Changing Status on an Immutable Entity

A service reads an `OrderDetail` with `status = 'PENDING'` and calls:

```java
OrderDetail paid = current.withStatus("PAID");
```

**Question:** Has Cassandra data changed yet? If two concurrent requests update it, what must you consider?

<details>
<summary>Suggested Answer</summary>

No. Only a new Java object was created. You must call a repository, template, or CQL statement to persist it, and under concurrency you need idempotency, a concurrency policy, and potentially conditional updates. Java immutability does not provide automatic optimistic locking.

</details>

### Exercise 4 — Projection Missing Data

`SELECT tenant_id, order_id, status` is used to materialize `OrderDetail`, whose constructor requires `createdAt != null`.

**Question:** Why can this fail?

<details>
<summary>Suggested Answer</summary>

The query does not return the `created_at` column, leaving the mapper without a valid value for `createdAt`. Select all columns required to materialize the full entity, or use a projection/DTO matching the selected column list.

</details>

### Exercise 5 — Changing the Partition Key

An event table has `PRIMARY KEY ((device_id, bucket_day), recorded_at)`. A developer implements `withBucketDay(...)` and calls `save`.

**Question:** What happens to row identity?

<details>
<summary>Suggested Answer</summary>

`bucket_day` is part of the partition key. A different value routes Cassandra to a **different partition**. Saving the new object does not automatically delete the old row; a controlled move workflow is needed if the business genuinely requires it.

</details>

## 18. Checklist for Implementing Immutable Entities in Spring Data Cassandra

- [ ] Tables are designed around real query patterns with accurate partition and clustering keys.
- [ ] Clear distinction between Java entity immutability and mutable Cassandra row state.
- [ ] One unambiguous persistence constructor or creator is defined.
- [ ] If multiple constructors exist, `@PersistenceCreator` marks the one intended for materialization.
- [ ] Every `final` persistent property is fully initialized by the constructor.
- [ ] Constructor parameter names match Java property names; CQL names are mapped via `@Column`/`@PrimaryKeyColumn`.
- [ ] Bytecode preserves parameter names or uses a framework-supported metadata mechanism.
- [ ] Primary key properties match schema types and ordinals; keys implement `equals/hashCode` properly.
- [ ] Copy/with methods never silently alter partition or clustering keys.
- [ ] Null handling and legacy pre-migration data rules are defined.
- [ ] Timestamp, decimal, collection, and UDT conversions are tested.
- [ ] Full CQL → entity → update → re-read round trips are verified in integration tests.
- [ ] Queries return all required columns or use compatible projections.
- [ ] Concurrent update, idempotency, and consistency-level policies are established for business operations.
- [ ] Paging, sorting, and performance are solved at the Cassandra model layer rather than relying on immutability.
- [ ] Annotation APIs and record support are verified against your project's Spring Data Cassandra version.

**Key takeaway:** `@PersistenceCreator` tells Spring Data Cassandra **how to materialize an entity from a CQL row**; an immutable class or record dictates **how the object holds state in the JVM**; and primary keys, queries, replication, and consistency levels dictate **how data is stored and accessed in Cassandra**. All three layers must work in harmony for clean code, reliable mapping, and predictable behavior on distributed data.
