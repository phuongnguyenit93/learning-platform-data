# Short-Circuit Evaluation and Side Effects in Conditional Expressions

In Java 27, a condition like `if (user != null && user.isActive())` does not merely compute `true` or `false`: it also decides **which expressions are actually executed**. This rule is called *short-circuit evaluation*. Understanding the rule properly helps you write null-safe conditions, avoid out-of-bounds array accesses, and control method calls that have side effects.

This lesson belongs to the **Control Flow** chapter and applies to Java 27 and modern Java versions sharing the same language rules. The examples use only still-supported syntax, APIs, and idioms.

## 1. Logical result and expression execution are two different concerns

Consider the condition:

```java
if (hasPermission() && hasRemainingQuota()) {
    processRequest();
}
```

For the result of the `&&` operator to be `true`, **both** conditions must be true. However, if `hasPermission()` returns `false`, Java immediately knows the entire condition is `false`; it does not call `hasRemainingQuota()`.

This is not merely a performance optimization: skipping the call can alter program behavior if that method increments a counter, writes logs, queries a system, mutates state, or throws an exception.

A **side effect** is an observable change beyond the value returned by an expression, for example:

- Assigning a value to a variable or field; using `++` and `--`.
- Adding elements to a collection or mutating object state.
- Writing logs, updating metrics, sending network requests, or writing files or data.
- Calling a method whose behavior depends on external state.

A *pure predicate* method only computes and returns a `boolean` without changing observable state. Conditions composed of pure predicates are typically easier to read, easier to test, and more predictable than conditions containing many side effects.

## 2. Which operators short-circuit?

| Operator on boolean values | Meaning | When is the right-hand expression evaluated? |
| --- | --- | --- |
| `a && b` | Short-circuit AND | **Only when** `a` is `true` |
| `a \|\| b` | Short-circuit OR | **Only when** `a` is `false` |
| `a & b` | Non-short-circuit AND | **Always evaluates** `b` if `a` completes normally |
| `a \| b` | Non-short-circuit OR | **Always evaluates** `b` if `a` completes normally |
| `a ^ b` | XOR: true when the two values differ | **Always evaluates** `b` if `a` completes normally |
| `!a` | Negation | Must evaluate `a`, then invert the value |
| `condition ? x : y` | Selects one of two branches | Evaluates **only one** of `x` or `y` |

In this table, `&`, `|`, and `^` are considered when both operands are of type `boolean` or `Boolean`. Those symbols are also bitwise operators when used with integers; that is a different context.

The operators `&&` and `||` accept only operands of type `boolean` or `Boolean`, and the result has primitive type `boolean`. Java does not implicitly treat non-zero numbers as `true` or non-`null` references as `true`.

### 2.1. `&&`: stops at the first false condition

```java
boolean accepted = isValidInput() && isAuthorized();
```

Sequence:

1. Evaluate `isValidInput()`.
2. If the result is `false`: the result of `&&` is `false`; `isAuthorized()` is **not called**.
3. If the result is `true`: call `isAuthorized()`, then use its return value.

Example with three conditions:

```java
boolean permitted =
        request != null
        && request.isAuthenticated()
        && request.hasPermission();
```

Java evaluates from left to right. If `request == null`, both method calls are skipped. If the request is not authenticated, `hasPermission()` is not called.

### 2.2. `||`: stops at the first true condition

```java
boolean allowed = isAdmin() || hasDelegatedAccess();
```

Sequence:

1. Evaluate `isAdmin()`.
2. If `true`: the result of `||` is `true`; `hasDelegatedAccess()` is **not called**.
3. If `false`: call `hasDelegatedAccess()` to determine the result.

Practical example:

```java
boolean displayNotice = isFirstVisit() || hasUnreadAnnouncement();
```

Once it is known that this is the first visit, Java skips the unread-announcement check. This style is appropriate when you only need to know **whether there is at least one reason** to display the notice and do not require both checks to run.

### 2.3. `&`, `|`, and `^`: never skip the right side

```java
boolean result = checkA() & checkB();  // Calls both if checkA() completes normally
boolean other  = checkA() | checkB();  // Same
boolean xor    = checkA() ^ checkB();  // True if the two results differ
```

When operands are `boolean`, `a & b` and `a && b` have the **same truth table**, as do `a | b` and `a || b`. The difference lies in **whether the right-hand side is evaluated**.

Do not use `&` or `|` merely to force two methods with side effects to both execute. If both checks need to run, a clearer way to express intent is:

```java
boolean identityValid = checkIdentity();
boolean quotaValid = checkQuota();

boolean accepted = identityValid && quotaValid;
```

Both methods are always called because they are two separate statements. The `&&` operator afterward simply combines the two already-computed results.

