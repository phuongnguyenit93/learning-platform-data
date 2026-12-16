# False Positives Caused by Branch Merging and Infeasible Paths

In the **False Positives and Negatives** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, a common situation in Java static analysis is that the tool reports a **possible error** at a line of code, yet upon inspecting control flow, we discover **no execution satisfies all conditions required to reach that error simultaneously**.

Two central causes are:

- **Branch merging (branch merge/join):** information from multiple control-flow paths is combined into a single abstract state. The combination can lose **correlations among variables, conditions, and values**.
- **Infeasible path:** the tool can construct a trace through individual CFG or data-flow edges, but the constraints across the entire trace **contradict one another**, so it cannot occur in any real run.

This lesson connects this topic to control-flow graphs (CFGs), data-flow analysis, abstract interpretation, fixed points, SSA, path sensitivity, symbolic execution, false positives/false negatives, and triaging Java warnings in IDEs, builds, and CI. We will use examples of nullness, arithmetic relations, SQL injection, and heap aliasing to understand **precisely why the model can see a risk that the real program does not have**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **potential warning**, **false positive**, **confirmed bug**, **UNKNOWN**, and **safety proof**.
2. Identify **CFG join points** and write the `join` operation on abstract states.
3. Compute the set of real states and the set of abstract states after two `if/else` branches.
4. Explain why **per-variable independent approximation** can introduce value combinations that never occur in practice.
5. Detect traces that simultaneously require `flag` and `!flag` or two contradictory arithmetic conditions.
6. Read `NullPointerException` and taint warnings from interdependent branches in Java.
7. Understand the roles and limitations of **path sensitivity, SSA phi, relational domains, SMT, and CEGAR**.
8. Triage warnings with evidence, avoiding hasty suppression and avoiding loss of soundness when reducing false positives.

## 2. What Does False Positive Mean?

For a specified rule and error location, a **false positive** is a case where the tool raises a warning, yet **no valid runtime behavior violates that property within the scope and assumptions under consideration**.

Suppose a rule reports `NullPointerException` at `name.length()`:

- If there is an execution path making `name == null` at the call, the warning has a basis.
- If **every execution path reaching the call** ensures `name != null`, yet the analyzer still infers `MAYBE_NULL`, that finding is a false positive.
- If it is unclear what a library returns, whether another thread can modify a field, or whether the call graph is complete, **do not automatically label the warning a false positive**. It remains a warning needing investigation.

| Status | Meaning |
|---|---|
| **Potential warning** | The model has not ruled out the possibility of an error |
| **Confirmed bug** | Evidence or a feasible execution counterexample exists |
| **False positive** | Verified that the warning does not correspond to a real violation within the scope under consideration |
| **False negative** | A real violation exists, but the rule fails to report it as expected |
| **No warning** | No finding displayed under the configuration; not yet a proof |
| **UNKNOWN** | Insufficient evidence to confirm a bug or prove safety |
| **Proven safe for P** | Sound proof of property P under specific assumptions |

An **abstract path** in a report is not itself a runtime counterexample. Conversely, testing a few inputs without reproducing the bug is insufficient to prove a warning false.

### 2.1. Extra Warnings Can Be a Consequence of Sound Analysis

Analysis based on **over-approximation** seeks to ensure every real state is covered by the abstract state. To avoid missing bugs, it may admit impossible states.

Therefore, a rule warning excessively does not necessarily mean the engine calculated incorrectly. It may be operating **correctly within its chosen abstract domain**, where that domain simply lacks the precision to eliminate the spurious path.

## 3. Branch Merge Points in the CFG

Consider this Java snippet:

~~~java
static int select(boolean flag) {
    int x;
    if (flag) {
        x = 2;
    } else {
        x = 8;
    }
    return x;
}
~~~

Diagram:

~~~mermaid
flowchart TD
    A["Entry"] --> B{"flag?"}
    B -->|true| T["x=2"]
    B -->|false| F["x=8"]
    T --> J["Join"]
    F --> J
    J --> R["return x"]
~~~

Runtime values at the join are only:

\[
V(x)=\{2,8\}
\]

An **interval** analysis might represent:

\[
I(x)=[2,8]
\]

This interval also includes `3,4,5,6,7` — values that do not appear in the given program. If after the join we have:

~~~java
if (x == 5) {
    reportError();
}
~~~

then the interval `[2,8]` **cannot rule out `5`**, even though under the Java semantics of this snippet, the error branch is infeasible.

### 3.1. The Abstract Join Operation

If the states after the two branches are `A_true` and `A_false`, the state at the join is typically computed as:

\[
A_{\mathrm{join}}=A_{\mathrm{true}}\sqcup A_{\mathrm{false}}
\]

