# What Data-Flow Analysis Is and How It Relates to the CFG

In a Java method, the same variable can hold multiple values depending on `if` branches, `while` loop iterations, or method call results. To detect risks such as `NullPointerException`, reading uninitialized variables, using untrusted data, or resource leaks, a static analysis tool must answer the question: **at a given program point, what facts about variables and state can hold?**

**Data-flow analysis** is the family of techniques that compute such information by propagating **data-flow facts** across program points. The **control-flow graph** (**CFG**) provides the paths through which control can pass; data-flow analysis uses those paths together with statement transfer rules to compute the state before and after nodes.

This lesson belongs to the **Data Flow** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, supporting the understanding of static analysis of Java source code and bytecode, control flow, data flow, abstract interpretation, and bug/security detection rules. Understanding the relationship between the CFG and data-flow analysis also helps interpret warnings in the IDE, build, and CI and evaluate **false positive** risks.

## 1. Two Different but Complementary Questions

Consider the code:

~~~java
static int size(String input) {
    String value = input;
    if (value == null) {
        value = "guest";
    }
    return value.length();
}
~~~

- **CFG:** Can control flow go from the assignment `value = input` to which branch of `value == null`? Do the branches merge before `value.length()`?
- **Data-flow analysis:** Can `value` still be `null` when reaching `value.length()`? What information did the statement `value = "guest"` change?
- **Inspection rule:** If the receiver can still be `null` at the call site, should a warning be emitted?

The CFG only tells us the **possible control transitions**. Data-flow analysis computes the **state** corresponding to those transitions. Both usually need each other to produce reliable conclusions.

~~~mermaid
flowchart LR
    A["Java source / bytecode"] --> B["AST / IR"]
    B --> C["CFG: basic blocks and control edges"]
    C --> D["State transfer function per block"]
    D --> E["Merge states at branch join points"]
    E --> F["Iterate to fixed point if cycles exist"]
    F --> G["Facts at each program point"]
    G --> H["Static analysis rules"]
    H --> I["Diagnostics / findings"]
~~~

This is an illustrative workflow, not a mandatory pipeline for every tool. Some rules only need the AST; others require interprocedural information or memory models more complex than an intraprocedural CFG.

### Distinguishing Three Commonly Confused Concepts

| Concept | Role | Example |
| --- | --- | --- |
| **Control flow / CFG** | Where control can transfer | From the true branch of `if` to the assignment `value = "guest"` |
| **Data-flow analysis** | Computes sets of facts or states at program points | Before `value.length()`, `value` is definitely non-`null` |
| **Data-flow graph / dependence graph** | Represents relationships between value definitions and uses, which may be built from analysis results | The value used in `value.length()` comes from `input` or `"guest"` |

**Data-flow analysis** is the **computation process**, whereas a **data-flow graph** is **a structural representation** that may support that process. They are not synonymous with the CFG.

## 2. Reading the CFG Before Propagating Data

A simple CFG for the `size` method:

~~~mermaid
flowchart TD
    E([Entry]) --> B1["B1: value = input"]
    B1 --> D{"D: value == null?"}
    D -->|true| B2["B2: value = \"guest\""]
    D -->|false| B3["B3: no reassignment"]
    B2 --> J["J: branch join"]
    B3 --> J
    J --> R["R: return value.length()"]
    R --> X([Normal exit])
~~~

In the diagram:

- **Nodes** are blocks of statements, conditions, or synthetic nodes.
- **Edges** represent possible control transfers, optionally labeled with `true` or `false` conditions.
- The **predecessors** of `J` are `B2` and `B3`; the **successors** of `D` are `B2` and `B3`.
- A **join point** is a location where control paths merge. There, the analyzer must combine information arriving from multiple paths.

In a method with loops, the CFG has **back edges**, meaning the state computed at the end of the loop can affect the state at the start of the loop on the next iteration. Therefore, many data-flow analyses must iterate until the results stop changing.

> Having a CFG edge between two nodes does not mean **every combination of edges** is feasible. To rule out paths with contradictory value conditions, the tool needs additional reasoning about conditions and states.

## 3. Data-Flow Facts and State at a Program Point

A **fact** is a piece of information the tool cares about, such as:

- Whether `value` can be `null`.
- Which assignment could produce the value currently being used.
- Whether variable `x` may be used later before being reassigned.
- Whether a resource is open, closed, or unknown.
- Whether data passed to a sensitive point can originate from an untrusted source.
- Whether an integer value belongs to a certain interval.

