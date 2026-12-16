# Mapping (`map`) to Transform Elements and Preserve Structure

## 1. Starting from a Familiar Need: Transforming an Entire List

A retail system stores the prices of three items in cents:

```java
import java.util.List;

List<Long> prices = List.of(
    1_200L, 2_500L, 900L
);
```

The UI wants to display those amounts as strings. Here is how to write it in Java 17:

```java
List<String> labels = prices.stream()
    .map(cents -> cents + " cents")
    .toList();

// ["1200 cents", "2500 cents", "900 cents"]
```

Here, `map` does not change the fact that **there are three positions** in the list. It only replaces **the value at each position** with the result of a transformation:

```text
Input List<Long>                 Output List<String>

index 0 ── 1200 ── format ─────► "1200 cents" ── index 0
index 1 ── 2500 ── format ─────► "2500 cents" ── index 1
index 2 ─── 900 ── format ─────►  "900 cents" ── index 2
```

That is the most important intuition:

> **Map applies the same transformation to each element, placing the result at the same logical position, rather than filtering out elements, flattening structure, or reducing into a single value.**

This lesson belongs to the **Collection Transformations** chapter of the **FUNCTIONAL_PROGRAMMING** module. The module builds functional programming thinking from pure functions, immutable data, higher-order functions, composition, recursion, and lazy evaluation, while also helping reason about side effects, Functor/Monad concepts, and trade-offs in software design.

We use **Java 17**, especially `Stream.map`, `Optional.map`, and domain data types modeled with `record`. The phrase "preserving structure" will be stated precisely, because a Java container does not necessarily follow the exact same rules as every other container.

### Learning Outcomes

After this lesson, learners can:

1. Express the mapping operation using `A → B` and `List<A> → List<B>` notation.
2. Distinguish between the **mapper**, the **element source**, the **result container**, and the **evaluation time**.
3. Use `Stream.map` with lambdas, method references, and named `Function` values.
4. Explain why `map` preserves element count and encounter order in an ordered `List` pipeline.
5. Distinguish `map` from `filter`, `flatMap`, `distinct`, `sorted`, and `reduce`.
6. Understand `Optional.map` with absence semantics and the special rule when the mapper returns `null`.
7. Recognize the difference between **mathematical map** and concrete `Stream`/`Optional` `map` calls.
8. State and verify the two Functor laws: identity and composition.
9. Predict `Stream.map` behavior when a pipeline is lazy, or when a terminal operation short-circuits or elides the mapper.
10. Process nested data without accidentally altering its structure.
11. Protect immutability, null policy, ordering, numeric data, and error contracts.
12. Write Java 17 programs, JUnit 5 tests, property/metamorphic tests, and evaluate performance trade-offs.

## 2. What Is `map` in the Language Model?

A regular function:

```text
f : A → B
```

takes a value of type `A` and returns a value of type `B`.

`map` "lifts" `f` to work with values inside a context containing multiple elements:

```text
map(f) : List<A> → List<B>
```

If the input list is:

```text
[a₁, a₂, a₃]
```

then the result is:

```text
[f(a₁), f(a₂), f(a₃)]
```

No elements are dropped or inserted **by the definition of pure List mapping**.

### 2.1. Worked Example by Hand

Given:

```text
f(x) = 2 × x

xs = [1, 4, 4, 7]
```

When mapped:

```text
map(f, xs)
    = [2, 8, 8, 14]
```

There are four input elements and four output elements. Two `4`s at different positions still yield two `8`s at their corresponding positions. **Map does not automatically deduplicate values.**

### 2.2. Transformations Do Not Need to Keep the Same Element Type

```text
String → Integer
Order  → Quote
User   → DisplayName
Money  → String
```

`map` preserves the container structure; it does not require `A` to be the same type as `B`.

### 2.3. Map Is a Higher-Order Function

`map` takes another **function** (`f`) as a parameter; therefore, `map` is a *higher-order function*. It separates two responsibilities:

- **How to transform a single element**: described by `f`.
- **How to traverse and preserve the element-holding context**: handled by `List`/`Stream`/`Optional` or the corresponding container.

## 3. How Precise Is "Preserving Structure"?

The phrase "preserving structure" here refers to the **logical shape of the container under `map`**, not a guarantee about every detail of Java objects:

| Context | Typically Preserved When Mapping | What Can Change |
| --- | --- | --- |
| Ordered list | Element count, positions, encounter order | Element types/values |
| Present `Optional` | One present value slot, if mapper is non-null | Type/value |
| `Optional.empty()` | Remains empty | Mapper is not called |
| Ordered stream | Encounter order in a valid pipeline | Element type; evaluation timing |
| Unordered stream | Element count, since `map` does not filter | No guaranteed order |
| Nested list | Number of groups and elements per group if mapped per level | Value of each cell |
| Well-behaved tree/ADT | Branch/node shape per container definition | Contained values |

`map` does **not** guarantee:

- Keeping the same `List`/`Stream`/`Optional` instance.
- Keeping reference identity of individual elements.
- Returning a mutable `List` or a specific implementation like `ArrayList`.
- That every callback necessarily runs once when using a lazy Java `Stream`.
- That every value succeeds if the mapper can throw an exception.
- Non-null output elements if the mapper has no non-null contract.

### 3.1. "Structure" Is a Type-Specific Concept

For `List`, we talk about **positions and element count**.

For `Optional`, we talk about **having one value or no value**; however, Java's `Optional` has an important exception when the mapper returns `null`.

For a tree type, we talk about **branch/node structure** if the tree's `map` is designed properly. One cannot blindly carry over "preserves `List` order" to an unordered container.

## 4. Distinguishing `map` from Java's `Map<K, V>` Type

Java has the interface:

```java
java.util.Map<K, V>
```

for storing key–value pairs. This is not the same concept as the `map(f)` operation in functional programming.

```java
Map<String, Integer> stockBySku =
    Map.of("A", 3, "B", 5);
```

The name `Map` describes a **lookup table mapping keys to values**, whereas the `Stream.map` method describes **transforming each element of a sequence**.

Streams can be used to transform entries of a `Map<K, V>`, but that is a different problem requiring policies for keys, ordering, duplicate keys, and target collections. This lesson revisits that case in the applications section.

## 5. Java 17: Imperative Version vs. `map` Version

Let us convert a list of SKUs into normalized strings.

### 5.1. Using a Loop

```java
List<String> raw = List.of(
    " a-1 ", " b-2 ", " c-3 "
);

List<String> normalized =
    new ArrayList<>();

for (String sku : raw) {
    normalized.add(
        sku.strip().toUpperCase(Locale.ROOT)
    );
}
```

The data is transformed correctly and the loop is clear. However, it mixes several concerns at once:

- Iterating over elements.
- Creating the result container.
- Calling the transformation.
- Adding elements.

### 5.2. Using `Stream.map`

```java
List<String> normalized = raw.stream()
    .map(String::strip)
    .map(s -> s.toUpperCase(Locale.ROOT))
    .toList();
```

Here:

- `raw.stream()` creates the processing source.
- `map(String::strip)` describes the first transformation step.
- `map(...)` describes the second step.
- `toList()` is the terminal operation that produces the result `List`.

The two map steps can be composed:

```java
Function<String, String> normalize =
    ((Function<String, String>) String::strip)
        .andThen(s ->
            s.toUpperCase(Locale.ROOT)
        );

List<String> result = raw.stream()
    .map(normalize)
    .toList();
```

### 5.3. Loops Are Not "Non-Functional" by Default

A loop using a **local** mutable accumulator that does not mutate inputs and does not leak state can still implement a pure transformation at the API level.

The difference with `map` is that it directly expresses the intent of **transforming each element**, clarifying the relationship between data and the transformation function. Choose it when it makes code easier to reason about, not out of a dogma that "loops are forbidden."

## 6. Lambdas and Method References Are Just Two Ways to Supply a Mapper

```java
List<String> names = List.of(
    "Lan", "Minh", "An"
);

List<Integer> lengths = names.stream()
    .map(name -> name.length())
    .toList();
```

Same meaning:

```java
List<Integer> lengths = names.stream()
    .map(String::length)
    .toList();
```

### 6.1. A Mapper Can Be Named

```java
Function<String, Integer> measureLength =
    String::length;

List<Integer> lengths = names.stream()
    .map(measureLength)
    .toList();
```

Naming is useful when the mapper:

- Is used across multiple pipelines.
- Has business meaning that should be made explicit.
- Needs independent unit tests.
- Has multiple steps suited for composition.
- Has explicit configuration policies, such as locale, precision, or timezone.

### 6.2. A Short Lambda Is Not Always Better Than a Named Method

```java
.map(order -> {
    // Dozens of lines checking multiple branches,
    // querying DB and updating state...
})
```

If a mapper contains an entire complex workflow, extract the **single-value transformation** into an independently tested function, and push I/O to clear boundaries. `map` does not magically make a long block of code easy to understand just because it sits inside a pipeline.

## 7. Mapper Type: From `A` to `B`

In Java:

```java
Function<A, B>
```

has the method:

```java
B apply(A value);
```

Example:

```java
Function<String, Integer> length =
    String::length;

Function<Integer, String> label =
    n -> "length=" + n;
```

With a `List<String>`:

```java
List<Integer> lengths = names.stream()
    .map(length)
    .toList();
```

With the same source:

```java
List<String> labels = names.stream()
    .map(length.andThen(label))
    .toList();
```

### 7.1. Reading Types Left to Right

```text
String          → Integer         → String
"Java"             4              "length=4"
     length.apply      label.apply
```

Steps must connect with matching types. If `length` returns `Integer` while the next mapper expects `Product`, the compiler cannot invent a nonsensical business conversion.

### 7.2. Do Not Use `Function<Object, Object>` to Bypass Generics

A pipeline using unchecked casts pushes errors to runtime and forfeits the benefits of type checking. Keeping types intact at each step lets Java prevent many invalid compositions before execution.

## 8. Why Does `Stream.map`'s Signature Use Wildcards?

Conceptually, `Stream<A>` can map with a function taking `A` and returning `B`:

```text
map : Stream<A> × (A → B) → Stream<B>
```

In the Java API:

```java
<R> Stream<R> map(
    Function<? super T, ? extends R> mapper
)
```

Read this as:

- `? super T`: the mapper can accept **`T` or a suitable supertype** of `T`.
- `? extends R`: the mapper can return **`R` or a suitable subtype** of `R`.

Example:

```java
Function<Object, String> describe =
    Object::toString;

List<String> labels =
    List.of(1, 2, 3).stream()
        .map(describe)
        .toList();
```

The mapper accepts `Object`, so it can also accept the `Integer` elements of the `Stream`.

### 8.1. Generic Variance Makes the API Flexible, Not Necessarily Semantically Valid

A `Function<Object, String>` could cast `Object` to an incompatible class internally. The compiler checks the **declared type contract**, does not prove hidden preconditions, and does not prevent implementations with side effects.

## 9. Cardinality: How Many Elements Go In and Come Out?

In ideal `map` on a `List`:

```text
length(map(f, xs)) = length(xs)
```

Example:

```java
List<Integer> source =
    List.of(1, 1, 2, 3);

List<Integer> mapped = source.stream()
    .map(n -> n * 10)
    .toList();

// source.size() == 4
// mapped.size() == 4
// mapped == [10, 10, 20, 30]
```

