# Using Record Patterns in `switch` Case Labels

In Java 21, you can place a record pattern directly in a `case` label of a `switch` to test a record type and extract its components in the same branch. This style enables structural data processing: the program checks the record, deconstructs its components, and can continue deconstructing nested records without manually calling accessors.

Record patterns and pattern matching for `switch` are both standard features in Java 21. You do not need to enable preview features or pass `--enable-preview` to compile the examples in this article.

## 1. Placing a Record Pattern in a `case` Label

A record pattern consists of the record type name followed by a list of component patterns. The number and order of components must match the record declaration.

```java
record Point(int x, int y) {}

static String describe(Object value) {
    return switch (value) {
        case Point(int x, int y) -> "Point(" + x + ", " + y + ")";
        case null -> "No point was supplied";
        default -> "A different value";
    };
}
```

At runtime, `switch` evaluates the selector expression `value`, then inspects the `case` labels in order of appearance. For `case Point(int x, int y)`, Java performs these steps:

1. Check that the value is not `null` and can match the record type `Point`.
2. Call the corresponding accessors to retrieve the two components `x` and `y`.
3. Test each component value against its corresponding pattern. In this example, `int x` and `int y` receive the component values matching their declared types.
4. If all component patterns match, the pattern variables `x` and `y` are initialized and the `case` branch is selected.

If the record type does not match or a component pattern does not match, Java continues checking the next label. If a record accessor completes abruptly, matching terminates by throwing `MatchException` with the original exception set as `cause`; this is a runtime failure and is not treated as a simple non-matching pattern.

### Distinguishing Type Patterns and Record Patterns

Both forms below test whether a value is a `Point`, but provide different levels of data access:

```java
static void useTypePattern(Object value) {
    switch (value) {
        case Point point ->
            System.out.println(point.x() + ", " + point.y());
        default ->
            System.out.println("Not a point");
    }
}

static void useRecordPattern(Object value) {
    switch (value) {
        case Point(int x, int y) ->
            System.out.println(x + ", " + y);
        default ->
            System.out.println("Not a point");
    }
}
```

`Point point` is a type pattern: the branch receives the entire object via the variable `point`. `Point(int x, int y)` is a record pattern: the branch receives the component values directly via the variables `x` and `y`. Do not place `case Point point` before `case Point(int x, int y)` in the same switch, because the first type pattern already covers every `Point` value and makes the subsequent record pattern dominated. Choose one of the two forms, or place a specific pattern before a general pattern when appropriate conditions apply.

## 2. Deconstructing Nested Records in `switch`

A record pattern can contain other record patterns. As a result, a single `case` label can inspect multi-level data structures and bring deeply nested components into the same processing branch.

```java
record Address(String city, String postalCode) {}
record Customer(String name, Address address) {}

static String describeCustomer(Object value) {
    return switch (value) {
        case Customer(
                var name,
                Address(var city, var postalCode)) ->
            name + " lives in " + city + " (" + postalCode + ")";
        case Customer(var name, Address address) when address == null ->
            name + " has no address";
        case Customer(var name, Address address) ->
            name + " has an address that does not match the first pattern";
        case null -> "No customer was supplied";
        default -> "Not a customer";
    };
}
```

In the first branch, the outer `Customer(...)` pattern extracts `name` and the `address` component. The nested `Address(var city, var postalCode)` pattern proceeds to test and deconstruct the address. If the `address` component is `null`, the `Address(...)` record pattern does not match; Java tries the next label.

The next two labels use the type pattern `Address address` directly in the component position. Because this pattern is unconditional for the `Address` component type, it can accept a `null` value in the context of a record pattern component. The `when address == null` guard can therefore handle the empty address case separately. The following label handles any remaining addresses. A record pattern on the outermost selector still does not match `null`, so a separate `case null` is used to handle a null selector.

`var` lets the compiler infer the pattern variable's type from the component type. For example, `var city` has type `String` and `var postalCode` also has type `String`; there is no need to repeat types when the record structure already defines them.

## 3. Combining Record Patterns with `when` Guards

Sometimes the record type and component structure are not enough to decide a branch. Java 21 lets you add a `when` guard after a pattern to check a Boolean condition on the newly created pattern variables.

```java
record Point(int x, int y) {}

static String classify(Point point) {
    return switch (point) {
        case Point(int x, int y) when x == y -> "On the diagonal";
        case Point(int x, int y) when x == 0 || y == 0 -> "On an axis";
        case Point(int x, int y) -> "An ordinary point";
        case null -> "No point";
    };
}
```

A guard is evaluated only after its corresponding record pattern matches. If the pattern does not match, the guard is not evaluated. If the pattern matches but the guard evaluates to `false`, Java continues checking the next `case` label. Thus, the final branch can handle points that do not satisfy the earlier two conditions.

