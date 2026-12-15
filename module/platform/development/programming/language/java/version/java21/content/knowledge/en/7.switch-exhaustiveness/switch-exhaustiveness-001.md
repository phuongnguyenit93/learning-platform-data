# Type coverage and exhaustiveness conditions for pattern switch

In Java 21, a `switch` with patterns must be checked to ensure that every value within the selector type's domain has a handling branch. The compiler does this using the concept of **type coverage**: determining which types are covered by the `case` labels, then comparing that against the static type of the selector expression.

Pattern matching for `switch` is a standard language feature as of Java 21, without needing to enable preview flags when compiling with release 21.

This rule is especially useful with sealed hierarchies. When a sealed type has a finite declared set of subtypes, the compiler can confirm that the `switch` has handled all branches. With open types, or when a pattern matches only part of the values, a catch-all branch such as `default` must be added.

## 1. What is an exhaustive switch?

A `switch` is considered exhaustive when its labels cover every case required by the language rules for the selector type. This is a static check at compile time, helping avoid situations where a valid value enters the `switch` without a matching branch.

Java 21 requires:

- A **switch expression** must be exhaustive because the expression must produce a value for every permitted case.
- A **switch statement that uses pattern labels** must also be exhaustive.
- A **traditional switch statement** that only uses constants such as integers or enums can still be non-exhaustive; if no label matches, the statement simply executes no branch.

Example of a non-exhaustive switch expression:

~~~java
static String describe(Object value) {
    return switch (value) {
        case String text -> text;
    };
}
~~~

The selector has type `Object`, so it can hold an object that is not a `String`. Having only a `String` pattern does not cover all values of `Object`; the compiler reports an error because the switch expression is not exhaustive.

It can be completed with `default`:

~~~java
static String describe(Object value) {
    return switch (value) {
        case String text -> text;
        default -> "another type";
    };
}
~~~

## 2. Type coverage of case labels

Type coverage describes the set of types that a `case` label can cover. When determining whether a `switch` is exhaustive, the compiler examines the static type of the selector and the coverage of all labels combined.

| Label form | Coverage and meaning |
|---|---|
| case String text | Covers non-null values of type String or a compatible subtype |
| case Object object | Covers all non-null values belonging to Object |
| case Point(var x, var y) | Covers every Point because all var component patterns match every component value |
| case Point(0, var y) | Matches only a Point whose x component equals 0; does not cover the entire Point type |
| case String text when !text.isBlank() | Matches only strings satisfying the guard condition; cannot be used to prove coverage of all Strings |
| default | Covers the remaining type cases; does not include null |
| case null | Handles the null value separately; does not add type coverage for reference types |

A type pattern `T t` covers non-null values whose type is compatible with `T`, including objects of subclasses of `T`. Therefore, if the selector has type `Object`, `case String text` covers only the values that are strings; other types still need a branch.

### Record patterns can cover an entire record type

A record pattern covers an entire record type only when the component patterns inside it also cover all possible values of the corresponding components.

~~~java
record Point(int x, int y) {}

static String describe(Point point) {
    return switch (point) {
        case Point(var x, var y) -> x + ", " + y;
    };
}
~~~

A `var` pattern matches every value of its component, so `Point(var x, var y)` covers the entire `Point` type.

By contrast, the following pattern matches only a subset of instances:

~~~java
case Point(0, var y) -> "on the y-axis";
~~~

`Point` instances with `x` different from `0` do not match this label. If the selector has type `Point`, you must add a pattern covering the remainder or a `default` label.

For nested records, the rule applies recursively. A nested component pattern may match only part of that component's values; in that case, the outer record pattern is likewise not considered to cover the entire record type.

## 3. Guards and their impact on coverage

A guard is written with the `when` keyword to attach an extra condition to a pattern:

~~~java
static String classify(Object value) {
    return switch (value) {
        case String text when !text.isBlank() -> "non-blank text";
        case String text -> "blank text";
        default -> "not a string";
    };
}
~~~

