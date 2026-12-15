# Designing a Rule Set with Predicate, Function, and Method References (Java 8+)

When an application has many business conditions, a maintainable approach is to represent each condition as a strongly typed function, give each rule a name, and combine them according to policy. Java provides three foundational tools in `java.util.function`:

- `Predicate<T>` takes a value and returns `boolean`: suitable for asking whether an object satisfies a condition.
- `Function<T,R>` takes a value of type `T` and returns a result of type `R`: suitable for extracting, normalizing, or transforming data.
- **Method references** use an existing method as the implementation of a functional interface, providing a concise way to express named checks or transformations.

The design principle is to separate **conditions** from **transformations**, keep each rule small and named, define evaluation order and short-circuiting clearly, and avoid placing side effects inside predicates. These functional interfaces have existed since **Java 8** and remain standard APIs in modern JDKs. The program at the end of this article uses only Java 8 APIs and syntax, compiled with JDK 17 using the `--release 8` option.

## 1. Functional Interfaces as Target Types for Lambdas and Method References

A functional interface has a single abstract method (SAM). A lambda or method reference is assigned to that interface based on the **target type** inferred by the compiler from the context.

~~~java
Predicate<String> hasText = value -> !value.trim().isEmpty();
Function<String, Integer> length = String::length;

boolean valid = hasText.test("Java");
int count = length.apply("Java");
~~~

`Predicate<String>` has the abstract method `test(String)` returning `boolean`; `Function<String,Integer>` has `apply(String)` returning `Integer`. The method reference `String::length` matches the signature required by `Function`: it takes a `String` and returns an `int` (which is boxed into `Integer`).

Lambdas can be used in assignments, method arguments, or cast contexts when a suitable target functional interface exists. A lambda cannot be written as a standalone expression without a target type.

A functional interface can still have default methods, static methods, and methods inherited from `Object`. The core requirement is that it has a single function type/SAM for a lambda or method reference to implement.

## 2. Choosing Correctly Between Predicate and Function

| Design Question | Appropriate Type | Primary Method | Example |
| --- | --- | --- | --- |
| Does the object satisfy a condition? | `Predicate<T>` | `test(T)` | `order -> order.total() > 100` |
| Extract/transform a value from the object? | `Function<T,R>` | `apply(T)` | `Order::total` |
| Take input and perform an action without returning a result? | `Consumer<T>` | `accept(T)` | `System.out::println` |
| Supply a value without requiring input? | `Supplier<T>` | `get()` | `() -> UUID.randomUUID()` |
| Two inputs producing a boolean? | `BiPredicate<T,U>` | `test(T,U)` | `(user, role) -> ...` |
| Two inputs producing a result? | `BiFunction<T,U,R>` | `apply(T,U)` | `(price, tax) -> ...` |
| One input and output of the same type? | `UnaryOperator<T>` | `apply(T)` | `String::trim` |
| Two operands of the same type producing a result of the same type? | `BinaryOperator<T>` | `apply(T,T)` | `BigDecimal::add` |

Do not use `Function<T,Boolean>` instead of `Predicate<T>` if the goal is only to check a condition. `Predicate` expresses the intent accurately, returns a primitive `boolean`, and provides built-in combinators `and`, `or`, and `negate`.

Similarly, do not use `Predicate<T>` to transform objects. If you need to retrieve the order total, customer name, or region code, use `Function<T,R>`, and then compose the result with a predicate.

## 3. Designing Atomic Rules with Predicate

A rule should represent a small condition that reads like a business statement:

~~~java
Predicate<Order> accountActive = order -> !order.blocked();
Predicate<Order> minimumTotal = order -> order.total().signum() > 0;
Predicate<Order> regionSupported = order -> "VN".equals(order.region());
~~~

The variable name describes the rule's meaning; the body focuses on a single condition. Atomic predicates can be tested independently, reused, and combined into larger policies.

A good rule typically has these characteristics:

- Has a business-meaningful name, not merely a technical name like `p1` or `check2`.
- Accepts a typed input and returns a boolean.
- Does not mutate the input or shared state.
- Has clear rules for `null`, boundary values, and exceptions.
- Does not perform I/O or call external services during evaluation if that work can be separated beforehand.

`Predicate` does not enforce these characteristics on its own. They are application design standards.

## 4. Combining Rules with `and`, `or`, and `negate`

Java 8 provides default methods on `Predicate<T>`:

~~~java
Predicate<Order> accountActive = order -> !order.blocked();
Predicate<Order> minimumTotal = order -> order.total().signum() > 0;
Predicate<Order> regionSupported = order -> "VN".equals(order.region());

Predicate<Order> eligible =
        accountActive.and(minimumTotal).and(regionSupported);

Predicate<Order> blocked = accountActive.negate();
Predicate<Order> domesticOrPartner =
        regionSupported.or(order -> "SG".equals(order.region()));
~~~

- `and(other)` is `true` only if both predicates are `true`.
- `or(other)` is `true` if at least one predicate is `true`.
- `negate()` inverts the `true`/`false` result.

**`and` and `or` use short-circuiting.** For `a.and(b)`, if `a` is `false`, `b` is not executed. For `a.or(b)`, if `a` is `true`, `b` is not executed. Evaluation proceeds in left-to-right composition order.

This is useful when the first condition is cheap and filters out many inputs, or when you need to guard a subsequent condition against `null`:

~~~java
Predicate<String> nonNull = Objects::nonNull;
Predicate<String> hasPrefix = nonNull.and(value -> value.startsWith("ORD-"));

boolean safe = hasPrefix.test(null); // false, does not call startsWith on null.
~~~

Do not place side effects in the right-hand predicate and rely on it definitely running. Short-circuiting means some predicates may never be invoked.

`Predicate.negate()` has existed since **Java 8**. The static method `Predicate.not(predicate)` was added in **Java 11**. For code that must run on Java 8, use `predicate.negate()`.

## 5. Using Function to Extract and Normalize Data

`Function<T,R>` takes an input and returns a result. When building a rule engine, `Function` commonly performs two tasks:

1. **Extraction:** retrieving the field to inspect from an object, such as `Order::total` or `Order::region`.
2. **Normalization/Transformation:** converting data into a canonical form before comparison, such as trimming codes, uppercasing strings, or parsing decimals.

~~~java
Function<Order, BigDecimal> totalOf = Order::total;
Function<Order, String> regionOf = Order::region;

BigDecimal total = totalOf.apply(order);
String region = regionOf.apply(order);
~~~

The method reference `Order::total` is a concise way to write `order -> order.total()`. The accessor name expresses the extracted field and can be reused across multiple rules.

A `Function` may return `null` if its contract allows it. Decide explicitly what a `null` result means; do not assume every `Function` always returns a valid non-null object.

## 6. Creating Reusable Predicates from Function and Predicate

A useful pattern is **extract a field, then test that field**. We can write a generic helper:

~~~java
static <T, U> Predicate<T> by(
        Function<? super T, ? extends U> extractor,
        Predicate<? super U> condition) {
    return value -> condition.test(extractor.apply(value));
}
~~~

Using the helper:

~~~java
Predicate<BigDecimal> atLeastMinimum =
        total -> total.compareTo(new BigDecimal("100.00")) >= 0;

Predicate<Order> orderMeetsMinimum =
        by(Order::total, atLeastMinimum);
~~~

`by` separates two responsibilities: `Function` determines where to get the data; `Predicate` determines what condition that data must satisfy. The same decimal-checking predicate can be used for `Order`, `Invoice`, or `Cart` if those types can each extract a `BigDecimal`.

The signature uses variance intentionally:

- `Function<? super T, ? extends U>` accepts an extractor taking `T` or a supertype of `T`, and returning `U` or a subtype of `U`.
- `Predicate<? super U>` accepts a predicate checking `U` or a supertype of `U`.

This is a standard wildcard pattern to make APIs flexible while preserving type safety.

## 7. Turning Multiple Predicates into Named Rules with Error Messages

