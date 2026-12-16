# Creating New Data Versions Instead of Mutating Old Data

When processing a shopping cart, we often start with the state "two books" and update it to "three books". The familiar approach in object-oriented programming is calling a setter or mutating a shared `Map`. In **functional programming**, we can choose a different contract: **every change produces a new state value, while the previous state remains unchanged**.

For example, from cart `v1` containing two books, an operation that increases the quantity can return `v2` containing three books. Both versions exist as two independent values. A reader can compute the total price of `v1` even after `v2` is created, compare the differences between them, or use `v1` to reproduce a bug. This brings benefits for **reasoning**, **testing**, **undo/redo**, **taking snapshots**, and **coordinating across processing threads**.

However, creating a new version is not merely adding a `version` number, does not mean copying the entire object graph every time, and **does not automatically solve concurrent update conflicts**. This lesson belongs to the **Immutable Data** chapter of the **`FUNCTIONAL_PROGRAMMING`** module. We will progress from the value model and mutable reference traps to a complete Java 17 program and deliberate performance trade-offs.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain an **immutable state update**: a function takes an old state, returns a new state, and does not mutate the provided state.
- Distinguish **old value**, **snapshot**, **read-only view**, **shallow copy**, **deep copy**, **copy-on-write**, and **persistent data structure**.
- Use `record`, `List.copyOf`, `Map.copyOf`, immutable value types, and appropriately scoped defensive constructors in Java 17.
- Write **add, update, and remove** shopping cart operations following the `Cart → Cart` pattern without side effects on the old object.
- Understand **structural sharing** and why immutable child values can be shared safely across multiple versions.
- Analyze the cost of updates, keeping history, and garbage collecting unreferenced versions.
- Distinguish immutable versioning from **database versioning**, **event sourcing**, and **conflict-control mechanisms**.
- Organize concurrent updates with a single state-ownership point, such as `AtomicReference.updateAndGet`, and understand why the updater must have no external side effects.
- Write tests to verify that old versions remain unchanged, new data is correct, inputs are not mutated, and invariants are protected.

## 2. "Mutating" and "Creating a New Version" Are Two Different Contracts

### 2.1. Mutating a Shared Object Directly

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> cart = new HashMap<>();
cart.put("BOOK", 2);

Map<String, Integer> anotherReference = cart;

cart.put("BOOK", 3);

System.out.println(cart.get("BOOK"));             // 3
System.out.println(anotherReference.get("BOOK")); // 3
```

Two variables reference the same `HashMap`. When one variable mutates the map, the other observes the change. If a function receives `cart` expecting to "calculate the total from the initial data", the value can change before the function finishes if other components still hold the ability to mutate the same object.

### 2.2. Creating a New State Value

```java
Map<String, Integer> version1 = Map.of("BOOK", 2);

Map<String, Integer> editable = new HashMap<>(version1);
editable.put("BOOK", 3);

Map<String, Integer> version2 = Map.copyOf(editable);

System.out.println(version1.get("BOOK")); // 2
System.out.println(version2.get("BOOK")); // 3
```

Here:

- `version1` is an unmodifiable map.
- We create a temporary map dedicated to the update operation.
- `version2` is a container-level unmodifiable result.
- `version1` is unaffected.

The key point is not whether a temporary `HashMap` is used. What matters is that **temporary mutation is encapsulated inside the computation**, nobody outside holds a reference to that temporary map, and the function returns a **completed value**.

### 2.3. Reading It in Pure-Function Terms

The general pattern:

\[
\operatorname{update}: S \times C \rightarrow S
\]

Where:

- `S` is the state type.
- `C` is the command or change information.
- The return value is a new `S`, while the old `S` does not change.

Example:

```text
update(cartV1, SetQuantity("BOOK", 3)) = cartV2

cartV1["BOOK"] = 2  // still holds after creating cartV2
cartV2["BOOK"] = 3
```

When an operation follows a value contract, we can evaluate it independently of when the database is written or when a request arrives. A **state transition** is a computation; **publishing or persisting the new state** is a separate responsibility.

## 3. Version Flow Diagram

```mermaid
flowchart TD
    A["Cart v0: empty"] -->|"add BOOK x2"| B["Cart v1: BOOK x2"]
    B -->|"add PEN x1"| C["Cart v2: BOOK x2, PEN x1"]
    C -->|"set BOOK x3"| D["Cart v3: BOOK x3, PEN x1"]
    D -->|"remove PEN"| E["Cart v4: BOOK x3"]
    C -. "v2 remains readable" .-> F["Reports / tests from snapshot v2"]
    B -. "v1 remains readable" .-> G["Undo / value comparison"]
```

The diagram does not imply every application must keep all versions in memory. It only states that **a version that is still referenced will not be mutated by operations that create new versions**.

If an application keeps only `cartV4` and holds no references to earlier versions, unused objects become eligible for garbage collection.

## 4. Immutability at What Level?

The word "immutable" is often used for several distinct properties:

| Concept | What Does It Mean? | Java 17 Example |
| --- | --- | --- |
| **Non-reassignable variable** | Local/field reference cannot be reassigned to another object | `final List<String> names` |
| **Read-only wrapper** | Cannot be mutated through the wrapper, though the backing source can change | `Collections.unmodifiableList(source)` |
| **Container-level snapshot** | List/map does not change with structural changes to the source after copying | `List.copyOf(source)` |
| **Deep immutability in the value model** | Elements and nested components cannot change through aliases either | `List<String>` with immutable `String` elements |
| **Persistent data structure** | Updates produce a new structure while old versions stay usable; typically shares immutable nodes | Persistent vector/tree/trie |
| **Version history** | Application stores multiple state values over time | `List<Cart> history` |
| **Database version number** | Metadata supporting synchronization, change detection, or concurrency | `version` column, optimistic locking |

**Do not equate** any one of the items above with all the others. In particular, `final` does not make an `ArrayList` immutable, and a record containing `byte[]` can still be mutated indirectly.

## 5. Trap One: A Read-Only View Is Not a Snapshot

An important example:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>();
source.add("BOOK");

List<String> view =
        Collections.unmodifiableList(source);

List<String> snapshot =
        List.copyOf(source);

source.add("PEN");

System.out.println(view);     // [BOOK, PEN]
System.out.println(snapshot); // [BOOK]
```

`view.add(...)` throws `UnsupportedOperationException`, yet **the view still reflects changes in `source`**. `snapshot` is built from the source contents at copy time and does not gain elements just because the source is mutated later.

If a method that "creates a new version" only returns `Collections.unmodifiableList(source)` without copying a mutable source, it can **fail to preserve the old version** as promised.

### 5.1. Do Not Use `==` to Check Whether a Snapshot Was Created

`List.copyOf` may reuse a list that is already unmodifiable instead of allocating a new object. Therefore, do not write a test like:

```java
assertNotSame(source, snapshot);
```

and treat that as the primary criterion of immutability. What must be proven is that **the observed value does not change after the caller mutates a mutable source**, along with the wrapper disallowing mutation.

### 5.2. `Map.copyOf` Does Not Guarantee Iteration Order

