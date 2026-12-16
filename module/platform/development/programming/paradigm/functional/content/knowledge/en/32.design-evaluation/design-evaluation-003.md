# Evaluating Totality, Purity, and Composability

A function might return the right answer on sample data yet have **undefined behavior** on empty input. Another always returns a value yet silently mutates the source object or writes to a database. A third has no side effects and handles errors thoroughly, yet its API forces every caller to classify multiple exceptions, cast types, and wire steps manually.

These three situations show that **“a good function” is not a single label**. When evaluating a design in **Functional Programming**, we need to separate at least three axes:

1. **Totality:** Does the function produce a well-defined outcome for every value in its promised input domain?
2. **Purity:** Given the same input values, does the function produce the same output and cause no observable side effects under its contract?
3. **Composability:** Can functions be chained into a pipeline with clear types, explicit error handling, minimal hidden state, and easy testability?

~~~text
                   DESIGN EVALUATION
                          |
             +------------+------------+
             |            |            |
             v            v            v
         TOTALITY        PURITY     COMPOSABILITY
        every input?   every effect?  chaining?
        every branch?  dependencies?  types/errors?
             |            |            |
             +------------+------------+
                          |
                          v
                 TESTABLE CONTRACT
                          |
                          v
              EASY-TO-REASON-ABOUT DESIGN
~~~

This lesson belongs to the **Design Evaluation** chapter of the **FUNCTIONAL_PROGRAMMING** module. It applies thinking around **pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation**, as well as **side-effect isolation**, **Functor/Monad** concepts, and practical trade-offs in software design.

After this lesson, you will be able to:

- Distinguish totality from **termination**, bounded-resource execution, and never throwing exceptions.
- Identify **valid input domains** and turn implicit preconditions into types or validation steps.
- Analyze whether a function depends on **clock, random, global state, database, or mutable aliases**; separate the functional core from the imperative shell.
- Evaluate API composability via **input–output types**, `Optional`, `Result`, `map`, `flatMap`, error-accumulating validation, and key algebraic laws.
- Use an **evaluation matrix and rubric** to compare designs using evidence rather than arbitrary scoring.
- Read, refine, and test a **Java 17 case study** of a request-intake, validation, pricing, and receipt-generation pipeline.
- Design tests covering standard examples, boundary inputs, property/metamorphic testing, and effect checks at I/O boundaries.

This lesson uses Java 17 and JUnit Jupiter 5 for illustrative tests. The criteria and scoring scales are **design-review tools**, not mandatory industry standards. Each project should calibrate them to its domain, risks, and real resource constraints.

## 1. Why Evaluate the Three Axes Separately?

Consider a method:

~~~java
static int doubleValue(int x) {
    return x * 2;
}
~~~

Under Java `int` semantics, this multiplication wraps around on overflow. If the contract **accepts 32-bit integers with wraparound**, the result is defined for every `int`. If the contract is **“return exact unbounded mathematical integers”**, the method violates the specification on large inputs.

Another method:

~~~java
static int doubleWithLog(int x) {
    System.out.println("double called");
    return x * 2;
}
~~~

It still produces a result for every `int` under the same arithmetic semantics, yet it is impure in an observation model that includes stdout. A third method:

~~~java
static int doubleIfPresent(Integer x) {
    return x * 2;
}
~~~

throws `NullPointerException` if `x == null`. It may be considered total **over non-null `Integer`**, but not total **over every value permitted by the Java signature** if the contract promises to return an `int` even on null.

### 1.1. A Design Can Be Strong on One Axis and Weak on Another

| Design | Totality | Purity | Composability |
| --- | --- | --- | --- |
| `x -> x * 2` under Java `int` semantics | Yes over `int` | Yes | High with `int -> int` functions |
| Function returning constant while logging | Yes for return value | No in log-observing model | Lower if log ordering matters |
| Pure function dividing by 0 on edge input | Not total unless error modeled | May have no external state | Low if callers must guess errors |
| Function taking `Result<A>` and returning `Result<B>` with typed error | Can be total on stated domain | Yes if callbacks are pure | High with `map`/`flatMap` |
| Function reading DB and returning `Optional<T>` | Cannot claim total/pure | No due to I/O | Composable at the effectful layer |

In practice, a design may **deliberately use I/O, exceptions, and mutation**. Evaluation is not about banning them, but identifying **where they are permitted**, under what contract, and what costs they impose on testing, refactoring, or concurrency.

### 1.2. A Clear Observation Model Is Required

Statements like “pure” or “equivalent” must state their scope. For example, two implementations might return equal `List<String>` contents, yet one returns a **shared mutable list**; callers can mutate it and affect other requests. They are not equivalent in an observation model where object mutation through references is visible.

Similarly, a computation yielding the same mathematical value but taking several minutes or throwing `OutOfMemoryError` under heap limits has a different operational contract. **Do not conflate mathematical value correctness with operational and resource guarantees.**

## 2. Totality: Defined Across the Entire Promised Domain

In mathematical modeling:

\[
f : A \to B
\]

is **total** if for every \(a \in A\), **a result** \(b \in B\) is defined per specification. A **partial function** has at least one element in its representation domain with no defined result per specification.

For example, the reciprocal:

\[
g(x)=1/x.
\]

If the domain is all real numbers, `x=0` has no real reciprocal, so the operation is **partial**. If the domain is non-zero real numbers, it can be described as total over the **narrowed domain**.

### 2.1. Do Not Judge Totality Before Locking Down the Domain

~~~java
static String first(List<String> names) {
    return names.get(0);
}
~~~

There are three ways to characterize this:

- `List<String> -> String` allowing empty lists: **not total** for returning `String`, because `get(0)` throws on an empty list.
- `NonEmptyList<String> -> String` with a validly constructed `NonEmptyList`: total over the stricter domain.
- `List<String> -> Optional<String>` with proper logic: total even for empty lists, provided null contracts are specified.

~~~java
static java.util.Optional<String> firstOrEmpty(
        List<String> names) {
    if (names.isEmpty()) {
        return java.util.Optional.empty();
    }
    return java.util.Optional.of(names.get(0));
}
~~~

In this example, `names` is assumed **non-null**, and its elements are assumed non-null. To claim totality even with null references or null elements, you must specify how those cases are handled.

### 2.2. Preconditions Can Be Moved into Types

~~~text
Weak API:
  first(List<T>) -> T
  Precondition: list must be non-null and non-empty.

Better API:
  first(NonEmptyList<T>) -> T
  The NonEmptyList type guarantees at least one element.

Flexible API:
  first(List<T>) -> Optional<T>
  Empty list is represented as Optional.empty().
~~~

There is no single right choice. Inside an already-validated internal pipeline, `NonEmptyList` can make code cleaner. At public APIs receiving untrusted data, `Optional` or `Result` models absence/errors more appropriately.

### 2.3. Totalizing with Sum Types

Instead of division that can fail:

~~~java
static int unsafeDivide(int a, int b) {
    return a / b;
}
~~~

we can model the outcome:

~~~java
sealed interface Division permits Quotient, DivideByZero {}

record Quotient(int value) implements Division {}
record DivideByZero() implements Division {}

static Division divide(int a, int b) {
    if (b == 0) {
        return new DivideByZero();
    }
    return new Quotient(a / b);
}
~~~

Under **Java integer semantics**, `Integer.MIN_VALUE / -1` yields `Integer.MIN_VALUE` due to `int` overflow; if the domain requires exact mathematics, you must detect it or use `BigInteger`. This example uses `Division` to model **division-by-zero as a value**, without claiming every arithmetic requirement is solved.

### 2.4. Different Levels of Totality

| Concept | Question | Why not identical? |
| --- | --- | --- |
| **Domain-total** | Does every valid value in `A` have a result of type `B`? | Can restrict `A` via validated types |
| **Total API on raw input** | Is every receivable payload represented as success/failure? | Must handle null, blank, malformed formats, out-of-range numbers |
| **Termination** | Does computation always halt? | Wrong recursion may fail to converge |
| **Resource boundedness** | Does it finish within CPU/heap/stack limits? | A valid algorithm can still exhaust resources |
| **Exception-free success path** | Do valid inputs avoid domain exceptions? | Runtime/resource errors can still occur |

**Pragmatic evaluation:** only label something “total” after stating exact **valid inputs**, **value errors vs. exceptions**, and **assumptions on resources and termination**.

## 3. When a Function Has “An `if` for Every Branch” Yet Isn't Total

Bugs usually hide in **forgotten cases**, not in the count of `if` statements.

### 3.1. Null and Empty Arrays

~~~java
static int average(int[] numbers) {
    int sum = 0;
    for (int x : numbers) {
        sum += x;
    }
    return sum / numbers.length;
}
~~~

When `numbers.length == 0`, division fails. When `numbers == null`, iteration fails. With large elements, the `int` sum can overflow and yield a wrong average.

A revised contract could return:

~~~text
average(int[]) -> Result<Mean, AverageError>
  NullArray
  EmptyArray
  Success(mean under arithmetic policy)
~~~

If `Mean` uses floating-point numbers, precision and rounding must be specified; if an exact fractional mean is desired, store a **`BigInteger` numerator and positive denominator**.

### 3.2. Number Parsing and Overflow

~~~java
Integer.parseInt("999999999999999999");
~~~

Every character is a digit, yet the value exceeds `int`. `parseInt` throws `NumberFormatException`; checking `matches("[0-9]+")` alone **is not enough** to prove parsing always succeeds.

A solid validator checks **syntax**, **value bounds**, **input length limits**, and **error representation**. Never use `catch (Exception)` to swallow all errors and pretend the field was empty.

### 3.3. Non-Terminating Recursion

~~~java
static long factorial(long n) {
    return n * factorial(n - 1); // Missing base case.
}
~~~

Even with no `null`, this function has no stopping condition. On the JVM it can terminate with `StackOverflowError`, not a valid arithmetic result.

Even with a base case, you must consider overflow and stack depth. Model-level totality **differs** from being able to run on arbitrary input sizes under a finite call stack.

### 3.4. I/O and Timeouts Are Not Pure Computations

~~~java
static String load(String id) {
    return remoteApi.get(id); // Illustrative API, can time out.
}
~~~

You cannot claim `load : String -> String` is total just because its return type is `String`: the network can time out, return errors, or hang. Model **effects and timeout/retry policies** in the shell, then feed received data into the core. Not every infrastructure failure should become `Optional.empty()`.

## 4. Totality and APIs: Errors as Values, Preconditions, or Exceptions?

Not every API needs a `Result` type for every operation. Choose the representation based on what the error means:

| Situation | Contract to consider |
| --- | --- |
| Looking up an item that may not exist | `Optional<T>` if presence/absence is all that matters |
| Checking multiple form fields | `Validation` accumulating errors with field paths |
| A step that can fail for business reasons | `Result<T,DomainError>` or sealed outcome |
| Constructor receiving broken invariants from programmer bug | Fail fast may be appropriate |
| Network/database failure | Effect boundary with dedicated infra exception/retry/result |
| Cancellation/timeout | Distinct cancellation/timeout state per contract |

### 4.1. Fail-Fast and Accumulating Validation Serve Two Different Goals

On a form with three invalid fields, users usually want **all three errors at once**. Conversely, a business pipeline where step 2 depends on **valid output from step 1** needs to **stop at the first failure of a dependent step**.

~~~text
Raw fields
 |      |       |
 V1     V2      V3
 |      |       |
 +------+-------+--> Validation issues [e1,e2,e3]

Valid Domain Data
       |
       v
 checkBusinessRule : Result<ValidData>
       |
       v
 quote : ValidData -> Quote
~~~

In FP modeling, **Applicative** ideas combine independent validation errors while **Monad/`flatMap`** chains dependent steps. You do not need a full category-theory library to apply that boundary.

### 4.2. Error Design Rules

- Never return a **fake success value** (like total `0`) when parsing actually failed.
- Never turn every infrastructure failure into “not found”.
- Never use exceptions **for both expected errors and normal control flow** without explicit documentation.
- Never ignore a branch of a `sealed` type when the domain requires handling it.
- Ensure error results carry **stable codes, field paths, and semantics**, rather than arbitrary log strings.

## 5. Purity: Outputs and Side Effects Under an Observation Model

