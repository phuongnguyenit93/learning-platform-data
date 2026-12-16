# Confusing Java Records or `final` Fields with Deep Immutability

## Lesson Objectives

A developer converts `class Order` into `record Order(...)`, marks fields `final`, and concludes: "Order data is now immutable; we can use it as a cache key, share it across multiple workers, and read it concurrently without further thought." That conclusion **can be wrong** whenever a component is a `List`, array, `Map`, `Date`, `StringBuilder`, or any other object with mutable state.

In Java, **`final` prevents reassigning a variable or reference field**, while **`record` provides a value-carrying type with `private final` component fields and automatically generated methods**. Neither **automatically freezes the entire object graph** they point to. The pitfall in the **Common Pitfalls** chapter is **"Confusing Java records or `final` fields with deep immutability."**

In **Data Oriented Programming (DOP)**, we want clear data contracts, reduced uncontrolled mutable state propagation, processing separated from storage structures, and clarity on **who owns writable data**. Therefore, choosing `record`, `final`, or unmodifiable collections must go hand in hand with **alias control, defensive copying, value-type design, snapshots, and testing**. When working with ECS, SoA, batching, SIMD, or concurrent pipelines, this ownership discipline becomes even more critical.

After this lesson, you will be able to:

1. Distinguish **final reference**, **unmodifiable API**, **shallow immutability**, **deep immutability**, **snapshot**, and **thread safety**.
2. Explain how a Java `record` generates constructors, accessors, `equals`, `hashCode`, and `toString`, along with their limitations.
3. Construct examples showing a `final List` or a record holding `byte[]` still changing contents via aliases.
4. Compare `Collections.unmodifiableList`, `List.copyOf`, `List.of`, and copying nested elements.
5. Write contract-safe records using **compact canonical constructors**, input validation, and defensive copies.
6. Protect arrays by **copying both on input and on output** and understand the equality trap for records containing arrays.
7. Recognize `HashMap` keys whose `hashCode` shifts due to mutable fields and the consequences.
8. Use stable value types like `String`, `Instant`, and properly designed nested records.
9. Produce new snapshots via `with...`/pure transforms, or publish via `AtomicReference` with clear ownership.
10. Weigh copy cost, structural sharing, hot/cold data, AoS/SoA, and buffer lifecycles.
11. Design tests proving data does not change even when sources and accessor return values are mutated.
12. Know when **controlled mutable memory regions are acceptable** without confusing them with deep immutability.

> **Scope:** examples use Java 17; `record`, `List.copyOf`, `Map.copyOf`, and `java.time.Instant` are available in this version. All code samples are for illustration and conceptual logic only, without claiming prior compilation or benchmarking here. Standalone snippets may need matching `import` statements and filenames when practiced.

## 1. Immutability at What Level?

**Immutability** is the guarantee that a value cannot change in any way observable by parties holding references to it. However, there are several distinct levels:

| Concept | What Is Guaranteed | What Is **Not** Automatically Guaranteed |
| --- | --- | --- |
| Local `final` variable | The variable cannot be reassigned after assignment | The referenced object will not change |
| `final List<T>` field | The field will not point to another `List` after valid initialization | List elements cannot be added, removed, or modified |
| `record` | `private final` component fields; value-based accessors and methods generated from components | Component objects are immutable |
| `Collections.unmodifiableList(list)` | Cannot modify through **that wrapper** | Nobody can modify the source `list`; elements are immutable |
| `List.copyOf(list)` | An **unmodifiable** `List` isolated from structural changes to a typical source collection | Inner element objects are immutable |
| Defensive array copy | Byte copy isolated from input/output arrays | Record equality semantics automatically compare array contents |
| Deep immutability | All state observable through the object graph remains stable | Operations on the graph are automatically fast or free of synchronization if other mutable sources exist |
| Immutable snapshot | Readers see an unchanging version of data during the snapshot lifetime | Every reader sees the **latest** version or multi-aggregate updates are atomic |

A practical way to understand **deep immutability**: from a published object, no valid access path—including previously held aliases—can alter **the state readers observe through that object**. Nested objects must be genuinely immutable or **copied/isolated without leaking write access**.

This **differs** from "no setters on the outer class." A setter on an **inner** object can still alter what the outer record returns.

### Dangerous Alias Diagram

~~~mermaid
flowchart TD
    A["Mutable source List"] --> B["record Order: final lines reference"]
    A --> C["Producer holds alias"]
    B --> D["Reader calls lines()"]
    C -->|"add / modify element"| A
    D -->|"observes change"| A
~~~

The record's field was never reassigned, yet **the object the field points to was modified**. The record is not yet an independent snapshot.

## 2. The `final` Keyword Does Not Freeze the Referenced Object

Minimal example:

~~~java
import java.util.ArrayList;
import java.util.List;

class FinalReferenceDemo {
    static void run() {
        final List<String> labels = new ArrayList<>();
        labels.add("todo");
        labels.add("urgent");    // Valid: mutates the List object's contents.

        // labels = new ArrayList<>(); // Compile error: reassigning final.

        final int[] counts = { 1, 2, 3 };
        counts[0] = 99;          // Valid: mutates array element.

        // counts = new int[] { 4 };  // Compile error: reassigning final.
    }
}
~~~

`final` applies to **the variable or field**, not recursively to what it references. For a primitive such as `final long x = 42L`, the variable's value cannot be reassigned, so it often looks "immutable." For `final MutableBox box`, the address the variable points to is fixed, yet `box.setValue(...)` can still be called.

A `final class` only prevents subclassing that class. It does not automatically forbid mutable fields, setters, static mutable state, or aliases to external collections.

## 3. What Does a Record Actually Provide?

Consider a simple record:

~~~java
record Measurement(int sensorId, double valueC) { }
~~~

Java provides a clear representation: two components, corresponding `private final` fields, constructor, `sensorId()`/`valueC()` accessors, and `equals`, `hashCode`, and `toString` derived from the components. A record is an **implicitly `final`** class and cannot extend an arbitrary class; it can implement interfaces.

In Java, we use it as:

~~~java
Measurement m = new Measurement(101, 20.5);
System.out.println(m.sensorId()); // 101
System.out.println(m.valueC());   // 20.5

