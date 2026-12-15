# The `null` Rule of `Collectors.toUnmodifiableList()` in Java 10+

*Parent topic: List and Set Collectors. This lesson focuses on how `toUnmodifiableList` handles `null` elements, its relationship with Stream pipelines, data-handling options, and differences from modern List-creation APIs. All complete programs run on JDK 17 or later; the content uses only knowledge and APIs still applicable in modern Java.*

## 1. Objectives and Most Important Principle

After this lesson, you can:

1. Explain why `stream.collect(Collectors.toUnmodifiableList())` **throws `NullPointerException` if any output element is `null`**.
2. Distinguish **a non-null Stream reference containing a `null` element** from **a `null` reference to the Stream itself**, and distinguish `null` errors from the resulting List not supporting modifications.
3. Understand that `Collectors.toUnmodifiableList()` is a **Collector** used by the terminal operation `collect(...)`; data errors surface during pipeline execution, not when merely declaring a lazy intermediate step.
4. Know how to filter, replace, or reject `null` **intentionally** without silently dropping important data.
5. Compare `Collectors.toUnmodifiableList()`, `Stream.toList()`, `Collectors.toList()`, `List.copyOf()`, `List.of()`, and `toCollection(ArrayList::new)`.
6. Understand that `unmodifiable` is a contract of the List structure; mutable elements inside can still change.
7. Correctly read generic types, element order, duplicate values, and the risk of introducing `null` in `map` or downstream collectors.

**Rule to remember:** `Collectors.toUnmodifiableList()` creates an unmodifiable List and **does not accept any `null` element**. If collection encounters a `null` element, the operation throws `NullPointerException`; it neither silently skips `null` nor turns `null` into an empty string.

```java
// Illustrative snippet inside a method:
var source = java.util.Arrays.asList("A", null, "B");

var valid = source.stream()
        .filter(java.util.Objects::nonNull)
        .collect(java.util.stream.Collectors.toUnmodifiableList());
// valid: List<String> containing [A, B]

// var invalid = source.stream()
//         .collect(java.util.stream.Collectors.toUnmodifiableList());
// At runtime: NullPointerException because the source contains a null element.
```

The source uses `Arrays.asList` because it can hold `null`. You cannot use `List.of("A", null, "B")` to create the source in this example: `List.of` already rejects `null` **at List creation time**, before the Stream is formed.

## 2. Generic Signature: A Collector Producing `List<T>`

API signature:

```java
public static <T> Collector<T, ?, List<T>> toUnmodifiableList()
```

This is the static method signature in `java.util.stream.Collectors`, not a standalone declaration to compile as a program. `Collectors.toUnmodifiableList()` has been available since Java 10.

| Component | Meaning |
| --- | --- |
| `<T>` | Type of elements being collected |
| `Collector<T, ?, List<T>>` | Collector accepting elements of type `T` and producing a `List<T>` result |
| `?` | Hidden internal accumulator type; callers do not need to know it |
| `toUnmodifiableList()` | Factory method returning a Collector; does **not** perform collection yet |
| `stream.collect(...)` | Terminal operation using the Collector to build the result |

Example:

```java
var names = java.util.List.of("An", "Binh");
var result = names.stream()
        .collect(java.util.stream.Collectors.toUnmodifiableList());
// result has type List<String>
```

Type parameters are still checked at compile time. `var` only infers `List<String>` from the `collect(...)` expression; it does not make typing dynamic, nor does it scan all data for `null` before the terminal operation runs.

**Note:** A variable of type `String` or `List<String>` in Java does not guarantee every reference inside it is non-`null`. The generic type system allows a reference stream `Stream<String>` to emit `null` elements; this collector enforces the stricter contract at runtime.

## 3. Why Does `null` Appear in a Pipeline?

`null` can come from many sources, not only when a developer explicitly inserts it into a List:

- Data loaded from a database or API with optional attributes.
- `Map.get(key)` returning `null` when no mapping exists (or when mapped to `null` in Maps that permit it).
- A `map` returning `null` if an expression finds no result.
- A transformation on input data producing `null` values in conditional branches.
- A source list created via `Arrays.asList(...)` or `ArrayList` containing `null`.
- A downstream collector such as `mapping(...)` passing a `null` value into `toUnmodifiableList` even when all initial source elements are non-null.

