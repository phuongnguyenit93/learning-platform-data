# Distinguishing exhaustiveness requirements of switch statements and expressions

In Java 21, every `switch expression` must be exhaustive (covering all cases according to the language rules). A `switch statement` is required to be exhaustive only when it is an *enhanced switch statement* — for example, using patterns, using a `case null` label, or having a selector whose type is outside the traditional switch type set.

This distinction matters when reading legacy code, designing new pattern switches, and deciding whether `default` is needed. This lesson focuses on the finalized Java 21 rules; Record Patterns and Pattern Matching for `switch` in Java 21 do not require enabling preview features.

## 1. What does exhaustive mean?

A switch block is exhaustive when its `case` labels cover the selector type according to Java's rules. Simply put, for any valid input value, the `switch` has an applicable label.

The compiler checks exhaustiveness at compile time. This check is based on the selector type and `case` labels, not on whether the program has exercised every runtime value.

A `switch` can achieve exhaustiveness in several ways:

- Having a `default` label, covering every non-`null` value.
- Having a `case null, default` label, covering both `null` and all remaining values.
- Listing all enum constants of the selector type.
- Listing all permitted subtypes of a sealed class/interface.
- Using patterns with sufficient type coverage; for record patterns, the compiler can analyze component patterns to determine coverage.

Note: `default` alone does not match `null`. If the selector is `null` and there is no `case null`, the `switch` still throws `NullPointerException`, even when the compiler has accepted the `switch` as exhaustive.

## 2. Switch expressions must always be exhaustive

A `switch expression` produces a value, so the compiler must guarantee that every selection path can yield a result or terminate with an exception. If a covering branch is missing, the code does not compile.

Example with an enum:

~~~java
enum OrderStatus {
    NEW, CONFIRMED, CANCELLED
}

static String label(OrderStatus status) {
    return switch (status) {
        case NEW       -> "Newly created";
        case CONFIRMED -> "Confirmed";
        case CANCELLED -> "Cancelled";
    };
}
~~~

No `default` is needed because the three labels cover all constants of `OrderStatus` at compile time.

If one constant is removed, such as `CANCELLED`, the compiler reports that the switch expression is not exhaustive. Another way to complete the `switch` is to add `default`:

~~~java
static String label(OrderStatus status) {
    return switch (status) {
        case NEW       -> "Newly created";
        case CONFIRMED -> "Confirmed";
        default        -> "Other status";
    };
}
~~~

With `default`, every non-`null` value has a handling branch. If `status` can be `null`, add a dedicated branch:

~~~java
static String label(OrderStatus status) {
    return switch (status) {
        case null      -> "No status";
        case NEW       -> "Newly created";
        case CONFIRMED -> "Confirmed";
        case CANCELLED -> "Cancelled";
    };
}
~~~

A `switch expression` can also use `case null, default` when you want to combine `null` and all other values into a single branch:

~~~java
String description = switch (status) {
    case NEW -> "New";
    case null, default -> "Unspecified or no status";
};
~~~

## 3. Switch statements are exhaustive only in certain cases

Java 21 distinguishes an *enhanced switch statement* from a non-enhanced switch statement.

A switch statement is enhanced if it satisfies at least one condition:

1. The selector type is not in the set `char`, `byte`, `short`, `int`, `Character`, `Byte`, `Short`, `Integer`, `String`, or an enum type.
2. The switch block has a pattern `case` label.
3. The switch block has a `case null` label.

An enhanced switch statement must be exhaustive. If coverage is missing, the compiler reports an error.

### Switch statement using patterns

The following example is not exhaustive because the selector has type `Object`, yet only `String` and `Integer` are handled:

~~~java
static void printValue(Object value) {
    switch (value) {
        case String s  -> System.out.println("String: " + s);
        case Integer i -> System.out.println("Integer: " + i);
    }
}
~~~

The compiler reports an error because `Object` can still hold other types. Add `default` to complete it:

~~~java
static void printValue(Object value) {
    switch (value) {
        case String s  -> System.out.println("String: " + s);
        case Integer i -> System.out.println("Integer: " + i);
        default        -> System.out.println("Other data type");
    }
}
~~~

### Switch statement using a sealed hierarchy

When the selector is a sealed interface, the compiler can determine the set of permitted subtypes. If the pattern branches cover all subtypes, the switch statement is exhaustive without `default`:

~~~java
sealed interface Payment permits Cash, Card {}

record Cash(int amount) implements Payment {}
record Card(String lastFour) implements Payment {}

