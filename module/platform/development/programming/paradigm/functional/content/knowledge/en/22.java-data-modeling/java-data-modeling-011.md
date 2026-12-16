# Immutable Collections, Unmodifiable Views, and Mutable Data Sources

In **Functional Programming**, immutable data makes reasoning about computations easier by relying solely on inputs and outputs. If a list never changes after being passed into a function, we can analyze the result without tracking silent updates elsewhere. Yet in **Java**, an "unmodifiable" collection **does not guarantee its observable contents stay constant**: it may simply be a *view* over a data source that continues to be mutated.

Imagine an API returning an order list where callers cannot execute `add` or `remove`. At first glance the list appears immutable. However, if the API returns `Collections.unmodifiableList(backingList)`, another task mutating `backingList` still causes the caller to observe the list changing. Even `List.copyOf` produces a list unmodifiable only in **structure**, while **reference elements** inside can still be mutated.

This lesson belongs to the **Java Data Modeling** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will distinguish **mutable collections**, **unmodifiable views**, **structural snapshots**, **shallow immutability**, and **deep immutability**; then design APIs, transformations, and tests to prevent state leaks. This provides a practical foundation when applying pure functions, immutable data, higher-order functions, and side-effect management in Java.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **unmodifiable through one reference** differs from **contents that cannot change**.
2. Compare `Collections.unmodifiableList`, `List.of`, `List.copyOf`, and `Arrays.asList` across source behavior, elements, `null`, and Java versions.
3. Identify **aliasing** bugs (multiple references pointing to one mutable object) and apply **defensive copying** at the right boundaries.
4. Distinguish **structural immutability** from **element immutability**, designing snapshots deep enough for the contract.
5. Use `Stream`, `map`, `filter`, and copying to return new result lists without mutating inputs.
6. Understand limits regarding **concurrency**, publishing snapshots, allocation costs, and scenarios needing a live view.
7. Write tests catching both direct edits and source mutations through another reference.

## 1. Three Questions to Separate When Saying "Immutable"

A list can answer three distinct questions differently:

1. **Can structure be modified via the held reference?** For example `list.add(...)`, `list.remove(...)`, `list.set(...)`.
2. **If the original source is mutated via another reference, does this list change?** This distinguishes a **snapshot** from a **live view**.
3. **If a list element is a mutable object, can the element's state change?** This distinguishes **deep vs. shallow immutability**.

These three axes are not synonyms. You can hold a reference blocking additions/removals while still observing source mutations; or hold a snapshot with fixed size and order whose elements each have a mutable `status` field.

### 1.1. Quick Comparison Table

| How the List Is Created | Structural Mutation via Result? | Do Later Source Edits Appear? | Can Mutable Elements Change? |
|---|---|---|---|
| `new ArrayList<>(source)` | Yes | No, for structural changes to `source` | Yes, if elements are shared |
| `Collections.unmodifiableList(source)` | No | **Yes**: this is a view over `source` | Yes |
| `Collections.unmodifiableList(new ArrayList<>(source))` | No | Not via `source`; depends on whether anything retains the backing copy | Yes |
| `List.of(a, b, c)` | No | No source list to synchronize structure with | Yes, if `a/b/c` are mutable |
| `List.copyOf(source)` | No | Does not reflect later structural changes to `source` | Yes, if elements are mutable |
| `Arrays.asList(array)` | No add/remove; **`set` allowed** | **Yes**: backed by the array | Yes |

This table describes **observable behavior**, not guarantees about implementation classes, copy depth, or memory internals.

### 1.2. Precise Terminology

- **Mutable collection:** allows modifying contents or structure through its API.
- **Unmodifiable collection:** blocks mutation operations through the returned interface; **does not assert the backing source is immutable**.
- **Unmodifiable view:** an object reading through a mutable backing collection; backing updates are observable through the view.
- **Snapshot:** a point-in-time capture of values/structure, detached from subsequent source changes.
- **Shallow copy:** copies the container and element references, **without** deep-copying element objects.
- **Deep immutability:** all contents reachable from the resulting data also stay unchanged after creation, under a clear contract.

In many applications, a **structural snapshot** suffices; in others, such as passing messages across threads or storing audit history, immutable elements are also needed.

## 2. Aliasing: Why Inspecting One Variable Is Not Enough

In Java, reference-type variables hold **object references**, not full copies of object contents. Two variables can reference the same list:

```java
import java.util.ArrayList;
import java.util.List;

List<String> original = new ArrayList<>();
original.add("A");

List<String> alias = original;
alias.add("B");

System.out.println(original); // [A, B]
System.out.println(alias);    // [A, B]
```

The assignment `alias = original` **creates no copy**. Both variables point to the same `ArrayList`. If a function keeps this reference and mutates the list, it produces a side effect observable by the caller.

### 2.1. A Function That Looks Like a Transformation Yet Mutates Input

