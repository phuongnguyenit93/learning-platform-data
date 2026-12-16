# Balancing Optimization with Data Contracts and Reasonability

A program can become faster yet **more wrong** after optimization: lists lose their order, duplicate elements vanish, database errors get treated as "not found", monetary amounts overflow, or a returned data snapshot silently mutates later. These bugs are especially dangerous because the optimized version may still pass tests checking only a few "happy-path" values.

In functional programming, **pure functions**, immutable data, and composition enable reasoning about an expression from its inputs and outputs. Yet optimizing on the JVM also requires considering **CPU, memory, allocations, GC, cache locality, I/O, concurrency, and latency**. Good optimization is not deleting every abstraction or avoiding every object, but **reducing cost while preserving the contract callers have the right to observe**.

For instance, replacing list merging with `HashSet` can speed up duplicate checking, yet if business rules need **appearance order and duplicate counts**, results are no longer equivalent. Similarly, replacing `Math.addExact` with `+` trims a check yet breaks the **fail-on-overflow** contract. Switching a pure computation to `parallelStream()` introduces multiple threads, yet does not automatically make data safer or results deterministic.

**Guiding principle:** Treat an optimization as valid only when observable properties stay intact, costs have been measured, and new complexity remains low enough for the team to continue reasoning, testing, and maintaining.

This lesson belongs to the **Performance and Resources** chapter in the **FUNCTIONAL_PROGRAMMING** module. We combine functional programming thinking at the language-model level with practical Java 17 choices: pure transformations, immutable data, Stream API, `Optional`, reducers, local mutable buffers, caches, multithreading, and benchmarks. Short Java snippets are contextual illustrations; examples with `main` and accompanying type declarations can run standalone in an appropriate file/package.

## Learning Objectives

After this lesson, you can:

1. Describe a **data contract** as conditions on values, ordering, multiplicity, errors, precision, ownership, and observability.
2. Distinguish **value equivalence** from **behavioral equivalence**, especially regarding side effects, time, errors, and concurrency.
3. Spot optimizations that implicitly alter `List`, `Set`, `Map`, `Optional`, laziness, exceptions, or arithmetic.
4. Choose **mutable local accumulators** and **immutable outputs** when maintaining safe interfaces while avoiding repeated full-dataset copying.
5. Distinguish `map`, `filter`, `reduce`, `collect`, and `parallelStream` by composition laws, associativity, and execution behavior.
6. Understand why integer, floating-point, and monetary optimizations require overflow, rounding, and precision policies.
7. Design caches/memoization when values are truly key-stable; control invalidation, memory retention, and errors.
8. Identify concurrent or async optimizations that can break ordering, consistency, correctness, or idempotency.
9. Use **differential tests**, property tests, and contract tests to compare baseline against optimized variants.
10. Evaluate performance systematically using JMH, profiling, and end-to-end metrics rather than a single timing run.
11. Explain trade-offs among throughput, p95/p99 latency, peak memory, GC, reasonability, and maintenance cost.
12. Establish a safe optimization workflow: **define contract → measure baseline → state hypothesis → small change → verify semantics → re-measure → decide keep or revert**.

## 1. Before Optimizing: What Is Part of the Contract?

Consider an API:

```java
List<OrderLine> summarize(List<OrderLine> input);
```

Looking at the signature alone is not enough to know what "correct optimization" means. Callers may depend on multiple dimensions:

| Contract Dimension | Questions to Answer | Examples Easily Broken When Optimizing |
| --- | --- | --- |
| **Values** | Are totals/quantities exact? | Replacing overflow-checked addition with `+` |
| **Ordering** | Does output preserve encounter order, sort, or leave order unspecified? | Switching `findFirst` to `findAny` |
| **Multiplicity** | Are duplicates and repeat counts preserved? | Changing `List` to `Set` |
| **Missing values** | How do empty, `null`, and not-found differ? | Turning `Optional.empty()` into `null` |
| **Errors** | Which failures must be reported and classified? | Catching all exceptions and returning an empty list |
| **Immutability/aliasing** | Can callers mutate output, or does output change with input? | Returning a live view instead of a snapshot |
| **Precision** | Are there currency, rounding, and overflow rules? | Using `double` instead of `BigDecimal` |
| **Side effects** | Does it log, emit events, call APIs, or update data? | Moving effectful code into `map` |
| **Observation time** | At which step are time/config snapshots captured? | Calling `Clock` per line after starting processing |
| **Concurrency** | Can one request share state with another? | `parallelStream()` updating a shared `HashMap` |
| **Resources** | Who closes Streams, files, and connections? | Replacing `try-with-resources` by returning a Stream externally |

A change counts as an "optimization" not merely because it uses fewer lines or a structure with better Big-O on paper. It must preserve **the properties that the published contract or legitimate callers are entitled to rely on**.

### 1.1. Distinguish Real Contracts from Incidental Behavior

Not everything observed in one run is a **guarantee**. For example:

- `HashMap` may happen to print keys in insertion order on a tiny dataset, yet does not guarantee encounter order.
- A `thenApply` callback may happen to execute on a specific thread, yet that is not necessarily an API promise.
- `Collectors.toList()` may return `ArrayList` in one implementation, yet API docs do not promise always returning a mutable `ArrayList`.

In design, distinguish:

1. **Public contract:** what the API/system actually promises.
2. **Domain invariants:** what data must satisfy (e.g., non-negative amounts, no overflow).
3. **Implementation details:** hash bucket order, object layout, thread names, actual allocation counts.

Optimizations may change **implementation details** but must never arbitrarily alter **contracts and domain invariants**.

### 1.2. Write Contracts Down as Concrete Examples

Instead of vaguely saying "return the right list", write:

```text
Input: non-null List of valid OrderLines.
Output: unmodifiable List<SummaryLine>.
Output order: by first appearance of SKU in input.
Duplicate SKUs: quantities merged per SKU, never dropped.
Quantity: non-negative long; overflow => ArithmeticException.
Input: never mutated.
Output: unchanged if caller mutates input list after call.
Empty input: returns empty list, throws no error.
I/O: function queries no database and emits no events.
```

Only from this contract do we have solid grounds to pick `LinkedHashMap`, `HashMap`, `toMap`, or a local loop.

## 2. Observational Equivalence and Reasonability

A valid optimization is commonly judged by **observational equivalence**: for all valid inputs and under matching environmental assumptions, callers **cannot distinguish results/behaviors along contracted dimensions**.

For a pure calculation \(f: A\to B\), to replace it with \(g: A\to B\), the basic goal is:

\[
\forall x\in D_{\mathrm{valid}},\quad f(x)=g(x).
\]

Here \(D_{\mathrm{valid}}\) is the domain of contractually valid inputs. Equality must be interpreted by **domain value**: comparing all record fields, element order, contracted exceptions, etc.; not always Java's `==` reference operator.

If the computation has effects, comparing return values alone is **insufficient**:

```java
// Version A (sketch):
// String result = loadFromPrimary().orElseGet(this::loadFallback);

// Version B (sketch):
// String backup = loadFallback();
// String result = loadFromPrimary().orElse(backup);
```

When primary already has a value, both versions return the same `String`, yet Version B **called the fallback needlessly**, potentially hitting the network, raising cost, or changing state. Thus they are **not equivalent in effect trace** if the contract forbids calling fallback unnecessarily.

### 2.1. Purity Makes Proving Optimizations Easier

A pure function relying on **explicit inputs** and mutating no external state can be verified with value laws. Example:

```java
static long square(long x) {
    return Math.multiplyExact(x, x);
}
```

We know identical `x` always produces the same value or the same overflow exception; no external database, clock, or mutable cache need be considered. When replacing implementations, the semantic scope to preserve stays relatively narrow.

Conversely, a function `calculateTotal(orderId)` that queries a datastore, reads time, and rounds via dynamic config is much harder to prove equivalent. Separating **functional core / imperative shell** creates a safer optimization path:

```text
       Imperative shell
  read data, time, configuration
                  |
                  v
           Immutable snapshot
                  |
                  v
             Pure core f(x)
                  |
            optimize f -> g
                  |
                  v
            Immutable result
                  |
                  v
       Imperative shell
       store/write/display
```

Optimizing `f` to `g` inside the core avoids implicitly altering I/O counts or side-effect ordering across the application.

### 2.2. "Faster" Does Not Mean "Easier to Reason About"

Sometimes an algorithm boosts throughput yet adds global caches, synchronization, lifecycles, or complex invalidation. Even when value tests pass, the surge in observable states and failure modes can make the system **harder to maintain and prove correct**.

A worthwhile optimization evaluates at least three axes: **measured performance**, **semantic preservation**, and **added complexity**.

## 3. Establishing a Baseline: Measure Before Changing

Optimization should never start with "Streams are definitely slow" or "immutable definitely wastes RAM". Start with a testable hypothesis:

```text
Observation: per-SKU report shows high allocation.
Hypothesis: building multiple intermediate Lists raises B/op.
Optimization target: only the report aggregation function.
Must not change: order, multiplicity, overflow, nulls, errors, immutability.
Metrics to measure: B/op, throughput, latency, heap retention.
Verification: identical dataset + differential tests + JMH/metrics.
Decision: keep only if gains are substantial and meaning holds.
```

If the true bottleneck is a database query, replacing `Stream.map` with a loop may **fail to improve** end-to-end latency. Measure first via profiling, tracing, and system-appropriate metrics.

### 3.1. Metrics and Constraints Should Be Distinguished

| Metric | Purpose | Caution |
| --- | --- | --- |
| **Throughput** | Requests or tasks processed per second | Can rise even as p99 worsens |
| **Average latency** | Mean duration | Can mask distribution tails |
| **p95/p99 latency** | Latency of slower requests | Requires end-to-end workload measurement |
| **Allocation B/op** | Heap allocation per operation | Influenced by JIT and input shapes |
| **Peak live memory** | Maximum live data | Crucial when holding snapshots/caches |
| **GC pauses/CPU** | Collection overhead | Depends on GC settings and heap size |
| **I/O count** | Queries/APIs/file accesses | Eliminating redundant I/O often pays big |
| **Code complexity** | New states, branches, and coupling | Hard to reduce to a single number |

An "optimization" cutting allocations yet spiking p99 may hurt interactive services; conversely, a background batch job may prioritize throughput and total memory over single-item latency.

### 3.2. Premises and Scope of Comparisons

Hold Java/JDK, heap/GC settings, CPU, input data, startup behavior, thread counts, and workloads constant across versions. **Microbenchmark gains do not automatically translate to end-to-end improvements.** Specifically, never cite speedup percentages without reliable, repeated measurements.

## 4. Ordering and Duplicates: Collection Optimizations Easily Alter Meaning

