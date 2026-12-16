# Flow Sensitivity

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we learn how to statically analyze Java source code and bytecode via control-flow graphs, data-flow analysis, and abstract interpretation to detect bugs, security risks, and code quality issues. A crucial design choice of an analyzer is **whether to distinguish the state of variables at different program points**.

**Flow sensitivity** means that the analysis accounts for the **possible execution order** of statements and tracks information at different program locations. For example, a reference may be `null` before an assignment, yet definitely non-null after the assignment; a resource may be open and then closed; a variable receiving untrusted input may be reassigned a constant value before reaching a sensitive operation.

In contrast, **flow-insensitive analysis** typically aggregates information for a variable or object over the analysis scope without precisely distinguishing state **before/after** each assignment. This approach is generally cheaper, but it can merge values that never coexist at the same point in time.

This lesson in the **Analysis Sensitivity** chapter focuses on flow sensitivity in Java—from examples, CFGs, `IN/OUT` equations, join points, and loops to applications in nullness, taint, and typestate. By the end of the lesson, you will be able to read warnings from your IDE, build, or CI and explain their limitations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **flow-sensitive** and **flow-insensitive** analyses using an example with multiple assignments.
2. Track the abstract state of a variable **at each point** on the CFG, including before and after branches.
3. Write the data-flow equations `IN[B]`, `OUT[B]` and understand the roles of **transfer**, **join**, and **GEN/KILL**.
4. Explain why **flow sensitivity does not imply path sensitivity**, context sensitivity, or field sensitivity.
5. Relate statement order to **null dereference, division by zero, taint, resources, and loop invariants**.
6. Understand the costs, limitations, and Java scenarios that make state tracking harder.

## 2. One Variable, Multiple States Over Time

Consider the following code:

```java
static int example() {
    int divisor = 0;
    divisor = 5;
    return 100 / divisor;
}
```

Here there are two definitions of `divisor`, but the division can only use **the value from the second assignment**.

| Location | Statement Just Executed | Value of `divisor` in Flow-Sensitive Analysis |
| --- | --- | --- |
| Before the first assignment | No local value considered yet | Not yet assigned in source code |
| After `divisor = 0` | First definition | `CONST(0)` |
| After `divisor = 5` | Second definition | `CONST(5)` |
| At `100 / divisor` | Variable use | `CONST(5)` |

A **flow-sensitive** analyzer can prove at the division that the denominator is `5`, so **there is no integer division-by-zero bug at this statement**.

A **flow-insensitive** analyzer at the value-set level might merge the definitions `0` and `5` into `{0,5}` for the same variable. When reading the division, it lacks ordering information to exclude `0`, so it may report a **potential division by zero** even though `0` has already been overwritten.

This **does not mean every flow-insensitive analyzer reports the same error**; a rule may apply a different technique, but the example illustrates the source of precision loss caused by merging states.

### 2.1. Reversing Statement Order Changes the Conclusion

```java
static int unsafeExample() {
    int divisor = 5;
    divisor = 0;
    return 100 / divisor;
}
```

This time, the last statement before the division assigns `0`, so the integer division will throw `ArithmeticException` if execution reaches it. A flow-sensitive analysis identifies **`CONST(0)` at the exact call site**. If both examples are simply merged into `{0,5}`, we lose the decisive distinction between code that is safe with respect to this bug and buggy code.

**Key takeaway:** Flow sensitivity cares about **which values can reach a point** and **which assignment can overwrite another**, not merely finding all values ever written in the method.

## 3. More Formally: State at Each Program Point

Formally, we denote:

```text
State[p] = abstract information at program point p
```

For variable `x` and a constant domain:

```text
State[before assignment](x) = UNKNOWN
State[after x = 3](x)       = CONST(3)
State[after x = 7](x)       = CONST(7)
```

The information is **flow-sensitive** because it is attached to a **location** `p`. In a flow-insensitive approach, the same scope might use a single aggregated state:

```text
PossibleValues(x) = {3, 7}
```

This state is still useful for questions like “could `x` ever hold a negative value?” or “which objects could a variable point to?”, but it cannot by itself answer “what is `x`'s value **right before this statement**?”.

### 3.1. “Flow” Means Control Flow, Not Just Data Flow

The word *flow* in **flow sensitivity** refers to respecting the program's **control flow and statement order**. It is not synonymous with “having a data-flow graph” or “an analysis that reads variables”.

An analyzer can use data flow yet still be **flow-insensitive** if assignments are collected and constraints solved without distinguishing order. Conversely, flow-sensitive analysis typically runs on a CFG or equivalent representation to know **which statement paths can lead to a point**.

### 3.2. Soundness and Precision

For a **may-analysis** that attempts to cover everything that could happen:

- **Flow-insensitive** often keeps more possibilities than necessary at a location → prone to *false positives*.
- **Flow-sensitive** can eliminate overwritten definitions, reducing spurious warnings.
- **Both can still be sound approximations** if transfer functions, state joins, and program modeling preserve all relevant real behaviors.

One should not say “flow-insensitive is always wrong” or “flow-sensitive automatically has no false positives”. Reliability also depends on the abstract domain, branch dependencies, library calls, the heap, exceptions, and scan scope.

## 4. CFG as the Foundation for Tracking Statement Order

Consider a computation with a branch:

```java
static int compute(boolean discount) {
    int fee = 10;

    if (discount) {
        fee = 3;
    }

    int result = fee * 2;
    return result;
}
```

Simplified Control-Flow Graph (CFG):

```mermaid
flowchart TD
    E["E: fee = 10"] --> C{"C: discount?"}
    C -->|true| T["T: fee = 3"]
    C -->|false| J["J: join"]
    T --> J
    J --> R["R: result = fee * 2; return"]
```

At point `J`, there are two sources of information:

- `discount == false` branch: not reassigned, so `fee = 10`.
- `discount == true` branch: assigns `fee = 3`.

If using a value-set domain, `fee ∈ {3,10}`, so `result ∈ {6,20}`. If using a constant propagation domain that can only hold **a single constant**, `fee` becomes `UNKNOWN` at `J`, even though there are exactly two possible concrete values.

**Note:** Flow-sensitive does not mean each point always holds exactly **one** value. It may still need to **join states from multiple branches** so as not to miss possibilities.

### 4.1. A Branch That Does Not Pass Through an Assignment

The `false` edge goes directly from `C` to `J`, so the definition `fee = 10` **still reaches** `J` along that path. A diagram or algorithm that mistakenly assumes both branches pass through `fee = 3` would conclude `fee = 3` always holds—and could mask a bug.

### 4.2. Return and Exception Paths

A complete CFG must also represent `return`, `throw`, `break`, `continue`, `try`/`catch`/`finally`, and calls that may throw exceptions. If a branch `return`s before point `J`, information from that branch is **not** joined into `J` along normal flow. If exceptions and handlers are present, state can flow along the corresponding exceptional edges.

## 5. Data-Flow Equations of Flow-Sensitive Analysis

In a basic-block formulation, each block `B` typically has:

- `IN[B]`: abstract state **immediately before** the block.
- `OUT[B]`: abstract state **after** the block completes normally.
- `TRANSFER_B`: effect of the statements in the block on the state.
- `JOIN`: how information from predecessors of `B` is combined.

For **forward analysis**:

```text
IN[B]  = JOIN(OUT[P] for predecessors P entering B)
OUT[B] = TRANSFER_B(IN[B])
```

Information at **entry** is provided by parameters, contracts, the environment, or initial values. When branch conditions exist, more precise variants use **edge-filtered state** before performing `JOIN` at the target.

### 5.1. Example of Statement-Order Transfer Function

```java
int x = 2;
int y = x + 5;
x = 8;
int z = y + x;
```

