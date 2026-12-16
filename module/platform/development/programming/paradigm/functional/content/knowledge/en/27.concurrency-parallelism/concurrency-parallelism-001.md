# Why Do Pure Functions and Immutable Data Reduce Shared State?

## Learning Objectives

When an application handles multiple requests, threads, or tasks concurrently, the hardest problem is usually not **creating more threads**, but **controlling data that can change and be observed by multiple tasks simultaneously**. If two threads simultaneously modify a counter, an order list, or a configuration object, the result may depend on the interleaving order of operations. Unsynchronized reads and writes can cause *data races*, lost updates, stale reads, or broken business invariants.

Two central ideas of **Functional Programming** help narrow that problem:

- **Pure functions** compute outputs solely from specified inputs, without mutating shared state or performing I/O inside the computation body.
- **Immutable data** never changes its observable state after valid construction, so multiple tasks can **read the same value** without competing to mutate it.

Combining both elements, we typically shift from a model where **multiple threads read and write a single object** to a model where **each task receives stable input data, computes its own result, and then has a well-defined result-combination step**. This is the foundation for reasoning about concurrency, parallelism, reducing locks, and writing reliable tests.

After this lesson, learners will be able to:

- Distinguish **concurrency**, **parallelism**, and **asynchrony**.
- Explain shared mutable state, race condition, data race, lost update, visibility, and atomicity.
- Show why a pure function can be called concurrently on immutable data without needing locks to protect that computation itself.
- Design **immutable snapshots**, control aliasing, and avoid confusing `final`, `record`, or unmodifiable views with deep immutability.
- Understand the limits of the **Java Memory Model**, safe publication, `volatile`, `AtomicInteger`, and transaction boundaries.
- Write sequential and parallel Stream pipelines that do not mutate external state and combine results with associative operations.
- Know when synchronization, transactions, idempotency, or data ownership protocols are still necessary.
- Weigh copying, memory, and latency costs as well as limitations when migrating an existing OOP design to a functional style.

> The primary examples are written in **Java 17 and above**. This lesson focuses on the language model and software design, and does not claim that "immutability = automatically safe for every system" or that "parallel stream is always faster." The purity of the **computation core** differs from the correctness of the **entire system involving I/O, external state, and transactions**.

## 1. Concurrency, Parallelism, and Asynchrony: Three Related but Distinct Concepts

In practice, these terms are often used interchangeably, leading to misunderstandings about what pure functions actually achieve.

**Concurrency** is the ability to handle multiple tasks over overlapping time periods, possibly by interleaving them on a single CPU. **Parallelism** is actually executing multiple tasks at the exact same time across multiple cores or processing units. **Asynchrony** describes a way of issuing commands without blocking the calling thread to wait for the result; it does not by itself guarantee that the tasks run in parallel.

| Concept | Key Question | Example |
| --- | --- | --- |
| Concurrency | How do multiple tasks make progress together? | A server handling multiple requests |
| Parallelism | Do tasks execute simultaneously on hardware? | Splitting a dataset across multiple CPU cores |
| Asynchrony | Does the caller need to wait at the same execution point? | `CompletableFuture` representing a future result |
| Shared state | Can tasks see and mutate the same data? | Two threads concurrently updating `Account.balance` |

The first three concepts describe **how execution is organized**; the last row describes **how data is organized**. Pure functions and immutable data primarily solve the **shared state problem**, making many forms of execution easier to reason about.

### 1.1. Two Independent Tasks

```text
Task A: calculate price for order A
Task B: calculate price for order B
```

If each task only reads immutable `Order` and `PricingPolicy` values and then produces its own `Quote`, they do not need to update the same memory region to compute prices. The system can run sequentially, concurrently, or in parallel while preserving the same **business transformation function**.

### 1.2. Two Contending Tasks

```text
Task A: subtract 100 from balance X
Task B: subtract 200 from balance X
```

If both modify the same mutable balance, execution order and synchronization mechanisms **directly affect the outcome**. Turning the discount calculation into a pure function does not make the database debit operation atomic. This is an important boundary between **computation** and **effect execution**.

## 2. How Does Shared Mutable State Cause Problems?

*Shared mutable state* is state that can change and is accessed by multiple threads or tasks through the same reference, global variable, cache, object, or external resource.

A minimal example:

```java
final class Counter {
    private int value;

    void increment() {
        value++;
    }

    int value() {
        return value;
    }
}
```

If two threads concurrently call `increment()`, beginners easily assume each call is guaranteed to increment by exactly one unit. However, the expression `value++` logically consists of multiple steps:

```text
1. Read current value.
2. Add 1 to the read value.
3. Write the new value back to value.
```

This is **not an atomic increment**.

### 2.1. Lost Update: Two Increments Recorded as One

Suppose initially `value = 0`:

| Step | Thread A | Thread B | Stored Value |
| --- | --- | --- | --- |
| 1 | Read 0 | | 0 |
| 2 | | Read 0 | 0 |
| 3 | Compute 0 + 1 | | 0 |
| 4 | | Compute 0 + 1 | 0 |
| 5 | Write 1 | | 1 |
| 6 | | Write 1 | 1 |

Both calls complete, yet the counter is only **1**, not 2. This is a form of **race condition** and **lost update**.

### 2.2. Race Condition vs. Data Race

These two terms are related but not completely synonymous:

- **Race condition:** correctness depends on the relative timing or ordering of operations; it can occur even when individual read/write operations are atomic.
- **Data race:** conflicting accesses to the same memory location occur without the required synchronization relationship; for instance, one thread writes `int value` while another reads or writes it without an appropriate *happens-before* relationship.

Unsynchronized `value++` is a clear example of both issues. However, a system can have no data race and **still have a logical race condition**, such as two transactions reading the same inventory count and both deciding to sell the last item.

### 2.3. Adding More Threads Does Not Fix the Problem

```java
Counter counter = new Counter();

IntStream.range(0, 100_000)
    .parallel()
    .forEach(ignored -> counter.increment());

// counter.value() is not guaranteed to be 100_000.
```

The snippet above intentionally illustrates a flawed design. Depending on scheduling, hardware, and the JVM, the result may vary. Do not treat a few runs returning 100,000 as proof of thread-safety.

The problem should be reframed: **do multiple workers really need to mutate the same counter, or do we just need to aggregate the input count?**

## 3. Pure Functions Eliminate the Need to Mutate External State During Computation

A pure function is modeled as:

```text
f : Input → Output
```

Given the same valid input, it produces the corresponding output and **does not alter externally observable state**. In an instance method, the immutable receiver state is also part of the input:

```text
method : (ImmutableReceiver, Arguments) → Result
```

Example calculating the total price of a line item:

```java
record LineItem(long unitPriceCents, int quantity) {
    long totalCents() {
        return Math.multiplyExact(unitPriceCents, quantity);
    }
}
```

If constructed with valid data, `totalCents()` does not read global variables, perform I/O, or mutate the receiver. Two threads concurrently calling:

```java
LineItem item = new LineItem(15_000L, 3);

long a = item.totalCents();
long b = item.totalCents();
```

do not contend to mutate the state of `item`. To ensure complete correctness, the application still needs to handle negative prices, invalid quantities, and overflow according to the domain contract; **purity does not automatically guarantee business correctness**.

### 3.1. Why Does Purity Help Reasoning About Parallelism?

Suppose:

```text
f(A) = resultA
f(B) = resultB
```

If `f` is pure and `A`, `B` are stable, computing `f(A)` before `f(B)` or simultaneously generally does not change the **values of the two results**:

```text
Sequential:     f(A) → f(B)
Parallel:       f(A) ─┐
                      ├→ two independent results
                f(B) ─┘
```

There is no "external counter" updated by both calls, eliminating one source of contention. This does not guarantee that every parallelization is efficient or bug-free; it simply reduces the state that needs coordination.

### 3.2. A Pure Function Does Not Mean a Single-Line Expression

```java
static long total(List<LineItem> items) {
    long sum = 0L;

    for (LineItem item : items) {
        sum = Math.addExact(sum, item.totalCents());
    }

    return sum;
}
```

The local variable `sum` changes, but it is **not shared** outside the invocation. Loops and local assignments can be implementation details of a pure computation, provided the inputs are stable and there are no external effects.

Do not equate "having no mutable local variables" with "having no shared mutable state."

## 4. Immutable Data Lets Multiple Tasks Read Without Write Contention

An immutable object that is properly constructed and published can be used by multiple threads **for reading** without locks protecting against mutations to that object, because no operation mutates the published state.

Example:

```java
record PricingPolicy(int discountPercent) {
    PricingPolicy {
        if (discountPercent < 0 || discountPercent > 100) {
            throw new IllegalArgumentException("Discount out of range");
        }
    }

    long discountCents(long subtotalCents) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        return Math.multiplyExact(
            subtotalCents, discountPercent
        ) / 100L;
    }
}
```

`PricingPolicy` only holds a final `int` and a calculation method. Multiple requests can read a validly constructed policy concurrently instead of each request locking the policy to retrieve configuration.

### 4.1. Changing Policy via a New Value

Instead of:

```java
// Mutable representation:
// policy.setDiscountPercent(20);
```

we can create a new value:

```java
PricingPolicy oldPolicy = new PricingPolicy(10);
PricingPolicy nextPolicy = new PricingPolicy(20);

oldPolicy.discountPercent();  // 10
nextPolicy.discountPercent(); // 20
```

An ongoing calculation using `oldPolicy` continues using a stable policy. A new calculation can explicitly receive `nextPolicy`. **Choosing which policy version** applies to a request belongs to the orchestration layer.

### 4.2. Final Fields Alone Do Not Make a Class Deeply Immutable

```java
record Order(String id, List<LineItem> items) {}
```

The record's `items` field is final, but the list passed in may itself be mutable:

```java
List<LineItem> source = new ArrayList<>();
source.add(new LineItem(10_000L, 1));

Order order = new Order("O-1", source);
source.add(new LineItem(20_000L, 1));

// order.items() now observes the added element.
```

Two threads reading `order.items()` while another thread mutates `source` can encounter concurrency safety issues. **Records do not automatically perform defensive copies**.

## 5. Defensive Copies, Aliasing, and the Limits of Deep Immutability

To represent a stable snapshot, a compact constructor can be used:

```java
record Order(String id, List<LineItem> items) {
    Order {
        Objects.requireNonNull(id, "id");
        if (id.isBlank()) {
            throw new IllegalArgumentException("Empty id");
        }
        items = List.copyOf(items);
    }
}
```

`List.copyOf` creates or reuses a list that cannot be modified through the list API and **forbids null elements**. When the `LineItem` elements are also immutable, an `Order` like this has a stable structure for sharing in computations.

### 5.1. Distinguishing Shallow Copy from Deep Immutability

```java
record Entry(StringBuilder text) {}

List<Entry> entries = new ArrayList<>();
entries.add(new Entry(new StringBuilder("A")));

List<Entry> snapshot = List.copyOf(entries);

entries.get(0).text().append("B");

// snapshot still points to the Entry containing the mutated StringBuilder.
```

Copying into a new list **does not automatically deep-copy** every inner object. A reliable snapshot requires:

- Child elements that are genuinely immutable, or
- Defined deep-copying or encapsulation rules, or
- An ownership mechanism preventing external mutation of objects.

### 5.2. An Unmodifiable View Is Not a Snapshot

```java
List<String> source = new ArrayList<>();
source.add("A");

List<String> view = Collections.unmodifiableList(source);

source.add("B");

System.out.println(view); // [A, B]
```

`view` blocks `add` operations through the view reference itself, but reflects mutations to `source`. For concurrency, this is no guarantee that the list remains stable over time.

### 5.3. Avoid Leaking Mutable References

A flawed design:

```java
final class Report {
    private final List<String> rows;

    Report(List<String> rows) {
        this.rows = rows;  // Retains caller's alias.
    }

    List<String> rows() {
        return rows;       // Exposes alias.
    }
}
```

If an immutable model is needed, copy in the constructor and return a read-only API matching the contract. For deeply nested complex structures, copying only the outer collection is insufficient; you must also control the objects referenced by its elements.

## 6. Java Memory Model: Immutability and Safe Publication Are Different Issues

Do not reduce this to "the object is not mutated, so it can be passed to any thread arbitrarily." In Java, the **Java Memory Model (JMM)** governs when a thread is guaranteed to observe writes from another thread.

Key concepts:

- **Visibility:** does a reading thread see the value written by another thread?
- **Ordering:** how are operations permitted to be reordered at the compiler/CPU level?
- **Happens-before:** the synchronization relationship the JMM uses to guarantee required visibility.
- **Safe publication:** making an initialized object visible to other threads through a valid mechanism.

### 6.1. What Do Final Fields Help With?

A `record` or a class with `final` fields supports building immutable objects. The JMM provides special guarantees for **final fields** after the constructor completes properly, provided `this` does not escape from the constructor.

However, that does **not** mean every object reachable from a final field is automatically immutable or that every way of sharing references is ideal. Nested state and object publication still need to be checked.

### 6.2. Publishing a Snapshot via a Volatile Reference

```java
final class PolicyStore {
    private volatile PricingPolicy current =
        new PricingPolicy(10);

    PricingPolicy snapshot() {
        return current;
    }

    void replace(PricingPolicy next) {
        current = Objects.requireNonNull(next);
    }
}
```

