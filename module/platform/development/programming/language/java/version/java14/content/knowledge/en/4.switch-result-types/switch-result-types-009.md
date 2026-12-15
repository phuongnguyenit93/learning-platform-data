# Refactoring Long Switches While Preserving Side-Effect Order

When converting a multi-branch `switch` into a **switch expression** (producing a result) or consolidating repetitive branches, the goal is not merely shorter code. The refactored code must preserve the exact **return value, control-flow paths, and order of observable side effects**: logging, updating counters, mutating state, calling services, writing files, throwing exceptions, and so on.

From Java 14 onward, `switch expression` and `yield` have been standard features, still used across modern Java. The `case ... ->` syntax cleanly separates branches; however, mechanically changing `case ...:` to `->` can silently drop **fall-through** behavior. Furthermore, moving a method call to a new position may keep the computed value intact while altering logs, state, or when an exception occurs.

This lesson focuses on **switch result types** while preserving behavior when optimizing long branches. The examples compile with Java 17+ without preview flags.

## 1. What does "behavioral equivalence" include?

Two ways of writing a `switch` are truly equivalent for business requirements only when they preserve all relevant aspects:

| Aspect | Review question |
|---|---|
| **Value / result** | Does the same input produce the same value with the exact required type? |
| **Order of side effects** | Do logs, metrics, variable updates, API calls, and writes happen in the exact same sequence? |
| **Execution count** | Are the selector expression and side-effecting functions still called the exact same number of times? |
| **Execution conditions** | Was a side effect that previously ran in only one branch moved outside to run for every branch? |
| **Exceptions** | Is the same exception type thrown, at the same stage, after the corresponding side effects? |
| **Control flow** | Do `break`, fall-through, `return`, and post-`switch` operations still behave as before? |

In contexts involving concurrency, network calls, transactions, or shared state, "preserving order" also includes visibility to other tasks. Running one smoke test is only initial evidence; tests must evaluate actual system behavior.

### What is a side effect?

A **pure** computation such as `a + b` (on already-evaluated primitive variables) produces a result without mutating external state. By contrast:

~~~java
audit("start");      // Logs an event
counter++;           // Mutates state
int x = charge();    // May invoke a service or update data
save(x);             // Persists state
~~~

all affect what users or the system observe. Such calls cannot be arbitrarily reordered simply because the final number `x` stays unchanged.

## 2. Understanding both switch forms before refactoring

A **switch statement** executes statements and does not itself produce a return value:

~~~java
int result;
switch (code) {
    case 1:
        result = 10;
        break;
    default:
        result = 0;
}
~~~

A **switch expression** returns a value:

~~~java
int result = switch (code) {
    case 1 -> 10;
    default -> 0;
};
~~~

These two examples are **illustrative snippets** placed where `int code` is already declared.

In a switch expression, if a branch requires multiple statements, use a block and `yield`:

~~~java
int result = switch (code) {
    case 1 -> {
        audit("start");
        int value = calculate(2);
        audit("end");
        yield value;
    }
    default -> 0;
};
~~~

This snippet illustrates the structure; `audit` and `calculate` are methods that must be defined in the enclosing program.

**Distinction:** `yield value;` supplies a value to the enclosing switch expression; `break;` exits a switch statement without returning a value; `return value;` returns from the method. You cannot replace `yield` with `break` to produce a switch expression result.

### Colon labels with fall-through

The construct:

~~~java
case 4:
    audit("pre-common");
case 5:
    result = shared();
    break;
~~~

has two paths: selecting `4` records `pre-common` and then falls through into the code under `case 5`; selecting `5` calls only `shared()`. If both are merged into `case 4, 5 -> shared();`, the `audit("pre-common")` side effect of branch `4` is lost. Moving `audit` before the switch causes branch `5` to emit an unwanted event. You must model **branch-specific side effects** and **shared logic** explicitly.

## 3. Before–after example: same result, same side-effect order

Create the file **`SwitchSideEffectRefactor.java`**. The program includes both the original version (`before`) and the refactored version (`after`) for automated comparison.

~~~java
import java.util.ArrayList;
import java.util.List;

