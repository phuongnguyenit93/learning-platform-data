# `collect` and How It Differs from Mutating a Shared Accumulator

A system needs to read a list of transactions, keep only confirmed ones, aggregate revenue by store, and return a report. In Java, a programmer might consider two approaches:

~~~java
// Approach A: manually mutate a Map created outside the stream.
Map<String, Long> totals = new HashMap<>();
transactions.parallelStream().forEach(tx ->
    totals.merge(tx.storeId(), tx.amountCents(), Long::sum)
);

// Approach B: describe the grouping using a Collector.
Map<String, Long> totalsByStore = transactions.parallelStream()
    .collect(Collectors.groupingBy(
        Transaction::storeId,
        Collectors.summingLong(Transaction::amountCents)
    ));
~~~

Both show signs of **updating a data structure**. Yet they **differ in contract and responsibility**: in Approach A, multiple callbacks can mutate **the same `HashMap`** externally and cause data races; in Approach B, the Stream framework coordinates **collector-managed accumulation containers** and merges results per the `collect` contract.

**Immediate note:** Approach B does not automatically prevent `long` overflow, validate inputs, or make every custom collector thread-safe. Safety depends on using contract-compliant collectors and how key-extraction/summation functions are built.

This lesson belongs to the **Stream API** chapter of the **FUNCTIONAL_PROGRAMMING** module. It connects **pure functions, immutable data, higher-order functions, composition, associativity, lazy evaluation, side effects**, and practical trade-offs when implementing functional style in Java.

After studying this lesson, you can:

- Explain why `collect` is a **terminal operation** for structured *mutable reduction*, distinct from ad-hoc side effects on shared variables.
- Correctly use the two primary `collect` overloads, along with `Collector.of` and standard collectors.
- Distinguish `supplier`, `accumulator`, `combiner`, `finisher`, and `Collector.Characteristics`.
- Explain why **parallel streams do not require a shared `ArrayList`/`HashMap`**, unless a collector is explicitly built for concurrent accumulation.
- Choose `collect` vs. `reduce` based on state type and composition laws; avoid mutable identities in `reduce`.
- Produce unmodifiable outputs, group data, handle duplicate keys, control ordering, check overflow, and test outcomes.

Examples use **Java 17 or later**, except where explicitly noted as pseudocode or needing extra dependencies. Short snippets live in a shared illustrative scope; examples with `public class` are marked as standalone programs.

## 1. Stream Pipelines and the Role of `collect`

The Stream API separates **data source**, **intermediate transformations**, and **terminal operation**:

~~~text
Data source
  Collection / array / file lines / generated elements
           |
           v
    filter / map / flatMap
      (intermediate operations)
           |
           v
         collect
      (terminal operation)
           |
           v
  List / Set / Map / DTO / aggregated metrics
~~~

Example:

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> names = List.of(" An ", "", "Bình", " Lan ");

List<String> normalized = names.stream()
    .map(String::trim)
    .filter(s -> !s.isEmpty())
    .collect(Collectors.toList());

System.out.println(normalized); // [An, Bình, Lan]
~~~

- `map` and `filter` are **intermediate operations**: they build a pipeline description without normally traversing elements immediately.
- `collect` is a **terminal operation**: it triggers stream consumption and returns the accumulated result.
- After a terminal operation, **that stream cannot be reused**; to run the pipeline again, create a fresh stream from an appropriate source.

Do not think `collect` only means “put elements into a `List`”. It can produce a `Set`, `Map`, string, summary statistics, or a **domain value computed from multiple elements**.

### 1.1. `collect` Is Not Guaranteed Harmless on Every Source

An infinite stream or massive source can cause `collect(toList())` to hang or exhaust memory:

~~~java
// Do not collect an unbounded infinite stream into a List:
// Stream.generate(() -> 1).collect(Collectors.toList());

List<Integer> firstFive = java.util.stream.Stream
    .generate(() -> 1)
    .limit(5)
    .toList();
~~~

Laziness of intermediate operations **defers processing**; it does not automatically cap element counts or memory for terminal operations. When sources may be infinite or huge, use bounding strategies, streaming I/O, or bounded-memory aggregations.

## 2. Why Mutating an External Shared Accumulator Is Usually Wrong

In the following example, `result` is created **outside the stream**, and the callback appends elements:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> values = List.of(1, 2, 3, 4);
List<Integer> result = new ArrayList<>();

values.forEach(value -> result.add(value * 2));
System.out.println(result); // [2, 4, 6, 8] in a sequential example
~~~

This can produce the expected output sequentially. Yet the callback is **not effect-independent**: it mutates a captured list. If callers retain references to `result`, that mutation is an **observable side effect**.

When switched to parallel:

~~~java
List<Integer> values = java.util.stream.IntStream.range(0, 100_000)
    .boxed()
    .toList();

List<Integer> shared = new ArrayList<>();

values.parallelStream().forEach(shared::add); // DANGEROUS
~~~

`ArrayList.add` is not designed for concurrent unsynchronized calls across multiple threads. Concurrent tasks can overwrite `size` and internal arrays, causing **lost elements, wrong counts, corrupted state, or runtime exceptions**. There is no guarantee the result always holds 100,000 elements or follows input order.

### 2.1. `forEach` Does Not Provide Safe Accumulation

`Stream.forEach` is a terminal operation executing an action on elements. On parallel streams, it **does not guarantee encounter order**, and user-supplied actions are responsible for synchronization when touching shared state.

~~~java
// May print out of 1,2,3,4 order.
List.of(1, 2, 3, 4).parallelStream()
    .forEach(System.out::println);
~~~

`forEachOrdered` preserves **encounter order of actions** for ordered streams, yet it is not a general accumulation solution: side effects remain hard to compose, hard to test, and can negate parallel gains.

### 2.2. Is `Collections.synchronizedList` Enough?

~~~java
List<Integer> synchronizedResult =
    java.util.Collections.synchronizedList(new ArrayList<>());

values.parallelStream().forEach(synchronizedResult::add);
~~~

Here each `add` is synchronized by the wrapper, reducing single-call data races. **Yet this design is still not equivalent to a proper collector**:

- All workers contend on **a single lock/shared container**.
- Element insertion order does not necessarily follow source order.
- The pipeline has side effects on external state, hindering reuse as a pure transformation.
- Multi-step logic beyond a single `add` may require locking across **the entire logical transaction**, not individual calls.
- Performance can be worse than partitioned collection followed by merging.

**Conclusion:** synchronization can make a shared mutation race-free for single calls, yet does not make it **true mutable reduction under the Collector contract**.

## 3. `collect` Permits Controlled Mutation Inside Reduction

Here is a common point of confusion: **`collect` does not forbid all mutation**. In practice, it typically **uses a mutable container** to accumulate data.

~~~java
List<Integer> doubled = List.of(1, 2, 3, 4).parallelStream()
    .map(n -> n * 2)
    .collect(java.util.stream.Collectors.toList());
~~~

Common execution model in parallel:

~~~text
Ordered source: 1  2  3  4
                |      |
           partition A  partition B
                |      |
             map *2  map *2
                |      |
         container A  container B
           [2,4]       [6,8]
                \       /
                 \     /
                  merge
                    |
                [2,4,6,8]
~~~

This is a **conceptual diagram**, not a promise that each worker gets exactly one container or that streams always split in two. Execution may use multiple partition levels, multiple containers, and varied merge orders.

For collectors **without the `CONCURRENT` characteristic**, Stream's reduction mechanism ensures intermediate result containers are handled via **thread confinement** per contract: the `ArrayList` container itself does not need to be thread-safe just because the pipeline runs in parallel. Afterward, the combiner merges partial results.

**Do not** abuse this by returning a single shared `ArrayList` from the supplier. The supplier must create/provide a distinct valid container for each accumulation path, not a shared singleton causing branches to mutate the same instance.

