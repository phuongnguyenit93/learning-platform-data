# Value Mutability and Its Impact on Copying and Dirty Checking in Hibernate

When Hibernate manages an entity, it must determine which attributes changed in order to synchronize data to the database. For simple types like `String` or `BigDecimal`, detection is straightforward: the application typically assigns a **new value** replacing the old one. For `Date`, arrays, lists, maps, or a JSON object that can be modified **in place inside the same instance**, things become more nuanced.

For example:

```java
// Case A: assigning a reference to a new value.
invoice.setDescription("Confirmed");

// Case B: mutating the contents of the already-referenced object.
invoice.getTags().add("urgent");
```

In Case B, the reference held by `tags` may remain the exact same object. If Hibernate stored the original state by holding onto that same reference, any mutation to the live object mutates the "original" as well. Hibernate no longer has an independent baseline to compare against and may **miss the change**.

Consequently, **value mutability (ability to change in place)**, **initial-state copying**, and **dirty checking** are directly connected. Hibernate relies on Java type metadata—specifically the `MutabilityPlan` mechanism—to decide when references can be shared and when an independent copy is required.

This lesson focuses on values mapped as entity attributes in Hibernate/Jakarta Persistence. Distinguish *mutability of a Java value* from *whether an entity or column is allowed to be updated in the database*; the two concepts are related yet distinct.

## 1. How Do Mutable and Immutable Values Differ?

### 1.1. Immutable Value: State Cannot Change After Creation

An **immutable** value permits no observable state changes after construction. To represent different content, the application creates or obtains another value object.

```java
String oldName = "draft";
String newName = oldName.toUpperCase();

// oldName is still "draft".
// newName is "DRAFT".
```

Types commonly regarded as immutable:

- `String`, `UUID`, and numeric wrappers such as `Integer` and `Long`.
- `BigInteger` and `BigDecimal`; operations return new instances.
- Core `java.time` types such as `Instant`, `LocalDate`, and `LocalDateTime`.
- Custom value objects containing only immutable components and exposing no mutation methods.

**Note:** `final` only prevents reassigning a variable or field; it does not make the referenced object immutable.

```java
final List<String> labels = new ArrayList<>();
labels.add("new"); // The list can still be modified.
```

### 1.2. Mutable Value: Same Object, Changing Internal State

A **mutable** value can change its contents while keeping the same reference:

```java
Date scheduledAt = new Date();
Date sameObject = scheduledAt;

scheduledAt.setTime(scheduledAt.getTime() + 86_400_000L);

System.out.println(scheduledAt == sameObject); // true
```

Common mutable types:

| Type/Group | In-Place Mutation | Mapping Considerations |
|---|---|---|
| `java.util.Date`, `Calendar` | `setTime(...)`, `add(...)` | Hibernate needs an independent snapshot to compare old vs. new |
| `byte[]`, `char[]`, any array | Updating an element at an index | Copying the reference is not enough; arrays of mutable elements also require copying elements |
| `ArrayList`, `HashMap` | `add`, `put`, `remove` | Distinguish basic JSON/converter values from Hibernate-managed persistent collections |
| POJOs with setters | Changing fields on the same instance | Equality, deep copy, and mutability metadata must align |
| Objects with nested mutable fields | `getAddress().setCity(...)` | A shallow copy may still share child objects |

Making a class **look immutable** by omitting setters is not enough if getters expose a mutable `List`, `Map`, or array.

### 1.3. Value Mutability Does Not Equal Entity Updatability

Two separate decisions:

1. **Can the Java value be mutated in place?** This concerns the Java type's mutability and how Hibernate copies/compares it.
2. **May Hibernate update the column or entity?** This concerns mapping rules like `@Immutable`, `@Column(updatable = false)`, or business policies.

For example, an immutable `String` can still be an *updatable* attribute:

```java
@Column(name = "display_name")
private String displayName;

public void rename(String newName) {
    this.displayName = newName;
}
```

Conversely, a mutable `Map` mapped as "non-updatable" can still be mutated in memory by Java code. In that case, the in-memory object and database state can diverge noticeably even though Hibernate emits no SQL update.

## 2. Dirty Checking Needs an Original State for Comparison

When an entity becomes **managed**, Hibernate tracks the state needed to determine which fields changed. In snapshot-based dirty checking, Hibernate compares **current values** against **previous values** at flush time.

```mermaid
flowchart LR
    A["Load entity from DB"] --> B["Save initial snapshot"]
    B --> C["Application modifies entity"]
    C --> D["flush / dirty checking"]
    D --> E{"Current state differs<br/>from snapshot?"}
    E -- "Yes" --> F["Schedule UPDATE<br/>per mapping"]
    E -- "No" --> G["No UPDATE needed<br/>for this attribute"]
```

Example with an immutable value:

```java
Invoice invoice = entityManager.find(Invoice.class, id);

// Assume initial description is "DRAFT".
invoice.setDescription("APPROVED");

entityManager.flush();
```

Hibernate compares `"DRAFT"` with `"APPROVED"`. Since `String` cannot be mutated in place, a reference to the old value safely serves as the snapshot.

Example with a mutable value:

```java
Invoice invoice = entityManager.find(Invoice.class, id);

Date expectedAt = invoice.getExpectedAt();
expectedAt.setTime(expectedAt.getTime() + 86_400_000L);

entityManager.flush();
```

The `expectedAt` attribute still points to the same `Date` instance. To detect content changes, Hibernate needs an independent snapshot and a compatible equality strategy. Otherwise, comparison sees the exact same object on both sides and misses the edit.

### 2.1. Why Can Sharing References in Snapshots Fail?

Suppose Hibernate stores state by simply copying the reference:

```java
List<String> current = new ArrayList<>(List.of("A"));
List<String> snapshot = current; // Alias only, not copied.

current.add("B");

System.out.println(snapshot); // [A, B]
System.out.println(snapshot.equals(current)); // true
```

The "original" was mutated alongside `current`. This is **aliasing**: two variables pointing to one object. Comparing `snapshot` and `current` can no longer tell what the state originally was.

You must copy independently to detect in-place edits:

```java
List<String> current = new ArrayList<>(List.of("A"));
List<String> snapshot = new ArrayList<>(current);

current.add("B");

System.out.println(snapshot); // [A]
System.out.println(snapshot.equals(current)); // false
```

Because list elements here are immutable `String`s, copying the list suffices; if elements are mutable objects, `new ArrayList<>(current)` copies only **the list structure**, not the inner objects.

### 2.2. When Does Dirty Checking Happen?

Hibernate normally evaluates changes when a `flush` is needed, such as before commit or at points dictated by flush mode. Calling `persist`, `setX`, or mutating a child object does not immediately issue a SQL update.

```java
@Transactional
public void changeDescription(Long id) {
    Invoice invoice = entityManager.find(Invoice.class, id);
    invoice.setDescription("Approved");

    // An UPDATE has not necessarily fired on this line yet.
    // At flush, Hibernate decides whether an UPDATE is needed.
}
```

`flush` is not `commit`. Hibernate may already have sent `UPDATE`, yet the transaction can still roll back. For detached entities, the current persistence context's dirty checking does not automatically track edits on detached objects.

## 3. How Do Shallow Copy and Deep Copy Differ?

### 3.1. Shallow Copy: Copies the Outer Shell While Sharing Child Objects

```java
final class NotificationOptions {
    private final List<String> channels;

    NotificationOptions(List<String> channels) {
        this.channels = channels;
    }

    List<String> getChannels() {
        return channels;
    }
}

NotificationOptions source =
    new NotificationOptions(new ArrayList<>(List.of("EMAIL")));

NotificationOptions shallow =
    new NotificationOptions(source.getChannels());

source.getChannels().add("SMS");

// Both NotificationOptions still share the same List.
System.out.println(shallow.getChannels()); // [EMAIL, SMS]
```

A snapshot like this breaks if the nested collection continues to be mutated.

### 3.2. Deep Copy: Copies All Mutable State Requiring Isolation

```java
final class NotificationOptions {
    private final List<String> channels;

    NotificationOptions(List<String> channels) {
        this.channels = new ArrayList<>(channels);
    }

    NotificationOptions(NotificationOptions source) {
        this(source.channels);
    }

    List<String> getChannels() {
        return channels;
    }
}

NotificationOptions current =
    new NotificationOptions(List.of("EMAIL"));
NotificationOptions snapshot =
    new NotificationOptions(current);

current.getChannels().add("SMS");

// snapshot still contains only EMAIL.
```

Since list elements are immutable `String`s, creating `new ArrayList<>(source.channels)` isolates the mutable parts in this example.

For nested structures like `Map<String, List<Address>>`, copy each `List` and each mutable `Address` inside. **Deep copy does not mean merely calling `clone()`**: a default `clone()` or superficial copy constructor can still share child objects.

### 3.3. Deep Copy Is Not Serialization by Default

Some applications use JSON round-tripping or Java serialization to copy objects. While functional, this often burns CPU and memory, fails to preserve all runtime types, or introduces safety issues with special models. For domain objects with known structures, explicit copy constructors or deep-copy methods are usually easier to control.

Furthermore, deep-copy correctness depends on **observable value** semantics. If an object caches a recomputable derived value, that cache might not need copying; however, all fields participating in comparisons and persistence must be independently copied.

## 4. MutabilityPlan in Hibernate's Type System

Hibernate's type system goes beyond Java class names. In Hibernate 6, notable concepts include:

- **`JavaType<T>`** describes how Hibernate understands a Java value, including equality checks and related conversions.
- **`JdbcType`** describes how the value is bound and extracted over JDBC, tied to SQL representation.
- **`MutabilityPlan<T>`** describes whether the value is mutable, how to deep copy it, and how to prepare/reconstruct state for mechanisms like caching.
- **Attribute mapping** connects the Java property to SQL columns, converters, or persistent structures.

```mermaid
flowchart TD
    A["Entity attribute"] --> B["Hibernate JavaType"]
    B --> C["Value comparison<br/>and dirty checking"]
    B --> D["MutabilityPlan"]
    D --> E["isMutable"]
    D --> F["deepCopy"]
    D --> G["disassemble / assemble"]
    A --> H["JdbcType / Converter"]
    H --> I[("SQL column")]
```

