# Control-Flow Graphs (CFG), Nodes, Edges, Entry, and Exit

When reading Java code, humans see statements like `if`, `while`, `return`, or `try/catch` and mentally picture the order in which the program can execute them. A static analysis tool needs to represent that order explicitly. A **Control-Flow Graph** (**CFG**) is the structure that enables the tool to represent the possible execution steps within a method and the transitions between them.

This lesson belongs to the **Control Flow** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The CFG is the foundation for data-flow analysis, abstract interpretation, unreachable code detection, detecting `NullPointerException` risks, resource leaks, and many quality or security rules. Understanding CFGs also helps developers read the execution paths that Java tools present in the IDE, build, and CI, and recognize when a warning comes from an infeasible path.

## 1. What Is a CFG and What Problem Does It Solve?

A CFG is commonly denoted as a directed graph `G = (V, E)`, where:

- `V` is the set of **nodes**: a node can represent an instruction, a statement, a conditional expression, or a **basic block** consisting of multiple instructions executed sequentially.
- `E` is the set of **directed edges**: an edge `u → v` represents the possibility of the program transferring control from node `u` to node `v`.
- **Entry** is the starting point for examining the method or analysis scope.
- **Exit** is the termination point of the flow within that scope. A tool may use a synthetic exit node or distinguish between normal and exceptional exits.

A CFG answers the question **“where can execution go next?”**. The graph alone is not enough to answer **“what value does a variable currently hold?”**; to conclude that, the tool must combine information about assignments, conditions, calls, and data-flow analysis.

~~~mermaid
flowchart TD
    EN([Entry]) --> A["Statement A"]
    A --> D{"Condition?"}
    D -->|True| B["Statement B"]
    D -->|False| C["Statement C"]
    B --> J["Join point"]
    C --> J
    J --> EX([Exit])
~~~

In the graph above, from the condition node there are two edges corresponding to the `true` and `false` outcomes. After the two branches, control merges back at the same point. This is a conceptual model; the actual level of detail depends on the tool.

### How Does a CFG Differ from Source Code, AST, and Call Graph?

| Representation | What It Makes Explicit | What Cannot Be Concluded from It Alone |
| --- | --- | --- |
| **Source code / AST** | Structure of declarations, expressions, `if`, `while`, `return`, and syntactic relationships | How all execution paths are connected together |
| **CFG** | Which node can execute after which node; branches, loops, method exits | Exact variable values or whether every path is feasible |
| **Call graph** | Which method can call which method | Sequence of statements inside each method |
| **Data-flow facts** | At a node, whether a variable may be `null`, uninitialized, `tainted`, etc. | Not an independent control structure; usually computed *over* the CFG |

CFG analysis is typically performed **intraprocedurally**. Interprocedural analysis can combine multiple CFGs with call/return relationships and library models.

## 2. A Java Example from Source Code to CFG

Consider the method:

~~~java
public static int reward(int score) {
    int level = 0;
    if (score >= 80) {
        level = 2;
    } else {
        level = 1;
    }
    if (level == 2) {
        return 100;
    }
    return level * 10;
}
~~~

Behavior of the method: if `score >= 80`, assign `level = 2` and return `100`; otherwise assign `level = 1` and return `10`.

A CFG at the statement or small-block level can be represented as follows:

~~~mermaid
flowchart TD
    ENTRY([Entry]) --> N1["N1: level = 0"]
    N1 --> D1{"D1: score >= 80?"}
    D1 -->|true| N2["N2: level = 2"]
    D1 -->|false| N3["N3: level = 1"]
    N2 --> D2{"D2: level == 2?"}
    N3 --> D2
    D2 -->|true| R1["R1: return 100"]
    D2 -->|false| R2["R2: return level * 10"]
    R1 --> EXIT([Exit])
    R2 --> EXIT
~~~

In the diagram, **N** stands for assignment node, **D** for decision (condition) node, and **R** for return node. These labels are illustrative only, not mandatory standard names.

### Identifying Each Component

| Component | Content | Meaning |
| --- | --- | --- |
| `Entry` | Start of method `reward` | Starting point of control flow within the scope under analysis |
| `N1` | `level = 0` | First assignment in the method |
| `D1` | `score >= 80` | Split point into `true` and `false` branches |
| `N2` / `N3` | `level = 2` / `level = 1` | Two execution paths after `D1` |
| `D2` | `level == 2` | Second check after the two branches merge |
| `R1` / `R2` | Two `return` statements | Normal flow termination along different paths |
| `Exit` | Synthetic node | Unifies normal termination paths for convenient analysis |

