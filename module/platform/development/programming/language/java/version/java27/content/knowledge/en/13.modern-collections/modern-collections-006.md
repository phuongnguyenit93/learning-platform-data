# The `of`, `copyOf` Factories and Unmodifiable Collections

In Java 27, the static methods `List.of(...)`, `Set.of(...)`, and `Map.of(...)` create **unmodifiable collections** with concise syntax. When data already resides in another collection, `List.copyOf(...)`, `Set.copyOf(...)`, and `Map.copyOf(...)` produce an unmodifiable result isolated from subsequent structural changes to the source.

These APIs are suited for declaring fixed value sets, returning read-only data, protecting internal object state, and reducing accidental modifications. However, **unmodifiable does not mean deeply immutable**, and a `copyOf` copy differs from an *unmodifiable view*. Understanding the rules for `null`, duplicates, iteration order, and mutable elements is essential for sound API design.

This lesson belongs to the **Modern Collections** chapter, module **JAVA_VERSION_JAVA27 — Java 27 and Related Knowledge**. `List.of`/`Set.of`/`Map.of` and `Map.ofEntries` have been official APIs since Java 9; the `copyOf` methods since Java 10, and all remain relevant in Java 27. The lesson focuses on stable APIs and does not use lazy factories that are in preview in JDK 27.

## 1. What is an unmodifiable collection?

A collection is called *unmodifiable* when its elements or mappings cannot be added, removed, or replaced through the provided modification operations. Collections returned by `of` and `copyOf` throw `UnsupportedOperationException` if a modification operation is invoked, for example:

```java
import java.util.List;

List<String> languages = List.of("Java", "Kotlin");

System.out.println(languages.get(0)); // Java
System.out.println(languages.size());  // 2

// Throws UnsupportedOperationException:
// languages.add("Scala");
// languages.set(0, "Go");
// languages.remove("Java");
```

**Distinctions to keep in mind:**

- `List<String>` is an **interface type**; a variable of this type may point to a mutable `ArrayList` or an unmodifiable list. You cannot conclude a list is modifiable solely from the `List` type.
- `final List<String>` only prevents **reassigning the variable**; it does not guarantee the collection itself cannot be modified.
- An unmodifiable collection can still contain **element objects with mutable state**. When an element is mutated, results observed through the collection can change even without calling `add`, `remove`, or `set`.

## 2. Quick selection table: `of` and `copyOf`

| Factory | Input | Result | Allows `null`? | Duplicate Rules |
|---|---|---|---|---|
| `List.of(e1, ...)` | Elements | Unmodifiable `List<E>` | No | **Allows** duplicate elements |
| `Set.of(e1, ...)` | Elements | Unmodifiable `Set<E>` | No | **Throws error** if equal under `equals` |
| `Map.of(k1, v1, ...)` | Key–value pairs | Unmodifiable `Map<K,V>` | Neither keys nor values | **Throws error** on duplicate keys |
| `Map.ofEntries(entries...)` | `Map.Entry` instances | Unmodifiable `Map<K,V>` | No null entries, keys, or values | **Throws error** on duplicate keys |
| `List.copyOf(collection)` | `Collection<? extends E>` | Structural unmodifiable snapshot of the list | No | **Retains** duplicate elements |
| `Set.copyOf(collection)` | `Collection<? extends E>` | Structural unmodifiable snapshot of the set | No | **Deduplicates**, keeping an arbitrary representative |
| `Map.copyOf(map)` | A `Map` | Structural unmodifiable snapshot of the mappings | Neither keys nor values | Source `Map` already has unique keys |

The words "snapshot" and "copy" here mean that **the result does not reflect subsequent additions, removals, or replacements of elements or mappings in the source**. They do not imply deep cloning of element objects.

## 3. `List.of(...)`: fixed, ordered lists

`List.of` lets you create empty, single-element, or multi-element lists:

```java
import java.util.List;

List<String> empty = List.of();
List<String> roles = List.of("READER", "EDITOR", "ADMIN");
List<String> votes = List.of("YES", "YES", "NO");

System.out.println(roles.get(0)); // READER
System.out.println(votes.size());  // 3: List allows duplicates.
```

