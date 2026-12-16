# map, flatMap, and filter on Optional Values

In Java, `Optional<T>` represents a value **that may or may not be present** without relying on `null` as an implicit signal at the call site. Instead of repeating `if (value != null)` statements, we can apply transformations via **`map`**, chain computations that may produce no value via **`flatMap`**, and keep or discard a value using **`filter`**.

These three methods reflect **Functional Programming** thinking: computations are expressed as small functions, steps are composed into a pipeline, and the "no data" state propagates through the pipeline according to a consistent rule. However, `Optional` **is not a mechanism for catching all exceptions**, and lambdas passed to its methods **do not automatically become pure functions**. Understanding their exact signatures, `null` rules, and evaluation behavior is essential for using `Optional` safely.

This lesson belongs to the **Optional** chapter in the **FUNCTIONAL_PROGRAMMING** module: mastering pure functions, immutable data, higher-order functions, composition, side-effect handling, and connections to Functor/Monad. Most examples are **Java 8** compatible; APIs added in Java 9/11 are explicitly noted. The direct topic is **`map`, `flatMap`, and `filter` on optional values**, so we move from the semantics of each operation to practical data-processing chains.

## Learning Objectives

After this lesson, you will be able to:

1. Construct `Optional` properly using `of`, `ofNullable`, and `empty`, distinguishing missing values from data errors.
2. Explain the signatures and results of `Optional.map`, `Optional.flatMap`, and `Optional.filter`.
3. Choose **`map` when the function returns a regular value**, **`flatMap` when the function returns an `Optional`**, and **`filter` when checking a condition**.
4. Describe accurately how **callbacks are skipped when Optional is empty**, the rules around `null`, and exception propagation.
5. Compose transformations into pipelines without deeply nested `if` blocks or `Optional<Optional<T>>`.
6. Connect `map` with Functor and `flatMap` with Monad under the required **preconditions**.
7. Distinguish an empty result from an error with a cause; choose `Result`/`Either` when `Optional` lacks sufficient information.
8. Test present branches, empty branches, invalid inputs, and transformations with side effects.

## 1. Foundation: A Value That May Be Present or Absent

An `Optional<String>` represents only two possibilities:

```text
Optional<String>
     |
     +-- present: holds a non-null String
     |
     +-- empty:   holds no String
```

Java provides three common ways to create one:

```java
import java.util.Optional;

Optional<String> a = Optional.of("Lan");
Optional<String> b = Optional.empty();
Optional<String> c = Optional.ofNullable(null);

System.out.println(a.isPresent()); // true
System.out.println(b.isPresent()); // false
System.out.println(c.isPresent()); // false
```

Key differences:

| Call | Meaning | When argument is `null` |
|---|---|---|
| `Optional.of(value)` | Asserts value must be present | Throws `NullPointerException` |
| `Optional.ofNullable(value)` | Accepts potentially null input | Returns `Optional.empty()` |
| `Optional.empty()` | Explicitly represents no value | Takes no argument |

There is no valid state of "`Optional` containing `null`" under the standard contract. `Optional.ofNullable(null)` is **empty**, not a present container holding `null`.

### 1.1. Why Not Just Use `null`?

Consider this call:

```java
String nickname = repository.findNickname(userId);
System.out.println(nickname.trim());
```

If `findNickname` returns `null` when not found, calling `trim()` throws `NullPointerException`. The fact that "not found is a normal case" is hidden in an unwritten convention of a reference value.

Another API can express it more clearly:

```java
Optional<String> nickname = repository.findNickname(userId);
```

The caller immediately sees that the result **may be empty**, and must decide whether to transform, substitute, skip, or report an error depending on context.

### 1.2. `Optional` Expresses "Present/Absent", Not "Why"

`Optional.empty()` can represent *no nickname*, *no matching record*, or *condition not met*. However, if the application needs to distinguish **malformed ID**, **unauthorized access**, **network outage**, and **not found**, collapsing all of them into `empty` loses the cause. In those cases, a result type like `Result<T,E>` or `Either<E,T>` expresses errors better.

## 2. `map`: Transforming the Inner Value

General signature of `Optional<T>.map`:

```java
<U> Optional<U> map(
        Function<? super T, ? extends U> mapper
)
```

The `mapper` function transforms a `T` value into `U`. `map` applies it **only when the Optional is present** and returns an `Optional<U>`:

```text
Optional<T> -- map(T -> U) --> Optional<U>
     |                           |
  present                     present if U != null
  empty   ----------------->   empty
```

Example:

```java
import java.util.Optional;

Optional<String> name = Optional.of("  Lan  ");

Optional<Integer> length = name.map(String::trim)
                               .map(String::length);

System.out.println(length); // Optional[3]
```

`String::trim` matches `String → String`, while `String::length` matches `String → Integer` when used as a `Function`. The final result remains **wrapped in Optional**, not a standalone `int`.

### 2.1. When the Input Is Empty

```java
Optional<Integer> length = Optional
        .<String>empty()
        .map(String::length);

System.out.println(length.isPresent()); // false
```

`String::length` **is not called** because there is no input string. We do not need to write `if (name.isPresent())` before each step.

### 2.2. `map` Can Change the Type

```java
import java.util.Locale;

Optional<String> code = Optional.of(" sku-a ");

Optional<String> normalized = code
        .map(String::trim)
        .map(s -> s.toUpperCase(Locale.ROOT));

Optional<Integer> size = normalized.map(String::length);

System.out.println(normalized.get()); // SKU-A
System.out.println(size.get());       // 5
```

