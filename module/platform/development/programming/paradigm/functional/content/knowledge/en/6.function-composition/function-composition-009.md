# Combining Conditions with and, or, and not

A program often has to make decisions based on **multiple conditions**: an order has sufficient value *and* the account is verified; the buyer is a member *or* the shipping address is inside the supported region; the payment is not on a blocklist. Writing everything inside one long expression makes it easy to miss negation signs, misread evaluation order, or overlook a condition quietly reading external state.

In functional programming, we can represent each condition as a **predicate**—a function taking data and returning a true/false value—and **compose predicates using AND, OR, and NOT** to form larger rules. These combinators connect directly to Boolean algebra, yet in real code we must also reason about **invocation order, short-circuiting, errors, null values, side effects, and trusted data sources**.

This lesson belongs to the **Function Composition** chapter of the **FUNCTIONAL_PROGRAMMING** module. The module's goal is understanding pure functions, immutability, higher-order functions, composition, and reasoning about side effects; therefore, we do not just study three logical operators—we learn how to turn them into **named, typed, testable, and reusable rules**. The primary examples use **Java 8+ with Predicate<T>**, followed by **TypeScript** comparisons showing that higher-order function composition does not depend solely on Java syntax.

**Example scope:** shipping-fee waiver or display-eligibility rules in this lesson are pedagogical examples. They **do not replace** real identity verification, authorization, fraud prevention, payment transactions, or legal compliance checks in an e-commerce system.

## Learning Objectives

After this lesson, you can:

1. Explain a predicate as a **function returning Boolean** and why it serves as a suitable function value for composition.
2. Accurately interpret **AND, OR, and NOT**, including truth tables and parenthesization rules.
3. Use **Predicate.and, Predicate.or, and Predicate.negate** in Java 8.
4. Distinguish **Predicate.negate()** in Java 8 from **Predicate.not(...)** introduced only in Java 11.
5. Build generic combinators **and, or, not, allOf, anyOf, noneOf** in TypeScript.
6. Explain **short-circuiting**: the right-hand side is not always invoked; ordering can prevent null dereference errors, yet can also alter side effects.
7. Apply **De Morgan's laws, identity elements, associativity, and commutativity** when mathematical assumptions hold.
8. Extract named subconditions from long expressions, control operator precedence, and read business policies accurately.
9. Test **truth tables, boundary cases, empty lists, errors, and invalid inputs**.
10. Avoid design mistakes such as putting I/O inside predicates, letting untrusted inputs decide permissions, or negating with the wrong scope.

## 1. Predicate: Turning a Condition into a Function

### 1.1. From a Boolean Expression to a Function Value

A conditional expression can be written directly:

~~~typescript
const amount = 700;
const eligible = amount >= 500;
console.log(eligible); // true
~~~

When we want to **apply the same rule to many values**, we turn the condition into a function:

~~~typescript
const atLeast500 = (amount: number): boolean =>
  amount >= 500;

console.log(atLeast500(700)); // true
console.log(atLeast500(300)); // false
~~~

**atLeast500** is a *predicate*: it takes a number and returns a Boolean. We can assign it to a variable, pass it to `filter`, compose it with other conditions, or store it in a data structure—because **functions are first-class values**.

### 1.2. Predicate vs. Ordinary Function

Type-wise, a predicate is a special case:

\[
p:T\rightarrow\{\mathrm{true},\mathrm{false}\}
\]

A general `Function<T,R>` returns any `R`, whereas `Predicate<T>` returns Boolean. In Java:

~~~java
import java.util.function.Function;
import java.util.function.Predicate;

Function<String, Integer> length = String::length;
Predicate<String> hasAtLeastFiveChars =
    s -> s.length() >= 5;

System.out.println(length.apply("functional")); // 10
System.out.println(
    hasAtLeastFiveChars.test("hello")
); // true
~~~

The core method of **Predicate<T>** is **boolean test(T value)**. A Predicate can serve as a `Stream.filter` callback or be invoked directly with `test`.

### 1.3. A Predicate Is Not Automatically Pure

~~~java
Predicate<Integer> greaterThanTen = n -> n > 10;
~~~

The predicate above can be pure for valid Integer inputs. However:

~~~java
java.util.concurrent.atomic.AtomicInteger counter =
    new java.util.concurrent.atomic.AtomicInteger();

Predicate<Integer> counted = n -> {
    counter.incrementAndGet();
    return n > 10;
};
~~~

The **counted** predicate has a side effect even though its return type is still boolean. `AtomicInteger` provides atomic increments, yet **does not make the function pure**. Composing conditions with `and`/`or`/`not` does not automatically eliminate side effects from sub-predicates.

### 1.4. Testing a Condition and Performing an Action Are Different Concepts

~~~text
Predicate<Order>:
  Order -> boolean
  "Does the order satisfy the rule?"

Consumer<Order>:
  Order -> void
  "Perform an action on the order."
~~~

When using predicates, prefer **computing a decision** and returning data. Actions like charging money, saving to DB, or sending notifications belong in orchestration layers with dedicated error and transaction contracts.

## 2. Boolean Algebra: Three Core Operations

Let `p` and `q` be two conditions returning `true` or `false`.

### 2.1. AND — Both Must Be True

\[
(p\land q)(x)=p(x)\land q(x)
\]

Example: the customer must be **verified** AND **have enough points** to receive a perk.

~~~typescript
const verified = true;
const hasEnoughPoints = false;
console.log(verified && hasEnoughPoints); // false
~~~

**AND** is true only when both propositions are true.

### 2.2. OR — At Least One Condition Is True

\[
(p\lor q)(x)=p(x)\lor q(x)
\]

Example: the buyer is a **member** OR inside a **free-shipping region**.

~~~typescript
const isMember = false;
const isDomestic = true;
console.log(isMember || isDomestic); // true
~~~

**OR** includes the case where both sides are true; it is not **exclusive OR (XOR)**.

### 2.3. NOT — Negating a Condition

\[
(\neg p)(x)=\neg(p(x))
\]

Example: the order is **not blocked**:

~~~typescript
const blocked = false;
console.log(!blocked); // true
~~~

Negation applies to the **entire specified condition**. Hence **not(A or B)** differs from **not(A) or B**.

### 2.4. Truth Table

| p | q | p AND q | p OR q | NOT p |
| --- | --- | --- | --- | --- |
| false | false | false | false | true |
| false | true | false | true | true |
| true | false | false | true | false |
| true | true | true | true | false |

Check all four rows when writing tests for a pair of predicates. Many bugs appear not in the "both true" case, but when **exactly one condition holds**.

### 2.5. AND and OR Are Not Interchangeable

Suppose:

- V = account is verified.
- P = sufficient points.
- M = member.

**V AND P** requires both. **V OR P** permits either one. In security- or money-related checks, picking the wrong operator can **widen access** or **falsely reject** requests.

Never pick OR merely to be "more flexible." The operator must match the **semantics confirmed by the business owner**.

## 3. Operator Precedence and the Role of Parentheses

### 3.1. How Are NOT, AND, and OR Grouped?

In Java/JavaScript/TypeScript, for standard Boolean operators **!, &&, ||**, precedence order is:

1. **!** — negation.
2. **&&** — conjunction.
3. **||** — disjunction.

Therefore:

~~~typescript
const a = true;
const b = false;
const c = false;

console.log(a || b && c);   // true
console.log((a || b) && c); // false
~~~

The first expression is parsed as **a || (b && c)**, not **(a || b) && c**. With the same three conditions, changing parentheses alone flips the decision.

### 3.2. Write Policies by Meaning, Not by Precedence Memory

~~~typescript
type Customer = Readonly<{
  verified: boolean;
  member: boolean;
  vip: boolean;
}>;

function eligible(customer: Customer): boolean {
  return customer.verified &&
    (customer.member || customer.vip);
}
~~~

This rule reads as **verified AND (member OR VIP)**. Dropping the parentheses and writing **verified && member || vip** allows an unverified VIP to pass because the `vip` branch sits outside the AND.

### 3.3. Named Predicates Clarify Condition Grouping

~~~typescript
const verified = (c: Customer) => c.verified;
const membership = (c: Customer) => c.member;
const vip = (c: Customer) => c.vip;

const membershipOrVip = (c: Customer) =>
  membership(c) || vip(c);

const accepted = (c: Customer) =>
  verified(c) && membershipOrVip(c);
~~~

**Naming condition groups** makes code review far clearer than a long expression, especially when `NOT` appears at multiple nesting levels. This is a design-level benefit of composition, not just fewer characters.

### 3.4. Inverting NOT Scope Causes Bugs

~~~typescript
const isLate = true;
const isFraud = false;

console.log(!(isLate || isFraud));  // false
console.log(!isLate || isFraud);    // false

const a2 = false;
const b2 = true;
console.log(!(a2 || b2)); // false
console.log(!a2 || b2);   // true
~~~

Two expressions can accidentally yield the same output on one case while **not being equivalent** across all pairs of values. That is why truth tables and boundary tests matter instead of single examples.

## 4. Java 8: Predicate.and, Predicate.or, and Predicate.negate

Since **Java 8**, **java.util.function.Predicate<T>** has provided built-in combinators:

| Method | Meaning | When Does the Second Condition Run? |
| --- | --- | --- |
| **p.and(q)** | p AND q | Only when p returns true |
| **p.or(q)** | p OR q | Only when p returns false |
| **p.negate()** | NOT p | No second condition |

These are **default methods** returning a new `Predicate`. Calling `and`/`or`/`negate` builds **a composed rule**; sub-predicates do not execute simply because you constructed that rule.

### 4.1. Writing in Java 8

~~~java
import java.util.function.Predicate;

Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

Predicate<Integer> positiveAndEven =
    positive.and(even);
Predicate<Integer> positiveOrEven =
    positive.or(even);
Predicate<Integer> notPositive =
    positive.negate();

System.out.println(positiveAndEven.test(4)); // true
System.out.println(positiveAndEven.test(3)); // false
System.out.println(positiveOrEven.test(-2)); // true
System.out.println(notPositive.test(-1));    // true
~~~

Here **positive**, **even**, and the composed results all have type `Predicate<Integer>`. We can store, pass, and reuse them as function values.

### 4.2. Why Does .and Return a New Predicate Instead of Boolean?

~~~java
Predicate<Integer> combined = positive.and(even);
// combined is an unevaluated rule waiting for a number.

boolean result = combined.test(8);
// Here is when the rule actually evaluates.
~~~

**positive.and(even)** follows the first-class function model: it constructs a combined function value. **combined.test(8)** supplies data to evaluate it.

Similarly, Java has direct operators for boolean values:

~~~java
boolean direct = 8 > 0 && 8 % 2 == 0;
~~~

Both can yield the same result, yet `Predicate` shines when you need to **pass rules** into a Stream, service, or rule-accepting function.

### 4.3. Negation in Java 8: .negate()

~~~java
Predicate<String> empty = String::isEmpty;
Predicate<String> nonEmpty = empty.negate();

System.out.println(nonEmpty.test("A")); // true
System.out.println(nonEmpty.test(""));  // false
~~~

For a **null string**, both `String::isEmpty` and its negated predicate can still throw `NullPointerException`. **Negating the result** does not **turn a partial function into a null-safe function**.

**Version compatibility note:** Java 8 uses **predicate.negate()**. The static utility **Predicate.not(predicate)** was only added in **Java 11**; do not use it in examples declared to run on Java 8.

### 4.4. Comparing .negate and Predicate.not

~~~java
// Java 8:
Predicate<String> nonEmpty8 =
    ((Predicate<String>) String::isEmpty).negate();

// Java 11+ can use:
// Predicate<String> nonEmpty11 =
//     Predicate.not(String::isEmpty);
~~~

Both produce a negated predicate, yet their **signatures and API levels differ**. On Java 8, you can define your own helper if you want `not`-like syntax:

~~~java
static <T> Predicate<T> not(Predicate<T> p) {
    return p.negate();
}
~~~

To avoid overload or type-inference errors, sometimes you must **provide an explicit target type** for method references.

