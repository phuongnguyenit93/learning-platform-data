# Custom Value or Identifier Generators via Supported SPI in Hibernate

In a Java application using Hibernate, not every value stored in the database is supplied directly by a user or business service. Some attributes must be **generated automatically** when Hibernate executes an `INSERT` or `UPDATE` statement: primary keys, reference codes, correlation codes, timestamps, business codes, or values created by database triggers/defaults.

Examples:

- An `Invoice` record needs a unique ID before sending the SQL `INSERT`.
- An `AuditEvent` needs a correlation code generated exactly once when inserted.
- A `lastChangedAt` attribute needs to be updated when Hibernate executes an UPDATE.
- The database has a `created_at DEFAULT CURRENT_TIMESTAMP` column, and after INSERT the application needs to read back the timestamp decided by the DB.
- A legacy system has a custom ID generator and now wants to migrate to Hibernate's modern extension point.

Hibernate provides the **Generator SPI** to extend value generation purposefully. In modern Hibernate ORM, the two main branches are:

- `BeforeExecutionGenerator`: Java generates the value **before** the corresponding SQL is executed; the value can be bound via JDBC like a normal attribute.
- `OnExecutionGenerator`: the database generates the value **during** `INSERT`/`UPDATE` execution, such as via default, trigger, identity, or SQL expression; Hibernate coordinates retrieving the newly generated value.

The `@IdGeneratorType` and `@ValueGenerationType` annotations connect a custom generator to an entity attribute. These are publicly supported Hibernate extension points, preferable to hooking into internal implementation details or rewriting SQL with an event listener just to create IDs.

**Most important rule:** use built-in JPA/Hibernate generators whenever they meet the requirement. Only write a custom generator if the business contract genuinely cannot be expressed fully using `@GeneratedValue`, `@SequenceGenerator`, `@UuidGenerator`, `@CreationTimestamp`, `@UpdateTimestamp`, or `@Generated`.

> **Version scope:** examples use `jakarta.persistence` and the SPI style of Hibernate ORM 6.2–6.6/7.x. `@IdGeneratorType` was introduced in Hibernate 6.0; the unified Generator SPI with `BeforeExecutionGenerator` and `OnExecutionGenerator` is documented from Hibernate 6.2. Hibernate 5.x had older APIs like `IdentifierGenerator` and `@GenericGenerator`. Check the Javadocs for your exact running `hibernate-core` before using imports or method signatures.

---

## 1. Distinguishing "Generated Value" from "Generated Identifier"

Not every auto-generated field shares the same requirements.

| Field | Example | Purpose | Typical Generation Timing |
| --- | --- | --- | --- |
| Identifier | `id` | Stable entity identity | INSERT, must not change after creation |
| Correlation code | `eventCode` | Trace events across services | INSERT |
| Creation timestamp | `createdAt` | Record creation time | INSERT |
| Update timestamp | `updatedAt` | Record modification time | INSERT and UPDATE |
| Version | `@Version` | Optimistic locking | INSERT and UPDATE, per ORM rules |
| Database calculated column | `lineTotal` | Value computed from other columns | INSERT/UPDATE in DB |
| Business number | `invoiceNumber` | Invoice number per legal/business rules | Depends on state machine, may need dedicated service/DB |

**Primary keys** must be sufficiently unique and immutable within their defined scope. **Business numbers** sometimes follow formatting rules, per-year or per-branch numbering, or are only issued when a document transitions state. Do not automatically conflate the two concepts.

For example, a new invoice can receive `id=UUID` upon persist, while the official invoice number is assigned only when confirmed by business logic and protected by transactions/unique constraints. Writing an auto-incrementing "gapless" ID generator is not the solution for legal document numbering.

## 2. Built-In Options Before Writing SPI

JPA and Hibernate include several standard value generation strategies.

### 2.1. Database Identity

```java
@Entity
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
}
```

The database creates the ID on INSERT. Hibernate uses driver/dialect-compatible generated key retrieval.

Suitable when the database uses identity/auto-increment. Potential downsides include limiting INSERT batching and forcing INSERT execution timing to obtain the ID, depending on Hibernate/DBMS.

### 2.2. Database Sequence

```java
@Entity
public class PurchaseOrder {

    @Id
    @SequenceGenerator(
        name = "purchaseOrderSeq",
        sequenceName = "purchase_order_seq",
        allocationSize = 50
    )
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "purchaseOrderSeq"
    )
    private Long id;
}
```

Suitable when the DBMS supports sequences. Hibernate provides optimizers to reduce round trips, though sequence configuration and allocation size must align with DDL and any other writers sharing the sequence.

### 2.3. UUID

```java
@Entity
public class Payment {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;
}
```

`GenerationType.UUID` belongs to Jakarta Persistence 3.1 and applies only if your JPA/Hibernate stack supports it.

Hibernate also provides:

```java
@Entity
public class Payment {

    @Id
    @org.hibernate.annotations.UuidGenerator
    private UUID id;
}
```

Hibernate's `@UuidGenerator` lets you choose strategy/algorithm per version. For ordinary UUIDs, **there is no need to write a custom `BeforeExecutionGenerator` just to call `UUID.randomUUID()`**.

### 2.4. Timestamps and DB-Created Values

```java
@CreationTimestamp
private Instant createdAt;

@UpdateTimestamp
private Instant updatedAt;
```

Or let the database generate it:

```java
@CurrentTimestamp(source = SourceType.DB)
private Instant modifiedAt;
```

Depending on Hibernate version, mapping, and preference for JVM vs. DB time, pick the appropriate annotation. An audit timestamp does not necessarily need to be generated via custom SPI.

### 2.5. Quick Selection Table

| Need | Option to Consider First | When Custom SPI Is Useful |
| --- | --- | --- |
| DB auto-increment ID | `IDENTITY` | Rarely; prefer DB/provider |
| Sequence ID | `SEQUENCE` + `@SequenceGenerator` | Specialized strategy inexpressible with standard options |
| UUID ID | `GenerationType.UUID` / `@UuidGenerator` | Proprietary ID structure/algorithm with explicit contract |
| Created/updated timestamp | `@CreationTimestamp` / `@UpdateTimestamp` | Custom tested timestamp logic |
| DB default/trigger | `@Generated` / `@GeneratedColumn` | Custom `OnExecution` only when built-in mappings fall short |
| Automatic correlation code | Service/domain method or custom value generator | Tightly bound to INSERT lifecycle and reused across entities |
| Unique document number | DB allocator/sequence + unique constraint | Custom SPI is only part of it; business transaction still needed |

**Do not write a generator just because you can.** Every custom SPI is code coupled to the ORM lifecycle that must be maintained across Hibernate upgrades.

## 3. What Does "Supported SPI" Mean?

An SPI (*Service Provider Interface*) is an extension interface exposed publicly by a framework for applications or libraries to implement. For generators, Hibernate exposes types in `org.hibernate.generator` and meta-annotations in `org.hibernate.annotations`.

A purposeful approach:

```text
Entity field
   |
   v
Custom annotation @SalesId / @GenerateCode
   |
   v
@IdGeneratorType / @ValueGenerationType
   |
   v
Generator implementation
   |                      |
   v                      v
BeforeExecutionGenerator  OnExecutionGenerator
   |                      |
   v                      v
Java creates value        Database creates value
   |                      |
   v                      v
Bind to INSERT/UPDATE     SQL/trigger/default/identity
                          |
                          v
                    Hibernate retrieves value
```

The goal is using APIs with a public contract:

- Do not subclass/modify Hibernate internals not designed as extension points.
- Do not rely on undocumented internal callback ordering.
- Do not manually call JDBC `commit`/`close` inside a generator.
- Do not mutate initialized mapping metadata via runtime reflection.
- Do not use `@PrePersist` as a blind replacement for standard identifier generation strategies.

SPI APIs can still change across major/minor versions per Hibernate's policy. Always pin dependencies and check migration guides/Javadocs when upgrading.

## 4. The `Generator` Contract

In Hibernate 6.x, the root interface of the value generation system is:

```java
org.hibernate.generator.Generator
```

Two primary extension branches:

```java
org.hibernate.generator.BeforeExecutionGenerator
org.hibernate.generator.OnExecutionGenerator
```

A generator typically provides:

- `getEventTypes()`: which events cause it to regenerate a value.
- `generatedOnExecution()`: whether the value is generated in the DB when SQL runs or beforehand in Java.
- For `BeforeExecutionGenerator`: `generate(...)`.
- For `OnExecutionGenerator`: how to represent the column/SQL expression and the mechanism for Hibernate to retrieve generated values.

### Generation Events

```java
org.hibernate.generator.EventType
org.hibernate.generator.EventTypeSets
```

Provided sets:

| Event Set | Meaning |
| --- | --- |
| `EventTypeSets.INSERT_ONLY` | Generate on Hibernate INSERT |
| `EventTypeSets.UPDATE_ONLY` | Generate on Hibernate UPDATE |
| `EventTypeSets.INSERT_AND_UPDATE` | Generate on both |
| `EventTypeSets.NONE` | Does not participate in generation events |
| `EventTypeSets.ALL` | Set of events supported by the SPI |

**Identifier generators must be INSERT-only** because an entity's ID must not arbitrarily change on UPDATE.

### Do Not Confuse Generation Events with Event Listeners

Generator SPI's `EventType.INSERT` describes value generation timing in the SQL lifecycle. It is not `PostInsertEventListener` or a domain event publishing mechanism, nor does it mean "right when the entity constructor runs."

## 5. How Does `BeforeExecutionGenerator` Work?

The interface has the core method:

```java
Object generate(
    SharedSessionContractImplementor session,
    Object owner,
    Object currentValue,
    EventType eventType
);
```

Parameter meanings:

| Parameter | Role |
| --- | --- |
| `session` | Hibernate Session coordinating the operation |
| `owner` | Entity owning the generated field |
| `currentValue` | Value currently assigned to the field, may be null |
| `eventType` | INSERT or UPDATE triggering generation |

The generator returns a Java value compatible with the mapped attribute's type. Hibernate handles inserting that value into the corresponding SQL.

Semantically:

```text
Entity.persist / flush
      |
      v
Hibernate determines INSERT must run
      |
      v
BeforeExecutionGenerator.generate(...)
      |
      v
id = "SO_..." or eventCode = "EVT_..."
      |
      v
INSERT ... VALUES (?, ?, ...)
      |
      v
Database
```

