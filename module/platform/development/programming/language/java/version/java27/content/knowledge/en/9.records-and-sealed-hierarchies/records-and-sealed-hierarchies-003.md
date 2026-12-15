# Checking Invariants and Protecting Mutable Components in Java 27

In the chapter **Records and Sealed Hierarchies**, `record` is frequently used to represent a structured value: an address, a time interval, a processing outcome, configuration data, or a variant of a domain model. Its concise syntax can create the impression that a record is always immutable. In reality, Java guarantees that a record's **component fields** are `private final`, but it does not automatically make the objects referenced by those fields immutable.

To keep a record valid and prevent external mutation, **two distinct problems** must be solved:

1. **Invariant checking**: every validly created instance must satisfy business rules, such as `start < end`, a non-empty list, or a non-negative quantity.
2. **Protecting mutable components**: after constructing a record, external code must not be able to alter the observable state of the record through input references or values returned by accessors.

This lesson applies to Java 27, focusing on **canonical/compact constructors**, `List.copyOf`, `Map.copyOf`, arrays, *defensive copying*, `equals`/`hashCode`, and combining records with sealed hierarchies. No external libraries or deprecated APIs are required.

## 1. How immutable is a record?

Consider a simple record:

```java
record Point(int x, int y) { }

Point point = new Point(10, 20);
System.out.println(point.x()); // 10
System.out.println(point.y()); // 20
```

The compiler provides the canonical constructor, `x()`/`y()` accessors, `equals`, `hashCode`, and `toString` unless custom versions are declared. Both `int` components are primitive values with no mutable objects behind them. Thus, this is a straightforward example of an immutable value model.

By contrast:

```java
import java.util.ArrayList;
import java.util.List;

record UnsafeOrder(List<String> items) { }

List<String> cart = new ArrayList<>(List.of("Book"));
UnsafeOrder order = new UnsafeOrder(cart);

cart.add("Pen");
System.out.println(order.items()); // [Book, Pen]

order.items().add("Bag");
System.out.println(cart); // [Book, Pen, Bag]
```

`items` is a `final` reference to the same `ArrayList` instance that `cart` references. The `items` field cannot be reassigned to another list after initialization, yet the referenced list can still be mutated. The default `items()` accessor also returns that same reference.

Therefore, **records are shallowly immutable** per the Java API contract, not deeply immutable by default. To build a stable value type, analyze the mutability of each component.

### 1.1. Classifying components by risk

| Component | Risk of state mutation? | Approach |
| --- | --- | --- |
| `int`, `long`, `boolean`, `double` | No mutable reference | Validate value ranges and cross-component relationships |
| `String`, `UUID`, `Instant`, `LocalDate`, `BigDecimal` | These types are immutable | Check for null and business constraints |
| `List<String>` | The list itself may be mutable | Create an unmodifiable snapshot using `List.copyOf` |
| `Set<String>`, `Map<String, Integer>` | The structure may be mutable | Use `Set.copyOf`, `Map.copyOf` if null/ordering rules fit |
| `int[]`, `byte[]`, `String[]` | Elements can be mutated | Copy on input **and** on output; also check equality rules |
| `List<StringBuilder>`, `List<MutableItem>` | Both structure and elements may be mutable | Convert elements to immutable types or copy each element |
| `Date`, `Calendar`, or a mutable bean | Component object can be mutated | Prefer immutable `java.time` types or copy per domain contract |

`final` only protects **field reassignment**, not the entire object graph behind the reference.

## 2. What is an invariant and where should it be checked?

An invariant is a condition that must hold true for every valid instance throughout the object's lifetime. For example, a time window must have its start before its end:

```java
import java.time.Instant;
import java.util.Objects;

record TimeWindow(Instant start, Instant end) {
    TimeWindow {
        Objects.requireNonNull(start, "start must not be null");
        Objects.requireNonNull(end, "end must not be null");

        if (!start.isBefore(end)) {
            throw new IllegalArgumentException("start must be before end");
        }
    }
}
```

`TimeWindow { ... }` is the record's **compact canonical constructor**. Both parameters `start` and `end` are implicitly declared from the record header. If validation succeeds, Java automatically assigns them to the corresponding component fields **after the constructor body completes normally**.