### 9.1. Map Does Not Deduplicate

Two identical inputs produce two outputs at two distinct positions. Even if the mapper collapses many values into one label:

```java
List<String> labels = List.of(1, 2, 3, 4)
    .stream()
    .map(n -> n % 2 == 0 ? "even" : "odd")
    .toList();

// ["odd", "even", "odd", "even"]
```

there are still four elements.

### 9.2. Map Does Not Expand Element Count

If the mapper returns a `List`:

```java
List<List<Integer>> pairs = List.of(1, 2, 3)
    .stream()
    .map(n -> List.of(n, -n))
    .toList();
```

the result has **three sublists**, each containing two numbers. The outer container does not become a list of six numbers. Flattening requires `flatMap`.

### 9.3. The Statement Has Preconditions

If the mapper throws an exception or the pipeline is canceled/short-circuited, there is no "complete result List" to assert equal size on. Cardinality preservation applies to **transformations completing normally** under the proper `List`/`Stream` `map` contract.

## 10. Ordering: `map` Does Not Reorder Elements on Its Own

With a source having encounter order:

```java
List<String> input = List.of(
    "C", "A", "B"
);

List<String> output = input.stream()
    .map(String::toLowerCase)
    .toList();

// ["c", "a", "b"]
```

Elements stay at their corresponding positions. `map` does not do the job of `sorted`.

### 10.1. Do Not Confuse Logical Order with Callback Execution Order

A parallel `Stream` may invoke the mapper on elements in a non-linear execution schedule. With an ordered source and the `toList` terminal collector, **result order** is preserved according to encounter order, but **the order or thread of callback invocations** should not be relied upon as a contract.

### 10.2. Unordered Sources

A `HashSet` does not guarantee iteration order like a `List`. Mapping over its `Stream` does not invent a reliable "initial order":

```java
Set<String> codes =
    Set.of("A", "B", "C");

List<String> result = codes.stream()
    .map(String::toLowerCase)
    .toList();
```

The result contains the three corresponding labels, but **do not write tests assuming it must be `["a", "b", "c"]`** when the source has no guaranteed encounter order.

## 11. Input Immutability: `map` Should Not Mutate the Source

Example:

```java
List<Integer> source =
    new ArrayList<>(List.of(1, 2, 3));

List<Integer> mapped = source.stream()
    .map(n -> n + 1)
    .toList();

// source is still [1, 2, 3].
// mapped is [2, 3, 4].
```

`Stream.map` itself does not call `source.set` or `source.add`. However, a user-supplied mapper can still mutate external objects:

```java
List<Order> orders = ...;

List<Order> mapped = orders.stream()
    .map(order -> {
        order.setStatus("PROCESSED");
        return order;
    })
    .toList();
```

The snippet above **has a side effect**: it mutates the referenced `Order` objects. `map` does not make data immutable just because the method has a functional name.

### 11.1. Safer Design with Value Objects

```java
record Order(String id, String status) {}

List<Order> processed = orders.stream()
    .map(order -> new Order(
        order.id(),
        "PROCESSED"
    ))
    .toList();
```

The old `Order` remains intact. Change is expressed through a **new value**, making reasoning and testing easier.

### 11.2. Records Do Not Deep-Freeze Mutable Components

If a record holds a `List<MutableItem>`, only the component reference is `final`. To create a snapshot, you must copy the structure and protect mutable elements per contract. Safe `map` requires attention to **ownership and aliasing**.

## 12. Java Streams Are Lazy: `map` Does Not Necessarily Run When Declared

```java
Stream<String> pipeline = List.of(
    "a", "b", "c"
).stream().map(value -> {
    System.out.println("transform " + value);
    return value.toUpperCase(Locale.ROOT);
});
```

At the time `pipeline` is constructed, the callback **does not need to be called yet**. `map` is an **intermediate operation**.

When adding a terminal operation:

```java
List<String> result = pipeline.toList();
```

elements are processed to build the output `List`, and the callback can print logs for them.

### 12.1. A Stream Is Single-Use

```java
Stream<String> pipeline = source.stream()
    .map(String::strip);

List<String> once = pipeline.toList();

// Do not call pipeline.count() on an
// already consumed Stream.
```

If you need to run it again, create a new `Stream` from a stable source or materialize the result into an appropriate collection.

### 12.2. Functions and Streams Have Different Lifecycles

The same mapper can be reused:

```java
Function<String, String> normalize =
    String::strip;

List<String> a = source.stream()
    .map(normalize)
    .toList();

List<String> b = source.stream()
    .map(normalize)
    .toList();
```

A mapper is a reusable behavior value; each `Stream` is single-use. Running twice does not automatically perform memoization.

## 13. Caution: A Terminal Operation Might Not Call the Mapper

This is an important detail of Java Streams.

```java
long count = List.of("A", "B", "C")
    .stream()
    .map(s -> {
        System.out.println("mapped " + s);
        return s.toLowerCase(Locale.ROOT);
    })
    .count();
```

For a sized source and cardinality-preserving operations, `count()` **can determine the result without traversing elements or invoking the mapper**, according to `Stream` optimization capabilities.

That is one reason never to use `map` to **guarantee execution of side effects** such as sending emails, writing audit logs, or charging payments.

### 13.1. Size Preservation Does Not Mean the Callback Runs Exactly `n` Times

- In the `List` model, `map` produces one output per position.
- In the Java `Stream` runtime, a terminal like `count` may **not need to materialize outputs**, so the mapper may be skipped.
- With `findFirst`, `anyMatch`, or `limit`, only a subset of elements may need processing.
- When an exception occurs, the pipeline may stop before running to completion.

What is guaranteed is the **result and Stream contract**, not the callback invocation count when misusing a mapper for side effects.

## 14. `Stream.toList()` in Java 17

`Stream.toList()`, available since Java 16, works in Java 17:

```java
List<String> cleaned = words.stream()
    .map(String::strip)
    .toList();
```

Key characteristics:

- Returns a **List that does not allow structural modification through the API**.
- Promises no specific implementation class.
- Preserves the `Stream`'s encounter order when the source is ordered.
- Does not automatically provide deep immutability for elements.
- Should not be relied upon for object identity or serialization of the returned `List`.

```java
// Throws UnsupportedOperationException:
cleaned.add("extra");
```

### 14.1. Compared to `Collectors.toList()`

```java
List<String> a = words.stream()
    .map(String::strip)
    .toList();

List<String> b = words.stream()
    .map(String::strip)
    .collect(Collectors.toList());
```

Do not confuse them:

- `Stream.toList()`: unmodifiable `List` by contract.
- `Collectors.toList()`: makes **no guarantee** on implementation, mutability, serializability, or thread safety.
- To explicitly get a mutable `ArrayList`: use `Collectors.toCollection(ArrayList::new)`.

```java
List<String> mutable = words.stream()
    .map(String::strip)
    .collect(
        Collectors.toCollection(ArrayList::new)
    );
```

Do not check the returned `List` implementation using `instanceof ArrayList` to infer `toList()`'s contract.

### 14.2. Unmodifiable Does Not Mean Deeply Immutable

If the `List` elements are mutable objects, callers can still mutate those objects via aliases. Data modeling and defensive copy boundaries still apply.

## 15. Mapping Over `Optional`: A Structure with 0 or 1 Value

`Optional<T>` is a context different from `List`:

```java
Optional<String> name =
    Optional.of(" Lan ");

Optional<Integer> length =
    name.map(String::strip)
        .map(String::length);

// Optional containing 3.
```

If the input is empty:

```java
Optional<String> none = Optional.empty();

Optional<Integer> noLength =
    none.map(String::length);

// remains empty.
```

`Optional.map` applies the mapper only when a value is present.

### 15.1. Truth Table

| Input `Optional` | Mapper | Resulting `Optional` |
| --- | --- | --- |
| `Optional.empty()` | Not called | `Optional.empty()` |
| `Optional.of("hi")` | `String::length` | `Optional.of(2)` |
| `Optional.of("hi")` | `x -> x + "!"` | `Optional.of("hi!")` |
| `Optional.of("hi")` | `x -> null` | `Optional.empty()` |

The last row is crucial: in Java, `Optional.map` treats the result as nullable and converts a **null mapper result** into empty. Therefore, the claim "`map` always preserves presence" holds only when the mapper **does not return `null`** by contract.

### 15.2. `null` Is Not a Contained Element in `Optional`

`Optional.of(null)` throws `NullPointerException`. An `Optional` reference variable can still be `null` in Java 17; doing so violates the contract if a method promises always to return an `Optional` instance.

### 15.3. Do Not Confuse Missing Values with Execution Errors

`Optional.empty()` carries no failure cause. When invalid parsing needs to report `InvalidNumber`, use `Result` or a sum type with an error code instead of silently returning empty.

## 16. `map` vs. `filter`: Transform or Select Elements?

`map` returns a new value for each element:

```java
List<Integer> mapped = List.of(1, 2, 3, 4)
    .stream()
    .map(n -> n * 10)
    .toList();

// [10, 20, 30, 40]
```

`filter` keeps only elements matching a predicate:

```java
List<Integer> filtered = List.of(1, 2, 3, 4)
    .stream()
    .filter(n -> n % 2 == 0)
    .toList();

// [2, 4]
```

When chained:

```java
List<Integer> result = List.of(1, 2, 3, 4)
    .stream()
    .filter(n -> n % 2 == 0)
    .map(n -> n * 10)
    .toList();

// [20, 40]
```

### 16.1. Order of `filter` and `map` Can Change the Result

```java
List<Integer> a = values.stream()
    .filter(n -> n > 0)
    .map(n -> n * 2)
    .toList();
```

Do not arbitrarily rewrite this to:

```java
List<Integer> b = values.stream()
    .map(n -> n * 2)
    .filter(n -> n > 0)
    .toList();
```

If the data contains values near `int` boundaries, multiplication can overflow and flip the comparison result. If the mapper has no inverse or the predicate is not translated properly, the two pipelines can also differ even without overflow.

**Rely on explicit laws and preconditions** rather than assuming `filter` and `map` commute.

## 17. `map` vs. `flatMap`: Keep Nested Layers or Not?

For each integer, produce two values:

```java
Function<Integer, List<Integer>> neighbors =
    n -> List.of(n, n + 1);
```

With `map`:

```java
List<List<Integer>> nested = List.of(1, 3)
    .stream()
    .map(neighbors)
    .toList();

// [[1, 2], [3, 4]]
```

With `flatMap`:

```java
List<Integer> flattened = List.of(1, 3)
    .stream()
    .flatMap(n -> neighbors.apply(n).stream())
    .toList();

// [1, 2, 3, 4]
```

**Difference:**

```text
map:
    A → List<B>
    List<A> → List<List<B>>

flatMap:
    A → Stream<B>
    Stream<A> → Stream<B>
```

`flatMap` both generates sub-elements and **flattens one Stream layer**. Output cardinality can be smaller than, equal to, or greater than input cardinality depending on the mapper.

### 17.1. Do Not Use `flatMap` When Groups Must Be Preserved

An order has multiple lines, and each line has multiple taxes/discounts: sometimes you need to keep **each order with its own list of results**. Use `List` `map` at the appropriate level. Only use `flatMap` when the domain wants a single combined sequence.

