# Comparing Unmodifiable Collectors with `collectingAndThen` and Read-Only Wrappers (Java 10+)

## 1. Context and Objective

In Java Streams, there are two common ways to collect elements into a `List` or `Set` that consumers **cannot modify through the returned reference**:

**Direct approach since Java 10:**

```java
var names = java.util.stream.Stream.of("An", "Binh")
        .collect(java.util.stream.Collectors.toUnmodifiableList());

var roles = java.util.stream.Stream.of("USER", "ADMIN")
        .collect(java.util.stream.Collectors.toUnmodifiableSet());
```

**Composing a collector with a finishing step (*finisher*):**

```java
var names = java.util.stream.Stream.of("An", "Binh")
        .collect(java.util.stream.Collectors.collectingAndThen(
                java.util.stream.Collectors.toList(),
                java.util.Collections::unmodifiableList));

var roles = java.util.stream.Stream.of("USER", "ADMIN")
        .collect(java.util.stream.Collectors.collectingAndThen(
                java.util.stream.Collectors.toSet(),
                java.util.Collections::unmodifiableSet));
```

Both approaches can produce a collection whose `add`, `remove`, or `set`/`clear` operations are rejected through the result, yet **their contracts are not completely equivalent**. The differences lie in:

- The direct Java 10 collectors **explicitly forbid `null` elements**.
- `collectingAndThen` takes the result of an **inner collector** and applies a finisher: null handling, ordering, collection type, and potential backing sharing depend on how those components are combined.
- `Collections.unmodifiableList` and `Collections.unmodifiableSet` return an **unmodifiable view of the underlying collection**, rather than automatically creating an independent structural snapshot like `List.copyOf`/`Set.copyOf`.
- For `Set`, iteration order and duplicate handling can vary by the downstream collector.

Since Java 10, `Collectors.toUnmodifiableList()` and `Collectors.toUnmodifiableSet()` are standard APIs. `Collectors.collectingAndThen(...)` has existed since Java 8 and **remains supported and useful** whenever a custom finishing step is needed; it is neither removed nor legacy.

## 2. Identifying the APIs and Signatures

In `java.util.stream.Collectors`, the two direct collectors have general signatures:

```java
static <T> Collector<T, ?, List<T>> toUnmodifiableList()
static <T> Collector<T, ?, Set<T>> toUnmodifiableSet()
```

When a Stream has element type `T`, the results are `List<T>` and `Set<T>`, respectively. `var` infers this static type from the `collect(...)` expression, not any internal implementation class name.

Meanwhile, `collectingAndThen` has the signature:

```java
static <T, A, R, RR> Collector<T, A, RR> collectingAndThen(
        Collector<T, A, R> downstream,
        Function<R, RR> finisher)
```

Breakdown:

| Symbol | Meaning |
| --- | --- |
| `T` | Type of elements entering collection. |
| `A` | Intermediate accumulation state type of the downstream collector. |
| `R` | **Result** type produced by the downstream collector before the finisher. |
| `RR` | **Final result** type after running the finisher. |
| `downstream` | Collector performing the actual collection, e.g., `toList()` or `toCollection(ArrayList::new)`. |
| `finisher` | Function transforming result `R` into result `RR`, e.g., `Collections::unmodifiableList` or `List::copyOf`. |

Diagram:

```text
Stream<T>
   |
   v
downstream collector (accumulates elements)
   |
   v
R: List<T> or Set<T> from downstream
   |
   v
finisher: Collections.unmodifiableList/Set
   |
   v
RR: unmodifiable view (result returned to caller)
```

**Key point:** `collectingAndThen` **has no built-in “immutability” policy**. It simply performs **a final transformation**. Unmodifiability appears solely because we pass `Collections::unmodifiableList`/`Collections::unmodifiableSet` as the finisher.

### `toList()`/`toSet()` Promise Neither Type Nor Mutability