```java
TimeWindow ok = new TimeWindow(
    Instant.parse("2026-11-27T09:00:00Z"),
    Instant.parse("2026-11-27T10:00:00Z")
);

// Throws IllegalArgumentException: start is not before end.
TimeWindow invalid = new TimeWindow(
    Instant.parse("2026-11-27T10:00:00Z"),
    Instant.parse("2026-11-27T09:00:00Z")
);
```

`Instant` objects are immutable. Once the constructor succeeds, there is no way to mutate `start` or `end` externally, so the invariant is preserved by this design.

### 2.1. Common invariant categories

| Rule category | Example | Validation approach |
| --- | --- | --- |
| Non-null | `id`, `start`, `items` required | `Objects.requireNonNull(...)` |
| Numeric range | `quantity >= 0`, `price > 0` | Compare and throw `IllegalArgumentException` |
| Strings | `id` non-empty, length limit | Normalize then check `isBlank`, `length` |
| Cross-component relationship | `start < end`, `min <= max` | Cross-check inside canonical constructor |
| Collections | No null elements, non-empty, max size | Snapshot first; validate the snapshot |
| Uniqueness | Component codes are unique | Check duplicates on a snapshot |
| Per-element state | Each item must be valid | Validate each element or use an immutable item type with its own invariants |

Do not confuse an invariant of a **value** with a policy that varies over time. For instance, "current price does not exceed promotional threshold" depends on external configuration and is not necessarily an intrinsic invariant of a `Price` record. Choose constraints appropriate to the type's responsibility.

## 3. Compact constructors: validating and normalizing before field assignment

A compact constructor is usually the clearest choice when you want to validate or normalize components:

```java
import java.util.Objects;

record UserId(String value) {
    UserId {
        value = Objects.requireNonNull(value, "value").strip();

        if (value.isEmpty()) {
            throw new IllegalArgumentException("User id must not be empty");
        }
        if (value.length() > 64) {
            throw new IllegalArgumentException("User id is too long");
        }
    }
}

UserId id = new UserId("  u-42  ");
System.out.println(id.value()); // u-42
```

Inside the constructor, `value` is the **implicit parameter**, so assigning `value = value.strip()` is valid. Once the constructor body finishes, the compiler assigns the final parameter value to the field `this.value`.

### 3.1. Rules to remember for compact constructors

- Do not write `this.value = ...` to manually assign a component field in a compact constructor; that is a compilation error.
- Do not place `return` or explicit constructor calls `this(...)`/`super(...)` inside a compact constructor body.
- You may validate, normalize, and reassign the **parameters** `value`, `items`, etc., before fields are implicitly assigned.
- If the constructor throws an exception, record creation stops; no object is returned to the caller as a valid instance.
- An explicitly declared canonical constructor must have access at least as permissive as the record's access level. For example, a `public record ...` has a compact constructor `public RecordName { ... }`.

The following example is **invalid**:

```java
record InvalidId(String value) {
    InvalidId {
        // this.value = value.strip(); // Error: direct component field assignment
        // return;                     // Error: compact constructor cannot have return
    }
}
```

Unless complex logic requires otherwise, prefer a compact constructor over repeating the full parameter list.

### 3.2. Normal canonical constructors

A record can also declare a canonical constructor in its full form. In that case, **the constructor itself must assign all component fields**:

```java
record Range(int min, int max) {
    Range(int min, int max) {
        if (min > max) {
            throw new IllegalArgumentException("min must not exceed max");
        }

        this.min = min;
        this.max = max;
    }
}
```

You cannot declare both a compact canonical constructor and a normal canonical constructor for the same record. Only one canonical constructor handles per-instance initialization.

### 3.3. Additional constructors must delegate to the canonical constructor

A record may have convenience constructors, provided they call another constructor of the same record via `this(...)` so that execution ultimately reaches the canonical constructor. This ensures normal initialization still applies a single invariant-checking point.

