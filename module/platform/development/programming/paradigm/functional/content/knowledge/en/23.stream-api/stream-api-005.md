# flatMap and mapMulti When One Element Produces Multiple Results

## Learning Objectives

In Java's **Stream API**, a simple transformation maps each input value to **one** output value: `Stream<T>.map` takes a function `T → R` and produces `Stream<R>`. Yet not every problem has a one-to-one relationship. A line of text can produce multiple words; an order contains multiple products; an input value can yield **zero, one, or many** results; a structure holding nested lists needs to be flattened into a single stream of values.

Two operations solve this class of problems:

- **`flatMap`:** for each element, invokes a function **returning a substream**, then concatenates the elements of those substreams into the output stream.
- **`mapMulti`:** for each element, invokes a function receiving a **downstream consumer**; the function actively emits zero, one, or many results via `accept`, without needing to construct a substream for every element.

Both express functional thinking: transforming data into a stream of results, composing operations, and separating pure decisions from side effects. However, they differ in **callback contract, Java version requirements, and execution characteristics**; choosing the right one keeps code clear and avoids misunderstandings about lazy evaluation.

After this lesson, learners can:

- Distinguish `map`, `filter`, `flatMap`, and `mapMulti` by **output count per element** and type signature.
- Explain accurately why `map` over a Stream-returning callback produces `Stream<Stream<R>>`, whereas `flatMap` returns `Stream<R>`.
- Write `flatMap` callbacks returning `Stream.empty()`, `Stream.of(...)`, or collection-backed Streams.
- Write `mapMulti` callbacks using `downstream.accept(...)`, avoiding retaining `downstream` for later use.
- Apply them to nested lists, `Optional`, parsers, and domain objects; know when to preserve errors instead of silently dropping data.
- Use `flatMapToInt`, `mapMultiToInt`, and `IntStream.mapMulti` in primitive data scenarios.
- Understand the impact of **lazy evaluation, short-circuiting, parallel streams, element ordering, resources, and side effects**.
- Read complete Java 17+ examples and choose the right operation for real requirements.

> **Versions:** `Stream.flatMap` has existed since Java 8; `Optional.stream` since Java 9; `String.isBlank`/`strip` since Java 11; **`Stream.mapMulti` and variants `mapMultiToInt`, `mapMultiToLong`, `mapMultiToDouble` were introduced in Java 16**. Full programs in this lesson target **JDK 17 or later**. When supporting Java 8–15, use `flatMap` or a compatible alternative instead of copying `mapMulti` code directly.

## 1. From One-to-One to Zero-One-Many

Consider a set of sentences:

```java
List<String> lines = List.of(
    "learn functional programming",
    "Java Stream API",
    "map and flatMap"
);
```

If the goal is computing **the length of each sentence**, one input yields one output:

```java
List<Integer> lengths = lines.stream()
    .map(String::length)
    .toList();

// One length per line.
```

If the goal is **extracting individual words**, one sentence produces many words. Using `map` with `split` creates nested arrays:

```java
List<String[]> groupedWords = lines.stream()
    .map(line -> line.split("\\s+"))
    .toList();

// Contains three String[] elements,
// each holding the words from one line.
```

To get a `List<String>` of words, we need to flatten **one nesting layer**.

### 1.1. Where Do the Four Operations Differ?

| Operation | Callback / intent | Outputs per input | Example |
| --- | --- | --- | --- |
| `map` | `T → R` | One | String → length |
| `filter` | `T → boolean` | Zero or the original element | Keep only positive numbers |
| `flatMap` | `T → Stream<R>` | Zero, one, or many | Sentence → Stream of words |
| `mapMulti` | `(T, Consumer<R>) → void` | Zero, one, or many | Sentence → call `accept` for each word |

In type notation:

```text
map      : (T → R)                  → Stream<T> → Stream<R>
filter   : (T → boolean)            → Stream<T> → Stream<T>
flatMap  : (T → Stream<R>)          → Stream<T> → Stream<R>
mapMulti : ((T, Consumer<R>) → void)→ Stream<T> → Stream<R>
```

`flatMap` and `mapMulti` share the same **output result shape**, but differ in how the callback produces values. `mapMulti` is not a differently named variant of `filter`: it can generate **multiple** new elements from a single input value.

### 1.2. Problems Emitting 0, 1, or N Results

Example number-expansion rule:

```java
// Negative number: emit no result.
// Zero: emit one result 0.
// Positive number n: emit n copies of n.
List<Integer> expanded = Stream.of(-2, 0, 2, 3)
    .flatMap(n -> {
        if (n < 0) return Stream.<Integer>empty();
        if (n == 0) return Stream.of(0);
        return IntStream.range(0, n)
            .mapToObj(ignored -> n);
    })
    .toList();

// [0, 2, 2, 3, 3, 3]
```

This is a **one-to-many transformation with variable multiplicity**, rather than ordinary filtering or mapping.

## 2. flatMap: Turning One Element Into a Stream and Flattening

Conceptual signature of `Stream<T>.flatMap`:

```java
<R> Stream<R> flatMap(
    Function<? super T, ? extends Stream<? extends R>> mapper
);
```

Reading from the inside out:

1. Take an element of type `T`.
2. Call `mapper.apply(t)` to obtain a substream containing `R` values.
3. Feed the sub-elements into the resulting `Stream<R>`.
4. Continue with remaining source elements per Stream semantics.

### 2.1. Flattening Nested Lists

```java
List<List<Integer>> batches = List.of(
    List.of(1, 2),
    List.of(),
    List.of(3, 4, 5)
);

List<Integer> numbers = batches.stream()
    .flatMap(List::stream)
    .toList();

// [1, 2, 3, 4, 5]
```

`List::stream` is an **unbound instance method reference**: each sublist serves as the receiver and returns a `Stream<Integer>`. `flatMap` joins the contents of the substreams into a single stream.

Diagram:

```mermaid
flowchart LR
    A["Stream&lt;List&lt;Integer&gt;&gt;"] --> B["flatMap(List::stream)"]
    B --> C["1, 2"]
    B --> D["(no elements)"]
    B --> E["3, 4, 5"]
    C --> F["Stream&lt;Integer&gt;"]
    D --> F
    E --> F
```

No list-of-lists structure is created in the final output.

### 2.2. Comparison with map: One Nesting Layer Remains

