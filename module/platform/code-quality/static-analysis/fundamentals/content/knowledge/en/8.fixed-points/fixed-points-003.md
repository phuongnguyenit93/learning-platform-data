# State Initialization and Boundary Conditions of an Analysis Problem

## Learning Objectives

After this lesson, you can:

- Distinguish **algorithmic solver initialization** from **program-semantics-dictated boundary conditions**.
- Choose proper initial values for **may** and **must** analyses, understanding the roles of `\bot` (*bottom*), `\top` (*top*), *join*, and *meet*.
- Formulate `IN`/`OUT` equations for *forward* and *backward* analyses on a control-flow graph (CFG).
- Compute by hand convergence to a **fixed point** using *reaching definitions*, *liveness*, and *definite assignment* examples in Java.
- Explain why wrong initialization, choosing the wrong boundary point, or omitting exception edges can produce false warnings or miss real issues.
- Relate initialization and boundary conditions to *abstract interpretation*, Java source/bytecode, and tooling in IDEs, builds, and CI.

This lesson belongs to the **Fixed Points** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module focuses on static analysis principles for Java source code and bytecode: from control flow, data flow, and abstract interpretation to bug detection, security risks, reading warnings, identifying false positives, and integrating checks into development workflows.

The core takeaway of this lesson is: **correct analysis equations can still yield inappropriate results if the starting state or entry/exit boundary constraints are set incorrectly**.

## 1. Why Does the Starting Point Matter?

Consider:

```java
static int calculate(boolean enabled) {
    int result;
    if (enabled) {
        result = 10;
    } else {
        result = 20;
    }
    return result;
}
```

An analyzer must know that at the start of the method, local variable `result` **is not yet assigned**; after the two branches, along all normal paths to `return`, `result` **has been assigned**. If the tool assumed from the outset that `result` was already assigned, it might miss a missing `else` branch. If it forgot to combine information from the two branches, it might issue a false warning even though both branches assign it.

Another question:

```java
static int duplicate() {
    int x = 1;
    x = 2;
    return x;
}
```

*Liveness* analysis starts from the method **exit**, walks backward to assignments, and determines that value `1` is overwritten before being read. Liveness needs a boundary condition at the **exit**, whereas definite assignment typically uses a boundary condition at the **entry**.

Both examples show that the problem is not merely "loop until nothing changes": we must also ask **what information is known at the boundary**, **whether the measured property is may or must**, and **where the algorithm's state should start**.

## 2. General Model: CFG, States, Transfer Functions

A **control-flow graph** `G=(N,E)` has nodes or basic blocks and edges representing control transfers. We denote:

- `pred(B)`: predecessor blocks of block `B`.
- `succ(B)`: successor blocks of block `B`.
- `IN[B]`: information immediately before executing `B`.
- `OUT[B]`: information immediately after executing `B`.
- `F_B`: **transfer function** describing the effect of `B` on the analysis information.

For forward analysis, the equation template is:

\[
\operatorname{IN}[B]
  = \bigsqcup_{P\in pred(B)}\operatorname{OUT}[P],
\qquad
\operatorname{OUT}[B] = F_B(\operatorname{IN}[B]).
\]

For backward analysis:

\[
\operatorname{OUT}[B]
  = \bigsqcup_{S\in succ(B)}\operatorname{IN}[S],
\qquad
\operatorname{IN}[B] = F_B(\operatorname{OUT}[B]).
\]

The symbol `\bigsqcup` here represents **merging information across edges**, which may be set union, set intersection, or an abstract domain combination operator, depending on the problem's information ordering. **Never automatically substitute set union for all analyses.**

Diagram:

```text
            FORWARD ANALYSIS

 pred(B) ---> [ IN[B] ] ---> F_B ---> [ OUT[B] ] ---> succ(B)

            BACKWARD ANALYSIS

 pred(B) <--- [ IN[B] ] <--- F_B <--- [ OUT[B] ] <--- succ(B)
```

Transfer functions and the merge operator must be defined over a **data domain**. For instance, the domain could be sets of reaching definitions, sets of live variables, sets of definitely assigned variables, or an abstract domain representing `null` possibilities.

### Why is there a fixed point?

A Java loop creates a **back edge** in the CFG. Information at the loop header depends on the loop body, while the loop body depends on the loop header. Hence the equations are mutually dependent and must be solved simultaneously:

\[
X=F(X).
\]

