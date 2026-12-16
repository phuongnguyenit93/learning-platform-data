# Dominance Relations and Their Significance for Reasoning

## 1. Why Must One Point in a Program “Dominate” Another?

Suppose a static analyzer is reading Java:

```java
static int safeLength(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
```

To explain why `text.length()` is `null`-safe, we must answer at least two questions:

1. Is there any execution path reaching `text.length()` **without passing through** the check `text == null`?
2. Among paths that pass through the check, **which branch** can continue to `text.length()`, and what is the state of `text` along that branch?

The first question relates directly to **dominance** in the control-flow graph. The second requires branch information and **data-flow analysis**. The two questions typically go together, yet answering the first alone is not enough to prove the program safe.

In the **Control Flow** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, dominance is a foundational concept for:

- Identifying program points that every path to another location must pass through.
- Building a **dominator tree** and recognizing loop structures.
- Placing `φ` merge operations when converting to **Static Single Assignment (SSA)** form.
- Checking definition–use (*def-use*) relationships and aiding program optimization.
- Explaining guard conditions, potentially `null` values, untrusted data, and limitations of static analysis warnings on Java source code or bytecode.

The module also covers abstract interpretation, bug and security detection rules, reading warnings, identifying false positives, and integrating Java tools into IDEs, builds, and CI. This lesson focuses on **dominance as a CFG property**, then shows how it is used in those activities.

After this lesson, you should be able to **construct a CFG**, compute dominator sets, find the *immediate dominator*, distinguish dominance from *post-dominance*, read a *dominance frontier* in an SSA example, and explain why an earlier check does or does not prove an operation safe.

## 2. Foundation Review: What Does a CFG Contain?

A **Control-Flow Graph (CFG)** models possible control transfers during program execution:

- **Nodes:** usually a *basic block* — a sequence of instructions with one entry point and one exit point under normal control flow. Some tools use finer nodes, such as individual statements.
- **Edges:** possible transfers from one node to another; these may correspond to true/false branches, loops, returns, throwing exceptions, or transfers through `finally`.
- **Entry:** node where analysis of a method or CFG region begins.
- **Exit:** termination node; some tools create a **synthetic exit** to connect different exit paths.
- **Path:** a sequence of nodes/edges from a starting point to a target point in the CFG.

A **basic block** is a CFG unit and does not necessarily match curly-brace `{ }` blocks in Java code. For example, an `if` statement creates multiple basic blocks even though the entire method body has just one outer pair of braces.

### Diamond Branching Example

```java
static int finalPrice(int amount, boolean premium) {
    int price;
    if (premium) {
        price = amount - 10;
    } else {
        price = amount;
    }
    return Math.max(price, 0);
}
```

Simplified CFG (considering only normal flow through the method body):

```text
         B0: entry
             |
             v
      B1: if (premium)
         /        \
       true       false
        v           v
  B2: price =    B3: price =
      amount-10      amount
        \           /
         v         v
     B4: return max(price, 0)
                 |
                 v
              B5: exit
```

Edge list:

```text
B0 -> B1
B1 -> B2    (premium == true)
B1 -> B3    (premium == false)
B2 -> B4
B3 -> B4
B4 -> B5
```

`B4` is a **merge/join point**: two paths reach it, from `B2` or `B3`. To know whether a node dominates `B4`, we must check **both paths**, not merely the path seen immediately above when reading top-to-bottom.

## 3. Precise Definition of Dominance

In a CFG with a single entry `E`, for nodes **reachable from E**:

> Node `d` **dominates** node `n` (written `d dom n`) if **every path from entry `E` to `n` passes through `d`**.

A node is considered to lie on the path to itself; hence dominance is **reflexive**.

Directly on the diamond CFG:

- `B0` dominates every reachable node: any path from entry starts at `B0`.
- `B1` dominates `B2`, `B3`, `B4`, `B5` because every path to them passes through the check at `B1`.
- `B2` **does not** dominate `B4`: the path `B0 → B1 → B3 → B4` avoids `B2`.
- `B3` **does not** dominate `B4` because a path through `B2` exists.
- `B4` dominates `B5` because every path to `B5` passes through `B4`.

### Common Terminology

