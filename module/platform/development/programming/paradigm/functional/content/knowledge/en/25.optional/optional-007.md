# Combining Optional with Stream Without Unchecked get

When processing data in Java, a lookup may or may not find a customer; an email attribute may be present or absent; a conversion step may yield no result. `Optional<T>` expresses that **possibility of having no value** in the return type. Meanwhile, `Stream<T>` expresses **a sequence of values that can be transformed, filtered, and aggregated**.

The two concepts combine very naturally: **an Optional holds 0 or 1 element; a Stream can hold 0, 1, or many elements**. Since Java 9, `Optional.stream()` provides a direct bridge, letting us write pipelines such as:

```java
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

List<Optional<String>> candidates = List.of(
    Optional.of("An"),
    Optional.empty(),
    Optional.of("Bình")
);

List<String> names = candidates.stream()
    .flatMap(Optional::stream)
    .collect(Collectors.toList());

System.out.println(names); // [An, Bình]
```

There is no need to call `get()` and guess whether the Optional has a value. Instead, combinators such as `map`, `flatMap`, `filter`, `orElseGet`, and `orElseThrow` express **what to do in each case**.

This lesson belongs to the **Optional** chapter of the **FUNCTIONAL_PROGRAMMING** module, with a functional programming orientation: pure functions, composition, immutable data types, side effects, and practical trade-offs. The focus is not just Stream API syntax, but preserving **the meaning of missing data** during transformations: sometimes absent elements should be dropped, sometimes positions must be preserved, and sometimes missing data is actually an error that must be reported clearly.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Explain the model where `Optional<T>` is **0 or 1** value and `Stream<T>` is **0 to many** elements.
2. Use `Optional.stream()` and `Stream.flatMap(Optional::stream)` to unwrap Optional layers without calling `get()`.
3. Combine `Stream<T>.map`, `Optional.map`, and `Optional.flatMap` with matching input and output types.
4. Safely handle `Stream.findFirst()`, `findAny()`, `min()`, `max()`, and other terminal operations returning Optional.
5. Distinguish `orElse`, `orElseGet`, `orElseThrow`, `ifPresent`, and `ifPresentOrElse`.
6. Use `Stream.ofNullable`, `Optional.ofNullable`, and primitive Optionals under a clear `null` policy.
7. Explain why flattening `List<Optional<T>>` sometimes **loses information about position or absence reason**.
8. Separate expected absence from I/O errors, data errors, and programming exceptions.
9. Avoid hidden side effects in pipelines or false assumptions about lazy evaluation, ordering, and parallelism.
10. Write and test a pipeline from potentially `null` library data to a clearly typed domain result.

## 2. Type Model: An Optional Value Is a Stream of 0 or 1 Element

For a value `T`, there are two states:

```java
import java.util.Optional;

Optional<String> present = Optional.of("Java");
Optional<String> absent = Optional.empty();
```

`Optional.of("Java")` holds a non-null value; `Optional.empty()` holds no value. Java does not allow an Optional to hold `null` internally: `Optional.of(null)` throws `NullPointerException`, while `Optional.ofNullable(null)` creates an empty Optional.

Viewed by type:

\[
Optional<T> \simeq Empty \mid Present(T)
\]

While a Stream can be viewed as a computation emitting a sequence of values:

\[
Stream<T> \simeq T_1,T_2,\ldots,T_n
\]

From Java 9:

\[
Optional<T> \xrightarrow{\text{stream()}} Stream<T>
\]

with two cases:

- `Optional.empty().stream()` → empty Stream.
- `Optional.of(value).stream()` → Stream containing exactly one element `value`.

```java
import java.util.Optional;

long one = Optional.of("Java").stream().count();
long zero = Optional.<String>empty().stream().count();

System.out.println(one);  // 1
System.out.println(zero); // 0
```

### Where Is This Bridge Useful?

When a pipeline has **multiple input values** and each value can produce **0 or 1 valid result**:

```text
Source:      [A, B, C, D]
               |  |  |  |
Optional:    [A', ∅, C', ∅]
               \   |  /
Stream:       [A', C']
```

Converting `Optional` to `Stream` delegates to `flatMap` the job of emitting **zero elements** or **one element**, instead of forcing the developer to unwrap Optionals manually with `get()`.

## 3. Why Should Unchecked `get()` Be Avoided?

`Optional.get()` returns the value if present, yet throws `NoSuchElementException` when the Optional is empty.

```java
import java.util.Optional;

Optional<String> nickname = Optional.empty();

// When executed, throws NoSuchElementException:
// String value = nickname.get();
```

In real code, the call site may be far removed from where the Optional was created, making it very hard to verify whether the empty case was handled.

### Is Checking `isPresent` Then `get` Always Wrong?

No: the snippet below checks before retrieving the value:

```java
Optional<String> maybe = Optional.of("Java");

if (maybe.isPresent()) {
    // String value = maybe.get(); // Guarded, though often unnecessary.
}
```

The issue is that this style easily drags code back into manual control flow, duplicated conditionals, and lost composability. Usually there are APIs that express intent more clearly:

| Need | Suitable approach |
| --- | --- |
| Transform value if present | `map` |
| Next step also returns Optional | `flatMap` |
| Keep value if condition holds | `filter` |
| Use an existing default value | `orElse` |
| Compute default value only when needed | `orElseGet` |
| Absence is a contract error | `orElseThrow` |
| Perform an action if present | `ifPresent` |
| Handle both present and absent actions | `ifPresentOrElse` (Java 9+) |
| Convert to 0/1 element for Stream use | `stream` (Java 9+) |

**Principle:** Instead of asking "how do I get `T` no matter what?", ask **"what are the semantics when absent?"** and pick the corresponding operation.

## 4. `Optional.stream()`: Converting One Optional to a Stream

Simple example:

```java
import java.util.Optional;
import java.util.stream.Collectors;

Optional<String> code = Optional.of(" fp-01 ");

String normalized = code.stream()
    .map(String::trim)
    .map(String::toUpperCase)
    .collect(Collectors.joining());

System.out.println(normalized); // FP-01
```

If `code` is `Optional.empty()`, `collect(Collectors.joining())` in this pipeline returns an empty string because the Stream has zero elements. However, **this is the collector's policy**, not a declaration that a missing code and a blank code represent the same business state.

If the output truly needs to preserve presence/absence information, using `Optional.map` is more appropriate:

```java
Optional<String> normalizedOptional = code
    .map(String::trim)
    .map(String::toUpperCase);
```

### When to Use `stream`, When to Use `map` Directly?

- You have **one Optional** and need to transform it into **another Optional** → prefer `Optional.map`/`flatMap`.
- You need to feed an Optional into a **Stream pipeline** → `Optional.stream` is useful.
- You have a **Stream of multiple elements**, each producing an Optional → `flatMap(Optional::stream)` is a particularly expressive bridge.

