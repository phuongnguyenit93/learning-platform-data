# Forward Analysis, Backward Analysis, and Choosing by the Question to Answer

In the **Data Flow** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, a critical decision when designing a static analysis rule is **which direction to propagate information through the program**. On the same *Control Flow Graph* (*CFG*), **forward data-flow analysis** propagates results from earlier points to later points, whereas **backward data-flow analysis** propagates requirements or relevant facts from points of use back to points that can reach them.

Choosing the direction starts from **the question that needs answering**, not from which analysis sounds "more advanced". In Java, both directions serve rules for variable initialization, constant values, `null` possibilities, live variables, dead code, data flowing into dangerous APIs, and many other problems. Combined with types, symbols, control flow, abstract interpretation, and bytecode analysis, they help explain warnings, verify *false positives*, and deploy rules in the IDE, build, and CI.

## 1. General Framework: CFG, IN, OUT, and Transfer Functions

A **CFG** consists of nodes (statements or *basic blocks*) and directed edges from a step that can run earlier to a step that can run later. For each node `n`:

- `pred(n)`: the set of predecessor nodes with edges pointing into `n`.
- `succ(n)`: the set of successor nodes with edges leaving `n`.
- `IN[n]`: information at the point **immediately before** executing `n`.
- `OUT[n]`: information at the point **immediately after** executing `n`.
- `F_n`: the **transfer function** representing `n`'s effect on the analysis information.
- `⊔` or `meet`: the operator combining information arriving from multiple paths; the exact operation varies by problem.

Example:

~~~java
int cost = 100;
if (member) {
    cost = 80;
}
charge(cost);
~~~

Simplified CFG diagram:

~~~mermaid
flowchart TD
    E["Entry: cost = 100"] --> B{"member?"}
    B -->|true| T["cost = 80"]
    B -->|false| J["Join point"]
    T --> J
    J --> C["charge(cost)"]
    C --> X["Exit"]
~~~

At `charge(cost)`, `cost`'s value depends on the conditional branch. Forward analysis can carry `cost`'s states from both branches to the join point. Backward analysis can start from `charge` using `cost` and trace relevant declarations/assignments.

**Core point:** both directions observe the same program yet have different **problems and boundary conditions**. They are not interchangeable CFG traversal modes for every rule.

## 2. Forward Analysis: What Happened Before Reaching Here?

**Forward analysis** propagates information along the direction of CFG edges, starting from **entry** or appropriate information sources. It fits when you want to know:

- Which definitions/assignments **may have reached** a variable use?
- Has a variable **definitely been initialized** before use?
- At a given point, what constant could a value hold, or could it be `null`?
- Which expressions or APIs has data marked untrusted propagated to?
- In what open/closed state is a resource after a sequence of operations?

### 2.1. Forward Analysis Equations

For a node-based analysis, the general form is typically written:

\[
IN[n] = \bigsqcup_{p \in pred(n)} OUT[p]
\]

\[
OUT[n] = F_n(IN[n])
\]

The symbol `⊔` here denotes the **combining operation appropriate for the analysis domain**. It may be **union** (`∪`), **intersection** (`∩`), or a join/meet on an abstract lattice; do not assume it is always set union.

At `entry`, a **boundary condition** must be supplied instead of relying solely on predecessors. For instance, parameters may be considered already defined, yet their concrete values remain unknown. The analysis must specify clearly which initial state it models.

### 2.2. Classic Example: Reaching Definitions

**Reaching definitions** answers: **which assignments/definitions can be the source of the value read at a node?**

~~~java
static int price(boolean discount, int quantity) {
    int unit = 100;                 // d1: unit = 100
    if (discount) {
        unit = 80;                  // d2: unit = 80
    }
    int total = unit * quantity;    // u1: reads unit
    return total;
}
~~~

Considering the definition set of `unit` alone:

| Location | Definition set of `unit` able to reach after node |
|---|---|
| After `d1` | `{d1}` |
| After `d2` on `discount == true` branch | `{d2}` — `d2` replaces (*kills*) `d1` |
| `discount == false` branch | `{d1}` |
| Before `u1`, where both branches meet | `{d1, d2}` |

Both `d1` and `d2` can be the source of `unit` at `u1`, though that does not mean both assignments supply values in a single run.

