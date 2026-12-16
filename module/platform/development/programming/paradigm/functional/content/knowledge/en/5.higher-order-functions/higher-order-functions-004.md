# Returning Functions to Specialize a Behavior

## 1. A Problem: Same Algorithm, Many Policies

Imagine a sales system with many quote types: regular customers, loyalty members, wholesale channels, special campaigns. Price calculation follows the same steps—summing line totals, applying a discount, computing tax, producing a quote—yet **policy parameters** vary by situation.

A direct way to write it:

```java
Quote quote(
    Order order,
    int discountBasisPoints,
    int taxBasisPoints
) {
    // Calculate according to policy.
}
```

Every call site has to carry both parameters. When processing a list of orders under the *same* policy, we repeat the configuration:

```java
orders.stream()
    .map(order -> quote(order, 1000, 800))
    .toList();
```

We can split this into two phases:

1. **Select and pin the policy.**
2. **Apply the specialized behavior to many inputs.**

```java
Function<Order, Quote> standard =
    pricingFor(new PricingConfig(1000, 800));

List<Quote> quotes = orders.stream()
    .map(standard)
    .toList();
```

Here `pricingFor` is a **higher-order function** because it **returns a function**. The returned function is a value carrying behavior: it already remembers the policy, while still accepting an `Order` when invoked.

This lesson belongs to the **Higher-Order Functions** chapter, **FUNCTIONAL_PROGRAMMING** module. The module aims for functional programming thinking at the language-model level: *pure functions*, immutable data, higher-order functions, composition, recursion, and lazy evaluation; while also helping reason about side effects, Functors/Monads, and trade-offs when applying functional style to software design.

Examples use **Java 17**, focusing on mechanisms for **returning functions to specialize behavior** (*function factories, partial application, closures*). Functors/Monads, data streams, and OOP design are used only to connect ideas to real programs.

### Goals After This Lesson

1. Explain why a function taking/returning a function is a **higher-order function**.
2. Distinguish **creating behavior** from **executing behavior**.
3. Write factories returning `Function<T,R>`, `Predicate<T>`, `Comparator<T>`, and `UnaryOperator<T>`.
4. Understand how closures retain variables from outer scopes.
5. Distinguish **partial application** and **currying**, and when each makes sense.
6. Compose specialized functions using `compose` and `andThen`.
7. Design immutable configuration so behavior is predictable.
8. Spot risks of mutable captures, side effects, concurrency, and memory retention.
9. Test returned behavior as a value: outputs, laws, errors, order, and edge cases.
10. Decide when to use a function factory, OOP Strategy, an ordinary function, or a lookup table.

## 2. Higher-Order Functions: Accepting or Returning Functions

A **higher-order function** (HOF) is a function with at least one of two traits:

- **Accepts a function as a parameter**, e.g., `Stream.map(mapper)` or `List.removeIf(predicate)`.
- **Returns a function as a result**, e.g., `startsWith("FP")` returning `Predicate<String>`.

```text
HOF accepting a function:

    map : (A → B) × List<A> → List<B>

HOF returning a function:

    startsWith : String → (String → Boolean)

Ordinary function:

    length : String → Integer
```

The term "higher-order" describes the **input/output types of the function**, not algorithmic complexity or better performance.

### 2.1. Functions Treated as Values

In Java, functional interfaces such as `Function` or `Predicate` allow us to write:

```java
Function<String, Integer> length = String::length;

int n = length.apply("functional");
// n == 10
```

Functions can be stored in variables, placed in collections, passed through methods, and **returned from methods**. This does not turn Java into a purely functional language; it lets us express **a piece of behavior as a typed value**.

### 2.2. Two Distinct Points in Time

```java
Function<String, Boolean> matcher =
    startsWithPrefix("FP"); // Create behavior.

boolean accepted = matcher.apply("FP Java");
// Now invoke behavior.
```

If the factory is a pure function and does not validate an input string right away, calling the factory **does not apply the matcher to any string yet**. This separates **configuration** from **processed data**.

## 3. Starting with a Small Function Factory

Write a factory returning `Predicate<String>`:

```java
import java.util.Objects;
import java.util.function.Predicate;

static Predicate<String> startsWithPrefix(String prefix) {
    Objects.requireNonNull(prefix, "prefix");

    return text ->
        text != null && text.startsWith(prefix);
}
```

Usage:

```java
Predicate<String> startsWithJava =
    startsWithPrefix("Java");

Predicate<String> startsWithFP =
    startsWithPrefix("FP");

startsWithJava.test("Java 17"); // true
startsWithJava.test("FP");      // false
startsWithFP.test("FP");        // true
startsWithFP.test(null);        // false
```

We turned a general idea:

```text
startsWith(text, prefix)
```

into a family of named behaviors:

```text
startsWithJava(text)
startsWithFP(text)
```

without duplicating the `String.startsWith` logic.

### 3.1. Data Flow Diagram

```text
                       prefix = "Java"
                              │
                              ▼
                   startsWithPrefix(prefix)
                              │
                              ▼
                 Predicate<String> p
                              │
           ┌──────────────────┼──────────────────┐
           ▼                  ▼                  ▼
       p.test("A")      p.test("Java 17")   p.test("FP")
           │                  │                  │
           ▼                  ▼                  ▼
         false               true               false
```

**The factory fixes the constant parameter. The returned function continues accepting the varying parameter.**

## 4. Function Types Are an Important Part of Design

With:

```java
static Predicate<String> startsWithPrefix(
    String prefix
);
```

the equivalent mathematical type is:

```text
String → (String → Boolean)
```

Reading left-to-right:

- Accepts a `String` as the prefix.
- Returns a function accepting another `String`.
- The returned function returns a `boolean` result.

A general form:

```text
configure : Config → (Input → Output)
```

Examples:

| Factory | Fixed parameter | Returned function |
| --- | --- | --- |
| `startsWithPrefix(prefix)` | Prefix | `Predicate<String>` |
| `minimumAge(age)` | Minimum age | `Predicate<Person>` |
| `normalizeFor(locale)` | Locale | `UnaryOperator<String>` |
| `pricingFor(policy)` | Pricing policy | `Function<Order, Quote>` |
| `orderBy(field)` | Comparison rule | `Comparator<Product>` |
| `formatMoney(currency)` | Currency | `Function<Long,String>` |

Specialization **does not remove the generality** of the underlying algorithm; it moves certain parameters from **every invocation time** to **configuration time**.

### 4.1. Do Not Confuse `Function<T,R>` with `Supplier<R>`

`Function<T,R>` still requires an input `T`:

```java
Function<Integer, Integer> addTen =
    number -> number + 10;

addTen.apply(5); // 15
```

`Supplier<R>` takes no arguments when invoked:

```java
Supplier<Integer> answer =
    () -> 42;

answer.get(); // 42
```

If you specialize **every argument** of a calculation, you can return a `Supplier`. If varying input data still remains, `Function`/`Predicate`/`UnaryOperator`/`BiFunction` is the better choice.

## 5. Closures: Returned Functions "Carry" Data from Outer Scopes

Example:

```java
static Function<Integer, Integer> plus(int offset) {
    return value -> Math.addExact(value, offset);
}

Function<Integer, Integer> plusFive = plus(5);

plusFive.apply(10); // 15
plusFive.apply(-2); // 3
```

The variable `offset` is a parameter of the `plus` call. After `plus` returns, the lambda can still use `offset`. The mechanism combining **behavioral code** with values/references from the environment is a **closure**.

```text
call plus(5)
     │
     ▼
capture offset=5
     │
     ▼
Function<Integer,Integer> ─── apply(10) ──> 15
                      └────── apply(20) ──> 25
```

### 5.1. What Does Java Capture?

For primitive types like `int offset`, the closure stores the captured value under the corresponding semantics. For reference types, the closure holds a **reference to the object**—it does not automatically deep-copy the object.

```java
static Predicate<String> among(List<String> values) {
    return values::contains;
}
```

If `values` is a mutable `ArrayList` and the caller still holds a reference to it, the returned function can reflect future modifications to the List. This is a major risk when specializing.

### 5.2. Closures Can Outlive the Scope That Created Them

In Java, a local variable of a finished method does not need to "stay on the stack frame" for the lambda to use the captured value. The runtime ensures the closure retains enough information to apply later as long as the lambda remains reachable. This also means closures can **keep captured objects alive** longer than expected.

## 6. "Effectively Final" in Java 17

Java allows a lambda to capture a local variable/parameter only if it is `final` or **effectively final**—not reassigned after initialization.

```java
int threshold = 18;

Predicate<Integer> adult =
    age -> age >= threshold;
```

This is valid even though `threshold` lacks the `final` keyword, because it is never reassigned.

Invalid:

```java
int threshold = 18;

Predicate<Integer> adult =
    age -> age >= threshold;

// threshold = 21; // Uncommenting causes a compile error.
```

### 6.1. Why Does This Constraint Not Equal a "Deeply Immutable" Closure?

```java
List<String> allowed = new ArrayList<>(
    List.of("A")
);

Predicate<String> checker = allowed::contains;

allowed.add("B");

checker.test("B"); // true
```

The local variable `allowed` is not reassigned, so it is effectively final. Yet **the `ArrayList` object pointed to by the reference was still mutated**.