// m.sensorId = 102; // Invalid: component fields are private final.
~~~

With two **primitive** components, there are no mutable nested objects in those components. However, changing `double valueC` to `List<Double> valuesC` changes the picture immediately.

### A Record Describes Data, Not a "Deep Freeze"

~~~java
import java.util.List;

record Samples(List<Integer> values) { }
~~~

The default `values()` accessor returns **the exact `List` reference** stored inside. The default constructor retains the incoming reference; there is no automatic deep copy. If the input `List` is mutable, both the creator and anyone calling the accessor can mutate it.

Nor does a record automatically verify that `values` is non-null, non-empty, contains valid elements, or uses consistent units. **Domain contracts must be written explicitly.**

## 4. Two Paths to Mutate a Record Holding a List

First, the bug:

~~~java
import java.util.ArrayList;
import java.util.List;

record UnsafeBasket(List<String> items) { }

class BasketDemo {
    static void run() {
        List<String> source = new ArrayList<>();
        source.add("P-01");

        UnsafeBasket basket = new UnsafeBasket(source);
        source.add("P-02");

        System.out.println(basket.items()); // [P-01, P-02]

        basket.items().clear();
        System.out.println(source.size());   // 0
    }
}
~~~

There are two mutation paths:

1. **The source side** still holds `source` and modifies the `List` that the record also references.
2. **The reader side** calls `basket.items()`, receives the `List`, and mutates it.

Neither `record` nor `final` fields close either of those paths.

### Wrong Fix 1: Wrapping Only in an Unmodifiable View

~~~java
import java.util.Collections;
import java.util.List;

record ViewBasket(List<String> items) {
    public ViewBasket {
        items = Collections.unmodifiableList(items);
    }
}
~~~

Accessor callers cannot invoke `add/remove` through the wrapper. However, `Collections.unmodifiableList(items)` is a **view** over the source `List`. If the producer still holds an `ArrayList` and mutates it, the contents of `basket.items()` still change.

### Right at the List Level: `List.copyOf`

~~~java
import java.util.List;
import java.util.Objects;

record ListBasket(List<String> items) {
    public ListBasket {
        Objects.requireNonNull(items, "items");
        items = List.copyOf(items);
    }
}
~~~

In the *compact canonical constructor*:

- Parameter `items` is the input.
- `items = List.copyOf(items)` replaces the parameter value with a `List` that is **unmodifiable through its API** and **isolated from structural mutations to the source `List`**.
- After the constructor body finishes, Java assigns the normalized parameters to their corresponding component fields.
- The default `items()` accessor returns that `List`; because the `List` does not allow mutation, **no extra copy is needed in the accessor** provided its elements are also immutable.

**Caveat:** `List.copyOf` is an **element-shallow copy**. It may reuse an existing `List` instance that is already unmodifiable, so do not rely on result identity. What matters is the unmodifiable contract and that structural changes to ordinary source collections do not leak into the snapshot.

### Similarly: `Map` and `Set`

`Map.copyOf(map)` produces an unmodifiable map and `Set.copyOf(set)` produces an unmodifiable set. Still, **keys/values or elements that are mutable objects can still change state**. `Map.copyOf` does not guarantee iteration order matching the source map; if order carries business meaning, choose a representation that explicitly preserves order under a clear contract.

**Null policy:** `List.copyOf` rejects `null` elements, and `Map.copyOf` rejects `null` keys or values; both reject null source collections. Replacing legacy code with `copyOf` can therefore fail on historical data containing nulls. You must **decide an explicit null/absent policy** rather than silently filtering data out.

## 5. Comparison Table of "Read-Only" List Approaches

Suppose we have:

~~~java
List<String> source = new ArrayList<>(List.of("A"));
~~~

| Approach | Modifiable Directly Through Result? | When `source` Is Mutated Afterward? | Are Mutable Elements Frozen? |
| --- | --- | --- | --- |
| `source` | Yes | Result changes too | No |
| `Collections.unmodifiableList(source)` | No | **Result still changes too** | No |
| `Collections.unmodifiableList(new ArrayList<>(source))` | No | Does not reflect structural edits to `source` | No |
| `List.copyOf(source)` | No | Does not reflect structural edits to `source` | No |
| `List.of("A","B")` | No | No mutable source `List` is used in this example | No if provided elements are mutable objects |
| `source.stream().toList()` (Java 16+) | No | Does not reflect structural edits to `source` on the created result | No |

Key point: **"unmodifiable" speaks only to mutation operations through that reference**. It does not prove the inner values cannot change via another alias.

### Experiment Distinguishing a View from a Snapshot

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

class ListSnapshotDemo {
    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("A"));
        var view = Collections.unmodifiableList(source);
        var snapshot = List.copyOf(source);

        source.add("B");

        System.out.println(view);     // [A, B]
        System.out.println(snapshot); // [A]

        // view.add("X");     // Throws UnsupportedOperationException.
        // snapshot.add("X"); // Throws UnsupportedOperationException.
    }
}
~~~

**A shallowly immutable list snapshot** is not necessarily a **deeply immutable object graph snapshot**. For deep immutability, you must inspect **each element type**.

## 6. An Order Record With an Explicit Immutability Contract

First, choose **value components** that contain no mutable references:

- `String sku` and `String id` are immutable types.
- `int quantity` and `long unitPriceVnd` are primitives.
- Each `Line` is a record with immutable components.
- `Order` holds a `List` of `Line`, snapshotted with `List.copyOf`.
- The total calculation uses `Math.multiplyExact` and `Math.addExact` to avoid silent `long` overflow.

### Complete Java 17 Example Ready for `OrderDemo.java`

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record Line(String sku, int quantity, long unitPriceVnd) {
    public Line {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("empty sku");
        }
        if (quantity <= 0 || unitPriceVnd < 0) {
            throw new IllegalArgumentException("Invalid line");
        }
    }

    public long subtotalVnd() {
        return Math.multiplyExact((long) quantity, unitPriceVnd);
    }
}

record Order(String id, List<Line> lines) {
    public Order {
        Objects.requireNonNull(id, "id");
        if (id.isBlank()) {
            throw new IllegalArgumentException("empty id");
        }

        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Order must have lines");
        }

