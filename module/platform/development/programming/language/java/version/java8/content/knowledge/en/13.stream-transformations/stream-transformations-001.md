# `filter` and Element Selection in Java Streams

## 1. Goal: Selecting the Right Elements Without Confusing It With Data Transformation

In the Java Stream API, **`filter(Predicate<? super T>)`** is an intermediate operation that **retains** elements satisfying a condition. Available since **Java 8**, it remains widely used in modern Java and is one of the most readable tools for expressing the requirement "select matching elements."

For example, given a list of scores, keep only passing scores of 5 or above:

~~~java
// Illustrative snippet inside a method on JDK 17+.
List<Integer> scores = List.of(3, 8, 5, 2, 10);

List<Integer> passed = scores.stream()
        .filter(score -> score >= 5)
        .toList();

// passed = [8, 5, 10]
~~~

Step-by-step explanation:

1. `scores` is the data **source**.
2. `scores.stream()` creates a `Stream<Integer>` from the source.
3. `filter(score -> score >= 5)` keeps elements for which the condition returns `true` and discards elements for which it returns `false`.
4. `toList()` is a **terminal operation** that triggers pipeline evaluation and collects the results into a `List<Integer>`.
5. The source `scores` does not have elements deleted because of `filter`; the result is a separate list data structure.

**Common pitfall:** `filter` **does not mutate data on its own** and **does not convert** an element into another value. If you want to convert a `String` into a number, uppercase a name, or map an object to a DTO, that is the job of `map` or an appropriate transformation operation.

**Versions:** `Stream.filter`, `Predicate`, and `Collectors.toList()` have existed since Java 8; `List.of` since Java 9; `Stream.toList()` since Java 16. Standalone runnable programs in this lesson use JDK 17+ and clearly note differences so newer APIs are not misattributed to original Java 8.

## 2. Signature, Understanding `Predicate`, and the `true`/`false` Rule

In essence, the signature is:

~~~java
Stream<T> filter(Predicate<? super T> predicate);
~~~

It accepts a `Predicate` and returns a `Stream<T>`. It does not change type `T` to another type, because its primary role is to **select a subset of elements** according to a condition.

`java.util.function.Predicate<T>` is a functional interface with the abstract method:

~~~java
boolean test(T value);
~~~

Because `Predicate` is a functional interface, you can pass a **lambda**, a **method reference**, or an object implementing `Predicate`.

Semantically equivalent examples:

~~~java
// Illustrative snippet, importing Predicate and Stream:
Predicate<String> nonEmpty = text -> !text.isEmpty();

Stream.of("a", "", "bb")
        .filter(nonEmpty)
        .toList(); // [a, bb]

Stream.of("a", "", "bb")
        .filter(text -> !text.isEmpty())
        .toList(); // [a, bb]
~~~

When `predicate.test(element)` returns:

- **`true`**: the element is **retained** and can proceed to the next operation.
- **`false`**: the element is **excluded from the downstream pipeline**.
- **throws an exception**: pipeline evaluation is typically aborted and the exception propagates according to the caller/terminal rules; there is no automatic `false` fallback.

For example, `filter(x -> x > 0)` on `[-2, 0, 5]` keeps `5`; the condition does not need to return an object, list, `Optional`, or string. It must return a `boolean` result after applicable conversion.

### `filter` Is Not an `if` Over the Entire Collection

Each time the predicate is evaluated, its input is **one element**, not the whole `List`. If you need to test a property of the whole set, use a terminal such as `allMatch`, `anyMatch`, `count`, or a collector depending on the requirement. `filter` can be chained with those terminals, but by itself it only produces a Stream describing the elements allowed to pass through.

### What Does `? super T` Mean?

If the stream is `Stream<Child>`, a `Predicate<Parent>` can still be used when `Child extends Parent`, because the predicate is capable of testing any `Child` instance as a `Parent`.

~~~java
// Illustrative snippet; Animal and Dog are defined here:
class Animal {}
class Dog extends Animal {}

Predicate<Animal> exists = animal -> animal != null;
List<Dog> dogs = List.of(new Dog());

long count = dogs.stream()
        .filter(exists)
        .count(); // 1
~~~

This is a small example of **contravariance on the input parameter**; there is no need for pointless casts just to filter a subtype using a condition written for a supertype.

## 3. `filter` Is Intermediate and Typically Lazy

A snippet like:

~~~java
Stream<Integer> prepared = Stream.of(1, 2, 3)
        .filter(n -> {
            System.out.println("test " + n);
            return n > 1;
        });
~~~

only **builds the pipeline**. For standard Streams, the `test ...` lines are not printed immediately when `prepared` is assigned. Only when an appropriate terminal operation such as `prepared.toList()` is invoked does the runtime need to determine which elements pass the filter.

This is called **lazy evaluation** of an intermediate operation. It allows the JVM to pipeline operations, fusing filtering and transformations instead of necessarily allocating a temporary `List` after each stage.

However, **laziness does not guarantee that the predicate is called exactly once on every source element in every pipeline**. With short-circuiting terminals, the Stream may stop early; with metadata-based optimizations, some operations may be skipped if the final result does not require traversing elements. Do not design business logic around a specific predicate always being invoked exactly N times.

### A Terminal Triggers Evaluation

~~~java
List<Integer> result = Stream.of(1, 2, 3)
        .filter(n -> n > 1)
        .toList(); // [2, 3]
~~~

`toList` requires constructing the result list, so `filter` must determine which elements are kept. However, when using terminals like `findFirst` or `anyMatch`, the pipeline only needs to inspect enough elements to determine the answer, without necessarily traversing them all.

## 4. Standalone Example 1 — Filtering Objects by Multiple Attributes

