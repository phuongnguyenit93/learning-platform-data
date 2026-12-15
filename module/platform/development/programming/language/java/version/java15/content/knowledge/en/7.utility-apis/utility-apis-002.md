# Java 15 — Method Reference `CharSequence::isEmpty` in Pipelines

## 1. Problem and Objectives

When processing a collection of character sequences through a `Stream`, an application often needs to distinguish **empty** elements from elements with content. Since Java 15, the `java.lang.CharSequence` interface has had the default method `isEmpty()`. This allows writing the **method reference** `CharSequence::isEmpty` directly inside a pipeline instead of repeating the condition `sequence.length() == 0`.

This API remains supported on modern JDKs. It is especially useful when elements are not only `String`, but may also be `StringBuilder`, `StringBuffer`, `CharBuffer`, or another type implementing `CharSequence`.

Lesson objectives:

1. Understand precisely what `CharSequence.isEmpty()` checks and from which Java version it can be used.
2. Know that `CharSequence::isEmpty` is an **unbound instance method reference** and how it is converted into a `Predicate` inside `Stream.filter(...)`.
3. Properly use `filter(CharSequence::isEmpty)` to **select empty elements**, or `filter(Predicate.not(CharSequence::isEmpty))` to **keep non-empty elements**.
4. Distinguish `isEmpty()` from `String.isBlank()`, handle `null`, mutable data, and differences across `CharSequence` types.
5. Write and test a pipeline that compiles on Java 17+, while understanding how to use the Java 15 API directly when needed.

## 2. API Foundation: `CharSequence.isEmpty()` from Java 15

`CharSequence` is an interface for a readable sequence of `char` values. The two relevant members are:

~~~java
int length();
default boolean isEmpty() {
    return length() == 0;
}
~~~

This is a **condensed description of the API contract**, not a standalone Java file. `isEmpty()` is a default method added to `CharSequence` in **Java 15**. By contract, the default implementation returns `true` if `length() == 0` and `false` otherwise. `String.isEmpty()` existed prior to Java 15; the meaningful addition here is making it callable at the **`CharSequence` interface level**.

Examples of its meaning:

| `CharSequence` value | `length()` | `isEmpty()` | Explanation |
| --- | ---: | --- | --- |
| `""` | 0 | `true` | Completely devoid of characters |
| `"Java"` | 4 | `false` | Has content |
| `"   "` | 3 | `false` | Has three space characters; empty differs from whitespace-only |
| `"\n"` | 1 | `false` | Newline is also a character in the sequence |
| `new StringBuilder()` | 0 | `true` | Builder contains no characters yet |
| `new StringBuilder(100)` | 0 | `true` | Preallocated `capacity` differs from content `length` |
| `new StringBuffer("15")` | 2 | `false` | Different concrete type, still a `CharSequence` |

`length()` is the number of `char` units (UTF-16 code units), not necessarily the number of Unicode code points or characters a reader sees. However, to decide *empty versus non-empty*, checking `length() == 0` is sufficient.

### 2.1. Why Use the Interface Name Instead of `String`?

The following lines illustrate a method/variable receiving a `Predicate<CharSequence>`:

~~~java
Predicate<CharSequence> empty = CharSequence::isEmpty;
Predicate<CharSequence> equivalent = value -> value.isEmpty();
~~~

This is a **code snippet inside a class/method that imports `java.util.function.Predicate`**, not a standalone program. Both predicates test a non-null `CharSequence` object.

With `Stream<CharSequence>`, `String::isEmpty` is not a general option because the pipeline may contain `StringBuilder` and `StringBuffer`. Conversely, `CharSequence::isEmpty` can be used on `Stream<String>` because every `String` implements `CharSequence`.

## 3. How Does the Method Reference Work?

The syntax `TypeName::instanceMethod` is not bound in advance to a specific object. When the pipeline invokes the predicate for each element, **that element becomes the receiver**:

~~~java
.filter(CharSequence::isEmpty)
~~~

is semantically equivalent to:

~~~java
.filter(sequence -> sequence.isEmpty())
~~~