## 18. `map` vs. `distinct`, `sorted`, and `reduce`

`distinct` changes count by equality:

```java
List<Integer> values = List.of(1, 1, 2);

List<Integer> dedup = values.stream()
    .distinct()
    .toList();

// [1, 2]
```

`sorted` changes order:

```java
List<Integer> ordered = List.of(3, 1, 2)
    .stream()
    .sorted()
    .toList();

// [1, 2, 3]
```

`reduce` combines elements into one result:

```java
int sum = List.of(1, 2, 3)
    .stream()
    .reduce(0, Integer::sum);

// 6
```

Quick table:

| Operation | Goal | Output Shape |
| --- | --- | --- |
| `map` | Transform each element | Same number of positions when fully materialized |
| `filter` | Keep elements satisfying a predicate | 0..n elements |
| `flatMap` | Transform and flatten | 0..n..m elements |
| `distinct` | Deduplicate by equality | At most input count |
| `sorted` | Sort | Count preserved, order changed |
| `reduce` | Aggregate values | Single result, with/without identity |
| `collect` | Collect/aggregate | Determined by collector; can build maps/groups |

`map` is a **per-element value-shape transformation**, not a replacement for all collection operations.

## 19. Mapping Nested Data: Preserving Both Layers

Suppose a matrix is represented as a `List` of rows:

```java
List<List<Integer>> matrix = List.of(
    List.of(1, 2),
    List.of(3),
    List.of(4, 5, 6)
);
```

To increment every number by one:

```java
List<List<Integer>> increased = matrix.stream()
    .map(row -> row.stream()
        .map(n -> n + 1)
        .toList()
    )
    .toList();
```

Result:

```text
[
  [2, 3],
  [4],
  [5, 6, 7]
]
```

Preserved:

- Three rows.
- Element count per row: 2, 1, 3.
- Row order.
- Element order within each row.

### 19.1. To Combine All Numbers, Use `flatMap`

```java
List<Integer> allNumbers = matrix.stream()
    .flatMap(List::stream)
    .toList();

// [1, 2, 3, 4, 5, 6]
```

That is a result with **a different meaning**: you no longer know which number belonged to which row unless you store metadata.

### 19.2. Outer `map` and Inner `map` Are Not the Same

```java
List<Integer> sizes = matrix.stream()
    .map(List::size)
    .toList();

// [2, 1, 3]
```

In this example, the outer `map` turns **each row into a count**, rather than transforming each cell. "Element" is always defined relative to the **container currently being mapped**, not every nested layer by default.

## 20. Mapping to Primitive Streams to Avoid Boxing When Appropriate

When an integer result is needed:

```java
int totalLength = names.stream()
    .mapToInt(String::length)
    .sum();
```

`mapToInt` turns `Stream<String>` into `IntStream`; `sum` adds primitive `int` values.

```java
long totalCents = lines.stream()
    .mapToLong(line -> line.priceCents())
    .sum();
```

### 20.1. Do Not Confuse Boxing Optimization with Exact Arithmetic

`IntStream.sum` and `LongStream.sum` use primitive addition that can silently overflow under Java semantics. If money/totals require overflow detection:

```java
long total = lines.stream()
    .mapToLong(Line::priceCents)
    .reduce(0L, Math::addExact);
```

`Math.addExact` throws `ArithmeticException` when the sum cannot be represented. That is an explicit policy, unlike silent wraparound.

### 20.2. Choose Primitive Streams Based on Actual Output Semantics

`mapToInt` fits when the mapper returns `int` and the pipeline needs primitive operations. If the output is a domain-meaningful `record`/`Result`, do not force everything into primitive numbers just to reduce boxing at the expense of the contract.

## 21. `map` and `null`: Define the Scope Clearly

`Stream.map` can take a mapper that returns `null`:

```java
List<String> values = Stream.of("A", "B")
    .map(s -> s.equals("A") ? null : s)
    .toList();
```

In Java 17, the result can contain `null` because `Stream.toList()` does not perform non-null validation like `List.copyOf`. However, a `null` element will often cause downstream stages such as `String::length` to throw `NullPointerException`.

### 21.1. Do Not Silently Treat `null` as "Filter Element Out"

```java
List<String> mapped = source.stream()
    .map(this::convert)
    .toList();
```

If `convert` returns `null`, `map` **still produces an output slot** when fully materialized. Do not treat `null` as "skip value." To intentionally drop `null` outputs:

```java
List<String> nonNull = source.stream()
    .map(this::convert)
    .filter(Objects::nonNull)
    .toList();
```

But that is **map + filter**, which no longer preserves cardinality. If `null` represents a **conversion error**, model the error instead of filtering it out to hide missing data.

### 21.2. `List.copyOf` Rejects `null`

```java
List<String> source = new ArrayList<>();
source.add(null);

// Throws NullPointerException:
List.copyOf(source);
```

For domains requiring non-null values, validate at boundaries or use typed results. Do not assume every immutable collection factory shares the same null policy.

## 22. A Mapper Can Change Reference Identity

A `map` that creates value-object copies:

```java
record User(String name) {}

List<User> copies = users.stream()
    .map(user -> new User(user.name()))
    .toList();
```

Each new `User` has the same `name` content as the old `User`, but is typically a **different object by reference identity**. This is still a valid `map` that preserves positions. `map` does not promise:

```text
mapped.get(i) == source.get(i)
```

Only the mapper's contract determines whether the same object or a new object is returned.

### 22.1. Mapping with `Function.identity()`

```java
List<User> sameElements = users.stream()
    .map(Function.identity())
    .toList();
```

Each output element is the same reference as its corresponding input, but the **resulting `List`** is a distinct container from the API perspective and need not share object identity with the source. The identity law in the `List` model refers to **equivalent content/shape**, not reusing the same Java container instance.

### 22.2. Equal Values with Different External State

If a mapper copies a mutable object via a shallow copy, nested mutable contents can still be shared. Define equality, ownership, and deep copy semantics at the domain layer.

## 23. Functor Identity Law: Mapping with the Identity Function

An ideal `map` over context `F` obeys the law:

```text
map(identity, xs) = xs
```

Where `identity(x) = x`.

For `List`:

```java
List<String> source =
    List.of("A", "B", "B");

List<String> result = source.stream()
    .map(Function.identity())
    .toList();

assert source.equals(result);
```

The result preserves the exact content across all three positions.

### 23.1. "Equal" in What Sense?

This law refers to **structure and value content**, not that the resulting `List` must be the **same object**. In Java, `Stream.toList()` even changes the structural modification contract compared to a mutable source `ArrayList`:

```java
List<String> source =
    new ArrayList<>(List.of("A"));

List<String> result = source.stream()
    .map(Function.identity())
    .toList();

source.equals(result); // true

// source can still be mutated via add,
// while result from Stream.toList() is unmodifiable.
```

Evaluate Functor laws at the level of **values inside the container**, not necessarily every detail of identity, mutability, or representation.

### 23.2. Identity Does Not Mean Copying Elements

`Function.identity()` returns the **exact input reference** for reference types. If elements are mutable, `map(identity)` does not prevent aliasing. When intentional copying is needed, use a mapper that constructs a new value object and define the copy depth.

## 24. Functor Composition Law: Two Maps Equal One Composed Map

Given:

```text
f : A → B
g : B → C
```

Law:

```text
map(g, map(f, xs))
    =
map(g ∘ f, xs)
```

In Java:

```java
Function<String, String> normalize =
    String::strip;

Function<String, Integer> measure =
    String::length;

List<Integer> twoMaps = names.stream()
    .map(normalize)
    .map(measure)
    .toList();

List<Integer> composed = names.stream()
    .map(normalize.andThen(measure))
    .toList();

assert twoMaps.equals(composed);
```

Diagram:

```text
[A, A, A]
   │
   │ map(f)
   ▼
[B, B, B]
   │
   │ map(g)
   ▼
[C, C, C]

Equivalent by value:

[A, A, A]
   │
   │ map(g ∘ f)
   ▼
[C, C, C]
```

### 24.1. Why Is the Proof Straightforward?

At position `i`:

```text
map(g, map(f, xs))[i]
    = g(f(xs[i]))

map(g ∘ f, xs)[i]
    = (g ∘ f)(xs[i])
    = g(f(xs[i]))
```

Both sides apply the same composed function to the same element. Conditions: mappers are pure, deterministic, and return valid results for every element in the declared domain.

### 24.2. Limitation Regarding `null`

For Java's `Optional.map`, if `f` returns `null`:

```text
Optional.of(x).map(f).map(g)
    → Optional.empty()
```

whereas:

```text
Optional.of(x).map(f.andThen(g))
```

may invoke `g(null)` and throw an exception or return a value. Therefore, the composition law for `Optional` requires mappers with **proper non-null results** or an abstraction with consistent null handling. Do not treat Functor theory as a proof for arbitrary Java callbacks.

### 24.3. Limitation Regarding Side Effects

With `Stream`, two pipelines can differ in wrapper creation, callback timing, or optimization opportunities if mappers have side effects and special terminals are used. Algebraic laws assert **value equivalence in an appropriate model**; they do not treat logging or mutation as invisible.

## 25. `map` and the Functor Pattern

Conceptually, a **Functor** is a context/container type `F<A>` paired with a mapping operation of the form:

```text
map_F :
    (A → B) → (F<A> → F<B>)
```

and two laws:

```text
map_F(id) = id

map_F(g ∘ f) =
    map_F(g) ∘ map_F(f)
```

These two laws ensure `map` **respects the structure of transformations** without arbitrarily adding, removing, or altering the meaning of the context.

### 25.1. Examples of Contexts

- `List<A>`: multiple ordered positions.
- `Optional<A>`: one value or none.
- `Tree<A>`: a tree shape with branches/nodes holding `A`, if given a law-abiding `map` function.
- `Result<A, E>`: success holding `A` or error `E`, where `map` transforms only the success branch.

Not every Java type with a `map` method is automatically a law-abiding Functor for every mapper. You must check **signatures**, **semantics**, and **both laws**.

### 25.2. Why Know the Laws?

Thanks to the composition law, two pure `map` steps can be merged into one to simplify code or reuse mappers. Thanks to the identity law, an optional "no-op" transformation step can keep a pipeline well-typed without changing values.

### 25.3. Do Not Confuse `map` with Monad

`map` applies `A → B` inside a context. `flatMap` chains `A → F<B>` and typically **flattens one layer of context**. Functor and Monad are related but not identical; having `map` does not mean a type automatically has a law-abiding Monad `flatMap`.

## 26. A Small Example of `Result.map`

Suppose we process a computation that may fail:

```text
Result<A, E> = Ok(A) | Err(E)
```

A reasonable `map` operation:

```text
Ok(a).map(f)  = Ok(f(a))
Err(e).map(f) = Err(e)
```

Given:

```java
Result<Quantity, Error> parsed =
    parseQuantity(raw);
```

we can write:

```java
Result<Integer, Error> doubled =
    parsed.map(q -> q.value() * 2);
```

If parsing fails, the callback does not run and the error is preserved. If parsing succeeds, only the value inside `Ok` is transformed.

### 26.1. Why Not Return `null` to Signal Failure?

If a mapper returns `null` and `Result` lacks an explicit contract, the invariant "`Ok` always holds a value" can break. A well-designed `Result` implementation must specify its null policy; for example, a custom design might **forbid `Ok(null)`** and throw when a mapper violates it, rather than silently turning `null` into an arbitrary error code.

