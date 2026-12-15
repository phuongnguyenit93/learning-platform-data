# Guards with when to Add Business Conditions

In a pattern switch, a pattern specifies the structure or data type that a value must match. However, matching the type alone is sometimes not enough: the program also needs to check a business condition, such as a string being non-empty, an amount exceeding a threshold, or an order status being `PAID`.

Java 21 lets you add such conditions using a guard with the `when` keyword immediately after the pattern in a `case` label. A guarded pattern label matches only when both the pattern and the guard succeed. As a result, multiple handling branches can be described directly in `switch`, with clear conditions and type-safe pattern variables.

## 1. Guard syntax with when

Basic structure:

```java
case Pattern patternVariable when booleanExpression -> result;
```

Where:

- `Pattern` defines the type or structure that the selector value must match.
- `patternVariable` is the variable bound when the pattern succeeds; its name and declaration form depend on the pattern.
- `when` introduces the guard, i.e., the additional condition expression.
- `booleanExpression` determines whether the `case` label is selected after the pattern matches.

Example:

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "No value";
        case String text when text.isBlank() ->
            "Empty or whitespace-only string";
        case String text when text.length() >= 20 ->
            "Long string";
        case String text ->
            "Regular string";
        default ->
            "Other data type";
    };
}
```

When the selector is a String:

1. Java tests the `String text` pattern.
2. If the pattern matches, the variable `text` is bound and the guard `text.isBlank()` is evaluated.
3. If the guard is true, the first branch is selected.
4. If the guard is false, Java continues evaluating the next `case` label.
5. The unguarded `case String text` label handles the remaining strings.

A guard does not replace a pattern. The pattern verifies the type; the guard adds a condition to decide the handling branch.

## 2. Evaluation order of patterns and guards

`case` labels are evaluated in the order they appear in the `switch` block. For a guarded pattern label, evaluation proceeds as follows:

1. Evaluate the pattern against the selector value.
2. If the pattern does not match, skip the guard and evaluate the next label.
3. If the pattern matches, bind the pattern variables and evaluate the guard.
4. If the guard is true, select the current branch.
5. If the guard is false, continue evaluating subsequent labels.

Example with an integer type:

```java
static String classify(Integer value) {
    return switch (value) {
        case null -> "No value";
        case 0 -> "Zero";
        case Integer number when number < 0 -> "Negative number";
        case Integer number -> "Positive number";
    };
}
```

Cases are handled in sequence:

| Value | Selected label |
|---:|---|
| `null` | `case null` |
| `0` | `case 0` |
| `-5` | `case Integer number when number < 0` |
| `12` | `case Integer number` |

The guard `number < 0` is evaluated only after the selector has matched type `Integer`. For negative numbers, the guard is true and the corresponding branch is selected. For positive numbers, the guard is false, so Java proceeds to the unguarded `Integer number` pattern.

This example also shows that constant labels such as `case 0` should be placed before the general pattern `case Integer number`. If the general pattern appears first, it can cover values that the constant label intends to handle.

## 3. Pattern variables in guards

Variables declared by a pattern can be used immediately in the guard and in the body of the corresponding `case` branch.

```java
static String validate(Object value) {
    return switch (value) {
        case null -> "Null value";
        case String text when !text.isBlank()
                && text.length() <= 40 ->
            "Valid: " + text.strip();
        case String text when text.isBlank() ->
            "Must not be blank";
        case String text ->
            "String exceeds allowed length";
        default ->
            "Value must be a String";
    };
}
```

In the first guard, `text` already has type `String`, so `isBlank()`, `length()`, and other String methods can be called without casting.

The `&&` operator in the example is a logical operator inside the guard expression. It leverages short-circuit evaluation: if `!text.isBlank()` is `false`, Java does not need to evaluate the length condition.

The scope of a pattern variable covers only the guard and handler of the corresponding label. You cannot use the `text` variable from one `case` label in another label or after the entire `switch` statement.

## 4. Using guards to express business conditions

Guards are useful when a single data type can be divided into multiple groups by business conditions. Instead of creating multiple subclasses just to distinguish states, a program can keep the data type intact and express conditions right at the `case` label.

Request routing example:

```java
record Request(String type, int payloadSize) {}

static String route(Object input) {
    return switch (input) {
        case null -> "Null input";
        case Request request
                when "PAYMENT".equals(request.type())
                && request.payloadSize() > 100_000 ->
            "Route to large payment processor";

        case Request request
                when "PAYMENT".equals(request.type()) ->
            "Route to standard payment processor";

        case Request request
                when request.payloadSize() == 0 ->
            "Request has no data";

        case Request request ->
            "General request handler";

        default ->
            "Input is not a Request";
    };
}
```

All branches start from the same `Request` type, but the guards split cases by request type and payload size. The final general branch serves to handle Requests that do not satisfy the preceding conditions.

In real applications, a guard condition should represent a clear classification check. If an expression becomes long or contains multiple business rules, you can move the check into a clearly named method, such as `isLargePayment(request)`, and call that method in the guard.

## 5. Guards combined with record patterns

A guard can follow a record pattern. Variables bound by component patterns can be used directly in the guard to check the record's fields.

```java
record Order(String status, long total) {}

