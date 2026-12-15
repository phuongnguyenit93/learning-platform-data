# Pattern Matching for switch Finalized in Java 21

## 1. What is Pattern Matching for switch?

In Java 21, `switch` can check the type of a value using a **type pattern**, bind a variable of the corresponding type, and execute the matching branch. Pattern Matching for switch became an official (finalized) feature in Java 21 under JEP 441. When compiling and running on Java 21, there is no need to enable preview features.

When a selector has a general type such as `Object`, pattern switch combines type checking and handling into a single construct:

```java
static String describe(Object value) {
    return switch (value) {
        case String text -> "Text: " + text;
        case Integer number -> "Integer: " + number;
        case null -> "No value";
        default -> "Other type";
    };
}
```

At each branch, Java checks whether the selector value matches the pattern. If it matches, a pattern variable such as `text` or `number` is created with the declared type and can only be used within the scope of that corresponding branch.

Pattern switch can be used in both `switch` expressions and `switch` statements. A switch expression produces a value; a switch statement performs actions. Both support pattern labels, guarded patterns, and the `null` handling described in this lesson.

## 2. Type patterns in case labels

A type pattern has the form `Type variableName`. In a case label, Java checks whether the value is non-null and can be converted to the pattern type. When matched, the declared variable has that type.

```java
static String classify(Object value) {
    return switch (value) {
        case String text -> "String length: " + text.length();
        case Integer integer -> "Integer value: " + integer;
        case Number number -> "Other number: " + number;
        default -> "Unsupported value";
    };
}
```

In this example:

- `String text` matches only when the selector is a non-null `String`.
- `Integer integer` matches `Integer`.
- `Number number` matches `Number` values that have not been handled by an earlier branch, such as `Double` or `Long`.
- `default` handles other values that do not match any pattern.

Type patterns eliminate the need for manual casting inside the branch body. Inside the `case String text` branch, the compiler already knows that `text` is a `String`, so `length()` can be called directly.

### 2.1. Choosing an appropriate pattern type

The pattern type must be compatible with the selector type. For example, when the selector has type `Object`, patterns such as `String`, `Integer`, and `Number` can all be checked. If the selector already has a type too narrow to possibly be the declared pattern type, the compiler reports an incompatibility error.

Pattern switch in Java 21 primarily applies to selectors of reference types. Java 21 does not yet have primitive type patterns such as `case int number`; do not extrapolate this feature to checking primitive values directly. Primitive types can still be handled using constant cases consistent with Java's switch syntax.

For generics, use only pattern types that can be checked safely at runtime. For example, `List<?>` is suitable for checking, whereas `List<String>` cannot be checked directly in the usual way because the type argument `String` is erased at runtime and that type is not reifiable:

```java
static String describeCollection(Object value) {
    return switch (value) {
        case java.util.List<?> items -> "List with " + items.size() + " items";
        default -> "Not a list";
    };
}
```

## 3. Guarded patterns with `when`

Sometimes checking the type alone is not enough. We need to check an additional condition on the value that matched the pattern, such as an empty string, a positive number, or a specific state. Java 21 uses the `when` keyword to add a **guard** to a pattern label.

```java
static String describeText(String value) {
    return switch (value) {
        case null -> "No text";
        case String text when text.isBlank() -> "Blank text";
        case String text when text.length() > 20 -> "Long text";
        case String text -> "Text: " + text;
    };
}
```

A guarded pattern consists of a pattern and a guard condition:

```java
case String text when text.isBlank() -> "Blank text";
```

The processing order is:

1. Check whether the selector matches `String text`.
2. If the pattern matches, evaluate the guard expression `text.isBlank()`.
3. If the guard returns `true`, select that branch.
4. If the guard returns `false`, continue evaluating subsequent case labels.

A pattern variable declared in the pattern can be used in the guard. The guard must have result type `boolean`; keep guards short, readable, and free of side effects so that branch selection remains predictable.

In Java 21, write additional conditions using `when` immediately after the pattern. Variables declared in the pattern can be used directly in the guard expression.

## 4. Case ordering and dominance rules

Case ordering matters because a general pattern can cover every value that a subsequent specific pattern intends to match. Java refers to this situation as a **dominated pattern**. The compiler rejects a case that is completely covered by a preceding case because the later branch can never be selected.

Invalid example:

```java
static String classify(Number value) {
    return switch (value) {
        case Number number -> "Number";
        case Integer integer -> "Integer"; // Error: dominated by case Number
    };
}
```

`Integer` is a subclass of `Number`. If the value is an `Integer`, the preceding `Number number` case already matches, so the `Integer integer` case will never execute.

Place specific patterns before general patterns:

```java
static String classify(Number value) {
    return switch (value) {
        case Integer integer -> "Integer";
        case Number number -> "Other number";
    };
}
```

Guards also affect dominance checking. A guarded pattern whose condition is not a constant `true` does not cover every value of the pattern type, so a more general case can be placed after it:

```java
static String describe(Object value) {
    return switch (value) {
        case String text when text.length() > 10 -> "Long string";
        case String text -> "Other string";
        default -> "Other value";
    };
}
```

If you reverse the order and place `case String text` before the guarded pattern, the general branch covers every `String`, causing the subsequent guarded pattern to be dominated. Therefore, order narrow or conditional cases before broad ones.

## 5. Handling `null` in pattern switch

