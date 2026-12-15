# Handling Null Elements, Conversion Errors, and Invalid Data in Streams (Java 8)

This lesson belongs to **Stream Transformations**. When transforming data from lists, CSV files, forms, or API responses, an element might be `null`, contain a string that cannot be parsed into the target type, or parse successfully yet violate business rules. You must choose a clear policy: **stop on error**, **skip invalid records**, or **keep both valid results and error reasons**. The techniques below use APIs available since Java 8 and still apply on current JDKs.

## 1. Distinguishing the Three Problem Categories

| Situation | Example | Risk During Stream Transformation | Proper Handling |
| --- | --- | --- | --- |
| The data source itself is `null` | `List<String> items = null` | Calling `items.stream()` throws `NullPointerException` before creating the pipeline | Decide whether a missing source is an error or can be treated as an empty set; check before calling `stream()` |
| An **element** in the source is `null` | `Arrays.asList("A", null, "B")` | `map(String::trim)` or calling a method on the element throws `NullPointerException` | `filter(Objects::nonNull)` **before** any step that dereferences it; or represent `null` as an error result |
| Type conversion fails | `"abc"`, `"2147483648"` when converting to `int` | `Integer.parseInt` throws `NumberFormatException` | Catch the **specific** exception inside the conversion function; decide whether to fail, skip, or return an error result |
| Conversion succeeds but **violates rules** | ID `0` or `1001` when the allowed range is 1–1000 | Data has a valid type but is not permitted | Validate the value range **after** parsing; do not conflate syntax errors with business errors |
| Mapper returns `null` | Lookup by name finds no match | Downstream operators may not accept `null` | Filter `null` after `map` if the policy is to skip, or use a result type that represents absence |

`Stream<T>` does not automatically strip `null`. `filter` only retains elements for which the predicate returns `true`; `map` transforms each element but **does not catch exceptions automatically**. These intermediate operations are *lazy*: processing usually occurs when a terminal operation such as `collect`, `count`, or `findFirst` is called. Therefore, an error inside `map` may only surface at the `collect` line.

**Design rule:** distinguish between `null` (no value), blank strings (a string exists but has no meaningful content), syntax errors, and business rule violations. Collapsing all of them into `0`, `null`, or an empty string usually destroys information needed to fix bad input.

## 2. Guarding Against Null Before Calling Methods on Elements

For data where `null` and blank strings may be skipped, the safe order is **filter null → normalize → filter empty → continue processing**.

File `NullFilterDemo.java` (standalone, compiles with Java 8):

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

public class NullFilterDemo {
    public static void main(String[] args) {
        List<String> raw = Arrays.asList(" Ana ", null, " ", "Binh");

        List<String> clean = raw.stream()
            .filter(Objects::nonNull)
            .map(String::trim)
            .filter(s -> !s.isEmpty())
            .collect(Collectors.toList());

        System.out.println(clean);
    }
}
```

Run with a JDK providing `javac` and `java`:

```bash
javac -encoding UTF-8 NullFilterDemo.java
java NullFilterDemo
```

Result:

```text
[Ana, Binh]
```

- `Objects::nonNull` checks that an element is not `null`; it **does not** turn `null` into a string.
- `String::trim` is only called after the null check. For applications that need to handle all Unicode whitespace characters, define an appropriate normalization policy; `trim()` does not recognize all Unicode whitespace.
- `filter(s -> !s.isEmpty())` is placed **after** normalization, because `" "` before `trim()` is not yet an empty string.
- `Collectors.toList()` gathers the values into a list; do not rely on a specific list implementation or mutability that the collector documentation does not guarantee.

**Wrong order:** `raw.stream().map(String::trim).filter(Objects::nonNull)` can still throw `NullPointerException` at `map`. If the **mapper's return value itself** may be null, then `.map(...).filter(Objects::nonNull)` can be used, provided the mapper handles null input safely on its own.

If the **list itself** might be null, check the source first:

```java
// Use this only when the business contract treats a null source as an empty list.
java.util.stream.Stream<String> source =
    raw == null ? java.util.stream.Stream.empty() : raw.stream();
```

Do not silently treat a source that is supposed to be mandatory as empty: in that case, fail at the input boundary.

## 3. Where Do Conversion Errors Occur in the Pipeline?

Short example:

```java
// Unsafe when external data has not been validated.
List<Integer> numbers = Arrays.asList("12", "oops").stream()
    .map(Integer::parseInt)
    .collect(Collectors.toList());