A function that is pure in the model typically satisfies:

1. **Value determinism:** identical input values produce identical output values.
2. **No observable side effects** within the defined boundary.

~~~java
static long lineAmount(long unitPrice, long quantity) {
    return Math.multiplyExact(unitPrice, quantity);
}
~~~

Over `unitPrice>=0`, `quantity>=0`, this reads no external state and mutates no inputs. If the product exceeds `long`, `Math.multiplyExact` throws deterministically on that input; you must then decide whether the contract allows this exception or requires `BigInteger` to widen the domain.

### 5.1. Same Return Value Is Not Enough

~~~java
static int answer() {
    System.out.println("Computed");
    return 42;
}
~~~

Replacing `answer()` with the constant `42` eliminates the printed line; a program observing stdout detects the difference. The function is **impure in an observation model that includes stdout**.

### 5.2. A Function That Writes Nothing Externally Can Still Be Impure

~~~java
static java.time.Instant nextExpiry() {
    return java.time.Instant.now().plusSeconds(3600);
}
~~~

Two calls at different moments can return different values. The clock is a **hidden input**. Separate it:

~~~java
static java.time.Instant expiryAt(
        java.time.Instant issuedAt, long seconds) {
    return issuedAt.plusSeconds(seconds);
}
~~~

Reading `Instant.now()` belongs to the boundary; the core receives an immutable `Instant`. The same applies to randomness, environment variables, feature flags, and live price tables.

### 5.3. Referential Transparency Makes Composition Easier to Reason About

When an expression `f(x)` can be replaced by its value without changing observable behavior, we can reason locally. This supports refactoring, testing, memoization, parallelism, and algebraic laws.

However, **do not automatically** reorder non-commutative operations or floating-point operations that are not strictly associative. **Purity does not mean every algebraic rewrite is valid.**

## 6. Purity: Local Mutation Differs from Observable Side Effects

A design need not ban every `ArrayList`, `for` loop, or assignment. What matters is **who owns the state**, **which references escape**, and **what callers can observe**.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

static List<String> normalizedNames(List<String> names) {
    ArrayList<String> local = new ArrayList<>();
    for (String name : names) {
        local.add(name.strip().toUpperCase(Locale.ROOT));
    }
    return List.copyOf(local);
}
~~~

If `names` is a stable list of non-null `String`s, the function **does not mutate its input**; `local` has an internal lifetime and never escapes. This can conform to a **value-pure transformation**, even though the JVM allocates memory and mutates the local list.

### 6.1. Counterexample: Mutating the Input

~~~java
static List<String> sortedWrong(List<String> source) {
    source.sort(String::compareTo);
    return source;
}
~~~

A caller retaining `source` observes its order changed. The function violates the contract **“return a sorted copy without modifying the source”**.

### 6.2. Counterexample: Shallow Copy of Mutable Elements

~~~java
final class MutablePoint {
    int x;
    MutablePoint(int x) { this.x = x; }
}

MutablePoint point = new MutablePoint(2);
List<MutablePoint> source = List.of(point);
List<MutablePoint> output = source.stream().toList();

point.x = 100;
System.out.println(output.get(0).x); // 100
~~~

`toList()` forbids mutating **list structure**, but does not copy `MutablePoint`. If output is defined as an immutable snapshot, it **fails the contract**, and value-level purity of the pipeline breaks if inputs change between calls.

The fix is mapping to a value object:

~~~java
record PointValue(int x) {}

List<PointValue> snapshot = source.stream()
    .map(p -> new PointValue(p.x))
    .toList();
~~~

When the source is stable during copying, the snapshot captures `int` values at creation time. If another thread mutates `point.x` **concurrently** while reading, a consistent read protocol beyond `toList()` is needed.

### 6.3. Looking Only at `final` or `record` Is Insufficient

~~~java
record Box(List<MutablePoint> points) {}
~~~

The `points` component is a final reference, yet both the `List` and each `MutablePoint` can be mutable. A rubric must inspect **access paths to internal state**, not just outer class declarations.

## 7. Purity: Which Hidden Dependencies Must Be Checked?

When reviewing a method, build an **actual-input inventory**:

| Dependency source | Sign in code | Design remedy |
| --- | --- | --- |
| Time | `now()`, `System.currentTimeMillis()` | Read in shell, pass fixed `Instant` |
| Randomness | `Random.nextInt`, UUID | Pass explicit value or seed state |
| Live config | static mutable config, `System.getenv` | Versioned `ConfigSnapshot` |
| Database | repository, ORM entity | Capture data in transaction/snapshot |
| Network | HTTP client | I/O adapter, retry/cancellation in shell |
| Thread-local | Hidden locale/user context | Pass context affecting output as parameters |
| Shared cache | Global map, mutable singleton | Define cache as optimization with immutable key/value |
| Mutable input | `List`, `Map`, arrays, setters | Check ownership / defensive copy |
| Observable I/O | logging, metrics, audit, email | Move effects to shell or command model |

### 7.1. Passing a Service Object as a Parameter Does Not Guarantee Purity

~~~java
static boolean expired(
        java.time.Clock clock,
        java.time.Instant deadline) {
    return clock.instant().isAfter(deadline);
}
~~~

Dependency injection lets you supply a fake clock in tests, yet `clock.instant()` on a live clock can return different values between two calls with the same `clock` object. To be pure over values, capture **one `Instant now`** in the shell and pass it to `expired(now, deadline)`.

### 7.2. Caching Can Change Semantics

A function sending email, incrementing a counter, or reading live data **does not preserve behavior** if memoized blindly. Memoization can skip required effects, serve stale data, or change object identity.

If the output genuinely depends on `(dataSnapshot, policyVersion, locale)`, all three dependencies must be represented in the key or invalidation protocol. `ConcurrentHashMap` **does not fix** a domain-incomplete cache key.

### 7.3. I/O Is Necessary, Yet Should Be Isolated

Real software still reads HTTP, writes databases, and emits events. FP design does not demand **deleting I/O**, but **separating computational decisions from where I/O runs**:

~~~text
Shell: read request + config + clock
             |
             v
Core: validate -> transform -> decide
             |
             v
Shell: commit -> audit -> publish
~~~

A thorough evaluation inspects **the flow of both data and effects**, not just the return-type signature.

## 8. Composability: Matching Types, Meaning, and Error Contracts

Two functions compose cleanly at the type level if:

\[
f:A\to B,\qquad g:B\to C
\]

then:

\[
g\circ f:A\to C.
\]

In Java:

~~~java
import java.util.function.Function;

Function<String, String> strip = String::strip;
Function<String, Integer> length = String::length;

Function<String, Integer> countChars =
    strip.andThen(length);

System.out.println(countChars.apply("  Java  ")); // 4
~~~

The first returns `String`; the second accepts `String`. Yet **type alignment alone does not guarantee** valid business meaning.

### 8.1. Semantic Composition

~~~java
Function<Long, Long> addTen = x -> x + 10;
Function<Long, Long> multiplyByTwo = x -> x * 2;
~~~

`addTen.andThen(multiplyByTwo)` and `multiplyByTwo.andThen(addTen)` both type-check yet yield different results. Similarly, “tax after discount” and “discount after tax” are different policies.

**Good composability** is not the ability to chain any two functions in arbitrary order; it is the ability to **chain meaningful transformations** with data and discrepancies explicitly controlled.

### 8.2. Data Models Should Avoid Confusing Boolean Flags

~~~java
// Hard-to-read API:
// calculate(order, true, false, 2);
~~~

Anonymous boolean/numeric flags leave callers guessing whether `true` means “tax included” or “apply discount”. Using named `PricingPolicy`/`TaxBasis`/`RoundingMode` types reveals intent during composition and reduces mistakes.

### 8.3. Immutable Data Clarifies Boundaries

If a `normalize` step mutates an object still referenced by a later step, pipeline outcomes can depend on prior calls or callback order. When each step returns its **own value object**, `normalize`'s effect is captured directly in its output type.

## 9. `map` and `flatMap`: Chaining a Total Function vs. a Failable Function

Suppose:

~~~text
parse : String -> Result<Integer>
checkPositive : Integer -> Result<PositiveInteger>
format : PositiveInteger -> String
~~~

If you only use `map` when the callback also returns `Result`, you get a nested structure:

~~~text
Result<Result<PositiveInteger>>
~~~

`flatMap` (or `bind`) chains a step returning `Result` while keeping **a single context layer**:

~~~text
Result<Integer>.flatMap(checkPositive)
    -> Result<PositiveInteger>
~~~

### 9.1. `Result<T>` Shape

~~~java
// Signature illustration; full code in the case study.
interface Result<T> {
    <U> Result<U> map(
        java.util.function.Function<? super T, ? extends U> f);

    <U> Result<U> flatMap(
        java.util.function.Function<
            ? super T, ? extends Result<U>> f);
}
~~~

On `Success(value)`, `map` transforms the value and `flatMap` chains a potentially failing step. On `Failure(issues)`, neither **runs the callback**; both propagate the failure.

### 9.2. Why Is a `Result` Pipeline Easy to Reason About?

~~~text
validate(raw)
   |
   +--> Failure(errors) -------\
   |                            |
   +--> Success(valid)          |
             |                  |
             v                  |
       checkBusinessRule        |
             |                  |
             +--> Failure ------|
             |                  |
             +--> Success       |
                     |          |
                     v          |
                   quote        |
                     |          |
                     v          v
               Result<Receipt>
~~~

Callers handle **one result type** instead of catching disparate exceptions at unclear locations.

### 9.3. `map` and `flatMap` Do Not Make Impure Callbacks Pure

~~~java
result.map(x -> {
    System.out.println("processing");
    return x;
});
~~~

The callback has a side effect. Although it compiles and sits inside a `Result`, the pipeline is not automatically pure. FP abstraction names never replace inspecting **hidden dependencies and side effects**.

## 10. Composition Laws: Design Verification Tools

A well-designed `map`/`flatMap` API should satisfy the corresponding algebraic laws over supported **pure** functions and value domains.

### 10.1. `map` Laws (Functor)

**Identity:**

\[
\operatorname{map}(id,m)=m.
\]

**Composition:**

\[
\operatorname{map}(g\circ f,m)
=\operatorname{map}(g,\operatorname{map}(f,m)).
\]

Conditions: `f` and `g` are well-defined and have no side effects altering observable semantics; the container does not violate defined equality/ordering rules.

### 10.2. `flatMap` Laws (Monad) in Testable Form

With `pure(x) = Success(x)`:

- **Left identity:** `pure(x).flatMap(f) == f(x)`.
- **Right identity:** `m.flatMap(pure) == m`.
- **Associativity:** `m.flatMap(f).flatMap(g) == m.flatMap(x -> f(x).flatMap(g))`.

Here `==` denotes **value/contract equivalence**, not necessarily Java reference identity. These laws do not promise logging order if `f` and `g` perform effects; sequential effect semantics require an explicit effect abstraction rather than pretending callbacks are pure.

### 10.3. Applicative Validation and Error Accumulation

To check multiple **independent** fields, you can use `Validation<Errors,T>` with `mapN`/`ap` that **combines errors**, such as concatenating error lists in field order.

~~~text
validateName(name)       -> Failure([name.required])
validateQuantity(qty)    -> Failure([quantity.invalid])
validatePrice(price)     -> Failure([price.invalid])

combine validation results:
  Failure([name.required, quantity.invalid, price.invalid])
~~~

In a simple implementation, you can accumulate errors into a **local `Issue` list** before constructing `Result`. That applies the **accumulating independent validation** pattern even if `Result.flatMap` itself stays fail-fast.

### 10.4. Do Not Assume Every `Result` Automatically Obeys Laws

If `map` runs callbacks on `Failure`, throws unexpected exceptions, injects timestamps into `Success`, or bases `equals` on mutable state, the laws break. Composable design requires **implementing and testing against the laws**, not just naming types `Functor` or `Monad`.

## 11. Boundaries of Composability: State, Effects, and Resources

A data-transformation pipeline can look type-safe yet be hazardous at runtime if it has:

- **Hidden I/O:** callbacks querying the database so fields differ across rows.
- **Shared state:** multiple threads writing to one `ArrayList` in `parallelStream`.
- **Lazy evaluation:** `peek`/`map` with side effects where short-circuiting changes call counts.
- **Cancellation/timeout:** downstream steps running while upstream jobs remain uncancelled.
- **Resource lifecycle:** returning a `Stream` tied to a closed connection.
- **Overflow or rounding:** refactoring grouping alters floating-point results.
- **Stack:** deep recursion inside `flatMap` causing `StackOverflowError` without trampolining or iteration.

### 11.1. “Well-Typed” Is Not Enough for Production

~~~text
API types match:
  readFile -> parse -> validate -> calculate

Yet:
  Is the file stream closed?
  Can reading time out or be cancelled?
  Does parsing bound input size?
  Can errors be traced by line/field?
  Was data captured in a consistent snapshot?
~~~

Design evaluation needs an **effect/resource contract** layer beyond `map`/`flatMap` laws.

### 11.2. A Thin Imperative Shell Can Improve Composability

If the core contains only pure functions on value objects, HTTP, CLI, batch, and test adapters can all reuse it. The shell can be imperative to coordinate transactions, retries, and timeouts. This is **separation of concerns**, not an “FP failure”.

## 12. Evaluation Rubric: From Subjective Praise to Evidence

A rubric is not an automated grading machine; it helps reviewers ask repeatable questions. Consider scoring each criterion from **0 to 3**:

| Score | Meaning | Minimum evidence |
| --- | --- | --- |
| **0** | No contract or severe defect found | Concrete counterexample input that fails |
| **1** | Good intent, many hidden assumptions or uncovered branches | Incomplete API/docs; weak tests |
| **2** | Fairly clear contract, implementation and tests cover most cases | Standard + edge examples + effect checks |
| **3** | Explicit contract, protected invariants, appropriate law and boundary tests | Code review + independent tests + stated limits |

We use 9 criteria, **up to 3 points each**, totaling **27**. The total score is only a **reference for discussion**: a security flaw or monetary bug cannot be “compensated” by high documentation points.

| Axis | Criterion | Question to answer |
| --- | --- | --- |
| Totality | T1. Input domain | Are null, empty, bounds, invalid encodings accounted for? |
| Totality | T2. Error model | Are success/failure branches distinct, with no swallowed errors? |
| Totality | T3. Termination/resources | Are bounds, cost, and behavior on large inputs addressed? |
| Purity | P1. Input dependencies | Are time, database, and global state explicit? |
| Purity | P2. Side effects | Does it mutate inputs or perform unintended I/O? |
| Purity | P3. Immutable ownership | Do outputs/keys retain mutable aliases? |
| Composition | C1. Types/semantics | Are intermediate data well-typed and ordering rules explicit? |
| Composition | C2. Error propagation | Does `map`/`flatMap`/validation avoid nesting or swallowing? |
| Composition | C3. Laws/testability | Are examples, laws, and boundaries tested independently? |

### 12.1. When to Mark “Not Applicable”?

A pure core function does not directly handle HTTP timeouts. Do not give it 0 for lacking HTTP awareness; instead, score **constraints appropriate to the function's role**, and review the shell separately.

### 12.2. “Release Blocker” Criteria Override Total Score

Issues such as **mixing currencies**, **cross-tenant data leaks**, **double charging**, or **issuing legally invalid documents** cannot be “traded off” against points. The rubric needs a **Blocker** column whenever a critical invariant is broken.

### 12.3. Attach Evidence Rather Than Scores Alone

For example:

~~~text
T2 = 1/3
Evidence:
  parseInt may throw NumberFormatException on "9999999999".
  Caller cannot distinguish invalid quantity from network timeout.
Remedy:
  validate raw fields -> Result<ValidOrder, Issues>
  keep network errors in a separate adapter
Test:
  "9999999999" -> quantity.invalid
~~~

This tells the author **what must change** and lets reviewers verify the fix.

## 13. Comparing Two Designs Before Refactoring

### 13.1. Design A: “Do Everything in One Method”

~~~java
// Illustrative anti-pattern; not a production pattern:
static long handleOrder(
        List<MutableLine> lines, Database db) {
    lines.sort(java.util.Comparator.comparing(MutableLine::sku));
    long total = 0;
    for (MutableLine line : lines) {
        long unit = db.currentPrice(line.sku());
        total += unit * line.quantity();
    }
    System.out.println("total=" + total);
    db.saveTotal(total);
    return total;
}
~~~

This is **Java pseudocode referencing undeclared `MutableLine`/`Database` interfaces**. Review findings:

- How are null, empty lists, negative quantities, or unknown SKUs handled?
- `total` and `long` multiplication can silently overflow.
- The method mutates the order of `lines` owned by the caller.
- Prices are fetched **live per line**, potentially spanning multiple catalog revisions.
- Logging and database writes are mixed into calculation.
- Tests require mocking a fake database and tracking side effects even just to verify the math.
- Difficult to compose typed validation errors, discounts, taxes, auditing, and refunds.

### 13.2. Design B: Layered Responsibilities

~~~text
HTTP request + database
        |
        v
Immutable RawOrder / snapshots
        |
        v
validate(raw) -> Result<Order>
        |
        v
checkLimit(order) -> Result<Order>
        |
        v
quote(order, policy) -> Receipt
        |
        v
Shell: persist + response + audit
~~~

The benefit is being able to **pinpoint and test each contract**:

- Validation handles invalid inputs without throwing expected domain exceptions.
- `Order` is structurally immutable; `quote` reads no DB or clock.
- Error propagation via `Result` is specified.
- Persistence and auditing are tested separately under transaction protocols.

Design B adds **value types, mapping code, and allocations**. That is a real cost. For trivial calculations, avoid building an oversized framework; for complex rules or multiple adapters, **contract clarity** typically outweighs a few saved lines of code.

## 14. Case Study: Evaluating an Order Validation and Quoting Pipeline

We build a compact version of Design B to answer three questions:

1. **Totality:** are invalid data (`null`, blank fields, negative numbers, oversized numbers) turned into expected typed errors rather than letting `parseInt` or `get(0)` throw unexplained exceptions?
2. **Purity:** does calculation read only snapshots without mutating source lists, reading the clock/DB, or writing audits?
3. **Composability:** can validators, business limit checks, and pricing compose via `Result` without creating `Result<Result<...>>` or swallowing errors?

### 14.1. Illustrative Specification

Raw input:

~~~text
RawOrder(
  orderId: String?,
  lines: List<RawLine>?
)

RawLine(
  sku: String?,
  quantityText: String?,
  unitPriceCentsText: String?
)
~~~

For nullable values, `?` here is **descriptive notation**, not Java syntax. Data arriving from adapters may miss fields or be malformed.

Contract:

- `orderId` after `strip()` must be non-empty.
- `sku` after `strip()` and `toUpperCase(Locale.ROOT)` must match `[A-Z0-9_-]+`.
- `quantityText` must be 1–10 decimal digits representing a value from `1` to `Integer.MAX_VALUE`.
- `unitPriceCentsText` must be 1–20 non-negative decimal digits.
- The list has at least one line. A validated request has at most **100 lines** per illustrative business rule.
- Prices are stored in the **smallest integer unit** (`BigInteger`), never `double`.
- Discount and tax are in `0..10000` basis points, fixed inside a valid `Policy`.
- Discount applies at order level; tax applies on **net after discount**; both round `HALF_UP` at the **total level**.
- Output is an immutable `Receipt` whose totals satisfy reconciliation equations.
- Raw input errors produce `Failure(List<Issue>)`, each issue carrying a field path and error code.

Two categories of invariants:

~~~text
Validation:
  bad input -> typed Failure(issues).

Calculation:
  valid Order + valid Policy -> Receipt.
  subtotal - discount = net.
  net + tax = total.
~~~

**Scope limits:** this lesson does not cover currency conversion, multiple tax brackets, shipping fees, refunds, or real payment processing. Each requires its own named policy and tests before extending.

### 14.2. Composition Flow

~~~text
 RawOrder (structurally copied at adapter)
                   |
                   v
    validate(raw) : Result<Order>
            |                |
            | Failure        | Success
            v                v
          return       checkLimit(order)
                             |
                  +----------+----------+
                  |                     |
               Failure                Success
                  |                     |
                  v                     v
                return                quote
                                        |
                                        v
                                   Receipt
                                        |
                                        v
                                 Success<Receipt>
~~~

Any `Failure` short-circuits forward. Downstream steps are never invoked without valid data.

## 15. Complete Java 17 Code: `DesignEvaluationDemo`

The following is structured as a **single standalone file** named `DesignEvaluationDemo.java`. It requires no external runtime dependencies beyond the JDK. `main` only **prints results for demonstration**, while `validate`, `checkLimit`, and `quote` are value computations.

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.function.Consumer;
import java.util.function.Function;

public final class DesignEvaluationDemo {
    private static final BigInteger BPS = BigInteger.valueOf(10_000);

    record Issue(String path, String code) {
        Issue {
            Objects.requireNonNull(path, "path");
            Objects.requireNonNull(code, "code");
            if (path.isBlank() || code.isBlank()) {
                throw new IllegalArgumentException("Blank issue");
            }
        }
    }

    // Two-branch Result; error is a value object.
    sealed interface Result<T> permits Success, Failure {
        <U> Result<U> map(
            Function<? super T, ? extends U> mapper);

        <U> Result<U> flatMap(
            Function<? super T, ? extends Result<U>> mapper);
    }

    record Success<T>(T value) implements Result<T> {
        Success {
            Objects.requireNonNull(value, "value");
        }

        @Override
        public <U> Result<U> map(
                Function<? super T, ? extends U> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return new Success<>(
                Objects.requireNonNull(
                    mapper.apply(value), "mapped value"
                )
            );
        }

        @Override
        public <U> Result<U> flatMap(
                Function<? super T, ? extends Result<U>> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return Objects.requireNonNull(
                mapper.apply(value), "mapped result"
            );
        }
    }

    record Failure<T>(List<Issue> issues) implements Result<T> {
        Failure {
            issues = List.copyOf(
                Objects.requireNonNull(issues, "issues")
            );
            if (issues.isEmpty()) {
                throw new IllegalArgumentException(
                    "Failure needs at least one issue"
                );
            }
        }

        @Override
        public <U> Result<U> map(
                Function<? super T, ? extends U> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return new Failure<>(issues);
        }

        @Override
        public <U> Result<U> flatMap(
                Function<? super T, ? extends Result<U>> mapper) {
            Objects.requireNonNull(mapper, "mapper");
            return new Failure<>(issues);
        }
    }

    // Raw DTO; nullable fields allowed so validation can report errors.
    record RawLine(
        String sku, String quantityText, String unitPriceCentsText
    ) {}

    record RawOrder(String orderId, List<RawLine> lines) {
        RawOrder {
            // Do not use List.copyOf here: raw input may contain nulls,
            // and the validator itself must report field-level errors.
            // Fresh copy + unmodifiable wrapper supports null elements.
            if (lines != null) {
                lines = Collections.unmodifiableList(
                    new ArrayList<>(lines)
                );
            }
        }
    }

    // After validation, the domain is narrowed.
    record Line(String sku, int quantity, BigInteger unitCents) {
        Line {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(unitCents, "unitCents");
            if (!sku.matches("[A-Z0-9_-]+")
                    || quantity <= 0 || unitCents.signum() < 0) {
                throw new IllegalArgumentException("Invalid Line");
            }
        }
    }