From `D1` to `D2` there are **two paths**. In the actual program, the path `D1(false) → N3 → D2(true) → R1` is **infeasible**, because `N3` assigns `level = 1`. However, a pure CFG still has the edge `D2 → R1`: that edge is feasible when the program goes through `N2`. This is the difference between a **path visible in the graph** and an **execution path feasible according to variable values**.

### Listing the Edges for Self-Checking

~~~text
Entry -> N1
N1    -> D1
D1    --true--> N2
D1    --false-> N3
N2    -> D2
N3    -> D2
D2    --true--> R1
D2    --false-> R2
R1    -> Exit
R2    -> Exit
~~~

With a different CFG design, `Entry` and `N1` might be merged, or each assignment might be split into multiple intermediate instructions. The invariant to focus on is **the semantics of the control-transfer paths**, rather than expecting the same node count across all tools.

## 3. CFG Nodes: Statements or Basic Blocks?

Node definitions depend on the representation level:

- **Statement level**: one node corresponds to one assignment, one call, or one check.
- **Intermediate instruction / bytecode level**: one node corresponds to one instruction or program point in IR/JVM form.
- **Basic block level**: one node groups a sequence of instructions running sequentially with no incoming branch in the middle and no outgoing branch in the middle.

A **basic block**, as commonly constructed, is a consecutive sequence of instructions with **one entry point at the beginning** and **one exit point at the end**. Except for the entry point, there is nowhere for control to jump into the middle of the block; except for the last instruction, there is nowhere to jump out of the block. Instructions inside the block execute in order when the block is entered normally.

Example:

~~~java
int a = 2;
int b = a + 3;
int c = b * 2;
if (c > 8) {
    System.out.println(c);
}
~~~

The three assignments can be grouped into the same basic block; the condition `c > 8` is typically the end of the block before branching:

~~~text
B1:
    a = 2
    b = a + 3
    c = b * 2
    if (c > 8) goto B2 else B3

B2:
    println(c)
    goto B3

B3:
    end of snippet
~~~

**Note on exceptions:** if the CFG model also includes exceptional edges from operations that can throw exceptions (such as the `println` call or another operation), basic block boundaries may change. The example above intentionally simplifies exception flow to introduce instruction grouping.

### Why Group into Basic Blocks?

For a long sequence of non-branching assignments, a per-instruction CFG creates many linear nodes and edges. Grouping them into blocks keeps the graph smaller, reduces traversal cost, and allows applying a single transfer function to the entire block. When an exact error location at a specific instruction is needed, the tool can still retain the instruction list and position mapping inside the block.

## 4. CFG Edges: Edge Types and Meaning

A CFG is a **directed graph**: `A → B` does not imply `B → A`. An edge indicates a possible control transfer, not a guarantee that the path will be taken with the current data.

| Edge Type | Java Case | Meaning |
| --- | --- | --- |
| **Sequential** (*fall-through*) | One assignment followed by another | Moves to the next instruction or block |
| **True branch** | `if (ready)` with `ready == true` | Enters the `then` branch |
| **False branch** | `if (ready)` with `ready == false` | Skips or enters the `else` branch |
| **Back edge** | `while`, `for` | Goes from the loop body back to the condition or update point |
| **Loop exit** | `break`, false loop condition | Exits the enclosing loop |
| **Skip to next iteration** | `continue` | Goes to the loop update/check point according to the specific construct |
| **Return** | `return` | Ends method execution normally |
| **Exceptional** | `throw` or an instruction that may throw an exception | Goes to a matching handler or an exceptional exit |

Some tools also annotate edges with branch conditions, exception sources, `switch` labels, or calls. Additional annotations help explain paths, but are **not** mandatory properties of the basic CFG definition.

### Edges Are Not Data Relationships

In:

~~~java
int x = 5;
int y = x + 1;
~~~

there is a sequential edge from the assignment to `x` to the assignment to `y`. The relationship that `y` uses the value of `x` is a **data dependency**, inferred from def-use or a data model; a single CFG edge alone is not enough to express that relationship.

## 5. Entry and Exit: One Entry Point, Multiple Ways to Exit

In a typical intraprocedural CFG, **Entry** is a synthetic node representing the start of method execution. For methods with multiple `return` statements, tools often create a **synthetic Exit** receiving edges from normal return paths:

~~~java
static int sign(int value) {
    if (value > 0) {
        return 1;
    }
    if (value < 0) {
        return -1;
    }
    return 0;
}
~~~

~~~mermaid
flowchart TD
    E([Entry]) --> C1{"value > 0?"}
    C1 -->|true| R1["return 1"]
    C1 -->|false| C2{"value < 0?"}
    C2 -->|true| R2["return -1"]
    C2 -->|false| R3["return 0"]
    R1 --> X([Normal exit])
    R2 --> X
    R3 --> X