**Before-execution generation does not mean the callback runs right when `persist()` is called in every strategy.** When Hibernate needs the value and when SQL is issued depend on the generator/mapping/flush. Do not build business logic assuming a specific order "seen in logs" for a single version.

## 6. Custom ID Generator Using a Type-Safe Annotation

Example business requirement: `SalesDocument`'s ID is stored as a string prefixed with `SO_` plus a sufficiently long random component, e.g.:

```text
SO_37e51c8e1e954365af6707b306cd4e7d
```

This is a **surrogate ID** with a prefix to distinguish object types in logs. Do not treat it as a contiguous business sequence number or a time-ordered sort key.

We implement it with:

1. Meta-annotation `@IdGeneratorType`.
2. Custom annotation `@SalesId`.
3. Class `SalesIdGenerator implements BeforeExecutionGenerator`.
4. Entity field `@Id @SalesId(...)`.

Example targets Hibernate 6.2+.

### 6.1. Declaring Annotation `@SalesId`

```java
package com.example.sales.id;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.hibernate.annotations.IdGeneratorType;

@IdGeneratorType(SalesIdGenerator.class)
@Target({ElementType.FIELD, ElementType.METHOD})
@Retention(RetentionPolicy.RUNTIME)
public @interface SalesId {
    String prefix() default "SO_";
}
```

Explanation:

- `@IdGeneratorType(SalesIdGenerator.class)` links the annotation to the Generator SPI.
- `@Target` permits placement on a field or getter matching the entity's access type.
- `@Retention(RUNTIME)` is mandatory so Hibernate can read the annotation at bootstrap.
- Member `prefix` is explicit, typed configuration.

`@SalesId` **does not need** `@GeneratedValue(generator = "...")`, because the custom annotation itself declares the ID generator.

### 6.2. Implementing `SalesIdGenerator`

```java
package com.example.sales.id;

import java.lang.reflect.Member;
import java.util.EnumSet;
import java.util.UUID;

import org.hibernate.engine.spi.SharedSessionContractImplementor;
import org.hibernate.generator.BeforeExecutionGenerator;
import org.hibernate.generator.EventType;
import org.hibernate.generator.EventTypeSets;
import org.hibernate.generator.GeneratorCreationContext;

public class SalesIdGenerator implements BeforeExecutionGenerator {

    private final String prefix;

    public SalesIdGenerator(
            SalesId annotation,
            Member annotatedMember,
            GeneratorCreationContext context) {

        String configuredPrefix = annotation.prefix();

        if (!configuredPrefix.matches("[A-Z]{2,8}_")) {
            throw new IllegalArgumentException(
                "SalesId prefix must look like SO_ or ORDER_"
            );
        }

        this.prefix = configuredPrefix;
    }

    @Override
    public EnumSet<EventType> getEventTypes() {
        return EventTypeSets.INSERT_ONLY;
    }

    @Override
    public Object generate(
            SharedSessionContractImplementor session,
            Object owner,
            Object currentValue,
            EventType eventType) {

        String randomPart = UUID.randomUUID()
            .toString()
            .replace("-", "");

        return prefix + randomPart;
    }
}
```

This is a Java-side generator:

- Hibernate instantiates/initializes the generator from annotation metadata.
- Constructor receives the annotation configuration, annotated member, and creation context.
- `getEventTypes()` returns INSERT-only.
- `generate(...)` returns the String ID before SQL INSERT.
- Does not acquire connections, open transactions, or call `session.persist()` inside the generator.

`Member` and `GeneratorCreationContext` are passed in case mapping/metadata validation is needed. The example omits using them since only `prefix` is needed. If building on a different Hibernate version, verify supported constructor signatures for that version.

### 6.3. Applying to the Entity

```java
package com.example.sales.model;

import com.example.sales.id.SalesId;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "sales_documents")
public class SalesDocument {

    @Id
    @SalesId(prefix = "SO_")
    @Column(name = "id", length = 48, nullable = false)
    private String id;

    @Column(nullable = false)
    private String title;

    protected SalesDocument() {}

    public SalesDocument(String title) {
        this.title = title;
    }

    public String getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
```

This example returns a 3-character prefix plus 32 hex characters, totaling 35 characters; column length 48 suffices for `SO_`. If the annotation allows longer prefixes, the schema must have matching limits. Never change prefixes arbitrarily once production data exists.

### 6.4. Usage

```java
@Transactional
public String createDocument(String title) {
    SalesDocument doc = new SalesDocument(title);

    entityManager.persist(doc);
    entityManager.flush();

    return doc.getId();
}
```

`flush()` is included in the example to force Hibernate to execute pending operations and surface constraint errors early in the transaction. It is **not commit**; the outer `@Transactional` coordinates commit. With a before-execution generator, the ID may be ready before flush, but do not generalize that assumption across all generators.

### 6.5. This Is Only an SPI Learning Example

If the sole requirement is a "globally unique ID," a native `UUID` + `@UuidGenerator` is usually better than a custom String ID. Prefixed strings:

- Are longer and occupy more bytes in PK/FK/indexes.
- Have poorer index locality when the suffix is a random UUID.
- Do not support sorted-by-creation semantics.
- Require a database unique constraint to guard against collisions.
- Can cause clients to rely on ID formatting that is not a business contract.

**Only choose a prefixed ID format when benefits outweigh costs and migration/operational constraints are accepted.**

## 7. Why Must There Be a Unique Constraint in the Database?

A generator can make collision probability extremely low, yet Java code cannot replace a database uniqueness constraint.

```sql
CREATE TABLE sales_documents (
    id VARCHAR(48) PRIMARY KEY,
    title VARCHAR(255) NOT NULL
);
```

The primary key constraint blocks two transactions from inserting the same ID.

Never write:

```java
String id = generator.generate(...);

if (!repository.existsById(id)) {
    repository.save(doc);
}
```

and treat that as concurrency safety. Between `existsById` and INSERT, another transaction can claim that ID (**check-then-act race**).

When a real collision occurs, let the unique violation be raised; roll back the failed transaction and only retry the entire unit of work in a new transaction if policy permits, ensuring idempotency of related side effects.

## 8. Limits of Random UUIDs and Custom ID Formats

Random UUIDs have tiny collision probability under proper models, yet:

- Do not produce contiguous business sequences.
- Do not encode tenant or access permissions.
- Do not prove an entity exists.
- Do not replace idempotency keys.
- Must not be used as secrets.
- Do not guarantee data is sorted by creation time.
- Exposing different ID shapes can reveal internal object types if prefixes carry internal meaning.

If time-sortable IDs are required, evaluate UUID versions/time-sortable algorithms backed by vetted libraries and real database indexes. Do not concatenate `System.currentTimeMillis()` with a few random digits and claim it is "cluster-unique."

## 9. Alternative: Implementing `AnnotationBasedGenerator<A>`

Instead of a three-argument constructor, Hibernate exposes `AnnotationBasedGenerator<A>` so generators receive configuration in a typed manner.

Conceptual example reusing `@SalesId`:

```java
public final class ConfigurableSalesIdGenerator
        implements BeforeExecutionGenerator,
                   AnnotationBasedGenerator<SalesId> {

    private String prefix;

    public ConfigurableSalesIdGenerator() {
    }

    @Override
    public void initialize(
            SalesId annotation,
            Member member,
            GeneratorCreationContext context) {

        String candidate = annotation.prefix();

        if (!candidate.matches("[A-Z]{2,8}_")) {
            throw new IllegalArgumentException(
                "Invalid prefix"
            );
        }

        this.prefix = candidate;
    }

    @Override
    public EnumSet<EventType> getEventTypes() {
        return EventTypeSets.INSERT_ONLY;
    }

    @Override
    public Object generate(
            SharedSessionContractImplementor session,
            Object owner,
            Object currentValue,
            EventType eventType) {

        return prefix +
            UUID.randomUUID().toString().replace("-", "");
    }
}
```

To use this variant, change the meta-annotation:

```java
@IdGeneratorType(ConfigurableSalesIdGenerator.class)
public @interface SalesId {
    String prefix() default "SO_";
}
```

In real code, add imports as in the previous example.

### Constructor or `initialize`?

| Approach | Characteristics |
| --- | --- |
| Constructor `(Annotation, Member, GeneratorCreationContext)` | Receives config at creation; can store `final` fields |
| `AnnotationBasedGenerator<A>.initialize(...)` | Type `A` is compiler-checked; convenient for config/initialization |
| Constructor taking only annotation | Supported by some Hibernate versions, check Javadocs |
| Default constructor | Suitable if generator takes no config |

Do not invent a reflection-based initialization scheme undocumented by Hibernate. Each custom generator should pick **one** clear configuration mechanism.

## 10. Generators Must Not Hold Incrementing State in Instances

An incorrect example:

```java
public class UnsafeSequentialGenerator
        implements BeforeExecutionGenerator {

    private long next = 1L;

    @Override
    public Object generate(
            SharedSessionContractImplementor session,
            Object owner,
            Object currentValue,
            EventType eventType) {
        return next++;
    }

    // ...
}
```

Problems:

- Two processes/JVMs both start with `next=1`.
- Restarts reset the counter.
- If the instance is shared across threads, `next++` is non-atomic.
- Failover and scale-out cause duplicates.
- Data resets between test/prod are undefined.

`AtomicLong` only fixes races **within one JVM**, not uniqueness across multiple instances or restarts.

**For multi-node numeric IDs, use a database sequence/identity or an ID service with a clear exclusive allocation protocol, never a local variable in a generator.**

## 11. Custom Generators Using Sequences: Prefer Built-In SPI

A requirement like "SalesDocument's ID comes from sequence `sales_doc_seq` with a prefix" often tempts developers to write JDBC inside `generate`.

However, Hibernate already has battle-tested sequence generation/optimizers. If you want numeric IDs, use `@SequenceGenerator` first. If you want a prefixed display string, you can:

- Keep a numeric sequence PK.
- Create a separate business/display code derived from the ID in an appropriate business step.
- Put a unique index on the display code.
- Avoid making the display code the PK unless there is a clear benefit.

### Why Not Run `SELECT MAX(id)+1` Yourself?

```sql
SELECT MAX(id) + 1
FROM sales_documents;
```

Two concurrent transactions can see the same max. Even inside `generate`, that SQL does not become a safe allocator.

