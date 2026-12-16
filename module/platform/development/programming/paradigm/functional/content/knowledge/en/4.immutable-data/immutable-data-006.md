# Read-Only Collections, Unmodifiable Collections, and Truly Immutable Data

## 1. Equally "Unmodifiable" Does Not Mean the Same Thing

Suppose a method returns a list of products:

```java
List<String> products = catalog.products();
```

A user who only calls `get` and `size` might assume the list is "immutable." Yet many questions remain:

- Can the caller call `products.add("NEW")`?
- If adding fails, can **another reference** add a product and cause `products` to change?
- Can a `Product` inside the list have its price or name mutated?
- If there is a `List<List<Product>>`, are the inner sublists immutable?
- If the list resides inside a `record` or `final` field, are the objects it points to immutable?
- Are two threads reading the data safe if one thread is still mutating the source object?
- Once a "snapshot" is created, can we rely on it to calculate totals, compare with `equals`, or serve as a cache key?

These questions lead to **three distinct concepts**:

1. **Read-only access:** one party is granted reading capability, yet the data's state may change elsewhere.
2. **Unmodifiable collection:** structural modification operations **through this reference** are unsupported; this does not necessarily prevent another source from altering the observed contents.
3. **Truly immutable data:** once a value is constructed, no state-changing path can be observed through valid references to that value, including through nested objects inside.

This lesson belongs to the **Immutable Data** chapter of the **FUNCTIONAL_PROGRAMMING** module. The module's goal is learning functional programming thinking from pure functions, immutable data, higher-order functions, composition, and lazy evaluation to Functors/Monads, side effects, and trade-offs when applying functional style in software design.

In this lesson, we clarify **immutability at the API level, at the collection-structure level, and across the entire object graph**. Examples use **Java 17**, `List`, `Set`, `Map`, `Collections.unmodifiableList`, `List.copyOf`, `List.of`, `Stream.toList`, `record`, and JUnit 5 tests.

### Learning Objectives

After this lesson, you will be able to:

1. Precisely distinguish the three levels: "read-only", "unmodifiable", and "immutable".
2. Explain aliasing and its impact on referential transparency.
3. Distinguish **unmodifiable views** from **defensive snapshots**.
4. Properly use `List.of`, `List.copyOf`, `Collections.unmodifiableList`, `Arrays.asList`, and `Stream.toList`.
5. Understand why an unmodifiable List can still hold mutable elements.
6. Intentionally design Java `record`s/classes with shallow or deep immutability.
7. Protect data by copying at both ingress and egress boundaries.
8. Avoid bugs with nested collections, arrays, mutable Map keys, and Sets.
9. Analyze trade-offs regarding memory, complexity, structural sharing, and concurrency.
10. Test contracts with JUnit, including mutation scenarios via aliases and boundary cases.

## 2. Three-Level Map: Access Rights, Structure, and Graph

```text
                       SAME LIST?
                           │
           ┌───────────────┴───────────────┐
           ▼                               ▼
     Caller access                   Actual state
        rights                       of the object
           │                               │
   read-only via API?              can others mutate?
           │                               │
           ▼                               ▼
       READ-ONLY                     LIVE / IMMUTABLE?
           │                               │
   add/set forbidden?             inner elements mutable?
           │                               │
           ▼                               ▼
     UNMODIFIABLE                    DEEP IMMUTABILITY
           │                               │
           └───────────┬───────────────────┘
                       ▼
              EXPLICIT DATA CONTRACT
```

Look at three statements of increasing strength:

**Statement A:** "Code in the UI layer does not call list-mutating methods."

This may only be an **API usage convention**. Nothing guarantees the UI won't accidentally call `clear()` if the return type is still a mutable `List`.

**Statement B:** "If the UI calls `add` on the returned list, it gets `UnsupportedOperationException`."

This is a property of being **unmodifiable through the returned reference**. It says nothing about another alias still holding the backing List.

**Statement C:** "After creation, the list structure and all data the API considers part of this value cannot be altered from outside."

This is **value immutability** within a specific graph scope. You must inspect the collection, elements, nested fields, and every reference capable of mutating them.

### 2.1. Comparison Table

| Property | Read-only by API/convention | Unmodifiable view | Immutable snapshot with immutable elements |
| --- | --- | --- | --- |
| Caller should/may read | Yes | Yes | Yes |
| Caller mutates structure via returned reference | Depends on API/type | Unsupported | Unsupported |
| Another backing collection can change observed result | Possible | **Yes** | No, if structural snapshot is detached |
| Inner mutable elements can change | Possible | **Yes** | No, if elements are also made immutable |
| Depends on external aliases | Possible | Often yes | No, for the frozen graph |
| Safe to share across threads | Not automatically | Not automatically | Favorable if safely published |
| Cost to copy structure | Not required | Usually low | Can be O(n) |

**Important:** `List.copyOf` protects list structure; **it does not automatically make mutable elements immutable**. Thus, `List.copyOf` alone sits between column 2 and column 3 if elements are not yet immutable.

## 3. Read-Only Is an Access Right, Not Immutable State

Imagine an inventory system:

```java
final class Inventory {
    private final List<String> productCodes =
        new ArrayList<>();

    List<String> products() {
        return productCodes;
    }

    void receive(String code) {
        productCodes.add(code);
    }
}
```

The layer calling `products()` **only intends to read**, yet the returned object is the internal list itself. A caller can easily do:

```java
inventory.products().clear();
```

This corrupts `Inventory`'s state. A comment like `// please do not mutate` **is not a protection mechanism**.

### 3.1. Java `List` Does Not Separate a "Read-Only List" Type

The `java.util.List` interface includes both reading methods and mutating methods such as `add`, `remove`, `set`. Those mutating methods can be *optional operations*: an implementation is allowed to throw `UnsupportedOperationException`.

Thus, simply seeing the type:

```java
List<String> items;
```

cannot confirm whether `items` is mutable or unmodifiable. You must rely on the **actual contract and implementation**.

### 3.2. "I Didn't Call Any Setter" Guarantees Nothing

Two pieces of code can reference the same object:

```text
Inventory.productCodes ──┐
                         ▼
                   ArrayList
                         ▲
Inventory.products() ────┘
                         ▲
                     UI caller
```

As long as one path to the ArrayList retains write permission, another caller will observe changes. That is **aliasing**: multiple references to the same mutable state.

## 4. `Collections.unmodifiableList`: Blocking Mutation Through One Perspective

The Java standard library supports creating an **unmodifiable view**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(
    List.of("A", "B")
);

List<String> view =
    Collections.unmodifiableList(source);

view.get(0);           // "A"

// view.add("C");      // UnsupportedOperationException
// view.set(0, "Z");   // UnsupportedOperationException
```

Mutating methods through `view` are unsupported. However, this method **does not copy the source** in the sense of an independent snapshot.

### 4.1. Aliasing Still Exists

```java
List<String> source = new ArrayList<>(
    List.of("A", "B")
);

List<String> view =
    Collections.unmodifiableList(source);

source.add("C");

System.out.println(view);
// [A, B, C]
```

`view` changed its contents **without any mutating method being called through `view`**. That is why `Collections.unmodifiableList` must not be used as proof of an immutable snapshot when a source alias still retains write access.

### 4.2. When an Unmodifiable View Is the Right Choice

An API **intentionally providing a live view** into state changing over time:

```java
final class LiveInventory {
    private final List<String> codes =
        new ArrayList<>();

    private final List<String> readOnlyView =
        Collections.unmodifiableList(codes);

    List<String> productsLive() {
        return readOnlyView;
    }

    void receive(String code) {
        codes.add(code);
    }
}
```

Callers cannot mutate via `productsLive()`, yet will see newly received items on subsequent reads. This is a **read-only live view** contract, not an immutable snapshot.

**Warning:** when multiple threads exist, merely wrapping with unmodifiable **does not make the backing ArrayList thread-safe**. One thread iterating while another mutates can hit races or `ConcurrentModificationException` depending on circumstances. Providing a concurrent live view requires proper synchronization/snapshot design.

## 5. `List.copyOf`: Structural Snapshot Detached from Source

Java 10 introduced `List.copyOf`:

```java
List<String> source = new ArrayList<>(
    List.of("A", "B")
);

List<String> snapshot = List.copyOf(source);

source.add("C");

System.out.println(source);
// [A, B, C]

System.out.println(snapshot);
// [A, B]
```

`snapshot` is a **structurally unmodifiable** List representing the elements at copy time. Adding/removing/reordering `source` afterward does not change `snapshot`'s structure.

### 5.1. Two Wrong Inferences to Avoid

First, `List.copyOf` **does not deep-copy** elements. It retains element references in the snapshot.

Second, **do not rely on the instance identity** of the returned list. When the input is already a suitable immutable/unmodifiable List, the implementation may reuse the object rather than allocating a new List. The important contract is that **snapshot contents are not mutated by external mutable source changes**, not that `snapshot != source` in every case.

### 5.2. Nulls Are Part of the Contract

`List.copyOf` rejects `null` as an element and rejects a `null` source collection:

```java
List<String> values = new ArrayList<>();
values.add(null);