These are two different layers:

- **Not reassigning the variable**: Java's capture rule.
- **Not mutating object state**: data immutability property.

Never infer purity solely from `final`.

## 7. Specializing with Immutable Data: Fixing Semantics Too

If the intent is a set of conditions **fixed at creation time**, snapshot the input:

```java
static Predicate<String> amongSnapshot(
    Collection<String> source
) {
    Set<String> allowed = Set.copyOf(source);
    return allowed::contains;
}
```

Usage:

```java
List<String> source = new ArrayList<>(
    List.of("A")
);

Predicate<String> checker =
    amongSnapshot(source);

source.add("B");

checker.test("A"); // true
checker.test("B"); // false
```

`Set.copyOf` creates a Set disallowing structural modification and decouples it from the mutable source collection. If elements are immutable `String`s, the condition set has stable semantics.

### 7.1. Do Not Unconditionally Replace `List` with `Set`

In the membership example, deduplicating and ignoring order makes sense. But if behavior considers priority order, duplicate counts, or picking the first element, using a `Set` can **alter semantics**.

Choose a snapshot like:

```java
List<Rule> orderedRules =
    List.copyOf(sourceRules);
```

if **order** is part of the contract. Immutability does not require losing order or duplicates.

### 7.2. Mutable Elements Remain a Problem

`Set.copyOf(Collection<MutableRule>)` does not freeze the contents of each `Rule`. If `Rule` has setters or `equals`/`hashCode` depending on mutable state, check behavior can shift. For closures needing long-term stability, use **immutable rule value objects** and intentional snapshots.

## 8. Partial Application: Binding Part of the Arguments Up Front

Suppose a calculation takes two parameters:

```java
static long multiply(long a, long b) {
    return Math.multiplyExact(a, b);
}
```

We want to fix `a = 5` to get a multiply-by-five function:

```java
static LongUnaryOperator multiplyBy(long factor) {
    return value -> Math.multiplyExact(factor, value);
}

LongUnaryOperator timesFive = multiplyBy(5L);

timesFive.applyAsLong(7L); // 35
```

This is **partial application**: a multi-argument function is specialized by fixing some arguments, producing a function accepting the remaining arguments.

### 8.1. Why Is It Worth Doing?

When one parameter represents **policy** and another represents **data**, partial application creates a clean boundary:

```text
general:
    calculate(order, policy)

specialized:
    calculateWithPolicy(policy) -> (order -> result)
```

Callers processing individual orders do not have to re-supply the entire policy on every call.

### 8.2. Partial Application Is Not Necessarily Caching

```java
Function<Order, Quote> pricer =
    pricingFor(config);
```

`pricer` stores the policy. **It does not automatically store `Quote`s** for previously processed `Order`s. Each `pricer.apply(order)` typically recomputes the result. If memoization is needed, that is a **separate mechanism** requiring explicit cache and lifecycle contracts.

## 9. Currying vs. Partial Application: Close, Not Identical

**Currying** converts a multi-argument function into a chain of single-argument functions:

```text
f : (A, B) → C

curry(f) : A → (B → C)
```

**Partial application** is the operation of fixing one or more arguments to obtain a function with fewer remaining parameters.

In Java:

```java
BiFunction<Integer, Integer, Integer> sum =
    Integer::sum;

Function<Integer,
         Function<Integer, Integer>> curried =
    first -> second -> sum.apply(first, second);

Function<Integer, Integer> plusTen =
    curried.apply(10);

plusTen.apply(5); // 15
```

Here:

- `curried` reshapes the two-argument function.
- `curried.apply(10)` performs **partial application** for the first argument.
- `plusTen.apply(5)` executes the result.

### 9.1. A Generic `curry`

```java
static <A, B, R> Function<A, Function<B, R>> curry(
    BiFunction<? super A, ? super B, ? extends R> f
) {
    Objects.requireNonNull(f, "f");

    return a -> b -> f.apply(a, b);
}
```

Usage:

```java
Function<Integer, Function<Integer, Integer>> add =
    curry(Integer::sum);

int result = add.apply(10).apply(5);
// 15
```

### 9.2. A Named `bind` Helper Is Often More Readable

If the need is simply binding the first argument:

```java
static <A, B, R> Function<B, R> bindFirst(
    BiFunction<? super A, ? super B, ? extends R> f,
    A fixed
) {
    Objects.requireNonNull(f, "f");

    return varying -> f.apply(fixed, varying);
}
```

For many Java projects, `bindFirst` or a domain method like `pricingFor` is easier to read than long `Function<A,Function<B,R>>` chains.

## 10. Binding the Second Parameter: Parameter Order Matters

If a general function takes `Input` first and `Config` second:

```java
static Quote calculate(
    Order order,
    PricingConfig config
) {
    // ...
}
```

we want to pin `config` so the new function takes `order`:

```java
static <A, B, R> Function<A, R> bindSecond(
    BiFunction<? super A, ? super B, ? extends R> f,
    B fixed
) {
    Objects.requireNonNull(f, "f");

    return varying -> f.apply(varying, fixed);
}
```

Usage:

```java
Function<Order, Quote> pricer =
    bindSecond(
        Pricing::calculate,
        selectedConfig
    );
```

`Pricing` is an illustrative class containing `calculate`. Never assume `bindFirst` and `bindSecond` yield the same result when a function is **non-commutative**:

```java
BiFunction<Integer, Integer, Integer> subtract =
    (a, b) -> a - b;

Function<Integer, Integer> tenMinus =
    bindFirst(subtract, 10);     // 10 - x

Function<Integer, Integer> minusTen =
    bindSecond(subtract, 10);    // x - 10

tenMinus.apply(3); // 7
minusTen.apply(3); // -7
```

Specialization is part of the **parameter contract**, not just a syntax trick.

## 11. How to Read Complex Signatures Without Getting Lost

The following signatures are all conceptually valid:

```java
Function<String, Integer> parse;
Predicate<Person> isEligible;
UnaryOperator<String> normalize;
Comparator<Product> compare;
Function<Config, Function<Order, Quote>> factory;
```

Read layer by layer:

```text
Function<Config, Function<Order, Quote>>

       Config
         │ apply
         ▼
 Function<Order, Quote>
         │ apply(Order)
         ▼
        Quote
```

You can flatten types with a domain name instead of nesting generics too deeply:

```java
@FunctionalInterface
interface OrderPricer {
    Quote quote(Order order);
}
```

A business-named interface helps because:

- The method name is clearer than `apply`.
- Contract documentation or sensible default methods can be added.
- It reduces type mix-ups between `Function`s sharing the same signature but different meanings.
- It helps at major public API boundaries.

In exchange, it adds an abstraction to maintain. For local code, `Function<Order,Quote>` is usually enough.

## 12. A Function Factory for Data-Filtering Predicates

Suppose we need to filter orders by minimum total:

```java
static Predicate<Order> atLeast(long minimumCents) {
    if (minimumCents < 0L) {
        throw new IllegalArgumentException(
            "minimum must not be negative"
        );
    }

    return order -> subtotal(order) >= minimumCents;
}
```

`subtotal` is an illustrative pure calculation accepting `Order`. Then:

```java
Predicate<Order> largeOrder =
    atLeast(100_000L);

List<Order> selected = orders.stream()
    .filter(largeOrder)
    .toList();
```

Reading `filter(largeOrder)` is cleaner than repeating threshold expressions across many pipelines.

### 12.1. Validate Config Once in the Factory

`atLeast(-1)` can be rejected **right when building the behavior**, before any order is processed. This is an advantage of separating configuration: config errors surface at a clear boundary.

### 12.2. Check Input at Application Time If Needed

If `order` is `null`, `subtotal(order)` may throw `NullPointerException` per contract. Decide explicitly: is `null` an allowed input? If so, return `false` or `Result.Err`? Do not leave unpredictable `null` policies just for concise lambdas.

## 13. Combining Specialized Predicates

`Predicate<T>` provides `and`, `or`, and `negate`:

```java
Predicate<String> startsJava =
    startsWithPrefix("Java");

Predicate<String> longEnough =
    text -> text != null && text.length() >= 6;

Predicate<String> javaAndLong =
    startsJava.and(longEnough);

javaAndLong.test("Java 17"); // true
javaAndLong.test("Java");    // false
```

### 13.1. Value Logic vs. Execution Order

`and` and `or` have **short-circuit** semantics: if the right side is unnecessary to determine the Boolean outcome, it is not invoked.

```text
p.and(q):
    p(x) == false → false, q(x) not needed
    p(x) == true  → q(x)
```

In pure Boolean logic, `p && q` and `q && p` share the same truth value. Yet if a predicate has side effects, throws exceptions, is slow, or accepts a different input domain, **changing predicate order** can alter call counts, failure timing, and latency.

### 13.2. Specialization Does Not Excuse Skipping Purity

```java
Predicate<Order> eligible = order -> {
    externalService.charge(order);
    return true;
};
```

Even though typed as `Predicate<Order>`, this callback has a payment side effect. Using it in `filter`, especially with `parallelStream` or short-circuiting terminal operations, is dangerous. **Function types do not prove a callback is pure.**

