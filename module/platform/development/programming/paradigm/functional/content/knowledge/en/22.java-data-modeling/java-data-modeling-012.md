# Converting Between Immutable Models and Mutable Library Objects

In Java, many libraries and frameworks provide **mutable** objects: JavaBeans with setters, ORM entities, `java.util.Date`, `Calendar`, `ArrayList`, arrays, `ByteBuffer`, or objects returned by external APIs. Meanwhile, functional-style application cores prefer working with **stable values** that can be passed across functions, compared, and composed without worrying about outside code mutating data behind the scenes.

The friction appears at **boundaries**: we receive a mutable object from a library, build our immutable model, and may later need to convert results back into mutable objects to call library APIs. Simply assigning references or wrapping a list in an "unmodifiable" wrapper still lets external edits leak through. Copying everything blindly wastes memory, CPU, and maintainability.

This lesson belongs to the **Java Data Modeling** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal is understanding **bidirectional** conversion between models, clarifying data **ownership**, avoiding uncontrolled sharing of mutable references, upholding business invariants, and placing I/O at proper boundaries. This concretely applies immutable data, pure functions, composition, and side-effect management.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **immutable objects**, **unmodifiable views**, **shallow structural copies**, and **domain-scoped deep copies**.
2. Identify **aliasing** bugs: two references pointing to the same mutable object.
3. Determine data ownership when passing objects across APIs or architectural layers.
4. Convert `Date` to `Instant`, lists of `LegacyLine` to lists of `OrderLine` values, and vice versa.
5. Use `record`, `List.copyOf`, and validating constructors to keep the application core immutable.
6. Explain why `record`, `final`, and `Collections.unmodifiableList` **do not automatically provide deep immutability**.
7. Design adapters/mappers between DTOs, ORM entities, or mutable APIs and immutable domain models.
8. Separate input errors, conversion errors, and I/O errors; never assume snapshotting concurrently mutated objects is automatically consistent.
9. Test that mutating objects before or after conversion **does not affect values on the other side**.
10. Weigh copying costs, Java versions, framework compatibility, and necessary complexity.

## 2. Why Do Libraries Still Use Mutable Objects?

Mutable libraries are not simply "bad design." Several APIs rely on mutability for practical reasons:

- **JavaBeans and framework binding:** instantiate an empty object and populate properties from JSON/forms.
- **ORM/JPA:** manage entity identity, dirty checking, lazy loading, and persistence lifecycles.
- **Editable collections:** add/remove elements while assembling a final result.
- **Legacy APIs:** `Date`, `Calendar`, and many pre-Java 8 libraries.
- **Performance or systems integration:** buffers with read/write positions, streams, parsers, builders.
- **Backward compatibility:** APIs adhering to published legacy contracts.

An immutable core and mutable boundaries can coexist cleanly:

```mermaid
flowchart LR
  A["JSON / ORM / mutable library APIs"] -->|"validate + snapshot"| B["Immutable domain model"]
  B --> C["Business transformation functions"]
  C -->|"create fresh mutable copy"| D["DTO / entity / API request"]
  D --> E["Interpreter / I/O-executing library"]
```

**Principle:** you do not need to rewrite every library; establish **conversion boundaries** so business functions operate on data with explicit contracts.

## 3. Three Easily Confused Concepts: `final`, Unmodifiable, and Immutable

These concepts are related, not synonymous.

### `final` Only Prevents Reassigning a Variable or Field

```java
import java.util.ArrayList;
import java.util.List;

final List<String> labels = new ArrayList<>();
labels.add("A"); // Valid.

// labels = new ArrayList<>(); // Invalid: reassigning a final variable.
```

The `labels` variable cannot be pointed to another list, yet **the list object itself remains mutable**.

Likewise, `private final Date createdAt` fixes the reference, while **the `Date` object can still be mutated**.

### An Unmodifiable View Is Not Guaranteed Unchanging

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>();
source.add("A");

List<String> view = Collections.unmodifiableList(source);
source.add("B");

System.out.println(view); // [A, B]
// view.add("C"); // Throws UnsupportedOperationException.
```

`view` blocks callers holding the **view reference** from calling mutating methods; yet code holding `source` can still edit the underlying list. This is a **live unmodifiable view**, not an independent snapshot.

### Immutability Applies to All Observable Data

A truly immutable value never changes meaning after creation. That requires inspecting the **entire reference graph**:

```text
OrderSnapshot
  ├── id: String                 [immutable]
  ├── createdAt: Instant         [immutable]
  └── lines: List<OrderLine>     [unmodifiable structure]
           ├── OrderLine         [immutable fields]
           └── OrderLine         [immutable fields]
```

If the list is merely a live view of a mutable list, or `OrderLine` points to a mutable bean, the model can still change via aliases. **Immutability must hold recursively over observable components.**

## 4. Aliasing: Source of Hard-to-Trace Bugs

**Aliasing** occurs when two references point to the same mutable object.

```java
import java.util.ArrayList;
import java.util.List;

List<String> libraryItems = new ArrayList<>();
libraryItems.add("A");

List<String> domainItems = libraryItems; // Copies reference only.
libraryItems.add("B");

System.out.println(domainItems); // [A, B]
```

Functions using `domainItems` may assume their input never changes, while library code elsewhere continues modifying that list.

A similar bug with `Date`:

```java
import java.util.Date;

Date fromLibrary = new Date(1_700_000_000_000L);
Date inDomain = fromLibrary; // Same object.

