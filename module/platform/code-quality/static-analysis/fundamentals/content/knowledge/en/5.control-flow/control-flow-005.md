# Paths Through `return`, `throw`, `catch`, and `finally`

> **Context:** This lesson belongs to the **Control Flow** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module aims to build an understanding of static analysis for Java source code and bytecode, from control-flow graphs (CFGs), data flow, and abstract interpretation to bug detection, security risks, false-positive evaluation, and integrating tools into IDEs, builds, and CI. This lesson focuses on the paths by which execution can leave a block of statements, especially when `return`, `throw`, `catch`, and `finally` are involved.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **normal completion** and **abrupt completion** of a Java statement or block.
2. Predict execution paths when encountering `return`, `throw`, `catch` clauses, and `finally`, including when these mechanisms are nested.
3. Understand that a `return` expression is evaluated **before** `finally` runs, whereas a new `return` or exception in `finally` can **replace** the pending result.
4. Construct normal and exceptional edges in a CFG; explain their impact on *reachability*, *data flow*, resource-leak detection, and warnings.
5. Distinguish `finally` from `try-with-resources`, understand resource-closing order, and understand **suppressed exceptions**.
6. Read and verify static analysis warnings related to missed branches, masked exceptions, and unreleased resources.

## 1. First, Distinguish the Two Ways a Block Can Finish

A block can **complete normally** when it finishes executing its statements without an abnormal control-transfer event; execution then continues at the statement following the block.

A block **completes abruptly** when there is a control reason that must be handled elsewhere, such as:

- `return`: requests method termination and returns a value to the caller (if any).
- `throw`: throws an object of `Throwable` or a subclass, causing the runtime to search for an exception handler.
- `break`, `continue`: transfers control within a loop or corresponding permitted construct.

This lesson focuses on `return` and `throw`. `catch` can **handle an exception** so control continues normally or transitions to a new abrupt reason. `finally` can execute in both cases before the method or enclosing block finishes.

### Starter Example

```java
static int classify(int value) {
    if (value < 0) {
        throw new IllegalArgumentException("value must be nonnegative");
    }
    if (value == 0) {
        return 0;
    }
    return 1;
}
```

| Input | Path | Result |
| --- | --- | --- |
| `-5` | First check true → `throw` | `IllegalArgumentException` propagates to caller if uncaught |
| `0` | First check false → second check true → `return 0` | Method returns `0` |
| `8` | Both conditions false → `return 1` | Method returns `1` |

After executing a `return` statement, code after it on the **same path** is not executed. After executing `throw`, subsequent statements in the same block are also skipped, unless control reaches an appropriate handler or passes through a `finally` block.

Specifically, `return` inside `try` **does not mean** control jumps straight to the caller when a `finally` block must run. The return value may already be computed, but exiting the method must still pass through `finally`.

## 2. `return`: Ending a Method and When the Value Is Computed

`return` may or may not return a value:

```java
static int square(int n) {
    return n * n;
}

static void logValue(int n) {
    System.out.println(n);
    return; // Valid for a void method
}
```

With `return expression;`, Java evaluates **the expression first**, prepares the return value, and then executes the relevant `finally` blocks. This matters when `finally` modifies variables or state.

### 2.1. Primitive Values Are Locked In Before Entering `finally`

```java
static int example() {
    int points = 10;
    try {
        return points;
    } finally {
        points = 99;
        System.out.println("finally: " + points);
    }
}
```

Calling `example()`:

1. Evaluates the expression `points` to `10`.
2. Runs `finally`, assigning local variable `points = 99` and printing `finally: 99`.
3. Because `finally` completes normally, the method returns **`10`**, not `99`.

Do not think of `return points` as “after everything runs, read the current value of `points`.” The return expression was already evaluated before `finally`.

### 2.2. However, the Returned Object Can Still Be Mutated

```java
import java.util.ArrayList;
import java.util.List;

static List<String> createMessages() {
    List<String> messages = new ArrayList<>();
    try {
        messages.add("before");
        return messages;
    } finally {
        messages.add("after");
    }
}
```

The method returns a **reference** to a list. `finally` mutates **that same object**, so the returned list contains both `"before"` and `"after"`.