// List.copyOf(values); // NullPointerException
```

Therefore, switching from a nullable `ArrayList` to `List.copyOf` **can change the data policy**. Not every "return unmodifiable" refactor is behavior-preserving if nulls were valid in the source.

## 6. `List.of`: Creating an Unmodifiable Collection from the Start

Java 9 introduced the factory:

```java
List<String> colors =
    List.of("red", "green", "blue");
```

The created list forbids structural edits, and there is no external mutable backing `ArrayList` for callers to append to. When elements are immutable `String`s, this is a very convenient value to share.

```java
List<String> empty = List.of();
List<String> one = List.of("A");
List<String> many = List.of("A", "B", "C");
```

### 6.1. `List.of` Rejects Nulls

```java
// Throws NullPointerException:
List.of("A", null);
```

### 6.2. `List.of` Does Not Make Mutable Elements Immutable

```java
StringBuilder mutableName =
    new StringBuilder("Lan");

List<StringBuilder> names =
    List.of(mutableName);

mutableName.append(" Nguyen");

System.out.println(names.get(0));
// "Lan Nguyen"
```

You cannot call `names.add(...)`, yet **the element's contents** still change. The contract of standard Java immutable collections mainly governs **collection structure**, not deep immutability of the whole object graph.

### 6.3. Do Not Use Factory Result Identity as a Synchronization Lock

Collections from JDK immutable factories are *value-based*. Do not rely on `==`, identity hash codes, or `synchronized(list)` locks to assign them long-lived identity. Use `equals` for content comparison and a lock with a clear lifecycle if synchronization is needed.

## 7. `Arrays.asList`: Fixed-Size, Not an Immutable List

A common trap:

```java
String[] array = {"A", "B"};

List<String> fixed = Arrays.asList(array);

fixed.set(0, "X");   // Valid.
System.out.println(array[0]); // "X"

// fixed.add("C");   // UnsupportedOperationException
```

`Arrays.asList` returns a List **backed by an array**, with a fixed size: you generally cannot `add/remove` because arrays cannot resize, yet you can still `set` and alter values inside the array.

Two-way effect:

```java
array[1] = "Y";

System.out.println(fixed.get(1));
// "Y"
```

Table:

| API | `add/remove` | `set` | Do array/source changes reflect? |
| --- | --- | --- | --- |
| `Arrays.asList(array)` | Unsupported | Yes | Yes, shared backing array |
| `Collections.unmodifiableList(source)` | Unsupported via view | Unsupported via view | Yes, if source is mutated |
| `List.copyOf(source)` | Unsupported | Unsupported | No, for source structure after copy |
| `List.of(elements...)` | Unsupported | Unsupported | No, for List structure |
| `new ArrayList<>(source)` | Yes | Yes | No, for List structure after copy |

If an API requires an **unmodifiable snapshot**, `Arrays.asList` falls short. Choose `List.copyOf` or a copying approach with an appropriate null policy.

## 8. `Stream.toList()`: Structurally Unmodifiable Result with Specific Limits

Since Java 16:

```java
List<String> normalized = names.stream()
    .map(String::strip)
    .toList();
```

`Stream.toList()` returns a List **unmodifiable** by contract; mutating methods like `add`, `remove`, `set` throw `UnsupportedOperationException`. It is well-suited for producing a new result list from a pipeline.

### 8.1. Differs from `List.copyOf` on Null Elements

In Java 17, `Stream.toList()` **permits null elements**:

```java
List<String> values = Stream
    .<String>of("A", null, "B")
    .toList();

System.out.println(values.size());
// 3
```

Whereas:

```java
// Throws NullPointerException:
List.copyOf(values);
```

If a refactor replaces `stream().toList()` with `List.copyOf(...)` while data legitimately contains nulls, the results are no longer equivalent.

### 8.2. `Collectors.toList()` Has No Specific Mutability Guarantee

```java
List<String> values = names.stream()
    .collect(Collectors.toList());
```

Per the `Collectors.toList()` API, there are no guarantees on the type, mutability, serializability, or thread-safety of the returned List. Many JDK versions happen to return an `ArrayList`, yet **you should not rely on that detail as a contract**.

For an explicitly mutable List:

```java
List<String> mutable = names.stream()
    .collect(
        Collectors.toCollection(ArrayList::new)
    );
```

For an unmodifiable List that rejects null:

```java
List<String> immutableStructure = names.stream()
    .collect(Collectors.toUnmodifiableList());
```

`Collectors.toUnmodifiableList()` rejects null elements; `Stream.toList()` can contain nulls. This directly impacts testing and API choice.

### 8.3. Streams Do Not Automatically Make Elements Immutable

If a pipeline returns `List<MutableCustomer>`, using `toList()` locks only **the result structure**. A `MutableCustomer` can still have setters called; other aliases to that object can still mutate data.

## 9. Java 17 API Reference Table

| Creation method | Structure mutable? | Depends on source alias after creation? | Null elements | Notes |
| --- | --- | --- | --- | --- |
| `new ArrayList<>(source)` | Yes | No (structure) | Yes | Mutable snapshot, shallow copy |
| `Collections.unmodifiableList(source)` | Not via view | Yes | Follows source | Live view, not a snapshot |
| `Collections.unmodifiableList(new ArrayList<>(source))` | Not via view | No (structure) | Yes | Detached snapshot, allows null |
| `List.copyOf(source)` | No | No (structure) | No | Unmodifiable snapshot, shallow copy |
| `List.of(a,b)` | No | No backing source collection | No | Elements can still be mutable |
| `Arrays.asList(array)` | `set` allowed | Yes, backed by array | Yes | Fixed size |
| `Stream.toList()` | No | No, from source List edits after pipeline completes* | Yes | Materialized pipeline result |
| `Collectors.toList()` | Not guaranteed | No, from source List edits after collect* | Depends on collected values | Do not rely on mutability |
| `Collectors.toUnmodifiableList()` | No | No, from source List edits after collect* | No | Unmodifiable result |
| `Collectors.toCollection(ArrayList::new)` | Yes | No, from source List edits after collect* | Yes | Intentionally mutable |

`*`: with respect to **structural modifications to the source list after the collection step has completed**. Elements placed into the result **may still share the same mutable objects** and reflect internal mutations.

### 9.1. The Word "Immutable" Must Accompany Its Scope

Write clearly in API docs:

> "Returns a structurally unmodifiable list that snapshots order and elements at call time. Elements are immutable value objects."

This description is stronger and testable, unlike a vague comment "returns immutable List" when elements are entities with setters.

## 10. Aliasing: The Deep Root of "Self-Changing" Bugs

Consider:

```java
final class MutableProduct {
    private String label;

    MutableProduct(String label) {
        this.label = label;
    }

    String label() {
        return label;
    }

    void rename(String newLabel) {
        label = newLabel;
    }
}

MutableProduct product =
    new MutableProduct("Old");

List<MutableProduct> source =
    new ArrayList<>(List.of(product));

List<MutableProduct> snapshot =
    List.copyOf(source);

product.rename("New");
```

`snapshot.get(0).label()` is now `"New"`. Because:

```text
source ────────┐
               ▼
        MutableProduct(label="New")
               ▲
snapshot ──────┘
```

`List.copyOf` detached the **collection container**, yet did not create another `MutableProduct`.

### 10.1. "Shallow Immutability" vs. "Deep Immutability"

**Shallow immutability:** the outermost structure/container cannot change, yet objects referenced by the container can change.

**Deep immutability:** objects participating in the value's meaning cannot be mutated through aliases. Precisely speaking, you must define the **graph scope** and the types considered components of the value; a universal automatic deep copy for arbitrary Java objects does not exist out of the box.

### 10.2. This Is Not Only a Getter Problem

Aliasing can enter through:

- Collections passed to constructors.
- Collections returned from getters.
- Mutable elements inside a List.
- Lists nested inside a Map.
- Arrays inside a record/class.
- ORM entities with relationships to other objects.
- `HashMap` keys mutated after insertion.
- Closures/Suppliers retaining references to changing data.

An immutable design must inspect **every write path into data**, not just the `add` method of the outermost List.

## 11. `final` and `record` Do Not Automatically Create Deep Immutability

`final` prevents reassigning **the field's reference**, not mutating the object the field points to:

```java
final class Report {
    private final List<String> rows;

    Report(List<String> rows) {
        this.rows = rows;
    }