A **fixed point** is a state assignment `X` where applying the equations again leaves the result unchanged. In many finite data-flow analyses, we solve by iterative updates until convergence. However, **which solution** is found depends on the domain ordering, initial values, and boundary constraints.

## 3. Distinguishing Two Concepts Often Lumped Together as "Initialization"

| Concept | Question to answer | Example |
|---|---|---|
| **Boundary condition** | Right when entering/exiting the analysis scope, **what does problem semantics force us to know**? | Before the first statement in a method, no definition **inside the method body** can have reached there yet. |
| **Solver initialization** | Before iterating the equations, what **temporary value do we assign every node** to reach the intended solution? | For a may-analysis using union, start temporary sets at `\varnothing`. |

A boundary condition is a **constraint that must hold**, whereas solver initialization is a **starting value used to run iteration**. In some problems the two values coincide, but that does not make them the same concept.

For example, in *reaching definitions* for assignments inside a method:

```text
Boundary condition:     IN[Entry] = {}
Solver initialization:  IN[B] = OUT[B] = {} for all other blocks
```

In a must-style *definite assignment* analysis:

```text
Boundary condition:     IN[Entry] = {} for unassigned local variables
Solver initialization:  internal state of other blocks = TOP
                        (the full set of tracked variables)
```

If you mistakenly initialize the solver with `\varnothing` at every block in a must problem with a loop, it can converge to an **overly weak solution**: failing to prove a variable is definitely assigned even when it truly is assigned on every path.

### Which boundary point are Entry and Exit?

- For **forward analysis**, the boundary is usually at **Entry**; we specify information right when control enters the analysis scope.
- For **backward analysis**, the boundary is usually at **Exit**; we specify information requirements after the analysis scope finishes.
- A method with multiple `return`, `throw`, or other termination paths can be modeled with a **synthetic Exit node** or multiple exit nodes. Boundary conditions must fit the exit kind and analyzed property.

**Do not default to `IN[Entry]=\varnothing` or `OUT[Exit]=\varnothing` for every problem.** They are valid only when the domain's meaning and scope assumptions genuinely imply the empty set. A Java parameter can receive `null` at method start; its initial nullness state is typically **may be null or non-null**, not "no state at all."

## 4. May, Must, `\bot`, and `\top`

Two common kinds of data-flow problems:

**May-analysis:** a property holds if there exists **at least one path** carrying that information to the location. Example: "**may** the definition `x=1` reach this statement?" or "**may** the value of `x` be read later?".

**Must-analysis:** a property holds if it is true on **all feasible paths** reaching the location. Example: "has this variable **definitely** been assigned before this read?".

With a domain of subsets of a finite universe `U`:

| Aspect | May with sets | Must with sets |
|---|---|---|
| Merging across multiple paths | Union `\cup` | Intersection `\cap` |
| Identity element of merge | `\varnothing` | `U` |
| Classic iterative initialization for internal nodes | Empty set `\varnothing` | Full set `U` |
| Typical question | "Does any path contain this info?" | "Do all paths contain this info?" |

In **set problems with standard subset inclusion ordering**, `\varnothing` is `\bot` and `U` is `\top`. A may algorithm climbs from the bottom to find the least solution. A must algorithm typically descends from `U` to find the greatest solution suited for equations merged by intersection.

**Be careful with lattice terminology:** Abstract interpretation may use an information ordering different from direct set inclusion. Thus, "always initialize may with bottom, must with top" is a classic rule **for the set domains and merge operators described here**, not a mechanical formula for every structure or representation.

### Intuitive example at a join point

```java
static int select(boolean flag) {
    int value;
    if (flag) {
        value = 5;
    } else {
        value = 9;
    }
    return value;
}
```

If tracking **possible values** of `value`, merging the two branches is `\{5\}\cup\{9\}=\{5,9\}`: that is the **may** view. If tracking the property "`value` has been assigned," both branches have `\{value\}`, so intersection also gives `\{value\}`: that is the **must** view. A union of values and an intersection of properties can both be right because they answer **different questions**.

## 5. Forward Analysis Example: Reaching Definitions

**Reaching definitions** asks: at this point, which assignments **may** supply the current value of a variable along at least one path that **does not reassign that variable**?

Consider:

```java
static int choose(boolean premium) {
    int fee = 0;       // d0
    if (premium) {
        fee = 10;      // d1
    } else {
        fee = 20;      // d2
    }
    return fee;
}
```