Facts are placed into the **analysis state** at each program point. For nullness analysis, a simple abstract domain is:

| State | Meaning |
| --- | --- |
| `NULL` | Value is definitely `null` on the path under consideration |
| `NON_NULL` | Value is definitely non-`null` |
| `MAYBE_NULL` | Value may be `null` or non-`null` |

This is an **illustrative** domain; real tools may add an unreachable state, an uninitialized state, or organize states differently. At the entry of `size`, `input` may be `null` if no additional contract is given, so `value` starts at `MAYBE_NULL`.

### IN and OUT of a Block

Algorithms typically use the notation:

- `IN[B]`: the state **before** executing block `B`.
- `OUT[B]`: the state **after** executing block `B`.
- `F_B`: the **transfer function** describing how the statements in `B` transform the input state.

For a forward analysis:

~~~text
IN[B]  = merge(OUT[P] for every predecessor P of B)
OUT[B] = F_B(IN[B])
~~~

At the method entry point, the initial state is set according to parameters, contracts, and analysis assumptions. The `merge` formula above is conceptual: the combining operator and initial element depend on the data domain and analysis kind.

For example, the assignment `value = "guest"` has a transfer function that makes `value` become `NON_NULL`, because a Java string literal is a non-`null` reference.

## 4. Step-by-Step Nullness Computation on the Java Example

Walking along the edges from Entry to the `return` statement:

| Location | State of `value` | Basis |
| --- | --- | --- |
| Immediately after `value = input` | `MAYBE_NULL` | `input` may be `null` |
| On edge `D --true→ B2` | `NULL` | Condition `value == null` is true |
| After `B2: value = "guest"` | `NON_NULL` | Replaced with a non-`null` literal |
| On edge `D --false→ B3` | `NON_NULL` | Condition `value == null` is false |
| After `B3` | `NON_NULL` | No assignment modifies `value` |
| When merging both branches at `J` | `NON_NULL` | Both paths are definitely non-`null` |
| Before `value.length()` | `NON_NULL` | No assignment or change to the receiver between `J` and the call |

Conclusion: under the assumptions above and along normal control flow, `value.length()` cannot dereference `null`. A nullness-based NPE check rule **should not** emit a warning there.

### What Does the Merge/Join Operator Do?

At `J`, facts from both branches are combined. In the simple nullness domain:

~~~text
merge(NON_NULL, NON_NULL) = NON_NULL
merge(NULL,     NON_NULL) = MAYBE_NULL
merge(MAYBE_NULL, NON_NULL) = MAYBE_NULL
~~~

This operator produces a **conservative** result: it allows possibilities that can occur on any branch. If one branch can carry `null`, the merged result needs to reflect that possibility.

In theoretical literature, the operator is often called **join** or **meet** depending on the lattice ordering and framework conventions. When reading formulas, check whether the operator combines information with **may** or **must** semantics, rather than assuming the word "join" always uses the exact same expression.

### Changing One Statement Changes the Warning

Suppose we replace the default assignment branch with logging:

~~~java
static int riskySize(String input) {
    String value = input;
    if (value == null) {
        System.out.println("Missing input");
    }
    return value.length();
}
~~~

Now the true branch **does not modify** `value`. The information after both paths:

~~~text
True branch:  value = NULL
False branch: value = NON_NULL
At return: merge(NULL, NON_NULL) = MAYBE_NULL
~~~

Therefore `value.length()` has an execution path leading to a `NullPointerException`. This scenario illustrates how nearly identical CFGs with **different transfer functions** lead to different conclusions. Merely writing `if (value == null)` is not enough to prove safety.

## 5. Forward Analysis and Backward Analysis

Not every problem propagates information in the direction of execution.

| Type | Direction of information flow | Typical questions |
| --- | --- | --- |
| **Forward** | From Entry along control edges to subsequent nodes | Up to here, has the variable been assigned? Could it be `null`? Which assignments can reach here? |
| **Backward** | From later nodes back to earlier nodes, often starting from Exit | Will the current value still be used later? Which expressions must be available earlier to satisfy a later condition? |

Backward analysis has the form:

~~~text
OUT[B] = merge(IN[S] for every successor S of B)
IN[B]  = F_back_B(OUT[B])
~~~