For a **may-analysis**, the join must ensure it still contains **possibilities from both branches**. Taking only an intersection and discarding values from one branch can make the analyzer unsound, leading to false negatives.

Different domains offer different precision:

| Domain | Representation of Example Result | What Can Be Lost |
|---|---|---|
| Interval | `[2,8]` | Gaps within the value set |
| Finite set | `{2,8}` | No single-variable loss in this example |
| Disjunctive/path-sensitive | Keeps both branches with conditions | Less loss, but state cost |
| Relational domain | Tracks multi-variable invariants | Computational cost; not always suited to every property |

**Not every join causes false positives.** Joining two non-null states can still remain non-null. Extra warnings arise when merging loses **the exact kind of information the rule needs to rule out the error**.

## 4. Loss of Correlation: Each Variable Is Accurate, but Value Pairs Are Wrong

A deeper example: an analyzer can keep **the exact value set of each variable**, yet still produce a spurious error because it does not track the relationship between them.

~~~java
static boolean equal(boolean flag) {
    int x;
    int y;

    if (flag) {
        x = 0;
        y = 1;
    } else {
        x = 1;
        y = 0;
    }

    return x == y;
}
~~~

Runtime table:

| `flag` | `x` | `y` | `x == y` |
|---|---:|---:|---|
| `true` | 0 | 1 | `false` |
| `false` | 1 | 0 | `false` |

Set of real states:

\[
R=\{(0,1),(1,0)\}
\]

Every state in `R` satisfies `x≠y`. Hence, adding the following branch will never execute `reportError()`:

~~~java
if (x == y) {
    reportError();
}
~~~

### 4.1. Non-Relational Approximation

A **non-relational** analyzer may keep:

\[
V(x)=\{0,1\},\qquad V(y)=\{0,1\}
\]

When combining the two sets **independently**, it must admit the Cartesian product:

\[
\widehat{R}=V(x)\times V(y)
\]

That is:

\[
\widehat{R}=\{(0,0),(0,1),(1,0),(1,1)\}
\]

This set adds `(0,0)` and `(1,1)`, two states that **cannot occur** in the real program yet satisfy `x==y`. If a rule checks equality over the abstract set, it may flag the error branch.

**Core point:** knowing `x∈{0,1}` and `y∈{0,1}` does not mean every pair of their values is feasible. The two values are **selected by the same branch**, not chosen independently.

### 4.2. Graph Illustration

~~~mermaid
flowchart TD
    E["Entry"] --> C{"flag?"}
    C -->|true| L["x=0; y=1"]
    C -->|false| R["x=1; y=0"]
    L --> J["Join: x∈{0,1}, y∈{0,1}"]
    R --> J
    J --> Q{"x == y?"}
    Q -->|Abstract: possible| W["Potential warning"]
    Q -->|Runtime: impossible| S["No feasible error path"]
~~~

The abstract model **forgot** the condition `x+y=1` or `x!=y`.

## 5. Explanation via State Sets and Soundness

Let `Reach` be the set of real states reachable at a point, `A` the abstract state, and `γ(A)` the set of concrete states represented by `A`.

For a sound over-approximation:

\[
Reach\subseteq\gamma(A)
\]

Let `Bad` be the set of states violating the property under consideration.

If:

\[
\gamma(A)\cap Bad=\varnothing
\]

then it is guaranteed that:

\[
Reach\cap Bad=\varnothing
\]

That is, we can **prove safety for the specific property** within that scope and those assumptions.

However, if:

\[
\gamma(A)\cap Bad\ne\varnothing
\]

we **cannot conclude** `Reach∩Bad≠∅`. The intersection may consist solely of spurious states introduced by the join.

In the `x==y` example:

~~~text
Reach:
    (0,1), (1,0)

Abstract possibilities:
    (0,0), (0,1), (1,0), (1,1)

Bad:
    x == y

Abstract intersection Bad:
    (0,0), (1,1)       <- spurious states

Reach intersection Bad:
    empty
~~~

A checker reporting **may be reachable** is not yet confirming a bug. It is a **failure to prove the error branch infeasible** using the abstract domain in use.

## 6. What Is an Infeasible Path?

An **infeasible path** is a trace requiring conditions that **cannot be simultaneously satisfied** by any valid execution.

~~~java
static void run(boolean flag) {
    if (flag) {
        actionA();
    }
    if (!flag) {
        actionB();
    }
}
~~~

If a tool assembles a trace containing **both `actionA()` and `actionB()`** in the same invocation, that trace requires:

\[
flag=true\ \land\ flag=false
\]

This formula is **UNSAT**. The two branches can run in **different invocations**, but cannot both run in **one** invocation when `flag` is the same local variable without reassignment.

*Note:* this is an illustrative snippet for conditions; `actionA` and `actionB` are assumed to be appropriately defined helpers.