`Map.copyOf` creates an unmodifiable map and rejects `null` keys/values. However, **iteration order is not guaranteed to follow insertion order**. If a report requires ascending SKU order, an intentional choice is:

```java
import java.util.Collections;
import java.util.Map;
import java.util.TreeMap;

static Map<String, Long> sortedSnapshot(
        Map<String, Long> source
) {
    return Collections.unmodifiableMap(
            new TreeMap<>(source)
    );
}
```

Here the wrapper sits over a **newly created `TreeMap` not exposed to the caller**, so it takes a structural snapshot and preserves key ordering. Do not return the same mutable `TreeMap` to someone else and expect `unmodifiableMap` to isolate external mutations.

## 6. Trap Two: Shallow Copies and Mutable Elements

`List.copyOf` is defensive at the **list level**; it does not automatically deep-clone each element.

```java
import java.util.ArrayList;
import java.util.List;

final class MutableAddress {
    String city;

    MutableAddress(String city) {
        this.city = city;
    }
}

MutableAddress address = new MutableAddress("Hanoi");

List<MutableAddress> snapshot =
        List.copyOf(List.of(address));

address.city = "Da Nang";

System.out.println(snapshot.get(0).city); // Da Nang
```

The list structure did not change, but **the object inside did**. If a business policy depends on the city, that snapshot is not a deeply immutable value.

### 6.1. Choose Immutable Elements

If the data domain allows, design:

```java
record Address(String city) {
    Address {
        java.util.Objects.requireNonNull(city, "city");
    }
}
```

An `Address` record with an immutable `String` is a more stable value model. When you want to change the city, create `new Address("Da Nang")` instead of mutating a field on the old object.

### 6.2. Records Containing Arrays Need Two-Way Copying

A `record` does not defend arrays automatically:

```java
record UnsafeBlob(byte[] bytes) {}

byte[] source = {1, 2, 3};
UnsafeBlob blob = new UnsafeBlob(source);

source[0] = 9;
System.out.println(blob.bytes()[0]); // 9
```

A better implementation if you want to avoid mutable aliases:

```java
import java.util.Objects;

record Blob(byte[] bytes) {
    Blob {
        Objects.requireNonNull(bytes, "bytes");
        bytes = bytes.clone(); // Copy input.
    }

    @Override
    public byte[] bytes() {
        return bytes.clone(); // Do not expose the internal array.
    }
}
```

**Note:** auto-generated `record.equals` compares arrays by reference, not automatically via `Arrays.equals` for contents. If you want `Blob` to have byte-content equality semantics, you must design `equals`/`hashCode` for the contents yourself, or use a suitable value type. Array defense and equality semantics are **two separate concerns**.

### 6.3. Do Not Create an "Immutable" Copy While the Source Is Being Mutated Concurrently

`List.copyOf(source)` **is not an atomic snapshot** of an `ArrayList` that another thread is mutating during copying. You must manage ownership, synchronize, or take a snapshot from a source with a consistent contract before passing it into the core.

Using immutable types **reduces the risk of shared-state mutation after construction**, rather than eliminating all synchronization requirements at object-creation boundaries.

## 7. Designing "With"-Style APIs Instead of Setters

A mutable object is often updated like this:

```java
profile.setDisplayName("Linh");
profile.setLocale("vi");
```

If `profile` is used in multiple places, every setter changes the state observed by all parties.

A value type returning a new copy:

```java
import java.util.Locale;
import java.util.Objects;

record Profile(String displayName, Locale locale) {
    Profile {
        Objects.requireNonNull(displayName, "displayName");
        Objects.requireNonNull(locale, "locale");

        if (displayName.isBlank()) {
            throw new IllegalArgumentException("Blank display name");
        }
    }

    Profile withDisplayName(String newName) {
        return new Profile(newName, locale);
    }

    Profile withLocale(Locale newLocale) {
        return new Profile(displayName, newLocale);
    }
}
```

Usage:

```java
Profile before =
        new Profile("Minh", Locale.ENGLISH);

Profile after =
        before.withDisplayName("Linh")
              .withLocale(Locale.forLanguageTag("vi"));

System.out.println(before.displayName()); // Minh
System.out.println(after.displayName());  // Linh
```

`withDisplayName` does not mutate `before`. It constructs a new record with the changed value, while the other fields are preserved semantically.

### 7.1. A "Wither" Does Not Have to Return a New Object When Unchanged

An implementation can check:

```java
Profile withDisplayName(String newName) {
    if (displayName.equals(newName)) {
        return this;
    }
    return new Profile(newName, locale);
}
```

If the object is immutable and its published contract is **by value**, returning `this` when nothing changes is reasonable. You should not require every `with...` call to produce a new object identity.

### 7.2. State-Transition Functions Do Not Have to Live Inside the Record

There are two API styles:

```java
Profile updated = profile.withDisplayName("Linh");
```

or:

```java
Profile updated = renameProfile(profile, "Linh");
```

Both can be pure. Choose a method on the value object when the change is tightly tied to the type's own invariants; choose a standalone domain function when the operation combines multiple objects or external policies.

**Functional programming does not require every transformation to be a static method.** What must be preserved are explicit inputs/outputs and side effects.

## 8. Versions Do Not Have to Form a Linear Chain

From one value `v1`, we can create two branches:

```java
Profile v1 = new Profile("Minh", Locale.ENGLISH);

Profile nameChanged =
        v1.withDisplayName("Linh");

Profile localeChanged =
        v1.withLocale(Locale.FRENCH);
```

`nameChanged` and `localeChanged` both derive from `v1`, without either necessarily "happening first" in business terms.

```mermaid
flowchart TD
    V1["v1: Minh, en"] --> A["Branch A: Linh, en"]
    V1 --> B["Branch B: Minh, fr"]
    A -. "Needs merge policy" .-> C["Linh, fr ?"]
    B -. "Needs merge policy" .-> C
```

This independence helps to:

- Create drafts from the same base version.
- Try out two configuration alternatives.
- Keep snapshots for undo or comparison.
- Run multiple computations reading the same data without a writer changing the underlying data.

However, **merging two branches is not automatically safe**. If both modify the same attribute, the system must have **conflict resolution rules**. Immutable data guarantees the old copy is not mutated; it does not decide which change wins.

## 9. Business Example: Shopping Cart Version Management

We will build a shopping cart with:

- `CartLine`: SKU, unit price in VND, and quantity.
- `Cart`: `revision` number and a map of SKU → `CartLine`.
- Pure operations: `addLine`, `setQuantity`, `removeLine`.
- Pure reader: `totalVnd`.
- Constraint: each SKU appears at most once.
- Invariants: non-blank SKU, non-negative unit price, positive quantity, non-negative revision.
- Prevent callers from mutating the returned map.

Total price:

\[
\operatorname{totalVnd}(cart)=
\sum_{line\in cart.lines} line.unitPriceVnd\times line.quantity
\]

We use `long` and `Exact` arithmetic so silent overflow is rejected. This is an **illustrative integer VND revenue/value model**, not yet including taxes, discounts, inventory checks, or authoritative catalog price verification.

### 9.1. Versioning Contract

