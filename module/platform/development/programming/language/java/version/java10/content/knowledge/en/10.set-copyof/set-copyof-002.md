# Removing Elements Equal According to `equals` with `Set.copyOf` (Java 10+)

## 1. Goal and Foundational Rules

`Set.copyOf(Collection<? extends E> coll)` is a factory method added in **Java 10** to create an **unmodifiable** `Set<E>` from the elements of a `Collection`. Because a `Set` represents a collection of elements **with no duplicates under its equality rule**, if the input contains multiple elements considered equal, the resulting set keeps only **one representative element** for each equivalence group.

```java
var source = java.util.List.of("An", "Binh", "An", "Chi", "Binh");
var unique = java.util.Set.copyOf(source);

System.out.println(unique.size());        // 3
System.out.println(unique.contains("An")); // true
```

Do not infer that the iteration order is `An, Binh, Chi`. `Set.copyOf` **does not guarantee iteration order**. If you need to present the result in an easily verifiable way, sort it for display or verify it using `contains`/`size`.

**Very important rule:** The Java API specifies that if the input has duplicate elements, `Set.copyOf` retains **an arbitrary element** from the duplicate group. It **does not guarantee keeping the first or last occurrence**. This is especially important when two objects are distinct instances yet `equals` returns `true`.

After this lesson, you will be able to:

- Define "duplicate" using `equals` and understand the role of `hashCode`.
- Explain the element count after converting a `List` or `Collection` via `Set.copyOf`.
- Distinguish `Set.copyOf` from `Set.of` when encountering duplicates.
- Avoid assumptions about the chosen representative and iteration order.
- Understand the impact of element types, `null`, unmodifiable sets, shallow copies, and mutable objects.
- Choose a deterministic deduplication approach when business rules require "keep the first record", "keep the latest", or "case-insensitive comparison".
- Write tests that do not depend on implementation details not guaranteed by the API.

All core rules presented below still apply in modern Java; the standalone runnable example uses Java 17+.

## 2. What Does `Set.copyOf` Do When the Input Contains Duplicate Elements?

API signature:

```java
static <E> Set<E> copyOf(Collection<? extends E> coll)
```

Suppose the source is a `List`:

```java
var letters = java.util.List.of("A", "B", "A", "C", "B");
var set = java.util.Set.copyOf(letters);
```

Here there are **5 positions in the list**, but only **3 distinct values** under `String.equals`: `"A"`, `"B"`, and `"C"`. Therefore:

```java
System.out.println(set.size() == 3);   // true
System.out.println(set.contains("A")); // true
System.out.println(set.contains("B")); // true
System.out.println(set.contains("C")); // true
```

The resulting `Set` contains each distinct value once. However, **do not print `set` directly and compare it against a fixed-order string**; the iteration order of unmodifiable sets returned by factory methods is unspecified.

### What Is Kept and What Is Discarded?

Logically, given the input:

```text
A, B, A, C, B
│  │  │  │  │
│  │  └──┘  └─ representative of group B (already has a B)
│  └────────── B
└───────────── A

Equivalence classes under equals: {A}, {B}, {C}
Number of elements in the resulting set: 3
```

The diagram illustrates **equality groups**, not the internal algorithm or any guarantee about which position is retained.

`Set.copyOf` does not replace the elements' `equals` method, does not normalize text automatically, does not sort automatically, and does not invent a new comparison criterion.

## 3. `equals`, `==`, and `hashCode`: What Does "Equal" Mean?

### 3.1. `==` Compares Same Reference; `equals` Compares According to the Class Contract

For reference objects:

- `a == b` answers whether two references point to **the exact same object**.
- `a.equals(b)` answers whether two objects are defined by their class as **logically equal**.

Example using `String`:

```java
var a = new String("Java");
var b = new String("Java");

System.out.println(a == b);      // false: two distinct objects
System.out.println(a.equals(b)); // true: equal content
System.out.println(java.util.Set.copyOf(java.util.List.of(a, b)).size()); // 1
```

Do not use `==` to determine duplicates in a set of value objects, unless the class's semantics is strictly identity equality (as in `Object`'s default when `equals` is not overridden).

