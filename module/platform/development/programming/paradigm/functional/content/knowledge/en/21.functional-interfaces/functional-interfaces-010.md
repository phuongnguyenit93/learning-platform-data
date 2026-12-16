# and, or, negate, and Short-Circuit Evaluation on Conditions

In Java, a business rule often combines multiple conditions: "the customer is **of age and verified**," "the order qualifies for **free shipping or has a promo code**," "the string is **non-empty**," or "the product is **in stock and eligible for sale**." Writing every condition inside a single `if` expression may suffice for small cases. However, when you need to **pass rules as values**, combine them in flexible ways, or use them with `Stream`, Java provides the **`Predicate<T>`** functional interface.

Three key default operations on `Predicate<T>` are **`and`**, **`or`**, and **`negate`**. They build new predicates from existing ones, corresponding to **and**, **or**, and **not** in Boolean logic. `and` and `or` also perform **short-circuit evaluation**: the right-hand predicate does not necessarily execute.

This lesson belongs to the **Java Functional Interfaces** chapter of the **FUNCTIONAL_PROGRAMMING** module. The topic connects higher-order functions, composition, pure functions, immutable data, lazy evaluation, and reasoning about side effects. We will move from standard Java rules to data filtering, validation examples, and trade-offs when using `Predicate` in software design.

**Version scope:** `java.util.function.Predicate` and the three methods `and`, `or`, `negate` have existed since **Java 8**. The static method **`Predicate.not`** and `String.isBlank()` were introduced in **Java 11**; snippets using them are marked clearly. Code illustrates common Java organization; explanations of algebraic laws assume **pure predicates that return normally** over the domain under consideration.

## Learning Objectives

After this lesson, learners will be able to:

1. State the signature of `Predicate<T>` and distinguish it from `Function<T,R>` and `Consumer<T>`.
2. Write and compose conditions using `and`, `or`, `negate`, including when using method references.
3. Predict **execution order** accurately and identify when the **right-hand predicate is skipped**.
4. Distinguish **constructing a predicate** from **evaluating a predicate**, avoiding confusion with program-wide lazy evaluation.
5. Place `null` guards and precondition checks in a **safe order**.
6. Understand De Morgan's laws, associativity, and transformation limits when conditions have side effects.
7. Use predicates in `Stream.filter`, `anyMatch`, `allMatch`, and `noneMatch` without misjudging evaluation timing.
8. Choose `Predicate<T>`, `BiPredicate<T,U>`, or primitive predicates when appropriate, and write clear boundary tests.

## 1. `Predicate<T>`: Function Taking `T`, Returning `boolean`

`Predicate<T>` is a **functional interface** in `java.util.function`. Its functional abstract method is:

```java
boolean test(T value);
```

Conceptually:

\[
Predicate<T> \approx T \rightarrow boolean
\]

A `Predicate<String>` value represents **a check** that accepts a `String` and returns `true` or `false`.

```java
import java.util.function.Predicate;

class BasicPredicate {
    static void demo() {
        Predicate<String> longEnough = text -> text.length() >= 5;

        System.out.println(longEnough.test("Java"));     // false
        System.out.println(longEnough.test("Lambda"));   // true
    }
}
```

`longEnough` can be **passed into another function**:

```java
import java.util.function.Predicate;

class Check {
    static <T> boolean passes(T value, Predicate<T> rule) {
        return rule.test(value);
    }

    static void demo() {
        boolean result = passes(18, age -> age >= 18);
        System.out.println(result); // true
    }
}
```

This uses **higher-order functions**: `passes` takes a function as a parameter. Merely having type `Predicate` does not prove a condition is pure; a lambda can still read the clock, mutate external variables, or call APIs.

### Why Is `Predicate` a Functional Interface Despite Having Multiple Methods?

Besides `test`, `Predicate` has `default` methods such as `and`, `or`, `negate` and `static` methods such as `isEqual`. These are **not** extra abstract methods that implementers must define, so the interface still has one valid SAM for lambdas.

| Member | Conceptual type | Role |
| --- | --- | --- |
| `test` | `T → boolean` | Evaluates a value |
| `and` | `Predicate<T> → Predicate<T>` | Creates an **AND** condition |
| `or` | `Predicate<T> → Predicate<T>` | Creates an **OR** condition |
| `negate` | `() → Predicate<T>` | Creates a negated condition |
| `isEqual` | `Object → Predicate<T>` | Creates a predicate checking equality per Java rules |
| `not` (Java 11+) | `Predicate<T> → Predicate<T>` | Negation in static method form |

Do not view `and` and `or` as Boolean operators on **two already-evaluated values**. They are methods that **construct a new predicate**, which will evaluate both checks when invoked with data.

## 2. `and`: Both Conditions Must Be True

Suppose a customer qualifies to buy a restricted product if they are **at least 18 years old** and have a **verified account**.

```java
import java.util.function.Predicate;

class Customer {
    final int age;
    final boolean verified;

    Customer(int age, boolean verified) {
        this.age = age;
        this.verified = verified;
    }
}

class AndExample {
    static void demo() {
        Predicate<Customer> adult = customer -> customer.age >= 18;
        Predicate<Customer> verified = customer -> customer.verified;

        Predicate<Customer> eligible = adult.and(verified);

        System.out.println(
            eligible.test(new Customer(20, true))
        ); // true

        System.out.println(
            eligible.test(new Customer(16, true))
        ); // false
    }
}
```

When calling:

```java
eligible.test(customer);
```

you can picture its Boolean meaning as:

```java
adult.test(customer) && verified.test(customer)
```

Crucially, **execution order** works as follows:

1. Run `adult.test(customer)` first.
2. If it returns `false`, return `false` immediately **without running `verified`**.
3. Only if `adult` returns `true`, run `verified.test(customer)`.
4. The final result is `true` when **both** return `true`.

Formula:

\[
(p \land q)(x)=p(x)\land q(x)
\]

where `∧` is implemented in Java with **short-circuiting**.

### Chaining Three or More Conditions

```java
Predicate<Customer> adult = c -> c.age >= 18;
Predicate<Customer> verified = c -> c.verified;
Predicate<Customer> reasonableAge = c -> c.age <= 120;

Predicate<Customer> allowed =
    adult.and(verified).and(reasonableAge);
```