```java
static List<String> appendUnsafe(List<String> source, String value) {
    source.add(value);
    return source;
}

List<String> input = new ArrayList<>();
input.add("first");

List<String> output = appendUnsafe(input, "second");

// input == output (same reference)
// both input and output hold ["first", "second"].
```

In pure functional style, we transform data so **inputs remain unchanged**, returning a new result:

```java
static List<String> appendedCopy(
        List<String> source,
        String value
) {
    List<String> result = new ArrayList<>(source);
    result.add(value);
    return result;
}

List<String> input = new ArrayList<>();
input.add("first");

List<String> output = appendedCopy(input, "second");

// input is still ["first"].
// output is ["first", "second"].
```

`appendedCopy` creates a new list, yet **the returned list is still mutable**. To forbid callers from adding/removing via the result, also apply an `unmodifiable` policy and, if needed, snapshot semantics.

> *Copying* and *forbidding modification* are two separate decisions. An API can copy while leaving the copy mutable; or forbid editing a view whose source continues changing.

## 3. `Collections.unmodifiableList`: An Unmodifiable View

`Collections.unmodifiableList(list)` has existed since early Java versions, including Java 8. It creates an **unmodifiable view** over the passed-in list. Mutation operations via the view such as `add` or `set` fail, yet the backing list can still be mutated via another reference.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> backing = new ArrayList<>();
backing.add("A");

List<String> readonlyView =
        Collections.unmodifiableList(backing);

System.out.println(readonlyView); // [A]

backing.add("B");

System.out.println(readonlyView); // [A, B]

// readonlyView.add("C"); // UnsupportedOperationException
```

Callers cannot modify the view **through the view itself**, yet observe `B` added via `backing`. This is the **expected behavior** of an *unmodifiable view*, not a library bug.

### 3.1. Reference Diagram

```text
  backing -----------------+
                           |
                           v
                    Mutable ArrayList
                       ["A", "B"]
                           ^
                           |
  readonlyView ---------- View
                 (blocks add/remove/set)

backing.add("C") -> readonlyView reads ["A", "B", "C"].
```

The view and source share a backing list. Blocking writes through the view **does not block** writes through `backing`.

### 3.2. When a Source-Independent Result Is Needed

To decouple structure from the source in Java 8, **copy first, wrap second**:

```java
List<String> input = new ArrayList<>();
input.add("A");

List<String> snapshot = Collections.unmodifiableList(
        new ArrayList<>(input)
);

input.add("B");

System.out.println(input);    // [A, B]
System.out.println(snapshot); // [A]
```

Here the intermediate `ArrayList` is a **fresh backing list**. When only `snapshot` is published and nobody retains a mutable reference to that backing list, structure seen through `snapshot` stays stable.

Still, this remains a **shallow copy**: if elements are mutable objects shared with `input`, element state can still change.

### 3.3. When Is an Unmodifiable View Intentional?

Live views are not always wrong. If a component owns an internal list and wants to expose a **read-only window reflecting current state**, a view serves that purpose. Still, the contract must state clearly:

- Results **can change when the source updates**.
- Who owns write access to the source?
- Can readers retain the view after the call returns?
- What synchronization exists when multiple threads read/write?

If callers expect a **point-in-time stable snapshot**, never return a live view and call it a snapshot.

## 4. `List.of` and `List.copyOf`: Structurally Independent Unmodifiable Lists

Since **Java 9**, `List.of(...)` creates an unmodifiable list directly from elements:

```java
import java.util.List;

List<String> names = List.of("Lan", "An");

System.out.println(names); // [Lan, An]

// names.add("Bình"); // UnsupportedOperationException
// names.set(0, "Mai"); // UnsupportedOperationException
```

`List.of` has no user-owned backing `ArrayList` syncing over time. It fits when elements are known upfront.

Since **Java 10**, `List.copyOf(collection)` creates an unmodifiable list holding the input collection's elements:

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>();
source.add("A");

List<String> snapshot = List.copyOf(source);
source.add("B");

System.out.println(source);   // [A, B]
System.out.println(snapshot); // [A]

// snapshot.set(0, "X"); // UnsupportedOperationException
```

Here is the core difference from `Collections.unmodifiableList(source)`: **subsequent structural changes to `source` are not reflected in `List.copyOf`'s result**.

### 4.1. `copyOf` Does Not Guarantee Allocating a New Object

If the input is already a suitable unmodifiable list, Java **may reuse** that instance. Never write code relying on:

```java
// Not a guaranteed contract:
// List.copyOf(existing) != existing
```

Rely on **value and unmodifiability contracts**, not object identity. Compare contents with `equals` when appropriate; never use `==` to infer whether two lists are decoupled.

### 4.2. `List.of` and `List.copyOf` Reject `null` Elements

```java
List<String> good = List.of("A", "B");

// Throws NullPointerException:
// List<String> bad = List.of("A", null);

List<String> source = new ArrayList<>();
source.add("A");
source.add(null);

// Throws NullPointerException:
// List<String> badCopy = List.copyOf(source);
```

