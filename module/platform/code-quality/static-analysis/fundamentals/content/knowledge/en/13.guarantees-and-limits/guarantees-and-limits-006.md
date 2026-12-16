# How “No Warnings,” “No Bugs Found,” and “Proven Safe” Differ

In the **Guarantees and Limits** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, there is a crucial distinction when using Java static analysis tools: **“no warnings,”** **“no bugs found,”** and **“proven safe”** are not three equivalent ways of saying the same thing.

A passing build, a SpotBugs/PMD run with zero findings, or a security scan showing 0 issues **does not by itself prove the program is bug-free**. Conversely, a verifier can deliver a very strong safety conclusion for **a well-defined property**, **within a model**, and **under specific assumptions**. Understanding the exact scope of conclusions prevents false confidence, while helping read warnings, distinguish *false positives/false negatives*, and configure analysis responsibly across source code, bytecode, IDEs, builds, and CI.

This lesson builds on CFGs, data flow, abstract interpretation, and fixed points; it then uses Java examples to distinguish observed outputs from evidence of safety.

## 1. Learning Objectives

After this lesson, you can:

1. Separately explain the meanings of **no warnings emitted**, **no counterexamples/bugs found**, and **proven free of bugs of a specified class**.
2. Distinguish **bug-finding analysis** from **property verification**, and understand when outcomes can be **UNKNOWN**.
3. Interpret **soundness**, **completeness**, *over-approximation*, *under-approximation*, and causes of false positives/false negatives without confusing terminology conventions.
4. Write a **concrete safety statement** and list the assumptions required before declaring “proven safe.”
5. Correctly read a Java warning generated from abstract states, distinguishing **possible paths** from **feasible counterexamples**.
6. Assess limits arising from classpath, libraries, reflection, native code, concurrency, taint sources/sinks, timeouts, and analysis cutoffs.
7. Build reporting workflows in IDE/build/CI so that “PASS” is never misread as “absolute safety.”

## 2. Three Statements That Sound Similar Yet Differ Fundamentally

Start with the following table.

| Phrasing | What Is Actually Known | What Must Not Be Inferred |
|---|---|---|
| **No warnings** | For that configuration, ruleset, inputs, and run, the tool emitted no displayed findings | There are no bugs in the program, or all properties were verified |
| **No bugs found** | The applied search/check method found no violation evidence within the **explored scope** | No violating input/execution path exists outside that scope |
| **Proven safe for property P** | A verification argument/algorithm guarantees all behaviors in the model and under assumptions satisfy **P** | The program is safe for **all** properties, in **all** environments, or against all modeling errors |

Illustrative examples:

- A Java analyzer reports no `NullPointerException` because the **nullness rule is not enabled**. That is **no warnings**, not a proof.
- A test suite executes 10,000 parameter sets without triggering `NullPointerException`. That is **no bugs found in those test cases**, not a proof for all inputs.
- A sound analyzer builds a state set **covering all execution paths in the model** and shows **no path can dereference `null` at the inspected line**. When assumptions hold, that is a **proof of a specific safety property**.

The difference lies in **strength of evidence**, **quantification scope**, and **model credibility**.

### 2.1. Conceptual Decision Diagram

~~~mermaid
flowchart TD
    A["Result of an analysis run"] --> B{"Explicit verification conclusion?"}
    B -->|No| C["No findings or no bug observed"]
    C --> D["Assert only what the tool observed"]
    B -->|Yes| E{"Property P, scope, and assumptions clear?"}
    E -->|No| F["Insufficient basis to claim proven"]
    E -->|Yes| G{"Checker sound for P and completed?"}
    G -->|No| H["UNKNOWN or bounded result"]
    G -->|Yes| I["SAFE for P within model and assumptions"]
~~~

This diagram is for **interpreting result meaning**, not a required UI or algorithm specification of any particular tool.

## 3. “No Warnings” Is a Property of the Report, Not the Program

A status output such as:

~~~text
Static analysis completed.
Warnings: 0
Result: PASS
~~~

can arise for many different reasons:

1. No behavior violated the rules currently being checked.
2. Relevant rules **were disabled** or absent from the ruleset.
3. Files, packages, modules, or dependencies containing defects **were outside the scan scope**.
4. Findings existed yet were excluded from the report by **suppression**, exclusions, baselines, or severity filters.
5. The tool lacked the capability to model the buggy execution path, library, or operation.
6. The analyzer used a non-conservative heuristic and **missed** a real buggy path.
7. Analysis ran only on a bounded set of paths/contexts or stopped partially due to resource budgets.
8. Scanned source or bytecode was not the exact artifact running in production.

Therefore, **`warnings == 0` is a statement about a configured report output**. To use it as a quality signal, one must at least know **how completely the tool ran**, **what it scanned**, and **which rules actually executed**.

### 3.1. Suppressions and Baselines Change the Picture

For example, a team uses a baseline to block only **new findings**:

~~~text
Existing findings in baseline: 120
New findings: 0
CI quality gate: PASS
~~~

This result may mean **zero new findings relative to the baseline**, not that the codebase has no remaining findings. If the CI message only says `PASS`, readers easily over-interpret it.

More accurate wording is: **“No new warnings from enabled rules, on analyzed artifacts, after applying baselines/exclusions.”**