Transformation step example:

```java
// Illustrative snippet inside a method:
var words = java.util.List.of("java", "unknown");
var transformed = words.stream()
        .map(word -> word.equals("unknown") ? null : word.toUpperCase());
// transformed is Stream<String>; the map step can emit null

// The following line, if executed, will throw NullPointerException:
// var result = transformed.collect(Collectors.toUnmodifiableList());
```

Creating `words` with `List.of` only guarantees the **initial source** has no `null`. It **does not guarantee** that subsequent `map` or `flatMap` steps will not emit `null` elements.

### 3.1. Is `null` an Element or the Stream Itself?

Two distinct cases:

```java
// There is a Stream object, but inside it is a null element:
var streamWithNull = java.util.stream.Stream.of("A", null, "B");

// The Stream reference variable itself is null:
java.util.stream.Stream<String> missingStream = null;
```

With `streamWithNull.collect(Collectors.toUnmodifiableList())`, the cause is **a `null` element rejected by the collector**. With `missingStream.collect(...)`, calling a method on a `null` reference causes `NullPointerException` **before the Collector is ever used**. The exception class name is the same, but the location and fix differ.

Similarly, `Collectors.toUnmodifiableList()` returns a Collector object, not a List you can add elements to. Merely creating the Collector without calling `collect` does not traverse any elements from the Stream.

## 4. Complete Program: Rejecting Null Then Intentionally Filtering

Create the file **`NullCollectorDemo.java`**:

```java
import java.util.Arrays;
import java.util.Objects;
import java.util.stream.Collectors;

public class NullCollectorDemo {
    public static void main(String[] args) {
        var raw = Arrays.asList(
                "  An  ", null, "  ", "Binh", "An");

        try {
            raw.stream()
                    .collect(Collectors.toUnmodifiableList());
        } catch (NullPointerException ex) {
            System.out.println("raw-rejected=true");
        }

        var cleaned = raw.stream()
                .filter(Objects::nonNull)
                .map(String::strip)
                .filter(s -> !s.isBlank())
                .collect(Collectors.toUnmodifiableList());

        System.out.println("cleaned=" + cleaned);
        System.out.println("sourceSize=" + raw.size());

        try {
            cleaned.add("Chi");
        } catch (UnsupportedOperationException ex) {
            System.out.println("add-blocked=true");
        }
    }
}
```

Compile and run:

```bash
javac --release 17 NullCollectorDemo.java
java NullCollectorDemo
```

Stdout:

```text
raw-rejected=true
cleaned=[An, Binh, An]
sourceSize=5
add-blocked=true
```

Explanation in order:

1. `Arrays.asList(...)` creates a 5-element source list, one of which is `null`.
2. The first `collect(toUnmodifiableList())` **throws `NullPointerException`**, which is caught so the demo continues. No valid result List is produced from that failed collection.
3. In the second pipeline, `filter(Objects::nonNull)` drops the `null` element **before** calling `String::strip`, avoiding calling a method on a null reference.
4. `strip` removes leading and trailing whitespace; `filter(s -> !s.isBlank())` drops whitespace-only strings.
5. The resulting List is `[An, Binh, An]`: both `"An"` strings are kept because **List allows duplicate values**; the collector does not run `distinct()`.
6. `sourceSize=5` shows the pipeline does not mutate the source list.
7. `cleaned.add("Chi")` is rejected with `UnsupportedOperationException`. This is an error from **trying to mutate an unmodifiable List**, distinct from the collector's `null` error.

Important: dropping `null` is a **business decision** in this example. If each position corresponds to a record, a payment, or a column that must be preserved, dropping `null` can cause data loss and wrong counts. In that case, validate and report a specific error, or represent missing data explicitly.

## 5. Distinguishing from Other List-Creation APIs

Modern APIs can all create lists, yet their **contracts with `null` differ**:

| API | Usage | `null` elements? | Modifiable result? |
| --- | --- | --- | --- |
| `Collectors.toUnmodifiableList()` | `stream.collect(...)` | **No**; throws `NullPointerException` | No |
| `Stream.toList()` (Java 16+) | `stream.toList()` | Can retain `null` | No |
| `List.copyOf(collection)` (Java 10+) | `List.copyOf(source)` | **No**; throws `NullPointerException` | No |
| `List.of(...)` (Java 9+) | `List.of("A", "B")` | **No**; throws `NullPointerException` | No |
| `Collectors.toList()` | `stream.collect(...)` | No null-rejection rule like the collector in row 1; do not use for validation | API does not guarantee mutability or concrete List type |
| `Collectors.toCollection(ArrayList::new)` | `stream.collect(...)` | `ArrayList` allows `null` | Yes, a mutable `ArrayList` |

A dedicated note on `Stream.toList()`: it is a **Stream method**, not `Collectors.toList()`. They differ in API, release version, and contract of the returned List. `Stream.toList()` produces an unmodifiable result list; `Collectors.toList()` makes no specific guarantee on whether the result list is modifiable. Do not infer they are the same just because both read as “to list”.

### 5.1. Program Comparing Null Policies

Create **`CollectorComparisonDemo.java`**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

public class CollectorComparisonDemo {
    public static void main(String[] args) {
        var source = Arrays.asList("A", null, "B");

        var streamList = source.stream().toList();
        System.out.println("stream-toList=" + streamList);

        try {
            source.stream()
                    .collect(Collectors.toUnmodifiableList());
        } catch (NullPointerException ex) {
            System.out.println("collector-rejects-null=true");
        }

        try {
            List.copyOf(streamList);
        } catch (NullPointerException ex) {
            System.out.println("copyOf-rejects-null=true");
        }

        var filtered = source.stream()
                .filter(Objects::nonNull)
                .collect(Collectors.toUnmodifiableList());
        System.out.println("filtered=" + filtered);

        var replaced = source.stream()
                .map(value -> Objects.requireNonNullElse(
                        value, "UNKNOWN"))
                .collect(Collectors.toUnmodifiableList());
        System.out.println("replaced=" + replaced);
    }
}
```

Run:

```bash
javac --release 17 CollectorComparisonDemo.java
java CollectorComparisonDemo
```

Stdout:

```text
stream-toList=[A, null, B]
collector-rejects-null=true
copyOf-rejects-null=true
filtered=[A, B]
replaced=[A, UNKNOWN, B]
```

From the output:

- `Stream.toList()` allows creating an unmodifiable List containing `null` in the example.
- `Collectors.toUnmodifiableList()` rejects the `null` element.
- `List.copyOf(...)` also rejects `null` elements, even when the source list is already unmodifiable.
- `filter(Objects::nonNull)` **reduces the element count** from 3 to 2.
- `Objects.requireNonNullElse(value, "UNKNOWN")` **preserves count and positions**, replacing `null` with a chosen value. The fallback value passed to `requireNonNullElse` must also be non-`null`.

Do not treat replacing with `"UNKNOWN"` as the right default in every domain. In business systems, a default value must be valid and must not mask data errors.

### 5.2. Why Must `source.stream()` Be Called Again?

In the comparison program, each collection operation calls a **fresh** `source.stream()`. A Java Stream belongs to one pipeline and cannot be reused after a terminal operation. Do not write:

```java
// Incorrect usage:
var stream = source.stream();
var first = stream.toList();
// var second = stream.collect(Collectors.toUnmodifiableList());
// The Stream was already consumed at toList().
```

The same source collection can create multiple independent Streams, but a single Stream object must not be consumed twice. Even if the first collection throws an exception, do not reuse a Stream that has already started operating.

## 6. Three Strategies for Handling Null: Drop, Replace, or Reject

**No single strategy fits every problem.** The collector rule says the result must not contain `null`, but the application must decide how to handle missing data.

### 6.1. Dropping Null Elements When Business Rules Permit

```java
var nonNullNames = rawNames.stream()
        .filter(java.util.Objects::nonNull)
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

This is an **illustrative snippet** inside a method, with `rawNames` being an existing `Collection<String>`. Use this only when absence is allowed to be discarded and original positions do not need to be kept. For instance, a list of optional tags may drop empty values by business definition.

If you also want to drop empty/blank strings, add a separate condition:

```java
var validNames = rawNames.stream()
        .filter(java.util.Objects::nonNull)
        .map(String::strip)
        .filter(s -> !s.isBlank())
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

`null` and `""` are not the same; `Objects::nonNull` drops only `null`. `String::strip` is called **after** the null filter to avoid `NullPointerException` directly inside `map`.

### 6.2. Replacing Null with a Valid Value

When every element position must be preserved and the domain has a clear default value:

```java
var normalizedNames = rawNames.stream()
        .map(name -> java.util.Objects.requireNonNullElse(
                name, "UNKNOWN"))
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

These are illustrative snippets requiring a `rawNames` variable. Every element after `map` is non-`null` if the fallback is non-`null`. Do not use `"UNKNOWN"` as a fake value when the system must distinguish “missing information” from “real value present”.

In an appropriate domain, a record or enum can represent the missing-data state instead of `null`:

```java
// Data design illustration:
enum NameStatus { PRESENT, MISSING }
```

However, only add marker types if they fit the API contract; do not turn every small transformation into an unnecessary state hierarchy.

### 6.3. Rejecting Null Data and Providing Error Context

`Collectors.toUnmodifiableList()` already rejects null, yet a `NullPointerException` at the end of a pipeline may not reveal **which input record** was invalid. If a missing name is a business error, validate at the data-ingestion boundary or right at the transformation step:

```java
// Illustrative snippet inside a method:
var checkedNames = rawNames.stream()
        .map(name -> java.util.Objects.requireNonNull(
                name, "name must not be null"))
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

`Objects.requireNonNull` returns the reference itself if valid; if `null`, it throws `NullPointerException` with the specified message. This ensures the contract is checked **before the Collector output** and states intent clearly. If you need line number, record ID, or specific field names, validate with that context instead of placing the entire burden on the collector.

In application APIs, input errors can be translated into an appropriate exception at the **validation boundary**, but do not catch and swallow all `NullPointerException`s: that exception could stem from other programming bugs, not only user data.

### 6.4. Using `Stream.ofNullable` When Absence Corresponds to 0 or 1 Element

`Stream.ofNullable(value)` (Java 9+) returns an empty Stream if `value == null`, or a Stream containing exactly one element if non-null. It is useful when you want to **intentionally drop absent values**:

```java
var names = java.util.Arrays.asList("A", null, "B");

var nonNull = names.stream()
        .flatMap(java.util.stream.Stream::ofNullable)
        .collect(java.util.stream.Collectors.toUnmodifiableList());
// [A, B]
```

This is another way to express `filter(Objects::nonNull)` when each source element maps to 0 or 1 output element. It is not an error-handling substitute for validation.

## 7. Filter Placement Matters: `map` Can Reintroduce Null

Do not assume a single `filter(Objects::nonNull)` at the start of the pipeline guarantees later steps will never emit null:

```java
// Source data has no null:
var source = java.util.List.of("A", "B");

var transformed = source.stream()
        .filter(java.util.Objects::nonNull)
        .map(s -> s.equals("B") ? null : s);
// transformed can emit null from the map step.
```

Collecting with `toUnmodifiableList` fails. If you want to drop missing elements after `map`, you must filter **after the step that produces null**:

```java
var safe = source.stream()
        .map(s -> s.equals("B") ? null : s)
        .filter(java.util.Objects::nonNull)
        .collect(java.util.stream.Collectors.toUnmodifiableList());
// [A]
```

Create file **`NullAfterMapDemo.java`**:

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

public class NullAfterMapDemo {
    public static void main(String[] args) {
        var source = List.of("A", "B");

        try {
            source.stream()
                    .filter(Objects::nonNull)
                    .map(s -> s.equals("B") ? null : s)
                    .collect(Collectors.toUnmodifiableList());
        } catch (NullPointerException ex) {
            System.out.println("mapping-can-reintroduce-null=true");
        }

        var fixed = source.stream()
                .map(s -> s.equals("B") ? null : s)
                .filter(Objects::nonNull)
                .collect(Collectors.toUnmodifiableList());

        System.out.println("final=" + fixed);
    }
}
```

Run:

```bash
javac --release 17 NullAfterMapDemo.java
java NullAfterMapDemo
```

Stdout:

```text
mapping-can-reintroduce-null=true
final=[A]
```

