# Evaluation Order, Side Effects, and Exceptions

A Java program can pack multiple operations into **a single expression**, yet those operations do not necessarily occur simultaneously. The language specifies **which subexpression is evaluated first**, **when state mutates**, **which conditions skip remaining parts**, and **which path is taken if an exception occurs**. These three elements belong to *program semantics* that static analysis tools must preserve.

Within the **Types and Semantics** chapter of module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, this lesson focuses on Java's rules and their relationship to source/bytecode analysis, CFGs, data flow, and abstract interpretation. Correctly understanding evaluation order helps detect null dereferences, unintended side effects, leaked resources, and dangerous data flows—while knowing when a warning is a false positive.

## Learning Objectives

After this lesson, you will be able to:

1. Predict operand and argument evaluation order in Java, including with `++`, assignments, and method calls.
2. Distinguish expressions **with side effects**, expressions **that can throw exceptions**, and expressions that cause no observable state change.
3. Explain why `&&`, `||`, the ternary operator, and exceptions cause some subexpressions **not to execute**.
4. Draw normal and exceptional paths on a CFG while preserving state mutations made before an exception occurred.
5. Evaluate warnings about nullness, untrusted data (*taint*), and exception handling across source, bytecode, IDEs, builds, and CI.

## 1. Evaluation Order Is Defined by Java

During normal execution, Java defines expression evaluation order strictly. In particular, **operands of most operators are evaluated from left to right**; method call arguments are also evaluated from left to right. The left-hand operand completes before the right-hand operand begins evaluating, even if the left-hand operand has side effects.

```java
class OrderDemo {
    static int mark(String label, int result) {
        System.out.print(label + " ");
        return result;
    }

    static int compute() {
        return mark("left", 2) + mark("right", 3);
    }
}
```

Calling `compute()` prints `left right ` and returns `5`. `mark("right", 3)` cannot execute before `mark("left", 2)` in evaluating that Java expression. Compilers may optimize implementations, provided observable behavior conforms to Java semantics.

### 1.1. Rules to Remember

| Construct | What is evaluated | Parts that may be skipped |
|---|---|---|
| `left() + right()` | Left first, then right, then sum | `right()` if `left()` throws |
| `receiver().method(arg1(), arg2())` | Receiver expression first, arguments left to right, then invocation | Subsequent arguments if an earlier step throws |
| `array()[index()]` | Array reference expression first, index expression second; then array access checks | Later steps after an earlier exception |
| `condition() && check()` | Condition first; `check()` only if condition is true | Right operand if left is `false` |
| `condition() || fallback()` | Condition first; `fallback()` only if condition is false | Right operand if left is `true` |
| `condition() ? yes() : no()` | Condition first, then **exactly one** branch | Unselected branch |
| `left() & right()` for booleans | Evaluates both operands left to right on normal paths | Only interrupted if an earlier operand throws |

When encountering nested expressions, apply the rule **recursively**: for instance, `a() + b(c(), d())` evaluates `a()` first; next resolves `b`'s receiver if any, then `c()`, `d()`, then executes `b(...)` and adds the results. Never assume all calls are independent and freely reorderable.

### 1.2. Method Arguments Have a Deterministic Order

```java
static int counter = 0;

static void printTwo(int a, int b) {
    System.out.println(a + ", " + b);
}

static void example() {
    printTwo(counter++, counter); // Prints: 0, 1
    // counter is now 1
}
```

The first argument uses the **pre-increment** value `0` of `counter` and increments `counter` to `1`. Only then does the second argument read `counter`, receiving `1`. This is **deterministic** in Java, though combining multiple side effects in one call generally hurts readability.

One detail to know when analyzing exceptions: for normal **instance method** calls, the receiver is evaluated before the arguments; a `null` receiver triggers `NullPointerException` when performing the invocation **after all argument expressions have finished evaluating successfully**.

```java
class NullReceiverDemo {
    static class Service { void accept(int n) {} }

    static Service receiver() {
        System.out.print("receiver ");
        return null;
    }

    static int argument() {
        System.out.print("argument ");
        return 7;
    }

    static void run() {
        receiver().accept(argument());
        // Prints "receiver argument " before throwing NullPointerException.
    }
}
```

Tools therefore should not always place the `NullPointerException` edge immediately upon computing a null receiver without accounting for argument side effects. For special call forms, field access, array access, or assignments, the fault point must follow the **specific rules of each construct**.

## 2. Side Effects Mutate Program State

An expression has a **side effect** if evaluating it causes an observable change—such as assigning a variable/field, mutating an object, incrementing a counter, writing a file, sending a request, or logging. Returning a value itself is not a side effect. A single method call can simultaneously return a value, mutate state, and throw an exception.