If `null` means "missing data," choose an explicit representation: filter missing values, use `Optional` at boundaries, or use a tagged result type. **Do not silently discard `null`s** if business logic needs to know where data was missing.

### 4.3. `Set` and `Map` Equivalents

Java provides sibling factories:

- `Set.of(...)` and `Map.of(...)` (since Java 9).
- `Set.copyOf(collection)` and `Map.copyOf(map)` (since Java 10).

They return **unmodifiable** collections. These `of`/`copyOf` factories reject `null` per each API's rules. `Set.of` rejects duplicates; `Set.copyOf` on a collection with duplicates retains one representative under `Set` semantics without guaranteeing which equal element or order is kept.

`Map.copyOf` snapshots **key/value mappings** into the resulting structure without deep-copying key or value objects. If a key is a mutable object whose `equals`/`hashCode` changes, lookups still break even though the map blocks adding/removing entries.

## 5. `Arrays.asList`: Fixed-Size, Not Immutable

`Arrays.asList(array)` is a frequent source of confusion. The returned list has **fixed size**, **backed by the passed-in array**. It disallows size-changing `add` or `remove`, yet permits `set` to overwrite existing slots.

```java
import java.util.Arrays;
import java.util.List;

String[] array = { "A", "B" };
List<String> fixedSize = Arrays.asList(array);

fixedSize.set(0, "X");
System.out.println(Arrays.toString(array)); // [X, B]

array[1] = "Y";
System.out.println(fixedSize); // [X, Y]

// fixedSize.add("Z"); // UnsupportedOperationException
```

Takeaway: **fixed-size** differs from **unmodifiable**. `Arrays.asList` both permits `set` and reflects mutations from the backing array.

### 5.1. Wrapping `Arrays.asList` Still Does Not Stop Array Mutations

```java
String[] array = { "A", "B" };

List<String> view = java.util.Collections.unmodifiableList(
        Arrays.asList(array)
);

array[0] = "CHANGED";

System.out.println(view); // [CHANGED, B]
```

The view blocks `set` through `view`, yet the underlying array can still be mutated directly. For a structural snapshot on Java 10+, use:

```java
List<String> snapshot = List.copyOf(Arrays.asList(array));
```

On Java 8, create `new ArrayList<>(Arrays.asList(array))` and wrap it with `Collections.unmodifiableList`.

### 5.2. Comparing Observable Traits

| API | Add / Remove? | Overwrite via `set`? | Sees Source Edits? |
|---|---|---|---|
| `new ArrayList<>(source)` | Yes | Yes | No, for `source` structure |
| `Arrays.asList(array)` | No | Yes | Yes, via array |
| `Collections.unmodifiableList(source)` | No | No | Yes, via `source` |
| `List.of(...)` | No | No | No caller-mutable backing list |
| `List.copyOf(source)` | No | No | No, for `source` structure |

For every row, **mutable element objects** remain an independent mutation axis to evaluate.

## 6. Shallow Copies: Elements Can Change Even When the List Is Unmodifiable

Suppose elements are mutable objects:

```java
final class MutableProduct {
    private final String sku;
    private int stock;

    MutableProduct(String sku, int stock) {
        this.sku = sku;
        this.stock = stock;
    }

    String getSku() {
        return sku;
    }

    int getStock() {
        return stock;
    }

    void setStock(int nextStock) {
        this.stock = nextStock;
    }
}
```

Take a structural copy:

```java
MutableProduct product = new MutableProduct("SKU-1", 5);
List<MutableProduct> source = new ArrayList<>();
source.add(product);

List<MutableProduct> snapshot = List.copyOf(source);

source.clear();
System.out.println(snapshot.size()); // 1

product.setStock(0);
System.out.println(snapshot.get(0).getStock()); // 0
```

`List.copyOf` returned a list **unaffected by `source.clear()`**. Yet it retains the reference to `product` itself, so once `product.setStock(0)` runs, readers of `snapshot.get(0)` observe the new state.

That is **shallow immutability**: the container is stable, while inner objects may not be.

### 6.1. Designing Immutable Element Values

In Java 8, use a class with `final` fields and no setters:

```java
final class ProductSnapshot {
    private final String sku;
    private final int stock;

    ProductSnapshot(String sku, int stock) {
        this.sku = java.util.Objects.requireNonNull(sku, "sku");
        if (stock < 0) {
            throw new IllegalArgumentException("stock must be non-negative");
        }
        this.stock = stock;
    }

    String getSku() {
        return sku;
    }

    int getStock() {
        return stock;
    }
}
```

`String` is immutable and `int` is primitive, so contents observed via `ProductSnapshot` cannot change after construction through exposed APIs.

### 6.2. Snapshotting Elements Too, Not Just the Container