A `Predicate<T>` only returns a boolean. It does not explain why an input was rejected. If the UI needs to display multiple errors, wrap the predicate together with a name and message in a domain type:

~~~java
final class Rule<T> {
    private final String name;
    private final Predicate<? super T> condition;
    private final String failureMessage;

    Rule(String name, Predicate<? super T> condition, String failureMessage) {
        this.name = Objects.requireNonNull(name);
        this.condition = Objects.requireNonNull(condition);
        this.failureMessage = Objects.requireNonNull(failureMessage);
    }

    Predicate<? super T> condition() { return condition; }

    String failureDescription() {
        return name + " (" + failureMessage + ")";
    }
}
~~~

`Rule<T>` does not replace `Predicate`. It serves as application metadata: naming, describing failures, and holding the predicate to evaluate. When new requirements arise such as error codes, severity, rule groups, or configuration sources, the `Rule` type can be extended without changing how basic predicates are written.

Do not cram everything into one giant predicate if the application needs to report distinct errors for individual conditions.

## 8. Two Evaluation Strategies: Fail-Fast and Collect-All Errors

This is a key decision when designing a rule set.

### Fail-fast: only need to know whether it passes

~~~java
Predicate<Order> eligible =
        accountActive.and(minimumTotal).and(regionSupported);

boolean accepted = eligible.test(order);
~~~

This approach short-circuits and fits simple boolean decisions. If the first rule is `false`, subsequent rules may not be evaluated.

### Collect-all: need to report all errors

~~~java
List<String> failures = rules.stream()
        .filter(rule -> !rule.condition().test(order))
        .map(Rule::failureDescription)
        .collect(Collectors.toList());
~~~

This approach runs each rule independently to gather all violations. If you need to show all of "account is blocked", "total is below minimum", and "region is unsupported", this is usually the more appropriate approach.

Do not chain `and` calls and expect it to return every error: short-circuiting is designed to stop early. Conversely, if you only need `true`/`false`, there is no need to run every rule.

## 9. Rule Order, Short-Circuiting, and Determinism

Predicate order can affect performance and observable behavior:

- Put cheap conditions that filter out many inputs first when using fail-fast.
- Place `null` guards before conditions that dereference an object.
- Place expensive rules after cheap conditions if semantics allow.
- Keep rule order stable so error messages and tests have predictable results.

If predicates are pure and do not throw exceptions outside their contract, changing their order usually only changes evaluation cost. If predicates have side effects or depend on shared state, changing their order can alter the application's result; that is a sign that a rule is taking on too many responsibilities.

With collect-all, independent rules are evaluated sequentially. If one rule throws an exception, the stream or loop stops unless the application has a dedicated error-handling policy. Do not automatically turn every exception into "rule failed"; system failures and invalid data are two different situations.

## 10. Function Composition: `compose` and `andThen`

`Function` supports composing transformations:

~~~java
Function<String, String> trim = String::trim;
Function<String, String> uppercase =
        value -> value.toUpperCase(Locale.ROOT);

Function<String, String> normalize = trim.andThen(uppercase);

String code = normalize.apply("  acme  "); // ACME
~~~

| Expression | Execution Order | Mathematical Form |
| --- | --- | --- |
| `f.andThen(g)` | `f` first, then `g` | `g(f(x))` |
| `f.compose(g)` | `g` first, then `f` | `f(g(x))` |
| `Function.identity()` | Returns the input | `x` |

For example, `parse.compose(trim)` is equivalent to trimming the string first and then parsing:

~~~java
Function<String, BigDecimal> parse = BigDecimal::new;
Function<String, String> trim = String::trim;

Function<String, BigDecimal> parseTrimmed = parse.compose(trim);
BigDecimal amount = parseTrimmed.apply(" 125.50 ");
~~~

`andThen`/`compose` create a new `Function`; they do not perform the transformation at composition time. The function only executes when `apply` is called. If a step throws an exception, that exception propagates to the caller.

## 11. Method References: Four Common Forms

A method reference is syntax for referring to an existing method or constructor. The compiler matches it against the target functional interface to determine the appropriate signature.

