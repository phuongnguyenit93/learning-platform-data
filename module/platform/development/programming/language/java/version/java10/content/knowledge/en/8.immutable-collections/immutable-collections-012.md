# Criteria for Choosing Mutable vs. Read-Only Structures in Java

> **Java 10 Context — Read-Only Collections.** This lesson focuses on design decisions: when to use a modifiable/mutable collection, when to expose an unmodifiable collection, and when an independent snapshot from the original data is needed. The `List.copyOf`, `Set.copyOf`, `Map.copyOf`, and `Collectors.toUnmodifiable*` APIs were added in Java 10; they remain useful on modern vendor-supported JDKs. This lesson does not require installing JDK 10 or using deprecated features.

## 1. Objectives

After this lesson, you can:

1. Distinguish between **modifiable collections**, **unmodifiable snapshots**, and **unmodifiable views**.
2. Choose `ArrayList`, `HashSet`/`LinkedHashSet`, and `HashMap`/`LinkedHashMap` when data needs updating; choose Java 10 `copyOf` or `toUnmodifiable*` APIs when publishing read-only results.
3. Evaluate practical criteria: who owns the data, whether items are added/removed/modified after creation, whether it is shared with callers, and whether snapshots, nulls, duplicates, ordering, and concurrency are involved.
4. Accurately explain why **disallowing structural modification** is not synonymous with **deep immutability** or **thread safety**.
5. Run a Java program to compare choices and avoid common API design mistakes.

## 2. Terminology: Three Commonly Confused Forms

| Form | Example | Can it be modified via the returned reference? | Does it reflect structural changes in the source? |
| --- | --- | --- | --- |
| **Modifiable** collection | `new ArrayList<>()`, `new HashMap<>()` | **Yes**, via `add/remove/set/put` when supported | That collection itself changes if the caller has permission to operate on it. |
| Unmodifiable **snapshot** | `List.copyOf(source)`, `Map.copyOf(source)` | **No**, structural modification operations throw `UnsupportedOperationException` | **No** for additions/removals/replacements of elements or entries in the source after copying. |
| Unmodifiable **view** | `Collections.unmodifiableList(source)` | **Not through the view** | **Yes**: edits made on the original list can show up in the view. |

**"Read-only" is a description of usage, not the name of a separate interface in the Java Collections Framework.** A type declaration `List<String>` does not guarantee whether an instance is modifiable or not: both `ArrayList<String>` and the result of `List.copyOf(...)` are `List<String>`. You must examine **the API contract**, how the data was created, and reference ownership.

Example:

```java
// Illustrative snippet inside a method:
var source = new java.util.ArrayList<>(java.util.List.of("A", "B"));
var view = java.util.Collections.unmodifiableList(source);
var snapshot = java.util.List.copyOf(source);
source.add("C");

System.out.println(view);     // [A, B, C]
System.out.println(snapshot); // [A, B]
```

Both `view.add("D")` and `snapshot.add("D")` throw `UnsupportedOperationException`, yet their semantics with respect to changes in the source differ. The fact that you **cannot call `add` on the view** does not stop someone still holding the `source` reference from modifying it.

A `final List<String> x` variable only forbids **reassigning the variable `x`**, not `x.add(...)` if the target object is an `ArrayList`. Similarly, `var` only performs local type inference; it does not determine whether a collection is modifiable.

## 3. Decision Table: Choosing by Business Need