```java
import java.util.stream.Collectors;

static List<ProductSnapshot> snapshotProducts(
        List<MutableProduct> products
) {
    List<ProductSnapshot> copies = products.stream()
            .map(product -> new ProductSnapshot(
                    product.getSku(),
                    product.getStock()
            ))
            .collect(Collectors.toList());

    return List.copyOf(copies); // Java 10 and later.
}
```

This creates **new element objects** and an unmodifiable list. If the source changes **after the call finishes**, the constructed `ProductSnapshot` data does not change with it.

**Limitation:** this does not guarantee a consistent concurrent snapshot if **other threads mutate the source mid-read/copy**. For a logically consistent point-in-time snapshot, use synchronization or a data source offering its own snapshot protocol (see Section 11).

### 6.3. `record` Does Not Automatically Bring Deep Immutability

From Java 16, `record` offers concise syntax for many data objects:

```java
record ProductSnapshotV2(String sku, int stock) {
    ProductSnapshotV2 {
        java.util.Objects.requireNonNull(sku);
        if (stock < 0) throw new IllegalArgumentException();
    }
}
```

However, if a record holds `List<MutableProduct>`, `record` only prevents **reassigning the field reference via standard APIs**; it neither copies the list nor snapshots element objects. A record wanting a list snapshot can defensively copy in its **compact constructor**, while still evaluating element depth.

## 7. Defensive Copies at Constructor and Getter Boundaries

A class preserving immutability must guard **two reference leak paths**:

1. **Incoming:** the constructor stores a mutable list still owned by the caller.
2. **Outgoing:** the getter returns a direct reference to an internal mutable list.

### 7.1. Retaining the Incoming Reference in the Constructor Is Dangerous

```java
final class BadOrder {
    private final List<String> items;

    BadOrder(List<String> items) {
        this.items = items; // Retains the caller's reference.
    }

    List<String> getItems() {
        return java.util.Collections.unmodifiableList(items);
    }
}

List<String> input = new ArrayList<>();
input.add("A");

BadOrder order = new BadOrder(input);
input.add("B");

System.out.println(order.getItems()); // [A, B]
```

Declaring `items` as `final` only prevents **reassigning the field** after normal construction. It does not stop the caller from mutating the list the field points to.

### 7.2. Copying in the Constructor and Publishing the Snapshot in the Getter

```java
import java.util.List;
import java.util.Objects;

final class OrderSnapshot {
    private final List<String> items;

    OrderSnapshot(List<String> items) {
        Objects.requireNonNull(items, "items");
        this.items = List.copyOf(items); // Java 10+.
    }

    List<String> getItems() {
        return items;
    }
}

List<String> input = new ArrayList<>();
input.add("A");

OrderSnapshot order = new OrderSnapshot(input);
input.add("B");

System.out.println(order.getItems()); // [A]
```

This is a clean design when elements are immutable **`String`s** without `null`, and the input is not concurrently mutated while the constructor reads it. The constructor **copies/guards data at the boundary**, and the getter returns the stored unmodifiable list directly.

The getter need not allocate a fresh copy on every call **if the stored state is truly stable**. That avoids extra allocations and keeps one source of truth.

### 7.3. What If the Class Updates State Internally?

A class with mutable internal state can still return **a fresh snapshot on each read**:

```java
final class MutableCatalog {
    private final List<String> internal = new ArrayList<>();

    synchronized void add(String sku) {
        internal.add(sku);
    }

    synchronized List<String> snapshot() {
        return List.copyOf(internal); // Java 10+.
    }
}
```

`synchronized` prevents `add` and `snapshot` **on the same instance** from interleaving mid-copy. The returned structural snapshot is independent of later additions. This does not make `MutableCatalog` itself immutable; it secures the **`snapshot()` read API** under the implemented synchronization.

If mutable elements were shared, elements would still need copying or immutable conversion at the boundary.

## 8. Getters, `subList`, `keySet`, and Easily Overlooked Views

`Collections.unmodifiableList` is not the only API returning a view. Several Java APIs return **views backed by another structure**.

### 8.1. `subList` Is Typically a View

```java
List<String> source = new ArrayList<>();
source.add("A");
source.add("B");
source.add("C");

List<String> firstTwo = source.subList(0, 2);
firstTwo.set(0, "X");

System.out.println(source); // [X, B, C]
```

`subList` is backed by the original list: edits through the view mutate the backing list and vice versa. If the backing list undergoes **structural modifications outside the view** after creation, the view's behavior becomes undefined for normal snapshot expectations. Never treat `subList` as an independent copy.

When an independent list is needed:

```java
List<String> independent = List.copyOf(source.subList(0, 2));
```

### 8.2. `Map.keySet` and `Map.values` Are Views

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Set;

Map<String, Integer> scores = new HashMap<>();
scores.put("A", 10);

Set<String> keysView = scores.keySet();

