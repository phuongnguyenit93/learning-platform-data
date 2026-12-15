# Views, Copies, Immutability, and Safe Data Sharing in Java 27

A `List` may forbid calling `add` yet still change when another component modifies the original list. A `Map` may be copied yet the objects inside still share references. Even a `record` with a `List` field is not automatically immutable if its constructor retains the exact list passed in by the caller. These distinctions are crucial when designing APIs and sharing data in Java.

In the **Modern Collections** chapter of **Java 27**, we will clearly distinguish **views**, **copies/snapshots**, **unmodifiability**, and **deep immutability**. We will then apply current APIs such as `List.of`, `List.copyOf`, `Collections.unmodifiableList`, `subList`, `reversed`, `Stream.toList`, and safe data-sharing structures.

The content is based on the official Java SE 27 APIs: [List](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html), [Set](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html), [Map](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html), [Collections](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collections.html), [SequencedCollection](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/SequencedCollection.html), and [Stream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html). New preview APIs or unnecessary legacy techniques are not used.

## 1. Four concepts that must be distinguished

### 1.1. Mutable collection

A normal `ArrayList`, `HashSet`, or `HashMap` allows modifying its structure or contents: adding, removing, replacing elements, or updating mappings.

~~~~java
import java.util.ArrayList;
import java.util.List;

List<String> colors = new ArrayList<>(List.of("red", "blue"));
colors.add("green");
colors.set(0, "orange");

System.out.println(colors); // [orange, blue, green]
~~~~

Collection mutability describes **modification operations through the collection's interface**. It does not answer whether other variables also point to the same collection, or whether the elements themselves can change.

### 1.2. A view is a window onto existing data

A view generally maintains a relationship with an underlying **backing collection** or structure. It may expose only a portion, reverse the observation order, or block write operations, yet **does not necessarily create an independent copy**.

~~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> backing = new ArrayList<>(List.of("A", "B"));
List<String> readOnlyView = Collections.unmodifiableList(backing);

System.out.println(readOnlyView); // [A, B]

backing.add("C");
System.out.println(readOnlyView); // [A, B, C]

// readOnlyView.add("D"); // UnsupportedOperationException
~~~~

`Collections.unmodifiableList(backing)` is a **view that forbids edits through the `readOnlyView` variable**. It does not stop other code holding `backing` from changing the original list. Thus, "unmodifiable through the view" **differs from** "data never changes".

### 1.3. A copy creates a new structure

When copying, we create a separate collection structure. Structural changes to the original collection do not automatically appear in the copy:

~~~~java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> copy = new ArrayList<>(source);

source.add("C");
copy.set(0, "X");

System.out.println(source); // [A, B, C]
System.out.println(copy);   // [X, B]
~~~~

This copy is still **mutable** because it uses `ArrayList`. Copying does not imply immutability. The copy here also copies only **element references** if elements are objects.

### 1.4. Unmodifiable does not imply deeply immutable

`List.of` and `List.copyOf` return **unmodifiable** lists. However, if inner elements hold mutable state, the contents observed through the list can still change:

~~~~java
import java.util.List;

StringBuilder builder = new StringBuilder("before");
List<StringBuilder> values = List.of(builder);

builder.append("-after");
System.out.println(values.getFirst()); // before-after

// values.set(0, new StringBuilder()); // UnsupportedOperationException
~~~~

The list does not swap element references, yet the referenced `StringBuilder` **can change its state**. To make data truly stable, you must consider the collection level, the element level, and any nested structures.

### 1.5. Quick comparison table

| Concept | Structurally Isolated from Source? | Modifiable via Returned Reference? | Can Mutable Elements Change? |
| --- | --- | --- | --- |
| `new ArrayList<>(source)` | Yes | Yes | Yes, if elements are mutable objects |
| `Collections.unmodifiableList(source)` | **No**, it is a view | No | Yes |
| `List.copyOf(source)` | Produces a result structurally independent of subsequent source changes | No | Yes |
| `List.of(element1, element2)` | Creates list from supplied references | No | Yes |
| `source.subList(a, b)` | **No**, it is a view | Depends on source mutability | Yes |
| `source.reversed()` | Reverse-ordered view, not a copy | Depends on implementation and source mutability | Yes |
| `Collections.unmodifiableList(new ArrayList<>(source))` | Yes, if backing copy is never leaked | No | Yes |

**Note on `List.copyOf`:** the API contract guarantees the resulting list does not reflect **subsequent** changes to the source collection. However, if the source is already an appropriate unmodifiable list, the implementation may **reuse** that exact instance rather than allocating a new one. Never rely on `==` comparisons to determine "whether it copied".

## 2. Key views in the Collections Framework

### 2.1. `Collections.unmodifiableList`, `unmodifiableSet`, and `unmodifiableMap`

Wrapper methods in `Collections` create unmodifiable views:

~~~~java
import java.util.*;

List<String> mutableNames = new ArrayList<>(List.of("An", "Binh"));
List<String> namesView = Collections.unmodifiableList(mutableNames);

Set<String> mutableRoles = new HashSet<>(Set.of("READER"));
Set<String> rolesView = Collections.unmodifiableSet(mutableRoles);

Map<String, Integer> mutableCounts = new HashMap<>();
mutableCounts.put("ok", 2);
Map<String, Integer> countsView =
        Collections.unmodifiableMap(mutableCounts);

mutableNames.add("Lan");
mutableRoles.add("EDITOR");
mutableCounts.put("failed", 1);