| Scenario / criterion | Typical choice | Why |
| --- | --- | --- |
| Building a list and repeatedly adding/removing/editing elements in an algorithm | `ArrayList<E>` | Direct updates are convenient; no need to allocate copies after every step. |
| Needing a deduplicated set that still needs additions/removals | `HashSet<E>`; `LinkedHashSet<E>` when insertion order must be kept | Pick the structure matching desired semantics and order. |
| Key-based lookup with mutable contents | `HashMap<K,V>`; `LinkedHashMap<K,V>` when insertion order is needed | `put/remove/compute` support updates. |
| Small constant set determined directly when writing code | `List.of(...)`, `Set.of(...)`, `Map.of(...)` | Directly creates unmodifiable collections; these factories have existed since **Java 9** and remain usable. |
| Receiving a modifiable collection and needing to preserve its state at receipt/handoff | `List.copyOf(source)`, `Set.copyOf(source)`, `Map.copyOf(source)` | Creates an unmodifiable structural snapshot per Java 10 contract. |
| Data is `filter/map`ped through a Stream and the result must not be modified | `Collectors.toUnmodifiableList/Set/Map` | Collects results directly into an unmodifiable collection; Java 10. |
| Stream needs to return a **modifiable** result with a specific collection type | `Collectors.toCollection(ArrayList::new)` or collector with an appropriate supplier | Explicitly specifies mutability and implementation. |
| Deliberately wanting readers to see changes in a collection owned elsewhere | `Collections.unmodifiableList(source)` | This is a **live view**; must document lifetime, source write authority, and caller interaction. |
| Fetching data from an external API and returning it to multiple components | `copyOf` snapshot after validation/normalization | Prevents callers and the source owner from altering the published structure. |
| Many consecutive updates, occasionally publishing a read-only version | Mutable internal data + `copyOf` at publication milestones | Avoids copying the entire collection after every small `add`. |

**Quick decision question:** Must the data change **after** being returned to another party? If not, prefer publishing an unmodifiable snapshot. If yes, determine **who** may modify it, whether changes must reflect to readers immediately, and how synchronization is designed. Do not let an accidental view turn into an unintended two-way update contract.

## 4. Criterion 1 — Ownership and API Boundaries

### 4.1. Build Mutable Internally, Return Snapshot Externally

A service may need a mutable list during computation:

```java
// Example inside a method:
var working = new java.util.ArrayList<String>();
working.add("alpha");
working.add("beta");
return java.util.List.copyOf(working);
```

This is a common pattern at **API boundaries**: the builder code retains write access to working data; callers receive only an unmodifiable version. If `working` changes later, the already-returned `List.copyOf(working)` stays structurally unchanged. This is especially useful when data arrives via constructor parameters, setter parameters, or collections returned from methods.

Complete **design** example class (standalone in its own file once matching imports are included):

```java
import java.util.Collection;
import java.util.List;

public final class TagCatalog {
    private final List<String> tags;

    public TagCatalog(Collection<String> suppliedTags) {
        this.tags = List.copyOf(suppliedTags);
    }

    public List<String> tags() {
        return tags;
    }
}
```

The constructor takes a structural snapshot so callers cannot mutate the catalog data with `suppliedTags.add(...)` after construction. The getter returns the unmodifiable collection without needing to copy again on every call if the state is already contractually immutable.

**Note:** `List.copyOf` may reuse the source instance if the source is already a suitable unmodifiable list. Do not rely on `==` or the returned object's identity. The contract to rely on is **values and unmodifiable behavior**, not "every call creates a new object."

### 4.2. When to Use a Live View?

`Collections.unmodifiableList(backing)` is useful when the design **intentionally** lets one party observe edits performed by the owner:

```java
var backing = new java.util.ArrayList<>(java.util.List.of("A"));
var liveView = java.util.Collections.unmodifiableList(backing);
backing.add("B");
System.out.println(liveView); // [A, B]
```

Callers cannot modify via `liveView`, yet see changes to `backing`. This is a **live data observation contract**, distinct from "freezing data at publication time." It also requires explicit handling when the source is being modified while multiple threads read. Do not use a live view expecting an independent snapshot.

A conceptually equivalent option on older JDKs is `Collections.unmodifiableList(new ArrayList<>(source))`: a mutable copy is made first and then wrapped in an unmodifiable view. On modern JDKs, `List.copyOf(source)` expresses a snapshot directly, concisely, and more clearly **when data contains no null**.

