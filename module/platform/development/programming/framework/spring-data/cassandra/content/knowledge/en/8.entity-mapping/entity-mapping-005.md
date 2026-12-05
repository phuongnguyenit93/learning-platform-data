# equals, hashCode, and Immutability of Key Objects in Spring Data Cassandra

## 1. Problem to Solve

In **Spring Data Cassandra**, a Java entity can use a simple `@PrimaryKey` property or a **composite key object** mapped with `@PrimaryKeyClass` and `@PrimaryKeyColumn`. When a key spans multiple columns, the Java class representing the key must accurately answer the question: **do two key objects represent the same Cassandra row?**

Java uses `equals()` and `hashCode()` to check value equality and locate objects in `HashMap`, `HashSet`, or other hash-based structures. Cassandra, meanwhile, uses **primary key** components to identify rows, computes tokens from the **partition key**, and sorts rows by **clustering columns**. These two mechanisms live at different layers, yet they must agree on identity semantics.

If a key object omits a field from `equals()`, the application may treat two distinct Cassandra rows as one. If `hashCode()` depends on a property mutated after the object was inserted into a `HashSet`, the program may fail to find that key again. If you mutate a key object and call `repository.save(...)`, Cassandra may write **a new row** without automatically deleting the old one.

After this lesson, you should be able to:

1. Distinguish **Cassandra row identity**, **Java key object value equality**, and **Java entity identity**.
2. Write `equals()` and `hashCode()` adhering to the Java contract and including **all** key components.
3. Build **immutable key objects** and understand how Spring Data Cassandra instantiates objects from read data.
4. Spot bugs caused by setters, Lombok, timestamp precision, `null` values, and hash-based collections.
5. Test equality, round-trip mapping, and properly handle business scenarios that require changing a partition key or clustering key.

This lesson belongs to the **Entity Mapping** chapter of the `SPRING_DATA_CASSANDRA` module. Regardless of whether an application uses repositories, `CassandraTemplate`, or direct CQL queries, query-driven table design, partition keys, consistency, paging, and distributed performance still need separate attention.

## 2. Cassandra Primary Keys and Java Key Objects

Suppose an application needs to fetch a user's events per day. The query pattern always knows the tenant, user, and day, and scans events inside that partition:

~~~sql
CREATE TABLE events_by_user_day (
    tenant_id uuid,
    user_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((tenant_id, user_id, event_day), occurred_at, event_id)
);
~~~

| Column | Role in Key | Impact |
| --- | --- | --- |
| `tenant_id` | Partition key component | Isolates data across tenants |
| `user_id` | Partition key component | Isolates data across users |
| `event_day` | Partition key component | Bounds partition size by day |
| `occurred_at` | First clustering column | Participates in event identity and ordering within the partition |
| `event_id` | Second clustering column | Distinguishes events with identical timestamps |
| `event_type` | Regular data column | Can be updated without changing the primary key |

The **full primary key** consists of all five leading columns. Two rows sharing `tenant_id`, `user_id`, and `event_day` with different `event_id` values are **two different rows**. Therefore, when mapping to Java, the key object must include both the partition columns and the clustering columns. Comparing only the three partition columns would wrongly conflate all events for that user on that day.

~~~mermaid
flowchart LR
    A[Java EventKey] --> B[Partition key]
    A --> C[Clustering key]
    B --> D[tenant_id]
    B --> E[user_id]
    B --> F[event_day]
    C --> G[occurred_at]
    C --> H[event_id]
    B --> I[Cassandra token and replicas]
    C --> J[Row identity/order inside partition]
~~~

**Distinguish two kinds of hashing:**

- `EventKey.hashCode()` is a **Java** hash value used by JVM collections or data structures.
- Cassandra computes the **partition key token** via the cluster's partitioner to distribute data across replicas.

Implementing `hashCode()` in Java **does not control Cassandra tokens**, does not improve partition balance, and does not alter CQL routing. Conversely, Cassandra tokens do not replace Java's `equals/hashCode` contract.

## 3. The equals and hashCode Contract

### 3.1. The equals Contract

For objects `a`, `b`, `c` whose compared state does not change:

| Property | Required Condition |
| --- | --- |
| **Reflexive** | `a.equals(a)` is always `true` |
| **Symmetric** | `a.equals(b)` returns the same result as `b.equals(a)` |
| **Transitive** | If `a.equals(b)` and `b.equals(c)`, then `a.equals(c)` |
| **Consistent** | While relevant state is unchanged, repeated `equals` calls return the same result |
| **Against null** | `a.equals(null)` must return `false` |

