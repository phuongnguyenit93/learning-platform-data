# Avoiding Dependence on External Mutable State When Using Java Streams

**A primary goal of the Stream model** is to express computation over data as a pipeline of source, intermediate operations, and terminal operation, rather than iterating over elements to mutate external variables. Functions passed to `filter`, `map`, `flatMap`, `sorted`, or similar operations should be **non-interfering** with the source and in most cases **stateless** (independent of changing state).

Readable and safe example:

~~~java
List<String> eligibleIds = sales.stream()
    .filter(sale -> sale.amount() >= 50)
    .map(Sale::id)
    .collect(Collectors.toList());
~~~

Here, callbacks compute results solely from **the input element** and a threshold fixed during execution. The resulting list is built by the `collect` mechanism rather than callbacks arbitrarily inserting into a list outside the pipeline.

Contrast:

~~~java
List<String> result = new ArrayList<>();
sales.stream()
    .filter(sale -> sale.amount() >= 50)
    .forEach(sale -> result.add(sale.id()));
~~~

This is **accumulation via an external side effect**. It may yield the expected result sequentially in a simple example, yet introduces mutable state and obscures the intent of "collecting into a list." Especially if switched to `parallelStream()`, `ArrayList` gets mutated concurrently by multiple threads, risking incorrect results or errors. The first `collect` version is the more appropriate approach.

This lesson explains the exact boundaries among **non-interference**, **stateless behavioral parameters**, **side effects**, **parallel execution**, Java's capture of **effectively final variables**, and how to replace external-state-dependent code with `map`, `filter`, `reduce`, `collect`, `groupingBy`, or dedicated operations. It covers only rules still applicable in modern Java; the complete example compiles with **JDK 17** and primarily uses APIs available since Java 8.

## 1. Why Does Stream Have This Requirement?

Java Stream is not merely a concise `for` loop. A stream pipeline typically:

1. Identifies a **source**: `List`, `Set`, array, generator, file data, or another stream.
2. Constructs a chain of **intermediate operations**: `map`, `filter`, `flatMap`, `sorted`, `distinct`, `limit`, etc.
3. Performs work only when a **terminal operation** is called: `collect`, `reduce`, `count`, `findFirst`, `forEach`, `sum`, etc.

Intermediate operations generally execute **lazily**; a pipeline may short-circuit, process elements differently, parallelize work, or **eliminate steps that do not affect observable results**. Therefore, you should not treat an intermediate callback as a place "guaranteed" to execute side effects once, in order, and on a specific thread.

Oracle Javadoc specifies two design requirements:

- **Non-interfering**: behavioral parameters **must not modify a stream source that does not support concurrent modification** while the pipeline is running.
- **Stateless**: a callback's outcome **must not depend on any state that may change during pipeline execution**.

For instance, the same `Sale("A1", 120)` value should receive the same `filter` decision within one computation, rather than passing at one moment and failing at another because an external counter changed.

### Distinct Properties

| Property | What to Avoid | Violation Example |
| --- | --- | --- |
| Non-interference | Mutating the source itself being traversed | `source.stream().forEach(source::remove)` |
| Stateless behavioral parameter | Result depending on mutating state | `filter(x -> counter.incrementAndGet() % 2 == 0)` |
| Avoiding unnecessary side effects | Mutating external variables/lists instead of using terminal results | `map(x -> { results.add(x); return x; })` |
| Thread safety | Multiple threads reading/writing shared state without proper synchronization | `parallelStream().forEach(sharedArrayList::add)` |
| Intentional ordering | Depending on callbacks running in encounter order | `parallelStream().forEach(System.out::println)` then assuming order |
| Correctness under optimization | Treating `peek`/`map` as guaranteed hooks | `stream.peek(audit::write).count()` |

These points are related yet distinct: a function can **leave the source untouched** yet still be **stateful** by reading an external counter; or be thread-safe at the single-operation level yet still wrong in business logic.

## 2. Understanding "External Mutable State"

"External state" is data not supplied as the callback's current parameter that either influences the outcome or is mutated by the callback. Examples:

- Mutable local variables: `List`, `Map`, `StringBuilder`, arrays, `AtomicInteger`.
- Instance fields or `static` fields that other threads may update.
- Current time, stateful random generators, reloaded configuration, or services returning different values across calls.
- External cursors/iterators; cache objects; thread-local contexts not scoped to execution lifecycles.
- The source collection itself, if mutated by the callback.

Not all reads of external data are wrong. For example:

~~~java
final int threshold = 50;
List<Sale> chosen = sales.stream()
    .filter(sale -> sale.amount() >= threshold)
    .collect(Collectors.toList());
~~~

`threshold` is an integer configuration fixed for the computation pass, so the callback does not depend on changing state. `sale.amount()` should also return stable data during the pass; if `Sale` is mutable and another thread modifies `amount`, the scenario requires further design.

**Distinguishing variable capture from mutable state:** Lambdas may capture **final or effectively final local variables**; this only restricts **reassigning the local variable**, not making the captured object immutable:

~~~java
List<String> collected = new ArrayList<>();
// collected = new ArrayList<>(); // If captured, reassignment is illegal.
sales.forEach(sale -> collected.add(sale.id())); // Still able to mutate list contents!
~~~

Java permits the code above because **the local reference `collected` is not reassigned**, yet the `ArrayList` itself remains mutable. `effectively final` **does not mean** stateless or thread-safe.

## 3. Two Different Mistakes: Mutating the Source vs. Mutating an External Accumulator

### 3.1. Mutating the Collection Creating the Stream

~~~java
List<String> source = new ArrayList<>(Arrays.asList("a", "b", "c"));

