# `flatMap` and Flattening Multi-Element Results in Java Streams

**`flatMap`** is a Stream transformation used when **each input element can produce 0, 1, or many output elements**. Instead of producing a Stream containing nested Streams, `flatMap` **concatenates the contents of the sub-Streams into a single flat Stream** for continued filtering, transformation, and collection.

Simple example:

~~~java
List<List<String>> groups = Arrays.asList(
        Arrays.asList("Lan", "An"),
        Collections.<String>emptyList(),
        Arrays.asList("Binh", "Lan"));

List<String> names = groups.stream()
        .flatMap(Collection::stream)
        .collect(Collectors.toList());
// names = ["Lan", "An", "Binh", "Lan"]
~~~

This snippet is **illustrative code inside a method**, requiring imports `java.util.*` and `java.util.stream.*`. `groups` has three groups, with the second empty: `flatMap` returns **four names**, without inventing an empty element for the second group. The input list is not modified.

This is foundational knowledge in the **Stream Transformations** group of Java 8 and remains in use in modern Java. This lesson explains the one-to-many nature, compares `map` with `flatMap`, progresses from nested collections to order data, integers, `Optional`, performance, error/`null` handling, laziness, ordering, and resource ownership. The full runnable example **uses APIs available since Java 8**, compiled with `javac --release 8` on JDK 17 and verified with Java 17. Newer options like `Optional.stream` (Java 9) and `mapMulti` (Java 16) are labeled with their version.

## 1. Visualizing `map` vs. `flatMap`

Suppose the input consists of three lists:

~~~text
groups
  ├── ["Lan", "An"]
  ├── []
  └── ["Binh", "Lan"]
~~~

With `map`, each group is transformed into **one output element**, which can itself remain a list or Stream:

~~~text
Stream<List<String>>
    --map(group -> group)-->
Stream<List<String>>
    [
      ["Lan", "An"],
      [],
      ["Binh", "Lan"]
    ]
~~~

With `flatMap`, each group is mapped to a **sub-Stream**, and the contents of the sub-Streams are flattened:

~~~text
Stream<List<String>>
    --flatMap(List::stream)-->
Stream<String>
    ["Lan", "An", "Binh", "Lan"]
~~~

There is no rule saying "`flatMap` strips all brackets at every depth." It flattens only **one level** of Stream according to the provided mapper.

### Quick Comparison Table

| Criterion | `map` | `flatMap` |
| --- | --- | --- |
| Typical transformation | One input → **one output** | One input → **0, 1, or many outputs** |
| Mapper returns | A value `R` | A `Stream<? extends R>` |
| Result type | `Stream<R>` | `Stream<R>` |
| If mapper returns `List<String>` | `Stream<List<String>>` | **Not directly valid**: must convert List to Stream |
| If mapper returns `Stream<String>` | `Stream<Stream<String>>` | `Stream<String>` after flattening |
| When an input produces no value | Mapper may return a value like `null` | Return `Stream.empty()` to contribute **0 elements** |
| Laziness | Lazy intermediate operation | Lazy intermediate operation |
| Must callback be non-interfering/stateless? | Yes | Yes |
| Example | Get name from each user | Get all roles from multiple users |

Distinguishing by **data type** avoids confusion: when the source is `Stream<List<String>>` and the target is `Stream<String>`, `flatMap(List::stream)` clearly states the intent: "open each sublist and concatenate its elements."

## 2. Signature and Type Inference of `Stream.flatMap`

In `java.util.stream.Stream<T>`, the method has the form:

~~~java
<R> Stream<R> flatMap(
    Function<? super T, ? extends Stream<? extends R>> mapper)
~~~

This is an **API signature**, not a method you need to implement yourself. Meaning:

1. The source is `Stream<T>`.
2. Each object `T` is passed into `mapper`.
3. The mapper returns a `Stream` of an element type compatible with `R`.
4. `flatMap` pulls **each element** from the sub-Streams and produces the resulting `Stream<R>`.

With:

~~~java
Stream<List<String>> source = groups.stream();
Stream<String> flattened = source.flatMap(List::stream);
~~~

the compiler knows `T = List<String>`, and `List::stream` returns `Stream<String>`, so the output element type is `R = String`. Inference occurs **at compile time**, not based on runtime classes of individual elements.

### Lambda Equivalent to Method Reference

~~~java
.flatMap(list -> list.stream())
~~~

and:

~~~java
.flatMap(List::stream)
~~~

mean the same thing for a source of matching type. `Collection::stream` is also commonly used for `List`, `Set`, or other `Collection` implementations.

**There is no "direct flatMap on List"** in Java Streams:

~~~java
// WRONG TYPE: mapper returns List, not Stream.
// groups.stream().flatMap(group -> group);

// CORRECT:
groups.stream().flatMap(group -> group.stream());
~~~

`flatMap` requires a **stream-bearing mapping function**; given a `List`, call `list.stream()`. This differs completely from passing a collection directly into a non-existent overload.

## 3. Each Element Can Produce 0, 1, or N Elements

This is the core design characteristic of `flatMap`.

### 0 Elements: Skipping a Case

~~~java
List<Integer> values = Arrays.asList(0, 1, 3);
List<String> expanded = values.stream()
    .flatMap(n -> IntStream.rangeClosed(1, n)
            .mapToObj(i -> "x" + i))
    .collect(Collectors.toList());
// expanded = ["x1", "x1", "x2", "x3"]
~~~

`n = 0` produces an empty `IntStream.rangeClosed(1,0)`, contributing 0 elements. `n = 1` produces one `x1`. `n = 3` produces three elements `x1, x2, x3`. Thus the source has **three numbers**, while the result has **four strings**.

### 1 Element: No Need to Produce Multiple Elements

~~~java
Stream<String> one = Stream.of("value");
Stream<String> unchanged = one.flatMap(Stream::of);
~~~

With a Stream source of `String` elements, `Stream::of` creates a single-element Stream per String. This is **valid** though usually **unnecessary**. If every input always maps to exactly one value, `map` expresses intent more clearly and avoids an extra layer of processing.

### N Elements: A Group With Many Members

