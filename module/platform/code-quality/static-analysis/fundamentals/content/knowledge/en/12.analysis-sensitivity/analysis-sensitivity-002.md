# Path Sensitivity

## 1. Problem: The Same Line of Code, Yet Different Paths Carry Different Information

In Java, a statement can execute after multiple `if` branches, loops, or method calls. If a static analyzer merges all states at a program point into a single generalized state, it can **forget the relationships between branch decisions**. This affects warnings for `null` dereferences, division by `0`, array indices, unsatisfiable conditions, and untrusted data propagation paths to dangerous sinks.

**Path sensitivity** is the ability of an analysis to **distinguish different execution paths** and use the conditions that held along each path to reason at the point being checked. Conversely, **path-insensitive** analysis typically merges information from branches without retaining enough correlation between decisions.

This lesson is part of the **Analysis Sensitivity** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module, aimed at understanding static analysis of Java source code and bytecode from CFGs, data-flow, and abstract interpretation to security warnings. Path sensitivity can help reduce **false positives** when using tools in IDEs, builds, and CI; however, it also increases the number of states to inspect and does not by itself guarantee all bugs are detected.

After this lesson, you should be able to:

1. Explain how path-sensitive and path-insensitive analyses differ, without confusing them with flow sensitivity or context sensitivity.
2. Write a **path condition** for a sequence of branches and identify feasible and infeasible paths.
3. Track variable state along individual paths and explain why **join** can lose correlation.
4. Analyze Java cases involving `null`, short-circuiting, reassignment, exceptions, loops, and side effects.
5. Recognize the limitations of path-sensitive analysis, performance-balancing strategies, and how to evaluate a real-world warning.

## 2. Core Example: False NPE Warning from Merging Two Branches

Consider the following code:

```java
static int lengthIfReady(boolean ready) {
    String message;
    int status;

    if (ready) {
        message = "ok";
        status = 1;
    } else {
        message = null;
        status = 0;
    }

    if (status == 1) {
        return message.length();
    }
    return 0;
}
```

Consider the valid inputs for `ready`:

| `ready` | `message` after first branch | `status` after first branch | Executes `message.length()`? | NPE at that line? |
| --- | --- | ---: | --- | --- |
| `true` | `"ok"`, non-`null` | `1` | Yes | No |
| `false` | `null` | `0` | No | No |

**No execution path exists** in this example where `status == 1` and `message == null` hold simultaneously at `message.length()`. Thus, reading the length is null-safe on every path of the shown method.

However, a **path-insensitive** analyzer may obtain at the merge of the two branches:

```text
message = MaybeNull       // may be null or non-null
status  = [0, 1]          // interval covering both 0 and 1
```

At `if (status == 1)`, an interval domain narrows `status = [1, 1]`, yet **does not automatically deduce `message = NonNull`**, because the correlation `status == 1 ⇒ message != null` was lost when joining independent states. The tool may emit a *possible null dereference* warning: that is a **false positive due to lost correlation**, assuming the code is exactly as shown and has no hidden side effects.

A **path-sensitive** analysis preserves at least two cases:

```text
Path A: ready == true  ∧ status == 1 ∧ message != null
Path B: ready == false ∧ status == 0 ∧ message == null
```

When following the `status == 1` edge, Path B is pruned due to contradiction, leaving only Path A. This is the direct benefit of path sensitivity.

## 3. Different Types of “Sensitivity”

Do not conflate path sensitivity with closely related analysis properties:

| Concept | What It Distinguishes | Typical Question |
| --- | --- | --- |
| **Flow sensitivity** | State at **different locations** in control-flow order | Does the value of `x` differ before and after `x = null`? |
| **Path sensitivity** | State of **different branch paths** reaching the same location | After `if/else`, is the relationship between `flag` and `x` preserved? |
| **Context sensitivity** | Different **calling contexts** of the same method | Does `identity(x)` return the property of the specific argument at each call? |
| **Object sensitivity** | Context based on the **receiver object** at instance calls | Are calls to `service.run()` on two receivers distinguished? |
| **Field sensitivity** | Different **fields** of an object | Are `user.name` and `user.token` merged into the same state? |

Example of **flow sensitivity**:

```java
String value = "hello"; // value = NonNull here
value = null;           // value = Null after assignment
```

A flow-sensitive analysis recognizes that state differs before and after an assignment. Yet it can still be **path-insensitive** if at the merge point of two branches it collapses information into `MaybeNull` without remembering which condition each branch belonged to.

Similarly, a tool can be **path-sensitive intraprocedurally yet context-insensitive across calls**. In that case, paths inside a function are separated, but return values across different call sites are still merged. Precision must be evaluated along **each dimension** of the analysis, not just a blanket “sensitive” label.

## 4. CFG and Path Conditions

### 4.1. From CFG Edges to a Conjunction of Conditions

A control-flow graph (CFG) describes possible transitions between basic blocks; each branch can carry a true/false condition. A **path** is a sequence of edges from an entry point to a node. A **path condition**, abbreviated `PC`, is the conjunction of constraints that must hold to execute along that path.

```java
static String decide(int x) {
    if (x >= 10) {
        if (x < 20) {
            return "middle";
        }
        return "high";
    }
    return "low";
}
```

