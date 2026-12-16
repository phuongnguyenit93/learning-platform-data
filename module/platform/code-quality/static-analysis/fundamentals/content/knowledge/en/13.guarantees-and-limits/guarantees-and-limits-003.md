# Distinguishing Over-Approximation and Under-Approximation of Behavior Sets

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we study how to statically analyze Java source code and bytecode, from control-flow graphs, data flow, and abstract interpretation to bug-detection and security-risk rules. The practical problem is that a program can have infinitely many combinations of inputs, branches, loops, dynamic calls, and environmental effects. No tool can analyze all of that behavior with complete precision.

The **Guarantees and Limits** chapter requires distinguishing two fundamental strategies:

- **Over-approximation:** the model contains **every real behavior** within the check scope, yet may contain additional behaviors that cannot actually occur.
- **Under-approximation:** the model contains only **a subset of real behaviors** that have been explored or verified; other behaviors may not yet have been examined.

This distinction determines what a warning means: **a buggy path possible in the model** is not necessarily a real bug; **finding no bugs on explored paths** does not necessarily prove the program is safe.

## 1. Learning Objectives

After this lesson, you can:

1. Define the concrete behavior set `B(P)` and express both approximations via set inclusion relations.
2. Prove why a sound over-approximation can support **proving the absence of a bug class**, while warnings can still be spurious.
3. Prove why a credible under-approximation can **provide witnesses of real bugs**, while finding no bugs does not prove safety.
4. Identify **false positives**, **false negatives**, incomplete cases, and cases where a model fails to preserve Java semantics.
5. Analyze Java examples involving lost correlation between variables, division by 0, loops, and taint analysis.
6. Relate over/under-approximation to abstract interpretation, symbolic execution, testing, fuzzing, CFGs, call graphs, and libraries with missing implementations.
7. Evaluate the guarantee scope of results in IDEs, Maven/Gradle, and CI rather than relying solely on warning counts.

## 2. The Concrete Behavior Set of a Program

Let `P` be a Java program and `B(P)` be the **set of concrete behaviors** of the program within the scope under consideration:

~~~text
B(P) = {all genuinely possible behaviors of P
        for inputs and environments within assumptions}
~~~

A behavior can be an **execution trace** consisting of inputs, chosen branches, variable and heap values, calls, I/O, exceptions, and outcomes. Traces may terminate normally, terminate abnormally, or fail to terminate.

Consider:

~~~java
static int divide(boolean enabled) {
    int denominator = enabled ? 2 : 0;
    return 12 / denominator;
}
~~~

Within the method scope and the two `boolean` values:

- `enabled = true` produces the path `denominator = 2`, returning `6`.
- `enabled = false` produces the path `denominator = 0`, throwing `ArithmeticException` at the integer division.

If only **normal return values** `{6}` are recorded, the exception-throwing path has been missed. Therefore, when saying a model covers behaviors, one must specify whether it models **paths, states, return values, exceptions, or external effects**.

### 2.1. The Bad Behavior Set

Let `Bad` be the set of behaviors violating a specific property. For example:

- Performing integer division with denominator `0`.
- Dereferencing a `null` reference.
- Passing an SQL string concatenated from untrusted input to `Statement.executeQuery`.
- Leaving a scope without closing a caller-owned resource.

We have:

~~~text
No bug for that property      ⇔  B(P) ∩ Bad = {}
At least one bug exists       ⇔  B(P) ∩ Bad ≠ {}
~~~

`Bad` must be defined **according to real semantics and the property being checked**. For instance, a method intentionally throwing `IllegalArgumentException` on invalid input is not automatically a “bug” if that behavior matches its contract.

### 2.2. Scope of the Proof

An analysis may provide valid guarantees for:

- One method with defined preconditions.
- One module with known classpath and entry points.
- A specific ruleset for nullness, taint, or resource leaks.

That **does not automatically extend** to guaranteeing that all bugs in the entire application, all libraries, all environments, or all concurrent threads are modeled.

## 3. Over-Approximation: Never Dropping Real Behaviors

Let `O(P)` be the behavior set according to the model. It is a **sound over-approximation** if:

~~~text
B(P) ⊆ O(P)
~~~

