# May (Possible) vs. Must (Definite) Facts

A Java static analysis tool frequently has to answer two very different questions: **"Is there any path where the variable holds null?"** and **"On every path reaching here, has the variable been checked to be non-null?"**. The first is a **may** (possibly true) question; the second is a **must** (definitely true) question. Distinguishing them is fundamental to data-flow reasoning, bug warnings, security analysis, and evaluating false positives.

This lesson belongs to the **Data Flow** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. May/must concepts are used throughout source and bytecode analysis, from control-flow graphs (CFGs) and data-flow equations to abstract interpretation, nullness/taint rules, and analyzer integration into IDE, build, and CI.

## Learning Objectives

After studying this lesson, you will be able to:

1. State precisely the meaning of **may** and **must** in terms of the set of execution paths reaching a program point.
2. Distinguish **union** at join points in may problems from **intersection** in must problems within classical fact-set models.
3. Hand-compute an example of **reaching definitions** (may), **available expressions**, or **definite assignment** (must).
4. Read `IN`/`OUT`, `GEN`/`KILL` equations and understand the role of branches, loops, and exception edges.
5. Use may/must to explain null, taint, and resource-leak warnings as well as the limitations of Java static analyzers.

## 1. May and Must Answer Different Questions

Suppose at point `P` there is a set of **feasible** execution paths that have reached `P`:

\[
\operatorname{Paths}(P) = \{\pi_1, \pi_2, \ldots\}.
\]

Given a predicate `F` about program state at `P`:

- **May(F, P):** there exists **at least one** path `π` to `P` where `F` holds.
- **Must(F, P):** on **every** path to `P`, `F` holds.

Written concisely:

\[
\operatorname{May}(F,P) \iff \exists\pi\in\operatorname{Paths}(P):F(\pi)
\]

\[
\operatorname{Must}(F,P) \iff \forall\pi\in\operatorname{Paths}(P):F(\pi)
\]

Here, "every path" considers only **feasible paths that can reach P**. If the program throws an exception or returns before `P`, that path does not contribute state at `P`. For unreachable points, analyzers typically handle **unreachable** separately rather than interpreting a vacuously true must conclusion as useful evidence about runtime behavior.

### 1.1. Everyday Example of Quantifiers

If a property holds on 1 out of 10 paths reaching `P`, it is **may** but not **must**. If it holds on all 10 paths, it is **must** and—when `P` is genuinely reachable—automatically **may** as well. Two opposite properties can both be may: "the value may be null" and "the value may be non-null" can both hold because they occur on different paths.

| Conclusion at a reachable point | Meaning | What **cannot** be inferred |
|---|---|---|
| `MAY_NULL(x)` | At least one path makes `x == null` | Does not mean `x` is always null |
| `MUST_NON_NULL(x)` | Every path reaching here has `x != null` | Does not mean no other exception can occur |
| `MAY_TAINTED(v)` | At least one path gives `v` untrusted data | Does not mean an exploit definitely occurs |
| `MUST_INITIALIZED(v)` | Every path reaching here assigned a valid value per the rule | Does not mean a fresh value was assigned on one specific path |
| `MAY_REACH(d,P)` | Definition `d` can be the latest write to the variable at `P` | Does not mean every path passes through `d` |

**Note on precision:** mathematically, may/must refer to true paths. Static tools do not necessarily know the exact set of true paths, so tool-reported results must also be interpreted relative to the tool's **approximation model** (Section 7).

## 2. Running Java Example: One Variable, Multiple Paths

Consider a valid Java method:

```java
class Selection {
    static int lengthOrZero(String supplied, boolean useFallback) {
        String selected = supplied;     // d0: first definition

        if (useFallback) {
            selected = "fallback";    // d1: second definition
        }

        if (selected == null) {
            return 0;
        }

        return selected.length();       // P: uses selected
    }
}
```

Simplified CFG diagram, denoting `J` as the join point right before `selected == null`:

```text
       [d0: selected = supplied]
                  |
          [useFallback?]
             /        \
           true      false
            |           |
 [d1: selected="fallback"] |
            |           |
            +-----+-----+
                  |
                  J
                  |
          [selected == null?]
             /        \
           true      false
            |           |
        [return 0]  [P: selected.length()]
```

Right at `J`:

- `selected` **may be null**: when `useFallback == false` and `supplied == null`.
- `selected` **may be non-null**: when `useFallback == true`, or when `supplied` is non-null.
- `selected` **is definitely assigned**: assignment `d0` runs before the branch and `d1` may overwrite it; every path to `J` gives the variable a value.
- You cannot assert **a single specific definition** (`d0` or `d1`) as the latest write on all paths to `J`.