```java
record PageSize(int value) {
    PageSize {
        if (value < 1 || value > 500) {
            throw new IllegalArgumentException("Page size must be 1..500");
        }
    }

    PageSize() {
        this(25);
    }
}
```

`new PageSize()` calls `this(25)`, and then `PageSize(int value)` is validated. For immutable records, this avoids creating inconsistent initialization paths.

## 4. Protecting `List` with `List.copyOf`

If a component is a list of **already immutable** values, an unmodifiable snapshot is usually sufficient to protect the record:

```java
import java.util.List;
import java.util.Objects;

record Course(String name, List<String> topics) {
    Course {
        name = Objects.requireNonNull(name, "name").strip();
        if (name.isEmpty()) {
            throw new IllegalArgumentException("Course name is required");
        }

        topics = List.copyOf(Objects.requireNonNull(topics, "topics"));
        if (topics.isEmpty()) {
            throw new IllegalArgumentException("At least one topic is required");
        }
        if (topics.stream().anyMatch(String::isBlank)) {
            throw new IllegalArgumentException("Topics must not be blank");
        }
    }
}
```

When the constructor completes:

- The list stored in `Course` does not reflect additions, removals, or element replacements on the source list.
- The default `topics()` accessor can return that list because it is **unmodifiable**; calling `add`, `remove`, or `set` on it throws `UnsupportedOperationException`.
- `List.copyOf` rejects a `null` argument and `null` elements with `NullPointerException`.
- `String` is immutable, so sharing elements between the source list and the snapshot does not expose mutable state of `Course`.

Observable example:

```java
import java.util.ArrayList;

List<String> input = new ArrayList<>(List.of("Records"));
Course course = new Course(" Java 27 ", input);

input.add("Sealed types");
System.out.println(course.name());   // Java 27
System.out.println(course.topics()); // [Records]

// Throws UnsupportedOperationException:
// course.topics().add("Unexpected topic");
```

**No need to copy again in the accessor** when an unmodifiable list containing truly immutable elements is already stored; returning the same snapshot is sufficient. Creating a copy on every call only adds overhead without increasing safety.

### 4.1. Copy first, validate the copy

A good habit is to create the snapshot first and then validate that snapshot:

```java
topics = List.copyOf(Objects.requireNonNull(topics));
if (topics.size() > 100) {
    throw new IllegalArgumentException("Too many topics");
}
```

If you validate a mutable input collection and copy afterward, the data could be modified by someone else between the two operations. Snapshotting first keeps validation consistent with the data intended for storage. **However, `List.copyOf` does not make reading a source concurrently mutated by another thread safe**: the caller must still ensure there are no unsynchronized concurrent writes during copying, or use an appropriately synchronized snapshot mechanism.

### 4.2. `Set.copyOf` and `Map.copyOf`

JDK factories also create unmodifiable collections:

```java
import java.util.Map;
import java.util.Set;

record AccessRules(Set<String> roles, Map<String, Integer> limits) {
    AccessRules {
        roles = Set.copyOf(roles);
        limits = Map.copyOf(limits);

        if (roles.isEmpty()) {
            throw new IllegalArgumentException("At least one role is required");
        }
        if (limits.values().stream().anyMatch(limit -> limit < 0)) {
            throw new IllegalArgumentException("Limits must be non-negative");
        }
    }
}
```

`Set.copyOf` and `Map.copyOf` reject null collections/maps, null elements, null keys, or null values per each API's rules. `Map.copyOf` does not guarantee iteration order matching the source order. If ordering is part of the business contract, choose a structure and snapshot strategy that preserves order instead of assuming `Map.copyOf` retains it.

If you need to preserve null values as a business state, `List.copyOf`/`Map.copyOf` are not directly suitable; model that state explicitly, for instance with a named result type or purpose-built structure. Do not silently convert null to a default value if that alters the meaning of the data.

## 5. An unmodifiable collection is not necessarily immutable

`List.copyOf` snapshots **the list structure**, but **does not deep-copy individual elements**. If the list holds mutable objects, the record's state can still change through those element objects themselves.