For a Cassandra key class, the most important rule is **comparing across all primary key values**, not object identity, regular columns, or only a subset of the key.

### 3.2. The hashCode Contract

- If `a.equals(b)` is `true`, then `a.hashCode() == b.hashCode()` **must** hold.
- Two **unequal** objects **may** still share the same hash code; a hash collision does not allow `equals` to return `true`.
- As long as the fields involved in hashing do not change, `hashCode()` must remain consistent while using the object.
- `hashCode()` must use the **same set of identity properties** as `equals()`. If you add a key column to `equals` and forget to update `hashCode`, hash-based structures can malfunction.

The helper methods `Objects.equals(...)` and `Objects.hash(...)` keep comparisons consistent and avoid manual hash arithmetic. When a key consists only of immutable value types like `UUID`, `LocalDate`, and `Instant`, the implementation is straightforward.

## 4. Example Immutable Composite Key Class

The example below uses **Spring Data Cassandra with Java driver 4.x**. The key class is constructed via constructor, keeps `final` fields, exposes no setters, and uses constructor binding so Spring Data can instantiate it when reading data.

~~~java
import java.beans.ConstructorProperties;
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public final class EventKey implements Serializable {
    private static final long serialVersionUID = 1L;

    @PrimaryKeyColumn(name = "tenant_id",
        ordinal = 0, type = PrimaryKeyType.PARTITIONED)
    private final UUID tenantId;

    @PrimaryKeyColumn(name = "user_id",
        ordinal = 1, type = PrimaryKeyType.PARTITIONED)
    private final UUID userId;

    @PrimaryKeyColumn(name = "event_day",
        ordinal = 2, type = PrimaryKeyType.PARTITIONED)
    private final LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at",
        ordinal = 3, type = PrimaryKeyType.CLUSTERED)
    private final Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id",
        ordinal = 4, type = PrimaryKeyType.CLUSTERED)
    private final UUID eventId;

    @PersistenceCreator
    @ConstructorProperties({
        "tenantId", "userId", "eventDay", "occurredAt", "eventId"
    })
    public EventKey(
            UUID tenantId, UUID userId, LocalDate eventDay,
            Instant occurredAt, UUID eventId) {
        this.tenantId = Objects.requireNonNull(tenantId, "tenantId");
        this.userId = Objects.requireNonNull(userId, "userId");
        this.eventDay = Objects.requireNonNull(eventDay, "eventDay");
        this.occurredAt = Objects.requireNonNull(occurredAt, "occurredAt");
        this.eventId = Objects.requireNonNull(eventId, "eventId");
    }

    public UUID getTenantId() { return tenantId; }
    public UUID getUserId() { return userId; }
    public LocalDate getEventDay() { return eventDay; }
    public Instant getOccurredAt() { return occurredAt; }
    public UUID getEventId() { return eventId; }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof EventKey)) {
            return false;
        }
        EventKey that = (EventKey) other;
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(userId, that.userId)
            && Objects.equals(eventDay, that.eventDay)
            && Objects.equals(occurredAt, that.occurredAt)
            && Objects.equals(eventId, that.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(
            tenantId, userId, eventDay, occurredAt, eventId
        );
    }
}
~~~

### 4.1. Why Does This Example Use final and Constructors?

This enforces **immutability at the Java object level**:

1. A `final` class prevents subclasses from altering `equals` semantics.
2. `private final` fields are assigned exactly once via the constructor.
3. There are no setters or methods like "change `eventDay`".
4. `UUID`, `LocalDate`, and `Instant` are all immutable types, so returning them directly from getters does not expose mutable internal state.
5. The constructor rejects `null`, since primary key components of a Cassandra row cannot be omitted.

**Spring Data needs to know how to instantiate the object when reading rows.** The example uses `@PersistenceCreator` and `@ConstructorProperties` to designate the constructor and property names. When implementing, verify constructor binding, naming conventions, and reflection support on your exact **Spring Data Cassandra version**; if your project uses custom mapping configurations, AOT/native image, or custom instantiation, test those as well. Some projects use a key class with a no-arg constructor and setters for framework compatibility, in which case **the key must still be treated as immutable in usage** once populated.

