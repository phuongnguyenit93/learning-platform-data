# Join, Meet, and How Information Is Combined

In the **Abstract Interpretation** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, **join** and **meet** are the key operations allowing a static analyzer to combine information from different execution paths. They appear in nullness analysis, interval analysis, constant propagation, untrusted data tracking, definite assignment, liveness, and many Java bug-detection rules.

The module aims at understanding static analysis on source code and bytecode, control flow, data flow, abstract interpretation, bug rules, and security risks—while learning to read warnings, distinguish *false positives*, and bring Java analyzers into IDEs, builds, and CI. This lesson focuses on **the mathematical meaning and exact application of join/meet**, because confusing *control-flow merging*, *state merging*, and *set intersection* easily leads to wrong conclusions.

## 1. Why Does Information Need to Be Combined?

Consider the method:

~~~java
static int length(boolean fromCache, String cached, String input) {
    String value;
    if (fromCache) {
        value = cached;
    } else {
        value = input;
    }
    return value.length();
}
~~~

A static analysis tool might know `cached` is `NON_NULL`, while `input` is `MAYBE_NULL`. When the two `if/else` branches meet before `value.length()`, the tool must produce **a single description** broad enough to cover every value `value` can hold:

~~~mermaid
flowchart TD
    A{"fromCache?"} -->|true| B["value = cached: NON_NULL"]
    A -->|false| C["value = input: MAYBE_NULL"]
    B --> D["Merge point: join"]
    C --> D
    D --> E["value: MAYBE_NULL"]
    E --> F["value.length(): check null risk"]
~~~

In the example, the post-merge information must allow both `null` and non-`null` cases. If the tool kept only the safe result of the `true` branch, it could miss a `NullPointerException`. If the tool merged too coarsely, it could emit a warning for an actually infeasible path.

**Join** is the combination operation typically used at CFG points with multiple incoming paths in a *may* analysis under the appropriate precision order. **Meet** is the combination operation in the opposite direction of that order; it can express applying an additional constraint or serve as the combining operator in *must* problems, depending on the choice of domain and ordering.

Join/meet cannot be understood merely by saying "join is union, meet is intersection" while ignoring **the abstract domain and ordering relation**.

## 2. Concrete State Sets and Abstraction

Real programs run with **concrete** values. For example, a `String` variable at a moment may be `null`, the string `"abc"`, the empty string, or any of infinitely many other strings. An analyzer cannot enumerate all objects/paths in general.

Instead, it uses an **abstract domain** consisting of a small number of states expressing properties of interest. For nullness, we may need only:

- `NULL`: every described value is `null`.
- `NON_NULL`: every described value is not `null`.
- `MAYBE_NULL` or `TOP`: may be `null` or not.
- `BOTTOM`: empty value set, meaning **no feasible concrete state** at that location under the model.

Imagine classifying values solely by two concrete possibilities `null` and `non-null`:

| Abstract state | Set of possibilities represented |
|---|---|
| `BOTTOM`, denoted `⊥` | `∅` |
| `NULL` | `{null}` |
| `NON_NULL` | `{non-null}` |
| `TOP` or `MAYBE_NULL`, denoted `⊤` | `{null, non-null}` |

**Distinguish carefully:** `BOTTOM` in this model means "no feasible state", **not the Java value `null`**. `TOP` means "not enough known to distinguish the two possibilities", **not a special runtime value**.

The pair of operators **abstraction** `α` and **concretization** `γ` is commonly used to express the relationship between abstract descriptions and concrete state sets. A conservative analysis needs the abstract description to **cover** the concrete states the program can reach within its assumptions. That is the basis of **soundness** (*not omitting real possibilities under the specified model*), which does not mean every warning will be a real bug.

## 3. Precision Order and Lattices

To know how to combine two states, we must first specify the ordering relation `⊑`.

In the nullness domain above, we establish:

> `a ⊑ b` means **every concrete possibility described by a is also described by b**. Then `a` is generally at least as precise as `b`.

For example, `NULL ⊑ TOP`, because `{null}` is contained in `{null, non-null}`. However, `NULL` and `NON_NULL` **are incomparable**: neither set contains the other.

~~~mermaid
flowchart BT
    B["⊥ BOTTOM: infeasible"] --> N["NULL"]
    B --> V["NON_NULL"]
    N --> T["⊤ TOP: MAYBE_NULL"]
    V --> T
~~~