~~~

A **synthetic Exit** is a convenient modeling technique, not a Java statement generated by the compiler at the end of every method. Another implementation might keep `return` statements as separate terminal nodes, or create terminal nodes for each outcome type.

It is important to distinguish:

- **Normal exit**: the method completes along a normal path, via `return` or by reaching the end of a `void` method.
- **Exceptional exit**: an exception escapes the method without being handled within the scope under analysis.
- **No exit path**: an execution path may loop infinitely or wait indefinitely. A CFG must not arbitrarily add an Exit edge to a loop without an exit path just to make the graph look complete.

In a model with exceptions, a method call can also lead to an `Exceptional exit` even if the source code does not explicitly write `throw` at that location.

## 6. Compound Conditions: One `if` Statement Can Have Multiple Decision Nodes

Consider Java with the `&&` operator:

~~~java
static boolean allowed(User user) {
    if (user != null && user.isActive()) {
        return true;
    }
    return false;
}
~~~

Java uses **short-circuit evaluation**: it only calls `user.isActive()` if `user != null` is true. A detailed CFG needs to reflect this rule:

~~~mermaid
flowchart TD
    EN([Entry]) --> D1{"user != null?"}
    D1 -->|false| F["return false"]
    D1 -->|true| D2{"user.isActive()?"}
    D2 -->|true| T["return true"]
    D2 -->|false| F
    T --> EX([Normal exit])
    F --> EX
~~~

If a tool groups the entire expression `user != null && user.isActive()` into a single condition node, it must still preserve **short-circuit evaluation semantics** at the model/transfer-function level. It cannot assume `isActive()` is always called: doing so could produce a false dereference warning on the `user == null` branch.

With `||`, if the left-hand side is true, the right-hand side is not evaluated. For the conditional expression `condition ? a : b`, the tool must represent that only one of the two expression branches is chosen based on the condition result.

## 7. Loops Create Cycles in the CFG

Consider:

~~~java
static int sumBelow(int limit) {
    int i = 0;
    int sum = 0;
    while (i < limit) {
        sum += i;
        i++;
    }
    return sum;
}
~~~

~~~mermaid
flowchart TD
    E([Entry]) --> INIT["i = 0; sum = 0"]
    INIT --> TEST{"i < limit?"}
    TEST -->|true| BODY["sum += i; i++"]
    BODY --> TEST
    TEST -->|false| RET["return sum"]
    RET --> X([Exit])
~~~

The edge `BODY → TEST` makes the graph **cyclic**. A CFG is not always a DAG (directed acyclic graph). If `limit <= 0` initially, the loop body does not run; if `limit > 0`, the body may repeat multiple times.

### `break` and `continue`

~~~java
static int countValid(int[] numbers) {
    int count = 0;
    for (int i = 0; i < numbers.length; i++) {
        if (numbers[i] < 0) {
            continue;
        }
        if (numbers[i] == 0) {
            break;
        }
        count++;
    }
    return count;
}
~~~

In this `for` loop:

- `continue` transfers control to the update step `i++`, **and then** re-checks `i < numbers.length`.
- `break` exits the loop, transferring to `return count`.
- The normal path after `count++` also goes through the update step `i++` and back to the check.
- Accessing `numbers[i]` can throw an exception, such as `NullPointerException` if the `numbers` parameter is `null`; a model with exceptional edges must reflect this case.

For `while`, `continue` typically transfers control back to the loop condition check; for `do/while`, it leads to the check at the end of the loop. With nested loops and labeled `break`/`continue`, the edge target must correspond to **the exact specified loop**, not simply the innermost one.

### Data-Flow Analysis over Cycles

Loop nodes are typically visited multiple times in a **worklist** algorithm to update state until a **fixed point** or corresponding convergence condition is reached. For instance, value analysis may need to merge the state of `i` at the loop header before and after an iteration. The CFG provides the cyclic structure; the abstract domain and iteration algorithm determine how a computable result is found.

## 8. Exceptions, `try/catch/finally`, and Exceptional Edges

A CFG that only draws `if/else` branches can miss critical paths in Java. Consider:

~~~java
static int parseOrZero(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException ex) {
        return 0;
    }
}
~~~

A simplified graph could be:

~~~mermaid
flowchart TD
    EN([Entry]) --> CALL["Integer.parseInt(text)"]
    CALL -->|success| R1["return parsed number"]
    CALL -->|NumberFormatException| CATCH["catch NumberFormatException"]
    CATCH --> R2["return 0"]
    R1 --> NX([Normal exit])
    R2 --> NX
    CALL -->|other uncaught exception, if any| XX([Exceptional exit])