public class SwitchSideEffectRefactor {
    private static final List<String> events = new ArrayList<>();

    private static int select(int code) {
        events.add("select " + code);
        return code;
    }

    private static void audit(String message) {
        events.add("audit " + message);
    }

    private static int calculate(int input) {
        events.add("calculate " + input);
        return input * 10;
    }

    private static int shared() {
        audit("shared");
        return calculate(5);
    }

    // Original switch statement version.
    private static int before(int code) {
        int result;
        switch (select(code)) {
            case 1:
                audit("one");
                result = calculate(2);
                break;

            case 2:
            case 3:
                audit("group");
                int computed = calculate(3) + 1;
                audit("group done");
                result = computed;
                break;

            case 4:
                audit("pre-common");
                // Intentional fall-through to case 5.
            case 5:
                result = shared();
                break;

            default:
                audit("invalid");
                throw new IllegalArgumentException("invalid " + code);
        }
        audit("after");
        return result;
    }

    // Switch expression version preserving behavioral sequence.
    private static int after(int code) {
        int result = switch (select(code)) {
            case 1 -> {
                audit("one");
                yield calculate(2);
            }

            case 2, 3 -> {
                audit("group");
                int computed = calculate(3) + 1;
                audit("group done");
                yield computed;
            }

            case 4 -> {
                audit("pre-common");
                yield shared();
            }

            case 5 -> shared();

            default -> {
                audit("invalid");
                throw new IllegalArgumentException("invalid " + code);
            }
        };
        audit("after");
        return result;
    }

    private static String invoke(boolean oldVersion, int code) {
        try {
            int value = oldVersion ? before(code) : after(code);
            return Integer.toString(value);
        } catch (IllegalArgumentException ex) {
            return ex.getClass().getSimpleName() + ":" + ex.getMessage();
        }
    }

    public static void main(String[] args) {
        for (int code : new int[] {1, 2, 3, 4, 5, 9}) {
            events.clear();
            String oldResult = invoke(true, code);
            String oldTrace = String.join(" > ", events);

            events.clear();
            String newResult = invoke(false, code);
            String newTrace = String.join(" > ", events);

            boolean same = oldResult.equals(newResult)
                    && oldTrace.equals(newTrace);

            System.out.println(
                    code + " | result=" + oldResult + " | same=" + same
            );
            System.out.println("  " + oldTrace);
        }
    }
}
~~~

From the directory containing the file, compile and run with a JDK supporting Java 17:

~~~bash
javac --release 17 SwitchSideEffectRefactor.java
java SwitchSideEffectRefactor
~~~

**Exact standard output:**

~~~text
1 | result=20 | same=true
  select 1 > audit one > calculate 2 > audit after
2 | result=31 | same=true
  select 2 > audit group > calculate 3 > audit group done > audit after
3 | result=31 | same=true
  select 3 > audit group > calculate 3 > audit group done > audit after
4 | result=50 | same=true
  select 4 > audit pre-common > audit shared > calculate 5 > audit after
5 | result=50 | same=true
  select 5 > audit shared > calculate 5 > audit after
9 | result=IllegalArgumentException:invalid 9 | same=true
  select 9 > audit invalid
~~~

**Input-by-input analysis:**

- **`1`:** Calls `select(1)` once, records `audit("one")`, then calls `calculate(2)` to obtain `20`. After the switch completes normally, records `audit("after")`.
- **`2` or `3`:** Both labels share one branch. The sequence is `audit("group")` → `calculate(3)` → `audit("group done")` → result `31` → `audit("after")`. Local variable `computed` holds the value before the completion log runs.
- **`4`:** The original intentionally falls through from `case 4` into `case 5`. The new version creates a dedicated branch with `audit("pre-common")` before calling `shared()`, keeping the exact order.
- **`5`:** The original enters `case 5` directly; the new version uses `case 5 -> shared()`. No `pre-common` event appears.
- **`9`:** Both versions record `audit("invalid")` before throwing `IllegalArgumentException`. `audit("after")` does not run because the switch does not complete normally.

Case `9` shows that preserving exceptions means more than matching the error message; **when the error occurs relative to side effects** matters too.