### 4.5. Combining Named Groups

~~~java
Predicate<Integer> adultAge = age -> age >= 18;
Predicate<Integer> seniorAge = age -> age >= 65;
Predicate<Integer> youngAdult =
    adultAge.and(seniorAge.negate());

System.out.println(youngAdult.test(20)); // true
System.out.println(youngAdult.test(70)); // false
~~~

**youngAdult** reads as "at least 18 and not 65 or older." When policy changes, we can update the corresponding sub-predicate and test it independently.

### 4.6. A Classic Parenthesization Mistake with Not

~~~java
Predicate<Integer> divisibleByTwo = n -> n % 2 == 0;
Predicate<Integer> divisibleByThree = n -> n % 3 == 0;

Predicate<Integer> neither =
    divisibleByTwo.or(divisibleByThree).negate();

Predicate<Integer> mistaken =
    divisibleByTwo.negate().or(divisibleByThree);

System.out.println(neither.test(3));  // false
System.out.println(mistaken.test(3)); // true
~~~

In **neither**, `negate` negates the **entire OR** because it is chained after combining the two predicates. In **mistaken**, `negate` only negates divisibility by 2, and then ORs with divisibility by 3.

## 5. Short-Circuiting: Later Conditions Might Not Run

### 5.1. Left-to-Right Evaluation Rule

In **Java Predicate.and**, when `p` returns false, `q` **is not evaluated**. In **Predicate.or**, when `p` returns true, `q` **is not evaluated**. This matches the short-circuiting behavior of Java's **&&** and **||** operators.

~~~text
p AND q:
  p = false -> result is false -> skip q
  p = true  -> must evaluate q

p OR q:
  p = true  -> result is true -> skip q
  p = false -> must evaluate q
~~~

### 5.2. Demonstrating with Traceable Callbacks

~~~java
import java.util.function.Predicate;

Predicate<Integer> first = n -> {
    System.out.print("A ");
    return n > 0;
};
Predicate<Integer> second = n -> {
    System.out.print("B ");
    return n % 2 == 0;
};

boolean firstResult = first.and(second).test(-2);
// Prints: A
// firstResult == false

System.out.println();
boolean secondResult = first.or(second).test(2);
// Prints: A
// secondResult == true
~~~

**Printing is a side effect**, so this example is strictly for observing evaluation order. In domain predicates, prefer not logging or mutating state inside branches so composition stays easy to reason about.

### 5.3. Short-Circuiting Enables Null Safety

~~~java
Predicate<String> notNull = s -> s != null;
Predicate<String> startsWithA = s -> s.startsWith("A");

Predicate<String> safe =
    notNull.and(startsWithA);

System.out.println(safe.test(null));    // false
System.out.println(safe.test("Apple")); // true
~~~

On `null`, `notNull` returns false so `startsWithA` **never runs**, avoiding a null dereference. Reverse the order, however:

~~~java
Predicate<String> unsafe =
    startsWithA.and(notNull);
// unsafe.test(null) can throw NullPointerException.
~~~

**AND is truth-value commutative** on defined booleans, yet **swapping two partial predicates can change errors and effects**.

### 5.4. OR Can Guard Default or Missing Checks

~~~java
Predicate<String> isMissing = s -> s == null;
Predicate<String> isBlank = s -> s.trim().isEmpty();

Predicate<String> missingOrBlank =
    isMissing.or(isBlank);

System.out.println(missingOrBlank.test(null)); // true
System.out.println(missingOrBlank.test("  ")); // true
~~~

For null, `isMissing` returns true so `isBlank` does not run. Reversing to `isBlank.or(isMissing)` crashes on null. In real code, you can also **combine them into one explicit total predicate**:

~~~java
Predicate<String> missingOrBlankSimple =
    s -> s == null || s.trim().isEmpty();
~~~

A simpler expression can be preferable when the two halves do not need independent reuse.

### 5.5. Comparing &&, || with &, |

For boolean operands in Java, **&&** and **||** short-circuit; **&** and **|** on booleans evaluate **both sides**. Do not interchange them carelessly when expressions can throw or perform effects.

~~~java
String name = null;
boolean okay = name != null && name.length() > 0;
// boolean broken = name != null & name.length() > 0;
// broken evaluates the right-hand side and throws.
~~~

`Predicate.and` and `Predicate.or` carry a **short-circuit contract** and are not equivalent to eager evaluation of both conditions.

### 5.6. What If a Predicate Throws an Exception?

Java's `Predicate.and`/`or` **do not swallow exceptions** thrown by evaluated predicates. When one condition throws, subsequent unevaluated conditions never run along that execution path. For example:

~~~java
Predicate<String> mustParse = s ->
    Integer.parseInt(s) > 10;
Predicate<String> allowed = s -> true;

// mustParse.and(allowed).test("abc")
// -> NumberFormatException.
~~~

Never treat an exception as `false` and automatically **OR with a fallback rule** in critical decisions. Invalid data errors, I/O failures, and genuinely false conditions **mean different things**; define explicit error policies at the right layer.

## 6. Algebraic Laws for Reading and Transforming Expressions

For **total, pure, deterministic** predicates, Boolean laws help verify correctness and refactor expressions. If callbacks touch mutable state, throw exceptions, or trigger side effects, **Boolean value equivalence** is insufficient for **program behavioral equivalence**.

### 6.1. Identity Elements

Let **TRUE** be the predicate always returning true, and **FALSE** the predicate always returning false:

\[
p\land\mathrm{TRUE}=p,\qquad
p\lor\mathrm{FALSE}=p
\]

~~~typescript
const always = <T>(_value: T): boolean => true;
const never = <T>(_value: T): boolean => false;
~~~

This is useful when building **allOf** or **anyOf** over a potentially empty list of rules.

### 6.2. Annihilation (Absorption by Constants)

\[
p\land\mathrm{FALSE}=\mathrm{FALSE},\qquad
p\lor\mathrm{TRUE}=\mathrm{TRUE}
\]

At the Boolean value level, both identities always hold. Yet **p.and(alwaysFalse)** may still call `p` before returning false; if `p` has side effects or throws, optimizing it directly to `false` **does not preserve execution trace**. Apply algebraic rewrites freely only when predicates are pure and error contracts allow it.

### 6.3. Associativity

\[
(p\land q)\land r=p\land(q\land r)
\]

\[
(p\lor q)\lor r=p\lor(q\lor r)
\]

For pure predicates, we can regroup conditions without changing the result. In Java, **p.and(q).and(r)** and **p.and(q.and(r))** both still evaluate conditions left-to-right when invoked, though side-effecting code must still be verified against specific contracts rather than relying solely on algebra.

### 6.4. Commutativity

\[
p\land q=q\land p,\qquad
p\lor q=q\lor p
\]

This law holds for **Boolean values**. In a program, `p.and(q)` and `q.and(p)` can differ in **execution order, errors, timing, and side effects**. For instance, a null guard must precede a dereferencing predicate; a later predicate may be short-circuited and skipped.

### 6.5. Double Negation

\[
\neg(\neg p)=p
\]

~~~java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> sameTruth =
    positive.negate().negate();
~~~

`sameTruth` yields the same Boolean output as `positive` for all valid inputs. They need not share **object identity**; never compare predicate meaning with `===` or `==`.

### 6.6. De Morgan's Laws

Two crucial laws:

\[
\neg(p\land q)=\neg p\lor\neg q
\]

\[
\neg(p\lor q)=\neg p\land\neg q
\]

Example:

~~~java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

Predicate<Integer> notBoth =
    positive.and(even).negate();
Predicate<Integer> notBothExpanded =
    positive.negate().or(even.negate());

Predicate<Integer> neither =
    positive.or(even).negate();
Predicate<Integer> neitherExpanded =
    positive.negate().and(even.negate());
~~~

**notBoth** and **notBothExpanded** share identical truth tables when predicates are total computations. So do **neither** and **neitherExpanded**. When rewriting, preserve exact **NOT scope** and callback order if errors or effects exist.

### 6.7. Distributivity

\[
p\land(q\lor r)=(p\land q)\lor(p\land r)
\]

\[
p\lor(q\land r)=(p\lor q)\land(p\lor r)
\]

Both laws help restructure conditions, yet on the right-hand side **p may be called twice** along certain paths, unlike the left-hand side. If `p` is expensive or effectful, weigh that cost and snapshot/reuse shared results when appropriate.

### 6.8. Absorption

\[
p\lor(p\land q)=p
\]

\[
p\land(p\lor q)=p
\]

Very helpful for eliminating redundant branches in pure logical expressions. However, if `p` has side effects, simplifying away a call alters behavior; always **remove side effects from predicates** before performing algebraic simplification.

## 7. Composing Lists of Conditions: allOf, anyOf, and noneOf

When the number of conditions comes from configuration or a rule list, hardcoding `p.and(q).and(r)` is awkward. Instead, use a **higher-order function accepting multiple predicates** and combine them.

### 7.1. allOf: Every Condition Must Hold

~~~java
import java.util.List;
import java.util.Objects;
import java.util.function.Predicate;

static <T> Predicate<T> allOf(
        List<Predicate<T>> rules) {
    Objects.requireNonNull(rules, "rules");
    Predicate<T> combined = value -> true;
    for (Predicate<T> rule : rules) {
        combined = combined.and(
            Objects.requireNonNull(rule, "rule")
        );
    }
    return combined;
}
~~~

`allOf` uses **true** as the identity for AND. It returns a **new Predicate**; sub-conditions only run when the caller invokes `test`.

### 7.2. anyOf: At Least One Condition Holds

~~~java
static <T> Predicate<T> anyOf(
        List<Predicate<T>> rules) {
    Objects.requireNonNull(rules, "rules");
    Predicate<T> combined = value -> false;
    for (Predicate<T> rule : rules) {
        combined = combined.or(
            Objects.requireNonNull(rule, "rule")
        );
    }
    return combined;
}
~~~

`anyOf` uses **false** as the identity for OR.

### 7.3. noneOf: No Condition Holds

~~~java
static <T> Predicate<T> noneOf(
        List<Predicate<T>> rules) {
    return anyOf(rules).negate();
}
~~~

No condition holding equals **NOT (p1 OR p2 OR ...)**. When enforcing **no forbidden rule is violated**, `noneOf` clarifies intent, assuming sub-predicates express **disallowed conditions**.

### 7.4. What Does an Empty List Mean?

By identity laws:

| Function | When List Has No Predicates | Meaning |
| --- | --- | --- |
| **allOf([])** | true | No mandatory condition was violated |
| **anyOf([])** | false | No condition exists to be satisfied |
| **noneOf([])** | true | No forbidden condition holds |

These are natural mathematical conventions, yet they **do not automatically fit every business policy**. For example, if an access-control rule list is accidentally empty due to a config error, **allOf([]) = true** risks a **fail-open** vulnerability. The shell must validate that policy lists are **non-empty when required**, or raise a configuration error rather than blindly returning the identity.

### 7.5. allOf/anyOf Preserve Input Order

~~~java
List<Predicate<Integer>> rules = java.util.Arrays.asList(
    n -> n > 0,
    n -> n < 100,
    n -> n % 2 == 0
);
Predicate<Integer> accepted = allOf(rules);

System.out.println(accepted.test(20)); // true
System.out.println(accepted.test(-2)); // false
~~~

Because they chain `and`/`or`, evaluation **short-circuits in List order**. In the last example, `-2` fails immediately on the first condition, skipping the rest.

### 7.6. Do Not Equate allOf with Error-Accumulating Validation

`allOf` typically returns just a boolean and **stops at the first false**. If an input API needs to report **all** field errors, Boolean AND provides insufficient information:

~~~text
allOf:
  "Are all conditions met?"
  -> true / false

collectValidationErrors:
  "Which rules were violated?"
  -> list of errors
~~~

To accumulate errors, use **List<ValidationError>**, a dedicated `Validation` type, or `Result`-returning checks; do not attach logging inside each `Predicate` hoping `and` will "collect every error," because short-circuiting skips remaining checks.

### 7.7. Cost and Nesting Depth of Chained Combinators

