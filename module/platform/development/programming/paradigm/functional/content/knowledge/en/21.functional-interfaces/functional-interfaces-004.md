# Predicate, BiPredicate, and Representing Conditions

## Learning Objectives

In Java, a condition does not have to be hardcoded inside an `if` statement. We can **represent a condition as a function**, pass the condition to a higher-order function, combine multiple conditions into larger rules, and test each condition separately. Two key functional interfaces in `java.util.function` are **`Predicate<T>`** and **`BiPredicate<T, U>`**.

`Predicate<T>` takes one argument of type `T` and returns `boolean`. `BiPredicate<T, U>` takes two arguments of types `T` and `U` and returns `boolean`. Both provide logical combinators that express filtering, validation, authorization, and business rules in a functional style.

After this lesson, learners will be able to:

- Accurately read the signatures of `Predicate<T>`, `BiPredicate<T, U>`, and the SAM `test`.
- Write conditions using lambdas or method references, distinguishing them from immediate function invocations.
- Use `and`, `or`, `negate`, and `Predicate.isEqual`; explain **short-circuit evaluation**.
- Recognize when `BiPredicate` is needed to express a relation between two values and when to fix an argument to use `Predicate`.
- Apply conditions with `Stream.filter`, `anyMatch`, `allMatch`, `noneMatch`, `Optional.filter`, and `Collection.removeIf`.
- Understand logical laws when conditions are **pure functions**, along with limitations caused by `null`, exceptions, mutable state, and side effects.
- Design small, named, composable conditions; distinguish **true/false results** from **error explanation details**.

> The code snippets target **Java 8 and above** unless another version is noted. Logical compositions are examined primarily for **pure, deterministic predicates that return normally on valid inputs**. Do not apply algebraic transformations while ignoring side effects or exceptions.

## 1. From Boolean Expressions to Condition-Representing Functions

Consider a simple rule: only accept product quantities between 1 and 10.

Direct approach:

```java
int quantity = 5;
boolean valid = quantity >= 1 && quantity <= 10;
```

When a condition is used only once, a boolean expression like the above can be completely appropriate. However, if the same condition is needed across input validation, batch processing, and unit tests, we can **encapsulate it as a function**:

```java
Predicate<Integer> validQuantity =
    quantity -> quantity >= 1 && quantity <= 10;

System.out.println(validQuantity.test(5));  // true
System.out.println(validQuantity.test(12)); // false
```

Then:

```text
Already-computed condition:
  boolean valid = ...;      // A single true/false result

Condition as a function:
  Predicate<Integer> p;     // A rule that can accept many inputs
  p.test(5);                // Apply the rule to a specific value
```

The difference is that **`Predicate<Integer>` is a value representing behavior**. We can pass it to `filter`, supply it to a test suite, combine it with other predicates, or name it according to its business meaning.

In Functional Programming thinking, this exemplifies using **functions as first-class values** (*first-class function*) and **higher-order functions** (*higher-order function*).

## 2. `Predicate<T>`: One Input, One Boolean Result

`Predicate<T>` belongs to the `java.util.function` package. Its single abstract method (SAM) has the signature:

```java
boolean test(T value);
```

Conceptual notation:

```text
Predicate<T> ≈ T → Boolean
```

`T` is the input type; the return type of `test` is always primitive `boolean`.

### 2.1. Writing with a Lambda

```java
import java.util.function.Predicate;

Predicate<String> hasText =
    text -> text != null && !text.trim().isEmpty();

hasText.test(" Java "); // true
hasText.test("   ");    // false
hasText.test(null);     // false
```

This is a function that can be tested across many different inputs. Putting `text != null` on the left-hand side of `&&` avoids calling `trim()` when `text` is `null`.

The function signature reads:

```text
hasText : String → boolean
```

### 2.2. Writing with a Method Reference

If the condition simply calls an existing method, we can use `::`:

```java
Predicate<String> nonNull = java.util.Objects::nonNull;
Predicate<String> empty = String::isEmpty;

nonNull.test("x"); // true
nonNull.test(null); // false

empty.test("");     // true
empty.test("abc");  // false
```

`Objects::nonNull` is a **static method reference**; `String::isEmpty` is an **unbound instance method reference**: the argument passed to `test` becomes the receiver of `isEmpty()`.

`String::isEmpty` **does not check for `null` on its own**. Calling `empty.test(null)` throws `NullPointerException`; to accept `null`, add an appropriate guard condition.

### 2.3. A Predicate Is Not a Fixed Boolean

```java
boolean greaterThanTen = 15 > 10;  // Already-evaluated value

Predicate<Integer> isGreaterThanTen = n -> n > 10;

isGreaterThanTen.test(15); // true
isGreaterThanTen.test(4);  // false
```

Predicates allow **deferring evaluation of a condition until an input is provided**. However, when `test` is called still depends on the consuming API. For instance, `Stream.filter` normally processes elements when a terminal operation runs; a direct call `predicate.test(x)` evaluates immediately.

## 3. Functional Interfaces and Type Compatibility

`Predicate<T>` is a **functional interface**: it has one primary abstract method `test(T)`, so Java can use a lambda or method reference as an implementation.

```java
@FunctionalInterface
interface Rule<T> {
    boolean accepts(T value);
}

Rule<String> a = text -> text.length() >= 3;
Predicate<String> b = text -> text.length() >= 3;
```

Both express a condition on `String`, yet `Rule<String>` and `Predicate<String>` are **two distinct interfaces**. They are not automatically interchangeable everywhere merely because their methods share the same signature; an adapter can be created:

```java
static <T> Predicate<T> asPredicate(Rule<T> rule) {
    return rule::accepts;
}
```

### 3.1. Target Typing of Lambdas

```java
Predicate<Integer> even = n -> n % 2 == 0;
```