### What `same=true` verifies

In the sample program, the comparison checks the **value or exception type/message** and the sequence of entries in `events`. This is a transparent, reproducible check for the enumerated inputs. It does not prove behavior across all inputs, concurrency, resources, or external integrations. Production code needs tests tailored to its own data domain and side effects.

## 4. Steps for converting a long switch

### Step 1 — Lock down the "behavioral contract" before editing

For each branch, write down:

1. The branch condition and the fact that **the selector expression is evaluated once**.
2. All side-effecting statements in exact order.
3. Whether fall-through occurs, and if so, into which label.
4. The final value assigned to the result, methods invoked to compute it, and the result type.
5. Exit behavior: `break`, `return`, `throw`, or code continuing after the switch.

Example from the sample program:

| Input | Side-effect sequence in branch | Value or exception |
|---|---|---|
| `1` | `audit one` → `calculate 2` | `20` |
| `2, 3` | `audit group` → `calculate 3` → `audit group done` | `31` |
| `4` | `audit pre-common` → `audit shared` → `calculate 5` | `50` |
| `5` | `audit shared` → `calculate 5` | `50` |
| Other | `audit invalid` | Throws `IllegalArgumentException` |

This table is the behavior map to preserve. Add any real application side effects (database updates, event publishing, I/O) if applicable.

### Step 2 — Keep the selector and pre-switch operations intact

The original uses `switch (select(code))`. The refactored version also keeps `switch (select(code))` so `select` executes once at the exact same point in the method flow. Avoid calling `select(code)` again inside a branch or moving it past observable operations.

In Java, a switch selector expression is evaluated before choosing a branch. **Do not** assume a call in the selector is "read-only" or safe to evaluate twice: it might itself log, increment a counter, or throw an exception.

### Step 3 — Merge labels that share identical behavior

Given:

~~~java
case 2:
case 3:
    audit("group");
    int computed = calculate(3) + 1;
    audit("group done");
    result = computed;
    break;
~~~

both inputs execute the **exact same body**, so it can be replaced with:

~~~java
case 2, 3 -> {
    audit("group");
    int computed = calculate(3) + 1;
    audit("group done");
    yield computed;
}
~~~

This is one branch of a **switch expression**, not a standalone Java program. Merging labels is valid only if both branches truly share the exact same sequence and result, with no per-case statements skipped.

### Step 4 — Turn fall-through with side effects into explicit branches

For `case 4` and `case 5`, simple merging is invalid because branch `4` also executes `audit("pre-common")`. In an arrow-form switch expression, represent both paths explicitly:

~~~java
case 4 -> {
    audit("pre-common");
    yield shared();
}
case 5 -> shared();
~~~

Reuse `shared()` to avoid duplicating the common logic. When extracting a helper method, preserve **the exact call site**, invocation count, and internal order.

In a switch expression using colon labels, `fall-through` can still exist and branches must `yield` to provide a result. Convert to arrow form only after modeling all such paths completely.

### Step 5 — Keep post-switch operations in place

In both sample methods, `audit("after")` runs **after a result has been produced**. Therefore the new version stores the result in a variable and calls `audit("after")` before `return`:

~~~java
int result = switch (code) {
    case 1 -> 10;
    default -> 0;
};
audit("after");
return result;
~~~

This is an illustrative snippet in a method where `code` and `audit` are available.

If you changed this to `return switch (code) {...};` and dropped the trailing code, behavior would change because `audit("after")` would no longer run. Only use the `return switch` shorthand when nothing truly needs to run after branch selection and that matches the method's contract.

### Step 6 — Check the result type before finishing

A switch expression is a **typed expression**. When assigning the result to `int result`, every value-producing path must be compatible with the `int` context. The branches in the sample program all return `int` from `calculate(...)`, `computed`, or `shared()`; `default` throws an exception so it does not have to produce an `int`.

Valid example when `long` is required:

~~~java
long result = switch (code) {
    case 1 -> 10L;
    default -> 0L;
};
~~~