### 3.2. `hashCode` Must Be Consistent with `equals`

Java requires: if `a.equals(b) == true`, then `a.hashCode() == b.hashCode()`. The converse is not required: two objects with the same hash code may still be unequal.

Many `Set` implementations use a hash table internally. For deduplication and lookups to follow the collection contract properly, an element class must implement `equals` and `hashCode` consistently when custom value comparison is desired.

```java
record ProductKey(String sku) { }

var a = new ProductKey("SKU-01");
var b = new ProductKey("SKU-01");

System.out.println(a.equals(b)); // true
System.out.println(java.util.Set.copyOf(java.util.List.of(a, b)).size()); // 1
```

A `record` generates `equals`/`hashCode` based on its components unless you redefine them; in this example, `sku` is a string, so equality depends on `String.equals`. Records were introduced in Java 16 and are used here in Java 17+ examples.

### 3.3. If `equals` Is Not Overridden

A regular class that simply inherits `Object.equals` effectively compares by **identity**:

```java
class Box {
    final String label;
    Box(String label) { this.label = label; }
}

var first = new Box("same");
var second = new Box("same");
var boxes = java.util.Set.copyOf(java.util.List.of(first, second));

System.out.println(boxes.size()); // 2
```

The two `Box` instances have the same `label` yet remain two distinct objects. `Set.copyOf` does not inspect the `label` field to guess your deduplication intent.

**Assess the business requirement accurately before using the API:** do you want to deduplicate by identifier, email, or all fields? That criterion must be modeled by `equals`/`hashCode` or by an explicit normalization/key-selection step prior to copying.

## 4. An "Arbitrary" Element Is Retained: No Default First-Wins or Last-Wins

Imagine two distinct records:

```java
var first = new Item("ID-01", "source A");
var second = new Item("ID-01", "source B");
```

Suppose `Item.equals` and `hashCode` are **based solely on `id`**; then the two objects are equal even though their `source` information differs. When calling:

```java
var result = java.util.Set.copyOf(java.util.List.of(first, second));
```

`result.size()` is 1. However, the API **does not guarantee** whether the retained element is `first` or `second`.

What can be asserted:

- The two objects are considered duplicates according to `equals`.
- The resulting set holds one representative of that equivalence class.
- The representative may be any one of the duplicate input objects.
- You **must not** rely on whether the source A record or source B record wins.

What is **not guaranteed**:

- "Keep the first element in the list."
- "Keep the last element in the list."
- "Keep the most recent element by timestamp."
- "Always keep the same object across different JVMs or Java releases."
- "Iterate the `Set` in the order of the source `List`."

Observed behavior in one specific JDK release does not replace the API contract. When two objects are equal by key yet differ in secondary data, **choosing the representative must be a separate business step** if that secondary data matters.

## 5. Custom Class Example with `equals` Comparing Only the Key

Modeling an item with an `id` and a `label`:

```java
static final class Item {
    private final String id;
    private final String label;

    Item(String id, String label) {
        this.id = java.util.Objects.requireNonNull(id);
        this.label = java.util.Objects.requireNonNull(label);
    }

    String id() { return id; }
    String label() { return label; }

    @Override
    public boolean equals(Object other) {
        return other instanceof Item item && id.equals(item.id);
    }

    @Override
    public int hashCode() {
        return id.hashCode();
    }
}
```

This is a **nested class inside a Java class** (full program in section 12). Rules:

- Same `id` ⇒ `equals` returns `true`.
- `label` may differ, yet does **not** participate in equality comparison.
- `hashCode` uses the exact same `id` to stay consistent with `equals`.

Test:

```java
var a = new Item("P-1", "version A");
var b = new Item("P-1", "version B");
var c = new Item("P-2", "version C");

var set = java.util.Set.copyOf(java.util.List.of(a, b, c));
System.out.println(a.equals(b)); // true
System.out.println(set.size());   // 2
```

Do not assert that the set will print a specific string, because `Set.copyOf` neither guarantees order nor picks the representative by a "first" rule.

**Validating the representative properly:** if you retrieve the element with `id` equal to `"P-1"`, only assert that it is one of `a` or `b`, not which specific one.

