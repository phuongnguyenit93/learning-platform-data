# Non-Interference with the Source and Avoiding Stateful Behavioral Functions

In Java, the **Stream API** lets us express data processing as a chain of transformations such as **filter**, **map**, **sorted**, and **collect**. This syntax resembles function composition: each step describes *how data should be transformed* rather than manually looping and managing elements. However, even a tidy-looking pipeline becomes very hard to understand if callbacks **mutate source data** or **read/write changing external state**.

Two of the most important design rules are **non-interference** (not interfering with the stream's data source) and **stateless behavioral parameters** (behavioral functions whose results do not depend on state that may change during processing). These are not mere aesthetic preferences: Streams can **evaluate lazily**, **short-circuit**, **optimize away certain stages**, or **run in parallel**. Side effects and shared state make those assumptions fragile.

This lesson belongs to the **Stream API** chapter of the **FUNCTIONAL_PROGRAMMING** module, connecting pure functions, immutable data, higher-order functions, composition, lazy evaluation, and reasoning about side effects. We clarify how non-interference differs from statelessness, when mutating source data breaks things, how to replace external accumulators with **map/filter/reduce/collect**, and how to design testable code for both sequential and parallel streams.

## Learning Objectives

After this lesson, you can:

1. Accurately describe **data sources**, **intermediate operations**, **terminal operations**, and when a pipeline executes.
2. Explain **non-interference**: callbacks and external actors must not mutate the source while the stream is running, unless the source explicitly supports concurrent modification per contract.
3. Distinguish **stateless lambdas**, **stateful behavioral lambdas**, and lambdas with **observable side effects**.
4. Recognize risks of **ConcurrentModificationException**, unpredictable results, and **race conditions**, without mistaking a specific exception for guaranteed detection of every bug.
5. Replace mutating external lists/variables with **map**, **filter**, **reduce**, **collect**, or an explicitly captured data snapshot.
6. Explain why **AtomicInteger** or **Collections.synchronizedList** does not make a state-dependent callback stateless.
7. Correctly evaluate behavior with **parallelStream**, **forEach**, **forEachOrdered**, **peek**, and terminal operation optimizations.
8. Design tests verifying unchanged source data, clearly typed transformations, and reproducible outcomes.

## 1. Stream Model: Source, Pipeline, and Lazy Evaluation

A stream expresses a processing sequence across three parts:

~~~text
Source
    |
    v
filter / map / distinct / sorted ...    <-- intermediate operations
    |
    v
collect / reduce / count / forEach ...  <-- terminal operation
    |
    v
Result or intentional side effect
~~~

Java 8+ example:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.stream.Collectors;

List<String> original = new ArrayList<>(
    Arrays.asList("  alpha ", "  ", " beta ")
);

List<String> normalized = original.stream()
    .map(String::trim)
    .filter(text -> !text.isEmpty())
    .map(text -> text.toUpperCase(Locale.ROOT))
    .collect(Collectors.toList());

System.out.println(normalized); // [ALPHA, BETA]
System.out.println(original);   // [  alpha ,   ,  beta ]
~~~

**original** is the source. Three **map/filter/map** operations create intermediate steps; **collect** triggers traversal and gathers results. Here callbacks do not mutate **original**; they produce new values or decide which elements stay.

### 1.1. A Pipeline Does Not Run Merely Upon Description

~~~java
import java.util.Arrays;
import java.util.stream.Stream;

Stream<String> pipeline = Arrays.asList(" A ", " B ")
    .stream()
    .map(value -> {
        System.out.println("Normalizing " + value);
        return value.trim();
    });

System.out.println("Pipeline built");
// Up to here, the map callback has not been called.

long size = pipeline.count();
~~~

Stream uses **lazy evaluation** for intermediate operations. Yet never treat log lines inside **map** as proof that a callback is guaranteed to execute whenever a terminal operation runs. Some terminal operations can **compute the result without traversing all elements** when enough information is known. For instance, with a known-size source, **count()** can skip invoking the mapper because `map` does not change element count.

To **intentionally observe transformed results**, use a terminal operation that genuinely needs transformed values, such as:

~~~java
List<String> normalized = Arrays.asList(" A ", " B ")
    .stream()
    .map(String::trim)
    .collect(java.util.stream.Collectors.toList());
~~~

Key rule: **never place essential actions inside map/peek expecting them to run**, and never infer side-effect order from source-code order when Stream can optimize or parallelize.

### 1.2. A Stream Is a Single-Use Pipeline

~~~java
import java.util.stream.Stream;

Stream<Integer> values = Stream.of(1, 2, 3);
long count = values.count();

// DO NOT reuse a finished stream:
// long another = values.count(); // Can throw IllegalStateException.
~~~

To process the same dataset again, **create a fresh stream from the source**. That differs from keeping a pipeline around like a reusable data object. If the source is mutable and changed between two stream creations, results can also differ.

### 1.3. A Stream Does Not Imply an Immutable List

Calling **source.stream()** does not copy or freeze the entire source. With an ArrayList source, a stream typically draws directly from **that ArrayList's elements** during traversal. Creating a Stream does not stop other references from mutating the source.

Hence, to reason accurately, you must know **who owns the source**, **whether the source can change**, and **when the terminal operation runs**.

## 2. Non-Interference: Do Not Mutate the Source During Processing

**Non-interference** requires behavioral parameters—such as lambdas passed to map/filter—not to modify **the stream's data source** when the source is not designed to support concurrent modification during traversal.

Example to avoid:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<Integer> source = new ArrayList<>(
    Arrays.asList(1, 2, 3, 4, 5)
);

// DO NOT DO THIS:
// List<Integer> selected = source.stream()
//     .filter(n -> {
//         if (n % 2 == 0) source.remove(n);
//         return n % 2 == 0;
//     })
//     .collect(Collectors.toList());
~~~

The **filter** callback both traverses **source** and removes elements from **source** itself. On some runs this throws **ConcurrentModificationException**; in others it yields unpredictable results. **There is no guarantee every interference will be caught by an exception**.

### 2.1. Writing It Properly with a New Result

~~~java
List<Integer> source = new ArrayList<>(
    Arrays.asList(1, 2, 3, 4, 5)
);

List<Integer> evens = source.stream()
    .filter(n -> n % 2 == 0)
    .collect(Collectors.toList());

System.out.println(evens);  // [2, 4]
System.out.println(source); // [1, 2, 3, 4, 5]
~~~

We describe **the desired output list** via result values rather than mutating the source during traversal. For problems requiring in-place removal from a collection, another option is using **removeIf** as **a separate update step** when no stream is traversing it:

~~~java
List<Integer> values = new ArrayList<>(
    Arrays.asList(1, 2, 3, 4, 5)
);

values.removeIf(n -> n % 2 == 0);
System.out.println(values); // [1, 3, 5]
~~~

**removeIf** intentionally mutates the collection per its contract. It is not a pure transformation, yet at least the write happens **at a clear boundary**, not interleaved inside a Stream pipeline over that same source.

### 2.2. Not Only Lambdas Can Interfere

Another thread can also mutate an ArrayList while a stream executes:

~~~java
// Scenario to avoid:
//
// Thread A: source.stream().filter(...).collect(...)
// Thread B: source.add(newItem) or source.remove(...)
//
// If the source does not support concurrent access by contract,
// the pipeline cannot be assumed to produce consistent results.
~~~

The Java compiler **cannot tell** whether another thread is mutating the source. Some collections use *fail-fast* structural modification checks, yet that is a **best-effort bug detector**, not a synchronization or data-safety guarantee.

### 2.3. Mutating Elements Can Also Break Reasoning

Suppose a list holds mutable objects:

~~~java
class Item {
    String code;

    Item(String code) {
        this.code = code;
    }
}

List<Item> items = Arrays.asList(
    new Item(" a "), new Item(" b ")
);

// Avoid when wanting a pure data-transformation pipeline:
// items.stream()
//     .map(item -> {
//         item.code = item.code.trim(); // Mutates object inside source.
//         return item;
//     })
//     .collect(Collectors.toList());
~~~

Even without adding or removing list elements, **mutating object state inside the source** can alter outputs of other callbacks and cause aliasing bugs. To keep input data unchanged, construct **new values** instead of mutating items in place.

~~~java
import java.util.stream.Collectors;

List<Item> normalizedItems = items.stream()
    .map(item -> new Item(item.code.trim()))
    .collect(Collectors.toList());
~~~

The output still uses the mutable `Item` class in this example, so creating new instances alone **is not enough for deep immutability**; design immutable result types and control reference ownership when immutability is truly required.

## 3. Stateless Behavioral Functions Differ from Merely “Not Mutating the Source”

A **stateless behavioral parameter** produces results **independent of any state that may change during stream execution**. This rule relates to non-interference yet **is not the same thing**.

### 3.1. Stateless Lambdas

~~~java
import java.util.function.Function;
import java.util.function.Predicate;

Function<Integer, Integer> square = n -> n * n;
Predicate<Integer> positive = n -> n > 0;

List<Integer> squares = Arrays.asList(-2, -1, 0, 2, 3)
    .stream()
    .filter(positive)
    .map(square)
    .collect(Collectors.toList());

System.out.println(squares); // [4, 9]
~~~

**square** and **positive** depend only on their arguments. Given the same number, they yield the same value; neither accesses mutable state nor mutates the source.

### 3.2. Lambda Depending on an External Counter

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger next = new AtomicInteger(0);

List<Integer> indexed = Arrays.asList(10, 20, 30)
    .stream()
    .map(value -> value + next.getAndIncrement())
    .collect(Collectors.toList());

System.out.println(indexed); // May be [10, 21, 32] in sequential order.
~~~

Here the mapper's result **does not depend solely on `value`**: it also depends on **how many times callbacks have been invoked**. If the Stream runs in parallel or optimizes differently, the pairing between elements and assigned indices can change. Thus this callback is **stateful**.

`AtomicInteger` makes incrementing atomic, yet **does not make the mapping stateless** and **does not guarantee stable index assignment per element** in parallel streams.

### 3.3. Not Mutating the Source Can Still Be Stateful

~~~java
java.util.concurrent.atomic.AtomicInteger threshold =
    new java.util.concurrent.atomic.AtomicInteger(2);

List<Integer> selected = Arrays.asList(1, 2, 3, 4)
    .stream()
    .filter(n -> n > threshold.getAndIncrement())
    .collect(Collectors.toList());
~~~

The lambda does not mutate the source list, yet **the filter condition** shifts with the counter's state. This is a **statelessness** bug, not necessarily a source-mutation bug.

Separate two questions:

| Question | If “yes”, what is the risk? |
| --- | --- |
| Does the callback mutate **the stream source**? | Violates non-interference on sources not supporting concurrent edits |
| Does callback output depend on **changing state**? | Violates statelessness, making results depend on execution order/schedule |

A callback can also produce side effects **without changing its return value**, such as logging. Side effects still require separate evaluation; **stateless**, **pure**, and **non-interfering** are related yet distinct concepts.

## 4. Replacing External State with Explicit Transformations

Most stateful callbacks appear because programmers try to use Streams to mimic **loops with accumulator variables**. A better fix is identifying **the desired output data** and picking the right Stream operation.

### 4.1. Building a New List: Use map + collect

Flawed intent:

~~~java
List<String> output = new ArrayList<>();

// Do not let map/forEach arbitrarily mutate output:
// source.stream()
//     .map(text -> {
//         output.add(text.trim());
//         return text;
//     })
//     .count();
~~~

Here `output` is **external state**, while `map`'s return value goes unused for building results. Since `count` may skip running the mapper, `output` may not reflect the intent. Right approach:

~~~java
List<String> source = Arrays.asList(" A ", " B ", " C ");

List<String> output = source.stream()
    .map(String::trim)
    .collect(Collectors.toList());

System.out.println(output); // [A, B, C]
~~~

Here **collect** gathers values; no callback needs to mutate a caller-held list.

### 4.2. Filtering Elements: Use filter

~~~java
List<Integer> numbers = Arrays.asList(1, 2, 3, 4, 5, 6);

List<Integer> even = numbers.stream()
    .filter(n -> n % 2 == 0)
    .collect(Collectors.toList());

System.out.println(even); // [2, 4, 6]
~~~

There is no need for tricks removing odd numbers from `numbers` inside `filter`. A filter step is a **predicate `T -> boolean`**, so prefer conditions depending only on `T` and fixed configuration values.

### 4.3. Attaching Indices: Use a Dedicated Index Source

Java Streams lack a built-in **zipWithIndex** in the core Stream API. Using a mutable counter inside `map` easily causes unstable results; for fixed-order data with fast indexed access, use **IntStream.range**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<String> names = Arrays.asList("Milo", "Luna", "Nova");

List<String> numbered = IntStream.range(0, names.size())
    .mapToObj(index -> index + ": " + names.get(index))
    .collect(Collectors.toList());

System.out.println(numbered);
// [0: Milo, 1: Luna, 2: Nova]
~~~

**index** comes from an explicit value source, not a counter incremented by callback schedule. When the source is unchanged, each index calculation can be reasoned about independently.

Note: this suits **ArrayList** or structures with fast random access. On a **LinkedList**, repeated `get(index)` calls can incur **quadratic cost**; prefer sequential iteration. Never use this indexing trick if the list is concurrently modified; use a stable snapshot or another data API.

### 4.4. Summing or Statistics: Use Primitive Streams

~~~java
List<Integer> amounts = Arrays.asList(5, 10, 15);

int total = amounts.stream()
    .mapToInt(Integer::intValue)
    .sum();

long count = amounts.stream()
    .filter(n -> n > 5)
    .count();

System.out.println(total); // 30
System.out.println(count); // 2
~~~

Do not place an external **AtomicInteger sum** outside the pipeline and increment it inside `forEach`. Using **sum**, **count**, **average**, **min/max**, or `reduce` expresses the goal directly with clear composition contracts.

### 4.5. Grouping Data: Use a Collector

~~~java
import java.util.Map;
import java.util.List;
import java.util.Arrays;
import java.util.stream.Collectors;

List<String> words = Arrays.asList(
    "apple", "ant", "banana", "book", "cat"
);

Map<Character, List<String>> byFirstLetter = words.stream()
    .collect(Collectors.groupingBy(word -> word.charAt(0)));

System.out.println(byFirstLetter.get('a')); // [apple, ant]
~~~

Classifier **word -> word.charAt(0)** needs no knowledge of existing groups. The collector manages building buckets instead of callbacks mutating an external `HashMap`. **groupingBy** uses memory and stateful data *internally inside the collector*, which is a contracted aggregation mechanism rather than callbacks sharing an arbitrary `Map`.

### 4.6. Library-Managed Stateful Operations Are Not Forbidden

Java Streams include built-in **stateful intermediate operations** such as **distinct**, **sorted**, and in certain contexts **limit/skip**. They may remember seen elements, sort, or track counts, implemented under the Stream API's own contract.

~~~java
List<Integer> sortedUnique = Arrays.asList(3, 1, 3, 2, 1)
    .stream()
    .distinct()
    .sorted()
    .collect(Collectors.toList());

System.out.println(sortedUnique); // [1, 2, 3]
~~~

**Do not equate “avoid stateful callbacks” with “never use sorted/distinct”.** What to avoid is **ad-hoc external state that lambda outputs depend on**, which the library cannot safely manage. Built-in stateful stages still incur memory cost and can limit parallel scaling; benchmark on large datasets.

## 5. Side Effects in Streams: forEach, forEachOrdered, and peek

**Side effects** are observable behaviors beyond returning a value: logging, mutating lists, updating shared variables, calling APIs, or writing to databases. Not every side effect is forbidden, yet they require **clear placement and contracts**.

### 5.1. forEach Is a Terminal Operation for Actions

~~~java
Arrays.asList("A", "B", "C")
    .stream()
    .forEach(System.out::println);
~~~

**forEach** is designed to run an action on elements. Printing to the console is an intentional side effect. Yet if the goal is **collecting output data**, `collect` states that intent more clearly:

~~~java
List<String> uppercase = Arrays.asList("a", "b", "c")
    .stream()
    .map(String::toUpperCase)
    .collect(Collectors.toList());
~~~

In a **parallel stream**, `forEach` does not necessarily follow **encounter order**, and actions may execute across multiple threads. Even on ordered streams, check whether side effects belong **after collecting**.

### 5.2. forEachOrdered Preserves Observation Order per Encounter Order

~~~java
import java.util.stream.IntStream;

IntStream.rangeClosed(1, 5)
    .parallel()
    .forEachOrdered(System.out::println);
// On an ordered stream: prints 1, 2, 3, 4, 5.
~~~

**forEachOrdered** guarantees actions execute in encounter order **when the stream has encounter order**. It also establishes a *happens-before* relationship between consecutive actions in that order, yet **does not promise all callbacks run on the same thread**. Enforcing order can reduce parallel throughput.

Do not use `forEachOrdered` to paper over a design that fundamentally needs **ordered computation returning a value**. In that case, an explicit sequential algorithm or indexed data can be simpler.

### 5.3. peek Is Helpful for Observation, Unfit for Core Logic

~~~java
List<Integer> values = Arrays.asList(1, 2, 3)
    .stream()
    .peek(n -> System.out.println("Received " + n))
    .map(n -> n * 2)
    .collect(Collectors.toList());
~~~

**peek** is often used to inspect elements flowing past a point during debugging. Never use it to save orders, compute metrics, record transaction states, or perform any task the program **must execute**.

### 5.4. Why Might peek/map Not Run in Some Pipelines?

~~~java
import java.util.Arrays;

long amount = Arrays.asList("A", "B", "C")
    .stream()
    .peek(System.out::println)
    .count();

// Never make presence/absence of log lines a business condition.
~~~

In modern Java implementations with known-size sources, **count** can compute the element count without running `peek`. The Java Stream API permits **optimizing away intermediate operations when proven not to affect the result**, including skipping side effects inside their callbacks.

Terminal operations like **forEach/forEachOrdered** are contracted to run element actions accordingly, yet intermediate callbacks must never carry critical side effects. **There is no general guarantee that side effects in intermediate behavioral parameters always execute for all elements or in the expected order**.

### 5.5. When I/O Is the Primary Goal, Choose an Explicit Boundary

Example sending independent notifications:

~~~java
// Sketch: notifier provided by the I/O layer.
// messages.stream()
//     .filter(this::isEligible)
//     .forEach(notifier::send);
~~~

This can be valid if **the real goal is executing an action per element** and the orchestration layer specifies error handling, retries, deduplication, rate limits, and ordering. Yet Stream does not provide transactions, idempotency, or exactly-once delivery. For critical I/O, usually:

1. **Compute the set of tasks** with pure functions.
2. **Validate and record** tasks to execute.
3. **Execute at a controlled I/O boundary** with errors, backpressure, retries, or transactions as needed.

Thus Stream processes data; the imperative shell coordinates side effects.

## 6. Parallel Streams Expose Shared-State Risks

A sequential pipeline with a stateful callback may **appear to work** because callbacks happen to run in a familiar order. Switching to **parallel()** exposes hidden bugs.

### 6.1. Never Append to a Shared ArrayList via Parallel forEach

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

List<Integer> output = new ArrayList<>();

// UNSAFE:
// IntStream.range(0, 10_000)
//     .parallel()
//     .forEach(output::add);
~~~

**ArrayList** is unsafe for concurrent appends like this. Lost data, corrupted values, exceptions, or erratic behavior can happen. One run yielding the right element count is not proof of safety.

Replace with a Collector:

~~~java
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<Integer> output = IntStream.range(0, 10_000)
    .parallel()
    .boxed()
    .collect(Collectors.toList());

System.out.println(output.size()); // 10000
~~~

With an ordered **IntStream.range** source and this collector, the output list preserves encounter order. **Collectors.toList()** makes no general promise on concrete list class, mutability, or thread safety; do not rely on unpromised traits.

### 6.2. SynchronizedList Does Not Solve Statelessness

~~~java
import java.util.Collections;
import java.util.ArrayList;

List<Integer> output =
    Collections.synchronizedList(new ArrayList<Integer>());

IntStream.range(0, 1_000)
    .parallel()
    .forEach(output::add);
~~~

Here `add` calls through the wrapper are synchronized per `synchronizedList`'s contract. Yet element order in `output` **is not guaranteed to match source order**, and callbacks still perform external side effects. If an ordered result list is needed, **collect** is clearer and easier to maintain.

A synchronized wrapper also does not make **compound action sequences** atomic, does not protect against out-of-band source mutations, and does not replace lifecycle control.

### 6.3. AtomicInteger Is Single-Operation Safe, Not Pairing-Stable

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

AtomicInteger sequence = new AtomicInteger();

List<String> labels = IntStream.range(0, 8)
    .parallel()
    .mapToObj(n -> sequence.getAndIncrement() + ":" + n)
    .collect(Collectors.toList());
~~~

Each `incrementAndGet` or `getAndIncrement` is **atomic**, yet which element `n` gets which index depends on **actual callback execution order**. A `labels` list collected in encounter order can still hold assigned indices **not ascending with `n`**.

For stable indices, use `n` directly from `IntStream.range`:

~~~java
List<String> labels = IntStream.range(0, 8)
    .parallel()
    .mapToObj(n -> n + ":" + n)
    .collect(Collectors.toList());
~~~

### 6.4. Do Not Assume Parallel Is Always Faster

Parallel streams incur task splitting, coordination, allocation, result merging, and resource contention costs. For small datasets, lightweight callbacks, blocking I/O, or order-sensitive stages, overhead can **exceed benefits**.

Measure latency and throughput on representative workloads; if most work is **I/O**, `parallelStream` is not a reliable async orchestration tool. Systems needing connection limits, retries, and timeouts usually fit **executors or policy-driven async frameworks** better.

## 7. Reduce and Collect: Accumulating Results Properly

Many stateful callbacks exist solely to **sum, concatenate strings, build lists, or aggregate statistics**. The Stream API has dedicated tools for these.

### 7.1. Reduce: Combining Values with an Appropriate Operator

~~~java
import java.util.Arrays;

int sum = Arrays.asList(1, 2, 3, 4)
    .stream()
    .reduce(0, Integer::sum);

System.out.println(sum); // 10
~~~

For parallel reductions, the combining operator must satisfy **identity**, **associativity**, and non-interference. If callbacks depend on mutable state or the operator is non-associative, output can vary with how Stream partitions data.

Example of **non-associative** subtraction:

~~~java
int subtraction = Arrays.asList(1, 2, 3)
    .stream()
    .reduce(0, (left, right) -> left - right);
// Sequential result: -6.
// Never use subtraction as a parallel reduction operator.
~~~

For **double**, even addition is not strictly bit-associative due to floating-point rounding. Specify error tolerances, stability requirements, and suitable summation strategies for financial or scientific workloads.

### 7.2. Never Use Reduce with a Shared Mutable Container

~~~java
import java.util.ArrayList;
import java.util.List;

// PATTERN TO AVOID:
// List<String> result = source.parallelStream().reduce(
//     new ArrayList<String>(),
//     (list, item) -> {
//         list.add(item);
//         return list;
//     },
//     (left, right) -> {
//         left.addAll(right);
//         return left;
//     }
// );
~~~

`reduce` expects **a value identity**, not a promise to allocate **one fresh container per thread**. Mutating the identity or accumulator like this breaks the reduction contract and is especially hazardous in parallel.

To **collect into a list**, use:

~~~java
List<String> result = source.parallelStream()
    .collect(Collectors.toList());
~~~

### 7.3. Collect Is Built for Managed Mutable Reduction

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;
import java.util.stream.Collectors;

List<String> names = Arrays.asList(" A ", " B ", " C ")
    .parallelStream()
    .map(String::trim)
    .collect(Collectors.toList());
~~~

A Collector defines **supplier**, **accumulator**, **combiner**, and (optionally) **finisher**. It can use **local mutable state inside result containers**, coordinated under the collector contract; that never grants `map`/`filter` lambdas permission to mutate an external `ArrayList`.

A simple three-argument collect:

~~~java
List<String> result = Arrays.asList("a", "b", "c")
    .parallelStream()
    .collect(
        ArrayList::new,
        List::add,
        List::addAll
    );
~~~

Each accumulation branch gets containers created and coordinated by `collect`; **there is no global `ArrayList` shared across all callbacks**. For standard needs, **Collectors.toList()** states intent more clearly.

### 7.4. Stateful Results Do Not Require Stateful Callbacks

~~~java
import java.util.Map;
import java.util.stream.Collectors;

Map<Integer, Long> countsByLength = Arrays.asList(
    "a", "b", "ab", "cat", "to"
).stream().collect(
    Collectors.groupingBy(
        String::length,
        Collectors.counting()
    )
);

System.out.println(countsByLength); // {1=2, 2=2, 3=1} (key order unguaranteed)
~~~

**String::length** is a stateless classifier; the collector manages updating internal counts. Never create a shared `HashMap` and mutate it inside `filter`/`map` to mimic `groupingBy`.

## 8. Creating Stable Sources and Choosing Appropriate Collections

Avoiding source mutation during stream execution is necessary, yet **a source easily mutated elsewhere** still undermines reproducibility. For business data requiring exact testing, examine **ownership** and **snapshots**.

### 8.1. Copying a Collection Before Processing

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.stream.Collectors;

List<String> source = new ArrayList<>(
    Arrays.asList("a", "b", "c")
);

List<String> snapshot = Collections.unmodifiableList(
    new ArrayList<>(source)
);

List<String> result = snapshot.stream()
    .map(String::toUpperCase)
    .collect(Collectors.toList());

source.add("d");

System.out.println(snapshot); // [a, b, c]
System.out.println(result);   // [A, B, C]
~~~

**new ArrayList<>(source)** captures structure and element references at a point in time. **Collections.unmodifiableList** blocks writes through the `snapshot` reference. Yet this is only a **shallow copy**: if elements are shared mutable objects, those objects can still be mutated.

If `source` is concurrently modified by another thread while copying, copying **is not automatically an atomic snapshot**. Use synchronization or concurrent/snapshot collections suited to the system.

### 8.2. Unmodifiable View Does Not Mean Snapshot

~~~java
List<String> source = new ArrayList<>(
    Arrays.asList("a", "b")
);

List<String> view = Collections.unmodifiableList(source);

source.add("c");
System.out.println(view); // [a, b, c]
~~~

A view only **disallows mutation through the `view` reference**; it still reflects mutations to the backing list. To freeze inputs, **copy then wrap**, or pick an appropriate immutable collection type.

### 8.3. List.of and List.copyOf by Java Version

Since Java 9, unmodifiable lists can be created via **List.of**; since Java 10 via **List.copyOf**:

~~~java
// Java 9+:
List<String> fixed = List.of("a", "b", "c");

// Java 10+:
List<String> copied = List.copyOf(source);
~~~

**List.of** forbids adding/removing/replacing elements and rejects null. **List.copyOf** produces an unmodifiable result and may reuse the source instance if it is already a compatible unmodifiable collection. Neither **deeply freezes** mutable element objects inside. For Java 8 support, copy and wrap as in Section 8.1.

### 8.4. Not Every Source Has the Same Concurrency Contract

Some structures allow streaming even while the source changes concurrently. For instance, **ConcurrentHashMap** supports *weakly consistent* traversal; **CopyOnWriteArrayList** uses a snapshot strategy for its iterator/spliterator per contract. What that means:

- Traversal may observe some updates and miss others, depending on contract and timing.
- It normally **does not guarantee a single transactional snapshot** of the changing structure.
- Stream lambdas must still be **stateless** and respect source properties.

~~~java
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<String, Integer> stock =
    new ConcurrentHashMap<>();
stock.put("A", 5);
stock.put("B", 8);

long positiveCount = stock.values()
    .stream()
    .filter(quantity -> quantity > 0)
    .count();
~~~

This runs validly on a concurrent source, yet if other threads update `stock` during traversal, **positiveCount does not necessarily represent an atomic snapshot**. Never infer exact inventory counts for business transactions solely from a collection being thread-safe.

### 8.5. Capturing Both Input Data and Business Context

A callback might avoid mutating the source yet still read **mutable configuration**:

~~~java
class PricingConfig {
    int minimum;

    PricingConfig(int minimum) {
        this.minimum = minimum;
    }
}

PricingConfig config = new PricingConfig(100);

// Callback depending on mutable configuration:
// source.stream()
//     .filter(price -> price >= config.minimum);
~~~

If `config.minimum` changes during stream execution, two elements can be checked against **different thresholds**. When a stable policy is desired, **snapshot the value once** before building the pipeline:

~~~java
final int minimum = config.minimum;

List<Integer> accepted = Arrays.asList(80, 100, 120)
    .stream()
    .filter(price -> price >= minimum)
    .collect(Collectors.toList());
~~~

Snapshotting once lets the lambda depend purely on **price** and a **fixed minimum**. If configuration must stay consistent across multiple fields, snapshot a cohesive immutable configuration object consistently rather than reading fields individually and assuming they belong to the same version.

## 9. Complete Java 8 Example: Processing Data Without Mutating the Source

Let us build a small program computing revenue of paid orders and producing a list of valid order IDs. This scenario exercises **source data**, **stateless functions**, and **collector results**.

### 9.1. Immutable Order Model

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.stream.Collectors;

public final class NonInterferingOrders {
    static final class Order {
        private final String id;
        private final long amountCents;
        private final boolean paid;

        Order(String id, long amountCents, boolean paid) {
            if (id == null || id.trim().isEmpty()) {
                throw new IllegalArgumentException("Empty ID");
            }
            if (amountCents < 0L) {
                throw new IllegalArgumentException("Negative amount");
            }
            this.id = id;
            this.amountCents = amountCents;
            this.paid = paid;
        }

        String getId() {
            return id;
        }

        long getAmountCents() {
            return amountCents;
        }

        boolean isPaid() {
            return paid;
        }
    }

    static long paidTotal(List<Order> orders) {
        return orders.stream()
            .filter(Order::isPaid)
            .mapToLong(Order::getAmountCents)
            .sum();
    }

    static List<String> paidOrderIds(List<Order> orders) {
        return orders.stream()
            .filter(Order::isPaid)
            .map(order -> order.getId().trim())
            .map(id -> id.toUpperCase(Locale.ROOT))
            .collect(Collectors.toList());
    }

    public static void main(String[] args) {
        List<Order> source = new ArrayList<>(Arrays.asList(
            new Order(" o-1 ", 1_000L, true),
            new Order(" o-2 ", 2_500L, false),
            new Order(" o-3 ", 3_000L, true)
        ));

        List<Order> stableInput = Collections.unmodifiableList(
            new ArrayList<>(source)
        );

        long total = paidTotal(stableInput);
        List<String> ids = paidOrderIds(stableInput);

        if (total != 4_000L) {
            throw new AssertionError("Wrong total: " + total);
        }
        if (!ids.equals(Arrays.asList("O-1", "O-3"))) {
            throw new AssertionError("Wrong ID list: " + ids);
        }
        if (source.size() != 3 || stableInput.size() != 3) {
            throw new AssertionError("Source mutated");
        }

        System.out.println(total); // 4000
        System.out.println(ids);   // [O-1, O-3]
    }
}
~~~

Here fields are **final**, there are no setters, and `Order` exposes no mutable references to callers. Thus this example model is simple enough to treat as immutable. In production applications, handle nested data, currency types, `long` overflow, rounding, and other business invariants.

### 9.2. Why Is This Pipeline Easy to Reason About?

- **Source:** `stableInput` is separately snapshotted and unmodified by the pipeline.
- **filter:** reads only the `paid` state of each `Order`.
- **mapToLong:** reads only `amountCents`; never writes to an outer `total` variable.
- **map:** builds new `String`s from IDs rather than mutating `Order`.
- **collect:** gathers outputs into a Stream-managed collection.
- **Side effects:** console printing lives strictly in `main` after results are computed.

**paidTotal** and **paidOrderIds** can be tested with simple fake data without databases or network APIs. Summation still needs attention to **`long` overflow** for huge inputs; to detect overflow, use `Math.addExact` inside a fitting reduction or a wider/bounded monetary type.

### 9.3. What If Callbacks Were Replaced with Stateful Behavior?

Approach not to use:

~~~java
// Not recommended:
// long[] total = {0L};
// orders.stream()
//     .filter(Order::isPaid)
//     .forEach(order -> total[0] += order.getAmountCents());
~~~

This turns the `total` array into **shared external state outside the stream**. It may produce the expected number sequentially under some conditions, yet resists safe parallelization and fails to express aggregation at the value level. **mapToLong(...).sum()** states intent far more cleanly.

## 10. Non-Interference Does Not Mean “Every Step Is Position-Independent”

A pipeline can involve **order dependence**, **short-circuiting**, and **keeping/dropping elements**. Callback statelessness does not erase those properties.

### 10.1. Short-Circuiting May Read Only Part of the Source

~~~java
import java.util.Arrays;

boolean containsNegative = Arrays.asList(4, 3, -1, 2)
    .stream()
    .anyMatch(n -> n < 0);

System.out.println(containsNegative); // true
~~~

**anyMatch** can stop as soon as it finds a matching element. If its callback sends a notification every time it runs, notification counts depend on **which elements happened to be checked**, not necessarily the entire source.

Likewise, `findFirst`, `findAny`, `allMatch`, `noneMatch`, and `limit` affect how much work runs. **Side effects inside callbacks are never an accurate ledger of all source elements**.

### 10.2. findFirst and findAny Differ in Parallel Execution

~~~java
import java.util.OptionalInt;
import java.util.stream.IntStream;

OptionalInt first = IntStream.range(0, 1_000)
    .parallel()
    .filter(n -> n % 37 == 0 && n > 0)
    .findFirst();

OptionalInt any = IntStream.range(0, 1_000)
    .parallel()
    .filter(n -> n % 37 == 0 && n > 0)
    .findAny();

System.out.println(first.orElse(-1)); // 37
// any may be another multiple of 37 depending on execution timing.
~~~

With an ordered `range` source, `findFirst` still means **the first element in order** matching the predicate. `findAny` may return **any matching element**, favoring parallel execution. The predicate `n -> ...` remains stateless in both; the terminal operation dictates the selection policy.

### 10.3. sorted and distinct Hold Internal State, Yet Callbacks Should Stay Pure

~~~java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;

List<String> sorted = Arrays.asList("bb", "a", "ccc", "bb")
    .stream()
    .distinct()
    .sorted(Comparator.comparingInt(String::length))
    .collect(Collectors.toList());
~~~

Comparator **String::length** relies on no counters or mutable variables. `sorted` may buffer elements internally, yet the comparator should define a **consistent comparison relation** obeying Comparator contracts. If a comparator changes results between comparisons of the same pair via global state, `sorted` can return wrong orders or violate sorting assumptions.

For elements of equal length, tie order in `sorted` depends on the operation contract and source ordering. Never use an external counter in a comparator to “break ties”; use **thenComparing** with a stable key when secondary ordering matters.

### 10.4. Stateful Computations Need Explicit Modeling

Not every problem fits independent `map`/`filter` steps. Examples:

- Computing running balances after each transaction in **chronological order**.
- Finding the first session crossing a threshold after accumulating prior values.
- Executing a workflow where step N+1 depends on **the I/O result of step N**.

These problems carry genuine state or sequential dependencies. Instead of sneaking counters/mutable holders into `map`, consider:

1. **An explicit sequential loop** with local state returning results at the end.
2. **reduce** if only one aggregate value is needed and a valid associative combiner exists.
3. A **pure state transition** from `(State, Input)` to `NewState`, orchestrated in an ordered loop/fold.
4. A dedicated abstraction like a workflow/state machine or scan library when **every intermediate state** is needed.

Functional programming does not mean eliminating all state. It encourages **making state explicit as data and clear transition rules**, rather than hiding shared state inside lambdas that Stream may invoke on arbitrary schedules.

## 11. Common Mistakes and Fixes

### 11.1. Mutating the Source Collection Inside filter

~~~java
// Wrong: traversing and mutating source at the same time.
// source.stream()
//     .filter(n -> {
//         if (n == 0) source.remove(n);
//         return n > 0;
//     })
//     .collect(Collectors.toList());
~~~

**Fix:** filter into a new list:

~~~java
List<Integer> positive = source.stream()
    .filter(n -> n > 0)
    .collect(Collectors.toList());
~~~

If the goal is **updating source**, perform the update separately with clear ownership before or after the stream—never inside a callback streaming over that same source.

### 11.2. Using map Merely to Mutate an Outer Variable

~~~java
// Semantically wrong:
// int[] sum = {0};
// source.stream()
//     .map(n -> { sum[0] += n; return n; })
//     .count();
~~~

**Fix:** map elements directly to values to compute, then use `sum`/`reduce`:

~~~java
int sum = source.stream()
    .mapToInt(Integer::intValue)
    .sum();
~~~

This both expresses business intent and avoids relying on whether the mapper runs under terminal optimizations.

### 11.3. Using a Counter to Number Elements in Parallel map

~~~java
// Avoid:
// AtomicInteger counter = new AtomicInteger();
// values.parallelStream()
//     .map(v -> counter.getAndIncrement() + ":" + v);
~~~

**Fix:** when source data is indexed and stable ordering is needed, use `IntStream.range` reading by index on a snapshot. If only assigning order-independent IDs, define an explicit ID policy rather than assuming a counter matches encounter order.

### 11.4. Thinking synchronizedList Turns forEach Into Proper collect

~~~java
// Avoids per-add races yet does not preserve ordering:
// List<T> output = Collections.synchronizedList(new ArrayList<T>());
// source.parallelStream().forEach(output::add);
~~~

**Fix:** use `collect` when gathering result data. If coordinating writes to an external resource, use a dedicated side-effect boundary designed for concurrency control and error handling.

### 11.5. Relying on Log Order in peek

~~~java
// Do not treat this as a reliable audit pipeline:
// source.stream()
//     .peek(value -> auditService.write(value))
//     .map(transform)
//     .count();
~~~

**Fix:** compute results or action plans first; audit at an execution boundary with exact guarantees. `peek` works for debugging, not mandatory business operations.

### 11.6. Mixing Clock Reads Into Callbacks

~~~java
// Depends on time state that can change per call:
// events.stream()
//     .filter(event -> event.expiresAtMs > System.currentTimeMillis());
~~~

**Fix:** capture the timestamp once at the boundary:

~~~java
final long nowMs = System.currentTimeMillis();

// Assuming Event.getExpiresAtMs() reads a fixed field:
// events.stream()
//     .filter(event -> event.getExpiresAtMs() > nowMs);
~~~

Clock reads stay **outside the pipeline**, while the predicate depends on a named snapshot. Still, snapshotting time does not make a mutable collection concurrently edited by other threads safe; verify both.

### 11.7. Using a Comparator with Mutable State

~~~java
// Avoid:
// AtomicInteger n = new AtomicInteger();
// items.stream()
//     .sorted((a, b) -> n.incrementAndGet() % 2 == 0 ? -1 : 1);
~~~

A comparator must provide a consistent ordering relation per contract. Outcomes driven by comparison call counts are unstable; sorting algorithms may compare the same pair multiple times.

**Fix:** compare on immutable keys:

~~~java
List<String> sorted = Arrays.asList("bb", "a", "ccc")
    .stream()
    .sorted(java.util.Comparator
        .comparingInt(String::length)
        .thenComparing(java.util.Comparator.naturalOrder()))
    .collect(Collectors.toList());

System.out.println(sorted); // [a, bb, ccc]
~~~

### 11.8. Confusing Collector-Managed Containers with External State

Collectors are allowed to perform contracted **mutable reduction**. That **does not** mean arbitrary `filter`/`map` lambdas may mutate a shared external `HashMap`. Prefer **Collectors.toList**, **groupingBy**, **toMap**, **joining**, **summarizingInt**, or a proper collector instead of “DIY collectors” via side effects.

### 11.9. Assuming parallelStream Always Preserves Print or Callback Order

**forEach** on parallel streams does not guarantee encounter order. **forEachOrdered** enforces action ordering yet can reduce parallelism. **collect** on ordered sources with order-preserving collectors keeps output value order, without implying callbacks run on one thread or intermediate side effects occur in that order.

### 11.10. Assuming unmodifiableList Means Deep Immutability

An unmodifiable view reflects changes via the original reference, and shallow copies keep mutable element objects. When business logic requires a consistent snapshot, evaluate **collection structure, nested objects, and synchronization during snapshotting**.

## 12. Practical Process for Designing Safe Streams

### Step 1 — Identify the Source

Is the source a collection, array, file, database cursor, or infinite stream? Does it have **encounter order**? Can it be mutated during processing? Who owns writes?

If the source is mutable and another thread may edit it, design **snapshotting or source-contract synchronization** before critical processing.

### Step 2 — Express Desired Output as a Value

Need a list of normalized order codes? Use **filter/map/collect**. Need total amount? Use **mapToLong/sum** or a lawful `reduce`. Need grouping? Use **groupingBy**. Never start from an external mutable result variable.

### Step 3 — Audit Every Lambda

For each callback, ask:

- Does it **read only parameters and stable configuration values**?
- Does it **write to the source** or mutate shared objects?
- Does it use counters, mutable caches, or time-varying state?
- If called in a different order, called multiple times, or elided under a valid optimization, would **business correctness** change?

### Step 4 — Choose Terminal Operation and Ordering

Not every pipeline traverses all elements. **anyMatch**, **findFirst**, **findAny**, **limit**, and **count** have different contracts and optimizations. Clarify whether you need **a value**, **a collection**, or **an action**.

### Step 5 — Choose Sequential vs. Parallel Based on Data

Start with a clear sequential pipeline and benchmark. Enable parallel only when work is large enough, callbacks are independent, and source/collector fit. Run parallel tests too to expose hidden assumptions.

### Step 6 — Place I/O at Intentional Boundaries

A pure computation pipeline can return a **list of decisions/actions**; a separate orchestration layer calls repositories, loggers, APIs, or message brokers. Critical side effects need contracts for ordering, errors, retries, idempotency, and monitoring—none of which the Stream API supplies automatically.

### Step 7 — Test Inputs, Outputs, and What Must Not Happen

Verify **the source is untouched** when required; verify output values and types; test empty inputs, duplicates, boundary items, large inputs, and parallel execution if supported.

Never take **the absence of `ConcurrentModificationException`** as proof of non-interference. Use signature review, reference ownership analysis, and targeted tests.

### Solution Selection Table

| Requirement | Prefer | Avoid |
| --- | --- | --- |
| Transform each element | map + collect | Mutating source collection in map |
| Filter by condition | filter | Removing elements inside filter |
| Attach fixed indices | IntStream.range on stable source | AtomicInteger inside parallel map |
| Sum/count | sum, count, lawful reduce | External counter/holder outside pipeline |
| Group | Collectors.groupingBy | Shared HashMap mutated in filter |
| Deduplicate and sort | distinct, sorted with stable comparator | Comparator relying on mutable state |
| Debug logging | cautious peek | Mandatory I/O inside peek |
| Run action per element | forEach/forEachOrdered with clear policy | Assuming transactions/exactly-once |
| Traverse concurrent source | Concurrent contract or snapshot | Unsafely sharing mutable ArrayList |
| Truly sequential stateful logic | Fold/state transition, explicit loop | Forcing map into an outer-variable loop |

## 13. Practice Exercises

### Exercise 1 — Finding Non-Interference Bugs

Given:

~~~java
List<Integer> data = new ArrayList<>(
    Arrays.asList(1, 2, 3, 4)
);

// data.stream()
//     .filter(n -> {
//         if (n == 2) data.remove(n);
//         return n % 2 == 0;
//     })
//     .collect(Collectors.toList());
~~~

Why is this code unsafe? If no exception occurs on your machine, can you conclude it is right? Rewrite it to collect even numbers without mutating `data`.

### Exercise 2 — Distinguishing Non-Interference and Statelessness

~~~java
AtomicInteger step = new AtomicInteger();

List<Integer> transformed = Arrays.asList(10, 20, 30)
    .stream()
    .map(n -> n + step.getAndIncrement())
    .collect(Collectors.toList());
~~~

Does the lambda mutate the source? Is it stateless? Will element-to-index pairing remain preserved when switching to `parallelStream`?

### Exercise 3 — Replacing an External Counter

From `[10, 20, 30]`, produce `"0:10"`, `"1:20"`, `"2:30"` without a mutable counter inside the callback. When does `IntStream.range` have poor cost for the source collection type?

### Exercise 4 — Predicting Side Effects with count

~~~java
long count = Arrays.asList("a", "b", "c")
    .stream()
    .peek(System.out::println)
    .count();
~~~

Can we assert all three `println` calls definitely execute? Why shouldn't audit logging live inside `peek`?

### Exercise 5 — Choosing map, filter, or collect

Design a pipeline accepting raw product codes; drop blank codes after trim, normalize to uppercase using `Locale.ROOT`, and return a new list. Prove source data is untouched.

### Exercise 6 — Parallel and ArrayList

Why is the following unsafe?

~~~java
List<Integer> out = new ArrayList<>();
// IntStream.range(0, 10000)
//     .parallel()
//     .forEach(out::add);
~~~

Rewrite using **boxed** and **Collectors.toList()**. Does the resulting list preserve encounter order?

### Exercise 7 — Does AtomicInteger Make a Callback Stateless?

Analyze:

~~~java
AtomicInteger counter = new AtomicInteger();

List<String> tags = IntStream.range(0, 100)
    .parallel()
    .mapToObj(n -> counter.getAndIncrement() + ":" + n)
    .collect(Collectors.toList());
~~~

What problem does `AtomicInteger` solve, and what does it **not** solve? Produce stable tags independent of thread scheduling.

### Exercise 8 — Non-Associative Reduce

Compute by hand:

~~~text
((0 - 1) - 2) - 3

0 - ((1 - 2) - 3)
~~~

Do both groupings yield the same result? Why is using subtraction in parallel reduction dangerous?

### Exercise 9 — Distinguishing reduce and collect

A developer uses **reduce(new ArrayList<>(), accumulator calling list.add, combiner calling list.addAll)** on `parallelStream`. Explain the modeling flaw and rewrite using a standard Collector.

### Exercise 10 — Snapshot vs. Unmodifiable View

Given:

~~~java
List<String> origin = new ArrayList<>(
    Arrays.asList("a", "b")
);
List<String> view = Collections.unmodifiableList(origin);
origin.add("c");
~~~

What does `view` contain? Create a **structurally unmodifiable copy** that does not reflect `"c"` added afterward. Does that copy deeply freeze mutable element objects?

### Exercise 11 — Clock and Configuration

A pipeline filters events against `System.currentTimeMillis()` inside the predicate. Describe the risk near expiration boundaries and redesign using a single captured timestamp.

### Exercise 12 — forEach and forEachOrdered

Given **IntStream.range(0,5).parallel()**. Compare ordering guarantees of **forEach(System.out::println)** and **forEachOrdered(System.out::println)**. Can we infer all `forEachOrdered` callbacks run on one thread?

### Exercise 13 — Does ConcurrentHashMap Mean Snapshot?

A service counts positive values in a `ConcurrentHashMap` while other threads keep updating counts. Does using a concurrent map guarantee the count reflects a single point-in-time state? If business logic needs transactionally exact metrics, what else is required?

### Exercise 14 — Testing a Pure Function

Write **List<String> normalize(List<String> source)** using trim, dropping empty strings, and uppercasing. Construct a fixed input, call it twice, compare outputs, and verify `source` is unchanged. Can **Stream.toList()** be used on Java 8?

### Exercise 15 — When Not to Use Streams

You must compute **running balances after each transaction in order**, outputting all intermediate balances as a list. Is this an independent per-transaction `map`? Choose an explicit sequential-state design or a suitable scan/fold, and explain why an external counter inside `map` is a bad answer.

## 14. Reference Answers

**Ex 1.** The callback deletes elements from the same list being traversed; this can throw or corrupt outputs. Absence of exceptions does not prove correctness. Fix:

~~~java
List<Integer> even = data.stream()
    .filter(n -> n % 2 == 0)
    .collect(Collectors.toList());
~~~

**Ex 2.** The lambda does not mutate the source, yet relies on an incrementing counter, so it is **stateful**. With `parallelStream`, index assignment order is not guaranteed to match sequential order.

**Ex 3.** Use `IntStream.range`:

~~~java
List<Integer> data = Arrays.asList(10, 20, 30);

List<String> result = IntStream.range(0, data.size())
    .mapToObj(i -> i + ":" + data.get(i))
    .collect(Collectors.toList());
~~~

On `LinkedList`, repeated `get(i)` incurs quadratic cost; an indexed sequential loop or different data structure fits better.

**Ex 4.** No. `count` can leverage known source size and skip `peek`. Never use `peek` to guarantee auditing or business side effects.

**Ex 5.** Example:

~~~java
List<String> result = source.stream()
    .map(String::trim)
    .filter(s -> !s.isEmpty())
    .map(s -> s.toUpperCase(Locale.ROOT))
    .collect(Collectors.toList());
~~~

Neither `source` nor source elements are mutated when elements are immutable `String`s.

**Ex 6.** `ArrayList` is unsafe for concurrent `add` calls. Use:

~~~java
List<Integer> out = IntStream.range(0, 10_000)
    .parallel()
    .boxed()
    .collect(Collectors.toList());
~~~

With an ordered `IntStream.range` source and this collector, results preserve encounter order without depending on callback invocation order.

**Ex 7.** `AtomicInteger` ensures atomic counter updates, **not** that element `n` receives sequence number `n`. Fix:

~~~java
List<String> tags = IntStream.range(0, 100)
    .parallel()
    .mapToObj(n -> n + ":" + n)
    .collect(Collectors.toList());
~~~

**Ex 8.** **((0 - 1) - 2) - 3 = -6**; **0 - ((1 - 2) - 3) = 4**. Subtraction is non-associative, so grouping in parallel reduce changes the answer.

**Ex 9.** The identity is a shared mutable `ArrayList` under `reduce`; mutating it breaks composition rules and is especially unsafe in parallel merging. Fix:

~~~java
List<String> result = source.parallelStream()
    .collect(Collectors.toList());
~~~

**Ex 10.** `view` sees `[a, b, c]` because it wraps `origin`. Create a snapshot:

~~~java
// Capture before origin.add("c") if wanting only [a, b].
List<String> fixed = Collections.unmodifiableList(
    new ArrayList<>(origin)
);
~~~

For mutable element objects, this remains a shallow copy.

**Ex 11.** Reading the clock per callback can evaluate elements against different timestamps, especially near expiration boundaries. Capture once beforehand:

~~~java
final long nowMs = System.currentTimeMillis();
// Then use nowMs inside the predicate.
~~~

Event data and policy must still stay stable.

**Ex 12.** `forEach` on parallel streams guarantees no order. `forEachOrdered` preserves encounter order when ordered, yet does not promise single-thread execution.

**Ex 13.** `ConcurrentHashMap` does not guarantee an atomic snapshot during concurrent updates. For transactionally accurate metrics, use consistent snapshots, transactions/locking, versioning, or aggregation mechanisms matching system requirements.

**Ex 14.** Write `normalize` using `map`/`filter`/`collect`, compare outputs with `equals`, and verify `source` against an initial copy. **Stream.toList()** exists only from Java 16, not Java 8; on Java 8 use **collect(Collectors.toList())**.

**Ex 15.** Intermediate balances depend on prior balances, not an independent `map`. Use a sequential loop with a local variable building the output list, or an explicitly modeled stateful scan/fold abstraction. Never use an external counter in parallel `map` to pretend steps are independent.

## Key Takeaways

- **Non-interference**: never mutate **the stream source** during processing, except where the source carries an explicit concurrent modification contract. `ConcurrentModificationException` does not catch every violation.
- **Stateless behavioral parameters**: outputs of `map`/`filter`/comparators must not depend on mutable state changing across calls. **Not mutating the source** does not guarantee **statelessness**.
- **Pure lambdas** simplify reasoning, yet lambda syntax alone does not eliminate I/O, clocks, or global variables. `AtomicInteger`/`synchronizedList` may solve low-level races without making stateful callbacks stateless.
- Use **map/filter** to transform/filter, **reduce/sum/count** to aggregate, and **collect/groupingBy** to gather results; avoid mutating external lists/counters outside the pipeline.
- Use **peek** cautiously for observation; **map/peek can be elided by valid optimizations**. Never place mandatory business side effects inside intermediate callbacks.
- **forEach** is an action-oriented terminal operation; **forEachOrdered** preserves encounter order when present, yet does not mean single-threaded or transactional execution.
- **parallelStream** exposes shared-state risks; never assume parallel is faster or safer by default. Pick sources, collectors, and concurrency strategies per actual contracts.
- **Collections.unmodifiableList** over an original list is only a view; structural snapshots require copying. Shallow copies do not freeze mutable element objects.
- When a problem truly has sequential state dependencies, **model state explicitly** via a fold or suitable loop rather than hiding state inside callbacks Stream may schedule arbitrarily.

Good Stream design ensures **clear ownership of data sources**, **callbacks expressing independently verifiable transformations**, and **isolated execution boundaries for significant side effects**. That way, Stream's lazy optimizations, short-circuiting, and parallelism become safe tools rather than sources of unpredictable behavior.