fromLibrary.setTime(0L);
System.out.println(inDomain.getTime()); // 0
```

If a function generated a timestamp label from `inDomain`, its value could shift without any direct call on the domain variable.

### Three Ownership Questions

When receiving an object from outside, ask:

1. **Who else holds a reference?** The library, caller, cache, or another thread?
2. **Who has permission to mutate it?** Getters might expose originals; setters might store input references.
3. **Must the value stay stable after conversion?** If yes, take a deep-enough snapshot or enforce an explicit ownership protocol.

No Java rule automatically transfers reference ownership to receivers. `private`, `final`, and `record` solve only part of the problem.

## 5. Copying Strategy Matrix

| Scenario | Approach | What Is Actually Guaranteed |
| --- | --- | --- |
| Receive `List<String>`, need snapshot | `List.copyOf(source)` | Unmodifiable list structure; `String` elements are immutable |
| Receive `List<MutableLine>` | Map each bean to an immutable value, then `List.copyOf` | Both structure and element data are detached from source beans |
| Only block caller mutation via one reference | `Collections.unmodifiableList(source)` | View blocks direct edits; **source can still change** |
| Receive `Date`, need immutable instant | `date.toInstant()` | Immutable instant value; shares no `Date` |
| Send instant to API accepting only `Date` | `Date.from(instant)` | Creates a fresh `Date` for the receiver |
| Receive `byte[]` and preserve contents | `bytes.clone()` | Copy of bytes at clone time |
| Array containing mutable objects | Copy each element semantically | Array `clone()` copies only element references |
| Cyclic graph or meaningful shared identity | Mapper with identity table or specialized logic | Preserves reference relationships per domain needs |
| Managed ORM entity | Map to DTO/value inside appropriate transaction | Keeps entities, proxies, and mutable collections out of core |

**There is no universal `deepCopy` right for every library.** For domain objects, the cleanest approach is usually **converting to explicit value representations** and copying the exact components that need independent ownership.

## 6. Time Boundary: `java.util.Date` and `java.time.Instant`

`Date` is a **mutable** legacy type: `setTime(long)` alters its value. `Instant` in `java.time` (Java 8+) is an immutable value type representing an instant on the timeline.

```java
import java.time.Instant;
import java.util.Date;

Date mutableDate = new Date(1_700_000_000_000L);
Instant stableInstant = mutableDate.toInstant();

mutableDate.setTime(0L);

System.out.println(stableInstant.toEpochMilli());
// 1700000000000: unaffected by mutating Date.
```

Reverse direction:

```java
Instant createdAt = Instant.parse("2024-01-01T00:00:00Z");

Date forLegacyApi = Date.from(createdAt);
forLegacyApi.setTime(0L);

// createdAt still represents 2024-01-01T00:00:00Z.
System.out.println(createdAt);
```

### Do Not Confuse `Instant` with Local Time Zones

`Instant` represents a point in time, **not** a local calendar date/time with a time zone. If business logic says "9:00 AM in Hanoi," apply `ZoneId` and `ZonedDateTime` or `LocalDateTime` + zone when converting to an instant.

```java
import java.time.*;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate appointmentDate = LocalDate.of(2026, 12, 7);
LocalTime appointmentTime = LocalTime.of(9, 0);

Instant appointment = ZonedDateTime
    .of(appointmentDate, appointmentTime, zone)
    .toInstant();
```

This is a **temporal semantics** conversion, not merely a type swap. Agree upfront whether input data represents an absolute instant, calendar date, or local wall-clock time.

### Watch Precision Limits

`Date` stores time at **millisecond** resolution. `Instant` supports nanosecond precision. Converting `Instant → Date → Instant` truncates sub-millisecond fractions. Never promise lossless round-trips if the library type cannot store full precision.

## 7. Collections: Copying Structure Differs from Copying Elements

These two strategies differ fundamentally:

```java
import java.util.*;

List<String> source = new ArrayList<>(Arrays.asList("A", "B"));

List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source); // Java 10+

source.add("C");

System.out.println(view);     // [A, B, C]
System.out.println(snapshot); // [A, B]
```

`List.copyOf` returns an **unmodifiable** list unaffected by subsequent structural changes to `source`. Yet **it does not deep-copy elements**. Some implementations may reuse existing unmodifiable lists; do not rely on reference identity of the returned list.

### When Elements Remain Mutable

```java
import java.util.*;

class MutableTag {
    String label;
    MutableTag(String label) { this.label = label; }
}

List<MutableTag> sourceTags = new ArrayList<>();
MutableTag shared = new MutableTag("A");
sourceTags.add(shared);

List<MutableTag> tags = List.copyOf(sourceTags);

shared.label = "B";
System.out.println(tags.get(0).label); // B
```

`tags`'s structure is unmodifiable, yet **element contents changed**. For an independent snapshot:

```java
import java.util.*;

List<String> tagLabels = new ArrayList<>();
for (MutableTag tag : sourceTags) {
    tagLabels.add(tag.label);
}

List<String> stableLabels = List.copyOf(tagLabels);
// String is immutable; mutating tags no longer affects copied labels.
```

If the domain needs the whole `Tag` object, define a `record Tag(String label)` or dedicated value type, **not merely extracting one field** if other fields matter.

### `List.copyOf` and `null`

`List.copyOf` **rejects `null` elements**; it throws `NullPointerException` if the list contains `null`. If input permits `null`, define an explicit policy: reject, filter, or map to `Optional`/meaningful states. Never silently drop `null`s if absence carries important meaning.

Similarly, `Map.copyOf` and `Set.copyOf` create unmodifiable collections without deep-copying mutable keys or values. If mutating a key alters its `equals`/`hashCode`, `Map` lookups still break even though the map forbids entry additions/removals.

## 8. `record` Does Not Automatically Create Deep Immutability

`record` became standard in **Java 16**. It provides `private final` component fields, constructor, accessors, and component-based `equals`/`hashCode`/`toString`. However, if a component is mutable, the record can still expose mutable data:

```java
import java.util.ArrayList;
import java.util.List;

record UnsafeOrder(List<String> items) {}

List<String> mutable = new ArrayList<>();
mutable.add("A");

UnsafeOrder order = new UnsafeOrder(mutable);
mutable.add("B");

