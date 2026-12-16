# Representing `if`, `switch`, and Conditional Operators

## Learning Objectives

After this lesson, you will be able to:

- Explain how `if`, `else if`, `switch`, and the `?:` operator are represented in a **control-flow graph (CFG)**.
- Identify **basic blocks**, true/false conditional edges, **merge/join** points, exit paths via `return`, `throw`, or `break`, and potentially unreachable points.
- Distinguish `switch` statements from `switch` expressions, recognize **fall-through** of `case:` labels, and understand how `case ->` labels work in modern Java.
- Understand **short-circuit evaluation** in conditional expressions, including the ternary `?:` operator.
- Trace a concrete execution path to verify Java static analysis warnings, while recognizing the limits of inspecting syntax or the CFG alone.

This lesson belongs to the **Control Flow** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module helps you understand static analysis of Java source code and bytecode: from CFGs, data flow, and abstract interpretation to bug-detection rules, security risks, and handling warnings in the IDE, build, and CI. Representing branches accurately is the foundation for tools to answer the question: **“Along which execution path can this statement occur?”**

## 1. From Source Code to Control-Flow Graph

A **Control-Flow Graph (CFG)** describes execution locations and possible control transfers between them. A CFG typically consists of:

| Component | Meaning | Example |
|---|---|---|
| **Entry** | Starting point of a method or code segment under analysis | Start of `calculate()` |
| **Basic block** | A sequential list of operations; in the standard model, it has one entry point and control exits at the end of the block | `total = 0; total++;` |
| **Branch/decision** | Point creating path choices based on a condition | `if (ok)`, checking `switch` labels |
| **Edge** | Transition from one block to another | `true` and `false` edges |
| **Merge/join** | Location where multiple paths can meet | Statement after `if/else` |
| **Exit** | Point where the method ends normally or exceptionally, depending on the model | `return`, `throw` |

A **basic block** in an intermediate representation (*IR*) does not necessarily correspond to a single line of Java. A tool may split one expression into multiple operations, merge straight-line statements, or add exceptional edges. Therefore, a CFG is an **execution-flow model**, not a copy of indentation structure or the AST.

Example:

```java
static int abs(int n) {
    int result;
    if (n >= 0) {
        result = n;
    } else {
        result = -n;
    }
    return result;
}
```

A simplified CFG:

```text
                  [Entry]
                     |
              [B1: n >= 0 ?]
               /           \
          true/             \false
             v               v
      [B2: result = n] [B3: result = -n]
             \               /
              \             /
               v           v
              [B4: return result]
                     |
                   [Exit]
```

Here, B1 has **two outgoing edges**; B2 and B3 both lead to B4, so B4 is a **merge/join point**. In a specific call, only one of B2 or B3 is executed. Static analysis usually has to account for both possibilities.

> **Limitation of the example:** When `n == Integer.MIN_VALUE`, `-n` on type `int` still yields `Integer.MIN_VALUE` due to integer overflow under Java semantics. The CFG shows the path; verifying the correctness of an absolute-value algorithm also requires value and arithmetic analysis.

## 2. Representing `if` Without `else`

```java
static int addBonus(int score, boolean eligible) {
    if (eligible) {
        score += 10;
    }
    return score;
}
```

Simplified CFG:

```text
        [Entry]
           |
     [eligible ?]
       /       \
   true         false
    |             |
    v             |
 [score += 10]    |
       \          /
        v        v
       [return score]
           |
         [Exit]
```

Common pitfall: **the `false` branch is not “no edge”**. It goes straight to the statement after `if`. Tools must know this to detect when a variable may be **unassigned** or a resource may be **unclosed** along some paths.

Example:

```java
static int calculate(boolean enabled) {
    int result;
    if (enabled) {
        result = 100;
    }
    return result; // Compile error: result might not have been initialized.
}
```

Because there is a path `enabled == false` to `return` without assigning `result`, Java's **definite assignment** check rejects the code. This is a control-flow/semantic check, not merely a text search for “is there an assignment statement?”.

## 3. `if/else`, `else if`, and Nesting Relationships

### An `if/else` Pair

