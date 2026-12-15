# Predicate.not and Negating Method References (Java 11+)

**Topic: Data Utilities.** When filtering data with Streams or building validation conditions, we often have a method that returns a `boolean`, such as `String.isBlank()`, but need to keep the elements that **do not satisfy** the condition. Java 11 adds the static method `Predicate.not(...)` to express negation concisely and clearly right around a method reference. This feature continues to be supported in modern Java.

This lesson explains its essence, syntax, type inference, `null` safety, differences from `Predicate.negate()`, condition composition, and an executable test suite for JDK 11 and later.

## 1. Background: Predicate<T> and Method References

`java.util.function.Predicate<T>` is a functional interface with the method:

```java
boolean test(T value);
```

The return value of `test` is `true` if the argument satisfies the condition, and `false` otherwise. For example:

```java
java.util.function.Predicate<String> isBlank = String::isBlank;
```

This is an **illustrative snippet** that can be placed inside a Java method. `String::isBlank` is a method reference pointing to an **instance method with no parameters**: the `String` argument passed to `Predicate.test` is used as the receiver of the call.

```text
isBlank.test("   ")  -> true
isBlank.test("Java") -> false
```

A `Stream.filter(predicate)` **retains** elements when `predicate.test(element) == true`. Therefore:

- `filter(String::isBlank)` retains empty strings or strings containing only Java whitespace.
- `filter(Predicate.not(String::isBlank))` retains strings with at least one code point that is not Java whitespace.

Note that `filter` only selects elements; it does not sanitize, modify content, or remove elements from the source collection.

## 2. The Predicate.not API: Signature and Contract

Since Java 11, `Predicate<T>` has the static method:

```java
static <T> Predicate<T> not(Predicate<? super T> target)
```

This is an **API signature**, not a method you need to redefine yourself. Its contract:

1. Accepts a target predicate that can test arguments of type `T` (or a supertype of `T`).
2. Returns another predicate with the **negated logical result**: true becomes false, false becomes true.
3. According to the Javadoc, the result is produced by calling `target.negate()`.
4. If the `target` argument itself is `null`, calling `Predicate.not(null)` throws `NullPointerException`.

| `target.test(x)` | `Predicate.not(target).test(x)` |
| :---: | :---: |
| `true` | `false` |
| `false` | `true` |

`Predicate.not` does not automatically check `null` for **data** passed in later, does not catch exceptions thrown by the predicate, and does not convert the return value into any other default value.

## 3. Why Do Method References Need Predicate.not?

A method reference expression is not a boolean value that can have the `!` operator written directly in front of it. The following forms are invalid syntax (shown only to illustrate errors, **do not compile**):

```java
// stream.filter(!String::isBlank);
// stream.filter(String::isBlank.negate());
```

The following three valid ways of negating are equivalent for the same non-null argument:

```java
// Written directly with a lambda
Predicate<String> a = s -> !s.isBlank();

// Java 11+: static method enables using a method reference inline
Predicate<String> b = Predicate.not(String::isBlank);

// Calling negate on an already-named Predicate
Predicate<String> isBlank = String::isBlank;
Predicate<String> c = isBlank.negate();
```

The snippet above assumes `java.util.function.Predicate` has been imported; place it inside a method when testing.

**When to use which?** For a concise pipeline like `stream.filter(Predicate.not(String::isBlank))`, using `Predicate.not` makes the intent clear. When you already have a predicate named `isBlank`, calling `isBlank.negate()` is natural and equivalent. The lambda `s -> !s.isBlank()` remains valid and useful when extra processing is needed; there is no requirement to replace every lambda with a method reference.

### Standalone Runnable Example: PredicateNotBasics.java

```java
import java.util.List;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class PredicateNotBasics {
    public static void main(String[] args) {
        List<String> values = List.of(
                "Java", "", " \t ", "Spring", "Kotlin");

        List<String> nonBlank = values.stream()
                .filter(Predicate.not(String::isBlank))
                .collect(Collectors.toList());

        long nonEmptyCount = values.stream()
                .filter(Predicate.not(String::isEmpty))
                .count();

        Predicate<String> isBlank = String::isBlank;
        Predicate<String> hasContent = isBlank.negate();

        System.out.println(nonBlank);
        System.out.println(nonEmptyCount);
        System.out.println(hasContent.test("Java 11"));
        System.out.println(hasContent.test(" \t "));
    }
}
```