Create the file **FilterProductsDemo.java**:

~~~java
import java.util.List;

public class FilterProductsDemo {

    record Product(String name, int price, boolean available) {}

    public static void main(String[] args) {
        List<Product> products = List.of(
                new Product("Pen", 12, true),
                new Product("Notebook", 85, true),
                new Product("Bag", 240, true),
                new Product("Pencil", 5, false),
                new Product("Folder", 40, true));

        List<String> selected = products.stream()
                .filter(p -> p.available() && p.price() <= 100)
                .map(Product::name)
                .toList();

        System.out.println("selected=" + selected);
        System.out.println("source-size=" + products.size());
        System.out.println("selected-count=" + selected.size());
    }
}
~~~

Compile and run on JDK 17+ (`record` was standardized in Java 16):

~~~bash
javac FilterProductsDemo.java
java FilterProductsDemo
~~~

**Exact stdout:**

~~~text
selected=[Pen, Notebook, Folder]
source-size=5
selected-count=3
~~~

Analysis:

1. `products.stream()` pulls the five products.
2. `filter(p -> p.available() && p.price() <= 100)` keeps `Pen`, `Notebook`, and `Folder`. `Bag` is excluded because its price is 240, and `Pencil` is not available.
3. `map(Product::name)` is what **transforms** `Product` into `String`. Do not confuse the role of `filter` with `map`.
4. `toList()` collects the names in the encounter order of the source `List`; it does not sort by name or price automatically.
5. `products` still has size 5 after the pipeline. `filter` does not remove elements from the original collection.

If business logic needs the full `Product` list, omit `map(Product::name)` and keep `Stream<Product>` until the terminal. Only transform to names when that is the output contract.

## 5. Chaining Multiple `filter` Calls or Combining Into One Predicate?

The following two forms are equivalent in terms of the selected element set for pure, side-effect-free conditions:

~~~java
// Illustrative snippet:
orders.stream()
        .filter(Order::isPaid)
        .filter(order -> order.total() >= 100)
        .toList();
~~~

and:

~~~java
// Illustrative snippet:
orders.stream()
        .filter(order -> order.isPaid() && order.total() >= 100)
        .toList();
~~~

**Readability** is the deciding factor. Chaining two `filter` calls often gives each condition its own name or meaning; combining into one `filter` can be shorter when the conditions belong to the same business rule.

Do not assume every predicate was invoked on every element in every `filter`. In a sequential pipeline, an element rejected by an earlier filter never reaches a later filter. With the `&&` expression, Java short-circuits the right-hand side if the left-hand side is false. Provided the predicates are pure and side-effect-free, both approaches accurately express the selection intent.

### Using `Predicate.and`, `or`, `negate`

`Predicate` has supported composing conditions since Java 8:

~~~java
// Illustrative snippet, importing java.util.function.Predicate:
Predicate<String> nonBlank = s -> s != null && !s.isBlank();
Predicate<String> longEnough = s -> s.length() >= 4;

Predicate<String> accepted = nonBlank.and(longEnough);

List<String> result = values.stream()
        .filter(accepted)
        .toList();
~~~

`and` combines with logical AND and short-circuiting; `or` is logical OR; `negate` inverts the result. With `nonBlank.and(longEnough)`, a `null` is rejected first so `longEnough` is not invoked on null.

When multiple configurable conditions exist, giving meaningful names to `Predicate` instances lets you unit test each rule instead of writing a long, hard-to-read lambda.

## 6. Does `filter` Preserve Order?

For an **ordered stream**, `filter` preserves the **encounter order** of elements passing the condition. It does not reverse order, sort, or reorder elements on its own.

Example:

~~~java
List<Integer> result = List.of(8, 3, 6, 1, 4).stream()
        .filter(n -> n % 2 == 0)
        .toList();

// [8, 6, 4], not automatically reordered to [4, 6, 8]
~~~

Many sources have a well-defined encounter order, such as `List.stream()`, `Stream.of(...)`, and `IntStream.range(...)`. However, **not every source** has a guaranteed encounter order, such as certain `Set` implementations or a stream marked `unordered()`. If the source has no order, you cannot demand that `filter` "preserve an order" the source never promised.

### `filter` and `sorted` Are Two Different Operations

~~~java
List<Integer> result = List.of(8, 3, 6, 1, 4).stream()
        .filter(n -> n % 2 == 0)
        .sorted()
        .toList();

// [4, 6, 8]
~~~

`sorted()` is responsible for sorting; `filter()` only decides keep/drop. If you want ordering by custom criteria, use `sorted(Comparator)`.

### Filter Before or After `limit`?

This is an important semantic distinction:

~~~java
List<Integer> source = List.of(9, 2, 8, 3, 4);

List<Integer> a = source.stream()
        .filter(n -> n % 2 == 0)
        .limit(2)
        .toList(); // [2, 8]

List<Integer> b = source.stream()
        .limit(2)
        .filter(n -> n % 2 == 0)
        .toList(); // [2]
~~~

Filtering first and limiting to two elements **matching the condition** differs from limiting to two **source** elements and then filtering. The order of intermediate operations can change the result, even though each operation is valid.

## 7. Null: `filter` Does Not Automatically Discard Null Elements

A Stream can contain null if the source permits it. For example, `Arrays.asList("An", null, "Binh")` is a list containing null. Passing null to `filter(String::isBlank)` or `map(String::trim)` will throw `NullPointerException`.

If the contract requires excluding null:

~~~java
// Illustrative snippet:
List<String> cleaned = values.stream()
        .filter(java.util.Objects::nonNull)
        .map(String::trim)
        .filter(s -> !s.isBlank())
        .toList();
~~~

The key point is the order:

1. **Filter out null first** to avoid invoking instance methods on null.
2. Trim whitespace after confirming the element is non-null.
3. Filter out empty/blank strings after normalization.
4. Collect the results.

If you move `map(String::trim)` before `filter(Objects::nonNull)`, the program can fail before reaching the null filter. Sometimes `Objects::nonNull` is unnecessary if the source contract already guarantees non-null elements; avoid adding redundant checks without a clear requirement.

### Difference Between `isEmpty()` and `isBlank()`

- `"   ".isEmpty()` returns **false**, because the string still contains characters.
- `"   ".isBlank()` returns **true**, because it consists only of whitespace as defined by Java.
- `String.isBlank()` was added in Java 11 and remains suitable on JDK 17+.

If the actual target is Java 8, you can choose a specific rule such as `s.trim().isEmpty()`, while recognizing that `trim` and `isBlank` are **not completely synonymous** for all Unicode characters. Avoid silently changing semantics when targeting an older version.

## 8. Standalone Example 2 — Null, Trim, Blank, and Distinct

Create the file **FilterNullAndBlankDemo.java**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class FilterNullAndBlankDemo {

    public static void main(String[] args) {
        List<String> source = Arrays.asList(
                " An ", null, "", "   ", "Binh", "An");

        List<String> cleaned = source.stream()
                .filter(Objects::nonNull)
                .map(String::trim)
                .filter(s -> !s.isBlank())
                .distinct()
                .toList();

        long nonNullCount = source.stream()
                .filter(Objects::nonNull)
                .count();

        System.out.println("source-size=" + source.size());
        System.out.println("non-null=" + nonNullCount);
        System.out.println("cleaned=" + cleaned);
    }
}
~~~

Run with JDK 17+:

~~~bash
javac FilterNullAndBlankDemo.java
java FilterNullAndBlankDemo
~~~

**Exact stdout:**

~~~text
source-size=6
non-null=5
cleaned=[An, Binh]
~~~

Explanation:

- `Arrays.asList` allows a null element in this example.
- `Objects::nonNull` removes one null element, leaving five elements.
- `map(String::trim)` turns `" An "` into `"An"` and `"   "` into `""`.
- `filter(s -> !s.isBlank())` removes empty/blank strings.
- `distinct()` removes the duplicate `"An"`, keeping the first occurrence in the List's encounter order.
- `source` still has six elements; filtering does not mutate the source collection.

If the requirement is to **keep duplicates** after normalization, omit `distinct`. If you need to **preserve original positions** or report errors for individual null rows, preserve index/metadata rather than returning only a filtered list of Strings.

## 9. How `filter` Differs From `map`, `flatMap`, `distinct`, and `takeWhile`

These operations are frequently chained together, yet they do not substitute directly for one another.

| Operation | Input → Output | Responsibility |
| --- | --- | --- |
| `filter(predicate)` | Keeps or drops each element | Element selection |
| `map(function)` | Produces another value per element | Value or type transformation |
| `flatMap(function)` | One element becomes 0 or more elements via a sub-Stream | Flattening data |
| `distinct()` | Keeps non-duplicate elements | Deduplication via `equals` |
| `sorted()` | Changes order via comparator/natural order | Sorting |
| `limit(n)` | Takes at most n elements | Size limiting |
| `skip(n)` | Skips the first n elements | Skipping a prefix |
| `takeWhile(predicate)` | Takes the contiguous prefix while satisfied | Stops at the first false condition on an ordered stream |
| `dropWhile(predicate)` | Drops the contiguous prefix while satisfied | Keeps the remainder after the prefix |

`takeWhile` and `dropWhile` were added in Java 9; do not mistake them for Java 8 APIs.

### `filter` Is Not `takeWhile`

~~~java
List<Integer> nums = List.of(1, 2, 5, 3, 4);

List<Integer> filtered = nums.stream()
        .filter(n -> n < 5)
        .toList(); // [1, 2, 3, 4]

List<Integer> prefix = nums.stream()
        .takeWhile(n -> n < 5)
        .toList(); // [1, 2]
~~~

On an ordered stream, `filter` can still select matching elements **after** a non-matching element; `takeWhile` only takes the **contiguous prefix**. If you substitute `takeWhile` for `filter` without proving the data is monotonically ordered with respect to the condition, the results will differ.

### `filter` Cannot Split Into Two Lists in One Pass

If the requirement is to partition data into two groups (**passing / failing**), you can run two separate streams with `filter(predicate)` and `filter(predicate.negate())`, or use a `partitioningBy(predicate)` collector to gather both branches in a single terminal operation.

Example:

~~~java
// Illustrative snippet:
Map<Boolean, List<Integer>> parts =
        numbers.stream()
                .collect(Collectors.partitioningBy(
                        n -> n >= 5));
~~~

`partitioningBy` returns a map grouped by boolean `true`/`false`; this is **result aggregation**, unlike `filter` which produces a single subset.

## 10. `filter` and Selecting One Element: `findFirst`, `findAny`

Many tasks do not need a full list: "find **one** matching product", "get the **first** valid element", or "check whether an invalid element exists."

With an ordered stream:

~~~java
Optional<Integer> first = Stream.of(3, 8, 4, 9)
        .filter(n -> n % 2 == 0)
        .findFirst();

// Optional[8]
~~~

`filter` keeps even numbers, and `findFirst` takes the first element in encounter order. There is no need to collect into a `List` just to grab index 0.

Several terminals allow early stopping:

- `findFirst()`: returns `Optional<T>`, meaning the first element in encounter order if the stream is ordered.
- `findAny()`: returns `Optional<T>`, allowed to pick any matching element. Do not assume it always equals `findFirst`, especially in parallel pipelines.
- `anyMatch(predicate)`: returns boolean and can stop as soon as one matching element is found.
- `allMatch(predicate)`: returns boolean and can stop upon encountering an element that fails.
- `noneMatch(predicate)`: returns boolean and can stop upon encountering a matching element.