### 6.1. Data-Flow Path Differs from Runtime Execution Path

- **Call graph:** which methods a call site can invoke.
- **CFG:** which statements can reach which statements and under what conditions.
- **Data-flow:** how values/taint flow from variables, parameters, returns, or fields to another location.
- **Path feasibility:** is there an assignment to inputs/state that satisfies **all conditions** along the trace and the semantics of its transitions?

A source-to-sink trace can consist entirely of individually valid data-flow edges yet **correspond to no real execution** if its guards contradict one another. That is a common cause of false warnings in **path-insensitive** analysis.

## 7. Nullness Example: Join Causes Forgetting the Guard Condition

~~~java
static int safeLength(boolean flag) {
    String text;

    if (flag) {
        text = null;
    } else {
        text = "ready";
    }

    if (!flag) {
        return text.length();
    }
    return 0;
}
~~~

Checking all paths:

| `flag` | `text` after first branch | `length()` runs? | Result |
|---|---|---|---|
| `true` | `null` | No | 0 |
| `false` | `"ready"` | Yes | 5 |

Thus at the **exact dereference**, `text` is always non-null.

However, a nullness analysis tracking each variable individually may retain after the join:

~~~text
text.nullness = MAYBE_NULL
flag          = UNKNOWN
~~~

When passing through `if (!flag)`, the analyzer refines `flag=false`, yet if it **no longer retains the relationship between `flag` and `text`**, it keeps `text=MAYBE_NULL` and may report `NullPointerException`.

### 7.1. When Does This Argument Stop Holding?

~~~java
static int unsafeWhenFlagChanges(boolean flag, boolean flip) {
    String text = flag ? null : "ready";
    if (flip) {
        flag = !flag;
    }

    if (!flag) {
        return text.length();
    }
    return 0;
}
~~~

With `flag=true` initially and `flip=true`, we get `text=null` and then `flag=false`, making the dereference **genuinely buggy**. Do not dismiss a warning just because "two checks use the same variable name"; you must verify **the value did not change between checks**.

## 8. Security Example: Source in One Branch, Sink in the Other

Suppose `userInput` comes from an untrusted HTTP source, and `executeRawSql` is a helper that executes a raw SQL string.

~~~java
static void route(boolean trustedMode, String userInput) {
    String sql;
    if (trustedMode) {
        sql = "SELECT id FROM users";
    } else {
        sql =
            "SELECT id FROM users WHERE name = '" + userInput + "'";
    }

    if (trustedMode) {
        executeRawSql(sql);
    }
}
~~~

Looking at each case:

| `trustedMode` | `sql` | Sink runs? | Input reaches sink? |
|---|---|---|---|
| `true` | Constant SQL | Yes | No |
| `false` | Concatenated SQL | No | No sink call |

There is no **userInput → raw SQL sink** path in a single run of this snippet, assuming `trustedMode` is the same unmodified local variable.

A coarse may-taint analysis:

~~~text
After first if:
    sql.taint = MAYBE_TAINTED

At second if:
    trustedMode = true
    sql.taint = MAYBE_TAINTED  // correlation lost

Potential SQL injection warning
~~~

The warning can be a **false positive due to join/path correlation**, not necessarily a flaw in marking `userInput` as a source.

### 8.1. Sinks Must Be Identified by the Right API

In JDBC applications, a typical raw SQL sink is `java.sql.Statement.executeQuery(String)` when the query string is concatenated from input. This **differs** from passing input as a parameter value:

~~~java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement ps = db.prepareStatement(sql)) {
    ps.setString(1, userInput);
    ps.executeQuery();
}
~~~

`userInput` still has an untrusted origin, but it is **bound as a SQL value**, not concatenated into syntax. A warning can be false due to **misidentifying the sink context**, even when there is no join issue. During triage, identify the actual cause rather than lumping everything under "infeasible path."

## 9. Runnable Java Example: Comparing Real States and Independent Approximation

The following `BranchMergeDemo.java` file uses JDK 11+, with no external libraries. It simulates collecting **individual value sets of x and y** and then evaluating all abstract combinations.

~~~java
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

public final class BranchMergeDemo {
    static final class Pair {
        final int x;
        final int y;

        Pair(int x, int y) {
            this.x = x;
            this.y = y;
        }

        @Override
        public String toString() {
            return "(" + x + "," + y + ")";
        }
    }

    static Pair execute(boolean flag) {
        return flag ? new Pair(0, 1) : new Pair(1, 0);
    }

    static int safeLength(boolean flag) {
        String text = flag ? null : "ready";
        if (!flag) {
            return text.length();
        }
        return 0;
    }