| Expression | Return value | Notable side effect |
|---|---|---|
| `x++` | Value of `x` **before** incrementing | Writes `x + 1` back to `x` |
| `++x` | Value of `x` **after** incrementing | Writes `x + 1` back to `x` |
| `list.add(item)` | `boolean` per `List.add` contract | Mutates collection contents if successful |
| `account.balance = 0` | Assigned value per assignment's type | Modifies object field |
| `user.getName()` | Implementation-dependent | May be read-only, or may cache/lazy-load/log/throw; never assume purity automatically |
| `text.length()` for non-null `String` `text` | String length | Does not mutate `String`, though null receiver still matters |

### 2.1. Distinguishing Postfix and Prefix

```java
int x = 1;
int result = x++ + ++x;
// Step 1: x++ returns 1, then x becomes 2.
// Step 2: ++x increments x to 3 and returns 3.
// Step 3: result = 1 + 3 = 4.
// Finally: x == 3, result == 4.
```

Java does not treat two side effects on `x` here as undefined behavior. Left-to-right ordering determines the result; however, split them into separate statements in production code so readers can verify easily.

### 2.2. Compound Assignment Evaluates the Left-Hand Side Once

```java
int[] numbers = {10, 20};
int i = 0;
numbers[i++] += 5;

// numbers[0] == 15
// numbers[1] == 20
// i == 1
```

With `+=`, Java evaluates the expression identifying the left-hand storage location once. Static analysis must not mechanically rewrite `numbers[i++] += 5` into `numbers[i++] = numbers[i++] + 5`, as that transformation increments `i` **twice** and writes to the wrong element. Besides evaluation order, assignment also involves type conversions and potential array-access or unboxing exceptions.

### 2.3. Side Effects Are Not Inherently Bugs

Logging or incrementing a counter inside an expression can be valid. What matters when assessing code quality is whether **side effects are hidden**, can be skipped by short-circuiting, can happen prior to an exception, or break assumptions in subsequent analysis steps. A rule like "avoid updating multiple variables in one expression" is readability/maintainability advice; warnings about null dereference or data loss require execution-path evidence.

## 3. Short-Circuiting Changes Execution Paths

Operators `&&` and `||` do not evaluate their right-hand operand if the result is already determined by the left-hand operand. Conversely, `&` and `|` **with boolean operands** evaluate both sides along normal paths. The ternary operator `?:` executes only one of its two result branches.

```java
static boolean safe(String text) {
    return text != null && text.length() > 3;
}

static boolean unsafe(String text) {
    return text != null & text.length() > 3;
}
```

When `text == null`, `safe` returns `false` without calling `length()`. `unsafe` still evaluates `text.length()` and throws `NullPointerException`. An analyzer that merely spots the pattern `text != null` in both methods will miss the bug unless it builds control flow accurately.

Ternary conditional example:

```java
String displayed = source == null ? "(empty)" : source.trim();
```

Along the `source == null` path, `source.trim()` does not execute. `trim()` runs only on the branch where `source != null` is known. Java's typing rules determine the result type of the ternary expression; that **does not cause both branches to execute**.

Simple control-flow diagram for `text != null && text.length() > 3`:

```text
                  [B0: text != null]
                       /      \
                  false        true
                    |           |
          [B2: result false] [B1: text.length() > 3]
                    |           |
                    +-----+-----+
                          |
                      [B3: return]
```

The branch leading to `length()` carries abstract information `text = NON_NULL`; the other branch **does not call** `length()`. This underpins *path-sensitive* *nullness analysis*.

## 4. Exceptions Interrupt Evaluation and Preserve Prior Side Effects

When a subexpression throws an exception, the remaining evaluations of the enclosing expression **do not execute normally**. Control transfers to a matching `catch`, `finally`, or caller. Mutations made **before the exception was thrown** are not automatically rolled back.

```java
class PartialEffectDemo {
    static int calls = 0;

    static int first() {
        calls++;
        return 10;
    }

    static int second() {
        throw new IllegalStateException("failure");
    }

    static void run() {
        try {
            int sum = first() + second();
            System.out.println(sum); // Does not execute.
        } catch (IllegalStateException ex) {
            System.out.println(calls); // Prints 1.
        }
    }
}
```

`first()` increments `calls` before `second()` throws. `sum` never receives a complete result and `println(sum)` does not run. Yet `calls == 1` holds upon entering `catch`. If `first()` writes a file or updates a database, Java **does not automatically roll back** those effects just because an exception follows. Transactions and compensation are the application's responsibility.

### 4.1. Order Determines Which Exception Fires First

