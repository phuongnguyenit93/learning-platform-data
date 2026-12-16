# Short-Circuit Conditions and Affected Control Edges

In Java, the expressions `a && b` and `a || b` **do not necessarily evaluate both operands**. If the value of `a` already determines the outcome, `b` is skipped. This mechanism is called **short-circuit evaluation**. Although it occupies just one line of code, it creates distinct **control edges** that determine which instructions execute, which state propagates to subsequent statements, and which exceptions can occur.

This lesson belongs to the **Control Flow** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The goal is to view a Java condition as a **control-flow graph (CFG)**, recognize which condition guards a potentially failing call, and understand why static analysis over AST, bytecode, or IR must accurately model control edges. This is foundational for reading null warnings, detecting bugs and security risks, evaluating false positives, and integrating Java tools in IDEs, builds, and CI.

## Learning Objectives

After this lesson, you will be able to:

1. Explain when the right-hand operand of `&&` or `||` is evaluated, and distinguish them from `&` and `|` on `boolean` expressions.
2. Break a compound conditional expression into decision nodes and **true/false edges** in a CFG.
3. Infer variable states along each edge, especially for null checks and *path-sensitive data-flow analysis*.
4. Identify side effects, calls, and exceptions that are skipped or executed by a short-circuit branch.
5. Explain static analysis warnings related to guards, security checks, and test coverage.

## 1. Short-Circuit Semantics of `&&` and `||`

Both operators apply to operands of type `boolean` or `Boolean` unboxable to `boolean`. Java evaluates the **left operand first**. Only after obtaining the left result does Java decide whether to evaluate the right operand.

| Expression | Left-Hand Value | Evaluate Right-Hand Side? | Result |
|---|---|---|---|
| `a && b` | `false` | **No** | `false` |
| `a && b` | `true` | Yes | Value of `b` |
| `a \|\| b` | `true` | **No** | `true` |
| `a \|\| b` | `false` | Yes | Value of `b` |

This is an **execution control** rule, not merely a Boolean truth table. The final truth table of `&&` matches logical AND, yet the crucial distinction for static analysis is that **`b` may not run at all**.

### 1.1. Observable Example

```java
class ShortCircuitDemo {
    static boolean left(boolean result) {
        System.out.print("L ");
        return result;
    }

    static boolean right() {
        System.out.print("R ");
        return true;
    }

    static void run() {
        System.out.println(left(false) && right()); // L false
        System.out.println(left(true)  && right()); // L R true
        System.out.println(left(true)  || right()); // L true
        System.out.println(left(false) || right()); // L R true
    }
}
```

`right()` only runs when `&&` sees `true` on the left or `||` sees `false` on the left. If `right()` writes logs, sends a request, modifies a collection, or throws an exception, those behaviors can likewise occur only on paths that actually evaluate `right()`.

### 1.2. How Do `&&` and `||` Differ from `&` and `|`?

With `boolean` operands, `&` and `|` still compute logical AND/OR, yet **evaluate both operands** along normal flow. For integral types, they are bitwise operators; the same interpretation must not be applied across all data types.

```java
static boolean safe(String text) {
    return text != null && text.length() > 0;
}

static boolean unsafe(String text) {
    return text != null & text.length() > 0;
}
```

If `text == null`, `safe` returns `false` without calling `length()`, whereas `unsafe` evaluates `text.length()` and throws `NullPointerException`. The `^` operator on `boolean` also evaluates both sides for XOR, with no short-circuit rule like `&&`/`||`.

**Do not replace `&&` with `&`, or `||` with `|`, simply because their final Boolean truth tables match.** When side effects or exceptions exist, the two programs can behave significantly differently.

## 2. A Single-Line Condition Creates Multiple CFG Edges

A **Control-Flow Graph (CFG)** is a graph of **basic blocks** or execution nodes and edges showing which steps the program can execute next. At a basic level, a Boolean condition produces two edges: **true** and **false**. With short-circuiting, each operand can create a branch before the full Boolean expression finishes.

Consider:

```java
static boolean eligible(String name, boolean enabled) {
    return enabled && name != null && !name.isBlank();
}
```

`String.isBlank()` exists since Java 11. The code calls `isBlank()` only if `enabled` is `true` **and** `name` is non-null.

Simplified control-flow diagram:

```text
            [B0: enabled?]
             /          \
        false            true
          |                |
          |          [B1: name != null?]
          |           /             \
          |         false           true
          |           |               |
          |           |         [B2: !name.isBlank()?]
          |           |            /         \
          |           |          true        false
          |           |           |            |
          |           |       [B_true]         |
          |           |           |            |
          +-----------+-----------|------------+
                      |           |
                [B_false]         |
                      |           |
               [return false] [return true]
```

Reading along the edges:

| Path | Checks Executed | Result |
|---|---|---|
| `enabled == false` | Only `enabled` | `false`; does not read `name` via `isBlank()` |
| `enabled == true`, `name == null` | `enabled`, `name != null` | `false`; does not call `isBlank()` |
| `enabled == true`, `name` non-null, empty/whitespace-only | All three checks | `false` |
| `enabled == true`, `name` non-null, non-blank | All three checks | `true` |

In CFG terms, `B2` **is reachable only** from the `true` edge of `B1`, and `B1` is reachable only from the `true` edge of `B0`. This explains how earlier conditions protect later calls. A tool that sees `name.isBlank()` while ignoring the branch structure can falsely report a null error.

### 2.1. Lowering Expressions into Branch Instructions

You do not need to run a VM to know the paths. An analyzer can lower the source expression into an equivalent IR:

```text
entry:
    if (!enabled) goto reject
    if (name == null) goto reject
    t1 = call String.isBlank(name)
    if (t1) goto reject
    goto accept

reject:
    return false

accept:
    return true
```

This IR is **pseudocode**, not literal JVM instructions. Block layout, instruction count, branch-merging techniques, and labels in a real compiler/analyzer may differ. What must be preserved is **the set of feasible paths and observable behavior**, including call order and potential exception points.

### 2.2. Why Can One `if` Statement Contain Multiple Decision Points?

For example, `if (a() && b() && c())` has three conditional checks, even though there is only one `if` keyword. A branch-coverage metric may care about branches inside the expression; a metric counting only `if` statements views it differently. Likewise, *cyclomatic complexity* calculations across tools can vary depending on whether they count logical operators or constructed graph edges. When comparing metrics between IDE and CI, check **the metric definition and how the tool constructs its CFG**.

## 3. Compound Conditions: Combining `&&`, `||`, and Parentheses

In Java, `&&` has higher precedence than `||`. Therefore:

```java
a() || b() && c()
```

is parsed as:

```java
a() || (b() && c())
```

Evaluation flow:

1. Run `a()`; if it returns `true`, both `b()` and `c()` are **skipped**.
2. If `a()` returns `false`, run `b()`; if `b()` returns `false`, **skip** `c()` and yield `false`.
3. Only when `a()` returns `false` and `b()` returns `true` does `c()` run; the overall expression result equals `c()`.

| `a()` | `b()` | `c()` | Sequence of Calls That Actually Occurred | Result |
|---|---|---|---|---|
| `true` | Did not run | Did not run | `a` | `true` |
| `false` | `false` | Did not run | `a → b` | `false` |
| `false` | `true` | `false` | `a → b → c` | `false` |
| `false` | `true` | `true` | `a → b → c` | `true` |

Changing parentheses to `(a() || b()) && c()` requires `c()` to run when `a()` is `true` **or** when `a()` is `false` and `b()` is `true`. The two expressions can differ in both result and side effects. Analyzers must rely on the **expression tree/AST and operator precedence**, not a flat sequence of call names.

A general CFG for `a || (b && c)`:

```text
         [a()?]
         /    \
       T       F
       |       |
       |     [b()?]
       |      /   \
       |     F     T
       |     |     |
       |     |   [c()?]
       |     |   /    \
       |     |  F      T
       |     |  |      |
   [true]  [false]   [true]
```

Branches with the same result label can merge into one return block, yet preserving the **edges** originating from each check lets us reason accurately about what actually executed.

### 3.1. Negation Operator and Logical Transformations

`!` flips the Boolean result without forcing unevaluated expressions to run. For instance, `!(a && b)` and `!a || !b` produce equivalent results and still evaluate `a` before `b` if `b` needs to run. However, **swapping operands** from `a && b` to `b && a` is not a valid general optimization when operands have side effects, can throw exceptions, or have order-dependent guards.