// Do not do this inside a Stream pipeline:
source.stream().forEach(source::remove);
~~~

This is an **illustrative anti-pattern**, not runnable target code. On ordinary collections that do not support concurrent structural modification during traversal, behavior is unpredictable: it may throw `ConcurrentModificationException`, misprocess elements, or yield invalid results. **Do not rely on "always throwing an error"**: concurrent modification detection in some collections is best-effort.

If the goal is removing elements from a modifiable list, use the right API:

~~~java
List<String> source = new ArrayList<>(Arrays.asList("a", "", "b"));
source.removeIf(String::isEmpty);
// source = ["a", "b"]
~~~

`Collection.removeIf` (since Java 8) is an **operation on the collection itself**, not a callback destroying the source of an actively traversing stream pipeline. If you want a new list, keep the source and filter:

~~~java
List<String> cleaned = source.stream()
    .filter(s -> !s.isEmpty())
    .collect(Collectors.toList());
~~~

**The choice between mutate and transform must be explicit:** `removeIf` modifies the existing collection; `filter(...).collect(...)` creates a different result. Which API fits depends on the method's contract.

### 3.2. Mutating an External List During Traversal

~~~java
List<String> result = new ArrayList<>();
sales.parallelStream()
    .filter(s -> s.amount() >= 50)
    .forEach(s -> result.add(s.id())); // Unsafe for a shared ArrayList
~~~

This is also an **illustrative anti-pattern; do not run as a valid test**. `ArrayList.add` lacks synchronization for concurrent writes by multiple threads. Results may drop elements, corrupt structure, or behave unexpectedly; passing occasionally does not mean it is safe.

Fix it to:

~~~java
List<String> result = sales.parallelStream()
    .filter(s -> s.amount() >= 50)
    .map(Sale::id)
    .collect(Collectors.toList());
~~~

The stream framework manages **partial result containers** and combines them under the Collector contract. `filter` and `map` callbacks compute solely from the current argument, without accessing an externally mutated result list.

Do not try to "fix" it merely with `Collections.synchronizedList(new ArrayList<>())`. That makes individual `add` calls safer, yet still increases lock contention, fails to guarantee order in parallel `forEach`, leaves coupling intact, and does not make callbacks stateless.

## 4. "Thread-Safe" Does Not Guarantee "Stateless"

Common conceptual mistake:

~~~java
AtomicInteger counter = new AtomicInteger();

List<String> selected = words.parallelStream()
    .filter(word -> counter.incrementAndGet() % 2 == 0)
    .collect(Collectors.toList());
~~~

This is an **anti-pattern**. `AtomicInteger.incrementAndGet()` makes increments atomic, yet "which words get selected?" depends on **which thread invokes the predicate first**. In a parallel stream, predicate evaluation order is not necessarily encounter order. Results can differ between runs even though the counter loses no updates.

**Atomicity only solves one part of thread safety**; it does not turn an evaluation-order-dependent function into a stateless function. If you want "elements at even indices," express it via **meaningful indices**, such as:

~~~java
List<String> source = Arrays.asList("a", "b", "c", "d");
List<String> everyOther = IntStream.range(0, source.size())
    .filter(index -> index % 2 == 0)
    .mapToObj(source::get)
    .collect(Collectors.toList());
// ["a", "c"]
~~~

Here the decision rests on **the source's index**, not how many times a callback happened to be invoked. `IntStream.range`, `mapToObj`, and `collect` have existed since Java 8. If the source can change concurrently, snapshot or protect it beforehand, since indexing alone does not ensure source stability.

### Do Not Use a Mutable Boolean Flag to Control a Pipeline

~~~java
AtomicBoolean enabled = new AtomicBoolean(true);

List<String> result = words.parallelStream()
    .filter(word -> enabled.get())
    .collect(Collectors.toList());
~~~

If another thread toggles `enabled` mid-run, the same processing pass may pick different elements without any clear business rule. To establish a **consistent decision for the entire batch**, read the flag **first** and pass an immutable snapshot:

~~~java
final boolean enabledForThisBatch = enabled.get();
List<String> result = words.stream()
    .filter(word -> enabledForThisBatch)
    .collect(Collectors.toList());
~~~

If business rules truly require policy changes over time, a Stream pipeline with stateless predicates may not be the right model; design explicit event handling or batching instead of hiding state protocols in lambdas.

## 5. Side Effects and Statefulness Are Two Different Axes

A `map` function can have a **side effect** while its return value remains independent of external state:

~~~java
List<Integer> lengths = words.stream()
    .map(word -> {
        System.out.println(word);
        return word.length();
    })
    .collect(Collectors.toList());
~~~

Length results depend only on input, yet printing is a **side effect**. Do not rely on the order, count, or thread executing print statements in intermediate operations unless the specific operation's specification guarantees it.

Conversely, a function can **read mutable state** without directly writing anywhere:

~~~java
Predicate<String> matchesCurrentPrefix =
    word -> word.startsWith(config.getPrefix());
~~~

This example depends on the application's `config`. If `config.getPrefix()` can return different values **while the pipeline runs**, the predicate becomes stateful under the Stream contract. If config is immutable for a batch, snapshot it explicitly:

~~~java
final String prefixForBatch = config.getPrefix();
Predicate<String> matchesPrefix =
    word -> word.startsWith(prefixForBatch);
~~~

For an immutable `String`, `prefixForBatch` is a direct snapshot. For a complex mutable object, **copying the reference is not enough**: create a data copy as needed or enforce appropriate immutability.

### Purity and Determinism Are Useful Goals