Suppose a system records an ordered sequence of actions:

```java
import java.util.List;

List<String> actions = List.of(
    "login", "view", "view", "logout"
);
```

If someone wants to "remove redundant items" using `HashSet`:

```java
import java.util.HashSet;
import java.util.Set;

Set<String> unique = new HashSet<>(actions);
```

then we **lost the repeated `view` entry** and lost ordering guarantees. If this is an audit history, visit counts and encounter order are business data; that optimization is wrong.

### 4.1. `distinct()` Is Not Merely a Memory Optimization

```java
import java.util.List;

List<String> events =
    List.of("A", "B", "A", "C");

List<String> original = events.stream().toList();
List<String> distinct = events.stream().distinct().toList();

System.out.println(original); // [A, B, A, C]
System.out.println(distinct); // [A, B, C]
```

`distinct` changes **multiplicity**. If the business truly wants unique items, it is valid, yet it is not a meaning-preserving transformation of the earlier pipeline.

### 4.2. `findFirst` and `findAny`

```java
import java.util.List;
import java.util.Optional;

Optional<Integer> first = List.of(10, 20, 30)
    .parallelStream()
    .findFirst();

Optional<Integer> any = List.of(10, 20, 30)
    .parallelStream()
    .findAny();
```

On sources with encounter order, `findFirst` honors the **first element** contract. `findAny` can return **any matching element**, often giving the runtime more flexibility, especially in parallel pipelines. Switching APIs is right only when business logic genuinely **does not care which element is returned**.

### 4.3. `Map.copyOf` Does Not Guarantee Iteration Order

```java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, Integer> ordered = new LinkedHashMap<>();
ordered.put("B", 2);
ordered.put("A", 1);

Map<String, Integer> frozen = Map.copyOf(ordered);
```

`frozen` is an unmodifiable map, yet **you must not rely on its iteration order** matching insertion order. If the contract requires displaying `B` then `A`, pick an **order-preserving representation**, such as storing an ordered immutable `List<Entry>` or a wrapped `LinkedHashMap` snapshot:

```java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, Integer> orderedSnapshot =
    Collections.unmodifiableMap(
        new LinkedHashMap<>(ordered)
    );
```

Here `new LinkedHashMap<>(ordered)` creates a **structurally independent** copy, while `unmodifiableMap` prevents mutation through the output; `Integer` and `String` are immutable values in this example. Calling `Collections.unmodifiableMap(ordered)` **without copying** returns a live view and fails to keep a snapshot if `ordered` mutates.

## 5. Missing, `null`, and Errors: Changing Result Types Is Not Harmless

In Java, these values **do not mean the same thing**:

```java
import java.util.Optional;

Optional<String> notFound = Optional.empty();
String nullReference = null;
String defaultValue = "unknown";
```

An API `Optional<String> findName(id)` typically promises the item might not exist. If an optimization catches a database failure and returns `Optional.empty()`, callers may misread it as "query succeeded, no data exists".

### 5.1. Mistake: Optimizing by "Skipping Throws"

```java
// Anti-pattern:
// Optional<User> find(String id) {
//     try {
//         return db.find(id);
//     } catch (RuntimeException failed) {
//         return Optional.empty();
//     }
// }
```

This alters not just performance paths but **error contracts**. Unable to read does not mean absent.

Clearer design:

```text
Read succeeded, value present   -> Optional.of(value)
Read succeeded, not found       -> Optional.empty()
Timeout/permission/data error   -> exception or Result.Failure
```

If policy permits cache fallback on timeout, **classify which errors allow fallback** and flag "degraded" status appropriately rather than silently pretending empty.

### 5.2. `List.copyOf` and `Stream.toList` Have Different `null` Policies

```java
import java.util.Arrays;
import java.util.List;

List<String> withNull = Arrays.asList("A", null);

List<String> streamResult = withNull.stream().toList();
System.out.println(streamResult.size()); // 2

// List.copyOf(withNull); // Throws NullPointerException.
```

`Stream.toList()` returns an unmodifiable list that **can contain null**; `List.copyOf` rejects `null` elements. Replacing `toList()` with `List.copyOf(...)` to "optimize/standardize" changes behavior whenever sources contain `null`.

An optimization may **deliberately tighten a contract** via validation, yet that is an API/domain change requiring caller coordination and testing, never labeled an "equivalent refactor" unverified.

## 6. Data Immutability and Aliasing: Where to Copy Right?

A collection may return matching values at call time yet change later if it retains an **alias** to caller-owned mutable data.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

class SnapshotContract {
    public static void main(String[] args) {
        List<String> input =
            new ArrayList<>(List.of("A"));

        List<String> view =
            Collections.unmodifiableList(input);
        List<String> snapshot =
            List.copyOf(input);

        input.add("B");

        System.out.println(view);     // [A, B]
        System.out.println(snapshot); // [A]
    }
}
```

`Collections.unmodifiableList(input)` prevents callers from mutating **through the view**, yet still reflects edits to the backing list. `List.copyOf(input)` gives a structural snapshot unaffected by future mutations to the mutable source.

### 6.1. Do Not Infer Immutability from `final`

```java
final List<String> names =
    new ArrayList<>(List.of("A"));

names.add("B"); // Valid even though reference is final.
```

`final` locks the reference binding; it does not freeze the underlying object. Likewise, records holding `List<MutableItem>` or `byte[]` can still let callers mutate data via aliases.

### 6.2. A Shallow Copy Does Not Cure Element Aliasing

```java
import java.util.List;

final class MutableTag {
    String name;
    MutableTag(String name) { this.name = name; }
}

MutableTag tag = new MutableTag("A");
List<MutableTag> snapshot = List.copyOf(List.of(tag));
tag.name = "B";

System.out.println(snapshot.get(0).name); // B
```

To keep snapshots immutable at the public data boundary, use immutable value objects for elements, defensively copy mutable components, or enforce ownership contracts forbidding mutation of shared objects. **You need not deep-copy the entire object graph** when individual elements already carry immutability contracts allowing safe sharing.

### 6.3. Optimize Copying with Local Mutation Without Leaking Buffers

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

static List<String> cleaned(List<String> input) {
    Objects.requireNonNull(input, "input");
    List<String> buffer = new ArrayList<>(input.size());

    for (String value : input) {
        String s = Objects.requireNonNull(value).strip();
        if (!s.isEmpty()) buffer.add(s);
    }

    return List.copyOf(buffer);
}
```

The buffer is allocated **locally to the call** and never returned while mutable. The function does not mutate `input` and publishes an unmodifiable result. Given stable inputs, this remains a value-reasoned transformation even though the implementation uses `add`.

**Performance note:** `List.copyOf` can add a copy step when freezing, yet nothing justifies creating **a full snapshot after every element** when only one final result is needed. Never optimize by returning `buffer` directly if the API promised unmodifiable output.

## 7. Swapping `map` and `filter`: Transformations Must Preserve Domains and Errors

For pure, *total* functions, we can analyze whether pushing a filter ahead of `map` cuts the number of elements needing conversion. Yet **there is no general law that `filter` and `map` always commute equivalently**: predicates on opposite sides inspect **different data types**, and when exceptions throw can shift too.

### 7.1. An Optimization That Looks Reasonable Yet Changes Behavior

```java
import java.util.List;

List<String> input = List.of("12", "bad", "7");

// Original: parses all elements; "bad" causes NumberFormatException.
// List<Integer> original = input.stream()
//     .map(Integer::parseInt)
//     .filter(number -> number > 0)
//     .toList();

// New: drops malformed elements before parsing.
List<Integer> changed = input.stream()
    .filter(text -> text.matches("[0-9]+"))
    .map(Integer::parseInt)
    .toList();

System.out.println(changed); // [12, 7]
```

Business-wise, the two versions differ: the original **fails on bad data**, while the new one **skips bad data**. In financial reporting or import pipelines, "malformed" rarely equals "safe to ignore".

If the new policy wants to skip invalid rows, that is an **intentional contract change** needing specification and tests; never call it an equivalent refactor merely because it runs faster.

### 7.2. Conditions for Pushing a Filter Past a Transformation

Given mapping `f: A → B` and predicate `p: B → boolean`. To test directly on `A`, we need a predicate `q: A → boolean` such that for all valid inputs:

\[
q(a)=p(f(a)).
\]

Even when preserving value sets, check further:

- Can `f` **throw exceptions** on elements dropped earlier by `q`?
- Do `f` or `p` have **side effects**/read external state?
- Does the transformation change **ordering or multiplicity**?
- Can `f` return `null` or missing states that must be distinguished?

When `f` is pure and total on valid inputs, value laws are easier to establish. When `f` is defined only on a partial domain, changing **when it is evaluated** can alter failures.

### 7.3. Example Preserving Meaning When Conditions Are Proved

```java
import java.util.List;

List<Integer> values = List.of(-3, 0, 2, 7);

List<Integer> after = values.stream()
    .map(x -> x * 2)
    .filter(y -> y > 0)
    .toList();

List<Integer> before = values.stream()
    .filter(x -> x > 0)
    .map(x -> x * 2)
    .toList();

System.out.println(after.equals(before)); // true
```

In Java integer arithmetic with `x * 2` overflow semantics, if inputs contain huge numbers, `x > 0 ⇔ x*2 > 0` **no longer holds universally**. Thus, to treat this optimization rule as a theorem, you must **bound the input domain** (e.g., \(-10^6 \le x \le 10^6\)) or use overflow-checked arithmetic with proper error handling.

**Takeaway:** a valid optimization depends on **function, predicate, and value domain**, not just pipeline shape.

## 8. Lazy Evaluation: Changing Evaluation Order Can Change Invocation Counts

Java Streams are **lazy** across intermediate operations. Callbacks inside `map`, `filter`, and `peek` do not necessarily run when creating the pipeline; they execute on demand from the terminal operation, and Stream optimizations can skip unneeded element processing.

### 8.1. `limit` Does More Than Shrink Output Size

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

class LazyExample {
    public static void main(String[] args) {
        AtomicInteger calls = new AtomicInteger();

        List<Integer> result = List.of(1, 2, 3, 4, 5)
            .stream()
            .map(x -> {
                calls.incrementAndGet();
                return x * 2;
            })
            .limit(2)
            .toList();

        System.out.println(result); // [2, 4]
        // In this sequential pipeline, only the first two elements are needed.
    }
}
```

`calls` is purely **for observation in this example**, never a business constraint on the mapper. If you move sending emails, recording view counts, or marking items "processed" into `map`, a short-circuiting terminal skips remaining elements' effects.

### 8.2. `peek` Is Unsuitable for Mandatory Effects

```java
import java.util.List;

List<String> values = List.of("A", "B", "C");