If you only need to know **whether any match exists**, `anyMatch` is usually clearer than `filter(predicate).findFirst().isPresent()`. Both share a similar goal, but `anyMatch` directly expresses an existence check.

### Do Not Call `findFirst().get()` Without Checking for Empty

If no element passes the filter, `findFirst` returns `Optional.empty()`, and `get()` throws `NoSuchElementException`. Use `orElse`, `orElseGet`, `orElseThrow`, or pass the `Optional` back to the caller as contracted.

`findFirst` on a stream whose selected element is null can throw `NullPointerException`, because `Optional` cannot hold null. If data may contain nulls, filter with `Objects::nonNull` first.

## 11. Standalone Example 3 — Laziness and Short-Circuiting When Selecting an Element

Create the file **FilterLazyFindDemo.java**:

~~~java
import java.util.Optional;
import java.util.stream.Stream;

public class FilterLazyFindDemo {

    public static void main(String[] args) {
        System.out.println("build");

        Stream<Integer> prepared = Stream.of(1, 2, 3, 4, 5, 6)
                .filter(n -> {
                    System.out.println("checking=" + n);
                    return n > 2 && n % 2 == 0;
                });

        System.out.println("before-terminal");

        Optional<Integer> first = prepared.findFirst();
        System.out.println("first=" + first.orElse(-1));
    }
}
~~~

Compile/run:

~~~bash
javac FilterLazyFindDemo.java
java FilterLazyFindDemo
~~~

**Exact stdout:**

~~~text
build
before-terminal
checking=1
checking=2
checking=3
checking=4
first=4
~~~

This is a **sequential pipeline with encounter order**. When `findFirst` is called, the predicate checks elements sequentially; `1, 2, 3` fail, `4` passes so the terminal can return immediately. `5` and `6` are not evaluated in this program.

Do not turn printing logs inside a predicate into a business contract. In pipelines with parallelism or other optimizations, the invocation count and execution order of side effects cannot be naively inferred from result encounter order.

## 12. `filter(...).count()` vs. `anyMatch(...)`

Suppose you need to check whether any negative number exists.

Approach A:

~~~java
boolean hasNegative = numbers.stream()
        .filter(n -> n < 0)
        .count() > 0;
~~~

Approach B:

~~~java
boolean hasNegative = numbers.stream()
        .anyMatch(n -> n < 0);
~~~

With pure conditions and suitable data, both approaches yield the same boolean answer, yet **B expresses intent more clearly and can stop early** upon finding a negative element. `count()` is meant for counting elements; if you genuinely need the count of negative elements, use `filter` followed by `count`.

### `filter` Does Not Have to Exhaust the Source

Chaining `filter` with `limit` or a short-circuiting terminal allows the pipeline to stop before traversing everything:

~~~java
List<Integer> firstThreeEven =
        IntStream.rangeClosed(1, 1000)
                .filter(n -> n % 2 == 0)
                .limit(3)
                .boxed()
                .toList();
// [2, 4, 6]
~~~

For taking the first three even numbers, there is no business reason to inspect all of 1..1000 once enough results are found. `limit(3)` is a **short-circuiting intermediate operation**, while `toList` is the terminal.

Do not assume functions passed to intermediate operations are necessarily called once for every source element. Having side effects inside `filter`, `peek`, or `map` makes result reasoning and invocation counts unreliable.

## 13. Using Named `Predicate` Helpers as Business Conditions Grow

A very long lambda can obscure requirements. Instead of:

~~~java
// Illustrative snippet:
orders.stream()
    .filter(o -> o != null && o.paid()
            && o.amount() >= 100
            && o.category() != null
            && !o.category().isBlank())
    .toList();
~~~

you can extract rules into named helpers:

~~~java
// Illustrative snippet:
static boolean isPaid(Order order) {
    return order != null && order.paid();
}

static boolean hasValidAmount(Order order) {
    return order.amount() >= 100;
}

static boolean hasCategory(Order order) {
    return order.category() != null
            && !order.category().isBlank();
}
~~~

Then:

~~~java
// Illustrative snippet in the same class:
List<Order> selected = orders.stream()
        .filter(MyRules::isPaid)
        .filter(MyRules::hasValidAmount)
        .filter(MyRules::hasCategory)
        .toList();
~~~

`MyRules` is an illustrative class name containing the helpers; the code only runs when the corresponding class and `Order` exist. Extracting helpers lets you test each rule independently, avoids duplicating logic across pipelines, and reduces lambda length.

When using `Predicate.and`, remember that **short-circuit order matters for null safety**. Null-checking conditions must come before conditions that access properties.

### Don't Force Every Condition Into a Stream When a Loop Is Clearer

When an operation needs per-element `try/catch`, `break`, `continue`, state updates, or multiple ordered side effects, a sequential loop can be easier to understand. There is no rule saying "modern Java must use Streams" for every selection.

## 14. Standalone Example 4 — Reusing Predicates, Filtering, and Set Testing

Create the file **FilterPredicateCompositionDemo.java**:

~~~java
import java.util.List;
import java.util.function.Predicate;

public class FilterPredicateCompositionDemo {