### 26.2. `map` Does Not Replace Error Handling

If `parseQuantity` returns `Err(InvalidInput)`, `map(q -> ...)` does not recover from the error. Recovery, error mapping, or fallback are separate operations with their own contracts.

## 27. When Each Element Can Fail: `map` with a Result Type

Given three strings:

```java
List<String> raw =
    List.of("12", "oops", "30");
```

If we want to **preserve every input's position** and record the parse outcome of each element:

```text
[
  Ok(12),
  Err(InvalidInteger),
  Ok(30)
]
```

The fitting structure is:

```text
List<String>
    ── map(parse)
List<Result<Integer, ParseError>>
```

### 27.1. Do Not Filter Out Errors and Claim Structure Is Preserved

```java
List<Integer> values = raw.stream()
    .map(this::parseMaybe)
    .flatMap(Optional::stream)
    .toList();
```

If `parseMaybe("oops")` returns empty, the resulting list has only `[12, 30]`. That is a **drop failed inputs** policy, losing positions and failure causes.

If the domain needs to reconcile each imported row with its own error, retain `Result` or both index/row ID.

### 27.2. When Whole-Batch Fail-Fast Is Desired

Use `sequence` to convert:

```text
List<Result<A, E>>
    → Result<List<A>, E>
```

under a stop-at-first-error policy. However, that is a **separate context-combining step**, not `map` itself.

### 27.3. When Accumulating All Errors Is Desired

Use a `Validation` type holding multiple positioned errors:

```text
Validation<List<A>, List<RowError>>
```

to retain all independent errors. Clearly distinguish between **per-row outcomes**, **stop on first error**, and **collect all errors**.

## 28. Why `map` Is Not Necessarily a Copy Operation

In Java:

```java
List<User> result = users.stream()
    .map(Function.identity())
    .toList();
```

`map` creates a new `List` per the processing contract, but does not deep-copy each `User`.

When writing:

```java
.map(user -> new User(user.name()))
```

a new `User` can be created, while the `String` content can be safely shared because `String` is immutable.

### 28.1. Snapshot Semantics

If a caller has an `ArrayList` and later mutates its structure, the `List` materialized by `toList()` does not change size along with the source `ArrayList`. However, if internal elements are mutable and get modified, values can change. Separating **structural snapshot** from **content snapshot** is essential.

### 28.2. Processing Order and Thread Safety Are Separate Concerns

A copying mapper might still read a mutable object while another thread modifies it, yielding an inconsistent snapshot. Choose appropriate boundaries and synchronization mechanisms for concurrent data.

## 29. Mapping Over `Map<K, V>`: Transforming Values by Key

Although `java.util.Map` lacks a `map` method like `Stream`, we can still transform each value:

```java
Map<String, Integer> stock = Map.of(
    "A", 3,
    "B", 5
);

Map<String, String> labels =
    stock.entrySet().stream()
        .collect(Collectors.toMap(
            Map.Entry::getKey,
            entry -> entry.getValue() + " items"
        ));
```

Here:

- Entry count does not change.
- The key set is preserved because the mapper does not change keys.
- Values change from `Integer` to `String`.
- Do not infer iteration order of the resulting `Map` if the API does not guarantee it.

### 29.1. Specialized Helper Preserving Keys and Source Order

```java
static <K, V, R> Map<K, R> mapValues(
    Map<K, V> source,
    Function<? super V, ? extends R> f
) {
    Objects.requireNonNull(source, "source");
    Objects.requireNonNull(f, "f");

    Map<K, R> output = new LinkedHashMap<>();

    source.forEach((key, value) ->
        output.put(
            key,
            Objects.requireNonNull(
                f.apply(value),
                "mapped value"
            )
        )
    );

    return Collections.unmodifiableMap(output);
}
```

With a `LinkedHashMap` input, iteration follows its iteration order; the new `LinkedHashMap` uses insertion order. `Collections.unmodifiableMap` blocks mutation only **through the wrapper**; it does not make mutable values inside deeply immutable. In this code, `output` is created locally and does not escape through another mutable reference, so its structure remains stable absent abnormal external interference.

### 29.2. Changing Keys Can Cause Collisions

If keys are transformed:

```text
"abc" → "ABC"
"ABC" → "ABC"
```

two distinct keys become the same key. Building the new `Map` requires a **collision policy** (fail, merge, keep first/last); otherwise an entry is lost or an exception is thrown.

`Collectors.toMap` throws `IllegalStateException` by default on duplicate keys after transformation. Do not silently merge keys and claim "`map` always preserves entry count" when **transforming keys**.

## 30. Mapping Arrays: No `List.map` Method, Yet Direct Support

Java arrays have fixed length:

```java
int[] source = {1, 2, 3};
int[] doubled = Arrays.stream(source)
    .map(n -> n * 2)
    .toArray();

// [2, 4, 6]
```

`IntStream.map` over a primitive array performs element-wise integer transformation. The result is a **new array** when using `toArray`.

### 30.1. Object Data

```java
String[] source = {"a", "b"};

String[] upper = Arrays.stream(source)
    .map(s -> s.toUpperCase(Locale.ROOT))
    .toArray(String[]::new);
```

### 30.2. Arrays Are Mutable

`int[]` is not immutable; callers can modify `source[0]`. A separate result array separates structure, but does not automatically guarantee immutable element objects inside.

### 30.3. Do Not Force Every Array to `List` Just for Style

If an API handles high-performance primitive arrays, using `IntStream.map` or loops can make more sense. Measure and ensure equivalent overflow/null/semantic behavior when switching implementations.

## 31. `map` and Type-Driven Pipeline Composition

A chain:

```text
RawSku → NormalizedSku → DisplaySku
```

can be modeled as three distinct types to prevent mixing up inputs:

```java
record RawSku(String value) {}
record NormalizedSku(String value) {}
record DisplaySku(String value) {}
```

Functions:

```java
Function<RawSku, NormalizedSku> normalize =
    raw -> new NormalizedSku(
        raw.value().strip()
            .toUpperCase(Locale.ROOT)
    );

Function<NormalizedSku, DisplaySku> display =
    code -> new DisplaySku(
        "SKU:" + code.value()
    );
```

Application:

```java
List<DisplaySku> labels = rawSkus.stream()
    .map(normalize)
    .map(display)
    .toList();
```

The type checker guarantees the `NormalizedSku` output matches `display`'s input.

### 31.1. Record Constructors Should Enforce Real Invariants

In the short snippet, `RawSku` and `NormalizedSku` do not yet check null/blank/pattern. For production, place explicit invariants in constructors or parse boundaries. Named types add value only when their invariants are enforced.

### 31.2. Composing into a Single Mapper

```java
Function<RawSku, DisplaySku> combined =
    normalize.andThen(display);

List<DisplaySku> labels = rawSkus.stream()
    .map(combined)
    .toList();
```

This is an application of Functor composition on `List` data.

## 32. Mapper Closures: Fixed Configuration or Live State?

A configured mapper:

```java
static Function<String, String> prefixWith(
    String prefix
) {
    Objects.requireNonNull(prefix, "prefix");

    return text -> prefix + text;
}
```

Can be created once:

```java
Function<String, String> withSku =
    prefixWith("SKU:");

List<String> labels = codes.stream()
    .map(withSku)
    .toList();
```

`prefix` is an immutable `String`, so behavior is stable according to the captured config.

### 32.1. Mutable Capture

```java
List<String> allowed =
    new ArrayList<>(List.of("A"));

Function<String, Boolean> check =
    allowed::contains;

allowed.add("B");

check.apply("B"); // true
```

A `map` using this callback is not necessarily deterministic if the `List` can mutate. "Effectively final" on the variable `allowed` only restricts **reassigning the reference**; it does not freeze the object.

### 32.2. Snapshot When Needed

```java
Set<String> snapshot =
    Set.copyOf(allowed);

Function<String, Boolean> check =
    snapshot::contains;
```

In this membership check, duplicates and order do not matter. If output needs priority ordering, use an appropriate snapshot such as `List.copyOf`. Do not blindly replace `List` with `Set`.

## 33. Parallel `map`: Element Independence and Output Order

```java
List<Integer> result =
    List.of(1, 2, 3, 4)
        .parallelStream()
        .map(n -> n * n)
        .toList();

// [1, 4, 9, 16]
```

The source `List` has encounter order; `toList` returns the corresponding order by contract. However, the mapper can be invoked from multiple threads, so the actual execution order is not `[1, 2, 3, 4]`.

### 33.1. Requirements for a Parallel-Safe Mapper

- **Stateless:** does not update a shared counter making output meaning depend on call count.
- **Non-interfering:** does not mutate the source while the `Stream` traverses it.
- **Stable input:** no mutable aliases modified concurrently.
- **Effect order does not matter:** ideally no side effects in the mapper.
- **Error strategy:** do not assume an error on a particular element will always be the first thrown in parallel execution.
- **Sufficient workload:** parallel overhead can outweigh benefits.

### 33.2. A Common Bug: Adding to a Shared `ArrayList`

```java
List<Integer> output =
    new ArrayList<>();

source.parallelStream()
    .map(n -> n * 2)
    .forEach(output::add);
```

`ArrayList` is not thread-safe for concurrent writes; code can lose data, corrupt ordering, or break state. If you need a result `List`, use:

```java
List<Integer> output = source.parallelStream()
    .map(n -> n * 2)
    .toList();
```

Do not use a shared mutable collection as an ad-hoc accumulator inside callbacks.

## 34. Side Effects in Mappers: Why Exercise Caution?

```java
List<Order> processed = orders.stream()
    .map(order -> {
        auditService.write(order.id());
        return transform(order);
    })
    .toList();
```

This is an **effectful** pipeline. It may work in certain circumstances, but you must determine:

- Is writing audit logs mandatory?
- Is it acceptable to write duplicate entries on retries?
- Must log encounter order be preserved?
- If `transform` throws mid-pipeline, which logs were already written?
- If the terminal changes from `toList` to `count`, will the callback still be invoked?
- If switched to parallel, is `auditService` thread-safe?

### 34.1. Functional-Core-First Design

```text
orders
   │
   ▼
map(pureTransform)
   │
   ▼
List<TransformedOrder>
   │
   ▼
imperative shell:
    validate/save/publish/audit
```

This lets you test `map` as a pure transformation and handle side effects at boundaries with clear idempotency/transaction semantics.

### 34.2. Do Not Treat `peek` as an Audit Mechanism

`peek` is primarily useful for debugging; a `Stream` may skip calling the callback if a terminal operation optimizes traversal away. Mandatory auditing must be performed by an operation with an explicit contract, not by relying on side effects in `map` or `peek`.

## 35. Lazy `map` and Short-Circuiting: Not Every Element Is Processed

```java
Optional<Integer> first =
    List.of(1, 2, 3, 4)
        .stream()
        .map(n -> n * 10)
        .findFirst();

// Optional[10]
```

`findFirst` typically only needs the first value when encounter order exists, without mapping all four elements. In a parallel or specifically optimized pipeline, invocation counts can differ; never use callback counts as a specification.

### 35.1. `limit`

```java
List<Integer> firstTwo = source.stream()
    .map(transform)
    .limit(2)
    .toList();
```