```java
Stream<Stream<Integer>> nested = batches.stream()
    .map(List::stream);

// nested is Stream<Stream<Integer>>.

Stream<Integer> flattened = batches.stream()
    .flatMap(List::stream);

// flattened is Stream<Integer>.
```

The Streams in the example are **two separate pipelines**. A Stream is not a collection you can reuse repeatedly: after a terminal operation such as `toList`, do not reuse the same Stream for another operation.

### 2.3. Stream.empty, Stream.of, and Collection-Backed Streams

A `flatMap` callback can return Stream forms matching the output multiplicity:

```java
Function<Integer, Stream<String>> expand = n -> {
    if (n < 0) return Stream.empty();

    if (n == 0) return Stream.of("zero");

    return Stream.of("positive:" + n, "square:" + (n * n));
};

List<String> values = Stream.of(-1, 0, 2)
    .flatMap(expand)
    .toList();

// ["zero", "positive:2", "square:4"]
```

Each input can produce **0, 1, or 2** results. The callback returns a substream, not a List or array directly.

### 2.4. One flatMap Call Does Not Flatten Recursively

With three-level nested data, `flatMap` applies **one typed level at a time**:

```java
List<List<List<Integer>>> deep = List.of(
    List.of(List.of(1, 2)),
    List.of(List.of(3))
);

Stream<List<Integer>> oneLevel = deep.stream()
    .flatMap(List::stream);

List<Integer> fullyFlattened = deep.stream()
    .flatMap(List::stream)
    .flatMap(List::stream)
    .toList();

// [1, 2, 3]
```

One `flatMap` transforms `Stream<List<List<Integer>>>` into `Stream<List<Integer>>`. To remove another layer, add another corresponding flattening step; do not equate `flatMap` with an operation that “erases all nesting levels”.

## 3. mapMulti: Emitting Results Into a Downstream Consumer

Since Java 16, `Stream<T>` supports `mapMulti`. Instead of requiring the callback to allocate a substream, the API supplies a consumer for the callback to **emit each result**:

```java
<R> Stream<R> mapMulti(
    BiConsumer<? super T, ? super Consumer<R>> mapper
);
```

Conceptually:

```text
One element T
    ↓
mapper(T, downstream)
    ↓
downstream.accept(R1)
downstream.accept(R2)
...
    ↓
Resulting Stream<R>
```

The callback does not return a Stream. It returns `void`, and each call to `downstream.accept(value)` emits one output value.

### 3.1. Flattening Nested Lists with mapMulti

```java
List<List<Integer>> batches = List.of(
    List.of(1, 2),
    List.of(),
    List.of(3, 4, 5)
);

List<Integer> numbers = batches.stream()
    .<Integer>mapMulti((batch, out) -> {
        for (Integer value : batch) {
            out.accept(value);
        }
    })
    .toList();

// [1, 2, 3, 4, 5]
```

In this example:

- `batch` has type `List<Integer>`.
- `out` is a `Consumer<Integer>` supplied by Stream.
- An empty list never calls `out.accept` → emits no results.
- A three-element list calls `accept` three times.
- `<Integer>` is a **type witness** helping the compiler infer the return type when the `mapMulti` lambda is complex.

It can be shortened using a method reference in some cases:

```java
List<Integer> same = batches.stream()
    .<Integer>mapMulti((batch, out) -> batch.forEach(out))
    .toList();
```

This still avoids constructing a substream `Stream<Integer>` on every iteration.

### 3.2. Emitting Zero, One, or Many Values

```java
List<String> outputs = Stream.of(-1, 0, 2)
    .<String>mapMulti((n, out) -> {
        if (n < 0) {
            return; // Emit no output.
        }

        if (n == 0) {
            out.accept("zero"); // One output.
            return;
        }

        out.accept("positive:" + n);
        out.accept("square:" + (n * n)); // Two outputs.
    })
    .toList();

// ["zero", "positive:2", "square:4"]
```

This expresses the same transformation as the earlier `flatMap` example using **push-style emission**.

### 3.3. The Consumer Is Valid Only Within the Callback

The Javadoc for `mapMulti` specifies that the consumer passed to the mapper **must only be used within the scope of that mapper invocation**. Do not store it in a shared variable, pass it to another thread, or reuse it after the mapper returns.

Example of **what not to do**:

```java
// Invalid usage pattern, do not run:
// Consumer<String>[] saved = new Consumer[1];
// stream.<String>mapMulti((input, out) -> {
//     saved[0] = out; // Saving consumer for later use.
// });
//
// saved[0].accept("late"); // No valid contract.
```

`mapMulti` is not an arbitrary asynchronous event channel. It is a **synchronous per-mapper-invocation** transformation inside a Stream pipeline; emitting data later requires a different mechanism managing lifetime, state, and backpressure.

## 4. flatMap vs. mapMulti: Same Goal, Different Expression

Two ways to extract elements from sublists:

```java
List<Integer> viaFlatMap = batches.stream()
    .flatMap(List::stream)
    .toList();

List<Integer> viaMapMulti = batches.stream()
    .<Integer>mapMulti((batch, out) -> batch.forEach(out))
    .toList();
```

With pure callbacks and data in this example, both results are **identical in content and order**: `[1, 2, 3, 4, 5]`. Still, expression and cost can differ.

| Aspect | `flatMap` | `mapMulti` |
| --- | --- | --- |
| Callback | `T → Stream<R>` | `(T, Consumer<R>) → void` |
| How results are produced | Return a substream | Call `out.accept(r)` |
| Result count | 0…N | 0…N |
| When input already has a collection/Stream | Usually very clean: `List::stream`, `Optional::stream` | Can be convenient with `forEach(out)` loops |
| When very few elements are emitted per input | May allocate many small Streams | Can avoid creating substreams |
| When substreams hold resources | `flatMap` has a contract to close substreams | Mapper is responsible for closing any resources it opens |
| When multiple emission branches are needed | Uses `Stream.empty/of/concat` | Can use `if` and multiple `accept` calls directly |
| Generic type inference | Usually straightforward when callback returns `Stream<R>` | Sometimes requires `.<R>mapMulti(...)` |
| Lazy/short-circuit | Depends on pipeline and terminal operation | Depends on pipeline; callback can still push multiple values in one call |

### 4.1. Is mapMulti Always Faster Than flatMap?

**There is no such guarantee.** `mapMulti` is designed to be helpful when each element yields few or zero results and when creating substreams adds clutter or overhead. However, real performance depends on:

- The JDK and Stream implementation.
- The number of input elements and outputs per element.
- The cost of the callback itself.
- Whether the pipeline short-circuits or runs in parallel.
- Memory allocation, boxing, and terminal operation cost.

According to the API, the default implementation of `mapMulti` **may use an internal buffer and delegate via `flatMap`**; an implementation may choose a more optimized path. Do not claim `mapMulti` never allocates intermediate memory on every JDK. When performance matters, benchmark on your **actual JDK and data**.

### 4.2. Choosing Based on Natural Result Creation

- If the callback **already has a substream** or nested stream source, `flatMap` is usually cleanest.
- If the callback **traverses a structure** and conditionally emits a few values, `mapMulti` often expresses it more directly.
- If every input always maps to exactly one output, `map` is simpler than both.
- If you only want to keep or drop **whole elements**, `filter` is clearer than writing `flatMap(x -> condition ? Stream.of(x) : Stream.empty())`.
- Do not rewrite `flatMap` to `mapMulti` purely as premature optimization without measured need.

## 5. Practical Example: An Order with Multiple Line Items

Modeling an order with an order ID and a list of line items:

```java
record LineItem(String sku, int quantity) {}

record Order(String orderId, List<LineItem> items) {}

record OrderLine(
    String orderId,
    String sku,
    int quantity
) {}
```

We want a list of `OrderLine`, each line carrying the order ID. An order with no items produces **0 outputs**.

### 5.1. Using flatMap

```java
List<OrderLine> lines = orders.stream()
    .flatMap(order ->
        order.items().stream().map(item ->
            new OrderLine(
                order.orderId(),
                item.sku(),
                item.quantity()
            )
        )
    )
    .toList();
```

Reading step by step:

1. Each `Order` is handled by `flatMap`.
2. `order.items().stream()` creates a substream of `LineItem`s.
3. `map` on the substream builds `OrderLine`, retaining the order ID.
4. `flatMap` joins the substreams into the shared `Stream<OrderLine>`.

This is a very fitting way to express **turning a parent–child structure into a flat list**.

### 5.2. Using mapMulti

```java
List<OrderLine> lines = orders.stream()
    .<OrderLine>mapMulti((order, out) -> {
        for (LineItem item : order.items()) {
            out.accept(new OrderLine(
                order.orderId(),
                item.sku(),
                item.quantity()
            ));
        }
    })
    .toList();
```

This avoids declaring a substream for every order. Each item is pushed straight into the Stream-supplied consumer.

### 5.3. Immutable Data and Validation Boundaries

`record Order` holds a reference to `List<LineItem>`, which does not automatically guarantee the list is immutable. In applications needing a reliable snapshot, a compact constructor can be written:

```java
record Order(String orderId, List<LineItem> items) {
    Order {
        Objects.requireNonNull(orderId, "orderId");
        items = List.copyOf(items);
    }
}
```

This is an **alternative version** replacing the initial `Order` declaration. `List.copyOf` creates a copy unmodifiable through the list API and rejects null elements; however, it does not deep-copy mutable data inside elements.

Decide explicitly whether empty orders, items with quantity 0, or blank SKUs are allowed. `flatMap`/`mapMulti` only expand elements—they **do not automatically enforce business validation rules**.

## 6. Optional: From 0 or 1 Result to a Flat Stream

`Optional<T>` represents the presence or absence of a value. A list of Optionals often needs to become a stream of only the present values.

```java
List<Optional<String>> candidates = List.of(
    Optional.of("An"),
    Optional.empty(),
    Optional.of("Bình")
);
```

### 6.1. flatMap with Optional.stream

Since Java 9, `Optional.stream()` returns a 0- or 1-element Stream:

```java
List<String> present = candidates.stream()
    .flatMap(Optional::stream)
    .toList();

// ["An", "Bình"]
```

`Optional::stream` is an unbound method reference: each input `Optional` becomes the receiver and returns a Stream containing its value or an empty Stream.

### 6.2. mapMulti with Optional.ifPresent

Since Java 16:

```java
List<String> present = candidates.stream()
    .<String>mapMulti((optional, out) -> {
        optional.ifPresent(out);
    })
    .toList();

// ["An", "Bình"]
```

`Optional.ifPresent` accepts `Consumer<? super T>`, so `out` can be passed directly. When absent, `accept` is not called; when present, it is called once.

It can be shortened:

```java
List<String> present = candidates.stream()
    .<String>mapMulti((optional, out) -> optional.ifPresent(out))
    .toList();
```

For Optional, both styles are very clear. If working on Java 9–15, `flatMap(Optional::stream)` is the natural choice.

### 6.3. map with Optional vs. flatMap with Optional

```java
Stream<Stream<String>> nested = candidates.stream()
    .map(Optional::stream);

Stream<String> flattened = candidates.stream()
    .flatMap(Optional::stream);
```

`map` preserves each substream as an element. `flatMap` flattens one layer. This is directly the `map` vs. `flatMap` idea from Functor/Monad applied to the Java API.

## 7. Filtering and Transforming in One Pass: Should mapMulti Replace filter + map?

Suppose the input consists of numeric strings; we want only **valid positive integers**.

```java
static Optional<Integer> parsePositiveInt(String raw) {
    if (raw == null || !raw.matches("[0-9]+")) {
        return Optional.empty();
    }

    try {
        int number = Integer.parseInt(raw);
        return number > 0
            ? Optional.of(number)
            : Optional.empty();
    } catch (NumberFormatException error) {
        return Optional.empty();
    }
}
```

This function treats null inputs, non-positive-digit strings, and numbers exceeding `int` range as **having no valid result**. That is a sample policy; an API needing to explain why an input failed should use a more expressive error type.

### 7.1. flatMap Over Optional Values

```java
List<Integer> parsed = Stream.of("12", "x", "0", "7")
    .map(MyClass::parsePositiveInt)
    .flatMap(Optional::stream)
    .toList();

// [12, 7]
```

`MyClass` is a placeholder class name holding `parsePositiveInt`. In the standalone program below, the real class name is used.

### 7.2. mapMulti Emitting on Successful Parse

```java
List<Integer> parsed = Stream.of("12", "x", "0", "7")
    .<Integer>mapMulti((raw, out) ->
        parsePositiveInt(raw).ifPresent(out)
    )
    .toList();

// [12, 7]
```