```java
static String state(int amount) {
    if (amount > 0) {
        return "positive";
    } else {
        return "non-positive";
    }
}
```

Both branches `return`, so **there is no continuation merge block in the method**. It can be represented as:

```text
          [amount > 0 ?]
            /        \
         true        false
          |            |
   [return positive] [return non-positive]
          \            /
                [Exit]
```

Drawing a single shared Exit node is just a diagram convention. In more detailed CFGs, there may be separate exit nodes for each `return` statement.

### `else if` Chains Are Ordered Decisions

```java
static String category(int score) {
    if (score >= 90) {
        return "A";
    } else if (score >= 70) {
        return "B";
    } else if (score >= 50) {
        return "C";
    }
    return "D";
}
```

Simplified representation:

```text
    [score >= 90?] --true--> [return A]
           |
         false
           v
    [score >= 70?] --true--> [return B]
           |
         false
           v
    [score >= 50?] --true--> [return C]
           |
         false
           v
        [return D]
```

If `score == 95`, the program **does not evaluate** `score >= 70`; it has already returned. If `score == 75`, execution follows the false edge of the first condition and then the true edge of the second condition. This differs from **three independent `if` statements**, where multiple conditions can be true at once and multiple branch bodies can run.

### The “Dangling `else`” Rule (`else` Binds to the Nearest `if`)

```java
if (outer)
    if (inner)
        actionA();
    else
        actionB();
```

In Java, `else` belongs to the nearest `if (inner)` that still lacks an `else`. If `outer == false`, **neither `actionA()` nor `actionB()` runs**. Indentation does not change this syntax.

If you want `else` to belong to the outer condition, you must use braces:

```java
if (outer) {
    if (inner) {
        actionA();
    }
} else {
    actionB();
}
```

The AST accurately reflects the nesting structure; the CFG reflects the decision edges produced by that structure. Static analysis must rely on Java's actual structure, not on indentation that a writer might misread.

## 4. Short-Circuit Logical Operators Create Branches Inside Conditions

With **`&&`** and **`||`**, Java evaluates operands from left to right and only evaluates the right operand when needed:

- `A && B`: if `A` is false, `B` is not evaluated; only if `A` is true is `B` evaluated.
- `A || B`: if `A` is true, `B` is not evaluated; only if `A` is false is `B` evaluated.

```java
static int safeLength(String text) {
    if (text != null && !text.isEmpty()) {
        return text.length();
    }
    return 0;
}
```

CFG **inside the condition**:

```text
       [text != null ?]
        /            \
      true           false
       |               |
       v               |
 [!text.isEmpty()?]    |
     /      \          |
  true      false      |
    |         |        |
    v         v        v
 [return   [return 0 / false branch]
 length]
```

The diagram emphasizes one point: on the `text == null` path, the call `text.isEmpty()` **is not executed**. Nullness analysis can infer that at `isEmpty()`, `text` is non-`null`.

Conversely:

```java
if (text == null || text.isEmpty()) {
    return 0;
}
```

This is also a safe check: if `text == null` is true, Java does not evaluate `text.isEmpty()`.

However, the following snippet is **unsafe**:

```java
if (text != null || text.isEmpty()) {
    System.out.println("ok");
}
```

When `text == null`, the left side is false, so the right side **is evaluated**, causing a `NullPointerException`. The parser only sees an `||` operation; CFG analysis combined with nullness information explains the error path.

**Do not confuse `&&`/`||` with `&`/`|` applied to `boolean`**: the latter two operators evaluate both operands (non-short-circuiting). Writing `text != null & !text.isEmpty()` can throw `NullPointerException` even when the left side is false.

### `Boolean` Can Cause an Exception Right at the Condition Node

```java
Boolean approved = null;
// if (approved) { ... } // Unboxing null to obtain boolean: NullPointerException.
```

`if` requires the condition to yield a boolean value after applicable conversions. With the `Boolean` wrapper, **unboxing** can create an exceptional edge before any `true` or `false` edge. A CFG supporting exception analysis must consider this; a simplified CFG modeling only true/false edges may omit the exception.