The compiler infers `n` is `Integer` from the **target type** `Predicate<Integer>`. However:

```java
// var even = n -> n % 2 == 0;
// Java cannot infer a standalone type for a lambda like this.
```

You can write the parameter type explicitly:

```java
Predicate<Integer> evenExplicit =
    (Integer n) -> n % 2 == 0;
```

This is particularly useful when overloads or generics make it difficult for the compiler to select the right target type.

### 3.2. `Predicate<T>` vs `Function<T, Boolean>`

```java
Predicate<String> isShort =
    text -> text.length() < 10;

Function<String, Boolean> alsoShort =
    text -> text.length() < 10;
```

Both can check a condition, yet their APIs differ:

| Type | SAM | Returns | Purpose |
| --- | --- | --- | --- |
| `Predicate<T>` | `boolean test(T)` | Primitive `boolean` | Condition; provides `and`, `or`, `negate` |
| `Function<T, Boolean>` | `Boolean apply(T)` | Wrapper `Boolean` | General-purpose transformation function |
| `BooleanSupplier` | `boolean getAsBoolean()` | Primitive `boolean` | Zero-argument condition |
| `BiPredicate<T,U>` | `boolean test(T,U)` | Primitive `boolean` | Condition depending on two arguments |

`Function<T, Boolean>` requires calling `apply` and lacks direct condition combinators such as `Predicate.and`. It can also return `null` because `Boolean` is a reference type, whereas `Predicate.test` returns `boolean` and cannot produce `null`.

**Choose `Predicate` when the primary purpose is answering a true/false question.** It expresses intent and aligns with many APIs such as `Stream.filter`.

## 4. Combining Conditions with `and`, `or`, and `negate`

`Predicate<T>` provides default methods:

```java
Predicate<T> and(Predicate<? super T> other);
Predicate<T> or(Predicate<? super T> other);
Predicate<T> negate();
```

These three methods **return a new predicate**; they do not run `test` immediately when composing.

### 4.1. AND: Every Condition Must Be True

```java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> atMostTen = n -> n <= 10;

Predicate<Integer> validQuantity =
    positive.and(atMostTen);

validQuantity.test(5);  // true
validQuantity.test(0);  // false
validQuantity.test(20); // false
```

Equivalent result semantics:

```text
positive.and(atMostTen)

x → positive.test(x) && atMostTen.test(x)
```

### 4.2. OR: At Least One Condition Is True

```java
Predicate<String> isAdmin = "admin"::equals;
Predicate<String> isOwner = "owner"::equals;

Predicate<String> elevatedRole =
    isAdmin.or(isOwner);

elevatedRole.test("admin"); // true
elevatedRole.test("owner"); // true
elevatedRole.test("guest"); // false
```

`"admin"::equals` is a **bound instance method reference** on the string `"admin"`. Choosing a non-null literal as the receiver also handles `null` arguments safely: `"admin".equals(null)` returns `false`.

### 4.3. NOT: Negating a Condition

```java
Predicate<String> nonNull = java.util.Objects::nonNull;
Predicate<String> isNull = nonNull.negate();

isNull.test(null); // true
isNull.test("An"); // false
```

In Java 11 and later, there is also the static helper `Predicate.not(...)`, which is handy when passing to APIs:

```java
// Java 11+:
List<String> nonEmpty = names.stream()
    .filter(Predicate.not(String::isEmpty))
    .collect(Collectors.toList());
```

In Java 8, write:

```java
List<String> nonEmpty = names.stream()
    .filter(((Predicate<String>) String::isEmpty).negate())
    .collect(Collectors.toList());

// Or more simply:
List<String> nonEmptyAgain = names.stream()
    .filter(s -> !s.isEmpty())
    .collect(Collectors.toList());
```

In the example above, `names` must not contain `null` before using `String::isEmpty`. If `null`s may be present, filter with `Objects::nonNull` first or create a predicate that already handles `null`.

## 5. Short-Circuit Evaluation: Call Order Is Part of Behavior

For `p.and(q)`, Java evaluates `p.test(x)` first; only if it returns `true` does it evaluate `q.test(x)`. For `p.or(q)`, `q` runs only if `p` returns `false`. This is the **short-circuit evaluation** mechanism.

### 5.1. AND Guards Steps Requiring Preconditions

```java
Predicate<String> nonNull = java.util.Objects::nonNull;
Predicate<String> nonBlank =
    nonNull.and(s -> !s.trim().isEmpty());

nonBlank.test(null);    // false, does not call trim()
nonBlank.test("  ");    // false
nonBlank.test("Java");  // true
```

If reversed:

```java
Predicate<String> unsafe =
    ((Predicate<String>) (s -> !s.trim().isEmpty()))
        .and(java.util.Objects::nonNull);

// unsafe.test(null) throws NullPointerException
// because the trim() check runs first.
```

**AND is commutative with respect to boolean result when predicates are pure, total, and take the same input**, yet changing call order can alter failure behavior or side effects in real Java code.

### 5.2. OR Can Skip the Second Condition

```java
List<String> trace = new ArrayList<>();

Predicate<Integer> first = n -> {
    trace.add("first");
    return n > 0;
};

Predicate<Integer> second = n -> {
    trace.add("second");
    return n % 2 == 0;
};

boolean accepted = first.or(second).test(3);
// accepted = true
// trace = ["first"]
```

Here `second` does not run. If flipped to `second.or(first)`, `trace` can contain `["second", "first"]` on the same input. The boolean result may be identical, yet **the observable log differs**.

### 5.3. `negate` Does Not Change Ordering on Its Own

```java
Predicate<Integer> isEven = n -> n % 2 == 0;
Predicate<Integer> isOdd = isEven.negate();

isOdd.test(3); // true
isOdd.test(4); // false
```

`negate` negates the result of the original predicate. It does not make the check pure, nor does it catch exceptions thrown by the original predicate.