You can use locks or a dedicated numbering table, but then you must design isolation, deadlock retries, throughput, migrations, and multi-node semantics. That is a numbering subsystem, not a few generator lines.

### Sequences Can Have Gaps

Database sequences typically do not roll back allocated values, and Hibernate sequence optimizers can preallocate blocks. When a transaction fails or a process crashes, numbers can be skipped.

Do not fulfill a "gapless ID" requirement by forbidding rollbacks or dropping `allocationSize` to 1 without understanding throughput and failure modes. If regulations demand contiguous document numbers, build a dedicated numbering workflow with void/cancellation policies.

## 12. Supporting Multi-Tenancy and ID Namespaces

A system may use:

- Separate database per tenant.
- Separate schema per tenant.
- Shared schema with a `tenant_id` column.
- Hybrid routing or sharding.

The generator must understand the **uniqueness scope** of the ID.

| Model | PK Scope | Watch Out For |
| --- | --- | --- |
| Single shared database | Typically global within table | DB PK protects uniqueness |
| Schema per tenant | PKs can collide across schemas | Must include tenant context when merging data |
| Shared schema | Global PK or composite `(tenant_id, id)` | Mappings and FKs must be consistent |
| Multiple shards | Each shard has its own allocator | Avoid collisions when merging or migrating |
| Offline client IDs | Clients may generate IDs | Server-side validation and conflict handling |

If prefixing tenant into the ID, never take the tenant from an unvalidated user-controlled field. Use tenant context supplied by trusted authentication/routing per your version's API, and avoid fragile `ThreadLocal` dependencies in async flows.

### IDs Are Not Authorization

Knowing an ID from tenant A must not allow tenant B to read/edit A's record. Repositories/queries must still enforce tenant and permission checks.

### Avoid HTTP Calls to Allocate IDs Inside Generators

Calling an ID-issuing service over the network inside `generate` can:

- Block the flush/persist thread.
- Prolong transactions.
- Add timeout/failure modes.
- Easily issue duplicate IDs on non-idempotent retries.
- Couple the ORM tightly to an external service.

If business rules mandate a remote allocator, consider allocating the ID at the application boundary before persist, using an idempotent API and explicit retry handling. Do not bury distributed coordination inside a hard-to-observe SPI callback.

## 13. `@ValueGenerationType` for Non-ID Attributes

A non-ID field can be auto-generated on ORM INSERT or UPDATE. Hibernate uses:

```java
@ValueGenerationType(generatedBy = SomeGenerator.class)
```

to declare the meta-annotation for value generators.

Example: `AuditEvent` needs a correlation code formatted as `EVT_` + hex UUID, generated once on INSERT.

### 13.1. Annotation

```java
package com.example.audit;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import org.hibernate.annotations.ValueGenerationType;

@ValueGenerationType(generatedBy = CorrelationCodeGenerator.class)
@Target({ElementType.FIELD, ElementType.METHOD})
@Retention(RetentionPolicy.RUNTIME)
public @interface GeneratedCorrelationCode {
    String prefix() default "EVT_";
}
```

### 13.2. Generator

```java
package com.example.audit;

import java.lang.reflect.Member;
import java.util.EnumSet;
import java.util.UUID;

import org.hibernate.engine.spi.SharedSessionContractImplementor;
import org.hibernate.generator.BeforeExecutionGenerator;
import org.hibernate.generator.EventType;
import org.hibernate.generator.EventTypeSets;
import org.hibernate.generator.GeneratorCreationContext;

public final class CorrelationCodeGenerator
        implements BeforeExecutionGenerator {

    private final String prefix;

    public CorrelationCodeGenerator(
            GeneratedCorrelationCode annotation,
            Member member,
            GeneratorCreationContext context) {

        String candidate = annotation.prefix();

        if (!candidate.matches("[A-Z]{2,8}_")) {
            throw new IllegalArgumentException(
                "Invalid code prefix"
            );
        }

        this.prefix = candidate;
    }

    @Override
    public EnumSet<EventType> getEventTypes() {
        return EventTypeSets.INSERT_ONLY;
    }

    @Override
    public Object generate(
            SharedSessionContractImplementor session,
            Object owner,
            Object currentValue,
            EventType eventType) {

        return prefix +
            UUID.randomUUID().toString().replace("-", "");
    }
}
```

### 13.3. Entity Mapping

```java
@Entity
@Table(
    name = "audit_events",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_audit_event_code",
        columnNames = "correlation_code"
    )
)
public class AuditEvent {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @GeneratedCorrelationCode(prefix = "EVT_")
    @Column(
        name = "correlation_code",
        nullable = false,
        updatable = false,
        length = 48
    )
    private String correlationCode;

    @Column(nullable = false)
    private String action;

    protected AuditEvent() {}

    public AuditEvent(String action) {
        this.action = action;
    }

    public String getCorrelationCode() {
        return correlationCode;
    }
}
```

`jakarta.persistence.*` imports must be added in the corresponding entity file.

Here there are **two** independent generators:

- Numeric ID created by database identity via `@GeneratedValue`.
- `correlationCode` string generated by Java's custom value generator before INSERT.

The two generators need not use the same strategy, and there is no reason to make the correlation code the PK.

### 13.4. Contract of a Generated Property

`correlationCode` is a framework-generated value on INSERT, not to be arbitrarily set by the application unless the mapping explicitly supports assigned values. If business logic needs to import an existing code, design a dedicated import path and API/SPI supporting assigned values properly; do not rely on setting the field before persist and hoping the generator "skips if present" in all cases.

## 14. Generating Values on UPDATE

If a field must be regenerated when the entity is UPDATEd, the generator declares:

```java
@Override
public EnumSet<EventType> getEventTypes() {
    return EventTypeSets.INSERT_AND_UPDATE;
}
```

Illustrative generator producing a JVM timestamp:

```java
public final class VmTouchGenerator
        implements BeforeExecutionGenerator {

    @Override
    public EnumSet<EventType> getEventTypes() {
        return EventTypeSets.INSERT_AND_UPDATE;
    }

    @Override
    public Object generate(
            SharedSessionContractImplementor session,
            Object owner,
            Object currentValue,
            EventType eventType) {

        return Instant.now();
    }
}
```

To attach the generator, declare a custom annotation:

```java
@ValueGenerationType(generatedBy = VmTouchGenerator.class)
@Target({ElementType.FIELD, ElementType.METHOD})
@Retention(RetentionPolicy.RUNTIME)
public @interface GeneratedTouchTime {
}
```

Apply it:

```java
@GeneratedTouchTime
@Column(name = "touched_at")
private Instant touchedAt;
```

Required imports include `java.time.Instant`, `java.util.EnumSet`, Java annotations, and the SPI types from earlier examples. `VmTouchGenerator` uses the default no-arg constructor because the annotation passes no configuration.

**Example is solely for illustrating the SPI:** for ordinary creation/update timestamps, Hibernate `@CreationTimestamp` and `@UpdateTimestamp` are more suitable.

### UPDATE Event Only Fires When an UPDATE Occurs

A non-dirty entity does not necessarily make Hibernate emit a SQL UPDATE just because it was read or `flush()` was called. An UPDATE generator is not a clock ticking on every request.

Bulk HQL/JPQL/native SQL may also bypass per-entity lifecycle generators. If every database UPDATE regardless of source must update the timestamp, a database trigger or generated column may fit better.

## 15. Value Generators Do Not Replace Domain Invariants

Not every attribute should be generated at flush time.

For instance, a discount code must:

- Be checked against quotas.
- Potentially be entered by a user.
- Be reserved before payment.
- Remain unchanged across retries.
- Only be issued after meeting a business condition.

That belongs to an **application/domain service**, not a generic persistence generator.

Signs logic should move outside the SPI:

- Needs network API calls.
- Coordinates multiple aggregates.
- Needs explicit business ordering.
- Needs user identity, authorization, or request payload.
- Needs an external idempotency key.
- Advances/cancels workflow state.
- Value must be known before persistence occurs.

Generators fit **values determined by the persistence operation itself**, with minimal external dependencies and testable in isolation.

## 16. Generating Before SQL vs. Generating in the Database

This is the most important distinction between the two Generator SPI branches.

| Aspect | `BeforeExecutionGenerator` | `OnExecutionGenerator` |
| --- | --- | --- |
| Where generated | In Java before SQL (may query DB) | In the database when SQL runs |
| How value is passed | Hibernate can bind via JDBC parameter | Column omitted/default or SQL expression/trigger |
| Need DB value after SQL? | Normally not for the returned value itself | Usually yes, or via generated keys/RETURNING |
| Examples | UUID, code, JVM timestamp, pre-fetched sequence ID | Identity, DB default, trigger, generated column |
| Key concerns | Uniqueness, thread safety, event timing | SQL generation, dialect, retrieval strategy |
| Custom implementation | Typically simpler | More complex, database/provider-dependent |

`BeforeExecutionGenerator` does not mean "never touches the database." It may use a DB sequence to fetch an ID before INSERT. Still, the application must never manually commit/close connections or start independent transactions there.

`OnExecutionGenerator` does not mean "generated after commit." The value is generated as part of the SQL INSERT/UPDATE; it can exist inside an uncommitted transaction and roll back if the transaction fails.

## 17. Using `@Generated` When the Database Creates the Value

Suppose column `created_at` has a DDL default:

```sql
CREATE TABLE external_receipts (
    id BIGINT PRIMARY KEY,
    receipt_code VARCHAR(64) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);
```

Mapping:

```java
@Entity
@Table(name = "external_receipts")
public class ExternalReceipt {

    @Id
    private Long id;

    private String receiptCode;

    @org.hibernate.annotations.Generated(
        event = org.hibernate.generator.EventType.INSERT
    )
    @Column(
        name = "created_at",
        insertable = false,
        updatable = false
    )
    private LocalDateTime createdAt;
}
```

Hibernate knows `createdAt` is DB-generated on INSERT and can read the value back per dialect/driver capabilities. Whether it uses an extra SELECT, `RETURNING`, or another retrieval strategy depends on version and DBMS.

**Do not write a custom `OnExecutionGenerator` just to describe a simple default column** when `@Generated` suffices.

### If a DB Trigger Regenerates the Value on UPDATE

```java
@Generated(
    event = {
        EventType.INSERT,
        EventType.UPDATE
    }
)
@Column(name = "modified_at", insertable = false, updatable = false)
private Instant modifiedAt;
```