| Form | Syntax | Example |
| --- | --- | --- |
| Static method | `Type::staticMethod` | `Objects::nonNull` |
| Bound instance method | `object::instanceMethod` | `allowedRegions::contains` |
| Unbound instance method | `Type::instanceMethod` | `Order::total` |
| Constructor | `Type::new` | `BigDecimal::new` |

Example:

~~~java
Predicate<String> nonNull = Objects::nonNull;
Predicate<String> allowed = allowedRegions::contains;
Function<Order, BigDecimal> totalOf = Order::total;
Function<String, BigDecimal> parse = BigDecimal::new;
~~~

- A static method reference does not require a receiver object.
- A bound reference captures the receiver specified on the left side of `::`.
- An unbound reference takes the receiver object as its first argument and invokes the method on that object.
- A constructor reference creates an object using the constructor that matches the target type.

Method references make code concise when an existing method already expresses the exact intent. If a lambda is clearer, use a lambda; there is no need to turn every expression into a method reference.

## 12. Target Typing, Overloads, and Ambiguous Method Reference Errors

A method reference needs a target type so the compiler can resolve parameters, return type, and the matching overload.

~~~java
Function<String, String> uppercase =
        value -> value.toUpperCase(Locale.ROOT);
~~~

Here a lambda is used to state explicitly that normalization should use a locale independent of the default locale. With `String::toUpperCase`, the compiler can resolve overloads based on the target type, but locale semantics still need careful consideration.

Some methods like `String::valueOf` have multiple overloads taking primitives or objects; inside overloaded method calls, type inference can become hard to read. When the compiler reports an ambiguous method reference, declare the target type explicitly or write a lambda with clear parameters and types.

Do not cast arbitrarily just to silence the compiler without understanding which method signature is being selected.
## 13. Null Handling and Data Contracts

`Predicate` does not handle `null` automatically. For example:

~~~java
Predicate<String> startsWithOrder =
        value -> value.startsWith("ORD-");
~~~

Calling `startsWithOrder.test(null)` throws `NullPointerException`. If `null` is a valid input that should fail the condition, guard it explicitly:

~~~java
Predicate<String> nonNull = Objects::nonNull;
Predicate<String> startsWithOrder =
        nonNull.and(value -> value.startsWith("ORD-"));
~~~

`Predicate.isEqual(target)` checks equality via `Objects.equals`, so it has null-safe comparison semantics. For required business fields, it is usually better to validate against `null` at system boundaries or constructors rather than letting `null` propagate throughout the entire rule engine.

For `Function`, define whether an extractor may return `null`. If `null` means "no data", consider representing it with `Optional` at appropriate APIs; avoid creating unnecessary nested `Optional`s or using `null` for multiple indistinguishable states.

## 14. Purity, Side Effects, and Exceptions in Rules

`Predicate` and `Function` specify only method signatures, not purity. By design, a predicate should answer a question based on its input and an explicit snapshot.

Avoid placing the following actions inside a predicate:

- Writing to a database, sending HTTP requests, or publishing events.
- Incrementing counters, updating caches, or mutating the input object.
- Reading files or network resources while checking a rule.
- Depending on mutable state that may change between evaluations.
- Generating random values or fresh timestamps that make each call return a different result.

If data needs to be loaded, do so beforehand in the service or use case, build a context or snapshot, and pass it into the rules. This makes rules easy to test, repeatable to evaluate, and independent of arbitrary ordering.

Exceptions from predicates or functions usually propagate to the caller. Distinguish between:

- **Rule not satisfied:** boolean `false` result, optionally accompanied by a business message.
- **Invalid data:** may be a defined validation failure.
- **Technical error:** database timeout, service unavailable, bug, or unexpected state; should not be silently converted into `false`.

If the application wants to collect exceptions per rule, design an explicit result type (for example `RuleOutcome`) and a specific error-catching policy; do not use a catch-all that hides the root cause.

## 15. Generic Variance and Reusable API Design

When writing helpers or a `RuleSet`, wildcards help accept functions and predicates with more general types:

~~~java
static <T, U> Predicate<T> by(
        Function<? super T, ? extends U> extractor,
        Predicate<? super U> condition) {
    return value -> condition.test(extractor.apply(value));
}
~~~

Because the extractor only **consumes `T`**, it can accept `T` or a supertype of `T` (`? super T`). It **produces `U`**, so it can return `U` or a subtype of `U` (`? extends U`). The predicate consumes `U`, so `? super U` is appropriate.

A `Rule` can store `Predicate<? super T>` to use a predicate accepting a supertype. Do not force wildcards onto every local variable: use wildcards at API boundaries where they increase reusability; keep concrete types inside internal code when that improves readability.

## 16. When to Use Primitive-Specialized Functional Interfaces?

`Predicate<Integer>` accepts the wrapper `Integer`; when passing a primitive `int`, Java may perform boxing/unboxing. For high-volume numeric processing, primitive-specialized interfaces can avoid boxing:

| Type | Role |
| --- | --- |
| `IntPredicate` | `int -> boolean` |
| `LongPredicate` | `long -> boolean` |
| `DoublePredicate` | `double -> boolean` |
| `ToIntFunction<T>` | `T -> int` |
| `ToLongFunction<T>` | `T -> long` |
| `ToDoubleFunction<T>` | `T -> double` |
| `IntUnaryOperator` | `int -> int` |
| `LongUnaryOperator` | `long -> long` |
| `DoubleUnaryOperator` | `double -> double` |

These are current APIs in `java.util.function`. Choose them when primitive types are a natural part of the contract and profiling shows boxing is significant. For business logic reading multiple fields, `Predicate<Order>`/`Function<Order,R>` are usually clearer; do not optimize boxing before having evidence.

## 17. Using Rules with Stream, Optional, and Collections

Functional interfaces connect directly with many standard APIs:

~~~java
List<Order> accepted = orders.stream()
        .filter(eligible)
        .collect(Collectors.toList());

List<String> codes = accepted.stream()
        .map(Order::customerCode)
        .collect(Collectors.toList());

boolean anyBlocked = orders.stream()
        .anyMatch(Order::blocked);
~~~

- `filter(Predicate)` keeps elements that satisfy the condition.
- `map(Function)` transforms each element.
- `anyMatch/allMatch/noneMatch` evaluate predicates with short-circuiting.
- `Collection.removeIf(Predicate)` removes elements matching the predicate from a mutable collection.
- `Optional.filter(Predicate)` keeps the `Optional` if the value satisfies the condition.

A stream pipeline is typically lazy until a terminal operation; however, `Predicate.test` or `Function.apply` themselves are synchronous calls when executed. Do not assume that creating a `Function` means the work has already run.

Do not modify the source collection from inside a predicate of a stream traversing it. Use an appropriate terminal operation or collection API to avoid concurrent modification and unpredictable behavior.

## 18. Designing a RuleSet: When Do You Need a Dedicated Class?

If an application only has two or three conditions, named `Predicate<T>` variables composed directly are usually enough. When rules have names, error messages, groups, versions, or priorities, use a small abstraction like `Rule<T>`.

A `RuleSet` can have these responsibilities:

- Store the list of rules in a stable order.
- Evaluate all rules to collect violations.
- Provide a combined predicate for fail-fast evaluation.
- Return an immutable result containing accepted/rejected status and the list of errors.
- Avoid taking on persistence, sending notifications, or logging on behalf of the business layer.

Do not build a generic rule framework with a DSL, reflection, expression parser, dynamic class loading, and plugin registry if the problem only needs a few predicates. Start with standard functional interfaces; add abstractions only when metadata or lifecycle actually requires them.

## 19. Standalone Java Program: A Small Runnable Rule Engine

The program below is compatible with **Java 8**. It uses POJOs and collection APIs available since Java 8; compiled on JDK 17 with `--release 8`. The demo illustrates a `Function` normalizing strings and parsing `BigDecimal`, method references, atomic `Predicate`s, a helper combining `Function` and `Predicate`, named `Rule`s, collect-all, fail-fast, `null` guards, and short-circuiting.

