# `if` Conditions and Clear Branch Organization

In Java 27, the `if` statement decides which block of code is executed based on a true or false condition. It is the fundamental control-flow construct for validating input data, handling state, applying business rules, and selecting program behavior. Being able to write an `if` is the first step; designing **readable, non-overlapping branches that handle all cases** is the essential skill in software development.

This lesson belongs to the **Control Flow** chapter of the **JAVA_VERSION_JAVA27 (Java 27 and Related Knowledge)** module. The examples use syntax and APIs still supported in Java 27, without relying on preview features or deprecated idioms.

## 1. How does `if` evaluate a condition?

Basic structure:

```java
if (condition) {
    // Runs when condition is true.
}
```

The `condition` expression must have type `boolean` or `Boolean`. If the result is `true`, the `if` body is executed; if it is `false`, the JVM skips the `if` body and continues with the statement after it. Java does not automatically convert numbers, strings, or objects into truthy/falsy values as some other languages do.

```java
int stock = 3;

if (stock > 0) {
    System.out.println("Can accept order");
}
```

Invalid example:

```java
int stock = 3;

// Does not compile: int does not automatically convert to boolean.
// if (stock) { ... }
```

The condition is evaluated at the moment the program reaches the `if` statement, not once for the entire program. If evaluating the expression throws an exception, the `if` branch does not continue running normally; the exception propagates according to Java's exception handling rules.

### 1.1. `if` combined with `else`

When there are exactly two mutually exclusive execution paths, use `if`–`else`:

```java
boolean paid = true;

if (paid) {
    System.out.println("Order is paid");
} else {
    System.out.println("Order is unpaid");
}
```

In a single execution, the program chooses **only one** of the two branches. `else` has no condition of its own: it runs when the `if` condition is `false`.

### 1.2. Multiple branches with `else if`

In Java, `else if` is a way of chaining an `if` statement inside the preceding `else` branch; it allows expressing a readable decision chain:

```java
int score = 84;

if (score < 0 || score > 100) {
    System.out.println("Invalid score");
} else if (score >= 90) {
    System.out.println("Excellent");
} else if (score >= 70) {
    System.out.println("Good");
} else if (score >= 50) {
    System.out.println("Pass");
} else {
    System.out.println("Fail");
}
```

Conditions are evaluated **from top to bottom**. When the first branch with a `true` condition is encountered, the program executes that branch and skips the remaining branches in the chain. If all conditions are `false`, the final `else` branch (if present) is executed. Because `score >= 90` was already checked above, the `score >= 70` branch does not need to also write `score < 90`.

With score thresholds, order is critical: if you check `score >= 50` before `score >= 90`, a score of 95 will fall into the "Pass" branch and never reach the "Excellent" branch.

## 2. Distinguishing independent `if` statements from `if`–`else if` chains

Two independent `if` statements can **both** run if both conditions are true:

```java
boolean priorityCustomer = true;
int orderTotal = 2_000_000;

if (priorityCustomer) {
    System.out.println("Award bonus points");
}

if (orderTotal >= 1_000_000) {
    System.out.println("Free shipping");
}
```

In this example, the customer receives both benefits, so using two `if` statements is appropriate. If the second statement were replaced with `else if`, a priority customer would not have the free-shipping condition checked.

| Business requirement | Organization style | Reason |
|---|---|---|
| Multiple rules can apply at the same time | Multiple independent `if` statements | Each condition can trigger an action |
| Only one outcome is chosen among priority levels | `if`–`else if`–`else` | The first matching branch determines the outcome |
| Only two opposing outcomes | `if`–`else` | Covers the two possibilities of a boolean condition |
| Invalid data must stop processing early | `if` + `return`/`throw` | Separates input validation from the main business flow |

Decide the structure before writing code: **are the actions allowed to happen simultaneously?** If yes, independent `if` statements usually express the intent better; if not, consider a mutually exclusive branch chain.

## 3. Building safe boolean conditions

### 3.1. Comparison and logical operators

| Operator | Meaning | Example |
|---|---|---|
| `==`, `!=` | Equal, not equal for primitive values; reference comparison for objects | `quantity == 0` |
| `<`, `<=`, `>`, `>=` | Order comparison for numeric or compatible types | `age >= 18` |
| `&&` | Logical AND, stops evaluating when the left side is `false` | `age >= 18 && verified` |
| `\|\|` | Logical OR, stops evaluating when the left side is `true` | `isAdmin \|\| isOwner` |
| `!` | Logical negation | `!paid` |