    List<String> rows() {
        return rows;
    }
}
```

Callers can still mutate the passed-in List or the List returned by the getter. Using `final` here only guarantees `rows` does not point to another object.

### 11.1. Records Have the Same Issue with Nested Collections

```java
record Order(List<String> items) {}

List<String> source = new ArrayList<>();
source.add("A");

Order order = new Order(source);
source.add("B");

System.out.println(order.items());
// [A, B]
```

Records auto-generate constructor/accessor/`equals`/`hashCode`/`toString` for components, yet do not deep-copy `List`. A record with mutable components **is not automatically a deeply immutable value**.

### 11.2. Creating Defensive Copies in Compact Constructors

```java
record Order(List<String> items) {
    Order {
        items = List.copyOf(items);
    }
}
```

Inside a **compact canonical constructor**, the parameter `items` is replaced with a snapshot; Java automatically assigns the final parameter value to the record field after the constructor body. This protects the List structure at creation time.

Because elements here are immutable `String`s, `Order` can be considered immutable with respect to list contents in this model.

**Important:** if the type were `List<MutableProduct>`, replacing with `List.copyOf` alone is not enough.

## 12. Defensive Copy on Input: Preventing Sources from Mutating Object Data

A constructor should make ownership clear:

```java
record Catalog(List<String> codes) {
    Catalog {
        codes = List.copyOf(codes);
    }
}
```

Concept test:

```java
List<String> input = new ArrayList<>(
    List.of("A")
);

Catalog catalog = new Catalog(input);

input.add("B");

System.out.println(catalog.codes());
// [A]
```

Without copying, the caller's reference retains permission to alter internal data.

### 12.1. Null Policy Does Not Vanish Automatically

`List.copyOf(null)` throws `NullPointerException`; a List containing `null` also throws. If the domain wants to express "no list" as empty, normalize explicitly at the boundary:

```java
List<String> normalized =
    raw == null
        ? List.of()
        : List.copyOf(raw);
```

This is a **new business rule**, not default behavior of `copyOf`. If `null` must be treated as an error, use `Objects.requireNonNull` and report the appropriate error.

## 13. Defensive Copy on Output: Preventing Callers from Mutating Internal State

Suppose a class needs a mutable List **internally** to append events:

```java
final class EventBuffer {
    private final List<String> events =
        new ArrayList<>();

    void add(String event) {
        events.add(event);
    }

    List<String> snapshot() {
        return List.copyOf(events);
    }
}
```

Each `snapshot()` returns an unmodifiable structure detached from subsequent changes to the source List.

```java
EventBuffer buffer = new EventBuffer();
buffer.add("A");

List<String> first = buffer.snapshot();

buffer.add("B");

List<String> second = buffer.snapshot();

System.out.println(first);  // [A]
System.out.println(second); // [A, B]
```

### 13.1. Snapshot Differs from Live View

If that method returned:

```java
return Collections.unmodifiableList(events);
```

then `first` **would also see "B"** after the buffer received the new event. That is a live-view contract, not a snapshot. Both options prevent callers from calling `add`, yet differ in **time and data stability**.

### 13.2. Returning Snapshots Under Concurrency Requires Controlling the Source

`List.copyOf(events)` does not automatically make an `ArrayList` being mutated by another thread into a safely synchronized snapshot. If multiple threads call `add`/`snapshot`, the class must use locks, an appropriate concurrent data structure, or an intentionally designed atomic snapshot strategy.

## 14. A Shallow Copy Can Still Be Mutated Through Elements

The following **is insufficient** if elements are mutable:

```java
record Cart(List<MutableProduct> products) {
    Cart {
        products = List.copyOf(products);
    }
}
```

Because `MutableProduct` still has the `rename` setter, anyone holding a reference to a product can alter state inside `Cart` after `Cart` is constructed.

### 14.1. Convert to Immutable Value Objects

```java
record ProductSnapshot(
    String code,
    String label,
    long priceCents
) {
    ProductSnapshot {
        Objects.requireNonNull(code, "code");
        Objects.requireNonNull(label, "label");

        if (priceCents < 0) {
            throw new IllegalArgumentException(
                "negative price"
            );
        }
    }
}
```

Creating snapshots from entities:

```java
List<ProductSnapshot> items = entities.stream()
    .map(entity -> new ProductSnapshot(
        entity.code(),
        entity.label(),
        entity.priceCents()
    ))
    .toList();
```

If `entity.code()` and `entity.label()` return `String`s and integers read consistently, `ProductSnapshot` holds components whose types are all immutable. This **separates the product price meaning at snapshot time from the entity** continuing to change in the DB/ORM.

### 14.2. You Must Know Which Fields Form the Value

If quoting decisions need both `currency` and `taxPolicyVersion`, yet the snapshot stores only price and name, it **lacks sufficient information** to preserve calculation correctness. Immutability cannot rescue a model missing domain fields.

## 15. Nested Collections: Must Freeze Every Level

With:

```java
List<List<String>> matrix;
```

wrapping only the outside:

```java
List<List<String>> outer =
    List.copyOf(matrix);
```

makes only **the list of rows** immutable. Each inner `List<String>` can still be edited if it is a mutable ArrayList.

```java
List<String> row = new ArrayList<>(
    List.of("A", "B")
);

List<List<String>> source =
    List.of(row);

List<List<String>> outer =
    List.copyOf(source);

row.set(0, "X");

System.out.println(outer.get(0));
// [X, B]
```

### 15.1. Snapshot Each Row Before Copying the Outer List

```java
List<List<String>> deepStructure = matrix.stream()
    .map(List::copyOf)
    .toList();
```

Each row gets `List.copyOf`, and the outer list returned by `Stream.toList()` is also unmodifiable. If elements are immutable `String`s, this **two-level List graph** has no mutation paths through existing aliases.

### 15.2. Null Domain

`List.copyOf` rejects `null` rows and `null` elements inside rows. If input data permits nulls, the design needs another option rather than mapping over a `null` row assuming a valid list results.

### 15.3. Risk of Breaking Intentional Aliases in Application Code

If an object has two fields pointing to one child List, snapshotting each field independently can lose **identity-sharing semantics** relied upon by callers. For pure value models, identity is usually not part of the contract, yet if a legacy system depends on reference relationships with business meaning, confirm before switching to deep copying.

## 16. `Map.copyOf`: Map Snapshot That Does Not Freeze Values

Java 10 provides:

```java
Map<String, Integer> source =
    new HashMap<>();

source.put("A", 1);

Map<String, Integer> copy =
    Map.copyOf(source);

source.put("B", 2);

System.out.println(copy);
// Contains A=1, without B=2 added.
```

With `String` keys and `Integer` values, this map has immutable structure and elements within this model's scope.

However:

```java
Map<String, List<String>> roles =
    new HashMap<>();

List<String> admins =
    new ArrayList<>(List.of("read"));

roles.put("admin", admins);

Map<String, List<String>> snapshot =
    Map.copyOf(roles);

admins.add("write");

System.out.println(snapshot.get("admin"));
// [read, write]
```

The outer map cannot have entries added/removed/replaced, yet the List value remains mutable.

### 16.1. Copy Value Collections Too

```java
Map<String, List<String>> detached =
    new HashMap<>();

for (var entry : roles.entrySet()) {
    detached.put(
        entry.getKey(),
        List.copyOf(entry.getValue())
    );
}

Map<String, List<String>> frozen =
    Map.copyOf(detached);
```

Here keys are `String` and values are `List<String>` with immutable `String`s. This is an immutable snapshot of **both layers of data** under the defined structure.

**Note:** iteration order of the Map returned by `Map.copyOf` **is not guaranteed to be insertion order**. If the API requires ordering, choose an ordered representation/contract rather than assuming `HashMap` or `Map.copyOf` preserves order.

## 17. `Set.of` and `Set.copyOf`: Unmodifiable, Yet Watch Duplicates

```java
Set<String> codes =
    Set.of("A", "B", "C");
```

Set factories reject nulls and duplicate elements by `equals`:

```java
// IllegalArgumentException due to duplicate:
Set.of("A", "A");
```

Whereas `Set.copyOf` accepts an input collection and **deduplicates elements** per Set rules:

```java
List<String> source =
    List.of("A", "A", "B");

Set<String> unique = Set.copyOf(source);

// Contains A and B.
```

### 17.1. Do Not Use `Set` If Occurrence Counts Are Business Data

If an order's line list has two lines with the same SKU yet different quantities, switching to `Set.copyOf` can lose data. Immutability **does not require converting Lists to Sets**; preserve the collection type matching duplicate and ordering contracts.

### 17.2. Element Equality Must Remain Stable

A `Set<MutableCustomer>` can break if an element's `equals/hashCode` depends on a mutable field and that field changes after insertion into the Set. In `HashSet`, this can break accurate lookups.

Thus, deep immutability also involves **comparison keys and value identity**, not just blocking `set` on a List.

## 18. A Mutable Key Can Break `HashMap` Even When the Map Is Wrapped

Example:

```java
final class MutableKey {
    String code;

