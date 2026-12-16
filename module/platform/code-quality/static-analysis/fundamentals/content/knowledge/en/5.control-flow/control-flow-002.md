# Basic Blocks and Straight-Line Instruction Sequences

## Learning Objectives

In Java static analysis, to understand a warning about a program branch, a potentially `null` value, or data reaching an SQL command, you first need to know **which paths the program can take**. A control-flow graph (*CFG*) describes those paths. A **basic block** is a fundamental building block of a CFG.

After this lesson, you will be able to:

- Precisely define **straight-line sequences** and **basic blocks**, including cases where a block ends with a branching instruction.
- Identify **leaders** (block-starting instructions), partition an intermediate code snippet into basic blocks, and connect them with CFG edges.
- Explain the types of outgoing flows: sequential, conditional branch, unconditional jump, loop, `return`, and exception.
- Relate basic blocks in Java source code to bytecode instructions; understand why a single source expression can produce multiple blocks.
- Use CFGs and data flow to explain static analysis warnings, while recognizing model limitations and the potential for *false positives*.

This topic belongs to the **Control Flow** section of the Java source and bytecode static analysis module. Examples are illustrated with three-address-like pseudocode to focus on control-flow structure, then compared against JVM bytecode.

## 1. What Is a Straight-Line Sequence?

A **straight-line sequence** consists of operations executed in order from top to bottom along a normal execution path, with no path-selection point in the middle of the sequence.

Example:

```java
int base = 100;
int tax = base / 10;
int total = base + tax;
System.out.println(total);
```

In a model that only considers **normal control flow**, the assignments and addition/division above can be placed in one block, provided the model does not treat the `println` call or potential exceptions as separate split points.

However, consider this snippet:

```java
int fee = 0;
if (subtotal < 100) {
    fee = 15;
}
return fee;
```

The instruction `fee = 15` is **not always executed** after `fee = 0`: the condition `subtotal < 100` determines whether execution enters this branch. Therefore, when building a CFG, all these instructions cannot be placed into a single basic block.

Crucially, a block can contain multiple consecutive instructions, but **must not contain a branch point in the middle**. If there is a branch, it occurs at the end of the block.

## 2. Basic Block: One Entry Point, One Exit Point

A **basic block** is a **maximal** consecutive sequence of instructions in the representation under consideration such that:

1. Normal control flow **can only enter at the first instruction**; no edge jumps directly into the middle of the block.
2. If block execution begins and no abnormal control transfer occurs, the block's instructions execute in order; **no branch leaves the block before the last instruction**.
3. The block is **maximal** under the two constraints above: no adjacent instruction can be appended while preserving those conditions.

The phrasing “one entry point, one exit point” is easily misunderstood. **One exit point** means *the block termination point is at the end*, not that the block has only one **outgoing edge**. If the last instruction is `if`, the block can have **two successor edges** (true branch and false branch). With `switch`, a block can have many outgoing edges.

| Situation | How Many Normal Outgoing Edges Can the Block Have? | Notes |
| --- | --- | --- |
| Ends with a normal assignment/instruction, followed by another instruction | 1 | **Fall-through** to the next block |
| Ends with a conditional branch `if` | Up to 2 | True/false branches; may lead to the same target in some representations |
| Ends with `goto` | 1 | Goes only to the jump target |
| Ends with `switch` | Potentially many | Depends on branch values; multiple branches can share a target |
| Ends with `return` | 0 | Leaves the method along normal flow |
| Ends with `throw` | 0 in a normal-flow-only CFG | Exception-aware CFGs may have an edge to a handler or exceptional exit node |

**Basic blocks depend on the representation and granularity of the CFG.** If a CFG models exceptional edges from an instruction that can throw an exception, the builder may split the block right at that instruction, even if the source code has no `if` or `goto`.

### 2.1. Basic Blocks Differ from Curly-Brace Blocks `{ ... }`

In Java, curly braces create a **syntactic block**, used to group statements and define variable scope. It does not automatically correspond to a basic block in a CFG.