| Term | Definition | Practical Meaning |
| --- | --- | --- |
| **Dominator** | `d` lies on every path from entry to `n` | Mandatory waypoint before reaching `n` |
| **Strict dominator** | `d dom n` and `d ≠ n` | Excludes a node dominating itself |
| **Dominator set — Dom(n)** | Set of all nodes dominating `n` (including `n`) | Used for calculation and proofs |
| **Immediate dominator — idom(n)** | Nearest strict dominator of `n` in the dominance relation | Parent of `n` in the dominator tree |
| **Dominator tree** | Tree with edges `idom(n) → n` | Represents mandatory-waypoint hierarchy |
| **Dominance frontier — DF(d)** | Join points where `d`'s dominance ceases under the formal condition | Guides where to place `φ` in SSA |
| **Post-dominator** | Dual relation going **toward exit** | Used to analyze exit structure and control dependence |

**A node is not a dominator merely because it appears on an earlier line of code.** Branches, `return` statements, loops, and exceptional edges determine whether any path can bypass that node.

### Useful Properties

- **Entry dominates every reachable node** in a single-entry CFG.
- **Every node dominates itself**.
- If `a dom b` and `b dom c`, then `a dom c` (transitivity).
- For any reachable node other than entry, `idom(n)` is the unique nearest strict dominator. In a normal single-entry CFG, this forms a **tree** rooted at entry.
- Dominance is defined over the **constructed graph**. Changing how exceptions, calls, or entry points are modeled can change the results.

For nodes **unreachable** from entry, the phrase “every path from entry” can lead to vacuous conclusions. In practice, we usually exclude them from dominance computation or handle them by convention. Never blindly mark every node as a dominator of dead code.

## 4. Computing Dominator Sets by Hand

Returning to the `B0–B5` CFG in Section 2. For each node, list all nodes that must be traversed:

| Node `n` | `Dom(n)` | `idom(n)` |
| --- | --- | --- |
| `B0` | `{B0}` | None (entry) |
| `B1` | `{B0, B1}` | `B0` |
| `B2` | `{B0, B1, B2}` | `B1` |
| `B3` | `{B0, B1, B3}` | `B1` |
| `B4` | `{B0, B1, B4}` | `B1` |
| `B5` | `{B0, B1, B4, B5}` | `B4` |

At `B4`, because it has two predecessors `B2` and `B3`, the mandatory dominators common to both paths are only `B0` and `B1`, plus `B4` itself:

```text
Dom(B4) = {B4} ∪ (Dom(B2) ∩ Dom(B3))
        = {B4} ∪ ({B0,B1,B2} ∩ {B0,B1,B3})
        = {B0,B1,B4}
```

Thus neither `B2` nor `B3` **dominates** `B4`, even though `price` was assigned on each path. **Definite assignment** is a data-flow conclusion from the **union/meet of both assignment choices**; no single assignment at `B2` or `B3` dominates `B4`.

### Iterative Fixed-Point Algorithm

Given reachable node set `V` and predecessor set `Pred(n)`, the classic equations are:

```text
Dom(entry) = {entry}
Dom(n) = {n} ∪ intersection(Dom(p) for p in Pred(n)), n != entry
```

Simple implementation:

```text
for each reachable node n:
    if n == entry:
        Dom[n] = {entry}
    else:
        Dom[n] = V

repeat:
    changed = false
    for each reachable n != entry:
        newDom = {n} union intersection(Dom[p] for p in Pred(n))
        if newDom != Dom[n]:
            Dom[n] = newDom
            changed = true
until not changed
```

Initializing non-entry nodes to the full set lets iteration gradually **narrow down** dominance candidates. When the CFG has loops, results may take multiple passes to stabilize.

This iterative algorithm works well for learning and checking small CFGs. For large CFGs, compiler tools may use faster dominator algorithms (such as the Lengauer–Tarjan family) depending on performance and representation needs.

**Note:** here we compute **dominators of CFG nodes**, not concrete Java execution on specific inputs. Even a rare branch is accounted for if the CFG treats it as a possible path. Once analysis proves a branch infeasible, results on the refined graph may differ.

## 5. What Does the Dominator Tree Tell Us?

From the `idom` column above, create parent–child edges:

```text
B0
└── B1
    ├── B2
    ├── B3
    └── B4
        └── B5
```