If the source is ordered and has at least two elements, only the first two outputs are materialized. The mapper need not run on subsequent elements.

### 35.2. `anyMatch`

```java
boolean hasLarge = source.stream()
    .map(transform)
    .anyMatch(value -> value > threshold);
```

Can stop as soon as a matching result is found; does not require processing everything. Hence `map` is a poor place to "mark records as processed" in a pipeline with a short-circuiting terminal.

### 35.3. `count` and Map Elision Optimization

Some terminals can skip the mapper if only cardinality is needed and the source/operations provide enough information. This **does not violate the `map` result law when observed**, because pure callbacks have no mandatory side effects.

## 36. Ordering `map` Steps Under Domain Conditions

Suppose the data is:

```java
List<String> raw = List.of(
    " 42 ", "oops", " 7 "
);
```

If called directly:

```java
List<Integer> numbers = raw.stream()
    .map(String::strip)
    .map(Integer::parseInt)
    .toList();
```

the pipeline throws `NumberFormatException` on `"oops"` and does not return a full list. `map` is not an error-collection mechanism.

### 36.1. When Every Row Must Be Processed

Design:

```text
String
   │ parse
   ▼
Result<Integer, ParseIssue>

List<String>
   │ map(parse)
   ▼
List<Result<Integer, ParseIssue>>
```

Keeping an outcome per input lets the UI highlight the exact invalid row.

### 36.2. When Failing Fast on the First Error

Use a `sequence/traverse` operation with a fail-fast policy. If multiple independent errors must be returned, use error-accumulating validation. **`map` specifies how to transform each element**, while error handling is a separate policy.

## 37. Practice Problem: Turning Order Lines into Display Lines

An application displays each order line:

```text
Line(
    sku,
    unitPriceCents,
    quantity
)
```

into:

```text
LineView(
    sku,
    lineTotalCents,
    displayLabel
)
```

Requirements:

1. A valid `Line` has a non-blank SKU, non-negative price, and positive quantity.
2. One `LineView` for **each `Line`**, no deduplication, no automatic sorting.
3. Monetary total equals `unitPriceCents × quantity`; detect overflow with `Math.multiplyExact`.
4. SKU can be uppercased by configuration, using `Locale.ROOT`.
5. Input list and records are stable value objects.
6. No DB reads, no sending emails, no mutating the source inside the mapper.
7. Result is an unmodifiable `List` from `Stream.toList`.
8. Provide a loop-based version as well for value comparison.

This is a pure `map` exercise focused on **one-line-in → one-line-out**, not aggregating the entire order total.

### 37.1. Expected Input/Output Table

| Position | Input | Output After `map` |
| --- | --- | --- |
| 0 | `("a-1", 1250, 2)` | `("A-1", 2500, "A-1 = 2500 cents")` |
| 1 | `("b-2", 900, 1)` | `("B-2", 900, "B-2 = 900 cents")` |
| 2 | `("a-1", 1250, 2)` | Equal in value to output at position 0 |

Three inputs → three outputs. Two identical lines still appear **at two positions**.

### 37.2. Why Not Use `distinct()`?

Two identical lines can represent two distinct purchase actions. Removing one changes business semantics rather than merely formatting for display. `map` intentionally keeps both.

## 38. Complete Java 17 Program — `map` Preserving Line Count and Order

Save the code in `MapOrderLinesDemo.java` inside a **separate practice project** to run. The code is self-contained, uses only Java 17 APIs, and requires no preview features.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.function.Function;

public final class MapOrderLinesDemo {
    private MapOrderLinesDemo() {}

    public record Line(
        String sku,
        long unitPriceCents,
        int quantity
    ) {
        public Line {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank()) {
                throw new IllegalArgumentException(
                    "blank SKU"
                );
            }

            if (unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                    "negative unit price"
                );
            }

            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive"
                );
            }
        }
    }

    public record LineView(
        String sku,
        long lineTotalCents,
        String label
    ) {
        public LineView {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(label, "label");

            if (sku.isBlank() || lineTotalCents < 0L) {
                throw new IllegalArgumentException(
                    "invalid line view"
                );
            }
        }
    }

    public record Batch(List<Line> lines) {
        public Batch {
            lines = List.copyOf(lines);
        }
    }

    // Factory returning a specialized mapper.
    public static Function<Line, LineView> mapperFor(
        boolean uppercaseSku
    ) {
        return line -> {
            Objects.requireNonNull(line, "line");

            String displayedSku = uppercaseSku
                ? line.sku().toUpperCase(Locale.ROOT)
                : line.sku();

            long amount = Math.multiplyExact(
                line.unitPriceCents(),
                (long) line.quantity()
            );

            String label = displayedSku
                + " = "
                + amount
                + " cents";

            return new LineView(
                displayedSku,
                amount,
                label
            );
        };
    }

    // Clearly expresses map intent: one Line -> one LineView.
    public static List<LineView> project(
        Batch batch,
        Function<? super Line,
                 ? extends LineView> mapper
    ) {
        Objects.requireNonNull(batch, "batch");
        Objects.requireNonNull(mapper, "mapper");

        return batch.lines().stream()
            .map(line -> Objects.requireNonNull(
                mapper.apply(line), "mapper result"
            ))
            .toList();
    }

    // Same functionality, implemented with a local loop.
    public static List<LineView> projectLoop(
        Batch batch,
        Function<? super Line,
                 ? extends LineView> mapper
    ) {
        Objects.requireNonNull(batch, "batch");
        Objects.requireNonNull(mapper, "mapper");

        List<LineView> result = new ArrayList<>();

        for (Line line : batch.lines()) {
            result.add(
                Objects.requireNonNull(
                    mapper.apply(line),
                    "mapper result"
                )
            );
        }

        return List.copyOf(result);
    }

    public static void main(String[] args) {
        var mutableSource = new ArrayList<>(
            List.of(
                new Line("a-1", 1_250L, 2),
                new Line("b-2", 900L, 1),
                new Line("a-1", 1_250L, 2)
            )
        );

        Batch batch = new Batch(mutableSource);

        // Mutating source after creating Batch
        // does not alter Batch's structural snapshot.
        mutableSource.clear();

        Function<Line, LineView> mapper =
            mapperFor(true);

        List<LineView> mapped =
            project(batch, mapper);

        List<LineView> loop =
            projectLoop(batch, mapper);

        if (mapped.size() != 3
            || !mapped.equals(loop)
            || mapped.get(0).lineTotalCents() != 2_500L
            || mapped.get(1).lineTotalCents() != 900L
            || !mapped.get(0).equals(mapped.get(2))) {
            throw new AssertionError(
                "unexpected map output"
            );
        }

        System.out.println(
            mapped.stream()
                .map(LineView::label)
                .toList()
        );

        System.out.println(
            "count=" + mapped.size()
        );
    }
}
```

Sample output:

```text
[A-1 = 2500 cents, B-2 = 900 cents, A-1 = 2500 cents]
count=3
```

### 38.1. Concrete Processing Sequence

```text
Batch([Line0, Line1, Line2])
           │
           ▼
      stream.map(mapper)
           │
   ┌───────┼───────┐
   ▼       ▼       ▼
 View0   View1   View2
   │       │       │
   └───────┼───────┘
           ▼
   List<LineView>
       size == 3
```

### 38.2. Why Use a `mapperFor` Factory?

The `uppercaseSku` flag is fixed **before transforming the lines**. The mapper is a function taking `Line` and returning `LineView` that can be reused across multiple `Batch` instances. It stores no per-`Line` results and holds no hidden cache.

### 38.3. Why Use `Math.multiplyExact`?

With `Line("A", Long.MAX_VALUE, 2)`, both inputs are valid by constructor rules, yet the product exceeds `long`. The mapper throws `ArithmeticException` instead of returning a negative amount due to wraparound. If the business needs arithmetic errors modeled as data, change the mapper type to `Function<Line, Result<LineView, MoneyError>>` and define result aggregation rules.

### 38.4. Why Do Both `project` Versions Check for Null Mapper Results?

Java's `Stream.map` itself allows a mapper to return `null`, and `Stream.toList()` does not share `List.copyOf`'s null-rejection rule. However, **this lesson's `project` API explicitly requires non-null `LineView` results**, so both versions apply `Objects.requireNonNull` to the mapper's output. As a result, callers receive a consistent output policy: either a non-null `LineView` for every `Line`, or failure when the mapper violates the contract.

When designing an API accepting a **caller-provided mapper**, you must choose:

- Allow `null` with explicit rules, if the domain genuinely permits it; or
- Reject `null` via validation, as in the two methods in the demo.

The example focuses on the valid `mapperFor` mapper and does not assume both versions have identical *stack traces*, allocation costs, or runtime details outside the stated contract.

### 38.5. Why Is the Input `Batch` Immutable?

`List.copyOf` isolates structure from the mutable source; `Line` is a record with `String`, primitives, and invariants. This makes `map` results deterministic based on `Batch` values and configuration, absent external factors.

### 38.6. Do Not Call This a Production Quoting Engine

This is a **per-line projection** exercise. It lacks taxes, discounts, currencies, rounding, access control, live inventory, and transaction persistence. Those are separate contracts at other layers.

## 39. When a Mapper Fails: Partial Output or All-or-Nothing?

Suppose a `Batch` has three lines and the third causes `Math.multiplyExact` to overflow.

With:

```java
List<LineView> result = project(batch, mapper);
```

if the terminal operation throws an exception, the caller **does not receive a complete `List`**. There is no contract that a partial `List` is returned.

### 39.1. `map` Does Not Turn Errors into Data Automatically

A pure operation receives valid inputs, yet the output may not fit in `long`. Error policy design:

```text
Line → Result<LineView, MoneyError>
```

Then:

```text
List<Line>
    │ map(safeMapper)
    ▼
List<Result<LineView, MoneyError>>
```

keeps an outcome at each position, including failing lines.

### 39.2. When Whole-Batch Fail-Fast Is Desired

Use `sequence` or a `Result`-folding loop with an explicit policy. Never let partial side effects occur before detecting an error if the business requires atomicity.

### 39.3. When All Rows Must Be Validated

Use `Validation` collecting errors with positions/IDs. `map` still produces each row's outcome, while a separate aggregation step gathers errors and decides whether to emit a quote.

## 40. A Short Checklist Before Refactoring a Loop to `map`

Before replacing:

```java
for (A a : input) {
    output.add(transform(a));
}
```

with:

```java
List<B> output = input.stream()
    .map(transform)
    .toList();