Do not convert an Optional to a Stream and back to an Optional if no intermediate operation requires a Stream.

## 5. `Stream<Optional<T>>`: Flattening with `flatMap(Optional::stream)`

This is the most important pattern:

```java
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

List<Optional<Integer>> readings = List.of(
    Optional.of(12),
    Optional.empty(),
    Optional.of(8),
    Optional.of(5)
);

int sum = readings.stream()              // Stream<Optional<Integer>>
    .flatMap(Optional::stream)            // Stream<Integer>
    .mapToInt(Integer::intValue)          // IntStream
    .sum();                               // int

System.out.println(sum); // 25
```

Type diagram:

```mermaid
flowchart LR
  A["Stream<Optional<Integer>>"] -->|"flatMap(Optional::stream)"| B["Stream<Integer>"]
  B -->|"mapToInt(Integer::intValue)"| C["IntStream"]
  C -->|"sum()"| D["int"]
```

Why use `flatMap` instead of `map`?

```java
// Still nested:
// Stream<Stream<Integer>> nested =
//     readings.stream().map(Optional::stream);
```

`map(Optional::stream)` creates **a sub-Stream for each Optional**, yielding `Stream<Stream<Integer>>`. `flatMap` concatenates those sub-Streams into `Stream<Integer>`, discarding empty sub-Streams.

### Counting Present Values

```java
long presentCount = readings.stream()
    .flatMap(Optional::stream)
    .count();

System.out.println(presentCount); // 3
```

`presentCount` counts **present values**, not the original number of slots in the list (which is 4). That distinction can matter in missing-data reports.

## 6. Given `Stream<T>`: Each Element Looked Up as an Optional

Suppose we have user IDs and an email-lookup function:

```java
import java.util.Map;
import java.util.Optional;

Map<String, String> emails = Map.of(
    "U-01", "an@example.test",
    "U-03", "binh@example.test"
);

static Optional<String> lookupEmail(
        Map<String, String> source,
        String userId) {
    return Optional.ofNullable(source.get(userId));
}
```

`Map.get` returns `null` if there is no mapping for the key (and can also return null for a stored null value if the Map type permits nulls). In the example using `Map.of`, the Map disallows null values, so `null` means missing key.

Using the lookup function in a pipeline:

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> userIds = List.of("U-01", "U-02", "U-03");

List<String> foundEmails = userIds.stream()
    .map(id -> lookupEmail(emails, id))  // Stream<Optional<String>>
    .flatMap(Optional::stream)           // Stream<String>
    .collect(Collectors.toList());

System.out.println(foundEmails);
// [an@example.test, binh@example.test]
```

No need for:

```java
// Roundabout way:
// .filter(optional -> optional.isPresent())
// .map(optional -> optional.get())
```

The `filter(isPresent)` + `map(get)` pair avoids exceptions when written correctly, yet expresses intent less directly than `flatMap(Optional::stream)` and tempts readers to reuse `get` where the guard is no longer present.

### Can `mapMulti` Replace It?

Since Java 16, `Stream.mapMulti` lets one input element emit **0 or more** outputs without allocating a sub-Stream per element. The Optional-specific example is shown in the performance section. For Java 9–15, `flatMap(Optional::stream)` is the clear, standard idiom.

## 7. Java 8: Converting Optional to Stream Without Calling `get`

`Optional.stream()` arrived in **Java 9**. If a project uses Java 8, an empty or single-element Stream can be constructed via `map` and `orElseGet`:

```java
import java.util.Optional;
import java.util.stream.Stream;

static <T> Stream<T> optionalToStream(Optional<T> optional) {
    return optional.map(Stream::of).orElseGet(Stream::empty);
}
```

Usage:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<Optional<String>> words = Arrays.asList(
    Optional.of("Java"),
    Optional.empty(),
    Optional.of("FP")
);

List<String> present = words.stream()
    .flatMap(opt -> optionalToStream(opt))
    .collect(Collectors.toList());
```

**Note:** This example assumes `optionalToStream` is a `static` method on the enclosing class. If the helper lives in another class, qualify it with that class name, or write it inline:

```java
List<String> present = words.stream()
    .flatMap(opt -> opt.map(Stream::of).orElseGet(Stream::empty))
    .collect(Collectors.toList());
```

This avoids `get()` and stays Java 8 compatible. On Java 9+, prefer `Optional::stream` because it is shorter and part of the standard API.

### Not Every Optional Needs to Become a Stream

In Java 8, if you are only handling **one Optional**, `map`, `flatMap`, `filter`, `orElse`, and `orElseGet` suffice. Use the Stream helper only when actually composing with `Stream.flatMap`.

## 8. How Do `Optional.map` and `Optional.flatMap` Differ?

Given a value-returning normalization function:

```java
import java.util.Optional;

Optional<String> raw = Optional.of("  Java  ");

Optional<String> normalized = raw
    .map(String::trim)
    .map(String::toUpperCase);

System.out.println(normalized); // Optional[JAVA]
```

`map` takes a callback:

\[
T \rightarrow U
\]

and produces `Optional<U>`. Yet if the callback itself returns an Optional:

```java
import java.util.Optional;

static Optional<Integer> parsePositiveInt(String text) {
    try {
        int value = Integer.parseInt(text);
        return value > 0 ? Optional.of(value) : Optional.empty();
    } catch (NumberFormatException invalid) {
        return Optional.empty();
    }
}
```

then `map` creates nested Optionals:

```java
Optional<Optional<Integer>> nested =
    Optional.of("12").map(text -> parsePositiveInt(text));
```

Assume `parsePositiveInt` is in the same class. If you want a flat `Optional<Integer>`, use `flatMap`:

```java
Optional<Integer> value = Optional.of("12")
    .flatMap(text -> parsePositiveInt(text));

System.out.println(value.orElse(-1)); // 12
```

Returning `Optional.empty()` for invalid numbers is **an intentional policy that discards the parse-error cause**; if you need to report precisely why input was invalid, use a structured error result.

General types:

| Callback | Operation on `Optional<T>` | Result |
| --- | --- | --- |
| `T → U` | `map` | `Optional<U>` |
| `T → Optional<U>` | `map` | `Optional<Optional<U>>` |
| `T → Optional<U>` | `flatMap` | `Optional<U>` |

This is a pragmatic realization of **Functor** (`map` inside a context) and **Monad** (`flatMap` chaining computations that may lack a value). You do not need complex typeclasses to benefit from that model in Java.

### An Important Detail About `null`

`Optional.map` treats a mapper returning `null` as **absent**:

```java
Optional<String> empty = Optional.of("A")
    .map(value -> (String) null);

System.out.println(empty.isPresent()); // false
```