This snippet uses `get()` solely to display a situation **known to be present** in the example. In ordinary APIs, without a presence guarantee from the contract, calling `get()` directly can throw `NoSuchElementException`. Safe consumption patterns are covered later.

### 2.3. Exact Rule When the Mapper Returns `null`

This is a critical detail in Java:

```java
Optional<String> present = Optional.of("A");

Optional<String> result = present.map(s -> null);

System.out.println(result.isPresent()); // false
```

`Optional.map` handles the callback result using semantics equivalent to `Optional.ofNullable(...)`. If the mapper returns `null`, the result of `map` is **`Optional.empty()`**, not `Optional.of(null)`, and it does not throw `NullPointerException` for that return value.

This helps integrate a legacy API that **may return `null`**, though care is needed: when a mapper returns null due to an unexpected programming bug, converting it silently to empty can **hide the problem**. It is better to normalize inputs at the boundary, state contracts clearly, and reserve `Optional` for genuine absence.

### 2.4. `map` Does Not Catch Exceptions Automatically

```java
Optional<Integer> parsed = Optional.of("abc")
        .map(Integer::parseInt);

// Throws NumberFormatException; does not return Optional.empty().
```

`Integer.parseInt("abc")` throws `NumberFormatException`, and `map` **propagates the exception outward**. `Optional` models *missing values*, not turning every failure inside a callback into empty.

## 3. `flatMap`: Chaining Computations That Already Return `Optional`

`flatMap` is for cases where **the transformation function already returns an `Optional<U>`**:

```java
<U> Optional<U> flatMap(
        Function<? super T, Optional<U>> mapper
)
```

The signature above illustrates the Java 8 form; in newer versions, the generic parameter of the mapper may allow wider wildcards. The core behavior is unchanged:

```text
Optional<T> -- flatMap(T -> Optional<U>) --> Optional<U>
```

If the initial Optional is empty, the mapper is not invoked. If present, the mapper is called and `flatMap` returns **the exact Optional returned by the mapper**, rather than wrapping it in an extra Optional layer.

### 3.1. The Problem with `map` When the Function Already Returns `Optional`

Suppose we have a safe parsing function:

```java
import java.util.Optional;

static Optional<Integer> parseInteger(String input) {
    try {
        return Optional.of(Integer.parseInt(input.trim()));
    } catch (NumberFormatException ex) {
        return Optional.empty();
    }
}
```

`parseInteger` takes a `String` and returns `Optional<Integer>`: non-integer strings yield empty. Now let's use `map`:

```java
Optional<String> raw = Optional.of("42");

Optional<Optional<Integer>> nested = raw.map(
        Example::parseInteger
);
```

Here `Example` is a hypothetical class containing `static parseInteger`. If inside that class, you can use `Example::parseInteger` or the lambda `s -> parseInteger(s)`. The key point is the **result type**:

```text
Optional<String>
      |
      | map(String -> Optional<Integer>)
      v
Optional<Optional<Integer>>
```

We now have **two layers of Optional**: the outer layer for the input string, and the inner layer for the parse result. If the goal is simply "is there an integer or not", nested types make handling cumbersome.

### 3.2. Using `flatMap` to Avoid Nested Optionals

```java
Optional<String> raw = Optional.of("42");

Optional<Integer> parsed = raw.flatMap(
        s -> parseInteger(s)
);

System.out.println(parsed); // Optional[42]
```

The transformation:

```text
Optional<String>
      |
      | flatMap(String -> Optional<Integer>)
      v
Optional<Integer>
```

`flatMap` does not "force open" the Optional with `get()`, does not lose the empty branch, and does not add an extra wrapper. It is the composition operation needed when chaining **functions that may fail in the sense of having no value**.

### 3.3. `flatMap` Differs from `map` When the Mapper Returns `null`

```java
Optional<String> source = Optional.of("A");

Optional<String> viaMap = source.map(s -> null);
// viaMap == Optional.empty() by value semantics.

// Throws NullPointerException:
Optional<String> viaFlatMap = source.flatMap(
        s -> null
);
```

**`flatMap` requires the mapper to return a non-null `Optional` object.** To represent absence, the mapper must return `Optional.empty()`, not `null`.

```java
Optional<String> valid = source.flatMap(
        s -> Optional.empty()
);
```

This rule clarifies the contract: if a function declared to return `Optional<T>` returns `null`, that is a **contract violation of the function**, not a valid way to express "no value".

## 4. `filter`: Keeping or Discarding a Value by Condition

`Optional.filter` accepts a `Predicate<? super T>`:

```java
Optional<T> filter(Predicate<? super T> predicate)
```

When a value is present:

- Predicate returns `true` → keeps the value in the Optional.
- Predicate returns `false` → turns into `Optional.empty()`.

If the initial Optional is empty, the predicate is not evaluated and the result remains empty.

```java
import java.util.Optional;

Optional<Integer> value = Optional.of(12);

Optional<Integer> positive = value.filter(n -> n > 0);
Optional<Integer> aboveTwenty = value.filter(n -> n > 20);

System.out.println(positive);    // Optional[12]
System.out.println(aboveTwenty); // Optional.empty
```

Unlike `map`, `filter` **does not convert to a new element type**: it only decides **whether to keep or drop** an existing `T` value.

### 4.1. `filter` on an Empty Value

```java
Optional<Integer> empty = Optional.empty();

Optional<Integer> stillEmpty = empty.filter(n -> n > 0);

System.out.println(stillEmpty.isPresent()); // false
```

