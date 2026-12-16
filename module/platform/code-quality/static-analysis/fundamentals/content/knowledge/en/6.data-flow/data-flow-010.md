# IN, OUT States, and Statement Transfer Functions

Static analysis does not need to run a program on every dataset to know what values a variable **can** hold, which use an assignment **can** reach, or whether a call **risks** receiving `null`. Instead of simulating individual runs, the tool stores summary facts at program points and **propagates information across statements and control edges**.

Three core concepts of this approach are **`IN`**, **`OUT`**, and **transfer functions**. They form the foundation of many **data-flow analyses**, from reaching definitions and liveness to nullability inference, constant propagation, resource tracking, and more complex security analyses.

This lesson belongs to the **Data Flow** chapter of the module on static analysis of Java source code and bytecode. The goal is to understand *how information is computed and propagated*, why algorithms must merge branches or iterate to a fixed point, and which assumptions to check when reading warnings in an IDE, build, or CI.

After this lesson, you will be able to:

1. Distinguish an **abstract state** from runtime program values, and accurately read `IN`/`OUT` at both statement and basic-block levels.
2. Write and apply `OUT = F(IN)` for forward analysis, or `IN = F(OUT)` for backward analysis.
3. Understand the role of **join/meet**, boundary information, `GEN/KILL`, and **fixed points**.
4. Hand-compute a Java example with branches, null checks, and loops.
5. Recognize limitations in modeling exceptions, method calls, heap memory, and hard-to-determine paths.

## 1. `IN` and `OUT` Are States on Either Side of a Code Point

Consider the Java snippet:

```java
int quantity = 1;
quantity = quantity + 2;
System.out.println(quantity);
```

At `quantity = quantity + 2`, we need to know what `quantity` equals **before** reading the right-hand side, and what the state looks like **after** the assignment. That is the intuition behind `IN` and `OUT`.

| Term | Location | Meaning |
| --- | --- | --- |
| `IN[s]` | Immediately **before** statement `s` | Abstract information the analysis has upon entering the statement. |
| `OUT[s]` | Immediately **after** statement `s` | Abstract information after applying the statement's effect. |
| `IN[B]` | Start of **basic block** `B` | Information gathered from paths that can enter the block. |
| `OUT[B]` | End of block `B` | Information after processing the block's statements. |

`IN` and `OUT` are **not** input arguments or return values of a Java method. They are sets of facts attached by the *analyzer* to locations in the program representation.

```text
        IN[s]
          |
          v
    [ statement s ]
          |
       F_s(...)
          |
          v
        OUT[s]
```

**State** here means an **abstract state**. On the same code, each problem stores a different kind of information:

| Problem | Example content in state |
| --- | --- |
| Reaching definitions | Set `{d1, d3}` of assignment sites that can reach. |
| Nullability | `reference = NULL`, `NON_NULL`, or `MAYBE_NULL`. |
| Constant propagation | `count = Const(3)` or `count = Unknown`. |
| Liveness | Set of variables whose current values may be read in the future. |
| Resource analysis | Resource in state `OPEN`, `CLOSED`, `MAYBE_OPEN` depending on model. |
| Taint analysis | Whether data may carry an untrusted-source label or which sanitization it passed through. |

Therefore, saying "`OUT[B]` contains `x`" only makes sense once you know the **abstract domain** the analysis uses: live-variable sets, definition sets, or potentially tainted value sets all mean different things.

## 2. Transfer Functions Describe Statement Effects

For **forward analysis**, the transfer function of statement `s` is denoted `F_s`:

\[
\operatorname{OUT}[s] = F_s(\operatorname{IN}[s]).
\]

This is a function over **abstract states**, not necessarily a real Java value computation. Tools define `F_s` differently depending on the question they aim to answer.

### 2.1. Example with Constant State

Suppose the state tracks inferred integer constants:

```java
int x = 5;       // s1
int y = x + 2;   // s2
x = y * 3;      // s3
```

Assuming sequential execution and no other assignments:

| Statement | Relevant `IN` | `F_s` performed | Relevant `OUT` |
| --- | --- | --- | --- |
| `s1: x = 5` | `x` unassigned | Assign `x := Const(5)` | `x = 5` |
| `s2: y = x + 2` | `x = 5` | Evaluate expression using `x`'s info, assign to `y` | `x = 5, y = 7` |
| `s3: x = y * 3` | `x = 5, y = 7` | Compute `y * 3`, replace abstract value of `x` | `x = 21, y = 7` |

