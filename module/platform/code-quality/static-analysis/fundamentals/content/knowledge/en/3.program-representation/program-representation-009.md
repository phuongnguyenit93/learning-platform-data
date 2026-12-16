# Call Graphs, Control-Flow Graphs, and Data-Flow Graphs

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, the goal of program representation is to turn Java source code or bytecode into structures clear enough for static analyzers to reason about **calls**, **execution paths**, and **value propagation**. Three central structures are the **call graph** (CG), **control-flow graph** (CFG), and **data-flow graph** (DFG).

They typically work together to detect logic bugs, null dereferences, improper resource handling, security risks, or rule violations. Understanding these graphs also helps you read warnings, explain *false positives*, spot under-analyzed regions, and evaluate Java tooling across IDEs, builds, and CI.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **nodes** and **edges** of a CG, CFG, and DFG; accurately interpret what a path means in each graph.
2. Construct basic graphs from Java code containing method calls, `if`, `return`, and data passed through variables.
3. Explain why polymorphic calls, loops, exceptions, and aliasing complicate graph construction.
4. Connect the three representations to interprocedural analysis, fixed-point state propagation, and *source → sink* tracing.
5. Evaluate tool evidence rather than treating a graph path as a guaranteed runtime execution path.

## 2. Three different questions about the same program

Mathematically, a directed graph is commonly written `G = (V, E)`, where `V` is the set of vertices/nodes and `E` is the set of directed edges. The concrete meaning of nodes and edges **depends on the graph type**:

| Representation | Nodes typically are | Edges indicate | Typical question |
| --- | --- | --- | --- |
| **Call graph (CG)** | Methods/functions, sometimes with calling context or call sites | One method **can call** another method | "Which database query functions can flows from an endpoint reach?" |
| **Control-flow graph (CFG)** | Basic blocks or instructions within a method | Control **can transfer** from one block/instruction to another | "Is there a path to a variable read where the variable was not properly initialized?" |
| **Data-flow graph (DFG)** | Values, variable definitions, operations, or statements | A value/definition **can influence** another data use | "Can a value from an HTTP parameter reach a SQL execution call?" |

**Terminology note:** Some tools use *DFG* for a **def-use** graph; others use *data-flow* for a **data dependence** graph or show only **taint trace paths**. When reading reports, check the tool's model. **Data-flow analysis** is a family of techniques computing information over graphs; it does not imply every tool emits a standalone DFG file.

A helpful mnemonic:

- **CG:** *Who can call whom?*
- **CFG:** *After this step, which step can run next?*
- **DFG:** *Where did this value come from and where is it used?*

In practice, they support one another: CFG provides intra-method paths; CG connects methods; DFG or data-flow analysis tracks values along feasible paths.

## 3. Running Java example

Consider a compact snippet computing a discounted price:

```java
interface DiscountPolicy {
    int apply(int subtotal);
}

final class TenPercentDiscount implements DiscountPolicy {
    @Override
    public int apply(int subtotal) {
        return subtotal - subtotal / 10;
    }
}

final class CheckoutService {
    private final DiscountPolicy discount;

    CheckoutService(DiscountPolicy discount) {
        this.discount = discount;
    }

    int total(int unitPrice, int quantity, boolean eligible) {
        if (quantity <= 0) {
            return 0;
        }

        int subtotal = unitPrice * quantity;
        int result;
        if (eligible) {
            result = discount.apply(subtotal);
        } else {
            result = subtotal;
        }
        return Math.max(0, result);
    }
}
```

Suppose elsewhere in the application an object is created with `new CheckoutService(new TenPercentDiscount())`. That is **one concrete instantiation**; it does not prove every `CheckoutService` in the application receives the same implementation.

In this example:

- CG focuses on calls to `DiscountPolicy.apply` and `Math.max` inside `CheckoutService.total`.
- CFG focuses on the `quantity <= 0` branch, the `eligible` branch, `return` statements, and merge points.
- DFG focuses on how `unitPrice` and `quantity` produce `subtotal`, `subtotal` feeds `result`, and `result` enters `Math.max`.