### 3.2. Zero Findings on One Rule Says Nothing About Another Rule

A style checker may report nothing for:

~~~java
String sql = "SELECT * FROM users WHERE name = '" + input + "'";
statement.executeQuery(sql);
~~~

Yet neatly formatted source adhering to naming conventions with no unused imports **does not prove absence of SQL injection**. Each rule has its own scope and model. Multiple “0 warnings” results must not be summed into “absolute safety” when other risk classes remain uncovered.

## 4. “No Bugs Found” Is a Statement About the Search Process

When a system executes tests, fuzzing, symbolic execution, or bounded model checking, it searches for **concrete inputs/paths triggering failures**.

If a feasible counterexample is found, we have strong evidence:

~~~text
Input:
    array = new int[0]
    index = 0

Trace:
    access(array, 0) -> ArrayIndexOutOfBoundsException
~~~

Conversely, if no counterexample is found, we usually only know:

- No defect was triggered by the executed **test inputs**;
- No defect was found within the **bounded** loop depth or step count;
- No violating path was found among the paths the **solver explored**;
- Or the searcher stopped due to timeout/resources.

**Failing to find evidence of existence is not equivalent to evidence of non-existence.**

### 4.1. Bounded Model Checking Has Two Different Interpretations

Suppose a tool models the program accurately enough and checks all paths within a **bound of k steps**. If the solver returns no counterexamples, one can say:

> “No violations of property P exist along execution paths covered by bound k and the model used.”

This is a **proof-like conclusion within a finite scope** if the encoding and assumptions are sound, yet it still does not prove P for arbitrary execution lengths. Elevating it to a general conclusion typically requires **inductive reasoning**, **loop invariants**, another complete proof method, or evidence that the bound covers all reachable states.

### 4.2. Testing and Proving Do Not Replace Each Other

A test can prove **a behavior occurred** for a concrete input. It does not mean other inputs behave identically. Conversely, a proof over an abstract model may omit details left out of the model; testing the real system can expose flaws in assumptions.

In practice, **testing, fuzzing, static analysis, and formal verification complement each other** and should not be presented as the same kind of guarantee.

## 5. “Proven Safe” Requires a Concrete Property P

“The program is safe” lacks crucial information: **safe against what?**

Examples of properties that must be explicitly defined:

- **P1:** No `null` dereference at expression `name.length()`.
- **P2:** No array access outside `0 ≤ index < array.length` at a given point.
- **P3:** No integer division with denominator 0 at a division site.
- **P4:** Every normal completion path of the method returns a non-negative number.
- **P5:** No untrusted data path reaches an unparameterized SQL argument of the specified JDBC API.
- **P6:** A resource opened in a region is closed along all examined exit paths of that region.
- **P7:** Two shared-state accesses cannot create a data race under the defined concurrency model.

**Proving P1 does not prove P5**, and proving P6 within one method does not automatically cover a resource whose ownership is transferred to another method.

### 5.1. What Is a Safety Property?

Intuitively, a **safety property** expresses that **“nothing bad happens.”** If the property is violated, there typically exists a **finite prefix** of an execution path witnessing the violation, such as a null dereference or out-of-bounds write.

A statement like **“every request is eventually processed”** belongs to *liveness* properties — checking for the absence of local error states is insufficient to prove liveness.

In this lesson, “safe” primarily refers to **unreachability of Bad states for a safety property P**, not legal evaluation or whole-system certification.

## 6. Java Example: What Can Be Proven from a Guard?

Consider the method:

~~~java
public final class SafeArrayAccess {
    public static int readOrDefault(int[] array, int index) {
        if (array == null || index < 0 || index >= array.length) {
            return -1;
        }
        return array[index];
    }
}
~~~

For **the two expressions** `array.length` and `array[index]` in this method, one can reason:

1. Java evaluates `||` left-to-right with **short-circuiting**.
2. If `array == null`, `array.length` is not evaluated; the method returns `-1`.
3. Only when `array != null` are `index < 0` and then `index >= array.length` evaluated in order.
4. If `index < 0` or `index >= array.length`, it returns `-1`.
5. To reach `return array[index]`, all three must hold simultaneously:
   - `array != null`;
   - `index >= 0`;
   - `index < array.length`.
6. `array` and `index` are local parameters never reassigned here; a Java array's length is immutable after creation.
7. Therefore, on every path **reaching this exact expression**, `array[index]` throws neither `NullPointerException` due to null `array` nor `ArrayIndexOutOfBoundsException` due to an invalid index.

This is a **local proof argument** about **two specific exception types at two specific accesses**, based on Java semantics and the assumption that the executed code matches the inspected version. It **does not** claim the whole system never throws exceptions, has no logic bugs, or returns business-valid values.

### 6.1. CFG Helps Visualize the Proof Path

~~~mermaid
flowchart TD
    E["Entry"] --> A{"array == null?"}
    A -->|Yes| R["return -1"]
    A -->|No| B{"index < 0?"}
    B -->|Yes| R
    B -->|No| C{"index >= array.length?"}
    C -->|Yes| R
    C -->|No| D["return array[index]"]
~~~