System.out.println(order.items()); // [A, B]
order.items().add("C");            // Mutates directly!
```

The `record` keyword and `final` fields do not protect collections or elements.

### Fixing with a Compact Canonical Constructor

```java
import java.util.List;
import java.util.Objects;

record OrderCodes(List<String> items) {
    OrderCodes {
        items = List.copyOf(Objects.requireNonNull(items, "items"));
    }
}
```

In a **compact** record constructor, Java assigns component values to fields once the body finishes. Reassigning parameter `items` to the snapshot stores an unmodifiable list in the field.

```java
import java.util.ArrayList;
import java.util.List;

List<String> mutable = new ArrayList<>();
mutable.add("A");

OrderCodes safe = new OrderCodes(mutable);
mutable.add("B");

System.out.println(safe.items()); // [A]
// safe.items().add("C"); // UnsupportedOperationException
```

Because `String` is immutable, this model holds for the example's data scope. If components hold `Date` or `MutableTag`, copy or convert those components too; `List.copyOf` alone is insufficient.

### Accessors Can Also Leak Mutable References

```java
import java.util.Date;

record UnsafeTimestamp(Date timestamp) {}

Date date = new Date(1_700_000_000_000L);
UnsafeTimestamp wrapped = new UnsafeTimestamp(date);
wrapped.timestamp().setTime(0L); // Mutates data inside the record.
```

Storing `Instant` is better. When forced to store `Date`, apply **defensive copying on both input and output**, not just one side.

## 9. Two-Way Defensive Copying for APIs Forced to Use `Date`

When `Date` cannot be removed from a public API, guard references in both constructor and getter:

```java
import java.util.Date;
import java.util.Objects;

final class SafeLegacyTimestamp {
    private final Date createdAt;

    SafeLegacyTimestamp(Date createdAt) {
        Objects.requireNonNull(createdAt, "createdAt");
        this.createdAt = new Date(createdAt.getTime()); // Copy on input.
    }

    Date getCreatedAt() {
        return new Date(createdAt.getTime());           // Copy on output.
    }
}
```

Verification:

```java
Date source = new Date(1_700_000_000_000L);
SafeLegacyTimestamp value = new SafeLegacyTimestamp(source);

source.setTime(0L); // Does not alter stored timestamp.

Date leaked = value.getCreatedAt();
leaked.setTime(5L); // Does not alter stored timestamp.

System.out.println(value.getCreatedAt().getTime());
// 1700000000000
```

This is **two-boundary defensive copying**:

1. **On input:** callers cannot alter internal data after construction.
2. **On output:** callers never receive a direct reference to mutate internal state.

While this snippet protects `Date`, a cleaner approach for **new domain models** is storing `Instant` from the start and converting to `Date` only in adapters interacting with legacy libraries.

## 10. End-to-End Example: Mutable DTOs from a Library

Suppose a library or framework supplies orders as JavaBeans using `Date` and lists of setter-equipped objects, so references are mutable.

For illustration, we define classes simulating that mutable API, **not representing any specific library**:

```java
import java.math.BigDecimal;
import java.util.Date;
import java.util.List;

// Simulated library bean: mutable, getters/setters share references.
final class LegacyLine {
    private String sku;
    private int quantity;
    private BigDecimal unitPriceVnd;

    LegacyLine() {}

    LegacyLine(String sku, int quantity, BigDecimal unitPriceVnd) {
        this.sku = sku;
        this.quantity = quantity;
        this.unitPriceVnd = unitPriceVnd;
    }

    String getSku() { return sku; }
    int getQuantity() { return quantity; }
    BigDecimal getUnitPriceVnd() { return unitPriceVnd; }

    void setSku(String sku) { this.sku = sku; }
    void setQuantity(int quantity) { this.quantity = quantity; }
    void setUnitPriceVnd(BigDecimal value) { this.unitPriceVnd = value; }
}

final class LegacyOrder {
    private String id;
    private Date createdAt;
    private List<LegacyLine> lines;

    LegacyOrder() {}

    LegacyOrder(String id, Date createdAt, List<LegacyLine> lines) {
        this.id = id;
        this.createdAt = createdAt;
        this.lines = lines;
    }

    String getId() { return id; }
    Date getCreatedAt() { return createdAt; }
    List<LegacyLine> getLines() { return lines; }

    void setId(String id) { this.id = id; }
    void setCreatedAt(Date date) { this.createdAt = date; }
    void setLines(List<LegacyLine> lines) { this.lines = lines; }
}
```

Here getters and setters intentionally **do not** copy, illustrating risks at library boundaries:

- `legacy.getCreatedAt().setTime(...)` alters the timestamp inside the bean.
- `legacy.getLines().clear()` wipes all line items.
- `legacy.getLines().get(0).setQuantity(...)` mutates quantity without replacing the list.
- `new LegacyOrder(id, date, lines)` stores passed-in references directly.

Never pass `LegacyOrder` like this throughout the business core assuming it stays stable.

## 11. Designing the Target Immutable Model

We want a **value-oriented** model: string ID, `Instant` timestamp, immutable list of line items, and immutable `BigDecimal` prices.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

record OrderLine(String sku, int quantity, BigDecimal unitPriceVnd) {
    OrderLine {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(unitPriceVnd, "unitPriceVnd");

        if (sku.isBlank()) {
            throw new IllegalArgumentException("SKU must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (unitPriceVnd.signum() < 0) {
            throw new IllegalArgumentException("price must not be negative");
        }
    }
}

record OrderSnapshot(String id, Instant createdAt, List<OrderLine> lines) {
    OrderSnapshot {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(createdAt, "createdAt");

        if (id.isBlank()) {
            throw new IllegalArgumentException("Order id must not be blank");
        }

        lines = List.copyOf(Objects.requireNonNull(lines, "lines"));

        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Order must contain lines");
        }
    }
}
```