## 6. Logical Laws for Reasoning About Predicates

When `p`, `q`, and `r` are **pure predicates with deterministic results over the input domain**, standard boolean laws can be used for refactoring.

Let `T` be the always-true predicate and `F` be the always-false predicate:

```text
T(x) = true
F(x) = false
```

Some laws:

| Law | Equation by boolean value |
| --- | --- |
| Identity of AND | `p AND T ≈ p` |
| Identity of OR | `p OR F ≈ p` |
| Annihilation of AND | `p AND F ≈ F` |
| Annihilation of OR | `p OR T ≈ T` |
| Double negation | `NOT (NOT p) ≈ p` |
| De Morgan 1 | `NOT (p AND q) ≈ (NOT p) OR (NOT q)` |
| De Morgan 2 | `NOT (p OR q) ≈ (NOT p) AND (NOT q)` |
| Associativity of AND | `(p AND q) AND r ≈ p AND (q AND r)` |
| Associativity of OR | `(p OR q) OR r ≈ p OR (q OR r)` |

Example:

```java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

Predicate<Integer> notBoth =
    positive.and(even).negate();

Predicate<Integer> eitherFails =
    positive.negate().or(even.negate());

// For every integer n, both predicates yield the same boolean.
```

### 6.1. Always-True and Always-False Functions

```java
Predicate<String> alwaysTrue = ignored -> true;
Predicate<String> alwaysFalse = ignored -> false;

Predicate<String> nonEmpty = s -> !s.isEmpty();

nonEmpty.and(alwaysTrue).test("x");  // true
nonEmpty.or(alwaysFalse).test("");   // false
```

`alwaysTrue` and `alwaysFalse` can serve as **neutral elements** when designing dynamic filters. For example, start with `ignored -> true` and successively chain required conditions using `and`.

### 6.2. When Should You Not Simplify Solely by Boolean Value?

Consider `p.and(alwaysFalse)`. Regarding **return value**, it is always false if `p` completes normally. Yet Java still calls `p.test(x)` **before** getting false from `alwaysFalse`:

```java
Predicate<Integer> p = n -> {
    System.out.println("checked");
    return n > 0;
};

Predicate<Integer> combined = p.and(ignored -> false);

combined.test(5); // Prints "checked" before returning false.
```

Replacing the entire `combined` with `ignored -> false` removes the log line. If `p` throws an exception, the two versions also differ in whether an error is thrown.

Therefore, equations using `≈` must be understood as **equivalence under the chosen semantics**. In the pure-function core, we mainly observe boolean values; in areas with side effects or errors, those observations must be preserved when refactoring.

### 6.3. Do Not Confuse Associativity with Reordering

```text
(p AND q) AND r ≈ p AND (q AND r)
```

In normal cases, both groupings preserve the same **evaluation order p, q, r** with short-circuiting. However:

```text
p AND q   versus   q AND p
```

is **reordering**. It can change the order of side effects, exceptions, and execution cost. Do not use associativity as a justification to swap two predicates arbitrarily.

## 7. `BiPredicate<T, U>`: Expressing Conditions on Two Values

`BiPredicate<T, U>` has the SAM:

```java
boolean test(T first, U second);
```

Conceptual notation:

```text
BiPredicate<T, U> ≈ (T, U) → Boolean
```

It fits conditions with **two independent input roles**, such as:

- Does a text start with a given prefix?
- Does a user have permission to perform a specific action?
- Is an order's price below a passed-in threshold?
- Are two strings equal under a comparison rule?

### 7.1. Two-Parameter Lambdas

```java
BiPredicate<String, String> startsWith =
    (text, prefix) -> text.startsWith(prefix);

startsWith.test("Functional", "Fun"); // true
startsWith.test("Functional", "Java"); // false
```

Here `text` and `prefix` are supplied **at the time `test` is called**. Unlike a `Predicate<String>` with a fixed prefix, the same `BiPredicate` can test against many prefixes.

### 7.2. Matching Method References

```java
BiPredicate<String, String> startsWith =
    String::startsWith;

BiPredicate<String, String> equalsIgnoreCase =
    String::equalsIgnoreCase;

startsWith.test("Java", "Ja"); // true
equalsIgnoreCase.test("An", "an"); // true
```

Both are **unbound instance method references**:

```text
String::startsWith

(text, prefix) -> text.startsWith(prefix)
```

The first argument acts as the receiver; the second argument is passed to the `startsWith` method.

### 7.3. `BiPredicate` Is Not `BiFunction<T,U,Boolean>`

```java
BiPredicate<String, String> same =
    String::equalsIgnoreCase;

BiFunction<String, String, Boolean> sameAsFunction =
    (a, b) -> a.equalsIgnoreCase(b);
```

Both describe a boolean relation, yet `BiPredicate.test` returns primitive `boolean` and has the combinators `and`, `or`, `negate`. `BiFunction.apply` returns generic `Boolean`, which can incur boxing and lacks built-in condition-combining APIs.

**Specialized methods express intent:** a true/false relation between two values should be represented with `BiPredicate` when appropriate.

## 8. Composing `BiPredicate` and Controlling Check Order

`BiPredicate<T, U>` also provides:

```java
BiPredicate<T, U> and(
    BiPredicate<? super T, ? super U> other
);

BiPredicate<T, U> or(
    BiPredicate<? super T, ? super U> other
);

BiPredicate<T, U> negate();
```

The semantics mirror `Predicate`, except each check receives **the same pair of inputs**.

### 8.1. Example: Checking a Number Within a Range

```java
BiPredicate<Integer, Integer> lessThan =
    (value, limit) -> value < limit;

BiPredicate<Integer, Integer> nonNegative =
    (value, ignoredLimit) -> value >= 0;

BiPredicate<Integer, Integer> withinLimit =
    nonNegative.and(lessThan);

withinLimit.test(5, 10);  // true
withinLimit.test(-1, 10); // false
withinLimit.test(11, 10); // false
```