Assuming a constant propagation domain capable of evaluating simple expressions:

| After Statement | `x` | `y` | `z` |
| --- | --- | --- | --- |
| `x = 2` | `2` | — | — |
| `y = x + 5` | `2` | `7` | — |
| `x = 8` | `8` | `7` | — |
| `z = y + x` | `8` | `7` | `15` |

Changing `x` **does not change `y` from 7 to 13** because `y` was already computed from the earlier value of `x`. This is statement ordering at the level of expressions and assignments, not just the structure of a single variable.

### 5.2. GEN/KILL in Reaching Definitions

A classic analysis is **reaching definitions**: at point `p`, which assignment statements **could** have produced the value currently being used?

For a block `B`, the standard formula is:

```text
OUT[B] = GEN[B] ∪ (IN[B] \ KILL[B])
```

Where:

- `GEN[B]` consists of definitions generated in `B` that can still reach the end of the block.
- `KILL[B]` consists of older definitions that are overwritten.
- `IN[B]` is the set union of `OUT` from predecessors, because this is a **may** question.

Example:

```java
int value = 1;      // d1
value = 4;          // d2
consume(value);     // use
```

At `consume(value)`, definition `d2` reaches `use`; definition `d1` has been **killed** by `d2` along every path in this snippet. One cannot accurately say that `use` may receive `1` merely because `1` was once assigned.

In Java with aliases/heap, “kill” requires a more precise model: writing to `a.field` can affect `b.field` if `a` and `b` point to the same object; a simple local rule cannot be applied to all field writes.

### 5.3. May-Analysis and Must-Analysis Use Different Joins

For **reaching definitions**, we ask which definitions **may** reach a point: typically using set **union**.

For a **must-analysis** problem, such as “has an expression already been evaluated on **every** path to this point?”, combining paths may use **intersection**. The choice depends on the **information ordering and the problem**; not every flow-sensitive analysis uses set union.

## 6. Nullness Example: Before and After a Guard

Consider:

```java
static int lengthOrZero(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

At method entry, without any constraints, `input` can be `NULL` or `NONNULL`. The `input == null` path returns immediately; the remaining path reaches `input.length()` with the fact `input != null`.

```mermaid
flowchart TD
    E["Entry: input = MAYBE_NULL"] --> C{"input == null?"}
    C -->|true: NULL| T["return 0"]
    C -->|false: NONNULL| F["input.length()"]
    F --> R["return length"]