The diagram is a four-element **lattice** (ordered lattice). Any two elements have:

- **Join** (*least upper bound*, denoted `a ⊔ b`): the smallest upper bound under `⊑`, i.e., the **least precision-losing description in the domain** that still covers both `a` and `b`.
- **Meet** (*greatest lower bound*, denoted `a ⊓ b`): the largest lower bound under `⊑`, i.e., the **largest description still contained in both** possibility sets.

With the possibility-set and inclusion-order interpretation, one can picture join as union and meet as intersection. In another abstract domain, the result may require **approximation** because the domain cannot represent exact sets.

### 3.1. Computation Rules in the Nullness Lattice

| `a` | `b` | `a ⊔ b` (join) | `a ⊓ b` (meet) |
|---|---|---|---|
| `NULL` | `NON_NULL` | `TOP` | `BOTTOM` |
| `NULL` | `TOP` | `TOP` | `NULL` |
| `NON_NULL` | `TOP` | `TOP` | `NON_NULL` |
| `NULL` | `NULL` | `NULL` | `NULL` |
| `BOTTOM` | `NON_NULL` | `NON_NULL` | `BOTTOM` |
| `TOP` | `BOTTOM` | `TOP` | `BOTTOM` |

For instance:

\[
NULL \sqcup NON\_NULL = TOP
\]

\[
TOP \sqcap NON\_NULL = NON\_NULL
\]

\[
NULL \sqcap NON\_NULL = BOTTOM
\]

The last line says **no value is simultaneously definitely `null` and definitely not `null`**. This is especially useful when filtering branch conditions. It does not say Java executes an operation called `meet` at runtime.

### 3.2. Key Algebraic Properties

In a lattice, join and meet satisfy:

- **Commutativity:** `a ⊔ b = b ⊔ a`, `a ⊓ b = b ⊓ a`.
- **Associativity:** `(a ⊔ b) ⊔ c = a ⊔ (b ⊔ c)`, and similarly for meet.
- **Idempotence:** `a ⊔ a = a`, `a ⊓ a = a`.
- **Absorption:** `a ⊔ (a ⊓ b) = a` and `a ⊓ (a ⊔ b) = a`.

In domains with `⊥` and `⊤`:

\[
a \sqcup \bot = a,\qquad a \sqcap \top = a
\]

\[
a \sqcup \top = \top,\qquad a \sqcap \bot = \bot
\]

These properties help implement and optimize worklist algorithms, yet **do not replace** proving that transfer functions accurately represent statement semantics.

## 4. Join at CFG Merge Points

Consider:

~~~java
String name;
if (useDefault) {
    name = "guest";               // NON_NULL
} else {
    name = lookupName();          // may be null
}
System.out.println(name.length());
~~~

If `lookupName()` can return `null`, the state at merge is:

~~~text
True branch:   name = NON_NULL
False branch:  name = TOP
                         |
                     join ⊔
                         v
After if/else: name = TOP
~~~

**Why does joining with `TOP` remain `TOP`?** Because the second branch already contains both `null` and non-`null` possibilities. The first branch does not eliminate the `null` possibility of the second branch across the *set of all execution paths*.

One must distinguish a **merge node** in the graph from the **join operator** on data. A CFG node has multiple incoming edges; the join operator determines how analysis state is combined **when information arrives along those edges**. A merge point might not receive some branches because they already executed `return` or `throw`.

### 4.1. Early-Terminating Branches Do Not Participate in Joins They Never Reach

~~~java
static int safeLength(String name) {
    if (name == null) {
        return 0;
    }
    return name.length();
}
~~~

The `name == null` path terminates before `name.length()`. That branch's state **is not joined into the state at the call** simply because both statements are in the same method.

~~~text
Entry: name = TOP
              |
       name == null?
        /         \
  true: NULL   false: NON_NULL
  return 0      name.length()
       \          /
        [Synthetic Exit]
~~~

There may be a merge point at a synthetic `Exit` node, but there is no merge point combining the two branches **before `name.length()`**. A tool that gets reachability wrong will produce a *false positive* here.

## 5. Meet for Refining Information by Condition

In the **set-of-possibilities** model, a branch condition can be viewed as a **constraint** to intersect with the incoming state.

~~~java
static void submit(String value) {
    if (value != null) {
        send(value);
    }
}
~~~

Before `if`, `value = TOP` (may be null or not). On the **true** condition edge, the constraint is `NON_NULL`:

\[
TOP \sqcap NON\_NULL = NON\_NULL
\]

On the **false** edge, the constraint is `NULL`:

\[
TOP \sqcap NULL = NULL
\]

Therefore, assuming no reassignment destroys the information, at `send(value)` on the true branch the analyzer knows `value` is not `null`.

A contradictory case:

~~~java
static void impossible(String value) {
    if (value == null) {
        if (value != null) {
            consume(value); // infeasible if value does not change
        }
    }
}
~~~

On the outer branch, `value = NULL`; the inner condition requires `NON_NULL`:

\[
NULL \sqcap NON\_NULL = BOTTOM
\]

The result `BOTTOM` means **the inner branch is infeasible** under the model used. However, one must not generalize that every real-world condition check can be performed using just single-variable meet: conditions involving multi-variable relationships, aliasing, side-effecting calls, multithreading, or overflow may require more sophisticated domains.

**Technical note:** filtering a branch is usually implemented by an **edge-dependent transfer function** (*edge transfer/assume*). Meeting with a constraint is a valid example for the possibility-set domain above, **not a fixed formula for every abstract domain**.

## 6. Join and Meet in the Interval Domain

The nullness domain distinguishes only two kinds of values. Another common domain is **intervals**, representing a set of integers by a continuous range `[l, u]`.

Examples:

- `[1, 5]` represents integers from 1 through 5.
- `[-∞, +∞]` represents all numbers within model range, usually `TOP`.
- `∅` is `BOTTOM`, no feasible value.

We use the order given by inclusion of the represented integer sets.

### 6.1. Join of Two Intervals

For two non-empty intervals:

\[
[l_1,u_1] \sqcup [l_2,u_2]
= [\min(l_1,l_2),\max(u_1,u_2)]
\]

Example:

\[
[0,2] \sqcup [5,8] = [0,8]
\]

**Values 3 and 4 actually belong to neither input interval**, yet lie inside `[0,8]`. The interval domain cannot store the discrete set `{0,1,2,5,6,7,8}` with a single interval. Join selects the **smallest interval enclosing both**, accepting precision loss.

That is why a conservative interval analysis sometimes reports value possibilities in a range the program never produces.

### 6.2. Meet of Two Intervals

Meet corresponds to the intersection of two integer sets, which remains an interval or empty:

\[
[l_1,u_1] \sqcap [l_2,u_2]
= [\max(l_1,l_2),\min(u_1,u_2)]
\]

If the lower bound exceeds the upper bound, the result is `BOTTOM`.

Examples:

\[
[0,5] \sqcap [3,10] = [3,5]
\]

\[
[0,2] \sqcap [5,8] = \bot
\]

### 6.3. Interpreting Conditions with Intervals

~~~java
static int clampNonNegative(int x) {
    if (x < 0) {
        return 0;
    }
    return x;
}
~~~

If before the condition the analyzer knows `x ∈ [-10,10]`, on the `x >= 0` edge it can refine via meet:

\[
[-10,10] \sqcap [0,+\infty] = [0,10]
\]

Then, at `return x` on the non-negative branch, the result belongs to `[0,10]`. At `return 0` on the negative branch, the return value is `[0,0]`. Joining the return-value information of **both branches** (assuming the model merges them into a synthetic return node) yields `[0,10]`.

To analyze real Java `int`, the tool must also accurately account for **32-bit type bounds** and overflow semantics when arithmetic operations occur. Using interval formulas over mathematical integers without considering overflow can make reasoning unsound.

## 7. A Runnable Java Example: Computing Nullness Join and Meet

The self-contained code below models the four nullness states using a **two-bit mask**: the first bit represents the `null` possibility, and the second bit represents the `non-null` possibility.

- `BOTTOM = 00`: no possibilities.
- `NULL = 01`.
- `NON_NULL = 10`.
- `TOP = 11`.

With this possibility-set representation, **bitwise OR** is join and **bitwise AND** is meet.

~~~java
public class NullnessLatticeDemo {
    enum Nullness {
        BOTTOM(0),
        NULL(1),
        NON_NULL(2),
        TOP(3);

        private final int mask;

        Nullness(int mask) {
            this.mask = mask;
        }

        static Nullness fromMask(int mask) {
            for (Nullness state : values()) {
                if (state.mask == mask) {
                    return state;
                }
            }
            throw new IllegalArgumentException("Invalid mask: " + mask);
        }