This declares when the value is generated by the database; **it does not create the trigger itself**. Actual DDL/triggers must exist and transaction/precision/timezone behavior must be verified.

### Computed/Generated Columns

If the DB supports `GENERATED ALWAYS AS`, Hibernate offers `@GeneratedColumn` in compatible versions to describe generated columns. Prefer built-in APIs before writing custom SQL expression generators.

## 18. `OnExecutionGenerator` Must Coordinate with the SQL Writer

A custom `OnExecutionGenerator` implementation may need to declare:

```java
boolean referenceColumnsInSql(Dialect dialect);

boolean writePropertyValue();

String[] getReferencedColumnValues(Dialect dialect);
```

These are **representative SPI methods** of Hibernate 6.2–6.6. They tell Hibernate:

- Whether to include the generated column in `INSERT/UPDATE`.
- Whether to bind the current value using a `?` placeholder.
- If included in SQL, which expression to emit, e.g., `current_timestamp` or a `default` marker.

Semantic examples:

```text
DB default:
  INSERT INTO table(other_field) VALUES (?)
  -> Generated column omitted from SQL.

DB expression:
  INSERT INTO table(created_at, other_field)
  VALUES (current_timestamp, ?)
  -> Column present in SQL, expression computed by DB.

Writable generated:
  SQL may contain '?' for Java value
  -> DB trigger/column transformer modifies and returns actual value.
```

**Never place raw user input into a generator's SQL expression.** SQL fragments must come from trusted code/config with proper dialect handling.

### Why Not Present a "5-Line" Custom `OnExecutionGenerator`?

A working custom `OnExecutionGenerator` also depends on:

- Generated column mapping.
- Identifier vs. non-ID.
- SQL dialect.
- Provider retrieval strategy (`RETURNING`, `getGeneratedKeys`, follow-up SELECT).
- INSERT/UPDATE event.
- Trigger/default behavior.
- Multi-table entity mappings.

If the use case only needs a default/trigger, `@Generated` is a safer and easier-to-test starting point.

## 19. Relationship to Traditional `IdentifierGenerator`

Hibernate has a long-standing extension point:

```java
org.hibernate.id.IdentifierGenerator
```

In Hibernate 6.x, `IdentifierGenerator` extends/aligns with the `BeforeExecutionGenerator` model and continues to be supported for legacy code. Built-in generators like sequence/table also historically trace back to this interface.

A traditional-style example:

```java
public final class LegacyStringIdGenerator
        implements IdentifierGenerator {

    @Override
    public Object generate(
            SharedSessionContractImplementor session,
            Object owner) {

        return "LEG_" +
            UUID.randomUUID().toString().replace("-", "");
    }
}
```

Real code needs interface and session imports from the exact Hibernate version, plus lifecycle/configuration if the generator takes parameters.

### Attaching via `@GenericGenerator`

In legacy projects you may see:

```java
@GenericGenerator(
    name = "legacy-id",
    strategy = "com.example.LegacyStringIdGenerator"
)
@Id
@GeneratedValue(generator = "legacy-id")
private String id;
```

This is **syntax for migrating/reading legacy code**. String `strategy` parameters were deprecated in Hibernate 6.2; `@GenericGenerator` was deprecated as of Hibernate 6.5 in favor of `@IdGeneratorType`.

If a project is still on Hibernate 5.x, the legacy code may be the right contract for that version. Do not delete it solely because an article uses the newer SPI; plan version upgrades and integration tests first.

## 20. Comparing API Generations

| Version/Group | Common Extension Point | How Configured | Notes |
| --- | --- | --- | --- |
| Hibernate 5.x | `IdentifierGenerator`, `@GenericGenerator` | Name/strategy/parameters | Fits legacy codebases |
| Hibernate 6.0–6.1 | `@IdGeneratorType` introduced; SPI types evolving | Custom annotation | Check exact version Javadocs |
| Hibernate 6.2–6.4 | `Generator`, `BeforeExecutionGenerator`, `OnExecutionGenerator` | `@IdGeneratorType`, `@ValueGenerationType` | Modern extension direction |
| Hibernate 6.5–6.6 | Modern SPI; `@GenericGenerator` deprecated | Type-safe custom annotation | Preferred path for new projects |
| Hibernate 7.x | Generator SPI continues to be documented | Per 7.x Javadocs | Check minor/patch changes |

Do not write a class mixing old `org.hibernate.tuple.ValueGenerator`, old `GenerationTime`, and new `Generator` and expect the compiler/ORM to figure out generation timing.

Older APIs may persist for compatibility, yet new code should pick one contract matching the target version.

## 21. Do Not Confuse Legacy `@GeneratorType` with `@ValueGenerationType`

In some online examples, you may see:

```java
@GeneratorType(...)
```

used for non-ID attributes.

This mechanism is deprecated in newer Hibernate versions. The modern direction is:

```java
@ValueGenerationType(generatedBy = MyGenerator.class)
```

with a `BeforeExecutionGenerator` or `OnExecutionGenerator` implementation.

Do not rely on old blog snippets without checking release notes/Javadocs for your Hibernate version.

## 22. Why Not Use `@PrePersist` to Replace Every Generator?

An entity might declare:

```java
@PrePersist
void beforeInsert() {
    if (externalCode == null) {
        externalCode = "CODE_" + UUID.randomUUID();
    }
}
```

JPA lifecycle callbacks are useful for certain internal values, yet **are not equivalent to the Identifier Generator SPI**.

| Mechanism | Purpose |
| --- | --- |
| `@PrePersist` / `@PreUpdate` | Entity lifecycle callbacks |
| `BeforeExecutionGenerator` | Creates field value tied to SQL INSERT/UPDATE |
| `@IdGeneratorType` | Attaches custom identifier generator contract |
| `@ValueGenerationType` | Attaches custom property generator contract |
| Hibernate event listener | Hooks broader ORM events |
| Domain service | Coordinates business rules and transactions |

A Hibernate-managed identifier may need its value at specific stages of the persistence lifecycle. Trying to create IDs in callbacks/constructors can interact unexpectedly with unsaved-value detection, cascading, merging, or flushing.

If the goal is a custom generated primary key, **use `@IdGeneratorType` or a built-in ID strategy**.

If the goal is simply an ordinary field in one entity without special reuse/integration needs, a domain method/`@PrePersist` can suffice; do not force every piece of logic into Generator SPI.

## 23. When to Use a Hibernate Event Listener Instead of a Generator?

In the *Events and Extensions* chapter, these two SPIs are often conflated.

- Generator: produces one value for one mapped attribute.
- Listener/Interceptor: observes or intervenes in a broader lifecycle event, potentially spanning multiple properties/entities.

Examples:

- Want a new string ID → generator.
- Want `createdAt` → built-in timestamp.
- Want to validate a complex business rule before state transition → domain/application layer.
- Want system-wide auditing → audit framework/Envers/appropriate event architecture.
- Want to create multiple business rows after an update → service transaction or outbox, do not cram into a generator.

**A generator is not a transaction orchestrator.** Never call a chain of `persist()` calls, send emails, or publish to Kafka from `generate(...)`; it may run before SQL/commit, be retried, or be out of sync with business boundaries.

## 24. Never Commit, Roll Back, or Close a JDBC Connection Inside a Generator

`BeforeExecutionGenerator.generate(...)` receives a Hibernate `Session`/`SharedSessionContract`. Even though the SPI allows executing Java code and accessing the database in supported scenarios, a generator **does not own transaction/connection lifecycles**.

Wrong:

```java
Connection connection = ...;
connection.commit(); // Must not hijack Hibernate's transaction.
connection.close();  // Must not close a managed connection.
```

Right:

- Use built-in Hibernate/sequence generator APIs if sequences are needed.
- Let the transaction manager handle commit/rollback.
- If JDBC must be used through a supported API, close only Statements/ResultSets you opened yourself.
- Do not spin up an independent transaction to allocate an ID when the entity operation is expected to be atomic with the current transaction, unless a dedicated allocator architecture with explicit semantics is designed.
- Do not retain `Connection`/`Session` in generator fields.

### Do Not Assume a Transaction Always Exists

ID generation can be triggered by Hibernate at different times depending on strategy; if generator code runs DB queries, understand the transaction coordinator and dialect. Never start/commit a transaction just to "ensure an ID" without considering Hibernate's lifecycle.

## 25. Generators Must Not Cause Arbitrary N+1 Queries

Suppose a batch inserts 10,000 entities. If every `generate(...)` executes:

```sql
SELECT next_value FROM custom_counter WHERE name = ?;
UPDATE custom_counter SET next_value = ...;
```

as two separate round trips, throughput can plummet, lock contention spikes, and deadlocks appear.

A database sequence with an allocation optimizer is usually far more efficient than hand-rolling a locked counter table.

If a custom generator requires DB access, measure:

- Round trips per generated value.
- Lock wait time.
- Sequence cache/allocation size.
- Impact on JDBC batching.
- Throughput across multiple threads/nodes.
- Rollback/retry cost.
- Timeouts and deadlocks.
- Recovery after crashes.

A generator that works fine for 100 records in local tests is not necessarily fit for production throughput.

## 26. `allocationSize`, Sequence Optimizers, and Uniqueness

Hibernate can use pooled sequence optimizers to preallocate a range of identifiers.

```java
@SequenceGenerator(
    name = "orderSeq",
    sequenceName = "order_sequence",
    allocationSize = 50
)
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "orderSeq"
)
private Long id;
```

Points to understand:

- The actual sequence must be configured consistently with optimizer/increment semantics.
- If other writers outside Hibernate share the sequence, they must honor the same contract.
- Allocation can leave gaps on rollbacks/crashes.
- Changing `allocationSize` is not a harmless Java tweak if the DB sequence increment differs.
- Across multiple instances, the sequence provider coordinates unique values; local counter variables do not.

If business rules need a custom ID format still backed by a sequence, reuse Hibernate's generator/optimizer instead of reimplementing a `nextval` loop.

## 27. Database-Generated ID vs. Before-Generated ID

### Before-Generated ID

Example: custom `SalesId` Generator:

```text
Hibernate knows ID before INSERT
    -> binds ID into INSERT
    -> database enforces PRIMARY KEY
```

Advantage: the ID may be ready for managing associations prior to SQL insert under the specific strategy.

