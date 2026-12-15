# Java 7 — Label Grouping, `break`, and Controlling Fall-Through in `switch` with `String`

## Lesson objectives

Since Java 7, `switch` can branch on `String`. Colon-style `switch` syntax (`case ...:`) **remains valid in modern Java**, yet has a crucial characteristic: after matching a `case` label, execution continues running the statements below **until hitting `break`, `return`, `throw`, or the end of the `switch`**, even as it passes other `case` labels. This behavior is called **fall-through**.

This lesson focuses on three skills that go together:

1. **Label grouping:** having multiple `String` values execute the same block without duplicating code.
2. **Placing `break` properly:** ending a branch after handling it, avoiding accidentally running subsequent branches.
3. **Controlling fall-through:** recognizing when falling through is a bug, when it is intentional, and how to choose safer modern syntax.

Examples are verified with Java 17+ syntax, covering both the traditional `switch` available since Java 7 and the arrow (`->`) form stably supported on modern JDKs. All concepts remain applicable; no legacy JDK or deprecated API is required.

## 1. How does `switch` with `String` work?

Consider the basic syntax:

```java
switch (command) {
    case "START":
        // Execute when command is "START".
        break;
    case "STOP":
        // Execute when command is "STOP".
        break;
    default:
        // Execute if no label matches.
}
```

This is an **illustrative syntax snippet**, not a standalone runnable class. When `command` is a non-`null` string, `switch` compares that string against the label values; the matching label determines the **starting execution point**.

Rules to master:

- Labels `case "START":`, `case "STOP":` are **compile-time constant `String` values**. You cannot use a runtime-varying variable as a `case` label; duplicate labels are also invalid.
- Matching is case-sensitive: `"START"` differs from `"start"`, and whitespace is part of the data.
- With the `String` `switch` syntax shown here, handle `null` input **before `switch`**; otherwise, the program can throw `NullPointerException` and will not enter `default` automatically.
- `default` selects a branch only when no `case` matches. `default` is **not** a `null`-handling mechanism for the traditional examples here.
- In colon syntax, a `case` label **does not stop** execution flow by itself. After entering a branch, you must explicitly control where it ends.
- `break;` terminates the nearest enclosing `switch` (when no target label is specified on `break`); statements **after the entire `switch`** still continue running.

A sound mental model is: **the string value picks the entry point; `break`/`return`/`throw` determines the exit point**, rather than each `case` label forming an isolated block on its own.

## 2. Grouping multiple labels with consecutive `case` statements

Suppose a small tool classifies string HTTP methods into groups. Both `GET` and `HEAD` belong to the read group; `POST` and `PUT` belong to the write group. In colon-style `switch` syntax, the straightforward way to group is **placing labels consecutively with no executable statements between them**:

```java
case "GET":
case "HEAD":
    result = "READ";
    break;
```

The snippet above is **one branch inside a `switch`**, not a standalone program. If `method` is `"GET"`, control flows from the `GET` label down to `HEAD` and executes `result = "READ";`. If it is `"HEAD"`, it starts at `HEAD` and runs the same statement. In both cases, `break` exits the `switch`. No extra statements execute between the two labels.

### Complete program: `GroupingBreakDemo.java`

```java
public final class GroupingBreakDemo {
    private static String category(String method) {
        if (method == null) {
            return "INVALID";
        }

        String result;
        switch (method) {
            case "GET":
            case "HEAD":
                result = "READ";
                break;

            case "POST":
            case "PUT":
                result = "WRITE";
                break;

            case "DELETE":
                result = "DELETE";
                break;

            default:
                result = "UNKNOWN";
        }
        return result;
    }

    public static void main(String[] args) {
        System.out.println("GET -> " + category("GET"));
        System.out.println("HEAD -> " + category("HEAD"));
        System.out.println("PUT -> " + category("PUT"));
        System.out.println("DELETE -> " + category("DELETE"));
        System.out.println("PATCH -> " + category("PATCH"));
        System.out.println("get -> " + category("get"));
        System.out.println("null -> " + category(null));
    }
}
```

From the directory containing the file, use JDK 17 or later:

```bash
javac --release 17 -encoding UTF-8 GroupingBreakDemo.java
java GroupingBreakDemo
```

Output:

```text
GET -> READ
HEAD -> READ
PUT -> WRITE
DELETE -> DELETE
PATCH -> UNKNOWN
get -> UNKNOWN
null -> INVALID
```

**Explanation:** `GET` and `HEAD` share the `READ` assignment; `POST` and `PUT` share `WRITE`; `DELETE` has its own branch. `PATCH` matches no label and goes to `default`. `get` does not match `GET` due to case sensitivity. For `null`, the guard at the top of the method returns `INVALID` before `switch` runs.

`default` in the last position does not strictly require `break` because no branches follow below it; however, whether to include `break` should be decided based on **actual position and execution flow**, not simply the name `default`.

### How does label grouping differ from fall-through with actions?

Compare two cases:

```java
// A. Label grouping: no statements between the two cases.
case "GET":
case "HEAD":
    result = "READ";
    break;

// B. Fall-through AFTER executing a statement.
case "critical":
    actions.append("PAGE");
case "warning":
    actions.append("LOG");
    break;
```

These are **two illustrative snippets in separate `switch` blocks**; do not place them consecutively out of context. Case A combines multiple labels for **one shared action**. In Case B, when input is `critical`, the program runs **two consecutive actions** because there is no `break` after `PAGE`. That is fall-through with executable statements, which usually warrants closer review.

## 3. `break` controls where a branch ends

In a traditional `switch`, `break;` exits the current `switch` construct. It does not mean exiting the method and does not automatically exit an enclosing loop.

| Construct | Effect | When to Use |
| --- | --- | --- |
| `break;` inside `switch` | Leaves nearest `switch`; continues after the `switch` block | When the branch is complete and lower branches must not run |
| `return value;` | Returns result and leaves the current method | When the branch already has the full result to return |
| `throw new ...;` | Throws an exception, transferring control via exception handling | When input or state is invalid |
| No terminator, statements remain below | Continues executing downward until hitting a stopping point | Only when fall-through genuinely matches requirements |
| `case "A", "B" -> ...` on newer JDKs | An independent switch rule; **does not fall through to the next rule** | Preferred for new code to keep branches cleanly separated |

Example showing `return` replacing `break` in a method that only returns a result:

```java
private static String operation(String value) {
    if (value == null) {
        return "UNKNOWN";
    }
    switch (value) {
        case "GET":
        case "HEAD":
            return "READ";
        default:
            return "OTHER";
    }
}
```

This is an **illustrative method to place inside a class**, without a standalone `main`. Each branch ends with `return`, so no `break` is needed right after it. In the first example, we used a `result` variable and `break` to make the scope of `break` clear.

### What happens if `break` is placed wrongly?

If you remove `break` after `result = "READ";` in `GroupingBreakDemo`, input `GET` will assign `READ` and then **continue running** into the `WRITE` assignment before hitting the next `break`. The method would then return `WRITE` even though `READ` was required. This is a dangerous logic bug because the program **still compiles and runs**, yet returns the wrong result.

For branches with side effects (sending notifications, writing logs, mutating state), the bug can also cause **unwanted extra actions**. `break` is therefore part of program semantics, not mere punctuation.

## 4. Accidental fall-through vs. intentional fall-through

The following experiment has two parts: one snippet **unintentionally missing `break`**, and one snippet **intentionally performing an extra shared step** for high severity.

### Complete program: `FallThroughDemo.java`

```java
public final class FallThroughDemo {
    private static String accidental(String command) {
        StringBuilder trace = new StringBuilder();
        switch (command) {
            case "audit":
                trace.append("AUDIT");
            case "notify":
                if (trace.length() > 0) {
                    trace.append(" -> ");
                }
                trace.append("NOTIFY");
                break;
            default:
                trace.append("SKIP");
        }
        return trace.toString();
    }

    private static String intentional(String severity) {
        StringBuilder actions = new StringBuilder();
        switch (severity) {
            case "critical":
                actions.append("PAGE");
                // Fall through intentionally: a critical event must also be logged.
            case "warning":
                if (actions.length() > 0) {
                    actions.append(" -> ");
                }
                actions.append("LOG");
                break;
            default:
                actions.append("IGNORE");
        }
        return actions.toString();
    }

    public static void main(String[] args) {
        System.out.println("audit=" + accidental("audit"));
        System.out.println("notify=" + accidental("notify"));
        System.out.println("critical=" + intentional("critical"));
        System.out.println("warning=" + intentional("warning"));
        System.out.println("info=" + intentional("info"));
    }
}
```