        // Line elements are also immutable value types.
        lines = List.copyOf(lines);
    }

    public long totalVnd() {
        long total = 0L;
        for (Line line : lines) {
            total = Math.addExact(total, line.subtotalVnd());
        }
        return total;
    }
}

public class OrderDemo {
    public static void main(String[] args) {
        List<Line> input = new ArrayList<>();
        input.add(new Line("P-01", 2, 120_000L));
        input.add(new Line("P-02", 1, 80_000L));

        Order order = new Order("O-101", input);
        input.clear(); // Mutate source List after Order is constructed.

        System.out.println(order.lines().size()); // 2
        System.out.println(order.totalVnd());     // 320000

        Order same = new Order("O-101", List.of(
            new Line("P-01", 2, 120_000L),
            new Line("P-02", 1, 80_000L)
        ));
        System.out.println(order.equals(same));   // true

        try {
            order.lines().clear();
            throw new AssertionError("Should not allow clear");
        } catch (UnsupportedOperationException expected) {
            System.out.println("List is protected");
        }
    }
}
~~~

The result `320,000 VND` uses the historical line prices: `2×120,000 + 1×80,000 = 320,000`. The `unitPriceVnd` field in this example is a **non-negative integer in VND**, not a `double` with an arbitrary currency.

Given this exact graph `Order → List<Line> → String, primitive` and no mutable aliases to those components, we can treat **the domain state of `Order` as deeply immutable** within this contract.

### Why Is `List.copyOf` in `Order` Necessary?

If `lines = List.copyOf(lines)` is omitted, the creator still holds `input` and can `clear/add` after `Order` is constructed. Conversely, if `List.copyOf` is kept while `Line` is changed into a class with setters, `Order` is still **not deeply immutable**. You cannot deduce graph state solely from the outermost class.

### What Else Would a Real Product Need?

This lesson does not build a complete checkout system: production might need max line limits, tax rules, discounts, currencies, duplicate SKU rejection, order status, and authorization. The lesson here is: **check invariants in constructors and store safe copies**, rather than treating a record as "immutable" by keyword alone.

## 7. `List.copyOf` Does Not Make Nested Objects Immutable

Consider a mutable element type:

~~~java
import java.util.List;

record BadAliases(List<StringBuilder> labels) {
    public BadAliases {
        labels = List.copyOf(labels);
    }
}

class NestedAliasDemo {
    static void run() {
        StringBuilder sourceLabel = new StringBuilder("Lan");
        BadAliases x = new BadAliases(List.of(sourceLabel));

        sourceLabel.append(" Anh");
        System.out.println(x.labels().get(0)); // "Lan Anh"

        x.labels().get(0).append("!");
        System.out.println(sourceLabel);        // "Lan Anh!"
    }
}
~~~

Elements cannot be added or removed via the accessor's `List`, yet **the element itself** is a `StringBuilder` with state-mutating methods. Worse, the source still retains an alias to it.

### Fix 1: Switch to Immutable Value Elements

~~~java
import java.util.List;
import java.util.Objects;

record UserLabels(List<String> values) {
    public UserLabels {
        Objects.requireNonNull(values);
        values = List.copyOf(values);
    }
}

class ValueElementDemo {
    static void run() {
        StringBuilder builder = new StringBuilder("Lan");
        UserLabels result = new UserLabels(List.of(builder.toString()));

        builder.append(" Anh");
        System.out.println(result.values()); // [Lan]
    }
}
~~~

`String` is immutable, and `builder.toString()` produces a string value from its state at the moment of the call. Callers outside cannot use a setter to mutate that string.

### Fix 2: Defend at Every Nested Level

Suppose each contact has a list of emails:

~~~java
import java.util.List;
import java.util.Objects;

record Contact(String name, List<String> emails) {
    public Contact {
        Objects.requireNonNull(name, "name");
        if (name.isBlank()) {
            throw new IllegalArgumentException("Empty name");
        }
        emails = List.copyOf(
            Objects.requireNonNull(emails, "emails")
        );
    }
}

record ContactBook(List<Contact> contacts) {
    public ContactBook {
        contacts = List.copyOf(
            Objects.requireNonNull(contacts, "contacts")
        );
    }
}
~~~

The path `ContactBook → List<Contact> → Contact → List<String> → String` is stable because **each level holds immutable or copied components**. Replacing `String email` with a mutable object without defending it reintroduces a mutation path.

### When the Source Is an Existing Mutable Class

You cannot always edit library code. When forced to receive a `MutableAddress` with setters, one solution is to **extract primitive and string data** into your own value type:

~~~java
class MutableAddress {
    private String city;

    MutableAddress(String city) { this.city = city; }
    String getCity() { return city; }
    void setCity(String city) { this.city = city; }
}

record AddressValue(String city) {
    public AddressValue {
        Objects.requireNonNull(city, "city");
    }

    static AddressValue from(MutableAddress src) {
        Objects.requireNonNull(src, "src");
        return new AddressValue(src.getCity());
    }
}
~~~

If another thread **is mutating `MutableAddress` while copying**, simply calling getters does not guarantee a consistent multi-field snapshot. You need a **synchronization/ownership protocol when reading the source**, then convert it into a stable value representation. Copying severs aliases **after** receiving a valid, consistent input; it does not replace concurrency control.

## 8. `Map` Nesting `List`: `Map.copyOf` Also Protects Only the Outer Layer

Dangerous example:

~~~java
import java.util.List;
import java.util.Map;

record WrongSettings(Map<String, List<String>> groups) {
    public WrongSettings {
        groups = Map.copyOf(groups);
    }
}
~~~

Callers cannot `put` new keys through `groups()`, but if `groups.get("tags")` is a mutable `ArrayList`, the inner list still mutates. A snapshot must copy down to **every level holding mutable state**.

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

record Settings(Map<String, List<String>> groups) {
    public Settings {
        Objects.requireNonNull(groups, "groups");

        Map<String, List<String>> copy = new HashMap<>();
        for (var entry : groups.entrySet()) {
            String key = Objects.requireNonNull(entry.getKey());
            List<String> values = List.copyOf(
                Objects.requireNonNull(entry.getValue())
            );
            copy.put(key, values);
        }
        groups = Map.copyOf(copy);
    }
}
~~~