One callback can decide to emit `0` or `1` value without creating a substream. For simple parsing logic, `map + flatMap` has the advantage of separating steps cleanly; `mapMulti` has the advantage of expressing “if parsing succeeds, emit the result” directly.

### 7.3. If Error Reasons Are Needed, Do Not Silently Drop Them

```text
Input: ["12", "x", "0", "7"]

After keeping only successful values:
  [12, 7]

Lost information:
  "x" invalid format
  "0" not positive
```

If business logic needs to **report all errors**, `Optional.empty` and dropping-style `mapMulti` are insufficient. We can model:

```java
sealed interface ParseOutcome permits Parsed, Invalid {}

record Parsed(int value) implements ParseOutcome {}

record Invalid(String original, String reason)
    implements ParseOutcome {}
```

Then return `Stream<ParseOutcome>` with **one outcome per input**, or combine validation steps via `Result/Validation` patterns. Separating **failure conditions** from **dropping elements** prevents unintended information loss.

## 8. Variants for Primitive Types

For large numbers of `int`, `long`, or `double` values, using `Stream<Integer>` can incur boxing costs. The Stream API includes flattening operations producing **primitive streams**.

### 8.1. flatMapToInt

```java
int[] digits = Stream.of("1,2", "3", "4,5,6")
    .flatMapToInt(text ->
        Arrays.stream(text.split(","))
            .mapToInt(Integer::parseInt)
    )
    .toArray();

// [1, 2, 3, 4, 5, 6]
```

`flatMapToInt` accepts a mapper of type `T → IntStream` and returns `IntStream`, avoiding boxing every primitive through `Integer` in the output pipeline.

### 8.2. mapMultiToInt

Since Java 16, you can push directly into an `IntConsumer`:

```java
int[] digits = Stream.of("1,2", "3", "4,5,6")
    .mapMultiToInt((text, out) -> {
        for (String part : text.split(",")) {
            out.accept(Integer.parseInt(part));
        }
    })
    .toArray();

// [1, 2, 3, 4, 5, 6]
```

`mapMultiToInt` returns `IntStream`. Analogous variants are `mapMultiToLong` and `mapMultiToDouble`.

**Error limitation:** `Integer.parseInt` throws `NumberFormatException` on invalid data. In production code, validate input or define an error conversion policy. `mapMultiToInt` does not swallow exceptions.

### 8.3. mapMulti Directly on IntStream

`IntStream` also provides `mapMulti` (Java 16+) with the corresponding primitive consumer:

```java
int[] repeated = IntStream.rangeClosed(1, 3)
    .mapMulti((number, out) -> {
        for (int i = 0; i < number; i++) {
            out.accept(number);
        }
    })
    .toArray();

// [1, 2, 2, 3, 3, 3]
```

Do not confuse `Stream<T>.mapMultiToInt` (from **object stream** to `IntStream`) with `IntStream.mapMulti` (from **IntStream** to `IntStream`).

### 8.4. When Are Primitive Variants Needed?

| Data | Typically suitable API | Output |
| --- | --- | --- |
| `Stream<String>`, callback produces `int`s | `flatMapToInt` or `mapMultiToInt` | `IntStream` |
| `IntStream`, each number generates multiple `int`s | `IntStream.mapMulti` | `IntStream` |
| `Stream<Order>`, each order produces multiple `LineItem`s | `flatMap` or `mapMulti` | `Stream<LineItem>` |
| `Stream<T>`, callback needs to emit `long` | `flatMapToLong` or `mapMultiToLong` | `LongStream` |
| `Stream<T>`, callback needs to emit `double` | `flatMapToDouble` or `mapMultiToDouble` | `DoubleStream` |

Choose specialized APIs when the pipeline primarily handles primitives and gains meaningful allocation or statistical benefits; still measure on real data before claiming one option is faster.

## 9. Generic Type Inference with mapMulti

A practical snag is that Java sometimes fails to infer the exact `R` type of `mapMulti` from the lambda body, because the callback does not **return** a `Stream<R>` or `R` value directly—it only calls the consumer.

### 9.1. Type Witness Helps Declare the Desired Result

```java
List<Number> numbers = Stream.of(1, 2)
    .<Number>mapMulti((value, out) -> {
        out.accept(value);
        out.accept(value.doubleValue());
    })
    .toList();

// [1, 1.0, 2, 2.0]
```

`.<Number>mapMulti(...)` explicitly fixes `R = Number`. Thus both `Integer` and `Double` can be emitted into the same `Consumer<Number>`.

### 9.2. A Type Witness Is Not Needed Every Time

When target types are unambiguous, the compiler can infer `R` from the target type and usage. When encountering a `Stream<Object>` mismatch instead of `Stream<String>`, a common fix is:

```java
List<String> result = candidates.stream()
    .<String>mapMulti((optional, out) -> {
        optional.ifPresent(out);
    })
    .toList();
```

A type witness helps code **express the output contract**, rather than being an unsafe cast. Conversely, scattering arbitrary `(String) value` casts can hide design bugs.

### 9.3. Sources Emitting Multiple Variant Types

If a callback emits multiple **variants sharing a common root type**, define a clear sum type or supertype:

```java
sealed interface Event permits Info, Warning {}
record Info(String text) implements Event {}
record Warning(String text) implements Event {}

List<Event> events = Stream.of("ok", "warn:error")
    .<Event>mapMulti((line, out) -> {
        out.accept(new Info(line));

        if (line.startsWith("warn:")) {
            out.accept(new Warning(line));
        }
    })
    .toList();
```

This is a **standalone example** defining `Event/Info/Warning`, independent of other types sharing those names. The `Event` type witness declares that the result stream consists of variants sharing a contract, rather than falling back to `Object` and casting downstream.

## 10. null, Stream.empty, and Input Types

`flatMap` and `mapMulti` both transform structure, yet they differ noticeably regarding `null`.

### 10.1. flatMap When Mapper Returns null

By the `Stream.flatMap` contract, if a mapper returns a **null Stream**, the API treats it as an empty Stream. For example:

```java
List<String> output = Stream.of("A", "skip", "B")
    .flatMap(s ->
        s.equals("skip") ? null : Stream.of(s)
    )
    .toList();

// ["A", "B"]
```

However, **do not intentionally return null**: use `Stream.empty()` to make intent explicit, avoid wrongly assuming other APIs share this behavior, and prevent readers from thinking null is a valid Stream.