There is no mysterious computation: each `F_s` **reads the old state**, applies a rule for the statement, and **produces a new state**. In real Java, results must respect type semantics (32-bit `int`, overflow, casts, exceptions, evaluation order). An analysis can only conclude `Const(v)` if assumptions are strong enough; for unknown inputs, it usually records `Unknown`.

### 2.2. Example with Nullability

A simple nullability domain can represent a reference with:

| Abstract value | Meaning |
| --- | --- |
| `NULL` | Definitely `null` on the path under consideration. |
| `NON_NULL` | Definitely non-`null`. |
| `MAYBE_NULL` | May be `null`, may be non-`null`, or insufficient info. |
| `⊥` (*bottom*) | Unreachable state; used in domain models that include this element. |

Example:

```java
String label = input;   // input may be null
label = "anonymous";  // label is definitely non-null after assignment
```

In the chosen domain, the first statement sets `label := MAYBE_NULL`; the second sets `label := NON_NULL`. **There is no need to know** `input`'s actual string to infer that the reference after the second assignment is non-null.

### 2.3. Transfer Function Table for Statement Constructs

| Java construct | Possible transfer rule | What to watch out for |
| --- | --- | --- |
| `x = 7;` | Replace `x`'s fact with `Const(7)`. | Analysis domain must support constants and the corresponding type. |
| `x = y;` | Copy `y`'s abstract fact to `x`. | For mutable references, both variables can alias the same object. |
| `x = x + 1;` | **Read** old state of `x`, compute, then **write** new state. | Especially critical in reaching definitions and liveness. |
| `x = null;` | In nullability: set `x := NULL`. | Does not directly affect the state of unrelated variables. |
| `if (x != null)` | Refine `x` differently on **two control edges**. | A single post-`if` transfer can lose precision. |
| `invoke foo(...)` | Apply call contract or summary, potentially updating memory. | Without knowing the method body, do not assume it is harmless. |
| `return`, `throw` | Transfer control to exit node or appropriate handler. | No normal sequential fallthrough edge like ordinary statements. |

**Note on naming:** `F_s` is also called a *transfer operator* or *transfer rule*. "State" need not be a map `variable name → value`; some algorithms store bitsets, others store numeric intervals, resource states, or complex relational constraints among variables.

## 3. From Statements to Basic Blocks and CFGs

A **basic block** is a sequence of operations with a single entry point, executing sequentially to the end of the block with no mid-block branching. In an IR, a block can contain many smaller instructions per Java statement. A **CFG** connects blocks with edges representing possible control transfers.

Given block `B` containing three statements `s1`, `s2`, `s3`:

```text
IN[B] -> s1 -> s2 -> s3 -> OUT[B]
```

Forward analysis applies functions in execution order:

\[
F_B = F_{s3} \circ F_{s2} \circ F_{s1}, \qquad
\operatorname{OUT}[B] = F_B(\operatorname{IN}[B]).
\]

This means `F_s1` is applied **first**, then `F_s2`, and finally `F_s3`. Function composition notation can be confusing if read left-to-right, so it can be written step-by-step:

```text
state = IN[B]
state = F_s1(state)
state = F_s2(state)
state = F_s3(state)
OUT[B] = state
```

If a block has multiple outgoing edges due to a condition, the pre-condition state may need to be **refined per edge**. For some classical analyses, all outgoing edges receive the same `OUT[B]`; for branch-sensitive nullness analysis, we use `OUT[B → successor]` or a condition-filtering function per edge.

### 3.1. Merging States Where Multiple Paths Converge

At the start of a block `B` with multiple predecessors, forward analysis must combine information from each predecessor. The general formula is:

\[
\operatorname{IN}[B] = \bigsqcup_{P\in\operatorname{Pred}(B)}
\operatorname{OUT}[P].
\]

The symbol `⊔` (join) represents **merging in the abstract domain**, not always ordinary set union. For possibility-set analyses (*may analysis*), join is typically union `∪`. For domains with different orderings, join is defined by the semantics and ordering relation of that specific domain.

Example for nullability:

```text
NULL     ⊔ NON_NULL  = MAYBE_NULL
NON_NULL ⊔ NON_NULL  = NON_NULL
NULL     ⊔ NULL      = NULL
⊥        ⊔ NON_NULL  = NON_NULL
```