**Lesson:** the constraint “elements passed to `toUnmodifiableList` must be non-null” must hold at the **output of the entire pipeline**, not just at the initial source. When using a `mapping` downstream collector or complex data joins, you must also consider the elements actually reaching the final collector.

## 8. Lazy Evaluation, Terminal Operations, and Exception Timing

`filter`, `map`, `flatMap`, and many Stream operations are **intermediate operations**, typically lazy. They build the pipeline without starting element traversal yet. `collect(...)` is the **terminal operation** that triggers processing.

```java
var source = java.util.Arrays.asList("A", null, "B");

var pipeline = source.stream()
        .map(s -> s == null ? null : s.toLowerCase());
// Up to this point, elements have not necessarily been traversed.

// When the next line runs, the pipeline can emit null and the collector rejects it:
// var names = pipeline.collect(Collectors.toUnmodifiableList());
```

Two kinds of `NullPointerException` can be observed:

1. An error **inside an intermediate operation**, such as `.map(String::trim)` receiving `null` and invoking a method on it.
2. An error **from the Collector rejecting a null element**, even if earlier operations handled `null` without calling a method on it.

Do not rely on the exact timing of internal create/store/return steps to write logic; collectors may use different accumulation, combining, and finishing mechanisms. The key contract is that **no `toUnmodifiableList` result can succeed if the output contains a null element**.

Especially with parallel Streams, do not assume elements are processed in a fixed execution order or that errors always point to the first null element. If you need to report data errors by deterministic ID/position, validate and construct messages at the data boundary with a consistent handling strategy.

### 8.1. Errors Can Happen Even When the Source List Is Non-Null

Example:

```java
var source = java.util.List.of("first", "missing");

var nullableValues = source.stream()
        .map(s -> s.equals("missing") ? null : s);
// Stream<String> can emit a null element.
```

In this example, the source collection, the Stream itself, and all source strings are non-null; yet the lambda intentionally returns null. When debugging errors, trace **types and values after each transformation step**, not just conditions on the source collection.

## 9. Unmodifiable Does Not Mean Deeply Immutable

The result of `toUnmodifiableList` does not support `add`, `remove`, `set`. However, it still holds references to existing element objects.

```java
var value = new StringBuilder("draft");

var list = java.util.stream.Stream.of(value)
        .collect(java.util.stream.Collectors.toUnmodifiableList());

value.append("-edited");
System.out.println(list.get(0)); // draft-edited
```

The list cannot have elements added or removed, yet the `StringBuilder` contents change through the shared reference. This is **shallow structural immutability**, not a deep freeze.

If elements must be immutable per business rules, use immutable value types or copy mutable elements according to your application's contract before collecting. With `String` elements, they are immutable, making this simpler.

`final var list = ...` only prevents **reassigning the `list` variable**; it does not make objects inside immutable. Similarly, resulting Lists are not automatically safe for arbitrary concurrent mutations on the element objects.

## 10. Encounter Order, Duplicates, and Parallel Streams

`Collectors.toUnmodifiableList` collects elements in **encounter order** if the Stream has a defined traversal order. It **does not remove duplicate elements**:

```java
var result = java.util.List.of("A", "B", "A").stream()
        .collect(java.util.stream.Collectors.toUnmodifiableList());
// [A, B, A]
```

If business logic needs deduplication, use `distinct()` before the terminal operation. Be aware that `distinct()` relies on `equals` and can impact performance/order, especially on parallel sources.

Without a defined order at the source, do not expect the list to have a specific order. `unordered()` or source collections lacking an encounter order can lead to unstable result ordering.

With a parallel Stream **that has an encounter order**, the collector still constructs the List in source order. Example:

```java
var ordered = java.util.stream.IntStream.range(0, 5)
        .parallel()
        .mapToObj(n -> "v" + n)
        .collect(java.util.stream.Collectors.toUnmodifiableList());
// [v0, v1, v2, v3, v4]
```

Do not rely on **lambda execution order** to deduce the order of the resulting list. When running in parallel, avoid arbitrary side effects in `map`, `filter`, or `peek` to update a shared list. And whether running sequentially or in parallel, `null` elements are still rejected by `toUnmodifiableList`.

### 10.1. Set Collector Does Not Share List's Duplicate Semantics