Right at `selected.length()` at `P`, the `selected == null` edge leading to `return 0` has eliminated the null path. Therefore **`MUST_NON_NULL(selected, P)` holds** for local `selected` (not overwritten between the check and `P`). A null warning at `P` caused by looking only at the nullable `String` type while ignoring the CFG could be a false positive.

| Path through first branch | Value of `supplied` | Latest write at `J` | State at `J` | Reaches `P`? |
|---|---|---|---|---|
| `useFallback = false` | `null` | `d0` | `null` | No; returns `0` |
| `useFallback = false` | `"abc"` | `d0` | Non-null | Yes |
| `useFallback = true` | `null` | `d1` | `"fallback"` | Yes |
| `useFallback = true` | `"abc"` | `d1` | `"fallback"` | Yes |

This case demonstrates an important distinction: **"the variable definitely has a value" does not mean "the value is definitely non-null"**, and **"two definitions can reach here" does not mean both are the final write on a single path**.

## 3. Meeting in the CFG: Union for May, Intersection for Must

In classical fact-set data-flow problems (*bitvector frameworks*), let `Facts(π)` denote the set of facts holding along path `π` up to a join point. When individual paths no longer need to be distinguished, the tool combines them:

**May facts** keep every fact appearing on **at least one** path:

\[
\operatorname{MAY}_{J}=\bigcup_{\pi\to J}\operatorname{Facts}(\pi).
\]

**Must facts** keep only facts holding on **all** paths:

\[
\operatorname{MUST}_{J}=\bigcap_{\pi\to J}\operatorname{Facts}(\pi).
\]

Intuitive example with two branches reaching `J`:

```text
                      [branch]
                      /      \
               path A        path B
             {f1, f2}      {f2, f3}
                      \      /
                          J

MAY(J)  = {f1, f2, f3}    // Union
MUST(J) = {f2}            // Intersection
```

`f2` is guaranteed on both branches; `f1` and `f3` appear only on some branches. The union/intersection operations here apply to **specifically defined fact sets**. For abstract domains such as numeric intervals, constants, heap taint, variable relations, or types, merging may be expressed via different abstract `join/meet` operators. **Do not assume every may algorithm always executes a `union` on arbitrary sets**; inspect the data domain definition and approximation direction.

### 3.1. Difference Between "Definitely Holds" and "May Exist"

Let `f1 = d0 is the final definition` and `f3 = d1 is the final definition` in the `Selection` example. At `J`, both `f1` and `f3` belong to the **may-reaching definitions** set, yet neither fact belongs to **must-reaching definitions** when looking at individual final definitions. Meanwhile, the broader fact `selected has been assigned at least once` is a **must** property.

This is because the problems **have different fact sets**: "which definitions can arrive?" and "is the variable definitely initialized?" are not two phrasings of the same query.

## 4. Typical May Problem: Reaching Definitions

A **definition** is an operation creating a new value for a variable, such as `selected = supplied` or `selected = "fallback"`. Definition `d` is said to be *reaching* at point `P` if there is **at least one** path from `d` to `P` without an intervening assignment to the same variable blocking it.

Hence traditional reaching definitions is a **forward may analysis**:

- **Forward:** data flows in execution order from defining statements to use points.
- **May:** keeps every definition capable of reaching the use on any path.

For each basic block `B`, define:

- `IN[B]`: definitions that can reach the start of the block.
- `OUT[B]`: definitions that can reach the end of the block.
- `GEN[B]`: definitions created and remaining effective at the end of the block.
- `KILL[B]`: definitions for the same variable eliminated by writes inside the block.
- `pred(B)`: predecessor blocks of `B` in the CFG.

Standard bitvector equations:

\[
IN[B]=\bigcup_{P\in pred(B)}OUT[P]
\]

\[
OUT[B]=GEN[B]\cup(IN[B]\setminus KILL[B]).
\]

The *boundary value* at program start depends on how parameters and initial state are modeled. One can use **synthetic definitions at entry** for parameters or fields, or the empty set if tracking only assignments within the selected scope.

### 4.1. Hand Computation for the `Selection` Example

Tracking only `selected`, where `d0` is the first assignment and `d1` is the assignment inside `if`:

| Location | Reaching definitions (may) set of `selected` |
|---|---|
| After `d0` | `{d0}` |
| After `d1` in true branch | `{d1}` because `d1` **kills** `d0` |
| End of false branch | `{d0}` because no new write occurred |
| Join point `J` | `{d0, d1}` by unioning the two predecessor sets |

The set `{d0, d1}` does not guarantee either definition runs on **all** paths. It only states **each definition can be a value source** at `J` depending on the branch. This is useful when finding use-def chains, input influence, unexpected values, and possible taint paths.

### 4.2. May Can Also Be a Backward Problem

**Live-variable analysis** is usually a *backward may analysis*. Variable `v` is **live** at point `P` if there exists a path from `P` to a **read of `v` before being overwritten**. It aids optimizations or detects certain dead stores.

Let `USE[B]` be variables read before any definition in the block, `DEF[B]` be variables defined in the block, and `succ(B)` be successors. Simple equations:

\[
OUT[B]=\bigcup_{S\in succ(B)}IN[S]
\]

\[
IN[B]=USE[B]\cup(OUT[B]\setminus DEF[B]).
\]

Here **may does not mean forward analysis**. Flow direction (forward/backward) and quantifier (may/must) are **two orthogonal axes**.

## 5. Typical Must Problem: Available Expressions

A pure expression such as `a + b` is **available** before point `P` if **on every path** to `P`, the expression was already computed earlier and the involved operands **have not been modified** since that computation. Under appropriate conditions, a compiler can reuse the previous result for common-subexpression elimination.

```java
static int calculate(int a, int b, boolean increment) {
    int first = a + b; // e0: expression a + b has been computed

    if (increment) {
        a++;           // Can invalidate availability of a + b
    }

    int second = a + b; // Q
    return first + second;
}
```

At `Q`:

- If `increment == false`, `a` and `b` are unchanged, so the previous `a + b` result **can be reused**.
- If `increment == true`, `a` changed before `Q`; the old result of `a + b` **no longer represents the new value**.
- Thus expression `a + b` is **may available** but **not must available** at `Q`.

That is why an optimization based solely on "saw the expression on some branch" is unsafe. Replacing `a + b` at `Q` with `first` across **all** paths requires **must** proof that the operands have the same values on all relevant paths.

### 5.1. Must Equations for Expression Sets

Given the chosen domain `E` of pure expressions:

\[
IN[B]=\bigcap_{P\in pred(B)}OUT[P]
\]

\[
OUT[B]=GEN[B]\cup(IN[B]\setminus KILL[B]).
\]

Here `GEN[B]` are expressions computed in the block that remain available at block exit; `KILL[B]` contains expressions invalidated because involved variables were written. To solve a set-based **must** problem, typical initialization sets `IN[entry] = ∅`, initializes other blocks to the **universal set E** (the top of intersection), and iterates to a fixed point. Intersections should only include **reachable** predecessors, with dedicated handling for unreachable blocks.

**Applicability conditions:** the simple integer example `a + b` avoids aliasing and side-effect issues; for method calls, field reads, arrays, or throwing expressions, availability does not depend solely on syntax strings. The analyzer must know whether the computation is pure, whether heap state changed, and whether exception paths or aliases interfere.

### 5.2. Must in Variable Assignment Checking

Java's **definite assignment** is another intuitive example: a local variable must be **definitely assigned** before being read per language rules. The following is valid:

```java
static int decide(boolean flag) {
    int score;
    if (flag) {
        score = 10;
    } else {
        score = 20;
    }
    return score; // On every path reaching here, score has been assigned.
}
```

If we delete the `else` branch while keeping `return score`, the Java compiler reports the local variable **might not have been initialized**. Note that language definite assignment rules cover many detailed cases (boolean conditions, `final`, loops, pattern variables); you cannot arbitrarily replace the entire compiler algorithm with a naive intersection.

## 6. Comparison Table of Data-Flow Problems

| Problem | May/Must | Direction | Primary question |
|---|---|---|---|
| Reaching definitions | **May** | Forward | Which definitions **can** reach the use? |
| Live variables | **May** | Backward | Is there any path that will **read** the variable before overwrite? |
| Available expressions | **Must** | Forward | Has the expression been evaluated and stayed valid on **every** path? |
| Very busy expressions (*anticipable*) | **Must** | Backward | Will the expression definitely be evaluated before operands change or the program exits per the model? |
| Definite assignment | **Must** | Forward | Has the variable definitely been assigned before the read? |
| Possible null dereference | Usually based on **may-null** | Usually forward | Is there a feasible path to dereference with a null receiver? |
| Potential taint at sink | Usually based on **may-tainted** | Usually forward | Is there an untrusted data path reaching the sink? |
| Must non-null at a statement | **Must** | Usually forward | Do all states reaching the statement have a non-null receiver? |