### 3.1. Why Is This Still Functional Thinking?

A computation can use **local, non-escaping mutable state** for performance while preserving **pure observable behavior**: identical inputs yield identical outputs without mutating the source or affecting global variables.

This distinguishes:

- **Controlled internal mutation**, purely an implementation technique to construct a return value.
- **Shared or observable side effects**, such as writing outer variables, calling a database, updating shared caches, or logging per element.

Writing `ArrayList::add` does not automatically violate FP; what matters is **who owns the container**, **who can observe mutations**, and **whether the reduction obeys composition laws**.

## 4. The Three-Argument Overload of `Stream.collect`

Java offers an overload taking three behaviors directly:

~~~java
<R> R collect(
    java.util.function.Supplier<R> supplier,
    java.util.function.BiConsumer<R, ? super T> accumulator,
    java.util.function.BiConsumer<R, R> combiner
)
~~~

Where:

| Component | Role | Contract to uphold |
| --- | --- | --- |
| `supplier` | Creates a new result container | Never return one externally shared container across all branches |
| `accumulator` | Incorporates one element into the current branch's container | Mutates only the provided container; never alters global state |
| `combiner` | Merges two intermediate result containers | Merges completely and lawfully; in this overload return type is `void` |

Example collecting strings into a list:

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> words = List.of("alpha", "beta", "gamma");

ArrayList<String> result = words.parallelStream().collect(
    ArrayList::new,
    ArrayList::add,
    ArrayList::addAll
);

System.out.println(result); // [alpha, beta, gamma]
~~~

`ArrayList::new` is the **supplier creating accumulation containers**; `ArrayList::add` appends each element; `ArrayList::addAll` **merges the second container into the first**.

`add`/`addAll` return `boolean`, yet those method references adapt to `BiConsumer` returning `void` because return values are discarded in void-compatible functional contexts.

### 4.1. Written Explicitly with Lambdas

~~~java
ArrayList<String> another = words.parallelStream().collect(
    () -> new ArrayList<String>(),
    (list, item) -> {
        list.add(item);
    },
    (left, right) -> {
        left.addAll(right);
    }
);
~~~

Both `result` and `another` hold the same contents in the input list's encounter order. They are **two separate objects created by two separate terminal operations**.

**Never reuse the same `Stream` after calling `collect`**. Each snippet above calls `words.parallelStream()` to create a fresh stream from a re-iterable `List`.

### 4.2. Common Bug: Supplier Returns an External Object

~~~java
ArrayList<String> shared = new ArrayList<>();

// WRONG: every supplier call returns the exact same ArrayList.
ArrayList<String> broken = words.parallelStream().collect(
    () -> shared,
    ArrayList::add,
    ArrayList::addAll
);
~~~

The collector loses isolated accumulation regions. Multiple branches mutate the same object; when the combiner is called with **the same object on both sides**, `left.addAll(right)` can unintentionally duplicate data. Sequential runs may mask this bug without making the design valid.

### 4.3. Do Not Confuse Three-Argument `collect` with Three-Argument `reduce`

The general `reduce` overload has a different signature:

~~~java
<U> U reduce(
    U identity,
    java.util.function.BiFunction<U, ? super T, U> accumulator,
    java.util.function.BinaryOperator<U> combiner
)
~~~

`reduce` expects to **return accumulated values** satisfying identity laws; three-argument `collect` specializes in **mutable result containers** created by a supplier. Their differences are analyzed separately in Section 10.

## 5. Building a `Collector` with `Collector.of`

The other overload:

~~~java
<R, A> R collect(java.util.stream.Collector<? super T, A, R> collector)
~~~

`Collector<T,A,R>` has:

- `T`: source element type.
- `A`: **intermediate** accumulation container type.
- `R`: **final** returned result type.

`A` and `R` do not have to match. This is the key that allows **local mutation during computation** while returning an **immutable DTO or domain value**.

### 5.1. Five Components of a Collector

| Component | Functional shape | Meaning |
| --- | --- | --- |
| `supplier` | `() -> A` | Creates initial `A` |
| `accumulator` | `(A,T) -> void` | Folds one element into `A` |
| `combiner` | `(A,A) -> A` | Merges two intermediate states and returns the surviving container |
| `finisher` | `A -> R` | Transforms container into final result |
| `characteristics` | Descriptive flags | Declares how collection can safely execute |

Crucial distinction:

~~~text
Stream.collect(supplier, accumulator, combiner)
   combiner: BiConsumer<R,R> -> void

Collector.of(supplier, accumulator, combiner, finisher)
   combiner: BinaryOperator<A> -> A
   finisher: Function<A,R> -> R
~~~

With `Collector.of`, **the combiner must return the container representing the merged result**. With a mutable left container, it typically returns `left` after mutating it.

### 5.2. Custom Collector Producing an Unmodifiable Result

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

Collector<String, ArrayList<String>, List<String>> snapshotCollector =
    Collector.of(
        ArrayList::new,
        ArrayList::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        },
        List::copyOf
    );

List<String> snapshot = List.of("A", "B", "C")
    .parallelStream()
    .collect(snapshotCollector);

System.out.println(snapshot); // [A, B, C]
// snapshot.add("D");          // UnsupportedOperationException
~~~

**Note:** `List.copyOf` rejects `null` elements; this collector suits non-null sources. It produces a list unmodifiable through list operations, though it **does not deep-freeze** mutable element objects.

Never mark this collector `IDENTITY_FINISH`, because intermediate `ArrayList<String>` **must pass through `List::copyOf`** to meet the contract.

## 6. `supplier`, `accumulator`, `combiner`, and `finisher` via a Summation Example

Suppose we want record count and total cents across transactions. A custom `Collector` can use a mutable container **strictly internally**, returning an immutable record.

~~~java
import java.util.List;
import java.util.stream.Collector;

public final class SalesCollectorDemo {
    record Sale(String id, long cents) {}
    record Summary(long count, long totalCents) {}

    static final class SummaryBox {
        long count;
        long totalCents;

        void add(Sale sale) {
            if (sale.cents() < 0) {
                throw new IllegalArgumentException("Negative sale");
            }
            count = Math.addExact(count, 1L);
            totalCents = Math.addExact(totalCents, sale.cents());
        }

        SummaryBox combine(SummaryBox other) {
            count = Math.addExact(count, other.count);
            totalCents = Math.addExact(totalCents, other.totalCents);
            return this;
        }

        Summary finish() {
            return new Summary(count, totalCents);
        }
    }

    static Collector<Sale, SummaryBox, Summary> summarize() {
        return Collector.of(
            SummaryBox::new,
            SummaryBox::add,
            SummaryBox::combine,
            SummaryBox::finish
        );
    }

    public static void main(String[] args) {
        List<Sale> sales = List.of(
            new Sale("S1", 12_000),
            new Sale("S2", 5_000),
            new Sale("S3", 3_000)
        );

        Summary summary = sales.parallelStream().collect(summarize());
        System.out.println(summary); // Summary[count=3, totalCents=20000]
    }
}
~~~

The program uses Java 17 with no external libraries. **Domain condition:** each record's cents are non-negative and the total fits `long`. `Math.addExact` turns overflow into an observable error rather than silently wrapping negative; the collector's summation law holds within domains where intermediate sums are valid.

Stages:

~~~text
Sale(S1,12000)       Sale(S2,5000)  Sale(S3,3000)
      |                    |              |
      v                    v              v
SummaryBox A           SummaryBox B    SummaryBox C
 count 1                count 1        count 1
 total 12000            total 5000     total 3000
      \                    /              /
       \                 combine         /
        \                  /             /
             combined box
             count 3 / total 20000
                      |
                    finish
                      v
             Summary(3,20000)
~~~

The branches and merge order in the diagram are illustrative. In actual execution, each container can accumulate multiple records and the combiner runs over an arbitrary split tree.

