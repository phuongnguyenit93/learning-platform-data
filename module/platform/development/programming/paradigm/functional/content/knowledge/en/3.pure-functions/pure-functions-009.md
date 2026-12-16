# The boundary between model purity and runtime execution behavior

Does a function returning the exact same number every time it is called qualify as a *pure function*? Not necessarily. It could return `42` while writing logs, updating a counter, sending network requests, or mutating a passed-in object. Conversely, a function that behaves purely under a business model still causes the Java Virtual Machine (JVM) to **allocate memory, run garbage collection, schedule threads, throw errors when resources run out**, and consume CPU time.

These two observations do not contradict each other. **Purity is a commitment about observable behavior within a chosen model**, not a claim that hardware and the runtime perform no physical operations.

~~~java
// Return value is stable, yet has a side effect:
static int impureFortyTwo() {
    System.out.println("Called");
    return 42;
}

// Computation that updates no external state:
static int pureDouble(int x) {
    return Math.multiplyExact(x, 2);
}
~~~

In the **Purity** chapter of the **FUNCTIONAL_PROGRAMMING** module, we need a clear grasp of the boundary between two layers:

1. **Model layer:** which inputs determine the outcome, which state can change, which errors belong to the contract, and which expression substitutions preserve meaning?
2. **Execution layer:** how does the JVM evaluate expressions, allocate memory, optimize, synchronize, schedule steps, retain caches, and manage resources?

The goal of this lesson is to apply pure functions, immutability, higher-order functions, composition, lazy evaluation, and side-effect management to design systems that are **easy to reason about** while staying realistic about performance, failures, and runtime limits.

After this lesson, you will be able to:

- State a purity contract in terms of **explicit inputs**, **outputs**, **permitted observable state**, and **errors**.
- Distinguish **determinism**, **referential transparency**, **observational equivalence**, **totality**, and **side-effect freedom**.
- Explain why **local mutation**, allocation, caching, or parallel evaluation can preserve model outputs yet still expose differences in some scenarios.
- Identify observations that turn a seemingly harmless optimization into a behavior change: **reference comparison via `==`**, mutation through aliases, exceptions, logging, timestamps, operation ordering, floating-point, and short-circuiting.
- Move clocks, randomness, configuration, external data, and I/O to the **system boundary** using snapshots/parameters or an effectful shell.
- Write a **Java 17 functional core** plus an outer caller managing data/dependencies, and test purity properties.
- Recognize **intentional trade-offs** instead of applying slogans like "mutable variables are forbidden" or "Streams are automatically pure".

Examples use Java 17, with many small conceptually standalone snippets; a complete program and JUnit Jupiter test suite appear later. You do not need a purely functional language to understand FP: the same principles apply across Java, TypeScript, Python, and multi-paradigm systems.

## 1. Pure function is a behavioral contract, not a syntactic style

In the standard model, a pure function:

- Produces **the same result value** when applied to **the same input values**.
- Creates no **observable side effects** outside the computation under consideration.

We can write:

\[
f : X \rightarrow Y,\qquad y=f(x).
\]

The function computes as a mapping from value `X` to value `Y`; it does not care "which call number this is", "what time it is", or "whether global config just changed".

~~~java
static long square(long x) {
    return Math.multiplyExact(x, x);
}
~~~

For `x` whose product fits in `long`, `square(x)` is determined solely by `x`. For overflowing inputs, `Math.multiplyExact` throws `ArithmeticException` consistently by input; *totality* and error contracts are discussed separately.

### 1.1. Two methods returning 42 yet not equivalent

~~~java
static int a() {
    return 42;
}

static int b() {
    System.out.println("B");
    return 42;
}
~~~

Comparing only the returned `int`, they look identical. Yet a program inspecting **stdout** can tell them apart. Therefore, `b` is impure in a model where **console output is an observable effect**.

### 1.2. Method names do not prove purity

~~~java
import java.util.List;

static List<String> normalize(List<String> xs) {
    xs.sort(String::compareTo); // Mutates caller-owned data.
    return xs;
}
~~~

Even though named "normalize", this function **mutates the input `List`** and returns the same reference. Method names, lambdas, `stream()`, or `@Pure` annotations cannot replace a verified contract.

### 1.3. Three questions to evaluate a function

1. Which data can influence the returned value or error?
2. Which objects, variables, files, logs, network endpoints, or counters can be modified or observed?
3. Can the call be replaced with its result value **without altering program behavior in the considered context**?

The third question leads to **referential transparency**.

## 2. Referential transparency: replacing an expression with its value

An expression is **referentially transparent** when it can be replaced with its corresponding value in the same observation context without changing program behavior.

~~~java
static int addTax(int base, int tax) {
    return Math.addExact(base, tax);
}

int a = addTax(100, 8);
int b = addTax(100, 8);
~~~

Knowing the result is `108`, within valid arithmetic bounds and with no side effects, we can reason:

~~~java
int a = 108;
int b = 108;
~~~

Substitution aids reasoning, testing, optimization, and composing processing steps **independent of call history**.

### 2.1. Counterexample: identical return value yet invalid substitution

~~~java
static int nextValue(java.util.concurrent.atomic.AtomicInteger counter) {
    counter.incrementAndGet();
    return 108;
}
~~~

Replacing `nextValue(counter)` with `108` drops the counter increment. The program can observe the difference via `counter.get()`; hence it lacks referential transparency under a model permitting counter observation.

### 2.2. Counterexample: clock

~~~java
static long nowMillis() {
    return System.currentTimeMillis();
}
~~~

Two calls need not return the same value. One cannot treat `nowMillis()` as a constant without altering expression meaning.

A better transformation:

~~~java
static long expiresAt(long issuedAtMillis, long lifetimeMillis) {
    return Math.addExact(issuedAtMillis, lifetimeMillis);
}
~~~

The caller at the system boundary **reads the clock once** and passes `issuedAtMillis`; the expiration function does not fetch current time itself.

## 3. Purity requires specifying the observation scope

One cannot literally say "no physical effects whatsoever" because the CPU always draws power, memory is accessed, and threads are scheduled.

We typically pick an **application observation model**:

~~~text
Observable domain:
  - Return values and accessible data
  - Exceptions or contracted error branches
  - Mutation of objects still referenced by callers
  - Files, stdout/stderr, database, network, metrics if relevant
  - Event ordering guaranteed by the contract

Runtime mechanism:
  - Memory allocation and garbage collection
  - CPU instructions, JIT, register allocation
  - Thread scheduling not constrained by contract
  - Internal caching that leaks no changing values
~~~

An optimization may **leave business results unchanged** while changing runtime, memory footprint, and execution counts. If the system has resource budgets or instrumentation observing those metrics, the difference can still matter.

### 3.1. Observational equivalence

Two implementations `f` and `g` are **observationally equivalent** over a set of contexts if no permitted context can distinguish them.

~~~java
static int f(int x) { return x + x; }
static int g(int x) { return x * 2; }
~~~

With Java `int` and wraparound overflow semantics for `+` and `*`, both formulas yield **the exact same `int` value** for every `x`, with no side effects. Yet if one is replaced with `Math.multiplyExact(x, 2)`, behavior on overflowing inputs diverges: one wraps around, the other throws.

**Equivalence always depends on what is allowed to be observed.** Never claim two algorithms are "identical" merely from testing a few small inputs.

### 3.2. Value contracts can abstract away runtime details

When an API promises only that `sum(numbers)` returns **the exact sum of an integer sequence**, it need not promise calling an accumulator left-to-right or allocating one exact object. The implementation can use local mutation, split work, or reorder additions if algebraic/numeric laws and the contract allow.

Conversely, an audit API guaranteeing **event order** cannot ignore ordering merely because the final numeric sum is identical.

## 4. Determinism and side-effect freedom are two separate conditions

A function with stable outputs yet still impure:

~~~java
static String greet(String name) {
    System.out.println("greet called");
    return "Hello " + name;
}
~~~

A function that writes nothing outside yet depends on hidden state is also impure under the `String -> String` model:

~~~java
static java.util.Locale language = java.util.Locale.ROOT;

static String upper(String text) {
    return text.toUpperCase(language);
}
~~~

`upper("i")` changes when `language` changes. `language` is a **hidden dependency**.

Explicit design:

~~~java
static String upper(String text, java.util.Locale locale) {
    return text.toUpperCase(locale);
}
~~~

With two fixed arguments and immutable data types, this transformation is easier to reason about. Never assume `Locale.getDefault()` is an immutable constant for the entire run.

### 4.1. Pure does not mean "never throws exceptions"

A function can be described as a **partial function** defined only over a subdomain of inputs:

~~~java
static int divideExactInt(int numerator, int denominator) {
    return numerator / denominator;
}
~~~

When `denominator == 0`, division throws `ArithmeticException`. That event can be **deterministic by input**, yet if the contract requires a **total** function across all inputs, a result type representing both success and failure is needed.

### 4.2. Pure does not imply finite runtime by default

A recursive function without a stopping base case reads/writes no external state yet **fails to converge**:

~~~java
static int loopForever(int x) {
    return loopForever(x);
}
~~~

In Java, such recursion typically ends in `StackOverflowError` rather than "running forever". Purity, **termination**, and **resource safety** are distinct properties.

## 5. Mathematical models and Java arithmetic limits

Algebraic rewrites are valid only when compatible with **actual data-type semantics**.