One point to remember is that **`default` does not match `null`**. When the selector is `null` and the switch has no `case null`, Java throws `NullPointerException` before executing normal branches, even when `default` is present.

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "Null value";
        case String text -> "Text: " + text;
        default -> "Other value";
    };
}
```

If an API allows `null` input, explicitly decide how to handle it using `case null`, such as returning a default result, recording a missing-data state, or throwing an appropriate business exception. If `null` is an invalid input, you can proactively throw an exception in this branch:

```java
static int lengthOf(Object value) {
    return switch (value) {
        case null -> throw new IllegalArgumentException("value is required");
        case String text -> text.length();
        default -> throw new IllegalArgumentException("value must be a String");
    };
}
```

A record pattern also does not match if the record selector itself is `null`. Whether a component inside the record can be `null` is a separate matter that depends on the corresponding component pattern.

## 6. Exhaustiveness: ensuring every case is handled

A switch expression must be **exhaustive**, meaning the compiler must determine that every possible value of the selector is handled by a case label. A switch statement that uses pattern labels is also an enhanced switch statement and must be exhaustive.

For a selector with an open type such as `Object`, `default` is usually required to cover unlisted values:

```java
static String describe(Object value) {
    return switch (value) {
        case String text -> "String";
        case Integer number -> "Integer";
        default -> "Other";
    };
}
```

With a `sealed` type, the compiler can determine the permitted subtypes and verify exhaustiveness without needing `default`.

```java
sealed interface Shape permits Circle, Rectangle {}

record Circle(double radius) implements Shape {}
record Rectangle(double width, double height) implements Shape {}

static double area(Shape shape) {
    return switch (shape) {
        case Circle(var radius) -> Math.PI * radius * radius;
        case Rectangle(var width, var height) -> width * height;
    };
}
```

Here, `Shape` permits only `Circle` and `Rectangle`; both are handled, so the switch expression is exhaustive. Record patterns also allow extracting each subtype's components directly.

If the hierarchy is later extended with a new subtype and the source code is recompiled, the compiler can point out which switches do not yet handle the new type. This is a major benefit of exhaustive switches when working with sealed hierarchies.

`default` is useful for open types or when a fallback branch is needed. However, if you are handling a sealed hierarchy and want the compiler to detect new subtypes, consider listing each subtype instead of using a catch-all `default`.

Exhaustiveness does not imply `null` handling. If `null` selectors must be supported, add `case null`; otherwise, a `null` selector still causes `NullPointerException`.

## 7. Combining type patterns, guards, and record patterns

Pattern switch can combine multiple kinds of patterns to express business rules based on data structure. For example, a billing system might receive multiple types of requests:

```java
sealed interface Payment permits CardPayment, CashPayment {}

record CardPayment(String cardToken, double amount) implements Payment {}
record CashPayment(double amount) implements Payment {}

static String validatePayment(Payment payment) {
    return switch (payment) {
        case null -> "Payment is required";
        case CardPayment(var token, var amount) when token != null && !token.isBlank()
                && amount > 0 -> "Card payment accepted";
        case CardPayment card -> "Invalid card payment";
        case CashPayment(var amount) when amount > 0 -> "Cash payment accepted";
        case CashPayment cash -> "Invalid cash payment";
    };
}
```

This example uses record patterns to extract components and `when` to check business conditions. The general cases `CardPayment card` and `CashPayment cash` handle objects of the same type that fail the guard in the preceding case. Both subtypes of the sealed interface are covered; `case null` handles a null selector.

In production code, monetary data types should use a decimal representation suited to business requirements, such as `BigDecimal`, and currency units should be clearly specified. The example above focuses on demonstrating pattern switch syntax rather than a complete monetary calculation model.

## 8. Pattern switch in statements and expressions

A switch expression returns a value and can be assigned, returned directly, or passed into another expression:

```java
static String category(Object value) {
    return switch (value) {
        case String text -> "text";
        case Number number -> "number";
        case null -> "null";
        default -> "other";
    };
}
```

A switch statement is suitable when each branch performs an action:

```java
static void logValue(Object value) {
    switch (value) {
        case null -> System.out.println("value is null");
        case String text -> System.out.println("text=" + text);
        case Number number -> System.out.println("number=" + number);
        default -> System.out.println("other value");
    }
}
```

With arrow rules (`->`), each branch has a clear scope and does not automatically fall through to the next branch. This is a readable way to write pattern switches and avoids the fall-through bugs common in switches that use colon-style statement groups.

## 9. Considerations when adopting pattern switch in applications

- **Keep guards simple**: guards should be fast, readable checks that do not mutate system state.
- **Order specific patterns before general patterns**: avoid dominated cases and make priority order clear to readers.
- **Decide on a `null` policy**: `default` does not handle `null`; use `case null` when explicit behavior is required.
- **Leverage sealed hierarchies**: list subtypes so the compiler checks exhaustiveness and supports safer data model changes.
- **Do not overuse `default`**: with a closed hierarchy, `default` can hide the fact that a new subtype is not yet handled.
- **Choose patterns checkable at runtime**: with generics, prefer reifiable types like `List<?>`; do not assume the JVM can check erased type arguments.
- **Do not confuse pattern switch with primitive patterns**: Java 21 supports pattern matching on reference types; primitive type patterns are outside the scope of the Java 21 language.
- **Use the proper language level**: configure the compiler and runtime to Java 21 to use the finalized feature without enabling preview.

## 10. Official references

- [Java SE 21 — Pattern Matching for switch](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html): how to use pattern switch, guards, `null`, and examples.
- [Java Language Specification, Java SE 21 — The switch Statement](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11): rules for switch statements, pattern labels, dominance, and exhaustiveness.
- [Java Language Specification, Java SE 21 — The switch Expression](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.28): rules for switch expressions.
- [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): scope and official status of the feature in Java 21.

Pattern Matching for switch helps express branching by type and data structure more clearly. When using it, keep four points in mind: the pattern type must be compatible with the selector, guards must express additional conditions, cases must not be dominated, and the switch must be exhaustive. At the same time, handle `null` as a distinct case so program behavior remains clear.
