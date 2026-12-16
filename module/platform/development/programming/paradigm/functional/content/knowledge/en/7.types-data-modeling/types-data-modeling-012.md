# Explicit Data Modeling Instead of Nulls, Error Codes, and Sentinel Values

## 1. A Small Design Flaw Can Spread Across the Entire System

A product-lookup API is often written very quickly:

```java
Product findProduct(String sku) {
    // Return null if not found.
    return null;
}
```

In another service, a developer might use an integer:

```java
int lookupPrice(String sku) {
    // -1 means not found.
    return -1;
}
```

And somewhere else returns a string:

```java
String getCustomerName(String id) {
    // Does "" mean missing name or no customer?
    return "";
}
```

All three approaches share a common problem: **the return value is used to encode a state different from its actual meaning**. To interpret `null`, `-1`, or an empty string, the caller must remember a convention outside the type. Such conventions are not always checked by the compiler.

As business logic grows more complex, questions emerge:

- Does `null` mean **not found**, **not yet loaded**, **access denied**, or **system failure**?
- Is `-1` a valid value for an **adjustment/refund amount**?
- Is an empty string data that the user genuinely entered, or a sentinel?
- Does a `0` value represent **zero stock on hand**, **unknown stock**, or **not yet calculated**?
- If an operation fails, how does the caller receive a **typed reason** to act on?
- If a client forgets to check the sentinel and multiplies, sums, or saves it to the DB, where does the program break?

This lesson shows how to bring those cases into an **explicit data model**: using meaningful types, `Optional` for presence/absence, `Result`/sum types for success or error, and specialized types when there are more than two outcomes.

This lesson belongs to the **Types and Data Modeling** chapter of the **FUNCTIONAL_PROGRAMMING** module. The overall goal of the module is functional thinking through pure functions, immutable data, higher-order functions, composition, recursion, and lazy evaluation; reasoning about side effects, Functor/Monad, and the trade-offs of bringing functional style into software design.

All main code is written for **Java 17**, using `record`, `sealed interface`, `Optional`, `Function`, and JUnit 5 tests. Java 17 does not have a built-in `Result<T,E>` in the JDK; we define a small variant ourselves to study type contracts.

### Learning Objectives

After this lesson, you will be able to:

1. Recognize nulls, sentinels, error codes, and the conditions that turn them into dangerous *implicit protocols*.
2. Distinguish **normal absence**, **invalid input**, **business error**, **infrastructure failure**, and **not-yet-loaded state**.
3. Choose properly among `Optional<T>`, `Result<T,E>`, multi-branch sum types, exceptions, and empty collections.
4. Turn invalid cases into **clearly named types or variants**.
5. Write sum types using `sealed interface` and `record` without requiring Java preview features.
6. Design factories/constructors that preserve data invariants.
7. Chain fallible transformations with `map`/`flatMap` without losing error codes.
8. Understand why `Optional.empty()` does not always mean an error.
9. Distinguish **field omitted**, **field sent as null**, and **field with value** in PATCH requests.
10. Design migrations from legacy APIs without introducing unintended behavioral regressions.
11. Test success paths, missing data, typed errors, overflow, and aliasing.
12. Evaluate when an explicit model adds more value than simple conventions in local code.

## 2. Classify the Facts Before Choosing a Type

A missing value is not always wrong. A failed operation cannot always be handled as "no result".

| Situation | Business meaning | Representation to consider |
| --- | --- | --- |
| User has not added a nickname | Normal missing information | `Optional<String>` |
| SKU lookup finds no record | Search has no result | `Optional<Product>` |
| Quantity string `"abc"` | Invalid input | `Result<Quantity,ParseError>` |
| Order lacks sufficient stock | Request rejected | `Result<Quote,StockError>` |
| DB temporarily unreachable | Infrastructure failure | Typed failure / boundary exception |
| UI has never fetched the data | "Not loaded" lifecycle state | Sum type `NotLoaded/Loading/Loaded/Failed` |
| JSON field omitted in PATCH | Caller does not want to change field | `Keep` variant |
| JSON field explicitly `null` in PATCH | May be a command to clear field | `Clear` variant |
| JSON field contains a string | Command to set a new value | `SetValue` variant |
| Actual stock is genuinely 0 | Valid meaningful value | `Quantity(0)` or `int 0` |
| Search list has 0 items | Valid empty result | Empty list, if no error occurred |

**Principle:** choose types according to **the number of meaningful cases** and **what information must be preserved**, not merely because an API looks shorter.

### 2.1. The Same Physical State Can Carry Different Meanings

A DB query returning 0 rows may be:

- `Optional.empty()` if a user looks up an item that does not exist.
- `Err(NotFound)` if placing an order must reference an existing item.
- `List.of()` if listing items matching a filter finds nothing.
- `Err(Forbidden)` if policy requires hiding certain resources, depending on the security model.

The difference lies in the **operation contract**, not merely in the SQL output.

## 3. Why Is `null` Tempting Yet Hard to Reason About?

Java lets any ordinary reference variable hold `null`:

```java
String name = null;
Product product = null;
Optional<Product> optional = null;
```

A parameter:

```java
static String normalize(String value) {
    return value.strip();
}
```

is declared as type `String`, yet callers can still pass null. At `strip()`, the program throws `NullPointerException`.

### 3.1. `null` Gives No Reason

```java
Product product = findProduct(sku);
if (product == null) {
    // Not found?
    // Unauthorized?
    // Not loaded yet?
    // Infrastructure failure?
}
```

Nothing inside the **null value** helps distinguish those four reasons. Callers must rely on conventions outside the type system.

### 3.2. Null Checks Easily Spread Across Layers

```java
if (customer != null) {
    Address address = customer.address();

    if (address != null) {
        String city = address.city();

        if (city != null) {
            // ...
        }
    }
}
```

A chain of checks can be a sign that data **has not been normalized at the boundary**. Still, be careful: not every null check is bad. At JSON, JDBC, or legacy API boundaries, **detecting null** is necessary; the goal is to **keep sentinel values from propagating deeper** without domain meaning.

### 3.3. `null` Differs From an Empty Object

`List.of()` is a valid List with 0 elements. `Optional.empty()` is a valid Optional object representing "absent". `null` is neither a List instance nor an Optional instance.

If a method returns a List, the API should clarify: is **no results found** an empty List, while **unable to perform the search** is an error? Those two must not be encoded together as null.

## 4. Sentinel Values Are an Implicit Protocol

```java
int indexOfCode(String code) {
    // -1 if it does not exist.
    return -1;
}
```

A `-1` convention is sometimes completely legitimate when clearly specified. Even JDK `String.indexOf` uses `-1` to indicate not found. Trouble begins when a sentinel:

- Is a value that could be interpreted as valid data.
- Is absent from the type signature.
- Flows through multiple transformations unchecked.
- Gets conflated with other status conditions.
- Has inconsistent meanings across APIs.

Example:

```java
long price = lookupPrice(sku); // -1 on error.

long total = price * quantity;

// -1 gets multiplied like a real monetary amount.
```

### 4.1. A Table of Ambiguous Sentinels

| Sentinel | Assigned meaning | Risk |
| --- | --- | --- |
| `-1` | Not found | May be valid data in signed numeric domains |
| `0` | Unknown/none | 0 may be a valid measurement or count |
| `""` | Not provided | Empty string may be a valid user answer |
| `null` | Missing/unloadable | Carries no reason |
| `Integer.MIN_VALUE` | Error | Easily leaks into arithmetic/comparisons |
| `Double.NaN` | No number | NaN also carries IEEE 754 arithmetic meanings |
| `"UNKNOWN"` | Unknown | May collide with real user input |
| `false` | Failure | Does not separate errors, rejections, skips |

Not every sentinel is wrong: in a very narrow API, position `-1` can be a long-standing, clear, convenient convention. However, when failure has multiple branches or results pass through many layers, **explicit modeling is usually safer**.

### 4.2. `NaN` Can Be Arithmetic Data, Not Always an Error

In floating-point arithmetic, `Double.NaN` arises from operations such as `0.0 / 0.0`. Using it to mean "no result" makes it hard for callers to distinguish **missing data** from **an undefined mathematical result**. Furthermore, NaN follows comparison rules different from ordinary numbers.

If the domain needs to represent a missing measurement, consider `OptionalDouble` or a sum type separating `Measured`, `NotMeasured`, and `Failed`; reserve NaN for arithmetic semantics if it truly belongs in the domain.

## 5. Returning Error Codes Encodes Status Differently From Business Values

A C-style API may have a signature like:

```java
int readConfig(String key) {
    // 0: OK; 1: missing; 2: forbidden; 3: network
    return 0;
}
```

If the real value is also an int, the caller needs **another out-parameter** or global state to retrieve the data.

```text
int code = readConfig(key)
int value = getLastValue()
```

These two calls can get out of sync under concurrency; even with thread-local implementations, coupling remains awkward.

### 5.1. Typed Error Codes Are a Step Forward

```java
enum ReadStatus {
    OK, NOT_FOUND, FORBIDDEN, UNAVAILABLE
}
```

An enum prevents mixing up raw integers 1 and 2, yet if the method returns only `ReadStatus`, the payload must still be returned somewhere else.

### 5.2. A Combined Result Holding Both Status and Payload

```text
ReadResult<T> =
    Success(T)
  | NotFound
  | Forbidden
  | Unavailable
```

A single result object carries both status and payload. Each case can hold whatever data it needs, without out-parameters or sentinels.

**This is the shift from an implicit protocol to an explicit data contract.**

## 6. Algebraic Thinking: When Data Has Multiple States, Use Sum Types

A value may be present or absent:

```text
Maybe<A> = None | Some(A)
```

A computation may succeed or fail:

```text
Result<A,E> = Ok(A) | Err(E)
```

A UI data fetch may be in four phases:

```text
RemoteData<A,E> =
    NotAsked
  | Loading
  | Loaded(A)
  | Failed(E)
```

The word **"or"** signals that these are **sum types**. In Java 17, we can express them using a `sealed interface` with each case represented as a `record`.

### 6.1. Cardinality Reveals Redundant States

A model:

```java
record ApiReply(
    boolean success,
    String value,
    String error
) {}
```

permits nonsensical combinations:

- `success=true` while `error` also has a value.
- `success=false` while `value` also has a value.
- `success=true` while `value=null`.
- `success=false` and `error=null`.

`Result<Value,Error>` cuts out those invalid combinations by allowing **only one of the two branches to carry its corresponding payload**.

### 6.2. Why Is a Single `record` Insufficient?

`record ApiReply(boolean success, String value, String error)` is a **product type**: it holds all three components simultaneously. When business rules allow only one of two states at a time, a product type with two nullable fields is usually an imprecise representation. Sum types and constructor checks help prevent invalid representations upfront.

## 7. Distinguish Four Meanings of "No Result"

A lookup may yield no value for several reasons:

- **Normal absence:** not having a result is permitted, e.g., a user has not set a nickname.
- **Invalid input:** cannot process because input is malformed, e.g., SKU contains disallowed characters.
- **Business rejection:** input may be valid yet policy rejects it, e.g., insufficient stock.
- **Operational failure:** an external dependency failed, e.g., DB connection timeout.

Collapsing all four into `Optional.empty()` discards information: callers cannot tell whether to ask the user to re-enter input, display "not found", report insufficient stock, or retry later.

### 7.1. Asking the Right Question

Ask: **"Do callers need to take different actions among these cases?"**

If yes, put the distinction into the types. If not, and the contract truly only needs "present or absent", `Optional` may suffice.

### 7.2. Must System Errors Always Become Result?

No. An I/O service may throw checked exceptions, return a failed `CompletableFuture`, or return a typed result. The choice depends on API boundaries, frameworks, retry/transaction semantics, and project conventions. However, **never turn a connection failure into `Optional.empty()`** and mislead callers into thinking "no data exists".

## 8. `Optional<T>`: Representing "Present or Absent" in Java 17

```java
import java.util.Optional;

static Optional<String> nicknameOf(String userId) {
    if ("u-1".equals(userId)) {
        return Optional.of("Lan");
    }

    return Optional.empty();
}
```

