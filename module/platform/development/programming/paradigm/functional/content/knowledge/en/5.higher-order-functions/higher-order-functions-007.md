# Function Factories and Context-Specific Behavior Configuration

In a software system, the same processing flow may need different behavior depending on the **customer**, **sales channel**, **environment**, **currency**, **discount policy**, or **access permissions**. If every function reads global variables such as `currentTenant` or `System.getenv(...)` and uses a long `if/else` chain, the code becomes hard to reason about and hard to test. An alternative is using a **higher-order function to build a preconfigured function**:

```java
import java.util.function.IntUnaryOperator;

// Function factory: accepts configuration, returns behavior.
static IntUnaryOperator multiplyBy(int factor) {
    return value -> Math.multiplyExact(value, factor);
}

IntUnaryOperator doubleIt = multiplyBy(2);
IntUnaryOperator tripleIt = multiplyBy(3);

System.out.println(doubleIt.applyAsInt(7)); // 14
System.out.println(tripleIt.applyAsInt(7)); // 21
```

`multiplyBy` does not multiply against concrete data immediately when called. It **returns a function**; the returned function remembers `factor` and performs multiplication only when the caller passes `value`. This pattern is called a **function factory** and is closely tied to **closures**, **partial application**, and **value-based behavior configuration**.

This lesson belongs to the **Higher-Order Functions** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will connect function factories with pure functions, immutability, composition, side effects, Functors/Monads where appropriate, and trade-offs when applying functional style to Java design. The focus is not putting lambdas everywhere, but **making behavioral configuration explicit, stable, and testable**.

## 1. Learning Objectives

After this lesson, you can:

1. Explain **higher-order functions**, **function factories**, and closures without confusing them with ordinary function calls.
2. Distinguish **creating behavior** from **executing behavior**, and recognize side effects at both moments.
3. Write function factories returning `Function<T,R>`, `Predicate<T>`, `UnaryOperator<T>`, or `Comparator<T>`.
4. Apply partial application and express currying with `Function<A,Function<B,R>>` in Java.
5. Capture immutable configuration values in lambdas instead of reading external state on every processing step.
6. Recognize risks when closures capture `List`, `Map`, mutable beans, clocks, repositories, or I/O services.
7. Design rules per tenant, environment, and policy without cramming all branches into one giant method.
8. Compose configured functions with `compose`, `andThen`, and `Predicate` combinators.
9. Distinguish **snapshot configuration** from **dynamic configuration** and clarify when refreshes are needed.
10. Use `Function` as a value passable to `Stream`/`Optional` without silently assuming callbacks are pure.
11. Write a runnable Java 17+ demo: a pricing function factory across multiple policies, ensuring safe arithmetic and unmutated data sources.
12. Write JUnit 5 tests for independence across configurations, value-based outputs, and error contracts.
13. Evaluate when a function factory fits better than a strategy interface, service class, or dependency injection.
14. Avoid pitfalls around allocation, lifecycle, concurrency, caching, serialization, and ownership.

## 2. Foundation Concept: What Is a Higher-Order Function?

A **higher-order function** meets at least one condition:

- **Accepts a function as an argument**, or
- **Returns a function as a result**.

Example accepting a function:

```java
import java.util.function.IntUnaryOperator;

static int calculate(
        int input,
        IntUnaryOperator operation) {
    return operation.applyAsInt(input);
}

int result = calculate(5, n -> n * n);
System.out.println(result); // 25
```

Example returning a function:

```java
static IntUnaryOperator addAmount(int amount) {
    return n -> Math.addExact(n, amount);
}

IntUnaryOperator addTen = addAmount(10);
System.out.println(addTen.applyAsInt(5)); // 15
```

Java lacks free-standing function-type syntax like some functional languages, yet **functional interfaces** and lambdas allow representing behavior as objects that can be passed, stored, and invoked later.

### Model Formula

A function-creating function can be expressed as:

\[
factory : Config \rightarrow (Input \rightarrow Output)
\]

Instead of:

\[
process : (Config,Input)\rightarrow Output,
\]

we **fix configuration up front**, then reuse the resulting function across many inputs.

Both representations can share the same value semantics if the implementation is pure. The main difference lies in **when parameters are supplied** and **how configured behavior is shared, tested, and reused**.

## 3. Function Factories Are Not Ordinary Data Factories

An ordinary factory creates **values**:

```java
record Label(String text) {}

static Label labelFor(String text) {
    return new Label(text);
}
```

A function factory creates **behavior**:

```java
import java.util.function.Function;

static Function<String, Label> labelPrefix(String prefix) {
    return value -> new Label(prefix + value);
}
```

When called:

```java
Function<String, Label> warning = labelPrefix("WARN: ");

Label first = warning.apply("Disk nearly full");
Label second = warning.apply("Retry failed");
```

`warning` is a **preconfigured function**. It can be applied to many values without repeating `"WARN: "` each time.

| Property | Data factory | Function factory |
| --- | --- | --- |
| Returns | A value or object | A callable behavior |
| Example | `new Label("A")` | `Function<String,Label>` |
| When is real input processed? | Usually at creation time | When the returned function is invoked |
| Goal | Initialize state/values | Fix a policy for reuse |
| Concerns | Object invariants | Capture, purity, threading/lifecycle |

A function factory **can also have side effects** during creation. Returning a `Function` does not automatically ensure purity.

## 4. Closures: Functions Remembering Their Lexical Environment

```java
import java.util.function.Predicate;

static Predicate<Integer> atLeast(int minimum) {
    return value -> value >= minimum;
}

Predicate<Integer> passScore = atLeast(70);
Predicate<Integer> excellentScore = atLeast(90);

System.out.println(passScore.test(80));      // true
System.out.println(excellentScore.test(80)); // false
```

The lambda `value -> value >= minimum` uses `minimum`, which is declared outside the lambda body. That value is retained in the returned function's captured environment.

```mermaid
flowchart LR
  C["minimum = 70"] --> F["factory: atLeast(70)"]
  F --> P["Predicate<Integer> passScore"]
  P --> A["test(80)"]
  A --> R["true"]
```

In Java, local variables captured by a lambda must be **`final` or effectively final**, meaning they are not reassigned after initial assignment. `int minimum` is primitive; the configuration value is fixed for the closure.

### Each Factory Call Can Create Its Own Policy

```java
Predicate<Integer> basic = atLeast(60);
Predicate<Integer> advanced = atLeast(85);
```

The two predicates do not need global variables to know their thresholds. Running multiple configurations side by side becomes straightforward to reason about.

**Note on identity:** Java does not guarantee every lambda creation allocates an object with a brand-new identity. Never base logic on `==` between lambdas; compare **behavior** over inputs and input contracts.

## 5. Two Points in Time: Configuring Behavior vs. Executing Behavior

Given:

```java
import java.util.function.Function;

static Function<Integer, Integer> addConfigured(int offset) {
    System.out.println("Creating function");
    return value -> {
        System.out.println("Applying function");
        return Math.addExact(value, offset);
    };
}

Function<Integer, Integer> addFive = addConfigured(5);
int result = addFive.apply(10);
```

Observed sequence:

```text
Creating function
Applying function
```

- **Factory time:** calling `addConfigured(5)`. The first `println` executes immediately.
- **Invocation time:** calling `addFive.apply(10)`. The `println` inside the lambda body executes only then.

Because of logging, both the factory and the callback in this example **are impure**.

### Lazy Evaluation Trap

```java
var pipeline = java.util.stream.Stream.of(1, 2, 3)
    .map(addFive);
```

When building the pipeline, `map` merely registers the callback; it usually has not run on elements yet. When a terminal operation triggers the pipeline, the callback runs—and some terminals may short-circuit or optimize away callbacks when appropriate.

**Proper design:** do not rely on callback call counts inside `map`/`peek` for audit logging or mandatory tasks. Configuration and execution must have separate side-effect contracts.

## 6. Closures Capturing Primitives and Immutable Values

A factory capturing only stable values is easy to treat as **producing value-pure behavior**:

```java
import java.math.BigDecimal;
import java.util.Objects;
import java.util.function.UnaryOperator;

static UnaryOperator<BigDecimal> addTaxRate(
        BigDecimal rate) {
    Objects.requireNonNull(rate, "rate");
    if (rate.signum() < 0) {
        throw new IllegalArgumentException("Negative rate");
    }

    return amount -> {
        Objects.requireNonNull(amount, "amount");
        return amount.multiply(
            BigDecimal.ONE.add(rate)
        );
    };
}
```

`BigDecimal` is immutable. The closure holds the exact rate value; creating other variables or reassigning a caller's variable holding `BigDecimal` does not alter the captured `rate`.

However, real monetary apps must define **currency units, scale, rounding modes, tax, and precision rules**. This example only shows arithmetic multiplication, not a complete production tax engine.

### Immutability Is a Property of the Captured Data

Receiving `final List<MutableRule>` does not make the data immutable. Even without reassigning the variable, rules can be mutated through aliases. Examine the **entire data graph read by the callback**.

## 7. Trap: Capturing a Mutable `List`

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