Current documentation for `Collectors.toList()` and `Collectors.toSet()` **does not guarantee** implementation class, mutability, serializability, or thread safety of the result. Therefore, do not claim `Collectors.toList()` **always** returns a mutable `ArrayList`.

To guarantee a specific downstream collection, choose `Collectors.toCollection(Supplier)`:

```java
Collectors.toCollection(ArrayList::new)
Collectors.toCollection(LinkedHashSet::new)
```

These lines are illustrative expressions in a context with `java.util` and `java.util.stream` imported. In the complete example, we will use this pattern to clearly observe the difference between a **view** and a **snapshot**.

## 3. Quick Comparison Table

| Criterion | `toUnmodifiableList()` / `toUnmodifiableSet()` | `collectingAndThen(downstream, Collections::unmodifiableList/Set)` |
| --- | --- | --- |
| Introduced | Java 10 | `collectingAndThen` since Java 8; all APIs remain usable on current JDKs |
| Purpose | Directly produce an unmodifiable result | Collect via downstream, then transform the result with finisher |
| Modifiable via returned collection? | No | No, when the finisher is an unmodifiable wrapper |
| `null` in input | **Not accepted**; throws `NullPointerException` | **Depends on downstream**; wrappers do not forbid `null` by default |
| List order | Preserves **encounter order** of ordered streams | Depends on downstream; `toList`/`toCollection(ArrayList::new)` preserve encounter order |
| Set order | **Unordered** collector; promises no iteration order | Depends on inner Set; can preserve `LinkedHashSet` iteration order if chosen |
| Duplicates in Set | Deduplicated; when equal elements exist, preserves **an arbitrary element** in the group | Depends on inner `Set`; `LinkedHashSet` normally keeps the first inserted element in collection order |
| Backing model | Unmodifiable result per collector contract; no specific internal class promised | `Collections.unmodifiableX` is a **view** backed by the downstream result |
| Deep-copies element objects? | No | No |
| Supports custom finishing step? | Not directly via the collector itself | Yes: any valid finisher, such as `List::copyOf`, normalization, or building a DTO |

This comparison table covers the **specific collectors** named, not every possible variant that can be passed into `collectingAndThen`.

## 4. List: Two Results with Equal Contents Yet Different Mechanisms

### 4.1. Using `Collectors.toUnmodifiableList`

```java
var direct = java.util.stream.Stream.of("A", "B", "A")
        .collect(java.util.stream.Collectors.toUnmodifiableList());

// direct is List<String>, content in encounter order: [A, B, A].
// direct.add("C") will throw UnsupportedOperationException.
```

The collector preserves **encounter order** of an ordered stream and permits **duplicate elements**, because the result is a `List`. Rejecting `add` is a guarantee of an unmodifiable List. From Java 10 through current Java releases, this collector remains supported.

### 4.2. Using `collectingAndThen` with a Wrapper

```java
var wrapped = java.util.stream.Stream.of("A", "B", "A")
        .collect(java.util.stream.Collectors.collectingAndThen(
                java.util.stream.Collectors.toCollection(
                        java.util.ArrayList::new),
                java.util.Collections::unmodifiableList));
```

Reading in order:

1. `toCollection(ArrayList::new)` creates an `ArrayList<String>` accumulating elements in encounter order.
2. `collectingAndThen` runs the `Collections.unmodifiableList` finisher on the collected list.
3. The result is a `List<String>` that cannot be mutated **through the wrapper**.
4. The wrapper remains **backed by** the `ArrayList` created by downstream, rather than being an isolated snapshot in the sense of `List.copyOf`.

Both Lists from `direct` and `wrapped` in this example are **equal in content** (`equals` is `true`), yet tests should not rely on their implementation classes or object identity.

### 4.3. Common Idiom, But Understand Its Limits

The `Collectors` API illustrates the idiom:

```java
var wrapped = java.util.stream.Stream.of("A", "B")
        .collect(java.util.stream.Collectors.collectingAndThen(
                java.util.stream.Collectors.toList(),
                java.util.Collections::unmodifiableList));
```

This is **valid and still current**. However, `toList()` does not guarantee always returning an `ArrayList` or always being modifiable; therefore **do not draw conclusions based on a concrete class**. `Collections.unmodifiableList` only requires a `List` to return an unmodifiable view. If you need certainty about the downstream type, use `toCollection(ArrayList::new)` as shown previously.

## 5. Set: Duplicates, Order, and the Significance of Downstream

### 5.1. Direct Collector `toUnmodifiableSet`

```java
var directSet = java.util.stream.Stream.of("B", "A", "B")
        .collect(java.util.stream.Collectors.toUnmodifiableSet());
```

Key guarantees:

- The result contains **two distinct elements by `equals`**: `"A"` and `"B"`.
- You cannot call `add`, `remove`, or `clear` on the result.
- It is an **unordered collector**; it promises neither `"B", "A"` nor `"A", "B"` iteration order.
- With two distinct objects where `equals` returns `true`, if duplicates exist, the API states an **arbitrary** object in the group may be kept. Do not rely on the collector always keeping the first-appearing copy.

Because iteration order is not guaranteed, **do not put `directSet.toString()` into fixed expected stdout** if you need consistent output across JDK versions.

### 5.2. Set Wrapper via `collectingAndThen`

```java
var wrappedSet = java.util.stream.Stream.of("B", "A", "B")
        .collect(java.util.stream.Collectors.collectingAndThen(
                java.util.stream.Collectors.toCollection(
                        java.util.LinkedHashSet::new),
                java.util.Collections::unmodifiableSet));
```

Here we **explicitly choose `LinkedHashSet`** as the target collection. `LinkedHashSet` has insertion-order iteration in this scenario and removes duplicates by `equals`. The `Collections.unmodifiableSet` wrapper reads through the inner Set, preserving the backing Set's iteration behavior.

If you only use:

```java
Collectors.collectingAndThen(
        Collectors.toSet(),
        Collections::unmodifiableSet)
```

then you have **no guarantee** of a concrete Set class or iteration order from `toSet()`. The wrapper **does not add** ordering to the downstream result.

**Design note:** if API ordering guarantees matter, consider publishing a sorted `List` or using a Set type with an explicit ordering contract at the design layer, rather than relying on incidental ordering from `toUnmodifiableSet`.

## 6. Biggest Difference When `null` Is Present

### 6.1. Both Direct Java 10 Collectors Forbid `null`

```java
// Both of these calls throw NullPointerException:
java.util.stream.Stream.<String>of("A", null)
        .collect(java.util.stream.Collectors.toUnmodifiableList());

java.util.stream.Stream.<String>of("A", null)
        .collect(java.util.stream.Collectors.toUnmodifiableSet());
```

`Collectors.toUnmodifiableList` and `Collectors.toUnmodifiableSet` enforce a **rule rejecting `null` with an exception**. `null` is not silently skipped; if you do not want `null`, filter before collecting:

```java
var withoutNulls = java.util.stream.Stream.<String>of("A", null)
        .filter(java.util.Objects::nonNull)
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

This creates List `["A"]`. Filtering `null` must be an intentional business decision, not an implicit default of `collect`.

### 6.2. Wrappers Do Not Automatically Forbid `null`

`ArrayList` and `LinkedHashSet` both accept `null`. Thus, when chosen as downstream, `Collections.unmodifiableList/Set` **do not automatically remove or reject** accumulated `null`s:

```java
var listWithNull = java.util.stream.Stream.<String>of("A", null)
        .collect(java.util.stream.Collectors.collectingAndThen(
                java.util.stream.Collectors.toCollection(
                        java.util.ArrayList::new),
                java.util.Collections::unmodifiableList));

