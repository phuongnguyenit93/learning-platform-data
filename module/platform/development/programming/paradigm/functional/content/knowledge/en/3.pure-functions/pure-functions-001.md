# Pure functions: input-dependent results and no side effects

One of the foundational ideas of **functional programming** is writing programs using value transformations that can be reasoned about independently. When reading `calculateTotal(items, discount)`, ideally we know the result from the arguments and the calculation rules, without needing to know which APIs the program called beforehand, how cached data just changed, or what time the system clock currently reads.

That is the spirit of a **pure function**. A function is considered pure within a defined observation contract when:

1. **The return value depends only on the values of the provided inputs**: the same valid inputs yield the same semantic result, without depending on hidden external state.
2. **It causes no observable side effects**: calling the function does not modify state outside the computation, nor does it perform I/O or unintended interactions.

```java
static int square(int x) {
    return x * x;
}

System.out.println(square(3)); // 9
System.out.println(square(3)); // 9
```

`square` takes an `int`, computes a value, and returns an `int`, without modifying any state outside the call. By contrast, a function that both computes a value and writes logs, modifies a global variable, or reads values from a database is no longer a mapping based solely on its arguments in the sense above.

This lesson belongs to the **Purity** chapter of the **FUNCTIONAL_PROGRAMMING** module. It lays the foundation for other topics: immutable data, higher-order functions, composition, recursion, lazy evaluation, reasoning about side effects, and applying types such as Functor/Monad. The focus here is **understanding the contract of pure functions at the language and design level**, not absolutizing a particular syntax or advocating the removal of all I/O from an application.

## 1. Learning objectives

After this lesson, you will be able to:

1. State the **two conditions** for a function to be considered pure: input dependence and absence of observable side effects.
2. Distinguish **purity** from **determinism** and from simply "not using setters".
3. Recognize that reading the clock, randomness, global variables, files, databases, and hidden configuration also makes results depend on the environment.
4. Explain **referential transparency** and its limits in Java regarding object identity.
5. Distinguish **non-leaking local state mutation** from externally observable data mutation.
6. Understand the role of immutable data, defensive copying, and ownership when designing pure functions.
7. Separate pure computations from I/O, logging, time, randomness, and storage operations with clear boundaries.
8. Represent absence/failure using return values or exceptions according to the contract, rather than hiding errors in ambiguous branches.
9. Compose pure transformations using methods, lambdas, `Function`, `Stream.map`, and `flatMap`.
10. Write JUnit tests for determinism, input non-mutation, and basic properties.
11. Know when memoization, parallel processing, or lazy evaluation can be used, and why each still has its own preconditions.
12. Make pragmatic decisions: keep a pure functional core where beneficial, and **intentionally manage effects** at application boundaries.

## 2. Definition via a mathematical model

From a mathematical perspective, a function is denoted:

\[
f:A\rightarrow B
\]

Each value \(a\in A\) is mapped to a result \(b\in B\) according to a fixed rule.

For an ideal pure function, we can regard:

\[
f(a)=b
\]

and replace a call `f(a)` with `b` in compatible places without changing the **observable meaning of the program**.

A Java function close to that model:

```java
static long calculateArea(long width, long height) {
    if (width < 0 || height < 0) {
        throw new IllegalArgumentException("Negative dimension");
    }
    return Math.multiplyExact(width, height);
}
```

For two valid arguments, the result depends only on `width` and `height`. There is no external state change. This example has a policy of throwing an exception for invalid inputs or overflow; we will distinguish **purity over a valid domain** and error handling later.

### Model of a function with hidden state

A computation relying on global variables or external state can be modeled more closely as:

\[
g(a,S)=(b,S')
\]

where `S` is the system state at call time and `S'` is the state after the call.

If `g` **reads** external state to determine `b`, the same `a` can yield two different results when `S` changes. If `g` **writes** to external state, it also produces a side effect `S'≠S`.

Extracting state into an explicit argument:

\[
h(a,S)=b
\]

can make the **computation** part pure, provided `S` is represented as an immutable value within the contract and the function itself produces no observable effects.

## 3. First examples: pure vs. impure

### Pure function

```java
static int applyPercentDiscount(int price, int percent) {
    if (price < 0 || percent < 0 || percent > 100) {
        throw new IllegalArgumentException("Invalid discount");
    }
    return price - (price * percent / 100);
}
```

With `price=200` and `percent=10`, the function returns `180`. It does not call a database, does not modify any external variable, and does not depend on time.

**Arithmetic note:** the `int` multiplication expression can overflow before division. This example illustrates a basic computation contract; with real monetary data, appropriate value ranges and numeric types/overflow checks must be chosen. A function can be **pure yet business-incorrect**.

### Impure function due to writing external state

```java
final class CartCounter {
    static int totalCalls = 0;

    static int calculate(int price, int percent) {
        totalCalls++; // Side effect.
        return price - price * percent / 100;
    }
}
```

On each call, `totalCalls` changes. Even though the arithmetic result may be identical for the same arguments, the call creates an **observable state change**.

### Impure function due to reading external state

```java
final class DiscountPolicy {
    static int currentPercent = 10;

    static int calculate(int price) {
        return price - price * currentPercent / 100;
    }
}
```

With the same `price=200`, the result changes when `currentPercent` is modified from `10` to `20`. The data affecting the result does not appear in the signature `calculate(int price)`.

Converting it into a pure function with explicit inputs:

```java
static int calculate(int price, int percent) {
    return price - price * percent / 100;
}
```

Now the caller must supply `percent`. Fetching the current discount policy can still be effectful, but it is placed outside the computation.

## 4. The two conditions are independent

A function can **always return the same value** yet still be impure because it produces a side effect.

```java
static int alwaysTen() {
    System.out.println("Called");
    return 10;
}
```

`alwaysTen()` always returns `10`, but each call writes an extra line to the console. If two calls are replaced with the literal `10`, the number of printed lines changes. Therefore, it lacks full referential transparency.

Conversely, a function can **write nothing** yet still be impure because it reads an external value:

```java
static long currentTime() {
    return System.currentTimeMillis();
}
```

No mutation is performed by the function, yet the result does not depend solely on its arguments; it depends on the system clock at call time.

| Case | Output depends only on input? | No side effects? | Pure? |
| --- | --- | --- | --- |
| `square(4)` with `int` | Yes | Yes | Yes |
| Function returning `10` and printing a log | Yes | No | No |
| Function reading the current time | No | Yes for a plain read | No |
| Function reading and incrementing a global counter | No | No | No |
| Function taking `price` and `percent`, returning new price | Yes within valid domain | Yes | Yes |
| Function mutating a passed-in `List` | May compute a deterministic result | No | No |

Both **absence of side effects** and **output depending solely on input** must be checked. Verifying one condition does not automatically prove the other.

## 5. Referential transparency

An expression is referentially transparent when it can be replaced with its resulting value without changing the behavior considered observable by the contract.

```java
static int twice(int x) {
    return x * 2;
}

int a = twice(5) + twice(5);
int b = 10 + 10;
```

If `twice` is pure, `a` and `b` are equivalent in arithmetic outcome. This is the basis for local reasoning, computational optimization, and result reuse.

### Example breaking referential transparency due to side effects

```java
static int nextCounter() {
    return Counter.next();
}
```

Suppose `Counter.next()` increments and returns a global counter. When writing:

```java
int result = nextCounter() + nextCounter();
```

we cannot replace both calls with a single value while preserving both the number of counter updates and the result. This is a classic example of **execution-order dependence**.

### Java limitation: object identity and observations beyond value

Consider the function:

```java
record Point(int x, int y) {}

static Point origin() {
    return new Point(0, 0);
}
```

Each call can create **a distinct object by reference** even though they are equal under `equals`:

```java
Point p = origin();
Point q = origin();

System.out.println(p.equals(q)); // true
// Do not require p == q to be true.
```

If callers rely on `==`, `System.identityHashCode`, monitor locks, or identity information, replacing a call with an existing object **can alter observable behavior**. When applying pure-function reasoning in Java, we usually define **equivalence by value and domain contract**, while avoiding reference identity as business meaning for value objects.

Do not claim that every Java snippet creating a new object satisfies *absolute* referential transparency under every observation mechanism the language allows. This precision matters when analyzing aliasing, caching, and concurrency.

## 6. Reading external variables can also break purity

Many people only look for `set`, `add`, or `++` to detect side effects. However, **depending on hidden values** is also a risk.

```java
final class TaxConfig {
    static double rate = 0.08;

    static double withTax(double subtotal) {
        return subtotal * (1.0 + rate);
    }
}
```

`withTax(100.0)` can yield different results if `rate` changes elsewhere. The signature does not show the reader that `rate` is an input to the calculation.

Replace with:

```java
static double withTax(double subtotal, double rate) {
    return subtotal * (1.0 + rate);
}
```

The computation now receives all necessary inputs; the caller is responsible for obtaining the configuration value at the boundary. For exact monetary amounts, use an appropriate numeric type/unit, such as `BigDecimal`, rather than defaulting to `double`.

### Read state can be hidden in an instance field

```java
final class PriceCalculator {
    private int rate;

    PriceCalculator(int rate) {
        this.rate = rate;
    }

    int calculate(int price) {
        return price + price * rate / 100;
    }

    void changeRate(int rate) {
        this.rate = rate;
    }
}
```

`calculate` writes nothing, yet the receiver `this` has mutable state. Calling it with the same `price` argument after `changeRate` can produce a different result.

An **immutable** instance with `final` fields, all-immutable components, and constructor validation can be a way to fix dependencies explicitly in an object. However, one must inspect the **entire referenced graph**, not just the `final` keyword alone.

## 7. Immutable data supports pure functions

When passing a mutable `List`, a function can observe two different states across two calls with the same **reference**:

```java
import java.util.ArrayList;
import java.util.List;

static int total(List<Integer> values) {
    return values.stream().mapToInt(Integer::intValue).sum();
}

List<Integer> mutable = new ArrayList<>(List.of(2, 3));

System.out.println(total(mutable)); // 5
mutable.add(10);
System.out.println(total(mutable)); // 15
```

`total` does not directly modify `mutable`, yet the input **changed in value**. One should not rely on the same object reference representing the same input under the mathematical definition of a function.

### Clarifying the contract

- The caller provides a `List` that is not modified during the call.
- Or the function accepts an **immutable snapshot**.
- Or an ownership/synchronization protocol is applied so there is no concurrent mutation.
- If only a single pass is needed without retaining a reference, a caller passing a mutable list may be acceptable under a contract of no concurrent modification.

```java
List<Integer> stable = List.copyOf(mutable);

System.out.println(total(stable)); // 15
mutable.add(20);
System.out.println(total(stable)); // 15
```

`List.copyOf` protects the **structure** of the list; it does not deep-copy element objects. Because the example uses immutable `Integer`, the result can be treated as a value snapshot within this scope.

## 8. `final` does not mean deep immutability

```java
import java.util.ArrayList;
import java.util.List;

final List<String> names = new ArrayList<>();
names.add("An"); // Valid.
```

`final` only prevents reassigning `names`; it does not prevent `add` or `clear`.

Even with a record:

```java
record Team(List<String> members) {}

List<String> source = new ArrayList<>(List.of("An"));
Team team = new Team(source);

source.add("Bình");
System.out.println(team.members()); // [An, Bình]
```

The reference record component has a final field, yet the underlying list remains mutable.

A record with structural defense:

```java
import java.util.List;
import java.util.Objects;

record Team(List<String> members) {
    Team {
        members = List.copyOf(
            Objects.requireNonNull(members, "members")
        );
    }
}
```

`List.copyOf` keeps the list structure unmodifiable, and `String` is immutable. If elements are mutable JavaBeans, each bean must be mapped to an immutable value object; copying the outer list alone is not enough.

**Pure functions are easier to design when data has stable value semantics**, but not every object with final fields can be assumed immutable.

## 9. A function must not mutably alter observable arguments

```java
import java.util.List;

static void sortInPlace(List<Integer> values) {
    values.sort(Integer::compareTo);
}
```

`sortInPlace` changes the order of the caller's `values`. Even though it returns nothing, it creates an observable effect.

Replace with a function that creates new data:

```java
import java.util.ArrayList;
import java.util.List;

static List<Integer> sortedCopy(List<Integer> input) {
    ArrayList<Integer> copy = new ArrayList<>(input);
    copy.sort(Integer::compareTo);
    return List.copyOf(copy);
}
```

`sortedCopy` creates its own `ArrayList`, sorts **local data**, and returns an unmodifiable result. With immutable `Integer` and a source that does not change during the call, the caller can safely compare input and output values.

### A concrete comparison

```java
List<Integer> before = new ArrayList<>(List.of(3, 1, 2));
List<Integer> after = sortedCopy(before);

System.out.println(before); // [3, 1, 2]
System.out.println(after);  // [1, 2, 3]
```

Creating a new copy is not always the fastest approach, yet at API boundaries it can eliminate execution-order dependencies between callers.

## 10. Does internal mutation break purity?

**Not necessarily.** If a function creates a local mutable structure, uses it to compute a result, and returns only a **non-leaking value** without leaving observable side effects, we can still view the function as pure **in its interface and value relation**.

```java
import java.util.ArrayList;
import java.util.List;

static List<Integer> squares(List<Integer> xs) {
    ArrayList<Integer> result = new ArrayList<>();

    for (int n : xs) {
        result.add(n * n);
    }

    return List.copyOf(result);
}
```

Inside there is `result.add(...)`, but `result` is fresh state owned by the function and is not exposed before being turned into an unmodifiable list. With `xs` having stable values and immutable `Integer`, calling the function does not alter caller state.

### Be careful with "non-leaking"

If `result` is returned directly as a mutable list, the caller can mutate the output. This **does not prove the function modified external state during execution**, but it makes the API less stable when callers share results. Returning an immutable snapshot makes it easier to build function chains with value contracts that are straightforward to reason about.

If a local accumulator references mutable beans from the input, it can still leak write access to those beans. Do not look only at local variables: examine the **reference graph** and ownership.

### Reasonable local optimization

Inside a collector, using `StringBuilder` or an internal mutable accumulator can reduce intermediate objects. **The core can have an imperative implementation while its interface carries pure-function semantics**. Not every `for` loop goes against functional programming.

## 11. What are side effects?

A side effect is a change or interaction observable from outside the return value of a computation.

Examples:

| Operation inside a function | Could it be a side effect? | Why |
| --- | --- | --- |
| Modifying a static field | Yes | Affects other calls or objects |
| Modifying a caller's list | Yes | Caller observes the change |
| Writing logs / `System.out.println` | Yes | Affects an I/O channel |
| Writing a file, making HTTP calls, updating DB | Yes | Interacts with external infrastructure |
| Sending email, writing to a message queue | Yes | Performs an action outside the computation |
| Reading clock or random | Depends on external state, so impure | Output cannot be determined from args alone |
| Creating a local `int sum` variable and adding | Not under a value contract | Mutation does not leak outside |
| Creating a local `ArrayList` and returning an immutable copy | Not necessarily | Can be API-pure if it does not leak |
| Throwing an exception | Requires defining an error policy | See section on partial functions/validation |
| Creating a new immutable object | Not itself a domain side effect | However, identity is observable in Java |

### Reading is not always writing, yet remains a hidden dependency

Reading a database may not modify the database, yet the result varies with DB state. Under the two-condition definition, **performing I/O reads directly inside a function makes its result impure**, even for a "read-only" query.

Sometimes a broader taxonomy includes **environment dependence and I/O interaction** under side effects, not just state mutation. To avoid confusion, always ask **both conditions** of the lesson: does the output depend solely on the inputs, and does the call produce any observable effect?

## 12. Logging is a side effect even without changing the return value

```java
static int doubleAndLog(int value) {
    System.out.println("Doubling " + value);
    return value * 2;
}
```

Two calls to `doubleAndLog(4)` both return `8`, yet also print two lines. If a compiler eliminates one call as though it were a pure computation, the log trace changes.

A design separating computation from I/O:

```java
static int twice(int value) {
    return value * 2;
}

// The orchestration layer performs I/O:
int result = twice(4);
System.out.println("Result: " + result);
```

This is not a rule "forbidding logging". In real systems, logs are vital for operations. The goal is to **know clearly where effects occur** and avoid forcing a pure domain function to double as a log emitter.

### When information needs to be produced for logging

A function can return a value carrying explanatory data:

```java
record Calculation(int value, String explanation) {}

static Calculation explainDouble(int input) {
    return new Calculation(
        input * 2,
        "Multiplied " + input + " by 2"
    );
}
```

The orchestration layer decides whether to use `explanation` for logging, display, or audit storage. The core still produces **data**, without directly touching the console or files.

## 13. The clock: making time an explicit input

Impure:

```java
import java.time.Instant;

static boolean hasExpired(Instant deadline) {
    return Instant.now().isAfter(deadline);
}
```

With the same `deadline`, the result can differ at two points in time.

Pure version:

```java
import java.time.Instant;
import java.util.Objects;

static boolean hasExpired(Instant deadline, Instant now) {
    Objects.requireNonNull(deadline);
    Objects.requireNonNull(now);
    return now.isAfter(deadline);
}
```

The core does not decide **the current time** on its own; the caller passes the value obtained from the boundary.

```java
Instant now = Instant.now(); // Clock read side effect at boundary.

boolean expired = hasExpired(
    Instant.parse("2026-12-31T23:59:59Z"),
    now
);
```

### Clock injection

Java provides `Clock` for testable design:

```java
import java.time.Clock;
import java.time.Instant;

static Instant readNow(Clock clock) {
    return Instant.now(clock);
}
```

Using `Clock.fixed` can make test results deterministic, yet if `Clock` is a system clock then `readNow(clock)` still reads a state source. Making a dependency explicit in the signature **does not automatically turn a clock read into a value-pure function**; the purest approach is to read `Instant` outside and pass it to domain logic.

## 14. Random numbers: passing values or state

Impure:

```java
static int randomCode() {
    return java.util.concurrent.ThreadLocalRandom
        .current()
        .nextInt(1000, 10_000);
}
```

With the same empty input, the generated code can differ. It may be testable under certain conditions, but it is not a pure mapping from arguments.

### Separating random generation from processing

```java
static String formatCode(int code) {
    if (code < 1000 || code > 9999) {
        throw new IllegalArgumentException("Invalid code");
    }
    return "CODE-" + code;
}
```

Orchestration layer:

```java
int generated = java.util.concurrent.ThreadLocalRandom
    .current()
    .nextInt(1000, 10_000);

String label = formatCode(generated);
```

`formatCode` is a pure transformation on `code`, while the random source is declared at the boundary.

### Is passing a seed enough?

A fixed-seed PRNG can yield a repeatable sequence, yet if **a mutable `Random` object** is used:

```java
java.util.Random random = new java.util.Random(7L);

int a = random.nextInt();
int b = random.nextInt();
```

then two `nextInt()` calls read and mutate internal state, producing results that depend on call count. Passing `Random` as an argument **exposes the dependency**, yet does not turn a method calling `nextInt()` into a pure function.

An ideal pure model returns both the **random value and the new state** as immutable values:

\[
next : Seed \rightarrow (Value,NewSeed)
\]

This is a way of thinking about **explicit state threading**, which connects to the State/Monad model in advanced lessons. There is no need to write a custom PRNG for security-sensitive systems just to practice functional style.

## 15. Files, databases, and network: isolating effects at boundaries

A function that both reads a file and counts non-empty lines:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static long countNonEmptyLines(Path path) throws IOException {
    try (var lines = Files.lines(path)) {
        return lines.filter(s -> !s.isBlank()).count();
    }
}
```

It depends on **file contents, permissions, and I/O at call time**. The same `path` can return different results or throw an exception when the file changes.

To obtain pure domain logic, extract the processing part:

```java
import java.util.List;

static long countNonBlank(List<String> lines) {
    return lines.stream()
        .filter(s -> !s.isBlank())
        .count();
}
```

And the boundary part:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

static long countFile(Path path) throws IOException {
    List<String> lines = Files.readAllLines(path);
    return countNonBlank(lines);
}
```

`countNonBlank` is pure when `lines` is a stable value and string elements are non-null; `countFile` remains effectful due to reading the file.

**Trade-off:** `Files.readAllLines` materializes the entire file in memory. For large files, a local Stream can process elements right at the boundary without storing everything; resource optimization does not require forcing every pipeline through an immutable List. **Effect boundaries** and **streaming strategies** are two related yet distinct decisions.

## 16. Pure functions can call other pure functions

An advantage of pure transformations is that they **compose** easily.

```java
static int addVat(int amount, int vatPercent) {
    return amount + amount * vatPercent / 100;
}

static int applyDiscount(int amount, int percent) {
    return amount - amount * percent / 100;
}

static int finalPrice(int basePrice, int discount, int vat) {
    int discounted = applyDiscount(basePrice, discount);
    return addVat(discounted, vat);
}
```

If both helper functions depend only on their inputs and have no side effects, `finalPrice` can also be pure, provided it introduces no hidden dependencies.

### Order still carries business meaning

```java
int a = finalPrice(1000, 10, 10);
```

Applying discount before VAT can differ from applying VAT before discount due to **integer rounding**. Purity does not mean two transformations can be reordered arbitrarily. Composition connects operations **in a meaningful order**.

### Composition with Function

```java
import java.util.function.Function;

Function<Integer, Integer> doubleIt = n -> n * 2;
Function<Integer, String> label = n -> "Total: " + n;

Function<Integer, String> pipeline = doubleIt.andThen(label);

System.out.println(pipeline.apply(4)); // Total: 8
```

`andThen` expresses: run the first function, then the second. If both are pure, the pipeline is easy to reason about and test independently.

## 17. How do identity and composition laws relate to purity?

Functional-style transformations generally expect the laws:

\[
map(id,fa) \equiv fa
\]

and:

\[
map(g,map(f,fa))\equiv map(g\circ f,fa).
\]

With `List`:

```java
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;

List<Integer> values = List.of(1, 2, 3);

List<Integer> identityMapped = values.stream()
    .map(Function.identity())
    .collect(Collectors.toList());

System.out.println(identityMapped.equals(values)); // true
```

If `f` and `g` are pure functions matching the domain, we can check that mapping in two steps matches mapping with one composed function.

However, when callbacks read or write external state, **behavioral equivalence** no longer depends solely on the final value. When a callback returns `null` to `Optional.map`, the composition law of the pure Functor model also needs domain constraints to avoid differences between turning `null` into empty at an intermediate step versus passing `null` to the next function.

**Relevance to this lesson:** purity allows compositions to be treated as value expressions. It is an essential foundation for reasoning about Functor/Monad, though each type still has its own laws and limitations.

## 18. Pure functions in Streams: `map`, `filter`, and `reduce`

`Stream` lets us express a sequence of transformations:

```java
import java.util.List;

List<Integer> numbers = List.of(-3, -1, 2, 4, 5);

int sumSquaresOfPositive = numbers.stream()
    .filter(n -> n > 0)
    .mapToInt(n -> n * n)
    .sum();

System.out.println(sumSquaresOfPositive); // 45
```

The lambdas in this example only read `n` and return values; they do not update shared state.

### Counterexample: mutating an external list inside `map`

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> sideEffects = new ArrayList<>();

List<Integer> results = numbers.stream()
    .map(n -> {
        sideEffects.add(n); // Side effect.
        return n * 2;
    })
    .toList(); // Java 16+.
```

The pipeline above produces results, yet the callback also mutates `sideEffects`. Behavior becomes harder to reason about, and running in parallel with an unsynchronized `ArrayList` introduces a race condition.

Instead, when results need to be stored, use a terminal collector:

```java
List<Integer> doubled = numbers.stream()
    .map(n -> n * 2)
    .toList();
```

If auditing/logging each element is genuinely required, place the effect in the orchestration layer or an explicit responsible step—do not mix it into `map` while expecting it to run an exact number of times regardless of the terminal operation.

### `reduce` requires associativity

```java
int total = numbers.stream()
    .filter(n -> n > 0)
    .reduce(0, Integer::sum);
```

`Integer::sum` is an operation on values that modifies no external state. When using `parallel`, combining results also requires proper **associativity and identity** for `reduce`. **Purity is an important supporting condition, yet not sufficient to make every reduction operator parallel-safe**; subtraction is a counterexample because it is not associative.

## 19. Lazy evaluation: purity enables deferred execution

Intermediate operations on a Stream are typically lazy: building a pipeline does not yet execute callbacks for each element.

```java
import java.util.stream.IntStream;

IntStream prepared = IntStream.range(0, 100)
    .map(n -> n * 2)
    .filter(n -> n > 50);

// Only the terminal operation triggers traversal.
long count = prepared.count();
```

With pure callbacks, the system can defer or skip computing unnecessary elements while still preserving the output value under the contract. For instance, `findFirst` typically short-circuits as soon as a result is found.

```java
int first = IntStream.range(0, 1_000_000)
    .map(n -> n * 2)
    .filter(n -> n >= 20)
    .findFirst()
    .orElse(-1);

System.out.println(first); // 20
```

If a callback relies on logging or mutation while processing **every element**, short-circuiting or pipeline optimizations can break expectations. **Do not use intermediate callbacks to guarantee mandatory side effects**.

### Optional does not share Stream's lazy semantics

`Optional.map` invokes the mapper immediately if a value is present, whereas `Stream.map` typically waits for a terminal operation. Do not infer solely from the name `map` that every structure defers evaluation the same way.

## 20. Recursion, explicit state, and pure functions

A pure recursive function uses arguments to pass information across steps:

```java
static long factorial(int n) {
    if (n < 0 || n > 20) {
        throw new IllegalArgumentException("Require 0 <= n <= 20");
    }
    return factorialValue(n);
}

private static long factorialValue(int n) {
    return n <= 1 ? 1L : n * factorialValue(n - 1);
}
```

For `n` within the declared domain, the result depends only on `n`, without touching an external counter.

### Do not treat recursion as a mandatory hallmark of purity

A loop with a local accumulator variable can provide the exact same value contract:

```java
static long factorialIterative(int n) {
    if (n < 0 || n > 20) {
        throw new IllegalArgumentException("Require 0 <= n <= 20");
    }

    long result = 1L;
    for (int i = 2; i <= n; i++) {
        result *= i;
    }
    return result;
}
```

This is a pure computation at the interface level even though it uses a local mutable `result`.

Excessively deep recursion can cause `StackOverflowError`; Java does not guarantee tail-recursion optimization. **Choose recursion or iteration based on correctness, clarity, and resource limits**, not merely on a functional-programming label.

## 21. Exceptions: can pure functions throw errors?

This question requires distinguishing the **mathematical definition of a total function** from a **function with a restricted valid domain** (*partial function*) and exception observation in Java.

A function like:

```java
static int divide(int numerator, int denominator) {
    return numerator / denominator;
}
```

throws `ArithmeticException` when `denominator=0`. It can be viewed as a deterministic computation **over the domain where denominator is non-zero**, yet it is not a total function from every `int` pair to `int`.

### Exceptions should not be disguised as normal values

An exception is an **observable control flow** in Java. It can carry a stack trace, throw-site information, and trigger cleanup or logging at the call site. Therefore, one should not claim that a throwing function is always "absolutely pure" like a total mathematical function.

A clearer design for invalid inputs is returning **errors as values**:

```java
sealed interface DivisionResult {
    record Success(int value) implements DivisionResult {}
    record Error(String reason) implements DivisionResult {}
}

static DivisionResult divideSafely(int a, int b) {
    if (b == 0) {
        return new DivisionResult.Error("Division by zero");
    }
    return new DivisionResult.Success(a / b);
}
```

This example requires **Java 17+** for `sealed interface` (and records). In older Java versions, use an equivalent result class/interface.

`divideSafely` always returns a value in one of the two branches, allowing callers to handle failure without exceptions on expected paths.

### Exceptions for invariants vs. invalid inputs

Throwing `IllegalArgumentException` when a constructor receives invalid data remains a common choice in Java. For pure functions with a clear valid-domain contract, we can reason about valid inputs. When failure is a frequent scenario that needs composition, `Result/Either` or a sealed result type can express all branches more completely.

## 22. Functional Core, Imperative Shell architecture

A real-world application still needs to read databases, send emails, handle HTTP, and update state. The goal is not to make all of that "pure", but to **separate decision-making from effect execution**.

```mermaid
flowchart TD
  I["HTTP / CLI / Scheduler"] --> E["Imperative shell: receive input, read I/O, clock"]
  E --> V["Validated input values"]
  V --> P["Functional core: pure functions"]
  P --> R["Result values / decisions / commands"]
  R --> O["Imperative shell: write DB, log, send messages"]
```

- **Functional core:** transforms valid values into new values, business decisions, or command descriptions.
- **Imperative shell:** orchestrates reads, writes, transactions, retries, time, randomness, and stateful APIs.
- **Boundary:** where external data is turned into value objects/snapshots and decisions are turned into side effects.

### A pure function producing a decision instead of sending a request itself

```java
record Notification(String recipient, String message) {}

static Notification buildNotification(
        String email,
        long amountCents) {
    if (email == null || email.isBlank() || amountCents < 0) {
        throw new IllegalArgumentException("Invalid input");
    }
    return new Notification(
        email,
        "Payment succeeded: " + amountCents + " cents"
    );
}
```

`buildNotification` does not send an email; it only creates **data describing the notification**. The orchestration layer decides **when and whether to send** based on real transaction state.

An immutable command returned by a pure core **does not by itself guarantee** exactly-once I/O. Sending messages can fail, be retried, or be duplicated; the shell needs idempotency and its own error-handling rules.

## 23. Do not mix business decisions with repository reads/writes

An approach tightly coupled to infrastructure:

```java
final class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    long recalculate(String orderId) {
        Order order = repository.load(orderId);
        long total = order.lines().stream()
            .mapToLong(line -> line.price() * line.quantity())
            .sum();
        repository.saveTotal(orderId, total);
        return total;
    }
}
```

Here `OrderRepository`, `Order`, and `line` are **illustrative** types, not Java SE. The `recalculate` method can depend on DB state, perform writes, and carry `long` overflow risk in the computation.

Design with separated responsibilities:

```text
application service
  1. repository.load(orderId)       -> I/O
  2. adapter creates List<LineValue> -> snapshot
  3. calculateTotal(lines)          -> pure core
  4. repository.saveTotal(...)      -> I/O