scores.put("B", 20);
System.out.println(keysView); // Contains "A" and "B".
```

`keysView` is not a snapshot of the key list. For a structurally stable snapshot of keys:

```java
Set<String> keysSnapshot = Set.copyOf(scores.keySet());
```

Similarly, `entrySet`, `values`, and other map views reflect the backing map. **Having a `Set` or `Collection` return type does not mean data was snapshotted.**

### 8.3. An Unmodifiable Wrapper Can Still Wrap a Live View

```java
Set<String> readonlyKeys =
        java.util.Collections.unmodifiableSet(scores.keySet());

scores.put("C", 30);

// readonlyKeys can still observe key "C".
```

Blocking adds/removes through `readonlyKeys` does not detach it from `scores`.

## 9. Streams: Transforming Data Without Mutating the Source

In Java, `Stream` expresses **data pipelines** with higher-order functions. To follow functional design, callbacks passed to `map`, `filter`, and intermediate steps should **avoid mutating the source or external state** without compelling reason.

```java
import java.util.List;
import java.util.Locale;
import java.util.stream.Collectors;

static List<String> normalizedNames(List<String> rawNames) {
    return rawNames.stream()
            .map(String::trim)
            .filter(name -> !name.isEmpty())
            .map(name -> name.toLowerCase(Locale.ROOT))
            .collect(Collectors.toList());
}
```

Here each `String` is an immutable value, and transformations leave `rawNames` untouched. However, note the distinction: **`Collectors.toList()` does not promise an unmodifiable returned list**. Its specification makes no guarantees on implementation type, mutability, serializability, or thread safety.

If the API contract requires an **unmodifiable list**:

```java
static List<String> normalizedSnapshot(List<String> rawNames) {
    List<String> values = rawNames.stream()
            .map(String::trim)
            .filter(name -> !name.isEmpty())
            .map(name -> name.toLowerCase(Locale.ROOT))
            .collect(Collectors.toList());

    return List.copyOf(values); // Java 10+.
}
```

### 9.1. Options by Java Version

| Stream Terminal Step | Version | Contract to Remember |
|---|---|---|
| `collect(Collectors.toList())` | Java 8+ | No unmodifiable guarantee |
| `collect(Collectors.toUnmodifiableList())` | Java 10+ | Unmodifiable; rejects `null` |
| `stream().toList()` | Java 16+ | Unmodifiable; does not match `Collectors.toList()` semantics |
| `collect(Collectors.collectingAndThen(toList(), Collections::unmodifiableList))` | Java 8+ | Wraps the freshly collected list; structurally stable if backing never leaks |
| `List.copyOf(collected)` | Java 10+ | Unmodifiable; structurally detached from `collected` after copy |

With `Stream.toList()` in Java 16+, the result is unmodifiable; unlike `Collectors.toUnmodifiableList()`, it allows `null` elements present in the stream. Do not assume the two behave identically just because both mention "toList" or "unmodifiable."

### 9.2. Running a Pipeline After the Source Mutates

Intermediate stream operations are typically **lazy**:

```java
List<String> source = new ArrayList<>();
source.add("A");

java.util.stream.Stream<String> pipeline = source.stream()
        .map(String::trim);

source.add("B");

// Only now does the pipeline execute a terminal operation.
List<String> result = pipeline.collect(Collectors.toList());
```

In this sequential illustration, the terminal operation can observe updates made prior to execution. Conversely, modifying the source **while iterating or running in parallel** without proper protocols leads to undefined behavior or Stream contract violations.

Never treat a `Stream` as an "immutable snapshot" taken at `source.stream()`. When a point-in-time snapshot is needed, **snapshot the source first**:

```java
List<String> stableInput = List.copyOf(source);
List<String> result = stableInput.stream()
        .map(String::trim)
        .collect(Collectors.toList());
```

For `String`, a structural snapshot with immutable elements avoids later source edits. For mutable elements, revisit Section 6.

### 9.3. Side-Effecting Callbacks Break Reasoning

```java
List<String> audit = new ArrayList<>();

List<String> output = source.stream()
        .map(value -> {
            audit.add(value); // Writes to external state.
            return value.trim();
        })
        .collect(Collectors.toList());
```

This may run sequentially, yet is no longer a pure value transformation. In a parallel stream, mutating `audit` from multiple threads is unsafe. Separate **pure transformation** from **I/O recording**, or use a proper collector when aggregating secondary results.

## 10. Designing Immutable State Transitions

Suppose application state holds a list of SKUs:

```java
final class InventoryState {
    private final List<String> skus;

    InventoryState(List<String> skus) {
        this.skus = List.copyOf(skus);
    }

    List<String> getSkus() {
        return skus;
    }
}
```

A transition function can **accept the old state and return a new state** without modifying the old object:

```java
static InventoryState addSku(
        InventoryState current,
        String sku
) {
    List<String> next = new ArrayList<>(current.getSkus());
    next.add(sku);
    return new InventoryState(next);
}

InventoryState first = new InventoryState(List.of("A"));
InventoryState second = addSku(first, "B");