### Identity-Generated ID

```text
Hibernate executes INSERT
    -> database assigns ID
    -> Hibernate reads generated key
    -> updates entity identifier
```

You cannot assume every generator has an ID before INSERT. If code needs the ID to build a message, finish the persistence operation and design an appropriate after-commit/outbox mechanism, rather than assuming `persist()` always yields an ID immediately across every strategy.

## 28. Entity IDs Must Be Stable Across UPDATEs

An identifier generator must enforce INSERT-only in the Generator SPI:

```java
@Override
public EnumSet<EventType> getEventTypes() {
    return EventTypeSets.INSERT_ONLY;
}
```

Never write an ID generator using `INSERT_AND_UPDATE` to "refresh the ID when the entity changes."

Consequences of changing an ID:

- Foreign keys point to the old ID.
- Identity map in the Persistence Context becomes invalid.
- L2 cache and ID-based associations break.
- ID-based `equals`/`hashCode` becomes unstable.
- Business events/references using the old ID can no longer find the entity.

If a display code needs to change, model it as **a separate property with an appropriate unique constraint**. Never change the primary key once an entity is persistent.

## 29. Application-Assigned IDs vs. Custom Generated IDs

There are distinct models:

- Assigned ID: application supplies the value before calling `persist`.
- Before-execution generated ID: Hibernate generator produces the value.
- On-execution ID: DB produces the value on INSERT.

Example assigned UUID:

```java
@Entity
public class ExternalImport {

    @Id
    private UUID id;

    protected ExternalImport() {}

    public ExternalImport(UUID id) {
        this.id = Objects.requireNonNull(id);
    }
}
```

Here the application/import process owns ID assignment. Do not put `@GeneratedValue` or `@SalesId` on the same field if the policy is caller-assigned.

Hibernate's Generator SPI has capabilities supporting assigned IDs in certain cases/versions, yet you must understand `allowAssignedIdentifiers()`, unsaved-value, detached/merge semantics, and write corresponding unit tests. Do not build an ad-hoc hybrid "keep if present, generate if null" without choosing a clear contract.

## 30. Custom Generators and `currentValue`

`BeforeExecutionGenerator.generate(...)` receives `currentValue`. It may be null or the property's current value, depending on event/mapping.

Do not assume:

```java
if (currentValue != null) {
    return currentValue;
}
```

is always the right policy.

Different cases:

- ID always generator-managed: caller-assigned values may need rejection.
- One-time correlation code: if caller populates the field before INSERT, policy must be explicit.
- Update timestamp: must **replace** the old value on UPDATE.
- Immutable external reference: may need to preserve the initial value.
- Legacy import: may need a separate path to retain historical IDs.

Separate domain policy from generator defaults; test cases where null vs. non-null fields are passed into `persist`/`merge`.

## 31. `@Version` Is a Special Case

Hibernate manages optimistic locking with `@Version`.

```java
@Version
private long version;
```

Do not use a custom value generator to write random version values on every entity update without understanding Hibernate's version protocol.

Version exists to detect concurrent changes. A custom version generator, if configured, must generate properly on INSERT and UPDATE, obey Hibernate and DB contracts, and never break optimistic locking.

If only normal numeric increments are needed, **use built-in `@Version`**. If timestamp versioning or DB triggers are needed, check Hibernate-supported APIs and integration-test concurrent updates.

### Version Differs from ID and Business Version

- `@Id`: immutable identity.
- `@Version`: optimistic lock state.
- `schemaVersion` or `payloadVersion`: data/payload format.

Do not apply one generator to all three purposes just because the fields contain the word "version."

## 32. Generated Values and SQL Triggers

A DB trigger may update `updated_at` or create `receipt_code`.

If the Hibernate mapping does not declare that the column is DB-generated, the object in the Session can retain an old/null value after INSERT/UPDATE.

`@Generated` informs Hibernate about DB-generated values for the specified events.

However:

- The trigger must actually exist in the schema.
- The trigger must fire on the expected INSERT/UPDATE.
- Hibernate must have a way to retrieve the DB-generated value.
- If a trigger modifies the ID, special generated-key handling requirements apply.
- If external SQL triggers an update, entities managed in another Session can still be stale.
- Query cache/L2 cache may need appropriate invalidation.

**A custom `OnExecutionGenerator` does not create triggers itself or guarantee the database was migrated properly.**

## 33. Using `@CurrentTimestamp` When an Explicit Time Source Is Needed

Hibernate 6 has the annotation:

```java
@CurrentTimestamp(source = SourceType.VM)
private Instant touchedAt;
```

or:

```java
@CurrentTimestamp(source = SourceType.DB)
private Instant touchedAt;
```

VM and DB sources have trade-offs:

| Source | Advantages | Considerations |
| --- | --- | --- |
| JVM clock | Avoids DB round trip and simple to generate | Skew between nodes; not an absolute time source |
| Database clock | Consistent across writers via DB primary in many cases | Retrieval cost, DB-specific precision/timezone |
| Domain-passed value | Easy to test via `Clock`, carries business semantics | Not the SQL execution timestamp |
| External time source | May satisfy specific compliance requirements | Network failures, latency, protocol |

If the goal is **when the business event occurred**, recording it at the application boundary via an injected `Clock` may be preferable to marking only ORM INSERT/UPDATE time.

## 34. Avoid Using Custom IDs as Contiguous Business Sequences

Example requirement:

> Every invoice has a number `"INV-2026-000001"`, unique, issued per branch, rollback-safe, and gapless.

That is not merely an ID format. You must answer:

- Is the number issued when creating a draft or when finalizing/issuing?
- On rollback, is the number reclaimed?
- When canceling an invoice, is the "voided number" retained?
- Are there two terminals issuing for the same branch?
- Which timezone defines the year boundary?
- Is there replication/sharding?
- What are local audit and legal regulations?

Practical approach usually involves:

- A stable surrogate PK, e.g., UUID/sequence.
- A dedicated allocator/sequence table or numbering service scoped by tenant/branch/period.
- A unique constraint at the right scope.
- Transactions and idempotency.
- An audit trail of issued/voided numbers.

Do not try to solve all of that inside `generate(...)` running in a callback without business context.

## 35. Transactions, Rollbacks, and Generator Side Effects

A transaction:

```java
@Transactional
public void createSale() {
    SalesDocument doc = new SalesDocument("Sale");
    em.persist(doc);

    chargeInventory(doc);

    // Transaction may roll back if chargeInventory fails.
}
```

The ID may already have been created by the generator even if the transaction eventually rolls back.

This means:

- **A generated ID** does not prove the entity committed.
- A sequence value may have been consumed and not reclaimed by rollback.
- A log/message containing the ID does not guarantee the row exists.
- Never publish to Kafka or send emails inside a generator.
- If post-commit publishing is needed, use transaction events/outbox.
- Retrying a transaction can generate a new ID; correlating request idempotency is a separate concern.

### When an ID Must Be Stable Across Retries

If an HTTP client retries the same create-order request, use a caller/application-supplied idempotency key and enforce uniqueness, optionally storing the request fingerprint. Do not rely merely on the custom generator issuing IDs fast.

## 36. Can Generator Side Effects Run Multiple Times?

Do not build business logic assuming "`generate` is guaranteed to run exactly once on every code path."

Reasons for caution:

- Persistence operations can be retried at the application level.
- Transactions can roll back after ID generation.
- An import tool or batch process can invoke mapping code differently.
- Reattachment/merge has its own lifecycle.
- Flush can occur earlier than the caller expects.
- Generator configs/versions can apply different optimizations.

Therefore, generators should have **no side effects beyond creating the value**, or only carefully designed, transactionally safe/idempotent ones under an explicit contract.

Never send HTTP requests, write external audits, update in-memory counters as a source of truth, or emit domain events inside `generate`.

## 37. Thread Safety and Generator Lifecycle

Hibernate may instantiate a generator when building metadata/`SessionFactory` and reuse it across many persistence operations. Do not assume **a fresh generator instance per entity**.

Good design:

- Immutable configuration fields, e.g., `private final String prefix`.
- Thread-safe helper objects.
- Never store `currentEntity`, `currentSession`, or transaction state in fields.
- Avoid shared mutable counters.
- Never write per-invocation mutable state onto the generator instance.
- Never cache JDBC Connections in the generator.
- Never create unbounded static per-tenant cache maps.

Example:

```java
private final String prefix;

@Override
public Object generate(...) {
    return prefix + UUID.randomUUID();
}
```

is safer than a generator sharing one `StringBuilder` appended across threads.

If a generator uses a random algorithm or allocator needing thread safety, pick a library with documented guarantees and test concurrency.

## 38. Validate Configuration at Bootstrap

Custom annotations can carry parameters:

```java
@SalesId(prefix = "SO_")
private String id;
```

The generator constructor should verify configuration invariants, such as:

- Is the prefix valid?
- Is the result type compatible with the field?
- Does max length fit the DB column?
- Does the DB dialect support the strategy?
- Is the sequence/table name valid?
- Is the allocation parameter positive?
- Is the `EventType` valid for ID/value?

Do not wait until the millionth request hits a rare branch to throw an "invalid prefix" error.

### Keep Configuration Safe

Never accept raw table/sequence names from per-request input and concatenate them into SQL. SQL identifiers cannot be bound like JDBC values; if dynamic configuration is required, allow only whitelisted trusted schema identifiers or use proper Dialect/metadata APIs.

## 39. Error Strategy: Fail Fast

If a generator cannot produce an ID, Hibernate cannot persist the entity properly.

Incorrect example:

```java
try {
    return externalAllocator.nextId();
} catch (Exception ex) {
    return "UNKNOWN";
}
```

A fixed fallback ID causes duplicates and deeper failures.

Better:

- Throw an exception with appropriate technical details.
- Let the transaction roll back per policy.
- Do not swallow errors just to INSERT a dummy value.
- If retries are needed, retry the unit of work at an outer boundary.
- Distinguish transient errors (timeout/sequence unavailable) from configuration errors (invalid mapping).

Do not log secrets/user data in exception messages.

## 40. ID Formats and Schema Migrations

When switching from `BIGINT IDENTITY` to custom String IDs:

- Foreign key tables may currently use `BIGINT`.
- API clients may assume IDs are numeric.
- Cache keys and message payloads may depend on the old ID type.
- Existing entities already have IDs that must not change arbitrarily.
- ORM associations and indexes need migration.
- Replication/backup data may contain the old format.