static Predicate<String> allowedBy(List<String> allowed) {
    return allowed::contains;
}

List<String> source =
    new ArrayList<>(List.of("A"));

Predicate<String> rule = allowedBy(source);

System.out.println(rule.test("B")); // false
source.add("B");
System.out.println(rule.test("B")); // true
```

The caller passed no new arguments to `rule.test("B")`, yet the result flipped because the closure reads the **captured mutable List**.

### Snapshot Structure Before Creating the Function

```java
static Predicate<String> allowedBy(List<String> allowed) {
    List<String> stable = List.copyOf(allowed);
    return stable::contains;
}
```

With immutable `String` elements, the factory captures a value-stable condition set. Mutating `source` afterward does not affect the existing rule.

### Limits of Copying

`List.copyOf` only protects List structure. If elements are mutable JavaBeans, map each element to a value object or enforce clear ownership. Furthermore, taking a snapshot while another caller/thread **is mutating the List** requires a consistent read boundary—`copyOf` is not a multithreaded transaction.

## 8. Configuration as an Immutable Record

Instead of passing multiple loose primitive parameters, use a value object enforcing invariants:

```java
record ScoreRule(
        int minimum,
        int maximum,
        boolean inclusive) {

    ScoreRule {
        if (minimum < 0 || maximum > 100
                || minimum > maximum) {
            throw new IllegalArgumentException(
                "Invalid score range"
            );
        }
    }
}
```

Building the rule:

```java
import java.util.function.Predicate;

static Predicate<Integer> scoresIn(ScoreRule rule) {
    java.util.Objects.requireNonNull(rule, "rule");

    if (rule.inclusive()) {
        return n -> n >= rule.minimum()
                 && n <= rule.maximum();
    }

    return n -> n > rule.minimum()
             && n < rule.maximum();
}
```

A `ScoreRule` record holding only primitives is a stable value. Using a record also lets you store, transmit, and log **configuration parameters** without serializing lambda code.

### Distinguish Persisting Policy from Persisting Functions

A `Predicate` is a behavioral object, **not a convenient configuration representation for DB storage, JSON export, or UI display**. Usually store `ScoreRule`, then reconstruct the predicate at the boundary when needed.

## 9. Predicate Factories for Business Conditions

A screen might require:

- Price between `min` and `max`.
- Only items in stock.
- Must contain a set of tags.

We can create individual predicates:

```java
record Product(
    String sku,
    long priceCents,
    int stock,
    java.util.Set<String> tags) {}

static java.util.function.Predicate<Product>
        priceBetween(long min, long max) {
    if (min < 0 || max < min) {
        throw new IllegalArgumentException("Invalid price range");
    }
    return product -> product.priceCents() >= min
                   && product.priceCents() <= max;
}

static java.util.function.Predicate<Product> inStock() {
    return product -> product.stock() > 0;
}

static java.util.function.Predicate<Product>
        hasAllTags(java.util.Set<String> required) {
    java.util.Set<String> stable =
        java.util.Set.copyOf(required);
    return product -> product.tags().containsAll(stable);
}
```

These snippets are **logic patterns** without validation and defensive copying on `Product.tags`; in a real system, make `Product` a contract-compliant value model before treating the entire predicate as pure.

Composing rules:

```java
var selectedRule = priceBetween(1000L, 5000L)
    .and(inStock())
    .and(hasAllTags(java.util.Set.of("java")));
```

No `filterProducts` method taking piles of parameters and nested branches is needed.

## 10. Composing `and`, `or`, and `negate` Properly

With configured predicates:

```java
import java.util.function.Predicate;

Predicate<Integer> atLeast70 = atLeast(70);
Predicate<Integer> atLeast90 = atLeast(90);
Predicate<Integer> below70 = atLeast70.negate();
```

We can organize multi-group logic:

```java
Predicate<Integer> passOrSpecial =
    atLeast70.or(n -> n == 42);

Predicate<Integer> excludeSpecial =
    passOrSpecial.and(n -> n != 42);
```

### Parentheses Are Part of the Policy

Two distinct logics:

\[
a\land(b\lor c)
\]

and:

\[
(a\land b)\lor c.
\]

If every candidate must be authorized `a` and also satisfy either `b` or `c`, write:

```java
Predicate<Candidate> authorized =
    Candidate::authorized;

Predicate<Candidate> eligible =
    Candidate::eligible;

Predicate<Candidate> exceptional =
    Candidate::exceptional;

Predicate<Candidate> rule =
    authorized.and(eligible.or(exceptional));
```

`Candidate` here is an illustrative type with corresponding accessors, not a Java SE class.

### Short-Circuiting

`and` skips the second predicate if the first returns `false`; `or` skips the second branch when the first returns `true`. Never hide side effects like counting, logging, or DB fetches inside predicates expecting them to run every time.

## 11. `Function<T,R>` Factories: Configuring Transformations

Predicates only return booleans; function factories can also build value transformations:

```java
import java.util.Locale;
import java.util.function.UnaryOperator;

static UnaryOperator<String> normalizeWith(
        Locale locale) {
    java.util.Objects.requireNonNull(locale, "locale");

    return input -> input
        .strip()
        .toLowerCase(locale);
}

UnaryOperator<String> stableKey =
    normalizeWith(Locale.ROOT);

System.out.println(stableKey.apply("  JAVA  ")); // java
```

`Locale` obeys a stable value contract; `Locale.ROOT` expresses key-normalization policy independent of the environment's default locale.

**Distinction needed:** normalizing technical tags/keys differs from sorting human names in a specific language. `toLowerCase(Locale.ROOT)` does not handle all Unicode/collation rules by itself.

### When Should You Create a Function?

- One configuration is reused across many data items.
- You want to swap policies easily in tests.
- You want to avoid passing the same 3–5 constant parameters repeatedly.
- You want to give a lower layer a transformation **with narrower privileges** instead of the whole service object.

## 12. Comparator Factories: Configuring Sort Order

A function factory can return a `Comparator`:

```java
import java.util.Comparator;

record Student(
    long id,
    String name,
    int score,
    int yearsExperience) {}

enum SortMode {
    SCORE_DESC,
    EXPERIENCE_DESC,
    NAME_ASC
}

static Comparator<Student> studentOrderFor(SortMode mode) {
    return switch (mode) {
        case SCORE_DESC ->
            Comparator.comparingInt(Student::score)
                .reversed()
                .thenComparingLong(Student::id);

        case EXPERIENCE_DESC ->
            Comparator.comparingInt(
                Student::yearsExperience
            ).reversed()
             .thenComparingLong(Student::id);

        case NAME_ASC ->
            Comparator.comparing(
                Student::name,
                String.CASE_INSENSITIVE_ORDER
            ).thenComparingLong(Student::id);
    };
}
```

`SortMode` is **policy data**; `Comparator` is **behavior built from policy**.

### Scope of `reversed()`

`reversed` flips **the entire comparator built up to that point**, not just an arbitrary key. To sort by descending score and descending experience, reverse each key comparator individually before chaining:

```java
Comparator<Student> bothDescending =
    Comparator.comparingInt(Student::score)
        .reversed()
        .thenComparing(
            Comparator.comparingInt(
                Student::yearsExperience
            ).reversed()
        )
        .thenComparingLong(Student::id);
```

Comparators must be consistent, transitive, and never read mutable state that changes ordering mid-comparison. Building a comparator from immutable configuration helps preserve these laws, **but does not guarantee** `Student` data is immutable if the class has mutable fields.

## 13. `UnaryOperator<T>` and `BinaryOperator<T>`

These two functional interfaces are especially convenient when input and output types match:

- `UnaryOperator<T>`: \(T \rightarrow T\).
- `BinaryOperator<T>`: \((T,T)\rightarrow T\).

Example factory returning a numeric shift:

```java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator translateBy(int delta) {
    return x -> Math.addExact(x, delta);
}
```

Or a factory returning a saturating sum:

```java
import java.util.function.BinaryOperator;

static BinaryOperator<Long> cappedSum(long cap) {
    if (cap < 0) {
        throw new IllegalArgumentException("Negative cap");
    }

    return (a, b) -> {
        if (a < 0 || b < 0) {
            throw new IllegalArgumentException("Negative input");
        }
        long sum = Math.addExact(a, b);
        return Math.min(sum, cap);
    };
}
```

**Limits to understand:** `cappedSum` must not be used carelessly with out-of-domain inputs or parallel reductions with an incompatible identity. If used for parallel reduction, check associativity, identity element, overflow, and accumulator requirements across the exact domain.

### Primitive Specialized Interfaces

In Java, `IntUnaryOperator`, `LongUnaryOperator`, and `DoubleUnaryOperator` help avoid boxing compared to `Function<Integer,Integer>` when transforming primitives repeatedly.

## 14. Partial Application: Fixing Some Parameters Up Front

A function with two parameters:

```java
static long discountedPrice(
        long originalPriceCents,
        int discountPercent) {
    if (originalPriceCents < 0
            || discountPercent < 0
            || discountPercent > 100) {
        throw new IllegalArgumentException("Invalid input");
    }

    long discount = Math.multiplyExact(
        originalPriceCents,
        discountPercent
    ) / 100L;

    return Math.subtractExact(
        originalPriceCents,
        discount
    );
}
```

To reuse a fixed discount rate repeatedly, create:

```java
import java.util.function.LongUnaryOperator;