    MutableKey(String code) {
        this.code = code;
    }

    @Override
    public int hashCode() {
        return code.hashCode();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableKey key
            && code.equals(key.code);
    }
}
```

Inserting the key into a Map:

```java
MutableKey key = new MutableKey("A");
Map<MutableKey, String> source =
    new HashMap<>();

source.put(key, "value");

// If mutating key here:
key.code = "B";
```

Even though the key is still the same object, the hash bucket for the old value may no longer match lookups for the new value. An unmodifiable wrapper does not block modifying `key.code`. Not even `Map.copyOf` makes this key immutable.

### 18.1. Choose Immutable Keys

```java
record ProductKey(String code, int version) {
    ProductKey {
        Objects.requireNonNull(code, "code");
    }
}
```

A record containing only suitable immutable components will have stable `equals`/`hashCode` by value. Avoid using entities with mutable fields as keys if hashing/equality depends on those fields.

## 19. Java Arrays: The Easiest Place to Break Immutability

Array elements can always be modified:

```java
byte[] source = {1, 2, 3};

byte[] alias = source;

alias[0] = 9;

System.out.println(source[0]);
// 9
```

A record holding an array **does not defend itself**:

```java
record Payload(byte[] bytes) {}

byte[] source = {1, 2};
Payload payload = new Payload(source);

source[0] = 9;

// payload.bytes()[0] is also 9.
```

A caller can even run `payload.bytes()[1] = 8` to mutate the internal array itself.

### 19.1. Copy in Both Constructor and Accessor

```java
final class SafePayload {
    private final byte[] bytes;

    SafePayload(byte[] input) {
        bytes = Objects.requireNonNull(
            input, "input"
        ).clone();
    }

    byte[] bytes() {
        return bytes.clone();
    }

    int size() {
        return bytes.length;
    }
}
```

The two protection layers serve different roles:

- **Copy on input** prevents the caller holding the original array from mutating data after construction.
- **Copy on output** prevents callers calling the getter from mutating the internal array.

`size()` returns only a primitive, so it leaks no aliases.

### 19.2. Why Not Use a Record with an Array as a Simple Value Object?

`record` auto-generates `equals`/`hashCode` from components. For arrays, default component comparison uses **array reference identity**, not byte-by-byte content comparison like `Arrays.equals`. If content-based value equality is needed for payloads, design custom `equals/hashCode` or represent data with a different value type.

And when handling sensitive data, defensive copying **does not automatically ensure secrets are scrubbed from memory**: multiple copies can increase the number of places data resides. Dedicated lifecycle policies are required.

## 20. Record Immutability with a List: Compact Constructor and Accessor

A relatively safe example:

```java
record Line(String sku, int quantity) {
    Line {
        Objects.requireNonNull(sku, "sku");

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }
    }
}

record Order(List<Line> lines) {
    Order {
        lines = List.copyOf(lines);
    }
}
```

In this graph:

- `Line.sku` is an immutable `String`.
- `Line.quantity` is a primitive.
- `Order.lines` is an unmodifiable snapshot List.
- `Line` exposes no mutable objects.
- `Order.lines()` returns an already-unmodifiable List, so cloning on every call is unnecessary.

**Scoped conclusion:** `Order` is an immutable value object across the listed components, with no other mutable references held.

### 20.1. Do Not Equate Immutability with Validity

An immutable `Order` can still have **0 lines**, depending on the contract. If the business requires at least one line, validate it:

```java
record NonEmptyOrder(List<Line> lines) {
    NonEmptyOrder {
        lines = List.copyOf(lines);

        if (lines.isEmpty()) {
            throw new IllegalArgumentException(
                "order needs at least one line"
            );
        }
    }
}
```

Immutability answers "can it be modified after creation?". Validation answers "is the created value valid under business rules?". These two goals are **complementary yet distinct**.

## 21. Deep Immutability Has No Universal Magic `deepCopy` Function

With nested data:

```text
Customer
  ├─ name: String
  ├─ addresses: List<Address>
  │     └─ Address
  │           └─ tags: List<String>
  └─ preferences: Map<String, String>
```

For deep immutability, you must ensure:

1. `Customer` exposes no mutable fields.
2. `addresses` is snapshotted.
3. Each `Address` is an immutable value object.
4. `Address.tags` is also snapshotted.
5. `preferences` is snapshotted with immutable keys/values.
6. No other alias path mutates meaningful state.

An arbitrary serializer/deserializer sometimes makes a "copy", yet can lose special types, graph identity, null distinctions, transient fields, or access controls. A generic deep-copy function also hits **reference cycles**, shared references, file handles, and classes lacking public constructors.

### 21.1. Prefer Modeling with Value Types

Turn parts needing immutability into intentionally designed records and copy collections at each layer. This is easier to test and reason about than a "recursively freeze everything" mechanism without clear boundaries.

## 22. An Unchanging Snapshot Does Not Mean "Always the Latest Data"

An API providing:

```java
Order snapshot = orderRepository.loadSnapshot(id);
```

may return an immutable `Order`. Yet the external database can change right after the snapshot is created. Immutability says **the snapshot `Order`'s value does not change**, not that it always reflects **the latest state of the system**.

Distinguish:

- **Immutability:** the value itself does not change.
- **Consistency:** whether data from multiple sources shares the same version/transaction.
- **Freshness:** whether data is still recent enough per requirements.
- **Isolation:** which state reads inside a transaction observe.
- **Authorization:** which data the caller is permitted to view.

### 22.1. Versions and Snapshots

```java
record ProductPrice(
    String sku,
    long cents,
    long version
) {}
```

If detecting price changes before checkout is needed, an immutable snapshot carrying `version` enables optimistic concurrency/version checks in the imperative shell.

Never cache a snapshot forever assuming "immutable" means "valid forever."

## 23. How Does Immutability Support Pure Functions and Referential Transparency?

A pure function:

```java
static long totalQuantity(Order order) {
    return order.lines().stream()
        .mapToLong(Line::quantity)
        .sum();
}
```

If `Order` and every `Line` are genuinely immutable in content, the same `order` always produces the same total quantity, barring out-of-contract events (like unexpected runtime failures).

If `Order.lines` were an unmodifiable view over a still-mutable source List, the result could change:

```text
t0: order.lines = [A quantity=2]
    totalQuantity(order) = 2

t1: alias adds B quantity=5
    totalQuantity(order) = 7
```

By signature, the function only reads. Yet **the input object changed over time**, so substituting the call with a precomputed result would be wrong. Immutability helps guarantee the **input stability** needed for value-based reasoning.

### 23.1. Not Every Function Over Immutable Inputs Is Pure

```java
static long valuePlusCurrentTime(Order order) {
    return totalQuantity(order)
        + System.currentTimeMillis();
}
```

The function still depends on the clock, so it is impure. Immutability is a very helpful condition, yet **insufficient** to eliminate I/O, randomness, clocks, or other side effects.

## 24. Immutable Snapshots Make Composition Clearer

With:

```java
record Invoice(List<Line> lines) {
    Invoice {
        lines = List.copyOf(lines);
    }
}
```

We can reason cleanly across multiple transformations:

```java
static int countLines(Invoice invoice) {
    return invoice.lines().size();
}

static long totalQuantity(Invoice invoice) {
    return invoice.lines().stream()
        .mapToLong(Line::quantity)
        .sum();
}
```

Functions simply read a stable snapshot; there is no need to hold locks around each function just to prevent another party from adding lines to the List.

### 24.1. Relationship to `map` and Functors

```java
List<String> codes = invoice.lines().stream()
    .map(Line::sku)
    .toList();
```

The pipeline produces an unmodifiable result List; `String`s are immutable. If the mapper is pure, this is a semantically testable data transformation.

**However**, saying "List is a Functor" is an abstract statement about `map` preserving structure and laws, not a guarantee that arbitrary side-effecting `Stream.map` callbacks are pure. Only when callbacks satisfy preconditions can you safely reason with `map(identity)` and composition laws.

## 25. Create a New Version Instead of Mutating the Old Version

In functional programming, updates are typically expressed via **new values**:

```java
static Order withLine(
    Order original,
    Line newLine
) {
    List<Line> result =
        new ArrayList<>(original.lines());

    result.add(newLine);

    return new Order(result);
}
```

Usage:

```java
Order before = new Order(
    List.of(new Line("A", 2))
);

Order after = withLine(
    before,
    new Line("B", 5)
);

System.out.println(before.lines().size());
// 1

System.out.println(after.lines().size());
// 2
```

`before` is not mutated. This models "state evolution" as a sequence of values:

```text
Order v1 ── withLine(B) ──> Order v2
    │                            │
    └── still usable             └── new version
