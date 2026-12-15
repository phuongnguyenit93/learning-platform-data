# Exhaustiveness with nested record patterns and generic records

## Objectives

In Java 21, the compiler can check the *exhaustiveness* of a switch expression that uses patterns. When writing a `switch` over a sealed hierarchy or record, this check can descend into nested record patterns to determine whether a branch covers every possible case of the data type.

With generic records, the compiler also needs to consider the static type of the selector and infer component types when a record pattern does not explicitly write type arguments. As a result, a `switch` that appears to list all record types may still not be exhaustive if nested patterns match only a subset of the data.

This lesson focuses on determining which patterns cover all values, combining nested record patterns with sealed types, and using generic record patterns in Java 21 switch expressions.

## 1. What is exhaustiveness?

A switch expression must handle every case that the compiler considers possible for the selector type. If a case is missing, the compiler reports an error immediately at compile time. Example of switching over a sealed interface:

```java
sealed interface Payment permits CashPayment, CardPayment {
}

record CashPayment(int amount) implements Payment {
}

record CardPayment(String lastFourDigits) implements Payment {
}

class PaymentDescription {
    static String describe(Payment payment) {
        return switch (payment) {
            case CashPayment cash -> "Cash: " + cash.amount();
            case CardPayment card -> "Card: " + card.lastFourDigits();
        };
    }
}
```

`Payment` is a sealed interface and permits only the two declared implementing types. The two `case` labels cover both `CashPayment` and `CardPayment`, so the switch expression is exhaustive without `default`.

If a new implementing type is added to the `permits` list, this `switch` must be revisited. Upon recompilation, the compiler can report a missing branch for the new type. This is a key benefit of combining sealed hierarchies with `switch`: data model changes can be caught right during compilation.

## 2. A record pattern can cover an entire record

A record pattern checks the record type and continues matching components in declaration order. A pattern covers an entire record only when the inner component patterns each cover all possible values of the corresponding component.

Example:

```java
record Point(int x, int y) {
}

class PointDescription {
    static String describe(Point point) {
        return switch (point) {
            case Point(var x, var y) -> "(" + x + ", " + y + ")";
        };
    }
}
```

`Point(var x, var y)` deconstructs both components. A `var` pattern accepts every value of the corresponding component, so this pattern covers all non-null `Point` values. The switch expression has only one branch yet is still exhaustive for the selector type `Point`.

You can use a type pattern for a component when you want to restrict which cases match. However, such a restricted pattern does not necessarily cover the entire record. For example, for a reference component that may be `null`, the type pattern `String text` does not match `null`.

```java
record Message(String text) {
}

class MessageDescription {
    static String describe(Message message) {
        return switch (message) {
            case Message(String text) -> "Content: " + text;
            case Message(var text) -> text == null ? "No content" : text;
        };
    }
}
```

The first branch handles cases where the `text` component is a non-null string. The second branch uses `var` to cover the remainder, including when the component is `null`. Thus, the two patterns combined cover all non-null `Message` values.

Note: `case null` on the `switch` handles a `null` selector; `Message(var text)` handles a non-null `Message` object whose `text` component is `null`. These are two different positions in the data graph.

## 3. Exhaustiveness must examine nested record patterns too

When a record contains another record, the compiler must check patterns at each level. Covering the outer record is not enough if a nested pattern inside matches only part of the component's values.

```java
record Point(int x, int y) {
}

record Rectangle(Point topLeft, Point bottomRight) {
}
```

The following pattern matches only a `Rectangle` whose two components are both `Point` instances:

```java
case Rectangle(
        Point(var leftX, var topY),
        Point(var rightX, var bottomY)) -> "Rectangle";
```

If `topLeft` or `bottomRight` is `null`, the nested `Point(...)` does not match. Therefore, you cannot merely see the name `Rectangle` in the `case` label and conclude that the pattern covers every `Rectangle`.

If you need to handle the case where both components are `Point` instances separately while still covering every `Rectangle`, you can add a more general record pattern:

```java
class RectangleDescription {
    static String describe(Rectangle rectangle) {
        return switch (rectangle) {
            case Rectangle(
                    Point(var leftX, var topY),
                    Point(var rightX, var bottomY)) ->
                    "Coordinates: " + leftX + ", " + topY + " to "
                            + rightX + ", " + bottomY;
            case Rectangle(var topLeft, var bottomRight) ->
                    "Rectangle with incomplete Point components";
        };
    }
}
```

The first pattern handles the specific case. The second pattern uses `var` for both components and therefore covers the remaining `Rectangle` cases, even when one of the components is `null`. As a result, the switch expression is exhaustive for the selector type `Rectangle`.