**Design benefit:** callers receive `Summary` as a **value result**, with no reference to `SummaryBox` allowing external mutation. If accumulation strategy changes later, the return API stays intact.

### 6.1. Why Not Use `AtomicLong` for Everything?

Another approach is sharing an `AtomicLong` and calling `addAndGet` per element. Even though single operations on `AtomicLong` are safer than unsynchronized `long` increments, it remains **shared mutation**, inviting contention, complicating consistent multi-metric snapshots, and coupling logic to external state.

In pure aggregation problems, **branch-local accumulation followed by combine** is generally clearer and scales more cleanly. `AtomicLong` fits intentionally shared **operational counters or metrics**, which is a different problem.

## 7. Collector Composition Laws: You Cannot Write Combiners Arbitrarily

For a collector to yield equivalent outcomes across different data splits, its component functions must obey the Collector contract's **identity and associativity laws**.

Let `A0` be a fresh empty container from `supplier`; `accumulate(A, t)` adds element `t`; `combine(A,B)` merges containers.

### 7.1. Identity Law

Merging an accumulated result with a **fresh empty container** must not alter the observable result:

~~~text
combine(accumulated, supplier())
    ≈ accumulated
~~~

The symbol `≈` denotes **Collector-result equivalence**, not necessarily identical object references, since the combiner may return a different container.

### 7.2. Associativity Law

Splitting the stream across different branches must yield **equivalent final results**:

~~~text
  accumulate sequentially [a, b, c, d]
              ≈
  combine(accumulate [a,b], accumulate [c,d])
              ≈
  combine(combine([a], [b]), combine([c], [d]))
~~~

This is not “merge in any order and it works”. For collectors preserving **encounter order**, the combiner must preserve **relative segment order** when required. For example, joining `[a,b]` with `[c,d]` produces `[a,b,c,d]`, never `[c,d,a,b]`, when encounter order is contracted.

### 7.3. Broken Combiner: Dropping the Right Branch

~~~java
// Wrong code for Collector.of:
(left, right) -> left
~~~

In sequential execution, you might miss the bug because the combiner is rarely called. In parallel, data accumulated in `right` vanishes, leaving missing elements.

### 7.4. Broken Combiner: Adding Count as “One Partition Seen”

~~~text
countA = 3, countB = 4

Right: countTotal = 3 + 4 = 7
Wrong: countTotal = 3 + 1 = 4
~~~

If the accumulator adds 1 per element, the combiner must add **the entire count of the other branch**, never assuming the other branch held only one element.

### 7.5. Laws Cannot Protect a Key Extractor with Side Effects

A collector with valid supplier/combiner can still behave unreliably if `Transaction::amountCents` actually reads **mutable changing values**, or if a classifier performs I/O. User-supplied behavioral functions in pipelines must be **non-interfering**, not mutate the streamed source, and ideally **stateless** per the Stream API contract.

## 8. Collector Characteristics: `CONCURRENT`, `UNORDERED`, `IDENTITY_FINISH`

`Collector.Characteristics` inform the framework of properties usable for optimization.

| Characteristic | Meaning | Must not be inferred |
| --- | --- | --- |
| `CONCURRENT` | Accumulator can be invoked concurrently from multiple threads on **the same result container** | That all other pipeline callbacks are thread-safe |
| `UNORDERED` | Reduction makes no commitment to preserve encounter order | License to produce wrong math or drop elements |
| `IDENTITY_FINISH` | Finisher is effectively an identity function with matching result type | That a finisher containing real logic can be skipped |

**Never flag `CONCURRENT`** on a collector using `ArrayList`, `HashMap`, or non-thread-safe accumulators. Mislabeling lets the framework perform concurrent accumulation on a single container, creating races.

### 8.1. `CONCURRENT` Does Not Force Parallel Execution

A collector having `CONCURRENT` merely states **its capability for concurrent accumulation**. Whether a pipeline runs in parallel still depends on the source, `parallel()`, terminal operation, and execution plan.

With a concurrent collector **that is not `UNORDERED`**, the framework must also heed encounter order; do not assume it always funnels all threads into a single shared container in every case.

### 8.2. Why Isn't `Collector.of(..., finisher)` `IDENTITY_FINISH`?

~~~java
Collector<String, ArrayList<String>, List<String>> collector =
    Collector.of(
        ArrayList::new,
        ArrayList::add,
        (a, b) -> {
            a.addAll(b);
            return a;
        },
        List::copyOf
    );
~~~

The finisher **converts a mutable container into an unmodifiable result**, so `IDENTITY_FINISH` must not be declared. Misdeclaring it can make observed outcomes violate the contract or cause runtime type errors if the runtime skips the finisher.

### 8.3. When Is `UNORDERED` a Sensible Choice?

Summing money is order-independent within non-overflow integer bounds; a `Set` does not rely on source order. For such accumulations, encounter order may be unnecessary.

Yet display lists, string joining, and keeping “the first record” usually require explicit ordering rules. Marking `UNORDERED` just for a sense of optimization can break business requirements.

## 9. Collectors and Higher-Order Functions

`Collectors` is a factory producing **collection behaviors**, while `Stream.collect` takes that behavior and executes it. Example:

~~~java
import java.util.List;
import java.util.stream.Collectors;

record User(String id, String department, boolean active) {}

List<User> users = List.of(
    new User("U1", "Tech", true),
    new User("U2", "Sales", false),
    new User("U3", "Tech", true)
);

java.util.Map<String, Long> activeCounts = users.stream()
    .filter(User::active)
    .collect(Collectors.groupingBy(
        User::department,
        Collectors.counting()
    ));
~~~

`User::department` is the **classifier function**, `Collectors.counting()` is a downstream collector, and `groupingBy` builds a new collector by combining both ideas. This reflects **higher-order functions**: a function accepting and returning behavior-describing objects.

**Distinction needed:** `Collector` is not a Monad like `Maybe`/`IO` in an arbitrary structural sense; we can appreciate the compositional spirit without attributing Functor/Monad laws to `Collectors` without dedicated definitions and proofs.

## 10. `reduce` vs. `collect`: When to Choose Which?

`reduce` and `collect` are both element-aggregating terminal operations, yet their **accumulation models** differ.

### 10.1. `reduce` with Immutable Values

~~~java
import java.util.List;

int sum = List.of(1, 2, 3, 4).parallelStream()
    .reduce(0, Integer::sum);

System.out.println(sum); // 10
~~~

Here:

- `0` is the **identity** of addition.
- `Integer::sum` combines two `int` values.
- New results are returned without mutating a shared container.

With types like `BigInteger`:

~~~java
import java.math.BigInteger;
import java.util.List;

BigInteger total = List.of(
    BigInteger.valueOf(10),
    BigInteger.valueOf(20),
    BigInteger.valueOf(30)
).parallelStream().reduce(BigInteger.ZERO, BigInteger::add);

System.out.println(total); // 60
~~~

`BigInteger` is immutable; `add` returns a new value. Exact integer addition satisfies associativity, avoiding floating-point grouping ambiguities.

### 10.2. `collect` Enables Building Containers

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> doubled = List.of(1, 2, 3, 4).stream()
    .map(n -> n * 2)
    .collect(Collectors.toList());
~~~

Instead of copying an entire new list on every concatenation, the collector can use a mutable intermediate `ArrayList` to accumulate efficiently.

### 10.3. Anti-Pattern: Using a Mutable Identity in `reduce`

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> numbers = List.of(1, 2, 3, 4);