### 5.1. Integer overflow and two kinds of contracts

~~~java
int a = Integer.MAX_VALUE;

System.out.println(a + 1);           // -2147483648
// Math.addExact(a, 1) throws ArithmeticException.
~~~

`+` on Java `int` wraps around via two's complement, whereas `Math.addExact` detects overflow. Substituting one for the other changes **both values and errors**.

For monetary or counter domains requiring exactness, use `BigInteger` or decimal types with explicit rules rather than assuming machine integers behave like unbounded mathematical integers.

### 5.2. Floating-point lacks exact associativity

~~~java
double x = 1.0e16;
double y = -1.0e16;
double z = 1.0;

System.out.println((x + y) + z); // 1.0
System.out.println(x + (y + z)); // 0.0
~~~

Both expressions differ due to IEEE 754 rounding. A parallel reduction may group additions in a different tree than sequential execution. Even though the operations have no business side effects, arithmetic results **can differ** if `double` addition grouping changes.

### 5.3. Do not confuse purity with accuracy

A calculation can be **pure yet financially wrong** if scale, rounding mode, or floating-point choices are wrong. Purity helps predict **behavioral consistency**; it does not verify that algorithms or mathematical models are right.

## 6. Local mutation can preserve pure behavior

A Java function can use an `ArrayList`, array, or mutable accumulator **strictly within the call scope**, provided no mutable reference escapes in a way callers can mutate or observe side effects.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

static List<String> normalizeNames(List<String> input) {
    ArrayList<String> local = new ArrayList<>();
    for (String name : input) {
        local.add(name.strip().toUpperCase(Locale.ROOT));
    }
    return List.copyOf(local);
}
~~~

Given an input `List<String>` not mutated by another thread during iteration, this function does not alter the source. `local` is mutable yet never shared with the caller; the output is a structurally unmodifiable list holding immutable `String`s.

### 6.1. Counterexample: leaking aliases

~~~java
static List<String> wrong(List<String> input) {
    input.sort(String::compareTo);
    return input;
}
~~~

Callers observe the input order changing, or mutating the returned List alters the source too. It is no longer equivalent to a transformation returning a sorted list **without mutating the input**.

### 6.2. Counterexample: copying only the outer List

~~~java
final class MutableItem {
    int quantity;
    MutableItem(int quantity) { this.quantity = quantity; }
}

MutableItem item = new MutableItem(2);
List<MutableItem> source = List.of(item);
List<MutableItem> result = source.stream().toList();

item.quantity = 99;
System.out.println(result.get(0).quantity); // 99
~~~

`toList()` forbids structural edits yet **does not deep-copy elements**. For a true snapshot, convert each mutable element into a record holding immutable values.

### 6.3. "Immutable" must state its depth

| Representation | Structure unmodifiable? | Can be changed indirectly? |
| --- | --- | --- |
| `new ArrayList<>(input)` | No | Yes, mutating new list and mutable elements |
| `Collections.unmodifiableList(input)` | Via the view, yes | **Yes**, backing list/elements can change |
| `List.copyOf(input)` | Yes | Mutable elements can still change |
| `record Box(List<T> xs)` | Field reference is final | Mutable list/elements can change |
| `record Box(List<String> xs)` + `List.copyOf` | Yes | Not via `String`/list in this model |

A function is truly independent of mutable inputs only when it **captures needed values** under a consistent protocol, rather than merely switching return types to `record` or `Optional`.

## 7. Object allocation and reference identity

Suppose a function always returns a record holding the same data:

~~~java
record Point(int x, int y) {}

static Point origin() {
    return new Point(0, 0);
}

Point a = origin();
Point b = origin();

System.out.println(a.equals(b)); // true
System.out.println(a == b);      // false
~~~

Under the **value model**, `a` and `b` are equivalent. Yet Java lets callers compare **identity** via `==`. If two calls are replaced with one cached object, observing `a == b` flips from `false` to `true`.

### 7.1. Why does "returning a new object" need an identity contract?

~~~java
static final Point SHARED_ORIGIN = new Point(0, 0);

static Point cachedOrigin() {
    return SHARED_ORIGIN;
}
~~~

Both implementations match on `Point.equals`, yet differ in **reference identity characteristics**. If an API promises **a fresh object each time** or callers use identity as a signal, switching to a cached singleton alters observable behavior.

When designing functional APIs, publish **value-based semantics** and discourage callers from relying on value-object identity. Then structural sharing, interning, caching, or allocation elimination are much more likely to honor the contract.

### 7.2. Even immutable objects have identity in Java

`String`, `BigInteger`, and records with immutable components can be treated as **values** at the domain level, yet their instances still possess JVM identity, aside from certain value-based APIs with special rules. Hence:

~~~java
BigInteger x = new BigInteger("123456789");
BigInteger y = new BigInteger("123456789");

System.out.println(x.equals(y)); // true
// Do not use x == y to compare BigInteger values.
~~~

Avoid claiming `==` between two expressions is *always* different or *always* equal based solely on value: APIs may cache or return shared instances in certain cases.

### 7.3. Sharing value objects is not sharing mutable state

~~~java
import java.util.List;

record UserView(String id, List<String> roles) {
    UserView {
        roles = List.copyOf(roles);
    }
}
~~~

With immutable `String` and a copied list, sharing one `UserView` across places can be safe if no mutable state is hidden. Yet if `roles` were `List<MutableRole>`, `List.copyOf` is not enough for safe sharing.

## 8. Caching and memoization: changing cost, possibly changing observations

Memoization records results:

~~~text
f(x) missing  -> compute and store
f(x) present  -> return stored result
~~~

For pure functions on immutable data with a **value-based contract**, memoization usually preserves result values. However, it can change:

- Computation count and execution time.
- Object allocation count.
- Identity of the returned object.
- When or how often an exception appears if the cache contract handles errors specially.
- Memory retained until cache eviction.
- Synchronization overhead when multiple threads query the same key.

### 8.1. Never cache environment-dependent functions as if pure

~~~java
static long currentPrice(String productId) {
    return priceRepository.lookup(productId);
}
~~~

This is **conceptual code** with an application-supplied `priceRepository`. Prices can change in the database, so caching by `productId` without version/TTL/invalidation **can return stale, contract-violating results**.

Separate:

~~~java
record PriceSnapshot(long version, long unitCents) {}

static long total(PriceSnapshot snapshot, int quantity) {
    return Math.multiplyExact(snapshot.unitCents(), quantity);
}
~~~

When the snapshot is immutable, identical `(snapshot,quantity)` yields the same value or arithmetic error. **Fetching** fresh snapshots belongs to the I/O layer.

### 8.2. Caching is not free

If `f(x)` is very cheap, the cost of hashing keys, snapshotting inputs, locking/lookups, retained heap, and GC can exceed recomputation. Never turn a principle that is **semantically valid** into a claim that it is **always faster**.

### 8.3. Protecting keys and values

~~~java
record Key(List<String> skus) {
    Key {
        skus = List.copyOf(skus);
    }
}
~~~

Using a mutable `ArrayList` as a key in `HashMap` or `ConcurrentHashMap` can change its `hashCode` after insertion, making entries unreachable. Cached values also need **value semantics**: callers must not mutate a value object reused across calls if the contract expects immutability.

## 9. Exceptions, domain errors, and runtime observations

A computation can fail. To reason about expression substitution, decide **whether errors are modeled results or control-flow effects**.

~~~java
static int reciprocalInt(int x) {
    return 100 / x;
}
~~~

For `x == 0`, the method throws `ArithmeticException`. Over integer inputs, throwing is **deterministic**. Yet replacing the expression with a normal value is clearly non-equivalent; if the runtime exposes **stack traces** or execution counts, observations can differ under caching or optimization.

### 9.1. Modeling errors as data

Java 17 enables `sealed interface` and `record`:

~~~java
sealed interface DivisionResult
    permits Divided, DivisionByZero {}

record Divided(int quotient) implements DivisionResult {}
record DivisionByZero() implements DivisionResult {}

static DivisionResult safeDivide(int numerator, int denominator) {
    if (denominator == 0) {
        return new DivisionByZero();
    }
    return new Divided(numerator / denominator);
}
~~~

`safeDivide` has a **defined result value** for every `int` pair: zero divisor returns one branch, otherwise the success branch. Java's rule for `Integer.MIN_VALUE / -1` produces an `int` per Java semantics; if the business domain requires overflow reporting, add another error branch.

Putting expected failures into a **sum type** makes failure branches explicit in the return type, easing `Result`/`Either` composition over guessing exceptions at call sites.

### 9.2. Exceptions still have value at boundaries

Using exceptions does not make code non-functional. Programming bugs, broken invariants, infrastructure failures, or resource failures can be thrown and handled at appropriate layers. What must be avoided is **disguising** network errors or timeouts as a domain "not found" value just to keep return types pretty.

### 9.3. Totality is a separate design decision

| Property | Question | Example |
| --- | --- | --- |
| Value-pure | Output depends solely on inputs? | `abs` on valid domain |
| Total | Every valid input has a result? | `safeDivide` returning two-branch type |
| Terminating | Does computation always finish? | Recursion with base case |
| Resource-bounded | Within time/memory limits? | Algorithm fitting service budget |
| Failure-transparent | Errors reported per contract? | Not swallowing timeout as empty |

A function can satisfy some properties while lacking others.

## 10. Resource failures: ideal models meet finite memory and stack