~~~java
List<String> items = groups.stream()
    .flatMap(List::stream)
    .collect(Collectors.toList());
~~~

Group `["Lan","An"]` contributes two; the empty group contributes nothing; group `["Binh","Lan"]` contributes two. No nested loop or external list mutated by callbacks is needed.

### Returning Multiple Elements Is Not Required to Use `flatMap`

A mapper can return **0 or 1 element** and still be a sensible use of `flatMap` when the goal is excluding absent values:

~~~java
Stream<String> onlyPresent = inputs.stream()
    .flatMap(input -> input == null
        ? Stream.<String>empty()
        : Stream.of(input));
~~~

Here `inputs` is assumed to be a `Collection<String>` within a method context. The code maps each `null` to 0 elements and each non-null String to 1 element. In Java 9+, `Stream.ofNullable` offers a shorter expression, whereas on **Java 8** using `Stream.empty()` is valid.

## 4. Flattening `List<List<T>>` and Nested Structures

Typical case:

~~~java
List<List<String>> matrix = Arrays.asList(
    Arrays.asList("a", "b"),
    Collections.<String>emptyList(),
    Arrays.asList("c"));

List<String> flat = matrix.stream()
    .flatMap(List::stream)
    .collect(Collectors.toList());
// flat = ["a", "b", "c"]
~~~

This is an **illustrative snippet** requiring Java Collections/Streams imports.

### Comparing Actual Result Types

~~~java
List<Stream<String>> mapped = matrix.stream()
    .map(List::stream)
    .collect(Collectors.toList());

List<String> flattened = matrix.stream()
    .flatMap(List::stream)
    .collect(Collectors.toList());
~~~

`mapped` contains **Stream objects** in a List; each Stream is single-use and easy to misuse if stored and later consumed twice. `flattened` is a materialized List of Strings, appropriate when the application wants to work directly with elements.

Note: in this example, the two stream pipelines are **created independently from `matrix.stream()`**. You cannot take **the same Stream instance** and call two terminal operations: a stream can only be consumed once.

### Flattening More Than One Level Must Be Explicit

Suppose `List<List<List<String>>>`:

~~~java
List<List<List<String>>> nested = Arrays.asList(
    Arrays.asList(Arrays.asList("a", "b")),
    Arrays.asList(Collections.<String>emptyList(), Arrays.asList("c")));

List<String> flat = nested.stream()
    .flatMap(List::stream)
    .flatMap(List::stream)
    .collect(Collectors.toList());
// flat = ["a", "b", "c"]
~~~

The first `flatMap` converts `Stream<List<List<String>>>` into `Stream<List<String>>`. The second `flatMap` converts it to `Stream<String>`. Never claim `flatMap` "completely flattens all depths" if it is only called once.

### Reading Nested Data That May Contain `null` Groups

~~~java
List<List<String>> groupsWithNull = Arrays.asList(
    Arrays.asList("a"), null, Arrays.asList("b"));

List<String> flattened = groupsWithNull.stream()
    .filter(Objects::nonNull)
    .flatMap(List::stream)
    .collect(Collectors.toList());
// ["a", "b"]
~~~

Calling `List::stream` on a `null` group causes `NullPointerException`; the solution is to define the **data contract** and filter out null groups before applying the method reference.

If null indicates corrupted data, it may be more sensible to **reject** it with a clear message rather than silently dropping it. Never let "flatMap handles null" replace validation.

## 5. Business Example: Orders → Many Order Lines

Here `flatMap` shines clearly: an order can have **0 to many `Line` items**. We want **all lines across all orders** to sum totals, compute statistics, filter products, or generate a report.

Model:

~~~text
Order A
  ├─ book x2
  └─ pen x3
Order B
  └─ (no lines)
Order C
  ├─ book x1
  └─ notebook x2
~~~

A Stream of three orders:

~~~java
Stream<Order> source = orders.stream();
~~~

If we call:

~~~java
Stream<List<Line>> nested = source.map(Order::lines);
~~~

the result is a Stream of **`List<Line>`**, not a Stream of `Line`. To obtain individual lines:

~~~java
Stream<Line> flattened = orders.stream()
    .flatMap(order -> order.lines().stream());
~~~

These are **illustrative fragments**; `Order`, `Line`, and `orders` are fully defined in Section 11. Remember not to reuse `source` after a terminal operation has consumed it.

### Flattening While Preserving Parent Order Info

If you only flatten `Line`, each `Line` may lack the order ID. You can handle this while the mapper still has `order` in scope:

~~~java
List<String> labels = orders.stream()
    .flatMap(order -> order.lines().stream()
        .map(line -> order.id() + "/" + line.product()
                       + ":" + line.quantity()))
    .collect(Collectors.toList());
~~~

Demo output:

~~~text
[A/book:2, A/pen:3, C/book:1, C/notebook:2]
~~~

`order.id()` is captured by the inner lambda. That is valid as long as order data stays stable during the pipeline; no external mutable list is needed.

If results are used for further business logic, instead of concatenating `"A/book:2"`, create a **DTO/value object** containing `orderId`, `productId`, and `quantity`. Strings are useful for printing in tests, not ideal as domain models.

### Operations After Flattening

~~~java
List<String> productNames = orders.stream()
    .flatMap(order -> order.lines().stream())
    .map(Line::product)
    .distinct()
    .collect(Collectors.toList());
~~~

`distinct()` removes duplicate names by `equals`. With an ordered source `List` and ordered Stream, the list keeps first-appearance order: `book, pen, notebook`.

~~~java
Map<String, Long> occurrences = orders.stream()
    .flatMap(order -> order.lines().stream())
    .collect(Collectors.groupingBy(
        Line::product, Collectors.counting()));
~~~

Result contents: `book` appears in two order lines, `pen` in one, `notebook` in one. **Counting order lines differs from total quantity sold**: `Line("book",2)` is still **one line**. If you want total quantity per product, replace the downstream collector with `Collectors.summingInt(Line::quantity)`.

### Why Not Nested `forEach`?

~~~java
List<Line> flattened = new ArrayList<>();
orders.forEach(order ->
    order.lines().forEach(flattened::add));