Meanwhile, `Optional.flatMap` requires the mapper to return a **non-null Optional object**. If the callback returns `null` instead of `Optional.empty()`, `flatMap` throws `NullPointerException`. Do not let `null` sneak around the Optional contract.

## 9. Connecting `Optional.flatMap` with `Stream.flatMap`

Both methods share the same name yet operate at **two different context layers**.

For example, raw data may lack an email, and validation returns an Optional:

```java
import java.util.Optional;

static Optional<String> normalizeEmail(String raw) {
    if (raw == null) return Optional.empty();

    String trimmed = raw.trim();
    return trimmed.contains("@")
        ? Optional.of(trimmed.toLowerCase(java.util.Locale.ROOT))
        : Optional.empty();
}
```

When starting from **one `Optional<String>`**:

```java
Optional<String> email = Optional.of("  AN@EXAMPLE.TEST  ")
    .flatMap(raw -> normalizeEmail(raw));
```

When starting from **one `Stream<String>`**:

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> inputs = List.of(
    "AN@EXAMPLE.TEST", "invalid", "  BINH@EXAMPLE.TEST "
);

List<String> valid = inputs.stream()
    .map(raw -> normalizeEmail(raw))
    .flatMap(Optional::stream)
    .collect(Collectors.toList());

System.out.println(valid);
// [an@example.test, binh@example.test]
```

In the second case, `Stream.flatMap` takes a callback returning `Stream<String>` after we convert `Optional<String>` into 0 or 1 element.

### Can Be Written Compactly in One `Stream.flatMap`

```java
List<String> valid = inputs.stream()
    .flatMap(raw -> normalizeEmail(raw).stream())
    .collect(Collectors.toList());
```

Equivalent in outcome for pure examples, and often readable. There is no need for a separate `Stream.map` if the pipeline only turns a string into an Optional and emits 0 or 1 normalized string.

**Rule:** Look at **the type the callback must return**. `Optional.flatMap` needs `Optional<U>`; `Stream.flatMap` needs `Stream<U>`. Both flatten a nested context, yet they are not arbitrarily interchangeable.

## 10. `Optional.filter`: Checking a Condition Without Unwrapping

`Optional.filter` accepts a `Predicate<T>`:

```java
import java.util.Optional;

Optional<String> candidate = Optional.of("an@example.test");

Optional<String> companyEmail = candidate
    .filter(email -> email.endsWith("@example.test"));

System.out.println(companyEmail.isPresent()); // true
```

If present yet failing the condition, the result is `Optional.empty()`. If already empty, the predicate does not run.

Applied in a Stream:

```java
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

List<Optional<String>> candidateEmails = List.of(
    Optional.of("an@example.test"),
    Optional.of("guest@outside.test"),
    Optional.empty()
);

List<String> internal = candidateEmails.stream()
    .map(opt -> opt.filter(
        value -> value.endsWith("@example.test")
    ))
    .flatMap(Optional::stream)
    .collect(Collectors.toList());

System.out.println(internal); // [an@example.test]
```

Or written another way:

```java
List<String> internal = candidateEmails.stream()
    .flatMap(Optional::stream)
    .filter(value -> value.endsWith("@example.test"))
    .collect(Collectors.toList());
```

When filtering functions are pure, both keep the same matching emails. The second form is often simpler because it flattens the Optionals before filtering at the Stream level.

### Is Non-Matching Data the Same as "No Data"?

Distinguish:

- Email not found.
- Email found, but not a company email.
- Invalid email due to malformed syntax.

Using `filter` turns both "missing" and "present but failed condition" into `Optional.empty()`. That is an **intentional lossy policy**; if the app needs to report them differently, use a tagged result type or domain errors.

## 11. `findFirst` and `findAny` Return Optional, Not Guaranteed Values

Several terminal operations on object Streams return Optional:

```java
import java.util.List;
import java.util.Optional;

List<String> names = List.of("An", "Bình", "Chi");

Optional<String> firstLongName = names.stream()
    .filter(name -> name.length() >= 4)
    .findFirst();

System.out.println(firstLongName.orElse("Not found"));
// Bình
```

If no element matches the predicate, `findFirst` returns `Optional.empty()`.

### Use `orElseThrow` When Absence Is a Contract Error

```java
String selected = names.stream()
    .filter(name -> name.equals("Bình"))
    .findFirst()
    .orElseThrow(() -> new IllegalArgumentException(
        "No matching name"
    ));
```

This is clearer than calling `get()`: readers see **absence is a failure with a chosen exception type and message**.

### `findAny` Differs from `findFirst`

```java
Optional<String> any = names.parallelStream()
    .filter(name -> name.length() > 0)
    .findAny();
```

- `findFirst` strives to pick the first element in **encounter order** if the Stream is ordered.
- `findAny` permits picking any matching element, especially during parallel execution.

Do not use `findAny` if business logic requires the deterministic first element. Both return Optional because the Stream can be empty after filtering.

### Avoid `null` Before `findFirst`

`findFirst` and `findAny` cannot return an Optional containing `null`. If the selected element is `null`, the terminal operation can throw `NullPointerException`.

```java
import java.util.Arrays;
import java.util.Objects;

List<String> source = Arrays.asList(null, "An");

Optional<String> firstPresent = source.stream()
    .filter(Objects::nonNull)
    .findFirst();

System.out.println(firstPresent.orElse("None")); // An
```

Dropping `null` here is appropriate only if the contract permits it. If `null` indicates corrupted data, validate and report an error instead of silently filtering it out.

## 12. `min`, `max`, and `reduce` Can Also Produce Optional

Lookups are not the only source of missing values. An empty Stream has no minimum or maximum element:

```java
import java.util.Comparator;
import java.util.Optional;
import java.util.stream.Stream;

Optional<Integer> max = Stream.<Integer>empty()
    .max(Comparator.naturalOrder());

System.out.println(max.isPresent()); // false
```

With `reduce` lacking an identity:

```java
Optional<Integer> total = Stream.of(2, 3, 5)
    .reduce(Integer::sum);

System.out.println(total.orElse(0)); // 10
```

On an empty Stream, identity-less `reduce` returns an empty Optional. When an identity exists:

```java
int sum = Stream.<Integer>empty()
    .reduce(0, Integer::sum);

System.out.println(sum); // 0
```

The difference stems from the **mathematical contract**: addition has an identity element `0` so it can return `0` even on an empty set; `max` has no maximum element when there are no elements.

### Do Not Fabricate Meaningless Sentinel Values

`max.orElse(0)` is only valid if `0` is an acceptable fallback in context. If negative numbers are valid inputs, `0` would be larger than every real element and mislead users. Keeping `Optional<Integer>` or reporting "no data" is usually more accurate.

## 13. `orElse` and `orElseGet`: Eager vs Lazy

These two APIs look alike, yet differ in **when the default value is computed**:

```java
import java.util.Optional;

