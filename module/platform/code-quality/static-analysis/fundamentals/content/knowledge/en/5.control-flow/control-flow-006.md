# Branch Points, Merge Points, and Node Reachability

In the **Control Flow** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we explore three foundational concepts of a **Control-Flow Graph** (**CFG**): **branch points**, **merge points**, and **node reachability**.

These form the basis for a Java source or bytecode static analysis tool to reason about whether an instruction can execute, whether a `null` check protects an access, whether a resource can be forgotten along an exceptional branch, or whether input data can reach a sensitive API. Those results help developers read warnings, recognize *false positives*, and configure rules in IDEs, builds, and CI.

## 1. From Java Source Code to Control-Flow Graph

An **AST** (Abstract Syntax Tree) tells where an expression, statement, or declaration sits in code structure. A **CFG** tells **after an execution step, which step the program can transition to next**.

A CFG typically contains:

- **Nodes**: can represent a statement, an expression, or a full **basic block** — a consecutive sequence of instructions with one entry point and one exit point under normal control flow.
- **Directed edges**: represent possible control transfers from one node to another. They can carry labels such as `true`, `false`, exceptional edge, loop back edge, etc.
- **Entry node**: starting point of a function or region under analysis.
- **Exit node**: modeled termination point. A method may have multiple `return` or `throw` statements; a CFG may merge them into a synthetic exit node, or keep separate exit-node types.

**Note:** CFG shape depends on granularity and the tool. A parser may provide the AST, while an analyzer uses IR or bytecode to construct the CFG. One should not assume each line of source code always equals one CFG node.

### First Example

~~~java
static int evaluate(int points) {
    int result = 0;
    if (points >= 50) {
        result = 1;
    } else {
        result = -1;
    }
    return result;
}
~~~

A simplified block-level CFG:

~~~mermaid
flowchart TD
    A["Entry: result = 0"] --> B{"points >= 50?"}
    B -->|true| C["result = 1"]
    B -->|false| D["result = -1"]
    C --> E["return result"]
    D --> E
    E --> F["Exit"]
~~~

In this diagram:

- `B` is a **branch point**: the condition determines the next edge.
- `C` and `D` are two alternative branches of the `if/else` statement.
- `E` is the **merge/join point** of the two branches.
- From `Entry`, there are **paths** to all drawn nodes; however, **in a single call**, only one of `C` or `D` executes, depending on `points`.

## 2. What Is a Branch Point?

A branch point is a place where the CFG has **multiple outgoing control edges**, usually corresponding to a decision or multiple possible outcomes. For a normal boolean check, there are two edges: `true` and `false`.

Example:

~~~java
if (ready) {
    submit();
}
logAttempt();
~~~

Control flow can be sketched as:

~~~mermaid
flowchart TD
    A{"ready?"} -->|true| B["submit()"]
    A -->|false| C["logAttempt()"]
    B --> C
    C --> D["Continue"]
~~~

If `ready == false`, `submit()` is skipped, while `logAttempt()` can still execute. For an `if` without `else`, the `false` edge typically goes directly to what follows the `if` statement.

### 2.1. Java Constructs That Create Branches

| Construct | Possible Transitions | What to Watch For |
|---|---|---|
| `if / else` | Condition true or false | `else` branch may be absent; either branch can exit early |
| `while`, `for`, `do-while` | Enter loop body or exit | Has a **back edge**; `break`, `continue` change targets |
| `switch` | Select branch by expression value | Classic `switch` can *fall through*; arrow syntax avoids fall-through between arms |
| `&&`, `\|\|` | Can skip evaluating the right operand | *Short-circuiting* creates branches right inside expressions |
| `?:` | Choose expression to the left or right of `:` | Does not always evaluate both expressions |
| `try / catch / finally` | Normal or exceptional path | Must model exceptional edges and `finally` behavior |
| `return`, `throw` | Leave current region or transfer to exception handling | Typically no normal continuation edge immediately after the statement |
| `break`, `continue` | Jump to target in enclosing loop/`switch` | Not like a sequential edge to the next statement |