long count = values.stream()
    .peek(value -> System.out.println("seen: " + value))
    .count();

System.out.println(count); // 3
```

On known-size sources, `count()` **can optimize away iterating elements**, so `peek` callbacks **are not guaranteed to run**. This is why the Stream API encourages non-interfering, side-effect-free callbacks. If business rules require logging events per element, build an explicit effect pipeline with error, retry, and execution-count rules.

### 8.3. Recompute or Store Intermediates?

```java
import java.util.List;

List<String> source = List.of("  A ", "  B ");

// Each terminal operation creates a new traversal:
long nonBlank = source.stream()
    .map(String::strip)
    .filter(s -> !s.isEmpty())
    .count();

List<String> normalized = source.stream()
    .map(String::strip)
    .filter(s -> !s.isEmpty())
    .toList();
```

If multiple statistics over the same data are needed, you can **compute once and reuse a snapshot**, trading higher memory retention. If data is huge and only aggregates are needed, a single pass with a local accumulator avoids holding the whole new list. **The trade-off balances computation count, live memory, and preserving ordering/error contracts.**

## 9. `reduce`, Monoids, and Conditions for Safe Parallelism

An aggregation can be split and recombined if its merge operator satisfies **associativity** and has the **right identity element**. This underpins parallel reduction algorithms.

In mathematical integer addition:

\[
(a+b)+c = a+(b+c),\qquad a+0=0+a=a.
\]

Yet code runs on finite numeric types with overflow, rounding, and exceptions. Thus specify **exact arithmetic contracts** before applying abstract laws.

### 9.1. Subtraction Is Not Associative

```java
import java.util.List;

int sequential = List.of(1, 2, 3, 4)
    .stream()
    .reduce(0, (a, b) -> a - b);

int parallel = List.of(1, 2, 3, 4)
    .parallelStream()
    .reduce(0, (a, b) -> a - b);

System.out.println(sequential); // -10
// Do not rely on parallel == -10.
```

Because subtraction is non-associative, how elements are grouped changes the result. Parallel `reduce` has no magic to fix an invalid combiner. If business logic demands a specific add/subtract order, never swap to parallel reduction.

### 9.2. The Identity Element Must Be Correct

```java
import java.util.List;

long sum = List.of(2L, 3L)
    .stream()
    .reduce(0L, Long::sum);

long wrong = List.of(2L, 3L)
    .parallelStream()
    .reduce(10L, Long::sum);

System.out.println(sum); // 5
// wrong does not represent summation with identity 0.
```

`10L` is not an additive identity. In parallel `reduce`, each branch may seed accumulation with identity, so a wrong identity gives split-dependent wrong results. Even sequentially, `reduce(10L, Long::sum)` adds **an extra 10** — not a normal sum.

### 9.3. `Math.addExact` and Associativity Under Domain Bounds

`Math.addExact(long,long)` throws `ArithmeticException` when addition exceeds `long`. For **non-negative numbers** whose mathematical sum fits in `long`, every subgroup partial sum also fits, so exact addition yields the exact total regardless of grouping.

For **arbitrary signed numbers**, different groupings can **throw at different intermediate steps** even when the final mathematical sum fits in `long`. Example:

```java
long max = Long.MAX_VALUE;

// (max + 1) + (-1) throws on the first addition.
// max + (1 + (-1)) can return max.
```

Thus, never claim all reduction reorderings preserve identical exception behavior solely because mathematical integer addition is associative. To keep fail/succeed contracts **independent of grouping**, accumulate intermediate sums in `BigInteger` and range-check at the end, if business rules permit.

### 9.4. Do Not Hide Shared State Inside Accumulators

```java
// Anti-pattern if parallelStream shares an external HashMap:
// Map<String, Long> totals = new HashMap<>();
// lines.parallelStream().forEach(line ->
//     totals.merge(line.sku(), line.quantity(), Long::sum)
// );
```

When parallel collection is needed, use a contract-compliant Collector/combiner and verify order independence, or partition data into private containers and merge explicitly afterward. **Worker-owned local mutable accumulation** differs from **unsynchronized shared mutation**.

## 10. Floating-Point: Changing Addition Order Can Change Values

Floating-point `double` obeys finite precision arithmetic. Addition is **not strictly associative** due to rounding:

```java
class FloatingPointOrder {
    public static void main(String[] args) {
        double a = 1.0e16;
        double b = -1.0e16;
        double c = 1.0;

        double left = (a + b) + c;
        double right = a + (b + c);

        System.out.println(left);  // 1.0
        System.out.println(right); // 0.0
    }
}
```

If statistics use `DoubleStream.sum()` or `double` addition reduction, altering **order, grouping, or evaluation strategy** can shift low bits of the result. This can be acceptable in approximate calculations with an explicit error budget, yet never treated as strictly equivalent when contracts require bit-for-bit results.

### 10.1. Identify the Precision Level to Protect

Three distinct contract styles:

1. **Integer exactness:** e.g. money in minor units with overflow-checked addition.
2. **Decimal/rounding policy exactness:** e.g. tax rules with `BigDecimal` and explicit rounding modes.
3. **Bounded approximation:** e.g. scientific simulations with published relative and absolute error tolerances.

Tests comparing `double` using `==` only on nice numbers miss discrepancies near limits or under shifted distributions. Conversely, never slap an arbitrary tolerance check to hide errors in **exact-cent financial rules**.

### 10.2. `BigDecimal` Also Has a Scale Contract

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.compareTo(b) == 0); // true
System.out.println(a.equals(b));         // false
```

`compareTo` compares numeric value, whereas `equals` checks scale as well. "Optimizing" by normalizing via `stripTrailingZeros()` before using as a Map key can alter equality/hashing semantics. That is a controlled contract decision, not merely a memory tweak.

## 11. Monetary Values: Prioritize Exact Contracts Over "Cheap" Math

Suppose business rules sum cents per line:

```java
long itemCents = Math.multiplyExact(unitCents, quantity);
long totalCents = Math.addExact(runningTotal, itemCents);
```

Compared to:

```java
long itemCents = unitCents * quantity;
long totalCents = runningTotal + itemCents;
```

the second version skips overflow checks. On small inputs both match; on huge inputs the second can **overflow and return wrong, even negative numbers**. If contracts require overflow detection, valid optimization cannot strip `Math.multiplyExact`/`Math.addExact` just to trim cost.

### 11.1. Build a Value Type Rejecting Invalid Data

```java
import java.util.Objects;

record OrderLine(String sku, long unitCents, int quantity) {
    OrderLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || unitCents < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }

    long amountCents() {
        return Math.multiplyExact(unitCents, (long) quantity);
    }
}
```

Once we have valid, immutable `OrderLine`s, aggregation code avoids re-validating every field inside every mapper. That aids both correctness and speed, while still checking overflow **after multiplication**, because two valid non-negative numbers do not guarantee their product fits in `long`.

### 11.2. Do Not "Speed Up" Cents Using Floating-Point

```java
// Anti-pattern when exact cents are required:
// double total = 0.0;
// for (OrderLine line : lines) {
//     total += line.unitCents() * line.quantity() / 100.0;
// }
```

For monetary operations, switching `long cents` to `double` requires **decisions on error, overflow, rounding, and precision**, not just a benchmark. Valid optimizations respect value types and domain invariants; forcing a type change is a design change requiring separate review and testing.

## 12. Java 17 Case Study: Optimizing Order Aggregation While Preserving Contract

Let us build a function aggregating line items into totals by SKU. The problem is small enough to read at once, yet contains constraints easily broken during optimization.

**Contract:**

1. Each line has non-blank `sku`, `unitCents >= 0`, `quantity > 0`.
2. Duplicate SKUs must have **totals merged**, never dropped or double-counted.
3. Result SKU list preserves **first-appearance order** in input.
4. Per-SKU totals and grand total compute via **`Math.multiplyExact`/`Math.addExact`**; overflow must fail, never return wrong values.
5. Input is never mutated; output is an unmodifiable snapshot.
6. Empty input returns a report with **0 cents** and an empty list.
7. Computation reads no files, network, clock, or global mutable state.

We compare an **easy-to-understand baseline that rescans data** against an **optimized version using a local `LinkedHashMap` buffer**.

### 12.1. Complete Java Code

