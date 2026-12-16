# Distinguishing Genuinely Feasible Counterexamples from Approximation-Induced Paths

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **syntactic CFG paths**, **abstract-model paths**, **feasible execution paths**, and **concrete counterexamples**.
- Write **path conditions** (*PC*) combined with **error conditions** for a Java snippet and assess when constraints are satisfiable.
- Explain why a **SAT** result on an approximate model does not guarantee a corresponding Java execution; distinguish **UNSAT**, **UNKNOWN**, and runtime test outcomes.
- Recognize **spurious paths** caused by branch merging, lost variable correlation, numeric interval approximation, heap/aliasing, call graphs, or library summaries.
- Validate a warning using **concrete inputs**, objects/heap, call ordering, configuration, JDK, and Java/JUnit 5 tests.
- Understand the role of **counterexample-guided abstraction refinement (CEGAR)**: using spurious paths to refine the model rather than rushing to edit valid code.
- Properly classify **confirmed defects**, **possible risks**, **false positives**, **false negatives**, and **insufficient evidence** when reading IDE/build/CI reports.

This lesson belongs to the **Reading and Verifying Results** chapter in the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module introduces static analysis principles for Java source and bytecode: CFG, data flow, abstract interpretation, bug and security detection rules, reading warnings/false positives, and integrating tools into IDEs, builds, and CI. When reading a finding, the goal is not merely knowing **which line is flagged**, but distinguishing **what the tool proved** from **what the model merely considers possible**.

> **Key message:** A path drawn on a graph or accepted by a solver under an **incomplete model** is not necessarily an execution path of the Java program. To qualify as a **genuine counterexample**, it must simultaneously satisfy the **path condition, Java semantics, and error condition** within the defined input/environment scope.

## 1. Four Concepts to Separate Before Reading a Warning

| Concept | Explanation | Sufficient to Conclude a Runtime Bug? |
|---|---|---|
| **CFG path** (*control-flow path*) | A sequence of edges in the control-flow graph, e.g., passing an `if` branch to a division | **No**: edge conditions may contradict one another |
| **Path in abstract model** | A sequence of states/branches considered “possible” by the analysis domain | **No**: abstract states may encompass unreachable states |
| **Feasible execution path** | Valid inputs and environment exist causing the program to actually execute that sequence of operations | **Not yet** if the path does not perform forbidden behavior |
| **Concrete counterexample** | A feasible execution that actually **violates the checked property** | **Yes**, for the defined property and scope |

Reading “counterexample found” in tool logs requires checking the **type of counterexample**: some tools emit an **abstract counterexample** or *candidate trace*, some emit a verified concrete input, and others merely display a heuristic explanation path.

### Example Distinguishing Reachable Path from Error Path

```java
static int divide(int n) {
    if (n >= 0) {
        return 20 / (n + 1);
    }
    return -1;
}
```

The path through branch `n >= 0` is **feasible** with `n = 0`. Yet that does not mean the division fails: along this branch, `n+1 >= 1` and cannot equal 0 for Java `int` values from 0 to `Integer.MAX_VALUE`? **An edge case must be checked:** at `n = Integer.MAX_VALUE`, `n+1` overflows to `Integer.MIN_VALUE`, which is still **non-zero**. Thus the division never has a zero denominator in this branch. This conclusion considers only **divide-by-zero**; overflow, quotient accuracy, or business requirements may be evaluated differently.

A path that **can run** without **violating `Q`** is not a counterexample to `Q`.

## 2. Formal Framework: Concrete Behaviors and Over-Approximation

Let `P` be the program, `I` the set of allowed inputs, and `M` the environment and execution semantics under consideration. Define:

\[
T = \mathrm{Traces}(P,I,M)
\]

as the set of concrete execution traces. A static analyzer may compute an abstract trace set `T^\#` together with a concretization map `\gamma` such that:

\[
T \subseteq \gamma(T^\#).
\]

This relation expresses **sound over-approximation** within the model's scope: all real traces are covered, yet `\gamma(T^\#)` may contain traces that **cannot occur**.

Let `Bad` be the set of traces violating property `Q`:

\[
T \cap Bad \ne \varnothing
\quad\Longleftrightarrow\quad
\text{there exists a genuine counterexample for }Q.
\]

Two cases carry different meanings:

1. If `\gamma(T^\#)\cap Bad=\varnothing`, we are justified in concluding `T\cap Bad=\varnothing` **provided the model covers all relevant behaviors**.
2. If `\gamma(T^\#)\cap Bad\ne\varnothing`, we only know **the abstract model has not ruled out a violation**. There may be a real bug, or approximation may have introduced spurious paths.

Diagram:

```text
             Traces in the abstract model
       +-------------------------------------------+
       |                                           |
       |     +-----------------------------+       |
       |     | Executable Java traces      |       |
       |     | (concrete traces)           |       |
       |     +-----------------------------+       |
       |                    x                      |
       |         spurious path reaching Bad        |
       +-------------------------------------------+

x belongs to the abstract set but not concrete traces:
  the warning may be a false positive.
```

**Distinguish:** *soundness of a SAFE proof* vs. *soundness of a BUG claim*. Over-approximation helps prove **absence of bugs** when the abstract set avoids `Bad`, yet **does not prove a bug exists** solely from a non-empty intersection.

## 3. First Example: CFG Path Exists, Yet Conditions Contradict

```java
final class ImpossibleBranch {
    static int calculate(int x) {
        if (x > 10) {
            if (x < 0) {
                int divisor = 0;
                return 100 / divisor;
            }
        }
        return 1;
    }
}
```

On the CFG, one can trace the edge sequence:

```text
         Entry
           |
        x > 10 ?
         /    \
       yes    no
        |
      x < 0 ?
      /   \
    yes   no
     |
  100 / 0
```

However, the path to the division requires:

\[
PC = (x>10)\land(x<0).
\]

No Java `int` satisfies both conditions simultaneously. Hence:

\[
PC = \mathrm{UNSAT}.
\]

**Conclusion:** In the given code, the division-by-zero branch is unreachable from normal calls through parameter `x` alone. A “**possible runtime division by zero**” warning at that division based solely on the `/ divisor` syntax without checking feasibility is a **false positive for reachability of the error at this site**.

However, a different rule meaning **“dead code containing division by constant 0”** might still validly report a **syntactic pattern**. Judging false positives must depend on the **rule definition**, not solely on the code text.

### Lessons Learned

- A CFG path is a **control possibility skeleton**, not a real execution.
- Branch conditions must be **conjoined**, not inspected individually in isolation.
- A path with an **UNSAT** condition must be eliminated from counterexample candidates **under the constraint model used**.

## 4. Spurious Path from Lost Correlation Between Two Variables

This example is subtler: each variable's value range looks plausible, yet **the two variables are not independent**.

```java
final class CorrelatedValues {
    static int alwaysTen(boolean flag) {
        int x = flag ? 0 : 1;
        int y = flag ? 1 : 0;
        return 10 / (x + y);
    }
}
```

Checking all inputs:

| `flag` | `x` | `y` | `x+y` | Result |
|---|---:|---:|---:|---|
| `true` | 0 | 1 | 1 | 10 |
| `false` | 1 | 0 | 1 | 10 |

Every valid execution of the method **has `x+y=1`**, so division by zero cannot happen.

Yet an **interval** analyzer merging the branches might record:

```text
x in [0, 1]
y in [0, 1]
x + y in [0, 2]
0 belongs to [0,2] -> possible division by zero
```

Per-variable interval domains lost the invariant:

\[
x+y=1.
\]

It treats **`x=0, y=0`** as a candidate. That case **cannot arise from any single value of `flag`**.

### How Does the Spurious Warning Form?

```text
                 flag?
                 /   \
              true   false
               |       |
          (x=0,y=1) (x=1,y=0)
               \       /
                join
                 |
           x=[0,1], y=[0,1]
                 |
           candidate x=0,y=0
                 |
              10 / 0

candidate lost the constraint "x and y are complementary".
```

This is a **false positive caused by lost relational information**. Neither the solver nor Java was “wrong”; state approximation introduced incompatible value pairs.

### How to Avoid or Refine

- Keep states of the two branches separate (*path-sensitive/disjunctive analysis*).
- Use a relational domain expressive enough to represent `x+y=1`.
- Query the solver with the original assignments **instead of only post-join intervals**.
- If needed, apply CEGAR to rule out candidate `(0,0)` and retain predicates separating the branches.

No strategy is free: tracking too many separate states can trigger **state explosion** on large programs.

## 5. A Real Counterexample with Almost Identical Structure

Changing just one assignment:

```java
final class ActualDivisionBug {
    static int divide(boolean flag) {
        int x = flag ? 0 : 1;
        int y = flag ? 0 : 1;
        return 10 / (x + y);
    }
}
```

When `flag = true`:

```text
x = 0
y = 0
denominator = 0
10 / 0 -> java.lang.ArithmeticException: / by zero
```

Path condition:

\[
PC=(flag=true),
\]

error condition:

\[
Error=(x+y=0).
\]

With `x=y=0` along `flag=true`:

\[
PC\land Error
\]

has a concrete solution. This is a **genuinely feasible counterexample** because we have input **`flag=true`**, a valid Java execution sequence, and the exact exception type.

**Key point:** The difference between Sections 4 and 5 **does not lie on the division line**. It lies in the **data correlation established in earlier branches**. Reading only the flagged line will never suffice for classification.

## 6. SAT, UNSAT, and UNKNOWN: What Does the Solver Confirm?

An analyzer using symbolic execution or SMT may solve for:

\[
PC \land Error \land Constraints_{\mathrm{environment}}.
\]

Three common outcomes:

| Outcome | Exact Meaning | What Must **Not** Be Automatically Inferred |
|---|---|---|
| **SAT** | An assignment satisfies the **encoded constraint system** | Does not guarantee a JVM execution path if constraints omitted semantics |
| **UNSAT** | No assignment satisfies the **encoded constraint system** | Does not prove all other paths in the entire program are safe |
| **UNKNOWN** | Solver proved neither SAT nor UNSAT within run bounds | Does not mean “no bug” or “has bug” |

### SMT-LIB Example with Correlated Variables

Modeling `alwaysTen` from Section 4 in integer logic:

```smt
(set-logic QF_LIA)
(declare-const flag Bool)
(declare-const x Int)
(declare-const y Int)

(assert (= x (ite flag 0 1)))
(assert (= y (ite flag 1 0)))
(assert (= (+ x y) 0))
(check-sat)
```

The logical result is **`unsat`**, because both values of `flag` force `x+y=1`. For this example, values are only 0 and 1 so **no overflow occurs**; the `Int` model sufficiently captures the relevant arithmetic.

If we drop the correlation with `flag`, keeping only:

```smt
(set-logic QF_LIA)
(declare-const x Int)
(declare-const y Int)
(assert (and (<= 0 x) (<= x 1)))
(assert (and (<= 0 y) (<= y 1)))
(assert (= (+ x y) 0))
(check-sat)
(get-model)
```

Then the system returns **`sat`** with `x=0, y=0`. The solver is **not wrong**: the solution fits the model **that lost correlation**. Still, one cannot take that output and conclude `alwaysTen(true)` or `alwaysTen(false)` will divide by zero.

### A Trap in Saying “The Solver Found a Counterexample”

Ask:

1. Are these constraints from **concrete semantics** or an **abstract state**?
2. Are variables constrained consistently with a **single execution**?
3. Are assignments, branches, function calls, exceptions, and heap modeled accurately?
4. Did the solver return an **input loadable into Java** or merely an internal valuation?
5. Can the same failure be reproduced with the exact artifact/classpath?

SAT is **logical proof about the submitted formula**, not automatic certification that the formula faithfully reflects the program.

## 7. Checking Java Semantics Before Dismissing or Confirming a Path

A case deemed infeasible in **mathematical integers** can actually be feasible in **Java `int`** due to overflow:

```java
final class OverflowWitness {
    static int calculate(int x) {
        if (x + 1 < x) {
            int divisor = 0;
            return 10 / divisor;
        }
        return 1;
    }
}
```

With `x = Integer.MAX_VALUE`:

```text
x                    =  2147483647
x + 1 (Java int)     = -2147483648
x + 1 < x            = true
divisor              = 0
result               = ArithmeticException
```

If a model uses `\mathbb{Z}` without overflow, `x+1<x` is unsatisfiable. Yet Java `int` uses 32-bit integers with wraparound for standard addition, so the branch is **feasible**.

### Semantic Details That Easily Skew Conclusions

| Component | Common Mistake | Consequence |
|---|---|---|
| `int`/`long` | Using unbounded integers instead of overflowing bit-vectors | Wrongly pruning paths or inventing spurious ones |
| Unboxing | Assuming `Integer` is always a valid `int` | Missing NPE on unboxing `null` |
| `float`/`double` | Using mathematical reals ignoring NaN, infinity, `-0.0` | Non-equivalent comparisons/branches |
| `&&`/`||` | Forgetting short-circuiting | Simulating unexecuted calls/exceptions |
| Evaluation order | Assuming assignments/calls can reorder freely | Constructing spurious traces |
| Arrays | Ignoring `a==null`, `a.length`, or bounds | False or missed NPE/array-bounds warnings |
| Exceptions and `finally` | Following normal return paths only | Missing cleanup or exception paths |
| Heap/alias | Failing to recognize two references point to one object | Wrong field state after updates |
| Dispatch | Picking the wrong runtime override | Following the wrong method summary |
| Concurrent access | Assuming no other thread interleaves | Missing real schedules when races exist |

**Rule:** When querying SAT/UNSAT to verify Java, ensure the solver handles the **required theories and operators**. Never use a proof in an unbounded `Int` model to claim safety for a program susceptible to `int` overflow without checking that boundary.

## 8. Paths Require Input Conditions, Call Paths, and Heap State

At a dangerous branch, it is not only the local `if` condition that matters. A complete path condition must include **conditions leading to the entry point and relevant state**.

### Case with Input Validation

```java
static int firstLength(String[] words) {
    if (words == null || words.length == 0) {
        return 0;
    }
    return words[0].length();
}
```

The first check guarantees `words != null` and `words.length > 0` on the path to `words[0]`. Thus there is **no NPE from `words` itself being null** and no out-of-bounds error at index 0 along that path.

However, `words[0]` **can still be null**:

```java
firstLength(new String[] {null});
```

reaches `words[0].length()` and throws `NullPointerException`. If a rule reports NPE **on the array element**, that warning is valid. If a rule states **“`words` may be null at `words[0]`”**, that reason is inaccurate for this path.

A good finding must distinguish **which object is the potentially null receiver**: the `words` array or the `words[0]` element.

### Call Path from Caller Can Narrow the Input Set

```java
static int safeCaller() {
    return firstLength(new String[] {"ready"});
}
```

The path from `safeCaller` to `firstLength` does not have that NPE. Yet `firstLength` itself, when invoked from **another caller**, can encounter a null element.

Two different questions:

1. “Can **any caller** pass an array containing a null element to `firstLength`?”
2. “Can the **specific call inside `safeCaller`** fail?”

When classifying false positives, know the **scope the tool is checking**: all method inputs, known callers, or a single call-chain path.

## 9. Heap and Aliasing: Two Names Do Not Mean Two Objects

A counterexample for a dereference or resource may depend on **object identity**.

```java
final class Box {
    String text;

    Box(String text) {
        this.text = text;
    }
}

final class AliasExamples {
    static int realNpe() {
        Box a = new Box("ok");
        Box b = a;
        a.text = null;
        return b.text.length(); // Real NPE.
    }

    static int noNpe() {
        Box a = new Box("ok");
        Box b = new Box("safe");
        a.text = null;
        return b.text.length(); // 4.
    }
}
```

In `realNpe`, `a` and `b` **must-alias** on the path in question: writing `a.text` mutates the object read via `b`. In `noNpe`, two `new` allocations create two distinct objects: writing to `a` does not affect `b`.

If the tool:

- **Misses the real alias** in `realNpe`, it can miss the NPE (*false negative*).
- **Merges too many distinct objects** in `noNpe`, it can report an impossible NPE (*false positive*).

### Allocation-Site Abstraction Can Create More Subtle Spurious Paths

```java
static Box make() {
    return new Box("ready");
}

static int independentInstances() {
    Box left = make();
    Box right = make();
    left.text = null;
    return right.text.length(); // 5.
}
```

Two calls to `make()` allocate two distinct runtime objects, yet both share one `new` site in source code. An allocation-site model might represent both with **one abstract object** and deduce `right.text=MAYBE_NULL`.

An “abstract witness” such as:

```text
left -> H_make
right -> H_make
left.text = null
right.text = null
```

is not evidence that **`left==right` at runtime**. Distinguish **same abstract heap node** from **same real Java object**.

**Note:** Whether a false positive occurs depends on how the analysis handles summary objects, context sensitivity, and strong/weak updates. This example does not claim every allocation-site analyzer warns falsely.

## 10. Interprocedural Analysis and Dynamic Dispatch Can Create Spurious Call Paths

Consider an interface:

```java
interface Cleaner {
    String clean(String input);
}

final class NullReturningCleaner implements Cleaner {
    @Override
    public String clean(String input) {
        return null;
    }
}

final class AlwaysSafeCleaner implements Cleaner {
    @Override
    public String clean(String input) {
        return input == null ? "" : input.strip();
    }
}

final class Renderer {
    static int size(Cleaner cleaner, String raw) {
        return cleaner.clean(raw).length();
    }
}
```

If runtime receives `new NullReturningCleaner()`, calling `size` throws NPE. If `cleaner` is definitely `new AlwaysSafeCleaner()`, the result of `clean` is non-null for every `String` input in the example.

A call graph may look like:

```text
            Renderer.size()
                   |
             cleaner.clean()
                 /      \
                v        v
      NullReturning   AlwaysSafe
         .clean()       .clean()
             |             |
          NULL          NON_NULL
```

### When Is the Path to `NullReturningCleaner` Spurious?

Suppose we are checking **a closed application** where every `Cleaner` instantiation uses `AlwaysSafeCleaner` and no other injection/plugin/reflective loading exists. If an analyzer includes every implementation on the classpath solely due to **overly broad CHA** without checking which objects are actually instantiated, it may construct a runtime path impossible **within that closed scope**.

Yet if we are checking **a public library** accepting `Cleaner` from external callers, we cannot arbitrarily exclude `NullReturningCleaner` or other implementations from the input set. The same warning may be judged differently under **different entry-point sets and open-world/closed-world models**.

### Summaries Can Also Mismatch Versions

A method summary might state “`clean` is always non-null” based on an older dependency version. If runtime uses a version that returns null, the tool may **miss a real error path**. Conversely, an overly conservative summary can introduce infeasible null paths. Verification requires checking the **actual classpath, JAR version, and method semantics** analyzed.

## 11. Environmental Conditions: SAT in Model Yet Unreachable in Production?

A path condition may depend on **feature flags, profiles, resources, privileges, DB data, or deployment versions**:

```java
final class FeatureGate {
    static int maybeCrash(boolean featureEnabled, int count) {
        if (!featureEnabled) {
            return 0;
        }
        return 100 / count;
    }
}
```

The division-by-zero path requires:

\[
PC=(featureEnabled=true)\land(count=0).
\]

If the application **allows enabling the feature** under a valid configuration, this path is dangerous. If verifying **one specific deployment** with reliable evidence that the flag is **always false** across its entire scope/lifetime, that path is infeasible **in that deployment**.

Do not mark false positive merely because:

- Local default is `false`, yet production can override it.
- Current tests do not enter the branch.
- An earlier environment had not turned the feature on.
- The scanner lacked access to runtime config.

### Distinguishing Code-Level vs. Deployment-Level Properties

| Property Asked | Potentially True Conclusion |
|---|---|
| “Does the method have any valid input causing division by zero?” | **Yes**, `featureEnabled=true, count=0` |
| “Can deployment K execute this path?” | Needs config evidence for K and flag mutability |
| “Has it failed in production?” | Needs logs/traces/reproduction; static analysis usually shows capability |

In security rules, a **source-to-sink taint path** can still be a rule violation even if a firewall lowers exploitability. Separate **finding validity by definition** from **deployment impact**.

## 12. Concurrency: A “Line-Order” Trace Is Not Enough

In multithreaded code, a bug may appear only under a specific **interleaving schedule**.

```java
final class SharedLabel {
    volatile String text = "ready";

    int lengthIfPresent() {
        if (text != null) {
            return text.length();
        }
        return 0;
    }

    void clear() {
        text = null;
    }
}
```

The two reads of `text` inside `lengthIfPresent()` are **two distinct volatile reads**. One feasible schedule:

```text
Thread A                        Thread B
if (text != null) -> true
                                text = null
return text.length()
       |
       +--> re-reads null -> NullPointerException
```

This bug **can occur** if the same object is accessed from two threads as described. If an analyzer assumes single-threaded execution, it can miss the error path. Conversely, if the object is **provably thread-confined**, injecting another writer thread creates a **spurious path**.

One fix for the `String` case is reading once:

```java
int lengthIfPresent() {
    String snapshot = text;
    return snapshot == null ? 0 : snapshot.length();
}
```

This resolves the **check-then-re-read bug on a `String` reference field**. It does not automatically fix races on **contents of mutable objects**, multi-step invariants, or other synchronization issues.

**Verifying multithreaded schedules** requires knowing object identity, thread entry points, and **happens-before** relations; a tool drawing two actions on one timeline does not prove a scheduler can interleave them that way.

## 13. CEGAR: When Spurious Counterexamples Improve the Model

**Counterexample-Guided Abstraction Refinement (CEGAR)** is an iterative loop distinguishing real error paths from spurious paths of an abstract model.

```text
         Build initial abstraction
                    |
                    v
           Analyze property Q
                    |
          +---------+----------+
          |                    |
   No abstract bad       Abstract error path found
          |                    |
          v                    v
  SAFE under sound       Check feasibility
    abstraction                 |
                       +--------+--------+
                       |                 |
                   Feasible          Infeasible
                       |                 |
                       v                 v
              Report real bug     Analysis lost info
                                         |
                                         v
                                 Refine abstraction
                                         |
                                         +--> Repeat
```

### A Concrete Iteration on `alwaysTen`

1. **Initial abstraction:** `x∈[0,1], y∈[0,1]`.
2. **Error candidate:** solver finds `x=0,y=0` making `x+y=0`.
3. **Feasibility check:** restore assignment correlation with `flag`; constraint system becomes **UNSAT**.
4. **Cause diagnosis:** the join forgot that the two variables satisfy `x+y=1`.
5. **Refinement:** retain relevant predicates, or keep `flag=true` and `flag=false` states separate.
6. **Re-analyze:** no remaining division-by-zero candidate in `alwaysTen`.

Depending on the algorithm, refinement may use **predicate abstraction**, **interpolants**, relational domains, or other techniques. Not every tool calls this CEGAR or supports automatic model refinement.

### CEGAR Does Not Guarantee Solving Every Program

- Many spurious paths may arise requiring repeated refinement.
- It may hit hard-to-model heap, library/native code, bytecode semantics, or environment data.
- Time/memory budgets may run out.
- It may have to return **UNKNOWN/INCOMPLETE** instead of SAFE or BUG.

**Key takeaway:** a spurious path signals **the model is not yet precise enough for this property**, not automatically a bug in the source code.

## 14. A 10-Step Workflow to Verify an Actual Warning

Suppose a scanner reports `POSSIBLE_DIVIDE_BY_ZERO`, `POSSIBLE_NULL_DEREFERENCE`, or a source-to-sink security path.

### Step 1 — Lock Down the Checked Property

Does the rule warn of a **possible** runtime failure, a **definite** failure on all paths, or merely a **code pattern needing review**? For instance, an “unreachable branch” rule differs from “reachable division by zero”.

### Step 2 — Lock Down Program Scope

Record module, file, entry point, callers, source/bytecode, dependencies, and profile. A call safe in one caller does not prove **all** callers are safe.

### Step 3 — Reconstruct the Path from Entry to Dangerous Site

Record branch conditions, calls, return/throw, exceptional edges, loop bounds, and relevant invariants. Do not just copy the lines highlighted by the scanner.

### Step 4 — Attach Value States Along Each Path Segment

Track locals, fields, arrays, aliases, nullness, numeric intervals, taint, and callee return values. Look specifically for **branch merges** losing correlation.

### Step 5 — Write `PC ∧ Error`

E.g., `PC=(flag=true)`, `Error=(x+y=0)`. Mark which conditions come from code and which are **analyzer assumptions**.

### Step 6 — Verify Logic and Java Semantics

Solver SAT/UNSAT/UNKNOWN, overflow, array bounds, short-circuiting, exceptions, dispatch, heap, and concurrency. Do not conclude based on a mathematical model diverging from Java.

### Step 7 — Construct an Executable Witness

Record concrete arguments, object graph, runtime classes, DB/file data, configuration, JDK, and call route. For races, document required synchronization/schedule steps.

### Step 8 — Reproduce on the Appropriate Artifact

Use unit/integration tests or an authorized test environment. For security, test only on authorized systems and avoid hitting unauthorized third-party resources.

### Step 9 — Classify Evidence Strength

Real bug, plausible warning not yet verified, proved spurious path, or insufficient data. Never use **“could not reproduce in 10 runs”** as proof no bug exists.

### Step 10 — Fix the Right Root Cause and Preserve Regression Coverage

If a bug: fix logic and write tests for **expected behavior**. If spurious: improve summaries/config, reduce ambiguity, or record a justified, narrowly scoped suppression. Archive the report for reference.

### Quick Action Table

| Question | Required Evidence |
|---|---|
| Is the CFG path feasible? | Branch conditions simultaneously satisfiable |
| Is the SMT input real or abstract? | Mapping from model back to Java inputs/heap |
| Which callee runs? | Runtime types, call graph, and dependency versions |
| Are there unmodeled side effects? | Method bodies/summaries, heap, and aliasing |
| Does the bug occur under real config? | Feature flags, entry points, and environment |
| Did it actually fail? | Test/exception/trace or semantically faithful reachability proof |
| Can it be closed as false positive? | Proof no violating path exists within rule scope |

## 15. JUnit 5 Testing: Contrasting a Spurious Path with a Real Counterexample

The example below is self-contained and usable in a Java project supporting **JUnit Jupiter (JUnit 5)**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

final class PathFeasibilityExample {
    static int safe(boolean flag) {
        int x = flag ? 0 : 1;
        int y = flag ? 1 : 0;
        return 10 / (x + y);
    }

    static int broken(boolean flag) {
        int x = flag ? 0 : 1;
        int y = flag ? 0 : 1;
        return 10 / (x + y);
    }
}

class PathFeasibilityTest {
    @Test
    void correlationMakesTheReportedZeroDenominatorSpurious() {
        assertEquals(10, PathFeasibilityExample.safe(true));
        assertEquals(10, PathFeasibilityExample.safe(false));
    }

    @Test
    void aConcreteInputTriggersARealBug() {
        assertThrows(
            ArithmeticException.class,
            () -> PathFeasibilityExample.broken(true)
        );
        assertEquals(5, PathFeasibilityExample.broken(false));
    }
}
```

**How to read the results:**

- `safe` has only a single `boolean` parameter with two values and no external state, so the two test cases cover **the entire parameter domain of this pure function**. Combined with arithmetic reasoning, we have solid proof of no zero denominator in this example.
- `broken(true)` provides a concrete counterexample triggering `ArithmeticException`.
- The `assertThrows` test documents **current buggy behavior**, not the fix target.

### Regression Testing After Fixing

If the new contract states “a zero denominator must be handled with a default value”, you could fix it as:

```java
static int fixed(boolean flag) {
    int x = flag ? 0 : 1;
    int y = flag ? 0 : 1;
    int denominator = x + y;
    if (denominator == 0) {
        return 0; // Example of a new contract only.
    }
    return 10 / denominator;
}
```

Then the regression test should assert `fixed(true)==0` if that is the **official business specification**. Never pick a fallback value solely to silence a scanner without a contract.

## 16. Distinguishing “No Witness Found” from “Proved No Witness Exists”

Suppose a tool tests 1000 inputs without triggering `ArithmeticException`. There are at least three interpretations:

1. **No real bug exists** for the defined property.
2. **A bug exists, yet the right input was not hit**.
3. **A bug exists under another environment**: different data, dependencies, flags, concurrency, or entry points.

Running more tests increases empirical evidence, yet **does not equal proving no failing input exists** for a general program.

### Three Frequently Misused Conclusions

| Report Note | Interpretation to Use |
|---|---|
| **Confirmed violation** | Credible feasibility evidence; record witness and scope |
| **Possible violation** | Model did not rule out error path; may be real or spurious |
| **Infeasible trace** | Specific path excluded by sufficiently strong constraints; does not prove all other paths safe |
| **Unknown / incomplete** | Budget exhausted, missing models/callees, solver undecided; do not interpret as safe |
| **Not reproduced** | Failure not triggered in tests run so far; not yet a false positive |
| **Suppressed** | Warning hidden per policy; actual code safety unchanged |

### False Negatives Matter Too

This lesson focuses on spurious paths (*false positives*), yet do not forget the reverse: if an analyzer **prunes a real path due to overly optimistic assumptions**, it can cause **false negatives**. For instance, using unbounded `Int` instead of overflowing `int`, ignoring aliases, or trusting a wrong “callee always non-null” summary. **A model producing fewer warnings is not automatically more trustworthy** if it misses real behaviors.

## 17. Security Scenario: Source-to-Sink Path vs. Exploitability

Consider a JDBC operation:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

final class UserLookup {
    static void safeLookup(String rawId, Connection connection)
            throws SQLException {
        String sql = "SELECT name FROM users WHERE id = ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, rawId);
            try (var rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getString(1));
                }
            }
        }
    }
}
```

Here `rawId` may be untrusted data, yet `PreparedStatement` with proper parameter binding **separates values from SQL syntax** for this placeholder. If a taint analyzer fails to model JDBC accurately and merely sees “input reaches database”, it might warn of **possible injection** even though no SQL-syntax concatenation occurs as required by the rule.

Conversely, if code uses:

```java
String sql = "SELECT name FROM users WHERE id = '" + rawId + "'";
```

and passes `sql` to `Statement.executeQuery(sql)`, the **tainted-to-dynamic-SQL-sink** data path is grounded in code. Still, distinguish:

- **Unsafe source-to-sink path exists under the rule**.
- **Whether a concrete payload alters query syntax in the driver/database used**.
- **Whether production is reachable and what privileges the DB account holds**.

A finding valid at the **flow-rule level** does not automatically prove **successful exploitation**. Network controls or least-privilege permissions can reduce impact without removing the unsafe data flow in source.

**Important:** “Solver SAT” on a taint path does not mean it proved an exploit in the real environment. Validity must be judged against the **precisely stated security property**.

## 18. Verification Sheet Template and Reporting Findings to the Team

A concise sheet should allow others to re-run or refute the path:

```text
Finding ID / rule:
Defined violated property:
Source location + commit + artifact:
Analyzer/rule profile and scope:
Entry point / caller:
Branch conditions on path:
Relevant objects, arrays, fields, and aliases:
Method summary / dependency version:
Error condition:
PC ∧ Error: SAT / UNSAT / UNKNOWN / not run:
Solver model: concrete or abstract:
Test inputs and environment state:
Java invocation / test command / JUnit:
Observed JVM outcome:
Feasibility explanation or spurious-path reason:
Evidence level: confirmed / possible / infeasible / unknown:
Action: code fix / refine model / fix config / triage:
Regression test or justified suppression:
```

Store **exact build and tool versions** if you want others to reproduce it. Never put passwords, tokens, customer data, or sensitive payloads in widely shared reports. For DB/file/network bugs, use authorized test environments and harmless sample data.

### An Evidence-Accurate Report Example

```text
Rule: POSSIBLE_DIVIDE_BY_ZERO
Method: CorrelatedValues.alwaysTen(boolean)
Candidate: x=0, y=0 -> x+y=0
Origin: interval join of two branches
Concrete relation:
  flag=true  => x=0, y=1
  flag=false => x=1, y=0
Feasibility: UNSAT after restoring branch relationship
Classification: spurious abstract path (false positive for reachable /0)
Action: retain path relation / refine analysis
```

This example **eliminated that specific candidate path** by exhaustively analyzing both `boolean` values. For complex methods, ruling out one candidate is not enough to conclude the whole method is bug-free.

## 19. Self-Check Exercises

Decide whether there is a **Java execution path triggering the exact stated error**. Read scope and input assumptions carefully; if facts are missing, the answer is **needs further verification**, not guessing.

### Exercise A — Contradictory Path

```java
static int a(int x) {
    if (x > 5 && x < 0) {
        int z = 0;
        return 10 / z;
    }
    return 1;
}
```

Does any runtime path reach the division? What is the path condition?

### Exercise B — Lost Correlation

```java
static int b(boolean flag) {
    int a = flag ? 1 : 0;
    int c = flag ? 0 : 1;
    return 10 / (a + c);
}
```

Separate intervals `a,c∈[0,1]` may report division by zero. How can this warning be refuted?

### Exercise C — Real Counterexample

```java
static int c(boolean flag) {
    int a = flag ? 0 : 2;
    int b = flag ? 0 : 3;
    return 10 / (a + b);
}
```

Provide a concrete failing input.

### Exercise D — SAT of an Overly Broad Model

A solver finds `x=0,y=0` from constraints `x,y∈[0,1]`, yet real code enforces `x+y=1`. Does SAT prove a Java bug?

### Exercise E — Java Overflow

```java
static int e(int x) {
    if (x + 1 < x) {
        int z = 0;
        return 10 / z;
    }
    return 1;
}
```

Which input makes the branch true in Java `int`? Why might a mathematical model wrongly return UNSAT?

### Exercise F — Array and Null Receiver

```java
static int f(String[] a) {
    if (a == null || a.length == 0) return 0;
    return a[0].length();
}
```

What does the guard prove? Which input still causes NPE?

### Exercise G — Two Objects

```java
static int g() {
    Box x = new Box("a");
    Box y = new Box("bbb");
    x.text = null;
    return y.text.length();
}
```

If the analyzer reports NPE by merging two separate objects into one heap node, what kind of error is that?

### Exercise H — One Object Under Two Names

```java
static int h() {
    Box x = new Box("a");
    Box y = x;
    y.text = null;
    return x.text.length();
}
```

Is this a real counterexample? What risk does an analyzer face if it misses aliasing?

### Exercise I — Dynamic Dispatch

`Renderer.size(cleaner, raw)` in Section 10 can receive either implementation. If a specific caller passes `new AlwaysSafeCleaner()`, can we conclude the path to `NullReturningCleaner` cannot happen for **that caller**? Can that be generalized to all callers of the method?

### Exercise J — SAT/UNSAT/UNKNOWN

A solver returns **UNSAT** for `PC∧Error` on one path. Can we say “the entire application has no bugs”? What if it returns UNKNOWN?

### Exercise K — Feature Flag

`maybeCrash(featureEnabled,count)` is analyzed with an unknown flag. One production deployment has config always false. What evidence is needed to dismiss the warning for **that deployment**?

### Exercise L — Not Reproduced

A race warning exists in the report, yet running the test 500 times shows no failure. Is that enough to conclude false positive?

### Exercise M — CEGAR

An analyzer produces candidate `(x=0,y=0)` from an interval join. Feasibility check returns UNSAT. What are the next two logical steps in CEGAR?

### Exercise N — Security Rule

A taint rule reports request data reaching a SQL sink, yet the app uses `PreparedStatement.setString` for placeholder `?`. Can we automatically conclude SQL injection? What else needs checking?

### Answers and Explanations

| Exercise | Answer |
|---|---|
| **A** | **No**. `PC=(x>5)∧(x<0)` is **UNSAT**, so the division cannot be reached in the given code and scope. |
| **B** | With `flag=true`, `a+c=1`; with `flag=false`, also 1. Never 0. Intervals lost branch correlation, creating a **spurious path**. |
| **C** | `flag=true` yields `a=0,b=0`, throwing `ArithmeticException`. This is a concrete witness. |
| **D** | **No**. SAT holds for the abstract model, yet `x=0,y=0` is incompatible with the real relation `x+y=1`. |
| **E** | `x=Integer.MAX_VALUE`; `int` addition overflows to negative. Unbounded integer models fail to reflect Java. |
| **F** | Guard rules out `a==null` and empty arrays reaching `a[0]`; **does not prove `a[0]!=null`**. `new String[]{null}` throws NPE. |
| **G** | **False positive** for null dereference: two `new` expressions allocate distinct objects; mutating `x.text` does not affect `y.text`. |
| **H** | **Real NPE** because `x==y`. Missing aliasing can cause **false negatives**. |
| **I** | We can exclude `NullReturningCleaner` for **that specific call** when the runtime type is proved. We cannot exclude it for all open-world callers/interface uses. |
| **J** | **No**; UNSAT only excludes the checked path/formula. UNKNOWN means inconclusive, neither SAFE nor BUG. |
| **K** | Verify effective runtime config, flag override paths, deployment environment/window, and rule applicability; do not rely solely on local defaults. |
| **L** | **No**. Failing to reproduce in 500 runs does not rule out a rare race schedule. Examine happens-before, thread escape, aliasing, and feasibility. |
| **M** | Identify the precision loss cause (e.g., `x+y=1`), **refine the abstraction**/retain predicates, then **re-analyze**. |
| **N** | **Not automatically**. Verify exact sink, parameter binding, whether other queries concatenate strings, and rule definition. May be FP if model ignores JDBC semantics, yet does not prove the whole system safe. |

## 20. Summary and Checklist Before Closing a Warning

Before labeling a finding a true bug or false positive, ask yourself:

1. **What does the rule state?** Reachable runtime failure, syntax pattern, taint path, or exploitable vulnerability?
2. **Is the reported path a CFG path, abstract trace, or concrete trace?**
3. **Are path conditions contradictory?** Were all guards and input constraints considered simultaneously?
4. **Was correlation lost after a join?** Could the solver-assigned value pair occur in the same single run?
5. **Is `PC∧Error` encoded with accurate Java semantics?** Overflow, null, arrays, exceptions, short-circuiting?
6. **Are heap/aliases accurate?** Do two references share a real object or merely one abstract object?
7. **Are the call graph/summaries accurate?** Runtime overrides, dependencies, method effects, nullness?
8. **Which environment is considered?** Config, feature flags, entry points, files/DB/network, concurrent threads?
9. **Which formula system did SAT/UNSAT/UNKNOWN apply to?** Were conditions dropped by approximation restored?
10. **Is there an executable concrete witness?** Inputs, object graph, JDK, artifact, test, and exception?
11. **Is failure to reproduce just missing coverage?** Finite tests do not prove infeasibility for general programs.
12. **If spurious, do we know which abstraction needs refinement?** Models can be fixed instead of editing valid source.
13. **If a real bug, do regression tests check expected behavior?** Do not keep only a test reproducing the old bug.
14. **Is a triage report saved?** Rule, commit, scope, solver/model, and classification rationale for independent verification.

**Key takeaway:** A **CFG path** describes only syntactic edges; an **abstract path** may include unreachable states; a **feasible path** needs matching inputs and state; a **real counterexample** must also genuinely violate the checked property. A **SAT result in an information-losing model** yields only a candidate, never automatically guaranteeing a Java defect. Reliable verification combines **path constraints, JVM semantics, heap/call graph, environment, and reproducible cases**, and uses **refinement** when encountering spurious paths instead of turning every warning into a code edit.
