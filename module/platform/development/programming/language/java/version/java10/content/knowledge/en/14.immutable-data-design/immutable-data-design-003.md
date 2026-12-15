# Boundary Between Structural Ownership and Element Ownership in Read-Only Data Design (Java 10+)

## 1. Lesson Objectives

When designing a Java API that returns a **read-only** `List`, `Set`, or `Map`, asking “can the caller modify the collection?” only solves **part** of the problem. You must also ask: “**who still has the right to mutate the objects contained in the collection?**”

Example:

```java
var item = new MutableItem("P1", "Draft");
var items = java.util.List.of(item);
```

`List.of` (Java 9+) returns a `List` whose structure cannot be changed through the `List` API. However, if `MutableItem` has a `rename` method, anyone still holding the `item` reference can change the name observed by readers of `items.get(0)`. Therefore, **an unmodifiable collection does not mean the internal data graph is immutable**.

Since Java 10, `List.copyOf`, `Set.copyOf`, and `Map.copyOf` provide *unmodifiable* results from a source collection/map; however, these methods **do not deep-copy** every element. This lesson draws a clear distinction between:

- **Structural ownership**: who may add, remove, reorder, replace elements, or modify key–value mappings?
- **Element ownership**: who holds references to objects inside the collection, and who has the right to mutate those objects' state?
- **API boundaries**: when data enters an object from a caller, or is returned outward, which references remain shared?
- **Practical snapshot value**: do you want a result stable only in *structure*, or also in *nested state*?

These design principles still apply in current Java and do not depend on internal JDK implementation classes.

## 2. Java Has No Automatic Ownership Mechanism for Every Reference

In Java, reference-typed variables point to objects. When two variables point to the same object, this is **aliasing**:

```java
var source = new java.util.ArrayList<String>();
var alias = source;

alias.add("A");
System.out.println(source); // [A]
```

`source` and `alias` reference the same `ArrayList`, so modifying through either variable changes the same object.

The word “ownership” in this lesson is a **design convention and API contract**, not a Java `owner` keyword or an enforced mechanism like *linear types*. Java does not automatically forbid aliasing; to protect data, developers must design appropriate **mutability contracts**, encapsulation, and defensive copying.

For collections, look at two layers:

```text
Caller's reference
       |
       v
Collection / list structure
       |-- reference --> Element A (possibly mutable)
       |-- reference --> Element B (possibly mutable)
       |-- reference --> Element C (possibly mutable)
              ^
              |
    Another reference may still hold Element C
```

Even if the caller's reference is denied `add`/`remove`, another reference to **Element C** can still modify that object. Thus, “blocking List modification” and “blocking modification of element state” are **two different guarantees**.

## 3. Which Operations Belong to Structure, and Which Belong to Elements?

Suppose we have a `List<MutableItem>` with `MutableItem` objects having a mutable `label` field.

| Operation | Which layer does it affect? | What happens with `List.copyOf`? |
| --- | --- | --- |
| `list.add(item)` | List structure: adds an element | Rejected with `UnsupportedOperationException` |
| `list.remove(0)` | List structure: removes a reference | Rejected |
| `list.set(0, another)` | List structure: replaces the reference at position | Rejected |
| `list.sort(...)` | Order of references in the List | Rejected on an unmodifiable List |
| `list.get(0)` | Reads the element reference | Allowed |
| `list.get(0).rename("New")` | **Internal state of the element** | Allowed if `MutableItem.rename` permits it |
| `item.rename("New")` via another alias | Element state, outside the List | Can still change what the List observes |
| `list.get(0).details().put(...)` | Nested data inside the element | Can mutate if the accessor returns a mutable Map |

Key takeaway: an unmodifiable `List` **has no authority to block methods on element objects**. It only ensures that List-modifying operations under its own contract are not performed.

For `Map<K,V>`, beyond mapping structure (`put`, `remove`, `replace`), there is the state of **keys** and **values**. For `Set<E>`, element objects are themselves what membership/uniqueness checks rely on. These ownership layers must be examined separately.

## 4. Three Ways of Sharing a Collection to Distinguish

### 4.1. Direct Alias to a Mutable Collection

```java
var source = new java.util.ArrayList<>(java.util.List.of("A"));
var exposed = source; // Same object
exposed.add("B");
System.out.println(source); // [A, B]
```

The caller can modify **structure** via `exposed`. This is not a read-only API. Both sides hold references to the same collection.

### 4.2. `Collections.unmodifiableList`: Locks Operations Through the View, Does Not Detach Structure