Caller:

```java
Optional<String> nickname =
    nicknameOf("u-2");

String text = nickname.orElse("(none yet)");
```

`Optional.empty()` is an **intentional absent branch**, unlike a method returning `null`.

### 8.1. Three Ways to Construct Optional

```java
Optional<String> present =
    Optional.of("A");

Optional<String> absent =
    Optional.empty();

Optional<String> nullable =
    Optional.ofNullable(externalValue);
```

`Optional.of(null)` throws `NullPointerException`. `Optional.ofNullable(null)` returns empty.

### 8.2. Do Not Return `null` Instead of `Optional.empty()`

```java
static Optional<String> bad() {
    return null; // Compiles, breaks contract.
}
```

Java 17 does not enforce non-null reference types globally. Therefore, even `Optional<T>` requires API discipline: **methods returning Optional must return a non-null Optional instance**.

### 8.3. `Optional` Carries No Cause Code

`Optional.empty()` does not distinguish "user has no nickname" from "DB timeout". When distinction is needed, use a multi-branch type or wrap `Optional` inside a `Result`.

## 9. `Optional.map` and `flatMap`: Preserving Absence Semantics

Given:

```java
Optional<String> maybeName =
    Optional.of(" Lan ");

Optional<Integer> length =
    maybeName.map(String::strip)
        .map(String::length);
```

If the input is empty, the mapper is not invoked. If present, the mapper transforms the value inside `Optional`.

### 9.1. `map` When the Mapper Returns null

`Optional.map` uses nullable-to-Optional semantics, so if the mapper returns `null`, the result of `map` is empty rather than `Optional.of(null)`.

```java
Optional<String> result =
    Optional.of("A").map(x -> null);

assert result.isEmpty();
```

This can be convenient when null explicitly means "absent", yet it can also **hide programming bugs** if the mapper was never supposed to return null.

### 9.2. `flatMap` When the Callback Already Returns Optional

```java
static Optional<String> managerOf(String employee) {
    return "Lan".equals(employee)
        ? Optional.of("Minh")
        : Optional.empty();
}

Optional<String> manager =
    maybeName
        .map(String::strip)
        .flatMap(name -> managerOf(name));
```

This snippet assumes `managerOf` is declared in the same class containing the code. `flatMap` avoids producing `Optional<Optional<String>>`.

### 9.3. `flatMap` Requires the Mapper to Return a Non-Null Optional

Unlike `map`, a mapper passed to `Optional.flatMap` must return a valid Optional; returning `null` causes `flatMap` to throw `NullPointerException`. This helps catch certain callback contract violations.

## 10. `orElse` and `orElseGet` Differ in Evaluation Timing

```java
String display = maybe.orElse(
    expensiveFallback()
);
```

The argument to `orElse` is evaluated **before the method is called**, even when `maybe` already holds a value. If the fallback reads a DB, performs I/O, or is expensive, unwanted side effects or work can happen.

```java
String display = maybe.orElseGet(
    () -> expensiveFallback()
);
```

`orElseGet` invokes the `Supplier` **only when the Optional is empty**.

### 10.1. When Should You Use `orElseThrow`?

When a missing value is a **precondition violation** at the current layer:

```java
Product product = maybeProduct.orElseThrow(
    () -> new IllegalStateException(
        "product is required"
    )
);
```

However, if absence is a normal outcome reportable to users, consider converting Optional into a `Result.Err` with a meaningful error rather than throwing unchecked exceptions for routine control flow.

### 10.2. Fallbacks Must Reflect Real Business Policy

```java
int discount = maybeDiscount.orElse(0);
```

`0` is only right if the business rule says **no discount configuration → 0%**. If missing configuration means prices cannot be calculated, using `0` silently **masks a configuration error**.

## 11. Can an Empty Collection Replace Null?

For an API searching **multiple products**:

```java
static List<Product> searchProducts(String keyword) {
    return List.of();
}
```

An empty result expresses **searched successfully, no matching products found**.

Do not write:

```java
// Ambiguous: does null mean "no match"
// or "could not search"?
return null;
```

### 11.1. An Empty Collection Can Be a Meaningful Result

`List.of()` differs from "not searched yet" or "failed to fetch data". When all three are needed:

```text
SearchState =
    NotStarted
  | Succeeded(List<Product>)
  | Failed(SearchError)
```

In `Succeeded(List.of())`, the query **completed** with 0 matches.

### 11.2. Do Not Wrap `Optional<List<T>>` Unconditionally

`Optional<List<Product>>` can express:

- Empty: **no list exists**.
- Present empty List: **a list exists, containing zero items**.

If those two states do not differ in meaning, simply return `List<Product>`. If they truly differ, state the contract clearly and test both cases. Never add an Optional wrapper merely to "guard against null".

## 12. `OptionalInt`, `OptionalLong`, and `OptionalDouble`

The JDK offers primitive variants:

```java
OptionalInt position =
    OptionalInt.of(5);

OptionalInt absent =
    OptionalInt.empty();
```

They avoid boxing `Integer`/`Long`/`Double` into wrapper objects in simple APIs.

### 12.1. `OptionalInt.empty()` Differs From `OptionalInt.of(0)`

```java
OptionalInt zero = OptionalInt.of(0);
OptionalInt none = OptionalInt.empty();

assert zero.isPresent();
assert none.isEmpty();
```

This solves the exact problem that sentinel `0` fails to solve when zero is valid data.

### 12.2. Not All Mapping Methods Share the Same API

`OptionalInt` does not provide the full generic API of `Optional<T>` in Java 17. If transformations returning complex types are needed, you can convert using guarded accessors or dedicated helpers. Do not assume every generic `Optional` method exists verbatim on `OptionalInt`.

### 12.3. Distinct Costs and Benefits

Primitive Optionals avoid some boxing yet are still wrapper types. Use them only when **absence** semantics fit; never use empty to hide multiple distinguishable error codes.

## 13. The Null Object Pattern: When Useful and When Hiding Bugs?

An OOP design sometimes uses a **Null Object**: an implementation that performs no action instead of returning null.

```java
interface AuditSink {
    void record(String event);
}

final class NoOpAuditSink implements AuditSink {
    @Override
    public void record(String event) {
        // Intentional: record nothing.
    }
}
```

If an application has an option to "disable auditing", `NoOpAuditSink` can be a **valid implementation**. Callers need no null checks:

```java
sink.record("order-created");
```

### 13.1. Do Not Use No-Op When Skipping Violates Policy

If auditing is mandatory for financial transactions, returning `NoOpAuditSink` when the logging subsystem breaks **hides a critical failure**. Doing nothing is not a valid identity for every effect contract.

### 13.2. Null Object Differs From Optional

- `Optional<AuditSink>`: dependency may or may not exist.
- `NoOpAuditSink`: an active implementation exists whose policy-approved behavior is not recording.
- `Result<AuditSink,ConfigError>`: configuring the dependency may fail and require a reason.

These are three distinct models, not interchangeable syntax across every problem.

## 14. When Is `Result<T,E>` Needed Instead of `Optional<T>`?

Signature:

```text
parseQuantity : String → Optional<Quantity>
```

answers only:

```text
Is there a Quantity?
Is there no Quantity?
```

If callers need the reason:

```text
parseQuantity :
    String → Result<Quantity, QuantityError>
```

separates:

```text
Ok(Quantity)
Err(Missing)
Err(InvalidFormat)
Err(OutOfRange)
```

### 14.1. Three Questions for Choosing a Type

1. **Is a missing value normal?** If yes, Optional may fit.
2. **Does the caller need the failure reason?** If yes, Result or a multi-branch sum type.
3. **Is the error rare, exceptional, or a programming bug?** If yes, exceptions may fit better than a business result.

### 14.2. `Result` Is Not Standard in JDK 17

Java 17 includes `Optional` but no `java.util.Result<T,E>`. You can define one yourself using `sealed interface` and records, or pick a library aligned with project conventions. Examples in this lesson use a compact implementation to illustrate principles; large systems must weigh API stability, serialization, stack traces, interoperability, and organizational standards.

## 15. Sum Types With `sealed interface` and `record` in Java 17

Start with a minimal result type:

```java
sealed interface Result<T, E>
    permits Ok, Err {
}

record Ok<T, E>(T value)
    implements Result<T, E> {}

record Err<T, E>(E error)
    implements Result<T, E> {}
```

We just defined:

```text
Result<T,E> = Ok(T) | Err(E)
```

A `Result` instance belongs to the success branch **or** the error branch, instead of a record holding `success`, `value`, and `error` that could contradict one another.

### 15.1. Checking for Null in Constructors

```java
record Ok<T, E>(T value)
    implements Result<T, E> {

    Ok {
        Objects.requireNonNull(value, "value");
    }
}

record Err<T, E>(E error)
    implements Result<T, E> {

    Err {
        Objects.requireNonNull(error, "error");
    }
}
```

Here both branches require non-null payloads. If a domain permits **success without a payload**, use an explicit `Unit`/`Done` value, never `Ok(null)`.

### 15.2. Why Does `sealed` Matter?

`sealed` restricts direct implementations of `Result` according to the declaration, helping designers keep the published set of branches explicit. Records are `final`, preventing unexpected further subclassing.

**Limitation:** Java 17 does not have pattern-matching `switch` on sealed types in default non-preview mode; when handling all branches without preview features enabled, use a `fold` method, visitor, or `instanceof` with explicit checks.

## 16. Modeling Errors With Enums vs Types With Payloads?

A small error type:

```java
enum ParseError {
    MISSING,
    INVALID_FORMAT,
    OUT_OF_RANGE
}
```

Advantages: concise, easy to compare, easy to map to UI codes, no extra classes.

When errors need data:

```java
sealed interface ParseIssue
    permits Missing, InvalidFormat, OutOfRange {
}

record Missing()
    implements ParseIssue {}

record InvalidFormat(String expectedSyntax)
    implements ParseIssue {}

record OutOfRange(int minimum, int maximum)
    implements ParseIssue {}
```

Advantage: each case holds payload matching its meaning. For example, `OutOfRange(1,1000)` records the allowed bounds, sparing clients from parsing free-form text messages.

### 16.1. Never Use Exception Messages as Error Codes

Exception messages exist for diagnostics and may change or be localized. Machine clients should not branch via:

```java
if (ex.getMessage().contains("not found")) ...
```

Use **stable error codes**, enums, or typed errors. User-facing text can be rendered from the error code in the UI layer.

### 16.2. Keep Sensitive Data Out of Errors

If modeling `InvalidToken(String token)`, retaining the raw token and logging the `Result` can leak secrets. Typed errors need to distinguish causes, **not necessarily preserve all raw input**.

## 17. Handling Result With `fold`: Callers Must Address Both Branches

An illustrative helper:

```java
<R> R fold(
    Function<E, R> onError,
    Function<T, R> onSuccess
);
```

Usage:

```java
String message = result.fold(
    error -> "ERR:" + error.code(),
    value -> "OK:" + value
);
```

`fold` lets callers **reduce a sum type into a single value R** by explicitly handling every branch.

### 17.1. `fold` Is Not a Hidden Exception

There is no mandatory `throw` in `fold`. If an error is turned into a message, that is a normal outcome. If a caller intentionally wants to translate `Err` into an exception at a boundary, it can do so explicitly.

### 17.2. Avoid Encouraging `get` That Throws Everywhere

If a `Result` type exposes `getOrThrow`, callers can repeatedly turn typed errors into vague exceptions and forfeit the benefits of the model. Prefer `fold`, `map`, `flatMap`, or consistent pattern handling; convert to exceptions only at boundaries whose contracts genuinely require it.

## 18. `map` on Result: Transform Success While Preserving Errors

Given:

```text
Result<A,E>
f : A → B
```

we want:

```text
map(f) : Result<A,E> → Result<B,E>
```

Rules:

```text
Ok(a).map(f)  = Ok(f(a))
Err(e).map(f) = Err(e)
```

Example:

```java
Result<Quantity, ParseError> parsed = ...;

Result<Integer, ParseError> doubled =
    parsed.map(quantity ->
        quantity.value() * 2
    );
```

If `parsed` is `Err`, the mapper is not called. This creates transformation pipelines **without repeating the same `if-error` branch** at every step.

### 18.1. Do Not Treat Result as Catching Every Fault

If `f(a)` throws an unchecked exception or returns null in an implementation forbidding nulls, `map` does not automatically "swallow" that exception into `Err` unless the API explicitly defines that behavior. Typed error results should represent **declared expected failures**, not promise to catch every JVM failure.

### 18.2. Functor Laws Require Preconditions

For pure, non-null-returning, in-domain mappers:

```text
result.map(identity) = result

result.map(f).map(g)
    = result.map(f.andThen(g))
```

This serves to verify `map`'s implementation rather than replacing tests of domain **error policies**.

## 19. `flatMap`: Chaining Fallible Steps Without Nested Results

Given:

```text
parseQuantity:
    String → Result<Quantity, ParseError>

validateStock:
    Quantity → Result<ReservedQuantity, ParseError>
```

If using `map`:

```text
parseQuantity(raw)
    .map(validateStock)
```

we get a nested type:

```text
Result<Result<ReservedQuantity,ParseError>,ParseError>
```

Using `flatMap`, we get:

```text
Result<ReservedQuantity,ParseError>
```

Rules:

```text
Ok(a).flatMap(f)  = f(a)
Err(e).flatMap(f) = Err(e)
```

### 19.1. Errors Should Propagate Like Data

```java
Result<Quantity, Error> parsed =
    parseQuantity(raw);

Result<Quote, Error> quote =
    parsed.flatMap(quantity ->
        calculateQuote(quantity)
    );
```

If parsing fails, `calculateQuote` does not run. This is especially useful for separating **raw input validation** from **pure calculations over validated data**.

### 19.2. What If Steps Have Different Error Types?

You can:

- Convert them into a meaningful **shared error sum type**.
- Map each step's error into a workflow-level error.
- Design a higher-level abstraction supporting distinct error variants.

Never use unchecked casts between `ErrorA` and `ErrorB` to appease types and discard information.

## 20. Fail-Fast vs Error Accumulation Are Different Contracts

Standard `flatMap` is **fail-fast**: after the first `Err`, subsequent steps do not run. This fits when the next step depends on the previous step's success value.

Example:

```text
parse quantity
     │ Ok(quantity)
     ▼
check inventory
     │ Ok(reserved)
     ▼
calculate total
```

If parsing fails, checking inventory has no valid `Quantity` to work with.

However, a signup form with email, name, and password has three fields **that can be checked independently**. The caller may want all errors at once:

```text
Validation<Signup, List<FieldError>>
```

An Applicative-style `Validation` type can **accumulate errors** using a combining operation (often list concatenation), rather than stopping at the first error.

### 20.1. Do Not Force Optional to Hide Multiple Errors

`Optional.empty()` has nowhere to store a list of errors. If the problem genuinely requires reporting every invalid field, choose an appropriate result type from the start.

### 20.2. An Error Can Carry Both Code and Data

`FieldError("email",INVALID_FORMAT)` preserves **field** and **reason**; that value can be aggregated, grouped, rendered, and tested as immutable data.

## 21. Expected Failures Differ From Programming Exceptions

Parsing user input:

```text
parseSku("???") → Err(InvalidSku)
```

is an **expected failure**, typically not needing exceptions for normal control flow.

In contrast:

```java
Objects.requireNonNull(
    internalConfig, "internalConfig"
);
```

may use `NullPointerException` to signal an internal caller violating a contract. For invariants that must never fail in verified code, exceptions are sometimes clearer than threading `Result` everywhere.

### 21.1. When Should You Throw Exceptions?

Consider exceptions when:

- It is a programming error / internal invariant violation.
- An API/JDK/framework uses exceptions as its standard contract.
- The caller has no normal business recovery branch.
- An infrastructure failure belongs in a centralized error-handling layer.

Consider typed `Result` when:

- Failure is a normal business branch.
- Callers need error codes or payloads.
- Computations compose purely.
- Unit tests need to exercise every failure state directly.

There is no rule saying "all exceptions are bad". The goal is **never disguising ordinary errors as ambiguous sentinel values**.

## 22. Why Can `Boolean` Also Be a Hidden Sentinel?

```java
boolean submit(Order order) {
    // true: succeeded
    // false: ???
}
```

`false` could mean:

- Invalid order.
- Insufficient stock.
- Unauthenticated user.
- Already submitted previously (idempotency).
- Temporary DB failure.

When the caller needs to know what action to take next, `Boolean` carries too little information.

### 22.1. An Intentional Result Type

```text
SubmissionResult =
    Accepted(SubmissionId)
  | Rejected(Reason)
  | AlreadySubmitted(SubmissionId)
```

This distinguishes **fresh acceptance**, **recognized duplicate submission**, and **rejection** without forcing callers to guess from true/false.

### 22.2. When Is Boolean the Right Choice?

A predicate like `isAdult(Person)` or `containsSku(Sku)` that truly answers yes/no and needs no reason should absolutely return `boolean`. Do not wrap every check into `Result<Boolean,Error>` unnecessarily.

## 23. Distinguish "Not Found" From "Not Permitted to View"

An API:

```text
loadDocument(id, user)
```

may need cases:

```text
Found(Document)
NotFound
Forbidden
Unavailable
```

Yet in some systems, returning different external errors for `Forbidden` and `NotFound` can leak whether a resource exists. Security policy may **intentionally merge the two when returning HTTP responses to external callers**, while internal logs preserve the authorization distinction.

**Explicit error modeling does not mean exposing every internal cause to every user.**

### 23.1. Layers Can Have Different Error Models

```text
Internal:
    DocumentError.NotFound
    DocumentError.Forbidden
    DocumentError.BackendTimeout

External HTTP:
    404 (by policy)
    503
```

Mapping from internal error types to public responses must respect authorization, privacy, and API stability requirements.

## 24. Not-Yet-Loaded and Load-Failed Are Not Optional.empty()

A UI application has:

```java
Optional<List<Product>> products;
```

Yet the UI needs to distinguish:

- Not requested yet.
- Currently loading.
- Finished loading (possibly an empty list).
- Failed to load.

Use a sum type:

```java
sealed interface LoadState<T>
    permits NotRequested, Loading,
            Loaded, LoadFailed {
}

record NotRequested<T>()
    implements LoadState<T> {}

record Loading<T>()
    implements LoadState<T> {}

record Loaded<T>(T value)
    implements LoadState<T> {}

record LoadFailed<T>(String reason)
    implements LoadState<T> {}
```

With constructor checks, each branch represents exactly one state.

### 24.1. An Empty List Is a Valid Success

`Loaded<>(List.of())` means "loaded, zero items". It differs from `NotRequested`, `Loading`, and `LoadFailed`.

### 24.2. Typed Codes Instead of Free-Form Messages

In production, `LoadFailed(String reason)` can be replaced with `LoadFailed(LoadError error)` having codes `TIMEOUT`, `FORBIDDEN`, `NETWORK`. Use messages for display, not string parsing for control flow.

## 25. API PATCH State: Omitted Field vs Null Field Differ

Suppose an update request changes a nickname. Three meanings:

1. **Field omitted:** keep the existing nickname.
2. **`"nickname": null` sent:** clear the nickname.
3. **`"nickname": "Lan"` sent:** set a new nickname.

`Optional<String>` has only two states (present/empty), so **it cannot preserve all three meanings** if deserialization has already collapsed presence vs omission.

### 25.1. A Three-Branch Sum Type

```java
sealed interface NicknamePatch
    permits KeepNickname, ClearNickname,
            SetNickname {
}

record KeepNickname()
    implements NicknamePatch {}

record ClearNickname()
    implements NicknamePatch {}

record SetNickname(String value)
    implements NicknamePatch {

    SetNickname {
        Objects.requireNonNull(value, "nickname");

        if (value.isBlank()) {
            throw new IllegalArgumentException(
                "nickname is blank"
            );
        }
    }
}
```

Apply function:

```java
record Profile(
    String id,
    Optional<String> nickname
) {
    Profile {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(
            nickname, "nickname"
        );
    }
}

static Profile applyNickname(
    Profile original,
    NicknamePatch patch
) {
    Objects.requireNonNull(original, "original");
    Objects.requireNonNull(patch, "patch");

    if (patch instanceof KeepNickname) {
        return original;
    }

    if (patch instanceof ClearNickname) {
        return new Profile(
            original.id(), Optional.empty()
        );
    }

    if (patch instanceof SetNickname set) {
        return new Profile(
            original.id(),
            Optional.of(set.value())
        );
    }

    throw new IllegalStateException(
        "unhandled patch"
    );
}
```

Here `Profile` is an immutable snapshot. Updating the nickname returns a **new Profile** rather than mutating the old object.

### 25.2. Read the Protocol Rules Accurately

This example applies only if the API contract defines null as **clear**. Another protocol may declare JSON null to be invalid input. Always check the actual schema/protocol before applying tri-state modeling.

### 25.3. Parsing Must Preserve Field Presence

If the deserializer collapses missing and explicit null into the same Java null, the domain **cannot recover the lost distinction**. Therefore tri-state modeling must start at the HTTP/JSON adapter, not just inside the service layer.

## 26. Name Types to Reflect Domain Meaning, Not Just Mechanics

Compare:

```java
Result<Long, String> result;
```

with:

```java
Result<Quote, QuoteIssue> result;
```

The second communicates:

- The success value is a quote, not an arbitrary long.
- Errors belong to the `QuoteIssue` business states.
- Variants can carry recovery/display payloads.
- Callers do not need to guess currency units, sign semantics, or error formats.

### 26.1. Strong Types for Measurement Units

```java
record PriceCents(long value) {
    PriceCents {
        if (value < 0) {
            throw new IllegalArgumentException(
                "negative price"
            );
        }
    }
}
```

Never use `-1` for "price not found", because `PriceCents` represents valid prices only. **"Price not found"** is modeled externally using `Optional` or `Result`.

### 26.2. Do Not Create Pointless Types for Every Variable

A simple comparison returning `boolean` needs no `Result`. A local addition of two domain-validated `int`s does not always need a wrapper. Use domain types when they eliminate invalid states or clarify a real contract.

## 27. Modeling Input Before Transformation: Raw Values Differ From Domain Values

A string received from HTTP:

```java
String rawSku = request.queryParam("sku");
```

must not immediately be treated as a valid `Sku`. It could be null, blank, have invalid characters, or exceed max length.

Contract:

```text
parseSku :
    String? → Result<Sku, InputIssue>
```

The `?` here is illustrative notation indicating a Java parameter that may receive null; Java 17 has no built-in non-null/nullable type syntax like some other languages.

### 27.1. Constructors as Valid "Entry Gates"

```java
record Sku(String value) {
    Sku {
        Objects.requireNonNull(value, "sku");

        if (!value.matches("[A-Z0-9-]{1,20}")) {
            throw new IllegalArgumentException(
                "bad normalized sku"
            );
        }
    }
}
```

Once a valid `Sku` exists, lookup functions do not need to re-check for empty strings or special characters every time.

### 27.2. Parsing Can Clean Up Data Without Altering Meaning

```java
String normalized =
    raw.strip().toUpperCase(Locale.ROOT);
```

This is sensible if SKUs are specified as **case-insensitive**. If SKUs are actually case-sensitive or whitespace-sensitive, normalizing destroys valid data. Domain specification governs normalization.

## 28. Stopping Sentinels at an Explicit Boundary

A practical architecture:

```text
Legacy / JSON / SQL / External API
              │
              ▼
        Raw representation
  null, "-1", error code, "NA"
              │
              ▼
    Parse & normalize & validate
              │
       ┌──────┴──────┐
       ▼             ▼
   Domain Value   Typed Error
       │             │
       ▼             ▼
   Pure core      Error policy
       │             │
       └──────┬──────┘
              ▼
       Application shell
       UI / HTTP / DB / event
```