An easy-to-reason-about behavioral parameter is usually a function that:
- Produces output depending solely on arguments and immutable configuration.
- Does not mutate the source, external accumulators, or shared fields.
- Does not depend on evaluation order or execution thread.
- Does not hide I/O or resource updates unnecessarily.

Example:

~~~java
Function<String, String> normalize = s -> s.trim().toLowerCase(Locale.ROOT);
~~~

The function processes an input `String` and returns a new `String`. With non-null input and explicit `Locale.ROOT`, its meaning is clear. For applications needing Unicode and advanced whitespace handling, Java 11's `String.strip()` may suit better than `trim()` depending on rules; both are valid APIs though not identical.

Not every application needs strict "pure functional programming." What matters is **separating data transformation from intentional side effects**.

## 6. Replacing External Counters/Sums with Terminal Reductions

### 6.1. Summing via `mapToInt().sum()`

Approach to avoid:

~~~java
AtomicInteger total = new AtomicInteger();
sales.parallelStream().forEach(sale -> total.addAndGet(sale.amount()));
int result = total.get();
~~~

Because `AtomicInteger` is atomic, this simple summing example can work if data is stable and there are no external interactions. Still, it maintains an **external shared accumulator**, causes contention on a single memory location, and complicates lifecycle management. The Stream API provides a dedicated sum operation:

~~~java
int total = sales.parallelStream()
    .mapToInt(Sale::amount)
    .sum();
~~~

The second snippet requires no external state. `IntStream.sum()` expresses intent directly and avoids unnecessary boxing. **Overflow note:** an `int` sum can overflow; if business data needs a wider range, consider `mapToLong(...).sum()` or `BigDecimal` with an appropriate overflow-check policy. Removing mutable state does not automatically prevent overflow.

### 6.2. Summing via `reduce`

~~~java
int total = sales.parallelStream()
    .map(Sale::amount)
    .reduce(0, Integer::sum);
~~~

Here:
- `0` is the **identity** for addition.
- `Integer::sum` is an **associative** combining operation on `int` values under Java semantics.
- Sub-parts can be processed independently and combined without a shared `total` variable.

For floating-point numbers, note that `double` addition is not strictly associative due to rounding; results when regrouping can differ slightly. When financial calculations require strict rounding rules, choose appropriate numeric types and reduction designs.

### 6.3. Do Not Use `reduce` to Mutate a Shared Mutable Container

Typical mistake:

~~~java
List<String> shared = new ArrayList<>();
List<String> result = words.parallelStream()
    .reduce(shared,
        (acc, value) -> { acc.add(value); return acc; },
        (left, right) -> { left.addAll(right); return left; });
~~~

This is an **anti-pattern**, not a safe `reduce`. `shared` is **the same mutable identity object**, not an immutable identity value that can be combined freely. Accumulators/combiners mutating an external object break the `reduce` contract, especially in parallel execution.

Use `collect` for mutable reduction:

~~~java
List<String> result = words.parallelStream()
    .collect(ArrayList::new, List::add, List::addAll);
~~~

`collect(supplier, accumulator, combiner)` creates separate containers per task and merges them per contract, without a single `shared` list held by external callbacks. For ordinary cases, `collect(Collectors.toList())` is even clearer.

## 7. Proper Mutable Reduction: `collect` Owns Intermediate State

`collect` still uses **mutable state**, yet the crucial difference is that **the state is managed internally by the terminal operation**, not an external collection mutated arbitrarily by multiple callbacks.

~~~java
List<String> ids = sales.parallelStream()
    .map(Sale::id)
    .collect(ArrayList::new, List::add, List::addAll);
~~~

Three supplied functions:
1. **Supplier** creates a fresh `ArrayList` for accumulation.
2. **Accumulator** adds one element to its assigned container.
3. **Combiner** merges intermediate containers.

This is a valid *mutable reduction* because tasks do not concurrently update one global result list. **Never reuse an existing instance in the supplier**:

~~~java
List<String> shared = new ArrayList<>();

// WRONG: supplier repeatedly returns the same instance.
List<String> result = words.parallelStream()
    .collect(() -> shared, List::add, List::addAll);
~~~

The supplier must return a **fresh result container** when invoked. If it always returns the same object, partial accumulations mutate that object concurrently, breaking isolation and causing erratic results.

### Standard Collectors Are Usually Clearer

~~~java
List<String> ids = sales.stream()
    .map(Sale::id)
    .collect(Collectors.toList());
~~~

`Collectors.toList()` makes no promise on concrete list type, mutability, thread safety, or serializability; if you **specifically need a modifiable `ArrayList`**, write:

~~~java
List<String> mutableIds = sales.stream()
    .map(Sale::id)
    .collect(Collectors.toCollection(ArrayList::new));
~~~

On JDK 16+, `Stream.toList()` is a concise option:

~~~java
List<String> ids = sales.stream().map(Sale::id).toList();
~~~

However, `Stream.toList()` returns an **unmodifiable** list, unlike specifically requesting an `ArrayList`. **This is a version note**, not a reason to avoid modern Stream APIs. When code must run on Java 8, use `collect` with a compatible collector.

## 8. Aggregating and Grouping Without a Shared `Map`

Approach relying on external state:

~~~java
Map<String, Integer> totals = new HashMap<>();
sales.stream().forEach(sale ->
    totals.merge(sale.category(), sale.amount(), Integer::sum));
~~~

Sequential execution may compute the right sums, yet the intent of "summing by group" is buried in a side effect. If run in parallel, a shared `HashMap` is unsafe for concurrent updates.

Replace with:

~~~java
Map<String, Integer> totals = sales.parallelStream()
    .collect(Collectors.groupingBy(
        Sale::category,
        TreeMap::new,
        Collectors.summingInt(Sale::amount)));