```

check:

1. Does the old loop **filter or skip** any elements?
2. Does it **aggregate multiple elements** into a single result?
3. Does it **produce multiple outputs** from a single input?
4. Does it mutate the input or shared state?
5. Is the required order the **logical `List` order** or the invocation order of side effects?
6. Can the mapper return `null` or throw an exception?
7. Must the old result be mutable?
8. Is a specific `List` implementation required?
9. Are there overflow, rounding, timezone, or locale issues?
10. Could changing the terminal operation cause the mapper not to run completely?

If the old loop filters, produces multiple outputs, and updates the DB all at once, a single `map` call does not preserve behavior. Separate those responsibilities before refactoring.

## 41. JUnit 5: Testing Cardinality, Ordering, and Duplicates

Place the following tests in `MapOrderLinesDemoTest.java` in the same package as `MapOrderLinesDemo`, and configure the JUnit Jupiter 5 dependency in your practice project. Use full imports to avoid depending on previous snippets.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.function.Function;
import java.util.stream.IntStream;

import org.junit.jupiter.api.Test;

class MapOrderLinesDemoTest {

    private static MapOrderLinesDemo.Batch sample() {
        return new MapOrderLinesDemo.Batch(
            List.of(
                new MapOrderLinesDemo.Line(
                    "a-1", 1_250L, 2
                ),
                new MapOrderLinesDemo.Line(
                    "b-2", 900L, 1
                ),
                new MapOrderLinesDemo.Line(
                    "a-1", 1_250L, 2
                )
            )
        );
    }

    @Test
    void preservesSizeOrderAndRepeatedPositions() {
        var batch = sample();

        var mapped = MapOrderLinesDemo.project(
            batch,
            MapOrderLinesDemo.mapperFor(true)
        );

        assertEquals(3, mapped.size());

        assertEquals(
            List.of(
                "A-1 = 2500 cents",
                "B-2 = 900 cents",
                "A-1 = 2500 cents"
            ),
            mapped.stream()
                .map(MapOrderLinesDemo.LineView::label)
                .toList()
        );

        assertEquals(mapped.get(0), mapped.get(2));
    }

    @Test
    void projectionAgreesWithForLoop() {
        var batch = sample();
        var mapper = MapOrderLinesDemo.mapperFor(true);

        assertEquals(
            MapOrderLinesDemo.projectLoop(batch, mapper),
            MapOrderLinesDemo.project(batch, mapper)
        );
    }

    @Test
    void emptyBatchProducesEmptyList() {
        var batch = new MapOrderLinesDemo.Batch(
            List.of()
        );

        var output = MapOrderLinesDemo.project(
            batch,
            MapOrderLinesDemo.mapperFor(true)
        );

        assertTrue(output.isEmpty());
    }

    @Test
    void uppercaseFlagSpecializesMapper() {
        var batch = sample();

        var upper = MapOrderLinesDemo.project(
            batch,
            MapOrderLinesDemo.mapperFor(true)
        );

        var originalCase = MapOrderLinesDemo.project(
            batch,
            MapOrderLinesDemo.mapperFor(false)
        );

        assertEquals(
            "A-1",
            upper.get(0).sku()
        );

        assertEquals(
            "a-1",
            originalCase.get(0).sku()
        );

        assertEquals(
            upper.get(0).lineTotalCents(),
            originalCase.get(0).lineTotalCents()
        );
    }

    @Test
    void outputListIsUnmodifiable() {
        var output = MapOrderLinesDemo.project(
            sample(),
            MapOrderLinesDemo.mapperFor(true)
        );

        assertThrows(
            UnsupportedOperationException.class,
            () -> output.add(
                new MapOrderLinesDemo.LineView(
                    "X", 0L, "X = 0 cents"
                )
            )
        );
    }

    @Test
    void batchTakesStructuralSnapshot() {
        var source = new ArrayList<>(
            List.of(
                new MapOrderLinesDemo.Line(
                    "a-1", 1_250L, 2
                )
            )
        );

        var batch = new MapOrderLinesDemo.Batch(
            source
        );

        source.clear();

        assertEquals(1, batch.lines().size());
    }

    @Test
    void rejectsInvalidLineInput() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new MapOrderLinesDemo.Line(
                "A-1", -1L, 1
            )
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> new MapOrderLinesDemo.Line(
                "A-1", 100L, 0
            )
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> new MapOrderLinesDemo.Line(
                " ", 100L, 1
            )
        );
    }

    @Test
    void multiplicationOverflowIsDetected() {
        var batch = new MapOrderLinesDemo.Batch(
            List.of(
                new MapOrderLinesDemo.Line(
                    "BIG", Long.MAX_VALUE, 2
                )
            )
        );

        assertThrows(
            ArithmeticException.class,
            () -> MapOrderLinesDemo.project(
                batch,
                MapOrderLinesDemo.mapperFor(true)
            )
        );
    }

    @Test
    void mapperResultNullIsRejected() {
        Function<
            MapOrderLinesDemo.Line,
            MapOrderLinesDemo.LineView
        > badMapper = line -> null;

        assertThrows(
            NullPointerException.class,
            () -> MapOrderLinesDemo.project(
                sample(), badMapper
            )
        );

        assertThrows(
            NullPointerException.class,
            () -> MapOrderLinesDemo.projectLoop(
                sample(), badMapper
            )
        );
    }
}
```

### 41.1. Which Tests Specifically Relate to `map`?

- `preservesSizeOrderAndRepeatedPositions`: verifies the **one position → one position** relationship.
- `emptyBatchProducesEmptyList`: mapping an empty `List` stays empty.
- `projectionAgreesWithForLoop`: both implementations produce the same values over the chosen domain.
- `mapperResultNullIsRejected`: specific contract of the **`project` API**, not an automatic property of every `Stream.map`.

### 41.2. Tests Do Not Replace Proofs of Laws

A three-line test can pass while the implementation fails on other inputs. The next section checks **general relationships** and input partitions, adding evidence for the lesson's assumptions.

## 42. JUnit 5: Testing the Identity and Composition Laws

The tests in this section can also be placed in `MapOrderLinesDemoTest` from the previous section.

### 42.1. Identity on a Domain Data List

```java
@Test
void mapIdentityPreservesValuesAndPositions() {
    var batch = sample();

    List<MapOrderLinesDemo.Line> original =
        batch.lines();

    List<MapOrderLinesDemo.Line> mapped =
        original.stream()
            .map(Function.identity())
            .toList();

    assertEquals(original, mapped);
    assertEquals(original.size(), mapped.size());
}
```

This checks content equivalence, not `assert original == mapped`.

### 42.2. Composition with Two Different Output Types

```java
@Test
void mapCompositionLawHoldsForPureMappers() {
    var batch = sample();

    Function<MapOrderLinesDemo.Line, Long> total =
        line -> Math.multiplyExact(
            line.unitPriceCents(),
            (long) line.quantity()
        );

    Function<Long, String> label =
        cents -> cents + " cents";

    List<String> stepByStep = batch.lines()
        .stream()
        .map(total)
        .map(label)
        .toList();

    List<String> combined = batch.lines()
        .stream()
        .map(total.andThen(label))
        .toList();

    assertEquals(stepByStep, combined);
    assertEquals(
        List.of(
            "2500 cents",
            "900 cents",
            "2500 cents"
        ),
        combined
    );
}
```

**Meaning:** with pure, non-null functions and valid inputs, `map(f).map(g)` produces the same output as `map(f.andThen(g))`.

### 42.3. Do Not Use Side-Effecting Functions to "Verify Laws"

If `f` writes to a DB or increments a counter, a test might compare outputs successfully while ignoring side effects. That does not prove the law for overall behavior. When effects must be preserved across a refactor, write dedicated **trace/order/invocation-count** tests and keep effects out of the core `map`.

## 43. Property Testing: Size Preservation and Indexed Mapping

For a `List` with `n` elements and a pure mapper `f` total on the domain:

```text
size(map(f, xs)) = size(xs)

for each i in [0, n):
    map(f, xs)[i] = f(xs[i])
```

A test varying source sizes:

```java
@Test
void mappingPreservesSizeForManyListLengths() {
    for (int length = 0; length <= 100;
         length++) {

        List<Integer> source =
            IntStream.range(0, length)
                .boxed()
                .toList();

        List<Integer> mapped = source.stream()
            .map(n -> n * 3)
            .toList();

        assertEquals(
            source.size(),
            mapped.size()
        );

        for (int i = 0; i < length; i++) {
            assertEquals(
                source.get(i) * 3,
                mapped.get(i)
            );
        }
    }
}
```

Values `0..99` are small, so multiplying by 3 does not overflow. This is an engineering test of the cardinality/position law over a representative range; it does not replace mathematical reasoning about `map` over all lists.

### 43.1. Harder Inputs Worth Generating

- Empty list.
- Single-element list.
- List with repeated elements.
- List with negative/0/positive values.
- Diverse Unicode/whitespace strings.
- Numbers at overflow boundaries.
- Nested lists with empty and long rows.
- Mappers returning `null` or throwing errors if permitted by the API.
- Sources with or without encounter order.

### 43.2. Generate Data According to Contract Rather Than Arbitrary Junk

If `Line` allows only positive quantities, a generator for **valid `Line`s** must uphold that invariant. Test invalid raw data separately at the constructor. Feeding out-of-domain inputs and calling them a "counterexample to `map` laws" is flawed reasoning.

## 44. Metamorphic Testing: Splitting Input and Mapping Parts

For a `List`:

```text
xs = left ++ right
```

where `++` is ordered `List` concatenation, pure `map` satisfies:

```text
map(f, left ++ right)
    =
map(f, left) ++ map(f, right)
```

This is a useful law when splitting a batch into parts without changing output **if per-element mapping is independent**.

### 44.1. Java Illustration

```java
@Test
void splittingInputPreservesMappedValues() {
    List<Integer> source =
        List.of(1, 2, 2, 5, 8);

    Function<Integer, Integer> f =
        n -> n * 10;

    List<Integer> whole = source.stream()
        .map(f)
        .toList();

    for (int split = 0;
         split <= source.size();
         split++) {

        List<Integer> left =
            source.subList(0, split)
                .stream().map(f).toList();

        List<Integer> right =
            source.subList(split, source.size())
                .stream().map(f).toList();

        List<Integer> joined =
            new ArrayList<>(left);

        joined.addAll(right);

        assertEquals(whole, joined);
    }
}
```

### 44.2. Why Test Both `split = 0` and `split = n`?

They test cases with an empty group, corresponding to:

```text
map(f, [] ++ xs) = map(f, xs)

map(f, xs ++ []) = map(f, xs)
```

With collection laws, empty inputs often uncover bugs that tests with only non-empty lists miss.

### 44.3. Condition: Mapper Does Not Depend on a Global Index

If the mapper increments a shared counter to generate sequence numbers, mapping in two chunks can yield different results from mapping in one pass. When positional sequence numbers are needed, use data **with an explicit index** or `IntStream.range` instead of a side-effecting counter inside a lambda.

## 45. `map` and Indexed Data: When Position Is Part of the Domain

`Function<T, R>` in `Stream.map` receives only the **element**, not the index. To attach an input row number:

```java
record IndexedValue<T>(int index, T value) {}

List<String> raw =
    List.of("A", "B", "C");

List<IndexedValue<String>> indexed =
    IntStream.range(0, raw.size())
        .mapToObj(i ->
            new IndexedValue<>(i, raw.get(i))
        )
        .toList();
```

Result:

```text
[(0,"A"), (1,"B"), (2,"C")]
```

### 45.1. Mapping Over Indexed Data

```java
List<IndexedValue<Integer>> lengths =
    indexed.stream()
        .map(item ->
            new IndexedValue<>(
                item.index(),
                item.value().length()
            )
        )
        .toList();
```

Now the index is passed through the mapper as **data**, not a side effect.

### 45.2. Watch Out for Concurrent Source Mutation

`IntStream.range(0, raw.size())` combined with `raw.get(i)` assumes the `List` stays stable during traversal. With a mutable `List` modified by another thread, it can read stale/wrong data or throw errors. Take a snapshot before indexing if needed.

