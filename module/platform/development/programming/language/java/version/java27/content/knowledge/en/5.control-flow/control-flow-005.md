# Yield, Arrow Labels, and Switch Exhaustiveness

In Java, `switch` can control execution flow or produce a value to be used in a larger expression. Arrow labels `->` make each branch execute independently, while `yield` returns a value from a multi-statement branch of a `switch` expression. Exhaustiveness ensures that the values a program can receive are handled by design.

This article covers syntax that has become a standard feature and applies in Java 27: switch expressions and arrow rules (Java 14), pattern matching for switch (Java 21), along with `case null` and current exhaustiveness rules. The examples do not rely on preview features.

## 1. Distinguishing switch statement and switch expression

`switch` has two ways to be used:

- **Switch statement:** a control-flow statement. It selects a branch to execute, typically used when calling methods, updating state, or performing a group of operations.
- **Switch expression:** an expression that evaluates to a value. That value can be assigned to a variable, returned from a method, or passed as an argument to another method.

Example using a switch expression to map an enum to a score:

```java
enum Priority {
    LOW, NORMAL, HIGH
}

static int priorityScore(Priority priority) {
    return switch (priority) {
        case LOW -> 1;
        case NORMAL -> 2;
        case HIGH -> 3;
    };
}
```

The `switch` expression here produces an `int` value. Each branch must produce a value compatible with the expression's result type. Because all constants of `Priority` are listed, this switch expression is exhaustive and does not need `default`.

A switch statement is typically used when the primary goal is side effects:

```java
enum OrderStatus {
    CREATED, PENDING, PAID, CANCELLED
}

static void process(OrderStatus status) {
    switch (status) {
        case CREATED, PENDING -> notifyCustomer();
        case PAID -> issueReceipt();
        case CANCELLED -> releaseReservation();
    }
}
```

The methods in the example are called to perform work. A switch statement does not produce a result value to assign to a variable.

## 2. Arrow labels `->`

A switch rule uses a `case` or `default` label, followed by an arrow and its body:

```java
case label1, label2 -> expression;
case label3 -> {
    // One or more statements
}
case label4 -> throw new IllegalArgumentException();
```

Multiple labels sharing the same handling can be grouped with commas, such as `case CREATED, PENDING -> ...`. When an arrow label matches, only the corresponding rule executes; control does not automatically continue into the next rule. Therefore, arrow rules do not require `break` to prevent fall-through.

### 2.1. Using arrow rules in a switch statement

The part after `->` in a switch statement can be:

- A statement expression, such as a method call, an assignment, an increment/decrement, or an object creation expression.
- A block `{ ... }` containing multiple statements.
- A `throw` statement.

Valid example:

```java
switch (status) {
    case CREATED -> log("Order created");
    case PAID -> receiptIssued = true;
    case CANCELLED -> {
        releaseReservation();
        log("Reservation released");
    }
    default -> throw new IllegalStateException("Unsupported status");
}
```

In a switch statement, the right-hand side of the arrow cannot be an arbitrary expression that merely produces a value and discards it. For example, `case CREATED -> 10;` is invalid because `10` is not a statement expression. If you want to compute a value, use a switch expression; if you want to perform a calculation and store the result, you can write an assignment such as `case CREATED -> result = 10;`.

### 2.2. Using arrow rules in a switch expression

A switch expression allows any expression on the right-hand side of the arrow. The value of that expression becomes the branch's result:

```java
static String monthLength(int month, int year) {
    return switch (month) {
        case 2 -> java.time.Year.isLeap(year) ? "29 days" : "28 days";
        case 4, 6, 9, 11 -> "30 days";
        case 1, 3, 5, 7, 8, 10, 12 -> "31 days";
        default -> throw new IllegalArgumentException("Invalid month: " + month);
    };
}
```

Branches can return conditional expressions, method calls, arithmetic operations, or other values. The result type of the switch expression is determined from its result expressions and usage context.

### 2.3. Blocks in arrow rules

When a branch needs multiple statements before producing a result, place them inside a block. In a switch expression, the block must end with `yield` or an abrupt completion such as `throw`; a block must not complete normally without supplying a result.

