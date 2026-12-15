# Combining `Predicate.not` with `Stream.filter` — Java 11 and Later

## Lesson Objectives

When processing data with Streams, you often need to keep elements that **do not** satisfy a condition: non-empty/non-blank strings, records that have not been disabled, or data not belonging to an exclusion group. Since Java 11, `Predicate.not(...)` lets you negate a `Predicate` right at the call site, which is especially concise when combined with a method reference inside `Stream.filter(...)`.

After this lesson, you will be able to:

- Explain why `filter` keeps elements whose condition returns `true`, and how `Predicate.not` inverts that condition.
- Write `.filter(Predicate.not(String::isBlank))` properly and distinguish it from `.filter(String::isBlank)`.
- Combine `null` removal, string normalization, blank-line removal, and multiple filtering criteria.
- Compare `Predicate.not(p)`, `p.negate()`, and the lambda `value -> !p.test(value)`.
- Avoid bugs involving null, processing order, logical operators, and Stream laziness.

**Version:** `Predicate.not` has been available since **Java 11** and remains a supported API in modern Java. The primary examples compile with Java 11, so they are also suitable for projects running on Java 17/21/25 or newer compatible JDKs.

## 1. Two Building Blocks: `Predicate<T>` and `Stream.filter`

`Predicate<T>` is a functional interface in `java.util.function`. Its core method is:

```java
boolean test(T value);
```

A `Predicate<String>` can check whether a string is blank:

```java
Predicate<String> blank = String::isBlank;
```

This is an **illustrative snippet** that requires `import java.util.function.Predicate;` and an appropriate declaration context. `String.isBlank()`, introduced in Java 11, returns `true` when a string is empty or contains only characters recognized by `Character.isWhitespace(...)` as whitespace.

`Stream.filter(predicate)` is an intermediate operation that keeps an element if `predicate.test(element)` is `true`:

| Value | `String.isBlank()` | `filter(String::isBlank)` | `filter(Predicate.not(String::isBlank))` |
| --- | --- | --- | --- |
| `"Java"` | `false` | Excluded | Kept |
| `""` | `true` | Kept | Excluded |
| `"   "` | `true` | Kept | Excluded |
| `"\t"` (tab) | `true` | Kept | Excluded |

**Meaning of negation:** since Java 11, `Predicate.not(p)` creates a predicate that returns the **opposite** result of `p`. If `p.test(x)` is `true`, then `Predicate.not(p).test(x)` is `false`, and vice versa.

The concept in the JDK is expressed by the signature:

```java
static <T> Predicate<T> not(Predicate<? super T> target)
```

This is an **API signature for reading**, not a standalone declaration to copy into a class. The JDK performs the negation via `target.negate()`. `Predicate.not` does not modify the original predicate object and does not mutate the source collection directly.

## 2. Why Is Combining with a Method Reference Useful?

Example requirement: "Keep lines that do not consist solely of whitespace."

There are three valid ways, equivalent in meaning on non-`null` `String` data:

```java
// Direct negation with a lambda
.filter(text -> !text.isBlank())

// Predicate.not + method reference (Java 11+)
.filter(Predicate.not(String::isBlank))

// Named predicate, negated
.filter(notBlank)
```

The last line assumes you have declared:

```java
Predicate<String> notBlank = Predicate.not(String::isBlank);
```

The second form is usually suitable when a method reference clearly describes the positive condition (`String::isBlank`), while `Predicate.not(...)` expresses the action of **excluding that condition**. For complex conditions, a lambda or a domain-named predicate can be easier to read; there is no need to force `Predicate.not` everywhere.

Direct comparison:

```java
.filter(String::isBlank)                // Keep only blank strings
.filter(Predicate.not(String::isBlank)) // Keep only non-blank strings
```

The two lines produce opposite result sets; omitting the word `not` completely changes the business logic.

## 3. Runnable Program: Cleaning a List of Strings

This example simulates data coming from a source that may contain extra whitespace, empty strings, and `null`. We normalize strings and then use `Predicate.not` to discard content-free entries.