## 14. Factory Creating `Comparator` for Sorting Criteria

A frequent example is specializing a comparison strategy.

```java
record Product(
    String sku,
    long priceCents,
    String name
) {}

static Comparator<Product> productOrder(
    boolean expensiveFirst
) {
    Comparator<Product> byPrice =
        Comparator.comparingLong(
            Product::priceCents
        );

    if (expensiveFirst) {
        byPrice = byPrice.reversed();
    }

    return byPrice.thenComparing(Product::sku);
}
```

Applied:

```java
List<Product> sorted = products.stream()
    .sorted(productOrder(false))
    .toList();
```

### 14.1. Be Careful with Reversing Criteria and Tie-Breaking

In the code above, `reversed()` applies to **the price comparator before adding the `sku` criterion**. Thus:

- Price ascends or descends according to `expensiveFirst`.
- On equal prices, SKU always ascends.

If you write:

```java
return Comparator
    .comparingLong(Product::priceCents)
    .thenComparing(Product::sku)
    .reversed();
```

both **price and SKU** reverse direction. The two versions encode **different business rules**.

### 14.2. Comparators Have Their Own Laws

A comparator must be consistent in sign, antisymmetric in sign, transitive, and obey equality-related expectations when used in comparator-based collections.

If `priceCents` or `sku` mutates during sorting, comparisons can break. Comparators should rely on stable data; a factory only packages the policy—it does not fix mutable state issues.

## 15. Factory Normalizing Data Based on `Locale`

Another specialization builds a language-specific normalizer:

```java
static UnaryOperator<String> normalizerFor(
    Locale locale
) {
    Objects.requireNonNull(locale, "locale");

    return text -> Objects
        .requireNonNull(text, "text")
        .strip()
        .toLowerCase(locale);
}
```

`Locale` in Java is a stable value suitable for capture here.

```java
UnaryOperator<String> normalizeRoot =
    normalizerFor(Locale.ROOT);

UnaryOperator<String> normalizeVietnamese =
    normalizerFor(Locale.forLanguageTag("vi"));

String result = normalizeRoot.apply("  JAVA  ");
// "java"
```

### 15.1. Not All Normalizations Are Equivalent

Lowercasing can differ across locales. Unicode case folding, diacritic handling, canonical normalization, and search rules are not identical to `String.toLowerCase`.

Pick factories by **data semantics** (e.g., identifier keys, display, or search), not just API convenience.

## 16. Factory Specializing Message Formatting

Suppose a system displays quantities with units:

```java
static Function<Integer, String> labelWith(
    String unit
) {
    Objects.requireNonNull(unit, "unit");

    return amount -> amount + " " + unit;
}
```

Usage:

```java
Function<Integer, String> kilograms =
    labelWith("kg");

Function<Integer, String> pieces =
    labelWith("items");

kilograms.apply(12); // "12 kg"
pieces.apply(3);     // "3 items"
```

This is a very simple returning-function example, yet it conveys the core idea: **a configuration parameter is "closed over" to yield a named business function**.

### 16.1. Avoid Mixing Formatted Data with Quantitative Data

A `Function<Long,String>` for formatting money must not become an input to calculations. Keep amounts as domain values such as `long cents` or `BigDecimal`, formatting only at the presentation layer. A formatting factory is a **boundary to presentation**, not where tax or discount decisions happen.

## 17. `compose` and `andThen`: Composing Specialized Functions

Java's `Function<T,R>` provides:

```java
f.andThen(g)
```

which means **run `f` first, then `g`**:

```text
f : A → B
g : B → C

f.andThen(g) : A → C
result = g(f(input))
```

Example:

```java
Function<String, String> strip =
    String::strip;

Function<String, Integer> length =
    String::length;

Function<String, Integer> lengthAfterStrip =
    strip.andThen(length);

lengthAfterStrip.apply("  Java  ");
// 4
```

Conversely:

```java
length.compose(strip)
```

runs **`strip` first, then `length`**, giving the same calculation chain on matching types.

### 17.1. Order Matters Greatly

```java
Function<String, String> addPrefix =
    s -> "X" + s;

Function<String, String> makeUpper =
    s -> s.toUpperCase(Locale.ROOT);
```

`addPrefix.andThen(makeUpper)` yields `"XABC"` on `"abc"`, and `makeUpper.andThen(addPrefix)` also happens to yield `"XABC"` in that snippet; use a lowercase prefix to see the difference:

```java
Function<String, String> addLowerPrefix =
    s -> "x" + s;

addLowerPrefix.andThen(makeUpper).apply("abc");
// "XABC"

makeUpper.andThen(addLowerPrefix).apply("abc");
// "xABC"
```

Thus composition is not commutative in general.

### 17.2. Composition Does Not Remove Side Effects

If `f` logs or reads a DB, `f.andThen(g)` still carries those effects. Functional thinking helps most when core functions have clear pure semantics.

## 18. Laws of Function Composition: Identity and Associativity

For pure functions total over their domain of definition:

**Identity**

```text
identity.andThen(f) ≡ f
f.andThen(identity) ≡ f
```

**Associativity**

```text
(f.andThen(g)).andThen(h)
    ≡
f.andThen(g.andThen(h))
```

These are laws about **return values** under appropriate preconditions. Never extrapolate them into "timing, logging, exceptions, and threading are all invariant" when callbacks have side effects or unstable external data.

### 18.1. Why Are These Laws Useful?

We can group processing pipelines into stages without changing results:

```text
(input → normalized) → validated → displayed
```

The groupings:

```text
(normalize then validate) then display

normalize then (validate then display)
```

return equivalent results when each function is pure and types/domains align.

### 18.2. Do Not Confuse with Commutativity

Associativity changes **grouping parentheses**, not **function order**. Never arbitrarily move `validate` ahead of `normalize` if validation depends on normalized data.

## 19. Function Factories and the Stream API: Create Once, Apply to Many Elements

```java
Function<String, String> normalize =
    normalizerFor(Locale.ROOT);

List<String> cleaned = names.stream()
    .map(normalize)
    .toList();
```

This is natural usage:

- The factory takes configuration (`Locale`).
- `map` takes a configured function.
- Each element is transformed into a new result.
- The Stream holds the pipeline with intermediate operation `map` until a terminal operation triggers it.

### 19.1. Factories Do Not Automatically Memoize Streams

If you create another Stream:

```java
List<String> a = names.stream()
    .map(normalize)
    .toList();

List<String> b = names.stream()
    .map(normalize)
    .toList();
```

the transformations execute across two separate pipelines when consumed. The `normalize` function is **reused as a behavioral value**, which does not mean **per-element results** are cached.

### 19.2. Do Not Reuse a Consumed Stream

```java
Stream<String> stream = names.stream()
    .map(normalize);

List<String> once = stream.toList();

// stream.count(); // Stream has already been consumed.
```

If you need a re-traversable source, create a new Stream from a stable collection or materialize results appropriately. Never cache an already-used Stream just because you want to reuse the same function.

## 20. Function Factories and `Optional`: Present vs. Absent Values

Suppose the input is `Optional<String>`:

```java
Optional<String> raw =
    Optional.of("  JAVA  ");

UnaryOperator<String> normalize =
    normalizerFor(Locale.ROOT);

Optional<String> cleaned =
    raw.map(normalize);

// Optional["java"]
```

Unlike `Stream`, `Optional.map` invokes the mapper **immediately during the `map` call** if the `Optional` holds a value; it does not build a lazy pipeline waiting for a terminal operation.

### 20.1. Distinguish Pure Mapping from Validation Failure

`Optional.empty()` means absence of a value; it carries no information about why an input failed. If multiple errors or error codes are needed, use a structured `Result`/`Validation` type instead of having a `Function` return `null` and turning every failure into `Optional.empty()`.

### 20.2. Specializing by Lifting into `Optional`

```java
static <A, B> Function<Optional<A>, Optional<B>>
liftOptional(Function<? super A, ? extends B> f) {
    Objects.requireNonNull(f, "f");

    return maybe -> maybe.map(f);
}
```

`liftOptional(normalize)` returns a function taking an `Optional<String>` and returning a mapped `Optional<String>`. This is an example of a **function returning a function**, connecting to Functor: lifting a value transformation into a transformation in the `Optional` context.

## 21. Functions Returning Functions with Multiple Configuration Stages

You can build a factory chain:

```java
static Function<Locale,
                Function<String, String>>
normalizerFactory() {
    return locale -> text ->
        text.strip().toLowerCase(locale);
}
```

Usage:

```java
Function<Locale, Function<String, String>> f =
    normalizerFactory();

Function<String, String> english =
    f.apply(Locale.ENGLISH);

String value = english.apply("  HELLO  ");
```

However, the more nested `Function<..., Function<..., ...>>` types appear, the harder Java code becomes to read. You do not need to "curry everything" to follow functional style.

### 21.1. A Domain-Named Factory Is Often Better

```java
static UnaryOperator<String> forLocale(
    Locale locale
) {
    return text -> text.strip().toLowerCase(locale);
}
```

Both share the same specialization idea. Choose the form with a clearer API, less generic nesting, and better readability for the team.

## 22. When to Return `Predicate`, `Function`, or `Comparator`?