Example checking whether a number is within a range:

```java
int quantity = 8;

if (quantity >= 1 && quantity <= 100) {
    System.out.println("Valid quantity");
}
```

Java does not support chained notation like `1 <= quantity <= 100`; you must create **two** comparisons and join them with `&&`.

When combining multiple conditions, use parentheses to communicate intent, even when the author knows operator precedence rules:

```java
boolean canApprove = isManager && (hasBudget || hasOverride);

if (canApprove) {
    System.out.println("Has approval permission");
}
```

The name `canApprove` expresses the business meaning more clearly than a long expression placed directly inside `if`.

### 3.2. Short-circuiting helps avoid `null` access errors

`&&` and `||` perform **short-circuit evaluation**. With `&&`, if the left side is false, the right side is not evaluated; with `||`, if the left side is true, the right side is not evaluated.

```java
String email = null;

if (email != null && !email.isBlank()) {
    System.out.println(email.toLowerCase());
}
```

Because `email != null` is `false`, `email.isBlank()` does not run; the program avoids a `NullPointerException`. The order of left and right operands must be kept correct:

```java
// Wrong: may call isBlank() on null before checking for null.
// if (!email.isBlank() && email != null) { ... }
```

With `||`, you can write a data-rejection condition:

```java
if (email == null || email.isBlank()) {
    System.out.println("Email is required");
}
```

`&` and `|` can also be applied to `boolean` values, but they **always evaluate both sides**. Therefore, when expressing control-flow conditions that require safe ordered checks, `&&` and `||` are usually the appropriate choice.

### 3.3. Comparing strings and objects properly

`==` between two object references checks whether they point to the same object. When you need to compare the **contents** of strings, use `.equals()` or `.equalsIgnoreCase()` if business rules allow ignoring case differences:

```java
String status = "READY";

if ("READY".equals(status)) {
    System.out.println("Ready to process");
}
```

Placing the string literal on the left lets the expression return `false` instead of throwing an exception when `status == null`. For any two references, `java.util.Objects.equals(left, right)` is a null-safe content comparison option provided the type implements `equals` appropriately.

### 3.4. Watch out for nullable `Boolean`

An `if` condition accepts `Boolean`, but Java must **unbox** it to `boolean` to decide the branch. If the value is `null`, this operation throws a `NullPointerException`:

```java
Boolean approved = null;

// May throw NullPointerException:
// if (approved) { ... }

if (Boolean.TRUE.equals(approved)) {
    System.out.println("Approved");
}
```

`Boolean.TRUE.equals(approved)` is suitable when business rules specify that only `true` should be processed, while both `false` and `null` mean "not approved". If `null` means "unknown" and requires separate handling, write a distinct branch instead of silently treating it as `false`.

## 4. Organizing branches so readers understand immediately

### 4.1. Always use curly braces `{}`

Java allows an `if` without `{}` when the body consists of a single statement, but that style makes it easy for maintainers to misread where newly added statements belong.

```java
// Misleading: only the first statement belongs to if.
if (hasPermission)
    saveDocument();
    auditChange();
```

In the example above, `auditChange()` **always runs**. The clear way to write it:

```java
if (hasPermission) {
    saveDocument();
    auditChange();
}
```

Braces also clarify a syntax rule: if there are multiple nested `if` statements without `{}`, an `else` keyword attaches to the nearest `if` that does not yet have an `else` (*dangling else*). Use `{}` blocks to accurately express the decision tree and avoid having to infer it from indentation.

### 4.2. Use guard clauses for early input validation

A **guard clause** is an exception or precondition check at the beginning of a method, usually ending with `return` or `throw`. It reduces nested `if` levels and makes the main processing flow stand out.

```java
static String shipmentStatus(String customerId, int quantity, boolean paid) {
    if (customerId == null || customerId.isBlank()) {
        return "Missing customer ID";
    }
    if (quantity <= 0) {
        return "Quantity must be greater than 0";
    }
    if (!paid) {
        return "Awaiting payment";
    }

    return "Ready for shipment";
}
```

The code has two semantic layers: **eliminating cases that cannot proceed**, then returning the main result. Each guard handles one clear condition. There is no need to write `else` after `return` because the preceding branch already exited the method.

Guard clauses are only appropriate when early exit does not skip a mandatory operation. For example, with database transactions or resources that must be released, ensure proper resource closing via the corresponding lifecycle management construct (such as `try`-with-resources).

### 4.3. Order branches by meaning and priority