## 5. Criterion 2 — Data Structure: `List`, `Set`, or `Map`?

Do not decide based on the name "read-only" before knowing what the structure needs to represent.

### 5.1. `List`: Ordering Needed and Duplicates Allowed

`List` fits when data has positional order, `get(index)`, or can contain multiple equal values. `List.copyOf(source)` preserves **the source collection's iteration order** at copy time. `Collectors.toUnmodifiableList()` preserves encounter order if the Stream has an encounter order.

```java
var ordered = java.util.List.copyOf(
        java.util.List.of("A", "B", "A"));
System.out.println(ordered); // [A, B, A]
```

Use `new ArrayList<>(source)` if callers need to edit their own list; use `List.copyOf` if callers should only read.

### 5.2. `Set`: Uniqueness Needed, Do Not Rely on Unguaranteed Order

`Set.copyOf(source)` creates an unmodifiable set, removing duplicate elements under `equals`. If the source has equal elements, do not rely on the identity of which element is kept; likewise **do not rely on the iteration order** of `Set.copyOf`/`Set.of` results.

```java
var distinct = java.util.Set.copyOf(java.util.List.of("A", "B", "A"));
System.out.println(distinct.size());      // 2
System.out.println(distinct.contains("A")); // true
```

If the result must be iterated in a deterministic order, consider a mutable `LinkedHashSet` while updates are still needed; or represent a deduplicated list with an explicit order, then create `List.copyOf` when publishing. An unmodifiable set should not stand in for a business-ordered list.

### 5.3. `Map`: Key → Value Mappings Needed

`Map.copyOf(source)` captures unmodifiable entries. Both keys and values must be non-`null`. Do not write tests relying on the iteration order of maps created from `Map.copyOf` or `Map.of`; check with `get(key)` or `containsKey(key)` instead.

```java
var source = new java.util.HashMap<String, Integer>();
source.put("A", 1);
var snapshot = java.util.Map.copyOf(source);
source.put("A", 7);
System.out.println(snapshot.get("A")); // 1
```

Choose a mutable `HashMap` when business logic requires updates. If ordering is part of the public contract, choose a data type or operation expressing that requirement instead of assuming `Map.copyOf` preserves order.

## 6. Criterion 3 — Processing a Stream: Mutable or Unmodifiable?

Since Java 10, the collectors `Collectors.toUnmodifiableList()`, `toUnmodifiableSet()`, and `toUnmodifiableMap(...)` collect data flowing through a Stream into unmodifiable results.

```java
var cleanCodes = java.util.List.of(" A ", "B", " A ").stream()
        .map(String::trim)
        .collect(java.util.stream.Collectors.toUnmodifiableList());
// cleanCodes is an unmodifiable List<String>: [A, B, A].
```

This is a reasonable choice when a pipeline produces a **final result** to hand to callers. For a list where adding/removing continues afterward, choose:

```java
var editable = java.util.List.of("A", "B").stream()
        .collect(java.util.stream.Collectors.toCollection(java.util.ArrayList::new));
editable.add("C"); // Valid; editable can be modified.
```

**Do not assume `Collectors.toList()` always creates an `ArrayList` or always allows modification.** The Javadoc of `Collectors.toList()` makes no guarantee on the type, mutability, serializability, or thread safety of the result. When **mutable** behavior is mandatory, state the supplier explicitly with `toCollection(ArrayList::new)`.

`Stream.toList()` is an API added **after Java 10** that also yields an unmodifiable result, yet has its own contract. Do not equate it with `Collectors.toUnmodifiableList()` in null checks or when noting "added in Java 10." For Java 10 knowledge exercises, use the `toUnmodifiable*` family accurately.

### 6.1. Duplicate Keys When Collecting a Map