| Returned behavior | Typical Java type | How invoked |
| --- | --- | --- |
| True/false rule | `Predicate<T>` | `test(T)` |
| Transformation `T → R` | `Function<T,R>` | `apply(T)` |
| Same-type transformation `T → T` | `UnaryOperator<T>` | `apply(T)` |
| Action with no output | `Consumer<T>` | `accept(T)` |
| Value producer with no input on call | `Supplier<R>` | `get()` |
| Comparing two values | `Comparator<T>` | `compare(T,T)` |
| Primitive `int → int` transform | `IntUnaryOperator` | `applyAsInt(int)` |
| Primitive `long` check | `LongPredicate` | `test(long)` |
| Two-argument function | `BiFunction<A,B,R>` | `apply(A,B)` |

Use the interface closest to the contract semantics to gain combinators and avoid unnecessary boxing on hot paths.

### 22.1. A Side-Effecting `Consumer` Is Not Inherently "Bad"

A factory returning a `Consumer` can make sense in the **imperative shell**:

```java
static Consumer<Event> writerFor(
    EventRepository repo
) {
    return repo::save;
}
```

This behavior has side effects. What matters is **explicitly identifying and managing the I/O boundary**, not pretending it is pure because it returned a lambda.

## 23. Common Pitfalls with Method References

A method reference can be concise:

```java
Function<String, Integer> size =
    String::length;
```

Notice the difference among:

- `ClassName::staticMethod`: references a static method.
- `object::instanceMethod`: has a **fixed receiver object**.
- `ClassName::instanceMethod`: the receiver becomes an argument of the functional interface.

Example:

```java
List<String> allowed = new ArrayList<>();
Predicate<String> isAllowed = allowed::contains;
```

`isAllowed` holds a reference to `allowed`. If the List is mutable, behavior shifts with the List. Method references **do not automatically guarantee the closure "took a snapshot."**

### 23.1. Capturing a Large Receiver

```java
final class Service {
    private final byte[] index =
        new byte[10_000_000];

    int indexSize() {
        return index.length;
    }

    Supplier<Integer> deferSize() {
        return this::indexSize;
    }
}
```

`deferSize` returns a `Supplier` whose receiver is `this`, which can keep the entire `Service` object and `index` array alive. If only a length snapshot is needed:

```java
Supplier<Integer> sizeSnapshot() {
    int size = index.length;
    return () -> size;
}
```

Yet this shifts **read timing** from Supplier invocation time to creation time; if the value can change, confirm the desired semantics.

## 24. Applied Example: A Pricing Policy

We will build a factory:

```text
pricingFor : PricingConfig → (Order → Quote)
```

Where:

- `PricingConfig` defines discount and tax rates in **basis points** (1 basis point = 0.01%).
- `Order` holds an immutable list of line items.
- `Quote` holds clear monetary breakdown fields, testable directly.
- The factory returns `Function<Order, Quote>`.
- No DB calls, clock reads, RNG, or mutating `Order` inside the core.

### 24.1. Why Use Basis Points?

Representing 10% as `1000` and 8% as `800` avoids `double` representation for rates. Still, `amount * bps / 10_000` requires explicit **rounding** and **overflow** policies. In this lesson we use **integer division truncating fractions for non-negative values** and `Math.multiplyExact` to signal overflow.

Real financial systems may require `BigDecimal`, explicit scale, rounding modes, or cent allocation policies; this lesson focuses on **higher-order functions**, not full financial standards.

## 25. Complete Java 17 Program: Factory Returning `Function<Order,Quote>`

Place the code below in **`HigherOrderPricingDemo.java`** inside a separate Java 17 project to run it.

```java
import java.util.List;
import java.util.Objects;
import java.util.ArrayList;
import java.util.function.Function;

public final class HigherOrderPricingDemo {

    private HigherOrderPricingDemo() {}

    public record Line(
        String sku,
        long unitPriceCents,
        int quantity
    ) {
        public Line {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank()) {
                throw new IllegalArgumentException(
                    "sku must not be blank"
                );
            }

            if (unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                    "price must not be negative"
                );
            }

            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive"
                );
            }
        }
    }

    public record Order(List<Line> lines) {
        public Order {
            lines = List.copyOf(lines);
        }
    }

    public record PricingConfig(
        int discountBps,
        int taxBps
    ) {
        public PricingConfig {
            if (discountBps < 0 ||
                discountBps > 10_000) {
                throw new IllegalArgumentException(
                    "invalid discount"
                );
            }

            if (taxBps < 0 ||
                taxBps > 10_000) {
                throw new IllegalArgumentException(
                    "invalid tax"
                );
            }
        }
    }

    public record Quote(
        long subtotalCents,
        long discountCents,
        long netCents,
        long taxCents,
        long totalCents
    ) {}

    public static long subtotal(Order order) {
        Objects.requireNonNull(order, "order");

        long result = 0L;

        for (Line line : order.lines()) {
            long lineTotal = Math.multiplyExact(
                line.unitPriceCents(),
                (long) line.quantity()
            );

            result = Math.addExact(
                result,
                lineTotal
            );
        }

        return result;
    }

    public static long fraction(
        long amountCents,
        int basisPoints
    ) {
        if (amountCents < 0L ||
            basisPoints < 0 ||
            basisPoints > 10_000) {
            throw new IllegalArgumentException(
                "invalid fraction arguments"
            );
        }

        return Math.multiplyExact(
            amountCents,
            (long) basisPoints
        ) / 10_000L;
    }

    public static Quote calculate(
        Order order,
        PricingConfig config
    ) {
        Objects.requireNonNull(config, "config");

        long subtotalCents = subtotal(order);

        long discountCents = fraction(
            subtotalCents,
            config.discountBps()
        );

        long netCents = Math.subtractExact(
            subtotalCents,
            discountCents
        );

        long taxCents = fraction(
            netCents,
            config.taxBps()
        );

        long totalCents = Math.addExact(
            netCents,
            taxCents
        );

        return new Quote(
                subtotalCents,
                discountCents,
                netCents,
                taxCents,
                totalCents
        );
    }

    public static Function<Order, Quote> pricingFor(
        PricingConfig config
    ) {
        PricingConfig snapshot =
            Objects.requireNonNull(config, "config");

        return order -> calculate(order, snapshot);
    }

    public static void main(String[] args) {
        Order order = new Order(
            List.of(
                new Line("A", 10_000L, 2),
                new Line("B", 5_000L, 1)
            )
        );

        PricingConfig config =
            new PricingConfig(1_000, 800);

        Function<Order, Quote> standard =
            pricingFor(config);

        Quote quote = standard.apply(order);

        if (quote.subtotalCents() != 25_000L ||
            quote.discountCents() != 2_500L ||
            quote.netCents() != 22_500L ||
            quote.taxCents() != 1_800L ||
            quote.totalCents() != 24_300L) {
            throw new AssertionError(
                "unexpected quote"
            );
        }

        List<Order> orders = List.of(order, order);

        List<Quote> quotes = orders.stream()
            .map(standard)
            .toList();

        System.out.println("single=" +
            quote.totalCents());

        System.out.println("count=" +
            quotes.size());
    }
}
```

Sample output:

```text
single=24300
count=2
```

### 25.1. Hand-Calculated Steps

```text
Line A: 10.000 × 2 = 20.000 cents
Line B:  5.000 × 1 =  5.000 cents
Subtotal           = 25.000 cents

Discount 10%       =  2.500 cents
Net                = 22.500 cents
Tax 8% of net      =  1.800 cents
Total              = 24.300 cents
```

Verify that running the code produces these exact numbers before modifying the factory.

### 25.2. Data Immutability Makes Closures Easy to Reason About

`PricingConfig` is a record containing only primitives, validated in its constructor. `Order` uses `List.copyOf` and `Line` holds `String`/primitives. Because no mutable references contribute to value meaning, the closure can reuse the config repeatedly without worrying about a caller mutating the policy through an alias.

### 25.3. Validate Once or Every Time?

The factory `pricingFor` rejects `null` when building behavior. `PricingConfig`'s constructor rejects out-of-range rates when creating the config. However, `Order` validation and calculations still occur on every `apply`.

This is a useful boundary:

```text
configuration errors → factory/constructor

per-order errors → apply(order)
```

### 25.4. The Returned Function Does Not Precompute Quotes

```java
Function<Order, Quote> standard =
    pricingFor(config);
```

This statement **does not create a `Quote`** and sums no order totals. Calling `standard.apply(order)` computes the quote. That is behavior specialization, not eager computation of all results.

## 26. Using Two Configurations to Create Two Independent Behaviors

```java
var standardConfig =
    new HigherOrderPricingDemo.PricingConfig(
        1_000, 800
    );

var loyaltyConfig =
    new HigherOrderPricingDemo.PricingConfig(
        1_500, 800
    );

Function<HigherOrderPricingDemo.Order,
         HigherOrderPricingDemo.Quote> standard =
    HigherOrderPricingDemo.pricingFor(
        standardConfig
    );

Function<HigherOrderPricingDemo.Order,
         HigherOrderPricingDemo.Quote> loyalty =
    HigherOrderPricingDemo.pricingFor(
        loyaltyConfig
    );
```

Both functions share the `calculate` algorithm, differing only in the configuration closed into the closure.

