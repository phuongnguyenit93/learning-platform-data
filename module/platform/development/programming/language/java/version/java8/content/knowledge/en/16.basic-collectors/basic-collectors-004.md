# Collectors.joining: delimiter, prefix, and suffix in Java Stream

`Collectors.joining(...)` is a **terminal Stream collector** that combines character-sequence elements into **a single `String`**. This feature has been available since Java 8 and remains a standard API in modern Java. This lesson focuses on the three components of the output string:

- **`delimiter`**: separator placed **between** two adjacent elements.
- **`prefix`**: string placed **once at the beginning** of the result.
- **`suffix`**: string placed **once at the end** of the result.

For example, given three elements `"An"`, `"Binh"`, and `"Chi"`:

```text
Elements:       "An"    "Binh"    "Chi"
delimiter:      " | "
prefix/suffix:  "["  and  "]"
Result:         [An | Binh | Chi]
```

When you want to display labels, paths, option lists, or log entries, `joining` eliminates the need to manually handle "whether to add a separator before or after the last element."

## 1. Three Overloads of `Collectors.joining`

The overloads belong to `java.util.stream.Collectors` and return a `Collector<CharSequence, ?, String>`:

| Syntax | Effect | Example on `["An", "Binh", "Chi"]` |
| --- | --- | --- |
| `Collectors.joining()` | Concatenates directly, with no separator or wrapper | `AnBinhChi` |
| `Collectors.joining(delimiter)` | Inserts separator **only between** elements | With `" | "` → `An | Binh | Chi` |
| `Collectors.joining(delimiter, prefix, suffix)` | Uses separator, adds leading and trailing strings | With `" | ", "[", "]"` → `[An | Binh | Chi]` |

Full signature of the three-argument overload:

```java
public static Collector<CharSequence, ?, String> joining(
        CharSequence delimiter,
        CharSequence prefix,
        CharSequence suffix)
```

`CharSequence` is the interface implemented by `String`. `joining` does not automatically call `toString()` on arbitrary object types; if the source contains numbers, enums, or other objects, convert each element to a string first (`map`) or use `Collectors.mapping` as a downstream collector.

How to read the expression:

```java
String text = names.stream()
        .collect(Collectors.joining(", ", "[", "]"));
```

1. `names.stream()` supplies the names in the source's iteration order.
2. `joining(", ", "[", "]")` creates a collector using `", "` as delimiter, `"["` as prefix, and `"]"` as suffix.
3. `collect(...)` is the terminal operation that executes the pipeline and returns a `String`.
4. The delimiter is never added before the first element or after the last element. Prefix/suffix are not delimiters.

### Visualizing the Formula

For elements `x1, x2, ..., xn` with `n >= 1`:

```text
result = prefix + x1 + delimiter + x2 + ... + delimiter + xn + suffix
```

For **0 elements**, the result of the three-argument overload is:

```text
result = prefix + suffix
```

If you use `joining()` or `joining(delimiter)` on an empty source, the result is the empty string `""`.

## 2. Complete Example: Three Overloads, Single Element, and Empty Source