Only the `array != null` and valid-index branch reaches node `D`. A data-flow analysis refining state along conditional edges can prove this property if its abstract domain expresses the relevant constraints.

**What must be proven is “every path to node D satisfies the guard,”** not merely “there is a null check somewhere in the file.”

### 6.2. Changing One Character Can Break the Proof

~~~java
static int unsafe(int[] array, int index) {
    if (array == null || index < 0 || index > array.length) {
        return -1;
    }
    return array[index]; // fails when index == array.length
}
~~~

Using `>` instead of `>=` lets the `index == array.length` path slip through. With `array = new int[0]` and `index = 0`, the expression fails.

Hence, a safety proof is a **statement about a very specific piece of code and property**, not a permanent badge attached to the method.

## 7. A Runnable Test Program: Useful Yet Not a General Proof

To distinguish observation from proof, use the standalone Java file below. It tests a finite set of inputs including `null` and arrays of length 0 to 4, with indices from -3 to 7.

~~~java
public final class SafetyEvidenceDemo {
    static int readOrDefault(int[] array, int index) {
        if (array == null || index < 0 || index >= array.length) {
            return -1;
        }
        return array[index];
    }

    static int unsafe(int[] array, int index) {
        if (array == null || index < 0 || index > array.length) {
            return -1;
        }
        return array[index];
    }

    public static void main(String[] args) {
        int cases = 0;
        boolean unexpectedFailure = false;
        boolean foundCounterexample = false;

        for (int length = -1; length <= 4; length++) {
            int[] array = length < 0 ? null : new int[length];

            for (int index = -3; index <= 7; index++) {
                cases++;

                try {
                    readOrDefault(array, index);
                } catch (NullPointerException
                         | ArrayIndexOutOfBoundsException ex) {
                    unexpectedFailure = true;
                }

                try {
                    unsafe(array, index);
                } catch (ArrayIndexOutOfBoundsException ex) {
                    if (!foundCounterexample) {
                        System.out.println(
                            "Counterexample: length=" + length
                            + ", index=" + index);
                        foundCounterexample = true;
                    }
                }
            }
        }

        System.out.println("Test cases: " + cases);
        System.out.println("Unexpected failure in safe method: "
            + unexpectedFailure);
        System.out.println("Found bug in unsafe method: "
            + foundCounterexample);
        System.out.println("Scope: only enumerated inputs; not a proof.");
    }
}
~~~

Run with JDK 11+:

~~~bash
javac SafetyEvidenceDemo.java
java SafetyEvidenceDemo
~~~

Expected output:

~~~text
Counterexample: length=0, index=0
Test cases: 66
Unexpected failure in safe method: false
Found bug in unsafe method: true
Scope: only enumerated inputs; not a proof.
~~~

**Explanation:** the test loop uses 6 choices for `length` (one representing `null` and 5 lengths 0–4) times 11 indices, totaling 66 cases. Finding no errors in `readOrDefault` **is not the general reason to declare it safe**. The stronger reason lies in the **guard/CFG argument** in the previous section.

Conversely, one concrete input `array = new int[0]`, `index=0` suffices as a **counterexample** to the claim “`unsafe` never accesses an array out of bounds.” An accurately replayable counterexample moves us from *suspicion* to an evidenced defect.

## 8. Formal Foundation: Reachable States and Bad States

To understand when an **abstract interpretation** result genuinely proves safety, model two sets:

- `Reach(P, E)`: the set of program states **reachable** when executing program `P` in environment/assumptions `E`.
- `Bad_P`: the set of states violating the chosen safety property.

The proposition to prove is:

\[
Reach(P,E) \cap Bad_P = \varnothing
\]

Yet an analyzer cannot enumerate every concrete state for every Java program. It constructs an **abstract state `A`** and **concretization `γ(A)`**, such that:

\[
Reach(P,E) \subseteq \gamma(A)
\]

This is the **sound over-approximation** requirement: every real state within scope `E` is covered by the abstract model.

If we also prove:

\[
\gamma(A) \cap Bad_P = \varnothing
\]

then it follows that:

\[
Reach(P,E) \cap Bad_P = \varnothing
\]

**That is the core structure of a safety proof via over-approximation.** The abstract set may be larger than the concrete set, yet if even that larger set does not touch bad states, neither can the concrete set.

### 8.1. A Warning from Abstract States Intersecting Bad Is Not Necessarily a Real Bug

Conversely, if:

\[
\gamma(A) \cap Bad_P \neq \varnothing
\]

we **cannot yet** deduce `Reach(P,E)∩Bad_P≠∅`, because states in the intersection may have been created solely by an **overly wide approximation**.

Example:

~~~java
int x;
if (flag) {
    x = 0;
} else {
    x = 2;
}

if (x == 1) {
    reportError();
}
~~~

The concrete value set before `if (x == 1)` is `{0,2}`, yet an **interval** domain may merge them into `[0,2]`, which includes `1`. Pure interval analysis may **fail to prove** the error branch unreachable; that **does not prove** the branch can execute.

An analyzer with a finite-set domain `{0,2}` or one keeping both branches separate can rule out `1` and prove a stronger property. Both can be conservative analyses; their precision differs.

## 9. What Is Soundness, and “Sound” in Which Direction?