That is, every real behavior in scope is present in the modeled set, even though the model may add **spurious** possibilities.

### 3.1. Conclusions Drawn When Checking Properties

If an analyzer has a model with sound coverage and finds that:

~~~text
O(P) ∩ Bad = {}
~~~

then because `B(P) ⊆ O(P)`, necessarily:

~~~text
B(P) ∩ Bad = {}
~~~

This is the basis for **proving the absence of a bug class** via conservative analysis: even a set wider than real behaviors contains no error paths.

Conversely:

~~~text
O(P) ∩ Bad ≠ {}
~~~

is **insufficient to prove a real bug exists**. The intersection may consist solely of spurious paths added by abstraction.

### 3.2. An Interval-Only Example

Suppose at one point a variable actually only belongs to `{2,8}`, yet an interval analyzer stores:

~~~text
Concrete values:  {2, 8}
Abstract value:   [2, 8]
Concretization:   {2, 3, 4, 5, 6, 7, 8}
~~~

The domain `[2,8]` covers every real value, while adding numbers 3 through 7. It proves `x != 0`, yet **does not prove `x != 5`**, even though 5 never actually occurs.

Over-approximation does not mean **the result is useless**; it chooses to trade away some precision to preserve coverage and reduce analysis cost.

## 4. Under-Approximation: Retaining Only Confirmed Behaviors

Let `U(P)` be the behavior set discovered by a method. It is a **sound under-approximation** if:

~~~text
U(P) ⊆ B(P)
~~~

Every trace in `U(P)` must be **genuinely feasible** under the published semantics and assumptions. It can be very small: a few test runs, some paths discovered by a fuzzer, or a symbolic execution path with a valid witness.

If:

~~~text
U(P) ∩ Bad ≠ {}
~~~

then a real bug exists:

~~~text
B(P) ∩ Bad ≠ {}
~~~

However, if:

~~~text
U(P) ∩ Bad = {}
~~~

one **cannot conclude** `B(P) ∩ Bad = {}`, because unexplored paths may still contain bugs.

### 4.1. Do Not Confuse “Explored” with “Verified”

If a symbolic executor constructs a path feasible only due to an **incorrect Java model**, that path might not be real. For example, a solver using unbounded mathematical integers while Java `int` overflows at 32 bits can yield inappropriate SAT/UNSAT conclusions.

A trace is only considered a **credible bug witness** when inputs, paths, and semantics are verified—ideally reproduced via a test or a sufficiently accurate solver model.

## 5. Comparison Table of the Two Approximation Directions

| Criterion | Over-approximation | Under-approximation |
| --- | --- | --- |
| Set relation | `B(P) ⊆ O(P)` | `U(P) ⊆ B(P)` |
| Can contain unreal paths | **Yes** | **No**, if properly guaranteed |
| Can miss real paths | **No**, within guarantee scope | **Yes** |
| No bug found in inspected set | Can prove absence of defined bug | **Insufficient** to prove absence of bugs |
| Violating path found | May be a spurious path | Provides real witness if confirmed |
| Dominant risk | **False positive** | **False negative** due to missed paths |
| Example techniques | Abstract interpretation with sound over-approximation | Testing, fuzzing, symbolic path finding with witnesses |

~~~mermaid
flowchart TD
    B["B(P): all real behaviors in scope"]
    O["O(P): over-approximation, B(P) contained in O(P)"]
    U["U(P): under-approximation, U(P) contained in B(P)"]
    B -->|"covered by"| O
    B -->|"subsets real behaviors"| U
    O --> X{"O(P) intersect Bad empty?"}
    X -->|Yes| V["Proves property bug-free, if model sound"]
    X -->|No| P["Possible bug or false alarm"]
    U --> Y{"U(P) intersect Bad non-empty?"}
    Y -->|Yes| W["Bug witness if trace feasible"]
    Y -->|No| N["No bug found yet; safety unproven"]
~~~

The diagram illustrates **inclusion relations**, not Java execution order.

### 5.1. Rules of Thumb

