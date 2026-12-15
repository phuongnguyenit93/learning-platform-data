# Switch Statements and Switch Expressions When Using Patterns

In Java 21, Pattern Matching for `switch` became a stable feature (JEP 441). A `case` branch can check the type of a value using a type pattern or destructure a record using a record pattern, and then immediately use the bound variables inside that branch. The same capability can be used in a `switch statement` to perform actions or in a `switch expression` to produce a value.

Within the scope of `JAVA_VERSION_JAVA21` (Java 21), the goal is to choose the right form of switch for the processing flow, write readable branches, and ensure that all required cases are covered. The examples below use syntax stabilized in Java 21; no preview flag is needed.

## How do patterns in switch work?

Traditional switches typically select branches based on constants such as integers, strings, or enums. Pattern matching expands how branches are selected: each `case` label can check the selector's type and bind that value to a variable of the appropriate type.

```java
static String describe(Object value) {
    return switch (value) {
        case String text -> "String with " + text.length() + " characters";
        case Integer number -> "Integer: " + number;
        case null -> "No value";
        default -> "Other data type";
    };
}
```

`case String text` matches only when the value is a `String`; inside the branch, the variable `text` already has type `String`. Similarly, `number` has type `Integer`. If a branch does not match, the switch evaluates subsequent branches. `default` handles values that do not match any preceding labels.

A pattern can be a record pattern. For example, given `record Point(int x, int y) {}`, the label `case Point(var x, var y)` both checks the `Point` type and extracts the two components into variables `x` and `y`. Nested record patterns can also be used in a `case` label to destructure multi-level structures.

## Choosing between switch statement and switch expression

Both forms of switch can use the same patterns, but their purposes differ:

| Criterion | Switch statement | Switch expression |
| --- | --- | --- |
| Purpose | Perform actions or change state | Compute a value from the selector |
| Branch syntax | Usually uses `->` with a single statement or a block | Uses `->` with an expression or a block that produces a value |
| Return value | Does not produce a value for an enclosing expression | Every branch must produce a compatible value |
| Multi-statement block | Write actions inside a block | Use `yield` to supply a value for the switch expression |
| When appropriate | Logging, updating state, calling services, or orchestrating actions | Transforming data, creating messages, computing results, or selecting values |

### Using a switch statement to perform actions

Suppose a system receives a payment result and needs to update different components depending on the result type:

The names `ledger`, `notification`, `reviewQueue`, and `auditLog` below represent services already provided by the application.

```java
sealed interface PaymentResult
        permits Paid, Rejected, NeedsReview {}

record Paid(String transactionId) implements PaymentResult {}
record Rejected(String reason) implements PaymentResult {}
record NeedsReview(String caseId) implements PaymentResult {}

static void process(PaymentResult result) {
    switch (result) {
        case null -> System.out.println("Missing payment result");
        case Paid(var transactionId) ->
                ledger.recordSuccess(transactionId);
        case Rejected(var reason) ->
                notification.sendFailure(reason);
        case NeedsReview(var caseId) -> {
            reviewQueue.enqueue(caseId);
            auditLog.record("Payment needs review: " + caseId);
        }
    }
}
```

This is a switch statement because each branch performs an action and does not need to produce a value for an outer expression. The `NeedsReview` branch has multiple statements, so it is placed inside a block. With arrow rules (`->`), each branch is an independent unit and does not automatically fall through to the next branch; there is no need to write `break` at the end of a branch.

Because `PaymentResult` is sealed and the switch lists all permitted subtypes, this switch covers all non-`null` values. `case null` handles the empty value separately. If a new subtype is later added to the hierarchy without updating the switch, the compiler will report that the switch is no longer exhaustive upon recompilation.

### Using a switch expression to produce a value

If the same payment result needs to be converted into a message, a switch expression directly expresses the relationship between the result type and the output value:

```java
static String message(PaymentResult result) {
    return switch (result) {
        case null -> "No payment result yet";
        case Paid(var transactionId) ->
                "Payment succeeded: " + transactionId;
        case Rejected(var reason) ->
                "Payment rejected: " + reason;
        case NeedsReview(var caseId) ->
                "Payment needs review: " + caseId;
    };
}
```

A switch expression is an expression, so its result can be returned with `return`, assigned to a variable, or passed as an argument. Every branch must provide a value compatible with the result type of the switch expression. When branches need multiple operations before producing a value, use a block and `yield`:

```java
static String message(PaymentResult result) {
    return switch (result) {
        case null -> "No payment result yet";
        case Paid(var transactionId) ->
                "Payment succeeded: " + transactionId;
        case Rejected(var reason) -> {
            String normalized = reason.strip();
            yield "Payment rejected: " + normalized;
        }
        case NeedsReview(var caseId) ->
                "Payment needs review: " + caseId;
    };
}
```

`yield` supplies the block's value to the switch expression. It is not equivalent to `return`: `return` exits the method, whereas `yield` only terminates the switch expression's block branch and returns the result for that expression.

## Using type patterns and record patterns in the same switch

A switch can combine multiple kinds of labels, including constants, type patterns, and record patterns. This is useful when an API accepts a general input but the application needs to process it according to specific structures.

```java
record User(String name, String email) {}
record Order(String code, User customer, long totalInCents) {}

static String summary(Object value) {
    return switch (value) {
        case null -> "No data";
        case Order(String code, User(var name, var email), var total) ->
                "Order " + code + " by " + name
                        + " (" + email + "), total " + total;
        case User(var name, var email) ->
                "User " + name + " (" + email + ")";
        case String text -> "Text: " + text;
        case Integer number -> "Number: " + number;
        default -> "Unsupported data";
    };
}
```

The `Order(...)` label also destructures the nested customer record inside. Bound variables are scoped only to their corresponding branch. As a result, there is no need for manual casting or repeated accessor calls after checking the type.

In practice, if the selector already has a concrete type and the cases differ only by state, an enum or simple conditions may suffice. Pattern switch shines when branches depend on the runtime type or data structure of the value.

## Adding conditions with a `when` guard

Sometimes the data type alone is not enough to decide the branch. A `when` guard adds a condition after the pattern has matched:

```java
static String classify(Object value) {
    return switch (value) {
        case null -> "No data";
        case String text when text.isBlank() -> "Empty or whitespace-only string";
        case String text -> "String: " + text;
        case Integer number when number >= 0 -> "Non-negative number: " + number;
        case Integer number -> "Negative number: " + number;
        default -> "Other type";
    };
}
```

The evaluation order of a guarded branch is:

1. Check whether the value matches the pattern.
2. If the pattern matches, bind the variables such as `text` or `number`.
3. Evaluate the `when` condition using the newly bound variables.
4. If the guard is true, execute the branch; if false, continue evaluating the next branch.

A guard should express a concise business condition. If the condition is long, involves multiple checks, or is reused in multiple places, extract it into a clearly named method.

A guard does not implicitly cover all values of that type. For example, `case String text when text.length() > 5` matches only a subset of `String` values. If the switch must be exhaustive, there must be an additional branch covering the remaining strings, such as `case String text`, or an appropriate general branch.

## Handling `null` and `default`

Pattern switch has specific rules for `null`:

- A type pattern such as `case String text` does not match `null`.
- `default` does not handle `null`.
- If the selector is `null` and the switch has no `case null` label, the switch throws `NullPointerException` at runtime.
- You can use `case null` to handle empty input explicitly, or proactively ensure the selector is non-null before entering the switch.

Example:

```java
static String safeLabel(Object value) {
    return switch (value) {
        case null -> "No value";
        case String text -> text;
        default -> "Not a string";
    };
}
```

Here, `default` covers every non-`null` value that does not match `String`; `case null` is a separate branch. If the input contract requires non-null, `Objects.requireNonNull(value)` can be used before the switch to fail immediately at the appropriate boundary.

## Exhaustiveness: ensuring all cases are covered

