# Determinism and why stable return values are not enough for purity

A function is called twice with the same arguments and returns `42` both times. Can we conclude it is a **pure function**? **Not yet.** That function might silently write logs, increment a counter, send a message, mutate shared data, or read an external configuration that happened not to change. **A stable return value is only a clue, not sufficient proof of purity.**

In the **Purity** chapter of the **`FUNCTIONAL_PROGRAMMING`** module, we learn to distinguish **determinism**, **absence of observable side effects**, and **referential transparency**. This forms the foundation for reasoning about function composition, immutable data, memoization, the Stream API, testing, and Functor/Monad laws in later lessons.

This lesson uses Java 17 for illustration. Java permits I/O, mutable objects, exceptions, concurrency, and hidden data sources; therefore, purity is **a contract of the computation and its observable scope**, not a keyword that the compiler automatically attaches to a method.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain the difference between **"returning the same value"**, **"deterministic computation"**, and **"pure function"**.
- Identify explicit inputs, **hidden dependencies**, mutable state, and side effects a method may cause.
- Interpret **referential transparency**: within the chosen semantic scope, an expression can be replaced with its value without altering observable behavior.
- Recognize why methods using `System.currentTimeMillis()`, a shared `Random`, `System.getenv`, or `Locale.getDefault()` can be impure even if their output stays stable across several runs.
- Distinguish **updated local variables** from **mutated shared state**; understand the limits of `final`, `record`, and unmodifiable collections.
- Separate a **functional core** from an **imperative shell** so business logic is easy to test and effects have a clear place to live.
- Test both output values **and** observable effects; avoid confusing determinism, idempotency, caching, or thread-safety with purity.

## 2. Same result does not mean same behavior

Consider two methods:

```java
static int doublePure(int value) {
    return value * 2;
}

static int doubleAndPrint(int value) {
    System.out.println("Calculating: " + value);
    return value * 2;
}
```

With `value = 21`:

```java
System.out.println(doublePure(21));     // 42
System.out.println(doubleAndPrint(21)); // Prints log, then prints 42
```

The **return value** is `42` in both cases. Yet the two calls **do not have the same behavior**:

- `doublePure` only computes from `value` and returns the result.
- `doubleAndPrint` also performs **stdout I/O**, an observable effect.

If `doubleAndPrint(21)` is called ten times, ten log lines may appear. If the call is replaced with the constant `42`, those log lines vanish. Hence the second method is **not referentially transparent**, even though it returns the same number every time.

Another method makes this even clearer:

```java
import java.util.concurrent.atomic.AtomicInteger;

static final AtomicInteger COUNTER = new AtomicInteger();

static int alwaysFortyTwo() {
    COUNTER.incrementAndGet();
    return 42;
}
```

`alwaysFortyTwo()` **always returns `42`**, yet each call mutates `COUNTER`. Another part of the program can read `COUNTER.get()` and distinguish how many times the function was called. Stable output values are not enough to claim purity.

### 2.1. What does "observable" mean?

In application programming, an **observable effect** may include:

- Writing files, stdout/stderr, sending network requests, write queries, emitting events.
- Mutating global variables, object fields, or collections referenced elsewhere.
- Creating/consuming shared random state, updating a cache whose state is exposed.
- Reading environment, time, or external data that makes results depend on things absent from parameters.
- Causing observable changes in processing order, counters, events, or resource state.

Not all effects are "bad". Logging, saving orders, and sending emails are normal needs. The point is **never to call an effectful step a pure function merely because its return value looks stable**.

## 3. Three concepts to distinguish

| Concept | Core question | What does it NOT guarantee? |
| --- | --- | --- |
| **Stable output value** | In the observed trials, were the outputs identical? | Does not prove stability across all states/environments |
| **Determinism** | Given the same **complete input state** and execution rules, is the result/behavior determined? | A deterministic system can still mutate state or perform I/O |
| **Purity** | Is the output determined by explicitly modeled inputs and free of observable side effects? | Does not guarantee fast algorithms, termination, or low memory usage |

The key point is defining "**inputs**". For a mathematical function like `f(x) = x × 2`, `x` is all the information needed. For a method that reads a database or configuration, Java parameters do not necessarily contain all the information the result depends on.

A practical checklist for purity:

1. **Input dependence:** if the same **valid input values** are provided, does the computation always yield the same contract-defined result?
2. **No observable effects:** does calling the computation change anything outside its scope?
3. **No leaking mutable state altering semantics:** do the inputs or outputs depend on aliases that can be mutated later?
4. **Clear failure contract:** if it fails, are the cause and error path modeled as part of the contract rather than an unexpected environment dependency?

A concise model:

```text
Pure function (for a defined input domain and observation model)
    = Output depends only on modeled inputs
    + No observable side effects

Stable return value over a few runs
    ≠ Sufficient proof of purity
```

**Terminology note:** In computer science, "deterministic" can describe an entire state-transition process, not just a return value. For example, a state machine can be completely deterministic even though each transition mutates state. In this lesson, we always specify whether we are examining **output**, **state**, or **overall behavior**.

## 4. Referential transparency: does substitution change meaning?

**Referential transparency** is the ability to replace an expression with **the value it denotes**, in an appropriate context, without changing the observable behavior of the program.

With a pure function:

```java
static int square(int n) {
    return n * n;
}

int result = square(4) + square(4);
```

We can reason:

```text
square(4) + square(4)
        = 16 + 16
        = 32
```

No log line disappears, no counter changes, and no resource is skipped when replacing `square(4)` with `16`. This reasoning lets us compose and refactor expressions.

However, if `square` adds `System.out.println`, substitution drops the print effect. If `square` increments a counter, substitution changes the increment count. That is why equal final values **are not enough** to guarantee that substitution preserves meaning.

