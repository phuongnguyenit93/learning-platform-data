# Soundness and Completeness for a Defined Violation-Detection Problem

## Learning Objectives

After this lesson, you can:

- **Precisely define the violation-detection problem** before asking whether a static analysis tool is *sound* or *complete*.
- Distinguish **soundness of a safety conclusion**, **soundness of confirmed alarms**, **soundness of semantic approximation**, and **completeness with respect to the violation set**. Know that literature may use these terms along different dimensions.
- Express the true-defect set, alarm set, **false positives**, and **false negatives** via set relations; compute *precision* and *recall* under an explicit convention.
- Explain why an **over-approximation** analysis can provide credible safety proofs while still producing extra alarms; and why missed paths or wrong assumptions can cause false negatives.
- Validate counterexamples using path constraints, concrete Java inputs, exceptions, library behavior, and preconditions.
- Identify limits caused by loops, recursion, reflection, dynamic dispatch, bytecode, heap, concurrency, external resources, and time budgets.
- Interpret the guarantee level of a rule in **IDEs, builds, and CI** without equating “no warnings” with “no defects.”

This lesson belongs to the **Guarantees and Limits** chapter in the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module scope covers static analysis principles for Java source code and bytecode, control and data flow, abstract interpretation, bug/security risk detection, distinguishing false positives, and integrating checks into IDEs, builds, and CI.

> **Core takeaway:** *Soundness* and *completeness* only have meaning once **what is being checked**, **program scope**, **semantics**, **result interpretation**, and **what is to be proven** are specified. A tool cannot be accurately evaluated using two out-of-context labels, “sound/complete.”

## 1. First, Define: What Is a “Violation”?

Consider the Java snippet:

```java
final class DivisionService {
    static int divide(int numerator, int denominator) {
        return numerator / denominator;
    }
}
```

If the problem is **“is there any input that causes integer division to throw `ArithmeticException` due to a zero denominator?”**, the answer is yes: `divide(10, 0)`.

However, if the problem changes to **“can a `NullPointerException` occur from a null receiver inside the method?”**, the code has no reference receiver to dereference in that sense. The same program yields different conclusions under two different **properties to check**.

A sufficiently well-defined detection problem must specify at least:

| Component | Question to Answer | Example |
|---|---|---|
| **Program** `P` | Which exact code and artifacts? | Build containing `DivisionService` |
| **Entry points and environment** `I` | Which calls and inputs are allowed? | All `int` pairs, or only non-zero denominators |
| **Semantics** `Sem` | Which Java version, numeric types, exceptions, and libraries? | `int` division under JVM semantics |
| **Property** `Q` | What must always hold? | No integer division with denominator 0 |
| **Location/scope** | Checking an expression, method, module, or call path? | `divide` method and considered callers |
| **Violation criterion** | Requires a feasible path, concrete input, or just a syntactic pattern? | An execution performing `/ 0` exists |

Denote an **evaluation instance** by `u=(P,I,Sem,Q)`. For a specialized tool, `Q` may be fixed, yet each program and input configuration still creates a different instance.

### Preconditions Change the Violation Set

```java
static int safeWhenNonZero(int value) {
    return 100 / value;
}
```

- If `value` **can be 0**, the method has a path causing division by 0.
- If a contract **guaranteed and enforced at the boundary** requires `value != 0`, that path lies outside the valid input set of the preconditioned problem.
- If callers are merely **assumed** not to pass 0 yet a real caller still passes it, the safety conclusion no longer holds for the whole application.

Therefore, one must ask: **does the property hold for all valid Java inputs, or only for contract-permitted inputs?** Debates over true/false positives often begin from that distinction.

## 2. True-Defect Set and Alarm Set: A Clear Convention

Suppose we have fixed a finite or well-defined set of **check instances** `U`. Let:

- `D \subseteq U`: instances that **truly have a violation** of property `Q`, under the permitted semantics and inputs.
- `A \subseteq U`: instances for which **the tool emits a violation alarm**.

We partition the instances into four groups:

\[
\begin{aligned}
TP &= A\cap D,\\
FP &= A\setminus D,\\
FN &= D\setminus A,\\
TN &= U\setminus(A\cup D).
\end{aligned}
\]

| Ground Truth | Tool Raises Alarm | Tool Does Not Raise Alarm |
|---|---|---|
| **Violation of `Q` exists** | **True positive (TP)** | **False negative (FN)** |
| **No violation of `Q`** | **False positive (FP)** | **True negative (TN)** |

Here, `A` contains only **reported alarms**, not every possibility the tool tracked internally. An “unable to run,” “UNKNOWN,” or “timeout” outcome **is not automatically TN**; a separate convention is needed for undetermined states.