static void printPayment(Payment payment) {
    switch (payment) {
        case Cash cash -> System.out.println("Cash: " + cash.amount());
        case Card card -> System.out.println("Card: " + card.lastFour());
    }
}
~~~

If a new permitted subtype such as `BankTransfer` is added and the class containing the `switch` is recompiled, the compiler will require adding a branch to remain exhaustive or adding `default`.

### Switch statement with a traditional selector type and only constant labels

With a selector of a traditional type (`char`, `byte`, `short`, `int`, their corresponding wrappers, `String`, enum) and only constant labels, a switch statement is not required to be exhaustive. This is a compatibility rule in Java; the arrow rule (`->`) by itself does not make a `switch` enhanced.

The following enum statement still compiles even though `CANCELLED` is missing:

~~~java
enum OrderStatus {
    NEW, CONFIRMED, CANCELLED
}

static void logStatus(OrderStatus status) {
    switch (status) {
        case NEW       -> System.out.println("Newly created");
        case CONFIRMED -> System.out.println("Confirmed");
    }
}
~~~

If `status` is `CANCELLED`, no label applies and the switch statement finishes normally without executing any branch. This is an important difference from a switch expression: a statement can do nothing when no label matches, whereas an expression must produce a value or throw an exception.

If you add `case null` to this switch statement, it becomes an enhanced switch and must be exhaustive for the remaining values. Adding `case null` alone does not cause omitted enum constants to be covered automatically.

## 4. Comparison table of the switch kinds

| Case | Exhaustive required at compile time? | When no label applies at runtime |
|---|---|---|
| Any `switch expression` | Yes | Non-`null` value: `MatchException`; `null` without `case null`: `NullPointerException` |
| Enhanced `switch statement` | Yes | Non-`null` value: `MatchException`; `null` without `case null`: `NullPointerException` |
| Switch statement with traditional selector and only constant labels | No | Non-`null` value: statement completes normally; `null`: `NullPointerException` |
| Switch statement with `case null` or patterns | Yes, because it becomes enhanced | Same as enhanced switch statement |

Do not identify the kind of `switch` solely by `case ... ->` vs. `case ...:` syntax. You must examine the selector type and the kinds of labels used.

## 5. Enums: why expressions and statements can differ

With an enum, a switch expression can be exhaustive when it lists all known constants:

~~~java
enum Priority {
    LOW, NORMAL, HIGH
}

static int weight(Priority priority) {
    return switch (priority) {
        case LOW    -> 1;
        case NORMAL -> 2;
        case HIGH   -> 3;
    };
}
~~~

The compiler does not require `default` in this example. To guard against the case where the enum is upgraded independently after the consumer was compiled, the compiler generates a synthetic default branch for the switch expression. If a new constant appears at runtime for which the old bytecode has no matching label, Java throws `MatchException`.

A switch statement using ordinary enum constants does not have the same exhaustiveness requirement. If a new constant appears and there is no matching label in the old bytecode, the statement can complete normally without running any branch.

If a switch statement on an enum has patterns or `case null`, it becomes an enhanced switch statement and must be exhaustive. When the enum is extended after compilation, the old enhanced `switch` can throw `MatchException` if no applicable label is found.

When modifying an enum used in switches, recompile the relevant consumer modules and deploy compatible artifacts together.

## 6. Guarded patterns do not automatically provide full coverage

A pattern with `when` is a guarded pattern. To determine exhaustiveness, Java relies on case elements in unguarded labels. Therefore, a branch that handles only part of a pattern type's values is not enough to cover that entire type.

Example with selector `Object`:

~~~java
static void describe(Object value) {
    switch (value) {
        case String s when !s.isBlank() ->
            System.out.println("Non-blank string");
        case Integer i ->
            System.out.println("Integer");
        default ->
            System.out.println("Other value or blank string");
    }
}
~~~

`default` ensures that cases not handled by the first two branches still have an applicable label. If you want to handle blank strings in a separate branch, you can add an unguarded `String` pattern after the guarded branch:

~~~java
static void describe(Object value) {
    switch (value) {
        case String s when !s.isBlank() ->
            System.out.println("Non-blank string");
        case String s ->
            System.out.println("Empty or whitespace-only string");
        case Integer i ->
            System.out.println("Integer");
        default ->
            System.out.println("Other data type");
    }
}
~~~

The unguarded `case String s` branch covers the strings not handled by the first guarded branch. This style makes both the priority condition and the general covering branch explicit.

## 7. Record patterns and sealed hierarchies