The goal is not for Hibernate to call `deepCopy` unconditionally on every type, but to apply **a copying and tracking strategy matched to actual mutability**.

### 4.1. Key Roles of MutabilityPlan

| Operation | What Mutability Tells Hibernate |
|---|---|
| Creating dirty-checking snapshots | Can references be shared safely, or is an independent copy required? |
| Comparing on flush | Do current and original values match in persisted content? |
| Second-level cache | How must state be disassembled/copied so cached entries aren't mutated through shared references? |
| Passing state through internal steps | Can the instance be reused, or must a copy prevent aliasing? |
| Memory/CPU optimization | Immutable values avoid unnecessary deep copies of nonexistent mutable structures |

Representative methods on the `MutabilityPlan<T>` interface include:

```java
boolean isMutable();
T deepCopy(T value);

// Convert to a serializable form and reconstruct
// when working with caching mechanisms, per Hibernate API.
Serializable disassemble(T value, SharedSessionContract session);
T assemble(Serializable cached, SharedSessionContract session);
```

These signatures illustrate Hibernate 6; internal API names/parameters can vary across major releases. When implementing a custom plan, use **the exact interface from your running Hibernate version**.

- `isMutable() == false`: the value is declared immutable; Hibernate can skip copying.
- `isMutable() == true`: the value can change in place, requiring an independent copy strategy.
- `deepCopy`: copies the Java state.
- `disassemble/assemble`: produces and restores a suitable representation when passing values across cache/copy boundaries; never return a mutable reference still used by application code.

### 4.2. Why Can Declaring Mutability Incorrectly Break Dirty Checking?

Suppose a custom `Preferences` type holds a mutable `List` yet is declared immutable:

```text
Value on load:        Preferences(channels=[EMAIL])
Stored snapshot:      same reference as Preferences
App mutates in place: Preferences(channels=[EMAIL,SMS])
Snapshot sees:        Preferences(channels=[EMAIL,SMS])
Comparison:           appears unchanged
```

Potential consequences:

1. No SQL `UPDATE` is emitted even though the Java object changed.
2. The managed object and database state fall out of sync.
3. Cache entries risk aliasing corruption if cache copying fails.
4. A subsequent reload reverts to the old data, making the bug look like "Hibernate lost my update."

Conversely, marking a genuinely immutable object as mutable forces Hibernate to copy unnecessarily, wasting allocations and CPU—especially when loading many entities.

## 5. Simple Examples: Immutable Types, Mutable Types, and Copies

### 5.1. String, BigDecimal, and java.time: Usually No Deep Copy Needed

```java
String title = "Pending";
String oldTitle = title;

title = "Accepted"; // Reassigns reference.
System.out.println(oldTitle); // Pending

BigDecimal amount = new BigDecimal("10.00");
BigDecimal oldAmount = amount;

amount = amount.add(new BigDecimal("2.50"));
// oldAmount is still 10.00.

Instant now = Instant.now();
Instant tomorrow = now.plus(1, ChronoUnit.DAYS);
// now is unchanged.
```

A snapshot can retain the reference to the old value because these instances cannot be mutated internally. Hibernate still applies equality rules matching the mapped Java type, yet **does not need deep copies merely to prevent in-place edits**.

### 5.2. java.util.Date Is Mutable

```java
Date original = new Date();

Date wrongSnapshot = original; // Shares reference.
Date correctSnapshot = new Date(original.getTime());

original.setTime(original.getTime() + 1000L);

System.out.println(wrongSnapshot.equals(original)); // true
System.out.println(correctSnapshot.equals(original)); // false
```

Hibernate provides built-in mutability support for standard types, so applications rarely write plans for `Date`. Still, this snippet illustrates why mutable types need independent snapshots. In new designs, `java.time.Instant` is typically cleaner than `Date` when modeling an immutable point in time.

### 5.3. Byte Arrays Are Mutable Even When the Field Reference Does Not Change

```java
byte[] data = {1, 2, 3};
byte[] snapshot = data.clone();

data[0] = 9;

System.out.println(Arrays.equals(data, snapshot)); // false
```

For `byte[]`, cloning a primitive array creates independent data. For `Person[]`, `clone()` copies only the array of references; each mutable `Person` inside remains shared by both arrays.

In Hibernate, types like `byte[]` already have built-in descriptor handling. Issues mainly arise when building custom converters/types or misdeclaring mutability on complex structures.

## 6. Immutable Value Objects: A Design That Works Cleanly with Hibernate

When a value can be treated as **an immutable unit**, omit public setters and replace the entire value on change. Example `Address` used as an embeddable:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.util.Objects;

@Embeddable
public class Address {
    @Column(name = "street")
    private String street;

    @Column(name = "city")
    private String city;

    protected Address() {
        // Hibernate/JPA requires an appropriate constructor.
    }

    public Address(String street, String city) {
        this.street = Objects.requireNonNull(street);
        this.city = Objects.requireNonNull(city);
    }