```

An analysis that is CFG-sensitive and performs **edge condition refinement** can prove there is no null dereference on the path to `length()`.

However, **flow sensitivity** and **condition refinement** are two related features, not completely identical. Some analyzers keep per-point state but have weak guard refinement, or do not fully model conditions, so they still warn at safe statements.

### 6.1. An Assignment Can Repair a Dangerous State

```java
static int safeAfterAssignment(String input) {
    String value = input;   // MAYBE_NULL
    value = "ready";        // NONNULL
    return value.length();  // null-safe
}
```

Tracking **before/after reassignment** reveals that `value` is non-null at `length()`. A flow-insensitive analysis that only stores the summary `value ∈ {NULL, NONNULL}` may miss this guarantee.

### 6.2. Not Every Guard Preserves a Stable Value

```java
static int unsafeField(Holder holder) {
    if (holder.value != null) {
        externalMutation(holder);
        return holder.value.length();
    }
    return 0;
}
```

With:

```java
final class Holder {
    String value;
}
```

If `externalMutation(holder)` can set `holder.value = null`, the earlier check **is not sufficient to guarantee safety** for the later field read. A sound flow-sensitive analysis must consider **side effects and aliases**, and must not retain `NONNULL` indefinitely across a call that may mutate the field.

In multithreaded code, a field's value can also be changed by another thread under Java's synchronization/memory model rules; purely sequential analysis must explicitly state its concurrency assumptions.

## 7. Taint Example: Untrusted Data Overwritten

Suppose a method receives a user parameter:

```java
static void query(
        java.sql.Statement statement,
        String untrustedSql) throws java.sql.SQLException {

    String sql = untrustedSql;              // may be TAINTED
    sql = "SELECT id FROM public_items";    // fixed constant

    try (java.sql.ResultSet rows = statement.executeQuery(sql)) {
        while (rows.next()) {
            // Process result rows.
        }
    }
}
```

In the first assignment, `sql` depends on untrusted data. In the second assignment, the old content **is overwritten** with a fixed SQL string. At `executeQuery(sql)`, `untrustedSql` **no longer flows through variable `sql` to this sink argument** in the given snippet.

A **flow-sensitive taint analysis** can yield:

```text
After sql = untrustedSql:                  TAINTED
After sql = "SELECT id FROM public_items": CLEAN (with respect to the taint source under consideration)
At executeQuery(sql):                      CLEAN
```

A flow-insensitive analysis might merge `TAINTED` and `CLEAN` and emit a spurious SQL injection warning if it does not know the clean assignment occurred **after** the tainted assignment.

**Important limitation:** The `CLEAN` conclusion here **only states** that the query argument no longer depends on `untrustedSql`; it does not by itself prove that data access permissions, database configuration, or overall application logic are secure. For SQL with dynamic values, the proper fix is usually **parameterization with `PreparedStatement`**, rather than manual string concatenation.

### 7.1. Reversing the Order Creates a Real Risk

```java
String sql = "SELECT id FROM public_items";
sql = untrustedSql;
statement.executeQuery(sql);
```

Now the sink can receive the untrusted string itself. If one only looks at the set of assignments `{constant, untrusted}` without considering order, the two scenarios cannot be distinguished even though their risks are completely different.

### 7.2. Taint Across a Call Chain

In interprocedural analysis:

```text
HTTP input → controller → service → formatter → repository → SQL sink
```

Intraprocedural flow sensitivity within each method must be combined with a **call graph**, argument-to-result relationships, side effects, and library summaries. Flow sensitivity inside a single method **does not automatically** mean the tool sees the entire interprocedural path.

## 8. Typestate Example: Opening, Closing, and Using a Resource

Resource state depends heavily on statement order:

```java
static int wrongOrder(java.io.InputStream input)
        throws java.io.IOException {
    input.close();
    return input.read();
}
```

A simple typestate model might consider:

```text
Before close():     state may be OPEN / CLOSED / UNKNOWN
After close():      CLOSED (according to the modeled contract)
At read():          read operation on CLOSED state
```

Many `InputStream` implementations will throw `IOException` when read after closing, yet **one should not claim every subclass of `InputStream` always behaves identically**: the exact effect of `close()` and `read()` depends on the implementation and contract. A rule must accurately model the specific class/API before concluding this is a definite bug.

Typical resource usage:

```java
static int firstByte(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.InputStream in =
                 java.nio.file.Files.newInputStream(path)) {
        return in.read();
    }
}
```

`try-with-resources` guarantees that resource-closing logic is executed upon exiting the block according to Java rules, including on `return` or exception throws. A flow-sensitive CFG/typestate analyzer must properly account for the order **open → read → close** and exception/cleanup edges.

### 8.1. Flow-Sensitive Is Not Enough Without Knowing Who Owns the Resource

If a library method accepts an `InputStream` and may close it itself, the caller may not know the state after the call. **Ownership**, **method summaries**, and heap effects must be combined. Examining statement order in the visible source code alone is insufficient to conclude.

## 9. Flow Sensitivity and Loops

Loops cause the same statements to execute multiple times. Flow-sensitive analysis must join:

1. State coming from **before the loop** into the loop header.
2. State coming from **previous iterations** back along the back edge.

Example:

```java
static int lastOrDefault(int[] values) {
    int last = -1;
    for (int value : values) {
        last = value;
    }
    return last;
}
```

If `values` is an empty array, `last = -1`; if it has elements, `last` is the last element. A flow-sensitive analyzer must still preserve both possibilities when **the array length and contents are unknown**.

### 9.1. Fixed Point for Cycles

Suppose we analyze reaching definitions of `last`:

```text
d0: last = -1     (before loop)
d1: last = value  (inside loop)
```

At the loop head, `d0` can reach on the first entry, while `d1` can reach after one iteration. At `return`, depending on the iteration count, the reaching definition is `d0` or `d1`.

On the CFG, equations are typically iterated with a **worklist** until a **fixed point**:

```text
Initialize state at entry.
Push affected blocks into worklist.