Simplified CFG:

```text
           [B0: fee=0 (d0)]
                    |
             [B1: premium?]
                /       \
              true      false
               |          |
         [B2: d1]     [B3: d2]
                \        /
                 [B4: return fee]
                         |
                       [Exit]
```

For each block, determine:

- `GEN[B]`: new definitions created by the block that can still reach the end of the block.
- `KILL[B]`: other definitions of the same variable overwritten by definitions generated in the block.

Equations:

\[
\operatorname{IN}[B]
=\bigcup_{P\in pred(B)}\operatorname{OUT}[P],
\]
\[
\operatorname{OUT}[B]
=\operatorname{GEN}[B]\cup
\big(\operatorname{IN}[B]\setminus\operatorname{KILL}[B]\big).
\]

Track **only definitions inside the method body** `U=\{d0,d1,d2\}`. Before Entry, no definition in this universe exists, so:

\[
\boxed{\operatorname{IN}[Entry]=\varnothing}.
\]

Initialize internal block sets to `\varnothing`, then compute forward:

| Block | GEN | KILL | IN | OUT |
|---|---|---|---|---|
| B0 | {d0} | {d1,d2} | ∅ | {d0} |
| B1 | ∅ | ∅ | {d0} | {d0} |
| B2 | {d1} | {d0,d2} | {d0} | {d1} |
| B3 | {d2} | {d0,d1} | {d0} | {d2} |
| B4 | ∅ | ∅ | {d1,d2} | {d1,d2} |

Definition `d0` **does not reach the read of `fee` in `return`**: all paths through either the true or false branch replace it with `d1` or `d2`. This is evidence suggesting the initial value `0` is a **dead store** along normal paths. It does not mean **the variable `fee` is unused**; the variable is still read, only the value from assignment `d0` is never read.

If the `else` branch were removed, a path from B1 to `return` would exist without overwriting `fee`. Then `d0` **could** reach the read, so that initialization must not be automatically deleted.

### What harm does wrong initialization cause?

Suppose we initialize every block with `U=\{d0,d1,d2\}` in this may problem without a proper solving procedure. Definitions that have not appeared on any execution path could be treated as "already reaching." Even if an algorithm converges on certain CFGs, **initializing away from the least solution** can keep unfounded information alive inside cycles. With union, starting at `\varnothing` and adding only evidenced definitions is the standard choice.

## 6. Backward Analysis Example: Liveness and Boundary at Exit

**Liveness** asks whether a variable's current value may still be **read** before being overwritten. This is a backward analysis and typically a **may** kind.

Consider:

```java
static int twice(boolean enabled) {
    int amount = 10;            // a0
    if (enabled) {
        amount = amount * 2;    // a1: reads old value then reassigns
    }
    return amount;              // reads amount
}
```

For local variable `amount`, once the method returns, no statement of the method reads that variable anymore. Thus the boundary condition at the exit is:

\[
\boxed{\operatorname{OUT}[Exit]=\varnothing}.
\]

Define `USE[B]` as variables read in `B` before being defined in `B` itself; `DEF[B]` as variables defined in `B`. Equations:

\[
\operatorname{OUT}[B]
=\bigcup_{S\in succ(B)}\operatorname{IN}[S],
\]
\[
\operatorname{IN}[B]
=\operatorname{USE}[B]\cup
\big(\operatorname{OUT}[B]\setminus\operatorname{DEF}[B]\big).
\]

CFG:

```text
         [B0: amount=10]
                  |
            [B1: enabled?]
              /       \
            true     false
              |        |
        [B2: amount=amount*2]
              \        /
              [B3: return amount]
                      |
                    [Exit]
```

Tracking only local variable `amount`, the result is:

| Block | USE | DEF | IN | OUT |
|---|---|---|---|---|
| B0 | ∅ | {amount} | ∅ | {amount} |
| B1 | ∅ | ∅ | {amount} | {amount} |
| B2 | {amount} | {amount} | {amount} | {amount} |
| B3 | {amount} | ∅ | {amount} | ∅ |

**Explanation:** At B3, `return amount` reads the value, so `IN[B3]=\{amount\}`. B2 reads the old value before reassigning, so `amount` must be live just before B2. On the branch skipping B2, `return` also needs the value initialized at B0. Therefore, initialization `10` is **not a dead store**.