The labels `IN`/`OUT` still denote states relative to **execution order**, while the algorithm propagates information in the reverse direction. Boundary conditions of a backward analysis are usually tied to exit points or points of use of interest.

### Liveness Example: Is the Variable Still Used?

~~~java
int a = readValue();
int b = a + 1;
System.out.println(b);
~~~

In **live-variable analysis**, a variable is considered *live* at a point if there is a path to a use of its current value before the variable is reassigned.

- Before `System.out.println(b)`, `b` is live because it is read.
- Before `int b = a + 1`, `a` is live because it is used to compute `b`.
- After computing `b`, if `a` is no longer read, `a` is no longer live in this code segment.

A commonly used liveness formula:

~~~text
IN[B] = USE[B] ∪ (OUT[B] \ DEF[B])
OUT[B] = ⋃ IN[S] where S is a successor of B
~~~

Here `USE[B]` consists of variables **read before being defined in block B**, and `DEF[B]` consists of variables defined by the block. This is a **may-liveness** analysis: a variable is live if there is **at least one** future path that will read its current value.

### Why Do We Need Backward Analysis?

Liveness helps find assignments whose values are no longer used, enables optimizations, and supports register allocation. In source code inspection, it also helps ask whether a newly computed value is actually used before being overwritten. However, the fact that a Java variable is not read later is **not sufficient** to conclude it is safe to delete the entire assignment statement: the right-hand side may have side effects or throw exceptions.

## 6. May Analysis, Must Analysis, and Branch Merging

The same CFG can serve two kinds of questions:

- **May analysis:** **Can** a fact happen on *at least one* path? Example: "Can the assignment `x = 1` be the value source at `print(x)`?"
- **Must analysis:** Is a property **guaranteed to hold** on *all* considered paths? Example: "Has this variable definitely been initialized before being read?"

Example:

~~~java
int x = 0;            // definition D0
if (flag) {
    x = 1;            // definition D1
}
System.out.println(x);
~~~

**Reaching definitions** analysis finds assignments that can reach a use point. At `println(x)`, the result set is `{D0, D1}`: if `flag` is false, `D0` reaches; if `flag` is true, `D1` replaces it. For **may-style** reaching definitions, branch merging typically uses **set union**.

~~~text
IN[B]  = union(OUT[P] of predecessors)
OUT[B] = GEN[B] ∪ (IN[B] \ KILL[B])
~~~

`GEN[B]` are definitions generated by the block that remain effective on exit from the block; `KILL[B]` are earlier definitions eliminated by assignments inside the block. For precise modeling, definitions are usually tied to statement locations, not just variable names.

For the problem "have all paths reaching this point assigned the variable?", the fact must hold on **every path**. A set-based framework for *must* typically merges by **intersection**, not union. Depending on how the lattice is oriented, textbooks may define a meet operator instead of join to achieve the same goal.

**Key point:** The words `may` or `must` express the logical meaning of the result; the concrete formula also depends on how facts are represented and which ordering relation is chosen.

## 7. Loops, Fixed Points, and the Worklist Algorithm

A CFG with loops contains **cycles**, so the state at a node can depend on results computed from that very node via a back edge.

~~~java
static int sumUpTo(int n) {
    int sum = 0;
    int i = 0;
    while (i < n) {
        sum += i;
        i++;
    }
    return sum;
}
~~~

~~~mermaid
flowchart TD
    E([Entry]) --> INIT["B0: sum = 0; i = 0"]
    INIT --> TEST{"B1: i < n?"}
    TEST -->|true| BODY["B2: sum += i; i++"]
    BODY --> TEST
    TEST -->|false| RETURN["B3: return sum"]
    RETURN --> X([Exit])
~~~

In a forward analysis, the incoming state of `B1` receives input from both `B0` **and `B2`**. You cannot simply traverse the graph in a single pass and claim to have captured all states that can occur at the loop header.

### Conceptual Worklist Algorithm

~~~text
Initialize IN/OUT facts according to domain and boundary conditions
worklist = blocks to process (typically starting at Entry)

while worklist is not empty:
    B = take a block from worklist
    newIn = merge(OUT[pred] for every pred of B)
    newOut = transfer(B, newIn)

    if B's state changed:
        save new IN[B], OUT[B]
        add successors needing re-evaluation to worklist

Return stabilized facts at each block
~~~