## 4. Combining nested record patterns with sealed hierarchies

A sealed hierarchy can consist of records that contain other data types. For a switch expression to be exhaustive, every permitted subtype must be covered and the record patterns for each subtype must not leave out any cases.

```java
import java.util.Objects;

sealed interface Expression permits Literal, Addition {
}

record Literal(int value) implements Expression {
}

record Addition(Expression left, Expression right) implements Expression {
    Addition {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");
    }
}

class ExpressionEvaluator {
    static int evaluate(Expression expression) {
        return switch (expression) {
            case Literal(var value) -> value;
            case Addition(
                    Literal(var left),
                    Literal(var right)) -> left + right;
            case Addition(var left, var right) -> evaluate(left) + evaluate(right);
        };
    }
}
```

The `switch` on `Expression` covers the two permitted subtypes:

- `Literal(var value)` is a general record pattern for `Literal`.
- `Addition(Literal(...), Literal(...))` handles the case where both operands are literals.
- `Addition(var left, var right)` handles all remaining `Addition` cases, including nested expressions.

The two components `left` and `right` are checked to be non-null in the compact constructor of `Addition`, matching the assumption of `evaluate`. If the model allows null components, you must define how null is handled in business logic; switch exhaustiveness on the selector type does not replace validating data inside records.

The example above also illustrates how a nested record pattern can optimize a specific structural case while a more general pattern keeps the `switch` exhaustive.

## 5. Guarded patterns do not automatically cover an entire type

A `when` guard adds a condition after a pattern matches. A guarded pattern covers only the values that satisfy the guard condition, so it cannot be assumed by default to be a general pattern for that type.

```java
record Score(int value) {
}

class ScoreDescription {
    static String describe(Score score) {
        return switch (score) {
            case Score(var value) when value >= 50 -> "Pass";
            case Score(var value) -> "Fail";
        };
    }
}
```

The first `Score(var value)` pattern has a guard and handles only scores of 50 or higher. When the guard returns `false`, the `switch` evaluates the next branch. The second branch is unguarded, so it covers all remaining `Score` values and makes the `switch` exhaustive.

If only the `case Score(var value) when value >= 50` branch were present, the switch expression would still miss scores below 50. The compiler cannot assume a guard is always true, even if the condition looks simple.

When a guard contains complex logic or method calls, it is even more important to have an unguarded branch or an appropriate `default` to guarantee every case is handled.

## 6. Generic records and component type inference

A record can declare type parameters just like a regular class:

```java
record Box<T>(T value) {
}
```

When the selector has type `Box<String>`, the compiler can infer the component type from the static type of the selector. Example:

```java
class GenericRecordPattern {
    static String describe(Box<String> box) {
        return switch (box) {
            case Box(var value) ->
                    value == null ? "No content" : value.toUpperCase();
        };
    }
}
```

In this method, the component type `T` is inferred as `String` because the selector has type `Box<String>`. Hence, `value` can call `toUpperCase()` without casting. The `var` pattern also accepts a `null` component value, so this single branch covers all non-null `Box<String>` values.

For records with multiple type parameters, inference is performed for each component:

```java
record Pair<L, R>(L left, R right) {
}

class GenericPairPattern {
    static String describe(Pair<String, Integer> pair) {
        return switch (pair) {
            case Pair(var left, var right) ->
                    left + " has count " + right;
        };
    }
}
```

In this example, `left` has static type `String` and `right` has static type `Integer`, based on the selector's type arguments. The record pattern does not need to repeat the type arguments when the compiler has enough information to infer them.

## 7. Type erasure and limits of runtime generic checks

Java uses type erasure for generics. Type argument information such as `String` or `Integer` is not preserved as a distinct runtime type for each `Box<T>` instance. Therefore, a regular type pattern cannot check whether an arbitrary object has the exact generic type `Box<String>` based solely on its runtime type.

For example, when receiving an `Object`, the pattern `Box(var value)` can determine that the object is a `Box` and extract the component, but it cannot by itself prove that the component is a `String`:

```java
class UnknownGenericRecord {
    static String describe(Object candidate) {
        return switch (candidate) {
            case Box(var value) -> String.valueOf(value);
            case null -> "null";
            default -> "Not a Box";
        };
    }
}
```

When the selector is `Object`, do not assume `value` has type `String`. If business logic requires string data, check the component after deconstruction:

```java
class ValidateGenericRecord {
    static String describe(Object candidate) {
        return switch (candidate) {
            case Box(var value) when value instanceof String text ->
                    "String: " + text;
            case Box(var value) -> "Other value: " + value;
            case null -> "null";
            default -> "Not a Box";
        };
    }
}
```