| Operation | On Success | On Invalid Input |
| --- | --- | --- |
| `addLine(cart, line)` | Returns new cart, revision incremented by 1 | Rejects duplicate SKU |
| `setQuantity(cart, sku, quantity)` | Returns new cart, revision incremented by 1 if changed | Rejects missing SKU / non-positive quantity |
| `setQuantity` with same quantity | Returns old cart, revision unchanged | Not an actual change |
| `removeLine(cart, sku)` | Returns new cart, revision incremented by 1 | Rejects missing SKU |
| `totalVnd(cart)` | Returns total price by value | Throws arithmetic error if exceeding `long` |

**Revision increments on mutating operations in this example**, which does not mean it has been persisted to a database. `Cart` itself does not store the full history; to revisit old versions, you must **hold references or store snapshots** elsewhere.

## 10. Standalone Java 17 Program: Multi-Version Shopping Cart

Save the complete program below in `ImmutableCartVersionsDemo.java`. The classes/records are nested inside so the example is easy to compile and run.

```java
import java.util.Collections;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

public final class ImmutableCartVersionsDemo {

    private ImmutableCartVersionsDemo() {}

    // 1. An immutable line item under value semantics.
    public record CartLine(
            String sku,
            long unitPriceVnd,
            int quantity
    ) {
        public CartLine {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() ||
                    unitPriceVnd < 0L ||
                    quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid cart line"
                );
            }
        }

        public long amountVnd() {
            return Math.multiplyExact(
                    unitPriceVnd,
                    (long) quantity
            );
        }

        public CartLine withQuantity(int nextQuantity) {
            if (nextQuantity <= 0) {
                throw new IllegalArgumentException(
                        "Quantity must be positive"
                );
            }

            if (quantity == nextQuantity) {
                return this;
            }

            return new CartLine(
                    sku,
                    unitPriceVnd,
                    nextQuantity
            );
        }
    }

    // 2. Cart captures a map snapshot; never exposes the mutable TreeMap.
    public record Cart(
            long revision,
            Map<String, CartLine> lines
    ) {
        public Cart {
            if (revision < 0L) {
                throw new IllegalArgumentException(
                        "Negative revision"
                );
            }

            Objects.requireNonNull(lines, "lines");
            TreeMap<String, CartLine> copy =
                    new TreeMap<>();

            for (var entry : lines.entrySet()) {
                String sku = Objects.requireNonNull(
                        entry.getKey(), "sku key"
                );

                CartLine line = Objects.requireNonNull(
                        entry.getValue(), "cart line"
                );

                if (!sku.equals(line.sku())) {
                    throw new IllegalArgumentException(
                            "Map key differs from line SKU"
                    );
                }

                copy.put(sku, line);
            }

            lines = Collections.unmodifiableMap(copy);
        }

        public static Cart empty() {
            return new Cart(0L, Map.of());
        }

        public long totalVnd() {
            long total = 0L;

            for (CartLine line : lines.values()) {
                total = Math.addExact(
                        total,
                        line.amountVnd()
                );
            }

            return total;
        }
    }

    // 3. Each operation computes a new state from the old state.
    public static Cart addLine(
            Cart current,
            CartLine added
    ) {
        Objects.requireNonNull(current, "current");
        Objects.requireNonNull(added, "added");

        Map<String, CartLine> copy =
                new TreeMap<>(current.lines());

        CartLine existing =
                copy.putIfAbsent(added.sku(), added);

        if (existing != null) {
            throw new IllegalArgumentException(
                    "SKU already exists: " + added.sku()
            );
        }

        return new Cart(
                Math.addExact(current.revision(), 1L),
                copy
        );
    }

    public static Cart setQuantity(
            Cart current,
            String sku,
            int newQuantity
    ) {
        Objects.requireNonNull(current, "current");
        Objects.requireNonNull(sku, "sku");

        if (newQuantity <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be positive"
            );
        }

        CartLine existing = current.lines().get(sku);

        if (existing == null) {
            throw new IllegalArgumentException(
                    "Unknown SKU: " + sku
            );
        }

        if (existing.quantity() == newQuantity) {
            // No change: preserve both value and revision.
            return current;
        }

        Map<String, CartLine> copy =
                new TreeMap<>(current.lines());

        copy.put(sku, existing.withQuantity(newQuantity));

        return new Cart(
                Math.addExact(current.revision(), 1L),
                copy
        );
    }

    public static Cart removeLine(
            Cart current,
            String sku
    ) {
        Objects.requireNonNull(current, "current");
        Objects.requireNonNull(sku, "sku");

        if (!current.lines().containsKey(sku)) {
            throw new IllegalArgumentException(
                    "Unknown SKU: " + sku
            );
        }

        Map<String, CartLine> copy =
                new TreeMap<>(current.lines());

        copy.remove(sku);

        return new Cart(
                Math.addExact(current.revision(), 1L),
                copy
        );
    }

    // 4. Application shell demonstrating multiple versions.
    public static void main(String[] args) {
        Cart v0 = Cart.empty();

        Cart v1 = addLine(
                v0,
                new CartLine("BOOK", 100_000L, 2)
        );

        Cart v2 = addLine(
                v1,
                new CartLine("PEN", 40_000L, 1)
        );

        Cart v3 = setQuantity(v2, "BOOK", 3);
        Cart v4 = removeLine(v3, "PEN");

        System.out.println(v0.totalVnd()); // 0
        System.out.println(v1.totalVnd()); // 200000
        System.out.println(v2.totalVnd()); // 240000
        System.out.println(v3.totalVnd()); // 340000
        System.out.println(v4.totalVnd()); // 300000

        System.out.println(v1.lines().get("BOOK").quantity());
        // 2 -- v1 is not changed by v3.

        System.out.println(v2.lines().get("BOOK").quantity());
        // 2 -- v2 is not changed by v3.

        System.out.println(v3.lines().get("BOOK").quantity());
        // 3 -- the new version has the new quantity.

        System.out.println(v2.revision()); // 2
        System.out.println(v3.revision()); // 3

        System.out.println(
                setQuantity(v3, "BOOK", 3) == v3
        ); // true: intentional no-op reuses the old value.
    }
}
```

### 10.1. Data Trajectory After Each Update

| Version | Contents | Revision | Total VND |
| --- | --- | ---: | ---: |
| `v0` | Empty | 0 | 0 |
| `v1` | BOOK × 2 | 1 | 200,000 |
| `v2` | BOOK × 2, PEN × 1 | 2 | 240,000 |
| `v3` | BOOK × 3, PEN × 1 | 3 | 340,000 |
| `v4` | BOOK × 3 | 4 | 300,000 |

The result of `v1` does not change after creating `v2`, `v3`, or `v4`. This is **a property that must be verified by tests**, not merely inferred because record fields are `final`.

### 10.2. `Cart` Invariants Are Protected in the Constructor

The `Cart` constructor does not simply accept the map and keep the same reference. It:

1. Rejects a negative revision.
2. Rejects `null` maps, keys, or cart lines.
3. Checks that each map key matches `line.sku()`.
4. Copies the entries into a private `TreeMap`.
5. Publishes `Collections.unmodifiableMap(copy)`.