```java
static String monthLengthWithLog(int month, int year) {
    return switch (month) {
        case 2 -> {
            boolean leapYear = java.time.Year.isLeap(year);
            int days = leapYear ? 29 : 28;
            System.out.println("February has " + days + " days");
            yield days + " days";
        }
        case 4, 6, 9, 11 -> "30 days";
        case 1, 3, 5, 7, 8, 10, 12 -> "31 days";
        default -> throw new IllegalArgumentException("Invalid month: " + month);
    };
}
```

In practice, you can use `java.time.Month` instead of month numbers and extract the day calculation into a separate method. The purpose here is to illustrate a block with multiple operations using `yield` to return a result.

## 3. The `yield` statement

`yield` transfers control to the innermost enclosing switch expression and supplies the value for that expression. The syntax is:

```java
yield expression;
```

Example:

```java
int score = switch (grade) {
    case 'A' -> {
        log("Excellent");
        yield 4;
    }
    case 'B' -> {
        log("Good");
        yield 3;
    }
    default -> 0;
};
```

Branches `A` and `B` perform additional logging, then `yield` returns `4` or `3` as the value of the switch expression. The `default` branch uses the expression `0` directly and therefore does not need `yield`.

Rules to remember:

1. `yield` only supplies a value to a switch expression; a switch statement is not a valid target of `yield`.
2. There must be an enclosing switch expression to receive the value. Using `yield` outside a switch expression is a compile-time error.
3. The expression after `yield` must produce a value; it cannot be a `void`-returning method call.
4. The target of `yield` is the nearest enclosing switch expression. Control transfer cannot cross a method, constructor, initializer, or lambda expression boundary.
5. The type of the yielded value must be compatible with the result type required by the switch expression.

`yield` differs from `break` and `return`:

| Statement | Effect |
| --- | --- |
| `yield value;` | Ends the branch and supplies `value` to the enclosing switch expression. |
| `break;` | Exits the targeted switch statement or loop; does not supply a value to a switch expression. |
| `return value;` | Returns a result from the enclosing method or lambda; not how a switch expression branch returns its value. |
| `throw exception;` | Ends the flow by throwing an exception; a branch does not need to produce a value if it always throws an exception. |

### 3.1. `yield` with colon labels

A switch expression still allows grouping labels with colon syntax `case L:`. Each branch must yield a value or end with `throw` or another valid abrupt completion:

```java
int points = switch (grade) {
    case 'A':
        yield 4;
    case 'B':
        yield 3;
    case 'C':
        yield 2;
    default:
        yield 0;
};
```

Colon labels preserve the fall-through rules of switch labeled statement groups. Multiple consecutive labels can be grouped together, but if `yield` is missing, control can fall into the next group or cause the switch expression to fail to produce a value. For new code, arrow rules are usually easier to read and carry less risk of omitting `yield`.

## 4. Exhaustiveness of switch

A switch block is exhaustive for its selector expression when its labels cover all cases that the selector type can take according to Java's rules. The compiler checks exhaustiveness at compile time.

### 4.1. Switch expressions must always be exhaustive

Every switch expression must be exhaustive. If any valid value of the selector matches no label, the program fails to compile.

For type `int`, a finite set of numeric labels cannot cover every `int` value, so `default` is typically required:

```java
static String httpCategory(int statusCode) {
    return switch (statusCode) {
        case 200, 201, 204 -> "Success";
        case 400, 401, 403, 404 -> "Client error";
        case 500, 502, 503 -> "Server error";
        default -> "Other status";
    };
}
```

For an enum, if the branches list all existing constants, the switch expression does not need `default`:

```java
enum PaymentStatus {
    NEW, AUTHORIZED, SETTLED, DECLINED
}

static String paymentMessage(PaymentStatus status) {
    return switch (status) {
        case NEW -> "Waiting for authorization";
        case AUTHORIZED -> "Ready to settle";
        case SETTLED -> "Payment completed";
        case DECLINED -> "Payment was declined";
    };
}
```

Listing enum constants this way lets the compiler detect when the enum source is updated with a new constant that the switch expression has not handled yet. If compiled code is run against a newer version of the enum containing an unhandled constant, the switch can throw `MatchException` at runtime.

### 4.2. When must a switch statement be exhaustive?

