# Reaching Definitions

In Java static analysis, a variable may be assigned values in several places and read on another line. To understand where that read gets its value from, a tool must track **which assignments can pass their values to the read point without being overwritten by another assignment**. This problem is called **reaching definitions**.

It is a fundamental **data-flow analysis**, typically operating on the **control-flow graph (CFG)** of source code or intermediate representation (IR)/bytecode. It helps build relationships between assignments and uses, supporting bug checking, optimization, warning comprehension, and more advanced analyses. In the module on static analysis of Java source code and bytecode, mastering reaching definitions helps distinguish a fact about **value provenance** from stronger conclusions about **actual values, safety, or API contracts**.

After this lesson, you will be able to:

- Identify **definitions** and **uses** of variables in Java code, including compound assignments like `x += 1`.
- Distinguish "**may reach**" from "**must reach**" and understand the meaning of **union** at branch join points.
- Construct a CFG, compute `GEN`, `KILL`, `IN`, `OUT` sets, and solve the problem by iterating to a fixed point.
- Build *use–definition* links and explain warnings/limitations involving loops, exceptions, object fields, aliases, or method calls.
- Relate reaching definitions to SSA, definite assignment, liveness, constant propagation, and security analysis without confusing their respective goals.

## 1. What Are Definition and Use?

A **definition** in this lesson is a **code location that creates or assigns a value to a variable**. A **use** is a place where the program reads that value to compute an expression, check a condition, pass an argument, or return. The term "definition" here refers to an *assignment at a program point*, not merely a variable declaration or class/method definition in Java.

```java
static int total(int price, boolean premium) {
    int fee = 10;            // d1: defines fee
    if (premium) {           // use of premium
        fee = 0;             // d2: redefines fee
    }
    return price + fee;      // use of price and fee
}
```

At the `return` line, `fee` can be produced by `d1` (regular customer) or `d2` (premium customer). What matters is that no other assignment to `fee` occurs between the respective definition and the `return` point on the path under consideration.

| Java expression | Classification for `x` | Explanation |
| --- | --- | --- |
| `int x = 3;` | Definition | Declaration with initialization; assigns a value to `x`. |
| `int x;` | Does not create a value for `x` yet | Local variable declaration only; no assignment yet. |
| `x = read();` | Definition | A new value for `x` is created after evaluating the right-hand side. |
| `print(x);` | Use | Reads the current value of `x`. |
| `if (x > 0) ...` | Use | Condition reads `x`. |
| `x += 2;` | Use **and** definition | Reads the old value, then assigns the new value. |
| `x++;` | Use **and** definition | Reads `x`, updates `x`; expression value depends on prefix/postfix form. |
| `int y = x;` | Use of `x`, definition of `y` | `y` receives the value read from `x`. |

Method parameters such as `price` and `premium` are typically modeled as **initial definitions at method entry** when tools need to track them. For object fields, array elements, or memory locations, definitions are more complex because the analyzer must know which access expressions can refer to the same location. The first part of this lesson tracks **simple local variables** to make the core algorithm clear.

## 2. When Does a Definition "Reach" a Point?

Given a definition `d` of variable `x` and a program point `p`, we say **`d` reaches `p`** if **there exists at least one possible path in the CFG** from immediately after `d` to `p` without passing through another definition that overwrites `x` itself.

This condition has three parts:

1. Definition `d` must be executed on the path under consideration.
2. That path leads to point `p` along possible control edges.
3. Along the segment from `d` to `p`, no other assignment to the same value location `x` **overwrites** that definition.

Example without branches:

```java
int level = 1;        // d1
level = 2;            // d2: overwrites d1
System.out.println(level); // u1
```

At `u1`, only `d2` can reach; `d1` is **killed** by `d2`. In this example, the result is easy to see by eye. With conditionals and loops, multiple definitions can coexist as **alternative sources** at the same point.