A switch expression must always be exhaustive: the compiler must determine that every possible value of the selector is handled. A switch statement using pattern labels must also be exhaustive. This is an important point when designing pattern switches, especially with sealed hierarchies.

With a sealed hierarchy, the compiler knows the permitted direct subtypes. If the branches cover all of those subtypes, `default` is not needed:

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

When a new permitted subtype is added, such as `Triangle`, the compiler can detect that the switch above does not yet handle the new type. Do not mechanically add `default` if the goal is for the compiler to remind you to update logic when the sealed model changes.

For open types such as `Object` or a regular interface whose set of implementations is not closed, use `default` to cover unknown types:

```java
static String typeName(Object value) {
    return switch (value) {
        case String text -> "String";
        case Integer number -> "Integer";
        default -> "Other type";
    };
}
```

Compile-time exhaustiveness does not imply `null` handling. A switch with `default` can still throw `NullPointerException` if the selector is `null` and there is no `case null`.

## Branch ordering and dominance rules

Broad patterns can cover narrower patterns. If a broad branch is placed first, a narrower branch after it may never execute and will be rejected by the compiler as *dominated*.

For example, `CharSequence` includes `String`. Thus, placing `case CharSequence text` before `case String text` causes the `String` branch to be completely covered by the first branch. Place specific branches before general branches:

```java
static String kind(Object value) {
    return switch (value) {
        case null -> "null";
        case String text -> "String";
        case CharSequence text -> "CharSequence other than String";
        default -> "Other type";
    };
}
```

Some principles when ordering branches:

- Place specific patterns before general patterns that could cover them.
- Place guarded branches before unguarded branches of the same pattern so special conditions have a chance to be evaluated first.
- If an unguarded branch already covers a pattern, a similar pattern branch afterward may be considered unreachable.
- Place `default` at the end for readability and to avoid shadowing specific branches.

For example, `case String text` placed before `case String text when text.isBlank()` makes the guarded branch dominated. Swap the order to check blank strings first, then handle all remaining strings.

## Choosing between pattern switch and alternatives

| Problem | Suitable approach |
| --- | --- |
| Select an action by data type or record | Pattern switch statement |
| Convert multiple input types into one result | Pattern switch expression |
| Classify by an enum or a few constants | A traditional switch is usually clear enough |
| A single simple condition on one variable | `if` may be more concise |
| Each type has its own behavior and the hierarchy expands frequently | Polymorphism via methods may be easier to maintain |
| Sealed hierarchy needing to force handlers to update when new types are added | Exhaustive pattern switch, avoiding unnecessary `default` |

Do not convert every `if/else` chain into a switch just because Java 21 supports patterns. Choose switch when the branches are parallel cases of the same value and placing them side by side clarifies the processing rules.

## Workflow for applying in a Java 21 project

1. **Identify the purpose.** If actions are needed, choose a switch statement; if a result value is needed, choose a switch expression.
2. **Choose patterns based on data.** Use type patterns for object types; use record patterns when record components need to be extracted.
3. **List valid cases.** If using a sealed hierarchy, check the permitted subtypes and decide whether a `default` branch is needed.
4. **Handle null explicitly.** Use `case null` if null is a possible input; otherwise, validate before the switch.
5. **Add guards intentionally.** Use `when` for conditions depending on bound variables and ensure there are branches covering values rejected by the guard.
6. **Check dominance.** Place specific patterns before broad patterns and guards before unguarded branches of the same type.
7. **Check all branches.** A switch expression must produce a value for every case; a switch statement with pattern labels must also be exhaustive. For sealed types, recompile after changing the subtype list.
8. **Compile with the right target.** Use JDK 21 or configure `--release 21` to ensure syntax and APIs are verified against Java 21.

Pattern matching in switch places type checking, data destructuring, and corresponding actions in one place. Switch statements fit effectful processing; switch expressions fit transformations into results. When combined with sealed hierarchies, explicit `null` handling, and proper pattern ordering, code benefits from stronger completeness checking and becomes easier to maintain.