Two list transformations can yield the same value under the model yet differ in runtime cost:

~~~java
static List<Integer> doubled(List<Integer> xs) {
    return xs.stream()
        .map(x -> Math.multiplyExact(x, 2))
        .toList();
}
~~~

The JVM manages stream objects, lambdas, result collections, and source data. With finite memory, `OutOfMemoryError` can occur. Another version streaming item-by-item, writing incrementally, or reusing buffers can pass the same workload without failing.

**Hence "mathematically identical values" does not guarantee "indistinguishable under all resource conditions".**

### 10.1. Stack and recursion

~~~java
static long factorial(long n) {
    if (n <= 1) {
        return 1L;
    }
    return Math.multiplyExact(n, factorial(n - 1));
}
~~~

For reasonable `n`, the function yields deterministic results or overflow. For huge inputs, deep recursion frames can cause `StackOverflowError` before arithmetic overflow, depending on runtime.

Java **does not guarantee tail-call/tail-recursion optimization**. An iterative variant with a local accumulator can be **result-equivalent on small domains**, while using far less stack.

### 10.2. Runnability is an engineering property

Production systems have SLAs, latency budgets, memory caps, and cancellation. These do not invalidate pure cores, yet belong to the **operational contract** that must be monitored and tested rather than dismissed because "the math is right".

## 11. Lazy evaluation: operation order and counts can shift

Java's Stream API evaluates **intermediate operations** lazily:

~~~java
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi");

var pipeline = names.stream()
    .map(String::toUpperCase)
    .filter(s -> s.length() >= 3);

// No terminal operation yet: pipeline has not produced a result List.
List<String> result = pipeline.toList();
~~~

One cannot assume `map` runs immediately when `pipeline` is assigned. `toList()` triggers traversal to build the needed result.

### 11.1. Short-circuiting may skip callbacks

~~~java
boolean found = List.of(1, 2, 3, 4).stream()
    .anyMatch(n -> n == 2);
~~~

Once an element satisfies the predicate, later elements need not invoke the predicate. In parallel streams, concurrent tasks may still run extra evaluations before noticing the stop signal.

If the predicate is **pure**, skipping unneeded elements does not alter the boolean result. If the predicate **logs or charges cards**, invocation counts and ordering become problematic.

### 11.2. `peek` is not an audit mechanism

~~~java
long n = names.stream()
    .peek(System.out::println)
    .count();
~~~

With a known-size source, Java can compute `count` **without executing every `peek` callback**. Placing mandatory I/O inside `peek` or `map` is unreliable: optimizations and short-circuiting are allowed to alter execution counts under valid conditions.

### 11.3. Pure transforms are easier to reorder/restructure

Suppose `normalize` and `encode` are both pure. We can compose `encode(normalize(x))` and swap implementations under proven rules without worrying about callbacks performing I/O or mutating external variables. Yet **the order of two transformations still matters when they do not commute**; purity does not permit swapping arbitrary operations.

## 12. Parallel execution and observable order

An ordered source can be processed in parallel:

~~~java
List<Integer> values = List.of(1, 2, 3, 4);

List<Integer> squares = values.parallelStream()
    .map(n -> n * n)
    .toList();

System.out.println(squares); // [1, 4, 9, 16]
~~~

`map` can execute across different workers, yet `toList()` preserves the List's **encounter order**. **Execution order** and **result order** are two separate properties.

~~~java
values.parallelStream().forEach(System.out::println);
// Not guaranteed to print 1, 2, 3, 4 in order.
~~~

When side effects enter `forEach`, stdout ordering can vary. If terminal action order is needed, `forEachOrdered` on ordered streams enforces that order, yet **does not make intermediate steps sequential** and carries coordination costs.

### 12.1. Never share a mutable accumulator

~~~java
List<Integer> shared = new java.util.ArrayList<>();

// UNSAFE: multiple threads mutate the same ArrayList.
// values.parallelStream().forEach(shared::add);

List<Integer> safe = values.parallelStream()
    .map(n -> n * 2)
    .toList();
~~~

Even `Collections.synchronizedList` only guards individual `add` calls, without preserving callback encounter order or turning a side-effecting computation pure.

### 12.2. Associativity enables parallelism, yet does not imply commutativity

~~~text
Associativity: (a op b) op c = a op (b op c)
Commutativity: a op b = b op a
~~~

String concatenation is associative yet non-commutative: `"A"+"B"` differs from `"B"+"A"`. A reduction on an ordered stream must preserve segment order if `"ABC"` is required; segments cannot be arbitrarily swapped.

Floating-point operations must also consider rounding, overflow, and reproducibility, as shown earlier.

## 13. Time and randomness: turning external state into data

Time and randomness frequently make an apparently "computational" function depend on execution history.

~~~java
static boolean isExpired(java.time.Instant expiresAt) {
    return java.time.Instant.now().isAfter(expiresAt);
}
~~~

For the same `expiresAt`, the outcome can change over time. A cleaner separation:

~~~java
import java.time.Instant;

static boolean isExpired(Instant now, Instant expiresAt) {
    return now.isAfter(expiresAt);
}
~~~

The **boundary layer** obtains `Instant.now()` or `clock.instant()` and passes the timestamp into the **functional core**. `Instant` is immutable; for the same `(now,expiresAt)`, comparison yields the same result.

### 13.1. Passing `Clock` does not make a function pure

~~~java
static boolean check(java.time.Clock clock, Instant expiresAt) {
    return clock.instant().isAfter(expiresAt);
}
~~~

Injecting `Clock` makes **testing easier** (via `Clock.fixed`), yet `clock.instant()` can change between two calls with a live clock. Hence `check(clock,expiresAt)`'s contract **does not become pure merely because the dependency is passed as a parameter**.

For a genuinely pure computation, the boundary must **read time into a fixed value** and pass `Instant now`, not pass a live time-providing object into the core.

### 13.2. Randomness is stateful too

~~~java
static int randomDiscount() {
    return new java.util.Random().nextInt(10);
}
~~~

The function is not determined by inputs (there are none). Using `new Random(seed)` per call can yield seed-reproducible results within an implementation, yet the `Random` object itself is **stateful**, advancing state on each `nextInt`.

Explicit-state design:

~~~text
nextRandom : GeneratorState -> (GeneratedValue, NextGeneratorState)
~~~

When every state and seed is **modeled input/output data**, transformations can be reasoned about as pure state transitions. This connects to the **State monad** or functional state passing; you do not need to convert an entire application into a purely functional language to apply it.

### 13.3. Start from values instead of services

| Need | Boundary effect | Pure core |
| --- | --- | --- |
| Expiration check | `clock.instant()` | `isExpired(now,expiresAt)` |
| Order pricing | Read current catalog | `quote(orderSnapshot,catalogSnapshot)` |
| Random promo selection | Draw random number per policy | `evaluateDiscount(randomValue,policy)` |
| Locale formatting | Choose locale for request | `format(value,locale)` per policy |
| Authorization | Read active policy/roles | `authorize(principalSnapshot,policySnapshot)` |

Replacing services with **value snapshots** makes computations easy to test, replay, memoize, and verify across branches.

## 14. I/O boundary: functional core and imperative shell

A pragmatic architecture:

~~~text
HTTP / Scheduler / CLI
          |
          v
  IMPERATIVE SHELL
  - decode JSON
  - read clock
  - query database
  - fetch configuration
  - manage transactions
          |
          | immutable input snapshots
          v
    FUNCTIONAL CORE
  - validate domain rules
  - map/filter/fold
  - compute prices, taxes, states
  - return value or error value
          |
          | modeled outcome
          v
  IMPERATIVE SHELL
  - encode response
  - write audit
  - persist data
  - emit events
~~~

The core idea is **directed dependencies**: the core never directly calls network, database, clock, or mutable global singletons. It accepts prepared data and returns **decisions/values**, while the shell handles taking action.

### 14.1. Boundaries need not be separate files or modules

Two functions can live in the same class:

~~~java
static int calculate(int base, int bonus) {
    return Math.addExact(base, bonus);
}

static void printResult(int base, int bonus) {
    System.out.println(calculate(base, bonus));
}
~~~

`calculate` is a value computation; `printResult` is an effectful function. Separating by **interface and responsibility** matters more than directory names `core`/`shell`.

### 14.2. Effectful APIs can be described as data

Instead of the core sending emails directly:

~~~text
evaluate(order) -> Decision(
    invoice = ...,
    commands = [SendReceiptEmail(...)]
)
~~~

The shell executes commands after appropriate transactions or policies. This lets tests check **"should an email be sent?"** without sending real emails.

However, constructing commands does not by itself solve exactly-once delivery, retries, or transactions. Those properties remain with the execution boundary.

## 15. Dependency injection differs from passing dependencies as values

Two common styles:

~~~java
// Service injection, easy to fake in tests yet still effectful:
static long price(String sku, PriceRepository repository) {
    return repository.findCurrentPrice(sku);
}
~~~

~~~java
// Passing snapshotted data directly:
static long price(String sku, java.util.Map<String, Long> prices) {
    Long result = prices.get(sku);
    if (result == null) {
        throw new IllegalArgumentException("Unknown SKU");
    }
    return result;
}
~~~

The second example can be treated as a pure computation when `prices` is an **immutable map holding immutable values**, unmodified during the call. If the caller passes a `HashMap` and another thread mutates it during `get`, the function lacks a stable contract.