        Nullness join(Nullness other) {
            return fromMask(this.mask | other.mask);
        }

        Nullness meet(Nullness other) {
            return fromMask(this.mask & other.mask);
        }
    }

    public static void main(String[] args) {
        Nullness fromIf = Nullness.NON_NULL;
        Nullness fromElse = Nullness.NULL;

        Nullness merged = fromIf.join(fromElse);
        System.out.println("Join two branches: " + merged);

        Nullness whenNotNull = merged.meet(Nullness.NON_NULL);
        System.out.println("On x != null: " + whenNotNull);

        Nullness impossible = Nullness.NULL.meet(Nullness.NON_NULL);
        System.out.println("Contradiction: " + impossible);

        System.out.println("Join with BOTTOM: "
            + Nullness.BOTTOM.join(Nullness.NON_NULL));
    }
}
~~~

Compile and run with JDK 11+:

~~~bash
javac NullnessLatticeDemo.java
java NullnessLatticeDemo
~~~

Expected output:

~~~text
Join two branches: TOP
On x != null: NON_NULL
Contradiction: BOTTOM
Join with BOTTOM: NON_NULL
~~~

This is an **algebraic model** meant to explain join/meet. It **does not automatically** parse source code, build a CFG, handle aliasing, or prove a call safe. In a real analyzer, states must also be associated with variables, object fields, CFG edges, and the definitions of individual Java operations.

## 8. Combining Multiple Variables: Product Domains and Lost Correlations

In a real analyzer, the state at a node is not just a single `NULL` value. It is usually a **mapping from variables/expressions to abstract states**, for example:

~~~text
State {
    userId -> NON_NULL
    token  -> MAYBE_NULL
    count  -> [0, 10]
}
~~~

If the domains are independent, combination is usually computed **component-wise**:

\[
(\text{x}_1,\text{y}_1) \sqcup (\text{x}_2,\text{y}_2)
= (\text{x}_1\sqcup\text{x}_2,\ \text{y}_1\sqcup\text{y}_2)
\]

Example:

~~~java
int x;
int y;
if (flag) {
    x = 0;
    y = 1;
} else {
    x = 1;
    y = 0;
}
consume(x, y);
~~~

After `if/else`, an independent interval domain may give:

~~~text
x ∈ [0,1]
y ∈ [0,1]
~~~

However, the only actual pairs are `(0,1)` and `(1,0)`. The independent representation also allows `(0,0)` and `(1,1)`—pairs that **never arise** from these two branches. We lost the **correlation** `x + y = 1`.

A *relational domain* can preserve that invariant, though usually at higher cost. This is a trade-off among **precision, performance, and scalability**. Higher precision in one aspect does not automatically guarantee precision in every other aspect.

## 9. Is "Join Is Union, Meet Is Intersection" Always True?

**No, unless the lattice ordering is specified.** This is an easy place to get confused when reading data-flow analysis literature.

### 9.1. Under Standard Inclusion Order

Take sets of definitions that may reach a point, and define:

\[
A \sqsubseteq B \iff A \subseteq B
\]

Then:

\[
A \sqcup B = A \cup B
\]

\[
A \sqcap B = A \cap B
\]

A *may*-style **reaching definitions** problem usually uses **union** of sets arriving from predecessors. A definition only needs to reach on **one** path to be included in the result.

### 9.2. Under Reverse Order

The **definite assignment** problem asks which variables are **definitely assigned on every path**. At a merge point, "definitely assigned" information is kept only if it appears on **every** incoming path—so **set intersection** must be used.

Example:

~~~java
int number;
if (flag) {
    number = 1;
} else {
    number = 2;
}
use(number); // assigned on both branches
~~~

If the second branch did not assign `number`, before `use(number)` we could not prove the variable definitely assigned.

In **lattice theory**, we can choose **reverse inclusion** order for *must*-style fact sets:

\[
A \sqsubseteq_{\mathrm{rev}} B \iff A \supseteq B
\]

Then, strictly under that reversed order, **join (least upper bound) is set intersection**, while meet (greatest lower bound) is set union.

Hence, literature may say "combine branches using meet" when using **standard set-inclusion order**, or call that combination **the join of the reversed lattice**. Both statements can describe **the exact same intersection operation** without contradiction, provided the author defines the ordering clearly.

### 9.3. Do Not Conflate Three Classification Axes