### "May Reach" Does Not Mean All Are Used Together

```java
int count = 1;        // d1
if (urgent) {
    count = 9;        // d2
}
use(count);            // u1
```

At `u1`, the reaching definitions set is `{d1, d2}`: when `urgent == false`, `d1` is used; when `urgent == true`, `d2` is used. **No single execution uses both values of `count` simultaneously at the same read.** The result set lists all **possible definitions** across paths; it does not tell how often a definition occurs nor fully specify numeric values.

When interpreting a CFG conservatively, the result set may also include definitions on paths that a basic analysis **lacks enough information to rule out**, even if actual conditions are correlated. That is a source of precision loss (*over-approximation*) in static analysis.

## 3. Running Example: Computing Reaching Definitions on a CFG

Consider an illustrative surcharge method:

```java
static int shippingFee(boolean vip, boolean weekend) {
    int fee = 20;              // d1
    if (vip) {
        fee = 0;               // d2
    }
    if (weekend) {
        fee = fee + 5;         // d3: RHS reads fee before assignment
    }
    return fee;                // u2
}
```

Two questions to solve are: **(a)** When evaluating the right-hand side of `fee = fee + 5`, which definitions can `fee` come from? **(b)** At `return fee`, where can the value come from?

### 3.1. Dividing into Basic Blocks

A simplified CFG representation:

```text
B0: fee = 20             // d1
    goto B1

B1: if (vip) goto B2 else B3

B2: fee = 0              // d2
    goto B3

B3: if (weekend) goto B4 else B5

B4: fee = fee + 5        // use u1 on RHS, then definition d3
    goto B5

B5: return fee           // use u2
```

```mermaid
flowchart TD
    B0["B0: fee = 20 (d1)"] --> B1{"B1: vip?"}
    B1 -->|Yes| B2["B2: fee = 0 (d2)"]
    B1 -->|No| B3{"B3: weekend?"}
    B2 --> B3
    B3 -->|Yes| B4["B4: fee = fee + 5 (u1, d3)"]
    B3 -->|No| B5["B5: return fee (u2)"]
    B4 --> B5
```

Nodes `B0`–`B5` are **basic blocks**: groups of operations with sequential control flow, ending with a branch or transfer to the next block. `B3` and `B5` are **join points** of paths.

### 3.2. Defining Reaching Definitions Sets

Here, the **universe of definitions** for variable `fee` is `D = {d1, d2, d3}`. For each block `B`:

- `IN[B]`: definitions that can reach **immediately before** entering block `B`.
- `OUT[B]`: definitions that can reach **immediately after** leaving block `B`.
- `GEN[B]`: definitions created inside `B` that **remain valid at the end of the block** (not overwritten by a later assignment in the same block).
- `KILL[B]`: other definitions of the **same variable location** overwritten by assignments in `B` as control passes through the block.

For blocks with at most one assignment to `fee`, the illustrative `GEN/KILL` sets are:

| Block | `GEN` | `KILL` | Meaning |
| --- | --- | --- | --- |
| `B0` (`d1`) | `{d1}` | `{d2, d3}` | After the assignment in B0, the current source of `fee` is `d1`. |
| `B1` | `∅` | `∅` | Only tests `vip`, does not assign `fee`. |
| `B2` (`d2`) | `{d2}` | `{d1, d3}` | If B2 executes, `fee = 0` replaces the old definition. |
| `B3` | `∅` | `∅` | Only tests `weekend`. |
| `B4` (`d3`) | `{d3}` | `{d1, d2}` | After B4, `fee` holds the value computed and assigned at `d3`. |
| `B5` | `∅` | `∅` | Only reads and returns `fee`. |

`KILL[B0]` includes definitions **appearing later in source text** because this set is built over the entire universe `D`: it merely states that if another definition of `fee` is in the incoming set, the assignment in `B0` eliminates it. This does not imply `d2` or `d3` ran before `d1` in this loop-free example.