### Two Formal Properties Under This Lesson's Convention

Considering **only the finding detector**:

1. **Every alarm is true** (*sound alarms*, no FP):

   \[
   A\subseteq D.
   \]

2. **Every true violation is alarmed** (*complete detection*, no FN):

   \[
   D\subseteq A.
   \]

If **both** hold, then `A=D`. This is a detector that neither over-reports nor misses defects over the defined set `U`.

**Terminology warning:** Some **static verification** literature defines *soundness* as the property of **not missing defective behaviors when proving safety** — closer to `D\subseteq A` if the tool marks “possible error” for every case not proven safe. Thus, one should not assert “soundness always means no FP” or “soundness always means no FN” without stating **which proposition** is under discussion. The next section separates these dimensions clearly.

## 3. Soundness of Safety Proofs Differs from Soundness of Alarms

Distinguish two kinds of **conclusions** an analyzer can produce:

**Safety conclusion:**

> “No valid run violates property `Q` within the considered scope.”

**Defect conclusion:**

> “There exists at least one valid run that violates `Q`.”

The two conclusions have **different logical quantifiers**:

\[
\mathrm{Safe}(P,Q)
\iff
\forall t\in\mathrm{Runs}(P,I),\ Q(t),
\]

\[
\mathrm{Violation}(P,Q)
\iff
\exists t\in\mathrm{Runs}(P,I),\ \neg Q(t).
\]

A **sound safety prover** only outputs SAFE when the universal proposition above genuinely holds. It may fail to prove many safe programs and report MAYBE/UNKNOWN, yet it **must never falsely grant SAFE**.

A **sound counterexample-based bug reporter** only asserts a bug when an execution path and data truly falsify `Q`. It may miss many bugs if it cannot find enough counterexamples, yet the cases it asserts as bugs must be real.

| Guarantee Statement | What Must the Tool Not Do? | What Limitation May Remain? |
|---|---|---|
| **Sound safety proof** | Label a truly buggy instance as SAFE | May return UNKNOWN for safe programs |
| **Sound confirmed bug report** | Label a bug-free instance as BUG-CONFIRMED | May fail to find every bug |
| **Complete violation detection** | Miss a buggy instance within scope `U` | May emit “possible” warnings that cannot be reproduced |
| **Complete safety proving** in a proof system | Fail to prove a true safety statement in the specified problem/language class | May be unachievable for arbitrary Java programs |

There is **no contradiction** when a conservative tool claims to be *sound* for SAFE conclusions while still producing false positives if every case not proven safe is turned into a “possible problem” warning.

### Three States Are Often More Useful Than Two Labels

```text
                 Analysis Result
                        |
          +-------------+--------------+
          |             |              |
         SAFE        UNSAFE           UNKNOWN
    property Q    verified real     neither proven
      proven     counterexample
```

In many practical systems, the **UNSAFE** label may merely be a **counterexample in the abstract model**, not yet a real counterexample. Therefore, check the tool's output contract: does `UNSAFE` mean a **reproduced defect** or merely a **risk needing verification**?

## 4. Over-Approximation: Why Safety Proofs Can Be Sound Yet Still Over-Warn

In abstract interpretation, we typically do not store the exact set of reachable states `R`. Instead, the tool computes an abstract description `a^\#` and concretization function `\gamma` such that:

\[
R\subseteq \gamma(a^\#).
\]

This is an **over-approximation**: it contains all concrete states in the model and may include additional **unreachable** states.

Let `Bad` be the set of violating states. When:

\[
\gamma(a^\#)\cap Bad=\varnothing,
\]

since `R\subseteq\gamma(a^\#)`, it follows that:

\[
R\cap Bad=\varnothing.
\]

That is a valid **safety proof**, provided the model and abstract transfer functions are genuinely sound with respect to the committed semantics.

However, if:

\[
\gamma(a^\#)\cap Bad\ne\varnothing,
\]

we **cannot yet conclude** that `R\cap Bad` is non-empty. Only **spurious states from approximation** might intersect `Bad`.

### Java Example: Merging Branches Introduces Impossible Values

```java
static int safeCheck(boolean flag) {
    int x;
    if (flag) {
        x = -2;
    } else {
        x = 0;
    }

    int y = x + 1;
    if (y == 0) {
        throw new IllegalStateException("Impossible");
    }
    return y;
}
```

**Concrete values:** `x\in\{-2,0\}`, so `y\in\{-1,1\}`. No run ever has `y==0`. All arithmetic here is small, with no overflow.

If using the **sign domain** and joining the two branches too early:

```text
  true branch:   x = NEG
  false branch:  x = ZERO
                 |
                 v
          x = NON_POS
                 |
             y = x + 1
                 |
             y = TOP
                 |
           y == 0 ?
          "possible"
```

Reason: `NON_POS` also includes `x=-1`, even though the real program never produces -1. Upon adding 1, this spurious value creates `y=0` in the model. If the tool reports “possible exceptional path,” this may be a **false positive**, not evidence that the analysis is **unsound**.

**Precision** concerns how many extra states appear in the approximation; **soundness** concerns whether any concrete states are dropped. These are two different properties.

## 5. Under-Approximation and Causes of Missed Violations

One way to find bugs is to explore **some** feasible paths, run tests, or solve constraints for counterexamples. If explored paths are real and property evaluation is accurate, each counterexample can be **credible**. Yet **finding no counterexamples in the explored portion** does not prove the rest is safe.

Suppose the tool has only explored a state set `T`, with:

\[
T\subseteq R.
\]

If `T\cap Bad\ne\varnothing`, we have a real defect candidate to reproduce. If `T\cap Bad=\varnothing`, bugs may still exist in `R\setminus T`. This is the essence of **misses due to under-approximation**.

### Example: Buggy Path Inside an Unmodeled Callee

```java
final class Formatter {
    static String normalize(String value) {
        return value == null ? null : value.strip();
    }
}

final class Caller {
    static int length(String raw) {
        String normalized = Formatter.normalize(raw);
        return normalized.length();
    }
}
```

The concrete path `Caller.length(null)` causes a `NullPointerException` at `normalized.length()`. If an analysis inspects only `Caller.length` and **assumes without evidence that `Formatter.normalize` always returns non-null**, it may assign NON_NULL to `normalized` and miss the bug.

A more conservative analyzer might assign MAYBE_NULL to the return of an unknown callee, even at the cost of extra warnings when the callee actually always returns non-null.

**Emphasis:** Not every intraprocedural-only tool has a false negative on this example; the actual outcome depends on the contracts/summaries the tool uses. The example illustrates **how a wrong assumption can cause an FN**, not a flaw in any specific product.

### Missing Entry Points Also Misses Bug Paths

In framework-based Java applications, entry points are not limited to `main`. Controllers, listeners, schedulers, callbacks, reflection, and service providers can create runtime call paths. If a “whole-program analysis” only considers calls reachable from `main` and **misses valid entry points**, it may wrongly conclude that a dangerous method is unreachable.

## 6. Examples Distinguishing a True Alarm from a False Alarm

### Example A — Alarm with a Real Buggy Path

```java
static int actuallyUnsafe(boolean enabled, String text) {
    if (enabled) {
        return text.length();
    }
    return 0;
}
```

With `enabled=true`, `text=null`, the expression `text.length()` throws `NullPointerException`. There is a **concrete input** and a **feasible control path**, so reporting “possible null dereference” at that statement is accurate across the scope of all parameter values.

Testing `actuallyUnsafe(false, null)` alone and seeing no error **does not** prove the warning is a false positive: a “possible” alarm only requires **the existence of one** buggy path.

### Example B — Alarm from Losing Branch Correlation

```java
static int actuallySafe(boolean flag) {
    String value = flag ? null : "ready";

    if (flag) {
        return 0;
    }
    return value.length();
}
```

If `flag=true`, the method returns 0 before dereferencing. If `flag=false`, `value="ready"`, and `length()` returns 5. Hence **there is no NPE from a null receiver at the `length` call**.

An analysis that does not preserve correlation between the two uses of `flag` may only see `value=MAYBE_NULL` before the call and warn about NPE. This is a **false positive** for the stated property and program.

### Example C — Null Check May Not Guarantee Safety Under Concurrency

```java
final class SharedText {
    volatile String value = "ready";

    int lengthIfPresent() {
        if (value != null) {
            return value.length();
        }
        return 0;
    }

    void clear() {
        value = null;
    }
}
```

If another thread calls `clear()` **between the two field reads** in `lengthIfPresent()`, the second read can be `null`. `volatile` **does not** turn a “check-then-use” pair into an atomic operation.

A **single-threaded** analyzer may consider the code safe under sequential assumptions; that conclusion **does not automatically extend** to multi-threaded environments. If the tool's stated scope is “single-threaded,” this is a **model boundary**, not necessarily a violation of a guarantee the tool never made.

## 7. Soundness Depends on Accurate Java Semantics

An analysis using mathematical integers can diverge from Java `int` semantics when **overflow** occurs.

```java
static int crashOnOverflow(int value) {
    if (value != Integer.MAX_VALUE) {
        return 0;
    }

    int wrapped = value + 1;
    if (wrapped < 0) {
        return 10 / 0; // Division will throw ArithmeticException.
    }
    return 1;
}
```

With `value=Integer.MAX_VALUE`, `wrapped=Integer.MIN_VALUE` in Java `int`, so the `wrapped<0` branch is taken and `ArithmeticException` occurs.

If a tool **ignores overflow**, it may deduce `Integer.MAX_VALUE+1` is greater than 0 and mark the buggy path infeasible. That is a **false negative** risk for the “no integer division by 0” property.

Several semantic details that require proper modeling:

| Java Component | Risk When Mis-modeled |
|---|---|
| `int`/`long`, signedness, overflow | Missing or misconstructing comparison branches and arithmetic errors |
| `float`/`double` | NaN, infinities, negative zero, rounding differing from mathematical reals |
| Wrapper unboxing | `Integer` can be `null`, causing NPE upon conversion to `int` |
| Short-circuit evaluation | `&&`, `||` only evaluate the right operand when needed |
| Evaluation order | Side effects and exceptions depend on execution order |
| Arrays and fields | Aliasing, indices, `null`, heap, and updates from callees |
| Dynamic calls | Interfaces, overrides, reflection, proxies, and class loading |
| Concurrency | Happens-before, visibility, races, and interleavings |
| Exceptions and `finally` | Exit paths distinct from normal return paths |

A tool can be **sound under an unbounded integer model** yet **unsound under Java `int` semantics** for a specific rule. Guarantee levels must be tied to the **published model**, not merely the language name.

## 8. A Reproducible Case Is Strong Evidence; an SAT Constraint Still Needs Checking

Symbolic execution often forms:

\[
PC \land \neg Q,
\]

where `PC` is the path condition and `Q` is the property to preserve. If the solver returns **SAT**, a model exists satisfying the **encoded constraint system**; if the encoding is sufficiently accurate and inputs can be constructed, the model can become a runtime counterexample.

Example:

```java
static int divideInRange(int n) {
    if (n < 2 || n > 4) {
        return -1;
    }
    return 20 / (n - 2);
}
```

Reaching the division requires:

\[
2\le n\le 4.
\]

The division-by-zero violation condition:

\[
n-2=0.
\]

The system has solution `n=2`. Calling `divideInRange(2)` throws `ArithmeticException`. A **JUnit 5** test can reproduce the current behavior:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class DivisionTest {
    @Test
    void demonstratesCurrentDivisionByZero() {
        assertThrows(
            ArithmeticException.class,
            () -> divideInRange(2)
        );
    }

    private static int divideInRange(int n) {
        if (n < 2 || n > 4) {
            return -1;
        }
        return 20 / (n - 2);
    }
}
```

**Testing note:** the test above verifies the **current defect**, and does not replace tests for **intended behavior after fixing**. If business rules require rejecting `n==2` with an intentional message/exception, the contract must be defined and corresponding regression tests written.

### SAT / UNSAT / UNKNOWN Are Not Three Simple Bug Labels

| Solver Result | Correct Interpretation |
|---|---|
| **SAT** | Solution exists for the **modeled constraints**; confirm real path feasibility if the model approximates |
| **UNSAT** | No solution for the **constraint system under consideration**; does not prove all other paths safe |
| **UNKNOWN** | Neither SAT nor UNSAT established (due to theories, resources, timeout…) |

For a **spurious abstract counterexample**, the solver may return SAT because the constraint system dropped a real condition. Calling it a true bug requires restoring conditions, heap state, library behavior, or reproducing on the JVM.

## 9. Completeness Must Specify Relative to Which Set

Suppose a tool only analyzes:

- all methods **reachable from an entry point set `E`**;
- loops unrolled at most `k` times;
- libraries with supported summaries;
- Java bytecode from a fixed build and configuration.

Then one must distinguish:

1. **Complete over bounded paths:** if all model paths within the length/iteration bound are checked, every violation in that set is detected.
2. **Complete for a defined rule:** covers all violation cases belonging to the rule, not all other software defects.
3. **Complete for the entire real program:** requires covering entry points, loop paths, library behaviors, and environments beyond bounds — a vastly stronger claim.

### Example: Bug Only Appears After Many Iterations

```java
static int lateFailure() {
    int i = 0;
    while (i < 100) {
        i++;
    }
    return 10 / (100 - i);
}
```

After the loop, `i==100` and the division throws `ArithmeticException`. A tool that **unrolls at most 5 iterations and drops the rest** may miss the path to the error. If it concludes “SAFE for all runs,” that conclusion is unsupported by the bounded analysis. If it merely reports “no defects found in the explored portion,” that is a narrower scope and may be accurate.

Do not confuse **bounded verification** with proving a property for all loop counts. Handling the general case may require **loop invariants**, summaries, abstract interpretation, or another verification algorithm.

## 10. Why Can't We Always Have Both Soundness and Completeness for All Programs?

Java has recursion, loops, dynamic allocation, libraries, and environments that can make the behavior set unbounded. General program questions such as:

> “Is there an input causing the program to reach this buggy statement?”

can encode undecidable problems related to the **halting problem**. Therefore, no general algorithm exists that always terminates, always answers **yes/no** correctly, and solves every reachability question of sufficient expressiveness across arbitrary programs.

This is a barrier to **absolute, unbounded** claims. It does **not** mean:

- one cannot have an analyzer that is both sound and complete for a **finite class of programs**;
- one cannot accurately prove a property of a specific Java method;
- one cannot use model checking for a well-constructed finite-state system;
- one cannot build practically useful tools by bounding scope, approximating, and focusing on important rules.

### Common Trade-offs

| Strategy | Typically Prioritizes | Cost / Weakness |
|---|---|---|
| **Over-approximate soundness** | Missing no real states in the model; credible SAFE proofs | May produce false positives when approximation adds paths |
| **Violation path search & reproduction** | Strong-evidence alarms, fewer false positives | May miss bugs on unexplored paths |
| **Bounded analysis** | Bounded cost, useful for short defects | Does not automatically entail unbounded conclusions from bounded scope |
| **Heuristic analysis** | Speed and pragmatic alarm prioritization | May lack formal guarantees in both directions |
| **Interprocedural summaries** | Scaling across modules at controlled cost | Reliability depends on summaries and call graph |

**Deliberate trade-offs are normal.** What must be avoided is presenting the result of a finite-scope bug-finding strategy as a universal safety proof.

## 11. A Small Benchmark Table: Measuring Precision and Recall

To illustrate, suppose we independently checked 8 instances under the same rule and same conditions:

| Instance | True Violation? | Tool Warns? | Classification |
|---|---|---|---|
| C1 | Yes | Yes | TP |
| C2 | Yes | Yes | TP |
| C3 | Yes | No | FN |
| C4 | No | Yes | FP |
| C5 | No | Yes | FP |
| C6 | No | No | TN |
| C7 | No | No | TN |
| C8 | No | No | TN |

We have `TP=2`, `FP=2`, `FN=1`, and `TN=3`.

**Precision** (proportion of alarms that are true alarms):

\[
\mathrm{Precision}
=\frac{TP}{TP+FP}
=\frac{2}{4}=0.50.
\]

**Recall** (proportion of true violations detected):

\[
\mathrm{Recall}
=\frac{TP}{TP+FN}
=\frac{2}{3}\approx0.667.
\]

**False positive rate** (proportion of non-violating instances flagged):

\[
\mathrm{FPR}=\frac{FP}{FP+TN}
=\frac{2}{5}=0.40.
\]

**False negative rate** (proportion of violating instances missed):

\[
\mathrm{FNR}=\frac{FN}{TP+FN}
=\frac{1}{3}\approx0.333.
\]

These are **illustrative numbers only**; they are not measurements from a real tool.

### Precision and Recall Are Not Formal Proofs

A test sample achieving `Recall = 100%` **does not prove** completeness across all Java programs. The sample might omit reflection, data races, integer overflow, or complex interprocedural paths. Conversely, a high FP rate on one dataset may reflect **dataset characteristics and labeling policy**, and does not by itself prove every rule in the tool is poor.

When evaluating empirically, one must define the **counting unit**: program, alarm site, path, or input case. One code location may emit multiple alarms or multiple inputs may trigger the same bug; units must not be mixed.

**Note:** `TN` is very hard to count without knowing all locations/cases checked by the rule and their **ground truth**. “Zero alerts in the repository” does not reveal the TN count.

## 12. A Rule-Accurate Warning Does Not Always Mean a Business Bug

Suppose a rule named **UNUSED_ASSIGNMENT** flags a value assigned to a variable that is never read:

```java
static int sample() {
    int status = 0;
    status = 1;
    return status;
}
```

The value `0` from the first assignment is never read before being overwritten. If the rule is defined as “detect dead stores,” this is a **rule-accurate violation**. Yet it does not necessarily create a functional defect or security risk.

Conversely, if the goal is **“detect all bugs causing wrong business results,”** a dead-store rule is only a minor signal, and non-warning results cannot be taken as proof that the program is correct.

### Policy Tiers Matter

An organization may categorize:

- **Convention violations:** variable naming, style, documentation.
- **Code smells / maintainability:** dead stores, duplicated logic, redundant conditions.
- **Runtime failure risks:** null dereference, array bounds, division by 0.
- **Security policy violations:** untrusted data entering an unsafe sink under a specific model.
- **Business contract violations:** outputs or access permissions violating specifications.

These categories are not equivalent. **Soundness for detecting violations of rule R** does not guarantee that **every warning from R is a production bug**.

## 13. Security Example: Source, Sink, and Violation Criteria Must Be Precise

Consider:

```java
static void lookup(
        String rawId,
        java.sql.Connection connection
) throws java.sql.SQLException {
    String sql = "SELECT name FROM users WHERE id = '" + rawId + "'";

    try (java.sql.Statement statement = connection.createStatement();
         java.sql.ResultSet rows = statement.executeQuery(sql)) {
        while (rows.next()) {
            System.out.println(rows.getString(1));
        }
    }
}
```

If `rawId` originates from untrusted data and is concatenated directly into SQL syntax, a taint rule may warn of **SQL injection** risk.

To evaluate FP/FN properly, one must define:

1. Which **sources** are considered untrusted?
2. Which **sinks** require safely handled data?
3. Which **sanitizers** or parameter-binding methods satisfy the policy?
4. Does the analysis track data through **fields, arrays, aliases, methods, and modules**?
5. Is there a feasible call path and input carrying data from source to sink?

A typical fix:

```java
static void safeLookup(
        String rawId,
        java.sql.Connection connection
) throws java.sql.SQLException {
    String sql = "SELECT name FROM users WHERE id = ?";

    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, rawId);
        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getString(1));
            }
        }
    }
}
```

`PreparedStatement` with properly bound parameters separates **values** from **SQL syntax** in this example. However, a rule lacking a JDBC model may still over-warn, or a rule falsely trusting any function named `sanitize` as safe may miss vulnerabilities.

### Is the Violation Defined by Data Path or Actual Exploit?

These two definitions differ:

- “There is a tainted data flow to `Statement.executeQuery` via string concatenation.”
- “There is an actual payload that exploits SQL injection in the deployed database configuration.”

The first definition is a **static property of a source-to-sink model**. The second requires numerous conditions on the DB, driver, query, privileges, and environment. An alarm may be true under the first definition while not yet proving the second. Security reports must specify the evidence level.

## 14. Interprocedural and Library Analysis: Assumptions Govern Guarantees

A tool seeing only the current code often needs **summaries** for other calls:

```java
static String display(String text) {
    String normalized = ExternalLibrary.normalize(text);
    return normalized.toUpperCase(java.util.Locale.ROOT);
}
```

If `normalize`'s summary is missing or wrong, nullness conclusions can be wrong even though `display`'s CFG is very simple.

Common sources of influential assumptions:

| Source | Example | Question to Check |
|---|---|---|
| **Method summary** | Does the callee always return NON_NULL? Does it write fields? | Is the summary valid for all inputs in scope? |
| **Call graph** | Which implementations can an interface invoke? | Are dynamic dispatch, overrides, and proxies considered? |
| **Reflection/JNI** | Methods may be invoked or state mutated outside source paths | Is there a conservative model or explicit scope exclusion? |
| **Dependencies/JDK** | Which classpath, bytecode, and API versions? | Does the analysis match the actually deployed artifacts? |
| **Heap and aliasing** | Do two references point to the same object? | Could strong updates wrongly eliminate states? |
| **Concurrency** | Can another thread modify `volatile` or objects? | Is there an interleaving/JMM model or only a sequential assumption? |
| **Framework entry points** | Controllers, callbacks, scheduled tasks | Are they missed due to lacking explicit callers? |

**Do not automatically blame every false negative on “undecidability.”** Many very concrete cases arise from **configuration, stale classpath, wrong annotations, disabled rules, or wrong library models**; those issues can be fixed and verified.

## 15. Reading Tool Reports: Which Limits Need to Be Written Down?

Suppose CI reports:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Scope: application classes, selected dependencies
Analysis mode: interprocedural, context-limited
Result: 4 findings; some call targets unresolved
```