```java
List<String> output = Stream.of("A", "skip", "B")
    .flatMap(s ->
        s.equals("skip") ? Stream.empty() : Stream.of(s)
    )
    .toList();
```

### 10.2. mapMulti Has No Substream to Return null

With `mapMulti`, expressing “no results” means **not calling `out.accept`**:

```java
List<String> output = Stream.of("A", "skip", "B")
    .<String>mapMulti((s, out) -> {
        if (!s.equals("skip")) {
            out.accept(s);
        }
    })
    .toList();

// ["A", "B"]
```

Do not think of `mapMulti` as a callback that can `return Stream.empty()`: its signature returns `void`.

### 10.3. Emitting null Differs from Skipping null

A reference `Stream<R>` can hold `null` elements in many contexts, and `mapMulti` can call `out.accept(null)` when downstream permits. That **is not equivalent to skipping an element**.

```java
List<String> withNull = Stream.of("A")
    .<String>mapMulti((s, out) -> {
        out.accept(null);
        out.accept(s);
    })
    .toList();

// [null, "A"] with Java 16+ Stream.toList().
```

Some terminal operations or collectors impose stricter rules; for example, `Collectors.toUnmodifiableList()` disallows null elements. When null carries no business meaning, it is better **not to emit null** and to validate data at the boundary.

### 10.4. Stream.ofNullable Is a Clean Option for 0/1

Since Java 9:

```java
String maybeName = null;

List<String> present = Stream.ofNullable(maybeName).toList();
// []
```

`Stream.ofNullable` does not replace `mapMulti` for N-output cases, but is very handy when converting a nullable reference into a 0- or 1-element Stream.

## 11. Lazy Evaluation, Short-Circuiting, and Bounding Multi-Output Emission

Both `flatMap` and `mapMulti` are **intermediate operations**: calling them primarily builds a pipeline; element transformation occurs when a terminal operation requests data.

### 11.1. Nothing Processes Fully Without a Terminal Operation

```java
Stream<String> words = Stream.of("Java FP", "Stream API")
    .flatMap(line -> Arrays.stream(line.split(" ")));

// Up to here, the pipeline is described.
// Full word-list creation has not been requested yet.

List<String> collected = words.toList();
// ["Java", "FP", "Stream", "API"]
```

Similarly:

```java
Stream<String> words = Stream.of("Java FP", "Stream API")
    .<String>mapMulti((line, out) -> {
        for (String word : line.split(" ")) {
            out.accept(word);
        }
    });

List<String> collected = words.toList();
```

Do not confuse a **lazy pipeline** with the data source always being lazy: if a collection was constructed beforehand, creating that collection still happened prior to the pipeline.

### 11.2. limit and findFirst Can Stop Early

```java
List<Integer> firstThree = IntStream.rangeClosed(1, 100)
    .boxed()
    .flatMap(n -> Stream.of(n, -n))
    .limit(3)
    .toList();

// [1, -1, 2]
```

`limit(3)` needs only three results to finish. Even so, **do not rely on mapper execution counts or intermediate element creation counts** unless the API gives explicit guarantees. Execution behavior can vary by JDK, especially when parallelized or when one mapper emits many results.

### 11.3. A mapMulti Mapper Could Emit Millions of Results in One Call

```java
Stream.of(1)
    .<Integer>mapMulti((ignored, out) -> {
        for (int n = 0; n < 1_000_000; n++) {
            out.accept(n);
        }
    })
    .limit(3)
    .toList();
```

Content-wise, the result only needs `[0, 1, 2]`. Yet the mapper above runs a **one-million-iteration loop** and receives no direct cancellation signal from `out.accept`. Never assume `limit(3)` will stop your mapper loop after exactly three emissions; the implementation may still generate or buffer many elements while processing one input.

If output counts can be huge or unbounded, consider keeping data as an **appropriate substream** for `flatMap`, designing a `Spliterator`/iterator source, or using a controlled emission protocol. `mapMulti` fits best when output counts per input are **modest or manageably finite**.

### 11.4. Do Not Use Side Effects in Mappers to Count Processed Elements

```java
AtomicInteger calls = new AtomicInteger();

List<Integer> first = Stream.of(1, 2, 3)
    .<Integer>mapMulti((n, out) -> {
        calls.incrementAndGet();
        out.accept(n);
    })
    .limit(1)
    .toList();
```

`calls` is an experimental observation side effect, **not a foundation for algorithm correctness**. Changing the terminal operation or switching to a parallel stream can alter execution counts and timing. In business code, do not use `mapMulti` to guarantee “log once per element” if that behavior must be independent of pipeline optimizations.

## 12. Element Ordering and Parallel Streams

When the source is an **ordered stream** like `List.stream()` and the mapper emits results in deterministic order, `flatMap`/`mapMulti` typically preserve the corresponding **encounter order** in results collected by order-preserving terminal operations such as `toList()`.

```java
List<String> pairs = List.of("A", "B").stream()
    .<String>mapMulti((value, out) -> {
        out.accept(value + "1");
        out.accept(value + "2");
    })
    .toList();

// ["A1", "A2", "B1", "B2"]
```

If the source lacks encounter order (e.g., some streams from unordered collections) or the pipeline calls `unordered()`, final ordering is no longer a contract to depend on.

### 12.1. parallelStream Does Not Guarantee Sequential Callback Execution

```java
List<String> result = List.of("A", "B", "C")
    .parallelStream()
    .<String>mapMulti((value, out) -> {
        out.accept(value + "-x");
        out.accept(value + "-y");
    })
    .toList();
```

The result of an ordered stream collected with `toList` must still honor pipeline encounter order. However, **callback execution order across threads**, timing, and work splitting can differ from sequential execution.

Therefore:

- Keep mappers **stateless and non-interfering**: do not mutate the source or rely on shared counters to decide output.
- Never assume a mapper always executes on the same thread.
- Do not access shared mutable collections without a synchronization policy.
- If results depend on logical ordering, preserve encounter order and select an appropriate terminal operation.
- Do not use `parallelStream` as a default optimization: effectiveness depends on scale, mapper cost, and source characteristics.

### 12.2. Stateful Example Against Functional Principles

```java
List<Integer> shared = new ArrayList<>();

List<Integer> result = Stream.of(1, 2, 3)
    .parallel()
    .<Integer>mapMulti((value, out) -> {
        shared.add(value); // Race: ArrayList is not thread-safe.
        out.accept(value * 2);
    })
    .toList();
```