```java
int value = left() / right();
```

Java evaluates `left()` first, then `right()`. If `left()` throws, `right()` never runs; if `right()` throws, division never happens. For **integer** division, if both operands evaluate successfully and the denominator is `0`, division throws `ArithmeticException`. For floating-point division, dividing by `0.0` follows IEEE 754 and **does not** throw an integer-style `ArithmeticException`. Tools must know operand types to reason accurately.

Similarly, null dereferences, out-of-bounds array indices, unboxing a null reference, invalid casts, and library calls create **implicit throw sites** even when source contains no `throw` keyword.

### 4.2. Distinguishing Checked and Unchecked Exceptions

Java requires handling or declaring many **checked exceptions** at compile time. `RuntimeException` and `Error` are unchecked; faults like `NullPointerException`, `ArithmeticException`, or `ArrayIndexOutOfBoundsException` can arise without appearing in `throws`.

From a static analysis perspective, `throws` clauses help model part of exceptional flow, yet **do not cover every abnormal possibility**, especially with null dereferences or opaque dependencies. Tools must balance model precision against edge explosion from excessive exception edges.

## 5. `try`, `catch`, `finally`, and Resources

With `try`/`catch`, an exception does not necessarily terminate the method: control can enter a handler and continue running. `finally` normally executes upon leaving `try` or `catch`, even when preparing to `return` or throw. Special cases exist, such as abrupt JVM termination, where `finally` is not guaranteed to run.

```java
static int returnValue() {
    int x = 1;
    try {
        return x;
    } finally {
        x = 2;
    }
}
// returnValue() returns 1: the return expression was evaluated before finally.
```

If `finally` **throws a different exception** or executes `return`, it can override the prior completion reason, masking the original exception or changing the returned value. Putting `return` inside `finally` therefore easily hides bugs and is commonly flagged by code-quality tools.

### 5.1. Resource Closing Order and Suppressed Exceptions

```java
try (InputStream first = openFirst();
     InputStream second = openSecond()) {
    process(first, second);
}
```

In *try-with-resources*, resource initializers are evaluated in declaration order; successfully initialized resources are closed in **reverse order** (`second`, then `first`). If the `try` body throws and `close()` also throws, the exception from closing is normally attached to the primary exception as a **suppressed exception**. Resource analyzers must trace normal paths, failures while opening the second resource, body exceptions, and close-time exceptions.

The calls `openFirst`, `openSecond`, and `process` above are **illustrative functions**; exact throwing behavior depends on implementations. What matters is preserving language rules when building a CFG/IR for `try-with-resources`.

## 6. From Source and Bytecode to a CFG with Exception Edges

Consider a runnable example when placed in an appropriate Java class:

```java
static final java.util.List<String> EVENTS = new java.util.ArrayList<>();

static String normalize(String raw) {
    EVENTS.add("start");
    String cleaned = raw.trim();
    EVENTS.add("normalized");
    return cleaned;
}
```

On the `raw == null` path, assuming `EVENTS.add("start")` completes normally, the list already contains `"start"` **before** `raw.trim()` throws `NullPointerException`. `"normalized"` is never added. With non-null `raw` and normal execution, both events are added. If an analyzer ignores the exception edge from `trim()`, it could falsely conclude `"normalized"` is always recorded.

Simplified CFG diagram:

```text
    [B0: EVENTS.add("start")]
             |
             v
    [B1: cleaned = raw.trim()]
          /              \
    normal            NPE (raw null)
        |                  |
        v                  v
    [B2: add("normalized")]  [E: exceptional exit]
        |
        v
    [B3: return cleaned]
```

This diagram focuses on `trim()`: a fuller CFG could add exception edges from `EVENTS.add`, failable calls, and other implicit operations. **Normal edges** lead to the next instruction; **exceptional edges** lead to a matching handler or method exit.

### 6.1. What Information Does Bytecode Carry?

JVM bytecode represents order via value-loading instructions, method calls, conditional branches, and state updates. Common instructions include:

| JVM instruction or structure | Analysis significance |
|---|---|
| `invokevirtual`, `invokestatic`, `invokeinterface`, `invokespecial` | Method call sites; may have side effects or throw; require callee body/summary models |
| `getfield`, `putfield`, `getstatic`, `putstatic` | Object or class memory reads/writes; may affect interprocedural state |
| `iinc`, `istore`, `aload`... | Local slot updates/reads; must preserve operation order |
| `ifnull`, `ifnonnull`, `ifeq`, `goto` | Conditional paths; support branching and state refinement |
| `athrow` | Explicit exception throw on the JVM |
| Exception table in the Code attribute | Maps instruction ranges to handlers; supports building `catch`/`finally` edges |