```java
value != null && value.length() > 0 // Guard before dereference.
value.length() > 0 && value != null // Can throw NPE right on the left side.
```

Even when two expressions differ only in order in pure logic, from a Java standpoint their runtime behavior can diverge.

## 4. Control Edges Carry Conditions for Data-Flow Analysis

A CFG not only tells **where control goes**, it also lets an analyzer annotate what is known along each edge. Given:

```java
boolean nonEmpty(String text) {
    return text != null && !text.isEmpty();
}
```

Nullness analysis can use abstract states `{NULL, NON_NULL, MAYBE_NULL}`:

```text
B0: text != null?
  true  -> state(text) = NON_NULL -> B1
  false -> state(text) = NULL     -> return false

B1: !text.isEmpty()?
  true  -> return true
  false -> return false
```

On edge `B0.true`, `isEmpty()` is guarded. Yet at the `false` return point of the entire expression, `text` can be **null or non-null but empty**. If execution continues after an `if` statement, the analyzer must **join** states across relevant paths; it cannot take `text != null` and apply it indiscriminately everywhere after `if`.

### 4.1. Understand Conditions by Path, Not by Syntax Pattern Alone

| Condition | When Does the Right Side Run? | Note for `x == null` |
|---|---|---|
| `x != null && x.isEmpty()` | Only when `x != null` | Protects `isEmpty()` from null |
| `x == null \|\| x.isEmpty()` | Only when `x != null` | Also protects `isEmpty()` from null |
| `x == null && x.isEmpty()` | Only when `x == null` | **Unsafe**; enters right side specifically when null |
| `x != null \|\| x.isEmpty()` | Only when `x == null` | **Unsafe**; can throw NPE |
| `x != null & x.isEmpty()` | Always runs right side if left finishes | **Unsafe** because `&` does not short-circuit |

The syntactic pattern `x != null` alone does not prove the subsequent call safe. **Which edge leads to the dereference** determines whether the evidence holds.

### 4.2. `||` Also Produces Useful Information

```java
static boolean missingOrBlank(String text) {
    return text == null || text.isBlank();
}
```

`text.isBlank()` runs only on the `text != null` edge. If the full expression evaluates to `false`, we know `text != null` **and** `text.isBlank() == false` along that path. If the result is `true`, **two possibilities** remain: `text == null`, or `text != null` and blank. An analyzer that fails to preserve branch-condition correlations can lose precision, leading to false null warnings or missed valid guards.

### 4.3. A Guard Cannot Protect a Call That Re-Evaluates to a Different Value

```java
static boolean hasValue(java.util.function.Supplier<String> supplier) {
    // Cannot infer that two calls return the same value:
    return supplier.get() != null && supplier.get().length() > 0;
}
```

`Supplier<String>.get()` can return two different values, including `null` on the second call. The guard here protects **the first call's result**, and does not automatically prove the second call's result non-null.

To guard the exact value being used, **read once into a local variable**:

```java
static boolean hasValueSafely(java.util.function.Supplier<String> supplier) {
    String value = supplier.get();
    return value != null && value.length() > 0;
}
```

Local variable `value` is not reassigned between the two checks, so the analyzer can track the guard more accurately. For fields modified by other threads, getters with side effects, or objects mutated through calls, aliasing and concurrency models must also be examined.

## 5. Side Effects and Exceptions Alter Feasible Edges

Short-circuiting decides **whether an operation runs at all**. Thus, comparing only `true/false` values is insufficient when an operand mutates state or can throw an exception.

### 5.1. Skipped Side Effects

```java
static int calls;

static boolean record() {
    calls++;
    return true;
}

static void demo() {
    calls = 0;
    boolean first = false && record(); // first = false, calls = 0.
    boolean second = true || record(); // second = true, calls = 0.
    boolean third = true && record();  // third = true, calls = 1.
}
```

If the right side does not run, incrementing `calls` does not happen either. Placing an audit log or mandatory action on the right side of a short-circuit condition can cause it to be unintentionally skipped.

### 5.2. Exceptions Create Extra Edges Beyond `true`/`false`

```java
static boolean valid(String input) {
    return input != null && parseAndCheck(input);
}
```

Suppose `parseAndCheck` can throw `IllegalArgumentException`. There are at least three important possibilities:

1. `input == null`: whole expression is `false`, `parseAndCheck` **does not run**.
2. `input != null`, `parseAndCheck` returns `true` or `false`: follows the corresponding return-value edge.
3. `input != null`, `parseAndCheck` throws an exception: **does not return** `true` or `false` from the expression; control follows an **exceptional edge** to a matching `catch` or out of the method.

A more complete condition diagram:

```text
          [input != null?]
            /         \
         false        true
           |            |
     [return false]  [parseAndCheck(input)]
                         /     |       \
                      true    false   throw
                       |        |       |
                  [return T] [return F] [catch/exit]
```

Never replace an exceptional edge with a `false` edge. `&&` **does not catch exceptions**, nor does it guarantee the right-hand function completes. When building a CFG from bytecode, the analyzer can observe conditional jumps and exception handler info; it also needs **implicit** exception models for operations such as null dereferences and library calls.

### 5.3. `Boolean` Can Cause Unboxing to Throw NPE

```java
static boolean check(Boolean enabled, String name) {
    return enabled != null && enabled && name != null;
}
```

Here, if `enabled == null`, `enabled && ...` is not evaluated, avoiding unboxing null. However, writing `return enabled && name != null;` converts `enabled` from `Boolean` to `boolean`, which can throw `NullPointerException` **right on the first check**. Both data types and operator structure matter.

For nullable booleans, `Boolean.TRUE.equals(enabled)` clearly expresses intent without unboxing a `null` `Boolean`.

## 6. `if`, `while`, `for`, and Pattern Variable Scope

The semantics of `&&` and `||` apply in every Boolean expression context, not just `if` statements.

### 6.1. Loop Conditions

```java
static final class Node {
    int value;
    Node next;
}

static int countPositivePrefix(Node head) {
    int count = 0;
    Node node = head;
    while (node != null && node.value > 0) {
        count++;
        node = node.next;
    }
    return count;
}
```

On each `while` check, `node != null` is evaluated first. If `node == null`, `node.value` is not accessed and the loop ends. If non-null but `node.value <= 0`, the right side returns false and also ends the loop. After each iteration, `node` can change; the analyzer must recompute state at the **loop header** and reason to a fixed point (*fixpoint*) when the CFG has cycles.

In `for`/`do-while` loops, short-circuit rules still apply to the condition expression, though **condition-evaluation timing** and loop/exit edges differ: `while` and `for` check before each iteration, whereas `do-while` checks after the loop body. When `break`/`continue` appear, the CFG must include the corresponding control edges. Just because a right-hand operand was guarded in the previous check does not mean it stays safe in the next check after variables are updated.

### 6.2. Pattern Variables Are Scoped Only on Matching Paths

Java supports pattern matching for `instanceof`:

```java
static boolean hasLongName(Object object) {
    return object instanceof String text && text.length() >= 8;
}
```

If `object` is not a `String`, `text.length()` is skipped. When it runs, the pattern `String text` has matched and `text` is in scope. This is an example of **flow scoping**: a declaration is usable only along control paths guaranteeing the pattern matched. Swapping the order to `text.length() >= 8 && object instanceof String text` is invalid because `text` is not yet in scope at the point of use.

`||` has a related yet different rule: for instance, `!(object instanceof String text) || text.length() >= 8` can use `text` on the right side because that side runs only when the negated pattern is `false`, meaning the pattern actually matched. Java analysis tools must follow the pattern semantics of the target language version, rather than just counting parentheses.

## 7. Relation to Bug-Detection and Security Rules

| Check Category | Control Edge to Inspect | Risk If Modeled Incorrectly |
|---|---|---|
| Null dereference | `x != null` edge leading to `x.method()` | **False positive** when ignoring guards; **false negative** when treating an unprotective guard as safe |
| Division by zero | `d != 0` edge before `n / d` | False warnings if guarded; missed bugs if guard can be skipped or data changes |
| Index/bounds check | `i >= 0 && i < array.length` edge before `array[i]` | Fails to distinguish fully guarded paths from partially guarded paths |
| Audit/side effect | Condition causing log, write, or update calls to be skipped | Overlooks skipped operation because whole expression still yields a boolean |
| Taint/sanitization | Validation edge leading to sink; validator exceptions | Equating “called validator” with “validated input value” |
| Dead code/coverage | True/false edges from each operand in compound conditions | Miscounting feasible paths or demanding unsuitable test suites |