    public String getStreet() { return street; }
    public String getCity() { return city; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Address address)) return false;
        return Objects.equals(street, address.street)
            && Objects.equals(city, address.city);
    }

    @Override
    public int hashCode() {
        return Objects.hash(street, city);
    }
}
```

Entity usage:

```java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    private Long id;

    @Embedded
    private Address address;

    public void moveTo(String street, String city) {
        address = new Address(street, city);
    }
}
```

Business code calls `moveTo`, constructing a new `Address`. Having no setters on `Address` prevents internal mutation and makes reasoning about dirty checking straightforward.

Details to keep accurate:

- `@Embeddable` is mapped via component/value semantics, distinct from an arbitrary basic JSON object.
- In this example, `Address` is **designed to be used as an immutable value by application code**, while Hibernate assigning fields during hydration remains part of ORM mechanics.
- `equals` and `hashCode` should reflect value state rather than falling back to reference equality.
- If an `Address` field later becomes a mutable `List` exposed directly by a getter, the original immutability guarantee breaks.
- For multi-part domain objects, choose between embeddables, basic JSON mapping, or separate related entities depending on data and query needs.

**Not every value object should be annotated with `@Immutable`.** Immutability in Java code and Hibernate's property-update policy are two separate things. Here, the application still wants address columns updated whenever a new `Address` is assigned.

## 7. Mutable Basic Values: Custom JSON and MutabilityPlan

A JSON column is a classic case: on the Java side it is an object with mutable lists/maps; on the SQL side it is one column holding the entire JSON document. Without proper copying and equality, Hibernate can miss updates or emit unnecessary ones.

Suppose PostgreSQL has the table:

```sql
CREATE TABLE user_profiles (
    id BIGINT PRIMARY KEY,
    preferences JSONB NOT NULL
);
```

The application maps a POJO to the `preferences` column. The example uses Hibernate 6 with a JSON mapper configured on the classpath.

### 7.1. A Truly Mutable Java Value Type

```java
import java.io.Serializable;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class NotificationPreferences implements Serializable {
    private List<String> channels = new ArrayList<>();

    public NotificationPreferences() {}

    public NotificationPreferences(
            NotificationPreferences source) {
        this.channels = new ArrayList<>(source.channels);
    }

    public List<String> getChannels() {
        return channels;
    }

    public void setChannels(List<String> channels) {
        this.channels = new ArrayList<>(channels);
    }

    public void addChannel(String channel) {
        channels.add(Objects.requireNonNull(channel));
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof NotificationPreferences p)) {
            return false;
        }
        return Objects.equals(channels, p.channels);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(channels);
    }
}
```

`getChannels()` returns the mutable list directly, making this value **mutable**. The copy constructor allocates a new list; because elements are immutable `String`s, that copy suffices for this structure. Equality compares list contents rather than `NotificationPreferences` object identity.

### 7.2. Declaring a Custom Mutability Plan

Hibernate 6 provides `org.hibernate.type.descriptor.java.MutabilityPlan`. When you need explicit control over how a custom basic value is snapshotted/copied, implement a plan:

```java
import java.io.Serializable;
import org.hibernate.SharedSessionContract;
import org.hibernate.type.descriptor.java.MutabilityPlan;

public final class NotificationPreferencesPlan
        implements MutabilityPlan<NotificationPreferences> {

    @Override
    public boolean isMutable() {
        return true;
    }

    @Override
    public NotificationPreferences deepCopy(
            NotificationPreferences value) {
        return value == null
            ? null
            : new NotificationPreferences(value);
    }

    @Override
    public Serializable disassemble(
            NotificationPreferences value,
            SharedSessionContract session) {
        return deepCopy(value);
    }

    @Override
    public NotificationPreferences assemble(
            Serializable cached,
            SharedSessionContract session) {
        return deepCopy((NotificationPreferences) cached);
    }
}
```

In this example:

- The plan declares the value can mutate in place.
- `deepCopy` avoids sharing the list between original and live instances.
- `disassemble` returns a serializable object isolated from the live value.
- `assemble` creates an isolated copy from cached data.
- This code targets Hibernate 6 APIs; for other versions, check interface signatures and serialization/cache rules.

For multi-level values, the copy constructor must copy **every mutable state affecting data**. A plan marked mutable whose `deepCopy` returns the input unchanged still corrupts snapshots.

### 7.3. Attaching MutabilityPlan to a JSON Attribute

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.annotations.Mutability;
import org.hibernate.type.SqlTypes;

@Entity
@Table(name = "user_profiles")
public class UserProfile {
    @Id
    private Long id;

    @JdbcTypeCode(SqlTypes.JSON)
    @Mutability(NotificationPreferencesPlan.class)
    @Column(name = "preferences",
            nullable = false,
            columnDefinition = "jsonb")
    private NotificationPreferences preferences;

    protected UserProfile() {}

    public NotificationPreferences getPreferences() {
        return preferences;
    }

    public void setPreferences(
            NotificationPreferences preferences) {
        this.preferences = preferences;
    }
}
```

`@JdbcTypeCode(SqlTypes.JSON)` asks Hibernate to use JSON mapping. `columnDefinition = "jsonb"` is a PostgreSQL-specific example; switching DBMSs requires adjusting SQL type and mapping. Hibernate requires a JSON serialization/deserialization mechanism such as a supported JSON mapper on the classpath.

`@Mutability(NotificationPreferencesPlan.class)` gives Hibernate explicit guidance on the Java value's mutability. Mapping this attribute as a basic value in one JSON column **differs** from a `@OneToMany` collection where Hibernate tracks individual elements.