### 3.3. Data-Flow Equations

Reaching definitions is a **forward data-flow** and **may-analysis** problem (collecting all sources that *can* occur). In its basic form, the equations are:

```text
IN[B]  = UNION(OUT[P]) for every predecessor P of B
OUT[B] = GEN[B] UNION (IN[B] - KILL[B])
```

Written in set notation:

\[
\operatorname{IN}[B] = \bigcup_{P \in \operatorname{Pred}(B)} \operatorname{OUT}[P]
\]

\[
\operatorname{OUT}[B] = \operatorname{GEN}[B] \cup (\operatorname{IN}[B] \setminus \operatorname{KILL}[B])
\]

The input at method entry is initialized to `∅` for the three local definitions `d1`, `d2`, `d3` because no assignment to `fee` has occurred yet. If the problem also tracks parameters or initial environment definitions, those sources need separate modeling.

**Why union (`∪`) instead of intersection (`∩`)?** It takes only **one** path bringing a definition to a use point for that definition to belong to the may-analysis result set. Using intersection to preserve facts holding on **all** paths is a different class of problem.

### 3.4. Computing Each Block by Hand

Applying the equations to the CFG above:

| Block | `IN` | `OUT` | Interpretation |
| --- | --- | --- | --- |
| `B0` | `∅` | `{d1}` | Initializes `fee = 20`. |
| `B1` | `{d1}` | `{d1}` | Condition `vip` does not change `fee`. |
| `B2` | `{d1}` | `{d2}` | VIP branch overwrites `d1`. |
| `B3` | `{d1, d2}` | `{d1, d2}` | Has a path skipping B2 and a path through B2. |
| `B4` | `{d1, d2}` | `{d3}` | RHS reads old source; after assignment only `d3` remains. |
| `B5` | `{d1, d2, d3}` | `{d1, d2, d3}` | Paths can skip both `if`s, take VIP only, or take the weekend branch. |

Therefore, the answers are:

- At **use `u1`**, the RHS of `fee = fee + 5`: reaching definitions set `{d1, d2}`.
- At **use `u2`**, `return fee`: reaching definitions set `{d1, d2, d3}`.

In particular, **reading the RHS happens before assignment `d3` creates the new value**. If we treated the entire statement `fee = fee + 5` as a single definition and applied `KILL` before the read point, we would wrongly conclude that `u1` uses `d3` from the same execution. When computing statement-level results, preserve the exact order **read → compute → assign**.

### 3.5. Comparing with Concrete Executions

| `vip` | `weekend` | Definition supplying value to `return fee` | Return result |
| --- | --- | --- | --- |
| `false` | `false` | `d1` | `20` |
| `true` | `false` | `d2` | `0` |
| `false` | `true` | `d3` (computed from `d1`) | `25` |
| `true` | `true` | `d3` (computed from `d2`) | `5` |

The set `{d1, d2, d3}` describes the **final definition sources that can reach `return`** across all runs; it does not represent the values `{0, 5, 20, 25}` and does not encode correlations between conditions. Predicting concrete values requires adding condition info, operations, and value domains (e.g., constant propagation or interval analysis).

## 4. From Definition Sets to Use–Def Links

From reaching definitions results, a tool can build **use–def chains**: at each read of a variable, list the definitions that can supply a value to that read. Conversely, **def–use chains** list the reads that a definition can reach without being overwritten.

In the `shippingFee` example:

```text
d1: fee = 20 ----------\
                       +--> u1: RHS of fee = fee + 5
d2: fee = 0  ----------/

d1 -------------------\
d2 --------------------+--> u2: return fee
d3: fee = fee + 5 ----/
```

The link from `d1` or `d2` to `u1` is not a direct CFG edge; it is a **data source–target relationship** derived by traversing the CFG. Likewise, in `fee = fee + 5`, `d3` does not link back to `u1` of **that same execution**.