System.out.println(first.getSkus());  // [A]
System.out.println(second.getSkus()); // [A, B]
```

This mirrors functional `State` transitions `S → S`: new state is expressed as a **value**, while the previous state remains intact for testing, diffing, or history.

### 10.1. Multi-Step Transitions Without Mutating Prior State

```java
InventoryState initial =
        new InventoryState(List.of("A"));

InventoryState afterOne = addSku(initial, "B");
InventoryState afterTwo = addSku(afterOne, "C");

// initial  : [A]
// afterOne : [A, B]
// afterTwo : [A, B, C]
```

The transition is pure only if:

- Input `InventoryState` is stable;
- `sku` is a valid immutable value;
- The function neither reads nor writes external state;
- Constructors and helpers harbor no hidden side effects.

### 10.2. Trade-Offs of Copying on Every Update

With `ArrayList`, `new ArrayList<>(old)` copies the current list. For length `n`, each new version costs roughly `O(n)`. Adding `n` elements one by one via repeated full copies approaches `O(n²)` total cost.

Options depending on requirements:

- Batch edits inside a **local mutable builder**, then publish one unmodifiable snapshot.
- Use **persistent** data structures with structural sharing when retaining many long-lived versions.
- Maintain a single-owner mutable collection in an orchestrating scope, snapshotting only at publication boundaries.
- Measure performance and memory before optimizing; do not sacrifice contracts over unmeasured cost assumptions.

**Functional Programming does not ban all internal mutation.** What matters is **externally observable immutability** and clear side-effect boundaries.

## 11. Concurrency: Snapshots Do Not Replace Synchronization

Multithreaded code highlights the boundary between "unmodifiable" and "thread-safe to share."

### 11.1. Unmodifiable Views Are Not Automatically Safe When Backing Mutates

```java
List<String> backing = new ArrayList<>();
List<String> view = java.util.Collections.unmodifiableList(backing);

// Thread A reads view; thread B adds/removes on backing.
```

`view` blocks writes through itself, yet **adds no synchronization** over `backing`. If thread B mutates the `ArrayList` while thread A iterates, reads may fail to observe a consistent snapshot.

`ConcurrentModificationException`, when thrown, is only a **best-effort** detection check in certain iterators—**not a guarantee of catching every race**, and certainly not a synchronization mechanism.

### 11.2. Snapshotting a Mutating Source Also Needs a Protocol

```java
List<String> copied = List.copyOf(backing);
```

This call does not make **concurrent updates occurring on `backing`** safe. To ensure the snapshot reflects a valid source state, use a shared lock, a data structure guaranteeing consistent reads, or a source-supported snapshot API.

`MutableCatalog` in Section 7 uses `synchronized` on both updates and snapshotting to prevent interleaving on the same instance.

### 11.3. Publishing Immutable Snapshots via Atomic References

When a collection holds only immutable values like `String`, snapshots can be held in an `AtomicReference`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;

final class SnapshotRegistry {
    private final AtomicReference<List<String>> current =
            new AtomicReference<>(List.of());

    List<String> read() {
        return current.get();
    }

    void add(String value) {
        current.updateAndGet(previous -> {
            List<String> next = new ArrayList<>(previous);
            next.add(value);
            return List.copyOf(next);
        });
    }
}
```

Here:

1. Every published state is an **unmodifiable** list.
2. Readers obtain a stable snapshot reference; subsequent updates create a new list and swap the reference atomically.
3. `AtomicReference.updateAndGet` may retry the update function under contention; **the update function must have no side effects** like non-idempotent logging, sending emails, or generating external IDs.

This pattern pays copy cost proportional to list size. It fits read-heavy, write-light workloads with modest list sizes. If elements are mutable or updates enforce complex invariants, further design is required.

### 11.4. Do Not Mistake "Safe to Read" for "System Needs No Synchronization"

A snapshot with immutable contents that is **safely published** can be shared across threads for lock-free reading under appropriate policies. However, **coordinating multiple updates**, cross-object consistency, database writes, or cancellations still require dedicated mechanisms.

When a function decides based on an old snapshot and writes to an external source, **time-of-check/time-of-use (TOCTOU)** hazards remain. A snapshot tells you **what data you observed**, not that external state remains identical at write time.

## 12. Working with Java 8 and Newer Versions

Not every project runs modern Java. Examples must match available APIs.

| API or Feature | Available Since | Keep in Mind |
|---|---|---|
| `Collections.unmodifiableList` | Early Java, in Java 8 | Unmodifiable **view**; can track source changes |
| `new ArrayList<>(source)` | In Java 8 | Shallow copy; result remains mutable |
| `Arrays.asList` | In Java 8 | Fixed-size view backed by array |
| `List.of`, `Set.of`, `Map.of` | Java 9 | Unmodifiable factories |
| `List.copyOf`, `Set.copyOf`, `Map.copyOf` | Java 10 | Structurally unmodifiable snapshots |
| `Collectors.toUnmodifiableList` | Java 10 | Unmodifiable collector; rejects `null` |
| `Stream.toList` | Java 16 | Unmodifiable result |
| Standard `record` | Java 16 | Concise data modeling; **not deeply immutable automatically** |