If we mistakenly set `OUT[Exit]=\{amount\}`, then even values that are simply assigned and discarded could be treated as still read after exiting the method. An accurate liveness analyzer must reflect the **final consumers** of values within the scope under consideration, rather than inventing reads outside the program.

> The table above does not list parameter `enabled` because we only track `amount`. If the variable universe included `enabled`, the condition at B1 would have `USE[B1]=\{enabled\}` and the corresponding `IN` sets would contain it.

## 7. Must Analysis: Definite Assignment and the Loop Initialization Trap

Another problem is **definite assignment**: has a variable **definitely** been assigned before being read on every feasible normal path?

With a set of tracked local variables `U`, we can choose the data at each point to be the **set of variables definitely assigned**. At a confluence of multiple paths, we take the **intersection**:

\[
\operatorname{IN}[B]
=\bigcap_{P\in pred(B)}\operatorname{OUT}[P].
\]

If block `B` definitely assigns a set of variables `DEF[B]` and has no internal branching, a simple model uses:

\[
\operatorname{OUT}[B]
=\operatorname{IN}[B]\cup \operatorname{DEF}[B].
\]

This is a textbook representation for **simple local variables**. The Java specification for definite assignment has subtler rules for short-circuiting, conditional expressions, patterns, and other cases.

### Boundary conditions for must depend on what is already assigned at Entry

For a local variable `x` that is merely **declared but uninitialized** at the start, `x` is not in the initial set. Method parameters, however, receive values upon invocation and are considered already initialized; thus the boundary set is **not necessarily empty if parameters are also tracked**.

Example:

```java
static int choose(boolean flag) {
    int x;
    if (flag) {
        x = 1;
    } else {
        x = 2;
    }
    return x;
}
```

Tracking only `x`, set `U=\{x\}` and boundary condition `IN[Entry]=\varnothing`. Both the true and false branches add `x` to the assigned set, so at the merge point:

\[
\{x\}\cap\{x\}=\{x\}.
\]

Thus `x` can be read at `return`. Without the `else` branch, the merge point receives `\{x\}` from the true branch and `\varnothing` from the false branch:

\[
\{x\}\cap\varnothing=\varnothing.
\]

The variable is not guaranteed assigned on all paths. In Java, reading a local variable in this situation causes a compilation error.

### Why do internal nodes of a must analysis usually start at `U`?

Consider **valid** code:

```java
static int loop(int repeats) {
    int x = 1;
    while (repeats > 0) {
        System.out.println(x);
        repeats--;
    }
    return x;
}
```

The loop body reads `x`, and `x` is assigned **before entering the loop**. With a loop CFG that can iterate back, the "definitely assigned" set at the loop header must include `x`. If all internal nodes are initialized to `\varnothing` and merged with intersection, an uncomputed back edge can drag the result down to `\varnothing`, trapping the solver in an overly weak solution.

To see the back-edge trap clearly, consider the **conceptual CFG**:

```text
        [B0: x=1]
             |
             v
     +-->[B1: repeats > 0 ?]--false-->[B3: return x]-->[Exit]
     |           |
     |          true
     |           v
     +----[B2: use x; repeats--]
```

Track `U=\{x\}`. For must analysis, `IN[B1]=OUT[B0]\cap OUT[B2]`. If `OUT[B2]` starts at `\varnothing` and B2 does not redefine `x`, we get:

```text
OUT[B0] = {x}
OUT[B2] = {}
IN[B1]  = {x} intersection {} = {}
IN[B2]  = IN[B1] = {}
OUT[B2] = {}
```

The equation system can stall with an **overly weak** result. Instead, initialize internal nodes from `U=\{x\}`, then use intersection to **gradually eliminate** variables not guaranteed to be assigned. Then:

```text
OUT[B0] = {x}
OUT[B2] = {x} (initial state on the loop)
IN[B1]  = {x} intersection {x} = {x}
```

After convergence, the conclusion that `x` is definitely assigned at the loop header and before the read is correct. There is no need to actually run the loop infinitely; the solver works over state sets.

**Lesson:** Initializing the solver on the wrong side of the lattice can cause a must problem to select a **different fixed point**. With a finite set domain, intersection, and boundary conditions as above, one normally solves from the **full set `U`** to find the corresponding **greatest solution**, then whittles down information.

## 8. Computing the Fixed Point Round-by-Round with Reaching Definitions

Example with a loop:

```java
static int accumulate(int n) {
    int sum = 0;              // d0
    int i = 0;                // d1
    while (i < n) {
        sum = sum + i;        // d2
        i = i + 1;            // d3
    }
    return sum;
}
```

Simplify the CFG to:

```text
      [B0: d0,d1]
            |
            v
     +-->[B1: i < n ?]--false-->[B3: return sum]-->[Exit]
     |        |
     |       true
     |        v
     +----[B2: d2,d3]
```

**An edge from B2 loops back to B1**, while B3 leads to Exit. We track only definitions `U=\{d0,d1,d2,d3\}` in the method body.

- `GEN[B0]=\{d0,d1\}`, `KILL[B0]=\{d2,d3\}`.
- `GEN[B2]=\{d2,d3\}`, `KILL[B2]=\{d0,d1\}`.
- B1 and B3 do not redefine `sum`, `i`.
- `IN[B1]=OUT[B0]\cup OUT[B2]` due to two incoming edges.

Initializing internal sets to `\varnothing`, update round by round:

| Round | `OUT[B0]` | `IN[B1]` and `OUT[B1]` | `OUT[B2]` | `IN[B3]` |
|---|---|---|---|---|
| 0 – init | ∅ | ∅ | ∅ | ∅ |
| 1 | {d0,d1} | {d0,d1} | {d2,d3} | {d0,d1} |
| 2 | {d0,d1} | {d0,d1,d2,d3} | {d2,d3} | {d0,d1,d2,d3} |
| 3 | {d0,d1} | {d0,d1,d2,d3} | {d2,d3} | {d0,d1,d2,d3} |

From round 2 to round 3 there is no change: the solver has reached a **fixed point**.

**Why does B1 have both `d0` and `d2`?** On first entry to the loop condition, `sum` has definition `d0`. When returning from the loop body, it has definition `d2`. May analysis preserves **both possibilities**, because an evaluation of the condition may be on the first iteration or a subsequent iteration.

**Why does B2 have only `d2,d3` in OUT?** Because the loop body reassigned both `sum` and `i`, older definitions of the same variables are killed. Even though the start of B2 has multiple reaching definitions, after B2 only the new definitions remain reaching.

### A note on update order

The table above uses the evaluation order B0 → B1 → B2 → B3 and records values **already available at update time** within each round. Using a synchronous algorithm that updates only after evaluating all blocks, or changing node visitation order, may change the number of rounds to converge. **The final solution stays the same** when using the same equations, boundary conditions, merge operator, and valid iterative procedure.

In implementations, a **worklist** is usually used: after a block's OUT changes, affected blocks are placed into a queue. This method reduces recomputations without changing the nature of the fixed point.

## 9. Initialization in Abstract Interpretation: More Than Just the Empty Set

With an *abstract domain*, each element describes a **set of concrete states**. For example, the nullness domain:

```text
BOTTOM    = {}
NULL      = {null}
NON_NULL  = {non-null}
TOP       = {null, non-null}
```

Suppose we analyze:

```java
static int length(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

If there is **no input contract** guaranteeing `value` is non-`null`, the **semantic state at Entry** must cover both `NULL` and `NON_NULL`, which is `TOP` in this domain. This is the **boundary condition of parameter analysis**, not a statement that the algorithm already deduced every execution path is live.

On the true `value == null` edge, we filter the state to `NULL`. On the false edge, we filter to `NON_NULL`. Because the true branch returns, the path reaching `value.length()` is described by `NON_NULL`.

If a tool erroneously sets `value=NON_NULL` right at Entry without a verified contract, it may **miss a `NullPointerException`** in methods lacking null checks. Setting `BOTTOM` as the **semantic boundary condition** is even worse: that asserts no calls to the method exist at all.

**Distinction:** an algorithm can **initialize unreached nodes** to `BOTTOM` to solve state joins from paths, while still seeding **Entry with `TOP`** because the parameter value is unknown. The difference between "no state reaches the node" and "states reach it with unknown value" is fundamental to maintaining soundness.

### Sign domain example

```java
static int halve(int n) {
    if (n > 0) {
        return n / 2;
    }
    return 0;
}
```

When tracking signs `NEG`, `ZERO`, `POS`, parameter `n` at Entry is usually `TOP`. Condition `n>0` refines to `POS` on the true branch and `NON_POS` on the false branch. Because dividing by constant `2` is non-zero, there is no division-by-zero risk, yet the sign of the result on the true branch can be `ZERO` **or `POS`** due to integer division (e.g., `n=1` gives 0). Initializing `n=POS` arbitrarily or inferring `n/2` is definitely positive would make the analysis unsound for valid calls.

## 10. Analysis Boundaries Are Not Always the Start and End of a File

In practice, tools can analyze **a single method**, **a group of methods**, **an entire project**, or a snippet with external assumptions. Boundary conditions must correspond accurately to the scope:

| Scope | Boundary conditions to watch | Example |
|---|---|---|
| **Intraprocedural (single method)** | Parameters, `this`, fields readable/writable externally; `return`/`throw` nodes | `String value` may be `null` if unguarded |
| **Interprocedural** | Info passed from callers, function summaries, return values, exceptions | A caller already checked `null` before calling |
| **Library analysis** | Methods may be called from unobserved code | Cannot assume all callers validate inputs |
| **Bytecode analysis** | Operand stack state, local slots, info retained in `.class` | Parameter slots already hold values at method entry |
| **Taint analysis** | Which parameters or data sources must be treated as untrusted | HTTP requests, files, external input |

For **taint analysis**, suppose a method receives external data:

```java
static String normalize(String userInput) {
    return userInput.trim();
}
```

If `userInput` can be user-supplied, a security analysis needs a boundary state reflecting an **untrusted data source**, not "untainted" by default. Still, **tainted** and **nullable** are independent properties; a parameter can be untrusted yet non-`null`, or vice versa.

### Normal Exit and Exceptional Exit

```java
static int parse(String raw) {
    return Integer.parseInt(raw);
}
```

On the normal path, `parseInt` returns an `int`. On invalid input, it can throw `NumberFormatException`. A CFG with only normal edges omits this exception flow. If the goal is to check "can the method terminate by throwing an exception?", the model needs exit/exception-handling paths, and the **boundary condition** must include the exact outcomes the problem aims to track.

For **local variable** liveness, both types of Exit may have `OUT[Exit]=\varnothing` if no reads of the variable remain after leaving the method. But for side-effect analysis, heap state, exception flows, or unclosed resources, boundary conditions must describe the corresponding obligations and results rather than defaulting to the empty set.

## 11. Worklist Algorithm Formulation and Preserving Boundary Conditions

A simplified version of a **forward may** solver with sets and union:

```text
for B in blocks:
    IN[B]  = {}
    OUT[B] = {}

IN[Entry] = boundaryValue
worklist = all reachable blocks

while worklist is not empty:
    B = removeOne(worklist)

    if B == Entry:
        newIn = boundaryValue
    else:
        newIn = union(OUT[P] for P in predecessors(B))

    newOut = transfer(B, newIn)

    if newIn != IN[B] or newOut != OUT[B]:
        IN[B] = newIn
        OUT[B] = newOut
        add successors(B) to worklist