Element order is preserved exactly in the order arguments were passed. On this list:

- You can read via `get(index)`, `getFirst()`, `getLast()`, `for` loops, streams, and other read operations.
- You cannot use `add`, `remove`, `set`, `sort`, or mutating operations to change the list's contents.
- `null` elements are forbidden; `List.of("A", (String) null)` throws `NullPointerException` at creation.
- Duplicate elements are allowed per `List` semantics.

Example declaring a reference constant:

```java
class SupportedFormats {
    static final List<String> FORMATS = List.of("JSON", "CSV", "XML");
}
```

`static final` protects the reference to the list. The unmodifiability of the contents **comes from `List.of`**, not from `final`.

### 3.1. Passing an array to `List.of`

`List.of` has a varargs overload. When passed an array of elements, it creates a list of **the elements in the array**, not a single-element list containing the array itself:

```java
String[] source = {"Java", "JVM"};
List<String> values = List.of(source);

System.out.println(values.size()); // 2
source[0] = "Changed";
System.out.println(values.get(0)); // Java
```

The result is unaffected by modifying the source array after list creation. If you genuinely want a list with **one element that is the array itself**, specify the type explicitly:

```java
List<String[]> singleArray = List.<String[]>of(source);
System.out.println(singleArray.size()); // 1
```

When an array is stored as an element, **that array itself can still be mutated**. This is an example showing why an unmodifiable collection does not guarantee deep immutability.

## 4. `Set.of(...)`: duplicate-free sets with no guaranteed iteration order

`Set.of` fits permission lists, allowed statuses, or fixed keyword sets:

```java
import java.util.Set;

Set<String> permissions = Set.of("READ", "WRITE", "EXPORT");

System.out.println(permissions.contains("READ"));   // true
System.out.println(permissions.contains("DELETE")); // false
System.out.println(permissions.size());              // 3
```

Unlike `List.of`, `Set.of` **disallows duplicate elements**:

```java
// Throws IllegalArgumentException at runtime:
// Set<String> invalid = Set.of("READ", "READ");
```

Duplicates are detected using element equality (`equals`). `null` values are invalid and cause `NullPointerException`. Avoid using objects whose `equals`/`hashCode` mutates while inside a `Set`, as that can make lookup and comparison behavior inconsistent.

**Important:** the iteration order of `Set.of` is **not guaranteed** and may change across runs. Never write tests that depend on fixed ordering of `Set.toString()` or `forEach`.

```java
Set<String> codes = Set.of("C", "A", "B");

// Deterministic sorted output, independent of the Set's iterator order:
List<String> orderedCodes = codes.stream().sorted().toList();
System.out.println(orderedCodes); // [A, B, C]
```

The list returned by `Stream.toList()` is also unmodifiable, though that API has its **own contract**; do not equate all unmodifiable collections with those created by `of` or `copyOf`.

## 5. `Map.of(...)` and `Map.ofEntries(...)`

`Map.of` creates key–value mappings that cannot have entries added, removed, or updated:

```java
import java.util.Map;

Map<String, Integer> limits = Map.of(
    "FREE", 5,
    "PLUS", 50,
    "PRO", 500
);

System.out.println(limits.get("PLUS"));            // 50
System.out.println(limits.containsKey("ENTERPRISE")); // false

// Throws UnsupportedOperationException:
// limits.put("FREE", 10);
// limits.remove("PRO");
```

Constraints:

- Keys and values **must not be `null`**.
- Duplicate keys under `equals` make the factory throw `IllegalArgumentException`, whether associated values match or differ.
- Duplicate **values** are allowed, since a Map can map multiple keys to the same value.
- Iteration order of keys, values, or entries in `Map.of` is **not guaranteed**.

```java
// Throws IllegalArgumentException due to duplicate key:
// Map.of("A", 1, "A", 2);

// Throws NullPointerException due to null value:
// Map.of("A", (Integer) null);

// Valid because values may repeat:
Map<String, Integer> shared = Map.of("A", 1, "B", 1);
```