**Soundness** is always tied to the **statement a method is designed to guarantee**. In over-approximation-based safety verification, the common meaning is:

> If the checker concludes **SAFE** for property P, that conclusion holds for all behaviors within the published model/assumptions.

A sound analyzer of this kind can **over-warn** (*false positive*): it sees an abstract path to a bad state even when no concrete path exists.

In other contexts, “sound” is sometimes used in the **defect-assertion** direction: emitting a bug only when a real counterexample exists, i.e., never reporting false alarms. That is a different standard, typically applying to checkers backed by feasible execution path evidence.

Therefore, when reading tool documentation:

- Ask **sound with respect to which conclusion?** `SAFE`, `BUG`, or both?
- Ask **sound within which scope?** One method, whole program, an exception set, a library model?
- Ask **under which assumptions?** Accurate classpath, no unmodeled native side effects, which input sources are allowed?
- Ask **how are UNKNOWN states handled?**

Do not quote a marketing phrase “sound analysis” and assume **every finding is a real bug** or **a 0-finding scan proves everything**.

### 9.1. Completeness Also Requires a Convention

*Completeness* can be stated differently depending on the goal:

- A **bug finder** is complete for a defect class/model if whenever a defect of that class exists, it finds it.
- A **verifier** is complete within a defined domain/logic if every property that is genuinely true in that scope can be proven by it (assuming the algorithm terminates).

**Soundness and completeness are not absolute labels**; one must state the program class, property type, and assumed semantics.

In sufficiently general problems on Turing-complete programs, no automatic algorithm both decides accurately and always terminates for **all** non-trivial semantic properties. This is one reason tools must use approximations, bound scope, or allow `UNKNOWN` outcomes.

## 10. False Positives and False Negatives: Do Not Confuse with Strong/Weak Alerts

For a specific defect property (such as `NullPointerException` at line L), we have the table:

| Reality Under Model | Tool Reports “Possible Bug” | Tool Reports Nothing |
|---|---|---|
| Real path violates P | **True positive**, if finding matches defect type | **False negative** if the rule ought to detect it |
| No real path violates P | **False positive** if it still warns | **True negative** within scope of P |

These concepts depend on **knowing ground truth**; for large systems, ground truth can be very hard to establish. An un-reproduced warning is **not automatically** a false positive. A non-warned case is **not automatically** a true negative.

### 10.1. Why Do Conservative Analyses Easily Produce False Positives?

Example:

~~~java
static void handle(boolean enabled) {
    if (enabled && !enabled) {
        dangerous();
    }
}
~~~

If an analyzer ignores correlation between the two sides, it may retain the branch calling `dangerous()` in the abstract CFG. In reality, for the same local `enabled`, the condition cannot simultaneously be true and false.

An **over-approximate** analyzer can emit a warning even though the branch is infeasible. Expanding the domain, adding path sensitivity, or using an SMT solver lets the tool prove that branch eliminated.

### 10.2. Why Are False Negatives Especially Dangerous?

Consider a resource-leak rule that ignores **exceptional edges**:

~~~java
InputStream stream = open();
consume(stream);  // may throw IOException
stream.close();
~~~

If `consume` throws an exception and there is no `finally`/`try-with-resources`, the `close()` call can be skipped. If the tool examines only normal flow and concludes “always closed,” it can miss a leak path.

To avoid false negatives, a safety analysis must accurately model all relevant edges (including exceptional control flow) and must not **assume** a library call is harmless without evidence.

### 10.3. Neither “Many Warnings” Nor “Few Warnings” Is Always Better

An overly conservative analysis can emit many warnings and burden review; an unsound analysis can stay silent despite real defects. Evaluate **precision, recall/coverage, speed, explainability, and property class** instead of looking solely at finding counts.

## 11. Three Result States: SAFE, UNSAFE, and UNKNOWN

A clear verification system can typically express:

| Status | Appropriate Meaning |
|---|---|
| **SAFE / PROVEN** | No state violates P within model/assumptions, based on a sound proof |
| **UNSAFE / COUNTEREXAMPLE** | Found a feasible execution path violating P, provided the tool validates counterexamples |
| **UNKNOWN / INCONCLUSIVE** | Neither proved P nor found a credible counterexample within verification scope |

Idealized example outputs:

~~~text
Property: No ArrayIndexOutOfBoundsException at SafeArrayAccess:line L
Scope: method readOrDefault; Java int[] semantics
Assumptions: local parameters unchanged; complete CFG
Result: SAFE
Evidence: null guard and index constraints dominate dereference
~~~

Or:

~~~text
Property: no SQL injection in repository package
Scope: analyzed source/bytecode; selected framework models
Result: UNKNOWN
Reason: reflective call target unresolved
~~~

Emphasis: **Not every tool provides these exact three labels**. Many linters only output findings without operating as checkers proving P. If a linter prints “0 warnings,” one must not **silently convert** the output into `SAFE`.

### 11.1. A Warning May Only Mean “P Is Not Yet Proven”

In an over-approximation analysis, a “may be null” warning can mean:

> “The analyzer has not ruled out the possibility of null at this location.”

It is **not necessarily** the conclusion:

> “We found a concrete input causing this line to throw `NullPointerException`.”