```java
{
    int x = 1;
    if (enabled) {
        x = 2;
    }
    use(x);
}
```

The entire code lies inside one outer pair of braces, yet there is branching at `if`. Conversely, a basic block at the bytecode level can contain instructions originating from several different Java statements. You should not rely on indentation or curly braces to partition a CFG.

## 3. Rules for Identifying Block Leaders

To partition an instruction list into basic blocks, we can use the classic algorithm on a **sequential intermediate representation** (e.g., three-address code):

1. **The first instruction** of the snippet/method being analyzed is a leader.
2. **The target instruction** of any conditional or unconditional jump instruction is a leader.
3. **The instruction immediately following** a control-transfer instruction (`if`, `goto`, `return`, `throw`, etc.) is a leader if it exists. Such an instruction might be unreachable along normal flow, but still needs a boundary if present in the instruction list.
4. If using an **exception-aware CFG**, add the entry points of exception handlers and any boundaries needed to represent exceptional edges.

After marking all leaders, **each block starts at a leader and extends up to just before the next leader** or to the end of the segment under analysis.

This rule is intended for **an instruction list with explicit jump targets**. In Java source code, a short-circuit expression, a loop, or a `switch` statement can lower into multiple jump instructions. Therefore, to partition blocks mechanically, we usually start from an AST lowered into CFG/IR or from bytecode, rather than merely counting source lines.

### 3.1. Why Is the Instruction Immediately After a Branch a Leader?

Consider:

```text
01  if condition goto L1
02  x = 10
03  y = x + 1
04  L1: return y
```

If we did not split at `02`, the path when `condition` is true would skip part of the instructions inside the block, violating the “enter at the start, no jumping into/out of the middle” property. Jump targets and fall-through positions must be boundaries.

The example above is only for explaining leader positions; the variable `y` might be uninitialized on the jump path to `L1`. In Java source, if a local variable is used that way, the compiler may reject it under *definite assignment* rules. Block partitioning still applies to general IR and can reveal the very path causing the issue.

## 4. Step-by-Step Block Partitioning: Shipping Fee Example

Assumed specification: default shipping fee is 0; if the order subtotal is under 100, add a base fee of 15; if priority shipping, add 5 more.

### 4.1. Initial Java Code

```java
static int shippingFee(int subtotal, boolean priority) {
    int fee = 0;

    if (subtotal < 100) {
        fee = 15;
    }

    if (priority) {
        fee += 5;
    }

    return fee;
}
```

This code has two independent `if` statements, so the branches can combine in four cases.

### 4.2. Lowering to Labeled Pseudocode Instructions

For analysis, suppose the tool generates three-address-style IR as follows. **This is pseudocode**, not exact `javac` bytecode output.

```text
01  fee = 0
02  if subtotal >= 100 goto L_priority
03  fee = 15
04  L_priority: if priority == false goto L_return
05  fee = fee + 5
06  L_return: return fee
```

The condition on line 02 has been **inverted** relative to `subtotal < 100` in Java to jump straight past the fee assignment when the subtotal is large enough. Reversing the branch direction **does not change behavior**.

### 4.3. Marking Leaders

- Line **01**: first instruction.
- Line **04**: target `L_priority` of the branch at line 02.
- Line **06**: target `L_return` of the branch at line 04.
- Line **03**: instruction immediately following the branch at line 02.
- Line **05**: instruction immediately following the branch at line 04.

Thus the set of leaders is **{01, 03, 04, 05, 06}**.

### 4.4. Grouping into Basic Blocks

| Block | IR Lines | Content | How Control Exits the Block |
| --- | --- | --- | --- |
| **B1** | 01–02 | `fee = 0`; check `subtotal >= 100` | True → B3; false → B2 |
| **B2** | 03 | `fee = 15` | Fall-through → B3 |
| **B3** | 04 | Check `priority == false` | True → B5; false → B4 |
| **B4** | 05 | `fee = fee + 5` | Fall-through → B5 |
| **B5** | 06 | `return fee` | Returns, no normal successor |