### 12.1. Creating a Read-Only Snapshot in Java 8

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

static <T> List<T> readonlySnapshot(List<? extends T> source) {
    return Collections.unmodifiableList(
            new ArrayList<T>(source)
    );
}
```

This creates a fresh backing `ArrayList` and returns an unmodifiable view over it. Structure is detached from `source` after copying assuming `source` was stable during the read. Still, it is a **shallow copy** and, unlike `List.copyOf`, permits `null` elements.

### 12.2. When Upgrading Java Versions

Do not mechanically replace every `Collections.unmodifiableList(source)` with `List.copyOf(source)` without checking:

- **Live view vs. snapshot semantics:** if an API intentionally lets callers observe backing updates, switching to a snapshot alters behavior.
- **`null`:** `List.copyOf` throws on `null` elements; older wrappers may allow them.
- **Mutable elements:** swapping the collection API does not solve deep immutability.
- **Object identity:** never rely on `==` for `List` value comparisons.
- **Snapshot frequency:** copying can raise CPU and memory usage for large or rapidly changing sources.

Syntax upgrades must go hand in hand with **contract tests**, not blind search-and-replace.

## 13. Choosing Based on Real Needs

| Need | Usually Suitable Option | Caveats |
|---|---|---|
| Constant list written inline in code | `List.of(...)` | Java 9+, forbids `null` |
| Return snapshot from mutable list | `List.copyOf(source)` | Java 10+, elements may still be mutable |
| Snapshot in Java 8 | `Collections.unmodifiableList(new ArrayList<>(source))` | Shallow copy; guard the backing copy |
| Return read-only view reflecting live updates | `Collections.unmodifiableList(source)` | Document live-view semantics and sync policy clearly |
| Fixed-size list sharing an array | `Arrays.asList(array)` | `set` mutates array; not immutable |
| Return data with mutable elements needing stability | Copy elements into immutable types, then `List.copyOf` | Clarify depth and data constraints |
| Stream pipeline returning unmodifiable list | `Collectors.toUnmodifiableList()` or `Stream.toList()` | Check Java version and `null` rules |
| Many reader threads, rare writes | Immutable snapshot, safely published | Does not replace business transactions or sync |
| Frequent updates over large sets | Local builder or persistent collection | Weigh allocation and structural sharing |

For public APIs, **method names** should convey meaning too. `getLiveView()`, `snapshot()`, and `copyMutable()` are three distinct contracts. If a method is simply named `getItems()`, document what callers receive, what can mutate, and whether the source can change afterward.

### 13.1. A Three-Step Selection Rule

1. **Can the source continue changing?** If yes and readers need stable history, copy at the boundary.
2. **May callers mutate the result?** If not, return an unmodifiable result after clarifying its backing source.
3. **Can elements themselves change?** If yes and a truly stable snapshot is required, convert elements to immutable types or copy deeply enough.

Once these three questions have explicit answers, choosing among mutable collections, unmodifiable views, and immutable snapshots becomes straightforward.

## 14. Testing What Must Not Change

For a collection advertised as a structurally immutable snapshot, tests must check **both directions**:

1. Cannot modify directly through the returned result.
2. Modifying the original source **after snapshotting** does not alter the result.

### 14.1. Testing No Direct Modification

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>();
source.add("A");
List<String> snapshot = List.copyOf(source);

boolean rejected = false;
try {
    snapshot.add("X");
} catch (UnsupportedOperationException expected) {
    rejected = true;
}

if (!rejected) {
    throw new AssertionError("Snapshot allowed modification");
}
```

### 14.2. Testing No Reflection of Source Edits

```java
List<String> source = new ArrayList<>();
source.add("A");

List<String> snapshot = List.copyOf(source);
source.add("B");
source.set(0, "X");

if (!snapshot.equals(List.of("A"))) {
    throw new AssertionError("Snapshot changed with source");
}
```

Replacing `List.copyOf(source)` with `Collections.unmodifiableList(source)` causes the second test to **fail**, immediately exposing the difference between view and snapshot.

### 14.3. Testing Element Immutability

```java
MutableProduct mutable = new MutableProduct("SKU-1", 5);
List<MutableProduct> source = List.of(mutable);

List<ProductSnapshot> snapshot = snapshotProducts(source);
mutable.setStock(99);

if (snapshot.get(0).getStock() != 5) {
    throw new AssertionError("Snapshot element mutated");
}
```

This test catches a broken implementation that only calls `List.copyOf(source)` while **retaining mutable objects**. For multi-level nested data, test at every mutable boundary.

### 14.4. Testing Concurrency Is More Than "Saw No Exception"

Running once without `ConcurrentModificationException` **does not prove thread safety**. In multithreaded code, state clear invariants (such as snapshots always containing consistent lists without mixing two versions) and test under controlled contention. Base synchronization on **API contracts and the Java Memory Model**, not a single stress run that happened to pass.