**Example limitation:** `int` multiplication can overflow if inputs are unconstrained; graphs assist analysis but do not by themselves prove business requirements on pricing are satisfied. Real systems require value contracts, tests, and appropriate currency handling.

## 4. Call Graph (CG)

### 4.1. Reading CG edges

In a simple representation, each node is a method; an edge `A → B` means the analysis believes **A can call B**. A CG typically describes call **possibilities**, not a log of calls that actually executed.

```mermaid
flowchart LR
    C["CheckoutService.total"]
    D["TenPercentDiscount.apply"]
    M["Math.max"]
    C -.->|Possible target of polymorphic call| D
    C -->|Static call| M
```

The graph above depicts only the one `DiscountPolicy` implementation known in the example. If the classpath contains `SeasonalDiscount` also implementing the interface, or `discount` can be supplied elsewhere, the possible target set may be larger.

CGs can include calls from constructors, lambdas, callbacks, and libraries; different tools choose different node granularities for these calls.

### 4.2. Static calls vs. dynamic calls

| Java call form | Example | Difficulty when building a CG |
| --- | --- | --- |
| Static call | `Math.max(0, result)` | Target is directly declared, usually easy to identify |
| Private or constructor call | `new TenPercentDiscount()` | Typically easy to bind to a specific target method from bytecode |
| Interface call | `discount.apply(subtotal)` | Target depends on runtime type of receiver |
| Overridden method | `handler.handle(event)` | Multiple implementations may exist |
| Reflection | `method.invoke(target)` | Target may depend on config strings and runtime info |
| Callbacks, dependency injection | Objects injected by frameworks | Requires modeling entry points, containers, and registration mechanisms |
| Lambdas and method references | `items.forEach(this::save)` | Bytecode representation and dynamic call sites must be properly decoded/modeled |

In bytecode, `invokestatic`, `invokevirtual`, `invokeinterface`, `invokespecial`, and `invokedynamic` carry distinct dispatch semantics. **Seeing a call site does not equate to knowing every exact runtime target.**

### 4.3. Approximating call target sets

Typical approaches:

- **Class Hierarchy Analysis (CHA):** uses inheritance/interface relationships to find candidate matching implementations. May add edges never executed in the application.
- **Rapid Type Analysis (RTA):** adds information about which classes are instantiated within the analysis scope to narrow targets. If entry points, reflection, or external allocations are missing, real targets can be missed.
- **Points-to analysis:** approximates the set of objects a reference can point to; typically distinguishes receivers more accurately at higher analysis cost.
- **Context-sensitive analysis:** distinguishes calls to the same method from different calling contexts, reducing information mixing across call sites.

For instance, knowing variable `discount` always points to `TenPercentDiscount` in a context yields sharper analysis than knowing only its `DiscountPolicy` interface type. However, precision still depends on class scope, allocation assumptions, and algorithm.

### 4.4. What does a CG help detect?

CGs help find paths reaching dangerous APIs, propagate changes across methods, check dependency rules, locate entry points, and bridge security analysis across layers: controller → service → repository → JDBC.

Watch out for two kinds of skew:

1. **Spurious edges:** the graph contains a call permitted by the model but infeasible at runtime; warnings along that edge may be *false positives*.
2. **Missing edges:** the tool misses reflection, callbacks, or off-classpath implementations; real risk paths may be missed (*false negatives*).

## 5. Control-Flow Graph (CFG)

### 5.1. Basic blocks and control edges

A **basic block** is a sequence of instructions where control enters at the start and executes sequentially with no mid-block branches (within the active CFG model). Edges connecting blocks express possible control transfers from branching, loops, jumps, returns, or exceptions.

Simplified CFG for `CheckoutService.total`:

```mermaid
flowchart TD
    B0["B0: entry; quantity <= 0?"]
    B1["B1: return 0"]
    B2["B2: subtotal = unitPrice * quantity; eligible?"]
    B3["B3: result = discount.apply(subtotal)"]
    B4["B4: result = subtotal"]
    B5["B5: return Math.max(0, result)"]
    X["Normal exit"]
    B0 -->|true| B1
    B0 -->|false| B2
    B1 --> X
    B2 -->|eligible = true| B3
    B2 -->|eligible = false| B4
    B3 --> B5
    B4 --> B5
    B5 --> X
```