```bash
javac --release 11 -encoding UTF-8 PredicateNotBasics.java
java PredicateNotBasics
```

Output:

```text
[Java, Spring, Kotlin]
4
true
false
```

In the data there are five strings: three containing letters, one empty string, and one containing only SPACE/TAB. `String.isBlank()` returns `true` for the last two strings, whereas `String.isEmpty()` only returns `true` for strings of length 0. Therefore, negating `isEmpty` keeps **4** elements, including `" \t "`; negating `isBlank` keeps only the **3** elements containing letters.

The definition of `isBlank` uses `Character.isWhitespace`; for some Unicode non-breaking spaces, such as U+00A0, Java does not consider them whitespace. Hence `Predicate.not(String::isBlank).test("\u00A0")` is `true`. If business logic needs to treat NBSP as "blank", define a custom predicate and write explicit tests rather than trying to alter the API semantics.

## 4. Type Inference of Predicate.not

`Predicate.not` is a **generic method**. The type `T` is inferred from the method reference, the target functional interface, and the surrounding context.

```java
Predicate<String> notBlank = Predicate.not(String::isBlank);
Predicate<String> blank = String::isBlank;
Predicate<String> sameResult = blank.negate();
```

These are illustrative snippets with `Predicate` already imported. In a `Stream<String>` pipeline, the `filter` method accepts `Predicate<? super String>`, providing the context for the compiler to type-check the method reference.

If a generic expression is too complex for the compiler to determine the intended type, declare a `Predicate<String>` variable as above, or specify an explicit *type witness*:

```java
var notBlank = Predicate.<String>not(String::isBlank);
```

The result is still `Predicate<String>`. Here `var` only infers the type of the **local variable**; the program is still statically type-checked at compile time.

### A Method Reference Must Match a Single-Argument Check

| Expression | Condition Checked |
| --- | --- |
| `String::isBlank` | String is empty or contains only Java whitespace |
| `String::isEmpty` | String length is 0 |
| `Objects::isNull` | Argument is `null` |
| `Objects::nonNull` | Argument is not `null` |
| `s -> s.startsWith("tmp")` | String starts with `tmp` |
| `s -> s.length() >= 5` | Length is at least 5 UTF-16 code units |

You cannot use `String::startsWith` directly as a `Predicate<String>` checking the `"tmp"` prefix: calling `startsWith` also requires the prefix argument. Fix it by writing `s -> s.startsWith("tmp")`.

`Predicate.not` accepts `Predicate<? super T>`, not directly a `Consumer<T>`, `Function<T,R>`, or `Supplier<Boolean>`. Any method reference used here must match the signature of a predicate returning boolean with one argument.

## 5. Null: Negation Does Not Make a Method Reference Safe

The following example **can throw a NullPointerException** if `values` contains a `null` element:

```java
values.stream().filter(Predicate.not(String::isBlank));
```

Because `String::isBlank` is an instance method reference, when the receiver is `null`, the `isBlank()` call itself fails. `Predicate.not` has no mechanism to replace the receiver with an empty string or automatically skip that element.

Safe way to filter a list that may contain nulls:

```java
values.stream()
        .filter(Objects::nonNull)
        .map(String::strip)
        .filter(Predicate.not(String::isBlank));
```

This is an **illustrative pipeline snippet**; `values` must be an appropriate source collection/stream. Pay attention to the order: eliminate `null` before calling the instance methods `strip` and `isBlank`.