### 4.2. Alignment Between the Java Class and CQL Table

| Annotation/Component | Meaning |
| --- | --- |
| `@PrimaryKeyClass` | Declares the composite key mapping class |
| `@PrimaryKeyColumn(name = "...")` | Links the Java property to the **CQL column name** |
| `type = PARTITIONED` | Marks the column as part of the partition key |
| `type = CLUSTERED` | Marks the column as part of the clustering key |
| `ordinal` | Order of key components matching the table definition |
| `@PersistenceCreator` | Selects the constructor for Spring Data object instantiation |
| `equals/hashCode` | Defines equality for **Java objects**; does not alter Cassandra schema |

If the table uses a different clustering order or data types, the mapping must be checked against the **actual DDL**. A key object with valid `equals` but wrong `ordinal` or `type` can still cause query or mapping failures.

## 5. Placing the Key Object in an Entity

The entity uses `@PrimaryKey` to attach the key object plus a regular column `event_type`:

~~~java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_user_day")
public class UserEvent {
    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    protected UserEvent() { }

    public UserEvent(EventKey key, String eventType) {
        this.key = key;
        this.eventType = eventType;
    }

    public EventKey getKey() { return key; }
    public String getEventType() { return eventType; }
    public void setEventType(String eventType) {
        this.eventType = eventType;
    }
}
~~~

The repository can use the **entire key class** as its ID type:

~~~java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface UserEventRepository
        extends CassandraRepository<UserEvent, EventKey> {
}
~~~

When creating a `UserEvent`, the application must provide all five key components. Example:

~~~java
UUID tenantId = UUID.randomUUID();
UUID userId = UUID.randomUUID();
UUID eventId = UUID.randomUUID();
LocalDate day = LocalDate.of(2026, 11, 25);
Instant occurredAt = Instant.parse("2026-11-25T02:00:00Z");

EventKey key = new EventKey(
    tenantId, userId, day, occurredAt, eventId
);
UserEvent event = new UserEvent(key, "LOGIN");
repository.save(event);

UserEvent loaded = repository.findById(key).orElseThrow();
assert key.equals(loaded.getKey());
~~~

This snippet comes from a service/test with an injected `repository` and the corresponding Java imports. It assumes a prepared cluster/keyspace/table, and should be verified with integration tests rather than assuming every Spring Data Cassandra version handles constructor binding identically.

Note: a **Java entity** and a **key object** do not play the same role. An entity can update regular columns like `eventType`; the **key** should remain unchanged throughout the lifecycle of a persisted entity instance. Do not implement `equals/hashCode` on the entity just to "mirror" the key without clearly defining how entities are used in collections, caches, and pre-ID states.

## 6. What Happens If a Key Object Is Mutable?

### 6.1. Bugs in HashMap and HashSet

Suppose a key class has a `setEventDay(...)` setter and `hashCode()` uses `eventDay`. The snippet below illustrates a **design bug**:

~~~java
MutableEventKey key = new MutableEventKey(
    tenantId, userId, LocalDate.of(2026, 11, 25),
    occurredAt, eventId
);

Set<MutableEventKey> keys = new HashSet<>();
keys.add(key);

// Wrong: property used in hashCode changes after adding.
key.setEventDay(LocalDate.of(2026, 11, 26));

// keys.contains(key) can now return false even for the exact same object.
boolean stillPresent = keys.contains(key);
~~~

`MutableEventKey` here is a hypothetical class with setters; it is **not** a recommended implementation. When an object is added to a `HashSet`, the collection picks a bucket using its hash code at insertion time. After mutating a field, the new hash code can point to a different bucket. Lookups and removals behave erratically or fail.

A key object used as a `Map` key, cache key, or `Set` element must be treated as an **immutable value object**. Having no setters is an effective way to enforce this in code.

### 6.2. Cassandra Row Identity Bugs

If `UserEvent` was saved at primary key A, and you later change `eventDay` to another date and call `repository.save(event)`, at the storage layer that is **primary key B**. Cassandra creates/updates row B, while row A **remains intact**.

~~~mermaid
flowchart TD
    A[Saved UserEvent with EventKey A] --> B{Which column does business logic change?}
    B -->|Regular column event_type| C[UPDATE or save with same key A]
    B -->|Part of primary key| D[Create new EventKey B]
    D --> E[Write data at key B]
    E --> F[Control concurrency, verify, and delete key A]
    F --> G[Reconcile final state]