static LongUnaryOperator discountBy(int percent) {
    if (percent < 0 || percent > 100) {
        throw new IllegalArgumentException("Invalid percent");
    }

    return price -> discountedPrice(price, percent);
}

LongUnaryOperator memberDiscount = discountBy(10);
```

**Partial application** means supplying some parameters in advance and receiving a function waiting for the remaining parameters.

### How Does It Differ from Closures?

A closure is the mechanism for **retaining a lexical environment**. Partial application is a **way of using** that mechanism to fix some arguments. Not every closure is strictly partial application; a closure may combine several configuration values to craft new logic.

### Beware of Overflow

The percentage formula using `Math.multiplyExact` rejects cases where the intermediate product overflows `long`, even if the divided result would fit. If all non-negative `long` values must be supported, compute the intermediate step using `BigInteger` or an appropriate currency type. The final program in this lesson illustrates that approach.

## 15. Currying: Expressing Multi-Parameter Functions as Single-Parameter Functions

In type terms:

\[
f : (A,B)\rightarrow C
\]

can be expressed in curried form:

\[
curry(f):A\rightarrow(B\rightarrow C).
\]

In Java:

```java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, Integer, Integer> add =
    Math::addExact;

Function<Integer, Function<Integer, Integer>> curriedAdd =
    a -> b -> Math.addExact(a, b);

int direct = add.apply(2, 3);
int curried = curriedAdd.apply(2).apply(3);

System.out.println(direct);  // 5
System.out.println(curried); // 5
```

`curriedAdd.apply(2)` returns a new function waiting for `b`. It is a **function factory**.

### When Is Currying Useful?

- Argument supply order splits naturally by context.
- You want to compose single-parameter functions.
- You want to return an initial configuration step.
- You want to build a rule DSL out of function values.

### When Should You Avoid Forcing Currying?

In Java, `Function<A,Function<B,R>>` can be harder to read than a method with 2–3 well-named parameters. It can also allocate multiple intermediate function objects. Choose the form that best expresses the **business contract**, not currying just for the "functional" label.

## 16. `BiFunction` and Named Partial Application

Instead of writing two-level lambdas everywhere, write helpers:

```java
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> Function<B, R> bindFirst(
        BiFunction<A, B, R> function,
        A fixed) {
    java.util.Objects.requireNonNull(function);

    return value -> function.apply(fixed, value);
}

BiFunction<String, String, String> join =
    (prefix, text) -> prefix + text;

Function<String, String> errorTag =
    bindFirst(join, "ERROR: ");

System.out.println(errorTag.apply("Timeout"));
// ERROR: Timeout
```

This helper makes **which argument is fixed** explicit. Still, it does not automatically ensure null safety, deep immutability, or thread safety of `fixed`.

### Fixing the Second Parameter

```java
static <A, B, R> Function<A, R> bindSecond(
        BiFunction<A, B, R> function,
        B fixed) {
    java.util.Objects.requireNonNull(function);

    return value -> function.apply(value, fixed);
}
```

Watch parameter ordering when comparing `bindFirst` and `bindSecond`: they are structurally symmetric yet pin different positions of `BiFunction`. With multiple parameters of the same type, clear names and unit tests prevent accidental swaps.

## 17. `compose` and `andThen`: Configuring Step by Step

Given:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C,
\]

we can compose \(g \circ f\):

```java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> trim = String::strip;
Function<String, String> upper =
    s -> s.toUpperCase(Locale.ROOT);

Function<String, String> pipeline =
    trim.andThen(upper);

System.out.println(pipeline.apply("  java  ")); // JAVA
```

`f.andThen(g)` runs `f` first, then `g`. Conversely, `g.compose(f)` is also `g(f(x))`.

### Composing After Building Configured Functions

```java
Function<String, String> normalized =
    normalizeWith(Locale.ROOT);

Function<String, Integer> lengthAfterNormalize =
    normalized.andThen(String::length);

System.out.println(
    lengthAfterNormalize.apply("  JAVA  ")
); // 4
```

Because steps take and return immutable `String`s, composition is relatively easy to test. Still, a function performing logging, network calls, or mutable state updates mid-pipeline retains side effects; `andThen` does not convert it into a pure function.

### Identity and Associativity Laws

For pure functions over valid domains, composition has identity and associativity for results:

\[
id\circ f=f=f\circ id
\]

\[
h\circ(g\circ f)=(h\circ g)\circ f.
\]

For callbacks with side effects, changing evaluation order or counts can alter observable meaning. Value laws are not a license to freely move I/O to another step.

## 18. Per-Tenant Configuration via Data, Not Global State

A multi-tenant app may apply different policies. A dangerous design has callbacks read a mutable static variable:

```java
// Anti-pattern: never use global mutable tenant policy.
static int currentDiscountPercent = 0;

static long discount(long price) {
    return price * (100 - currentDiscountPercent) / 100;
}
```

If requests A and B run concurrently for two tenants, global state can be overwritten mid-processing.

Replace with:

```java
record TenantPolicy(
    String tenantId,
    int discountPercent) {

    TenantPolicy {
        if (tenantId == null || tenantId.isBlank()
                || discountPercent < 0
                || discountPercent > 100) {
            throw new IllegalArgumentException("Invalid tenant policy");
        }
    }
}

static java.util.function.LongUnaryOperator forTenant(
        TenantPolicy policy) {
    java.util.Objects.requireNonNull(policy, "policy");

    return price -> discountedPrice(
        price, policy.discountPercent()
    );
}
```

Each caller uses `forTenant(policyA)` or `forTenant(policyB)` to receive context-specific behavior. Requests do not mutate a shared `currentDiscountPercent`.

### Where Does Loading Policy Live?

If policy is loaded from a database or config service, **that loading step performs I/O**. A function factory is pure by value only once it receives a resolved `TenantPolicy`; the application service layer should load, validate, and capture the policy at the boundary.

## 19. Snapshot Configuration and Dynamic Configuration Are Two Different Contracts

A function factory building a rule from an immutable policy usually means **the policy is fixed when the function is created**:

```java
record RetryPolicy(int maxAttempts) {
    RetryPolicy {
        if (maxAttempts <= 0) {
            throw new IllegalArgumentException("Invalid attempts");
        }
    }
}

static java.util.function.IntPredicate withinAttempts(
        RetryPolicy policy) {
    return attempt -> attempt >= 1
                   && attempt <= policy.maxAttempts();
}
```

If `withinAttempts(new RetryPolicy(3))` is created initially, that rule keeps limit `3`. When an admin changes config to `5`, **the old rule does not update automatically**.

### Two Intentional Strategies

| Approach | Meaning | Pros | What must be handled |
| --- | --- | --- | --- |
| **Snapshot policy** | Function holds creation-time policy | Reproducible, easy to test, stable mid-request | Refresh/recreate on new config |
| **Dynamic policy** | Function reads current policy at execution | Reflects updates quickly | Races, consistency, latency, I/O |
| **Request-scoped snapshot** | Each request reads policy and creates its own rule | Consistent within one request | Load/validation cost |
| **Versioned policy** | Function accompanied by version | Auditable/reconcilable | Cache and version lifecycle management |

Good design does not claim snapshots are always better; it clearly defines **when config updates are allowed to take effect** and how callers verify versions.

### An Illustrative Business Requirement

Prices must be determined using **one consistent policy for the entire order**. Reading policy per line item could mix two versions in one result. In that case, taking one snapshot up front and passing the same rule across the whole calculation is far easier to control.

## 20. Do Not Capture a Capability and Call It a Pure Function

A factory can return a function calling a repository:

```java
interface PriceGateway {
    long currentPriceCents(String sku);
}

static java.util.function.ToLongFunction<String>
        livePriceWith(PriceGateway gateway) {
    return gateway::currentPriceCents;
}
```

`PriceGateway` is an illustrative port that may hit a DB, network, or mutable cache. The returned function **is not pure** merely because `gateway` was passed in rather than read from a global variable.

Distinguish:

1. **Explicit dependency:** having the port in the signature makes effect sources visible.
2. **Purity:** results do not depend on hidden state and callbacks have no side effects.

Dependency injection improves (1), without proving (2).

### Separating Capabilities from the Pure Core

```text
Application shell:
   [R] gateway.loadPrices(skus)
           |
           v
   [V] PriceSnapshot(version, prices)
           |
           v
Pure core:
   quoteWith(policy).apply(cartWithPrices)
           |
           v
   [V] Quote
           |
           v
Application shell:
   [W] Save / send / audit
```

With immutable price data and a validated policy snapshot, the pure core can compute a deterministic result. When prices can change in the DB, writes still require proper version/transaction checks.

## 21. Clock-Reading Factories vs. Timestamp-Accepting Factories

Design reading time in the factory:

```java
import java.time.Instant;
import java.util.function.Predicate;