### Standalone Runnable Example: PredicateNotNullSafety.java

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class PredicateNotNullSafety {
    public static void main(String[] args) {
        List<String> values = Arrays.asList(
                null, "  Java  ", "", " \t", null, "Spring");

        List<String> cleaned = values.stream()
                .filter(Objects::nonNull)
                .map(String::strip)
                .filter(Predicate.not(String::isBlank))
                .collect(Collectors.toList());

        Predicate<String> present = Objects::nonNull;
        Predicate<String> safeNonBlank =
                present.and(Predicate.not(String::isBlank));

        Predicate<String> isNull = Predicate.not(Objects::nonNull);

        System.out.println(cleaned);
        System.out.println(safeNonBlank.test(null));
        System.out.println(safeNonBlank.test("Java"));
        System.out.println(isNull.test(null));

        try {
            values.stream()
                    .filter(Predicate.not(String::isBlank))
                    .count();
        } catch (NullPointerException ex) {
            System.out.println("NPE: null input");
        }
    }
}
```

```bash
javac --release 11 -encoding UTF-8 PredicateNotNullSafety.java
java PredicateNotNullSafety
```

```text
[Java, Spring]
false
true
true
NPE: null input
```

`Predicate.and` evaluates the right-hand side **only when** the left-hand side returns `true` (*short-circuit*). Therefore `safeNonBlank.test(null)` evaluates to `false` without calling `String.isBlank()` on `null`.

Distinguish between:

- `Predicate.not(null)`: the **target predicate** argument is null; the error occurs **when creating the negated predicate**.
- `Predicate.not(String::isBlank).test(null)`: the target predicate is valid, but the **data** is null; the error occurs **during evaluation**.

Negating `Objects::nonNull` is logically equivalent to `Objects::isNull`; when you only want to check for null, `Objects::isNull` is usually used directly for better readability.

## 6. Meaning of Predicate<? super T>: Using a Supertype Predicate

The `? super T` wildcard in the signature allows using a predicate that tests a supertype of `T` to build a `Predicate<T>`.

### Standalone Runnable Example: PredicateSuperType.java

```java
import java.util.function.Predicate;

public class PredicateSuperType {
    public static void main(String[] args) {
        Predicate<CharSequence> emptySequence =
                sequence -> sequence.length() == 0;

        Predicate<String> nonEmptyString =
                Predicate.not(emptySequence);

        System.out.println(nonEmptyString.test("Java"));
        System.out.println(nonEmptyString.test(""));
    }
}
```

```bash
javac --release 11 -encoding UTF-8 PredicateSuperType.java
java PredicateSuperType
```

```text
true
false
```

`String` implements `CharSequence`, so a predicate for `CharSequence` can evaluate a `String`. The API allows using it to create a negated predicate for strings without casting.

## 7. Combining and, or, and Negation

The following methods continue to be supported on `Predicate<T>`:

- `p.and(q)` represents `p(x) && q(x)`, short-circuiting when `p` returns `false`.
- `p.or(q)` represents `p(x) || q(x)`, short-circuiting when `p` returns `true`.
- `p.negate()` or `Predicate.not(p)` represents `!p(x)`.

Where the negation is placed changes the result:

| Expression | Logical Operation |
| --- | --- |
| `Predicate.not(p.and(q))` | `!(p && q) = !p || !q` |
| `Predicate.not(p.or(q))` | `!(p || q) = !p && !q` |
| `Predicate.not(p).and(q)` | `!p && q` |
| `Predicate.not(p).and(Predicate.not(q))` | `!p && !q` |

The first two rows apply De Morgan's laws. In particular, `!(p && q)` is **not** equivalent to `!p && !q`.

### Standalone Runnable Example: PredicateComposition.java

```java
import java.util.function.Predicate;