**File: `PredicateNotDemo.java`** — compiles/runs on **Java 11+**.

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class PredicateNotDemo {
    public static void main(String[] args) {
        List<String> input = Arrays.asList(
                "  alpha  ", "", " \t ", null, "beta", " gamma ");

        List<String> cleaned = input.stream()
                .filter(Objects::nonNull)
                .map(String::strip)
                .filter(Predicate.not(String::isBlank))
                .collect(Collectors.toList());

        Predicate<String> longerThanFour =
                value -> value.length() > 4;
        List<String> shortValues = cleaned.stream()
                .filter(Predicate.not(longerThanFour))
                .collect(Collectors.toList());

        long rawBlanks = input.stream()
                .filter(Objects::nonNull)
                .filter(String::isBlank)
                .count();

        System.out.println("Cleaned: " + cleaned);
        System.out.println("Length <= 4: " + shortValues);
        System.out.println("Raw blanks: " + rawBlanks);
    }
}
```

Commands to run in the directory containing the file:

```bash
javac PredicateNotDemo.java
java PredicateNotDemo
```

Or on JDK 11+ run the source file directly:

```bash
java PredicateNotDemo.java
```

**Exact stdout for both methods:**

```text
Cleaned: [alpha, beta, gamma]
Length <= 4: [beta]
Raw blanks: 2
```

The example has been verified to compile under Java 11 source/API compatibility mode (`javac --release 11`) and produces the exact lines above.

**Step-by-step explanation:**

1. `Arrays.asList(...)` is chosen because the sample data contains `null`. `List.of(...)` does not accept `null` and would fail immediately when creating the list.
2. `input.stream()` creates a Stream from the list; `filter(Objects::nonNull)` keeps elements with non-null values.
3. `map(String::strip)` removes leading/trailing whitespace from each string. `strip()` is a Java 11 API useful when normalizing text data.
4. `filter(Predicate.not(String::isBlank))` discards `""` and strings that become empty after `strip()`, keeping `alpha`, `beta`, `gamma`.
5. `collect(Collectors.toList())` is the terminal operation that builds the result list. This API continues to be used normally in modern Java.
6. `longerThanFour` is the predicate `value.length() > 4`. `Predicate.not(longerThanFour)` retains values of length **at most 4**: leaving only `beta`.
7. Counting `rawBlanks` uses `filter(String::isBlank)` in the **positive** direction to count the two original blank strings.

**Order matters a great deal:** if `map(String::strip)` or `filter(Predicate.not(String::isBlank))` is placed before `filter(Objects::nonNull)` on this data, encountering `null` will throw `NullPointerException`. `Predicate.not` itself does not make a predicate "null-safe".

## 4. Three Common Usage Patterns

### 4.1. Removing Empty or Blank Strings from a List

If the data is guaranteed to contain no `null` and you only need to keep elements with content:

```java
List<String> source = List.of("one", " ", "", "two");

List<String> result = source.stream()
        .filter(Predicate.not(String::isBlank))
        .collect(Collectors.toList());
// result: [one, two]
```

This is an **illustrative code snippet** requiring imports for `List`, `Predicate`, and `Collectors`. Unlike `String.isEmpty()`, which only checks for length 0, `String.isBlank()` also recognizes strings containing only whitespace according to the rules noted earlier.

To remove leading and trailing whitespace from the **retained** strings, add `.map(String::strip)` before `filter`.

### 4.2. Negating a Named Business Condition

```java
Predicate<String> isTemporary =
        id -> id.startsWith("tmp-");

List<String> ids = List.of("tmp-1", "user-2", "tmp-3", "user-4");
List<String> persistentIds = ids.stream()
        .filter(Predicate.not(isTemporary))
        .collect(Collectors.toList());
// persistentIds: [user-2, user-4]
```

Naming `isTemporary` helps readers understand the exact condition being negated. When a predicate has multiple rules and appears in multiple places, naming it is generally better than cramming long logic directly inside `filter`.

### 4.3. Filtering File Data Line by Line

When reading a text file with `Files.lines(...)`, you can drop blank lines without loading the entire file into RAM. This is an **illustrative processing snippet**, not a standalone program because it depends on `path` and `IOException` handling in the calling scope:

```java
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    long meaningfulLines = lines
            .filter(Predicate.not(String::isBlank))
            .count();
    System.out.println(meaningfulLines);
}
```

Required imports: `java.util.stream.Stream`, `java.nio.file.Files`, `java.nio.file.Path`, `java.nio.charset.StandardCharsets`, and `java.util.function.Predicate`.

**Closing the stream is essential for I/O-backed streams**: `try-with-resources` releases the file resource even if an error occurs during processing. Regular streams obtained from `List.stream()` do not need to be closed like a file stream.

## 5. How Are `Predicate.not(p)` and `p.negate()` Similar and Different?

`Predicate.negate()` is an instance method supported since Java 8. `Predicate.not(...)` is a static method introduced in Java 11; both produce a predicate that inverts the result.

```java
Predicate<String> isBlank = String::isBlank;