`result` might still turn out right on a few runs, yet `shared` can be updated unsafely. Rather than accumulating via side effects inside a mapper, **pass results through the pipeline and use an appropriate terminal operation/collector**.

## 13. Resource-Holding Substreams: flatMap and Closing Responsibility

When handling files, databases, or I/O sources, substreams can hold resources. This is a key distinction when choosing between `flatMap` and `mapMulti`.

### 13.1. flatMap Closes Substreams by Contract

The Javadoc of `Stream.flatMap` guarantees **each mapped substream is closed after its contents have been placed into the stream**. Example with `Files.lines`:

```java
static Stream<String> linesOrThrow(Path path) {
    try {
        return Files.lines(path, StandardCharsets.UTF_8);
    } catch (IOException error) {
        throw new UncheckedIOException(error);
    }
}

static void printAllLines(List<Path> paths) {
    try (Stream<String> lines = paths.stream()
            .flatMap(MyClass::linesOrThrow)) {
        lines.forEach(System.out::println);
    }
}
```

`MyClass` is a placeholder class name holding the two methods. Required imports include `java.nio.file.*`, `java.nio.charset.StandardCharsets`, `java.io.*`, `java.util.*`, and `java.util.stream.*`.

Using `try-with-resources` on the outer stream ensures it closes when exiting scope, even if the terminal operation throws an error. `flatMap` is responsible for closing the substreams it opens during processing; the API itself does not replace `IOException` policies, custom-source close guarantees, or error recovery.

### 13.2. mapMulti Does Not Manage Resources You Open Inside the Mapper

If you open `Files.lines(path)` inside a `mapMulti` callback, you must close it properly yourself:

```java
Stream<Path> pathStream = paths.stream();

try (pathStream) {
    List<String> lines = pathStream
        .<String>mapMulti((path, out) -> {
            try (Stream<String> fileLines =
                     linesOrThrow(path)) {
                fileLines.forEach(out);
            }
        })
        .toList();
}
```

This merely illustrates resource boundaries. Because `fileLines.forEach(out)` runs within a single mapper invocation, this approach may be poorly suited when files are very large or short-circuiting is needed. When a callback returns a **resource-managed substream**, `flatMap` usually expresses the model more naturally and safely.

### 13.3. Not Every Stream Needs close

Streams from `List.stream()` or `Stream.of(...)` do not typically hold files/sockets requiring release, so wrapping every pipeline in `try-with-resources` is unnecessary. Conversely, Streams returned from `Files.lines`, database queries, or custom sources may hold external resources; inspect the source contract.

Do not assume `collect`, `toList`, or `count` automatically closes every resource-holding Stream; `BaseStream.close()` is a separate operation.

## 14. Purity and Side Effects: Same Output Type Does Not Guarantee Same Behavior

In functional programming, `flatMap` evokes chaining context-producing computations; with Streams, outputs can be viewed as **lists generated from each element**. When callbacks are pure and data is stable, we can reason from inputs and emitted results.

### 14.1. Pure Expansion

```java
static Stream<Integer> factorsOfTwo(int n) {
    return Stream.of(n, n * 2);
}

List<Integer> values = Stream.of(1, 2, 3)
    .flatMap(MyClass::factorsOfTwo)
    .toList();

// [1, 2, 2, 4, 3, 6]
```

`factorsOfTwo` mutates no external state and its result is determined by `n` (under Java integer semantics, including overflow if within type bounds). `flatMap` composes it into the source stream.

Correspondingly via `mapMulti`:

```java
List<Integer> values = Stream.of(1, 2, 3)
    .<Integer>mapMulti((n, out) -> {
        out.accept(n);
        out.accept(n * 2);
    })
    .toList();
```

Given the same data, we obtain the same result list.

### 14.2. Same Results, Potentially Different Side Effects

```java
List<String> logs = new ArrayList<>();

Stream.of("A", "B")
    .flatMap(value -> {
        logs.add("processed " + value);
        return Stream.of(value.toLowerCase(Locale.ROOT));
    })
    .toList();
```

Even though `logs` holds expected entries in a sequential run, it couples the pipeline to external state. Switching to a parallel stream or changing consumption can alter side-effect ordering and invocation timing.

Therefore, **output-type equivalence** does not automatically allow replacing `flatMap` with `mapMulti` in programs with user-observable logging, mutation, or exceptions. Equivalence must include side effects if they are part of the contract.

### 14.3. Functional Core – Imperative Shell Boundary

In a business pipeline:

- The core can analyze received data and **return a list of results or errors**.
- The outer shell receives input, reads the clock, performs network calls, persists results, and logs at defined boundaries.
- `flatMap` and `mapMulti` assist with **expanding data**—they do not make I/O pure.

A Stream-returning method also introduces **deferred execution**: callbacks may run only when a terminal operation appears. When designing APIs, explicitly decide whether to **return a live Stream** to the caller or collect into an immutable structure before crossing module boundaries.

### 14.4. Connecting map, flatMap, and Composition Laws

Conceptually, on pure list structures:

```text
map(f, xs)        : List<B>
flatMap(f, xs)    : List<B> where f : A → List<B>
flatten(xss)      : List<B> where xss : List<List<B>>
```

`flatMap` corresponds to **map followed by flattening one layer**. However, a Java Stream is a **single-use** pipeline object with lazy semantics and potential effectful sources. Do not mechanically copy every List Monad law onto every Stream runtime without considering evaluation and observability.

## 15. Complete Java 17+ Program: Comparing Both Approaches

The following code can be placed directly in `OneToManyDemo.java` and run on JDK 17 or later. It covers three cases: order flattening, repeating integers, and extracting present values from Optional.