System.out.println(namesView);  // [An, Binh, Lan]
System.out.println(rolesView.contains("EDITOR")); // true
System.out.println(countsView.get("failed"));      // 1
~~~~

These wrappers are useful when you want to **restrict modification capabilities** for code receiving the view while letting it observe the latest data updated by the owner.

However, a wrapper is **not a data snapshot**. If you need to return a stable result at a point in time, create a snapshot. If the mutable backing collection is accessed concurrently without proper synchronization, wrapping it in an unmodifiable view **does not make reads thread-safe** either.

### 2.2. `List.subList` is a view of a slice

`subList(fromIndex, toIndex)` returns a slice from an **inclusive** start index to an **exclusive** end index.

~~~~java
import java.util.ArrayList;
import java.util.List;

List<String> all = new ArrayList<>(List.of("A", "B", "C", "D"));
List<String> middle = all.subList(1, 3); // [B, C]

middle.set(0, "X");
System.out.println(all); // [A, X, C, D]

middle.clear();           // Also modifies backing list
System.out.println(all); // [A, D]
~~~~

Modifications through `subList` (if permitted by the source list) write through to the source list. **Non-structural** changes made via the backing list are also reflected in the view.

**Important pitfall:** if the original list is **structurally modified in any way other than through the subList**, the semantics of the subList become **undefined according to the API contract**. Do not rely on always getting `ConcurrentModificationException`; that exception is not promised in every case.

If you want to detach a slice for long-term storage:

~~~~java
List<String> snapshotOfRange =
        List.copyOf(all.subList(0, Math.min(2, all.size())));
~~~~

The new result does not reflect additions, removals, or element replacements on `all` after the copy time.

### 2.3. `Arrays.asList` is an array-backed view

`Arrays.asList(array)` returns a **fixed-size** list backed by the original array. You can `set` elements, but you cannot `add` or `remove` to change its size.

~~~~java
import java.util.Arrays;
import java.util.List;

String[] raw = {"A", "B"};
List<String> fixedSize = Arrays.asList(raw);

fixedSize.set(0, "X");
System.out.println(raw[0]); // X

raw[1] = "Y";
System.out.println(fixedSize); // [X, Y]

// fixedSize.add("Z"); // UnsupportedOperationException
~~~~

With primitive arrays, remember this subtlety:

~~~~java
int[] primitive = {1, 2, 3};
List<int[]> oneElement = Arrays.asList(primitive);
System.out.println(oneElement.size()); // 1, not 3
~~~~

`int[]` is passed as **a single array object** into varargs, so `Arrays.asList(int[])` **does not** auto-box into `List<Integer>`. If you need a list of integers:

~~~~java
List<Integer> numbers = Arrays.stream(primitive).boxed().toList();
~~~~

`Stream.toList()` here returns an unmodifiable list, not a list supporting `add`.

### 2.4. Views from `Map.keySet`, `values`, and `entrySet`

`Map` exposes three collection views:

- `keySet()`: set of keys.
- `values()`: collection of values.
- `entrySet()`: set of key–value pairs.

With an ordinary mutable `HashMap`, these views are backed by the original map:

~~~~java
import java.util.*;

Map<String, Integer> scores = new HashMap<>();
scores.put("An", 80);
scores.put("Binh", 90);

Set<String> keys = scores.keySet();
Collection<Integer> values = scores.values();

keys.remove("An");                // Removes mapping from map
System.out.println(scores);       // {Binh=90}

scores.put("Lan", 95);
System.out.println(values.contains(95)); // true
~~~~

Not every view supports every operation. For instance, `keySet().add(newKey)` lacks a value to associate in the map and is unsupported by `HashMap.keySet()`. Removals via iterators or views also depend on the specific map's contract.

`entrySet()` may yield `Map.Entry` instances supporting `setValue` if the map allows it. For APIs requiring read-only semantics, **never directly return a view of a mutable map** thinking it is protected.

### 2.5. `reversed()` and Sequenced Collections (Java 21+)

Since Java 21, `SequencedCollection` provides a way to represent ordered collections with two ends and a `reversed()` method. In Java 27, `List` extends `SequencedCollection`; types such as `SequencedSet` and `SequencedMap` also support reverse-ordered views.

~~~~java
import java.util.ArrayList;
import java.util.List;

List<String> tasks = new ArrayList<>(List.of("first", "second", "third"));
List<String> reversed = tasks.reversed();

System.out.println(reversed); // [third, second, first]
System.out.println(reversed.getFirst()); // third

reversed.set(0, "latest");
System.out.println(tasks); // [first, second, latest]
~~~~

`reversed()` returns a **view**, not a newly allocated list of copied elements. With a mutable list supporting the operation as shown, edits via the view modify the backing list. The API documentation allows propagation **from backing to reversed view** to depend on implementation; do not assume every view has identical writability or update reflection.

If you want a stable **reverse-ordered snapshot**:

~~~~java
List<String> reversedSnapshot = List.copyOf(tasks.reversed());
~~~~

Do not confuse a reverse view with invoking an in-place reversal algorithm: `Collections.reverse(tasks)` mutates `tasks` itself, whereas `tasks.reversed()` presents the reverse order through a view.

## 3. Modern factories: `List.of`, `Set.of`, `Map.of`

These factories create **unmodifiable** collections suited for configuration lists, permission sets, small lookup tables, or fixed API constants.