These links are useful to:

1. **Investigate warnings:** trace a value backward from a division, method call, or API use to locate relevant assignments.
2. **Find unused assignments:** if a definition cannot reach any read before being overwritten, it may be a *dead store* worth reviewing.
3. **Prepare value analyses:** constant propagation, security taint propagation, nullability analysis, or value intervals rely on source locations and transformations.
4. **Support code understanding and optimization:** construct dependence graphs between definitions and uses, supplying facts for program transformations.

### Dead Store Example and Safety Conditions When Fixing

```java
int retry = 1; // d1
retry = 3;     // d2
submit(retry); // use only receives d2
```

`d1` cannot reach the `submit` call; the first assignment is a *dead store* candidate. However, do not automatically delete every overwritten assignment when the **RHS expression has side effects**:

```java
int retry = readAndRecord(); // Assigned value is overwritten, but call may have effects.
retry = 3;
submit(retry);
```

The return value of `readAndRecord()` may go unused, yet the call itself may write logs, perform I/O, mutate state, or throw exceptions. Reaching definitions on variable `retry` is **not sufficient** to conclude the whole statement can be deleted safely.

## 5. Why Must Loops Iterate to a Fixed Point?

In an acyclic CFG, we can typically propagate state in topological order. **Loops** create back edges to previously visited blocks; information about a definition in the loop body can flow back to the loop header and affect subsequent iterations.

```java
static int sum(int[] values) {
    int total = 0;               // d1
    int i = 0;
    while (i < values.length) {
        total = total + values[i]; // d2: reads total then reassigns
        i++;
    }
    return total;                // u2
}
```

`d2` is just **one textual definition site**, even though the statement can execute many times. On the RHS `total + values[i]`, the first iteration reads the value from `d1`; subsequent iterations can read the value from the **previous iteration's execution of `d2`**. Thus, after accounting for the back edge, the set of definitions reaching the start of the loop body is `{d1, d2}`. At `return total`, if the loop executes zero times, the value comes from `d1`; if it executes at least once, the last definition is `d2`.

```mermaid
flowchart TD
    A["Initialize total = 0 (d1)"] --> B{"i < values.length?"}
    B -->|Yes| C["total = total + values[i] (d2)"]
    C --> D["i++"]
    D --> B
    B -->|No| E["return total (u2)"]
```

A typical **worklist** algorithm:

```text
For every block B:
    IN[B]  = empty
    OUT[B] = empty

Add blocks to the worklist.

While worklist is not empty:
    pop block B:
    newIn  = union of OUT of predecessors of B
    newOut = GEN[B] union (newIn minus KILL[B])

    If B's state changed:
        save IN[B] = newIn, OUT[B] = newOut
        add successors of B to the worklist
```

In a real implementation, you must initialize and handle **boundary values at entry** separately, track changes to both `IN/OUT`, and handle unreachable points if needed; the snippet above is illustrative pseudocode. For standard reaching definitions, finite sets are built over all definition sites in the method, the merge operator is `∪`, and facts grow monotonically from `∅`. Therefore, iteration on a finite CFG reaches a **fixed point**.

### Illustrating State Propagation in a Loop

Tracking only `total`, successive initialization and updates yield:

| Stage | Set reaching `while` condition | Explanation |
| --- | --- | --- |
| Before considering back edge | `{d1}` | Path from initialization into condition. |
| After propagating back from loop body | `{d1, d2}` | Added path passing through assignment `d2` in the prior iteration. |
| Next iteration | `{d1, d2}` | No new definitions at other code locations; stabilized. |

**Note:** this example is at the code-location level, not simulating an infinite number of iterations. The analysis does not create `d2_1`, `d2_2`, ... for each runtime iteration. It needs a finite result for static checking.

## 6. How Reaching Definitions Differs from Other Analyses

Data-flow techniques can share the same CFG yet ask different questions, travel in different directions, and use different merge operators.