~~~

That can run sequentially, yet it accumulates into an external mutable list, forcing readers to trace loops and side effects. `flatMap(...).collect(...)` expresses the transformation directly and extends cleanly to filtering and statistics. With `parallelStream`, modifying an external `ArrayList` across callbacks also causes data races; `collect` is appropriate.

## 6. `flatMapToInt`, `flatMapToLong`, and `flatMapToDouble`

Besides `Stream.flatMap` producing `Stream<R>`, Java provides variants producing **primitive streams**:

| Method | Mapper Return Type | Result Stream | Common Use |
| --- | --- | --- | --- |
| `flatMap(Function<T,Stream<R>>)` | `Stream<R>` | `Stream<R>` | Objects like Line, String, DTO |
| `flatMapToInt(Function<T,IntStream>)` | `IntStream` | `IntStream` | Quantities, scores, integers |
| `flatMapToLong(Function<T,LongStream>)` | `LongStream` | `LongStream` | Large quantities or longs |
| `flatMapToDouble(Function<T,DoubleStream>)` | `DoubleStream` | `DoubleStream` | Measurements as doubles |

Signatures in the table are simplified for readability; the actual ones include appropriate generic wildcards per Javadoc.

Example summing product quantities across all orders:

~~~java
int quantitySum = orders.stream()
    .flatMapToInt(order -> order.lines().stream()
            .mapToInt(Line::quantity))
    .sum();
// quantitySum = 8
~~~

`Order A` contributes `2+3`, `Order B` contributes `0`, and `Order C` contributes `1+2`; the sum is 8. `flatMapToInt` avoids boxing each primitive `int` into `Integer` as an unnecessary `Stream<Integer>` pipeline would.

### Compared With `flatMap(...).mapToInt(...)`

Also valid:

~~~java
int quantitySum = orders.stream()
    .flatMap(order -> order.lines().stream())
    .mapToInt(Line::quantity)
    .sum();
~~~

Both forms compute the same result. `flatMapToInt` states that the mapper produces a primitive stream directly from each Order; `flatMap` followed by `mapToInt` can be easier to read when you still need to operate on `Line` objects before extracting numbers.

**Do not assume `flatMapToInt` is always faster across every workload.** Differences in object allocation, element count, fusion, and JIT depend on the specific pipeline; choose for clarity and benchmark when optimization matters.

### From One Primitive Stream to Many Primitive Values

`IntStream` itself has `flatMap(IntFunction<? extends IntStream>)`:

~~~java
int[] expanded = IntStream.of(1, 3)
    .flatMap(n -> IntStream.rangeClosed(1, n))
    .toArray();
// expanded = [1, 1, 2, 3]
~~~

This is a **different** API from `Stream<T>.flatMapToInt`: the receiver is `IntStream`, and the mapper produces `IntStream`. Distinguish them by the **type of the Stream on the left**.

## 7. `flatMap` to Split Strings Into Words

A common situation: each line contains multiple words.

~~~java
List<String> lines = Arrays.asList(
    "java stream",
    "",
    "flat map");

List<String> words = lines.stream()
    .filter(s -> !s.isEmpty())
    .flatMap(s -> Arrays.stream(s.split("\\s+")))
    .collect(Collectors.toList());
// ["java", "stream", "flat", "map"]
~~~

`String.split("\\s+")` returns a **`String[]` array**, so `Arrays.stream(...)` is used to create the sub-`Stream<String>`. `filter` drops empty strings first so an empty line does not emit an empty token.

Watch out for real-world data:
- A whitespace-only line does not equal `""`. In Java 8 you can `map(String::trim)` then `filter(s -> !s.isEmpty())` before splitting.
- The regex `\\s+` follows Java regex semantics; Unicode whitespace scope should be decided explicitly in multilingual applications.
- Lines with punctuation, hyphens, or quoted tokens containing whitespace are not always split accurately by `split("\\s+")`. If parsing a structured format, use an appropriate parser.
- `String.split` allocates a temporary array per line; for huge files, measure performance and memory if it actually becomes a bottleneck.

If you want **word frequencies**:

~~~java
Map<String, Long> frequencies = lines.stream()
    .filter(s -> !s.isEmpty())
    .flatMap(s -> Arrays.stream(s.split("\\s+")))
    .collect(Collectors.groupingBy(
        Function.identity(), Collectors.counting()));
~~~

Requires importing `java.util.function.Function`. `Function.identity()` uses the word itself as the key. By default `groupingBy` does not guarantee Map type or key order; if output must be stable, specify a map factory or sort when presenting results.

## 8. Generating Combinations by Nesting `map` Inside `flatMap`

`flatMap` does not only open existing child collections; it also builds **one-to-many** relationships by combination.

~~~java
List<String> pairs = Arrays.asList("A", "B").stream()
    .flatMap(left -> Arrays.asList("1", "2").stream()
        .map(right -> left + right))
    .collect(Collectors.toList());
// ["A1", "A2", "B1", "B2"]
~~~

For each `left`, the mapper creates a sub-Stream from the `right` list. Inside, `map` builds **one pair String per right**. Outside, `flatMap` **concatenates all pairs**.

Functional roles:
- **Inner `map`:** `right -> left + right` is one-to-one.
- **Outer `flatMap`:** one `left` produces two `pairs`.

With `m` left elements and `n` right elements, the result has up to `m*n` elements. A key danger is that a **Cartesian product blows up data size very quickly**; do not materialize millions/billions of pairs into a List without designed budgets and limits. If filtering by a condition, place predicates appropriately in the pipeline or use a more efficient join/index algorithm.

### Limiting Count With `limit`

~~~java
List<String> firstThree = Arrays.asList("A", "B").stream()
    .flatMap(left -> Arrays.asList("1", "2").stream()
        .map(right -> left + right))
    .limit(3)
    .collect(Collectors.toList());
// ["A1", "A2", "B1"]
~~~

With an ordered source and sequential execution, `limit(3)` picks the first three elements in encounter order. However, **do not** rely on callbacks running for every pair before `limit`: `flatMap` is lazy and `limit` short-circuits, so some sub-streams/callbacks may remain unconsumed.