Predicate<String> a = isBlank.negate();
Predicate<String> b = Predicate.not(isBlank);

// a.test("abc") == true
// b.test("abc") == true
```

When you already have the variable `isBlank`, `isBlank.negate()` is very natural. When you want to negate a **method reference inline at the call site**, `Predicate.not(String::isBlank)` is usually shorter and clearer than writing a manual negating lambda.

You can also use `.filter(text -> !text.isBlank())` if you find it easier to read. Do not add an abstraction layer just to use a newer API.

**Important note:** `Predicate.not(null)` throws `NullPointerException` when you attempt to create the negated predicate, because the `target` parameter must be non-`null`. This is a *null predicate* error, distinct from a stream **containing null elements**. In the latter case, handle each null element with an appropriate rule, such as `Objects::nonNull`.

## 6. Combining `Predicate.not` with Multiple Conditions

A pipeline can have multiple `filter` calls:

```java
Predicate<String> isTemporary =
        id -> id.startsWith("tmp-");
Predicate<String> isDisabled =
        id -> id.endsWith("-disabled");

List<String> accepted = List.of(
        "tmp-a", "user-b", "user-c-disabled", "user-d")
        .stream()
        .filter(Predicate.not(isTemporary))
        .filter(Predicate.not(isDisabled))
        .collect(Collectors.toList());
// accepted: [user-b, user-d]
```

The first line drops temporary elements, and the second drops disabled elements. For each element, both conditions must return `true` to be kept. This can equivalently be expressed as the negation of an OR:

```java
.filter(Predicate.not(isTemporary.or(isDisabled)))
```

Note that this is a **replacement snippet for the two `filter` lines**, assuming the predicates above are already declared.

**Logical rules to remember:**

- `!A && !B` is equivalent to `!(A || B)`.
- `!A || !B` is equivalent to `!(A && B)`.
- `Predicate.not(a.and(b))` keeps cases where only one of the two conditions is false, so it **does not** substitute for sequentially calling `filter(Predicate.not(a))` and `filter(Predicate.not(b))`.

For example, if an ID is **not** temporary but **does** have the `-disabled` suffix, `Predicate.not(isTemporary.and(isDisabled))` will return `true`, letting the disabled ID slip through. Therefore, choose the right combining operator for your business logic.

## 7. Stream Execution Mechanism and Performance

`Stream.filter(...)` is a **lazy intermediate operation**. Building the pipeline does not traverse the data immediately:

```java
Stream<String> pipeline = List.of("", "java", " ")
        .stream()
        .filter(Predicate.not(String::isBlank));

// The terminal operation starts computation:
long count = pipeline.count(); // 1
```

This is an illustrative snippet requiring imports for `Stream`, `List`, and `Predicate`.

In this pipeline:

- When the terminal operation starts, the stream traverses the necessary elements, invokes the predicate, and only lets qualifying elements proceed.
- `Predicate.not` only flips the `boolean` result of the predicate; it **does not create an extra pass over the collection**.
- Streams normally do not mutate the source collection. If you want the original data modified, a separate operation designed for that purpose is required.
- An already-consumed stream cannot run a terminal operation a second time; call `source.stream()` to create a new pipeline if another result is needed.
- `filter` does not guarantee traversing every element: terminal operations such as `findFirst()` and `anyMatch()` can short-circuit early. Java may also optimize the pipeline, so do not use side effects inside a predicate to count logs or mutate external state outside the pipeline.

Keep predicates **non-interfering** and largely **stateless**. A design mistake is having a predicate both test a condition and add/remove elements on the list being streamed.

Regarding performance, prioritize correctness and readability. Using `Predicate.not(String::isBlank)` versus `text -> !text.isBlank()` carries no language-level guarantee that one is faster or slower; benchmark only when a real requirement calls for it.

## 8. Handling `null` and Data Types Properly

`Predicate.not(String::isBlank)` requires the element to be a non-`null` `String`. Do not use it directly on a `Stream<String>` that may contain `null`.

```java
// Correct when data may contain null:
stream
    .filter(Objects::nonNull)
    .filter(Predicate.not(String::isBlank))