| Case | What Is Prepared Before `finally` | Effect of Changes in `finally` |
| --- | --- | --- |
| Returning `int` | Computed integer value | Reassigning the local variable does not change the return value |
| Returning `List` reference | Reference to the object | Mutating the object's contents can be observed by the caller |
| Returning an expression that throws | No successful return value | Exception occurs first; relevant `finally` can still run |

If the expression in `return` **itself throws an exception**, evaluation does not produce a successful return value. Exception handling proceeds according to `try`/`catch`/`finally` rules.

## 3. `throw`: Creating Exceptional Paths

`throw expression;` requires an expression compatible with `Throwable`. When an exception is thrown, Java searches for an appropriate handler along enclosing constructs and the call stack.

```java
static int parsePositive(String text) {
    int value = Integer.parseInt(text);
    if (value <= 0) {
        throw new IllegalArgumentException("Must be positive");
    }
    return value;
}
```

The method has at least three types of outcomes:

- `text = "12"`: the method returns `12`.
- `text = "0"`: `throw new IllegalArgumentException(...)` executes.
- `text = "abc"`: `Integer.parseInt(text)` can throw `NumberFormatException`. There is no explicit `throw` statement at that spot, yet there is still an **exceptional edge** in the graph.

Therefore, the CFG of a Java program can contain exceptional paths **that do not originate from a `throw` keyword**. Other examples include `null` dereference, integer division by 0, out-of-bounds array access, invalid reference cast, and any method call that can throw an exception.

### Checked and Unchecked Exceptions

| Subgroup | Examples | Type / Declaration Consequence |
| --- | --- | --- |
| **Checked exception** | `IOException`, `SQLException` | Compiler requires the method to handle or declare them per checked-exception rules |
| **Unchecked exception** | `NullPointerException`, `IllegalArgumentException`, `ArithmeticException`, subclasses of `Error` | Not required to be declared or caught by checked-exception rules |

“Unchecked” does not mean ignored at runtime. It still transfers control and passes through applicable `finally` blocks. A static analysis tool must care about both implicit failures and exceptions not declared in `throws`.

## 4. `catch`: Which Exceptions Are Handled Where?

A `catch` clause is selected only when an exception originates from **its associated `try` block** (including, in `try-with-resources`, resource initialization and closing per corresponding rules), and the runtime type of the exception is compatible with the `catch` parameter. `catch` clauses are evaluated in **declaration order**, and the first matching handler executes.

```java
static String describe(String text) {
    try {
        int number = Integer.parseInt(text);
        return "value=" + number;
    } catch (NumberFormatException error) {
        return "not a number";
    }
}
```

- `describe("42")` returns `"value=42"`, bypassing `catch`.
- `describe("nope")`: `parseInt` throws `NumberFormatException`, so `catch` runs and returns `"not a number"`.
- Exceptions of other types, if any, propagate to the caller when no matching `catch` exists.

### 4.1. `catch` Ordering and Reachability

Since `IllegalArgumentException` is a superclass of `NumberFormatException`, catch the **more specific type before** the more general one:

```java
static String categorize(String input) {
    try {
        int value = Integer.parseInt(input);
        if (value < 0) {
            throw new IllegalArgumentException("negative");
        }
        return "ok";
    } catch (NumberFormatException error) {
        return "not numeric";
    } catch (IllegalArgumentException error) {
        return "invalid argument";
    }
}
```

The order above is valid: `NumberFormatException` is a subclass of `IllegalArgumentException`, so the specific handler appears first. Reversing the two `catch` blocks makes the `NumberFormatException` handler **unreachable**, causing a compile error.

### 4.2. A `catch` Does Not Catch Exceptions Thrown from Itself

```java
static void rethrowExample() {
    try {
        throw new IllegalArgumentException("original");
    } catch (IllegalArgumentException error) {
        throw new IllegalStateException("from catch");
    }
}
```

`IllegalStateException` raised inside `catch` **is not caught by a sibling `catch` of the same `try`**. It needs a handler in an enclosing construct or propagates to the caller. If a `finally` block is attached to this `try`, `finally` still participates before the new exception propagates out.

### 4.3. Multi-Catch

When multiple exception types share handling logic, Java supports `catch (A | B error)`:

```java
static String readOrFallback(String input) {
    try {
        int parsed = Integer.parseInt(input);
        if (parsed == 0) {
            throw new IllegalStateException("zero");
        }
        return "n=" + parsed;
    } catch (NumberFormatException | IllegalStateException error) {
        return "fallback";
    }
}
```