That means: if one incoming path carries `NULL` and another carries `NON_NULL`, after merging branches the analysis must retain **both** possibilities. Keeping only `NON_NULL` risks missing an NPE; keeping only `NULL` can generate warnings that do not reflect the other paths.

### 3.2. Boundary Information at Method Entry

You cannot compute `IN[entry]` by joining predecessors if the entry block **has no predecessors**. The analysis must supply a **boundary condition**: e.g., `input` may be null, parameters have unknown values, resources are unopened, or parameter definitions already exist at entry.

Distinguish:

- **`⊥`:** unreachable state in some domains; often used to initialize unexplored CFG regions.
- **`Unknown`/`MAYBE_NULL`/`⊤`:** reachable point with coarse information; does not mean unreachable.
- **Boundary value:** assumption provided at entry, possibly incorporating `@NonNull` contracts, parameter values, or external state.

Initializing every variable to "definitely non-null" merely to get fewer warnings is **wrong** when the actual contract allows `null`. Conversely, treating every `String` parameter as definitely `null` is also wrong. Inputs must follow supported types and contracts.

## 4. Two-Branch Java Example: Computing `IN`, `OUT`, and Conditional Refinement

Consider the Java 11+ function below:

```java
static int displayLength(String input, boolean fallback) {
    String text = input;          // s1
    if (fallback) {
        text = "anonymous";       // s2
    }
    if (text == null) {           // s3
        return 0;
    }
    return text.length();         // s4
}
```

Assume **no contract** guarantees `input` is non-null. We use the `NULL`, `NON_NULL`, `MAYBE_NULL` domain and track only `text`'s nullability state. Initially, `input = MAYBE_NULL`.

### 4.1. Building the CFG

```text
B0: text = input                // s1
    if (fallback) goto B1 else B2

B1: text = "anonymous"         // s2
    goto B2

B2: if (text == null) goto B3 else B4  // s3

B3: return 0

B4: return text.length()       // s4
```

```mermaid
flowchart TD
    B0["B0: text = input"] --> C{"fallback?"}
    C -->|True| B1["B1: text = anonymous"]
    C -->|False| B2{"B2: text == null?"}
    B1 --> B2
    B2 -->|True| B3["B3: return 0"]
    B2 -->|False| B4["B4: text.length()"]
```

### 4.2. Computing States Across Blocks

Before `s1`, `text` is uninitialized, so it has no useful nullability state yet; `s1` creates `text`'s state from `input`. Key steps:

| Point | State of `text` | Reason |
| --- | --- | --- |
| After `B0` | `MAYBE_NULL` | `s1` copies `input`'s state. |
| `IN[B1]` | `MAYBE_NULL` | The `fallback == true` branch does not alter `text` before `B1`. |
| `OUT[B1]` | `NON_NULL` | `s2` assigns a non-null string literal. |
| `IN[B2]` | `MAYBE_NULL` | Merges branch skipping `B1` (`MAYBE_NULL`) and branch through `B1` (`NON_NULL`). |
| Edge `B2 → B3` | `NULL` | Path where `text == null` is true. |
| Edge `B2 → B4` | `NON_NULL` | Path where `text == null` is false. |
| `IN[B4]` | `NON_NULL` | `B4` receives control only from the non-null edge. |

Notable point: **`IN[B2] = MAYBE_NULL` does not mean calling `text.length()` is unsafe**. The call is in `B4`, after the condition splits into two edges. Upon reaching `B4`, `text` is known to be `NON_NULL`, so this is not an NPE path due to null `text` in this model.

If an analyzer passes the same `OUT[B2] = MAYBE_NULL` to both outgoing edges without branch refinement, it can emit a false NPE warning at `B4`. A *path-sensitive* analyzer or one with at least **edge refinement** for `text == null` eliminates that warning.

### 4.3. Changing Code to See How `F_s` Affects Warnings

Now consider a modified version:

```java
static int unsafeDisplayLength(String input, boolean fallback) {
    String text = input;
    if (fallback) {
        text = null;        // F_s sets text := NULL, completely different from the literal earlier.
    }
    return text.length();  // Path reaches here with text == NULL.
}
```