## 5. Classic `switch` Statements: Multiple Labels, Possible Fall-Through

`switch` selects a branch based on **a selector expression** evaluated before entering `case` labels. Valid selector types depend on the Java version and `switch` form (e.g., suitable primitive integral types, wrappers, `String`, enum; pattern switches in modern Java support additional cases).

Consider a classic `switch statement` using `case:` labels:

```java
static int discount(int level) {
    int result;
    switch (level) {
        case 1:
            result = 10;
        case 2:
            result = 20;
            break;
        default:
            result = 0;
    }
    return result;
}
```

When `level == 1`, execution enters `case 1`, assigns `result = 10`, and then **continues into `case 2`** because `break` is missing, overwriting `result` with `20`. When `level == 2`, it starts at `case 2` and returns `20`. This is **fall-through**: the next label does not automatically terminate the previous branch.

Simplified CFG:

```text
                       [selector = level]
                          /     |      \
                      case 1  case 2  default
                        |        |       |
                        v        |       v
                  [result=10]    |  [result=0]
                        |        |       |
                        +----v---+       |
                        [result=20]      |
                             |           |
                          [break]        |
                             \          /
                             [return result]
```

In this diagram, the edge from `result = 10` to `result = 20` is a **fall-through edge**; the edge from `break` to the code after `switch` is a **switch exit edge**.

If you want `level == 1` to return `10`, add `break` after the corresponding assignment:

```java
switch (level) {
    case 1:
        result = 10;
        break;
    case 2:
        result = 20;
        break;
    default:
        result = 0;
}
```

**Fall-through is not always a bug.** Intentionally grouping multiple labels can be valid:

```java
static boolean isWeekend(int day) {
    switch (day) {
        case 6:
        case 7:
            return true;
        default:
            return false;
    }
}
```

Both `case 6` and `case 7` reach the same `return true` statement. An analyzer should not treat every fall-through edge as an error; it must determine **whether it is intentional branch-body sharing or an unintended overwrite/uncontrolled path**.

### `break` Differs from `return` and `throw`

In the example above, `break` terminates the **nearest enclosing `switch` construct** and transfers control to the statement after `switch`. `return` exits the **method**; `throw` transfers to the exception-handling mechanism. If `switch` is inside a loop, an unlabeled `break` inside `switch` only exits the `switch`, **and does not automatically exit the outer loop**.

The end of a branch may also **not connect to the merge point** if that branch returns or throws an exception. When building a CFG, follow the actual branch-terminating statements rather than assuming all `case` branches converge.

## 6. Arrow `switch` and `switch` Expressions

Since Java 14, `switch` officially supports the **`case ... ->`** syntax and **`switch expression`**. The two forms are related but distinct:

### `switch statement` with Arrow Labels

```java
static void printRole(String role) {
    switch (role) {
        case "admin" -> System.out.println("Administrator");
        case "editor", "author" -> System.out.println("Contributor");
        default -> System.out.println("Other");
    }
}
```

This is still a **statement**: it performs an action without producing a value to assign. Each `->` arm has its own body; there is **no automatic fall-through** to the next arm. With selector `"editor"`, only the second arm is chosen, and then control goes to the statement after `switch` (if any).

### `switch expression` Returning a Value

```java
static int points(int level) {
    return switch (level) {
        case 1 -> 10;
        case 2, 3 -> 20;
        default -> 0;
    };
}
```

Here, the entire `switch (...) { ... }` is **an expression** producing an `int` value. No variable assignment is needed in each branch; the chosen arm's expression yields the result. Arrow labels `->` do not fall through.

If multiple statements are needed to compute the value, use a block and `yield`:

```java
static int pointsWithAudit(int level) {
    return switch (level) {
        case 1 -> {
            int bonus = 5;
            yield bonus + 5;
        }
        case 2, 3 -> 20;
        default -> 0;
    };
}
```

**`yield` transfers a value out of a `switch expression`**, whereas `return` returns from the method. Do not use `break` with a value to return a result from a switch expression in modern Java. When using colon labels `case:` in a switch expression, statements can be grouped and ended with `yield`; execution must never finish a switch expression without producing a value.

