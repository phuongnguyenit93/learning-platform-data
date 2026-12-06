# Allowed Version Types by Specification Version in JPA

In JPA, the `@Version` annotation marks an attribute used for **optimistic locking control**. When multiple transactions concurrently read and update an entity, the persistence provider uses the version value to detect that the data held by a transaction is stale, rather than silently overwriting another transaction's changes.

A seemingly simple yet crucial question when upgrading applications is:

> **Which Java types are permitted for a `@Version` attribute, and how does that list change across JPA 2.x, Jakarta Persistence 3.1, and Jakarta Persistence 3.2?**

The answer **depends on the specification version**, not merely on the Java version or whether Hibernate happens to map a given data type.

## 1. Quick answer: official comparison table

| Java type used for `@Version` | JPA 2.2 and older JPA generations | Jakarta Persistence 3.0–3.1 | Jakarta Persistence 3.2 |
|---|:---:|:---:|:---:|
| `int` | Yes | Yes | Yes |
| `java.lang.Integer` | Yes | Yes | Yes |
| `short` | Yes | Yes | Yes |
| `java.lang.Short` | Yes | Yes | Yes |
| `long` | Yes | Yes | Yes |
| `java.lang.Long` | Yes | Yes | Yes |
| `java.sql.Timestamp` | Yes | Yes | Yes, although replacing `java.sql` APIs is recommended in new code |
| **`java.time.Instant`** | **Not guaranteed by spec** | **Not guaranteed by spec** | **Yes — added in 3.2** |
| **`java.time.LocalDateTime`** | **Not guaranteed by spec** | **Not guaranteed by spec** | **Yes — added in 3.2** |
| `byte`/`Byte`, `BigInteger`, `BigDecimal` | No | No | No |
| `java.util.Date`, `Calendar`, `LocalDate` | No | No | No |
| `OffsetDateTime`, `ZonedDateTime` | No | No | No |
| `String`, `UUID`, `enum` | No | No | No |

**“No” here means _not included in the portable version types guaranteed by the specification_**, not a claim that every JPA provider rejects that type. A provider may support extra types via extensions; an application relying on extensions is no longer portable across providers or versions.

The Jakarta Persistence 3.2 specification, section **2.5 Entity Versions**, lists exactly nine types: the six integer types above, `java.sql.Timestamp`, `java.time.LocalDateTime`, and `java.time.Instant`. The two `java.time` types are a major addition in 3.2.

**Official normative sources:**