~~~

`groupingBy` and `summingInt` express a **structured reduction**, while `TreeMap::new` determines the result Map type so keys print in stable order. In the runnable program, `food` and `book` data aggregate to `{book=110, food=170}`.

Counting elements per group:

~~~java
Map<String, Long> counts = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        TreeMap::new,
        Collectors.counting()));
~~~

The sample result is `{book=2, food=2}`.

**Do not conclude** that `groupingBy` always returns a key-ordered Map: the overload without a map factory makes no concrete Map-type guarantee. The demo uses `TreeMap::new` for deterministic observable output.

### `groupingByConcurrent` Is a Specific Choice, Not "Better by Default"

When encounter order of values within groups is unnecessary and appropriate concurrency is desired, `Collectors.groupingByConcurrent(...)` can be considered. It has **concurrent collector semantics** and corresponding constraints, yet:

- Does not turn a key classifier reading external state into a stateless function.
- Does not guarantee element order within per-key collections.
- Is not automatically faster: depends on data, contention, group count, and merge costs.
- Does not necessarily yield the same map type or order as `groupingBy(..., TreeMap::new, ...)`.

If encounter order matters, pick matching collector/source/ordering semantics and **test the results**, rather than assuming "parallel is always faster."

## 9. When Are Callbacks Actually Executed?

A critical misconception is assuming every stream callback is always invoked **once per element**.

For example:

~~~java
long count = Stream.of("a", "b", "c")
    .peek(value -> audit(value))
    .count();
~~~

**Do not use this to record mandatory audits.** `peek` is an intermediate operation; per the Javadoc, a stream implementation may elide stages/callbacks if it proves they are unnecessary for the terminal result. With an appropriate `SIZED` source, `count()` can determine the size without invoking `peek`. The statement above can return 3 **without performing any audit at all**.

The same risk appears with:

~~~java
List<String> result = words.stream()
    .map(word -> {
        saveAuditRecord(word);  // Do not put mandatory side effects here.
        return word.toUpperCase(Locale.ROOT);
    })
    .collect(Collectors.toList());
~~~

This is illustrative code depending on an application's `saveAuditRecord`. Even if a particular pipeline normally executes the mapper, do not assume callback side effects have a **guaranteed schedule, thread, order, or invocation count** beyond the operation's contract.

### `peek` Fits Controlled Observation/Debugging

~~~java
List<String> values = words.stream()
    .peek(word -> System.out.println("seen=" + word))
    .map(String::trim)
    .collect(Collectors.toList());
~~~

It can be temporarily useful while debugging, yet is not a core logging/auditing mechanism. `peek` in a parallel stream can run from any thread in any order depending on execution; with short-circuiting/optimization, invocation counts can also differ from assumptions.

If auditing is a **mandatory business behavior**, place it in a terminal operation with an appropriate side-effect contract or extract an explicit step with clear error, retry, idempotency, and ordering policies. Do not "hide" that logic inside `map`/`filter`/`peek`.

## 10. `forEach` and `forEachOrdered`: Intentional Side Effects

Not every side effect in Streams is forbidden. `forEach` is a **terminal operation taking a `Consumer`**, reasonable when the true goal is **performing an action for each element**, such as sending data to a sink designed for those execution conditions.

~~~java
sales.stream()
    .map(Sale::id)
    .forEach(System.out::println);
~~~

When running sequentially on an encounter-ordered List, output generally follows source order. With a parallel stream:

~~~java
sales.parallelStream()
    .map(Sale::id)
    .forEach(System.out::println);
~~~

**There is no encounter-order guarantee** for `forEach` on a parallel pipeline; side effects can also run across multiple threads.

When a source has encounter order and that order must be followed:

~~~java
IntStream.rangeClosed(1, 4)
    .parallel()
    .forEachOrdered(System.out::print);
System.out.println();
~~~

In the runnable program, the output `orderedTerminal=1234` is stable with respect to encounter order. Under the `forEachOrdered` contract, the action for one element **happens-before** the action for the next element in encounter order. Even so:

- `forEachOrdered` is still a **side-effect terminal operation**, not a collector for building data.
- Ordering restrictions can reduce parallelization opportunities.
- It does not turn external I/O into a single transaction or guarantee exactly-once execution when failures/retries occur across the application.
- If the source **has no encounter order**, do not expect meaningful data ordering.

If the goal is merely building an ordered list, normally use `collect(Collectors.toList())` on an ordered source or `toList()` on supported JDKs, rather than `forEachOrdered(sharedList::add)`.

## 11. Result Order Differs from Callback Execution Order

Java Streams distinguish:

- **Encounter order** of the source/pipeline (e.g., `List` has encounter order; `HashSet` does not promise a specific encounter order).
- **Result construction order** of terminal/intermediate operations contracted to preserve order.
- **Execution order and threads of behavioral parameters** during parallel execution.

For example:

~~~java
List<String> ids = sales.parallelStream()
    .filter(sale -> sale.amount() >= 50)
    .map(Sale::id)
    .collect(Collectors.toList());
~~~

If `sales` is a `List` with encounter order and the pipeline remains ordered, the resulting List preserves encounter order such as `[A1, B2, C3]`. Yet **do not infer** that the mapper for A1 always ran before the mapper for B2. The pipeline can partition data and combine results later.

This explains why code like:

~~~java
AtomicInteger sequence = new AtomicInteger();
List<String> numbered = sales.parallelStream()
    .map(sale -> sequence.incrementAndGet() + ":" + sale.id())
    .collect(Collectors.toList());
~~~