`allOf` above creates nested `Predicate` wrappers via `and`. For **a few or a few dozen rules**, this is clean and readable. For **tens of thousands of rules**, a deeply nested chain can increase overhead and stack-depth risk during evaluation depending on the runtime.

A simpler option for large rule lists is returning **one Predicate containing a loop**:

~~~java
static <T> Predicate<T> allOfLoop(
        List<Predicate<T>> rules) {
    Objects.requireNonNull(rules, "rules");
    List<Predicate<T>> snapshot =
        new java.util.ArrayList<Predicate<T>>(rules);
    for (Predicate<T> p : snapshot) {
        Objects.requireNonNull(p, "rule");
    }
    return value -> {
        for (Predicate<T> p : snapshot) {
            if (!p.test(value)) return false;
        }
        return true;
    };
}
~~~

**allOfLoop is still a HOF** because it takes and returns behavior; the `for` loop is just the traversal mechanism. Here a `List` snapshot prevents callers from mutating the rule list after construction, though it **does not guarantee individual sub-predicates avoid capturing mutable state**.

## 8. Complete Java 8 Program: Multi-Condition Shipping Fee Eligibility

Let us model a concrete rule: an order qualifies for a handling-fee waiver if all of the following hold:

1. **Not blocked** by a verified policy system.
2. **Subtotal reaches 500 minor units**.
3. **Domestic delivery or buyer is a member**.

Formula:

\[
\text{eligible}(o)=
\neg\text{blocked}(o)
\land\text{enough}(o)
\land(\text{domestic}(o)\lor\text{member}(o))
\]

This illustrates checking **rules over already-trusted data**, not a real authorization system. The shell must verify `blocked`/`member` status and active policy from trusted sources before constructing the snapshot.

### 8.1. Standalone Java 8 Program

Save this entire code block in **PredicateCompositionDemo.java** inside a Java 8+ environment to compile and run it. It uses only the standard JDK without databases or gateways, and checks results in `main`.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public final class PredicateCompositionDemo {
    private PredicateCompositionDemo() { }

    // Snapshot holding only data needed for the decision.
    static final class Order {
        final String id;
        final long subtotalMinor;
        final String country;
        final boolean member;
        final boolean blocked;

        Order(
                String id,
                long subtotalMinor,
                String country,
                boolean member,
                boolean blocked) {
            if (id == null || id.trim().isEmpty()) {
                throw new IllegalArgumentException("Empty Order ID");
            }
            if (subtotalMinor < 0L) {
                throw new IllegalArgumentException("Negative subtotal");
            }
            if (country == null || country.trim().isEmpty()) {
                throw new IllegalArgumentException("Empty country");
            }
            this.id = id;
            this.subtotalMinor = subtotalMinor;
            this.country = country;
            this.member = member;
            this.blocked = blocked;
        }
    }

    static <T> Predicate<T> allOf(
            List<Predicate<T>> rules) {
        Objects.requireNonNull(rules, "rules");
        Predicate<T> result = item -> true;
        for (Predicate<T> rule : rules) {
            result = result.and(
                Objects.requireNonNull(rule, "rule")
            );
        }
        return result;
    }

    static <T> Predicate<T> anyOf(
            List<Predicate<T>> rules) {
        Objects.requireNonNull(rules, "rules");
        Predicate<T> result = item -> false;
        for (Predicate<T> rule : rules) {
            result = result.or(
                Objects.requireNonNull(rule, "rule")
            );
        }
        return result;
    }

    static <T> Predicate<T> noneOf(
            List<Predicate<T>> rules) {
        return anyOf(rules).negate();
    }

    static void check(
            String name,
            boolean actual,
            boolean expected) {
        if (actual != expected) {
            throw new AssertionError(
                name + ": expected " + expected +
                ", got " + actual
            );
        }
    }

    public static void main(String[] args) {
        long minimumMinor = 500L;

        Predicate<Order> blocked = o -> o.blocked;
        Predicate<Order> notBlocked = blocked.negate();
        Predicate<Order> enough =
            o -> o.subtotalMinor >= minimumMinor;
        Predicate<Order> domestic =
            o -> "VN".equals(o.country);
        Predicate<Order> member = o -> o.member;

        Predicate<Order> domesticOrMember =
            domestic.or(member);

        // Direct approach: combine with explicit grouping.
        Predicate<Order> eligible =
            notBlocked.and(enough).and(domesticOrMember);

        // Higher-order approach: build from a rule list.
        Predicate<Order> eligibleFromList = allOf(
            Arrays.asList(
                notBlocked, enough, domesticOrMember
            )
        );

        List<Order> orders = Arrays.asList(
            new Order("VN-1", 700, "VN", false, false),
            new Order("US-MEMBER", 700, "US", true, false),
            new Order("US-GUEST", 700, "US", false, false),
            new Order("SMALL", 300, "VN", true, false),
            new Order("BLOCKED", 1000, "VN", true, true)
        );
        boolean[] expected = {
            true, true, false, false, false
        };

        for (int i = 0; i < orders.size(); i++) {
            Order current = orders.get(i);
            check("Direct " + current.id,
                  eligible.test(current), expected[i]);
            check("allOf " + current.id,
                  eligibleFromList.test(current),
                  expected[i]);
        }

        List<Order> accepted = orders.stream()
            .filter(eligible)
            .collect(Collectors.toList());
        if (accepted.size() != 2 ||
            !"VN-1".equals(accepted.get(0).id) ||
            !"US-MEMBER".equals(accepted.get(1).id)) {
            throw new AssertionError("Filter mismatch");
        }

        // OR of two alternative conditions.
        Predicate<Order> either = anyOf(
            Arrays.asList(domestic, member)
        );
        check("anyOf domestic",
            either.test(orders.get(0)), true);
        check("anyOf guest",
            either.test(orders.get(2)), false);

        // noneOf: not belonging to any disallowed group.
        Predicate<Order> noBan = noneOf(
            Collections.singletonList(blocked)
        );
        check("noneOf blocked",
            noBan.test(orders.get(4)), false);

        // Identity conventions when no rules exist.
        List<Predicate<Order>> empty =
            Collections.<Predicate<Order>>emptyList();
        check("allOf empty",
            allOf(empty).test(orders.get(0)), true);
        check("anyOf empty",
            anyOf(empty).test(orders.get(0)), false);
        check("noneOf empty",
            noneOf(empty).test(orders.get(0)), true);

        // Short-circuit verified in a local test.
        final int[] calls = {0};
        Predicate<Order> never = o -> false;
        Predicate<Order> counted = o -> {
            calls[0]++;
            return true;
        };
        check("Short circuit", never.and(counted)
            .test(orders.get(0)), false);
        if (calls[0] != 0) {
            throw new AssertionError("Right-hand side was invoked");
        }

        System.out.println(
            "PASS: Java 8 predicate composition"
        );
        System.out.println(
            accepted.stream()
                .map(o -> o.id)
                .collect(Collectors.toList())
        ); // [VN-1, US-MEMBER]
    }
}
~~~

### 8.2. Why Does Using Predicates Help Here?

Each sub-predicate **has clear domain meaning**: `blocked`, `enough`, `domestic`, `member`. If the business rule changes to "must be in VN *and* a member," only `domestic.or(member)` needs to become `domestic.and(member)` after product-owner sign-off and test updates.

The code can also reuse **eligible** across places: approving orders, building display lists, or computing a preview decision. Still, every call site must ensure the **Order snapshot originates from a trusted source**, never treating a client-sent `blocked` boolean as authorization proof.

### 8.3. Where Do Higher-Order Functions Appear?

- **allOf/anyOf/noneOf** take collections of functions and return a function.
- **List.stream().filter(eligible)** accepts a Predicate function value.
- **.map(o -> o.id)** accepts a Function to transform results.

Thus a composed Boolean rule plugs directly into other higher-order functions without modifying the traversal algorithm.

### 8.4. Local Mutation in Tests Does Not Make the Core Stateful

The `calls` array in `main` exists solely to observe short-circuiting. **eligible** and the domain predicates do not mutate inputs or write to databases and only read snapshots; they can be reasoned about as pure predicates. Moving `calls` increments into a **production rule** breaks purity guarantees.

### 8.5. Why Avoid Java 11's Predicate.not Here?

This program targets **Java 8+**, so it uses **blocked.negate()** rather than **Predicate.not(blocked)**. The latter compiles on Java 11+ but fails on a Java 8 target. JDK compatibility is part of the example's contract.

## 9. TypeScript: Writing Custom and, or, not Combinators

JavaScript/TypeScript lacks a built-in `Predicate<T>` interface with default methods like Java. We can write **higher-order functions returning function values**:

~~~typescript
type Predicate<T> = (value: T) => boolean;

function and<T>(
  first: Predicate<T>,
  second: Predicate<T>
): Predicate<T> {
  return value => first(value) && second(value);
}

function or<T>(
  first: Predicate<T>,
  second: Predicate<T>
): Predicate<T> {
  return value => first(value) || second(value);
}

function not<T>(predicate: Predicate<T>): Predicate<T> {
  return value => !predicate(value);
}
~~~

**and/or/not are HOFs** because they accept function values and **return a new function value**. They short-circuit when invoked thanks to JavaScript's **&&** and **||** operators.

### 9.1. Using Combinators with Domain Data

~~~typescript
type Order = Readonly<{
  id: string;
  subtotalMinor: number;
  country: string;
  member: boolean;
  blocked: boolean;
}>;

const enough: Predicate<Order> =
  order => order.subtotalMinor >= 500;
const domestic: Predicate<Order> =
  order => order.country === "VN";
const member: Predicate<Order> =
  order => order.member;
const blocked: Predicate<Order> =
  order => order.blocked;

const eligible: Predicate<Order> = and(
  and(not(blocked), enough),
  or(domestic, member)
);
~~~

This accurately reads as **(NOT blocked) AND enough AND (domestic OR member)**. Missing parentheses can shift the scope of `NOT` or `OR`. Naming sub-predicates helps prevent that error.

### 9.2. Illustrative Output

~~~typescript
const examples: ReadonlyArray<Order> = [
  { id: "VN", subtotalMinor: 700,
    country: "VN", member: false, blocked: false },
  { id: "US-MEMBER", subtotalMinor: 700,
    country: "US", member: true, blocked: false },
  { id: "US-GUEST", subtotalMinor: 700,
    country: "US", member: false, blocked: false },
  { id: "SMALL", subtotalMinor: 300,
    country: "VN", member: true, blocked: false },
  { id: "BLOCKED", subtotalMinor: 900,
    country: "VN", member: true, blocked: true }
];

console.log(examples.filter(eligible).map(x => x.id));
// ["VN", "US-MEMBER"]
~~~

`Array.filter` invokes `eligible` on each `Order` without mutating the input array. The output array holds **references to the selected Orders**; if Orders are actually mutable at runtime, TypeScript's `Readonly` does not perform a deep copy.

### 9.3. Multi-Condition Combinators

~~~typescript
function allOf<T>(
  ...predicates: ReadonlyArray<Predicate<T>>
): Predicate<T> {
  const rules = [...predicates];
  return value =>
    rules.every(rule => rule(value));
}

function anyOf<T>(
  ...predicates: ReadonlyArray<Predicate<T>>
): Predicate<T> {
  const rules = [...predicates];
  return value =>
    rules.some(rule => rule(value));
}

function noneOf<T>(
  ...predicates: ReadonlyArray<Predicate<T>>
): Predicate<T> {
  return not(anyOf(...predicates));
}
~~~

**Array.every** stops on `false`; **Array.some** stops on `true`. Therefore, `allOf`/`anyOf` also short-circuit. For empty lists:

~~~typescript
console.log(allOf<number>()(5));  // true
console.log(anyOf<number>()(5));  // false
console.log(noneOf<number>()(5)); // true
~~~

`const rules = [...predicates]` snapshots the callback list itself, yet cannot prevent callbacks from reading changing external variables. **Snapshotting a list of functions** and **snapshotting the data those functions depend on** are two separate concerns.