If the stream type is `Stream<CharSequence>`, `filter(...)` accepts `Predicate<? super CharSequence>`. The method reference `CharSequence::isEmpty` is inferred as a predicate taking a `CharSequence` and returning `boolean`. This is a form of *target typing* for method references.

**Important rule:** `filter` only keeps elements for which the predicate returns **`true`**. Therefore:

- `filter(CharSequence::isEmpty)` **keeps empty elements**; suitable for counting or detecting empty data.
- `filter(Predicate.not(CharSequence::isEmpty))` **keeps non-empty elements**; suitable as a step to discard empty inputs.
- `filter(sequence -> !sequence.isEmpty())` also keeps non-empty elements, useful when the condition needs further explanation or combines multiple checks.

`Predicate.not(...)` is a still-supported API introduced in Java 11. It negates the result of a predicate. Using `Predicate.not(CharSequence::isEmpty)` helps the pipeline clearly express the intent "keep when not empty".

A method reference **does not invoke the method at the moment the pipeline is constructed**. `Stream.filter` is an *intermediate operation*; the predicate is evaluated when a terminal operation such as `count()`, `toList()`, or `collect(...)` requests data. This is particularly important when a `CharSequence` is a mutable object.

## 4. Standalone Java 17+ Example: Filtering Mixed Data in a Stream