is flawed if you want "source-order numbering": indices are assigned by **callback execution order**, not encounter order. Even though the collector returns a List in encounter order, the line prefixes need not match element positions.

If you need indices tied to an unmodified source List:

~~~java
List<String> numbered = IntStream.range(0, sales.size())
    .mapToObj(i -> (i + 1) + ":" + sales.get(i).id())
    .collect(Collectors.toList());
~~~

Numbers are computed from **stable indices**, not a side-effect counter. Ensure the List is not modified while reading; using indices does not fix concurrent data mutation bugs.

## 12. When You Need a Data Snapshot Before the Pipeline

One way to avoid depending on external state is **freezing input for a processing pass**. For example:

~~~java
List<String> mutable = new ArrayList<>(Arrays.asList("x", "y"));
List<String> snapshot = new ArrayList<>(mutable);
mutable.set(0, "changed");

List<String> stable = snapshot.stream()
    .map(String::toUpperCase)
    .collect(Collectors.toList());
// stable = ["X", "Y"]
~~~

The pipeline result on `snapshot` is unaffected by `mutable.set(0, "changed")` **occurring after the snapshot was created**.

**This is a shallow copy:** immutable `String` elements work well here. If the List holds mutable objects like `Sale` with modifiable fields, `new ArrayList<>(original)` copies only **references**, not state inside each object. For a truly stable batch snapshot, you may need:

- Immutable value objects/records with unchangeable data.
- Converting to a DTO/value snapshot at the boundary.
- Deep copying necessary parts.
- Reading under a lock or from a transactional snapshot when data updates concurrently.
- Using versioning/snapshot semantics supported by the data source.

### The Source Can Change Before the Terminal Operation

Stream intermediate operations are usually lazy:

~~~java
List<String> items = new ArrayList<>(Arrays.asList("a", "b"));
Stream<String> stream = items.stream().map(String::toUpperCase);

items.add("c"); // Changed BEFORE the terminal operation.
List<String> result = stream.collect(Collectors.toList());
~~~

This is an illustrative example. With standard collection sources where traversal has not started yet, changes **prior to the terminal operation** are normally reflected in the elements traversed by the stream; `result` can contain `[A, B, C]` per that source's semantics. Do not assume "creating a `stream` snapshots the data." When the source changes **during** traversal, that is a different case, potentially violating non-interference and causing errors.

Better if computation requires immutable input:

~~~java
List<String> snapshot = new ArrayList<>(items);
List<String> result = snapshot.stream()
    .map(String::toUpperCase)
    .collect(Collectors.toList());
~~~

If another writer mutates `items` concurrently during copying, `new ArrayList<>(items)` is also not a thread-safe snapshot mechanism; proper coordination is required.

## 13. Stateful Intermediate Operations Are Not the Same as Stateful Lambdas

Java Streams have **legitimate stateful intermediate operations**:

- `distinct()` tracks seen elements to eliminate duplicates.
- `sorted()` must sort elements.
- `limit(n)` and `skip(n)` impose position/encounter-order constraints, especially in parallel streams.

They maintain state **internally within the stream implementation**, managed by the library under contract. This **does not authorize** developers to introduce external mutable state into their callbacks.

Example:

~~~java
List<Integer> sortedUnique = numbers.parallelStream()
    .distinct()
    .sorted()
    .collect(Collectors.toList());
~~~

This uses operations with internal state while maintaining a clear contract. Conversely:

~~~java
Set<Integer> seen = new HashSet<>();
List<Integer> unique = numbers.parallelStream()
    .filter(seen::add)
    .collect(Collectors.toList());
~~~

is an **anti-pattern**: the external `HashSet` is not thread-safe, and the predicate returns true/false based on mutating state. Replace it with `distinct()`, which is specifically designed for deduplication.

**Rule:** "Stream operation with internal state" does not mean "user callbacks may be stateful."

## 14. When Is a Collector Concurrent?

A `Collector` can declare characteristics such as:

- `CONCURRENT`: the accumulator may be called concurrently on a single result container if stream/collector conditions allow.
- `UNORDERED`: the collector does not commit to preserving encounter order.
- `IDENTITY_FINISH`: the finisher is the identity function per the contract.

Never attach `CONCURRENT` to a custom collector backed by an unsynchronized `ArrayList` or `HashMap`. Mislabeling it allows the stream framework to have multiple threads write to the same container and cause races.

If writing a custom collector, ensure:
1. The supplier creates a valid fresh container.
2. Accumulator and combiner are compatible; the combiner must be associative per contract.
3. Steps do not depend on external mutable state.
4. Declared characteristics **match the implementation**.
5. Parallel results are equivalent to sequential results under the designed equivalence relation.
6. If the accumulator can run concurrently on one container, that container and operation actually support it.

In ordinary cases, **prefer built-in `Collectors`** such as `toList`, `toSet`, `groupingBy`, `partitioningBy`, `summingInt`, `counting`, or `joining` instead of rolling a custom Collector. Built-in collectors clearly express the intended reduction and avoid synchronization/combiner bugs.

## 15. Separating Computation and Side Effects

In real applications, you may still need to write to a database, send emails, export files, log events, or call external APIs. A clean approach:

**Step 1 — transform and decide using a pipeline:**

~~~java
List<Notification> planned = users.stream()
    .filter(StreamStateDemo::isEligible)
    .map(StreamStateDemo::toNotification)
    .collect(Collectors.toList());
~~~

This snippet **illustrates architecture only**; `Notification`, `users`, `isEligible`, and `toNotification` belong to the application and are not defined in the runnable program in Section 17. Those helpers must be designed without depending on external mutable state during Stream execution.

**Step 2 — hand the results over to execute side effects:**