    public static void main(String[] args) {
        List<String> source = List.of(
                "Java", "go", "Stream", "Java 8", "API");

        Predicate<String> longEnough =
                text -> text.length() >= 4;
        Predicate<String> hasA =
                text -> text.toLowerCase(
                        java.util.Locale.ROOT).contains("a");

        Predicate<String> selectedRule =
                longEnough.and(hasA);

        List<String> selected = source.stream()
                .filter(selectedRule)
                .toList();

        List<String> rejected = source.stream()
                .filter(selectedRule.negate())
                .toList();

        boolean anySelected = source.stream()
                .anyMatch(selectedRule);

        boolean allSelected = source.stream()
                .allMatch(selectedRule);

        System.out.println("selected=" + selected);
        System.out.println("rejected=" + rejected);
        System.out.println("any=" + anySelected);
        System.out.println("all=" + allSelected);
    }
}
~~~

Run command:

~~~bash
javac FilterPredicateCompositionDemo.java
java FilterPredicateCompositionDemo
~~~

**Exact stdout:**

~~~text
selected=[Java, Java 8]
rejected=[go, Stream, API]
any=true
all=false
~~~

Explanation for each string:

- `"Java"`: length 4, contains `a`, kept.
- `"go"`: length 2, fails `longEnough`; `hasA` does not need to be evaluated because `and` short-circuits.
- `"Stream"`: length 6, but does not contain `a`, rejected.
- `"Java 8"`: length 6, contains `a`, kept.
- `"API"`: length 3, so rejected despite having `A`.

`negate()` creates a predicate with the inverted result to select elements that do not match. Calling `source.stream()` multiple times is valid because these are **fresh streams from the List**, not reusing an already-consumed Stream.

If `source` can contain null, these example predicates are **not null-safe**. Handle null up front or define a composite predicate guarding instance method calls.

## 15. Primitive Streams: `IntStream.filter`, `LongStream.filter`, `DoubleStream.filter`

Not every filtering operation needs `Stream<Integer>`. Java provides primitive streams:

- `IntStream.filter(IntPredicate)`
- `LongStream.filter(LongPredicate)`
- `DoubleStream.filter(DoublePredicate)`

Example:

~~~java
int sum = java.util.stream.IntStream.rangeClosed(1, 10)
        .filter(n -> n % 2 == 0)
        .sum(); // 2 + 4 + 6 + 8 + 10 = 30
~~~

`IntStream` holds primitive `int` values and provides terminals like `sum`, `average`, `summaryStatistics`, and `count`. For numeric processing, it can reduce boxing compared to using `Stream<Integer>` for every operation.

Primitive streams are not automatically faster in every situation; if performance is a goal, benchmark on real data and JVM. Arithmetic operations still require checking for overflow: `IntStream.sum()` returns `int`, and does not widen to `long` automatically if the sum exceeds the limit.

### `filter` Does Not Change Range Source Bounds

`IntStream.rangeClosed(1,10)` generates 1..10; `filter(n -> n % 2 == 0)` keeps 2, 4, 6, 8, 10. Do not read this as if `rangeClosed` itself generates a step of 2. If you want a sequence with an explicit step and count, use `map`, `iterate`, or another suitable approach.

## 16. Standalone Example 5 — Filtering Numbers, Sum, Count, and Preserving Order

Create the file **IntFilterDemo.java**:

~~~java
import java.util.List;
import java.util.stream.IntStream;

public class IntFilterDemo {

    public static void main(String[] args) {
        int sum = IntStream.rangeClosed(1, 12)
                .filter(n -> n % 3 == 0)
                .sum();

        long count = IntStream.rangeClosed(1, 12)
                .filter(n -> n % 3 == 0)
                .count();

        List<Integer> selected =
                IntStream.rangeClosed(1, 12)
                        .filter(n -> n % 3 == 0)
                        .boxed()
                        .toList();

        System.out.println("selected=" + selected);
        System.out.println("count=" + count);
        System.out.println("sum=" + sum);
    }
}
~~~

Run with JDK 17+:

~~~bash
javac IntFilterDemo.java
java IntFilterDemo
~~~

Exact stdout:

~~~text
selected=[3, 6, 9, 12]
count=4
sum=30
~~~

The three terminals here operate on **three independently created streams** from `rangeClosed`. Do not call `sum()`, `count()`, and `boxed().toList()` sequentially on the same already-consumed `IntStream` instance.

`boxed()` converts a primitive stream into a `Stream<Integer>` to collect an object list. If you only need the sum or count, omit `boxed()` to keep the pipeline simpler.

## 17. Grouping After Filtering: From Subset to Aggregated Results

A common use case: from orders, **select only paid orders meeting a minimum amount**, then **sum by group**. `filter` acts as the data gate; `collect` is the terminal that organizes the result.

~~~java
// Illustrative snippet; requires Order with paid(), amount(), group().
Map<String, Integer> totals = orders.stream()
        .filter(Order::paid)
        .filter(o -> o.amount() >= 30)
        .collect(Collectors.groupingBy(
                Order::group,
                TreeMap::new,
                Collectors.summingInt(Order::amount)));
~~~

`filter` does not build the Map. It only decides which orders are passed to `groupingBy`. The collector groups by category and sums the amounts.

When using `groupingBy` in production, specify rules for null keys, map ordering, potential arithmetic overflow on sums, and mutability contracts. Do not assume the default collector always returns a `TreeMap`; if stable key ordering is required, provide an appropriate map factory.

## 18. Standalone Example 6 — `filter` Then `collect` by Group

Create the file **FilterOrdersDemo.java**:

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class FilterOrdersDemo {

    record Order(String group, int amount, boolean paid) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("book", 80, true),
                new Order("book", 200, false),
                new Order("pen", 20, true),
                new Order("pen", 30, true),
                new Order("book", 120, true));

        Map<String, Integer> totals = orders.stream()
                .filter(Order::paid)
                .filter(order -> order.amount() >= 30)
                .collect(Collectors.groupingBy(
                        Order::group,
                        TreeMap::new,
                        Collectors.summingInt(Order::amount)));

        long acceptedCount = orders.stream()
                .filter(Order::paid)
                .filter(order -> order.amount() >= 30)
                .count();

        System.out.println("totals=" + totals);
        System.out.println("accepted-count=" + acceptedCount);
        System.out.println("original-count=" + orders.size());
    }
}
~~~