Create file `JoiningBasicsDemo.java`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class JoiningBasicsDemo {
    public static void main(String[] args) {
        List<String> names = Arrays.asList("An", "Binh", "Chi");

        System.out.println("plain = "
                + names.stream().collect(Collectors.joining()));
        System.out.println("delimiter = "
                + names.stream().collect(Collectors.joining(" | ")));
        System.out.println("wrapped = "
                + names.stream().collect(Collectors.joining(" | ", "[", "]")));

        System.out.println("single = "
                + Stream.of("An").collect(Collectors.joining(" | ", "[", "]")));
        System.out.println("empty = "
                + Stream.<String>empty()
                        .collect(Collectors.joining(" | ", "[", "]")));
        System.out.println("empty no wrap = <"
                + Stream.<String>empty()
                        .collect(Collectors.joining(" | ")) + ">");
    }
}
```

Compile and run with JDK 17+ (the code uses APIs available since Java 8):

```bash
javac -encoding UTF-8 JoiningBasicsDemo.java
java JoiningBasicsDemo
```

Exact output:

```text
plain = AnBinhChi
delimiter = An | Binh | Chi
wrapped = [An | Binh | Chi]
single = [An]
empty = []
empty no wrap = <>
```

**What to notice:** a single-element source still gets prefix/suffix with no delimiter; an empty source still gets `"["` and `"]"` because they belong to **the whole result**, not to individual elements. The `<>` characters on the last line come from `System.out.println` to make the empty string clearly visible, not from the collector.

## 3. Handling Empty Streams and Empty String Elements

Three cases that look similar yet differ in element count:

| Input | Calling `joining(",", "[", "]")` | Result |
| --- | --- | --- |
| No elements | `Stream.<String>empty()` | `[]` |
| One element that is empty string `""` | `Stream.of("")` | `[]` |
| Two elements both empty strings | `Stream.of("", "")` | `[,]` |
| Three elements: empty, empty, `"X"` | `Stream.of("", "", "X")` | `[,,X]` |
| One element `"A"` | `Stream.of("A")` | `[A]` |

**Important note:** displaying `[]` **is not enough to tell whether the Stream was empty or had one empty-string element**. Once the string is built, element-count information can be lost. If business logic needs to know "there is no data", check the source or collect additional metadata before formatting; do not infer it from the `String` result.

With `joining("; ", "(", ")")`, an empty input produces `()`. With `joining("; ")`, an empty input produces `""`. The delimiter is not written into the result unless there are **two elements** to separate.

## 4. Normalizing Data Before `joining`

`joining` only **joins** input strings. It does not trim whitespace, filter empty strings, drop `null`, sort, convert numbers to strings, or add parentheses around **each** element.

Place `filter`, `map`, and `sorted` operations before `collect`:

```text
Source → [filter data] → [convert to CharSequence] → [sort if needed] → collect(joining(...))
```

Practical examples:
- `Integer` IDs: `map(String::valueOf)` then `joining(",")`.
- Input names containing whitespace, empty values, and `null`: `filter(Objects::nonNull)`, `map(String::trim)`, `filter(s -> !s.isEmpty())` before joining.
- If you want each element wrapped in its own parentheses: `map(s -> "(" + s + ")")` then `joining(...)`. `prefix`/`suffix` only wrap **the entire string**.

Create file `JoiningDataDemo.java`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class JoiningDataDemo {
    public static void main(String[] args) {
        List<Integer> ids = Arrays.asList(7, 12, 35);
        System.out.println("ids = "
                + ids.stream()
                        .map(String::valueOf)
                        .collect(Collectors.joining(",", "ids=", "")));

        List<String> raw = Arrays.asList("  red ", "", null, " blue ", "  ");
        String cleaned = raw.stream()
                .filter(Objects::nonNull)
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .collect(Collectors.joining(", ", "<", ">"));
        System.out.println("cleaned = " + cleaned);

        String perItem = Stream.of("x", "y")
                .map(s -> "(" + s + ")")
                .collect(Collectors.joining(" + ", "begin=", "!"));
        System.out.println("per item = " + perItem);
    }
}
```

```bash
javac -encoding UTF-8 JoiningDataDemo.java
java JoiningDataDemo
```

```text
ids = ids=7,12,35
cleaned = <red, blue>
per item = begin=(x) + (y)!
```

Explanation:
- `map(String::valueOf)` turns numbers into `String`, matching the element type `joining` expects. `ids=` is the **prefix**; the suffix here is the empty string.
- The color list had `null`, whitespace, and empty strings filtered out before joining; `< >` wraps **the entire result**, not each individual color.
- `map(s -> "(" + s + ")")` formats each element; `begin=` and `!` appear only once.

If language-aware case normalization is needed, use an explicit locale rule (`toLowerCase(Locale.ROOT)` for locale-independent identifiers, or a specific locale for natural-language data). `joining` does not handle this.

## 5. `null`: Distinguishing Elements, Arguments, and Sources

### 5.1. `null` Elements Are Not Automatically Ignored

For overloads with a delimiter, the collector uses `StringJoiner` to accumulate elements. By the `StringJoiner.add` contract, if the element added is `null`, the literal text `"null"` (four letters) is inserted into the result:

```java
String value = Stream.of("A", null, "B")
        .collect(Collectors.joining("|", "[", "]"));
// "[A|null|B]"
```

This is **not JSON null** and cannot be treated as cleaned data. If `null` is invalid data, filter or replace it explicitly:

```java
String withoutNull = Stream.of("A", null, "B")
        .filter(Objects::nonNull)
        .collect(Collectors.joining("|", "[", "]"));
// "[A|B]"

String withFallback = Stream.of("A", null, "B")
        .map(s -> s == null ? "(missing)" : s)
        .collect(Collectors.joining("|", "[", "]"));
// "[A|(missing)|B]"
```

The two snippets above are illustrative code in a context that already imports `java.util.Objects`, `java.util.stream.Collectors`, and `java.util.stream.Stream`. Choose filtering or fallback display according to the data contract, not by habit.

### 5.2. `null` for `delimiter`, `prefix`, or `suffix` Is an Error

All three parameters of the three-argument overload must be non-`null`. Passing `null` can cause `collect(...)` to throw `NullPointerException` even on an empty source; to mean "none" for delimiter/prefix/suffix, pass `""` instead. For example:

```java
Stream.<String>empty()
        .collect(Collectors.joining(null, "[", "]"));
// NullPointerException
```

Do not confuse this with a `null` element: a `null` element is converted to the text `"null"` per `StringJoiner.add`, whereas **`null` configuration arguments are invalid**.

If the **source variable** is `null` (for example, `List<String> source = null;`), `source.stream()` already throws `NullPointerException` **before** the collector runs. Handle a null source per application policy rather than expecting `joining` to turn it into an empty Stream.

### 5.3. Example Verifying Exceptions and Ordering

Create file `JoiningEdgeCasesDemo.java`:

```java
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class JoiningEdgeCasesDemo {
    public static void main(String[] args) {
        System.out.println("null element = "
                + Stream.of("A", null, "B")
                        .collect(Collectors.joining("|", "[", "]")));
        System.out.println("empty element = "
                + Stream.of("", "", "X")
                        .collect(Collectors.joining(",", "<", ">")));
        System.out.println("empty input = "
                + Stream.<String>empty()
                        .collect(Collectors.joining(",", "<", ">")));

        try {
            Stream.<String>empty()
                    .collect(Collectors.joining(null, "[", "]"));
        } catch (NullPointerException e) {
            System.out.println("null delimiter = NullPointerException");
        }

        String ordered = Stream.of("b", "a", "c")
                .sorted()
                .parallel()
                .collect(Collectors.joining(",", "{", "}"));
        System.out.println("sorted parallel = " + ordered);
    }
}
```

```bash
javac -encoding UTF-8 JoiningEdgeCasesDemo.java
java JoiningEdgeCasesDemo
```

```text
null element = [A|null|B]
empty element = <,,X>
empty input = <>
null delimiter = NullPointerException
sorted parallel = {a,b,c}
```

`empty element` has three elements (two empty strings and `"X"`), so two commas still appear. `empty input` has 0 elements, leaving only prefix `<` and suffix `>`. The `sorted().parallel()` example still produces `a,b,c` because `Stream.of(...)` is ordered and `sorted()` establishes the encounter order.

## 6. Element Order, Parallel Streams, and Nested Collectors

`Collectors.joining` joins in the Stream's **encounter order** **when the Stream is ordered**:

- `List.stream()` traverses in list order; `Stream.of(...)` traverses in argument order.
- `sorted()` establishes a sorted order before joining. `distinct()` removes duplicates per the Stream contract without adding separators itself.
- For an ordered Stream, `parallel()` does not mean the resulting string will be scrambled: `joining` still respects encounter order. Running in parallel is not guaranteed to be faster for small data.
- For a source without a guaranteed order (such as a `HashSet`), `joining` output has no predictable order across environments/runs. If UI or snapshot tests require stability, sort explicitly: `source.stream().sorted().collect(Collectors.joining(", "))`.