This is a **simplified CFG of normal paths**. It does not show exception exits from `discount.apply`, exceptions on invalid objects, or implicit exception models. Real analyzers may add exception edges and abnormal exit nodes.

Observations:

- If `quantity <= 0`, the method returns immediately without calling `discount.apply`.
- Both branches of `eligible` merge before `Math.max`.
- **A path in a CFG is only a modeled traversable path.** Knowing whether it is feasible also requires checking conditions and value constraints.

### 5.2. CFGs cover more than if/else

| Java construct | CFG characteristics to represent |
| --- | --- |
| `if` / `switch` | Multiple branches and merge points |
| `for` / `while` | Loop-back edges (*back edges*) and exit paths |
| `break` / `continue` | Control transfers to loop exit/check points |
| `return` / `throw` | Normal or abnormal termination points |
| `try` / `catch` / `finally` | Exception flows and matching `finally` execution paths |
| Method calls | Can return to next instruction or exit via exception; interprocedural analysis links callees |

Particularly in Java, the difference between a **normal-edges-only CFG** and an **exception-aware CFG** can flip conclusions about whether resources are released on every path.

### 5.3. Using CFGs to answer path questions

Example:

```java
String normalize(String text) {
    if (text == null) {
        return "(missing)";
    }
    return text.trim();
}
```

To prove `text.trim()` is not invoked on `null` along normal flow of this method, the analyzer must see that the `text == null` branch terminates via `return`; only the remaining branch reaches `trim()`. A **path-sensitive** analysis can track the condition `text != null` on the continuing branch. Less precise or under-modeled analyses may still emit warnings, while out-of-scope paths can be missed.

CFGs also underpin finding unreachable code, non-terminating branches, and mandatory waypoints (*dominators*) in a graph. Still, "a CFG path exists" is insufficient to conclude feasible runtime inputs exercise that path.

## 6. Data-Flow Graph (DFG)

### 6.1. Definitions, uses, and dependencies

Under **def-use** conventions, each assignment creates a new **definition** of a variable/value; reading that value is a **use**. Data edges connect a definition to uses that the definition can reach.

In `total`, inputs `unitPrice` and `quantity` compute `subtotal`; `subtotal` passes to `discount.apply` or directly to `result`; `result` finally flows into `Math.max`.

```mermaid
flowchart LR
    U["unitPrice"]
    Q["quantity"]
    MUL["multiplication"]
    S["subtotal"]
    DIS["discount.apply"]
    T["result_true"]
    F["result_false"]
    PHI["merge result value"]
    MAX["Math.max"]
    RET["return value"]
    U --> MUL
    Q --> MUL
    MUL --> S
    S --> DIS
    DIS --> T
    S --> F
    T --> PHI
    F --> PHI
    PHI --> MAX
    MAX --> RET
```

The diagram is a simplified illustration of **how values can flow**. It does not depict all method side effects, heap states, or control edges.

The condition `eligible` **decides which branch executes**, though it is not necessarily a direct data-transfer edge to `subtotal`. To capture both **control dependence** and **data dependence**, tools may use a *program dependence graph* (PDG). This distinction matters when tracking propagation of sensitive information.

### 6.2. Merge points and Static Single Assignment

Both branches assign `result`. **Static Single Assignment (SSA)** gives each assignment a unique name, making definition–use flows straightforward to determine:

```text
subtotal_1 = unitPrice_0 * quantity_0
if eligible_0:
    result_1 = discount.apply(subtotal_1)
else:
    result_2 = subtotal_1
result_3 = phi(result_1, result_2)
return max(0, result_3)
```

The `phi` (`φ`) function in SSA is **not an actual runtime Java call**. It represents selecting the value defined in the corresponding predecessor branch when control paths merge. It makes def-use computation cleaner, especially across branches and loops.

Data-flow graphs built at the bytecode level may turn operand-stack operations into an explicit IR; different tools name variables and structure nodes differently.

### 6.3. Reference variables, the heap, and aliasing

Analyzing primitive values is relatively simple; Java objects complicate the problem:

```java
final class Box {
    String value;
}

void update(Box left, Box right) {
    left.value = "safe";
    System.out.println(right.value);
}
```