Save all the following code to the file **`CharSequencePipelineDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.function.Predicate;
import java.util.stream.Stream;

public class CharSequencePipelineDemo {
    public static void main(String[] args) {
        List<CharSequence> values = List.of(
                "", "Java", new StringBuilder(),
                new StringBuilder("API"), "   ",
                new StringBuffer("15"), "\n");

        long emptyCount = values.stream()
                .filter(CharSequence::isEmpty)
                .count();

        List<String> nonEmpty = values.stream()
                .filter(Predicate.not(CharSequence::isEmpty))
                .map(CharSequence::toString)
                .map(s -> "<" + s.replace("\n", "\\n") + ">")
                .toList();

        List<String> nonBlank = values.stream()
                .filter(Predicate.not(CharSequence::isEmpty))
                .map(CharSequence::toString)
                .filter(Predicate.not(String::isBlank))
                .toList();

        List<CharSequence> withNull =
                Arrays.asList(null, "", new StringBuilder("ok"), null, "hi");
        List<String> nullSafe = withNull.stream()
                .filter(Objects::nonNull)
                .filter(Predicate.not(CharSequence::isEmpty))
                .map(CharSequence::toString)
                .toList();

        long stringStreamEmptyCount = Stream.of("", "a", " ")
                .filter(CharSequence::isEmpty)
                .count();

        System.out.println("emptyCount=" + emptyCount);
        System.out.println("nonEmpty=" + nonEmpty);
        System.out.println("nonBlank=" + nonBlank);
        System.out.println("nullSafe=" + nullSafe);
        System.out.println("stringStreamEmpty=" + stringStreamEmptyCount);
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac --release 17 CharSequencePipelineDemo.java
java CharSequencePipelineDemo
~~~

**Verified stdout:**

~~~text
emptyCount=2
nonEmpty=[<Java>, <API>, <   >, <15>, <\n>]
nonBlank=[Java, API, 15]
nullSafe=[ok, hi]
stringStreamEmpty=1
~~~

### 4.1. Analyzing Each Result

**`emptyCount=2`:** There are two truly empty objects: `""` and `new StringBuilder()`. `"   "` and `"\n"` are not empty because their lengths are non-zero.

**`nonEmpty=[<Java>, <API>, <   >, <15>, <\n>]`:** The predicate is negated, so both spaces and the newline pass through the filter. `map(CharSequence::toString)` normalizes the result type to `String`; wrapping with `<...>` makes whitespace visible, and `replace("\n", "\\n")` turns the LF character into the two display characters `\` and `n`. The `<\n>` in stdout **is not an actual line break**.

**`nonBlank=[Java, API, 15]`:** After converting elements to `String`, the `String::isBlank` filter removes empty strings, spaces, and newlines, leaving three values with non-whitespace characters.

**`nullSafe=[ok, hi]`:** The line `filter(Objects::nonNull)` removes `null` elements before calling the instance method reference. The empty string is removed in the next filter.

**`stringStreamEmpty=1`:** A method reference whose receiver type is `CharSequence` still works with `Stream<String>`; only `""` is retained in the counting step.

The code creates a **new stream** on each call to `values.stream()`. A `Stream` that has already executed a terminal operation cannot be reused to run another pipeline.

### 4.2. Why Does `.toList()` Require JDK 17 or Higher?

`Stream.toList()` was introduced in Java 16, so the modern example uses `--release 17`. This method returns a **structurally unmodifiable list**; calling `add` or `remove` on the resulting list throws `UnsupportedOperationException`. If you need a mutable `ArrayList`, use the following snippet inside a Java method with appropriate imports:

~~~java
List<String> mutableResult = values.stream()
        .filter(Predicate.not(CharSequence::isEmpty))
        .map(CharSequence::toString)
        .collect(java.util.stream.Collectors.toCollection(
                java.util.ArrayList::new));
~~~

Structural unmodifiability of the `List` does not mean all element objects are immutable. In the main example, `map(CharSequence::toString)` produces immutable `String` outputs; if `StringBuilder` objects were kept directly in the list, the builders' contents could still be mutated.

## 5. Compiling Directly Targeting Java 15

The addition of `CharSequence.isEmpty()` in Java 15 does not depend on `Stream.toList()`. If an application has **source code that must stay compatible with Java 15**, you can use `collect(Collectors.toList())`, which remains a standard, supported API.

Save to **`CharSequenceJava15Demo.java`**:

~~~java
import java.util.List;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class CharSequenceJava15Demo {
    public static void main(String[] args) {
        List<CharSequence> values =
                List.of("", "Java", new StringBuilder("15"), " ");
        List<String> nonEmpty = values.stream()
                .filter(Predicate.not(CharSequence::isEmpty))
                .map(CharSequence::toString)
                .collect(Collectors.toList());
        System.out.println(nonEmpty.stream()
                .map(s -> "<" + s + ">")
                .collect(Collectors.joining(", ")));
    }
}
~~~

Use a JDK that supports compiling for target Java 15:

~~~bash
javac --release 15 CharSequenceJava15Demo.java
java CharSequenceJava15Demo
~~~

Output:

~~~text
<Java>, <15>, < >
~~~

`" "` is retained because it has length 1. This snippet demonstrates that `CharSequence::isEmpty` works directly on the Java 15 API; using `.toList()` in the modern example is an **additional capability of `Stream` in Java 16+**, not a requirement of `isEmpty()`.

`Collectors.toList()` **makes no guarantees** about the list type or mutability of the returned list; when a reliably mutable list is needed, use `Collectors.toCollection(ArrayList::new)`.

## 6. `isEmpty()` and `isBlank()` Are Not the Same

The two conditions serve two different data rules:

| Value | `isEmpty()` | `String.isBlank()` | Meaning |
| --- | --- | --- | --- |
| `""` | `true` | `true` | No characters |
| `" "` | `false` | `true` | Contains space, no content characters |
| `"\t\n"` | `false` | `true` | Whitespace only |
| `" Java "` | `false` | `false` | Has content characters |
| `"0"` | `false` | `false` | The string "0" is data, not empty |

`String.isBlank()` checks whether a string is empty or contains only code points recognized as whitespace by `Character.isWhitespace`. It is a method on **`String`**, not on the `CharSequence` interface. Therefore, for a `Stream<CharSequence>` that also contains builders, the following snippet is a clear option:

~~~java
stream.filter(Objects::nonNull)
      .map(CharSequence::toString)
      .filter(Predicate.not(String::isBlank))
~~~

This is an **illustrative pipeline snippet**, assuming `stream` has type `Stream<CharSequence>`. Converting to `String` unifies the type and semantics of the predicate. If you need to keep the `StringBuilder` objects themselves instead of converting to `String`, you must build a custom whitespace-checking predicate on `CharSequence` matching your business contract.

When data only needs to exclude **zero-length strings**, `Predicate.not(CharSequence::isEmpty)` suffices. For form inputs requiring **non-whitespace characters**, `String.isBlank()` is more appropriate after converting the data to `String`. `isEmpty()` **does not trim** and **does not modify** data.

## 7. Three Situations That Easily Break Pipelines

### 7.1. Having `null` in the Stream

`CharSequence::isEmpty` is a method call on the element itself. If an element is `null`, when the predicate is evaluated, the program throws `NullPointerException`. There is no automatic null check built into a method reference.

Deliberate approach when `null` must be excluded:

~~~java
List<String> result = withNull.stream()
        .filter(Objects::nonNull)
        .filter(Predicate.not(CharSequence::isEmpty))
        .map(CharSequence::toString)
        .toList();
~~~

This snippet is from the main program and has been verified. **Filter order matters:** you must filter out `null` before calling `isEmpty()`. If the business requirement is "`null` is equivalent to empty", a clear predicate might be:

~~~java
Predicate<CharSequence> emptyOrNull =
        value -> value == null || value.isEmpty();
~~~

This snippet is a **declaration in a scope where `Predicate` is imported**, not a standalone program. It uses short-circuit `||`, so it does not call `isEmpty()` on `null`. If you need to count empty values *including null*, use `filter(emptyOrNull)`; if you simply want to discard nulls and keep values with content, use the two-step filter from the main example. These two requirements have different meanings and must be decided beforehand.

`List.of(...)` does not allow null elements; to demonstrate source data containing nulls, the main example uses `Arrays.asList(...)`. Choose a collection that matches the actual nullability constraints of your data.

### 7.2. `CharSequence` Whose Content Changes Over Time

`String` is immutable, whereas `StringBuilder` and `StringBuffer` can be modified after creation. The method reference checks the length **at the moment the predicate runs**. Because intermediate Stream operations are lazy, a builder that was empty when assembling the pipeline may already have content when the terminal operation actually evaluates it.

Example:

~~~java
StringBuilder builder = new StringBuilder();
java.util.stream.Stream<CharSequence> pending =
        java.util.stream.Stream.<CharSequence>of(builder)
                .filter(CharSequence::isEmpty);

builder.append("changed");
long emptyNow = pending.count(); // 0
~~~

This is a **code snippet inside a method**, not a standalone program. The predicate sees that the builder already has content when `count()` runs. Once the terminal operation completes, the stream is consumed.

Avoid mutating a mutable `CharSequence` concurrently while a pipeline is reading it, especially with `parallelStream()`; check results can become inconsistent and depend on the concrete type's synchronization. If you need to process a point-in-time snapshot of the content, convert to `String` before putting it into the pipeline or use a properly synchronized snapshot mechanism.

### 7.3. `distinct()` Across Different `CharSequence` Implementations

The `CharSequence` contract **does not impose a unified `equals`/`hashCode` rule across all implementations**. `StringBuilder` and `StringBuffer` do not compare content like `String` via `equals`. Because `Stream.distinct()` relies on element equality comparison, objects with identical text may not be deduplicated.

Save **`DistinctCharSequenceDemo.java`** to verify:

~~~java
import java.util.List;

public class DistinctCharSequenceDemo {
    public static void main(String[] args) {
        List<CharSequence> values =
                List.of("ok", new StringBuilder("ok"), new StringBuffer("ok"));
        System.out.println("rawDistinct=" + values.stream().distinct().count());
        System.out.println("stringDistinct=" + values.stream()
                .map(CharSequence::toString).distinct().count());

        StringBuilder reserved = new StringBuilder(100);
        System.out.println("reservedEmpty=" +
                ((CharSequence) reserved).isEmpty());
        reserved.append("x");
        System.out.println("afterAppendEmpty=" +
                ((CharSequence) reserved).isEmpty());
    }
}
~~~

~~~bash
javac --release 17 DistinctCharSequenceDemo.java
java DistinctCharSequenceDemo
~~~

Output:

~~~text
rawDistinct=3
stringDistinct=1
reservedEmpty=true
afterAppendEmpty=false
~~~

The first two lines show that `map(CharSequence::toString)` is needed **before `distinct()`** if the requirement is to deduplicate records by **character content** regardless of object type. The latter two lines emphasize that `isEmpty` checks `length()` at the time of call, not the builder's `capacity()`.

## 8. Where Else Can This Method Reference Be Used Besides `filter`?

`CharSequence::isEmpty` can be used whenever an API accepts a compatible functional interface, typically `Predicate<CharSequence>`.

**Check whether any empty element exists:**

~~~java
boolean hasEmpty = values.stream().anyMatch(CharSequence::isEmpty);
~~~

`anyMatch` can short-circuit as soon as it finds the first matching element. If the stream is empty, the result is `false`.

**Check that all elements are non-empty:**

~~~java
boolean allNonEmpty = values.stream()
        .noneMatch(CharSequence::isEmpty);
~~~

`noneMatch` returns `true` when no empty element is found; on an empty stream, it also returns `true`. If you require "the list must have elements **and** have no empty elements", you must additionally check that the list/source is non-empty rather than relying solely on `noneMatch`.

**Check an optional value:**

~~~java
java.util.Optional<CharSequence> candidate =
        java.util.Optional.of((CharSequence) "");
boolean presentAndEmpty =
        candidate.filter(CharSequence::isEmpty).isPresent();
~~~

`presentAndEmpty` is `true`: the Optional contains a non-null object and that object is empty. Conversely, `Optional.empty().filter(...)` remains empty; the predicate is not called. The examples here are **illustrative snippets inside a method**, requiring an appropriate `values` source.

**Counting or filtering from `Stream<String>`:** `CharSequence::isEmpty` remains valid because the element type `String` implements `CharSequence`. You may choose `String::isEmpty` if working exclusively with `String` values, though using `CharSequence::isEmpty` expresses the condition over the broader interface.

## 9. When to Use a Method Reference vs. a Lambda?

Choose based on clarity of intent and readability:

| Goal | Recommendation |
| --- | --- |
| Select exact zero-length elements | `filter(CharSequence::isEmpty)` |
| Remove zero-length elements | `filter(Predicate.not(CharSequence::isEmpty))` |
| Remove null and zero-length elements | `filter(Objects::nonNull).filter(Predicate.not(CharSequence::isEmpty))` |
| Remove whitespace-only strings | `map(CharSequence::toString).filter(Predicate.not(String::isBlank))` |
| Condition needs extra arguments or business logic | `filter(value -> value.length() > minimumLength)` with `minimumLength` in scope |
| Complex check or type conversion | Use a lambda or a clearly named method, then a method reference to that method |

A method reference makes code shorter when an existing method already expresses the exact requirement. Do not force every predicate into a method reference if the business condition needs explanation. For example, stripping whitespace, normalizing letter case, validating data, and filtering empty values are distinct actions; `isEmpty()` does not replace those rules.

**Brevity does not guarantee higher performance.** Both `value -> value.isEmpty()` and `CharSequence::isEmpty` describe a single method invocation; the primary criterion is readability. If a pipeline is performance-critical, benchmark on real data rather than guessing from syntax.

## 10. Common Mistakes

1. **Writing `filter(CharSequence::isEmpty)` and expecting empty elements to be removed.** In reality, `filter` keeps elements for which the predicate is `true`. To discard empty elements, negate the predicate.
2. **Treating `"   "` or `"\n"` as empty.** `isEmpty` is only true when `length == 0`. If the requirement is to drop whitespace-only content, use `String.isBlank` on `String`.
3. **Placing `CharSequence::isEmpty` before a null-removal step.** A null receiver causes a `NullPointerException` when the pipeline executes.
4. **Using `String::isEmpty` for a pipeline that also holds builders.** `Stream<CharSequence>` may contain non-`String` types. Use `CharSequence::isEmpty` or normalize types first.
5. **Using `toList()` and then trying to `add`.** `Stream.toList()` returns a structurally unmodifiable list. If a mutable list is needed, choose a collector that creates a specific collection.
6. **Calling a terminal operation again on the same `Stream`.** Create a new stream from the source or store the result in a collection when reuse is needed.
7. **Calling `distinct()` before normalizing `CharSequence` implementations.** Different equality rules can cause sequences with identical content to be treated as distinct.
8. **Relying on a builder's state at pipeline creation time.** Streams are lazy and mutable inputs can change state before evaluation.
9. **Using `--release 14` with `CharSequence::isEmpty` and thinking the method reference syntax is wrong.** The API was added in Java 15, so lower compilation targets do not have this method on the interface.
10. **Confusing `CharSequence.isEmpty` with data validation.** It does not check encoding, whitespace-only content, minimum length, patterns, or business validity; additional predicates are required when those conditions apply.

## 11. Checklist for Applying in Projects

Before finalizing a pipeline, determine:

- **Input type:** `Stream<String>` or `Stream<CharSequence>`? Are there mutable types like `StringBuilder`?
- **Desired semantics:** strictly empty (`length == 0`), whitespace-only, or at least N useful characters?
- **Can the source contain nulls:** if yes, handle null explicitly before instance method calls.
- **Output object type:** if using `CharSequence::toString`, output is `String` content; if retaining builders, account for mutation.
- **Mutability of the resulting list:** `Stream.toList()` does not support structural modification.
- **Java version:** `CharSequence.isEmpty` is from Java 15, `Predicate.not` from Java 11, `Stream.toList` from Java 16. The main example compiles on Java 17+.
- **Boundary testing:** empty string, space string, newline, null (if the source permits it), empty `StringBuilder`, non-empty `StringBuilder`, and duplicate text across different implementations.

## 12. Self-Check Questions

**Question 1.** What is `Stream.of("", "A", " ").filter(CharSequence::isEmpty).count()`?  
**Answer:** `1`. Only `""` has length 0.

**Question 2.** Does `filter(Predicate.not(CharSequence::isEmpty))` exclude `"   "`?  
**Answer:** No. The string has three characters, so `isEmpty() == false` and its negation is `true`.

**Question 3.** Can `CharSequence::isEmpty` be called on `StringBuilder` elements?  
**Answer:** Yes. `StringBuilder` implements `CharSequence`; `isEmpty` reflects current `length()`, not `capacity()`.

**Question 4.** If a pipeline can contain `null`, what must be done before calling `CharSequence::isEmpty`?  
**Answer:** Use `filter(Objects::nonNull)` first or build a predicate that handles `null` intentionally.

**Question 5.** Why might the three values `"ok"`, `new StringBuilder("ok")`, and `new StringBuffer("ok")` fail to collapse under `distinct()`?  
**Answer:** `CharSequence` does not mandate a shared `equals/hashCode` rule; to compare content consistently, convert each element to `String` before `distinct()`.

**Question 6.** Is `CharSequence::isEmpty` available when compiling with target Java 14?  
**Answer:** No. The interface default method was added in Java 15.

**Question 7.** Why does the modern example use `javac --release 17` even though the topic belongs to Java 15?  
**Answer:** Because the example also uses `Stream.toList()`, which was introduced in Java 16; the `CharSequence.isEmpty` API itself has been available since Java 15, as the second example proves.

## 13. Official Documentation

- [Java SE 26 — `CharSequence.isEmpty()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/CharSequence.html#isEmpty()) — default method definition, `length()==0`, and `Since: 15`.
- [Java SE 15 — `CharSequence`](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/CharSequence.html) — confirms the API in Java 15.
- [Java SE 26 — `Stream.filter(...)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#filter(java.util.function.Predicate)) — predicate contract and intermediate operation behavior.
- [Java SE 26 — `Predicate.not(...)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/Predicate.html#not(java.util.function.Predicate)) — predicate negation (`Since: 11`).
- [Java SE 26 — `Stream.toList()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#toList()) — returns an unmodifiable list (`Since: 16`).
- [Java SE 26 — `String.isBlank()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html#isBlank()) — distinguishes empty data from whitespace-only strings.