System.out.println(listWithNull.contains(null)); // true
```

Similarly:

```java
var setWithNull = java.util.stream.Stream.<String>of("A", null)
        .collect(java.util.stream.Collectors.collectingAndThen(
                java.util.stream.Collectors.toCollection(
                        java.util.LinkedHashSet::new),
                java.util.Collections::unmodifiableSet));

System.out.println(setWithNull.contains(null)); // true
```

This is **not** a rule that “`collectingAndThen` always permits `null`”. If the downstream collector or finisher rejects `null`, the call can still fail. **The inner collector and finisher determine** this policy.

Therefore, **do not mechanically replace** `collectingAndThen(toCollection(ArrayList::new), Collections::unmodifiableList)` with `toUnmodifiableList()` if existing data can contain `null` and the program is designed to retain it.

## 7. Unmodifiable View vs. Snapshot

### 7.1. `Collections.unmodifiableList` Is a View of a Backing List

`Collections.unmodifiableList(list)` returns a **view that cannot be modified through the view**, yet modifications to `list` through another reference remain observable through the view.

```java
var backing = new java.util.ArrayList<>(
        java.util.List.of("X", "Y"));
var view = java.util.Collections.unmodifiableList(backing);

backing.add("Z");
System.out.println(view); // [X, Y, Z]
```

`view.add("W")` is rejected, whereas `backing.add("Z")` remains valid. The corresponding mechanism applies to `Collections.unmodifiableSet` with its backing Set.

### 7.2. During Normal Collection, the Backing Collection Is Usually Not Exposed

When using:

```java
var wrapped = java.util.stream.Stream.of("X", "Y")
        .collect(java.util.stream.Collectors.collectingAndThen(
                java.util.stream.Collectors.toCollection(
                        java.util.ArrayList::new),
                java.util.Collections::unmodifiableList));
```

downstream accumulates into an internal list and the finisher wraps that list. **If the program retains no reference to the backing list**, callers normally receive only `wrapped` and cannot mutate the underlying collection through `wrapped`.

Therefore, do not claim “using `collectingAndThen + unmodifiableList` guarantees contents will be mutated externally”. It is a **risk if the backing collection remains accessible via another reference**, not inevitable behavior.

### 7.3. Example Intentionally Retaining Backing to Prove the Difference

```java
java.util.concurrent.atomic.AtomicReference<java.util.List<String>>
        backingRef = new java.util.concurrent.atomic.AtomicReference<>();

var view = java.util.stream.Stream.of("X", "Y")
        .collect(java.util.stream.Collectors.collectingAndThen(
                java.util.stream.Collectors.toCollection(
                        java.util.ArrayList::new),
                list -> {
                    backingRef.set(list); // Intentionally exposing backing for illustration
                    return java.util.Collections.unmodifiableList(list);
                }));

backingRef.get().add("Z");
System.out.println(view); // [X, Y, Z]
```

This is an **illustrative snippet placed inside a method**, not standalone code; the complete example later tests this behavior. `AtomicReference` is used solely to capture the backing reference outside the lambda—it does not make the view thread-safe.

**Do not intentionally expose the backing collection like this in API design when a stable result is required.** It merely demonstrates that the `Collections.unmodifiableList` finisher is not a snapshot-creation operation.

### 7.4. If an Independent Snapshot Is Desired: `List.copyOf`/`Set.copyOf`

You can use a copying finisher:

```java
var snapshot = java.util.stream.Stream.of("X", "Y")
        .collect(java.util.stream.Collectors.collectingAndThen(
                java.util.stream.Collectors.toCollection(
                        java.util.ArrayList::new),
                java.util.List::copyOf));