### 4.1. Decision diagram

```mermaid
flowchart TD
    A["A call returns a stable value"] --> B{"Depends on hidden state/environment?"}
    B -->|Yes| C["Not eligible to be treated as pure"]
    B -->|No| D{"Produces observable side effects?"}
    D -->|Yes| C
    D -->|No| E{"Do input/output data have stable value semantics?"}
    E -->|Unclear| F["Check aliasing, mutability, and contract"]
    E -->|Yes| G["Suitable candidate for purity"]
    F --> G
```

The diagram is a **design review workflow**, not an automated proof. Java details such as exceptions, object identity, and concurrency interactions mean "substitution without changing meaning" must always state the **observation scope** and **value domain**.

### 4.2. Do not use `==` as the definition of purity

A function can allocate a new value object:

```java
record Point(int x, int y) {}

static Point moved(Point point, int dx, int dy) {
    return new Point(point.x() + dx, point.y() + dy);
}

Point a = moved(new Point(1, 2), 3, 4);
Point b = moved(new Point(1, 2), 3, 4);

System.out.println(a.equals(b)); // true
System.out.println(a == b);      // false
```

Both results are **equivalent in value** under `record.equals`, even without sharing object identity. One should not declare a function impure solely because it allocates a new object. However, if the application relies on `System.identityHashCode`, identity locking, or mutable operations on shared objects, the observation scope must be analyzed more carefully.

In functional design, we prefer **value semantics** and avoid building business rules on the identity of newly allocated result objects.

## 5. Determinism does not exclude mutable state

A **state machine** can be completely deterministic: knowing the initial state and input event determines the next state. Yet a method executing the state machine can still mutate an object:

```java
final class Counter {
    private int value;

    int incrementAndGet() {
        value++;
        return value;
    }
}

Counter counter = new Counter();

System.out.println(counter.incrementAndGet()); // 1
System.out.println(counter.incrementAndGet()); // 2
```

There is no randomness. The program is completely predictable: starting from `value = 0`, two increments yield `1` then `2`. Yet `incrementAndGet()` **is not a pure function of its explicit parameters**: it depends on and updates `this.value`.

If we want to model the state transition in value style:

```java
record CounterState(int value) {}

static CounterState increment(CounterState current) {
    return new CounterState(
            Math.addExact(current.value(), 1)
    );
}
```

Given the same `CounterState(0)`, the function always returns a new `CounterState(1)` value without mutating `current`. State exists as **input and output data**, rather than living hidden inside a service object.

This is a foundational perspective when learning **State** as a composable model in functional programming: state transitions are still described, yet **updating the outside world** does not occur inside the computation function.

## 6. Hidden dependencies: why results look "temporarily stable"

A method can return the same value throughout a test session simply because its hidden dependencies have not yet changed.

### 6.1. Reading time

```java
import java.time.Instant;

static boolean isExpired(Instant deadline) {
    return !Instant.now().isBefore(deadline);
}
```

The `deadline` parameter stays constant, yet `Instant.now()` changes with real time. Two calls can fall on opposite sides of the expiration moment.

Extract time into an **explicit parameter**:

```java
static boolean isExpiredAt(
        Instant deadline,
        Instant currentTime
) {
    return !currentTime.isBefore(deadline);
}
```

Now the calculation can be reasoned about from `deadline` and `currentTime`. In the application shell, we read the clock once:

```java
Instant now = clock.instant(); // clock is a dependency supplied externally.
boolean expired = isExpiredAt(deadline, now);
```

`isExpiredAt` is the pure core; `clock.instant()` is the time-reading boundary. In tests, a fixed `Instant` can be supplied.

### 6.2. Reading configuration or environment variables

```java
static String endpointFor(String path) {
    return System.getenv("BASE_URL") + path;
}
```

Within a single process, `BASE_URL` may stay unchanged so the call appears deterministic. Yet the result depends on the **runtime environment**, not just `path`. Better to pass configuration as a value:

```java
static String endpointFor(String baseUrl, String path) {
    return baseUrl + path;
}
```

This example only illustrates explicit dependencies; real applications must also handle URL joining, character encoding, `/` slashes, valid schemes, and malicious input defense.

### 6.3. Default locale and timezone

```java
static String lowercaseImplicit(String input) {
    return input.toLowerCase(); // Relies on default Locale.
}
```

This operation can yield different results depending on the process default locale, especially for characters like `I`. Intentional approach:

```java
import java.util.Locale;

static String lowercaseForIdentifiers(String input) {
    return input.toLowerCase(Locale.ROOT);
}
```

`Locale.ROOT` fits language-neutral identifier processing. If the problem genuinely requires natural-language rules, **pass the business-appropriate Locale** rather than defaulting all text to ROOT.

Similarly, reading `ZoneId.systemDefault()` inside core business logic can make results depend on the host server. Pass a `ZoneId` or resolved timestamp if rules require a timezone.

### 6.4. Reading a database whose data happens not to change

```java
static int inventoryOf(String sku) {
    return repository.findQuantity(sku);
}
```

This is sketch code with an application-supplied `repository`. Even if a trial calls it ten times and gets `100` each time, the result still depends on the database, transaction, or network. The query might write nothing, yet it is an **external-world dependency** and can fail or change results.

To isolate a pure core:

```java
record Stock(int availableUnits) {}

static boolean canReserve(Stock stock, int requested) {
    return requested >= 0
            && stock.availableUnits() >= requested;
}
```

The repository fetches `Stock` at the boundary; `canReserve` only receives a **meaningful data snapshot** and returns a decision.

## 7. Randomness: a seed-deterministic sequence is still stateful

A `Random` created with a fixed seed generates a repeatable sequence under the appropriate contract:

```java
import java.util.Random;

Random random = new Random(12345L);

int first = random.nextInt(100);
int second = random.nextInt(100);
```

Yet `random.nextInt(100)` advances internal state inside `random`. The call has no explicit parameter reflecting **the entire generator state**, and call order affects the outcome. Therefore, `random.nextInt` on a shared object must not be called a "pure function" merely because the seed is fixed.

We can shift from "generating a random number" to "making a decision from an already-drawn value":

```java
static int chooseBucket(int randomValue, int bucketCount) {
    if (bucketCount <= 0) {
        throw new IllegalArgumentException("bucketCount must be positive");
    }

    return Math.floorMod(randomValue, bucketCount);
}
```

In the shell:

```java
int draw = random.nextInt();
int bucket = chooseBucket(draw, 5);
```

`chooseBucket` is a pure transformation of two values. The random source resides outside. If the entire process needs to be reproducible, generator state can be modeled as input/output data, while explicitly specifying the **generation algorithm**, seed, and corresponding version/contract.

**Note:** A fixed seed makes a sequence reproducible; it does not turn a PRNG into a cryptographically secure random source. Security requirements need an appropriate mechanism and threat model.

## 8. Why is "not modifying parameters" still not enough?

A method that never reassigns a parameter can still mutate the object that the parameter points to.

```java
import java.util.List;

static int countAndMark(List<String> items) {
    items.add("CHECKED");
    return items.size();
}
```

The method does not write `items = ...`, yet `items.add` alters a collection visible outside. That is a side effect.

Conversely, a pure computation:

```java
static int countLongNames(List<String> items) {
    return (int) items.stream()
            .filter(name -> name.length() >= 5)
            .count();
}
```

does not mutate `items`. However, to reason that the same input value gives a fixed result, **the list contents must be properly managed as an input value**. If another thread mutates the list concurrently, or if elements inside are mutable objects that get changed, the effective input is changing.

### 8.1. A final reference does not mean an immutable object

```java
final List<String> names = new java.util.ArrayList<>();
names.add("Lan"); // Valid: final only prevents reassigning 'names'.
```

`final` protects the **reference binding**, not the immutability of the object's contents.

### 8.2. A record is not deeply immutable automatically either

```java
record Group(List<String> names) {}

List<String> mutable = new java.util.ArrayList<>();
mutable.add("A");

Group group = new Group(mutable);

mutable.add("B");
System.out.println(group.names()); // [A, B]
```

A record prevents reassigning fields after construction, yet still holds a reference to the mutable list. A defensive constructor can be used:

```java
record ImmutableGroup(List<String> names) {
    ImmutableGroup {
        names = List.copyOf(names);
    }
}
```

`List.copyOf` creates an unmodifiable list at the container level; it **does not deep-copy mutable elements**. In this example with immutable `String`, it suffices to represent the group value stably.

### 8.3. Is the input a value or a mutable reference?

Consider:

```java
final class Box {
    int amount;
    Box(int amount) { this.amount = amount; }
}

static int doubled(Box box) {
    return box.amount * 2;
}

Box box = new Box(10);
System.out.println(doubled(box)); // 20

box.amount = 30;
System.out.println(doubled(box)); // 60
```

The caller passed **the same `box` reference**, yet **the state that reference points to changed**. This reminds us that "same parameter" by object identity is not "same input value" when an object is mutable.

When pure-function analysis is needed, use immutable value types or explicitly managed snapshots rather than relying on a reference whose contents can change between runs.

## 9. Do mutable local variables ruin purity?

Not every assignment is an **observable** side effect.

```java
static long sum(int[] input) {
    long total = 0L;

    for (int value : input) {
        total = Math.addExact(total, value);
    }

    return total;
}
```

`total` changes on each iteration, yet exists only within the call. If `input` is stable during execution, the function neither mutates `input` nor exposes `total` as a mutable reference. Under the standard value model, this is a pure computation over the array contents.

However, arrays remain mutable and could be altered from another thread. A method relying on an actual immutable snapshot is easier to reason about across concurrency boundaries.

Stream equivalent:

```java
static long sumStream(int[] input) {
    return java.util.Arrays.stream(input)
            .mapToLong(value -> value)
            .reduce(0L, Math::addExact);
}
```

Both can be **pure functions given stable input data**. A loop is no less pure simply because it updates a local variable.

### 9.1. Purity is an observation boundary, not a ban on all allocation

A function can create a temporary `ArrayList` to compute its result:

```java
static List<String> cleanedNames(List<String> source) {
    List<String> buffer = new java.util.ArrayList<>();

    for (String name : source) {
        buffer.add(name.strip());
    }

    return List.copyOf(buffer);
}
```

`buffer` never escapes the function; the result is published as an unmodifiable list of immutable `String` values. Using **encapsulated local mutation** can be an efficient implementation technique without changing the function's value semantics.

Do not confuse "never using `=` after declaration" with "having no observable side effects". Conversely, **having many lambdas in a method** does not guarantee purity if those lambdas access or mutate shared state.

## 10. Purity does not mean idempotence

A function/operation is **idempotent** when repeated execution yields an equivalent result or final state as executing it once, as defined by the contract.

String normalization example:

```java
import java.util.Locale;

static String normalize(String input) {
    return input.strip().toLowerCase(Locale.ROOT);
}

String x = "  JAVA  ";

System.out.println(normalize(x));            // java
System.out.println(normalize(normalize(x))); // java
```

We can verify:

\[
normalize(normalize(x)) = normalize(x)
\]

This is the **idempotence of normalization** within the specified data domain.

Yet an operation **with side effects** can also be idempotent with respect to final state:

```java
final class FlagStore {
    private boolean enabled;

    void enable() {
        enabled = true;
    }

    boolean isEnabled() {
        return enabled;
    }
}

FlagStore store = new FlagStore();

store.enable();
store.enable();

System.out.println(store.isEnabled()); // true
```

Calling `enable` twice leaves the same final state as calling it once, yet the method **mutated external state**. Therefore:

- **Idempotence** describes the relationship between one and multiple applications.
- **Purity** describes input dependence and observable side effects.
- The two properties can coexist, yet **do not imply each other**.

In HTTP or databases, an idempotent operation does not mean "side-effect-free". Writing the same state multiple times is still a write operation.

## 11. Purity does not mean thread-safety

A pure function over immutable data is usually easy to run in parallel because no mutable state is shared between calls. Yet **a thread-safe method is not automatically pure**:

```java
import java.util.concurrent.atomic.AtomicInteger;

final class SafeCounter {
    private final AtomicInteger counter = new AtomicInteger();

    int increment() {
        return counter.incrementAndGet();
    }
}
```

`AtomicInteger` supports atomic updates in this context, so incrementing the counter can be performed safely across multiple threads under its contract. Yet `increment` **has a side effect**, depends on current state, and is not a pure function.

Conversely, a pure computation can still be **unsuitable regarding resources**: overly deep recursion can cause `StackOverflowError`; allocating huge arrays can exhaust memory. Purity is not a promise that every input can be processed within finite resources.

### 11.1. The Stream API does not make callbacks pure automatically

```java
List<Integer> values = List.of(1, 2, 3);
AtomicInteger counter = new AtomicInteger();

List<Integer> output = values.parallelStream()
        .map(value -> {
            counter.incrementAndGet(); // Observable side effect.
            return value * 2;
        })
        .toList();
```

`output` may still be `[2, 4, 6]`. `AtomicInteger` makes the increment thread-safe, yet **the callback is impure**. Callback order can vary, and using the counter in business logic can make results depend on execution scheduling.

Pure version:

```java
List<Integer> output = values.parallelStream()
        .map(value -> value * 2)
        .toList();
```

If an element count is needed, compute it as **result data** via `count()` or an appropriate collector rather than relying on mapper side effects.

## 12. Memoization and caching: a case requiring subtle analysis

**Memoization** stores computation results to avoid recomputation:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class Squarer {
    private final ConcurrentMap<Integer, Long> cache =
            new ConcurrentHashMap<>();

    long square(int value) {
        return cache.computeIfAbsent(
                value,
                v -> (long) v * v
        );
    }
}
```

Here `cache` is updated internally, so under a strict reading of "never modify any memory", the implementation has mutation. However, if:

- The cache is not exposed externally.
- Keys and values are immutable values.
- The computation function and cache lookup policy do not alter the result.
- There are no other side effects, and the callback does not read external state.
- Concurrency is handled per contract.
- The published semantics is solely **the value of `square(value)`**.

then `square` can be regarded as **observationally pure** with respect to business values: replacing a call with the squared value does not change the business result.

The **observation scope** must be stated clearly. If the application can read cache miss counts, inspect cache size, or adjust policy based on cache state, those effects become observable. Moreover, latency, memory usage, and resource failure possibilities remain important operational properties, even when separated from the pure value model.

### 12.1. A cache does not turn an impure function into a pure one

```java
long nowCached(int key) {
    return cache.computeIfAbsent(
            key,
            ignored -> System.currentTimeMillis()
    );
}
```

This is a sketch using an application-managed `cache`. The result for a `key` can stay stable **after the first call** because the cache stores a timestamp. Yet that value depends on **the time of the first access**, a hidden input. The same `key` in two fresh sessions can yield different results. The cache merely **hides** the hidden dependency; it does not remove it.

Review tip: when you see memoization, ask **is the underlying function pure?**. Caching is only a semantically safe optimization strategy when it preserves the value contract and data lifecycle.

## 13. Exceptions and purity: specify the valid domain

Consider:

```java
static int inverseLike(int n) {
    if (n == 0) {
        throw new IllegalArgumentException("n must not be zero");
    }

    return 100 / n;
}
```

An extreme view might say "throwing any exception is impure". In practical Java design, **state the error model explicitly**:

- Over the domain `n != 0`, this is a deterministic computation without side effects.
- For `n == 0`, the method throws an exception predictable from the input; that differs fundamentally from I/O failures or unpredictable external state.
- In strict pure-function theory, exceptions and partial computations must be modeled carefully; one cannot assume every substitution remains valid in all Java contexts with exceptions.

When you want **errors to be data as well**, a result type can be returned:

```java
sealed interface DivisionResult
        permits DivisionSuccess, DivisionFailure {}

record DivisionSuccess(int value) implements DivisionResult {}

record DivisionFailure(String reason) implements DivisionResult {}