`Collectors.toUnmodifiableMap(keyMapper, valueMapper)` **throws `IllegalStateException`** if two elements produce the same key. When duplicate keys are an allowed scenario, use the overload with a merge function:

```java
var counts = java.util.List.of("A", "B", "A").stream()
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
                code -> code,
                code -> 1,
                Integer::sum));
System.out.println(counts.get("A")); // 2
```

Here `Integer::sum` is an explicit merge rule: two records with the same key `A` have their occurrence counts summed. Do not arbitrarily merge if business logic requires throwing an error on duplicate keys.

## 7. Criterion 4 — `null`, Duplicates, and Errors at Data Boundaries

### 7.1. Java 10 Factory/Copy Methods Reject `null`

`List.copyOf` and `Set.copyOf` reject `null` elements. `Map.copyOf` rejects `null` keys or values. `Collectors.toUnmodifiable*` likewise reject `null` elements or keys/values, respectively. The typical error is `NullPointerException` during result creation.

```java
var nullable = new java.util.ArrayList<String>();
nullable.add(null);
java.util.List.copyOf(nullable); // Throws NullPointerException.
```

`ArrayList` can contain `null`. `Collections.unmodifiableList(nullable)` also reflects nulls present in the source, yet choosing such a view **does not solve the missing-data problem**. Under modern contracts, explicitly decide whether null is valid, and normalize, filter, or represent it differently before creating the published collection.

### 7.2. Duplicates Differ Across `List`, `Set`, and `Map`

| Duplicate source | Creation method | Result |
| --- | --- | --- |
| `List.of("A","A")` | `List.copyOf(...)` | Keeps both elements in order `["A","A"]`. |
| `List.of("A","A")` | `Set.copyOf(...)` | Keeps only one distinct value. |
| Stream with two `A` keys | `toUnmodifiableMap(k, v)` | `IllegalStateException` if merge function is omitted. |
| Stream with two `A` keys | `toUnmodifiableMap(k, v, Integer::sum)` | Merges according to the specified rule. |

Choose based on **data semantics**, not because one API is a few characters shorter. An order-item list may need to keep duplicate entries, a permission set typically requires uniqueness, and a summary map needs an explicit key-merging rule.

## 8. Criterion 5 — Shallow Immutability, Element Objects, and Thread Safety

### 8.1. Unmodifiable Is Not Deeply Immutable

`List.copyOf` holds references to **the elements** in the source. If an element has mutable state, changes to its state can still be observed through the list:

```java
var builder = new StringBuilder("v1");
var snapshot = java.util.List.copyOf(java.util.List.of(builder));
builder.append("-v2");
System.out.println(snapshot.get(0)); // v1-v2
```

You cannot call `snapshot.set(0, ...)` or `snapshot.add(...)`, yet the original `StringBuilder` can still change. Therefore:

- When element data consists of immutable values like `String`, `Integer`, or immutably designed domain objects, a snapshot easily serves as a stable value.
- When elements are `StringBuilder`, arrays, beans with setters, or nested collections, **copy/freeze elements per business rules** before placing them into the snapshot if deep immutability is required.
- A `record` (when used on newer JDKs) only has final component references; if it holds mutable arrays or collections, it **does not automatically guarantee deep immutability**. Decide on defensive copying in constructors/accessors appropriately.

### 8.2. "Read-Only" Is Not Automatically Thread-Safe

A `Collections.unmodifiableList(mutableBacking)` does not prevent another thread from mutating `mutableBacking`, and thus does not resolve race conditions or iteration consistency. An unmodifiable collection containing mutable elements does not automatically ensure safe access to element contents either.

An unmodifiable snapshot with immutable elements, **safely published** across threads, is generally easier to use as read-only state. However, appropriate publication/synchronization/`happens-before` mechanisms must be designed if data is constructed or swapped across threads. Merely adding `copyOf` does not fix all concurrency issues.

### 8.3. "Read-Only" Does Not Guarantee Data Security Either