Each path from the root to a node shows the **chain of dominators** for that node. For example, the tree path to `B5` is `B0 → B1 → B4 → B5`, so exactly those four nodes are members of `Dom(B5)`.

Do not confuse **dominator tree edges** with **CFG edges**:

- The CFG has edges `B2 → B4` and `B3 → B4`.
- The dominator tree has edge `B1 → B4` because `B1` is the immediate dominator of `B4`.

There does not have to be a direct CFG edge between a node and its immediate dominator. The dominator tree answers **“which points must be passed through?”**, whereas the CFG answers **“where can control transfer directly?”**.

### Quick Verification Questions

1. Does `B2` dominate `B5`? No: the path through `B3` also reaches `B5`.
2. Does `B1` dominate `B4`? Yes: both branches from the condition go to `B4`.
3. Does `B4` dominate `B1`? No: `B1` is reached before `B4`.
4. Can a node have two immediate dominators? No, assuming a single-entry CFG and reachable nodes only.

## 6. Dominance Helps Identify Loops

Consider the method:

```java
static int sumPositive(int[] values) {
    int sum = 0;
    for (int i = 0; i < values.length; i++) {
        if (values[i] > 0) {
            sum += values[i];
        }
    }
    return sum;
}
```

A simplified CFG:

```text
L0: sum=0; i=0
         |
         v
L1: i < values.length ? <----------+
       /     \                    |
    true     false                |
     v         v                  |
L2: values[i]>0?  L5: return sum  |
    /       \                     |
  true     false                  |
    v        |                    |
L3: sum += values[i]              |
    \        /                    |
     v      v                     |
      L4: i++ --------------------+
```

The edge `L4 → L1` is a **back edge** in the CFG sense: target `L1` **dominates** source `L4`. On every path to `L4`, the program must pass through the loop condition at `L1`. Such a back edge helps identify a **natural loop** with header `L1` and loop nodes `L1, L2, L3, L4`.

Notice:

- `L1` dominates `L2`, `L3`, `L4`, and `L5` (in this simplified CFG).
- `L2` **does not** dominate `L5`, because the loop might run zero times.
- `L3` **does not** dominate `L4`, because `values[i] > 0` may be false.
- `L4` **does not** dominate `L1`, because there is a path from entry to `L1` before the first iteration.

Not every cycle in a CFG is a natural loop with a single header dominating the entire body. An **irreducible loop** can have multiple entry points; tools need additional algorithms to handle them. Furthermore, Java's `break`, `continue`, `return`, and exceptions make real-world CFGs more complex than textbook diagrams.

### Difference Between “Header Dominates Body” and “Body Always Runs”

A loop header may necessarily appear on any path to the body, yet **the body does not necessarily run**. `L1` dominates `L2`, whereas the reverse is false. This asymmetry is critical when finding a safe place to hoist a check or determining whether a variable is definitely initialized by a loop.

## 7. Dominance Is the Foundation of SSA and Definition–Use Relationships

In **Static Single Assignment (SSA)** form, each variable version is assigned once. An intuitive rule is that the definition supplying a value must be validly available on every path to its use; in SSA, a normal value's definition **dominates** its uses. Arguments to `φ` are evaluated along **their corresponding predecessor edges**, so they follow a special rule.

Returning to `finalPrice`:

```java
int price;
if (premium) {
    price = amount - 10;
} else {
    price = amount;
}
return Math.max(price, 0);
```

Conceptual SSA form:

```text
B1: if premium goto B2 else B3

B2: price_1 = amount - 10
    goto B4

B3: price_2 = amount
    goto B4

B4: price_3 = phi(B2:price_1, B3:price_2)
    return max(price_3, 0)
```

`price_1` is created in `B2`, `price_2` in `B3`; neither definition **dominates B4**. The `φ` operation at `B4` merges them **according to the path taken** into `price_3`. The definition of `price_3` precedes its use in the same block and provides a valid value regardless of which earlier branch ran.

`φ` is an IR notation, **not an executable Java method call**. In JVM bytecode, the compiler typically expresses value selection via local variable stores/loads and control transfers; no `phi` opcode is needed.

### Dominance Frontier: Where Value Paths Begin to Meet

Intuitively, the **dominance frontier** of node `d` is the set of points where the influence of paths passing through `d` meets another path, so `d` no longer dominates that merge point.

For graphs that may contain loops, the standard definition is:

```text
DF(d) = { y | there exists p in Pred(y) such that
                d dom p
                and d does not strictly-dominate y }
```

In the diamond example:

```text
DF(B2) = {B4}
DF(B3) = {B4}
DF(B1) = {}
```

At `B4`, `B2` dominates predecessor `B2` (itself), yet `B2` does not strictly dominate `B4` because there is a path to `B4` through `B3`; the same holds for `B3`. Thus `B4` is the natural place to consider inserting a `φ` for variables assigned in the two branches.

In SSA construction algorithms, the *iterated dominance frontier* is combined with definition sites to determine where `φ` functions are needed. **Not every node in the frontier automatically needs a `φ` for every variable**; the result also depends on which variables are defined and whether they are live at the join point.

### Loops Can Also Require `φ`

```java
int i = 0;
while (i < limit) {
    i++;
}
use(i);
```

Conceptual SSA:

```text
entry:  i_0 = 0
header: i_1 = phi(entry:i_0, backedge:i_2)
        if i_1 < limit goto body else exit
body:   i_2 = i_1 + 1
        goto header
exit:   use(i_1)
```

The header receives the initial value from entry and the updated value from the back edge. Without merging both sources, iterative analysis could use the wrong variable version. That is why dominance, back edges, and SSA are usually studied together.

## 8. How Does Dominance Help Reason About Guards?

### 8.1. Guard with Early Return: Safe When Combined with Branch Info

```java
static int lengthOrZero(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

Simplified CFG:

```text
        G0: entry
            |
            v
     G1: input == null?
        /           \
      true          false
       |              |
 G2: return 0    G3: input.length()
       |              |
       +------> G4: exit
```

`G1` dominates `G3`: every path from entry to the call passes through the check. However, proving the call safe also requires knowing **only the false branch of `input == null` reaches G3**. Data-flow analysis attaches state `NON_NULL` to `input` on the false edge, then propagates that state to `G3`.

Summary:

```text
Dominance:       G1 appears on every path to G3.
Branch info:     G3 is reached only via edge (input != null).
Data-flow:       input at G3 is NON_NULL.
Conclusion:      input.length() is null-safe in this example.
```

Here we also implicitly rely on `input` being a local parameter that is **not reassigned** between the check and the call. For mutable fields or objects shared across threads, side effects and concurrency models must also be checked.

### 8.2. A Check Dominating a Use Can Still Fail to Protect It

```java
static int unsafeLength(String input) {
    if (input == null) {
        System.out.println("missing");
    }
    return input.length(); // Possible NullPointerException
}
```

The condition node still dominates `input.length()`, yet **both true and false branches** reach the call. On the true branch, `input` is `NULL`; after merging, the state may be `MAYBE_NULL`. Thus, reasoning “there is a null check above so it is safe” is wrong.

### 8.3. Must Check the Right Variable and the Right Value

```java
class Holder {
    String value;