| Technique | Primary question | Typical direction / merge | Difference from reaching definitions |
| --- | --- | --- | --- |
| **Reaching definitions** | **Which** assignments can supply a value at point `p`? | Forward, **may**, union `∪` | Result is a set of **definition sites**. |
| **Definite assignment** | Has the variable definitely been assigned on **all** paths to the use? | Forward, typically **must** | Cares about certainty; the Java compiler checks local assignment before read. |
| **Liveness** | Can the current value be read later before being overwritten? | Backward, typically **may** | Cares about the future; does not trace incoming definition sources. |
| **Available expressions** | Has the expression been computed on all paths to `p` without its operands changing? | Forward, typically **must**, intersection `∩` | Tracks reusable expressions, not assignment sources. |
| **Constant propagation** | What constant value does the variable hold at `p` (if inferable)? | Forward, abstract value domain | Computes values, not just where definitions came from. |
| **Taint analysis** | Can untrusted data reach a sensitive sink? | Usually forward along data flow; model-dependent | Needs source labels/propagation rules and API models, not inferred from definition sets alone. |

### Example Distinguishing "May" and "Must"

```java
static int choose(boolean enabled) {
    int result;
    if (enabled) {
        result = 42; // d1
    }
    return result;     // Compile error: there is a path where result is unassigned.
}
```

Java rejects this method because there is a path to `return` where `result` has not been assigned. This check relates to the language's **definite assignment**. If we only build the reaching definitions set and find `{d1}`, we only know **there exists a path** to `return` with a definition; that **does not prove all paths** have a definition. That is why a *must* analysis cannot be replaced by the result of a *may* analysis.

### Relationship with SSA

In **Static Single Assignment (SSA)** form, each versioned variable name is assigned once. For the case:

```java
int n;
if (condition) {
    n = 10;
} else {
    n = 20;
}
use(n);
```

An SSA IR can conceptually represent it as:

```text
B_true:  n1 = 10; goto B_join
B_false: n2 = 20; goto B_join
B_join: n3 = φ(B_true: n1, B_false: n2)
        use(n3)
```

The `φ` (*phi*) join point picks the definition according to the predecessor edge. In non-SSA form, reaching definitions at `use(n)` contains both original assignments `{d1, d2}`. **SSA and reaching definitions are closely related**, but not synonymous: SSA is a value representation form, whereas reaching definitions is a data-flow analysis problem. An analyzer can perform reaching definitions without converting to SSA.

## 7. Limitations When Applied to Real-World Java

The equations above are accurate for our chosen **simple local-variable** model. Real-world Java has a heap, references, exceptions, and dynamic dispatch. When extending to these storage locations, the notion of "the same variable being overwritten" becomes harder.

### 7.1. Object Fields and Aliases

```java
static void update(Box first, Box second) {
    first.value = 10;  // w1: writes an object field
    second.value = 20; // w2: writes an object field
    System.out.println(first.value); // r1
}
```

If `first` and `second` reference the **same object**, `w2` overwrites the slot `r1` will read; if they reference different objects, `w2` does not overwrite the value from `w1` on `first`. Analysis based solely on *variable names* `first`/`second` cannot tell the two cases apart. Tools need **points-to/alias analysis**, heap modeling, and field read/write tracking to decide relationships among memory locations.

The same principle applies to `array[i]`, `array[j]`, collections, and fields updated through helpers. Without proving two access expressions denote distinct locations, a conservative analysis may have to retain multiple possibilities; the result can be less precise, yet avoids erroneously pruning buggy paths.

### 7.2. Method Calls

```java
static int sample(State state) {
    state.value = 1;
    modify(state);  // May modify state.value.
    return state.value;
}
```

