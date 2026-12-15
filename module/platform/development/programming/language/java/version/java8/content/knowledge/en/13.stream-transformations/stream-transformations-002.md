# `map` and Value Transformation in Java Streams

## 1. Problem: Mapping Each Input Element to One Output Value

In the Java Stream API, `map` is an intermediate operation used to **transform the values** of elements. For example, turning a list of names into a list of lengths, orders into display DTOs, raw strings into normalized strings, or extracting a single required field from a business object.

Example:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> words = Arrays.asList("Java", "Go", "Kotlin");

List<Integer> lengths = words.stream()
        .map(String::length)
        .collect(Collectors.toList());

System.out.println(lengths); // [4, 2, 6]
```

Each input `String` is mapped via `String::length` to an output `Integer`. There is no need to write a loop manually and `add` each item to a new List; the pipeline expresses the transformation directly.

Key definition:

> `Stream.map` returns a Stream consisting of the results of applying the mapping function to the input elements. It is an **intermediate operation** and is evaluated **lazily**.

"Mapping each element" describes **data semantics**: every element that actually passes through `map` contributes one result, without automatically adding or dropping elements. It does **not** mean the callback necessarily runs on every source element when a pipeline short-circuits or when a valid implementation optimization skips executing that stage.

Goals after this lesson:

- Understand the generic signature `map(Function<? super T, ? extends R>)` and type inference.
- Distinguish `map` from `filter`, `flatMap`, `peek`, and `forEach`.
- Transform Strings, business objects, DTOs, and numeric values properly.
- Use `mapToInt`, `mapToLong`, and `mapToDouble` to work with primitive streams when appropriate.
- Handle `null`, parse failures, checked exceptions, shared state, and parallel streams.
- Understand laziness, result ordering, Stream lifecycle, and common pitfalls when designing mappers.
- Write a complete Java program with deterministic output on modern JDKs.

The core APIs in this lesson have existed since **Java 8** and remain supported. APIs added in later versions are explicitly labeled with their version and are not mixed into Java 8 runnable examples.

## 2. Signature of `Stream.map`

In `java.util.stream.Stream<T>`:

```java
<R> Stream<R> map(
        Function<? super T, ? extends R> mapper)
```

Meaning:

| Component | Meaning |
| --- | --- |
| `T` | Element type of the current Stream |
| `R` | Resulting element type after mapping |
| `Function<? super T, ? extends R>` | A function accepting an element of type `T` and returning a result compatible with `R` |
| `mapper` | Lambda or method reference performing the mapping |
| `Stream<R>` | New Stream with element type `R` |
| `map` | Intermediate operation; does not create a List or process all elements immediately |

Example from `Stream<String>` to `Stream<Integer>`:

```java
Stream<String> source = Stream.of("abc", "de");

Stream<Integer> mapped = source.map(s -> s.length());

// mapped has type Stream<Integer>.
```

This snippet requires importing `java.util.stream.Stream`. You can write it more concisely:

```java
Stream<Integer> mapped = Stream.of("abc", "de")
        .map(String::length);
```

The compiler infers `R` as `Integer`. `String.length()` returns `int`, and when placed into `Stream<Integer>`, the primitive `int` is boxed into `Integer`.

### 2.1. Why `? super T` on Input?

`Function<? super T, ? extends R>` allows the mapper to accept a **supertype** of `T`, not strictly only `T`.

```java
java.util.function.Function<Object, String> describe =
        obj -> "value=" + obj;

List<String> result = Stream.of(1, 2, 3)
        .map(describe)
        .collect(Collectors.toList());

// [value=1, value=2, value=3]
```

The source is `Stream<Integer>`. Because `Integer` is an `Object`, `Function<Object, String>` can process every element. This is the flexibility provided by the `? super T` parameter bound.

### 2.2. Why `? extends R` on Output?

The mapping function can return a subtype of the result type the caller wants to use:

```java
java.util.function.Function<String, Integer> parse =
        Integer::valueOf;

Stream<Number> numbers = Stream.<String>of("1", "2")
        .<Number>map(parse);
```

The mapper returns `Integer`, which is a subtype of `Number`; therefore the result can be typed as `Stream<Number>` using the type witness `<Number>` on the `map` call. `map` does not "convert" an `Integer` instance into another `Number` class; this is a subtype relationship and declared typing.

### 2.3. `map` Does Not Change the Original Source Type

`Stream<String>.map(String::length)` creates a new Stream of type `Integer`; it **does not** replace elements in the original `List<String>`. The source collection is not modified by `map` itself, provided the mapper has no side effects mutating the source.

```java
List<String> source = Arrays.asList("Java", "Go");

List<Integer> lengths = source.stream()
        .map(String::length)
        .collect(Collectors.toList());

System.out.println(source);  // [Java, Go]
System.out.println(lengths); // [4, 2]
```

This is a **data transformation through a pipeline**, not `List.replaceAll`. If you want to update the List itself, that is a mutation problem with its own API and contract.

## 3. Lambdas and Method References for Mappers

`Function<T,R>` is a **functional interface** with SAM `R apply(T t)`. Therefore, Java accepts a lambda:

```java
List<Integer> lengths = Stream.of("Java", "Go")
        .map(word -> word.length())
        .collect(Collectors.toList());
```

Or an equivalent method reference:

```java
List<Integer> lengths = Stream.of("Java", "Go")
        .map(String::length)
        .collect(Collectors.toList());
```

Options:

| Mapper | Meaning | When Appropriate |
| --- | --- | --- |
| `s -> s.trim()` | Removes leading/trailing whitespace via `trim` | Simple string transformation |
| `String::trim` | Method reference to an instance method | Behavior already exists as a single method |
| `String::length` | Returns `String` length | Extracting a computed property |
| `Integer::parseInt` | Parses `String` to `int`, boxed when used with `map` | Input is known to be valid numbers |
| `Order::getId` | Extracts a field from an object | Projection |
| `OrderDto::new` | Invokes a constructor matching the SAM | Creating a DTO or value object |
| `Function.identity()` | Returns the input element itself | Only when an identity mapper is truly needed |

You do not have to convert every lambda into a method reference. A clear lambda is often easier to read when there are conditions, multiple steps, null handling, or multiple constructor arguments.

### 3.1. A Mapper Can Be a Static Method Reference

```java
List<Integer> values = Stream.of("10", "20", "30")
        .map(Integer::valueOf)
        .collect(Collectors.toList());

// [10, 20, 30]
```

`Integer.valueOf(String)` can produce an `Integer` from a String. If any String is invalid, the mapper will throw `NumberFormatException` when that element is actually evaluated.

### 3.2. A Mapper Can Be Encapsulated in a Dedicated Method

```java
static String normalize(String raw) {
    return raw.trim().toUpperCase(java.util.Locale.ROOT);
}

List<String> normalized = Stream.of(" java ", " go ")
        .map(YourClass::normalize)
        .collect(Collectors.toList());
