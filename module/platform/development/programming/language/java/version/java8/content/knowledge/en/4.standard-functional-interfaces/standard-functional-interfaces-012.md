# Designing Typed Processing Pipelines and Clear Boundary Conditions in Java

## 1. Why design a *typed processing pipeline*?

In a Java application, a seemingly simple requirement such as "take user input, clean it, validate it, compute, and return a result" typically consists of multiple steps. Cramming everything into one method with nested conditionals easily leads to bugs with data types, `null`, empty values, boundary values, and exceptions.

A **typed processing pipeline** breaks the requirement into stages with clear contracts:

~~~text
Raw input
   |
   v
Normalize           String? -> Optional<String>
   |
   v
Parse type          String  -> Optional<Integer>
   |
   v
Range check         Integer -> Optional<Integer>
   |
   v
Transform           Integer -> Integer
   |
   v
Result              Optional<Integer>
~~~

The notation `String?` here means **nullable input** to make the diagram easier to read, **not Java nullable type syntax**. `Optional<T>` represents that a value may be absent, though it does not by itself explain *why* it is absent.

This lesson belongs to Java's **standard functional interfaces** group: leveraging `Function<T,R>`, `Predicate<T>`, `UnaryOperator<T>`, `Supplier<T>`, `Consumer<T>`, alongside `Optional`, `Stream`, and `IntStream` where appropriate. All of these ideas and APIs continue to be valuable on modern JDKs.

The design goal is not to use as many lambdas as possible. The goals are:

1. Each step has clear **input/output types** and responsibilities.
2. Distinguish **condition filtering**, **transformation**, **absence handling**, and **side effects**.
3. Define **boundary conditions** up front, such as `null`, blank, invalid format, overflow, and exact thresholds.
4. Avoid accidentally losing error information or relying on incidental execution order.
5. Make both individual steps and the entire process easy to test.

## 2. Choosing the right functional interface for each stage

| Behavior | Functional interface | SAM method | Characteristics |
| --- | --- | --- | --- |
| Transform a value | `Function<T,R>` | `R apply(T value)` | Input T, output R |
| Check a condition | `Predicate<T>` | `boolean test(T value)` | Returns true/false |
| Transform within the same type | `UnaryOperator<T>` | `T apply(T value)` | Special case of Function |
| Receive a value and perform an action | `Consumer<T>` | `void accept(T value)` | Returns no data |
| Create/supply data when invoked | `Supplier<T>` | `T get()` | Takes no parameters |
| Transform a primitive number | `IntUnaryOperator` | `int applyAsInt(int)` | Avoids Integer boxing |
| Check a primitive number | `IntPredicate` | `boolean test(int)` | Avoids Integer boxing |
| Combine two inputs | `BiFunction<T,U,R>` | `R apply(T,U)` | Two parameters, one result |
| Two-input condition | `BiPredicate<T,U>` | `boolean test(T,U)` | Two parameters, boolean result |

Simple examples (snippets in this section are **illustrative snippets**, placed inside a method with appropriate imports):

~~~java
Function<String, String> normalize = String::trim;
Function<String, Integer> length = String::length;
Predicate<String> nonEmpty = s -> !s.isEmpty();
UnaryOperator<String> uppercase = String::toUpperCase;
Consumer<String> print = System.out::println;
Supplier<String> defaultName = () -> "Anonymous";
~~~

`normalize` converts `String` to `String`, `length` converts `String` to `Integer` (incurring boxing from `int`), and `nonEmpty` only decides true/false. `Consumer` does not replace `Function` in a step that must return a value; `Supplier` takes no input.

**Strong type contracts** enable the compiler to catch incompatible stage connections, such as connecting a function returning `Integer` to one requiring `LocalDate`.

## 3. Chaining `Function` with matching types via `andThen` and `compose`

Given two functions:

~~~text
f : A -> B
g : B -> C
~~~

`f.andThen(g)` produces a function `A -> C`, running `f` first and then `g`. `g.compose(f)` also produces `A -> C`, running `f` first and then `g`:

~~~java
Function<String, String> trim = String::trim;
Function<String, Integer> length = String::length;

Function<String, Integer> first = trim.andThen(length);
Function<String, Integer> second = length.compose(trim);
~~~

Both chains type-check and both compute **string length after trimming**. Note the written order in `compose`: `length.compose(trim)` means **trim first**, not length first.

An **intentionally non-compiling** case:

~~~java
Function<String, Integer> length = String::length;
Function<java.time.LocalDate, String> yearText =
        date -> date.getYear() + "";

Function<String, String> invalid = length.andThen(yearText);
// Error: length returns Integer, but yearText requires LocalDate.
~~~

This snippet illustrates a compile error. Never try to "fix" it with an unsafe cast. Revisit the contract or add a meaningful conversion step.

### Does `andThen` transform data immediately?

No. Creating `Function<String,Integer> composed = trim.andThen(length);` only **builds the behavior**. Transformation occurs when calling `composed.apply(input)`. That is the distinction between building a pipeline and executing it.

### Adding a condition at the end of the chain

`Function<T,R>` could be followed by `Function<R,Boolean>`, yet an actual condition should have type `Predicate<R>` when used with filtering APIs:

~~~java
Function<String, Integer> trimmedLength = trim.andThen(length);
Predicate<Integer> atLeastFour = n -> n >= 4;

boolean accepted = atLeastFour.test(trimmedLength.apply(" Java "));
~~~

Separating transformation and condition allows reusing each part, testing types independently, and using `Predicate` with `Stream.filter`.

## 4. Complete runnable example 1: from standard functions to a typed pipeline

Create the file **TypedPipelineDemo.java**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.UnaryOperator;
import java.util.stream.Collectors;

public class TypedPipelineDemo {
    public static void main(String[] args) {
        UnaryOperator<String> trim = String::trim;
        Function<String, Integer> length = String::length;
        Predicate<Integer> atLeastFour = value -> value >= 4;

        Function<String, Integer> trimmedLength =
                trim.andThen(length);
        Function<String, Integer> lengthByCompose =
                length.compose(trim);

        System.out.println(trimmedLength.apply("  Java  "));
        System.out.println(lengthByCompose.apply("  ab  "));
        System.out.println(
                atLeastFour.test(trimmedLength.apply("  ab  "))
        );

        Predicate<String> usable =
                text -> text != null && !text.trim().isEmpty();

        List<String> raw = Arrays.asList(
                " Java ", null, "  ", " go ", " Lambda ");
        List<String> accepted = raw.stream()
                .filter(usable)
                .map(trim)
                .filter(text -> text.length() >= 4)
                .collect(Collectors.toList());

        System.out.println(accepted);
        System.out.println(raw.size());
    }
}
~~~

Compile/run with JDK 17+ (the program uses APIs available since Java 8):

~~~bash
javac TypedPipelineDemo.java
java TypedPipelineDemo
~~~

**Exact stdout:**

~~~text
4
2
false
[Java, Lambda]
5
~~~

Explanation:

1. `trim.andThen(length)` takes `String` and returns `Integer`: `"  Java  "` is trimmed to `"Java"`, whose length is 4.
2. `length.compose(trim)` also trims first, so `"  ab  "` has length 2.
3. `atLeastFour` checks `2 >= 4`, returning `false`.
4. `filter(usable)` excludes `null` and strings empty after trimming **before** running `map(trim)`. Thus `trim` never receives null.
5. `map(trim)` keeps the element type as `String` while normalizing content; `filter(text -> text.length() >= 4)` keeps strings of sufficient length.
6. `raw` still has 5 elements, because the pipeline creates a new result list instead of mutating the source list.

Naming stages helps readers verify contracts: at `map(trim)`, data has already been filtered for null; at the `length()` check, data has already been normalized.

## 5. Boundaries of each API: `filter`, `map`, `flatMap`, and terminal operations

In Stream:

- `filter(Predicate<? super T>)`: tests a condition and keeps/drops elements; **does not change element type**.
- `map(Function<? super T,? extends R>)`: transforms one element T into one value R; **can change type**.
- `flatMap(...)`: each element can produce a stream of results; flattens sub-streams into one result stream.
- `collect`, `toList`, `count`, `findFirst`, `forEach`, etc. are terminal operations; depending on the goal, they collect or consume results.

Example type diagram:

~~~text
Stream<String>
  .filter(Predicate<String>)
         -> Stream<String>
  .map(Function<String,Integer>)
         -> Stream<Integer>
  .filter(Predicate<Integer>)
         -> Stream<Integer>
  .mapToInt(Integer::intValue)
         -> IntStream
  .sum() -> int
~~~

Reading the chain left to right, ask: **is the output of this step the exact input accepted by the next step?**

### `map` or `flatMap` with potentially absent results?