`Collectors.toUnmodifiableSet()` also belongs to the unmodifiable collector family and rejects `null` elements, yet a **Set** does not hold duplicates by `equals`. For duplicate elements, do not assume any specific representative is kept, and no Set ordering is guaranteed.

If you need to preserve duplicates and order, use a List collector; if you need a set of distinct values, use a Set per the problem's contract. **Do not switch from List to Set just to avoid handling null**: both unmodifiable collectors reject null.

## 11. Complete Example: Mutable Elements, Order, and Empty Data

Create **`ShallowAndOrderDemo.java`**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public class ShallowAndOrderDemo {
    public static void main(String[] args) {
        var element = new StringBuilder("draft");
        var frozen = Stream.of(element)
                .collect(Collectors.toUnmodifiableList());

        element.append("-edited");
        System.out.println("element=" + frozen.get(0));

        var ordered = IntStream.range(0, 5)
                .parallel()
                .mapToObj(n -> "v" + n)
                .collect(Collectors.toUnmodifiableList());

        System.out.println("parallel-ordered=" + ordered);

        var empty = Stream.<String>empty()
                .collect(Collectors.toUnmodifiableList());
        System.out.println("empty=" + empty);

        var nullable = Arrays.asList("A", null, "B");
        var withoutNull = nullable.stream()
                .flatMap(Stream::ofNullable)
                .collect(Collectors.toUnmodifiableList());

        System.out.println("ofNullable=" + withoutNull);
    }
}
```

Run:

```bash
javac --release 17 ShallowAndOrderDemo.java
java ShallowAndOrderDemo
```

Stdout:

```text
element=draft-edited
parallel-ordered=[v0, v1, v2, v3, v4]
empty=[]
ofNullable=[A, B]
```

Observations:

- The resulting List disallows structural modification, yet the `StringBuilder` is shared.
- `IntStream.range(0, 5)` has an encounter order; parallel collection preserves this order in the List.
- An empty Stream **has no `null` elements**, so `toUnmodifiableList` returns a valid empty list.
- `Stream.ofNullable` yields 0 or 1 element per call; `flatMap` helps drop null values as a design decision.

## 12. Integrating into Business Code: Choose the Contract Before the Collector

A business pipeline often has multiple stages: load data, normalize, validate, transform, then produce the result. When choosing `toUnmodifiableList`, establish **a clear null policy at the API boundary**:

| Context | Suggested Policy | Reason |
| --- | --- | --- |
| List of optional suggested tags | Can filter `null` | Dropping absent values does not lose mandatory records |
| Mandatory order identifier | Reject and report error | Must not silently drop orders |
| Display name with specified fallback | Replace `null` with valid value | Preserves record count and provides a displayable name |
| Optional field whose absence carries business meaning | Consider `Optional` or a state model | Avoids implicitly turning “unknown” into a fake string |
| Data needing to distinguish `null` from real values | Choose an API/model supporting that, not this collector directly | `toUnmodifiableList` does not accept null |
| Result must be independent of caller add/remove | Use an unmodifiable List with normalized elements | Clear structural contract |

Example of a method accepting only valid codes:

```java
// Illustrative snippet inside a class:
static java.util.List<String> normalizeRequiredCodes(
        java.util.Collection<String> source) {
    java.util.Objects.requireNonNull(source, "source");

    return source.stream()
            .map(code -> java.util.Objects.requireNonNull(
                    code, "code is required").strip())
            .filter(code -> !code.isBlank())
            .collect(java.util.stream.Collectors.toUnmodifiableList());
}
```

Here `null` is rejected while blank strings are filtered out; **these are two distinct decisions**. If blank strings are also errors rather than optional values, do not use `filter`; instead validate for blank and throw an appropriate exception. Remember to check length limits, syntax, or uniqueness if the domain contract requires them; `toUnmodifiableList` does not validate those automatically.

### 12.1. Null on an Attribute vs. Null for the Whole Object

Suppose an `Order` has a `referenceCode()` property. Even if every `Order` in the Stream is non-null, the property might be absent:

```java
// Illustrative snippet: orders is a suitable Collection<Order>
var codes = orders.stream()
        .map(Order::referenceCode)
        .filter(java.util.Objects::nonNull)
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