| Concept | Question answered | Example |
|---|---|---|
| **Analysis direction:** forward/backward | Along which CFG edge direction are facts propagated? | Forward reaching definitions, backward liveness |
| **Path quantification:** may/must | At least one path or all paths? | May-taint; must-style definite assignment |
| **Lattice order:** `⊑` | Which state is more precise / more abstract? | Inclusion or reverse inclusion |
| **Mathematical join/meet** | Least upper bound / greatest lower bound under `⊑`? | Nullness join or interval meet |

A **backward** analysis can be *may* (live variables) or *must* (very busy expressions). A **forward** analysis can also be may or must. **Analysis direction by itself does not determine join or meet.**

## 10. Join in Worklist Algorithms and Loops

CFGs with loops lead to cyclic dependencies between nodes. A single pass may not propagate enough information. Analyzers usually use a **worklist** to update states until reaching a **fixed point**.

In a forward may-analysis over an inclusion-ordered domain, an outline is:

~~~text
Initialize state[n] = BOTTOM for unvisited nodes
Set state[entry] = initialState
Add entry to worklist

while worklist is not empty:
    n = pop a node
    out = transfer(n, state[n])

    for each edge e from n to successor s:
        candidate = assume(e, out)   // filter by branch condition if any
        next = join(state[s], candidate)

        if next != state[s]:
            state[s] = next
            add s to worklist
~~~

This workflow explains the role of each operation:

- **Transfer:** describes statement behavior, e.g., `x = null` sets x's state to `NULL`.
- **Assume/filter:** refines along conditional edges, e.g., `x != null` turns x's state into `NON_NULL` if feasible.
- **Join:** folds possibilities from a new path into existing information at the target node.
- **Worklist:** reprocesses a node whenever its incoming information changes.

This pseudocode is **for a specific forward may-analysis**, not a mechanical template for every analysis. For *must* problems, backward propagation, reversed-order domains, multiple exits, or complex abstract states, the combining operation and initialization must be adjusted accordingly.

### 10.1. Loop Example That Expands State

~~~java
int i = 0;
while (i < limit) {
    i++;
}
consume(i);
~~~

If an analyzer keeps individual concrete values of `i`, paths through the loop can generate infinitely many states (considering unbounded mathematical integers). In the interval domain, it may start at `[0,0]`; when propagating around the loop, it may generate `[0,1]`, `[0,2]`, ... without sufficiently strong bounding info. Such a sequence does not stabilize in finitely many steps on its own.

For Java `int`, the true value domain is finite yet huge; stepping through every bound is still impractical. Therefore, analyzers often need convergence-acceleration techniques.

### 10.2. Widening Differs from Join

**Widening** (commonly denoted `▽`) can change state more aggressively than join to force ascending chains to terminate in finitely many steps. For intervals, a simple widening policy might push a growing upper bound to `+∞` and a shrinking lower bound to `-∞`.

Conceptual example:

~~~text
old state: [0, 3]
new state: [0, 4]

join:        [0, 4]
widening:    [0, +∞]  (under a simple widening policy)
~~~

Widening **intentionally sacrifices extra precision** so analysis terminates. Some analyzers apply **narrowing** after widening to tighten the approximation, though there is no guarantee the tightest interval can always be recovered.

Important: **widening is not meet**, and it should not be swapped with join without understanding the algorithm's soundness and convergence requirements.

## 11. Join/Meet in Security Analysis (Taint)

A taint analyzer marks values that may contain **untrusted** data and tracks how that data flows to sensitive APIs (*sinks*).

In a simple domain with two possibilities `CLEAN` and `TAINTED`, we can use the same possibility-set idea as nullness:

~~~text
⊥                  : no feasible path
CLEAN              : definitely clean in the model
TAINTED            : definitely tainted in the model
MAYBE_TAINTED (⊤)  : may be clean or tainted
~~~

When two branches meet:

~~~java
String filter;
if (acceptInput) {
    filter = userInput;     // suppose TAINTED
} else {
    filter = "active = 1";  // CLEAN
}
String sql = "SELECT * FROM users WHERE " + filter;
statement.executeQuery(sql);
~~~

Combining in may-taint style:

\[
TAINTED \sqcup CLEAN = MAYBE\_TAINTED
\]

If `userInput` truly is an untrusted source, there is a path from the source through string concatenation to `Statement.executeQuery(String)`. The tool can report an SQL injection risk. **The warning only says a risky path exists**, not that every execution carries an attack payload.