// WRONG, especially in parallel:
List<Integer> wrong = numbers.parallelStream()
    .reduce(
        new ArrayList<Integer>(),
        (acc, n) -> {
            acc.add(n);
            return acc;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

The flaw is **an identity that is a mutable object reusable across multiple branches**. In `reduce`, the accumulator is expected to produce a new result value per functional contract, not mutate a shared identity and return it like above. In parallel, this can race and duplicate elements during merging.

**Replace with**:

~~~java
List<Integer> correct = numbers.parallelStream()
    .collect(java.util.stream.Collectors.toList());
~~~

Or use `collect(ArrayList::new, ArrayList::add, ArrayList::addAll)` when needing that specific container.

### 10.4. `reduce` with Non-Associative Operators

~~~java
int result = List.of(10, 3, 2).stream()
    .reduce(0, (a, b) -> a - b);
~~~

Subtraction is **not associative**; grouping changes the result. Thus it cannot be treated as a lawful reduction **capable of arbitrary splitting and parallel combination** with identical semantics. Sequential runs yielding one specific number do not make the operator valid across parallel strategies.

With `double`, addition can also violate machine-level associativity due to rounding. Distinguish **idealized arithmetic laws** from **actual floating-point behavior** whenever reproducibility across runs or parallelism levels is required.

## 11. `Collectors.toList`, `Stream.toList`, and `toCollection`: Important Differences

Three approaches often treated as having identical contracts:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<Integer> source = List.of(3, 1, 2);

List<Integer> a = source.stream().collect(Collectors.toList());
List<Integer> b = source.stream().toList();
ArrayList<Integer> c = source.stream()
    .collect(Collectors.toCollection(ArrayList::new));
~~~

| API | Notable guarantees |
| --- | --- |
| `Collectors.toList()` | Collects into a `List`; **no guarantee** on concrete implementation, mutability, serializability, or thread safety |
| `Stream.toList()` (Java 16+) | Returns a structurally **unmodifiable `List`**; permits `null` per `Stream.toList` contract |
| `Collectors.toCollection(ArrayList::new)` | Creates an `ArrayList` via supplier; **mutable** list |
| `Collectors.toUnmodifiableList()` (Java 10+) | Returns a structurally unmodifiable list and **disallows `null`** |

**Never** infer from one JDK where `Collectors.toList()` returns an `ArrayList` that this is a cross-version Java contract.

### 11.1. `Stream.toList()` Output Does Not Make Elements Immutable

~~~java
import java.util.List;

final class Box {
    int value;
    Box(int value) { this.value = value; }
}

Box element = new Box(5);
List<Box> result = List.of(element).stream().toList();

// result.add(new Box(6)); // UnsupportedOperationException
element.value = 10;        // Referenced object remains mutable.
System.out.println(result.get(0).value); // 10
~~~

This distinguishes **unmodifiable collection structure** from **deep data immutability**.

### 11.2. Nulls in Collectors

~~~java
import java.util.Arrays;

List<String> nullable = Arrays.asList("A", null, "B");

List<String> supportsNull = nullable.stream().toList();
// Do not use toUnmodifiableList() if nulls exist:
// nullable.stream().collect(Collectors.toUnmodifiableList());
~~~

If the domain **forbids null**, validate at boundaries or apply an explicit filter/mapping policy; do not rely on a collector's exception behavior as your sole business validation rule.

## 12. `toSet`, `toUnmodifiableSet`, and `distinct`

~~~java
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

List<String> codes = List.of("A", "B", "A");

Set<String> unique = codes.stream()
    .collect(Collectors.toSet());
System.out.println(unique.size()); // 2

List<String> distinctList = codes.stream().distinct().toList();
System.out.println(distinctList); // [A, B]
~~~

`toSet()` promises no specific `Set` class or iteration order. `distinct()` removes duplicates per `equals`/`hashCode`; on ordered streams, it preserves **the first occurrence** of each equivalence class, though that does not apply identically to unordered streams.

If a `Set` with a specific policy is desired:

~~~java
import java.util.LinkedHashSet;

LinkedHashSet<String> encounterOrderSet = codes.stream()
    .collect(Collectors.toCollection(LinkedHashSet::new));
~~~

With an ordered stream and contract-compliant collection, `LinkedHashSet` preserves insertion order. If output order must be independent of input order, use a comparator or sort separately afterward.

`Collectors.toUnmodifiableSet()` returns an unmodifiable `Set` rejecting null; among equal duplicates, do not rely on **which instance is kept** unless guaranteed by API. If “keep the first record” is required, pick an ordered model and an appropriate duplicate-handling policy.

## 13. `toMap`: Duplicate Keys, Merge Functions, and Map Types

`Collectors.toMap(keyMapper, valueMapper)` uses key equality to detect **duplicate keys**. If two elements map to the same key without a merge function, Java throws `IllegalStateException`.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Sale(String store, long cents) {}

List<Sale> sales = List.of(
    new Sale("HCM", 100),
    new Sale("HN", 200),
    new Sale("HCM", 300)
);

// Error: store HCM appears twice.
// Map<String, Long> wrong = sales.stream().collect(
//     Collectors.toMap(Sale::store, Sale::cents)
// );
~~~

To sum revenue:

~~~java
Map<String, Long> revenue = sales.stream().collect(
    Collectors.toMap(
        Sale::store,
        Sale::cents,
        (oldValue, newValue) -> Math.addExact(oldValue, newValue)
    )
);

System.out.println(revenue.get("HCM")); // 400
~~~

Here:

- `Sale::store` produces the **key**.
- `Sale::cents` produces the **value**.
- The merge function defines how to combine **two values sharing the same key**.

**`Math.addExact`** detects overflow. If huge negative and positive numbers mix, addition grouping can affect when overflow occurs; bound the domain or use `BigInteger` when exact results across all possible sums are required.

### 13.1. Choosing an Explicit Map Implementation

~~~java
import java.util.LinkedHashMap;

Map<String, Long> insertionOrder = sales.stream().collect(
    Collectors.toMap(
        Sale::store,
        Sale::cents,
        Long::sum,
        LinkedHashMap::new
    )
);
~~~

The fourth argument selects a specific `Map` implementation. **`LinkedHashMap`** is often helpful for presenting keys in insertion order in an ordered sequential pipeline.

With parallel streams, understand map merging across branches and encounter-order conditions. If output ordering **must be independent of source order**, it is better to sort results using a standard comparator/key after collecting.

### 13.2. `toUnmodifiableMap` and Nulls

~~~java
Map<String, Long> immutableMap = sales.stream().collect(
    Collectors.toUnmodifiableMap(
        Sale::store,
        Sale::cents,
        Long::sum
    )
);
~~~

This collector builds an unmodifiable map and **rejects null keys and values**. It also requires handling duplicate keys with a merge function as above.

Do not mistake an unmodifiable map for deep immutability if value objects inside still hold mutable state.

## 14. `groupingBy` and `partitioningBy`: Accumulating by Group

When the goal is **grouping elements by key** and computing within each group, `Collectors.groupingBy` expresses business intent far more clearly than manually mutating a `Map` inside callbacks.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Employee(String id, String department, int years) {}

List<Employee> employees = List.of(
    new Employee("E1", "Tech", 5),
    new Employee("E2", "Sales", 4),
    new Employee("E3", "Tech", 2)
);

Map<String, List<Employee>> byDepartment = employees.stream()
    .collect(Collectors.groupingBy(Employee::department));

System.out.println(byDepartment.get("Tech").size()); // 2
~~~

Each element passes through **classifier `Employee::department`** to select a group key. The default downstream collector collects group elements into a list. To count instead of retaining every element:

~~~java
Map<String, Long> countByDepartment = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.counting()
    ));

System.out.println(countByDepartment.get("Tech")); // 2
~~~

The memory difference is huge: `groupingBy(..., toList())` retains every element, whereas `groupingBy(..., counting())` stores only per-key counts. If only summary metrics are needed, **never collect whole lists first just to count them**.

### 14.1. `partitioningBy`: Two Groups by a Boolean Condition

~~~java
Map<Boolean, List<Employee>> partitioned = employees.stream()
    .collect(Collectors.partitioningBy(e -> e.years() >= 4));

System.out.println(partitioned.get(true).size());  // 2
System.out.println(partitioned.get(false).size()); // 1
~~~