Types in the same multi-catch must not have a parent–child relationship where one subsumes another. Crucially for static analysis, **each exception type can reach the same handler**, yet different values/paths may originate from there.

## 5. `finally`: Cleanup Block Lying on Multiple Exit Paths

Common structure:

```java
try {
    // Main work
} catch (SomeException error) {
    // Handle matching exception
} finally {
    // Work required when leaving the try construct
}
```

When control leaves the `try`/`catch` construct, `finally` executes if Java execution continues under normal semantics. That includes:

- The `try` block completes normally.
- `try` executes `return`.
- `try` throws an exception handled by `catch`.
- `try` throws an exception with no matching `catch`.
- `catch` completes normally, executes `return`, or throws a new exception.
- Control transfers such as `break`/`continue` exiting the `try` scope.

**Do not say “`finally` always runs in every physical situation.”** Abrupt process termination, JVM crash, a successful `System.exit(...)`, or power loss can prevent the block from executing. Even in a normal program, a non-terminating loop never reaches the point of leaving `try` to enter `finally`.

### 5.1. Combined Example with `return`, `throw`, `catch`, and `finally`

```java
static String loadName(boolean cached, boolean failed) {
    try {
        if (cached) {
            return "cache";
        }
        if (failed) {
            throw new IllegalStateException("storage unavailable");
        }
        return "database";
    } catch (IllegalStateException error) {
        return "fallback";
    } finally {
        System.out.println("audit");
    }
}
```

| `cached` | `failed` | Path in `try` | Does `catch` Run? | Outcome After `finally` |
| --- | --- | --- | --- | --- |
| `true` | `false` or `true` | `return "cache"` | No | Prints `audit`, returns `"cache"` |
| `false` | `false` | `return "database"` | No | Prints `audit`, returns `"database"` |
| `false` | `true` | `throw IllegalStateException` | Yes | `catch` prepares `"fallback"`, prints `audit`, returns `"fallback"` |

In this example, `finally` only prints to the screen and completes normally. Therefore, it **does not alter** the pending return value. If `finally` contains statements that can throw exceptions, the outcome must be re-analyzed.

### 5.2. Crucial Rule: `finally` Can Override the Prior Exit Reason

This table shows the semantic precedence order:

| What Happened Before `finally` | `finally` Completion | Final Outcome |
| --- | --- | --- |
| `return A` | Normal | Returns `A` |
| `throw E1` | Normal | Continues throwing `E1` (or goes to selected handler) |
| `return A` | `return B` | Returns `B`; `A` is replaced |
| `throw E1` | `return B` | Returns `B`; `E1` is masked |
| `return A` | `throw E2` | Throws `E2`; value `A` is not returned |
| `throw E1` | `throw E2` | Throws `E2`; `E1` is masked unless explicitly preserved |

Example of “`return` in `finally`”:

```java
static int overwrittenReturn() {
    try {
        return 1;
    } finally {
        return 2; // Avoid doing this: masks the previous outcome
    }
}
```

`overwrittenReturn()` returns **`2`**, not `1`. There is no mandatory compile error, yet many quality tools warn because `return` inside `finally` is confusing and hides bugs.

Example of “exception in `finally` replacing the original exception”:

```java
static void overwrittenException() {
    try {
        throw new IllegalArgumentException("original");
    } finally {
        throw new IllegalStateException("cleanup failed");
    }
}
```

The caller sees **`IllegalStateException("cleanup failed")`**. The original `IllegalArgumentException("original")` is not automatically attached to `getSuppressed()` in plain `try-finally`.

This is critical when inspecting cleanup code: if `close()` or `flush()` inside `finally` throws a new exception, it can **hide the original failure cause**.

## 6. Building a CFG with Normal and Exceptional Edges

A **control-flow graph (CFG)** consists of nodes representing statement blocks and edges representing possible control transfers between them. With `try`/`catch`/`finally`, distinguish:

- **Normal edge:** execution continues when no exception occurs or when a handler completes normally.
- **Exceptional edge:** transfers to a handler when an instruction throws an exception.
- **Pending return / pending exception:** the pending outcome while `finally` must run before actually leaving the method.