```

This is an illustrative snippet requiring `java.util.*` and `java.util.stream.*` imports. When the terminal `collect` reaches `"oops"`, `Integer.parseInt` throws `NumberFormatException` and the terminal call does not complete normally. Adding `filter(Objects::nonNull)` **does not** handle strings like `"oops"` or numbers exceeding the `int` range.

`Integer.parseInt` interprets a decimal integer with an optional sign. It does not strip whitespace automatically: `" 12 "` must be normalized before parsing. Besides non-numeric text, numbers outside the `int` range also cause `NumberFormatException`. After parsing, a value like `-1` may be type-valid yet invalid under a rule such as "ID from 1 to 1000."

There are three handling policies, which should not be mixed accidentally:

| Policy | Behavior | Appropriate When |
| --- | --- | --- |
| **Fail fast** | An exception or failure result terminates the operation; the caller is responsible for responding | Data must be strictly accurate; one bad record makes the whole batch unusable |
| **Skip invalid** | Turns invalid input into **0 output elements** | Invalid data may be skipped under an explicit requirement; tracking failure reasons is not required |
| **Collect results** | Turns each input into either a valid result or an error with a reason | Imports, reconciliation, data quality reports, user-facing error feedback |

## 4. Skipping Invalid Elements Using `flatMap`

If requirements allow discarding invalid data, put the conversion logic into a function that returns `Stream.of(value)` on success and `Stream.empty()` on failure. Then `flatMap` combines the sub-streams into a single stream of valid values. No `null` or sentinel `0` needs to flow downstream.

File `KeepOnlyValidDemo.java` (standalone, Java 8):

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class KeepOnlyValidDemo {
    private static Stream<Integer> parseIdOrEmpty(String raw) {
        if (raw == null) return Stream.empty();

        String cleaned = raw.trim();
        if (cleaned.isEmpty()) return Stream.empty();

        try {
            int n = Integer.parseInt(cleaned);
            return n >= 1 && n <= 1000
                ? Stream.of(n)
                : Stream.empty();
        } catch (NumberFormatException e) {
            return Stream.empty();
        }
    }

    public static void main(String[] args) {
        List<String> inputs = Arrays.asList("12", null, "abc", "0", "7");

        List<Integer> ids = inputs.stream()
            .flatMap(KeepOnlyValidDemo::parseIdOrEmpty)
            .collect(Collectors.toList());

        System.out.println(ids);
    }
}
```

```bash
javac -encoding UTF-8 KeepOnlyValidDemo.java
java KeepOnlyValidDemo
```

```text
[12, 7]
```

One input produces **one** element on success and **zero** elements on failure. `flatMap` fits because the output cardinality per element can be 0 or 1. This is a deliberate choice: the count of dropped records and the reasons for dropping them **are no longer in the result list**. If that information is needed, use the approach in Section 5.

You can represent "possibly having one result" with `Optional<Integer>` in Java 8. However, `Optional.ofNullable(input).map(Integer::parseInt)` **still throws** `NumberFormatException` if the string cannot be parsed; `Optional` represents presence or absence, not automatic exception handling. Java 8 also did not yet have `Optional.stream()`, so the example uses `Stream.of/empty` to stay within the module's API level.

## 5. Keeping Every Error Instead of Silently Dropping Records

When ingesting real data, dropping bad rows can lead to silent data loss. A clearer design is **one input → one result object**, carrying either a valid value or an error reason. The transformation does not write into a shared error list, keeping the pipeline simple, easy to test, and free of side effects inside `map`.

File `ParseAuditDemo.java` (standalone, Java 8):

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

public class ParseAuditDemo {
    static class ParseResult {
        final String raw;
        final Integer value;
        final String error;

        private ParseResult(String raw, Integer value, String error) {
            this.raw = raw;
            this.value = value;
            this.error = error;
        }

        static ParseResult ok(String raw, int value) {
            return new ParseResult(raw, value, null);
        }

        static ParseResult rejected(String raw, String error) {
            return new ParseResult(raw, null, error);
        }

        boolean isValid() {
            return error == null;
        }
    }

    static ParseResult parseId(String raw) {
        if (raw == null) {
            return ParseResult.rejected(raw, "missing value");
        }

        String normalized = raw.trim();
        if (normalized.isEmpty()) {
            return ParseResult.rejected(raw, "blank value");
        }

        try {
            int n = Integer.parseInt(normalized);
            if (n < 1 || n > 1000) {
                return ParseResult.rejected(raw, "out of range 1..1000");
            }
            return ParseResult.ok(raw, n);
        } catch (NumberFormatException e) {
            return ParseResult.rejected(raw, "invalid integer");
        }
    }