Transactional usage example:

```java
@Transactional
public void enableSms(Long profileId) {
    UserProfile profile =
        entityManager.find(UserProfile.class, profileId);

    profile.getPreferences().addChannel("SMS");

    // At flush, Hibernate needs to detect the JSON value changed
    // even though the preferences reference did not change.
}
```

When snapshots are properly deep-copied and compared by content, list mutations are detected so Hibernate writes the new JSON value. Concerns like duplicate elements, valid channel names, and authorization remain the application's responsibility.

**Important:** for standard JSON types, Hibernate may already supply an appropriate default mutability plan. Custom `@Mutability` is useful when clarifying or fixing handling for a specific custom type or converter; you do not necessarily need a custom plan for every JSON field.

## 8. How Does AttributeConverter Affect Mutability?

JPA `AttributeConverter<X, Y>` converts between a Java attribute type `X` and a database/JDBC representation type `Y`. For example, a custom value object can be stored as a string, JSON, or a primitive code.

```java
@Converter
public class ColorCodeConverter
        implements AttributeConverter<ColorCode, String> {

    @Override
    public String convertToDatabaseColumn(ColorCode color) {
        return color == null ? null : color.toHex();
    }

    @Override
    public ColorCode convertToEntityAttribute(String stored) {
        return stored == null ? null : ColorCode.fromHex(stored);
    }
}
```

A converter defines **how representations transform**, without proving whether the Java value is immutable or mutable. If `ColorCode` is immutable and the converter returns immutable objects, an immutable plan fits. If a converter returns a POJO containing a mutable `Map`, Hibernate's snapshot/deep-copy requirements differ.

Keep three responsibilities distinct:

| Component | Question It Answers |
|---|---|
| `AttributeConverter` | How are Java values converted to database values and back? |
| `JavaType` equality | Do two values have equal content for mapping purposes? |
| `MutabilityPlan` | Can references be shared; if not, how are deep copies and cache entries handled? |

Never assume "because it serializes to an immutable `String`, the Java attribute is immutable": Hibernate may still manage a mutable object before the converter turns it into a `String`.

For converters or custom types, verify how your running Hibernate version infers mutability. When necessary, use `@Mutability`/`@Immutable` at the proper scope to state intent explicitly and test behavior against the actual mapping.

## 9. @Immutable and @Mutability: Two Goals to Keep Separate

### 9.1. `@Immutable` on an Entity

Hibernate provides `org.hibernate.annotations.Immutable`:

```java
import org.hibernate.annotations.Immutable;

@Entity
@Immutable
@Table(name = "exchange_rate_snapshots")
public class ExchangeRateSnapshot {
    @Id
    private Long id;

    @Column(name = "base_currency")
    private String baseCurrency;

    @Column(name = "quote_currency")
    private String quoteCurrency;

    @Column(name = "rate")
    private BigDecimal rate;

    protected ExchangeRateSnapshot() {}
}
```

An entity marked immutable is treated by Hibernate as read-only for state updates: modifying Java fields on a managed instance **does not cause Hibernate to emit corresponding `UPDATE`s**. Hibernate can skip dirty-checking/snapshot work for immutable entities.

This fits data considered unchanging after creation, such as historical exchange-rate snapshots. However, `@Immutable` does not stop Java callers from invoking setters or mutating objects in RAM. If public setters exist, the application may observe local state that differs from database state. Design the domain API accordingly to prevent misleading mutations.

Nor does `@Immutable` **replace DB `UPDATE` privileges**: other processes or native SQL can still modify the table if permitted. Enforce "never changes" policies at the appropriate layer when it is a critical invariant.

### 9.2. `@Immutable` on an Attribute

```java
@Entity
class CatalogItem {
    @Id
    private Long id;

    @Immutable
    @Column(name = "source_code")
    private String sourceCode;

    @Column(name = "description")
    private String description;
}
```

Here the entity can still update `description`, while `sourceCode` is declared exempt from update tracking in Hibernate's mapping. `sourceCode` is already an immutable Java `String`, yet `@Immutable` further states that **this attribute is not managed as an updatable field**.

If code assigns a new `sourceCode`, do not expect Hibernate to persist it. If the goal is simply omitting the column from SQL updates, `@Column(updatable = false)` can also be used, though dirty-checking/snapshot semantics are not necessarily identical to `@Immutable`.

### 9.3. `@Immutable` on Persistent Collections

An ORM-managed collection such as `@OneToMany` or `@ElementCollection` has a different lifecycle from a `List` serialized into **a single JSON column**. Hibernate enforces specific rules on immutable persistent collections; attempting to modify a collection marked immutable can throw exceptions at flush time.

Do not mechanically apply statements about basic-value `@Immutable` to persistent collections. Inspect the exact mapping and how Hibernate manages the collection.

### 9.4. `@Mutability` Is Not a Command to "Allow UPDATEs"

`@Mutability(SomePlan.class)` declares the copying/mutability strategy of the **Java value** so Hibernate handles it accurately. It does not replace:

- `@Column(updatable = false)` to exclude a column from SQL `UPDATE`s.
- `@Immutable` on an entity or attribute to change update-tracking policy.
- Application validation, domain rules, and permissions.
- Database constraints or triggers.