```mermaid
flowchart TD
    E["Entry: x = x₀"] --> A{"x >= 10?"}
    A -- "true" --> B{"x < 20?"}
    A -- "false" --> L["return low"]
    B -- "true" --> M["return middle"]
    B -- "false" --> H["return high"]
```

| Endpoint | Path Condition | Sample Witness Value Proving Feasibility |
| --- | --- | --- |
| `"low"` | `x₀ < 10` | `x₀ = 3` |
| `"middle"` | `x₀ >= 10 ∧ x₀ < 20` | `x₀ = 15` |
| `"high"` | `x₀ >= 10 ∧ x₀ >= 20` | `x₀ = 25` |

Each of the above conditions is **satisfiable**, so all three paths are feasible under Java semantics. Merely having a sequence of CFG edges **does not guarantee** that the path is satisfiable; path constraints must be checked.

### 4.2. Paths Present in the CFG That Are Infeasible

```java
static void impossible(int count) {
    if (count > 100) {
        if (count < 0) {
            System.out.println("never reached");
        }
    }
}
```

The raw CFG has a sequence of two `true` edges leading to `println`. However:

```text
PC = (count > 100) ∧ (count < 0)
```

No `int` value satisfies both conditions, so the PC is **UNSAT**: the path is infeasible. An analyzer that relies solely on the existence of CFG edges without checking constraints may consider the print block reachable and produce unnecessary reports.

**Distinction:** *no structural path in the CFG* (e.g., after an unconditional `return`) and *a CFG path exists with a contradictory PC* are two different reasons why code does not execute. The Java compiler's `unreachable code` diagnostics and an analyzer's conclusions may rely on rules that are not completely identical.

### 4.3. SAT, UNSAT, and UNKNOWN

When an analyzer uses a solver, a query typically takes the form: “Is there a solution for `PC ∧ error_condition`?”.

| Solver Status | Meaning | Appropriate Implication |
| --- | --- | --- |
| **SAT** | The modeled formula has a solution | A candidate path exists; inspect whether the solution reflects the real Java environment. |
| **UNSAT** | No solution exists in the model | The path can be pruned if the model and assumptions are accurate. |
| **UNKNOWN / timeout** | The solver has not concluded | Must not be treated as UNSAT or used to infer the program is safe. |

Path-sensitive analysis **does not have to use SMT**: tools can also use interval reasoning, nullness, relational domains, logic rules, or keep traversed branches separate. A solver is just one way to determine path feasibility.

## 5. How Is Path-Sensitive State Represented?

A simple representation is a pair `(PC, σ#)` where:

- `PC` stores the path condition such as `ready == true` or `x >= 10 ∧ x < 20`.
- `σ#` is the **abstract environment**, mapping variables to facts such as `x ∈ [0, 9]`, `name = NonNull`, or symbolic value `x₀ + 1`.

```text
State A = (PC: ready,     message: NonNull, status: [1,1])
State B = (PC: ¬ready,    message: Null,    status: [0,0])
```

Upon encountering `if (status == 1)`, the tool can add the condition:

```text
State A + (status == 1): feasible
State B + (status == 1): infeasible → prune path
```

This is **path splitting**. If the two states are merged at a join point using an operator that does not preserve separate branches, the tool can lose the relationship between `ready`, `message`, and `status`.

### 5.1. The Join Operator and Correlation Loss

In a simple product domain `Interval × Nullness`:

```text
([1,1], NonNull) ⊔ ([0,0], Null)
    = ([0,1], MaybeNull)
```

The result includes the spurious combination `status == 1, message == null`. This is an **over-approximation**: every real state is still covered, but **impossible** states can also appear. Precision loss is a consequence of the domain and join operator, **not proof that the code actually has a bug**.

### 5.2. Disjunctive States and Trace Partitioning

Instead of keeping only a single state after join, a tool can keep a **set of states** (*disjunctive analysis*) or partition by a few important conditions (*trace partitioning*):

```text
At join point:
  { (ready, NonNull, status=1), (¬ready, Null, status=0) }
```

When reaching `status == 1`, it eliminates the second state and avoids a false NPE warning. However, not every analysis called path-sensitive keeps **all** paths to every node. A tool may cap at `k` states, distinguish only recent branches, or merge when hitting resource limits.

### 5.3. SSA and Versioned Variables Help Track Paths

In a **Static Single Assignment (SSA)** intermediate representation, each assignment creates a distinct variable version. Two branches:

```java
int v;
if (flag) v = 1;
else v = 2;
use(v);
```

can be conceptually described as:

```text
if (flag) v1 = 1;
else      v2 = 2;
v3 = φ(v1, v2)
use(v3)
```

The `φ` function chooses the value from the corresponding predecessor, **not an executed Java method**. SSA helps trace value origins and branch merge structure. However, **merely converting to SSA does not make an analysis path-sensitive**: if the analysis still joins `v3` into `[1,2]` and forgets the `flag` condition, correlation can still be lost.

## 6. Path Sensitivity with `null` and Java Operators

### 6.1. Early-Exit Branches Help Eliminate NPEs

```java
static int safeLength(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
```