Consider the method:

```java
static int calculate(int denominator) {
    try {
        if (denominator == 0) {
            throw new IllegalArgumentException("zero");
        }
        return 100 / denominator;
    } catch (IllegalArgumentException error) {
        return -1;
    } finally {
        System.out.println("finished");
    }
}
```

Conceptual diagram:

```mermaid
flowchart TD
    A["Enter try"] --> B{"denominator == 0?"}
    B -->|"Yes"| C["throw IllegalArgumentException"]
    B -->|"No"| D["Compute 100 / denominator and prepare return"]
    C --> E["catch IllegalArgumentException: prepare return -1"]
    D --> F["finally: print finished"]
    E --> F
    F --> G{"finally completes normally?"}
    G -->|"Yes"| H["Complete pending return"]
    G -->|"No: throws exception"| I["Propagate new exception to caller"]
```

The diagram illustrates the paths relevant to the example; in a general CFG, there may also be exceptional edges from other statements, such as `System.out.println` or method calls inside `finally`. When `denominator == 0`, the `throw` branch is caught by the handler and the pending return value is `-1`; for all other values, the result is integer division `100 / denominator`, unless another operation throws an exception.

**Invariant to maintain when building a CFG:** Do not draw a `return` edge from inside `try` directly out of the method skipping `finally`. Also do not assume an exception thrown **inside `finally` itself** is caught by `catch` clauses attached to that `try` block.

### 6.1. Why Are Real-World CFGs More Complex Than Source Diagrams?

A call like `service.fetch()` can:

1. Return normally;
2. Throw `IOException` or a declared exception;
3. Throw an unchecked exception;
4. Cause side effects before throwing.

In JVM bytecode, the compiler uses **exception tables** along with JVM instructions to represent protected regions and handlers. Code from `finally` may be duplicated/transformed in bytecode depending on compiler strategy. Therefore, bytecode analysis tools must recover **control-flow semantics**, rather than assuming there is always a single standalone `finally` block as in source code.

Exceptional edges can **greatly increase path count**. A practical tool may approximate exception types or model a subset, leading to trade-offs among performance, coverage, and false positives.

## 7. `catch` and `finally` Do Not Solve the Same Problem

`catch` is for **handling matching exceptions**; `finally` is for performing work when leaving the construct. They cannot fully substitute for each other.

Example:

```java
static int safeDivision(int numerator, int denominator) {
    try {
        return numerator / denominator;
    } catch (ArithmeticException error) {
        return 0;
    } finally {
        System.out.println("division attempted");
    }
}
```

- `denominator != 0`: prepares quotient, runs `finally`, returns quotient.
- `denominator == 0`: integer division throws `ArithmeticException`, `catch` prepares `0`, runs `finally`, returns `0`.

Note that returning `0` when dividing by 0 is an **illustrative business policy**, not a universally correct handler. If `0` can be mistaken for a successful result, that handling can mask errors. In real systems, reporting an input error or using a result type describing failure may be more appropriate.

### 7.1. Catching an Exception Does Not Fix the Root Cause

```java
static String displayName(User user) {
    try {
        return user.getName();
    } catch (NullPointerException error) {
        return "unknown";
    }
}
```

The call `user.getName()` can still dereference `null`. Catching `NullPointerException` only changes the **exit path after the error has already occurred**. It may also accidentally catch a `NullPointerException` caused by code **inside** `getName()`, making the root cause harder to diagnose.

If business rules allow `user` to be absent, a clearer expression is:

```java
static String displayName(User user) {
    if (user == null) {
        return "unknown";
    }
    return user.getName();
}
```

A null-dereference warning from a static analysis tool does not automatically become a false positive just because `catch` is present. Consider the warning category: **“null dereference occurs”** and **“unhandled exception”** are two different properties.

## 8. Resource Cleanup: `finally` and `try-with-resources`

Using `finally` to close resources used to be common:

```java
static String readFirstLine(java.io.BufferedReader reader)
        throws java.io.IOException {
    try {
        return reader.readLine();
    } finally {
        reader.close();
    }
}
```

Advantage: attempts to call `close()` when leaving the block. However, there is an issue: if `readLine()` throws `IOException` and `close()` also throws `IOException`, the exception from `close()` **replaces** the original read exception.