```

`List.copyOf` (Java 10+) produces an unmodifiable List whose contents do not reflect structural changes made to the input collection **after creating the copy**. It **forbids `null`**, unlike a wrapper over an `ArrayList` that permitted `null`.

Similarly, `Set.copyOf` creates an unmodifiable Set from an inner Set/Collection. However, for Sets with duplicate objects under `equals`, retained-object rules and iteration order must be read accurately per the API contract. When a natural, concise result is wanted, many tasks only need `toUnmodifiableList` or `toUnmodifiableSet`.

**No deep copy:** whether using a direct collector, wrapper, or `copyOf`, mutable element objects can still have their state mutated elsewhere. That is the general boundary of an “unmodifiable collection”, not to be confused with deep immutability of individual elements.

## 8. Complete Java 17+ Program and Verified Output

Save all of the code below into **`CollectorWrapperDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class CollectorWrapperDemo {
    public static void main(String[] args) {
        var directList = Stream.of("A", "B", "A")
                .collect(Collectors.toUnmodifiableList());
        var wrappedList = Stream.of("A", "B", "A")
                .collect(Collectors.collectingAndThen(
                        Collectors.toCollection(ArrayList::new),
                        Collections::unmodifiableList));

        System.out.println("listEqual=" + directList.equals(wrappedList));
        System.out.println("listOrder=" + directList);

        var directSet = Stream.of("B", "A", "B")
                .collect(Collectors.toUnmodifiableSet());
        var wrappedSet = Stream.of("B", "A", "B")
                .collect(Collectors.collectingAndThen(
                        Collectors.toCollection(LinkedHashSet::new),
                        Collections::unmodifiableSet));

        System.out.println("setEqual=" + directSet.equals(wrappedSet));
        System.out.println("setSize=" + directSet.size());

        try {
            directList.add("C");
        } catch (UnsupportedOperationException expected) {
            System.out.println("directListAddRejected=true");
        }
        try {
            wrappedSet.add("C");
        } catch (UnsupportedOperationException expected) {
            System.out.println("wrappedSetAddRejected=true");
        }
        try {
            Stream.<String>of("A", null)
                    .collect(Collectors.toUnmodifiableList());
        } catch (NullPointerException expected) {
            System.out.println("directListNullRejected=true");
        }

        var wrapperWithNull = Stream.<String>of("A", null)
                .collect(Collectors.collectingAndThen(
                        Collectors.toCollection(ArrayList::new),
                        Collections::unmodifiableList));
        System.out.println(
                "wrapperListKeepsNull=" + wrapperWithNull.contains(null));

        try {
            Stream.<String>of("A", null)
                    .collect(Collectors.toUnmodifiableSet());
        } catch (NullPointerException expected) {
            System.out.println("directSetNullRejected=true");
        }

        var wrapperSetWithNull = Stream.<String>of("A", null)
                .collect(Collectors.collectingAndThen(
                        Collectors.toCollection(LinkedHashSet::new),
                        Collections::unmodifiableSet));
        System.out.println(
                "wrapperSetKeepsNull=" + wrapperSetWithNull.contains(null));

        // Illustrating intentionally exposed backing; not an API design pattern to follow.
        AtomicReference<List<String>> backing = new AtomicReference<>();
        var exposedView = Stream.of("X", "Y")
                .collect(Collectors.collectingAndThen(
                        Collectors.toCollection(ArrayList::new),
                        list -> {
                            backing.set(list);
                            return Collections.unmodifiableList(list);
                        }));
        backing.get().add("Z");
        System.out.println(
                "exposedViewAfterBackingChange=" + exposedView);

        var snapshot = Stream.of("X", "Y")
                .collect(Collectors.collectingAndThen(
                        Collectors.toCollection(ArrayList::new),
                        List::copyOf));
        System.out.println("snapshot=" + snapshot);
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 CollectorWrapperDemo.java
java CollectorWrapperDemo
```

**Exact stdout** on Java 17+:

```text
listEqual=true
listOrder=[A, B, A]
setEqual=true
setSize=2
directListAddRejected=true
wrappedSetAddRejected=true
directListNullRejected=true
wrapperListKeepsNull=true
directSetNullRejected=true
wrapperSetKeepsNull=true
exposedViewAfterBackingChange=[X, Y, Z]
snapshot=[X, Y]
```

Explanation:

1. Both List collectors produce the same content and order; `List.equals` returns `true`. Duplicate `"A"` is retained in the List.
2. Both Set collectors remove the duplicate `"B"` and contain the same elements; `Set.equals` returns `true` and size is `2`. `directSet` is not printed because its iteration order is not guaranteed.
3. `directList.add` and `wrappedSet.add` both throw `UnsupportedOperationException`.
4. `toUnmodifiableList`/`toUnmodifiableSet` reject `null`; the wrappers using `ArrayList`/`LinkedHashSet` downstream in the example can retain `null`.
5. `exposedViewAfterBackingChange` shows that mutating via a reference to the backing list changes the content observed through the wrapper.
6. `List::copyOf` creates a snapshot that does not reflect structural changes to the input after creation; the `snapshot` example remains `[X, Y]`.

This example uses only current APIs and stable syntax, requiring no preview features.

## 9. When to Choose Which Approach?

### Prefer the Direct Java 10 Collectors

Choose:

```java
var result = stream.collect(Collectors.toUnmodifiableList());
```

or:

```java
var result = stream.collect(Collectors.toUnmodifiableSet());
```

when you want an unmodifiable result, **accept the non-`null` policy**, and need no special finishing step. This is concise and communicates intent clearly. In these snippets, `stream` is assumed to be an existing `Stream<T>` variable, with `Collectors` imported.

### Choose `collectingAndThen` When the Finisher Has a Specific Reason

Example:

```java
var result = stream.collect(Collectors.collectingAndThen(
        Collectors.toCollection(ArrayList::new),
        Collections::unmodifiableList));
```

This composition fits when you need **control over the downstream collection**, such as preserving `null` allowance or selecting `ArrayList`/`LinkedHashSet` before returning a view. Keep in mind, however, that the wrapper is a **view**, not a snapshot.

If you need a snapshot guarantee and no `null`, consider:

```java
var result = stream.collect(Collectors.collectingAndThen(
        Collectors.toCollection(ArrayList::new),
        List::copyOf));
```

Do not keep `collectingAndThen` as redundant boilerplate just because “older code wrote it that way”: if no custom policy or finisher is needed, direct collectors are usually easier to read. **That does not make `collectingAndThen` legacy.**

### When a Modifiable Result Is Needed

Do not use unmodifiable collectors if the recipient needs to call `add`/`remove`. Explicitly write:

```java
var editable = stream.collect(
        Collectors.toCollection(ArrayList::new));
```

This code intentionally supplies a modifiable `ArrayList`. `Collectors.toList()` makes no mutability guarantee in its contract, so do not substitute it by default when mutability is mandatory.

## 10. Common Mistakes

**Mistake 1 — Treating wrappers and direct collectors as identical.**  
Wrong: `toUnmodifiableList/Set` forbid `null`; wrappers may permit `null` depending on downstream, and wrappers are views of an inner collection.

**Mistake 2 — Thinking `collectingAndThen` inherently creates an immutable collection.**  
Wrong: the finisher determines the result. For instance, `collectingAndThen(toList(), Function.identity())` does not add an unmodifiable policy by itself.

**Mistake 3 — Thinking `Collections.unmodifiableList` makes an independent copy.**  
Wrong: it wraps a backing collection. If the backing collection is still modified via another reference, the view sees the changes. Use `List.copyOf` when a structural snapshot is needed.

**Mistake 4 — Claiming `Collectors.toList` always yields a mutable `ArrayList`.**  
Wrong: the specification makes no such guarantee. Use `toCollection(ArrayList::new)` when collection type and mutability matter.

**Mistake 5 — Relying on `toUnmodifiableSet` iteration order.**  
Wrong: it is an unordered collector. If ordering is required, choose a downstream with an ordering contract such as `LinkedHashSet` or produce a sorted list.

**Mistake 6 — Assuming `toUnmodifiableSet` always keeps the first duplicate object.**  
Wrong for `toUnmodifiableSet`: when elements are equal by `equals`, the API permits retaining an arbitrary representative. If different behavior is needed, use a downstream with a fitting contract and test on an ordered stream.

**Mistake 7 — Thinking unmodifiable means elements are deeply immutable.**  
Wrong: mutable elements can still change state. Design immutable element types if total data immutability is required.

**Mistake 8 — Treating an unmodifiable result as proof of absolute thread safety.**  
Wrong: if a view's backing collection is mutated concurrently, or elements carry mutable state, review thread safety and publication mechanisms. A finisher is not a synchronization primitive.

## 11. Self-Check Questions

**Question 1.** How does `Stream.of("A","B").collect(toUnmodifiableList())` differ from `collectingAndThen(toList(), unmodifiableList)`?  
**Answer:** Both can yield an unmodifiable List with order `["A", "B"]`. However, the direct collector forbids `null` and exposes no customizable backing; the second depends on downstream `toList` and then wraps a view via `Collections.unmodifiableList`.

**Question 2.** Does `toUnmodifiableSet` promise to keep `"B"` before `"A"` when the stream encounters `"B", "A"`?  
**Answer:** No. It is an unordered collector; do not infer iteration order from input order.

**Question 3.** Why can a wrapper combined with `ArrayList` hold `null` while the direct collector throws an exception?  
**Answer:** `ArrayList` allows `null` and `Collections.unmodifiableList` only wraps a view; `Collectors.toUnmodifiableList` has its own contract rejecting `null` elements.

**Question 4.** After collecting with `collectingAndThen`, can callers always mutate the backing List?  
**Answer:** No. In a normal pipeline, the backing list is not leaked; only if another reference to the underlying collection exists (through deliberate exposure or poor design) will changes via that reference show through the view.

**Question 5.** What finisher can be used when an unmodifiable snapshot rather than a view is desired?  
**Answer:** `List::copyOf` (or `Set::copyOf` where appropriate). It does not reflect source structural edits after creation and forbids `null`, yet does not deep-copy elements.

**Question 6.** Must `Collectors.toList()` always return a collection supporting `add`?  
**Answer:** There is no mutability guarantee. When a mutable `ArrayList` is needed, use `Collectors.toCollection(ArrayList::new)`.

## 12. Summary

1. Since **Java 10**, `Collectors.toUnmodifiableList` and `Collectors.toUnmodifiableSet` produce **unmodifiable, `null`-rejecting** results. List preserves encounter order; Set is unordered.
2. `Collectors.collectingAndThen(downstream, finisher)` remains a current combinator: it collects via downstream and then runs a finisher.
3. `Collections.unmodifiableList/Set` are **unmodifiable views**, not automatically structural copies; `null` policy, backing type, and Set ordering depend on downstream.
4. When a snapshot is needed rather than a view, `collectingAndThen(..., List::copyOf)` is an option; direct collectors suffice if you only want unmodifiable and `null`-free.
5. `Collectors.toList/toSet` promise neither implementation class nor mutability; use `toCollection` when control over the internal structure is needed.
6. **Unmodifiable does not mean deeply immutable or automatically thread-safe**. Do not rely on internal classes, object identity, or unspecified Set order.

## Official Documentation Still Applicable

- Java SE 26 — `Collectors.toUnmodifiableList`, `Collectors.toUnmodifiableSet`, `collectingAndThen`, `toList`, `toSet`, and `toCollection`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html
- Java SE 26 — `Collections.unmodifiableList` / `Collections.unmodifiableSet` and the contract of views backed by a source collection: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Collections.html
- Java SE 26 — `List.copyOf`, unmodifiable lists, and structural snapshots: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html
- Java SE 26 — `Set.copyOf` and duplicate element rules: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Set.html
- Java SE 26 — `Stream.collect`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html