The key is **translating once at the boundary**:

- At legacy adapters, accept older representations for compatibility.
- Immediately after the adapter, convert into `Optional`, `Result`, or domain types.
- Never let `-1` or `null` keep circulating as a "signal" between core functions.
- When returning to a legacy API, if compatibility requires it, map back at the **outbound adapter**, without polluting the whole domain model.

### 28.1. Translation Cannot Always Preserve Lost Information

If a legacy system uses `-1` for both "not found" and "permission denied", an adapter **cannot recover the true cause** from that single number. You must obtain additional data or honestly model a generic unknown error and plan a protocol upgrade.

### 28.2. Error Design Requires Versioning

Changing a response from `null` to a new `Result`/HTTP error can break older clients. Plan a migration path, error code documentation, contract tests, and appropriate versioning.

## 29. Questions to Ask Before Choosing Sentinel/Optional/Result

| Question | Impact on type |
| --- | --- |
| Is a missing value considered success? | `Optional<T>` / empty collection |
| Are there multiple distinguishable failure causes? | `Result<T,E>` |
| Can success take multiple distinct forms? | Multi-branch sum type |
| Can a field be missing/null/value? | Tri-state patch |
| Does the value have units or bounds? | Domain wrapper |
| Does an error carry payload data? | Sealed error cases or error record |
| Does the caller need recovery/retries? | Stable error codes, transient failure distinction |
| Are side effects involved? | Boundary handles effects |
| Must legacy API compatibility be preserved? | Adapters, contract tests |
| Are there multiple independent validations? | Error-accumulating validation |
| Is sensitive data involved? | Keep out of error payloads/logs |
| Is data read concurrently? | Immutability and ownership |

## 30. Case Study: Product Lookup, Quoting, and Three Result Layers

Let us design a product quoting API. Inputs:

- `rawSku`: string supplied by HTTP/CLI, possibly null or malformed.
- `quantity`: requested quantity.
- `Catalog`: an immutable product list snapshot.

Outcomes to distinguish:

1. SKU was not provided.
2. SKU contains invalid characters.
3. SKU is valid syntax, yet **no product exists** in the catalog.
4. Invalid quantity.
5. Requested quantity exceeds available stock.
6. Price multiplication overflows.
7. Valid quote.

None of this fits cleanly into `long` with `-1`. Neither should all failures turn into `Optional.empty()`, because different branches demand different actions.

### 30.1. Two Distinct Meaningful Contracts

Lookup by **already-validated SKU**:

```text
find:
    Sku → Optional<Product>
```

Absence is a normal outcome of lookup: the catalog simply does not carry that product.

Quoting a customer request:

```text
quote:
    RawSku × RequestedQuantity
        → Result<Quote, QuoteIssue>
```

When a customer tries to buy a nonexistent SKU, that is a **fulfillment error**: `ProductNotFound`. When the customer requests too many items, that is `InsufficientStock`. These branches cannot safely collapse into null.

### 30.2. Data Flow Diagram

```text
rawSku, quantity
        │
        ├── quantity <= 0 ──> Err(InvalidQuantity)
        │
        ▼
      parseSku
        │
        ├── null/blank ────> Err(MissingSku)
        ├── bad format ────> Err(InvalidSku)
        │
        ▼
      Ok(Sku)
        │
        ▼
    Catalog.find
        │
        ├── Optional.empty ──> Err(ProductNotFound)
        │
        ▼
      Product
        │
        ├── stock too low ──> Err(InsufficientStock)
        │
        ▼
   multiplyExact
        │
        ├── overflow ──────> Err(AmountOverflow)
        │
        ▼
       Ok(Quote)
```

Crucially: **the same physical condition ("product absent")** is modeled via `Optional` at the lookup level, and elevated to a typed error at the quoting operation level. This is contract-faithful translation, not inconsistency.

## 31. Choosing Value Objects Before Writing Algorithms

### 31.1. `Sku`: Normalized and Syntax-Checked String

```java
record Sku(String value) {
    Sku {
        Objects.requireNonNull(value, "sku");

        if (!value.matches("[A-Z0-9-]{1,20}")) {
            throw new IllegalArgumentException(
                "invalid normalized sku"
            );
        }
    }
}
```

Invariants:

- Non-null.
- At most 20 characters.
- Only A–Z, 0–9, and hyphens.
- Already uppercase per sample system convention.

`Sku` does not represent "not found". It represents only a **valid code**.

### 31.2. `Product`: Distinct Meaning for Price and Stock

```java
record Product(
    Sku sku,
    long unitPriceCents,
    int available
) {
    Product {
        Objects.requireNonNull(sku, "sku");

        if (unitPriceCents < 0L) {
            throw new IllegalArgumentException(
                "negative unit price"
            );
        }

        if (available < 0) {
            throw new IllegalArgumentException(
                "negative stock"
            );
        }
    }
}
```

`available == 0` **is valid inventory data**, not a sentinel for "unknown stock". If "inventory not yet synced" is needed, model a separate state instead of sneaking in `-1` without a type contract.

### 31.3. `Quote`: Calculated Output

```java
record Quote(
    Sku sku,
    int quantity,
    long totalCents
) {
    Quote {
        Objects.requireNonNull(sku, "sku");

        if (quantity <= 0 || totalCents < 0L) {
            throw new IllegalArgumentException(
                "invalid quote"
            );
        }
    }
}
```

The sample uses `long` cents, omitting taxes, discounts, and currency. Real systems may need `Money(currency, amount)` or `BigDecimal` with explicit rounding rules. Do not treat an illustrative demo as a complete production billing engine.

## 32. Modeling Errors: Which Cases Need Payloads?

An explicit design:

```text
QuoteIssue =
    MissingSku
  | InvalidSku
  | InvalidQuantity(requested)
  | ProductNotFound(sku)
  | InsufficientStock(available)
  | AmountOverflow
```

Different variants carry different payloads:

- `InvalidQuantity(requested)` lets the UI explain the requested amount.
- `ProductNotFound(sku)` can display the normalized SKU to help the user.
- `InsufficientStock(available)` lets the UI invite the customer to reduce quantity.
- `AmountOverflow` avoids embedding a wrapped-around integer into the error.

### 32.1. Do Not Include Sensitive Data Unnecessarily

In our example, SKUs are not secrets. If error cases involve tokens, passwords, or payment details, keep raw inputs out of record `toString()` output so logs do not leak them.

### 32.2. Stable Codes for Machine Clients

We can provide:

```java
interface ErrorWithCode {
    String code();
}
```

Each error case returns a fixed string code. UIs can render localized text from the code; automated clients never have to parse human prose.

## 33. Complete Java 17 Program — Data and Errors as Values

Save the code below as `ExplicitDataModelDemo.java` in **your own practice project** to compile and run it. This is a **self-contained** example using only standard Java 17, without preview features.

```java
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Function;

public final class ExplicitDataModelDemo {
    private ExplicitDataModelDemo() {}

    // A normalized and valid SKU.
    public record Sku(String value) {
        public Sku {
            Objects.requireNonNull(value, "sku");

            if (!value.matches("[A-Z0-9-]{1,20}")) {
                throw new IllegalArgumentException(
                    "invalid normalized SKU"
                );
            }
        }
    }

    // Price and stock are real data, never -1 sentinels.
    public record Product(
        Sku sku,
        long unitPriceCents,
        int available
    ) {
        public Product {
            Objects.requireNonNull(sku, "sku");

            if (unitPriceCents < 0L || available < 0) {
                throw new IllegalArgumentException(
                    "negative price or stock"
                );
            }
        }
    }

    public record Quote(
        Sku sku,
        int quantity,
        long totalCents
    ) {
        public Quote {
            Objects.requireNonNull(sku, "sku");

            if (quantity <= 0 || totalCents < 0L) {
                throw new IllegalArgumentException(
                    "invalid quote"
                );
            }
        }
    }

    // Business failures modeled as a sum type.
    public sealed interface QuoteIssue
        permits MissingSku, InvalidSku,
                InvalidQuantity, ProductNotFound,
                InsufficientStock, AmountOverflow {

        String code();
    }

    public record MissingSku()
        implements QuoteIssue {

        @Override
        public String code() {
            return "MISSING_SKU";
        }
    }

    public record InvalidSku()
        implements QuoteIssue {

        @Override
        public String code() {
            return "INVALID_SKU";
        }
    }

    public record InvalidQuantity(int requested)
        implements QuoteIssue {

        @Override
        public String code() {
            return "INVALID_QUANTITY";
        }
    }

    public record ProductNotFound(Sku requested)
        implements QuoteIssue {

        public ProductNotFound {
            Objects.requireNonNull(
                requested, "requested"
            );
        }

        @Override
        public String code() {
            return "PRODUCT_NOT_FOUND";
        }
    }

    public record InsufficientStock(int available)
        implements QuoteIssue {

        public InsufficientStock {
            if (available < 0) {
                throw new IllegalArgumentException(
                    "negative stock"
                );
            }
        }

        @Override
        public String code() {
            return "INSUFFICIENT_STOCK";
        }
    }

    public record AmountOverflow()
        implements QuoteIssue {

        @Override
        public String code() {
            return "AMOUNT_OVERFLOW";
        }
    }

    // Result<T,E> = Ok(T) | Err(E).
    public sealed interface Result<T, E>
        permits Ok, Err {

        <R> R fold(
            Function<? super E, ? extends R> onError,
            Function<? super T, ? extends R> onSuccess
        );

        default <U> Result<U, E> map(
            Function<? super T, ? extends U> mapper
        ) {
            Objects.requireNonNull(
                mapper, "mapper"
            );

            return this.<Result<U, E>>fold(
                error -> new Err<U, E>(error),
                value -> new Ok<U, E>(
                    Objects.requireNonNull(
                        mapper.apply(value),
                        "mapped value"
                    )
                )
            );
        }

        default <U> Result<U, E> flatMap(
            Function<? super T,
                     ? extends Result<U, E>> next
        ) {
            Objects.requireNonNull(next, "next");

            return this.<Result<U, E>>fold(
                error -> new Err<U, E>(error),
                value -> Objects.requireNonNull(
                    next.apply(value),
                    "flatMap result"
                )
            );
        }
    }

    public record Ok<T, E>(T value)
        implements Result<T, E> {

        public Ok {
            Objects.requireNonNull(
                value, "ok value"
            );
        }

        @Override
        public <R> R fold(
            Function<? super E, ? extends R> onError,
            Function<? super T, ? extends R> onSuccess
        ) {
            Objects.requireNonNull(
                onError, "onError"
            );
            Objects.requireNonNull(
                onSuccess, "onSuccess"
            );

            return onSuccess.apply(value);
        }
    }

    public record Err<T, E>(E error)
        implements Result<T, E> {

        public Err {
            Objects.requireNonNull(
                error, "error"
            );
        }

        @Override
        public <R> R fold(
            Function<? super E, ? extends R> onError,
            Function<? super T, ? extends R> onSuccess
        ) {
            Objects.requireNonNull(
                onError, "onError"
            );
            Objects.requireNonNull(
                onSuccess, "onSuccess"
            );

            return onError.apply(error);
        }
    }

    // Raw input may be missing or malformed.
    public static Result<Sku, QuoteIssue>
    parseSku(String raw) {
        if (raw == null || raw.isBlank()) {
            return new Err<>(new MissingSku());
        }

        String normalized =
            raw.strip().toUpperCase(Locale.ROOT);

        if (!normalized.matches("[A-Z0-9-]{1,20}")) {
            return new Err<>(new InvalidSku());
        }

        return new Ok<>(
            new Sku(normalized)
        );
    }

    // Catalog snapshot: List and Product are immutable
    // under the components defined here.
    public record Catalog(List<Product> products) {

        public Catalog {
            products = List.copyOf(products);

            long uniqueSkuCount =
                products.stream()
                    .map(Product::sku)
                    .distinct()
                    .count();

            if (uniqueSkuCount != products.size()) {
                throw new IllegalArgumentException(
                    "duplicate SKU"
                );
            }
        }

        // Not found is a normal lookup outcome.
        public Optional<Product> find(Sku sku) {
            Objects.requireNonNull(sku, "sku");

            return products.stream()
                .filter(product ->
                    product.sku().equals(sku)
                )
                .findFirst();
        }

        // Quoting converts absence into a purchase-request error.
        public Result<Quote, QuoteIssue> quote(
            String rawSku,
            int quantity
        ) {
            // Error precedence rule: check quantity first.
            if (quantity <= 0) {
                return new Err<>(
                    new InvalidQuantity(quantity)
                );
            }

            return parseSku(rawSku).flatMap(sku -> {
                Optional<Product> found = find(sku);

                if (found.isEmpty()) {
                    return new Err<Quote, QuoteIssue>(
                        new ProductNotFound(sku)
                    );
                }

                Product product = found.orElseThrow();

                if (quantity > product.available()) {
                    return new Err<Quote, QuoteIssue>(
                        new InsufficientStock(
                            product.available()
                        )
                    );
                }

                try {
                    long totalCents =
                        Math.multiplyExact(
                            product.unitPriceCents(),
                            (long) quantity
                        );

                    return new Ok<Quote, QuoteIssue>(
                        new Quote(
                            product.sku(),
                            quantity,
                            totalCents
                        )
                    );
                } catch (ArithmeticException ex) {
                    return new Err<Quote, QuoteIssue>(
                        new AmountOverflow()
                    );
                }
            });
        }
    }

    public static String render(
        Result<Quote, QuoteIssue> result
    ) {
        Objects.requireNonNull(
            result, "result"
        );

        return result.fold(
            issue -> "ERR:" + issue.code(),
            quote -> "OK:"
                + quote.sku().value()
                + ":" + quote.totalCents()
        );
    }

    public static void main(String[] args) {
        Catalog catalog = new Catalog(
            List.of(
                new Product(
                    new Sku("A-1"), 2_500L, 5
                ),
                new Product(
                    new Sku("BIG"),
                    Long.MAX_VALUE, 3
                )
            )
        );

        String success = render(
            catalog.quote(" a-1 ", 3)
        );

        String missing = render(
            catalog.quote(null, 1)
        );

        String unavailable = render(
            catalog.quote("UNKNOWN", 1)
        );

        String stock = render(
            catalog.quote("A-1", 6)
        );

        String overflow = render(
            catalog.quote("BIG", 2)
        );

        if (!success.equals("OK:A-1:7500")
            || !missing.equals("ERR:MISSING_SKU")
            || !unavailable.equals(
                "ERR:PRODUCT_NOT_FOUND"
            )
            || !stock.equals(
                "ERR:INSUFFICIENT_STOCK"
            )
            || !overflow.equals(
                "ERR:AMOUNT_OVERFLOW"
            )) {
            throw new AssertionError(
                "unexpected outcome"
            );
        }

        System.out.println(success);
        System.out.println(missing);
        System.out.println(unavailable);
        System.out.println(stock);
        System.out.println(overflow);
    }
}
```