A switch statement is not always required to be exhaustive. Java distinguishes a plain switch statement from an *enhanced switch statement*:

| Switch statement form | Exhaustiveness requirement |
| --- | --- |
| Selector is one of the traditional types `char`, `byte`, `short`, `int`, their wrapper types, `String`, or an enum; uses only case constants | Not required for language compatibility reasons. Handle necessary business cases explicitly. |
| Contains a case pattern, e.g., `case String text -> ...` | Required. |
| Contains a `case null` label | Required. |
| Selector has a reference type other than `String` or an enum, e.g., `Object`, `Number`, an interface, or a regular class | Required. |

Example of a switch statement with an `Object` selector that must have a branch covering the remaining types:

```java
static void printValue(Object value) {
    switch (value) {
        case String text -> System.out.println("Text: " + text);
        case Integer number -> System.out.println("Number: " + number);
        default -> System.out.println("Other value");
    }
}
```

If `default` is omitted, this switch statement is not exhaustive and does not compile. `Object` can hold many types besides `String` and `Integer`.

For a plain switch statement using only case constants, if the selector matches no label and is not `null`, the statement can complete normally without running any branch. Switch expressions and enhanced switch statements are required to be exhaustive; if compiled code encounters a new value handled by no label, the runtime throws `MatchException`. A `null` selector still throws `NullPointerException` when there is no `case null`.

### 4.3. Exhaustiveness with sealed hierarchies

With an `abstract sealed class` or `sealed interface`, the compiler knows the set of direct subtypes permitted via `permits`. If pattern branches cover all permitted subtypes, the switch expression can be exhaustive without `default`.

```java
sealed interface Payment permits CardPayment, BankTransfer {
}

record CardPayment(String lastFourDigits) implements Payment {
}

record BankTransfer(String reference) implements Payment {
}

static String paymentDescription(Payment payment) {
    return switch (payment) {
        case CardPayment card -> "Card ending " + card.lastFourDigits();
        case BankTransfer transfer -> "Bank transfer " + transfer.reference();
        case null -> "No payment provided";
    };
}
```

The two patterns cover all permitted subtypes of `Payment`; `case null` handles the null value separately. If the sealed hierarchy is later modified to permit a new subtype, switches depending on that set of types must be updated. Older compiled code encountering an unhandled subtype can throw `MatchException` at runtime.

### 4.4. Guarded patterns and coverage

A pattern label can include a `when` condition. This condition allows the branch to match only when the pattern matches and the guard returns `true`:

```java
static String describe(Object value) {
    return switch (value) {
        case String text when text.isBlank() -> "Blank text";
        case String text -> "Text: " + text;
        case Integer number -> "Integer: " + number;
        case null -> "Null value";
        default -> "Other value";
    };
}
```

The `case String text when text.isBlank()` branch only covers empty or whitespace-only strings. Because a guard can return `false`, a guarded pattern alone is not considered to cover the entire `String` type. The unguarded `case String text` branch following it handles the remaining strings.

A general pattern can prevent specific patterns behind it from ever being considered. For instance, placing `case CharSequence sequence` before `case String text` causes the `String` branch to be dominated because every `String` is a `CharSequence`. The compiler reports an error for dominated labels.

## 5. Handling `null` values

With a switch on a reference type, `null` is a case that must be decided explicitly. If the selector has the value null and no applicable `case null` label exists, Java throws `NullPointerException`. A regular `default` label does not catch null.

Null can be handled with a dedicated label:

```java
static String displayName(String name) {
    return switch (name) {
        case null -> "(no name)";
        case "" -> "(empty name)";
        default -> name;
    };
}
```

Or combine `null` and `default` if they share the same handling:

```java
static String safeLabel(Object value) {
    return switch (value) {
        case String text -> text;
        case null, default -> "Unavailable";
    };
}
```

`case null, default` covers both null and values that do not match the preceding specific branches. If you need to distinguish null from other types, use two separate branches: `case null -> ...` and `default -> ...`.

Note: compile-time exhaustiveness and null handling are two separate checks. A switch with `default` can satisfy exhaustiveness checks and still throw `NullPointerException` if the selector is null and there is no `case null`.

## 6. Choosing appropriate labels and avoiding common errors