The compiler can analyze the coverage of record patterns, even when patterns are nested. However, you cannot conclude exhaustiveness merely by seeing every subtype appear somewhere in the `switch`; the combination of component patterns must cover every value structure belonging to the record selector.

This example is exhaustive because the `Shape` component is partitioned completely into its two permitted subtypes:

~~~java
sealed interface Shape permits Circle, Rectangle {}

record Circle(double radius) implements Shape {}
record Rectangle(double width, double height) implements Shape {}

record Drawing(Shape shape) {}

static String describe(Drawing drawing) {
    return switch (drawing) {
        case Drawing(Circle c) ->
            "Circle with radius " + c.radius();
        case Drawing(Rectangle r) ->
            "Rectangle " + r.width() + " x " + r.height();
    };
}
~~~

If a record has multiple components, all possible combinations of values must be covered. For example, two patterns handling only `Pair(A, A)` and `Pair(B, B)` do not cover `Pair(A, B)` or `Pair(B, A)`. The compiler checks coverage according to type coverage rules, rather than just counting how many subtypes are mentioned.

For data that may contain `null` in nested components, check your null policy separately. Exhaustiveness by type coverage does not mean the `switch` handles every `null` value.

## 8. Default, null, and design choices

There are two common design decisions:

- **List all enum or sealed subtypes without adding `default`:** appropriate when you want the compiler to report an error if the domain model changes. This helps dependent modules get updated when a subtype or enum constant is added.
- **Add `default`:** appropriate when the application must accept new or unknown values, such as data arriving from plugins, message brokers, or independently upgraded libraries. Choose meaningful fallback behavior such as logging, returning an unsupported status, or throwing a business exception.

If `null` is a valid input, add an explicit `case null`. If you want to fold `null` into the fallback, use `case null, default`. Do not expect `default` alone to handle `null`.

Do not add `default` mechanically to every `switch` over a sealed hierarchy or enum. A broad fallback can prevent the compiler from warning when a new subtype needs dedicated business handling.

## 9. MatchException when exhaustive at compile time but no longer exhaustive at runtime

The compiler checks the `switch` based on the types and subtypes visible at compile time. If the sealed hierarchy or enum changes later while the class containing the `switch` still uses old bytecode, a new value may match no label.

For example, a consumer is compiled when `Payment` has only `Cash` and `Card`. Later, the library adds `BankTransfer` and only the library is recompiled. If the old consumer receives a `BankTransfer`, the exhaustive `switch` can throw `MatchException`.

This can happen with:

- A `switch expression` made exhaustive over an enum or sealed hierarchy.
- An enhanced `switch statement` made exhaustive over a sealed hierarchy or enum.
- A pattern `switch` with record patterns whose type coverage structure changed between compile time and runtime.

The fix is to recompile the class containing the `switch` against the new hierarchy and deploy compatible artifacts. If compatibility with newer library versions must be maintained, design a `default` branch to handle unknown values intentionally.

Distinguish this error from `NullPointerException`: a `null` selector without `case null` throws `NullPointerException`, even when the `switch` is exhaustive in terms of type coverage.

## 10. Checklist when designing or reviewing a switch

- [ ] Determine whether it is a switch expression or a switch statement.
- [ ] For a switch statement, determine whether it is an enhanced switch.
- [ ] Verify all enum constants or permitted subtypes are covered when not using `default`.
- [ ] Do not use a guarded pattern as the sole covering branch for a type.
- [ ] Decide clearly whether `null` should be accepted or rejected.
- [ ] Use `default` when a fallback for unknown values is needed; omit `default` when you want the compiler to enforce handling each known subtype.
- [ ] When an enum or sealed hierarchy changes, rebuild consumers and test against the artifacts to be deployed.
- [ ] Verify that branches can terminate with a value or exception according to the switch kind.

## Official references

- [Java Language Specification 21 — 14.11.1.1 Exhaustive Switch Blocks](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11.1.1)
- [Java Language Specification 21 — 14.11.2 The Switch Block of a switch Statement](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11.2)
- [Java Language Specification 21 — 14.11.3 Execution of a switch Statement](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11.3)
- [Java Language Specification 21 — 15.28.1 The Switch Block of a switch Expression](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.28.1)
- [Java Language Specification 21 — 15.28.2 Run-Time Evaluation of switch Expressions](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.28.2)
- [Oracle Java 21 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/21/language/switch-expressions-and-statements.html)
- [Oracle Java 21 — Pattern Matching for switch Expressions and Statements](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html)
- [JEP 441: Pattern Matching for switch](https://openjdk.org/jeps/441)