static String summarize(Object value) {
    return switch (value) {
        case null -> "No data";
        case Order(String status, long total)
                when status.equals("PAID") && total >= 1_000_000 ->
            "Paid high-value order";

        case Order(String status, long total)
                when status.equals("PAID") ->
            "Paid order";

        case Order(String status, long total) ->
            "Unpaid order";

        default ->
            "Data is not an Order";
    };
}
```

In the first label:

- `Order(String status, long total)` matches an `Order` record and binds two components.
- `status` has type `String`, and `total` has type `long`.
- The guard checks both payment status and total amount simultaneously.
- When the guard is true, the branch handling paid high-value orders is selected.

If the first guard is false while the record pattern still matches, Java evaluates the next Order label. Thus, the same record structure can be classified according to multiple rules without rewriting type-checking statements outside `switch`.

Note: the component pattern `String status` matches only when the component value is a String. If the `status` component is `null`, this record pattern does not match; the guard `status.equals(...)` will not be evaluated. If the model allows a null status, decide explicitly how to handle it using an appropriate component pattern or fallback branch.

## 6. Case label ordering, dominance, and guards

Label ordering directly affects which branch is selected. Java also enforces dominance rules to detect labels that can never be selected because they are already covered by an earlier label.

There are three important practical principles:

1. Place specific constant labels before general patterns that could cover them.
2. Place guarded patterns before unguarded patterns of the same type or broader patterns that could handle the remainder.
3. Place general unguarded patterns after specific cases.

Reasonable order example:

```java
static String describe(Integer value) {
    return switch (value) {
        case null -> "null";
        case 1 -> "one";
        case Integer number when number > 0 -> "positive number other than one";
        case Integer number -> "non-positive number";
    };
}
```

If `case Integer number` is written before `case 1`, the `case 1` label is covered by the preceding general pattern and the compiler reports a dominance error. This unguarded pattern matches every non-null Integer value, including 1.

A guarded pattern can precede a general pattern because the guard can be false, allowing remaining values to continue being evaluated:

```java
static String describeText(Object value) {
    return switch (value) {
        case null -> "null";
        case String text when text.isBlank() -> "Blank string";
        case CharSequence sequence -> "Character sequence data";
        default -> "Other type";
    };
}
```

If the value is a blank String, the first label matches. If it is a non-blank String, the guard is false and the `CharSequence` label handles that value. Other types implementing `CharSequence` are also handled by the second branch.

Conversely, placing an unguarded `case CharSequence sequence` before `case String text` causes the subsequent String label to be dominated because every String is a CharSequence.

### 6.1. Why place constant labels before guarded patterns?

Guards often contain runtime expressions whose outcome the compiler cannot fully prove for every value. Therefore, the compiler does not necessarily report an error when a constant label appears after a guarded pattern that might match that value.

For example, the following code can cause the `case 1` label never to execute when the first guard is true:

```java
static String describeNumber(Integer value) {
    return switch (value) {
        case null -> "null";
        case Integer number when number > 0 -> "positive number";
        case 1 -> "one";
        case Integer number -> "other number";
    };
}
```

With the value 1, the guard `number > 0` is true and the first branch is selected. The subsequent `case 1` label never gets a chance to handle this value. Placing the specific constant label before the guard makes the intent clearer:

```java
static String describeNumber(Integer value) {
    return switch (value) {
        case null -> "null";
        case 1 -> "one";
        case Integer number when number > 0 -> "positive number other than one";
        case Integer number -> "other number";
    };
}
```

This is an ordering rule for predictable and maintainable code, even when the compiler does not detect every case where a guard makes a later label unreachable.

## 7. False guards and switch exhaustiveness

A guard only adds a condition to a pattern. If the pattern matches but the guard returns `false`, that label does not handle the value; Java continues searching for another label.

Therefore, a guarded pattern does not automatically cover every value of its type. In Java 21, a pattern switch block using pattern labels or null labels must be exhaustive; for a switch expression, the selected branch must also produce a value or complete abruptly with an action such as `throw`.

Example:

```java
sealed interface Payment permits CardPayment, CashPayment {}

record CardPayment(long amount) implements Payment {}
record CashPayment(long amount) implements Payment {}