```

This example requires placing `normalize` inside `YourClass`, not as a standalone file. Extracting a mapper into its own method is useful when business rules are long and need direct unit testing, while also reducing pipeline complexity.

### 3.3. A Mapper Can Be a Constructor Reference

Suppose a DTO has a constructor taking one String:

```java
class Label {
    final String text;

    Label(String text) {
        this.text = text;
    }
}
```

You can construct an object from each string:

```java
List<Label> labels = Stream.of("A", "B")
        .map(Label::new)
        .collect(Collectors.toList());
```

Here type `R` is `Label`. The mapper creates a **new object for each processed element** according to constructor semantics. If the object needs two or more input values, a lambda is usually easier to use:

```java
.map(order -> new OrderDto(order.getId(), order.getTotal()))
```

The last line is an illustrative pipeline fragment, assuming domain classes `Order` and `OrderDto`.

## 4. Lazy Evaluation: Calling `map` Does Not Execute the Mapper Yet

`map` is a lazy intermediate operation. It describes **what to do when elements are needed**, rather than traversing the entire source immediately.

```java
System.out.println("build");

Stream<Integer> lengths = Stream.of("abc", "d")
        .map(s -> {
            System.out.println("mapping " + s);
            return s.length();
        });

System.out.println("before terminal");

List<Integer> result = lengths.collect(Collectors.toList());
System.out.println("result " + result);
```

In this illustrative **sequential, ordered** pipeline, stdout is:

```text
build
before terminal
mapping abc
mapping d
result [3, 1]
```

No `mapping` line appears before `before terminal`. Only when `collect` requests actual values does the mapper run.

Distinction to note:

- **Evaluating the expression that creates the lambda/mapper:** occurs when building the pipeline according to Java rules; if a call creating the mapper has a side effect, that side effect can happen immediately.
- **Invoking `Function.apply` on elements:** normally happens when the terminal operation requests output elements, not when registering the `map` stage.

### 4.1. Terminals Do Not Always Call the Mapper for Every Element

With `limit` or `findFirst`, only part of the source may be processed:

```java
List<String> firstTwo = Stream.of("a", "b", "c", "d")
        .map(String::toUpperCase)
        .limit(2)
        .collect(Collectors.toList());

// [A, B]
```

In a sequential ordered pipeline, only elements `a` and `b` are needed to produce the result. Elements `c` and `d` do not need to be mapped.

### 4.2. `count()` Can Skip the Mapper

An important optimization permitted by the Javadoc:

```java
long count = Arrays.asList("one", "two", "three")
        .stream()
        .map(s -> {
            System.out.println("mapper " + s);
            return s.toUpperCase();
        })
        .count();

System.out.println(count); // 3
```

`map` **does not change the element count**. With a Collection source of known size, `count()` can compute the result directly **without calling the mapper**.

Therefore, **never rely on** `mapper one`, `mapper two`, and `mapper three` being printed. Omitting callbacks that do not affect the result is valid behavior, not a Stream API bug.

If you want to transform data for use, use a terminal that consumes those values, such as `collect`, `reduce`, or an appropriate `forEach`. Do not use `map` to send emails, write mandatory logs, or update counters while discarding the output.

## 5. One Element In, One Value Out

For each element mapped, `map` produces **one result** (which may be `null` if the mapper returns `null` for an object Stream). This operation is **not meant to drop or expand element counts**.

```java
List<String> source = Arrays.asList("a", "bb", "ccc");

List<Integer> mapped = source.stream()
        .map(String::length)
        .collect(Collectors.toList());

// [1, 2, 3] — three input elements -> three output values.
```

Do not confuse "one result" with "one non-null result." `Stream.map` accepts a `null` reference result in normal contexts, and it is still treated as an element of the stream.

If you need to **drop** some elements, combine with `filter`. If one input element needs to produce **multiple** output elements, consider `flatMap` or newer Java APIs like `mapMulti` (Java 16+).

### 5.1. `map` Is Not `filter`

`filter` accepts a `Predicate<T>` and keeps or drops elements:

```java
List<String> selected = Stream.of("a", "bbb", "cc")
        .filter(s -> s.length() >= 2)
        .collect(Collectors.toList());

// [bbb, cc]
```

`map` accepts a `Function<T,R>` to transform:

```java
List<Integer> lengths = Stream.of("a", "bbb", "cc")
        .map(String::length)
        .collect(Collectors.toList());

// [1, 3, 2]
```

If you write a mapper returning `null` to "remove" an element, you **have not removed it**. The `null` element remains in the stream unless a downstream stage filters it or a terminal has a different contract.

### 5.2. `map` Differs From `flatMap`

`map` keeps a one-branch result per element. If the mapper returns a Collection or Stream, you get elements of type Collection/Stream, not automatically flattened.

```java
List<List<String>> groups = Arrays.asList(
        Arrays.asList("a", "b"),
        Arrays.asList("c")
);

List<Stream<String>> nested = groups.stream()
        .map(List::stream)
        .collect(Collectors.toList());

// nested contains two Stream objects, not List<String>.
```

If you need all the strings:

```java
List<String> flat = groups.stream()
        .flatMap(List::stream)
        .collect(Collectors.toList());

// [a, b, c]
```

`flatMap` emits elements from the sub-Streams via flattening; the output element count can be 0, 1, or more per input. That is the core difference.

### 5.3. `map` Is Not `peek`

`peek(Consumer<? super T>)` is typically used to observe elements, but passes along the **exact same value** on the Stream without changing the element type:

```java
Stream<String> a = Stream.of("a").peek(System.out::println);
// a is still Stream<String>.
```

`map(Function<T,R>)` returns a Stream whose values are the **mapper results**, which may change type:

```java
Stream<Integer> b = Stream.of("a").map(String::length);
// b is Stream<Integer>.
```

Do not use `peek` instead of `map` to mutate objects via side effects. That is hard to reason about, prone to conflicts in parallel, and callbacks can be optimized away when they do not affect the terminal result.

### 5.4. `map` Differs From `forEach`

`forEach(Consumer<T>)` is a terminal operation: it does not return a Stream for chaining. It performs an action on elements rather than expressing a value-returning data transformation.

```java
Stream.of("a", "b")
        .map(String::toUpperCase)
        .forEach(System.out::println);
```

Here `map` produces new values; `forEach` consumes and prints them. With parallel streams, print order is not guaranteed unless `forEachOrdered` is used on an ordered stream.

## 6. Chaining `map`: Pipelines Can Transform Across Multiple Types

A pipeline can contain multiple `map` stages, each taking the previous stage's output as input:

```java
List<Integer> lengths = Stream.of(" java ", " kotlin ")
        .map(String::trim)
        .map(s -> s.toUpperCase(java.util.Locale.ROOT))
        .map(String::length)
        .collect(Collectors.toList());