## 6. Comparing `Set.copyOf` with `Set.of` and `Collectors.toUnmodifiableSet`

All three APIs can produce an unmodifiable set, but **duplicate inputs** are handled differently.

| API | Input Data | If Duplicates Exist by `equals` | Can the Set Be Modified? |
| --- | --- | --- | --- |
| `Set.of("A", "B")` | Explicit arguments | Throws `IllegalArgumentException` if duplicates are passed | No |
| `Set.copyOf(collection)` | `Collection<? extends E>` | **Deduplicates; keeps an arbitrary representative** | No |
| `stream.collect(Collectors.toUnmodifiableSet())` | Elements emitted by the stream | Creates a set without duplicates; order/representative unspecified when elements are equal | No |
| `new HashSet<>(collection)` | `Collection<? extends E>` | Set with one element per equivalence class under set rules | **Yes**, this is a mutable set |
| `Collections.unmodifiableSet(backing)` | An existing `Set` | Does not re-deduplicate a list; view of the source set | Not through the view, though the backing set may be modified via an alias |

### 6.1. `Set.of` Fails on Duplicates

```java
try {
    java.util.Set.of("A", "A");
} catch (IllegalArgumentException expected) {
    System.out.println("duplicatesRejected=true");
}
```

`Set.of` is useful when the set of values is written explicitly and **duplicates are mistakes to catch**. It differs from `Set.copyOf`, which intentionally accepts an input collection containing duplicates.

### 6.2. `Set.copyOf` Deduplicates

```java
var input = java.util.List.of("A", "A", "B");
var unique = java.util.Set.copyOf(input);
System.out.println(unique.size()); // 2
```

**Does not throw `IllegalArgumentException` merely for duplicates.** Note that the API can still throw other exceptions when the input violates preconditions, such as `null`.

### 6.3. `Collectors.toUnmodifiableSet` (Since Java 10)

```java
var unique = java.util.stream.Stream.of("A", "B", "A")
        .collect(java.util.stream.Collectors.toUnmodifiableSet());
System.out.println(unique.size()); // 2
```

The collector does not require creating an intermediate `List`. Nor is it a tool for picking "the first element in stream order" when objects are equal yet have different secondary fields.

### 6.4. `HashSet` for Further Modification

```java
var editable = new java.util.HashSet<>(java.util.List.of("A", "A", "B"));
editable.add("C");
System.out.println(editable.size()); // 3
```

If the requirement is a **mutable set**, `Set.copyOf` is not the right choice because its result does not support adding or removing elements.

## 7. `null`: Not a Valid Duplicate Element to Collapse

`Set.copyOf` requires:

- The parameter `coll` must not be `null`.
- Elements in the source collection **must not be `null`**.

If violated, Java throws `NullPointerException`.

```java
var source = new java.util.ArrayList<String>();
source.add("A");
source.add(null);

// java.util.Set.copyOf(source); // Throws NullPointerException
```

Do not treat multiple `null`s as "duplicate elements" and expect `Set.copyOf` to keep one `null`. The factory **does not accept any `null`**.

If the application has a rule to "drop `null` before deduplicating", write that explicitly:

```java
var cleaned = source.stream()
        .filter(java.util.Objects::nonNull)
        .collect(java.util.stream.Collectors.toList());

var unique = java.util.Set.copyOf(cleaned);
```

This is an **illustrative snippet inside a method** with `source` as above. Filtering `null` is a **business decision**, not the default behavior of `Set.copyOf`. On Java 17+, `source.stream().filter(Objects::nonNull).toList()` can also be used as the unmodifiable intermediate collection.

Do not pass `Set.copyOf(null)`; the compiler could face overload resolution if another same-named API exists in scope, though for this static factory call a direct `null` argument is type-compatible and throws `NullPointerException` at runtime.

## 8. `String.equals` Is Case-Sensitive and Whitespace-Sensitive

`Set.copyOf` does not clean data before comparing. Example:

```java
var input = java.util.List.of("Java", "java", " Java ");
var distinct = java.util.Set.copyOf(input);

System.out.println(distinct.size()); // 3
```

Because `String.equals` is case-sensitive and whitespace-sensitive, the three strings above are **not equal**.