static String describePayment(Payment payment) {
    return switch (payment) {
        case null -> "No payment information";
        case CardPayment card when card.amount() > 0 ->
            "Card payment with positive amount";
        case CardPayment card ->
            "Card payment with non-positive amount";
        case CashPayment cash ->
            "Cash payment";
    };
}
```

The two `CardPayment` patterns handle both true and false guard outcomes. `CashPayment` handles the remaining type in the sealed hierarchy. Because the permitted types implementing `Payment` are fully covered, the switch expression is exhaustive without needing `default`.

If you omit the unguarded `case CardPayment card` label, the switch would miss the case of a CardPayment whose amount is not greater than 0. A guard can evaluate to false at runtime, so the compiler cannot treat a guarded pattern as covering all CardPayment values.

If the selector can be `null`, add a `case null` label when you want to handle that case. The `default` label does not match null; without `case null`, switching on a null value throws `NullPointerException`.

## 8. Guards in switch statements and switch expressions

Guards work the same way in both switch statements and switch expressions.

A switch expression returns a value:

```java
static String category(Object value) {
    return switch (value) {
        case null -> "null";
        case String text when text.length() > 10 -> "long text";
        case String text -> "short text";
        default -> "other";
    };
}
```

A switch statement performs an action:

```java
static void logValue(Object value) {
    switch (value) {
        case null ->
            System.out.println("No value");

        case String text when text.startsWith("ERR") ->
            System.out.println("Error: " + text);

        case String text ->
            System.out.println("Info: " + text);

        default ->
            System.out.println("Other data type");
    }
}
```

With pattern switches, prefer arrow rule syntax (`->`) so each label has its own handling scope and avoids confusion from fall-through in colon-delimited statement groups.

## 9. Guards should be simple and free of side effects

A guard is evaluated while searching for a matching label. A guard may not run at all if the pattern does not match or an earlier label has already been selected. Therefore, a guard should be a conditional check and should not perform actions that mutate program state.

Prefer writing:

```java
case Order(String status, long total)
        when status.equals("PAID") && total >= 1_000_000 ->
    processLargePaidOrder();
```

Avoid placing data-mutating operations or external requests inside a guard:

```java
// Avoid: guard has side effects and depends on evaluation order.
case Order(String status, long total)
        when chargeCustomer(total) ->
    processOrder();
```

If a guard calls a method and that method throws an exception, switch evaluation terminates with that exception; Java does not automatically move on to the next label. Keep guards predictable, fast, and focused on conditions. Place actions such as logging, updating databases, or calling services in the branch body after the pattern has been selected.

## 10. Java 21 syntax vs. older preview syntax

Pattern matching for switch became an official feature in Java 21 via JEP 441. When writing code for Java 21, guards are placed after the pattern using the `when` keyword:

```java
case String text when text.length() > 5 -> "Long string";
```

Do not use older preview guard syntax:

```java
// Old preview syntax, do not use in current Java 21 source code:
// case String text && text.length() > 5 -> "Long string";
```

In Java 21 syntax, the `&&` operator is still used inside the guard expression if multiple conditions need to be combined, but the `when` keyword is the separator between the pattern and the guard. Pattern matching for switch in Java 21 does not require enabling `--enable-preview`.

## 11. Common errors

| Issue | Cause | Resolution |
|---|---|---|
| Using `&&` instead of `when` right after the pattern | Copying syntax from older preview releases | Use `case Type value when condition ->` |
| Using a pattern variable in a guard without declaring a suitable variable in the pattern | The guard lacks the required variable in scope | Declare the variable in the `case` pattern or use record component patterns |
| Guard is true, yet the expected branch does not run | An earlier label already matched and was selected | Check the ordering of `case` labels |
| Specific label reported as dominated by compiler | An earlier unguarded pattern already covered that type or value | Move the specific label before the general pattern |
| Switch expression is not exhaustive | The guard can return false and there is no fallback branch | Add an unguarded pattern or appropriate label to cover remaining cases |
| Switch on null causes `NullPointerException` | `default` does not handle null | Add `case null` if null is a valid input |
| Guard performs unexpected operations | The guard contains side effects or methods that may throw exceptions | Move actions into the branch body and keep the guard as a check |

## 12. How to apply in Java 21

When designing a pattern switch with guards, follow this sequence:

1. Choose a pattern that accurately reflects the type or data structure to handle.
2. Write guards with `when` to add business conditions.
3. Use pattern variables inside the guard and the corresponding branch body.
4. Order constant labels, guarded patterns, and general patterns in an easy-to-understand sequence.
5. Add unguarded branches or other labels so the switch handles all cases completely.
6. Decide explicitly how to handle `null` if the selector has a reference type that can receive null.
7. Keep guards simple and free of side effects; perform actions inside the selected branch.

Guards with `when` allow pattern switches to express both data structures and business conditions right inside the `case` label. By properly understanding evaluation order, dominance, null handling, and exhaustiveness, Java 21 code becomes clearer, reduces nested checks, and preserves compile-time type checking.

## References

- [Oracle Java SE 21 — Pattern Matching for switch Expressions and Statements](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html)
- [Oracle Java SE 21 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/21/language/java-language-changes-release.html)
- [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441)