Compile/run on JDK 17+:

~~~bash
javac FilterOrdersDemo.java
java FilterOrdersDemo
~~~

**Exact stdout:**

~~~text
totals={book=200, pen=30}
accepted-count=3
original-count=5
~~~

Orders `book/80`, `pen/30`, and `book/120` satisfy both conditions. `book/200` is unpaid and `pen/20` is below the threshold, so both are excluded. `TreeMap` keeps key ordering deterministic in natural order when printed.

Worth noting: `filter(Order::paid)` does not mean "delete unpaid orders from the collection," nor does it throw an error upon seeing an unpaid order. It simply keeps that order from **continuing downstream** in the pipeline being evaluated.

## 19. Choosing Meaningful Conditions and Testing Inclusive/Exclusive Boundaries

Most `filter` bugs do not come from the API, but from **wrong conditions**:

- `price > 100` differs from `price >= 100`.
- `age < 18` differs from `age <= 18`.
- `date.isAfter(start)` differs from "from `start` onward" (you must include equality with `start` if inclusive is required).
- `status.equals("ACTIVE")` can throw NPE if `status` is null; `"ACTIVE".equals(status)` is null-safe in that comparison context.
- `text.contains("a")` differs from a case-insensitive comparison.
- `&&` is the intersection of conditions; `||` is the union — yielding different selected sets.

### Boundary Testing Example

~~~java
// Illustrative snippet:
Predicate<Integer> eligible = price ->
        price != null && price >= 100 && price <= 500;
~~~

Tests should include at least:

| Price | Expected |
| --- | --- |
| `null` | Excluded |
| `99` | Excluded |
| `100` | Kept |
| `250` | Kept |
| `500` | Kept |
| `501` | Excluded |

This condition carries the closed-interval semantics `[100,500]`. If the business contract specifies exclusive lower/upper bounds, adjust the operators rather than changing the pipeline structure.

### Use the Right Numeric Type

If prices have decimal units, do not arbitrarily use `double` for money or rounded comparisons without explicit rules. In financial calculations, `BigDecimal` and explicit rounding rules may be more appropriate. `filter` does not solve domain data correctness for you.

## 20. Purity, Non-Interference, and Stateless Predicates

The Stream specification expects **behavioral parameters** of most operations to be **non-interfering** (not modifying the source during traversal) and **stateless** (not depending on mutable state that makes results unpredictable). This is critical for `filter` because the predicate is the selection criterion.

Good example:

~~~java
// Illustrative snippet:
.filter(product -> product.available() && product.price() <= 100)
~~~

The predicate only reads the element's values and returns a boolean. It is easy to test and reusable across pipelines.

Risky example:

~~~java
// Anti-pattern illustrative snippet; not run in sample programs:
List<Integer> numbers = new ArrayList<>(List.of(1, 2, 3));

List<Integer> result = numbers.stream()
        .filter(n -> {
            numbers.add(n * 10); // Modifying the source being traversed!
            return n > 1;
        })
        .toList();
~~~

Modifying the source collection while a Stream is traversing it can cause `ConcurrentModificationException`, unreliable results, or other issues depending on source and execution. Do not use side effects to "conveniently filter and update at the same time" when the two behaviors should be designed separately.

### Stateful Predicates Can Cause Subtle Bugs

~~~java
// Illustrative snippet NOT recommended as a pure filter:
AtomicInteger counter = new AtomicInteger();
stream.filter(item -> counter.incrementAndGet() <= 3);
~~~

Even though `AtomicInteger` is thread-safe for incrementing, the selected elements can depend on **predicate execution order**, especially on a parallel stream; it does not reliably express "the first three elements in encounter order." If the goal is the first three elements, use `limit(3)` on an ordered stream. If the goal is the first three elements **matching a condition**, use `filter(condition).limit(3)`.

**Do not equate atomic operation safety with algorithmic correctness of element selection.**

## 21. Parallel Streams: Conditions Must Be Independent of Execution Schedule

`filter` also works on parallel streams:

~~~java
List<Integer> result = IntStream.range(0, 10)
        .parallel()
        .filter(n -> n % 3 == 0)
        .boxed()
        .toList();

// [0, 3, 6, 9]
~~~

With an ordered source such as `IntStream.range`, `toList()` collects the list in encounter order even though predicate checks may run across multiple threads.

However:

~~~java
IntStream.range(0, 10)
        .parallel()
        .filter(n -> n % 3 == 0)
        .forEach(System.out::println);
~~~

**has no fixed stdout order**. `forEach` on a parallel stream does not guarantee callbacks run in encounter order. Use `forEachOrdered` if action order in encounter order is truly required, though parallel benefits may decrease.

### Parallel Does Not Automatically Make Every `filter` Faster

Task-splitting overhead, synchronization/combining costs, small datasets, and very cheap predicates can make parallel execution slower than sequential. If a predicate performs I/O, mutates shared state, or depends on previous results, parallel execution can also become logically wrong. Measure the workload with benchmarks and test concurrency before switching modes.

Do not add `parallel()` just because there are many elements. Clarity, correctness, and maintainability matter more than an unproven optimization.

## 22. Standalone Example 7 — `filter` in a Parallel Pipeline With Ordered Output

Create the file **ParallelFilterDemo.java**:

~~~java
import java.util.List;
import java.util.stream.IntStream;

public class ParallelFilterDemo {