### 9.4. Equivalence of Nested allOf

~~~typescript
const eligibleViaAll = allOf(
  not(blocked),
  enough,
  or(domestic, member)
);

for (const item of examples) {
  if (eligible(item) !== eligibleViaAll(item)) {
    throw new Error("The two rules differ");
  }
}
~~~

With snapshot-reading predicates like these, both organizations return identical results. **Behavioral equivalence across all inputs** must be tested thoroughly and verified against specifications, never assumed from a single happy-path run.

## 10. Complex Condition Groups: Read the Spec Before Writing Code

### 10.1. Decomposing Natural-Language Requirements into a Logic Tree

Given the rule:

> An order qualifies if the account is verified, is not blocked, and **either** the user holds GOLD tier **or** the subtotal reaches at least 1,000.

Assign:

- V = verified.
- B = blocked.
- G = gold.
- A = amountAtLeast1000.

Exact expression:

\[
V\land\neg B\land(G\lor A)
\]

Diagram:

~~~mermaid
flowchart TD
    R["AND: Eligibility decision"] --> V["verified"]
    R --> N["NOT"]
    N --> B["blocked"]
    R --> O["OR"]
    O --> G["gold"]
    O --> A["amount >= 1000"]
~~~

In an access-control system, treat `verified`/`blocked`/`gold` as **data verified at a trust boundary**. Never trust these booleans simply because they arrive in client JSON.

### 10.2. Misplaced Parentheses Can Widen Access

~~~typescript
type Account = Readonly<{
  verified: boolean;
  blocked: boolean;
  gold: boolean;
  amountMinor: number;
}>;

const good = (a: Account) =>
  a.verified &&
  !a.blocked &&
  (a.gold || a.amountMinor >= 1000);

const wrong = (a: Account) =>
  a.verified &&
  !a.blocked &&
  a.gold ||
  a.amountMinor >= 1000;

const unverifiedHighAmount: Account = {
  verified: false,
  blocked: false,
  gold: false,
  amountMinor: 2000
};

console.log(good(unverifiedHighAmount));  // false
console.log(wrong(unverifiedHighAmount)); // true
~~~

Because **&& binds tighter than ||**, the buggy expression becomes **(verified AND notBlocked AND gold) OR enoughAmount**. Whenever `enoughAmount` is true, it returns true regardless of `verified` or `blocked`.

### 10.3. Creating Named Condition Groups in Java

~~~java
Predicate<Account> verified = a -> a.verified;
Predicate<Account> blocked = a -> a.blocked;
Predicate<Account> gold = a -> a.gold;
Predicate<Account> enough = a -> a.amountMinor >= 1000L;

Predicate<Account> goldOrEnough = gold.or(enough);
Predicate<Account> rule = verified
    .and(blocked.negate())
    .and(goldOrEnough);
~~~

This Java snippet is an **outline assuming an application-defined Account class**, not a standalone program. The key lesson is that naming **goldOrEnough** forces explicit OR scoping.

### 10.4. Positive Conditions Are Usually Clearer Than Double Negatives

Compare:

~~~text
NOT( isNotVerified OR isNotMember )

versus

isVerified AND isMember
~~~

Both can match by De Morgan's law if the predicates are exact duals. In real business domains, however, a name like **isNotVerified** might encompass **UNKNOWN** cases—clarify domain semantics instead of applying algebraic rewrites blindly.

### 10.5. Grouping by Business Meaning

A large rule can be built out of domain groups:

~~~text
identityRequirements = verified AND active
eligibilityGroup = member OR domestic
restrictionGroup = NOT blocked AND NOT expired

finalRule =
  identityRequirements AND
  eligibilityGroup AND
  restrictionGroup
~~~

When conditions carry business names, reviewers can easily verify what is mandatory, what is an alternative option, and what is a restriction.

## 11. Null, Data Types, and Three States: True / False / Unknown

### 11.1. Booleans Have Two Values, Business Data Can Be Unknown

Suppose a user has not verified identity, or the `verified` field is missing in JSON. Never treat **not verified** as **verified** through misplaced negation. In TypeScript/Java, fields may hold `null`/`undefined` or an **UNKNOWN** status code.

~~~typescript
type Verification =
  | "VERIFIED"
  | "NOT_VERIFIED"
  | "UNKNOWN";

function isVerified(value: Verification): boolean {
  return value === "VERIFIED";
}

console.log(isVerified("UNKNOWN")); // false
~~~

Here approval requires explicit verification. **UNKNOWN** is never promoted to a sufficient state.

### 11.2. "Not Banned" Does Not Automatically Mean "Allowed"

~~~text
NOT isBlocked = true
does not prove:
  - identity was verified,
  - current permission is valid,
  - policy evaluation data is fresh,
  - the verification source succeeded.
~~~

A safe policy must include **positive grant conditions** at the right boundary, not merely negate a ban flag. When policy data is missing or a backend lookup fails, the shell needs a **fail-closed / secondary-check rule** per system requirements—never turn errors into false and negate into true.

### 11.3. Use a Typed Result When Distinguishing Failure Causes

~~~typescript
type CheckResult =
  | Readonly<{ kind: "PASS" }>
  | Readonly<{ kind: "FAIL"; reason: string }>
  | Readonly<{ kind: "UNKNOWN"; reason: string }>;

function verifiedCheck(
  state: Verification
): CheckResult {
  switch (state) {
    case "VERIFIED":
      return { kind: "PASS" };
    case "NOT_VERIFIED":
      return { kind: "FAIL", reason: "Not verified" };
    case "UNKNOWN":
      return { kind: "UNKNOWN", reason: "No result available" };
  }
}
~~~

Returning only a boolean collapses **FAIL** and **UNKNOWN** into `false`. While that may suffice for **denying access**, it is inadequate for **user messaging, retries, reporting, or data-quality monitoring**.

### 11.4. Define Domain-Level AND/OR When UNKNOWN Exists

Never apply a two-valued truth table silently to three states. If you need three-valued logic, define combination rules explicitly—for instance, one conservative choice:

~~~text
PASS AND UNKNOWN -> UNKNOWN
FAIL AND UNKNOWN -> FAIL
PASS OR UNKNOWN  -> PASS
FAIL OR UNKNOWN  -> UNKNOWN
~~~

This is strictly a **reference three-valued policy**, not a universal authorization rule. In particular, **UNKNOWN** may stem from a service outage rather than an arbitrary truthy/falsy flag.

### 11.5. Watch Out for Nullable Booleans in Java

~~~java
Boolean flagged = null;

// Can throw NullPointerException due to auto-unboxing:
// boolean denied = !flagged;

boolean explicitlyTrue =
    Boolean.TRUE.equals(flagged);  // false
~~~

`Boolean.TRUE.equals` avoids NPE when checking a boxed nullable value, yet **whether null should mean false** depends on field semantics. For access control, distinguish missing information from confirmed non-blocked status.

### 11.6. Type Guards vs. Plain Predicate<T>

TypeScript provides **type predicate** functions for narrowing types:

~~~typescript
function isString(value: unknown): value is string {
  return typeof value === "string";
}

const raw: unknown = "abc";
if (isString(raw)) {
  console.log(raw.toUpperCase()); // ABC
}
~~~

Generic combinators typed as **Predicate<T> = (value:T)=>boolean** preserve only the Boolean result, **not the type-narrowing metadata** of each branch. Composing type guards so the compiler narrows types requires specialized APIs with matching **type predicate signatures** rather than unsafe `as` casts.

### 11.7. SQL Commonly Has NULL/UNKNOWN

In standard SQL, comparisons against `NULL` evaluate to **UNKNOWN**, and `WHERE` filtering is not identical to two-valued Java booleans. For example:

~~~sql
-- A NULL flag is not treated as false by default.
SELECT *
FROM orders
WHERE NOT (blocked = TRUE);
~~~

When `blocked` is `NULL`, `blocked = TRUE` is `UNKNOWN`, and `NOT UNKNOWN` remains `UNKNOWN`, so the row is excluded by `WHERE`. In Java/TypeScript, you must **explicitly model null/unknown** to match semantics rather than assuming SQL translation is just copying operators.

### 11.8. Validation Must Happen Before Domain Evaluation

When inputs arrive from HTTP/JSON or legacy databases, validate:

- Required fields exist with expected types.
- Monetary amounts, quantities, and timestamps lie in valid ranges.
- Boolean flags are genuine booleans, not the string `"false"`.
- Missing, null, and confirmed values are distinguished.
- Actor/role/block status originates from a trusted source.

A **Predicate<Order>** is a decision interface, not an automatic sanitizer for untrusted external objects.

## 12. Conditions with Errors: Fail-Fast, Error Accumulation, or Retry?

### 12.1. Boolean False Differs from Exceptions

~~~java
Predicate<String> validCode =
    code -> code.matches("[A-Z]{3}[0-9]{2}");

Predicate<String> nonNull =
    value -> value != null;

Predicate<String> safeValidCode =
    nonNull.and(validCode);
~~~

On `null`, `safeValidCode` returns `false` because of the guard. Yet if `validCode` throws due to another bug, Java propagates the exception outward; **Predicate.and never converts exceptions into false**.

### 12.2. When Rejection Reasons Must Be Returned

For simple filtering, a boolean suffices: kept or dropped. For input validation, users typically need to know **which field failed and why**.

~~~typescript
type ValidationError = Readonly<{
  field: string;
  message: string;
}>;

type ValidationResult =
  | Readonly<{ ok: true }>
  | Readonly<{
      ok: false;
      errors: ReadonlyArray<ValidationError>;
    }>;
~~~

To **accumulate all errors**, run all required validators and gather an error list. Do not chain short-circuiting Boolean `allOf` expecting to collect every reason.

### 12.3. Data Filtering Differs from Data Validation

| Goal | Suitable Form |
| --- | --- |
| Select positive numbers from a List | Predicate + filter |
| Check whether at least one item passes | anyMatch / anyOf |
| Check whether every item satisfies an invariant | allMatch / allOf |
| Report the first error | Result/Either or fail-fast loop |
| Accumulate multiple input errors | Validation / error list |
| Read permissions from an external service | Shell adapter with explicit infrastructure errors |

Never collapse **false conditions, missing data, network errors, and programmer bugs** into a single boolean; each demands a different response.

### 12.4. Keep Side Effects at the Boundary

~~~text
Application shell:
  authenticate actor
  load trusted membership / blocklist / policy snapshot
  validate input & policy version
        |
        v
Pure core:
  notBlocked AND enough AND (domestic OR member)
        |
        v
  true / false or Domain Decision
        |
        v
Shell:
  enforce decision, write audit log, persist state
~~~

In systems needing real authorization, the core can compute **decision data**, yet the shell remains responsible for **enforcing** it with fresh checks, transactions, and verified identity. A pure check over a stale snapshot cannot prove permissions have not changed since capture.

## 13. Asynchronous Predicates: Why You Cannot Simply Use && on Promises

### 13.1. Promise<boolean> Is Not Yet a Boolean

~~~typescript
type AsyncPredicate<T> =
  (value: T) => Promise<boolean>;

// Do not write:
// const result = asyncCheckA(order) && asyncCheckB(order);
~~~

In JavaScript, any `Promise` object is **truthy**, even if it will resolve to `false`. The `&&` operator does not await promises, so the expression above **does not AND two asynchronous booleans**.

### 13.2. A Sequential Short-Circuiting Async Combinator

~~~typescript
type AsyncPredicate<T> =
  (value: T) => Promise<boolean>;

function andAsync<T>(
  first: AsyncPredicate<T>,
  second: AsyncPredicate<T>
): AsyncPredicate<T> {
  return async value => {
    const passed = await first(value);
    if (!passed) return false;
    return await second(value);
  };
}

function orAsync<T>(
  first: AsyncPredicate<T>,
  second: AsyncPredicate<T>
): AsyncPredicate<T> {
  return async value => {
    const passed = await first(value);
    if (passed) return true;
    return await second(value);
  };
}

function notAsync<T>(
  predicate: AsyncPredicate<T>
): AsyncPredicate<T> {
  return async value => !(await predicate(value));
}
~~~