- **Over + no bug found:** can prove **absence of bug** within property scope, provided coverage is sound.
- **Over + bug found:** **possible bug**, feasibility must be verified.
- **Under + bug found:** can prove **existence of bug**, given a real trace.
- **Under + no bug found:** **cannot conclude** the entire program is safe.

## 6. Java Example: Over-Approximation Creating a False Positive

Consider:

~~~java
static int safeDivision(boolean first) {
    int x;
    int y;

    if (first) {
        x = 1;
        y = 0;
    } else {
        x = 0;
        y = 1;
    }

    int denominator = x + y;
    return 100 / denominator;
}
~~~

In the real program:

| `first` | `x` | `y` | `x+y` | Result |
| --- | ---: | ---: | ---: | ---: |
| `true` | 1 | 0 | 1 | 100 |
| `false` | 0 | 1 | 1 | 100 |

No path has a denominator equal to 0.

### 6.1. Merging Two Independent Variables Loses Correlation

An analyzer that does not preserve correlation between `x` and `y` may record at the join point:

~~~text
x ∈ {0, 1}
y ∈ {0, 1}
~~~

If it combines every pair, the result can be:

~~~text
x + y ∈ {0, 1, 2}
~~~

`0` is a **spurious possibility**: the state `(x=0,y=0)` never occurs. In reality only:

~~~text
(x, y) ∈ {(1,0), (0,1)}
x + y = 1
~~~

Thus a “possible division by zero” warning can be a **false positive** due to an **overly wide over-approximation**.

### 6.2. Improving Precision

A **path-sensitive** analysis or one tracking variable relations can:

- Keep two separate state pairs for the two branches.
- Retain conditional expressions equivalent to `ite(first, 1, 0)` and `ite(first, 0, 1)`.
- Use relational domains to prove `x + y == 1`.

Note that **flow-sensitive is not automatically path-sensitive**. A tool can still distinguish states by statement location while losing relationships between variables at a `join` point.

This example illustrates **one possibility**; not every interval analyzer will falsely warn if it includes optimizations recognizing correlations.

## 7. Java Example: Under-Approximation Missing a Real Bug

~~~java
static int calculate(boolean enabled) {
    int divisor = enabled ? 5 : 0;
    return 50 / divisor;
}
~~~

A test using only:

~~~java
int value = calculate(true); // 10
~~~

encounters no error. However:

~~~java
calculate(false); // ArithmeticException
~~~

is a real buggy path. The set of behaviors tested with `true` lies inside the real behavior set, yet **does not cover** the `false` path.

### 7.1. Loop Unrolling Limits

~~~java
static int readAt(int[] data, int target) {
    int index = 0;
    while (index < target) {
        index++;
    }
    return data[index];
}
~~~

Suppose `data` is non-null of length 3 and `target = 9`. After 9 iterations, `index = 9` and `data[9]` throws `ArrayIndexOutOfBoundsException`.

A symbolic executor that unrolls the loop at most 8 times **cannot examine this path** without an additional invariant/summary. The conclusion “no out-of-bounds found within 8 iterations” **must not be turned into** “the method has no out-of-bounds.”

If the tool cuts off and **assumes the loop ends at the eighth iteration**, it can even generate unreal paths; such a result is not necessarily a sound under-approximation. The tool needs to record **truncated/partial** status, or apply an abstract model with its own guarantees.

### 7.2. Bug Witness

A report containing:

~~~text
input: data.length = 3, target = 9
trace: index = 0 -> 1 -> ... -> 9
failure: ArrayIndexOutOfBoundsException at data[9]
~~~

along with a reproducible test is proof that a defect exists. Even without checking any other inputs, **one valid witness** suffices to prove there is at least one buggy path.

## 8. Soundness, Completeness, and Quantifiers

The terms **soundness** and **completeness** are sometimes used from different perspectives in verification literature and bug-finding tools. The least ambiguous phrasing states **which set covers which set**, **which property is considered**, and **which conclusion is guaranteed**.

### 8.1. Guarantee Against Dropping Buggy Paths

To prove **absence of behaviors in `Bad`**, an analysis that is sound via over-approximation must not discard any real behavior that could violate the property. If the modeled set does not touch `Bad`, neither does the real set.

The tool may raise extra warnings due to spurious paths; hence “sound for proving safety” **does not mean every finding is true**.