`OUT` of the `fallback == true` branch is now `NULL`, while the `false` branch carries `MAYBE_NULL`. The joined state remains `MAYBE_NULL`, and **no null check guards** the final call. Thus, an NPE warning is justified. Changing a single assignment altered the transfer function and, consequently, the final verdict.

## 5. `GEN/KILL` Is a Specialized Form of Transfer Function

Not every analysis uses `GEN/KILL`, yet this pair of sets is widespread in classical analyses such as **reaching definitions**.

For simple local variables, `GEN[B]` are definitions created inside block `B` that remain effective at block exit. `KILL[B]` are other definitions of the same variables overwritten by assignments in `B`. The block transfer function is:

\[
\operatorname{OUT}[B] = \operatorname{GEN}[B] \cup
\left(\operatorname{IN}[B] \setminus \operatorname{KILL}[B]\right).
\]

In basic reaching definitions, the state is a **set of definition locations**, so predecessor merging uses `∪`:

\[
\operatorname{IN}[B] = \bigcup_{P\in\operatorname{Pred}(B)}\operatorname{OUT}[P].
\]

### 5.1. Hand-Computation Example

```java
static int selectLimit(boolean strict) {
    int limit = 4;      // d1
    if (strict) {
        limit = 2;      // d2
    }
    return limit;       // u1
}
```

Split into four blocks:

```text
B0: limit = 4  (d1) ---> B1: if (strict)
                               | True           | False
                               v                |
                          B2: limit = 2 (d2)    |
                               |                |
                               +------v---------+
                                   B3: return limit (u1)
```

Universe of definitions for `limit` is `D = {d1, d2}`:

| Block | `GEN` | `KILL` | `IN` | `OUT` |
| --- | --- | --- | --- | --- |
| `B0` | `{d1}` | `{d2}` | `∅` | `{d1}` |
| `B1` | `∅` | `∅` | `{d1}` | `{d1}` |
| `B2` | `{d2}` | `{d1}` | `{d1}` | `{d2}` |
| `B3` | `∅` | `∅` | `{d1, d2}` | `{d1, d2}` |

At `B3`, `IN` must contain `{d1, d2}`: if `strict` is false, `d1` reaches `return`; if true, `d2` reaches `return`. You **cannot** merely grab the state of whichever block happened to appear right above `return` in text. Line order does not substitute for the CFG.

Note: `KILL[B0] = {d2}` is defined over the **entire universe** of variable `limit`, even though `d2` sits on a later line. `KILL` simply means: if another definition for `limit` happens to be in the incoming state, this block's assignment eliminates it. It does not imply `d2` actually ran before `d1`.

### 5.2. Read First, Write After

```java
int count = 3;       // d1
count = count + 1;   // u1 on RHS, then d2 on LHS
System.out.println(count); // u2
```

At `u1`, the reaching definition is `{d1}`. After assignment `d2`, the state becomes `{d2}`, which reaches `u2`. If an engine applies `KILL` **before** processing the assignment's RHS and claims `u1` reads the new `d2`, the engine has mis-modeled evaluation order.

## 6. Backward Analysis: `IN` and `OUT` Still Denote Before/After Positions

Some questions require reasoning **from the future back to the past**. For example, liveness asks: "Can this variable's current value **still be read later** before being overwritten?". Liveness is typically a **backward analysis**.

**Common point of confusion:** in backward analysis, `IN[B]` is still the state **before** the block and `OUT[B]` is still the state **after** the block. Only the *direction of information flow* and which side feeds the transfer function swap roles.

For backward analysis:

\[
\operatorname{OUT}[B] = \bigsqcup_{S\in\operatorname{Succ}(B)}\operatorname{IN}[S],
\qquad
\operatorname{IN}[B] = F_B(\operatorname{OUT}[B]).
\]

For **liveness** over variable sets:

\[
\operatorname{IN}[B] = \operatorname{USE}[B] \cup
\left(\operatorname{OUT}[B] \setminus \operatorname{DEF}[B]\right).
\]

`USE[B]` consists of variables read before any definition of them within the block; `DEF[B]` consists of variables defined in the block in accordance with the analysis rules. This formula assumes `USE/DEF` are computed consistently, not merely every identifier occurring anywhere in the block.

### 6.1. Statement-by-Statement Backward Example

```java
int x = 10;      // s1
int y = x + 1;   // s2
consume(y);      // s3
```