~~~

The edge `CALL → CATCH` is an **exceptional edge**; it does not mean `parseInt` will definitely throw an exception. Possible exception types and actual catching mechanisms depend on the call, exception type, library code, and tool precision. The diagram above assumes the analyzer can model an uncaught exceptional exit when appropriate.

### `finally` and try-with-resources

- With `try/finally`, the `finally` block executes when leaving the `try` section either normally or due to an exception, including via `return`, except in special cases such as abrupt JVM termination. If `finally` itself throws an exception or completes abruptly, it can alter the expected outcome of the preceding path.
- With `try-with-resources`, resource closing happens automatically and can throw exceptions or create `suppressed` exceptions. A CFG/IR used for resource checking must represent the corresponding closing paths.
- When analyzing resource leaks, checking only `return` paths is usually insufficient: `throw` paths may also need to close resources.

The granularity of the exception graph is a **design decision**: some analyses model exceptional edges at every instruction that can throw; others focus on exceptions or calls relevant to a rule. One should not assume all Java tools have the exact same set of edges.

## 9. Building a CFG from AST or Bytecode: Conceptual Process

For Java source code, an analyzer usually builds an AST and then constructs a CFG/IR from syntactic constructs. For tools reading `.class` files, the graph can be built from jump instructions, jump targets, exception handler tables, and JVM instruction order.

A simple process at the basic block level:

1. **Choose the scope**: a method, a code snippet, or a specific intermediate representation.
2. **Identify block starts** (*leaders*): the entry point, jump targets, instructions starting after conditional/unconditional control transfers, and split points needed for exception handling.
3. **Group consecutive instructions** into blocks until a branch, jump, `return`, `throw`, or other split point is reached.
4. **Connect edges** according to sequential flow, true/false branches, loop jumps, exception handling, and returns.
5. **Create appropriate entry/exit points**; for graphs with exceptions, decide whether to use a separate exit.
6. **Preserve source mapping**: CFG nodes link to AST line/column, bytecode offset, or IR position so diagnostics can be explained.

Illustrative pseudocode:

~~~text
function buildCFG(method):
    instructions = lowerToInstructions(method)
    leaders = identifyBlockStarts(instructions)
    blocks = partitionIntoBasicBlocks(instructions, leaders)
    for block in blocks:
        for successor in possibleControlTransfers(block):
            addDirectedEdge(block, successor)
    connectSyntheticEntryAndExits(blocks)
    return CFG(blocks, edges)
~~~

This is only an **algorithmic skeleton**. `possibleControlTransfers` must handle the relevant Java semantics: short-circuit conditions, `switch`, `break`/`continue`, `finally`, exceptions, compiler-generated code, and other cases.

### One Method Can Have Different CFGs

Two tools may produce graphs with different node counts while both being useful and accurate for their goals:

- An AST-based tool might represent each `if` statement as a single decision node.
- A bytecode-based tool might preserve branches at the JVM instruction level.
- An optimizing tool might merge blocks, split edges, or remove blocks proven unreachable.
- A security tool might add source/sink labels and interprocedural paths.

When comparing, examine **edge semantics and coverage** rather than demanding identical node/edge counts.

## 10. How Does CFG Support Static Analysis Rules?

### 10.1. Null Check Before Use