If a caller still holds a reference to a mutable source or to an element object with setters, an unmodifiable view cannot revoke write access through those references. To protect business invariants, proper encapsulation and explicit ownership policies are required—not just wrapping externally.

## 9. Criterion 6 — Update, Copy, and Memory Costs

Mutable collections are designed for repeated changes. If business logic performs 1,000 `add` calls, do not create a `List.copyOf` after **every** addition unless that is an explicit versioning requirement. Copying carries cost proportional to data volume; continuously updating via copies can waste time and memory needlessly.

A clearer pattern:

```java
var working = new java.util.ArrayList<String>();
for (var i = 0; i < 1000; i++) {
    working.add("id-" + i);
}
var published = java.util.List.copyOf(working);
```

This is the **build mutable → publish unmodifiable** pattern. Unmodifiable collections created by modern factories can save structural overhead and help avoid accidental edits, yet never claim they are universally smaller or faster in every case: efficiency depends on size, access pattern, element types, and JDK implementation. Optimize only based on profiling/benchmarks when needed.

If the recipient must perform their own modifications without affecting the source owner, hand them a **mutable copy** such as `new ArrayList<>(source)`; do not return a view only for them to unexpectedly hit `UnsupportedOperationException`. Conversely, if the contract returns read-only data, do not create a mutable copy and encourage callers to mutate it themselves.

## 10. Complete Lab: Three List Types, Map Snapshot, Collectors, and Common Errors

### 10.1. Preparation

Use a **currently vendor-supported and patched JDK distribution** (e.g., JDK 21 or 25 LTS if suited to project policy). The lab's core APIs have existed since Java 10; installing JDK 10 is unnecessary.

```bash
java -version
javac -version
```

Create the file **`CollectionChoiceLab.java`** with the complete code below:

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

public class CollectionChoiceLab {
    // Application receives external data and publishes a read-only snapshot.
    static final class Tags {
        private final List<String> values;

        Tags(Collection<String> source) {
            values = List.copyOf(source);
        }