If business logic treats them as the same code/keyword, normalize first:

```java
var normalized = input.stream()
        .map(String::strip)
        .map(s -> s.toLowerCase(java.util.Locale.ROOT))
        .toList();

var distinctNormalized = java.util.Set.copyOf(normalized);
System.out.println(distinctNormalized.size()); // 1
```

Using `Locale.ROOT` expresses locale-independent intent when normalizing technical keys. If the data consists of proper names or natural language, case folding and Unicode normalization rules can be more complex; do not apply `toLowerCase` indiscriminately to all kinds of data.

**Important:** normalizing to `"java"` alters the input data used in the output. If you need to keep the original string while deduplicating by a normalized key, you must build a key → representative mapping structure and **define a representative selection policy**.

## 9. When `compareTo` or a Comparator Differs from `equals`

Do not confuse `Set.copyOf`'s equality criterion with `TreeSet`'s ordering criterion.

```java
var a = new java.math.BigDecimal("1.0");
var b = new java.math.BigDecimal("1.00");

System.out.println(a.equals(b));       // false: different scales
System.out.println(a.compareTo(b) == 0); // true: numerically equal
System.out.println(java.util.Set.copyOf(java.util.List.of(a, b)).size()); // 2
```

`BigDecimal.equals` distinguishes both value **and scale**; `compareTo` may consider the two numbers equal in ordering. `Set.copyOf` uses set equality based on `equals`, rather than applying `compareTo` to merge elements.

Conversely, a `TreeSet<BigDecimal>` using natural ordering may treat `a` and `b` as duplicates under `compareTo`, resulting in only one element retained inside the `TreeSet` itself:

```java
var sorted = new java.util.TreeSet<java.math.BigDecimal>();
sorted.add(a);
sorted.add(b);
System.out.println(sorted.size()); // 1
```

When `Set.copyOf(sorted)` is called, the input already contains only one element. That is the result of **inserting into the `TreeSet`**, not `Set.copyOf` switching its duplicate rule to `compareTo`.

**Lesson:** clearly determine whether you want duplicates defined by `equals`, a comparator, a normalized key, or another business rule.

## 10. Structural Snapshot, Not a Deep Copy

`Set.copyOf` creates an **unmodifiable set** containing the elements of the collection at the time of the call. When the **source collection** is modified afterward, the returned set **does not reflect those additions or removals**.

```java
var source = new java.util.ArrayList<String>(
        java.util.List.of("A", "A", "B"));
var frozenSet = java.util.Set.copyOf(source);

source.add("C");
source.remove("A");

System.out.println(source.size());    // 3: [A, B, C]
System.out.println(frozenSet.size()); // 2: still contains A, B
```

This does not mean each **element object** is cloned. `Set.copyOf` is a copy of **membership/references**, not a deep copy of the object graph.

### Mutable Elements Can Still Change

```java
var builder = new StringBuilder("A");
var set = java.util.Set.copyOf(java.util.List.of(builder));

builder.append("B");
System.out.println(set.iterator().next().toString()); // AB
```

The resulting list/set still holds a reference to the same `StringBuilder`; the object's state has changed. With mutable elements whose `equals`/`hashCode` depend on mutable fields, the set can behave inconsistently: do not mutate fields used to determine equality **after** placing an element into the set.

**Specifically:** if a class holds an identifier `id` and `equals`/`hashCode` depend solely on `id`, keep `id` immutable. Changing a display field that does not participate in `equals`/`hashCode` is still observable through the set, but does not create "a new element".

### `Set.copyOf` May Reuse the Input

If the source is already an unmodifiable `Set`, `Set.copyOf` **may return the same instance** instead of creating a new object. This is a permitted optimization, not something to assert with `==`. Java treats these unmodifiable factory collections as *value-based*; do not rely on the result's object identity or synchronize on the result as a program contract.

## 11. Result Has No Guaranteed Iteration Order

`Set.copyOf` preserves **uniqueness**, not the **order contract of a `List`**.

```java
var copy = java.util.Set.copyOf(
        java.util.List.of("B", "A", "C", "A"));
```

Do not test like this:

```java
// Avoid:
assert "[A, B, C]".equals(copy.toString());
```