Run commands:

```bash
javac --release 17 -encoding UTF-8 FallThroughDemo.java
java FallThroughDemo
```

Output:

```text
audit=AUDIT -> NOTIFY
notify=NOTIFY
critical=PAGE -> LOG
warning=LOG
info=IGNORE
```

**Analysis of `accidental`:**

- For `audit`, it runs `trace.append("AUDIT")`; lacking `break`, it falls into the `notify` branch and appends `NOTIFY`. The result is `AUDIT -> NOTIFY`, even assuming the requirement was only to record an audit.
- For `notify`, only the `NOTIFY` portion runs, because the entry point is the `notify` label.
- This is a business bug **if requirements disallow sending a notification after audit**. The compiler cannot know the author's intent.

The fix for the requirement "`audit` only performs audit" is adding `break;` right after `trace.append("AUDIT");`:

```java
case "audit":
    trace.append("AUDIT");
    break;
case "notify":
    trace.append("NOTIFY");
    break;
```

This is a fix **inside `switch`**, not a standalone class. When running the fixed version with `audit`, the result becomes just `AUDIT`.

**Analysis of `intentional`:**

- `critical` requires both paging (`PAGE`) and logging (`LOG`); fall-through executes both in the exact required order.
- `warning` needs only `LOG`; it starts directly at the `warning` branch, skipping `PAGE`.
- Calling something "intentional" must come from **business requirements**, not merely from having a comment. A comment like `// Fall through intentionally` helps readers see intent, yet **does not change Java behavior**.
- If two branches merely need the **exact same** action, using **label grouping with no statements between** is more readable.
- In new code, if multiple conditional actions are needed, consider extracting explicit method calls rather than relying on the ordering of `case` branches.

### Execution trace table

| Value of `severity` | Entry Point | Statements Executed | Result |
| --- | --- | --- | --- |
| `critical` | `case "critical"` | `PAGE`, then `LOG` | `PAGE -> LOG` |
| `warning` | `case "warning"` | `LOG` | `LOG` |
| `info` | `default` | `IGNORE` | `IGNORE` |

Writing an execution trace verifies **side-effect ordering**. A branch with fall-through can still produce seemingly right output on some inputs, so you need to test multiple values rather than only the happy path.

## 5. `break` inside a `switch` nested in a loop

A common misconception: "`break` inside `switch` stops the enclosing loop." In reality, an unlabeled `break` exits only the **nearest breakable construct**. If a `switch` is inside a `for`, `break` in a `switch` branch exits the `switch`, and then the `for` continues.

### Complete program: `LoopSwitchDemo.java`

```java
public final class LoopSwitchDemo {
    public static void main(String[] args) {
        for (String command : new String[]{"GET", "STOP", "POST"}) {
            switch (command) {
                case "STOP":
                    System.out.println("inside STOP");
                    break;
                default:
                    System.out.println("inside " + command);
            }
            System.out.println("after " + command);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 LoopSwitchDemo.java
java LoopSwitchDemo
```

Output:

```text
inside GET
after GET
inside STOP
after STOP
inside POST
after POST
```

The key observation is that `after STOP` and both lines for `POST` still appear. If business logic genuinely requires **stopping processing all commands after STOP**, design the loop exit explicitly (such as a loop termination condition, a stop flag, or `return` to leave the method altogether). You cannot treat `break;` inside `switch` as a way to stop the entire loop.

Do not confuse `continue` with `break`: `continue` is valid only inside a loop context; in the nested example, it advances to the next loop iteration per `continue` rules, rather than merely "exiting switch and running statements after switch".

## 6. Modern style on JDK 17+: grouping labels without fall-through

Arrow-form `switch` syntax (switch rules) is now stable on modern JDKs. It fits well when **each group of labels represents an independent decision**: you do not want future edits to forget `break` and accidentally run into another branch.

### Complete program: `ModernSwitchDemo.java`