```

Inside the core:

```java
import java.util.List;

record LineValue(int quantity, long unitPriceCents) {}

static long calculateTotal(List<LineValue> lines) {
    long total = 0L;

    for (LineValue line : lines) {
        if (line.quantity() < 0 || line.unitPriceCents() < 0) {
            throw new IllegalArgumentException("Negative value");
        }
        long amount = Math.multiplyExact(
            line.unitPriceCents(),
            (long) line.quantity()
        );
        total = Math.addExact(total, amount);
    }

    return total;
}
```

`calculateTotal` has no repository dependency; it can be tested using data constructed inline. It yields deterministic results for valid inputs and detects `long` overflow.

### Transaction bugs do not disappear

Separating `load` and `save` does not make them atomic. When multiple requests process the same order concurrently, the persistence layer still needs transactions, optimistic locking, or conditional writes as required.

## 24. Dependency injection exposes effects, yet does not automatically make functions pure

One way to improve code is injecting dependencies:

```java
interface ExchangeRateProvider {
    java.math.BigDecimal currentRate(String from, String to);
}
```

When passing `ExchangeRateProvider` into a service, the dependency is declared. Yet the provider may read the network or a mutable cache; calling it **is still impure**.

### Distinguishing a dependency as a value vs. a capability

```java
import java.math.BigDecimal;