static Predicate<Instant> expiredRelativeToCreation() {
    Instant capturedNow = Instant.now(); // Reads environment.
    return deadline -> capturedNow.isAfter(deadline);
}
```

The returned function may be stable relative to the captured instant, yet **the factory itself is impure** because it reads the clock.

Design accepting timestamp as a value:

```java
static Predicate<Instant> expiredAt(Instant now) {
    java.util.Objects.requireNonNull(now, "now");
    return deadline -> now.isAfter(deadline);
}

Instant now = Instant.parse("2026-12-07T00:00:00Z");
Predicate<Instant> expired = expiredAt(now);
```

`expiredAt` builds behavior from an immutable `Instant`. Callers pick the snapshot timestamp and can test without relying on the system clock.

### Time Rules Have Different Meanings

- **Expired at request start:** capture `now` once upon receiving the request.
- **Expired at every check:** sample the clock on each check.
- **Expired at commit:** check against time/conditions at the write boundary.

Never replace a "real-time check" requirement with a fixed snapshot without checking business rules. The goal is **making time dependencies explicit**, not erasing every clock read.

## 22. Randomness: Seeds, Generators, and Input Values

Like clocks, a factory can capture a mutable `Random`:

```java
import java.util.Random;
import java.util.function.IntSupplier;

static IntSupplier randomInRange(Random rng, int bound) {
    if (bound <= 0) {
        throw new IllegalArgumentException("Invalid bound");
    }
    return () -> rng.nextInt(bound);
}
```

The returned `IntSupplier` has stateful behavior: each `getAsInt` advances the generator's state. Even if `rng` has a fixed seed, identical zero-argument calls yield different results across invocations.

### Keeping the Core Pure by Value

```java
static String formatCode(int randomValue) {
    if (randomValue < 0 || randomValue > 9999) {
        throw new IllegalArgumentException("Out of range");
    }
    return "C-" + randomValue;
}
```

The shell generates the random number and calls `formatCode(randomValue)`. If reproducible PRNG sequences are needed, you can model **explicitly passed PRNG state** returning the next state alongside the value, though that is an advanced pattern; merely injecting a mutable `Random` object is not enough to call the callback pure.

## 23. Reader-Style: Passing Configuration Instead of Holding Global State

In functional programming, **Reader** typically describes a computation taking an **environment**:

\[
Reader<Env,A> \sim Env \rightarrow A.
\]

In Java, this can be modeled simply with `Function<Env,A>`:

```java
import java.util.function.Function;

record AppEnvironment(
    String region,
    int minimumScore) {}

Function<AppEnvironment, Boolean> ruleForScore75 =
    env -> 75 >= env.minimumScore();

boolean result = ruleForScore75.apply(
    new AppEnvironment("VN", 70)
);
```

Here the environment contains only **stable values**, so the callback can be pure. If the environment contains repositories, clocks, or loggers, `Function<Env,A>` is merely a capability wrapper and **does not eliminate side effects**.

### Factory and Reader Are Two Sides of the Same Idea

Function factory:

```java
Function<Integer, Boolean> configured =
    threshold -> threshold >= 70;
```

A factory taking `Env` first returns a processing function:

\[
Env \rightarrow (Input\rightarrow Output).
\]

Reader keeps `Env` as an argument until execution:

\[
Input \rightarrow (Env\rightarrow Output)
\]

or another fitting arrangement. Both make context explicit, differing in **when `Env` is supplied**. Reader/Monad does not guarantee inner functions are pure; that still depends on the environment and callbacks.

## 24. Function Factories and the Strategy Pattern

In OOP, we can express a policy via an interface:

```java
interface DiscountStrategy {
    long apply(long originalCents);
}

final class FixedPercentStrategy
        implements DiscountStrategy {
    private final int percent;

    FixedPercentStrategy(int percent) {
        this.percent = percent;
    }

    @Override
    public long apply(long price) {
        return discountedPrice(price, percent);
    }
}
```

With a functional interface:

```java
java.util.function.LongUnaryOperator tenPercent =
    discountBy(10);
```

Both can represent a **Strategy**. Differences:

| Factor | Class/interface strategy | Function factory |
| --- | --- | --- |
| Representation | Named dedicated type | Functional interface and closure |
| Multiple methods | Convenient | Often needs extra wrapper/record |
| Function composition | Manual | Convenient `compose`/`andThen` |
| Metadata visibility | Accessible via fields/methods | Lambdas do not self-describe config |
| DI frameworks | Easy bean configuration | Can also inject functional interfaces |
| Debugging | Named class, clear breakpoints | Lambdas can be harder to trace |
| Thread safety | Depends on state implementation | Depends on captured data and callback |

There is no universal rule that "lambdas beat classes." If a strategy has multiple states, lifecycle, logging, and multiple related operations, an explicit class can be easier to maintain. If behavior is small, pure, and maps one value to one value, a function factory is usually cleaner.

## 25. Function Factories and Dependency Injection Complement Each Other

A clean pattern is letting the application wiring layer create functions and inject them into services:

```java
import java.util.function.Function;

final class OrderPresenter {
    private final Function<String, String> normalizeName;

    OrderPresenter(Function<String, String> normalizeName) {
        this.normalizeName = normalizeName;
    }

    String display(String raw) {
        return normalizeName.apply(raw);
    }
}
```

Wiring layer:

```java
OrderPresenter presenter =
    new OrderPresenter(normalizeWith(
        java.util.Locale.ROOT
    ));
```

`OrderPresenter` does not need to know whether the function uses `Locale.ROOT` or another locale. In unit tests, you can pass `String::strip` or a deterministic stub rule.

### The Injection Contract Still Matters

If you inject `input -> repository.lookup(input)`, `display` performs I/O despite taking a `Function`. Use clear naming and contracts—for instance, a `NameLookup` port if it actually accesses the network.

**Function-as-dependency** works well when behavior is a small transformation. Never use `Function<Object,Object>` to obscure domain types and infrastructure contracts.

## 26. Error Handling: Validate Config on Creation, Data on Invocation

Consider a discount factory:

```java
static java.util.function.LongUnaryOperator validDiscount(
        int percent) {
    if (percent < 0 || percent > 100) {
        throw new IllegalArgumentException(
            "Discount percent must be 0..100"
        );
    }

    return price -> {
        if (price < 0) {
            throw new IllegalArgumentException(
                "Negative price"
            );
        }
        return discountedPrice(price, percent);
    };
}
```

Two distinct error layers:

- **Factory error:** invalid policy, e.g., `percent=150`. Caught once at rule-creation time.
- **Invocation error:** invalid per-call input, e.g., `price=-1`. Caught when processing data.
- **Infrastructure error:** if a callback calls a DB/HTTP service, it may hit timeouts or auth failures. That is a separate failure class and must not be conflated with input validation errors.

### When Errors Are Data Instead of Exceptions

If invalid user-supplied configurations happen frequently, `Result`/`Either` or a `sealed interface` can model success/failure as values instead of exceptions.

```java
sealed interface RuleBuildResult {
    record Ready(java.util.function.IntPredicate rule)
        implements RuleBuildResult {}

    record Invalid(String reason)
        implements RuleBuildResult {}
}
```

This illustrates a **result type** in Java 17. A rule holding a function works well **at runtime**, yet if policies must be serialized, store validated config data rather than trying to serialize lambdas.

## 27. Dynamic Configuration and `AtomicReference`

In long-running applications, a policy may be updated while running. One pattern stores an **immutable policy snapshot** in `AtomicReference`:

```java
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.LongUnaryOperator;

AtomicReference<TenantPolicy> current =
    new AtomicReference<>(
        new TenantPolicy("A", 10)
    );

long first = forTenant(current.get()).applyAsLong(1000L);
// 900

current.set(new TenantPolicy("A", 20));

long second = forTenant(current.get()).applyAsLong(1000L);
// 800
```

Each `current.get()` returns a policy reference under `AtomicReference`'s memory semantics. Building a function from **one snapshot** keeps that pass consistent on the same rule.

### Watch Out for Updating Multiple Related Configs

If policy, exchange rate, and threshold must stay mutually consistent, storing three independent `AtomicReference`s lets a request read **three different versions**. Combine them into **one snapshot record** published atomically via one reference, or rely on your store's consistency guarantees.

### Should You Cache Functions?

You can cache `policy version -> configured function` to avoid recreating per request. Verify:

- Does the key include every parameter affecting behavior?
- Is the cache invalidated when policies update?
- Does the function value retain large objects, connections, or tenant contexts?
- Is the cache bounded and thread-safe?

Do not cache speculatively; allocating small lambdas/closures is cheaper than most I/O. Measure workloads first.

## 28. Function Factories and Concurrency

A closure capturing only primitives, `String`s, or immutable records with no shared mutable state **is generally safe to share across threads**:

```java
java.util.function.IntPredicate pass = atLeast(80);

// Can call test concurrently with different ints
// without contending on a mutable counter inside pass.
```

Conversely, a factory returning a callback with an internal counter:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntUnaryOperator;

static IntUnaryOperator numbered() {
    AtomicInteger counter = new AtomicInteger();

    return n -> n + counter.incrementAndGet();
}
```