Save as **`RuleDesignDemo.java`**:

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public final class RuleDesignDemo {
    private static final BigDecimal MIN_TOTAL = new BigDecimal("100.00");

    static final class Order {
        private final String customerCode;
        private final BigDecimal total;
        private final String region;
        private final boolean blocked;

        Order(String customerCode, BigDecimal total, String region, boolean blocked) {
            this.customerCode = Objects.requireNonNull(customerCode, "customerCode");
            this.total = Objects.requireNonNull(total, "total");
            this.region = Objects.requireNonNull(region, "region");
            this.blocked = blocked;
        }

        String customerCode() { return customerCode; }
        BigDecimal total() { return total; }
        String region() { return region; }
        boolean blocked() { return blocked; }
    }

    static final class Rule<T> {
        private final String name;
        private final Predicate<? super T> condition;
        private final String failureMessage;

        Rule(String name, Predicate<? super T> condition, String failureMessage) {
            this.name = Objects.requireNonNull(name, "name");
            this.condition = Objects.requireNonNull(condition, "condition");
            this.failureMessage = Objects.requireNonNull(failureMessage, "failureMessage");
        }

        Predicate<? super T> condition() { return condition; }

        String failureDescription() {
            return name + " (" + failureMessage + ")";
        }
    }

    static final class Evaluation {
        private final List<String> failures;

        Evaluation(List<String> failures) {
            this.failures = Collections.unmodifiableList(new ArrayList<>(failures));
        }

        boolean accepted() {
            return failures.isEmpty();
        }

        String summary() {
            return accepted() ? "accepted" : "rejected: " + String.join("; ", failures);
        }
    }

    private static <T, U> Predicate<T> by(
            Function<? super T, ? extends U> extractor,
            Predicate<? super U> condition) {
        Objects.requireNonNull(extractor, "extractor");
        Objects.requireNonNull(condition, "condition");
        return value -> condition.test(extractor.apply(value));
    }

    private static <T> Evaluation evaluateAll(T input, List<Rule<T>> rules) {
        List<String> failures = rules.stream()
                .filter(rule -> !rule.condition().test(input))
                .map(Rule::failureDescription)
                .collect(Collectors.toList());
        return new Evaluation(failures);
    }

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Function<String, String> trim = String::trim;
        Function<String, String> uppercase =
                value -> value.toUpperCase(Locale.ROOT);
        Function<String, String> normalizeCode = trim.andThen(uppercase);
        Function<String, BigDecimal> parseTotal = BigDecimal::new;

        Set<String> allowedRegions = new HashSet<>(Arrays.asList("VN", "SG"));
        Predicate<Order> blocked = Order::blocked;
        Predicate<Order> notBlocked = blocked.negate();
        Predicate<BigDecimal> atLeastMinimum =
                total -> total.compareTo(MIN_TOTAL) >= 0;
        Predicate<Order> minimumTotal = by(Order::total, atLeastMinimum);
        Predicate<Order> regionAllowed = by(Order::region, allowedRegions::contains);

        List<Rule<Order>> rules = Arrays.asList(
                new Rule<>("account active", notBlocked, "Account is blocked"),
                new Rule<>("minimum total", minimumTotal, "Total is below minimum"),
                new Rule<>("region supported", regionAllowed, "Region is unsupported")
        );

        Function<Order, Evaluation> evaluate = order -> evaluateAll(order, rules);
        Function<Evaluation, String> render = Evaluation::summary;
        Function<Order, String> explain = evaluate.andThen(render);

        Order raw = new Order(" acme ", parseTotal.apply("120.00"), "VN", false);
        Order normalized = new Order(
                normalizeCode.apply(raw.customerCode()),
                raw.total(), raw.region(), raw.blocked());
        Order rejected = new Order("blocked", new BigDecimal("20.00"), "XX", true);

        Predicate<Order> eligible = notBlocked.and(minimumTotal).and(regionAllowed);
        Evaluation acceptedResult = evaluate.apply(normalized);
        String rejectedSummary = explain.apply(rejected);

        Predicate<String> nonNull = Objects::nonNull;
        Predicate<String> nonBlank = nonNull.and(value -> !value.trim().isEmpty());

        AtomicInteger laterRuleCalls = new AtomicInteger();
        Predicate<Order> instrumentedLaterRule = order -> {
            laterRuleCalls.incrementAndGet(); // Test instrumentation only.
            return true;
        };
        Predicate<Order> shortCircuit = notBlocked.and(instrumentedLaterRule);
        boolean blockedRejected = !shortCircuit.test(rejected);

        System.out.println("normalized code: " + normalized.customerCode());
        System.out.println("parsed amount: " + raw.total().toPlainString());
        System.out.println("accepted order: " + acceptedResult.summary());
        System.out.println("rejected order: " + rejectedSummary);
        System.out.println("combined predicate accepts normalized: " + eligible.test(normalized));
        System.out.println("combined predicate accepts rejected: " + eligible.test(rejected));
        System.out.println("null-safe name predicate: " + nonBlank.test(null));
        System.out.println("later rule skipped: " + (laterRuleCalls.get() == 0));

        check(normalized.customerCode().equals("ACME"), "normalization");
        check(acceptedResult.accepted(), "accepted rule set");
        check(rejectedSummary.equals(
                "rejected: account active (Account is blocked); "
                + "minimum total (Total is below minimum); "
                + "region supported (Region is unsupported)"), "all violations");
        check(eligible.test(normalized) && !eligible.test(rejected), "predicate composition");
        check(!nonBlank.test(null) && nonBlank.test("Java"), "null guard");
        check(blockedRejected && laterRuleCalls.get() == 0, "short circuit");
        System.out.println("all checks passed");
    }
}
~~~