- [Java Persistence 2.2 — Javadoc of `javax.persistence.Version`](https://jakarta.ee/specifications/persistence/2.2/apidocs/javax/persistence/version)
- [Jakarta Persistence 3.1 — Javadoc of `jakarta.persistence.Version`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/version)
- [Jakarta Persistence 3.2 — Specification, Entity Versions section](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html)
- [Jakarta Persistence 3.2 — Javadoc of `jakarta.persistence.Version`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/Version.html)
- [Jakarta Persistence 3.2 release information](https://jakarta.ee/specifications/persistence/3.2/)

This document uses **released specification versions** as its baseline. *Nightly*, milestone, or draft documents of subsequent versions may change and should not substitute for the official specification contract declared by a project.

---

## 2. Why does JPA need `@Version`?

Suppose two transactions read the same purchase order:

```text
Database:
    PurchaseOrder#100
    status = NEW
    version = 7

Transaction A reads Order#100, version=7
Transaction B reads Order#100, version=7

A changes status=PAID, writes successfully:
    database version = 8

B changes status=CANCELLED, tries to write with version=7
    -> stale version detected
    -> optimistic lock conflict
```

Without concurrency control, B's statement could overwrite A's change unnoticed; that phenomenon is commonly called a **lost update**.

Entity with a numeric version:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(nullable = false)
    private String status;

    @Version
    @Column(nullable = false)
    private Long version;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getStatus() { return status; }
    public Long getVersion() { return version; }

    public void markPaid() {
        this.status = "PAID";
    }
}
```

When a managed entity changes, the provider checks the read version and updates the version under the optimistic locking contract.

**Illustrative** SQL, not mandatory SQL for every provider:

```sql
UPDATE purchase_orders
SET status = 'PAID',
    version = 8
WHERE id = 100
  AND version = 7;
```

If `version = 7` no longer holds, the UPDATE may affect 0 rows. The provider uses that information to signal **`OptimisticLockException`**, rather than treating it as a successful update.

### Version is not an ID

- `@Id` identifies **which entity**.
- `@Version` identifies **which revision** of the entity was read.
- Two different records can share `version=7`.
- Versions do not have to be globally unique across a table.
- Version is not a system-wide event sequence number.

A version value suitable for optimistic locking is not necessarily suitable as an ID, creation date, or business code.

## 3. Four layers to distinguish when saying “a type is supported”

When you see a `@Version Instant` example run, distinguish four layers of support:

| Layer | Question |
|---|---|
| **Java** | Does the JDK have that class? For example, `Instant` has existed since Java 8 |
| **JPA/Jakarta Persistence specification** | Does the spec version the project targets **officially allow** that type for `@Version`? |
| **Persistence provider** | Does the running Hibernate/EclipseLink version provide mapping, generation, and comparison for that type? |
| **Database/JDBC** | Do the SQL column, timestamp precision, driver, and dialect store/compare the version accurately? |

These are four separate conditions.

For example:

- Java 17 knows `Instant`.
- Jakarta Persistence 3.1 **does not yet** include `Instant` in the portable version type list.
- A Hibernate release may support `Instant` via an extension.
- The database still requires an appropriate column type and precision.

A portable guide must never infer: **“Java 17 supports `Instant` ⇒ JPA 3.1 permits `@Version Instant`.”**

## 4. Evolution of the version type list

### 4.1. Older Java Persistence API generations

JPA generations using the `javax.persistence` namespace. In JPA 2.2, the permitted list in the `@Version` Javadoc is:

```text
int, Integer,
short, Short,
long, Long,
java.sql.Timestamp
```

JPA 2.2 already supported several `java.time` types for **basic attributes** and queries, yet that **did not automatically expand the permitted type list for `@Version`**.

Portable example under JPA 2.2:

```java
import javax.persistence.*;

@Entity
public class Document {

    @Id
    private Long id;

    @Version
    private Long version;
}
```

Or:

```java
@Version
private java.sql.Timestamp version;
```

### 4.2. Jakarta Persistence 3.0 and 3.1

Starting with Jakarta Persistence 3.0, the API namespace changed to `jakarta.persistence`. This was a major shift when migrating from Java EE to Jakarta EE.

An equivalent entity:

```java
import jakarta.persistence.*;

@Entity
public class Document {

    @Id
    private Long id;

    @Version
    private Long version;
}
```

In Jakarta Persistence **3.1**, the version type list remained:

```text
int, Integer,
short, Short,
long, Long,
java.sql.Timestamp
```

**Changing the import from `javax.persistence.Version` to `jakarta.persistence.Version` does not automatically change the permitted version types.**

### 4.3. Jakarta Persistence 3.2

Jakarta Persistence **3.2** officially added:

```text
java.time.Instant
java.time.LocalDateTime
```

Permitted list starting in 3.2:

```text
int, Integer, short, Short, long, Long,
java.sql.Timestamp,
java.time.Instant,
java.time.LocalDateTime
```

This is the key distinction this lesson highlights.

**Note:** Jakarta Persistence 3.2 did not remove `java.sql.Timestamp` from the `@Version` list. However, the 3.2 platform recommends using `java.time` in new code and marks certain legacy JDBC temporal API usages as discouraged/deprecated within the corresponding API scope.

## 5. Compatibility table by library stack

| Project scenario | Is `@Version Long` standard? | Is `@Version Instant` standard? |
|---|:---:|:---:|
| JPA 2.2 / `javax.persistence` | Yes | No |
| Jakarta Persistence 3.0 | Yes | No |
| Jakarta Persistence 3.1 | Yes | No |
| Jakarta Persistence 3.2 | Yes | Yes |
| Older provider with proprietary `Instant` support | Possible | **May run**, but non-portable on older target specs |
| Newer Hibernate used only through older spec API | Possible | Depends on extension; do not assume 3.2 spec compliance |

**How to check your project:** inspect the Jakarta/Javax Persistence API dependency, provider version, framework integration, and deployment environment. Never deduce from the JDK version alone.

For example, a Java 21 application may still be running on Jakarta Persistence 3.1. That does not automatically turn 3.1's version type list into 3.2's list.

---

## 6. Two type groups: integer counters and timestamps

The standard types fall into two groups.

**Integer group:**

```text
short / Short
int / Integer
long / Long
```

They represent a **revision number**. Providers typically advance the value via a numeric increment across updates.

**Temporal group:**

```text
java.sql.Timestamp              // older specs and 3.2
java.time.LocalDateTime          // newly standardized in 3.2
java.time.Instant                // newly standardized in 3.2
```

They represent a **revision timestamp**. The version reflects a point in time or temporal value used by the provider to distinguish writes.

Both serve optimistic locking; they are not two independent transaction mechanisms.

### Practical comparison

| Criterion | Numeric version | Timestamp version |
|---|---|---|
| Primary meaning | Revision number | Temporal value of the revision |
| Simplicity of comparison | Very direct | Depends on precision and mapping |
| Timezone dependency | None | Can arise with temporal types/mappings |
| Precision risk | None at time level; overflow still exists | Must check resolution, JDBC, DB |
| Clarity for ETag/API | Usually very clear | Requires consistent serialization |
| Long-standing portability | High | Legacy `Timestamp` portable; Java Time requires 3.2 |
| Default choice for new code | Usually `Long` | Use when there is a clear reason |

For a system where version does not need temporal meaning, **`Long` is the simple, durable, and portable choice**.

## 7. `long` and `Long`: the common choice

Example:

```java
@Version
@Column(name = "version", nullable = false)
private Long version;
```

Or:

```java
@Version
private long version;
```

Both have been in the standard list from early JPA generations through Jakarta Persistence 3.2.

**Why is `Long` popular?**

- Wide value range.
- No timestamp precision loss.
- Clear integer equality comparison.
- Easily mapped to SQL `BIGINT` across many databases.
- Independent of timezones or clock skew.
- Well suited to multi-node applications and varied deployment environments.

You do not pick `Long` because “all DBs implement `BIGINT` identically”—exact SQL types still depend on dialect—but because it is one of the types guaranteed by the JPA specification.

### How do primitive and wrapper differ?

`long` cannot be NULL. `Long` can be NULL in Java before the provider initializes the version or while transient.

Do not arbitrarily rely on NULL/0 version values to decide whether an entity is new or detached across all providers. Some providers use a `null` version as an unsaved-object indicator; that detail is no substitute for the JPA entity lifecycle/identity contract.

**Let the provider manage the version.** Do not manually set `version = 1L` on a managed entity just to “mark it as edited.”

## 8. `int` / `Integer` is also valid

```java
@Entity
public class InventoryItem {

    @Id
    private Long id;

    @Version
    @Column(name = "version")
    private Integer version;

    protected InventoryItem() {}
}
```

`int`/`Integer` is sufficient for many applications.

However, if a row is updated very frequently or lives very long, consider **overflow**. Java's `int` is a signed 32-bit integer with a positive limit of 2,147,483,647.

An application using `int` may run for years without issue; that does not change the design requirement to check type bounds.

Without legacy constraints, `Long` usually avoids an unnecessary risk.

## 9. `short` / `Short` is standard but rarely chosen

```java
@Version
private Short version;
```

Completely permitted under JPA 2.2, Jakarta 3.1, and 3.2.

However, `short` is signed 16-bit:

```text
-32768 ... 32767
```

If the version increments across many writes, the small range brings **numeric overflow** risk much sooner.

Choose `Short` only for an explicit schema/legacy compatibility reason paired with an appropriate rollover policy. Do not pick it just to save a couple of bytes in Java objects; database and persistence context overhead matter far more.

## 10. Which integer to choose for a new system?

A simple rule of thumb:

- **Default:** `Long`.
- **Legacy schema already using INTEGER:** `Integer` can fit.
- **Legacy schema already using SMALLINT:** `Short` is standard, though update bounds must be assessed.
- **Requirement for a temporal version:** consider `Instant`/`LocalDateTime` if the target spec is ≥ 3.2 and provider/DB are compatible.

Do not try to “optimize” from `Long` down to `Short` when version exists for concurrency correctness rather than being an object-size bottleneck.

### When using `@Column`

```java
@Version
@Column(name = "revision", nullable = false)
private Long version;
```

`@Column` describes column naming and schema constraints; `@Version` is what requests optimistic locking. Declaring `@Column(name="revision")` alone without `@Version` **will not automatically enable** optimistic locking.

---

## 11. `java.sql.Timestamp`: the traditional temporal version type

JPA 2.x and Jakarta 3.1 allow:

```java
import jakarta.persistence.*;
import java.sql.Timestamp;

@Entity
public class LegacyDocument {

    @Id
    private Long id;

    @Version
    @Column(name = "version_time")
    private Timestamp versionTime;

    protected LegacyDocument() {}
}
```

In JPA 2.2, replace `jakarta.persistence.*` with `javax.persistence.*`.

`Timestamp` is a legacy JDBC temporal type predating the `java.time` API. It remains a **valid standard version type** in Jakarta Persistence 3.2.

### Distinguish from `java.util.Date`

`java.sql.Timestamp` extends `java.util.Date`, yet they are **two distinct Java types**.

- `@Version java.sql.Timestamp`: included in the standard list.
- `@Version java.util.Date`: **not** included in the standard list, even though `Date` can be a basic persistent attribute.

Do not deduce from inheritance that `java.util.Date` is also a portable version type.

## 12. Why was Instant added in Jakarta Persistence 3.2?

`java.time.Instant` represents an instantaneous point on the UTC timeline (*timeline instant*). It is an immutable type in the Java Time API.

Valid example under Jakarta Persistence 3.2:

```java
import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "documents")
public class Document {

    @Id
    private Long id;

    private String title;

    @Version
    @Column(name = "revision_instant")
    private Instant revisionInstant;

    protected Document() {}

    public Instant getRevisionInstant() {
        return revisionInstant;
    }
}
```

The JPA provider manages the version value and performs the corresponding optimistic locking checks.

**Prerequisites:**

1. The project targets **Jakarta Persistence 3.2** (or a later spec with the same rule) if portability is required.
2. The provider implements the spec version supporting this version type.
3. Database/JDBC mapping for `Instant` works accurately with timestamp storage.
4. Generation/precision modes are verified against the target database.

**`Instant` existing since Java 8 does not mean it was standardized for `@Version` since JPA 2.2.** The specification milestone is 3.2.

## 13. LocalDateTime: also newly standardized in 3.2

Example:

```java
import jakarta.persistence.*;
import java.time.LocalDateTime;

@Entity
public class Article {

    @Id
    private Long id;

    private String headline;

    @Version
    @Column(name = "revision_time")
    private LocalDateTime revisionTime;

    protected Article() {}