This difference determines triage: look for **path evidence**, check feasibility, and inspect whether a join point lost information.

## 12. An UNKNOWN Result Is Not a Meaningless Failure

A checker may return `UNKNOWN` due to:

- Exhausted time or memory;
- Loop/recursion depth bounds;
- Unmodeled reflection, JNI/native methods, proxies, or callbacks;
- Missing classpath or bytecode of a callee;
- Overly broad points-to sets preventing proof that a path to a sink is infeasible;
- Interval domains losing correlations across multiple variables;
- Widening producing overly broad bounds that narrowing does not restore sufficiently;
- SMT solver returning “unknown” for a formula/theory;
- Analysis intentionally skipping a property to prioritize IDE speed.

**UNKNOWN is useful information about evidence limits.** It should trigger appropriate action: add models, raise budgets if needed, add tests, perform code review, or adjust rules—rather than defaulting to pass.

### 12.1. The Scope Proven Safe May Be Smaller Than the Whole Program

A checker might establish:

~~~text
SAFE:
- no null dereference in method A under precondition X
UNKNOWN:
- potential resource leak in method B due to native callee
UNSCANNED:
- module C excluded
~~~

When summarizing, one **cannot** write “whole program SAFE.” Preserve the **property, conditions, analysis unit, and uncovered areas**.

## 13. Impact of CFG, Data Flow, and Abstract Interpretation

A safety analysis typically combines several components:

1. **CFG:** shows possible control paths and early exits via `return`, `throw`.
2. **Data flow:** propagates variable, field, heap, and exception information along control paths.
3. **Abstract domain:** selects tracked properties, such as `NULL/NON_NULL/MAYBE_NULL`, numeric intervals, or taint.
4. **Join/meet:** combines information from multiple paths and refines along guards.
5. **Fixed-point iteration:** resolves dependencies caused by loops/recursion.
6. **Interprocedural analysis:** tracks actuals/formals, returns, heap effects, and call graphs.
7. **Property checker:** checks whether abstract states at a sink/dereference intersect the violation set of P.

Diagram:

~~~mermaid
flowchart TD
    S["Java source / bytecode"] --> C["CFG + call graph"]
    C --> D["Abstract data flow / fixed point"]
    D --> A["Over-approximation A"]
    A --> Q{"A intersects Bad_P?"}
    Q -->|No| V["SAFE for P if model sound"]
    Q -->|Yes| W["Suspicious abstract path exists"]
    W --> R{"Feasible counterexample confirmed?"}
    R -->|Yes| U["BUG / UNSAFE"]
    R -->|No| N["WARNING or UNKNOWN"]
~~~

A checker can emit a warning right at `W` without verifying feasibility at `R`. That output may carry *false positives*, yet remains a reasonable choice to avoid missing dangerous bugs.

### 13.1. Widening and Narrowing Can Change Provability

~~~java
int i = 0;
while (i < 100) {
    i++;
}
if (i > 100) {
    reportError();
}
~~~

An interval analysis using coarse widening might hold `[0,+∞]` at loop head, then `[100,+∞]` at loop exit. It **has not proven** `i > 100` infeasible.

If sufficiently accurate narrowing recovers `[0,100]` at loop head, the exit branch can be refined to `[100,100]`, pruning `i > 100`.

Yet **failing to prove due to an overly wide abstract domain does not mean the program has a bug**. Conversely, claiming SAFE requires ensuring narrowing never drops real states.

## 14. Which Assumptions Does Java Code Verification Depend On?

A proof result can be very strong, yet only within an **execution model**. Check at least:

| Component | Essential Question | Risk When Mis-modeled |
|---|---|---|
| **Source/bytecode** | Is the deployed build version the one verified? | Proving the wrong version |
| **JDK and Java spec** | Are overflow, short-circuiting, and exceptions accurate? | Wrong bounds or path conclusions |
| **Classpath/module path** | Are all libraries present at the right versions? | Wrong callee or missing behavior |
| **Dynamic dispatch** | Are overrides and interface targets covered? | Missing a buggy implementation |
| **Reflection/proxies/DI** | How are dynamic call targets handled? | Missing call-graph edges or overly wide |
| **Native/JNI** | What are heap, I/O, and exception side effects? | Wrongly treating calls as harmless |
| **Aliasing/heap** | Which references share objects? | Wrong strong updates, missed taint |
| **Concurrency** | Are threads, happens-before, and sync modeled? | False claims about shared state |
| **External input** | Are input preconditions enforced? | Proof built on false runtime assumptions |
| **Framework/lifecycle** | Are entry points and callbacks covered? | Missing bug-triggering paths |
| **Suppressions/exclusions** | Which parts are excluded from reports? | Confusing “unscanned” with “safe” |
| **Resource limits** | Are timeouts, depths, memory, and cutoffs disclosed? | Confusing partial results with final conclusions |

### 14.1. Precondition-Based Proofs Hold Only When Preconditions Hold

Example:

~~~java
static int firstCharacterLength(String value) {
    return value.length();
}
~~~

If the verifier assumes `value != null`, it can prove no null dereference occurs **under that assumption**. Yet from a caller:

~~~java
firstCharacterLength(null);
~~~