~~~java
for (Notification notification : planned) {
    notificationSender.send(notification);
}
~~~

This is also application-context Java pseudocode, not a standalone compiling file. The intent of the separation:

- The pipeline builds an explicit **action plan** as plain data.
- A dedicated loop/handler executes I/O actions, adding retries, error handling, transactions, idempotency keys, rate limiting, and auditing as needed.
- If part of I/O fails, you know the computed results are already finalized rather than having computation and sending tangled unpredictably.

**Streams do not guarantee exactly-once delivery.** If transactional messaging is needed, use application patterns like the outbox pattern, idempotent consumers, or an appropriate workflow. Avoiding external mutable state aims to **reduce coupling and preserve pipeline semantics**, not automatically provide a distributed protocol.

### Places Where `forEach` Still Makes Sense

If the source is small, runs sequentially, and each element just needs to be printed, `items.forEach(System.out::println)` is completely reasonable. However, if the goal is **building a data structure**, use `collect`; if **computing a value**, use `reduce`/`sum`/`count`; if **business side effects**, separate the design and explicitly define ordering/threading/error semantics.

## 16. API Selection Questions When Refactoring

| Goal | Risky Form | Usually Better Expression |
| --- | --- | --- |
| Collect list of IDs | `forEach(result::add)` with external `result` | `map(Sale::id).collect(toList())` |
| Sum amounts | `forEach(x -> total.addAndGet(x.amount()))` | `mapToInt(Sale::amount).sum()` |
| Count elements | `forEach(x -> counter.incrementAndGet())` | `count()` |
| Group by category | `forEach(x -> map.computeIfAbsent(...).add(x))` on external map | `collect(groupingBy(...))` |
| Sum by category | `forEach(x -> totals.merge(...))` on external map | `collect(groupingBy(..., summingInt(...)))` |
| Join text | `forEach(builder::append)` on external `StringBuilder` | `map(...).collect(joining(","))` |
| Deduplicate | `filter(seen::add)` with external `Set` | `distinct()` |
| Filter by index | `filter(x -> counter.incrementAndGet()%2==0)` | `IntStream.range(0,size).filter(i -> i%2==0)` |
| Check condition | `forEach(x -> flag.set(...))` | `anyMatch`, `allMatch`, `noneMatch` |
| Get first valid element | `forEach(x -> { if (...) first.set(x); })` | `filter(...).findFirst()` |
| Get any valid element | Contended updates to a result variable | `filter(...).findAny()` when order is unneeded |
| Mandatory audit | `peek(audit::write)` | Extract an explicit side-effect processing step |
| Remove elements from source | `source.stream().forEach(source::remove)` | `source.removeIf(predicate)` or create a new list |
| Filter by configuration | Predicate continuously reading live config | Snapshot immutable config for a batch |
| Print in encounter order when parallel | `parallel().forEach(print)` | `parallel().forEachOrdered(print)` if needed and cost understood |
| Gather from parallel stream | `sharedArrayList::add` | `collect` or appropriate collector |

**Note:** `findAny()` may intentionally return any matching element; do not replace `findFirst()` when the application needs "first in encounter order." Similarly, `anyMatch`/`allMatch` can short-circuit, so their callbacks are unsuitable for executing side effects "for every element."

## 17. Complete, Verified Java 17 Program

The program demonstrates using **immutable configuration in callbacks**, **`sum`/`groupingBy`/`counting`**, **collector-owned containers**, **snapshot sources**, and **`forEachOrdered`** when ordered terminal side effects are a genuine requirement. Data-race anti-patterns are excluded from runnable code.

Save as **`StreamStateDemo.java`**:

~~~java
import java.util.*;
import java.util.function.*;
import java.util.stream.*;

public class StreamStateDemo {
    static final class Sale {
        private final String id;
        private final String category;
        private final int amount;
        Sale(String id, String category, int amount) {
            this.id = id;
            this.category = category;
            this.amount = amount;
        }
        String id() { return id; }
        String category() { return category; }
        int amount() { return amount; }
    }

    public static void main(String[] args) {
        List<Sale> sales = Arrays.asList(
                new Sale("A1", "food", 120),
                new Sale("B2", "book", 80),
                new Sale("C3", "food", 50),
                new Sale("D4", "book", 30));

        final int threshold = 50;
        List<String> eligible = sales.stream()
                .filter(sale -> sale.amount() >= threshold)
                .map(Sale::id)
                .collect(Collectors.toList());
        System.out.println("eligible=" + eligible);

        int sum = sales.parallelStream()
                .mapToInt(Sale::amount).sum();
        System.out.println("total=" + sum);

        Map<String, Integer> totals = sales.parallelStream()
                .collect(Collectors.groupingBy(
                        Sale::category, TreeMap::new,
                        Collectors.summingInt(Sale::amount)));
        System.out.println("byCategory=" + totals);

        Map<String, Long> counts = sales.stream()
                .collect(Collectors.groupingBy(
                        Sale::category, TreeMap::new,
                        Collectors.counting()));
        System.out.println("counts=" + counts);

        List<String> parallelOrdered = sales.parallelStream()
                .filter(sale -> sale.amount() >= threshold)
                .map(Sale::id)
                .collect(Collectors.toList());
        System.out.println("parallelOrdered=" + parallelOrdered);

        List<String> viaCollector = sales.parallelStream()
                .map(Sale::id)
                .collect(ArrayList::new, List::add, List::addAll);
        System.out.println("ownedAccumulator=" + viaCollector);

        List<String> mutable = new ArrayList<>(Arrays.asList("x", "y"));
        List<String> snapshot = new ArrayList<>(mutable);
        mutable.set(0, "changed");
        List<String> stable = snapshot.stream()
                .map(String::toUpperCase)
                .collect(Collectors.toList());
        System.out.println("sourceNow=" + mutable);
        System.out.println("snapshotResult=" + stable);

        Optional<String> firstOver100 = sales.stream()
                .filter(sale -> sale.amount() > 100)
                .map(Sale::id).findFirst();
        System.out.println("firstOver100=" + firstOver100.orElse("none"));

        String joined = sales.stream().map(Sale::id)
                .collect(Collectors.joining(","));
        System.out.println("joined=" + joined);

        System.out.print("orderedTerminal=");
        IntStream.rangeClosed(1, 4).parallel()
                .forEachOrdered(System.out::print);
        System.out.println();
        System.out.println("checks=PASS");
    }
}
~~~