Because `CartLine` contains only a `String` and primitives, each line can be shared across versions without risk of callers mutating fields inside that line. If `CartLine` later contains arrays, lists, or mutable objects, this contract **must be revisited**.

### 10.3. Why Do the Update Functions Perform No I/O?

`addLine`, `setQuantity`, and `removeLine`:

- Only read the modeled `current` state.
- Only create/update temporary structures inside the call.
- Return a new `Cart` or preserve the old `Cart` for a no-op.
- Do not mutate objects held by the caller.
- Do not call databases, files, loggers, or clocks.

Under value semantics, these functions are **pure state transitions**. They can still throw deterministic errors according to the input domain, such as duplicate SKUs or `long` revision overflow, and still incur CPU/heap cost. Purity is not a promise of "never fails or never allocates".

## 11. History Is Not Created Automatically

When executing:

```java
Cart newer = setQuantity(older, "BOOK", 3);
```

`older` still exists **if someone still holds a reference to it**. However, the method does not automatically record an "event" nor persist every version to disk.

To keep in-memory history:

```java
List<Cart> history = List.of(v0, v1, v2, v3, v4);
```

Each element is a retained snapshot. To undo by selecting `v2` again:

```java
Cart selected = history.get(2);
```

This is **selecting a previously saved state**, not automatically updating the database or creating a sixth version. If a durable audit history is needed, we must define storage persistence, transactions, and access-control policies.

### 11.1. Undo and Redo Require Defined Semantics

There are at least three meanings of "undo":

1. **Reselect an old snapshot** for display/calculation.
2. **Create a new revision** with the same contents as an old revision, recorded as a business change.
3. **Apply an inverse command** such as decreasing quantity, which can fail if the current state has changed.

The three approaches are not identical. For example, a sales system that has already booked an order and sent an email cannot "undo" external side effects simply by reassigning a `Cart` variable.

### 11.2. Snapshots Differ from Event Sourcing

**Snapshot versioning** stores state at specific points. **Event sourcing** stores meaningful events and computes state from the event sequence according to policy.

```text
Snapshots:
    Cart v0 → Cart v1 → Cart v2 → Cart v3

Events:
    AddedLine(BOOK, 2)
    AddedLine(PEN, 1)
    QuantityChanged(BOOK, 3)

Replay:
    fold(initialCart, events) → currentCart
```

An event-sourced system may store snapshots to speed up replay, yet **having many immutable objects does not turn a system into event sourcing**. Event sourcing also requires event schemas, ordering, idempotency, version migration, and side-effect policies during replay.

## 12. Structural Sharing: Reusing Unchanged Parts

If `v2` has two line items and `v3` only changes BOOK's quantity, **the PEN line does not need to be recreated**. Because `CartLine` is immutable, both maps can reference the same PEN object without risk of value mutation.

```text
Cart v2                            Cart v3
  ├── Map v2                        ├── Map v3
  │    ├── BOOK → CartLine(2)      │    ├── BOOK → CartLine(3)
  │    └── PEN  ───────────────┐    │    └── PEN  ──────────────┐
  └── revision=2               │    └── revision=3             │
                                └────► CartLine("PEN", 1) ◄────┘
```

The two maps in the example are **copied separately**, yet they **share immutable child objects**. This is element-level value sharing, unlike a persistent tree/trie structure that also shares **internal node branches**.

### 12.1. What Is a Persistent Data Structure?

A *persistent* data structure supports updating to a new version while the old version remains usable. Implementations typically **share internal structure** instead of copying every node on each update.

An immutable search tree, for instance, can recreate only the nodes along the path from the root to the changed location and keep the remaining branches intact:

```mermaid
flowchart LR
    A["Root v1"] --> B["Immutable left branch"]
    A --> C["Old right branch"]
    D["Root v2"] --> B
    D --> E["New right branch"]
```

With a suitably designed balanced tree, the path to copy can have length `O(log n)`. However, **do not overgeneralize that "persistent collections always update in O(log n)"**: vectors, tries, HAMTs, linked lists, and trees have different time/space contracts.

### 12.2. "Persistent" Does Not Mean Stored on Disk

In *persistent data structures*, "persistent" refers to **the ability to preserve old versions after updates**, not that data has been persisted to a database.

A persistent vector can live entirely in RAM. If the process stops without saving, the data is still lost.

### 12.3. Trade-Offs of the Java 17 Demo

The demo uses:

```java
new TreeMap<>(current.lines())
```

and the `Cart` constructor copies again to protect ownership. With `n` line items, one update allocates a map copy of size `O(n)`, and building the map via key insertion can take up to `O(n log n)` in the general case, in addition to constructor overhead.

This is a choice that **prioritizes clarity, ease of learning, and invariant protection**. If there are hundreds of thousands of lines and thousands of versions, you should measure and consider specialized persistent collections or another data model.

Do not describe this demo as a node-sharing optimized persistent `TreeMap`: it is **map-level copy-on-write**, without internal branch sharing.

## 13. Memory Cost When Retaining Many Versions

Suppose a cart has `n` lines and the application retains `k` versions across updates.

- With **full-map copying** each time, the maps can require `O(k·n)` references/entries in the simple case, not counting new line objects.
- If only the **latest version** is retained, many old maps can be garbage collected once unreferenced.
- With persistent structures using structural sharing, total newly allocated nodes can be substantially lower for small updates, depending on the structure and workload.
- Immutable copies clarify **who owns the data**, but they do not make retaining history free.

### 13.1. When Is Copy-on-Write Appropriate?

Usually worth considering when:

- Reads vastly outnumber writes.
- Collection size is moderate.
- Stable snapshots are needed for parallel processing, undo, or previews.
- You want to reduce locking overhead when many readers read the same value.

Not appropriate if:

- Collections are very large and undergo many updates per second.
- Thousands of individual elements must be changed per request.
- Elements contain internal mutable objects making structural snapshots insufficient.
- History retention is unbounded.

### 13.2. Batch Updates Instead of Copying Every Single Time

If one command updates 1,000 SKUs, you do not have to call `setQuantity` 1,000 times and copy the map 1,000 times.

You can design:

```java
static Cart applyBatch(
        Cart current,
        List<QuantityChange> changes
) {
    // 1. Validate all inputs.
    // 2. Copy the map once.
    // 3. Apply changes to the local copy.
    // 4. Return one new Cart if the entire batch is valid.
}
```

This is a sketch because `QuantityChange` is an application-defined type. You must also decide: duplicate SKUs in a batch, command ordering, mid-batch failures, and whether `revision` increments **once for the whole batch** or per command. The main point is **creating a new snapshot at business transaction boundaries**, not mechanically copying after every assignment.

## 14. Immutability and Local Reasoning

With a pure operation:

```java
Cart newer = setQuantity(older, "BOOK", 3);
```

we can reason:

1. `older.lines()` still represents the same lines as before the call.
2. `newer.lines()` has quantity 3 for BOOK, if the call succeeds.
3. Unaffected SKUs keep the same **values**.
4. Revision increments by one, except for the no-op case under the demo policy.
5. `totalVnd(older)` still yields the same result when re-run on `older`.
6. No database, audit, or UI updates happen merely because the computation was called.