Create `OrderReportExample.java` on Java 17:

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class OrderReportExample {
    record Line(String sku, long unitCents, int quantity) {
        Line {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || unitCents < 0 || quantity <= 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }

        long amountCents() {
            return Math.multiplyExact(unitCents, (long) quantity);
        }
    }

    record SkuTotal(String sku, long cents) {
        SkuTotal {
            Objects.requireNonNull(sku, "sku");
            if (cents < 0) {
                throw new IllegalArgumentException("Negative total");
            }
        }
    }

    record Report(List<SkuTotal> rows, long grandTotalCents) {
        Report {
            rows = List.copyOf(rows);
            if (grandTotalCents < 0) {
                throw new IllegalArgumentException("Negative grand total");
            }
        }
    }

    // Baseline: each SKU is aggregated by one scan over input.
    static Report baseline(List<Line> input) {
        Objects.requireNonNull(input, "input");

        List<String> skuOrder = input.stream()
            .map(line -> Objects.requireNonNull(line, "line").sku())
            .distinct()
            .toList();

        List<SkuTotal> rows = skuOrder.stream()
            .map(sku -> {
                long total = input.stream()
                    .filter(line -> line.sku().equals(sku))
                    .mapToLong(Line::amountCents)
                    .reduce(0L, Math::addExact);
                return new SkuTotal(sku, total);
            })
            .toList();

        long grandTotal = rows.stream()
            .mapToLong(SkuTotal::cents)
            .reduce(0L, Math::addExact);

        return new Report(rows, grandTotal);
    }

    // Optimized: single merge pass, preserving encounter order with LinkedHashMap.
    static Report optimized(List<Line> input) {
        Objects.requireNonNull(input, "input");

        Map<String, Long> local = new LinkedHashMap<>();

        for (Line line : input) {
            Objects.requireNonNull(line, "line");
            local.merge(
                line.sku(),
                line.amountCents(),
                Math::addExact
            );
        }

        List<SkuTotal> rows = new ArrayList<>(local.size());
        long grandTotal = 0L;
        for (Map.Entry<String, Long> entry : local.entrySet()) {
            rows.add(new SkuTotal(entry.getKey(), entry.getValue()));
            grandTotal = Math.addExact(grandTotal, entry.getValue());
        }

        return new Report(rows, grandTotal);
    }

    public static void main(String[] args) {
        List<Line> source = new ArrayList<>(List.of(
            new Line("PEN", 250L, 2),
            new Line("BOOK", 1_500L, 1),
            new Line("PEN", 250L, 3)
        ));

        Report expected = baseline(source);
        Report actual = optimized(source);

        if (!expected.equals(actual)) {
            throw new AssertionError(
                "Optimized changed the contract"
            );
        }

        System.out.println(actual);
        // Report[rows=[SkuTotal[sku=PEN, cents=1250],
        // SkuTotal[sku=BOOK, cents=1500]], grandTotalCents=2750]

        // Caller mutating input later does not change previous output.
        source.add(new Line("OTHER", 100L, 1));
        if (actual.rows().size() != 2) {
            throw new AssertionError("Output changed after return");
        }

        // API output disallows mutation via List.
        try {
            actual.rows().clear();
            throw new AssertionError("Output should be unmodifiable");
        } catch (UnsupportedOperationException expectedError) {
            // Matches contract.
        }

        System.out.println("PASS");
    }
}
```

### 12.2. Why Both Variants Preserve Meaning on Valid Domains

**Baseline:**

1. `map(Line::sku).distinct()` collects SKUs in **first-appearance order** because sequential Streams follow `List` encounter order.
2. For each SKU, scans all lines and sums matching amounts.
3. Uses `Math.multiplyExact` inside `amountCents()` and `Math.addExact` for totals.
4. Builds `Report` and freezes rows via constructor.

**Optimized:**

1. `LinkedHashMap` preserves **first-insertion key order**, while `merge` updates existing keys' values.
2. Scans each line once, adding amount to the corresponding SKU total.
3. Iterates entries in insertion order, creating `SkuTotal` in the exact required order.
4. Sums grand total with exact arithmetic and creates frozen `Report`.

Because `unitCents >= 0` and `quantity > 0`, every amount and sum is non-negative. On inputs whose mathematical total fits in `long`, different grouping orders never alter results. On out-of-range inputs, both **throw `ArithmeticException`** rather than returning wrong numbers. The contract **does not promise error detection ordering** if an input simultaneously holds multiple independent errors.

### 12.3. Complexity Comparison

Let \(n\) be line count and \(u\) be distinct SKU count, with \(0\le u\le n\).

- Baseline builds distinct SKUs and **scans \(n\) lines per SKU**. Grouping takes roughly \(O(nu)\); when nearly every line has a unique SKU, it can become \(O(n^2)\).
- Optimized scans \(n\) lines doing expected near-\(O(1)\) hash-map ops per line, then iterates \(u\) groups to build output: **expected time \(O(n+u)\)**, excluding string hashing cost proportional to SKU length and implementation factors.
- Optimized needs a map buffer of \(O(u)\) entries and output list of \(O(u)\) elements. Baseline creates the SKU list and result list while scanning input multiple times.

\[
T_{\mathrm{baseline}}(n,u)=O(nu),\qquad
\mathbb{E}[T_{\mathrm{optimized}}(n,u)]=O(n+u).
\]

**Do not turn big-O into millisecond claims.** For tiny inputs, `LinkedHashMap` may not even be worth extra abstraction; real performance depends on hash cost, allocations, JIT, cache locality, and call frequency. Complexity orders only give a testable hypothesis, not a specific speedup number.

### 12.4. Optimizations That "Look Faster" Yet Violate Contracts

| Change | Risk |
| --- | --- |
| `LinkedHashMap` → `HashMap` | Loses first-appearance SKU order guarantee |
| `List<SkuTotal>` → `Set<SkuTotal>` | Alters data shape/order and duplicate semantics |
| `Math::addExact` → `Long::sum` | Stops reporting overflow per contract |
| `Report.rows` returning mutable `ArrayList` | Callers can mutate returned reports |
| `Map.merge` on a shared static map | Concurrent requests contaminate each other |
| `input.parallelStream().forEach(local::merge)` | `LinkedHashMap` is unsafe for concurrent writers |
| Catching exceptions and returning `new Report(List.of(), 0)` | Corrupt data reported as valid empty report |
| Using `double` to sum money | Risks precision error/altered arithmetic semantics |

### 12.5. Limitations of the Example

A `List<Line>` modified **concurrently by another thread during traversal** has no consistent-snapshot guarantee; the contract assumes stable input during the call. A database stream requires separate isolation, cursor, and I/O error control. Both versions build reports in memory, without solving external source consistency.

The goal is showing how **algorithmic/structural optimization inside the pure core** cuts scans and allocations while preserving data semantics, instead of blindly swapping `stream()` for `for`.

## 13. Cost Orders, Local State, and Bounded Optimization Opportunities

Not every intermediate object is a bottleneck. Still, some patterns have clear cost profiles:

### 13.1. Full Copy After Every Append

```java
import java.util.ArrayList;
import java.util.List;

static List<Integer> repeatedCopy(int n) {
    List<Integer> result = List.of();
    for (int i = 0; i < n; i++) {
        List<Integer> next = new ArrayList<>(result);
        next.add(i);
        result = List.copyOf(next);
    }
    return result;
}
```

Copying lists of lengths `0,1,2,...,n−1` does total work:

\[
\sum_{i=0}^{n-1}i=\frac{n(n-1)}{2}=O(n^2).
\]

When the requirement is returning only **one final snapshot**, a local buffer:

```java
import java.util.ArrayList;
import java.util.List;

static List<Integer> buildThenFreeze(int n) {
    if (n < 0) throw new IllegalArgumentException("Negative size");

    List<Integer> buffer = new ArrayList<>(n);
    for (int i = 0; i < n; i++) {
        buffer.add(i);
    }
    return List.copyOf(buffer);
}
```

takes linear total cost in \(n\) under `ArrayList` (amortized append, single freeze). Output contract stays unmodifiable. However, if the system must keep **every intermediate version valid after each step** for undo/history, both do not serve the same requirement; then consider persistent data structures with structural sharing.

### 13.2. Avoid Unneeded Copies, Yet Never Return Mutable Aliases

```java
// Wrong if API promises an independent snapshot while source can be mutated:
// if (inputAlreadySorted) return input;
```

When an immutable snapshot is needed, `List.copyOf(input)` handles structure; the API is permitted to reuse an already suitable unmodifiable source. **Do not assume there is always an allocation or zero allocation** — rely on contracts and measurements. For mutable elements, element-level immutability is still required.

### 13.3. Use Appropriate Storage Types

When summing millions of integers, `long[]` or `LongStream` can avoid per-step boxing relative to wrapper `List<Long>`, depending on the source. Yet returning a mutable array to callers alters immutability contracts; compute **an immutable aggregate** returning `long`, or defensively copy if exporting an array.

Representation choices depend on:

- Element count and retained version count.
- Access patterns: sequential, random lookup, keyed update.
- Constant factors: object headers, pointer chasing, memory bandwidth.
- JIT/escape analysis, allocation, and GC.
- Whether data crosses libraries/serialization boundaries.

**Never eliminate one allocation at the cost of adding two I/O round trips or hurting p99.**

## 14. Caching and Memoization: Faster Only When Keys Express Full Semantics

**Memoization** caches a function's result so subsequent calls with identical inputs skip recomputation. For a pure function `f(x)`, the basic idea is:

```text
cache[x] present? -- Yes --> return cache[x]
         |
         No
         |
     compute f(x)
         |
  store cache[x], return result
```

The crucial condition is that **inputs truly determine outputs**. If the function also depends on config, time, exchange rates, catalog versions, or databases, caching by only partial arguments can return **stale or wrong** data.

### 14.1. Cache Keys Must Include Data Versions Affecting Outputs

Suppose an SKU's price depends on **catalog version**. Caching solely by SKU risks returning prices from an older version:

```java
// Insufficient if catalog has multiple versions:
// Map<String, Long> priceBySku;
```

We can represent the full key:

```java
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.ToLongFunction;

record PriceKey(String sku, long catalogVersion) {
    PriceKey {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || catalogVersion < 0) {
            throw new IllegalArgumentException("Invalid price key");
        }
    }
}

final class VersionedPriceMemo {
    private final ConcurrentHashMap<PriceKey, Long> values =
        new ConcurrentHashMap<>();

    long getOrCompute(
        PriceKey key,
        ToLongFunction<PriceKey> pureCalculation
    ) {
        Objects.requireNonNull(key, "key");
        Objects.requireNonNull(pureCalculation, "pureCalculation");
        return values.computeIfAbsent(
            key,
            k -> pureCalculation.applyAsLong(k)
        );
    }
}
```

This illustrates a **pure calculation from `PriceKey`**. `ConcurrentHashMap` permits concurrent access per its contract, yet the cache remains **mutable internal state**, carrying memory and lifecycle costs.

**Condition:** if `pureCalculation` still reads current prices from a database where `catalogVersion` does not actually identify the snapshot read, the key remains **insufficient** to guarantee repeatable results. Naming a parameter `pureCalculation` states intent; the `ToLongFunction` type does not enforce purity.

### 14.2. Costs and Risks

| Potential Benefit | Cost/Risk |
| --- | --- |
| Cuts repeated math or costly queries | Cached data can go stale |
| Improves latency on hits | Raises live heap and GC pressure |
| Can avoid duplicate compute per key | Contention when multiple threads hit the same key |
| Lowers downstream load | Complex invalidation, eviction, TTL, observability |
| Enables reusing immutable values | Mutable keys/values can break equality semantics |

A `ConcurrentHashMap` cache like the example is **unbounded in capacity**. If SKU–version pairs grow endlessly, live memory grows endlessly. Production systems need **bounds, eviction/TTL, hit–miss metrics, and invalidation policies**, not just `computeIfAbsent` labeled an optimization.

### 14.3. Do Not Confuse Absent with Error

If a repository returns `Optional<Product>`, an `Optional.empty()` from a **successful query finding no record** may be cached short-term; a timeout is not equivalent to empty. Never catch all exceptions and cache `Optional.empty()` to "avoid hitting the failing source".

Also, `ConcurrentHashMap` forbids `null` values. To cache "no value", use an explicit absence type like `Optional<T>` as the value (with matching contract and TTL), or a cache library supporting controlled negative caching.

### 14.4. Do Not Put Mandatory Once-Only Side Effects in Cache Compute Functions

`computeIfAbsent` is a cache tool, not a system-wide "exactly once" transaction/notifier. Never use mapping functions to send emails, charge payments, or record audits required by business rules to run **exactly once**, because lifecycles, failures, and contention must be handled elsewhere.

## 15. Switching to Parallel Can Break the Contract

Transformations over independent elements may have **opportunities** to run in parallel. Yet **data independence** does not guarantee **effect independence**.

### 15.1. Anti-Pattern: Updating a Shared Mutable Container

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> shared = new ArrayList<>();

List.of(1, 2, 3, 4).parallelStream()
    .forEach(value -> shared.add(value * 2));
```