This is an **illustrative report sample**, not data from a specific tool. To judge the guarantee level, ask:

- **What does the rule define?** A possibly `null` dereference, a definitely `null` dereference, or any runtime NPE?
- **What are the entry points?** Are there controllers, schedulers, tests, callbacks, or APIs called from outside the module?
- **Do semantics match Java?** Overflow, exceptions, heap, threads, and libraries.
- **How are missing callees handled?** Conservative summary, UNKNOWN, or assumed non-null/no side effects?
- **Is the analysis bounded?** Call depth, context count, loop unrolling, timeout, memory.
- **What is the result status?** Proven SAFE, possible issue, confirmed witness, or incomplete?
- **Is there a reproducible counterexample?** If not, can the relevant region be tested or re-analyzed?

Do not turn “0 findings” into “0 bugs” on a dashboard. A more accurate statistic is **“no alarms generated under this ruleset, configuration, and analysis scope.”**

### Usage Across IDE, Build, and CI

| Stage | What to Prioritize | Reasonable Interpretation |
|---|---|---|
| **IDE** | Fast feedback, local defects, easily verifiable warnings | May lack full project/classpath or callees |
| **Build** | Synchronized compiled code, multi-module and summaries | Better dependency coverage, still depends on configuration |
| **PR CI** | New findings, impacted call paths, severity policies | Incremental analysis must update callers when callees change |
| **Nightly/security audit** | Deep analysis, broad entry points, high-risk properties | Record time, model coverage, limits, counterexamples |