If `left` and `right` point to the **same `Box`**, writing `left.value` affects the value read from `right.value`. If they are distinct objects, no such effect exists. A DFG accurate for the heap usually needs **alias/points-to analysis** and models for fields, arrays, collections, or method side effects.

Missing alias information can introduce spurious data edges or omit genuine dependencies under faulty assumptions.

## 7. How does data-flow analysis run on a CFG?

DFGs can be derived from various analyses. A foundational technique computes **IN/OUT** facts for CFG blocks until nothing changes (*fixed point*).

Take **reaching definitions** as an example: we want to know which assignments can be the source of a value at a given program point.

For each basic block `B` in a *forward may-analysis*:

```text
IN[B]  = union(OUT[P] for all predecessors P of B)
OUT[B] = GEN[B] union (IN[B] minus KILL[B])
```

Where:

- `GEN[B]`: definitions created inside the block that still hold at block exit.
- `KILL[B]`: definitions overwritten by assignments in the block.
- `union`: set union, because the question is which definitions **may** reach the point in question.

One implementation is the **worklist** algorithm:

```text
Initialize IN, OUT for blocks according to the analysis domain.
Put blocks to analyze into the worklist.
While worklist is not empty:
    Pop a block B.
    Compute IN[B] from OUT of predecessors.
    Compute OUT_new = transfer_B(IN[B]).
    If OUT_new differs from OUT[B]:
        OUT[B] = OUT_new.
        Enqueue B's successors back into the worklist.
Stop when no states change.
```

Loops create cycles in a CFG, so blocks may be revisited multiple times. Over a **finite domain** with appropriate monotonic transfer functions, iteration converges to a fixed point. **Abstract interpretation** generalizes this idea to value domains such as "nullable", numeric intervals, type sets, resource states, or taint states; some domains need *widening* or other bounds to guarantee convergence.

Do not confuse:

- **CFG:** structure of control transfer paths.
- **Data-flow analysis:** state computation over those paths.
- **DFG / def-use graph:** representation of data relationships built from or used by analysis results.

## 8. Combining CG, CFG, and DFG to trace security risks

Suppose an endpoint receives a username and passes it to a repository:

```java
// Simplified example: httpName comes from an HTTP parameter.
void search(java.sql.Statement statement, String httpName)
        throws java.sql.SQLException {
    String normalized = httpName.trim();
    String sql =
        "SELECT id FROM users WHERE name = '" + normalized + "'";
    try (java.sql.ResultSet rows = statement.executeQuery(sql)) {
        while (rows.next()) {
            // Process result rows
        }
    }
}
```

If `httpName` can arrive from an untrusted request, this string concatenation poses a **SQL injection risk**. The three graphs play different roles:

1. **CG:** finds the call chain from the HTTP handler to `search`, then to `Statement.executeQuery`. If the call goes through an interface/JDBC driver, concrete implementations may need custom models.
2. **CFG:** confirms an execution path leads to `executeQuery` and identifies branches/exceptions affecting the path. In the example, `httpName.trim()` can also throw if `httpName == null`.
3. **DFG / taint analysis:** tracks `httpName` → `normalized` → `sql` → argument of `executeQuery`. Calling `trim()` to strip leading/trailing whitespace is **not a SQL injection sanitization operation**.

```mermaid
flowchart LR
    S["HTTP parameter: source"]
    T["trim()"]
    Q["SQL concatenation"]
    K["Statement.executeQuery: sink"]
    S --> T --> Q --> K
```