To manage resources implementing `AutoCloseable`, Java provides **try-with-resources (TWR)**. In many cases, this is a better choice:

```java
static String readFirstLine(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.BufferedReader reader = java.nio.file.Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

TWR closes resources **automatically when exiting the block**, including on `return` or exceptions, in **reverse declaration order** if there are multiple resources. Some `AutoCloseable.close()` implementations can throw exceptions; closing failure remains an exceptional path to consider.

### 8.1. Suppressed Exceptions: Preserving the Original Cause

```java
final class FailingClose implements AutoCloseable {
    @Override
    public void close() {
        throw new IllegalStateException("close failed");
    }
}

static void demonstrateSuppressed() {
    try (FailingClose resource = new FailingClose()) {
        throw new IllegalArgumentException("work failed");
    } catch (RuntimeException error) {
        System.out.println(error.getMessage());
        for (Throwable suppressed : error.getSuppressed()) {
            System.out.println(suppressed.getMessage());
        }
    }
}
```

Output:

```text
work failed
close failed
```

Reason:

1. The `try` body throws `IllegalArgumentException("work failed")`.
2. TWR calls `close()`, raising an additional `IllegalStateException("close failed")`.
3. The exception from the `try` body is kept as the **primary exception**; the resource-closing exception is attached via `addSuppressed(...)`.
4. `catch` receives the primary exception and reads `getSuppressed()`.

This is a **TWR-specific rule**; do not assume Java automatically puts exceptions from ordinary `finally` blocks into the suppressed list.

If the **`try` body completes normally** while `close()` throws an exception, the closing exception becomes the primary exception. When there are multiple resources, they close in reverse declaration order; multiple closing failures follow TWR rules for primary and suppressed exceptions.

### 8.2. Execution Order When TWR Has Both `catch` and `finally`

```java
try (Resource resource = openResource()) {
    use(resource);
} catch (Exception error) {
    handle(error);
} finally {
    audit();
}
```

This is a structural example in which `Resource`, `openResource`, `use`, `handle`, and `audit` are illustrative names.

Conceptual order:

1. Initialize the resource.
2. Execute the `try` body.
3. Close the resource per TWR rules.
4. Evaluate `catch` for exceptions from initialization, the `try` body, or `close()`.
5. Run the outermost `finally`.

This helps read warnings accurately: an exception from `close()` can **be handled by the outer `catch`**, yet resource closing must not be omitted when tracing paths.

## 9. What Does Static Analysis Use These Paths to Check?

A Java static analysis tool can rely on the CFG to propagate state across both normal and exceptional branches. Commonly checked properties include:

| Goal | Path-Based Question |
| --- | --- |
| **Reachability / dead code** | Is this instruction reachable from the start of the method? Does a `return`/`throw` make a later branch unreachable? |
| **Missing return / definite assignment** | Do all normal exit paths return a value or assign a variable as required by the language? |
| **Resource leak** | Does any exit path skip `close()`, including due to an intermediate exception? |
| **Exception masking** | Does an instruction in `finally` or cleanup replace the original exception or return value? |
| **Null dereference** | Is there a path through `catch`/`finally` where a reference may be `null` at a dereference? |
| **Exception propagation** | Which exceptions are caught, and which can still propagate to the caller? |
| **Security control flow** | Does an error path bypass a check, release step, or critical audit step? |

### 9.1. Unexpected Exit Paths Can Leak Resources

```java
static void copy(java.io.InputStream input, java.io.OutputStream output)
        throws java.io.IOException {
    byte[] buffer = new byte[4096];
    int count;
    while ((count = input.read(buffer)) != -1) {
        output.write(buffer, 0, count);
    }
    output.close();
    input.close();
}
```

If `read` or `write` throws `IOException`, both `close()` calls at the end can be skipped. If `output.close()` throws an exception, `input.close()` might also not be called. An exception-aware checker has grounds to report a resource-leak risk **if this method owns and is responsible for closing those streams**.

However, the **ownership** contract is crucial: if the caller owns `input`/`output` and will close them, not closing them in `copy` is not necessarily a bug. Analysis must distinguish resource ownership or state assumptions explicitly.

For methods that create and own resources, TWR typically makes exit paths simpler and safer. For streams received from a caller, the API should clearly specify which party is responsible for closing.

### 9.2. A Path-Sensitive Analysis Can Eliminate False Positives

```java
static String choose(String input) {
    try {
        if (input == null) {
            return "none";
        }
        return input.trim();
    } finally {
        System.out.println("done");
    }
}
```

At `input.trim()`, the `input == null` branch has already executed `return`; hence the remaining path has `input != null`. `finally` runs after the return decision, so it **does not create a backward path** from the `return "none"` branch to `input.trim()`.

A tool that merely merges facts like “`input` may be `null`” without tracking paths may over-warn. A flow/path-sensitive tool can confirm that `trim()` is null-safe.

Note that this analysis only addresses **null dereference at `trim()`**; it does not prove that `finally` throws no exceptions or that the entire method always succeeds.

### 9.3. Limitations of Exception Analysis

- Tools may miss **implicit** exceptional edges if modeling is incomplete.
- Library calls may be modeled conservatively: the tool assumes methods throw extra exception types to avoid missing paths.
- Reflection, native code, dynamic class loading, and multithreading create paths that are hard to infer precisely.
- `finally` blocks with side effects or calls to throwing APIs make return values or resource states harder to predict.
- An “unhandled exception” warning must be read according to **exception types and handler scopes** considered by the tool; checked and unchecked exceptions have different compile-time rules.

Consequently, **false positives** can occur when tools model infeasible paths, and **false negatives** can occur when real exceptional paths are omitted. Read the trace and tool assumptions before suppressing.

## 10. Common Misconceptions

| Misconception | Accurate Explanation |
| --- | --- |
| “`return` inside `try` skips `finally`.” | The associated `finally` must still execute before completing the return under normal JVM execution. |
| “`finally` always runs, even if the process is killed.” | Not guaranteed when the JVM/process terminates abruptly or never leaves `try`. |
| “`catch` catches exceptions from sibling `catch` and `finally` at the same level.” | Handlers on `try` handle exceptions from the guarded region; errors raised inside `catch`/`finally` itself need an outer handler. |
| “The error is caught, so a null-dereference warning isn't needed.” | The exception may still occur; `catch` only changes how it is handled afterward. |
| “If `finally` throws, the previous error automatically enters `getSuppressed()`.” | Automatic suppressed-exception tracking is specific to TWR, not every `finally`. |
| “Cleaning up with two consecutive `close()` calls at the end is enough.” | An exception or early `return` can bypass trailing statements. |
| “`return value` re-reads the variable after `finally`.” | The return expression evaluates beforehand; `finally` can mutate a returned object but cannot reassign an already prepared primitive value. |
| “Catching `Exception` handles every `Throwable`.” | `Error` is not a subclass of `Exception`; distinguish types and avoid indiscriminately catching severe errors. |

### When Should `return` in `finally` Be Avoided?

In nearly all normal application code, it should be avoided because:

- It easily masks critical exceptions.
- It discards `return` results from `try`/`catch` blocks.
- Reading the code requires remembering `finally` precedence rules.
- Static analysis tools may flag it as a code smell or bug by policy.

Instead, use `finally` for cleanup that does not alter control flow whenever possible, and use TWR when managing `AutoCloseable` resources. If cleanup can fail, establish an explicit error-handling policy so the original root cause is not accidentally lost.

## 11. Workflow for Reading Warnings in IDE, Build, and CI

When a Java tool reports a warning related to `return`/`throw`/`catch`/`finally`:

1. **Locate the origin:** the `return`, `throw`, throwing call, or cleanup operation.
2. **Trace incoming paths:** which conditions lead to that line? Which exception types can a given handler catch?
3. **Trace outgoing paths:** on normal exit, `return`, or `throw`, must any `finally`/TWR execute?
4. **Determine ordering:** when is the `return` expression evaluated? Can statements in `finally` execute a new `return` or `throw`? At which step are resources closed?
5. **Check data state:** can references be `null`, are resources open or closed, and has the return value already been locked in?
6. **Check feasibility:** is there a valid input or trace that triggers the warning? Are the tool's model assumptions overly broad?
7. **Fix the root cause:** add guards, fix exception-handling structure, switch to TWR, or clarify resource-ownership contracts.
8. **Verify:** write tests for key normal and exceptional paths; re-run analysis in IDE/build/CI.

Illustrative report:

```text
Rule: RETURN_FROM_FINALLY
Location: PaymentService.java:74
Finding: return statement in finally may discard pending exception
Evidence:
  try body: may throw IllegalStateException
  finally: returns fallback value
  consequence: exception may never reach caller