A framework may combine techniques: for instance, nullness analysis uses the state domain `{NULL, NON_NULL, MAYBE_NULL}` and refines along branches, rather than directly storing string-like sets of facts. Identify **which property is being queried** before labeling a tool may or must.

## 7. Static Approximation: Soundness, Precision, and False Positives

Static analyzers usually cannot enumerate every input and every execution path of real programs. Algorithms therefore compute **approximations** tailored to their goals.

Under the common behavioral interpretation:

- For **may analysis**, to avoid missing possible behaviors, the analyzer typically maintains an **over-approximation**: containing all real possibilities plus potentially infeasible ones.
- For **must analysis**, to assert only what is genuinely guaranteed, the analyzer typically maintains an **under-approximation** of definite facts: potentially omitting facts that actually hold yet cannot be proven.

For instance, a tool unaware that two branch conditions are correlated might retain a spurious null path and warn `Possible NPE`, even though that path is infeasible. That is a kind of **false positive** from an overly conservative may analysis. Conversely, a tool unable to prove all paths safe may fail to conclude `MUST_NON_NULL`, even though the program guarantees it; the result is **unknown**, not proof of a definite bug.

### 7.1. "May Be a Bug" Differs from "Must Be a Bug"

Suppose at `s.length()`:

| Analyzer state | Appropriate conclusion |
|---|---|
| Proves `MUST_NON_NULL(s)` | Can rule out an NPE warning due to a null receiver at this call, within model scope |
| Proves `MUST_NULL(s)` and the call is reachable | Dereference will throw NPE on every normal path reaching the statement, assuming state is not externally altered |
| Only knows `MAY_NULL(s)` | There is an NPE **risk**; inspect the evidence path and feasibility conditions |
| Insufficient info to know nullness | Report unknown or warn conservatively per rule policy; do not infer safety |

**"May be a bug" does not mean "must be a bug".** At the same time, zero warnings **do not automatically prove** code is safe: some tools intentionally trade coverage to reduce noise, or do not fully model reflection, native calls, dependencies, and concurrency.

### 7.2. Precision Depends on Context

Common axes:

- **Flow-sensitive:** distinguishes state before and after each assignment. Flow-insensitive analyses can merge states across multiple points and lose must evidence.
- **Path-sensitive:** records branch conditions, enabling pruning of infeasible paths and more effective proof of guards.
- **Context-sensitive:** distinguishes the same method called from different contexts; lacking it can merge incompatible inputs.
- **Alias/heap-sensitive:** distinguishes multiple references pointing to the same object, updated fields, and state-mutating calls.

May/must only describes the **kind of conclusion**; it does not guarantee the analysis understands the relationships above.

## 8. Loops and Fixed Points

A loop's CFG has a back edge to an earlier block. Loop-header state depends on results of previous iterations, so data-flow analysis typically solves a system of equations to a **fixed point** (*fixpoint*) using a *worklist* algorithm.

```java
static void loopExample(int iterations) {
    String last = null;
    int count = 0;

    while (count < iterations) {
        last = "processed";
        count++;
    }

    if (last != null) {
        System.out.println(last.length());
    }
}
```

Semantically: if `iterations <= 0`, the loop runs **0 times** and `last` stays null; if `iterations > 0`, the loop runs at least once and exits normally with `last = "processed"`. Thus when `iterations` is unknown, after the loop both `MAY_NULL(last)` and `MAY_NON_NULL(last)` hold. You cannot prove `MUST_NON_NULL(last)` without an additional constraint that the iteration count is always positive. Yet after the `last != null` guard, at `last.length()` we can conclude `MUST_NON_NULL(last)` in this single-threaded model.

### 8.1. Why Iterate?

For may-reaching definitions, each iteration can add definitions created on the previous pass. Union retains increasingly more possibilities until no new facts appear. For must-available expressions, intersection can progressively drop expressions killed along a path through the loop. On finite domains with **monotone** transfer functions, proper boundary initialization and update scheduling guide the algorithm to a fixed point.

A conceptually simple solver:

```text
Initialize IN/OUT for each block per may/must type and boundary.
Add blocks to process into worklist.

while worklist is not empty:
    pop block B
    newIN = merge(OUT of reachable predecessors)
    newOUT = transfer(B, newIN)
    if IN[B] or OUT[B] changed:
        update IN[B], OUT[B]
        add affected successor blocks to worklist
```

This is an illustrative **forward** solver. For backward analysis, reverse propagation direction and use successors when computing `OUT`. On infinite domains such as abstract integer intervals, the algorithm may need **widening** to converge. `merge` must follow the specific problem's rules; do not rigidly use union for every analysis.

## 9. Exceptions, Side Effects, and Heap State

May/must facts are only trustworthy if the CFG contains **key execution edges**. Java can branch via `return`, `break`, `continue`, `throw`, `catch`, `finally`, throwing calls, and implicit operations such as null dereference, unboxing, or array access.

```java
static int attempts;

static void handle(String input) {
    try {
        attempts++;
        String normalized = input.trim();
        persist(normalized);
    } catch (NullPointerException ex) {
        report(attempts);
    }
}
```

`persist` and `report` are illustrative APIs. If `input == null` and `attempts++` completes normally, the exception path from `trim()` enters `catch` with `attempts` **already incremented**. An analyzer connecting blocks solely along normal sequential statements can infer wrong may/must facts about handler state.

Calls with unknown bodies, fields, collections, and heap objects complicate matters further:

- Two differently named references can **alias** the same object; a call can mutate a field read elsewhere.
- For fields shared across threads, proving `MUST_NON_NULL(field)` from a single isolated check may be insufficient if another thread modifies the field without Java Memory Model guarantees.
- A path that both writes data and throws an exception leaves **side effects prior to the throw intact**; may/must resource or taint analyses must cover that path.

Therefore, conclusions from simple local examples must not be blindly extrapolated to calling a getter twice, aliased fields, or concurrent code.

## 10. May/Must in Security Warnings and Java Analysis

### 10.1. Taint Is a Common May Problem

Consider a simulated untrusted data flow:

```java
static void process(String requestParam, boolean useFixedValue) {
    String value = requestParam;     // Untrusted source

    if (useFixedValue) {
        value = "fixed";           // Branch using constant data
    }

    riskySink(value);               // Illustrative sink
}
```

At `riskySink`, `value` is **may-tainted** because the `useFixedValue == false` path passes the raw request value through. If `useFixedValue == true`, `value` comes from a constant. **One unhandled data path** reaching the sink is enough for a may-style security rule to consider warning. However, real warnings must examine sink contracts and context: for example, using `PreparedStatement` with parameters properly differs completely from string-concatenating SQL.

Suppose you want to prove a sink receives only sanitized data; a useful **must-property** is "on every path to the sink, the current value satisfies the corresponding sanitization policy". That requires accurate modeling of branches, assignments, sanitizers, exceptions, and aliases. **A function named `sanitize()` is not sufficient proof** that data is definitely safe for every kind of sink.

### 10.2. Resource Leaks Often Involve Both May and Must

```java
static void copy(java.io.InputStream stream, boolean close) throws java.io.IOException {
    try {
        stream.read();
    } finally {
        if (close) {
            stream.close();
        }
    }
}
```

Assuming the method owns responsibility for closing `stream` and `stream` is initially non-null: when `close == false`, there is a path where the resource **is not closed here**, so a "may leak" property warrants inspection. Yet from this code alone you cannot assert the resource **must leak**, because the `close == true` path calls `close()`; nor can you be certain it actually leaks if external code still manages it. Under a contract requiring **closing on every path**, the analyzer must inspect exceptions, ownership, and whether `close()` can fail. Using `try-with-resources` usually makes ownership contracts and closing paths clearer when the method truly owns the resource.

### 10.3. Bringing May/Must Awareness into Tools

| Tool / info source | What to check when analyzing may/must |
|---|---|
| **AST and semantic model from Java source** | Which declarations/variables are used, what branches `if`/`&&`/`||` create, what annotations or nullness contracts exist |
| **JVM bytecode (`.class`, `.jar`)** | Jump instructions, local slots, calls, field reads/writes, and exception handler tables; needs classpath to understand libraries |
| **Analyzer CFG/IR** | Basic blocks, feasible edges, def–use, aliases, state merging, and interprocedural summaries |
| **IDE** | Warnings while coding, type/declaration info, quick fixes, live inspection config |
| **Build/CI** | Analysis with locked classpath, bytecode, and ruleset; warning comparison and pipeline quality gates |