Each call depends on prior calls. `AtomicInteger` makes increments thread-safe per its API, yet the callback **is impure** and does not produce a fixed result from `n` alone.

### A Factory Can Create Isolated State and Still Be Stateful

```java
IntUnaryOperator a = numbered();
IntUnaryOperator b = numbered();
```

`a` and `b` have separate counters, yet each function still depends on internal state. Do not infer from "factory creates a fresh function per request" that the callback is effect-free.

### Safe Publication

When sharing functions/closures across threads, still publish references and captured data under appropriate memory-model guarantees. Capturing immutable data lowers value-race risk, yet does not replace happens-before rules or protect captured mutable capabilities.

## 29. Function Factories in `Stream` and `Optional`

A configured function is often used in a pipeline:

```java
import java.util.List;
import java.util.Locale;
import java.util.function.UnaryOperator;

UnaryOperator<String> normalize =
    normalizeWith(Locale.ROOT);

List<String> normalized = List.of(
        "  Java  ", " KOTLIN", "Scala "
    ).stream()
    .map(normalize)
    .toList();

System.out.println(normalized);
// [java, kotlin, scala]
```

With immutable `String` elements and an effect-free callback, verifying outputs is straightforward.

### Build Rule Before or Inside the Pipeline?

```java
// Build one configured function once.
UnaryOperator<String> rule = normalizeWith(Locale.ROOT);
List<String> result = values.stream()
    .map(rule)
    .toList();
```

Building the rule per element:

```java
List<String> result2 = values.stream()
    .map(value -> normalizeWith(Locale.ROOT).apply(value))
    .toList();
```

may produce the same values, yet needlessly repeats creation and config validation. When factories are expensive or stateful, the two forms also differ in timing and effects.

### `Optional`

```java
java.util.Optional<String> maybe = 
    java.util.Optional.of("  JAVA  ");

var fixed = maybe.map(normalize);
```

`Optional.map` invokes the callback immediately when the `Optional` holds a value; it lacks the lazy semantics of intermediate `Stream.map`. Even though both APIs are named `map`, execution timing differs. For Functor-like composition, value laws hold only when callbacks and domains satisfy the required conditions.

## 30. Complete Java 17+ Program: Pricing Function Factory

We will build a **runnable** Java 17+ lab with two contexts:

- **Retail:** 5% discount, shipping fee 3,000 cents if after-discount total is under 50,000 cents.
- **VIP:** 15% discount, free shipping when after-discount total is 30,000 cents or more; otherwise 3,000 cents.

Note that **cent** is simply an integer unit in this example, not a universal production currency model. Taxes, exchange rates, rounding rules, fees, and refunds require dedicated policies.

### Design Contract

1. `PricePolicy` is an immutable record holding all parameters.
2. `Cart` is a record holding a snapshot List of immutable `Line`s.
3. `quoteWith(policy)` returns `Function<Cart,Quote>` capturing a value-stable policy.
4. `calculate` is a transformation with no I/O, no clock, no RNG, and no mutation of `Cart`.
5. Discount uses basis points: \(10000\) bps = \(100\%\), **rounded down to whole cents** for non-negative values.
6. `Math.*Exact` and `BigInteger` prevent silent overflow.
7. `withinBudget` and `formatWith` are additional factories composable into pipelines.
8. A Retail function and a VIP function can run on the same `Cart` side by side without interfering.

### Complete Code

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.function.Function;
import java.util.function.Predicate;

public class PolicyFunctionFactoryLab {

    record Line(
            String sku,
            int quantity,
            long unitPriceCents) {

        Line {
            sku = Objects.requireNonNull(sku, "sku").strip();

            if (sku.isEmpty()
                    || quantity <= 0
                    || unitPriceCents < 0) {
                throw new IllegalArgumentException(
                    "Invalid cart line"
                );
            }
        }

        Line withQuantity(int next) {
            return new Line(sku, next, unitPriceCents);
        }

        long amountCents() {
            return Math.multiplyExact(
                unitPriceCents,
                (long) quantity
            );
        }
    }

    record Cart(String id, List<Line> lines) {
        Cart {
            id = Objects.requireNonNull(id, "id").strip();
            if (id.isEmpty()) {
                throw new IllegalArgumentException("Blank id");
            }

            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );

            Set<String> seen = new HashSet<>();
            for (Line line : lines) {
                Objects.requireNonNull(line, "line");
                if (!seen.add(line.sku())) {
                    throw new IllegalArgumentException(
                        "Duplicate SKU: " + line.sku()
                    );
                }
            }
        }

        Cart withQuantity(String sku, int next) {
            Objects.requireNonNull(sku, "sku");

            ArrayList<Line> updated =
                new ArrayList<>(lines.size());

            boolean found = false;
            for (Line line : lines) {
                if (line.sku().equals(sku)) {
                    updated.add(line.withQuantity(next));
                    found = true;
                } else {
                    updated.add(line);
                }
            }

            if (!found) {
                throw new IllegalArgumentException(
                    "Unknown SKU: " + sku
                );
            }

            return new Cart(id, updated);
        }