    public LocalDateTime getRevisionTime() {
        return revisionTime;
    }
}
```

`LocalDateTime` represents a date-time **without a timezone or offset**. Therefore:

- It can align with a `TIMESTAMP` column without timezone storage.
- It does not self-identify as “UTC” or local time.
- When multiple nodes/database sessions have different timezones, a unified policy is required.
- Mapping/version generation depends on how the provider handles time.

**Both `Instant` and `LocalDateTime` are allowed in 3.2**, yet that does not make them the same kind of temporal value.

## 14. Comparing Instant and LocalDateTime

| Aspect | `Instant` | `LocalDateTime` |
|---|---|---|
| Time model | An absolute point on the UTC timeline | A date and time pair carrying no timezone |
| Offset/timezone inside object? | Does not store display timezone, yet has absolute UTC meaning | None |
| Conversion to display timezones | Natural via `ZoneId` | Requires knowing the source timezone to interpret |
| SQL timestamp compatibility | Depends on provider/DB mapping | Depends on provider/DB mapping |
| Usable as `@Version` under JPA 3.1? | Not portable | Not portable |
| Usable as `@Version` under Jakarta 3.2? | Yes | Yes |

For distributed systems needing an absolute instant, `Instant` is usually clearer. For legacy schemas storing local timestamps under a consistent convention, `LocalDateTime` may fit.

Even so, **integer version types remain the simplest choice for optimistic locking**, since temporal precision/comparisons also depend on storage and generation.

## 15. How does timestamp precision affect correctness?

Suppose the database only stores timestamps to whole-second precision:

```text
10:20:30.000
```

If the same row is updated twice within the same second, a naive generation strategy can produce identical timestamps, weakening revision distinction.

The specification requires the persistence provider to perform optimistic version checking with proper semantics, yet implementers still need to verify that **the provider, JDBC driver, SQL column, and temporal precision** cooperate properly in the real environment.

Example:

```sql
-- PostgreSQL, illustrative syntax:
ALTER TABLE documents
ADD COLUMN revision_time TIMESTAMP(6);
```

`TIMESTAMP(6)` represents fractional seconds with an expected six-digit precision in some DBMSs; **it is not portable DDL across all databases**.

### Things to check

- How many fractional-second digits does JDBC send/receive?
- What precision does the database column store?
- Does the provider generate the timestamp in the JVM or database?
- Do session timezones alter values on round-trip?
- Do SQL parameter comparisons retain the same precision after binding?
- Do two rapid updates generate distinguishable revisions as optimistic locking requires?
- Are DB-generated values synchronized back into the entity in context?

Do not construct timestamp versions manually via `LocalDateTime.now()` inside business methods; let the provider manage them. If the system requires absolute precision and straightforward verification, consider a `Long` version.

## 16. `@Column(secondPrecision)` in Jakarta Persistence 3.2

Jakarta Persistence 3.2 adds the `secondPrecision` attribute on `@Column` to declare the number of fractional-second digits for temporal columns during schema generation.

Example for a 3.2 project:

```java
@Version
@Column(
    name = "revision_instant",
    secondPrecision = 6
)
private Instant revisionInstant;
```

Notes:

- `secondPrecision` exists only from **Jakarta Persistence 3.2**; copying it into a 3.1 project will fail to compile.
- It does not alter the permitted Java type list of `@Version`.
- Actual DDL and runtime precision still depend on database/JDBC/dialect.
- It does not guarantee that timestamp generation from every source automatically attains the desired precision.
- If schemas are managed by Flyway/Liquibase, migrations must align rather than relying solely on annotations.

Do not use `@Column(precision=6)` to express fractional-second precision: `precision` on `@Column` denotes precision for `DECIMAL`/`NUMERIC` types, whereas `secondPrecision` was added for temporal precision.

## 17. Was `java.sql.Timestamp` removed in 3.2?

**No.**

This is an important misconception because Jakarta Persistence 3.2 documentation recommends `java.time` temporal APIs for new code and deprecates/discourages several older temporal APIs.

Yet 3.2's `@Version` type list explicitly retains:

```text
java.sql.Timestamp
java.time.Instant
java.time.LocalDateTime
```

Distinguish between:

- **Allowed by the spec**: a type included in the valid version list.
- **Recommended for new code**: a design and API lifecycle preference.
- **Deprecated in some API**: a warning against legacy API usage, not always a ban on the type.
- **Removed from the spec**: a breaking compatibility change, which did not happen to `Timestamp` in 3.2's `@Version` list.

A legacy application using `@Version Timestamp` remains compliant with the 3.2 spec; you do not need to switch to `Instant` just to “fix a spec error.”

---

## 18. Types commonly mistaken for valid

Although many types below are **basic persistent attributes** in JPA, they are **not in Jakarta Persistence 3.2's version type whitelist**.

| Type | Can map as basic attribute? | Portable version? | Notes |
|---|---|:---:|---|
| `byte` / `Byte` | Yes | No | Integer type, but not among the six listed |
| `BigInteger` | Yes | No | Wider than `Long`, yet not listed |
| `BigDecimal` | Yes | No | Not a standard numeric version type |
| `String` | Yes | No | No spec-guaranteed version semantics |
| `UUID` | Yes, per basic type support | No | Unique ID does not equate to version |
| `boolean` / `Boolean` | Yes | No | Cannot represent a useful incrementing revision |
| `double` / `Double` | Yes | No | Floating-point is unsuitable for revision comparison |
| `java.util.Date` | Yes | No | Distinct from `java.sql.Timestamp` |
| `java.util.Calendar` | Yes | No | Not in the whitelist |
| `java.sql.Date` / `Time` | Yes | No | Only `Timestamp` in `java.sql` is permitted |
| `LocalDate` | Yes | No | Lacks time-of-day; not in the list |
| `LocalTime` | Yes | No | Not in the list |
| `OffsetDateTime` | Yes | No | Some providers support it as an extension |
| `ZonedDateTime` | Possible depending on version/provider | No | Some providers support it as an extension |
| `enum` | Yes | No | Enum is not a standard revision counter |

**Rule:** “JPA knows how to store that type in the database” **does not imply** “JPA permits using it as `@Version`.”

## 19. Why is `BigInteger` not portable for `@Version`?

`BigInteger` represents arbitrary-precision integers and is a useful Java type. However:

```java
@Version
private BigInteger version;
```

is not in the portable version list, even though `BigInteger` can be stored as a basic field.

The specification enumerates **specific types**, rather than saying “any subclass of `Number`” or “any integer type.” Do not extrapolate the list by type-hierarchy reasoning.

If a requirement demands a version larger than `Long`, evaluate:

- Is it truly a per-row version or a global sequence?
- How does the DB support that numeric type?
- Does the provider offer an extension for it?
- If using an extension, is vendor lock-in acceptable?
- Can `Long` work with clear rollover or partitioning design?

Prefer spec-supported types before turning to proprietary solutions.

## 20. Why not use String or UUID?

Generating a fresh UUID per update might conceptually act as an application “revision token,” yet:

```java
@Version
private UUID revisionId;
```

**is not a portable `@Version` type** in Jakarta Persistence 3.2.

Similarly:

```java
@Version
private String etag;
```

is not in the whitelist.

If you want an ETag for an HTTP API, derive the ETag from `Long version` or another application token while keeping `@Version Long` for JPA.

Example:

```text
Database:
  id = 100
  version = 7

HTTP:
  ETag: "order-100-v7"
```

ETag is an API protocol; JPA version is a persistence-layer concurrency mechanism. They can be linked without **having to share the same Java type**.

## 21. `AttributeConverter` does not automatically make any type a portable version

Suppose you have a value object:

```java
public record RevisionNumber(long value) {}
```

Converter:

```java
@Converter
public class RevisionConverter
        implements AttributeConverter<RevisionNumber, Long> {

    @Override
    public Long convertToDatabaseColumn(RevisionNumber value) {
        return value == null ? null : value.value();
    }

    @Override
    public RevisionNumber convertToEntityAttribute(Long value) {
        return value == null ? null : new RevisionNumber(value);
    }
}
```

A developer might try:

```java
@Version
@Convert(converter = RevisionConverter.class)
private RevisionNumber version;
```

Yet **a converter does not place `RevisionNumber` into the version-type whitelist**. Whether version conversion is supported and how the provider increments/compares it are separate concerns.

For portability, use:

```java
@Version
private Long version;
```

and if the domain needs a value object, expose a read-only helper:

```java
public RevisionNumber getRevisionNumber() {
    return new RevisionNumber(version);
}
```

Do not modify the version field of a managed entity through a setter/reverse-converted value object during business updates.

## 22. Hibernate extensions are not the standard JPA contract

Hibernate ORM 7 documentation describes extended temporal version types, which can include `OffsetDateTime` or `ZonedDateTime` depending on the version.

Example:

```java
@Version
private OffsetDateTime versionTime;
```

may be implemented by Hibernate with proprietary support. Yet the **Jakarta Persistence 3.2** list does not include `OffsetDateTime`.

There are two different questions:

**“Does my application run on my current Hibernate version?”**

Possibly, if the provider supports that type and configuration.

**“Is my application portable under Jakarta Persistence 3.2?”**

No, if the type is outside the spec whitelist.

When project documentation states “JPA 3.2 supports `OffsetDateTime` as `@Version`,” that is **factually incorrect at the specification level**. The accurate phrasing is “provider X may support `OffsetDateTime` as a version via an extension.”

Provider reference documentation: [Hibernate ORM 7 — Introduction, Version attributes](https://docs.hibernate.org/orm/7.3/introduction/html_single/).

## 23. Provider and spec must stay aligned

A project declares the dependency:

```xml
<dependency>
    <groupId>jakarta.persistence</groupId>
    <artifactId>jakarta.persistence-api</artifactId>
    <version>3.2.0</version>