### 15.1. Snapshots and input ownership

~~~java
record CatalogSnapshot(java.util.Map<String, Long> centsBySku) {
    CatalogSnapshot {
        centsBySku = java.util.Map.copyOf(centsBySku);
    }
}
~~~

When keys/values are immutable `String`/`Long`, `Map.copyOf` severs aliasing on the Map structure. Yet if another writer mutates the source **during** the constructor copy, there is no guarantee the snapshot is an atomic consistent state.

Correct snapshotting requires a **consistent capture protocol** at the boundary: a shared lock, proper transaction, or safely published immutable reference.

### 15.2. Separating validation and normalization from I/O

~~~java
static String normalizeSku(String text) {
    String sku = text.strip().toUpperCase(java.util.Locale.ROOT);
    if (sku.isEmpty()) {
        throw new IllegalArgumentException("Empty SKU");
    }
    return sku;
}
~~~

This normalization function is easy to test with concrete inputs. When multiple errors must be reported instead of throwing, return a `Result` or list of `ValidationIssue`. Do not mix `repository.save` into the same mapper and call it a pure transformation.

## 16. Explicit result types: totalizing domain errors

An expected domain failure like **SKU absent from catalog** is not an infrastructure failure. It can become a branch of a sum type:

~~~java
sealed interface LookupOutcome permits Found, Missing {}

record Found(long cents) implements LookupOutcome {}
record Missing(String sku) implements LookupOutcome {}

static LookupOutcome lookup(
        String sku, java.util.Map<String, Long> centsBySku) {
    Long cents = centsBySku.get(sku);
    return cents == null
        ? new Missing(sku)
        : new Found(cents);
}
~~~

Callers must handle both states; no exception catching is needed for normal domain computations. In Java 17, `sealed interface` with `record` expresses an **algebraic data type**, similar in spirit to `Either`/`Result` in FP libraries and languages.

### 16.1. `Optional<T>` only distinguishes presence or absence

~~~java
java.util.Optional<Long> maybePrice =
    java.util.Optional.ofNullable(centsBySku.get(sku));
~~~

If the API only asks "is there a price?", `Optional` suffices. Yet if it must distinguish **nonexistent SKU**, **unloaded catalog**, **invalid negative price**, or **database timeout**, a single `Optional.empty` conveys too little information.

### 16.2. Error values do not replace infrastructure failures

~~~text
Core:
  MissingSku("X") -> valid domain outcome branch

Shell:
  Database connection timeout -> data-access/infrastructure error
~~~

Never catch all exceptions and return `MissingSku`, because that misrepresents system failures as missing product data.

### 16.3. Composing fallible transformations

~~~text
decode : Bytes -> Result<RawOrder, DecodeError>
validate : RawOrder -> Result<Order, ValidationError>
quote : (Order, CatalogSnapshot) -> QuoteOutcome
encode : Quote -> ResponseDto
~~~

Each step has clear inputs/outputs and can use `map`/`flatMap` or equivalent combinators to forward success and halt on error. FP's benefit is **representing errors and data in types**, not merely implicit conventions.

## 17. Memoization, identity, and unintended side effects

A cache wrapper can make a function *look* pure:

~~~java
int cachedValue = cache.computeIfAbsent(key, k -> expensive(k));
~~~

Yet we must ask:

- Does `key` genuinely contain all information altering `expensive`'s outcome?
- Are keys/values immutable?
- Does `expensive` read the clock, live DB, or emit mandatory logs?
- Does the contract require **a fresh object each time**?
- If the mapper throws, does the cache retry policy match requirements?
- Can the cache retain unbounded memory or increase latency when threads contend on misses?

### 17.1. Caching changes effect counts

~~~java
static int counted(java.util.concurrent.atomic.AtomicInteger calls) {
    calls.incrementAndGet();
    return 7;
}
~~~

If executed once and cached, the total `calls.incrementAndGet()` count changes. Hence memoization **does not preserve the semantics** of an API where callers are entitled to rely on that side effect.

### 17.2. Cache hit/write success does not mean transaction success

If a calculation includes a database write and a later step throws, the cache may skip storing an entry while the database was already altered. Retries may repeat the side effect. **Exactly-once** needs idempotency protocols, transactions, or proper coordination—not `computeIfAbsent` alone.

## 18. Compiler, JVM, and optimization freedom

The JVM performs **JIT compilation**, *escape analysis*, inlining, expression optimizations, allocation elimination under suitable conditions, and other optimizations compatible with the **Java Memory Model and observable semantics**.

We cannot claim:

~~~java
int x = f(10);
int y = f(10);
~~~

**definitely** executes `f`'s body twice at the machine-instruction level if `f` can be optimized and has no relevant side effects. Conversely, **nor should one assume the JIT definitely caches results** of every pure function.

### 18.1. The language defines the scope of valid transformations

Valid optimizations must preserve behavior per the Java spec: observable exceptions, significant side-effect order, and memory-model inter-thread constraints. The JVM cannot delete a console print merely because the return value is constant.

### 18.2. Distinguishing benchmarks from business tests

Functional tests typically assert:

~~~text
f(input) == expectedValue
source state unchanged
no unintended I/O
error branch correct
~~~

Benchmarks measure:

~~~text
CPU time, allocations, GC, throughput, p95/p99 latency,
contention, cache hit/miss, and retained memory
~~~

Never use "runs faster" to skip correctness; never use "model-pure" as a promise that latency never varies.

## 19. Concurrency: immutability, safe publication, and hidden state

Immutable data makes concurrent reads easier, yet **does not automatically make an entire application thread-safe**.

~~~java
record Amount(long cents) {}

static Amount add(Amount left, Amount right) {
    return new Amount(Math.addExact(left.cents(), right.cents()));
}
~~~

Two `Amount` instances contain only primitives with no mutation; multiple threads can call `add` without locking for the calculation itself, provided inputs are passed and published per ordinary Java rules.

### 19.1. Mutable objects wrapped in a record remain dangerous

~~~java
record Context(java.util.Map<String, String> settings) {}
~~~

One thread can mutate `settings` while another reads. Records do not copy Maps automatically. Sufficient deep immutability, safe publication, or synchronization is needed if the model allows updates.

### 19.2. `volatile` does not combine multiple fields into one atomic snapshot

~~~java
final class Rates {
    volatile long taxBps;
    volatile long version;
}
~~~

Two separate `volatile` fields do not guarantee reading `(taxBps,version)` across two accesses observes the same logical version. One option is publishing **an immutable record** via `AtomicReference`:

~~~java
record RatesSnapshot(long version, long taxBps) {}

java.util.concurrent.atomic.AtomicReference<RatesSnapshot> current =
    new java.util.concurrent.atomic.AtomicReference<>(
        new RatesSnapshot(1, 800)
    );

RatesSnapshot snapshot = current.get();
~~~

Readers obtain a pair of values from one published snapshot. Moving from version 1 to 2 happens by **swapping the reference to a new object**, not mutating two separate fields.

### 19.3. Constraints between determinism and the scheduler

A pure computation on immutable inputs yields the same model value regardless of which thread runs it. Yet if a computation depends on update order of a shared counter, locks, `ThreadLocal`, or grouping `double` additions differently, results can depend on scheduling.

In that case, specify **order preservation**, **lawful reduction operators**, or **versioned state parameters**, rather than sprinkling `synchronized` everywhere.

## 20. Observation contract levels: strict enough, without over-assuming

Systems can impose different levels of requirements:

| Level | Requirement | Example |
| --- | --- | --- |
| Domain values | Same input yields same result contents | Total price per price snapshot |
| Domain errors | Same input takes same success/error branch | Missing SKU represented explicitly |
| No leaked mutation | Does not alter input or published output | Immutable DTO/report |
| Observable order | Outputs or events follow defined order | Report sorted by key |
| Resources/SLA | Stays within memory/latency budget | p99 latency and max heap |
| I/O side effects | Proper transactions/retries/idempotency | No duplicate invoice sends |
| Security | No unintended data leakage or side channels | Cache never serves wrong tenant |

Not every pure core must guarantee all of these alone. Yet **overall system architecture** must assign responsibility for each commitment to a clear layer.

### 20.1. Side channels can widen the observation scope

In sensitive systems, execution time, memory usage, cache access patterns, or error responses can leak secrets. An algorithm with "identical return values" need not satisfy **constant-time** or timing side-channel requirements.

Hence never infer from domain-function purity that security-level observation channels are controlled. Requirements like constant-time execution need **dedicated design and specialized evaluation**, not merely output equality tests.

### 20.2. Purity is a tool for decomposing complexity

We aim to place a **small number of explicitly named effectful points** around a core of functions over immutable values. That reduces how much state must be reasoned about at once, lets tests cover the core with simple examples, and lets fake/integration tests cover the shell.

## 21. Java 17 case study: pure quoting and effectful execution shell

### 21.1. Problem statement

A sales application accepts a shopping cart, reads the current price table, and computes a quote:

- Each line has `sku` and `quantity`.
- The price table has a **revision** and maps `SKU -> unit price in minor currency units`.
- Discount and tax policies are expressed in **basis points** (`10000` bps = 100%).
- Totals use `BigInteger` so summing lines or multiplying quantities never overflows.
- **Discount** applies to subtotal; **tax** is computed on the **post-discount** amount.
- Divisions by `10000` **round down for non-negative numbers** per the illustrative rule.
- An SKU missing from the catalog is a **domain outcome `MissingSku`**, never replaced with a default total.
- `quote` must not read the clock, database, or `System.out`, must not mutate inputs, and must not depend on call counts.
- `handle` can query the live data source and write audits, so it is the **imperative shell**, never disguised as pure.