static String expensiveDefault() {
    System.out.println("Creating fallback value");
    return "Default";
}

Optional<String> available = Optional.of("Available");

// expensiveDefault() is called to evaluate the argument, even though Optional has a value.
String a = available.orElse(expensiveDefault());

// Supplier is invoked only when Optional is empty.
String b = available.orElseGet(() -> expensiveDefault());

System.out.println(a); // Available
System.out.println(b); // Available
```

Points to remember:

- `orElse(T other)` accepts **a value already evaluated before invoking the method**, following normal Java rules.
- `orElseGet(Supplier<? extends T>)` accepts **a value-producing function** and invokes the Supplier only when the Optional is empty.

### When to Choose Which?

```java
String role = maybeRole.orElse("GUEST");
```

Use `orElse` when the fallback is simple, cheap, and already available. For objects needing computation or I/O:

```java
String role = maybeRole.orElseGet(
    () -> loadRoleFromFallbackSource()
);
```

Still, **whether I/O should happen** remains an architectural question. `orElseGet` only decides laziness; it does not make I/O pure, safe, or retryable.

### Avoid `orElse(null)` When an API Can Return Optional

```java
String value = optional.orElse(null);
```

This may be valid at a boundary forced to interoperate with a nullable API, yet passing that value across further steps without checking reintroduces `NullPointerException` risk.

If you can keep returning Optional, keep Optional; if null is required by a legacy library, clearly mark the **conversion boundary** and minimize the nullable variable's lifetime.

## 14. `orElseThrow`: Turning Absence into a Meaningful Error

When missing data makes it **impossible to continue** by business contract, throwing an informative exception beats unchecked `get()`.

```java
import java.util.Optional;

static String requireEmail(Optional<String> email, String userId) {
    return email.orElseThrow(
        () -> new IllegalStateException(
            "Email is required for user " + userId
        )
    );
}
```

Java 8 already included `orElseThrow(Supplier<? extends X>)`. The **no-argument** form:

```java
String value = Optional.of("Java").orElseThrow();
```

was introduced in **Java 10** and throws `NoSuchElementException` if empty. When representing business errors, prefer a **custom exception supplier** rather than switching from `get` to no-arg `orElseThrow()` without stating the cause.

### Do Not Throw Exceptions for Every Missing Case

If a nickname is an optional field, having no nickname is usually not an error. Thus:

```java
String displayName = nickname.orElse("Guest");
```

may be completely reasonable. Conversely, missing a mandatory order ID after input validation may represent a domain invariant violation.

**API design starts from the meaning of absence**, not from picking whichever method has the shortest name.

## 15. `ifPresent`, `ifPresentOrElse`, and Side-Effect Boundaries

If you only need to perform an action when data exists:

```java
import java.util.Optional;

Optional<String> email = Optional.of("an@example.test");
email.ifPresent(value -> System.out.println("Email: " + value));
```

`ifPresent` takes a `Consumer<? super T>` SAM, typically for actions returning no result. If both cases need handling, Java 9 adds:

```java
email.ifPresentOrElse(
    value -> System.out.println("Email: " + value),
    () -> System.out.println("No email yet")
);
```

Yet these are **action-execution endpoints**, not transformations producing new data. If building a pure pipeline, prefer `map` to produce an output value:

```java
String label = email
    .map(value -> "Email: " + value)
    .orElse("No email yet");
```

Then log or render at the UI boundary:

```java
System.out.println(label);
```

This keeps label calculation independently testable without mocking consoles or notification services.

### Do Not Use `ifPresent` to Quietly Populate Mutable Variables

```java
// Less clear and harder to maintain:
// List<String> result = new ArrayList<>();
// optional.ifPresent(result::add);
```

If the goal is building a Stream or List from Optionals, `optional.stream()` (Java 9+) followed by `collect` expresses the **output data** much more clearly. However, when a boundary `Consumer` genuinely needs side effects, `ifPresent` remains valid.

## 16. `Optional.or`: Trying Another Optional When Absent

When the fallback itself is a **lookup that may find nothing**, `Optional.or` (Java 9+) preserves the Optional type:

```java
import java.util.Map;
import java.util.Optional;

Map<String, String> primary = Map.of(
    "U-01", "primary@example.test"
);

Map<String, String> secondary = Map.of(
    "U-02", "secondary@example.test"
);

Optional<String> result = Optional
    .ofNullable(primary.get("U-02"))
    .or(() -> Optional.ofNullable(secondary.get("U-02")));

System.out.println(result);
// Optional[secondary@example.test]
```

`or` accepts a `Supplier<? extends Optional<? extends T>>`. The Supplier is called only when the first Optional is empty.

### Difference from `orElseGet`

- `orElseGet` expects the Supplier to return **`T`**, so output is `T`.
- `or` expects the Supplier to return **`Optional<T>`** (or a compatible subtype), so output stays `Optional<T>`.

`or` is useful when querying multiple sources where **any source might yield no result**. However, if the first source fails with an I/O error rather than simply finding no data, do not equate that error with `Optional.empty()` to fall back to the second source without an explicit recovery policy.

## 17. `Stream.ofNullable` and `Optional.ofNullable`

Since Java 9, `Stream.ofNullable(value)` creates a Stream of 0 or 1 element:

```java
import java.util.stream.Stream;

String possible = null;

long n = Stream.ofNullable(possible).count();
System.out.println(n); // 0
```

Conceptually, this corresponds to:

```java
long n = Optional.ofNullable(possible).stream().count();
```

Both help convert **a nullable value** into a null-free stream.

### Applying When Extracting Nullable Attributes

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

List<String> rawEmails = java.util.Arrays.asList(
    "an@example.test", null, "binh@example.test"
);

List<String> present = rawEmails.stream()
    .flatMap(Stream::ofNullable)
    .collect(Collectors.toList());

System.out.println(present);
// [an@example.test, binh@example.test]
```

This treats null values as **absence**, reporting no errors. For invalid inputs that must be caught, validate and report errors clearly before flattening.

### `Stream.of(null)` Does Not Replace `ofNullable`

`Stream.of((String) null)` creates **a Stream with one null element**, not an empty Stream. This difference easily leads to `NullPointerException` in `map`, `findFirst`, or collectors.

Use `Stream.ofNullable` when the intent is **emitting no element if the value is null**.

## 18. `OptionalInt`, `OptionalLong`, and `OptionalDouble` with Streams

Primitive streams provide terminal operations returning specialized Optional types:

```java
import java.util.OptionalInt;
import java.util.stream.IntStream;

OptionalInt first = IntStream.of(10, 20)
    .filter(n -> n > 15)
    .findFirst();

System.out.println(first.orElse(-1)); // 20
```