    public static void main(String[] args) {
        List<Pair> feasible = Arrays.asList(
            execute(true), execute(false)
        );

        Set<Integer> possibleX = new LinkedHashSet<>();
        Set<Integer> possibleY = new LinkedHashSet<>();
        boolean realEqualityPossible = false;

        for (Pair state : feasible) {
            possibleX.add(state.x);
            possibleY.add(state.y);
            realEqualityPossible |= state.x == state.y;
        }

        boolean abstractEqualityPossible = false;
        for (int x : possibleX) {
            for (int y : possibleY) {
                abstractEqualityPossible |= x == y;
            }
        }

        System.out.println("Real states: " + feasible);
        System.out.println("Real x==y possible: "
            + realEqualityPossible);
        System.out.println("Independent x==y possible: "
            + abstractEqualityPossible);
        System.out.println("safeLength(true): " + safeLength(true));
        System.out.println("safeLength(false): " + safeLength(false));
    }
}
~~~

Compile and run:

~~~bash
javac BranchMergeDemo.java
java BranchMergeDemo
~~~

Expected output:

~~~text
Real states: [(0,1), (1,0)]
Real x==y possible: false
Independent x==y possible: true
safeLength(true): 0
safeLength(false): 5
~~~

This is a **modeling demonstration**: it does not parse ASTs or bytecode, does not search for SQL bugs, and is not a full static analyzer. What it shows is that the **same set of valid inputs** can yield different conclusions when **preserving value pairs** compared to **projecting each variable and combining independently**.

## 10. CFG Merge, Abstract Join, and Path Merge

These terms are related but need to be distinguished:

| Term | Question | Example |
|---|---|---|
| **CFG join point** | Which edges enter the same node? | Two `if/else` branches both reaching the statement after |
| **Abstract-state join** | How are facts from two branches combined? | `NULL ⊔ NON_NULL = MAYBE_NULL` |
| **Path merge** | Are paths kept separate or merged into one state? | A single shared summary at a call site |
| **Loss of correlation** | After merging, is the relation between variables remembered? | `x+y=1` is lost |
| **Infeasible path** | Can the trace satisfy all conditions? | `flag∧¬flag` |
| **Path refinement** | Does refinement eliminate spurious paths? | Solver proves UNSAT |

**Not all false positives stem from joins.** They can also arise from spurious aliasing, overly broad call graphs, overly conservative library summaries, or wrong source/sink models.

## 11. SSA and Phi-Nodes Do Not Automatically Preserve All Relations

**Static Single Assignment (SSA)** gives every assignment a distinct name. After two branches:

~~~java
int x;
if (flag) {
    x = 0;
} else {
    x = 1;
}
consume(x);
~~~

the SSA form can be written:

~~~text
true path:  x1=0
false path: x2=1
join:       x3=phi(x1,x2)
consume(x3)
~~~

`phi` selects a value according to the **actual predecessor**. However, an analyzer might only record `x3∈{0,1}`. If two phi-nodes `x3` and `y3` depend on the same predecessor, the tool **can still** lose the link between their selections if it only maintains two independent value sets.

SSA helps represent data flow; it **does not automatically equate to path-sensitive analysis**. To prove `x!=y`, the predecessor choices must be kept together or an equivalent invariant/relation maintained.

## 12. Path Sensitivity and Path Conditions

A **path-sensitive** analysis stores or represents enough path conditions to avoid combining incompatible possibilities.

For the `x,y` example:

~~~text
Path A:
    condition = flag
    x=0; y=1

Path B:
    condition = !flag
    x=1; y=0
~~~

When checking `x==y`:

~~~text
Path A:
    flag AND (0==1) -> UNSAT

Path B:
    !flag AND (1==0) -> UNSAT
~~~

If all paths to the check point are covered and the model is accurate, the `x==y` branch can be proven infeasible.

### 12.1. Why Not Always Keep Every Path?

With `n` independent branches, the number of paths can grow exponentially. Loops, recursion, callbacks, and concurrency make enumerating all execution histories impossible in general. Analyzers typically must:

- Bound depth or path count;
- Use symbolic formulas;
- Merge property-equivalent paths;
- Use trace partitioning, relational summaries, or predicate abstraction;
- Apply widening at loops;
- Return `UNKNOWN` when time/memory runs out.

**Increasing path sensitivity can reduce false positives**, but requires balancing performance and may still not handle unknown library effects or missing heap models.

## 13. Relational Domains Preserve Inter-Variable Invariants

Another approach is to track **relationships** rather than only individual variable value sets.

In the example:

~~~text
true:  x=0, y=1
false: x=1, y=0
~~~

on both paths the following holds:

\[
x+y=1,\qquad 0\le x\le1,\quad 0\le y\le1
\]

For integers, if `x==y`, then:

\[
2x=1
\]