```java
var source = new java.util.ArrayList<>(java.util.List.of("A"));
var view = java.util.Collections.unmodifiableList(source);

source.add("B");
System.out.println(view); // [A, B]
```

`view.add("C")` throws `UnsupportedOperationException`. Yet `source` still belongs to whoever holds it and can be modified; the view **reads through** to the backing list. When `source` adds `"B"`, `view` sees it.

This is a reasonable choice if the API **intentionally wants to provide a read-only view that always reflects source updates**. It is **not** the right choice if the API promises the data will not change after being returned.

### 4.3. `List.copyOf`: Detaches Source Structure After Copy Time

```java
var source = new java.util.ArrayList<>(java.util.List.of("A"));
var snapshot = java.util.List.copyOf(source);

source.add("B");
System.out.println(snapshot); // [A]
```

`List.copyOf` (Java 10+) returns an **unmodifiable** List containing elements in the source's iteration order at creation time. Later **structural** changes to `source` are not reflected in `snapshot`.

However, `snapshot` only provides a snapshot guarantee at the **structural layer**. If elements contain mutable objects, **element references** are still shared. This must not be called a deep copy.

### 4.4. Contract-Based Selection Table

| How the returned reference is created | Can the caller modify structure via the result? | Are later source additions/removals reflected in the result? | Are element objects deep-copied? |
| --- | --- | --- | --- |
| `return source;` with mutable `ArrayList` | Yes | Yes, because it is the same object | No |
| `return Collections.unmodifiableList(source);` | No | **Possibly yes**, because the backing list is still `source` | No |
| `return List.copyOf(source);` | No | **No** for structural changes after copying | No |
| `return Collections.unmodifiableList(new ArrayList<>(source));` | No | No for structural changes to `source` after copying, if the copy is not exposed | No |
| Convert elements to **immutable value/DTO**, then `List.copyOf` | No | No for source structure; DTO state can also be stable | Only the data intentionally converted into immutable values |

**Note:** if `source` is already a suitable unmodifiable List, `List.copyOf(source)` **is allowed to reuse the same List object** and does not guarantee creating a new instance. That does not weaken the content or unmodifiability contract. Do not assert `snapshot != source` as an API requirement.

## 5. Why `List.copyOf` Can Still Show Changed Elements

Consider an object with a mutable property:

```java
class MutableItem {
    private String label;

    MutableItem(String label) {
        this.label = label;
    }

    String label() {
        return label;
    }

    void rename(String next) {
        this.label = next;
    }
}
```

Inside a method containing these statements:

```java
var item = new MutableItem("Old");
var source = new java.util.ArrayList<MutableItem>();
source.add(item);

var snapshot = java.util.List.copyOf(source);

source.clear();        // Source structure changes
item.rename("New");    // State of object item changes

System.out.println(snapshot.size());         // 1
System.out.println(snapshot.get(0).label()); // New
```

These two snippets are **illustrative code**; the class definition and statements must be placed in a suitable Java context, and a complete standalone program follows later.

Why does that happen?

1. `List.copyOf` detached the structure from `source.clear()`, so `snapshot` still has one element.
2. `snapshot.get(0)` is a reference to **the exact same `item` object** created earlier.
3. `item.rename("New")` mutated that object's state, so `snapshot.get(0).label()` reads `"New"`.

Hence, **copying a collection is not the same as copying the objects it holds**. This is the difference between a *shallow copy* (copying structure/references) and a *deep copy* or *immutable projection* (handling all data that must stay stable).

## 6. Ownership Boundaries When Receiving Data into a Class

Suppose a class builds configuration from an input list:

```java
final class BadCatalog {
    private final java.util.List<MutableItem> items;

    BadCatalog(java.util.List<MutableItem> input) {
        this.items = input;
    }
}
```

Even though `items` is declared `final`, that only means **the field cannot be reassigned to another reference after initialization**. It does **not** make the List object or its elements immutable. The caller can still call `input.add(...)`, `input.remove(...)`, or mutate element state; `BadCatalog` observes the same changing data.

### 6.1. Protecting Input Structure

One step better:

```java
final class ShallowCatalog {
    private final java.util.List<MutableItem> items;

    ShallowCatalog(java.util.List<MutableItem> input) {
        this.items = java.util.List.copyOf(input);
    }
}
```

`ShallowCatalog` does not reflect additions or removals on `input` after initialization. However, **it still shares the `MutableItem` objects** with the caller.

If the requirement is “Catalog always displays the labels as of initialization time,” this design is **not enough**.