static BigDecimal convert(
        BigDecimal amount,
        BigDecimal exchangeRate) {
    return amount.multiply(exchangeRate);
}
```

`convert` receives an **exchange rate value** already fetched at the boundary. With valid inputs, both `BigDecimal` values are immutable and the operation is deterministic under the arithmetic semantics in use.

By contrast:

```java
static BigDecimal convertNow(
        BigDecimal amount,
        ExchangeRateProvider provider) {
    BigDecimal rate = provider.currentRate("USD", "VND");
    return amount.multiply(rate);
}
```

`convertNow` exposes its dependency through an interface, yet still reads external state at runtime.

**Dependency injection** is a tool for making dependencies replaceable and testable; **purity** is a property of behavior. Do not confuse the two concepts.

## 25. A complete Java program: pure invoice calculation, I/O at the boundary

The following program uses Java 17+ for `record` and models **immutable input data**, **pricing policy as a value**, and **timestamp as an argument**. The core computes the total using exact arithmetic within `long` limits; `main` handles reading the clock and printing results.

```java
import java.math.BigInteger;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public class PureFunctionsDemo {

    record Line(String sku, int quantity, long unitPriceCents) {
        Line {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || quantity < 0 || unitPriceCents < 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }
    }

    // 10000 basis points = 100%.
    record PricingPolicy(int discountBps, long shippingCents) {
        PricingPolicy {
            if (discountBps < 0 || discountBps > 10_000
                    || shippingCents < 0) {
                throw new IllegalArgumentException("Invalid policy");
            }
        }
    }

    record Invoice(
            long subtotalCents,
            long discountCents,
            long shippingCents,
            long payableCents,
            Instant calculatedAt) {
        Invoice {
            Objects.requireNonNull(calculatedAt, "calculatedAt");
        }
    }

    // Pure core: no clock reads, no state writes, no I/O.
    static Invoice calculate(
            List<Line> lines,
            PricingPolicy policy,
            Instant calculatedAt) {

        Objects.requireNonNull(lines, "lines");
        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(calculatedAt, "calculatedAt");

        long subtotal = 0L;

        for (Line line : lines) {
            Objects.requireNonNull(line, "line");
            long lineTotal = Math.multiplyExact(
                line.unitPriceCents(),
                (long) line.quantity()
            );
            subtotal = Math.addExact(subtotal, lineTotal);
        }

        // Prevent overflow in subtotal * discountBps.
        long discount = BigInteger.valueOf(subtotal)
            .multiply(BigInteger.valueOf(policy.discountBps()))
            .divide(BigInteger.valueOf(10_000L))
            .longValueExact();

        long afterDiscount = Math.subtractExact(subtotal, discount);
        long payable = Math.addExact(
            afterDiscount,
            policy.shippingCents()
        );

        return new Invoice(
            subtotal,
            discount,
            policy.shippingCents(),
            payable,
            calculatedAt
        );
    }

    public static void main(String[] args) {
        // Validated domain data; no mutable objects leaked.
        List<Line> lines = List.of(
            new Line("BOOK", 2, 15_000L),
            new Line("PEN",  1, 10_000L)
        );
        PricingPolicy policy = new PricingPolicy(500, 3_000L);

        // Boundary: reading the clock has an environment effect.
        Instant now = Instant.now();

        Invoice invoice = calculate(lines, policy, now);

        // Boundary: writing to console is I/O, outside calculate.
        System.out.println(invoice.subtotalCents()); // 40000
        System.out.println(invoice.discountCents()); // 2000
        System.out.println(invoice.payableCents()); // 41000
    }
}
```

### Why can `calculate` be considered pure?

- `lines` holds `Line` records with immutable fields, and the example passes an immutable `List.of`.
- `policy` is a record containing validated primitive values.
- `calculatedAt` is an immutable `Instant` supplied by the caller; the clock is not read inside.
- The function does not write to files, console, databases, or global variables.
- The `subtotal` variable is **local** computation state and does not leak outside.
- The result is a record containing only immutable value components.
- For valid inputs equal by value, `Invoice.equals` results are equal.

### Conditions and limitations

- The function does not synchronize a mutable `List` modified concurrently by the caller. The core contract requires inputs to be **stable during processing**.
- `Math.addExact` and `Math.multiplyExact` throw if `long` cannot hold the result; that is a policy rejecting numbers outside the computation domain.
- The discount rule in the example uses non-negative integer division, meaning **rounding down to cents**. Real applications must specify rounding rules, taxes, refunds, currencies, and update permissions.
- An immutable `Invoice` does not guarantee the invoice is saved/sent exactly once. Those responsibilities belong to the application shell.
- `record` became standard in **Java 16**; this program runs on Java 17+ as assumed here. Java 8/11 can use `final class` and equivalent defensive copying.

### Result at a fixed timestamp

```java
java.time.Instant fixed =
    java.time.Instant.parse("2026-12-07T00:00:00Z");