## 9. `flatMap` With `Optional`: Similar Idea, Different API

`java.util.Optional<T>` also has `map` and `flatMap` since Java 8. The "avoid nested containers" idea mirrors Stream, yet `Optional.flatMap`'s mapper **returns an Optional**, not a Stream.

Suppose:

~~~java
static Optional<String> lookupCode(String id) {
    if ("A".equals(id)) return Optional.of("customer-42");
    return Optional.empty();
}
~~~

This is an illustrative method inside a class; in the complete runnable program it is defined identically.

Using `map`:

~~~java
Optional<Optional<String>> nestedCode =
    Optional.of("A").map(FlatMapManyDemo::lookupCode);
// Optional[Optional[customer-42]]
~~~

Because `lookupCode` already returns `Optional<String>`, `Optional.map` wraps it inside another `Optional`.

Using `flatMap`:

~~~java
Optional<String> code =
    Optional.of("A").flatMap(FlatMapManyDemo::lookupCode);
// Optional[customer-42]
~~~

It **does not create a nested Optional**. When key `"Z"` has no data:

~~~java
Optional<String> absent =
    Optional.of("Z").flatMap(FlatMapManyDemo::lookupCode);
// Optional.empty
~~~

**Critical difference regarding null:** `Optional.flatMap` throws `NullPointerException` if the mapper returns **`null`**. A proper mapper must return `Optional.empty()` to represent no result. Meanwhile, **`Stream.flatMap`** has its own rule: if its mapper returns **`null` as a whole Stream**, that value is treated as equivalent to an empty Stream (per Javadoc). Do not extrapolate Stream's rule backward onto Optional.

### One Flattening in Optional and One in Stream

`Optional.flatMap` handles `Optional<Optional<T>>`, while `Stream.flatMap` handles `Stream<Stream<T>>` or `Stream<Collection<T>>` when the mapper opens a collection into a stream. They share the same compositional idea yet **differ in signature and lifecycle**.

If you have a `List<Optional<String>>` and want the present values:
- Java 9+: `optionals.stream().flatMap(Optional::stream)`.
- Java 8: use `optionals.stream().filter(Optional::isPresent).map(Optional::get)` after filtering presence, or use a mapper explicitly returning a 0/1 Stream. Do not call `Optional::stream` in code targeting Java 8, because that method **was added in Java 9**.

## 10. Null Safety and Mapper Design

### 10.1. Null in the Outer Collection

~~~java
List<List<String>> groups = Arrays.asList(
        Arrays.asList("ok"), null, Arrays.asList("done"));
List<String> names = groups.stream()
        .filter(Objects::nonNull)
        .flatMap(List::stream)
        .collect(Collectors.toList());
~~~

Filtering `Objects::nonNull` before `flatMap` removes **null groups** if the data specification allows it. In business models requiring mandatory data, validate and report errors instead of silently discarding them.

### 10.2. Null Inside a Group

~~~java
List<List<String>> groups = Arrays.asList(
        Arrays.asList("a", null, "b"));

List<String> nonNullItems = groups.stream()
        .flatMap(List::stream)
        .filter(Objects::nonNull)
        .collect(Collectors.toList());
// ["a", "b"]
~~~

Here the group is non-null, yet **elements inside** may be null; filter **after** flattening. If the next method is `String::trim`, failing to filter can throw `NullPointerException`.

### 10.3. Mapper Returning Null Instead of a Stream

Under the `Stream.flatMap` contract, if the mapper returns `null` for an element, it is treated as an **empty Stream**. However, this easily confuses readers or hides design bugs:

~~~java
// VALID per Stream.flatMap, but discouraged because it is unclear:
Stream<String> result = source.flatMap(x -> condition(x) ? Stream.of(x) : null);
~~~

This is an illustrative fragment where `source` and `condition` belong to the application. Clearer approach:

~~~java
Stream<String> result = source.flatMap(x ->
        condition(x) ? Stream.of(x) : Stream.<String>empty());
~~~

Or if the intent is simply **keeping or dropping a single element**, `filter` expresses it more directly:

~~~java
Stream<String> result = source.filter(x -> condition(x));
~~~

Do not routinely turn every `filter` into `flatMap`. Good API usage clearly expresses expected cardinality: `filter` for keeping/dropping an existing element; `flatMap` for generating a new set of elements.

### 10.4. Java 9+ Has `Stream.ofNullable`

From Java 9:

~~~java
Stream<String> result = source.flatMap(Stream::ofNullable);
~~~

With `Stream<String> source` containing null elements, this maps each null to 0 elements and each non-null String to 1 element. It avoids writing a ternary with `Stream.empty()`. **Do not label this a Java 8 API**; `FlatMapManyDemo` in Section 11 does not use it.

## 11. Complete Program: Nested Lists, Orders, Primitives, and Optional

The program below uses only Java 8 APIs and includes assertions so it not only prints results but **fails if data is wrong**. It compiles with `javac --release 8` on JDK 17; when run on JDK 17, stdout was verified. Intentionally invalid snippets from other sections **are not included in the runnable file**.

Save as **FlatMapManyDemo.java**:

~~~java
import java.util.*;
import java.util.function.*;
import java.util.stream.*;

public class FlatMapManyDemo {
    static final class Line {
        private final String product;
        private final int quantity;
        Line(String product, int quantity) {
            this.product = product;
            this.quantity = quantity;
        }
        String product() { return product; }
        int quantity() { return quantity; }
    }

    static final class Order {
        private final String id;
        private final List<Line> lines;
        Order(String id, List<Line> lines) {
            this.id = id;
            this.lines = lines;
        }
        String id() { return id; }
        List<Line> lines() { return lines; }
    }

    static Optional<String> lookupCode(String id) {
        if ("A".equals(id)) return Optional.of("customer-42");
        return Optional.empty();
    }