which is unsatisfiable. A sufficiently strong relational domain can prove the error branch unreachable **without maintaining two separate paths**.

| Domain/Method | Facts It Can Retain | Cost/Limitation |
|---|---|---|
| Intervals | Per-variable bounds `[min,max]` | Loses inter-variable relations |
| Finite value sets | A few discrete values | Loses correlated pairs if represented independently |
| Octagons | Constraints of form `±x±y≤c` | More expensive than intervals |
| Polyhedra | Multi-variable linear relations | Higher cost |
| Disjunction of states | Individual feasible states/paths | Branch explosion |
| Symbolic formulas | Logical conditions and relations | Solver cost |
| Predicate abstraction | Chosen predicates | Depends on predicates/refinement |

No domain is always best. Nullness, strings, arrays, heap aliasing, and dynamic dispatch may require different abstractions.

## 14. Symbolic Execution and SMT Feasibility Checking

**Symbolic execution** uses symbolic variables for inputs and collects **path constraints**.

~~~java
static void check(int count) {
    if (count > 10) {
        if (count < 5) {
            reportError();
        }
    }
}
~~~

The path to `reportError()` requires:

\[
count>10\ \land\ count<5
\]

A solver can return **UNSAT**. This proves **this trace is infeasible in an accurate model**, not automatically that all traces to other sinks are infeasible.

### 14.1. Solver Results to Distinguish

- **SAT:** a solution to the formula exists; check whether the encoding reflects real execution or only an over-approximation.
- **UNSAT:** no solution exists under the encoding; the trace can be ruled out if the encoding is sound for the behavior under consideration.
- **UNKNOWN/TIMEOUT:** the solver did not conclude; **must not** be treated as UNSAT or safe.

### 14.2. Java Semantics Must Be Modeled Accurately

~~~java
int x = Integer.MAX_VALUE;
int y = x + 1;  // Integer.MIN_VALUE
~~~

Java `int` has 32-bit overflow. A solver assuming `int` is an unbounded mathematical integer can yield different results from Java. Similarly, short-circuiting, exceptions, casts, aliasing, field writes, dynamic calls, and library summaries must be accounted for.

**An UNSAT conclusion is only valid if the path conditions and transfer semantics match the real program**, within the stated scope and assumptions.

## 15. CEGAR: Using Spurious Paths to Refine the Model

**Counterexample-Guided Abstraction Refinement (CEGAR)** starts with a cheap model and increases precision when needed.

~~~mermaid
flowchart TD
    A["Over-approximate model"] --> B{"Abstract path to Bad?"}
    B -->|No| S["SAFE for P if sound"]
    B -->|Yes| C["Check path feasibility"]
    C --> D{"Feasible?"}
    D -->|Yes| U["Confirmed counterexample if validated"]
    D -->|UNSAT| R["Refine abstraction"]
    R --> A
    D -->|UNKNOWN| N["Inconclusive / timeout"]
~~~

For `x==y`, refinement may add the predicate `x!=y` or retain the `flag` condition to block spurious combinations.

CEGAR is **not guaranteed to solve every program** in finite time. If too complex, the honest result may be `UNKNOWN`.

## 16. Merging in Loops and Widening

States are also joined at **loop headers**, where an entry edge meets a *back edge*:

~~~java
int i = 0;
while (i < 100) {
    i++;
}
if (i > 100) {
    reportError();
}
~~~

In this program, `i` equals `100` at the exit. However, an interval analyzer using coarse widening may keep `[0,+∞]` at the loop header and `[100,+∞]` after the exit branch; it fails to eliminate `i>100`.

**Narrowing**, widening thresholds, or guard refinement can recover the upper bound in suitable cases.

However, **narrowing cannot invent relations that the domain cannot represent**. If the issue is losing `x+y=1` across multiple variables, iterating narrowing on a non-relational domain may still fail to prove `x!=y`.

## 17. Not Every Two Seemingly Opposite Conditions Contradict Each Other

Triage requires checking whether two observations read the **same state**.

### 17.1. Unmodified Local Variable

~~~java
boolean active = inputActive;
if (active) {
    actionA();
}
if (!active) {
    actionB();
}
~~~

Both branches cannot run in the same invocation if `active` is not reassigned.

### 17.2. Shared Field Can Change

~~~java
class Gate {
    volatile boolean enabled;

    void run() {
        if (enabled) {
            actionA();
        }
        if (!enabled) {
            actionB();
        }
    }
}
~~~

Two reads of `enabled` can observe different values when another thread writes in between. `volatile` supports visibility/ordering, but **does not freeze the value into a snapshot**. Therefore, assuming the two branches can never both run is incorrect under a proper concurrency model.

### 17.3. Method Call Can Change Result