### 6.2. Protecting the Published State as Well

Instead of holding references to external mutable objects, convert the needed data into an immutable value:

```java
record ItemView(String code, String label) {}
```

`ItemView` here holds only two `String` values, which are inherently immutable. In the constructor, replace each source `MutableItem` with a new `ItemView` capturing the current values:

```java
var converted = new java.util.ArrayList<ItemView>();
for (var item : input) {
    converted.add(new ItemView(item.code(), item.label()));
}
var snapshot = java.util.List.copyOf(converted);
```

When the caller mutates a source `MutableItem` afterward, the created `ItemView` **does not change**. Now we protect both:

- **structure**: `snapshot` disallows changing elements;
- **values belonging to this API**: `ItemView` stores `code` and `label` as intrinsically unmodifiable `String`s.

This is an **immutable projection**: extracting only the needed data into a new type without necessarily copying the entire source object graph. If the object also contains nested collections, arrays, or other mutable components, each layer requiring protection must be handled; merely using `record` does not make them deeply immutable.

**Important for concurrency:** reading the source to build a snapshot must happen while the source is stable or under proper coordination; `List.copyOf` and the conversion loop do not automatically produce an atomic snapshot if another party is modifying the data at the same time.

## 7. Ownership Boundaries When Returning Data from a Class

After storing an internal data list, a class can design its accessor according to the contract:

### 7.1. Returning the Internal Mutable List Directly — Structural Leak

```java
// Avoid if the class needs exclusive structural ownership:
List<ItemView> getItems() {
    return mutableInternalItems;
}
```

Recipients can call `add`/`clear` and mutate the class's state from outside.

### 7.2. Returning an Unmodifiable View of the Internal List

```java
List<ItemView> getItems() {
    return Collections.unmodifiableList(mutableInternalItems);
}
```

Recipients cannot modify through the view; however, if the owning class continues to modify `mutableInternalItems`, recipients **can see those updates**. This is a *live read-only view* contract, not a snapshot.

### 7.3. Returning a Structural Snapshot

```java
List<ItemView> getItems() {
    return List.copyOf(mutableInternalItems);
}
```

The result does not reflect later additions/removals from `mutableInternalItems`. With immutable `ItemView` elements like in this example, the result is a **stable value snapshot of the modeled fields**.

### 7.4. If Immutable Data Is Already Stored, the Same Reference Can Be Returned

If the class has already initialized:

```java
private final List<ItemView> items;
```

and **no mutable alias to the structure/elements exists** that could violate the contract, the accessor can return:

```java
List<ItemView> items() {
    return items;
}
```

There is no need to copy on every call just “to be safe”; the key is that **the object was properly protected at creation** and there is no hidden mutation path. If `ItemView` contained a mutable `List` or `byte[]` that its accessor returned as-is, that assessment would change.

## 8. Arrays, Nested Lists, and Records: `final` Is Not Enough

### 8.1. Array Elements Can Always Be Mutated

```java
final class Packet {
    private final byte[] data;

    Packet(byte[] input) {
        this.data = input.clone(); // Copy on receipt
    }

    byte[] data() {
        return data.clone();       // Copy on return
    }
}
```

This is a standalone illustrative class on array ownership. If the constructor only assigns `this.data = input`, the caller can still mutate the internal array via the `input` reference. If the accessor returns `return data;`, the recipient can mutate the internal array directly. **Copying at both boundaries** closes both leak paths.

`clone()` is suitable here for `byte[]` because the elements are primitives. For an array containing mutable objects, cloning the array **only copies the array structure**, while elements still share references; each object must be evaluated.

### 8.2. Records Have `final` Fields, but Components Can Be Mutable

`record` became a standard feature in Java 16. It is very useful for representing data, yet:

```java
record UnsafeRecord(java.util.List<String> tags) {}
```

This record has a final `tags` field, yet **does not automatically protect the input List**:

```java
var input = new java.util.ArrayList<>(
        java.util.List.of("alpha"));

var unsafe = new UnsafeRecord(input);
input.add("beta");

System.out.println(unsafe.tags()); // [alpha, beta]
```

A better approach for a `List` component is defensive copying in a compact constructor:

```java
record SafeRecord(java.util.List<String> tags) {
    SafeRecord {
        tags = java.util.List.copyOf(tags);
    }
}
```

Then `SafeRecord` stores an unmodifiable List, detached from additions/removals on `input` after creation. Because elements are immutable `String`s, this example achieves a value-stable data contract. With `List<MutableItem>`, you still need to convert mutable elements or make proper copies of each element.