An easy-to-follow order for many business rules is:

1. Check for invalid input data.
2. Handle conditions that block the operation from proceeding, such as missing permissions or unpaid status.
3. Evaluate exceptions or high-priority cases.
4. Handle the normal case.

Not every problem follows this exact order. What matters is that **business priority** is clearly visible and a broad branch does not capture data meant for a narrower branch.

For example, the `amount >= 500_000` branch must come **after** the `amount >= 2_000_000` branch if both belong to the same `else if` chain and the higher discount tier should take priority.

### 4.4. Name rules instead of repeating complex conditions

When a condition has a distinct business meaning, name it using a `boolean` variable or a clearly named method:

```java
boolean isLargeOrder = itemCount >= 10;
boolean isPriorityCustomer = customerTier >= 3;

if (isLargeOrder || isPriorityCustomer) {
    System.out.println("Move to priority queue");
}
```

Avoid vague names such as `flag`, `check`, `x`, or stacked negations like `!notAllowed`. If a condition depends on mutable state, make sure intermediate variables are computed at the right time so stale results are not used.

## 5. Modern `if` with pattern matching `instanceof`

Java 27 continues to support **type patterns** in `instanceof`, a feature finalized since Java 16. This syntax both checks an object's type and declares a variable of the corresponding type when the pattern matches:

```java
static String displayName(Object value) {
    if (value instanceof String text && !text.isBlank()) {
        return text.trim();
    }
    return "No valid name yet";
}
```

Here, `text` is only used after the `value instanceof String text` check matches. The `&&` operator guarantees `text` has a value before calling `isBlank()`; an `instanceof` expression evaluates to `false` for `null`.

The scope of a pattern variable depends on **control flow**, not just braces. The following guard clause example is valid:

```java
static int textLength(Object value) {
    if (!(value instanceof String text)) {
        return 0;
    }

    return text.length();
}
```

After the `return 0` branch exits, only the case where the pattern matched remains possible, so `text` can be used. Avoid assuming a pattern variable is always usable in an `else` branch, or after an `||` expression that can evaluate to true without the pattern matching; the Java compiler enforces these rules.

## 6. Complete example: order processing decision

The following example uses `record` (a stable construct in Java 27), guard clauses, and a mutually exclusive decision chain. The file `OrderDecision.java` can be run directly with `java OrderDecision.java` on JDK 27:

```java
public class OrderDecision {
    record Order(String customerId, int quantity, boolean paid, boolean priority) {}

    static String decide(Order order) {
        if (order == null) {
            return "ERROR: Missing order";
        }
        if (order.customerId() == null || order.customerId().isBlank()) {
            return "ERROR: Invalid customer ID";
        }
        if (order.quantity() <= 0) {
            return "ERROR: Invalid quantity";
        }
        if (!order.paid()) {
            return "Awaiting payment";
        }

        if (order.priority() || order.quantity() >= 10) {
            return "Move to priority processing";
        }

        return "Standard processing";
    }

    public static void main(String[] args) {
        System.out.println(decide(new Order("KH01", 2, true, false)));
        System.out.println(decide(new Order("KH02", 12, true, false)));
        System.out.println(decide(new Order("KH03", 3, false, true)));
    }
}
```

Run the program:

```bash
java --version
java OrderDecision.java
```

Output:

```text
Standard processing
Move to priority processing
Awaiting payment
```

This order reflects the rule: **unpaid orders do not receive priority processing**, even when `priority == true`. Only after ensuring the order is valid and paid does the program evaluate the priority condition.

In real applications, depending on API requirements, input data errors may be represented by exceptions or a dedicated result type instead of strings. The example above intentionally keeps the result simple to focus on the `if` flow.

## 7. When should you use `if`, the ternary operator, or `switch`?

`if` is usually best suited when conditions involve range comparisons, permission checks, combining multiple clauses, or performing different actions. For choosing **a very simple single value** between two cases, you can use the ternary expression `condition ? whenTrue : whenFalse`:

```java
String label = paid ? "Paid" : "Unpaid";
```

Do not nest multiple ternary operators just to replace an `if`–`else if` chain: the code becomes hard to read and hard to verify priority conditions. When multiple branches inspect **a single categorical value** (such as an `enum` or a set of state labels), a modern Java `switch` expression is sometimes clearer. For example, inside a class you can declare:

```java
enum State { NEW, PAID, SHIPPED }

static String label(State state) {
    return switch (state) {
        case NEW -> "Newly created";
        case PAID -> "Paid";
        case SHIPPED -> "Shipped";
    };
}
```