This is close to **referential transparency**: within the value-observation model and for valid inputs, a state-creating call can be reasoned about from its arguments. Allocating new objects does not by itself break purity under value semantics.

A function returning a new object can still be **impure** if it reads `System.currentTimeMillis()` or writes logs internally. Immutability of the result is a **supporting condition**, not the sole proof of purity.

### 14.1. The "Unchanged Source" Law

We can state a test property:

\[
\operatorname{snapshot}(old)\ \text{before update}
=
\operatorname{snapshot}(old)\ \text{after update}
\]

This is stronger than merely checking that `newer` has the modified field. An implementation could **both mutate `old` and return `new`**, passing tests on `new` while breaking the entire versioning contract.

## 15. Pure Functions Do Not Decide Who Holds the Latest State

Suppose an application service has a reference variable for the "current cart":

```java
Cart current = Cart.empty();

Cart next = addLine(
        current,
        new CartLine("BOOK", 100_000L, 2)
);

current = next;
```

`addLine` is pure; **assigning `current`** is the step that updates **state ownership in the shell**. There is nothing contradictory to functional style here: an application needs a place that decides which version is published.

In a UI, this may be a state container; on a server, an aggregate or transaction; in a batch job, a coordinating local variable.

### 15.1. An Old Version Can Still Be Valid When No Longer "Current"

If `old` is a snapshot for a report, moving `current` to `new` does not make `old` wrong. It is simply **the state at a different point in time**.

Do not treat every object with a smaller revision as an "expired object that must not be read". Permissions to read old snapshots, retention duration, and accounting validity depend on business requirements.

## 16. Concurrent Updates: Immutability Does Not Prevent Lost Updates

Consider this scenario:

```text
Current: cart v5

Thread A reads v5 → adds BOOK → cart v6A
Thread B reads v5 → adds PEN  → cart v6B

Thread A writes current = v6A
Thread B writes current = v6B

Final result: Thread A's change can be lost
```

**Each cart remains immutable**, yet publishing the new version is uncoordinated. This is a **lost update**: both computations are individually correct, yet one update is overwritten because both started from the same old version.

Immutability ensures **readers never observe half-mutated objects**, but it does not guarantee every writer's changes are preserved.

### 16.1. `AtomicReference` and Pure Updaters

To manage a single current cart within one process, `AtomicReference<Cart>` can serve as the ownership point:

```java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<Cart> current =
        new AtomicReference<>(Cart.empty());

current.updateAndGet(cart ->
        addLine(
                cart,
                new CartLine("BOOK", 100_000L, 2)
        )
);
```

This snippet uses `Cart` and `addLine` from `ImmutableCartVersionsDemo`; when placed in a separate class, use qualified type names or appropriate imports.

`updateAndGet` may **re-invoke the updater when compare-and-set fails** due to thread contention. Therefore, the updater should:

- Depend only on the `cart` value passed in.
- Not send emails, write to a DB, increment business metrics, or emit required logs inside the lambda.
- Return a new value without mutating shared objects.
- Have a clear policy if an update encounters a changed state, such as an SKU that already exists.

### 16.2. Why Must We Not Perform I/O Inside the Updater?

Anti-pattern:

```java
current.updateAndGet(cart -> {
    paymentGateway.charge(orderId);
    return addLine(cart, requestedLine);
});
```

This is a sketch with application-defined `paymentGateway`, `orderId`, and `requestedLine`. If the updater is retried on CAS contention, **the charge could run multiple times** for a single logical update. Moreover, a successful in-memory state update does not mean the network call committed in the same transaction.

The solution requires **separating the state-transition plan from side effects**, then executing side effects with idempotency keys, transactions/outbox patterns, or an appropriate workflow. Payment processing cannot be solved with an `AtomicReference` alone.

### 16.3. `AtomicReference` Synchronizes Only in One Specific Scope

`AtomicReference` can manage a value within **a single JVM**, but it:

- Does not synchronize state across multiple server instances.
- Does not guarantee consistency with a database or message broker.
- Does not resolve business conflicts on updating the same SKU.
- Does not enforce invariants requiring multi-record database transactions.

For databases, we typically need **optimistic locking via version checking at write time**, or an appropriate transaction mechanism.

## 17. A Revision in a Record Differs from Optimistic Locking

`Cart.revision` in the demo is only **computed metadata**: every state-changing operation increments it by one.

To use it for **optimistic concurrency control**, a trusted write point must check the current stored version:

```text
Client reads cart revision = 5
Client computes newCart from revision 5
UPDATE carts
    SET payload = ..., revision = 6
    WHERE cart_id = ... AND revision = 5

If rows updated = 0:
    another writer already changed the record
    → report conflict or recompute per policy
```

This is **pseudocode**, not copy-paste production SQL. Exact syntax, transactions, and affected-row checks depend on the DBMS and ORM.

If you omit `revision = 5` and unconditionally overwrite the payload, two writers can still overwrite each other even though `Cart` in Java is immutable.

### 17.1. Do Not Mistake "`revision = 6`" for Proof of History

If two independent requests starting from revision 5 both produce revision 6, **both new copies carry the number 6**. Only the mechanism deciding which update commits determines the true current version. A counter inside an immutable object **does not guarantee global uniqueness**.

### 17.2. Refactoring to Immutable Does Not Remove Boundary Races

Immutable versions can make computation safer to share, yet **read current → compute next → write current** is a protocol that requires synchronization when multiple writers exist.

That is why we always separate two questions:

1. **Can the state itself be mutated after creation?**
2. **Who has the authority to select and publish the latest state?**

## 18. Comparison with In-Place Mutation in OOP

Object-oriented programming can use a mutable object that encapsulates logic:

```java
final class MutableCart {
    private final Map<String, Integer> quantities =
            new java.util.HashMap<>();

    void setQuantity(String sku, int quantity) {
        quantities.put(sku, quantity);
    }

    int quantityOf(String sku) {
        return quantities.getOrDefault(sku, 0);
    }
}
```

Such an object **is not inherently bad design**. If:

- There is a single owner.
- Updates are frequent on a large structure.
- Transactions/locks are well managed.
- Multiple snapshots do not need to be retained.

then a mutable model can be convenient and efficient.

However, when you need **undo, auditing, multiple concurrent readers, reproducibility, or calculations across independent snapshots**, immutable value updates typically reduce reasoning overhead.

### 18.1. Evaluate by Requirements, Not Dogma

| Criterion | Mutable In-Place | Immutable Versioning |
| --- | --- | --- |
| Updating a large collection | Usually less copying | Incurs cost of creating new values/structures |
| Keeping pre-change state | Needs separate copy/log | Can keep reference to old snapshot |
| Aliasing / concurrent reads | Needs strict sync/ownership management | Easy to share data after construction |
| Testing state transitions | May require object setup/reset | Usually simple input → expected output |
| Undo/redo | Needs inverse commands or snapshots | Reselect old snapshot or create new revision |
| External errors/transactions | Still must be designed | Still must be designed |
| Memory with many versions | Depends on history mechanism | Can grow sharply under full copying |