### 8.2. Witness Guarantee

A bug finder might only warn when it constructs a concrete input leading to a defect. Every finding has strong evidence, yet other paths **might not have been checked**.

Such a tool helps **find real bugs** yet may not guarantee finding all bugs; one cannot reason backward from “no findings” to “no bugs.”

### 8.3. May-Analysis and Must-Analysis Are Not Over and Under

- **May-analysis** answers: “Can this **possibly** happen?”, typically joining possibility sets at branch merges.
- **Must-analysis** answers: “Does this hold on **every** path?”, typically intersecting information at merges in certain domains.

May/must describes the **quantifier** of the property; over/under describes the **relationship between model and concrete behavior**. A must-analysis using intersection **is not automatically** a method that checks only a subset of execution traces.

## 9. Abstract Interpretation and Over-Approximation

*Abstract interpretation* uses an **abstract domain** in place of concrete state sets, usually with two mappings:

~~~text
α: P(C) -> A        abstraction from concrete state sets
γ: A -> P(C)        concretization of an abstract value
~~~

For a state set `S`, the basic coverage condition:

~~~text
S ⊆ γ(α(S))
~~~

states that abstraction may add states without dropping states in `S`.

### 9.1. Interval Domain and Sign Domain

For `S={-5,5}`:

~~~text
Interval domain:  α(S) = [-5,5]    (includes 0)
Sign domain:      α(S) = {NEG,POS} (excludes 0)
~~~

Intervals represent magnitude, whereas signs can preserve the “non-zero” property for this discrete set. The **suitable domain** depends on the query being checked; no single domain is always the most precise for every property.

### 9.2. Soundness of Transfer Functions

An initially sound abstraction can still be broken if transfer functions mis-model Java instructions:

~~~java
int x = Integer.MAX_VALUE;
int y = x + 1; // Integer.MIN_VALUE
~~~

If an analyzer assumes `POS + POS` definitely produces `POS` without accounting for 32-bit overflow, it has dropped the true negative sign of `y`. The result no longer covers Java behavior.

Similarly, one must properly model:

- Exceptions at division, array access, and dereferences.
- CFG edges for `break`, `continue`, `return`, `throw`, and `finally`.
- Heap reads/writes through aliases, arrays, and fields.
- Interprocedural calls, dynamic dispatch, libraries lacking bytecode, or JNI.
- Concurrency, if the property depends on scheduling across multiple threads.

### 9.3. Join and Widening

At a CFG join point, a **may-analysis** typically uses `join` to retain information from all feasible paths. For loops, algorithms compute a fixed point and may use **widening** to accelerate convergence.

Widening typically **expands** value intervals and can introduce states that do not occur, causing false positives. Yet when designed properly, widening still preserves **sound coverage**.

**Convergence does not mean safety:** a solver can stabilize at an overly broad or semantically wrong result. Proving a property requires both a **correct model** and **valid inference rules**.

## 10. Testing, Fuzzing, and Symbolic Execution as Behavior Search

Actual test execution chooses an input set and observes executed traces. Fuzzing continuously generates new inputs to explore new branches. Concolic execution combines concrete runs with symbolic constraints.

If all recorded traces are valid, the explored set may grow:

~~~text
U0 ⊆ U1 ⊆ U2 ⊆ ... ⊆ B(P)
~~~

Yet there is no guarantee that within a finite budget, `U(P)` will equal `B(P)`.

### 10.1. Coverage Metrics Are Not Proofs of Absence of Bugs

Even **100% line coverage** does not prove we have examined:

- Every branch combination along the same execution path.
- Every boundary value, overflow, and special input.
- Every loop count, data size, and heap state.
- Every dynamic call, exception, or thread interleaving.
- Every difference between test and production configurations.

Coverage numbers indicate **what fraction was observed under a metric**, not a complete verification of the behavior set.

### 10.2. SAT, UNSAT, and UNKNOWN

In symbolic execution, the path condition `PC` constrains inputs needed to reach the target point:

~~~text
SAT(PC)     : an input model exists satisfying the formula
UNSAT(PC)   : no input satisfies the modeled formula
UNKNOWN     : solver could not decide under the conditions/budget
~~~