The predicate does not receive `null` just because the Optional is empty. It **is not called** in this case.

### 4.2. Chaining Multiple Conditions

```java
Optional<Integer> score = Optional.of(85);

Optional<Integer> validScore = score
        .filter(n -> n >= 0)
        .filter(n -> n <= 100)
        .filter(n -> n >= 60);

System.out.println(validScore); // Optional[85]
```

With pure predicates, chaining `filter` can be viewed as applying the conditions together:

\[
\operatorname{filter}(p)\circ\operatorname{filter}(q)
\quad\text{corresponds to}\quad p(x)\land q(x)
\]

in the appropriate evaluation order. Once one condition fails, callbacks in subsequent steps no longer receive the value. Do not rely on predicate invocation counts as a business side effect.

### 4.3. A `false` Does Not Carry a Rejection Reason

```java
Optional<String> email = Optional.of("bad-email");

Optional<String> accepted = email
        .filter(s -> s.contains("@"));

System.out.println(accepted); // Optional.empty
```

From `Optional.empty()`, the caller cannot tell whether **the input never existed** or **existed but failed the condition**. If you need to display `"Email is missing @"` differently from `"Email was not entered"`, a validation type carrying reasons is clearer than `filter`.

## 5. Quick Comparison of `map`, `flatMap`, and `filter`

| Method | Callback | Result | Use when |
|---|---|---|---|
| `map` | `T → U` | `Optional<U>` | Transforming a present value |
| `flatMap` | `T → Optional<U>` | `Optional<U>` | Chaining a step that may return empty |
| `filter` | `T → boolean` | `Optional<T>` | Keeping or discarding a value |

Minimal example on the same source:

```java
Optional<String> source = Optional.of(" 42 ");

Optional<Integer> byMap = source.map(String::length);
// Optional[4]: original string has 4 characters, including both spaces.

Optional<Integer> byFlatMap = source.flatMap(
        s -> parseInteger(s)
);
// Optional[42].

Optional<String> byFilter = source.filter(
        s -> s.trim().length() == 2
);
// Present Optional, holding the original string " 42 ".
```

### 5.1. API Selection Question

**What does the callback return?**

- A normal value such as `String`, `Integer`, `Address` → usually `map`.
- An `Optional<U>` already representing possible absence → `flatMap` to avoid two layers.
- A `boolean` condition where false should drop the value → `filter`.

Returning a `boolean` from `map` is still valid if the goal is to **keep the test result as `Optional<Boolean>`**; but if the goal is to **discard values that do not match**, `filter` expresses the intent accurately.

## 6. Practical Pipeline: Normalizing, Parsing, and Checking Values

Consider form input: a string may be absent, contain whitespace, be malformed, or fail a constraint. We can chain the steps:

```java
import java.util.Optional;

static Optional<Integer> parsePositiveInt(String raw) {
    return Optional.ofNullable(raw)
            .map(String::trim)
            .filter(s -> !s.isEmpty())
            .flatMap(s -> parseInteger(s))
            .filter(number -> number > 0);
}
```

Step-by-step walkthrough:

1. `ofNullable(raw)`: if the input string is `null`, the pipeline starts in the empty state.
2. `map(String::trim)`: strips whitespace if a string is present.
3. `filter(s -> !s.isEmpty())`: discards strings containing only whitespace.
4. `flatMap(parseInteger)`: parses an integer, returning empty when unparseable.
5. `filter(number -> number > 0)`: keeps only positive integers.

### 6.1. Tracing Five Inputs

| Input | After trim | After emptiness check | After parse | Final result |
|---|---|---|---|---|
| `" 27 "` | `"27"` | Present | `Optional[27]` | `Optional[27]` |
| `" -4 "` | `"-4"` | Present | `Optional[-4]` | `Optional.empty` |
| `"abc"` | `"abc"` | Present | `Optional.empty` | `Optional.empty` |
| `null` | `map` not called | Empty | `parse` not called | `Optional.empty` |
| `"   "` | `""` | Empty | `parse` not called | `Optional.empty` |

The benefit of the pipeline is **not having to repeat null/empty checks in every function**. Each step focuses on one job and is automatically skipped once the value is absent.

### 6.2. Limitation Regarding Error Information

`parsePositiveInt("abc")` and `parsePositiveInt("-4")` both return empty, yet their meanings differ: invalid format versus out of valid range. If the UI needs distinct feedback for each error, use a validation function returning a typed error result instead of collapsing everything into `Optional.empty()`.

## 7. Pipeline with Nested Data: User and Contact Information

A very common case: obtaining a customer's email when we are **unsure whether the customer exists, whether a contact record exists, or whether an email exists**.

We model this with simple data classes:

```java
import java.util.Objects;
import java.util.Optional;

final class Contact {
    private final String email; // May be null at a legacy data boundary.

    Contact(String email) {
        this.email = email;
    }

    Optional<String> email() {
        return Optional.ofNullable(email);
    }
}

final class Customer {
    private final long id;
    private final Contact contact; // May be missing.

    Customer(long id, Contact contact) {
        this.id = id;
        this.contact = contact;
    }

    long id() {
        return id;
    }

    Optional<Contact> contact() {
        return Optional.ofNullable(contact);
    }
}
```

The getters `contact()` and `email()` return `Optional` by contract; internal storage uses nullable fields to illustrate a legacy data source. In a real system, fields can be replaced with a clearer immutable data model.

A repository storing users by ID:

```java
import java.util.Map;
import java.util.Optional;

final class CustomerRepository {
    private final Map<Long, Customer> customers;

    CustomerRepository(Map<Long, Customer> customers) {
        this.customers = new java.util.HashMap<>(customers);
    }

    Optional<Customer> findById(long id) {
        return Optional.ofNullable(customers.get(id));
    }
}
```

Now we write:

```java
static Optional<String> findNormalizedEmail(
        CustomerRepository repository,
        long customerId
) {
    return repository.findById(customerId)
            .flatMap(Customer::contact)
            .flatMap(Contact::email)
            .map(String::trim)
            .filter(email -> !email.isEmpty())
            .map(s -> s.toLowerCase(java.util.Locale.ROOT));
}
```

### 7.1. Why Use `flatMap` in the First Two Steps?

- `Customer::contact` returns `Optional<Contact>`, so `flatMap` is needed to keep one Optional layer.
- `Contact::email` returns `Optional<String>`, so `flatMap` is used again.
- `String::trim` returns `String`, so `map` is used.
- The condition `!email.isEmpty()` returns boolean to decide **whether to keep the string**, so `filter` is used.

If we used:

```java
Optional<Optional<Contact>> nested = repository
        .findById(customerId)
        .map(Customer::contact);
```

we would get `Optional<Optional<Contact>>`, making subsequent steps awkward to compose.

### 7.2. Cases Where the Pipeline Returns Empty

This pipeline returns `Optional.empty()` when:

- The repository has no customer with the requested ID.
- The customer exists, but has no `Contact`.
- The contact exists, but has no email.
- The email contains only whitespace after `trim`.

When a valid email exists, the result is the normalized email string. If **distinguishing the cause** is necessary, returning a plain `Optional<String>` is insufficient; a tagged result or specific error reporting is needed.

### 7.3. Immutability of `Optional` Does Not Extend to Inner Objects

`Optional<Customer>` offers no operation to "mutate the value inside" like modifying a list. However, if `Customer` or `Contact` has mutable state and is shared, external code can still mutate the wrapped object. **Optional does not copy or freeze the wrapped object**. For a pipeline to truly be easy to reason about and repeatable, input data must have an appropriately stable contract.

## 8. Simplifying Conditionals Without Calling `get()` Prematurely

A manual approach:

```java
String raw = loadNameOrNull();

if (raw == null) {
    return "Anonymous guest";
}

String trimmed = raw.trim();
if (trimmed.isEmpty()) {
    return "Anonymous guest";
}

return trimmed;
```

This is an illustrative method body where `loadNameOrNull()` represents an API returning a nullable value. We can write an equivalent form that expresses the missing-data model clearly:

```java
static String displayName(String raw) {
    return Optional.ofNullable(raw)
            .map(String::trim)
            .filter(s -> !s.isEmpty())
            .orElse("Anonymous guest");
}
```

We do not need `get()` before knowing whether a result remains present. `orElse` defines a **fallback value** at the end of the pipeline.

### 8.1. `orElse` and `orElseGet` Have Different Evaluation Costs

```java
Optional<String> name = Optional.of("Lan");

String a = name.orElse(createFallbackName());
String b = name.orElseGet(() -> createFallbackName());
```

Suppose `createFallbackName()` is a method constructing a fallback string:

- With `orElse(createFallbackName())`, **the argument expression is evaluated first** before invoking `orElse`, even when `name` already has a value.
- With `orElseGet(() -> createFallbackName())`, the supplier is only invoked **if the Optional is empty**.

When building the fallback is expensive or has side effects, this distinction is crucial. Still, the best practice is to avoid unnecessary side effects in default-value functions.

### 8.2. `orElseThrow` When Absence Is an Error at the Calling Layer

```java
Customer customer = repository.findById(customerId)
        .orElseThrow(() ->
                new java.util.NoSuchElementException(
                        "Customer not found: " + customerId
                )
        );
```

Here **"not found"** is no longer allowed to continue as an empty value: the calling layer decides to throw an exception with a clear message. This is a choice made at the **business boundary**, not a change in the nature of `Optional`.

### 8.3. `ifPresent` Is an Action Step, Not `map`

```java
findNormalizedEmail(repository, customerId)
        .ifPresent(email -> System.out.println(email));
```

`ifPresent` returns `void` and is suitable for **performing an action if a value is present**. It does not return `Optional<U>` to chain another step like `map`. If you want to transform the email into another string, use `map` first; perform I/O only in the final step when needed.

## 9. Pipeline Trace Table: Values and Callbacks

Suppose:

```java
Optional<String> source = Optional.of("  A  ");

Optional<Integer> result = source
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .map(String::length);
```

We have the chain:

```text
Optional["  A  "]
   |
   | map(trim)
   v
Optional["A"]
   |
   | filter(not empty)
   v
Optional["A"]
   |
   | map(length)
   v
Optional[1]
```

If the input is changed to `Optional.empty()`, every step preserves the empty state; value-processing callbacks are not invoked.

### 9.1. Empty Is a State Propagated Through the Pipeline

From the caller's point of view, this acts like a **structured control branch**:

```text
Present ──> execute step 1 ──> step 2 ──> result
Empty   ─────────────────────────────────> empty
                  (skip callbacks)
```

The strength of `Optional` is that transformation steps do not have to repeat "if null return null" and do not need to throw exceptions to represent ordinary missing data.

### 9.2. Callbacks Do Not Automatically Become Asynchronous

`Optional.map` and `Optional.flatMap` are **synchronous** operations on the `Optional` container. If a mapper returns `CompletableFuture<U>`:

```java
Optional<java.util.concurrent.CompletableFuture<String>> future =
        Optional.of("A")
                .map(code ->
                        java.util.concurrent.CompletableFuture
                                .completedFuture("SKU-" + code)
                );
```

The result is **`Optional<CompletableFuture<String>>`**; it does not automatically become `CompletableFuture<Optional<String>>`. Nor does `Optional.flatMap` accept a callback returning `CompletableFuture` when the target type requires `Optional<U>`. Coordinating these contexts requires dedicated asynchronous conversion or orchestration.

## 10. Functor Laws for `map` and Important Caveats

At the functional programming model level, `map` typically corresponds to **Functor** mapping. The two core laws are:

**Identity law:**

\[
\operatorname{map}(\operatorname{id})(m) = m.
\]

**Composition law:**

\[
\operatorname{map}(g)(\operatorname{map}(f)(m))
=\operatorname{map}(g\circ f)(m).
\]

If `m` is an `Optional<T>` and `f`, `g` are **pure, total functions that never return null**, these two laws express what we expect: transforming step-by-step or composing functions first yields the same observable result.

### 10.1. Identity Law

```java
import java.util.function.Function;

Optional<String> original = Optional.of("Lan");

Optional<String> mapped = original.map(
        Function.identity()
);

System.out.println(mapped.equals(original)); // true
```

`Optional.equals` compares **the inner value** (or both being empty), making it appropriate for value-based verification. Do not use `==` as an invariant check for `Optional`; it is a **value-based** object and should not rely on instance identity.

### 10.2. Composition Law When Mappers Do Not Return Null

```java
import java.util.function.Function;

Function<String, String> f = String::trim;
Function<String, Integer> g = String::length;

Optional<String> input = Optional.of("  Lan ");

Optional<Integer> steps = input.map(f).map(g);
Optional<Integer> combined = input.map(
        f.andThen(g)
);

System.out.println(steps.equals(combined)); // true
```

In this example, `trim` always returns a non-null `String` for valid input; `length` returns an `int` boxed to `Integer`. No external state is mutated and no unexpected exceptions occur.

### 10.3. Trap: Java's `map` Automatically Converts Null Results to Empty

Consider two functions:

```java
Function<String, String> returnNull = s -> null;
Function<String, String> acceptNull = s ->
        s == null ? "fallback" : "actual";

Optional<String> source = Optional.of("A");

Optional<String> steps = source
        .map(returnNull)
        .map(acceptNull);

Optional<String> combined = source.map(
        returnNull.andThen(acceptNull)
);

System.out.println(steps);    // Optional.empty
System.out.println(combined); // Optional[fallback]
```

The two results are **not equal**: the first path turns null into empty mid-pipeline, so `acceptNull` is never called; the second path performs ordinary Java function composition, passing null into `acceptNull` and producing `"fallback"` before `Optional.map` wraps the outcome.

Therefore, **you cannot invoke the Functor laws unconditionally for arbitrary Java `Function`s that return null on `Optional.map`**. To reason using the laws, constrain the function domain appropriately (especially **non-null returns**) with no side effects or exceptions altering observability.

## 11. Monad Laws for `flatMap`

`flatMap` in Java connects to the **Monad** view of optional values: it allows chaining a function `T → Optional<U>` while maintaining a single `Optional` layer.

With unit function `pure(x) = Optional.of(x)` for non-null `x`, and functions `f`, `g` that are **pure, total, and always return a non-null Optional**, we expect:

1. **Left identity:** `pure(x).flatMap(f) == f(x)`.
2. **Right identity:** `m.flatMap(pure) == m`.
3. **Associativity:** `m.flatMap(f).flatMap(g) == m.flatMap(x -> f(x).flatMap(g))`.

Here `==` denotes **value equality**, not Java's reference-comparison `==` operator.

### 11.1. Left Identity

```java
import java.util.function.Function;

Function<Integer, Optional<Integer>> positive = n ->
        n > 0 ? Optional.of(n) : Optional.empty();

Optional<Integer> left = Optional.of(7).flatMap(positive);
Optional<Integer> right = positive.apply(7);

System.out.println(left.equals(right)); // true
```

### 11.2. Right Identity

```java
Optional<Integer> m = Optional.of(7);

Optional<Integer> same = m.flatMap(Optional::of);

System.out.println(same.equals(m)); // true
```

For `Optional.empty()`, `flatMap` also returns empty without calling the mapper. There is no `null` inside a present Optional, so `Optional::of` safely receives the value when invoked via `flatMap`.

### 11.3. Associativity Law

```java
Function<String, Optional<Integer>> parse =
        s -> parseInteger(s);

Function<Integer, Optional<Integer>> onlyPositive = n ->
        n > 0 ? Optional.of(n) : Optional.empty();

Optional<String> input = Optional.of("12");

Optional<Integer> left = input
        .flatMap(parse)
        .flatMap(onlyPositive);

Optional<Integer> right = input.flatMap(
        s -> parse.apply(s).flatMap(onlyPositive)
);

System.out.println(left.equals(right)); // true
```

These laws allow regrouping **computations that may lack a value**, letting us write long pipelines without tracking how many presence checks wrap each step.

### 11.4. When Do the Laws Stop Guaranteeing Behavior?

If `flatMap` receives a mapper returning `null`, Java throws `NullPointerException` rather than treating it as empty. If a mapper writes logs, increments global variables, reads the clock, or throws exceptions, an algebraic rewrite can change observable behavior. Thus, the Functor/Monad connection here is a **conditional reasoning model**, not an automatic purity verifier in Java.