**Version note:** `List.copyOf` has existed since Java 10; `record` has existed since Java 16 and is used in Java 17+ examples because it is a stable feature still applicable today. For a codebase constrained to Java 10, you can replace the record with a `final` class having private final fields, constructor, and accessor designed equivalently.

## 9. Complete Java 17+ Example: Three Boundaries, Three Outcomes

Save the entire content below into the file **`OwnershipBoundaryDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class OwnershipBoundaryDemo {

    static final class MutableItem {
        private final String code;
        private String label;

        MutableItem(String code, String label) {
            this.code = Objects.requireNonNull(code);
            this.label = Objects.requireNonNull(label);
        }

        String code() {
            return code;
        }

        String label() {
            return label;
        }

        void rename(String next) {
            label = Objects.requireNonNull(next);
        }
    }

    // Both Strings are immutable values.
    record ItemView(String code, String label) {}

    static final class Catalog {
        private final List<ItemView> entries;

        Catalog(List<MutableItem> source) {
            Objects.requireNonNull(source);
            var converted = new ArrayList<ItemView>();
            for (var item : source) {
                var safeItem = Objects.requireNonNull(item);
                converted.add(new ItemView(
                        safeItem.code(), safeItem.label()));
            }
            this.entries = List.copyOf(converted);
        }

        List<ItemView> entries() {
            return entries;
        }
    }

    record UnsafeRecord(List<String> tags) {}

    record SafeRecord(List<String> tags) {
        SafeRecord {
            tags = List.copyOf(tags);
        }
    }

    public static void main(String[] args) {
        var item = new MutableItem("P1", "old");
        var input = new ArrayList<MutableItem>();
        input.add(item);

        // View sees changes to the backing list.
        var liveView = Collections.unmodifiableList(input);

        // Structural snapshot, yet still holds the MutableItem reference.
        var shallow = List.copyOf(input);

        // Value snapshot into immutable ItemView instances.
        var catalog = new Catalog(input);

        input.add(new MutableItem("P2", "second"));
        item.rename("new");

        System.out.println("inputSize=" + input.size());
        System.out.println("viewSize=" + liveView.size());
        System.out.println("shallowSize=" + shallow.size());
        System.out.println("shallowLabel=" + shallow.get(0).label());
        System.out.println("catalogSize=" + catalog.entries().size());
        System.out.println(
                "catalogLabel=" + catalog.entries().get(0).label());

        // Record does not automatically copy a List component.
        var tags = new ArrayList<>(List.of("alpha"));
        var unsafe = new UnsafeRecord(tags);
        var safe = new SafeRecord(tags);
        tags.add("beta");

        System.out.println("recordUnsafe=" + unsafe.tags());
        System.out.println("recordSafe=" + safe.tags());

        try {
            shallow.add(new MutableItem("P3", "third"));
        } catch (UnsupportedOperationException expected) {
            System.out.println("shallowAddRejected=true");
        }

        try {
            safe.tags().add("gamma");
        } catch (UnsupportedOperationException expected) {
            System.out.println("recordAddRejected=true");
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 -encoding UTF-8 OwnershipBoundaryDemo.java
java OwnershipBoundaryDemo
```

**Exact stdout output:**

```text
inputSize=2
viewSize=2
shallowSize=1
shallowLabel=new
catalogSize=1
catalogLabel=old
recordUnsafe=[alpha, beta]
recordSafe=[alpha]
shallowAddRejected=true
recordAddRejected=true
```

### Analysis by Ownership Layer

1. `inputSize=2`: the owner of `input` added a second product.
2. `viewSize=2`: `Collections.unmodifiableList(input)` only blocks modification through the view; it **does not detach** from the source list.
3. `shallowSize=1`: `List.copyOf(input)` detached the **structure** at copy time; later element additions are not reflected.
4. `shallowLabel=new`: the first `MutableItem` object is still shared between `item` and `shallow.get(0)`; the `label` field change is visible.
5. `catalogSize=1` and `catalogLabel=old`: `Catalog` created new `ItemView` objects holding two immutable strings captured at initialization, then locked the structure with `List.copyOf`. Later changes to `input` or `item` do not affect the published values.
6. `recordUnsafe=[alpha, beta]`: the record did not automatically copy its `List` component, so it retained the mutable alias. `recordSafe=[alpha]`: the compact constructor created a snapshot using `List.copyOf`.
7. The last two lines prove that both `shallow` and `safe.tags()` **cannot be modified through the returned reference**.