If the reference code is mandatory, `filter` would hide a data error; replace it with contextual validation:

```java
var codes = orders.stream()
        .map(order -> java.util.Objects.requireNonNull(
                order.referenceCode(), "missing reference code"))
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

Both snippets are illustrative only inside a class/method with a suitable `Order`. Proper usage depends on the business contract: **dropping or reporting an error** is a design choice, not a mere syntax substitution.

## 13. Debugging a `NullPointerException` at `collect`

When a stack trace mentions Collector or `toUnmodifiableList`:

1. **Verify which collector is actually used.** `toUnmodifiableList` differs from `toList`; skimming “to list” in documentation can mislead.
2. **Distinguish a null Stream reference from a null element.** If the Stream is null, the method call fails immediately; if only an element is null, the pipeline may run until the terminal operation and the collector rejects it.
3. **Inspect every `map`/`flatMap` step.** A null-free source does not guarantee lambda outputs are non-null.
4. **Determine the business policy.** Is null valid to drop, has a fallback, or must trigger an error?
5. **Validate with context before the collector.** If you need to know which ID/row failed, include the ID in the message at the appropriate transformation point.
6. **Do not rely on side effects in `peek` to prove every element ran.** Certain optimizations and short-circuiting operations can skip unnecessary work; parallel streams do not promise a fixed execution order.
7. **Check nested collectors.** `Collectors.mapping(mapper, Collectors.toUnmodifiableList())` still rejects null if `mapper` emits null.
8. **Do not use a list from a failed collection.** The terminal operation does not return a completed result List; create a fresh Stream from the source after handling the data error.

### 13.1. Nested Collectors Do Not Bypass the Null Rule

Example:

```java
// Illustrative snippet inside a method:
var source = java.util.List.of("a", "missing");

var result = source.stream().collect(
        java.util.stream.Collectors.mapping(
                s -> s.equals("missing") ? null : s,
                java.util.stream.Collectors.toUnmodifiableList()));
// At runtime: NullPointerException
```

`Collectors.mapping` simply transforms elements before passing them to the downstream collector. The rules of `toUnmodifiableList` still apply. If you want to drop null mapping results, place an appropriate filter step in the Stream before collecting or choose another downstream collector if policy demands it.

## 14. Misconceptions to Avoid

| Misconception | Correct Rule |
| --- | --- |
| “`toUnmodifiableList` automatically drops `null` elements.” | No; it throws `NullPointerException` |
| “An unmodifiable list cannot contain `null`.” | Not true in general: `Stream.toList()` can retain null while still being unmodifiable |
| “`List.of("A", null)` is a good source to test the collector.” | Wrong: `List.of` throws NPE when building the source |
| “`filter(Objects::nonNull)` at the start guarantees safety for the whole pipeline.” | Later steps such as `map` can reintroduce null |
| “Using `var` makes Java guarantee elements are non-null.” | Wrong: `var` only performs static type inference |
| “`Collectors.toList()` returns a mutable List by contract.” | There is no concrete type/mutability guarantee |
| “`toUnmodifiableList` automatically deduplicates.” | No; List keeps duplicates and encounter order if present |
| “Parallel `collect` picks the failing null element in exact source order.” | Do not rely on execution order or error detection timing |
| “`UnsupportedOperationException` on `add` is the same error as NPE on collect.” | Two different contracts: mutating the List vs. element validity |
| “An unmodifiable List is deeply immutable.” | Mutable elements can still be modified via other references |
| “Catching NPE and ignoring the collect result is enough.” | Must handle input data properly instead of swallowing contract violations |
| “`Stream.toList` and `Collectors.toUnmodifiableList` are identical because both are unmodifiable.” | They differ on null rules; choose per data requirements |

## 15. Exercises with Answers

### Exercise 1 — Predicting the Exception

```java
var values = java.util.Arrays.asList("A", null, "B");
var result = values.stream()
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

**Answer:** `collect(...)` throws `NullPointerException` due to the `null` element. No valid `result` containing `[A, null, B]` can be produced from this collector.

### Exercise 2 — Same Source, Different APIs

```java
var values = java.util.Arrays.asList("A", null, "B");
var a = values.stream().toList();
// var b = values.stream()
//         .collect(Collectors.toUnmodifiableList());
```