## 12. `filter` and Condition Conjunction Laws

With pure predicates `p` and `q`:

```java
Optional<Integer> value = Optional.of(12);

Optional<Integer> steps = value
        .filter(n -> n > 0)
        .filter(n -> n % 2 == 0);

Optional<Integer> combined = value.filter(
        n -> n > 0 && n % 2 == 0
);

System.out.println(steps.equals(combined)); // true
```

The two forms can be viewed as equivalent regarding **values kept or discarded**. This technique is useful for **splitting conditions into small, easily testable functions**, then combining them at the use site.

### 12.1. Condition Order Can Still Matter

```java
Optional<String> result = Optional.of("test@example.com")
        .filter(s -> !s.isEmpty())
        .filter(s -> s.contains("@"));
```

If the first condition returns false, the second is not called. For pure boolean values, they can be combined with `&&`. But if predicates have side effects or throw errors, reordering predicates can change the **order of side effects or exception timing**.

### 12.2. A Null Predicate Is Not an "Always-False Condition"

```java
// Throws NullPointerException:
// Optional.empty().filter(null);
```

Java validates that the predicate parameter is non-null; similarly, `map(null)` and `flatMap(null)` are invalid ways to express "skip step". **The lambda/method reference must be a valid callback object**, even when the Optional is empty.

## 13. When Should `Optional` Not Be Used?

`Optional` is a tool for representing absence, not a universal solution for every conditional case.

### 13.1. Do Not Use Empty to Hide All Errors

```java
static Optional<String> unsafeLookup(String id) {
    try {
        return Optional.of(remoteServiceCall(id));
    } catch (Exception ex) {
        return Optional.empty(); // Hides all system errors.
    }
}
```

This snippet is a **counterexample**: `remoteServiceCall` represents a hypothetical network API. If the failure is a timeout, permission denial, or programming bug, returning empty misleads the caller into thinking the record simply does not exist.

A better policy can be:

- `Optional<T>` for cases where **not found is normal**.
- `Result<T,E>`/`Either<E,T>` for expected errors with causes that require handling.
- Exceptions for unexpected or technical errors according to library contracts.

### 13.2. Do Not Use `Optional<List<T>>` When Only "Empty" and "Non-Empty" Exist

If a query method can always return **a list**, and "no elements" is simply an empty list, the signature:

```java
List<Customer> findActiveCustomers();
```

is usually simpler than:

```java
Optional<List<Customer>> findActiveCustomers();
```

However, if the application needs to distinguish "list not loaded yet" from "loaded and empty", `Optional<List<T>>` can carry genuine meaning. The choice depends on the data domain, not an absolute ban.

### 13.3. Do Not Overuse `Optional` as Fields or Parameters Everywhere

`Optional` was specifically designed in Java to be useful as a **return type** of methods needing to signal no result. It is not always suitable for storing in every field, passing into every constructor, serializing to JSON, or serving as a key in a data model.

If your framework, mapping/serialization library, or API contract has clear conventions, follow them; avoid mechanically converting every nullable field into `Optional<T>` without checking compatibility and simplicity.

### 13.4. `Optional` Does Not Make the Inner Object Immutable

```java
import java.util.ArrayList;
import java.util.List;

List<String> shared = new ArrayList<>();
Optional<List<String>> wrapped = Optional.of(shared);

shared.add("A");

System.out.println(wrapped.get()); // [A]
```

Optional's value-based nature does not make `ArrayList` immutable. When a snapshot is required, **copy the data into an appropriate structure** before wrapping it.

## 14. Integration with the Stream API

A list of optional results may contain several `Optional.empty()` entries:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

List<String> rawIds = Arrays.asList("10", "abc", "30");

List<Optional<Integer>> parsed = rawIds.stream()
        .map(s -> parseInteger(s))
        .collect(Collectors.toList());
```

To **keep successfully parsed values and drop empty ones**, the syntax depends on the Java version.

### 14.1. Java 8: Filter Present Then Unwrap

```java
List<Integer> numbers = rawIds.stream()
        .map(s -> parseInteger(s))
        .filter(Optional::isPresent)
        .map(Optional::get)
        .collect(Collectors.toList());

System.out.println(numbers); // [10, 30]
```

Here `get()` is only called **after `filter(Optional::isPresent)` in the same pipeline**, so values reaching it are present. Even so, this pattern is somewhat verbose and `get()` should not be separated from the presence guard without an equivalent guarantee.

### 14.2. Java 9 and Later: `Optional.stream()`

Since **Java 9**, `Optional.stream()` converts:

```text
Optional.of(x)  -> Stream.of(x)
Optional.empty  -> Stream.empty()
```

Therefore:

```java
List<Integer> numbers = rawIds.stream()
        .map(s -> parseInteger(s))
        .flatMap(Optional::stream)
        .collect(Collectors.toList());