```java
public final class ModernSwitchDemo {
    private static String category(String method) {
        if (method == null) {
            return "INVALID";
        }
        return switch (method) {
            case "GET", "HEAD" -> "READ";
            case "POST", "PUT" -> "WRITE";
            case "DELETE" -> "DELETE";
            default -> "UNKNOWN";
        };
    }

    public static void main(String[] args) {
        System.out.println("GET -> " + category("GET"));
        System.out.println("HEAD -> " + category("HEAD"));
        System.out.println("PUT -> " + category("PUT"));
        System.out.println("PATCH -> " + category("PATCH"));
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ModernSwitchDemo.java
java ModernSwitchDemo
```

Output:

```text
GET -> READ
HEAD -> READ
PUT -> WRITE
PATCH -> UNKNOWN
```

With this syntax:

- `case "GET", "HEAD" -> "READ"` groups multiple labels in **one rule**.
- When the `GET/HEAD` rule is selected, the program yields `READ`; it **does not fall through** to the `POST/PUT` rule.
- The example is a **switch expression**, returning a value for immediate use in `return`. In a switch expression, a rule with a multi-statement block can use `yield` to supply its result; do not use classic `break` to return a value.
- `break` is also unnecessary to prevent fall-through in arrow-form switch rules of a **switch statement**.
- On JDK 17, when using arrows, labels are separated by commas. This syntax **differs** from the multi-line `case "GET": case "HEAD":` style of traditional switches.

### Which style should you choose?

| Need | How to Express It | Reason |
| --- | --- | --- |
| Reading/maintaining Java 7 code using colon-style `switch(String)` | Consecutive `case` grouping and explicit `break` or `return` | Understand flow accurately, avoid breaking edits |
| Writing new code with multiple labels sharing one result | `case "A", "B" -> value` | Expresses intent directly, no fall-through |
| Multiple branches with independent actions | Each arrow rule is one action; block `{ ... }` when needed | Eliminates dependence on subsequent label ordering |
| Truly needing two conditionally related steps | Two actions invoked explicitly, or fall-through with clear docs/tests | Keeps effect ordering easy to verify |
| Value may be `null` | Check `null` per contract before `switch` as shown in examples | Prevents invalid input from accidentally causing NPE |

**Version boundary:** `switch` on `String` arrived in Java 7; switch rules using `->` and switch expressions are features **finalized in newer Java versions** and available in Java 17+. If a project must compile with `--release 7`, do not copy `->` syntax into that codebase. If the project runs on Java 17+, choose the syntax suited to your expressive goal and project conventions.

## 7. Common mistakes when grouping labels and placing `break`

### 7.1. Using fall-through to express two labels with the same action

```java
case "GET":
    result = "READ"; // No need to run a statement here if grouping labels.
case "HEAD":
    result = "READ";
    break;
```

This outputs `READ` for both labels, but for input `GET` the assignment runs **twice**. If that assignment is later replaced with a side-effecting call, this structure can introduce a bug. When the intent is simply one shared action, write:

```java
case "GET":
case "HEAD":
    result = "READ";
    break;
```

Both snippets are examples **to place inside a `switch`**, not standalone runnable programs.

### 7.2. Forgetting `break` after a branch that already performed an action

If a branch logs, calls an API, or mutates data and lacks `break`, it can proceed to execute the action of the branch below. The issue is not that the compiler is wrong: it is valid behavior per the language specification, yet **wrong per requirements**. Write tests for inputs matching the label **immediately before** the next label; this is an effective way to catch fall-through bugs.

### 7.3. Assuming `default` is always last or prevents fall-through automatically

In a colon-style switch, `default` is also a label. It can appear in positions other than the end of the block; if labels or statements follow it without a terminator, control can still continue running. Placing `default` at the end is a readability choice, not a substitute for understanding control flow.

### 7.4. Overlooking `null` values and case differences

Traditional `switch` with `String` does not automatically normalize `"get"` into `"GET"`. If case-insensitive input must be supported, **define input normalization rules**. If `null` is a possible input, explicitly decide whether to return an error, a special value, or throw an exception **before** `switch`. `default` does not handle that on your behalf in the examples above.

### 7.5. Treating `break` and `return` as identical

`break` inside a loop-nested switch still runs code after the switch and subsequent loop iterations; `return` exits the method. Replacing `break` with `return` to "fix a fall-through bug" can **skip work after `switch`**. Choose according to the required control flow.

### 7.6. Duplicate labels or non-constant values

`case` labels in the same `switch` must have distinct values; string labels must be proper compile-time constants. For instance, `case "GET":` appearing twice in the same `switch` causes a compile-time error. A variable assigned at runtime does not become a valid `case` label.