```java
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.stream.IntStream;

public class OneToManyDemo {

    record Order(String id, List<String> tags) {
        Order {
            Objects.requireNonNull(id, "id");
            tags = List.copyOf(tags);
        }
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("A", List.of("gift", "new")),
            new Order("B", List.of("repeat")),
            new Order("C", List.of())
        );

        List<String> viaFlatMap = orders.stream()
            .flatMap(order ->
                order.tags().stream().map(tag ->
                    order.id() + ":" + tag
                )
            )
            .toList();

        List<String> viaMapMulti = orders.stream()
            .<String>mapMulti((order, out) -> {
                for (String tag : order.tags()) {
                    out.accept(order.id() + ":" + tag);
                }
            })
            .toList();

        if (!viaFlatMap.equals(viaMapMulti)) {
            throw new AssertionError("The two results differ");
        }

        System.out.println(viaFlatMap);
        // [A:gift, A:new, B:repeat]

        int[] expanded = IntStream.rangeClosed(1, 3)
            .mapMulti((n, out) -> {
                for (int i = 0; i < n; i++) {
                    out.accept(n);
                }
            })
            .toArray();

        System.out.println(
            java.util.Arrays.toString(expanded)
        );
        // [1, 2, 2, 3, 3, 3]

        List<Optional<String>> optionalNames = List.of(
            Optional.of("An"),
            Optional.empty(),
            Optional.of("Bình")
        );

        List<String> present = optionalNames.stream()
            .<String>mapMulti((optional, out) ->
                optional.ifPresent(out)
            )
            .toList();

        System.out.println(present);
        // [An, Bình]
    }
}
```

### 15.1. Why Are the Results of Both Approaches Equivalent?

For each `Order`:

```text
flatMap:
  order → Stream<String> of id:tag labels

mapMulti:
  order → out.accept("id:tag") for each tag
```

The exact same `tags` list is traversed in order; each tag produces one string. With no side effects or differing logic, the collected lists are identical.

### 15.2. Cases Worth Testing Further

- Order with zero tags: produces zero outputs.
- Order with one tag: produces one output.
- Order with multiple tags: preserves exact order.
- Empty order input: empty result.
- Null tag data: `List.copyOf` in the example rejects null elements.
- When replacing `toList()` with another terminal operation, re-verify ordering contracts and early-stopping behavior if the pipeline changes.

## 16. Guide to Choosing the Right Operation for the Problem

When reading a new requirement, start from **the shape of the transformation** and expected output multiplicity, not from the API name you want to use.

| Scenario | Option to consider | Why |
| --- | --- | --- |
| Each customer → one display name | `map` | One-to-one |
| Keep only active customers | `filter` | Keep/drop whole element |
| Each order → list of line items | `flatMap(order -> order.items().stream())` | Already has a sub-collection |
| Each code → several conditional warnings | `mapMulti` | Emit 0…N results across branches |
| `Stream<Optional<T>>` → `Stream<T>` | `flatMap(Optional::stream)` or `mapMulti` | Optional holds 0 or 1 element |
| CSV strings → many integers | `flatMapToInt` or `mapMultiToInt` | Primitive `int` output |
| `IntStream` → repeat numbers by rule | `IntStream.mapMulti` | Primitive expansion |
| Source is `Files.lines` | Often prefer `flatMap` with close management | Substreams hold resources |
| One input can emit millions of outputs | Revisit source/substream design | Avoid mapper pushing massive un-cancellable batches |
| Data errors must report details | `Result`/`Validation` handled explicitly | Do not silently drop errors via 0 outputs |

### 16.1. A Short Checklist

1. **Does the callback return a substream?** Choose `flatMap` when a substream is the natural model.
2. **Can the callback emit a few elements without a substream?** Consider `mapMulti`.
3. **Is the output primitive?** Look at `flatMapToInt/Long/Double` or `mapMultiToInt/Long/Double`.
4. **Need to run on Java 8/11?** `mapMulti` is unavailable; use a compatible approach.
5. **Does the source hold resources?** Define who is responsible for closing.
6. **Are there business errors to retain?** Return typed error data rather than filtering them out by default.
7. **Is output multiplicity per input large?** Evaluate laziness/cancellation; do not rely on `limit` to stop loops inside a mapper.
8. **Is there parallelism or side effects?** Check statelessness, encounter order, and thread safety.
9. **Is optimization truly needed?** Benchmark first and compare against the most readable solution.

## 17. Common Misconceptions

1. **“`flatMap` is just `map` with a longer name.”** False. `map` returns a single element (which could be a substream), whereas `flatMap` expands and flattens one layer.
2. **“`mapMulti` is only for filtering.”** False. It can emit 0, 1, or N results.
3. **“A `mapMulti` callback must return `Stream<R>`.”** False. The callback receives `Consumer<R>` and calls `accept`; it returns nothing.
4. **“`flatMap` flattens arbitrary infinite nesting levels.”** False. One `flatMap` removes one layer per the callback type; deeper nesting may need repeated steps.
5. **“`Stream.mapMulti` has existed since Java 8.”** False. It was added in Java 16.
6. **“`mapMulti` is guaranteed faster than `flatMap`.”** False. Performance depends on data and implementation.
7. **“`mapMulti` never allocates temporary memory.”** No such guarantee exists; the default implementation may use an internal buffer.
8. **“You can save the downstream consumer to emit later.”** False. The consumer is valid only within the scope of the mapper call providing it.
9. **“`flatMap` executes immediately when declaring the pipeline.”** False. It is an intermediate operation executed when a terminal operation requests data.
10. **“`limit(3)` guarantees a `for` loop inside `mapMulti` stops after three `accept` calls.”** False. The callback can keep emitting results; there is no direct cancellation signal to your loop.
11. **“Substreams from `Files.lines` never need closing.”** False. `flatMap` is contracted to close substreams, while the outer stream and I/O sources still require lifecycle management.
12. **“`mapMulti` automatically closes resources opened inside the mapper.”** False. The mapper must manage any resources it opens itself.
13. **“`out.accept(null)` is equivalent to emitting no result.”** False. It can emit a `null` element.
14. **“`mapMulti` automatically catches parse errors.”** False. Exceptions thrown by the callback can still fail the terminal operation.
15. **“`flatMap` with `Optional` cannot be used in Java 9.”** False. `Optional.stream` arrived in Java 9.
16. **“`parallelStream` guarantees the mapper is called in source order.”** False. Callback execution order can vary even when ordered terminal output is preserved.
17. **“`Stream.toList()` always returns a mutable list.”** False. `Stream.toList` returns a list that cannot be modified via standard mutating operations.
18. **“Using `flatMap`/`mapMulti` turns an I/O callback into a pure function.”** False. Stream syntax does not remove side effects.
19. **“Every `mapMulti` invocation must emit at least one result.”** False. Never calling `accept` is the valid way to emit 0 elements.
20. **“Dropping invalid results is always better than returning errors.”** False. When diagnostics or auditing are needed, flattening only successes loses information.