Expected output:

```text
OK:A-1:7500
ERR:MISSING_SKU
ERR:PRODUCT_NOT_FOUND
ERR:INSUFFICIENT_STOCK
ERR:AMOUNT_OVERFLOW
```

### 33.1. Why Does One Program Use Both Optional and Result?

`Catalog.find(Sku)` returns `Optional<Product>` because **not finding a match is a normal lookup outcome**.

`Catalog.quote(String,int)` returns `Result<Quote,QuoteIssue>` because quoting must return **either a valid quote or a typed rejection reason**.

We neither turn every lookup into `Err` nor collapse every business failure into `empty`.

### 33.2. Why Is `null` Disallowed Inside Result?

Both `Ok` and `Err` constructors call `Objects.requireNonNull`. That means `new Ok<>(null)` violates the contract. To model an optional value inside success, use `Ok(Optional.empty())` when the business case genuinely calls for it.

### 33.3. Why Do Errors Avoid Retaining All Input Data?

`InvalidSku` carries no raw SKU string. This reduces the risk of accidentally logging raw user input. If the UI needs to explain the expected format, it can rely on the error code, schema, and validation rules rather than echoing arbitrary raw input back in the error.

### 33.4. Why Does `Catalog` Use `List.copyOf`?

- Prevents callers from mutating the catalog list structure after construction.
- Does not automatically make elements inside `Product` immutable.
- However, `Product` in this demo contains only `Sku`, `long`, and `int`; `Sku` is also an immutable value object across its components.
- Rejecting duplicate SKUs guarantees `find` has unique results under catalog rules.

### 33.5. Domain-Conditional Purity

`parseSku`, `find`, and `quote` in this demo do not touch databases, clocks, or randomness, operating purely on an immutable snapshot. They fit a functional core within the scope of this lesson. Still, `parseSku` uses regex and a specific Unicode/Locale policy, and operations remain subject to unexpected runtime JVM issues. "Pure" is not a guarantee against every conceivable JVM fault.

## 34. Tracing Results by Hand Before Running Code

Catalog:

```text
A-1:
  price = 2,500 cents
  stock = 5

BIG:
  price = Long.MAX_VALUE cents
  stock = 3
```

With `quote(" a-1 ",3)`:

1. Quantity 3 is valid.
2. SKU normalizes to `"A-1"`.
3. Catalog finds Product A-1.
4. 3 does not exceed stock 5.
5. Total: `2_500 × 3 = 7_500` cents.
6. Returns `Ok(Quote(Sku("A-1"),3,7500))`.

With `quote("A-1",6)`:

1. Quantity 6 is positive.
2. Product has stock 5.
3. Returns `Err(InsufficientStock(5))`.
4. **Does not compute a total**.

With `quote("BIG",2)`:

1. Price is `Long.MAX_VALUE` and stock suffices.
2. `Math.multiplyExact(Long.MAX_VALUE,2L)` throws `ArithmeticException`.
3. Only that multiplication is caught and turned into `Err(AmountOverflow)`.
4. No negative wrapped-around monetary value occurs.

### 34.1. Error Precedence Is Part of the Contract

When both SKU is malformed and quantity is non-positive, the program checks quantity first and returns `InvalidQuantity`. Another system might validate SKU first or accumulate both errors. **There is no universally "right" order** without a specification; what matters is documenting and testing it.

## 35. When Success Has Multiple Forms

Not every operation is a plain `Ok` or `Err`. For instance, submitting an order has three valid outcomes:

```text
SubmissionOutcome =
    Created(SubmissionId)
  | AlreadyExists(SubmissionId)
  | Rejected(RejectReason)
```

`AlreadyExists` can represent **idempotent success** when a client retries a request with the same idempotency key. Turning `AlreadyExists` into an error that triggers endless retries could cause unnecessary retry loops.

### 35.1. Explicit Types Help Callers Decide

```java
sealed interface SubmissionOutcome
    permits Created, AlreadyExists, Rejected {
}

record Created(String id)
    implements SubmissionOutcome {}

record AlreadyExists(String id)
    implements SubmissionOutcome {}

record Rejected(String reasonCode)
    implements SubmissionOutcome {}
```

Callers can display distinct messages, return distinct HTTP statuses, or choose retry policies per case.

### 35.2. Do Not Expose Every Internal Case on Public APIs

You might map `Created` and `AlreadyExists` to the same HTTP response if clients only care about the ID, while the domain keeps them distinct for accurate metrics. Internal models and external responses can differ because **each boundary has its own contract**.

## 36. A Lifecycle Model for Data Loading

Suppose a UI service tracks:

```text
LoadState<Product> =
    NotRequested
  | Loading
  | Loaded(Product)
  | Failed(LoadError)
```

Using two fields instead:

```java
boolean loading;
Product product;
```

allows nonsensical states: `loading=true` while `product` is non-null, or `loading=false` and `product=null` without clarifying whether loading failed or never started.

A sum type lets the UI handle each branch cleanly:

```java
sealed interface ProductLoad
    permits NotRequested, Loading,
            Loaded, Failed {
}

record NotRequested()
    implements ProductLoad {}

record Loading()
    implements ProductLoad {}

record Loaded(Product product)
    implements ProductLoad {
    Loaded {
        Objects.requireNonNull(product);
    }
}

record Failed(String code)
    implements ProductLoad {
    Failed {
        Objects.requireNonNull(code);
    }
}
```

### 36.1. Types Alone Do Not Enforce Valid Transitions

`NotRequested → Loaded` might be valid if data came from a cache. `Failed → Loading` might represent a retry. If certain state transitions are forbidden, add **typed transition functions returning Result errors** rather than relying solely on a sealed hierarchy.

## 37. Separating External Failures From Internal Failures

A database gateway may throw `SQLException`. The domain usually should not leak SQL exceptions across the entire system:

```text
SQLException(SQLState, vendorCode)
    │
    ▼
InfrastructureError(temporary / permanent)
    │
    ▼
ApplicationError(UNAVAILABLE)
    │
    ▼
HTTP 503 / retry policy
```

Not all diagnostic details should reach clients:

- Internal: may need SQL codes, correlation IDs, retry hints.
- Domain: needs to know data could not be confirmed.
- Public API: needs stable statuses/error codes without leaking infrastructure internals.

### 37.1. Preserve Stack Traces When Needed for Diagnostics

A bare `Err("DB_FAILED")` can discard the root cause. The imperative shell can log/trace the underlying cause internally while passing a sanitized typed error into the domain/public response.

### 37.2. Distinguish Retryable Failures

`MISSING_SKU` and `INVALID_QUANTITY` should not automatically retry with identical inputs. `SERVICE_UNAVAILABLE` may be retried with backoff, provided the operation is safe/idempotent and bounded. Clear error models support **per-error-class retry policies**.

## 38. Migrating From a Legacy API Returning `null`

Suppose legacy code looks like:

```java
Product oldFind(String sku) {
    // Returns null when no product exists.
}
```

A temporary adapter:

```java
Optional<Product> find(String sku) {
    return Optional.ofNullable(
        oldFind(sku)
    );
}
```

This is valid **only if the legacy contract guarantees null always means "not found"**.

If null sometimes means "query failure" or "access denied", `Optional.ofNullable` erases critical information. Never treat it as a magic "fix every null" tool.

### 38.1. Adapters Must Reflect the True Meaning of Legacy Data

```text
Legacy output:
  null

Known meaning:
  not found → Optional.empty

Unknown/overloaded meaning:
  cannot safely refine without more evidence
```

When the cause is unknown, document the **information gap** and upgrade the API/telemetry rather than fabricating `NotFound` and pretending it is certain data.

### 38.2. Incremental Migration

1. Document the legacy contract and all existing sentinels.
2. Write characterization tests before changing implementations.
3. Introduce typed adapters at the boundary.
4. Migrate internal call sites incrementally.
5. Prevent new sentinels from entering the core.
6. Update public contracts and clients using versioning where required.
7. Remove the legacy API only once all dependents have migrated.

Never change a public method from nullable `Product` to `Optional<Product>` without evaluating **source/binary/API compatibility**.

## 39. Migrating From Integer Error Codes

A legacy API:

```java
int requestStatus() {
    // 0=success, 1=bad input,
    // 2=not found, 3=unavailable
    return 2;
}
```

Convert status codes to an enum:

```java
enum LegacyCode {
    OK,
    BAD_INPUT,
    NOT_FOUND,
    UNAVAILABLE
}
```

Adapter:

```java
static LegacyCode decodeStatus(int code) {
    return switch (code) {
        case 0 -> LegacyCode.OK;
        case 1 -> LegacyCode.BAD_INPUT;
        case 2 -> LegacyCode.NOT_FOUND;
        case 3 -> LegacyCode.UNAVAILABLE;
        default -> throw new IllegalArgumentException(
            "unknown status code"
        );
    };
}
```

### 39.1. Unknown Codes Require Deliberate Design

If external senders may emit a newly added unknown code, throwing could break backward compatibility. An alternative:

```text
DecodeResult =
    KnownStatus(LegacyCode)
  | UnknownStatus(int)
```