Variables declared in the pattern can be used in the guard and in the body of that label. They are not in scope outside the corresponding `case` branch.

Do not use guard syntax from older preview releases. In Java 21, guards are written with the `when` keyword:

```java
case Point(int x, int y) when x == y -> "Diagonal";
```

## 4. Using Record Patterns in Switch Expressions and Switch Statements

Record patterns can appear in both switch expressions and switch statements.

### Switch expression returning a result

A switch expression returns a value, so every execution path must produce a result. If a branch needs multiple statements, use a block and `yield` to return that branch's result:

```java
record Rectangle(double width, double height) {}

static double area(Object value) {
    return switch (value) {
        case Rectangle(double width, double height) -> {
            double result = width * height;
            yield result;
        }
        case null -> 0.0;
        default -> throw new IllegalArgumentException("Not a rectangle");
    };
}
```

Here, the record pattern extracts `width` and `height` before computing the area. `yield` terminates the switch rule block and supplies the value for the switch expression. A short expression can be used directly after `->` if the branch needs only a single calculation.

### Switch statement performing an action

A switch statement is typically used when each branch needs to perform one or more actions without returning a value:

```java
record Point(int x, int y) {}

static void print(Object value) {
    switch (value) {
        case Point(int x, int y) ->
            System.out.println("Coordinates: " + x + ", " + y);
        case null ->
            System.out.println("Point is null");
        default ->
            System.out.println("Unsupported value");
    }
}
```

Prefer switch rules with `->` so that each branch is an independent unit. Java 21 still supports colon-separated `case` label groups (`:`), but pattern variables are scoped only to the corresponding statement group and the compiler forbids execution paths that could fall through to a label leaving pattern variables uninitialized.

## 5. Handling `null` in Selector and Components

Null must be considered in two separate places: the `switch` selector value and component values inside a record.

### When the switch selector is null

A record pattern does not match `null`. If the selector is `null` and the switch block has no `case null` label, Java throws `NullPointerException`. A standalone `default` label does not handle `null`.

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "null value";
        case Point(int x, int y) -> "point: " + x + ", " + y;
        default -> "other value";
    };
}
```

Java 21 also allows combining `null` with `default` in the same label:

```java
return switch (value) {
    case Point(int x, int y) -> "point";
    case null, default -> "null or another type";
};
```

`case null` can only be combined with `default`, not with a pattern or another case constant. If you need to handle `null` separately, use a standalone `case null` label.

### When a component inside a record is null

A nested record pattern such as `Address(var city, var postalCode)` does not match when the `address` component is `null`. If you need to detect this case, you can use an unconditional type pattern for the component's exact type and then check the value with a `when` guard, as in the `Customer` example earlier.

Key differences to remember:

- A record pattern on the outermost selector never matches `null`.
- A nested record pattern also does not match when the corresponding component value is `null`.
- An unconditional type pattern appearing directly in a component position can be null-matching under Java 21's record pattern rules; this allows binding a null component to a pattern variable and checking it in a guard.

## 6. Case Label Order and Dominance Errors

Java evaluates labels from top to bottom. If an earlier label already covers all values that a later label could match, the later label is *dominated* and the program fails to compile.

The following example is invalid:

```java
static String classify(Object value) {
    return switch (value) {
        case Point(var x, var y) -> "Any point";
        case Point(int x, int y) when x == y -> "Diagonal point"; // compile-time error
        default -> "Other";
    };
}
```

`Point(var x, var y)` can match any `Point`, so the second branch can never be selected. Place specific or guarded patterns before general patterns:

```java
static String classify(Object value) {
    return switch (value) {
        case Point(int x, int y) when x == y -> "Diagonal point";
        case Point(int x, int y) -> "Any other point";
        default -> "Other";
    };
}
```

A broad type pattern can also dominate a subsequent record pattern. For example, if `case Shape shape` appears before `case Circle(double radius)`, the `Circle(...)` label can never be selected because every `Circle` is also a `Shape`.

Guarded patterns are generally not used to establish dominance because the compiler cannot determine the value of every guard expression in general. Even so, place branches with specific conditions before unguarded branches, followed by general patterns. Put `default` at the end so the order stays readable and does not shadow specific branches.

## 7. Ensuring Switch Exhaustiveness

A switch expression must always be exhaustive: the switch block must cover all possible non-null values of the selector type. A switch statement that uses pattern labels or a `null` label must also be exhaustive in Java 21. Exhaustiveness is a compile-time type-coverage check; it does not automatically handle a `null` selector. If the selector can be `null`, add `case null` or use `case null, default` to avoid `NullPointerException`.

Exhaustiveness can be ensured in one of the following ways:

- Add `default` to handle any unlisted values.
- Use `case null, default` if you want to handle both `null` and all remaining values in one branch.
- If the selector has a sealed type, list all permitted subtypes and their corresponding patterns so the compiler can prove the switch covers the entire hierarchy.

Example with a sealed hierarchy:

```java
sealed interface Shape permits Circle, Rectangle {}
record Circle(double radius) implements Shape {}
record Rectangle(double width, double height) implements Shape {}