A `switch` expression over an `enum` can be checked for exhaustiveness at compile time; the example above is only for non-`null` `state` values. If the input can be `null`, specify how to handle it explicitly. Keep `if` for range conditions, boolean combinations, and guard clauses; choose the construct that describes the problem most accurately.

## 8. Common mistakes and how to avoid them

| Mistake | Consequence | Fix |
|---|---|---|
| Putting a broad condition before a narrow condition in `else if` | Specific branch never runs | Order conditions by priority and check boundary thresholds |
| Using independent `if` statements for mutually exclusive cases | Multiple actions run unexpectedly together | Use `if`–`else if`–`else` or explicit `return` |
| Omitting `{}` and relying on indentation | Statements end up outside the intended branch; `else` attaches to the wrong `if` | Always wrap branch bodies in `{}` |
| Putting `;` immediately after `if (condition)` | The `if` body becomes an empty statement, and the following block may run unconditionally | Write `if (condition) { ... }` and check with a formatter/linter |
| Calling a method before checking for `null` | `NullPointerException` | Check `null` first using `&&` or `\|\|` |
| Using `==` to compare string contents | Compares references instead of values | Use `.equals()` or `Objects.equals()` |
| Using a nullable `Boolean` directly in `if` | Unboxing can cause `NullPointerException` | Define `null` handling; consider `Boolean.TRUE.equals(value)` |
| Combining with `&`/`\|` when short-circuiting is needed | The right side still runs and may cause side effects/errors | Use `&&`/`\|\|` when appropriate |
| Both checking and mutating state in a long expression | Hard to predict order and hard to test | Separate state updates from conditions and name expressions |

Java also allows assigning to a `boolean` variable directly inside a condition, such as `if (ready = check())`, but this style is easily confused with comparison. In ordinary business code, separate assignments from `if` expressions to improve readability and reviewability.

## 9. Testing branches and boundary values

Testing conditions does not stop at one true case and one false case. With `else if`, you must test **priority order**; with `&&` and `||`, you must test value combinations; with input data, you must test `null`, blank strings, and boundary thresholds.

Examples of cases to test for the `decide` method above:

| Input | Expected result | Branch to verify |
|---|---|---|
| `order == null` | `ERROR: Missing order` | First guard |
| `customerId == null` or whitespace only | `ERROR: Invalid customer ID` | String check, short-circuit |
| `quantity == 0` or negative | `ERROR: Invalid quantity` | Lower bound |
| `paid == false`, `priority == true` | `Awaiting payment` | Priority branch order |
| `paid == true`, `priority == true`, `quantity == 2` | `Move to priority processing` | Left side of `\|\|` |
| `paid == true`, `priority == false`, `quantity == 10` | `Move to priority processing` | Exact value at threshold 10 |
| `paid == true`, `priority == false`, `quantity == 9` | `Standard processing` | Value just below threshold 10 |

A common design mistake is adding a branch without adding corresponding test cases. When business rules change, update the sample inputs and expected results to clearly reflect which branch is selected. In real codebases, these cases can be automated with JUnit.

## 10. Checklist when writing `if` in Java 27

1. Does the condition have type `boolean` or `Boolean`, and does it properly handle every possible `null` case?
2. Are the branches allowed to execute concurrently, or must they be mutually exclusive?
3. Is the `else if` order aligned with business priorities and thresholds?
4. Do the `{}` braces and condition names make the execution flow immediately understandable to readers?
5. Can guard clauses be used to reduce nesting while still ensuring resources are handled properly?
6. Do multi-clause checks use `&&`/`||` with a safe evaluation order?
7. Have boundary cases, invalid data, and the default branch been tested?

In Java 27, tools such as pattern matching `instanceof`, records, and switch expressions can help write clearer control flow, without changing the core principle: **every branch must have clear meaning, conditions must be easy to understand, and input cases must be covered intentionally**.

## 11. Official references

- [Java Language Specification, Java SE 27 — §14.9: The `if` Statement](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.9): condition types, branch selection rules, and the *dangling else* problem.
- [Java Language Specification, Java SE 27 — §15.23 and §15.24](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html): conditional operators `&&`, `||` and evaluation order.
- [Java Language Specification, Java SE 27 — §6.3](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-6.html#jls-6.3): flow-scoped pattern variables.
- [Java Language Specification, Java SE 27 — §14.30](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.30): patterns and pattern matching rules.