### 26.1. No Need to Create a Subclass for Every Policy

An OOP design might create:

```text
StandardPricingStrategy
LoyaltyPricingStrategy
WholesalePricingStrategy
CampaignPricingStrategy
...
```

When strategies differ only by a few parameters, a factory returning `Function` reduces the number of classes to manage. Yet if individual strategies carry distinct state/lifecycles/I/O or large public contracts, a dedicated interface/class can fit better.

### 26.2. Never Silently Build Policies from Untrusted Data

If `discountBps` arrives from a user's HTTP request, do not let users pick arbitrary discount rates. The factory only checks the **technical range `0..10000`**, not authorization regarding **who is permitted to use which policy**. Select approved policies from trusted config/permissions in the imperative shell, then pass the snapshot into the core.

## 27. Composing Specialization with a Presentation Step

Suppose the UI only needs the total formatted as text:

```java
Function<HigherOrderPricingDemo.Quote, String>
    displayTotal =
    quote -> quote.totalCents() + " cents";
```

We can use `andThen`:

```java
Function<HigherOrderPricingDemo.Order, String>
    quoteLine =
    standard.andThen(displayTotal);

String displayed = quoteLine.apply(order);
```

Diagram:

```text
PricingConfig
     │
     ▼
pricingFor
     │
     ▼
Order ── standard.apply ──> Quote
                                │
                                ▼
                          displayTotal
                                │
                                ▼
                              String
```

### 27.1. Business vs. UI Boundary

Replacing `displayTotal` with an operation that saves to a database or sends an email makes the entire composed function effectful. That is valid in some designs, yet it is no longer a pure **functional core**; errors, retries, and transactions must be managed separately.

## 28. A Behavior-Returning Factory Can Be Tested Independently

JUnit Jupiter 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.function.Function;
import org.junit.jupiter.api.Test;

class HigherOrderPricingDemoTest {

    private static HigherOrderPricingDemo.Order order() {
        return new HigherOrderPricingDemo.Order(
            List.of(
                new HigherOrderPricingDemo.Line(
                    "A", 10_000L, 2
                ),
                new HigherOrderPricingDemo.Line(
                    "B", 5_000L, 1
                )
            )
        );
    }

    @Test
    void policyIsAppliedToTheOrder() {
        var policy =
            new HigherOrderPricingDemo.PricingConfig(
                1_000, 800
            );

        Function<HigherOrderPricingDemo.Order,
                 HigherOrderPricingDemo.Quote> pricer =
            HigherOrderPricingDemo.pricingFor(policy);

        var quote = pricer.apply(order());

        assertEquals(25_000L, quote.subtotalCents());
        assertEquals(2_500L, quote.discountCents());
        assertEquals(22_500L, quote.netCents());
        assertEquals(1_800L, quote.taxCents());
        assertEquals(24_300L, quote.totalCents());
    }

    @Test
    void configurationIsRejectedUpFront() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new HigherOrderPricingDemo
                .PricingConfig(-1, 800)
        );

        assertThrows(
            NullPointerException.class,
            () -> HigherOrderPricingDemo
                .pricingFor(null)
        );
    }

    @Test
    void repeatedApplicationIsDeterministic() {
        var policy =
            new HigherOrderPricingDemo.PricingConfig(
                1_000, 800
            );

        var pricer =
            HigherOrderPricingDemo.pricingFor(policy);

        var order = order();

        assertEquals(
            pricer.apply(order),
            pricer.apply(order)
        );
    }
}
```

Key point: no need to **compare identity of two lambdas**. We test the **contract of the behavior** returned by the factory.

### 28.1. Avoid Over-Tight Implementation Tests

Do not assert runtime lambda class names, bytecode, allocated closure object counts, or `pricer1 == pricer2`. Java does not guarantee lambda instance representations as a public contract. Test results, errors, order, and effects promised by the API.

## 29. Testing Different Policies on the Same Input

```java
@Test
void twoPoliciesProduceDifferentQuotes() {
    var order = order();

    var standard = HigherOrderPricingDemo.pricingFor(
        new HigherOrderPricingDemo.PricingConfig(
            1_000, 800
        )
    );

    var loyalty = HigherOrderPricingDemo.pricingFor(
        new HigherOrderPricingDemo.PricingConfig(
            1_500, 800
        )
    );

    var first = standard.apply(order);
    var second = loyalty.apply(order);

    assertEquals(
        24_300L,
        first.totalCents()
    );

    assertEquals(
        22_950L,
        second.totalCents()
    );

    assertEquals(
        25_000L,
        first.subtotalCents()
    );

    assertEquals(
        25_000L,
        second.subtotalCents()
    );
}
```

**Independent calculation:** With a 15% discount, `discount = 3,750`, `net = 21,250`, `tax = 1,700`, `total = 22,950` cents. Expected test values are derived from this calculation, not copied from the implementation.

### 29.1. Why Must Expected Values Be Computed Independently?

A core skill is **computing expected values from the specification, independently of the implementation**. If an expected value was written wrong, fix the test based on verified math rather than altering the algorithm to match an ungrounded number. Tests should lock down the business contract, not echo the function under test.

## 30. Testing Immutability and Separation of Responsibilities

An experiment:

```java
@Test
void makingQuotesDoesNotModifyOrder() {
    var source = new java.util.ArrayList<>(
        List.of(
            new HigherOrderPricingDemo.Line(
                "A", 10_000L, 2
            )
        )
    );

    var order =
        new HigherOrderPricingDemo.Order(source);

    var pricer = HigherOrderPricingDemo.pricingFor(
        new HigherOrderPricingDemo.PricingConfig(
            1_000, 800
        )
    );

    var before = List.copyOf(order.lines());

    pricer.apply(order);
    pricer.apply(order);

    assertEquals(before, order.lines());

    source.add(
        new HigherOrderPricingDemo.Line(
            "B", 5_000L, 1
        )
    );

    assertEquals(before, order.lines());
}
```

These are two distinct contracts:

- The pricing function does not mutate `Order`.
- `Order`'s snapshot in its constructor is not later altered by the mutable source.

Keeping both verifies behavioral **purity** and data **immutability**.

## 31. Testing Boundary Errors and Arithmetic Overflow

```java
@Test
void invalidPriceConfigurationIsRejected() {
    assertThrows(
        IllegalArgumentException.class,
        () -> new HigherOrderPricingDemo
            .PricingConfig(10_001, 0)
    );
}

@Test
void arithmeticOverflowIsNotSilentlyWrapped() {
    var input = new HigherOrderPricingDemo.Order(
        List.of(
            new HigherOrderPricingDemo.Line(
                "A", Long.MAX_VALUE, 2
            )
        )
    );

    var pricer = HigherOrderPricingDemo.pricingFor(
        new HigherOrderPricingDemo.PricingConfig(
            0, 0
        )
    );

    assertThrows(
        ArithmeticException.class,
        () -> pricer.apply(input)
    );
}
```

If the domain requires mathematical sums exceeding `long`, change the representation (e.g., `BigInteger`) or policy. Never drop `Math.multiplyExact` just to make a benchmark look faster while letting monetary math silently wrap around.

### 31.1. Rounding Policy Must Be Documented Explicitly

`Math.multiplyExact(amount, bps) / 10_000L` rounds toward zero due to integer division; for positive amounts, that truncates fractions under 1 cent. If the application wants "round half up" or per-line rounding instead of order-level rounding, that is a **different formula**. Functional programming does not pick the right rounding policy for you.

## 32. A Factory Returning a Function Can Replace Repetitive Conditional Branches

Old example:

```java
static String normalize(
    String input,
    String region
) {
    if ("VN".equals(region)) {
        return input.strip()
            .toLowerCase(Locale.forLanguageTag("vi"));
    }

    if ("TR".equals(region)) {
        return input.strip()
            .toLowerCase(Locale.forLanguageTag("tr"));
    }

    return input.strip()
        .toLowerCase(Locale.ROOT);
}
```

When a request processes thousands of inputs for the same region, selecting the strategy once can clarify code:

```java
static UnaryOperator<String> normalizeForRegion(
    String region
) {
    Locale locale = switch (region) {
        case "VN" -> Locale.forLanguageTag("vi");
        case "TR" -> Locale.forLanguageTag("tr");
        default -> Locale.ROOT;
    };

    return normalizerFor(locale);
}
```

Then:

```java
UnaryOperator<String> normalize =
    normalizeForRegion(region);

List<String> result = values.stream()
    .map(normalize)
    .toList();