> **The limit of "always":** With `&`, `|`, and `^`, Java evaluates the left side first. If evaluating the left side throws an exception or completes abruptly, the right side does not run either. Non-short-circuit operators do not guarantee that all side effects will definitely happen.

## 3. Try running it: observing order and skipped calls

The following example is a complete Java program. The `trace` method both prints the step name executed and returns a `boolean` value.

```java
public class ShortCircuitDemo {

    static boolean trace(String label, boolean value) {
        System.out.print(label + " ");
        return value;
    }

    public static void main(String[] args) {
        System.out.println(trace("A", false) && trace("B", true));
        System.out.println(trace("A", true)  && trace("B", true));

        System.out.println(trace("A", true)  || trace("B", false));
        System.out.println(trace("A", false) || trace("B", true));

        System.out.println(trace("A", false) &  trace("B", true));
        System.out.println(trace("A", true)  |  trace("B", false));

        System.out.println(
                trace("C", true) ? trace("T", true) : trace("F", false)
        );
    }
}
```

Run with JDK 27:

```bash
javac ShortCircuitDemo.java
java ShortCircuitDemo
```

Output:

```text
A false
A B true
A true
A B true
A B false
A B true
C T true
```

On the first line, `trace("A", false)` is enough for `&&` to return `false`, so `B` does not appear. On the third line, the left side of `||` is `true`, so `B` does not appear either. Both lines using `&` and `|` print `A B`. The last line shows that the `?:` operator evaluates only the selected `T` branch.

This example shows that **the same boolean result can accompany different sequences of side effects**.

## 4. Evaluation order and operator precedence

Java specifies left-to-right operand evaluation order for operators (**left to right**). The left operand of a binary operation is completely evaluated before starting the right operand, unless short-circuit rules decide to skip the right operand.

```java
boolean ok = checkFirst() && checkSecond() && checkThird();
```

The methods are called in the order `checkFirst`, `checkSecond`, `checkThird`, though the chain can stop at whichever method returns `false`. With a `||` chain, Java stops at the first `true`.

`&&` and `||` associate left to right; the JLS also guarantees that regrouping a chain of the same operator (changing only parentheses) does not change the order of side effects or the result:

```java
(a() && b()) && c()
a() && (b() && c())
```

Both expressions have the same result and method call order. The same rule applies to chains consisting solely of `||`.

However, **`&&` has higher precedence than `||`**:

```java
boolean permitted = isAdmin || isOwner && isActive;
```

Java interprets this as:

```java
boolean permitted = isAdmin || (isOwner && isActive);
```

If `isAdmin` is `true`, `permitted` is always true, even if `isActive` is `false`. If business rules require the user to be active regardless of whether they are an admin or owner, write it explicitly:

```java
boolean permitted = (isAdmin || isOwner) && isActive;
```

The two expressions differ in both **value** and **which parts can be skipped**. Operator precedence is a syntactic rule; evaluation order is a runtime rule. When mixing `&&` with `||`, parentheses help readers verify both.

## 5. Using short-circuiting as a guard before unsafe operations

### 5.1. Checking `null` before calling methods

```java
static boolean isNonEmpty(String text) {
    return text != null && !text.isEmpty();
}
```

If `text` is `null`, the left side returns `false` and `text.isEmpty()` is not called. Changing `&&` to `&` can cause a `NullPointerException` since Java still evaluates the right side.

You can also intentionally treat `null` as a matching case:

```java
static boolean isMissingOrBlank(String text) {
    return text == null || text.isBlank();
}
```

If `text == null`, `||` stops at `true` and does not call `isBlank()`. Mistakenly writing `text != null || text.isBlank()` will call the method when `text` is `null` and fail.

### 5.2. Checking bounds before accessing an array

```java
static boolean isPositiveAt(int[] values, int index) {
    return values != null
            && index >= 0
            && index < values.length
            && values[index] > 0;
}
```

The fourth condition runs only when the array exists and the index is valid. Checks should go **from prerequisite conditions to dependent operations**:

1. Array is non-`null`.
2. Index is non-negative.
3. Index is less than array length.
4. Only then access the element.

You cannot arbitrarily swap the order of conditions if one condition uses data guarded by a preceding condition.

### 5.3. `instanceof` and pattern variables in modern Java

```java
static boolean containsUsefulText(Object input) {
    return input instanceof String text && !text.isBlank();
}
```

If `input` is not a `String` (including `null`), the right side does not run. If the pattern matches, the variable `text` is definitely assigned and usable on the right side of `&&`. This combines short-circuiting with modern Java's *pattern variable flow scoping* to both check types and use the checked data.

Note that short-circuiting only protects operations located **after** the corresponding check; it cannot fix an error that already happens on the left side itself.