Choose based on **size, write frequency, number of readers, history requirements, and operational complexity**. Do not force every piece of data into persistent collections when the workload does not need it.

## 19. Nested Updates Example: Do Not Mutate Child Objects

A common bug:

```java
record Order(List<MutableLine> lines) {}

Order updated = new Order(
        List.copyOf(old.lines())
);

updated.lines().get(0).setQuantity(3);
```

This is a **sketch using `MutableLine`**, illustrating the trap: the new list contains **the same mutable references**. Changing the quantity through `updated` makes `old` observe the change in that same child object.

The right way to reason:

```text
Update path:
    Order
      └── List<Line>
            └── Line.quantity

Create new values along the changed path:
    new Line(quantity=3)
    new List with the new Line at that position
    new Order containing the new List

Other unchanged Lines:
    can be shared if they are immutable
```

In `ImmutableCartVersionsDemo`, `setQuantity` does this properly: creating a new `CartLine` for BOOK, a new map, and a new `Cart`.

### 19.1. Deep Immutability Does Not Mean Unconditional Full Copying

If unchanged nodes are immutable, sharing them is both safe and more economical. Deep-copying a huge graph every time can be unnecessary overhead.

The essential condition is that **no reference path allows outsiders to mutate shared elements** under the value contract.

## 20. Command-Driven Updates and Representing Errors as Data

As the number of change types grows, we can represent commands explicitly:

```java
sealed interface CartCommand
        permits AddLine, SetQuantity, RemoveLine {}

record AddLine(String sku, long priceVnd, int quantity)
        implements CartCommand {}

record SetQuantity(String sku, int quantity)
        implements CartCommand {}

record RemoveLine(String sku)
        implements CartCommand {}
```

This is a sketch illustrating how to represent **intent to change** as data. Command records should validate invariants in their constructors before production use.

A function:

```text
apply(currentCart, command) → updatedCart
```

can be tested across many commands and reused from HTTP, CLI, or batch jobs.

If common business failures occur—such as missing or duplicate SKUs—we can switch to:

```text
apply(currentCart, command)
    → Success(updatedCart)
    → Failure(UnknownSku | DuplicateSku | InvalidQuantity)
```

This is the intuition behind `Result/Either`. **JDK 17 has no standard generic `Result`**; if needed, use a domain sealed interface or a library with a clear contract. Do not catch every `Exception` and return `Optional.empty()`, as that loses the cause.

### 20.1. State Is Data, Effects Are the Boundary

A well-structured use case typically has two phases:

```text
(1) pure:
    currentCart + command → decision / candidateCart

(2) effect boundary:
    check conflict → persist state → emit event / return response
```

This model prepares for learning **State** in functional programming and composing state transitions, without requiring a custom Monad framework just to update a cart quantity.

## 21. Testing: Protecting Both Old and New Values

The two most important test groups:

1. **New result is correct**: lines are added/removed/updated, totals and revision are accurate.
2. **Old result stays intact**: input objects and prior snapshots do not change after the operation.

Many tests check only group 1, missing an implementation that both mutates `current` and returns a new object.

### 21.1. JUnit 5: Verifying the Whole Version Chain

Place `ImmutableCartVersionsDemo.java` in main sources and the following file in test sources with JUnit Jupiter:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import org.junit.jupiter.api.Test;

class ImmutableCartVersionsDemoTest {

    private static ImmutableCartVersionsDemo.CartLine line(
            String sku,
            long price,
            int quantity
    ) {
        return new ImmutableCartVersionsDemo.CartLine(
                sku, price, quantity
        );
    }

    @Test
    void oldVersionsKeepTheirOriginalValues() {
        var v0 = ImmutableCartVersionsDemo.Cart.empty();

        var v1 = ImmutableCartVersionsDemo.addLine(
                v0, line("BOOK", 100_000L, 2)
        );

        var v2 = ImmutableCartVersionsDemo.addLine(
                v1, line("PEN", 40_000L, 1)
        );

        var v3 = ImmutableCartVersionsDemo.setQuantity(
                v2, "BOOK", 3
        );

        var v4 = ImmutableCartVersionsDemo.removeLine(
                v3, "PEN"
        );

        assertEquals(0L, v0.totalVnd());
        assertEquals(200_000L, v1.totalVnd());
        assertEquals(240_000L, v2.totalVnd());
        assertEquals(340_000L, v3.totalVnd());
        assertEquals(300_000L, v4.totalVnd());

        assertEquals(2, v1.lines().get("BOOK").quantity());
        assertEquals(2, v2.lines().get("BOOK").quantity());
        assertEquals(3, v3.lines().get("BOOK").quantity());

        assertEquals(0L, v0.revision());
        assertEquals(1L, v1.revision());
        assertEquals(2L, v2.revision());
        assertEquals(3L, v3.revision());
        assertEquals(4L, v4.revision());
    }

    @Test
    void cartCopiesCallerMapAndBlocksMutation() {
        var mutable = new java.util.TreeMap<
                String, ImmutableCartVersionsDemo.CartLine>();

        mutable.put(
                "BOOK", line("BOOK", 100_000L, 2)
        );

        var cart = new ImmutableCartVersionsDemo.Cart(
                0L, mutable
        );

        mutable.put(
                "PEN", line("PEN", 40_000L, 1)
        );

        assertEquals(1, cart.lines().size());

        assertThrows(
                UnsupportedOperationException.class,
                () -> cart.lines().put(
                        "BAG", line("BAG", 10_000L, 1)
                )
        );
    }

    @Test
    void setSameQuantityIsNoOp() {
        var v1 = ImmutableCartVersionsDemo.addLine(
                ImmutableCartVersionsDemo.Cart.empty(),
                line("BOOK", 100_000L, 2)
        );

        var same = ImmutableCartVersionsDemo.setQuantity(
                v1, "BOOK", 2
        );

        assertSame(v1, same);
        assertEquals(1L, same.revision());
    }

    @Test
    void otherBranchDoesNotChangeOriginalVersion() {
        var v1 = ImmutableCartVersionsDemo.addLine(
                ImmutableCartVersionsDemo.Cart.empty(),
                line("BOOK", 100_000L, 2)
        );

        var branchA = ImmutableCartVersionsDemo.setQuantity(
                v1, "BOOK", 3
        );

        var branchB = ImmutableCartVersionsDemo.addLine(
                v1, line("PEN", 40_000L, 1)
        );

        assertEquals(200_000L, v1.totalVnd());
        assertEquals(300_000L, branchA.totalVnd());
        assertEquals(240_000L, branchB.totalVnd());
        assertEquals(1L, v1.revision());
        assertEquals(2L, branchA.revision());
        assertEquals(2L, branchB.revision());
    }

    @Test
    void invalidCommandsDoNotModifyInput() {
        var v1 = ImmutableCartVersionsDemo.addLine(
                ImmutableCartVersionsDemo.Cart.empty(),
                line("BOOK", 100_000L, 2)
        );

        var expected = new ImmutableCartVersionsDemo.Cart(
                1L, Map.of("BOOK", line("BOOK", 100_000L, 2))
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> ImmutableCartVersionsDemo.addLine(
                        v1, line("BOOK", 80_000L, 1)
                )
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> ImmutableCartVersionsDemo.setQuantity(
                        v1, "MISSING", 3
                )
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> ImmutableCartVersionsDemo.removeLine(
                        v1, "MISSING"
                )
        );

        assertEquals(expected, v1);
    }