While worklist is not empty:
    pop block B
    compute IN[B] from predecessors
    compute OUT[B] according to statements in B
    if state changed:
        update and re-enqueue successor blocks
```

In a finite domain with appropriate monotonic transfer and update operations, the state sequence will stabilize. For infinite domains or intervals with long ascending chains, the analyzer may use **widening** or other convergence techniques. **Solver convergence** does not mean the Java program is guaranteed to terminate.

### 9.2. Back Edges, `break`, and `continue`

In a `for` loop, `continue` transfers control to the **update step** before checking the condition; `break` goes to the point after the loop, skipping that iteration's update step. These two edges carry different states to different points on the CFG.

An analyzer that only processes sequential flow and misses `break` or `continue` branches can lose valid paths and infer wrong values at `return`.

## 10. Comparison with Path Sensitivity

**Flow sensitivity** asks: “How does the state at **this location** differ from the state at **another location**?”

**Path sensitivity** asks: “Which conditions must **simultaneously hold on the same execution path** to reach this location?”

These two capabilities complement each other, but they are not identical.

### 10.1. Example of Correlation Loss at a Join Point

```java
static boolean impossiblePair(boolean flag) {
    int x;
    int y;
    if (flag) {
        x = 1;
        y = 0;
    } else {
        x = 0;
        y = 1;
    }
    return x == 1 && y == 1;
}
```

The actual result is **always `false`**: there is no path that simultaneously assigns `x = 1` and `y = 1`.

A **flow-sensitive but path-insensitive** analysis using separate value domains per variable may join at `return` into:

```text
x ∈ {0, 1}
y ∈ {0, 1}
```

Without preserving the relationship between `x` and `y`, the analysis may form the spurious combination `(1,1)` and **fail to prove that `return` is always false**. A path-sensitive analysis, or a relational domain tracking pairs:

```text
(x, y) ∈ {(1,0), (0,1)}
```

can eliminate the infeasible combination.

**Conclusion:** Distinguishing state across program points **does not automatically guarantee** preserving correlation between variables across branches after joining control flow.

### 10.2. Flow Sensitivity Also Differs from Context Sensitivity

With:

```java
static String identity(String value) {
    return value;
}
```

If one caller passes a non-null string and another caller passes `null`, a **context-insensitive** interprocedural analysis may merge `identity`'s input into `MAYBE_NULL`. **Context-sensitive** analysis can distinguish the two calls.

This differs from flow sensitivity: an analyzer can be flow-sensitive **inside `identity`** while still not distinguishing caller contexts.

## 11. Commonly Confused Sensitivity Dimensions

| Dimension | What It Distinguishes | Example |
| --- | --- | --- |
| **Flow sensitivity** | State at points in control-flow order | `x = 0; x = 5;` leaves only `5` at division |
| **Path sensitivity** | Conditions and correlations along each path | `x=1` goes with `y=0`, never combined into `(1,1)` |
| **Context sensitivity** | A callee invoked from different call sites/contexts | Two callers passing arguments with different nullness |
| **Field sensitivity** | Different fields of an object | `user.name` distinct from `user.token` |
| **Object sensitivity / heap sensitivity** | Different objects/heap locations | Two `User` instances not erroneously merged |
| **Exception sensitivity / awareness** | State along normal vs. exceptional exit paths | `close()` inside `finally` |

Tools may combine some dimensions but not all. Increasing precision usually increases state count, memory, and time.

### 11.1. Flow-Sensitive and Flow-Insensitive Can Coexist

An analyzer may use a **flow-insensitive points-to analysis** to find candidate target objects, and then run a **flow-sensitive nullness/typestate analysis** on the CFG to check specific rules. Therefore, calling a tool “flow-sensitive” across **all features** without considering individual rules or phases can be misleading.

## 12. SSA Helps Represent Definition–Use Order

A common intermediate representation is **Static Single Assignment (SSA)**: each versioned variable in the IR is defined exactly once.

The code:

```java
int a = 3;
a = a + 2;
int b = a * 4;
```

can be conceptually represented as:

```text
a_1 = 3
a_2 = a_1 + 2
b_1 = a_2 * 4
```

Here `b_1 = 20`, with no ambiguity about which version of `a` reaches the multiplication. With branching:

```java
int x;
if (flag) {
    x = 1;
} else {
    x = 2;
}
use(x);
```

SSA can use:

```text
if flag:
    x_1 = 1