### 45.3. Do Not Assume `map` Automatically Preserves Business IDs

If a mapper returns a new record and drops the `orderId` field, the output still preserves positions but **loses business identity**. "List structure" and "important fields of an object" are two distinct contracts. Test both when the domain requires preserving IDs.

## 46. `map` with Optional Data and Error Results: Four Shapes to Remember

Consider an element of type `A`, a function `f : A → B`, and a fallible computation `g : A → Result<B, E>`.

| Input | Operation | Result |
| --- | --- | --- |
| `List<A>` | `map(f)` | `List<B>` |
| `Optional<A>` | `map(f)` | `Optional<B>` |
| `Result<A, E>` | `map(f)` | `Result<B, E>` |
| `List<A>` | `map(g)` | `List<Result<B, E>>` |

### 46.1. Two Different Aggregation Directions

```text
List<A>
   │ map(g)
   ▼
List<Result<B, E>>
```

is **per-position outcomes**.

```text
List<Result<B, E>>
   │ sequence / traverse
   ▼
Result<List<B>, E>
```

is the **outcome of the whole batch**, which can fail if one element fails under the defined policy.

### 46.2. The Outermost Structure Matters

`List<Optional<B>>` holds an `Optional` at each position. `Optional<List<B>>` either has or lacks **an entire `List`**. These two types are not freely interchangeable:

```text
List<Optional<B>>
    = multiple positions, each potentially missing

Optional<List<B>>
    = entire list present or absent
```

Sound reasoning about "preserving structure" starts by **looking at the outermost type layer**.

## 47. Common Mistakes When Learning and Using `map`

### 47.1. Writing `map` When You Actually Want to Filter

```java
.map(x -> shouldKeep(x) ? x : null)
```

If the intent is to drop elements, use `filter`. If you want to record a "rejected" status at the same position, use `Result` or a named sum type instead of `null`.

### 47.2. Using `flatMap` When Groups Still Need to Be Kept

Flattened results lose group boundaries unless metadata is stored. Separate "transform each group" from "merge all elements."

### 47.3. Believing `map` Runs Immediately

`Stream.map` is lazy. Without a terminal operation, the transformation need not run.

### 47.4. Believing Every Mapper Runs Exactly Once

`count` can skip the mapper; short-circuiting terminals can stop early. Never rely on callback counts to send emails or update state.

### 47.5. Thinking `Stream.toList()` Returns a Mutable `ArrayList`

It returns a structurally unmodifiable `List`. If a mutable `List` is needed, pick the right collector.

### 47.6. Treating `map(identity)` as a Deep Copy

`identity` keeps references to elements. It does not create a deep snapshot.

### 47.7. Using `map` to Handle Exceptions Without an Error Policy

A mapper throwing an exception fails the terminal operation. To capture per-row outcomes, return `Result` at each position.

### 47.8. Believing `map` Preserves Callback Execution Order in Parallel Streams

You can only rely on **result encounter order** for operations and sources with an order contract. Parallel mapper invocation order is not guaranteed to match a single-threaded loop.

### 47.9. Treating `List` and `Set` as Having the Same Duplicate Semantics

`List` allows duplicate values at distinct positions; `Set` removes duplicates. Converting a mapped `List` to a `Set` can change cardinality.

### 47.10. Treating `Map<K, V>` and the `map` Method as the Same

The `Map` interface is a key–value table, while `Stream`'s `map` is a transformation operation. Mapping keys into a new `Map` can cause collisions.

### 47.11. Confusing Mapping with Aggregation

Getting the total amount of an entire order requires reduction/aggregation; `map` only computes **per-line** subtotals.

### 47.12. Arbitrarily Reordering `map` and `filter`

A mapper can affect filter predicates, types, or error policies. Only refactor when equivalence has been established for valid inputs.

### 47.13. Using a Mapper That Writes to a Shared `List`

Especially dangerous in parallel streams, where it can cause race conditions.

### 47.14. Returning `null` from a Mapper Then Calling `List.copyOf`

`List.copyOf` rejects `null`. Specify a null policy and enforce it with types/validation.

### 47.15. Assuming Records Make All Elements Deeply Immutable

A record with mutable components still has aliasing. Defensive copies and immutable nested values are needed when the domain requires them.

### 47.16. Using Integer Money Values Without Overflow Handling

`mapToLong(...).sum()` and `price * quantity` can overflow. Define a numeric policy and use corresponding checks.

### 47.17. Concluding a Pipeline Is Faster Just Because It Has Fewer Lines

Streams have overhead and JIT behavior different from loops; benchmark with realistic workloads.

### 47.18. Writing Unit Tests That Only Check the First Element

A buggy `map` might reverse trailing order or drop duplicates. Verify the whole structure when required.

## 48. Performance: Does `map` Have Overhead?

Correctness and readability come first. On performance, `Stream.map` can allocate pipeline wrappers and lambdas, and `toList()` materializes the result `List`. Loops can pre-size an `ArrayList` with initial capacity.

### 48.1. Factors to Measure

- Data size.
- Mapper cost (CPU-heavy vs. trivial).
- Boxing/unboxing (`Stream<Integer>` vs. `IntStream`).
- Number of intermediate objects.
- Whether a `List` is materialized or only aggregated.
- Whether data is ordered and needs an ordered terminal.
- Primitive array sources vs. complex object sources.
- JIT warmup and escape analysis.
- GC cost, memory retention, and concurrency.

### 48.2. Pipelines Can Avoid Intermediate Collections

```java
long sum = lines.stream()
    .mapToLong(Line::unitPriceCents)
    .reduce(0L, Math::addExact);
```

Semantically, this maps `Line` to `long` and reduces to a sum. No temporary `List<Long>` is needed when only the total is required.

### 48.3. Primitive Mapping for Numeric Workloads

`mapToInt`, `mapToLong`, and `mapToDouble` avoid boxing overhead common when mapping to wrapper numbers. In return, they have different APIs from object streams; choose based on output meaning.

### 48.4. When Is a Parallel Stream Worth Considering?

Independent, pure, relatively CPU-intensive mappers over sufficiently large datasets can benefit. Very lightweight mappers on small lists rarely have enough work to offset overhead. Never benchmark by timing a single run without warmup.

### 48.5. Laws Do Not Guarantee Identical Performance

Two pipelines:

```java
stream.map(f).map(g)
stream.map(f.andThen(g))
```

can be value-equivalent for pure mappers while differing in wrapper structure, inlining opportunities, and profiler traces. Functor laws are **laws of meaning**, not speed theorems.

## 49. Safe Refactoring: From Confusing Loops to Meaningful Steps

Legacy example:

```java
List<String> output = new ArrayList<>();

for (String raw : input) {
    if (raw != null && !raw.isBlank()) {
        String clean =
            raw.strip().toUpperCase(Locale.ROOT);

        if (clean.startsWith("SKU-")) {
            output.add(clean.substring(4));
        }
    }
}
```

The loop above **filters, maps, filters again, and maps again**. You cannot replace it with **a single `map`** and claim semantics are preserved.

A clear refactor:

```java
List<String> output = input.stream()
    .filter(Objects::nonNull)
    .filter(raw -> !raw.isBlank())
    .map(String::strip)
    .map(s -> s.toUpperCase(Locale.ROOT))
    .filter(s -> s.startsWith("SKU-"))
    .map(s -> s.substring(4))
    .toList();
```

### 49.1. What Is Preserved?

- Skipped values are still skipped under the same conditions.
- Retained values are transformed in the same order.
- Encounter order from `List` is preserved.
- Duplicates are not removed.
- May return an unmodifiable `List`; if the old contract allowed mutating the output, **this is a change that must be evaluated**.

### 49.2. Which Inputs Should Be Tested?

```text
null
""
"  "
" SKU-A "
"SKU-A"
"SKU-B"
"OTHER"
" sku-a "
"SKU-"
```

For `"SKU-"`, the code puts an empty string in the output because `substring(4)` yields empty. Is that the intended contract? If not, make an **intentional business change** with tests rather than calling every modification a behavior-preserving refactor.

### 49.3. Preserving Errors and Effects

If the old loop wrote an audit log each time an element was kept, dropping auditing from the new version changes the contract. Auditing can be separated into the shell after materializing results, but timing, failure policy, and mandatory guarantees must be evaluated.

## 50. `map` and API Design: When to Return a `Function` vs. a `List`

A factory:

```java
static Function<Line, LineView> mapperFor(
    boolean uppercaseSku
);
```

returns **per-element transformation behavior**.

A method:

```java
static List<LineView> project(
    Batch batch,
    Function<Line, LineView> mapper
);
```

returns the **transformed result of the whole container**.

The two abstractions have distinct responsibilities:

- Factory chooses policy.
- Mapper handles one element.
- Project traverses the container and materializes the result.

### 50.1. When to Use a Concrete Method

If the system has a single policy and does not need injection, a method:

```java
static LineView toLineView(Line line)
```

can be easier to read than a `Function`-returning factory. Do not turn every method into a higher-order function unnecessarily.

### 50.2. When to Use a Custom Functional Interface

If `Function<Line, LineView>` does not convey enough contract, you can define:

```java
@FunctionalInterface
interface LineProjector {
    LineView project(Line line);
}
```

Large domain APIs may benefit from explicit names, documentation, and exception policies. For local code, standard `Function` is usually enough.

### 50.3. When Not to Use `map`

If the goal is a multi-step transaction with interdependent I/O, a long chain of nested `Stream.map` callbacks can obscure control flow. Use a named service/workflow with explicit transaction management; keep `map` for meaningful **data transformations**.

## 51. `map` in Functional Core / Imperative Shell Architecture

```text
Imperative shell:
    HTTP / DB / file / message
           │
           ▼
   parse, authorize, load data
           │
           ▼
      immutable Batch
           │
           ▼
Functional core:
      stream.map(projector)
           │
           ▼
   List<LineView> / typed errors
           │
           ▼
Imperative shell:
    render, persist, emit event
```

Benefits:

- Core can be tested with in-memory inputs.
- No DB mocking needed to verify per-line transformations.
- Outputs can be compared by position and record equality.
- Functor laws apply when mappers meet the conditions.
- Batch error policies stay decoupled from I/O transactions.

### 51.1. Purity Does Not Come from the Method Name

`map` is an API, not a purity certificate. If a mapper reads the clock or mutates global state, the pipeline is still effectful. Pass immutable dependencies via inputs/closures and keep mandatory side effects in the shell.

### 51.2. When Input Is a DB Snapshot

A `Batch` may be built from a point-in-time snapshot. Pure `map` over that `Batch` is accurate relative to the snapshot, but does not promise reflection of the latest DB writes. Computation stability and system freshness are two separate concerns.

## 52. Practice Exercises

### Exercise 1 — Basic Transformation

Given `[2, 4, 6]`, apply `map(n -> n * 3)` in Java 17. Write the output by hand before running it.

### Exercise 2 — Changing Element Type

Given a `List<String>` of people's names, use `map(String::length)` to produce a `List<Integer>`. Verify the list size is unchanged.

### Exercise 3 — Named Mapper

Extract a `String → String` whitespace-normalizing mapper into a `Function` variable and reuse it in two different pipelines.

### Exercise 4 — Method Reference

Replace `name -> name.length()` with `String::length`. State the non-null input requirement.