```

When receiving this warning, read **both the main work path and the cleanup path**. Looking only at the single `return` line hides why the exception gets masked. Another warning, such as `POSSIBLE_RESOURCE_LEAK`, requires verifying ownership and exception-throwing paths that can skip `close()`.

## 12. Self-Check Exercises

### Exercise 1 — Predict the Return Value

Without running the code, determine what `result()` returns and prints:

```java
static int result() {
    int number = 5;
    try {
        return number;
    } finally {
        number = 9;
        System.out.println(number);
    }
}
```

### Exercise 2 — Which Exception Reaches the Caller?

```java
static void fail() {
    try {
        throw new IllegalArgumentException("first");
    } finally {
        throw new IllegalStateException("second");
    }
}
```

Which exception is observed at the call site? Why does `getSuppressed()` not necessarily contain the other exception?

### Exercise 3 — Is Catching the Error Safe Enough?

```java
static String name(User user) {
    try {
        return user.getName();
    } catch (NullPointerException error) {
        return "unknown";
    }
}
```

If a checker reports a null-dereference risk, can the warning be closed solely because `catch` is present? Propose a clearer handling approach.

### Exercise 4 — Execution Order with TWR

```java
try (Resource resource = openResource()) {
    use(resource);
} catch (Exception error) {
    handle(error);
} finally {
    audit();
}
```

Order these steps: initialize resource, run `try` body, close resource, handle in `catch` if a matching exception occurs, run `finally`. If both the body and `close()` throw exceptions, which exception takes priority?

### Exercise 5 — Leak Warning

```java
static void copy(java.io.InputStream input, java.io.OutputStream output)
        throws java.io.IOException {
    int value;
    while ((value = input.read()) != -1) {
        output.write(value);
    }
    input.close();
    output.close();
}
```

Identify at least two paths causing one or both `close()` calls not to execute. What additional information is needed to confirm whether this is an actual bug in this method?

### Suggested Answers

- **Exercise 1:** Prints `9`, returns `5` because `return number` evaluates the expression before `finally` runs.
- **Exercise 2:** The caller sees `IllegalStateException("second")`. `finally` throwing a new exception replaces the original one; plain `try-finally` does not automatically attach the earlier exception as suppressed.
- **Exercise 3:** No. The null dereference can still occur, and `catch` might also catch an unrelated null error inside `getName()`. If an absent `user` is allowed, check `if (user == null) return "unknown";` before calling.
- **Exercise 4:** Initialize → body → close → `catch` (if any) → `finally`. When both the body and `close()` throw, the body's exception is primary and the closing exception is recorded in `getSuppressed()` per TWR rules.
- **Exercise 5:** `input.read()` or `output.write()` throwing `IOException` skips both close calls; `input.close()` throwing skips `output.close()`. You must know **who owns the two streams**—whether this method is responsible for closing them or the caller is.

## 13. Knowledge Summary

- `return` prepares the return result; `throw` transfers control along an exceptional path; `catch` handles exceptions of matching types; `finally` runs on paths leaving a `try` construct under normal execution conditions.
- **Do not omit `finally` in the CFG.** A pending `return` or exception completes only after the relevant `finally` blocks; abrupt completion of `finally` can replace the prior outcome.
- **Not every exception has an explicit `throw`**: calls, unboxing, `null` dereference, integer division by 0, and many other operations create implicit exceptional edges.
- `catch` does not handle exceptions from its own handler or same-level `finally`, and catching an exception does not eliminate the root cause of a bug.
- `try-with-resources` manages `AutoCloseable` resources and provides the **suppressed exception** mechanism when both the body and closing fail.
- Java static analysis must model **normal paths, exceptional paths, resource state, and cleanup order** to detect bugs accurately, reduce false positives, and support reviews in IDEs, builds, and CI.

**Key terms to remember:** normal completion, abrupt completion, return, throw, catch, finally, exception propagation, exception handler, checked exception, unchecked exception, exceptional CFG edge, pending return, resource ownership, try-with-resources, primary exception, suppressed exception, reachability, false positive.