In this graph, `String` and the child `List`s are unmodifiable, and the outer `Map` is unmodifiable. Thus, mutating the source `Map` or an inner `List` does not leak into `Settings` after construction completes—**provided the copy reads the source from a consistent state**.

If the domain needs **key ordering**, `HashMap`/`Map.copyOf` is not suitable for preserving order. Model ordering in a contracted type (such as a `List` of sorted value entries or an ordered collection protected by copying).

## 9. Arrays: Must Copy on Both Input and Accessor

Java arrays always allow mutating elements, regardless of whether the array is held by a `final` field or a record component.

~~~java
record UnsafePacket(byte[] payload) { }

class UnsafePacketDemo {
    static void run() {
        byte[] input = { 1, 2, 3 };
        UnsafePacket p = new UnsafePacket(input);

        input[0] = 9;         // Mutated via source alias.
        p.payload()[1] = 8;   // Mutated via accessor.
        System.out.println(p.payload()[0]); // 9
        System.out.println(p.payload()[1]); // 8
    }
}
~~~

### Array Record With Two-Way Defensive Copy

~~~java
import java.util.Objects;

record Packet(byte[] payload) {
    public Packet {
        Objects.requireNonNull(payload, "payload");
        payload = payload.clone(); // Sever input alias.
    }

    public byte[] payload() {
        return payload.clone();    // Do not leak output alias.
    }
}

class PacketDemo {
    static void run() {
        byte[] source = { 1, 2, 3 };
        Packet p = new Packet(source);

        source[0] = 9;
        byte[] returned = p.payload();
        returned[1] = 8;

        System.out.println(p.payload()[0]); // 1
        System.out.println(p.payload()[1]); // 2
    }
}
~~~

**Why are both needed?** Copying only during construction still lets the accessor leak the internal array; copying only on read still lets the source mutate the internal array after the record is built.

`byte[].clone()` copies **primitive elements**, which suffices to protect a byte payload. However, `MutableCell[].clone()` only copies **an array of references**, leaving the `MutableCell` instances shared. With arrays of mutable objects, you must copy each element or switch to an appropriate value type.

### Be Careful With `ByteBuffer` and Read-Only Views

`ByteBuffer.asReadOnlyBuffer()` returns a view that cannot be written **through that view**, yet it may **share backing bytes** with the original buffer. If the old owner keeps writing to the buffer, readers can observe changes. This is an unmodifiable view, **not a defensive copy**. When you need a snapshot, enforce ownership or copy the bytes into separate storage.

### Cost of Accessors Returning a New Array

Every call to `p.payload()` allocates a new array of payload length. That may be acceptable at a **public API boundary**, but very expensive inside a hot loop. A well-designed API can offer controlled read operations, a read-only byte buffer with guaranteed ownership, or copy once into a snapshot; never switch to returning a mutable alias just to make a benchmark faster when the contract requires immutability.

## 10. Record `equals`/`hashCode` With Arrays and Mutable Data

Java records generate `equals`/`hashCode` from their components. For an **array component**, Java arrays do not define content equality; two distinct array objects with identical bytes **are not compared by content** in generated record equality.

~~~java
byte[] a = { 1, 2, 3 };
byte[] b = { 1, 2, 3 };

UnsafePacket x = new UnsafePacket(a);
UnsafePacket y = new UnsafePacket(b);

System.out.println(java.util.Arrays.equals(a, b)); // true
System.out.println(x.equals(y));                    // false
~~~

Even with `Packet` performing **two-way defensive copies**, generated `equals` still compares arrays by identity. Copying protects **state**; it does not automatically fix **comparison semantics**. Generated `toString` also does not print byte contents nicely like a hex string.

If array value equality is genuinely needed, you can **override `equals` and `hashCode` using `Arrays.equals`/`Arrays.hashCode`** over internal array state already protected from mutation:

~~~java
import java.util.Arrays;
import java.util.Objects;

record BytesValue(byte[] data) {
    public BytesValue {
        Objects.requireNonNull(data, "data");
        data = data.clone();
    }

    public byte[] data() {
        return data.clone();
    }

    @Override
    public boolean equals(Object other) {
        return this == other ||
            other instanceof BytesValue b &&
            Arrays.equals(data, b.data);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(data);
    }
}
~~~

Inside the `BytesValue` record body, field `b.data` can be read by another instance of the same class; there is no need to call the cloning accessor on every comparison. **If the internal array is exposed through any other path**, the object's hash can change after being used as a key, breaking the `Map` contract. This override is valid only if the invariant "internal array is never mutated after construction" truly holds.

### An Even Bigger Trap: A Mutable `List` Component

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

record MutableKey(List<String> parts) { }

class MutableKeyDemo {
    static void run() {
        List<String> parts = new ArrayList<>(List.of("tenant", "101"));
        MutableKey key = new MutableKey(parts);

        Map<MutableKey, String> cache = new HashMap<>();
        cache.put(key, "value");

        parts.add("v2"); // Changes contents of the List key points to.

        // hashCode and equals may differ from when it was put.
        // Lookup may fail or behave unpredictably.
        System.out.println(cache.get(key));
    }
}
~~~

`List.equals`/`hashCode` depends on element contents. When the `List` mutates, `MutableKey` can change its hash and **no longer reside in the matching lookup bucket**. Never use a record with a mutable component as a `HashMap` key expecting the `record` keyword to guarantee stability.

The fix:

~~~java
record StableKey(List<String> parts) {
    public StableKey {
        parts = List.copyOf(parts);
    }
}
~~~

Condition: here the elements are immutable `String`s. For a `List` holding custom mutable objects, deeper defense is still required.

## 11. Deep Immutability Does Not Mean "Nothing Changes in the System"

An immutable record **is not** an entity that never gets a new version. For example, an order at revision `7` is updated to revision `8`. A DOP design can produce **a new value** instead of mutating the old record:

~~~mermaid
flowchart LR
    A["Order snapshot v7"] --> B["Pure transform function"]
    C["Command: addLine"] --> B
    B --> D["Order snapshot v8"]
    A --> E["v7 readers still see old data"]
    D --> F["New readers see v8 once published"]