    int size(String value) {
        if (value == null) {
            return 0;
        }
        return this.value.length(); // Field was not checked
    }
}
```

The check `value == null` dominates the use, yet updates only the state of **parameter `value`**. `this.value` is a **different field symbol**, which may still be `null`. Accurate CFG dominance cannot fix mistaken symbol/alias resolution.

### 8.4. Security Checks: What Needs to Be Checked?

```java
void perform(String userInput) {
    if (!isAllowed(userInput)) {
        return;
    }
    sensitiveOperation(userInput);
}
```

If `isAllowed` genuinely checks the required security condition and the variable is unchanged before the call, every path to `sensitiveOperation` passes through the check and its allowed branch. Yet **dominance speaks only about paths**; it does not prove `isAllowed` is a sound validator or that data has been sanitized against all threats. For SQL injection, for example, an authorization check does not replace parameterized queries.

Another common mistake:

```java
void performUnsafe(String userInput) {
    if (isAllowed(userInput)) {
        audit(userInput);
    }
    sensitiveOperation(userInput); // Still reachable when !isAllowed
}
```

The node calling `isAllowed` lies on the path to `sensitiveOperation`, yet the denial branch **does not block** the sensitive operation. Distinguish *presence of a check* from *enforcement of a check*.

## 9. Post-Dominance and Control Dependence

**Post-dominance** examines paths in the opposite direction of dominance:

> Node `p` **post-dominates** node `n` if every path from `n` to an **appropriate exit** passes through `p`.

In the diamond CFG with no other exits in Section 2, `B4` post-dominates `B1`, `B2`, and `B3`: from those three nodes, every normal terminating path must pass through `B4`. Conversely, `B2` does not post-dominate `B1` due to the branch through `B3`.

Distinction:

| Relation | Which Paths Are Examined? | Question |
| --- | --- | --- |
| `d dom n` | From **entry to n** | “To reach `n`, must execution pass through `d`?” |
| `p postdom n` | From **n to exit** | “After `n`, to finish, must execution pass through `p`?” |
| **Control dependence** | Branch deciding whether another node runs | “Which condition outcome determines whether this operation runs?” |

**Control dependence** analyses are typically derived from the CFG and post-dominators. For instance, in `if (premium)`, the assignment in `B2` runs only if the true branch is taken; the statement in `B3` depends on the false branch. Join node `B4` lies on both branches, so it does not depend on choosing true or false in the same way.

### Notes on Exit, Exceptions, and Infinite Loops

If a method has multiple `return` statements, a tool may add a synthetic exit. For uncaught exceptions, decide whether exceptional exit paths connect to that exit. For nodes from which execution can loop infinitely **without reaching exit**, post-dominance must be applied using a convention for terminating paths and exit-reaching nodes; tools may use variants to avoid unhelpful conclusions.

Therefore, when two tools produce different post-dominators or control dependencies, compare **the CFG and policy for handling exceptional/nonterminating paths** before assuming one tool is wrong.

## 10. CFG Edges Easily Missed When Computing Java Dominance

### 10.1. Short-Circuiting in `&&` and `||`

```java
if (service != null && service.isReady()) {
    service.execute();
}
```

Java calls `service.isReady()` only when `service != null` is true. This is part of **control flow inside conditional expressions**. A CFG used for null analysis must reflect short-circuit edges; treating `&&` as always evaluating both operands can produce false dereference warnings.

### 10.2. `switch` and Merging Branches

```java
int mode = obtainMode();
switch (mode) {
    case 1 -> runA();
    case 2 -> runB();
    default -> runDefault();
}
afterSwitch();
```

With arrow-syntax `switch`, three separate branches can merge before `afterSwitch()` (assuming no return/throw inside arms). No individual arm dominates `afterSwitch()`; the `switch` dispatch node can dominate it. Default arms and abrupt completions must also be accounted for.

### 10.3. Exceptions and `finally`

```java
static void write(java.io.Writer writer, String value)
        throws java.io.IOException {
    try {
        writer.write(value);
    } finally {
        System.out.println("done");
    }
}
```

`writer.write(value)` can complete normally or throw an exception. `finally` runs when leaving `try` in ways matching Java semantics, yet instruction order and exception paths differ from simple straight-line code. Omitting exceptional edges can lead an analyzer to falsely conclude a cleanup step is passed through or skipped.

For `try-with-resources`, the compiler also generates resource-closing logic and *suppressed exception* handling. Bytecode-level dominance may look different from an AST representation containing those high-level Java constructs.

### 10.4. `break`, `continue`, `return`, and Dead Paths

`break` can exit a loop early; `continue` can skip the end of a loop body; `return` can bypass many later nodes. Those paths change predecessor sets and therefore change dominator sets.

For code **unreachable from entry**, explicitly report it as unreachable rather than silently folding it into the `Dom` table of reachable nodes.

### 10.5. Method Calls, Callbacks, and Polymorphism

An intraprocedural CFG usually represents a call as a summary node/edge and may add exceptional edges. When reasoning across multiple methods, the analyzer must account for the **call graph**, overridden implementations, callbacks, and reflection. Dominance inside one intraprocedural CFG **does not automatically** describe all whole-program paths.

## 11. What Can Dominance Prove, and What Can It Not Yet Prove?

| Question | How Does Dominance Help? | What Must Be Combined? |
| --- | --- | --- |
| “Does the check always execute before the use?” | Determines whether the check node dominates the use node | True/false edges and values along edges |
| “Is the variable definitely assigned?” | Determines whether a single definition must precede the use | Definite assignment, merging definitions across branches, SSA |
| “Which node is the loop header?” | Back edge when header dominates edge source | Natural-loop detection, handling irreducible CFGs |
| “Which branch decides whether a statement runs?” | Uses CFG and dominator structure as context | Post-dominators and control dependence |
| “Can untrusted data reach the sink?” | Identifies mandatory checkpoints on paths to the sink | Taint analysis, aliasing, side effects, call graph, and exact sanitizers |
| “Is a warning a false positive?” | Proves paths must or cannot pass through a node | Evidence of conditions, types, contracts, and state at the sink |
| “Can an instruction be hoisted before a branch?” | Checks path structure and relevant definitions | Data dependencies, side effects, exceptions, observability |

In short, dominance is a **statement about position on paths**, and does not itself prove a variable is non-`null`, an assignment has no side effects, or a security call is valid.

This is also how to interpret static analysis results responsibly: never say “the rule flagged wrongly” solely because you see a check line above; verify **the exact CFG node, branch, and symbol**. Conversely, zero warnings does not guarantee the tool modeled every path or relevant library.

## 12. Practice Algorithm for Finding `idom` and Frontier

After computing `Dom(n)`, `idom(n)` can be found by inspecting strict dominators of `n`. `idom(n)` is the **nearest** strict dominator: every other strict dominator of `n` dominates `idom(n)`.

For `B5`:

```text
StrictDom(B5) = {B0, B1, B4}
B0 dom B1, B1 dom B4
=> idom(B5) = B4
```

For `B4`:

```text
StrictDom(B4) = {B0, B1}
B0 dom B1
=> idom(B4) = B1
```

To practice computing the dominance frontier without implementing a compiler, follow these steps:

1. For each node `y` with **two or more predecessors**, examine each predecessor `p`.
2. For a candidate `d`, check `d dom p`.
3. If `d` **does not strictly dominate y**, add `y` to `DF(d)`.
4. For CFGs with loops, also check loop-header back-edge targets as frontier points; the definition does not apply only to visibly two-branch joins.

For `B4` with predecessors `B2` and `B3`:

| Candidate `d` | `d dom B2` or `d dom B3`? | `d strict-dom B4`? | `B4 ∈ DF(d)`? |
| --- | --- | --- | --- |
| `B0` | Yes | Yes | No |
| `B1` | Yes | Yes | No |
| `B2` | Yes, via `B2` | No | Yes |
| `B3` | Yes, via `B3` | No | Yes |

In graphs without other special edges, this matches `DF(B2) = DF(B3) = {B4}`. The table lets you check mechanically instead of visually guessing join points on a diagram.

## 13. Full Practice with Java and Static Analysis Tools

### 13.1. Prepare a Java File with Two Scenarios

Create `DominanceLab.java`:

```java
public final class DominanceLab {
    private DominanceLab() {}