if the precondition is not enforced, the real program still crashes. A modular verification system must **check that callers satisfy callee contracts**, or restrict conclusions strictly to callers satisfying the precondition.

Never omit the line “Assumption: input non-null” when presenting a “PROVEN SAFE” result.

## 15. Security Example: SQL Injection and Proof Limits

Consider the program:

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

class RawRepository {
    void findByName(Connection db, String untrustedName)
            throws SQLException {
        String sql =
            "SELECT id FROM users WHERE name = '" + untrustedName + "'";

        try (Statement st = db.createStatement()) {
            try (var rows = st.executeQuery(sql)) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}
~~~

A method-only taint analyzer may see a **parameter** entering an SQL string without knowing whether that parameter **actually** comes from an untrusted request. An interprocedural analyzer can trace data from a controller/web framework to `RawRepository.findByName` and identify the source.

To report risks credibly, a tool needs:

- **Source** models (user input, request parameters, files, or external data);
- Data flow through arguments, locals, fields, returns, and string concatenation;
- **Sink** model `java.sql.Statement.executeQuery(String)`;
- A call graph sufficiently covering call paths to the sink;
- Recognition of sanitizers/protections matching the **SQL context**;
- Reachability checking on paths, if required by the rule.

### 15.1. Zero SQL Injection Findings Can Have Three Very Different Meanings

1. **Rule did not run** or framework/sources were unmodeled → silent report with no guarantee.
2. **Rule ran and found no source-to-sink path** in examined scope → no bug found; paths may still be missed due to reflection, taint transfers, or input models.
3. **Soundly verified a specific data property** across the entire defined scope, including libraries and call paths → can conclude that property holds under assumptions, without implying the whole app has no other vulnerabilities.

### 15.2. What Does `PreparedStatement` Improve?

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

class ParameterizedRepository {
    void findByName(Connection db, String name) throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";

        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1, name);

            try (var rows = ps.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}
~~~

In this method, `name` is **bound as a data value**, not concatenated directly into SQL syntax. This is an important mitigation against SQL injection from **that parameter value**.

Even so, concluding “no SQL injection across the entire application” also requires checking other SQL statements, dynamic SQL in table/column names, other APIs, queries built before call sites, and unmodeled input sources. **One proper fix in one function does not prove system-wide security.**

## 16. Distinguishing Static Results from Dynamic Evidence

Two kinds of evidence must be read properly:

**Concrete counterexample:**

~~~text
array.length = 0
index = 0
exception = ArrayIndexOutOfBoundsException
reproducible = yes
~~~

If the execution path is feasible and reproducible, that is proof of violating the stated property. One need not prove “all inputs fail”; **a single** counterexample suffices to refute “never fails.”

**Potentially buggy abstract path:**

~~~text
abstract index = [0, +infinity)
abstract array length = [0, 10]
possible index >= array length
concrete witness = not established
~~~

This state shows the analysis has not eliminated the risk, yet **has no concrete input**. Turning it into a confirmed bug requires feasibility checking or additional evidence.

### 16.1. Counterexample-Guided Abstraction Refinement (CEGAR)

A common conceptual workflow is:

1. Use a coarse abstract model to check P.
2. If **no bad states** exist in the model, conclude SAFE within sound scope.
3. If an abstract path leads to Bad, check whether that path is **feasible**.
4. If feasible, report a real counterexample.
5. If infeasible, **refine the model** to eliminate the spurious path and re-check.
6. If resources run out before concluding, return UNKNOWN instead of claiming SAFE.

~~~mermaid
flowchart TD
    A["Abstract model"] --> B{"Reach Bad in model?"}
    B -->|No| S["SAFE if over-approximation sound"]
    B -->|Yes| C{"Path to Bad feasible?"}
    C -->|Yes| U["UNSAFE with counterexample"]
    C -->|No| R["Refine abstraction"]
    R --> A
    C -->|Undetermined| N["UNKNOWN"]
~~~

**CEGAR does not guarantee always terminating or solving every general program.** It provides a way to reduce *false positives* caused by overly broad abstractions.

## 17. Fundamental Limits That Cannot Be Ignored

### 17.1. General Problems Are Not Always Decidable

For programs expressive enough to simulate general computation, many problems of determining all runtime behaviors accurately are **undecidable** in general. That is why practical tools must choose:

- Restricting the program/property class;
- Using sound over-approximations that may over-warn;
- Using under-approximations to find real bugs while possibly missing others;
- Using timeouts and `UNKNOWN` states;
- Combining these approaches.

Do not expect a general static analysis tool to simultaneously always terminate, prove every safe program safe, and find every defect with zero false positives.

### 17.2. A Guaranteed Property Does Not Equal All Business Requirements

A method may throw zero exceptions yet return the wrong amount, miscalculate tax, violate access permissions, or corrupt data. If “business result correctness” is not specified, there is nothing to prove in that respect.

### 17.3. Soundness of Tool and Model Is Also an Assumption

Verification evidence produced by a system depends on the correctness of **the analysis, implementation, libraries, JVM model, and environment assumptions**. Some systems emit certificates/proof artifacts for an independent checker to verify; this can shrink the **trusted computing base** without automatically eliminating environment or specification bugs.

## 18. Building a “Result Contract” for an Analysis Run

Instead of reporting only “PASS,” store enough metadata for readers to judge how strong the evidence is.

Illustrative sample:

~~~yaml
analysis_result:
  tool: ExampleAnalyzer
  version: "<actual version>"
  artifact: "build/classes/java/main"
  language: Java
  jdk: "<actual JDK>"
  rules_enabled:
    - nullness
    - array-bounds
  scope:
    packages:
      - "com.example.service"
    exclusions: []
  result:
    finding_count: 0
    proof_status: "NOT_CLAIMED"
    analysis_complete: true
  assumptions:
    - "Library models are accurate for analyzed calls"
  limitations:
    - "Reflection targets not fully modeled"
~~~

This is an **illustrative format proposed by this lesson**, not an official schema of any tool. In real reports, replace placeholders with measured data; set `analysis_complete: true` only if the tool genuinely confirmed completion of its configured workload.

If a proof exists, add:

~~~yaml
verification:
  property: "no null dereference at SafeArrayAccess.readOrDefault"
  result: "SAFE"
  scope: "specified method and call assumptions"
  method: "sound over-approximate data-flow reasoning"
  evidence: "guards exclude null and invalid indexes"
  assumptions_checked: true
~~~

Never automatically fill in `SAFE` merely because the report file has zero findings.

### 18.1. Minimum Information When Reviewing a Warning

An ideal static analysis ticket answers:

- Which rule, which version, which property?
- Which source location and corresponding bytecode artifact?
- Data source, call path, abstract state, or witness?
- Assertion level: **confirmed bug**, **potential bug**, or **unproven safety**?
- Assumptions on classpath, framework, sanitizers, entry points, threads, and heap?
- Was a real path confirmed or does it exist only on the abstract CFG?
- Action: fix code, refine model, add tests, or documented suppression?

## 19. IDEs, Builds, and CI: Interpreting Results at the Right Level

In practice, these environments have different goals and capabilities.

| Environment | Typical Priority | Limits to State | Appropriate Result Phrasing |
|---|---|---|---|
| **IDE** | Fast feedback while coding | Incomplete code, temporary missing dependencies or models | “No warnings seen in current analysis” |
| **Build** | Analyzing artifacts with clearer classpath | Only configured rules/scope; may lack runtime behavior | “0 findings under ruleset on this build” |
| **CI** | Reproducibility, baselines, quality gates | Timeouts, exclusions, new-finding gates, shifting coverage | “Gate PASS: no new findings at blocked levels” |
| **Formal verifier** | Proving defined properties | Models, assumptions, solvers, timeouts, coverage | “SAFE/UNSAFE/UNKNOWN for P under assumptions E” |

Tools like Checkstyle, PMD, Error Prone, SpotBugs, and specialized security analyzers have **different modeling depths and rulesets**; do not assume they all deliver sound proofs for every Java property.

### 19.1. Designing a Quality Gate Without Equating It to Proof

A useful CI policy can:

1. Require the tool to return a **success** status and ensure target artifacts exist.
2. Confirm **ruleset, exclusions, baseline, and JDK/dependencies**.
3. Separate **new findings**, **existing findings**, and **suppressed findings**.
4. Block merges when quality defects exceed configured thresholds.
5. Record **analysis incomplete/timeout/UNKNOWN** separately, never treating it as “0 bugs.”
6. Attach **PROVEN** to a property only when supported by a checker and verified assumptions.

A quality gate is a **risk-acceptance policy** and operational standard; it is not a theorem about application safety.

### 19.2. Example of Three Distinct Messages for the Same Module

~~~text
1. LINTER PASS:
   0 displayed findings for configured rules.
   Not a proof of absence of defects.

2. BUG SEARCH COMPLETED:
   0 feasible counterexamples found within configured bounds.
   Behaviors outside bounds not established.

3. PROPERTY VERIFIED:
   No NullPointerException at method M, expression E.
   Over-approximation sound under assumptions A.
   Result: SAFE for this property and scope.
~~~

Writing clearly like this helps engineers, reviewers, and risk owners **avoid over-interpreting** a zero.

## 20. Checklist for Evaluating a “Safe” Claim

Before accepting “this module is safe,” ask:

1. **Safe with respect to which property?** Nullness, bounds, resources, SQL injection, authorization, or business correctness?
2. **Which scope?** A line, method, module, repo, all entry points, or whole system?
3. **Which inputs and environment?** Preconditions, classpath, JDK, assumptions on native/reflection/concurrency?
4. **Which method?** Testing, fuzzing, bounded search, linter, over-approximate static analysis, or formal verifier?
5. **Is there a soundness guarantee?** Sound for SAFE conclusions or only for bug witnesses?
6. **Are there limits?** Depth, time, memory, path caps, models, unknown targets?
7. **Did the run complete?** Success, partial, timeout, or `UNKNOWN`?
8. **What is the evidence?** Reproducible trace, invariants, proof artifact, summary, or finding report?
9. **Are anything suppressed/baselined/excluded?** Those parts do not count as proven.
10. **What remains unknown?** Need extra tests, manual review, or revised assumptions?

If an important answer is missing, **downgrade the claim** rather than defaulting to “SAFE.”

## 21. Self-Check Exercises

### Exercise 1 — Zero Findings in CI

A pipeline logs:

~~~text
SpotBugs: 0 new warnings
Existing baseline: 45 warnings
Modules excluded: legacy-adapter
Build: SUCCESS
~~~

**Question:** Can the entire repository be declared bug-free? Rewrite a more accurate conclusion sentence.

### Exercise 2 — Are Tests a Proof?

A method accepts any `int` value; you test 100,000 numbers with zero division-by-0 errors.

**Question:** Can one state “division by 0 is impossible”? What information is needed for a general proof?

### Exercise 3 — Guards and Array Bounds

~~~java
static int get(int[] a, int i) {
    if (a == null || i < 0 || i >= a.length) {
        return 0;
    }
    return a[i];
}
~~~

**Question:** What can be reasoned about `a[i]` on paths reaching the second `return`? Does that claim cover every other exception type in the application?

### Exercise 4 — Is an Abstract Warning a Counterexample?

A tool infers `x∈[0,2]` and warns “`x==1` may occur,” while source code only assigns `x=0` or `x=2`.

**Question:** Has a real bug been found? What could a different abstract domain prove?

### Exercise 5 — Bounded Search

A solver checks every path of length at most 25 steps in the model and finds no violations.

**Question:** What is the strongest valid conclusion? What else is needed to prove for all lengths?

### Exercise 6 — SAFE Under Precondition

A checker proves method `use(s)` never dereferences null under condition `s != null`.

**Question:** If a caller passes `null`, does “use is safe” still hold? Who must check the precondition?

### Exercise 7 — SQL Injection

A security tool returns 0 findings in the repository package, yet sources were not configured for a new HTTP framework and unresolved reflection calls exist.

**Question:** Is this “no warnings,” “no bugs found,” or “proven safe”? What must be improved to strengthen evidence?

### Exercise 8 — Unknown and CI

A static verifier times out checking resource leaks yet CI prints `PASS` because there are no findings.

**Question:** What is the error in interpreting the result? Which status should be displayed?

### Exercise 9 — True Positive or False Positive?

A tool reports `NullPointerException` at `name.length()`. A reviewer verifies every path to it passes through guard `if (name == null) return;`, and local `name` is never reassigned.

**Question:** Why might the finding be a false positive? Which assumptions must be checked before suppressing?

### Exercise 10 — Scope of a Proof

A checker proves no `ArrayIndexOutOfBoundsException` occurs inside a byte-array processing method.

**Question:** What can **not** be inferred regarding SQL injection, deadlocks, resource leaks, or data correctness?

### Suggested Answers

1. **No.** Accurate sentence: “Build succeeded; zero **new** SpotBugs warnings relative to baseline/ruleset on scanned modules; 45 warnings remain in baseline and `legacy-adapter` was excluded.”
2. **No.** Tests only show no errors on executed inputs. A general proof requires specifying the division, preconditions, control flow, and an argument/verification covering all valid inputs.
3. On paths to `a[i]`, `a != null`, `0≤i<a.length`; thus at that expression neither `NullPointerException` from null `a` nor `ArrayIndexOutOfBoundsException` from the index occurs. Does not imply the rest of the application has no other errors.
4. **Not yet.** Interval `[0,2]` includes 1 due to approximation. Value-set domain `{0,2}` can rule out `x==1` and prove the branch infeasible.
5. One can state “no violations within the 25 fully modeled steps.” Extending beyond the bound requires invariants/induction, state-coverage proofs, or other general verification.
6. The conclusion holds only **under precondition `s!=null`**. Callers or a contract system must prove the precondition is satisfied at each call site (or the callee must have a suitable guard).
7. This is primarily **no findings** under an incomplete model, not a proof. Framework source models, reflective call graphs, taint transfers, sinks, and completion checks are needed.
8. Timeout is **UNKNOWN / INCOMPLETE**, not “no bugs found” in the completed sense, and certainly not SAFE. CI must report this status separately and enforce an explicit fail/warn policy.
9. A guard eliminates the `null` branch before dereference, making the null path unreachable; the tool may have merged states or ignored early returns. Check exact CFG, variable mutations, calls/aliasing, scanned source/bytecode, and environment. With an unreassigned local, evidence can be strong.
10. An array-bounds proof for **that method and model** does not cover other properties. SQL injection, deadlocks, resource ownership, and business correctness must be specified and verified separately.

## 22. Summary

**Three phrasings to distinguish:**

- **No warnings:** an **event in tool output** after configuration/filtering; by itself it does not prove bug absence.
- **No bugs found:** a **negative search outcome** within the inspected scope; does not automatically extend to all inputs/paths.
- **Safety proof:** a **logical conclusion for property P**, built on a sound method and defined assumptions; does not prove any other properties.

In static analysis based on **over-approximation**, the key condition is: **concrete states lie inside the abstract set, and the abstract set does not intersect bad states**. If there is an intersection, it may merely be a spurious abstraction path; if timeouts or missing models occur, return **UNKNOWN** or restrict the conclusion.

When reading a Java report or designing a quality gate, always ask:

> **“What did the tool fail to warn about, within what scope did it find no counterexamples, or which property did it actually prove — under which assumptions?”**

A clear answer to that question matters far more than a standalone “0 warnings” number.