**Answer:** `a` is the unmodifiable list `[A, null, B]`; if `b` is uncommented, that terminal operation throws `NullPointerException`. Both have static type `List<String>`, so looking at the type alone is insufficient to infer null policy.

### Exercise 3 — Filter Before or After `map`?

```java
var names = java.util.List.of("A", "B");
var result = names.stream()
        .filter(java.util.Objects::nonNull)
        .map(s -> s.equals("B") ? null : s)
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

**Answer:** still throws `NullPointerException`. `map` produces null **after** the filter step. If policy permits dropping B, filter null after `map`; if B is mandatory data, validate and report an error.

### Exercise 4 — Preserving Position Count

How do you turn `["A", null, "B"]` into `["A", "UNKNOWN", "B"]` as an unmodifiable result?

**Answer:**

```java
var result = values.stream()
        .map(v -> java.util.Objects.requireNonNullElse(v, "UNKNOWN"))
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

The fallback value must fit business rules and be non-null.

### Exercise 5 — Result List and Mutable Elements

```java
var builder = new StringBuilder("a");
var result = java.util.stream.Stream.of(builder)
        .collect(java.util.stream.Collectors.toUnmodifiableList());
builder.append("b");
```

What is `result.get(0).toString()`? **Answer:** `"ab"`, because the collector does not deep-copy the `StringBuilder` object. Yet `result.add(new StringBuilder("c"))` throws `UnsupportedOperationException`.

### Exercise 6 — Duplicate Elements

```java
var result = java.util.List.of("A", "B", "A")
        .stream()
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

**Answer:** `result` is `[A, B, A]`; List keeps both `A`s. If deduplication is needed, use `distinct()` or consider `Set` and re-evaluate ordering requirements.

### Exercise 7 — Empty Stream

```java
var result = java.util.stream.Stream.<String>empty()
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

**Answer:** returns an empty unmodifiable List `[]`. An **empty Stream** differs from a **Stream with one `null` element**.

### Exercise 8 — Nested Collector

```java
var result = java.util.List.of("ok", "missing").stream()
        .collect(java.util.stream.Collectors.mapping(
                s -> s.equals("missing") ? null : s,
                java.util.stream.Collectors.toUnmodifiableList()));
```

**Answer:** NPE from downstream `toUnmodifiableList` receiving null. `mapping` does not filter out absent values automatically.

## 16. Pre-Project Checklist

1. **Can the source contain null?** Inspect actual List/Map/APIs instead of relying on `String` or `List<T>` types.
2. **Can `map`/`flatMap` steps produce null?** Check downstream `mapping` as well.
3. **What is the null policy?** Drop, replace, or reject; decide before writing filters.
4. **Will dropping null lose record counts or positional meaning?** If yes, do not filter automatically.
5. **Do error messages need specific IDs/fields?** Validate before the collector.
6. **Need an unmodifiable list that also contains no null?** `Collectors.toUnmodifiableList()` fits once data conforms to the contract.
7. **Need to retain null inside an unmodifiable list?** Consider `Stream.toList()` or another suitable data model instead of this collector.
8. **Need to add/remove result elements?** Choose `toCollection(ArrayList::new)` or an appropriate mutable structure.
9. **Need to keep duplicates and order?** List preserves duplicates, encounter order depends on source; Set has a different contract.
10. **Can elements be mutated?** An unmodifiable List does not freeze element objects.
11. **Using a parallel Stream?** Do not rely on lambda execution order; the result has encounter order for ordered sources.
12. **Reusing a Stream already collected?** If so, create a fresh Stream from the source.
13. **Are tests written for null and empty lists?** Test cases where `map` emits null, List mutation operations, and data ordering.

**Summary:** `Collectors.toUnmodifiableList()` (Java 10+) produces an unmodifiable `List<T>` and **rejects every `null` element**. It differs from `Stream.toList()` in its null contract, from `Collectors.toList()` in its unmodifiability guarantee, and from `List.copyOf()` in taking a Collector/Stream rather than a Collection. Proper null handling is a **data decision**: choose to drop, replace, or report errors per business rules, check every transformation step before the terminal operation, and do not confuse List unmodifiability with deep element immutability.