At entry, `text` may be `null` or non-`null`. There are two paths:

```text
P1: text == null  → return 0
P2: text != null  → text.length()
```

Since P1 terminates before `length()`, **every path reaching the call has `text != null`**. Even a simple flow-sensitive analysis with edge refinement can prove this; storing a complex PC is not strictly necessary. This is an important example: **path sensitivity helps retain branch constraints, though the level of sophistication needed depends on code structure**.

### 6.2. Short-Circuiting: `&&` and `||` Create Different Evaluation Paths

```java
static boolean valid(String name) {
    return name != null && !name.isBlank();
}
```

In Java, `&&` **does not evaluate the right-hand side** when the left-hand side is `false`. Therefore, at `name.isBlank()`, the condition `name != null` from the left-hand side already holds. There is no path where `name == null` and this call still executes.

Compare:

```java
static boolean unsafe(String name) {
    return name != null & !name.isBlank(); // '&' on booleans evaluates both sides
}
```

`&` with boolean operands is the **non-short-circuiting** AND operator, so `name == null` can still reach `name.isBlank()` and cause a `NullPointerException`. An analysis that only inspects the resulting expression while ignoring **evaluation order** will misidentify executable paths.

Similarly, in `if (name == null || name.isEmpty())`, the right-hand side runs only when `name != null`. Changing `||` to boolean `|` causes both sides to be evaluated.

### 6.3. Variable Reassignment Invalidates Earlier Conditions

```java
static int resetAndRead(String text, boolean reset) {
    if (text == null) return 0;
    if (reset) text = null;
    return text.length();
}
```

The first check ensures `text != null` **immediately after** the early exit. But when `reset == true`, the assignment `text = null` invalidates the earlier fact. The buggy path is:

```text
text_initial != null ∧ reset == true
  → text_after_assignment == null
  → text.length() throws NullPointerException
```

Keeping `text != null` from the start without **updating state upon assignment** will miss the NPE. In symbolic execution, versions `text₀` and `text₁` express that the assignment created a new value. In standard data-flow analysis, the assignment's transfer function must update nullness properly.

### 6.4. Boxing and Unboxing Can Fail Before Comparisons

```java
static boolean enabled(Boolean flag) {
    return flag && true;
}
```

`flag` has reference type `Boolean`; the `&&` operator needs to unbox it to `boolean`. When `flag == null`, a failure can occur **while evaluating the left-hand side**, before any `true`/`false` branch can be taken. A path-sensitive analysis must account for Java's **implicit conversions**, not just explicit method calls in source code.

### 6.5. Integer Overflow: Unbounded Algebra Cannot Be Applied Arbitrarily

```java
static boolean isLarger(int x) {
    return x + 1 > x;
}
```

For mathematical integers, the condition above is always true. But for Java `int`, when `x == Integer.MAX_VALUE`, `x + 1` overflows to `Integer.MIN_VALUE`; the expression returns `false`. Thus the `false` path **is feasible**. An analyzer using a solver over unbounded integers that prunes that path as `UNSAT` can produce a **false negative** due to an incorrect semantic model, regardless of how path-sensitive it is.

When modeling JVM bytecode, one must accurately model primitive bit widths and signedness, casts, array operations, exceptions, and heap state. **Many path conditions do not guarantee a sound model if the underlying operations do not match Java semantics.**

## 7. Preserving Correlation Across Multiple Variables, Objects, and Side Effects

### 7.1. Consistency Across Multiple Reads

```java
static void readTwice(java.util.concurrent.atomic.AtomicInteger counter) {
    if (counter.getAndIncrement() == 0) {
        if (counter.getAndIncrement() == 1) {
            System.out.println("Can print");
        }
    }
}
```

If `counter` is non-`null`, in a single-threaded run starting at `0`, the first call returns `0` and increments to `1`; the second call returns `1` and increments to `2`, so both conditions can hold. Two calls to `getAndIncrement()` cannot be treated as **the same immutable variable** merely because their call syntax is identical. In multithreaded environments, interactions under Java's concurrency semantics must also be considered.

Path-sensitive analysis must maintain **updated state after side effects**. If a tool mistakenly assumes `getter` or native calls are pure, it may prune valid paths or draw wrong conclusions about values.

### 7.2. A Condition on an Object Field Can Be Invalidated After a Call

```java
class Holder {
    String text;

    void clear() {
        text = null;
    }

    int lengthAfterClear() {
        if (text == null) return 0;
        clear();
        return text.length();
    }
}
```

On the path past the first check, `text != null`. However, `clear()` mutates the field to `null`, and `text.length()` throws an NPE. If the analysis does not track the **heap effects** of calls, it may retain the stale assumption and **miss the bug**.

For fields that may be modified by other threads—such as shared data lacking proper synchronization guarantees—even two consecutive reads must account for potential state changes. A local variable holding the same reference carries different guarantees than re-reading a mutable field.

### 7.3. Aliasing: Two Reference Names Can Point to One Object

```java
class Box {
    String value;
}

static int access(Box first, Box second) {
    if (first == null || second == null) return 0;
    first.value = "ready";
    second.value = null;
    return first.value.length();
}
```