If a `parse(String)` method returns `Optional<Integer>`:

~~~java
Stream<String> source = java.util.stream.Stream.of("1", "2");
Stream<Optional<Integer>> nested = source.map(MyClass::parse);
~~~

This is an **illustrative snippet** (requires defining `MyClass.parse`). `map` here produces `Stream<Optional<Integer>>`, without removing `Optional.empty()`.

With JDK 9+, you can write:

~~~java
Stream<Integer> values = nested.flatMap(Optional::stream);
~~~

`Optional::stream` turns `Optional.of(v)` into a 1-element stream and `Optional.empty()` into an empty stream. If you must support strictly JDK 8, you can use `flatMap` returning `Stream.of(v)` or `Stream.empty()` based on `isPresent`; `Optional.stream()` does not exist in JDK 8. In new projects on JDK 17+, `Optional::stream` is supported and expresses intent very clearly.

### Stream pipelines are lazy

`filter`, `map`, and `flatMap` are **intermediate operations**. They typically execute when a terminal operation runs. Some terminal operations can stop early (`findFirst`, `anyMatch`); parallel Streams can also alter callback execution order.

Therefore, never build business logic relying on how many times `Predicate.test` or `Function.apply` is called, or on side effects in `peek`. Express the goal through pure transformations and a clear final result.

## 6. Boundary conditions are part of the contract, not an afterthought fix

Before writing a pipeline, define explicit policies for these input categories:

| Scenario | Required question | Example contract |
| --- | --- | --- |
| `null` | Is missing data allowed? | Reject with error `MISSING` or return absent result |
| Empty string `""` | Treated as a real value or missing? | Reject with error `BLANK` |
| Whitespace only | Trim/strip before checking or keep as-is? | `"   "` becomes empty after normalization |
| Invalid format | Are `+`, `-`, commas, dots allowed? | Accept only decimal integers understood by `Integer.parseInt` |
| Below lower bound | Is the bound inclusive? | `value >= 0` |
| Above upper bound | Is the upper bound `<` or `<=`? | `value <= 100` |
| Number out of type range | What should happen on overflow? | `Integer.parseInt` reports `NumberFormatException` |
| Empty list | Return empty list, default value, or error? | Return empty list, do not call mapper |
| Duplicates | Preserve order and duplicates or deduplicate? | Preserve unless `distinct()` is required |
| Concurrent data mutation | Snapshot, immutability, or synchronization? | Use a snapshot if consistent results are needed |

**Important:** using `value > 0` vs. `value >= 0` is not a minor stylistic difference. It is a business difference that must be settled before coding. For the inclusive range `0..100`, both `0` and `100` must be valid; `-1` and `101` must be invalid.

### `trim()` vs. `strip()`

`String.trim()` has existed in Java for a long time and still works, yet it detects whitespace based on character codes less than or equal to U+0020. `String.strip()` was added in Java 11 and uses `Character.isWhitespace`. The two methods are not completely identical for Unicode characters; if you need to accept "whitespace" per a specific language/business rule, define and test it explicitly.

The next example targets **JDK 17+**, using `strip()` to reflect modern string normalization intent. Do not assume `strip()` treats every space-like Unicode character the way a user expects.

## 7. Complete runnable example 2: pipeline with Optional and boundary checks

Suppose an application receives a string and must:

1. Reject `null`, empty strings, or whitespace-only strings.
2. Convert to a **decimal integer**.
3. Keep only numbers in the range **0 to 100, inclusive**.
4. Double valid results.
5. Return an absent result when any step is invalid.

`Optional` fits when the caller only needs to know "is there a value or not"; when you need to distinguish rejection reasons, we will use a result type with explicit errors in the next section.

Create the file **BoundaryPipelineDemo.java**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

public class BoundaryPipelineDemo {
    static Optional<String> normalize(String raw) {
        return Optional.ofNullable(raw)
                .map(String::strip)
                .filter(text -> !text.isEmpty());
    }

    static Optional<Integer> parseInt(String text) {
        try {
            return Optional.of(Integer.parseInt(text));
        } catch (NumberFormatException invalidInteger) {
            return Optional.empty();
        }
    }

    static Optional<Integer> inRange(Integer value) {
        return value >= 0 && value <= 100
                ? Optional.of(value)
                : Optional.empty();
    }