This example runs reliably on Java 17+ and uses no preview features. The `List.of`/`List.copyOf` factories belong to current APIs.

## 10. With `Map` and `Set`, Element Ownership Can Break Lookups Too

### 10.1. Mutable Keys in a Map

`Map.copyOf` (Java 10+) returns an unmodifiable Map; however, it **does not clone keys and values**. If a key is a mutable object and mutating the object changes `equals`/`hashCode`, lookup behavior can break.

```java
// Example of a design to avoid:
// a key whose hashCode() depends on a mutable code field.
// Map.copyOf(source) does not make the key immutable.
// If code is modified after creating the Map, get(key) may behave abnormally.
```

Java's `Map` also warns against relying on behavior when a key is mutated in a manner that affects `equals` comparisons while serving as a key. For a stable read-only API, prefer **value-immutable keys** (such as `String`), or map the source object to an immutable key type before creating the copy.

### 10.2. Mutable Values in a Map

`Map.copyOf` forbids changing mappings via `put`, yet a `V` value that is a mutable object can still change state through another reference. If a value snapshot is needed, convert values to immutable DTOs before calling `Map.copyOf`.

### 10.3. Mutable Elements in a Set

`Set.copyOf` blocks adding/removing elements through the new Set, **not** making element objects immutable. If an element's `equals`/`hashCode` depends on mutable state, mutating state can corrupt membership/deduplication. For this reason, element ownership issues are often **more dangerous** when objects are used as keys or Set elements than as List elements read by index.

**Note:** `Set.of`/`Map.of` and their `copyOf` counterparts disallow `null` by contract; do not use them if the data policy requires allowing `null` without an alternative representation.

## 11. Thread Safety and Snapshot Creation Timing

A read-only collection **does not mean all operations involving it are thread-safe**:

- `Collections.unmodifiableList(mutable)` is a view; if the backing list is modified concurrently without coordination, reads/iterations may see inconsistent state or throw exceptions depending on the source collection's behavior.
- `List.copyOf(source)` provides a structural snapshot after creation, **but does not automatically guarantee an atomic snapshot** when the source is being modified during copying. Ensure the source is stable or apply an appropriate synchronization policy when creating the data.
- If elements are mutable and shared across threads, mutating element state still requires Java's visibility and synchronization rules.
- An object with `private final List<T>` is helpful for design, yet `final` does not make every referenced object immutable. Mutable alias paths must be closed and the object safely published under the Java Memory Model.

If data is genuinely represented by immutable elements and unmodifiable collections, ordinary **reads** can be much simpler; **safe publication** of the object and an accurate understanding of the API used are still required.

Do not use a concurrent test that “seems to work” as proof that ownership has been solved.

## 12. Read-Only API Design Checklist

Before returning data outside a module, check the following questions:

1. **Who owns the underlying structure?** Does anywhere else hold an `ArrayList`, `HashMap`, or mutable collection that might be modified after the API returns?
2. **Does the contract want a view or a snapshot?** If live updates from the source are desired, `Collections.unmodifiableX` may fit; if source structural changes must not be reflected, pick `List.copyOf`/`Set.copyOf`/`Map.copyOf` or an equivalent copy.
3. **Are the elements mutable?** Check fields, arrays, nested collections, objects owned by external libraries, and accessors returning mutable references.
4. **How deep must the snapshot be?** Only element count/order, or must each object's values also stay unchanged? Use immutable projections or copies at the right layer.
5. **Is there an inbound leak?** Does the constructor store the caller's list/array directly into a field?
6. **Is there an outbound leak?** Does an accessor return an internal mutable list/array directly, or a shared mutable object?
7. **Are there `null` and ordering rules?** The `of`/`copyOf` factories may reject `null`; `List` is ordered, whereas `Set.of` and `Map.of` do not promise a fixed iteration order.
8. **Is there concurrency?** Creating a snapshot must read a consistent source; mutable objects shared across threads need a proper strategy.
9. **Does anything depend on identity or implementation class?** Unmodifiable factory results can be value-based, promising no new object or specific internal class. Rely only on public contracts.
10. **Are failures tested at the right layer?** Test that `add`/`put` operations are rejected **and** test that modifying the source or element objects externally does not violate the intended contract.

## 13. Misconceptions to Avoid

**Misconception 1: “`List.copyOf` is a deep copy.”**  
False. It produces a result structurally detached from later source modifications, yet still shares element object references.