    record Order(String orderId, List<Line> lines) {
        Order {
            orderId = Objects.requireNonNull(orderId, "orderId").strip();
            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );
            if (orderId.isEmpty() || lines.isEmpty()) {
                throw new IllegalArgumentException("Invalid Order");
            }
        }
    }

    record Policy(int discountBps, int taxBps) {
        Policy {
            if (discountBps < 0 || discountBps > 10_000
                    || taxBps < 0 || taxBps > 10_000) {
                throw new IllegalArgumentException("Invalid policy");
            }
        }
    }

    record LineTotal(
        String sku, int quantity, BigInteger grossCents
    ) {
        LineTotal {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(grossCents, "grossCents");
            if (sku.isBlank() || quantity <= 0
                    || grossCents.signum() < 0) {
                throw new IllegalArgumentException("Invalid LineTotal");
            }
        }
    }

    record Receipt(
        String orderId,
        List<LineTotal> lines,
        BigInteger subtotalCents,
        BigInteger discountCents,
        BigInteger netCents,
        BigInteger taxCents,
        BigInteger totalCents
    ) {
        Receipt {
            Objects.requireNonNull(orderId, "orderId");
            lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
            Objects.requireNonNull(subtotalCents, "subtotalCents");
            Objects.requireNonNull(discountCents, "discountCents");
            Objects.requireNonNull(netCents, "netCents");
            Objects.requireNonNull(taxCents, "taxCents");
            Objects.requireNonNull(totalCents, "totalCents");

            BigInteger sumGross = lines.stream()
                .map(LineTotal::grossCents)
                .reduce(BigInteger.ZERO, BigInteger::add);

            if (orderId.isBlank() || lines.isEmpty()
                    || discountCents.signum() < 0
                    || netCents.signum() < 0
                    || taxCents.signum() < 0
                    || !subtotalCents.equals(sumGross)
                    || !subtotalCents.equals(
                        discountCents.add(netCents))
                    || !totalCents.equals(
                        netCents.add(taxCents))) {
                throw new IllegalArgumentException(
                    "Receipt does not reconcile"
                );
            }
        }
    }

    private static Integer parsePositiveQuantity(String raw) {
        if (raw == null) return null;
        String text = raw.strip();
        if (!text.matches("[0-9]{1,10}")) return null;

        BigInteger parsed = new BigInteger(text);
        if (parsed.signum() <= 0
                || parsed.compareTo(
                    BigInteger.valueOf(Integer.MAX_VALUE)) > 0) {
            return null;
        }
        return parsed.intValueExact();
    }

    private static BigInteger parseNonNegativeCents(String raw) {
        if (raw == null) return null;
        String text = raw.strip();
        if (!text.matches("[0-9]{1,20}")) return null;
        return new BigInteger(text);
    }

    // Validation accumulates multiple independent errors.
    static Result<Order> validate(RawOrder raw) {
        if (raw == null) {
            return new Failure<>(List.of(
                new Issue("request", "required")
            ));
        }

        List<Issue> issues = new ArrayList<>();
        List<Line> accepted = new ArrayList<>();

        String id = raw.orderId() == null
            ? null : raw.orderId().strip();
        if (id == null || id.isEmpty()) {
            issues.add(new Issue("orderId", "required"));
        }

        List<RawLine> inputLines = raw.lines();
        if (inputLines == null || inputLines.isEmpty()) {
            issues.add(new Issue("lines", "required"));
        } else {
            for (int i = 0; i < inputLines.size(); i++) {
                RawLine row = inputLines.get(i);
                String path = "lines[" + i + "]";

                if (row == null) {
                    issues.add(new Issue(path, "required"));
                    continue;
                }

                String sku = row.sku() == null
                    ? null : row.sku().strip()
                        .toUpperCase(Locale.ROOT);
                if (sku == null || !sku.matches("[A-Z0-9_-]+")) {
                    issues.add(new Issue(path + ".sku", "invalid"));
                    sku = null;
                }

                Integer quantity =
                    parsePositiveQuantity(row.quantityText());
                if (quantity == null) {
                    issues.add(new Issue(
                        path + ".quantity", "invalid"
                    ));
                }

                BigInteger unit =
                    parseNonNegativeCents(row.unitPriceCentsText());
                if (unit == null) {
                    issues.add(new Issue(
                        path + ".unitPriceCents", "invalid"
                    ));
                }

                if (sku != null && quantity != null && unit != null) {
                    accepted.add(new Line(sku, quantity, unit));
                }
            }
        }

        if (!issues.isEmpty()) {
            return new Failure<>(issues);
        }
        return new Success<>(new Order(id, accepted));
    }

    // Rule dependent on an already-validated Order.
    static Result<Order> checkLimit(Order order) {
        Objects.requireNonNull(order, "order");
        if (order.lines().size() > 100) {
            return new Failure<>(List.of(
                new Issue("lines", "too_many")
            ));
        }
        return new Success<>(order);
    }

    // HALF_UP on non-negative numbers, rounded at total level.
    private static BigInteger applyBps(
            BigInteger amount, int basisPoints) {
        BigInteger[] qr = amount
            .multiply(BigInteger.valueOf(basisPoints))
            .divideAndRemainder(BPS);
        return qr[1].shiftLeft(1).compareTo(BPS) >= 0
            ? qr[0].add(BigInteger.ONE)
            : qr[0];
    }

    // Pure core: over valid Order/Policy, no IO or global state.
    static Receipt quote(Order order, Policy policy) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(policy, "policy");

        List<LineTotal> totals = order.lines().stream()
            .map(line -> new LineTotal(
                line.sku(),
                line.quantity(),
                line.unitCents().multiply(
                    BigInteger.valueOf(line.quantity())
                )
            ))
            .toList();

        BigInteger subtotal = totals.stream()
            .map(LineTotal::grossCents)
            .reduce(BigInteger.ZERO, BigInteger::add);
        BigInteger discount = applyBps(
            subtotal, policy.discountBps());
        BigInteger net = subtotal.subtract(discount);
        BigInteger tax = applyBps(net, policy.taxBps());
        BigInteger total = net.add(tax);

        return new Receipt(
            order.orderId(), totals,
            subtotal, discount, net, tax, total
        );
    }

    // Composition: validation -> rule -> deterministic calculation.
    static Result<Receipt> evaluate(
            RawOrder raw, Policy policy) {
        if (policy == null) {
            return new Failure<>(List.of(
                new Issue("policy", "required")
            ));
        }
        return validate(raw)
            .flatMap(order -> checkLimit(order))
            .map(order -> quote(order, policy));
    }

    // Illustrative shell: audit is an effect, kept outside quote.
    static Result<Receipt> handle(
            RawOrder raw,
            Policy policy,
            Consumer<Result<Receipt>> audit) {
        Objects.requireNonNull(audit, "audit");
        Result<Receipt> result = evaluate(raw, policy);
        audit.accept(result);
        return result;
    }

    public static void main(String[] args) {
        RawOrder order = new RawOrder(
            " ORD-1 ",
            List.of(
                new RawLine(" java ", "2", "1000"),
                new RawLine("FP", "1", "500")
            )
        );
        Policy policy = new Policy(1_000, 800);

        Result<Receipt> good = evaluate(order, policy);
        System.out.println(good);
        // Success with subtotal=2500, discount=250,
        // net=2250, tax=180, total=2430.

        RawOrder bad = new RawOrder(
            " ",
            List.of(
                new RawLine(" ", "0", "-1"),
                new RawLine("BAD SKU", "abc", "2.3")
            )
        );
        System.out.println(evaluate(bad, policy));
        // Failure with multiple Issues: orderId, sku,
        // quantity, and unitPriceCents per line.

        handle(order, policy,
            result -> System.out.println("AUDIT: " + result));
    }
}
~~~

### 15.1. Analyzing Totality Over the Stated Domain

`validate` handles:

- `raw == null` into `Failure(request.required)`.
- `orderId == null`/blank into a field error.
- Null, empty, or null-element lists into path-tagged errors.
- Null/blank/disallowed-character SKUs.
- Non-decimal, zero, negative, `int`-overflowing, or overly long quantities.
- Missing, negative, decimal-point/comma, or >20-digit unit prices.

Expected data errors never go through an uncaught `NumberFormatException` because regex and bounds are checked before parsing. `validate` still assumes the runtime has enough memory/CPU to allocate the issue list, parse strings, and copy input data. **Domain-level totality does not guarantee `OutOfMemoryError` can never happen.**

`Policy` validates invariants in its constructor. If a caller calls `new Policy(-1,800)`, the constructor throws `IllegalArgumentException`: that is a **bad domain-value construction bug**. `evaluate` accepts `policy == null` as `Failure(policy.required)`. Hence the exact claim is: `evaluate` is total over **any `RawOrder` representable by this model** and **any valid `Policy` or `null`**, under finite computation and sufficient resources.

### 15.2. Analyzing Purity

`quote` takes only immutable `Order`/`Policy` and returns an immutable `Receipt`. All numbers here are `BigInteger` and depend on no clock, database, or randomness.

`validate` reads `RawOrder` containing `String`s and a **list copied in the constructor**. Given stable inputs, errors are determined solely by inputs; it never mutates `raw` and uses only local `ArrayList`s. `checkLimit` does not mutate `Order` either.

`handle` is **impure**, as it invokes the `audit.accept` callback. It illustrates the **imperative shell**. Moving audit into `quote` would hinder memoization, retries, and property testing.

### 15.3. Analyzing Composability

`validate` returns `Result<Order>`, `checkLimit` has shape `Order -> Result<Order>`, and `quote` has shape `(Order, Policy) -> Receipt`:

~~~text
validate(raw)
    .flatMap(checkLimit)
    .map(order -> quote(order, policy))

Result<Order>
  -> Result<Order>
  -> Result<Receipt>
~~~

`flatMap` avoids `Result<Result<Order>>`; `map` fits because `quote` returns a **pure value**, not another `Result`.

### 15.4. Why Is Accumulating Errors in a Local `ArrayList` Still Appropriate?

In `validate`, `issues` and `accepted` are Lists **local to the invocation**, with no mutable reference escaping after return. `Failure`/`Order` creates snapshots via `List.copyOf`. Using a loop and local mutation keeps validation order explicit and can be faster than creating many intermediate lists.

Behavioral purity **does not require every line of code to be a single expression**, provided no external state is mutated and outputs do not depend on call history.

### 15.5. Invariants of `Receipt`

~~~text
sum(line.grossCents) = receipt.subtotalCents
receipt.subtotalCents = receipt.discountCents + receipt.netCents
receipt.totalCents = receipt.netCents + receipt.taxCents
0 <= discountCents, netCents, taxCents
~~~

`Receipt`'s constructor enforces these equations. It **does not know the rates** used to compute discount and tax, so it cannot verify those amounts against the policy on its own. For full auditability in real systems, persist the **policy version or policy snapshot** alongside the receipt, and test rate math independently.

### 15.6. Protecting Inputs at Two Points

`RawOrder` permits null fields so the validator can report errors, yet if the list is non-null, its constructor makes a **new copy of the list** wrapped in an unmodifiable view — unlike `Collections.unmodifiableList(original)` which remains a live view over a mutable backing list.

`RawLine` holds only immutable `String`s, so no mutable elements remain at that level. If a future `RawLine` contained `List<MutableTag>`, deeper snapshotting would be required. **Copying does not guarantee a consistent concurrent snapshot if another thread mutates the source mid-copy**; that belongs to the boundary owning mutable data.

### 15.7. Intentional Limitations of the Case Study

To keep focus on design evaluation, the example omits:

- Request size limits **before** constructing `RawOrder` (should live at HTTP/decoder layers to prevent memory exhaustion).
- Multi-tier taxes, currency conversion, promo eligibility, or refunds.
- Async I/O, cancellation, transactions, or exactly-once auditing.
- Proving optimal throughput, bounded memory, or arbitrary parallel schedules.

These limits are **items to add for production**, not reasons to cram every responsibility into a single function.

## 16. JUnit Jupiter: Testing Each Axis with Independent Evidence

A program appearing to work when running `main` is not enough for a high rubric score. A test suite should include:

- **Hand-calculated** expected values, rather than calling the same implementation twice.
- Malformed inputs and boundary limits.
- Evidence that outputs do not alias mutable sources.
- `map`/`flatMap` laws over **both `Success` and `Failure`**.
- Evidence that auditing executes only in the shell.
- Reconciliation properties using independent rules.

The class below uses JUnit Jupiter 5, placed in the **same package** as `DesignEvaluationDemo`. Helper methods exist solely to unwrap `Result` values in tests, not as production API.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;
import org.junit.jupiter.api.Test;

class DesignEvaluationDemoTest {

    static DesignEvaluationDemo.RawOrder sample() {
        return new DesignEvaluationDemo.RawOrder(
            " ORD-1 ",
            List.of(
                new DesignEvaluationDemo.RawLine(
                    " java ", "2", "1000"),
                new DesignEvaluationDemo.RawLine(
                    "FP", "1", "500")
            )
        );
    }

    static DesignEvaluationDemo.Policy policy() {
        return new DesignEvaluationDemo.Policy(1_000, 800);
    }