## 8. Verifying with tests having expected inputs and outputs

For a `switch(String)` block, build a test matrix **before concluding the label grouping is right**:

| Experiment | Input | Expected Result | What Needs Proving |
| --- | --- | --- | --- |
| `GroupingBreakDemo` | `GET`, `HEAD` | `READ` for both | Two labels are grouped properly |
| `GroupingBreakDemo` | `POST`, `PUT` | `WRITE` for both | Second group does not overwrite first |
| `GroupingBreakDemo` | `DELETE` | `DELETE` | Single branch stops properly |
| `GroupingBreakDemo` | `PATCH` | `UNKNOWN` | `default` handles unmatched cases |
| `GroupingBreakDemo` | `get` | `UNKNOWN` | String labels are case-sensitive |
| `GroupingBreakDemo` | `null` | `INVALID` | Guard before switch prevents NPE |
| `FallThroughDemo` / `accidental` | `audit` | `AUDIT -> NOTIFY` **in buggy version** | Evidence that missing `break` causes extra action |
| `FallThroughDemo` / `intentional` | `critical` | `PAGE -> LOG` | Intentional fall-through is verified |
| `FallThroughDemo` / `intentional` | `warning` | `LOG` | Does not run `PAGE` for lower severity |
| `ModernSwitchDemo` | `GET`, `HEAD`, `PUT` | `READ`, `READ`, `WRITE` | Arrow rules do not fall through |
| `LoopSwitchDemo` | Command sequence containing `STOP` then `POST` | Still shows `after STOP` and `POST` output | `break` exits switch, not the loop |

For code with real side effects, tests should observe **invocation counts**, **call ordering**, and **final state**, not just a single output string. For instance, if the requirement is "`audit` sends no notification", the result `AUDIT -> NOTIFY` must be marked a **business FAIL**, even though the program runs without throwing an exception.

### Practice exercises

**Exercise 1.** In `GroupingBreakDemo`, intentionally remove `break` after `READ` and run with `GET` and `HEAD`. Explain why both become `WRITE`. Put `break` back, rerun, and compare.

**Exercise 2.** Add the `"PATCH"` label to the `POST/PUT` group if the application's contract classifies it as a write group. Retest `PATCH` and `GET` to confirm the read group is unchanged.

**Exercise 3.** Fix `FallThroughDemo.accidental` so `audit` returns only `AUDIT`. Why does adding `break` in the right place resolve the bug, whereas adding `break` at the end of `notify` is not enough?

**Exercise 4.** Move `"GET", "HEAD"` handling to arrow form in `ModernSwitchDemo`, vary several inputs, and compare how fall-through is controlled between the two forms.

**Exercise 5.** In `LoopSwitchDemo`, a new requirement is to stop the *entire loop* upon encountering `STOP`. Revise the control flow explicitly and predict the output before running.

### Code review checklist

- [ ] Adjacent `case` labels are grouped because they **share an action**, not from accidentally missing `break`.
- [ ] Each branch in a colon-style switch has a clear endpoint: `break`, `return`, `throw`, or fall-through **explained and tested**.
- [ ] Branches that mutate state or call services are not executed additionally by accident.
- [ ] `null`, case sensitivity, and unmatched values are handled.
- [ ] The placement of `default` and statements following it have been checked.
- [ ] `break` in `switch` is not confused with exiting an enclosing loop or method.
- [ ] For new Java 17+ code, `->` rules have been considered when fall-through is not needed.
- [ ] Test cases exist for **first label in a group, last label in a group, label right before `break`, `default`, and intentional fall-through cases**.

## Official Documentation

- [Java Language Specification 17 — §14.11 switch Statements](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.11): label rules, control flow, and distinctions among switch statement forms.
- [Java Language Specification 17 — §15.28 switch Expressions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.28): how switch expressions return values.
- [Oracle Java SE 7 Language Enhancements](https://docs.oracle.com/javase/7/docs/technotes/guides/language/enhancements.html): milestone introducing `String` support in `switch`.

**Takeaway:** In a colon-style `switch`, **the label chooses where to start, and `break` chooses where to stop**. Group labels when they share an action; allow fall-through across **executable statements** only when required and verified by tests. In modern Java, arrow-form switch rules express independent branches without accidental fall-through.