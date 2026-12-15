# Controlling Fall-Through When Using Colons in `switch` (Java 14 and Later)

> **Context:** Java 14 topic — **Branches and `yield`**. The `case ...:` syntax remains valid and meaningful in modern Java. It permits **fall-through** (continuing execution into the next branch's statement group), so authors must manage control flow explicitly. The `case ... ->` syntax and `switch` expressions standardized in Java 14 eliminate many fall-through bugs. This lesson focuses on behavior that remains valid under the current Java Language Specification, requiring neither an outdated JDK 14 nor preview syntax.

## 1. Learning Outcomes

After completing this lesson, you will be able to:

1. Predict the exact order in which statements execute in a `switch` using `case ...:` labels.
2. Distinguish **accidental fall-through**, **intentional fall-through**, and **multiple labels sharing one body**.
3. Use `break`, `return`, and `throw` appropriately to stop fall-through in a `switch` statement.
4. Use `yield` in its proper role inside a `switch` expression written with `case ...:`.
5. Choose `case ... ->` when writing new logic to eliminate fall-through risks.
6. Compile, run, and verify programs on a current JDK supporting `--release 14`.

## 2. What Is Fall-Through?

In a `switch` using **colons** (`case 1:`), the compiler picks the **starting point of execution** based on the value of the expression after `switch`. Statements then execute sequentially from top to bottom. When execution crosses the next `case` label, Java **does not re-evaluate** the selector condition: if flow has not been interrupted, execution continues into the statements under the new label.

Short example showing two statement groups in a single `switch` statement:

~~~java
switch (code) {
    case 1:
        System.out.println("A");
    case 2:
        System.out.println("B");
        break;
    default:
        System.out.println("Other");
}
~~~

If `code == 1`, the output is **A then B**. If `code == 2`, only **B** is printed. If `code == 9`, only **Other** is printed. Reason: `case 1:` **has no `break`**, so it continues into the statements under `case 2:`; `break` there exits the `switch`.

Flow diagram when `code == 1`:

~~~text
switch(code = 1)
      |
      v
  case 1:   -> print A
      |
      | no terminating statement
      v
  case 2:   -> print B -> break -> exit switch
      |
      X (default does not run)
~~~

**Key takeaway:** `:` is a **label** marking an entry point; it does not create an independent boundary ending each branch. Only the end of the `switch` or an appropriate control-transfer statement prevents continuing. Using `{ ... }` braces in a branch to restrict variable scope **also does not automatically prevent** fall-through.

## 3. Runnable Example: Forgetting `break` Produces Wrong Results

Create the file **`FallThroughBugDemo.java`**:

~~~java
public class FallThroughBugDemo {
    static void withoutBreak(int priority) {
        switch (priority) {
            case 1:
                System.out.println("High priority");
            case 2:
                System.out.println("Medium priority");
            case 3:
                System.out.println("Low priority");
                break;
            default:
                System.out.println("Unknown");
        }
    }

    static void withBreak(int priority) {
        switch (priority) {
            case 1:
                System.out.println("High priority");
                break;
            case 2:
                System.out.println("Medium priority");
                break;
            case 3:
                System.out.println("Low priority");
                break;
            default:
                System.out.println("Unknown");
        }
    }

    public static void main(String[] args) {
        System.out.println("--- Without break ---");
        withoutBreak(1);

        System.out.println("--- With break ---");
        withBreak(1);

        System.out.println("--- Unmatched value ---");
        withBreak(9);
    }
}
~~~

Compile with a current JDK supporting target 14 (such as JDK 21/25):

~~~bash
javac --release 14 FallThroughBugDemo.java
java FallThroughBugDemo
~~~

**Exact output:**

~~~text
--- Without break ---
High priority
Medium priority
Low priority
--- With break ---
High priority
--- Unmatched value ---
Unknown
~~~

Analysis:

- `withoutBreak(1)` enters `case 1:` and prints three lines because the first two groups **do not terminate**; `break` in `case 3:` finally stops the flow.
- `withBreak(1)` enters `case 1:` and stops immediately at that group's `break`.
- `withBreak(9)` does not match `case 1/2/3`, so it jumps straight to `default:`. It does not execute groups 1, 2, or 3 before reaching `default` in this case.

**Practical impact:** forgetting `break` can cause a program to write extra logs, send multiple notifications, mutate multiple states, or trigger unintended operations. The compiler normally does **not** report an error simply because a colon-labeled `switch` statement falls through: that behavior itself is valid.

## 4. Which Statements Stop Fall-Through?

In a standard **`switch` statement**:

| Statement | Control flow | When to use |
| --- | --- | --- |
| `break;` | Exits the innermost `switch` statement to which an unlabeled `break` applies, continuing after `switch` | Prevent `case ...:` groups from falling through once handling is done. |
| `return;` or `return value;` | Exits the current **method**, matching the method's return type | Branch already has the final result and should exit the method. |
| `throw exception;` | Throws an exception; does not continue to labels below in normal flow | Invalid data or an unhandleable case. |
| `continue;` | Jumps to the enclosing loop to which `continue` applies; **`switch` itself is not a loop** | Use only when `switch` is inside an appropriate loop; examine flow intent carefully. |
| End of `switch` body | Exits `switch` normally | Especially useful for the last group when no branches follow. |

Notes:

- `break;` **returns no value**; `break;` in a `switch` statement is not equivalent to `yield value;` in a `switch` expression.
- An unlabeled `break;` exits the innermost construct that can receive it (e.g., `switch` or loop). With multiple nested loops or `switch` blocks, verify the exact target construct.
- `return` differs from `break`: `return` does not run remaining statements in the method. Misusing it can skip necessary steps after the `switch`.
- A `throw` only ends the branch's normal flow; the exception may be caught elsewhere. It is not a statement that "jumps to `default`".

### Conditional `break` Can Still Leak Across Branches

The snippet below is an **illustrative code fragment inside a `switch` statement**, not a standalone program:

~~~java
case 1:
    if (approved) {
        System.out.println("Approved");
        break;
    }
    System.out.println("Not approved");
    // No break on this path.
case 2:
    System.out.println("Continue processing");
    break;
~~~

When `approved` is `true`, `break` stops fall-through. When `false`, the program prints `Not approved` and falls through into `case 2`. To ensure both paths stop at `case 1`, add `break;` **after** the `if` block, or switch to the `->` syntax.

## 5. How Do Two Labels Sharing One Body Differ From Fall-Through With Executed Statements?

In a `switch` written with colons, consecutive labels **with no statements between them** can enter a single shared body:

~~~java
switch (rating) {
    case 1:
    case 2:
        System.out.println("Needs improvement");
        break;
    case 3:
    case 4:
        System.out.println("Satisfactory");
        break;
    default:
        System.out.println("Invalid");
}
~~~

Here both `rating == 1` and `rating == 2` start at the line printing `Needs improvement`. There is no "handle 1 and accidentally run 2's code" step because **there are no statements** between the two labels. The multi-label single-body pattern remains valid.

Comparison:

| Form | Meaning |
| --- | --- |
| `case 1: case 2: doWork(); break;` | Two values select **one shared body**. |
| `case 1: doA(); case 2: doB(); break;` | When 1 is selected, runs `doA()` and then **falls through** to call `doB()`, unless terminated. |
| `case 1, 2 -> doWork();` | Modern arrow syntax for multiple values sharing one action, **without fall-through**. |

The three rows in the table are **syntax fragments** illustrating the difference; `doWork()/doA()/doB()` are hypothetical method names, not a standalone program.

For new code, `case 1, 2 ->` is usually preferred: it clearly states that two values share the same outcome without relying on `break`.

## 6. Intentional Fall-Through: Use Only When Ordering Is Part of Business Logic

There are scenarios where each higher severity level must perform **all** actions of lower levels. In such cases, fall-through can be intentional and remains supported in modern Java.

Create the file **`IntentionalFallThroughDemo.java`**:

~~~java
public class IntentionalFallThroughDemo {
    static void handle(int severity) {
        switch (severity) {
            case 3:
                System.out.println("Page on-call engineer");
                // fall through: level 3 must also create a ticket and log
            case 2:
                System.out.println("Create incident ticket");
                // fall through: level 2 must also log
            case 1:
                System.out.println("Write log entry");
                break;
            default:
                System.out.println("Invalid level");
        }
    }

    public static void main(String[] args) {
        System.out.println("Level 3:");
        handle(3);
        System.out.println("Level 2:");
        handle(2);
        System.out.println("Level 1:");
        handle(1);
    }
}
~~~

Run:

~~~bash
javac --release 14 IntentionalFallThroughDemo.java
java IntentionalFallThroughDemo
~~~

**Exact output:**

~~~text
Level 3:
Page on-call engineer
Create incident ticket
Write log entry
Level 2:
Create incident ticket
Write log entry
Level 1:
Write log entry
~~~

Key points:

1. Use a `// fall through` comment to confirm intent at **the end of a group that can flow into the next group**. This is a useful readability convention; comments **do not alter Java behavior**.
2. Write tests for **every input** and at least one invalid value, since reordering labels or inserting `break` in the wrong place changes business behavior.
3. If the same actions are reused across multiple places, consider extracting dedicated methods and calling them explicitly. If you can switch to `case ... ->` without losing business clarity, do so.
4. Do not use fall-through merely to save a few lines of code: the comprehension and maintenance cost may be higher.

**Code review convention:** when encountering a `case ...:` group with executable statements that does not terminate before the next label, require a clear rationale and test coverage. The Google Java Style Guide also requires a comment flagging potential fall-through at the end of a statement group, except the last group.

## 7. `switch` Expressions Using `:`: `yield` Ends With a Value

Java 14 standardized **`switch` expressions** (JEP 361). A `switch` expression **returns a value**, unlike a `switch` statement which only directs execution flow. The expression form can use `case ...:` with statement groups, but its value-returning exit is **`yield expression;`**.

Create the file **`ColonYieldDemo.java`**:

~~~java
public class ColonYieldDemo {
    static String shippingZone(int zone) {
        return switch (zone) {
            case 1:
            case 2:
                yield "Domestic";
            case 3: {
                String label = "Regional";
                yield label;
            }
            default:
                yield "Unknown";
        };
    }

    public static void main(String[] args) {
        System.out.println(shippingZone(1));
        System.out.println(shippingZone(2));
        System.out.println(shippingZone(3));
        System.out.println(shippingZone(9));
    }
}
~~~

Run:

~~~bash
javac --release 14 ColonYieldDemo.java
java ColonYieldDemo
~~~

**Exact output:**

~~~text
Domestic
Domestic
Regional
Unknown
~~~

Explanation:

- `return switch (...) { ... };` treats the entire `switch` as **an expression** yielding a `String` result.
- Both `case 1:` and `case 2:` share the same body and return `"Domestic"` via `yield`.
- `yield label;` delivers `label` out of the **`switch` expression**, and the outer `return` returns the expression's result from the method.
- `default` ensures remaining `int` values also have a path producing a result. For a `switch` expression, matching possibilities must **cover all inputs**, and every completing execution path must produce a value via `yield`/an appropriate expression branch or throw an exception.
- No `--enable-preview` needed: both `switch` expressions and `yield` have been **standard syntax since Java 14**.

**Distinguishing two important statements:**

| Context | Proper flow terminator | Meaning |
| --- | --- | --- |
| `switch` **statement** with `case ...:` | `break;` | Exits the `switch` statement without producing a value for the `switch`. |
| `switch` **expression** with `case ...:` | `yield value;` | Ends the `switch` expression and produces `value`. |
| `switch` expression with `case ... -> value` | Value after `->` | The arrow rule itself produces the result; no `yield` needed when the right-hand side is a single expression. |
| `switch` expression with `case ... -> { ... }` | `yield value;` inside block | Used when the branch has multiple statements to run before returning a value. |

A `switch` expression written with `:` can also **fall through to the next label** if it has not yet reached `yield` or `throw`. The compiler enforces expression completion rules, yet a path falling into another group **may still be valid** if it eventually yields a value. Thus, **do not rely on the compiler to catch every accidental fall-through**. When intending multiple inputs to share a value, use consecutive labels with no statements between them or `case x, y -> value`.

`break;` cannot be used to finish a `switch` expression with a result. `yield` is not a statement to replace `break` in a pure `switch` statement. In those cases, mixing the roles of the two statements causes compile errors or breaks program intent.

## 8. Preferred Style for New Code: `case ... ->`

The arrow form `case ... ->` was standardized in Java 14 alongside `switch` expressions and is also allowed in **`switch` statements**. **There is no fall-through** from one arrow branch to the next, even when the branch uses `{ ... }`.

### Non-Falling-Through `switch` Statement

Create the file **`ArrowSwitchDemo.java`**:

~~~java
public class ArrowSwitchDemo {
    static void printPriority(int priority) {
        switch (priority) {
            case 1 -> System.out.println("High priority");
            case 2 -> System.out.println("Medium priority");
            case 3 -> System.out.println("Low priority");
            default -> System.out.println("Unknown");
        }
    }

    static String shippingZone(int zone) {
        return switch (zone) {
            case 1, 2 -> "Domestic";
            case 3 -> {
                String label = "Regional";
                yield label;
            }
            default -> "Unknown";
        };
    }

    public static void main(String[] args) {
        printPriority(1);
        printPriority(2);
        System.out.println(shippingZone(2));
        System.out.println(shippingZone(3));
    }
}
~~~

Run:

~~~bash
javac --release 14 ArrowSwitchDemo.java
java ArrowSwitchDemo
~~~

**Exact output:**

~~~text
High priority
Medium priority
Domestic
Regional
~~~

How to read it:

- `case 1 -> ...` executes only branch 1's action when matched, with no `break` required.
- `case 1, 2 -> ...` shares an action across multiple values.
- When the right-hand side is a **block** in a `switch` expression, `yield` (or throwing an exception) is needed to produce a result.
- Do not mix `case ...:` and `case ... ->` branches inside **the same `switch` block**; stick consistently to one syntax style.

The `:` syntax **remains valid** when reading, modifying, and maintaining existing code; it has not been removed from Java. However, when creating independent branches in new code, `->` usually expresses the intent more clearly because it cannot silently fall into the next branch.

## 9. When Are `break` or `yield` Still Not Enough for Readable Code?

### 9.1. Braced Blocks Do Not Stop Fall-Through

~~~java
switch (number) {
    case 1: {
        System.out.println("One");
    }
    case 2:
        System.out.println("Two");
        break;
    default:
        System.out.println("Other");
}
~~~

This is an **illustrative fragment inside a method with an `int` variable `number`**, not a standalone program. With `number == 1`, it still prints **One** then **Two**. Curly braces mainly create scope for variable declarations, not an implicit `break`. In a `switch` using `->`, by contrast, a switch rule finishes according to the rule's structure and does not fall into the next branch.

### 9.2. `default` Does Not Automatically Protect Against Fall-Through

If `default:` follows a `case 1:` with executable statements and no `break`, matching 1 **can still execute the body of `default`**. Placing `default` at the end generally aids readability, but what decides execution is still **whether the execution path terminated beforehand**.

### 9.3. Nesting `switch` Inside a Loop

~~~java
for (int n = 0; n < 3; n++) {
    switch (n) {
        case 1:
            System.out.println("Saw 1");
            break;
        default:
            System.out.println("Not 1");
    }
    System.out.println("End of iteration " + n);
}
~~~

This is an **illustrative fragment inside a method**, not a standalone program. `break` in `case 1:` exits the `switch`, after which `End of iteration 1` is still printed and the loop continues subsequent iterations. To exit the loop entirely, use an appropriate control construct, such as a loop condition, `return` if exiting the method, or a labeled loop when genuinely needed.

### 9.4. Converting From `:` to `->` Requires Rechecking Semantics

Do not mechanically replace every `:` with `->` when legacy code has **intentional fall-through**. For example, severity 3 performs all three actions in section 6: converting blindly to `case 3 ->` with **only** the on-call paging call drops the remaining two actions. Before converting, identify all actions each input must perform; then group or transfer the logic explicitly and re-run tests.

## 10. Decision Table When Inspecting a Branch

| Inspection question | Correct action |
| --- | --- |
| Is this a `switch` statement or expression? | Statements typically use `break` to exit `:` branches; expressions use `yield` to produce a value. |
| Is there another `case` label immediately below the current group? | If so, check whether every path in the current group terminates. |
| Are there statements between two consecutive labels? | No: they share a body; Yes: the upper group can fall through. |
| Must one branch perform work for levels below it? | Document the intent, add a `fall through` comment, and test; consider explicit method calls. |
| Are branches independent of one another? | Prefer `case ... ->` or place `break` consistently. |
| Are there `if`/loop/`try` blocks inside a branch? | Trace every execution path: a `break` inside only one `if` branch does not stop other paths. |
| Is `default` at the end? | Verify the group immediately before `default` cannot fall into it unintentionally. |
| Converting to modern syntax? | Compare outputs and side effects for every value before and after refactoring. |

## 11. Self-Check Exercises (With Explained Answers)

### Exercise 1 — Predict Print Order

~~~java
int x = 2;
switch (x) {
    case 1:
        System.out.print("A");
    case 2:
        System.out.print("B");
    case 3:
        System.out.print("C");
        break;
    default:
        System.out.print("D");
}
~~~

This is a **statement fragment inside a method**. Exact output: **`BC`** (no newline because `print` is used). Java jumps directly to `case 2:`, then continues into `case 3:` due to the missing `break` before label 3.

### Exercise 2 — Change Output to Only `B`

Add `break;` immediately after `System.out.print("B");` in `case 2:`, or convert the entire switch to `case ... ->`. Adding `break` in `case 1:` does **not** fix input `x == 2`.

### Exercise 3 — When to Use `yield`?

Given `String state = switch (status) { ... };` where `case 1:` needs two statements: logging and producing a result string. After logging, write `yield "OK";` to give the `switch` expression the value `"OK"`. `break;` cannot replace `yield "OK";` here.

### Exercise 4 — Converting Intentional Fall-Through

Starting from `IntentionalFallThroughDemo` in section 6, convert it to `case ... ->`. With `severity == 3`, you must still run all three: **Page on-call engineer -> Create incident ticket -> Write log entry**. With `severity == 2`, run the last two actions; with `severity == 1`, only write the log entry. If the output differs, the conversion did not preserve behavior.

### Exercise 5 — Verify Real Compilation

Compile each program **independently**:

~~~bash
javac --release 14 FallThroughBugDemo.java
java FallThroughBugDemo

javac --release 14 IntentionalFallThroughDemo.java
java IntentionalFallThroughDemo

javac --release 14 ColonYieldDemo.java
java ColonYieldDemo

javac --release 14 ArrowSwitchDemo.java
java ArrowSwitchDemo
~~~

Use a **currently supported JDK** whose `javac --help` lists `--release 14` (such as JDK 21/25). There is no need to install an end-of-life JDK 14 or enable preview features. Snippets marked as "illustrative fragments" must be placed inside a method with required variables/methods defined before compiling.

**Lesson completion check:** you can trace for every path the selector value, starting point, executed statements, termination point (`break`/`yield`/`return`/`throw`), and resulting output or side effects.

## 12. Official Technical Sources and Further Reading

- [Oracle — Switch Expressions and Statements (Java SE 26)](https://docs.oracle.com/en/java/javase/26/language/switch-expressions-statements.html): official examples for colons, arrows, and `yield`; recommends arrows to avoid unintended fall-through.
- [Java Language Specification 26 — `switch` Statement, `14.11](https://docs.oracle.com/javase/specs/jls/se26/html/jls-14.html#jls-14.11): control-flow semantics, switch statement groups, and fall-through.
- [Java Language Specification 26 — `switch` Expression, `15.28](https://docs.oracle.com/javase/specs/jls/se26/html/jls-15.html#jls-15.28): rules for a value-producing `switch` expression.
- [OpenJDK JEP 361 — Switch Expressions](https://openjdk.org/jeps/361): Java 14 standardization milestone and rationale for avoiding fall-through.
- [Google Java Style Guide — `switch` statements and expressions](https://google.github.io/styleguide/javaguide.html#s4.8.4-switch): comment convention for intentional fall-through in `:`-labeled groups.

**Long-term guiding rule:** with `:`, always trace **execution flow across labels**; use `break` to stop a `switch` statement and `yield` to return a value from a `switch` expression. In new code with independent branches, prefer `->` to make non-fall-through explicit.