Java tools such as PMD, Error Prone, or SpotBugs do not necessarily use the **same** abstract domain or implement the same equation system. When selecting and configuring tools, check how specific rules support flow/path sensitivity, interprocedural analysis, dependencies, and exception cases. Never assume "scanning bytecode" means "exact must analysis" or "scanning source" means "matching only variable names".

## 11. Reading a Warning and Distinguishing False Positives

When encountering "Possible null dereference", "Potentially tainted input", "Variable might not have been initialized", or "Resource may not be closed", check in order:

1. **Which fact is in question?** "May be null" (may) or "definitely non-null" (must)? Is the tool reporting a risk or a proven violation?
2. **Which program point?** Identify the exact source line, instruction, or IR node where the fact is used; do not conflate facts at two different locations.
3. **Which path brings the fact here?** Trace true/false branches, short-circuiting, returns, loops, and exception edges. A may warning only needs one **feasible** path, though analyzers may over-approximate infeasible paths too.
4. **What kills or refines the fact?** Which overwrites, null checks, sanitizers, resource initializations, closes, assertions, or summarized calls alter state?
5. **Are models missing?** Classpath, method bodies, reflection, framework annotations, generated code, aliases, thread/interprocedural effects, and JDK/ruleset differences between IDE and CI.
6. **Evidence-based conclusion:** if the failing path is genuinely feasible, fix the root cause; if the path the analyzer gave is infeasible under guaranteed contracts, record the evidence and consider improving annotations/config or adding a justified suppression.

Watch out for two opposite mistakes: **ignoring a warning because "it's only may"** is dangerous when a path is exploitable; **treating a may warning as proof the bug always happens** is also wrong and skews fix prioritization. Rule name, confidence level, and path-trace evidence matter more than the standalone may/must label.

## 12. Self-Check Exercises

### Exercise 1 — May-Reaching Definitions

```java
static int choose(int x, boolean flag) {
    int y = x;  // d1
    if (flag) {
        y = 7;  // d2
    }
    return y;   // Q
}
```

At `Q`, what is the may-reaching definitions set of `y`? Is there any single definition guaranteed to be the final definition on all paths?

### Exercise 2 — May-Null and Must-Non-Null

```java
static int length(String s, boolean useDefault) {
    String v = s;
    if (useDefault) v = "ok";
    if (v == null) return -1;
    return v.length();
}
```

Can `v` be null immediately before `if (v == null)`? Is `v` definitely non-null at `return v.length()`? Explain via paths.

### Exercise 3 — Must-Available Expression

```java
int cached = a + b;
if (flag) b++;
int value = a + b;
```

At the line computing `value`, is `a + b` available on all paths? Under what condition can `cached` be validly reused?

### Exercise 4 — Direction and Quantifier

Reaching definitions and live variables share the may type, yet differ in which analysis direction? Write a short definition for a live variable at point `P`.

### Exercise 5 — Taint and False Positives

An analyzer reports `MAY_TAINTED` at a sink because two branches merge. You inspect it and see the unsanitized path only occurs when two mutually contradictory conditions hold, making that path infeasible. What is this issue? Why shouldn't you hastily treat every may warning as a false positive?

### Suggested Answers

- **Exercise 1:** `{d1, d2}`; `d1` is the last write if `flag == false`, `d2` if `flag == true`. No single definition must-reaches in the sense of "last write on every path".
- **Exercise 2:** Yes; when `s == null` and `useDefault == false`. At the `length()` call, the null branch already executed `return -1`, so `v` must be non-null.
- **Exercise 3:** No; the `flag == true` branch mutates `b`, invalidating the old result. Only reuse `cached` if `a` and `b` are proven unchanged on all paths to the new computation (or via appropriate branch-aware optimization).
- **Exercise 4:** Reaching definitions is *forward may*, live variables is *backward may*; a variable is live at `P` if there exists a path from `P` to a read before the variable is reassigned.
- **Exercise 5:** Once the failing path is verified infeasible, the warning can be a false positive caused by conservative approximation or lack of path sensitivity. Still, many real risks occur only on a rare path; the may label alone does not prove a warning false.

**Takeaway:** **may = exists a path**, **must = all paths**. In classical fact-set problems, may typically uses **union** and must typically uses **intersection** at join points; forward/backward direction is an orthogonal concern. Java static analysis applies these ideas on CFGs/IRs accounting for branches, exceptions, side effects, and object state. Reading a warning's quantifier accurately helps distinguish possible bugs from proven safety, enabling sound handling of false positives.