**An appropriate fix** is parameterizing values via `PreparedStatement`:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (java.sql.PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, httpName);
    try (java.sql.ResultSet rows = ps.executeQuery()) {
        while (rows.next()) {
            // Process result rows
        }
    }
}
```

Here, `connection` is a valid `java.sql.Connection` supplied by the caller. Parameterizing values does not automatically solve other security issues like authorization or dynamic table/column names; dynamic SQL identifiers still require allowlist validation and dedicated design.

A tool can display a **trace** from source to sink, yet that trace remains an output of a static model. Reviewers must verify execution conditions, data sources, sanitization effectiveness, code scope, and rule versions. Simply seeing a connected path on a DFG does not replace verifying exploitability.

## 9. Intraprocedural vs. interprocedural analysis

### Intraprocedural analysis — within one method

Analyzes using a single method's CFG and variable definitions. It can check null branches, uninitialized variables, resource open/close pairs, or values reaching a call site. Yet upon encountering `discount.apply(subtotal)`, without a model of the callee, the analyzer may know the return value only as "unknown."

### Interprocedural analysis — across multiple methods

Uses the CG to connect call flows across caller/callee boundaries; it can propagate data from arguments to formal parameters, from `return` back to call sites, and track heap side effects.

To save cost, tools often use **method summaries**: concise descriptions of what a method does with inputs/outputs instead of re-expanding its entire CFG every time. For example, a summary might record "output depends on first argument" or "may throw exception."

Design choices affecting precision:

| Property | Question | Consequence if simplified |
| --- | --- | --- |
| **Flow-sensitive** | Distinguish state before vs. after an assignment? | May conflate definitions from different points in time |
| **Path-sensitive** | Distinguish facts along individual conditional branches? | May merge mutually exclusive paths |
| **Context-sensitive** | Distinguish calls to the same callee from different calling contexts? | May mix data across unrelated call sites |
| **Field/heap-sensitive** | Distinguish different fields/objects? | May conflate multiple data dependencies |
| **Exception-aware** | Consider exception-exit paths? | May miss paths failing to release resources |

Higher "sensitivity" generally improves precision at the cost of memory and runtime. Not every tool picks the same level; individual rulesets may also use different algorithms.

## 10. Java source representations and bytecode

From the same project, tools may take different processing pipelines:

```text
Java source
  |
  +--> Parser --> AST / symbols ----+
  |                                 |
  +--> javac --> .class bytecode ---+--> IR --> CFG / CG / data-flow facts
                                              |
                                              v
                                      Rules and findings