This problem is a **may-analysis**: concerned with whether **at least one path exists** allowing a definition to reach a use. For a simple intraprocedural form:

\[
OUT[n] = GEN[n] \cup \bigl(IN[n] \setminus KILL[n]\bigr)
\]

- `GEN[n]`: new definitions generated at node `n`.
- `KILL[n]`: old definitions of the same variable that are overwritten.
- At join points: typically takes the **union** of predecessor definition sets.

The result is a conservative approximation, potentially including definitions from a CFG path whose runtime conditions are unsatisfiable. Filtering infeasible paths requires condition/path-sensitive analysis.

### 2.3. Other Examples: Nullness and Constant Propagation

~~~java
static int lengthOrZero(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
~~~

A forward nullness analysis can propagate states:

~~~text
Entry:           text = MAYBE_NULL
True branch:     text = NULL      -> return 0
False branch:    text = NON_NULL  -> text.length()
~~~

At the `text.length()` call, only the `text != null` branch can arrive, giving the analyzer basis to treat the access as null-safe. Branching information comes from a **condition-annotated** CFG, not purely from raw predecessor sets.

Meanwhile, **constant propagation** propagates abstract values such as `CONST(5)` or `UNKNOWN`. When two branches assign different constants, the merged result may be "unknown single constant" even though the value actually belongs to a small set. That is a consequence of the chosen abstract domain.

## 3. Backward Analysis: What Will Still Be Needed Later?

**Backward analysis** propagates information **against the direction of CFG edges**. It fits when you want to know:

- Can a variable's current value **still be used in the future** before being overwritten?
- Will an expression **definitely be computed** on all paths from here to exit?
- For a check at the end to succeed, what initial conditions/values are required at the start?
- Which sources or assignments can a result at a **sink** depend on (backward dependency tracing)?
- Is an assignment statement actually needed for subsequent behavior?

In backward analysis, we typically write:

\[
OUT[n] = \bigsqcup_{s \in succ(n)} IN[s]
\]

\[
IN[n] = F_n(OUT[n])
\]

Here `OUT[n]` is information from **after the node** aggregated from successors, and `F_n` transfers it backward through the node's action to obtain `IN[n]`.

Boundary conditions are typically set at **exit** or target nodes of interest; for example, for intraprocedural live variables, no local variable needs to remain live after the method returns. Handling multiple exits, exceptions, or externally observable values depends on analysis scope.

### 3.1. Classic Example: Live Variables

A variable is **live** at location `p` if **there exists a path** from `p` to a **read** of its current value **before a new assignment** to that variable. This is a **backward**, **may-analysis** problem, using union (`∪`) at branch points.

Example:

~~~java
static int calculate(int input) {
    int a = input + 1; // n1
    int b = 42;        // n2
    int result = a * 2;// n3
    return result;     // n4
}
~~~

- `a`'s value after `n1` is **live** because `n3` will read it.
- The value assigned to `b` at `n2` is **never read before exit**, so `b` is not live after `n2`.
- `result`'s value after `n3` is live because `n4` uses it.
- This suggests `int b = 42;` is an assignment without useful effect in this example, yet **live-variable analysis alone is insufficient to delete arbitrary assignment statements**. If the right-hand side has side effects or can throw an exception, deleting the statement can alter behavior.

With a node as the unit of analysis:

\[
IN[n] = USE[n] \cup \bigl(OUT[n] \setminus DEF[n]\bigr)
\]

\[
OUT[n] = \bigcup_{s \in succ(n)} IN[s]
\]

Where:

- `USE[n]`: variables whose values are **read** in the node before being redefined in that node.
- `DEF[n]`: variables **defined/written** in the node.
- The operator `\` is **set difference**, not a Java operator.

Note: when a node represents an entire **basic block**, the block's `USE` contains only variables read **before any definition in that block**; `DEF` must be computed consistently in statement order. For statement-level nodes, computation is simpler.

### 3.2. Branching Example: A Variable Live on Only One Path Is Still Considered Live

~~~java
static void choose(boolean print, int input) {
    int value = input + 1;
    if (print) {
        System.out.println(value);
    }
    System.out.println("done");
}
~~~

Immediately **after** `int value = input + 1`, `value` is live because the `print == true` path reads the variable. On the `print == false` branch there is no read, yet may-liveness analysis keeps `value` in the post-assignment live set.

Proving that **every path** reads the value is a different question, requiring a *must* property and dedicated path handling.

### 3.3. Runnable Java Example: Backward Liveness

The following Java snippet simulates the four nodes `n1 ... n4` from the example above using a prebuilt CFG. The algorithm updates `OUT` from successors, then derives `IN`, iterating until stabilized.

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

public class BackwardLivenessDemo {
    public static void main(String[] args) {
        // n1: a = input + 1
        // n2: b = 42
        // n3: result = a * 2
        // n4: return result
        List<Set<String>> use = List.of(
            Set.of("input"), Set.of(), Set.of("a"), Set.of("result")
        );
        List<Set<String>> def = List.of(
            Set.of("a"), Set.of("b"), Set.of("result"), Set.of()
        );
        Map<Integer, List<Integer>> successors = Map.of(
            0, List.of(1), 1, List.of(2), 2, List.of(3), 3, List.of()
        );

        int count = use.size();
        List<Set<String>> in = new ArrayList<>();
        List<Set<String>> out = new ArrayList<>();
        for (int i = 0; i < count; i++) {
            in.add(new HashSet<>());
            out.add(new HashSet<>());
        }

        boolean changed;
        do {
            changed = false;
            for (int i = count - 1; i >= 0; i--) {
                Set<String> newOut = new HashSet<>();
                for (int next : successors.getOrDefault(i, List.of())) {
                    newOut.addAll(in.get(next));
                }

                Set<String> newIn = new HashSet<>(newOut);
                newIn.removeAll(def.get(i));
                newIn.addAll(use.get(i));

                if (!newOut.equals(out.get(i)) || !newIn.equals(in.get(i))) {
                    out.set(i, newOut);
                    in.set(i, newIn);
                    changed = true;
                }
            }
        } while (changed);

        for (int i = 0; i < count; i++) {
            System.out.printf("n%d: IN=%s, OUT=%s%n",
                i + 1, new TreeSet<>(in.get(i)), new TreeSet<>(out.get(i)));
        }
    }
}
~~~

Run with JDK 11+:

~~~bash
javac BackwardLivenessDemo.java
java BackwardLivenessDemo
~~~

Output for this CFG:

~~~text
n1: IN=[input], OUT=[a]
n2: IN=[a], OUT=[a]
n3: IN=[a], OUT=[result]
n4: IN=[result], OUT=[]
~~~

`b` does not appear in `OUT[n2]` because no later statement reads its value. Meanwhile `a` stays live across `n2` because it is read at `n3`. This example handles only **local variables and parameters** on a linear CFG; it does not analyze aliases, fields, side effects, exceptions, or build a CFG from Java source automatically.

## 4. Distinguishing Direction (Forward/Backward) from Property (May/Must)

These are **two independent classification axes**:

- **Forward/backward direction:** is analysis data propagated along CFG edges or in reverse?
- **May/must:** do we need to know whether a fact holds on **at least one path** or on **all relevant paths**?

| Typical problem | Direction | May / Must | Common combining method |
|---|---|---|---|
| **Reaching definitions**: which definitions can reach a use | Forward | May | **Union** of predecessor definition sets |
| **Definite assignment**: variable definitely assigned before use | Forward | Must | **Intersection** of assigned-variable sets on incoming paths |
| **Available expressions**: expression already computed on all paths with unchanged operands | Forward | Must | **Intersection** of available expression sets |
| **Live variables**: variable may still be read before being overwritten | Backward | May | **Union** of successor live-variable sets |
| **Very busy / anticipable expressions**: expression will definitely be evaluated on all paths before operands change (under an appropriate exit model) | Backward | Must | **Intersection** of successor expression sets |
| **Backward slicing**: which inputs/assignments can influence a target result | Backward along dependencies | May (typically possible dependencies) | Depends on dependence graph and search strategy |
| **Taint propagation from sources**: untrusted data may reach a sink | Commonly forward | May | Union/approximation of taint state along edges |
| **Weakest precondition**: initial condition required to guarantee a postcondition | Backward | Guarantee-related (*must*) | Logical condition transformation; not simply set union/intersection |

Do not memorize **union = forward** or **intersection = backward** as a rule of thumb. A forward *must* analysis typically uses intersection; a backward *may* analysis typically uses union.

### 4.1. Short Example: May and Must for the Same Situation

~~~java
int id;
if (useCached) {
    id = cachedId;
} else {
    id = loadId();
}
consume(id);
~~~

Before `consume(id)`:

- **Reaching definitions (forward/may):** both definitions of `id` can arrive.
- **Definite assignment (forward/must):** `id` was assigned on **every branch**, so the read is valid.
- **Liveness (backward/may):** `id`'s current value is live before `consume` because it is about to be read.

The three results do not contradict each other; they answer three different questions. If the code is edited so `id` is assigned in only one branch, Java can reject compilation because the local variable is not definitely assigned before reading. That illustrates the **must** property.

## 5. Choosing Direction from the Rule's Specific Question

A practical approach is rewriting the requirement as a question about **information sources** and **target points**:

| Question | Natural starting point | Advantageous direction |
|---|---|---|
| Can a parameter be `null` when reaching `user.getName()`? | Parameter state, assignments, and guarding branches | Forward, with edge refinement |
| Which assignments can produce `price`'s value at the calculation? | Definitions of `price` | Forward (reaching definitions); can also trace def-use backward from a specific use |
| Is `temp`'s value after assignment ever used later? | Subsequent uses of `temp` | Backward (liveness) |
| Which data influences a specific report/result? | Result value or sink expression | Backward dependency tracing (*backward slicing*) |
| Can request data flow to `Statement.executeQuery(String)`? | Identified untrusted sources | Forward (taint), or backward from sink to narrow scope |
| Was expression `a + b` definitely computed before this node? | Prior evaluations and assignments to `a`, `b` | Forward/must (available expressions) |
| Which expressions will definitely still be evaluated before operands change? | Subsequent expression evaluation points | Backward/must (very busy expressions) |
| To ensure the final statement never fails, what condition must hold before the snippet? | Postcondition of the snippet | Backward via precondition inference |

If the target is **a single sink point**, tracing backward from the sink can eliminate many irrelevant parts of the program. If you have **a known set of untrusted sources** and need to find all sinks they can reach, forward analysis is often more convenient. Many security tools combine **both directions**.

## 6. Same Security Example: Tracing Forward from Source and Backward from Sink

Consider a JDBC example assuming `rawName` may come from an untrusted HTTP request:

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

class SearchService {
    void search(Connection db, String rawName, boolean defaultMode)
            throws SQLException {
        String filter = "enabled = TRUE";             // d1

        if (!defaultMode) {
            filter = "name = '" + rawName + "'";      // d2
        }

        String sql = "SELECT id FROM users WHERE " + filter;
        try (Statement st = db.createStatement()) {
            st.executeQuery(sql).close();             // sink
        }
    }
}
~~~

Here `rawName` is an **assumed source** of untrusted data; a parameter name alone does not prove data came from a request. In a real application, the analyzer must trace from a controller/framework or configured contract.

### 6.1. Forward Analysis from Source

A forward *taint* analysis can:

1. Label `rawName` as `TAINTED` at entry if callers supply untrusted data.
2. On the `!defaultMode` branch, string concatenation taints `filter`.
3. On the other branch, `filter` receives a string literal, carrying no taint from `rawName`.
4. At the join point before constructing `sql`, the conservative state for `filter` is **maybe tainted**.
5. Concatenation produces `sql`, which is then passed to `Statement.executeQuery(String)`.

~~~mermaid
flowchart TD
    S["Source: rawName (tainted)"] --> B{"!defaultMode?"}
    B -->|true| T["filter = 'name = ' + rawName (tainted)"]
    B -->|false| C["filter = 'enabled = TRUE' (clean)"]
    T --> J["Join: filter MAYBE_TAINTED"]
    C --> J
    J --> Q["sql = constant + filter"]
    Q --> K["Sink: Statement.executeQuery(sql)"]
~~~

There is a **potentially risky value path** to the sink if `defaultMode == false`. That suffices for a may-taint security rule to issue a conditional warning; it does not mean every call to `search` is exploited.

### 6.2. Backward Analysis from Sink

Starting from the `sql` argument of `executeQuery(sql)`, a **backward slicing** engine can:

1. Locate the assignment that created `sql`.
2. Follow data dependence to variable `filter`.
3. Find definitions `d1` and `d2` that can reach the use of `filter`.
4. For `d2`, trace back through string concatenation to `rawName`.
5. For `d1`, confirm it is a string literal.
6. Combine with branch conditions to construct an **evidence path** from `rawName` to the sink.

**Important:** backward slicing traverses **data/control dependence relations** (typically built from CFG, def-use, and semantic info); it is not identical to mechanically running the CFG in reverse. Tracing can uncover **candidate sources**, yet concluding SQL injection requires verifying API types, data transformations, path feasibility, and whether adequate protections exist.

### 6.3. Fix That Changes the Data Path

For queries conditionally looking up a name, a safer way is using fixed SQL statements and parameterization:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

class SafeSearchService {
    void search(Connection db, String rawName, boolean defaultMode)
            throws SQLException {
        String sql = defaultMode
            ? "SELECT id FROM users WHERE enabled = TRUE"
            : "SELECT id FROM users WHERE name = ?";

        try (PreparedStatement ps = db.prepareStatement(sql)) {
            if (!defaultMode) {
                ps.setString(1, rawName);
            }
            try (var rows = ps.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}
~~~

The value `rawName` is **bound as data** via `setString(...)`. Never concatenate untrusted values into **SQL structure** (table names, column names, or operators) and assume merely using `PreparedStatement` makes it safe. When dynamic SQL identifiers are needed, select from an allowlist rather than arbitrarily placing `?` placeholders for table/column names.

In both analysis approaches, **API symbols** allow distinguishing `Statement.executeQuery(String)` from `PreparedStatement.executeQuery()`. Types, CFG, and data flow must work together for accurate warning messages.

## 7. The Worklist Algorithm: Iterating to a Fixed Point

A CFG with loops contains cycles, so a single pass is usually **not enough**. Forward or backward analyses typically use a **worklist** algorithm, repeatedly updating states until nothing changes.

### 7.1. Bidirectional Pseudocode

**Forward** (function names are illustrative):

~~~text
IN[entry] = boundary
initialize IN/OUT of other nodes according to analysis domain
worklist = nodes to process

while worklist is not empty:
    n = pop a node
    newIN = combine(OUT[p] for p in pred(n))
    if n is entry: combine/apply boundary appropriately
    newOUT = transferForward(n, newIN)

    if IN[n] or OUT[n] changed:
        save new state
        add succ(n) to worklist
~~~

**Backward**:

~~~text
OUT[exit] = boundary
initialize IN/OUT of other nodes according to analysis domain
worklist = nodes to process

while worklist is not empty:
    n = pop a node
    newOUT = combine(IN[s] for s in succ(n))
    if n is exit: combine/apply boundary appropriately
    newIN = transferBackward(n, newOUT)

    if IN[n] or OUT[n] changed:
        save new state
        add pred(n) to worklist
~~~

In actual implementations, boundary assignment, synthetic entry/exit handling, **top/bottom** initialization, and node ordering must be consistent with analysis type (may/must), value domain, and propagation direction. Do not copy pseudocode verbatim while overlooking boundary conditions.

### 7.2. Why and When Does the Algorithm Terminate?

With finite domains (e.g., sets of variables/definitions on a finite CFG) and monotonic transfer functions, updates along the chosen ordering reach a **fixed point**. With infinite domains (such as integer intervals), tools may use **widening** to guarantee termination and **narrowing** to regain precision.

Loop example:

~~~java
int value = 0;
while (condition()) {
    value++;
}
consume(value);
~~~

Attempting to store every concrete possible value of `value` can cause state counts to grow without bound. An interval analysis might approximate the value as `[0, +∞)` at certain points rather than enumerating every integer. Broadening approximations helps the analysis terminate, though it may produce *may* warnings that do not occur on real execution paths.

### 7.3. Traversal Order Affects Performance

When propagating **forward**, processing nodes closer to entry first usually spreads information downstream faster. For **backward** analysis, processing nodes closer to exit first can be more efficient. In CFGs with loops, a suitable order (such as reverse postorder or a variant) can reduce update counts, without **changing the definition of the problem**.

## 8. Factors That Can Change the Result

### 8.1. Branches, Joins, and Infeasible Paths

~~~java
static void check(int n) {
    if (n < 0) {
        return;
    }
    if (n < 0) {
        warn(); // infeasible if n does not change
    }
}
~~~

A *path-insensitive* analysis may merge facts and conclude a path to `warn()` exists in the CFG, even though the conditions contradict each other. A path-sensitive analysis or one with stronger constraint propagation can prune this path. **Forward/backward direction does not by itself determine path sensitivity.**

### 8.2. Exceptions and Abnormal Termination

~~~java
static void process(Resource resource) {
    resource.open();
    resource.write();  // may throw an exception
    resource.close();
}
~~~

If `write()` throws an exception, `close()` may not run; a resource-leak rule must consider **exception edges**. Forward analysis can track resource state starting from `open()`, whereas backward analysis can check from exit points whether a resource must be closed before leaving. Both need sensible CFGs and API models.

In Java applications, `try-with-resources` is the standard way to ensure `close()` is called by language mechanics upon leaving a block. Still, exception behavior occurring during closing must be modeled if rules check in detail.

### 8.3. Intraprocedural vs. Interprocedural Scope

- **Intraprocedural:** analyzes within a single method, using summaries/approximations at out-of-scope calls.
- **Interprocedural:** tracks data and control across methods; may require call graphs, override resolution, context sensitivity, and library summaries.
- **Aliasing:** two variables reference the same object; writing through one reference can affect state observed through the other.
- **Reflection, dynamic proxies, dependency injection:** can make call targets hard to determine and require additional modeling.
- **Concurrency:** happens-before relations, shared data, and synchronization can make sequential analysis insufficient for reasoning about behavior.

Information propagation direction is just **one design dimension**. Precision also depends on abstract domains, scope, language semantics, library models, and analysis cost.

## 9. Source Code, Bytecode, and Java Tools

Data-flow analysis can start from:

1. **`.java` source code:** parser builds AST, compiler resolves types/symbols; CFG and def-use relations are built from statements, expressions, and their effects.
2. **`.class`/`.jar` bytecode:** analyzes JVM instructions, local slots, operand stack, jump edges, and exception handler tables; many tools build an intermediate representation (*IR*) to compute data flow more easily.

Not every source line maps to one bytecode node; constructs like short-circuiting, `try/finally`, lambdas, or generics can compile into multiple instructions. When reading bytecode warnings, understand the data path as a **path through intermediate instructions/values**, sometimes mapped back to Java positions.

Examples in the Java ecosystem (common characteristics, not strict boundaries):

| Tool | Relationship to this topic |
|---|---|
| **Checkstyle** | Primarily checks source style/structure rules; ill-suited for deep data-flow reasoning |
| **PMD** | Provides AST rules and some data-flow mechanisms depending on rule/version |
| **Error Prone** | Uses Java compiler context, AST, types/symbols; rules can leverage pattern-based reasoning |
| **SpotBugs** | Analyzes bytecode, applying many detectors involving CFGs and data flow |
| **Specialized security analyzers** | Can perform interprocedural taint analysis from sources to sinks or backward tracing from sinks |

Do not equate a tool's name with a single algorithm; capability depth and configuration depend on versions.

## 10. Reading Warnings and Choosing Analyses in IDE, Build, CI

Given a hypothetical warning:

~~~text
SearchService.java:15
POSSIBLE_SQL_INJECTION:
Untrusted rawName may reach Statement.executeQuery(String)
Path: rawName -> filter (conditional assignment) -> sql -> executeQuery
~~~

Read the warning with four questions:

1. **Where did the information originate?** Which taint source was marked, or which sink was used to trace backward?
2. **What did the analysis direction answer?** Forward analysis can prove *a value propagation path exists*; backward slicing can list dependent sources without automatically confirming all are dangerous sources.
3. **Did a join point lose precision?** A clean branch and a tainted branch typically produce a **maybe tainted** state, not definitely tainted.
4. **Is the reported path actually feasible and is the API right?** Check branches, exceptions, sanitizers, API types/symbols, classpath, and library models before classifying *true positive* vs. *false positive*.

Steps to bring rules into a project:

- **Rule design:** write a clear question, choose forward/backward, may/must, state domain, and required assumptions. Prepare examples that must warn and examples that must not warn.
- **In the IDE:** favor fast local analyses or summaries for coding feedback; recognize when results are temporarily indeterminate due to incomplete code being typed.
- **In the build:** run with the right JDK, dependencies, source level, and required bytecode; manage rulesets for reproducible results.
- **In CI:** report rule ID, severity, location, evidence steps, and diff against baseline; prioritize new warnings with high potential impact.
- **Triage and refinement:** verify data paths, branch conditions, aliases, and APIs. When a warning is wrong, document why, refine the rule or narrow suppression; after fixing a bug, re-run analysis.

Never conclude a rule is guaranteed accurate merely because it uses *data flow*. **Quality depends on the precision of facts, assumptions, and interpretation**, in both forward and backward analyses.

## 11. Self-Check Exercises

### Exercise 1. Choosing Direction

~~~java
int temporary = calculate();
int result = input * 2;
return result;
~~~

To check whether the assignment `temporary` has its value used later, should you choose forward or backward analysis? Name the problem.

### Exercise 2. Reaching Definitions and Definite Assignment

~~~java
int score = 0;                // d1
if (passed) {
    score = 10;               // d2
}
publish(score);
~~~

At `publish(score)`, which definitions **can** reach? Is `score` **definitely assigned** on all paths? Do the two answers contradict each other?

### Exercise 3. May and Must

Two branches meet before `use(x)`. Branch A assigns `x = 1`, branch B does not assign `x`. If `x` is a previously unassigned local variable, is reading `x` valid in Java? Which operation should forward/must analysis use to combine states?

### Exercise 4. Security Taint

~~~java
String value = request.getParameter("q");
String safe = value == null ? "" : value.trim();
stmt.executeQuery("SELECT * FROM t WHERE name = '" + safe + "'");
~~~

If `request.getParameter` is an untrusted source, why doesn't `trim()` remove the SQL injection risk? What should a forward analysis track? What steps should backward tracing from `executeQuery` look for?

### Exercise 5. Loops

~~~java
int i = 0;
while (i < limit) {
    i++;
}
System.out.println(i);
~~~

Why might a data-flow algorithm have to traverse the loop multiple times? Does backward traversal mean running Java code backward?

### Suggested Answers

1. Choose **backward / live-variable analysis** to see whether `temporary`'s value is read before being overwritten. In this example it is not read. However, do not delete `calculate()` without checking whether the call has side effects or can throw exceptions.
2. **Reaching definitions (forward/may):** `{d1, d2}`. **Definite assignment (forward/must):** `score` is assigned on all paths because `d1` precedes the condition. The two problems ask different questions, so there is no contradiction.
3. **Invalid** if a path reaches `use(x)` with `x` unassigned. For definite assignment, at the join point the "assigned" fact must hold on **every path**; the simple set formulation uses **intersection**.
4. `trim()` only removes leading/trailing whitespace; it does not neutralize dangerous SQL syntax. Forward analysis tracks request data → `value` → `safe` → SQL concatenation → sink; backward tracing goes from the `executeQuery` argument through concatenation and assignments back to `getParameter`, while checking feasible paths and real APIs. The typical fix is `PreparedStatement` with proper parameter binding.
5. The back edge to the loop header creates a cycle; results propagated across an iteration can change the state at the loop header, requiring iteration until a fixed point or stable approximation. **Backward analysis** propagates **analysis information** in reverse across CFG edges; the Java program still executes normally.

## 12. Key Takeaways

- **Forward analysis:** "Given what happened earlier, which states can/must hold here?" Typical examples: reaching definitions, definite assignment, constant/nullness/taint propagation.
- **Backward analysis:** "For later operations to work or be used, what information must still hold here?" Typical examples: liveness, very busy expressions, weakest preconditions, and backward dependency tracing.
- **May/must is orthogonal to direction:** may generally combines possibilities, must requires proof across all paths; union/intersection operators depend on the domain and data representation.
- **CFG determines propagation paths; transfer functions determine statement effects; join/meet handles merge points; worklist finds fixed points** in the presence of loops.
- **A warning is meaningful when it specifies the question, reasoning direction, assumptions, and evidence path.** For real-world Java code, types/symbols, exceptions, aliases, library models, and sometimes interprocedural analysis are also required.

The question to ask before choosing an algorithm is: **"Do I need to propagate evidence from where information is created to where it is used, or trace backward from where a result is needed to see what facts influence it?"**