    static int finalPrice(int amount, boolean premium) {
        int price;
        if (premium) {
            price = amount - 10;
        } else {
            price = amount;
        }
        return Math.max(price, 0);
    }

    static int safeLength(String input) {
        if (input == null) {
            return 0;
        }
        return input.length();
    }

    static int unsafeLength(String input) {
        if (input == null) {
            System.out.println("missing");
        }
        return input.length();
    }

    public static void main(String[] args) {
        System.out.println(finalPrice(50, true));  // 40
        System.out.println(finalPrice(50, false)); // 50
        System.out.println(safeLength(null));      // 0
        // unsafeLength(null); // Uncomment to observe NPE
    }
}
```

With the JDK installed:

```bash
javac DominanceLab.java
java DominanceLab
javap -c -p DominanceLab
```

The first two commands compile and run the example; `javap` lets you inspect bytecode branching instructions. Bytecode offsets may vary across compiler versions; when drawing a CFG from bytecode, use actual branch targets and fall-through flow rather than guessing from Java line numbers.

### 13.2. Lab Worksheet

**Task 1 — Build CFG.** Draw the CFG of `finalPrice` with entry, condition, two assignment blocks, join point, and exit. Label every edge and edge condition.

**Task 2 — Compute dominance.** Build the `Dom(n)` and `idom(n)` table for the blocks; verify using the predecessor-intersection equation. Explain why neither assignment block dominates the `return` point.

**Task 3 — SSA.** Write `price_1`, `price_2`, and `price_3 = phi(...)` at the valid location. Specify the condition under which each operand is selected.

**Task 4 — Find the real guard.** Draw CFGs for `safeLength` and `unsafeLength`; for each `length()` call, state whether the check node dominates the call, then add true/false edge info to infer nullness at the call.

**Task 5 — Loops.** Construct the CFG of `sumPositive` from Section 6, find the back edge and natural-loop node set. State clearly why the body does not dominate the `return` statement after the loop.

**Task 6 — Read tool output.** If PMD, Error Prone, SpotBugs, or another Java analyzer is enabled in the project, run it with **its active configuration** on the example or corresponding module. Record tool name, version, scope, rule ID, and locations of warnings **that actually appear**. Compare a warning against your own CFG; if the tool reports nothing, note current limitations/ruleset rather than fabricating warnings or rule IDs.

**Task 7 — Reproducibility.** When integrating scanning into IDE/build/CI, record JDK, tool version, classpath, rule set, commit, and handling of generated code. Compare reports across environments only when scope and configuration match.

### 13.3. Completion Criteria

| Criterion | Evidence of Meeting Requirement |
| --- | --- |
| Accurate CFG | Includes entry, exit, true/false edges, and join point |
| Dominators | Correctly computes `Dom(B4) = {B0,B1,B4}` on the sample CFG |
| Immediate dominator | Correctly draws tree edges `B1 → B4` and `B4 → B5` |
| Loops | Identifies back edge by the header-dominates-source rule |
| SSA/frontier | Places `φ` at the join point and attaches operands per predecessor |
| Guard/nullness | Distinguishes “check dominates use” from “path reaching use guarantees non-null” |
| Tool warning | Provides actual configuration, path, and evidence for classification |

## 14. Common Mistakes

1. **Confusing dominance with source-code order:** appearing on an earlier line does not mean lying on every path to a later line.
2. **Confusing CFG and dominator tree:** tree parent–child edges represent mandatory-waypoint relations, not direct control-transfer edges.
3. **Assuming the true branch dominates the join point:** when the false branch also reaches the join, the true branch does not dominate it.
4. **Using the presence of a check as proof of safety:** you must inspect which branch continues and which data state it carries.
5. **Forgetting the 0-iteration loop case:** the loop body is not guaranteed to have executed before statements after the loop.
6. **Omitting exceptional edges:** a call can throw an exception and alter paths, especially with `try`/`finally`.
7. **Thinking `φ` executes like a Java method:** `φ` is an IR merge notation used when building SSA.
8. **Labeling an ununderstood warning as a false positive:** you must have evidence that the dangerous path is infeasible or the effect is excluded.
9. **Reasoning across methods using only a local CFG:** overrides, callbacks, reflection, and external libraries require call graphs/corresponding models.

## 15. Self-Check Questions

1. If `A` precedes `B` in a Java file, what condition suffices to say `A dom B` on the CFG? Which `if/else` case serves as a counterexample?
2. Why is `Dom(entry) = {entry}`, and why does `Dom(n)` always contain `n` for reachable nodes?
3. In the diamond CFG, do `B2` and `B3` dominate `B4`? Which node is `idom(B4)`?
4. When is an edge `u → v` considered a back edge under dominance, and what does it indicate about a natural loop?
5. Why does `if (text == null) return;` typically guard `text.length()`, whereas `if (text == null) log();` does not?
6. Why cannot `price_1` from one branch directly replace `price_3 = phi(...)` at the SSA join point?
7. Which node does `DF(B2)` contain in the `finalPrice` CFG? What does it tell us about where values from branches meet?
8. How does dominance differ from post-dominance in path direction? When early `return`s and exceptions exist, what must you clarify?
9. A null check dominates a call on an object field, yet the warning is still valid: which assumptions about symbols, aliases, side effects, or concurrency must be checked?
10. When IDE and CI reports differ, which differences in CFG, bytecode, dependencies, rule sets, and versions should be verified first?

**Key takeaway:** `d dom n` means **every path from entry to `n` must pass through `d`**. This is a **path-structure** guarantee; reasoning accurately about values, safety, or vulnerabilities also requires information about **selected branches, data, symbols, side effects, and the program model**. Combining dominance with CFGs, SSA, and data-flow analysis gives you a solid basis for reading and verifying static analysis warnings in Java projects.