Each `and` call builds a combined predicate; it does not check any customer when constructed. When `allowed.test(c)` is called, checks run in dependency order along the chain until one yields `false`.

**Design trade-off:** condition order can affect cost and safety. A **cheap, side-effect-free check likely to reject early** can often be placed ahead of expensive checks; however, never reorder when a condition depends on a precondition from an earlier one or has side effects that must be preserved.

## 3. `or`: At Least One Condition Needs to Be True

Suppose an item qualifies for free shipping if **the order exceeds a threshold** or **the customer has VIP privileges**.

```java
import java.util.function.Predicate;

class Shipping {
    static final class Order {
        final int totalCents;
        final boolean vip;

        Order(int totalCents, boolean vip) {
            this.totalCents = totalCents;
            this.vip = vip;
        }
    }

    static void demo() {
        Predicate<Order> overThreshold =
            order -> order.totalCents >= 50000;

        Predicate<Order> vipCustomer =
            order -> order.vip;

        Predicate<Order> freeShipping =
            overThreshold.or(vipCustomer);

        System.out.println(
            freeShipping.test(new Order(60000, false))
        ); // true

        System.out.println(
            freeShipping.test(new Order(10000, true))
        ); // true

        System.out.println(
            freeShipping.test(new Order(10000, false))
        ); // false
    }
}
```

Equivalent in Boolean value to:

```java
overThreshold.test(order) || vipCustomer.test(order)
```

Rules:

1. Run the left-hand predicate.
2. If the left side returns **`true`**, the `or` result is already known to be `true`; **skip the right side**.
3. Only if the left side returns **`false`**, evaluate the right-hand predicate.
4. Only when **both** return `false` is the final result `false`.

Formula:

\[
(p \lor q)(x)=p(x)\lor q(x)
\]

**Note on business meaning:** "VIP or large order" is an illustrative policy. In real systems, free-shipping rules may also depend on address, item category, time window, and budget policies. Those should be passed as explicit inputs and appropriate models rather than hidden in global variables.

## 4. `negate`: Negating a Condition

`negate()` returns a predicate whose outcome is **opposite** to the original predicate.

```java
import java.util.function.Predicate;

class NegateExample {
    static void demo() {
        Predicate<Integer> positive = value -> value > 0;
        Predicate<Integer> notPositive = positive.negate();

        System.out.println(notPositive.test(10)); // false
        System.out.println(notPositive.test(0));  // true
        System.out.println(notPositive.test(-3)); // true
    }
}
```

Logically:

\[
(\neg p)(x)=\neg(p(x))
\]

`negate` **does not just flip a variable name**. When invoked, it runs `p.test(x)` **once** and flips the returned Boolean:

```java
Predicate<String> empty = String::isEmpty;
Predicate<String> nonEmpty = empty.negate();
```

Here `nonEmpty` means "not empty," not "non-null" or "not whitespace-only." `String::isEmpty` requires a valid string receiver; calling `nonEmpty.test(null)` still risks a `NullPointerException`.

### Writing Readable Negated Conditions

```java
Predicate<Integer> adult = age -> age >= 18;
Predicate<Integer> minor = adult.negate();
```

Over the domain of valid ages, `minor` checks `age < 18`. Yet if the domain permits `-10`, `minor.test(-10)` also returns `true`. **Flipping a Boolean does not automatically add data-validity checks.**

Name and separate rules cleanly: "age less than 18" differs from "valid age data under 18." The two meanings may require distinct conditions.

## 5. Truth Tables and Short-Circuit Rules

Given two predicates `p` and `q` receiving the same value `x` and returning Boolean results normally:

| `p(x)` | `q(x)` (if evaluated) | `p.and(q)` | `p.or(q)` | `p.negate()` |
| --- | --- | --- | --- | --- |
| `false` | `false` | `false` | `false` | `true` |
| `false` | `true` | `false` | `true` | `true` |
| `true` | `false` | `false` | `true` | `false` |
| `true` | `true` | `true` | `true` | `false` |

This table shows **logical values** when both outcomes are known. During actual execution, Java does not necessarily call `q` in all four rows:

| Result of `p(x)` | Does `p.and(q)` call `q`? | Does `p.or(q)` call `q`? |
| --- | --- | --- |
| `false` | **No** | **Yes** |
| `true` | **Yes** | **No** |

With `negate`, there is no second predicate; the new method merely inverts the result of `p.test(x)`, so `negate` itself **introduces no extra short-circuit branch**.

Flowchart for `and`:

```mermaid
flowchart TD
    A["Call p.and(q).test(x)"] --> B["p.test(x)"]
    B --> C{"Does p return true?"}
    C -->|No| D["Result false; skip q"]
    C -->|Yes| E["q.test(x)"]
    E --> F["Return result of q"]
```

Flowchart for `or`:

```mermaid
flowchart TD
    A["Call p.or(q).test(x)"] --> B["p.test(x)"]
    B --> C{"Does p return true?"}
    C -->|Yes| D["Result true; skip q"]
    C -->|No| E["q.test(x)"]
    E --> F["Return result of q"]
```

**This is an evaluation-order guarantee of standard `Predicate` methods**, not merely an optimization hint. In tests with observable side effects, you can verify `q` is never called on the skipped branch.

## 6. Why `and` and `or` Differ from `&` and `|` on Booleans

In Java, **`&&` and `||`** are short-circuit Boolean operators. **`&` and `|`** can also take Boolean operands, yet **they evaluate both sides** (in addition to acting as bitwise operators on integer types).

```java
class Operators {
    static boolean leftFalse() {
        System.out.println("left");
        return false;
    }

    static boolean right() {
        System.out.println("right");
        return true;
    }

    static void demo() {
        boolean a = leftFalse() && right();
        // Prints "left"; does not print "right".

        boolean b = leftFalse() & right();
        // Prints both "left" and "right".
    }
}
```

For `or`:

```java
class OrOperators {
    static boolean leftTrue() {
        System.out.println("left");
        return true;
    }

    static boolean right() {
        System.out.println("right");
        return false;
    }

    static void demo() {
        boolean a = leftTrue() || right();
        // Only prints "left".

        boolean b = leftTrue() | right();
        // Prints both "left" and "right".
    }
}
```