To reach a sound conclusion, we also need:

1. **Symbol/type resolution:** is `executeQuery` really the JDBC API to inspect?
2. **Data flow:** does taint pass through assignments, string concatenation, and calls into the SQL argument?
3. **Control flow:** is the path from the input-receiving branch to the sink feasible?
4. **Sanitizer/API models:** which operations truly neutralize data in the exact context? `trim()` does not prevent SQL injection; binding parameters via `PreparedStatement` means something very different from SQL string concatenation.
5. **Abstract state sets:** does join turn one clean state and one tainted state into `MAYBE_TAINTED`?

An overly coarse taint model can generate *false positives* by ignoring real safeguards; a model missing sources, sinks, or call paths can generate *false negatives*.

## 12. Choosing Combining Operations When Designing a Rule

To design an abstract analysis, determine each in turn:

| Decision | Design question | Example |
|---|---|---|
| **Property to track** | What do we want to know at each point? | Possibly `null`, numeric value, taint, live variables |
| **Abstract domain** | Which abstract states exist? | 4-state nullness; intervals |
| **Meaning of `⊑`** | Which state is broader / more precise than another? | Inclusion of possibility sets |
| **Join and meet** | What are least upper / greatest lower bounds under that order? | Nullness uses union/intersection of possibilities |
| **Boundary conditions** | What info do entry/exit start with? | Parameters may be `MAYBE_NULL` |
| **Transfer functions** | How do assignments, calls, conditions update state? | `x = new Object()` sets `NON_NULL` |
| **Edge conditions** | How do `if` constraints refine state? | `x != null` eliminates `NULL` on true branch |
| **Convergence strategy** | Are there loops, infinite domains, widening? | Intervals with growing bounds |
| **Scope and cost** | Intraprocedural or interprocedural, aliasing? | Field/heap analysis costs more than locals |

### 12.1. Principles for Sound Combining Operations

In an inclusion-ordered **may** domain, the join result must **cover all possibilities** represented by the incoming states. One must not arbitrarily pick whichever branch "looks more common", as that can miss bugs.

When using **meet to filter**, only possibilities that **truly contradict** the known condition may be eliminated. For example, `x != null` is valid to eliminate null when no operation invalidates that assumption; however, one cannot assume a call has no side effects just because its method name suggests so.

### 12.2. Why Different Domain Choices Yield Different Results

~~~java
int x;
if (flag) {
    x = 0;
} else {
    x = 2;
}
if (x == 1) {
    warn();
}
~~~

- **Interval domain**: after join, `x ∈ [0,2]`. Value `1` lies in the interval, so using intervals alone, the tool may fail to eliminate `warn()`.
- **Finite set domain** can retain `x ∈ {0,2}`; meeting with `x == 1` gives the empty set, so the branch is infeasible.
- **Simple constant domain** may merge two distinct constants into `TOP`, even less precise than intervals in this situation.

This illustrates **false alarms from an insufficiently expressive abstract domain**—not that the tool computed join incorrectly. A sound abstract interpreter can report **too many possibilities**.

## 13. Reading Warnings and Integrating into Java Workflows

A hypothetical warning:

~~~text
OrderService.java:42
POSSIBLE_NULL_DEREFERENCE:
value can be null at value.length()
Evidence:
  branch A: value = getDefault() -> NON_NULL
  branch B: value = lookup()     -> MAYBE_NULL
  merge:    value              -> MAYBE_NULL
~~~

How to read it:

1. **Check the source of each state:** is `getDefault()` really always non-null? Can `lookup()` be null per annotations, contracts, or tool models?
2. **Check the merge point:** do both branches actually reach `value.length()`? A branch with `return`, `throw`, or a contradictory condition might not enter the join.
3. **Check the combining operation:** in the nullness lattice, `NON_NULL ⊔ MAYBE_NULL = MAYBE_NULL` is the right result. Challenging the warning must rely on context or missing models, not wishing join had picked `NON_NULL`.
4. **Check analysis limitations:** missing classpath, bytecode, annotations, wrapper models, aliasing, or exception edges can affect results.
5. **Act:** if the value truly can be null, fix the guard/contract/assignment flow. If it is a *false positive*, document the rationale and scope of any suppression; if a missed case is found, review the domain and transfer functions.