```

### 25.1. Performance Trade-offs

In this example, appending a line creates a new List, copying O(n) references. Doing this repeatedly n times to build a List from empty approaches O(n²) total copying work.

A pragmatic alternative: use a mutable builder/ArrayList **locally within one scope**, then create an immutable snapshot **once** at the boundary.

## 26. Immutability Does Not Mean Copying All Data at Every Step

In Functional Programming, **persistent data structures** typically use **structural sharing**:

```text
Version A:
        rootA
       /     \
    branch1  branch2
       |
      nodeX

Version B after one change:
        rootB
       /     \
   branch1'  branch2  ← shared
       |
      nodeY
```

Only nodes along the modified path need to be rebuilt; unchanged parts can be shared **because they are immutable**.

### 26.1. Distinguish Persistent Structures from Unmodifiable Views

- **Unmodifiable view:** unmodifiable perspective onto backing state that may be mutable.
- **Snapshot copy:** new structure detached from source, possibly copying many references.
- **Persistent collection:** multiple immutable versions sharing unchanged structural nodes; can optimize repeated updates.

The Java 17 standard library offers `List.of`/`List.copyOf`, yet **does not provide a general persistent vector/trie API equivalent to dedicated persistent collections libraries**. When choosing an external library, evaluate its structure, overhead, thread safety, and specific contracts.

### 26.2. Structural Sharing Is Safe Only If Shared Nodes Are Never Mutated

Sharing a **mutable** node and having one side mutate it changes other versions too. That is not genuine persistent immutability.

## 27. Immutability and Concurrency: Reduces Shared Mutable State, Does Not Eliminate All Issues

An immutable snapshot is well-suited for **concurrent read sharing** across threads because no operations mutate that data itself.

Example:

```java
Order stable = new Order(
    List.of(
        new Line("A", 2),
        new Line("B", 3)
    )
);

long total = stable.lines().parallelStream()
    .mapToLong(Line::quantity)
    .sum();
```

With stable inputs, pure mapping functions, domain-valid aggregation, and proper Stream API usage, there is no race from **mutating a shared List**.

### 27.1. Safe Publication Still Matters

A properly constructed immutable object must be handed across threads using mechanisms ensuring visibility under the Java Memory Model. `final` fields and construction that never lets `this` escape before completion are helpful building blocks, yet do not mean every object with a `final List` is safe if the List holds mutable elements or the constructor publishes `this` prematurely.

Passing via `BlockingQueue`, `CompletableFuture`, proper locks/`volatile`, or other thread-safe mechanisms carries distinct *happens-before* rules that must be followed properly.

### 27.2. Unmodifiable Wrappers Do Not Make Backing Lists Thread-Safe

```java
List<String> mutable = new ArrayList<>();
List<String> view =
    Collections.unmodifiableList(mutable);
```

If thread A reads `view` while thread B calls `mutable.add`, the wrapper **adds no synchronization**. The result cannot be treated as a safe immutable snapshot.

### 27.3. Immutable Results Do Not Make Transactional Operations Atomic

Two threads can compute new values from the same old snapshot and overwrite each other's updates without compare-and-set/versions/transactions. **Immutable data makes computation safer; updating shared state still needs coordination.**

## 28. `CopyOnWriteArrayList` Is a Case to Distinguish

`CopyOnWriteArrayList` allows **modifying the list**, while mutating operations typically create a new backing array. Its iterator has snapshot semantics as of iterator creation time, convenient for read-heavy, write-rare workloads.

```java
CopyOnWriteArrayList<String> values =
    new CopyOnWriteArrayList<>(
        List.of("A")
    );

var iterator = values.iterator();

values.add("B");

// Old iterator traverses only the old snapshot.
```

This **is not an immutable List**. `values.add("B")` is valid, and the List object continues showing updated state on new reads.

### 28.1. When to Consider COW?

A listener registry with frequent reads/iterations and rare updates can be a good fit. Yet repeated adds/removes on large lists cause expensive copies; also watch memory retention of live snapshot iterators.

Do not pick COW just because the name says "copy" and assume it guarantees deep immutability.

## 29. Copying and Concurrent Source Mutation: Copies Are Not Automatically Atomic

If one thread is mutating an `ArrayList` while another calls:

```java
List<String> snapshot = List.copyOf(source);
```

there is no guarantee from `copyOf` that it produces an **atomic snapshot** of ongoing changes. Unsynchronized iteration over the source can encounter races or exceptions depending on timing.

For synchronized snapshots:

```java
final class ThreadSafeBuffer {
    private final Object lock = new Object();
    private final List<String> entries =
        new ArrayList<>();

    void add(String item) {
        synchronized (lock) {
            entries.add(item);
        }
    }

    List<String> snapshot() {
        synchronized (lock) {
            return List.copyOf(entries);
        }
    }
}
```

The lock protects **both writes and snapshot creation** on the same source. Outside the lock, the resulting List needs no lock for structural reads.

### 29.1. Do Not Synchronize Only on the Reader Side

If writers still mutate `entries` without acquiring the same lock, having readers use `synchronized(lock)` **provides no proper protection**. Synchronization is a contract among **all parties accessing shared mutable state**.

## 30. Unmodifiable Map Views and Views That Track Source Changes

```java
Map<String, Integer> source =
    new HashMap<>();

source.put("A", 1);

Map<String, Integer> view =
    Collections.unmodifiableMap(source);

source.put("B", 2);

System.out.println(view.containsKey("B"));
// true
```

`Collections.unmodifiableMap` forbids editing via the view, yet is a **direct window into the backing Map**. Sub-views like `keySet()`, `values()`, and `entrySet()` must likewise be understood with unmodifiable-view semantics; they do not make the source immutable.

If code needs a snapshot:

```java
Map<String, Integer> snapshot =
    Map.copyOf(source);
```

### 30.1. Map Factories Have Different Constraints from List

`Map.of`/`Map.copyOf` reject null keys or null values. `Map.of` forbids duplicate keys; `Map.copyOf` accepts an existing Map whose keys are already distinct under Map rules.

If an API requires insertion order, design another collection or ordered sequence representation. Do not infer from the console output of a `Map.copyOf` that order is specified.

## 31. Immutability Can Sharpen Cache Boundaries

An immutable value brings advantages:

- Can be shared widely without fear a caller will mutate it.
- Can cache results of pure computations by input when keys/values are stable.
- Easy to compare with `equals` and perform memoization.
- Can serve as snapshots for undo/history.
- Reduces need for defensive copying when all sides adhere to verified immutability.

However:

- Caches need TTL/invalidation policies if source data changes.
- Immutable snapshots can be large and retain many objects for a long time.
- If keys contain mutable elements inside, hash/equality can still destabilize.
- Retaining numerous persistent versions can still increase memory usage.

**Do not equate "immutable" with "zero resource cost" or "always fresh data."**

## 32. Immutability and Equality: Content Differs from Identity

Two immutable Lists with identical contents:

```java
List<String> first = List.of("A", "B");

List<String> second = List.copyOf(
    new ArrayList<>(List.of("A", "B"))
);

System.out.println(first.equals(second));
// true
```

Do not use:

```java
// Not the equality contract:
first == second
```

Implementations may reuse or not reuse instances depending on context. Value-oriented thinking encourages testing **content-based equality** instead of collection identity.

### 32.1. Mutable Elements Break Hash Stability

If a record uses `List<MutableProduct>` as a component, `hashCode` can change when elements mutate fields affecting the hash. If the object serves as a `HashMap` key or `HashSet` element, the hash structure can break.

A safer choice is immutable value objects throughout all components participating in equality/hashing.

## 33. Choosing a "Read-Only" Contract When the Source May Update

Some applications **genuinely need a live view**, for instance:

- A dashboard wanting to read current state.
- A service exposing a live registry of available workers.
- A component needing to observe updating data without write permission.

In such cases, an "unmodifiable live view" can be right, **if** concurrency policies exist and callers know results can change between reads.

Example contract:

> "`productsLive()` returns an unmodifiable view; contents may change between reads due to Inventory updates. Callers must not rely on a consistent snapshot unless calling `productsSnapshot()`."

Giving the two methods distinct names can prevent an entire class of timing and concurrency bugs.

## 34. Choosing an Immutable Snapshot When Stable Results Are Needed

Scenarios favoring snapshots:

- Calculating a quote at order placement time.
- Configuration data for a single request.
- Permission lists needing consistent checks within a validation step.
- Event payloads published out of a domain.
- Test results expected not to shift while sources keep updating.
- Data for undo/redo.
- Inputs to a pure pipeline with multiple folds or parallel execution.

Snapshots protect **input contents within scope**, yet do not automatically handle authorization, time validity, or transaction consistency across multiple sources.

### 34.1. Snapshotting at the Right Boundary

```text
Mutable API / Database / UI state
                 │
                 ▼
         Validate + snapshot
                 │
                 ▼
         Immutable domain value
                 │
                 ▼
       Pure transform / compose
                 │
                 ▼
          Immutable result
                 │
                 ▼
       Imperative shell / I/O