System.out.println(numbers); // [10, 30]
```

Note: `flatMap` here is **`Stream.flatMap`**, not `Optional.flatMap`. Both express chaining/flattening a container layer, but they operate on **two different container types**:

- `Optional.flatMap` takes `T → Optional<U>`.
- `Stream.flatMap` takes `T → Stream<U>`.

`Optional.stream()` producing a 0- or 1-element Stream connects these two worlds cleanly.

### 14.3. If Missing Data Is an Error, Do Not Silently Drop Elements

The example above drops `"abc"` and keeps only `10` and `30`. That fits a requirement like "collect all valid values". If the requirement is "every ID in the file must be valid", dropping `abc` loses the error location and can mask input errors. In that case, return **validation results with errors** or fail with a clearly described error.

## 15. Java 8, Java 9, and Java 11: Related APIs

| API | Version | Role |
|---|---|---|
| `Optional.map`, `flatMap`, `filter` | Java 8 | Transform, chain optional steps, filter |
| `Optional.of`, `ofNullable`, `empty` | Java 8 | Create optional values |
| `Optional.isPresent`, `ifPresent`, `get` | Java 8 | Check and consume |
| `Optional.orElse`, `orElseGet`, `orElseThrow(Supplier)` | Java 8 | Fallback or throw error |
| `Optional.stream` | Java 9 | Convert Optional to a 0/1-element Stream |
| `Optional.or(Supplier<Optional<T>>)` | Java 9 | Lazily supply a fallback Optional |
| `Optional.ifPresentOrElse` | Java 9 | Two action branches for present/absent |
| `Optional.isEmpty` | Java 11 | Check empty state |
| Zero-argument `Optional.orElseThrow()` | Java 10 | Unwrap or throw `NoSuchElementException` |

**Do not confuse** Java 11's `Optional.isEmpty()` with the older `String.isEmpty()`, and do not use `Optional.stream()` in code targeting Java 8 without an equivalent fallback.

### 15.1. `or` vs `orElse`

Since Java 9:

```java
Optional<String> primary = Optional.empty();

Optional<String> fallback = primary.or(
        () -> Optional.of("guest")
);

System.out.println(fallback); // Optional[guest]
```

`or` returns **an Optional**, without unwrapping the container; the supplier is only invoked if the original Optional is empty and must return a **non-null Optional**. Conversely, `orElse` returns a `T` value and its fallback expression is evaluated according to Java's normal method-call rules.

## 16. Testing `map`, `flatMap`, and `filter`

When writing APIs using Optional, do not test only the "happy path". At minimum, test:

1. **Present:** mapper is called with the right value.
2. **Absent:** callback does not run, result remains empty.
3. **`map` returns null:** result is empty.
4. **`flatMap` returns empty:** result is empty, no nested Optionals.
5. **`flatMap` returns null:** Java throws `NullPointerException`.
6. **`filter` returns false:** value is dropped; true keeps it.
7. **Callback throws:** exception propagates outward, not turned into empty unexpectedly.
8. **No unintended side effects:** does not call repositories or send notifications once the pipeline is empty.

### 16.1. Testing That a Transformation Step Is Skipped When Empty

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

Optional<Integer> result = Optional.<String>empty()
        .map(s -> {
            calls.incrementAndGet();
            return s.length();
        });

if (result.isPresent() || calls.get() != 0) {
    throw new AssertionError("Callback must be skipped");
}
```

In tests, the counter is an **observation tool**. It is not a recommendation to write callbacks with side effects in business logic.

### 16.2. Testing That `flatMap` Does Not Nest Optionals

```java
Optional<Integer> parsed = Optional.of("5")
        .flatMap(s -> parseInteger(s));

if (!parsed.equals(Optional.of(5))) {
    throw new AssertionError("Incorrect parse result");
}
```

### 16.3. Testing the Composition Law and Null Difference

```java
Optional<String> input = Optional.of("  A  ");

Optional<Integer> a = input
        .map(String::trim)
        .map(String::length);

Optional<Integer> b = input.map(
        s -> s.trim().length()
);

if (!a.equals(b)) {
    throw new AssertionError("Composition law violated");
}
```

This comparison holds for pure functions always returning appropriate values. In the Functor section, we saw a case intentionally returning `null` that broke equivalence under Java `Optional.map`.

### 16.4. Proactively Testing the Null Mapper Return Case

```java
boolean rejected = false;

try {
    Optional.of("A").flatMap(s -> null);
} catch (NullPointerException expected) {
    rejected = true;
}

if (!rejected) {
    throw new AssertionError("flatMap must reject null Optional");
}
```

This test verifies the **API contract**, not a suggestion to return null from a method declared to return `Optional<T>`.

## 17. Common Mistakes

| Mistake | Why it is wrong or unclear | Better approach |
|---|---|---|
| `optional.map(f)` with `f: T → Optional<U>` left nested | Creates `Optional<Optional<U>>` | Use `flatMap(f)` |
| `flatMap(x -> null)` to represent absence | Violates contract, throws `NullPointerException` | Return `Optional.empty()` |
| Thinking `map` turns all errors into empty | Exceptions from callbacks still throw | Handle errors via dedicated contract |
| Calling `get()` right after every step | Can throw `NoSuchElementException` | Chain pipeline; consume at boundary |
| Using `filter` when rejection reason is needed | Empty carries no reason | Use validation/`Result` |
| `orElse(expensiveFallback())` when usually present | Fallback evaluated before the call | Use `orElseGet` when laziness is needed |
| Putting I/O inside `map` just for brevity | Callback has side effects, hard to reason about | Separate transform step from I/O step |
| Believing `Optional<T>` makes `T` immutable | Inner object can still be mutable | Defensive copy or value object |
| Using `Optional` for every field/collection | Unnecessarily complicates APIs | Choose based on data-domain contract |
| Applying Functor laws regardless of null returns | `map` applies `ofNullable` semantics at each step | Use total, pure, non-null functions |

### 17.1. A Very Short Rule to Remember

```text
Input is Optional<T>:

T -> U             use map
T -> Optional<U>   use flatMap
T -> boolean       use filter to keep/drop T
```