The first label handles only non-blank strings in the sense of `isBlank() == false`. Because the guard can evaluate to false, that label does not cover all `String` values. The subsequent `case String text` label handles the remaining strings, so the entire `String` type is covered.

When a guard is a constant expression with value `true`, the coverage rules can treat the pattern as unguarded. In the general case, treat any guard that can return `false` as a condition that narrows the set of values handled by the label.

Do not rely on guards to replace a catch-all branch. If every label has its own condition, check whether any value fails to satisfy all conditions and add an appropriate branch.

## 4. Sealed hierarchies help prove switch exhaustiveness

A `sealed` class or `sealed` interface restricts its direct subtypes using a `permits` clause (or an inferred list of subtypes when declared in the same compilation unit). The compiler can rely on this list to determine which type branches can occur.

~~~java
sealed interface Payment permits Cash, Card {}

record Cash(int cents) implements Payment {}
record Card(String lastFour) implements Payment {}

static String describe(Payment payment) {
    return switch (payment) {
        case Cash(var cents) -> "cash: " + cents;
        case Card(var lastFour) -> "card ending " + lastFour;
    };
}
~~~

The switch expression above is exhaustive because:

1. The selector type is `Payment`.
2. `Payment` permits only two direct subtypes: `Cash` and `Card`.
3. `Cash(var cents)` covers all of `Cash`; `Card(var lastFour)` covers all of `Card`.
4. The union of the two labels' coverage covers every case belonging to `Payment`.

There is no need to add `default` just to make this `switch` exhaustive. Listing the known subtypes also lets the compiler report an error if the hierarchy changes and the source code is recompiled without the `switch` handling the new subtype.

### Multi-level sealed hierarchies

The checking process can traverse multiple levels of sealed types. For example:

~~~java
sealed interface Expr permits Literal, BinaryExpr {}
record Literal(int value) implements Expr {}

sealed interface BinaryExpr extends Expr permits Add, Multiply {}
record Add(Expr left, Expr right) implements BinaryExpr {}
record Multiply(Expr left, Expr right) implements BinaryExpr {}
~~~

The following `switch` covers the leaf types that can occur:

~~~java
static int evaluate(Expr expr) {
    return switch (expr) {
        case Literal(var value) -> value;
        case Add(var left, var right) -> evaluate(left) + evaluate(right);
        case Multiply(var left, var right) -> evaluate(left) * evaluate(right);
    };
}
~~~

`BinaryExpr` is `sealed` and permits only `Add` and `Multiply`. When `Literal`, `Add`, and `Multiply` are all covered, type coverage covers all of `Expr`.

### Non-sealed branches in a hierarchy

A permitted subtype can be declared `non-sealed`. Other classes can then continue extending that branch. A pattern for the `non-sealed` type itself still covers its instances and its subtypes:

~~~java
sealed interface Message permits TextMessage, ExtensionMessage {}
record TextMessage(String text) implements Message {}
non-sealed class ExtensionMessage implements Message {}

static String route(Message message) {
    return switch (message) {
        case TextMessage(var text) -> text;
        case ExtensionMessage extension -> "extension";
    };
}
~~~

The two labels cover the two direct permitted subtypes. The `ExtensionMessage extension` label also covers any valid classes derived from that `non-sealed` branch.

## 5. Open types require a catch-all branch

With a non-sealed interface or class, the compiler cannot know all subtypes that may exist. Listing only a few current implementations is not enough to prove exhaustiveness:

~~~java
interface Payment {}
record Cash(int cents) implements Payment {}
record Card(String lastFour) implements Payment {}

static String describe(Payment payment) {
    return switch (payment) {
        case Cash(var cents) -> "cash: " + cents;
        case Card(var lastFour) -> "card: " + lastFour;
        default -> "other payment";
    };
}
~~~