Here:

1. Each `PricingPolicy` is an immutable value.
2. The `current` field is a **volatile reference**, ensuring threads observe reference updates according to Java memory rules.
3. Each request grabs **one reference** and uses it consistently throughout its calculation.
4. Replacing the policy does not mutate the old object; it only swaps the reference to point to the new policy.

Example:

```java
PricingPolicy selected = policyStore.snapshot();
long fee = selected.discountCents(100_000L);
```

If the policy is replaced concurrently, `selected` still points to the chosen value. **There is no guarantee all requests pick the exact same version**, and if a policy consists of multiple related settings, they should be grouped into a single cohesive snapshot.

### 6.3. volatile Does Not Make Compound Operations Atomic

```java
volatile int count;

// count++ is still read-compute-write, not atomic.
```

`volatile` provides visibility and related ordering guarantees, but **does not turn `count++` into an atomic increment**. For a genuinely shared counter, use `AtomicInteger.incrementAndGet()` or proper locking per contract. See section 14 for when synchronized mutation is still required.

### 6.4. Do Not Let `this` Escape Before Constructor Completion

Do not register callbacks, start threads, or publish an object containing `this` from a constructor before fields are initialized and invariants are fully established. An instance that escapes early may be observed by another thread in an incomplete state. **Immutable design must go hand in hand with proper construction and publication**.

## 7. Reducing Shared State by Separating Input Data and Individual Results

Suppose a system needs to compute quotes for 10,000 orders. A common flawed design:

```java
List<Quote> output = new ArrayList<>();

orders.parallelStream().forEach(order -> {
    Quote quote = pricing.quote(order);
    output.add(quote); // Wrong: shared ArrayList, not thread-safe.
});
```

Here `output` is **mutable shared state**. Concurrent calls to `add` can lose elements, produce inconsistent results, or corrupt internal structure.

A better design:

```java
List<Quote> output = orders.parallelStream()
    .map(order -> pricing.quote(order))
    .toList();
```

If `orders` and `pricing` hold immutable data and `quote` is a pure function:

- Each worker only **reads** the input.
- Each worker creates its own `Quote`.
- The **terminal operation** is responsible for collecting results according to contract, rather than callbacks writing to a shared `ArrayList`.

`Stream.toList()` has been available since Java 16 and returns a list that is unmodifiable through the standard API. For an ordered stream like `List.parallelStream()`, the result of `toList()` follows **encounter order**, even though callbacks do not necessarily run in that order.

### 7.1. Fan-Out / Fan-In Model

```mermaid
flowchart TD
    A["Immutable Order list"] --> B["Split data chunks"]
    B --> C["Worker 1: quote(order)"]
    B --> D["Worker 2: quote(order)"]
    B --> E["Worker 3: quote(order)"]
    C --> F["Individual Quote"]
    D --> G["Individual Quote"]
    E --> H["Individual Quote"]
    F --> I["Combine via terminal operation"]
    G --> I
    H --> I
    I --> J["Resulting List<Quote>"]
```

This model does not eliminate all synchronization mechanisms under the JDK; it **eliminates the need for callback authors to manually manage a shared output memory region**.

### 7.2. Purity Inside a Worker vs. Purity in the Scheduler

The parallel executor still manages queues, threads, scheduling, and memory. Those mechanisms have internal state. The benefit of a functional core is that **each worker's business logic does not need to know about or mutate that coordination state**.

## 8. Combining Results Must Follow Proper Laws

Avoiding shared state while computing each part is half the problem. The other half is **combining results** properly regardless of how the data is partitioned.

An ideal combination operation for parallel reduction has:

- **Identity:** a neutral value that does not alter the result.
- **Associativity:** how parts are grouped does not change the result under the chosen semantics.

### 8.1. Total Units Sold

```java
long totalUnits = orders.parallelStream()
    .flatMap(order -> order.items().stream())
    .mapToLong(LineItem::quantity)
    .sum();
```

Conceptually, the aggregation uses:

```text
Identity: 0
Combine:  a + b

0 + a = a
(a + b) + c = a + (b + c)
```

In Java, `long` has a finite range; addition can overflow, and `LongStream.sum()` does not automatically report overflow. You must ensure the aggregation domain is valid or choose appropriate numeric types and overflow handling policies.

### 8.2. Subtraction Is Unsuitable for Arbitrary Split-and-Combine

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

A reduction using subtraction with arbitrary grouping is not associative. The result can depend on the execution tree structure, so **it cannot be treated as a safe parallel combiner**.

### 8.3. Associativity Does Not Imply Commutativity

List concatenation:

```text
([A] ++ [B]) ++ [C] = [A, B, C]
[A] ++ ([B] ++ [C]) = [A, B, C]
```

is associative, yet:

```text
[A] ++ [B] ≠ [B] ++ [A]
```

If the result requires encounter order, you must choose a combiner and terminal operation that preserve that order. You cannot arbitrarily swap two parts just because concatenation is associative.

### 8.4. Floating-Point Numbers Complicate Things Further

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c; // 1.0.
double right = a + (b + c); // Usually 0.0.
```

`double` addition is **not strictly associative under finite representation**. Parallel reduction can change the grouping, introducing rounding differences. For monetary or statistical data requiring strict precision, choose appropriate numeric types, summation algorithms, and tolerance policies. **Pure callbacks do not automatically make floating-point arithmetic exact**.

## 9. Why Do Collectors Work With Parallel Streams Without a Shared List?

Java's `collect` uses a **Collector** to manage accumulation. A Collector has four key components:

```text
supplier    : ()       → Accumulator
accumulator : (Accumulator, Item) → void
combiner    : (Accumulator, Accumulator) → Accumulator
finisher    : Accumulator → Result
```

A collector **without the `CONCURRENT` characteristic** can be used by a Stream in a parallel pipeline by creating **separate** intermediate containers, processing chunks of data, and merging them through the `combiner`.

### 9.1. A List-Building Collector

```java
List<String> names = people.parallelStream()
    .map(Person::name)
    .collect(Collectors.toList());