~~~

If each snapshot points only to truly immutable value objects, reusing an old `Line` in both v7 and v8 is **safe structural sharing**. If `Line` holds an uncopied mutable `List`, reusing that reference causes the old snapshot to change along with the new one.

Deep immutability is a property **of a published snapshot**; it does not mean the whole system cannot accept commands, write to a DB, or update an `AtomicReference` pointing to the current snapshot. Distinguish **state changing across versions** from **state being mutated behind the backs of readers already holding a version**.

## 12. Update With a New Record Instead of Mutating the Old Snapshot

If `Order` and `Line` from Section 6 are genuinely immutable, a command can be handled as a **pure transformation**: accept the current snapshot, validate the request, and return a new snapshot. There are no setters on the old `Order`, and no already-published `List` is mutated.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record VersionedOrder(long revision, Order order) {
    public VersionedOrder {
        if (revision <= 0) {
            throw new IllegalArgumentException("revision");
        }
        Objects.requireNonNull(order, "order");
    }
}

class OrderOperations {
    static VersionedOrder addLine(
        VersionedOrder current,
        Line added
    ) {
        Objects.requireNonNull(current, "current");
        Objects.requireNonNull(added, "added");

        // Mutable region exists only locally within the transformation.
        List<Line> nextLines =
            new ArrayList<>(current.order().lines());
        nextLines.add(added);

        // Order constructor creates an unmodifiable snapshot again.
        Order nextOrder = new Order(
            current.order().id(),
            nextLines
        );
        return new VersionedOrder(
            Math.addExact(current.revision(), 1L),
            nextOrder
        );
    }
}
~~~

Version v7 has two lines and totals **320,000 VND**. Adding line `("P-03", 1, 50,000)` produces v8 totaling **370,000 VND**; v7 still totals 320,000 VND.

~~~java
VersionedOrder v7 = new VersionedOrder(7L,
    new Order("O-101", List.of(
        new Line("P-01", 2, 120_000L),
        new Line("P-02", 1, 80_000L)
    ))
);
VersionedOrder v8 = OrderOperations.addLine(
    v7, new Line("P-03", 1, 50_000L)
);

System.out.println(v7.order().totalVnd()); // 320000
System.out.println(v8.order().totalVnd()); // 370000
System.out.println(v7.revision());          // 7
System.out.println(v8.revision());          // 8
~~~

`new ArrayList<>(old.lines())` copies **references** to the old `Line`s without deep-copying every `Line`. This is **safe structural sharing** because each `Line` holds immutable `String` and primitive values. If `Line` were a mutable class, the same pattern would **not isolate** the two snapshots.

**Cost:** for a `List` with `M` lines, creating a new `ArrayList` and calling `List.copyOf` takes `O(M)` reference work and memory, even though `Line` instances are shared. If `M` is huge and updated frequently, specialized persistent structures or another representation may be warranted. **Records do not automatically provide persistent collections.**

## 13. Multithreading: `final` Fields Do Not Replace Ownership and Publication

Two cases must be distinguished:

**A. The snapshot is deeply immutable.** Multiple threads can read the same snapshot without locks to protect it from mutation, provided the snapshot is **properly published** and no writable aliases remain in the graph.

**B. A record holding `final List<MutableThing>` or `final int[]` with remaining writable aliases.** The Java Memory Model provides special initialization guarantees for `final` fields if the constructor follows its rules, yet that **does not freeze the referenced object's contents or protect against subsequent mutations**. Races, mixed-version reads, or read errors can still occur.

### Publishing an Aggregate via `AtomicReference`

~~~java
import java.util.concurrent.atomic.AtomicReference;

class CurrentOrder {
    private final AtomicReference<VersionedOrder> current;

    CurrentOrder(VersionedOrder initial) {
        this.current = new AtomicReference<>(initial);
    }

    VersionedOrder read() {
        return current.get();
    }

    VersionedOrder append(Line line) {
        return current.updateAndGet(
            old -> OrderOperations.addLine(old, line)
        );
    }
}
~~~

`updateAndGet` uses compare-and-set and can **invoke the transformation function multiple times** when writers contend. Therefore, the passed function must **produce no external side effects**: do not send emails, write to a DB, update global counters, or publish events inside the lambda. `OrderOperations.addLine` only constructs a new object from its arguments, making it safe for retries.

A reader holding v7 still sees v7 consistently while another reader sees v8. This provides **snapshot consistency within one aggregate reference**; it does not automatically ensure atomicity across multiple orders, inventory, databases, and message brokers.

### Which Gaps Does `AtomicReference` Not Fix?

- If `VersionedOrder` contains mutable objects, `AtomicReference` only protects the **reference swap**, not nested components.
- If data is copied from a source being concurrently mutated without synchronization, the copy itself can be inconsistent.
- If a request requires reading the latest version, you need **read-your-writes** contracts, version tokens, or proper transactions.
- Revision numbers must actually be incremented and checked atomically on storage writes; merely having a `revision` field in a record is not enough.
- Retrying a pure function is safe regarding side effects, but the revision increment must belong to the snapshot actually accepted by CAS.

## 14. Java `Date`, `Instant`, `ByteBuffer`, and "Immutable-Looking" Types

Beyond `List` and arrays, other Java types vary in protection level:

| Type | Observable Mutable State? | Appropriate Usage |
| --- | --- | --- |
| `String` | No | Stable value component |
| `java.time.Instant` | No | Immutable point in time |
| `java.time.LocalDate` | No | Date without time zone |
| `java.util.Date` | Has `setTime` | Convert to `Instant` or copy two ways |
| `StringBuilder` | Has `append` | Convert to `String` on publish |
| `List.copyOf(...)` | Structure unmodifiable via returned `List` | Must inspect element types |
| `Map.copyOf(...)` | Keys/values may still be mutable | Copy or convert value types |
| `Optional<MutableThing>` | Wrapper does not deep-freeze thing | Use value types or copy |
| `byte[]` / `float[]` | Elements are writable | Copy or use owner/lease |
| `ByteBuffer.asReadOnlyBuffer()` | Cannot write through view, may see backing changes | Copy or protect backing bytes |
| Record holding other records | Depends on nested graph | Audit every component |