Processing flow:

~~~text
       Mutable HTTP/Repository data
                   |
          adapter + validation
                   |
                   v
     OrderSnapshot, PricingSnapshot
            (immutable values)
                   |
                   v
          quote(order, catalog)
          PURE FUNCTIONAL CORE
                   |
            +------+-------+
            |              |
            v              v
          Quoted       MissingSku
            |              |
            +------+-------+
                   |
                   v
        HTTP/Audit/Persistence Shell
~~~

### 21.2. Complete program

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

public final class PureExecutionBoundaryDemo {

    private static final BigInteger BPS =
        BigInteger.valueOf(10_000L);

    // Input model: immutable line.
    record OrderLine(String sku, int quantity) {
        OrderLine {
            sku = Objects.requireNonNull(sku, "sku")
                .strip()
                .toUpperCase(Locale.ROOT);
            if (sku.isEmpty() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }
    }

    // Does not retain caller's mutable List.
    record OrderSnapshot(List<OrderLine> lines) {
        OrderSnapshot {
            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );
        }
    }

    // Policy and prices as a single value snapshot.
    record PricingSnapshot(
        String revision,
        Map<String, BigInteger> unitPriceCents,
        int discountBps,
        int taxBps
    ) {
        PricingSnapshot {
            revision = Objects.requireNonNull(revision, "revision");
            Objects.requireNonNull(unitPriceCents, "unitPriceCents");

            if (revision.isBlank()
                    || discountBps < 0 || discountBps > 10_000
                    || taxBps < 0 || taxBps > 10_000) {
                throw new IllegalArgumentException("Invalid policy");
            }

            for (Map.Entry<String, BigInteger> entry :
                    unitPriceCents.entrySet()) {
                String sku = Objects.requireNonNull(
                    entry.getKey(), "price sku"
                );
                BigInteger cents = Objects.requireNonNull(
                    entry.getValue(), "unit cents"
                );
                if (sku.isEmpty()
                        || !sku.equals(sku.strip().toUpperCase(Locale.ROOT))
                        || cents.signum() < 0) {
                    throw new IllegalArgumentException("Invalid price entry");
                }
            }

            // String/BigInteger are immutable; copying Map breaks aliases.
            unitPriceCents = Map.copyOf(unitPriceCents);
        }
    }

    record Quote(
        String revision,
        BigInteger subtotalCents,
        BigInteger discountCents,
        BigInteger taxCents,
        BigInteger totalCents
    ) {
        Quote {
            Objects.requireNonNull(revision, "revision");
            Objects.requireNonNull(subtotalCents, "subtotalCents");
            Objects.requireNonNull(discountCents, "discountCents");
            Objects.requireNonNull(taxCents, "taxCents");
            Objects.requireNonNull(totalCents, "totalCents");
        }
    }

    // Business failure is a value branch.
    sealed interface QuoteOutcome permits Quoted, MissingSku {}

    record Quoted(Quote quote) implements QuoteOutcome {
        Quoted {
            Objects.requireNonNull(quote, "quote");
        }
    }

    record MissingSku(String sku) implements QuoteOutcome {
        MissingSku {
            Objects.requireNonNull(sku, "sku");
        }
    }

    // Pure core: inputs are two immutable value snapshots.
    static QuoteOutcome quote(
            OrderSnapshot order,
            PricingSnapshot catalog) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(catalog, "catalog");

        BigInteger subtotal = BigInteger.ZERO;

        for (OrderLine line : order.lines()) {
            BigInteger unit =
                catalog.unitPriceCents().get(line.sku());

            if (unit == null) {
                return new MissingSku(line.sku());
            }

            BigInteger lineTotal = unit.multiply(
                BigInteger.valueOf(line.quantity())
            );
            subtotal = subtotal.add(lineTotal);
        }

        // Policy uses non-negative numbers and floor integer division.
        BigInteger discount = subtotal
            .multiply(BigInteger.valueOf(catalog.discountBps()))
            .divide(BPS);

        BigInteger afterDiscount = subtotal.subtract(discount);
        BigInteger tax = afterDiscount
            .multiply(BigInteger.valueOf(catalog.taxBps()))
            .divide(BPS);

        BigInteger total = afterDiscount.add(tax);

        return new Quoted(new Quote(
            catalog.revision(),
            subtotal,
            discount,
            tax,
            total
        ));
    }

    // Two interfaces explicitly declaring outer-layer effects.
    interface PricingSource {
        PricingSnapshot current();
    }

    interface AuditSink {
        void record(QuoteOutcome outcome);
    }

    // Imperative shell: reads live source and emits I/O/audit.
    static QuoteOutcome handle(
            OrderSnapshot order,
            PricingSource source,
            AuditSink audit) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(audit, "audit");

        PricingSnapshot captured = Objects.requireNonNull(
            source.current(), "pricing snapshot"
        );

        QuoteOutcome result = quote(order, captured);
        audit.record(result);
        return result;
    }

    public static void main(String[] args) {
        // Simulates mutable data at request boundary.
        List<OrderLine> draft = new ArrayList<>(List.of(
            new OrderLine(" java ", 2),
            new OrderLine("FP", 1)
        ));

        OrderSnapshot order = new OrderSnapshot(draft);

        Map<String, BigInteger> livePrices = new HashMap<>();
        livePrices.put("JAVA", BigInteger.valueOf(10_000));
        livePrices.put("FP", BigInteger.valueOf(5_000));

        PricingSnapshot catalog = new PricingSnapshot(
            "v1", livePrices, 1_000, 800
        );

        QuoteOutcome first = quote(order, catalog);
        QuoteOutcome second = quote(order, catalog);

        System.out.println(first.equals(second)); // true

        if (first instanceof Quoted priced) {
            System.out.println(priced.quote().subtotalCents());
            // 25000
            System.out.println(priced.quote().discountCents());
            // 2500
            System.out.println(priced.quote().taxCents());
            // 1800
            System.out.println(priced.quote().totalCents());
            // 24300
        }

        // Caller mutates sources after snapshots were created.
        draft.clear();
        livePrices.put("JAVA", BigInteger.valueOf(99_000));

        System.out.println(quote(order, catalog).equals(first));
        // true: snapshots did not change.

        // Shell performs what does not belong in pure core: auditing.
        QuoteOutcome handled = handle(
            order,
            () -> catalog,
            outcome -> System.out.println("AUDIT: " + outcome)
        );
        System.out.println(handled.equals(first)); // true
    }
}
~~~

### 21.3. Hand-checking arithmetic calculations

Lines:

~~~text
JAVA: 2 × 10,000 = 20,000
FP:   1 ×  5,000 =  5,000
subtotal          = 25,000
discount 10%      =  2,500
after discount    = 22,500
tax 8%            =  1,800
total             = 24,300
~~~

In the program, numbers are **minor currency units** per the illustrative policy, without defaulting to a specific currency. `BigInteger` multiplication, addition, and division yield exact integer values under the chosen rules.

### 21.4. Snapshot boundary: sufficient for this model, does not solve all concurrency

`OrderSnapshot` takes `List<OrderLine>` and runs `List.copyOf`; `OrderLine` holds immutable `String` and `int`. `PricingSnapshot` protects the price map via `Map.copyOf`; keys are `String` and values are `BigInteger`, both immutable.

Consequently, **once snapshots are constructed**, mutating `draft` or `livePrices` does not alter `quote(order,catalog)` outcomes.

However, if another thread mutates `draft` **while** the constructor is copying, or mutates `livePrices` during validation and copying, traversal errors or inconsistent snapshots can occur. In real systems, adapters must construct input snapshots under an appropriate **lock/transaction/immutable-publication protocol**.

### 21.5. Exception boundary

Constructors report invalid data via `IllegalArgumentException`; `quote` returns `MissingSku` when a product lacks a price. These are two illustrative choices:

- **Invalid invariant during model construction:** fail fast in constructors.
- **Expected domain error during quoting:** return the `MissingSku` result branch.

In production, `Result<OrderSnapshot,ValidationErrors>` can accumulate validation errors instead of throwing exceptions. Database/HTTP failures still must be kept distinct from both of the above.

### 21.6. Keeping "no auditing" in the right place

`quote` takes no `AuditSink`, never calls `System.out`, and counts no invocations. `handle` calls `source.current()` then `audit.record(result)`; callers can observe those effects.

If the system needs auditing **only after transaction commit**, or **exactly-once** auditing, the shell workflow must change. Pure `quote` does not ensure commit ordering, rollback, or audit delivery guarantees.

### 21.7. Where is memoization permitted?

`quote` can be memoized by `(OrderSnapshot,PricingSnapshot)` with **immutable keys/values** and designed memory bounds. Do not memoize `handle` and skip `source.current()` or `audit.record`: doing so alters contracted I/O behavior.

If `revision` is treated as a unique price-table identifier in the application, ensure `revision` **is never reused for different contents**. Because the case study includes the price map inside the snapshot, equality compares **actual values**, not just the revision string.

## 22. Java 17/JUnit testing: values, mutation, and effects

For a pure core, tests should do more than verify the final total. A solid test suite also checks:

1. Identical input snapshots yield **identical value outcomes**.
2. Calls do not alter inputs.
3. Outputs retain no mutable aliases from captured data.
4. When source data is mutated **after snapshotting**, results on the old snapshot **do not change**.
5. Domain errors are represented cleanly without causing side effects.
6. The shell is tested independently with fake sources/audits.
7. Edge cases such as empty lists, large numbers, and rounding follow explicit rules.

The example below assumes the test class is in the **same package** as `PureExecutionBoundaryDemo`, using configured JUnit Jupiter 5.

### 22.1. Illustrative JUnit test suite

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class PureExecutionBoundaryDemoTest {

    private static PureExecutionBoundaryDemo.OrderSnapshot order() {
        return new PureExecutionBoundaryDemo.OrderSnapshot(
            List.of(
                new PureExecutionBoundaryDemo.OrderLine("java", 2),
                new PureExecutionBoundaryDemo.OrderLine("FP", 1)
            )
        );
    }

    private static PureExecutionBoundaryDemo.PricingSnapshot catalog() {
        return new PureExecutionBoundaryDemo.PricingSnapshot(
            "v1",
            Map.of(
                "JAVA", BigInteger.valueOf(10_000),
                "FP", BigInteger.valueOf(5_000)
            ),
            1_000,
            800
        );
    }

    private static PureExecutionBoundaryDemo.Quote value(
            PureExecutionBoundaryDemo.QuoteOutcome outcome) {
        return ((PureExecutionBoundaryDemo.Quoted) outcome).quote();
    }

    @Test
    void expectedFinancialValues() {
        var quote = value(PureExecutionBoundaryDemo.quote(
            order(), catalog()
        ));

        assertEquals(BigInteger.valueOf(25_000),
            quote.subtotalCents());
        assertEquals(BigInteger.valueOf(2_500),
            quote.discountCents());
        assertEquals(BigInteger.valueOf(1_800),
            quote.taxCents());
        assertEquals(BigInteger.valueOf(24_300),
            quote.totalCents());
    }

    @Test
    void sameValueSnapshotsProduceEqualOutcomes() {
        var a = PureExecutionBoundaryDemo.quote(order(), catalog());
        var b = PureExecutionBoundaryDemo.quote(order(), catalog());

        assertEquals(a, b);
        // Same identity not required; Quote is a value object.
    }

    @Test
    void mutableSourceChangesDoNotChangeOldSnapshots() {
        var mutableLines = new ArrayList<>(List.of(
            new PureExecutionBoundaryDemo.OrderLine("JAVA", 2)
        ));
        var mutablePrices = new HashMap<String, BigInteger>();
        mutablePrices.put("JAVA", BigInteger.valueOf(10_000));

        var capturedOrder =
            new PureExecutionBoundaryDemo.OrderSnapshot(mutableLines);
        var capturedCatalog =
            new PureExecutionBoundaryDemo.PricingSnapshot(
                "v1", mutablePrices, 0, 0
            );

        var before = PureExecutionBoundaryDemo.quote(
            capturedOrder, capturedCatalog
        );
        mutableLines.clear();
        mutablePrices.put("JAVA", BigInteger.valueOf(99_000));

        var after = PureExecutionBoundaryDemo.quote(
            capturedOrder, capturedCatalog
        );
        assertEquals(before, after);
        assertEquals(BigInteger.valueOf(20_000),
            value(after).totalCents());
    }

    @Test
    void resultCollectionCannotBeChangedThroughSnapshot() {
        var captured = order();

        assertThrows(UnsupportedOperationException.class,
            () -> captured.lines().clear());
        assertEquals(2, captured.lines().size());
    }

    @Test
    void missingSkuIsAnExplicitDomainOutcome() {
        var unknown = new PureExecutionBoundaryDemo.OrderSnapshot(
            List.of(new PureExecutionBoundaryDemo.OrderLine(
                "UNKNOWN", 1
            ))
        );

        assertEquals(
            new PureExecutionBoundaryDemo.MissingSku("UNKNOWN"),
            PureExecutionBoundaryDemo.quote(unknown, catalog())
        );
    }

    @Test
    void emptyOrderHasZeroTotal() {
        var empty = new PureExecutionBoundaryDemo.OrderSnapshot(
            List.of()
        );

        var quote = value(PureExecutionBoundaryDemo.quote(
            empty, catalog()
        ));
        assertEquals(BigInteger.ZERO, quote.totalCents());
        assertEquals(BigInteger.ZERO, quote.taxCents());
    }

    @Test
    void largeIntegerArithmeticDoesNotOverflowLong() {
        BigInteger huge = BigInteger.TEN.pow(40);
        var prices = new PureExecutionBoundaryDemo.PricingSnapshot(
            "huge", Map.of("X", huge), 0, 0
        );
        var large = new PureExecutionBoundaryDemo.OrderSnapshot(
            List.of(new PureExecutionBoundaryDemo.OrderLine(
                "X", Integer.MAX_VALUE
            ))
        );

        var actual = value(PureExecutionBoundaryDemo.quote(
            large, prices
        ));

        assertEquals(
            huge.multiply(BigInteger.valueOf(Integer.MAX_VALUE)),
            actual.totalCents()
        );
    }

    @Test
    void discountAndTaxUseDeclaredIntegerRoundingPolicy() {
        var one = new PureExecutionBoundaryDemo.OrderSnapshot(
            List.of(new PureExecutionBoundaryDemo.OrderLine("X", 1))
        );
        var prices = new PureExecutionBoundaryDemo.PricingSnapshot(
            "round",
            Map.of("X", BigInteger.valueOf(11)),
            3_333,
            800
        );

        var result = value(PureExecutionBoundaryDemo.quote(
            one, prices
        ));

        // 11 × 3333 / 10000 = floor(3.6663) = 3
        // net = 8; tax = floor(8 × 800 / 10000) = 0
        assertEquals(BigInteger.valueOf(3),
            result.discountCents());
        assertEquals(BigInteger.valueOf(8),
            result.totalCents());
    }

    @Test
    void shellEffectsAreExplicitAndCoreDoesNotPerformThem() {
        var loadCalls = new AtomicInteger();
        var auditCalls = new AtomicInteger();

        PureExecutionBoundaryDemo.PricingSource source = () -> {
            loadCalls.incrementAndGet();
            return catalog();
        };

        PureExecutionBoundaryDemo.AuditSink audit =
            outcome -> auditCalls.incrementAndGet();

        var first = PureExecutionBoundaryDemo.quote(
            order(), catalog()
        );
        var second = PureExecutionBoundaryDemo.handle(
            order(), source, audit
        );

        assertEquals(first, second);
        assertEquals(1, loadCalls.get());
        assertEquals(1, auditCalls.get());
    }

    @Test
    void invalidInputFailsDuringModelConstruction() {
        assertThrows(IllegalArgumentException.class,
            () -> new PureExecutionBoundaryDemo.OrderLine(" ", 1));
        assertThrows(IllegalArgumentException.class,
            () -> new PureExecutionBoundaryDemo.OrderLine("X", 0));
        assertThrows(IllegalArgumentException.class,
            () -> new PureExecutionBoundaryDemo.PricingSnapshot(
                "v1", Map.of(), -1, 0
            ));
    }
}
~~~

### 22.2. What is *not* proven by this test suite?

These tests **do not** prove:

- That the JVM never allocates objects or triggers GC.
- That two calls to `quote` use the same reference or identical CPU instruction counts.
- That HTTP/database systems provide transactions or exactly-once auditing.
- That source data modified concurrently during snapshot construction stays consistent.
- That all multithreaded schedules are race-free in infrastructure layers.
- That runtime cost stays below SLA or memory never grows.

Those properties have their own **contracts and verification tools**: integration testing, stress/concurrency analysis, profilers, benchmarks, transaction tests, or security audits.

### 22.3. Oracles must be independent of actuals

An assertion:

~~~java
var result = PureExecutionBoundaryDemo.quote(order(), catalog());
assertEquals(result, result);
~~~

provides no useful evidence. It merely compares an object with itself. Expected values must be **hand-calculated** or produced by an independent reference implementation, like `24_300` in the quote example.

### 22.4. Verifying inputs are not mutated

With `OrderSnapshot` holding immutable `Line`s, callers cannot mutate structure while using it. Yet for APIs accepting a `List<MutableOrderLine>` directly, tests must:

~~~text
snapshot source state into immutable DTO
call the function
compare every field and source order before/after
mutate source after the call
verify published result did not change
~~~

A test doing `before = source` and comparing `before.equals(source)` can pass even if `source` was mutated, because both variables hold **the same reference**.

## 23. Property-based and metamorphic testing for pure cores

Example-based tests are helpful yet struggle to cover every quantity and SKU combination. Property-based testing generates many valid inputs; metamorphic testing verifies **relations that must hold** when inputs are transformed.

### 23.1. Property: same values yield same results

~~~text
For all valid OrderSnapshot o, PricingSnapshot p:
  quote(o,p) == quote(o,p)
  quote(copyByValue(o), copyByValue(p)) == quote(o,p)
~~~

This is **value equality**, not forcing `==` identity. Tests should build separate instances with identical contents to catch implementations accidentally relying on reference identity.

### 23.2. Property: mutating mutable sources post-snapshot does not alter results

~~~text
given mutableOrder, mutablePrices
  o = snapshot(mutableOrder)
  p = snapshot(mutablePrices)
  before = quote(o,p)