```java
import java.util.ArrayList;
import java.util.List;

record UnsafeLabels(List<StringBuilder> labels) {
    UnsafeLabels {
        labels = List.copyOf(labels);
    }
}

StringBuilder mutableLabel = new StringBuilder("Before");
var source = new ArrayList<StringBuilder>();
source.add(mutableLabel);

UnsafeLabels labels = new UnsafeLabels(source);
mutableLabel.append(" - After");

System.out.println(labels.labels().get(0)); // Before - After
```

The list inside `UnsafeLabels` cannot have elements added or removed, but the `StringBuilder` element can be mutated. Therefore, calling such a record "deeply immutable" is wrong.

### 5.1. Converting mutable elements to immutable values

If the business domain only needs text, a good option is converting `StringBuilder` to `String` before storing:

```java
import java.util.List;
import java.util.Objects;

record Labels(List<String> values) {
    Labels {
        values = List.copyOf(values);
    }

    static Labels fromBuilders(List<StringBuilder> builders) {
        Objects.requireNonNull(builders, "builders");

        List<String> snapshot = builders.stream()
            .map(builder -> Objects.requireNonNull(builder, "label").toString())
            .toList();

        return new Labels(snapshot);
    }
}
```

For mutable domain objects, you can convert each element into an independent immutable record/value or copy the necessary data:

```java
record ImmutableItem(String sku, int quantity) {
    ImmutableItem {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}
```

If `ImmutableItem` contains only immutable components, then `List<ImmutableItem>` protected by `List.copyOf` is a stable value model. There is no generic Java deep-copy API that automatically handles every arbitrary object graph correctly; the domain model itself must define what constitutes an independent copy.

### 5.2. Snapshots for nested structures

`Map.copyOf` on the outer layer is also insufficient for `Map<String, List<String>>` if the inner lists remain mutable:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

record FeatureMatrix(Map<String, List<String>> permissions) {
    FeatureMatrix {
        Objects.requireNonNull(permissions, "permissions");

        Map<String, List<String>> snapshot = new HashMap<>();
        for (var entry : permissions.entrySet()) {
            String role = Objects.requireNonNull(entry.getKey(), "role");
            if (role.isBlank()) {
                throw new IllegalArgumentException("Role must not be blank");
            }

            List<String> rights = List.copyOf(
                Objects.requireNonNull(entry.getValue(), "rights")
            );
            if (rights.isEmpty() || rights.stream().anyMatch(String::isBlank)) {
                throw new IllegalArgumentException("Invalid rights for " + role);
            }
            snapshot.put(role, rights);
        }

        permissions = Map.copyOf(snapshot);
    }
}
```

Here, both the outer `Map` and each inner `List` are snapshotted into unmodifiable collections; keys and elements are all immutable `String` values. This is sufficient for the model above, even though technically it consists of layer-by-layer structural copies. If `String` were replaced with a mutable object, additional handling at the element layer would be required.

## 6. Arrays: two-way copying and the equality problem

Arrays are objects with mutable elements. A record containing an array requires special care because **the default accessor returns the original array** and **the default `equals` compares array references** (not element by element).

Error-prone example:

```java
record UnsafeSamples(int[] values) { }

int[] input = {1, 2, 3};
UnsafeSamples samples = new UnsafeSamples(input);
input[0] = 99;

System.out.println(samples.values()[0]); // 99
```

Even when copied only in the constructor, the accessor can still expose the internal array:

```java
record HalfProtected(int[] values) {
    HalfProtected {
        values = values.clone();
    }
}

HalfProtected data = new HalfProtected(new int[] {1, 2, 3});
data.values()[0] = 99; // Still mutates the internal array!
```

### 6.1. Protecting arrays on both input and output

A type holding `int[]` can clone on input and on output:

```java
import java.util.Arrays;
import java.util.Objects;

record Samples(int[] values) {
    Samples {
        values = Objects.requireNonNull(values, "values").clone();
        if (values.length == 0) {
            throw new IllegalArgumentException("Samples must not be empty");
        }
    }

    public int[] values() {
        return values.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Samples that
            && Arrays.equals(values, that.values);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(values);
    }