Corresponding CFG diagram:

```mermaid
flowchart TD
    Entry([Entry]) --> B1["B1: fee = 0<br/>if subtotal >= 100"]
    B1 -->|True| B3{"B3: priority == false?"}
    B1 -->|False| B2["B2: fee = 15"]
    B2 --> B3
    B3 -->|True| B5["B5: return fee"]
    B3 -->|False| B4["B4: fee = fee + 5"]
    B4 --> B5
    B5 --> Exit([Exit])
```

In the diagram, node B3 is drawn as a diamond for readability of the condition, but **B3 is still a basic block**, just like B1, B2, B4, and B5.

### 4.5. Checking Each Path

| `subtotal` | `priority` | Path Through Blocks | Returned Fee |
| --- | --- | --- | --- |
| 120 | `false` | B1 → B3 → B5 | 0 |
| 120 | `true` | B1 → B3 → B4 → B5 | 5 |
| 80 | `false` | B1 → B2 → B3 → B5 | 15 |
| 80 | `true` | B1 → B2 → B3 → B4 → B5 | 20 |

The paths show the difference between a **block** and an **instruction**: B1 has two instructions, but always executes both when entered along a normal path; B3 has one conditional instruction and decides which block comes next. No edge jumps straight into the middle of B1.

## 5. Edge Types in a CFG

A CFG is commonly written as **G = (V, E)**, where:

- **V**: set of nodes, each node typically representing a basic block; sometimes `Entry` and `Exit` nodes are added.
- **E**: set of directed edges representing possible control transfer from one block to another.

An edge means there is a **modeled control-transfer relationship**; it does not guarantee that every arbitrary sequence of edges is a **feasible** execution path with real data.

| Edge Type | Typical Instruction / Source | Meaning |
| --- | --- | --- |
| **Fall-through** | End of block with no jump leaving the stream | Executes the next block in order |
| **True/false** | `if`, comparison | Selects one of two targets based on the condition |
| **Unconditional** | `goto` in IR/bytecode | Always transfers to the jump target |
| **Back edge** | Jump instruction back to a loop condition | Creates a cycle in the CFG |
| **Exit** | `return` | Returns to caller; may connect to a synthetic exit node |
| **Exceptional** | `throw`, array access, call that may throw an exception | Goes to handler or exceptional exit, if the CFG represents exceptions |

A **predecessor** of block B is a block with an edge going to B; a **successor** is a block to which B has an outgoing edge.

In the shipping fee example, B3 has two predecessors: B1 and B2. This is a **join point**: information about `fee` can arrive from multiple paths.

## 6. Loops: Basic Blocks Remain Straight, but the CFG Has Cycles

A **basic block does not itself contain control loops**: instructions inside execute sequentially until the end of the block. However, **edges between multiple blocks** can form cycles, causing the same block to be entered multiple times.

Consider a method summing positive elements:

```java
static int sumPositive(int[] values) {
    int total = 0;
    int i = 0;

    while (i < values.length) {
        int current = values[i];
        if (current > 0) {
            total += current;
        }
        i++;
    }

    return total;
}
```

Assume `values` is non-`null` and consider normal flow. It can be lowered to IR:

```text
01  total = 0
02  i = 0
03  L_test: if i >= length(values) goto L_end
04  current = values[i]
05  if current <= 0 goto L_next
06  total = total + current
07  L_next: i = i + 1
08  goto L_test
09  L_end: return total
```

### 6.1. Leader Set and Blocks

The leader set is **{01, 03, 04, 06, 07, 09}**.

| Block | Lines | Successors |
| --- | --- | --- |
| **B1** | 01–02: initialization | B2 |
| **B2** | 03: loop condition check | B6 if no elements left; B3 if elements remain |
| **B3** | 04–05: read element, check positive | B5 if non-positive; B4 if positive |
| **B4** | 06: add to total | B5 |
| **B5** | 07–08: increment index, jump back to condition | B2 |
| **B6** | 09: return | No normal successor |