### Mutable `Date` Inside a Record

~~~java
import java.time.Instant;
import java.util.Date;

record UnsafeEvent(Date happenedAt) { }
record Event(Instant happenedAt) { }

class EventDemo {
    static void run() {
        Date source = new Date(1_700_000_000_000L);
        UnsafeEvent old = new UnsafeEvent(source);
        source.setTime(0L);
        System.out.println(old.happenedAt().getTime()); // 0

        Instant timestamp =
            Instant.ofEpochMilli(1_700_000_000_000L);
        Event safe = new Event(timestamp);
        // timestamp.plusSeconds(5) returns a new Instant;
        // it does not mutate the value safe holds.
    }
}
~~~

If `Date` must be used due to a legacy library, copy both on input and on output:

~~~java
import java.util.Date;
import java.util.Objects;

record LegacyDateSnapshot(Date happenedAt) {
    public LegacyDateSnapshot {
        happenedAt = new Date(
            Objects.requireNonNull(happenedAt).getTime()
        );
    }

    public Date happenedAt() {
        return new Date(happenedAt.getTime());
    }
}
~~~

Remember: a constructor cannot guarantee a **consistent multi-field snapshot** of a mutable source if another thread is mutating that source concurrently. You need synchronization/ownership when reading the source. `Instant` also does not make a record reject null automatically; validate domain invariants when needed.

## 15. Serialization and DTOs: Record Types Do Not Replace Validation

When Java receives JSON, Avro, Protobuf, or ORM data, decoding layers may construct mutable lists/arrays/objects or omit fields. Deep immutability at runtime must be established **after data is decoded**.

~~~mermaid
flowchart TD
    A["Untrusted bytes / DB rows"] --> B["Decode by schema version"]
    B --> C["Validate nulls, ranges, invariants"]
    C --> D["Defensive copy / value normalization"]
    D --> E["Immutable domain Order"]
    E --> F["Pure transformation"]
    F --> G["New versioned snapshot"]
    G --> H["Encode / commit / publish"]
~~~

Questions to check in code reviews:

1. Does the deserializer library go through the canonical constructor/factory with validation and copying? Verify for your **actual version and configuration**.
2. If the wire carries `null`, missing fields, empty arrays, arrays containing null, or unknown fields, how does **each version's contract** handle it?
3. Does the caller or decode layer retain an alias to a `List`/array passed into the record?
4. Do accessors leak mutable handles or perform huge repeated clones when serializers call getters?
5. Should array components compare by **content** or identity? Does generated `equals` match domain semantics?
6. Do commands/records include `revision`, `schemaVersion`, and migration rules for legacy data?

**A v1 record where `null` means "unknown" cannot silently be stripped when `List.copyOf` rejects null elements.** Before changing the model, choose a migration policy, tagged union, or error-coded rejection; explicitly test absent/null cases.

## 16. DOP and Performance: Internal Mutability Is Not Bad Design

Data Oriented Programming **does not require** deep-copying every array on every processing step. What is required is **clear ownership scope for mutable data** and well-defined snapshot publication boundaries.

A motion-computation worker can hold exclusive ownership of `float[] x, y, vx, vy`, update millions of elements in batches, and publish results only after validating the full frame. While computing, those arrays are **intentionally mutable**. Wrapping them in `record Frame(float[] x, float[] y)` and handing it to a renderer **does not turn them into an immutable snapshot**.

~~~java
record Frame(long revision, float[] x, float[] y) { }
~~~

Risks:

- Producer keeps `x/y` and continues writing after publishing.
- Reader executes `frame.x()[0] = ...`, mutating the shared read buffer.
- `x.length` differs from `y.length`, or columns have mismatched slots.
- Revision stays unchanged while array elements are overwritten.
- Reader observes new `x` with old `y` due to torn writes.
- Generated `equals` compares array identity instead of positional contents.

### Strategies to Manage Lifecycles

| Approach | Core Contract | Cost / Tradeoff |
| --- | --- | --- |
| **Defensive copy on publish** | Readers get private buffers untouched by producer | `O(N)` copy, RAM/bandwidth/GC |
| **Double buffering + ownership** | Writer only writes unpublished buffer; reader holds lease until done | More live buffers, requires lease/generation |
| **Immutable/persistent collections** | Immutable nodes enable safe structural sharing | Node overhead, indirection, structure-dependent update cost |
| **Internally batched mutable** | Single owner writes hot buffers, never leaks writable aliases | Must not be labeled an immutable snapshot before publish |

**SoA** can improve locality when systems touch only a few columns; **ECS** can group entities by components; **SIMD** can accelerate uniform numeric loops when runtime/algorithm fit. None of these techniques automatically fixes ownership gaps. Benchmarks showing faster array loops must be paired with checks on **IDs/slots, revisions, write permissions, and outputs**.

### Avoid Copying Too Frequently

Cloning a 100 MiB `float[]` on **every accessor call in a hot loop** can be costly and spike GC. Conversely, one copy at an API boundary can be far cheaper than a race or data corruption. Choose **when ownership transfers**, rather than optimizing solely for "fewest copies."

Full-pipeline cost should measure `T_copy`, `T_transform`, `T_publish`, allocations, GC, synchronization, and read speed; a microbenchmark timing only the numeric loop is insufficient.

## 17. Deep Copy Is Not a Silver Bullet for Every Object Graph

"Just deep-copy the entire object graph" sounds like a universal solution, yet it runs into hard edge cases:

- **Time and RAM cost:** traversing and allocating every node and payload can cost `O(nodes + payload bytes)`.
- **Cyclic graphs:** `A → B → A` causes naive recursion without visited-node tracking to loop infinitely.
- **Shared identity:** two components pointing to the same object; naive deep copying creates two separate objects and breaks meaningful shared relationships.
- **External resources:** sockets, connections, locks, native handles, or file descriptors have no simple "value copy."
- **Security/authorization:** a reference to another entity may be a controlled access handle, not an arbitrary object to clone.
- **Concurrent mutation:** copying from a changing source can produce a snapshot combining fields that never coexisted in a single version.
- **Numeric checks and normalization:** cloning does not validate negative prices, bounds, version conflicts, or invalid data.
- **Nested collections:** `Map.copyOf` and `List.copyOf` handle one level at a time, not the entire graph automatically.