    @Override
    public String toString() {
        return "Samples" + Arrays.toString(values);
    }
}
```

There are **three deliberate choices** in this example:

1. The compact constructor clones the array before validation; data stored in the record does not alias the source array.
2. The `values()` accessor returns a clone; callers cannot obtain the internal array and mutate it directly.
3. `equals`/`hashCode` are defined based on array **content** so the model has consistent value semantics. `toString` is also adjusted to display contents.

```java
int[] input = {1, 2, 3};
Samples first = new Samples(input);

input[0] = 99;
first.values()[1] = 88;

System.out.println(Arrays.toString(first.values())); // [1, 2, 3]
System.out.println(first.equals(new Samples(new int[] {1, 2, 3}))); // true
```

### 6.2. Why cloning arrays alone can break the record contract

For a record with an array component, the record's default `equals` compares the array using `Objects.equals`-like semantics—meaning **array identity**, not `Arrays.equals`. Two different arrays with identical contents are still not considered the same component under default `equals`.

```java
record RawSamples(int[] values) { }

RawSamples a = new RawSamples(new int[] {1, 2});
RawSamples b = new RawSamples(new int[] {1, 2});

System.out.println(a.equals(b)); // false: two different array references
System.out.println(Arrays.equals(a.values(), b.values())); // true
```

The `java.lang.Record` documentation specifies the **copy invariant**: for an instance `r` of record `R`, constructing `new R(r.c1(), r.c2(), ...)` from its accessors must yield a value equal to `r` under `equals`. If the accessor returns a cloned array and the constructor also clones the array while keeping default `equals`, the copy will hold a different array object, making `r.equals(copy)` evaluate to `false`. That is why you must **customize `equals`/`hashCode` consistently** if you still choose an array component and want two-way defensive protection.

For data where `List<Integer>` works, switching to an unmodifiable list simplifies both protection and value-based comparison, at the trade-off of boxing and memory overhead. For large binary payloads, `byte[]` with defensive copying and custom equality may be reasonable; the choice depends on API requirements and actual performance needs.

> Note: `values.clone()` is only deep enough for a one-dimensional primitive array like `int[]`. For `Widget[]`, cloning creates a new array while still sharing potentially mutable `Widget` references. For multidimensional arrays, each sub-array must be handled or replaced with a suitable value structure.

## 7. Preserving invariants when components change over time

A record can be valid at creation time yet **become invalid** if a substructure is allowed to mutate.

```java
record UnsafeCart(List<String> items) {
    UnsafeCart {
        if (items == null || items.isEmpty()) {
            throw new IllegalArgumentException("Cart must have items");
        }
    }
}

List<String> items = new java.util.ArrayList<>(List.of("Book"));
UnsafeCart cart = new UnsafeCart(items);
items.clear();

System.out.println(cart.items().isEmpty()); // true: invariant was broken!
```

The constructor checked `!items.isEmpty()` but **did not create a snapshot**, so external mutation broke the condition after construction.

The solution is to validate the data that will actually be retained in the record:

```java
record Cart(List<String> items) {
    Cart {
        items = List.copyOf(items);
        if (items.isEmpty()) {
            throw new IllegalArgumentException("Cart must have items");
        }
    }
}
```

When the component is a list containing only `String`, the non-empty invariant holds after creation. However, if the list contains `MutableProduct`, protecting the list structure still does not protect each product's invariants. You must ensure both element objects and their related constraints remain valid.

### 7.1. Invariants involving multiple components

Sometimes each individual component is valid on its own, yet their combination is invalid:

```java
record PriceRange(int min, int max, int defaultPrice) {
    PriceRange {
        if (min < 0 || max < min) {
            throw new IllegalArgumentException("Invalid price range");
        }
        if (defaultPrice < min || defaultPrice > max) {
            throw new IllegalArgumentException("Default price out of range");
        }
    }
}
```

All values used for validation are immutable primitives; a single constructor suffices to enforce the relationship between components. With mutable components, snapshot first and then validate **combinations on the snapshots**, not merely on the raw inputs.

### 7.2. Do not expose private mutable state via getters

A manually written accessor must follow the same observability contract as the constructor. For example, do not clone an array in the constructor only to return the field directly in the accessor. Likewise, do not return a `Collections.unmodifiableList` view of an internal mutable list if anything else still retains the ability to mutate the backing list.

If you need to work with a new set of values, create a new record instead of mutating internally:

```java
record Tags(List<String> values) {
    Tags {
        values = List.copyOf(values);
    }