else:
    x_2 = 2
x_3 = phi(x_1, x_2)
use(x_3)
```

`phi` (`φ`) selects a value based on **the predecessor edge entering the join point** in the IR, not an executed Java call. SSA generally makes **def-use** flow clearer; however, **using SSA does not automatically make the entire analyzer path-sensitive or flow-sensitive for the heap**.

### 12.1. Source and Bytecode

A source analyzer can start from an AST and build an IR/CFG. A bytecode analyzer can translate `.class` instructions (assignments via local slots, operand stack, branches, and calls) into an SSA-form or other IR.

Compilation can alter block structure, generate helper code for lambdas/switches, and affect reported warning locations. Even so, the **“which definition reaches which use”** relationship remains what the analysis must preserve according to Java semantics.

## 13. Hard Cases: Aliases, Heap, Calls, and Concurrency

### 13.1. Aliases Cause Writes to Affect Multiple Names

```java
final class Box {
    int number;
}

static int afterMutation(Box a, Box b) {
    a.number = 0;
    b.number = 7;
    return a.number;
}
```

If `a == b`, the return value is `7`; if `a != b`, the result is `0`. A flow-sensitive analyzer still needs **points-to/alias analysis** to know whether `b.number = 7` can overwrite the data viewed through `a.number`.

For fields/arrays, a naive analysis that retains `a.number = 0` across every call or every write through an alias will be unsound.

### 13.2. Opaque Library Calls

```java
String name = "ready";
externalService.updateState();
use(name);
```

If `name` is an unassigned-to local reference, the call `updateState` cannot **reassign the caller's local variable itself** via normal Java method invocation mechanics. However, the library can mutate a **mutable object pointed to by another variable**, static state, or data read by a subsequent call.

It is important not to indiscriminately havoc **all immutable locals**, nor assume all heap state remains unchanged when the callee body is unseen. Method summaries must accurately model **affected objects**, side effects, and exceptions.

### 13.3. Concurrency and the Memory Model

Between checking a field and its next use, another thread can modify the field if the program shares data. Flow-sensitive analysis **within a single thread** does not automatically prove invariants across threads.

When reviewing a warning, one must distinguish:

- **Sequential/single-threaded** analysis assumptions.
- Whether the program actually **has concurrency** and whether synchronization/happens-before constraints exist.
- Whether the analyzer models asynchronous effects or only inspects direct call paths.

## 14. Costs and Trade-offs

| Criterion | Flow-insensitive | Flow-sensitive |
| --- | --- | --- |
| **Stored information** | Usually a single aggregated state for the scope | Information at multiple points or basic blocks |
| **Assignment order** | Usually does not distinguish before/after | Distinguishes overwritten definitions |
| **Branches, loops** | Usually less detailed | Uses CFG, join, and fixed-point iteration |
| **Precision at use** | May contain values from unrelated earlier/later statements | Usually eliminates values that cannot reach this location |
| **Cost** | Usually lower | Usually increases time/memory, especially with heap/interprocedural analysis |
| **Typical applications** | Fast approximation of object sets, preprocessing | Nullness, taint, typestate, many path-dependent rules |

No single approach is always optimal. In a large project, the right choice depends on **codebase size, the property being checked, CI requirements, resource budget, and acceptable false positive rate**.

### 14.1. Higher Precision Still Has Limits

Flow-sensitive does not mean the solver can prove every feasible path. Remaining limits may include:

- **Path explosion** when retaining many branches and execution paths.
- **State merging** causing loss of relationships between variables.
- **Interprocedural analysis depth** and libraries lacking implementations.
- **Abstract domain limitations**: sign, constant, interval, and taint retain different information.
- **Convergence conditions and widening** in loops may over-broaden state.
- **Java semantics**: `int`/`long` overflow, exceptions, reflection, proxies, native code, and concurrency.

Therefore, sound warnings should be accompanied by evidence, assumptions, and tool limitations—not merely a “flow-sensitive” label.

## 15. Reading and Verifying Warnings in IDE, Build, and CI

Suppose an illustrative report shows:

```text
Rule: possible-null-dereference
Method: ReportService.render
Location: call to value.length()
Abstract value: MAYBE_NULL
Analysis: flow-sensitive, path-insensitive
Library models: partially available
```

To verify:

1. **Identify the reported point:** what is the value of `value` **right before `length()`**? Do not just inspect assignments at the top of the file.
2. **Trace back definitions:** is there a `NONNULL` assignment on **every path** to the use? Is there a `return` or exception path that skips an assignment?
3. **Inspect join points:** do two branches assign different values? Could `MAYBE_NULL` result from merging paths that cannot actually co-occur?
4. **Check calls:** can the value change via aliases, fields, callbacks, or unmodeled libraries?
5. **Check the analysis type:** does the rule actually track the CFG, refine branch conditions, distinguish call contexts, and handle exceptions?
6. **Check scan scope:** are source/bytecode, classpath, JDK version, rule profile, scanned modules, and CI status accurate?
7. **Verify then fix:** use a test for the failing input, fix the guard or API contract; if it is a false positive, document clear evidence before suppressing.

**False positives** can come from an overly broad model (merging values that cannot reach the use or losing path correlations). **False negatives** can come from an unsound model, unhandled aliases, missed calls, ignored exception branches, or unscanned code.

A report of **0 warnings** does not prove the Java program is bug-free. One must confirm that the job actually completed, rules were enabled, scan scope was sufficient, and results were not filtered or hidden by a baseline.

## 16. Self-Check Exercises

### Exercise A — Assignment Order and Division

```java
static int a() {
    int d = 0;
    d = 4;
    return 20 / d;
}