Therefore, DOP typically favors **domain-specific value types** and copying **to the exact level needing protection** rather than a contract-blind `deepCopy(Object)`. For `Order → List<Line>` with immutable `Line`s, copying the `List` suffices. For `Order → List<MutableLine>`, convert each `MutableLine` to a value representation or use another snapshot/ownership scheme.

For very large graphs needing partial updates, **persistent collections/structural sharing** may help. However, shared graph nodes are safe only if those nodes themselves never mutate after publication.

## 18. Alias-Breaking Tests: Verify What Can Actually Be Mutated

A test checking only `new Order(...).totalVnd()` is not enough. Actively test mutation paths that could violate immutability:

1. **After construction:** mutate the source `List`, source array, or source element objects.
2. **After accessor calls:** call `add/remove` on the `List`, modify bytes in a returned array, mutate nested objects.
3. **Value semantics:** do two separate instances with identical domain data compare equal, with matching hashes?
4. **Hash stability:** once a record is a `HashMap` key, can any alias alter its hash?
5. **Snapshot stability:** keep v7, produce v8, and verify every field of v7 remains unchanged.
6. **Validation:** test `null`, null elements, blank strings, overflow/negative prices, invalid IDs.
7. **Concurrency:** can producer/consumer mix frames or record versions? Are copies from mutable sources synchronized?
8. **Data layout:** when converting an object graph to SoA/ECS, are ordering, IDs/slots, and values preserved?

### A Java Test Without Depending on the `-ea` Flag

The snippet below assumes records `Line`, `Order`, `Packet`, `BytesValue`, and `VersionedOrder` above are in the same package at compile time; this is standalone test code `ImmutableOrderChecks.java`.

~~~java
import java.util.ArrayList;
import java.util.List;

public class ImmutableOrderChecks {
    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static void mustReject(Runnable action, String message) {
        try {
            action.run();
        } catch (UnsupportedOperationException expected) {
            return;
        }
        throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<Line> source = new ArrayList<>();
        source.add(new Line("P-01", 2, 120_000L));
        source.add(new Line("P-02", 1, 80_000L));

        Order first = new Order("O-101", source);
        source.clear();

        check(first.lines().size() == 2, "Source mutated List");
        check(first.totalVnd() == 320_000L, "Wrong total");
        mustReject(
            () -> first.lines().add(new Line("X", 1, 1L)),
            "Accessor List is mutable"
        );

        Order same = new Order("O-101", List.of(
            new Line("P-01", 2, 120_000L),
            new Line("P-02", 1, 80_000L)
        ));

        check(first.equals(same), "Value equality");
        check(first.hashCode() == same.hashCode(), "Hash contract");

        byte[] raw = { 1, 2, 3 };
        Packet packet = new Packet(raw);
        raw[0] = 99;
        byte[] copied = packet.payload();
        copied[1] = 88;

        check(packet.payload()[0] == 1, "Leaked input alias");
        check(packet.payload()[1] == 2, "Leaked accessor alias");

        BytesValue a = new BytesValue(new byte[] { 1, 2, 3 });
        BytesValue b = new BytesValue(new byte[] { 1, 2, 3 });
        check(a.equals(b), "Byte content equality");
        check(a.hashCode() == b.hashCode(), "Byte content hash");

        VersionedOrder v7 = new VersionedOrder(7L, first);
        VersionedOrder v8 = OrderOperations.addLine(
            v7, new Line("P-03", 1, 50_000L)
        );
        check(v7.order().totalVnd() == 320_000L, "v7 mutated");
        check(v8.order().totalVnd() == 370_000L, "v8 wrong");
        check(v8.revision() == 8L, "wrong revision");

        System.out.println("PASS: immutable snapshots");
    }
}
~~~

Java `assert` only runs when the JVM enables assertions with `-ea`. To prevent alias checks from being skipped due to runtime flags, the code above uses `check`, which always throws `AssertionError` on failure.

### Property-Based and Mutation Testing

- Generate many valid `List<Line>` inputs, construct `Order`, then `clear/add` the source `List`; line count and total must remain unchanged.
- Generate many byte arrays, copy into `BytesValue`, then mutate both the source and returned arrays; value and hash must stay stable.
- For nested `Map`/`List` graphs, attempt mutations at every level of the object graph.
- Keep snapshot v7 and build v8 repeatedly, including retried commands; v7 must never change.
- Compare AoS and SoA on the same snapshot, checking every value, ID, and revision rather than just a total checksum.
- Test concurrency separately with writers and readers following the ownership protocol. Single-threaded unit tests **do not prove** absence of data races.

No single test proves deep immutability across every JVM object; test **the concrete alias paths of your specific model**.

## 19. Checklist Before Declaring a Record "Immutable"

| Question | Required Evidence |
| --- | --- |
| Is each component primitive or reference? | List actual types and mutability scope |
| Are `List`/`Map` copied or merely wrapped in views? | Constructor / source-mutation fixtures |
| Are all nested elements immutable? | Type audit at every level |
| Are arrays copied on both input and output? | Tests mutating bytes from both sides |
| Are there shared aliases to mutable objects outside the graph? | Ownership audit, mutation tests |
| Does the constructor validate invariants and nulls? | Valid/invalid input tests |
| Do `equals`/`hashCode` match domain semantics? | Two independent instances test; array value case |
| Is the record used as a `Map`/cache key? | Hash stability across the key's lifetime |
| Can the source mutate during copying? | Locking/transaction/snapshot protocol |
| Is the snapshot published with proper happens-before? | `AtomicReference`/`volatile`/lock or infrastructure guarantee |
| Is read-your-writes required? | Revisions/tokens and stale contracts |
| Do hot buffers have owners/leases? | Never return mutable aliases if prohibited by contract |
| Do JSON/ORM/codecs go through validation? | Integration tests for actual library version |
| Have copy costs and GC been measured? | Allocation, latency, and peak RAM profiles |
| Is structural sharing safe? | Only share immutable value nodes |
| Have alias-breaking tests been written? | Source, accessor, nested, hash, and version checks |

If a mutable component **must** exist, describe the record as a **reference container with controlled write permissions**, rather than mislabeling it deeply immutable and thread-safe.