### Exercise 5 — Preserving Duplicates

Given `[1, 1, 2, 2]`, map numbers to `"n=" + n`. Verify the result still has four elements.

### Exercise 6 — Ordering

Given `["C", "A", "B"]`, map to lowercase and verify the output is `["c", "a", "b"]`. Do not use `sorted`.

### Exercise 7 — `map` vs. `filter`

Given `[1, 2, 3, 4, 5]`, build a pipeline that filters even numbers and maps them times ten. Explain why the output has fewer positions than the input.

### Exercise 8 — `map` vs. `flatMap`

For each `n`, produce `List.of(n, -n)`. Compare the results of `map` and `flatMap` on `[1, 2, 3]`.

### Exercise 9 — Nested Data

Given `[[1, 2], [3], [4, 5, 6]]`, increment every element by one while preserving row count and each row's element count.

### Exercise 10 — Outer-Level `map`

With the same matrix, map each row to its size; explain why the output has three numbers, not six.

### Exercise 11 — `Optional.map`

Given `Optional.of(" Lan ")`, apply `strip` then `length`. Repeat with `Optional.empty()`.

### Exercise 12 — `Optional` and `null`

Map `Optional.of("A")` with a mapper returning `null`; compare with `Stream.of("A").map(...).toList()` in Java 17. Explain the semantic difference.

### Exercise 13 — Lazy Streams

Create a `Stream` with a `map` containing a counter, without a terminal operation. Show why the counter need not increment yet. Do not use counters for business logic.

### Exercise 14 — `count` May Skip the Mapper

Create a `Stream` from a sized `List` with a `map` containing a diagnostic print. Call `count()`; explain why there is no guarantee the callback prints for every element.

### Exercise 15 — Short-Circuiting

Given a large source, map a pure function then call `findFirst` and `limit(2)`. Compare the number of materialized outputs without speculating on callback counts in parallel execution.

### Exercise 16 — `toList` vs. `Collectors.toList`

Use `Stream.toList()` and try calling `add`. If a mutable `ArrayList` is needed, use `Collectors.toCollection(ArrayList::new)`.

### Exercise 17 — Primitive Map

Given a `List<Product>` with prices in cents, use `mapToLong` and reduce with `Math.addExact`. Test overflow using large numbers.

### Exercise 18 — Mapping Values in a `Map`

Given a `Map<String, Integer>` storing quantities, convert values to `String` labels while keeping keys. State the iteration order policy.

### Exercise 19 — Key Collisions

Given keys `"a"` and `"A"`, uppercase keys when building a new `Map`. State and implement an explicit collision policy.

### Exercise 20 — Immutable Closures

Create a prefix-adding mapper configured via a factory. Ensure the prefix is a non-null `String` and does not depend on global mutable state.

### Exercise 21 — Do Not Mutate Input

Using `record User(name, status)`, produce a new `List<User>` with updated status rather than calling setters on old objects.

### Exercise 22 — Complete Program

Run `MapOrderLinesDemo`, check three inputs and three outputs, including two duplicate lines. Compute each line's total by hand.

### Exercise 23 — Testing Two Implementations

Compare `project` and `projectLoop` with `assertEquals` on the resulting lists. Add tests for empty, single-line, and multi-line batches.

### Exercise 24 — Functor Laws

Write tests for `map(identity)` and `map(f).map(g)` versus `map(f.andThen(g))` with pure mappers on a `List` containing duplicates.

### Exercise 25 — Partition Law

Split a `List` at multiple indices, map each half, and concatenate. Compare with mapping the whole `List`. Test splits at `0` and `n`.

### Exercise 26 — Per-Row Error Collection

Write `parseQuantity` returning `Result`; use `map` to get `List<Result<Quantity, Error>>`, preserving each position and its corresponding error code.

### Exercise 27 — Sequence

Implement a `sequence` helper for `List<Result<A, E>>`. Describe the fail-fast policy and compare it with keeping per-row `List<Result>`.

### Exercise 28 — Converting a Legacy Loop

Take a loop with `filter`, `map`, and side effects. Split it into named steps without changing public behavior; write characterization tests.

### Exercise 29 — Parallel Streams and Shared State

Use a pure squaring mapper. Compare ordered `toList` output against sequential execution. Then analyze why writing into a shared `ArrayList` is unsafe.

### Exercise 30 — Performance Evaluation

With a sufficiently large workload, compare a `for`-loop, `Stream.map`, and primitive `map`. Clearly document workload, warmup, result consumption, and correctness oracle before comparing timings.

## 53. Self-Assessment Questions

1. What transformation is `map` at the model level?
2. Why is `map` a higher-order function?
3. What type is `A → B` lifted to for `List`?
4. What does "preserving structure" mean for `List`?
5. Does `map` automatically remove duplicates?
6. Does `map` automatically sort?
7. Does `map` alter output element count when fully materialized?
8. Why does a mapper returning a `List` not flatten the outer `List`?
9. How does `flatMap` differ from `map`?
10. How does `filter` change cardinality?
11. How does `distinct` differ from `map`?
12. What kind of result does `reduce` return?
13. Does Java `List` have a `map` method like `Optional`?
14. What mapper type does `Stream.map` take?
15. Why is `Function<? super A, ? extends B>` flexible?
16. When is a method reference more readable than a lambda?
17. Can you pass `Function<Object, String>` into `Stream<String>`?
18. Why does generic typing not prove a mapper is pure?
19. How does encounter order differ from callback invocation order?
20. Does a `HashSet` guarantee input order like a `List`?
21. Is Java `Stream.map` an intermediate or terminal operation?
22. When does a mapper typically start executing?
23. Can a `Stream` be reused after a terminal operation?
24. Can a mapper `Function` be reused?
25. Why might `count` skip calling the mapper?
26. Can `findFirst` stop before mapping the entire source?
27. Is `map` suitable for sending mandatory emails?
28. Does `Stream.toList()` allow `add`?
29. Does `Collectors.toList()` guarantee a mutable `ArrayList`?
30. When should you use `toCollection(ArrayList::new)`?
31. What does `Optional.map` do on empty?
32. Can `Optional.map` return empty when the mapper returns `null`?
33. Do `Stream.map` and `Optional.map` have the same null policy?
34. Does `null` mean "filter out" for `Stream.map`?
35. Does `List.copyOf` accept `null` elements?
36. Which layers does mapping over a nested `List` preserve if mapped at both levels?
37. How does outer mapping with `List::size` change inner structure?
38. How does `mapToInt` differ from `map` returning `Integer`?
39. Can `LongStream.sum()` overflow?
40. When are `Math.addExact`/`multiplyExact` needed?
41. How is the Functor identity law stated?
42. Why is `map(identity)` not synonymous with a deep copy?
43. How is the Functor composition law stated?
44. Why does `Optional`'s composition law require watching out for mappers returning `null`?
45. How do pure functions affect testing the laws?
46. What does `List<Result<A, E>>` represent?
47. How does `Result<List<A>, E>` differ from `List<Result>`?
48. Why does a fallible mapper prevent a terminal operation from returning a `List`?
49. Why is `Set.copyOf` unsuitable as a replacement for `List` when duplicates/order matter?
50. When mapping `Map` values, which properties are preserved?
51. When mapping `Map` keys, what collision can happen?
52. Does a closure capturing a mutable `ArrayList` keep the mapper stable?
53. Why do parallel `Stream`s require stateless/non-interfering mappers?
54. Why is an unmodifiable result `List` not yet deeply immutable?
55. Can a loop with `filter` and side effects be replaced with a single `map` without extra checks?
56. Which test helps verify that `map` preserves per-element positions?
57. How is the metamorphic partition law of `List` `map` stated?
58. When an index is needed, why pass the index as data instead of using a mutable counter?
59. What must be checked when comparing performance between `Stream` and loops?
60. Besides output values, what contracts should a `map` refactor preserve?

## 54. Design Review Checklist for a Mapping Operation

| Question | Criterion / Check |
| --- | --- |
| How many outputs per input? | Exactly one → `map`; 0/n → consider `filter`/`flatMap` |
| What is the outer container? | `List`, `Stream`, `Optional`, `Map`, `Result`, or tree |
| What does "preserving structure" specifically mean? | Positions, encounter order, slot count, branch shape |
| Do duplicates matter? | Do not switch to `Set`/`distinct` without reason |
| Does the source have encounter order? | Do not invent ordering for `HashSet`/`HashMap` |
| Can the mapper return `null`? | Specify validation or `Result` |
| Can the mapper throw errors? | Choose fail-fast or typed per-row outcomes |
| Are there mutable aliases? | Snapshots, immutable elements, ownership |
| Are there side effects? | Move to imperative shell if possible |
| Does the `Stream` have a terminal yet? | `map` is lazy intermediate |
| Does the terminal short-circuit? | Do not rely on callback count |
| Must the result be a mutable `List`? | `Stream.toList()` is unmodifiable |
| Is there nested mapping? | Apply `map` at the right level |
| Is flattening needed? | Use `flatMap` intentionally |
| Is summing/grouping needed? | Use `reduce`/collector separately |
| Are primitive streams needed? | `mapToInt`/`mapToLong` |
| Are there overflow/precision issues? | Check arithmetic and units |
| Do mapper types align? | Generic `A→B`, avoid raw casts |
| Can two maps be merged? | Functor composition + preconditions |
| Is a default no-op needed? | `Function.identity` when truly neutral |
| Will it run in parallel? | Stateless, non-interfering, stable input |
| Are `Map` keys being mapped? | Collision/merge policy |
| Must row index/ID be kept? | Include in output type |
| Are laws tested? | Identity/composition/position/partition |
| Is performance measured? | Real workload and correctness oracle |

## 55. Summary: Transform Values, Preserve Logical Shape

The core of `map` is:

```text
f : A → B

map(f) : List<A> → List<B>

[a, b, c]
   │
   ▼
[f(a), f(b), f(c)]
```

**For a `List` mapped to completion**, each input position has a corresponding output position; order and element count are preserved, including duplicate values. The mapper can change type `A` to `B`, construct new objects, and replace individual element values.

In Java 17:

- `Stream.map` is a **lazy intermediate operation**, with no guarantee that callbacks run once per source element when a terminal short-circuits or optimizes.
- `Stream.toList()` materializes results in encounter order when available, returning an **unmodifiable** `List`.
- `Optional.map` keeps empty as empty and transforms present values, but a **mapper returning `null` turns present into empty**.
- `map` is **not** `filter`, `flatMap`, `distinct`, `sorted`, or `reduce`; those operations have different structure-changing or aggregating semantics.
- The two Functor laws **identity** and **composition** support reasoning and refactoring when mappers are pure, total on the domain, and conform to null policies.
- A mapper can change types, throw errors, hold mutable references, or have side effects. **The name `map` does not prove purity or thread safety.**
- When per-row error outcomes are needed, map to `List<Result<B, E>>`. When a single error outcome for the whole batch is needed, add an explicit aggregation step.
- When producing domain outputs, preserve key business information such as index, order ID, units, and invariants; "container shape" does not replace those contracts.

**The decision question before using `map`:** "Do I truly want to turn *each element* into *one result* at the same logical position, or do I want to select, flatten, aggregate data, or perform side effects?" When answered accurately, `map` becomes a small yet powerful tool for building readable, testable, and composable data transformations.