Unlike `groupingBy` with a boolean classifier, `partitioningBy` returns a map containing **both `true` and `false` keys** by contract, even when one group is empty.

~~~java
Map<Boolean, Long> counts = employees.stream()
    .collect(Collectors.partitioningBy(
        e -> e.years() >= 4,
        Collectors.counting()
    ));
~~~

This illustrates **composing reductions**: partition by condition, then run another collector per partition.

### 14.2. Map Ordering and Collection Types

By default, `groupingBy` **does not promise** a concrete `HashMap`, iteration order, or thread safety on the resulting map.

To preserve key insertion order from a sequential ordered source:

~~~java
import java.util.LinkedHashMap;

Map<String, List<Employee>> orderedGroups = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        LinkedHashMap::new,
        Collectors.toList()
    ));
~~~

When output order must **not depend on input data order**, sort keys with a comparator at the output step or use `TreeMap` with appropriate null/collation rules, rather than hoping iteration order matches expectations.

## 15. Downstream Collectors: `mapping`, `filtering`, `collectingAndThen`, `teeing`

One of `collect`'s greatest strengths is **composing collection steps**.

### 15.1. `mapping`: Transforming Values Within Each Group

~~~java
Map<String, List<String>> idsByDepartment = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(
            Employee::id,
            Collectors.toList()
        )
    ));

System.out.println(idsByDepartment.get("Tech")); // [E1, E3]
~~~

`mapping` converts each `Employee` in a group to `String id` before feeding the group's collector. This clearly expresses **grouping by one key while collecting another value**.

### 15.2. Downstream `filtering` Differs from `Stream.filter` Before Grouping

~~~java
Map<String, List<String>> experienced = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.filtering(
            e -> e.years() >= 5,
            Collectors.mapping(Employee::id, Collectors.toList())
        )
    ));
~~~

Because elements are **assigned to groups before downstream filtering** runs, the `Sales` key can still appear mapped to an empty list if Sales employees exist yet none qualify. Conversely:

~~~java
Map<String, List<Employee>> preFiltered = employees.stream()
    .filter(e -> e.years() >= 5)
    .collect(Collectors.groupingBy(Employee::department));
~~~

Filtering **before** grouping means departments with zero qualifying employees **do not appear**. The two differ in **key-set semantics**; choose according to business requirements.

### 15.3. `collectingAndThen`: Finalizing Group Results

~~~java
Map<String, List<String>> frozenIds = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(
            Employee::id,
            Collectors.collectingAndThen(
                Collectors.toList(),
                List::copyOf
            )
        )
    ));
~~~

`collectingAndThen` applies an **additional finisher** after the inner collector. Each group's list here becomes structurally **unmodifiable**. The **outer map** itself is not yet guaranteed unmodifiable; finalize the outer map too if required.

### 15.4. `teeing`: Computing Two Metrics and Combining Into One DTO

Since Java 12, `Collectors.teeing` passes elements through **two downstream collectors** and merges their results:

~~~java
import java.util.List;
import java.util.stream.Collectors;

record Sale(long cents) {}
record Metrics(long count, long sumCents) {}

List<Sale> sales = List.of(
    new Sale(100),
    new Sale(200),
    new Sale(300)
);

Metrics metrics = sales.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::cents),
        Metrics::new
    )
);

System.out.println(metrics); // Metrics[count=3, sumCents=600]
~~~

This is convenient for independent metrics, yet both downstream collectors process the data, so it may be less optimal than a single-pass custom collector if computations are heavy or share intermediate state. Also, `summingLong` **does not throw on `long` overflow**; for strict monetary arithmetic safety, pick appropriate collectors and numeric types.

## 16. Parallel Streams and `CONCURRENT`: When Is a Container Truly Shared?

With a standard non-`CONCURRENT` collector, parallel reduction can partition, accumulate in isolated containers, and combine. With a `CONCURRENT` collector, the framework **may** invoke the accumulator concurrently on the same container when pipeline and collector conditions permit.

Example:

~~~java
import java.util.List;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

record Event(String category, long value) {}

List<Event> events = List.of(
    new Event("A", 1),
    new Event("B", 2),
    new Event("A", 3)
);

ConcurrentMap<String, Long> counts = events.parallelStream()
    .collect(Collectors.groupingByConcurrent(
        Event::category,
        Collectors.counting()
    ));

System.out.println(counts.get("A")); // 2
~~~

`groupingByConcurrent` is a grouping collector built for concurrent/unordered scenarios; it can improve certain parallel grouping workloads, yet **is not always faster** than regular `groupingBy`.

### 16.1. Do Not Infer Each Group List Is an Independent Thread-Safe List

~~~java
ConcurrentMap<String, List<Event>> groups = events.parallelStream()
    .collect(Collectors.groupingByConcurrent(Event::category));
~~~

The returned map is a `ConcurrentMap`, yet the **List values** inside groups are not guaranteed by the API to be thread-safe for arbitrary multi-threaded mutations **after collect**. The Stream framework manages collector accumulation during reduction; it **does not turn every object inside the map into a concurrent collection for external mutations**.

### 16.2. `toConcurrentMap` for Keys Needing Merging

~~~java
ConcurrentMap<String, Long> totals = events.parallelStream()
    .collect(Collectors.toConcurrentMap(
        Event::category,
        Event::value,
        Long::sum
    ));

System.out.println(totals.get("A")); // 4
~~~

The merge function resolves duplicate keys. There is **no stable insertion-order rule** for the `ConcurrentMap` produced by this collector; it is unsuitable if the requirement is “keep the first encountered record” in encounter order.

### 16.3. `parallel()` Does Not Turn a Stateful Function Into a Pure One

~~~java
long[] mutableCounter = {0L};

// WRONG: multiple callbacks write to the same array element unsynchronized.
events.parallelStream().forEach(e -> mutableCounter[0]++);
~~~

There is no reason to expect the final count to always equal `events.size()`. Instead use:

~~~java
long count = events.parallelStream().count();
~~~

Or `collect(Collectors.counting())` when nested inside `groupingBy`. Express counting as a **reduction**, never a manually mutated shared variable.

## 17. Encounter Order, Combination Order, and Reproducibility

An ordered stream has **encounter order** from its source, such as `List.stream()`. Different accumulation types carry different ordering requirements.

| Collection op | Cares about order? | Things to remember |
| --- | --- | --- |
| `toList()` on ordered stream | Yes, encounter order | Collector can accumulate branches and combine in order |
| `joining(",")` | Yes | Joins strings in element order when stream has encounter order |
| `toSet()` | No guaranteed iteration order | Uniqueness based on equality |
| `groupingBy(..., counting())` | Usually order-independent for counts | Do not rely on default map iteration order |
| `toConcurrentMap` | No stable insertion order | Needs a semantically valid merge function |
| “Pick first element by wall-clock execution” | Depends on requirement | Distinguish **encounter order** from parallel execution order |

### 17.1. `Collectors.joining` and String Ordering

~~~java
import java.util.List;
import java.util.stream.Collectors;

String csv = List.of("A", "B", "C").parallelStream()
    .collect(Collectors.joining(","));

System.out.println(csv); // A,B,C
~~~

This is an ordered stream. The standard collector preserves encounter-order joining semantics; that does not mean the framework runs `accumulator` sequentially or shares one `StringBuilder` across all workers.

### 17.2. Floating Point and Reproducibility

~~~java
import java.util.List;

List<Double> values = List.of(1.0e16, 1.0, -1.0e16);
~~~

In exact real arithmetic, the sum is `1.0`. Under IEEE 754 `double`, different groupings can yield different results due to rounding:

~~~text
(1e16 + 1) + (-1e16)  -> can be 0
1e16 + (1 + -1e16)    -> can be 0
(1e16 + -1e16) + 1    -> 1
~~~