Do not simply change:

```java
private Long id;
```

to:

```java
private String id;
```

and add a custom generator in a rolling release without a migration plan.

A lower-risk path can be keeping the current PK and adding a newly generated `publicReferenceCode` (unique). If the real PK must change, that is a major schema/data migration, not merely an SPI exercise.

## 41. Mapping Access Type and Annotation Placement

If `@Id` is placed on the field, JPA typically uses field access for the entity:

```java
@Id
@SalesId
private String id;
```

If `@Id` is placed on the getter, access type may be property access:

```java
@Id
@SalesId
public String getId() {
    return id;
}
```

Do not place `@Id` on the getter and `@SalesId` on the field expecting Hibernate to automatically merge both in every mapping. Place generator annotations consistently with the access type and verify bootstrap metadata.

## 42. Do Not Attach Multiple Generator Annotations to the Same Attribute

Avoid:

```java
@Id
@GeneratedValue(strategy = GenerationType.UUID)
@SalesId
private String id;
```

because both try to control one ID.

Similarly, do not place two `@ValueGenerationType`-based annotations on one attribute expecting a two-step pipeline. Hibernate enforces a constraint of at most one generator annotation per property.

Choose **one owner** for generation semantics; if combining logic is needed, encapsulate it in one clearly designed generator.

## 43. Synchronizing Generated Values with Entity State

With a before-execution generator, the Java value is returned for Hibernate to place into persistence state.

With an on-execution generator, the DB creates the value and Hibernate may need to read it back from the DB so entity state reflects it.

In both cases:

- A pre-commit value does not mean the data is durable.
- Bulk/native SQL updates outside ORM may not invoke the generator.
- A detached entity does not automatically update when a DB trigger runs in another transaction.
- `refresh`/a new Session is needed to read external changes.
- L2/query caches may need invalidation if an external writer modifies data.

### Do Not Manually Modify Generated Fields in Business Code

```java
entity.setCreatedAt(Instant.now());
```

can conflict with a generator/database default if the field is configured as generated. Define a clear contract: who is the authoritative source for this field?

If business logic must allow overriding a generated value, design the API and mapping for that use case instead of casually adding a setter.

## 44. DTOs Do Not Need All ID Generation Details

In an API, you can return:

```java
public record SalesDocumentResponse(
    String id,
    String title
) {}
```

There is no need to expose generator class names, sequence allocation, L2 status, or infrastructure details.

However, if the API previously published IDs as `Long`, switching to `String` can be a breaking change. The ID format is part of the external contract if clients rely on it.

To retain flexibility to change internal strategies later, avoid encoding business meaning into primary keys, and define a separate public reference if needed.

## 45. Monitoring Generators in Production

Useful metrics:

```text
id_generation_failures_total{generator="sales-id"}
id_generation_latency_seconds{generator="sales-id"}
id_generation_collision_total{generator="sales-id"}
db_sequence_allocations_total{sequence="sales_doc_seq"}
persist_failures_total{entity="SalesDocument",reason="constraint"}
```

Use only low-cardinality labels; never use actual IDs or arbitrary tenant/customer IDs as metric labels.

For built-in sequences/identities, use appropriate JDBC/DB metrics. For very fast pure-UUID generators, heavy instrumentation can itself degrade throughput; do not measure every invocation with a network call.

### Signs Requiring Investigation

- Unusual spike in unique constraint violations.
- P95 transaction latency increases after changing generators.
- Multi-node deployment starts producing duplicate IDs.
- Numbering speed drops due to lock contention.
- INSERT batching fragments.
- ID generation depending on an external service times out.
- Sequence increment/`allocationSize` mismatch after migration.
- Changing ID data type increases index overhead.

## 46. Unit Testing Generator Logic

For a custom Generator using random UUIDs, unit tests can check format, event set, and config immutability.

Conceptual example:

```java
@Test
void generatorUsesOnlyInsertEvent() {
    SalesIdGenerator generator = new SalesIdGenerator(
        salesIdAnnotation("SO_"),
        idMember(),
        creationContext()
    );

    assertEquals(
        EventTypeSets.INSERT_ONLY,
        generator.getEventTypes()
    );
}
```

`salesIdAnnotation`, `idMember`, and `creationContext` are test project fixtures; this is an assertion illustration, not a standalone runnable JUnit class.

For cleaner unit tests, extract string generation/prefix validation into a pure Java helper so you can test without mocking `GeneratorCreationContext`.

### Format Check

```java
String id = generateBusinessId("SO_");

assertTrue(id.matches("SO_[0-9a-f]{32}"));
```

Checking format proves only representation, **not system-wide uniqueness**.

## 47. Integration Testing with Real Hibernate

A more important test bootstraps `EntityManagerFactory`/`SessionFactory` and persists against a real database.

```java
@DataJpaTest
class SalesIdGenerationTest {

    @Autowired
    TestEntityManager testEntityManager;

    @Test
    void persistsWithGeneratedId() {
        SalesDocument doc =
            new SalesDocument("First order");

        testEntityManager.persistAndFlush(doc);

        String id = doc.getId();

        assertNotNull(id);
        assertTrue(id.startsWith("SO_"));

        testEntityManager.clear();

        SalesDocument loaded =
            testEntityManager.find(SalesDocument.class, id);

        assertNotNull(loaded);
        assertEquals("First order", loaded.getTitle());
    }
}
```

The Spring Boot test example requires matching test dependencies and entity scanning. Spring Boot's `TestEntityManager` is supported in the corresponding stack; it is not part of core JPA/Hibernate.

Key test goals:

1. Generator annotation is recognized during Hibernate bootstrap.
2. INSERT succeeds with the generated ID.
3. The ID exists in the DB.
4. The entity can be reloaded by ID.
5. Actual SQL/column type and length match mapping.

**Do not run tests on STEP 4 article**; this is instructional content for learners to implement.

## 48. Testing INSERT and UPDATE Events

For `GeneratedCorrelationCode`:

```text
T1: INSERT AuditEvent -> correlationCode is generated.
T2: Reload entity.
T3: UPDATE action.
T4: correlationCode must remain unchanged due to INSERT_ONLY.
```

For `GeneratedTouchTime`:

```text
T1: INSERT entity -> touchedAt has a value.
T2: Reload entity in a new Session.
T3: Modify business field, flush UPDATE.
T4: touchedAt is regenerated.
```

Do not assert that the new timestamp is **always strictly greater** than the old one if two updates happen close together under limited clock precision; use a controlled `Clock` or an intentional pause in integration tests. For DB-generated timestamps, verify actual column/dialect precision.

## 49. Testing Uniqueness Across Threads and Nodes

Generating 1,000 distinct IDs locally is helpful yet does not prove full allocator correctness.

Test layers to distinguish:

- **Unit/property tests:** format, type, null handling.
- **In-JVM concurrency tests:** multiple threads invoking the generator.
- **Database integration tests:** PK/unique constraints and transaction rollbacks.
- **Multi-instance tests:** two applications sharing the DB/allocator.
- **Crash/restart tests:** generator does not repeat ID ranges after restart.
- **Rollout tests:** old/new binaries writing concurrently if compatibility is needed.

For random UUIDs, collision probability is tiny yet DB constraints remain mandatory. For self-designed numeric allocators, multi-node and restart tests are mandatory.

## 50. Testing Sequences and Transaction Rollbacks

A sequence scenario:

```text
T1: begin transaction, persist Order#1, obtain sequence value.
T2: roll back transaction.
T3: new transaction persists Order#2.
T4: verify IDs do not collide and INSERT succeeds.
```

Do not assert `id2 == id1` or `id2 == id1 + 1`. Sequences/optimizers may consume numbers without rolling back and create gaps. The right test is **uniqueness + transactional correctness**, not strict continuity.

### Rollback of a Generated Property

If a transaction containing an `AuditEvent` correlation code rolls back, the Java object may still hold the generated code. Yet the DB row does not exist. Never treat a generated string in RAM as a receipt of a successful commit.

## 51. Testing Database-Generated Values

Suppose the DB has a `DEFAULT` or trigger for `createdAt`:

1. Create the proper schema migration.
2. Persist the entity without setting `createdAt`.
3. Flush INSERT.
4. Verify Hibernate received the generated value, or reload in a new Session.
5. Compare results with database data.
6. Test UPDATE trigger if mapping specifies `EventType.UPDATE`.
7. Run against the target DB engine/version; H2 does not represent all `RETURNING`/trigger mechanisms.

If tests show the field is null after INSERT, check annotations, dialect, DDL triggers/defaults, `insertable`/`updatable` flags, and transaction/flush timing.

## 52. Hibernate 5 → Hibernate 6/7: Migration Strategy

An older codebase may contain:

```java
@GenericGenerator(
    name = "old-code",
    strategy = "com.example.LegacyStringIdGenerator"
)
@GeneratedValue(generator = "old-code")
```

Controlled migration path:

1. Identify exact Hibernate 5/6/7 runtime version.
2. Read the existing `IdentifierGenerator` implementation: output, uniqueness, sequence allocation, parameter names.
3. Lock down ID format contracts and DB constraints.
4. Write a custom `@IdGeneratorType` annotation and Generator SPI for the new Hibernate version.
5. Keep **old** IDs readable; do not alter PK data types just because the API changed.
6. Test create/load/update/delete and associations.
7. Test concurrency/multi-instance and rollbacks.
8. Compare INSERT batching/SQL/latency.
9. Deploy with a migration/rollout plan; prevent two strategies from producing colliding IDs during mixed-version writes.
10. Remove deprecated APIs only once testing is complete.

If the old generator still works and needs no changes, you can leave it as-is during the ORM upgrade and separate generator migration into a subsequent release. Never force an ORM upgrade, DB schema change, and ID format change all at once.

## 53. Known API Version Caveats