### Why Does “Exhaustiveness” Matter?

A `switch expression` must **cover all possible selector values** according to Java's rules. For plain `int`, a `default` branch is the explicit way to handle unlisted values. For some types such as enums, the compiler can prove exhaustiveness via `case` labels without an explicit `default`; behavior when the set of enum constants changes across different code versions requires separate consideration.

In contrast, a regular `switch statement` may match no case at all and **continue after `switch`**. For example:

```java
int count = 0;
switch (level) {
    case 1 -> count++;
    case 2 -> count += 2;
}
System.out.println(count); // For level = 9, still prints 0.
```

An accurate CFG needs an **unmatched-label edge** going straight to the point after the `switch statement` when there is no `default` or other exhaustive coverage.

## 7. `switch` with `null` and Java Versions

An important point in control-flow analysis is that **a valid static type does not guarantee the selector is non-`null`**.

```java
static int rank(String role) {
    return switch (role) {
        case "admin" -> 1;
        default -> 0;
    };
}
```

When `role == null`, this `switch` form throws `NullPointerException`; the `default` branch **is not automatically a `null` handler**.

Since Java 21, pattern matching for `switch` is standardized and allows a `case null` label:

```java
// Java 21+
static String describe(Object input) {
    return switch (input) {
        case null -> "Missing";
        case String text -> "String: " + text;
        case Integer number -> "Integer: " + number;
        default -> "Other";
    };
}
```

With this code, `null` is handled explicitly. Other pattern labels also have rules regarding applicability, variable scope, and exhaustiveness; make sure to align with the Java version configured for the project.

**In static analysis:** if a tool assumes every `switch` always routes `null` to `default`, it may miss a `NullPointerException`. Conversely, with a valid and complete `case null`, a warning claiming “a null selector definitely crashes” can be a **false positive**.

## 8. The Ternary Operator `?:` Is Also a Control Branch

The conditional operator `condition ? whenTrue : whenFalse` is an **expression**, not merely “shorthand syntax for neatness.” The condition is evaluated first, and then **only one of the two result expressions** is evaluated.

```java
static String label(String name) {
    return name == null ? "Guest" : name.strip();
}
```

Conceptual CFG:

```text
             [name == null ?]
               /         \
            true         false
             |             |
             v             v
          ["Guest"]   [name.strip()]
             \             /
              v           v
               [selected value]
                     |
                  [return]
```

The `name == null` path **does not evaluate `name.strip()`**, so the example is `null`-safe. An analyzer that fails to split the two branches of `?:` can easily emit a false warning on the `strip()` call.

### Can It Be Rewritten as `if/else` Without Changing Meaning?

For the example above, we can write an equivalent version:

```java
static String labelVerbose(String name) {
    if (name == null) {
        return "Guest";
    } else {
        return name.strip();
    }
}
```

Both have two paths, differing only in **how they are represented in the AST**. At the CFG level, the main branches and conditions are equivalent in observable behavior.

However, the `?:` operator produces **an expression value** and is therefore subject to **conditional expression typing** rules. The result type may depend on the operands and, for certain reference expressions, target typing. One should not assert that the compiler always lowers `?:` into one specific `if/else` form in bytecode.

### Evaluation Order and Side Effects

```java
static int measure(boolean quick) {
    return quick ? 1 : expensiveCalculation();
}
```

If `quick == true`, `expensiveCalculation()` **is not called**. This matters if that method is costly, throws exceptions, or has side effects. When replacing `?:` with other computations or hoisting both branches into temporary variables, the single-branch evaluation rule must be preserved.

Nested `?:` operators associate **from right to left**. For example:

```java
String grade = score >= 90 ? "A"
             : score >= 70 ? "B"
             : "C";
```

It is equivalent to `score >= 90 ? "A" : (score >= 70 ? "B" : "C")`. In the CFG, the second condition is only evaluated when the first condition is false, similar to an `else if` chain.

### Unboxing Pitfall in the Conditional Operator

```java
static int choose(boolean first, Integer second) {
    return first ? 1 : second;
}
```