    static Optional<Integer> process(String raw) {
        return normalize(raw)
                .flatMap(BoundaryPipelineDemo::parseInt)
                .flatMap(BoundaryPipelineDemo::inRange)
                .map(value -> value * 2);
    }

    public static void main(String[] args) {
        List<String> raw = Arrays.asList(
                " 42 ", "", " 9 ", "oops", null,
                "120", " 0 ", "-5", "100", "2147483648"
        );

        List<Integer> accepted = raw.stream()
                .map(BoundaryPipelineDemo::process)
                .flatMap(Optional::stream)
                .collect(Collectors.toList());

        System.out.println(accepted);
        System.out.println(process(null).isPresent());
        System.out.println(process("  ").isPresent());
        System.out.println(process("101").isPresent());
        System.out.println(process("100").orElse(-1));
        System.out.println(process(" +0 ").orElse(-1));
        System.out.println(process("001").orElse(-1));
        System.out.println(process("1.5").isPresent());
    }
}
~~~

Compile/run with **JDK 17+** (`String.strip` requires Java 11+, `Optional.stream` requires Java 9+):

~~~bash
javac BoundaryPipelineDemo.java
java BoundaryPipelineDemo
~~~

**Exact stdout:**

~~~text
[84, 18, 0, 200]
false
false
false
200
0
2
false
~~~

Step-by-step explanation:

- `normalize(null)` returns `Optional.empty()`; `normalize("  ")` is also empty after `strip` and `filter`. Subsequent stages **do not run** on absent values.
- `parseInt("oops")` returns an empty Optional by catching `NumberFormatException`. `"2147483648"` exceeds the `int` range and also raises `NumberFormatException`.
- `inRange` accepts `0` and `100` (**inclusive** bounds) and excludes `-5` and `120`.
- Finally, `42 -> 84`, `9 -> 18`, `0 -> 0`, `100 -> 200`. `flatMap(Optional::stream)` extracts only present results and preserves encounter order of the sequential Stream.
- `Integer.parseInt("+0")` returns 0; `parseInt("001")` returns 1; after doubling, the results are 0 and 2 respectively.
- `Integer.parseInt("1.5")` does not accept decimal strings with a dot; the result is an empty Optional per the chosen contract.

**Why use `flatMap` instead of repeated `map` on Optional?** `normalize` returns `Optional<String>`, while `parseInt` returns `Optional<Integer>`. Writing `normalize(raw).map(BoundaryPipelineDemo::parseInt)` would yield `Optional<Optional<Integer>>`. `flatMap` avoids nested Optionals and propagates the "absent" state cleanly through the chain.

### Boundaries to remember when using Optional

- `Optional.ofNullable(null)` -> empty; `Optional.of(null)` -> `NullPointerException`.
- `map` applies a transformation function; if the mapper returns `null`, the resulting Optional is empty.
- `flatMap` requires the mapper to return a **non-null Optional**; returning `null` itself causes an error.
- `filter` keeps the value when the predicate is true, returning empty when false; on an empty Optional, the predicate does not run.
- `get()` on an empty Optional throws `NoSuchElementException`. Prefer `orElse`, `orElseGet`, `orElseThrow`, or handle per contract.
- `orElse(defaultValue)` evaluates the argument before calling; `orElseGet(supplier)` calls the supplier only when empty. For costly or side-effecting fallbacks, choose the right method.
- Optional only models **presence/absence of a value**, not multiple error categories. Do not "clean up" every exception into `Optional.empty()` when callers need to know the cause.

## 8. When Optional is not enough: returning a result with an explicit error type

In business APIs, collapsing `null`, empty strings, bad formats, and out-of-range values into a single "no value" state can lose vital information. To make **boundary conditions** explicit, we can return a result carrying an error code.

On JDK 17, `record` fits nicely to represent concise, shallowly immutable result data. The following example uses `record` as an internal data type, requiring no external libraries.

Create the file **ExplicitOutcomeDemo.java**:

~~~java
import java.util.Arrays;
import java.util.List;

public class ExplicitOutcomeDemo {
    record Outcome(Integer doubled, String errorCode) {
        boolean isSuccess() {
            return errorCode == null;
        }
    }

    static Outcome evaluate(String raw) {
        if (raw == null) {
            return new Outcome(null, "MISSING");
        }

        String text = raw.strip();
        if (text.isEmpty()) {
            return new Outcome(null, "BLANK");
        }

        final int parsed;
        try {
            parsed = Integer.parseInt(text);
        } catch (NumberFormatException ex) {
            return new Outcome(null, "INVALID_INTEGER");
        }

        if (parsed < 0 || parsed > 100) {
            return new Outcome(null, "OUT_OF_RANGE");
        }
        return new Outcome(parsed * 2, null);
    }