~~~java
if (service.isReady()) {
    actionA();
}
if (!service.isReady()) {
    actionB();
}
~~~

If `isReady()` reads mutable state or has side effects, two calls can return different results.

### 17.4. Local Snapshot Eliminates One Kind of Nondeterminism

~~~java
boolean ready = service.isReady();
if (ready) {
    actionA();
}
if (!ready) {
    actionB();
}
~~~

Both branches use the same unmodified local `ready`, so they cannot both run in one invocation. Still, a snapshot does not automatically guarantee all other fields of `service` are consistent.

**Rule:** only eliminate a path as "`flag∧¬flag` is infeasible" after proving that `flag` in both conditions genuinely represents the same value.

## 18. Context Sensitivity, Call Graph, and Heap Aliasing

Not every spurious path starts from `if/else`.

### 18.1. Two Call Sites Merged

~~~java
String a = identity("fixed");
String b = identity(requestInput);
~~~

If the engine uses a single shared return state for `identity`, taint from `requestInput` can falsely propagate to `a`. A relational summary `return.taint = input.taint` applied per call site is more precise.

### 18.2. Spurious Aliasing

~~~java
Box a = new Box();
Box b = new Box();
a.value = requestInput;
String clean = b.value;
~~~

If `a` and `b` are proven to be distinct objects yet the heap analysis merges too coarsely, taint from `a.value` can falsely appear in `b.value`. This is a **precision loss in points-to/heap abstraction**, not solely due to branch joins.

### 18.3. Overly Broad Dynamic Dispatch

An interface may have multiple implementations. If the actual receiver at a call site can only belong to a clean implementation yet the call graph includes another implementation, the analyzer can construct a spurious taint/exception trace.

You must check **receiver points-to, classpath, object sensitivity, dependency injection, and plugin/open-world assumptions**. Never delete a callee just because you do not see it called directly in the current file.

### 18.4. Unknown Library Summary

A JAR without bodies/contracts may be given `MAYBE_NULL` return or unknown heap effects. A warning may be noisy, yet there is **not enough basis to call it a false positive** without knowing the exact behavior for that library version.

## 19. Why Can Fixing False Positives Create False Negatives?

Unsafe ways to reduce findings include:

- Dropping CFG branches without proving them infeasible.
- Treating mutable fields as constant across two reads.
- Defaulting unknown library calls to having no side effects.
- Keeping only one "common" implementation in the call graph.
- Treating a `trim()` call as a universal SQL/HTML sanitizer.
- Applying non-null summaries to libraries that can return `null`.
- Using strong updates on abstract heap locations representing multiple runtime objects.
- Disabling rules or suppressing entire modules because of one false positive.

Those shortcuts **remove real runtime states** from the model, which can cause the tool to miss real bugs.

A trustworthy improvement should:

1. Preserve necessary over-approximation principles.
2. Add **proven predicates or invariants**.
3. Refine heap/call contexts or library summaries with evidence.
4. Re-test with both genuinely buggy cases (**positive tests**) and safe cases (**negative tests**).
5. Report UNKNOWN when evidence is lacking, rather than concluding SAFE.

## 20. Triage Workflow for Warnings Suspected of Merge/Path Infeasibility

Example finding:

~~~text
Rule: POSSIBLE_NULL_DEREFERENCE
Location: Example.safeLength at text.length()
State at location: MAYBE_NULL
Trace:
    if(flag) text=null
    else text="ready"
    join
    if(!flag) text.length()
Path conditions: not checked
~~~

Review steps:

1. **Identify the property:** can `null` be dereferenced at the exact reported expression?
2. **Find the join point:** which branches produce `NULL` and `NON_NULL`?
3. **Record branch relations:** `flag=true⇒text=null` and `flag=false⇒text="ready"`.
4. **Check the guard before the sink:** the sink runs only when `flag=false`.
5. **Check whether variables change:** local reassignment, fields, aliasing, callee side effects, concurrency.
6. **Check trace feasibility:** the `text=null` branch plus the sink requires `flag=true∧flag=false`, which is unsatisfiable.
7. **Check for other traces:** proving **one** trace infeasible does not prove all paths to the sink are infeasible.
8. **Verify assumptions:** Java semantics, exact JDK, classpath, method implementations, and control-flow exceptions.
9. **Assign an accurate status:** evidenced false positive, potential, confirmed, or unknown.
10. **Propose improvements:** path-aware analysis, predicate refinement, relational domains, or narrow documented suppression.
11. **Add regressions:** keep one non-failing test on current code and one variant introducing a real bug.
12. **After refactoring:** re-check, since adding an assignment to `flag` can invalidate the previous proof.

### 20.1. Evidence Strength Table