That preserves the raw code for logging/telemetry without falsely turning it into `OK` or `NOT_FOUND`.

### 39.2. Never Assume Code 0 Always Means Success

Apply only mappings defined by the **protocol**. In another system, `0` might be normal data, an error, or a pending state.

## 40. Numeric Sentinels and Arithmetic: Counterexample of Overflow/Corrupted Meaning

A pricing system uses `-1` for not found:

```java
long cents = legacyPrice(sku);
long subtotal = cents * quantity;
```

If a check is forgotten:

```text
cents=-1, quantity=3

subtotal=-3
```

That `-3` could enter accounting as a bogus adjustment.

Replace the contract:

```text
findPrice : Sku → Optional<PriceCents>
```

and:

```text
calculate : PriceCents × Quantity
    → Result<TotalCents,Overflow>
```

### 40.1. `Math.multiplyExact` Alone Is Not Enough

`Math.multiplyExact` catches overflow, yet **does not check whether negative numbers are valid**. Enforce ranges in the constructors of `PriceCents` and `Quantity`. Each layer owns a distinct responsibility.

### 40.2. Limits of `long` Cents

Some systems require fractional amounts, currency metadata, and rounding policies. Never swap `long` for `double` and assume the problem is solved. Choose numeric types according to the financial contract, not convenience alone.

## 41. Designing JSON APIs: Missing Fields, Nulls, and Empty Values

Requests:

```json
{}
```

and:

```json
{"nickname": null}
```

and:

```json
{"nickname": ""}
```

can carry three distinct meanings.

### 41.1. Never Collapse Them Before Checking the Contract

- Missing may mean **leave unchanged**.
- Explicit null may mean **clear** or **validation error**.
- Empty string may mean **set empty string** or **validation error**.

A JSON adapter must distinguish **whether the field was present** and **what value it carried** before constructing `NicknamePatch`.

### 41.2. Do Not Blindly Use Optional as a JPA/DTO Field

`Optional<T>` was designed primarily as a method **return type** for operations that may lack a result. Using Optional as an entity/serialization field can trigger awkward framework interactions; verify tooling support and schemas. Inside domain models, dedicated sum types are often clearer.

### 41.3. Test Both Deserialization and Serialization

Even if the core handles tri-state properly, a JSON adapter that merges missing and null before calling the domain loses the contract. Write HTTP boundary tests covering all three payloads.

## 42. SQL NULL Is Three-Valued Logic, Not Java Optional

In SQL, comparisons against `NULL` can evaluate to **UNKNOWN** rather than true/false under SQL's three-valued logic:

```sql
SELECT * FROM products WHERE price = NULL;
```

The predicate `price = NULL` does not work like Java null comparison; typically you need:

```sql
SELECT * FROM products WHERE price IS NULL;
```

### 42.1. SQL NULL and Domain Concepts Do Not Map One-to-One

A nullable column might indicate missing data, unknown value, not-applicable attribute, or an optional subtype field. Interpret columns from both schema and business rules before translating to Optional/Result.

### 42.2. JDBC Can Return Primitive Values That Look Like Sentinels

With `ResultSet.getInt(...)`, SQL `NULL` can turn into `0` on the primitive return value; callers must check `wasNull()` per the JDBC API to distinguish `NULL` from an actual zero.

```java
int stock = rs.getInt("stock");
boolean missing = rs.wasNull();
```

Both statements must be used on the exact same column read; avoid discarding NULL distinction when mapping DB rows into domain types.

### 42.3. Database Errors Differ From Missing Rows

A `SELECT` returning zero rows and a query throwing `SQLException` are distinct outcomes. Never collapse both into `Optional.empty()`.

## 43. Caches: Absence Also Needs a Model and Lifecycle

A cache returning `null` can have two meanings:

- **Cache miss:** no entry stored yet; fetch from source.
- **Cached absence:** already queried source and confirmed no object exists.

If the cache returns `null` for both, the application cannot tell whether a backend lookup is needed.

### 43.1. A Possible Model

```text
CacheEntry<T> =
    NotCached
  | CachedValue(T)
  | CachedMissing(expiry)
```

The `expiry` field captures that **"not found" yesterday can become "exists" today**.

### 43.2. Negative Caching and Freshness

Caching absence reduces backend load, yet requires TTLs, invalidation, and consistency policies. `Optional.empty()` by itself cannot express **cache expiration timestamps**, so richer types are often warranted at the cache layer.

## 44. Do Not Let Error Models Mislead Concurrency Reasoning

Having an immutable `Result<Quote,QuoteIssue>` does not make **reserving items** or **deducting inventory** atomic.

Example:

```text
t0: stock = 1
client A: quote → Ok
client B: quote → Ok
client A: reserve → success
client B: reserve → must fail
```

Both `Quote`s may be valid against their snapshots, yet only one reservation can succeed.

### 44.1. Separate Pure Checks From Effectful Updates

```text
Functional core:
    request + catalogSnapshot
    → Result<Quote,QuoteIssue>

Imperative shell:
    reserveInventory(quote)
    → Result<Reservation,ReservationIssue>
```

The reservation layer requires database transactions, compare-and-set, locks, or proper coordination. Never assume typed results replace database concurrency control.

### 44.2. Distinguish Contention Errors

`ReservationIssue.Conflict` differs from `QuoteIssue.InsufficientStock`. Separating failures by responsibility lets callers decide whether to perform **bounded retries**, request refreshes, or notify the user.

## 45. JUnit 5: Testing Success and Every Error Branch

The tests below assume `ExplicitDataModelDemo` from Section 33 is in the same package as the test class. Add **JUnit Jupiter 5** to your practice project; Java 17 snippets require no preview flags.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

import org.junit.jupiter.api.Test;

class ExplicitDataModelDemoTest {
    private static ExplicitDataModelDemo.Catalog catalog() {
        return new ExplicitDataModelDemo.Catalog(
            List.of(
                new ExplicitDataModelDemo.Product(
                    new ExplicitDataModelDemo.Sku("A-1"),
                    2_500L,
                    5
                ),
                new ExplicitDataModelDemo.Product(
                    new ExplicitDataModelDemo.Sku("BIG"),
                    Long.MAX_VALUE,
                    3
                )
            )
        );
    }

    @Test
    void validQuoteHasRealPrice() {
        var result = catalog().quote(" a-1 ", 3);

        assertEquals(
            "OK:A-1:7500",
            ExplicitDataModelDemo.render(result)
        );
    }

    @Test
    void missingSkuIsNotProductNotFound() {
        assertEquals(
            "ERR:MISSING_SKU",
            ExplicitDataModelDemo.render(
                catalog().quote(null, 1)
            )
        );

        assertEquals(
            "ERR:MISSING_SKU",
            ExplicitDataModelDemo.render(
                catalog().quote("  ", 1)
            )
        );
    }

    @Test
    void badSyntaxIsDifferentFromAbsentProduct() {
        assertEquals(
            "ERR:INVALID_SKU",
            ExplicitDataModelDemo.render(
                catalog().quote("???", 1)
            )
        );

        assertEquals(
            "ERR:PRODUCT_NOT_FOUND",
            ExplicitDataModelDemo.render(
                catalog().quote("NO-SUCH-SKU", 1)
            )
        );
    }

    @Test
    void insufficientStockKeepsItsReason() {
        var result = catalog().quote("A-1", 6);

        assertEquals(
            "ERR:INSUFFICIENT_STOCK",
            ExplicitDataModelDemo.render(result)
        );

        assertEquals(
            5,
            result.fold(
                issue -> {
                    if (issue instanceof
                        ExplicitDataModelDemo
                            .InsufficientStock problem) {
                        return problem.available();
                    }
                    return -1;
                },
                quote -> -1
            )
        );
    }

    @Test
    void priceOverflowDoesNotWrapAround() {
        var result = catalog().quote("BIG", 2);

        assertEquals(
            "ERR:AMOUNT_OVERFLOW",
            ExplicitDataModelDemo.render(result)
        );
    }

    @Test
    void invalidQuantityHasItsOwnError() {
        assertEquals(
            "ERR:INVALID_QUANTITY",
            ExplicitDataModelDemo.render(
                catalog().quote("A-1", 0)
            )
        );
    }

    @Test
    void findAndQuoteUseDifferentContracts() {
        var c = catalog();
        var unknown =
            new ExplicitDataModelDemo.Sku("UNKNOWN");

        assertTrue(c.find(unknown).isEmpty());

        assertEquals(
            "ERR:PRODUCT_NOT_FOUND",
            ExplicitDataModelDemo.render(
                c.quote("UNKNOWN", 1)
            )
        );
    }

    @Test
    void catalogCopiesSourceListStructure() {
        var source = new ArrayList<
            ExplicitDataModelDemo.Product
        >();

        source.add(
            new ExplicitDataModelDemo.Product(
                new ExplicitDataModelDemo.Sku("A-1"),
                2_500L,
                5
            )
        );

        var c =
            new ExplicitDataModelDemo.Catalog(source);

        source.clear();

        assertTrue(
            c.find(
                new ExplicitDataModelDemo.Sku("A-1")
            ).isPresent()
        );
    }

    @Test
    void duplicateSkuCannotEnterCatalog() {
        var item = new ExplicitDataModelDemo.Product(
            new ExplicitDataModelDemo.Sku("A-1"),
            2_500L,
            5
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> new ExplicitDataModelDemo.Catalog(
                List.of(item, item)
            )
        );
    }
}
```

### 45.1. Do Not Equate Testing Error Codes With Testing Error Payloads

`assertEquals("ERR:INSUFFICIENT_STOCK", ...)` checks only the **code**. The `instanceof InsufficientStock` test also verifies **available=5**. Both matter when callers use remaining stock to suggest reducing quantity.

### 45.2. Why Test Source List Mutation?

If `Catalog`'s constructor retained a reference to the caller's mutable List, external code could `clear` it after creation and make quotes fail to find products. This test verifies **structural immutability** relied upon by a pure core.

### 45.3. Snapshot Tests Do Not Prove Live Inventory Systems

Even when the snapshot catalog stays unchanged between calls, the live DB can decrease stock. That is intentional snapshot behavior. Reservations and transactions still require integration tests in the imperative shell.

## 46. JUnit 5: Testing the Laws of `map` and `flatMap`

These tests can also be placed **inside `ExplicitDataModelDemoTest`** from Section 45.

```java
@Test
void mapIdentityPreservesBothBranches() {
    ExplicitDataModelDemo.Result<
        ExplicitDataModelDemo.Sku,
        ExplicitDataModelDemo.QuoteIssue
    > ok =
        ExplicitDataModelDemo.parseSku("A-1");

    ExplicitDataModelDemo.Result<
        ExplicitDataModelDemo.Sku,
        ExplicitDataModelDemo.QuoteIssue
    > err =
        ExplicitDataModelDemo.parseSku(null);

    assertEquals(
        ok,
        ok.map(Function.identity())
    );

    assertEquals(
        err,
        err.map(Function.identity())
    );
}

@Test
void mapSkipsCallbackOnError() {
    var error =
        ExplicitDataModelDemo.parseSku(null);

    var called = new AtomicInteger();

    var lengths = error.map(sku -> {
        called.incrementAndGet();
        return sku.value().length();
    });

    assertEquals(0, called.get());

    assertEquals(
        "MISSING_SKU",
        lengths.fold(
            issue -> issue.code(),
            value -> "UNEXPECTED_SUCCESS"
        )
    );
}

@Test
void flatMapSkipsCallbackOnError() {
    var error =
        ExplicitDataModelDemo.parseSku("???");

    var called = new AtomicInteger();

    var chained = error.flatMap(sku -> {
        called.incrementAndGet();

        return new ExplicitDataModelDemo.Ok<
            Integer,
            ExplicitDataModelDemo.QuoteIssue
        >(sku.value().length());
    });

    assertEquals(0, called.get());

    assertEquals(
        "INVALID_SKU",
        chained.fold(
            issue -> issue.code(),
            value -> "UNEXPECTED_SUCCESS"
        )
    );
}