    public static void main(String[] args) {
        List<String> inputs =
                Arrays.asList(null, " ", "oops", "-1", "100", "25");

        for (String input : inputs) {
            Outcome result = evaluate(input);
            if (result.isSuccess()) {
                System.out.println("OK:" + result.doubled());
            } else {
                System.out.println("ERROR:" + result.errorCode());
            }
        }
    }
}
~~~

Compile/run with JDK 17+ (`record` was standardized in Java 16, `strip` in Java 11):

~~~bash
javac ExplicitOutcomeDemo.java
java ExplicitOutcomeDemo
~~~

Stdout:

~~~text
ERROR:MISSING
ERROR:BLANK
ERROR:INVALID_INTEGER
ERROR:OUT_OF_RANGE
OK:200
OK:50
~~~

This example explicitly models each **boundary case**. Callers do not have to guess what an empty Optional meant. This is an improvement in API contracts when displaying error messages, recording metrics, or distinguishing invalid data from valid absence.

In a larger system, avoid models that always use `null` to mark one of two fields in `Outcome`: you can use a discriminated result type with separate success/failure variants (such as a sealed interface and records on JDK 17+) to prevent invalid states where both `doubled` and `errorCode` are populated. In this short example, the `evaluate` factory ensures only the two valid shapes are constructed.

**Do not catch every `RuntimeException` and return `"INVALID_INPUT"`.** Catch only the specific exceptions corresponding to data errors you intentionally classify; unexpected programming bugs like `NullPointerException` should surface and be handled differently from invalid numeric input.

## 9. Which composition style to choose when errors matter?

There are two common ways to express a pipeline:

**A. *Absence*-oriented pipeline:**

~~~text
String -> Optional<String>
       -> Optional<Integer>
       -> Optional<Integer>
       -> Optional<Integer>
~~~

Suitable for filtering, searching, optional checks, or when the caller only needs the final valid value.

**B. *Error-carrying result* pipeline:**

~~~text
String -> Result<Integer, ErrorCode>
~~~

Suitable when you must distinguish `MISSING`, `INVALID_INTEGER`, `OUT_OF_RANGE`, or business conflicts, and take corrective action. Java does not include a built-in `Result<T,E>` type in `java.util.function`; you can design a suitable custom type using records/sealed types or an approved library in your project.

A practical rule: **never let the desire to write pretty `map` chains dictate the shape of your error data**. Decide the error contract first, then choose the corresponding stage-composition pattern.

## 10. Generics and reusability of processing steps

When writing a list transformation utility:

~~~java
static <T, R> List<R> transform(
        List<T> input, Function<? super T, ? extends R> mapper) {
    return input.stream()
            .map(mapper)
            .collect(java.util.stream.Collectors.toList());
}
~~~

This is an **illustrative snippet placed inside a class**. Generic parameter `T` is the input element type, and `R` is the output type. Wildcards `? super T` allow the mapper to accept T or a supertype; `? extends R` allows returning R or a subtype. This signature makes the API usable across many types without manual casting.

However, a generic API does not automatically make every transformation safe. Inputs must meet the contract, the mapper must not assume non-null data if the list can contain null, and error reporting must be defined. If the mapper can return null, decide whether to **keep null**, **filter null**, or **report an error** rather than letting surprising values leak into the next stage.

### Avoid overly broad types

Types such as `Function<Object,Object>`, `List<Object>`, or arbitrary `(T)` casts deprive the compiler of the ability to check stages. Keep concrete types like `Function<String,Integer>`, `Predicate<Integer>`, and `List<Integer>` as long as possible. Type inference for lambdas and method references relies on the *target type*; clear type declarations produce far more helpful compiler error messages.

When handling large numeric datasets, consider `IntStream`, `IntPredicate`, and `IntUnaryOperator` to reduce boxing/unboxing. Still, prioritize a correct contract first and optimize based on measurement.

## 11. Design principles for maintainable pipelines

### 11.1. One stage, one responsibility

Separate `normalize`, `parse`, `inRange`, and `transform`. That allows writing focused unit tests: testing Unicode normalization, integer parsing, both boundary endpoints, and overflow. One giant lambda that mutates data, queries a database, and catches errors is very hard to test.