    public static void main(String[] args) {
        List<Integer> selected = IntStream.range(0, 10)
                .parallel()
                .filter(n -> n % 3 == 0)
                .boxed()
                .toList();

        long count = IntStream.range(0, 10)
                .parallel()
                .filter(n -> n % 3 == 0)
                .count();

        System.out.println("selected=" + selected);
        System.out.println("count=" + count);
    }
}
~~~

Compile/run on JDK 17+:

~~~bash
javac ParallelFilterDemo.java
java ParallelFilterDemo
~~~

Exact stdout:

~~~text
selected=[0, 3, 6, 9]
count=4
~~~

Both pipelines use `IntStream.range(0,10)`, i.e., numbers 0..9. The condition keeps multiples of 3; the four elements are 0, 3, 6, 9. The list preserves encounter order; `count` is accurate regardless of which thread ran the predicate or in what order.

If you need per-element side effects, do not infer from this example that they run in the exact order 0, 3, 6, 9. That is the separation between **result order** and **execution schedule**.

## 23. Empty Stream Case

If the source is empty, any `filter` still produces an empty stream:

~~~java
long count = Stream.<String>empty()
        .filter(s -> s.length() > 3)
        .count(); // 0
~~~

The predicate has no elements to test. Terminals return per contract:

- `count()` returns `0L`.
- `findFirst()` returns `Optional.empty()`.
- `anyMatch(...)` returns `false`.
- `allMatch(...)` returns `true` by *vacuous truth*.
- `noneMatch(...)` returns `true`.
- `toList()` returns an empty list.

If business logic requires "at least one element and all are valid," **`allMatch` alone is not enough**, because an empty source still returns true. You must add a non-empty check or design an aggregation expressing both conditions.

### No Selected Elements Is Not Necessarily an Error

`filter` can reject all data; that is valid behavior. However, business APIs must decide whether an "empty result" means not found, ineligible, or a configuration error. Do not conflate different meanings if the application needs distinct messages.

## 24. A Stream Can Only Be Used for One Pass

Do not call multiple terminals on the same consumed Stream object:

~~~java
// Snippet intentionally illustrating a runtime error:
Stream<Integer> filtered = Stream.of(1, 2, 3)
        .filter(n -> n >= 2);

long n = filtered.count();
List<Integer> list = filtered.toList(); // IllegalStateException
~~~

The code compiles, yet the second terminal reuses an already-consumed Stream and typically throws `IllegalStateException`. If you want both the count and the list, one simple approach is:

~~~java
List<Integer> selected = source.stream()
        .filter(predicate)
        .toList();
long count = selected.size();
~~~

Here `count` comes from the size of the created list without traversing the stream a second time. If data is very large and you only need the count, avoid materializing an unnecessary list: use `source.stream().filter(predicate).count()`.

If you need multiple aggregated results in one pass without keeping a list, consider a `Collector` or an appropriate dedicated aggregation structure; do not hold onto a Stream expecting to call two terminals on it.

## 25. Performance and Ordering `filter` Steps

### Put Cheap, Highly Selective Conditions First When Semantics Don't Change

Among **pure** predicates, a cheap condition likely to reject many elements early can reduce invocations of an expensive check later:

~~~java
// Illustrative snippet:
requests.stream()
        .filter(Request::isValidShape)
        .filter(this::expensiveEligibilityCheck)
        .toList();
~~~

If `isValidShape` is fast and returns false for many requests, invalid requests never reach the expensive check. This describes a **potential** optimization, not a universal guarantee; consider data distribution, cost, and whether semantics change.

**Do not reorder when a condition has a precondition:** a predicate `s -> s.length() > 5` is not null-safe. If `filter(Objects::nonNull)` must come first, swapping the order can cause an NPE.

### Do Not Claim `filter` Runs Once per Element in All Scenarios

Operations like `findFirst` or `anyMatch` short-circuit. `count` on a source with certain characteristics may be optimized; however, `filter` with an arbitrary predicate typically changes element count so counting cannot default to source size. Actual optimizations belong to the implementation and pipeline. **Do not write audit logs or update balances inside a predicate** assuming a fixed invocation count.

### Comparison With Loops

Loop:

~~~java
List<String> chosen = new ArrayList<>();
for (String item : items) {
    if (condition(item)) {
        chosen.add(item);
    }
}
~~~

Stream:

~~~java
List<String> chosen = items.stream()
        .filter(this::condition)
        .toList();
~~~

Both can be easy to understand. A loop fits when there are multiple branches, `break`, step-by-step error handling, or ordered side effects. A Stream fits when the intent is selecting and collecting results with clear predicates. Do not treat Streams as always faster or inherently more modern in every case. Use benchmarks like JMH with warmup, representative data, and proper metrics if performance is an actual requirement.

## 26. Common Mistakes