`Map.of` has overloads for **up to 10 key–value pairs**. For more pairs or clearer per-entry formatting, use `Map.ofEntries` with `Map.entry`:

```java
Map<String, Integer> statusCodes = Map.ofEntries(
    Map.entry("OK", 200),
    Map.entry("CREATED", 201),
    Map.entry("ACCEPTED", 202),
    Map.entry("NO_CONTENT", 204),
    Map.entry("BAD_REQUEST", 400),
    Map.entry("UNAUTHORIZED", 401),
    Map.entry("FORBIDDEN", 403),
    Map.entry("NOT_FOUND", 404),
    Map.entry("CONFLICT", 409),
    Map.entry("TOO_MANY_REQUESTS", 429),
    Map.entry("SERVER_ERROR", 500)
);

System.out.println(statusCodes.get("NOT_FOUND")); // 404
```

`Map.entry(key, value)` creates an entry that cannot be modified with `setValue` and disallows `null`. `Map.ofEntries` extracts keys/values from the entries to build the map; it does not retain the passed `Map.Entry` instances themselves. Even so, **key or value** objects may still be mutable if the caller passes mutable types.

## 6. `copyOf` creates a structural snapshot

`of` fits when elements are known directly; `copyOf` fits when data already resides in a `Collection` or `Map`:

```java
import java.util.ArrayList;
import java.util.List;

List<String> working = new ArrayList<>(List.of("A", "B"));
List<String> snapshot = List.copyOf(working);

working.add("C");

System.out.println(working);  // [A, B, C]
System.out.println(snapshot); // [A, B]
```

When the source structure is modified via `working.add("C")`, `snapshot` does not change. The same principle applies to `Set.copyOf` and `Map.copyOf` for source elements/mappings.

### 6.1. Three commonly used methods

Example (assuming `java.util.List`, `java.util.Set`, and `java.util.Map` are imported):

```java
java.util.Collection<String> source = new java.util.ArrayList<>(
        List.of("A", "B")
);
List<String> list = List.copyOf(source);
Set<String> set = Set.copyOf(source);

Map<String, Integer> sourceMap = new java.util.HashMap<>();
sourceMap.put("A", 1);
Map<String, Integer> map = Map.copyOf(sourceMap);
```

Java infers type arguments from the variables and actual arguments. `List.copyOf` and `Set.copyOf` both accept a `Collection`, while `Map.copyOf` accepts a `Map`.

Key characteristics:

- `List.copyOf` accepts a `Collection` and preserves the source's **iteration order** at creation time; duplicate elements are retained.
- `Set.copyOf` accepts a `Collection`, so it can convert a `List` into a `Set`; if the source has duplicate elements, the result deduplicates **without throwing an error**. When objects are equal yet not identical, an **arbitrary** representative may be kept.
- `Map.copyOf` accepts a `Map` and copies the mappings without **guaranteeing iteration order** on the resulting map.
- All three reject a `null` source or `null` elements; `Map.copyOf` also rejects `null` keys or values.
- If the input is already a suitable unmodifiable collection, `copyOf` may **reuse that same instance**. Never test `==` or expect a fresh instance every time.

### 6.2. `Set.of` differs from `Set.copyOf` on duplicate data

```java
List<String> codes = List.of("READ", "WRITE", "READ");

Set<String> distinct = Set.copyOf(codes);
System.out.println(distinct.size()); // 2

// Throws IllegalArgumentException:
// Set.of("READ", "WRITE", "READ");
```

This is an important design distinction. If duplicate elements represent a **data error to report**, validate uniqueness or use `Set.of` when declaring values directly. If the goal is **deduplication**, `Set.copyOf` is usually appropriate.

## 7. How does `copyOf` differ from `Collections.unmodifiableList`?

`Collections.unmodifiableList(source)` remains a **supported and useful** Java API; it returns a **read-only view** of the source collection. Read operations on the view reflect current contents in the backing collection, so if someone else modifies `source`, data observed via the view changes as well.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);