### 11.2. Prefer pure transformations, limit side effects

A `Function` is not required to be pure by the language, yet in a pipeline it should avoid mutating external state. `Stream.filter`, `map`, and terminal operations may combine lazily and short-circuit; side-effecting callbacks can run an unexpected number of times. With parallel Streams, mutable data also risks data races.

Use `Consumer` at **intentional action boundaries**, such as writing results after computation, instead of disguising it as a data-returning stage. `peek` is best reserved for controlled diagnostics, not mandatory business rules.

### 11.3. Do not overuse `Optional`

`Optional` is great for **possibly absent** method return values. Do not blindly turn every field or entity into an `Optional`, or use Optional to replace all exceptions, validation errors, or empty collections. If a method returns a list of results, an **empty list** is usually a clearer contract than `Optional<List<T>>`, unless business logic truly distinguishes "no list" from "empty list".

### 11.4. Keep mutable/immutable boundaries clear

`collect(Collectors.toList())` makes no specification guarantee about the concrete List class or mutability. `Stream.toList()` (Java 16+) returns an unmodifiable list. If you need an `ArrayList` supporting add/remove, use:

~~~java
List<String> editable = source.stream()
        .map(String::trim)
        .collect(java.util.stream.Collectors.toCollection(
                java.util.ArrayList::new
        ));
~~~

This is an illustrative snippet requiring `source` declared. Distinguishing a modifiable result from an immutable one is an **API boundary condition**, not merely an implementation detail.

### 11.5. Handle errors where enough context exists

`Function.apply`, `Predicate.test`, `Consumer.accept`, and `Supplier.get` do not declare checked exceptions. If a step must perform I/O and might throw `IOException`, handle it, translate it into an error result type, or design a functional interface with an appropriate `throws` clause. Never silently swallow exceptions and let the pipeline return an incomplete result set with no clue why.

### 11.6. Do not turn null into an implicit contract

Java does not automatically check null for `Function<T,R>`: a mapper can receive null and throw NPE. If null is allowed data, each stage must define how it handles it; if null is forbidden, check at the **system boundary** with `Objects.requireNonNull` or an input validation step. Clear boundaries are far better than sprinkling `filter(Objects::nonNull)` arbitrarily just to silence errors.

## 12. Test matrix for boundary conditions

For `BoundaryPipelineDemo.process` with range `0..100` and doubling transformation, a minimal test suite should include:

| Input | Category | Expected output |
| --- | --- | --- |
| `null` | Absent | Empty |
| `""` | Empty | Empty |
| `"  "` | Whitespace only | Empty |
| `"abc"` | Invalid format | Empty |
| `"1.5"` | Non-integer | Empty |
| `"-1"` | Just below lower bound | Empty |
| `"0"` | Exact lower bound | `0` |
| `"1"` | In range | `2` |
| `"99"` | In range | `198` |
| `"100"` | Exact upper bound | `200` |
| `"101"` | Just above upper bound | Empty |
| `"2147483648"` | `int` overflow | Empty |
| `" +0 "` | `+` sign with whitespace | `0` |
| `"001"` | Leading zeros | `2` |

Additional cases to test: inputs with Unicode whitespace accepted/rejected by `strip`, empty input collections, mixed `null` and valid numbers, duplicate elements, order stability of sequential Streams, and external service errors if the pipeline integrates I/O.

### Two complementary testing strategies

1. **Per-function tests:** `normalize(null)`, `parseInt("oops")`, `inRange(0)`, `inRange(100)`, `inRange(101)`. Failures are isolated to a narrow step.
2. **End-to-end tests:** feed a mixed input list through `process`, compare the ordered result list, and verify the original input data is untouched.