`UNSAT` can **prune infeasible paths** if the formula is accurate. `UNKNOWN` or timeout **must not be treated as UNSAT**; doing so risks wrongly pruning buggy paths.

## 11. A Model Might Belong to Neither Category

Not every tool guarantees `B(P) ⊆ A(P)` or `A(P) ⊆ B(P)`.

Example:

~~~text
Real behavior:     B = {trace-1, trace-2}
Modeled behavior:  A = {trace-1, trace-fake}
~~~

`A` **adds** a spurious path while also **missing** a real path. It is neither a sound over-approximation nor a sound under-approximation with respect to the entire behavior set.

This situation can occur when a tool:

- Merges distinct states and creates spurious combinations.
- Simultaneously omits an interface implementation.
- Ignores an exceptional edge in Java.
- Mis-models side effects of an opaque library.
- Uses an arithmetic assumption unsuitable for Java.

**Do not label a result “sound” merely because the analyzer uses a CFG, lattice, SMT, or runs to a fixed point.** Guarantees require a relationship to **real semantics** established through clear proofs and assumptions.

## 12. Java Analysis Across Libraries and Call Graphs

Consider:

~~~java
interface ExternalFormatter {
    String normalize(String input);
}

static void run(
        java.sql.Statement statement,
        ExternalFormatter formatter,
        String userName) throws java.sql.SQLException {

    String normalized = formatter.normalize(userName);
    String sql = "SELECT id FROM users WHERE name = '" + normalized + "'";

    try (java.sql.ResultSet rows = statement.executeQuery(sql)) {
        while (rows.next()) {
            // Read results.
        }
    }
}
~~~

Suppose `userName` is untrusted data from an HTTP request. Without the implementation of `normalize`, an analyzer aiming **not to miss taint paths** usually must keep the possibility that the return value still depends on the input.

Assuming a method named `normalize` is a **safe SQL sanitizer** without evidence risks creating a **false negative**. Conversely, if the library actually returns a safe constant string, the conservative “output may be tainted” model can cause a **false positive**.

### 12.1. A Signature Is Not Enough to Know Behavior

A Java method returning `String` can still:

- Return `null`.
- Throw an exception.
- Read or write the heap, mutating static state.
- Invoke callbacks or perform I/O.
- Return a string dependent on input data.

Lacking `.java` source files does not mean a library cannot be analyzed: `.class` JARs still contain bytecode. However, reflection, JNI, proxies, dependency injection, or remote services can leave the analyzer missing real behaviors.

A conservative model must preserve effects relevant to the **property being checked**, rather than merely marking the return as `UNKNOWN` while silently ignoring the heap and exceptions.

### 12.2. Fixing the SQL Path with an Appropriate Contract

~~~java
static void runSafely(
        java.sql.Connection connection,
        ExternalFormatter formatter,
        String userName) throws java.sql.SQLException {

    String normalized = formatter.normalize(userName);
    String sql = "SELECT id FROM users WHERE name = ?";

    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, normalized);

        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                // Read results.
            }
        }
    }
}
~~~

`PreparedStatement` parameterizes **values** and does not concatenate `normalized` directly into SQL syntax. This resolves the illustrated danger point but does not by itself prove the entire application is safe regarding authorization or sensitive data.

## 13. False Positives and False Negatives: Causes and Verification

| Situation | Symptom | How to Check |
| --- | --- | --- |
| Lost correlation between `x` and `y` at join | **False positive** may arise from spurious path | Inspect branches, path conditions, related values |
| Interval/widening yields overly wide bounds | **False positive** due to extra values | Cross-check guards, invariants, and real bounds |
| Unroll/call depth limit | **False negative** may occur if buggy path is skipped | Check truncated status, expand bounds, or use invariants |
| Unresolved call target | Real data/exceptions may be missed | Check classpath, reflection, implementations |
| Blindly marking opaque function as sanitizer | Real taint path may be hidden | Verify contract and sink context |
| Mis-modeled Java integer overflow | Can create spurious paths and drop real ones | Cross-check 32/64-bit bit-vectors and boundary tests |
| Job skipped/timed out or warnings filtered | “0 findings” does not reflect full scan | Check logs, rule profile, baseline, and status |