PureFunctionsDemo.Invoice first = PureFunctionsDemo.calculate(
    java.util.List.of(
        new PureFunctionsDemo.Line("BOOK", 2, 15_000L),
        new PureFunctionsDemo.Line("PEN", 1, 10_000L)
    ),
    new PureFunctionsDemo.PricingPolicy(500, 3_000L),
    fixed
);
```

If referenced from tests in a **different package**, nested records/methods need to be made public per the project's API structure. This illustration is convenient when placing tests in the same package or declaring appropriate visibility.

## 26. A unit test without a database dependency

Pure functions allow writing value-based tests without mocking I/O.

JUnit 5 example (JUnit is a testing library outside Java SE):

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;

class PureFunctionsDemoTest {

    @Test
    void sameInputsProduceEqualInvoices() {
        List<PureFunctionsDemo.Line> lines = List.of(
            new PureFunctionsDemo.Line("BOOK", 2, 15_000),
            new PureFunctionsDemo.Line("PEN", 1, 10_000)
        );

        PureFunctionsDemo.PricingPolicy policy =
            new PureFunctionsDemo.PricingPolicy(500, 3_000);

        Instant fixed = Instant.parse("2026-12-07T00:00:00Z");

        PureFunctionsDemo.Invoice first =
            PureFunctionsDemo.calculate(lines, policy, fixed);

        PureFunctionsDemo.Invoice second =
            PureFunctionsDemo.calculate(lines, policy, fixed);

        assertEquals(first, second);
        assertEquals(40_000L, first.subtotalCents());
        assertEquals(2_000L, first.discountCents());
        assertEquals(41_000L, first.payableCents());
    }

    @Test
    void originalDataIsStillUsableAfterCalculation() {
        List<PureFunctionsDemo.Line> lines = List.of(
            new PureFunctionsDemo.Line("BOOK", 1, 100)
        );

        var snapshot = List.copyOf(lines);

        PureFunctionsDemo.calculate(
            lines,
            new PureFunctionsDemo.PricingPolicy(0, 0),
            Instant.EPOCH
        );

        assertEquals(snapshot, lines);
    }

    @Test
    void rejectsUnsupportedArithmeticRange() {
        List<PureFunctionsDemo.Line> lines = List.of(
            new PureFunctionsDemo.Line(
                "BIG", 2, Long.MAX_VALUE
            )
        );

        assertThrows(
            ArithmeticException.class,
            () -> PureFunctionsDemo.calculate(
                lines,
                new PureFunctionsDemo.PricingPolicy(0, 0),
                Instant.EPOCH
            )
        );
    }
}
```