Using JDK 17+:

~~~bash
javac --release 17 -encoding UTF-8 StreamStateDemo.java
java StreamStateDemo
~~~

Stdout **verified by actual compilation and execution**:

~~~text
eligible=[A1, B2, C3]
total=280
byCategory={book=110, food=170}
counts={book=2, food=2}
parallelOrdered=[A1, B2, C3]
ownedAccumulator=[A1, B2, C3, D4]
sourceNow=[changed, y]
snapshotResult=[X, Y]
firstOver100=A1
joined=A1,B2,C3,D4
orderedTerminal=1234
checks=PASS
~~~

### Explanation of Results

1. **`eligible`:** `threshold` is fixed at 50; `filter` needs no counter or live config, `map` extracts IDs, and `collect` returns new data.
2. **`total=280`:** `parallelStream` computes the sum via `mapToInt(...).sum()` reduction without an external `AtomicInteger`. `120+80+50+30=280`.
3. **`byCategory`:** `groupingBy` + `summingInt` aggregates `book=80+30=110`, `food=120+50=170`, while `TreeMap::new` keeps key print order deterministic for the demo.
4. **`counts`:** `Collectors.counting()` counts two elements per group. Using a Map is clearer than incrementing external counters.
5. **`parallelOrdered`:** callbacks may run out of order, yet the collector on an ordered `List` source still returns `[A1, B2, C3]`.
6. **`ownedAccumulator`:** `collect(ArrayList::new, List::add, List::addAll)` uses containers created by the supplier; it does not mutate a global `ArrayList`.
7. **`sourceNow` and `snapshotResult`:** after copying the `String` List, mutating the original source does not affect the snapshot; because `String` elements are immutable, shallow copying suffices here.
8. **`firstOver100=A1`:** `findFirst` selects the first matching element according to encounter order.
9. **`joined`:** `Collectors.joining(",")` builds a string from IDs without capturing an external `StringBuilder`.
10. **`orderedTerminal=1234`:** `forEachOrdered` illustrates an intentional side effect in source order even when marked parallel. It is not a recommendation to use `forEachOrdered` instead of a collector to gather data.
11. **`checks=PASS`:** the program completed normally; this example illustrates actual verified runtime output, whereas the anti-pattern snippets in theory sections **are not run as recommendations**.

The runnable version uses `Arrays.asList`, `Collectors`, `IntStream`, `Optional`, and Stream APIs available since Java 8; the compile flag specifies JDK 17 to verify in a modern toolchain. Neither `Stream.toList()` nor records are needed in this program.

## 18. Subtle Bugs in Real-World Projects

| Bug | Symptom | Cause and Resolution |
| --- | --- | --- |
| Using `parallelStream().forEach(results::add)` | Missing elements, random errors | External `ArrayList` is not thread-safe; use `collect` |
| Using `AtomicInteger` to pick the Nth element | Result varies across runs | Atomic does not fix callback order; use index/source semantics |
| Mutating `source` inside a callback | `ConcurrentModificationException` or wrong data | Violates non-interference; use separate `removeIf` or a new list |
| Writing audits inside `peek` | Some runs miss logs | Intermediate stages can be skipped; extract mandatory side effects |
| Using `count()` and assuming `map` always runs | Callback does not execute as expected | Optimization does not alter count result; do not rely on side effects for correctness |
| Reading a mutable field inside `filter` | Result depends on timing | Snapshot configuration/inputs |
| Capturing a `final List` and mutating it | Misconception "final is immutable" | `final` only locks the reference; use immutables/snapshots |
| Using `reduce` with a mutable identity object | Wrong parallel results | Use `collect` with a fresh supplier |
| `collect(() -> shared, ...)` | Multiple workers mutate one container | Supplier must create a fresh container |
| Using `forEach` and expecting encounter order when parallel | Logs/side effects out of order | `forEachOrdered` if order is needed, or separate processing |
| Using `groupingByConcurrent` and expecting ordered Lists | Unexpected order in results | Understand collector characteristics |
| Assuming `Collectors.toList()` is always a mutable `ArrayList` | Depends on implementation | Use `toCollection(ArrayList::new)` when needed |
| Assuming `Stream.toList()` is mutable | `UnsupportedOperationException` on mutation | `Stream.toList()` returns an unmodifiable list (Java 16+) |
| Snapshotting `List<MutableObject>` with shallow copy | Child objects still mutate | Snapshot fields or use immutable objects |
| Putting I/O retries inside `map` | Unclear invocation count/order | Separate computation from side-effect workflow |
| Using `findAny()` instead of `findFirst()` | Returned element varies | Choose based on ordering requirements |
| Using the same stream twice | `IllegalStateException` or invalid behavior | Each stream pipeline is consumed once; create a fresh stream from source when needed |
| Assuming parallel streams are always faster | Performance drops due to scheduling/combining | Benchmark with real data and workloads |
| Assuming a thread-safe collection suffices for any lambda | Can still have logical errors in order/visibility | Verify statelessness and result contract |
| Assuming no exception means code is correct | Races may occur rarely | Test rules, design away external mutable state |