`athrow` does not list **every** possible exception. For example, `invokevirtual` can throw `NullPointerException` on a null receiver, `idiv` can throw `ArithmeticException`, and `aaload` can throw on a null array or bad index. Bytecode analyses must model **implicit exceptions**; the exception table identifies which handler catches an exception, not an exhaustive list of throw sites.

You can inspect compiled code with the JDK:

```bash
javac -g Example.java
javap -c -l -p Example
```

The actual class name must match the Java file you choose. Exact labels and instructions depend on the compiler and JDK version. When analyzing `finally` or *try-with-resources*, bytecode may contain duplicated or generated code blocks to preserve source behavior, so tools cannot naively assume one Java source line corresponds to one JVM instruction.

## 7. Dataflow Analysis Must Track Both State and Exceptions

An **abstract interpretation** analyzer replaces concrete values with abstract states like `NULL`, `NON_NULL`, and `MAYBE_NULL`, computing post-states after each instruction. With side effects and exceptions, state must be updated **in sequence** and split according to normal completion versus throwing.

Example:

```java
static int attempts;

static void execute(String raw) {
    try {
        attempts++;
        String name = raw.trim();
        save(name);
    } catch (NullPointerException ex) {
        report(attempts);
    }
}
```

`save` and `report` here are illustrative APIs. If `raw == null`, `attempts++` already executed before `trim()` threw; the handler reads the **incremented** value of `attempts`. Even if an analyzer tracks only an abstract property (e.g., "incremented at least once during this call"), it must not enter `catch` with the pre-`attempts++` state.

A dataflow model could express this as:

```text
S0 = { raw: MAYBE_NULL, attempts: N }

attempts++:
  S1 = { raw: MAYBE_NULL, attempts: N+1 }

raw.trim():
  normal  -> S2 = { raw: NON_NULL, attempts: N+1, name: NON_NULL }
  NPE     -> SE = { raw: NULL,     attempts: N+1 }

normal -> save(name)
NPE    -> catch -> report(attempts)
```

This is an **illustrative model** assuming `attempts++` completes normally without concurrent interference from other threads. Real analyzers must also consider aliasing, fields/heap, potentially throwing instructions, `save()` failing, and interprocedural precision.

### 7.1. Interprocedural Summaries Must Record Side Effects and Exceptions

If an analyzer cannot inspect a library method's body, seeing names like `sanitize()` or `validate()` is insufficient to conclude they are pure, always return, or never throw. Useful summaries typically capture:

- **Inputs/outputs:** which parameters may be null, whether the return value may be null, and whether the result depends on inputs.
- **State effects:** fields/heap potentially modified, resources opened/closed, taint sources/sinks; effects that may occur before throwing.
- **Exception flow:** possible exception types and conditions where evidenced; branches that cannot complete normally.
- **Conditional relations:** which paths lead to which output states or side effects.

When dependencies or summaries are missing, tools must fall back to conservative assumptions. Consequently, differences in classpath, JDK, analyzer version, or rule settings between IDEs and CI can yield different warnings for unchanged source.

### 7.2. Taint and Exception Branches: Data May Not Be Sanitized

The following snippet illustrates a common reasoning error:

```java
String outgoing = requestValue; // Untrusted input
try {
    outgoing = sanitize(requestValue); // May throw IllegalArgumentException
} catch (IllegalArgumentException ex) {
    log(ex);                      // Leaves outgoing unchanged
}
sendToSensitiveSink(outgoing);
```

`sanitize`, `log`, and `sendToSensitiveSink` are hypothetical APIs; real severity depends on the sink and method contract. If `sanitize` **completes normally** and properly sanitizes for that sink, `outgoing` may be safe. But if `sanitize` throws before the assignment finishes, `outgoing` **retains the unsanitized value**; the `catch` branch flows to the sink. A taint tool that ignores exception edges risks **missing security flaws**. Fixes depend on business requirements—for instance, aborting processing when sanitization fails, or substituting verified-safe fallback data.

## 8. Reading and Evaluating Warnings in Static Analysis Tools

| Warning | What ordering/semantics to check? | Common mistake |
|---|---|---|
| Possible null dereference | `&&`, `||`, `?:` conditions, receiver state on that exact branch | Seeing `!= null` in the same expression and assuming every call is safe |
| Side effect in expression | `++`, assignments, impure calls; argument evaluation order | Collapsing multiple reads/writes into one or reordering arbitrarily |
| Resource leak | `open`, `close`, return/throw, `finally`, try-with-resources | Checking only normal completion while ignoring exception paths |
| Unhandled exception | Explicit/implicit throw sites, matching handlers | Relying solely on `throw` keywords or `throws` lists |
| Taint reaches sink | Can the sanitizer fail; what value survives after `catch`? | Assuming sanitizers always succeed and stripping taint unconditionally |
| Dead/unreachable branch | Which conditions evaluate and which branch can be skipped? | Treating `&&` like `&`, or ignoring methods that always throw |