// [4, 6]
```

Steps:

1. The initial `Stream<String>` has two strings containing spaces.
2. `map(String::trim)` still returns `Stream<String>`, with normalized contents.
3. `map(String::toUpperCase)` (expressed via a Locale-aware lambda) continues returning `Stream<String>`.
4. `map(String::length)` returns `Stream<Integer>`.
5. `collect` gathers the actual data into `List<Integer>`.

Stateless stages can be **fused** during traversal; there is no need to allocate three separate intermediate Lists. However, when stateful or short-circuiting stages are present, implementations have specific constraints and optimizations.

### 6.1. Transform Before or After Filtering?

```java
List<String> result = Stream.of(" a ", "  ", " bb ")
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .collect(Collectors.toList());

// [a, bb]
```

Here `map(String::trim)` is needed **before** `filter`, because business logic wants to drop strings that are empty **after trimming**.

A different pipeline:

```java
List<String> result = Stream.of(" a ", "  ", " bb ")
        .filter(s -> !s.isEmpty())
        .map(String::trim)
        .collect(Collectors.toList());

// [a, "", bb]
```

Because `"  ".isEmpty()` is false, the whitespace-only string passes `filter`, and only then gets trimmed to an empty string. **Stage order can change results**, so never swap `filter` and `map` purely on an optimization hunch.

### 6.2. Optimizations Must Not Alter Business Meaning

Placing `filter` before `map` can reduce mapping work if the filter can be applied to original data while preserving meaning. But if the filter needs normalized results, swapping order is wrong. Define data semantics accurately before optimizing.

## 7. Extracting Fields, Building DTOs, and Reducing Unnecessary Data

In application systems, a mapper often converts a **domain object** into a DTO for an API or user interface.

Suppose we have the class:

```java
final class Product {
    private final String id;
    private final String name;
    private final long priceCents;

    Product(String id, String name, long priceCents) {
        this.id = id;
        this.name = name;
        this.priceCents = priceCents;
    }

    String getId() { return id; }
    String getName() { return name; }
    long getPriceCents() { return priceCents; }
}
```

A mapper can extract only the name:

```java
List<String> names = products.stream()
        .map(Product::getName)
        .collect(Collectors.toList());
```

This is an illustrative pipeline fragment, assuming variable `products` of type `List<Product>`. The result is a list of names rather than a list of full objects.

Or build a DTO:

```java
List<ProductDto> output = products.stream()
        .map(p -> new ProductDto(
                p.getId(), p.getName(), p.getPriceCents()))
        .collect(Collectors.toList());
```

`ProductDto` is an application DTO class, not a built-in JDK type. Define its fields and constructor explicitly in real code; the standalone program in Section 18 provides a complete DTO.

### 7.1. A DTO Is a Projection, Not Automatically a Deep Copy

A mapper creating a DTO may copy **values or references** from the source entity. If the DTO holds a reference to a mutable List from the entity, creating the DTO does not automatically make that List immutable. Use defensive copies when the contract requires state isolation.

### 7.2. Do Not Accidentally Expose Sensitive Information in a Mapper

When building API payloads, define a whitelist of allowed fields. Instead of mapping all internal fields toward JSON and trying to hide them later, design an explicit DTO containing only the data meant to be exported. `map` is only a transformation tool; data governance remains the responsibility of application design.

### 7.3. Transformations With Error Control

If a mapper can fail due to business data, you can:

- Return a result type carrying success/failure status.
- Parse/validate first and map only valid data.
- Throw a contextual exception and handle it in the calling layer.
- Route failed records to a separate handling path.

Do not arbitrarily catch every exception and return a dummy value, as that can corrupt reports without anyone knowing which records were dropped.

## 8. Primitive Streams: `map`, `mapToInt`, `mapToLong`, `mapToDouble`

`Stream<T>.map` returns an **object Stream**. If the function returns `int`, the result sits in `Stream<Integer>` and may incur boxing/unboxing. For numeric pipelines, Java provides primitive specializations.

### 8.1. `mapToInt`

```java
int totalLength = Stream.of("Java", "Go", "Kotlin")
        .mapToInt(String::length)
        .sum();

// 4 + 2 + 6 = 12
```

`mapToInt(ToIntFunction<? super T>)` returns `IntStream`. You can call `sum`, `average`, `min`, `max`, `summaryStatistics`, and many other numeric operations without creating a `List<Integer>`.

Compare:

```java
List<Integer> lengths = Stream.of("Java", "Go")
        .map(String::length)
        .collect(Collectors.toList());

// [4, 2], object Stream<Integer>.
```

When only computing sum/count/average, a primitive stream usually expresses intent clearly and can reduce boxing.

### 8.2. `mapToLong`

```java
long totalCents = orders.stream()
        .mapToLong(Order::getPriceCents)
        .sum();
```

This illustrative snippet requires `orders` and `Order.getPriceCents()` returning `long`. Using `long` avoids some intermediate `int` overflow risks, though **`long` can still overflow** with sufficiently large data. For money, choose units, numeric types, and overflow/rounding policies according to business rules; Java Streams do not guarantee financial safety automatically.

### 8.3. `mapToDouble`

```java
double average = Stream.of("1.5", "2.5", "3.5")
        .mapToDouble(Double::parseDouble)
        .average()
        .orElse(Double.NaN);

// average = 2.5
```

`average()` on `DoubleStream` returns `OptionalDouble` because the source may be empty. The example uses `orElse(Double.NaN)` as an illustrative policy, **not a default suitable for every business domain**.

If the data is currency or decimals requiring exact scale precision, `BigDecimal` and appropriate aggregations are usually safer than `double`.

### 8.4. Comparison Table

| Operation | Mapper Function | Result | Scenario |
| --- | --- | --- | --- |
| `map` | `Function<? super T,? extends R>` | `Stream<R>` | Convert to object/DTO/String/Integer |
| `mapToInt` | `ToIntFunction<? super T>` | `IntStream` | Sum/average over `int` |
| `mapToLong` | `ToLongFunction<? super T>` | `LongStream` | Count/sum large integers from objects |
| `mapToDouble` | `ToDoubleFunction<? super T>` | `DoubleStream` | Floating-point calculations |
| `IntStream.map` | `IntUnaryOperator` | `IntStream` | Transform each `int` into an `int` |
| `IntStream.mapToObj` | `IntFunction<? extends U>` | `Stream<U>` | From primitive `int` to object |
| `IntStream.boxed` | Takes no mapper | `Stream<Integer>` | Box `int` to `Integer` |

Similar overloads exist on `LongStream` and `DoubleStream`. There is no need to box data into wrapper objects only to unbox them immediately for `sum` when a primitive pipeline is available.

### 8.5. Converting From Primitive Back to Object

```java
List<String> labels = java.util.stream.IntStream.rangeClosed(1, 3)
        .mapToObj(n -> "item-" + n)
        .collect(Collectors.toList());

// [item-1, item-2, item-3]
```

`mapToObj` goes from a primitive stream to an object stream. Do not confuse it with `Stream<T>.map`, which starts from an object stream.

## 9. `null`: A Mapper Can Return Null, but Downstream Must Handle It

In an object `Stream<T>`, `null` can be an **element**. `map` does not remove null elements on its own.

```java
List<String> result = Stream.of("A", null, "B")
        .map(s -> s == null ? "(missing)" : s.toLowerCase())
        .collect(Collectors.toList());