If `first == second`, both variables point to **the same `Box`**. Assigning `second.value = null` makes `first.value` equal to `null`, causing an NPE on the last line. If the two variables point to different objects, the last line is null-safe.

This shows that **path sensitivity alone is not enough**: alias possibilities between receivers—i.e., **points-to/alias analysis**—are required. When checking path conditions, it may be necessary to distinguish `first == second` from `first != second` or maintain a sufficiently conservative heap summary.

### 7.4. When Timely Path Merging Is Still Safe

Keeping every path as a separate state indefinitely is not required for precise analysis. Example:

```java
static int simple(boolean flag) {
    int x;
    if (flag) x = 10;
    else x = 20;
    return x + 1;
}
```

If the goal is solely to prove `x > 0` at `return` and that the addition does not overflow in this range, joining `x ∈ [10, 20]` is still **precise enough** for the property under inspection. An analysis can selectively merge branches instead of tracking `flag` at every step. **Appropriate sensitivity depends on the question being answered**, not merely the number of stored paths.

## 8. Loops and Path Explosion

### 8.1. Each Iteration Can Double Choices

```java
static int positives(int[] values) {
    int count = 0;
    for (int x : values) {
        if (x > 0) count++;
    }
    return count;
}
```

If the array has `n` elements with independent signs, just the `x > 0` branches can create up to `2^n` path combinations. With `n = 20`, there are already up to **1,048,576** combinations by this count. A path-sensitive analyzer cannot expect to store every individual path of every loop in a large program forever.

### 8.2. An Example Requiring a Loop Invariant

```java
static void scan(int[] data) {
    if (data == null) return;
    for (int i = 0; i < data.length; i++) {
        if (i < 0) {
            System.out.println("Infeasible branch");
        }
    }
}
```

Upon entering the loop body on each iteration, `i` starts at `0` and only increments while still less than `data.length`. Since `data.length` is a non-negative integer not exceeding `Integer.MAX_VALUE`, `i` is non-negative in every iteration that actually enters the loop body in this example. The **invariant `i >= 0`** proves the `i < 0` branch infeasible.

If a tool only performs **loop unrolling** a few times and stops, it can verify a few iterations but cannot by itself prove an invariant for all iterations. **Abstract interpretation and fixed-point computation** provide a way to reason without enumerating every path.

### 8.3. Anti-Explosion Techniques

| Strategy | How It Works | Main Trade-off |
| --- | --- | --- |
| **Path pruning** | Drops paths proven to have contradictory conditions (`UNSAT`). | Feasibility-check cost; requires accurate Java semantics. |
| **State merging** | Joins states at branch merge points. | Saves state count but can lose correlation or produce large formulas. |
| **Trace partitioning** | Retains a few important path groups by predicate. | Precision depends on how partition conditions are chosen. |
| **Bounded path exploration** | Caps steps, branches, depth, or loop iterations. | May miss bugs beyond the explored bound. |
| **Widening/narrowing** | Approximates loop state to reach a fixed point, then selectively tightens. | May lose precision and increase false positives. |
| **Summary / invariant** | Replaces long loops or calls with proven properties. | Depends on the soundness and strength of the summary/invariant. |

**Do not confuse:** `UNSAT` is a conclusion about constraints; **cutting due to budget exhaustion** is a tool execution decision. When stopping due to a timeout or path limit, finding no errors does not prove all remaining paths are safe.

### 8.4. Long Paths Can Change Detection

```java
static void deepCheck(int[] a) {
    if (a == null || a.length < 9) return;
    for (int i = 0; i < a.length; i++) {
        if (i == 8 && a[i] == 0) {
            System.out.println(100 / a[i]);
        }
    }
}
```

The input `new int[9]` triggers an `ArithmeticException` at iteration `i == 8`. If a tool unrolls only **8 iterations of the loop body**, from `i == 0` through `i == 7`, with no alternative loop reasoning, it may miss the buggy path. This is a risk of a **false negative due to exploration bounds**, not an unsatisfiable path formula.

## 9. Exceptions and Method Calls Also Create Paths to Distinguish

### 9.1. Exception Edges Are Not Ordinary Branches

```java
static int parseOrZero(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException ex) {
        return 0;
    }
}
```

With `text = "123"`, the call returns `123`; with `text = "abc"`, it throws `NumberFormatException`, and the `catch` path returns `0`. A CFG for Java analysis must represent the appropriate **exception edges**. Omitting exception edges leaves paths to `return 0` incomplete, even if the tool calls itself path-sensitive.

`finally` can also execute when leaving `try` via `return` or `throw`, and can alter state or control outcomes. Library calls can throw exceptions not declared as checked exceptions (e.g., runtime exceptions). **The path model must reflect exit paths relevant to the property under check.**

### 9.2. Conditional Summaries Instead of Inlining Every Body

```java
static String requireText(String input) {
    if (input == null) {
        throw new IllegalArgumentException("input missing");
    }
    return input;
}

static int run(String input) {
    String accepted = requireText(input);
    return accepted.length();
}
```

An accurate **summary** can record: `requireText` throws an exception when `input == null`; **if it returns normally**, the result is non-`null` and equals the input reference. Applying this summary in `run`, the analyzer can deduce `accepted = NonNull` on the continuation path without re-exploring the callee body at every call site.