        List<String> readOnly() {
            return values;
        }
    }

    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("alpha", "beta"));
        var editableCopy = new ArrayList<>(source);
        var view = Collections.unmodifiableList(source);
        var snapshot = List.copyOf(source);

        source.add("gamma");
        editableCopy.add("local");

        System.out.println("source: " + source);
        System.out.println("editable copy: " + editableCopy);
        System.out.println("view: " + view);
        System.out.println("snapshot: " + snapshot);

        try {
            snapshot.add("blocked");
        } catch (UnsupportedOperationException ex) {
            System.out.println("snapshot add: blocked");
        }

        var owner = new Tags(source);
        source.add("delta");
        System.out.println("owner: " + owner.readOnly());

        var normalized = List.of(" A ", "B", " A ").stream()
                .map(String::trim)
                .collect(Collectors.toUnmodifiableList());
        System.out.println("normalized list: " + normalized);

        var distinct = Set.copyOf(normalized);
        System.out.println("distinct: size=" + distinct.size()
                + ", hasA=" + distinct.contains("A"));

        var counts = normalized.stream()
                .collect(Collectors.toUnmodifiableMap(
                        s -> s, s -> 1, Integer::sum));
        System.out.println("count A: " + counts.get("A"));

        try {
            normalized.stream()
                    .collect(Collectors.toUnmodifiableMap(
                            s -> s, String::length));
        } catch (IllegalStateException ex) {
            System.out.println("duplicate map key: blocked");
        }

        var scores = new LinkedHashMap<String, Integer>();
        scores.put("A", 1);
        var scoresSnapshot = Map.copyOf(scores);
        scores.put("A", 7);
        System.out.println("score source/snapshot: "
                + scores.get("A") + "/" + scoresSnapshot.get("A"));

        var builder = new StringBuilder("v1");
        var shallow = List.copyOf(List.of(builder));
        builder.append("-v2");
        System.out.println("mutable element: " + shallow.get(0));

        var withNull = new ArrayList<String>();
        withNull.add(null);
        try {
            List.copyOf(withNull);
        } catch (NullPointerException ex) {
            System.out.println("null in copyOf: blocked");
        }
    }
}
```

Compile and run from the directory containing the file:

```bash
javac CollectionChoiceLab.java
java CollectionChoiceLab
```

### 10.2. Exact Output

```text
source: [alpha, beta, gamma]
editable copy: [alpha, beta, local]
view: [alpha, beta, gamma]
snapshot: [alpha, beta]
snapshot add: blocked
owner: [alpha, beta, gamma]
normalized list: [A, B, A]
distinct: size=2, hasA=true
count A: 2
duplicate map key: blocked
score source/snapshot: 7/1
mutable element: v1-v2
null in copyOf: blocked
```

The program deliberately **does not print the entire Set or Map** whose iteration order is not guaranteed by the API contract. It only checks `size`, `contains`, or `get(key)`, so output is deterministic across suitable JDKs.

### 10.3. Output Explanation by Decision

**Step A — source and mutable copy:** `source` initially holds `alpha, beta`. `editableCopy` is a mutable copy structurally decoupled from the source. Adding `gamma` to the source does not update the copy; adding `local` to the copy does not update the source. Hence the two printed lines differ.

**Step B — view and snapshot:** `view` wraps `source`, reflecting `gamma` after the source was modified. `snapshot` keeps the original two elements. Calling `snapshot.add` throws `UnsupportedOperationException`; the catch prints a fixed message without depending on JVM stack traces.

**Step C — API encapsulation:** `new Tags(source)` happens after `gamma` was added to the source, yet before `delta` was added. The constructor calls `List.copyOf`, so `owner.readOnly()` only contains `alpha, beta, gamma`. This illustrates the rule of **copying upon receiving data**.

**Step D — Stream and duplicates:** `normalized` is `[A, B, A]`, keeping duplicates and encounter order. `Set.copyOf(normalized)` has two distinct values; `contains("A")` is true. `Collectors.toUnmodifiableMap(..., Integer::sum)` counts `A` twice, returning `2`. Without a merge function, two `A` keys cause `IllegalStateException`.

**Step E — Map snapshot:** `scoresSnapshot` captures `A=1` at the time of `Map.copyOf`. When `scores` is updated to `A=7`, the value in the snapshot remains `1`. Do not infer map order from `scores` being a `LinkedHashMap`, because `Map.copyOf` does not promise to preserve iteration order.

**Step F — shallow immutability:** `StringBuilder` is mutable; `builder.append("-v2")` makes `shallow.get(0)` print `v1-v2` even with no structural modification to the list.

**Step G — null:** `List.copyOf` rejects `null` elements and throws `NullPointerException`. In business code, handle nulls at the data boundary (validate, filter, or represent missing state) instead of waiting for errors to propagate further.

## 11. Applying This in Real-World Code

### 11.1. Configuration Loaded Once

Use a `Map.copyOf(config)` snapshot after validating data if values must stay stable for a configuration session. If hot reload is supported, build a **new snapshot** and publish it via an appropriate synchronization mechanism; do not turn a view over a mutable map into a "snapshot" and expect consistent reads.

### 11.2. Multi-Step Search Filtering

While the result set still needs additions/removals, use a mutable list. Once filtering/sorting finishes, publish `List.copyOf(result)`. For results coming straight from a Stream needing no further edits, `toUnmodifiableList()` can be used. If callers need to sort on their own terms, define the contract so they receive a mutable copy.

### 11.3. Permission or Tag Lists

Use `Set` when duplicates carry no meaning; use `Set.copyOf` to publish a read-only permission set. If display order of permissions carries business meaning, keep a separate ordering model and do not expect an iteration order from an unmodifiable `Set`.

### 11.4. Shopping Cart Under Active Update

Shopping carts frequently add/remove items: an internal mutable structure may be more suitable. When creating an order or emitting an event, take a read-only snapshot **at confirmation time**; if products/line items are mutable, convert them to immutable element values or make defensive copies per contract.

### 11.5. Domain Object Getters

Avoid directly returning `private final ArrayList<Item> items` where callers can mutate internal state. Return `List.copyOf(items)` if a snapshot on every read is needed, or hold a published unmodifiable snapshot if state does not change. If updates are continuous, weigh copy cost and cross-thread consistency; the choice depends on ownership and concurrency models.

## 12. Common Mistakes When Choosing

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Returning `Collections.unmodifiableList(source)` and calling it a snapshot | The view still reflects source edits. | Use `List.copyOf(source)` when a snapshot is needed. |
| Thinking `List.copyOf` is a deep copy | It only copies structure and retains element references. | Use immutable elements or deep defensive copies if needed. |
| Returning a mutable `ArrayList` to callers who must not modify it | Callers can call `add/remove/set`. | Publish `List.copyOf` or an unmodifiable collector. |
| Using `List.copyOf` when data contains null | Throws `NullPointerException`. | Define the null contract and normalize beforehand. |
| Printing `Set.copyOf(...)` and asserting order | Iteration order is not guaranteed. | Assert `size/contains`, or pick a structure with an ordering contract. |
| Using `toUnmodifiableMap` with duplicate keys without considering handling | Throws `IllegalStateException`. | Provide a business merge function or check duplicates to error. |
| Assuming `Collectors.toList()` is always mutable | The API makes no guarantee. | If mutability is needed, use `toCollection(ArrayList::new)`. |
| Calling `copyOf` after every `add` inside a long loop | Easily incurs repeated copy overhead. | Update mutably; take snapshot at publication milestone. |
| Using `Collections.unmodifiableList` as a thread-safety guarantee | Mutable backing can still be modified by other threads. | Design concurrency and safe publication separately. |
| Equating `final` with "unmodifiable" | `final` only prevents reassigning the reference. | Rely on collection type and API contract. |
| Using `Arrays.asList(...)` and treating it as immutable | Fixed-size list yet `set` can replace elements. | Use `List.of` or `List.copyOf` when unmodifiability is needed on valid data. |

## 13. Practice Exercises with Guided Solutions

**Exercise A — Choosing structures for a search screen.** Results are appended incrementally across multiple loaded pages, then passed to a display layer that must not modify them. Choose collections for both phases. **Solution:** use `ArrayList<Result>` during gathering; when complete and if elements meet the immutability contract, use `List.copyOf(results)` to publish. `Result` is an illustrative domain type of the application.

**Exercise B — Analyzing a live view.** Given:

```java
var source = new java.util.ArrayList<>(java.util.List.of("one"));
var v = java.util.Collections.unmodifiableList(source);
source.add("two");
System.out.println(v);
```

**Answer:** `[one, two]`. `v` cannot be modified via the `List` API, yet reflects source changes. If the requirement is to keep `[one]` isolated, replace `v` with `List.copyOf(source)` **before** adding `two`.

**Exercise C — Choosing List vs. Set.** Input list is `List.of("ADMIN","USER","ADMIN")`. If output only needs distinct roles, use `Set.copyOf(...)`; verify `size()==2` and `contains("ADMIN")` is true. If output must keep all three occurrences and their order, use `List.copyOf(...)`. Do not assert Set print order as a pass condition.

**Exercise D — Continuing updates after a Stream.** From `List.of("A","B")`, collect a list that needs `"C"` added afterward. **Answer:** `stream().collect(Collectors.toCollection(ArrayList::new))`. Using `toUnmodifiableList()` makes `add` throw `UnsupportedOperationException`, which fits only when business rules disallow updates.

**Exercise E — Duplicate keys in a Map.** `List.of("A","B","A")` needs frequency counting. **Answer:** use `Collectors.toUnmodifiableMap(s -> s, s -> 1, Integer::sum)`. `get("A")` is `2`; the collector without a merge function throws `IllegalStateException`.

**Exercise F — Evaluating deep immutability.** You receive a `List<StringBuilder>` and call `List.copyOf`. Can you claim no text content can ever change again? **Answer:** No. `StringBuilder` elements can continue to change. If a snapshot of string values is needed, convert each element to `String` first and then create `List.copyOf` or an unmodifiable collector, for example:

```java
var stable = builders.stream()
        .map(StringBuilder::toString)
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