```

**ASTs** keep syntactic structure close to source, useful for rules on names, expressions, imports, and pinning warnings. **Bytecode** represents operations executed by the JVM after compilation, useful for analyzing bug patterns and dependencies across compiled classes. An **intermediate representation (IR)** makes variables, instructions, operand-stack values, branches, and calls explicit so algorithms run cleanly.

Key differences to watch:

- One source construct may compile into many bytecode instructions; line numbers and debug info help map back to source lines, though they can be missing or incomplete.
- Compilers emit helper structures for lambdas, switches, records, and other Java features; IR form varies by tool and bytecode version.
- If classes or dependencies are missing from the classpath, polymorphic calls and type information become less accurate.
- Reflection, native code, dependency injection, and runtime configuration cannot always be inferred from present source/bytecode.
- Some rules need only an AST; others need CFG, call graphs, and interprocedural data. Do not infer analysis depth merely from a tool claiming to "scan Java."

When integrating into builds, check the tool's **execution phase**: bytecode analyzers require compiled outputs matching the commit; source analyzers may need the classpath to resolve symbols; CI checks must confirm jobs completed without skipping modules.

## 11. Reading a warning with graphs or traces

A hypothetical report might look like:

```text
Rule: possible-untrusted-sql
Entry: SearchController.search
Call chain: SearchController.search -> UserRepository.search
Flow: request parameter -> normalized -> sql -> executeQuery
Location: UserRepository.java, call to executeQuery
Analysis scope: application modules + modeled libraries
```

To evaluate it, go in order:

1. **Check the CG:** which endpoint is the entry point, which methods appear in the call chain, and are there reflection/callback edges the tool could not build completely?
2. **Check the CFG:** which branches must execute to reach the sink; do any `return`, `throw`, guard, or exception edges make the path infeasible?
3. **Check the DFG:** does the input parameter truly influence the sink argument; were any reassignments, context-appropriate sanitizers, or aliases missed?
4. **Check rule conditions:** is the rule active, are there suppressions/baselines, and are libraries modeled and classpath accurate?
5. **Confirm risk and fix:** address the root cause in the API or data flow; add appropriate tests; re-run analysis and confirm on the matching code revision.

Distinguish these statements:

- **"The graph has a path"**: the analyzer constructed a chain of edges under its assumptions.
- **"Feasible execution path"**: valid inputs and states exist that drive control along that path.
- **"A bug or exploitable vulnerability exists"**: additionally requires semantic constraints, API contracts, threat model, or empirical evidence.

Do not automatically treat the three statements as equivalent.

## 12. Limitations and sources of false positives / false negatives

| Limitation | Typical impact | How to verify or mitigate |
| --- | --- | --- |
| CG adds unexecuted virtual targets | Warnings traverse callees that cannot receive that receiver | Inspect allocation sites, receiver types, and points-to/context |
| CG misses callbacks/reflection | Real call chains go undetected | Check entry points, framework configs, and library models |
| CFG ignores exceptions | Wrong conclusions on resource closing, returns, or cleanup | Review exceptional paths and `finally` handling |
| CFG ignores path conditions | Syntactic path exists but actual inputs cannot trigger it | Check guards, path conditions, and tests |
| DFG merges objects or fields | Spurious dependency edges or missed real aliasing | Review field/heap usage, aliasing, and mutation |
| Data analysis crosses unmodeled libraries | Outputs treated as "unknown" or source → sink chains break | Add dependencies, summaries, and review manually |
| Scan scope misses modules/bytecode | No nodes or edges represent skipped code | Check build, classpath, include/exclude filters, and coverage reports |

A **conservative approximation** graph may include extra edges to avoid missing bugs, leading to false positives. Meanwhile, practical tools face resource bounds, library modeling gaps, scope limits, and rule trade-offs, so false negatives can still occur. **Zero warnings does not prove the graph covered all program behavior.**

## 13. Self-check practice

Consider the method:

```java
int calculate(int value, boolean skip) {
    int output = 1;
    if (skip) {
        return output;
    }
    output = value * 2;
    return output;
}
```

**Questions:**

1. How many main branches does the CFG need departing from condition `skip`, and where do they end?
2. Can we say `value` affects every return value? Explain using DFG.
3. If the method is called from three different methods, what must the CG describe? Must a CG contain three copies of `calculate`?
4. An analyzer sees `value * 2` without info on `value`'s range. Can it conclude `int` overflow never happens?
5. If a rule notes `output` has two definitions that can reach `return`, which `return`s and branch conditions must be distinguished?

**Suggested answers:**

1. Two branches: `skip == true` goes to `return 1`; `skip == false` goes to the `value * 2` assignment and the second `return output`.
2. No. The `skip == true` branch returns the constant `1`, independent of `value`; the other branch returns a value depending on `value`.
3. The CG records edges from the three callers to `calculate`; a *context-insensitive* CG may share a single `calculate` node, whereas a context-sensitive representation can distinguish the calling contexts.
4. No. `int` multiplication can overflow absent strong input constraints; range inference or boundary testing is needed.
5. The two `return`s belong to different branches. The initial definition of `output` reaches the early `return`; the post-multiplication definition reaches the final `return`. Flow-sensitive analysis must respect instruction order and branch reachability.

### Extended application exercise

Pick a suspicious null dereference or data-flow warning in a Java project:

1. Write out the caller → callee chain to sketch the CG, noting interface calls.
2. Draw a condensed CFG of the method containing the warning, including return and relevant exception branches.
3. Find the initial definition of the suspect variable and trace uses up to the warning site to sketch the DFG.
4. Name at least one assumption that could make the warning a false positive and one limitation that could cause a false negative.
5. Propose a test or review step to verify, then describe how to re-inspect the warning in IDE/build/CI.

## 14. Key Takeaways

- **CG** connects methods that can call one another; **CFG** connects control steps that can execute in sequence; **DFG** connects definitions, transformations, and data uses.
- A method's CFG typically underpins **data-flow analysis**; CG extends reasoning **interprocedurally**; DFG/def-use helps explain where a value originated.
- **A path in a graph does not automatically represent a real execution.** Check conditions, receivers, aliases, libraries, and analyzer assumptions.
- SSA, abstract-state joins, and fixed-point iteration help model branches, loops, and values reaching a program point.
- When reading Java warnings from source or bytecode, cross-check **calls – control paths – data paths** and confirm scan scope before concluding.