@Test
void foldReturnsAValueFromEitherBranch() {
    var success =
        ExplicitDataModelDemo.parseSku("A-1");

    var failure =
        ExplicitDataModelDemo.parseSku("???");

    assertEquals(
        "OK:A-1",
        success.fold(
            issue -> "ERR:" + issue.code(),
            sku -> "OK:" + sku.value()
        )
    );

    assertEquals(
        "ERR:INVALID_SKU",
        failure.fold(
            issue -> "ERR:" + issue.code(),
            sku -> "OK:" + sku.value()
        )
    );
}
```

### 46.1. Why Verify the Callback Is Not Called on Err?

On invalid input, the next step's callback might multiply values, call CPU-heavy functions, or behave unsafely without valid input. Fail-fast `flatMap` guarantees callbacks receive only **valid success values**.

### 46.2. Law Tests Must Cover Both Branches

A `map` implementation might work on `Ok` yet accidentally drop `Err` or mutate the error. Tests must exercise both success **and** failure branches.

### 46.3. Do Not Compare Function Object Identity

`map(identity)` guarantees that the **Result value** stays equal. It does not require `Function.identity()` instances or arbitrary lambdas to share reference or implementation equality.

## 47. Property-Based Testing: Generating Both Valid and Invalid Data

For this case study, input categories should cover:

| Group | Samples |
| --- | --- |
| Null/blank | `null`, `""`, `"   "` |
| Invalid syntax | `"?"`, `"a b"`, `"a_b"` |
| Valid syntax, not found | `"UNKNOWN"` |
| Existing product, sufficient stock | `"A-1"`, quantity 1..5 |
| Invalid quantity | 0, -1, `Integer.MIN_VALUE` |
| Insufficient stock | quantity 6 when available is 5 |
| Large price | `"BIG"`, quantity 2 |
| SKU normalization | `" a-1 "`, `"A-1"` |
| Zero-priced product | Add Product with price=0 to catalog |
| Duplicate SKU | Catalog constructor receives two Products with same SKU |

### 47.1. A Normalization Property

When policy allows normalizing case and whitespace:

```text
parseSku(" a-1 ")
    =
parseSku("A-1")
```

in **Result value**. This applies only in our demo SKU domain; do not generalize it as a universal Unicode rule for all identifiers.

### 47.2. A Pricing Property

For Product A-1 with price 2500 and stock=5:

```text
for quantity ∈ [1,5]:
    quote("A-1", quantity)
    = Ok(totalCents = 2500 × quantity)
```

This can be tested exhaustively over 1..5 (a small finite range), or across generated prices/stocks.

### 47.3. An Error-Preservation Property

```text
parseSku(raw).map(f)
```

must never change the error code when parsing fails, and must never invoke `f`. What `f` computes does not matter, provided it respects type and null/exception contracts.

### 47.4. Generating Error Cases Does Not Make Every Edge Case a Failure

A `Product` with `available=0` is a **valid inventory snapshot value**. Only `quote(...,quantity>0)` returns insufficient stock. Never turn `stock=0` into a "product not found" sentinel.

## 48. Testing Errors at JSON, JDBC, and HTTP Boundaries

Core unit tests are not enough when bugs happen **before values enter the domain**.

### 48.1. JSON

Test all three PATCH requests:

```json
{}
```

```json
{"nickname":null}
```

```json
{"nickname":"Lan"}
```

Ensure the adapter yields:

```text
KeepNickname
ClearNickname
SetNickname("Lan")
```

as specified by the schema. If a deserialization library collapses missing and null into the same null field, change parsing to preserve field presence.

### 48.2. JDBC

If an inventory column `stock` is nullable, test `NULL` and `0` as two distinct cases. With primitive getters, check `ResultSet.wasNull()` immediately after reading the column per the JDBC contract.

### 48.3. HTTP

An API rejecting a quote due to `INVALID_SKU` may return 400, whereas a missing resource may return 404, depending on the contract. Test actual **HTTP statuses**, response codes, and redaction — not just the core's `render` string.

### 48.4. Concurrency

A snapshot quote returning `Ok` does not guarantee reservation succeeds. Integration tests should simulate concurrent inventory contention and verify persistence commits only allowed stock quantities.

## 49. Reasoning Laws Related to Functor/Monad

Under preconditions that mappers/continuations are **pure, total over the domain**, and non-null-returning when Result forbids nulls:

### 49.1. Functor Identity

```text
r.map(id) = r
```

For both `Ok` and `Err`.

### 49.2. Functor Composition

```text
r.map(f).map(g)
    =
r.map(f.andThen(g))
```

Never swap the order of `f` and `g`. If `f` throws or returns null, exception/contract semantics must be examined separately.

### 49.3. Monad Left Identity

```text
Ok(x).flatMap(f) = f(x)
```

### 49.4. Monad Right Identity

```text
r.flatMap(x -> Ok(x)) = r
```

In Java generics, you may need explicit type arguments on `Ok<T,E>` so the compiler infers the error type correctly.

### 49.5. Monad Associativity

```text
r.flatMap(f).flatMap(g)
    =
r.flatMap(x -> f(x).flatMap(g))
```

These laws allow refactoring error-handling chains without changing value outcomes. They **do not replace** testing domain logic such as error codes, validation precedence, or overflow.

### 49.6. Why Do Optional and Result Differ on Map Laws?

Both offer `map`/`flatMap`, yet **null-mapper semantics differ** by API. `Optional.map` turns a null mapper output into empty; the demo `Result` **throws NullPointerException** if a mapper returns null. You cannot swap contexts unconditionally just because both have a `map` method.

## 50. Purity and Side-Effect Boundaries

A function:

```text
quote : Request × CatalogSnapshot
    → Result<Quote, QuoteIssue>
```

fits cleanly as a **functional core** if:

- `CatalogSnapshot` and product components are immutable.
- The function never mutates the request or catalog.
- It reads no clock, random source, or global mutable state.
- It performs no DB queries or external network calls.
- Outputs and errors are determined solely by inputs within the defined domain.

A service:

```text
reserveInventory : Quote
    → IO<Result<Reservation,Error>>
