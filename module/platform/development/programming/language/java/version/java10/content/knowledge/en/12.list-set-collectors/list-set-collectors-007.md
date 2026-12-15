# The Null Rule of `Collectors.toUnmodifiableSet()`

**Topic:** List and Set Collectors — Java 10 and later.

`Collectors.toUnmodifiableSet()` is a collector that creates an **unmodifiable `Set`** from the elements of a `Stream`. A critical rule: **this collector does not accept `null` and will throw `NullPointerException` if supplied with a `null` element**. This remains true in modern Java, including when a `Stream` source, a `map` call, or a lookup function unexpectedly returns `null`.

This lesson focuses on where null errors originate, where to handle them in the pipeline, choosing to drop/replace/reject null, and common points of confusion with `Collectors.toSet()`, `Set.of`, and `Set.copyOf`. Standalone examples compile and run at the Java 10 source level; no deprecated or obsolete APIs are used.

## 1. Mechanism and Contract of `toUnmodifiableSet`

Basic usage:

~~~java
Set<String> tags = Stream.of("java", "api", "java")
        .collect(Collectors.toUnmodifiableSet());
~~~

This is a **code snippet placed inside a method**, assuming `java.util.Set`, `java.util.stream.Stream`, and `java.util.stream.Collectors` are imported.

The line above produces a `Set<String>` with two distinct elements, `"java"` and `"api"`. The result has these properties:

- **Unmodifiable:** you cannot add, remove, or modify the set through the returned reference. Operations like `add` or `remove` are unsupported and throw `UnsupportedOperationException` on modification attempts.
- **Non-null:** no `null` elements. If the pipeline passes `null` to the collector, collection fails with `NullPointerException`; the collector does not silently skip null.
- **Unique:** elements equal by `equals` are merged. If multiple objects are equal yet differ in reference or auxiliary state, an **arbitrary** element in the duplicate group may be retained; there is no guarantee to keep the first or last element.
- **Unordered:** the collector is specified as *unordered*. Do not rely on appearance order, `iterator()`, `forEach`, or the set's `toString()` to infer the original `Stream`'s order.
- **No deep-copy of elements:** an unmodifiable `Set` can still hold mutable objects; internal element state is not automatically frozen.

`Collectors.toUnmodifiableSet()` was introduced in **Java 10**. It is a current API, not a collector that has been removed or superseded as obsolete.

### At Which Step Does the Null Error Occur?

A pipeline may contain `null` without failing immediately upon declaration. With Streams, intermediate operations such as `map` and `filter` are normally lazy. When the terminal operation `collect(Collectors.toUnmodifiableSet())` runs, the collector receives data, detects `null`, and collection throws `NullPointerException`.

~~~java
Stream<String> stream = Stream.of("a", null, "b");

// Error occurs when executing terminal collect:
Set<String> result = stream.collect(Collectors.toUnmodifiableSet());
~~~

This is an **illustrative snippet**; it does not run outside a class/method. Do not rely on specific stack traces or assume whether the implementation checks null in the accumulator or finisher: **the guaranteed contract is that the collector rejects null**.

## 2. Where Can Null Come From?

Common sources in real programs:

| Data Source | Example | Risk |
| --- | --- | --- |
| Collection containing null elements | `Arrays.asList("java", null, "api").stream()` | Collector encounters null even though the source collection permits it |
| `Stream.of` with null | `Stream.of("a", null, "b")` | `Stream.of` does not automatically drop null |
| Mapper returning null | `stream.map(x -> lookup(x))`, where `lookup` can return null | Initial source data is valid, yet the pipeline generates null mid-stream |
| Lookup result not found | `map.get(key)` can return `null` when a key is missing | Null flows onward into the collector if unhandled |
| Unnormalized external data | Optional field values from JSON, database, forms | May contain null even when the business model expects a set of values |
| Conditional expression branch | `map(x -> valid(x) ? x : null)` | Not a filter: the else branch **passes null** downstream |

An easily missed point: **filtering null before `map` is not necessarily enough**. If `map` can return null, you need to filter after the mapper or handle null inside the mapper itself.

Example:

~~~java
// Insufficient if lookupNullable can return null:
source.stream()
        .filter(Objects::nonNull)
        .map(this::lookupNullable)
        .collect(Collectors.toUnmodifiableSet());