static DivisionResult divide(int numerator, int denominator) {
    if (denominator == 0) {
        return new DivisionFailure("DIVISION_BY_ZERO");
    }

    if (numerator == Integer.MIN_VALUE && denominator == -1) {
        return new DivisionFailure("INTEGER_OVERFLOW");
    }

    return new DivisionSuccess(numerator / denominator);
}
```

Now every case is modeled as a **value**, without relying on exceptions to describe missing-result branches. That helps composition and testing. Still, not every Java program needs `Result`; what matters is an **explicit error contract** and never silently turning infrastructure failures into fake success values.

## 14. Pure functions do not guarantee "the right answer"

A method can be pure yet violate business requirements:

```java
static long incorrectDiscount(long amountVnd) {
    return amountVnd / 100; // Always computes 1%, even if 10% was required.
}
```

It is deterministic, side-effect-free, and satisfies various arithmetic relations. Yet the result is still **wrong** against the specification if a `10%` discount was needed.

Therefore, separate three goals:

| Goal | Question |
| --- | --- |
| **Purity** | Does the logic depend on or mutate external state? |
| **Correctness** | Does the logic faithfully implement the business specification? |
| **Performance/resource safety** | Does the logic terminate and use acceptable resources? |

Purity makes correctness **easier to prove and test**; it does not replace business requirements, overflow handling, performance measurement, or data limits.

### 14.1. Deterministic overflow can still be wrong

```java
int total = Integer.MAX_VALUE + 1;
System.out.println(total); // -2147483648
```

Java `int` overflows according to deterministic rules. The result is not "random", yet if the business requires positive monetary amounts without wraparound, the program is still buggy.

A pure function can proactively use `Math.addExact`/`Math.multiplyExact` to detect overflow, or use a wider numeric model. This decision belongs to the **computation contract**, not a conclusion drawn from "whether the function is pure".

## 15. Designing functional core and imperative shell

An application always needs side effects somewhere: reading HTTP requests, fetching prices from a database, persisting orders, sending notifications, or reading the clock. A pragmatic design **pushes effects to a clear boundary**, while keeping data-driven decision logic in pure functions.

```mermaid
flowchart TD
    A["Request / DB / Clock / Config"] --> B["Imperative shell: read and validate"]
    B --> C["Immutable input values"]
    C --> D["Pure core: compute / decide"]
    D --> E["Immutable result values"]
    E --> F["Imperative shell: write DB / HTTP / log"]
```

Model:

```text
External data
     ↓
Adapter collects + validates
     ↓
PureFunction(validated inputs, explicit rules)
     ↓
Result value / description of commands to execute
     ↓
Adapter applies side effects and responds
```

### 15.1. Business example: calculating a price quote

Suppose we need to compute item totals and shipping. Requirements:

- Each line has `sku`, non-negative unit price in VND, and positive quantity.
- Sum line amounts and apply a discount percentage.
- Apply shipping fee if the **post-discount** total is below a threshold.
- Do not silently overflow `long`.
- Prices are validated and supplied by the server; clients do not decide checkout prices.

**Pure** parts:

1. Validate simple value invariants.
2. Compute line amounts.
3. Aggregate subtotal, discount, and shipping fee.
4. Return `Quote` as a value.

**Impure** parts:

1. Receive the HTTP request.
2. Query the current price catalog.
3. Read active policy/configuration.
4. Save the order, send emails, or log.
5. Read the time to determine date-based policies.

With this structure, given a fixed set of **locked prices and rules**, the quote function does not need to know when requests arrive or how many connections the database holds.

## 16. Complete Java 17 program: same value, different purity

Save the following as `PureFunctionBoundariesDemo.java`. The goal is to show three layers:

1. **Value data** validated in constructors.
2. **Pure core** returning `Quote`, without logging or querying the system.
3. **Imperative shell** calling the pure core and performing I/O/logging separately.

```java
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Consumer;

public class PureFunctionBoundariesDemo {

    public record Line(
            String sku,
            long unitPriceVnd,
            int quantity
    ) {
        public Line {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() ||
                    unitPriceVnd < 0L ||
                    quantity <= 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }
    }

    public record PricingPolicy(
            int discountPercent,
            long freeShippingAtVnd,
            long shippingFeeVnd
    ) {
        public PricingPolicy {
            if (discountPercent < 0 ||
                    discountPercent > 100 ||
                    freeShippingAtVnd < 0L ||
                    shippingFeeVnd < 0L) {
                throw new IllegalArgumentException("Invalid policy");
            }
        }
    }

    public record Quote(
            long subtotalVnd,
            long discountVnd,
            long shippingFeeVnd,
            long totalVnd
    ) {}

    // Pure core: no clock reads, no logging,
    // no DB writes, does not mutate source.
    public static Quote calculate(
            List<Line> source,
            PricingPolicy policy
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(policy, "policy");

        List<Line> lines = List.copyOf(source);

        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Empty cart");
        }

        long subtotal = lines.stream()
                .mapToLong(line -> Math.multiplyExact(
                        line.unitPriceVnd(),
                        line.quantity()
                ))
                .reduce(0L, Math::addExact);

        long discount = Math.multiplyExact(
                subtotal,
                policy.discountPercent()
        ) / 100L;

        long afterDiscount =
                Math.subtractExact(subtotal, discount);

        long shippingFee =
                afterDiscount >= policy.freeShippingAtVnd()
                        ? 0L
                        : policy.shippingFeeVnd();

        long total = Math.addExact(
                afterDiscount,
                shippingFee
        );