when
  mutate mutableOrder
  mutate mutablePrices

then
  quote(o,p) == before
~~~

If the computation reads live global prices instead of the passed `PricingSnapshot`, this property helps uncover the hidden dependency.

### 23.3. Property: summing order lines in any order

In this case study, `Quote` stores only monetary totals and revision, **not line order**. When every SKU exists in the catalog:

~~~text
quote(permutation(order.lines), catalog)
  == quote(order.lines, catalog)
~~~

This holds because:

- Subtotal uses exact `BigInteger` addition.
- Discount and tax apply after subtotal is computed.
- Per-line rounding is not applied.

**Limitation:** if a SKU is missing, the `MissingSku` branch returns **the first missing SKU in line order**. With multiple missing SKUs, permuting lines changes which `MissingSku` is returned. Hence the property must be **restricted to inputs where all SKUs are valid**, or the error policy changed to return a sorted list of missing SKUs.

### 23.4. Metamorphic relation: adding a line when discount/tax are zero

If `discountBps=0`, `taxBps=0`, all SKUs exist, and a line with price `u` and quantity `q` is added:

\[
\operatorname{total}(order+[line])
=\operatorname{total}(order)+u \times q.
\]

When discount/tax apply with rounding on the **total**, that simple additive relation no longer holds for every input: adding a line can shift **the overall rounding step**.

### 23.5. Test laws without depending on timing

Purity tests should compare **values and observable state** instead of asserting:

~~~text
quote must always run under 1 ms
quote must allocate zero objects
quote must use exactly 1 thread
quote must invoke lambda exactly N times
~~~

Those are not general pure-function laws. If performance or thread counts are part of an SLA, write dedicated benchmark/operational tests with environment-appropriate thresholds.

### 23.6. Mutation testing for pure/impure boundaries

Small *mutants* worth testing against:

| Correct implementation | Buggy mutant | Test that can catch it |
| --- | --- | --- |
| `List.copyOf(lines)` | Retain mutable source List | Source-mutation snapshot test |
| `Map.copyOf(prices)` | Retain live map | Price-mutation test |
| `quote` uses `catalog` | Uses global live price | Repeatability/snapshot test |
| `quote` does not audit | Calls audit inside mapper | Fake side-effect test |
| Proper `Math`/`BigInteger` | Uses `double`, wrong rounding | Numeric/large-input/rounding test |
| `MissingSku` when absent | Returns default 0 total | Error-branch test |
| `handle` audits once | Audits twice | Shell call-count test |

Mutation testing does not prove every property: some mutants are semantically equivalent, and aliasing-specific mutants may need manual writing. Its main value is verifying whether tests **catch the contract deviations we care about**.

## 24. Table of common misconceptions about purity

| Misconception | Accurate understanding |
| --- | --- |
| "A function returning the same value is pure." | Must also check logging, counters, mutation, I/O, and hidden dependencies. |
| "Object allocation means impure." | Allocation is a runtime mechanism; purity inspects observations permitted by the contract. |
| "Allocation is never observable." | Identity, memory limits, timing, profilers, or side channels can distinguish executions. |
| "`final` makes objects deeply immutable." | Final fields block reassigning references; child objects can still be mutable. |
| "`record` creates deeply immutable objects automatically." | Records do not deep-copy components like List/Map/arrays. |
| "Using Streams/lambdas is pure." | Callbacks can call setters, perform I/O, or read external state. |
| "Only loop-free code counts as FP." | Local mutation that never escapes can implement pure behavior. |
| "Exceptions make purity impossible." | Distinguish partial functions, expected error branches, and exception effects; observation contracts govern. |
| "Pure functions are always total." | A function can be undefined for some inputs or fail to terminate. |
| "Pure functions are always fast and need no resource limits." | Purity itself gives no performance/termination/memory guarantees. |
| "Simply DI-ing a `Clock` makes a function pure." | Calling `Clock.instant()` on a live clock still depends on time. |
| "Using a seed makes every random operation pure." | Mutable PRNGs retain state; state/seed must be modeled consistently. |
| "Wrapping a map in `Map.copyOf` makes a deep snapshot." | Values holding mutable objects can still be modified. |
| "Immutable snapshots are always atomic when sources have writers." | Shared locks/transactions or immutable publication are required. |
| "`ConcurrentHashMap` makes any cached computation right." | Keys/values can be mutable, dependencies missing, or caches stale. |
| "Memoization never changes behavior." | Can alter identity, effect counts, exception policies, resources, or freshness. |
| "Turning every `Optional.empty` into errors controls effects." | Optional describes 0/1 value; domain and infrastructure errors need separate models. |
| "Inside `map`, callbacks always run once per element." | Lazy evaluation/short-circuiting and optimizations can skip unneeded callbacks. |
| "`forEachOrdered` makes all parallel steps run sequentially." | It orders the terminal action, not the entire pipeline onto one thread. |
| "Floating-point addition can always be regrouped bit-for-bit." | Floating-point arithmetic is not strictly associative. |
| "If two calculations match on `int`, they also match with `addExact`." | One wraps around while the other can throw exceptions. |
| "Passing JUnit tests prove zero data races." | Concurrency also depends on unobserved thread interleavings. |
| "A pure core guarantees exactly-once database writes." | Transactions, idempotency, and retries belong to the imperative shell. |
| "If results match, timing side channels are harmless." | Sensitive systems need dedicated timing security policies. |
| "All JVM optimizations are predictable from source code." | JITs and runtimes may choose different strategies within language specs. |

### 24.1. The single most important review question

Instead of asking "is this a pure function or not?" as an absolute label, ask:

> **Within what observation scope can this computation be replaced with its result without changing behavior?**

If the answer must exclude clocks, networks, alias mutations, identity, or effect ordering, document **those conditions and boundaries explicitly**. That is how to use the concept of purity accurately.

## 25. Practice exercises with worked solutions

### Exercise 1 — Same return value, different side effect

~~~java
static int f() { return 5; }

static int g() {
    System.out.println("called");
    return 5;
}
~~~

**Question:** Can `g()` be replaced with `f()` in every context?

**Solution:** No. If the context observes `stdout`, `g()` prints a line while `f()` does not. They share the same return value yet are not observationally equivalent in a model with console output.

### Exercise 2 — A computation using a clock

~~~java
static boolean expired(Instant expiry) {
    return Instant.now().isAfter(expiry);
}
~~~

**Question:** How do we create a pure core?

**Solution:**

~~~java
static boolean expired(Instant now, Instant expiry) {
    return now.isAfter(expiry);
}
~~~

The outer layer captures `now` **once** and passes it into the core; `Instant` is immutable. `Clock` can improve testability, yet **calling a live clock inside the core** remains a time dependency.

### Exercise 3 — Hidden input via configuration

A method `tax(amount)` reads `System.getenv("TAX_RATE")` on each call. Why is it impure under signature `amount -> total`?

**Solution:** The output depends on an environment external to `amount`; across processes/deployments or policy updates, configuration values can differ. Make the **tax rate/policy snapshot** an explicit parameter, and perform config reads at the boundary.

### Exercise 4 — Local mutation

~~~java
static List<Integer> doubled(List<Integer> values) {
    List<Integer> tmp = new ArrayList<>();
    for (int n : values) {
        tmp.add(n * 2);
    }
    return List.copyOf(tmp);
}
~~~

**Question:** Does `tmp.add` necessarily make the function impure?

**Solution:** No. `tmp` is mutable state **existing solely within the call**, never shared or leaked, and the output is a structurally immutable list of immutable `Integer`s. With stable inputs, the function does not mutate the source. Distinguish local implementation mutation from observable side effects.

### Exercise 5 — Aliasing leaks mutation

~~~java
static List<String> sort(List<String> input) {
    input.sort(String::compareTo);
    return input;
}
~~~

**Solution:** The function mutates a caller-owned source and returns the same reference. If the contract requires a sorted copy without altering input, use `input.stream().sorted().toList()` and test source state before/after.

### Exercise 6 — Immutable structure yet mutable elements

Given `List<MutableItem>` and `.stream().toList()`. After creating the output, the caller modifies a source `MutableItem`'s `quantity` field. Does the output change?

**Solution:** It can change, because the output list holds **the same element references**. `toList()` does not deep-copy. Convert each element to an immutable value object before building the list if a snapshot is needed.

### Exercise 7 — Identity and memoization

~~~java
record P(int x) {}
static P p() { return new P(1); }
~~~

If caching `p()` and returning the exact same object for all calls, what can differ?

**Solution:** Record `.equals` stays equal, yet reference checks `a == b` can differ. Thus memoization preserves **value-based** semantics when identity is not contracted; do not claim equivalence across every Java context.

### Exercise 8 — A deterministic arithmetic error

Can `Math.addExact(Integer.MAX_VALUE,1)` be considered a computation independent of external state?

**Solution:** Yes, it throws `ArithmeticException` deterministically from its inputs without reading clocks or mutating external state. Yet it returns no normal `int` value on that input; distinguish **pure**, **total**, and **exceptions being observable effects**. If the API requires totality, return an explicit Result/Failure type.

### Exercise 9 — Wraparound and checked arithmetic

Compare `Integer.MAX_VALUE+1` with `Math.addExact(Integer.MAX_VALUE,1)`.

**Solution:** The `+` expression yields `Integer.MIN_VALUE` per Java semantics; `addExact` throws `ArithmeticException`. Do not substitute one for the other because their contracts differ on overflowing inputs.