| Mistake / Misconception | Why It Is Wrong | Fix |
| --- | --- | --- |
| `filter` converts `Product` to `String` | Filter only keeps/drops, does not change type | Use `map(Product::name)` |
| `filter` deletes elements from the source List | It produces a selective Stream | Use an appropriate collection operation if mutating the source is intended |
| `filter` runs immediately when creating the pipeline | Intermediate operations are usually lazy | Add a terminal to evaluate |
| Predicate returning true means exclude | Opposite: true means keep | Name conditions according to keeping semantics |
| `filter(s -> !s.isBlank())` is always safe | Null can cause NPE | Filter null first if the source permits null |
| `filter(...).count() > 0` is always best for existence checks | Does not express short-circuiting clearly | Use `anyMatch(predicate)` |
| `filter` sorts automatically | It does not sort | Use `sorted` when needed |
| `filter().limit(2)` equals `limit(2).filter()` | Order changes semantics | Check the goal: select first or limit first |
| `takeWhile` equals `filter` | `takeWhile` takes a prefix on ordered streams | Choose the right API; note Java 9+ |
| Using `peek` to count filtered elements | Side effects lack required guarantees | Use terminal `count` |
| Adding elements to source inside predicate | Causes interference, can fail | Do not mutate the source while streaming |
| Counting "first three elements" in predicate with `AtomicInteger` | Depends on execution schedule, especially parallel | Use `limit(3)` on an ordered stream |
| `findFirst().get()` when no element matches | Optional can be empty | Use empty-handling methods |
| Filtering an empty source should always fail | An empty Stream is valid | Define separate business policy |
| Calling two terminals on one Stream | Streams are one-shot | Create a new stream or aggregate in one pass |
| `parallel().forEach` always prints in order | No callback order guarantee | Use `forEachOrdered` or sequential |
| `Stream.toList()` existed in Java 8 | Added in Java 16 | Target Java 8 with an appropriate collector |
| `Stream.toList()` is always mutable | Returns an unmodifiable list | If mutability is needed, use `Collectors.toCollection(ArrayList::new)` |

## 27. Practice Exercises

**Exercise 1 — Selecting passing scores.** Given `[4,5,9,2,10]`, use `filter(n -> n >= 5)` to get passing scores. Compare `>= 5` with `> 5`; identify the impact of the boundary value 5.

**Exercise 2 — Multi-condition pipeline.** Write a filter for products that are `available` and have `price <= 100`. Compare two consecutive `filter` calls with a single lambda using `&&`. Add a nullable `category` condition and handle it safely.

**Exercise 3 — Null/blank.** Given `Arrays.asList(" An ", null, " ", "Binh", "An")`, produce a list with no nulls, no blanks, whitespace trimmed, and no duplicates. Explain the order of `filter`, `map`, and `distinct`.

**Exercise 4 — Selecting one element.** From `[1,3,8,6]`, find the first even number using `filter(...).findFirst()`. Return `Optional<Integer>` or an explicit fallback. Test with data containing no even numbers.

**Exercise 5 — Existence vs. counting.** Write `anyMatch(n -> n < 0)` and `filter(n -> n < 0).count()`. When should each be used? Test with a negative number at the start and at the end of the list.

**Exercise 6 — Using `Predicate`.** Declare `nonBlank` and `lengthAtLeast4`, combine them with `and`, then use `negate` to separate passing and failing elements. Test null and explain short-circuiting.

**Exercise 7 — Primitives.** Use `IntStream.rangeClosed(1,30)` to select multiples of 3, compute their sum and count. Compare with an equivalent `for` loop. Choose an appropriate numeric type if the range is large.

**Exercise 8 — Operation order.** Given `[9,2,8,3,4]`, compare `filter(even).limit(2)` with `limit(2).filter(even)`. State both outputs and explain the difference.

**Exercise 9 — Short-circuiting.** Put logging inside a predicate and run `findFirst` on `Stream.of(1,2,3,4,5,6)`. Identify which elements are checked in the sequential version. Switch to parallel and explain why log order is unpredictable.

**Exercise 10 — Filtering and grouping.** Filter paid orders meeting an amount threshold, then `groupingBy` category. Test a `null` group, sum overflow, and preserving vs. not preserving key order.

**Exercise 11 — Side effects.** Write an impure predicate incrementing a shared counter, then analyze the risks when adding `parallel()`. Replace it with `filter(condition).limit(3)` if the requirement is the first three matching elements.

**Exercise 12 — Testing filter as a business rule.** Build a boundary matrix `null,99,100,250,500,501` for price range `[100,500]`; test empty input and multiple duplicates too. Determine when `distinct` is needed.

## 28. Checklist Before Using `filter` in a Project

- Does the predicate accurately describe the rule for **keeping** elements?
- Have inclusive/exclusive boundaries (`>` vs `>=`, `<` vs `<=`) been tested?
- Can the source contain null? Have nulls been filtered before dereferencing?
- Is the role of `filter` confused with `map`, `flatMap`, `distinct`, `sorted`, or `takeWhile`?
- If only existence is needed, was `anyMatch` considered instead of counting?
- If only the first element is needed, was `findFirst` used with `Optional.empty` handled?
- Does anything rely on side effects in the predicate or `peek`?
- Is the predicate non-interfering and stateless; does it avoid mutating the source during traversal?
- Is encounter order genuinely guaranteed by the source and needed?
- Does placing `limit`/`sorted` before or after `filter` change the result?
- Does collecting with `toList()` match the **unmodifiable** contract?
- Have you avoided calling two terminals on the same Stream?
- In parallel execution, is the result independent of callback order and shared mutable state?
- For statistics, were primitive streams and sufficiently wide numeric types chosen?
- Have null, empty source, zero matches, all matches, duplicates, and boundary values been tested?
- Do the APIs and examples match the project's Java level (Java 8 basics, `toList` Java 16+)?

## 29. Summary

**`Stream.filter(Predicate)`** keeps elements for which the predicate returns **true**, drops elements returning **false**, and returns a Stream to continue the pipeline. It is a **lazy intermediate operation** that does not collect results on its own, does not change element types, and does not delete data from the source. `filter` can be combined with `map`, `distinct`, `sorted`, `limit`, `collect`, `toList`, `findFirst`, `anyMatch`, and `count` depending on the goal.

To use it properly in modern Java, pay attention to **null**, condition boundaries, short-circuiting, encounter order, single-use Stream rules, side effects, and parallelism. When the logic is pure selection, `filter` expresses it clearly; when the problem involves multi-step state mutations and complex error control, a loop may be easier to maintain. What matters is selecting elements **according to the business contract** and testing boundary cases.