        long subtotalCents() {
            long sum = 0L;
            for (Line line : lines) {
                sum = Math.addExact(
                    sum,
                    line.amountCents()
                );
            }
            return sum;
        }
    }

    record PricePolicy(
            String name,
            int discountBps,
            long flatShippingCents,
            long freeShippingFromCents) {

        PricePolicy {
            name = Objects.requireNonNull(
                name, "policy name"
            ).strip();

            if (name.isEmpty()
                    || discountBps < 0
                    || discountBps > 10_000
                    || flatShippingCents < 0
                    || freeShippingFromCents < 0) {
                throw new IllegalArgumentException(
                    "Invalid pricing policy"
                );
            }
        }
    }

    record Quote(
            String policyName,
            long subtotalCents,
            long discountCents,
            long shippingCents,
            long payableCents) {}

    // Factory: Config -> (Cart -> Quote).
    static Function<Cart, Quote> quoteWith(
            PricePolicy policy) {
        Objects.requireNonNull(policy, "policy");

        return cart -> calculate(cart, policy);
    }

    // Pure core: result depends solely on Cart and PricePolicy.
    static Quote calculate(Cart cart, PricePolicy policy) {
        Objects.requireNonNull(cart, "cart");
        Objects.requireNonNull(policy, "policy");

        long subtotal = cart.subtotalCents();

        // BigInteger intermediate prevents overflow
        // when subtotal * discountBps exceeds long.
        long discount = BigInteger.valueOf(subtotal)
            .multiply(
                BigInteger.valueOf(policy.discountBps())
            )
            .divide(BigInteger.valueOf(10_000L))
            .longValueExact();

        long afterDiscount =
            Math.subtractExact(subtotal, discount);

        long shipping =
            afterDiscount >= policy.freeShippingFromCents()
                ? 0L
                : policy.flatShippingCents();

        long payable = Math.addExact(
            afterDiscount, shipping
        );

        return new Quote(
            policy.name(),
            subtotal,
            discount,
            shipping,
            payable
        );
    }

    // Factory creating a predicate from a budget limit.
    static Predicate<Quote> withinBudget(long maxCents) {
        if (maxCents < 0) {
            throw new IllegalArgumentException(
                "Negative budget"
            );
        }
        return quote ->
            quote.payableCents() <= maxCents;
    }

    // Factory creating a formatting rule for a chosen unit.
    static Function<Quote, String> formatWith(String unit) {
        unit = Objects.requireNonNull(unit, "unit").strip();
        if (unit.isEmpty()) {
            throw new IllegalArgumentException("Blank unit");
        }

        // unit was reassigned so it is not effectively final.
        // Capture a final value before lambda capture.
        final String fixedUnit = unit;

        return quote ->
            quote.policyName() + ": "
            + quote.payableCents() + " " + fixedUnit;
    }

    static Cart sampleCart() {
        return new Cart(
            "C-1",
            List.of(
                new Line("BOOK", 2, 15_000L),
                new Line("PEN", 1, 10_000L)
            )
        );
    }

    public static void main(String[] args) {
        Cart cart = sampleCart();

        PricePolicy retail = new PricePolicy(
            "retail",
            500,     // 5% discount.
            3_000L,  // Flat shipping fee.
            50_000L  // Free if after-discount >= 50000.
        );

        PricePolicy vip = new PricePolicy(
            "vip",
            1_500,   // 15% discount.
            3_000L,
            30_000L
        );

        Function<Cart, Quote> retailQuote =
            quoteWith(retail);

        Function<Cart, Quote> vipQuote =
            quoteWith(vip);

        Quote standard = retailQuote.apply(cart);
        Quote priority = vipQuote.apply(cart);

        System.out.println(
            standard.payableCents()
        ); // 41000

        System.out.println(
            priority.payableCents()
        ); // 34000

        Predicate<Quote> maxBudget =
            withinBudget(40_000L);

        System.out.println(
            maxBudget.test(standard)
        ); // false

        System.out.println(
            maxBudget.test(priority)
        ); // true

        Function<Cart, String> presentRetail =
            retailQuote.andThen(formatWith("cents"));

        System.out.println(presentRetail.apply(cart));
        // retail: 41000 cents

        Cart changed = cart.withQuantity("BOOK", 3);

        System.out.println(cart.subtotalCents());
        // 40000

        System.out.println(changed.subtotalCents());
        // 55000

        System.out.println(
            retailQuote.apply(changed).payableCents()
        ); // 52250
    }
}
```

### Hand-Calculated Verification

For the initial `Cart`:

\[
subtotal=2\cdot15000+1\cdot10000=40000.
\]

**Retail** discounts \(500/10000=5\%\):

\[
discount=40000\cdot 500/10000=2000.
\]

After-discount is \(38000\), under the \(50000\) threshold, so shipping \(3000\) is added:

\[
payable_{\text{retail}}=38000+3000=41000.
\]

**VIP** discounts \(1500/10000=15\%\):

\[
discount=40000\cdot1500/10000=6000.
\]

After-discount is \(34000\), meeting the \(30000\) free-shipping threshold:

\[
payable_{\text{VIP}}=34000.
\]

Changing `BOOK` to 3 copies yields a new `Cart` with `subtotal=55000`. Retail discounts \(2750\), leaving \(52250\), which qualifies for free shipping, so `payable=52250`. The old `Cart` retains its total of \(40000\).

### What the Lab Demonstrates

- Two functions created from **two immutable `PricePolicy` instances** do not interfere with each other.
- Functions can be passed as values, composed with formatters, and fed into predicates.
- No global `currentPolicy` variable or mutable `Cart` captured in closures is needed.
- `Cart.withQuantity` returns a new `Cart`, so the same function can price different cart versions cleanly.
- Using `BigInteger` for discount math avoids intermediate overflow; `Math.*Exact` catches overflow on line totals or additions.
- Configuration is **validatable, storable data**, and behavior is built from that data at runtime.

**Limitations:** the lab does not simulate DBs, real tax engines, payment transactions, refunds, distributed effects, or policy history. For reproducible quotes later, persist policy version, input pricing data, rounding rules, and effective timestamps per contract.

## 31. JUnit 5: Context-Aware Function Factory Testing

JUnit 5 is a testing library external to Java SE. The test file assumes the same package as `PolicyFunctionFactoryLab` to access package-private nested records/methods.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

import org.junit.jupiter.api.Test;

class PolicyFunctionFactoryLabTest {

    private PolicyFunctionFactoryLab.PricePolicy retail() {
        return new PolicyFunctionFactoryLab.PricePolicy(
            "retail", 500, 3_000L, 50_000L
        );
    }

    private PolicyFunctionFactoryLab.PricePolicy vip() {
        return new PolicyFunctionFactoryLab.PricePolicy(
            "vip", 1_500, 3_000L, 30_000L
        );
    }

    @Test
    void differentPoliciesDoNotInterfere() {
        var cart = PolicyFunctionFactoryLab.sampleCart();

        Function<PolicyFunctionFactoryLab.Cart,
                 PolicyFunctionFactoryLab.Quote> retailQuote =
            PolicyFunctionFactoryLab.quoteWith(retail());

        var vipQuote =
            PolicyFunctionFactoryLab.quoteWith(vip());

        var r1 = retailQuote.apply(cart);
        var v1 = vipQuote.apply(cart);
        var r2 = retailQuote.apply(cart);

        assertEquals(41_000L, r1.payableCents());
        assertEquals(34_000L, v1.payableCents());
        assertEquals(r1, r2);
    }

    @Test
    void budgetPredicateIsConfiguredOnce() {
        var within =
            PolicyFunctionFactoryLab.withinBudget(40_000L);

        var cart = PolicyFunctionFactoryLab.sampleCart();

        assertFalse(
            within.test(
                PolicyFunctionFactoryLab.quoteWith(
                    retail()
                ).apply(cart)
            )
        );

        assertTrue(
            within.test(
                PolicyFunctionFactoryLab.quoteWith(
                    vip()
                ).apply(cart)
            )
        );
    }

    @Test
    void oldCartIsUnchangedAfterUpdate() {
        var before = PolicyFunctionFactoryLab.sampleCart();
        var after = before.withQuantity("BOOK", 3);

        assertEquals(40_000L, before.subtotalCents());
        assertEquals(55_000L, after.subtotalCents());
        assertEquals(2, before.lines().get(0).quantity());
        assertEquals(3, after.lines().get(0).quantity());

        var factory =
            PolicyFunctionFactoryLab.quoteWith(retail());

        assertEquals(
            52_250L,
            factory.apply(after).payableCents()
        );
    }

    @Test
    void sourceListMutationDoesNotChangeCart() {
        var input =
            new ArrayList<PolicyFunctionFactoryLab.Line>();

        input.add(
            new PolicyFunctionFactoryLab.Line(
                "A", 1, 100L
            )
        );

        var cart =
            new PolicyFunctionFactoryLab.Cart("C", input);

        input.clear();

        assertEquals(1, cart.lines().size());
        assertEquals(100L, cart.subtotalCents());
    }

    @Test
    void invalidConfigurationsAreRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new PolicyFunctionFactoryLab.PricePolicy(
                "bad", 10_001, 0L, 0L
            )
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> PolicyFunctionFactoryLab.withinBudget(-1L)
        );
    }

    @Test
    void tooLargeCartIsDetected() {
        var large = new PolicyFunctionFactoryLab.Cart(
            "C",
            List.of(
                new PolicyFunctionFactoryLab.Line(
                    "BIG", 2, Long.MAX_VALUE
                )
            )
        );

        var calculator =
            PolicyFunctionFactoryLab.quoteWith(retail());

        assertThrows(
            ArithmeticException.class,
            () -> calculator.apply(large)
        );
    }

    @Test
    void functionCompositionKeepsCorrectOrder() {
        var quote =
            PolicyFunctionFactoryLab.quoteWith(retail());
        var format =
            PolicyFunctionFactoryLab.formatWith("cents");

        var display = quote.andThen(format);

        assertEquals(
            "retail: 41000 cents",
            display.apply(PolicyFunctionFactoryLab.sampleCart())
        );
    }
}
```

### What Else Should Be Tested Besides Outputs?

- Policy A does not alter results of Policy B.
- Two calls to a rule with **the same `Cart` value** return equal `Quote`s per `equals`.
- Factories reject invalid configuration when creating policies/predicates.
- Callbacks reject invalid inputs or overflow at application time.
- Updating `Cart` leaves the old `Cart` intact.
- Mutating a source collection after snapshotting does not affect `Cart`.
- Pipelines like `quote.andThen(format)` run in the right order.

**Note:** comparing two outputs does not automatically prove absence of hidden logging/mutation. Read the implementation, audit dependencies, and if I/O ports exist, use fakes/spies to verify side effects at boundaries.

## 32. Property-Based Testing for Configured Functions

A good function factory produces transformations testable via **general laws**, not only a few hand-picked examples.

### Policy-Pinning Law

For immutable policy `p` and immutable cart `c`:

\[
quoteWith(p)(c)=calculate(c,p).
\]

We can generate many valid `(p, c)` pairs and compare results using `Quote` equality.

### Identity Law with Zero Discount and Zero Fee

For a policy with `0` bps discount and `0` fee:

\[
payable(c,policy_0)=subtotal(c).
\]

Conditions must be explicit—such as no extra taxes/promotions or minimum fees.

### Discount Bounds Law

For `0 ≤ discountBps ≤ 10000` and non-negative subtotal:

\[
0 \le discount \le subtotal.
\]

This property is easy to check across many integers in the non-overflowing range.

### Cart Update Law

When changing a SKU's quantity, the old `Cart` stays unchanged, while the new total reflects the updated quantity at the fixed unit price. If prices/currencies/taxes depend on external changes, state the law relative to snapshots.

### JUnit Example Testing Multiple Sample Policies

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class DiscountPropertyTest {
    @Test
    void discountNeverExceedsSubtotalForValidBps() {
        var cart = PolicyFunctionFactoryLab.sampleCart();

        for (int bps = 0; bps <= 10_000; bps += 125) {
            var policy =
                new PolicyFunctionFactoryLab.PricePolicy(
                    "sample", bps, 0L, 0L
                );

            var quote =
                PolicyFunctionFactoryLab
                    .quoteWith(policy)
                    .apply(cart);

            assertTrue(quote.discountCents() >= 0L);
            assertTrue(
                quote.discountCents()
                    <= quote.subtotalCents()
            );
            assertEquals(
                quote.subtotalCents()
                    - quote.discountCents(),
                quote.payableCents()
            );
        }
    }
}
```

This tests over a **systematic finite set of values**, not a mathematical proof over every `long`. With a property-based library such as jqwik, generate valid carts with unique SKUs, bounded numbers, and valid bps policies; add dedicated tests for overflow and invalid inputs.

## 33. Errors and `Result` When Creating Dynamic Functions from External Config

When policy arrives from a UI, API, or file, parameters may be invalid:

```text
{ "discountBps": 15000, "shippingCents": -10 }
```

Do not build a closure and discover bad config only after processing many carts. A clean workflow:

```text
[Untrusted config]
      |
      v