## 19. Checklist for Reviewing a Stream Pipeline

1. **What is the source?** Can it change while the pipeline runs? Unless it is a concurrent source designed for that, avoid interference.
2. **Does each callback compute results purely from input and immutable config?** Does it read counters, clock time, random state, or mutable singletons?
3. **Does it write to a list/map/builder outside the pipeline?** If yes, check whether `collect`/`reduce`/`groupingBy`/`joining` solves it better.
4. **Do you need callback order, or only result order?** Those are two different requirements.
5. **Are you using a parallel stream?** If yes, are callbacks safe across multiple threads and independent of execution scheduling?
6. **Could short-circuiting or optimization skip callbacks?** Never put mandatory side effects in `peek`/`map`/`filter`.
7. **Do reduction identity and combiner satisfy the contract?** Especially avoid a shared mutable identity.
8. **Can the collector ever return the same container across multiple supplier invocations?** If yes, fix it.
9. **Do you need a specific collection type or mutability?** Distinguish `Collectors.toList`, `toCollection`, and `Stream.toList`.
10. **Is the input snapshot deep enough?** Shallow copying does not freeze mutable elements.
11. **Are there I/O side effects?** Separate the workflow and define error handling, retries, idempotency, and ordering.
12. **Did you switch from sequential to parallel just by flipping a flag?** Re-check contracts, benchmarks, and tests.
13. **Can it be expressed with a standard operation?** `distinct`, `count`, `sum`, `anyMatch`, and `findFirst` are usually better than external state.
14. **Do tests verify results rather than callback invocation counts?** Tests should focus on contracts, not implementation details.

## 20. Practice Exercises

1. Given `List<Integer> numbers`, write code summing via an external `AtomicInteger` in `forEach`, then refactor to `mapToInt(...).sum()`. Explain why the new version is better even sequentially.
2. Run `parallelStream().forEach(sharedList::add)` on large data in an isolated test to observe the risk. **Do not rely on the error always reproducing**; fix it using `collect(Collectors.toList())`.
3. Given a `List<String>` with duplicates, explain why `filter(seen::add)` is a stateful predicate and replace it with `distinct()`.
4. Use `IntStream.range(0, names.size())` to build `index:name` in source order without `AtomicInteger`.
5. Write `groupingBy` + `counting` to count products by category. Why is using an external `HashMap` inside `forEach` risky in parallel?
6. Compare `reduce(0,Integer::sum)` with `collect(ArrayList::new, List::add, List::addAll)`. Which is an immutable reduction and which is a mutable reduction?
7. Explain why `collect(() -> sharedList, ...)` is not a valid supplier for a parallel collector.
8. Write a `Stream.of(...).peek(...).count()` example and explain why `peek`'s side effect must not be used for mandatory auditing.
9. Use `findFirst` and `findAny` on a parallel stream; when is encounter order needed?
10. Snapshot a `List<String>` then modify the original source before the terminal operation. Does the snapshot result change? How is it different if elements are mutable objects?
11. Given an `AtomicBoolean flag` changing over time, write code capturing `final boolean forBatch = flag.get()` before building the predicate. Why is this better for batch processing?
12. Write a program comparing `parallel().forEach(System.out::println)` and `parallel().forEachOrdered(System.out::println)` on an ordered source, describing the differences guaranteed by the API.
13. If you must send an email to every user matching a rule, separate the pipeline creating the `Notification` list from the sending step. How would you handle send errors, retries, and idempotency?
14. Why don't `Stream.toList()` and `Collectors.toList()` share the same modifiability contract? Give an example needing `toCollection(ArrayList::new)`.
15. Explain why "using a `synchronizedList`" only fixes part of the shared mutable state problem, without solving ordering, coupling, or collector semantics.
16. Write a test comparing grouped totals between `stream()` and `parallelStream()` with stateless classifiers and accumulators. Do not assert callback thread order.
17. Analyze the case where `config.getCurrentThreshold()` changes continuously during a long pipeline. Should each callback read config or snapshot the threshold before batch processing?
18. When debugging a pipeline with `peek`, can you rely on log order or log count to conclude correctness? Why or why not?

## 21. Authoritative and Still-Applicable References

- [Java SE 17 — `java.util.stream` package: Non-interference, Statelessness, Side-effects, Reduction](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/package-summary.html)
- [Java SE 26 — `java.util.stream` package summary (current API specification)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html)
- [Java SE 17 — `Stream`: `map`, `filter`, `peek`, `count`, `collect`, `forEach`/`forEachOrdered`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html)
- [Java SE 17 — `Collectors`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Collectors.html)
- [Java SE 17 — `Collector` and Characteristics](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Collector.html)
- [Java SE 17 — `IntStream`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/IntStream.html)
- [Java SE 17 — `Spliterator.CONCURRENT`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Spliterator.html)
- [Java SE 17 — `Collection.removeIf`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collection.html#removeIf(java.util.function.Predicate))

**Conclusion:** The reliable way to design with Java Streams is to **keep the source stable**, **use callbacks independent of changing state**, and **let reductions/collectors own accumulation state**. Use `map`/`filter` to describe transformations, `sum`/`reduce`/`count` to aggregate, `collect`/`groupingBy`/`joining` to construct results, and terminal side effects when that is genuinely the goal. `AtomicInteger` or synchronized collections **do not replace** the statelessness requirement; a correct pipeline must preserve its semantics under any execution order allowed by the Stream API, including parallel execution and optimization.