```

This is **pseudocode**, not Java, and assumes Entry has no back edge from inside the scope; if one exists, a synthetic Entry node or explicit boundary merging can be used. When `boundaryValue` is the definition set at scope start, `\varnothing` is chosen only if truly no tracked definitions come from outside.

For **backward may**, reverse the direction of propagation: keep `OUT[Exit]=boundaryValue`, merge `IN` of successor blocks, and compute `IN` via backward transfer; upon changes, enqueue **predecessor blocks** into the worklist.

For **must analysis** represented with sets and intersection, replace `union` with `intersection`, initialize internal state to `U`, and maintain the proper boundary condition. **Unreachable** blocks require special handling: intersecting with an actually unreachable predecessor can yield wrong conclusions if the tool does not separate reachability information.

### Invariants and termination conditions

A correct solver must maintain:

1. **Boundary conditions fixed or properly incorporated into merges** across every round.
2. **Monotone transfer functions** under the chosen information ordering so iteration has a basis for convergence.
3. **Merge operator matching may/must** and the CFG model.
4. **No state changes at the fixed point**: running another round changes no `IN/OUT`.

If the domain is finite and each update advances along a finite monotone order, the algorithm reaches a fixed point. With domains having infinite chains like **intervals** over mathematical integers, **widening** may be required to guarantee or accelerate convergence; widening trades precision without breaking the approximation's coverage.

## 12. Common Implementation Bugs When Setting Initial States

| Mistake | Possible consequence | How to verify |
|---|---|---|
| Treating `\varnothing` as "unknown" for every domain | Confusing **unreachable** state with **unknown-value** state | Check meanings of `\bot` and `\top` in the specific domain |
| Setting `IN[Entry]=\varnothing` for a potentially `null` parameter | Missing valid paths if `\varnothing` means no state | Check input contracts and `\gamma` of boundary values |
| May analysis using intersection at branches | Missing a possibility that occurs on only one path | Check the "exists a path" definition |
| Must analysis using union at branches | Concluding a property "definitely" holds when true on only one branch | Check the "all paths" definition |
| Must solver initializing internal blocks to bottom when solving for greatest solution | Can get stuck at an overly weak solution in cycles | Check iteration direction and target fixed point |
| Forgetting to preserve boundary condition at Entry/Exit | Boundary state gets overwritten when computed from neighbors | Explicitly seed it and verify it across every round |
| Omitting exception edges or early exits | Missing paths that affect the analyzed property | Cross-check CFG against `return`, `throw`, throwing calls |
| Intersecting with state of an unreachable block | Can produce overly optimistic or pessimistic results depending on representation | Track reachability separately or normalize states |
| Retaining information from stale `.class` files | Warnings mismatch current source code | Ensure compiled artifacts and source code match versions |

A particularly dangerous bug is **changing Entry assumptions without updating warning semantics**. For example, if a tool blindly trusts a caller's `@NonNull` annotation even when calls via reflection or external libraries violate the contract, the analysis may falsely conclude a dereference is safe. Distinguish **trusted contracts** from **runtime checks that actually occurred**.

## 13. Practice: Evaluating a Warning Based on Boundaries

Consider:

```java
class ProfileService {
    static String label(String nickname) {
        if (nickname == null) {
            return "(unknown)";
        }
        return nickname.strip();
    }
}
```

An ideal nullness analyzer starts with Entry state `nickname\in\{NULL,NON_NULL\}` if there is no input contract. It splits paths:

```text
     Entry: nickname = TOP
                |
      [nickname == null?]
         /            \
       true           false
        |               |
     nickname        nickname
       NULL           NON_NULL
        |               |
  return "(unknown)"  nickname.strip()
                        |
                    return String