~~~~java
import java.util.*;

List<String> steps = List.of("receive", "validate", "save");
Set<String> roles = Set.of("READ", "WRITE");
Map<String, Integer> retryPolicy = Map.of(
        "network", 3,
        "database", 2);

System.out.println(steps.get(0));        // receive
System.out.println(roles.contains("READ")); // true
System.out.println(retryPolicy.get("network")); // 3
~~~~

### 3.1. Null and duplicate element policies

| API | Null | Duplicate Elements/Keys |
| --- | --- | --- |
| `List.of(...)` | Rejects with `NullPointerException` | **Allows** duplicates |
| `Set.of(...)` | Rejects with `NullPointerException` | Rejects with `IllegalArgumentException` |
| `Map.of(...)` | Rejects null keys/values with `NullPointerException` | Rejects duplicate keys with `IllegalArgumentException` |
| `Map.ofEntries(...)` | Rejects null keys/values | Rejects duplicate keys |

Examples illustrating **deliberately invalid** cases:

~~~~java
// These lines throw exceptions if executed:
// List.of("A", null);               // NullPointerException
// Set.of("A", "A");                // IllegalArgumentException
// Map.of("x", 1, "x", 2);         // IllegalArgumentException
// Map.of("x", null);               // NullPointerException
~~~~

For many key–value pairs, use `Map.ofEntries`:

~~~~java
import static java.util.Map.entry;

Map<String, Integer> months = Map.ofEntries(
        entry("January", 1),
        entry("February", 2),
        entry("March", 3));
~~~~

### 3.2. Is iteration order guaranteed?

`List.of` preserves the order of supplied elements; `List.copyOf` preserves the source's iteration order. However, **`Set.of`, `Set.copyOf`, `Map.of`, and `Map.copyOf` do not guarantee iteration order**. Do not use printed order as a business contract or test snapshot.

~~~~java
Set<String> tags = Set.of("blue", "green", "red");

// Never assume tags.iterator() always yields blue, green, red.
System.out.println(tags.contains("green")); // true
~~~~

When iteration order is an actual requirement, consider a list or an ordered collection type such as `LinkedHashSet`, `LinkedHashMap`, `TreeSet`, or `TreeMap`. If you need an **unmodifiable snapshot preserving insertion order**, copy into `LinkedHashSet`/`LinkedHashMap` and wrap with `Collections.unmodifiableSet`/`unmodifiableMap`, provided no mutable reference to the underlying copy is exposed.

### 3.3. Do not depend on factory collection object identity

Collections created by `of`/`copyOf` factories may be **value-based objects**. Never use `==`, `System.identityHashCode`, or `synchronized` locks on these objects for business logic or thread locking.

~~~~java
List<String> first = List.of("A", "B");
List<String> second = List.of("A", "B");

System.out.println(first.equals(second)); // true
// Do not rely on first == second: identity is not part of the contract.
~~~~

Compare **contents** using `equals`, not reference equality.

## 4. Copying collections: mutable copies vs. unmodifiable snapshots

### 4.1. Mutable copies when further edits are needed

Pick the target collection according to the rules you want to preserve:

~~~~java
import java.util.*;

List<String> sourceList = List.of("A", "B", "B");
List<String> editableList = new ArrayList<>(sourceList);

Set<String> sourceSet = Set.of("READ", "WRITE");
Set<String> editableSet = new LinkedHashSet<>(sourceSet);

Map<String, Integer> sourceMap = Map.of("A", 10, "B", 20);
Map<String, Integer> editableMap = new HashMap<>(sourceMap);

editableList.add("C");
editableSet.add("ADMIN");
editableMap.put("C", 30);
~~~~

For `List`, the copy preserves both duplicates and traversal order. For `Set`, duplicates do not exist by contract. For `Map`, there is one value per key. `LinkedHashSet` preserves the source's iteration order at copy time; it **does not** turn `Set.of`'s unspecified order into a business-defined order.

### 4.2. `List.copyOf`, `Set.copyOf`, `Map.copyOf`

The `copyOf` methods are used when you want a **structurally unmodifiable** copy:

~~~~java
import java.util.*;

List<String> input = new ArrayList<>(List.of("A", "B"));
List<String> stable = List.copyOf(input);

input.set(0, "X");
input.add("C");

System.out.println(input);  // [X, B, C]
System.out.println(stable); // [A, B]
~~~~

Likewise for `Set` and `Map`:

~~~~java
Set<String> stableRoles = Set.copyOf(
        List.of("READ", "WRITE", "READ"));
System.out.println(stableRoles.size()); // 2

Map<String, Integer> mutable = new HashMap<>();
mutable.put("network", 3);

Map<String, Integer> stableMap = Map.copyOf(mutable);
mutable.put("network", 99);

System.out.println(stableMap.get("network")); // 3
~~~~

Important details:

- `List.copyOf` rejects a null source collection or null elements.
- `Set.copyOf` rejects null. If the source contains duplicates under `equals`, it keeps **an arbitrary representative** among equivalent elements; it **does not** throw an error like `Set.of` on duplicate arguments.
- `Map.copyOf` rejects null keys or values. Since the source is a Map, each key is already unique by the Map contract.
- A `copyOf` result does not reflect subsequent structural changes to the source. Still, copying is only at the **collection level**; it does not clone individual objects.
- Implementations may reuse an input that is already a suitable unmodifiable collection. Never rely on identity to infer allocation behavior.