Components:

- `String` is immutable; `id`/`sku` are verified non-blank.
- `Instant` is immutable; represents a timestamp without holding mutable `Date`.
- `BigDecimal` is immutable; operations like `add`/`multiply` return new values.
- `OrderLine` contains no mutable objects.
- `List.copyOf` prevents list modification after creation; `OrderLine` elements are also component-immutable.

**Guarantee scope:** the model guarantees only the invariants actually checked. For example, `BigDecimal` here checks neither monetary scale/precision nor invoice caps, and `String.isBlank()` does not validate full SKU syntax. Add those rules if required by the domain.

These snippets use `record` and `String.isBlank`, requiring **Java 16+**. In Java 8, write equivalent `final class`es with `private final` fields and explicit defensive copying.

## 12. Converting from Mutable DTOs to Immutable Snapshots

An adapter converts **data read from the library** into values used by the application core:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Objects;

final class OrderMapper {
    private OrderMapper() {}

    static OrderSnapshot toSnapshot(LegacyOrder source) {
        Objects.requireNonNull(source, "source");

        String id = Objects.requireNonNull(source.getId(), "id");
        Date date = Objects.requireNonNull(source.getCreatedAt(), "createdAt");
        List<LegacyLine> legacyLines =
            Objects.requireNonNull(source.getLines(), "lines");

        Instant createdAt = date.toInstant();
        List<OrderLine> converted = new ArrayList<>(legacyLines.size());

        for (LegacyLine legacyLine : legacyLines) {
            Objects.requireNonNull(legacyLine, "line");
            converted.add(new OrderLine(
                legacyLine.getSku(),
                legacyLine.getQuantity(),
                legacyLine.getUnitPriceVnd()
            ));
        }

        return new OrderSnapshot(id, createdAt, converted);
    }
}
```

Here `LegacyOrder`, `LegacyLine`, `OrderLine`, and `OrderSnapshot` are those defined in the previous two sections.

Step-by-step analysis:

1. Verify `source` and required fields are non-null.
2. Read the timestamp from `Date` and convert to `Instant` **once**.
3. Construct a **fresh `OrderLine` for each `LegacyLine`**, storing only immutable `String`, `int`, and `BigDecimal`.
4. Build `OrderSnapshot`; its constructor validates invariants and snapshots `List.copyOf`.
5. Return domain data sharing no `Date`, `LegacyLine`, or mutable list with the library.

### Note: The Conversion Method Still Reads Mutable State

`toSnapshot(source)` **is not strictly pure** if `source` can mutate across calls. The same reference can yield different results once its state changes.

However, **once `OrderSnapshot` is constructed**, inner computations can treat it as a stable value, provided no external mutable dependencies are introduced.

This distinction matters: *converting into an immutable core* does not make boundary reading pure. It establishes an **effect/state boundary** so the core can be reasoned about cleanly.

## 13. Verifying Zero Leakage from Source to Snapshot

Assuming `OrderMapper.toSnapshot` above:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

LegacyLine line = new LegacyLine(
    "SKU-1", 2, new BigDecimal("125000")
);
Date date = new Date(1_700_000_000_000L);
List<LegacyLine> lines = new ArrayList<>();
lines.add(line);

LegacyOrder legacy = new LegacyOrder("A-001", date, lines);
OrderSnapshot snapshot = OrderMapper.toSnapshot(legacy);

// Mutate all three mutable layers on the source side.
date.setTime(0L);
line.setQuantity(99);
lines.clear();

// Snapshot remains unchanged.
System.out.println(snapshot.createdAt().toEpochMilli());
// 1700000000000

System.out.println(snapshot.lines().size()); // 1
System.out.println(snapshot.lines().get(0).quantity()); // 2
```

Initial values were **read and converted into immutable representations**, rather than retaining an alias to the original bean.

If we had merely written:

```java
// Wrong for snapshot semantics:
// List<LegacyLine> snapshotLines = List.copyOf(legacy.getLines());
```

the list itself would be unmodifiable, yet each `LegacyLine` would remain mutable. External code could still alter quantity through a reference to the element.

### When Data Is Nested More Deeply

If `LegacyLine` holds `List<Discount>`, `Date`, or a mutable address, the mapper must **descend to every component needing stability**. You cannot claim deep immutability after converting only the outermost layer.

Ask for every field: *is this type mutable; if so, could external aliases exist; and what conversion preserves business meaning?*

## 14. Reverse Direction: Converting Snapshots to Fresh Library Objects

A library may require calling APIs with `LegacyOrder`/`LegacyLine` and `Date`. In that case, **create fresh mutable copies** rather than exposing domain objects directly.

Add the reverse conversion method inside `OrderMapper` or a library-facing adapter:

```java
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Objects;

static LegacyOrder toLegacy(OrderSnapshot source) {
    Objects.requireNonNull(source, "source");

    List<LegacyLine> legacyLines = new ArrayList<>();

    for (OrderLine line : source.lines()) {
        legacyLines.add(new LegacyLine(
            line.sku(),
            line.quantity(),
            line.unitPriceVnd()
        ));
    }

    return new LegacyOrder(
        source.id(),
        Date.from(source.createdAt()),
        legacyLines
    );
}
```

`toLegacy` above is a **method meant to reside inside `OrderMapper`**, not a standalone top-level Java method. Java does not support standalone `static` methods outside classes (aside from unrelated contexts/syntax not illustrated here).

When the library mutates the received DTO:

```java
OrderSnapshot stable = OrderMapper.toSnapshot(
    new LegacyOrder(
        "A-001",
        new Date(1_700_000_000_000L),
        new ArrayList<>(List.of(
            new LegacyLine("SKU-1", 2, new BigDecimal("125000"))
        ))
    )
);

LegacyOrder outgoing = OrderMapper.toLegacy(stable);

outgoing.getCreatedAt().setTime(0L);
outgoing.getLines().get(0).setQuantity(500);
outgoing.getLines().clear();

// Domain values remain intact:
System.out.println(stable.lines().get(0).quantity()); // 2
System.out.println(stable.lines().size());            // 1
```