// Better if the mapper itself can return null:
source.stream()
        .filter(Objects::nonNull)
        .map(this::lookupNullable)
        .filter(Objects::nonNull)
        .collect(Collectors.toUnmodifiableSet());
~~~

Both pipelines are **illustrative code inside an instance method** with `source` and `lookupNullable` defined by the application. `this::lookupNullable` is not a built-in Java method. Place null handling **after the last step that can produce null**, or redesign the mapper not to return null.

## 3. Runnable Program: Collector Rejects Null

Save with the exact name **`NullRejectDemo.java`**:

~~~java
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class NullRejectDemo {
    static void test(String label, Runnable action) {
        try {
            action.run();
            System.out.println(label + "=accepted");
        } catch (NullPointerException expected) {
            System.out.println(label + "=NullPointerException");
        }
    }

    public static void main(String[] args) {
        test("source-null", () ->
                Stream.of("java", null, "api")
                        .collect(Collectors.toUnmodifiableSet()));

        test("mapped-null", () ->
                Stream.of("java", "bad")
                        .map(x -> "bad".equals(x) ? null : x)
                        .collect(Collectors.toUnmodifiableSet()));

        test("single-null", () ->
                Stream.<String>of((String) null)
                        .collect(Collectors.toUnmodifiableSet()));

        Set<String> empty = Stream.<String>empty()
                .collect(Collectors.toUnmodifiableSet());
        System.out.println("empty-size=" + empty.size());

        Set<String> safe = Stream.of("java", "api")
                .collect(Collectors.toUnmodifiableSet());
        System.out.println("safe-size=" + safe.size());

        try {
            safe.add("extra");
        } catch (UnsupportedOperationException expected) {
            System.out.println("add=UnsupportedOperationException");
        }
    }
}
~~~

Compile and run using a JDK supporting `--release 10`:

~~~bash
javac --release 10 NullRejectDemo.java
java NullRejectDemo
~~~

**Exact stdout:**

~~~text
source-null=NullPointerException
mapped-null=NullPointerException
single-null=NullPointerException
empty-size=0
safe-size=2
add=UnsupportedOperationException
~~~

Takeaways:

1. `source-null`: `Stream.of("java", null, "api")` already contains a null element; the collector throws `NullPointerException`.
2. `mapped-null`: initial data consists entirely of non-null strings, yet the `map` expression returns null for `"bad"`; the collector still rejects it.
3. `single-null`: even when the entire stream has only a single null, there is no “single-element set” exception; the result is still `NullPointerException`.
4. `empty`: with no elements, there is no null to reject. The result is an empty set of size 0.
5. `safe`: valid strings are collected into an unmodifiable set. Attempting to add via `add` throws **`UnsupportedOperationException`**, a different exception from the null error during collection.

`Stream.<String>of((String) null)` explicitly specifies type `String` and casts the null argument to avoid ambiguity with varargs overloads. In practice, avoid null sources or handle them according to the data contract.

## 4. Three Strategies for Handling Null Before `collect`

There is no single approach for every application. Decide the **business meaning** of null first:

- Null means “no element” → **filter out**.
- Null means “missing data with a valid substitute” → **replace with default**.
- Null indicates invalid data → **reject explicitly**, so errors are not hidden.

### A. Dropping Null Elements

~~~java
Set<String> result = source.stream()
        .filter(Objects::nonNull)
        .collect(Collectors.toUnmodifiableSet());
~~~

This is an illustrative snippet; assume `source` is a `Collection<String>` or `List<String>`, with `Set`, `Objects`, and `Collectors` imported. `Objects::nonNull` retains only non-null values; the resulting `Set` will contain no null. Suitable for *optional* values where absence is completely acceptable.

If strings must be normalized, place safe operations after filtering:

~~~java
Set<String> normalized = source.stream()
        .filter(Objects::nonNull)
        .map(String::trim)
        .filter(text -> !text.isEmpty())
        .collect(Collectors.toUnmodifiableSet());
~~~

`String::trim` throws `NullPointerException` if called on null; placing `filter(Objects::nonNull)` before that step avoids the error. Filtering empty strings is an additional business rule, not a collector requirement.

### B. Replacing Null with a Default Value

~~~java
Set<String> result = source.stream()
        .map(value -> Objects.requireNonNullElse(value, "unknown"))
        .collect(Collectors.toUnmodifiableSet());
~~~

`Objects.requireNonNullElse` has existed since Java 9; if `value` is null, `"unknown"` is used. The default value must also **be non-null**. When multiple null elements are replaced by the same string, the `Set` merges the duplicate `"unknown"` values.