```

This does not guarantee it is **faster**. The JIT might optimize the old version too; the factory also allocates/holds a lambda. The clearest benefit is **separating policy selection from data processing**, after which performance can be measured if needed.

## 33. Avoid Building a Factory Out of a Giant `if` Tree

Function factories shine when each branch expresses **a small variant of shared behavior**. But if dozens of overlapping conditions pile up:

```java
Function<Order, Quote> forCustomer(
    Customer customer,
    Campaign campaign,
    Region region,
    Channel channel,
    ...
) {
    // Many interlocking branches.
}
```

a factory can turn into a dumping ground for **the entire business domain**, hard to test and maintain.

Better refinements usually include:

1. Modeling policies as **named immutable configuration**.
2. Factoring pure transformations into small functions.
3. Selecting policies at a single boundary.
4. Using composition or a domain-meaningful **Strategy interface** when variants are complex.
5. Separating I/O from computation.

Never abstract merely so "every function returns a function." **Readability and contracts are the primary design criteria.**

## 34. Function Factories vs. OOP Strategy Pattern

A Strategy interface:

```java
@FunctionalInterface
interface DiscountRule {
    long discount(long subtotalCents);
}
```

Factory:

```java
static DiscountRule fixedRate(int bps) {
    if (bps < 0 || bps > 10_000) {
        throw new IllegalArgumentException(
            "invalid discount"
        );
    }

    return amount ->
        Math.multiplyExact(amount, bps) / 10_000L;
}
```

A method accepting the Strategy:

```java
static long discountedTotal(
    long subtotal,
    DiscountRule rule
) {
    return Math.subtractExact(
        subtotal,
        rule.discount(subtotal)
    );
}
```

This structure is conceptually equivalent to `Function<Long,Long>`, yet `DiscountRule` and `discount` communicate the domain better.

### 34.1. When to Use a Dedicated Class?

A class can fit when behavior:

- Has multiple related methods or outcomes.
- Needs long-term versioning / public extension APIs.
- Carries state with its own lifecycle.
- Involves dependency injection, metrics, retries, or transactions.
- Implements complex multi-step strategies rather than a single callback.

Lambdas fit when **a single small behavior** and simple captured context suffice, without needing an object contract with multiple methods.

## 35. Specializing Behavior Based on an Environment (*Reader-style*)

Another perspective:

```text
ServiceFunction : Environment → (Request → Response)
```

Example:

```java
record Environment(
    int maxLength,
    String prefix
) {
    Environment {
        if (maxLength < 0) {
            throw new IllegalArgumentException();
        }

        Objects.requireNonNull(prefix);
    }
}

static Function<String, String> transformerFor(
    Environment env
) {
    Objects.requireNonNull(env, "env");

    return text -> {
        String normalized = text.strip();

        if (normalized.length() > env.maxLength()) {
            throw new IllegalArgumentException(
                "too long"
            );
        }

        return env.prefix() + normalized;
    };
}
```

This is a form of **environment-passing**: stable environment parameters are passed into the factory instead of read from a global singleton on every call.

### 35.1. Connection to the Reader Monad

In some functional libraries, `Reader<Env,A>` models an environment-dependent computation, and `map`/`flatMap` compose computations reading the same environment. This lesson uses plain Java `Env → (Input → Output)` functions and **needs no Monad library**. Do not label every function factory a full Reader Monad unless the abstraction's operations and laws are actually defined.

## 36. "Fixed" Values Can Still Be Live Data

```java
static Function<Order, Long> priceUsing(
    AtomicLong currentRate
) {
    return order -> Math.multiplyExact(
        subtotal(order),
        currentRate.get()
    );
}
```

The factory captures an `AtomicLong`. The `AtomicLong` reference itself is never reassigned, yet **its inner value can change**.

```text
t0: currentRate=2
    f(order) = 2 × subtotal

t1: currentRate=3
    f(order) = 3 × subtotal
```

If behavior must read "the latest rate at application time," this may match requirements. If stable quotes are required, it is the wrong design.

### 36.1. Snapshotting the Value at Creation Time

```java
static Function<Order, Long> priceUsingSnapshot(
    AtomicLong source
) {
    long rate = source.get();

    return order -> Math.multiplyExact(
        subtotal(order),
        rate
    );
}
```

Now the same `Order` produces a stable result based on the captured `rate`, though **the time `rate` is read** has changed. Confirm the policy against business requirements.

### 36.2. "Thread-Safe" Does Not Mean "Pure"

`AtomicLong` has thread-safe operations, yet calling `currentRate.get()` still depends on **mutable state**. Concurrency-safety guarantees differ from input-based determinism.

## 37. Factories Returning Stateful Functions: Examples to Avoid in the Functional Core

A factory returning a counter:

```java
static IntSupplier newCounter() {
    AtomicInteger counter = new AtomicInteger();

    return counter::incrementAndGet;
}
```

Each call to `newCounter` creates a new counter:

```java
IntSupplier first = newCounter();
IntSupplier second = newCounter();

first.getAsInt();  // 1
first.getAsInt();  // 2
second.getAsInt(); // 1
```

This is a **higher-order function returning a stateful function**. It is impure: the same `getAsInt()` call on the same `Supplier` returns different results over time.

### 37.1. When Can It Be Reasonable?

A local stateful generator in the imperative shell can be useful. Yet if placed inside `Stream.map` and parallelized, each callback updating the counter makes outcomes depend on execution order; contract and thread safety must be designed separately.

**Lesson:** "Function returning a function" is a program-structuring technique; **it does not turn every callback into a pure function by default**.

## 38. Thread Safety of Returned Functions

If a factory captures **immutable configuration** and the callback uses only stable inputs, the same `Function` can be shared across threads for reading without introducing shared mutable state from the callback itself.

```java
Function<Order, Quote> pricer =
    pricingFor(immutableConfig);

List<Quote> quotes = orders.parallelStream()
    .map(pricer)
    .toList();
```

In Section 25's program, calculations write no shared state, and `Order`/`PricingConfig` are immutable by structural design. Within valid numeric bounds and stable sources, the callback is **data-safe** for parallel execution.

However:

- `Function` **does not guarantee thread safety for all implementations**.
- Capturing a mutable `List`, DB connection, or mutable formatter can make the same `Function` unsafe.
- The source and its elements must remain stable while the pipeline runs.
- A function with side effects outside the core follows different rules.
- Parallelization has overhead and can be slower when per-item work is small.

### 38.1. Do Not Infer Concurrency Safety from "No Variable Reassignment"

```java
final List<String> cache = new ArrayList<>();
Function<String, Boolean> check = cache::contains;
```

The reference `cache` is `final`, yet the `ArrayList` remains mutable; if one thread mutates `cache` while another calls `check`, `final` provides zero guarantee of safe concurrent access.

## 39. Closures Holding References: A Hard-to-See Cost

Consider:

```java
static Predicate<String> permittedBy(
    List<String> largeConfig
) {
    return largeConfig::contains;
}
```

If the `Function` is stored in a long-lived registry, it can retain `largeConfig` and everything reachable from it. A syntactically tiny lambda can still pin an entire large data graph.

### 39.1. Minimize Captures When Possible

If only a few codes need checking:

```java
static Predicate<String> allowedForCurrentScope(
    List<String> allCodes
) {
    Set<String> needed =
        Set.copyOf(
            allCodes.stream()
                .filter(code -> code.startsWith("PUBLIC_"))
                .toList()
        );

    return needed::contains;
}
```

The returned function retains only the trimmed snapshot, without holding the caller's entire oversized list. Still, if requirements expect **live updates**, a snapshot changes semantics. Confirm data boundaries before optimizing memory.

### 39.2. Watch Out for `this::method`

Method references with a receiver capture `this`, potentially retaining an entire service object, large cache, or attached resources. If only a small configuration piece is needed, extract an immutable projection before creating the lambda.

### 39.3. A Live Closure Is Not Automatically a Memory Leak

If that behavior is still needed and captured data remains a valid dependency, retention is an intentional cost. A leak occurs when the owner retains the closure/data **longer than its real business lifecycle**, not simply because a heap profiler shows a lambda pointing to a List.

## 40. Laziness of Returned Functions Is Not Memoization

```java
static Supplier<Integer> delayedSum(
    List<Integer> values
) {
    return () -> values.stream()
        .mapToInt(Integer::intValue)
        .sum();
}
```

Calling `delayedSum(values)` only creates the `Supplier`, without computing the sum. Yet:

```java
Supplier<Integer> deferred =
    delayedSum(values);

int a = deferred.get();
int b = deferred.get();
```

**Two calls to `get` typically recompute twice.** And the `Supplier` holds a reference to `values`, which can also extend the source data's lifetime.

If the goal is **retaining one computed value**, use an eager result:

```java
int snapshotSum = values.stream()
    .mapToInt(Integer::intValue)
    .sum();

Supplier<Integer> fixed =
    () -> snapshotSum;
```

Note that this changes **when computation happens** and **whether data updates are observed**. If lazy + memoization is needed, build a caching abstraction with explicit policies for `null`, exceptions, concurrency, and invalidation.

## 41. Errors in the Factory vs. Errors in the Returned Function

Two layers can fail at two different times:

```java
Function<Order, Quote> pricer =
    pricingFor(config); // Can fail on configuration.

Quote quote =
    pricer.apply(order); // Can fail on data/calculation.
```

In good design:

- The factory validates **fixed parameters**—e.g., negative rates, `null`, missing fields.
- The returned function validates/handles **varying inputs**—e.g., `null` `Order`, overflow.
- Infrastructure failures are handled at I/O boundaries, never disguised as data errors inside the core.

### 41.1. `Function.apply` and Checked Exceptions

`java.util.function.Function.apply` declares no checked exceptions. If an operation reading files or querying the network throws `IOException`, it cannot be passed directly to `Function` without an adapter or try-catch policy.

Do not silently swallow exceptions and return `null` just to "fit `Function`." If effects require structured handling, consider a specialized interface declaring the exception, or explicit `Result`/`Future` abstractions.

## 42. Function Factories and `Result`/`Validation` Types

A factory does not always have to return a function directly. If **configuration can be invalid** and errors should be modeled as data:

```text
makePolicy : RawConfig
    → Result<Function<Order, Quote>, ConfigError>