Tracking only the two local variables `x` and `y`, and assuming no statement after `s3` uses them, start with `∅` live after `s3` and walk backward:

| Statement | `OUT[s]` (live after statement) | `IN[s]` (live before statement) | Reason |
| --- | --- | --- | --- |
| `s3: consume(y)` | `∅` | `{y}` | Call needs to read `y`. |
| `s2: y = x + 1` | `{y}` | `{x}` | Writing `y` kills old `y`; RHS reads `x`. |
| `s1: x = 10` | `{x}` | `∅` | Writing `x` creates a new value; old value is no longer needed. |

At `s2`, if you read forward state while applying a liveness formula in the wrong direction, you will misidentify which variables must be kept. **Problem orientation** dictates the equations, even though `IN/OUT` labels stay tied to program positions.

### 6.2. Quick Comparison Table

| Characteristic | Forward analysis | Backward analysis |
| --- | --- | --- |
| Propagation direction | From entry toward exit | From exit toward entry |
| Where merging occurs | `IN[B]` from predecessors' `OUT` | `OUT[B]` from successors' `IN` |
| Block transfer function | `OUT[B] = F_B(IN[B])` | `IN[B] = F_B(OUT[B])` |
| Examples | Reaching definitions, some nullability analyses, taint | Liveness, some required-data analyses |
| Statement traversal within a block | Execution order | Reverse order to compute facts needed before each statement |

In theoretical texts, **meet operator** may be used as a generic name for the combining operation at join points. Do not assume "meet" is always set intersection. Check the **abstract domain, ordering relation, and may/must formulation** before choosing `∪`, `∩`, or another operator.

## 7. Loops and Fixed Points: Why Multiple Passes Are Needed

A CFG with loops creates **back edges**. Information at the loop header comes both from initialization and from the previous iteration. A single sequential pass is usually not enough.

```java
static int countSteps(java.util.function.BooleanSupplier keepGoing) {
    int steps = 0;                 // d0
    while (keepGoing.getAsBoolean()) {
        steps = steps + 1;         // d1: both reads and assigns steps
    }
    return steps;
}
```

To illustrate **reaching definitions**, ignore unrelated variables and examine only `steps`'s two definition sites: `d0`, `d1`. Minimal CFG:

```mermaid
flowchart TD
    E["B0: steps = 0 (d0)"] --> H{"B1: keepGoing?"}
    H -->|True| L["B2: steps = steps + 1 (d1)"]
    L --> H
    H -->|False| X["B3: return steps"]
```

Applying `GEN/KILL`:

```text
B0: GEN={d0}, KILL={d1}  -> OUT[B0]={d0}
B1: GEN=∅,    KILL=∅     -> OUT[B1]=IN[B1]
B2: GEN={d1}, KILL={d0}  -> OUT[B2]={d1}
B3: GEN=∅,    KILL=∅     -> OUT[B3]=IN[B3]
```

At the start of `B1`, there are two predecessors: `B0` (first entry) and `B2` (back edge). Therefore:

\[
\operatorname{IN}[B1] = \operatorname{OUT}[B0]\cup\operatorname{OUT}[B2].
\]

| Propagation pass | `IN[B1]` | Interpretation |
| --- | --- | --- |
| Initially after computing `B0` | `{d0}` | Has not yet received result from back edge. |
| After computing `OUT[B2]` | `{d0, d1}` | Adds possibility that `steps` was assigned in the loop body. |
| Next pass until stable | `{d0, d1}` | No new definitions appear; fixed point reached. |

On the RHS of `steps = steps + 1`, `steps` can come from `d0` on the first iteration or from `d1` of the prior iteration. At `return`, `steps` can come from `d0` (loop ran 0 times) or `d1` (ran one or more times). The result is a **set of assignment sites**, not the iteration count or exact value of `steps`.

### 7.1. Worklist Pseudocode for Forward Analysis

```text
Initialize IN/OUT states of blocks according to analysis domain.
Set boundary values for entry.
Add blocks to process into worklist.

while worklist is not empty:
    B = pop a block
    newIN = join(OUT[predecessors])
    if B is entry: combine boundary conditions appropriately
    newOUT = F_B(newIN)

    if IN[B] or OUT[B] changed:
        save new state
        add affected successor blocks to worklist
```