In an **IDE**, an analyzer may use lightweight domains for fast feedback, sometimes accepting `TOP` because code is mid-edit. In **build/CI**, tools have fuller classpath, bytecode, libraries, and consistent configuration so they can produce steadier warnings; even so, that does not guarantee every data relationship is exact.

Java tools like **PMD, Error Prone, SpotBugs**, and security analyzers have varying models/capabilities depending on version, rules, and inputs. Not every tool exposes a lattice or join/meet trace directly. For rules requiring evidence interpretation, prefer tools that report locations, relevant paths, and warning reasons.

## 14. Self-Check Exercises

### Exercise 1. Joining Nullness States

~~~java
String id;
if (flag) {
    id = "known";
} else {
    id = null;
}
audit(id);
~~~

**Question:** What is the nullness state of `id` at `audit(id)`? Why can we not conclude `NON_NULL`?

### Exercise 2. Meet on a Conditional Branch

Suppose before `if` we know `x = TOP` (may be null or not). On branch `if (x != null)`, compute `TOP ⊓ NON_NULL`. If before `if` we already knew `x = NULL`, what state does the true branch have?

### Exercise 3. Interval Join/Meet

Compute:

- `[1,4] ⊔ [7,9]`
- `[1,4] ⊓ [3,8]`
- `[1,4] ⊓ [7,9]`

Which new values appear because the interval domain does not store disjoint intervals?

### Exercise 4. Set Intersection Yet Called Join?

In definite assignment, two branches carry sets of definitely assigned variables `{a,b}` and `{a,c}` respectively. At the merge point, what must the result be? If reverse inclusion order is chosen for this must-style domain, is that result a join or a meet by lattice definition?

### Exercise 5. Lost Correlation

~~~java
int a;
int b;
if (flag) {
    a = 1;
    b = 2;
} else {
    a = 2;
    b = 1;
}
check(a == b);
~~~

If the two variables are tracked with two independent intervals, might an analyzer think `a == b` can hold? In actual execution of this snippet, can the condition ever be true?

### Exercise 6. Loops and Widening

Why is ordinary join in the interval domain not always enough for the algorithm to terminate quickly when a loop causes an upper bound to increase repeatedly? What does widening help with and at what cost?

### Suggested Answers

1. `NON_NULL ⊔ NULL = TOP/MAYBE_NULL`. One branch assigns `null`, so a call after the merge must account for that possibility.
2. `TOP ⊓ NON_NULL = NON_NULL`. If the initial state is `NULL`, meeting with `NON_NULL` gives `BOTTOM`, meaning the true branch is infeasible assuming the variable does not change.
3. Join is `[1,9]`; the second meet is `[3,4]`; the last meet is `BOTTOM`. Interval join additionally includes `5` and `6`, which belonged to neither initial interval.
4. The result is `{a}` because only `a` is present on both paths. Under **reverse inclusion order**, this set intersection is a **join** (least upper bound), even though under ordinary inclusion order it is a meet.
5. Independent interval domains give `a ∈ [1,2]` and `b ∈ [1,2]`, so they may fail to rule out `a == b`. In reality only `(a,b) = (1,2)` or `(2,1)` occurs, so the condition is always false. Relationships or value-pair sets are needed to prove it.
6. Interval bounds can grow over many update rounds, producing long or infinite ascending chains in mathematical domains. **Widening** relaxes bounds to converge quickly and guarantee termination by design, trading off **precision**.

## 15. Takeaways

- **Join (`⊔`) is the least upper bound**, and **meet (`⊓`) is the greatest lower bound** under the **chosen lattice order**.
- In domains representing **sets of possibilities** ordered by inclusion, join corresponds to union of possibilities and meet corresponds to intersection; in the interval domain, join is the **smallest enclosing interval**, which may contain values absent from the inputs.
- At a CFG merge point, a may-analysis typically joins to keep all possibilities; on conditional edges, states can be filtered/refined based on constraints. **States from unreachable branches must not be fed into merge points**.
- **Set intersection in a must-analysis** may be called **join** if the lattice uses reverse inclusion order. Check the definition of `⊑` before interpreting documentation.
- **Widening** serves convergence and **differs from join and meet**; warning precision also depends on the abstract domain, control flow, data flow, library models, and handling of feasible paths.

When reading a Java warning where two branches meet, ask: **"Which possibilities did the tool describe on each branch, under which ordering did it combine them, and which possibilities did it keep or eliminate?"**