If the summary only says “may return `null` or non-`null`”, precision degrades and may generate an NPE warning. If the summary is wrong—e.g., claiming it **always returns non-`null`** while the real implementation has a branch returning `null`—it can cause a false negative. Context sensitivity, conditional summaries, and path sensitivity can be combined, yet they are not identical.

### 9.3. Dynamic Dispatch, Reflection, and Unknown Call Paths

```java
interface Supplier {
    String get();
}

static int measure(Supplier supplier) {
    return supplier.get().length();
}
```

If `supplier` is non-`null`, whether `get()` returns `null` depends on the implementation. Path-sensitive analysis inside `measure` **cannot resolve** this if the call graph has not determined which implementations can be invoked. With reflection, dynamic class loading, or native calls, method bodies may also be unavailable to the analyzer. In such cases, conservative models, library summaries, classpath information, and explicit scope assumptions are required.

Path sensitivity can prune contradictory paths **within the set of paths known to the tool**; it cannot synthesize missing interprocedural edges on its own. This is a practical limitation when interpreting results from a Java static analyzer.

## 10. Path Sensitivity in Security Vulnerability Detection

Taint analysis searches for paths where **untrusted data (source)** flows to a **dangerous destination (sink)**. A path-insensitive tool may see that the source and sink are connected in the CFG, yet lack enough information to prove they **can lie on the same execution path**. Two scenarios must be distinguished: a taint path that is **truly feasible** and a path **excluded by conditions**.

### 10.1. Infeasible Path to Dynamic SQL

```java
import java.sql.SQLException;
import java.sql.Statement;

static void search(String userInput, int accessLevel, Statement statement)
        throws SQLException {
    if (accessLevel <= 0) {
        return;
    }

    if (accessLevel < 0) {
        statement.executeQuery(
            "SELECT id FROM users WHERE name = '" + userInput + "'");
    }
}
```

Assume `userInput` is untrusted data. String concatenation into SQL is an **unsafe pattern** if executable. However, the path condition to `executeQuery` is:

```text
(accessLevel > 0) ∧ (accessLevel < 0)
```

The PC is **UNSAT**. In the given code, the path from `userInput` to `executeQuery` **cannot execute**, so a report asserting that the sink receives runtime data here can be a false positive. A path-sensitive analyzer can prove the contradiction and prune the path.

However, this should not be treated as a **SQL injection defense**: if someone changes a condition, the branch can become active again. Identifying infeasible paths for triage differs from designing safe SQL queries.

### 10.2. When the Path to the Sink Is Truly Feasible

```java
static void unsafeSearch(String userInput, int accessLevel, Statement statement)
        throws SQLException {
    if (accessLevel <= 0) return;

    statement.executeQuery(
        "SELECT id FROM users WHERE name = '" + userInput + "'");
}
```

The PC to the sink is simply `accessLevel > 0`, which is **satisfiable** (e.g., `accessLevel = 1`). An access-control check **does not sanitize `userInput`**. If the string comes from an untrusted source, a SQL injection rule has good reason to warn. Path sensitivity must not suppress warnings merely because an authentication or `null` check unrelated to SQL content exists.

A safer approach is **parameterizing values** instead of concatenating them into SQL:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