```

This is the **functional core, imperative shell** pattern: accept state at the boundary, convert into values easy to reason about, compute in the core, and perform effects via a separate layer.

## 35. Complete Java 17 Solution: Designing an Immutable Order

The code below can be saved as `ImmutableOrderDemo.java` in a practice project. This is a **self-contained** example requiring no libraries outside Java 17.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class ImmutableOrderDemo {
    private ImmutableOrderDemo() {}

    public record Line(
        String sku,
        int quantity,
        long unitPriceCents
    ) {
        public Line {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank()) {
                throw new IllegalArgumentException(
                    "sku is blank"
                );
            }

            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive"
                );
            }

            if (unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                    "negative price"
                );
            }
        }
    }

    public record Order(List<Line> lines) {
        public Order {
            lines = List.copyOf(lines);
        }

        public Order withAdded(Line line) {
            Objects.requireNonNull(line, "line");

            List<Line> next =
                new ArrayList<>(lines);

            next.add(line);

            return new Order(next);
        }

        public long totalQuantity() {
            return lines.stream()
                .mapToLong(Line::quantity)
                .reduce(0L, Math::addExact);
        }

        public long totalPriceCents() {
            return lines.stream()
                .mapToLong(line -> Math.multiplyExact(
                    line.unitPriceCents(),
                    (long) line.quantity()
                ))
                .reduce(0L, Math::addExact);
        }
    }

    public static void main(String[] args) {
        List<Line> mutableSource =
            new ArrayList<>();

        mutableSource.add(
            new Line("A", 2, 100L)
        );

        Order first = new Order(mutableSource);

        // Mutate source after creating Order.
        mutableSource.add(
            new Line("B", 1, 20L)
        );

        // first still contains only A.
        if (first.lines().size() != 1) {
            throw new AssertionError(
                "source alias changed snapshot"
            );
        }

        Order second = first.withAdded(
            new Line("C", 3, 5L)
        );

        if (first.totalQuantity() != 2L) {
            throw new AssertionError(
                "first order was mutated"
            );
        }

        if (second.totalQuantity() != 5L) {
            throw new AssertionError(
                "second order quantity is wrong"
            );
        }

        if (second.totalPriceCents() != 215L) {
            throw new AssertionError(
                "second order price is wrong"
            );
        }

        System.out.println(
            "immutable order snapshot: OK"
        );
    }
}
```

### 35.1. Why Is This Code Considered Immutable Within the Lesson's Domain?

- `Line` holds `String` and primitives, with no nested mutable fields.
- `Order` uses `List.copyOf` in its compact constructor.
- `withAdded` builds a new local List and returns a new Order without mutating the old Order.
- `Order.lines()` returns an unmodifiable List.
- `totalQuantity` and `totalPriceCents` perform no external mutations.
- `Math.multiplyExact`/`Math.addExact` clarify the policy of **disallowing numeric overflow** in price/quantity totals.

### 35.2. Why Doesn't This Solve "Everything"?

- The object may hold business data that is already stale relative to the DB.
- An Order's list can be empty because the constructor does not forbid it.
- There is no currency/tax policy/discount in the sample model.
- There is no persistence, transaction, or unique inventory reservation.
- For huge lists, `withAdded` copies O(n) references; evaluate persistent structures if updates are frequent.

This is a lesson on **immutability and API boundaries**, not a complete e-commerce platform.

## 36. A Deeper Example: Map Containing Value Lists

To defend across multiple levels:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

record PermissionSnapshot(
    Map<String, List<String>> permissions
) {
    PermissionSnapshot {
        Objects.requireNonNull(
            permissions, "permissions"
        );

        Map<String, List<String>> detached =
            new HashMap<>();

        for (var entry : permissions.entrySet()) {
            detached.put(
                Objects.requireNonNull(
                    entry.getKey(), "role"
                ),
                List.copyOf(
                    entry.getValue()
                )
            );
        }

        permissions = Map.copyOf(detached);
    }
}
```

Assumes role and permission codes are `String`s, no nulls are used, and Map iteration order is not required. Every value List is snapshotted, and the outer Map is snapshotted, so subsequent edits to mutable sources cannot add permissions into the snapshot through known aliases.

### 36.1. Do Not Use Copies to "Freeze" Real Permissions Outside the System

`PermissionSnapshot` may stay stable while a user's permissions in the central system are revoked after snapshot creation. Authorization policies must define **snapshot expiration**, when to refresh, and access risks with stale data.

Data model immutability and **validity of security decisions** are two distinct requirements.

## 37. JUnit 5 Testing: Proving Both Alias Paths

A test checking only `assertThrows` on the returned List **is insufficient**. You must test both:

1. Callers cannot mutate through the accessor.
2. Callers mutating the original source **do not change the snapshot**.

Uses the `ImmutableOrderDemo` class from Section 35.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ImmutableOrderDemoTest {
    @Test
    void sourceMutationDoesNotChangeOrder() {
        List<ImmutableOrderDemo.Line> source =
            new ArrayList<>();

        source.add(
            new ImmutableOrderDemo.Line(
                "A", 2, 100L
            )
        );

        var order =
            new ImmutableOrderDemo.Order(source);

        source.add(
            new ImmutableOrderDemo.Line(
                "B", 1, 20L
            )
        );

        assertEquals(1, order.lines().size());
        assertEquals("A", order.lines().get(0).sku());
    }

    @Test
    void callerCannotModifyOrderStructure() {
        var order = new ImmutableOrderDemo.Order(
            List.of(
                new ImmutableOrderDemo.Line(
                    "A", 2, 100L
                )
            )
        );

        assertThrows(
            UnsupportedOperationException.class,
            () -> order.lines().add(
                new ImmutableOrderDemo.Line(
                    "B", 1, 20L
                )
            )
        );
    }

    @Test
    void withAddedReturnsNewOrder() {
        var original = new ImmutableOrderDemo.Order(
            List.of(
                new ImmutableOrderDemo.Line(
                    "A", 2, 100L
                )
            )
        );

        var updated = original.withAdded(
            new ImmutableOrderDemo.Line(
                "B", 1, 20L
            )
        );

        assertEquals(1, original.lines().size());
        assertEquals(2, updated.lines().size());
        assertEquals(220L, updated.totalPriceCents());
    }
}
```

### 37.1. Test Nested Mutable Elements If the Model Has Them

If `Line` were a mutable class, keep an external reference to `Line` before constructing `Order`, mutate a `Line` field, and then check `Order`. That test catches the bug where `List.copyOf` copies only shallowly.

### 37.2. Do Not Test by Identity

`assertNotSame(source, copy)` is not a valid check for every collection API because instance-reuse optimizations can be legitimate. Testing **that contents do not change when mutable sources are edited**, and **that no structural mutation methods succeed via the API**, reflects the true contract.

## 38. Testing Different APIs to Recognize Exact Semantics

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.*;
import org.junit.jupiter.api.Test;

class CollectionSemanticsTest {
    @Test
    void unmodifiableViewStillReflectsSource() {
        List<String> source =
            new ArrayList<>(List.of("A"));

        List<String> view =
            Collections.unmodifiableList(source);

        assertThrows(
            UnsupportedOperationException.class,
            () -> view.add("B")
        );

        source.add("B");

        assertEquals(List.of("A", "B"), view);
    }

    @Test
    void copyOfDoesNotReflectSourceStructure() {
        List<String> source =
            new ArrayList<>(List.of("A"));

        List<String> snapshot = List.copyOf(source);

        source.add("B");

        assertEquals(List.of("A"), snapshot);
    }

    @Test
    void arraysAsListAllowsSet() {
        String[] array = {"A", "B"};

        List<String> fixed = Arrays.asList(array);

        fixed.set(0, "X");

        assertEquals("X", array[0]);

        assertThrows(
            UnsupportedOperationException.class,
            () -> fixed.add("C")
        );
    }