If an API does not fit these three shapes, recheck **the callback type and desired result type** before forcing it into an Optional pipeline.

## 18. Self-Check Exercises

**Question 1.** Distinguish `Optional.of(null)` and `Optional.ofNullable(null)`. What is the result of each call?

**Question 2.** Given `Optional<String> text = Optional.of("  Java  ")`, use `map` to return `Optional<Integer>` containing the string length after `trim`.

**Question 3.** `Optional<String> x = Optional.empty()`. Is the callback in `x.map(s -> s.length())` invoked? Why?

**Question 4.** Given `parseInteger(String): Optional<Integer>`, why does `raw.map(s -> parseInteger(s))` create a nested type? Write the fix.

**Question 5.** What does `Optional.of("A").map(s -> null)` return? Compare it with `Optional.of("A").flatMap(s -> null)`.

**Question 6.** Given `Optional<Integer> score = Optional.of(85)`, write a pipeline keeping only numbers in 0..100 that are greater than or equal to 60.

**Question 7.** Why is `filter(s -> s.contains("@"))` unsuitable when the system must distinguish "email missing" from "malformed email"?

**Question 8.** A method `findCustomer(id)` returns `Optional<Customer>`; `Customer.contact()` returns `Optional<Contact>`; `Contact.email()` returns `Optional<String>`. Write a pipeline to get the trimmed email without creating nested Optionals.

**Question 9.** Does `Optional.of("abc").map(Integer::parseInt)` return empty? If not, what happens?

**Question 10.** How do `present.orElse(createFallback())` and `present.orElseGet(() -> createFallback())` differ when `present` already holds a value?

**Question 11.** Why can `m.map(f).map(g) == m.map(g ∘ f)` **fail to hold** when `f` returns null and `g` handles null?

**Question 12.** State the three main Monad laws for `flatMap` assuming pure callbacks returning valid Optionals.

**Question 13.** Given `Stream<String>`, parse each string into `Optional<Integer>`. In Java 9+, state how to keep only successfully parsed numbers without using `Optional.get()`.

**Question 14.** Does `Optional.map` make a network call inside the mapper a pure function? Explain.

**Question 15.** If you only need to return a possibly empty customer list, why is `List<Customer>` usually clearer than `Optional<List<Customer>>`?

**Question 16.** Does `Optional.empty().filter(null)` treat null as a predicate returning false? How should this be distinguished from skipping a callback on an empty Optional?

<details>
<summary>Suggested Answers</summary>

1. `Optional.of(null)` throws `NullPointerException`; `Optional.ofNullable(null)` returns `Optional.empty()`.
2. `text.map(String::trim).map(String::length)`, yielding `Optional[4]`.
3. No; an empty Optional stays empty and does not call the value-mapping function.
4. `map` wraps the `Optional<Integer>` result inside an outer Optional. Use `raw.flatMap(s -> parseInteger(s))`.
5. `map` returns `Optional.empty()` because of its `ofNullable` semantics. `flatMap` throws `NullPointerException` because the mapper failed to return a valid Optional.
6. `score.filter(n -> n >= 0).filter(n -> n <= 100).filter(n -> n >= 60)`.
7. Both cases become empty; no distinguishing information remains. A validation result type carrying reasons is needed.
8. `findCustomer(id).flatMap(Customer::contact).flatMap(Contact::email).map(String::trim)`, optionally followed by `filter(s -> !s.isEmpty())`.
9. No. `Integer.parseInt("abc")` throws `NumberFormatException`, and `map` does not catch it.
10. `orElse` evaluates the fallback eagerly when calling the method even though the result is unused; `orElseGet` invokes the supplier only when the Optional is empty.
11. `map(f)` turns null into empty right away, so `g` is never called; composing `g(f(x))` passes null to `g`, which can return a non-empty value.
12. Left identity `pure(x).flatMap(f) = f(x)`; right identity `m.flatMap(pure) = m`; associativity `m.flatMap(f).flatMap(g) = m.flatMap(x -> f(x).flatMap(g))`, with equality interpreted by value.
13. `stream.map(s -> parseInteger(s)).flatMap(Optional::stream)` (Java 9+). This combines `Stream.flatMap` with `Optional.stream`.
14. No. The mapper can still perform network calls or mutate state; Optional only manages the present/absent branches.
15. An empty list already expresses "no elements". Only add an outer Optional if you need to distinguish **no list** from **a list that is empty**.
16. No. A null predicate argument is rejected with `NullPointerException` even if the Optional is empty. Only when a callback is **valid** is it skipped on an empty Optional.

</details>

## Takeaways

- **`map`** transforms `Optional<T>` to `Optional<U>` when the callback returns `U`; if the callback returns `null`, the result becomes empty.
- **`flatMap`** chains a `T → Optional<U>` callback without producing `Optional<Optional<U>>`; the callback must return a non-null `Optional`.
- **`filter`** keeps the value if the predicate holds, or turns it into empty if false; it does not record why the value was dropped.
- When an Optional is empty, **valid** callbacks to `map`, `flatMap`, and `filter` are not invoked; if a valid callback runs and throws an exception, the exception still propagates.
- **Functor/Monad** laws are useful for reasoning about pipelines built from **pure, total functions returning neither null nor null Optionals**; for Java's `Optional.map`, keep its `ofNullable` rule in mind.
- `Optional` expresses **missing values**, not a general error-handling system. Choose structured error types when callers need to know **why** an operation failed.