```

On the false branch, calling `strip()` is safe regarding **receiver nullability**. If a tool warns that the receiver may be `null` simply because Entry was TOP, it omitted **branch filtering** or path modeling, making that warning a concrete *false positive*.

Conversely, if replaced with:

```java
static String unsafeLabel(String nickname) {
    return nickname.strip();
}
```

then the `TOP` boundary condition allows `nickname==null`, leading to a path that can throw `NullPointerException`. Setting Entry to NON_NULL without evidence creates a **false negative** risk.

### Reading results in IDEs, builds, and CI

When a warning involving nullness, definite assignment, dead stores, or taint looks unusual, ask:

1. **Is the tool doing forward or backward analysis?** Is the boundary placed at Entry or Exit?
2. **Is the tool tracking a may or must property?** Is branch merging union or intersection?
3. **How well known is the boundary value?** Are there contracts, runtime checks, caller summaries, or just assumptions?
4. **In loops, which side of the domain does the solver initialize from?** Are results ascending, descending, or using widening?
5. **Did the tool account for return/throw paths, fields, aliases, or interprocedural inputs?** Missing modeling can invalidate the conclusion.
6. **Does the warning have a concrete witness path?** An approximation failing to prove safety does not mean a real bug definitely exists.

During review, documenting **the rule, boundary conditions, path, and evidence** matters more than copying tool severity. In CI, a quality gate should distinguish evidenced bugs from warnings affected by Entry assumptions or abstract domain precision.

## 14. Self-Check Exercises

### Question 1 — Identify direction and boundary condition

Problem A asks "which definitions can reach the read site?". Problem B asks "can the current value be used by a later statement?". For local variables and single-method scope, identify the analysis direction, may/must kind, and typical boundary value.

### Question 2 — Distinguish boundary and initialization

In reaching definitions tracking assignments **inside** a method, why is `IN[Entry]=\varnothing` a meaningful boundary condition, whereas initializing every `OUT[B]=\varnothing` is merely a solver starting choice?

### Question 3 — Definitely assigned variables

```java
static int f(boolean enabled) {
    int x;
    if (enabled) {
        x = 5;
    }
    return x; // Is this valid?
}
```

With universe `U=\{x\}`, compute the definitely assigned variable set at the join point before `return`.

### Question 4 — Adding the `else` branch

If you add `else { x = 7; }` to Question 3, how does the definitely assigned set at the join point change?

### Question 5 — Loops and reaching definitions

In the `accumulate` example, at the condition `while (i < n)`, can both `sum=0` and `sum=sum+i` reach there? Why?

### Question 6 — Initialize from bottom or top?

A may solver uses union of definition sets. A must solver uses intersection of assigned variable sets. With finite set domain `\mathcal P(U)` under inclusion order, should **internal** states of the two solvers be initialized from `\varnothing` or `U`?

### Question 7 — Parameter nullness

```java
static int length(String s) {
    return s.length();
}
```

No input contract exists. If the nullness domain has NULL, NON_NULL, TOP, and BOTTOM, what **semantic Entry state** should be assigned to `s`? What would setting BOTTOM mean?

### Question 8 — Exceptions and boundaries

```java
static int parse(String raw) {
    return Integer.parseInt(raw);
}
```

Why might building a CFG solely for normal return paths be insufficient when checking "can the method throw an exception due to input data"?

### Question 9 — Liveness and overwritten values

```java
static int g() {
    int n = 1;
    n = 2;
    return n;
}
```

What is the liveness boundary condition for local variables at Exit? Does the assignment `n=1` produce a value live up to `return`?

### Answers and Explanations

| Question | Answer |
|---|---|
| **1** | A is **forward may**, typically `IN[Entry]=\varnothing` if tracking only definitions inside the method body. B is **backward may**, typically `OUT[Exit]=\varnothing` for local variables. |
| **2** | `IN[Entry]=\varnothing` states that no assignment **inside the method body** occurred before Entry. Initializing `OUT[B]=\varnothing` is only a temporary starting assumption so the algorithm can accumulate definitions as it iterates; blocks get updated according to the CFG. |
| **3** | The true branch has `\{x\}`, the false branch with no assignment has `\varnothing`. Intersection yields `\varnothing`; `return x` is **invalid** in Java because the local variable might not have been initialized. |
| **4** | Both branches yield `\{x\}`, intersecting to `\{x\}`. The variable is assigned along all normal paths to `return`. |
| **5** | **Yes**. On the first check, initial definition `d0` can reach there; on subsequent checks after running the loop body, `d2` can reach there. May-analysis keeps both. |
| **6** | May with set union: start internally with `\varnothing` to climb toward the least solution. Must with set intersection: start internally with `U` to descend toward the greatest solution; actual boundary conditions must be set separately. |
| **7** | `TOP` because the parameter may be null or non-null. `BOTTOM` means no state/call reaches Entry at all, not "unknown value." |
| **8** | `Integer.parseInt` can throw `NumberFormatException`; modeling exception paths or exceptional outcomes is needed to fully examine the asked property. |
| **9** | `OUT[Exit]=\varnothing` for local variables. Value `1` is overwritten by `2` before any read, so the first assignment is a **dead store**. |

## 15. Checklist and Key Takeaways

When designing or reading a fixed-point analysis problem, check:

- **What is the domain?** Definition sets, variable sets, sign domain, interval domain, or nullness? What do `\bot` and `\top` mean?
- **Forward or backward analysis?** Does information flow from Entry to Exit or the reverse?
- **May or must?** "At least one path" differs from "all paths"; the merge operator must match.
- **What does the boundary condition state about the program?** Only body-local definitions, initialized parameters, nullable parameters, or outcomes at Exit?
- **Is solver initialization on the right side of the lattice?** May/union and must/intersection require matching solutions; do not copy `\varnothing` blindly for every problem.
- **Are loops solved to a fixed point?** Do back edges, update order, or widening affect precision?
- **Are all paths modeled completely?** Normal paths, `return`, `throw`, aliasing, heap, and interprocedural summaries can affect the property.
- **Can results be verified with a concrete path?** Use examples or tests to distinguish true warnings, risks needing verification, and false positives.

**Remember:** the **boundary condition** states the knowledge permitted as an assumption at the analysis boundary; **initial state** is where the solver starts iterating; a **fixed point** is a result that stops changing under the equations. All three must align with **the domain, analysis direction, may/must kind, and Java semantics**, because wrong initialization can cause a tool to report nonexistent bugs or miss dangerous paths.