Specifically, a mutable value does not mean callers should freely mutate every field inside it.

## 10. Snapshot-Based Dirty Checking vs. Bytecode Enhancement

Hibernate can detect changes using different strategies. Two commonly referenced approaches are:

1. **Snapshot/diff-based dirty checking**: compares current entity state with stored snapshots. For mutable basic values, snapshot deep copies and equality are crucial.
2. **Inline dirty tracking via bytecode enhancement**: when enabled and applied, Hibernate instruments entities to mark attributes dirty at field assignment/tracked points.

Do not assume enabling enhancement automatically handles **every mutation inside mutable objects**.

```java
// Field assignment:
profile.setPreferences(newPreferences);

// Mutation inside an existing object:
profile.getPreferences().addChannel("EMAIL");
```

These two operations look different at entity bytecode level: the second **does not reassign the `preferences` field**, instead mutating a list inside the object. Whether changes are detected depends on how Hibernate handles mutable types, snapshots, tracking mode, and specific mappings. Therefore:

- Never mark a mutable object immutable just for speed.
- Never assume bytecode enhancement catches all nested mutations.
- For complex mutable structures, provide proper `MutabilityPlan`/`JavaType` metadata or design immutable values and replace on change.
- Verify behavior by observing SQL and reloaded state after flush/clear against the target DB.

Dirty-tracking optimizations only make sense when they **never compromise data correctness**.

## 11. Equality Is the Other Half of the Story

Deep copying gives Hibernate an independent snapshot; yet to decide whether something is dirty, it also needs to know **whether two values are equal**.

Consider the POJO:

```java
public final class Threshold {
    private final int minimum;

    public Threshold(int minimum) {
        this.minimum = minimum;
    }

    public int getMinimum() {
        return minimum;
    }
}
```

If `Threshold` does not override `equals` and `hashCode`, `Object`'s defaults compare by reference. Two instances:

```java
Threshold a = new Threshold(5);
Threshold b = new Threshold(5);

System.out.println(a.equals(b)); // false
```

even though both represent a threshold of 5. With custom value types, reference equality can trigger **false-positive dirty checks** whenever a snapshot is copied into a distinct instance with identical contents.

Conversely, defining `equals` while omitting a persisted field:

```java
// Do not compare only id if the JSON value also
// contains settings that the application needs persisted.
```

can cause **false-negative dirty checks**, because `JavaType` fails to see the modified content. A custom `JavaType` can supply custom equality logic; otherwise, defining consistent `equals`/`hashCode` over **all mapped values** is a vital design step.

### 11.1. Content Equality Does Not Require Comparing Every Field

A value object may hold derived fields or transient caches. Persistence equality should cover the fields representing stored meaning, aligned with the converter/mapping. Recomputable internal caches need not participate in equality, whereas persisted fields must never be omitted.

### 11.2. Avoid Using Mutable Values as HashMap/HashSet Keys

If `hashCode` depends on a mutable field, mutating that field while the object is a key in a `HashMap` or element in a `HashSet` can prevent the collection from finding it.

```java
// A key whose hashCode depends on a mutable list
// can break HashMap invariants when the list changes.
```

This is a general Java collections pitfall independent of Hibernate, though common in domain models. When values serve as keys, prefer immutable designs.

### 11.3. Do Not Blindly Apply Value Equality to Entity Identity

For JPA entities with lifecycles, proxies, and identifier keys, `equals`/`hashCode` design requires separate considerations. This lesson discusses equality of **mapped basic/custom values**, not a rule that entities should base `equals` on all mutable fields.

## 12. Copying for Second-Level Cache and Reference Safety

Hibernate maintains a **persistence context** per `Session`/`EntityManager` and optionally a **second-level cache** when enabled/configured. Mutability matters not only for dirty checking, but also when data crosses cache boundaries.

Suppose a cache holds a direct reference to a mutable `Map`. If Session A mutates that map, Session B could observe **uncommitted/unpersisted changes** if both access the cached instance. A sound caching system must prevent unintended sharing of mutable references.

That is one reason `MutabilityPlan` includes `disassemble` and `assemble` alongside `deepCopy`.

```mermaid
flowchart LR
    A["Managed mutable value"] --> B["disassemble / copy"]
    B --> C[("Cache representation")]
    C --> D["assemble / copy"]
    D --> E["Managed value in another Session"]
```

Do not infer that all second-level cache providers store objects literally like the diagram; serialization formats, cache entry layouts, and transaction strategies differ. The core requirement is that **cached state must stay isolated from uncontrolled mutation of mutable objects**.

If a custom plan returns the original mutable reference from `disassemble`/`assemble`, aliasing bugs can escape across entities and sessions. Conversely, heavy deep copies on huge values can add CPU and memory overhead when reading heavily from cache.

## 13. Performance Cost of Mutability

Compare two scenarios:

| Scenario | Required Work | Consequence |
|---|---|---|
| Immutable value; reference can be reused | Skips deep copy for snapshots per type semantics | Fewer allocations, lower GC pressure |
| Mutable value; snapshot must be isolated | Deep-copies tracked structure | CPU and memory cost proportional to data size |
| Very large value in JSON column | Copies and compares entire object graph | High overhead when loading/flushing many entities |
| Plan misreports mutable or under-copies | Dirty checking may fail | Risk of lost updates or inconsistent caches |
| Plan marks genuinely immutable object immutable | Reduces copy overhead | Beneficial when immutability is genuine |
| Equality too coarse or too sensitive | Misses edits or emits extra `UPDATE`s | Data bugs or elevated write load |

For example, if an entity holds a JSON map with tens of thousands of entries, creating deep-copy snapshots on every load incurs real overhead. That does not mean dropping deep copies—consider design alternatives:

- Redesign large payloads as immutable models and **assign a new instance** on edits, if suitable for the use case.
- Fetch only needed fields via projections/DTOs instead of full entities.
- Move data with independent lifecycles into separate tables/entities when partial queries and updates are common.
- Reassess whether JSON fits; for relational data updated piecemeal frequently, normalized tables often perform better.
- Measure managed entity counts, flush cost, and SQL after verifying correctness.

Never confuse mutability optimization with `@DynamicUpdate`. `@DynamicUpdate` controls how Hibernate builds SQL `UPDATE`s from already-known dirty columns; it **cannot detect** nested mutations if dirty-checking metadata is wrong.

## 14. Passing Values Through Getters/Setters: Preventing Application Aliasing

A custom mutable value can be modified from outside even if no setter is called inside the transaction.

```java
NotificationPreferences preferences =
    new NotificationPreferences();

profile.setPreferences(preferences);

// External code still holds the same reference.
preferences.addChannel("EMAIL");
```

If the entity retains the input reference directly, callers can mutate state "through the back door." This may be intentional, or a source of subtle bugs requiring careful management.

A domain model can apply defensive copying:

```java
public void setPreferences(
        NotificationPreferences preferences) {
    this.preferences = preferences == null
        ? null
        : new NotificationPreferences(preferences);
}

public NotificationPreferences getPreferences() {
    return preferences == null
        ? null
        : new NotificationPreferences(preferences);
}
```

This prevents leaking mutable references, though it requires updating how callers mutate values:

```java
// getPreferences() returns a copy, so mutating it
// does not change the entity:
profile.getPreferences().addChannel("SMS");

// To update, the caller must set the new copy back:
NotificationPreferences updated = profile.getPreferences();
updated.addChannel("SMS");
profile.setPreferences(updated);
```

This is a design trade-off: **defensive copies preserve ownership boundaries**, at the cost of extra copying and explicit setter updates. For entities using lazy loading or custom enhancement, getters/setters must also remain compatible with Hibernate's access strategy.

When a value object is genuinely immutable from the start, both getters and setters are simpler because references can be shared safely.

## 15. Tracing Dirty State Across a Transaction

Consider an entity:

```java
@Entity
@Table(name = "appointment_records")
class AppointmentRecord {
    @Id
    private Long id;

    @Temporal(TemporalType.TIMESTAMP)
    @Column(name = "scheduled_at")
    private Date scheduledAt;

    @Column(name = "note")
    private String note;

    public Date getScheduledAt() { return scheduledAt; }
    public String getNote() { return note; }

    public void setNote(String note) {
        this.note = note;
    }
}
```

Inside a transaction:

```java
AppointmentRecord record =
    entityManager.find(AppointmentRecord.class, id);

// 1. Immutable String: replace value.
record.setNote("Notify guest 10 minutes early");

// 2. Mutable Date: mutate internal state.
Date scheduled = record.getScheduledAt();
scheduled.setTime(scheduled.getTime() + 3_600_000L);

// 3. SQL may be generated at flush.
entityManager.flush();
```

For built-in Java types supported by Hibernate, the provider tracks changes according to the mapping. To observe this, enable SQL logging in development:

```properties
logging.level.org.hibernate.SQL=DEBUG
```

In Spring Boot, this is the standard logger for Hibernate SQL. Do not expect SQL logs immediately on setter calls: Hibernate usually generates SQL at flush time. Never enable parameter bind logging containing personal data in production without strict controls.

Now consider a custom mutable type whose copy method is implemented incorrectly:

```java
// BUG example: returning the same reference.
@Override
public NotificationPreferences deepCopy(
        NotificationPreferences value) {
    return value;
}
```

The method compiles cleanly, yet returning the original reference leaves the snapshot tied to the live object. This is a semantic bug rather than a syntax error. When JSON changes fail to persist after in-place mutations, check for this bug before blaming transaction management.

### 15.1. What If a Value Changed Yet Hibernate Emits No UPDATE?

Possible causes vary:

1. The entity is not managed, or code modified a DTO instead of the entity.
2. No transaction is active, or flush did not occur as expected.
3. The attribute is marked read-only/`@Immutable` or `updatable=false`.
4. A mutable value was declared immutable, or `deepCopy` shared the reference.
5. `equals` does not cover the modified field.
6. Inline dirty tracking missed a nested mutation under the active mapping.
7. Bulk queries or native SQL caused managed state and database state to diverge.
8. An error occurred after flush and the transaction rolled back.

Do not "fix" this by calling `save` repeatedly without finding the root cause. First inspect managed state, mappings, SQL logs, and reloaded database values.