</dependency>
```

This **only shows the API dependency**. It does not prove by itself that the running provider fully implements all 3.2 features.

Verify:

1. API version.
2. Hibernate/EclipseLink version and framework compatibility.
3. Whether the container supplies its own API/provider.
4. Whether metadata scanning recognizes new `@Version` mappings.
5. Whether the JDBC driver/dialect supports the right SQL type.
6. Whether integration tests successfully enforce optimistic version checks.

Do not attempt to fix a runtime “unsupported version type” error merely by bumping the JPA API jar while leaving an old provider in place.

### Different package names

| Generation | Version annotation import |
|---|---|
| JPA 2.x | `javax.persistence.Version` |
| Jakarta Persistence 3.x | `jakarta.persistence.Version` |

The package change **does not** mean the type list already changed in Jakarta 3.0. The milestone adding `Instant`/`LocalDateTime` remains 3.2.

---

## 24. Rule: one `@Version` per entity hierarchy

The specification imposes constraints beyond Java types:

- An entity **should have at most one version attribute**.
- Portable applications **must not declare more than one version field/property** for an entity.
- In an inheritance hierarchy, the version should be declared on the **root entity** or one of its **mapped superclasses**.
- Portable applications do not place the version solely on a subclass of the root entity.
- The version should map to the entity's **primary table**.

These rules apply whether using `Long`, `Timestamp`, `Instant`, or `LocalDateTime`.

Good example:

```java
@MappedSuperclass
public abstract class VersionedEntity {

    @Version
    @Column(name = "version", nullable = false)
    protected Long version;

    public Long getVersion() { return version; }
}
```

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder extends VersionedEntity {

    @Id
    private Long id;

    private String status;

    protected PurchaseOrder() {}
}
```

The version is inherited via the mapped superclass, fitting the goal of sharing optimistic locking across multiple entities.

## 25. Do not declare two `@Version`s in the same entity

Incorrect for portability:

```java
@Entity
public class Order {

    @Id
    private Long id;

    @Version
    private Long revision;

    @Version
    private Instant updatedAtVersion;
}
```

Just because both `Long` and `Instant` are permitted in 3.2 does not mean an entity can use two version attributes simultaneously.

If the business needs a timestamp to display modification time and a version number for locking:

```java
@Entity
public class Order {

    @Id
    private Long id;

    @Version
    private Long version;

    private Instant updatedAt;
}
```

Here only `version` is the JPA optimistic version. `updatedAt` is an ordinary audit field that can be updated by its own mechanism.

## 26. MappedSuperclass vs. subclass

Hierarchy example:

```java
@MappedSuperclass
public abstract class AuditedBase {

    @Version
    private Long version;
}

@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Payment extends AuditedBase {

    @Id
    private Long id;
}

@Entity
public class CardPayment extends Payment {

    private String maskedCardNumber;
}
```

The version originates from the mapped superclass and applies across the hierarchy.

Avoid:

```java
@Entity
public class CardPayment extends Payment {

    @Version
    private Long cardOnlyVersion;
}
```

when root `Payment` already defines the hierarchy and a subclass declares its own version. Under JPA's portable rules, the version must live on the root or an appropriate mapped superclass.

If only one subclass needs separate concurrency control, review your entity/aggregate boundaries rather than putting two version attributes in one inheritance hierarchy.

## 27. Version must belong to the primary table

Suppose an entity has a secondary table:

```java
@Entity
@Table(name = "orders")
@SecondaryTable(name = "order_details")
public class Order {

    @Id
    private Long id;

    @Version
    @Column(name = "version")
    private Long version;

    @Column(table = "order_details")
    private String internalNote;
}
```

The version maps to the primary table `orders` (the default when no other table is specified).

A configuration routing the version to a secondary table:

```java
@Version
@Column(name = "version", table = "order_details")
private Long version;
```

is not portable under the specification's rules for version attributes.

This is a requirement on **column mapping placement**, not Java type. Even a valid `Long` produces a non-portable mapping if placed in the wrong table.

## 28. Field access and property access

JPA can access entities via fields or getters, depending on access type.

**Field access:**

```java
@Entity
public class Invoice {

    @Id
    private Long id;

    @Version
    private Long version;
}
```

**Property access:**

```java
@Entity
public class Invoice {

    private Long id;
    private Long version;

    @Id
    public Long getId() { return id; }

    @Version
    public Long getVersion() { return version; }

    protected void setId(Long id) { this.id = id; }
    protected void setVersion(Long value) { this.version = value; }
}
```

With property access, JPA requires setters/metadata matching provider/spec expectations, even if the setter is not exposed publicly to business code.

Do not scatter annotations arbitrarily between fields and getters. When using `@Access` for special control, keep metadata consistent.

**Both approaches require the `@Version` type to be in the specification whitelist.**

---

## 29. Who is allowed to update the version value?

Under Jakarta Persistence 3.2, once an entity becomes persistent, application code **must not modify the version field/property directly**. Direct modification results in unspecified/undefined behavior unless covered by a specific spec exception.

Avoid writing:

```java
public void markPaid() {
    this.status = "PAID";
    this.version++; // Flawed design.
}
```

Instead:

```java
public void markPaid() {
    this.status = "PAID";
}
```

The provider controls generation/comparison/updating of the version within the ORM lifecycle.

### Why not increment it manually?

- The provider may use different numeric/timestamp generation strategies.
- Optimistic lock `WHERE` clauses must compare against the **old version** that was read.
- Incrementing prior to flush can mislead the provider about actual state.
- Providers may rely on version to distinguish transient/detached instances.
- For timestamps, business code struggles to guarantee matching DB precision and timezones.
- A public version setter creates data-integrity and concurrency holes.

Provide a read-only getter for version; do not provide a business method to increment version.

## 30. Lifecycle of a versioned entity

A typical scenario:

```mermaid
sequenceDiagram
    participant A as Service A
    participant B as Service B
    participant JPA as JPA Provider
    participant DB as Database
    A->>JPA: find(Order#100)
    JPA->>DB: SELECT id, status, version
    DB-->>JPA: version=7
    JPA-->>A: managed Order version=7
    B->>DB: UPDATE Order, version 7 -> 8
    A->>JPA: markPaid(), flush()
    JPA->>DB: UPDATE ... WHERE id=100 AND version=7
    DB-->>JPA: 0 rows affected
    JPA-->>A: OptimisticLockException / rollback
```

This diagram illustrates the principle. The provider may detect the conflict at flush, commit, or another lifecycle operation. Do not depend on a single fixed exception-throwing point without testing.

## 31. OptimisticLockException and transaction rollback

Spring example:

```java
@Service
public class OrderService {

    private final EntityManager em;

    public OrderService(EntityManager em) {
        this.em = em;
    }

    @Transactional
    public void markPaid(Long orderId) {
        PurchaseOrder order =
            em.find(PurchaseOrder.class, orderId);

        if (order == null) {
            throw new EntityNotFoundException();
        }

        order.markPaid();

        // Version may be checked at flush
        // or at transaction commit.
    }
}
```

When version verification fails, the JPA provider must report an optimistic locking failure and mark the transaction for rollback per specification rules.

Handling at the service architecture level:

1. Allow the failed transaction to roll back.
2. Reload the entity in a new transaction/persistence context.
3. Decide whether to return HTTP 409 Conflict, notify the user, or retry per domain rules.
4. Do not reuse the entity instance holding the stale version to write again as if nothing happened.
5. Retry only when the operation is idempotent or has a conflict-resolution strategy.