source.add("C");

System.out.println(view);     // [A, B, C]
System.out.println(snapshot); // [A, B]

// view.add("D");     // Throws UnsupportedOperationException.
// snapshot.add("D"); // Throws UnsupportedOperationException.
```

| Question | `Collections.unmodifiableList(source)` | `List.copyOf(source)` |
|---|---|---|
| Modifiable via the returned reference? | No | No |
| Do structural changes in source appear? | **Yes**, because it is a view backed by source | **No**, because it is a structural snapshot |
| Holds references to element objects? | Yes | Yes |
| Rejects `null` in data? | Depends on the source list | **Yes**, `null` is rejected |
| Preserves list order? | Follows current order of backing list | Follows source order at creation time |
| Can hide write access from callers while showing internal updates? | Yes, when designed intentionally | No, if tracking structural edits is needed |

Distinguish **"cannot modify via the view"** from **"will never change"**: a view can still observe changed data caused by source mutations.

In public APIs, if you do not want callers to witness subsequent structural changes to an internal collection, `List.copyOf` is usually the simpler choice. If you intentionally provide a read-only window into a continuously updated list, an unmodifiable view can fit, provided update, synchronization, and lifecycle rules are clearly specified.

`Collections.unmodifiableSet` and `Collections.unmodifiableMap` share this **view backed by source collection/map** concept, unlike snapshots from `Set.copyOf` and `Map.copyOf`.

## 8. Unmodifiable collection ≠ deep immutability of elements

Crucially, `of` and `copyOf` do not deep-copy mutable element objects. For example:

```java
StringBuilder label = new StringBuilder("Java");
List<StringBuilder> labels = List.of(label);

label.append(" 27");

System.out.println(labels.get(0)); // Java 27
```

`labels.add(...)` is still forbidden, yet the reference to the `StringBuilder` inside the list is shared with `label`. Mutating the `StringBuilder` changes what is read through the list.

With `Map`, the issue is even more serious if **a key's `equals` or `hashCode` changes** after insertion. This can violate the mapping structure's invariants and make lookups inconsistent. Avoid mutable keys that affect `equals`/`hashCode`; the same applies to `Set` elements.

If you need truly observable immutable state, combine unmodifiable collections with:

1. Immutable element types, such as `String`, enums, or records with appropriate immutable components.
2. Defensive copies of mutable data on input and output, if required.
3. Designs that never leak mutable references into internal state.

Even a `record` does not automatically make its collection components unmodifiable; copy them explicitly when constructing the record.

## 9. Defensive copying in constructors, records, and return APIs

A common pattern is **copying right at object boundaries**. Consider a record representing a team of members:

```java
import java.util.List;
import java.util.Objects;

record Team(String name, List<String> members) {
    Team {
        name = Objects.requireNonNull(name, "name").strip();
        if (name.isEmpty()) {
            throw new IllegalArgumentException("Team name must not be empty");
        }
        members = List.copyOf(members);
    }
}
```

In a `record`'s compact constructor, Java automatically assigns processed parameters to component fields after the constructor body completes. `members = List.copyOf(members)` guarantees the stored value is an unmodifiable list containing no `null` and unaffected if the passed list is modified later.

Usage:

```java
List<String> input = new java.util.ArrayList<>(List.of("Lan", "Minh"));
Team team = new Team("Core", input);

input.add("An");

System.out.println(team.members()); // [Lan, Minh]
// team.members().add("Binh"); // UnsupportedOperationException.
```

Because the elements here are immutable `String`s, this is an appropriate defensive pattern for simple data types. If `members` holds mutable objects, you still must decide whether to copy each element.

For a regular class, apply the same pattern:

```java
final class PriceCatalog {
    private final Map<String, Integer> prices;

    PriceCatalog(Map<String, Integer> prices) {
        this.prices = Map.copyOf(prices);
    }