    static void check(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        List<List<String>> groups = Arrays.asList(
                Arrays.asList("Lan", "An"),
                Collections.<String>emptyList(),
                Arrays.asList("Binh", "Lan"));

        List<List<String>> nested = groups.stream()
                .map(group -> group)
                .collect(Collectors.toList());
        List<String> flattened = groups.stream()
                .flatMap(Collection::stream)
                .collect(Collectors.toList());
        List<String> distinct = groups.stream()
                .flatMap(Collection::stream)
                .distinct()
                .collect(Collectors.toList());

        List<Order> orders = Arrays.asList(
                new Order("A", Arrays.asList(
                        new Line("book", 2), new Line("pen", 3))),
                new Order("B", Collections.<Line>emptyList()),
                new Order("C", Arrays.asList(
                        new Line("book", 1), new Line("notebook", 2))));

        List<String> items = orders.stream()
                .flatMap(order -> order.lines().stream()
                        .map(line -> order.id() + "/" + line.product()
                                + ":" + line.quantity()))
                .collect(Collectors.toList());
        int quantitySum = orders.stream()
                .flatMapToInt(order -> order.lines().stream()
                        .mapToInt(Line::quantity))
                .sum();
        List<String> parallelItems = orders.parallelStream()
                .flatMap(order -> order.lines().stream()
                        .map(line -> order.id() + "/" + line.product()))
                .collect(Collectors.toList());

        List<String> words = Arrays.asList("java stream", "", "flat map")
                .stream()
                .filter(s -> !s.isEmpty())
                .flatMap(s -> Arrays.stream(s.split("\\s+")))
                .collect(Collectors.toList());

        List<String> pairs = Arrays.asList("A", "B").stream()
                .flatMap(left -> Arrays.asList("1", "2").stream()
                        .map(right -> left + right))
                .collect(Collectors.toList());

        Optional<Optional<String>> nestedCode =
                Optional.of("A").map(FlatMapManyDemo::lookupCode);
        Optional<String> code =
                Optional.of("A").flatMap(FlatMapManyDemo::lookupCode);
        Optional<String> absent =
                Optional.of("Z").flatMap(FlatMapManyDemo::lookupCode);

        List<String> zeroOneMany = Arrays.asList(0, 1, 3).stream()
                .flatMap(n -> IntStream.rangeClosed(1, n)
                        .mapToObj(i -> "x" + i))
                .collect(Collectors.toList());

        check(flattened.equals(Arrays.asList("Lan", "An", "Binh", "Lan")),
                "flattened");
        check(items.size() == 4 && quantitySum == 8, "order items and sum");
        check(parallelItems.equals(Arrays.asList(
                "A/book", "A/pen", "C/book", "C/notebook")), "parallel order");
        check(code.equals(Optional.of("customer-42")), "optional code");
        check(!absent.isPresent(), "optional absent");
        check(zeroOneMany.equals(Arrays.asList("x1", "x1", "x2", "x3")),
                "zero one many");

        System.out.println("nested=" + nested);
        System.out.println("flat=" + flattened);
        System.out.println("distinct=" + distinct);
        System.out.println("items=" + items);
        System.out.println("quantitySum=" + quantitySum);
        System.out.println("parallelItems=" + parallelItems);
        System.out.println("words=" + words);
        System.out.println("pairs=" + pairs);
        System.out.println("optionalMap=" + nestedCode);
        System.out.println("optionalFlatMap=" + code);
        System.out.println("optionalAbsent=" + absent);
        System.out.println("zeroOneMany=" + zeroOneMany);
        System.out.println("checks=PASS");
    }
}
~~~

Build and run commands:

~~~bash
# On JDK 17+ supporting --release 8
javac --release 8 -encoding UTF-8 FlatMapManyDemo.java
java FlatMapManyDemo
~~~

The build command targets the **Java 8 language/API baseline**, while the runtime is JDK 17 in the verification run. Newer JDK versions may emit a warning that target/source 8 is obsolete; **compiler option warnings do not alter Java 8 Stream API semantics**, and the target JDK in real projects must be checked against applicable support policies.

**Exact verified stdout:**

~~~text
nested=[[Lan, An], [], [Binh, Lan]]
flat=[Lan, An, Binh, Lan]
distinct=[Lan, An, Binh]
items=[A/book:2, A/pen:3, C/book:1, C/notebook:2]
quantitySum=8
parallelItems=[A/book, A/pen, C/book, C/notebook]
words=[java, stream, flat, map]
pairs=[A1, A2, B1, B2]
optionalMap=Optional[Optional[customer-42]]
optionalFlatMap=Optional[customer-42]
optionalAbsent=Optional.empty
zeroOneMany=[x1, x1, x2, x3]
checks=PASS
~~~

### How to Read the Output Top-to-Bottom

1. **`nested`**: `map(group -> group)` does not flatten; the three lists remain three elements. The empty group still occupies a position.
2. **`flat`**: `flatMap(Collection::stream)` extracts each name; element count moves from three groups to four names.
3. **`distinct`**: after flattening, `distinct` drops the repeated `Lan` in the last group; encounter order of the source `List` is preserved in the result.
4. **`items`**: Order A creates two elements, B creates zero elements, C creates two elements. Each line still carries the order ID because the inner mapper captures `order`.
5. **`quantitySum=8`**: `flatMapToInt` concatenates the `IntStream` quantities of each order before summing, needing no external counter.
6. **`parallelItems`**: although callbacks may run on multiple threads, collecting from an ordered `List` source through an ordered pipeline produces results in encounter order; this does not mean the mapper ran sequentially.
7. **`words`**: one line can generate multiple words; empty lines are dropped before splitting.
8. **`pairs`**: with two left items and two right items, the result is four pairs in source order in the demo.
9. **`optionalMap`**: `map` wraps a value that is already an Optional into a nested Optional.
10. **`optionalFlatMap`**: `flatMap` keeps only one Optional layer.
11. **`optionalAbsent`**: a missing key produces `Optional.empty` instead of returning `null`.
12. **`zeroOneMany`**: inputs 0/1/3 emit 0/1/3 elements respectively, illustrating cardinality flexibility.
13. **`checks=PASS`**: all assertions in `main` succeeded; this example checks content, counts, and sums in key cases.

## 12. Ordering, Laziness, and Parallel Streams

### `flatMap` Is a Lazy Intermediate Operation