    public static void main(String[] args) {
        List<String> inputs =
            Arrays.asList(" 12 ", null, "abc", "0", "1001", "7", "");

        // Each input row produces a result, even on error.
        List<ParseResult> checked = inputs.stream()
            .map(ParseAuditDemo::parseId)
            .collect(Collectors.toList());

        // Keep only confirmed valid data.
        List<Integer> accepted = checked.stream()
            .filter(ParseResult::isValid)
            .map(r -> r.value)
            .collect(Collectors.toList());

        System.out.println("Accepted: " + accepted);

        // Demo error printing; forEachOrdered preserves source encounter order.
        checked.stream()
            .filter(r -> !r.isValid())
            .forEachOrdered(r ->
                System.out.println("Rejected [" + r.raw + "]: " + r.error));
    }
}
```

```bash
javac -encoding UTF-8 ParseAuditDemo.java
java ParseAuditDemo
```

```text
Accepted: [12, 7]
Rejected [null]: missing value
Rejected [abc]: invalid integer
Rejected [0]: out of range 1..1000
Rejected [1001]: out of range 1..1000
Rejected []: blank value
```

Explanation:

1. `parseId` checks for null, normalizes the string, catches **specifically** `NumberFormatException`, and then verifies the 1–1000 range.
2. `map(ParseAuditDemo::parseId)` does not drop any elements. Whether valid or not, each input becomes a `ParseResult`.
3. The `checked` list is a "snapshot" of results to read back for multiple purposes; a `Stream` that has run a terminal operation cannot be reused, but new streams can be created from `checked`.
4. `filter(ParseResult::isValid)` ensures `r.value` has a value under the invariant established by `ParseResult`. For complex applications, encapsulate valid and error results in separate types to prevent inconsistent states.
5. `forEachOrdered` in the printing step preserves order for a source with encounter order. Printing is an illustrative terminal side effect; business workflows should prefer returning result/error lists for the calling layer to handle.

When you need to know **which source row failed**, preserve the index before transforming—for example using `IntStream.range(0, inputs.size()).mapToObj(i -> ...)` to carry `i` along with the result. Do not store only error text, because multiple rows may share the same value. When logging, avoid putting raw personal data or secrets into messages; describe errors with codes, positions, and enough information to fix them.

## 6. Normalization and Validation Contracts Must Be Defined

"Being convertible to `int`" is not the same as "being valid for the application." For the 1–1000 ID example, the following matrix shows expectations:

| Input | After `trim()` | Result |
| --- | --- | --- |
| `null` | Not normalized | Missing value |
| `""` or `" "` | `""` | Empty string |
| `" 12 "` | `"12"` | Accepted ID 12 |
| `"abc"` or `"10.5"` | Not an integer | Syntax error |
| `"2147483648"` | Exceeds `Integer.MAX_VALUE` | Type conversion error |
| `"0"` or `"-1"` | Parsed successfully | Out of range 1–1000 |
| `"1001"` | Parsed successfully | Out of range 1–1000 |
| `"7"` or `"1000"` | Parsed successfully | Valid |
| `"+7"` or `"0007"` | Parsed successfully | Valid **if** the contract allows plus signs / leading zeros |

If requirements only allow **ASCII digits, no sign, no leading zeros**, additional syntax checking must be done *before* parsing, such as with a regex matching the contract. `Integer.parseInt` does not enforce those business rules automatically. A regex also **does not** replace `int` overflow handling: a very long all-digit string can still cause `NumberFormatException`.

For decimals, dates, or currency, use parsers and data types appropriate for that domain; do not turn errors into `0`, `Double.NaN`, or a default date if those values could be misinterpreted as valid data. Rules for case normalization, whitespace, locale, separators, and timezones must be explicitly defined.

## 7. Common Traps When Combining Stream Operators

| Problematic Pattern | Why It Is Wrong | Fix |
| --- | --- | --- |
| `map(String::trim).filter(Objects::nonNull)` | Dereferences null **before** filtering | Filter null before `map` |
| `filter(Objects::nonNull).map(Integer::parseInt)` on raw data | Only removes null, not invalid characters or numeric overflow | Use a parse function with an explicit error policy |
| `Optional.ofNullable(s).map(Integer::parseInt)` | `Optional.map` does not handle parse exceptions | Parse inside a helper that catches specific exceptions and returns a meaningful result |
| `map(parseOrNull).mapToInt(Integer::intValue)` | Unboxing null throws an error | Use valid results, filter before `mapToInt`, or map safely to `IntStream` |
| `orElse(0)` for all error cases | Mixes "missing/invalid" with a real 0 | Use `Optional`, a classified result, or an explicit error |
| `catch (Exception e) { return null; }` | Masks programming/infrastructure bugs as data errors | Catch specific exceptions; let unexpected errors surface |
| `peek(list::add)` to record shared errors | Unpredictable side effects, especially with parallel/short-circuiting | `map` to a result object and then `collect` |
| Assuming `null` is safe in every terminal/collector | Some APIs reject null; `findFirst`/`findAny` can throw NPE if the chosen element is null | Normalize/filter or use a result type before the terminal |
| Using `parallelStream()` to process/log errors in order | Execution order and side effects can vary; errors in parallel branches are harder to trace | Prefer pure transformation functions and indexed results; parallelize only when proven safe |

Do not infer from `collect(Collectors.toList())` being able to hold `null` in some cases that all collectors accept `null`. For example, building a map with `Collectors.toMap` also has constraints on duplicate keys; null handling in collector outputs must be checked against the specific API. Prefer keeping pipelines working on values with clear contracts.

**Note on laziness/short-circuiting:** a pipeline ending with `findFirst`, `anyMatch`, or `limit` may not traverse every element, so it cannot be used to validate **all** input errors. To aggregate errors across an entire batch, traverse the full source with an appropriate terminal and store the results. An exception thrown mid-traversal does not automatically turn into "an error row" allowing the Stream to continue.

## 8. Choosing a Strategy in an Application

- **Internal data already guaranteed clean:** a regular `map` may suffice, but data invariants must be clear and tested.
- **External data, skipping allowed:** a helper returning `Stream.empty()/Stream.of(value)` or an `Optional` followed by `flatMap`; measure dropped row counts if required by business logic.
- **Batch imports or user feedback required:** turn each row into a valid/error result keeping position and reason; handle the result list at the orchestration layer.
- **One bad row must abort the whole batch:** parse/validate and let contextual errors propagate to the transaction management layer; do not silently replace errors with default data.

Establish clear boundaries of responsibility: the *parser* interprets syntax, the *validator* checks domain rules, the *pipeline* handles filtering/transformation/collection, and the application layer decides whether to return errors, continue, or roll back. This keeps functions inside `map` easy to test and reuse.

## 9. Self-Check

**Question 1.** Why does `filter(Objects::nonNull)` not solve the input `"oops"` when using `Integer.parseInt`?  
**Answer:** `"oops"` is not null, yet it cannot be parsed into an `int`.

**Question 2.** Why should `"0"` be distinguished from `"abc"` in the ID 1–1000 example?  
**Answer:** `"0"` parses successfully but violates the range rule; `"abc"` has a syntax error.

**Question 3.** When should `flatMap` return `Stream.empty()`?  
**Answer:** When the contract allows turning an invalid input into **no** output element, and error details do not need to be retained in that result.

**Question 4.** How can you retain enough information to report every invalid import row?  
**Answer:** `map` each row into a result holding a value or error, preserve the row index, and `collect` all results; only afterward separate successes from failures.

**Question 5.** Why is `map(...).findFirst()` unsuitable for "validating all data"?  
**Answer:** `findFirst` is a short-circuiting terminal operation that can stop as soon as it finds the first element.

## Official References

- [Java SE 8 — Stream API](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Stream.html): `filter`, `map`, `flatMap`, `findFirst`, `forEachOrdered`.
- [Java SE 8 — package java.util.stream](https://docs.oracle.com/javase/8/docs/api/java/util/stream/package-summary.html): pipeline, lazy evaluation, terminal operations, and side-effect rules.
- [Java SE 8 — Integer](https://docs.oracle.com/javase/8/docs/api/java/lang/Integer.html): `parseInt` and `NumberFormatException`.
- [Java SE 8 — Optional](https://docs.oracle.com/javase/8/docs/api/java/util/Optional.html): representing possibly absent values; not a substitute for exception handling.

**Key takeaway:** guard against null **before dereferencing**, separate **type conversion** from **validation**, and choose deliberately between **failing**, **skipping**, or **returning results with errors**.