### 7.1. Security Guards Must Control the Right Operation

```java
static void update(User user, Request request) {
    if (user != null && isAuthorized(user, request)) {
        applyUpdate(request);
    }
}
```

`User`, `Request`, `isAuthorized`, and `applyUpdate` are illustrative types/APIs. The `&&` construct lets the analyzer infer `isAuthorized` is called only when `user != null`, and `applyUpdate` is called only if **both checks completed and returned true**. Still, the CFG alone **does not prove** `isAuthorized` actually enforces proper permissions; that requires method contracts/implementations and business context.

Putting a write operation on the right side of a condition also requires explicit care:

```java
boolean changed = isAuthorized(user, request) && applyUpdateAndReturnSuccess(request);
```

Here `applyUpdateAndReturnSuccess` runs only when `isAuthorized` returns true. If `isAuthorized` throws an exception, the update does not run either. While valid, hiding side effects inside a Boolean expression makes code harder to audit and error-prone during refactoring. In sensitive authorization code, an `if` statement with explicit check and update steps is usually clearer to review.

### 7.2. An “Already Checked” Assumption Can Be Wrong

```java
boolean accepted = isKnown(input) || validateAndRecord(input);
```

If `isKnown(input)` returns `true`, `validateAndRecord(input)` **is not called**. Hence one cannot conclude that every accepted input was checked or recorded by `validateAndRecord`. Conversely, when `isKnown` returns false, that call can produce side effects or throw exceptions. For untrusted data, an analyzer must track exactly **which branch reaches the sink** and the contracts of the checks. Never assume a method named `validate` or `sanitize` suffices to prove safety.

## 8. Representation in AST, Bytecode, and IR

Three different representation levels must all preserve short-circuit semantics:

| Representation Level | Typical Observation | What the Analyzer Must Do |
|---|---|---|
| **Source AST** | `&&`, `||`, `!` nodes, operand order, and parentheses | Lower Boolean operations into conditional branches; link symbols and types; do not pre-evaluate the right operand |
| **JVM bytecode** | Conditional jump instructions such as `ifeq`, `ifne`, `ifnull`, `ifnonnull`, and target labels | Build edges from jump instructions; model stack/locals and exceptions; do not expect a bytecode opcode named `&&` or `||` |
| **CFG/IR** | Basic blocks, true/false/throw edges, calls, and state joins | Compute reachability, narrow state on edges, merge results, and detect error paths |

In bytecode, the compiler can lower `&&`/`||` into **branches and jump labels**, rather than having a dedicated opcode named `&&` or `||`. For instance:

```java
static boolean acceptable(String s) {
    return s != null && s.length() > 0;
}
```

can be represented in **illustrative** bytecode form as:

```text
aload_0                       ; load s
ifnull L_false                 ; null -> skip length call
aload_0
invokevirtual String.length:()I
ifle L_false                  ; length <= 0 -> false
iconst_1
ireturn
L_false:
iconst_0
ireturn
```

Actual label names, offsets, and layout depend on the compiler. The key point is that `String.length()` **has a path only after the null check succeeds**. Beyond the two return paths, a detailed CFG can record exceptional edges at method calls or other operations that can fail.

Inspect compiled artifacts with the JDK:

```bash
javac -g Example.java
javap -c -l -p Example
```

`Example` is an example name: substitute the actual class/file `.java` containing the method you want to inspect. `-c` displays bytecode, and `-l` displays line-number and local-variable metadata if present. `javap` shows what the compiler generated; verifying a static analyzer's conclusions still requires understanding the analyzer's CFG, exception model, and rule configuration.

### 8.1. Why Can IDE and CI Report Differently?