    Map<String, Integer> prices() {
        return prices;
    }
}
```

The API safely returns `prices` at the **mapping structure level**, because callers cannot `put` or `remove`. `String` and `Integer` are also immutable types. For mutable `Price` values, `Map.copyOf` alone is not enough to protect each `Price`'s state.

## 10. `null` and duplicate data: errors or data policy?

These factories **reject `null` at creation time**. As a result, they help catch non-conforming input data early:

```java
// All three throw NullPointerException:
// List.of("A", (String) null);
// Set.of("A", (String) null);
// Map.of("A", (Integer) null);
```

Do not use `null` as a placeholder for "no information" if the contract uses unmodifiable collections from these factories. Instead:

- **Filter out** invalid elements during normalization, if business rules permit.
- **Reject bad input** rather than silently storing `null`.
- Use an explicit status type or domain representation for missing data; only use `Optional` as an element when it genuinely clarifies the design, not as a mechanical `null` replacement.

Example copying after filtering:

```java
List<String> source = java.util.Arrays.asList("Java", null, "JDK");

List<String> safe = source.stream()
        .filter(java.util.Objects::nonNull)
        .toList();

List<String> fixed = List.copyOf(safe);
System.out.println(fixed); // [Java, JDK]
```

Dropping `null` is a **data transformation**, not merely changing collection types. Do so only when business rules dictate that `null` must be excluded, not automatically across every application.

With `Set.copyOf`, inputs containing duplicates do not error out; they are normalized into a set. If you need to detect **whether the input contained duplicates**, compare sizes:

```java
List<String> values = List.of("A", "A", "B");
Set<String> unique = Set.copyOf(values);

boolean duplicatesFound = values.size() != unique.size();
System.out.println(duplicatesFound); // true
```

When elements are mutable or have special equality rules, understand `equals`/`hashCode` semantics before using them as `Map` keys or `Set` elements.

## 11. Iteration order: `List` vs. `Set` and `Map`

Java 27 maintains these key contracts:

| Result | Guaranteed Iteration Order? | Notes |
|---|---|---|
| `List.of(...)` | **Yes** | Order of arguments or array elements |
| `List.copyOf(source)` | **Yes** | Follows source's iterator at creation time |
| `Set.of(...)` | **No** | Do not rely on print or traversal order |
| `Set.copyOf(source)` | **No** | Does not necessarily preserve source order, even if source was ordered |
| `Map.of(...)` / `Map.ofEntries(...)` | **No** | Do not rely on entry/key/value order |
| `Map.copyOf(source)` | **No** | Does not preserve insertion order of a source `LinkedHashMap` by default |

If the application needs a **duplicate-free dataset** while preserving explicit ordering, consider an explicitly ordered structure with defensive copying. For example:

```java
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.Set;

LinkedHashSet<String> orderedCopy = new LinkedHashSet<>();
orderedCopy.add("B");
orderedCopy.add("A");

Set<String> orderedReadOnly =
        Collections.unmodifiableSet(orderedCopy);
```

`orderedReadOnly` preserves the traversal order of its backing `LinkedHashSet`. In this snippet, `orderedCopy` is a private object dedicated to the snapshot by design; if any code retained a reference to mutate it, the view would reflect changes. In an API, avoid exposing mutable references to the backing collection if order and contents must remain fixed.

Similarly, if map order is a business requirement, create a dedicated `LinkedHashMap` **copy** and return an unmodifiable view of that copy. Never use `Map.copyOf` assuming the original map's insertion order will be preserved.

## 12. Choose mutable collections when changes are needed

Do not overuse `of` and `copyOf` when business logic requires adding, removing, or replacing elements over the collection's lifetime. Instead, initialize a mutable collection from the initial data:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

List<String> editableList = new ArrayList<>(List.of("A", "B"));
editableList.add("C");

Set<String> editableSet = new HashSet<>(Set.of("READ", "WRITE"));
editableSet.add("DELETE");

Map<String, Integer> editableMap = new HashMap<>(Map.of("A", 1));
editableMap.put("B", 2);
```

This is standard and appropriate today: *mutable* versus *unmodifiable* is a data-contract decision, not a claim that all mutable collections are obsolete.