**Do not catch `OptimisticLockException` and try to commit the same transaction already marked rollback-only.**

## 32. Merging detached entities and versions

In a web application:

```text
Request 1:
  Load Order version=7
  Send data to client

Request 2:
  Client submits changes based on version=7
  Database is now at version=8
```

If the client sends a detached entity or a command with `expectedVersion=7`, the service must apply optimistic concurrency properly.

Two common approaches:

- Use entity lifecycle and `merge` with provider-checked versions, without arbitrarily merging raw client-constructed objects.
- Load the managed entity by ID, verify `expectedVersion` from the request, apply domain mutations, and let JPA perform optimistic checking on flush/commit.

Example:

```java
@Transactional
public void changeStatus(
        Long orderId,
        Long expectedVersion,
        String newStatus) {

    PurchaseOrder order =
        em.find(PurchaseOrder.class, orderId);

    if (order == null) {
        throw new EntityNotFoundException();
    }

    if (!Objects.equals(
            order.getVersion(), expectedVersion)) {
        throw new IllegalStateException(
            "Client version is stale"
        );
    }

    order.changeStatus(newStatus);
}
```

`changeStatus` is an assumed domain method to declare on the actual entity. `Objects` is `java.util.Objects`.

**Checking `expectedVersion` in the service does not replace JPA's optimistic check at flush/commit.** Another transaction can still update between the service check and flush; thus the entity still needs `@Version` and the final provider check.

## 33. How does `LockModeType.OPTIMISTIC` relate to `@Version`?

JPA provides lock modes such as:

```java
em.lock(order, LockModeType.OPTIMISTIC);
```

or:

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    id,
    LockModeType.OPTIMISTIC
);
```

With an `@Version` entity, the provider has the metadata needed to check the optimistic version.

Distinguish between:

- `@Version`: the entity's **revision attribute**.
- `LockModeType.OPTIMISTIC`: an operation's **request for optimistic lock checking**.
- `LockModeType.OPTIMISTIC_FORCE_INCREMENT`: a request to advance the version with specific lock-mode semantics.
- Versionless optimistic locking mechanisms a provider might offer: may be **non-portable**.

Do not assume `LockModeType.OPTIMISTIC` lets you use `String` as a version. The `@Version` type whitelist remains a separate specification rule.

## 34. Force increment does not replace choosing the right type

```java
em.lock(
    order,
    LockModeType.OPTIMISTIC_FORCE_INCREMENT
);
```

is used when forcing a version update under optimistic-force-increment semantics, such as when business rules require signaling a new aggregate revision.

However:

- The version field must still be a valid type.
- The transaction must be managed properly.
- SQL emission timing/technique may depend on the provider.
- Unversioned entities have restrictions; do not assume force increment always works on them.
- Do not use force increment as a substitute for the domain model when simply updating an ordinary field.

---

## 35. Bulk JPQL UPDATE does not automatically update versions like dirty checking

An easy-to-miss point:

```java
int changed = em.createQuery(
    """
    update PurchaseOrder o
    set o.status = :status
    where o.id = :id
    """
)
.setParameter("status", "PAID")
.setParameter("id", orderId)
.executeUpdate();
```

This is a **bulk update**. It runs directly against the database, bypassing individual managed entities.

Under JPA bulk DML semantics:

- Does not automatically run optimistic version checking as individual managed entity updates do.
- Does not automatically invoke `@PreUpdate` callbacks per row.
- Does not automatically update managed objects already in the persistence context.
- Does not automatically increment `@Version` via entity lifecycle.
- Affected row count does not mean committed.

To preserve a consistent version policy, version updates/checks may need to be expressed **explicitly**.

Numeric version example:

```jpql
UPDATE PurchaseOrder o
SET o.status = :newStatus,
    o.version = o.version + 1
WHERE o.id = :id
  AND o.version = :expectedVersion
```

This is an application-designed bulk statement checking the expected version. It is **not** provider-managed entity-level optimistic locking; you must check `executeUpdate() == 1`, transactions, overflow, and caching.

**Do not apply this `+ 1` formula to `Instant`/`LocalDateTime`/`Timestamp`.** Timestamp versions require updates suited to temporal semantics and the database/provider; portable bulk updates using timestamp versions are harder than numeric versions.

## 36. CriteriaUpdate also bypasses version management

Example:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<PurchaseOrder> cu =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> root =
    cu.from(PurchaseOrder.class);

cu.set(root.get("status"), "PAID");
cu.where(cb.equal(root.get("id"), orderId));

int count = em.createQuery(cu).executeUpdate();
```

Also **bulk DML**. Choosing Criteria API over a JPQL string does not make the provider revert to dirty checking.

If the version is `Long` and the use case requires compare-and-swap by ID:

```java
Path<Long> version = root.<Long>get("version");

cu.set(version, cb.sum(version, 1L));

cu.where(
    cb.equal(root.get("id"), orderId),
    cb.equal(version, expectedVersion)
);
```

When building Criteria, combine guard predicates in a single `where(...)` call; do not call `where()` multiple times and accidentally overwrite previous conditions.

After bulk operations, manage `flush`/`clear`/`refresh` to avoid stale managed entities.

## 37. Spring Data `@Modifying` and version

In Spring Data JPA:

```java
@Modifying
@Query("""
    update PurchaseOrder o
    set o.status = :status
    where o.id = :id
    """)
int updateStatus(
    @Param("id") Long id,
    @Param("status") String status
);
```

is also a **JPQL bulk UPDATE**. The `@Modifying` annotation does not enable optimistic version increments/validation for affected entities.

Conversely:

```java
@Transactional
public void markPaid(Long id) {
    PurchaseOrder order = repository.findById(id)
        .orElseThrow();

    order.markPaid();
}
```

uses managed entities + dirty checking, so `@Version` is managed by the provider per lifecycle.

The key takeaway here is not “Does Spring Data support `@Version`?” but rather:

> **Which write paths go through the managed entity lifecycle, and which are bulk/native SQL bypassing version management?**

## 38. Native SQL, stored procedures, and triggers

Suppose the application has:

```java
@Version
private Long version;
```

yet a stored procedure runs:

```sql
UPDATE purchase_orders
SET status = 'PAID'
WHERE id = 100;
```

If SQL ignores `version`, JPA will not automatically know the row changed through the procedure. This can break synchronization with optimistic locking on other write paths.

A concurrency-aware numeric version design can use SQL logic:

```sql
UPDATE purchase_orders
SET status = 'PAID',
    version = version + 1
WHERE id = :id
  AND version = :expectedVersion;
```

Check affected rows and transactions. Bind marker syntax is illustrative, not a portable procedure implementation across all DBMSs.

For database-trigger-generated versions, configure the provider to synchronize the new value properly and ensure all writers adhere to the same concurrency policy. Provider-specific annotations/mechanisms for DB-generated versions can vary.

**`@Version` is not a mechanism that automatically guards every SQL statement executed by the database outside JPA.**

## 39. `@UpdateTimestamp` does not equal `@Version`

Some providers like Hibernate offer:

```java
@UpdateTimestamp
private Instant updatedAt;
```

It represents an audit timestamp updated by the provider through its own mechanism. Yet without `@Version`, it should not be assumed to activate portable optimistic locking semantics.

Options:

**Audit time + numeric version:**

```java
@Version
private Long version;

private Instant updatedAt;
```

**Temporal version under Jakarta 3.2:**

```java
@Version
private Instant revisionInstant;
```

These carry different temporal meanings:

- `updatedAt`: displays when a modification happened.
- `revisionInstant`: a timestamp used by the provider as an optimistic version.
- `version`: a revision number, not a time.

Do not replace a well-functioning numeric version solely with `@UpdateTimestamp` expecting optimistic locking to remain intact.

---

## 40. Choose types for optimistic locking, not UX timestamps

An API displaying:

```json
{
  "id": 100,
  "status": "PAID",
  "updatedAt": "2026-04-10T09:00:00Z",
  "version": 7
}
```

is a completely sound design:

- `updatedAt` serves display/auditing.
- `version` serves concurrent write control.
- Neither needs the same value or the same type.
- Clients can pass `expectedVersion` or HTTP `If-Match` to reject stale-data updates.