    @Test
    void streamToListAllowsNullButRejectsAdd() {
        List<String> result =
            java.util.stream.Stream
                .<String>of("A", null)
                .toList();

        assertEquals(2, result.size());
        assertNull(result.get(1));

        assertThrows(
            UnsupportedOperationException.class,
            () -> result.add("B")
        );
    }
}
```

### 38.1. Testing Null Contracts

```java
@Test
void copyOfRejectsNullElements() {
    List<String> source = new ArrayList<>();
    source.add(null);

    assertThrows(
        NullPointerException.class,
        () -> List.copyOf(source)
    );
}
```

This test matters whenever code considers refactoring from a null-accepting List to `copyOf`.

## 39. Testing Defensive Array Copying

Using `SafePayload` from Section 19:

```java
@Test
void payloadDefendsBothInputAndOutput() {
    byte[] input = {1, 2, 3};

    SafePayload payload =
        new SafePayload(input);

    // Mutate source after constructor.
    input[0] = 9;

    // Mutate array returned by getter.
    byte[] exposed = payload.bytes();
    exposed[1] = 8;

    assertArrayEquals(
        new byte[] {1, 2, 3},
        payload.bytes()
    );
}
```

Omitting the input copy fails at byte 0. Omitting the output copy fails at byte 1. This is a practical way to **isolate the two alias paths** that must be closed.

## 40. Property-Based Testing: Immutability as Observable Relations

Properties to check across many input lists:

1. **Snapshot membership:** after creating `Order`, mutating `source` does not change `Order`'s line list.
2. **No mutation through accessor:** callers cannot add/remove/set on the resulting List.
3. **Equality by value:** two `Order`s built from identical immutable `Line`s are `equals`.
4. **Functional update:** `withAdded` does not alter the original `Order`.
5. **Size relation:** `withAdded` increases `lines.size()` by exactly 1.
6. **Quantity relation:** new total quantity equals old total plus added line quantity, barring overflow.
7. **Nested immutability:** mutating source child collections does not alter nested snapshots when layered copying is designed.
8. **Array isolation:** mutating arrays before/after getter calls does not change internal data.
9. **Null policy:** nulls are rejected or handled explicitly, never arbitrarily.
10. **No hidden aliases:** internal data does not leak through another accessor path.

### 40.1. Generating Boundary Inputs

Include cases like:

```text
[]
[A]
[A, B]
[A, A]             // duplicates
[null]             // depending on whether contract allows/forbids
Very long Lists
Lists containing mutable elements
Lists nested inside Maps
Arrays mutated after creation
Sources updated between two snapshots
Unicode codes
Numeric boundary values
```

A happy-path test checking only `List.of("A","B")` cannot prove deep immutability.

### 40.2. Test Evidence Does Not Replace Ownership Analysis

A test suite cannot try every possible alias across an application. You need clear ownership boundaries, type inspection of components, and guarantees that no "secret" mutator paths exist at lower layers.

## 41. Refactoring Requires Checking Both Structure and Behavior

If you change:

```java
return new ArrayList<>(source);
```

into:

```java
return List.copyOf(source);
```

you have changed at least one thing: callers **can no longer mutate the resulting structure**. If the old contract allowed callers to add elements to their own independent List, the refactor is not behavior-preserving.

If you change:

```java
return Collections.unmodifiableList(source);
```

into:

```java
return List.copyOf(source);
```

you switch from a **live view** to a **snapshot**. If callers relied on seeing new updates from `source`, the refactor changes time semantics.

If you change:

```java
return Collections.unmodifiableList(
    new ArrayList<>(source)
);
```

into `List.copyOf(source)`, you must check **null element policies**, potential representation/identity changes, and other public assumptions. Both often share the goal of an unmodifiable structural snapshot for non-null data, yet are not strictly identical across all domains.

### 41.1. Change Assessment Matrix

| Observation | Question |
| --- | --- |
| Ability to add/remove/set | Did it change? |
| Mutating source after return | Does the result keep changing? |
| Nulls/duplicates | Are they rejected or dropped? |
| Ordering | Is it preserved per contract? |
| Equality/hashing | Can mutable elements change results? |
| Concurrency | Are read/write paths still safe? |
| Memory | Do copies retain large graphs or raise allocation? |
| Resources | Do snapshots unintentionally retain entities/ORM sessions? |

## 42. Performance: What Do Views, Snapshots, and Persistent Structures Trade Off?

Rough estimates:

| Strategy | Creation cost | Update cost | Retained memory | Contract |
| --- | --- | --- | --- | --- |
| Unmodifiable view | Usually tiny | Backing source updates as before | View can retain source | Live view unmodifiable via wrapper |
| `List.copyOf` from mutable List | Typically O(n) in elements | No in-place updates on result | O(n) references; elements not deep-copied | Structural snapshot |
| Two-level deep snapshot | Depends on total nested elements | No in-place edits | Larger than shallow copy | Immutable across snapshotted graph |
| Copy-on-update List | Typically O(n) copy per add | O(n) | Many versions can retain memory | New values, easy reasoning |
| Persistent vector/trie | Depends on structure | Typically proportional to structure depth | Shares immutable nodes | Many immutable versions |
| `CopyOnWriteArrayList` | Depends on operation | Writes may copy array | Snapshot iterators can retain old arrays | Thread-safe mutable with snapshot iterators |

This is a **mental-model table**, not a benchmark. The runtime may optimize certain copies or reuse immutable instances; measure on real data.

### 42.1. View Retention

A `subList(0,10)` from a huge ArrayList is a view and can retain the backing storage of the original list. If you only want 10 independent elements:

```java
List<String> ten = List.copyOf(
    source.subList(0, 10)
);
```

Yet those 10 elements can still reference heavy objects. If the source graph must be released, build a small **projection** or appropriate deep snapshot.

## 43. Misconceptions to Eliminate

### Misconception 1 — "No setters means an object is immutable"

No. Other aliases can still mutate state.

### Misconception 2 — "`Collections.unmodifiableList` is a copy"

No. It is a view; the backing List can keep changing.

### Misconception 3 — "`List.copyOf` deep-copies all elements"

No. It snapshots structure and retains element references.

### Misconception 4 — "Records and `final` fields automatically give deep immutability"

No. List, Map, array, or mutable entity components can still change.

### Misconception 5 — "`Arrays.asList` is immutable because `add` throws"

No. `set` is supported and mutates the underlying array.

### Misconception 6 — "`Stream.toList()` equals `Collectors.toList()` in every Java version"

No. `Stream.toList()` is unmodifiable under the Java 17 contract; `Collectors.toList()` makes no mutability promise.

### Misconception 7 — "`List.of` with mutable elements is deeply immutable"

No. Elements still change via aliases.

### Misconception 8 — "An immutable List never contains nulls"

Not true for every unmodifiable List. `Stream.toList()` can hold nulls; `List.copyOf`/`List.of` forbid them.

### Misconception 9 — "`Set` is a more immutable choice than `List`"

Both List and Set have unmodifiable factories; picking Set can **drop duplicates and order**, breaking business logic.

### Misconception 10 — "Copying a List solves all races"

No. You must ensure the source is stable during copying and nested objects are not improperly mutated.

### Misconception 11 — "Immutable objects are always the latest data"

No. Snapshots are immutable as of creation time and can be stale.

### Misconception 12 — "Immutable data automatically solves transactions"

No. Shared state updates still require concurrency control/idempotency/transactions.

### Misconception 13 — "An immutable List must be cloned on every getter call"

No, if the entire graph is properly protected. Returning the snapshotted immutable List itself suffices; re-cloning adds no structural safety.

### Misconception 14 — "Every value change must copy the entire tree"

Persistent data structures share **immutable** nodes across versions.

### Misconception 15 — "`List.copyOf` is guaranteed to return a different instance"

There is no such identity guarantee. Compare by content and behavior.

### Misconception 16 — "Immutability means never using local mutable variables"

No. Local builders/accumulators are a pragmatic technique as long as mutable references never escape.

## 44. Process for Designing an Immutable Value Object

A practical checklist:

1. **List the fields** contributing to the value's meaning.
2. **Classify types:** primitive, `String`, immutable record, `List`/`Map`, array, mutable entity.
3. **Define lifecycle:** constructor snapshot, per-request snapshot, or live view?
4. **Define null/empty/duplicate/order policies** before picking a collection.
5. **Close all input aliases** using defensive copies or projections of needed objects.
6. **Close all output aliases:** never expose internal mutable arrays/collections/entities.
7. **Ensure element immutability**, repeating across every data layer.
8. **Check equality/hashing** if the value serves as a key or is cached.
9. **Check concurrent ownership** and safe publication when shared across threads.
10. **Check equivalence when refactoring:** live vs. snapshot, mutable vs. unmodifiable, null policy.
11. **Measure costs** if data is large or updated frequently.
12. **Write behavioral tests**, especially both mutation paths through the source and through getters.

```text
Define contract
     │
     ▼
Identify mutable references
     │
     ▼
Choose snapshot/live policy
     │
     ▼
Copy/projection at ingress
     │
     ▼
Protect egress
     │
     ▼
Test alias mutation + boundaries
     │
     ▼