This illustrates **how operation grouping affects results**, not a claim that a specific Java expression must execute in one exact grouping in every collector. `Collectors.summingDouble` has its own approximation and precision rules; processing order can alter results.

If an **exact** monetary total is needed, prefer integer minor units with overflow checks, `BigInteger`, or `BigDecimal` per contract. If reproducible `double` sums are required, choose a concrete numerical strategy/algorithm, not just `parallelStream`.

### 17.3. Do Not Confuse “Combine Order” with “Result Order”

Branches can execute in any schedule, yet a collector with an **encounter-order contract** must still produce results in the defined order. Observing workers execute out of result order **does not prove a collector is broken**.

Conversely, for collectors permitting unordered results, never write tests asserting an iteration order not promised by the API.

## 18. Side Effects, Stateful Lambdas, and `non-interference`

For functions passed to the Stream API, strong design principles are **stateless** and **non-interfering**:

- **Stateless:** function output does not depend on mutable state changing while the pipeline executes.
- **Non-interfering:** the function does not modify the stream's underlying data source during traversal, unless explicitly supported by a special source API.

Bad example:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> values = new ArrayList<>(List.of(1, 2, 3));

// WRONG: mutating the source being traversed by the stream.
// values.stream().map(n -> {
//     values.add(n * 2);
//     return n;
// }).toList();
~~~

Replace with **creating a new result**:

~~~java
List<Integer> doubled = values.stream()
    .map(n -> n * 2)
    .toList();
~~~

### 18.1. Can You Log Inside Callbacks?

~~~java
List<Integer> result = values.stream()
    .peek(System.out::println)
    .toList();
~~~

`peek` is typically used for **observation/debugging**, yet should never execute critical business effects. Streams can optimize away stages unnecessary for the terminal result, and callback order/counts can vary by pipeline.

Never build a contract asserting “each element is guaranteed logged once in this exact order” solely from an arbitrary `peek`. Place mandatory audit logs, emails, database writes, or system changes at **explicit application boundaries**.

### 18.2. When `collect` Fails Mid-Stream

An `accumulator` can throw an exception due to invalid data, overflow, or callback bugs. If the collector already performed **external side effects** before failing, those effects **do not automatically roll back**.

~~~text
collect running:
   element 1 -> external DB update
   element 2 -> external DB update
   element 3 -> throw

Result:
   terminal operation fails,
   yet two prior DB updates may already have happened.
~~~

Therefore, reductions should **compute data**, not perform irreversible writes. After `collect` succeeds, the boundary layer can **commit** within a transaction or emit events cleanly.

### 18.3. Using Streams Does Not Eliminate Terminal Side Effects

A `stream().map(...).collect(...)` pipeline can look pure when `map` is pure and outputs do not mutate inputs. Yet `List.sort` or `forEach` can mutate structures or external state. Purity belongs to the **behavior of the entire computation**, not to the presence of `->` or the word `stream`.

## 19. Performance: Not Every `collect` Is Worth Running in Parallel

Parallel streams carry **splitting, scheduling, container allocation, combining, and synchronization overhead**. For small inputs or cheap transformations, they can run slower than sequential execution.

Questions to ask before calling `.parallel()`:

1. **Does the source split efficiently?** An `ArrayList` generally splits better than an I/O source with complex ordering.
2. **Is there enough work per element?** Doing `x + 1` on dozens of items rarely justifies overhead.
3. **Must the collector merge huge containers?** Repeatedly merging large maps/lists costs memory and CPU.
4. **Is encounter order mandatory?** Preserving order can restrict optimizations.
5. **Is there shared mutable state or I/O?** Parallelism amplifies races and contention.
6. **Are there memory/resource limits?** `collect(toList())` still holds every element, even in parallel.
7. **Have you benchmarked in the real environment?** Measure with target data sizes, key distributions, and hardware.

### 19.1. Key Cardinality Affects Grouping

For `groupingBy`:

- **Very few keys and very many elements:** many branches contend on the same few keys; concurrent maps can face contention.
- **Very many keys:** intermediate maps grow large; merging maps becomes expensive.
- **Immutable keys and cheap classifiers:** easier to optimize.
- **Classifiers querying a database:** cost and correctness depend on I/O; move data fetching to the preparation layer.

There is no universal rule like “`groupingByConcurrent` is always faster than `groupingBy`” or “parallel always scales linearly with cores”. Verify with real data and profiling tools.

### 19.2. Sizing Memory to the Desired Output

If only total revenue is needed, **do not collect the entire `List<Transaction>` just to reduce afterward**. If only top 10 are needed, `sorted().limit(10)` on huge datasets may not be the most efficient selection algorithm; a bounded heap and custom collector can fit when ordering/merge laws are clearly defined.

Performance is a **trade-off against complexity**. A short, contract-compliant, readable collector should usually be the default before optimizing.

## 20. Complete Case Study: Aggregating Revenue by Warehouse + SKU

Problem: a system receives order lines:

~~~text
(warehouse, sku, quantity, unitPriceCents)
~~~

Requirements:

- Group lines sharing **the same warehouse and SKU**.
- Compute **total quantity** and **total amount** per group.
- Do not mutate the input list; do not use a global `Map`.
- Detect arithmetic overflow and invalid inputs.
- Output **immutable records** per group, convertible to DTOs at boundaries.