`Payment` is an open interface, so another module could add an implementation. `default` handles the unlisted types.

If the data domain truly needs to be closed and you want the compiler to check every subtype, consider a sealed hierarchy. If the API is designed to be extended by external modules, `default` is usually the appropriate choice for fallback behavior.

## 6. `null` is handled separately

Type coverage and exhaustiveness of a pattern `switch` do not imply that `null` is handled. Type patterns do not match `null`, and the `default` label does not catch this value either. If the selector is `null` and there is no `null` label, the `switch` throws `NullPointerException`.

You can add a separate `null` branch:

~~~java
static String describe(Payment payment) {
    return switch (payment) {
        case null -> "no payment";
        case Cash(var cents) -> "cash: " + cents;
        case Card(var lastFour) -> "card: " + lastFour;
    };
}
~~~

Or combine `null` handling with the default branch:

~~~java
static String describe(Object value) {
    return switch (value) {
        case String text -> text;
        case null, default -> "no text";
    };
}
~~~

In the second example, `case null, default` handles both `null` values and every non-`String` type. If you want to distinguish the two situations, write `case null` and `default` as two separate labels.

## 7. Dominance: a broad label can make a later label unreachable

A `switch` does not only need to be exhaustive; its labels must also be reachable. If an earlier label already covers every case of a later label, the later label is considered dominated and the compiler reports an error.

Invalid example:

~~~java
static String describe(Object value) {
    return switch (value) {
        case Object object -> "some object";
        case String text -> text;
    };
}
~~~

`case Object object` already matches every non-null value, including every `String`. Therefore, `case String text` after it can never be selected. This can be fixed by placing the more specific label first:

~~~java
static String describe(Object value) {
    return switch (value) {
        case String text -> text;
        case Object object -> "some object";
    };
}
~~~

Similarly, place specific record patterns before a pattern that covers the entire record. The `default` label should also be placed last because it handles the remaining type cases.

## 8. Exhaustiveness with enums and type changes over time

With an enum, a switch expression can be exhaustive when it lists all constants of the enum:

~~~java
enum Status {
    NEW, RUNNING, DONE
}

static String label(Status status) {
    return switch (status) {
        case NEW -> "new";
        case RUNNING -> "running";
        case DONE -> "done";
    };
}
~~~

If an enum constant is added and the code is recompiled, the compiler will require updating any switch expression that lacks a branch for the new constant (or adding `default`). With sealed hierarchies, changing the list of permitted subtypes can likewise make a `switch` non-exhaustive on recompilation.

Exhaustiveness is a guarantee based on the type declarations visible to the compiler at compile time. When running binaries compiled at different times, an enum or sealed hierarchy may have changed; the old `switch` still needs an appropriate compatibility strategy. If fallback behavior is needed for new values from an independently upgraded library, consider adding an intentional `default`.

## 9. Checklist when designing a pattern switch

- [ ] Determine the static type of the selector; coverage is evaluated against this type.
- [ ] Verify that switch expressions and switch statements with pattern labels are exhaustive.
- [ ] For a sealed type, check every permitted subtype; if a subtype is also sealed, inspect its sub-branches.
- [ ] For a `non-sealed` branch, use a pattern for that branch itself if you want to cover derived classes as well.
- [ ] Ensure record patterns use total component patterns if you intend to cover the entire record type.
- [ ] Do not use a guard that can evaluate to `false` as proof that an entire type is covered.
- [ ] Handle `null` explicitly if business logic requires it; `default` does not handle `null`.
- [ ] Order specific patterns before general patterns to avoid dominance.
- [ ] Consider `default` when the selector belongs to an open API or when fallback behavior is needed as types evolve.

Type coverage turns the question "has the switch handled enough?" into a check based on static types and pattern structure. With sealed hierarchies, the compiler can prove coverage from the list of subtypes; with open types, guards, or record patterns that match only part of the data, additional catch-all branches must be designed so the `switch` handles all cases completely.