Since Java 9, `OptionalInt.stream()` returns an `IntStream` of 0 or 1 element:

```java
import java.util.OptionalInt;
import java.util.stream.IntStream;

int total = OptionalInt.of(42)
    .stream()
    .sum();

System.out.println(total); // 42
```

Corresponding types:

| Primitive Optional | `stream()` method | Element |
| --- | --- | --- |
| `OptionalInt` | `IntStream` | `int` |
| `OptionalLong` | `LongStream` | `long` |
| `OptionalDouble` | `DoubleStream` | `double` |

With a list of `OptionalInt`:

```java
import java.util.List;
import java.util.OptionalInt;

List<OptionalInt> measurements = List.of(
    OptionalInt.of(10),
    OptionalInt.empty(),
    OptionalInt.of(20)
);

int sum = measurements.stream()
    .flatMapToInt(OptionalInt::stream)
    .sum();

System.out.println(sum); // 30
```

`flatMapToInt` avoids boxing each `int` into `Integer` in the resulting stream.

### Primitive Optionals Do Not Have the Full Generic API

`OptionalInt`/`OptionalLong`/`OptionalDouble` do not have the same full set of generic `map`/`flatMap` methods as `Optional<T>`. When type conversions or complex computation compositions are needed, you can:

- Convert to a primitive Stream via `stream()` and use `map`/`mapToObj` as appropriate.
- Handle at the terminal step with `orElse`, `orElseGet`, `ifPresent`, or `orElseThrow` per Java version.
- Use `Optional<Integer>` if the domain API truly needs generic combinators, weighing boxing costs.

Do not try to call `OptionalInt.map` as if it were `Optional<Integer>.map`.

## 19. Two Different Shapes: `Stream<Optional<T>>` vs `Optional<Stream<T>>`

These two types have very different meanings:

- `Stream<Optional<T>>`: there are **multiple positions**, and each position may or may not hold a value.
- `Optional<Stream<T>>`: **the entire Stream** may or may not exist.

```text
Stream<Optional<T>>
  position 1 -> Present(T)
  position 2 -> Empty
  position 3 -> Present(T)

Optional<Stream<T>>
  Empty
  or Present(Stream<T>)
```

For the first shape, `flatMap(Optional::stream)` fits when you want to **discard absent positions**.

For the second shape, `Optional.stream()` yields a `Stream<Stream<T>>` of 0 or 1 element; if you actually want a single `Stream<T>`, you can do:

```java
import java.util.Optional;
import java.util.stream.Stream;

Optional<Stream<String>> maybeSource =
    Optional.of(Stream.of("A", "B"));

Stream<String> values = maybeSource
    .orElseGet(Stream::empty);

System.out.println(values.count()); // 2
```

Remember that a `Stream` is a **single-use** resource and sometimes holds I/O resources. Wrapping a Stream in Optional does not turn it into a reusable collection; design ownership and lifecycle clearly.

### Is `Optional<Stream<T>>` Truly Needed?

Usually not, if the meaning is merely "if there is no data, return an empty Stream". It can be useful when **unable to access source** differs from **source accessed with 0 elements**. If those two cases must be distinguished and failures have reasons, a tagged result type or structured error may be better than Optional.

## 20. Flattening Is Not Always Right: Preserving Position and Missing-Data Traces

Suppose three sensors report readings:

```java
import java.util.List;
import java.util.Optional;

List<Optional<Integer>> sensorReadings = List.of(
    Optional.of(25),
    Optional.empty(),
    Optional.of(28)
);
```

If we write:

```java
List<Integer> values = sensorReadings.stream()
    .flatMap(Optional::stream)
    .collect(java.util.stream.Collectors.toList());

// [25, 28]
```

we **lost the fact that sensor #2 had no reading**. That may be fine when computing an average of valid measurements; it is wrong if we need to display all three sensor slots accurately.

### Preserving Positions

```java
List<String> labels = sensorReadings.stream()
    .map(opt -> opt.map(String::valueOf).orElse("Missing"))
    .collect(java.util.stream.Collectors.toList());

// [25, Missing, 28]
```

This produces one output per input slot.

### Keeping Both ID and Status

A stronger model stores the sensor ID alongside its status:

```java
final class SensorReading {
    private final String sensorId;
    private final Optional<Integer> value;

    SensorReading(String sensorId, Optional<Integer> value) {
        this.sensorId = java.util.Objects.requireNonNull(sensorId);
        this.value = java.util.Objects.requireNonNull(value);
    }

    String sensorId() { return sensorId; }
    Optional<Integer> value() { return value; }
}
```

If you need the **reason** why a reading is absent (disconnected, invalid reading, unactivated), `Optional.empty()` alone is insufficient. Use a labeled state union or `Result<Measurement, FailureReason>`.

**Decision rule:** Use `flatMap(Optional::stream)` when **dropping empty slots is semantically right**. When each slot has independent identity, preserve structure or attach status labels.

## 21. Distinguishing "Valid Absence" from "Failure"

A common mistake is catching all exceptions and returning an empty Optional:

```java
// Risk: I/O errors get turned into "no data".
// static Optional<String> read(Path path) {
//     try {
//         return Optional.of(Files.readString(path));
//     } catch (IOException ignored) {
//         return Optional.empty();
//     }
// }
```

If an API finds no record under its contract, `Optional.empty()` usually fits. Yet if the **database is unreachable** or **the network fails**, that is not necessarily "not found".

Distinguish:

| State | Potentially suitable representation |
| --- | --- |
| Lookup succeeded, value present | `Optional.of(value)` |
| Lookup succeeded, no record | `Optional.empty()` |
| Invalid input data | `Result<T, ValidationError>` or domain exception |
| Query failed due to connection/timeout | Infrastructure exception or `Result<T, InfrastructureError>` |
| Operation cancelled | Cancellation channel/exception per async contract |

### Why Not Use Optional to Hold Failure Reasons?

`Optional<T>` has no `reason` field. Once converted to empty, the caller **cannot tell why it is empty**. If the application needs accurate messages or retries, avoid collapsing distinct states into empty too early.

### Example with Non-Existent Product Code

If `findById` returns `Optional<Product>`:

```java
Optional<Product> found = repository.findById(id);
```

not finding a product can be normal. Still, `repository` may throw an exception on DB failure; the orchestrator handles that separately. `Optional` **does not mask exceptions thrown by the method**.

This snippet illustrates type contracts; `Product`, `repository`, and `id` are application-defined types/variables, not built-in Java SE APIs.

## 22. Lazy Evaluation: Optional Differs from Stream in Execution Timing

`map`, `flatMap`, and `filter` on **an Optional** execute their callbacks immediately when called if the Optional holds a value. By contrast, many intermediate operations on **Stream** only build a pipeline and wait for a terminal operation.