When using edge-based transfer functions, `join` takes **states along each predecessor edge** rather than a single shared `OUT`. For backward analysis, worklist propagation direction and `IN/OUT` computations are flipped accordingly.

A problem over a **finite domain**, with **monotone** transfer functions and appropriate initialization/merging, can converge to a fixed point. For domains like numeric intervals with infinitely many values, the analyzer may need **widening** or other strategies to guarantee termination. Never claim every state iteration automatically terminates in finite time without examining the domain and algorithm.

### 7.2. Why Must Transfer Functions Be Monotone?

A function `F` is **monotone** if whenever the input abstract fact increases under the chosen ordering, the output does not move against that ordering:

\[
a \sqsubseteq b \Longrightarrow F(a) \sqsubseteq F(b).
\]

Here `⊑` is the **abstract domain** ordering, typically expressing coverage or precision of possible states. Monotonicity helps iterative algorithms converge to a stable fixed point; **it does not mean** results will never contain false positives. Precision still depends on the abstraction level and semantic program model.

## 8. Different Join Operators: May, Must, Constants, and Intervals

**There is no single fixed `join` for every analysis.** Identify the problem's question before applying a formula.

### 8.1. May and Must Problems

- **May analysis:** asks "can this **possibly** happen on at least one path?". For possibility sets, branch merging is usually `∪`. Reaching definitions and liveness are classic examples.
- **Must analysis:** asks "does this **definitely hold on every path** reaching here?". For definite-fact sets, combining is usually `∩`, with matching boundary and initialization conditions. Available expressions is one example.

For Java local variable **definite assignment**, if one branch assigns the variable and the other does not, reading the variable after the join point is disallowed; to permit reading, **every valid control path** must have assigned it.

```java
static int invalid(boolean enabled) {
    int value;
    if (enabled) {
        value = 10;
    }
    return value; // Java error: value might not have been initialized.
}
```

You cannot use the may-definition set `{value = 10}` to conclude `value` is definitely assigned at `return`.

### 8.2. Constant Propagation and Value Domains

A constant-propagation domain can use elements:

```text
⊥             : no execution state reaches this point yet
Const(v)       : definitely holds constant v
⊤ / Unknown    : cannot infer a single constant
```

When two branches merge:

```text
Const(5) ⊔ Const(5) = Const(5)
Const(5) ⊔ Const(7) = Unknown
⊥        ⊔ Const(5) = Const(5)
```

Example:

```java
int amount;
if (promo) {
    amount = 5;
} else {
    amount = 7;
}
consume(amount);
```

At `consume(amount)`, reaching definitions retains **two assignments**, whereas simplified constant propagation returns `Unknown` because there is no single constant. Using an **interval** domain, we can infer `amount ∈ [5, 7]`. This interval also includes `6` even though `6` never occurs in the example: that is a controlled approximation.

A **relational** problem among variables, such as `x < y`, may require an abstract domain richer than independent per-variable tracking. Inferential power is governed by **the domain and transfer functions**, not merely by having a CFG.

## 9. Applying to Java Warnings, Resources, and Security

### 9.1. Null Warnings and False Positives

```java
static int lengthOrZero(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

An analyzer that simply joins all paths into `MAYBE_NULL` before inspecting conditions might warn of an NPE at `.length()` even though the null branch returned. Avoiding that false positive requires modeling **branch conditions, outgoing edges, and non-continuing paths**.

Conversely:

```java
static int unsafe(String value, boolean reset) {
    if (value == null) {
        return 0;
    }
    if (reset) {
        value = null;
    }
    return value.length();
}
```

The transfer function at `value = null` resets `value` back to `NULL` on one path. A tool that merely checks whether `if (value == null)` appeared somewhere earlier will miss the `reset == true` case. Data flow must compute state **at the exact call site**.

### 9.2. Resources and Exception Edges

```java
static String readLine(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    String line = reader.readLine();
    reader.close();
    return line;
}
```

If `readLine()` throws `IOException`, control exits the method before `close()` executes. Resource analysis needs a state domain such as `OPEN/CLOSED`, transfer functions for `newBufferedReader` and `close`, and **exception edges** on calls.

```java
static String readLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

`try-with-resources` guarantees the close call via language semantics once the resource is successfully constructed, even when exceptions occur. An analysis cannot conclude a resource is properly released on all paths if its IR ignores exception paths or fails to understand cleanup mechanics.