## 15. Self-Check Exercises

**Question 1.** Why does `List<String> a = original;` not create a copy of the list? Describe the effect of `a.add("X")`.

**Question 2.** Given:

```java
List<String> backing = new ArrayList<>();
backing.add("A");
List<String> view = Collections.unmodifiableList(backing);
backing.add("B");
```

What does `view` contain? Why is `view.add("C")` blocked while `backing.add("B")` still affects `view`?

**Question 3.** Distinguish `new ArrayList<>(source)`, `Collections.unmodifiableList(source)`, and `List.copyOf(source)` by modifiability and whether source edits appear.

**Question 4.** Is `Arrays.asList(array)` immutable? What do `set` and mutating `array[i]` directly do?

**Question 5.** Why is `List.copyOf(List<MutableProduct>)` insufficient for a deeply immutable inventory history?

**Question 6.** A constructor stores `this.items = items` and the getter returns `Collections.unmodifiableList(items)`. The caller mutates `items` after construction. What changes? Fix the constructor for Java 10+.

**Question 7.** A Stream uses `collect(Collectors.toList())`. Can we guarantee the returned list is unmodifiable? If that contract is needed, give two options by Java version.

**Question 8.** Should `source.stream()` be treated as a snapshot upon Stream creation? What does calling `List.copyOf(source)` before creating the Stream achieve?

**Question 9.** Why does `Collections.unmodifiableList(backing)` not make an `ArrayList` safe for concurrent reads and writes?

**Question 10.** In `AtomicReference.updateAndGet`, why should the state-transition function avoid sending emails or writing logs on every invocation?

**Question 11.** Why can a record holding `List<MutableProduct>` still change contents after creation even though all record components are `final`?

**Question 12.** When an API needs a live view of updating data, why is switching to `List.copyOf` a **behavioral change** rather than just an implementation optimization?

**Question 13.** Propose a signature and implementation approach for `snapshotProducts` taking a `List<MutableProduct>` and returning an unmodifiable list of values unaffected by future `stock` edits.

<details>
<summary>Suggested Answers</summary>

1. Assignment copies only **the reference**. Both variables point to one object, so `a.add("X")` mutates the list seen through `original`.
2. `view` contains `["A","B"]`. The view blocks mutations through itself, yet reads directly from the backing list; source updates remain visible.
3. `new ArrayList<>(source)` creates a **mutable** shallow copy; `unmodifiableList(source)` blocks writes through the view yet **tracks `source`**; `List.copyOf(source)` is unmodifiable and ignores later structural changes to `source`.
4. No. `Arrays.asList` allows `set` to overwrite array elements, and mutating `array[i]` directly is visible through the list.
5. Because it copies only **element references**. Code can still call `setStock` on the shared objects.
6. The getter still observes updates to the shared list. In the constructor, use `this.items = List.copyOf(items)`; the getter can return that captured list when elements are immutable.
7. No. `Collectors.toList()` does not promise an unmodifiable result. Use `Collectors.toUnmodifiableList()` (Java 10+) or `Stream.toList()` (Java 16+), noting differences regarding `null`.
8. No. Streams are typically lazy and read the source when terminal operations run. Copying the source first bases traversal on a **structural snapshot**, assuming elements are stable and snapshotting itself is safe.
9. The wrapper does not synchronize reads with mutations on `ArrayList`. Use shared locking, safe snapshot publication, or a concurrent collection with an appropriate contract.
10. Because under contention, the function passed to `updateAndGet` may execute multiple times, causing **duplicate sends or logs** even though only one update succeeds.
11. Records protect component field references only; they neither snapshot lists nor freeze child objects. Defensively copy and check element depth.
12. A live view is designed to reflect new state; `List.copyOf` is a point-in-time snapshot, so readers stop seeing later updates.
13. E.g., `List<ProductSnapshot> snapshotProducts(List<MutableProduct> source)`; map each `MutableProduct` into a new immutable `ProductSnapshot`, then wrap the container with `List.copyOf`. If the source mutates concurrently during copying, use external synchronization or a dedicated snapshot source.

</details>

## Key Takeaways

- **Unmodifiable via a reference** does not mean **the value never changes**: `Collections.unmodifiableList(source)` reflects mutations to a mutable source.
- **Structural snapshots** like `List.copyOf(source)` isolate the result from future structural edits to the source, yet **do not deep-copy elements**.
- `Arrays.asList(array)` is a fixed-size list **backed by an array**, allowing `set` and reflecting array edits.
- **Defensive copies** must guard API ingress and egress boundaries; when elements are mutable, snapshot them into immutable values at the right depth.
- **Streams and pure callbacks** make transformations easier to reason about, yet `Collectors.toList()` does not guarantee unmodifiability and `stream()` is not a snapshot.
- **Concurrency and performance still require explicit design**: unmodifiable views are not thread-safe; snapshots must be safely constructed/published, and copying carries resource costs.