To know which writes can reach `return state.value`, the analyzer must understand which fields `modify` can write, especially when it calls other methods, uses interfaces, or is overridden. An interprocedural analyzer may use a *function summary* describing modified memory regions, or make conservative assumptions for unknown calls. Simply ignoring the call because no assignment appears inside the same method can miss important definitions.

### 7.3. Exceptions and Exit Paths

```java
static int load(InputStream input) throws IOException {
    int code = 0;          // d1
    code = input.read();   // d2 if read() returns normally
    return code;           // use when read() completes normally
}
```

If `input.read()` throws `IOException`, that path exits the method instead of proceeding to `return`. Therefore, when analyzing a use after a call, you cannot arbitrarily assume the call always succeeds or all paths merge back. A CFG used for resource, nullability, or exception analysis must accurately represent the relevant exception edges.

### 7.4. Branches Dependent on Correlated Conditions

```java
int value = 0;       // d1
if (flag) {
    value = 7;       // d2
}
if (!flag) {
    inspect(value);  // Only path from d1 is feasible if flag does not change.
}
```

A basic condition-insensitive reaching-definitions analysis may propagate **both `d1` and `d2`** to the `inspect` call because it merges flow before `if (!flag)`. In actual execution with `flag` unchanged, entering `inspect` implies `flag == false`, so the `d2` branch did not run. **Path-sensitive** analysis can exclude this infeasible combination; in return, time/memory cost may increase.

This does not make the basic reaching definitions algorithm "wrong": it answers the question according to the chosen CFG and abstraction level, potentially reporting more possibilities than occur at runtime to stay conservative.

## 8. Reading Java Warnings with a Reaching-Definitions Mindset

Suppose an IDE or CI reports a potential `NullPointerException`:

```java
static int length(String input, boolean clear) {
    String text = input; // d1, possibly null per input contract
    if (clear) {
        text = null;     // d2
    }
    return text.length(); // u1
}
```

Reaching definitions at `u1` shows `text` can come from `{d1, d2}`. However, to warn about an NPE, the tool also needs **value semantics**:

- `d1` receives `input`: need to know whether the input is allowed to be `null`.
- `d2` assigns the constant `null`: the `clear == true` path leads to `u1` and definitely causes an NPE there.
- `text.length()` is a call on receiver `text`, requiring a non-null reference at the call site.

Thus, reaching definitions **supports tracing provenance**, but does not by itself state that a definition holds `null`, untrusted data, or `0`. Those conclusions require additional abstract value domains and corresponding transfer functions (nullability, taint, constant/interval, etc.).

One fix when `clear` means returning an empty string:

```java
static int length(String input, boolean clear) {
    String text = clear ? "" : input;
    return text == null ? 0 : text.length();
}
```

If the business contract requires rejecting null inputs or treating `clear` as an invalid state, handle it per contract instead of substituting a default value. A warning is an opportunity to clarify the method's contract, not a command to apply a single template fix.

### Applying in IDE, Build, and CI

| Context | Role of reaching definitions info | What to do when reading results |
| --- | --- | --- |
| **IDE** | Navigates from use location to relevant assignments; supports checking bugs while editing. | Open the path and confirm which condition triggers the warning. |
| **Build** | Source or bytecode analyzers can run intraprocedural data flow. | Ensure tool and classpath match the compiled code. |
| **CI / review** | Finds new issues along data paths, even when the assignment is far from the use. | Prioritize bugs with clear paths, contracts, and impact; document reasons if suppressed. |

Not every tool exposes `IN/OUT` sets or implements reaching definitions with the exact algorithm in this lesson. Some use SSA, symbolic execution, abstract interpretation, or specialized engines. Running `mvn verify`/`gradlew check` only executes steps configured in the build; to get data-flow warnings, enable supporting analyzers and supply the required source/bytecode and dependencies.

## 9. Practice: Building Sets and Explaining Results

### Exercise 1. Two Branches Writing the Same Variable