### 9.3. Taint Analysis: State Crossing Multiple Locations

```java
String userId = request.getParameter("id");
String sql = "SELECT * FROM users WHERE id = '" + userId + "'";
statement.executeQuery(sql);
```

A taint analysis can model:

```text
IN at getParameter   : no label for userId yet
OUT after getParameter: userId = TAINTED
OUT after concat     : sql = TAINTED
IN at executeQuery   : sql = TAINTED
```

A SQL injection warning is well-founded when the tool knows the request data source, propagation rules across concatenation, and `Statement.executeQuery(String)` as a sensitive sink. Computing variable `IN/OUT` alone is **insufficient** without API, type, and security-contract information.

The standard fix for SQL parameter **values** is `PreparedStatement` and placeholders, e.g., `WHERE id = ?` paired with `setString(1, userId)`. Do not clear taint labels merely because a helper is named `sanitize` unless proven to handle the sink's context properly. Cross-method taint analysis also needs call summaries, framework models, and return-value tracking.

## 10. Limitations When Modeling Real-World Java State

The model "each local variable holds one abstract value" is an approachable starting point. A production analyzer must also account for:

| Issue | Impact on `F`, `IN/OUT`, and merging |
| --- | --- |
| **Aliases and heap** | `a.value` and `b.value` may refer to the same location if `a == b`; a write can alter state read elsewhere. |
| **Calls without visible body** | Functions can mutate mutable arguments, fields, or resources; need contracts/summaries or conservative models. |
| **Polymorphism, reflection, libraries** | Multiple or unknown call targets; a single exact `F` is not always possible. |
| **Exceptions** | A statement can direct control to multiple handlers/exits; each edge needs appropriate state. |
| **Short-circuit `&&`, `||`** | Right-hand side may not execute; corresponding edges must stay in CFG/IR. |
| **`finally`, resources** | Cleanup affects state even on `return` or `throw`. |
| **Loops and domain size** | Requires convergence algorithms, sometimes widening; tracking every exact value may be infeasible. |
| **Concurrency** | Threads can alter shared state; sequential analyses must state assumptions on interleaving and memory. |
| **JVM bytecode** | Operand stack, slot-based locals, jumps, and exception tables must translate into proper states/IR. |

Aliasing example:

```java
static void example(Box a, Box b) {
    a.value = 10;
    b.value = 20;
    System.out.println(a.value);
}
```

If `a` and `b` point to the same object, the final read is `20`; if distinct objects, `10`. `F_s` for `b.value = 20` cannot simply update "variable b" as an independent scalar; it needs a memory-location model and alias relations. A conservative tool may merge both possibilities when distinctness is unproven.

**Practice when reading warnings:** check which domain is active, where `IN/OUT` stand, which branches reach the flagged line, how assignment/call transfer functions behave, and whether library models are complete. That is how you assess whether a warning is a true bug, a false positive from coarse merging, or a false negative from missing data paths. Zero warnings **do not prove** program safety.

## 11. Deploying in IDE, Build, and CI

`IN/OUT` concepts are internal foundations of the analysis engine; tool users do not necessarily see them directly in the UI. Instead, reports typically show the warning location, assignment sequence, path from data source to failure point, or API contract notes.

| Where used | What to check | Value of understanding IN/OUT |
| --- | --- | --- |
| **IDE** | Warnings at calls, guarding branches, relevant assignments | Helps manually inspect state before the flagged line, avoiding one-line edits that ignore branches. |
| **Build** | Whether tool is configured and receives full source/classpath/bytecode | Missing type/call models can make data-flow results incomplete. |
| **CI** | Which rules block changes, what evidence supports new findings | Evaluate warnings with clear paths and contracts before failing builds or suppressing. |

Commands like `mvn verify` or `gradlew check` **do not automatically enable every form of data-flow analysis**. Plugins or check tasks must be wired into the lifecycle/task graph. Different tools may use SSA, symbolic execution, abstract interpretation, or specialized solvers, and not every tool exposes explicit `IN/OUT` sets.

For significant warnings, write a test to reproduce the suspect case (when feasible), fix the root cause, re-run the analyzer with the same config, and record clear reasoning if an exception must be accepted. The goal is ensuring behavior and contracts, not reducing warning counts at any cost.

## 12. Exercises with Answers

### Exercise 1. Pre- and Post-Assignment State