Compile and run:

~~~bash
javac --release 8 -encoding UTF-8 RuleDesignDemo.java
java RuleDesignDemo
~~~

**Exact stdout:**

~~~text
normalized code: ACME
parsed amount: 120.00
accepted order: accepted
rejected order: rejected: account active (Account is blocked); minimum total (Total is below minimum); region supported (Region is unsupported)
combined predicate accepts normalized: true
combined predicate accepts rejected: false
null-safe name predicate: false
later rule skipped: true
all checks passed
~~~

### Reading the Output

1. `String::trim` and `Function.andThen` normalize `" acme "` to `"ACME"`.
2. `BigDecimal::new` parses `"120.00"` into a decimal; do not use `double` for money.
3. `Order::blocked` is an unbound method reference, which after `negate()` becomes the condition that the account is not blocked.
4. `by(Order::total, atLeastMinimum)` combines an extractor with a threshold-checking predicate.
5. `allowedRegions::contains` is a bound method reference using the set of allowed regions.
6. The `RuleSet` collects all three violations for the rejected input; `Function.andThen` turns `Evaluation` into an explanation string.
7. `Objects::nonNull` combined with short-circuiting guards the `trim` call against `null`.
8. Because the first predicate is `false`, the instrumented rule after it does not run; `all checks passed` prints only after all assertions pass.

`AtomicInteger` in the program is strictly **test instrumentation** to prove short-circuiting. In business code, predicates should have no side effects.

## 20. Testing a Rule Set

A rule engine needs tests for both individual rules and their composition:

- **Atomic rule:** inputs that satisfy and fail the condition.
- **Boundary:** exactly at the threshold, one small unit below, and above the threshold.
- **Null:** `null` input, `null` field, extractor returning `null`.
- **Composition:** `and`/`or`/`negate` match the expected truth table.
- **Short-circuit:** later rules do not execute when an earlier rule already determines the result.
- **Collect-all:** the violation list contains the exact failed rules in the right order.
- **Determinism:** the same input/snapshot produces the same result.
- **Exception:** technical errors propagate or are handled per an explicit policy rather than silently turning into `false`.