// [a, (missing), b]
```

Here the mapper proactively handles `null`. Conversely:

```java
// May throw NullPointerException when the null element is evaluated:
// Stream.of("A", null, "B")
//       .map(String::toLowerCase)
//       .collect(Collectors.toList());
```

`String::toLowerCase` cannot be invoked on a `null` receiver.

### 9.1. Null Can Remain in the Output

```java
List<String> result = Stream.of("A", "B")
        .map(s -> "B".equals(s) ? null : s)
        .collect(Collectors.toList());

// Under Java 8 Collectors.toList(), result contains a null element.
```

`Collectors.toList()` does not guarantee a specific `List` implementation or mutability, though the created list in the example supports null elements under the standard collector contract. Even so, other terminals may impose their own restrictions on null.

### 9.2. `findFirst` and `findAny` Do Not Return an Optional Containing Null

`Optional.ofNullable(null)` gives `Optional.empty()`, but that does **not** mean `Stream.findFirst()` automatically turns a null element into an empty Optional.

```java
// When the first element is actually null, findFirst throws NPE:
// Stream.of("A")
//       .map(s -> (String) null)
//       .findFirst();
```

The Javadoc specifies that `findFirst` may throw `NullPointerException` if the selected element is `null`. When a pipeline can produce null, define a clear filtering or replacement policy before calling terminals that reject null.

### 9.3. Filter Null Before or After the Mapper?

If the mapper does not accept null inputs:

```java
List<Integer> lengths = Stream.of("A", null, "BC")
        .filter(java.util.Objects::nonNull)
        .map(String::length)
        .collect(Collectors.toList());

// [1, 2]
```

If the mapper handles input safely yet can **return null**, filter afterward:

```java
List<String> kept = Stream.of("A", "B", "C")
        .map(s -> "B".equals(s) ? null : s)
        .filter(java.util.Objects::nonNull)
        .collect(Collectors.toList());

// [A, C]
```

The position of `filter` determines what gets dropped and where errors are prevented. Choose according to the input and output contracts rather than mechanically "always filtering null before map."

### 9.4. `mapToInt` and Null

`ToIntFunction<T>` returns primitive `int`, so there cannot be a null result. However, the object input can still be null; a mapper like `Integer::intValue` throws NPE if it receives null. If you need to represent missing numbers, use `OptionalInt` or an explicit alternative type; null cannot be an `IntStream` element.

## 10. Parsing Strings and Handling Invalid Data

Simple example:

```java
List<Integer> numbers = Stream.of("1", "2", "3")
        .map(Integer::valueOf)
        .collect(Collectors.toList());

// [1, 2, 3]
```

If an item is `"oops"`, `Integer.valueOf("oops")` throws `NumberFormatException`. Because `map` is lazy, the error occurs **when that element is evaluated**, usually inside the terminal operation, not necessarily when registering the mapper.

### 10.1. Do Not Treat a Parse Error as `0` if `0` Is Meaningful

A short but dangerous approach:

```java
// AVOID if 0 is valid data:
// map(s -> {
//     try { return Integer.parseInt(s); }
//     catch (NumberFormatException e) { return 0; }
// })
```

That mixes parse errors with real zeros. If 0 has business meaning, the result will be wrong with no record of which entry failed.

### 10.2. Representing "Parse Succeeded or Failed" With Optional

You can write a helper:

```java
static java.util.Optional<Integer> tryParse(String raw) {
    if (raw == null) {
        return java.util.Optional.empty();
    }
    try {
        return java.util.Optional.of(
                Integer.valueOf(raw.trim()));
    } catch (NumberFormatException ex) {
        return java.util.Optional.empty();
    }
}
```

If invalid inputs should be intentionally skipped:

```java
List<Integer> parsed = Stream.of(" 7 ", "bad", "12")
        .map(YourClass::tryParse)
        .filter(java.util.Optional::isPresent)
        .map(java.util.Optional::get)
        .collect(Collectors.toList());

// [7, 12]
```

This illustrative snippet requires the `tryParse` helper on `YourClass`. `Optional::get` is safe here because `isPresent` was filtered immediately before, though if refactoring or splitting the pipeline, that invariant must be preserved.

Java 9+ provides `Optional.stream()`, allowing a concise form:

```java
// Java 9+ (not used in Java 8 example files):
List<Integer> parsed = Stream.of("7", "bad", "12")
        .map(YourClass::tryParse)
        .flatMap(java.util.Optional::stream)
        .collect(Collectors.toList());
```

For systems that need to record specific errors, returning a result type carrying both the original input and error details is better than silently discarding invalid data.

### 10.3. Parsing Inside `mapToInt`

```java
int total = Stream.of("10", "20", "30")
        .mapToInt(Integer::parseInt)
        .sum(); // 60
```

This works well when data is already validated. If an invalid value appears, `NumberFormatException` is thrown during pipeline traversal. Do not treat `mapToInt` as an automatic number validator; it does not catch errors.

## 11. Checked Exceptions Inside a Mapper

`Function<T,R>.apply` does not declare any checked exceptions. Therefore, a lambda passed to `Stream.map` **cannot directly let a checked exception escape** if the target functional interface does not declare it.

Example that does not compile:

```java
// DOES NOT COMPILE because Files.readString declares checked IOException:
// List<String> texts = paths.stream()
//         .map(path -> java.nio.file.Files.readString(path))
//         .collect(Collectors.toList());
```

`Files.readString` is a Java 11+ API; the example above only illustrates checked exceptions in a mapper and is not used in standalone Java 8 programs. On Java 8, the same applies to `Files.readAllBytes(path)` (which also declares `IOException`).

### 11.1. Handling Exceptions in a Mapper When the Contract Allows

A Java 8-compatible example reading text from a file:

```java
static String loadUtf8(java.nio.file.Path path) {
    try {
        byte[] bytes = java.nio.file.Files.readAllBytes(path);
        return new String(bytes,
                java.nio.charset.StandardCharsets.UTF_8);
    } catch (java.io.IOException ex) {
        throw new java.io.UncheckedIOException(
                "Cannot read " + path, ex);
    }
}
```

Then:

```java
List<String> texts = paths.stream()
        .map(YourClass::loadUtf8)
        .collect(Collectors.toList());
```

This illustrative snippet sits inside a class providing `loadUtf8` and an appropriate `paths` variable. `UncheckedIOException` preserves the root cause while converting it to an unchecked exception; that is an **API contract choice** that callers must understand and handle, not a way to "ignore errors."

### 11.2. Choosing the Right API When Data Involves I/O

If processing many large files, mapping with `Files.readAllBytes` can create memory pressure. It is often better to use streaming I/O with properly scoped resource management or process each file as an explicit unit of work. Do not let `map` obscure resource opening and closing.

## 12. Non-Interference and Statelessness: What Makes a Good Mapper?

The Oracle Stream package documentation requires callbacks passed to a Stream to be **non-interfering** (not modifying the source) and in most cases **stateless** (not depending on mutable state changing during execution).

### 12.1. Pure, Testable Mappers

```java
List<String> result = Stream.of(" java ", " go ")
        .map(String::trim)
        .map(s -> s.toUpperCase(java.util.Locale.ROOT))
        .collect(Collectors.toList());