```mermaid
flowchart TD
    Entry([Entry]) --> B1["B1: total = 0; i = 0"]
    B1 --> B2{"B2: i >= length?"}
    B2 -->|True| B6["B6: return total"]
    B2 -->|False| B3{"B3: current = values[i]<br/>current <= 0?"}
    B3 -->|True| B5["B5: i++; goto L_test"]
    B3 -->|False| B4["B4: total += current"]
    B4 --> B5
    B5 -->|Back| B2
    B6 --> Exit([Exit])
```

The edge **B5 → B2** goes back to the loop check point. In typical structured loop contexts, we call this a **back edge**. During data analysis, the analyzer must merge information from B1 (first entry) and B5 (iterations) at B2.

### 6.2. Why Do Loops Make Analysis Harder?

The value of `total` can change on each iteration; you cannot simply simulate once and conclude for all array lengths.

Static analysis tools typically compute a **fixed point** for abstract state: repeatedly propagating information along edges and merging until no further required changes occur. Some abstract domains require **widening** to converge when value sequences can grow without bound in the model.

This differs from “running the loop mentally” with a few sample values: the analyzer attempts to describe the set of states over **arbitrarily many iterations**, within the capabilities and assumptions of the model.

**Execution note:** if `values == null`, reading `values.length` can throw a `NullPointerException`. If length and index are not inferred accurately in another variant, reading `values[i]` can also cause an array bounds error. The normal-flow-only CFG above does not yet draw these exceptional edges.

## 7. Basic Blocks of Java Source vs. Bytecode

Tools can build CFGs from source code ASTs, from intermediate code after lowering control structures, or from **JVM bytecode** in `.class` files. Results may not have the exact same number of blocks due to different representation choices.

### 7.1. Minimal Bytecode Example

Consider the source code:

```java
static int baseFee(int subtotal) {
    int fee = 0;
    if (subtotal < 100) {
        fee = 15;
    }
    return fee;
}
```

An **illustrative bytecode sequence with syntax like `javap -c` output** could be:

```text
0:  iconst_0
1:  istore_1
2:  iload_0
3:  bipush       100
5:  if_icmpge    11
8:  bipush       15
10: istore_1
11: iload_1
12: ireturn
```

The offsets and instruction generation are **valid illustrative examples**, not a guarantee of the exact bytecode across every compiler version.

- `iconst_0` pushes the value 0 onto the operand stack; `istore_1` stores it into local variable `fee`.
- `iload_0` and `bipush 100` push the two integers onto the stack.
- `if_icmpge 11` pops two integers from the stack, compares them, and jumps to offset 11 if `subtotal >= 100`.
- If the condition is false, the instructions at offsets 8 and 10 write `fee = 15`.
- `iload_1` loads the result so `ireturn` returns it.

By the leader rules:

| Bytecode Block | Offsets | Why Split Here? |
| --- | --- | --- |
| **B1** | 0, 1, 2, 3, 5 | Offset 0 is entry; offset 5 ends with a conditional branch |
| **B2** | 8, 10 | Offset 8 is the instruction after the branch (fall-through) |
| **B3** | 11, 12 | Offset 11 is the target of `if_icmpge` and join point before `ireturn` |

The CFG is **B1 → B2 → B3** on the `subtotal < 100` path and **B1 → B3** on the `subtotal >= 100` path.

Here `if_icmpge` is an **explicit JVM control instruction**. High-level expressions such as `if`, `while`, `&&`, or `?:` in Java are typically lowered into sequences of stack operations and conditional instructions.

### 7.2. Branches Can Exist Even Without `if` in Source Code

Example of the short-circuit `&&` operator:

```java
static boolean permitted(String role, boolean enabled) {
    return enabled && role.startsWith("ADMIN");
}
```