Method calls can also create **exceptional edges** in fine-grained CFGs, because calls can throw exceptions. Not all CFGs display these edges.

### 2.2. Hidden Branching in Short-Circuit Expressions

~~~java
static boolean canProceed(String token, boolean enabled) {
    return enabled && token != null && !token.isBlank();
}
~~~

Java evaluates `&&` from left to right and stops once an operand is `false`. Thus the call `token.isBlank()` **can only be evaluated** if `enabled == true` and `token != null`.

~~~mermaid
flowchart TD
    A{"enabled?"} -->|false| F["return false"]
    A -->|true| B{"token != null?"}
    B -->|false| F
    B -->|true| C["Evaluate token.isBlank()"]
    C --> D["Negate result then return"]
~~~

An analyzer looking only at the AST sees all three subexpressions, yet must understand short-circuit semantics to reason accurately about call reachability. The same principle applies to `||`: when the left side is `true`, the right side is not evaluated.

## 3. What Is a Merge Point?

A **merge point** (join point) is where **multiple control paths can enter the same node**. In the first `if/else` example, the two paths `result = 1` and `result = -1` converge at `return result`.

From a data-flow analysis perspective, the tool needs to determine which state **can** still hold after branches meet. Depending on which branch was taken, `result` is `1` or `-1`; without knowing the input `points`, the analyzer cannot assert a single unique value.

### 3.1. Control Merge Differs from Data Join

- **CFG merge**: multiple edges enter a single node.
- **State join in data-flow analysis**: combines abstract states from incoming edges. For instance, one branch proves `NON_NULL` while the other allows `NULL`, so after joining the state is typically `MAYBE_NULL`.
- **φ (*phi*) operation in SSA**: represents selecting the value of the same variable defined along different branches. Not every CFG tool uses SSA or displays φ nodes.

Example:

~~~java
String label;
if (preferDefault) {
    label = "guest";
} else {
    label = request.getParameter("label"); // may be null
}
System.out.println(label.length());        // possible NullPointerException
~~~

At the node after `if/else`, `label` has been assigned on both branches (satisfying **definite assignment**), yet is not guaranteed non-`null`. Nullness analysis can combine:

~~~text
true branch:  label ∈ NON_NULL
false branch: label ∈ MAYBE_NULL
                     |
                join / merge
                     v
after if:     label ∈ MAYBE_NULL
~~~

The analyzer has grounds to report a `NullPointerException` risk at `label.length()`. The evidence is that **at least one path can bring `null` to the access**, rather than every path failing.

### 3.2. Not Every Pair of Branches Merges Before the Next Statement