Publish/share with lifecycle guarantees
```

## 45. Practice Exercises

### Exercise 1 — Classifying APIs

For `new ArrayList<>(source)`, `List.copyOf(source)`, `Collections.unmodifiableList(source)`, `Arrays.asList(array)`, and `List.of("A","B")`, classify each as: mutable, fixed-size, unmodifiable view, or structural snapshot. State what happens if `source` is mutated after creation.

### Exercise 2 — View and Snapshot

Create an `ArrayList` containing `["A"]`. Create both a `view` and a `snapshot`, then add `"B"` to `source`. Predict results and run a test.

### Exercise 3 — Constructor Alias Bug

Write `record Catalog(List<String> codes)` without copying. Append to `source` after construction. Fix it with a compact constructor and test.

### Exercise 4 — Getter Exposing a Mutable List

Write class `EventBuffer` holding a private `ArrayList` and returning `events` directly. Write a test using the getter's `clear()` to corrupt state. Fix it with a snapshot and distinguish it from a live view.

### Exercise 5 — Mutable Elements

Use `List.copyOf` on `List<MutableProduct>`; then call a setter via an external reference. Explain why the List still reflects changes; refactor the model to `ProductSnapshot`.

### Exercise 6 — Two-Level Lists

Create `List<List<String>>` with mutable inner Lists. Wrap only the outside with `List.copyOf` and mutate an inner List. Then use `map(List::copyOf).toList()` and test that no mutable aliases remain in the modeled graph.

### Exercise 7 — Map Containing Lists

Create a `Map<String,List<String>>` with mutable values. Compare `Map.copyOf(source)` with copying plus `List.copyOf` for each value.

### Exercise 8 — Two-Way Arrays

Write `SafePayload` copying input and output. Test mutating both the original array and the getter array; ensure internal bytes stay unchanged.

### Exercise 9 — Record Array Equality

Create two records containing two separate arrays with identical contents. Observe default record `equals`, compare with `Arrays.equals`, and propose a suitable value class if content equality is needed.

### Exercise 10 — `Arrays.asList`

Create a two-element array, call `set` on the List, and read the array. Call `add` and confirm the exception. Explain how "fixed-size" differs from "immutable."

### Exercise 11 — Null Policy

Compare `List.copyOf(sourceWithNull)`, `Stream.of("A",null).toList()`, and `Collections.unmodifiableList(new ArrayList<>(sourceWithNull))`. Write a specification for when null is forbidden versus represented with `Optional`.

### Exercise 12 — Set Duplicates

Pass `["A","A","B"]` into `Set.copyOf` and try `Set.of("A","A")`. Explain why using `Set` for cart lines can corrupt line counts.

### Exercise 13 — Mutable Map Keys

Create a key whose `hashCode` depends on a mutable field. Insert it into a `HashMap` and mutate the field; demonstrate lookup failure. Fix with an immutable record key.

### Exercise 14 — Stream Results

Compare `Stream.toList()` and `Collectors.toList()` regarding mutability contracts. Write code explicitly collecting into a mutable `ArrayList` using `toCollection(ArrayList::new)`.

### Exercise 15 — Functional Update

Write `withAdded` returning a new `Order` while keeping the old `Order` unchanged. Test size, contents, and `totalQuantity` with positive quantities.

### Exercise 16 — Overflow

Create an `Order` with `quantity × price` near `Long.MAX_VALUE`. Test `Math.multiplyExact`/`Math.addExact` and explain why immutability does not automatically prevent arithmetic errors.

### Exercise 17 — Concurrent Snapshot

Create `ThreadSafeBuffer` with writer and reader sharing the same lock. Explain why synchronizing only on the reader is insufficient. Do not use `Thread.sleep` as proof of concurrency correctness.

### Exercise 18 — Persistent vs. Copy-on-Update

Describe adding an element to an immutable List via copying versus a persistent vector via structural sharing. Compare update cost and retained memory across many versions.

### Exercise 19 — Intentional Live View

Design `productsLive()` and `productsSnapshot()` for an `Inventory`. Document contracts for freshness, snapshots, and concurrent access; write two distinct tests.

### Exercise 20 — Auditing a Real Model

Pick a DTO in a Java project with `List`/`Map`/array fields. Draw its reference graph, mark mutators/aliases, decide which layers need snapshots, propose JUnit tests, and estimate costs.

## 46. Self-Assessment Questions

1. How does a read-only API differ from an unmodifiable collection?
2. How does an unmodifiable view differ from an immutable snapshot?
3. Why doesn't `Collections.unmodifiableList` stop the source from changing?
4. What is aliasing?
5. Does `final List` forbid calling `add` on the List object?
6. Does `record` deep-copy a `List` component?
7. Why is `List.copyOf` only a shallow snapshot with respect to elements?
8. When can `List.copyOf` reuse an instance?
9. Why shouldn't `==` be used to check the contents of immutable Lists?
10. Does `List.of` allow null elements?
11. Does `List.copyOf` allow null elements?
12. Does `Stream.toList()` in Java 17 allow nulls?
13. Does `Stream.toList()` allow `add`?
14. What does `Collectors.toList()` promise about mutability?
15. Which API collects a Stream into an intentionally mutable `ArrayList`?
16. Does `Arrays.asList` allow `set`?
17. Is `Arrays.asList` backed by an array?
18. Why isn't `List<StringBuilder>` deeply immutable even with `List.of`?
19. Why must arrays be defended in both constructors and accessors?
20. Does a record containing `byte[]` have content-based equality by default?
21. Does `Map.copyOf` snapshot nested List values?
22. How does `Set.copyOf` handle duplicate elements?
23. How does `Set.of` handle duplicates and nulls?
24. Why can switching from List to Set lose data?
25. Where lies the danger of `HashMap` with mutable keys?
26. When do `String` and primitives make immutable records easier?
27. Does `List.copyOf(matrix)` protect inner Lists?
28. How do you copy each layer for `List<List<String>>`?
29. How do shallow copy and deep copy differ?
30. Why is there no unconditional universal deep-copy method for Java object graphs?
31. Does an immutable snapshot guarantee the latest DB data?
32. How does an immutable snapshot differ from transaction consistency?
33. In what way does immutability support referential transparency?
34. Is a function reading `System.currentTimeMillis` on immutable input pure?
35. How do functional updates differ from in-place mutation?
36. Why can a copy-on-update List cost O(n²) when appending elements one by one?
37. What is structural sharing in persistent collections?
38. Why does structural sharing require shared nodes to be immutable?
39. Does an unmodifiable wrapper make a backing `ArrayList` thread-safe?
40. What is the safe publication problem?
41. Why doesn't copying from a concurrently mutated source automatically create an atomic snapshot?
42. Is `CopyOnWriteArrayList` immutable?
43. When is a live view the right contract?
44. When is a snapshot the right contract?
45. Why can an immutable List still retain a large object graph in memory?
46. Which alias paths must be tested to verify immutability?
47. Why can replacing an unmodifiable live view with `List.copyOf` change semantics?
48. Why doesn't protecting immutability equate to protecting all access rights or security?

## 47. Summary: State Precisely Which Level You Guarantee

A collection that is **read-only to one caller** is not guaranteed unchangeable. An **unmodifiable view** blocks mutating operations through the view itself yet can reflect all changes in its backing collection. An **immutable snapshot** detaches structure from its source, yet if inner elements remain mutable, the observed value **is not yet genuinely deeply immutable**.

Reference summary:

```text
Read-only by usage
    └─ I only read
       (does not guarantee nobody else writes)

Unmodifiable view
    └─ I cannot mutate through this reference
       (backing source can still change)

Unmodifiable structural snapshot
    └─ I cannot mutate this container
       and mutating source does not alter membership/order
       (element objects may still be mutable)

Deeply immutable domain value
    └─ Container + component values
       have no valid mutation paths
       affecting the object's meaning
```

With Java 17, choose tools by contract:

- `Collections.unmodifiableList(source)` when **intentionally providing a live read-only view**.
- `List.copyOf(source)` when needing an **unmodifiable structural snapshot** disallowing nulls.
- `List.of(...)` when constructing an unmodifiable structure directly.
- `Stream.toList()` when needing an unmodifiable pipeline result permitting nulls per API semantics.
- `new ArrayList<>(source)` when needing a **mutable snapshot** detached from source structure.
- `Collections.unmodifiableList(new ArrayList<>(source))` when needing an unmodifiable snapshot that **still permits nulls**.
- Defensive copying **at each layer and both boundaries** when objects hold mutable collections/arrays.
- Immutable records/value objects for elements we wish to reason about as true values.

Immutability is a crucial foundation for **pure functions**, composition, memoization, law-based testing, and read sharing across threads. Yet it does not by itself solve data freshness, transactions, authorization, resource lifecycles, or performance. Those require their own models and contracts.

**Final question before calling any data "immutable":** "From any valid reference still in existence — including references to nested elements inside — is there any way to make **the value observed by callers** change after creation?" If yes, you have protected only part of the graph; document the exact scope or continue designing to reach the desired level of immutability.