There is no requirement that a version reflect wall-clock time; numeric versions are usually more resilient for concurrency.

## 41. Why avoid timestamp versions unless needed?

Timestamp versions are spec-valid, yet require many pieces to align consistently:

- Whether timestamps are generated in the JVM or DB.
- UTC/timezones.
- Time precision.
- SQL type and converter.
- Driver round-trip behavior.
- Commit ordering and concurrent updates.
- Existing data in legacy schemas.
- How the provider syncs DB-generated timestamps.

Numeric versions avoid most of these temporal complications.

That does not mean timestamp versions are “wrong.” They fit systems with an established DB timestamp revision contract or specialized use cases. Yet starting from scratch solely for optimistic concurrency, **`Long` is the easiest default to maintain**.

## 42. Do not equate version with commit time

Even when using:

```java
@Version
private Instant revisionInstant;
```

do not assume it represents “the exact moment the transaction committed successfully.”

A version timestamp may be generated at flush or via a DB-generated strategy. The transaction may still continue running, retry, or roll back. Optimistic locking version verification differs from recording exact database commit timestamps.

If the business needs auditing of commit times or system-wide event ordering, use appropriate audit/CDC/outbox/DB transaction metadata mechanisms rather than simply reading `@Version Instant`.

## 43. Choosing a type by desired portability level

A guideline:

| Context | Usually sensible choice | Reason |
|---|---|---|
| Shared codebase across JPA 2.x and Jakarta 3.1 | `Long` | Common standard type |
| New Jakarta Persistence 3.2 project without temporal version need | `Long` | Simple, easy to test |
| 3.2 project genuinely needing absolute revision timestamps | `Instant` | Spec-supported, immutable Java Time |
| 3.2 project with timezone-free timestamp schema and clear time policy | `LocalDateTime` | Spec-supported, though semantics must be understood |
| Legacy application already using `Timestamp` | `Timestamp` or planned migration | Still valid in 3.2 |
| Hibernate-only using `OffsetDateTime` | Conditional extension | Not portable under JPA 3.2 |
| Custom version value object | Usually `Long` underneath | Avoids non-portable converters/custom generation |
| Rows updated extremely frequently | `Long` | Wider range than `int`/`short` |

Avoid advising “just use `Instant` because it's newer” without weighing timestamp precision and provider compatibility.

---

## 44. Migrating from JPA 2.2 to Jakarta 3.2: must you change the type?

**Not required.**

JPA 2.2 example:

```java
import javax.persistence.Version;

@Version
private Long version;
```

After upgrading to Jakarta Persistence 3.2:

```java
import jakarta.persistence.Version;

@Version
private Long version;
```

Field type `Long` remains a portable version type; there is no need to switch to `Instant`.

### What does migration involve?

- Updating namespaces and corresponding dependencies.
- Upgrading compatible persistence providers/frameworks.
- Checking schemas and migrations.
- Checking entity mappings, converters, and JPQL.
- Running optimistic locking integration tests.
- Verifying JPA callbacks/transactions/version behavior.
- Changing version types only when there is a clear business/technical reason.

Avoid bundling too many changes (namespace, provider, schema, version type) into one migration unnecessarily; isolating failures becomes harder.

## 45. What if you want to switch `Timestamp` to `Long`?

This is **not** just editing a Java line:

```diff
- @Version private Timestamp version;
+ @Version private Long version;
```

The database stores timestamps, whereas the new type expects integers. A planned data migration is required.

High-level steps:

1. Identify all tables and entities using timestamp versions.
2. Identify all writers: JPA, batches, triggers, stored procedures, external services.
3. Choose a strategy to add a numeric version column or alter the schema.
4. Backfill initial versions for existing data under a safe policy.
5. Roll out in a compatible order across multiple app nodes.
6. Ensure no two clients simultaneously use incompatible conflict-checking schemes.
7. Update optimistic lock tests and API ETag/`expectedVersion` contracts.
8. Drop the old column/version scheme only once all writers have migrated.

A migration that fails to protect the mixed-version transition window can cause lost updates even though each individual JPA release has a valid `@Version`.

## 46. Check timezones when converting Instant/LocalDateTime

Suppose an old DB stores:

```text
revision_time = 2026-04-10 09:00:00
```

Without knowing the source timezone, you cannot reliably convert it into an absolute `Instant`.

`LocalDateTime` carries no `ZoneId`. If the system follows a convention that “all timezone-less timestamps are stored in UTC,” you can convert via UTC, yet that is a **data convention**, not something inferable from field or class names.

When migrating temporal versions:

- Document the source timezone explicitly.
- Handle daylight-saving transitions if data spans regional timezones.
- Preserve fractional seconds.
- Test SQL/JDBC round-trips.
- Avoid having old and new apps read/write the same column under incompatible policies.
- Do not inadvertently weaken version ordering through rounding.

You may need to keep the old version type during transition instead of hot-swapping.

## 47. Testing mapping types with integration tests

With Jakarta Persistence 3.2, an integration test should verify:

- `@Version Long` entity persists properly.
- Updating a managed entity changes the version per provider semantics.
- Concurrent update on an entity with a stale version triggers an optimistic lock failure.
- `@Version Instant` is mapped and operates with the provider.
- `@Version LocalDateTime` is mapped and operates with the provider.
- Temporal precision survives round-trips intact.
- Database schema and timestamp column DDL are compatible.
- The provider is not silently using a proprietary extension where the app assumes portability.
- Multiple version fields or invalid mappings are caught early.

Tests should not merely call `em.persist()` and assume version mapping works. Conflict detection requires at least two persistence contexts/transactions.

## 48. Illustrating a conflict test with two EntityManagers

A conceptual scenario:

```java
EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();

try {
    // Prepare previously persisted Order#100.

    em1.getTransaction().begin();
    em2.getTransaction().begin();

    PurchaseOrder a =
        em1.find(PurchaseOrder.class, 100L);

    PurchaseOrder b =
        em2.find(PurchaseOrder.class, 100L);

    a.markPaid();
    em1.getTransaction().commit();

    b.markCancelled();

    // em2 holds a stale version.
    // On flush/commit, expect an optimistic locking failure.
    em2.getTransaction().commit();

} finally {
    if (em1.getTransaction().isActive()) {
        em1.getTransaction().rollback();
    }
    if (em2.getTransaction().isActive()) {
        em2.getTransaction().rollback();
    }
    em1.close();
    em2.close();
}
```

This snippet is an **illustrative skeleton**, requiring:

- Domain method `markCancelled()`.
- Seeded order.
- `EntityManagerFactory` and `RESOURCE_LOCAL` transactions.
- Appropriate ordering/database isolation to prevent lock waits/deadlocks between two concurrently open transactions.
- JUnit assertions on exception type/timing per provider.

In real tests, it is often cleaner for each transaction to read the entity and end the read transaction, then attempt to update detached snapshots in new transactions to reproduce conflicts, or orchestrate deterministically via latches/threads.

What must be verified is **conflict on a stale version**, not the exact SQL statement count.

## 49. The unit of verification is behavior, not merely Java compilation

For example:

```java
@Version
private Instant version;
```

will **compile on Java 8+** because Java includes `Instant`. Yet that alone does not prove:

- The project complies with Jakarta Persistence 3.2.
- The provider accepts `Instant` as a version.
- DB column storage is accurate.
- The generation source produces suitable values.
- Optimistic collisions are detected.

Likewise, a provider may accept:

```java
@Version
private OffsetDateTime version;
```

yet this is **not portable under spec 3.2** even if it passes in a Hibernate test.

Write integration tests against the **actual runtime stack** and rely on the spec to distinguish portability guarantees.

## 50. Inspecting version at runtime

Simple approach:

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, id);

Long currentVersion = order.getVersion();
```

If using Jakarta Persistence 3.2, `PersistenceUnitUtil` adds the `getVersion(Object)` API to retrieve the version through a standard API:

```java
PersistenceUnitUtil util =
    em.getEntityManagerFactory().getPersistenceUnitUtil();