A commonly used hybrid pattern:

```mermaid
flowchart LR
    A["Source / Input Data"] --> B["Mutable collection for building"]
    B --> C["Validate, filter, normalize"]
    C --> D["List.copyOf / Set.copyOf / Map.copyOf"]
    D --> E["Public API: read-only, structural snapshot"]
```

The processing phase may need a mutable collection for aggregation; the API publishing phase can transition to an unmodifiable collection to prevent accidental edits.

## 13. Object identity and assumptions to avoid

Instances returned by `List.of`, `Set.of`, `Map.of`, and the `copyOf` methods are **value-based** according to Java documentation. Treat equal collections as equivalent values, without using reference identity to infer business meaning.

```java
List<String> a = List.of("A", "B");
List<String> b = List.of("A", "B");

System.out.println(a.equals(b)); // true

// Do not rely on a == b for business decisions.
```

Factories may allocate new instances or reuse existing ones; `copyOf` in particular may avoid creating a new copy if the input is already a suitable unmodifiable collection. Therefore:

- Compare contents using `equals`, not `==`, for business logic.
- Never use collection objects from these factories as **`synchronized` monitor locks**.
- Never rely on `System.identityHashCode` or internal implementation class names.
- Never assume a new instance is allocated on every factory call.

## 14. Complete example running on JDK 27