`builders` is a `List<StringBuilder>` variable already declared at the call site; this snippet illustrates code inside a method. `String` is an immutable data type, so subsequent changes to the original `StringBuilder`s do not change the collected string values.

**Exercise G — Publishing data to multiple threads.** One thread continuously modifies a list while other threads read through `Collections.unmodifiableList`. Can this be called thread-safe? **Answer:** No. Choose an explicit synchronization model and state publication strategy; you can build snapshots with immutable elements and publish safely at update points. Wrappers do not replace synchronization mechanisms.

**Exercise H — Determining interface mutability scope.** An API declares returning `List<String>`. Can callers infer they are allowed to call `add`? **Answer:** No. The `List` interface has mutating operations, yet an implementation can reject them with `UnsupportedOperationException`. Javadoc/method contracts must explicitly state whether the result is modifiable or read-only.

### Completion Checklist

- [ ] Can distinguish mutable collections, unmodifiable snapshots, and unmodifiable live views.
- [ ] Choose `List`/`Set`/`Map` based on duplicate, ordering, and key–value mapping requirements.
- [ ] Know when to use `List.of` and when `List.copyOf` is needed from an existing source.
- [ ] Understand `null` restrictions, duplicate keys, and merge functions with `Collectors.toUnmodifiableMap`.
- [ ] Do not assume `Collectors.toList()` has a specific implementation or mutability.
- [ ] Distinguish structural unmodifiability from deep immutability of elements.
- [ ] Do not mistake read-only for thread-safe or assume `final` makes a collection immutable.
- [ ] Run `CollectionChoiceLab.java` and verify **13 lines of stdout**.
- [ ] Can design the **mutable while building → snapshot when publishing** flow.
- [ ] Can justify structural choices by ownership, contract, cost, and update policy.