A rule matching `x != null` syntactically may behave differently from a rule building a CFG and tracking branches. A source-only tool differs from a `.class` scanner in having direct access to parentheses, annotations, local names, and exact edit spans; a bytecode tool observes control transfers after compiler lowering. Results also vary with Java version, classpath, generated code, ruleset version, and *flow sensitivity*/*path sensitivity* level. **Differences in warning counts do not automatically prove either tool wrong.**

## 9. Reading Warnings and Designing Tests for Short-Circuit Conditions

When an analyzer reports a bug on the right-hand side of `&&`/`||`, trace the **single path or set of feasible paths** reaching that right-hand side:

1. **Identify operator and types:** is it `&&`/`||` or `&`/`|` on booleans? Is there a `Boolean` requiring unboxing?
2. **Recover the expression tree:** check parentheses and precedence; determine which operands are evaluated before the flagged site.
3. **Attach conditions to edges:** to reach the right side of `a && b`, `a` must be true; to reach the right side of `a || b`, `a` must be false.
4. **Track the exact value:** does the guard protect the same local/field/invocation? A getter called twice can return two different values.
5. **Find side effects and exceptions:** which calls definitely run, which are skipped, and where can execution jump to `catch`?
6. **Verify evidence:** for null/taint/authorization, have all feasible error paths been ruled out? If not, the warning may be valid; if so, document specifically why it is a false positive.

### 9.1. Minimal Useful Test Case Set

For `return a() && b()`, include at least these cases:

| Test Case | `a()` | `b()` | Expectation on Calls |
|---|---|---|---|
| A | `false` | **Not called** | Only `a` runs; returns `false` |
| B | `true` | `false` | Both `a`, `b` run; returns `false` |
| C | `true` | `true` | Both `a`, `b` run; returns `true` |

For `a() || b()`, symmetric cases: `a == true` skips `b`; `a == false` with `b == false/true` both call `b`. If `b()` can throw an exception, add a case where `a` enters `b` and `b` throws. These cases verify both **return values and occurrence of side effects**, avoiding tests that check only the final outcome.

A test suite covering those three cases does not necessarily cover all nested conditions. Criteria like branch coverage, condition coverage, or MC/DC have specific requirements; selection depends on project risk and testing standards.

## 10. Self-Check Exercises

### Exercise 1 — Determine Which Calls Occur

Given `a()`, `b()`, `c()` that only return `boolean` and print their names when called:

```java
boolean result = a() || b() && c();
```

List the sequence of calls if (a) `a()` returns true; (b) `a()` false, `b()` false; (c) `a()` false, `b()` true.

### Exercise 2 — Classify Null Guards

When `text == null`, which expressions **do not throw NPE from calling `length()`**?

```java
// A
text != null && text.length() > 0
// B
text == null || text.length() > 0
// C
text != null || text.length() > 0
// D
text != null & text.length() > 0
```

### Exercise 3 — Draw the CFG

For `if (enabled && input != null && validate(input)) { save(input); }`, label the decision nodes `enabled`, `input != null`, `validate(input)`, and `save(input)`; draw the true/false edges. Is there any path to `save` when `input == null`, ignoring external modification of `input`?

### Exercise 4 — Is an Exception Equal to False?

`isReady() && checkRemote()` runs when `isReady()` returns true, yet `checkRemote()` throws `IOException` (assuming the method validly handles/declares the checked exception). Does the whole expression return false? Along which edge does execution continue?

### Exercise 5 — Calling a Getter Twice

Why can `object.getText() != null && object.getText().length() > 0` be unsafe while `String value = object.getText(); value != null && value.length() > 0` is clearer? Explain how this helps an analyzer prove safety.

### Suggested Answers

- **Exercise 1:** (a) only `a`; (b) `a → b`; (c) `a → b → c`. The final result in case (c) depends on `c()`.
- **Exercise 2:** A and B. C evaluates `length()` when `text == null`; D uses `&` so it still evaluates the right side.
- **Exercise 3:** Each check creates a false edge to the block skipping `save`; only the sequence of three true edges reaches `save`. If `input == null`, the second condition is false and `validate`/`save` do not run.
- **Exercise 4:** No. If the right side throws an exception, the expression does not complete normally; control follows an exceptional edge to a handler or exits to the caller per the program's contract.
- **Exercise 5:** Two getter calls can observe two different values or have side effects. Capturing the value once in a local variable, checking that local, and using the same local makes it easier for the analyzer to track; side effects of subsequent operations still need consideration.

**Key takeaway:** `&&` and `||` are **implicit control structures inside expressions**. Edges leading to the right operand depend on the left operand's result; those edges govern dereference safety, side effects, exceptions, and the evidence static analyzers use to reach conclusions. When reading or writing a Java analysis rule, move from expression tree to CFG, then track state along every edge before judging a warning true or false.