~~~java
static int safeLength(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
~~~

In the CFG, the `input == null` branch ends with `return 0`; the remaining branch reaches `input.length()`. Branch-aware nullness analysis knows that the receiver is non-`null` on the normal path to the call.

Conversely:

~~~java
static int riskyLength(String input) {
    if (input == null) {
        System.out.println("missing");
    }
    return input.length();
}
~~~

Both branches merge back before `input.length()`; the `input == null` path still reaches the dereference. A control-flow and data-flow rule can detect the `NullPointerException` risk.

### 10.2. Unreachable Code and Dead Code

~~~java
static int answer() {
    return 42;
    // int x = 1; // if uncommented, this is unreachable code, and Java reports a compile error
}
~~~

A developer cannot use valid Java to place real statements after an unconditional `return` in the same block. However, generated code, CFGs from bytecode, or conditions the compiler cannot prove may show blocks not connected from `Entry`. **Reachability analysis** marks a block only if there is a path from Entry to that block in the CFG. If all paths are infeasible due to value conditions, deeper analysis beyond a pure CFG is needed to prove it.

### 10.3. Initialization, Resource, and Taint Checks

- **Definite assignment**: has every path to a variable read had a valid assignment?
- **Resources**: is there any path leaving the method where the `open → close` flow is incomplete, including exception branches?
- **Taint analysis**: does data from an untrusted source flow through blocks, calls, and branches to a sensitive sink?
- **Abstract interpretation**: tracks abstract state across nodes/edges, joins at branch merge points, and iterates at loops.

A CFG **does not automatically** solve these problems. A suitable state domain, state transition rules, and library/call models are needed. The same CFG can serve as input for many different rule sets.

## 11. Reading a CFG to Evaluate Diagnostics and False Positives

A finding often points to the consequence site, such as the line `input.length()`. To understand why a warning exists, trace a **path** from Entry to that location:

1. **Identify the flagged instruction and the CFG node containing it.** If the tool provides a trace path, match each step against the source code.
2. **Trace backward along control edges.** Which branch point allows the dangerous state to reach this node?
3. **Check assignments and conditions along the path.** Does an `if` node actually block the dangerous path, or does the branch merely log and continue?
4. **Inspect calls and exceptions.** Is the CFG missing a handler, a `finally` path, a library model, or a `return` path?
5. **Distinguish graph paths from feasible paths.** A connected sequence of edges does not necessarily mean there exists an input value set that can execute it.

In the `reward` method example in Section 2: the graph contains the path `D1(false) → N3 → D2(true)`, but the assignments/conditions make that path **infeasible**. If a rule only traverses the CFG without tracking the value of `level`, it may reason overly conservatively. That is one source of **false positives**.

Conversely, a tool that ignores exceptional edges or calls may miss an error-causing path (**false negative**) if the simplification is not compensated by suitable conservative assumptions. Diagnostics should be evaluated based on **CFG structure, analysis assumptions, and data evidence**; one should not look solely at colors or severity levels in the IDE.

## 12. Self-Check Exercises

### Exercise 1: Identify Entry, Exit, and Branches

~~~java
static String label(int n) {
    if (n < 0) {
        return "negative";
    }
    return "non-negative";
}
~~~

**Question:** How many normal return paths are there? Does a CFG need two `Exit` nodes?

**Answer:** There are two `return` statements on two branches; a tool can connect both to **one synthetic Exit**. Two separate Exit nodes are not required, though another model may represent two terminal nodes before merging.

### Exercise 2: Identify the Back Edge

~~~java
int x = 0;
while (x < 3) {
    x++;
}
System.out.println(x);
~~~

**Question:** Which edge creates the cycle, and when does execution reach `println`?

**Answer:** From the body `x++` back to the condition check `x < 3` is the back edge. When the condition is false, control transfers to `println`; for this snippet, after three increments `x` equals `3`.

### Exercise 3: Is Every CFG Path Feasible?

~~~java
int flag = 0;
if (n > 10) {
    flag = 1;
}
if (flag == 1) {
    use(n);
}
~~~

**Question:** Can the path "`n <= 10` branch, then `flag == 1` branch" actually be taken?

**Answer:** No, assuming no other modification to `flag`. On the `n <= 10` branch, `flag` remains `0`. The CFG has an edge to the `use(n)` branch from the second condition node, but data information must be combined to eliminate the infeasible path.

### Exercise 4: Short-Circuiting and Nullness

~~~java
if (obj == null || obj.isClosed()) {
    return;
}
obj.use();
~~~

**Question:** Can an edge be drawn from `obj == null` being true to `obj.isClosed()`?

**Answer:** No, because `||` uses short-circuit evaluation: when `obj == null` is true, `isClosed()` is not called. If execution passes the `if` statement to reach `obj.use()` along normal flow, `obj` must be non-`null` and `isClosed()` must have returned `false` (assuming the call completed normally).

### Exercise 5: Exceptional Paths

~~~java
try {
    process();
} finally {
    cleanup();
}
~~~

**Question:** Is connecting `process() → cleanup()` only on the success path sufficient?

**Answer:** No. `cleanup()` must also be considered when `process()` throws an exception or terminates abruptly according to `finally` semantics. An exception from `cleanup()` can also affect the final exit flow.

## 13. Key Takeaways

**Nodes** represent program points or basic blocks, **edges** represent possible control transfers, **Entry** is where execution starts, and **Exit** describes how flow terminates within the analysis scope. `if` creates branches, loops create cycles, `return` leads to a normal exit, and `throw` or instructions that can throw exceptions can create exceptional flow.

The CFG is the **path skeleton** over which data-flow and abstract interpretation algorithms reason. When reading a Java warning, examine both the **control path** and the **data state** to determine whether there is a real bug or simply an infeasible path caused by model approximation. Mastering nodes, edges, entry points, and exit points helps explain findings that appear in the IDE, build, and CI more accurately.