    @Test
    void arithmeticOverflowIsExplicit() {
        var cart = ImmutableCartVersionsDemo.addLine(
                ImmutableCartVersionsDemo.Cart.empty(),
                line("EXPENSIVE", Long.MAX_VALUE, 2)
        );

        assertThrows(
                ArithmeticException.class,
                cart::totalVnd
        );
    }
}
```

### 21.2. What Does the `branchA`/`branchB` Test Highlight?

From the same `v1`, two results can **both carry revision 2** because each branch increments once. Those two results are not automatically considered "the same second version" in a database. That is why a revision number inside a value object is not a unique ID of a global history.

### 21.3. Defensive Constructor Tests Have Their Own Value

If you forget to copy the map in `Cart`, the `cartCopiesCallerMapAndBlocksMutation` test will reveal that mutating the source map changes the line count of the "snapshot".

Do not test only that `cart.lines().put` is forbidden. A `Collections.unmodifiableMap(mutable)` would also forbid `put` through the wrapper while **still changing when the caller mutates `mutable`**. Both directions of aliasing must be tested.

## 22. Property Testing Across Many Inputs

Alongside example tests, we can state several laws:

### 22.1. Cart Total When Adding a Line with an Absent SKU

For `line.amountVnd() >= 0` and without overflow:

\[
total(addLine(cart,line)) =
total(cart)+line.amountVnd()
\]

Important preconditions:

- `line.sku()` does not already exist in the cart.
- All prices/quantities are valid.
- The resulting total stays within `long` range.
- Addition succeeds and there are no cart-level taxes or other fees.

If an application has a **free-shipping threshold** or **bundle discount**, the formula above may hold for **subtotal** but not for **total payable**.

### 22.2. Removing a Newly Added Line

When `sku` was originally absent:

```text
removeLine(addLine(cart, line), line.sku())
    has the same line contents as cart
```

However, they are **not equal under `Cart.equals`** in the demo if `revision` is included, because two successful mutating operations increment the revision twice.

This is an important distinction between:

- **Equality of business contents**: `cart.lines().equals(restored.lines())`.
- **Equality including version metadata**: `cart.equals(restored)`.

Do not write a broken property test simply by overlooking revision.

### 22.3. Updating to the Same Quantity Leaves State Unchanged

```text
setQuantity(cart, sku, currentQuantity) == cart
```

This holds under **the demo's no-op policy**. Another system might decide every change request is recorded as a new revision, even when the data does not change. In that case, adjust the contract and tests accordingly.

### 22.4. Invariance of Unaffected SKUs

If only BOOK's quantity changes:

```text
for every sku != "BOOK":
    new.lines[sku] == old.lines[sku] by value
```

This is a useful relation for catching bugs that accidentally alter unit prices or drop other lines during an update.

## 23. Versioning in UIs, APIs, and Batch Jobs

### 23.1. User Interfaces

A UI might keep:

```text
initialCart
editedCart
savedCart
```

`editedCart` is the version computed from user interactions; `initialCart` can be used to detect unsaved changes. Immutability makes diffing and rendering previews easier to reason about.

Still, the UI needs a **state holder** to update `editedCart` and trigger rendering. No interactive application avoids managing current state.

### 23.2. HTTP APIs

An API can return `CartDto(revision, lines)` so the client sends the version back on update. The server must **verify conflicts at the data store**, not blindly trust the client's revision. Optimistic lock rules must also handle authorization, validation, and retries.

### 23.3. Batch Processing

A batch job can read a data snapshot, run a sequence of pure transformations, and persist results only after finishing computation. This helps **offline testing** by replaying saved inputs and comparing outputs.

However, if the batch has side effects such as sending emails or recording transactions, safe replay requires transactions/idempotency or tracking processed events. **Value-safe replay of pure functions does not imply effect-safe replay of an entire workflow**.

## 24. When Should You Not Create a New Version on Every Operation?

There are contexts to weigh carefully:

- **I/O buffers:** reading millions of bytes can use an exclusively owned mutable buffer and convert to a final value when complete.
- **Large numerical computations:** algorithms may use temporary mutable arrays for performance, provided no side effects leak.
- **High-write real-time structures:** copying an entire collection on every item can increase latency and GC overhead.
- **Interacting with an ORM:** transaction-scoped mutable entities must follow ORM contracts; convert to immutable DTOs at the domain boundary.
- **Internal caches:** memoizing pure results may hold hidden mutable state, requiring bounds on size, eviction, and thread safety.
- **Large inputs:** a full snapshot may exceed heap budgets; use pagination, immutable chunks, or clearly owned streaming.

**Local mutable operations do not violate functional programming** if they are unobservable externally and published results have value semantics. Conversely, an immutable wrapper over a mutable source can still cause bugs if aliases are left unprotected.

### 24.1. Design Selection Guidelines

| Need | Approach Worth Considering |
| --- | --- |
| Many readers, few writers | Immutable snapshot or copy-on-write |
| Need undo/preview/diff | Keep versions by value or store history |
| Large state, continuous small updates | Persistent collection with structural sharing |
| Many changes in one batch | Local mutable builder, freeze once |
| Multi-writer updates in one JVM | Immutable state + atomic publication/CAS |
| Multi-writer updates across multiple servers | Optimistic lock/transaction in storage |
| Mutable nested data | Design value objects and defensive copying |
| Single owner, no history needed | Controlled mutable model may fit well |

No single structure wins in every situation. Choose according to **correctness goals, ease of reasoning, throughput, memory, and state-ownership boundaries**.

## 25. Common Misconceptions

**"Adding a `version` field means the data is immutable."** False. A mutable map can still be modified under the same version.

**"Java records are deeply immutable."** False. A record containing arrays, collections, or mutable objects still needs defense.

**"`final` makes a collection unmodifiable."** False. `final` only prevents reassigning the reference.

**"`Collections.unmodifiableList(source)` creates a snapshot."** False if the mutable source continues to be modified. It is usually a read-only view.

**"`List.copyOf` deep-copies every element."** False. It only protects the container level and rejects null elements.

**"`Map.copyOf` always preserves insertion order."** No such guarantee exists. Choose a structure with an appropriate ordering contract.

**"Every new version must have a new object identity."** No. For no-ops, returning the old instance can preserve exact semantics.

**"Using immutable data alone prevents lost updates."** False. Multiple writers can still compute from the same old state and overwrite each other when publishing.

**"A revision inside a record automatically creates optimistic locking."** False. The revision must be checked at a trusted write point.

**"Two branches having the same revision means the data is corrupted."** Not necessarily. Two values can derive from the same base; the storage layer determines the official current history.

**"Immutable means deep-copying all data after every update."** False. Unchanged immutable elements can be shared; persistent data structures also share internal nodes.

**"Persistent data structures are always saved to a database."** False. "Persistent" here refers to keeping old versions of the structure.

**"Copy-on-write is always faster than setters."** False. It incurs allocation and copying costs, especially on large, write-heavy collections.

**"Storing every version uses no extra RAM thanks to GC."** False. While references remain in history, versions can still stay alive on the heap.

**"Undo via snapshot automatically reverses emails and payments."** False. External side effects need dedicated compensating workflows or transactions.

**"An updater in `AtomicReference.updateAndGet` runs strictly once."** Not guaranteed; CAS retries can invoke the function again.

**"It is fine to call the payment gateway inside `updateAndGet` to keep code concise."** Dangerous because the function can be re-invoked and trigger duplicate transactions.

**"Creating a new copy is enough for a function to be pure."** Not if it still reads a clock, uses hidden randomness, or writes to logs/DB.

**"Immutable state guarantees every calculation is right."** No. Business logic can still violate rules or overflow integers.

## 26. Practice Exercises

### Exercise 1 — Observing Aliasing

Create a `HashMap<String,Integer>`, assign two variables to the same reference, mutate through the first variable, and inspect the result through the second. Then use copy-on-write to produce two maps with different values without modifying the original map.

### Exercise 2 — Read-Only View vs. Snapshot

Create an `ArrayList<String>` containing BOOK. Use `Collections.unmodifiableList` and `List.copyOf`. Add PEN to the source list. How do the two variables differ? Why is checking for `UnsupportedOperationException` insufficient to prove a snapshot?

### Exercise 3 — The Shallow Immutability Trap

Create `record Team(List<MutableMember> members)`. Even when the constructor uses `List.copyOf`, can external code change a `MutableMember`'s name? Convert `MutableMember` into an immutable value type and design a method to update one member.

### Exercise 4 — Arrays Inside Records

Write `record Document(byte[] bytes)` with cloning in both constructor and accessor. Why should the raw array not be returned directly from the accessor? Does auto-generated `record.equals` compare arrays by content? Propose a design with proper equality semantics.

### Exercise 5 — Writing Withers

Extend `Profile` with `withLocale` and `withDisplayName`. Chain both calls. Verify that `before` keeps its old fields and the new values are correct. When a value is unchanged, under what conditions is it safe to return `this`?

### Exercise 6 — Multi-Version Shopping Cart

Run `ImmutableCartVersionsDemo` and record the totals from `v0` through `v4`. Add a `replaceUnitPrice` operation enforcing a non-negative price invariant. Verify that the price in `v2` remains unchanged when creating a version with a new price.

### Exercise 7 — Testing That Inputs Are Not Mutated

Create a mutable `TreeMap` and build a `Cart` from it. Mutate the source map after construction; does `cart.lines()` change? Write a JUnit test guarding against both caller source mutation and attempted mutation through the accessor.

### Exercise 8 — Revision and No-Ops

In the demo, `setQuantity(cart,sku,currentQuantity)` returns the same instance and keeps the revision unchanged. If a business requirement states "every change request is recorded as an event", how would you revise the revision policy? How do the two policies affect undo and auditing?

### Exercise 9 — Property-Based Subtotal Test

For a `CartLine` with no duplicate SKU, valid price/quantity, and no overflow, verify:

```text
total(addLine(cart, line)) ==
    total(cart) + line.amountVnd()