Because a different iteration order is still completely compliant with the `Set.copyOf` contract.

Test properly according to business properties:

```java
assert copy.size() == 3;
assert copy.containsAll(java.util.Set.of("A", "B", "C"));
```

If deterministic printing order is needed:

```java
System.out.println(new java.util.TreeSet<>(copy)); // [A, B, C]
```

Here `TreeSet` only **sorts for presentation** because `String` has a natural ordering; it does not alter the contents or guaranteed iteration order of `copy` itself.

With custom elements, an appropriate comparator is needed if sorting is desired; do not accidentally drop additional elements when a comparator treats two objects that differ under `equals` as equivalent.

## 12. Standalone Java 17+ Program

Create the file **`SetCopyOfEqualityDemo.java`**:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public class SetCopyOfEqualityDemo {
    static final class Item {
        private final String id;
        private final String label;

        Item(String id, String label) {
            this.id = Objects.requireNonNull(id);
            this.label = Objects.requireNonNull(label);
        }

        String id() {
            return id;
        }

        String label() {
            return label;
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof Item item && id.equals(item.id);
        }

        @Override
        public int hashCode() {
            return id.hashCode();
        }
    }

    public static void main(String[] args) {
        var input = List.of("red", "blue", "red", "green", "blue");
        var distinct = Set.copyOf(input);
        System.out.println("inputSize=" + input.size());
        System.out.println("distinctSize=" + distinct.size());
        System.out.println("containsRed=" + distinct.contains("red"));
        System.out.println("sorted=" + new TreeSet<>(distinct));

        var source = new ArrayList<String>(
                List.of("A", "A", "B"));
        var snapshot = Set.copyOf(source);
        source.add("C");
        System.out.println("sourceSize=" + source.size());
        System.out.println("snapshotSize=" + snapshot.size());

        var first = new Item("K-1", "origin-A");
        var second = new Item("K-1", "origin-B");
        var third = new Item("K-2", "origin-C");
        var items = Set.copyOf(List.of(first, second, third));
        var representative = items.stream()
                .filter(item -> item.id().equals("K-1"))
                .findFirst()
                .orElseThrow();

        System.out.println("equalItems=" + first.equals(second));
        System.out.println("itemsSize=" + items.size());
        System.out.println("representativeFromInput="
                + (representative == first || representative == second));
        System.out.println("representativeId=" + representative.id());
        System.out.println("containsEquivalent="
                + items.contains(new Item("K-1", "other label")));

        var differentCase = Set.copyOf(List.of("Java", "java", " Java "));
        var normalized = Set.copyOf(
                List.of("Java", "java", " Java ").stream()
                        .map(String::strip)
                        .map(s -> s.toLowerCase(Locale.ROOT))
                        .toList());
        System.out.println("differentCaseSize=" + differentCase.size());
        System.out.println("normalizedSize=" + normalized.size());

        var decimalA = new BigDecimal("1.0");
        var decimalB = new BigDecimal("1.00");
        System.out.println("bigDecimalEquals=" + decimalA.equals(decimalB));
        System.out.println("bigDecimalCompareEqual="
                + (decimalA.compareTo(decimalB) == 0));
        System.out.println("bigDecimalSetSize="
                + Set.copyOf(List.of(decimalA, decimalB)).size());

        try {
            Set.of("x", "x");
        } catch (IllegalArgumentException expected) {
            System.out.println("setOfRejectsDuplicates=true");
        }

        try {
            Set.copyOf(java.util.Arrays.asList("x", null));
        } catch (NullPointerException expected) {
            System.out.println("copyOfRejectsNull=true");
        }

        try {
            distinct.add("yellow");
        } catch (UnsupportedOperationException expected) {
            System.out.println("unmodifiable=true");
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 -encoding UTF-8 SetCopyOfEqualityDemo.java
java SetCopyOfEqualityDemo
```

**Exact stdout:**

```text
inputSize=5
distinctSize=3
containsRed=true
sorted=[blue, green, red]
sourceSize=4
snapshotSize=2
equalItems=true
itemsSize=2
representativeFromInput=true
representativeId=K-1
containsEquivalent=true
differentCaseSize=3
normalizedSize=1
bigDecimalEquals=false
bigDecimalCompareEqual=true
bigDecimalSetSize=2
setOfRejectsDuplicates=true
copyOfRejectsNull=true
unmodifiable=true
```

### Why Is the Stdout Reliable?

1. `distinct.size()` and `contains` measure uniqueness accurately without depending on set order.
2. `new TreeSet<>(distinct)` establishes `String` natural ordering **for printing only**.
3. `source` changes its element count after copying, while `snapshot` keeps the members present at copy time.
4. Two `Item` instances share the same `id`, so only one `K-1` representative exists. The test checks only that `representative` is **one of the two original objects**, without asserting `first` or `second`.
5. `Item.equals`/`hashCode` are consistent by `id`, so `items.contains(new Item("K-1", "..."))` is valid.
6. `String.equals` distinguishes case and whitespace; after normalization, three values become one.
7. `BigDecimal.equals` differs from `compareTo` on scale, illustrating the difference between equality and ordering comparison.
8. The `catch` blocks confirm the exceptions from `Set.of` (duplicate arguments), `Set.copyOf` (`null`), and forbidding modifications to the resulting set.

The program **does not directly print a representative that has differing labels**, nor does it rely on the unspecified iteration order of `Set.copyOf`.

## 13. How to Choose a Representative Element by an Explicit Policy?

`Set.copyOf` fits when **any equal elements are interchangeable** in business meaning, or you only care about the count/set of distinct values. If records share a key yet differ in secondary data, **determine the representative first**, then create the unmodifiable set.

### 13.1. Keep the First Occurrence by Key

```java
var byId = new java.util.LinkedHashMap<String, Item>();

for (var item : inputItems) {
    byId.putIfAbsent(item.id(), item);
}

var firstById = java.util.Set.copyOf(byId.values());
```

This is an **illustrative snippet inside a method**, assuming `inputItems` is a `List<Item>` and the `Item` class is already defined. `putIfAbsent` does not replace an existing value for the same key, so the map keeps **the first record for each id** provided values are non-`null`. `LinkedHashMap` can preserve insertion order **when iterating the map**, but once converted to `Set.copyOf`, **the order of the resulting Set is not guaranteed**.

**An important detail:** if `Item.equals` distinguishes fields other than `id`, `Set.copyOf(byId.values())` could still merge other `equals`-equal objects outside the key groups. Ensure `equals` matches the intent, or keep the data in a map/snapshot with an appropriate structure.

### 13.2. Keep the Last Occurrence by Key

```java
var byId = new java.util.LinkedHashMap<String, Item>();

for (var item : inputItems) {
    byId.put(item.id(), item);
}

var lastById = java.util.Set.copyOf(byId.values());
```

Each `put` for an existing key replaces the value with the last object encountered. `LinkedHashMap`'s default iteration order remains the order of first key insertion unless access-order is configured; that **does not** establish an order guarantee for `lastById`.

### 13.3. Keep the "Most Recent" by Timestamp

If the business rule is "select the record with the greatest `updatedAt`", do not equate it with "last iterated element" or with `Set.copyOf`'s arbitrary representative behavior. Use a reducer or selection logic based on `updatedAt`, specify tie-breaking when timestamps are equal, and then convert the selected result to an unmodifiable structure if needed.

For instance, when retaining by `id` and timestamp, a `Map<Id, Entity>` is often a better data model than a `Set<Entity>` whose `equals` relies solely on `id`.

## 14. Error-Prone Scenarios in Real Projects

### Mistake A: Assuming `Set.copyOf` Always Keeps the First Element

```java
var first = new Item("42", "old");
var latest = new Item("42", "new");
var set = Set.copyOf(List.of(first, latest));

// Do not assume the remaining element has label "old" or "new".
```

**Fix:** pick the representative using an explicit rule (such as `putIfAbsent`/`put` or timestamp comparison) before creating the set.

### Mistake B: Assuming `Set.copyOf` Preserves Order Too

```java
var set = Set.copyOf(List.of("B", "A", "C"));
```

**Does not** guarantee iteration in `B, A, C` order. If preserving encounter order while deduplicating is required:

```java
var ordered = new java.util.LinkedHashSet<>(List.of("B", "A", "C", "A"));
System.out.println(ordered); // [B, A, C] in insertion order
```

`LinkedHashSet` is a **mutable set**. If you need to return an API result that cannot be modified by the caller while preserving iteration order, consider wrapping with `Collections.unmodifiableSet(new LinkedHashSet<>(...))` while ensuring no reference to the backing set leaks; this design choice differs from the `Set.copyOf` contract.

### Mistake C: Overriding `equals` Only, Forgetting `hashCode`

If two objects are equal by `equals` yet have different `hashCode` values, the class violates the Java contract; hash-based sets may fail to deduplicate or look up elements as expected.

**Fix:** define both `equals` and `hashCode` over the same set of immutable fields.

### Mistake D: Using Objects with a Mutable Key as Elements

```java
// If MutableItem.equals/hashCode depends on mutableId:
var set = Set.copyOf(items);
// Elsewhere, mutableId of an item is changed.
```

It is no longer safe to rely on `contains` and element distinctness as when the set was created. **Fix:** stabilize the key, use immutable objects, or take a dedicated snapshot.

### Mistake E: Ignoring `null`

```java
var input = new java.util.ArrayList<String>();
input.add("A");
input.add(null);
// Set.copyOf(input); // Throws NullPointerException
```

**Fix:** define the policy for `null` data, filter it, or report an explicit error before calling.

### Mistake F: Comparing Two Strings with `==` to Predict Duplicates

```java
var a = new String("A");
var b = new String("A");
System.out.println(a == b);      // false
System.out.println(a.equals(b)); // true
```

`Set.copyOf(List.of(a,b))` still has one element. **Fix:** examine `equals`/`hashCode` for the element type.

### Mistake G: Thinking Returning an Unmodifiable Set Means Deep Immutability

```java
var builder = new StringBuilder("A");
var set = Set.copyOf(List.of(builder));
builder.append("B"); // The same referenced object inside the set has changed state
```

**Fix:** convert elements to an immutable form before creating the set if a durable value snapshot is required.

## 15. Review Checklist and Testing Strategy

When seeing `Set.copyOf(collection)` in a code review:

1. **What collection type is the source?** A `List` can contain duplicates; a source `Set` already enforces uniqueness under its own policy.
2. **What is the duplicate criterion?** Inspect `equals` and `hashCode` on the element type, including `String`, `BigDecimal`, or custom records/classes.
3. **Are elements in the same group truly interchangeable?** If secondary fields differ importantly, choose the representative beforehand.
4. **Is iteration order required?** If yes, `Set.copyOf` does not guarantee order; use an appropriate structure.
5. **Can `null` appear?** The API does not accept `null` as the source or as an element.
6. **Does the caller expect to modify the set?** `Set.copyOf` returns an unmodifiable set, not a mutable `HashSet`.
7. **Is the difference from `Set.of` understood?** `Set.of` rejects duplicates with `IllegalArgumentException`; `copyOf` accepts and deduplicates them.
8. **Do elements have mutable state?** If fields participating in `equals`/`hashCode` change, membership/lookups can become unstable.
9. **Are tests asserting `set.toString()` or iterator order?** Do not do so when not guaranteed by the contract.
10. **Does downstream code rely on an arbitrary representative?** If it reads `label`, timestamp, or secondary fields of the retained element, model the representative policy explicitly.
11. **Have generic types been checked?** `var unique = Set.copyOf(List.of("A","B"));` infers `Set<String>`. With insufficiently typed generic sources, verify the inferred type at the initializer.
12. **Are boundary cases tested?** Empty set, single element, multiple duplicates, two objects equal by `equals` yet differing in identity/secondary fields, `null`, and source modification after copying.

### Testing Better Than Order-Based Tests

```java
var actual = Set.copyOf(List.of("A", "B", "A"));

assert actual.size() == 2;
assert actual.contains("A");
assert actual.contains("B");
assert actual.equals(Set.of("A", "B"));
```

When testing two distinct instances that are equal by `id`, assert `actual.size()` and `contains(new Item(id, ...))`; **do not assert that the first element was retained**.

## 16. Self-Check Exercises

Each question describes an independent case.

**Question 1.** How many elements does `Set.copyOf(List.of("A", "B", "A"))` have? Does it throw `IllegalArgumentException`?

**Question 2.** If replaced with `Set.of("A", "B", "A")`, what happens?

**Question 3.** Are two separate `new String("Java")` instances considered duplicates in `Set.copyOf`? Why?

**Question 4.** A `User` class has two fields `id` and `name`, while `equals`/`hashCode` rely only on `id`. Two `User` objects have the same `id` and different names: which name does `Set.copyOf(List.of(user1,user2))` keep?

**Question 5.** How many elements does `Set.copyOf(List.of("Java","java"))` have? What is needed to merge them case-insensitively?

**Question 6.** Given `BigDecimal("1.0")` and `BigDecimal("1.00")`, why can `Set.copyOf` produce 2 elements while a `TreeSet` using natural ordering produces 1?

**Question 7.** Is `Set.copyOf` allowed to accept a `List` containing `null` and silently drop `null`?

**Question 8.** When a source `ArrayList` is modified after `Set.copyOf`, does the resulting `Set` receive the new element?

**Question 9.** If an element object mutates a field participating in `equals`/`hashCode` after the set is created, is that safe?

**Question 10.** Why is using `Set.copyOf` to select "the first record for each ID" insufficient?

**Answers:**

1. It has **2** elements; it **does not** throw an error for duplicates. The set contains `A` and `B` with no guaranteed iteration order.
2. `Set.of` throws `IllegalArgumentException` due to duplicate values.
3. Yes, because `String.equals` compares contents even when the two objects do not share identity.
4. Neither `user1` nor `user2` is guaranteed; the representative of the duplicate group is **arbitrary** under the `copyOf` contract.
5. It has **2** elements; you must normalize the key, e.g., `strip` and `toLowerCase(Locale.ROOT)` according to business rules.
6. `BigDecimal.equals` considers scale, whereas `compareTo` can consider them equal in numeric value. `Set.copyOf` is based on `equals`, while `TreeSet` is based on ordering/comparator.
7. No. `Set.copyOf` throws `NullPointerException` when the input contains `null`.
8. No; the set holds the members present at the time of copying. However, mutable element objects can still change state through aliases.
9. It should not be done; it can break membership and lookup assumptions. Keep identifying fields immutable.
10. Because `Set.copyOf` does not guarantee retaining the first element. You must choose the representative explicitly, for example via `LinkedHashMap.putIfAbsent`.

## 17. Takeaways and Official Sources

- **`Set.copyOf(Collection)`** creates an unmodifiable set from a collection, added in **Java 10**.
- If there are elements **equal according to `equals`**, only one representative is kept; **the representative is arbitrary**, with neither first nor last guaranteed.
- **Consistent `equals`/`hashCode`** is the foundation for a set to identify duplicates correctly per contract.
- **`Set.of` differs from `Set.copyOf`:** `of` rejects duplicate elements with `IllegalArgumentException`, whereas `copyOf` deduplicates them.
- **No `null`, unmodifiable, no guaranteed iteration order** are key constraints.
- `Set.copyOf` protects set membership from structural modifications to the source collection, but **does not deep-copy mutable elements**.
- If business logic requires "first-wins", "last-wins", or "latest", **select the representative beforehand** using an explicit policy.

Current references:

1. [Java SE 26 – `java.util.Set.copyOf`, `Set.of`, and Unmodifiable Sets](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Set.html#copyOf(java.util.Collection)): specifies deduplication, arbitrary representative selection, `null`, iteration order, and unmodifiable status.
2. [Dev.java – Collections Factory Methods: Getting an Unmodifiable Copy of a Collection](https://dev.java/learn/api/collections-and-streams/collections-framework/factory-methods/): official Java learning documentation on `Set.copyOf` since Java 10.
3. [Java SE 26 – `Object.equals` and `hashCode`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Object.html): equality and hash contracts.
4. [Java SE 26 – `BigDecimal.equals` and `compareTo`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigDecimal.html): the case of two numbers with the same value but different scales.
5. [Java SE 26 – `java.util.Set`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Set.html): set characteristics and uniqueness rules under `equals`.