`joining` can also serve as a downstream collector when grouping data. The following example is a **snippet inside a method** that imports `java.util.Map`, `java.util.TreeMap`, `java.util.stream.Stream`, and `java.util.stream.Collectors`:

```java
Map<Character, String> byInitial = Stream.of("An", "Anh", "Binh")
        .collect(Collectors.groupingBy(
                s -> s.charAt(0),
                TreeMap::new,
                Collectors.joining(" / ")));

System.out.println(byInitial.get('A')); // An / Anh
System.out.println(byInitial.get('B')); // Binh
```

`groupingBy` partitions into groups; `joining` formats each group's string. `TreeMap` here makes the Map's key order predictable; joining within each group follows the encounter order of the corresponding values.

## 7. How `Collectors.joining` Differs from `String.join` and `StringJoiner`

| API | Best Suited When | Example |
| --- | --- | --- |
| `Collectors.joining(", ", "[", "]")` | Already in a Stream/pipeline with `map`, `filter`, `sorted`; want surrounding prefix/suffix | `names.stream().collect(...)` |
| `String.join(", ", names)` | Already have an `Iterable<? extends CharSequence>` or simple list of elements; only need a delimiter | `String.join(", ", names)` |
| `new StringJoiner(", ", "[", "]")` | Adding elements imperatively across branches outside a Stream pipeline | `joiner.add("A").add("B").toString()` |

All three APIs remain supported in modern Java. `String.join` has no overload taking separate `prefix` and `suffix`; you can wrap with string concatenation, though in a Stream pipeline the three-argument overload of `Collectors.joining` expresses intent more clearly.

The delimiter-based overloads rely on `StringJoiner` under the hood: it knows when to insert delimiters between elements, and when no elements have been added, the default value is `prefix + suffix`. `StringJoiner` directly provides `setEmptyValue(...)` for custom empty display, which is **not a built-in parameter** of `Collectors.joining`. If "empty" formatting carries specific business meaning, decide from the data or element count instead of trying to infer it from the joined string.

Choose based on data structure and code clarity; avoid claiming `joining` is always faster than every loop or `StringBuilder` concatenation in all scenarios. Do not use `parallel()` just to speed up a small formatting step.

## 8. Common Design Mistakes

**Mistake 1 — Using `Collectors.joining` directly on numbers or arbitrary objects.**

```java
List<Integer> ids = Arrays.asList(1, 2, 3);
// ids.stream().collect(Collectors.joining(",")); // Does not compile.

String csv = ids.stream()
        .map(String::valueOf)
        .collect(Collectors.joining(","));
// "1,2,3"
```

The collector expects `CharSequence` elements; `map` converts numbers to strings first. The snippet above illustrates usage inside a method with `Arrays`, `List`, and `Collectors` imported.

**Mistake 2 — Misunderstanding prefix/suffix as applying to each element.**

```java
Stream.of("A", "B").collect(Collectors.joining(",", "(", ")"));
// "(A,B)", not "(A),(B)"

Stream.of("A", "B")
        .map(s -> "(" + s + ")")
        .collect(Collectors.joining(","));
// "(A),(B)"
```

**Mistake 3 — Expecting a trailing delimiter at the end of the string.** `joining(",")` produces `"A,B"`, not `"A,B,"`. If a protocol genuinely requires a trailing character, format per the protocol explicitly; do not misinterpret `suffix` as a "repeated delimiter."

**Mistake 4 — Using `joining` to arbitrarily export CSV/JSON/XML.** `joining` only inserts characters and **does not escape** commas, quotes, newlines, or format-specific special characters. For example, joining `"Nguyen, An"` and `"Binh"` with `","` produces a string that looks like three CSV columns. For real CSV data, use a writer capable of standard quoting/escaping. For JSON/XML, use a dedicated serializer. Wrapping with `"["` and `"]"` **does not** automatically produce valid JSON for arbitrary elements.

**Mistake 5 — Ignoring `null` or whitespace-only strings.** `joining` does not filter `null`. `Stream.of("A", null).collect(joining(","))` results in `"A,null"`. When missing values should be dropped, use `filter(Objects::nonNull)`; when blank strings should be dropped, use `map(String::trim)` followed by `filter(s -> !s.isEmpty())`, as in the runnable example above.