    Tags withAdded(String tag) {
        Objects.requireNonNull(tag, "tag");
        var next = new java.util.ArrayList<>(values);
        next.add(tag);
        return new Tags(next);
    }
}
```

The `withAdded` method leaves the old instance unchanged and returns a new instance that passes through the same constructor invariant checks. This design suits value objects, provided data size and update frequency allow copying.

## 8. Putting invariants into each variant of a sealed hierarchy

A `sealed interface` or `sealed class` restricts the types allowed to directly extend or implement it. It **does not automatically guarantee data immutability**. When variants are records, each record must validate its own components.

Suppose a system handles a checkout result with exactly two variants: accepted and rejected.

```java
import java.util.List;
import java.util.Objects;

sealed interface CheckoutResult permits Accepted, Rejected { }

record Accepted(String orderId, List<String> itemIds) implements CheckoutResult {
    Accepted {
        orderId = Objects.requireNonNull(orderId, "orderId").strip();
        if (orderId.isEmpty()) {
            throw new IllegalArgumentException("orderId must not be blank");
        }

        itemIds = List.copyOf(Objects.requireNonNull(itemIds, "itemIds"));
        if (itemIds.isEmpty() || itemIds.stream().anyMatch(String::isBlank)) {
            throw new IllegalArgumentException("Invalid itemIds");
        }
    }
}

record Rejected(String reason) implements CheckoutResult {
    Rejected {
        reason = Objects.requireNonNull(reason, "reason").strip();
        if (reason.isEmpty()) {
            throw new IllegalArgumentException("reason must not be blank");
        }
    }
}

class CheckoutPrinter {
    static String describe(CheckoutResult result) {
        return switch (result) {
            case Accepted a -> "Accepted " + a.orderId()
                + " with " + a.itemIds().size() + " items";
            case Rejected r -> "Rejected: " + r.reason();
        };
    }
}
```

In this model:

- `CheckoutResult` restricts the known direct variants (`Accepted` and `Rejected`). Both records are implicitly `final`, so no further inheritance branches can appear beneath them.
- `Accepted` validates the order ID and snapshots the list of item IDs; `Rejected` validates the rejection reason.
- A `switch` over the sealed type can be checked by the compiler for exhaustiveness when no arbitrary subclasses can extend it.
- `switch (result)` with `result == null` is not handled by the two cases above; it throws `NullPointerException` under current switch semantics. If null is valid, design a `null` case or validate upfront.

**Type restriction (`sealed`)** and **state restriction (invariants + defensive copying)** are two independent layers of protection. `sealed` does not automatically make components immutable, and `record` does not automatically make a hierarchy sealed.

### 8.1. Do not force misplaced invariants onto a superclass or interface

Shared invariants genuinely belong to the common contract of the hierarchy; variant-specific invariants belong in each variant. For example, `Accepted` requires at least one item whereas `Rejected` has no item list. Do not force both variants to carry the same data just to use a single shared record with unrelated nullable fields.

If a new variant is added to the sealed hierarchy later, you must validate that variant's invariants and handle affected `switch` expressions. This is a benefit of modeling state explicitly from the start.

## 9. `equals`, `hashCode`, and mutable state

The `equals`, `hashCode`, and `toString` generated by the compiler for a record depend on its components. If a referenced component is a mutable object, the observable behavior of those methods **can change over time**.

```java
import java.util.ArrayList;
import java.util.List;

record UnsafeKey(List<String> parts) { }

List<String> source = new ArrayList<>(List.of("A"));
UnsafeKey key = new UnsafeKey(source);

int oldHash = key.hashCode();
source.add("B");
int newHash = key.hashCode();