Both predicates take `(value, limit)`. The second predicate ignores `limit`, yet it must still have the two-parameter signature in order to compose.

### 8.2. Example: Access Control Model

```java
enum Action {
    READ, WRITE, DELETE
}

final class Account {
    final boolean active;
    final boolean admin;

    Account(boolean active, boolean admin) {
        this.active = active;
        this.admin = admin;
    }
}

BiPredicate<Account, Action> activeAccount =
    (account, action) -> account.active;

BiPredicate<Account, Action> allowedAction =
    (account, action) ->
        action == Action.READ || account.admin;

BiPredicate<Account, Action> canPerform =
    activeAccount.and(allowedAction);

Account member = new Account(true, false);
Account admin = new Account(true, true);

canPerform.test(member, Action.READ);   // true
canPerform.test(member, Action.DELETE); // false
canPerform.test(admin, Action.DELETE);  // true
```

`BiPredicate<Account, Action>` expresses the relation accurately: **permission depends not only on the user, but also on the action**.

This model only illustrates composing conditions. Real authorization systems also involve roles, resource objects, account states, tenants, deny-by-default policies, and dynamically updated permission data. Do not treat two booleans `active/admin` as a sufficient security mechanism.

### 8.3. Do Not Forget Null Arguments

If `account == null`, `activeAccount.test(account, action)` throws `NullPointerException`. A guard step can be placed at the front of the chain:

```java
BiPredicate<Account, Action> nonNullInputs =
    (account, action) -> account != null && action != null;

BiPredicate<Account, Action> safeCanPerform =
    nonNullInputs.and(canPerform);

safeCanPerform.test(null, Action.READ); // false
```

This uses short-circuiting so `canPerform` does not run on invalid inputs. In a strict system, you may choose to forbid `null` when constructing domain values rather than making every predicate handle it.

## 9. From `BiPredicate` to `Predicate`: Fixing One Argument

When a condition takes two arguments but one is already known, we can create a single-argument `Predicate`. This is conceptually **partial application**.

Suppose:

```java
BiPredicate<String, String> startsWith =
    String::startsWith;
```

We want a predicate checking the `"ERR"` prefix:

```java
String prefix = "ERR";

Predicate<String> isErrorCode =
    text -> startsWith.test(text, prefix);

isErrorCode.test("ERR-001"); // true
isErrorCode.test("OK-001");  // false
```

`prefix` is **captured** in the lambda. A captured local variable must be `final` or **effectively final** per Java rules, meaning it is not reassigned after initialization.

### 9.1. Fixing the Right Argument

With the same `BiPredicate<String, String> startsWith`:

```java
Predicate<String> beginsWithErr =
    text -> startsWith.test(text, "ERR");

Predicate<String> isPrefixOfErrorWord =
    prefix -> startsWith.test("ERROR", prefix);
```

The two predicates have different meanings:

- `beginsWithErr.test("ERR-42")` asks whether the text **starts with "ERR"**.
- `isPrefixOfErrorWord.test("ERR")` asks whether `"ERR"` **is a prefix of "ERROR"**.

Do not confuse `"ERR"::startsWith` with `text -> text.startsWith("ERR")`. The bound method reference:

```java
Predicate<String> startsInErrorWord =
    "ERROR"::startsWith;
```

is equivalent to `prefix -> "ERROR".startsWith(prefix)`: the fixed receiver is `"ERROR"`, **not a fixed prefix**.

### 9.2. Generic Helpers for Fixing an Argument

```java
static <T, U> Predicate<T> bindSecond(
    BiPredicate<T, U> relation,
    U fixedSecond
) {
    return first -> relation.test(first, fixedSecond);
}

static <T, U> Predicate<U> bindFirst(
    BiPredicate<T, U> relation,
    T fixedFirst
) {
    return second -> relation.test(fixedFirst, second);
}
```

Usage:

```java
BiPredicate<String, String> startsWith =
    String::startsWith;

Predicate<String> startsWithErr =
    bindSecond(startsWith, "ERR");

Predicate<String> isPrefixOfError =
    bindFirst(startsWith, "ERROR");
```

Returning a `Predicate` makes these helpers convenient for APIs like `Stream.filter`, which take **one** element per check.

**Limitation:** Java supports lambda capture, but lacks universal partial application syntax as found in some FP languages; helpers are a manual way to express it. If the captured object is mutable, the predicate may observe its updated state.

## 10. `Predicate` in Stream: Filtering and Testing Datasets

`Stream.filter` accepts `Predicate<? super T>` and keeps elements where `test` returns `true`:

```java
List<String> raw = Arrays.asList(
    "  Java  ",
    "",
    "Hàm",
    null,
    "  "
);

Predicate<String> nonNull = Objects::nonNull;
Predicate<String> nonBlank =
    nonNull.and(s -> !s.trim().isEmpty());

List<String> cleaned = raw.stream()
    .filter(nonBlank)
    .map(String::trim)
    .collect(Collectors.toList());

// cleaned = ["Java", "Hàm"]
```

Reading the steps in order:

1. `filter(nonBlank)` drops `null` and empty/blank-after-trim strings.
2. `map(String::trim)` transforms the content of the remaining elements.
3. `collect(...)` is the terminal operation producing the result.

**`filter` and `map` solve two different problems.** `filter` decides which elements are kept; `map` transforms element values. Do not invoke predicates inside `map` if the goal is discarding non-matching elements.

### 10.1. `anyMatch`, `allMatch`, and `noneMatch`

These terminal operations return `boolean`, based on the same `Predicate` model:

```java
List<Integer> values = Arrays.asList(2, 4, 7);

Predicate<Integer> even = n -> n % 2 == 0;

values.stream().anyMatch(even);  // true: at least one even number
values.stream().allMatch(even);  // false: not all are even
values.stream().noneMatch(even); // false: there are still even numbers
```

These operations can **stop early** once the outcome is determined:

- `anyMatch` stops when a matching element is found.
- `allMatch` stops when a non-matching element is found.
- `noneMatch` stops when a matching element is found.

On an **empty** stream:

```java
List<Integer> empty = Collections.emptyList();

empty.stream().anyMatch(even);  // false
empty.stream().allMatch(even);  // true
empty.stream().noneMatch(even); // true
```

`allMatch` on an empty set returns `true` by **vacuous truth**; no element falsifies the statement "all elements are even." This result can be surprising and must be tested when business logic requires a list to be **non-empty**.

### 10.2. Terminal Operations and Lazy Evaluation

`Stream.filter` is an **intermediate operation**: it builds the pipeline, yet typically **does not test each element immediately**. Work happens when a terminal operation like `collect`, `count`, or `anyMatch` demands data.

```java
Stream<String> pipeline = raw.stream()
    .filter(Objects::nonNull)
    .map(String::trim);

// Up to here, raw has not necessarily been traversed.

long count = pipeline.count();
// Terminal operation consumes the stream.
```

In Java Streams, some terminal operations may optimize or skip unnecessary steps per specification. **Do not rely on side effects inside a predicate to perform mandatory work**; a pipeline can stop early, be optimized, or run in parallel depending on circumstances.

Once consumed, a stream cannot be reused as a fresh stream; to run another query, create a new stream from the source.

## 11. `Predicate` in Optional and Collection

### 11.1. `Optional.filter`: Filtering When a Value Is Present

`Optional<T>` represents an optionally absent value. `Optional.filter` takes a predicate and tests it only when a value is present:

```java
Optional<String> maybeName = Optional.of("  An  ");

Optional<String> valid = maybeName
    .map(String::trim)
    .filter(s -> s.length() >= 2);

System.out.println(valid.orElse("invalid")); // "An"

Optional<String> missing = Optional.empty();

Optional<String> stillMissing =
    missing.filter(s -> s.length() >= 2);

// stillMissing = Optional.empty()
```

If `Optional` is empty, the predicate is not called. If the predicate returns false, `Optional` becomes empty; if it returns true, it retains the present value.

**Distinction:** `Optional.filter` does not return a description of why validation failed; if you need to distinguish "empty," "too short," and "wrong format," design a clearer error type such as `Result` or a validation object.

### 11.2. `Collection.removeIf`: A Side-Effecting API

`Collection.removeIf` also takes a `Predicate`, yet **directly removes** matching elements from a mutable collection:

```java
List<Integer> numbers =
    new ArrayList<>(Arrays.asList(1, 2, 3, 4));

numbers.removeIf(n -> n % 2 == 0);

System.out.println(numbers); // [1, 3]
```

Compare with creating a new list:

```java
List<Integer> source = Arrays.asList(1, 2, 3, 4);

List<Integer> oddNumbers = source.stream()
    .filter(n -> n % 2 != 0)
    .collect(Collectors.toList());

// source still has [1, 2, 3, 4].
// oddNumbers is a new list [1, 3].
```

The same `Predicate<Integer>` can be passed to both APIs, yet **the effect of the enclosing API differs**. In the functional core – imperative shell mindset, prefer filtering that produces new data in the core, while controlled mutation happens at appropriate boundaries.

## 12. Primitive Predicates: `IntPredicate`, `LongPredicate`, and `DoublePredicate`

Using `Predicate<Integer>` with many primitive elements can incur **boxing/unboxing**. Java provides specialized interfaces:

```java
IntPredicate even = n -> n % 2 == 0;
LongPredicate positiveId = id -> id > 0L;
DoublePredicate finite =
    value -> Double.isFinite(value);
```

Their SAMs:

```text
IntPredicate    : int    → boolean  via test(int)
LongPredicate   : long   → boolean  via test(long)
DoublePredicate : double → boolean  via test(double)
```

These interfaces also support `and`, `or`, and `negate` with the same short-circuit semantics.

### 12.1. Usage with `IntStream`

```java
IntPredicate positive = n -> n > 0;
IntPredicate even = n -> n % 2 == 0;

IntPredicate positiveEven = positive.and(even);

int[] selected = IntStream.rangeClosed(-2, 8)
    .filter(positiveEven)
    .toArray();

// selected = [2, 4, 6, 8]
```

`IntStream.filter` accepts `IntPredicate`, avoiding wrapping each `int` into an `Integer` as some `Stream<Integer>` pipelines do.

### 12.2. Do Not Confuse Floating-Point Checks with Business Requirements

```java
DoublePredicate finiteOnly =
    Double::isFinite; // Only checks finiteness, does not check > 0.
```

If the goal is a positive finite number, add the condition:

```java
DoublePredicate positiveFinite =
    finiteOnly.and(value -> value > 0.0);
```

A finiteness check alone does not guarantee positivity; only the two-condition composition accurately expresses "positive and finite."

For money, do not treat `double` as always exact just for the convenience of using `DoublePredicate`. Monetary values generally need to be represented as integer minor units or `BigDecimal` according to business policy.

## 13. Design Scenario: Multiple Conditions on an Order

Suppose we need to check an order before passing it to the next processing step. Sample requirements:

- The customer is active.
- Quantity is from 1 to 10.
- Total amount does not exceed the cap for the sales channel.
- Not flagged for manual risk review.

We can model conditions using `Predicate<Order>` and the threshold relation using `BiPredicate<Order, Long>`.

### 13.1. Complete Runnable Java Code