In unit tests, simple lambda predicates can be passed in. If you need to prove ordering or short-circuiting, use a spy/counter only in tests. Do not depend on the object identity of a lambda or method reference; the JLS does not guarantee that each evaluation of a lambda creates a distinct object with a stable identity.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `Function<T,Boolean>` for conditions | Wrong intent, incurs boxing | Use `Predicate<T>` |
| Using `Predicate` to extract a field | Only returns `true`/`false`, loses the value | Use `Function<T,R>` |
| Cramming all conditions into one long lambda | Hard to test, hard to explain failures | Split into named predicates |
| Using `and` and expecting all errors | Short-circuiting skips later rules | Evaluate each `Rule` when collect-all is needed |
| Not understanding short-circuit order | Subsequent rules might not be called | Define explicit order and keep predicates pure |
| Side effects inside a predicate | Result depends on call count/order | Move side effects to the service/use case |
| Dereferencing fields on `null` | `NullPointerException` | Define null contract and add guards |
| Ambiguous overloaded method reference | Compile error or unintended overload | Declare explicit target type/lambda |
| Using `Predicate.not` in Java 8 code | Method does not exist in Java 8 | Use `negate()` |
| Using `Stream.toList()` in Java 8 code | Newer API not in Java 8 | Use `collect(Collectors.toList())` |
| Using `Predicate<Integer>` for numeric processing without needing boxing | Boxing/unboxing overhead | Consider `IntPredicate` |
| `Function` returning `null` without a contract | `NPE` surfaces in downstream rules | Define `null`/`Optional` policy clearly |
| Catching all exceptions and returning `false` | Masks system errors as business failures | Classify exceptions properly |
| Unstable rule ordering | Messages/tests change order | Use an explicitly ordered list |
| Building a rule framework too early | Increases abstraction and debugging difficulty | Start with standard functional interfaces |
| Using method references solely for brevity | Hides intent or overloads | Choose a lambda when it reads more clearly |

## 22. Code Review Checklist

- [ ] Does each condition have its own `Predicate` with a business-meaningful name?
- [ ] Does each `Function` take responsibility for extracting/transforming a single value?
- [ ] Do method references have clear target types without overload ambiguity?
- [ ] Are rules combined using `and`/`or`/`negate` according to the right truth table?
- [ ] Has fail-fast vs. collect-all been explicitly decided?
- [ ] Is rule order stable and intentional?
- [ ] Is the null contract for input/field/extractor clear?
- [ ] Do predicates avoid DB writes, network calls, metric increments, or object mutations?
- [ ] Are technical exceptions prevented from silently turning into `false`?
- [ ] Is `Function` composition in the right `compose`/`andThen` direction?
- [ ] Are generic wildcards used only at API boundaries where beneficial?
- [ ] Are primitive-specialized interfaces used when boxing avoidance is needed?
- [ ] Are APIs newer than the target runtime avoided unless explicitly noted?
- [ ] Are there tests for boundaries, `null`, composition, short-circuiting, and collect-all?
- [ ] Does `RuleSet` avoid taking over persistence/notification responsibilities?

**Conclusion:** Design maintainable rule sets by using `Predicate` for conditions, `Function` for extraction/transformation, and method references for methods with matching signatures. Name each rule, combine with `and`/`or`/`negate` when a fast decision is needed, or evaluate each rule individually when all errors must be reported. Keep predicates pure, define `null`/exception/order rules clearly, and test both boundaries and short-circuiting. These functional interfaces date back to Java 8 and remain the foundation of Collections, Streams, and many modern JDK APIs.

### Maintained Official Documentation

- [`java.util.function` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/package-summary.html): functional interfaces, lambda/method reference target types, and `Function`/`Predicate` variants.
- [`Predicate<T>` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/Predicate.html): `test`, `and`, `or`, `negate`, `isEqual`, and `not`.
- [`Function<T,R>` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/Function.html): `apply`, `compose`, `andThen`, and `identity`.
- [`UnaryOperator<T>` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/UnaryOperator.html): a function with the same input and output type.
- [Java Language Specification, Chapter 15 — Expressions](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html): target typing, lambda expressions, method references, and overload resolution.
- [`Stream` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): `filter`, `map`, matching operations, and pipelines.