```java
int x = 3;    // s1
x = x + 2;   // s2
consume(x);  // s3
```

Assume constant propagation and no exceptions. **At `s2`, what are `IN` and `OUT` of `x`?**

**Answer:** `IN[s2]` is `Const(3)`; the RHS reads `3`, adds `2`, and `OUT[s2]` is `Const(5)`. At `s3`, the inferred value is `5`. Pre-assignment state must be used to evaluate the RHS.

### Exercise 2. Merging Two Control Paths

```java
String name;
if (useDefault) {
    name = "guest";
} else {
    name = input;
}
consume(name);
```

Given `input = MAYBE_NULL`. **What is the nullability `IN` state at `consume(name)`?**

**Answer:** The `useDefault` branch assigns `NON_NULL`, the other assigns `MAYBE_NULL`; joining gives `NON_NULL ⊔ MAYBE_NULL = MAYBE_NULL`. If `consume` requires a non-null argument, add checks or change the contract/flow; a warning may be justified.

### Exercise 3. `GEN/KILL` Equations

Given `D = {d1, d2}`, block `B` has `IN[B] = {d1, d2}`, `GEN[B] = {d2}`, `KILL[B] = {d1}`. **Compute `OUT[B]`.**

**Answer:** `OUT[B] = {d2} ∪ ({d1, d2} − {d1}) = {d2}`. `d1` is removed because the block overwrites the same variable; `d2` remains live at the end of the block.

### Exercise 4. Backward Analysis

```java
int a = 4;     // s1
int b = a * 2; // s2
print(b);      // s3
```

Track only `a` and `b`, assuming no uses after `s3`. **In liveness, what are `OUT[s2]` and `IN[s2]`?**

**Answer:** `OUT[s2] = {b}` because `s3` reads `b`; `IN[s2] = {a}` because `s2` uses `a` to compute and redefine `b`. Analysis runs backward, yet `IN` still refers to the pre-statement position.

### Exercise 5. Why Do Loops Require Iterative Algorithms?

```java
int n = 0;            // d0
while (more()) {
    n = n + 1;        // d1
}
return n;
```

**What are the reaching definitions sets of `n` at the start of the loop body and at `return n`?**

**Answer:** Accounting for the back edge, both points can receive `{d0, d1}`. `d0` supplies the value on the first iteration (and at `return` if the loop runs 0 times), while `d1` can supply the value on subsequent iterations (and at `return` if it ran). A single pass ignoring the back edge would miss `d1`.

### Exercise 6. Detecting Branch-Dependent Bugs

```java
static int score(String text, boolean erase) {
    if (text == null) {
        return 0;
    }
    if (erase) {
        text = null;
    }
    return text.length();
}
```

**What will a tool miss if it only checks whether a `text == null` branch ever existed?**

**Answer:** After the first branch, `text = NON_NULL`; on the `erase == true` path, the assignment's transfer function sets it to `NULL`. At the final line, the merged paths leave state `MAYBE_NULL`. There is a path throwing `NullPointerException`; detecting it requires computing `IN/OUT` across each assignment and branch.

## 13. Key Takeaways

1. `IN` is the state **before** and `OUT` is the state **after** a statement/block, regardless of whether analysis runs forward or backward.
2. Transfer function `F_s` describes a statement's **abstract effect** on state; a block transfer function composes the functions of its constituent statements.
3. Branch join points require merging in the **abstract domain**. `∪`, `∩`, nullability `join`, or constant `join` each serve distinct questions.
4. In **forward analysis**, `IN` receives information from predecessors and `OUT = F(IN)`. In **backward analysis**, `OUT` receives information from successors and `IN = F(OUT)`.
5. `GEN/KILL` is a specialized way to write transfer functions for certain set-based analyses, not a mandatory template for every analyzer.
6. Loops require **back edges and fixed points**; boundary conditions, monotonicity, finite domains, or widening control convergence.
7. Soundness and precision depend on **types, branches, calls, exceptions, aliases, and API models**, especially when detecting NPEs, resource leaks, or security data flows.

**Conclusion:** Understanding `IN`, `OUT`, and transfer functions turns a program into an information-flow process over the CFG: **where state comes from, how statements transform it, and what still holds after branches merge**. This is the core mindset for explaining Java static analysis warnings, recognizing tool limitations, and integrating quality checks into IDE, build, and CI on solid ground.