public class PredicateComposition {
    public static void main(String[] args) {
        Predicate<String> startsWithApi =
                value -> value.startsWith("api");
        Predicate<String> atLeastFive =
                value -> value.length() >= 5;

        Predicate<String> notBoth =
                Predicate.not(startsWithApi.and(atLeastFive));

        Predicate<String> neither =
                Predicate.not(startsWithApi)
                        .and(Predicate.not(atLeastFive));

        System.out.println(notBoth.test("api"));
        System.out.println(neither.test("api"));
        System.out.println(notBoth.test("api42"));
        System.out.println(neither.test("xy"));
    }
}
```

```bash
javac --release 11 -encoding UTF-8 PredicateComposition.java
java PredicateComposition
```

```text
true
false
false
true
```

`"api"` matches the prefix but is shorter than 5 characters: `notBoth` returns `true`, `neither` returns `false`. `"api42"` satisfies both, so `notBoth` returns `false`. `"xy"` satisfies neither condition, so `neither` returns `true`.

Predicates in `and`/`or` are evaluated in order and short-circuit per the API contract. Exceptions from any predicate that is actually invoked propagate outward. Whenever possible, keep predicates free of side effects so logic does not depend on evaluation count or parallel execution.

## 8. Caution: filter Retains Elements, removeIf Removes Elements

`Predicate.not` can be used in APIs that accept `Predicate<T>`, such as `Stream.filter`, `Collection.removeIf`, `Stream.anyMatch`, `allMatch`, `noneMatch`. However, how the predicate is consumed differs.

Given the list `["", "Java", " "]`:

| Usage | Result |
| --- | --- |
| `stream().filter(Predicate.not(String::isBlank))` | Retains `"Java"` in the resulting Stream |
| `list.removeIf(String::isBlank)` | Removes `""` and `" "` |
| `list.removeIf(Predicate.not(String::isBlank))` | Removes `"Java"`, keeps the two blank strings |

With `removeIf`, `true` means **remove**. It is not a non-mutating filter operation. If using an unmodifiable list created with `List.of(...)`, removal operations are not supported; use `ArrayList` if you genuinely want to mutate the list.

### Standalone Runnable Example: PredicateCollectionUse.java

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class PredicateCollectionUse {
    public static void main(String[] args) {
        List<String> source = List.of("", "Java", " ", "Spring");

        List<String> filtered = source.stream()
                .filter(Predicate.not(String::isBlank))
                .collect(Collectors.toList());

        List<String> mutable = new ArrayList<>(source);
        mutable.removeIf(String::isBlank);

        List<String> opposite = new ArrayList<>(source);
        opposite.removeIf(Predicate.not(String::isBlank));

        System.out.println(filtered);
        System.out.println(mutable);
        System.out.println(opposite.size());
        System.out.println(opposite.get(0).isEmpty());
        System.out.println(opposite.get(1).isBlank());
        System.out.println(source.size());
    }
}
```

```bash
javac --release 11 -encoding UTF-8 PredicateCollectionUse.java
java PredicateCollectionUse
```

```text
[Java, Spring]
[Java, Spring]
2
true
true
4
```

`filtered` and `mutable` both retain `"Java"` and `"Spring"` through two different mechanisms. `opposite` retains the two blank elements, and `source` still has four elements. Checking the size together with `isEmpty`/`isBlank` avoids ambiguity when printing strings that look like spaces.

## 9. Do Not Confuse Predicate<T> with Primitive Predicates

`IntPredicate`, `LongPredicate`, and `DoublePredicate` are separate functional interfaces for primitive types. They cannot be passed directly to `Predicate.not` because the method accepts `Predicate<? super T>`, not `IntPredicate`.

```java
java.util.function.IntPredicate even = n -> n % 2 == 0;
java.util.function.IntPredicate odd = even.negate();
System.out.println(odd.test(3)); // true
```

This is a valid illustrative snippet inside a method. For `IntStream.filter(...)`, use `IntPredicate.negate()` or a boolean-returning lambda such as `n -> n % 2 != 0`. Specialized APIs reduce the need for boxing, which does not mean `Predicate.not` automatically converts them.

## 10. Stream Execution: Lazy, Null, and Side Effects

- `Stream.filter(...)` is a *lazy* intermediate operation; the predicate is typically invoked when a terminal operation such as `collect`, `count`, or `forEach` runs.
- A Stream object is consumed by a single pipeline; do not reuse the same Stream after a terminal operation.
- A method reference preserves the behavior of the underlying method; if the method throws an exception, negation does not catch it.
- With parallel streams, predicates should not depend on mutable state or produce uncontrolled side effects.
- When handling potentially null data or complex Unicode data, define the validation contract explicitly before choosing `String::isBlank` or a custom predicate.

## 11. Regression Tests: Verifying Concrete Results

The following example requires no external libraries and throws `AssertionError` if a result is wrong. It uses a `check` method because Java's `assert` keyword may be disabled unless `-ea` is enabled.

### PredicateNotRegression.java