`Predicate.and` uses **`&&`**-style semantics, and `Predicate.or` uses **`||`**-style semantics when `.test()` is invoked.

**Do not replace `p.and(q)` with a predicate that eagerly computes both `p.test(x)` and `q.test(x)`** if you want to keep short-circuit behavior:

```java
Predicate<String> p = s -> s != null;
Predicate<String> q = s -> s.length() >= 3;

Predicate<String> eagerBoth = text -> {
    boolean first = p.test(text);
    boolean second = q.test(text);
    return first && second;
};
```

The snippet above runs `q` **regardless of `p`'s result**, because `second` is computed before reaching `&&`. It yields the same Boolean in pure cases, yet differs in call count and behavior when `q` has side effects or throws exceptions.

## 7. Observing Execution Order with Logs: What Actually Runs?

To see this clearly, let us use an example that deliberately logs inside predicates. This is an **observation tool**, not a recommendation to put logging in every business condition.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

class TraceExample {
    static void demo() {
        List<String> trace = new ArrayList<>();

        Predicate<Integer> positive = n -> {
            trace.add("positive");
            return n > 0;
        };

        Predicate<Integer> even = n -> {
            trace.add("even");
            return n % 2 == 0;
        };

        Predicate<Integer> both = positive.and(even);

        System.out.println(both.test(-3)); // false
        System.out.println(trace);         // [positive]

        trace.clear();

        System.out.println(both.test(4)); // true
        System.out.println(trace);        // [positive, even]
    }
}
```

For a negative number, `positive` returns `false`, so `even` **does not run**. For a positive number, `even` runs next.

With `or`:

```java
trace.clear();
Predicate<Integer> either = positive.or(even);

either.test(3);  // true; trace only contains "positive".
trace.clear();

either.test(-4); // true; trace is "positive", "even".
```

The standalone lines in the `or` example assume they run inside the same scope where `trace`, `positive`, and `even` were declared in the previous snippet.

### Exceptions Are Also Bypassed by Short-Circuit Branches

```java
Predicate<String> alwaysFalse = text -> false;

Predicate<String> dangerous = text -> {
    throw new IllegalStateException("Ran dangerous");
};

boolean result = alwaysFalse.and(dangerous).test("anything");
// result == false; dangerous is never called.
```

Switch to:

```java
boolean result = alwaysFalse.or(dangerous).test("anything");
```

and `dangerous` **is called** because the left branch is `false`, throwing `IllegalStateException`. `Predicate.and`/`or` do not "catch" exceptions; they simply avoid calling the second predicate when the outcome is already determined.

## 8. Building a Predicate Does Not Run `.test()` Yet

`and` and `or` return **a new predicate object**, without needing a `T` value to check immediately:

```java
import java.util.function.Predicate;

class BuildVsRun {
    static void demo() {
        Predicate<String> nonEmpty = s -> !s.isEmpty();
        Predicate<String> longEnough = s -> s.length() >= 5;

        Predicate<String> combined = nonEmpty.and(longEnough);
        // Up to here, neither nonEmpty.test nor longEnough.test has run.

        boolean accepted = combined.test("Java 8");
        // Only here is the string checked.
    }
}
```

That is what "**compose conditions first, apply later**" means.

Still, distinguish two moments in time:

1. **Evaluating the argument when calling `and`/`or`**: Java evaluates the expression producing the right-hand argument **immediately when the method is called**.
2. **Evaluating the predicate via `test`**: checking data with the right-hand predicate can **be skipped** at `.test(x)` time via short-circuiting.

Example:

```java
import java.util.function.Predicate;

class ConstructionEffects {
    static Predicate<String> makeRight() {
        System.out.println("Creating right predicate");
        return s -> {
            System.out.println("Running right predicate");
            return s.length() > 3;
        };
    }

    static void demo() {
        Predicate<String> left = s -> false;

        Predicate<String> combined = left.and(makeRight());
        // Prints "Creating right predicate" immediately while building combined.

        combined.test("abc");
        // Does not print "Running right predicate": left was false.
    }
}
```

**Short-circuiting does not mean `makeRight()` is skipped when building the chain.** It only governs **calling `other.test(x)` inside the composed predicate**.

### The `other` Parameter Must Not Be `null`

By the standard contract of `Predicate.and` and `Predicate.or`, `other == null` causes a `NullPointerException` when **calling the composition method to build the combined predicate**:

```java
Predicate<String> p = s -> true;

// Causes NullPointerException at creation time, not waiting for .test():
// Predicate<String> invalid = p.and(null);
```

A `null` `Predicate` itself cannot have `.and(...)` called on it either. Generics and `@FunctionalInterface` do not prevent all `null` references at runtime.

## 9. `null` and Ordering Precondition Guards

A very practical example: check that a string is **not `null`** before reading its length.

```java
import java.util.Objects;
import java.util.function.Predicate;

class SafeStringCheck {
    static void demo() {
        Predicate<String> nonNull = Objects::nonNull;
        Predicate<String> nonBlankLength = s -> s.trim().length() >= 3;

        Predicate<String> safe = nonNull.and(nonBlankLength);

        System.out.println(safe.test(null));   // false
        System.out.println(safe.test(" ab ")); // false
        System.out.println(safe.test(" abc ")); // true
    }
}
```

If the input is `null`, `nonNull` returns `false`, so `s.trim()` is never called.

Now reverse the order:

```java
Predicate<String> unsafe =
    nonBlankLength.and(nonNull);

// unsafe.test(null) causes NullPointerException:
// tries trim() before checking null.
```

In this example, **`p.and(q)` and `q.and(p)` are not equivalent across the full data domain containing `null`**, even though Boolean AND is commutative when both checks are defined and side-effect-free.

**Design rule:** place **precondition guards** ahead of operations that are only safe when the precondition holds. Common cases:

- `x != null` before `x.method()`.
- `list != null` before `list.isEmpty()`.
- `index >= 0 && index < list.size()` before `list.get(index)`.
- Data successfully parsed before using the parsed type/value.
- Authorization checked at the **appropriate system boundary** before serving sensitive data.

Composed predicates make ordering readable, yet **do not replace external input validation** or DB/API guards when state can change after a check.

## 10. Negating `null`, Empty Strings, and Blank Strings

Distinguish three conditions:

```text
x is not null
x has at least one character
x has at least one non-whitespace character
```

They are **different**.

In Java 8:

```java
Predicate<String> nonNull = s -> s != null;
Predicate<String> nonEmpty = ((Predicate<String>) String::isEmpty).negate();