~~~java
static int countChars(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
~~~

~~~mermaid
flowchart TD
    A{"text == null?"} -->|true| B["return 0"]
    A -->|false| C["return text.length()"]
    B --> X["Exit"]
    C --> X
~~~

In the method above, the `true` branch **exits early** and does not flow into `text.length()`. Thus, at the dereference node, the only path from the condition to it is the `text != null` branch. A path-aware analyzer can infer that this call is null-safe, under the assumption that the local parameter `text` is not reassigned between the two points.

In a CFG with a synthetic `Exit` node, the two branches can still meet at `Exit`, yet that **does not mean** they meet at `return text.length()`. When reading a warning, check **which merge point** is being referred to.

### 3.3. A Merge Point Is Not Guaranteed to Be Executed

A node with two incoming edges does not mean every path from a condition passes through it. For example, another branch might `return`, `throw`, enter a non-terminating loop, or transfer elsewhere. **Post-dominance** is a stronger notion: a node post-dominates another when every valid terminating path from the latter passes through it (with a clearly defined exit).

Thus, **“has multiple incoming edges”** and **“all paths must pass through”** are two different statements.

## 4. Node Reachability

Given a directed CFG `G = (V, E)` and a starting node `entry`, node `v` is called **reachable from entry** if there exists a sequence of directed edges:

\[
entry = v_0 \to v_1 \to \cdots \to v_k = v
\]

In pure graph terms, only **at least one path** is required. The node does not need to appear in every execution. A path of length 0 shows `entry` is reachable from itself.

**Reachability is a *may* property, not a *must* property.**

~~~java
static void demo(boolean publish) {
    validate();
    if (publish) {
        send();
    }
    audit();
}
~~~

- `validate()` comes before the branch and executes in calls reaching it without an exception or early exit.
- `send()` **is reachable in the CFG**, but only runs when `publish == true` and nothing blocks execution beforehand.
- `audit()` is reachable via both the `true` and `false` branches of `if` in a normal-flow CFG; if `validate()` or `send()` throws an uncaught exception, `audit()` might not run.

To conclude a node is traversed on **all paths**, stronger analyses such as **dominance**, **post-dominance**, branch-condition checks, or path proofs are needed. Reachability alone is insufficient.

### 4.1. Finding Reachable Nodes via Graph Traversal

A basic algorithm is **DFS** (depth-first search) or **BFS** (breadth-first search) starting at `entry`. Each time a node is visited, mark it and enqueue/push targets of outgoing edges. With finite nodes and edges, marking visited nodes ensures termination; typical complexity is `O(|V| + |E|)`.

The following standalone Java program uses a small CFG in adjacency-list form:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class ReachabilityDemo {
    static Set<String> reachable(Map<String, List<String>> graph, String entry) {
        Set<String> visited = new LinkedHashSet<>();
        Deque<String> queue = new ArrayDeque<>();
        queue.add(entry);

        while (!queue.isEmpty()) {
            String node = queue.removeFirst();
            if (!visited.add(node)) {
                continue; // already visited this node
            }
            for (String next : graph.getOrDefault(node, List.of())) {
                if (!visited.contains(next)) {
                    queue.addLast(next);
                }
            }
        }
        return visited;
    }

    public static void main(String[] args) {
        Map<String, List<String>> graph = Map.of(
            "entry", List.of("check"),
            "check", List.of("approved", "rejected"),
            "approved", List.of("join"),
            "rejected", List.of("join"),
            "join", List.of("exit"),
            "exit", List.of(),
            "orphan", List.of("exit")
        );

        Set<String> reached = reachable(graph, "entry");
        System.out.println(reached);

        Set<String> unreachable = new LinkedHashSet<>(graph.keySet());
        unreachable.removeAll(reached);
        System.out.println("Unreachable: " + unreachable);
    }
}
~~~

Compile and run with JDK 11+:

~~~bash
javac ReachabilityDemo.java
java ReachabilityDemo
~~~

Output (the order of reachable nodes reflects edge order in the lists):

~~~text
[entry, check, approved, rejected, join, exit]
Unreachable: [orphan]
~~~

Node `orphan` has an edge **to** `exit`, yet no path from `entry` **to** `orphan`. Reversing edge directions answers a different question. To know “can node B be reached from node A?”, preserve edge direction and pick **A** as the starting point.

This program only traverses **a pre-built graph**; it does not parse Java to build a CFG and does not evaluate runtime path conditions.

### 4.2. Unreachable in the CFG Differs from Infeasible Paths

Observe two levels of conclusion:

1. **Structurally unreachable:** there is no edge path at all from `entry` to a node in the constructed CFG. This is a strong conclusion under the chosen graph model.
2. **Path exists in CFG, but path condition is unsatisfiable:** the graph has a path to the node, yet every such path is ruled out by value constraints. Proving this requires semantic analysis, constants, path conditions, or techniques such as abstract interpretation/SMT.

Example:

~~~java
static void contradiction(boolean allowed) {
    if (allowed && !allowed) {
        System.out.println("No boolean input can reach here");
    }
}
~~~

In a conservative CFG representation, a `true` edge from the condition to the `println` call may still exist. However, because the same local `allowed` cannot be simultaneously true and false in this evaluation, **the `true` branch is infeasible**. An analyzer with strong enough condition reasoning can prove this; plain BFS on a CFG cannot.

Another example:

~~~java
static void bounded(int length) {
    if (length < 0) {
        return;
    }
    if (length < 0) {
        report(); // infeasible if length is unchanged
    }
}
~~~

There is a structural path from `entry` through the second condition to `report()`, yet every path reaching that point has already eliminated `length < 0`. A **path-sensitive** tool can recognize this; a tool that does not track correlations may over-warn or miss optimization opportunities.

Conversely, **failing to find a feasible path with a bounded analyzer does not automatically prove no feasible path exists**: missing library models, loops, or complex conditions can leave the result “unknown.”

### 4.3. Unreachable Code and Java Compiler Rules

In Java, the `javac` compiler checks for *unreachable statements* according to deterministic language rules. The following example intentionally **does not compile** if uncommented:

~~~java
static void invalid() {
    return;
    // System.out.println("x"); // if uncommented, becomes an unreachable statement
}
~~~

Here the line after `return` is only shown as a comment so the example stays valid. When uncommented, the compiler rejects the unreachable statement. However, `javac` does not perform arbitrary value reasoning or prove path infeasibility across the entire program; that is why static analysis tools remain useful for finding latent *dead code* or state-dependent bugs.

## 5. Loops: Back Edges and Repeated Merge Points

Loops introduce **cycles** into the CFG. A single execution can pass through the same node many times:

~~~java
static int countValid(int[] values) {
    int i = 0;
    int count = 0;

    while (i < values.length) {
        if (values[i] > 0) {
            count++;
        }
        i++;
    }
    return count;
}
~~~

~~~mermaid
flowchart TD
    A["i = 0; count = 0"] --> B{"i < values.length?"}
    B -->|false| F["return count"]
    B -->|true| C{"values[i] > 0?"}
    C -->|true| D["count++"]
    C -->|false| E["i++"]
    D --> E
    E -->|back edge| B
~~~

Node `B` receives both an edge from initialization and a **back edge** from the loop body. This is where states across multiple iterations must be combined. Node `E` merges the two branches of the inner `if` statement.

**Reachability** does not mean **guaranteed termination**: if the loop condition is always true and there is no feasible exit branch, nodes after the loop may never execute in practice. Plain CFG traversal may still mark the exit node reachable if the CFG retains an unpruned `false` edge.

### 5.1. Distinguishing `break` and `continue`

~~~java
static void process(int[] items) {
    for (int value : items) {
        if (value < 0) {
            continue; // to next iteration
        }
        if (value == 0) {
            break;    // exit loop
        }
        consume(value);
    }
    finish();
}
~~~

- `continue` transfers control to the update/check step of the appropriate loop, without jumping straight to `finish()`.
- `break` transfers to the code **after the loop** (or the target of a labeled statement, if applicable).
- `consume(value)` does not execute on an iteration where `value < 0` or `value == 0`; it remains **reachable** when a positive value occurs.
- `finish()` can execute if the loop finishes normally or hits `break` and no abnormal exit occurs beforehand.

When building a CFG, omitting `break`/`continue` edges can corrupt conclusions about which statements are guarded by conditions, which statements can run, and which values reach a merge point.

## 6. Exceptions, `return`, and `finally` Change Reachability

A CFG with only sequential/conditional edges is insufficient for rules requiring high precision on **resources**, **exceptions**, or **security**.

~~~java
static void save(Repository repository, Order order) {
    try {
        repository.write(order); // may throw RuntimeException
        audit("saved");
    } catch (RuntimeException ex) {
        audit("failed");
    } finally {
        metrics.increment();
    }
    notifyCompletion();
}
~~~

Key control paths:

- If `repository.write(order)` completes normally: goes to `audit("saved")`, then `finally`, and can reach `notifyCompletion()`.
- If `repository.write(order)` throws a `RuntimeException` handled by `catch`: goes to `audit("failed")`, then `finally`, and can reach `notifyCompletion()`.
- If an **unhandled** exception occurs, `finally` still executes when leaving `try` per Java rules (excluding situations outside the normal Java execution model such as forced process termination), yet `notifyCompletion()` may **not be reached**.
- If `audit(...)` or `metrics.increment()` itself throws an exception, the path and exit outcome change; `finally` in particular can complete abruptly and mask the prior completion reason.

With `try-with-resources`, resource closing is generated/orchestrated automatically, and exceptions during closing must also be considered. **Do not conclude that a statement after `try` is always reachable simply because it sits right after `}` in source code.**

For classic `switch`, consider potential **fall-through** from one `case` to the next when `break`/`return`/`throw` is missing; with `case ... ->` arrow arms, transitions differ. These semantic details determine the actual edges.

## 7. Combining Reachability with Dominance

A node `d` **dominates** node `n` if **every path from `entry` to `n` passes through `d`**. By standard definition, a node dominates itself. This is a stronger condition than “there is a path from `d` to `n`.”

Example:

~~~java
static void sendIfReady(User user) {
    if (user == null) {
        return;
    }
    send(user.getEmail());
}
~~~

The check `user == null` lies on every normal control path to `user.getEmail()`; and the `null` branch exits the method. Thus, a branch-aware analysis can conclude that the dereference executes only on the `user != null` branch.

**Merely seeing a `null` check higher up in the file is not enough.** Consider:

~~~java
static void unsafe(User user) {
    if (user == null) {
        logMissing();
    }
    send(user.getEmail()); // the user == null path can still arrive
}
~~~

Here both the `null` branch and the other branch reach the call; the check exists, yet **does not block** the failing case.

Another question is whether a node executes **on every path from entry to exit**. For that, consider **post-dominance** and clarify how exits via exceptions, returns, or infinite loops are modeled. Remember that dominance is a relation between **nodes and paths**; by itself it does not prove which value condition holds.

## 8. Merge Points and Abstract Interpretation

Static analyzers often need to answer questions such as: “Is this value definitely non-null?”, “Is the resource still open?”, “Is the variable initialized?”, “Can untrusted data reach here?”.

They can track **abstract states** instead of all concrete values. A simple domain for nullness is:

| State | Meaning |
|---|---|
| `BOTTOM` | No feasible path recorded reaching this location yet (empty state) |
| `NULL` | Value is definitely `null` on the paths under consideration |
| `NON_NULL` | Value is definitely non-`null` |
| `MAYBE_NULL` | May be `null` or non-`null` |

At a **data join point**, the analyzer takes the *join* of states coming from branches. Example:

~~~text
join(NON_NULL, NON_NULL) = NON_NULL
join(NULL, NON_NULL)     = MAYBE_NULL
join(MAYBE_NULL, NULL)   = MAYBE_NULL
join(BOTTOM, NON_NULL)   = NON_NULL
~~~

This is a simple illustrative domain, not a fixed format across every tool. In a conservative nullness analysis, `MAYBE_NULL` at a dereference site can trigger a warning.

### 8.1. Loops Require Iterating to a Fixed Point

In a loop, state at the loop start is influenced by **the first entry** and **subsequent back edges**. Thus, an analyzer can use a *worklist algorithm*:

1. Initialize state at `entry`.
2. Propagate state across edges using each node's **transfer function**.
3. At nodes with multiple incoming edges, take the **join** with known state.
4. If the node's state changes, add successor nodes to the worklist.
5. Stop when no state changes anymore: a **fixed point** is reached, or apply approximation strategies to ensure termination on infinite domains.

~~~mermaid
flowchart TD
    A["Input state"] --> B["Transfer through block"]
    B --> C["Join into target state"]
    C --> D{"Did target state change?"}
    D -->|Yes| E["Add successors to worklist"]
    E --> B
    D -->|No| F["No need to reprocess this branch"]
~~~

**CFG reachability** answers whether an edge path to a node exists. **Data-flow analysis** adds value state along those paths. **Abstract interpretation** provides the basis for safe approximation and fixed-point computation for analyses such as nullness, constant propagation, or taint.

A conservative analyzer can **over-warn** if it cannot prove a branch is infeasible. Conversely, if it omits exceptional edges or mismodels libraries, it can **miss** an error-causing path.

## 9. Source Code and Bytecode: Where Does the CFG Come From?

For Java, there are two common directions:

| Analysis Source | Input Units | Strengths | What to Be Careful About |
|---|---|---|---|
| **Source code `.java`** | AST, types, symbols, and source positions | Explains rules directly on expressions/statements; IDE feedback | Needs parser/JDK, classpath, and handling of code being edited |
| **Bytecode `.class` / `.jar`** | JVM instructions, jumps, exception tables, calls | Analyzes built code and sourceless libraries; works directly with JVM branches | Does not preserve original `if`/`for` structure, comments, or all variable names; needs debug mapping to report back to source |

In bytecode, for example, conditional jump instructions like `ifeq` or `ifnonnull`, jump instructions like `goto`, `tableswitch`/`lookupswitch`, and exceptional edges help construct the CFG. A Java `&&` expression can become **multiple bytecode branches** even though it is one compound logical expression in the AST.

**Branch points, merge points, and reachability apply to both approaches**, though node/edge shapes and accompanying source info can differ. A warning such as “this path reaches `Statement.executeQuery`” must be understood in light of the CFG and data-flow model the tool actually built.

## 10. Applying to Bug and Security Warnings

### 10.1. Potentially Null Dereference Warning

~~~java
static int sizeOf(String text, boolean log) {
    if (text == null && log) {
        System.out.println("empty");
    }
    return text.length();
}
~~~

If `text == null` and `log == false`, the log branch is skipped and execution still reaches `return text.length()`. If both are true, the program logs and still reaches the dereference. Thus, merely spotting `text == null` cannot justify concluding the code has a safe null guard.

Analysis must examine **edges from the condition** and **the merge point before dereference**. Replacing the handler branch with `return 0;` or designing a proper guard blocks the `null` path.

### 10.2. SQL Injection Warnings Need a Path to a Sink

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

class Lookup {
    void search(Connection db, String suppliedName, boolean rawMode)
            throws SQLException {
        String sql;
        if (rawMode) {
            sql = "SELECT id FROM users WHERE name = '" + suppliedName + "'";
        } else {
            sql = "SELECT id FROM users WHERE active = TRUE";
        }
        try (Statement statement = db.createStatement()) {
            statement.executeQuery(sql).close();
        }
    }
}
~~~

Suppose `suppliedName` comes from an untrusted source:

- **Branching:** `rawMode` chooses between an SQL query concatenating input and a constant SQL query.
- **Merge:** both branches pass `sql` to `executeQuery(sql)`.
- **Reachability:** there is a control path from the `rawMode == true` branch to the sink `Statement.executeQuery(String)`.
- **Taint/data flow:** CFG alone is not enough to conclude injection; we must see the **value** from `suppliedName` flow through string concatenation to the `sql` argument at the sink without being bound as an SQL parameter.

**The appropriate fix** for the name-lookup branch is using `PreparedStatement` with a `?` placeholder and binding data via `setString(...)`, not just renaming variables or silencing the warning.

### 10.3. Triaging False Positives via Evidence Paths

For a warning saying “node N reachable with null/tainted value,” inspect in order:

1. **Are the entry point and target node right?** Which dereference, resource operation, or sink API is the target node?
2. **Does the edge path from entry to there actually exist in the built CFG?** Were `return`, `throw`, `break`, `continue`, short-circuiting, or `finally` overlooked?
3. **Can the path conditions be satisfied simultaneously?** A path in the CFG may be infeasible due to contradictory conditions.
4. **Is data state computed accurately at the merge?** A value may be `MAYBE_NULL` even if one branch is safe.
5. **Is the library and API context accurate?** Missing classpath, exception models, or framework semantics can reduce precision.

**True positive** means the warning reflects an actual bug/risk in context; **false positive** is a path reported by the tool that does not lead to the described bug. **False negative** is a bug-causing path that is missed. You cannot judge a warning solely by algorithm sophistication; verify the evidence and analysis assumptions.

## 11. Integrating CFG Analysis into IDE, Build, and CI

A Java workflow can layer checks by level of detail:

1. **IDE:** uses syntactic/type analysis and local CFG to quickly warn about possible `null` dereferences, missing `return`, or suspicious logic branches. Results may be incomplete while files are being edited or dependencies are not yet loaded.
2. **Build:** runs tools with consistent JDK, classpath, source configuration, and bytecode; rules needing exception paths, dispatch, or data state are more reliable with complete inputs.
3. **CI:** re-checks on the same configuration, outputting file/line/rule and evidence paths if supported; prioritizes new warnings, severe issues, and deduplication.
4. **Review:** inspect the path from entry to the flagged site, confirm feasible branches, guard conditions, and values at merge points. If suppression is necessary, document the reason and narrow the scope instead of disabling the entire rule.

Java tools such as Checkstyle, PMD, Error Prone, and SpotBugs use different representations and rule sets; **not every tool has the same CFG/data-flow capability**. Select rules based on actual capabilities and the version in use.

## 12. Self-Check Exercises

### Exercise 1 — Find Branches and Merge Points

~~~java
int result;
if (flag) {
    result = 10;
} else {
    result = 20;
}
consume(result);
~~~

**Question:** What is the branch point? What is the merge point? Which values can `consume(result)` receive?

### Exercise 2 — Reachability with Early Return

~~~java
static String display(User user) {
    if (user == null) {
        return "missing";
    }
    return user.name();
}
~~~

**Question:** When `user == null`, does node `user.name()` execute? Is that node reachable from the CFG entry?

### Exercise 3 — Loop and Back Edge

~~~java
int i = 0;
while (i < 4) {
    if (i == 2) {
        break;
    }
    i++;
}
finish();
~~~

**Question:** Where does the loop back edge go from and to? Can `finish()` be reached? Why does `break` need a separate edge?

### Exercise 4 — CFG Path That Is Infeasible

~~~java
if (enabled) {
    if (!enabled) {
        dangerous();
    }
}
~~~

**Question:** Can a condition-ignoring BFS mark `dangerous()` as reachable? What should a path-sensitive analysis conclude (assuming `enabled` does not change)?

### Exercise 5 — Merging Nullness State

~~~java
String value;
if (useBackup) {
    value = "fallback";
} else {
    value = lookup(); // may be null
}
return value.length();
~~~

**Question:** Is `value` assigned before `return`? Why can an analyzer still report `NullPointerException`?

### Suggested Answers

1. **Branch point:** condition `flag`. **Merge point:** the point before `consume(result)`. Values can be `10` or `20`, depending on the chosen branch.
2. When `user == null`, `return "missing"` terminates the run before reaching `user.name()`. Still, `user.name()` **is reachable from entry** via the `user != null` branch. Reachability does not claim a node runs on every input.
3. The back edge goes from the end of the body (after `i++`) to the check `i < 4`. `break` goes straight after the loop; `finish()` can execute (in this example, when `i` reaches `2`). Connecting `break` back to the check would make the CFG wrong.
4. **Yes**, plain BFS on the CFG sees an edge path to `dangerous()`. **No feasible path exists** because `enabled` cannot be both true and false here.
5. **Yes**: both branches assign `value` before `return`. However, the branch from `lookup()` may be `null`; the merged state is `MAYBE_NULL`, so `value.length()` risks failing.

## 13. Key Takeaways

- **Branch points** allow control to pick among multiple outgoing edges; branches can originate from `if`, loops, `switch`, short-circuiting, or exceptions.
- **Merge points** receive multiple control paths; data analysis must combine states from incoming edges, and not all branches meet before the next statement.
- **Reachability** asks **whether a path exists** from the starting point to a target node; it does not prove a node runs on all inputs or that the path satisfies conditions.
- **Loops, exceptions, and early returns** govern edges and reachability to subsequent nodes; omitting them can cause false warnings or hide bugs.
- **CFGs combined with types/symbols, data flow, and abstract interpretation** enable analyzing `NullPointerException`, resource leaks, infeasible branches, and paths from untrusted data to dangerous APIs.

When reading a Java warning, ask yourself: **along which path can the target node be reached, is that path's condition feasible, and what values actually exist at the merge point?**