In this example, the conditional expression has type `int` according to Java's rules for `int`/`Integer` pairs. If `first == false` and `second == null`, the `second` branch is selected and then **unboxes `null`**, causing a `NullPointerException`. If `first == true`, the `second` branch is not evaluated and that exception does not occur.

This is an important illustration: **the CFG determines which branch runs; type analysis determines which conversions happen; value analysis determines whether that conversion is safe**.

## 9. From AST to CFG, Intermediate Representation, and Bytecode

Different source constructs can produce nearly identical control flow, while the AST preserves syntactic distinctions:

| Source Construct | What the AST Typically Shows | What the CFG Must Represent |
|---|---|---|
| `if (c) A;` | `if` node, condition `c`, body `A` | True edge to `A`, false edge skipping `A`, continuation point |
| `if (c) A; else B;` | Two separate branch bodies | Two choice edges and a merge if execution continues |
| `else if` | Nested `if` inside the `else` branch | Ordered sequence of tests |
| `switch` with `case:` | Selector and branch labels/bodies | Multiple choice edges, fall-through, `break`/`return` |
| `switch` with `case ->` | Isolated arm rules | No fall-through; continuation or value-yielding edges |
| `c ? a : b` | Conditional expression and two operands | Two evaluation branches and one result value |
| `a && b`, `a \|\| b` | Binary logical expression | Short-circuit evaluation; can generate multiple edges |

In an illustrative **three-address IR**, the expression:

```java
int value = enabled ? 10 : 20;
```

can be modeled as:

```text
if enabled goto L_true else goto L_false
L_true:
    t = 10
    goto L_join
L_false:
    t = 20
L_join:
    value = t
```

This is a **control-flow illustration**, not mandatory Java bytecode syntax. In **SSA (static single assignment)** form, where each variable is assigned once, the value at the merge point is typically represented using a *phi function*:

```text
L_true:  t1 = 10
L_false: t2 = 20
L_join:  t3 = phi(t1 from L_true, t2 from L_false)
         value = t3
```

`phi` is not an executable call in Java code. It is a value selection **corresponding to the incoming edge to the merge block**, letting data-flow analysis know which values can appear after branches.

### In JVM Bytecode

The compiler may lower branches into conditional jumps, unconditional jumps, and other instructions. A `switch` on integers can compile to `tableswitch` or `lookupswitch`, depending on label distribution and compiler decisions; a `switch` on `String` can lower into a sequence of hash-based dispatch and string comparisons.

Therefore, **one should not assume a source `switch` always corresponds to a single `tableswitch` instruction**; bytecode analysis tools must construct the CFG from **the actual instructions in the `.class` file**, including compiler-generated branches. Source analysis tools typically build the CFG from AST or IR and can retain original locations to report warnings on the exact lines.

## 10. Unreachable Blocks and Exceptional Edges

Example with a statement unreachable along normal flow:

```java
static int result(boolean valid) {
    if (!valid) {
        throw new IllegalArgumentException("Invalid");
    }
    return 42;
}
```

The `valid == false` path exits via an exception and does not reach `return 42`. However, `return 42` is still reachable when `valid == true`.

If a statement is placed after an unconditional `return`:

```java
static int sample() {
    return 1;
    // System.out.println("never"); // If uncommented, javac reports an unreachable statement.
}
```

the Java compiler enforces **reachability** checks. An unreachable statement differs from a **rare branch**: a rare branch can still execute under a suitable input or state.

In addition to normal edges, some operations can throw exceptions:

- `x / y` with `int` and `y == 0` leads to `ArithmeticException`.
- Unboxing a `null` `Boolean` in a condition leads to `NullPointerException`.
- Method calls or array accesses can throw exceptions.
- `throw` transfers control to an appropriate `catch` handler or out of the method.

**CFG granularity varies across tools.** A CFG modeling only normal flow may omit exceptional edges, whereas correctness/security analyses require recognizing them. When reading a warning, you must know which control transfers the tool considered.

## 11. Synthesis Problem: Building Paths for `if`, `switch`, and `?:`

Consider a Java method using all three constructs:

```java
static String route(String role, int attempts, boolean enabled) {
    if (!enabled || role == null) {
        return "DENIED";
    }

    if (attempts < 0) {
        throw new IllegalArgumentException("attempts");
    }

    String tier = switch (role) {
        case "admin" -> "A";
        case "editor" -> "E";
        default -> "U";
    };

    return attempts == 0 ? tier + "-FRESH" : tier + "-SEEN";
}
```

**Simplified flow diagram:**

```text
                         [Entry]
                            |
                       [!enabled?]
                        /       \
                     true      false
                      |          |
                      v       [role == null?]
                  [DENIED]     /       \
                            true      false
                             |          |
                             v      [attempts < 0?]
                         [DENIED]     /       \
                                    true      false
                                     |          |
                                [throw]    [switch role]
                                          /    |     \
                                       admin editor other
                                         |     |      |
                                        "A"   "E"    "U"
                                          \     |    /
                                         [tier merge]
                                               |
                                         [attempts == 0?]
                                           /          \
                                         true         false
                                          |             |
                                     ["-FRESH"]     ["-SEEN"]
                                            \          /
                                             [return result]
```

Here, `!enabled || role == null` expands into two decisions due to short-circuit rules. After passing both false edges, we know **`enabled == true` and `role != null`**. Hence `switch (role)` does not encounter a `null` selector along this normal path.

Before `switch`, the check `attempts < 0` ensures on the continuation path that **`attempts >= 0`**. After `switch`, `tier` holds one of `"A"`, `"E"`, `"U"`; the `?:` step chooses the suffix based on `attempts == 0`.

### Tracing with Concrete Inputs

| `role` | `attempts` | `enabled` | Main Path | Result |
|---|---:|---|---|---|
| `"admin"` | `0` | `true` | Past two `if`s → case admin → true branch of `?:` | `"A-FRESH"` |
| `"editor"` | `3` | `true` | Past two `if`s → case editor → false branch of `?:` | `"E-SEEN"` |
| `"guest"` | `1` | `true` | Past two `if`s → default → false branch of `?:` | `"U-SEEN"` |
| `null` | `1` | `true` | `role == null` → early return | `"DENIED"` |
| `"admin"` | `2` | `false` | `!enabled` → early return | `"DENIED"` |
| `"admin"` | `-1` | `true` | Past first `if` → `attempts < 0` | Throws `IllegalArgumentException` |

Note: the table lists **chosen paths**; it does not by itself prove that all input combinations have been tested. For example, to test every `switch` label combined with both branches of `?:`, cases such as `role = "editor", attempts = 0` must be added.

### Illustrating When a Warning Can Be True or False

Suppose a tool reports “`switch (role)` may throw `NullPointerException` because `role` is a `String` that could be `null`.” If the tool fully considers the preceding check and the two early-return branches, we can prove that **every normal path reaching `switch` has `role != null`**. The warning at that specific location would be a **false positive**, unless another factor invalidates the assumption (e.g., modified code or a mismatched call model).

However, if the `role == null` condition at the top of the method is removed, that warning becomes a real risk with a clear path: `enabled == true` and `role == null`. In that case, checking names, types, or AST alone is insufficient; **paths** and **values** must be tracked.

## 12. Applying This When Reading Warnings, Reviewing, and Configuring CI

For a warning at a branch, follow this order:

1. **Identify the source construct**: `if/else`, which form of `switch`, `?:`, or logical expression `&&/||`?
2. **Find incoming edges to the warning location**: which conditions must be true/false to reach that line? Are any paths blocked by `return`, `break`, or `throw`?
3. **Track known conditions and data**: do earlier branches prove a reference is non-`null`, a value is within a range, or a selector matches a certain label?
4. **Check path feasibility**: the tool might stitch together independent branches into a path that cannot occur in reality; this can produce false positives in path-insensitive analysis.
5. **Evaluate exceptions and side effects**: unboxing, calls, division, arrays, or APIs can all generate exceptional edges.
6. **Fix according to intended behavior and verify**: add a missing `break`, handle `null`, change `||` to `&&` if logic requires it, add `default` when needed; write tests for critical branches.