### 13.1. What Does a Real Warning Need?

A “possible null dereference” finding can be valid as a **risk needing review** even without a witness. To assert a **concrete bug**, one needs additional evidence of a feasible path, data contract, or reproducible test.

Do not apply the rule “if no failing test is found yet, the warning is definitely wrong”; conversely, do not treat a may-analysis warning as proof that all inputs fail.

### 13.2. What Does a Zero-Finding Run Need?

To state a high level of assurance, specify:

1. Which rules were enabled and how `Bad` is defined.
2. Whether the model covers all relevant paths.
3. Whether source/bytecode, dependencies, and classpath are complete.
4. Whether there were timeouts, suppressions, baselines, or unexplored paths.
5. Whether assumptions about Java, runtime, and concurrency match the system.

If those are unknown, the appropriate phrasing is **“no issues detected within this analysis's scope and configuration,”** not **“proven free of defects.”**

## 14. Reading IDE, Build, and CI Reports

Two illustrative reports:

~~~text
Report A:
Rule: possible-division-by-zero
Method: safeDivision
Abstract denominator: {0,1,2}
Path feasibility: not established
Status: completed
~~~

~~~text
Report B:
Rule: array-index-out-of-bounds
Witness: data.length = 3, target = 9
Trace: index = 0 -> ... -> 9 -> data[9]
Other paths: truncated by budget
Status: partial
~~~

**Report A** is a warning based on **possible** values in the model. The zero-denominator path may be spurious; variable correlation and path feasibility must be checked.

**Report B** can provide a real bug if the witness reproduces, even though many other paths **have not been analyzed**. Unexamined paths do not invalidate a **confirmed witness**, yet they forbid concluding **all bugs are covered**.

### 14.1. Analysis Status Must Be Stated Accurately

| Status | Appropriate Phrasing |
| --- | --- |
| Completed, sound for defined rule and scope, `Bad` not found | No violation of **that property** under guaranteed assumptions |
| Completed, but rule only matches a subset of patterns/paths | No defects detected within rule capabilities and configuration |
| Partial/truncated/timeout | Incomplete; cannot infer absence of defects |
| Reproducible witness present | At least one real defect under the reproduced conditions |
| Violating path in over-approximation | Potential risk; verify whether the path is feasible |
| Dependency/call target lacks suitable model | Guarantees may exclude behavior outside the model |

In Maven/Gradle/CI, a `PASS` job is merely the state of **meeting configured gating conditions**. If the scanner was skipped or scanned only part of the code, `PASS` does not turn the report into a formal proof.

## 15. Combined Example: Array Guard and Scope-Accurate Conclusion

~~~java
static int readChecked(int[] values, int index) {
    if (values == null) {
        throw new IllegalArgumentException("values");
    }
    if (index < 0 || index >= values.length) {
        return -1;
    }
    return values[index];
}
~~~

Property to prove: **no null dereference or out-of-bounds access at expression `values[index]`**, given control reaches that expression.

A CFG analysis with condition filtering can deduce:

~~~text
values != null
0 <= index < values.length
~~~

If semantics are modeled accurately, this is a **safety proof at that exact statement** for the two checked errors.

Tests like `readChecked(new int[]{4,5}, 1)` confirm only **one path**. They do not by themselves prove all inputs are safe.

Testing `readChecked(null, 0)` throws `IllegalArgumentException` **by design**; it is not a null dereference at the checked expression. Testing `readChecked(new int[]{4,5}, 9)` returns `-1`; a trace where an analyzer thinks `values[9]` was accessed is a spurious path resulting from ignoring guard conditions.

This example emphasizes: **pinpoint defects by specific location and property**, without lumping every exception or every warning into the same issue.

## 16. Practice Exercises

### Exercise A — Checking Inclusion

Given:

~~~text
B = {a, b}
O = {a, b, c}
U = {a}
~~~

**Question:** Which set is over, and which is under? If `Bad={c}`, what is deduced? If `Bad={b}`, does under see the bug?