```

`Collectors.toList()` describes an appropriate collection strategy without requiring each mapper to write to a user-created shared list. However, the `Collectors.toList()` contract **does not guarantee a specific list type, mutability, or thread-safety** of the resulting list; if an unmodifiable result is needed, choose a solution with that contract.

### 9.2. Custom Collectors Must Properly Merge Parts

```java
Collector<String, ArrayList<String>, ArrayList<String>> c =
    Collector.of(
        ArrayList::new,
        ArrayList::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
```

Each container is created separately by the supplier. If the combiner merely returns `left` and discards `right`, parallel collection can lose data, even though a short sequential collection might still appear to work.

### 9.3. CONCURRENT Does Not Mean "Usable With Parallel"

`Collectors.groupingBy(...)` is generally not a concurrent collector, yet it still works in parallel pipelines via the split-and-combine mechanism. `Collectors.groupingByConcurrent(...)` is designed for concurrent accumulation, with different ordering characteristics and trade-offs.

Do not arbitrarily attach `Collector.Characteristics.CONCURRENT` to an accumulator using `ArrayList.add` or `count++` on a shared container. This characteristic permits multiple threads to accumulate into **a single container**, so it requires a genuinely thread-safe implementation.

## 10. Pure Mapping and Streams: Avoiding Side Effects in Callbacks

Java Streams are convenient for expressing computations:

```java
List<String> upperNames = names.stream()
    .map(s -> s.toUpperCase(Locale.ROOT))
    .toList();
```

If `names` is stable, the mapper operates on immutable `String` values, and there is no I/O, the result can be reasoned about directly from the input.

Conversely:

```java
List<String> audit = new ArrayList<>();

List<String> result = names.parallelStream()
    .map(name -> {
        audit.add(name); // Not thread-safe.
        return name.toUpperCase(Locale.ROOT);
    })
    .toList();
```

`audit.add` introduces shared state and can cause a race. Even if switched to `Collections.synchronizedList(...)` to avoid corrupting the list, the **order of side effects** is not the encounter order the code might expect.

### 10.1. Lambdas Are Not Automatically Pure

```java
Function<String, String> normalize =
    text -> text.trim().toLowerCase(Locale.ROOT);
```

This part is pure on non-null `String` inputs by value criteria.

```java
Function<String, String> addTimestamp =
    text -> text + ":" + System.currentTimeMillis();
```

This part depends on the clock, even though the syntax is still a lambda implementing the same `Function<String,String>` interface.

**Purity is a property of behavior**, not of keywords like `map`, `flatMap`, `lambda`, or `::`.

### 10.2. peek and forEach Are Not Audit Guarantees

`peek` is primarily for observation/debugging; optimizations and terminal operations can alter the number of evaluations unexpectedly. With parallel streams, `forEach` does not guarantee encounter order. `forEachOrdered` preserves action order according to encounter order when the source is ordered, but can limit parallel gains and still does not turn embedded I/O into a pure function.

If auditing is a mandatory requirement, design **a dedicated recording step with its own contract**, rather than relying on callback invocation counts in an optimized pipeline.

### 10.3. The Stream Source Must Not Be Mutated

```java
List<Integer> values = new ArrayList<>(List.of(1, 2, 3));

// Do not design like this:
// values.parallelStream().map(v -> {
//     values.add(v * 2);
//     return v;
// }).toList();
```

Modifying the source being traversed can throw `ConcurrentModificationException` or violate the Stream's non-interference contract. With immutable source data, this category of bug is significantly reduced.

## 11. Immutability Aids Determinism, but Does Not Guarantee Execution Order

A pure `map` produces distinct results, yet:

- Mapper invocations may run on different threads.
- Callback **execution order** is not necessarily the source order.
- A terminal operation may short-circuit early, such as `findAny` or `anyMatch`.
- Results may or may not preserve encounter order depending on the source and terminal operation.

### 11.1. Result Order vs. Callback Execution Order

```java
List<Integer> values = List.of(1, 2, 3, 4);

List<Integer> squared = values.parallelStream()
    .map(n -> n * n)
    .toList();

// [1, 4, 9, 16] following the List's encounter order.
```

The snippet above **does not** prove that the callback `n -> n * n` executed in the order 1, 2, 3, 4. It only shows that the `toList` API on an ordered stream preserves result order.

### 11.2. findFirst and findAny

```java
Optional<Integer> first = values.parallelStream()
    .filter(n -> n > 1)
    .findFirst(); // 2 for an ordered List source.

Optional<Integer> any = values.parallelStream()
    .filter(n -> n > 1)
    .findAny();   // Could be 2, 3, or 4.
```

`findAny` intentionally allows selecting any matching result to support more efficient execution in certain cases. Even when the predicate is pure, **`findAny`'s choice of result does not have to be deterministic** like `findFirst`.

Do not claim "every program using pure functions is deterministic" if the program still uses operations with nondeterministic ordering contracts, unstable sources, or external effects.

### 11.3. Value-Correctness Still Differs in Cost

`parallelStream` incurs task-splitting, scheduling, combining, and memory overhead. For small datasets or cheap callbacks, sequential execution is simpler and often faster. Benchmark on actual workloads and JDK versions before deciding.

## 12. Ownership and Thread Confinement: Reducing Sharing Instead of Synchronizing Everything

Another approach to reducing contention is **giving ownership of mutable state to exactly one task**.

For example, each worker can create a local `ArrayList`, process its chunk of data, and return the result to the merge step. During processing, that list is **not shared**:

```java
static List<Integer> transformed(List<Integer> source) {
    List<Integer> local = new ArrayList<>();

    for (int value : source) {
        local.add(value * 2);
    }

    return List.copyOf(local);
}
```

In this method, `local` is a private container for a single invocation. The result is sealed into an unmodifiable list, while `source` is assumed stable during reading.

### 12.1. A Local Variable Does Not Guarantee the Object Is Unshared

```java
static void change(List<String> input) {
    input.add("new"); // Mutates the caller's object.
}
```

The parameter `input` is a local variable, yet it points to an object that **may currently be shared**. Therefore, examine **ownership and aliasing**, not just variable declaration scope.

### 12.2. ThreadLocal Does Not Mean Pure Function

`ThreadLocal<T>` gives each thread its own data slot via Java's mechanism, reducing direct sharing in some cases. However, it remains **hidden state** and introduces lifecycle, thread-reuse, and context-propagation issues. A function reading `ThreadLocal` does not become pure merely because two threads do not mutate the data simultaneously.

### 12.3. Passing Messages or Snapshots Instead of Sharing Mutable Objects

Workers can be designed to receive **immutable messages** containing the required computation data and return an immutable result. An orchestrator receives the results and applies state changes in one controlled place.

This pattern resembles actors/message passing, though **passing messages between threads** still requires queues and synchronization; immutability reduces risk in payloads, rather than replacing all infrastructure guarantees.

## 13. Cases Where Shared Mutable State Is Still Required

Not every real-world activity can be turned into functions that only read snapshots. For example:

- Updating a wallet balance.
- Reserving the last seat in a room.
- Recording inventory counts after a new order.
- Transitioning a job status from `PENDING` to `RUNNING`.
- Swapping configuration currently used by requests.

In these cases, **where changes are committed** must have an appropriate synchronization or transaction mechanism.

### 13.1. Separating Pure Decisions from Commits

A decision core:

```java
record StockSnapshot(int available) {}

static boolean canReserve(
    StockSnapshot stock,
    int requested
) {
    return requested > 0 &&
           stock.available() >= requested;
}
```

For the same `StockSnapshot` and `requested`, the result is deterministic. However, if two requests both see `available = 1` and both call `canReserve(stock, 1)`, both will receive `true`.

If both subsequently decrement stock without synchronization, inventory can become negative or oversold.

### 13.2. TOCTOU: Purity Does Not Close the Check-to-Use Gap

**Time-of-check to time-of-use (TOCTOU)** is the situation where state can change between checking a condition and executing an action.

```text
Request A reads stock = 1
Request B reads stock = 1

A computes pure canReserve(...) = true
B computes pure canReserve(...) = true

A commits stock decrement
B commits stock decrement
```

Purity helps verify **decision logic**, yet committing still requires a guarantee such as a conditional transaction, optimistic locking with a version, database constraints, or an appropriate serialized command mechanism.

### 13.3. A Snapshot Is One Version of Truth, Not Forever the Latest State

An immutable snapshot allows consistent computation **on the captured data**, without making external data immutable. Choosing when to capture, snapshot freshness, cross-field consistency, and commit conditions are all architectural responsibilities.

## 14. Atomic, volatile, synchronized: Tools When Sharing Is Mandatory

If a global counter is genuinely required, moving input data into records will not solve incrementing the counter. Java provides guarantee tools suited to each kind of task.

### 14.1. AtomicInteger for an Atomic Increment

```java
AtomicInteger count = new AtomicInteger();

IntStream.range(0, 100_000)
    .parallel()
    .forEach(ignored -> count.incrementAndGet());

System.out.println(count.get()); // 100000
```

`AtomicInteger.incrementAndGet` is an atomic update for its int value. However, this style still mutates **shared state**, and for a problem that only needs to count elements, it is better to write:

```java
long total = IntStream.range(0, 100_000).count();

// 100000, without needing an atomic counter mutated by callbacks.
```

Do not turn every reduction/aggregation into `AtomicInteger` just because it is thread-safe: shared updates can cause **contention**, diminishing parallel gains.

### 14.2. synchronized for Multi-Step Invariants

```java
final class BankAccount {
    private long balance;

    BankAccount(long openingBalance) {
        if (openingBalance < 0) {
            throw new IllegalArgumentException("Negative balance");
        }
        balance = openingBalance;
    }

    synchronized boolean withdraw(long amount) {
        if (amount <= 0 || balance < amount) {
            return false;
        }
        balance -= amount;
        return true;
    }

    synchronized long balance() {
        return balance;
    }
}
```

Two calls to `withdraw` on the **same instance** are protected by the object's monitor, so checking `balance < amount` and updating `balance` happen within a single critical section for accesses honoring the same lock.

Important limitations:

- This guarantee holds **within one JVM and on one instance**; it is not automatically a transaction across multiple processes or databases.
- With multiple accounts or data sources, cross-object invariants require a broader mechanism.
- Overflow, transfer policies, and error cases must be designed accordingly.

### 14.3. AtomicReference for Snapshot Replacement

```java
AtomicReference<PricingPolicy> current =
    new AtomicReference<>(new PricingPolicy(10));

PricingPolicy policy = current.get();
current.set(new PricingPolicy(20));
```

Replacing the **reference** is atomic. However, if you need an update based on the old value under a "if the version is still right" rule, you must use `compareAndSet` or an equivalent transaction method.

### 14.4. Additional Tools

`ReentrantLock`, `ConcurrentHashMap`, `LongAdder`, immutable message queues, and coordination libraries all have their place. They address specific requirements around synchronization, contention, or throughput.

**Good design is not avoiding all locks**, but minimizing the **scope where sharing and synchronization are mandatory** so that the core computation becomes simpler.

## 15. Functional Core – Imperative Shell for Handling Multiple Requests

An architecture combining FP and OOP can separate:

- **Functional core:** receives snapshots, commands, and policies; returns typed decisions or next states.
- **Imperative shell:** fetches data from repositories, captures snapshots, schedules work, checks versions, commits transactions, emits events, and sends responses.

Diagram:

```mermaid
flowchart TD
    A["N concurrent requests"] --> B["Application service"]
    B --> C["Read snapshot / policy"]
    C --> D["Pure domain function"]
    D --> E["Decision / Proposed state"]
    E --> F{"Valid commit?"}
    F -->|"Yes"| G["Transaction / persist state"]
    F -->|"No"| H["Retry / Conflict / Error"]
    G --> I["Emit event / return result"]
```

### 15.1. Modeling Decisions as Data

```java
sealed interface ReserveDecision
    permits Reserved, Rejected {}

record Reserved(int remaining) implements ReserveDecision {}

record Rejected(String reason) implements ReserveDecision {}

static ReserveDecision decide(
    StockSnapshot stock,
    int requested
) {
    if (requested <= 0) {
        return new Rejected("Invalid quantity");
    }
    if (stock.available() < requested) {
        return new Rejected("Insufficient stock");
    }

    return new Reserved(stock.available() - requested);
}
```

The `decide` method does not mutate the repository; it only produces **a proposal** based on the received snapshot. A `Reserved` branch is not proof of a successful write. The outer layer must still verify the version and commit using the right mechanism.

### 15.2. When Exceptions and I/O Still Exist

Network failures, timeouts, DB conflicts, or disconnections can happen despite a pure decision core. Do not turn every failure into `Optional.empty()` or `false`, losing information. Use infrastructure exceptions or a `Result<T,E>` / sealed result type carrying clear reasons per contract.

### 15.3. Pure Functions Aid Testing, Without Replacing Integration Tests

Tests for `decide` only need `StockSnapshot` and `requested`; no DB required. However, integration/concurrency tests are still needed for two requests attempting concurrent commits, transaction rollbacks, and idempotency in the outer layer.

## 16. What About Running Multiple Asynchronous Tasks?

Using `CompletableFuture` to coordinate two independent computations:

```java
CompletableFuture<Long> first =
    CompletableFuture.supplyAsync(() -> 10_000L * 2);

CompletableFuture<Long> second =
    CompletableFuture.supplyAsync(() -> 15_000L * 3);

CompletableFuture<Long> total =
    first.thenCombine(second, Math::addExact);

System.out.println(total.join()); // 65000
```

Both suppliers in the example simply return numeric calculations; `thenCombine` merges the two results. **Expressing tasks with CompletableFuture does not make callbacks pure**: they can still call the network, write files, or mutate external state if programmed to do so.

### 16.1. Things to Keep Separate

- `supplyAsync` is a task-orchestration API; by default it typically uses the common pool unless an appropriate executor is provided.
- `join` waits for the result; if a stage fails, the exception may be wrapped in a `CompletionException`.
- Purity makes **callback logic easier to reason about**; setting executors, resource limits, cancellation, timeouts, and lifecycle management remains the orchestration layer's responsibility.
- For I/O tasks, do not default to assuming `parallelStream` or the common pool is the right choice; evaluate workload characteristics and blocking behavior.

### 16.2. Do Not Use Multiple Tasks to Mask Shared State

```java
List<String> shared = new ArrayList<>();

CompletableFuture.runAsync(() -> shared.add("A"));
CompletableFuture.runAsync(() -> shared.add("B"));
```

The example above can cause a race because both tasks mutate the same `ArrayList`. Merely swapping `Thread` syntax for `CompletableFuture` **does not solve the shared mutable state problem**.

Instead, each task can **return its own value**, and a stage merges them per contract:

```java
CompletableFuture<String> a =
    CompletableFuture.supplyAsync(() -> "A");

CompletableFuture<String> b =
    CompletableFuture.supplyAsync(() -> "B");

CompletableFuture<List<String>> combined =
    a.thenCombine(b, (x, y) -> List.of(x, y));
```

No external list is updated by both callbacks.

## 17. Performance: What Are the Costs and Benefits of Immutable Data?

Immutability often reduces the number of locks needed at the business layer, but can increase **object allocation, data copying, and GC pressure** if applied indiscriminately.

### 17.1. Copying the Whole List on Every Addition

```java
record Basket(List<String> items) {
    Basket {
        items = List.copyOf(items);
    }

    Basket added(String item) {
        List<String> next = new ArrayList<>(items);
        next.add(item);
        return new Basket(next);
    }
}
```

Each `added` call creates a new list with the old contents plus one element. For a long list with thousands of additions, this can be expensive. It offers snapshot-semantics advantages, but is **not a universal optimization**.

### 17.2. Alternatives

- Create a **local mutable builder** during the construction phase, then finalize into an immutable snapshot.
- Use **persistent data structures** with *structural sharing* when version counts are high and updates are frequent.
- Design transformations in **batches** instead of copying after every single element.
- Keep mutable state **private to one worker** when lifecycle and ownership are clear, then emit an immutable result.
- Optimize via benchmarks rather than assuming immutability is always faster or always slower.

In the Java standard library, `List.copyOf` produces a list interface that cannot be modified, but does not automatically provide a persistent tree structure with structural sharing for all updates.

### 17.3. Parallelism Also Has Overhead

`parallelStream()` works best when data is sufficiently large, per-element computation is substantial, splitting is easy, and I/O is not a bottleneck. For short pipelines or very cheap processing, scheduling and result-merging overhead can make parallel execution slower.

The primary benefit of pure functions in concurrency is **correctness and easier reasoning**, followed by opportunities for optimization.

## 18. Complete Java 17+ Program: Quoting Without a Shared Mutable Output

Place the following code in `ImmutableParallelDemo.java` and compile/run with JDK 17+. The program illustrates transforming multiple orders into quotes using pure methods, verifying input non-mutation, and comparing sequential versus parallel results.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class ImmutableParallelDemo {

    record LineItem(
        String sku,
        long unitPriceCents,
        int quantity
    ) {
        LineItem {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() ||
                unitPriceCents < 0 ||
                quantity <= 0) {
                throw new IllegalArgumentException(
                    "Invalid line item"
                );
            }
        }

        long totalCents() {
            return Math.multiplyExact(
                unitPriceCents, quantity
            );
        }
    }

    record Order(String id, List<LineItem> items) {
        Order {
            Objects.requireNonNull(id, "id");
            if (id.isBlank()) {
                throw new IllegalArgumentException("Empty id");
            }
            items = List.copyOf(items);
        }

        long subtotalCents() {
            long sum = 0L;

            for (LineItem item : items) {
                sum = Math.addExact(
                    sum, item.totalCents()
                );
            }

            return sum;
        }
    }

    record PricingPolicy(int percent) {
        PricingPolicy {
            if (percent < 0 || percent > 100) {
                throw new IllegalArgumentException(
                    "Discount must be between 0 and 100"
                );
            }
        }
    }

    record Quote(
        String orderId,
        long subtotalCents,
        long discountCents,
        long payableCents
    ) {}

    static Quote quote(Order order, PricingPolicy policy) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(policy, "policy");

        long subtotal = order.subtotalCents();

        // Sample policy: round down via integer division.
        long discount = Math.multiplyExact(
            subtotal, policy.percent()
        ) / 100L;

        long payable = Math.subtractExact(
            subtotal, discount
        );

        return new Quote(
            order.id(), subtotal, discount, payable
        );
    }

    static List<Quote> sequential(
        List<Order> orders,
        PricingPolicy policy
    ) {
        return orders.stream()
            .map(order -> quote(order, policy))
            .toList();
    }

    static List<Quote> parallel(
        List<Order> orders,
        PricingPolicy policy
    ) {
        return orders.parallelStream()
            .map(order -> quote(order, policy))
            .toList();
    }

    static void check(boolean value, String message) {
        if (!value) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<LineItem> draft = new ArrayList<>();
        draft.add(new LineItem("BOOK", 20_000L, 2));

        Order first = new Order("A", draft);

        // Mutating the original list does not alter the snapshot inside Order.
        draft.add(new LineItem("PEN", 5_000L, 1));
        check(first.items().size() == 1,
            "Order must retain an immutable snapshot");

        List<Order> orders = List.of(
            first,
            new Order(
                "B",
                List.of(new LineItem("PEN", 10_000L, 3))
            ),
            new Order(
                "C",
                List.of(new LineItem("NOTE", 5_000L, 4))
            )
        );

        PricingPolicy policy = new PricingPolicy(10);

        List<Quote> oneThread =
            sequential(orders, policy);

        List<Quote> manyThreads =
            parallel(orders, policy);

        check(oneThread.equals(manyThreads),
            "Sequential and parallel results must match");

        check(orders.get(0).subtotalCents() == 40_000L,
            "Original order must not be mutated");

        check(oneThread.get(0).payableCents() == 36_000L,
            "Quote A wrong");
        check(oneThread.get(1).payableCents() == 27_000L,
            "Quote B wrong");
        check(oneThread.get(2).payableCents() == 18_000L,
            "Quote C wrong");

        long totalPayable = oneThread.stream()
            .mapToLong(Quote::payableCents)
            .sum();

        check(totalPayable == 81_000L, "Quote total wrong");

        System.out.println(oneThread);
        System.out.println(manyThreads);
        System.out.println("Total: " + totalPayable);
    }
}
```

Equivalent output:

```text
[Quote[orderId=A, subtotalCents=40000, discountCents=4000, payableCents=36000],
 Quote[orderId=B, subtotalCents=30000, discountCents=3000, payableCents=27000],
 Quote[orderId=C, subtotalCents=20000, discountCents=2000, payableCents=18000]]
[Quote[orderId=A, subtotalCents=40000, discountCents=4000, payableCents=36000],
 Quote[orderId=B, subtotalCents=30000, discountCents=3000, payableCents=27000],
 Quote[orderId=C, subtotalCents=20000, discountCents=2000, payableCents=18000]]
Total: 81000
```

List printing may appear on a single line per list when running `println`; the output above is wrapped for readability.

### 18.1. Why Does This Model Reduce Contention?

- `LineItem`, `PricingPolicy`, and `Quote` hold only immutable data within the example's scope.
- `Order` performs `List.copyOf` and holds immutable `LineItem` elements, retaining no mutable alias to the input list.
- `quote(order, policy)` only computes and creates a new `Quote`; it does not mutate caller objects.
- `parallelStream().map(...)` has no callback writing to an external `ArrayList`.
- `toList()` collects results according to the Stream contract; the application does not have to lock a result container itself.
- With an ordered `List` source, both results have the same order when collected via `toList()`.

### 18.2. Why Is This Not Yet a Complete Sales System?

- The sample discount policy uses `long` multiplication and integer division; it has overflow limits and requires real-world product rounding rules.
- Currency, taxes, access permissions, and inventory updates are absent.
- No DB/HTTP is used, so there are no real commits, retries, locks, or transactions.
- `parallelStream` is not guaranteed faster given the small number of orders.
- Summing via `sum()` can overflow for very large totals.
- Result equality in the example relies on pure functions, immutable data, and the ordered stream contract, **not a guarantee that every Java pipeline produces identical results when switched to parallel**.

## 19. Testing Correctness When Applying Concurrency

A pure function is easy to test via **input → expected output**:

```java
LineItem item = new LineItem("A", 2_000L, 3);
check(item.totalCents() == 6_000L, "Calculation error");
```

However, a concurrent system requires multiple layers of testing:

### 19.1. Unit Tests for the Pure Core

- Identical immutable inputs yield equal values.
- Inputs are not modified after invocation.
- Boundary values, empty data, and overflow cases behave properly.
- Associativity holds over the permitted data domain if parallel reduction is used.
- If typed error outcomes exist, each failure mode is tested individually.

### 19.2. Verifying Sequential and Parallel Equivalence

```java
List<Quote> a = sequential(orders, policy);
List<Quote> b = parallel(orders, policy);

check(a.equals(b), "Results must be equivalent");
```

This is an important test, yet **it does not prove the absence of races across all schedules**. A race might only surface at a particular input size or load level; combine ownership reasoning, API contracts, and appropriate concurrency testing.

### 19.3. Testing the Immutable State Contract

```java
List<LineItem> source = new ArrayList<>();
source.add(new LineItem("A", 1_000L, 1));

Order snapshot = new Order("O-1", source);
source.add(new LineItem("B", 2_000L, 1));

check(snapshot.items().size() == 1,
    "Snapshot was unexpectedly modified");
```

This test catches missing defensive copies, though if inner elements remain mutable, deep aliasing paths must also be tested.

### 19.4. Transaction and Conflict Tests

For reservation or debit features, integration tests running multiple concurrent requests attempting to update the same resource are needed, covering:

- Two requests reading the same snapshot.
- One request committing first while the other encounters a version conflict or retries per rules.
- Timeouts/retries not charging twice.
- No lost updates or negative inventory.
- Consistent state after process restart.

This is the part the **functional core cannot guarantee on its own**.

### 19.5. Do Not Use Thread.sleep as Sole Proof

Inserting `Thread.sleep` to "force" threads to contend can help observe behavior in an experiment, but is not general proof. Better concurrency verification requires designing tests with barriers/latches or specialized tools, checking invariants, and repeating across varied schedules — while keeping reasoning based on happens-before and atomicity.

## 20. Common Misconceptions

1. **"Concurrency and parallelism are the same."** No: concurrency is structuring progress across multiple tasks; parallelism is actually running simultaneously.
2. **"More threads always make code faster."** False: overhead and contention can slow execution down.
3. **"Pure functions must be `static`."** False: instance methods on immutable receivers can be pure.
4. **"Every mutable local variable is shared mutable state."** False: a variable belonging only to a single invocation is not shared.
5. **"Records are always deeply immutable."** False: components can point to mutable lists or objects.
6. **"`final` fields keep the referenced list from changing."** False: `final` prevents reassigning the reference, not mutating its contents.
7. **"An unmodifiable view is an immutable snapshot."** False if the backing source remains mutable.
8. **"Immutable objects can be published arbitrarily without considering the JMM."** No: construction, final fields, visibility, and proper publication mechanisms matter.
9. **"`volatile int count` makes `count++` atomic."** False: `++` is read–modify–write.
10. **"`AtomicInteger` turns a shared-state-updating callback into a pure function."** False: it makes the operation atomic, but shared mutation still exists.
11. **"No data race means no race condition."** False: logical races can happen between separate check and commit steps.
12. **"Immutability makes DB transactions unnecessary."** False: committing external state still requires consistency.
13. **"Any parallel reduction works because the callback is pure."** False: the combiner needs proper identity, associativity, and ordering contracts.
14. **"`double` addition is always associative like real arithmetic."** False due to rounding.
15. **"Parallel stream results are ordered by callback execution order."** False: encounter order differs from execution order.
16. **"`findAny` must always return the first element if the predicate is pure."** False: the API permits returning any matching element.
17. **"`parallelStream().forEach(sharedList::add)` is fine if the stream is ordered."** False: source order does not make `ArrayList` thread-safe.
18. **"`Collectors.toList` means all threads write to one ArrayList."** No: Streams may use separate containers and combiners per the Collector contract.
19. **"Marking a collector `CONCURRENT` always speeds it up."** False, and can produce bugs if the accumulator is not thread-safe.
20. **"`CompletableFuture` automatically makes lambdas side-effect-free."** False: lambdas can still mutate external data.
21. **"Copying on every update is cost-free."** False: allocation, memory bandwidth, and data structures must be considered.
22. **"Pure functions guarantee deterministic program output."** Only within the computation scope given specified inputs and chosen observations; scheduling, `findAny`, I/O, and external data sources have their own semantics.
23. **"Systems only need unit tests for pure functions, skipping integration tests."** False: outer-layer transactions, idempotency, and concurrency still need testing.
24. **"FP's goal is banning all shared mutable state at every layer."** No: the pragmatic goal is **bounding and controlling shared regions**, keeping most logic independent and easy to reason about.

## 21. Practice Exercises

**Exercise 1 — Terminology.** Explain concurrency, parallelism, and asynchrony with an example for each. Why does an asynchronous API call not guarantee tasks are running in parallel across multiple CPU cores?

**Exercise 2 — Lost update.** Given `value++` on a shared `Counter`, describe an execution schedule where two threads increment yet only one increment is saved. State at least two fixes depending on requirements.

**Exercise 3 — Pure functions.** Classify `LineItem.totalCents()` on an immutable record, `Account.balance()` on a mutable object, `System.currentTimeMillis()`, and a `calculateDiscount(price, fixedRate)` function using only its inputs.

**Exercise 4 — Shallow immutability.** A `record Order(List<LineItem> items)` retains the caller's list. Explain how the data can be mutated and how to write a compact constructor to prevent aliasing. What remains wrong if `LineItem` is mutable?

**Exercise 5 — Safe publication.** Explain the role of `final` fields, avoiding premature `this` escape, and a `volatile` reference when publishing a policy snapshot across threads.

**Exercise 6 — volatile and atomic.** Why is `volatile int count; count++;` not atomic? Write how to use `AtomicInteger.incrementAndGet()`. For simply counting elements in a Stream, why is `count()` better?

**Exercise 7 — Stream.** Fix `orders.parallelStream().forEach(o -> shared.add(quote(o)))` so no mutable list is written by multiple mappers. State the conditions for sequential and parallel results to be equivalent.

**Exercise 8 — Ordering.** With `List.of(1,2,3).parallelStream().map(n -> n*n).toList()`, what order does the result have? Can you infer callback execution order?

**Exercise 9 — findFirst/findAny.** On a Stream with encounter order, distinguish `findFirst` and `findAny` in a parallel pipeline. When is predicate purity insufficient to guarantee equal results?

**Exercise 10 — Reduction.** Given combiner `(a,b) -> a-b` and the three numbers 10, 3, 2, prove it is not associative. State an appropriate identity and combiner if only the sum is needed.

**Exercise 11 — Collector.** A collector creates a new `ArrayList` per partition, yet its combiner only returns the left list. Why might sequential runs look fine while parallel runs fail?

**Exercise 12 — Concurrency in DB.** Two requests both see stock = 1, and both are approved by a pure function to reserve 1. Why is overselling still a risk? Propose a conditional commit approach.

**Exercise 13 — Ownership.** Compare a local mutable builder per task with a global `ArrayList` appended to by multiple tasks. When should an immutable snapshot be created?

**Exercise 14 — Async.** Using `CompletableFuture.supplyAsync` to produce two `Long` values and `thenCombine` to sum them, why does this expression not guarantee the entire application is pure?

**Exercise 15 — Performance.** When a shopping cart contains 100,000 items, what drawbacks arise from copying the entire list on every addition? Propose an alternative and its trade-offs.

**Exercise 16 — Integrated design.** Design a pipeline computing quotes for multiple orders using `parallelStream`: immutable inputs, pure mapping, ordered result collection, and an external commit step. List the tests needed for the core and for the commit layer.

### Suggested Answers

- **Exercise 1:** Concurrent requests can interleave on one core; parallel computation runs on multiple cores; async callbacks let the caller avoid blocking. These concepts are not equivalent.
- **Exercise 2:** Both A and B read 0 and then write 1. Use `AtomicInteger.incrementAndGet` or `synchronized`; if only summing data, use a reduction rather than a shared counter.
- **Exercise 3:** `totalCents` and `calculateDiscount` can be pure given stable inputs; a getter reading a mutable object depends on mutation timing; `currentTimeMillis` depends on the clock.
- **Exercise 4:** Use `items = List.copyOf(items)`; elements must be immutable or deep-copied if they hold mutable state.
- **Exercise 5:** Final fields support guarantees after proper construction; do not publish `this` before completion; a volatile reference publishes a new policy version per JMM visibility rules.
- **Exercise 6:** `++` comprises read–compute–write; `AtomicInteger` provides atomic updates. `IntStream.count()` aggregates the element count without callbacks writing to shared state.
- **Exercise 7:** `orders.parallelStream().map(order -> quote(order, policy)).toList()` if `quote` is pure, `policy` is immutable, and inputs are stable. Here `quote` requires both `order` and `policy`, so `this::quote` cannot be used as a single-parameter mapper without binding the policy first. Watch encounter order and exceptions.
- **Exercise 8:** `[1,4,9]` per the List's encounter order and `toList`; callback execution order cannot be inferred as 1, 2, 3.
- **Exercise 9:** `findFirst` preserves the first matching element per encounter order; `findAny` can choose another element.
- **Exercise 10:** `(10-3)-2=5` differs from `10-(3-2)=9`. For summation, identity `0` and addition apply when overflow is handled per policy.
- **Exercise 11:** When sequential execution does not invoke the combiner, the bug is masked; when partitioned, dropping `right` loses data.
- **Exercise 12:** Snapshots go stale between check and commit. Use a transaction checking sufficient stock/matching version, optimistic locking, or an appropriate atomic update mechanism.
- **Exercise 13:** A local builder has clear ownership and is not updated by multiple workers; a global list introduces contention/races. Seal into an immutable result before sharing externally when needed.
- **Exercise 14:** `thenCombine(second, Long::sum)` or `Math::addExact` can compute purely, yet future creation/scheduling, I/O inside suppliers, exceptions, and cancellation have their own semantics.
- **Exercise 15:** Frequent copying causes allocation and O(n) cost per list size. Use a batch builder before finalizing a snapshot, or a persistent structure if the workload suits it.
- **Exercise 16:** Core tests: accurate pricing, non-mutated input, sequential=parallel on valid data, numeric boundaries; shell tests: commit conflicts, retry/idempotency, transactions, and infrastructure failures.

## Conclusion

**Pure functions and immutable data reduce shared state by making computations primarily read stable inputs, produce separate results, and avoid multiple tasks mutating the same mutable object.** Without hidden side effects across calls, it becomes easier to partition data for parallel execution, reason about outputs, verify combiner laws, and write schedule-independent unit tests.

This benefit does **not** mean all concurrency issues disappear automatically. Java programs still require safe publication, memory contracts, atomicity where state must be updated, preservation of associativity and order in reductions, and transactions/idempotency at system boundaries. Immutability also carries copying and allocation costs that must be evaluated against real workloads.

A pragmatic Functional Programming design typically adopts **functional core – imperative shell**: using pure methods over immutable snapshots to **decide**, while an orchestration layer with clear ownership **executes and commits** necessary changes. As a result, the scope requiring synchronization shrinks, while most business logic becomes easier to understand, test, and trust as applications scale concurrently and in parallel.