## 20. Common Implementation Mistakes

1. **Calling a `final List` an unchangeable list.** `final` only blocks reference reassignment.
2. **Assuming records deep-copy components by default.** The default constructor keeps the reference.
3. **Wrapping only with `Collections.unmodifiableList`**, leaving writes open through the source.
4. **Using `List.copyOf` on `List<MutableThing>` and calling the graph immutable.**
5. **Copying an array in the constructor while the getter returns the raw array.**
6. **Cloning an object array without copying mutable elements.**
7. **Assuming generated `equals` on a record with `byte[]` compares contents.**
8. **Using a record with a mutable `List` as a `HashMap` key**, causing unstable hashes.
9. **Assuming `final` guarantees thread safety** while another thread still holds a setter/alias.
10. **Using `AtomicReference` with an update function that has side effects**, even though CAS retries.
11. **Omitting null checks in constructors** thinking records validate automatically.
12. **Using recursive deep copy without handling cycles or shared identity.**
13. **Calling `ByteBuffer.asReadOnlyBuffer()` an independent copy.**
14. **Cloning large arrays on every accessor call in a hot loop**, causing heavy allocation/GC.
15. **Avoiding all internal mutability**, even when a worker has exclusive ownership and only publishes snapshots.
16. **Forgetting versions when sharing snapshots between readers/writers**, causing stale reads.
17. **Trusting a class named `Immutable` without testing nested state mutation.**
18. **Changing null policies when adding `List.copyOf`**, breaking historical data migration.
19. **Switching AoS/SoA layout and timing only the numeric loop**, ignoring conversion/ownership costs.
20. **Failing to measure multi-worker scenarios**, even though cache bandwidth, GC, and contention change.

## 21. Practice Exercises

**Exercise 1 — `final` reference.** Given `final List<String> tags = new ArrayList<>()`, is `tags.add("x")` valid? Is `tags = new ArrayList<>()` valid? Explain the difference.

**Exercise 2 — Record holding a `List`.** Write `record Basket(List<String> items)`, pass an `ArrayList`, and mutate the source after construction. What does the accessor return? Fix it using a compact constructor and `List.copyOf`.

**Exercise 3 — View vs. snapshot.** Create `Collections.unmodifiableList(source)` and `List.copyOf(source)`. Add an element to `source`; compare the view and snapshot contents. Why is a read-only wrapper not deep immutability?

**Exercise 4 — Nested mutable element.** Use `record Labels(List<StringBuilder> labels)` with `List.copyOf`. Try calling `append` from both source and accessor. Change the element type to preserve creation-time contents.

**Exercise 5 — Nested records.** For `ContactBook(List<Contact>)` and `Contact(String,List<String>)`, list the levels that must be copied. If an email is replaced with a custom class having setters, what must change?

**Exercise 6 — Two-way array copy.** Write `record Packet(byte[] payload)` copying the array on construction and return. Write tests mutating both input and output and verify the snapshot stays unchanged.

**Exercise 7 — Array equality.** What does generated `equals` return for two `UnsafePacket` instances holding different `byte[]` instances with identical bytes? Write `BytesValue` with `Arrays.equals`/`Arrays.hashCode` and alias defense.

**Exercise 8 — `HashMap` key.** Use `record Key(List<String> parts)` as a key, then mutate the source `List`. Why can lookup fail? Test a fix using `List.copyOf` with immutable `String`s.

**Exercise 9 — `Date` and `Instant`.** Explain why `record Event(Date happenedAt)` is not deeply immutable; fix it with `Instant` or two-way copying. Try mutating the source `Date` and accessor result.

**Exercise 10 — Money and invariants.** Use `Line`/`Order` to compute `2×120,000 + 1×80,000`. Test quantity 0, negative price, and `Math.multiplyExact` overflow; specify expected exceptions.

**Exercise 11 — Structural sharing.** From a two-line v7 snapshot, create v8 adding a 50,000 line. Which `Line` elements can be safely shared? Why must the old and new `List`s still be independently protected?

**Exercise 12 — `AtomicReference`.** Add an update command to `CurrentOrder`. Why must the `updateAndGet` lambda not send emails or write to a DB? Does `AtomicReference` freeze arrays inside an `Order`?

**Exercise 13 — Hot buffers in ECS.** What are four vulnerabilities in `record Frame(long revision,float[] x,float[] y)`? Propose double buffering with leases or snapshot copies with clear read/write ownership.

**Exercise 14 — `Map` nesting `List`.** To what level must `Map<String,List<String>>` be copied so source list mutations do not affect the snapshot? Write a test for it.

**Exercise 15 — Test matrix.** Design checks for source mutation, accessor mutation, nested mutation, equality, hash stability, and versioned snapshots. Which bugs does a test calling only `get` right after construction miss?

**Exercise 16 — Performance.** With one million entities, compare cloning every `float[]` per getter against owner-controlled batch mutability with per-frame snapshots. Measure copying, CPU, GC, locality, synchronization, and memory footprint.

**Exercise 17 — Cycles.** What happens to naive recursive deep copy on `A→B→A`? When should relationships be modeled via IDs and data snapshots instead of cloning graphs?

**Exercise 18 — Code review.** A team writes `record Config(Map<String,Object> options)` and believes `Map.copyOf` gives deep immutability. Point out the risks regarding mutable value objects, nulls, type contracts, serialization, and ownership; propose a more strictly schema-typed model.

## Key Takeaways

**`final` fixes the reference; `record` fixes the record's component fields; deep immutability is a stability contract across the entire observable object graph.** A record holding a `List`, array, `Date`, or element with setters can still be mutated from outside. `Collections.unmodifiableList` is usually just a view; `List.copyOf` protects the list level but **does not automatically deep-copy element objects**.

The **Data Oriented Programming** approach is: **define the data contract → pick appropriate value types → validate and defensively copy at boundaries → never leak writable aliases → ensure stable `equals`/`hashCode` → manage ownership, snapshots, and revisions → measure the full pipeline cost**. Mutable buffers inside a worker or ECS batch can be entirely appropriate when write permissions are controlled; however, **never use `record` or `final` keywords to hide mutations that readers can still observe**.