```java
import java.util.Optional;

Optional<String> source = Optional.of("java");

Optional<String> upper = source.map(value -> {
    System.out.println("Optional.map ran");
    return value.toUpperCase();
});

// "Optional.map ran" has already printed.
```

With Stream:

```java
import java.util.stream.Stream;

Stream<String> prepared = Stream.of("java")
    .map(value -> {
        System.out.println("Stream.map ran");
        return value.toUpperCase();
    });

// "Stream.map ran" from the map lambda has not printed yet.

String result = prepared.findFirst().orElse("none");
// When the terminal operation traverses the pipeline, the callback runs.
```

### Does `Optional.stream()` Make Optional "Lazy" Again?

`Optional.stream()` turns an **already-computed value** into a 0- or 1-element Stream. It does not make the prior lookup or Optional computation lazy:

```java
Optional<String> computed = expensiveLookup(); // Lookup already ran.
Stream<String> later = computed.stream();       // Only wraps result in a Stream.
```

To defer the entire lookup, use `Supplier<Optional<T>>` or an appropriate task abstraction; state clearly when the Supplier runs and how many times it may be called.

### Short-Circuiting: Not Every Element Must Be Inspected

`findFirst`, `anyMatch`, and `limit` can terminate a pipeline before traversing the entire source. Therefore, do not put mandatory I/O for **every element** inside `map`/`flatMap`, because the pipeline may stop early or optimize steps away.

Keeping callbacks as pure as possible lets you reason about results without relying on side-effect traces.

## 23. Parallelism, Ordering, and Picking One Optional

With ordered Streams, `findFirst` respects the first element in encounter order whenever possible. `findAny` intentionally allows picking any matching element.

```java
import java.util.List;
import java.util.Optional;

List<Optional<String>> values = List.of(
    Optional.empty(),
    Optional.of("A"),
    Optional.of("B")
);

Optional<String> first = values.parallelStream()
    .flatMap(Optional::stream)
    .findFirst();

System.out.println(first.orElse("none")); // A
```

Here `List` is ordered, `flatMap` preserves encounter order on an ordered pipeline, so `findFirst` picks the remaining first `"A"`.

If switched to `findAny`:

```java
Optional<String> any = values.parallelStream()
    .flatMap(Optional::stream)
    .findAny();
```

do not assume the result will always be `"A"`. When the domain only needs any matching value, `findAny` can allow better optimization.

### Do Not Mutate External State from Parallel Callbacks

```java
// Unsafe if shared is an ArrayList mutated concurrently:
// List<String> shared = new ArrayList<>();
// values.parallelStream()
//     .flatMap(Optional::stream)
//     .forEach(shared::add);
```

Instead of mutating a shared collection, prefer terminal operations with proper collectors like `collect(Collectors.toList())`. Using `Optional.stream()` does not automatically make any callback thread-safe.

### How Do Ordered Streams and Optional Preserve Values?

`flatMap(Optional::stream)` preserves present values in encounter order in a sequential pipeline with an ordered source. However, if the initial source is unordered (such as some sets) or the pipeline calls `unordered()`, do not rely on result order.

## 24. Performance and `mapMulti` (Java 16+)

`flatMap(Optional::stream)` is very clear semantically, though in the API model each Optional creates a 0- or 1-element Stream. For large pipelines, you can consider `Stream.mapMulti` (Java 16+) to emit 0 or 1 value without explicitly allocating sub-Streams:

```java
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

List<Optional<String>> source = List.of(
    Optional.of("A"),
    Optional.empty(),
    Optional.of("B")
);

List<String> result = source.stream()
    .<String>mapMulti((opt, downstream) ->
        opt.ifPresent(downstream)
    )
    .collect(Collectors.toList());

System.out.println(result); // [A, B]
```

Here:

- `mapMulti` takes a `BiConsumer` that can invoke `downstream.accept` zero or more times.
- `opt.ifPresent(downstream)` emits exactly one value when the Optional is present.
- No call to `Optional.get()` is needed.
- The `.<String>mapMulti(...)` witness helps Java infer the output type cleanly.

### Should Everything Switch to `mapMulti`?

Not necessarily. `flatMap(Optional::stream)` is **concise, standard, and immediately recognizable** since Java 9. `mapMulti` can help when element counts are very large, or when each element emits multiple results and you want to avoid sub-Stream overhead.

**Never assert one syntax is always faster**: the JVM can optimize away many allocations; benchmarks must account for sources, JIT, collectors, data sizes, and the pipeline's main work. Prefer simple, maintainable code until concrete measurements justify optimizing.

## 25. End-to-End Example Compilable on Java 11+

The following example represents library data that may lack an email using a nullable `String` field at the boundary; the domain API exposes `Optional<String>`. The pipeline selects present emails and formats a display label without calling `get()`.

```java
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.stream.Collectors;

public class OptionalStreamDemo {
    static final class Customer {
        private final String id;
        private final String rawEmail; // Nullable at the data boundary.

        Customer(String id, String rawEmail) {
            this.id = Objects.requireNonNull(id);
            this.rawEmail = rawEmail;
        }

        String id() {
            return id;
        }

        Optional<String> email() {
            return Optional.ofNullable(rawEmail)
                .map(String::trim)
                .filter(value -> !value.isBlank());
        }
    }

    static Optional<Customer> findCustomer(
            List<Customer> customers,
            String id) {
        return customers.stream()
            .filter(customer -> customer.id().equals(id))
            .findFirst();
    }

    static List<String> availableEmails(List<Customer> customers) {
        return customers.stream()
            .map(Customer::email)
            .flatMap(Optional::stream)
            .collect(Collectors.toList());
    }

    static String displayEmail(List<Customer> customers, String id) {
        return findCustomer(customers, id)
            .flatMap(Customer::email)
            .map(value -> "Email: " + value)
            .orElse("No email");
    }

    public static void main(String[] args) {
        List<Customer> customers = List.of(
            new Customer("U-01", " an@example.test "),
            new Customer("U-02", null),
            new Customer("U-03", "  "),
            new Customer("U-04", "binh@example.test")
        );

        System.out.println(availableEmails(customers));
        // [an@example.test, binh@example.test]

        System.out.println(displayEmail(customers, "U-01"));
        // Email: an@example.test

        System.out.println(displayEmail(customers, "U-02"));
        // No email

        System.out.println(displayEmail(customers, "UNKNOWN"));
        // No email
    }
}
```

### What Improved?

- `Customer.email()` expresses solely email presence/absence after stripping whitespace-only strings.
- `availableEmails` takes multiple Customers, maps each to an Optional, and flattens into a list of present emails.
- `findCustomer` returns Optional to represent missing customer IDs.
- `displayEmail` uses `flatMap` because `Customer.email` also returns Optional; at the end of the pipeline it uses `orElse` to produce a display-layer label.
- Zero calls to `Optional.get()` exist on either the success or missing path.