| Situation | Why it is a problem | Fix |
| --- | --- | --- |
| Using `case A -> value;` in a switch statement | A switch statement only allows a statement expression after the arrow; a plain value expression is not a statement expression | Use a switch expression or assign the value in a statement expression like `case A -> result = value;` |
| Using a block in a switch expression without `yield` | The block can complete normally without producing a value | Add `yield value;` on every normal path or throw an exception |
| Assuming `default` catches null | `default` does not apply to null | Add `case null` or `case null, default` |
| Switch expression is missing branches | Switch expressions must be exhaustive | Add missing enum constants, patterns, or `default` |
| Enhanced switch statement is missing `default`/covering patterns | Pattern switches, switches with null, or open reference-type selectors must be exhaustive | Add covering patterns or an appropriate `default` |
| Using guards on every branch of a type | A guard can return `false`, so the type is not fully covered | Add an unguarded pattern or `default` |
| Placing a general pattern before a specific pattern | The specific pattern can be dominated | Order specific branches before general branches |
| Mixing `:` and `->` labels in the same switch block | A switch block can only use one style: either rules or statement groups | Choose one label style consistently across the entire switch block |
| Using `break` to return a value from a switch expression | `break` does not supply a result to a switch expression | Use `yield value;` inside the block |

For new code, arrow rules are usually the clearest choice because there is no implicit fall-through. Only use colon labels when you need statement groups with fall-through semantics and clear control over where each group ends.

## 7. Feature boundaries in Java 27

Switch pattern matching and switch expressions are standard features. Under standardized Java 27 syntax, the selector can be `char`, `byte`, `short`, `int`, or a reference type. The extension allowing all primitive types in patterns, `instanceof`, and `switch` remains a fifth preview in JDK 27 (JEP 532). On 2026-11-11, Inside Java announced the withdrawal of further development on this feature and noted that it will be removed from JDK 28. Therefore, do not treat switching directly on `long`, `float`, `double`, or `boolean` via that preview as stable Java syntax; the examples in this article only use standardized switch forms.

## 8. Checklist when writing switch

- Choose a switch statement when executing actions; choose a switch expression when producing a value.
- Prefer arrow rules to prevent unintended fall-through.
- Use `yield` when a switch expression branch block needs to execute multiple statements and then return a result.
- Verify that every switch expression has complete branches and every enhanced switch statement has sufficient coverage.
- For enums, consider listing all constants so the compiler helps detect enum changes.
- For sealed hierarchies, handle all permitted subtypes.
- Use `when` for extra conditions while ensuring guards do not leave intended cases uncovered.
- Handle null explicitly when the selector can be null; do not rely on `default` to catch null.
- Place specific patterns before general patterns to avoid dominance errors.
- Do not rely on withdrawn or unstandardized preview features in production code.

## Official references

- [Java Language Specification, Java SE 27 — §14.11 Switch Statement](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html#jls-14.11) — switch blocks, arrow rules, enhanced switch statements, and exhaustive switch blocks.
- [Java Language Specification, Java SE 27 — §14.21 The `yield` Statement](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html#jls-14.21) — yield targets, control transfer, and result values.
- [Java Language Specification, Java SE 27 — §15.28 Switch Expressions](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html#jls-15.28) — switch expressions, result expressions, exhaustiveness, and runtime evaluation.
- [Switch Expressions and Statements (Java SE 27)](https://docs.oracle.com/en/java/javase/27/language/switch-expressions-statements.html) — examples of arrow cases, colon cases, yield, and exhaustiveness.
- [Pattern Matching with switch (Java SE 27)](https://docs.oracle.com/en/java/javase/27/language/pattern-matching-switch.html) — type patterns, `when` guards, dominance, and null labels.
- [Java Language Changes by Release (Java SE 27)](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — standard or preview status of language features.
- [JEP 361: Switch Expressions](https://openjdk.org/jeps/361) — switch expressions and arrow labels standardized in Java 14.
- [JEP 441: Pattern Matching for switch](https://openjdk.org/jeps/441) — pattern matching for switch standardized in Java 21.
- [Withdrawing the Primitive Patterns Preview Feature (Inside Java, 11-11-2026)](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/) — announcement of halting development and removing the primitive patterns preview from JDK 28.