**Misconception 2: “`Collections.unmodifiableList` is an immutable snapshot.”**  
False. It is a **view** backed by the source. Someone else can still modify the source via the original reference.

**Misconception 3: “`private final List<T>` is enough to make the whole data immutable.”**  
False. `final` protects against reassigning the field; it does not lock the state of the List or the objects inside it.

**Misconception 4: “Records are always deeply immutable.”**  
False. Records have final component fields, yet components of type `List`, `Map`, array, or mutable object can still share state. Use defensive copies in constructors/accessors when needed.

**Misconception 5: “If structure cannot be modified, calling `item.rename(...)` is also blocked.”**  
False. Element mutators operate on the **element object**, not on the List's mutator methods.

**Misconception 6: “Once a snapshot is created, concurrent reads are always safe.”**  
False. Copy timing can be inconsistent if the source is modified while reading; mutable elements can still suffer data races.

**Misconception 7: “Using `var` loses type checking.”**  
False. `var snapshot = List.copyOf(source);` infers a static type such as `List<MutableItem>`. `var` neither controls ownership or mutability nor makes Java dynamically typed.

**Misconception 8: “Use `==` to check whether a copy was made.”**  
False. Factories do not promise new identity; compare contents with `equals` and test the specified behavior.

## 14. Knowledge Self-Check

**Question 1:** `var snapshot = List.copyOf(source);`; then `source.add(x)`. Will `snapshot` automatically gain `x`?  
**Answer:** No. Structural changes to `source` after copy time are not reflected in the result.

**Question 2:** Can `snapshot.get(0).rename("New")` compile and run?  
**Answer:** Possibly yes, if the element type has a `rename` method with appropriate visibility. `List.copyOf` only forbids modifying the **collection**, not element methods.

**Question 3:** If `Collections.unmodifiableList(source)` is returned by an API, can the party holding `source` make the view show new elements?  
**Answer:** Yes. The view reads through to the backing list; structural source changes can appear in the result.

**Question 4:** To snapshot the labels of `MutableItem`, is `List.copyOf(List<MutableItem>)` alone sufficient?  
**Answer:** No. You need to copy or convert **the label values** into an immutable type like `ItemView(String code, String label)`, then lock the structure of the resulting list.

**Question 5:** Is `record SafeRecord(List<String> tags)` guaranteed safe without a custom constructor?  
**Answer:** No. Records do not automatically defensively copy a `List` component. You can write a compact constructor `tags = List.copyOf(tags);`; since `String` is immutable, this stabilizes both structure and string values.

**Question 6:** Why can a mutable key in `Map.copyOf` cause logic bugs?  
**Answer:** `Map.copyOf` does not clone keys. If a key's `equals`/`hashCode` changes, lookup consistency can break even though the map forbids `put`.

## 15. Takeaways

1. **Structural ownership** and **element object ownership** are two distinct boundaries. Java does not automatically enforce ownership via `List` or `var`.
2. `Collections.unmodifiableList` is a **view**; `List.copyOf` (Java 10+) produces a result that does not reflect subsequent structural edits; **neither deep-copies elements**.
3. When protecting an API, evaluate **both input and output**: copy or convert data appropriately on receipt, and do not expose mutable references on return.
4. `final` and `record` do not automatically create deep immutability. Use immutable values, immutable projections, and defensive copies of nested collections/arrays when needed.
5. `Map`/`Set` with mutable keys/elements carry extra `equals`/`hashCode` risks, not merely the risk of displaying updated data.
6. For a snapshot to be stable, it must have a **consistent source read** and **elements protected to the right depth**. Read-only does not automatically ensure thread safety.
7. Design around **observable contracts**, not implementation classes, object identity, or incidental behavior of a particular JDK release.

## Current Official References

- Java SE 26 — `List`, *Unmodifiable Lists*, `List.copyOf`, and rules with mutable elements: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html
- Java SE 26 — `Collections.unmodifiableList` and the meaning of views backed by a source List: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collections.html
- Java SE 26 — `Map`, warning on mutable keys and unmodifiable maps: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html
- Java SE 26 — `Set`, unmodifiable sets and risks with mutable elements: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Set.html
- Java SE 25 — Record Classes and compact canonical constructors: https://docs.oracle.com/en/java/javase/25/language/records.html
- Dev.java — Using Records to Model Immutable Data, defensive copying mutable components: https://dev.java/learn/using-record-to-model-immutable-data/
- OpenJDK JEP 286 — Local-Variable Type Inference (Java 10): https://openjdk.org/jeps/286