A quality gate may require **zero new confirmed findings** at the highest severity. That is a **release policy**, not a theorem that the codebase has no remaining vulnerabilities.

## 16. How to Empirically Verify Soundness/Completeness Without Moving the Goalposts

A plan to evaluate analyzer quality may include:

**Step 1 — write the rule specification.** State exact preconditions, properties, path types, exceptions, and runtime semantics.

**Step 2 — prepare ground truth.** Use runnable Java samples, independent verification models, or hand proofs on a controllable scope. Do not use the scanner's own output as the scanner's answer key.

**Step 3 — include both positive and negative samples.** For example, with NPE:

- Positive: a reproducible null dereference path exists.
- Negative: every path to the dereference has a null-blocking guard and no intervening write under the stated assumptions.

**Step 4 — add hard cases.** Aliasing, arrays, fields, method summaries, interface dispatch, recursion, overflow, unboxing, exceptions, loops, reflection (if supported), concurrency (if in scope).

**Step 5 — record coverage explicitly.** Which cases analyzed successfully, which were UNKNOWN, timed out, skipped, missing dependencies, or excluded from the rule.

**Step 6 — measure precision/recall** on reliably labeled data, separated by rule and code category. Estimates can be made, yet **never claim formal guarantees solely from statistical samples**.

**Step 7 — cross-check counterexamples** against code and the real JVM; if a defect is confirmed, create a regression test for the post-fix behavior.