Create the file `UnmodifiableCollectionsDemo.java`:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class UnmodifiableCollectionsDemo {
    record Team(String name, List<String> members) {
        Team {
            members = List.copyOf(members);
        }
    }

    public static void main(String[] args) {
        List<String> source = new ArrayList<>(List.of("Lan", "Minh"));
        List<String> snapshot = List.copyOf(source);
        List<String> view = Collections.unmodifiableList(source);

        source.add("An");
        System.out.println("Snapshot: " + snapshot);
        System.out.println("View: " + view);

        List<String> duplicates = List.of("READ", "READ", "WRITE");
        Set<String> unique = Set.copyOf(duplicates);
        System.out.println("Unique size: " + unique.size());

        Map<String, Integer> maxItems = Map.of("FREE", 5, "PRO", 100);
        System.out.println("PRO limit: " + maxItems.get("PRO"));

        Team team = new Team("Core", source);
        source.add("Binh");
        System.out.println("Team: " + team.members());

        try {
            snapshot.add("New");
        } catch (UnsupportedOperationException ex) {
            System.out.println("Snapshot is unmodifiable");
        }
    }
}
```

Run with Java 27:

```bash
java --version
java UnmodifiableCollectionsDemo.java
```

Expected output (independent of Set or Map iteration order):

```text
Snapshot: [Lan, Minh]
View: [Lan, Minh, An]
Unique size: 2
PRO limit: 100
Team: [Lan, Minh, An]
Snapshot is unmodifiable
```

The example demonstrates three boundaries: `List.copyOf` creates a structural snapshot; `Collections.unmodifiableList` only blocks edits through the view; the `Team` record snapshots the updated list at construction time, unaffected by adding `Binh` afterward.

## 15. Common mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Calling `add`/`put`/`remove` on collections from `of` or `copyOf` | `UnsupportedOperationException` | Use a mutable collection if edits are needed |
| Using `Set.of("A", "A")` | `IllegalArgumentException` | Decide whether duplicates are an error, or use `Set.copyOf` to deduplicate |
| Using `Map.of("A", 1, "A", 2)` | `IllegalArgumentException` | Check for duplicate keys before creating |
| Passing `null` to `of`/`copyOf` | `NullPointerException` | Define missing-data policy; validate or normalize inputs |
| Assuming `List.copyOf` is a deep copy | Mutating element objects still shows up in the list | Use immutable elements or deep-copy per contract |
| Thinking `Collections.unmodifiableList(source)` freezes contents | View still reflects changes to source | Use `List.copyOf` for a snapshot |
| Thinking `Set.copyOf(list)` errors on duplicates | Duplicates are silently dropped | Compare sizes or check for duplicates beforehand if errors are needed |
| Relying on `Set.of`/`Map.of` iteration order | Output/tests may vary | Sort or use a structure with a defined order |
| Using `Map.copyOf(linkedHashMap)` to keep insertion order | No order guarantee | Copy into `LinkedHashMap` and wrap in an appropriate unmodifiable view |
| Using mutable keys in `Map.of` | Mutating `equals`/`hashCode` can break lookup rules | Use immutable, stable keys |
| Using `==` or `synchronized` locks on value-based factory instances | Depends on unguaranteed identity | Use `equals` and dedicated synchronization mechanisms |

## 16. Exercises and test scenarios

**Exercise 1.** Predict the output:

```java
List<String> input = new ArrayList<>(List.of("X", "Y"));
List<String> copy = List.copyOf(input);
input.set(0, "Z");
System.out.println(copy.get(0));
```

The output is `X` because `copyOf` does not reflect replacements made to the source list after copying.

**Exercise 2.** Given `List.of("A", "A", "B")`, compare the results of `Set.copyOf(list)` and `Set.of("A", "A", "B")`. The first produces a two-element set; the second throws `IllegalArgumentException`.

**Exercise 3.** Write a constructor accepting `Map<String, List<String>>`. If deep immutability across **both collection levels** is required, `Map.copyOf(input)` is insufficient: copy each nested list with `List.copyOf` before creating an unmodifiable map. Test by mutating a source nested list after construction finishes.

**Exercise 4.** An API needs to keep the order of 20 configuration codes and return data that callers cannot modify. Decide between `List.copyOf` (preserves order, allows duplicates) and a `LinkedHashSet` copy protected by an unmodifiable view (no duplicates, preserves order via that structure). The choice must be driven by **whether duplicates are allowed**.

## 17. API selection checklist in Java 27

1. Does the collection **need to change after creation**? If yes, pick a suitable mutable implementation.
2. Is the data **already in a collection/map** or declared inline? Use `copyOf` for existing sources, `of` for known inline elements/mappings.
3. Are **duplicate** elements allowed? `List` keeps duplicates, `Set` deduplicates; `Set.of` errors on duplicate inputs, `Set.copyOf` does not.
4. Is `null` a valid value? The factories covered here **reject** `null`.
5. Is a **deterministic traversal order** needed? `List.of` and `List.copyOf` preserve order; `Set.of`/`Map.of`/corresponding `copyOf` methods do not guarantee it.
6. Do you need a **snapshot** or a **live view** of the source? `copyOf` ignores subsequent structural source edits; `Collections.unmodifiableXxx` is a view.
7. Are elements/keys/values **mutable**? Consider level-by-level defensive copies and avoid mutable keys.
8. Are you relying on `==`, implementation class names, or `synchronized` on factory collections? Remove those identity assumptions.

**Conclusion:** `List.of`/`Set.of`/`Map.of` are concise choices for fixed data; `copyOf` is convenient for publishing structurally unmodifiable snapshots; `Collections.unmodifiableXxx` remains valuable when a read-only view over externally managed data is desired. Picking the right data type, duplicate policy, ordering, and immutability depth matters far more than reaching for the shortest API.

## 18. Official references

- [Java SE 27 — `List` API: Unmodifiable Lists, `of`, and `copyOf`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html) — ordering, `null`, overloads, and copy contract.
- [Java SE 27 — `Set` API: Unmodifiable Sets, `of`, and `copyOf`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html) — deduplication, arbitrary representative selection, and iteration order.
- [Java SE 27 — `Map` API: `of`, `ofEntries`, `entry`, and `copyOf`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html) — duplicate keys, `null`, unmodifiability, and unguaranteed order.
- [Java SE 27 — `Collections` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Collections.html) — `unmodifiableList`, `unmodifiableSet`, and `unmodifiableMap` as views disallowing modification via the wrapper.
- [Oracle Java Core Libraries Developer Guide — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/26/core/creating-immutable-lists-sets-and-maps.html) — guide to using factories and `copyOf`; guidance on these stable APIs still applies in Java 27.