This is **simplified pseudocode for a forward analysis**. A real implementation must properly handle Entry boundary conditions, state initialization, lattice ordering, exception edges, change detection, and propagation direction. Backward analysis has an analogous version that updates based on successors and re-queues predecessors.

A **fixed point** is reached when processing further edges no longer changes the results. With a finite-height domain and appropriately monotonic transfer functions, iteration can converge. With infinite domains such as integer intervals, tools often need strategies like **widening** to guarantee termination; **narrowing** is sometimes applied afterward to improve precision.

Do not equate "has converged" with "knows every exact concrete value": the result is a state **within the chosen abstract domain**.

## 8. The CFG Provides Edges; the Analysis Decides What Edges Mean

There are at least three common levels of refinement:

### 8.1. Path-Insensitive

When multiple paths merge, the tool merges states without preserving per-path conditions. Suitable for fast analysis, but it may fail to preserve correlations between variables.

~~~java
static int length(String input) {
    boolean exists = input != null;
    if (exists) {
        return input.length();
    }
    return 0;
}
~~~

On the execution path reaching `input.length()`, `input` is non-`null`. However, a coarse analysis that only records `input = MAYBE_NULL` and `exists = MAYBE_TRUE_OR_FALSE` separately, without preserving the relationship `exists ⇔ (input != null)`, may emit an unnecessary warning.

### 8.2. Branch/Path-Sensitive

An analyzer can refine `input` based on condition outcomes or store constraints for separated paths. Higher precision helps eliminate contradictory paths, but the number of states grows rapidly with many `if`s and loops. Tools often need state merging, depth bounds, or suitable relational representations.

### 8.3. Context- and Object-Sensitive

When calling methods, the analysis can use summaries or track state across calls. **Context-sensitive** analysis distinguishes different calling contexts; **field/alias-sensitive** analysis distinguishes variables or fields that may point to the same object.

For example, with `a.value = null; b.value.length()`, we need to know whether `a` and `b` can reference the same object. An intraprocedural CFG alone is not enough to infer that: **alias/points-to analysis** or appropriate assumptions are needed.

## 9. Exceptions and Method Calls Make the Problem Harder

In Java, control flow is not limited to sequential statements, `if`, and loops:

~~~java
static String readFirst(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
~~~

- The call `Files.newBufferedReader` can throw an exception.
- `reader.readLine()` can return `null` at end-of-stream, or throw `IOException`.
- `try-with-resources` ensures the resource closing procedure is invoked on the appropriate paths, including abnormal completion paths; closing can also produce or suppress exceptions.

If a resource analysis ignores exception edges, it may wrongly conclude that a resource is always closed or leaked. If a nullness analysis assumes `readLine()` always returns a non-`null` string, an NPE warning at the usage site may be missed.

Tools reading bytecode construct the CFG from JVM instructions, jump targets, and exception handler tables; tools reading Java source usually construct it from AST/IR. Both can compute data-flow facts, but differ in metadata, call precision, and how warnings map back to source lines.

## 10. Which Rule Categories Does Data Flow Serve?

| Problem | Type of fact tracked | Example diagnostic |
| --- | --- | --- |
| **Nullness** | `NULL`, `NON_NULL`, `MAYBE_NULL` | Potential dereference of a `null` reference |
| **Reaching definitions** | Assignments that can reach a use point | Which branch a value can come from |
| **Definite assignment** | Variable definitely initialized on all paths | Reading a local variable before assignment (the Java compiler also checks this) |
| **Liveness** | Variable still used in the future | Assignment of an unused value; supports optimization |
| **Constant / interval analysis** | Constant value or possible numeric range | Risk of division by zero, invalid index |
| **Resource / typestate** | Resource open, closed, or unknown | Forgetting to close a resource on a possible path |
| **Taint analysis** | Data potentially influenced by an untrusted source | Untrusted data path to a SQL or OS command sink |

### Taint Also Needs a CFG, but Not Only a CFG

~~~java
String user = request.getParameter("name");
String sql = "SELECT * FROM users WHERE name = '" + user + "'";
statement.executeQuery(sql);
~~~

Assuming the tool knows `getParameter` is a **source**, string concatenation propagates untrusted state, and `executeQuery` is a **sink**, data-flow analysis can connect the `source → propagation → sink` path to report a SQL injection risk. To fix the root cause, use parameterized queries (`PreparedStatement`) appropriately.

A tool cannot assert a risk merely from seeing the variable name `user` or the string `SELECT`. It needs call resolution, library modeling, value flow, and appropriate source/sink rules; if branches or cross-method calls exist, the CFG and interprocedural models also affect the result.

## 11. Why Can Warnings Be False or Missed?

A static analysis result is usually an **approximation** of program behavior:

- **False positive:** the tool reports a risk, but in the real environment the failing path cannot execute; causes may include overly coarse branch merging, missing non-null contracts, or unmodeled guard functions.
- **False negative:** the program has a bug that the tool fails to detect; causes may include interprocedural limits, reflection, native code, concurrency, exceptions, or incomplete source/sink models.
- **Insufficient diagnostic evidence:** the result knows the sink location but provides no data-flow path because the tool does not store or display provenance.

**Not** every approximation causes false negatives. A conservative and sound analysis—relative to its stated property, assumptions, and scope—may over-report while still covering the bug cases within that scope. When evaluating a tool, read the limitations, configuration, and models it uses.

### Workflow for Triaging a Finding in Java

1. Identify the **flagged point** and rule type (nullness, resource, taint, value, etc.).
2. Reconstruct the **CFG control path** leading to that point: which branches, which join points, which loops/exceptions?
3. Track **facts before and after each assignment/call**, especially at branch join nodes.
4. Check whether the **failing path is feasible** or only appears due to state merging in the model.
5. Cross-check **annotations, library models, classpath, Java version**, and assumptions in IDE/build/CI.
6. Fix the underlying logic, re-run analysis and tests; if it is genuinely a false positive, document the reason and suppress selectively.

Differences between IDE and CI results sometimes stem from differing tool versions, rule sets, bytecode artifacts, classpaths, or configured contracts. Compare these conditions before dismissing a finding as wrong.

## 12. Self-Check Exercises

### Exercise 1: Distinguishing CFG and Facts

~~~java
int result = 0;
if (flag) {
    result = 10;
}
consume(result);
~~~

**Question:** What does the CFG tell us, and what does reaching definitions analysis add?

**Answer:** The CFG shows there are two paths to `consume`: via the assignment `result = 10` or skipping it. Reaching definitions tells us that at `consume(result)`, the value can originate from `result = 0` or `result = 10`.

### Exercise 2: Merging Nullness

~~~java
String name = input;
if (flag) {
    name = "safe";
}
name.trim();
~~~

**Question:** If `input` can be `null`, what is the state before `trim()`?

**Answer:** `MAYBE_NULL`. The `flag == true` branch produces `NON_NULL`; the `flag == false` branch preserves `MAYBE_NULL`. After merging branches, there is still a path to `trim()` with `name == null`.

### Exercise 3: Forward or Backward Analysis?

**Question:** To know whether an assignment to `count` can affect a later `print(count)` call, which analysis should you look at?

**Answer:** You can use **liveness** (typically backward analysis) to check whether the current value will still be read; or use **reaching definitions** (typically forward) to determine which assignments reach the read. The two analyses answer different sides of the same relationship.

### Exercise 4: Loops

**Question:** Why can't you compute the states of all nodes in a CFG with a `while` loop in a single top-to-bottom pass?

**Answer:** The back edge feeds state from the loop body to the condition for the next iteration. State must be updated iteratively until a fixed point or via a corresponding convergence mechanism to cover all iterations.

### Exercise 5: Warning Due to Missing Correlation

~~~java
boolean ok = value != null;
if (ok) {
    value.toString();
}
~~~

**Question:** Is there any normal execution path reaching `toString()` when `value == null`? Why might a tool still warn?

**Answer:** No, because `ok` is computed from `value != null` and does not change before `if`. A tool that does not track the relationship between `ok` and `value` may merge states too coarsely and report a **false positive**.

## 13. Key Takeaways

**The CFG defines the paths; data-flow analysis propagates and merges facts along those paths.** A data-flow problem must specify the facts to compute, propagation direction (forward/backward), node/block transfer functions, combining operator at join points, and convergence conditions when the CFG has loops. Nullness, reaching definitions, liveness, resources, and taint are different applications of the same underlying mindset.

When reading a Java static analysis warning, the important question is not only *"was there an `if` check?"* but also *"how did every path reaching the point of use transform the state?"* Combining the CFG with data-flow facts and model limitations helps distinguish real bugs, false positives, and cases where the tool lacks sufficient evidence.