| Detail | What to Verify |
| --- | --- |
| `@IdGeneratorType` | Available from Hibernate 6.0, custom annotation approach |
| `BeforeExecutionGenerator` | Documented Generator SPI from Hibernate 6.2 |
| `OnExecutionGenerator` | Documented Generator SPI from Hibernate 6.2 |
| `AnnotationBasedGenerator` | Type-safe API for annotation config |
| `@ValueGenerationType` | Hibernate custom value generation; implementation types vary by generation |
| `@GenericGenerator` | Legacy; deprecated since Hibernate 6.5 |
| Legacy `GeneratorType` | Deprecated; avoid in new code |
| `@Generated(event=...)` | Use modern `EventType`, avoid old `GenerationTime` enum |
| `@UuidGenerator` | Hibernate 6+ built-in UUID |
| `GenerationType.UUID` | Requires Jakarta Persistence 3.1/compatible provider |
| `OnExecutionGenerator` method signatures | Check exact 6.x/7.x Javadocs, especially ID retrieval |
| `GeneratorCreationContext` | Bootstrap context, not runtime `Session` |

Do not drop Hibernate 7.x sample code into a Hibernate 5 project and merely change package imports. Real API differences exist across versions.

## 54. Common Errors

### Error 1: Writing a custom UUID generator when built-in suffices

Increases maintenance, testing, and coupling with no business value.

**Fix:** use `@UuidGenerator` or JPA `GenerationType.UUID`.

### Error 2: Putting `@IdGeneratorType` directly on the field

`@IdGeneratorType` is a **meta-annotation** for a new annotation, not placed directly on an entity field.

**Fix:** create `@SalesId` annotated with `@IdGeneratorType(SalesIdGenerator.class)`, then put `@SalesId` on `@Id`.

### Error 3: Missing `@Retention(RUNTIME)`

Hibernate cannot see the custom annotation via runtime metadata as expected.

**Fix:** declare runtime retention.

### Error 4: Using `@ValueGenerationType` on an ID like a normal property

Fails to establish proper identifier semantics.

**Fix:** use `@IdGeneratorType` for IDs, `@ValueGenerationType` for non-ID fields.

### Error 5: Using UPDATE events for an ID

Can corrupt identity maps/foreign keys.

**Fix:** `EventTypeSets.INSERT_ONLY`.

### Error 6: Attaching two generators to one field

Hibernate has no contract for "chaining two generator annotations on one property."

**Fix:** a single generator owner.

### Error 7: Generator holding `long counter++` in an instance

Unsafe for concurrency, restarts, or multiple JVMs.

**Fix:** DB sequence or vetted allocator/UUID.

### Error 8: Using `MAX(id)+1`

Race condition across transactions.

**Fix:** use an atomic allocator and unique constraints.

### Error 9: Skipping primary key constraints because generator "never collides"

Code cannot replace DB integrity constraints.

**Fix:** PK/unique constraints in the database.

### Error 10: Generating IDs from clock plus short random suffix

Prone to collisions across multiple nodes, clock rollbacks, or traffic bursts.

**Fix:** vetted algorithm, multi-node tests, avoid rolling your own.

### Error 11: Committing/closing Connections inside a generator

Breaks Hibernate's transaction.

**Fix:** respect the transaction manager and managed JDBC lifecycle.

### Error 12: Calling HTTP/Kafka inside `generate`

Out-of-transaction side effects, timeouts, and complex idempotency.

**Fix:** domain service/outbox, or pre-allocate before persist through a managed boundary.

### Error 13: Using `@PrePersist` as an official ID SPI

Does not satisfy all of Hibernate's identity management requirements.

**Fix:** use a built-in ID strategy or `@IdGeneratorType`.

### Error 14: Writing an `OnExecutionGenerator` just to get a DB default

Increases coupling to dialects/SQL retrieval.

**Fix:** `@Generated`, `@GeneratedColumn`, `@ColumnDefault` as applicable.

### Error 15: Assuming `@Generated` creates triggers automatically

The annotation tells Hibernate about a DB-generated value; triggers/DDL must exist separately.

**Fix:** schema migrations and integration tests.

### Error 16: Thinking `BeforeExecutionGenerator` always runs right at `persist()`

Generation timing depends on persistence lifecycle/strategy.

**Fix:** rely on the INSERT/UPDATE contract, not incidental log timing.

### Error 17: Thinking a generated ID means the transaction committed

The ID can exist in RAM and then the transaction rolls back.

**Fix:** emit success events after commit or via outbox.

### Error 18: Not distinguishing assigned IDs from generated IDs

Caller assigns an ID while the generator also wants to generate a new one.

**Fix:** one explicit ID policy.

### Error 19: ID format does not match column length

INSERT gets truncated or fails constraint checks.

**Fix:** validate prefix/result lengths and DDL.

### Error 20: Sequence allocation mismatch

Can produce unexpected IDs or fail bootstrap/inserts.

**Fix:** verify increment/optimizer/DDL alignment.

### Error 21: Treating `@Version` like a regular custom timestamp field

Can break optimistic locking.

**Fix:** use built-in version management or an SPI with the right contract.

### Error 22: Forgetting that bulk SQL bypasses entity generators

Native UPDATEs do not run per-entity generation callbacks.

**Fix:** if every writer must update the field, use DB triggers/constraints or appropriate rewrites.

### Error 23: Generator relying on mutable static fields

Races, memory leaks, or cross-tenant state leaks.

**Fix:** immutable configuration and reliable uniqueness sources.

### Error 24: Testing one Session and concluding the generator works

Fails to verify restarts, multi-threading, DB constraints, and transactions.

**Fix:** integration, concurrency, and multi-instance tests.

### Error 25: Upgrading Hibernate and changing ID format simultaneously

Too many contract changes and migration risks.

**Fix:** separate ORM upgrades from data representation changes.

### Error 26: Using IDs to infer access permissions

IDs are not security capabilities by default.

**Fix:** enforce tenant/authorization checks in queries/services.

### Error 27: Generator always returning a fallback default on error

Can emit duplicates or corrupt data.

**Fix:** fail fast and roll back; retry at an appropriate boundary.

### Error 28: Not measuring impact on INSERT batching

Generators requiring a DB round trip per entity can degrade throughput.

**Fix:** benchmark performance and consider sequence optimizers.

## 55. Practice Exercise 1 — Choosing Built-In vs. Custom

Given requirements:

1. Auto-incrementing `BIGINT` ID.
2. UUID ID.
3. `CreatedAt`.
4. `LastModifiedAt`.
5. Prefixed reference code.
6. Legal invoice number per branch.

Choose among:

- `IDENTITY` / `SEQUENCE` / `UUID`.
- `Creation`/`UpdateTimestamp`.
- Custom non-ID generator.
- Business numbering service.

Explain why **not every requirement needs SPI**.

## 56. Practice Exercise 2 — Writing `@SalesId`

Create a custom annotation with a prefix, linking `@IdGeneratorType` and `SalesIdGenerator`.

Requirements:

- `RetentionPolicy.RUNTIME`.
- Field/getter target.
- `EventTypeSets.INSERT_ONLY`.
- Result type is `String`.
- No mutable counter.
- Database PK constraint.

Verify the annotation appears on Hibernate metadata via an integration test.

## 57. Practice Exercise 3 — Comparing Constructor vs. `AnnotationBasedGenerator`

Write two variants of a generator taking the same `prefix`:

- Constructor `(SalesId, Member, GeneratorCreationContext)`.
- `implements AnnotationBasedGenerator<SalesId>` with `initialize(...)`.

Compare config validation, how the annotation is received, and where immutable state is held.

## 58. Practice Exercise 4 — Generating Correlation Codes on INSERT

Use `@ValueGenerationType` to create `GeneratedCorrelationCode` for `AuditEvent.correlationCode`, not an ID.

Execute INSERT and UPDATE and verify:

- Code is generated on INSERT.
- Code remains unchanged on UPDATE.
- Database identity ID still works properly.
- Unique constraint guards against collisions.

## 59. Practice Exercise 5 — UPDATE Timestamp Generator

Create `@GeneratedTouchTime` using `INSERT_AND_UPDATE`, placed on field `Instant touchedAt`.

Update a business field and flush. Compare with `@UpdateTimestamp` and `@CurrentTimestamp` to decide if custom code is genuinely needed.

## 60. Practice Exercise 6 — Database Default

Create a `created_at DEFAULT CURRENT_TIMESTAMP` column via schema migration. Use `@Generated(event=INSERT)` to read the value after INSERT.

Compare:

- DB default.
- JVM timestamp.
- Custom `BeforeExecutionGenerator`.
- Custom `OnExecutionGenerator`.

Evaluate cost and accuracy.

## 61. Practice Exercise 7 — Counter Race Condition

Write a broken generator using:

```java
private long nextId = 0;

long next() {
    return ++nextId;
}
```

Run across multiple threads and multiple processes/restarts and demonstrate why this source cannot guarantee system-wide uniqueness.

Fix it with a database sequence or vetted distributed ID algorithm.

## 62. Practice Exercise 8 — Sequence Rollback

Create two transactions: the first obtains an ID and rolls back; the second persists successfully.

Do not require contiguous IDs. Verify uniqueness, commit/rollback, and primary key constraints.

## 63. Practice Exercise 9 — Multi-Tenancy

Suppose two tenants using separate schemas both have numeric `ID=1`.

Pick between:

- Schema-unique PK + tenant context in external interfaces.
- Global ID strategy.
- Explicitly mapped composite identifier.

Explain why client-supplied tenant IDs cannot be trusted for ID generation.

## 64. Practice Exercise 10 — Legacy Generator Migration

Given Hibernate 5 `@GenericGenerator` code:

1. Identify actual semantics.
2. Write the `@IdGeneratorType` version for Hibernate 6.6.
3. Keep the ID column type unchanged.
4. Verify legacy data still loads.
5. Test rolling deployments when old/new writers coexist.

## 65. Practice Exercise 11 — Side Effects and Idempotency

Describe a `generate(...)` callback calling a remote allocator and then publishing to Kafka.

Point out failure modes if the transaction rolls back after publishing. Redesign using an application boundary and transactional outbox.

## 66. Practice Exercise 12 — Verifying Field Length

An annotation allows prefixes of 2 to 8 letters plus underscore; the random part is 32 hex digits.

Calculate max ID length, and check it against the database column, unique index, FK columns, and API validation.

## 67. Practice Exercise 13 — Event Types

Given three fields:

- `id`.
- `createdAt`.
- `updatedAt`.

Choose the event set:

- `INSERT_ONLY`.
- `INSERT_AND_UPDATE`.

Explain why `@Id` never uses an UPDATE event.

## 68. Practice Exercise 14 — Bulk Update Outside ORM

Run native SQL modifying an entity and check whether `touchedAt` updates via the Java generator.