This is an anti-pattern: `ArrayList` does not support unsynchronized concurrent `add` from multiple writers. Behavior can drop elements, scramble order, or fail. **Immutable inputs do not make outputs updated via aliases thread-safe.**

Write in a value-producing style:

```java
import java.util.List;

List<Integer> result = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(value -> value * 2)
    .toList();
```

This pipeline uses transformations modifying no external state; `Stream.toList()` returns an unmodifiable list. Given an encounter-ordered List source, `toList()` preserves encounter order; parallel execution does not order results by thread completion time.

### 15.2. `forEach` and `forEachOrdered` Are Not Synonyms

```java
import java.util.List;

List.of("A", "B", "C")
    .parallelStream()
    .forEach(System.out::println);

List.of("A", "B", "C")
    .parallelStream()
    .forEachOrdered(System.out::println);
```

`forEach` on a parallel Stream makes no promise of encounter-order execution. `forEachOrdered` enforces encounter order when the source is ordered, yet **can reduce effective parallelization**, and effectful callbacks must still honor thread-safety, resource, and contract rules.

### 15.3. Do Not Assume Parallel Reduction Preserves Identical Errors

If an accumulator is non-associative, has side effects, or has grouping-dependent overflow, switching `stream()` to `parallelStream()` can alter **values, observed exception types, or effect timing**. Switch only when:

1. **Identity and associativity** are established on the domain/contract.
2. Callbacks are stateless/non-interfering or Collectors use valid combiners.
3. No ordering requirements would be violated by parallel mode.
4. Libraries invoked in callbacks are concurrency-safe.
5. Benchmarks prove gains outweigh scheduling, contention, and bandwidth overhead.

### 15.4. Snapshots and Publication

Some systems optimize reads by **publishing immutable snapshots** so readers need no locks per element. Still, handing snapshot references across threads requires proper **safe publication**.

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;

final class ConfigSnapshots {
    private final AtomicReference<List<String>> current =
        new AtomicReference<>(List.of());

    List<String> snapshot() {
        return current.get();
    }

    void replace(List<String> newConfig) {
        current.set(List.copyOf(newConfig));
    }
}
```

This publishes a `String` list snapshot via `AtomicReference`; readers get a stable version, writers build a new copy. This is a trade-off: **cheaper reads, writes must copy, and retaining old versions can raise live heap**.

If state spans multiple fields that must stay mutually consistent, bundle them in **one immutable value object** and publish a single reference; updating separate fields independently does not form a transaction.

### 15.5. CAS Lambdas Can Re-Run

```java
// Never put business side effects inside AtomicReference.updateAndGet:
// state.updateAndGet(old -> {
//     notification.send("updated"); // Might send multiple times!
//     return makeNewState(old);
// });
```

Under contention, the updater function can rerun after failed CAS attempts. This makes the boundary between **pure state transition** and **event emission** critical. A CAS optimization may beat locks in some cases, yet non-idempotent effects must never sit inside retryable updaters.

## 16. Lazy I/O and Resource Lifecycles: Fewer Allocations Never Excuse Leaks

Switching file reading from `readAllLines` to a lazy Stream can reduce peak memory, yet the Stream must be **closed on time**.

### 16.1. Aggregating a File Line-by-Line Without Keeping the Entire File in RAM

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

final class FileStatistics {
    static long countNonBlank(Path path) throws IOException {
        try (Stream<String> lines = Files.lines(path)) {
            return lines
                .filter(line -> !line.isBlank())
                .count();
        }
    }
}
```

`Files.lines` opens a Stream backed by an I/O resource; `try-with-resources` guarantees closure on scope exit. Data flows through the pipeline instead of buffering every line in memory just to count.

**Limitation:** read errors during Stream processing can surface as I/O exceptions, including `UncheckedIOException` per Java API contracts; classify and report accurately. Never catch all exceptions and return `0`, because "read failure" does not mean "empty file".

### 16.2. Anti-Pattern: Returning a Stream Bound to a Closed Resource

```java
// Wrong: Stream is returned after the file closed on leaving try.
// Stream<String> broken(Path path) throws IOException {
//     try (Stream<String> stream = Files.lines(path)) {
//         return stream;
//     }
// }
```

To let callers process lazy Streams, define **who owns and closes the Stream** and error lifecycles; alternatives include accepting a callback inside the resource scope or returning a summary value object.

### 16.3. Deferring Computation Can Prolong Resource Holds

Lazy evaluation does not mean resources are free. A long-open iterator/cursor can hold database connections, locks, or memory. Optimizing allocations by keeping a lazy source must be weighed alongside **connection hold time, backpressure, timeouts, and cancellation cleanup**.

### 16.4. Spawning Many Async Tasks Is Not Boundless Optimization

`CompletableFuture.supplyAsync(() -> blockingQuery())` frees the calling thread, yet the worker still blocks on the query. Firing thousands of concurrent tasks at a downstream with a bounded connection pool can spike queues, timeouts, and p99 instead of raising throughput. Control **in-flight concurrency, executors, semaphores/rate limits, and deadlines**.

This is another case of honoring **resource and error contracts**: "parallel" optimizations must not push systems into rejecting requests or returning fake empty results.

## 17. Caches, Snapshots, and Optimizations All Need Lifecycle Policies

An optimization spends not only CPU at runtime, but also shapes **live data (*live set*)**:

```text
Unbounded memoization  -> cache grows, hard to GC
Keeping 100 snapshots  -> many versions uncollected
Copy-on-write          -> each write may allocate new array
Persistent structure   -> reduces copying via sharing, keeps shared nodes alive
Lazy cursor            -> can hold off-heap resources or connections
Local buffer           -> memory peak rises during build; eligible for collection after return
```

Sustainability of an optimization must be evaluated over sustained workloads, not a one-shot 1,000-element microbenchmark.

### 17.1. Balancing Throughput and Memory

Caching speeds hits yet increases heap and GC pressure. Immutable snapshots cut read locks yet create a copy per write. Streaming algorithms cut peak memory yet may reread sources if computing independent metrics.

Define explicit **budgets** where applicable:

- Max heap and peak memory per batch/request.
- Retained snapshot/cache entry limits.
- Minimum throughput and maximum p99.
- Allowed query/network call counts.
- Downstream error rates, timeouts, and retry frequencies.
- Code complexity limits the team can maintain.

Never invent universal rules like "caches always take 10% of heap". Budgets come from **actual resources, load, and operational goals**.

### 17.2. Performance Shifts When Data Shifts

A `HashMap` algorithm behaves nicely with many distinct keys; when most records hit one key, contention, merging, and workload balance shift. A sort behaves differently on nearly sorted vs. random data. Benchmarks need **varied distributions**, not one "nice" input.

### 17.3. Cognitive Cost to Reason Is a Team Resource

A system with TTL caches, error fallbacks, multi-threaded mutation, and two-tier invalidation needs more tests and runbooks than a simple pure function. Added complexity can be worth paying when a bottleneck is massive, yet must be **documented alongside benchmark evidence**. If gains are small or vanish on production workloads, removing the optimization can be the better engineering choice.

## 18. Differential Testing: Comparing Baseline and Optimized Variants

**Differential testing** feeds identical inputs through two implementations and compares contract outcomes. It is especially useful when optimizing pure functions:

```text
                      Valid input
                      /          \
                     v            v
              baseline(input)  optimized(input)
                     |            |
                     +-----+------+
                           |
                   Compare values
                   + invariants
                   + errors if any
```

Do not test just one three-element example. For an aggregation function, test empty inputs, single SKU, many SKUs, duplicate SKUs, large quantities, zero prices, huge prices, shuffled ordering, and overflow cases.

### 18.1. Batch Testing Example in Java 17

Place `OrderReportContractTest.java` in **the same package** as `OrderReportExample.java` from Section 12:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

public class OrderReportContractTest {
    private static void compare(
        List<OrderReportExample.Line> input
    ) {
        OrderReportExample.Report baseline =
            OrderReportExample.baseline(input);
        OrderReportExample.Report optimized =
            OrderReportExample.optimized(input);

        if (!baseline.equals(optimized)) {
            throw new AssertionError(
                "Mismatch for input: " + input
            );
        }
    }

    private static void expectOverflow(Runnable action) {
        try {
            action.run();
            throw new AssertionError("Expected ArithmeticException");
        } catch (ArithmeticException expected) {
            // Detected overflow of the expected type per contract.
        }
    }

    public static void main(String[] args) {
        compare(List.of());
        compare(List.of(
            new OrderReportExample.Line("A", 0L, 1)
        ));
        compare(List.of(
            new OrderReportExample.Line("B", 50L, 2),
            new OrderReportExample.Line("A", 20L, 3),
            new OrderReportExample.Line("B", 10L, 5)
        ));

        Random random = new Random(20261207L);
        for (int trial = 0; trial < 1000; trial++) {
            int n = random.nextInt(80);
            List<OrderReportExample.Line> lines =
                new ArrayList<>(n);

            for (int i = 0; i < n; i++) {
                String sku = "SKU-" + random.nextInt(12);
                long unitCents = random.nextInt(10_000);
                int quantity = 1 + random.nextInt(20);

                lines.add(new OrderReportExample.Line(
                    sku, unitCents, quantity
                ));
            }

            compare(lines);
        }

        List<OrderReportExample.Line> overflow = List.of(
            new OrderReportExample.Line("A", Long.MAX_VALUE, 1),
            new OrderReportExample.Line("A", 1L, 1)
        );

        expectOverflow(() -> OrderReportExample.baseline(overflow));
        expectOverflow(() -> OrderReportExample.optimized(overflow));

        System.out.println("PASS");
    }
}
```

A fixed seed keeps tests reproducible. Yet **1,000 generated inputs do not prove equivalence for all inputs**: tests give empirical evidence within the generated domain. Stronger confidence also needs **reasoning over invariants, ordering, and associativity** as in Section 12.

### 18.2. Why Not Compare Only One Grand Total?

Two reports can share `grandTotalCents = 2750` while one returns `BOOK, PEN` instead of `PEN, BOOK`, or exposes a mutable output List. Tests asserting only grand total miss other contract properties.

With the `Report` record here, `equals` compares lists **in order**, catching order bugs. Still add checks for mutability:

```java
OrderReportExample.Report report =
    OrderReportExample.optimized(
        List.of(new OrderReportExample.Line("A", 10L, 1))
    );