```

Generate multiple inputs using a fixed seed, and log any counterexample if found. Why is the anti-overflow precondition needed?

### Exercise 10 — The Law for Removing a Just-Added Line

Let `next = removeLine(addLine(cart, line), line.sku())`. Compare `next.lines()` with `cart.lines()`; is `next.equals(cart)` always true? Explain the role of `revision`.

### Exercise 11 — Parallel Branches from the Same Root

From `v1`, create branch A raising BOOK to 3 and branch B adding PEN. Why do both branches have revision 2? Propose a merge or conflict-detection policy if a UI needs to combine both.

### Exercise 12 — Lost Updates on the Server

Two concurrent requests both read revision 5, compute revision 6, and save. Why does immutability not stop updates from being lost? Write database-update pseudocode that writes only if the revision has not changed, and specify how to handle zero updated rows.

### Exercise 13 — `AtomicReference` Updater

Use `AtomicReference<Cart>` to publish current state. Write a pure updater that adds a line item. Why should you not increment a business counter or send a notification **inside** the lambda passed to `updateAndGet`? Outline an approach for sending notifications after a successful update with proper idempotency.

### Exercise 14 — Memory Footprint of History

Suppose each map has 100,000 SKUs and the application keeps 10,000 versions created via full-map copying. Analyze heap and GC risks. How could a persistent tree/trie or a bounded history policy change the cost profile?

### Exercise 15 — Batch Updates

A command changes the quantity of 500 SKUs. Compare calling `setQuantity` 500 times versus an `applyBatch` function that copies the map once. Explain how to define revision increments, missing SKUs, duplicate SKUs in a batch, and an all-or-nothing policy.

### Exercise 16 — Combining Streams with Immutable Versions

From `cart.lines().values().stream()`, build a subtotal report by SKU. Which callbacks can stay pure? Why should you avoid `peek` or `map` mutating `cart` during traversal? When using `Collectors.toMap`, how should duplicate keys and the resulting map contract be handled?

### Exercise 17 — Snapshots and Event Sourcing

A system persists the shopping cart state on every update. Is that system already event-sourced? Contrast `Cart` snapshots with `LineAdded`/`QuantityChanged` events and replay. State one risk when replaying events that carry side effects.

### Exercise 18 — Measured Refactoring

Choose an aggregate with a mutable `Map` in a sample application. Propose refactoring to immutable updates, then plan measurements for latency, allocation, GC pressure, reader/writer counts, and data size. When would you keep ownership-managed mutable state instead of copy-on-write?

### Self-Check Question

**If a method returns `new Cart(...)` and increments `revision`, yet still retains a reference to a mutable `Map` owned by the caller, can we conclude the old version is immutable?**

**No.** Allocating a new object and incrementing a revision do not isolate a map that can be mutated via an alias. To guarantee old state never changes under the contract, you must perform **defensive copying** at the boundary, use immutable elements or equivalent ownership control, and test that no access path allows callers to mutate published data.

## 27. Summary

**Creating new data versions instead of mutating old data** brings state changes into the value model:

1. **Update functions take an old state and return a new state**, leaving values used elsewhere untouched. This makes reasoning, testing, previews, and undo explicit.
2. **Immutability must be enforced across references and nested components.** `record` and `final` help, but do not replace defensive copying, choosing immutable elements, and ownership management. A read-only view is not a snapshot.
3. **Weigh costs and concurrency.** Map-level copy-on-write can use significant memory when keeping many versions; persistent data structures leverage structural sharing. Immutable snapshots reduce the risk of readers observing half-mutated state, yet **do not prevent lost updates or replace database concurrency control**.

Keep **computing the next version** in the pure core, and place **publishing, persisting, synchronizing, and executing side effects** at boundaries with clear responsibilities. That is how immutable data serves as a practical design tool in functional programming, rather than merely adding `final` or a `version` field and hoping state becomes safe on its own.