These functions **genuinely await Promises** and evaluate left to right. If `first` rejects, the rejection propagates and `second` never runs. Calling external services remains an **effect**: `andAsync` does not make network calls pure.

### 13.3. Parallel Execution Does Not Automatically Preserve Short-Circuiting

~~~typescript
// Both requests start immediately:
// const [a, b] = await Promise.all([
//   first(value), second(value)
// ]);
// return a && b;
~~~

If `first` resolves `false`, `second` **has already been launched**. That can make sense when both checks are independent, cheap, and side-effect-safe, yet it is **not equivalent in call count or effect trace** to sequential `andAsync`.

For slow APIs, design **timeouts, rate limits, max concurrency, cancellation, and retry policies**. If a backend must prove authorization, evaluation timing and data freshness must also be controlled.

### 13.4. Async Predicates Are Not for Irreversible Actions

Never create an async predicate named **hasPaid** that secretly calls a gateway **charge** endpoint and returns a boolean. "Has paid?" is a **query over confirmed state**; "charge payment" is a **side-effecting command** needing idempotency, error handling, transactions, and reconciliation. Embedding commands inside AND/OR risks skipped or duplicated charges via short-circuiting or retries.

### 13.5. Separate Async Data Fetching from Boolean Composition When Possible

A cleaner structure:

~~~text
Shell:
  verified = await identityService.verify(...)
  membership = await memberService.getSnapshot(...)
  policy = loadValidatedPolicy(...)

Core:
  eligible = notBlocked(snapshot)
    AND enough(snapshot)
    AND (domestic(snapshot) OR member(snapshot))
~~~

If strict consistency is required across facts from different services, **do not assume independent async calls form an atomic snapshot**. Define versions, validity timestamps, or coordination protocols appropriately. Layer separation exposes dependencies—it does not magically solve distributed consistency.

## 14. Testing Predicate Composition

Good tests must cover both **Boolean outcomes** and edge cases an implementation can get wrong: **short-circuit order, null, missing fields, empty rule lists, and parenthesization**.

### 14.1. Testing All Four Rows of the Truth Table

A self-contained TypeScript check:

~~~typescript
type Flags = Readonly<{ a: boolean; b: boolean }>;
type Predicate<T> = (item: T) => boolean;

const and = <T>(
  p: Predicate<T>, q: Predicate<T>
): Predicate<T> => x => p(x) && q(x);

const or = <T>(
  p: Predicate<T>, q: Predicate<T>
): Predicate<T> => x => p(x) || q(x);

const not = <T>(
  p: Predicate<T>
): Predicate<T> => x => !p(x);

const p: Predicate<Flags> = x => x.a;
const q: Predicate<Flags> = x => x.b;
const values = [false, true];

for (const a of values) {
  for (const b of values) {
    const flags = { a, b };
    if (and(p, q)(flags) !== (a && b)) {
      throw new Error("AND mismatch");
    }
    if (or(p, q)(flags) !== (a || b)) {
      throw new Error("OR mismatch");
    }
    if (not(p)(flags) !== !a) {
      throw new Error("NOT mismatch");
    }
  }
}
console.log("PASS: truth table");
~~~

This exhaustively covers **all four combinations**, not four cherry-picked examples. For complex expressions with many conditions, use **discriminating boundary cases** alongside property-based tests.

### 14.2. Testing Both De Morgan Laws

~~~typescript
type Flag = Readonly<{ p: boolean; q: boolean }>;
const combinations: Flag[] = [
  { p: false, q: false },
  { p: false, q: true },
  { p: true, q: false },
  { p: true, q: true }
];

for (const { p, q } of combinations) {
  if (!(p && q) !== (!p || !q)) {
    throw new Error("De Morgan AND mismatch");
  }
  if (!(p || q) !== (!p && !q)) {
    throw new Error("De Morgan OR mismatch");
  }
}
~~~

This checks **Boolean output**. If stateful callbacks are involved, also test **call counts and exceptions** when part of the contract.

### 14.3. Testing Order and Short-Circuiting

~~~typescript
const visited: string[] = [];
const first = (_: number) => {
  visited.push("first");
  return false;
};
const second = (_: number) => {
  visited.push("second");
  return true;
};
const combined = (value: number) =>
  first(value) && second(value);

if (combined(1) !== false ||
    visited.join(",") !== "first") {
  throw new Error("AND short-circuit mismatch");
}
~~~

Here the callback uses a **side effect strictly for test observation**, proving the right side does not execute once the left returns false. For OR, return true on the left and assert the right side does not run.

### 14.4. Testing Null Safety

~~~java
Predicate<String> notNull = s -> s != null;
Predicate<String> lengthAtLeast3 = s -> s.length() >= 3;

Predicate<String> safe = notNull.and(lengthAtLeast3);

if (safe.test(null) ||
    safe.test("ab") ||
    !safe.test("abc")) {
    throw new AssertionError("Null guard failed");
}
~~~

This illustrates a test inside a context importing `java.util.function.Predicate`. Never assume `lengthAtLeast3.negate()` is automatically null-safe.

### 14.5. Testing Domain Policies by Combination

For **notBlocked AND enough AND (domestic OR member)**, test at minimum:

| Blocked | Enough | Domestic | Member | Expected |
| --- | --- | --- | --- | --- |
| false | true | true | false | true |
| false | true | false | true | true |
| false | true | false | false | false |
| false | false | true | true | false |
| true | true | true | true | false |
| true | false | false | false | false |

These cases separate **mandatory AND conditions** from **optional OR branches**, catching bugs where an OR branch leaks outside the AND.

### 14.6. Testing Empty Lists

~~~typescript
function allOf<T>(
  rules: ReadonlyArray<(x: T) => boolean>
): (x: T) => boolean {
  return x => rules.every(rule => rule(x));
}

function anyOf<T>(
  rules: ReadonlyArray<(x: T) => boolean>
): (x: T) => boolean {
  return x => rules.some(rule => rule(x));
}

if (!allOf<number>([])(123) ||
    anyOf<number>([])(123)) {
  throw new Error("Identity mismatch");
}
~~~

In this TypeScript snippet, `allOf`/`anyOf` accept **an array**, differing from the **rest-parameter** signature in Section 9. Both APIs are valid, just stay consistent: `allOf([p,q])` vs. `allOf(p,q)`. If a framework loads rules from configuration, test that an empty config list is treated as **syntactically valid yet invalid for policy authorization** when required.

### 14.7. Property-Based Tests

For pure, total, deterministic predicates over the same input domain:

- **Double negation:** `not(not(p))(x) = p(x)`.
- **De Morgan:** `not(and(p,q))(x) = or(not(p),not(q))(x)`.
- **Identity:** `and(p,true)(x) = p(x)`, `or(p,false)(x) = p(x)`.
- **Commutativity:** `and(p,q)(x) = and(q,p)(x)` for Boolean output.
- **Associativity:** `and(and(p,q),r)(x) = and(p,and(q,r))(x)`.
- **Absorption:** `or(p,and(p,q))(x) = p(x)`.
- **Empty rules:** `allOf([])` true; `anyOf([])` false.
- **Rule consistency:** two descriptions of the same business policy produce identical decisions.

Property-based tests do not replace **security/integration tests**. Correct Boolean output on a snapshot does not prove the actor was authenticated or the policy version is current.

### 14.8. Mutation Testing as a Test-Quality Check

Try **flipping AND to OR**, **removing negate**, or **swapping null-guard order** in a controlled test experiment. If tests still pass after breaking key semantics, the test suite lacks discriminating cases. This describes **mutation testing**, not an invitation to alter production code casually.

## 15. Performance, Clarity, and Choosing Where Conditions Live

### 15.1. Putting Cheap Conditions First Can Reduce Work

~~~java
Predicate<Order> cheap = order -> order.subtotalMinor > 0L;
Predicate<Order> expensive = order ->
    complexPureCalculation(order);

Predicate<Order> combined = cheap.and(expensive);
~~~

This is a **sketch**, where `complexPureCalculation` is supplied by the application. If `cheap` is frequently false, `expensive` runs less often. Still, that is a **performance hypothesis** to measure; reordering can also break safety if one condition guards the next.

### 15.2. Do Not Optimize by Breaking Dependency Order

~~~java
Predicate<String> exists = s -> s != null;
Predicate<String> longEnough = s -> s.length() >= 5;

Predicate<String> correct = exists.and(longEnough);
// longEnough.and(exists) is unsafe for null.
~~~

Never move `longEnough` ahead just because it filters more cases if inputs can still be null. Fast evaluation is worthless if it violates the contract.

### 15.3. Do Not Confuse Composition with Nested Database Queries

~~~text
for each Order:
  isMember = database.query(memberId)
  isBlocked = remoteRiskService.check(orderId)
  eligible = isMember AND NOT isBlocked
~~~

Here the primary cost is **N+1 I/O, network latency, and data staleness**, not `Predicate.and` overhead. Batch-fetch or load snapshots first, then run pure predicates over in-memory data. Architectural choices outweigh `and`/`or` syntax tweaks.

### 15.4. Chained Java Stream.filter vs. Predicate.and

~~~java
List<Order> acceptedA = orders.stream()
    .filter(notBlocked.and(enough))
    .collect(java.util.stream.Collectors.toList());

List<Order> acceptedB = orders.stream()
    .filter(notBlocked)
    .filter(enough)
    .collect(java.util.stream.Collectors.toList());
~~~

When predicates are pure and identical, **both select the same elements**. `Stream.filter` stages are lazy before terminal execution, yet pipeline structure and dispatch differ—do not assume one is universally faster. If callbacks have side effects or data mutates concurrently, general equivalence breaks down.

### 15.5. anyMatch, allMatch, and noneMatch Quantify Over Elements

Java Stream offers:

~~~java
boolean existsEligible =
    orders.stream().anyMatch(eligible);

boolean allEligible =
    orders.stream().allMatch(eligible);

boolean noneEligible =
    orders.stream().noneMatch(eligible);
~~~

**Predicate.and/or/not** combines **conditions on a single element**. By contrast, **Stream.anyMatch/allMatch/noneMatch** combines **check outcomes across elements of a Stream**.

These operate at two different logical levels:

~~~text
eligible(order) = notBlocked(order) AND enough(order)

orders.stream().anyMatch(eligible)
  = there exists an eligible order

orders.stream().allMatch(eligible)
  = every order is eligible
~~~

On an empty Stream, `anyMatch` is false, `allMatch` is true, and `noneMatch` is true—matching Boolean identities. Validate non-emptiness explicitly if the domain requires at least one element.

### 15.6. Parallel Streams and Stateful Callbacks

A predicate holding a mutable counter, writing ordered logs, or mutating shared collections is unsafe in **parallelStream**. Even with `AtomicInteger`, counting evaluations cannot serve as a pipeline contract when streams short-circuit.

Prefer **stateless, non-interfering** predicates for parallel filtering. For large datasets, benchmark real workloads while monitoring allocations, thread-pool contention, CPU cache behavior, and rejection rates.

### 15.7. A Simple Direct Expression Can Be Best

~~~java
static boolean eligibleFast(
        boolean blocked,
        long amount,
        boolean domestic,
        boolean member) {
    return !blocked &&
        amount >= 500L &&
        (domestic || member);
}
~~~

If a rule is used in only one place without dynamic configuration or behavior passing, a well-named Boolean method can be **clearer** than a long `Predicate` chain. Composition pays off when **subconditions are reused, named, configured dynamically, or tested individually**, not for avoiding direct expressions altogether.

### 15.8. Cost of Large Predicate Lists

With thousands of rules, distinguish:

- **Pipeline construction time:** creating function objects, capturing configs, and validating the list.
- **Evaluation time:** invoking predicates per item.
- **Short-circuit selectivity:** placing highly selective rules early.
- **Reuse:** building once per policy version vs. rebuilding per item.
- **Nesting depth:** nested `and`/`or` wrappers vs. a loop inside one callback.

No universal law says "HOFs are faster than loops" or vice versa across all runtimes; find the **bottleneck before optimizing**.