    static DesignEvaluationDemo.Receipt receipt(
            DesignEvaluationDemo.Result<
                DesignEvaluationDemo.Receipt> result) {
        if (result instanceof DesignEvaluationDemo.Success<?> s) {
            return (DesignEvaluationDemo.Receipt) s.value();
        }
        fail("Expected Success but got " + result);
        throw new AssertionError("unreachable");
    }

    static List<DesignEvaluationDemo.Issue> issues(
            DesignEvaluationDemo.Result<?> result) {
        if (result instanceof DesignEvaluationDemo.Failure<?> f) {
            return f.issues();
        }
        fail("Expected Failure but got " + result);
        throw new AssertionError("unreachable");
    }

    @Test
    void totalValuesFollowDeclaredRoundingPolicy() {
        var actual = receipt(
            DesignEvaluationDemo.evaluate(sample(), policy())
        );

        assertEquals(BigInteger.valueOf(2500),
            actual.subtotalCents());
        assertEquals(BigInteger.valueOf(250),
            actual.discountCents());
        assertEquals(BigInteger.valueOf(2250),
            actual.netCents());
        assertEquals(BigInteger.valueOf(180),
            actual.taxCents());
        assertEquals(BigInteger.valueOf(2430),
            actual.totalCents());
    }

    @Test
    void independentFieldErrorsAreAccumulated() {
        var bad = new DesignEvaluationDemo.RawOrder(
            " ",
            List.of(
                new DesignEvaluationDemo.RawLine(
                    " ", "0", "-1"),
                new DesignEvaluationDemo.RawLine(
                    "BAD SKU", "abc", "2.3")
            )
        );

        assertEquals(
            List.of(
                new DesignEvaluationDemo.Issue(
                    "orderId", "required"),
                new DesignEvaluationDemo.Issue(
                    "lines[0].sku", "invalid"),
                new DesignEvaluationDemo.Issue(
                    "lines[0].quantity", "invalid"),
                new DesignEvaluationDemo.Issue(
                    "lines[0].unitPriceCents", "invalid"),
                new DesignEvaluationDemo.Issue(
                    "lines[1].sku", "invalid"),
                new DesignEvaluationDemo.Issue(
                    "lines[1].quantity", "invalid"),
                new DesignEvaluationDemo.Issue(
                    "lines[1].unitPriceCents", "invalid")
            ),
            issues(DesignEvaluationDemo.evaluate(bad, policy()))
        );
    }

    @Test
    void nullRawAndNullPolicyBecomeTypedFailures() {
        assertEquals(
            List.of(new DesignEvaluationDemo.Issue(
                "request", "required")),
            issues(DesignEvaluationDemo.evaluate(null, policy()))
        );
        assertEquals(
            List.of(new DesignEvaluationDemo.Issue(
                "policy", "required")),
            issues(DesignEvaluationDemo.evaluate(sample(), null))
        );
    }

    @Test
    void emptyLinesAndNullElementAreHandled() {
        var empty = new DesignEvaluationDemo.RawOrder(
            "A", List.of()
        );
        assertEquals(
            List.of(new DesignEvaluationDemo.Issue(
                "lines", "required")),
            issues(DesignEvaluationDemo.evaluate(empty, policy()))
        );

        List<DesignEvaluationDemo.RawLine> oneNull =
            new ArrayList<>();
        oneNull.add(null);

        var withNull = new DesignEvaluationDemo.RawOrder(
            "A", oneNull
        );
        assertEquals(
            List.of(new DesignEvaluationDemo.Issue(
                "lines[0]", "required")),
            issues(DesignEvaluationDemo.evaluate(withNull, policy()))
        );
    }

    @Test
    void invalidQuantityDoesNotLeakNumberFormatException() {
        var tooLarge = new DesignEvaluationDemo.RawOrder(
            "A", List.of(new DesignEvaluationDemo.RawLine(
                "X", "2147483648", "10"
            ))
        );

        assertEquals(
            List.of(new DesignEvaluationDemo.Issue(
                "lines[0].quantity", "invalid")),
            issues(DesignEvaluationDemo.evaluate(
                tooLarge, policy()
            ))
        );
    }

    @Test
    void aHundredAndOneLinesFailBusinessLimit() {
        List<DesignEvaluationDemo.RawLine> lines =
            new ArrayList<>();
        for (int i = 0; i < 101; i++) {
            lines.add(new DesignEvaluationDemo.RawLine(
                "X" + i, "1", "10"
            ));
        }
        var request = new DesignEvaluationDemo.RawOrder(
            "LIMIT", lines
        );

        assertEquals(
            List.of(new DesignEvaluationDemo.Issue(
                "lines", "too_many")),
            issues(DesignEvaluationDemo.evaluate(
                request, policy()
            ))
        );
    }

    @Test
    void halfUpRoundsOneHalfUp() {
        var request = new DesignEvaluationDemo.RawOrder(
            "HALF", List.of(new DesignEvaluationDemo.RawLine(
                "ONE", "1", "1"
            ))
        );
        var p = new DesignEvaluationDemo.Policy(
            5_000, 800
        );
        var result = receipt(
            DesignEvaluationDemo.evaluate(request, p)
        );

        assertEquals(BigInteger.ONE,
            result.discountCents());
        assertEquals(BigInteger.ZERO, result.netCents());
        assertEquals(BigInteger.ZERO, result.taxCents());
        assertEquals(BigInteger.ZERO, result.totalCents());
    }

    @Test
    void freePriceHasZeroAmountsWithoutDivisionByZero() {
        var raw = new DesignEvaluationDemo.RawOrder(
            "FREE", List.of(new DesignEvaluationDemo.RawLine(
                "GIFT", "10", "0"
            ))
        );
        var result = receipt(
            DesignEvaluationDemo.evaluate(raw, policy())
        );
        assertEquals(BigInteger.ZERO,
            result.subtotalCents());
        assertEquals(BigInteger.ZERO,
            result.totalCents());
    }

    @Test
    void bigIntegerKeepsExactProductBeyondLong() {
        var raw = new DesignEvaluationDemo.RawOrder(
            "HUGE", List.of(new DesignEvaluationDemo.RawLine(
                "BIG", "2147483647", "99999999999999999999"
            ))
        );
        var noRates = new DesignEvaluationDemo.Policy(0, 0);
        var result = receipt(
            DesignEvaluationDemo.evaluate(raw, noRates)
        );

        assertEquals(
            new BigInteger("99999999999999999999")
                .multiply(BigInteger.valueOf(Integer.MAX_VALUE)),
            result.totalCents()
        );
    }

    @Test
    void originalListChangesCannotRewriteRawSnapshot() {
        List<DesignEvaluationDemo.RawLine> source =
            new ArrayList<>(List.of(
                new DesignEvaluationDemo.RawLine(
                    "X", "2", "100")
            ));
        var frozen = new DesignEvaluationDemo.RawOrder(
            "A", source
        );
        var p = new DesignEvaluationDemo.Policy(0, 0);

        var before = DesignEvaluationDemo.evaluate(frozen, p);
        source.clear();
        source.add(new DesignEvaluationDemo.RawLine(
            "Y", "10", "999"
        ));
        var after = DesignEvaluationDemo.evaluate(frozen, p);

        assertEquals(before, after);
        assertEquals(BigInteger.valueOf(200),
            receipt(after).totalCents());
        assertThrows(UnsupportedOperationException.class,
            () -> frozen.lines().clear());
    }

    @Test
    void receiptLinesAreUnmodifiable() {
        var result = receipt(
            DesignEvaluationDemo.evaluate(sample(), policy())
        );

        assertThrows(UnsupportedOperationException.class,
            () -> result.lines().clear());
        assertEquals(2, result.lines().size());
    }

    @Test
    void failureShortCircuitsMapAndFlatMap() {
        var calls = new AtomicInteger();
        DesignEvaluationDemo.Result<Integer> failed =
            new DesignEvaluationDemo.Failure<>(List.of(
                new DesignEvaluationDemo.Issue("x", "invalid")
            ));

        var mapped = failed.map(x -> {
            calls.incrementAndGet();
            return x + 1;
        });
        var bound = failed.flatMap(x -> {
            calls.incrementAndGet();
            return new DesignEvaluationDemo.Success<>(x + 1);
        });

        assertEquals(0, calls.get());
        assertEquals(issues(failed), issues(mapped));
        assertEquals(issues(failed), issues(bound));
    }

    @Test
    void functorLawsHoldForPureMappingFunctions() {
        DesignEvaluationDemo.Result<Integer> good =
            new DesignEvaluationDemo.Success<>(3);
        DesignEvaluationDemo.Result<Integer> bad =
            new DesignEvaluationDemo.Failure<>(List.of(
                new DesignEvaluationDemo.Issue("x", "bad")
            ));

        Function<Integer, Integer> add = x -> x + 2;
        Function<Integer, String> label = x -> "N" + x;

        for (var result : List.of(good, bad)) {
            assertEquals(result, result.map(x -> x));
            assertEquals(
                result.map(add).map(label),
                result.map(add.andThen(label))
            );
        }
    }

    @Test
    void monadLawsHoldForPureResultFunctions() {
        Function<Integer, DesignEvaluationDemo.Result<Integer>> f =
            x -> new DesignEvaluationDemo.Success<>(x + 2);
        Function<Integer, DesignEvaluationDemo.Result<String>> g =
            x -> new DesignEvaluationDemo.Success<>("N" + x);

        DesignEvaluationDemo.Result<Integer> m =
            new DesignEvaluationDemo.Success<>(3);
        DesignEvaluationDemo.Result<Integer> failed =
            new DesignEvaluationDemo.Failure<>(List.of(
                new DesignEvaluationDemo.Issue("x", "bad")
            ));

        assertEquals(
            f.apply(3),
            new DesignEvaluationDemo.Success<>(3).flatMap(f)
        );
        assertEquals(
            m,
            m.flatMap(x -> new DesignEvaluationDemo.Success<>(x))
        );
        assertEquals(
            m.flatMap(f).flatMap(g),
            m.flatMap(x -> f.apply(x).flatMap(g))
        );
        assertEquals(
            failed.flatMap(f).flatMap(g),
            failed.flatMap(x -> f.apply(x).flatMap(g))
        );
    }

    @Test
    void auditIsAnExplicitEffectInShellOnly() {
        var auditCount = new AtomicInteger();
        var coreValue =
            DesignEvaluationDemo.evaluate(sample(), policy());

        assertEquals(0, auditCount.get());
        var shellValue = DesignEvaluationDemo.handle(
            sample(), policy(), result ->
                auditCount.incrementAndGet()
        );

        assertEquals(coreValue, shellValue);
        assertEquals(1, auditCount.get());
    }

    @Test
    void receiptRejectsInconsistentTotals() {
        var valid = receipt(
            DesignEvaluationDemo.evaluate(sample(), policy())
        );

        assertThrows(IllegalArgumentException.class,
            () -> new DesignEvaluationDemo.Receipt(
                valid.orderId(), valid.lines(),
                valid.subtotalCents(), valid.discountCents(),
                valid.netCents(), valid.taxCents(),
                BigInteger.ONE
            ));
    }

    @Test
    void invalidPolicyCannotBeConstructed() {
        assertThrows(IllegalArgumentException.class,
            () -> new DesignEvaluationDemo.Policy(10_001, 0));
        assertThrows(IllegalArgumentException.class,
            () -> new DesignEvaluationDemo.Policy(0, -1));
    }
}
~~~

### 16.1. Why Not Just Check One `assertEquals`?

Two implementations can both return `total=2430` for the standard example yet differ on:

- Empty or null inputs.
- Out-of-range quantities.
- One field invalid while another is valid.
- Source list mutated after building the request.
- Whether `Success` and `Failure` invoke callbacks.
- Whether auditing runs inside the core.
- Rounding at `0.5` units.

A test suite must **probe every promise** of the contract, rather than checking outputs on a few easy numbers.

### 16.2. Testing Laws Requires Both `Failure` and `Success` Branches

If you only test `Success`, a broken `map` implementation that accidentally invokes the mapper on `Failure` could still pass all success-domain law tests. Test **both branches** to verify:

~~~text
Failure(issues).map(f) == Failure(issues)
Failure(issues).flatMap(f) == Failure(issues)
~~~

with the callback **never invoked**. Equality here is structural/value equality of issues, not reference identity.

### 16.3. Unit Tests Do Not Prove Absence of Races

This test suite does not check concurrency on concurrently mutated inputs. In a real HTTP/ORM system, adapters must ensure `RawOrder` is constructed from a **consistent source** and policies are versioned. A final snapshot record cannot fix reading multiple fields at incompatible instants.

### 16.4. State the Limits of the Test Suite

These examples are **illustrative JUnit code** for STEP 4. Compilation, test execution, and coverage measurement were not executed while authoring this text. A follow-up verification pass should compile/run against the system's actual Java and JUnit versions, add decoder/DB integration tests, and run benchmarks if SLAs apply.

## 17. Property-Based Testing: Checking Totality and Purity Across Many Inputs

A fixed set of example tests easily misses rare cases. Property-based testing generates many inputs across a stated domain and checks laws that **hold for all valid inputs**.

### 17.1. Property: Every Representable `RawOrder` Yields a Typed `Result`

~~~text
for each generated RawOrder:
    result = validate(raw)
    assert result is Success<Order> or Failure<Issues>
    assert result has no null value/issue
~~~

Generators should produce:

- `null` `RawOrder`.
- `orderId` null, blank, whitespace, valid.
- `lines` null, empty, containing null elements.
- Valid ASCII SKUs, special characters, Unicode, heavy whitespace.
- Quantities `0`, small positives, `2147483647`, `2147483648`, letters, negative signs.
- Prices `"0"`, `"1"`, max 20 digits, 21 digits, `"1.2"`, negative signs.

**Limitation:** If a generator creates gigabyte-long inputs or mutates data concurrently, crashing from heap exhaustion is not evidence that domain validation failed the same way as `"abc"`. You must also define **resource budgets** and boundary guards.

### 17.2. Property: Purity via Value Equality

~~~text
given immutable RawOrder raw and valid Policy p:
    result1 = evaluate(raw,p)
    result2 = evaluate(raw,p)
    assert result1 == result2 by value equality
    assert raw fields unchanged
~~~

Do not assert reference identity (`result1 == result2` in Java) because two calls may allocate two new `Success`/`Receipt` instances holding **the same value**.

### 17.3. Property: `Receipt` Reconciliation

\[
\begin{aligned}
S &= \sum_i gross_i\\
N &= S-D\\
P &= N+T\\
D &= \operatorname{HALF\_UP}(S\cdot discountBps/10000)\\
T &= \operatorname{HALF\_UP}(N\cdot taxBps/10000).
\end{aligned}
\]

Property tests should use **an independent oracle** for rounding, rather than calling `quote` to compute expected values. Even if `Receipt`'s constructor enforces `S=D+N`, an implementation miscomputing both `D` and `N` could still satisfy that equation without matching the **discount rate**. Therefore test rate logic with examples and an independent formula.

### 17.4. Metamorphic Relation: Totals Invariant Under Line Reordering

In this case study, `Receipt` preserves **line order from `RawOrder`**, so permuting lines can make `Receipt.equals` false. However, when all lines are valid and the policy is order-independent:

~~~text
subtotal(permutation(lines)) == subtotal(lines)
discount(permutation(lines)) == discount(lines)
net(permutation(lines)) == net(lines)
tax(permutation(lines)) == tax(lines)
total(permutation(lines)) == total(lines)
~~~

Do not assert **entire `Receipt`** equality, because `List<LineTotal>` preserves encounter order. This illustrates distinguishing **aggregated totals** from **list element order**.

### 17.5. Shrinking: Small Counterexamples Are Easier to Diagnose

If a validator fails on a list with hundreds of fields, a property-based framework can shrink it down to:

~~~text
RawOrder("A", [RawLine("X", "2147483648", "1")])
~~~

Reviewers immediately spot **a quantity exceeding `Integer.MAX_VALUE`**. Random testing works best when a shrinker preserves domain constraints and reports seeds/cases for reproduction.

## 18. Mutation Testing: Do Tests Catch the Bugs Reviews Care About?

Mutation testing intentionally injects small faults into the implementation and checks whether the suite fails. Under this rubric, notable *mutants* include:

| Faulty change | Axis affected | Test that must catch it |
| --- | --- | --- |
| Remove positive quantity check | Totality/invariant | Quantity `0`, negative |
| Use `Integer.parseInt` directly | Totality | Oversized number, non-digits |
| Return only first field error | Validation contract | Multiple simultaneous errors |
| Keep caller's list directly | Purity/ownership | Mutate list after constructor |
| Read clock inside `quote` | Purity | Dependency/replay test, code review |
| Call audit inside `map` | Purity/effect | Fake audit / side-effect test |
| Skip short-circuiting on `Failure` | Composition | Callback counter on `Failure` |
| Let `map` return nested `Result` incorrectly | Composition/type | Success/failure flow unit tests |
| Replace `HALF_UP` with floor | Numerical contract | `0.5` rounding boundary test |
| Use `long` for large totals | Correctness/resource | Large `BigInteger` test |
| Drop a dependency component from cache key | Purity/correctness | Property with same key, differing inputs |
| Omit reconciliation check in `Receipt` | Domain invariant | Construct inconsistent `Receipt` |

Not every mutant can be generated automatically by tools, especially bugs around **aliasing** and **hidden dependencies**. A mutant can also be behaviorally equivalent on valid inputs; surviving in that case does not automatically mean the test suite is weak.

## 19. Using the Rubric to Review the Refactored Case Study

A review table might look like this. Scores here **illustrate evaluation against the presented code**, not a production audit or live test run.

| Criterion | Design A: monolithic method | Design B: sample pipeline | Evidence / limits of B |
| --- | --- | --- | --- |
| T1. Input domain | No clear contract | Present | SKU, quantity, unit price, ID validated |
| T2. Error model | Implicit exceptions | `Failure(Issue)` | Multiple field errors recorded; infra errors separated |
| T3. Termination/resources | Unclear | Incomplete | Needs payload size guard **before** copying/parsing |
| P1. Input dependencies | Reads live prices | Explicit | `Order` carries prices, `Policy` carries rates |
| P2. Side effects | Mutates list, DB/log I/O | Isolated | `quote` has no I/O, audit in `handle` |
| P3. Ownership | Mutable caller list | Snapshotted | `RawOrder`, `Order`, `Receipt` protect lists; elements immutable |
| C1. Types/semantics | Mixed `long` and state | Domain types | `Order`, `Policy`, `Receipt`, and basis-point rules |
| C2. Error propagation | Caller guesses errors | Typed `Result` | `flatMap` halts on `Failure`, `map` chains pure `quote` |
| C3. Laws/testability | Hard to test separately | Structured tests | Sample JUnit, laws, properties; QA not yet run |

**Review conclusion:** Design B shows clear progress along all three axes, yet should not be labeled **“production ready”**. It lacks HTTP-boundary resource limits, concurrency/transaction semantics, real-domain currency and tax policies, monitoring, performance measurements, and integration tests.

### 19.1. A Release-Blocking Risk Overrides a High Rubric Score

If software handles **real money** without a currency code and legally compliant rounding policy, it fails business requirements no matter how cleanly `map`/`flatMap` score. In multi-tenant systems, a wrong cache key can leak data. A rubric must **flag release blockers** and assign owners to confirm resolution.

### 19.2. Match Rigor to Risk

A CLI tool reading one small file may need only a few pure functions and `Optional`, not a custom generic `Result` and validation framework. For quoting, pricing, or authorization systems, silent corruption is far riskier, so **explicit error types, immutable snapshots, and tested composition laws** usually earn their keep.

### 19.3. Do Not Optimize for the Score

Replacing every exception with `Result` just to raise a “totality” score can disguise severe programmer bugs as customer input errors. Conversely, throwing exceptions for every form error makes APIs hostile to users fixing inputs. Evaluate by **error semantics and consumers**, not rubric KPIs.

## 20. Evaluating I/O and Consistency Boundaries

A core that satisfies all three axes still needs an outer layer with its own contract:

~~~text
HTTP request
    |
    v
Bounded decode (size/time limit)
    |
    v
Capture consistent data snapshot + policy version
    |
    v
Pure validation + quote -> Result<Receipt>
    |
    v
Persist transaction / audit / outbox
    |
    v
HTTP response + retry/idempotency policy
~~~

### 20.1. Databases Are Versioned Dependencies

If `quote` had to call `priceRepository.currentPrice(sku)` per line, two lines could see two different price revisions under concurrent updates. An easier-to-evaluate design:

~~~text
Shell:
  snapshot catalog revision R
  prepare Order with prices at R

Core:
  quote(OrderR, PolicyR) -> ReceiptR
~~~

Reading an inconsistent snapshot is a boundary **consistency** failure that cannot be masked by using `record` in the core.

### 20.2. `List.copyOf` Is Not a Transaction

A record using `List.copyOf` prevents callers from modifying the **captured list structure**, but does not ensure source fields are read atomically while writers mutate them. Achieving an atomic snapshot requires readers and writers to share locks, versioning protocols, or transactions.

### 20.3. Retries and Idempotency

`Result` helps callers distinguish domain failures, but does not prevent an email or payment from executing twice on retry. The shell must define:

- Idempotency keys and uniqueness scopes.
- Transaction commit points.
- Retryable vs. non-retryable failures.
- Transactional outboxes or equivalent delivery mechanisms.
- How replays return prior outcomes for the same request.

If the core is pure, **recomputing** from the same snapshot is easy; yet “recomputing” is completely different from **“executing I/O exactly once”**.

### 20.4. Authorization Is a Dependency of Some Outputs

A permission-filtered report exporter:

~~~text
render(documentId, userRoles, policyVersion)
~~~

cannot be cached by `documentId` alone if output varies by role. Omitting `userRoles` or `policyVersion` from the cache key leaks data across users. An API obeying Functor laws does not guarantee **authorization correctness**.

## 21. Lazy Evaluation, Parallelism, and Composability

`Stream`, higher-order functions, and fold/reduce keep code concise and sometimes parallelizable, yet evaluation must rely on **operation contracts**.

### 21.1. Lazy Pipelines Can Skip Side Effects

~~~java
long count = List.of(1, 2, 3).stream()
    .peek(System.out::println)
    .count();
~~~

On sized sources, Java can compute `count` without running `peek`. Never use `peek` for mandatory auditing. With `findFirst`/`anyMatch`, short-circuiting can also skip lambdas.

**Conclusion:** a lambda-composed pipeline that logs or writes DB inside callbacks risks **changing behavior when changing terminal operations**.

### 21.2. Associativity Must Match Arithmetic Semantics

~~~text
Integer exact sum:
  (a+b)+c = a+(b+c)

Floating point double:
  Does not always preserve bitwise equality under reassociation.
~~~

Java:

~~~java
double a = 1e16, b = -1e16, c = 1;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
~~~

A parallel `double` reduction can yield different outputs across split trees even with side-effect-free operations. **Purity does not imply numerical determinism across all grouping strategies**, and `reduce` must satisfy accumulator/combiner laws for the chosen numeric type and precision.

### 21.3. Shared Mutable Accumulators

~~~java
List<Integer> shared = new java.util.ArrayList<>();

// Unsafe when multiple workers mutate shared concurrently:
// source.parallelStream().forEach(shared::add);

List<Integer> good = List.of(1, 2, 3).parallelStream()
    .map(x -> x * 2)
    .toList();
~~~

`toList` preserves encounter order on ordered streams in the example. However, `map` callbacks may execute across threads out of input order; do not infer side-effect order from output list order.

### 21.4. Non-Commutative Operations

String concatenation is associative but not commutative:

~~~text
("A" + "B") + "C" = "A" + ("B" + "C")
"A" + "B" != "B" + "A"
~~~

Proper composition must preserve **order when order carries meaning**. Never switch an ordered reduction to unordered purely for speed.

## 22. Trade-Offs Between Composability and Performance

Abstractions like `Result`, `Option`, immutable DTOs, and `map`/`flatMap` pipelines can increase:

- Intermediate object counts.
- Structural copy frequency.
- Lambda invocation, allocation, and GC overhead.
- Data conversion steps or Java boilerplate.