try {
    report.rows().clear();
    throw new AssertionError("Result should be unmodifiable");
} catch (UnsupportedOperationException expected) {
    // Snapshot contract holds.
}
```

This checks **output mutability**, which `equals` cannot detect. If inputs hold mutable child objects, test child aliasing too.

### 18.3. Test Errors by Policy, Not Just "Some Exception"

An optimized variant might catch `ArithmeticException` and return `Long.MAX_VALUE` (*saturating arithmetic*). That is a **different arithmetic policy** from "fail on overflow".

In tests, assert:

- On valid non-overflowing inputs → matching contracted values.
- On overflowing inputs → both fail with the documented error type.
- On null/invalid fields → validation errors, never silently becoming empty.
- On inputs containing multiple errors, if the contract does not specify which fails first, **do not lock tests to an incidental error order**.

That last point separates **mandatory invariants** from **implementation details**, keeping tests from breaking needlessly on valid refactors.

## 19. Property-Based and Metamorphic Testing for Deeper Verification

Beyond baseline comparisons, verify **domain laws** that any valid implementation must satisfy. This complements—never replaces—example tests or proofs.

### 19.1. Law: Sum of Group Totals Equals Grand Total

For valid lines with non-overflowing sums:

\[
\sum_{\mathrm{sku}\in U}\mathrm{totalBySku}(\mathrm{sku})
=\mathrm{grandTotal}.
\]

A test can scan `report.rows()`, sum `SkuTotal.cents` via `Math.addExact`, and compare against `grandTotalCents()`. If an optimization drops an SKU during merging, this law might still hold if grand total was computed with the same buggy loop; thus **combine multiple invariants**, not just one.

### 19.2. Law on First-Appearance Order

Collect SKUs in order of first encounter in input and compare against `SkuTotal` ordering in output. A test can use `LinkedHashSet` as an auxiliary oracle, while remembering that test and implementation using the same strategy could share the same blind spot; include hand-written expected cases too.

```java
import java.util.LinkedHashSet;
import java.util.List;

static List<String> expectedFirstSeen(
    List<OrderReportExample.Line> lines
) {
    LinkedHashSet<String> keys = new LinkedHashSet<>();
    for (OrderReportExample.Line line : lines) {
        keys.add(line.sku());
    }
    return List.copyOf(keys);
}
```

If the contract changes to **sorted by SKU** or **unspecified order**, update this law accordingly. Never optimize away ordering and then rewrite tests to erase the contract.

### 19.3. Metamorphic Property: Splitting One Line into Two Same-SKU Lines

If a line has `quantity = q1 + q2` with `q1 > 0`, `q2 > 0`, replacing it with **two adjacent lines having the same SKU and unit price** must not alter SKU totals, grand total, or first-appearance order:

```java
import java.util.List;

var one = List.of(
    new OrderReportExample.Line("A", 200L, 5),
    new OrderReportExample.Line("B", 100L, 1)
);

var split = List.of(
    new OrderReportExample.Line("A", 200L, 2),
    new OrderReportExample.Line("A", 200L, 3),
    new OrderReportExample.Line("B", 100L, 1)
);

if (!OrderReportExample.optimized(one).equals(
      OrderReportExample.optimized(split))) {
    throw new AssertionError("Split changed total");
}
```

Preconditions: same SKU, same unit price, positive quantities, no overflow; and both lines sit at the same position relative to other SKUs to preserve first appearance. This is a stronger **domain property** than random single comparisons.

### 19.4. Input Permutations Can Change Output Order Without Changing Totals

If two lines for SKUs A and B swap their first positions, per-SKU totals stay identical while **output order changes** per contract. Thus do not assert `Report.equals` is invariant under all permutations. Only order-independent properties, such as the map of SKU totals and grand total, should be asserted invariant.

This shows how tests help reason accurately about **a law's valid scope** instead of assuming everything in functional programming commutes.

### 19.5. Effect-Trace Testing When Optimizing I/O Pipelines

If optimizations involve repositories, HTTP, caches, or notifiers, add **spies/fakes** checking call counts, ordering, retries, failures, timeouts, and side effects. Differential tests comparing only final values **do not ensure** two implementations have equivalent I/O counts or error behaviors.

## 20. JMH Benchmarks: Verifying Gains Under Controlled Conditions

Only after the problem and contract are clear, use benchmarks to test hypotheses. On the JVM, **JMH** handles warm-ups, repeated measurements, forks, and defeats optimizations that invalidate naive timings.

### 20.1. Benchmark Skeleton for Both Implementations

Place `OrderReportBenchmark.java` in a benchmark module with **JMH** dependencies, in **the same package** as `OrderReportExample` from Section 12. This is an integration template; **it does not run with only the Java standard library**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 3)
@Measurement(iterations = 5)
@Fork(2)
public class OrderReportBenchmark {
    @Param({"100", "2000"})
    public int size;

    @Param({"10", "500"})
    public int skuVariety;

    private List<OrderReportExample.Line> input;

    @Setup(Level.Trial)
    public void setUp() {
        Random random = new Random(123456L);
        List<OrderReportExample.Line> local =
            new ArrayList<>(size);

        for (int i = 0; i < size; i++) {
            local.add(new OrderReportExample.Line(
                "SKU-" + random.nextInt(skuVariety),
                random.nextInt(10_000),
                1 + random.nextInt(5)
            ));
        }

        input = List.copyOf(local);
    }

    @Benchmark
    public Object baseline() {
        return OrderReportExample.baseline(input);
    }

    @Benchmark
    public Object optimized() {
        return OrderReportExample.optimized(input);
    }
}
```

Both benchmark methods return `Object` solely to **avoid exposing package-private nested record types to JMH-generated harness code in another package**; each call still returns a full `OrderReportExample.Report`. JMH consumes the return value per harness rules, curbing some forms of **dead-code elimination**. Datasets are built outside measurement via `@Setup`, focusing the benchmark on the aggregation function. Results vary as size, SKU variety, and JDK change.

### 20.2. What to Record When Publishing Results

- JDK and JMH versions, OS, CPU, heap/GC.
- `size` and `skuVariety` values, SKU and quantity distributions.
- Fork count, warm-up, measurement counts, thread count.
- Mode: average time, throughput, sample time, or single-shot.
- Allocation B/op / GC profiler outputs if part of the hypothesis.
- System load state and cross-run variance.

JMH measures **local functions**; it does not predict whole-system p99 involving databases, networks, connection pools, and deadlines. If the goal is lowering API p99, add representative **load tests, tracing, and production metrics**.

### 20.3. Never Turn "Estimated" Numbers into Measured Results

A table claiming "baseline 12 ms, optimized 2 ms" **has zero validity** if not genuinely run in a described environment. From \(O(nu)\) vs \(O(n+u)\) analysis, you can predict **trend direction** as SKU variety rises, never fabricate a concrete speedup figure.

### 20.4. Measure Identical Semantics

Compared runs must share:

- Identical valid input sets.
- Identical output ordering, values, and mutability.
- Identical overflow and error contracts.
- Identical cache states (hit/miss), warm-up, and setup costs.
- Identical snapshot/history retention if measuring memory.

If one variant drops validation/defensive copying while the other cannot, the benchmark compares **two different contracts**. Never use such numbers to replace a safe implementation with an unsafe fast one.

## 21. Turning Optimization into a Verifiable, Reversible Process

A strong process does not merely make code faster; it clearly documents **why to change, what changes are allowed, how to verify, and when to roll back**.

### 21.1. Seven Recommended Steps

1. **Identify the real problem.** E.g. endpoint p99 exceeds target, batch exceeds memory budget, or B/op drives excessive GC.
2. **Lock down the data contract.** State valid inputs, ordering, duplicates, missing/errors, overflow, immutability, consistency, and side effects.
3. **Measure baseline.** Use appropriate profiling/tracing/JMH/load tests; keep inputs and environment representative.
4. **Write a narrow optimization hypothesis.** "Function scans \(n\) lines per SKU; using a local `LinkedHashMap` cuts passes while preserving first-seen order."
5. **Make a small group of changes.** Avoid altering algorithm, arithmetic, caching, concurrency, and error handling all at once; isolating bugs becomes hard.
6. **Verify semantics first, re-measure second.** Unit, differential, property/contract tests must pass before comparing speed, memory, and operational impacts.
7. **Keep or revert against preset criteria.** If gains do not justify complexity or hurt p99/accuracy, roll back or pick a simpler solution.

### 21.2. Template for Recording an Optimization

```text
Name: Shorten per-SKU aggregation time

Problem:
  Large reports re-scan the entire list for every SKU.

Contract that must not change:
  - SKU order = first-appearance order.
  - Duplicates merged, never dropped.
  - long cents + Math.addExact/Math.multiplyExact.
  - Unmodifiable snapshot output.
  - Input unmutated; no I/O.

Hypothesis:
  Baseline O(n*u); local LinkedHashMap expected O(n+u).

Verification:
  - Golden cases, empty, duplicates, overflow.
  - Differential/property tests across multiple distributions.
  - JMH: size, skuVariety, B/op, latency/op.
  - Endpoint load test if goal is end-to-end.

Risks:
  Hashing/GC, peak memory, upstream consistency unaddressed.

Decision:
  Keep if measurements show gains on target workload
  with no semantic or critical resource regressions.
```

Explicitly listing *what must not change* lets code reviewers audit the optimization without guessing intent from diffs.

### 21.3. Are Feature Flags / Canaries Needed?

For changes inside a small pure helper with strong tests, deployment can be straightforward. For system-wide caches, new scheduling, timeout policies, or structures handling millions of requests, a **canary/feature flag** lets you monitor error rates, p95/p99, and memory on real traffic, rolling back on discrepancies.

However, maintaining **two active implementations long-term** increases complexity. Feature flags do not replace tests; plan to retire the old branch once correctness and performance are confirmed.

### 21.4. Document Trade-Offs

A change can:

- Lower CPU while raising live heap.
- Lower average latency while worsening p99 on cache misses.
- Preserve values while changing callback/exception ordering.
- Boost throughput while raising database load.
- Lower allocations while creating hard-to-manage ownership.

Never report solely "X% faster" while ignoring other metrics. If a change makes it harder for teammates to explain failure behavior, that is also a real cost to recognize.

## 22. Decision Matrix: What to Optimize First, Which Contract to Keep?

| Symptom | Investigation/Optimization Direction to Try | Contract Properties to Re-Check |
| --- | --- | --- |
| Copying full list after every append | Local mutable buffer then single freeze | Output remains unmodifiable snapshot |
| Scanning list repeatedly to group | Single merge pass via `LinkedHashMap`/proper collector | First-seen order, duplicates, overflow |
| Heavy boxing allocations | Primitive arrays/`LongStream` or accumulators | Precision, overflow, mutability |
| Unneeded I/O sources called | Lazy fallback, split dependent steps | I/O count, missing/errors, priority order |
| Repeated calculations on same input | Memoization/cache with complete keys | Stale data, invalidation, error caching |
| Read-heavy/write-rare snapshot | Copy-on-write or atomic snapshot publication | Deep immutability, visibility, versioning |
| Write-heavy, frequent updates | Owned mutable state, partitioning/batching | Concurrency, lost updates, transactions |
| Independent tasks running sequentially | Launch independently, combine via proper futures/collectors | Order, errors, cancellation, resources, idempotency |
| Multi-stage Stream pipeline | Verified fusion/loop/collector | Exceptions, laziness, nulls, encounter order |
| Huge data causing OOM | Streaming/batching/online aggregation | Completeness, resource closing, partial failure |
| High p99 from downstream | Tracing, concurrency caps, timeout/retry policies | Errors, availability, overload prevention, idempotency |
| Decimal value discrepancies | Proper numeric types/rounding and merge order | Exactness, scale, money, evaluation order |
| GC rising when retaining many versions | Bound cache/history, structural sharing | Valid old snapshots, ownership, eviction |