## 18. Practice Exercises

**Exercise 1 — Result types.** Given `Stream<List<String>>`, determine the types of `map(List::stream)` and `flatMap(List::stream)`. Why does one hold substreams while the other holds `String` directly?

**Exercise 2 — 0/1/N.** Write a `flatMap` taking numbers `[-1, 0, 2]`: negative emits nothing, 0 emits `"zero"`, positive `n` emits `n` copies of `"positive"`. Predict the output.

**Exercise 3 — Convert to mapMulti.** Rewrite Exercise 2 using `mapMulti` and `out.accept`, without returning substreams. If the callback emits no elements, how does the output change?

**Exercise 4 — Nested lists.** Given `List<List<Integer>>` containing `[1,2]`, `[]`, and `[3]`. Write both `flatMap` and `mapMulti` pipelines returning `[1,2,3]`.

**Exercise 5 — Optional.** Given `Stream<Optional<String>>` with `Optional.of("A")`, `Optional.empty()`, `Optional.of("B")`. Write two flattening approaches for JDK 17 and determine the output.

**Exercise 6 — Primitive streams.** From `Stream.of("1,2", "3")`, produce `int[] {1,2,3}` using `flatMapToInt` and `mapMultiToInt`. What happens if `"x"` appears?

**Exercise 7 — Type witness.** Write `Stream.of(1,2).<Number>mapMulti(...)` emitting both `Integer` and `Double` from each number. Why is the target type `Number` helpful?

**Exercise 8 — Domain data.** Given `Order(id, List<LineItem>)`. Write `flatMap` and `mapMulti` callbacks creating `OrderLine` instances carrying the Order's `id` on each line. Why does an empty order produce 0 results?

**Exercise 9 — Laziness and limit.** Predict the output of `Stream.of(1).<Integer>mapMulti((x, out) -> { for (int i = 0; i < 100; i++) out.accept(i); }).limit(3).toList()`. Can we conclude the `for` loop executes only three iterations?

**Exercise 10 — Side effects.** Explain why updating a shared `ArrayList` inside `parallelStream().mapMulti(...)` is risky. Propose how to collect results without external mutable state.

**Exercise 11 — Resources.** When a mapper opens `Files.lines(path)`, who is responsible for closing the substream with `flatMap`? How does that responsibility differ if switching to `mapMulti`?

**Exercise 12 — Errors needing explanation.** A parser encounters `"abc"` and `"0"` and business logic needs to report two distinct causes. Why are `parsePositiveInt` returning `Optional` and dropping elements via `mapMulti` insufficient? Propose an appropriate result type.

**Exercise 13 — Java version.** A project still runs Java 11. Which APIs in this lesson cannot be used directly? Replace one `mapMulti` example with `flatMap` that runs on Java 11.

**Exercise 14 — Stream limits.** One input can expand into millions of results while the caller only takes the first three. Why consider substreams or a lazy data source instead of a `for` loop pushing into `mapMulti`?

### Suggested Answers

- **Exercise 1:** `map(List::stream) : Stream<Stream<String>>`; `flatMap(List::stream) : Stream<String>`. `map` keeps one layer of substreams.
- **Exercise 2:** `Stream.of(-1,0,2).flatMap(n -> n < 0 ? Stream.empty() : n == 0 ? Stream.of("zero") : Stream.generate(() -> "positive").limit(n))`. Output `["zero", "positive", "positive"]`.
- **Exercise 3:** `.<String>mapMulti((n,out) -> { if(n<0)return; if(n==0){out.accept("zero");return;} for(int i=0;i<n;i++)out.accept("positive"); })`. Not calling `accept` emits 0 results.
- **Exercise 4:** `batches.stream().flatMap(List::stream)` or `batches.stream().<Integer>mapMulti((batch,out) -> batch.forEach(out))`.
- **Exercise 5:** `flatMap(Optional::stream)` or `.<String>mapMulti((opt,out) -> opt.ifPresent(out))`. Output `["A","B"]`.
- **Exercise 6:** `flatMapToInt(s -> Arrays.stream(s.split(",")).mapToInt(Integer::parseInt))` or `mapMultiToInt((s,out) -> { for(String part:s.split(",")) out.accept(Integer.parseInt(part)); })`. Encountering `"x"` throws `NumberFormatException` without an error-handling policy.
- **Exercise 7:** `.<Number>mapMulti((n,out) -> {out.accept(n);out.accept(n.doubleValue());})`. Both `Integer` and `Double` are `Number`.
- **Exercise 8:** `flatMap` returns a Stream of transformed items; `mapMulti` loops over items calling `out.accept(new OrderLine(...))`. An empty list yields no elements.
- **Exercise 9:** The content result is `[0,1,2]`, yet you cannot guarantee only three loop iterations run inside the mapper.
- **Exercise 10:** `ArrayList` is not thread-safe; use `toList`/an appropriate collector to accumulate outputs without mutating a shared list from callbacks.
- **Exercise 11:** `flatMap` closes mapped Streams after processing per contract. With `mapMulti`, the mapper must manage `try-with-resources` itself if opening resources.
- **Exercise 12:** `Optional.empty` discards the cause; use `Result<Integer, ParseError>` or a sealed type `Parsed | Invalid`, depending on whether fail-fast or error accumulation is needed.
- **Exercise 13:** `Stream.mapMulti` and `mapMultiTo...`/`IntStream.mapMulti` do not exist in Java 11; use `flatMap`, `flatMapToInt`, and `Optional.stream` accordingly.
- **Exercise 14:** A `mapMulti` mapper can push many elements in one invocation without a direct cancellation signal; substreams or a suitable `Spliterator` can better support demand-driven consumption.

## Conclusion

**`flatMap` and `mapMulti` solve the same one-to-many problem: each input element can produce zero, one, or many output elements.** `flatMap` asks the callback to **return a substream** for the API to flatten; `mapMulti` passes a **downstream consumer** for the callback to push values into. Choose `flatMap` when child sources are already Streams or need substream resource management; consider `mapMulti` when output counts are usually small and loops/conditionals fit naturally without substream allocation.

In Functional Programming design, what matters is understanding **data types and output multiplicity**, controlling callback purity, deciding how errors are handled, knowing Streams evaluate upon a terminal operation, and never assuming optimizations stop loops inside mappers. These distinctions produce code that is clearer in intent, easier to test, maintainable, and accurately benchmarked.