```

On success, the application receives a **valid behavior**. On invalid configuration, the application receives an error without ever applying the function to an `Order`.

A model:

```text
RawConfig
    │ validate
    ▼
Ok(Policy)
    │ specialize
    ▼
Ok(Function<Order,Quote>)
    │ apply(order) when needed
    ▼
Quote
```

When validating multiple independent configuration fields, Applicative-style `Validation` can **accumulate multiple config errors** before building the function. When later checks depend on earlier values, chain with `flatMap`/`andThen`.

### 42.1. Do Not Overcomplicate Simple Cases with Heavy Generics

A simple API throwing `IllegalArgumentException` on invalid configuration is acceptable when that is the internal layer's contract. `Result` types shine when configuration errors are **part of normal control flow** and callers must handle them without exceptions.

## 43. Testing Laws for Factories and Returned Functions

You can test properties rather than only a single happy-path case.

### 43.1. Same Config and Input Yield the Same Value

With immutable config, immutable `Order`, and no side effects:

```text
pricingFor(c).apply(o)
    =
pricingFor(c).apply(o)
```

This is a relation over **`Quote` equality**, not requiring two function instances to be the same object.

### 43.2. Specialization Equals the General Call

```text
pricingFor(c).apply(o)
    =
calculate(o,c)
```

This test catches factories capturing the wrong config or swapping argument order.

### 43.3. Identity for Post-Processing

```java
Function<Quote, Quote> identity =
    Function.identity();

Quote direct = pricer.apply(order);

Quote viaIdentity =
    pricer.andThen(identity).apply(order);

assertEquals(direct, viaIdentity);
```

### 43.4. Independence Between Two Configs

```text
pricingFor(c1).apply(o)
    does not change when creating or using pricingFor(c2)
```

A factory that accidentally writes the latest config into a **static mutable field** fails this property.

### 43.5. Input Is Not Mutated

Snapshot input values before and after `apply` and verify no mutation occurred. With immutable value objects like the sample program, validate policies in constructors and avoid exposing mutable references.

## 44. An Anti-Pattern: Factories Using Global Mutable Variables

```java
static PricingConfig activeConfig;

static Function<Order, Quote> brokenFactory(
    PricingConfig config
) {
    activeConfig = config;

    return order -> calculate(
        order,
        activeConfig
    );
}
```

If called as:

```java
Function<Order, Quote> first =
    brokenFactory(configA);

Function<Order, Quote> second =
    brokenFactory(configB);
```

`first` can end up using `configB` because it reads `activeConfig` on each invocation instead of capturing `configA`. The two functions accidentally **depend on shared mutable state**.

### 44.1. Fix by Capturing Directly

```java
static Function<Order, Quote> correctFactory(
    PricingConfig config
) {
    PricingConfig fixed =
        Objects.requireNonNull(config);

    return order -> calculate(order, fixed);
}
```

Of course, if `PricingConfig` is a mutable object, you must still snapshot its critical fields immutably; capturing a reference alone is not enough.

## 45. Another Anti-Pattern: Specializing Too Early

Suppose policy changes per runtime config version:

```java
Function<Order, Quote> pricer =
    pricingFor(currentConfig);
```

If `pricer` is held inside a singleton for days, it will keep using **creation-time config** (under the immutable config model). That may be right for a **fixed campaign**, yet wrong if requirements say "price with the latest configuration."

Three possible policies:

1. **Snapshot:** create a new function whenever a new config version arrives.
2. **Live:** the function reads a provider on each `apply`, while managing concurrency and consistency.
3. **Scoped:** create the function once per request/batch and discard it afterward, ensuring consistent results within the scope.

No single policy always wins. Name clearly—such as `pricingForSnapshot` or `currentPricingService`—so readers do not misunderstand when policy takes effect.

## 46. When Do Function Factories Make Code Harder to Read?

A deeply nested example:

```java
Function<A, Function<B, Function<C, R>>> f;
```

If end callers have to write:

```java
f.apply(a).apply(b).apply(c);
```

in many places with no reusable partial-specialization step, Java code can become harder to understand than a plain method:

```java
R calculate(A a, B b, C c);
```

Abstract only when there is **real benefit**:

- A group of parameters is fixed and reused.
- Behavior must be passed to HOF APIs (`map`, `filter`, `sort`).
- Multiple policies should be tested against one algorithm.
- An entire strategy should be swappable via injection.
- Config validation should be separated from per-input calculation.

Do not turn every method into nested `Function`s just to mimic Haskell syntax in Java.

## 47. Naming Function Factories by Domain Meaning

Compare:

```java
Function<Order, Quote> f =
    make(config);
```

with:

```java
Function<Order, Quote> seasonalPricing =
    pricingFor(seasonalConfig);
```

The second version states:

- **Behavior:** Pricing.
- **Specialized by:** Config.
- **Result:** A `Function` applied to `Order`.
- **Temporal semantics:** Config is pinned at creation if immutable.

Suggested names:

| Scenario | Clear name |
| --- | --- |
| Filter by threshold | `minimumValueAtLeast(x)` |
| Build locale-based mapper | `normalizerFor(locale)` |
| Build rule-based comparator | `orderBy(rule)` |
| Build quote calculator | `pricingFor(config)` |
| Build unit-based formatter | `formatAs(unit)` |
| Bind a dependency | `handlerUsing(dependency)` |

A function-returning factory is well named when readers immediately see **what is fixed** and **what continues to vary**.

## 48. Performance: Are Lambda Factories Free?

There is no guarantee every lambda allocates a new object or avoids allocation. The JVM can:

- Reuse instances for some **non-capturing** lambdas.
- Allocate an instance for capturing lambdas, depending on runtime representation.
- Inline or optimize functional interface calls.
- Eliminate some allocations via escape analysis when applicable.
- Optimize direct loops better than an abstraction layer in other workloads.

Never deduce performance solely from "shorter code."

### 48.1. Costs to Consider

- **Creation:** how often factories/functions are created per request.
- **Capture:** data kept alive by closures.
- **Call:** inlining potential, boxing/unboxing.
- **Allocation:** intermediate and output values.
- **Consistency:** how long stale config might be held.
- **Concurrency:** whether callbacks touch shared mutable state.

### 48.2. A Practical Choice

When processing 1 million orders under one policy, creating the function once and reusing it expresses intent cleanly and avoids rebuilding policy per element. Still, do not treat that as proof that CPU time drops; compare using a profiler/JMH on representative data while ensuring results are actually consumed.

## 49. A Factory Returning a Function Does Not Mean Automatic Parallelism

```java
Function<Order, Quote> pricer =
    pricingFor(config);
```

merely creates a function. Running:

```java
orders.parallelStream().map(pricer).toList();
```

requires further conditions:

- **Stateless/non-interfering** callbacks.
- Stable source not mutated during traversal.
- Transformation does not rely on side-effect ordering.
- Plan for per-element errors/overflow.
- Data combines/orders per Stream contract.
- Workload large enough to justify parallel overhead.

If `pricer` mutates global state, capturing it once does not make it thread-safe.

## 50. Design Thinking: Functional Core and Imperative Shell

Model used by many systems:

```text
Imperative shell:
  receive request, identify user, load policy,
  check permissions, fetch consistent data
                  │
                  ▼
          Immutable Config
                  │
                  ▼
         pricingFor(config)
                  │
                  ▼
      Function<Order, Quote>
                  │
      pure transformations over orders
                  │
                  ▼
                 Quote
                  │
                  ▼
Imperative shell:
  persist, check inventory, transact, emit events