Note that `Set.copyOf` can select an arbitrary representative when two objects are equal by `equals` yet not identical. If you need exact control over which element is kept, define an explicit deduplication strategy rather than relying on `Set.copyOf`.

### 4.3. Want to retain null in a snapshot?

The `of` and `copyOf` factories on `List` reject null. If business logic **intentionally allows null** as an element, make a private copy and wrap it in an unmodifiable view:

~~~~java
import java.util.*;

List<String> raw = new ArrayList<>();
raw.add("A");
raw.add(null);

List<String> stableWithNull =
        Collections.unmodifiableList(new ArrayList<>(raw));

raw.set(0, "X");
System.out.println(stableWithNull); // [A, null]
~~~~

Here `new ArrayList<>(raw)` **isolates the structure** from `raw`, and the wrapper prevents edits through `stableWithNull`. Mutable elements are still only copied by reference. Consider a more explicit data type when null is used to represent "no data".

### 4.4. Copy before validating to prevent alias mutation

An error-prone design:

~~~~java
// Anti-pattern: data can be mutated after validation.
void register(List<String> permissions) {
    validate(permissions);
    this.permissions = permissions;
}
~~~~

If the caller keeps the mutable list and edits it after `register` returns, `this.permissions` can change without passing through the owning object's validation.

Better approach:

~~~~java
void register(List<String> permissions) {
    List<String> snapshot = List.copyOf(
            Objects.requireNonNull(permissions, "permissions"));

    validate(snapshot);
    this.permissions = snapshot;
}
~~~~

The key is to **store the validated copy**, not validate one collection and store the mutable reference. If multiple threads modify the source while `copyOf` is reading, the copy is not automatically an atomic snapshot: synchronization rules or a suitable concurrent structure are needed before copying.

## 5. Shallow copy, deep copy, and element immutability

### 5.1. Copying a collection does not copy the objects themselves

Most copy operations in the Collections Framework copy only **references** to elements. This differs from creating independent copies of each inner object.

~~~~java
import java.util.ArrayList;
import java.util.List;

StringBuilder shared = new StringBuilder("draft");

List<StringBuilder> input = new ArrayList<>();
input.add(shared);

List<StringBuilder> copy = List.copyOf(input);
input.clear();

System.out.println(copy.size()); // 1: structure is isolated

shared.append("-edited");
System.out.println(copy.getFirst()); // draft-edited
~~~~

`List.copyOf` keeps the list stable in **size and element references**, yet the inner `StringBuilder` remains mutable and shared. `Collections.unmodifiableList(input)` goes further: it also shares `input`'s **structure**.

| Aspect | `Collections.unmodifiableList(input)` | `List.copyOf(input)` |
| --- | --- | --- |
| Can list be mutated via result? | No | No |
| Are post-creation adds/removes on input visible? | Observable via view | Not reflected in result |
| Are state mutations of element objects visible? | Observable | Observable |
| Deep-copies element objects? | No | No |
| Suitable for publishing a structural snapshot? | No, if input continues to be modified | Yes, provided the copy reads a stable source |

### 5.2. Simplest approach: elements are already immutable

When elements follow an immutable value model, you can build a snapshot with deeply stable behavior without manual multi-level cloning:

~~~~java
import java.util.List;