Object version = util.getVersion(order);
```

This is a 3.2 feature; **do not copy `getVersion()` into a JPA 2.2/Jakarta 3.1 project** assuming it exists.

Notes:

- Getters/utilities are for **reading**, not mutating.
- Entity data may be stale if the persistence context holds state from before a bulk update/native SQL.
- Not every entity necessarily has `@Version`.
- Check the API contract when entities are transient/detached or lack version mappings.

## 51. Comparing two entity variants with different version types

**Broadly compatible variant:**

```java
@Entity
@Table(name = "documents")
public class Document {

    @Id
    private Long id;

    @Version
    @Column(name = "version")
    private Long version;

    private String title;
}
```

**Jakarta Persistence 3.2 variant:**

```java
@Entity
@Table(name = "documents")
public class Document {

    @Id
    private Long id;

    @Version
    @Column(name = "revision_time")
    private Instant revisionTime;

    private String title;
}
```

Both are examples of **two alternative designs**, not two fields declared simultaneously on the same entity.

Even though the `Instant` variant carries revision-timestamp meaning, do not expect it to automatically provide audit logic, timezone display, or HTTP concurrency negotiation.

## 52. Notes on `@Version` with multi-table entities

A `@SecondaryTable` or inheritance strategy entity can be stored across multiple SQL tables. JPA optimistic locking manages **entity revision**, not a separate version per table.

Therefore:

- Place it on the primary table.
- Do not declare an extra version in the secondary table for “extra coverage.”
- Test how your provider handles secondary-table field updates and version checking.
- If an aggregate spans multiple distinct entities, `@Version` on one root entity does not automatically version-check every independent child entity.
- When child changes must advance the root revision, design explicit domain/update/locking policies.

The spec's permitted type list applies to each version attribute, while **correctness of aggregate concurrency** still depends on entity and transaction boundaries.

## 53. Modifying a child collection without updating the root

Suppose:

```text
Order#100 version=7
  ├── Line#1
  └── Line#2
```

One transaction adds `Line#3` while another transaction changes Order's status. Whether altering the collection increments Order's version depends on relationship ownership, mapping, and provider/JPA rules.

Do not assume: “Order has `@Version Long`, so every change to an OrderLine row increments `Order.version`.”

If business rules demand an **aggregate version** representing both Order and Lines, design intentional root/version updates or apply appropriate concurrency controls on child entities.

This is a question of **lifecycle and aggregate modeling**, not a reason to choose a special `@Version` type.

## 54. Must version fields be exposed in DTOs?

Not required.

**Read-only API:**

```java
public record OrderListItem(
    Long id,
    String status
) {}
```

does not need to expose version if clients never update data from that list item.

**Optimistically concurrent update API:**

```java
public record OrderEditView(
    Long id,
    String status,
    Long version
) {}
```

can carry version so clients submit `expectedVersion`.

Still verify:

- Is the client authorized to update the entity?
- Should an `If-Match` header be used instead of a body field?
- Can bulk/native write paths alter the version?
- Which `409`/`412` error mapping applies on mismatch per HTTP contract?
- Should the service compare version before mutating the managed entity?

Do not skip authorization because a client sent the matching version; version is not a security token.

## 55. ETag and version in REST APIs

A design can return:

```http
HTTP/1.1 200 OK
ETag: "order-100-v7"
Content-Type: application/json

{"id":100,"status":"NEW"}
```

Client sends:

```http
PATCH /orders/100
If-Match: "order-100-v7"
Content-Type: application/json

{"status":"PAID"}
```

The service verifies the client is editing the expected revision, then updates the managed entity and lets JPA run optimistic lock checking at flush/commit.

When the precondition mismatches, HTTP **`412 Precondition Failed`** usually fits `If-Match`; `409 Conflict` may also be chosen by APIs for other application conflicts.

This technique works very naturally with `@Version Long`. Generating an ETag does not require the DB version to be a `Timestamp`.

## 56. Observing SQL and version errors

In a Hibernate 6/Spring Boot application, you can enable SQL logging in development:

```yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
```

Observe:

1. Does the SQL SELECT read the version field?
2. Does the UPDATE check the old version in WHERE?
3. Does the UPDATE set the new version per provider?
4. Do bound version values match the Java/DB types?
5. Does a timestamp version change after update?
6. Did a flush occur before checking version in tests?
7. Does any bulk DML bypass versioning?
8. Do stored procedures/triggers update data while ignoring version?
9. Does the database column round temporal values?
10. Does the transaction roll back properly after `OptimisticLockException`?

**Caution:** logging bind values can expose sensitive data. Never enable `TRACE` casually in production.

A SELECT including the version column does not prove optimistic locking works; you must test update conflicts.

---

## 57. Common error table

| Symptom or claim | Possible cause | Resolution |
|---|---|---|
| “Java 8 has `Instant`, so JPA 2.2 allows `@Version Instant`” | Confusing Java type with JPA version whitelist | JPA 2.2 had not standardized `Instant` for version |
| “Jakarta 3.0 added `Instant`” | Confusing package change with type-list change | The addition milestone is 3.2 |
| “Jakarta 3.2 banned `Timestamp`” | Confusing deprecated/discouraged with removed | `Timestamp` remains in the list |
| `@Version LocalDate` rejected | Not in the 3.2 whitelist | Pick `Instant`/`LocalDateTime`/`Long` |
| `@Version OffsetDateTime` works on Hibernate | Provider extension | Do not claim portable JPA 3.2 compliance |
| `@Version BigInteger` invalid | Numeric type not listed | Choose `Long` or a controlled extension |
| `@Version String` fails | Not a standard version type | Use `Long` and build ETags separately |
| `@Version java.util.Date` rejected | Confused with `java.sql.Timestamp` | Use `Timestamp`/Java Time per spec |
| Two `@Version` fields on an entity | Violates version constraint | Keep a single version attribute |
| Version on a hierarchy subclass | Non-portable mapping | Move version to root or mapped superclass |
| Version on a secondary table | Not portable | Put version on the primary table |
| Entity setter increments version | App interferes with provider-managed value | Remove manual increment logic |
| Timestamp version fails to distinguish updates | Precision/generation/mapping issues | Check provider/DB or use `Long` |
| `@Column(secondPrecision=6)` fails to compile | Project is not using Jakarta 3.2 API | Verify spec version or manage DDL via migrations |
| `PersistenceUnitUtil.getVersion()` fails to compile | API older than 3.2 | Use entity getters/appropriate metadata |
| SQL UPDATE omits version in WHERE | Bulk/native SQL or mapping missing `@Version` | Align write paths and concurrency policy |
| Java entity holds old version after bulk | Stale persistence context | Flush/refresh/clear at the right points |
| `@UpdateTimestamp` fails to stop lost updates | Audit timestamp is not `@Version` | Use `@Version` or concurrency strategy |
| `OptimisticLockException` appears at commit | Conflict may surface only at flush/commit | Handle at the transaction boundary |
| Retrying in failed transaction keeps failing | Transaction is rollback-only/aborted | Roll back and open a new transaction |
| Updated JPA API jar only, yet `Instant` fails at runtime | Provider is still incompatible | Upgrade/verify provider and framework |
| `Long` version overflows after massive updates | Numeric type limit | Evaluate type/row lifetime and monitoring |
| Switching `Timestamp` to `Long` fails to read DB | Missing schema/data migration | Execute compatible migration |
| ETag matches, yet DB update conflicts | Concurrent write after precondition check | Rely on final JPA optimistic check |
| Single-EntityManager test misses race | No independent persistence contexts | Write two-transaction integration tests |
| `@Version Long` does not advance on child edits | Relationship/entity ownership differs | Design aggregate concurrency explicitly |

## 58. Asking the right questions when reading Hibernate docs

Suppose a tutorial states:

> “Hibernate supports `OffsetDateTime` as a version.”

To use that information safely:

1. Which **Hibernate version** is it referring to?
2. Is that type supported as a **provider extension** or a JPA 3.2 standard?
3. Must the app run on EclipseLink or another provider?
4. Is portability across Jakarta EE containers required?
5. What SQL type/generator configuration is required?
6. Do concurrency tests verify conflict detection?

Do not equate a Hibernate feature with every Jakarta Persistence implementation.