```java
import java.util.Objects;
import java.util.function.Predicate;

public class PredicateNotRegression {
    private static int checks = 0;

    private static void check(String name, boolean expected, boolean actual) {
        checks++;
        if (expected != actual) {
            throw new AssertionError(name + ": expected="
                    + expected + ", actual=" + actual);
        }
    }

    public static void main(String[] args) {
        Predicate<String> nonBlank = Predicate.not(String::isBlank);
        check("empty", false, nonBlank.test(""));
        check("spaces", false, nonBlank.test("   "));
        check("tab", false, nonBlank.test("\t"));
        check("content", true, nonBlank.test("Java"));
        check("NBSP", true, nonBlank.test("\u00A0"));

        Predicate<String> nonEmpty = Predicate.not(String::isEmpty);
        check("blank but nonempty", true, nonEmpty.test(" "));

        Predicate<String> notTemp =
                Predicate.not(s -> s.startsWith("tmp"));
        check("other prefix", true, notTemp.test("report"));
        check("tmp prefix", false, notTemp.test("tmp-report"));

        Predicate<String> isNull = Predicate.not(Objects::nonNull);
        check("null", true, isNull.test(null));
        check("nonNull", false, isNull.test("x"));

        Predicate<String> startsApi = s -> s.startsWith("api");
        Predicate<String> longEnough = s -> s.length() >= 5;
        Predicate<String> notBoth =
                Predicate.not(startsApi.and(longEnough));
        Predicate<String> neither =
                Predicate.not(startsApi).and(Predicate.not(longEnough));

        check("notBoth", true, notBoth.test("api"));
        check("neither", false, neither.test("api"));

        System.out.println("PASS: " + checks + " assertions");
    }
}
```

```bash
javac --release 11 -encoding UTF-8 PredicateNotRegression.java
java PredicateNotRegression
```

```text
PASS: 12 assertions
```

The test suite consists of 5 blank cases, 1 case distinguishing empty/blank, 2 prefix cases, 2 null cases, and 2 predicate composition cases: 12 assertions in total. When bringing these into a project, you can convert the cases into JUnit unit tests matching the JUnit version supported by the project.

## 12. Common Mistakes and Self-Check

1. **Thinking `Predicate.not` checks for null automatically.** It only negates the boolean. A null argument passed to an instance method reference like `String::isBlank` can still cause an NPE.
2. **Using `isEmpty` instead of `isBlank` arbitrarily.** The string `" \t"` is non-empty yet blank; negating the two predicates yields different results.
3. **Writing `!String::isBlank` or `String::isBlank.negate()`.** This is invalid syntax; use `Predicate.not(String::isBlank)` or assign to a `Predicate<String>` variable and call `negate()`.
4. **Confusing the meaning of `true` in `filter` and `removeIf`.** One retains the element, the other removes it.
5. **Misapplying De Morgan's laws.** `!(p && q)` is equivalent to `!p || !q`, not `!p && !q`.
6. **Passing `IntPredicate` or a non-boolean-returning function to `Predicate.not`.** Choose the proper functional interface and negation method.
7. **Ignoring the target type.** If generic inference is complex, write `Predicate<T>` explicitly or `Predicate.<T>not(...)`.
8. **Assuming negation sanitizes data.** `Predicate.not` does not trim, strip, alter characters, synchronize data, or handle exceptions.

### Self-Practice

**A.** Which elements does `List.of("", "Java", "  ").stream().filter(Predicate.not(String::isBlank))` retain?

**B.** Does `Predicate.not(String::isBlank).test(null)` return `true` or `false`?

**C.** Which elements does `list.removeIf(Predicate.not(String::isBlank))` remove?

**D.** If you already have `Predicate<String> valid`, can you use `valid.negate()` instead of `Predicate.not(valid)`?

**E.** Is `Predicate.not(p.or(q))` equivalent to `Predicate.not(p).or(Predicate.not(q))`?

**Answers:** A: only `"Java"`. B: throws `NullPointerException`; it does not return a boolean. C: removes **non-blank** elements. D: yes, per the API contract. E: no; the correct equivalent is `!p && !q`.

## Official Documentation

- [Java SE 11 — Predicate<T>: not, negate, and, or](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/function/Predicate.html).
- [Java SE 25 — Predicate<T> remains supported](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Predicate.html).
- [Java SE 11 — Stream.filter and terminal operations](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/stream/Stream.html).
- [Java SE 11 — String.isBlank, String.isEmpty, String.strip](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html).
- [Java SE 11 — Collection.removeIf](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Collection.html).