Predicate<String> safeNonEmpty = nonNull.and(nonEmpty);
```

`safeNonEmpty.test("")` returns `false`, yet `safeNonEmpty.test("   ")` returns `true` because a whitespace-only string is **not empty**.

Starting in Java 11, there is `String.isBlank()`:

```java
Predicate<String> nonBlank =
    ((Predicate<String>) String::isBlank).negate();

Predicate<String> safeNonBlank =
    ((Predicate<String>) Objects::nonNull).and(nonBlank);
```

`isBlank()` considers whitespace characters according to Java semantics, whereas `isEmpty()` only checks whether length is `0`. `trim()` in Java 8 is not completely equivalent to `isBlank()` for all Unicode characters.

If using Java 11 or later, this can be written more cleanly with `Predicate.not`, introduced later.

**Be careful with negation:** if `p = s -> s != null`, then `p.negate()` indeed checks `s == null`; however, if `p = s -> s.isBlank()`, `p.negate()` can still throw on `null`, **never automatically turning null into a valid string**.

## 11. De Morgan's Laws: Rewriting Conditional Boolean Expressions

In propositional logic, **De Morgan's laws** state:

\[
\neg(p \land q) \equiv (\neg p)\lor(\neg q)
\]

and:

\[
\neg(p \lor q) \equiv (\neg p)\land(\neg q).
\]

With Java predicates:

```java
import java.util.function.Predicate;

class DeMorgan {
    static void demo() {
        Predicate<Integer> positive = n -> n > 0;
        Predicate<Integer> even = n -> n % 2 == 0;

        Predicate<Integer> notBoth =
            positive.and(even).negate();

        Predicate<Integer> eitherNot =
            positive.negate().or(even.negate());

        System.out.println(notBoth.test(3));   // true
        System.out.println(eitherNot.test(3));  // true

        System.out.println(notBoth.test(4));   // false
        System.out.println(eitherNot.test(4));  // false
    }
}
```

Both expressions are equivalent **in Boolean result** for pure predicates that terminate normally over the appropriate value domain.

### Double Negation

\[
\neg(\neg p)\equiv p
\]

```java
Predicate<Integer> positive = n -> n > 0;

Predicate<Integer> twiceNegated =
    positive.negate().negate();

// For the same valid input, both predicates return the same Boolean.
```

**Same object not required:** `positive == twiceNegated` is not the criterion for verifying the law. `default` methods typically return **new function objects**, so we compare **behavior** rather than demanding identical reference identity.

### Do the Laws Permit Swapping Order?

`p && q` and `q && p` yield the same Boolean result when both conditions are **pure and terminate normally over the same domain**. However, Java guarantees `and` runs the left-hand predicate first; swapping them can change:

- How many times a condition executes.
- Ordering of logs, state writes, or service calls.
- Whether an exception is thrown.
- Evaluation cost.

Therefore, **Boolean mathematical equality is insufficient to claim two pipelines have identical runtime behavior** when conditions have side effects or are partial.

## 12. Associativity and Parentheses: Regrouping Without Reordering

Boolean logic is associative:

\[
(p \land q)\land r \equiv p\land(q\land r)
\]

\[
(p \lor q)\lor r \equiv p\lor(q\lor r).
\]

In Java:

```java
Predicate<Integer> p = n -> n > 0;
Predicate<Integer> q = n -> n < 100;
Predicate<Integer> r = n -> n % 2 == 0;

Predicate<Integer> leftGrouped = p.and(q).and(r);
Predicate<Integer> rightGrouped = p.and(q.and(r));
```

Under standard definitions and pure predicates, both yield the same result. Check order remains `p`, then `q` if needed, then `r` if needed.

However, structures mixing `and` and `or` must be **grouped intentionally**:

```java
Predicate<Integer> allowed =
    p.and(q.or(r));
```

differs from:

```java
Predicate<Integer> alsoPossible =
    p.and(q).or(r);
```

The two conditions can differ:

```text
p.and(q.or(r))   ≈ p && (q || r)

p.and(q).or(r)   ≈ (p && q) || r
```

If `p` is false and `r` is true, the first expression is false while the second is true.

### Good Habit

Use variables with business names and group with parentheses where needed:

```java
Predicate<Integer> withinQuota =
    p.and(q);

Predicate<Integer> exceptionalCase =
    r;

Predicate<Integer> approved =
    withinQuota.or(exceptionalCase);
```

Clear naming shows maintainers **which rules must hold together** and **which exceptional case is an alternative**.

## 13. `Predicate.not`: Convenient Negation Since Java 11

Since **Java 11**, `Predicate` has the static method:

```java
Predicate.not(predicate)
```

It returns a negated predicate, useful when passing a **method reference** directly to `Stream.filter`.

```java
import java.util.List;
import java.util.function.Predicate;
import java.util.stream.Collectors;
import java.util.stream.Stream;