## 16. Standalone TypeScript Program: Combinators and Truth Tables

Rather than relying solely on isolated snippets, the program below integrates **combinator definitions**, **Boolean law checks**, and **order-rule evaluation** in one module. Save it in **PredicateCompositionDemo.ts** in a TypeScript project targeting ES2015+ to compile and run the generated JavaScript. This lesson keeps illustrative code inside Markdown without creating external files.

~~~typescript
type Predicate<T> = (value: T) => boolean;

function and<T>(
  p: Predicate<T>,
  q: Predicate<T>
): Predicate<T> {
  return value => p(value) && q(value);
}

function or<T>(
  p: Predicate<T>,
  q: Predicate<T>
): Predicate<T> {
  return value => p(value) || q(value);
}

function not<T>(p: Predicate<T>): Predicate<T> {
  return value => !p(value);
}

function allOf<T>(
  ...predicates: ReadonlyArray<Predicate<T>>
): Predicate<T> {
  const snapshot = [...predicates];
  return value =>
    snapshot.every(predicate => predicate(value));
}

function anyOf<T>(
  ...predicates: ReadonlyArray<Predicate<T>>
): Predicate<T> {
  const snapshot = [...predicates];
  return value =>
    snapshot.some(predicate => predicate(value));
}

function noneOf<T>(
  ...predicates: ReadonlyArray<Predicate<T>>
): Predicate<T> {
  return not(anyOf(...predicates));
}

type Order = Readonly<{
  id: string;
  subtotalMinor: number;
  country: string;
  member: boolean;
  blocked: boolean;
}>;

function requireOrder(order: Order): Order {
  if (typeof order.id !== "string" ||
      !order.id.trim() ||
      typeof order.subtotalMinor !== "number" ||
      !Number.isSafeInteger(order.subtotalMinor) ||
      order.subtotalMinor < 0 ||
      typeof order.country !== "string" ||
      !/^[A-Z]{2}$/.test(order.country) ||
      typeof order.member !== "boolean" ||
      typeof order.blocked !== "boolean") {
    throw new Error("Invalid Order snapshot");
  }
  return Object.freeze({ ...order });
}

function assertBoolean(
  label: string,
  actual: boolean,
  expected: boolean
): void {
  if (actual !== expected) {
    throw new Error(label + ": Boolean mismatch");
  }
}

function main(): void {
  // Predicates only read Order with no side effects.
  const blocked: Predicate<Order> = o => o.blocked;
  const enough: Predicate<Order> =
    o => o.subtotalMinor >= 500;
  const domestic: Predicate<Order> =
    o => o.country === "VN";
  const member: Predicate<Order> = o => o.member;

  // NOT blocked AND enough AND (domestic OR member).
  const eligible: Predicate<Order> =
    and(and(not(blocked), enough),
        or(domestic, member));

  const eligibleViaList = allOf(
    not(blocked), enough, or(domestic, member)
  );

  const input: ReadonlyArray<Order> = [
    {
      id: "VN", subtotalMinor: 700,
      country: "VN", member: false, blocked: false
    },
    {
      id: "US-MEMBER", subtotalMinor: 700,
      country: "US", member: true, blocked: false
    },
    {
      id: "US-GUEST", subtotalMinor: 700,
      country: "US", member: false, blocked: false
    },
    {
      id: "SMALL", subtotalMinor: 300,
      country: "VN", member: true, blocked: false
    },
    {
      id: "BLOCKED", subtotalMinor: 900,
      country: "VN", member: true, blocked: true
    }
  ];
  const orders = input.map(requireOrder);
  const expected = [true, true, false, false, false];

  orders.forEach((order, index) => {
    assertBoolean(
      order.id,
      eligible(order),
      expected[index]
    );
    assertBoolean(
      order.id + " via allOf",
      eligibleViaList(order),
      expected[index]
    );
  });

  const acceptedIds =
    orders.filter(eligible).map(o => o.id);
  if (acceptedIds.join(",") !== "VN,US-MEMBER") {
    throw new Error("Filter violates policy");
  }

  assertBoolean("anyOf([])", anyOf<number>()(5), false);
  assertBoolean("allOf([])", allOf<number>()(5), true);
  assertBoolean("noneOf([])", noneOf<number>()(5), true);

  // Truth table and De Morgan laws.
  type Flag = Readonly<{ a: boolean; b: boolean }>;
  const pa: Predicate<Flag> = x => x.a;
  const pb: Predicate<Flag> = x => x.b;
  for (const a of [false, true]) {
    for (const b of [false, true]) {
      const flags = { a, b };
      assertBoolean(
        "AND",
        and(pa, pb)(flags),
        a && b
      );
      assertBoolean(
        "OR",
        or(pa, pb)(flags),
        a || b
      );
      assertBoolean(
        "De Morgan 1",
        not(and(pa, pb))(flags),
        or(not(pa), not(pb))(flags)
      );
      assertBoolean(
        "De Morgan 2",
        not(or(pa, pb))(flags),
        and(not(pa), not(pb))(flags)
      );
    }
  }

  // Verify right side skips when AND is already false.
  let secondCalls = 0;
  const falseFirst: Predicate<number> = () => false;
  const countedSecond: Predicate<number> = () => {
    secondCalls += 1;
    return true;
  };
  assertBoolean(
    "Short circuit",
    and(falseFirst, countedSecond)(42),
    false
  );
  if (secondCalls !== 0) {
    throw new Error("Short-circuit violated");
  }

  console.log("PASS: predicate composition");
  console.log(acceptedIds); // ["VN", "US-MEMBER"]
}

main();
~~~

### 16.1. What the Program Demonstrates

`main` tests **two policy constructions**, empty rule lists, all four `(p, q)` combinations, both De Morgan laws, and skipping the right-hand side of AND. It uses **Object.freeze** on snapshots it constructs itself. External API inputs still require decoding/validation before being trusted as `Order`: TypeScript type annotations **are not runtime decoders**.

### 16.2. Mismatched Input Types Can Alter Outcomes

If an external payload sends `member: "false"` as a string, JavaScript treats non-empty strings as truthy in an OR expression despite the intended `false`. **requireOrder** enforces runtime booleans to illustrate validation boundaries, while production systems must also verify **actor/tenant, provenance, and policy version** in the shell.

### 16.3. Preserving Evaluation Order

In **eligible**, `not(blocked)` runs first. When `blocked` is true, amount and domestic/member checks never run. That matches the rule structure, yet **is not self-contained proof that the blocklist is up to date**. Snapshot freshness is enforced by contract at the application layer.

### 16.4. Why Not Write One Plain Expression?

~~~typescript
function eligibleDirect(order: Order): boolean {
  return !order.blocked &&
    order.subtotalMinor >= 500 &&
    (order.country === "VN" || order.member);
}
~~~

If a rule is single-use, **eligibleDirect** can be clearer. Combinators add value when conditions **are reused, named, selected from configuration data, or tested individually**. The goal is clear, accurate logic—not wrapping every Boolean check in a framework.

## 17. Common Design Mistakes and Anti-Patterns

### 17.1. Using OR When Two Mandatory Conditions Are Required

~~~text
Spec:  verified AND paid
Wrong: verified OR paid
~~~

OR lets an unpaid order pass simply because the account is verified, or vice versa. That **changes business rules**, rather than optimizing code.

### 17.2. Failing to Parenthesize OR Inside an AND Chain

~~~typescript
// Requirement: verified AND (member OR domestic).
// Wrong: verified && member || domestic.
~~~

Whenever `domestic` is true, the buggy expression returns true even if `verified` is false. Use explicit parentheses or named predicate groups.

### 17.3. Negating with the Wrong Scope

~~~text
NOT (blocked OR expired)
differs from:
(NOT blocked) OR expired
~~~

The second form accepts **expired** orders. Check De Morgan's laws and truth tables to verify actual meaning.

### 17.4. Swapping Guards and Dereferences

~~~java
Predicate<String> notNull = x -> x != null;
Predicate<String> longName = x -> x.length() >= 5;

// Safe:
Predicate<String> valid = notNull.and(longName);
// Not equivalent on null errors:
Predicate<String> unsafe = longName.and(notNull);
~~~

Commutativity of Boolean AND does not allow arbitrarily swapping **partial functions**.

### 17.5. Placing Side-Effecting Actions Inside Predicates

~~~text
boolean charged = chargeCard(order) && hasReceipt(order)
~~~

Calling `chargeCard` has side effects and can be duplicated or skipped if expressions regroup. Payments require commands, idempotency, gateway outcomes, and reconciliation—**never disguise them as pure predicates**.

### 17.6. Using Negation to Mask Data Errors

If `isBlocked` returns `false` when the blocklist service times out, then `isBlocked.negate()` returns `true` and may grant access erroneously. Model **UNKNOWN/TIMEOUT** explicitly rather than coercing failures to false.

### 17.7. Relying on allOf([]) for Authorization

Mathematically `allOf([]) = true`, yet an empty policy list caused by **missing config** causes fail-open access. Have the shell assert mandatory policy lists **are non-empty** before entering the pure core.

### 17.8. Using anyOf for Mandatory Requirements

Satisfying one of **ageValid OR permissionValid OR paymentValid** does not validate the whole workflow. Distinguish **genuine alternatives** from **mandatory conjunctions** in specifications.

### 17.9. Logging Inside Predicates Expecting Complete Audit Trails

`Predicate.and`/`or` short-circuit, skipping callbacks. To audit **every failure reason**, build an explicit validation/auditing step instead of relying on side effects inside predicates.

### 17.10. Chaining Thousands of Nested Predicates

Thousands of nested `Predicate.and` wrappers complicate debugging and incur call-depth overhead. For huge rule sets, use **one loop-based callback over a List** or a rule engine with explicit contracts; measure before optimizing.

### 17.11. Confusing allMatch with allOf

**allOf([p,q])(order)** checks multiple predicates on a single `Order`. **orders.stream().allMatch(p)** checks `p` across every `Order`. Mixing levels turns "an order satisfies all criteria" into "all orders satisfy one criterion."

### 17.12. Confusing SQL NULL with False

In three-valued SQL logic, `NOT UNKNOWN` remains `UNKNOWN`. Using Java nullable `Boolean` logic or coercing null to false can diverge from database `WHERE` behavior. Define explicit null policies and test both layers.

### 17.13. Reordering Exception-Throwing Predicates

~~~java
Predicate<String> parse = s -> Integer.parseInt(s) > 5;
Predicate<String> nonNull = s -> s != null;
~~~

`parse.and(nonNull)` crashes before the null check. Reordering to `nonNull.and(parse)` prevents null errors yet still crashes on `"abc"`. Validate formats explicitly when valid types can hold invalid text.

### 17.14. Using Promises Directly Inside &&

A `Promise` object is truthy. `asyncA(x) && asyncB(x)` does not AND the resolved values. Either `await` both values explicitly or use an async combinator with a defined short-circuit contract.

### 17.15. Optimizing Condition Order Before Understanding Policy

Putting high-rejection checks first can save work, yet must never break **null guards, required ordering, or audit contracts**. Any optimization needs equivalence tests and representative benchmarks.

### 17.16. Treating a Predicate as Complete Authorization

A predicate only compares values already supplied. Real authorization also requires **actor authentication, trusted policy provenance, fresh data, concurrency control, and enforcement**. Never grant access just because a client JSON payload carries `isAdmin: true`.

### 17.17. Hiding Remote Lookups Inside Short Lambdas

~~~java
// Outline with I/O, not pure:
// Predicate<Order> member = o -> gateway.isMember(o.userId);
~~~

Concise syntax does not erase side effects. For batch grading, handle **snapshots, batching, retries, and validity windows**, then construct pure predicates over fetched data.

### 17.18. Treating Boxed Boolean as Non-Null Primitive

Java `Boolean` can be null and **auto-unboxing** throws NPE. If null stands for **UNKNOWN**, model it explicitly instead of mapping null to false and negating it to true.

### 17.19. Applying Distributivity Without Counting Calls