Use this option only if the default value is meaningful. If `null` represents unverified data, replacing it with a valid tag can corrupt data semantics.

### C. Reporting Errors Clearly and Early

~~~java
Set<String> result = source.stream()
        .map(value -> Objects.requireNonNull(value, "tag must not be null"))
        .collect(Collectors.toUnmodifiableSet());
~~~

Upon encountering null, `Objects.requireNonNull` throws `NullPointerException` with the clear message supplied by the program. This fits when data must never be missing and developers want to signal violated invariants directly in the pipeline.

If error messages require IDs, positions, or domain error codes, use a loop validating inputs prior to streaming, or an appropriate domain exception class. You do not have to wait for the collector to throw a generic error before diagnosing.

### D. When the Mapper Returns Null, Filter Downstream

~~~java
Set<String> result = Stream.of("ok", "missing")
        .map(s -> "missing".equals(s) ? null : s)
        .filter(Objects::nonNull)
        .collect(Collectors.toUnmodifiableSet());
~~~

This snippet is valid inside a method with matching imports. The result contains just `"ok"` without error, because the null produced by `map` is removed before reaching the collector.

## 5. Runnable Program: Filtering, Replacing, and Validating

Save with the exact name **`NullHandlingDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class NullHandlingDemo {
    public static void main(String[] args) {
        List<String> raw = Arrays.asList("  java  ", null, "api", " java ", " ");

        Set<String> cleaned = raw.stream()
                .filter(Objects::nonNull)
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .collect(Collectors.toUnmodifiableSet());
        System.out.println("cleaned=" + new TreeSet<>(cleaned));

        Set<String> fallback = Stream.of("java", null, "api", null)
                .map(s -> Objects.requireNonNullElse(s, "unknown"))
                .collect(Collectors.toUnmodifiableSet());
        System.out.println("fallback=" + new TreeSet<>(fallback));

        try {
            raw.stream()
                    .map(s -> Objects.requireNonNull(s, "tag must not be null"))
                    .collect(Collectors.toUnmodifiableSet());
        } catch (NullPointerException expected) {
            System.out.println("validate=" + expected.getMessage());
        }
    }
}
~~~

Commands:

~~~bash
javac --release 10 NullHandlingDemo.java
java NullHandlingDemo
~~~

**Exact stdout:**

~~~text
cleaned=[api, java]
fallback=[api, java, unknown]
validate=tag must not be null
~~~

Explanation:

- `cleaned` removes null, trims extra whitespace, drops empty strings, and merges both `"java"` values into one element.
- `fallback` turns both nulls into the same `"unknown"`; since this is a Set, only one `"unknown"` remains.
- `validate` does not silently drop missing data; instead it throws an exception with the author-defined message.
- To produce **deterministic** stdout, the program wraps the set in `new TreeSet<>(...)` **only when printing**. This does **not** mean `toUnmodifiableSet` results are sorted or have a guaranteed iteration order. Do not use the raw `Set`'s order as a test criterion.

## 6. Distinguishing `toUnmodifiableSet` from Related Factories and Collectors

The APIs below can all produce a `Set`, yet their **rules for null, duplicate elements, and modifiability** differ:

| API | Null Elements | Duplicate Elements by `equals` | Modifiable Result Allowed? |
| --- | --- | --- | --- |
| `Collectors.toUnmodifiableSet()` (Java 10+) | **Throws `NullPointerException`** when collector receives null | Merged; retains an arbitrary element of the duplicate group | No |
| `Set.of(...)` (Java 9+) | **Throws `NullPointerException`** | **Throws `IllegalArgumentException`** when created from duplicate arguments | No |
| `Set.copyOf(collection)` (Java 10+) | **Throws `NullPointerException`** when collection has null | Merged; retains an arbitrary element among equal elements | No |
| `Collectors.toSet()` | No guarantee like `toUnmodifiableSet` on allowing null | Merged per Set contract | No guarantee on mutability or implementation class |
| `Collectors.toCollection(HashSet::new)` | `HashSet` accepts one null element | Merged per `HashSet` | Modifiable because concrete result is `HashSet` |
| `Collectors.toUnmodifiableList()` (Java 10+) | **Throws `NullPointerException`** | Keeps duplicate elements in a List | No |
| `Collections.unmodifiableSet(existing)` | Can wrap a set already containing null; does not remove null | Depends on backing Set | Not modifiable through view, though source can change |

**Do not use `Collectors.toSet()` as a “shortcut guaranteed to accept null”.** The specification of `toSet` promises no concrete `Set` type, mutability, serializability, or thread safety; do not rely on a current implementation happening to use `HashSet`. If business logic **intentionally requires** a mutable set that can hold null, `Collectors.toCollection(HashSet::new)` states the implementation choice clearly. If you want an unmodifiable set rejecting null, `toUnmodifiableSet` is the right choice.

### Duplicate Elements Are Not `null`

With valid data:

~~~java
Set<String> values = Stream.of("alpha", "alpha", "beta")
        .collect(Collectors.toUnmodifiableSet());
~~~

the result has **two** distinct elements. This is normal deduplication, not throwing `IllegalArgumentException` like `Set.of("alpha", "alpha")`.

If objects have distinct references yet `equals` returns `true`, an arbitrary object in the group may be kept. Do not rely on “keeping the first occurrence”, especially when a stream executes in parallel or objects compare equal by identifying key while carrying different payloads. If an exact precedence rule is needed, use a grouping/merge solution with an explicit contract.

### Watch Out for Mutable Data Structures

The result of `toUnmodifiableSet` disallows `add`/`remove`, yet mutable element objects can still be mutated externally. If an element's `equals` or `hashCode` depends on mutable state, the Set's membership/lookup behavior may break. Prefer elements with stable identity or immutable value objects.

## 7. Runnable Example: Comparing Duplicate/Null Behavior Across APIs

Save as **`SetFactoryContrastDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class SetFactoryContrastDemo {
    static void test(String label, Runnable action) {
        try {
            action.run();
            System.out.println(label + "=accepted");
        } catch (RuntimeException expected) {
            System.out.println(label + "=" + expected.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        Set<String> collected = Stream.of("alpha", "alpha", "beta")
                .collect(Collectors.toUnmodifiableSet());
        System.out.println("dedup-size=" + collected.size());
        System.out.println("contains-alpha=" + collected.contains("alpha"));

        test("Set.of-duplicate", () -> Set.of("a", "a"));
        test("Set.of-null", () -> Set.of((String) null));
        test("Set.copyOf-null", () -> Set.copyOf(Arrays.asList("a", null)));
        System.out.println("copyOf-duplicate-size=" +
                Set.copyOf(Arrays.asList("a", "a")).size());

        Set<String> nullableMutable = Stream.of("a", null)
                .collect(Collectors.toCollection(HashSet::new));
        System.out.println("explicit-null=" + nullableMutable.contains(null));
        nullableMutable.add("b");
        System.out.println("explicit-size=" + nullableMutable.size());
    }
}
~~~

Run:

~~~bash
javac --release 10 SetFactoryContrastDemo.java
java SetFactoryContrastDemo
~~~

Stdout:

~~~text
dedup-size=2
contains-alpha=true
Set.of-duplicate=IllegalArgumentException
Set.of-null=NullPointerException
Set.copyOf-null=NullPointerException
copyOf-duplicate-size=1
explicit-null=true
explicit-size=3
~~~

The program clearly distinguishes four behaviors:

1. `toUnmodifiableSet` **merges** duplicate `"alpha"` strings; does not throw on duplicates.
2. `Set.of("a", "a")` **rejects duplicate elements** with `IllegalArgumentException` immediately at creation.
3. `Set.of` and `Set.copyOf` also **reject null** with `NullPointerException`.
4. `Set.copyOf(Arrays.asList("a", "a"))` **merges duplicate elements**, size 1. This duplicate handling is closer to the collector than `Set.of` is.
5. `toCollection(HashSet::new)` creates a concrete mutable set. `HashSet` accepts one `null` and allows adding `"b"`, yet **is not** an equivalent substitute for an unmodifiable, non-null set.

Note: checks intentionally print size and `contains`, not relying on iteration order from `toUnmodifiableSet`, `Set.copyOf`, or `Set.of`.

## 8. Common Mistakes When Handling Null in Pipelines

### Mistake A — Thinking the Collector Automatically Skips Null

~~~java
// WRONG if data can contain null:
var tags = values.stream()
        .collect(Collectors.toUnmodifiableSet());
~~~

If `values` is a `List` containing null, the result is not a null-free set; `collect` throws `NullPointerException`. To drop null, write `filter(Objects::nonNull)` explicitly.

### Mistake B — Only Filtering Null Before a Mapper That Can Return Null

~~~java
// Unsafe when resolve can return null:
var tags = values.stream()
        .filter(Objects::nonNull)
        .map(this::resolve)
        .collect(Collectors.toUnmodifiableSet());
~~~

`resolve` is a **hypothetical application method**, not built into Java. If it returns null when data is missing, the collector still fails. Filter null **after `map`** or design `resolve` to return a type/value with a non-null contract.

### Mistake C — Using `distinct()` and Thinking Null Disappears

`distinct()` only removes duplicate elements by `equals`; if a stream contains null, one null element can still remain. Example:

~~~java
// Still contains null after distinct:
Stream.of("a", null, null).distinct()
        .collect(Collectors.toUnmodifiableSet()); // NullPointerException
~~~

This is an illustrative snippet. **Deduplicate does not mean filter non-null**. To remove null, use `filter(Objects::nonNull)`.

### Mistake D — Replacing Null with Empty String and Assuming It Valid

~~~java
var tags = values.stream()
        .map(value -> Objects.requireNonNullElse(value, ""))
        .collect(Collectors.toUnmodifiableSet());
~~~

This has no nulls so collection succeeds, yet it can introduce **an empty tag**, corrupting the data model. Decide whether “no value” should be **dropped**, **represented by a meaningful default**, or **reported as an error**.

### Mistake E — Confusing `UnsupportedOperationException` with `NullPointerException`

- `NullPointerException` when the collector encounters a `null` element: **invalid input** for `toUnmodifiableSet`.
- `UnsupportedOperationException` when attempting to mutate the resulting set: **unsupported operation** on an already successfully created unmodifiable set.
- `IllegalArgumentException` from `Set.of` when passed duplicates: **`Set.of`'s own factory rule**, not `toUnmodifiableSet`'s duplicate rule.

Catching the wrong exception to “handle null” accomplishes nothing. Inspect the exact step and API throwing the error.

### Mistake F — Assuming the Resulting Set Is Ordered

Even when the initial stream has a stable encounter order, `toUnmodifiableSet` is an *unordered Collector*. Do not use `Set.toString()` directly in string-comparison unit tests, as order is not guaranteed. To test contents, compare sets with `equals` or check `size`/`contains`. If consistent printing is required, use `new TreeSet<>(result)` for sortable elements.

## 9. Choosing a Solution Based on Application Requirements

| Real Requirement | Suggested Approach | Caveats |
| --- | --- | --- |
| A null field means “no tag” | `filter(Objects::nonNull)` before `toUnmodifiableSet` | If a subsequent mapper can emit null, filter after the mapper |
| Null is a data contract error | `Objects.requireNonNull(value, "...")` or input validation | Avoid silently dropping missing data |
| Null should become a meaningful default tag | `Objects.requireNonNullElse(value, defaultTag)` | Default tag must be non-null and domain-valid; duplicates merge |
| Need an unmodifiable, null-free Set | `collect(Collectors.toUnmodifiableSet())` | Collector still rejects null; normalize upstream |
| Need an add/remove-capable set intentionally allowing null | `collect(Collectors.toCollection(HashSet::new))` | Result is mutable, differing from `toUnmodifiableSet` contract |
| Already have a collection, want an unmodifiable set | `Set.copyOf(collection)` | Still throws NPE if source has null; merges duplicates |
| Know unique elements directly in code | `Set.of(a, b, ...)` | Rejects null; duplicates throw IAE |
| Need to preserve order and duplicates | See `List` and appropriate collector | `toUnmodifiableList` also rejects null yet preserves duplicates and encounter order |
| Need a specific rule to select an object in an equal group | Design an explicit merge/selection step | `toUnmodifiableSet` does not promise first/last element |

A real-world pipeline should read like a **data contract**: read source → normalize → define null handling → filter invalid values → collect into an unmodifiable set.

Example for a list of tags imported externally:

~~~java
Set<String> tags = rawTags.stream()
        .filter(Objects::nonNull)
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .collect(Collectors.toUnmodifiableSet());
~~~

This is a snippet inside a method where `rawTags` is a `Collection<String>`. The result contains no null, no empty tags, and disallows adding/removing elements through the returned reference. If **case-insensitive** tag comparison is needed, add `map(s -> s.toLowerCase(Locale.ROOT))` with `Locale` imported; that is a separate domain decision, not a collector rule.

### When Should You Not Drop Null?

Do not automatically call `filter(Objects::nonNull)` in every situation:

- If a product code is allowed to be absent, dropping null may fit.
- If a record is required to have a product code yet the source returns null, silently dropping it causes **data loss and hides bugs**; validate instead.
- If null carries a distinct meaning (e.g., “unspecified”), use an **explicit model value** or `Optional` at an appropriate boundary instead of pushing null straight into a non-null collector.

What needs to be controlled is **data semantics**; `toUnmodifiableSet` simply enforces one technical rule: no null elements accepted.

## 10. Designing Tests for `toUnmodifiableSet`

To guard code against regressions when data or mappers change, test at least:

1. **Normal data:** 2–3 distinct strings → set contains the exact elements, without relying on iteration order.
2. **Null from source:** `Stream` contains a null → `collect` must throw `NullPointerException`.
3. **Null produced by mapper:** source has no null yet mapper returns null → still throws `NullPointerException`.
4. **Chosen null handling:** `filter` drops null or `requireNonNullElse` replaces null → no null remains in the set; verify contents via membership.
5. **Duplicate elements:** a string appears multiple times → exactly one element by `equals`; do not expect `IllegalArgumentException`.
6. **Unmodifiability:** attempt `add`/`remove` to confirm unsupported operations.
7. **Empty input:** `Stream.empty()` → empty set, no NPE thrown.
8. **Non-fixed order:** do not assert directly against `Set.toString()` when containing multiple elements.
9. **Invalid domain values:** if empty strings, whitespace, or unnormalized codes are disallowed, test cleaning steps separately instead of blaming the collector.

In JUnit unit tests, you can use `assertThrows(NullPointerException.class, () -> stream.collect(Collectors.toUnmodifiableSet()))`; that snippet requires adding the JUnit dependency. The programs in this lesson use plain Java so they run with no external dependencies.

## 11. Self-Check Questions

**Question 1.** What set does `Stream.of("a", null, "b").collect(Collectors.toUnmodifiableSet())` return?

**Question 2.** Does `Stream.of("a", "a").collect(Collectors.toUnmodifiableSet())` throw `IllegalArgumentException` or produce one element?

**Question 3.** Is filtering null before a mapper that can return null enough to guarantee no error?

**Question 4.** If null occurring is a business error, should you use `filter(Objects::nonNull)` or validation?

**Question 5.** Does `Collectors.toSet()` promise the result is always a `HashSet` capable of holding null and being modified?

**Question 6.** How does `Set.of("a", "a")` differ from `toUnmodifiableSet` in handling duplicates?

**Question 7.** With `Stream.of("a", null, null).distinct()`, is calling `collect(Collectors.toUnmodifiableSet())` safe?

**Question 8.** If multiple nulls are converted to `"unknown"` before collecting, how many `"unknown"` elements are in the set?

**Answers:**

1. Returns no set; throws `NullPointerException` because the collector receives null.
2. One element `"a"`; duplicates are merged.
3. Not yet; you must ensure the final output reaching the collector is non-null, e.g., filter or validate after the mapper.
4. Explicit validation, avoiding silent loss of invalid data.
5. No; the specification guarantees neither implementation class nor mutability for `toSet`.
6. `Set.of` throws `IllegalArgumentException` on duplicate elements, whereas `toUnmodifiableSet` merges duplicates.
7. No; `distinct` does not remove all nulls, so the collector still throws NPE.
8. One `"unknown"` element because a Set keeps only one value for equal elements.

## 12. Current Specification References

- **Oracle Javadoc `Collectors.toUnmodifiableSet` (Java 26):** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html#toUnmodifiableSet()
- **Oracle Javadoc `Collectors.toSet` and `toCollection`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html
- **Oracle Javadoc `Set`, `Set.of`, and `Set.copyOf`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Set.html
- **Oracle Java Collections Guide — Unmodifiable Collections:** https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html
- **Java 10 Javadoc `Collectors.toUnmodifiableSet` (introduction milestone):** https://docs.oracle.com/javase/10/docs/api/java/util/stream/Collectors.html

**Remember:** `Collectors.toUnmodifiableSet()` **does not skip null**. If any element reaching the collector is null—either from the source or produced by a mapper—collection throws `NullPointerException`. Decide to **drop, replace, or report an error** based on the data contract before collecting into an unmodifiable set; do not confuse null with duplicates or with mutating the `Set` after creation.