The following is a standalone Java 8–compatible program in `PredicateDemo.java`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.function.BiPredicate;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class PredicateDemo {

    static final class Order {
        final String id;
        final int quantity;
        final long totalCents;
        final boolean activeCustomer;
        final boolean flaggedForReview;

        Order(
            String id,
            int quantity,
            long totalCents,
            boolean activeCustomer,
            boolean flaggedForReview
        ) {
            this.id = id;
            this.quantity = quantity;
            this.totalCents = totalCents;
            this.activeCustomer = activeCustomer;
            this.flaggedForReview = flaggedForReview;
        }

        @Override
        public String toString() {
            return id;
        }
    }

    public static void main(String[] args) {
        Predicate<Order> customerActive =
            order -> order.activeCustomer;

        Predicate<Order> quantityValid =
            order -> order.quantity >= 1 &&
                     order.quantity <= 10;

        Predicate<Order> needsReview =
            order -> order.flaggedForReview;

        BiPredicate<Order, Long> withinBudget =
            (order, limitCents) ->
                order.totalCents >= 0L &&
                order.totalCents <= limitCents;

        long budgetCents = 200_000L;

        // Fix the second parameter of BiPredicate.
        Predicate<Order> budgetAccepted =
            order -> withinBudget.test(order, budgetCents);

        Predicate<Order> eligible =
            customerActive
                .and(quantityValid)
                .and(budgetAccepted)
                .and(needsReview.negate());

        List<Order> orders = Arrays.asList(
            new Order("A", 2, 120_000L, true, false),
            new Order("B", 20, 90_000L, true, false),
            new Order("C", 1, 300_000L, true, false),
            new Order("D", 3, 80_000L, false, false),
            new Order("E", 1, 50_000L, true, true)
        );

        List<Order> accepted = orders.stream()
            .filter(eligible)
            .collect(Collectors.toList());

        System.out.println(accepted); // [A]

        boolean hasRejected =
            orders.stream().anyMatch(eligible.negate());

        System.out.println(hasRejected); // true
    }
}
```

The code turns business rules into **small, clearly named functions**. A larger rule `eligible` is built using `and` and `negate` rather than copying a long `if` expression everywhere.

### 13.2. When Is This Approach Beneficial?

If a new policy is added, such as permitting only certain regions, we can add a dedicated `Predicate<Order>`, compose it into the pipeline, write unit tests for it, and verify the overall result.

However, for three very simple conditions used in a single place, an ordinary `boolean isEligible(Order order)` method may be easier to read than a series of callback variables. **Do not abstract merely to increase the number of `Predicate`s.**

### 13.3. Predicates Return Boolean, Not Reasons

In the program above, an order failing `eligible` could fail for several reasons. The `false` result **does not tell you the specific reason**. If a UI needs to report "quantity exceeds limit" or "customer suspended," you can:

- Use a validation function returning a **sum type** like `Result<Order, OrderError>`.
- Return a list of errors from multiple independent checks.
- Separate a diagnostic function returning named error codes instead of inferring from a single boolean.

`Predicate` is particularly suited for asking **whether to keep an element or allow proceeding**. It is not a complete model for every form of validation.

## 14. Purity, State, Exceptions, and Thread Safety

Lambda syntax or `Predicate` **does not automatically guarantee a pure function**. A predicate can query the clock, make network calls, mutate state, or throw exceptions.

### 14.1. Predicates with Hidden Inputs

```java
Predicate<String> isWeekendPromo = code ->
    System.currentTimeMillis() < 2_000_000_000_000L &&
    code.startsWith("PROMO");
```

For the same `code`, the outcome can change with the clock. Thus, it is not deterministic solely from the `code` parameter.

A more testable design makes the timestamp an explicit input to the rule:

```java
BiPredicate<String, Long> validBeforeDeadline =
    (code, nowMs) ->
        code.startsWith("PROMO") &&
        nowMs < 2_000_000_000_000L;

// Test with a fixed time:
validBeforeDeadline.test("PROMO-01", 1_900_000_000_000L);
```

The outer layer obtains `nowMs` from a `Clock` or runtime API. The core only receives already-obtained values, making decision tests straightforward.

### 14.2. Predicates Logging or Mutating Collections

```java
List<Integer> visited = new ArrayList<>();

Predicate<Integer> recordAndCheck = value -> {
    visited.add(value);             // Mutation.
    return value > 0;
};

recordAndCheck.test(3); // true
visited;                // [3]
```

If a pipeline short-circuits, the predicate may not run on all elements. With parallel streams, shared mutable state can also cause races or unpredictable results. Avoid relying on `Predicate` to guarantee every element is logged; if logging is required, design a dedicated observation boundary.

### 14.3. Nulls and Exceptions Need Clear Contracts

```java
Predicate<String> tooLong =
    text -> text.length() > 20;

// tooLong.test(null) throws NullPointerException.
```

There are at least two reasonable policies:

- **Forbid null:** validate inputs at the boundary, document preconditions clearly, and keep predicates simple.
- **Allow null:** prepend `Objects::nonNull` or use a type representing missing data.

Similarly, a predicate parsing strings with `Integer.parseInt` can throw `NumberFormatException`. If you need to explain errors, define a typed result rather than assuming a predicate returns `false` for all failure modes.

### 14.4. Captured Mutable Objects and Multiple Threads

```java
List<String> allowed = new ArrayList<>();
allowed.add("READ");

Predicate<String> isAllowed = allowed::contains;

allowed.add("WRITE");