Rewriting **p AND (q OR r)** to **(p AND q) OR (p AND r)** preserves truth tables, yet `p` may execute twice along the rewritten paths. With stateful or I/O callbacks, this difference matters. Make predicates pure and benchmark before transforming.

### 17.20. Letting Users Configure Raw JavaScript Code for Predicates

Evaluating untrusted user condition strings via `eval` or arbitrary reflection introduces security vulnerabilities far beyond Boolean logic. Configurable rule systems should use **structured rule schemas, parsers/validators, and whitelisted operations** instead of executing untrusted code.

## 18. Practice Exercises

The exercises below use clear rules without external frameworks beyond the JDK or TypeScript. Each answer should cover **NOT scope, parenthesization, callback execution timing, and invalid data cases**. Whenever rewriting direct expressions into `Predicate`/`Function`, confirm identical semantics.

### Exercise 1 — What Is a Predicate?

Define a predicate as a function. Write a TypeScript predicate taking an integer `n` and returning true when `n` is positive. Why isn't a predicate pure by default?

### Exercise 2 — Truth Table

Write out the table for AND, OR, and NOT across true/false inputs `p` and `q`. When **p=true, q=false**, what are `p AND q` and `p OR q`?

### Exercise 3 — Don't Confuse OR with XOR

When `p=true` and `q=true`, what does `p OR q` return? Write an XOR expression in TypeScript when both operands are booleans.

### Exercise 4 — Operator Precedence

Given `a=true, b=false, c=false`, evaluate **a || b && c** and **(a || b) && c**. Why do they differ?

### Exercise 5 — Negation Scope

Compare **!(blocked || expired)** with **!blocked || expired**. Give a pair of values where the two expressions return opposite results.

### Exercise 6 — Basic Java Predicates

Write two `Predicate<Integer>` checks for **n > 0** and **n divisible by 2**. Combine them with `and`, `or`, and `negate`; compute outputs for `n=4`, `n=-2`, and `n=3`.

### Exercise 7 — Java Versions

In Java 8, which method negates an existing `Predicate`? Which Java version introduced the static `Predicate.not` helper?

### Exercise 8 — Short-Circuit AND

Predicate `p` always returns false; `q` increments a counter whenever called. After running `p.and(q).test(5)`, how much does the counter increase and why?

### Exercise 9 — Short-Circuit OR

Predicate `p` always returns true; `q` throws an exception when invoked. What does `p.or(q).test(5)` return, and is `q` invoked?

### Exercise 10 — Null Guard

Given `Predicate<String> exists` checking `s != null` and `hasPrefix` checking `s.startsWith("VIP-")`, choose the null-safe `and` order and explain why reversing them is not error-equivalent.

### Exercise 11 — OR-Form Guard

Write `Predicate<String> missingOrBlank` handling both null and whitespace-only strings via `isMissing.or(isBlank)` without throwing NPE.

### Exercise 12 — First De Morgan Law

Write two `Predicate<Integer>` values **notBoth** and **notBothExpanded** using `p` = positive, `q` = even: one via **p.and(q).negate()**, the other negating each condition and combining with OR. Why do their truth tables match?

### Exercise 13 — Second De Morgan Law

Using `p` and `q` from Exercise 12, write **neither** using negated OR and an equivalent expression using only AND with negations. Test with `n = -2, -3, 2`.

### Exercise 14 — Distributivity and Side Effects

Compare **p AND (q OR r)** with **(p AND q) OR (p AND r)**. Do they produce identical Boolean outcomes? If `p` writes logs, must both invoke `p` the same number of times?

### Exercise 15 — Properly Parenthesized Business Rule

An order qualifies when **not blocked AND subtotal >= 500 AND (domestic OR member)**. Write one TypeScript expression and an equivalent Java `Predicate` chain.

### Exercise 16 — Catching a Privilege-Escalation Precedence Bug

A developer writes **verified && member || amount >= 1000** for **verified && (member || amount >= 1000)**. Pick a distinguishing test input and explain the risk.

### Exercise 17 — Empty allOf/anyOf

With zero predicates, what do `allOf`, `anyOf`, and `noneOf` return by mathematical convention? Why can **allOf([]) = true** be dangerous if applied directly to authorization policies?

### Exercise 18 — Building Multi-Condition Combinators

Implement TypeScript `allOf<T>(...rules)` via `Array.every` and `anyOf<T>(...rules)` via `Array.some`. Preserve short-circuiting without mutating the input array.

### Exercise 19 — Distinguishing Condition Levels

Contrast **allOf([p,q])(order)** and **orders.stream().allMatch(p)**. What objects are they quantifying over? If `orders` is empty, what does `allMatch` return?

### Exercise 20 — Missing/UNKNOWN

An authorization service returns **ALLOW, DENY, UNKNOWN**. Why shouldn't `UNKNOWN` be coerced to `DENY` and negated to infer `ALLOW`? Propose an appropriate Result type.

### Exercise 21 — Null and SQL

In SQL, if `blocked` is `NULL`, what logical value does **NOT (blocked = TRUE)** produce? How does that differ from Java using `Boolean.TRUE.equals(blocked)` and negating it?

### Exercise 22 — Predicates Throwing Exceptions

A `Predicate<String>` calls `Integer.parseInt(s)` and checks `n > 10`. If `s = "abc"`, does `Predicate.and` turn the exception into `false`? Where should validation belong?

### Exercise 23 — Async AND

Write an async combinator accepting two functions returning `Promise<boolean>`. It must await the first result and **avoid calling the second if the first is false**. Why not write `promiseA && promiseB` directly?

### Exercise 24 — Parallel Evaluation

When using `Promise.all` to launch two checks concurrently, how does that differ from sequential short-circuit AND if the first check returns false? When is each choice reasonable?

### Exercise 25 — General Property Testing

Propose at least **six properties** for property-based testing of `and`, `or`, `not`, `allOf`, and `anyOf` on pure predicates. Which properties cannot be applied freely when callbacks have side effects?

### Exercise 26 — Designing Rules from Policy-as-Data

An application fetches a policy from the database:

~~~json
{
  "minimumMinor": 500,
  "allowDomestic": true,
  "allowMembers": true,
  "denyBlocked": true,
  "version": "v3"
}
~~~

Describe how to build the required predicates from a **validated snapshot**, using parenthesized AND/OR/NOT, avoiding per-Order config lookups, and preventing automatic approval if the policy or verification facts are missing.

## 19. Suggested Answers and Grading Criteria

### Exercise 1 — Definition

A predicate is a function of general type **T → boolean** testing a condition on `T`. Example:

~~~typescript
const positive = (n: number): boolean => n > 0;
~~~

It can be pure when using only `n`, yet another predicate could read `Date.now`, query a database, or increment a counter. **Returning Boolean does not prove purity**.

### Exercise 2 — Truth Table

| p | q | p AND q | p OR q | NOT p |
| --- | --- | --- | --- | --- |
| false | false | false | false | true |
| false | true | false | true | true |
| true | false | false | true | false |
| true | true | true | true | false |

For `p=true, q=false`: **AND=false**, **OR=true**.

### Exercise 3 — OR vs. XOR

If both `p` and `q` are true, **p OR q = true**. XOR returns true only when **exactly one** operand holds:

~~~typescript
function xor(p: boolean, q: boolean): boolean {
  return p !== q;
}
~~~

Do not replace OR with XOR if the business domain allows both conditions to hold simultaneously.

### Exercise 4 — Precedence

**a || b && c = true**, because `b&&c` evaluates before OR with `a`. **(a || b) && c = false**, because the grouped OR gives `true`, which ANDs with `c=false`. For important policies, use explicit parentheses instead of relying on precedence memory.

### Exercise 5 — Correct Negation Scope

Choose `blocked=false, expired=true`:

~~~typescript
const blocked = false;
const expired = true;

console.log(!(blocked || expired)); // false
console.log(!blocked || expired);   // true
~~~

The first means **neither blocked nor expired**. The second can accept an expired item.

### Exercise 6 — Java AND/OR/NOT

~~~java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

Predicate<Integer> both = positive.and(even);
Predicate<Integer> either = positive.or(even);
Predicate<Integer> notPositive = positive.negate();
~~~

| n | both | either | notPositive |
| ---: | --- | --- | --- |
| 4 | true | true | false |
| -2 | false | true | true |
| 3 | false | true | false |

These are Boolean outputs; nullable `Integer` inputs require explicit null policies or guards.

### Exercise 7 — Java Versions

In **Java 8**, use **p.negate()**. **Predicate.not(p)** is a static utility added in **Java 11**. Always verify your JDK target before copying code from newer documentation.

### Exercise 8 — Short-Circuit AND

The counter **does not increment** because `p` returns false and `Predicate.and` skips calling `q`. This is short-circuiting. A side-effecting predicate `q` may be skipped in many cases, so never rely on `q` to write mandatory audit records.

### Exercise 9 — Short-Circuit OR

**p.or(q).test(5) returns true** without calling `q` because `p` is already true. Since `q` never runs, its exception is never raised. Reversing to `q.or(p)` triggers the exception; reordering does not preserve behavior for impure or partial callbacks.

### Exercise 10 — Null Guard

~~~java
Predicate<String> exists = s -> s != null;
Predicate<String> hasPrefix = s -> s.startsWith("VIP-");
Predicate<String> safe = exists.and(hasPrefix);

System.out.println(safe.test(null)); // false
~~~

Reordering runs `hasPrefix` first, dereferencing null and throwing `NullPointerException`. **Guard first, guarded check second**.

### Exercise 11 — OR for Missing/Blank

~~~java
Predicate<String> missing = s -> s == null;
Predicate<String> blank = s -> s.trim().isEmpty();
Predicate<String> missingOrBlank = missing.or(blank);

System.out.println(missingOrBlank.test(null)); // true
System.out.println(missingOrBlank.test(" "));  // true
~~~

`missing` returns true on null, preventing `blank` from executing. Reversing throws on null.

### Exercise 12 — De Morgan for NOT AND

~~~java
Predicate<Integer> p = n -> n > 0;
Predicate<Integer> q = n -> n % 2 == 0;

Predicate<Integer> notBoth =
    p.and(q).negate();
Predicate<Integer> expanded =
    p.negate().or(q.negate());
~~~

By **NOT(p AND q) = (NOT p) OR (NOT q)**, both share the same truth table on valid inputs. Test multiple cases including where only one of `p` or `q` holds.

### Exercise 13 — De Morgan for NOT OR

~~~java
Predicate<Integer> p = n -> n > 0;
Predicate<Integer> q = n -> n % 2 == 0;

Predicate<Integer> neither =
    p.or(q).negate();
Predicate<Integer> expanded =
    p.negate().and(q.negate());
~~~

Results: `n=-2` ⇒ false (even); `n=-3` ⇒ true (neither positive nor even); `n=2` ⇒ false (positive and even). **NOT(p OR q)** matches **NOT p AND NOT q** on Boolean outcomes.

### Exercise 14 — Distributivity

Both **p AND (q OR r)** and **(p AND q) OR (p AND r)** agree on all pure Boolean inputs, yet need not **call `p` the same number of times**. For example, when `p=true, q=false`, the second form may invoke `p` in both branches whereas the first invokes `p` once. If `p` logs, refactoring alters log counts; if `p` hits HTTP, it raises latency or failure modes. Prefer pure predicates before algebraic rewrites.

### Exercise 15 — Order Eligibility Rule

TypeScript:

~~~typescript
type Order = Readonly<{
  blocked: boolean;
  amountMinor: number;
  domestic: boolean;
  member: boolean;
}>;

function eligible(o: Order): boolean {
  return !o.blocked &&
    o.amountMinor >= 500 &&
    (o.domestic || o.member);
}
~~~

Java assuming an `Order` class with corresponding fields:

~~~java
Predicate<Order> blocked = o -> o.blocked;
Predicate<Order> enough = o -> o.amountMinor >= 500L;
Predicate<Order> domestic = o -> o.domestic;
Predicate<Order> member = o -> o.member;