**Answer:** `B⊆O` so `O` is over; `U⊆B` so `U` is under. For `Bad={c}`, `O` raises an alarm while `B` has no buggy behavior: this is a false positive. For `Bad={b}`, the real buggy behavior is missed by `U`, so `U∩Bad={}` even though `B∩Bad≠{}`.

### Exercise B — Which Conclusion Is Valid?

An analyzer guarantees `B(P)⊆O(P)` for integer division by 0, and `O(P)∩Bad={}`.

**Answer:** One can conclude there is no integer division-by-0 path **within the verified scope and assumptions**. One cannot deduce the application has no SQL injection, deadlocks, or other defect types.

### Exercise C — Lost Correlation

~~~java
static int result(boolean flag) {
    int a = flag ? 2 : 0;
    int b = flag ? 0 : 2;
    return 10 / (a + b);
}
~~~

**Question:** What is the real denominator? What might an analyzer storing `a,b∈{0,2}` separately report?

**Answer:** `a+b=2` on every path, so it returns `5`. The Cartesian product of the two independent sets produces sums `{0,2,4}`, including a spurious `0`, which can raise a false division-by-0 warning.

### Exercise D — Test Results and Unexplored Paths

~~~java
static int risky(boolean enabled) {
    return 10 / (enabled ? 2 : 0);
}
~~~

**Question:** Does a passing test for `risky(true)` prove the method is safe?

**Answer:** No. `risky(false)` throws `ArithmeticException`. A tested path is a subset of real behaviors; finding no error on that path does not eliminate other paths.

### Exercise E — Java Integer Trap

~~~java
static boolean unexpected(int x) {
    return x > 0 && x + 1 < 0;
}
~~~

**Question:** Is there a value of `x` making the method return `true`? How does an unbounded integer model affect this?

**Answer:** `x = Integer.MAX_VALUE` causes `x+1` to overflow to `Integer.MIN_VALUE`, returning `true`. An unbounded mathematical model would eliminate this path, creating an **under-approximation of real behavior** if used to reason about the sign of Java `int`.

### Exercise F — Incomplete Report

~~~text
Warnings displayed: 0
Files analyzed: 73/100
4 methods: solver timeout
External plugin methods: unresolved
~~~

**Question:** Can the entire application be declared proven safe?

**Answer:** No. One must state the result is **incomplete**, inspect the 27 unscanned files, the timed-out methods, and the plugin models; then re-analyze. Even when completed, conclusions must still be tied to defined rules and scope.

### Exercise G — Credible Witness

A symbolic executor finds an input causing integer division to throw `ArithmeticException`, and a Java test reproduces it at the exact same statement. The tool has not explored all other paths.

**Question:** Can we claim a bug was found? Can we claim all bugs were found?

**Answer:** We can state **a bug exists** on the verified input. We cannot say all bugs were found; unexamined paths may still contain other issues.

### Exercise H — Choosing a Strategy for CI

The goal is both to screen nullness risks across multiple modules and to provide concrete evidence for developers to fix bugs.

**Suggestion:** Use conservative nullness analysis to cover paths that could cause null dereferences, then use path feasibility, tests, or symbolic execution to verify important findings. When no witness is found, **do not automatically mark the warning as false**; when budget runs out, explicitly record the unexplored portion.

## 17. Key Takeaways

- **Over-approximation:** `B(P)⊆O(P)`, may add spurious behaviors without dropping real behaviors in the guaranteed scope; `O∩Bad={}` can prove absence of bugs for that property.
- **Under-approximation:** `U(P)⊆B(P)`, contains confirmed real behaviors; `U∩Bad≠{}` can prove a bug exists, while `U∩Bad={}` does not prove bug absence.
- **False positives** typically arise when the model set is too wide; **false negatives** typically arise from missed real paths, uncovered rules, or wrong models.
- Not every analysis output is a **sound** over- or under-approximation: a model can simultaneously add spurious paths and drop real ones.
- **Soundness depends on properties and assumptions**, including Java `int` semantics, CFG, call graph, aliasing/heap, exceptions, libraries, environment, and concurrency.
- When reading **IDE, build, and CI** reports, distinguish risks from witnesses, completed results from timeouts, and “0 warnings” from a clearly scoped proof.