System.out.println(oldHash == newHash); // Do not rely on this
```

If `UnsafeKey` is used as a key in a `HashMap` and the underlying list is mutated afterward, lookups may fail because the key's hash code changed after insertion into the map. An object used as a hash key needs stable equality and hash semantics for as long as it resides in the data structure.

```java
record StableKey(List<String> parts) {
    StableKey {
        parts = List.copyOf(parts);
    }
}
```

With a `List<String>` that is immutable in both structure and elements, `StableKey` has stable equality semantics. If a component contains mutable objects whose `equals`/`hashCode` depend on mutable state, `List.copyOf` alone is still insufficient.

### 9.1. Avoid customizing `equals` without updating `hashCode`

When designing custom equality (such as a record holding an array), you must customize `hashCode` consistently as well: two objects where `equals == true` **must** have the same hash code. At the same time, the record must maintain the Java API's copy invariant: a copy created from accessors and the canonical constructor must be `equals` to the original.

If equality requirements diverge too far from the meaning of "a value defined by its record components", consider using a regular class with a purposefully designed API instead of forcing a record into a model that is no longer transparent.

## 10. Testing invariants and defensive copying

It is not enough to test that a constructor rejects a few invalid values. You must test **before, during, and after** object creation, especially when inputs contain mutable components.

### 10.1. Recommended test-case table

| Category | Test case | Expected outcome |
| --- | --- | --- |
| Valid data | Record receives in-domain components | Instance is created; accessor values match |
| Null | Passing null to a required component | NPE with clear message when using `requireNonNull` |
| Numeric range | Passing negative values, min/max boundaries | Out-of-range values are rejected |
| Cross-component | `start >= end`, `min > max` | Constructor rejects |
| Normalization | Strings with outer whitespace | Record stores normalized form |
| Mutating source | Mutating list/array after creation | Record does not change |
| Mutating accessor output | Attempting `add`, `set`, or modifying returned array | Internal state does not change |
| Deep structure | Mutating element objects externally | Changes do not leak if contract requires deep immutability |
| Equality | Reconstructing a copy from accessors | `equals` and `hashCode` obey the contract |
| Hash key | Using as map key then mutating source input | Lookup remains stable |

### 10.2. Self-check example without external libraries

```java
import java.util.ArrayList;
import java.util.List;

public class RecordSafetyDemo {
    record SafeCart(List<String> products) {
        SafeCart {
            products = List.copyOf(products);
            if (products.isEmpty()) {
                throw new IllegalArgumentException("Cart must not be empty");
            }
        }
    }