Yet they can reduce:

- Side-effect and aliasing bugs.
- Time spent debugging validation branches.
- Cost of changing business rules.
- Complex tests requiring database or clock setup.
- Contention over shared state under concurrency.

### 22.1. Do Not Judge an Abstraction by Line Count

A 100-line `Result<T>` implementation can pay off when used consistently across many failable pipelines. Conversely, a `double(int)` helper does not need a generic result type; `Math.multiplyExact` or `BigInteger` with a clear contract may suffice.

An evaluation scale should include:

~~~text
correctness
cost of change
reviewability
failure transparency
performance constraints
memory behavior
team familiarity
integration boundaries
~~~

### 22.2. Measure Rather Than Assert

In Java, JMH suits microbenchmarks with proper warmup and forks. In production, also measure:

- Throughput and p50/p95/p99 latency.
- Allocation rate, GC pressure, retained heap.
- Input sizes at realistic percentiles.
- Multi-tenant load, policy/version churn, cache hit/miss ratios.
- Validation error rates and handling time for hostile inputs.

A pipeline that returns right values yet holds millions of items in cache can blow memory budgets. **Value correctness** and **meeting SLAs** must both be verified.

### 22.3. Local Mutation Can Be a Reasonable Optimization

Inside a validator, accumulating `Issue`s in a local `ArrayList` avoids creating many intermediate lists. When building `Failure`, `List.copyOf` seals mutability on output. This **blend of FP boundary contracts and local imperative implementation** is often more practical than allocating a fresh immutable list per error for stylistic purity.

### 22.4. Caching Depends on Totality and Purity

If a function can throw transient exceptions or read live data, memoization is not a behavior-preserving optimization. You need:

1. Keys containing every value/version dependency.
2. Immutable or defensively copied keys and values.
3. Explicit caching policies for successes, absences, and failures.
4. Memory bounds, TTL/eviction, and invalidation.
5. Thread-safe publication / single-flight handling under concurrency.

**Good composability** allows wrapping caching cleanly, but does not automatically make cache semantics domain-correct.

## 23. Misconceptions When Evaluating FP Designs

| Misconception | Accurate understanding |
| --- | --- |
| “A function returning `T` is total.” | It may fail on null/empty/overflow or fail to terminate. |
| “Having an `if` for every branch means total.” | Still need to check input domain, runtime exceptions, and termination. |
| “A function throwing an exception is never pure.” | Purity and totality are distinct; exceptions are observations to put in the contract. |
| “Using `Result` makes every function total.” | Callbacks can still throw, loop forever, exhaust memory, or perform I/O. |
| “`Optional.empty()` represents any error.” | Absence differs from validation errors and infrastructure failures. |
| “Using `record` gives deep immutability.” | Records can hold mutable `List`, `Map`, or mutable objects. |
| “No setters means pure.” | Functions can still read clocks, randomness, or live databases. |
| “Returning the same value means pure.” | Logging or external mutation may be observable despite identical returns. |
| “A local `ArrayList` destroys purity.” | Unescaped private mutation can satisfy a pure observable contract. |
| “`map`/`flatMap` always run callbacks once.” | Depends on context and pipeline; `Failure` skips callbacks. |
| “`map` turns any lambda into a pure function.” | Lambdas can still do I/O or mutate state. |
| “Complex generic APIs are more composable.” | Composability also depends on semantics, errors, laws, and ergonomics. |
| “Matching types means business composition is valid.” | Tax before vs. after discount differs even if both type-check as `Money`. |
| “Both Applicative and Monad accumulate all errors.” | `Result.flatMap` is usually fail-fast; accumulating validation has separate rules. |
| “Passing property tests proves correctness for all inputs.” | Tests only sample; proofs and domain bounds still matter. |
| “Parallel streams make every pure function faster.” | Overhead, ordering, and non-associative operations can cause issues. |
| “`List.copyOf` gives an atomic snapshot of changing sources.” | It does not replace locks, transactions, or versioning protocols. |
| “27/27 on a rubric compensates for any bug.” | Severe financial/security bugs are hard release blockers. |
| “Good core code means you can ignore the shell.” | Transactions, timeouts, retries, resources, and audits belong to system design. |
| “A fast benchmark means the design is right.” | Performance does not replace correctness, or vice versa. |

### 23.1. A Better Question Than “Is It Pure?”

Ask:

> **Under which input domain and observation model is this function total, pure, and composable — and what is the concrete evidence?**

This yields conditional, verifiable decisions. It also lets teams **measure progress across incremental refactors** without forcing an entire codebase into a single style.

## 24. Design Evaluation Exercises with Solutions

The following exercises require distinguishing **preconditions**, **error semantics**, **state ownership**, and **type composition**. When no tax rule is stated, use the case study's illustrative rules rather than legal regulations.

### Exercise 1 — Is a Function Total?

~~~java
static int head(int[] items) {
    return items[0];
}
~~~

**Question:** Is this function total over every passable `int[]`?

**Solution:** No, if the domain allows empty or null arrays. Empty arrays trigger `ArrayIndexOutOfBoundsException`, and null triggers `NullPointerException`. Narrow the domain with `NonEmptyIntArray` or return `OptionalInt`/`Result<Integer>` with an empty branch. State the exact domain when evaluating.

### Exercise 2 — Totality and Determinism

A function returns `Optional.empty()` on empty input and `Optional.of(value)` on non-empty input. Does this automatically make it pure?

**Solution:** Not yet. It might read the clock, log, or mutate the input list. Totality only states **all promised inputs are mapped to defined outcomes**; purity requires checking dependencies and side effects.

### Exercise 3 — Division by Zero

~~~java
static int ratio(int a, int b) { return a / b; }
~~~

**Question:** Write a total API under Java integer semantics.

**Solution:** Use `sealed interface DivisionResult` with `Quotient(int)` and `DivideByZero`. Check `b == 0` before dividing. Also decide whether Java's `Integer.MIN_VALUE / -1` wraparound is acceptable or should report overflow per domain requirements.

### Exercise 4 — Recursion with a Base Case

~~~java
static int f(int n) {
    return n == 0 ? 0 : f(n - 1);
}
~~~

**Question:** Is it guaranteed to terminate for every `int`?

**Solution:** No. If `n < 0`, subtraction moves away from 0; in machine integers it might wrap around, but deep recursion will trigger `StackOverflowError` first. Define the domain `n >= 0`, guard the input, or use a loop/algorithm suited to the resource budget.

### Exercise 5 — Nulls Inside `Optional`

~~~java
static java.util.Optional<String> first(List<String> xs) {
    return xs.isEmpty()
        ? java.util.Optional.empty()
        : java.util.Optional.of(xs.get(0));
}
~~~

**Question:** Which inputs still cause failures?

**Solution:** `xs == null` makes `xs.isEmpty()` throw `NullPointerException`; a null first element makes `Optional.of(null)` throw `NullPointerException`. Define a null policy or require a validated non-null-element list type.

### Exercise 6 — Parsing Out-of-Range Numbers

Does `Integer.parseInt("2147483648")` produce a valid result?

**Solution:** No; it throws `NumberFormatException`. A validator must check syntax **and value bounds**, converting expected errors into `Failure(quantity.invalid)` per contract rather than leaking parser exceptions.

### Exercise 7 — Same Return Value, Different Effects

Two functions both return `10`, and one calls `logger.info`. Do they have the same purity?

**Solution:** No, in any observation model where logging is observable. Replacing the logging call with the constant `10` loses log output. Isolate logging in the shell and keep the core purely value-computing.

### Exercise 8 — Local Mutation

A function allocates a local `ArrayList`, appends values, and returns `List.copyOf(local)`. Does this automatically violate purity?

**Solution:** No, provided no mutable reference escapes and it does not mutate inputs or external state. Inspect elements too: `List.copyOf` **does not deep-copy mutable elements**.

### Exercise 9 — Dependency Injection

~~~java
static boolean expired(Clock clock, Instant deadline) {
    return clock.instant().isAfter(deadline);
}
~~~

**Question:** Is this pure with respect to its two parameter objects?

**Solution:** Not necessarily, because `clock.instant()` on a live clock changes over time. The shell should read `Instant now` and pass it into `expired(now, deadline)` so the core decides from a **fixed instant value**.

### Exercise 10 — Record Containing a List

~~~java
record UserInfo(List<MutableRole> roles) {}
~~~

**Question:** Is this immutable enough to share across threads?

**Solution:** Not yet. Both the `List` and `MutableRole` may be mutated; the record only holds a final reference. Convert `MutableRole` to an immutable value, defensively copy the list, and publish safely, or define a dedicated ownership/concurrency protocol.

### Exercise 11 — Copying Only the Outer List

A `List<MutablePoint>` is copied with `List.copyOf(source)`, then the caller mutates `source.get(0).x`. Can the snapshot change?

**Solution:** Yes, because the new list still holds the **same `MutablePoint` references**. For a deep snapshot over `x`, map each element to an immutable `PointValue(int x)`.

### Exercise 12 — Type-Level Function Composition

~~~text
f : String -> Integer
g : Integer -> String
h : Boolean -> Long
~~~

**Question:** Can you form `g ∘ f`? Can you directly compose `h ∘ f`?

**Solution:** `g ∘ f` is valid because `f`'s output matches `g`'s input. `h ∘ f` mismatches types (`Integer` vs. `Boolean`), requiring an explicit semantic adapter rather than arbitrary casting.

### Exercise 13 — Types Match, Domain Semantics Break

Two functions take and return `Money`: `applyDiscount` and `applyTax`. Can you always swap their order and keep the same result?

**Solution:** No. Both steps can have different tax bases and rounding behavior. Passing type-checking **does not prove** transformations commute; check domain rules and edge cases.

### Exercise 14 — `map` or `flatMap`?

~~~text
parse : String -> Result<Integer>
check : Integer -> Result<Integer>
double : Integer -> Integer
~~~

**Question:** How do you compose these three steps?

**Solution:**

~~~java
// Pseudocode using the lesson's Result API:
// parse(raw)
//   .flatMap(x -> check(x))
//   .map(x -> doubleValue(x));
~~~

`check` returns a `Result`, so it needs `flatMap`. `double` returns a plain value, so it needs `map`. Ensure callbacks are pure and meaningful over validated inputs.

### Exercise 15 — Nested `Result<Result<T>>`

A developer writes `validated.map(this::checkLimit)` when `checkLimit` returns `Result<Order>`. What is the result?

**Solution:** It produces `Result<Result<Order>>` if generic mapping allows it. Use `flatMap` to chain failable steps without unnecessary nested contexts.

### Exercise 16 — Accumulating Validation

A form has invalid name, quantity, and price. Users need all three errors at once. Should you `flatMap` three independent validators and stop at the first error?

**Solution:** Not ideal for UX. Use **accumulating validation for independent checks** (Applicative `mapN`/`ap` or collecting `Issue`s locally), then run dependent rules via fail-fast `flatMap`.

### Exercise 17 — Callbacks on Failure

In the lesson's `Result`, does `Failure([Issue("qty","invalid")]).map(x -> sendEmail(x))` invoke `sendEmail`?

**Solution:** No. `Failure.map` forwards the issue list without calling the callback. Even so, never place `sendEmail` inside `map`, which should remain pure; I/O belongs in the shell.

### Exercise 18 — Functor Identity

For `Result<Integer> m`, how should `m.map(x -> x) == m` be interpreted in Java?

**Solution:** **Value equality** and matching error semantics, not `==` reference identity. When `m` is `Failure`, its issue list stays unchanged; when `Success`, its value stays unchanged. If `map` adds timestamps or mutates metadata, the law fails.

### Exercise 19 — Monad Left Identity

Given `pure(x)=Success(x)` and `f(x)=Success(x+1)`, compare `pure(3).flatMap(f)` with `f(3)`.

**Solution:** Both must yield `Success(4)` under value equality. This is **left identity** over pure functions.

### Exercise 20 — Monad Associativity

Why verify that `m.flatMap(f).flatMap(g)` equals `m.flatMap(x -> f(x).flatMap(g))`?

**Solution:** That is associativity, allowing steps to be **regrouped** without changing outcomes or error branches. If `flatMap` drops errors, invokes callbacks on `Failure`, or writes external state, regrouping alters behavior.