// [JAVA, GO]
```

The output depends solely on the input. There is no shared state.

### 12.2. Side-Effecting Mappers: An Anti-Pattern

```java
List<String> original = new java.util.ArrayList<>(
        Arrays.asList("a", "b", "c"));

// AVOID:
// original.stream()
//         .map(s -> {
//             original.remove(s); // interfering with the traversed Collection
//             return s.toUpperCase();
//         })
//         .collect(Collectors.toList());
```

Mutating the source inside a callback can trigger `ConcurrentModificationException` or incorrect/undefined results, even sequentially. With parallel streams, race and interference risks are even more complex.

### 12.3. Unsafe Shared Counters

```java
int[] counter = {0};

// AVOID:
// source.parallelStream().map(s -> {
//     counter[0]++;
//     return s.toUpperCase();
// }).collect(Collectors.toList());
```

`counter[0]++` is not atomic when multiple workers access it. Furthermore, if the terminal does not need the mapper's result, the callback may be skipped via valid optimization. Do not track actual processing counts via side effects inside `map`.

If you want to **count**, use `count()`. If you want to **aggregate**, use `reduce`, `collect`, or primitive `sum` as appropriate.

### 12.4. Stateless Does Not Mean "Never Call Any Library"

A mapper can call helpers or libraries to compute a result, as long as the contract aligns. However, a mapper performing network I/O, updating a database, generating identifiers from shared mutable state, or reading system time can make output non-deterministic. Carefully weigh reproducibility, failures, retries, cancellation, and concurrency levels.

## 13. `map` on Sequential and Parallel Streams

`map` works in both modes:

```java
List<String> source = Arrays.asList("a", "b", "c");

List<String> sequential = source.stream()
        .map(String::toUpperCase)
        .collect(Collectors.toList());

List<String> parallel = source.parallelStream()
        .map(String::toUpperCase)
        .collect(Collectors.toList());

// Both sequential and parallel yield [A, B, C].
```

On an ordered `List`, `map` preserves element encounter order in the logical result, and `Collectors.toList()` respects the ordering of an ordered stream.

However, **mapper execution order does not necessarily match encounter order** when parallel. Never depend on `map` for the first element finishing before the second element.

### 13.1. If Ordered Side Effects Are Needed

```java
source.parallelStream()
        .map(String::toUpperCase)
        .forEachOrdered(System.out::println);
```

`forEachOrdered` preserves encounter order for the **terminal action** on an ordered stream; it does not promise all preceding `map` calls ran on one thread or in exact order.

### 13.2. Parallel `map` Is Not Automatically Faster

`parallelStream()` merely selects parallel execution mode. Task-splitting overhead, coordination, object allocation, memory bandwidth, and stateful stages can outweigh benefits if the mapper is cheap or the source is small.

Consider parallel when the computation is sufficiently heavy, the mapper is independent, the source splits well, the terminal combines results efficiently, and real benchmarks prove a benefit. Do not use `parallelStream` to mask mappers performing blocking I/O or unsafely sharing mutable state.

### 13.3. Exception Handling in Parallel `map`

If multiple mappers can throw exceptions on different elements, which exception surfaces first may not correspond to source element order. Do not build logic depending on the "first error" according to parallel callback order. If you need to collect all errors in data order, represent results as a success/failure type and collect in encounter order.

## 14. Encounter Order, `sorted`, and `distinct` After Mapping

`map` neither sorts elements nor removes duplicates on its own.

```java
List<Integer> sizes = Stream.of("a", "bb", "c", "ddd")
        .map(String::length)
        .collect(Collectors.toList());

// [1, 2, 1, 3]
```

If unique lengths are needed:

```java
List<Integer> unique = Stream.of("a", "bb", "c", "ddd")
        .map(String::length)
        .distinct()
        .collect(Collectors.toList());

// [1, 2, 3]
```

Because the input stream is ordered, `distinct` keeps the first element in each equality group.

If sorted results are needed:

```java
List<Integer> sorted = Stream.of("a", "bb", "c", "ddd")
        .map(String::length)
        .sorted()
        .collect(Collectors.toList());

// [1, 1, 2, 3]
```

`sorted` and `distinct` are **stateful** intermediate operations in many scenarios, so they may require buffering or tracking. `map` is a stateless intermediate operation by contract. Stage choices affect performance, especially in parallel pipelines.

### 14.1. Place `distinct` According to Business Meaning

`distinct().map(...)` deduplicates **before transformation**; `map(...).distinct()` deduplicates **by the transformed result**.

```java
List<Integer> a = Stream.of("ab", "cd", "ab")
        .distinct()
        .map(String::length)
        .collect(Collectors.toList());
// a = [2, 2], because "ab" and "cd" are distinct.

List<Integer> b = Stream.of("ab", "cd", "ab")
        .map(String::length)
        .distinct()
        .collect(Collectors.toList());
// b = [2], because all three lengths are equal.
```

Do not arbitrarily push `distinct` ahead of a mapper just to "filter earlier."

### 14.2. `map` Can Change `SORTED` / `DISTINCT` Characteristics of a Stream

A mapper does not necessarily preserve comparator sorting order or distinctness of values. For example, starting from distinct elements and mapping all of them to `0` means the output is no longer distinct. Stream implementations manage internal characteristics according to contract; users should not assume `map` preserves `SORTED` or `DISTINCT` merely because the source had those characteristics.

## 15. Mapping to Immutable Types and Modern Java

Starting in Java 16, **record** provides a relatively concise way to declare structurally immutable data, fitting some DTOs and value objects. Java 17+ example:

```java
record UserSummary(String id, String displayName) {}

List<UserSummary> summaries = users.stream()
        .map(user -> new UserSummary(
                user.getId(), user.getName()))
        .collect(Collectors.toList());
```

This is an illustrative snippet requiring `users` and the appropriate getters to be defined. Using a record here does not change `map` rules: it still takes one input and produces one output value.

**Version note:** `record` is a finalized feature from Java 16; **it does not compile on Java 8**. For Java 8 codebases, use an immutable class with explicit constructor and getters. The standalone program below uses classes for Java 8 compatibility.

### 15.1. `Stream.toList()` Is Not a Java 8 API

`Stream.toList()` was added in Java 16 and returns an unmodifiable List by contract. Do not copy an example like:

```java
// Java 16+:
List<Integer> sizes = Stream.of("A", "BB")
        .map(String::length)
        .toList();