**Step 8 — store assumptions and limits** alongside reports, instead of storing only alarm counts.

### A Minimal Example Matrix for an NPE Rule

| Case | Expected Actual Outcome | Challenge for the Tool |
|---|---|---|
| `String s=null; s.length();` | NPE | Direct detection |
| `if (s!=null) s.length();` | Null-safe receiver when value unchanged | Guard refinement |
| `String t=s; s=null; t.length();` with `t` initially non-null | Safe | Distinguish reference reassignment from object mutation |
| `Box b=a; b.text=null; a.text.length();` | NPE if `a` non-null and aliased as described | Heap/alias tracking |
| Two `new Box("ok")`, write to one object then read the other | Safe with respect to that alias | Avoid over-merging |
| `Integer n=null; int x=n;` | NPE via unboxing | Java semantics |
| Caller invokes callee returning null depending on input | Possible NPE | Interprocedural summary |
| Reading `volatile` twice with concurrent write | Possible NPE | Concurrency scope and JMM |

This matrix is a **suggestion for constructing tests**, not a test suite that was executed in this lesson.

## 17. Self-Check Exercises

For each exercise, identify the **property under consideration**, **actual paths**, and **direction of guarantee**, avoiding vague uses of the word soundness.

### Exercise A — Identifying FP and FN