```

Function factories shine at the **boundary between policy selection and data processing**. They help split the work:

- The shell selects policy and supplies valid data.
- The core computes using pure functions.
- The shell executes external effects.

This is a way to apply FP in Java/OOP without rewriting the entire application.

## 51. Step-by-Step Practice Tasks

### Stage A — Return a Specialized Predicate

Write `startsWithPrefix(prefix)` returning `Predicate<String>`. Create two functions for `"Java"` and `"FP"`. Test matching, non-matching, empty string, and `null` according to your chosen policy.

**Success criteria:** each predicate retains the prefix it was built with, without depending on a global static variable.

### Stage B — From `BiFunction` to `Function`

Write `bindFirst` and `bindSecond`. Use subtraction to prove the two differ. Then use `curry` to create `add.apply(10).apply(5)`.

**Success criteria:** test at least one non-commutative operation, not only addition.

### Stage C — Filtering and Comparing

Write `atLeast(amount)` returning `Predicate<Order>` and `productOrder(expensiveFirst)` returning `Comparator<Product>`. Test both sort directions and SKU tie-breaking.

**Success criteria:** changing config creates new behavior without editing data classes.

### Stage D — Pricing Policy

Build immutable `PricingConfig`, `Order`, `Line`, and `Quote`. Write `calculate` and `pricingFor`, testing the `24_300` cents example.

**Success criteria:** no mutable global config, no I/O in core.

### Stage E — Composing and Testing

Combine `pricingFor(config).andThen(formatter)`. Test identity, independence between two policies, and config errors.

**Success criteria:** presentation-only changes do not modify the inner price calculation.

## 52. Extended Exercises

### Exercise 1 — Length-Checking Predicate

Write `lengthBetween(min,max)` returning `Predicate<String>`. Validate `min >= 0` and `max >= min` at creation time. Test boundaries and `null` per policy.

### Exercise 2 — Offset-Adding Function

Write `plus(offset)` returning `IntUnaryOperator` using `Math.addExact`. Test normal values and overflow.

### Exercise 3 — Formatting Strategy Selection

Write `labelWith(unit)`, then create `kilograms` and `pieces`. Compose with an input-checking function rejecting negative numbers.

### Exercise 4 — Currying

Curry a `BiFunction<String,String,String>` concatenating two strings in order, creating prefixing behaviors. Explain why partial application on the first vs. second argument produces different results.

### Exercise 5 — `bindSecond`

Write generic `bindSecond`. Use integer division with a fixed denominator and check division by zero at creation time if the policy wants fail-fast behavior.

### Exercise 6 — Membership Snapshot Policy

Create a mutable `allowed` List and build two checkers: live (`list::contains`) and snapshot (`Set.copyOf(list)::contains`). Mutate the source and compare behavior. State when each contract is right.

### Exercise 7 — Field-Based Comparator Factory

Design a factory sorting `Product` by price or name with SKU tie-breaking. Test equal keys, ascending, and descending without accidentally flipping tie-break semantics.

### Exercise 8 — Function Composition

Create `strip`, `normalizeRoot`, `length`. Compare `strip.andThen(normalizeRoot).andThen(length)` with an equivalent lambda expression. State preconditions on `null`.

### Exercise 9 — Configuration Phase

Select a policy at the request boundary, build the function once, and process a list of `Order`s. Note what happens if config changes between requests.

### Exercise 10 — Config Failures

Change `pricingFor` into an API returning `Result<Function<Order,Quote>,ConfigError>`. When config is invalid, return no applicable function; when valid, test `Quote`.

### Exercise 11 — Side Effects in Functions

Write a factory returning `Consumer<Event>` that writes to a fake repository. Show this is a higher-order function yet not pure. Verify write counts at the boundary.

### Exercise 12 — Stateful Closures

Write `newCounter()` returning `IntSupplier`. Create two independent counters and verify distinct state. Distinguish statefulness from thread safety.

### Exercise 13 — Concurrent Capture

Build a checker capturing a mutable `ArrayList` and examine the risk of running `parallelStream` while the List is mutated. Replace with an immutable snapshot and explain what guarantees change.

### Exercise 14 — Memory Retention

A function retains a reference to a service holding a huge cache via `this::method`. Sketch the GC root path and propose capturing a smaller value object, stating preconditions to preserve behavior.

### Exercise 15 — Laziness vs. Memoization

Write a factory returning `Supplier<Long>` summing a list. Test that two `get` calls can recompute. Build an eager snapshot version and compare data-reading timing.

### Exercise 16 — Arithmetic Contract

Pass large inputs causing overflow into `HigherOrderPricingDemo`. Explain the throw-rather-than-wraparound policy and how to migrate to `BigInteger`/`BigDecimal` if needed.

### Exercise 17 — Loyalty Verification

Using the loyalty config of 15% discount and 8% tax, calculate the expected **22_950** cents by hand. Add an independent test for this value and explain why expected values must not be computed by the function under test.

### Exercise 18 — Abstracting with Strategy

Replace `Function<Order,Quote>` with `OrderPricer` having method `quote`. Compare benefits and costs for a large public API vs. local lambda usage.

### Exercise 19 — Law Testing

Write tests checking `pricingFor(config).apply(order) == calculate(order,config)` across multiple configs and orders, verifying `andThen` identity and no mutation.

### Exercise 20 — Refactoring a Tangled Function Factory

Find a factory with many `if` branches. Separate policy validation, immutable config, and pure transformation. Write tests ensuring outputs/exceptions remain unchanged, then benchmark if warranted.

## 53. Self-Assessment Questions

1. What types can a higher-order function accept or return?
2. Why is `startsWithPrefix` a HOF?
3. What is the mathematical type of `Config → (Input → Output)`?
4. When calling a factory, has the behavior necessarily executed on `Input` yet?
5. What data does a closure retain from outer scopes?
6. How does capturing a primitive differ from capturing an object reference?
7. What does "effectively final" mean in Java lambdas?
8. Does an effectively final variable make the captured object immutable?
9. Why can capturing a mutable `List` cause behavior to change?
10. When should `List.copyOf` or `Set.copyOf` be used before returning a function?
11. When should you not swap a `List` for a `Set` when snapshotting?
12. How does partial application differ from currying?
13. How do `bindFirst` and `bindSecond` differ?
14. Why does subtraction help verify the right bind order?
15. How does `Function<T,R>` differ from `Supplier<R>`?
16. How does `Predicate<T>` differ from `Function<T,Boolean>` in intent and combinators?
17. What type is `UnaryOperator<T>` a special case of?
18. What is `Comparator<T>` used to specialize?
19. Why do `comparator.reversed()` before vs. after `thenComparing` produce different policies?
20. In `f.andThen(g)`, which function runs first?
21. In `f.compose(g)`, which function runs first?
22. What does associativity of function composition allow changing?
23. Is function composition commutative in general?
24. Why do side-effecting callbacks affect composition laws?
25. Is a function passed to `Stream.map` automatically memoized?
26. When does `Optional.map` evaluate its callback?
27. When is `Stream.map` typically evaluated?
28. What type does `liftOptional` return?
29. What semantic risks arise when specializing by `Locale`?
30. Why should config be an immutable value?
31. Which errors does the factory check vs. `apply` in the pricing example?
32. What are "basis points" and how does the example compute percentages?
33. Why use `Math.multiplyExact`?
34. What is the rounding policy of integer division in the example?
35. Why does `pricingFor(config)` not compute a `Quote` up front?
36. Given the same config and `Order`, when can you expect the same `Quote`?
37. Why not assert that two lambdas have the same reference?
38. What goes wrong with a factory reading static mutable config?
39. Does capturing an `AtomicLong` guarantee a pure function?
40. Can a HOF return a stateful function? Is it still pure?
41. What conditions are needed to use a returned function in a parallel `Stream`?
42. How can closures cause memory retention?
43. How does laziness differ from memoization?
44. If config changes at runtime, how do snapshot/live/scoped behaviors differ?
45. When is a Strategy interface clearer than `Function<T,R>`?
46. Why can function factories become hard to read with deeply nested `Function`s?
47. When should primitive functional interfaces be used to avoid boxing?
48. Why must expected test values be computed independently of the implementation?
49. Why does a function accepting/returning functions not automatically eliminate side effects?
50. What contracts on values, errors, ordering, and side effects must a "pure refactor" preserve?

## 54. Pre-Production Function Factory Design Checklist

| Question | Check |
| --- | --- |
| What is the returned function for? | Are name, input, and output clear? |
| Which parameters are fixed? | Config or per-request data? |
| Are fixed parameters immutable? | Defensive copy / immutable value object |
| When are config errors caught? | Factory or `Result` at boundary |
| Does the returned function call I/O? | Separate core/shell if possible |
| Does it retain mutable state? | Distinguish thread safety from purity |
| Is the callback shared across threads? | Statelessness, non-interference |
| Does the closure retain a large graph? | Retention, cache/registry lifetime |
| How are config updates handled? | Snapshot/live/scoped, invalidation |
| Is memoization needed? | Key, error, null, concurrency policies |
| Are `Stream`/`Optional` used? | Evaluation timing differences |
| Did arithmetic policy change? | Overflow, rounding, units |
| Are multiple policies tested? | Independent expected values, errors, boundaries |
| Is there unnecessary abstraction? | Compare with plain method / Strategy |
| Has performance been measured? | Optimize only if workloads show gain |

## 55. Conclusion: Fix the Policy, Let the Data Vary

A function returning a function turns general behavior into **preconfigured behavior**, while still accepting inputs on subsequent applications.

```text
Generic algorithm
     │
     ├── fixed policy/config
     │
     ▼
Function factory
     │
     ▼
Specialized function
     │
     ├── input 1 → result 1
     ├── input 2 → result 2
     └── input N → result N
```

Remember four takeaways:

1. **Higher-order functions** can return functions; this reuses behavior without duplicating code for every policy.
2. **Closures** retain captured parameters, yet do not automatically deep-copy or make mutable state immutable.
3. **Partial application** binds some arguments up front; **currying** converts a multi-argument function into a chain of single-argument functions; the two are related but not identical.
4. **Function factories do not automatically guarantee purity, concurrency safety, caching, or performance.** Those properties come from data modeling, contracts, effect handling, and testing.

In Java 17, use `Function`, `Predicate`, `Comparator`, or domain interfaces whenever they help readers quickly answer: **what is fixed, what still varies, and when does the work actually run?** When the answers are clear, function factories become a highly effective design tool bridging functional programming with existing OOP application structures.