### 15.2. What If Hibernate Emits UPDATEs Even When Content Did Not Change?

Possible causes:

- A custom value lacks content-based equality, so each copied snapshot is a different instance failing reference equality.
- A converter/`JavaType` reports two values differ even though their DB representations match.
- A setter assigns a new value flagged dirty by tracking.
- Another entity mechanism or timestamp update triggers the SQL.
- Configuration and lifecycle hooks trigger SQL beyond that single field.

Inspect equality/`MutabilityPlan` and related mappings. Base performance tuning on actual SQL and data requirements, not just setter call counts.

## 16. Common Misconceptions to Avoid

### "Marking a class `final` tells Hibernate the value is immutable"

`final` on a class prevents subclassing; `final` on a field prevents reassigning the field. If the object holds a mutable `List` or array, its state can still change. Immutability must hold across the entire object graph.

### "A shallow copy is always good enough"

Copying a `List<String>` suffices because `String` is immutable, yet copying a `List<MutableAddress>` does not isolate the `MutableAddress` elements. Check nested elements too.

### "For values in a JSON column, Hibernate always compares JSON strings"

How Java values are compared depends on `JavaType`, converters, and `MutabilityPlan`; do not assume Hibernate serializes values to JSON and compares strings after every setter. For custom mutable POJOs, your equality and copying design governs dirty checking.

### "`@Immutable` is a safe speedup for rarely changed fields"

If code can still mutate the field, marking it immutable can silently drop valid updates. Use it only when immutability is genuine and reflected in the domain API.

### "Bytecode enhancement catches all mutations inside nested objects"

An entity field is not reassigned when callers execute `getPreferences().getChannels().add(...)`. Never assume field-assignment tracking catches every nested mutation inside a mutable graph; verify the active tracking mechanism and mutability plan.

### "No UPDATE means memory state matches the DB"

Hibernate may skip updates because the entity is marked immutable, changes went undetected, the transaction rolled back, or the property is non-updatable. To confirm actual persistence, verify the transaction and reload from the database.

### "`@Column(updatable = false)` and a mutability plan are the same"

`updatable=false` controls whether Hibernate includes the column in mapped SQL updates. A mutability plan describes the nature and copying of the Java value. They operate at different layers.

### "The second-level cache solves aliasing for custom mutable values automatically"

Cache providers copy or serialize in different ways, yet custom types must still supply proper `disassemble`/`assemble` implementations. Never return shared mutable references from a plan.

## 17. Choosing a Strategy for a New Value

When adding a Java type to an entity, answer in sequence:

| Question | If the Answer Is... | Design Direction |
|---|---|---|
| Can the value's state change within the same object? | No | Immutable value; references can be shared safely for snapshots |
| Does the value contain mutable child objects? | Yes | Define how deep copying must go, or refactor to immutable value |
| Can the attribute be updated in the DB? | No | Consider read-only/`@Immutable` mapping at the right scope |
| Does Hibernate have a built-in `JavaType`/`MutabilityPlan`? | Yes | Prefer built-in support; avoid redundant custom plans |
| Is a custom value mapped to one column via converter/JSON? | Yes | Verify equality, mutability inference, and copy behavior |
| Are in-place mutations permitted by the domain API? | Yes | Ensure dirty checking genuinely sees nested changes |
| Is the value cached? | Yes | Ensure `disassemble`/`assemble` never share mutable state |
| Is the payload large and frequently updated? | Yes | Measure copy overhead; consider splitting the model or replace-on-write |

A widely effective design pattern is **making value objects as immutable as practical** and replacing the entire value when changes occur. When mutability is warranted by ergonomics, payload size, or accumulative structures, make sure copying plans and equality are exact.

## 18. Conclusion

**Mutability determines whether Hibernate can safely retain an old reference or must allocate an independent copy.** Dirty checking compares live state against baseline state; if a mutable object and its snapshot share a reference, in-place changes go undetected. If equality misrepresents content, Hibernate either drops updates or sends redundant SQL updates.

In Hibernate, `JavaType`, `MutabilityPlan`, attribute mappings, and tracking strategies work together to manage this. Built-in types usually come with suitable policies. For custom POJOs, JSON, converters, and mutable object graphs, applications must design **deep copying, equality, and ownership** around actual data behavior. `@Immutable` and `@Column(updatable=false)` govern write policies rather than making a Java object immutable.

Understanding the chain **load entity → retain snapshot → Java mutates value → compare at flush → SQL update** helps you write sound mappings, prevent lost updates, avoid cache state leaks, and control copying overhead in Hibernate applications.

### Versioned References

- [Hibernate ORM User Guide](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html) — sections on basic type mapping, mutability, bytecode enhancement, and dirty checking.
- [Hibernate ORM Javadocs](https://docs.jboss.org/hibernate/orm/current/javadocs/) — look up `org.hibernate.annotations.Mutability`, `Immutable`, and `org.hibernate.type.descriptor.java.MutabilityPlan`.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — entity lifecycles, managed/detached states, flushing, and attribute converters.

When implementing custom types or custom mutability plans, verify exact API signatures, JSON mapping capabilities, and your project's specific Hibernate Core version rather than assuming identical behavior across releases.