Given `U=\{u1,u2,u3,u4\}`, true-defect set `D=\{u1,u3\}`, and alarm set `A=\{u1,u2\}`. Find TP, FP, FN, TN.

### Exercise B — Two Set Relations

Under the “sound alarms” and “complete detection” conventions of Section 2, which statement corresponds to **no FP** and which corresponds to **no FN**?

### Exercise C — A Conservative Safety Analysis

Suppose `R\subseteq\gamma(a^\#)`. If `\gamma(a^\#)\cap Bad=\varnothing`, what can be concluded about `R`? If the intersection is non-empty, is a real defect proven?

### Exercise D — Testing Only One Path

A bug-finding tool tested 100 inputs without errors, yet many valid inputs remain unexamined. Can we conclude the program is safe for all inputs?

### Exercise E — Java Counterexample

```java
static int f(int n) {
    if (n <= 0) return 0;
    return 10 / (n - 1);
}
```

Find an input causing division by 0. Write the path condition reaching the division and the violation condition.

### Exercise F — Infeasible Branch

```java
static int g(int n) {
    if (n > 10) {
        if (n < 0) {
            return 10 / 0;
        }
    }
    return 1;
}
```

Does any input cause the division to execute? How should a “possible divide by zero at that expression” warning be assessed under the standard sequential model?

### Exercise G — Java Integers

In `crashOnOverflow` from Section 7, if an analyzer uses `\mathbb Z` and ignores `int` overflow, is the risk FP or FN for the division-by-0 rule?