static int b() {
    int d = 4;
    d = 0;
    return 20 / d;
}
```

**Question:** What does a flow-sensitive analysis infer about `d` at the two divisions? Why does aggregating `{0,4}` fail to distinguish the two methods well?

**Answer:** For `a`, `d = 4` at the division and the result is `5`. For `b`, `d = 0` at the division so it throws `ArithmeticException`. An order-insensitive domain may store `{0,4}` for both and fail to recognize the difference.

### Exercise B — CFG Join Point

```java
static int c(boolean flag) {
    int x = 9;
    if (flag) {
        x = 2;
    }
    return x;
}
```

**Question:** Which definitions of `x` can reach `return`? What set does the return value belong to?

**Answer:** The `flag=false` path keeps `x=9`; the `flag=true` path overwrites with `x=2`. Both definitions can reach `return` along different paths, so the value belongs to **`{2,9}`**.

### Exercise C — Flow-Sensitive but Not Yet Path-Sensitive

```java
static boolean d(boolean flag) {
    int left;
    int right;
    if (flag) {
        left = 1;
        right = 0;
    } else {
        left = 0;
        right = 1;
    }
    return left == 1 && right == 1;
}
```

**Question:** What spurious possibility does merging per-variable value sets at `return` create? Which set of pairs must a correlation-preserving analysis keep?

**Answer:** If stored separately, `left ∈ {0,1}`, `right ∈ {0,1}`; the spurious combination `(1,1)` may appear. A relational state keeps only **`(1,0)` and `(0,1)`**, so the return value is definitely `false`.

### Exercise D — Calls Mutating the Heap

```java
final class Cell {
    String text;
}