The `when` guard checks the component type at runtime and uses the `text` variable only after `instanceof` succeeds. The next `Box(var value)` branch handles other components. This separates static type inference for generic records from validating actual data received from untrusted sources.

Avoid raw types such as `Box` in new designs if generic type information can be preserved. Raw types lose compile-time type checking benefits and often require extra casting or re-validation.

## 8. Nested generic records

A generic record can contain another generic record. When patterns are nested, the compiler infers types from the selector's static type and the component structure:

```java
record Box<T>(T value) {
}

record Pair<L, R>(L left, R right) {
}

class NestedGenericRecordPattern {
    static String describe(Pair<Box<String>, Box<Integer>> pair) {
        return switch (pair) {
            case Pair(Box(var name), Box(var count)) ->
                    (name == null ? "(unnamed)" : name)
                            + ": " + count;
        };
    }
}
```

The selector's static type indicates that component `left` is `Box<String>` and `right` is `Box<Integer>`. The nested record patterns continue deconstructing each `Box`; therefore `name` has type `String` and `count` has type `Integer`.

`var` is used on the inner components so that `null` component values are also accepted. If replaced with a type pattern such as `String name`, the nested pattern matches only when the corresponding component is non-null and has a compatible type. In that case, an additional pattern covering the remaining case would be needed to make the `switch` exhaustive.

## 9. Null in the selector and null in a component

Two situations must be distinguished:

| Null location | Example | How to handle |
|---|---|---|
| Switch selector | `box == null` | Use `case null` if the switch should handle `null`; otherwise switching on a `null` reference selector throws `NullPointerException` |
| Record component | `new Box<String>(null)` | Use a `var` pattern to bind the component, or add an appropriate branch if a nested type pattern does not match `null` |

Example:

```java
class NullLocations {
    static String describe(Box<String> box) {
        return switch (box) {
            case null -> "Null selector";
            case Box(String text) -> "Component: " + text;
            case Box(var value) -> "Null component: " + value;
        };
    }
}
```

`case null` handles when `box` itself does not exist. `case Box(String text)` handles only a non-null `Box` with a non-null string component. `case Box(var value)` handles the remaining `Box` instances, including when the component is `null`. Thus, the `switch` clearly expresses the two different layers of nullability.

## 10. Exhaustiveness when a sealed hierarchy changes

The compiler determines the permitted subtypes of a sealed hierarchy based on the declarations visible during compilation. An exhaustive `switch` without `default` can be compiled into bytecode with a fallback branch that throws `MatchException` if a subtype unknown at compile time appears at runtime.

This situation can happen when a library defining a sealed hierarchy is updated independently of the application using it. After the library adds a permitted subtype, the application needs to be recompiled and retested to handle the new subtype. The compiler-generated fallback branch causes the program to fail clearly rather than continuing with an unhandled case.

For sealed APIs under your application's control, recompile dependent modules after modifying the `permits` list. If you need a stable business fallback when new types appear, you can add `default`, though doing so means the compiler will no longer force you to list each new subtype.

`MatchException` is distinct from `NullPointerException`: the former indicates a `switch` was considered exhaustive at compile time but had no matching branch at runtime; the latter typically occurs when the selector is `null` without `case null`.

## 11. Checklist for designing an exhaustive switch

When writing a switch expression with record patterns, check:

1. Is the selector a sealed hierarchy or record type for which the compiler can determine the cases to cover?
2. For a sealed hierarchy, does every permitted subtype have a corresponding branch?
3. For each record pattern, do the component patterns cover every value of the corresponding components?
4. Can a nested record pattern fail when a component is `null` or has another subtype?
5. Do patterns with a `when` guard have an unguarded branch or fallback for when the guard returns `false`?
6. For generic records, does the selector preserve enough type argument information for the compiler to infer component types?
7. Are you assuming type erasure allows checking `Box<String>` directly at runtime?
8. Are a `null` selector and a `null` component distinguished and handled according to the data contract?
9. When a sealed hierarchy changes, are dependent modules recompiled and retested?

## Conclusion

Switch exhaustiveness in Java 21 depends on covering all cases of the selector. With sealed hierarchies, every permitted subtype must be handled; with record patterns, each component and nested pattern must be examined. A `var` pattern is often useful when a general branch covering a component—including `null`—is needed. With generic records, the compiler infers component types from the selector's static type, while type erasure limits checking generic arguments at runtime. Distinguish `null` in the selector from `null` in components and add appropriate fallbacks so the `switch` is both exhaustive and faithful to the data contract.