        return new Quote(
                subtotal,
                discount,
                shippingFee,
                total
        );
    }

    // Pure core: current timestamp is an explicit input.
    public static boolean validAt(
            Instant expiresAt,
            Instant checkedAt
    ) {
        Objects.requireNonNull(expiresAt, "expiresAt");
        Objects.requireNonNull(checkedAt, "checkedAt");
        return checkedAt.isBefore(expiresAt);
    }

    // Even though it returns the right Quote, this method has a side effect:
    // it invokes a Consumer that may log or perform I/O.
    public static Quote calculateAndAudit(
            List<Line> lines,
            PricingPolicy policy,
            Consumer<Quote> audit
    ) {
        Objects.requireNonNull(audit, "audit");
        Quote quote = calculate(lines, policy);
        audit.accept(quote);
        return quote;
    }

    // Strictly stable return value, yet still impure.
    static int stableButImpure(AtomicInteger counter) {
        counter.incrementAndGet();
        return 42;
    }

    public static void main(String[] args) {
        List<Line> cart = List.of(
                new Line("BOOK", 100_000L, 2),
                new Line("PEN", 40_000L, 1)
        );

        PricingPolicy policy =
                new PricingPolicy(10, 300_000L, 30_000L);

        Quote first = calculate(cart, policy);
        Quote second = calculate(cart, policy);

        System.out.println(first);
        // Quote[subtotalVnd=240000,
        //       discountVnd=24000,
        //       shippingFeeVnd=30000,
        //       totalVnd=246000]

        System.out.println(first.equals(second)); // true

        AtomicInteger calls = new AtomicInteger();

        System.out.println(stableButImpure(calls)); // 42
        System.out.println(stableButImpure(calls)); // 42
        System.out.println(calls.get());           // 2

        calculateAndAudit(
                cart,
                policy,
                quote -> System.out.println(
                        "AUDIT total=" + quote.totalVnd()
                )
        );

        Instant expiry =
                Instant.parse("2027-01-01T00:00:00Z");
        Instant checked =
                Instant.parse("2026-12-07T00:00:00Z");

        System.out.println(validAt(expiry, checked)); // true
    }
}
```

### 16.1. Reading the example across three semantic layers

| Component | Stable return value? | Observable effects? | Assessment |
| --- | --- | --- | --- |
| `calculate(cart, policy)` | Yes, for the same valid data | No, under the chosen value model | Pure core |
| `validAt(expiry, checked)` | Yes, because time is a parameter | No | Pure core |
| `stableButImpure(calls)` | Always returns 42 | Yes, increments counter | Impure |
| `calculateAndAudit(..., audit)` | Quote still matches `calculate` when audit succeeds | Yes, invokes audit callback | Impure if callback causes effects |
| `main` | Not treated as a pure computation | Yes, prints to stdout | Imperative shell |

Calling `calculateAndAudit` clearly separates **computing the result** from **performing the audit**. `calculate` does not need to know what stdout or a database is, while the application shell can decide where to log.

**Example limitations:** The program demonstrates integer-VND discounts, does not handle taxes/refunds, forbids empty carts, and does not verify that prices came from a trusted catalog. `Math.multiplyExact` can throw `ArithmeticException` if `subtotal × discountPercent` exceeds `long` even when the final total fits in `long`; a real financial system needs a fully designed monetary model, rounding rules, and arithmetic error handling.

### 16.2. Snapshot does not guarantee safety if the source mutates concurrently

`List.copyOf(source)` puts the list into a container-unmodifiable structure, yet if another thread modifies `source` **while the snapshot is being created**, there is no guarantee the copy is an atomic transaction. With shared mutable sources, the application must manage ownership, synchronization, or acquire a consistent snapshot before calling the core.

In the example, `Line` and `PricingPolicy` contain only `String`/primitives, so there are no hidden mutable components inside the records. For records containing `List<MutableItem>` or `byte[]`, deeper defense is needed.

## 17. Testing: returning the same value twice is not a proof of purity

Common test:

```java
int a = stableButImpure(counter);
int b = stableButImpure(counter);

assertEquals(a, b); // Pass!
```

This test **is correct about the return value**, yet cannot conclude the method is pure. If `counter` changes, the test fails to detect the side effect.

Combine at least three kinds of checks:

1. **Value:** the result matches expected and satisfies business invariants.
2. **Inputs/related objects:** the method does not mutate data it does not own.
3. **Effect boundaries:** the pure core does not log, write to DB, read the clock, or call unintended adapters.

### 17.1. JUnit 5: testing the pure core directly

The snippet below uses the nested public types in `PureFunctionBoundariesDemo`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

class PureFunctionBoundariesDemoTest {

    private final List<PureFunctionBoundariesDemo.Line> cart =
            List.of(
                    new PureFunctionBoundariesDemo.Line(
                            "BOOK", 100_000L, 2
                    ),
                    new PureFunctionBoundariesDemo.Line(
                            "PEN", 40_000L, 1
                    )
            );

    private final PureFunctionBoundariesDemo.PricingPolicy policy =
            new PureFunctionBoundariesDemo.PricingPolicy(
                    10, 300_000L, 30_000L
            );

    @Test
    void sameValuesProduceSameQuote() {
        var first = PureFunctionBoundariesDemo.calculate(
                cart, policy
        );

        var second = PureFunctionBoundariesDemo.calculate(
                cart, policy
        );

        assertEquals(first, second);
        assertEquals(246_000L, first.totalVnd());
    }

    @Test
    void calculationDoesNotMutateSourceList() {
        List<PureFunctionBoundariesDemo.Line> source =
                new java.util.ArrayList<>(cart);

        List<PureFunctionBoundariesDemo.Line> before =
                List.copyOf(source);

        PureFunctionBoundariesDemo.calculate(source, policy);

        assertEquals(before, source);
    }

    @Test
    void stableReturnDoesNotImplyPurity() {
        AtomicInteger counter = new AtomicInteger();

        int first = PureFunctionBoundariesDemo
                .stableButImpure(counter);

        int second = PureFunctionBoundariesDemo
                .stableButImpure(counter);

        assertEquals(first, second);
        assertEquals(42, first);
        assertEquals(2, counter.get()); // Side effect occurred.
    }

    @Test
    void auditIsOutsidePureCalculation() {
        List<PureFunctionBoundariesDemo.Quote> audit =
                new java.util.ArrayList<>();

        var expected = PureFunctionBoundariesDemo.calculate(
                cart, policy
        );

        assertTrue(audit.isEmpty());

        var actual = PureFunctionBoundariesDemo.calculateAndAudit(
                cart, policy, audit::add
        );

        assertEquals(expected, actual);
        assertEquals(List.of(expected), audit);
    }
}
```