Predicate<Order> eligible = blocked.negate()
    .and(enough)
    .and(domestic.or(member));
~~~

The crux is **grouping OR inside AND** and **applying NOT solely to `blocked`**.

### Exercise 16 — Privilege-Widening Precedence Bug

Pick **verified=false, member=false, amount=2000**. The right rule returns false because the account is unverified; the buggy `verified && member || amount >= 1000` returns true. This test exposes the amount branch leaking **outside the mandatory verification requirement**.

### Exercise 17 — Empty List Conventions

- **allOf([]) → true**: true is the identity element of AND.
- **anyOf([]) → false**: false is the identity element of OR.
- **noneOf([]) → true**: negation of `anyOf([])`.

These are mathematical defaults. For authorization policies, an empty rule list caused by a **config-loading failure** must never grant permission; the shell should require mandatory policies to exist/match expected versions or fail closed.

### Exercise 18 — allOf/anyOf in TypeScript

~~~typescript
type Predicate<T> = (value: T) => boolean;

function allOf<T>(
  ...rules: ReadonlyArray<Predicate<T>>
): Predicate<T> {
  const snapshot = [...rules];
  return value => snapshot.every(rule => rule(value));
}

function anyOf<T>(
  ...rules: ReadonlyArray<Predicate<T>>
): Predicate<T> {
  const snapshot = [...rules];
  return value => snapshot.some(rule => rule(value));
}
~~~

`every`/`some` preserve short-circuiting, while `snapshot` keeps the callback array safe from caller mutation after creation. However, callbacks may still capture **external state**; snapshot policy data too for deterministic evaluation.

### Exercise 19 — Two Levels of Combination

**allOf([p,q])(order)** checks **p AND q** on **a single order**. **orders.stream().allMatch(p)** checks **p(order1) AND p(order2) AND ...** across all orders in the Stream. When `orders` is empty, `allMatch` returns **true** because no element violates the predicate—*vacuous truth*. Validate non-emptiness explicitly if at least one order is required.

### Exercise 20 — UNKNOWN

`UNKNOWN` is not "confirmed denied"; it can mean **the service failed to respond**. Coercing `UNKNOWN` to `DENY` and negating it risks fabricating `ALLOW` without evidence. A suitable type:

~~~typescript
type AccessCheck =
  | Readonly<{ kind: "ALLOW" }>
  | Readonly<{ kind: "DENY"; reason: string }>
  | Readonly<{ kind: "UNKNOWN"; cause: string }>;
~~~

Authorization logic must handle `UNKNOWN` explicitly, typically **denying automatic access** and triggering retries or manual review depending on system policy.

### Exercise 21 — SQL NULL

When `blocked` is `NULL`, **blocked = TRUE** evaluates to `UNKNOWN` in three-valued SQL logic, and **NOT UNKNOWN** stays `UNKNOWN`. In `WHERE`, the row does not pass. In Java:

~~~java
Boolean blocked = null;
boolean blockedIsTrue =
    Boolean.TRUE.equals(blocked); // false
boolean notBlocked = !blockedIsTrue; // true
~~~

The two programs **have different semantics**: Java collapses null into false in `blockedIsTrue` and then negates it. If `UNKNOWN` requires distinct handling, model or reject it explicitly rather than equating these negations.

### Exercise 22 — Exceptions in Predicates

**Predicate.and does not turn NumberFormatException into false**. Given `"abc"`, `Integer.parseInt` throws and composition halts immediately. For user-supplied strings, validate formatting or build a **Result/Optional** parser at the boundary; once you hold a valid integer, the pure predicate simply compares it to the threshold. Errors are not arbitrary `false` booleans.

### Exercise 23 — Ordered Async AND

~~~typescript
type AsyncPredicate<T> =
  (value: T) => Promise<boolean>;

function andAsync<T>(
  first: AsyncPredicate<T>,
  second: AsyncPredicate<T>
): AsyncPredicate<T> {
  return async value => {
    if (!(await first(value))) {
      return false;
    }
    return await second(value);
  };
}
~~~

A `Promise` is a truthy object; therefore **promiseA && promiseB** does not await internal Booleans and can simply evaluate to the second Promise. **await** is required to branch on resolved values, and network calls remain effects requiring error handling.

### Exercise 24 — Parallel vs. Sequential

With `Promise.all`, both checks **start right away** before the first outcome is known; when `first=false`, `second` may still burn network calls or cause side effects. Sequential async AND avoids invoking `second` in that case. Concurrent execution cuts latency when tasks are **independent, side-effect-safe, and genuinely both needed**, though concurrency caps, timeouts, and cancellation are necessary—never silently equate it with short-circuiting.

### Exercise 25 — Testing Properties

For **total, pure, deterministic** predicates:

1. `not(not(p))(x) = p(x)`.
2. `and(p,true)(x) = p(x)`.
3. `or(p,false)(x) = p(x)`.
4. `not(and(p,q))(x) = or(not(p),not(q))(x)`.
5. `not(or(p,q))(x) = and(not(p),not(q))(x)`.
6. `and(p,q)(x) = and(q,p)(x)` for Boolean result.
7. `and(and(p,q),r)(x) = and(p,and(q,r))(x)`.
8. `allOf([])(x) = true`; `anyOf([])(x) = false`.
9. `allOf([p,q])(x) = and(p,q)(x)`.
10. `anyOf([p,q])(x) = or(p,q)(x)`.

Never apply commutativity, distributivity, or constant-elimination rewrites blindly when predicates have side effects or exceptions, since **order, call counts, and failure traces** can differ.

### Exercise 26 — Policy-as-Data

The shell layer should:

1. **Load policy v3** for the authenticated tenant/scope, validating flags and non-negative `minimumMinor`.
2. **Fetch Order snapshots** with trusted `blocked`/`member` fields and validate data integrity.
3. Hold one immutable policy snapshot per decision batch; avoid re-querying config per item.
4. Build named conditions: **notBlocked, enough, domestic, member**.
5. Combine **notBlocked AND enough AND (domestic OR member)** when v3 flags permit both options; if a flag is false, **exclude only that disallowed option** rather than letting a false flag bypass mandatory checks.
6. If policy or required facts are `UNKNOWN`/missing, **return an error or deny by policy**, never relying on `allOf([])=true` to grant access.

An explicit data-driven implementation:

~~~typescript
type Policy = Readonly<{
  minimumMinor: number;
  allowDomestic: boolean;
  allowMembers: boolean;
  denyBlocked: boolean;
  version: string;
}>;

type Order = Readonly<{
  subtotalMinor: number;
  domestic: boolean;
  member: boolean;
  blocked: boolean;
}>;

function evaluate(
  order: Order,
  policy: Policy
): boolean {
  // Call only after policy is validated from a trusted source.
  const amountEnough =
    order.subtotalMinor >= policy.minimumMinor;
  const oneAllowedPath =
    (policy.allowDomestic && order.domestic) ||
    (policy.allowMembers && order.member);

  // Ignoring denyBlocked is only valid if verified
  // business policy intentionally permits overriding blocks.
  const passesBlockRule =
    !policy.denyBlocked || !order.blocked;

  return passesBlockRule &&
    amountEnough && oneAllowedPath;
}
~~~

This is an **outline computing against a settled policy**, not a complete authorization engine. If a system **must** forbid blocked orders under all circumstances, do not expose `denyBlocked` as a toggleable flag; always require `!order.blocked` at the proper boundary. Review **provenance, validity, and policy-edit permissions** before introducing any toggle flags.

## 20. Summary and Application Checklist

### 20.1. Mental Map for Combining Conditions

~~~mermaid
flowchart TD
    A["Multi-condition business rule"] --> B["Extract named predicates"]
    B --> C{"Relationship among conditions?"}
    C -->|"All must hold"| D["AND"]
    C -->|"At least one must hold"| E["OR"]
    C -->|"Negate a group"| F["NOT + parentheses"]
    D --> G["Composed predicate"]
    E --> G
    F --> G
    G --> H["Check short-circuiting and order"]
    H --> I["Check null/UNKNOWN/exceptions"]
    I --> J["Truth table + boundary tests"]
    J --> K["Use in pure core over trusted snapshots"]
    K --> L["Shell handles I/O, authz, and auditing"]
~~~

### 20.2. Quick Reference for the Three Combinators

| Combinator | Java 8 | TypeScript | Result and Evaluation |
| --- | --- | --- | --- |
| AND | `p.and(q)` | `x => p(x) && q(x)` | Requires both true; skips `q` when `p` is false |
| OR | `p.or(q)` | `x => p(x) || q(x)` | Requires at least one true; skips `q` when `p` is true |
| NOT | `p.negate()` | `x => !p(x)` | Negates the output of `p` |
| AND many rules | `allOf(list)` | `rules.every(...)` | Empty: `true` |
| OR many rules | `anyOf(list)` | `rules.some(...)` | Empty: `false` |
| No rule holds | `anyOf(list).negate()` | `!rules.some(...)` | Empty: `true` |

**Java 11+ syntax:** `Predicate.not(p)` is an added convenience; on Java 8, use **p.negate()**. In TypeScript, plain Boolean expressions can be written directly; combinators shine when **reusing or composing behaviors**.

### 20.3. Pre-Acceptance Rule Checklist

1. **Clear specification:** which clauses require AND, which allow OR, and what is NOT's exact scope?
2. **Named groups:** are long expressions broken into meaningful domain predicates?
3. **Correct types:** do predicates accept expected data and return Boolean; does your target JDK support the chosen API?
4. **Safe ordering:** do null/validation guards precede predicates needing protection?
5. **Expected short-circuiting:** which callbacks might be skipped? Are any side effects accidentally dropped?
6. **Complete data handling:** are null/UNKNOWN/network failures prevented from turning into false and then negated to true?
7. **Empty lists:** do `allOf`/`anyOf` identities match policy, or should missing rules raise an error?
8. **Trusted snapshots:** are `member`, `blocked`, `role`, and `policyVersion` verified and pinned at the right boundary?
9. **Distinguishing errors:** `false` means "condition not met," never a mask for exceptions or timeouts.
10. **Testing:** are truth tables, boundaries, negation scopes, and policy groups all covered?
11. **Concurrency:** do any callbacks capture mutable state, share resources, or run in parallel?
12. **Performance:** have repeated DB queries or excessive nesting chains been avoided without premature hacks?
13. **Security:** are pure predicate results properly enforced server-side alongside authentication/authorization?
14. **Clarity:** is a HOF/combinator genuinely needed, or is a named Boolean expression clearer?

### 20.4. Five Core Takeaways

**First:** a predicate turns a condition into a **function value**, letting us pass and combine conditions as modular building blocks.

**Second:** AND, OR, and NOT obey precise Boolean laws. **Parentheses and negation scope** must reflect the spec rather than guesswork.

**Third:** Java's `Predicate.and`/`or` **short-circuit**; reordering or rewriting expressions changes invocation order, call counts, and errors when side effects exist.

**Fourth:** **Boolean false, UNKNOWN, and exceptions** are distinct situations. Systems depending on authorization or external data must validate inputs and model unknown states explicitly rather than negating blindly.

**Fifth:** predicate composition excels when the core computes **pure decisions over settled snapshots**, while the shell handles **I/O, fresh policies, authorization, transactions, and observability**.

### 20.5. Conclusion

**Combining conditions with and, or, and not** is far more than a shorthand for Boolean expressions. When every condition is captured as a named, typed predicate, we can **compose domain rules**, reuse them, test them thoroughly, and explain why any input passed or failed. De Morgan's laws, identity elements, associativity, and truth tables bring mathematical rigor directly into software verification.

To apply this reliably in real applications, maintain **short-circuit awareness, guard ordering, accurate NOT scope, null/UNKNOWN boundaries, and data trustworthiness**. Never use negation to turn failures into permissions, never bury network calls or payments inside callbacks, and never confuse element-level combinators with collection-wide quantifiers. With those boundaries clear, predicate composition becomes a practical pillar of **FUNCTIONAL_PROGRAMMING**: assembling complex decisions out of small, deterministic, easy-to-reason-about functions.