Because `Instant`, `String`, and `BigDecimal` are immutable, those values can be reused on the DTO side without in-place mutation. Yet `Date`, lists, and beans must be freshly allocated.

**The goal is isolating the two ownership domains, not banning mutable objects entirely.** The library remains free to mutate DTOs per its contract while the core preserves stable data.

## 15. Should Bidirectional Mappers Guarantee Round-Trip Equivalence?

When both directions exist:

\[
LegacyOrder \xrightarrow{toSnapshot} OrderSnapshot
\xrightarrow{toLegacy} LegacyOrder
\]

explicitly define the intended **semantic equivalence**:

- `OrderSnapshot → LegacyOrder → OrderSnapshot` can usually preserve **defined domain fields**, provided values do not exceed library precision/bounds.
- `LegacyOrder → OrderSnapshot → LegacyOrder` does not necessarily preserve **object identity**, collection implementation classes, non-domain fields, ORM metadata, or transient values.
- Invalid mutable states in DTOs should be rejected, never round-tripped back into identical broken DTOs.

For example, `Instant` has nanosecond precision while `Date` stops at milliseconds:

```java
import java.time.Instant;
import java.util.Date;

Instant highPrecision =
    Instant.parse("2026-12-07T00:00:00.123456789Z");

Instant afterRoundTrip = Date.from(highPrecision).toInstant();

// afterRoundTrip retains milliseconds .123;
// it drops the remaining .456789 microseconds/nanoseconds.
```

Thus, round-trip tests must specify **which properties are expected to survive**. Never mechanically assert `equals` or `==` across mutable DTOs if the library does not define value equality.

### Watch `BigDecimal.equals`

`BigDecimal("1.0")` and `BigDecimal("1.00")` are **numerically equal** under `compareTo` yet differ under `equals` due to scale. If monetary rules require fixed scale, normalize in constructors or document comparison rules instead of letting mappers silently round or alter scale arbitrarily.

## 16. Placing Mappers at Architectural Boundaries

A clean layered flow:

```mermaid
flowchart TB
  EXT["Libraries / DTOs / mutable entities"] --> A["Adapter + validation"]
  A --> CORE["Domain: immutable values"]
  CORE --> PURE["Pure functions: pricing, checks, command building"]
  PURE --> OUT["Outbound adapter"]
  OUT --> IO["Repository / API / I/O"]
```

**The domain core does not need to know**:

- How Hibernate proxies work.
- Which setters or constructors Jackson expects.
- That a legacy API uses `Date` instead of `Instant`.
- Whether library objects come from builders or JavaBeans.
- Whether a library mutates its internal `List` implementations.

Mappers **translate contracts**. That makes library upgrades less disruptive to the core, lets business logic be tested with immutable data, and keeps *framework-specific types* from bleeding across modules.

### Do Not Pull Every DTO Field Into the Domain

Library DTOs often carry fields like `lastModifiedByFramework`, `dirtyFlag`, `sessionId`, or operational metadata. Not every field belongs in the domain model.

Map **what the business domain needs**. For operational fields that must survive writes, store them separately, re-query them, or manage them in an adapter structure; do not silently lose critical metadata just because the snapshot omits it.

## 17. ORM/JPA: Entities Are Not Immutable Snapshots

An ORM entity can carry:

- Setters invoked by the framework or application code.
- State bound to a persistence context.
- Lazy-loading collections.
- Proxies or bytecode-enhanced subclasses.
- Entity identity and dirty tracking tied to persistence lifecycles.

Passing entities straight into pure business functions can **inadvertently trigger I/O** on lazy getters or observe state mutations from active sessions.

### A Usually Effective Pattern

1. Within an appropriate query/transaction boundary, load the required data.
2. Map fields and child objects into an immutable model.
3. Exit or detach from persistence context scope per architecture.
4. Pass the **snapshot** into pure business steps.
5. For writes, return **explicit commands/updates** for repositories to apply inside their transactions.

```text
JPA Entity (managed, mutable)
      |
      | read data within appropriate transaction
      v
OrderSnapshot (detached value, immutable)
      |
      | compute and produce decisions
      v
UpdateOrderCommand
      |
      | repository executes + checks version
      v
Database
```

**Never assume** an `OrderSnapshot` can be handed back to `EntityManager.merge` as if it were the original entity. `merge`, versioning, optimistic locking, and identity belong to the ORM contract; adapters translate domain decisions into proper persistence operations.

### Data Can Become Stale

A stable snapshot **does not mutate on its own**, which does not mean it stays fresh relative to the database. Under concurrent transactions, handle versions, timestamps, conditional updates, and controlled retries to avoid overwriting concurrent updates.

## 18. Serialization/JSON: Deserialization Does Not Equal Validation

JSON frameworks may populate JavaBeans via setters or instantiate records via constructors. Yet when accepting external input:

- Fields may be missing, mistyped, or `null`.
- String values may be syntactically valid yet violate domain rules.
- Amounts may fall outside valid ranges.
- Nested objects may violate invariants.

```java
// Architectural flow, independent of specific JSON library:
// String json -> parseJson -> LegacyOrder -> validate/convert
// -> OrderSnapshot -> domain functions
```

Successful deserialization only proves **the library built objects by its own rules**, not that the data satisfies application requirements.

### When Using Records Directly for JSON APIs

Some frameworks support records and constructor binding, yet support varies by **library version, module configuration, null policies, and field types**. Never claim every record deserializes uniformly across all frameworks.

Even when deserializing directly into records, enforce checks in constructors/factories or a dedicated validation step; an immutable object **is not automatically valid**.

### Do Not Abuse Serialization for Deep Copying