If `enabled == false`, Java **does not evaluate** `role.startsWith("ADMIN")`. Only if `enabled == true` is the right-hand side called. Therefore, the CFG must model two paths, even though the source code has only a single `return` statement.

If `role == null`, `enabled == false` safely returns `false`, whereas `enabled == true` can throw a `NullPointerException`. Static analysis must examine **path conditions** to evaluate dereference warnings, not merely look for the `if` keyword.

## 8. Exceptions: The Boundary of “Sequential Execution”

In Java, even a seemingly straight-line statement can terminate abnormally:

```java
static int lookup(int[] values, int index) {
    int selected = values[index];
    int doubled = selected * 2;
    return doubled;
}
```

Along **normal flow**, the array read, multiplication, and return can sit in a linear sequence. However, the operation `values[index]` can throw `NullPointerException` or `ArrayIndexOutOfBoundsException`. When that happens, the multiplication and `return` will not execute.

Therefore, you must ask: **which edge types is the CFG considering?**

- **Normal CFG:** models branches and terminations along normal flow. It is suitable for initially understanding structure, but cannot show every abnormal exit.
- **Exceptional CFG:** adds edges from instructions that can throw exceptions to matching `catch`/handlers or exceptional exit nodes. For each basic block to preserve its linear property under this model, the tool may have to **split blocks before/after instructions that can throw**.
- **Interprocedural CFG:** if you want to follow control flow into called methods, you need information about call/return, a call graph, or method summaries; an intraprocedural CFG does not automatically expose the internals of every call.

Consider `try/catch`:

```java
static int safeRead(int[] values, int index) {
    try {
        return values[index];
    } catch (ArrayIndexOutOfBoundsException ex) {
        return -1;
    }
}
```

Exception-level analysis needs a path to the handler for `ArrayIndexOutOfBoundsException`. However, if `values == null`, a `NullPointerException` occurs, which is **not caught by the `catch` above**, so it can still exit abnormally.

For security and safety analysis, “no branches in source code” must never be taken as proof of “cannot fail before reaching the end of the block.”

## 9. Basic Blocks Are Where Data Flow Is Computed

Once a CFG is built, the analyzer typically associates **abstract state** with the entry and exit points of each block:

- `IN[B]`: information arriving **before** executing block B.
- `OUT[B]`: information **after** applying the instructions inside block B.
- `F_B`: the **transfer function** of block B, summarizing the effect of the instructions inside.

For a **forward data-flow analysis**, this can be expressed conceptually as:

```text
IN[B]  = merge(OUT[P] for every predecessor P of B)
OUT[B] = F_B(IN[B])
```

The `merge` operation depends on the property being sought: a **may analysis** typically unions information from multiple paths; a **must analysis** uses the corresponding meet/intersection rule and cannot arbitrarily use the same merge operator.

### 9.1. Illustration at a Join Point

Returning to the shipping fee example:

```text
B1: fee = 0
B2: fee = 15
B3: if priority == false goto B5
```

B3 can receive `fee = 0` from B1 or `fee = 15` from B2. At the start of B3, a sufficiently precise value domain can retain the set **{0, 15}**. A simple **interval analysis** might merge this into **[0, 15]**, which is wider than the true set of values.

Warnings generated from approximated state can include a state that is actually **infeasible**, leading to *false positives*. Yet omitting a valid predecessor can cause *false negatives*. Therefore, constructing accurate CFG block boundaries and edges is the foundation for reliable analysis results.

### 9.2. `null` Guards and Path-Sensitive Warnings

```java
static boolean hasBearerPrefix(String token) {
    if (token == null) {
        return false;
    }
    return token.startsWith("Bearer ");
}
```

The CFG has an early-exit branch at `return false` and a continuation branch to `startsWith`. On the **continuation branch**, the condition `token != null` has been established.

A **path-sensitive** analyzer can use this guard to eliminate the `NullPointerException` warning at `startsWith`. An analyzer that loses conditional information when merging branches may over-warn. However, actual behavior and precision depend on how each tool is implemented.