This snippet assumes `int code`. In complex code, do not change the result type merely to satisfy the compiler: changing `int` to `long`, primitive to wrapper, or introducing `null` can affect downstream APIs, comparisons, and exception behavior. If the required type is `int`, verify compatibility of every `yield` expression with `int`.

## 5. Three "optimizations" that break execution order

### Mistake A — Hoisting a side-effecting call outside the switch

**Behavior to preserve:**

~~~java
int result = switch (code) {
    case 1 -> calculate(2);
    default -> 0;
};
~~~

**Behaviorally broken version:**

~~~java
int calculated = calculate(2); // Invoked for every input!
int result = switch (code) {
    case 1 -> calculated;
    default -> 0;
};
~~~

These two snippets are illustrative examples given `int code` and `calculate`. When `code != 1`, the original does not call `calculate(2)`, whereas the hoisted version does. Even though `result` is still `0`, logs or state have been altered.

### Mistake B — Computing the result after logging "done"

**Order to preserve:**

~~~java
audit("group");
int value = calculate(3) + 1;
audit("group done");
yield value;
~~~

**Altered order:**

~~~java
audit("group");
audit("group done");
yield calculate(3) + 1;
~~~

These snippets belong inside a switch expression block. In the first, `calculate(3)` executes **before** `audit("group done")`; in the second, it executes **after**. If `calculate` calls a service, mutates state, or throws an error, this change is especially serious.

### Mistake C — Merging branches without accounting for fall-through

**Version with branch-`4` specific behavior:**

~~~java
case 4:
    audit("pre-common");
case 5:
    result = shared();
    break;
~~~

**Broken version:**

~~~java
case 4, 5 -> shared();
~~~

The broken version drops `audit("pre-common")` when `4` is chosen. The correct version uses two separate arrow branches as shown in Step 4.

### Mistake D — Reordering logging and throwing an exception

If the original branch logged `audit("invalid")` before throwing, the new version must keep that order:

~~~java
default -> {
    audit("invalid");
    throw new IllegalArgumentException("invalid " + code);
}
~~~

Do not drop the log or move it after `throw` (code directly after `throw` is unreachable), and do not move the log into another branch simply because the exception message looks the same.

## 6. Result types, scope, and exception handling

### 6.1. A switch expression must cover all paths

In the `int` selector examples, unlisted values are handled by `default`. A switch expression must cover all valid selector values (**exhaustive**) and cannot complete normally without producing a value.

A branch that does not produce a value can end with `throw`; this is valid:

~~~java
int value = switch (code) {
    case 0 -> 0;
    default -> throw new IllegalArgumentException("Unsupported");
};
~~~

Omitting `default` in an `int` switch expression that lists only a few constants fails to compile due to missing cases. With an `enum` listing every constant, the compiler can confirm exhaustiveness without `default`, though it must still be revisited if the enum evolves.

### 6.2. Do not return the wrong data type

Inside a block branch, write `yield value;` with a value compatible with the switch's result type. The example below is **intentionally invalid**:

~~~java
// Does not compile: requires an int result, but one branch yields String.
int value = switch (code) {
    case 0 -> 0;
    default -> {
        yield "unknown";
    }
};
~~~

If the program requires `int`, provide an appropriate integer value or throw an intentional exception. Do not mix types arbitrarily just to shorten a switch.

In particular, with a primitive result like `int`, switching to a wrapper and introducing `null` on one path can cause an unboxing failure at runtime; consider the result design and non-null requirements of the method.

### 6.3. Separate blocks isolate variable scope

With arrow branches containing multiple statements, `{ ... }` blocks create separate scopes for local variables; each block can declare `value` without collision. When grouping colon-labeled statements, labels do not create their own block scopes, so extracting blocks can eliminate variable name clashes and clarify lifetimes.

Avoid trying to reuse an outer result variable that might remain unassigned along some path; in a switch expression, let each branch `yield` a properly typed value or throw explicitly.

### 6.4. Preserve null-check and exception order

If the selector is a nullable reference, changing null checks or moving the selector call can alter when `NullPointerException` is thrown. When targeting Java 17 compatibility, do not assume `case null` is available in Java 17. In newer modern Java versions, pattern matching for switch expands `null` handling, yet that does not automatically change the contract of the code being refactored.