### Intentional Limitations of the Example

`email()` only checks non-blankness, not full email syntax validation. `displayEmail` intentionally **merges two situations**—"customer not found" and "customer has no email"—into one label. If the application must distinguish both cases, branch with an appropriate result type rather than using this generic label in critical business layers.

## 26. Separating "Customer Not Found" from "Email Missing"

If the system needs to distinguish reasons, use a **tagged result type** instead of flattening too early.

An example using `sealed interface` and `record` on Java 17+:

```java
// Java 17+.
sealed interface EmailLookupResult {
    record Found(String email) implements EmailLookupResult {}
    record CustomerMissing(String id) implements EmailLookupResult {}
    record EmailMissing(String id) implements EmailLookupResult {}
}
```

**Version note:** `sealed interface` is officially supported since **Java 17**, and `record` since **Java 16**. For Java 11, an interface with regular final classes conveys the same meaning.

Explicit branching implementation:

```java
static EmailLookupResult lookupDetailed(
        List<OptionalStreamDemo.Customer> customers,
        String id) {
    Optional<OptionalStreamDemo.Customer> found =
        OptionalStreamDemo.findCustomer(customers, id);

    if (found.isEmpty()) {
        return new EmailLookupResult.CustomerMissing(id);
    }

    return found.flatMap(OptionalStreamDemo.Customer::email)
        .<EmailLookupResult>map(EmailLookupResult.Found::new)
        .orElseGet(() -> new EmailLookupResult.EmailMissing(id));
}
```

`found.isEmpty()` exists from Java 11. Here, checking `found.isEmpty()` happens **before** flattening the customer Optional into an email, preserving the cause of absence.

You can avoid `get()` completely with `flatMap` and `map`, or use pattern matching/`switch` in newer Java versions at the consumption boundary when the project JDK allows.

**Design takeaway:** To report detailed errors, **preserve state information before collapsing everything into `Optional.empty()`**. `flatMap(Optional::stream)` fits when dropping absence; it cannot recover causes already discarded.

## 27. Testing Key Contracts

An Optional + Stream pipeline should be tested for **both present and absent data**.

### Cases to Cover

- Present Optional → emits exactly one element.
- Empty Optional → emits zero elements.
- Multiple Optionals → preserves exact count and order of present values for ordered sources.
- Empty input collection → empty result, no unexpected exceptions.
- `null` at boundary → converts to absence or error per contract.
- `findFirst`/`max` on empty Stream → empty Optional.
- `orElseGet` → Supplier executes only when Optional is empty.
- `flatMap` → callback must return non-`null` Optional.
- Position-preserving cases → do not lose input labels/IDs.
- I/O errors → not silently converted into empty Optionals.
- Callbacks with side effects → clear understanding of execution timing and call counts.
- Primitive Optionals → convert to primitive Streams with matching types.

### JUnit 5 Example

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class OptionalStreamTest {
    @Test
    void flattensOnlyPresentValues() {
        List<String> result = List.of(
            Optional.of("A"),
            Optional.<String>empty(),
            Optional.of("B")
        ).stream()
         .flatMap(Optional::stream)
         .collect(Collectors.toList());

        assertEquals(List.of("A", "B"), result);
    }

    @Test
    void emptyOptionalDoesNotThrow() {
        String label = Optional.<String>empty()
            .map(String::toUpperCase)
            .orElse("none");

        assertEquals("none", label);
    }

    @Test
    void fallbackSupplierIsLazy() {
        AtomicInteger calls = new AtomicInteger();

        String value = Optional.of("existing")
            .orElseGet(() -> {
                calls.incrementAndGet();
                return "fallback";
            });

        assertEquals("existing", value);
        assertEquals(0, calls.get());
    }

    @Test
    void emptyFindFirstIsExplicit() {
        Optional<Integer> selected = List.of(1, 2, 3)
            .stream()
            .filter(n -> n > 10)
            .findFirst();

        assertTrue(selected.isEmpty());
    }
}
```

JUnit 5 is a **testing library**, not part of Java SE. These test examples illustrate behavior and do not replace dedicated Content QA or the project's integration test suite.

## 28. Common Mistakes and Misconceptions

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Calling `optional.get()` without checking | `NoSuchElementException` | `map`, `flatMap`, `orElseThrow`, or `stream` |
| `filter(isPresent).map(get)` everywhere in Streams | Verbose, easy to separate from guard | `flatMap(Optional::stream)` |
| `map(Optional::stream)` thinking you have `Stream<T>` | Creates `Stream<Stream<T>>` | Use `flatMap` when flattening |
| `Optional.map` with Optional-returning callback left unflattened | `Optional<Optional<T>>` | `Optional.flatMap` |
| `Optional.flatMap` callback returning null | Throws `NullPointerException` | Return `Optional.empty()` |
| Calling `Optional.stream` on Java 8 | API does not exist | Helper `map(Stream::of).orElseGet(Stream::empty)` |
| Using `orElse(expensiveCall())` thinking it is lazy | Fallback still runs | `orElseGet(() -> expensiveCall())` |
| Turning every `IOException` into empty | Loses failure cause | Keep exception or typed error |
| Using `max.orElse(0)` regardless of domain | Mixes absence with value `0` | Keep Optional or documented fallback |
| Flattening readings and assuming positions stay | Loses missing slots | Keep ID/position or status labels |
| Thinking `Stream.of(null)` is an empty Stream | Contains one null element | `Stream.ofNullable` |
| Calling `findFirst` on null element expecting empty | Can throw NPE | Validate/filter null per contract |
| Thinking `OptionalInt` has the same `map`/`flatMap` as generic Optional | Specialized API differs | Use primitive Stream or fitting API |
| Using `ifPresent` to mutate an external list inside a pipeline | Makes computation depend on side effects | Compose values, use collectors |
| Reusing the same `Stream` after a terminal operation | Stream already consumed | Create a fresh Stream from source or aggregate once |
| Thinking `findAny` on parallel always matches `findFirst` | May pick another element | Pick according to ordering requirements |
| Creating `Optional<Stream<T>>` thinking the Stream is reusable | Stream remains single-use | Clarify ownership/lifecycle |
| Forcing `mapMulti` on small pipelines | Adds needless complexity | Prefer readable `Optional::stream` |

## 29. Workflow for Choosing APIs Without Unchecked `get`

Before handling an Optional in a Stream, answer in order:

1. **What shape is the input?** `Optional<T>`, `Stream<T>`, `Stream<Optional<T>>`, or `Optional<Stream<T>>`?
2. **What shape should the output be?** A single `T`, an `Optional<U>`, a `Stream<U>`, a report, or a position-preserving list?
3. **Is missing data valid?** If yes, keep empty or build an appropriate fallback; if not, consider `orElseThrow`.
4. **Do you need to preserve missing reasons or positions?** If yes, do not flatten too early.
5. **What does the callback return?** `T → U` uses `map`; `T → Optional<U>` uses `Optional.flatMap`; `T → Stream<U>` uses `Stream.flatMap`.
6. **Which Java version are you targeting?** `Optional.stream` and `Stream.ofNullable` need Java 9+, `mapMulti` needs Java 16+.
7. **Can `null` appear in the source?** Validate/convert at boundaries; never store null inside Optional as a valid value.
8. **Are there I/O operations or exceptions?** Separate absence from errors; do not use `Optional.empty` as a generic error-hiding box.
9. **Is evaluation lazy?** `Optional.map` runs immediately if present; `Stream.map` usually waits for a terminal operation.
10. **Is execution parallel?** Do not mutate shared unsynchronized collections; choose `findFirst` when order matters.
11. **Should primitive Optionals be used?** For simple arithmetic, `OptionalInt.stream` avoids wrappers; for generic composition, `Optional<T>` offers a different API.
12. **How will branches be tested?** Cover present, absent, empty stream, null, errors, fallback laziness, and ordering.

## 30. Practice Exercises

### Exercise 1 — From Multiple Optionals to a List

Given:

```java
List<Optional<String>> values = List.of(
    Optional.of("A"),
    Optional.empty(),
    Optional.of("B")
);
```

Produce a `List<String>` containing `"A"` and `"B"` without calling `get()`.

**Answer:**

```java
List<String> result = values.stream()
    .flatMap(Optional::stream)
    .collect(java.util.stream.Collectors.toList());