### Exercise H — Bounded Completeness

An analyzer checks at most 10 loop iterations and finds no bugs. Can one say “complete for the entire program regardless of loop count”? What information is needed before concluding?

### Exercise I — Interpreting “Sound”

A tool only returns SAFE when fully proven, yet frequently returns UNKNOWN for truly safe programs. Can that align with a **sound safety proof**? Is it complete safety proving?

### Exercise J — A Rule-Accurate Warning May Not Be a Business Bug

An analyzer is right to report that `int x=1; x=2; return x;` contains a dead store. Which conclusion is more reasonable: “accurately detected a rule violation” or “proven a severe production bug”?

### Exercise K — Interprocedural Nullness

A callee can return `null`, yet a wrong summary says it is always NON_NULL; the caller dereferences the result. If the tool fails to warn despite an NPE-triggering input, what is this issue?

### Exercise L — Warning Without a Reproducible Case

A warning arises from abstract states containing a spurious path. The solver returns SAT for the approximate model, yet every concretized input violates a forgotten real constraint. What should be done before classifying it as a confirmed bug?

### Answers with Explanations

| Exercise | Answer |
|---|---|
| **A** | `TP=\{u1\}`, `FP=\{u2\}`, `FN=\{u3\}`, `TN=\{u4\}`. |
| **B** | No FP: `A\subseteq D`. No FN: `D\subseteq A`. This is the convention for an **alarming detector**, not to be applied mechanically to every meaning of soundness. |
| **C** | If intersection is empty then `R\cap Bad=\varnothing`: safe under the model. If intersection is non-empty, **a bug is not yet proven**; it may be extra approximated states. |
| **D** | **No**. 100 test cases only reveal behavior for the executed cases, unless there is a proof covering all specifications. |
| **E** | `n=1`. Path to division: `n>0`. Error condition: `n-1=0`. Both hold when `n=1`. |
| **F** | **No**: `n>10 \land n<0` has no solution. A warning based purely on `/0` syntax without considering path conditions is a **false positive** with respect to actual reachability of that location. |
| **G** | Possible **false negative**: the tool wrongly prunes the post-overflow branch and misses a division-by-0 path that exists at runtime. |
| **H** | **No**. One needs to know whether actual loop counts are bounded, whether the tool proves an invariant/summary for the remainder, and whether the scope of conclusion is bounded or unbounded. |
| **I** | **Yes**, a sound safety proof allows UNKNOWN. It is **not necessarily complete** in proving all safe cases. |
| **J** | **Accurately detected a dead-store rule violation**. There is insufficient basis to conclude it is a severe business defect. |
| **K** | **False negative** for the defined NPE-detection problem, due to an unsound summary/wrong assumption about the callee's return. |
| **L** | Treat as a **candidate spurious counterexample**, inspect lost constraints, refine the model, or reproduce on the JVM before asserting a bug. |

## 18. Checklist for Concluding a Tool's Guarantee Level

Before calling a scanner “sound,” “complete,” “low false positives,” or “misses no bugs,” check:

1. **What is property `Q`?** Syntax violation, code smell, runtime error, security risk, or business contract?
2. **What are the input set and scope `U`?** Which programs/paths/entry points/modules fall under the promise?
3. **Soundness of what?** SAFE proofs, confirmed bug alarms, or semantic approximation?
4. **Does the tool produce UNKNOWN/incomplete results?** How are timeouts and unexamined parts handled and accounted for?
5. **Does the model accurately cover Java?** Overflow, null, aliasing, heap, libraries, reflection, bytecode, and concurrency?
6. **Does a warning have a feasible counterexample?** If not, what path conditions or runtime data are missing?
7. **Is absence of warnings being over-interpreted?** “None detected” differs from “proven safe.”
8. **Has ground truth been established independently?** Are FP/FN labels based on execution, specifications, or just subjective judgment?
9. **Which unit is precision/recall counting?** Program, location, method, path, or individual finding?
10. **Are assumptions recorded with the report?** JDK, classpath, environment model, solver limits, and rule versions.
11. **Does CI clearly explain the quality gate?** Blocking a build is a policy, not a proof that no bugs remain.
12. **Are regression tests prepared for real bugs?** Can they reproduce before the fix and confirm requirements after the fix?

**Remember:** For **a defined violation-detection problem**, separate three statements: **(1)** a sound approximation does not drop real states in the model; **(2)** a sound SAFE proof never wrongly concludes safety; **(3)** a sound confirmed bug report never labels a non-violating case as a bug. Under this lesson's finding-classification convention, **no FP** is `A\subseteq D` and **no FN** is `D\subseteq A`. The credibility of any claim depends on **property, Java semantics, scope, and assumptions**, not solely on a tool's quality label.