## 6. Side effects in conditions: why are they error-prone?

### 6.1. `++` and `--` may not execute

```java
int attempts = 0;
boolean enabled = false;

boolean accepted = enabled && ++attempts > 0;

System.out.println(accepted); // false
System.out.println(attempts); // 0
```

Because `enabled` is `false`, Java does not evaluate `++attempts > 0`. The counter remains 0. Changing `enabled` to `true` causes `++attempts` to execute.

Therefore, do not place a **mandatory** counter increment on the right side of `&&` or `||`. If every check must be counted, write it as a separate statement:

```java
int attempts = 0;
boolean enabled = false;

attempts++;
boolean accepted = enabled && attempts <= 3;
```

This makes it clear that incrementing the counter is independent of whether the condition is true or false. Similarly, avoid assigning variables inside conditions when they can be written as clearer separate statements.

### 6.2. Logging, auditing, and metrics may be skipped

Suppose business rules require **every** permission check to be recorded. The following style risks missing records:

```java
// Illustrative example: recordAudit(...) returns boolean.
boolean allowed = hasAccess(user) && recordAudit(user);
```

If `hasAccess(user)` is `false`, `recordAudit(user)` does not run. Furthermore, the return value of `recordAudit` accidentally participates in the authorization decision.

Express the business logic as separate steps:

```java
boolean allowed = hasAccess(user);
recordAudit(user, allowed);

if (allowed) {
    handleRequest();
}
```

Then auditing runs in both `allowed` true and false cases, provided preceding statements complete normally. At the same time, the access decision is not mixed with the audit recording result.

A useful rule of thumb: **put side effects that must occur unconditionally in separate statements**, and keep conditional expressions focused on reading state and returning `boolean`.

### 6.3. Methods with side effects only run when their branch is taken

```java
if (isEligible() && sendNotification()) {
    markCompleted();
}
```

`sendNotification()` runs only if `isEligible()` returns `true`. This might match the intent, but embedding it in the condition hides the notification step and makes reading the code harder. If sending a notification is a business action, split it:

```java
if (isEligible()) {
    boolean sent = sendNotification();

    if (sent) {
        markCompleted();
    }
}
```

Both snippets can achieve the same effect in simple scenarios; the latter clearly presents the action, the handling condition, and places where logging, retries, or error handling fit naturally.

### 6.4. Repeated evaluation in loops

```java
while (hasNextItem() && hasCapacity()) {
    processNextItem();
}
```

On each loop check, Java evaluates from left to right. If `hasNextItem()` returns `false`, `hasCapacity()` is not called on that iteration. On the next evaluation, the methods may return different values.

Hence, a `while` or `for` condition must be understood as an expression **re-evaluated as the loop progresses**, not a value computed once and kept constant. Avoid calling methods that mutate state unexpectedly inside loop conditions, since bugs may appear only after a certain number of iterations.

## 7. Nullable `Boolean`: short-circuiting does not solve every error automatically

`&&` and `||` accept `Boolean`, but Java must **unbox** it to `boolean` to decide execution direction. If the operand that needs to be evaluated is `null`, unboxing throws a `NullPointerException`.

```java
Boolean approved = null;
boolean ready = true;

boolean result = ready && approved; // Throws NullPointerException
```

With `ready == true`, the right side must be evaluated and `approved` is unboxed. However, if `ready == false`, `approved` is skipped and the entire condition evaluates to `false`.

In many cases, the intended meaning is "only `Boolean.TRUE` counts as true". In that case:

```java
Boolean approved = null;

boolean result = Boolean.TRUE.equals(approved); // false, does not throw
```

Or if you need to guard before unboxing:

```java
boolean result = approved != null && approved;
```

For a tri-state flag (`true`, `false`, `null`), define explicitly how business logic should handle `null` rather than relying on short-circuiting by accident.

The same issue occurs with the `?:` operator when the condition has type `Boolean`:

```java
Boolean flag = null;
// String label = flag ? "on" : "off"; // NullPointerException due to unboxing
String label = Boolean.TRUE.equals(flag) ? "on" : "off";
```

## 8. Ternary operator `?:`: only one branch is executed

Structure:

```java
result = condition ? valueWhenTrue : valueWhenFalse;
```

Java evaluates `condition` first. If true, only `valueWhenTrue` is evaluated; if false, only `valueWhenFalse` is evaluated. The unselected branch **does not run**. This is an expression-level branch selection, not an AND/OR operator.

```java
String title = isGuest()
        ? loadGuestTitle()
        : loadMemberTitle();
```

Only one of the two title-loading methods is called each time the expression is evaluated. Both branches must still be valid in type and syntax at compile time, even though one branch is not taken at runtime.