~~~

If an event must move to another partition/day, you must **construct a new key object**, write the row under the new key, and delete the row under the old key in a controlled workflow. These are separate mutations, especially when the two keys belong to different partitions. Do not assume multi-partition transactions with relational-style isolation; account for timeouts, retries, temporary duplicates, lost updates, and consistency levels.

Making `EventKey` immutable **prevents accidental mistakes in Java**, but it does not automatically make the "insert new + delete old" pair atomic.

## 7. Common equals/hashCode Implementation Mistakes

### 7.1. Forgetting Clustering Columns or Tenant ID

**Wrong:**

~~~java
@Override
public boolean equals(Object other) {
    if (!(other instanceof EventKey)) return false;
    EventKey that = (EventKey) other;
    return Objects.equals(userId, that.userId)
        && Objects.equals(eventDay, that.eventDay);
}
~~~

This omits `tenantId`, `occurredAt`, and `eventId`. Different rows can be treated as equal, especially when user IDs appear across tenants or when multiple events happen in a day. **Right:** both `equals` and `hashCode` must use **all five primary key components** of the table.

### 7.2. Including Regular Columns in Key equals/hashCode

Suppose `eventType` can change from `LOGIN` to `LOGOUT`. `eventType` is not part of the primary key and **does not belong in `EventKey`**. Accidentally including regular data in hashing would cause a business-attribute edit to "change the identity" of the Java object even though it refers to the same Cassandra row.

**Rule:** key equality is defined by **primary-key columns**, not the entire row or display attributes.

### 7.3. Overriding equals Without Overriding hashCode

In Java, every class inherits a default identity-based `hashCode()` from `Object`. If you override `equals()` for value equality while leaving `hashCode()` identity-based, two objects with the same key can produce different hashes, breaking the contract and causing bugs in `HashMap`/`HashSet`.

**Rule:** whenever you override one of the two methods for value equality, implement **both** consistently.

### 7.4. Misusing Lombok @Data

Lombok can generate `equals/hashCode`, but you must verify exactly which fields are included. For a **key class** containing only primary-key columns, `@EqualsAndHashCode` can be reasonable; still ensure no auxiliary field (cache, transient state, regular data column) alters its semantics.

Example illustrating explicit field selection:

~~~java
@EqualsAndHashCode(onlyExplicitlyIncluded = true)
public final class EventKeyValue {
    @EqualsAndHashCode.Include private final UUID tenantId;
    @EqualsAndHashCode.Include private final UUID userId;
    @EqualsAndHashCode.Include private final LocalDate eventDay;
    @EqualsAndHashCode.Include private final Instant occurredAt;
    @EqualsAndHashCode.Include private final UUID eventId;

    // Constructor and getters; this example only illustrates Lombok.
}
~~~

This is an **illustrative value class**, not a complete Spring Data Cassandra key mapping. When actually using Lombok with `@PrimaryKeyClass`, declare the mapping annotations, constructor, and inspect the Lombok-generated code. `@Data` can generate setters if fields are non-`final`, exposing the key to accidental mutation.

### 7.5. Using Data Types with Mismatched Equality Rules

Pay special attention to **timestamps**: Cassandra stores CQL `timestamp` at **millisecond** precision. Java `Instant` can carry nanoseconds. If you construct a key with `2026-11-25T02:00:00.123456789Z` and save/read it back, the stored value may become `2026-11-25T02:00:00.123Z`. `Instant.equals` would then return `false` even though the record read from Cassandra matches the column's precision.

When `occurredAt` is part of the primary key, the application must **normalize precision before creating the key** and apply the same rule across all read/write paths:

~~~java
import java.time.temporal.ChronoUnit;

Instant normalizedOccurredAt =
    rawOccurredAt.truncatedTo(ChronoUnit.MILLIS);

EventKey key = new EventKey(
    tenantId, userId, eventDay, normalizedOccurredAt, eventId
);
~~~

Avoid key types with mutable internal state, locale/timezone-dependent formatting, or inconsistent equality rules. Another example is `BigDecimal.equals`, which considers scale in Java whereas some numeric workflows treat representations as equivalent; if a decimal participates in a key, define an explicit normalization rule and test round-trips. In our example table, using `UUID`/`LocalDate`/`Instant` avoids most of those issues.

### 7.6. Using Collections or Arrays as Key Components