| Observation | Valid Conclusion |
|---|---|
| Abstract state intersects Bad | Possible in the model; not necessarily a real bug |
| One trace is UNSAT | That trace is infeasible under an accurate encoding |
| All traces to Bad proven UNSAT | Property safe can be concluded if check is sound/scoped |
| Solver SAT with valid concrete witness | Bug confirmed within scope |
| Some tests fail to reproduce | Insufficient to conclude |
| Timeout/missing library | UNKNOWN or limited result |
| CI reports 0 findings | No findings under ruleset/scope; not a proof |

## 21. Precision vs. Performance Trade-offs

| Technique | Which Warnings Does It Reduce? | Limitation |
|---|---|---|
| **Guard refinement** | Nullness/intervals after `if` | Does not retain relations across joins if domain is coarse |
| **Path sensitivity** | Contradictory-condition traces | Path explosion |
| **Trace partitioning** | Keeps important paths separate | Increases number of partitions |
| **Relational domains** | Loss of relations like `x+y=1` | Higher computational cost |
| **SMT feasibility check** | Paths with UNSAT constraints | Solver cost and timeouts |
| **CEGAR** | Eliminates spurious paths on demand | Multiple iterations; can return UNKNOWN |
| **Context-sensitive summaries** | Mixing call sites/receivers | Many contexts |
| **Precise points-to** | Spurious aliases, spurious callees | Heap/call-graph cost |
| **Narrowing/thresholds** | Coarse widening in loops | Cannot recover out-of-domain relations |
| **Library/API models** | Wrong return/sanitizer assumptions | Must match exact version |

IDEs usually need fast feedback, builds can run broader analysis, and CI can enable deep checks for critical findings. Do not blindly enable maximum sensitivity everywhere; measure **false positive reduction, retained coverage, and cost**.

## 22. Integrating Java Static Analysis into IDE, Build, and CI

Practical workflow:

1. Specify rules: null dereference, SQL taint, bounds, resource ownership, or API misuse.
2. Prepare the **exact JDK, source level, dependencies, bytecode, classpath, and library summaries**.
3. Create labeled fixtures: branch merges producing spurious paths, feasible paths with real bugs, spurious aliases, call-site mixups.
4. Verify how far the analyzer supports **path sensitivity, trace feasibility, SSA, and symbolic reasoning**; do not assume every rule has them.
5. In the IDE, distinguish **partial/incremental** feedback from fully analyzed results.
6. In the build, make tool/ruleset/version reproducible and archive traces/configurations.
7. In CI, track **new/existing findings, baselines, suppressions, excluded modules, and timeouts/UNKNOWN** separately.
8. In reviews, require explaining **which branches enter the join, which conditions conflict, and which values can still change**.
9. After reducing false positives, re-run positive/negative regression tests to catch newly introduced false negatives.
10. Never declare a program "completely safe" based solely on 0 warnings or a single proven-infeasible path.

Java tools such as Checkstyle, PMD, Error Prone, SpotBugs, and security analyzers have **different analysis depths and rulesets**. Do not assume they all perform SMT-based path verification; check the capabilities of the **actual version and rule in use**.

### 22.1. Triage Record Template

~~~text
Finding:
  Rule: POSSIBLE_NULL_DEREFERENCE
  Location: safeLength -> text.length()
  Review status: FALSE_POSITIVE_WITH_EVIDENCE

Branch constraints:
  flag=true  => text=null
  flag=false => text="ready"
  sink guard => flag=false
  null branch + sink => flag AND !flag => UNSAT

Assumptions:
  flag and text are local, not reassigned between checks
  CFG and Java boolean semantics modeled correctly

Action:
  Add path-sensitive regression test
  Document precise reason before narrow suppression
~~~

This is an **illustrative template**, not output from a real tool. A production ticket should record the file/commit, rule ID, and evidence for the exact code revision under review.

## 23. Self-Check Exercises

### Exercise 1 — Interval After Join

~~~java
int x = flag ? 3 : 9;
if (x == 6) reportError();
~~~

What is the runtime set of `x`? What interval does an interval join give? Why might it warn redundantly?

### Exercise 2 — Loss of Relation

~~~java
int a, b;
if (flag) { a=2; b=3; }
else      { a=3; b=2; }
if (a == b) reportError();
~~~

Compute each variable's value set, the real pairs, and the spurious pairs from the Cartesian product.

### Exercise 3 — Null Guard

~~~java
String s = ready ? "ok" : null;
if (ready) System.out.println(s.length());
~~~

Explain why this is safe; what information might an analyzer lose?

### Exercise 4 — Reassignment

~~~java
String s = ready ? "ok" : null;
ready = !ready;
if (ready) System.out.println(s.length());
~~~

Is there a real bug? Provide an input.

### Exercise 5 — Taint