These tests verify contracts for **values**, **non-mutation of inputs**, and **side effects isolated in the audit callback**. They still are not a formal proof that the implementation never reads a global variable. Therefore, **dependency inspection, code review, and API design** remain necessary.

### 17.2. Property/metamorphic testing is useful but has limits

For a pure `square` function:

```java
static long square(int n) {
    return (long) n * n;
}
```

We can check the property:

```text
square(-n) == square(n)
```

within valid `int` values and when `-n` does not overflow. If using `int` and testing `n == Integer.MIN_VALUE`, `-n` overflows; one must restrict the domain or widen `n` to `long` before negating.

Yet a buggy function that always returns `0` also satisfies symmetry. Similarly, a side-effecting function can still produce results obeying all arithmetic identities. Therefore:

- **Property tests** verify selected properties.
- **Metamorphic tests** verify relations across runs with related inputs.
- **Purity review** must still inspect data sources, aliasing, and observable effects.

Never call "two equal results" a complete proof of purity.

## 18. Warning signs during code review

When a method is presented as "pure", look out for these patterns:

| Pattern in code | Question to ask |
| --- | --- |
| `System.out.println`, logger, metric recorder | Does it write observable effects externally? |
| `System.currentTimeMillis`, `Instant.now` | Is time passed explicitly? |
| `Math.random`, shared `Random` | Is random state hidden? |
| `System.getenv`, `System.getProperty` | Does the result depend on the environment? |
| `Locale.getDefault`, `ZoneId.systemDefault` | Does it depend on machine/user configuration? |
| Repository, HTTP client, file I/O | Is external data turned into inputs before computing? |
| `static` mutable fields, `AtomicInteger` | Is shared state being read/written? |
| `List.add`, `Map.put`, setters | Who owns the object being mutated? |
| `record` containing arrays or collections | Are defensive copies and value semantics in place? |
| `Stream.map` calling logs/DB writes | Are side effects hidden inside callbacks? |
| Cache inside method | Does the cache preserve the value contract without leaking state? |
| `try/catch` returning defaults for every error | Is it masking environment errors as fake valid results? |

These are **signals to raise questions**, not a rule saying "seeing any of these APIs is strictly forbidden". For instance, a logger may be needed in the application shell, caching can be a semantically safe optimization, and local mutable variables need not be external side effects.

## 19. Boundaries in real-world systems

### 19.1. Data queries: take a snapshot before computing

Do not put complex logic inside a function that both queries a database and computes a report and claim it is pure:

```java
// An I/O use case, not a pure function.
Report buildReport() {
    List<Order> orders = repository.loadOrders();
    return calculateReport(orders);
}
```

Distinguish:

- `repository.loadOrders()`: data-reading adapter depending on system state.
- `calculateReport(orders)`: computation that can be pure if data is clearly modeled, immutable, and free of hidden effects.
- `buildReport()`: orchestration/use case with I/O, **not** an end-to-end pure function.

### 19.2. Injected dependencies are not necessarily pure inputs

A service may use constructor injection:

```java
final class ReportService {
    private final Clock clock;
    private final Repository repository;

    ReportService(Clock clock, Repository repository) {
        this.clock = clock;
        this.repository = repository;
    }
}
```

This is a structural snippet, with `Repository` defined by the application. Dependency injection makes dependencies **visible in the architecture**, yet **does not automatically make methods reading the clock or repository pure**. To have a pure core, computation methods still need **input values** captured/read at the boundary.

### 19.3. Retries, caching, and effects

A pure computation can be **re-invoked** or memoized by inputs without creating additional business side effects. A call that sends an email or charges a card is different:

```text
calculateQuote(input)  → can be repeated on the same data
chargeCard(command)    → has external side effects
                       → retries could charge twice
```

Do not infer from "first and second results match" that retrying is safe. Operations with side effects require idempotency keys, transactions, outboxes, or appropriate reconciliation mechanisms.

### 19.4. Immutable data and parallel processing

When map/filter/reduce functions are pure over stable data, parallel pipelines carry fewer business-logic race risks. Still, check:

- Does the combiner have **associativity** and the right identity element?
- Is the source being mutated concurrently?
- Does the result have encounter-order requirements?
- Can overflow or floating-point errors occur when grouping in a different order?
- Are splitting and merging costs worth parallelizing?

Purity improves reasoning, **not a guarantee of performance or scheduling order**.

## 20. Common misconceptions

**"Two calls returning the same number means pure."** No. The function can still write logs, increment counters, or mutate a database.

**"Deterministic always means pure."** No. A state machine that updates state can be deterministic yet still have side effects.

**"A function that reads a database without writing is pure."** Not under the model of a pure function of parameters; the result depends on external data state, transactions, and I/O errors.

**"The environment hasn't changed, so `System.getenv` is a fixed input."** Accidental stability does not turn a hidden dependency into an explicit parameter.

**"Using a fixed seed makes every `Random.nextInt` pure."** No. The generator has advancing state; each call consumes state.

**"`final` guarantees an object cannot change."** No. `final` only prevents reassigning the reference; it does not freeze the object.

**"Java records are always deeply immutable."** No. A record holding mutable arrays or collections can still be mutated via aliases.

**"Using a local `total += value` is a side effect making the function impure."** Not necessarily. Unobservable internal mutation can be an implementation detail.

**"A cache using a mutable map means the computation can never be considered observationally pure."** Examine the observation boundary and contract. Internal caching may leave value semantics unchanged, though it still has operational costs.

**"Caching turns a time-dependent function into a pure one."** No. Caching may simply retain a result that depended on the first call time.

**"Idempotent means side-effect-free."** No. Writing the same state multiple times is still a side effect.

**"Thread-safe means pure."** No. `AtomicInteger.incrementAndGet` is thread-safe yet mutates state.