```

This is an **illustrative** pipeline assuming `stream` already exists with appropriate imports. `Objects::nonNull` directly expresses "keep non-null elements"; `Predicate.not(Objects::isNull)` can express equivalent logic, though it is usually longer.

If the data allows null strings **with a distinct meaning**, you must explicitly decide whether to discard them, replace them with a default value, or report an error; do not apply null-removal blindly.

For Streams of other types, choose a predicate matching that type. `String::isBlank` cannot be arbitrarily applied to `Stream<Integer>` or `Stream<SomeRecord>`. For stateful objects, you can use a method reference like `RecordType::isArchived` **if such a method actually exists**, and then write `filter(Predicate.not(RecordType::isArchived))`.

When the compiler reports that it cannot infer the type for a complex method reference or lambda, specify the stream type explicitly or assign the predicate to a specifically typed variable rather than casting arbitrarily.

## 9. Choosing a Terminal Operation on Modern JDKs

The main example uses:

```java
.collect(Collectors.toList())
```

This approach **remains supported**, even on modern Java. It runs on Java 11 and makes no specific guarantee about the implementation type or mutability of the returned list.

Since Java 16, `Stream.toList()` is also available and is often suitable when you only need a result list that **cannot be modified via operations like `add/remove`**:

```java
// Requires Java 16+; does not compile on JDK 11:
List<String> values = List.of("java", " ", "stream")
        .stream()
        .filter(Predicate.not(String::isBlank))
        .toList();
// values: [java, stream], returned list is unmodifiable.
```

Do not treat the two APIs as completely identical in mutability contract; choose according to actual requirements and the project's minimum JDK. The difference lies in the terminal operation and **does not change how `Predicate.not` works**.

## 10. Common Mistakes to Avoid

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `filter(String::isBlank)` when wanting to drop blank strings | Result contains only blank strings | Use `filter(Predicate.not(String::isBlank))` |
| Data contains `null` but filtering `isBlank` first | May hit `NullPointerException` | Handle null first, e.g., `Objects::nonNull` |
| Using `isEmpty` instead of `isBlank` without thinking | Space-only strings are still kept | Choose `isBlank` when the goal is "whitespace-only" |
| Thinking `filter` also trims leading/trailing spaces | Kept data may still have extra spaces | Combine with `map(String::strip)` when normalization is needed |
| Confusing `not(a.and(b))` with `not(a).and(not(b))` | May keep elements that should be excluded | Verify logic with a truth table or sample inputs |
| Reusing a Stream after a terminal operation has run | Cannot reuse a consumed stream | Create a new stream from the source |
| Letting a predicate mutate the source collection | Prone to wrong results/errors, especially with parallel streams | Write pure, non-mutating predicates |
| Using `Stream.toList()` and then calling `add(...)` | Throws `UnsupportedOperationException` | Choose the appropriate collection contract |
| Running `Predicate.not` on JDK 8 | Does not compile because the API does not exist | Target JDK 11+ or use `p.negate()` in code forced to run on Java 8 |

The last row is only a **version compatibility** note, not a recommendation to choose Java 8 for new projects.

## 11. Exercises and Check Questions

**Exercise 1.** Given `List.of("", "  ", "A", " B ")`, predict the result of:

```java
items.stream()
    .filter(Predicate.not(String::isBlank))
    .collect(Collectors.toList())
```

When `items` is the list above, the result is `[A,  B ]` (the second string still retains its leading/trailing spaces). Add `map(String::strip)` before filter to obtain `[A, B]`.

**Exercise 2.** Why is the following pipeline unsafe if it may contain null?

```java
input.stream()
     .filter(Predicate.not(String::isBlank))
     .filter(Objects::nonNull)
```

Answer: `String::isBlank` can be called on null in the first step, causing `NullPointerException` before reaching the second step.

**Exercise 3.** Do the following two snippets have the same meaning?

```java
.filter(Predicate.not(a))
.filter(Predicate.not(b))
```

and

```java
.filter(Predicate.not(a.or(b)))
```

Yes, provided `a` and `b` are properly typed, deterministic predicates without side effects: both retain only elements satisfying neither `a` nor `b`.

**Exercise 4.** Write a predicate `isDisabled` that checks if a code has the suffix `"-disabled"`, then write `.filter(Predicate.not(isDisabled))`. Add at least one normal ID and one disabled ID, run it, and compare the result with your prediction.

## Official Documentation

- [Oracle Java SE 11 — Predicate.not](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/function/Predicate.html#not(java.util.function.Predicate)): signature, negation, and non-null condition; API introduced in Java 11.
- [Oracle Java SE 25 — Predicate](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Predicate.html): confirms the API remains present on modern JDKs.
- [Oracle Java SE 25 — Stream.filter and Stream.toList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): filtering, laziness, and result list contracts.
- [Oracle Java SE 11 — String.isBlank](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html#isBlank()): defines blank strings according to Java's definition.