For general rules, property-based testing can check invariants such as "every present result is an even integer in `0..200`", though concrete boundary tests remain essential.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting `map(String::trim)` before checking null | Potential NPE | Check null first, or use `Optional.ofNullable` |
| Chaining `Function<A,B>` with `Function<C,D>` when B is incompatible with C | Compile error or dangerous cast | Design compatible intermediate types |
| Using `map` when a function returns `Optional<R>` expecting automatic unwrapping | Produces `Optional<Optional<R>>` or `Stream<Optional<R>>` | Use `flatMap` appropriately |
| Writing `x > 0 && x < 100` when bounds are inclusive | Accidentally excludes 0 and 100 | Use `>=`, `<=` and test both endpoints |
| Catching all exceptions into `Optional.empty()` | Masks system bugs | Classify real input errors, use an error-carrying outcome |
| Calling `Optional.get()` without checking | Potential `NoSuchElementException` | Use `orElse`, `orElseGet`, or `orElseThrow` per contract |
| Relying on side effects inside `Stream.peek` | Execution is not guaranteed for business logic | Move effects to boundaries, use intentional terminal operations |
| Assuming `Collectors.toList()` always returns a mutable `ArrayList` | Implementation-dependent | Use `toCollection(ArrayList::new)` if needed |
| Treating `trim` and `strip` as completely equivalent | Wrong Unicode whitespace behavior | Define input normalization and test it |
| Letting an API return unexplained `null` or empty | Caller cannot tell the reason | Define clear result/error contracts |
| Ignoring numeric limits when parsing | `NumberFormatException` on large numbers | Catch proper errors, check range before transforming |
| Mixing I/O, logging, and mutation into predicates/mappers | Hard to test, fragile under short-circuit/parallelism | Separate boundary layers from pure transformations |

## 14. Practice exercises

**Exercise 1 — Diagram the type flow.** Given `Function<String,Integer> count = String::length`, `Predicate<Integer> large = n -> n >= 5`, and `Function<Integer,String> label = n -> "L=" + n`, draw `String -> Integer -> boolean` for the check branch and `String -> Integer -> String` for the transformation branch; explain why `count.andThen(label)` is valid whereas `count.andThen(String::trim)` is invalid.

**Exercise 2 — Fix a pipeline with null.** A list contains `null`, `""`, and `"  Java  "`. Choose the order of `filter`, `map(String::trim)`, and `filter` to exclude null, drop empty strings, and keep strings of length at least 4 after trimming. Test the output.

**Exercise 3 — Adjust boundary conditions.** Change the numeric range from `0..100` to `10..90` while keeping both bounds inclusive. Write tests for `9`, `10`, `90`, and `91`; explain the results after doubling.

**Exercise 4 — Report errors instead of empty.** Modify `ExplicitOutcomeDemo` to return error code `TOO_SMALL` when negative and `TOO_LARGE` when over 100, while keeping `MISSING`, `BLANK`, and `INVALID_INTEGER`. Write tests for every branch.

**Exercise 5 — Compare `map`/`flatMap`.** Write `parse(String)` returning `Optional<Integer>` and pass it across a `Stream<String>`. Identify the return types of `map(parse)` and `flatMap(Optional::stream)`. State the minimum JDK version for `Optional.stream`.

**Exercise 6 — Real-world API design.** A system receives a list of user emails containing `null`, whitespace, duplicates, and invalid addresses. Define a contract for normalization, validation, duplicate handling, result ordering, and error reporting. Do not just write a regex and treat all failures as `false`; establish clear, testable rules and explain the responsibilities of real validation.

## 15. Implementation checklist

Before shipping a pipeline, ask yourself:

- **Types:** Are input and output types of every stage clear? Are generic wildcards appropriately scoped?
- **Missing data:** How are `null`, empty strings, empty Optionals, and empty collections handled?
- **Boundaries:** Are bounds inclusive? Are overflow, malformed data, and special whitespace handled?
- **Errors:** Does the caller only need "no result" or need to distinguish causes? How are checked/unchecked exceptions handled?
- **Execution:** Is the pipeline lazy or eager? Could short-circuiting or parallel streams occur? Does anything rely on side effects?
- **Output:** Should the returned list be modifiable? Does it preserve order/duplicates?
- **Tests:** Have you covered the happy path, values around both bounds, null/blank, invalid format, overflow, and empty lists?

## 16. Summary

Designing **typed processing pipelines and clear boundary conditions** is not just about chaining lambdas. It is about turning business requirements into explicit contracts: `Function` for transformations, `Predicate` for conditions, `Optional` for absence, error-carrying result types when failures must be explained, and `Stream` for dataset processing.

`andThen`/`compose` connect `Function` stages with compatible output/input types. `map` and `flatMap` handle different nesting levels; `filter` only keeps/drops elements. Boundaries around `null`, blank values, negative numbers, inclusive thresholds, overflow, and checked exceptions must be defined and tested from the start.

Prioritize **sound contracts, small functions, clear types, visible errors, and systematic boundary tests**. These principles form a durable foundation of modern Java programming.