**"`Stream.map` makes every lambda pure."** No. Lambdas can perform I/O or update shared state.

**"Pure functions are always right and fast."** No. A wrong formula can still be pure; a pure algorithm can still be slow, overflow, or blow the stack.

**"No exception means no effect."** No. A method can silently mutate state and return normally.

## 21. Applied exercises

### Exercise 1 — Classify methods by behavior

Given:

```java
static int a(int x) { return x * 2; }

static int b(int x) {
    System.out.println(x);
    return x * 2;
}

static int c(int x) {
    return x + GLOBAL_OFFSET;
}

static int d(int x, int offset) {
    return x + offset;
}
```

Assume `GLOBAL_OFFSET` is a shared mutable variable. Classify by **deterministic output**, **hidden dependencies**, and **side effects**. State the conditions required for `a` and `d` to be considered pure.

**Hint:** `b` has a print effect; `c` depends on an external variable. `a` and `d` are primitive computations without external effects within Java arithmetic semantics.

### Exercise 2 — Stable but impure

Write a method that always returns `"OK"` yet increments a shared `AtomicInteger`. Write two tests:

1. A test comparing only two return values — does it pass?
2. A test checking the counter before/after — what does it reveal?

Explain why the first test **does not prove purity**.

### Exercise 3 — Referential substitution

In `int result = square(7) + square(7)`, replace the calls with numeric values. Then add `System.out.println` inside `square` and explain why the substitution preserves only **the arithmetic value** and not **observable behavior**.

### Exercise 4 — Separating Clock from logic

A method `isPromotionActive(Instant expiresAt)` calls `Instant.now()` inside. Refactor it to:

```java
boolean isPromotionActive(
        Instant expiresAt,
        Instant checkedAt
)
```

Write tests with an `Instant` before expiration and an `Instant` exactly at expiration. Specify whether the rule is inclusive or exclusive of the expiration instant.

### Exercise 5 — Value-style state machine

From `Counter.incrementAndGet` with a mutable field, design:

```java
record CounterState(int value) {}

CounterState increment(CounterState state)
```

Compare replayability, caching, and testability of the two models. Note `Math.addExact` when incrementing past `Integer.MAX_VALUE`.

### Exercise 6 — Immutable data and aliasing

A `record Team(List<String> members)` is created from an `ArrayList`, then another element is added to the source. Predict `team.members()` before and after the change. Write a constructor using `List.copyOf`. Explain why the conclusion must still examine **mutable elements** if `String` is replaced with an object having setters.

### Exercise 7 — Does memoization truly preserve the contract?

Compare caching `square(x)` with caching `System.currentTimeMillis()` keyed by user ID. Which case preserves value semantics across calls? Why can the environment state on the first call make the second case impure?

### Exercise 8 — Idempotence and purity

Given two operations:

1. `normalize(normalize(text)) == normalize(text)`.
2. `store.setEnabled(true)` called twice leaves the final state `true`.

Which function/operation can be pure? Which operation still has a side effect? Why is checking **final state** alone insufficient to detect every effect?

### Exercise 9 — Evaluating a parallel Stream callback

A mapper in `parallelStream()` increments an `AtomicInteger` and returns `value * 2`. Explain:

- Why `toList()` can still return the right data?
- Why is the mapper impure?
- What does `AtomicInteger`'s thread-safety solve, and what does it NOT solve?
- Rewrite the pipeline to return only the transformed list and compute the element count as a separate result.

### Exercise 10 — Distinguishing three criteria

A pure function computes `1_000_000!` using `long` and linear recursion. Evaluate separately **purity**, **correctness on large inputs**, and **resource safety**. Propose a `BigInteger` model and an iterative algorithm or suitably bounded solution instead of just saying "it's pure so it's safe".

### Exercise 11 — Creating a core/shell boundary

Design an application generating price quotes:

1. The shell fetches prices from a catalog and the active discount policy.
2. The core receives an immutable list of price lines and rules.
3. The core returns `Quote` without logging or calling the database.
4. The shell logs a quote event and returns an HTTP response.
5. Core tests run without starting Spring or mocking a database.

Identify exactly which methods are pure, which coordinate effects, and how data passes from shell to core.

### Exercise 12 — What are the limits of purity tests?

A test runs a function twice, compares results with `equals`, and checks that inputs did not change. List side effects that this test can still miss (logs, files, global variables, metrics, network). Suggest how dependency review and adapter isolation control these effects.

### Self-check question

**If `f(x)` always returns the same result for the same `x` in every test written, can we conclude `f` is a pure function?**

**No.** Those tests only observe part of the behavior. The function can still depend on hidden state/environment, mutate shared objects, or cause effects the tests do not check. To conclude purity within an explicit model, one must inspect **all meaningful inputs**, **observable side effects**, data ownership, and **referential transparency**.

## 22. Summary

**Determinism and purity are related yet not identical.** A method can be **deterministic** because every state update follows a rule, or can **return a stable value** across thousands of calls. Yet if it silently writes logs, changes a counter, reads external state, or affects shared objects, it does not meet the contract of a pure function under standard value semantics.

Three points to keep:

1. **Examine overall behavior, not just the return value.** Ask whether the call can be replaced with its corresponding value without changing anything outside.
2. **Clarify inputs and data ownership.** Move time, configuration, database prices, and random data to boundaries; pass immutable values into the computation core.
3. **Allow internal optimizations without hiding business effects.** Local mutation and encapsulated caches can fit observational purity; logs, DB writes, shared state, and I/O belong in the shell.

When we distinguish these clearly, we can design a core that is both **easy to reason about** and **easy to test, compose, and parallelize safely by contract**. That is the practical value of pure functions—not simply that a method happens to return the same number across multiple runs.