A standalone Java 17 implementation:

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public final class OrderReport {

    record Line(
        String warehouse,
        String sku,
        int quantity,
        long unitPriceCents
    ) {
        Line {
            Objects.requireNonNull(warehouse, "warehouse");
            Objects.requireNonNull(sku, "sku");
            if (warehouse.isBlank() || sku.isBlank()
                    || quantity <= 0 || unitPriceCents < 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }
    }

    record Key(String warehouse, String sku) {}
    record Totals(long quantity, long amountCents) {}
    record ReportLine(Key key, Totals totals) {}

    static final class Box {
        private long quantity;
        private long amountCents;

        void add(Line line) {
            quantity = Math.addExact(quantity, (long) line.quantity());
            long amount = Math.multiplyExact(
                (long) line.quantity(),
                line.unitPriceCents()
            );
            amountCents = Math.addExact(amountCents, amount);
        }

        Box merge(Box other) {
            quantity = Math.addExact(quantity, other.quantity);
            amountCents = Math.addExact(amountCents, other.amountCents);
            return this;
        }

        Totals finish() {
            return new Totals(quantity, amountCents);
        }
    }

    static Collector<Line, Box, Totals> totalsCollector() {
        return Collector.of(
            Box::new,
            Box::add,
            Box::merge,
            Box::finish
        );
    }

    static List<ReportLine> summarize(List<Line> input) {
        Objects.requireNonNull(input, "input");

        Map<Key, Totals> grouped = input.stream()
            .collect(Collectors.groupingBy(
                line -> new Key(line.warehouse(), line.sku()),
                LinkedHashMap::new,
                totalsCollector()
            ));

        return grouped.entrySet().stream()
            .map(entry -> new ReportLine(
                entry.getKey(), entry.getValue()
            ))
            .toList();
    }

    public static void main(String[] args) {
        List<Line> lines = List.of(
            new Line("HCM", "P1", 2, 1_000),
            new Line("HN", "P2", 1, 5_000),
            new Line("HCM", "P1", 3, 1_200),
            new Line("HCM", "P2", 1, 2_000)
        );

        List<ReportLine> result = summarize(lines);
        result.forEach(System.out::println);
        System.out.println("Input size: " + lines.size());
    }
}
~~~

Output:

~~~text
ReportLine[key=Key[warehouse=HCM, sku=P1], totals=Totals[quantity=5, amountCents=5600]]
ReportLine[key=Key[warehouse=HN, sku=P2], totals=Totals[quantity=1, amountCents=5000]]
ReportLine[key=Key[warehouse=HCM, sku=P2], totals=Totals[quantity=1, amountCents=2000]]
Input size: 4
~~~

### 20.1. Why Does the Key Type Exclude `quantity` and `unitPriceCents`?

Business grouping is defined by `(warehouse, sku)`. Adding quantity or unit price to `Key` would split lines sharing warehouse + SKU at different prices into **separate groups**, violating the requirement.

`record Key` automatically supplies value equality and hash codes over its two immutable `String` components, making it ideal as a map key.

### 20.2. Why Use a Mutable `Box` Container?

Within each group, `Box` accumulates `quantity` and `amountCents` without allocating a new record on every line. It is an **internal detail** managed by the collector; callers see only `Totals` and `ReportLine`, which are immutable value records.

`groupingBy` and `Collector.of` coordinate creating containers; **there is no external shared map** mutated directly by callbacks.

### 20.3. Why Use `LinkedHashMap` Here?

This is a **sequential stream** from a `List` with encounter order. With `LinkedHashMap`'s first-insertion key policy, output appears in **first-seen key order**: `(HCM,P1)`, `(HN,P2)`, `(HCM,P2)`. If the report must sort by warehouse and SKU regardless of input order, add `.sorted(Comparator.comparing(...))` on `ReportLine` before returning instead of relying on encounter order.

### 20.4. Why Use `Math.addExact`/`Math.multiplyExact`?

`long` is finite. Integer arithmetic avoids floating-point error, yet **does not eliminate overflow**. These two methods detect overflow and throw `ArithmeticException` instead of silently producing wrong sums.

Here input amounts are **non-negative**, so if the total exceeds `long`, no non-negative grouping can represent a valid sum in `long`. With mixed positive/negative amounts or sums exceeding `long`, consider `BigInteger` and explicit business rules.

### 20.5. Is `summarize` a Pure Function?

Under the defined data contract (input list and records are not mutated concurrently during the call), `summarize` has **no external side effects**:

- Does not mutate `input` or input elements.
- Uses mutable `Box` and `LinkedHashMap` strictly internally.
- Returns fresh data derived from input contents.
- Performs no database, clock, random, or network calls.

That is **observable pure behavior** despite internal local mutation. It highlights the core distinction between **controlled mutable reduction** and **mutating an externally shared accumulator**.

## 21. Testing Collectors: Do Not Test Only a Single Sequential Run

A custom collector must be tested for **behavior and composition laws**, not merely whether output looks right on one tiny list.

### 21.1. JUnit Test for the Case Study

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderReportTest {

    @Test
    void combinesSameWarehouseAndSku() {
        List<OrderReport.Line> input = List.of(
            new OrderReport.Line("HCM", "P1", 2, 1_000),
            new OrderReport.Line("HCM", "P1", 3, 1_200)
        );

        List<OrderReport.ReportLine> result =
            OrderReport.summarize(input);

        assertEquals(1, result.size());
        assertEquals(
            new OrderReport.Totals(5, 5_600),
            result.get(0).totals()
        );
        assertEquals(2, input.size());
    }
}
~~~

This uses the records and methods from `OrderReport` in Section 20 alongside JUnit Jupiter in the project. Place in the same package to access package-private types and methods as shown.

### 21.2. Comparing Sequential and Parallel Outputs

For a law-abiding custom collector:

~~~java
import java.util.List;

List<OrderReport.Line> input = List.of(
    new OrderReport.Line("HCM", "P1", 2, 1_000),
    new OrderReport.Line("HCM", "P1", 3, 1_200)
);

OrderReport.Totals sequential =
    input.stream().collect(OrderReport.totalsCollector());

OrderReport.Totals parallel =
    input.parallelStream().collect(OrderReport.totalsCollector());

System.out.println(sequential.equals(parallel)); // true
~~~

Comparison here checks **record value equality** of `Totals`, not object identity of `Box` containers.

Also test **diverse splits**, including empty lists, single elements, many duplicate keys, and boundary numbers; you can generate random valid inputs and verify aggregated results.

### 21.3. Directly Verifying Combiner Laws

~~~java
OrderReport.Box a = new OrderReport.Box();
a.add(new OrderReport.Line("HCM", "P1", 2, 100));

OrderReport.Box b = new OrderReport.Box();
b.add(new OrderReport.Line("HCM", "P1", 3, 100));

OrderReport.Box empty = new OrderReport.Box();

OrderReport.Totals merged = a.merge(b).finish();
System.out.println(merged); // Totals[quantity=5, amountCents=500]

OrderReport.Totals sameAfterEmpty = a.merge(empty).finish();
System.out.println(sameAfterEmpty.equals(merged)); // true
~~~

`a.merge(b)` **mutates `a`**, so this check is valid only when `a`/`b`/`empty` are unshared and not reused for other assertions post-merge. In property tests, create **fresh containers for each merge configuration** so fixture mutation never corrupts assertions.

### 21.4. Dedicated Checks for Ordering

- For `joining`, verify string matches encounter order on ordered streams.
- For `toList`, verify output element order is preserved.
- For `toSet` or `toConcurrentMap`, **never** assert an iteration order not promised by the API.
- For `groupingBy`, compare groups via map/set/value equality without depending on iterator order unless explicitly configured.
- For custom `CONCURRENT` collectors, test under concurrency and **genuinely verify the accumulator is safe on a shared container**; one error-free run proves nothing.

## 22. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “`collect` uses no mutation.” | Many collectors use **internal mutation** on accumulation containers. |
| “All mutation violates FP.” | **Local, unobservable** mutation can still yield pure observable computation. |
| “`forEach(list::add)` and `collect(toList())` are equivalent.” | `forEach` mutates an outer object; collectors manage isolated accumulation and merging per contract. |
| “Using `synchronizedList` gives the same semantics as `collect`.” | Avoids single-call races on `add`, yet still suffers contention, shared side effects, and unguaranteed order. |
| “The supplier can always return the same `ArrayList`.” | Must supply **valid isolated containers**; sharing a singleton breaks thread confinement and combiners. |
| “The combiner just needs to return the left branch.” | Must merge **all contents** from both branches lawfully. |
| “`Collector.of` takes a `void` combiner.” | `Collector.of`'s combiner is `BinaryOperator<A>` returning a container; different from three-argument `collect`. |
| “`reduce` with a mutable `ArrayList` identity is optimal.” | Easily violates reduction laws and shares identity in parallel; use `collect`. |
| “`CONCURRENT` makes every container and callback in the stream thread-safe.” | Only describes collector accumulation capability; accumulator must genuinely support concurrent updates. |
| “`groupingByConcurrent` guarantees ordering like `groupingBy`.” | Concurrent grouping is unordered; do not use when preserving encounter order that way is needed. |
| “`Collectors.toList()` always returns a mutable `ArrayList`.” | API does not guarantee implementation or mutability. |
| “`Stream.toList()` matches `Collectors.toUnmodifiableList()` in all cases.” | Both are structurally unmodifiable, yet `toUnmodifiableList` **rejects null**. |
| “An unmodifiable list makes its elements immutable.” | No; element objects may still be mutable. |
| “`groupingBy` always returns a `HashMap` in insertion order.” | No default Map type or iteration-order guarantee. |
| “`toMap` automatically keeps one value on duplicate keys.” | The two-argument overload throws on duplicate keys. |
| “Parallel streams automatically fix overflow and numeric errors.” | No; choose proper numeric types and validate domains. |
| “`peek` guarantees each element is logged once.” | Never use pipeline side effects as operational contracts. |
| “A lawful collector rolls back I/O if an exception occurs.” | External side effects are not automatically undone. |
| “Adding `.parallel()` automatically speeds up the program.” | Split/merge overhead, contention, and small datasets can slow it down. |

## 23. Practice Exercises with Solutions

### Exercise 1 — Identifying Shared Mutation

~~~java
List<Integer> output = new ArrayList<>();
source.parallelStream().forEach(x -> output.add(x * 2));
~~~

Why is this snippet dangerous? Rewrite it using `collect`.

**Solution:** `ArrayList` is captured and multiple callbacks can mutate it concurrently in parallel, with no coordination and no ordering guarantee. Replace with:

~~~java
List<Integer> output = source.parallelStream()
    .map(x -> x * 2)
    .collect(java.util.stream.Collectors.toList());
~~~

Here `source` is an existing `List<Integer>` from application code; the goal is fixing the accumulation model, not redeclaring the source.

### Exercise 2 — Three Parameters of collect

Identify the role of each of the three arguments:

~~~java
ArrayList<String> result = words.stream().collect(
    ArrayList::new,
    ArrayList::add,
    ArrayList::addAll
);
~~~

**Solution:** supplier creates a fresh container, accumulator adds an element, combiner merges the right container into the left. Three-argument `collect` uses a `BiConsumer` combiner returning `void` by contract.

### Exercise 3 — Why Is a Singleton Supplier Wrong?

~~~java
List<Integer> shared = new ArrayList<>();
List<Integer> result = source.parallelStream()
    .collect(() -> shared, List::add, List::addAll);
~~~

**Solution:** Every supplier call returns the exact same list, so branches mutate one shared object; the combiner can merge the list into itself and duplicate elements. The supplier must create a **new container** for accumulation.

### Exercise 4 — Reduce with a Mutable Identity

Why is `reduce(new StringBuilder(), (sb,s) -> sb.append(s), ...)` usually wrong on parallel streams if the accumulator mutates and returns `sb`?

**Solution:** Branches can share the same mutable identity inside `reduce`, causing side effects across branches. Use `collect(Collectors.joining())` or `collect(StringBuilder::new, StringBuilder::append, StringBuilder::append)` with matching method references instead of a mutable identity in `reduce`.

### Exercise 5 — Identifying Combiner Laws

Given two containers holding `[A,B]` and `[C,D]`. What must an order-preserving collector combine them into?

**Solution:** `[A,B,C,D]` to preserve encounter order. Returning `[C,D,A,B]` would not match sequential accumulation on an ordered source.

### Exercise 6 — Three Ways to Collect a List

Distinguish `Collectors.toList()`, `Stream.toList()`, and `Collectors.toCollection(ArrayList::new)`.

**Solution:** `Collectors.toList()` makes no concrete list/mutability guarantee; `Stream.toList()` returns an unmodifiable list; `toCollection(ArrayList::new)` returns a mutable `ArrayList` from the supplier. None deeply freezes element objects.

### Exercise 7 — Merging Duplicate Keys in toMap

Given:

~~~java
record Event(String type, int amount) {}

List<Event> events = List.of(
    new Event("A", 2),
    new Event("A", 3),
    new Event("B", 4)
);
~~~

Write a `collect` building a Map summing `amount` by `type`.

**Solution:**

~~~java
Map<String, Integer> totals = events.stream().collect(
    Collectors.toMap(
        Event::type,
        Event::amount,
        Math::addExact
    )
);
// A -> 5, B -> 4
~~~

Relevant `Map`, `List`, and `Collectors` imports apply here. `Math.addExact` detects overflow; sample values fit safely.

### Exercise 8 — Does GroupingBy Keep Empty Groups?

A `"Sales"` department has employees, yet none have 5+ years. With `groupingBy(dept, filtering(years >= 5, toList()))`, does `"Sales"` appear? What if `filter` comes before `groupingBy`?

**Solution:** With downstream `filtering`, the `"Sales"` key is created first, typically mapped to an **empty list**. Filtering before grouping removes all Sales employees from the stream, so that key is not created.

### Exercise 9 — Concurrent Map and Group Lists

`groupingByConcurrent(Event::type)` returns a `ConcurrentMap<String,List<Event>>`. Can you safely mutate the value lists concurrently from multiple threads after collect?

**Solution:** No. Having a **concurrent map** does not guarantee each inner `List` is thread-safe. The framework coordinates accumulation during reduction; afterward callers must respect value-object thread-safety contracts.

### Exercise 10 — Writing a Custom Collector

A report needs `(count,sum)` over a sequence of non-negative integers whose sum fits `long`. Describe the four collector steps and result type.

**Hint:** Supplier creates `Box(0,0)`; accumulator increments count and adds value; combiner sums counts and sums; finisher constructs `record Summary(long count, long sum)`. Do not expose mutable `Box` outside. For monetary domains that may exceed range, widen the sum type or explicitly report overflow.

### Exercise 11 — Floating-Point Issue

Why can switching a `double` sum from sequential to parallel stream alter the last few digits?

**Solution:** Machine floating-point addition has **rounding error** and is not strictly associative like real arithmetic. Parallel reduction can regroup additions. When reproducibility/exactness is required, choose a numerical strategy and evaluation order per contract.

### Exercise 12 — Two-Key Grouping Case Study

Two lines:

~~~text
(HCM, P1, quantity=2, unitPrice=1000)
(HCM, P1, quantity=3, unitPrice=1200)
~~~

If grouped by `(warehouse, sku)`, what is the result?

**Solution:** One group `(HCM,P1)` with total quantity **5** and total amount **5600** minor units (`2*1000 + 3*1200`). The key **excludes quantity and unit price** because they are values to aggregate, not grouping criteria.

### Exercise 13 — Side Effects in peek

A program uses `.peek(event -> sendEmail(event)).count()` expecting every email to be sent once. What is wrong?

**Solution:** `peek` is not suitable for guaranteeing side effects; terminal operations can optimize away intermediate steps in some cases, and side effects also risk duplication or loss on failures. Compute the list/business decisions first, then send emails at a boundary layer with explicit delivery guarantees, retries, and idempotency.

## 24. Collection Design Checklist

When reviewing code using `collect`, `reduce`, or manual accumulators, ask:

1. **What result does the problem need?** A list, set, map, statistics, top K, or DTO?
2. **Must every element actually be stored?** If only count/sum is needed, pick a leaner collector.
3. **Where does mutation occur?** Internal collector-managed containers or an externally shared object?
4. **Does the supplier create valid fresh containers?** Could it accidentally return a singleton or shared cache?
5. **Does the accumulator satisfy preconditions?** Does it extract keys from stable data and mutate only its container?
6. **Does the combiner merge both branches completely?** Does it satisfy identity, associativity, and encounter order when needed?
7. **Is a finisher needed?** Do you want an immutable DTO/value or a mutable container?
8. **Are characteristics declared accurately?** Especially `CONCURRENT`, `UNORDERED`, `IDENTITY_FINISH`.
9. **Is `reduce` or `collect` the right model?** Avoid mutable identities in parallel `reduce`.
10. **Do map/set keys have stable equality/hashing?** Are duplicate-key and null policies defined?
11. **Does the output need to be immutable?** Do `toList`/`toUnmodifiableList`/`toCollection` match?
12. **Are there ordering dependencies?** Encounter order, map order, `forEach`, merging, and tie-breakers.
13. **Are there overflow/NaN/rounding risks?** Do numeric types and combiners match the business domain?
14. **Are there side effects in `peek`/`map`/accumulators?** Could they be skipped, repeated, or fail mid-run?
15. **Is concurrency truly needed?** Have split/merge overhead and contention been measured?
16. **Tested both sequentially and in parallel?** Including empty lists, edge values, duplicate groups, and combiner laws.
17. **Are side effects placed at the boundary layer?** Saving to DB, sending emails, or publishing events require separate execution contracts.

**Key takeaway:** `collect` and mutating a shared accumulator **are not equivalent**, even though both can contain `add` or `merge` calls. `collect` organizes a **contracted mutable reduction**, where intermediate containers are isolated, branches merge lawfully, and the final output can be an immutable value. Mutating external state inside callbacks breaks independence and complicates concurrency, ordering, and error recovery. Following **Functional Programming** principles, effective design combines **pure transformations, explicit dependencies, controlled local mutation, and side effects isolated at system boundaries**.