class NotExample {
    static void demo() {
        List<String> names = Stream.of(
            "An", "", "  ", "Binh"
        )
        .filter(Predicate.not(String::isBlank))
        .collect(Collectors.toList());

        System.out.println(names); // [An, Binh]
    }
}
```

Equivalent in goal to:

```java
Predicate<String> isBlank = String::isBlank;
Predicate<String> notBlank = isBlank.negate();
```

`Predicate.not` is especially convenient with method references like `String::isBlank`, because a method reference does not itself have type `Predicate<String>` to call `.negate()` on directly:

```java
// DOES NOT COMPILE:
// Stream.of("a", "").filter(String::isBlank.negate());
```

Valid alternatives are using a typed variable or `Predicate.not(...)`.

**For Java 8:** `Predicate.not` and `String.isBlank` are unavailable; write an equivalent predicate tailored to actual data requirements, such as checking non-empty only:

```java
Predicate<String> nonEmpty = s -> !s.isEmpty();
```

Do not claim `!s.trim().isEmpty()` completely replaces `!s.isBlank()` for every Unicode string.

### Distinguishing `Predicate.not(p)` and `p.negate()`

- `p.negate()` is an **instance method on an already-typed predicate**.
- `Predicate.not(p)` is a **static method** taking a predicate and returning the negated predicate.
- Both have the same Boolean negation semantics in matching contexts.
- Neither has any special mechanism for handling `null` **input data** automatically; you must design guard conditions yourself.

## 14. Practical Scenario: Customer Eligibility Policy

Let us build a customer filtering example, separating **data**, **rules**, and **list traversal**.

```java
import java.util.Objects;
import java.util.function.Predicate;

final class CustomerProfile {
    private final int age;
    private final boolean verified;
    private final String country;
    private final boolean suspended;

    CustomerProfile(
        int age,
        boolean verified,
        String country,
        boolean suspended
    ) {
        this.age = age;
        this.verified = verified;
        this.country = country;
        this.suspended = suspended;
    }

    int age() { return age; }
    boolean verified() { return verified; }
    String country() { return country; }
    boolean suspended() { return suspended; }
}

class CustomerRules {
    static Predicate<CustomerProfile> eligible() {
        Predicate<CustomerProfile> present = Objects::nonNull;
        Predicate<CustomerProfile> adult = c -> c.age() >= 18;
        Predicate<CustomerProfile> verified = CustomerProfile::verified;
        Predicate<CustomerProfile> allowedCountry =
            c -> "VN".equals(c.country());
        Predicate<CustomerProfile> suspended = CustomerProfile::suspended;

        return present
            .and(adult)
            .and(verified)
            .and(allowedCountry)
            .and(suspended.negate());
    }
}
```

Explanation of order:

1. `present`: filters out `null` references **before accessing properties**.
2. `adult`: checks age only on valid objects.
3. `verified`: checks verification only if already of age.
4. `allowedCountry`: checks geographic policy if earlier conditions hold.
5. `suspended.negate()`: excludes suspended customers.

Usage:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class CustomerDemo {
    static void demo() {
        List<CustomerProfile> customers = Arrays.asList(
            new CustomerProfile(20, true, "VN", false),
            new CustomerProfile(16, true, "VN", false),
            new CustomerProfile(26, true, "VN", true),
            new CustomerProfile(30, false, "VN", false),
            null
        );

        List<CustomerProfile> approved = customers.stream()
            .filter(CustomerRules.eligible())
            .collect(Collectors.toList());

        System.out.println(approved.size()); // 1
    }
}
```

In this example, the checks and rule combination **do not mutate `CustomerProfile` objects**, and the filtered result contains qualifying objects. Even though fields are `final`, overall immutability still depends on whether every data component is mutable. With `String` and primitives as shown, the object has a relatively simple data model.

**Business limit:** `eligible()` returning `true` is only a **decision on the supplied data**; it does not verify real identity, system permissions, latest DB state, or transaction guarantees. For security-sensitive or concurrently changing data, conditions must also be enforced at a **trusted boundary**.

## 15. `Stream.filter` Is Lazy Intermediate, Not Automatically Early-Stopping

`Stream.filter(predicate)` is an **intermediate operation**. In a normal stream, building a pipeline with `filter` **does not immediately traverse all data**. Traversal normally occurs when a **terminal operation** is called.

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class LazyFilter {
    static void demo() {
        List<Integer> numbers = Arrays.asList(1, 2, 3, 4);

        java.util.stream.Stream<Integer> pipeline =
            numbers.stream().filter(n -> {
                System.out.println("Checking: " + n);
                return n % 2 == 0;
            });

        System.out.println("Pipeline built");
        // Does not print "Checking ..." during construction.

        List<Integer> evens =
            pipeline.collect(Collectors.toList());
        // Only here does it traverse to collect [2, 4].
    }
}
```

There are **two layers** of behavior:

- **Laziness in the pipeline:** `filter` does not traverse the stream when merely constructing the pipeline.
- **Short-circuiting in the predicate:** when an element is passed to `p.and(q).test(x)`, `q` may be skipped if `p` is false.

A terminal operation like `collect` normally must **traverse all relevant data** to build the result list. Thus `filter` **does not cause every pipeline to stop after the first matching element**.

### Single-Use Streams

Java streams can normally be **consumed only once**. Once a terminal operation has been called on `pipeline`, do not call a second terminal operation on the same stream:

```java
// After collect has consumed pipeline:
// pipeline.count(); // May throw IllegalStateException.
```

To traverse the list again, create a new stream from the list or use a source that can supply a fresh pipeline.

## 16. Short-Circuiting Terminal Operations: `anyMatch`, `allMatch`, `noneMatch`

Beyond short-circuiting **inside `Predicate.and/or`**, `Stream` has terminal operations capable of stopping before traversing all elements.

```java
import java.util.Arrays;
import java.util.List;

class MatchExample {
    static void demo() {
        List<Integer> values = Arrays.asList(2, 4, 7, 8);

        boolean anyOdd =
            values.stream().anyMatch(n -> n % 2 != 0);

        boolean allPositive =
            values.stream().allMatch(n -> n > 0);

        boolean noNegative =
            values.stream().noneMatch(n -> n < 0);

        System.out.println(anyOdd);      // true
        System.out.println(allPositive); // true
        System.out.println(noNegative);  // true
    }
}
```

| Terminal operation | Logical meaning | When it can stop early |
| --- | --- | --- |
| `anyMatch(p)` | Exists an element satisfying `p` | Found one matching element |
| `allMatch(p)` | Every element satisfies `p` | Found one non-matching element |
| `noneMatch(p)` | No element satisfies `p` | Found one matching element |

Combining both layers:

```java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

boolean found = values.stream()
    .anyMatch(positive.and(even));