[Parse + validate]
      |
      +--- invalid ---> [Validation errors]
      |
      v
[Immutable PricePolicy]
      |
      v
[Function factory: quoteWith(policy)]
      |
      v
[Function<Cart,Quote>]
```

### Where Errors Are Handled

- **Input parse errors:** wrong JSON types, missing fields, malformed syntax.
- **Policy validation errors:** invalid percentage/threshold.
- **Cart validation errors:** duplicate SKUs, non-positive quantities.
- **Arithmetic errors:** totals/intermediates outside type range.
- **Infrastructure errors:** DB/API unable to supply policies, failed transactions.

These branches mean different things. `Optional.empty` should never lump every error class into "no result."

If invalid configuration is a frequent case needing clear UI feedback, return `Result<ConfiguredFunction,ValidationErrors>` via a sealed type instead of throwing exceptions everywhere. This aligns with **errors-as-values** without requiring Monads just to replace a simple `if`.

## 34. Function Factories and Lifecycles: Do Not Retain Contexts Too Long

A closure can hold a **strong reference** to objects it captures. Example:

```java
final class RequestContext {
    final byte[] body;
    RequestContext(byte[] body) {
        this.body = body;
    }
}

static java.util.function.Supplier<Integer>
        lengthSupplier(RequestContext request) {
    return () -> request.body.length;
}
```

If that `Supplier` is stored in a long-lived singleton cache, it keeps `RequestContext` (and the large `body` array) reachable, growing retained heap.

Risks:

1. Retaining request/session/auth tokens beyond their allowed lifetime.
2. Holding connections, ORM entities, or proxies across requests.
3. Capturing an object with thread affinity or already closed.
4. Caching per-tenant functions without an eviction policy.
5. Accidentally retaining sensitive data in logs, debuggers, or long-lived heap.

### Capture Only Truly Needed Data

```java
static java.util.function.IntSupplier
        lengthValue(int knownLength) {
    return () -> knownLength;
}
```

Here the function does not retain the whole request. In real designs, when only a threshold or ID is needed, capture just that validated/snapshotted value.

**Never assume lambdas are serialized, inspected, or disposed automatically.** By default, a Java lambda is not a policy object with a stable long-term storage format.

## 35. Performance: Closure Counts, Boxing, and Work Inside

Creating and applying functions have potential costs:

- Lambda allocation or JVM optimization depending on implementation.
- Dispatching through a functional interface instead of an inlined method.
- Boxing/unboxing when using `Function<Integer,Integer>` instead of `IntUnaryOperator`.
- Copying config/collection snapshots when creating rules.
- Repeated work inside callbacks (normalizing, parsing, DB queries).
- Retaining large objects, increasing heap pressure.

### Pragmatic Measurement Rules

1. Build rules **once per policy** when policies are stable and reused.
2. Use primitive specialized interfaces in numeric hot loops when profiling shows significant boxing.
3. Hoist unchanging config preprocessing out of callbacks—e.g., normalize `requiredTags` once in the factory.
4. Never place DB queries or network calls inside mappers that can run per element.
5. Use JMH or proper profiling tools **when a real bottleneck exists**, with warm-up and realistic production conditions.
6. Never drop validation or immutability just for smaller microbenchmark numbers.

**There is no guarantee that "function factories are always faster than strategy classes."** Usually the primary wins are transparent policies, fewer hidden-state dependencies, and reusable logic.

## 36. Criteria for Choosing Function Factories vs. Ordinary Methods

A multi-parameter method can still be great:

```java
static long calculatePrice(
        long base,
        int percent) {
    return discountedPrice(base, percent);
}
```

If called once with two arguments, creating an intermediate `Function` may not add clarity.

Consider a function factory when:

- A policy is reused across **many input values**.
- Multiple contexts operate concurrently.
- You want to pass behavior with **narrowed privileges** to another component.
- You want to compose rules in `Stream`, `Optional`, or validation pipelines.
- You want to unit-test individual policies and composition without infrastructure.
- You want to encapsulate config normalization/validation at creation time.

An ordinary method/service/class can be better when:

- Configuration changes continuously and every call needs the "latest" values.
- Logic needs multiple operations with their own state/lifecycle.
- Behavior requires explicit metadata, versions, serialization, and observability.
- Callbacks involve long I/O, retries, timeouts, and complex transactions.
- Deeply nested closures make debugging harder than a named object.

**Deciding criterion:** which model clarifies inputs, effects, and responsibilities without unnecessary abstraction.

## 37. Checklist for Evaluating a Function Factory

### Configuration

- [ ] Does the policy have explicit values, validation, and versioning where needed?
- [ ] Does the factory freeze policy via snapshot or read dynamically? Are semantics documented?
- [ ] Do parameters have clear units, domains, and rounding rules?
- [ ] Are any fields mutable beans, Lists/Maps, or live contexts needing snapshots?
- [ ] Does it retain aliases to caches, requests, sessions, or ORM entities?
- [ ] When policies update, must old functions be replaced?

### Behavior

- [ ] Does the callback use only inputs and captured policy, avoiding hidden external state?
- [ ] Do any getters or method references secretly do I/O or update caches?
- [ ] Are config errors caught at creation and input errors caught at invocation?
- [ ] Are once-only mandatory side effects hidden inside `map`/`peek`?
- [ ] Are `andThen`/`compose` and `and`/`or` in the right order with proper grouping?
- [ ] Is a mutable accumulator shared during parallel execution?
- [ ] Are sources and results represented with appropriate immutability?

### Design and Operations

- [ ] How often is the function created vs. reused?
- [ ] Should policies be displayed/stored as data rather than serializing functions?
- [ ] Are large contexts or secrets retained in closures/caches?
- [ ] Are there unit tests for concurrent policies, config updates, `null`, and overflow?
- [ ] Are there separate integration tests for load/save/timeout/retry when I/O is involved?
- [ ] Was readability weighed against an injected strategy class or service?
- [ ] Was performance measured before optimizing lambdas/boxing/caching?

## 38. Common Errors and Misconceptions

| Misconception | Why is it wrong? | Fix |
| --- | --- | --- |
| "Returning a lambda means a pure higher-order function." | Factories/callbacks can perform I/O or mutate state | Inspect both creation and call timing plus dependencies |
| "`final` capture means an immutable object." | Lists/beans can still mutate | Snapshot or value objects |
| "Same inputs to a `Function` always yield the same output." | Closures can read mutable state | Inspect captured environment |
| "DI makes callbacks pure automatically." | Injected repositories still read DBs | Separate capabilities from values |
| "Function factories always allocate a new instance." | Java does not guarantee lambda identity | Rely on behavior and value equality |
| "Creating the function runs the callback immediately." | Stream callbacks can be lazy | Distinguish create/apply/terminal |
| "Policies auto-refresh when config changes." | Snapshot closures retain the old policy | Explicit versioning/refresh factory |
| "Global tenant policy is simpler." | Concurrent requests can mix contexts | Per-request/tenant policies |
| "Caching lambdas is free." | Can retain requests, tokens, large heaps | Retention/eviction policy |
| "Capturing `Random(seed)` is pure." | `Random` mutates state per draw | Pass explicit values/state |
| "`Clock.fixed` makes all Clock-using methods pure." | `Clock` is a capability, even if fixed yields constant reads | Extract `Instant` outside core |
| "`AtomicInteger` makes a callback pure." | Thread-safe mutation is still mutation | Keep counters out of pure rules |
| "Retrying a callback is safe because the function is immutable." | I/O may run multiple times | Idempotency/transactions |
| "`andThen` always preserves laws with I/O." | Side effects have observable ordering | Compose pure cores |
| "Creating a function per element is always fine." | Repeats policy validation/copying | Build once when contract allows |
| "Curried functions are always cleaner than methods." | Java generic types get long and hard to follow | Use when splitting parameters helps |
| "Lambdas hold data serializable as policies." | No stable default format | Store config and rebuild functions |
| "Strategy classes are outdated." | Multiple operations/lifecycles fit classes better | Choose by contract |
| "Pure functions need no overflow handling." | Pure math can still overflow | Validate domains, use `Math`/BigInteger |
| "Function factories make DB work atomic." | Value policies do not create transactions | Verify adapters/DB |
| "The same function means the same policy version forever." | Policies can go stale | Track effective timing |

## 39. Practice Exercises

### Exercise 1 — Identifying Higher-Order Functions

Consider `static IntUnaryOperator addBy(int offset)` returning `n -> n+offset`. Why is this a higher-order function? When does addition execute?

### Exercise 2 — Closures

Write a factory `atMost(int max)` returning `IntPredicate` checking `n <= max`. Create two predicates for `10` and `100` and test them on `25`.

### Exercise 3 — Capturing a Mutable `List`

A factory returns `value -> allowedList.contains(value)`. The caller mutates `allowedList` after creating the function. Why can the same input produce different results?

### Exercise 4 — Snapshotting Configuration

Fix Exercise 3 so the rule retains a stable `List` of `String`s. What condition must hold for the elements?

### Exercise 5 — Partial Application

From `BiFunction<String,String,String> combine`, use `bindFirst` to create a function prepending `"INFO: "`.

### Exercise 6 — Currying

Write the Java type for `String → (String → String)` joining prefix and message. Compare direct vs. curried invocation.

### Exercise 7 — Side-Effect Timing

A factory logs when called; its returned callback logs on `apply`. A `Stream.map` accepts the callback, with no terminal operation yet. Which log has run?

### Exercise 8 — Predicate Composition

Express the requirement: candidate is authorized **and** (score at least `90` **or** experience at least `8` years). Group `and`/`or` properly.

### Exercise 9 — Comparator Factories

Why does `Comparator.comparingInt(key).reversed().thenComparing(secondary).reversed()` not necessarily mean "both keys descending"?

### Exercise 10 — `Locale`

A factory normalizes technical names to lowercase. Why pass `Locale` explicitly instead of calling zero-argument `String.toLowerCase()`?

### Exercise 11 — Clock

`factory()` calls `Instant.now()` and captures it. Is the factory pure? Can the returned function be input-stable?

### Exercise 12 — Randomness

An `IntSupplier` captures a seeded `Random`. Why can repeated `getAsInt()` calls return different numbers?

### Exercise 13 — Tenants

Design two separate discount functions for tenant A (5%) and tenant B (15%) without a global `currentTenant` variable.

### Exercise 14 — Snapshot Config

An admin changes discount from 5% to 10%. Does a function already created at 5% update automatically? What do you do to apply 10%?

### Exercise 15 — Budget Predicate

Given Retail quote = 41,000 and VIP quote = 34,000, what will `withinBudget(40_000)` return for each?

### Exercise 16 — Java Lab

Why compute discount with `BigInteger` before dividing by `10,000` bps? What could happen if multiplying directly in `long`?

### Exercise 17 — Numeric Bounds

Build a single-line `Cart` with `quantity = 2` and `unitPriceCents = Long.MAX_VALUE`. What happens when calling `quoteWith` in the lab?

### Exercise 18 — Dynamic Config

A process uses `AtomicReference<PricePolicy>`. Why is reading the policy once per request better than reading after every line item if order totals must be consistent?

### Exercise 19 — Concurrency

A factory returns `n -> n + counter.incrementAndGet()`. Does `AtomicInteger` make the callback pure or idempotent?

### Exercise 20 — Function vs. Strategy

A rule has three operations, rich metadata, and a lifecycle requiring closing connections. Should you prefer a single `Function` or a contracted class/service? Explain the trade-off.

### Exercise 21 — Retained Memory

A lambda stored in a singleton cache captures an HTTP request containing a large byte array. What is the risk? How would you redesign it?

### Exercise 22 — Side Effects in Pipelines

A function factory builds a callback that logs an audit event and returns transformed data. It is passed to `stream.map(...).count()`. Can you guarantee the audit runs `N` times?

### Exercise 23 — Pure Core and Shell

Partition the flow "load exchange rate, build currency rule, convert multiple amounts, persist results" into P/R/W zones. Distinguish calculation logic from transactions.

### Exercise 24 — Properties

State one testable property for `quoteWith(policy)` when discount is `0` bps and shipping fee is `0`.

## 40. Exercise Solutions Guide

**Exercise 1.** This is a higher-order function because it **returns a function**. The inner addition runs only when the caller invokes `applyAsInt` on the returned function. If the factory validates or logs, those actions run at creation time.

**Exercise 2.** `static IntPredicate atMost(int max) { return n -> n <= max; }`. For `25`: the `10` rule returns `false`, the `100` rule returns `true`.

**Exercise 3.** The closure captures a reference to the mutable `List`; mutating the `List` changes the condition for the same input. `final`/effectively final does not make List contents immutable.

**Exercise 4.** Build `List<String> snapshot = List.copyOf(allowedList); return snapshot::contains;`. With immutable `String`s, structural copy suffices; with mutable bean elements, deeper conversion and consistent reads during copy are needed.

**Exercise 5.** `Function<String,String> info = bindFirst(combine, "INFO: ");`; calling `info.apply("Ready")` returns `"INFO: Ready"`.

**Exercise 6.** `Function<String,Function<String,String>> join = prefix -> value -> prefix + value;`. Direct uses `BiFunction.apply(prefix,value)`, while curried uses `join.apply(prefix).apply(value)`.

**Exercise 7.** The factory's log ran when creating the callback. The lambda body's log has not run merely from registering `Stream.map`; the callback may run when a terminal executes, barring optimizations/short-circuiting per contract.

**Exercise 8.** `authorized.and(highScore.or(veryExperienced))`. Place `authorized` outside the OR group to keep it mandatory.

**Exercise 9.** The trailing `reversed()` flips **the entire combined comparator**, not just `secondary`. Reverse the secondary comparator individually before `thenComparing`.

**Exercise 10.** `String.toLowerCase()` depends on the default locale. Passing `Locale.ROOT` for technical keys or an explicit locale for business rules keeps policies stable and explainable, though it does not replace full Unicode/collation rules.

**Exercise 11.** The factory is impure because it reads the clock. The returned function can be stable relative to the captured `Instant` if it reads no external state and has no side effects on invocation.

**Exercise 12.** `Random` holds internal state and advances on each draw. A fixed seed allows reproducing a sequence under suitable conditions, without turning individual zero-argument calls into pure functions.

**Exercise 13.** Build `TenantPolicy("A",5)` and `TenantPolicy("B",15)`, call `forTenant` for each, and keep separate functions. Do not use a mutable global `currentTenant`.

**Exercise 14.** No. The snapshot function still holds `5%`. Load/validate the new policy and create a new function, or use a dynamic architecture with explicit refresh/version contracts.

**Exercise 15.** Retail returns `false`, VIP returns `true` for the `40,000`-cent threshold.

**Exercise 16.** `subtotal * discountBps` can exceed `Long.MAX_VALUE` before dividing even when the final result fits. `BigInteger` preserves exact intermediates; `longValueExact` converts back to `long` without silent data loss.

**Exercise 17.** `Math.multiplyExact` when summing the line total throws `ArithmeticException` due to overflow instead of returning a wrong price.

**Exercise 18.** If each line reads policy at a different moment, one Quote can mix two policies. Reading a snapshot/version once per request (or transaction) enforces one consistent rule across the whole calculation.

**Exercise 19.** No. `AtomicInteger` makes counting thread-safe, yet the callback still depends on invocation count and mutates state—neither pure on `n` nor idempotent.

**Exercise 20.** A named class/service/strategy with an explicit contract models multiple operations, metadata, and lifecycles better than a single `Function`. Function factories fit small, self-contained behaviors without complex lifecycles.

**Exercise 21.** The closure keeps the request and large array reachable in heap, potentially retaining PII/tokens too long. Capture only needed values, avoid caching per-request objects, and enforce clear eviction/lifecycles.

**Exercise 22.** No. `Stream.count` can optimize away the mapper or partially traverse pipelines in other cases. Mandatory audits belong at effect boundaries with explicit count and transaction contracts.

**Exercise 23.** `[R]` load exchange rates into a snapshot; `[P]` build a rule from immutable rates and apply to immutable amounts; `[W]` persist results. Persistence needs version/transaction checks if external data can change.

**Exercise 24.** With `0` bps discount and `0` fee, `quoteWith(policy).apply(cart).payableCents() == cart.subtotalCents()` across valid non-overflowing carts with no extra taxes or fees.

## 41. Summary

A **function factory** is a **higher-order function** with model type \(Config \rightarrow (Input \rightarrow Output)\). It lets you build a **preconfigured** behavior for repeated reuse. Closures hold configuration values from the lexical environment; partial application fixes some arguments; currying turns multi-argument functions into chains of single-argument functions. In Java, these ideas are realized via lambdas, method references, and functional interfaces such as `Function`, `Predicate`, `UnaryOperator`, `IntUnaryOperator`, and `Comparator`.

The primary benefit is not terse syntax, but **separating policy (data) from behavior**, avoiding shared global variables across contexts, swapping rules easily in tests, and composing cleanly. An immutable `PricePolicy` can be validated, stored, and versioned; `quoteWith(policy)` creates a function applying that policy to many `Cart`s; `andThen`, `map`, and `filter` compose value transformations.

However, **returning a lambda does not prove purity**. Factories can read clocks or perform I/O upon creation; callbacks can capture mutable beans, `Random`, services, or caches and cause effects at runtime. Snapshot configuration differs from dynamic configuration, and both require clear effective-timing policies. Functions in Streams are also subject to lazy evaluation, short-circuiting, and optimizations, so never use them to hide mandatory audits or writes.

In real Java design, function factories fit **small, value-pure, reusable rules**; strategy classes, services, or DI can fit better when behavior involves multiple methods, metadata, lifecycles, and complex I/O. Control captured data, creation/invocation timing, error handling, overflow, concurrency, memory retention, and policy versions.

**Core principle:** whenever creating a function for a context, clearly answer: **"Which values are fixed? What happens only upon invocation? Is any external state read or mutated? When does updated configuration take effect?"**. When those four questions have verifiable answers, function factories become a powerful tool for clean, composable, maintainable behavior configuration.