static void safeSearch(String userInput, Connection connection)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement query = connection.prepareStatement(sql)) {
        query.setString(1, userInput);
        try (ResultSet rows = query.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

This example uses a placeholder for the lookup **value**. When investigating a taint warning, one must examine **reachability to the sink**, **data sources**, **safe handling**, and the **analyzer's API models**. Path sensitivity is part of the picture, not a substitute for understanding library calls.

### 10.3. Interprocedural Security-Sensitive Paths

```java
interface Handler {
    void handle(String input);
}

static void dispatch(Handler handler, String input, boolean enabled) {
    if (!enabled) return;
    handler.handle(input);
}
```

To know which sink `input` reaches, the analyzer must trace flow through `handler.handle`. Path sensitivity knows the call only executes when `enabled == true`, yet **does not by itself know which implementation** will run or whether any callback/reflective call continues receiving the data. Effective taint analysis requires coordinating **call graph, alias analysis, data flow, path conditions, and interprocedural summaries**.

## 11. Source and Bytecode Analysis: Where Do Branch Conditions Live?

### 11.1. From AST to CFG

A Java source analyzer typically reads the AST, resolves types/methods, and constructs a CFG. The code:

```java
static int size(String value) {
    if (value == null) return 0;
    return value.length();
}
```

can become a CFG with **`value == null`** and **`value != null`** edges. On the second edge, `value = NonNull`. A **JVM bytecode** analyzer can also recover equivalent conditions from null-check instructions, such as `ifnull` or `ifnonnull`, depending on how the compiler generates code.

```mermaid
flowchart TD
    A["Entry: value = MaybeNull"] --> B{"value == null?"}
    B -- "true" --> C["return 0"]
    B -- "false" --> D["value = NonNull"]
    D --> E["value.length()"]
    E --> F["return length"]
```

**Similarity:** both approaches must reason along the corresponding edges and compute the effects of assignments/calls. **Difference:** a bytecode analyzer may have to reconstruct links to source variables, conditional expressions, and source line numbers from JVM instructions; a source analyzer may have clearer annotations and syntax structure, yet requires proper classpath and symbol resolution.

### 11.2. Java Semantics Matter More Than Representation Form

Several cases must be modeled in both analysis forms:

| Case | What Path-Sensitive Analysis Must Preserve Accurately |
| --- | --- |
| `&&` / `||` | The right-hand side is evaluated only on the matching edge of the left-hand side. |
| `Boolean` autounboxing | Can throw an NPE when converting a `null` `Boolean` to `boolean`. |
| `int` overflow | Mathematical model must match Java's 32-bit signed integers. |
| `try`/`catch`/`finally` | Throw/catch paths and `finally` blocks must be properly linked. |
| Overload/override | Statically selected targets and dynamically runnable implementations must be properly considered. |
| Alias and heap mutation | Updating through one reference can affect another reference pointing to the same object. |
| Reflection/native | If body or target is unknown, unknown effects must be recorded or modeled. |

A tool may claim to be “path-sensitive” yet only support specific operations and library patterns well. One should not treat an algorithm label as a **guarantee of full Java semantics coverage**.

## 12. Precision, Cost, and Soundness

### 12.1. Tracking More Paths Can Increase Cost

State count can grow **exponentially** when there are many independent branches. Even a short method with several boolean inputs can create many combinations. The cost lies not only in CFG edge count, but also in path-condition solving time, heap modeling, interprocedural calls, and state storage memory.

| Conceptual Analysis Level | Benefit | Trade-off |
| --- | --- | --- |
| Flow-sensitive, path-insensitive | Runs fast; suitable for many basic data-flow rules. | Merging branches can create infeasible variable combinations. |
| Intraprocedural path-sensitive | Preserves guards and branch correlations; cuts many false positives. | Many states; hard with loops and heap data. |
| Path-sensitive with selective partitioning | Prioritizes conditions relevant to bugs. | Quality depends on how predicates/branches are selected. |
| Interprocedural path-sensitive | Can trace data sources and conditions across methods. | Depends on call graph, summaries, and context; higher cost. |
| Symbolic execution with solver | Can produce witnesses and prove PCs unsatisfiable. | Prone to path explosion and solver timeouts. |

### 12.2. False Positives and False Negatives Arise for Different Reasons

**False positives:** an over-approximating analysis merges branches too broadly, retaining a path that is not actually feasible. For example, `lengthIfReady` is flagged for an NPE even though no path has both `status == 1` and `message == null`.

**False negatives:** a real bug exists, yet the tool misses it due to insufficient exploration depth, pruning paths upon hitting budget limits, missing call-graph targets, or **faulty modeling** (such as assuming `int` does not overflow). Even an analysis with very detailed PCs can miss bugs if it wrongly prunes paths or lacks information on native/reflective calls.

With a **sound over-approximation** within stated assumptions, precision loss typically leads to **spurious warnings**, and feasible states must not be arbitrarily dropped. Yet many practical tools use heuristics, depth limits, or incomplete library models; one should not assert general soundness merely because a tool supports path sensitivity.

### 12.3. Solver Status and Scan Completion Status

A log might contain:

```text
Method: Example.process
Path states explored: 1,250
Pruned as UNSAT: 170
Cut by depth budget: 24
Solver UNKNOWN / timeout: 3
Analysis status: INCOMPLETE
```

This is a **hypothetical output for learning how to read reports**, not a standard format of any product. `UNSAT` paths had a model-based reason to be pruned. Paths **cut by depth** or `UNKNOWN` queries have not been verified in that way. If a scan terminates early, a `0 findings` label only indicates no bugs were reported yet; **it does not prove all paths are safe**.

### 12.4. Configuring Budgets by Goal

In an IDE, feedback must be fast enough not to hinder coding. In CI, scan times should stay predictable and incomplete results should be clearly flagged. Deep analysis runs can raise path budgets, loop unrolling, or solver timeouts on critical modules. However, **increasing every threshold** does not always improve coverage: the tool may spend the extra time on one long branch and fail to reach others.

A sensible strategy is to inspect which kinds of paths were cut, adjust **one well-reasoned parameter**, and compare state counts, timeouts, bugs with witnesses, and time/memory. If the root cause is a **missing classpath or method summary**, raising time limits will not recover missing call targets.

## 13. Practical Workflow for Reading Path-Sensitive Warnings

When a Java tool reports *possible null dereference*, *division by zero*, *out of bounds*, *unreachable condition*, or a taint flow, investigate in order:

| Step | Question to Answer | Appropriate Evidence |
| --- | --- | --- |
| 1. Identify rule | What property is being checked? | Rule ID, code location, message. |
| 2. Trace control path | Which edges lead to the reported line? | CFG, `if`, `return`, `throw`, loops. |
| 3. Write PC | Which conditions must hold simultaneously? | True/false constraints of each branch. |
| 4. Track assignment timing | Is the variable reassigned after a check? | Def-use, value versions, transfer functions. |
| 5. Check correlation | Does the warning involve a relation between two variables? | Co-assigned branches, joins, aliases. |
| 6. Check calls/heap | Does a call mutate state, throw exceptions, or dispatch polymorphically? | Summaries, call graph, points-to, classpath. |
| 7. Check Java semantics | Is there overflow, short-circuiting, autounboxing, or concurrency? | Static types, operations, evaluation conditions. |
| 8. Check scan coverage | Were states cut or did the solver return `UNKNOWN`? | Timeouts, path depth, incomplete reports. |
| 9. Decide | Does the bug have a witness or is the path `UNSAT`? | Reproducing input, condition proof, environment assumptions. |

### 13.1. Note Template When Confirming a False Positive

Example with `lengthIfReady`:

```text
Call site: message.length()
Condition to reach call site: status == 1
Source states:
  ready=true  -> status=1, message="ok"
  ready=false -> status=0, message=null
No path exists: status=1 && message=null
Conclusion: NPE is infeasible at this line in current code.
Limitation: assumes only visible assignments occur, with no external mutation.
```

A conclusion backed by **paths and reasoning** is far more reliable than “tested it and saw no crash.” Conversely, if an input can reach the buggy state, reproduce it with a minimal test and fix the code rather than suppressing the warning.

### 13.2. Comparing Results Across IDE, Build, and CI

Results can differ on the exact same code if **JDK**, source level, classpath, analyzer/rule version, annotations/contracts, path limits, or framework support differ. When investigating discrepancies, record those factors before concluding one tool is “more path-sensitive” than another.

Some rules may use symbolic execution while others use only data-flow or syntactic patterns. Therefore, **do not assume all rules in the same tool share the same degree of path sensitivity**; inspect the mechanism and limits of the specific rule being applied.

## 14. Java Experiment: Comparing a Safe Path and a Buggy Path

The following snippet illustrates one case **that can be falsely flagged when correlation is lost** and one case where an **NPE genuinely occurs**:

```java
public class PathSensitivityDemo {
    static int correlated(boolean ready) {
        String message;
        int status;

        if (ready) {
            message = "ok";
            status = 1;
        } else {
            message = null;
            status = 0;
        }

        if (status == 1) {
            return message.length();
        }
        return 0;
    }

    static int genuinelyUnsafe(boolean reset) {
        String message = "ok";
        if (reset) {
            message = null;
        }
        return message.length();
    }

    public static void main(String[] args) {
        System.out.println(correlated(true));  // 2
        System.out.println(correlated(false)); // 0

        try {
            System.out.println(genuinelyUnsafe(true));
        } catch (NullPointerException ex) {
            System.out.println("Caught NullPointerException");
        }
    }
}
```

Save as `PathSensitivityDemo.java` in a test project with a suitable JDK and run:

```bash
javac PathSensitivityDemo.java
java PathSensitivityDemo
```

Expected output:

```text
2
0
Caught NullPointerException
```

**Explanation:** `correlated(true)` has `status == 1` and `message = "ok"`; `correlated(false)` has `status == 0` so it does not read `message.length()`. In `genuinelyUnsafe(true)`, the assignment `message = null` genuinely precedes `length()` on the same execution path. Output from a few runs is a useful illustration, but **does not replace analyzing conditions across all valid paths** for general programs.

### 14.1. A Single Run Cannot Test All Paths

The `correlated` example has only a boolean parameter, making both values easy to test. Yet with inputs like long arrays, object graphs, concurrent threads, or multiple methods, the number of cases can be vast. A test that does not throw an NPE on one input **does not mean** no other PC leads to failure. Path-sensitive analysis systematizes conditions, while dynamic testing confirms **witnesses** proposed by the analysis.

## 15. Self-Check Exercises

Identify the **actual paths**, **path conditions**, and **information at risk of being lost upon join** before checking the solutions.

### Exercise 1 — Correlation Between Flag and Reference

```java
static int f(boolean enabled) {
    String s = null;
    int mode = 0;
    if (enabled) {
        s = "yes";
        mode = 1;
    }
    if (mode == 1) {
        return s.length();
    }
    return 0;
}
```

Can `s.length()` encounter an NPE? Why might independent states `s = MaybeNull`, `mode ∈ [0,1]` be insufficient to prove safety?

### Exercise 2 — Unsatisfiable Path Condition

```java
static void g(int score) {
    if (score >= 50) {
        if (score < 20) {
            System.out.println("X");
        }
    }
}
```

Write the PC reaching `println`. Does the CFG have a structural path to that statement? Is the path feasible?

### Exercise 3 — Short-Circuiting and Non-Short-Circuiting Operators

```java
static boolean a(String value) {
    return value != null && value.length() > 0;
}

static boolean b(String value) {
    return value != null & value.length() > 0;
}
```

With `value = null`, which method throws an NPE? Explain the evaluation path of the right-hand side.

### Exercise 4 — Reassignment After a Guard

```java
static int h(String s, boolean change) {
    if (s == null) return 0;
    if (change) s = null;
    return s.length();
}
```

Give an input that triggers an NPE and indicate where the nullness information changes.

### Exercise 5 — Does Path Sensitivity Replace Alias Analysis?

```java
class Item { String label; }

static int inspect(Item a, Item b) {
    if (a == null || b == null) return 0;
    a.label = "ok";
    b.label = null;
    return a.label.length();
}
```

When does the final call throw an NPE? What information besides branch conditions is needed to conclude more accurately?

### Exercise 6 — `int` Is Not an Infinite Integer

```java
static boolean grows(int x) {
    return x + 1 > x;
}
```

An analyzer using unbounded integer algebra concludes the path returning `false` is `UNSAT`. Is this valid for Java? Provide a witness.

### Exercise 7 — Security Warning with a Contradictory Path

```java
static void find(Statement stmt, String userInput, int access)
        throws SQLException {
    if (access <= 0) return;
    if (access < 0) {
        stmt.executeQuery(
            "SELECT * FROM users WHERE name = '" + userInput + "'");
    }
}
```

Assume `userInput` is untrusted. Is there an execution path to `executeQuery`? If the second branch is changed to `if (access > 0)`, how does the conclusion change? Should the code continue concatenating dynamic SQL?

### Exercise 8 — Coverage and Loop Bounds

A path-sensitive tool unrolls only 4 loop iterations and uses no invariants or summaries. A bug appears only on the 7th iteration. What can be concluded when the scan reports `0 findings`? Can the pruned path be called `UNSAT`?

### Exercise 9 — Context Sensitivity Differs from Path Sensitivity

```java
static String identity(String x) {
    return x;
}

static void use() {
    String one = identity("ok");
    String two = identity(null);
    System.out.println(one.length());
}
```

Does `one.length()` throw an NPE? What information might a context-insensitive summary merging the two calls lose, even though `identity` has no branches?

### Exercise 10 — Checking Sufficiency of Information Before Dismissing a Warning

```java
interface Provider { String get(); }

static int length(Provider provider) {
    if (provider == null) return 0;
    return provider.get().length();
}
```

What did the guard prove? What additional information is needed to conclude `provider.get().length()` is safe? Is path sensitivity within this method alone sufficient?

<details>
<summary>Answers and Explanations</summary>

1. In the given code there is no NPE path at `s.length()`: if `mode == 1` then `enabled == true`, and `s` received `"yes"`. Independent joins can produce the spurious combination `mode == 1 && s == null`; correlations or separate branch paths must be retained to exclude it.
2. `PC = (score >= 50) ∧ (score < 20)` is `UNSAT`. The raw CFG has a path through both true branches, but the path is semantically infeasible; the statement cannot execute.
3. With `value = null`, `a` returns `false`: the `&&` operator skips the right-hand side. `b` throws an NPE because boolean `&` still evaluates `value.length()` when the left-hand side is false.
4. `s = "ok", change = true` passes the first guard with `s = NonNull`, then assigns `s = null` and causes an NPE. Nullness must be updated at assignments rather than keeping old facts forever.
5. If `a` and `b` are non-`null` yet **point to the same** `Item`, assigning `b.label = null` sets `a.label` to `null`. The analysis needs alias/points-to information and heap state; knowing only `if` branches is insufficient.
6. Incorrect. With `x = Integer.MAX_VALUE`, `int` addition by `1` overflows to `Integer.MIN_VALUE`, so the expression returns `false`. A sound model must keep this path.
7. With the original code, PC `access > 0 ∧ access < 0` is UNSAT; the path to the sink is infeasible. Changing it to `access > 0` creates a feasible path. Concatenating untrusted input into SQL remains an unsafe pattern; a parameterized `PreparedStatement` should be used for values.
8. `0 findings` only means no bugs were reported within the explored scope. The bug on iteration 7 may be missed; paths beyond the bound are **unexplored**, not proven UNSAT.
9. `one` receives `"ok"`, so `one.length()` is safe in this program. If a summary merges return values across all invocations into `MaybeNull` without distinguishing contexts or return–argument relations, it may warn falsely. Context-sensitive analysis or a relational summary `return == argument` can help; intraprocedural path sensitivity alone will not solve it.
10. The guard only proves receiver `provider != null` on the continuation path. It **does not prove `provider.get()` returns non-`null`**. Implementation resolution, return contracts, library summaries, and relevant exception/side-effect paths are needed; path sensitivity in this method alone is insufficient.

</details>

## 16. Summary

**Path sensitivity** is the ability to distinguish execution paths and retain constraints associated with each path. It explains why `status == 1` can imply a reference is non-`null`, why a CFG path can carry a contradictory PC, and why correlation-losing `join`s can cause false positives. At the same time, a path-sensitive analysis must properly update state across assignments, short-circuiting, exceptions, the heap, and calls according to **actual Java semantics**.

Keeping every path separate is not always feasible: loops and branches cause state explosion. Tools must combine `UNSAT` path pruning, state partitioning, selective joins, invariants, summaries, and resource budgets. **Running out of budget or lacking call-target information does not equate to proving safety.**

When reading static analysis warnings in an IDE, build, or CI, start from the control path to the reported line, write down the path condition, examine variable states at the exact point, and check for lost correlations. A clear explanation of **which paths can run, which cannot, and under what assumptions** is the foundation for distinguishing real bugs from false positives on solid grounds.