```

into a project compiled with `--release 8`. For Java 8, use:

```java
List<Integer> sizes = Stream.of("A", "BB")
        .map(String::length)
        .collect(Collectors.toList());
```

`Collectors.toList()` does not promise a specific `List` implementation or mutability in the API contract. If a concrete `ArrayList` is needed, choose `Collectors.toCollection(ArrayList::new)`.

### 15.2. `mapMulti` Is a Different API

`Stream.mapMulti`, added in Java 16, allows a mapper to push **0 or more** elements to a supplied consumer instead of creating a sub-Stream like `flatMap`. It is not a new name for `map` and should not be mixed into projects supporting only Java 8.

If your problem is genuinely one-to-one, `map` remains the most direct and readable choice.

## 16. Stream `map` vs. `java.util.Map`

Two identically named concepts with different roles:

- `Stream.map(...)`: an **intermediate operation** transforming elements in a Stream.
- `java.util.Map<K,V>`: a **data structure** storing key → value associations.

Example of the `Map` data structure:

```java
java.util.Map<String, Integer> scores =
        new java.util.HashMap<>();

scores.put("A", 10);
scores.put("B", 20);
```

To obtain a Stream from a `Map`, choose a view:

```java
List<String> labels = scores.entrySet().stream()
        .map(e -> e.getKey() + ":" + e.getValue())
        .sorted()
        .collect(Collectors.toList());

// [A:10, B:20]
```

`Map` does not directly extend `Collection`, so `scores.stream()` does not exist in the Java Map API. You must use `entrySet().stream()`, `keySet().stream()`, or `values().stream()` depending on what data you want to map.

## 17. Optimization and Maintainability: When Is `map` a Good Choice?

`map` fits when you have a **each input → one output** rule expressible cleanly as a pure function.

Typical use cases:

1. **Projection:** `orders.stream().map(Order::getId)`.
2. **Formatting:** `names.stream().map(String::trim)`.
3. **Unit conversion:** `measurements.stream().map(v -> convert(v))`.
4. **DTO construction:** `entities.stream().map(EntityDto::from)`.
5. **Parsing validated data:** `texts.stream().map(Integer::valueOf)`.
6. **Creating read-only views:** `users.stream().map(UserSummary::new)`, when a suitable constructor exists.
7. **Extracting numbers for aggregation:** `orders.stream().mapToLong(Order::getTotalCents).sum()`.

### 17.1. When Should You Not Use `map`?

- Need to **drop elements**: use `filter`.
- Need **0..N results per input**: use `flatMap` or an appropriate API.
- Need a **side effect** while ignoring the return value: consider an appropriate terminal or explicit workflow rather than forcing `map` to act as an action.
- Need to **join two lists by key**: `map` alone does not solve a join problem.
- Need to **update a source in place**: `map` is not a Collection mutation API.
- Need **unique results by key**: you need an explicit identity/merge policy rather than assuming `map` deduplicates.
- Need multi-step error handling and complex state: sometimes an explicit loop or a helper returning a clear result type is easier to understand.

### 17.2. Prefer Readable Code Over a Long Lambda Chain

If transformation requires multiple checks and DTO assembly, you can write:

```java
List<InvoiceDto> dtos = invoices.stream()
        .map(InvoiceMapper::toDto)
        .collect(Collectors.toList());
```

`InvoiceMapper::toDto` is an application method that must be defined. This keeps the pipeline short and moves validation and detailed mapping into an easily unit-testable method.

Do not create a multi-dozen-line lambda full of branches and side effects just to avoid declaring a separate helper method.

### 17.3. Mind Boxing, Object Allocation, and Memory Costs

- `map(String::length)` creates an object Stream with `Integer` when needed.
- `mapToInt(String::length)` keeps primitive `int` for calculations.
- `map(user -> new UserDto(...))` may allocate an object for each element actually needed by the terminal.
- `collect(toList())` materializes all traversed results into a List.
- `limit`/`findFirst` can reduce the number of objects allocated when only a prefix or first item is needed.
- `count()` may skip the mapper when only cardinality is needed and the size is already known.

Use primitive streams and appropriate terminals when they clarify intent; do not optimize by guesswork. When performance matters, benchmark on real data and environments.

## 18. Complete Java Program: Strings, DTOs, Numbers, Null, and Parse Errors

The following program uses **only Java 8 APIs** yet compiles/runs on JDK 17+. It demonstrates `map` from multiple angles:

1. Creating order labels.
2. Mapping domain objects to DTOs.
3. Summing with `mapToLong`.
4. Filtering then summing with `mapToInt`.
5. Using a method reference to convert Strings to lengths.
6. Chaining multiple `map` calls for normalization.
7. Filtering results after trimming.
8. Handling null into an explicit display value.
9. Safe parsing with `Optional`.
10. Comparing `parallelStream().map` output on an ordered List.
11. Using `findFirst` on a mapped Stream.

Create the file **`MapValuesDemo.java`**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class MapValuesDemo {

    static final class Order {
        final String id;
        final int cents;
        final String status;

        Order(String id, int cents, String status) {
            this.id = id;
            this.cents = cents;
            this.status = status;
        }
    }

    static final class OrderSummary {
        final String id;
        final int cents;

        OrderSummary(String id, int cents) {
            this.id = id;
            this.cents = cents;
        }

        @Override
        public String toString() {
            return id + ":" + cents;
        }
    }

    static Optional<Integer> tryParseInteger(String text) {
        if (text == null) {
            return Optional.empty();
        }
        try {
            return Optional.of(
                    Integer.valueOf(text.trim()));
        } catch (NumberFormatException ex) {
            return Optional.empty();
        }
    }

    public static void main(String[] args) {
        List<Order> orders = Arrays.asList(
                new Order("A", 1200, "new"),
                new Order("B", 2500, "paid"),
                new Order("C", 900, "paid"));

        List<String> labels = orders.stream()
                .map(o -> o.id + "=" + o.cents)
                .collect(Collectors.toList());
        System.out.println("Labels: " + labels);

        List<OrderSummary> summaries = orders.stream()
                .map(o -> new OrderSummary(o.id, o.cents))
                .collect(Collectors.toList());
        System.out.println("Summaries: " + summaries);

        long total = orders.stream()
                .mapToLong(o -> o.cents)
                .sum();
        System.out.println("Total cents: " + total);

        int paid = orders.stream()
                .filter(o -> "paid".equals(o.status))
                .mapToInt(o -> o.cents)
                .sum();
        System.out.println("Paid cents: " + paid);

        List<Integer> lengths = Stream.of(
                "Java", "Go", "Kotlin")
                .map(String::length)
                .collect(Collectors.toList());
        System.out.println("Lengths: " + lengths);

        List<String> normalized = Stream.of(
                "  java  ", " go ", "KOTLIN")
                .map(String::trim)
                .map(s -> s.toUpperCase(Locale.ROOT))
                .collect(Collectors.toList());
        System.out.println("Normalized: " + normalized);

        List<String> nonblank = Stream.of(
                " x ", "  ", " y ")
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .collect(Collectors.toList());
        System.out.println("Nonblank: " + nonblank);

        List<String> nullSafe = Stream.of("A", null, "B")
                .map(s -> s == null
                        ? "(missing)"
                        : s.toLowerCase(Locale.ROOT))
                .collect(Collectors.toList());
        System.out.println("Null-safe: " + nullSafe);

        List<Integer> parsed = Stream.of(
                " 7 ", "bad", "12")
                .map(MapValuesDemo::tryParseInteger)
                .filter(Optional::isPresent)
                .map(Optional::get)
                .collect(Collectors.toList());
        System.out.println("Parsed: " + parsed);

        List<String> parallelIds = orders.parallelStream()
                .map(o -> o.id)
                .collect(Collectors.toList());
        System.out.println("Parallel IDs: " + parallelIds);

        Optional<Integer> firstLength = Stream.of(
                "JS", "Java")
                .map(String::length)
                .findFirst();
        System.out.println("First length: "
                + firstLength.orElse(-1));
    }
}
```