Conversely, when using Hibernate with a feature officially standardized in Jakarta Persistence 3.2, you still need a **runtime Hibernate version implementing that spec** for the application to work properly.

## 59. Exercise 1: which spec version for Instant?

Given entity:

```java
@Version
private Instant version;
```

**Question:** Is this portable on Jakarta Persistence 3.1?

**Answer:** No. `Instant` was officially added to the standard version list in **Jakarta Persistence 3.2**. On 3.1, a provider may offer an extension, but it is not guaranteed by the spec.

## 60. Exercise 2: choosing between Long and BigInteger

Given:

```java
@Version
private BigInteger version;
```

A developer argues “`BigInteger` is an integer, so it must be valid.”

**Answer:** Incorrect. The version list is a whitelist of specific types; `BigInteger` is not included. Use `Long` where suitable, or accept a documented and tested provider extension.

## 61. Exercise 3: is Timestamp still valid?

An application upgrades from JPA 2.2 to Jakarta Persistence 3.2 while keeping:

```java
@Version
private java.sql.Timestamp revision;
```

**Answer:** Still a listed valid version type in 3.2. You can consider Java Time in new code, yet there is no spec requirement to replace `Timestamp` immediately.

## 62. Exercise 4: two `@Version` fields

Given:

```java
@Version private Long number;
@Version private Instant time;
```

**Answer:** Not portable. Choose one version attribute. If audit time is needed, keep `time` as an ordinary basic field (without `@Version`), or choose a single timestamp version per policy.

## 63. Exercise 5: bulk update

Entity has:

```java
@Version
private Long version;
```

Repository runs:

```jpql
UPDATE PurchaseOrder o
SET o.status = 'PAID'
WHERE o.id = :id
```

**Question:** Does the version auto-increment like dirty checking?

**Answer:** Not guaranteed; bulk JPQL UPDATE bypasses version management. Design explicit version checking/incrementing or update a managed entity.

## 64. Exercise 6: precision

A Jakarta 3.2 entity uses:

```java
@Version
private Instant revisionInstant;
```

The database stores only whole seconds, while the provider generates timestamps with fractional seconds.

**Question:** Is there sufficient basis to trust optimistic locking is always accurate?

**Answer:** Not yet. Run round-trip and conflict-detection integration tests with the current DB/provider to inspect fractional-second precision and generation. If revision collisions are possible, consider a `Long` version or adjust storage/generator strategies.

## 65. Exercise 7: composite inheritance

A mapped superclass declares `@Version Long`, and a subclass also declares `@Version Instant`.

**Answer:** Not portable, because an entity hierarchy should have only one version attribute on the appropriate root/mapped superclass.

## 66. Exercise 8: ETag

An application wants to return:

```http
ETag: "order-100-rev9"
```

Must it use `@Version String`?

**Answer:** No. Keep `@Version Long` and construct the ETag from ID + version. String is an HTTP protocol format, not a standard JPA version type.

## 67. Self-check questions

**1. Which `@Version` types does Jakarta Persistence 3.1 support?**

`short`/`Short`, `int`/`Integer`, `long`/`Long`, `java.sql.Timestamp`.

**2. Which two types did Jakarta Persistence 3.2 add?**

`java.time.Instant` and `java.time.LocalDateTime`.

**3. Is `java.util.Date` equivalent to `java.sql.Timestamp` for `@Version` portability?**

No.

**4. Is `OffsetDateTime` in the 3.2 whitelist?**

No, although a provider may support it independently.

**5. Can an entity declare two `@Version` attributes?**

Not portably.

**6. Should the version reside in the primary or secondary table?**

Primary table per portability rules.

**7. Can `@Version` be placed solely on a subclass?**

Not portably under root/mapped superclass rules.

**8. Should a business method increment the version manually?**

No. Let the JPA provider manage it.

**9. Does bulk UPDATE apply `@Version` automatically like managed entity dirty checking?**

No.

**10. When upgrading to 3.2, is replacing `@Version Long` with `Instant` mandatory?**

No.

**11. Does Java 17 make Jakarta 3.1 automatically support `@Version Instant`?**

No.

**12. If a provider supports a non-spec type, is the application still portable?**

It cannot be considered portable based on that extension.

---

## 68. Decision flowchart for choosing a `@Version` type

```mermaid
flowchart TD
    A[Need optimistic version field] --> B{What is the target spec?}
    B -->|JPA 2.x or Jakarta 3.0/3.1| C[Long / Integer / Short or java.sql.Timestamp]
    B -->|Jakarta Persistence 3.2| D[Also options: Instant / LocalDateTime]
    C --> E{Is a temporal version truly needed?}
    D --> E
    E -->|No| F[Prefer Long]
    E -->|Yes| G{Do spec and provider support the time type?}
    G -->|No| H[Use an available standard type or weigh extension]
    G -->|Yes| I[Choose matching Timestamp / Instant / LocalDateTime]
    F --> J[Place single @Version on primary table]
    H --> J
    I --> K[Verify DB/JDBC timezone and precision]
    K --> J
    J --> L[Test concurrent updates and rollback]
```

## 69. Review checklist for entity version mappings

Before approving a PR changing a `@Version` type, verify:

- Does the project target JPA 2.x, Jakarta 3.1, or 3.2?
- Is the field type in the **whitelist of that exact spec version**?
- Is it a standard JPA type or a Hibernate extension?
- Are the API dependency and runtime provider compatible?
- Is the version on the proper root/mapped superclass?
- Does each entity hierarchy have only one version field?
- Is the version mapped to the primary table?
- Does the application have any setter/method mutating version after persistence?
- Are the DB SQL type and nullability correct?
- Do temporal versions align on timezone and precision?
- Do any other writers run native SQL/procedures/bulk UPDATEs bypassing version?
- Do Spring Data repository methods use the managed lifecycle or bulk `@Modifying`?
- On conflict, does the transaction roll back and does the API return a proper error?
- Is there an integration test with two transactions reading the same revision and updating concurrently?
- If migrating version types, are data migration and mixed-version deployments accounted for?
- Are audit timestamps, HTTP ETags, and JPA versions clearly separated?

**A type accepted by the compiler is not enough to conclude optimistic locking works properly.**

## 70. Summary

The `@Version` type list **is not immutable across specification generations**:

**JPA 2.2 and Jakarta Persistence 3.1:**

```text
short, Short,
int, Integer,
long, Long,
java.sql.Timestamp
```

**Jakarta Persistence 3.2:**

```text
short, Short,
int, Integer,
long, Long,
java.sql.Timestamp,
java.time.Instant,        // added in 3.2
java.time.LocalDateTime   // added in 3.2
```

Broadly portable example:

```java
@Version
private Long version;
```

Portable examples added in Jakarta Persistence 3.2:

```java
@Version
private Instant revisionInstant;
```

Or:

```java
@Version
private LocalDateTime revisionTime;
```

Points to remember:

1. **Choose the type according to the specification version actually used**, not just the JDK or a single-provider tutorial.
2. **`Instant` and `LocalDateTime` were only officially added to the `@Version` whitelist in Jakarta Persistence 3.2.**
3. **`Timestamp` remains permitted in 3.2**, even though Java Time is recommended for new code.
4. **Do not extrapolate the whitelist** to `BigInteger`, `String`, `UUID`, `java.util.Date`, `OffsetDateTime`, or arbitrary basic types.
5. **Only one `@Version` per entity hierarchy**, placed on the appropriate root/mapped superclass and mapped to the primary table.
6. **The provider manages the version**; applications should not increment/modify versions on managed entities.
7. **Bulk updates, native SQL, and stored procedures** do not automatically pass through managed-entity optimistic locking.
8. **Numeric `Long` is the practical default** when only concurrent-write detection is needed; temporal versions add precision/timezone requirements.
9. **Test the real runtime provider and database** before relying on a new type or extension.
10. **Optimistic lock conflicts require proper rollback/resolution at the transaction boundary**, not catching an exception and continuing on the stale entity.

Understanding **allowed version types by specification version** helps learners write portable JPA entities, pick durable versioning strategies, and avoid confusing **Java data type support**, **provider extensions**, and **JPA's optimistic locking contract**.