```

belongs to the **imperative shell**, even though Java code might return a `CompletableFuture` or throw exceptions. Effect contracts are not guaranteed by a `Function<T,R>` signature alone.

### 50.1. Why Do Typed Errors Aid Testing?

No real database is needed to test `InvalidSku`, `ProductNotFound`, and `AmountOverflow` in the core. Those errors are **values**, so they can be compared by equality, used as property-test oracles, and mapped cleanly to UI views.

### 50.2. Typed Errors Do Not Make Every Operation Pure

`Result<Quote,Error>` can still be returned from a function that reads a DB or writes logs. **The return type models the outcome**, while purity depends on the entire execution behavior.

## 51. Costs and Trade-Offs of Explicit Types

| Representation | Pros | Limitations |
| --- | --- | --- |
| `null` | No wrappers needed | Ambiguous, NPE risk, hard to compose |
| `-1`/`0` sentinel | Minimal allocation | Easy to confuse data with status |
| `boolean` | Right for simple predicates | Cannot carry rejection reasons |
| `Optional<T>` | Clear presence/absence, map/flatMap | Holds no error reason |
| `OptionalInt` | Avoids boxing `Integer` on some paths | Limited API, carries no errors |
| `Result<T,E>` | Clear success/failure, typed chaining | Extra abstraction, object/boxing overhead |
| Multi-branch `sealed` | Models exact domain cases | More types, mapping/versioning work |
| Exception | Idiomatic for Java/frameworks, carries cause/stack | Normal error paths harder to compose as values |
| Null Object | Callers skip checks for valid no-op policies | Can hide bugs if no-op violates policy |
| Empty collection | Natural for 0 search matches | Does not express failed/not-loaded |
| Tri-state Patch | Preserves missing/null/value | Requires explicit parsing adapter |

### 51.1. Never Optimize Based on Guessing

Wrappers and records can add allocations. The JVM optimizes some patterns, yet never guarantees eliminating every wrapper. When processing millions of events per second, measure with profilers/JMH on representative workloads while preserving error semantics.

### 51.2. Cognitive Cost Matters Too

Deeply nested `Either<Left<Optional<...>>,Right<...>>` types can be harder to read than a dedicated domain sum type. Prioritize **comprehension and maintainability**. A concise API like `Optional<User>` beats a complex hierarchy when there really are only two states.

## 52. Safe Migration Path From a Sentinel-Based API

To refactor a method currently returning `-1`:

1. **Audit every meaning of the sentinel** from actual contracts and behavior, without guessing.
2. **Write characterization tests**: success, not found, errors, boundary values, null, overflow.
3. **Introduce a new outcome type** with the right number of branches rather than forcing everything into `Optional`.
4. **Add a translation adapter** right beside the legacy API.
5. **Call the core with domain types**, stopping sentinels from propagating further.
6. **Keep the old API temporarily** for unmigrated callers if compatibility requires it.
7. **Translate errors to client protocols** with stable codes and approved details.
8. **Monitor error frequencies** and discover previously unmodeled states.
9. **Update docs/schemas**, migration guides, and integration tests.
10. **Remove sentinels from new code** only after all boundaries are updated cleanly.

### 52.1. Behavior Comparison Matrix

| Input / condition | Legacy API | New API | Evidence |
| --- | --- | --- | --- |
| Valid SKU, in stock | price cents | `Ok(Quote)` | Matching total |
| SKU not in catalog | -1/null | `ProductNotFound` | Search policy |
| Blank SKU | -1/null | `MissingSku` | Boundary tests |
| Malformed SKU | -1/null | `InvalidSku` | Validation tests |
| Insufficient stock | -1/null | `InsufficientStock` | Quantity tests |
| Multiplication fault | Wrap/throw | `AmountOverflow` | Boundary arithmetic tests |
| DB timeout | Possibly null | Separate infrastructure error | Integration tests |

If the old API did not distinguish these failures, a richer new model is an **intentional behavioral change**. Never describe it as a pure behavior-preserving refactor when public behavior has changed.

### 52.2. Report Information Gaps Honestly

If legacy logs/protocols recorded only `-1` with no cause, assigning a concrete error variant would be guesswork. Depending on migration strategy, a temporary `UnknownLegacyFailure` can honestly reflect the confidence level.

## 53. Common Mistakes When Replacing Sentinels With Explicit Types

### 53.1. Converting `null` to `Optional.empty()` Without Checking Meaning

A null might mean a timeout, not absence. Blind conversion hides failures.

### 53.2. Turning Every `false` Into `Err`

A genuine Boolean predicate does not need a `Result`.

### 53.3. Putting Errors Into a Single String Message

`Err("Something went wrong")` remains hard for automated callers to handle. Use stable codes or typed errors.

### 53.4. Returning `Ok(null)`

If constructors allow null, sentinels sneak right back inside `Result` and undermine guarantees.

### 53.5. Returning null Instead of `Optional.empty()`

`Optional` is an object, not an annotation meaning "nullable". Returning null breaks the contract.

### 53.6. Overusing `Optional.get()`

Calling `get()` on empty throws `NoSuchElementException`. When absence is normal, use `map`, `flatMap`, `orElseGet`, or explicit branching.

### 53.7. Calling `orElse(expensiveCall())` Without Realizing It Is Eager

The fallback runs even when Optional holds a value. Use `orElseGet` when fallback evaluation should be lazy.

### 53.8. Collapsing Missing PATCH Fields With Explicit Null

Loses the keep-vs-clear distinction. Parse field presence from the start.

### 53.9. Turning an Empty List Into a "Not Found Error"

A search returning 0 results is usually a success, not automatically an `Err`.

### 53.10. Assuming HTTP 404 and 403 Must Always Be Exposed Differently

Security policies may require avoiding resource-existence leaks.

### 53.11. Omitting Necessary Error Payloads

`InsufficientStock` may need to report remaining stock; never force clients to parse it out of prose.

### 53.12. Storing Raw Tokens/Passwords in Error Records

`toString()` can accidentally leak sensitive data into logs.

### 53.13. Assuming `List.copyOf` Freezes Mutable Elements

Copying only isolates the outer List structure; it does not deep-copy elements.

### 53.14. Treating `Result` as a Transaction Mechanism

A typed return value does not make database updates atomic.

### 53.15. Treating Typed Errors as Replacing Exceptions Everywhere

Unchecked programming bugs and unexpected operational failures still require appropriate exception/monitoring policies.

### 53.16. Adding Unnecessary Layers of Abstraction

If an operation merely returns a boolean predicate, a 7-branch sealed hierarchy hurts readability. Model the **real complexity**, not artificial complexity.

## 54. Practice Exercises

### Exercise 1 — Audit a Nullable API

Given `User findUser(String id)` that may return null, list every plausible meaning of null, verify the contract, and choose `Optional` or `Result`. Write at least three tests.

### Exercise 2 — Not Found vs Query Error?

Suppose a legacy API returns null for both not-found and DB timeout. Propose a protocol upgrade separating them. Explain why the original cause cannot be inferred from the legacy null alone.

### Exercise 3 — Price Sentinels

Replace `long lookupPrice(String sku)` returning `-1` with `Optional<PriceCents>` or `Result<PriceCents,PriceError>`. Explain when each choice fits.

### Exercise 4 — Zero Is Real Data

A warehouse validly has `stock=0`. Implement `StockCount` allowing 0 and design a separate outcome for "unknown inventory".

### Exercise 5 — Empty String vs Blank String

Can a nickname be an empty string or is that disallowed? Pick invariants, implement the constructor, and test `""`, `" "`, and null.

### Exercise 6 — Optional and Fallbacks

Write a test proving `orElse(expensive())` runs the fallback when Optional is present, whereas `orElseGet(() -> expensive())` does not.

### Exercise 7 — `Optional.map` With Null

Provide a mapper that returns null. Verify the resulting Optional is empty and discuss how this can mask bugs.

### Exercise 8 — `Optional.flatMap`

Implement `managerOf(employee)` returning Optional. Chain from an employee Optional using `flatMap` and test empty propagation.

### Exercise 9 — OptionalInt

Compare `OptionalInt.of(0)` with `OptionalInt.empty()`. Explain how their value sets differ.

### Exercise 10 — Empty Collections

Design `searchProducts(query)` returning an empty List on a match-free search, plus a separate error type when the search engine fails.

### Exercise 11 — Null Object

Implement `NoOpAuditSink` and a real `AuditSink`. Identify when No-Op is permitted and when it breaks mandatory auditing.

### Exercise 12 — Multi-State Sum Types

Replace `ApiReply(success,value,error)` with a sealed hierarchy having only Success/Failure variants, ensuring payloads and errors cannot be null.

### Exercise 13 — Enum vs Sealed Errors

Model SKU parse errors with an enum, then evolve them into sealed errors carrying payloads (`minimum`/`maximum`/`expected`). Compare pros and cons.

### Exercise 14 — Typed Result

Implement `Result<T,E>` with `Ok`/`Err`, `fold`, `map`, and `flatMap` in Java 17. Test both branches.

### Exercise 15 — Difference Between map and flatMap

Use `parseSku` followed by a callback returning `Result<Quote,Issue>`. Compare the nested type produced by `map` against the flattened type produced by `flatMap`.

### Exercise 16 — Missing SKU

Verify `parseSku(null)`, `parseSku("")`, and `parseSku("  ")` all return `MissingSku` without throwing `NullPointerException`.

### Exercise 17 — Invalid vs Not Found

Verify `quote("???",1)` differs from `quote("UNKNOWN",1)`. Explain why malformed syntax and catalog absence must not be conflated.

### Exercise 18 — Stock Error With Payload

For a product with `stock=5` and request `6`, test receiving `InsufficientStock(5)`; let the UI use that bounded data to suggest lowering quantity.

### Exercise 19 — Overflow

Add a product priced at `Long.MAX_VALUE` with `stock>=2`, quote `quantity=2`, and test for `AmountOverflow`.

### Exercise 20 — Error Precedence

Given `quantity=0` and a malformed SKU, determine the expected error code, enforce validation precedence deliberately, and write a regression test.

### Exercise 21 — Tri-State PATCH

Design `KeepNickname`, `ClearNickname`, and `SetNickname`. Implement JSON adapter mappings from missing/null/value and test all three behaviors.

### Exercise 22 — SQL NULL

Given a nullable integer `stock` column, use JDBC `getInt`/`wasNull` and verify `NULL` is distinguished from `0`. Avoid connecting to a live DB in unit tests of the core.

### Exercise 23 — Unknown Legacy Error Code

Extend `decodeStatus` to retain unrecognized codes via an `UnknownStatus(int)` variant instead of guessing `OK`.

### Exercise 24 — Infrastructure vs Domain Layers

Diagram `SQLException → InfrastructureError → PublicApiError` and state which details must never be exposed to clients.

### Exercise 25 — Cache Miss vs Cached Absence

Design `CacheEntry<T>` separating `NotCached`, `CachedValue`, and `CachedMissing(expiry)`. Explain freshness and negative-cache TTLs.

### Exercise 26 — Functor Laws

Test `result.map(identity) == result` and `map(f).map(g) == map(f.andThen(g))` on both `Ok` and `Err` using pure functions.

### Exercise 27 — Monad Laws

Test left/right identity and associativity of `flatMap` across success and failure values, ensuring callbacks never return null.

### Exercise 28 — Characterization Tests Before Migration

Pick an existing API using sentinels and write an input/output table capturing legacy behavior. Design an adapter and test all cases before changing callers.

### Exercise 29 — Functional Core / Imperative Shell

Split a method that both queries a DB and computes pricing into a snapshot-loading step and a pure function returning a typed `Result`. Clearly mark I/O vs computation.

### Exercise 30 — Real-World Design Review

Pick an API relying on nulls, error codes, or sentinel values. Present actual outcomes, a replacement type model, compatibility strategy, security risks, tests, and implementation cost. Approve the change only once every outcome has clear semantics.

## 55. Self-Assessment Questions

1. Why can null mask multiple different causes?
2. What is a sentinel value, and why does it often create an implicit protocol?
3. When might `-1` still be a legitimate sentinel in a narrow API?
4. Why can using `0` to mean "out of stock / unknown stock" cause confusion?
5. How does an empty List differ from null?
6. Does `Optional.empty()` always mean an error occurred?
7. What does `Optional.of(null)` do?
8. What does `Optional.ofNullable(null)` return?
9. Can an `Optional<T>` variable itself be null in Java 17?
10. What does `Optional.map` do when the mapper returns null?
11. What does `Optional.flatMap` do when the callback returns null?
12. How do `orElse` and `orElseGet` differ in fallback evaluation timing?
13. When should `orElseThrow` be used?
14. Why should Optional not hide timeouts and forbidden errors?
15. How does `OptionalInt.of(0)` differ from `OptionalInt.empty()`?
16. When is an empty List a successful outcome?
17. When does `Optional<List<T>>` say more than a plain List?
18. What problem does the Null Object pattern solve?
19. Why can `NoOpAuditSink` be dangerous when auditing is mandatory?
20. What does a *sum type* express?
21. How does a product type differ from a sum type?
22. What invalid states can a record with `success`, `payload`, and `error` represent?
23. How do `sealed interface` and `record` model `Result`?
24. Does Java 17 have a standard `Result<T,E>` in the JDK?
25. Why is `Ok(null)` usually a contract violation?
26. When is an error enum enough, and when are sealed error payloads needed?
27. Why should error codes not be free-form strings meant to be parsed?
28. What does `fold` on a Result do?
29. How does `map` on `Err` treat the callback?
30. How does `flatMap` on `Err` treat the callback?
31. Why does using `map` with a callback returning `Result` produce a nested Result?
32. How does fail-fast differ from error-accumulating validation?
33. Why do not all exceptions need to become `Result`s?
34. Is `boolean` appropriate for simple predicates?
35. Why might `submit(Order)` returning `false` provide too little information?
36. How does `ProductNotFound` differ from `MissingSku`?
37. How does `ProductNotFound` differ from `InvalidSku`?
38. When does a missing product search return `Optional.empty`?
39. When does a missing product become a quoting error?
40. Why does `stock=0` not mean the product does not exist?
41. What invariants does `Sku`'s constructor enforce?
42. Why does `Catalog` copy its input List?
43. Does `List.copyOf` automatically make mutable `Product` objects immutable?
44. Why does `Result` not replace transactions?
45. When does price multiplication need `Math.multiplyExact`?
46. Why must overflow be reflected in the outcome?
47. How does validation order affect the returned error code?
48. Which three states must HTTP PATCH distinguish?
49. Why is `Optional` insufficient to express missing/null/value in PATCH?
50. How can a JSON adapter preserve the distinction between missing and explicit null?
51. How does SQL `NULL` differ from zero?
52. What is `ResultSet.wasNull()` used for?
53. How does a cache miss differ from a cached absence?
54. Why does caching absence need a TTL or invalidation?
55. Which tests are needed before migrating a nullable API?
56. Why can `Optional.ofNullable` not recover the cause behind a legacy null?
57. How should unknown legacy error codes be handled?
58. Why should raw tokens not be placed inside error records?
59. Why should internal errors and public errors be separated?
60. When can an explicit API overcomplicate a program?

## 56. Design Checklist Before Replacing Nulls and Sentinels

| Question | Required evidence |
| --- | --- |
| What does the sentinel currently mean? | Contracts and characterization tests |
| How many actual outcomes exist? | State and workflow tables |
| Is missing normal? | `Optional` or empty collection |
| Does an error need a cause? | `Result` / error type |
| Are there more than two valid branches? | Multi-case sum type |
| Is there a lifecycle state? | NotStarted/Loading/Loaded/Failed |
| Are there tri-state PATCH fields? | Typed Keep/Clear/Set |
| Do sentinels collide with valid values? | Domain wrappers, zero/negative tests |
| Are parse/range/overflow errors possible? | Typed errors and boundary checks |
| Can nulls enter at the boundary? | Boundary parsing and constructor checks |
| Could data mutate via aliases? | Defensive snapshots |
| Can the API fail on I/O? | Infrastructure error policy |
| Are errors retryable? | Error codes and idempotency policies |
| Must some details stay confidential? | Redaction and response mapping |
| Do legacy clients consume the public API? | Versioning / migration plan |
| Is value-based equality expected? | Records / value objects |
| Must `map`/`flatMap` laws hold? | JUnit and property tests |
| Are multiple independent validations needed? | Error-accumulating validation if required |
| Are concurrent updates possible? | Dedicated transactions/locks/CAS |
| Is allocation overhead significant? | Profiler/JMH benchmarks when needed |
| Is any abstraction unnecessary? | Compare against a clean simple API |

## 57. Conclusion: Make Important States Visible in the Types

Functional programming encourages making **values and errors** first-class objects that can be reasoned about, composed, and tested. Instead of threading `null`, `-1`, or payload-free error codes across layers, we can model:

```text
May be absent:
    Optional<T>

May fail with a reason:
    Result<T,E>

Multiple distinct states:
    sealed interface + records

Valid data within a domain:
    record + constructor invariants

Multiple independent errors:
    Validation + error combining
```

Three core principles:

1. **Never merge states that callers must handle differently.** A missing nickname, malformed SKU, absent product, and timeout have distinct meanings.
2. **Wrap sentinels at the boundary and convert them into typed contracts.** Keep implicit nulls and error codes out of the functional core.
3. **Model according to business meaning, not a dogmatic "everything must be Optional/Result" slogan.** A Boolean predicate remains ideal for true/false answers; an empty List remains ideal for a successful search with zero matches.

`map`/`flatMap` laws, immutable types, and pure functions make the new model easier to compose and test, though they do not solve I/O, concurrency, security, freshness, or compatibility by themselves.

**One final check before returning `null`, `-1`, or `false` from an API:** "Will the caller know precisely which state occurred, and does the return type force or help them handle it properly?" If the answer is no, that state likely belongs explicitly in meaningful data types.