    public static void main(String[] args) {
        List<String> input = new ArrayList<>(List.of("Book"));
        SafeCart first = new SafeCart(input);

        input.add("Pen");
        if (!first.products().equals(List.of("Book"))) {
            throw new AssertionError("Input alias leaked");
        }

        try {
            first.products().add("Bag");
            throw new AssertionError("Accessor must not expose mutable list");
        } catch (UnsupportedOperationException expected) {
            // Unmodifiable list: as designed.
        }

        SafeCart reconstructed = new SafeCart(first.products());
        if (!first.equals(reconstructed)
                || first.hashCode() != reconstructed.hashCode()) {
            throw new AssertionError("Record copy invariant violated");
        }

        try {
            new SafeCart(List.of());
            throw new AssertionError("Empty cart must be rejected");
        } catch (IllegalArgumentException expected) {
            // Invariant enforced.
        }

        System.out.println("All checks passed");
    }
}
```

This demonstration checks snapshotting, unmodifiable accessors, the non-empty list invariant, and equality after reconstructing the record. In real projects, turn these into named tests covering boundary data and behavior across all sealed variants.

## 11. Important limitations of record-level protection

### 11.1. No automatic "deep immutability"

A component may be an unmodifiable list that contains mutable objects, a map of lists, a multidimensional array, or objects with state-mutating APIs. To guarantee deep immutability, every path that can mutate data must be addressed through immutable designs or appropriate independent copying.

### 11.2. Snapshots do not replace multithreaded synchronization

Copying from a structure concurrently modified by another thread can observe inconsistent data or fail during the copy. Records do not automatically provide thread safety for the entire data-gathering process; callers must supply stable data at construction time, or use a dedicated synchronization/snapshot protocol.

### 11.3. Defensive copying has a cost

Copying collections or arrays is work proportional to the amount of data copied. Returning a cloned array on every accessor call can consume memory and CPU if invoked frequently. Under heavy load, measure on realistic workloads, choose value objects with suitable structures, or design read APIs that do not expose mutable references. Do not skip defensive copying as a premature optimization before clearly establishing the data ownership contract.

### 11.4. Do not confuse immutability with external validation

A record can enforce internal conditions when creating a valid instance, while conditions depending on external systems must still be checked at appropriate boundaries. For example, a non-empty ID is an internal invariant; whether that ID already exists in a database is a separate concern that can change over time.

## 12. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming `final` fields make a list immutable | Caller adds/removes elements through reference | Use `List.copyOf`/`Map.copyOf` or an appropriate snapshot |
| Validating a list without copying it | Object transitions to invalid state after construction | Copy first, then validate the snapshot |
| Cloning an array only in the constructor | Default accessor returns internal array | Override the accessor to return a clone |
| Cloning an array only in the accessor | Caller can still mutate the stored input array | Clone in both constructor and accessor |
| Two-way array cloning with default `equals` | Fails to preserve value-based copy invariant | Customize `equals`/`hashCode` or use a suitable collection type |
| `List.copyOf` on a list of mutable elements | Elements can still mutate | Switch to immutable elements or copy each element |
| `Map.copyOf` on a map of mutable lists | Mutations to nested lists remain observable | Snapshot every layer containing mutable references |
| Using `Collections.unmodifiableList` on a shared list | View still reflects mutations in backing list | Create an independent copy, then wrap or use `List.copyOf` |
| Writing `this.component = ...` in compact constructor | Compilation error | Reassign the component parameter; let the compiler assign the field |
| Customizing `equals` without customizing `hashCode` | Violates equality/hash contract | Update both methods consistently |
| Using a record with mutable hash as a `HashMap` key | Unstable lookups | Ensure all components participating in equality/hash are immutable |
| Thinking `sealed interface` makes child records immutable | Mutable components can still leak state | Validate and defensively copy in each variant |

## 13. Safe record design checklist

Before publishing a record in an API, answer the following questions:

1. What are the record's invariants? Are per-component constraints and cross-component relationships clearly expressed?
2. Do all initialization paths go through a canonical constructor that validates the data?
3. Do any components reference mutable objects? If so, has input aliasing been blocked?
4. Do any accessors return references capable of mutating internal state?
5. If a component is a collection, are the **elements** inside it immutable?
6. If a component is an array, do `equals`/`hashCode`/`toString` match value semantics and the record copy invariant?
7. When snapshotting nested collections, have all mutable layers needing protection been snapshotted?
8. Does code rely on iteration order of `Map.copyOf` or permit nulls contrary to the API rules?
9. Do all invariants continue to hold after callers modify source data or attempt to mutate accessor outputs?
10. If the record is a variant of a sealed hierarchy, are invariants enforced per variant and do `switch` statements handle all valid states?

**Core principle:** *Validate the snapshot you store, and never expose mutable state that can break the invariant.* Records make defining data models concise, yet the responsibility for safeguarding data consistency remains with API design.

## Official references

- [Java SE 27 API — java.lang.Record](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Record.html): record shallow immutability, canonical constructors, equality, and copy invariant.
- [Java Language Specification 27 — §8.10 Record Classes](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.10): record components, members, and constructors.
- [Java Language Specification 27 — §8.10.4.2 Compact Canonical Constructors](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.10.4.2): implicit parameters, normalization, and post-constructor field assignment.
- [Java SE 27 API — List.copyOf](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): unmodifiable list snapshots, null rules, and shallow elements.
- [Java SE 27 API — Map.copyOf](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html#copyOf(java.util.Map)): map snapshots, null rules, and iteration order.
- [Java SE 27 API — Set.copyOf](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection)): set snapshots, null element rules, and duplicates.
- [Java SE 27 API — Arrays](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Arrays.html): comparing, hashing, and working with arrays.
- [Java Language Specification 27 — sealed and permitted direct subclasses](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.1.6): restricting direct inheritance variants.