Value-based tests are easy to write, read, and reproduce across machines. However, **returning the same output twice is not enough to prove a function has no side effects**. An implementation could print logs, increment a counter, or call the network while returning the same value; code inspection, dependency control, and appropriate tests are still required.

### Verifying a transformation does not mutate inputs

A thorough test can:

1. Construct inputs with known values.
2. Copy the expected input snapshot before calling.
3. Invoke the computation.
4. Compare the post-call input against the expected snapshot.
5. Compare the output against the business value.
6. If the input contains mutable beans, mutate the source alias in cases where the API guarantees isolation.

In the `List.of(Line)` example, `Line` instances are immutable, so testing input non-mutation is straightforward. With mutable object graphs, deep snapshots or independent test data may be needed so the oracle is not mutated along with the input.

## 27. Property-based testing: general properties of pure functions

Pure functions lend themselves well to property-based testing because the same sample data can be run repeatedly without resetting external state.

Example of doubling:

```java
static long doubleExact(long x) {
    return Math.multiplyExact(x, 2L);
}
```

We can check:

\[
doubleExact(x) = x+x
\]

only within a domain where neither operation overflows, such as `x` from `-1_000_000` to `1_000_000`.

### Using JUnit 5 with deterministic data

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Random;
import org.junit.jupiter.api.Test;

class PurePropertyTest {
    @Test
    void doublingMatchesAdditionOnChosenDomain() {
        Random random = new Random(12345L);

        for (int i = 0; i < 5_000; i++) {
            long value = random.nextInt(2_000_001) - 1_000_000L;

            assertEquals(
                Math.addExact(value, value),
                Math.multiplyExact(value, 2L)
            );
        }
    }
}
```

A fixed seed makes the test reproducible. With a property-based testing tool such as jqwik, one can define generators, trial counts, and shrinking to find minimal counterexamples.

**Note:** Both expressions in the property use Java's built-in arithmetic; this is an illustrative property example, not a strong independent oracle for all application bugs. In practice, combine properties with business examples, domain boundary checks, and comparisons against a trusted reference algorithm.

## 28. Memoization: why is purity an important prerequisite?

**Memoization** stores results by input to avoid recomputation:

```java
import java.util.HashMap;
import java.util.Map;

final class FactorialMemo {
    private final Map<Integer, Long> cache = new HashMap<>();

    long get(int n) {
        return cache.computeIfAbsent(n, k -> factorial(k));
    }

    private static long factorial(int n) {
        if (n < 0 || n > 20) {
            throw new IllegalArgumentException("Invalid n");
        }

        long result = 1L;
        for (int i = 2; i <= n; i++) {
            result *= i;
        }
        return result;
    }
}
```

The inner `factorial` function is a pure computation on the domain `0..20`. The `cache` uses mutable state, so **`FactorialMemo.get` is not a pure function if cache update effects are considered**; however, when the cache is purely an implementation detail and does not change value results, it can preserve the value contract of a pure function for callers within an appropriate observation scope.

### Do not cache environment-dependent functions while omitting keys

If caching:

```java
// Incomplete key if price changes by date or exchange rate:
// cache.computeIfAbsent(productId, id -> repository.currentPrice(id));
```

then the same `productId` may have different prices at different times. Correct caching requires a version policy, TTL, or including all relevant dimensions in the key.

**Purity supports reuse** because results do not depend on hidden state. Yet caching can increase retained memory, require synchronization under multithreading, and is not a worthwhile optimization for very cheap computations.

## 29. Purity and thread safety

A pure function over immutable inputs is usually easy to call concurrently because there is no mutable shared state to protect.

```java
static int triple(int n) {
    return n * 3;
}
```

Multiple threads can call `triple` with different values without contending on a shared variable.

By contrast:

```java
final class BadCounter {
    static int count;