Compile and run:

```bash
javac MapValuesDemo.java
java MapValuesDemo
```

**Exact expected stdout:**

```text
Labels: [A=1200, B=2500, C=900]
Summaries: [A:1200, B:2500, C:900]
Total cents: 4600
Paid cents: 3400
Lengths: [4, 2, 6]
Normalized: [JAVA, GO, KOTLIN]
Nonblank: [x, y]
Null-safe: [a, (missing), b]
Parsed: [7, 12]
Parallel IDs: [A, B, C]
First length: 2
```

### 18.1. Reading the Results

**Labels:** `map(o -> o.id + "=" + o.cents)` takes `Order` and produces a `String` formatted as `id=cents`. This is projection/formatting; it does not modify the orders.

**Summaries:** the mapper creates a new `OrderSummary` from id and amount in cents. The DTO's `toString()` is explicitly defined, so printing the List is deterministic rather than showing object addresses.

**Total cents:** `mapToLong` converts each order's `int` into a `long` value and `sum` computes `1200 + 2500 + 900 = 4600`.

**Paid cents:** `filter` keeps the two orders with status `paid`, then `mapToInt` extracts cents and `sum` computes `2500 + 900 = 3400`.

**Lengths:** `String::length` turns three words into three numbers 4, 2, 6; this is one-to-one.

**Normalized:** two chained `map` steps strip whitespace and uppercase using `Locale.ROOT`. `trim` is an example rule; if the system needs full Unicode whitespace handling, check the input specification and consider APIs such as `String.strip()` from Java 11.

**Nonblank:** `map(String::trim)` runs before `filter`, so a whitespace-only string becomes empty and gets filtered out.

**Null-safe:** the mapper uses a conditional expression to avoid invoking methods on null and replaces it with the label `(missing)`.

**Parsed:** the helper `tryParseInteger` returns `Optional.empty()` for invalid input. The pipeline filters out empty Optionals and extracts values from the remaining ones; result `[7,12]`. This is an explicitly chosen policy to "drop unparseable values," not automatic `map` behavior.

**Parallel IDs:** `parallelStream` may run the mapper across multiple threads, yet `orders` is an ordered List and the collector preserves encounter order; logical output remains `[A,B,C]`. The program does not print callback order or thread names.

**First length:** `findFirst` takes the first element of the mapped ordered Stream, yielding `Optional<Integer>` containing 2. The code produces no exceptions or side effects trying to guess mapper invocation counts.

## 19. Common Mistakes and Fixes

### Mistake 1. Calling `map` and Thinking You Already Have a Result List

`stream.map(f)` returns **a new Stream**, not a `List`. To obtain a List in Java 8, use `collect(Collectors.toList())`.

### Mistake 2. Forgetting the Terminal Operation

Writing only `source.stream().map(f);` does not request execution. The Stream may be discarded with no elements mapped. Choose an appropriate terminal for the problem.

### Mistake 3. Using `map` to Drop Elements

`map(s -> valid(s) ? s : null)` only produces a null element; it does not remove elements. Use `filter` before/after `map`, or `flatMap` when 0..N results are needed.

### Mistake 4. Using `map` to Produce Multiple Values and Expecting Automatic Flattening

`map(List::stream)` creates `Stream<Stream<T>>`. Use `flatMap(List::stream)` if you need a flat `Stream<T>`.

### Mistake 5. Assuming `map` Mutates the Source List

The Stream API is a computation model, not an in-place update API. To update the source List, use an update mechanism with an explicit contract, never mutating the source inside a stream callback during traversal.

### Mistake 6. Ignoring Null

`map(String::trim)` on a null element throws NPE when the element is processed. Handle null according to your data policy or use `filter(Objects::nonNull)` appropriately.

### Mistake 7. Treating `Optional.map` as Having Identical Semantics to `Stream.map`

`Optional.map` maps an optional value and returns an `Optional`; if the mapper returns null, the result is an empty Optional. `Stream.map` maps Stream elements and can retain null as an element. Two APIs share a name yet differ in contract.

### Mistake 8. Using `map` With a Method Throwing an Unhandled Checked Exception

`Function.apply` does not declare checked exceptions. Handle it inside the mapper, wrap it appropriately, or design a different API; casting to `Function` does not make the error disappear.

### Mistake 9. Using `map` With Side Effects and Only Calling `count`

The JDK is permitted to optimize away mapper invocations when element count can be determined from metadata. Business logic must not rely on mapper side effects.

### Mistake 10. Introducing Shared Mutable State Into a Parallel Mapper

Mutating an external `ArrayList` or counter from multiple callbacks causes data races. Return values via `map` and use safe collectors or reductions.

### Mistake 11. Using `map(String::length)` for All Primitive Calculations

For `sum`/`average` on integers, `mapToInt` usually expresses intent clearly and avoids unnecessary boxing. However, if a List of integers is needed, `map` remains suitable.

### Mistake 12. Assuming a Mapper Is Always Called Exactly Once per Source Element

Pipelines can short-circuit, optimize away stages, or abort due to exceptions. Java does not promise every callback runs under every terminal. Do not use mappers to count requests or write mandatory audits.

### Mistake 13. Assuming Parallel Preserves Callback Execution Order

With a parallel Stream, mapper execution order is not guaranteed; only **result** encounter order is preserved when the source and terminal guarantee it.

### Mistake 14. Using Generic Casts to Avoid Compiler Errors

`Stream<Order>` cannot be safely cast to `Stream<String>` just to get names. Use `map(Order::getName)` to actually transform the data instead of an unchecked cast.

### Mistake 15. Failing to Review Order Among `map`, `filter`, and `distinct`

`map(...).distinct()` differs from `distinct().map(...)`; `map(String::trim).filter(notEmpty)` differs from `filter(notEmpty).map(String::trim)`. Ordering changes business meaning.

### Mistake 16. Using `Collectors.toList()` and Assuming It Is Always a Mutable ArrayList