If a value class holds a `byte[]` or a mutable list, default `Objects.equals` on arrays checks reference equality, and array contents can be mutated after assignment. When such types are unavoidable in a value object, perform **defensive copies** and use content-based equality/hashing. For Cassandra keys, prefer value types directly supported by the mapper with clean equality semantics.

## 8. Immutable Keys with Java record or @Value: What to Consider?

Java `record` provides a constructor, `equals`, `hashCode`, and component accessors out of the box, and record components have no setters. As a **Java value object**, a record fits the immutable key idea very well:

~~~java
public record EventIdentity(
    UUID tenantId,
    UUID userId,
    LocalDate eventDay,
    Instant occurredAt,
    UUID eventId
) {
    public EventIdentity {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(userId);
        Objects.requireNonNull(eventDay);
        Objects.requireNonNull(occurredAt);
        Objects.requireNonNull(eventId);
    }
}
~~~

**However:** `EventIdentity` here is a **pure Java value object** example. Do not assume that putting `@PrimaryKeyClass` on any record works identically to a field-annotated key class across every version of Spring Data Cassandra. Record mapping, annotation targets, constructor binding, and AOT support must be verified against your **actual Spring Boot/Spring Data Cassandra/Java driver stack** with integration tests.

Similarly, Lombok `@Value` helps create immutable classes, yet mapping annotations and instantiation paths must still be declared properly. **Java immutability** and **framework mapping support** are two separate requirements to verify.

## 9. Testing equals/hashCode and Mapping

### 9.1. Unit Tests for the Java Contract

Minimum tests:

~~~java
@Test
void keysWithSameValuesAreEqual() {
    UUID tenant = UUID.randomUUID();
    UUID user = UUID.randomUUID();
    UUID event = UUID.randomUUID();
    LocalDate day = LocalDate.of(2026, 11, 25);
    Instant at = Instant.parse("2026-11-25T02:00:00Z");

    EventKey a = new EventKey(tenant, user, day, at, event);
    EventKey b = new EventKey(tenant, user, day, at, event);

    assertNotSame(a, b);
    assertEquals(a, b);
    assertEquals(b, a);
    assertEquals(a.hashCode(), b.hashCode());

    Set<EventKey> keys = new HashSet<>();
    keys.add(a);
    assertTrue(keys.contains(b));
}

@Test
void eachPrimaryKeyComponentAffectsEquality() {
    UUID tenant = UUID.randomUUID();
    UUID user = UUID.randomUUID();
    UUID event = UUID.randomUUID();
    LocalDate day = LocalDate.of(2026, 11, 25);
    Instant at = Instant.parse("2026-11-25T02:00:00Z");
    EventKey original = new EventKey(tenant, user, day, at, event);

    assertNotEquals(original, new EventKey(
        UUID.randomUUID(), user, day, at, event));
    assertNotEquals(original, new EventKey(
        tenant, UUID.randomUUID(), day, at, event));
    assertNotEquals(original, new EventKey(
        tenant, user, day.plusDays(1), at, event));
    assertNotEquals(original, new EventKey(
        tenant, user, day, at.plusSeconds(1), event));
    assertNotEquals(original, new EventKey(
        tenant, user, day, at, UUID.randomUUID()));
}
~~~

These tests need JUnit 5 imports, `java.util.Set`, `HashSet`, `UUID`, `LocalDate`, `Instant`, and the corresponding assertions. They verify **value object logic** but do not yet prove that Spring Data Cassandra maps the key components properly.

### 9.2. Integration Tests Reading/Writing Cassandra

Create the `events_by_user_day` keyspace/table using the declared schema on a real Cassandra instance in a test or equivalent environment. Then:

1. Construct an `EventKey` with a millisecond-normalized timestamp.
2. Save the entity via the repository or `CassandraTemplate`.
3. Read it back with `findById(key)`; verify `equals` and `hashCode` of the key before and after reading.
4. Query directly via CQL using all key components to verify `PARTITIONED`/`CLUSTERED` mapping, `ordinal`, and column names.
5. Write a second event with the same partition key but a different `event_id`; verify both coexist and the two key objects are **not equal**.
6. Test a nanosecond timestamp, observe the conversion round-trip, and apply consistent normalization.
7. Confirm that updating `eventType` neither changes the key nor breaks ID lookups.