```

### Exercise 2 — Why Is `map` Insufficient?

What Stream type does `values.stream().map(Optional::stream)` return?

**Answer:** `Stream<Stream<String>>`. Each Optional produces a sub-Stream; use `flatMap(Optional::stream)` if you want a `Stream<String>`.

### Exercise 3 — One Optional and an Optional-Returning Callback

Given:

```java
Optional<String> raw = Optional.of("15");
static Optional<Integer> parse(String s) {
    try {
        return Optional.of(Integer.parseInt(s));
    } catch (NumberFormatException ex) {
        return Optional.empty();
    }
}
```

Use `map` or `flatMap` to get `Optional<Integer>`?

**Answer:** `raw.flatMap(s -> parse(s))` if `parse` is defined in the same class, or qualify with the class containing the helper. `map` would produce nested Optionals.

### Exercise 4 — When Is the Fallback Value Computed?

Does `Optional.of("A").orElse(expensive())` call `expensive()`? How do you defer it?

**Answer:** Yes, Java evaluates the argument before calling `orElse`. Use `orElseGet(() -> expensive())` so it runs only when the Optional is empty.

### Exercise 5 — Empty Stream and `findFirst`

What does `Stream.<String>empty().findFirst()` return? How do you report a clear error instead of `get()`?

**Answer:** `Optional.empty()`. You can use `orElseThrow(() -> new IllegalArgumentException("Not found"))` if absence is a business error.

### Exercise 6 — Java 8

A project uses Java 8 and cannot call `Optional.stream()`. Write how to convert `Optional<T>` to `Stream<T>` without `get()`.

**Answer:** `optional.map(Stream::of).orElseGet(Stream::empty)`, for example inside `flatMap(opt -> opt.map(Stream::of).orElseGet(Stream::empty))`.

### Exercise 7 — Missing Sensor Data

You have a `List<Optional<Integer>>` with three slots where the second is empty. If a report must list every sensor, should you use `flatMap(Optional::stream)` to produce a list of just two numbers?

**Answer:** No, if positions must be preserved. Keep Optionals per position or map each slot to a record with ID and status, such as `"Missing"` for the empty slot.

### Exercise 8 — Using Primitive Optionals

You have `List<OptionalInt>` and want to sum the present numbers using `IntStream`. Write the pipeline.

**Answer:** `values.stream().flatMapToInt(OptionalInt::stream).sum()`, requiring Java 9+.

### Exercise 9 — Null and `findFirst`

Can `Arrays.asList(null, "A")` safely call `stream().findFirst()` to receive an empty Optional?

**Answer:** No. When the selected element is null, `findFirst` can throw `NullPointerException`. If null means missing, use `filter(Objects::nonNull)` or `flatMap(Stream::ofNullable)` (Java 9+).

### Exercise 10 — Optional or Structured Error?

A database query API fails due to a timeout, yet returns `Optional.empty()`. Why is this inappropriate?

**Answer:** A timeout is an access failure, unlike a successful lookup finding no record. Preserve the exception or return a typed error so the orchestrator can retry or report properly.

### Exercise 11 — Parallel Ordering

With `List.of(Optional.of("A"), Optional.of("B"))`, does `parallelStream().flatMap(Optional::stream).findAny()` guarantee returning `"A"`?

**Answer:** No. `findAny` may return any matching element. Use `findFirst` if you need the first element according to List order.

### Exercise 12 — Preserving Two Different Missing Cases

Either a customer does not exist, or the customer exists with a blank email. Why does `findCustomer(...).flatMap(Customer::email)` fail to distinguish the two cases?

**Answer:** Both become `Optional.empty()`. If the application needs to report the specific reason, branch before flattening or return a result type with distinct states.

### Exercise 13 — Aggregation with No Values

Should `Stream.<Integer>empty().max(Comparator.naturalOrder())` use `orElse(0)`?

**Answer:** Only when `0` is an acceptable business fallback. If the dataset can contain negative numbers or the report must express having no data, `Optional.empty()` is more accurate.

## 31. Summary

`Optional<T>` represents **0 or 1 value**; `Stream<T>` represents a sequence of values. **`Optional.stream()` (Java 9+) is a natural bridge**, especially in the `Stream<Optional<T>>.flatMap(Optional::stream)` idiom: each present Optional emits one element, and an empty Optional emits none. This avoids unchecked `get()` calls and makes Stream pipelines easier to read.

When a callback returns Optional, use `Optional.flatMap` to avoid nested Optionals; when a callback returns Stream, use `Stream.flatMap`. For terminal results such as `findFirst`, `max`, or `reduce`, decide explicitly whether to keep Optional, use a lazy fallback via `orElseGet`, or treat absence as an error via `orElseThrow`. For `null` data at boundaries, `ofNullable` expresses intentional conversion; for primitive Optionals, use their specialized `stream()` when suitable.

More important than syntax: **not every absent value should be discarded**. If position, failure cause, or business state still matters, flattening Optionals can erase that information. Keep data immutable where possible, separate I/O and exceptions from pure transformation logic, verify lazy evaluation and ordering, and pick APIs that mirror the true contract. **The goal is handling absence through clear types and composition, rather than merely swapping a `get()` call for different syntax.**