The Javadoc does not guarantee a specific List type. If an `ArrayList` is required, use `Collectors.toCollection(ArrayList::new)`. If an unmodifiable list is needed on Java 16+, check `Stream.toList()` per version contract.

### Mistake 17. Thinking `map` Automatically Converts JSON Schemas or Joins Tables

`map` only invokes a mapping function. If data requires JSON parsing, schema validation, or key-based joins, choose appropriate logic/libraries and handle errors separately.

### Mistake 18. Ignoring the Single-Use Nature of Streams

A `Stream` cannot be reused after it has been consumed. Create a fresh Stream from the Collection if a new computation is needed:

```java
List<String> words = Arrays.asList("A", "BB");

long count = words.stream().count();
List<Integer> lengths = words.stream()
        .map(String::length)
        .collect(Collectors.toList());
```

The two computations use **two fresh Streams**, not the same Stream traversed twice.

## 20. Table for Choosing the Right Transformation Operation

| Need | Suitable Operation | Example |
| --- | --- | --- |
| Get name from each user | `map` | `users.stream().map(User::getName)` |
| Convert String to length | `map` | `words.stream().map(String::length)` |
| Normalize each string | `map` | `words.stream().map(String::trim)` |
| Build DTO from each entity | `map` | `entities.stream().map(EntityDto::from)` |
| Get int sum without boxing | `mapToInt` | `words.stream().mapToInt(String::length).sum()` |
| Get long sum from objects | `mapToLong` | `orders.stream().mapToLong(Order::amount).sum()` |
| Get double values | `mapToDouble` | `texts.stream().mapToDouble(Double::parseDouble)` |
| Drop elements not meeting condition | `filter` | `words.stream().filter(s -> !s.isEmpty())` |
| One input to many outputs | `flatMap` | `groups.stream().flatMap(List::stream)` |
| From primitive to String | `mapToObj` | `IntStream.range(1,3).mapToObj(String::valueOf)` |
| Take only first element after map | `findFirst` | `stream.map(f).findFirst()` |
| Convert results to List | `collect(toList())` | `stream.map(f).collect(toList())` |
| Update Collection in place | Do not use `Stream.map` as mutation API | Choose an appropriate Collection API |
| Record side effect per element | Explicit terminal, e.g., `forEach` | Do not rely on `map` while discarding output |

The classes `User`, `Order`, `EntityDto` and variable `stream` in the table are **illustrative names**; they are not built-in JDK APIs. The goal of the table is operation selection, not forming a standalone program.

## 21. Checklist Before Completing a `map` Pipeline

1. **Does one input produce exactly one output?** If not, consider `filter`/`flatMap`.
2. **What are types `T` and `R`?** Did the compiler infer them properly?
3. **Is the mapper allowed to return null?** If so, does downstream handle it?
4. **Can the mapper accept null?** If not, filter/validate before calling it.
5. **Are there checked exceptions?** If so, define a clear handling contract.
6. **Does the mapper mutate the source Collection?** Never let interference break traversal.
7. **Does the mapper depend on external mutable variables?** If so, consider redesigning to be stateless.
8. **Is `map` being misused for logging/auditing/counting side effects?** Move that work somewhere with a clear contract.
9. **Are `mapToInt`/`mapToLong`/`mapToDouble` needed?** Avoid unnecessary boxing.
10. **Does encounter order need to be preserved?** Check source and terminal, especially in parallel.
11. **Is the `map` stage placed before/after `filter`/`distinct` according to business logic?**
12. **Is an appropriate terminal used?** `collect`, `sum`, `reduce`, `findFirst`, etc.
13. **Can short-circuiting occur?** Do not assume every mapper runs.
14. **Must the code stay Java 8-compatible?** Do not use `record`/`Stream.toList`/`Optional.stream`/`mapMulti` if the source level does not support them.
15. **When building DTOs, are allowed fields controlled and defensive copies made where needed?**
16. **When parsing data fails, is an explicit error policy recorded rather than silently losing data?**
17. **Have empty inputs, nulls, malformed inputs, Unicode, large values, and source ordering been tested?**
18. **Have complex mapper helpers been unit tested separately?** This is usually easier than debugging a long lambda inside a pipeline.
19. **Is an already-consumed Stream being reused?** Create a new Stream when needed.
20. **If performance optimization is needed, has it been measured on real workloads?** Do not guess that parallelism or boxing is always the bottleneck.

## 22. Self-Check

1. Does `Stream.map` return a `List` or a `Stream`?
2. In `Stream<String>.map(String::length)`, what are `T` and `R`?
3. Why is `map` lazy and why does a terminal like `count` sometimes skip calling the mapper?
4. How does `map` differ from `filter` in changing the number of elements?
5. When calling `groups.stream().map(List::stream)`, is the result `Stream<T>` or `Stream<Stream<T>>`?
6. When should you choose `mapToInt` instead of `map`?
7. Is `map(String::trim).filter(notEmpty)` the same as `filter(notEmpty).map(String::trim)`?
8. Does `Stream.map` automatically drop null results? What will `findFirst` do if the selected element is null?
9. What happens when `map(Integer::valueOf)` encounters `"bad"` and when does it happen?
10. Why doesn't `Function.apply` allow checked exceptions to escape directly?
11. With `parallelStream` on an ordered List, does the mapper run in source order or does the resulting List preserve encounter order via the collector?
12. Why should you not use a shared `ArrayList.add` inside a parallel mapper?
13. How does `map(...).distinct()` differ from `distinct().map(...)` in duplicate criteria?
14. Does `Optional.map` treat null the same way as `Stream.map`?
15. Do `Stream.toList()` and `Optional.stream()` run on Java 8?
16. When is extracting a complex mapper into a separate method better than a long lambda?
17. In what roles do `Stream.map` and `java.util.Map<K,V>` differ?
18. If you create a DTO whose fields hold mutable collections, is the copy truly independent?

**Conclusion:** `Stream.map` is the standard tool for expressing a **one-element-to-one-value** transformation in a pipeline. It keeps code clear, can change types `T -> R`, and composes cleanly with `filter`, `distinct`, and terminal operations. However, `map` is **lazy**, does not mutate the source, does not drop elements on its own, does not handle errors or null automatically, and must not be used as a mandatory side-effect command. When working with arithmetic, choose primitive mappers where appropriate; when one input produces 0..N results, use `flatMap`. Pure, stateless, non-interfering mappers with explicit error policies are the foundation for correct pipelines on both sequential and parallel Streams.

## Official Reference Documentation

- Java SE 25 API, **`Stream.map`**, `mapToInt`, `mapToLong`, `mapToDouble`, `flatMap`, `count`, `findFirst`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html
- Java SE 25, **`java.util.stream` package summary** — laziness, stateless/non-interfering mappers, source, terminal, optimization: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html
- Java SE 25 API, **`Function`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Function.html
- Java SE 25 API, **`IntStream`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/IntStream.html
- Java SE 25 API, **`Collectors`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html
- Java SE 25 API, **`Optional`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html