~~~java
Stream<String> stream = groups.stream().flatMap(List::stream);
// Without a terminal operation, the pipeline is not yet consumed.
List<String> result = stream.collect(Collectors.toList());
~~~

A Stream pipeline does not automatically read every element upon creation. With downstream operations like `findFirst`, `limit`, or `anyMatch`, the program may only need to consume part of the sub-Streams.

Example:

~~~java
Optional<String> first = groups.stream()
    .flatMap(List::stream)
    .filter(s -> s.startsWith("B"))
    .findFirst();
// Optional[Binh]
~~~

Depending on the pipeline, source, and optimizations, intermediate callbacks may not be called for all elements. **Do not use a `flatMap` mapper as an audit hook or side effect expected to run exactly once per element.**

### Encounter Order != Callback Execution Order

With a `List` source having encounter order and a mapper producing ordered sub-Streams from Lists:

~~~java
List<String> result = groups.parallelStream()
    .flatMap(List::stream)
    .collect(Collectors.toList());
~~~

`Collectors.toList()` on an ordered pipeline returns elements in encounter order per its contract. However, sub-Stream creation/reading may run out of order or on different threads. Do not rely on the order of log lines printed from `map` or `peek` in a parallel pipeline.

**A performance note:** `flatMap` can dramatically multiply element counts; if each input produces 1,000 elements and the source has 1 million elements, the output can reach 1 billion. Calling `collect(toList())` on that data will consume massive memory regardless of Stream laziness. Design `limit`, aggregation, batching, or suitable data structures before materializing.

### Stateful/Side-Effecting Mappers Are Unsuitable

Avoid:

~~~java
AtomicInteger seq = new AtomicInteger();
List<String> labeled = groups.parallelStream()
    .flatMap(group -> group.stream()
            .map(name -> seq.incrementAndGet() + ":" + name))
    .collect(Collectors.toList());
~~~

This is an **illustrative anti-pattern**: assigning sequence numbers using a shared mutable counter depends on parallel scheduling and does not reflect source indices. Even though `AtomicInteger` prevents lost increments, it does not provide the desired ordering semantics. If you need source indices, use index-based traversal over stable data or attach indices before flattening.

## 13. How Are Mapped Streams Closed?

According to the **`Stream.flatMap`** Javadoc, each Stream returned by the mapper is **closed after its contents have been placed into the result Stream**. This is especially important when sub-Streams hold resources (file handles, network resources).

Advanced example:

~~~java
try (Stream<Path> paths = Files.list(directory)) {
    List<String> allLines = paths
        .filter(Files::isRegularFile)
        .flatMap(path -> {
            try {
                return Files.lines(path, StandardCharsets.UTF_8);
            } catch (IOException ex) {
                throw new UncheckedIOException(ex);
            }
        })
        .collect(Collectors.toList());
}
~~~

This is **illustrative code inside a method** with variable `directory` (type `Path`) and imports `java.io.*`, `java.nio.file.*`, `java.nio.charset.*`, `java.util.*`, `java.util.stream.*`.

- `Files.list(directory)` returns a `Stream<Path>` **holding a directory resource**, so **the outer stream must be in try-with-resources**.
- Each `Files.lines(path, UTF_8)` returns a `Stream<String>` from a file. `flatMap` has the contract to **close the mapped stream** after processing its contents.
- `Files.lines` can throw checked `IOException` on open, so the lambda must handle or wrap it in `UncheckedIOException`; read errors after opening can also surface as `UncheckedIOException`.
- `collect(toList())` still stores **every line** in RAM; across many large files, this is not optimal.
- `Files.list` can yield symlinks, special files, or entries outside intended scope; `Files::isRegularFile` is a basic filter, not a replacement for security/path-traversal policies.
- If there are multiple files and an error occurs, specify atomicity/partial-result rules clearly rather than ignoring errors and treating data as complete.

**Do not infer** from "`flatMap` closes sub-Streams" that all external resources close automatically. The **source stream of the whole pipeline**, or a reader/socket passed in from outside, must still be managed under its own ownership contract.

### Caveat When a Mapped Stream Is Not a Clean Data Source

A mapped Stream could be created from a resource owned by someone else. If closing the mapped Stream closes that resource, clarify actual ownership to avoid unexpectedly closing a shared reader/socket. With sources like `List.stream()`, there is no external file handle to close, so resource leaks do not arise.

Do not pass a sub-Stream created from an already-consumed/closed Stream instance back into `flatMap`; Streams are **single-use**. A proper mapper must create a validly consumable source per input.

## 14. Is `flatMap` a Direct Stream Concatenation Operation?

`Stream.concat(a, b)` can also join two Streams into one:

~~~java
Stream<String> left = Stream.of("a", "b");
Stream<String> right = Stream.of("c");
Stream<String> joined = Stream.concat(left, right);
~~~

This joins **two known streams**, without needing to derive multiple sub-Streams from each input element. Conversely:

~~~java
List<List<String>> groups = ...;
Stream<String> joined = groups.stream().flatMap(List::stream);
~~~

fits when you have **a collection of elements, each producing a sub-Stream**. `flatMap` is a data transformation via a mapper, not merely a verbose `concat`.

Do not nest `Stream.concat` tens of thousands of times recursively to flatten large datasets; the Javadoc warns that deep concatenation can build deep call chains and unwanted overhead. When you have a collection of sources, `flatMap` is usually more natural.

## 15. Java 9+ and Java 16+: Options That Still Apply

This lesson focuses on Java 8, yet newer APIs can be more concise and are **not deprecated knowledge**.

### 15.1. `Optional.stream()` — Java 9

~~~java
List<Optional<String>> optionals = Arrays.asList(
    Optional.of("a"), Optional.empty(), Optional.of("b"));

List<String> values = optionals.stream()
    .flatMap(Optional::stream)
    .collect(Collectors.toList());
// ["a", "b"]
~~~

`Optional.stream()` from **Java 9** turns a present Optional into a one-element Stream and an empty Optional into an empty Stream. This pairs naturally with `Stream.flatMap`. If targeting Java 8, do not use `Optional::stream`; the same goal can be written as:

~~~java
List<String> values = optionals.stream()
    .filter(Optional::isPresent)
    .map(Optional::get)
    .collect(Collectors.toList());
~~~

`Optional.get()` in this Java 8 snippet is called **after filtering presence**; never call it directly on an Optional that may be empty. In modern code, `Optional::stream` usually expresses intent more cleanly and avoids `get`.

### 15.2. `Stream.ofNullable()` — Java 9

~~~java
Stream<String> names = source.flatMap(Stream::ofNullable);
~~~

If `source` is `Stream<String>` with null elements, each null produces 0 elements and each non-null String produces 1 element. This removes nulls via a one-to-zero/one mapping, though if you simply need filtering, `source.filter(Objects::nonNull)` is also very clear and works from Java 8.

### 15.3. `Collectors.flatMapping()` — Java 9

`Collectors.flatMapping(mapper, downstream)` is a **downstream collector**, not an intermediate method on Stream. It is especially useful when **grouping** and then flattening data **inside each group**.

Conceptual example:

~~~java
Map<String, Set<String>> productsByCustomer = orders.stream()
    .collect(Collectors.groupingBy(
        Order::customerId,
        Collectors.flatMapping(
            order -> order.lines().stream().map(Line::product),
            Collectors.toSet())));
~~~

This **illustration requires a different `Order` than the runnable demo**: the business model here must provide `customerId()`; do not paste this into `FlatMapManyDemo.java` expecting it to compile. The goal is to show **`flatMapping`** as a collector for per-group aggregation. `Collectors.flatMapping` was added in Java 9; in Java 8 you can flatten first or build an appropriate collector depending on the problem.

### 15.4. `Stream.mapMulti()` — Java 16

Since **Java 16**, `Stream.mapMulti` lets a mapper push **0 to many elements via a Consumer** instead of creating a sub-Stream for each element.

Example:

~~~java
List<String> names = groups.stream()
    .<String>mapMulti((group, downstream) ->
        group.forEach(downstream))
    .collect(Collectors.toList());
~~~

`mapMulti` produces the same list of names as `flatMap(Collection::stream)` in the group example. The `<String>` type witness clarifies the result type when the compiler cannot infer enough from the lambda.

Cases where `mapMulti` is helpful:
- Each element emits **very few outputs** (0/1/a few elements).
- You want to avoid creating many short-lived sub-Streams or need imperative control over values emitted to `Consumer`.
- You have element-emitting logic without a natural sub-collection/stream to call `stream()` on.

**Do not assume `mapMulti` is always faster**, and do not use `mapMulti` in code targeting Java 8/11. For a simple `List<List<T>>`, `flatMap(List::stream)` remains highly readable, contractually sound, and sufficient for many applications. When the input genuinely involves sub-`Stream<Resource>` instances requiring lifecycle management, `flatMap` has mapped-stream close semantics, so do not replace it mechanically with `mapMulti`.

### 15.5. `Stream.toList()` — Java 16

From Java 16:

~~~java
List<String> names = groups.stream()
    .flatMap(List::stream)
    .toList();
~~~

`Stream.toList()` returns an **unmodifiable** List. `Collectors.toList()` from Java 8 makes no promise about exact List implementation or mutability. If a specific modifiable list is required, use:

~~~java
List<String> mutable = groups.stream()
    .flatMap(List::stream)
    .collect(Collectors.toCollection(ArrayList::new));
~~~

Choose according to your application's contract, not merely statement brevity.

## 16. Common Mistakes

| Mistake | Why It Is Wrong / Risky | Correct Approach |
| --- | --- | --- |
| Using `map(List::stream)` expecting Strings | Produces `Stream<Stream<String>>` | `flatMap(List::stream)` |
| Passing List directly in `flatMap(group -> group)` | Mapper must return a Stream | `group -> group.stream()` |
| Ignoring empty groups | Result count does not match group count | Think in **0/1/N** cardinality |
| Assuming `flatMap` flattens infinite depths | Flattens only one layer per mapper | Chain another `flatMap` for the next level |
| Calling `List::stream` on a null group | Throws `NullPointerException` | Validate, filter null, or handle per contract |
| Returning `null` as a sub-Stream | `Stream.flatMap` treats as empty, but unclear | Return `Stream.empty()` explicitly |
| Thinking `Optional.flatMap` also accepts null return | `Optional.flatMap` throws `NullPointerException` | Return `Optional.empty()` |
| Calling `Optional::stream` when targeting Java 8 | Added in Java 9 | In Java 8 use filter/map or a Stream-returning mapper |
| Using `Stream.ofNullable` on Java 8 | Added in Java 9 | `filter(Objects::nonNull)` or empty stream |
| Using `mapMulti` on Java 8 | Added in Java 16 | `flatMap` |
| Counting order lines instead of total quantity | Each `Line` can have quantity > 1 | `summingInt`/`flatMapToInt` |
| Discarding parent info then needing it later | `Line` does not know Order ID | Map inside the inner mapper while `order` is in scope |
| Using `flatMap` solely to replace `filter` | Overcomplicates simple keep/drop cases | `filter` |
| Building unbounded Cartesian product then `collect(toList())` | Consumes huge RAM | Limit, aggregate, or use another join/index |
| Using external `ArrayList.add` in parallel stream | Data races / coupling | `collect` |
| Using `peek` to audit in nested pipeline | Callbacks might not run as expected | Separate auditing/side effects explicitly |
| Thinking `parallel` never preserves result order | Encounter order differs from execution order | Check source/order and terminal operation |
| Thinking `collect(toList())` always returns mutable ArrayList | Javadoc makes no guarantee | `toCollection(ArrayList::new)` |
| Thinking `Stream.toList()` existed in Java 8 | Added in Java 16 | Java 8 uses `collect(Collectors.toList())` |
| Reusing an already-consumed sub-Stream | Streams are single-use | Create a fresh Stream per consumption |
| Not managing outer resource streams | Can leak `Files.list`/`Files.lines` | Try-with-resources for resource-backed sources |
| Treating `flatMap` as an automatic CSV/JSON parser | Only concatenates element streams | Use a proper format parser then flatten records |
| Relying on mapper call count to update external state | Optimizations/short-circuiting can alter call counts | Keep mappers stateless; place side effects where contracted |