A practical investigation workflow:

1. **Locate the flagged expression:** note data sources and operand types; behavior varies across `int`, `double`, references, and booleans.
2. **Break down each evaluation step:** write out the order of receivers, arguments, assignments, and calls. Mark points mutating fields, arrays, collections, or external state.
3. **Trace skipped branches:** `&&`, `||`, `?:`, `if`, `return`, `throw`; record true/false conditions on each path.
4. **Connect exception edges:** identify instructions that can throw, catching handlers, side effects prior to throwing, and state upon entering `catch`/`finally`.
5. **Inspect warning evidence:** does the tool use AST, bytecode, or IR? Does it have library models, classpath, debug line mapping, and full interprocedural analysis?
6. **Decide action:** fix when the error path is feasible; if it is a false positive, record path/type/contract evidence ruling out the bug and consider improving the model before suppressing.

Note that a `NullPointerException` warning caused by incomplete short-circuit reasoning may be a false positive, whereas ignoring post-exception state in `catch` can produce false negatives. **Analyzer quality cannot be judged by warning count alone**; inspect path feasibility and underlying tool assumptions.

## 9. Limitations to Understand When Reasoning Statically

**Path-sensitive** analysis can prune infeasible paths, yet its cost grows rapidly with branches and loops. **Flow-sensitive** analysis distinguishes states at each program point; **interprocedural** analysis models calls across methods. To converge, many analyzers apply joins, widening, or state summaries, yielding sound but less precise results.

Evaluation order within **a single Java thread** does not guarantee another thread observes updates in that order. For unsynchronized shared data, you must also consider the **Java Memory Model**, *happens-before* relations, and data races. This lesson focuses on single-threaded execution semantics; concurrency analysis requires additional models and cannot use `left-to-right` order to prove thread safety.

Moreover, compiler-generated bytecode may look structurally different from source code while preserving observable Java behavior per language guarantees. Tools should construct CFG/IR from actual bytecode semantics and map back to source locations using metadata for useful IDE or CI diagnostics.

## 10. Self-Check Exercises

**Exercise 1 — Order and Increments.** Determine the output:

```java
int x = 2;
int y = x++ + ++x;
System.out.println(x + " " + y);
```

**Exercise 2 — Safe Condition.** Compare the two expressions when `ref == null`:

```java
ref != null && ref.isValid()
ref != null & ref.isValid()
```

**Exercise 3 — Side Effects Before an Exception.** Suppose `events.add(...)` completes normally, `raw == null`, and `normalize(raw)` runs per section 6. How many elements are added to `EVENTS`, and what are they?

**Exercise 4 — Assignment Interruption Point.** In the taint snippet in section 7.2, if `sanitize(requestValue)` throws `IllegalArgumentException`, did the assignment to `outgoing` complete? Can the path after `catch` pass unsanitized data to the sink?

**Exercise 5 — Checking Bytecode Models.** A tool adds exception edges only at `athrow` instructions, omitting edges from `invokevirtual`, `idiv`, or `aaload`. Name two kinds of warnings the tool might miss and why.

### Suggested Answers

- **Exercise 1:** `x++` returns `2` then `x = 3`; `++x` increments to `4` and returns `4`; sum `y = 6`. Output prints `4 6`.
- **Exercise 2:** `&&` returns `false` without calling `isValid()`; `&` evaluates the right-hand side as well and throws `NullPointerException` when calling an instance method on null.
- **Exercise 3:** only `"start"` is added; `raw.trim()` throws before the call adding `"normalized"`.
- **Exercise 4:** no. For a normal assignment, the right-hand side must finish evaluating before assigning; `outgoing` still holds unsanitized input. If `catch` falls through to the sink, the dangerous path remains feasible.
- **Exercise 5:** it can miss null dereferences and integer division by zero; it can also misanalyze resource leaks or state in `catch` by failing to follow exceptions thrown by calls and array accesses.

**Takeaway:** Java static analysis must preserve **evaluation order**, **already-occurred side effects**, and **abnormal exception paths**. ASTs represent source structure, bytecode encodes compiled instructions and handlers, and CFGs/IRs plus dataflow bind them into verifiable bug evidence. Whether a warning is true or false often hinges on these ordering and state details—not merely seeing a method or variable name in code.