Testing with a **mock repository** cannot validate constructor binding, Cassandra codecs, timestamp precision, column mapping, or upsert behavior. That is why integration tests are essential for composite key structures.

### 9.3. Quick Verification Table

| Scenario | Expected Result |
| --- | --- |
| Two distinct instances with identical full key components | `equals == true` and equal `hashCode` |
| One partition key component differs | `equals == false` |
| One clustering column differs | `equals == false` |
| Compared against `null` or another type | `equals == false` |
| Stored in a `HashSet` and queried with an equal-value instance | Found |
| Regular column of entity changes | Key stays unchanged |
| Business key must change | Create new key, handle move and deletion of old row by workflow |
| Saved/read back from Cassandra | Read-back key equals normalized input key |

## 10. Connection to Distributed Data Design

A key object with correct `equals/hashCode` is **not sufficient** to guarantee an efficient Cassandra system. Query-driven table design still requires:

- **Partition key:** ensure enough cardinality/distribution, avoid hot partitions, and prevent unbounded partition growth.
- **Clustering key:** reflect the actual read ordering required, aligned with CQL queries and paging.
- **Consistency:** understand the replica count required by your consistency level and the risk of timeouts or stale/uncertain reads.
- **Key changes:** if a business attribute changes frequently, evaluate whether it belongs in the partition key or whether you should use a lookup table keyed by a stable ID plus separate query tables.
- **Paging:** paging state is bound to a query; keys and sort orders must remain stable for pagination to make sense.
- **Performance:** writing/deleting when moving keys incurs overhead and creates tombstones; an immutable key in Java prevents coding mistakes, not distributed-system costs.

For example, if users frequently change `event_day` or reassign events to another user, placing those attributes in the partition key will cause frequent inserts and deletes. Evaluate the **access pattern** and design appropriate lookup paths instead of trying to "enable setters" on `EventKey`.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Two distinct Java key instances always mean two distinct Cassandra rows." | Two instances with the **exact same full primary key** represent the same row identity |
| "Only comparing the partition key is enough." | **Clustering columns** also contribute to row identity |
| "Implementing `equals` alone is enough; `hashCode` isn't needed." | Both methods must follow a consistent contract for collections to work properly |
| "Java's hash code helps Cassandra pick replicas." | Cassandra computes **partition tokens** using the cluster partitioner, independent of Java `hashCode` |
| "Calling a key setter and then `save` automatically deletes the old row." | A new key writes a new row; the old row must be deleted explicitly |
| "`@Data` is always the best choice for key classes." | Generated setters and extra fields can break immutability or identity semantics |
| "Java records always map cleanly on every Spring Data Cassandra version." | Mapping support must be verified per version with integration tests |
| "Nanosecond `Instant` reads back equal to the original key value." | CQL timestamps store millisecond precision, requiring normalization |
| "Using immutable keys guarantees cross-partition transactions." | Immutability governs Java object behavior; distributed transactions are a separate concern |

## 12. Self-Check Questions

1. In `events_by_user_day`, what are the five primary key components? Which are partition key components and which are clustering key components?
2. Why must two distinct `EventKey` instances with identical values produce the same `hashCode()`?
3. Why must `event_id` not be omitted from `equals()`, even though `event_id` does not participate in partition token calculation?
4. What happens if you change `eventDay` on a key after adding it to a `HashSet`?
5. What are `@PrimaryKeyClass` and `@PrimaryKeyColumn` responsible for, versus what are `equals/hashCode` responsible for?
6. What are the benefits of a `final` class with `final` fields and constructor binding for a key object?
7. When do you need `@PersistenceCreator` or to verify constructor binding for your Spring Data version?
8. Why can `@Data` or adding regular attributes to a key class be dangerous?
9. Why does a key containing an `Instant` need a millisecond normalization rule before storing into a `timestamp` column?
10. Why are both unit tests for value equality and Cassandra integration tests needed?
11. If business logic must change an event's `user_id`, does calling `save` with the new key automatically delete the old row?
12. Which bugs does an immutable Java key help prevent, and which distributed problems does it **not** solve?

**Key takeaway:** treat a key object in Spring Data Cassandra as an **immutable value object**, with `equals()` and `hashCode()` based on the **full primary key**. This keeps Java collections, mapping, and identity logic consistent. Meanwhile, Cassandra continues to store, route, and update rows according to its own partition key, clustering key, and distributed guarantees.