### 9.3. CFGs Also Support Other Analyses

| Analysis | Information Based on Blocks/Edges | Application |
| --- | --- | --- |
| **Reachability** | Does the block have a path from entry? | Finding unreachable code in the model |
| **Definite assignment** | Is a variable assigned on every path before use? | Java compile-time checking |
| **Nullness** | Can a variable be `null` at a dereference site? | NPE warnings |
| **Taint tracking** | Which path carries data from an untrusted source to a sink? | Detecting SQL injection, command injection risks |
| **Liveness** | Is the current value still read before being overwritten? | Supporting optimization or detecting redundant assignments |
| **Dominance** | Does every path from entry to B pass through A? | Supporting SSA, phi placement, loop analysis |
| **Path coverage** | Which branches/edges do tests execute? | Designing suitable test cases |

A CFG describes **control-transfer possibilities**, and does not itself carry semantics like “this SQL statement is safe” or “this formula is business-correct.” For security or correctness analysis, data models, API contracts, and the rules to check are also required.

## 10. Common Mistakes When Partitioning Basic Blocks

| Misconception | Correct Understanding |
| --- | --- |
| “Every pair of curly braces `{ }` is a basic block.” | Syntactic blocks and CFG blocks have different roles; one syntactic block can contain multiple basic blocks. |
| “A block has one exit point so it has only one successor.” | A conditional instruction **at the end of a block** can lead to two successors; `switch` can have even more. |
| “After `goto`, all subsequent instructions belong to the same block.” | The next instruction must start another block if it exists; that block may be unreachable along normal flow. |
| “A loop is one basic block.” | A loop is usually multiple blocks connected by a **back edge**. |
| “No `if` means no branching.” | Short-circuit operators, ternary operators, `switch`, exceptions, and bytecode can all create different paths. |
| “A CFG edge means the path definitely executes.” | An edge is usually a **modeled possibility**; it may be infeasible due to data conditions. |
| “No warnings on the CFG means the code is safe.” | It also depends on rules, path sensitivity, exceptions, modeled libraries, and business requirements. |
| “A basic block always contains multiple instructions.” | A block can contain just **one instruction**, such as `return` or a condition check. |

### 10.1. What About an Instruction After `return`?

In general IR, an instruction appearing after `return` (if present) must start a separate block per the leader algorithm, though it may be an **unreachable block**. In Java source code, constructs containing statements guaranteed to be unreachable are rejected by `javac` under *unreachable statements* rules. Therefore, one must not assume every illustrative IR instruction sequence is a valid Java source program.

### 10.2. False Warnings Due to an Overly Conservative Graph

An initial CFG may keep both edges of an `if` even when the condition cannot actually be false under an invariant. Path-insensitive analysis can merge values originating from mutually exclusive branches and report an impossible bug.

When encountering a warning, trace back **the edges and preconditions that form the path to the error site**. Do not suppress simply because “this case rarely happens”; either prove the path is infeasible or fix the root cause.

## 11. Application in Java IDEs, Builds, and CI

Basic blocks and CFGs are usually **internal mechanisms**; developers rarely need to draw them manually for every method. Still, understanding the structure helps read tool diagnostics:

1. **IDE:** when seeing a `Possible null dereference` warning, check which branch makes the value potentially `null`, and whether a guard lies on **every path reaching** the operation.
2. **Build:** source-analysis tools can build CFGs from AST/IR; bytecode-analysis tools like SpotBugs require compilation into `.class` files first. Tool choice must match the kind of bugs to check.
3. **CI:** link reports to rule ID, file, line, and data path if available. Focus on new findings and issues with clear consequences; do not treat every warning as definitive proof.
4. **Review:** when modifying a branch, inspect the new path, old path, and early-exit cases; add tests for critical branches.
5. **Security:** check flows from untrusted sources to sinks; a `null` check guard does not replace SQL parameterization, access control checks, or business constraints.

Common Maven command example:

```bash
mvn -B clean verify
```

The command above **does not automatically activate** every analyzer. Plugins such as SpotBugs or PMD must be declared and bound to appropriate goals in `pom.xml`/the CI pipeline. Checker findings should be verified against actual behavior when fixing bugs, rather than just tuning thresholds to turn the build green.

## 12. Practice Exercises

### Exercise 1 — Finding Leaders and Partitioning Blocks

Given the IR:

```text
01  x = 0
02  if flag goto L_true
03  x = 1
04  goto L_end
05  L_true: x = 2
06  L_end: return x
```

**Task:** identify the leaders, basic blocks, and CFG edges.

**Suggested solution:**

- Leaders: **01** (entry), **03** (after conditional jump), **05** (target `L_true`; also after `goto`), **06** (target `L_end`).
- **B1 = {01, 02}**, **B2 = {03, 04}**, **B3 = {05}**, **B4 = {06}**.
- Edges: B1 → B3 when `flag` is true; B1 → B2 when false; B2 → B4; B3 → B4.
- B4 returns, so it has no normal successor.

Check: `flag = true` returns 2; `flag = false` returns 1. No edge jumps into the middle of a block.

### Exercise 2 — Loops and Back Edges

Given the pseudocode:

```text
01  i = 0
02  L_test: if i >= limit goto L_exit
03  process(i)
04  i = i + 1
05  goto L_test
06  L_exit: return
```

**Question:** which lines are leaders? Which edge forms the loop?

**Suggested solution:** leaders are **01, 02, 03, 06**. Blocks: B1 = {01}, B2 = {02}, B3 = {03, 04, 05}, B4 = {06}. B3 → B2 is the back edge; B2 → B3 when `i < limit`, B2 → B4 when `i >= limit`. If modeling the possibility that `process(i)` throws an exception, B3 may need to be split into smaller blocks.

### Exercise 3 — Short-Circuit Branch and Dereference

```java
static boolean isValid(String text, boolean required) {
    return !required || text.length() > 0;
}
```

**Question:** when is `text.length()` executed? If `text == null`, do all calls throw `NullPointerException`?

**Suggested solution:** `||` is a short-circuit operator. When `required == false`, `!required` is `true` and the right-hand side is **not** evaluated. When `required == true`, `text.length()` is called and can throw an NPE if `text == null`. The CFG must preserve the distinction between the two paths. To fix, confirm the contract: whether a `null` string is invalid or allowed in certain cases.

### Exercise 4 — Data-Flow Analysis at a Join Point

At the start of a block B there are two predecessors. The first path gives `value = 0`, the second path gives `value = 10`.

**Question:** what is the exact value set at B if there are no further modifications? What might a simple interval analysis describe it as? Why does this difference matter?

**Suggested solution:** the exact set is **{0, 10}**; the interval **[0, 10]** also includes values 1…9. Interval approximation is convenient, but can lose precision and lead to warnings on states that never occur.

## 13. Key Takeaways to Remember

- **A basic block is a maximal sequence of instructions** with one entry point at the start and no branching before the last instruction; the last instruction **can** have multiple successors.
- Partition blocks by finding **entry**, **jump targets**, and **instructions after control-transfer instructions**; add exception boundaries when the model requires them.
- **CFG = basic blocks + edges**; branches, loops, `return`, and exceptions determine the shape of the graph.
- **Java curly braces are not basic blocks.** Short-circuit expressions can create branches even without a visible `if`.
- In static analysis, state flows along CFG edges, is **merged at join points**, and is updated by instructions within blocks. This is the foundation of nullness, taint, reachability, and many optimization analyses.
- A CFG is a **model**: you must understand whether it accounts for exceptions, calls, and infeasible paths before drawing conclusions from a warning.

A practical way to think when inspecting Java code is: **where can control branch → which instructions always run together → which block does each branch lead to → which states can reach the point to check**. Mastering these four questions will help you read static analysis warnings accurately and design tests for important branches.