```

- `anyMatch` can stop after finding **one positive even element**.
- For each element tested, `positive.and(even)` can skip the evenness check if the element is not positive.

**Do not infer exact predicate invocation counts when using parallel streams.** With `parallelStream`, the framework may evaluate elements in a different order, run checks concurrently, or finish in-flight work after another branch has already determined the overall result. Therefore, predicates used in streams should be **stateless and non-interfering** per the Stream API contract, avoiding reliance on log ordering or exact call counts.

### The Empty Stream Case

In predicate logic, `anyMatch` is the **existential** quantifier, `allMatch` is the **universal** quantifier, and `noneMatch` is "none exists."

```java
import java.util.stream.Stream;

class EmptyStream {
    static void demo() {
        boolean any = Stream.<Integer>empty()
            .anyMatch(n -> n > 0);   // false

        boolean all = Stream.<Integer>empty()
            .allMatch(n -> n > 0);   // true

        boolean none = Stream.<Integer>empty()
            .noneMatch(n -> n > 0);  // true
    }
}
```

`allMatch` returns `true` on an empty stream because there is no counterexample. This is **vacuous truth** in logic, not a Stream API bug. That is also why you must explicitly enforce **"list must be non-empty"** when business logic requires at least one element.

## 17. `BiPredicate<T,U>` and Primitive Predicates

Not every condition takes only a single value. **`BiPredicate<T,U>`** accepts two parameters:

```java
import java.util.function.BiPredicate;

class BiPredicateExample {
    static void demo() {
        BiPredicate<String, Integer> hasMinLength =
            (text, minimum) ->
                text != null && text.length() >= minimum;

        System.out.println(hasMinLength.test("Java", 4)); // true
        System.out.println(hasMinLength.test("FP", 4));   // false
    }
}
```

`BiPredicate` also has `and`, `or`, `negate`, with the same short-circuit semantics over **the input pair** `(T,U)`.

```java
BiPredicate<String, Integer> notNull =
    (text, minimum) -> text != null;

BiPredicate<String, Integer> longEnough =
    (text, minimum) -> text.length() >= minimum;

BiPredicate<String, Integer> safe =
    notNull.and(longEnough);
```

If `text == null`, `safe` returns `false` without calling `longEnough`.

### Primitive-Specialized Predicates

Java also provides:

```java
import java.util.function.IntPredicate;
import java.util.function.LongPredicate;
import java.util.function.DoublePredicate;
```

Example:

```java
IntPredicate positive = n -> n > 0;
IntPredicate even = n -> n % 2 == 0;

IntPredicate positiveEven = positive.and(even);

System.out.println(positiveEven.test(6));  // true
System.out.println(positiveEven.test(-2)); // false
```

`IntPredicate`, `LongPredicate`, and `DoublePredicate` can avoid **boxing/unboxing** compared to `Predicate<Integer>` when working extensively with primitive data.

However, choose primitive predicates only when **input data types and APIs support them**. In pipelines using `Stream<Integer>`, you may need to switch to `IntStream` or use an adapter. Avoid creating complex overloads between `Predicate<Integer>` and `IntPredicate` just to optimize a tiny check if it introduces **lambda ambiguity** at call sites.

## 18. `Predicate` vs `Function`: Checking or Transforming?

Although both are functional interfaces, they express two different intents:

| Interface | SAM method | Output type | Purpose |
| --- | --- | --- | --- |
| `Predicate<T>` | `test(T)` | `boolean` | True/false decision |
| `Function<T,R>` | `apply(T)` | `R` | Value transformation |
| `Consumer<T>` | `accept(T)` | `void` | Action, usually effectful |
| `Supplier<T>` | `get()` | `T` | Supply value when called |
| `BiPredicate<T,U>` | `test(T,U)` | `boolean` | Check on two inputs |

Example:

```java
import java.util.function.Function;
import java.util.function.Predicate;

class FunctionsAndPredicates {
    static void demo() {
        Function<String, Integer> length =
            String::length;

        Predicate<String> longEnough =
            text -> length.apply(text) >= 5;

        System.out.println(length.apply("Java"));       // 4
        System.out.println(longEnough.test("Lambda"));  // true
    }
}
```

`Function<T,Boolean>` can also express a Boolean-returning function, yet `Predicate<T>` has **clearer semantic intent**, built-in `and`, `or`, `negate`, and fits `Stream.filter` and `Match` methods cleanly.

**Purity does not follow from the interface name:** a `Consumer` can merely compute and discard a result, a `Predicate` can write logs, and a `Function` can make HTTP calls. The **contract and function body** determine effects, not the SAM name.

## 19. Side Effects, Substitutability, and Logical Transformations

In the FP model, an ideal predicate is a pure function:

\[
p : T \to Boolean
\]

Given identical inputs and immutable data, it returns the same result without producing effects. That lets developers use logical laws to simplify conditions by **result value**.

Yet Java code permits:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Predicate;

class StatefulPredicate {
    static void demo() {
        AtomicInteger attempts = new AtomicInteger();

        Predicate<String> firstThree =
            value -> attempts.incrementAndGet() <= 3;

        System.out.println(firstThree.test("x")); // true
        System.out.println(firstThree.test("x")); // true
        System.out.println(firstThree.test("x")); // true
        System.out.println(firstThree.test("x")); // false
    }
}
```

The same input `"x"` yields different outputs. This predicate is **impure**, and transformations based on Boolean algebra may fail to preserve behavior.

### Example of Commutativity Breaking at Runtime

```java
Predicate<String> safe = s -> s != null;
Predicate<String> startsWithA = s -> s.startsWith("A");
```

`safe.and(startsWithA).test(null)` returns `false`, whereas `startsWithA.and(safe).test(null)` throws `NullPointerException`. The two conditions are not **total** over domains containing `null`, so they cannot be swapped freely.

### Example of Cost and Logging

```java
Predicate<String> cheap = s -> {
    System.out.println("cheap");
    return false;
};

Predicate<String> expensive = s -> {
    System.out.println("expensive");
    return s.length() > 100;
};
```

`cheap.and(expensive)` will not run `expensive`, while `expensive.and(cheap)` runs `expensive` first. Both may return `false` on non-null data, yet **differ in invocation count and side-effect order**.

To reason soundly:

1. Define the **input domain** every predicate must support.
2. Prefer **pure and total** predicates over that domain.
3. Separate logging, network queries, and state mutation from decision conditions whenever possible.
4. If depending on external data, capture data into a **typed snapshot** and pass it to a pure checking function.
5. Optimize or reorder conditions only after accounting for **preconditions, cost, and side effects**.

## 20. Exceptions, `null`, and Type Limitations

`Predicate<T>.test` declares no checked exceptions. If a lambda calls a method throwing a checked exception, you must **handle it or change the contract** appropriately.

```java
import java.io.IOException;
import java.util.function.Predicate;

class CheckedFailure {
    static boolean readFlag(String key) throws IOException {
        throw new IOException("I/O unavailable");
    }

    static void demo() {
        // DOES NOT COMPILE if uncommented:
        // Predicate<String> p = key -> readFlag(key);

        Predicate<String> p = key -> {
            try {
                return readFlag(key);
            } catch (IOException exception) {
                // Example rule: unable to verify => false.
                return false;
            }
        };
    }
}
```

**Warning:** catching and returning `false` is only appropriate when **business logic genuinely defines** "unverifiable" as rejection. If you must distinguish "invalid" from "service unavailable," Boolean carries too little information; consider `Result<Boolean, Error>`, handling exceptions at the orchestration layer, or a typed error abstraction.

### Boolean Does Not State the Reason for Failure

```java
Predicate<String> valid = s -> s != null && !s.isEmpty();
```

`valid.test(s)` only returns `true`/`false`. If you need to know whether it is **missing data**, **invalid format**, or **insufficient permissions**, design a structured error type rather than running predicates and guessing the cause after getting `false`.

### A Predicate Coupled to External Data

When a predicate reads DB state, files, shared variables, or the clock, its result can change between two calls. **Short-circuit evaluation does not guarantee consistency** of that state. For transactional or security-critical workflows, checks must run at a trusted boundary with locking/synchronization or re-verification when applying the action.

## 21. Testing Short-Circuit Order and Properties

Predicate tests should fall into two groups:

- **Logical correctness:** outputs on true, false, and boundary cases.
- **Short-circuit / precondition behavior:** unnecessary branches are not called, invalid data is not dereferenced.

### Testing `and`

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Predicate;

class AndTests {
    static void demo() {
        AtomicInteger rightCalls = new AtomicInteger();

        Predicate<Integer> left = n -> n > 0;
        Predicate<Integer> right = n -> {
            rightCalls.incrementAndGet();
            return n % 2 == 0;
        };

        Predicate<Integer> rule = left.and(right);

        if (rule.test(-2)) {
            throw new AssertionError("Expected false");
        }

        if (rightCalls.get() != 0) {
            throw new AssertionError("Right evaluated unexpectedly");
        }

        if (!rule.test(4)) {
            throw new AssertionError("Expected true");
        }

        if (rightCalls.get() != 1) {
            throw new AssertionError("Right not evaluated when needed");
        }
    }
}
```

### Testing `or`

```java
AtomicInteger rightCalls = new AtomicInteger();

Predicate<Integer> left = n -> n > 0;
Predicate<Integer> right = n -> {
    rightCalls.incrementAndGet();
    return n == 0;
};

Predicate<Integer> rule = left.or(right);

rule.test(2);  // true; does not call right.
rule.test(0);  // true; calls right once.

// rightCalls.get() == 1
```

The `or` snippet is an abbreviated pattern, assuming imports for `AtomicInteger` and `Predicate` as in the previous example.

### Testing De Morgan's Law on Sample Data

```java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

Predicate<Integer> left = positive.and(even).negate();
Predicate<Integer> right =
    positive.negate().or(even.negate());

for (int n = -10; n <= 10; n++) {
    if (left.test(n) != right.test(n)) {
        throw new AssertionError("Mismatch at " + n);
    }
}
```

These examples are **tests over a finite set of values**, not a proof for every possible `Predicate` function. Tests with counters intentionally introduce side effects to observe execution timing; they should not be copied as patterns for **pure business predicates**.

## 22. Common Misconceptions

| Claim | Accurate understanding |
| --- | --- |
| "`Predicate.and` runs both conditions." | Not always. If left is `false`, right **does not run**. |
| "`Predicate.or` runs both conditions." | Not always. If left is `true`, right **does not run**. |
| "`negate` checks the predicate twice." | No. It calls the original predicate on `.test()` and inverts the Boolean. |
| "Building `p.and(q)` already runs `p.test` and `q.test`." | No. Building a predicate does not evaluate data yet. |
| "If `q` is returned by a method, `p.and(makeQ())` skips `makeQ()` when `p` is false." | False. Java evaluates **arguments** at construction time; only `q.test` is short-circuited. |
| "`and` is like the `&` operator on Booleans." | No. `&` evaluates both sides; `and` uses `&&` semantics. |
| "`or` is like the `|` operator on Booleans." | No. `|` evaluates both sides; `or` uses `||` semantics. |
| "`p.and(q)` is always runtime-equivalent to `q.and(p)`." | Only for Boolean outcomes of pure, total predicates; order can change exceptions and effects. |
| "`negate` turns a null string into non-empty." | No. Negating a call on null can still throw. |
| "`filter` automatically stops after one matching element." | No. `filter` is an intermediate operation; the terminal operation determines traversal. |
| "`parallelStream().anyMatch` always invokes predicates strictly in order." | No. Ordering and exact evaluation counts can vary in parallel runs. |
| "`allMatch` on an empty stream returns `false`." | No. Returns `true` by vacuous truth. |
| "`Predicate.not` has existed since Java 8." | No. Introduced in Java 11. |
| "`Predicate` guarantees a pure callback." | No. Lambdas can still read/write state and throw exceptions. |
| "Boolean `false` explains why data is invalid." | No. When multiple reasons are needed, use structured errors. |

## 23. Self-Check Exercises and Solutions

### Exercise 1 — Where Does `and` Stop?

```java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

boolean result = positive.and(even).test(-4);
```

**Question:** Does `even.test(-4)` run? What is the result?

**Answer:** Does not run because `positive.test(-4)` already returned `false`. Final result is `false`.

### Exercise 2 — Where Does `or` Stop?

```java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