If the old branch used `try`-with-resources or `finally`, verify resource closing time, logging, and exception propagation. Moving a call across a `try`/`finally` boundary can change both the order and actual exception thrown even if the success value stays the same.

## 7. Verification workflow before declaring two versions equivalent

A practical workflow:

1. **Capture baseline behavior:** Prepare inputs covering every branch, recording values, exception types/messages, object state, and the sequence of observable interactions.
2. **Map fall-through:** Mark every `case ...:` label that can fall through to the next label. Distinguish empty stacked labels sharing a body from a branch that runs side effects before falling through.
3. **Convert group by group:** Keep the selector, transfer statements in exact order, place `yield` where the result is actually ready, and keep post-switch operations.
4. **Verify results and types:** Ensure all normal paths produce properly typed values; check `default`, throwing branches, and special inputs.
5. **Compare traces:** Use test doubles, spies, event lists, or log assertions to verify *exact order* and *exact invocation counts*. Do not assert only on a single result variable.
6. **Check integration:** If branches interact with a database, filesystem, network, or shared state, run appropriate tests to verify transaction boundaries, event timing, and exceptions.

### Minimum test-case matrix

| Case | What to prove |
|---|---|
| Each independent branch | Exact value, no calls from other branches |
| Multiple labels sharing a body | All grouped values exhibit identical behavior |
| Intentional fall-through | Earlier branch runs its own side effects then shared logic; later branch runs only shared logic |
| `default` | Same exception type and timing; logs written before throwing still appear |
| Selector with side effects | Evaluated once, at the exact same position |
| Mid-branch failure | Side effects before the error still occur; operations after the error do not run |
| Boundary result types | No API type changes or unintended boxing/unboxing |
| Post-switch path | Same post-processing before returning |

For the sample program, the matrix `1, 2, 3, 4, 5, 9` exercises all primary paths. When an application uses external data, add boundary values, dependency failures, and isolated state per run; avoid letting one test case leak state into the next.

## 8. Self-check exercises

**Question 1.** The old version runs `audit("begin")`, then `calculate(4)`, then `audit("end")`. Is the new snippet below equivalent?

~~~java
case 1 -> {
    audit("begin");
    audit("end");
    yield calculate(4);
}
~~~

**Answer:** No. `calculate(4)` was moved after `audit("end")`. Store the value from `calculate(4)` before logging `end`, then `yield` the stored value.

**Question 2.** The original has `case 7: audit("special"); case 8: result = shared(); break;`. Can this be replaced with `case 7, 8 -> shared();`?

**Answer:** No. Branch `7` would lose `audit("special")`. Use `7 -> { audit("special"); yield shared(); }` and `8 -> shared()`, keeping the operations inside `shared()` unchanged.

**Question 3.** When converting a switch statement to a switch expression, can every `break;` be replaced immediately with `yield result;`?

**Answer:** Do not convert mechanically. Check which switch or loop each `break` targets, whether the branch has fall-through, when `result` is computed, what runs after the switch, and whether every normal path returns a properly typed result.

**Question 4.** If both versions return `31`, is that enough to prove equivalence?

**Answer:** Not yet. One version might log before calling a service and the other after; one might invoke a service multiple times; or they might throw at different points. Compare side effects, order, and call counts.

**Question 5.** Why does method `after` keep `audit("after")` after `result = switch (...)`?

**Answer:** Because the original behavior records this event after the switch completes normally and before returning the result. Shortening to `return switch (...)` and dropping it would alter the trace.

## Key takeaways

**A type-correct switch expression is not automatically equivalent to the original switch.** Treat **values**, **control paths**, **exceptions**, and **side-effect sequences** as a single unified contract. Merge only labels with identical behavior, express intentional fall-through as explicit branches, keep side-effecting calls in their original positions, and verify with tests that compare execution order.

Language reference documents: [OpenJDK JEP 361 — Switch Expressions](https://openjdk.org/jeps/361) (`switch expression` and `yield` standardized since Java 14); [Java Language Specification, §14.11 — The switch Statement](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.11) and [§15.28 — switch Expressions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.28) (Java 17 specification).