In an **IDE**, warnings often point to a single line, while the root cause may lie in an earlier condition. In **build/CI**, source and bytecode analyzers may construct CFGs at different levels of granularity; use the right Java version and inspect the path reported by the tool. A sound quality gate distinguishes **proven violations**, **risks needing verification**, and **false positives** rather than treating every listed branch as a confirmed bug.

## 13. Self-Check Exercises

### Question 1 — Which Branch Can Run?

```java
static int f(int x) {
    if (x > 10) {
        return 1;
    } else if (x > 0) {
        return 2;
    }
    return 3;
}
```

Question: for `x = 15`, does the program evaluate `x > 0`? For `x = 5`, which edges does it take?

### Question 2 — `null` Guard Condition

```java
static boolean hasText(String s) {
    return s != null && s.length() > 0;
}
```

Question: why is `s.length()` not called when `s == null`? What happens if `&&` is replaced with `&`?

### Question 3 — Fall-Through

```java
static int g(int mode) {
    int value = 0;
    switch (mode) {
        case 1:
            value += 1;
        case 2:
            value += 2;
            break;
        default:
            value += 4;
    }
    return value;
}
```

Question: what do `g(1)`, `g(2)`, and `g(9)` return respectively?

### Question 4 — The `?:` Operator and Exceptions

```java
static int h(boolean selectFirst, Integer second) {
    return selectFirst ? 7 : second;
}
```

Question: when `second == null`, when does a `NullPointerException` occur?

### Question 5 — Two Forms of `switch`

```java
int points = switch (level) {
    case 1 -> 10;
    case 2 -> 20;
    default -> 0;
};
```

Question: is this a `switch` statement or a `switch` expression? Can execution fall through from `case 1` to `case 2`?

### Question 6 — Merge Point

```java
int fee;
if (premium) {
    fee = 0;
} else {
    fee = 50;
}
sendInvoice(fee);
```

Question: in the CFG, where does `sendInvoice(fee)` sit relative to the two assignments, and what values can `fee` hold there?

### Answers and Explanations

| Question | Answer |
|---|---|
| **1** | `x = 15` enters the first branch and executes `return 1`, without evaluating the second condition. `x = 5` takes the false edge of `x > 10`, the true edge of `x > 0`, and then `return 2`. |
| **2** | `&&` short-circuits: if the left side is false, the right side is skipped. `&` on two booleans still evaluates `s.length()`, causing `NullPointerException` when `s` is `null`. |
| **3** | `g(1) == 3` because `case 1` adds 1 and falls through to `case 2`, adding 2; `g(2) == 2`; `g(9) == 4`. |
| **4** | When `selectFirst == false`, the expression selects `second` and must unbox `null` to `int`, causing `NullPointerException`. When `selectFirst == true`, only the `7` branch is evaluated. |
| **5** | This is a **switch expression** returning an `int` value; `->` labels do not fall through. |
| **6** | `sendInvoice(fee)` sits after the merge point of the two branches. There `fee` has been assigned on all normal paths and can be `0` or `50`. |

## 14. Checklist and Summary

When reading a Java snippet with branches, ask yourself:

- **Which condition is evaluated first, and which condition is skipped due to short-circuiting?**
- **Where do the `true` and `false` edges lead? Does any branch `return` or `throw` so execution stops continuing?**
- **Does `switch` use `case:` or `case ->`? Are there fall-throughs, `break`, `default`, `yield`, or `case null`?**
- **Which branch does `?:` evaluate, and does the result expression type require conversion or unboxing?**
- **At the merge point, has the variable definitely been initialized? Which values can reach that point?**
- **Is the CFG considering normal flow or also including exceptional edges? Which Java version is being used?**

**Key takeaway:** `if`, `switch`, and `?:` all directly shape **executable paths**. The AST tells you which constructs the program is written in; the CFG turns those constructs into control edges; data-flow analysis and abstract interpretation use those edges to infer states and values. Understanding all three layers helps verify bug or security warnings via **feasible paths**, rather than relying solely on a single keyword or line of code.