boolean result = positive.or(even).test(3);
```

**Answer:** `positive.test(3)` returns `true`, so `even.test(3)` does not run. Result is `true`.

### Exercise 3 — Negating a Condition

Given `Predicate<String> empty = String::isEmpty;`, create `notEmpty` and predict `notEmpty.test("")`.

**Answer:**

```java
Predicate<String> notEmpty = empty.negate();
```

`notEmpty.test("")` returns `false`.

### Exercise 4 — `null` Guard

Which condition is `null`-safe?

```java
Predicate<String> nonNull = s -> s != null;
Predicate<String> longEnough = s -> s.length() >= 3;

// A:
Predicate<String> a = nonNull.and(longEnough);

// B:
Predicate<String> b = longEnough.and(nonNull);
```

**Answer:** A is safe: `a.test(null)` returns `false`. B calls `length()` before checking `null`, throwing `NullPointerException`.

### Exercise 5 — Building vs Running

```java
Predicate<Integer> never = n -> false;

Predicate<Integer> combined = never.and(
    n -> {
        System.out.println("right");
        return true;
    }
);
```

**Question:** Is `"right"` printed when creating `combined`? What about when calling `combined.test(10)`?

**Answer:** Nothing prints during construction. When calling `test(10)`, `never` returns `false`, so the right lambda does not run and prints nothing.

### Exercise 6 — `&&` vs `&`

```java
boolean result = false && helper();
boolean result2 = false & helper();
```

Suppose `helper()` returns `true` and logs. **Answer:** The first line does not call `helper()`; the second line calls `helper()` even though the final result is still `false`.

### Exercise 7 — De Morgan

Write a predicate logically equivalent to `adult.and(verified).negate()` using `or`.

**Answer:**

```java
Predicate<Customer> denied =
    adult.negate().or(verified.negate());
```

Boolean-equivalent when both conditions are pure and total over the domain considered.

### Exercise 8 — A Surprising Empty Stream Result

```java
boolean allAdult = Stream.<Integer>empty()
    .allMatch(age -> age >= 18);
```

**Answer:** `allAdult` is `true` because there are no violating elements. If business rules require at least one age, check **non-emptiness** separately.

### Exercise 9 — Choosing a Java 11+ API

To exclude whitespace-only strings from `Stream<String>`, use `Predicate.not`.

**Answer:**

```java
List<String> values = Stream.of("A", "", "  ", "B")
    .filter(Predicate.not(String::isBlank))
    .collect(Collectors.toList());
```

Result is `["A", "B"]` (assuming `List`, `Stream`, `Predicate`, `Collectors` imports). If data can contain `null`, filter `Objects::nonNull` **before** `String::isBlank`.

### Exercise 10 — Comparing `Predicate` with `Result`

An input validator needs to report three errors: missing code, invalid format, and locked code. Is returning Boolean from `Predicate<String>` enough to display the exact message?

**Answer:** Not without additional data. A Predicate only indicates true/false. Use `Result<Value, ValidationError>` or a labeled pass/fail type with error details; predicates can still serve as individual check pieces.

### Exercise 11 — Exceptions and Short-Circuiting

```java
Predicate<String> falseRule = s -> false;
Predicate<String> throwingRule = s -> {
    throw new IllegalArgumentException("bad");
};
```

**Question:** Which call returns `false` without throwing an exception?

```java
falseRule.and(throwingRule).test("x");
falseRule.or(throwingRule).test("x");
```

**Answer:** The first call returns `false` without calling `throwingRule`. The second call must invoke `throwingRule` because the left side is `false`, so it throws the exception.

### Exercise 12 — Choosing the Right Type

A check receives `String code` and `int minLength`. Choose `Predicate<String>`, `BiPredicate<String,Integer>`, or `Function<String,Boolean>`?

**Answer:** To keep **both inputs** at the call site, `BiPredicate<String,Integer>` expresses intent clearest; if `minLength` is a fixed policy captured in a closure, `Predicate<String>` fits. `Function<String,Boolean>` can return Boolean too, yet lacks condition-specific intent and `and`/`or`/`negate`.

## 24. Checklist When Designing Composed Conditions

Before writing or modifying a predicate chain, ask yourself:

1. **What type is being checked?** Does `Predicate<T>`, `BiPredicate<T,U>`, or a primitive predicate fit best?
2. **Which conditions have preconditions?** Do you need `null`, bounds, or state checks before accessing data?
3. **Is the policy AND or OR?** Must **all** conditions hold, or **at least one**?
4. **What is negation negating?** Did you distinguish "invalid," "missing data," and "opposite business meaning"?
5. **What is the execution order?** `and` short-circuits when left is false; `or` short-circuits when left is true.
6. **Are you building the predicate or running `.test()`?** Does the expression creating the right-hand predicate have effects at build time?
7. **Is the predicate pure and total?** Does it log, mutate state, do I/O, throw errors, or read mutable data?
8. **Are logical laws safe to apply?** Do De Morgan or reordering steps respect effect and domain assumptions?
9. **Which stream operation filters?** `filter`, `collect`, `anyMatch`, `allMatch`, `noneMatch` have different evaluation behaviors.
10. **Could the stream be empty or `null`?** Have you considered `allMatch`/`noneMatch` on empty streams and guarded receivers?
11. **Are you on Java 11+?** Are `Predicate.not` and `String.isBlank` supported by the project's Java version?
12. **Does Boolean carry enough information?** If callers need rejection reasons, should you return a structured error type instead of just `false`?
13. **Have edge cases been tested?** Valid/invalid inputs, `null`, empty inputs, short-circuiting, and multi-branch conditions.

**Conclusion:** `Predicate.and`, `or`, and `negate` turn individual checks into **reusable, composable function values**. `and` runs the right condition only if the left is true; `or` runs the right condition only if the left is false; `negate` inverts a condition's Boolean. Understanding **short-circuiting**, **construction time versus evaluation time**, **precondition guard order**, and **the impact of side effects** lets you design rules that are both readable and semantically sound. In functional programming style, pure predicates over immutable data form a solid foundation for composing logic, while checks involving I/O, detailed errors, or transactions need dedicated abstractions and boundaries.