static double area(Shape shape) {
    return switch (shape) {
        case Circle(double radius) -> Math.PI * radius * radius;
        case Rectangle(double width, double height) -> width * height;
    };
}
```

Because `Shape` permits only the two records `Circle` and `Rectangle`, the two record patterns cover all permitted subtypes. Therefore, `default` is not needed for exhaustiveness. If the hierarchy is extended later, recompile the class containing the switch so the compiler checks the new subtypes. If the hierarchy changes while an older switch class has not been recompiled, a new unmatched value can cause `MatchException` to be thrown at runtime.

Note: traditional switch statements using only `case` constants for legacy selector types are not required to be exhaustive. The exhaustiveness requirement applies to switch expressions and enhanced switch statements, meaning switch statements with pattern labels or a `null` label (or selectors belonging to the expanded set of types per the specification).

## 8. Generic Record Patterns and Type Inference in `switch`

Java 21 can infer the type arguments of a generic record pattern from the selector type. This avoids repeating type arguments when they are already determined by the input variable.

```java
record Box<T>(T value) {}

static String describeBox(Box<String> box) {
    return switch (box) {
        case Box(var value) -> "Box contains: " + value;
        case null -> "No box";
    };
}
```

Because the selector has type `Box<String>`, the compiler infers `Box(var value)` as `Box<String>` and the type of `value` as `String`. A record pattern must still satisfy type-safety rules; a specific type argument cannot be used if the check requires an unchecked conversion.

## 9. Common Errors When Using Record Patterns in `switch`

| Symptom | Cause | How to Fix |
|---|---|---|
| Fails to compile due to wrong component count | Pattern does not have the right number of components or order does not match record header | Check the record declaration and write all patterns in exact order |
| Fails to compile due to dominated label | A broader pattern appeared earlier and covers the later branch | Move specific or guarded patterns earlier |
| `NullPointerException` when selector is null | Missing `case null` label; `default` does not catch null | Add `case null` or use `case null, default` |
| Switch expression or pattern switch statement not exhaustive | Does not cover all possible types | Add `default` or list all subtypes of a sealed hierarchy |
| Nested record branch not selected | Component is null or does not match nested type/pattern | Check null and component type; add a separate branch if needed |
| `MatchException` during matching | Record accessor threw an error or sealed hierarchy changed after compile | Check the accessor and cause; recompile the switch after hierarchy changes |

When designing a multi-branch switch, check both the data structure and the label order. A syntactically valid pattern can still never be selected if a broader pattern is placed before it.

## 10. Steps for Designing a Pattern Switch

When converting an `if/else instanceof` chain into a switch with record patterns, you can follow these steps:

1. Identify the selector type and the record types that the logic needs to handle.
2. Choose a record pattern when a branch needs the components directly; use a type pattern if the branch needs the whole object.
3. For nested data, place the corresponding record pattern in the component position and clearly decide the behavior when the component is `null`.
4. Put business conditions in `when` guards, using the pattern variables declared in the same label.
5. Order specific and guarded patterns before general patterns to avoid dominance.
6. Ensure switch expressions or enhanced switch statements are exhaustive; handle a null selector explicitly if the input can be null.
7. Compile and test on Java 21, including non-matching cases, null components, null selectors, and branches where guards evaluate to `false`.

## Conclusion

Record patterns in `case` labels allow a `switch` to test record types and deconstruct components right at the processing branch. Java 21 adds support for nesting patterns, combining `when` guards, handling null, and checking exhaustiveness for enhanced switches. To keep switches maintainable, choose the appropriate pattern level, place specific branches before general ones, specify null-handling behavior clearly, and ensure every possible value is covered.

## References

- [Java Language Specification, Java SE 21 — The switch Statement (§14.11)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html)
- [Java Language Specification, Java SE 21 — Patterns (§14.30)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html)
- [Oracle Java SE 21 — Pattern Matching for switch Expressions and Statements](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html)
- [Oracle Java SE 21 — Record Patterns](https://docs.oracle.com/en/java/javase/21/language/record-patterns.html)
- [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441)
- [JEP 440 — Record Patterns](https://openjdk.org/jeps/440)