isAllowed.test("WRITE"); // true
```

Although the local variable `allowed` is effectively final, **the object's contents remain mutable**. The predicate can return different results over time, and concurrent access requires an appropriate thread-safety policy. Lambdas capture **references**, not automatic copies of data.

If the rule must remain immutable, copy into a protected structure that disallows external mutation, then have the predicate read that structure.

## 15. Design Practices for Readable and Testable Predicates

A few habits make conditions a design asset rather than cryptic abstractions:

1. **Name them like questions:** `isActive`, `hasText`, `withinLimit`, `canDelete`; avoid `predicate1` or `checkSomething`.
2. **Each predicate does one job:** isolate independent conditions before composing; this makes edge-case tests easy to write.
3. **Compose in intentional order:** put precondition guards ahead of operations that could throw; consider check cost.
4. **Do not sneak I/O into conditions:** turn environmental data into explicit inputs at the business level.
5. **Do not use boolean to hide errors needing explanation:** use another result type if callers need reasons.
6. **Use `BiPredicate` when there are two roles:** do not pack two arguments into a string or global variable unnecessarily.
7. **Choose specialized primitive interfaces when helpful:** `IntPredicate`/`LongPredicate`/`DoublePredicate` fit primitive pipelines.
8. **Read the contract of the consuming API:** `filter`, `removeIf`, and `anyMatch` take the same predicate type yet differ in behavior, timing, and effect.
9. **Test the right input domain:** include `null`, boundaries, empty sets, invalid data, and short-circuit branches if they are requirements.
10. **Prefer clarity over brevity:** a lambda with a simple condition is often more readable than a chain of `::` or misused combinators.

### 15.1. Generics and Contravariance in Arguments

`Predicate<T>.and` accepts `Predicate<? super T>`, meaning the second predicate can test a **more general** type than `T`. For example, `CharSequence` is a supertype of `String`:

```java
Predicate<String> nonNullString = Objects::nonNull;
Predicate<CharSequence> notEmptySequence =
    sequence -> sequence.length() > 0;

// Predicate<CharSequence> is accepted by and on Predicate<String>.
Predicate<String> safeNonEmpty =
    nonNullString.and(notEmptySequence);

safeNonEmpty.test(null);    // false; does not call length().
safeNonEmpty.test("");      // false
safeNonEmpty.test("Java");  // true
```

The order `nonNullString.and(notEmptySequence)` both type-checks and protects `length()` on `null`. Reversing to `notEmptySequence.and(nonNullString)` not only produces type `Predicate<CharSequence>`, it also runs the null check **too late**. **Generic variance and short-circuiting are two separate concerns:** type compatibility does not ensure correct precondition order.

## 16. Testing Properties and Edge Cases

When a predicate is reused in multiple places, tests should focus on **the meaning of the condition**, not just whether it returns `true` for a single sample input.

### 16.1. Simple Test Without External Libraries

```java
import java.util.function.Predicate;

public class PredicateTestDemo {
    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Predicate<Integer> positive = n -> n > 0;
        Predicate<Integer> even = n -> n % 2 == 0;
        Predicate<Integer> positiveEven = positive.and(even);

        check(positiveEven.test(2), "2 should be accepted");
        check(!positiveEven.test(3), "3 is not even");
        check(!positiveEven.test(-2), "-2 is not positive");
        check(!positiveEven.test(0), "0 is not positive");

        // Verify De Morgan's law on boolean results.
        for (int n = -10; n <= 10; n++) {
            boolean left =
                positive.and(even).negate().test(n);
            boolean right =
                positive.negate().or(even.negate()).test(n);

            check(left == right, "De Morgan mismatch at " + n);
        }
    }
}
```

Finite testing gives **evidence on a sample set**, not a formal proof across all integers. For pure predicates built from standard boolean logic, we can reason about laws from truth tables and the definition of short-circuiting.

### 16.2. Truth Table for AND and OR

| `p(x)` | `q(x)` | `p.and(q).test(x)` | `p.or(q).test(x)` |
| --- | --- | --- | --- |
| `false` | `false` | `false` | `false` |
| `false` | `true` | `false` | `true` |
| `true` | `false` | `false` | `true` |
| `true` | `true` | `true` | `true` |

The truth table proves relationships **between boolean values**, yet it does not show callback call counts or side-effect ordering. That is why program-substitution laws require extra assumptions about observable semantics.

### 16.3. `BiPredicate` Needs Two-Dimensional Data Testing

For `BiPredicate<String, String> startsWith`, test cases should include:

```java
BiPredicate<String, String> startsWith = String::startsWith;