**Practical decision flow:**

```text
Measured bottleneck exists?
     |
     +-- No --> do not optimize on intuition;
     |          define workload, observe metrics.
     |
     +-- Yes
          |
          v
     Contract clearly specified?
          |
          +-- No --> clarify order/duplicates/errors/
          |          nulls/immutability/precision.
          |
          +-- Yes
               |
               v
          Local pure-core optimization possible?
               |
               +-- Yes --> prefer narrow optimization,
               |           differential tests.
               |
               +-- No --> design dedicated I/O,
                            caching, concurrency,
                            lifecycle, and rollback.
               |
               v
          Semantics checks PASS?
               |
               +-- No --> fix or roll back.
               |
               +-- Yes
                    |
                    v
               Re-measure helps target workload?
                    |
                    +-- No --> keep understandable version.
                    |
                    +-- Yes --> weigh operational,
                               maintenance, and rollout costs.
```

### 22.1. When to Choose Understandable Code Over Complex Optimizations?

If a function runs a few times a day on dozens of elements, a short, semantically accurate, easily tested Stream beats multi-tier caching. If an hourly batch of millions of rows hits OOM, a local mutable accumulator or streaming aggregation may justify extra code.

There is no dogma to "always use Streams" or "always use loops". The clearest implementation **meeting SLAs and resource budgets** is usually right; add complexity only for real gains paired with correctness proof.

## 23. Misconceptions When Optimizing Functional-Style Programs

| Misconception / Anti-Pattern | Correct Understanding |
| --- | --- |
| "Matching output on one input proves equivalent refactor." | Must check valid domain, errors, order, duplicates, aliasing, side effects, concurrency. |
| "Fewer Java lines means faster." | Code brevity proves neither complexity order nor resource usage. |
| "`Stream` is always slower than loops." | Depends on workload, pipeline, JIT, allocation, and operations; measure. |
| "`Stream` is always faster due to internal optimizations." | Also false; overhead, boxing, and traversal can differ. |
| "Moving `map` before `filter` is always valid." | Can alter types, exceptions, effect order, and values unless proved. |
| "`peek` must run for every element." | Streams are lazy; some terminal ops skip unnecessary traversal/callbacks. |
| "`distinct` only cuts cost without changing data." | It alters element multiplicity, changing business semantics if duplicates matter. |
| "`HashMap` preserves order like small test datasets." | No encounter-order guarantee; use `LinkedHashMap`/List when order matters. |
| "`Map.copyOf` keeps insertion order." | Unmodifiable does not mean ordered. |
| "`final` or records mean deeply immutable data." | Child objects/arrays can still be mutable; manage ownership/defensive copies. |
| "`Collections.unmodifiableList` creates a snapshot." | It can be a live view over a mutable source. |
| "`List.copyOf` always makes a new copy." | JDK may reuse suitable unmodifiable collections; never rely on identity. |
| "`Stream.toList` and `List.copyOf` treat `null` identically." | `List.copyOf` rejects null elements; `Stream.toList` permits them. |
| "Replacing `Math.addExact` with `+` doesn't affect valid values." | Can erase overflow-reporting contracts. |
| "`double` addition is associative so parallel stays bit-for-bit." | Rounding makes order/grouping alter results. |
| "`reduce` identity is just an arbitrary starting value." | Identity must be the true unit of the merge operator for valid reduction. |
| "`parallelStream()` automatically makes all mutable updates safe." | No; shared mutation needs proper synchronization/Collectors. |
| "Any `Function` callback is a pure function." | Callbacks can read/write external state and throw errors. |
| "Caching a function by a few parameters is always right." | Keys must capture all output-affecting data or use clear invalidation. |
| "Larger caches are always faster." | Raises memory/GC, staleness, and contention; hit rates must be measured. |
| "Catching all errors and returning empty improves stability." | Masks infrastructure failures and breaks missing/error contracts. |
| "Lazy Streams always save resources." | Sources can hold files/cursors/connections longer under wrong lifecycles. |
| "`CompletableFuture` guarantees truly non-blocking I/O." | Workers still block if underlying APIs block. |
| "Async/parallel always beats sequential." | Schedulers, queues, contention, and downstream limits can raise latency. |
| "Eliminating all mutation is always best." | Controlled local mutation can keep immutable outputs with far less copying. |
| "Persistent structures allocate nothing." | New nodes/paths still allocate and versions retain memory. |
| "Microbenchmark gains imply endpoint p99 gains." | End-to-end also involves network, DB, locks, GC, and mixed workloads. |
| "One `System.nanoTime` run proves speed." | JVM needs warm-up/forks/repeated runs and representative benchmarks. |
| "If tests run faster, correctness tests aren't needed anymore." | Speed proves neither values, errors, nor side effects; verify semantics first. |
| "Optimizations need no rollback since only internals changed." | Caching, concurrency, and error order can regress production; monitor and support rollback when risky. |

## 24. Practice Exercises with Solutions

### Exercise 1 — Does an Optimization Preserve the Contract?

An API takes `List<String> events` and returns the same history normalized to uppercase/lowercase. Someone suggests using `HashSet` to drop duplicates and save memory.

**Question:** if two identical events occur consecutively, is this suggestion valid?

**Answer:** **no** if the contract is the full event history. `HashSet` alters multiplicity and promises no ordering. Valid only if the contract is explicitly **an unordered set of unique events**; even then, it is an intentional semantics change, not a neutral refactor.

### Exercise 2 — Distinguishing Views and Snapshots

```java
List<String> input = new ArrayList<>(List.of("A"));
List<String> a = Collections.unmodifiableList(input);
List<String> b = List.copyOf(input);

input.add("B");
```

**Question:** what do `a` and `b` contain afterward?

**Answer:** `a` contains `[A,B]` because the wrapper views the backing list. `b` contains `[A]` as a structural snapshot. Both prevent mutation through their returned references, yet only `b` ignores subsequent mutations to the mutable source.

### Exercise 3 — Is the `map/filter` Optimization Still Right?

Version A parses all Strings with `Integer.parseInt` then filters positive numbers. Version B filters strings with a digit regex before parsing.

**Question:** are they equivalent on input `["3", "bad"]`?

**Answer:** no. A throws `NumberFormatException` on `"bad"`, while B drops the bad element before parsing and succeeds. Turning **invalid input** into **skipped data** alters the error contract. Changing this requires explicit domain policy and separate tests.

### Exercise 4 — Why Can `findAny` Not Always Replace `findFirst`?

```java
List<Integer> items = List.of(10, 20, 30);
```

**Question:** the API promises the first value in encounter order. Can we switch to `parallelStream().findAny()` for speed?

**Answer:** no, because `findAny` may pick any matching element. If "first" is contracted, keep `findFirst` or design an equivalent search. Use `findAny` only when business logic truly does not care which candidate returns.

### Exercise 5 — Non-Associative Merge Operation

```java
List<Integer> values = List.of(1, 2, 3, 4);
int total = values.parallelStream()
    .reduce(0, (a, b) -> a - b);
```

**Question:** why can we not assume `total == -10`?

**Answer:** subtraction is not associative. Parallel reduction splits/merges partitions differently from sequential folding, altering the value. Avoid this pattern if contracts require sequential subtraction in encounter order.

### Exercise 6 — Additive Identity

```java
long total = List.of(2L, 3L)
    .parallelStream()
    .reduce(10L, Long::sum);
```

**Question:** is identity `10L` valid?

**Answer:** no. For addition, identity is `0`, since \(a+0=0+a=a\). `10` corrupts the meaning of "sum of elements", especially as parallel reduction seeds multiple sub-accumulators. Use `reduce(0L, Long::sum)` if overflow checks are unnecessary, or `Math::addExact` if data and contracts fit.

### Exercise 7 — Overflow Is Part of the Contract

```java
long amount = Math.multiplyExact(unitCents, (long) quantity);
```

**Question:** does an optimization replacing `Math.multiplyExact` with `unitCents * quantity` remain equivalent on all valid inputs?

**Answer:** no, unless the domain guarantees the product fits in `long`. Two non-negative numbers can still overflow when multiplied; Java `*` silently wraps on overflow, whereas `Math.multiplyExact` throws `ArithmeticException`. To optimize, prove value bounds beforehand or keep the check.

### Exercise 8 — Associativity of `double`

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;
```

**Question:** compare `(a+b)+c` and `a+(b+c)`.

**Answer:** usually `1.0` vs `0.0` under Java `double` rounding. Hence parallel reduction or changed addition order can alter outcomes. Clarify whether business rules require exactness or allow bounded error tolerance.

### Exercise 9 — Recognizing Complexity

Version A has \(n\) lines and \(u\) SKUs, scanning all \(n\) lines per SKU. Version B uses a local `LinkedHashMap` to aggregate each line once.

**Question:** what are the time complexities in standard models?

**Answer:** A is roughly \(O(nu)\); B is expected roughly \(O(n+u)\) assuming expected near-\(O(1)\) hash-map ops, excluding String hashing cost. If \(u\) approaches \(n\), A becomes \(O(n^2)\). Still benchmark to confirm real differences while preserving order/overflow.

### Exercise 10 — Preserving Order When Grouping

Input SKUs: `["B", "A", "B", "C"]`. Output contract requires first-appearance order.

**Question:** which Java structure should group by key while preserving order?

**Answer:** `LinkedHashMap` with insertion-order iteration. Updating existing keys via `merge` in default insertion-order mode keeps first-appearance order. `HashMap` offers no such guarantee. You could also collect results into a `List` ordered by an auxiliary oracle while controlling cost.

### Exercise 11 — When Does Local Mutation Still Fit FP?

A function takes `List<String>`, creates a new `ArrayList`, appends normalized names, and returns `List.copyOf(buffer)`. It does not mutate input, expose the buffer outside scope, or read external state.

**Question:** can it be treated as a pure transformation in public behavior?

**Answer:** yes, assuming input remains stable during the call, callbacks are effect-free, and output depends strictly on inputs. Mutation is an isolated implementation detail. Conversely, returning the mutable buffer or mutating input leaks changes externally.

### Exercise 12 — Cache Key Missing Data

```java
long price(String sku) {
    return cache.computeIfAbsent(sku, this::readCurrentPrice);
}
```

**Question:** why is this unsafe if prices change by catalog version?

**Answer:** the same SKU can have different prices in different versions, so keying solely by SKU omits inputs determining the result. Key by SKU + version/snapshot, or use contract-backed invalidation, bounded capacity, and policy-defined staleness handling. Never put non-idempotent effects in mapping functions.

### Exercise 13 — Caching Not-Found States

A repository fails with a timeout; code catches the error and caches `Optional.empty()` for 24 hours.

**Question:** which contract was broken?

**Answer:** it turned **a failed query** into **a successful query finding nothing**. Subsequent calls cannot distinguish infrastructure failures from missing data. Negative caching should apply only to **not found after a successful query**, with an appropriate TTL/policy.

### Exercise 14 — Why Is `parallelStream().forEach(shared::add)` Wrong?

```java
List<Integer> shared = new ArrayList<>();
numbers.parallelStream().forEach(shared::add);
```

**Answer:** `ArrayList` does not allow multiple threads to write into one instance safely. Elements may be lost or errors thrown. Use pure value-producing transformations/proper Collectors to gather outputs, or a concurrent structure with explicit ordering and error rules. Never merely add `synchronized` while ignoring contention and semantics.

### Exercise 15 — Testing Laziness of `peek`

```java
long count = List.of("A", "B", "C")
    .stream()
    .peek(System.out::println)
    .count();