"Serializing an object and deserializing it back" can clone objects in certain situations, yet:

- Costs more than mapping the fields you need.
- Depends on serializer rules and configuration.
- Can lose types, identities, `transient` fields, or metadata.
- Can fail on cyclic graphs or non-serializable fields.
- Does not prove business invariants hold.

For domain models, explicit typed mappers are easier to control.

## 19. `byte[]`, `ByteBuffer`, and Stateful Objects

Binary APIs often use mutable types requiring strategies different from `List<String>`.

### Byte Arrays Require Defensive Copying

```java
import java.util.Arrays;
import java.util.Objects;

final class BinaryValue {
    private final byte[] bytes;

    BinaryValue(byte[] bytes) {
        this.bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    byte[] bytes() {
        return bytes.clone();
    }

    int size() {
        return bytes.length;
    }
}
```

`byte[].clone()` copies byte contents because elements are primitives. Copying in both constructor **and** accessor prevents two-way aliasing.

```java
byte[] input = {1, 2, 3};
BinaryValue safe = new BinaryValue(input);

input[0] = 9;
byte[] exposed = safe.bytes();
exposed[1] = 8;

System.out.println(Arrays.toString(safe.bytes())); // [1, 2, 3]
```

### `ByteBuffer.asReadOnlyBuffer` Does Not Always Isolate Data

`ByteBuffer` carries mutable position, limit, and backing contents. `asReadOnlyBuffer()` creates a **read-only view** over the backing buffer, not an independent copy of the bytes. If another reference still holds the backing buffer, observable contents can change.

When a snapshot is needed, copy the relevant bytes into a dedicated `byte[]` and store it in a class like `BinaryValue`. Respect `position`, `limit`, `slice`, and size limits before copying.

For very large data, copying everything can be prohibitive; use **exclusive ownership protocols**, chunked streaming, or immutable shared-memory structures with clear contracts. The key is never equating a read-only view with "nobody can mutate the underlying bytes."

## 20. Deep Copying Does Not Mean Copying Every Single Value

An object tree can mix mutable and immutable parts:

```text
MutableOrderBean
  ├── String id                  [immutable]
  ├── Date createdAt             [mutable]
  └── List<MutableLine>          [mutable]
       └── MutableLine
            ├── String sku        [immutable]
            ├── int quantity      [primitive]
            └── BigDecimal price  [immutable]
```

When converting to `OrderSnapshot`:

- Reuse `String` values.
- Reuse `BigDecimal` values.
- Copy/convert `Date` into `Instant`.
- Build fresh `OrderLine` instances instead of retaining `MutableLine`.
- Build a fresh unmodifiable list.

This is **domain-scoped deep copying**: the result shares **no mutable objects that need isolation**, rather than pointlessly cloning every `String` and `BigDecimal`.

### What About Identity Relationships?

In graph data, two nodes may reference a shared object whose identity matters. Copying each branch independently splits one object into two, breaking relationships. When identity is part of the domain, model it with **immutable IDs** or use a graph mapper maintaining an identity map.

A simple tree mapper does not automatically suit cyclic ORM object graphs.

## 21. Thread Safety: Immutability Helps, Yet Does Not "Freeze" the Source

Immutable values simplify sharing across threads because code never mutates state after creation. Still, distinguish two phases:

1. **Reading/copying from the mutable source.**
2. **Using the immutable snapshot once built.**

If one thread mutates `LegacyOrder` while another runs `toSnapshot`, the mapper can observe **the new ID, the old `Date`, and a half-updated list**. `List.copyOf` does not make multi-field reading atomic.

### Achieving Consistent Snapshots Requires Dedicated Protocols

Design options:

- Read and convert on **a single owning thread**.
- Lock/synchronize at the boundary when the library permits and locking scope is sound.
- Capture within a **transaction** or supported versioning scheme.
- Consume from an API that already guarantees consistent snapshots.
- Pass immutable messages between threads instead of shared mutable objects.

Once built, **safe publication** to other threads must also respect the Java Memory Model. `final` record fields support safe initialization guarantees under proper conditions, yet do not protect mutable objects leaked into the graph; keep the graph genuinely immutable and never leak `this` during construction.

### Stability Does Not Mean Freshness

An immutable snapshot works cleanly for pricing inside a business step, yet does not reflect subsequent stock or balance changes. If the next step depends on mutable external state, re-verify at **execution time** rather than trusting stale data blindly.

## 22. Maintenance: Where Should Adapters Live and How Should They Be Named?

Suggested naming conventions:

- `OrderMapper.toSnapshot(LegacyOrder)`: builds long-lived domain values.
- `OrderMapper.toLegacy(OrderSnapshot)`: builds fresh mutable DTOs for external APIs.
- `OrderRepository.loadSnapshot(id)`: performs I/O and returns a snapshot.
- `OrderCommandMapper.toUpdateCommand(snapshot)`: describes an update without persisting it.
- `OrderValidator.validate(raw)`: validates inputs, returning structured failures.

Names must match **actual behavior**. If a method is called `toImmutable` while returning `Collections.unmodifiableList(mutableList)`, its name misleads callers.

### Do Not Hide I/O Inside a Mapper That Looks Pure

```java
// Risk: name hides network/database I/O.
// OrderSnapshot toSnapshot(LegacyOrder source) {
//     Customer customer = remoteApi.fetchCustomer(source.getId());
//     ...
// }
```

Adapters can perform I/O when contracts and architecture call for it, yet **names, return types, and placement should reflect side effects**. Keep pure value transformations separate wherever possible for independent testing.

## 23. Costs and Trade-Offs of Bidirectional Conversion

Boundary snapshot isolation brings clear benefits along with real costs:

| Benefit | Cost or Limitation |
| --- | --- |
| Prevents mutations leaking from mutable sources | Allocates new objects and lists |
| Clear domain contracts, easy to test | Mappers must be maintained as schemas evolve |
| Core logic decoupled from frameworks | Extra translation layer and support code |
| Easier validation and normalization control | Easy to mix parse, business, and I/O errors if poorly organized |
| Safe multi-step usage over stable data | Snapshots can grow stale relative to source |
| Can swap DTOs during library upgrades | Round-trips may lose metadata, identity, or precision |
| Eliminates aliasing bugs | Heavy copy cost on wide graphs or large binary payloads |

### Avoid Premature Optimization or Over-Abstraction

Do not deep-copy 100 MB just to read one property once when you can read that property safely inside guaranteed ownership. Likewise, do not build a reflection-heavy generic mapping framework with dozens of type parameters for two DTOs.

Before optimizing, measure:

- Conversion frequency and payload sizes.
- Memory allocation rates and GC pauses.
- ORM lazy-loading costs vs. in-memory copying.
- Requirements around identity, ordering, and precision.
- Real defects caused by aliasing and unintended mutations.

**The goal is not "everything immutable everywhere," but boundaries that can be reasoned about and controlled.**

## 24. Testing Conversions and Invariants

Good mappers require testing in both directions, not merely checking an initial return value.

### 24.1. Valid Data

- ID strings, SKUs, quantities, monetary amounts, line ordering.
- Timestamps after `Date → Instant`, within documented precision.
- Multi-line orders and valid boundary zero amounts.

### 24.2. Invalid Data

- Null DTOs or required fields.
- Empty lists or null elements.
- Quantities ≤ 0, negative prices, blank SKUs.
- Temporal inputs failing domain meaning.
- Appropriate error types when using `Result` or validation objects.

### 24.3. No Aliasing from Source to Domain

- After `toSnapshot`, mutate `Date`, add/remove list items, and mutate each `LegacyLine`.
- Snapshot retains initial values.
- `snapshot.lines().add(...)` fails.

### 24.4. No Aliasing from Domain to External APIs

- After `toLegacy`, mutate `Date`, beans, and lists on the outbound DTO.
- Original `OrderSnapshot` stays unchanged.
- Two `toLegacy` calls produce independent mutable graphs per contract.

### 24.5. Semantic Round-Trip

Verify the fields the domain promises to preserve; if millisecond bounds apply, do not expect nanoseconds unsupported by `Date` to survive.

### JUnit 5 Test Example

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderMapperTest {
    @Test
    void sourceMutationDoesNotAffectSnapshot() {
        LegacyLine line =
            new LegacyLine("SKU-A", 2, new BigDecimal("15000"));
        Date date = new Date(1_700_000_000_000L);
        List<LegacyLine> rows = new ArrayList<>();
        rows.add(line);

        OrderSnapshot snapshot = OrderMapper.toSnapshot(
            new LegacyOrder("A-001", date, rows)
        );

        line.setQuantity(99);
        date.setTime(0L);
        rows.clear();

        assertEquals(2, snapshot.lines().get(0).quantity());
        assertEquals(1, snapshot.lines().size());
        assertEquals(1_700_000_000_000L,
                     snapshot.createdAt().toEpochMilli());
        assertThrows(UnsupportedOperationException.class,
                     () -> snapshot.lines().clear());
    }

    @Test
    void outboundBeanMutationDoesNotAffectSnapshot() {
        OrderSnapshot snapshot = new OrderSnapshot(
            "A-001",
            java.time.Instant.ofEpochMilli(1_700_000_000_000L),
            List.of(new OrderLine("SKU-A", 2,
                                  new BigDecimal("15000")))
        );

        LegacyOrder bean = OrderMapper.toLegacy(snapshot);
        bean.getCreatedAt().setTime(0L);
        bean.getLines().get(0).setQuantity(99);

        assertEquals(2, snapshot.lines().get(0).quantity());
        assertEquals(1_700_000_000_000L,
                     snapshot.createdAt().toEpochMilli());
    }
}
```

This JUnit 5 sample assumes `LegacyLine`, `LegacyOrder`, `OrderSnapshot`, and `OrderMapper` above are accessible in scope. In real projects, give classes and methods appropriate visibility. These are illustrative tests; full QA and integration testing follow dedicated processes.

## 25. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `List<Bean> domain = libraryList` | Directly shares mutable collection | Build fresh list and fresh domain values |
| Calling `Collections.unmodifiableList(source)` a "snapshot" | Source edits still mutate the view | Use `List.copyOf` or an independent copy per semantics |
| `List.copyOf(beans)` assuming whole tree is immutable | Bean elements remain mutable | Convert each bean into a value |
| `record Foo(Date date)` without defensive copying | Inner `Date` remains mutable | Store `Instant` or copy on input/output |
| Copying in constructor only; getter returns `Date` directly | Callers mutate internal state | Copy on output as well |
| Copying in getter only; constructor retains original `Date` | Callers mutate through initial reference | Copy on input as well |
| Casting/`as immutable` without validating | No guarantee of valid data | Use validating constructors/factories |
| Treating Java `final` as freezing objects | Referenced objects still mutate | Distinguish references from object graphs |
| Converting `Instant → Date` assuming nanoseconds survive | Loses sub-millisecond precision | Document round-trip precision limits |
| Assuming a record is automatically thread-safe | Graph may hold mutable elements | Deep immutability + safe publication protocol |
| Reading DTO concurrently with a mutating thread | Inconsistent snapshot | Ownership, locks, or transactions |
| Passing JPA entities across the domain layer | Lazy loading, dirty checking, session coupling | Map at the repository boundary |
| Serialize-deserialize to clone everything | Loses metadata; poor performance | Typed immutable mappers |
| Passing internal mutable DTOs directly to APIs trusting receivers not to edit | External aliasing | Build fresh DTOs per contract |
| Unnecessarily deep-copying huge graphs | High CPU and memory cost | Match ownership scope and architecture |
| Assuming a "validated" snapshot stays valid forever | External state can change | Re-verify conditions at execution time |

## 26. Boundary Design Checklist

When bridging an immutable domain model with a mutable library, check:

1. **Identify boundaries:** which APIs return or accept mutable objects?
2. **Inventory mutable components:** `Date`, lists, arrays, beans, buffers, Maps, nested objects.
3. **Define ownership contracts:** do callers or libraries keep aliases? Can they mutate after calls?
4. **Pick domain types:** appropriate immutable types like `Instant`, records, and value collections.
5. **Design validation:** reject invalid data before building guaranteed values.
6. **Implement inbound mappers:** read data consistently and convert mutable parts into values.
7. **Implement outbound mappers:** build fresh mutable graphs as required by APIs without leaking domain references.
8. **Specify round-trip equivalence:** which fields, precision, ordering, or identity survive?
9. **Keep I/O at boundaries:** value-converting mappers should not silently make network calls unless contracted.
10. **Test two-way aliasing:** mutate source/target objects and confirm domain values stay unchanged.
11. **Evaluate concurrency and staleness:** guard snapshot reads and re-check volatile conditions.
12. **Measure cost:** optimize from real measurements, never guessing every copy is cheap or expensive.

## 27. Practice Exercises

### Exercise 1 — View or Snapshot?

Given:

```java
List<String> source = new ArrayList<>();
source.add("A");