## 14. Key Takeaways for Practice

When **still needing edits**, pick an appropriate mutable structure and keep write authority in the component that owns the data. When **publishing finalized state**, use `copyOf` or an unmodifiable collector so recipients cannot alter structure and subsequent edits to the source do not skew the snapshot. Use `Collections.unmodifiableList` only for data deliberately intended to reflect source changes and documented as such. If elements are mutable, multiple threads exist, or data contains nulls, address those requirements separately; the term "read-only" does not replace a design contract.

These choices fit modern Java well. There is no need to use an end-of-life Java 10 release to practice Java 10 APIs that remain supported in newer JDKs.

## Official Reference Documentation

- [Oracle Java 25 — Creating Unmodifiable Lists, Sets, and Maps](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html) — when to use mutable/unmodifiable collections, `copyOf`, and snapshot examples.
- [Oracle Java 25 API — List](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html) — `List.of`, `List.copyOf`, unmodifiability, nulls, ordering, and shallow immutability.
- [Oracle Java 25 API — Set](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html) — `Set.copyOf`, duplicate handling, and ordering caveats.
- [Oracle Java 25 API — Map](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html) — `Map.of`, `Map.copyOf`, and null restrictions.
- [Oracle Java 25 API — Collections](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html) — `Collections.unmodifiableList` wrapper as a view.
- [Oracle Java 25 API — Collectors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html) — `toUnmodifiableList/Set/Map`, merge functions, and `toCollection`.