static int e(Cell a, Cell b) {
    a.text = "ok";
    b.text = null;
    return a.text.length();
}
```

**Question:** Is assignment order alone enough to prove `a.text` is non-null at `length()`?

**Answer:** **No**. If `a == b`, the assignment `b.text = null` also mutates `a.text`, causing an NPE. If they are two distinct objects, `a.text` remains `"ok"`. Alias/points-to analysis must be combined with flow sensitivity.

### Exercise E — Taint Before and After Reassignment

```java
String sql = userInput;
sql = "SELECT id FROM accounts";
statement.executeQuery(sql);
```

**Question:** Is there a data flow from `userInput` to the argument of `executeQuery` in this snippet? What if the two assignments are reversed?

**Answer:** No—after reassignment with a constant, the sink argument no longer depends on `userInput`. If the order is reversed and `sql = userInput` occurs last, untrusted input can reach the sink. This conclusion only considers the specific data-flow path and does not prove the entire system is free of vulnerabilities.

### Exercise F — Loops

```java
static int f(int[] values) {
    int x = 0;
    for (int value : values) {
        x = value;
    }
    return x;
}
```

**Question:** If `values` is an empty array or has one element, what results can occur? Why must the solver consider the zero-iteration path?

**Answer:** An empty array returns `0`; a single-element array returns that element. For any length, the result is `0` if empty, or the last element if non-empty. The exit path before the first iteration still reaches `return`, so `x` cannot be assumed to always be assigned in the loop body.

### Exercise G — Choosing Sensitivity Dimensions

A project has two callers invoking `parse(String)`. The first caller always passes a non-null value; the second caller may pass null. Inside `parse`, there are multiple reassignments and guards.

**Question:** Which sensitivity dimension is needed to (a) distinguish state before/after assignment, (b) distinguish the inputs of the two callers, and (c) preserve correlated conditions after branches?

**Answer:** (a) **flow sensitivity**, (b) **context sensitivity**, (c) **path sensitivity** or an appropriate relational domain. These dimensions support each other but do not replace one another.

## 17. Key Takeaways

- **Flow sensitivity** distinguishes state **at each point in control flow**, recognizing that a later assignment can overwrite an older value before a use.
- **Flow-insensitive** analysis typically stores aggregated information by scope, which can be cheaper but tends to retain values that cannot reach the location under inspection.
- On a **CFG**, `IN[B]` joins information from predecessors and `OUT[B]` is computed via a **transfer function**; loops require iteration to a **fixed point**.
- **Flow-sensitive does not mean path-sensitive**: tracking state at different points does not automatically preserve correlations across branches or between variables.
- **Aliases/heap, side effects, call graph, exceptions, and concurrency** still govern the correctness of Java analysis, even when it is already flow-sensitive.
- In **nullness, taint, typestate, and division by zero**, the order of assignments and checks can decide whether a warning is grounded.
- When reading results in **IDE, build, and CI**, always ask for the **state at the exact statement**, the paths that can reach it, the rule's assumptions, and the analysis scope; **having no warnings** does not mean absence of bugs has been proved.