    static int next() {
        return ++count;
    }
}
```

`next` modifies shared state and is unsafe under concurrent calls without proper synchronization.

### Yet purity does not automatically prove every concurrent construct is correct

- A pure function can still run too long or consume too much memory.
- A caller's mutable `List` can be modified by another thread while being read.
- A parallel `reduce` requires proper associativity/identity in addition to pure callbacks.
- Operations on `double` can differ by grouping order due to rounding error.
- Shell I/O still needs transactions, idempotency, cancellation, and synchronization.

The accurate statement is: **Pure functions eliminate a major source of races and order dependencies**, not that they automatically prove every concurrent program safe.

## 30. Purity and idempotency are not the same

**Idempotency** is the property that repeating an operation produces an equivalent result or final state as applying it once, as defined by the contract:

\[
h(h(x))=h(x).
\]

String normalization example:

```java
static String trimValue(String value) {
    return value.trim();
}
```

`trimValue(trimValue("  A  "))` equals `trimValue("  A  ")`, so `trim` is idempotent by value. It can also be a pure transformation when the input is a valid `String`.

However, a **PUT operation setting a resource's state** to the same value can be API-idempotent even though it still performs I/O and writes to a database; thus it is **not a pure function**.

Conversely, `doubleIt(x)=2x` is pure yet not idempotent because `doubleIt(doubleIt(3))=12` differs from `doubleIt(3)=6`.

Do not use the label "idempotent" interchangeably with "pure", especially when designing retries for network commands.

## 31. Purity and determinism are not synonymous either

A **deterministic** function always produces the same output for the same input in a defined environment. Yet it may log, increment a counter, or send a message on every call, making it impure.

```java
static int deterministicButImpure(int x) {
    Audit.increment();
    return x + 1;
}
```

`Audit` here is an **illustrative** external state API.

A function that performs no side effects yet reads time, configuration, or the environment to determine its result is also impure relative to its input signature.

Also consider whether an input is a **value** or a mutable reference: the same `List` object after mutation is no longer the same logical value. This causes "same input" tests to mislead if they only check reference identity.

### Quick comparison table

| Property | Core question |
| --- | --- |
| Pure | Does output depend solely on input and are there no observable side effects? |
| Deterministic | For the same input under the observation contract, is the output identical? |
| Idempotent | Does repeating the operation preserve the state/value after the first application? |
| Thread-safe | Can it be called concurrently while still honoring its contract? |
| Immutable | Can the value/object be altered after creation? |
| Total function | Does every input in the defined domain produce a valid result? |

These properties are related, yet **cannot be used as synonyms for one another**.

## 32. Signs of an impure function in code review

When inspecting a method and the dependencies it calls, look for these indicators:

- Reading `System.currentTimeMillis()`, `Instant.now()`, or time using the default zone.
- Calling `Math.random()`, `Random.next...`, or a shared PRNG.
- Accessing mutable env/config from inside business logic.
- Reading/writing databases, files, HTTP, or message brokers.
- Writing to `System.out`, loggers, metrics counters, or audit sinks.
- Mutating static fields, singleton caches, or receiver state.
- Mutating arguments or calling setters on caller-owned objects.
- Retaining mutable input references for future use.
- Relying on thread-locals, current sessions, or hidden request context.
- Calling APIs whose names sound like plain reads yet perform lazy loading or I/O.
- Callbacks capturing objects with mutable state.
- Instantiating objects that register listeners or start background jobs.
- Performing observable changes in `finally` blocks or exception handlers.

These are **signals to investigate**, not blanket rules rejecting every case. Reading an immutable constant, allocating a local `new` object, or optimizing with an internal mutable accumulator does not by itself make a function impure.

## 33. Refactoring process from an impure function to a pure core

Suppose a method currently reads the clock, loads configuration, calculates a price, and logs.

### Step 1: list all inputs that actually affect the result

```text
price
discountPercent
taxPercent
time / deadline
customerStatus
external promotion rules
```

If a factor comes from a DB/clock/API, identify it as an **external dependency**.

### Step 2: define typed input data

```java
record PricingInput(
    long basePriceCents,
    int discountPercent,
    int taxPercent
) {}
```

Place validation in an appropriate constructor or factory. For complex domains, clearer value objects can be used: `Money`, `Percent`, `CustomerState`.

### Step 3: extract the pure computation

```java
static long calculatePrice(PricingInput input) {
    if (input.basePriceCents() < 0
            || input.discountPercent() < 0
            || input.discountPercent() > 100
            || input.taxPercent() < 0
            || input.taxPercent() > 100) {
        throw new IllegalArgumentException("Invalid pricing input");
    }

    long discount = Math.multiplyExact(
        input.basePriceCents(),
        input.discountPercent()
    ) / 100L;

    long discounted = Math.subtractExact(
        input.basePriceCents(),
        discount
    );

    long tax = Math.multiplyExact(
        discounted,
        input.taxPercent()
    ) / 100L;

    return Math.addExact(discounted, tax);
}
```

The pure function only processes numbers and declared rules. This follows a **specific arithmetic convention**: integer divisions round down for non-negative numbers. If the business requires different rounding or larger values, the algorithm must change, yet side effects should still remain outside.

### Step 4: build an effect-orchestrating shell

```text
get current configuration / customer data
  -> create validated PricingInput
  -> calculatePrice(input)
  -> log / persist / return HTTP response
```

The shell can call SDKs, log, catch exceptions, and decide retries, without mixing price computation into those operations.

### Step 5: protect the result with tests

Test 0% and 100% discounts, taxes, invalid inputs, and overflow; verify that outputs remain identical for the same inputs and input data is not mutated. Then use separate integration tests for transactions and I/O.

Do not refactor merely for "fewer lines". The goal is **making dependencies visible and bounding effects**.

## 34. When not to force an operation into a pure function

Applications still have operations that **inherently interact with the outside world**:

1. Reading files, network, databases, or sensors.
2. Obtaining the current time, random numbers, or system-generated IDs.
3. Sending emails, writing logs, updating metrics.
4. Changing UI or device state.
5. Orchestrating transactions, retries, and cancellation.
6. Managing resource lifecycles and callbacks.

If a method's primary job is to **perform an effect**, announce that clearly via its name, interface, and contract rather than hiding it under a wrapper named "pure".

### Method names should reflect intent

```java
// Pure transformation:
Invoice calculateInvoice(Input input);

// Effectful boundary:
Invoice loadInvoice(String id);
void saveInvoice(Invoice invoice);
void sendReceipt(Invoice invoice);
Instant readCurrentTime();
```

The declarations above are **contract descriptions**, not Java SE APIs or methods automatically available from earlier examples. A clean signature alone does not guarantee purity; the implementation and its dependencies decide.

### Extracting functions also has costs

It can increase the number of models, mappers, functions, and data-passing paths. For very small programs, introducing too many layers may not pay off. Balance:

- Readability and testability.
- Reliability when rules change.
- Allocation and copying overhead.
- Architectural complexity.
- Constraints of frameworks or legacy libraries.

**The goal is controlling state, not hitting a quota of "100% pure methods".**

## 35. Common misconceptions and pitfalls

| Misconception | Why it is wrong | How to fix |
| --- | --- | --- |
| "No setters means a function is pure" | It can still read clock, random, DB, or global variables | Check all output dependencies |
| "Same input returns same output means pure" | It may still print logs or increment counters | Check for side effects |
| "`static` means pure" | Static methods can still access global state | Inspect the implementation |
| "`final` means immutable" | Referenced objects can still be mutable | Check the entire object graph |
| "Records are always deeply immutable" | List/Date components can still be mutated | Defensive copy / value objects |
| "No local mutable variables are allowed in pure functions" | Non-leaking local mutation can be unobservable | Focus on the contract |
| "A function returning a new object must be impure" | Creating a new value object can be pure under value semantics | Avoid relying on identity |
| "A read-only data lookup function is pure" | Results depend on external state | Pass snapshots into the core |
| "Dependency injection makes functions pure" | Injected services can still perform I/O | Inject already-read values for pure logic |
| "`Random(seed)` guarantees purity" | `Random` is mutable; state changes per call | Pass explicit values or seed-state |
| "`Clock.fixed` makes every Clock function pure" | System `Clock` is an environment-reading capability | Read `Instant` externally |
| "`map` always runs callbacks immediately" | Intermediate streams are usually lazy | Understand terminal operations |
| "Lambdas are always pure functions" | They can capture state or perform side effects | Inspect the callback |
| "Pure functions are always correct" | They can contain buggy logic, overflow, or infinite loops | Test business rules, domains, resources |
| "Pure means always safe to parallelize" | Reductions need associativity and stable data | Check `reduce` laws and source stability |
| "Throwing exceptions is identical to total functions" | Exceptions are a distinct control-flow result | Define domain or explicit `Result` |
| "Memoization always keeps a function pure" | Caches are mutable and can become stale | Complete keys and clear boundaries |
| "Idempotent and pure are the same" | Idempotent PUT requests still perform I/O | Distinguish the properties |
| "Two test runs returning the same value prove purity" | Side effects may not alter the return value | Inspect dependencies and effects |
| "The entire application must be made pure" | I/O is an essential responsibility | Functional core / imperative shell |

## 36. Checklist for evaluating whether a function is pure

Before labeling a function `pure`, ask yourself:

1. **Inputs:** Do all values affecting the result appear in the arguments or a stably defined value object?
2. **External reads:** Does it read clock, random, DB, files, env, static state, session, or mutable cache?
3. **External writes:** Does it write logs, network, database, metrics, or shared variables?
4. **Arguments:** Does it mutate any List, Map, array, bean, or object owned by the caller?
5. **Ownership:** Does it retain mutable aliases in the result or callbacks for later use?
6. **Local mutation:** If present, is that state guaranteed not to escape in a mutable form?
7. **Result:** Is equality defined by value, or does the caller depend on `==`/identity?
8. **Errors:** Does the function have a clear valid input domain and documented error branches?
9. **Correctness:** Are overflow, rounding, null, time, ordering, and units controlled?
10. **Composition:** Are functions called internally pure under the same contract?
11. **Lazy/parallel:** Does it rely on callbacks executing completely or in a specific order?
12. **Testing:** Are there boundary cases, non-mutation tests, and stable outputs for fixed inputs?
13. **Design:** Are remaining effectful operations placed in a shell/adapter with clear responsibilities?

If the answer to an important item is "unclear", inspect the implementation and dependencies rather than labeling based on method names or annotations.

## 37. Practice exercises

### Exercise 1 — Distinguishing the two conditions

```java
static int calculate(int x) {
    System.out.println("called");
    return x * 2;
}
```

Does the function return a deterministic result? Is it pure?

**Answer:** The return value is deterministic with respect to `x`, yet each call writes to the console, so it is not pure.

### Exercise 2 — Reading external state

```java
static int threshold = 10;