When each branch merely computes a simple value, `?:` is usually concise and readable. When a branch has multiple side effects or needs exception handling, using `if/else` is generally clearer:

```java
String title;
if (isGuest()) {
    title = loadGuestTitle();
} else {
    title = loadMemberTitle();
}
```

If a `?:` expression has different branch types, Java may perform type conversion, boxing, or unboxing on the **selected** value. Therefore, do not infer that just because the other branch does not run, the result cannot throw an exception.

## 9. Does short-circuiting guarantee every operation is safe?

**No.** It guarantees evaluation order and conditional evaluation, but it does not turn methods into unconditionally safe operations.

- **Exception on the left side:** If `loadStatus()` throws an exception, Java does not evaluate the right side; neither `&&` nor `&` can continue normally.
- **Exception on the right side:** If logic requires evaluating the right side and that method throws an exception, the exception still propagates according to normal rules.
- **Concurrent state changes:** `resource != null && resource.isReady()` does not automatically create an atomic transaction. For variables/state shared across threads, proper synchronization or data design is needed.
- **A false condition can still have side effects in the evaluated part:** `checkAndUpdate() && otherCheck()` may alter state in `checkAndUpdate()` even though the overall expression result is `false`.

If you want error control or guaranteed state updates, express that using appropriate program constructs: separate statements, `try/catch` where needed, transactions, or synchronization mechanisms. Logical operators do not replace these mechanisms.

## 10. Common code-reading mistakes

| Error-prone pattern | Issue | Appropriate pattern or mindset |
| --- | --- | --- |
| `item != null & item.isValid()` | Right side still runs when `item == null` | Use `item != null && item.isValid()` |
| `index < data.length && data[index] > 0` | `data != null` and `index >= 0` not checked first | Check prerequisite conditions from left to right |
| `isAdmin \|\| isOwner && active` | `&&` has higher precedence than `\|\|`, may bypass `active` | Add parentheses matching business rules |
| `flag && ++count > 0` | `count` is not incremented when `flag` is false | Increment counter in a separate statement if mandatory |
| `allowed \|\| writeAudit()` | Audit is skipped when `allowed` is true | Write audit in a separate statement |
| `Boolean nullable && otherCheck()` | May throw `NullPointerException` during unboxing | Define `null` policy; use `Boolean.TRUE.equals(...)` when appropriate |
| Using `&` to force two methods to run | Side effects are hidden inside an expression | Call the methods in two statements and combine results |

Remember that "short-circuiting" does not mean Java evaluates parts in random order. Java **evaluates from left to right**, continuing only through the parts still needed.

## 11. How to analyze a complex expression yourself

When encountering a hard-to-read condition, you can follow four steps:

1. **Add parentheses according to precedence.** Determine the scope of `&&`, `||`, and `?:`.
2. **Mark every method with side effects.** Note which methods mutate state, perform I/O, or can throw exceptions.
3. **Trace from left to right.** With `&&`, stop the branch upon hitting `false`; with `||`, stop the branch upon hitting `true`. For `&`, `|`, and `^`, consider both sides absent abrupt completion.
4. **Check boundary cases.** Test `null`, empty collections/arrays, negative indices, nullable `Boolean`, and values causing early termination.

Example:

```java
boolean canProceed =
        (user != null && user.isActive())
        && (hasSubscription() || hasTrial())
        && remainingSlots > 0;
```

Execution order:

- If `user == null`, Java skips everything that follows.
- If `user` is inactive, Java also stops with `false`.
- If `hasSubscription()` returns `true`, Java does not call `hasTrial()`.
- If neither subscription nor trial is present, Java does not check `remainingSlots > 0`.
- Only when all preceding conditions are true does Java check the remaining slot count.

This analysis technique can be applied directly when reading real code, diagnosing why metrics do not increment, tracing why an API call never happens, or explaining why an exception only appears for certain inputs.

## 12. Official documentation

The rules in this lesson are based on the **Java Language Specification 27**:

- [JLS §15.7 — Evaluation Order](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.7): evaluation order and abrupt completion.
- [JLS §15.22.2 — Boolean Logical Operators](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.22.2): `&`, `|`, `^` on booleans.
- [JLS §15.23 — Conditional-And Operator](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.23): short-circuit rules for `&&`.
- [JLS §15.24 — Conditional-Or Operator](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.24): short-circuit rules for `||`.
- [JLS §15.25 — Conditional Operator](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html#jls-15.25): the `?:` operator and which branch is evaluated.
- [JLS §5.1.8 — Unboxing Conversion](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-5.html#jls-5.1.8): `Boolean` conversion to `boolean` and the `null` case.
- [JLS §6.3 — Scope of a Declaration](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-6.html#jls-6.3): pattern variable scope depending on check outcomes.