record LineItem(String sku, int quantity) {
    LineItem {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (quantity < 1) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}

List<LineItem> items = List.of(
        new LineItem("BOOK-01", 2),
        new LineItem("PEN-02", 5));
~~~~

`LineItem` has `String` and `int` components. `String` is immutable; `int` is primitive. Because records expose no setters and these components hold no mutable state, each element is safe to share by value.

**A record is not automatically deeply immutable.** If a component is a `List`, array, `Date`, `StringBuilder`, or mutable object, the record can still be affected by mutations through that reference. Defensive copying is required accordingly.

### 5.3. Deep copying when elements are mutable

Suppose the source is a list of `StringBuilder`s and the goal is preserving the **text value at copy time**. You can **convert the element type** to immutable `String`:

~~~~java
import java.util.List;

List<StringBuilder> source = List.of(
        new StringBuilder("Alice"),
        new StringBuilder("Bob"));

List<String> snapshot = source.stream()
        .map(StringBuilder::toString)
        .toList();

source.getFirst().append(" Smith");

System.out.println(snapshot); // [Alice, Bob]
~~~~

`StringBuilder::toString` creates a `String` value independent of subsequent builder mutations. `Stream.toList()` returns an unmodifiable list, so the result has **both unmodifiable structure and immutable `String` elements**.

For complex domain objects, create an immutable DTO/record counterpart, or use a copy constructor with explicit semantics:

~~~~java
import java.util.List;

record CustomerSnapshot(String id, String displayName) {
}

static List<CustomerSnapshot> snapshotCustomers(
        List<MutableCustomer> customers) {

    return customers.stream()
            .map(customer -> new CustomerSnapshot(
                    customer.id(), customer.displayName()))
            .toList();
}
~~~~

`MutableCustomer` above is an application-defined domain type (with `id()` and `displayName()` accessors). The example illustrates only the **conversion strategy**. If getters on a mutable object can change concurrently or return mutable structures, define appropriate locking, snapshotting, or deep-copying rules.

### 5.4. Nested structures must be handled at each level

~~~~java
import java.util.*;

Map<String, List<String>> source = new HashMap<>();
List<String> tags = new ArrayList<>(List.of("new"));
source.put("product-1", tags);

Map<String, List<String>> outerCopy = Map.copyOf(source);
tags.add("sale");

System.out.println(outerCopy.get("product-1")); // [new, sale]
~~~~

`Map.copyOf` isolated the **Map** structure, yet each key's `List` value remained shared. For a multi-level snapshot:

~~~~java
Map<String, List<String>> snapshot = new HashMap<>();
for (var entry : source.entrySet()) {
    snapshot.put(entry.getKey(), List.copyOf(entry.getValue()));
}
snapshot = Map.copyOf(snapshot);
~~~~

With this structure, both the Map and the value lists are unmodifiable and structurally independent from the source. Because elements are immutable `String`s, sharing `String` references cannot cause mutation. If the lists held mutable objects, each object would also need copying or conversion.

There is no universal `Collections.deepCopy` method that magically understands every domain model. **Deep copying is a business decision**: you must know which objects must be independent, which aliasing relationships are intentional, and when sharing is desired.

## 6. Designing records and classes that protect input/output data

### 6.1. Defensive copying in a record's compact constructor

Records help model shared data, yet **do not automatically copy collection components**. Validate and copy right on intake:

~~~~java
import java.util.List;
import java.util.Map;
import java.util.Objects;

record OrderSnapshot(
        String orderId,
        List<LineItem> items,
        Map<String, String> metadata) {

    OrderSnapshot {
        orderId = Objects.requireNonNull(orderId, "orderId");
        if (orderId.isBlank()) {
            throw new IllegalArgumentException("orderId must not be blank");
        }

        items = List.copyOf(Objects.requireNonNull(items, "items"));
        metadata = Map.copyOf(
                Objects.requireNonNull(metadata, "metadata"));

        if (items.isEmpty()) {
            throw new IllegalArgumentException("items must not be empty");
        }
    }
}
~~~~

This snippet assumes `LineItem` is the immutable record declared in the previous section. In a **compact constructor**, Java assigns the final component parameters to the record fields **after the constructor body completes normally**. Thus you can reassign `items` and `metadata` to snapshots and let Java assign them to the corresponding fields.

Benefits:

- Callers creating the record can pass a mutable `ArrayList` or `HashMap`, yet the record never stores those mutable structures directly.
- Accessors `items()` and `metadata()` return unmodifiable collections; callers cannot add or remove elements through them.
- Subsequent structural edits to the inputs do not affect the snapshot.
- `List.copyOf` and `Map.copyOf` reject nulls, keeping invariants simpler.

### 6.2. If a component is an array, guard both input and output

Java arrays are always mutable. A record holding an array does not become immutable simply because record fields are final. The simplest option is **not exposing mutable arrays**; when an array genuinely must be stored, copy both on entry and on exit:

~~~~java
import java.util.Arrays;
import java.util.Objects;

record BinaryPayload(byte[] bytes) {
    BinaryPayload {
        bytes = Arrays.copyOf(
                Objects.requireNonNull(bytes, "bytes"), bytes.length);
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
~~~~

This snippet uses two-way defensive copying: the constructor detaches from the input array, and the accessor returns a fresh array so callers cannot mutate internal state. However, **a record containing an array has an additional issue**: default `equals` and `hashCode` compare array components by identity rather than contents. If **byte-content value equality** is needed, implement custom `equals`/`hashCode` rules or use another domain type designed for that purpose.

### 6.3. Defensive copying when returning results from a mutable class

A data-owning class can maintain mutable internal state yet publish only snapshots:

~~~~java
import java.util.*;

final class Cart {
    private final List<String> skuItems = new ArrayList<>();

    public void addItem(String sku) {
        skuItems.add(Objects.requireNonNull(sku, "sku"));
    }

    public List<String> items() {
        return List.copyOf(skuItems);
    }
}
~~~~

`items()` returns the list value **at copy time**, isolated from later `addItem` calls. This differs from `Collections.unmodifiableList(skuItems)`, where a view keeps observing subsequent updates to the Cart.

This example is not yet multithread-synchronized. If `Cart` is accessed concurrently by multiple threads, design locking or a concurrent snapshot mechanism to ensure consistent reads. `List.copyOf` alone does not resolve concurrent read/write contention on an `ArrayList`.

## 7. Streams, Collectors, and result list mutability

APIs that look similar can have **different mutability contracts**.

| API | Result Mutability | Null | Notes |
| --- | --- | --- | --- |
| `stream.toList()` | Unmodifiable | May contain null | Preserves encounter order if stream is ordered |
| `stream.collect(Collectors.toUnmodifiableList())` | Unmodifiable | **Disallows null** | Rejects null with `NullPointerException` |
| `stream.collect(Collectors.toList())` | **No guarantee** on mutability/concrete type | No single null policy across implementations | Do not assume it is always an `ArrayList` |
| `stream.collect(Collectors.toCollection(ArrayList::new))` | Mutable `ArrayList` | `ArrayList` allows null | Use when wanting explicit implementation control |
| `new ArrayList<>(stream.toList())` | Mutable `ArrayList` | Allows null | Creates a modifiable list from stream results |

Example:

~~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

List<String> unmodifiable = Stream.of("An", "Binh")
        .map(String::toUpperCase)
        .toList();

List<String> mutable = Stream.of("An", "Binh")
        .collect(Collectors.toCollection(ArrayList::new));

mutable.add("Lan");
// unmodifiable.add("Lan"); // UnsupportedOperationException
~~~~

**Common design mistake:** using `Collectors.toList()` and assuming the result is a mutable `ArrayList`. The API explicitly states **no guarantees** on the returned list's type, mutability, serializability, or thread safety. If you specifically want a mutable list, use `toCollection(ArrayList::new)`.

### 7.1. Cases containing null

~~~~java
import java.util.List;
import java.util.stream.Stream;

List<String> maybeNull = Stream.of("A", null, "C").toList();
System.out.println(maybeNull); // [A, null, C]
~~~~

`Stream.toList()` returns an unmodifiable list yet **does not forbid null** like `List.of` or `List.copyOf`. Thus, collections that are all "unmodifiable" can still have different null policies. Passing `maybeNull` to `List.copyOf(maybeNull)` or using `Collectors.toUnmodifiableList()` will throw `NullPointerException`.

### 7.2. Do not confuse a "stream result" with a "live view"

`Stream.toList()` is a **terminal operation** that collects elements into a result list. It is not a live view reflecting subsequent additions/removals on the source collection.

~~~~java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> upper = source.stream().map(String::toUpperCase).toList();

source.add("C");
System.out.println(upper); // [A, B]
~~~~

However, if the stream carries **references to mutable objects**, the resulting list can still observe new states of those elements. This remains the limitation of a **shallow copy**.

### 7.3. Collectors creating Maps or Sets

`Collectors.toUnmodifiableSet()` and `Collectors.toUnmodifiableMap()` create unmodifiable collections, each with specific rules for duplicate elements/keys and nulls. With `toUnmodifiableMap`, duplicate keys without a merge function cause collection to fail; to merge duplicate keys, provide a merge function.

~~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Product(String sku, int stock) {
}

List<Product> products = List.of(
        new Product("BOOK", 10),
        new Product("PEN", 20));

Map<String, Integer> stockBySku = products.stream()
        .collect(Collectors.toUnmodifiableMap(
                Product::sku, Product::stock));
~~~~

Only use `toUnmodifiableMap` when input data satisfies its null and duplicate-key contracts. If you need a **mutable Map preserving insertion order**, use the `Collectors.toMap` overload with a merge function and `LinkedHashMap::new` as the map factory. Do not rely on the iteration order of an unmodifiable Map unless guaranteed by the API.

## 8. Safe sharing across threads

### 8.1. Unmodifiable does not mean thread-safe

A view might forbid `add` while still backed by a mutable collection being modified by another thread. Thus the statement below **does not solve thread safety on its own**:

~~~~java
List<String> sharedView =
        Collections.unmodifiableList(mutableArrayList);
~~~~

To share stable read-only data safely, you typically need to combine:

1. **Detaching the mutable source** into a snapshot.
2. Ensuring **elements** are also safe for concurrent reading (e.g., `String`, records with immutable components).
3. **Publishing** the snapshot reference via a mechanism guaranteeing visibility and ordering, such as assignment to a `final` field during proper object construction, `volatile`/`AtomicReference`, or `synchronized`.

An unmodifiable snapshot does not replace every synchronization mechanism; it simply narrows the places where mutation can happen.

### 8.2. Example: Snapshot registry using AtomicReference

This is a **self-contained** program that can be saved as `SnapshotRegistryDemo.java`. The registry allows multiple threads to read a stable task list while updates publish a new snapshot:

~~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class SnapshotRegistry {
    private final AtomicReference<List<String>> state =
            new AtomicReference<>(List.of());

    public List<String> current() {
        return state.get();
    }

    public void add(String taskName) {
        Objects.requireNonNull(taskName, "taskName");
        if (taskName.isBlank()) {
            throw new IllegalArgumentException("taskName must not be blank");
        }

        state.updateAndGet(current -> {
            List<String> next = new ArrayList<>(current);
            next.add(taskName);
            return List.copyOf(next);
        });
    }
}

public class SnapshotRegistryDemo {
    public static void main(String[] args) {
        SnapshotRegistry registry = new SnapshotRegistry();

        List<String> oldSnapshot = registry.current();
        registry.add("prepare");
        registry.add("publish");

        System.out.println(oldSnapshot);       // []
        System.out.println(registry.current()); // [prepare, publish]
    }
}
~~~~

**Why is this safe for the example?**

- Each update creates a new `ArrayList` from the old snapshot and publishes `List.copyOf(next)`.
- Old snapshots are never modified; threads reading them can keep reading consistently.
- `AtomicReference` performs atomic updates and enforces its documented memory-visibility guarantees.
- `String` elements are immutable, so there are no inner mutable objects needing locks.

`AtomicReference.updateAndGet` may **invoke the update function multiple times** under thread contention. Therefore, the lambda must produce no externally observable side effects—never log once-only business events or send emails inside it. In this example, the lambda only builds the new structure and returns the snapshot.

This model suits moderately sized data that is **read-heavy and rarely updated**. If updates are frequent or the collection is huge, copying on every write may be unsuitable. In that case, pick a concurrent collection or locking scheme matched to actual needs.

### 8.3. When a shared mutable collection is genuinely needed

If threads concurrently modify a collection, use a structure or synchronization convention with an appropriate contract:

- `ConcurrentHashMap` for concurrently accessed maps, with consistency semantics distinct from whole-map snapshots.
- `CopyOnWriteArrayList` for listener sets or write-rarely, read/iterate-often lists; every structural change copies the internal array.
- `Collections.synchronizedList`/`synchronizedMap` when wrapping an existing collection synchronously, paired with consistent access discipline.
- `synchronized` blocks or `Lock`s when multiple operations must execute as a single **atomic transaction**.

Example:

~~~~java
import java.util.*;

List<String> safeList =
        Collections.synchronizedList(new ArrayList<>());

safeList.add("A");
safeList.add("B");

// Must manually synchronize while iterating via Iterator.
synchronized (safeList) {
    for (String value : safeList) {
        System.out.println(value);
    }
}
~~~~

Synchronized wrappers guard individual supported operations, yet **do not automatically make a sequence of separate operations atomic**. For *check-then-act* sequences or iterations, use proper locking/synchronization design. Also, other code must never bypass the wrapper by accessing the backing collection directly.

### 8.4. Safe sharing means more than preventing concurrent modification

Safety also covers **who owns the data** and **who is permitted to mutate state**. For example, if a service returns a view of a user-quota map, API clients may observe live updates without knowing when they occur. If it returns a snapshot, callers get a point-in-time picture, though they may need to request a fresh snapshot for updates.

Neither choice is universally right. Choose a **live view** when the goal is tracking state of a controlled, properly synchronized source; choose a **snapshot** when prioritizing stability, mutation isolation, and repeatable computation.

## 9. Comprehensive example: From updatable data to published results

Suppose a service receives products and must return a **structurally stable** list and mapping for a read API:

~~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

record Item(String sku, int quantity) {
    Item {
        sku = Objects.requireNonNull(sku, "sku");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}

record InventorySnapshot(
        List<Item> items,
        Map<String, Integer> quantityBySku) {
    InventorySnapshot {
        items = List.copyOf(Objects.requireNonNull(items, "items"));
        quantityBySku = Map.copyOf(
                Objects.requireNonNull(quantityBySku, "quantityBySku"));
    }
}

public class InventorySnapshotDemo {
    static InventorySnapshot create(List<Item> input) {
        Objects.requireNonNull(input, "input");
        List<Item> copy = List.copyOf(input);

        Map<String, Integer> totals = new HashMap<>();
        for (Item item : copy) {
            totals.merge(item.sku(), item.quantity(), Math::addExact);
        }

        return new InventorySnapshot(copy, totals);
    }

    public static void main(String[] args) {
        List<Item> input = new ArrayList<>();
        input.add(new Item("BOOK", 2));
        input.add(new Item("PEN", 4));
        input.add(new Item("BOOK", 3));

        InventorySnapshot snapshot = create(input);

        input.clear();
        input.add(new Item("ERASER", 1));

        System.out.println(snapshot.items().size());  // 3
        System.out.println(snapshot.quantityBySku().get("BOOK")); // 5

        // snapshot.items().add(new Item("PEN", 1));
        // The line above throws UnsupportedOperationException.
    }
}
~~~~

Design highlights:

1. `Item` is an immutable value type that validates input data.
2. `create` copies the list at the boundary to operate on a stable structure.
3. Quantities with matching SKUs are merged using `Map.merge` and `Math.addExact`, preventing silent integer overflow.
4. `InventorySnapshot` performs defensive copying right in its constructor, never retaining a mutable reference to `totals`.
5. Snapshot recipients cannot directly add/remove items or modify mappings.
6. Modifying `input` after creation does not affect the result; `Item` elements contain no mutable fields.

This example is a **single-threaded** program; if `input` is concurrently modified during `List.copyOf(input)`, synchronization per the data provider's contract is needed. With `Map.copyOf`, key iteration order is not guaranteed.

## 10. Testing critical contracts

Tests should verify the **behavior** of views/snapshots rather than relying on concrete implementation classes or object identity.

| Case | Action | Expectation |
| --- | --- | --- |
| Unmodifiable view | Mutate backing after obtaining view | View can observe the changes |
| Snapshot via `List.copyOf` | Mutate source structure after copying | Snapshot structure does not change |
| Unmodifiable list | Call `add`/`set` on result | Throws `UnsupportedOperationException` |
| Shallow copy with mutable element | Mutate element object from another alias | Result can observe the change |
| `List.of` with null | Create list containing null | `NullPointerException` |
| `Set.of` with duplicates | Pass two equal values | `IllegalArgumentException` |
| `Set.copyOf` with duplicates | Copy a collection containing duplicates | One representative remains per equal value |
| `Map.of` duplicate keys | Pass one key twice | `IllegalArgumentException` |
| `List.subList` | `set` an element via view on ArrayList | Backing list changes at the same position |
| `List.reversed` | `set` via reversed view of ArrayList | Backing list receives value at opposite end |
| `Stream.toList` | Call `add` | `UnsupportedOperationException` |
| Snapshot from record | Mutate input after constructing record | Getter does not change structurally |
| CopyOnWrite/snapshot concurrency | Read while writer publishes new version | Reader sees a valid version, never a half-written list |

For multithreaded stability, tests should cover both **visibility of new versions** and **immutability of older snapshots**. Never claim thread safety simply because a test passed a few times without failing.

## 11. Common pitfalls

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Calling `Collections.unmodifiableList` and assuming source is frozen | Wrapper is a **view**; backing can still change | Use `List.copyOf` or make an explicit copy before wrapping if a snapshot is needed |
| Assuming `List.copyOf` always allocates a new instance | API may reuse an already unmodifiable input | Test `equals`/behavior, not `==` |
| Thinking `List.copyOf` clones element objects | Shallow copy at collection level | Use immutable elements or copy/convert each element |
| Returning `subList` of a mutable list from a public API | Returns an alias that can mutate the backing list | Return `List.copyOf(subList)` when a snapshot is needed |
| Using `Arrays.asList` then calling `add` or `remove` | Fixed-size list backed by an array | Use `new ArrayList<>(Arrays.asList(array))` |
| Using `Stream.toList()` then trying `add` | Result is unmodifiable | Use `toCollection(ArrayList::new)` or create a new ArrayList |
| Assuming `Collectors.toList()` is mutable | API makes no guarantee | Request an explicit implementation with `toCollection` |
| Allowing null then calling `List.copyOf` | `copyOf` rejects null | Revise null contract or copy and wrap manually |
| Expecting `Set.of` to keep argument order | Iteration order is not guaranteed | Use a collection type with an appropriate encounter order |
| Using mutable objects as Map keys | Changing `equals`/`hashCode` breaks lookup contracts | Use immutable keys or stable values |
| Thinking unmodifiable implies thread-safe | Mutable backing or mutable elements still cause data races | Use snapshots, safe publication, and proper concurrency models |
| Copying a collection while source mutates concurrently without sync | No guarantee of an atomic snapshot | Lock source or use suitable concurrent structures/algorithms |
| Treating `reversed()` as a static copy | It is a reverse-ordered view | Use `List.copyOf(list.reversed())` when a snapshot is needed |
| Synchronizing on `List.of`/`Map.of` | Objects may be value-based without identity guarantees | Use dedicated private locks or concurrency utilities |

## 12. Selection guide

| Practical Need | Recommended Choice | Reason |
| --- | --- | --- |
| Declare a simple constant list | `List.of` | Concise, unmodifiable, forbids null |
| Declare a constant set of values | `Set.of` | Forbids duplicates and null |
| Declare a small mapping | `Map.of` or `Map.ofEntries` | Unmodifiable, rejects duplicate/null keys |
| Receive a collection and store as snapshot | `List.copyOf`/`Set.copyOf`/`Map.copyOf` | Isolates subsequent structural modifications after copying |
| Return a live view observing backing | `Collections.unmodifiableList` or matching wrapper | Blocks edits through view while continuing to reflect backing |
| Operate on a slice alongside the original list | `subList` | View sharing backing list |
| View a list in reverse order | `reversed()` | Reverse-ordered view without manual copying |
| Want a reverse-ordered snapshot | `List.copyOf(list.reversed())` | Unmodifiable and independent of later source edits |
| Want a copy for further editing | `new ArrayList<>(source)`/`new HashMap<>(source)` | Mutable copy |
| Want to allow null while blocking structural edits | `Collections.unmodifiableList(new ArrayList<>(source))` | Structural snapshot that can contain null |
| Want a stream to produce an unmodifiable list | `stream.toList()` | Concise and modern |
| Want a stream to produce a mutable ArrayList | `collect(toCollection(ArrayList::new))` | Explicit mutability and implementation contract |
| Many reader threads, rare updates | Safely published unmodifiable snapshot | Readers do not deal with in-place snapshot mutations |
| Multiple threads concurrently updating structure | Concurrent collection or designed synchronization | Provides appropriate concurrency semantics |

### Pre-sharing collection checklist

- [ ] Identified who **owns** the original collection, who may modify it, and who may only read it.
- [ ] Decided whether a **live view** or a point-in-time **snapshot** is required.
- [ ] If using a view, accepted that the backing collection may change and understood the view's operation permissions.
- [ ] If using `copyOf`, verified null policy, duplicate rules, and iteration order.
- [ ] Checked whether nested elements and values are mutable.
- [ ] When receiving and storing mutable data, performed defensive copying **before validating and storing**.
- [ ] When returning arrays or mutable objects, prevented callers from unintentionally altering internal state.
- [ ] When sharing data across threads, designed visibility/atomicity and ensured element safety.
- [ ] Avoided relying on identity or concrete implementation classes of unmodifiable factories.
- [ ] Added tests for aliasing, post-copy mutation, nulls, duplicates, and concurrent access.

## References

- [Java SE 27 – List](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html): `List.of`, `List.copyOf`, `subList`, `reversed`, and unmodifiable list contracts.
- [Java SE 27 – Set](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html): `Set.of`, `Set.copyOf`, null/duplicate policies, and ordering.
- [Java SE 27 – Map](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html): `Map.of`, `Map.copyOf`, `keySet`, `values`, and `entrySet`.
- [Java SE 27 – Collections](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collections.html): `unmodifiable*` and `synchronized*` wrappers.
- [Java SE 27 – SequencedCollection](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/SequencedCollection.html): encounter order and reversed views.
- [Java SE 27 – Stream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html) and [Collectors](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Collectors.html): `toList`, `toCollection`, `toUnmodifiableList`, and `toUnmodifiableMap`.
- [Java SE 27 – AtomicReference](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): atomic updates and snapshot publication.

**In summary:** a view provides a way to **observe or manipulate existing data**; a copy creates a **new structure**; unmodifiability blocks **modification operations through the interface**; and deep immutability requires **elements and nested data** to hold no shared mutable state either. When designing Java 27 APIs, picking the exact right one among these behaviors matters more than merely finding a collection that "cannot call `add`". Ownership models, defensive copying, and cross-thread sharing mechanisms are the true foundation for safe data.