List<String> a = Collections.unmodifiableList(source);
List<String> b = List.copyOf(source);

source.add("B");
```

What do `a` and `b` contain respectively, assuming `source` is a standard list?

**Answer:** `a` sees `["A", "B"]` as a view on the source; `b` keeps `["A"]` as an unmodifiable structural copy taken at call time. `b` is safe here because `String` elements are immutable.

### Exercise 2 — Record Holding `Date`

Why is this record not deeply immutable?

```java
record Event(java.util.Date happenedAt) {}
```

**Answer:** `Date` is mutable; callers can mutate the input `Date` or call `event.happenedAt().setTime(...)`. Storing `Instant` is better. If `Date` must be kept, defensively copy in both constructor and accessor.

### Exercise 3 — Copying a List of Beans

Given `List<LegacyLine>` where each `LegacyLine` has setters, does `List.copyOf(lines)` create an immutable list of order lines?

**Answer:** No. It protects only the list structure while each bean remains mutable. Convert each line into an immutable `OrderLine` first, then build the snapshot list.

### Exercise 4 — Reverse Conversion

An `OrderSnapshot` is used by multiple pure computations. An external API accepts only `LegacyOrder` with `Date` and `ArrayList<LegacyLine>`. Should you pass the snapshot's list directly to the API?

**Answer:** No. Create a new `LegacyOrder`, `Date.from(snapshot.createdAt())`, a fresh list, and fresh `LegacyLine` instances. The API can mutate its DTO; the domain snapshot remains intact.

### Exercise 5 — Copying Bytes

Given `byte[] buffer`, how do you prevent callers from mutating bytes stored inside `BinaryValue`?

**Answer:** `buffer.clone()` on input and `bytes.clone()` in the getter. For primitive arrays, `clone` copies every byte. A read-only `ByteBuffer` is only a view, not independent of its backing store.

### Exercise 6 — Runtime Data Validation

A JSON library succeeded in constructing a `LegacyOrder`. Does that prove the resulting `OrderSnapshot` is definitely valid?

**Answer:** No. Successful deserialization means only that the framework built the bean. Mappers/factories must validate nulls, positive quantities, non-negative prices, valid lists, and other domain rules.

### Exercise 7 — Snapshots and Threads

Thread A is mutating `LegacyOrder.lines`; Thread B calls `toSnapshot`. Does `List.copyOf` make the entire snapshot atomic?

**Answer:** No. Copying a list does not resolve inconsistencies across fields, elements, and read timing. You need ownership protocols, locks, transactions, or a consistent snapshot source.

### Exercise 8 — Time Precision

An `Instant` has non-zero sub-millisecond nanoseconds. After `Date.from(instant).toInstant()`, is it necessarily equal to the original under `Instant.equals`?

**Answer:** Not necessarily. `Date` retains only milliseconds, losing sub-millisecond precision. Define what precision round-trips are expected to preserve.

### Exercise 9 — Entities and Version Info

You convert a JPA entity to an immutable value, compute decisions, and want to persist updates minutes later. Why consider version checks or optimistic locking?

**Answer:** The snapshot never changed, yet database data may have changed. Writing without version checks can overwrite another transaction's changes. Repositories/transactions must validate freshness at write time.

### Exercise 10 — Choosing an Appropriate Abstraction Level

A function only needs to read a single `String` field from a DTO under exclusive ownership in a brief synchronous block. Must you always deep-copy the entire object graph before reading?

**Suggested Answer:** No. When ownership guarantees no concurrent mutation and only an immutable `String` is read, reading directly within that scope works cleanly. Take full snapshots when preserving multiple fields across steps, sharing across components, or isolating mutations.

## 28. Summary

**Converting between immutable models and mutable library objects** is a problem of **data ownership and semantics**, not merely renaming classes. Inbound, take snapshots and convert mutable parts into stable values. Outbound, build fresh mutable DTOs/beans so libraries obey their own contracts without mutating core data.

`final`, `record`, and `Collections.unmodifiableList` do not guarantee deep immutability; `List.copyOf` snapshots structure without deep-copying elements. `Date ↔ Instant` demonstrates both the clarity of immutability and precision limits. For ORMs, buffers, arrays, and concurrent data, also evaluate lifecycles, consistency, identity, and copying costs.

In functional-style design, conversion adapters sit at **effect boundaries** so the business core can rely on clear, framework-independent, easy-to-test transformations. **The goal is reliable, predictable data across boundaries—not copying as much as possible.**