## 17. Code Review Checklist When Choosing `flatMap`

1. **What is the target cardinality?** Can one input produce 0, 1, or many elements?
2. **What are the source and result types?** Does `Stream<List<T>>` need to become `Stream<T>`?
3. **Does the mapper actually return a `Stream`?** If it returns a Collection or array, was it converted properly?
4. **Is there another nesting level to flatten?** Calling it once only removes one layer per mapper.
5. **Can groups or inner values be null?** Define validation/filtering rather than risking accidental NPE.
6. **Is parent metadata needed?** If so, build a DTO from `order` and `line` while both are visible to the inner mapper.
7. **Do we need record count or total quantity?** Distinguish `count()` from `sum()/summingInt()`.
8. **How large can the result grow?** Check fan-out/Cartesian product risks and memory when collecting.
9. **Are primitive specializations needed?** Would `flatMapToInt`/`ToLong`/`ToDouble` fit better?
10. **Are there side effects in the mapper?** Ensure non-interference and statelessness.
11. **Is the source ordered and is order required?** Do not confuse encounter order with execution order.
12. **Does the pipeline short-circuit?** Do not rely on side effects expecting every element to be processed.
13. **Does a mapped Stream hold file/network resources?** Understand close semantics and ownership of the outer stream.
14. **What is the target JDK?** Java 8 has `flatMap`; Java 9 has `Optional.stream`/`ofNullable`; Java 16 has `mapMulti`/`Stream.toList`.
15. **Would `filter` or `map` be clearer?** Do not use `flatMap` for a task that is not truly one-to-many.
16. **Do assertions test empty groups, single-element groups, and multi-element groups?** These are essential edge cases.
17. **Could edge-case data be mutated concurrently?** Keep the source stable and avoid mutating collections inside the mapper.
18. **Does the final output need List/Set/Map or just a single value?** Pick the terminal operation by contract instead of collecting everything unconditionally.

## 18. Practice Exercises

1. Given `List<List<Integer>>` containing an empty group, a one-number group, and a three-number group, write `flatMap(List::stream)` and assert the exact element count.
2. Write both `map(List::stream)` and `flatMap(List::stream)` on the same data, noting the static types of both results. Why does one produce `Stream<Stream<T>>`?
3. Given three orders with one order having no lines, use `flatMap` to extract all `Line` items and sum `quantity` using `mapToInt`.
4. To get only a unique list of product IDs: chain `flatMap`, `map`, and `distinct`. What encounter order does the result have on an ordered List source?
5. Preserve `orderId` while flattening line items by creating a DTO holding `orderId` and `lineId`.
6. Convert a `List<String>` where each line has multiple words into `Stream<String>` via `Arrays.stream(line.split(...))`. Handle empty lines and whitespace.
7. Build a Cartesian product from `List<String> letters` and `List<Integer> numbers` using `flatMap` with nested `map`. If both lists have 1,000 elements, how large is the result?
8. Write `Optional<String> findValue(String key)`; compare `Optional.map` and `Optional.flatMap` when the mapper already returns an Optional.
9. Explain why `Optional.flatMap(x -> null)` is not equivalent to `Stream.flatMap(x -> null)`.
10. Create a `List<List<String>>` containing a null group and a null element inside another group; design two null checks in their proper positions.
11. Replace a `flatMap(...).mapToInt(...).sum()` pipeline with `flatMapToInt(...).sum()`. Which expresses intent more clearly?
12. Write a pipeline with `limit(3)` after `flatMap`; explain why the mapper is not required to run for every source element.
13. Use `parallelStream` to flatten an ordered List and collect into a List; distinguish result ordering from callback execution ordering.
14. Using Java 9+, replace filtering `List<Optional<String>>` with `flatMap(Optional::stream)`. Why can't this be used when targeting Java 8?
15. Using Java 16+, try `mapMulti` emitting 0/n elements instead of `flatMap`; evaluate readability benefits on sample data.
16. Create a text file from a `Path` and use `flatMap(path -> Files.lines(path))` inside a `Files.list` pipeline (handling `IOException`). Who closes the outer resource and who closes mapped streams?
17. Given `List<List<List<String>>>`, perform two consecutive `flatMap` calls and show the Stream no longer contains any List layer.
18. Count word frequencies across multiple sentences using `flatMap` + `groupingBy` + `counting`. If you don't need all words in RAM, how do terminal reductions help?
19. Build unit tests explicitly covering **0, 1, and many** outputs from a mapper. Why is testing only two-element groups insufficient?
20. Explain why `Collectors.toList()` does not guarantee modifiability, whereas `Stream.toList()` (Java 16+) returns an unmodifiable result.

## 19. Official and Current Documentation

- [Oracle Java SE 17 — `Stream.flatMap`, `flatMapToInt`, and overloads](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 26 — Stream API and mapped stream lifecycle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 17 — `Optional.map` and `Optional.flatMap`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Optional.html)
- [Oracle Java SE 17 — `IntStream.flatMap`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/IntStream.html)
- [Oracle Java SE 17 — `Collectors`, `groupingBy`, and `counting`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Collectors.html)
- [Oracle Java SE 17 — `Stream.mapMulti` (Java 16+)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html#mapMulti(java.util.function.BiConsumer))
- [Oracle Java SE 17 — `Stream.ofNullable`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html#ofNullable(T))
- [Oracle Java SE 17 — `Optional.stream`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Optional.html#stream())
- [Oracle Java SE 17 — Stream package: non-interference and statelessness](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/package-summary.html)

**Conclusion:** `flatMap` is used when **each element can produce 0, 1, or many elements**, and you want the output **flattened into a single Stream**. For nested collections, it turns `Stream<List<T>>` into `Stream<T>` via `List::stream`; for orders, it turns `Stream<Order>` into `Stream<Line>`; for `Optional`, it avoids nested Optionals. Prefer pure/stateless mappers, handle nulls according to context, understand mapped-stream close semantics, keep output sizes under control, and pick an appropriate terminal operation. These rules remain the solid foundation of Java Streams today.