~~~java
String sql = safeMode ? "SELECT 1" : "SELECT " + request;
if (safeMode) rawSqlExecute(sql);
~~~

If `safeMode` is the same unmodified local variable, is there a request→sink path?

### Exercise 6 — SSA Phi

Two phi-nodes `x3=phi(x1,x2)` and `y3=phi(y1,y2)` choose according to the same predecessor. Is SSA alone sufficient to prove `x3!=y3`?

### Exercise 7 — Relational Invariant

Given `x+y=1`, with `x,y∈{0,1}`. Prove `x!=y` and explain why single-variable intervals may fail to prove it.

### Exercise 8 — SMT

A trace requires `count>20` and `count<10`. Is feasibility SAT or UNSAT? Does it prove the whole method safe?

### Exercise 9 — Concurrent Field

~~~java
volatile boolean flag;
if (flag) actionA();
if (!flag) actionB();
~~~

Can executing both branches be considered impossible in all executions?

### Exercise 10 — Return Mixed at Call Sites

~~~java
String a = identity("fixed");
String b = identity(requestInput);
~~~

Why might a shared return summary falsely mark `a` as tainted? Which summary is more appropriate?

### Exercise 11 — One UNSAT Trace

A warning has two traces to the same sink. The first trace is UNSAT; the second trace has not been checked yet. Is that enough to prove a false positive?

### Exercise 12 — Loop

~~~java
int i=0;
while (i < 100) i++;
if (i > 100) reportError();
~~~

How can coarse widening generate an extra warning? When does narrowing help?

### Exercise 13 — Preserving Soundness

A path-pruning optimization reduces warnings by 80%. What should be checked to avoid inadvertently introducing false negatives?

### Exercise 14 — Same Condition Expression

A report contains `if (service.isReady())` and later `if (!service.isReady())`. Can you conclude a trace taking both branches is UNSAT? Why or why not?

### Exercise 15 — Unknown Library

A tool reports `MAYBE_NULL` because a callee in a JAR has no summary. Can you automatically conclude the issue is caused by branch merging? What evidence should you look for?

## 24. Suggested Answers

1. Real `{3,9}`; interval `[3,9]` contains spurious `6`.
2. `V(a)=V(b)={2,3}`; real pairs `(2,3),(3,2)`; spurious `(2,2),(3,3)`.
3. When `ready=true`, `s="ok"`; the dereference only occurs on that branch. A join can lose the relationship between `ready` and `s`.
4. Yes. `ready=false` initially sets `s=null`, then inverting `ready=true` causes the dereference to throw `NullPointerException`.
5. No, if `safeMode` does not change: the sink runs with constant SQL; the branch with input never calls the sink.
6. No. SSA provides phi-nodes and assignment sources, but the solver still must keep selections from the same predecessor together or maintain an equivalent relation.
7. If `x=y`, then `2x=1` has no integer solution. Interval `[0,1]` for both variables does not retain this relation.
8. UNSAT; proves only that this trace is infeasible, not all traces to errors.
9. No. Two reads of a volatile field can observe two different values if another thread writes between them.
10. Taint from `requestInput` can falsely spread to `a`. A relational summary `return.taint = argument.taint` applied per call site preserves precision.
11. Not yet. The remaining trace could be feasible; all possibilities or a general proof must be checked.
12. Widening may retain `i∈[100,+∞]` at the exit. Narrowing/thresholds can recover the bound if sound, but cannot resolve relations beyond the domain's expressive power.
13. Use regression tests including real bugs and safe cases; verify pruning conditions and semantics, check concrete witnesses or proof obligations, and return UNKNOWN when models are missing.
14. Do not jump to that conclusion: `isReady()` can return different values between calls due to mutable state/side effects.
15. No. The warning may come from an unknown return; inspect the body/bytecode, contract, or version-accurate summary, as well as caller guards.

## 25. Summary

- **Join** is a necessary operation in many data-flow analyses, yet it can introduce unreal values or **unreal value combinations**.
- **Loss of correlation** can occur even when each individual variable is approximated accurately.
- An **infeasible path** requires contradictory branch/call/heap constraints within a single execution.
- A **potential warning** from over-approximation is not yet a real bug; you must prove a violating path feasible or prove all paths excluded before concluding.
- **SSA** does not automatically replace path sensitivity; relational domains, SMT, and CEGAR can reduce spurious warnings.
- **Widening, call context, heap aliasing, and library summaries** also affect precision and require separate triage.
- **Do not reduce false positives by discarding runtime possibilities without evidence**, as that can turn them into false negatives.
- In **IDE/build/CI**, document scope, assumptions, completion status, and evidence before suppressing a finding.

**Key question:** "Can the values and conditions merged by the tool actually co-occur in a single execution, or did the join lose correlation and turn the warned trace into an infeasible path?"