startsWith.test("Functional", "Fun"); // true
startsWith.test("Functional", "fun"); // false
startsWith.test("ABC", "");           // true
startsWith.test("", "A");            // false
```

If `null` must be handled, test according to the chosen policy. Do not "automatically" treat every null string as false if business requirements differ.

## 17. Common Misconceptions

1. **"A Predicate is a boolean value."** False: `Predicate<T>` is a **function** called via `test(T)`; the result of one call is a boolean.
2. **"Predicate and Function<T,Boolean> are the same type."** False: their SAMs, boxing behavior, and composition methods differ.
3. **"`and`/`or` execute immediately when composed."** False: they return a new predicate; conditions are evaluated when `test` is invoked or consumed by an API.
4. **"AND and OR always evaluate both sides."** False: Java uses short-circuit evaluation.
5. **"Swapping two Predicates never affects behavior."** False when `null`, exceptions, logs, mutations, or execution costs differ.
6. **"BiPredicate is just a Predicate with two names."** False: `BiPredicate<T,U>` genuinely receives **two arguments per test** and models a relation between two values.
7. **"`String::startsWith` and `"ERR"::startsWith` are the same."** False: one takes the receiver from the first parameter; the other fixes the receiver as `"ERR"`.
8. **"`Optional.filter` can return the invalidation reason."** Not directly; it only keeps the value or becomes `Optional.empty()`.
9. **"`Stream.filter` removes elements from the original collection."** No: it creates a pipeline selecting elements. `removeIf` directly mutates a mutable collection.
10. **"`allMatch` on an empty set must be false."** False: the result is `true` by predicate logic over the empty set.
11. **"Functions using Predicate are pure by default."** False: callbacks can read clocks, mutate state, throw exceptions, or call APIs.
12. **"If a predicate is a lambda, parallel execution is safe."** False: thread safety depends on captured state, operations performed, and stream usage.
13. **"`DoublePredicate` guarantees all financial checks are exact."** False: `double` representation and rounding rules must be considered separately.
14. **"Without Predicate, it isn't functional programming."** False: writing a pure `boolean isEligible(Order)` method can still follow FP principles.
15. **"A single false is enough to describe any failure."** False when business logic needs to distinguish reasons; use a clear result type instead.

## 18. Practice Exercises

**Exercise 1 — Definition.** Write `Predicate<Integer> isPositive` and `Predicate<Integer> isEven`. Use `and` to create a predicate accepting positive even integers. Test `-2`, `0`, `3`, `4`.

**Exercise 2 — Negation and blank conditions.** Write `Predicate<String> hasText` returning false if the input is `null` or contains only whitespace. Create `isMissingText = hasText.negate()`. Predict results for `null`, `""`, `"  "`, and `" An "`.

**Exercise 3 — Short-circuiting.** Given:

```java
Predicate<String> a = Objects::nonNull;
Predicate<String> b = s -> s.length() > 3;
```

Compare `a.and(b).test(null)` with `b.and(a).test(null)`. Explain why one returns false while the other throws an exception.

**Exercise 4 — De Morgan.** Write two expressions for "not both positive and even": `positive.and(even).negate()` and `positive.negate().or(even.negate())`. Test on at least six integers and explain the conditions required to treat them as equivalent in program behavior.

**Exercise 5 — BiPredicate.** Write `BiPredicate<String, String> contains` checking if text contains a substring. Use `String::contains` if appropriate and state the role of each argument.

**Exercise 6 — Binding an argument.** From `BiPredicate<String, String> startsWith = String::startsWith`, create `Predicate<String> startsWithAPI` checking the `"API-"` prefix. Explain why `"API-"::startsWith` does not do the right thing.

**Exercise 7 — Stream matching.** With `[1, 3, 5]` and predicate `even`, evaluate `anyMatch`, `allMatch`, and `noneMatch`. Repeat with an empty stream and explain the `allMatch` case.

**Exercise 8 — Optional and Collection.** An `Optional<String>` holds `"  An  "`. Trim it and filter to keep only strings of at least two characters. Contrast with `removeIf` on a `List<String>` regarding mutating original data.

**Exercise 9 — Access control.** Write `BiPredicate<Account, Action>` checking that the account is active and either action is `READ` or the account is admin. Add a short-circuiting check rejecting a `null` account.

**Exercise 10 — Distinguishing boolean from errors.** A form needs to report both an email error and an age error. Why might `Predicate<Form>` alone be insufficient? Propose a data model returning specific errors.

**Exercise 11 — Primitives.** Write an `IntPredicate` checking integers in `[1,100]` and use it with `IntStream.rangeClosed(0, 105)`. Why might you choose `IntPredicate` over `Predicate<Integer>`?

**Exercise 12 — Testing.** For a predicate checking positive unit price, list at least five test cases including 0, negative, positive, and boundary values. If using `double`, what special cases must be considered?

### Suggested Answers

- **Exercise 1:** `isPositive = n -> n > 0`, `isEven = n -> n % 2 == 0`, `both = isPositive.and(isEven)`. Only `4` in the sample is accepted.
- **Exercise 2:** `hasText = s -> s != null && !s.trim().isEmpty()`. `isMissingText` is true for `null`, empty string, and whitespace-only strings; false for `" An "`.
- **Exercise 3:** `a.and(b)` stops when `a` is false; `b.and(a)` invokes `b` first and throws `NullPointerException` at `length()`.
- **Exercise 4:** Both expressions yield the same boolean for pure predicates. Do not automatically assume equivalence in logs, exceptions, or call order when side effects exist.
- **Exercise 5:** `BiPredicate<String,String> contains = String::contains`. The first parameter is the text receiver; the second is the substring to find (`CharSequence` is compatible with `String`).
- **Exercise 6:** `text -> startsWith.test(text, "API-")`. `"API-"::startsWith` would ask whether `"API-"` starts with the passed argument.
- **Exercise 7:** For `[1,3,5]`: `anyMatch=false`, `allMatch=false`, `noneMatch=true`. For empty set: `false`, `true`, `true`.
- **Exercise 8:** `optional.map(String::trim).filter(s -> s.length() >= 2)`; `removeIf` directly mutates a mutable collection.
- **Exercise 9:** `active.and((a, action) -> action == READ || a.admin)`, with `account != null && action != null` placed upfront.
- **Exercise 10:** Use `Validation<FormData, List<ValidationError>>` or a result type carrying a collection of errors to report independent checks simultaneously.
- **Exercise 11:** `IntPredicate range = n -> n >= 1 && n <= 100`; use `IntStream.filter(range)`. Avoids boxing/unboxing each `int` in the pipeline.
- **Exercise 12:** Test 0, negative, positive, very small, and very large values; for `double`, also check `NaN`, `Infinity`, `-Infinity`, and rounding limits.

## Conclusion

**`Predicate<T>` represents a condition on a single value, while `BiPredicate<T,U>` represents a true/false relation between two values.** They are key functional interfaces for turning conditions into behaviors that can be passed, named, reused, and composed with `and`, `or`, and `negate`. When combined with Stream, Optional, and other APIs, the same predicate can serve data filtering, collection checks, or business rule orchestration.

What matters when applying functional thinking is **separating pure conditions from side effects**, specifying clear `null`/exception contracts, understanding short-circuiting, and choosing another error-returning structure when a boolean cannot adequately convey reasons. Predicates make code easier to reason about when they genuinely describe clear rules, not merely when they shorten syntax.