**Mistake 6 — Assuming any source's order is fixed.** `HashSet` and Streams marked `unordered()` do not guarantee a stable encounter order. If output is used in comparison logs, tests, or data signatures, add `sorted()` with an appropriate comparator before `joining`.

**Mistake 7 — Reusing a Stream that has already terminated.**

```java
Stream<String> stream = Stream.of("A", "B");
String first = stream.collect(Collectors.joining(","));
// stream.collect(Collectors.joining("|")); // Error: Stream has already been consumed.
```

When the source is a `List`, call `list.stream()` each time a new pipeline is needed. Do not invoke multiple terminal operations on the same Stream object.

## 9. Process for Choosing Parameters to Fit Requirements

1. **Identify input elements.** If not `CharSequence`, use `map` to convert; if data may contain `null`, decide whether to filter or replace with a label.
2. **Identify the actual separator.** Use `", "` for readable lists, `" | "` for logs, `"\n"` for multi-line output. The delimiter appears only between two elements.
3. **Determine whether the entire result needs wrapping.** If yes, use the three-argument overload and pass `prefix`/`suffix`; if not, use the one-argument overload; if no delimiter is needed, use the zero-argument overload.
4. **Determine the meaning of an empty set.** The three-argument overload always yields `prefix + suffix` when empty; if you want a "no data" message, handle it beforehand or track count metadata alongside.
5. **Determine ordering and format validity requirements.** Sort when stable output is needed; do not use `joining` as a CSV/JSON/XML serializer.
6. **Treat the result as a formatted `String`.** Do not rely on the delimiter to reliably split elements back out if element content itself can contain the delimiter.

## 10. Self-Check

**Question 1.** What does `Stream.of("x", "y").collect(Collectors.joining("-", "{", "}"))` return?  
**Answer:** `{x-y}`. The delimiter goes between elements; prefix/suffix wrap the outside.

**Question 2.** What does `Stream.<String>empty().collect(Collectors.joining(";", "(", ")"))` return?  
**Answer:** `()`. There is no delimiter because there is no pair of elements.

**Question 3.** What does `Stream.of("", "").collect(Collectors.joining(",", "[", "]"))` return?  
**Answer:** `[,]`. There are two empty-string elements, so one delimiter is still inserted.

**Question 4.** Is `Stream.of(10, 20).collect(Collectors.joining(","))` valid?  
**Answer:** It does not compile, because a Stream of `Integer` does not match a collector expecting `CharSequence`. Use `map(String::valueOf)` before `collect`.

**Question 5.** Does `Collectors.joining(",", "[", "]")` automatically escape commas inside elements?  
**Answer:** No. It is character-sequence joining, not a CSV/JSON encoder.

**Question 6.** Can `prefix` replace `map(s -> "(" + s + ")")` for wrapping each element?  
**Answer:** No. `prefix` appears only **once** at the very start of the entire string.

## 11. Takeaways

- Formula: **`prefix + (elements joined by delimiter) + suffix`**.
- Zero elements: the three-argument overload returns **`prefix + suffix`**; with exactly one element there is no delimiter.
- `joining` is a terminal collector for `CharSequence` data; filter/normalize/convert types before `collect` when needed.
- A `null` element can become the literal `"null"`; a `null` `delimiter/prefix/suffix` argument throws an error. These two cases are different.
- If the Stream has an encounter order, the joined result preserves that order; an unordered input does not yield a guaranteed stable string.
- Use only for simple string formatting; data interchange formats with their own escaping rules require an appropriate writer/serializer.

### Official Java API Documentation (Still Applicable)

- [`Collectors.joining`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html#joining(java.lang.CharSequence,java.lang.CharSequence,java.lang.CharSequence)): signatures, three overloads, and encounter order.
- [`StringJoiner`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/StringJoiner.html): delimiter, prefix, suffix, `add(null)`, and empty result.
- [`String.join`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html#join(java.lang.CharSequence,java.lang.Iterable)): option when input is already an `Iterable`.
- [`Stream.collect`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#collect(java.util.stream.Collector)): terminal operation for collecting results.