static boolean passes(int score) {
    return score >= threshold;
}
```

Why might `passes(12)` not always return the same output?

**Answer:** `threshold` is external state that can change. Turn `threshold` into an argument `passes(score, threshold)` so the computation depends explicitly on its inputs.

### Exercise 3 — Mutable list

A function `sum(List<Integer>)` only sums elements without modifying the `List`. Can it be considered pure in every Java scenario?

**Answer:** It can provide pure semantics if the `List` holds stable values during the call and element meanings do not change. If another caller or thread modifies the same `List` during reading, the result is no longer determined solely by a stable snapshot; ownership/snapshots must be ensured.

### Exercise 4 — `final`

```java
final List<String> values = new ArrayList<>();
values.add("A");
```

Why is this still valid?

**Answer:** `final` only forbids reassigning the variable `values`; it does not make the `ArrayList` immutable.

### Exercise 5 — Internal mutation

A function creates a local `ArrayList`, appends data, and returns `List.copyOf(result)`. Is it necessarily impure simply because it calls `add`?

**Answer:** No. If mutable state stays strictly internal, never leaks, and the output is stable relative to the inputs, the function can be pure under value semantics.

### Exercise 6 — Clock

`hasExpired(deadline)` calls `Instant.now()`. Rewrite the signature for pure domain logic.

**Answer:** `hasExpired(Instant deadline, Instant now)`. Obtain `now` in the shell/boundary and pass it in.

### Exercise 7 — Random

Why does passing a mutable `Random` object into a function not make a function calling `nextInt()` pure?

**Answer:** The call reads and updates hidden state inside `Random`. Either pass the generated random value as an input or model PRNG state explicitly as values.

### Exercise 8 — Logging

Why can `calculateAndLog(x)` break referential transparency even when it always returns the same result?

**Answer:** Replacing the call with a literal removes the log output. Logging is an observable side effect.

### Exercise 9 — Composition

Given `f(x)=2x` and `g(x)="value="+x`, write their composition using `Function.andThen`.

**Answer:** `Function<Integer,Integer> f = x -> x*2;` and `Function<Integer,String> g = x -> "value="+x;`, then `f.andThen(g)`.

### Exercise 10 — Stream

Why can the callback `map(n -> { shared.add(n); return n*2; })` be dangerous when switching to `parallelStream`?

**Answer:** It mutates a shared collection, which can cause data races if `shared` is not thread-safe. Use a collector or isolate effects in a clearly responsible step.

### Exercise 11 — Recursion

Can a factorial function using a `for` loop with a local `result` variable be pure?

**Answer:** Yes, if it neither leaks state nor produces external side effects, and returns deterministic results from its inputs. Writing recursively is not required to be a pure function.

### Exercise 12 — Exceptions and domains

`divide(a,b)` throws when `b=0`. Should it be called a total function from `int×int` to `int`?

**Answer:** No. It either has a valid domain excluding `b=0` or needs a result type carrying an error branch to represent every meaningful input.

### Exercise 13 — Object identity

`new Point(0,0)` returns a new record each time. Why is `==` between two results not an appropriate pure-value test?

**Answer:** `==` checks reference equality; two objects can have distinct identities while being equal by value. Use `equals` and domain contracts, while keeping in mind the limits of referential transparency under all Java observations.

### Exercise 14 — Arithmetic correctness

A function only adds `int` values and returns the result, with no side effects. Can it be pure yet business-incorrect?

**Answer:** Yes. On `int` overflow, the calculation remains deterministic in Java yet the result can yield an incorrect monetary total. Purity does not replace numeric-domain control and validation.

### Exercise 15 — Testing

If a function returns the same value across 100 calls in a unit test, has purity been proven?

**Answer:** Not yet. It could write logs, update metrics, or mutate other state without changing its output. Dependency/side-effect analysis and appropriate tests are required.

### Exercise 16 — Memoization

Why does caching factorial make more sense than caching an API returning the "current" exchange rate keyed only by currency pair?

**Answer:** Factorial is determined by `n`; exchange rates change over time. Exchange-rate caching needs versions, timestamps, or TTL and a consistency policy, otherwise it easily serves stale data.

### Exercise 17 — Idempotency

An API setting an order's status to `CANCELLED` can be idempotent. Is it a pure function?

**Answer:** Not if it performs state writes/I/O. Idempotency describes the impact of repeating an operation, not the absence of side effects.

### Exercise 18 — Functional Core, Imperative Shell

Split the workflow "load cart, calculate discount, save order, send email" into pure core and shell.

**Answer:** The shell loads the cart and policy and converts them into snapshots; the pure core calculates amounts and produces order decisions/values; the shell persists the transaction, sends email after verifying conditions, and handles retries/idempotency. The pure core does not call the DB or email service.

## 38. Summary

A **pure function** is a transformation whose **result depends solely on input values** and that **produces no observable side effects**. The two conditions are independent: a function that writes logs remains impure even if it returns a deterministic value; a function that reads a clock or global variable remains impure even if it writes no state.

Purity supports **referential transparency under a value contract**, local reasoning, composition, repeatable testing, result reuse, and separation of concerns. Immutable data, defensive copying, and clear ownership help prevent external state from changing mid-computation. A function can use a local mutable accumulator and still preserve pure semantics if mutation never leaks; conversely, `static`, `final`, `record`, lambdas, and dependency injection do not automatically create purity.

In Java, keep its limits in mind: callers can observe object identity, exceptions are part of control flow, mutable data can change between calls, lazy Streams can short-circuit, and arithmetic/transactional correctness requires separate contracts. **Pure does not automatically mean fast, business-correct, thread-safe, or idempotent**.

A pragmatic design uses **functional core / imperative shell**: fetch data/clock/randomness and perform I/O at the boundary; pass determined values into the core; let the core return values or decisions; and let the shell execute effects with appropriate error handling and consistency guarantees.

**Most important principle:** Make the inputs and effects of every computation explicit. When a call can be replaced by its value result without changing program meaning, you have a reliable foundation for building software that is easy to reason about, compose, and test.