### Exercise 10 — Floating-point

~~~java
double a = 1e16, b = -1e16, c = 1;
~~~

**Question:** Does `(a+b)+c` always equal `a+(b+c)`?

**Solution:** No. Ordinarily they produce `1.0` and `0.0`. `double` addition is not strictly associative; parallel reductions or reassociation can yield different values depending on grouping.

### Exercise 11 — Lazy stream

~~~java
long n = List.of(1,2,3).stream()
    .peek(System.out::println)
    .count();
~~~

**Question:** Can this be used to guarantee printing three lines?

**Solution:** No. With a known-size source, `count()` can compute the result without traversing through `peek`. Mandatory side effects must not sit in intermediate callbacks expecting fixed execution counts.

### Exercise 12 — Short-circuiting

Does `values.stream().anyMatch(x -> x > 10)` necessarily test every element?

**Solution:** No. It can stop early once a matching element is found. With pure predicates, this leaves the boolean result unchanged; with predicates writing to a database or updating state, skipped calls change effects.

### Exercise 13 — Is immutability enough for thread safety?

~~~java
record Config(Map<String, String> values) {}
~~~

Are two threads sharing `Config` definitely safe if one thread mutates the original map?

**Solution:** No. The record holds the map reference; copying/immutable publication or synchronization is needed. `Map.copyOf` protects structure yet does not create an atomic snapshot if the source is mutated concurrently during copying.

### Exercise 14 — Versioning and consistency

A cache key is `(sku,version=3)`, yet the mapper reads the latest price from version 4. Under what model can the cache return wrong answers?

**Solution:** The calculation depends on **the price actually read**, not just the key's version. The mapper must compute from **the snapshot matching version 3** or the key must match the snapshot actually used. A thread-safe map does not fix a missing dependency.

### Exercise 15 — Is `Optional` enough for all errors?

A repository can return an entity, find no entity, or hit a database error. Should `Optional<Entity>.empty()` be used for both of the last two cases?

**Solution:** No. Empty can represent a successful query finding no entity; database errors are infrastructure failures needing contracted exceptions or `Result`. Never turn failures into absence merely for a cleaner return type.

### Exercise 16 — Functional core and shell

A function fetches a price table over HTTP, calculates a total, and sends an email. Split into steps.

**Solution:** The shell fetches a **price-table snapshot**, decodes/validates inputs, invokes pure `quote(orderSnapshot,pricingSnapshot)`, receives `Quoted` or `MissingSku`, and then orchestrates HTTP response, persistence, and email delivery **under transaction/idempotency policies**. The core does not touch clocks, network, logs, or emails.

### Exercise 17 — Choosing rounding rules

In the case study, an item costs 11 minor units, with 3333 bps discount and 800 bps tax. What is the result?

**Solution:** Discount = `floor(11*3333/10000)=3`; after discount = `8`; tax = `floor(8*800/10000)=0`; total = `8`. This is an illustrative rule, not automatically a legal standard for every tax regime.

### Exercise 18 — SKU without a price

`quote(order,catalog)` receives SKU `"UNKNOWN"` missing from the map. Should it return `0` to still yield a `Quote`, or report an error?

**Solution:** Under the case study's contract, it returns **`MissingSku("UNKNOWN")`**. Turning it into a `0` total alters semantics and can mask configuration errors.

### Exercise 19 — Permuting order line sequence

If every SKU in the cart has a price, does reversing line order change `Quote`?

**Solution:** Not in the case study's model: subtotal sums with exact `BigInteger`, discount/tax apply after the total, and `Quote` holds only totals and revision. **However, if multiple SKUs are missing**, reversing lines can make `MissingSku` return a different missing SKU; properties must restrict to valid domains.

### Exercise 20 — Effectful shell

`handle` calls `PricingSource.current()` and `AuditSink.record()`. Are two calls to `handle` with the same `OrderSnapshot` guaranteed observationally equivalent to one call?

**Solution:** No. The source may return a different snapshot, and auditing runs a second time. Only `quote` on **the same two immutable snapshots** carries a pure value contract.

### Exercise 21 — Source mutated during snapshot capture

One thread copies a price map via `Map.copyOf` while another thread updates the underlying `HashMap`. Is the snapshot guaranteed to represent one complete valid version?

**Solution:** No. `HashMap` lacks an unsynchronized concurrent update/traversal contract, and `Map.copyOf` does not replace a shared lock/transaction. Data must be captured under a consistent protocol or received as an already-published immutable snapshot.

### Exercise 22 — Resource behavior

Two algorithms produce the same list by value, yet one throws `OutOfMemoryError` on very large inputs. Can they be called completely runtime-equivalent?

**Solution:** No. They can be **value-equivalent over domains with sufficient resources**, yet differ in heap consumption and failure behavior under execution limits. Separate resource-contract tests/benchmarks are required.

### Exercise 23 — Side channels

An authentication algorithm always returns the right `true/false`, yet its runtime depends on the index of the first mismatched secret character. Are boolean tests enough to prove safety?

**Solution:** Not yet. Timing can be an **observable channel** in a security model. Verifying constant-time/timing behavior requires specialized design and evaluation, never inferred from value purity of outputs.

### Exercise 24 — Optimization trade-offs

Can `quote` be replaced with a version using a local mutable `BigInteger` accumulator variable and caching without changing meaning?

**Solution:** `BigInteger` itself is immutable; a locally reassigned accumulator variable or private intermediate structure can be used provided every operation preserves **exact arithmetic, error policies, and snapshots**, leaks no mutable aliases, and callers observe only published results. Memoization requires stable keys/values and must consider identity, freshness, and resources. "Faster" alone does not justify breaking a contract.

## 26. Purity-boundary checklist

Before calling a function pure or refactoring toward FP goals, check:

1. **What are the real inputs?** Are there hidden clocks, randomness, config, databases, locales, user/tenant info, or global state?
2. **Do identical input values give identical return values and domain error branches?**
3. **Are there side effects observable by callers?** Logging, metrics, I/O, mutation, event emission?
4. **Does it mutate caller-owned objects?** Lists, Maps, nested objects, arrays, ORM entities?
5. **Are mutable aliases retained inside outputs or cached values?**
6. **Were input snapshots created consistently prior to computation?**
7. **Is `record`/`final` being confused with deep immutability?**
8. **Must object identity be preserved, or only value equality?**
9. **Does memoizing/canonicalizing objects alter identity that contracts allow observing?**
10. **Are totality, termination, and runtime errors distinguished from purity?**
11. **Are there arithmetic overflows, floating-point issues, rounding rules, or unstable comparators?**
12. **Does logic rely on callback order in `map`/`filter`/`peek` or invocation counts?**
13. **Are there side effects in Stream intermediate operations?** Short-circuiting or lazy optimizations?
14. **Do parallel reductions have appropriate associative identities/combiners?**
15. **Are there special output/side-effect ordering needs?** Encounter order or timestamps?
16. **Is mutable data shared across threads?** Races, visibility, atomic snapshots?
17. **Is an injected `Clock`/`Random`/`Repository` treated as if it were immutable input?**
18. **Does the core read external resources directly, or did the shell provide immutable data?**
19. **Are domain errors moved into result types when fitting?** Are infrastructure errors swallowed?
20. **Are pure-core tests separated from I/O, transaction, and audit tests?**
21. **Are source before/after checks, alias isolation, and immutable outputs tested?**
22. **Are properties tested across generated inputs within valid domains?**
23. **Are effect tests used to catch unintended logging/clock/database access?**
24. **If caching exists, do keys cover all dependencies and are values safe to share?**
25. **Are memory, time, recursion depth, cache size, and p99 latency bounded?**
26. **Are there security side channels?** Specific timing or access-pattern constraints?
27. **Have the guaranteed observation levels been documented?** Values, exceptions, ordering, state, resources, or I/O?

## 27. Summary: pure in the model, transparent about execution

Purity does not mean the JVM uses no CPU, performs no allocations, never triggers GC, or always finishes in constant time. It means: **for explicitly defined inputs and observations**, the computation is unaffected by call history or external state, and produces no side effects that alter program behavior.

~~~text
                 REAL WORLD / RUNTIME
       Clock, DB, network, memory, threads
                       |
             IMPERATIVE SHELL
         Capture values, handle errors/I-O
                       |
               immutable snapshots
                       |
                       v
                 FUNCTIONAL CORE
        f(inputValues) -> outputValues
          map / fold / compose / ADT
                       |
                       v
           deterministic domain result
                       |
             IMPERATIVE SHELL
        Commit, audit, encode, publish
~~~

To reason accurately, distinguish **identical return values** from **observational equivalence**; **side-effect-free functions** from **total functions**; **value-level immutability** from **observable identity/aliases**; and **mathematical correctness** from **running within finite resources**.

In Java, local mutation, `Stream`, caches, JIT compilation, concurrency, and object allocation all have a place in an FP-informed design, provided optimizations **do not break contracts callers are entitled to rely on**. There is no need to erase imperative code; place side effects at **named, protocolized, tested, and accountable boundaries**.

**Key takeaway:** model dependencies as **immutable input data**, use pure functions to decide **domain values and domain errors**, and let the outer layer manage **execution, resources, and I/O**. That enables applications to be simultaneously **easy to reason about under Functional Programming** and **faithful to the real runtime behavior of the JVM and software systems**.