### Exercise 21 — Validation Error Codes

`validate` returns `Failure(Issue("lines[0].quantity","invalid"))`. Should the same issue represent a database timeout?

**Solution:** No. Invalid quantity is an **input validation error**; a database timeout is an **infrastructure failure** with different retry/circuit-breaker semantics. Use a separate error type or channel, never masking timeouts as invalid user input.

### Exercise 22 — Rates and Rounding

Subtotal = 2500, discount 1000 bps, tax 800 bps **on net**. Compute total.

**Solution:**

~~~text
discount = HALF_UP(2500 × 1000 / 10000) = 250
net = 2500 - 250 = 2250
tax = HALF_UP(2250 × 800 / 10000) = 180
total = 2250 + 180 = 2430
~~~

This is an illustrative rule, not the default tax law of every jurisdiction.

### Exercise 23 — `HALF_UP` at Exactly One Half

Subtotal 1 unit, discount 5000 bps, tax 800 bps on net. What is the result?

**Solution:** Discount = `HALF_UP(0.5)` = 1; net = 0; tax = 0; total = 0. An integer-truncating implementation would produce discount 0 and fail the test.

### Exercise 24 — List Order and Totals

Two `RawOrder`s have the same two valid lines in reversed order. Are their entire `Receipt.equals` guaranteed equal?

**Solution:** No, because `Receipt.lines` preserves encounter order. However, `subtotal`, `discount`, `net`, `tax`, and `total` must match under `BigInteger` and the current policy. Correct tests check **permutation invariance on totals**, not whole-list equality.

### Exercise 25 — Rubric Scoring with a Blocker

A design scores 24/27, yet caching solely by `documentId` serves admin reports to viewers. Should it pass?

**Solution:** No. Data leakage is a **security blocker** that cannot be offset by total points. Include permission/policy context in cache keys or enforce verified authorization, then add cross-tenant/cross-role tests.

### Exercise 26 — Evaluating Boundedness

The validator enforces a 100-line limit **after** copying the entire raw List. Does this defend against a 10-million-line request?

**Solution:** Not yet. Copying and parsing can exhaust memory/CPU before `checkLimit` runs. Enforce size limits at the HTTP/decoder boundary before allocating large snapshots or copies; keep `checkLimit` in the core as an additional domain invariant guard.

### Exercise 27 — Snapshots and Concurrency

A writer updates `sku` and `quantity` on the same object in two separate operations while a reader constructs a snapshot record. Is the snapshot guaranteed concurrently consistent?

**Solution:** No. The snapshot record may combine fields from two different points in time. Perform updates and snapshots under a shared lock, immutable publication, or transaction/versioning protocol.

### Exercise 28 — Pure Core and Idempotent Shell

Pure `quote` returns the same `Receipt`, while `handle` calls `audit.accept` and sends email. Can we memoize `handle` directly?

**Solution:** Not indiscriminately. Caching `handle` can drop or alter I/O execution counts. Consider memoizing only pure value computations with complete keys; use transactions, outboxes, and idempotency in the shell for audits and emails.

### Exercise 29 — `BigInteger` and Resources

A `BigInteger` multiplication produces an exact mathematical result, yet inputs have millions of digits. Does the design satisfy every notion of totality?

**Solution:** Not necessarily. Domain arithmetic may be defined, yet the system needs **bounds on input size, CPU, heap, and deadlines**. Resource boundedness is an independent operational criterion.

### Exercise 30 — Proposing a Three-Axis Refactor

A `process(request)` method reads live config, parses quantity with `parseInt`, sorts the caller's List, sums with `long`, and writes to DB. Name the three highest-priority changes.

**Suggested solution:**

1. **Totality:** add `validate(request) -> Result<ValidOrder>` with typed field errors and input bounds.
2. **Purity:** snapshot prices/config/policy in the shell, use immutable value objects, avoid mutating caller lists in the core, and compute with contracted arithmetic (`BigInteger` or checked `long`).
3. **Composition:** chain `validate.flatMap(checkRules).map(quote)`, then have a **separate** shell run DB/audit/response under appropriate transactions and idempotency.

Prioritize tests for errors, reconciliation, input immutability, and I/O boundaries **before** optimizing code brevity or parallelizing.

## 25. Checklist for Evaluating Totality, Purity, and Composability

### 25.1. Totality and Error Model

1. **Is the input domain specified precisely?** Null, empty, missing, invalid, oversized inputs?
2. **Are preconditions hidden in comments instead of types or validation?**
3. **Does every value in the promised domain map to a defined result branch?**
4. **Are expected business errors modeled as values or appropriate error types?**
5. **Are validation errors distinguished from infrastructure failures and programmer bugs?**
6. **Are overflow, division by zero, out-of-bounds indices, and out-of-range parses handled?**
7. **Are nulls checked across nested collections, elements, and fields per policy?**
8. **Does every `Failure` carry at least one meaningful `Issue`?**
9. **Does independent validation return all errors when users need to fix multiple fields?**
10. **Are termination, recursion depth, input size, and resource bounds specified?**

### 25.2. Purity and Ownership

11. **Does the output depend solely on listed inputs?**
12. **Does it read clocks, randomness, global config, live DB, or shared mutable state?**
13. **Does it mutate any object owned by the caller?**
14. **Do any mutable references escape from outputs, DTOs, or caches?**
15. **Do records contain mutable `List`, `Map`, arrays, or child objects?**
16. **Is defensive copying deep enough for domain invariants?**
17. **Are snapshots consistent under concurrent writers?**
18. **Does the core write to stdout, logs, metrics, audit, email, or network?**
19. **Are business decisions separated from I/O execution?**
20. **Do identical snapshot inputs yield equal values and identical error branches?**

### 25.3. Composition and Laws

21. **Does the output type of each step match both the type and *domain meaning* of the next?**
22. **Is unnecessary `Result<Result<T>>` nesting avoided via `flatMap`?**
23. **Is `map` reserved for pure value steps and `flatMap` for context-returning steps?**
24. **Is it clear where fail-fast vs. accumulating validation applies?**
25. **Are callbacks pure and defined over valid input domains?**
26. **Have identity, composition, and associativity laws been tested on both success and failure?**
27. **Can hidden errors or state change results when regrouping steps?**
28. **Does `reduce` have identity/associativity aligned with Java arithmetic and data ordering?**
29. **Are type matches confused with permission to reorder business steps?**
30. **Is the API easy to use and test without constructing arrays of fake I/O?**

### 25.4. Evidence, Resources, and Risks

31. **Is there at least one expected result calculated independently of the implementation?**
32. **Are boundary errors, nulls, overflows, and rounding rules tested?**
33. **Are domain-appropriate property-based/metamorphic tests present?**
34. **Are source non-mutation and output immutability tested under source mutation?**
35. **Are shell tests using fakes/audit counters paired with boundary integration tests?**
36. **If memoizing, are cache dependencies, identity, TTL, and memory bounds checked?**
37. **Are SLAs, timeouts, heap bounds, and input-size limits enforced for public requests?**
38. **Are untested or unproven aspects explicitly documented?**
39. **Are there any security, monetary, data, or compliance blockers?**
40. **Is there a measurement plan before trading clarity or invariants for speed?**

Even an “all checked” list requires reviewers to inspect **actual evidence**. If tests only compare an object to itself or call the production function to generate expected results, checkmarks prove nothing.

## 26. Review Report and Refactor Decision Template

When evaluating a new method or refactor PR, record concisely:

~~~text
Review target:
  Function / API / boundary: __________________
  Input domain and validated data: ____________
  Observable effects: __________________________
  Output type and error model: ___________________

TOTALITY:
  Cases covered: _______________________________
  Missing/invalid/overflow handling: ___________
  Termination/resource assumptions: ____________
  Score T1/T2/T3: _ / _ / _

PURITY:
  Hidden dependencies: _________________________
  Mutation/alias paths: ________________________
  Boundary I/O: ________________________________
  Score P1/P2/P3: _ / _ / _

COMPOSABILITY:
  Function signatures: _________________________
  Failure propagation: _________________________
  Laws/test evidence: __________________________
  Score C1/C2/C3: _ / _ / _

BLOCKERS (cannot be offset by score):
  _____________________________________________

Evidence:
  Example tests: _______________________________
  Boundary tests: ______________________________
  Property/mutation tests: _____________________

Decision:
  [ ] Accept within stated domain
  [ ] Refactor with specified acceptance tests
  [ ] Block pending critical invariant

Owner / follow-up:
  _____________________________________________
~~~

### 26.1. Abbreviated Sample Report

~~~text
API: evaluate(RawOrder, Policy)

Domain:
  Raw payload (nullable fields), validated Policy.

Totality:
  Typed failures for null, blank, malformed quantity/price.
  Missing request byte limit at decoder.

Purity:
  validate/checkLimit/quote compute on snapshot values.
  Audit in handle; no DB calls inside quote.

Composability:
  validate : RawOrder -> Result<Order>
  checkLimit : Order -> Result<Order>
  quote : (Order,Policy) -> Receipt
  flatMap -> map, no nested Result.

Blockers before production:
  Add payload size/timeout guards and verify snapshots
  come from a single consistent price-source revision.

Recommendation:
  Keep core, add boundary tests and resource policies.
~~~

Review notes should attach a **reproducible test case** to each blocker, naming open risks and owners. You do not need every method to score 3/3 on every criterion; the goal is **reasoned, scoped, evidence-backed engineering decisions**.

### 26.2. When Is an Impure Function Acceptable?

When it has an **explicit effect responsibility**: reading files, making HTTP calls, writing databases, emitting audits, or managing transactions. Reviews should check:

- Can the effect be faked or controlled in tests?
- Are timeouts, retries, idempotency, and error handling defined?
- Are pure decision rules extracted into reusable functions?
- Does mutable state leak into the core or other callers?

The goal is not labeling “impure = bad”, but **keeping effects out of functions meant purely for calculation**.

### 26.3. When Is a Partial Function Acceptable?

`head(NonEmptyList<T>) -> T` can be total over the narrowed type even though taking the first element is **partial** on general `List<T>`. An internal parser may throw on an invariant broken **by a programmer bug**, rather than pushing every bug into `Result`. This is acceptable when **domains and preconditions are enforced by program structure**, not wishful thinking.

### 26.4. When Does an API Compose Poorly?

If every step forces callers to:

~~~text
try/catch N exception types
check for null
cast Object
read global config
restore state after mutation
~~~

then even if individual functions are small, the overall pipeline is hard to reason about. Refactoring toward meaningful types, typed errors, clear snapshots, and explicit effect boundaries yields far more benefit than splitting methods across files.

## 27. Summary: Evaluate by Contract and Evidence

Good Functional Programming design is not measured by lambda counts, `stream()` calls, or avoiding loops. It is defined by **the promises callers can rely on**:

~~~text
               INPUT DATA
                    |
                    v
             DEFINED DOMAIN
               (TOTALITY)
            success or error
                    |
                    v
           PURE TRANSFORMATION
         same input -> same value
           no hidden side effects
                    |
                    v
            TYPED COMPOSITION
         map / flatMap / validation
         errors follow exact rules
                    |
                    v
            IMMUTABLE OUTCOME
                    |
                    v
             IMPERATIVE SHELL
          I/O, transactions, audit
~~~

**Totality** requires stating the domain and handling all valid and invalid branches; it does not automatically guarantee infinite resources or zero runtime failures. **Purity** requires no hidden state dependencies or external mutations beyond the contract; isolated local mutation can be a valid implementation detail. **Composability** requires matching domain types, business ordering, error semantics, and `map`/`flatMap` laws — not merely compiling.

Once all three axes are clear, you can score rubrics, write unit/property tests, construct counterexamples, identify blockers, and prioritize refactors by risk. The `DesignEvaluationDemo` case study demonstrates this approach: **accumulating validation**, **fail-fast dependent rules**, **quoting over immutable value objects**, and **auditing isolated in the shell**.

**Practical rule:** review every function with three questions — **“Does it cover its domain?”, “Does it change anything besides its return value?”, “Does it compose safely with the next step?”** — then demand **evidence from types, invariants, and tests**, while documenting resource and I/O limits. That is the foundation for building **more accurate, maintainable, and reason-friendly software with Functional Programming**.