If every UPDATE must update `touchedAt`, design an appropriate database trigger/default and `@Generated` mapping.

## 69. Practice Exercise 15 — Monitoring and Performance

Across 100,000 inserts:

- Measure identity vs. sequence with allocation vs. custom UUID.
- Record JDBC round trips, SQL batch size, transaction latency.
- Observe DB locks, memory, and index locality.
- Evaluate uniqueness under concurrency and restarts.

Do not extrapolate from a single-threaded local benchmark to all of production; changes require representative workloads.

## 70. Self-Check Questions

**1. What is the Generator SPI used for?**

To let Hibernate integrate a value generation strategy for a mapped attribute into the INSERT/UPDATE lifecycle under a published contract.

**2. How do custom ID generators differ from custom value generators?**

ID generators create primary keys and must have INSERT-only semantics and uniqueness. Value generators populate other properties on INSERT, UPDATE, or both.

**3. What are the two major Generator SPI branches?**

`BeforeExecutionGenerator` and `OnExecutionGenerator`.

**4. Where does `BeforeExecutionGenerator` generate values?**

In Java before Hibernate executes the corresponding SQL, with the value included in SQL per mapping.

**5. Where does `OnExecutionGenerator` generate values?**

The value is created by the database as part of INSERT/UPDATE, and Hibernate coordinates retrieving the state back.

**6. Where is `@IdGeneratorType` placed?**

On the custom annotation definition, and that annotation is then placed on the `@Id` field/getter.

**7. When is `@ValueGenerationType` used?**

To attach a generator to a non-ID attribute (or value-generation use cases supported by the SPI).

**8. What retention does a custom annotation need?**

`RetentionPolicy.RUNTIME`.

**9. What does `getEventTypes()` of an ID generator normally return?**

`EventTypeSets.INSERT_ONLY`.

**10. What is `EventTypeSets.INSERT_AND_UPDATE` normally used for?**

Fields that must regenerate when Hibernate issues SQL UPDATE, such as update timestamps.

**11. Why not use an instance counter for IDs?**

Not thread-safe, multi-process-safe, or restart-safe, and prone to duplicates.

**12. Does `AtomicLong` fix multi-node uniqueness?**

No. It only synchronizes within a single JVM.

**13. Why are PK/unique constraints needed even if UUID collisions are extremely rare?**

The database is the final layer protecting uniqueness and integrity.

**14. When should `@SequenceGenerator` be used?**

When numeric IDs are needed and the DB supports sequences; usually better than writing a custom JDBC allocator.

**15. Do sequences guarantee contiguous numbers after rollbacks?**

No. Gaps can occur.

**16. How does `@UuidGenerator` differ from a custom generator calling UUID?**

`@UuidGenerator` is a built-in Hibernate API, reducing code you must maintain and test yourself.

**17. Does `@Generated` create triggers automatically?**

No. It declares that the database generates the value and helps Hibernate sync state; DDL/triggers must exist separately.

**18. Why is writing a custom `OnExecutionGenerator` harder?**

It must coordinate SQL expressions/column inclusion and retrieval across dialects, drivers, and identifier semantics.

**19. Is `@GenericGenerator` still usable?**

Yes in many projects/versions, yet it is a legacy API; deprecated since Hibernate 6.5 and not preferred for new code.

**20. Does Hibernate 5 share the 6.2 Generator SPI?**

No. Legacy code used different extension points and signatures; verified migration is needed.

**21. Does `@PrePersist` replace `IdentifierGenerator` SPI?**

No. It is an entity lifecycle callback without the same identity generation contract.

**22. May a generator call `commit`?**

Never hijack transactions from Hibernate or the transaction manager.

**23. Should remote HTTP calls happen inside `generate`?**

Usually no; it increases latency, failure modes, and out-of-transaction side effects.

**24. Does a generated ID prove the row committed?**

No. The transaction can roll back.

**25. When should a value generator be used instead of a domain method?**

When generation is genuinely tied to ORM INSERT/UPDATE, mechanical, and widely reusable.

**26. Should a generator hold mutable per-entity state?**

No. Keep configuration immutable and avoid shared mutable state.

**27. Is `@Version` just like a custom code field?**

No. Version follows the optimistic locking protocol and should not be modified arbitrarily.

**28. Do bulk JPQL/native UPDATEs invoke value generators per entity?**

Do not assume so. Bulk DML can bypass the entity lifecycle.

**29. Why test generated columns against a real DB?**

Because triggers/defaults/`RETURNING`/JDBC generated keys differ across dialects.

**30. At which layers must a good custom generator be tested?**

Unit format/config, ORM integration, transaction rollback, concurrency/multi-instance, DB constraints, and performance.

**31. Why should `@SalesId` only be placed on the field/getter matching JPA access type?**

So Hibernate metadata recognizes the right generator for the mapped attribute.

**32. Can `@UuidGenerator` and `@SalesId` both be put on the same ID?**

No; those are two competing strategies on a single property.

**33. What should be done if contiguous invoice numbers per year/branch are required?**

Design a dedicated business number allocator and transaction/audit flow, not just a custom PK generator.

**34. Why distinguish Hibernate versions when reading examples?**

Interface names, annotations, methods, and deprecations changed from 5.x to 6.x/7.x.

**35. What is the core rule for deciding on custom SPI?**

If built-ins suffice, use built-ins. If business genuinely requires extension, pick the published SPI, keep the generator small, define its contract, and test the entire persistence lifecycle.

## 71. Practical Implementation Checklist

Before merging a custom generator:

1. [ ] Identified the exact runtime Hibernate core version and read its Javadocs.
2. [ ] Evaluated `@GeneratedValue`, sequence, identity, UUID, and timestamp built-ins.
3. [ ] Determined whether the field is ID or non-ID.
4. [ ] Determined the INSERT/UPDATE event set.
5. [ ] Used a type-safe custom annotation if new code targets SPI 6.2+.
6. [ ] Annotation has runtime retention and target matching access type.
7. [ ] Generator receives config via supported constructor/`AnnotationBasedGenerator`.
8. [ ] Holds no `Session`, `Connection`, entity, or mutable counters in fields.
9. [ ] Never commits/rolls back/closes managed `Connection`s.
10. [ ] Return value matches Java type, JDBC mapping, and column length.
11. [ ] DB has PK/unique constraints at the right scope.
12. [ ] Checked restart/multi-node/tenant boundaries.
13. [ ] No network calls/published side effects inside generation callbacks.
14. [ ] Exception/rollback/retry policy defined at transaction boundary.
15. [ ] Does not overlap another generator annotation.
16. [ ] Does not alter ID after persistence.
17. [ ] Tested INSERT and UPDATE matching the event set.
18. [ ] Tested DB-generated defaults/triggers if using `OnExecution`.
19. [ ] Tested rollbacks/sequence gaps/concurrent persistence.
20. [ ] Migration plan exists if changing ID strategy/schema type.
21. [ ] Benchmarked SQL batching/latency if generator runs in heavy workloads.
22. [ ] Documented ID/code contract and future Hibernate upgrade plan.

## 72. Summary

- Hibernate supports **custom value/identifier generation** via the Generator SPI, avoiding reflection or undocumented internal hooks.
- **`BeforeExecutionGenerator`** creates values before SQL; **`OnExecutionGenerator`** represents database-generated values created when SQL runs.
- **`@IdGeneratorType`** defines custom ID annotations; **`@ValueGenerationType`** defines custom value annotations.
- **`EventTypeSets.INSERT_ONLY`** is the right event set for identifiers; update timestamps can use `INSERT_AND_UPDATE`.
- **Use built-ins first:** `@GeneratedValue`, `@SequenceGenerator`, `@UuidGenerator`, `@CreationTimestamp`, `@UpdateTimestamp`, `@Generated`, `@GeneratedColumn`.
- **`@GenericGenerator`** and legacy `IdentifierGenerator` remain for compatibility, yet new code on Hibernate 6.5+ should prefer type-safe annotation-based generation.
- **Never use local counters or `SELECT MAX(id)+1`** to allocate IDs across multiple transactions/nodes.
- **Never create transactions, commit, roll back, close Connections, or emit side effects from a generator.**
- **A generated ID does not mean the transaction committed.** Separate outbox/idempotency and business numbering from ID allocation.
- **Database constraints protect uniqueness**, while concurrency, crash/restart, and multi-tenant tests protect the architecture.
- **If the database generates values via defaults/triggers**, prefer built-in mapping annotations before implementing a custom `OnExecutionGenerator`.
- **Upgrading Hibernate requires checking SPI per version** and verifying legacy schemas/IDs without changing PK format and ORM simultaneously.

A good custom generator is a **small, event-explicit, clearly owned extension**: it receives typed configuration, creates the required value, hands it back to Hibernate, never hijacks transactions, and performs no business work outside generation. Keeping that boundary lets an application extend ID or value generation while leveraging Hibernate-managed consistency and persistence.

---

## Official References by Version

1. [Hibernate ORM 6.6 — Generator SPI](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/generator/Generator.html): base interface, event sets, before/on-execution generation.
2. [Hibernate ORM 6.6 — BeforeExecutionGenerator](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/generator/BeforeExecutionGenerator.html): `generate(...)` method and pre-SQL generation.
3. [Hibernate ORM 6.6 — OnExecutionGenerator](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/generator/OnExecutionGenerator.html): column expression handling and DB-generated values.
4. [Hibernate ORM 6.6 — @IdGeneratorType](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/IdGeneratorType.html): meta-annotation for ID generators.
5. [Hibernate ORM 6.6 — @ValueGenerationType](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/ValueGenerationType.html): meta-annotation for custom value generators.
6. [Hibernate ORM 6.6 — AnnotationBasedGenerator](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/generator/AnnotationBasedGenerator.html): initialization from custom annotations.
7. [Hibernate ORM 6.6 — @Generated](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/Generated.html): DB-generated values retrieved by Hibernate.
8. [Hibernate ORM 6.6 — @GenericGenerator](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/GenericGenerator.html): legacy API and deprecation.
9. [Hibernate ORM 7.x — Generator package](https://docs.hibernate.org/stable/core/javadocs/org/hibernate/generator/package-summary.html): tracking SPI evolution in newer releases.

When using any example documentation, verify both the **minor version** of Hibernate and the Jakarta Persistence version in your project; version differences can affect constructor signatures, annotations, bootstrapping, and how Hibernate generates or retrieves values.