```java
static int choose(boolean test) {
    int x = 3;      // d1
    if (test) {
        x = 5;      // d2
    } else {
        x = 8;      // d3
    }
    return x;       // u1
}
```

**Question:** What is the reaching definitions set of `x` at `u1`? Does `d1` reach `u1`?

**Answer:** `{d2, d3}`. Every path entering `return` passes through **one** of the two assignments in the `if/else` branches, so `d1` is overwritten on every path to the use. This set does **not** contain `d1`, even though that definition appears at the start of the method.

### Exercise 2. Assignment That Both Reads and Writes

```java
int x = 2;  // d1
if (boost) {
    x = 10; // d2
}
x += 4;    // u1 then d3
print(x);  // u2
```

**Question:** Which definitions are the sources of `x` at `u1` and `u2`?

**Answer:** At `u1`, the set `{d1, d2}`. After `x += 4`—because the assignment always runs on paths to `u2`—the set at `u2` is only `{d3}`. `u1` must be evaluated **before** `d3` eliminates the old definitions.

### Exercise 3. Loop Edge

```java
int result = 1;     // d1
while (keepGoing()) {
    result = result * 2; // d2, both reads and assigns
}
consume(result);   // u2
```

**Question:** What are the reaching definitions sets at the RHS of `d2` and at `consume(result)`?

**Answer:** Both points have `{d1, d2}` under basic static analysis. At the RHS of `d2`, `d1` supplies the value for the first iteration, while `d2` from the previous iteration can supply the value for subsequent iterations. At `consume`, `d1` corresponds to zero loop iterations, and `d2` corresponds to the loop having executed. A definition at location `d2` can return to that same location via the **back edge**.

### Exercise 4. May Differs from Must

```java
int result;
if (enabled) {
    result = 1; // d1
}
System.out.println(result); // Java refuses to compile
```

**Question:** Why is saying "`d1` can reach the read point" insufficient to accept the program?

**Answer:** Because there is a path `enabled == false` that never assigns `result`. Reaching definitions (may-analysis) only requires **one** path to have a definition. Java definite assignment requires assignment to be guaranteed on **every** path to the read point.

### Exercise 5. Aliasing Changes How Writes Are Interpreted

```java
static int value(Box a, Box b) {
    a.value = 4; // w1
    b.value = 6; // w2
    return a.value;
}
```

**Question:** At `return`, is `a.value` guaranteed to have been produced by `w1`?

**Answer:** No. If `a` and `b` are the same object, `w2` overwrites the field `return` reads; if they are different objects, `w1` remains in effect. Alias/points-to analysis or a contract regarding reference distinctness is needed to conclude accurately.

## 10. Summary of Core Concepts

1. **Reaching definitions answers "which assignments *can* supply a value to a use?"** It does not itself compute concrete values or confirm security bugs.
2. Each assignment creates a definition; reads are uses; compound operators like `+=` and `++` create **both a use and a definition**.
3. On a basic CFG: `IN[B]` unions `OUT` of predecessors; `OUT[B] = GEN[B] ∪ (IN[B] − KILL[B])`. This is a **forward, may, set-union** analysis.
4. An assignment kills earlier definitions of the same variable along paths passing through it; join points retain sources that can arrive from different branches.
5. Loops require propagating data to a **fixed point**; the same definition site may execute many times dynamically, yet is represented by a single element in the set.
6. The results form the basis for use–def/def–use and many other analyses; **definite assignment, liveness, SSA, constant propagation, and taint** each retain their own goals.
7. For real-world Java, **aliases, the heap, library calls, exception paths, and branch feasibility** must be considered. A conservative result may include sources that do not occur on a specific runtime path.

**Conclusion:** When reading a static analysis warning, find where the variable is assigned, which paths bring that assignment to the read, and where it can be overwritten. Reaching definitions provides a precise framework for tracing **definition provenance**; combined with types, API contracts, and abstract analysis domains, it yields actionable conclusions about Java bugs and security risks.