```

**Question:** is the program required to print all of A, B, C?

**Answer:** no. `count` can read size directly from the source without traversing elements when the pipeline permits, so `peek` callbacks need not run. Business side effects belong in explicit orchestration paths, not relying on mapper/peek invocation counts.

### Exercise 16 — Testing Algorithm Changes

Two functions `baseline(input)` and `optimized(input)` both return `Report`. Is testing one input with two lines and two distinct SKUs sufficient?

**Answer:** no. At minimum test: empty input, duplicate SKUs, single SKU, first-appearance order, boundary valid prices/quantities, overflow, unmutated input, unmodifiable output, invalid values, and seeded randomized inputs for comparison. Combine differential tests with property tests and data-law reasoning.

### Exercise 17 — Writing a Metamorphic Test

A line `("A", 100 cents, quantity=5)` is replaced by two adjacent lines `("A",100,2)` and `("A",100,3)`.

**Question:** under the SKU aggregation contract, should the result change?

**Answer:** no, provided no overflow occurs and quantities are valid. Total for SKU A remains 500 cents, grand total stays identical, and first-appearance order remains identical. This input–output relation supports testing without manually computing every expected result.

### Exercise 18 — Optimizing I/O Must Not Leak Resources

A method wants to avoid reading an entire file and returns `Files.lines(path)` directly to callers. What is the problem?

**Answer:** lazy Streams hold closeable resources; the contract must define **who owns and closes the Stream**. If the method closes the file before returning, the Stream becomes invalid; if unclosed and the caller forgets, resources leak. A safe option for counting is computing `count()` inside `try-with-resources` and returning `long`.

### Exercise 19 — Throughput vs. p99 Trade-Off

After adding a cache, throughput rises yet p99 spikes badly on every cache miss due to a global lock. Should we declare the optimization a success?

**Answer:** depends on **stated goals**. For an API with strict p99 SLAs, the change may fail requirements despite higher throughput. Measure hit/miss behavior, contention, memory, GC, and representative loads; adjust caching/locking or roll back if criteria fail.

### Exercise 20 — Planning Optimization Instead of Patching Immediately

A report over millions of transactions shows memory spikes and long runtime. The team considers replacing Streams with loops and adding a cache.

**Suggested answer:**

1. Specify valid inputs, outputs, ordering, duplicates, overflow, and error rules.
2. Profile to identify whether memory spikes stem from intermediate lists, caches, or data sources.
3. Write baseline tests and differential/property tests.
4. Try **one** simple change: local mutable accumulator + single freeze if only the final report is needed.
5. Measure allocation B/op, peak heap, throughput, and p99 on representative data.
6. Consider caching only if there are **repeated computations on stable keys** plus invalidation/lifetime plans.
7. Keep or roll back based on contracts and target metrics; document trade-offs for maintainability.

### Exercise 21 — Checking Kinds of "Equivalence"

Two functions both return `Optional["vi"]`. Function A hits the database only on cache miss; Function B always hits the database to "refresh" and returns the same value.

**Question:** can we conclude the two functions are equivalent?

**Answer:** only if the contract intentionally **does not care** about I/O count, side effects, errors, and read timing. In real apps, extra database calls shift latency, load, and failure paths; outputs may even diverge when external data changes. At one concrete input they match by value, yet are not observationally equivalent.

### Exercise 22 — Data Contract or Algorithm Optimization?

`List.copyOf(source)` currently rejects `null` elements. A new version swaps it for `source.stream().toList()` because a benchmark shows it is faster.

**Question:** what must be checked before accepting the change?

**Answer:** `Stream.toList()` permits nulls, whereas `List.copyOf` throws `NullPointerException` if the source has a null element. If the contract requires rejecting invalid data, the change **broke the contract**. Keep explicit validation or prove via invariants that nulls cannot occur, while verifying mutability, order, and side effects.

## 25. Checklist Before Accepting an Optimization

### 25.1. Data Contract

1. **Are valid inputs defined?** Can `null`, negative values, duplicates, arbitrary order, or unvalidated records appear?
2. **Are output values compared deeply enough?** Not just grand totals, but group lists, order, multiplicity, and metadata.
3. **Is ordering part of the contract?** If so, avoid structures without guaranteed iteration order or `findAny` instead of `findFirst`.
4. **Does multiplicity matter?** Never use `distinct`/`Set` if duplicates must be kept or merged by specific rules.
5. **Are missing and failure distinguished?** Never turn database timeouts, auth errors, or schema mismatches into `Optional.empty()`.
6. **Do exceptions preserve policy?** Overflow, invalid arguments, missing resources, and I/O errors must not be silently swallowed.
7. **Are arithmetic rules clear?** `long`, `BigDecimal`, and `double` differ in precision, scale, overflow, and rounding.
8. **Did nullability change?** `List.copyOf`, `Stream.toList`, and collectors handle nulls differently.
9. **Do outputs preserve mutability/ownership?** Snapshots differ from views; `final` differs from deep immutability.
10. **Are side effects preserved?** Optimizations must not arbitrarily alter I/O counts, order, retries, or mandatory effects.

### 25.2. Correctness in Functional Programming and Concurrency

11. **Are callbacks pure/total on the required domain?** Swap `map`/`filter`/`reduce` only after verifying values and exceptions.
12. **Do merges obey identity/associativity?** Especially when using parallel reduction.
13. **Are operations independent in both data and effects?** Two tasks with separate inputs can still mutate a shared resource.
14. **Are there shared mutable accumulators?** Avoid updating shared `ArrayList`/`HashMap` in parallel streams.
15. **Are there mutable aliases in input/output?** Check nested elements, arrays, and records.
16. **Are snapshot capture boundaries defined?** Clocks, catalog versions, and transaction sources need consistent contracts.
17. **Do CAS updaters/memoization callbacks have side effects?** Never put "once-only" effects in callbacks subject to retries or cache lifecycles.
18. **Can the optimized part live in a pure core?** Keep I/O and retry/timeout policies in the imperative shell.

### 25.3. Performance, Resources, and Operations

19. **Was the bottleneck measured before editing?** Use profilers, tracing, metrics, and realistic workload data.
20. **Is there a quantitative or complexity hypothesis?** E.g., \(O(nu)\) scan → expected \(O(n+u)\).
21. **Do benchmarks preserve the contract?** Baseline/candidate must match output mutability, error semantics, and test data.
22. **Were multiple dimensions measured?** Throughput, p95/p99, allocation, peak heap, GC, CPU, and I/O counts.
23. **Are cache/snapshot lifecycles addressed?** Eviction/TTL/history and retained memory matter greatly.
24. **Are resources properly closed?** Streams/files/cursors/connections need clear ownership.
25. **Are async and parallel bounded?** Executors, backpressure, I/O timeouts, and downstream caps do not appear automatically.
26. **Does the new code justify its complexity?** If gains are tiny, keeping the simple, clear version may be better.
27. **Is there a rollback/canary plan for risky changes?** Watch data/exceptions, latency, GC, and error rates after rollout.

### 25.4. Testing and Evidence

28. **Are there hand-written golden examples?** Empty, duplicates, ordering, nulls, overflow, and source errors.
29. **Are there differential tests?** Run identical inputs through baseline and candidate, comparing all outputs/exceptions per contract.
30. **Are there property/metamorphic tests?** E.g., group sums equal grand total, line splitting preserves totals, first-appearance order.
31. **Are aliasing and immutability tested?** Mutating input post-call must not alter snapshot; callers cannot mutate forbidden outputs.
32. **Are side-effect traces tested?** Spies/fakes checking I/O counts, order, retries, not just return values.
33. **Are concurrency and resources tested at the right layer?** Unit tests for core, integration tests for adapters, load tests for end-to-end bottlenecks.
34. **Are benchmark results reproducible?** Record JDK, CPU, JVM flags, dataset, warm-up, forks, and environment.
35. **Are proofs free from exaggeration?** Differential tests add evidence; they do not substitute completely for reasoning across all valid inputs.

## 26. Summary of Design Thinking

When considering an optimization, ask three questions in exact order:

**First, "What must not change?"** State the data contract: values, ordering, duplicates, errors, precision, ownership, snapshots, and side effects. In FP, separating immutable data and pure functions makes this answer clear.

**Second, "Where is the real cost?"** A loop copying everything on every append creates quadratic cost; a cache cuts CPU yet raises live memory; a lazy Stream trims buffers yet holds connections longer; a parallel reduction boosts throughput yet can break ordering or errors. Identify the **real workload** before optimizing.

**Third, "What evidence shows the change is worth keeping?"** Combine algorithmic and invariant reasoning with **differential/property tests**, JMH benchmarks, and end-to-end measurements when needed. Document risks and rollback paths. If an optimization is hard to reason about with unclear gains, the simpler version is usually worth keeping.

The destination is not a program with "zero allocations" or "zero mutable variables". The destination is a program **faithful to its contract, disciplined in resource consumption, and explainable under real runtime conditions**. With Java and functional thinking, keeping **a pure core, mutable state within clearly owned scopes, and immutable outputs at boundaries** builds a solid foundation for optimizing without losing reasonability.
