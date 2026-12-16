# Creating Regressions for Both False Positives and Previously Missed Defects

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **regression testing of a static analysis tool** from **regression testing of application behavior** after fixing a Java bug.
- Build two symmetric fixture types: code that is **safe yet was previously falsely warned on** must receive no matching finding; code that is **genuinely buggy yet was previously missed** must receive the matching finding.
- Specify the **property/rule**, preconditions, input scope, path, location, evidence level, and **oracle** before labeling a false positive (FP) or false negative (FN).
- Write Java/JUnit tests proving a concrete counterexample or a minimal safe case, without confusing running tests with running the analyzer itself.
- Design an **analyzer test suite** with expectations keyed by rule ID, method/location, and path, avoiding comparing only total warning counts or brittle snapshots.
- Use cases covering **lost branch correlation, heap/aliasing, `int` overflow, interprocedural calls, and untrusted data** to test mismatches in both directions.
- Handle regressions when rules, dependencies, JDK, bytecode, scope, baselines, or CI configs change, and distinguish **completed checks** from **skipped/timed-out/UNKNOWN** runs.
- Structure quality gates with **positive controls** and **negative controls** so defects never "vanish" simply because a rule was disabled or files were skipped.

This lesson belongs to the **False Positives and Negatives** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module studies static analysis of Java source code and bytecode via control flow, data flow, abstract interpretation, defect and security rules, false positive identification, and integrating tools into IDEs, builds, and CI. Whenever a warning is resolved or a previously missed bug is discovered, an important practice is **turning that discovery into automated tests** so future analyzer or configuration updates do not repeat the mistake.

> **Principle:** Do not write tests proving only "the analyzer no longer warns falsely"; you must also have tests proving "the analyzer still warns accurately on real bugs." Both directions verify **precision** and **detection capability**, preventing a disabled rule from inadvertently passing as "zero false positives."

## 1. "Regression" Has Two Distinct Targets Here

The word *regression* easily causes confusion because at least two systems require testing.

| Regression Target | What Must Be Protected | Example |
|---|---|---|
| **Java application** | A fixed bug **does not reappear** in user-facing behavior | After handling `null`, valid calls no longer throw NPE |
| **Analyzer / rule** | A verified analysis result **does not degrade** when upgrading tools, tuning models, or changing profiles | Safe snippet triggers no NPE warning; buggy snippet still warns |
| **IDE/build/CI integration** | Configuration and scan scope are preserved; reports are collected completely | Rule stays enabled, fixture files stay included, jobs do not silent-skip |
| **Triage workflow** | A finding's label and evidence remain re-verifiable | Record rule ID, scope, path, artifact, classification rationale |

**Example:** A checker previously warned of NPE on a provably safe line. The team updates the analysis algorithm to silence it. Without tests **on real-NPE cases**, a flawed change could stop the checker from reporting **all** NPEs. FPs then drop to 0 while FNs spike dramatically.

Conversely, after fixing a false negative by "widening all possibilities," the checker might warn on infeasible paths. Every fix should therefore come with **a pair or discriminating group of cases**.

## 2. True/False Finding Conventions Must Be Defined

Suppose we define a rule `R` and a set of test cases `U`.

- `D\subseteq U`: cases **genuinely violating `R`** under the stated semantics and input scope.
- `A\subseteq U`: cases where the analyzer **emits warning `R`**.

Then:

\[
TP=A\cap D,\quad FP=A\setminus D,
\]

\[
FN=D\setminus A,\quad TN=U\setminus(A\cup D).
\]

| Real Violation Under `R`? | Analyzer Warns? | Classification | Proper Regression Expectation |
|---|---|---|---|
| Yes | Yes | True positive (TP) | **Keep warning**, exact rule/location |
| No | Yes | False positive (FP) | **No warning** after FP fix |
| Yes | No | False negative (FN) | **Must warn** after FN fix |
| No | No | True negative (TN) | **Continue not warning** |

Here **positive** means *analyzer emits finding*, and **negative** means *no finding emitted*. Do not equate "positive test" with "good code." A **positive fixture** for an NPE rule is typically a **Java snippet that genuinely has an NPE**.

### Identify the Rule Before Determining Ground Truth

A snippet:

```java
static int unusedAssignment() {
    int x = 10;
    x = 20;
    return x;
}
```

has a **dead store** at `x=10`. An `UNUSED_ASSIGNMENT` warning can be **true** even though the program has no functional failure. If the checked rule targets "assignment overwritten without being read," do not label it FP merely because "it doesn't crash at runtime."

Conversely, a `POSSIBLE_NULL_DEREFERENCE` rule requires a **feasible path** making the receiver null at the dereference (within rule scope). Spurious paths from approximation do not suffice to assert a runtime NPE.

**Requirement for a good oracle:** an explicit specification of the **property, inputs, Java semantics, detection site, and warning interpretation**.

## 3. Sketching the Fixture Set: Keep Safe and Buggy Cases Side by Side

A **fixture** is a code snippet or small Java project written to test a specific analyzer property. A minimal regression set for one fix can include:

1. **Historical FP case:** safe program that previously triggered a false warning; new expectation is **no finding from that rule at that location**.
2. **Historical FN case:** genuinely buggy program previously missed; new expectation is **a finding from that rule at that location**.
3. **TP control case:** obvious defect catching disabled rules or skipped analyzer runs.
4. **TN control case:** obvious safe case catching overly broad models.
5. **Boundary variants:** tweaking conditions, aliasing, callers, or numeric types to cleanly separate safe from hazardous cases.

An expectation diagram:

```text
               New analyzer version
                         |
             +-----------+-----------+
             |                       |
        Safe fixture            Buggy fixture
       (historical FP)         (historical FN)
             |                       |
         NO finding             FINDING R
             |                       |
      checks precision       checks detection
             +-----------+-----------+
                         |
              Scope, rule, and job
                  all complete?
                         |
                   PASS / FAIL
```

**Never keep only a safe fixture.** If the rule is disabled, it will always pass a "no warnings" test. Control fixture pairs verify the analyzer is still actively checking.

## 4. Classic False Positive Case: Loss of Branch Correlation

Consider:

```java
final class GuardCorrelation {
    static int safe(boolean useFallback) {
        String value = useFallback ? null : "ready";
        if (useFallback) {
            return 0;
        }
        return value.length(); // No NPE from null value.
    }
}
```

Per-input analysis:

| `useFallback` | `value` | Path | Outcome |
|---|---|---|---|
| `true` | `null` | Early return at `if` | 0; no dereference |
| `false` | `"ready"` | Reaches `value.length()` | 5; non-null receiver |

Before `value.length()`, the path condition includes:

\[
PC=(useFallback=false).
\]

From the initial assignment:

\[
useFallback=false\Longrightarrow value=\text{"ready"}.
\]

Hence:

\[
PC\land(value=null)=\mathrm{UNSAT}.
\]

An analyzer **merging both branches** before evaluating `if` may see `value=MAYBE_NULL` and report NPE at `length()`, even though `value=null` **never reaches that call**. That is a **false positive** if the rule asserts a feasible null dereference path.

### What Must the Regression Protect?

- **Input:** the intact `safe` method with both correlated branches.
- **Oracle:** zero `POSSIBLE_NULL_DEREFERENCE` findings at `value.length()`.
- **Explanation:** the guard eliminates the path holding null.
- **Control:** a variant flipping the guard to genuinely cause NPE must warn.

Never "fix" this case by adding `Objects.requireNonNull(value)` right before `length()` just to silence the scanner. That **masks the analyzer flaw**, stopping the regression from testing branch-correlation tracking.

### Genuinely Buggy Variant Differing Only in Condition

```java
static int unsafe(boolean useFallback) {
    String value = useFallback ? null : "ready";
    if (!useFallback) {
        return 0;
    }
    return value.length(); // NPE when useFallback == true.
}
```

If after fixing the FP in `safe`, the checker drops the warning in `unsafe` too, it **overfit to a syntactic pattern** instead of reasoning about path conditions.

## 5. Classic False Negative Case: Lost Heap Aliasing

Consider the Java class:

```java
final class Box {
    String text;

    Box(String text) {
        this.text = text;
    }
}

final class AliasRegression {
    static int realBug() {
        Box first = new Box("ready");
        Box second = first;
        second.text = null;
        return first.text.length(); // Genuine NPE.
    }
}
```

`first` and `second` reference **the same object**:

```text
first  -----+
            v
           [Box #1] --text--> "ready"
            ^
second -----+

second.text = null
           [Box #1] --text--> null

first.text.length() -> NullPointerException
```

If the analyzer treats `second.text` as a separate location from `first.text`, it may infer `first.text=NON_NULL` and **stay silent**: a **false negative** for the null-dereference rule.

### What Information Must the Regression Check?

- **Input:** alias assignment `second = first` and write through `second.text`.
- **Oracle:** `POSSIBLE_NULL_DEREFERENCE` present at `first.text.length()`.
- **Runtime proof:** calling `realBug()` throws `NullPointerException`.
- **Discrimination:** a case with two separate objects must **not** warn due to the same write.

Safe variant:

```java
static int independentObjects() {
    Box first = new Box("ready");
    Box second = new Box("other");
    second.text = null;
    return first.text.length(); // 5.
}
```

The symmetric analyzer flaw is **falsely merging two distinct `new` objects**, causing an FP in `independentObjects`. Thus a strong fixture group pairs **must-alias** (ensure warning) with **no-alias** (no warning).

## 6. Self-Contained Java Fixture Suite for Both Regression Directions

For reuse in this lesson, both directions can live in one illustrative class. This is ordinary Java independent of any specific analyzer API:

```java
final class AnalyzerRegressionFixtures {
    static int safeCorrelation(boolean flag) {
        String value = flag ? null : "ready";
        if (flag) {
            return 0;
        }
        return value.length(); // EXPECT-NO-WARN: NULL_DEREFERENCE
    }

    static int unsafeCorrelation(boolean flag) {
        String value = flag ? null : "ready";
        if (!flag) {
            return 0;
        }
        return value.length(); // EXPECT-WARN: NULL_DEREFERENCE
    }

    static final class Box {
        String text;
        Box(String text) { this.text = text; }
    }

    static int unsafeAlias() {
        Box first = new Box("ready");
        Box alias = first;
        alias.text = null;
        return first.text.length(); // EXPECT-WARN: NULL_DEREFERENCE
    }

    static int safeNoAlias() {
        Box first = new Box("ready");
        Box other = new Box("other");
        other.text = null;
        return first.text.length(); // EXPECT-NO-WARN: NULL_DEREFERENCE
    }

    static int repairedAlias() {
        Box first = new Box("ready");
        Box alias = first;
        alias.text = null;
        String snapshot = first.text;
        return snapshot == null ? 0 : snapshot.length();
        // EXPECT-NO-WARN: NULL_DEREFERENCE
    }
}
```

**Comments `EXPECT-WARN` and `EXPECT-NO-WARN` are a hypothetical test-suite convention**, not annotations or directives automatically understood by arbitrary Java analyzers. The test harness must **parse and match expectations** or define an equivalent manifest.

Expected outcome group:

| Method | Does Running Java NPE on Null Receiver? | Expectation for `NULL_DEREFERENCE` Rule |
|---|---|---|
| `safeCorrelation` | No, for both `boolean` values | **0 findings** at dereference |
| `unsafeCorrelation` | Yes, when `flag=true` | **Finding present** at dereference |
| `unsafeAlias` | Yes, parameterless | **Finding present** |
| `safeNoAlias` | No | **0 findings** |
| `repairedAlias` | No, guarded before dereference | **0 findings** |

For a "possible NPE" rule, expecting **finding present** does not mean every call fails: `unsafeCorrelation(false)` returns 0 without throwing. **At least one valid path** causing NPE suffices.

## 7. Separating Java Behavior Tests from Detector Tests

We can write JUnit Jupiter 5 tests to verify **runtime behavior of fixtures**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class AnalyzerRegressionFixturesRuntimeTest {
    @Test
    void safeBranchNeverDereferencesNull() {
        assertEquals(0, AnalyzerRegressionFixtures.safeCorrelation(true));
        assertEquals(5, AnalyzerRegressionFixtures.safeCorrelation(false));
    }

    @Test
    void realCounterexamplesThrow() {
        assertThrows(
            NullPointerException.class,
            () -> AnalyzerRegressionFixtures.unsafeCorrelation(true)
        );
        assertThrows(
            NullPointerException.class,
            () -> AnalyzerRegressionFixtures.unsafeAlias()
        );
    }

    @Test
    void independentAndRepairedCasesAreSafe() {
        assertEquals(5, AnalyzerRegressionFixtures.safeNoAlias());
        assertEquals(0, AnalyzerRegressionFixtures.repairedAlias());
    }
}
```

This is **evidence testing**:

- `safeCorrelation` takes a `boolean` with only two values; with no external state, the test covers the method's entire input domain.
- `assertThrows` proves a real error path in the buggy methods.
- `repairedAlias` illustrates a fix contract: when `text=null`, return 0. In real projects, define the **expected outcome** before choosing a fallback value.

**Yet this JUnit test does not test the analyzer.** If the analyzer is turned off completely, every JUnit test still PASSES. To create regressions for FPs/FNs, you must have a **step running the scanner and comparing findings against the oracle**.

### Two Complementary Test Layers

```text
     Fixture Java code
          /       \
         v         v
   Runtime tests   Analyzer tests
     (JUnit)        (rule/flow)
         |              |
    Real bug?       Right warning?
         \              /
          v            v
       Cross-checked evidence
```

In a fixed production application, regression tests ideally verify **correct post-fix behavior**. In an analyzer test suite, **keeping intentionally buggy fixtures** is essential to measure detection capability.

## 8. Oracles for Analyzers: Not Merely "How Many Warnings"

An **oracle** is the rule defining expected results. For analyzers, a weak oracle like:

```text
expected_findings_total = 2
```

is insufficient. If the checker misses two real bugs yet emits two false warnings elsewhere, the total is still 2.

A stronger oracle constrains:

1. **Rule ID or rule family** tested.
2. **Fixture/method scope** where findings must appear or be absent.
3. **Location/expression** flagged, ideally via anchors more durable than line numbers.
4. **Flow kind**, if applicable, such as receiver nullness or source→sink.
5. **Run completion status:** analyzer actually processed the fixture.
6. **Configuration version** so rule semantics do not silently drift.

### Example Expectation Manifest (Harness-Defined Format)

```yaml
# This is a sample oracle, NOT a standard config for any product.
suite: "java-nullness-regression"
rule: "NULL_DEREFERENCE"
source: "AnalyzerRegressionFixtures.java"
require_analysis_complete: true

cases:
  - method: "safeCorrelation(boolean)"
    expected: "absent"
    anchor: "return value.length()"
    reason: "guard preserves relation with flag"

  - method: "unsafeCorrelation(boolean)"
    expected: "present"
    anchor: "return value.length()"
    reason: "flag=true yields null receiver"

  - method: "unsafeAlias()"
    expected: "present"
    anchor: "return first.text.length()"
    reason: "alias writes same heap object"

  - method: "safeNoAlias()"
    expected: "absent"
    anchor: "return first.text.length()"
    reason: "two distinct runtime objects"

  - method: "repairedAlias()"
    expected: "absent"
    anchor: "snapshot.length()"
    reason: "null guard before dereference"
```

Notice the example contains identical `anchor` strings across different methods. Therefore **never match by anchor string alone**; combine **method, file, and rule** to avoid mismatches.

### When the Analyzer Emits Structured Reports

If the tool outputs JSON/SARIF/XML, tests can parse appropriate fields. An ideal finding includes:

```text
ruleId
sourcePath
methodOrSymbol
primaryLocation
message
flowPath (if supported by the rule)
suppressionState
analysisCompletion
```

Not every tool emits every field. When method/symbol is missing, the harness can map code locations to method scope via ASTs or fixed fixture line spans. **Do not assume a universal schema across all products.**

## 9. Designing Finding Matchers to Prevent False PASSes

A quality test harness can follow this conceptual logic:

```text
INPUT:
  source fixture F
  oracle O
  analyzer executable + config C

1. Build/resolve F with exact JDK and dependencies.
2. Run analyzer with C; collect report and completion status.
3. If error, timeout, skipped, missing classpath -> FAIL/INCOMPLETE.
4. Parse diagnostics, normalize paths and rule IDs.
5. For each case:
   - expected PRESENT: find finding R matching method/anchor.
   - expected ABSENT: confirm no finding R matching method/anchor.
6. Verify rule was genuinely ENABLED and scope included fixture.
7. Verify positive controls to catch silent scanners.
8. Report PASS only when all conditions hold.
```

**This is pseudocode describing a harness**, not a built-in command or API of any analyzer.

### Three Situations That Must FAIL Tests Despite an Empty Report

1. **Rule disabled:** `expected: absent` tests would falsely pass.
2. **File excluded:** analyzer never read the fixture, producing no warnings.
3. **Analyzer timed out or failed parsing yet emitted an empty report:** missing findings must never count as safety proof.

A proper harness distinguishes **"analyzed and emitted no warnings"** from **"no analysis data produced."**

### Locations Can Shift While Meaning Stays Identical

Checking only "line 42 must warn" breaks when adding a top-of-file comment, even though the analyzer stays right. Prefer:

- Matching by **rule + symbol + expression anchor**.
- Using marker comments mapped by the harness to code spans.
- Using structured finding fingerprints if supported.
- Checking specific nullness or source→sink flows to reduce accidental matches from unrelated findings.

When a test protects the right semantics, **never weaken expectations just because output formatting changed**; update the report adapter in a controlled way.

## 10. Multi-Defect Matrix for Two-Way Testing

A single simple rule cannot represent an entire analyzer. Expand fixtures by **root cause**:

| Topic | Safe Case — Expected Absent | Buggy Case — Expected Present | Analyzer Flaw Often Exposed |
|---|---|---|---|
| **Nullness / guard** | Null branch returns early before dereference | Real path reaches `s.length()` when `s=null` | Forgetting path conditions |
| **Heap / aliasing** | Two separate `new` objects; mutate one | `b=a`, mutate via `b`, read via `a` | Over-merging or dropping aliases |
| **Arrays** | `a[0]=null`, `a[1]="ok"`, read only `a[1]` | Read `a[0].length()` | Element smashing or wrong strong update |
| **`int` overflow** | Error branch genuinely ruled out by guard | Overflow makes error branch feasible | Mathematical integer model violating JVM |
| **Interprocedural** | Caller enforces non-null before callee | Callee can return null for some input | Overly optimistic summary/call graph |
| **Polymorphism** | Caller receives only proven safe implementation | Caller receives nullable implementation | CHA/RTA/points-to too broad or too narrow |
| **Resources** | Open and close same resource via alias | Real exit path skips `close()` | Losing ownership/aliasing/exception edges |
| **Taint/SQL** | `PreparedStatement` binds values | Concatenating untrusted input into SQL syntax | Source/sink/sanitizer models |
| **Concurrency** | Thread confinement or clear happens-before | Two threads have conflicting accesses without HB | Missing thread/lock/alias models |

You do not need hundreds of fixtures upfront. **One small, standalone, well-explained pair** per analyzer fix steadily builds a high-value regression suite.

### Choosing "Near-Boundary" Pairs

Two cases differing by one decisive detail have **high diagnostic value**:

```java
// Safe for nullness on this path:
if (value == null) return 0;
return value.length();

// Has an NPE path:
if (value != null) return 0;
return value.length();
```

If both trigger warnings, the checker is overly conservative. If both stay silent, the checker may miss bugs. A pair reveals the **direction of error**, not merely PASS/FAIL.

## 11. Regression for False Negatives Due to Java Integer Overflow

An example often missed if the analyzer models `int` as unbounded integers:

```java
final class OverflowDetection {
    static int trulyUnsafe(int value) {
        if (value + 1 < value) {
            int divisor = 0;
            return 10 / divisor; // Reachable in Java int.
        }
        return 1;
    }

    static int trulySafe(int value) {
        if (value > 0 && value < 100) {
            int divisor = value + 1;
            return 10 / divisor; // divisor in [2,100].
        }
        return 0;
    }
}
```

At `trulyUnsafe(Integer.MAX_VALUE)`:

```text
value     =  2147483647
value + 1 = -2147483648
(value + 1 < value) == true
10 / 0 -> ArithmeticException
```

Expectations:

- `trulyUnsafe`: **finding present** for `DIVIDE_BY_ZERO` at `10/0` since a real path reaches it.
- `trulySafe`: **no division-by-zero finding** at `10/divisor` in the branch with the stated bounds.

If the solver uses `\mathbb Z`, `value+1<value` is deemed impossible and the checker suffers an FN. Fixtures must specify **Java's 32-bit integer semantics**, not merely the rule name.

### Runtime Test for Boundary Witness

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class OverflowDetectionRuntimeTest {
    @Test
    void maxIntIsAConcreteCounterexample() {
        assertThrows(
            ArithmeticException.class,
            () -> OverflowDetection.trulyUnsafe(Integer.MAX_VALUE)
        );
    }
}
```

This test confirms a real witness. It **is not** an analyzer test; you still need an expected-present oracle when running the scanner.

## 12. Regressions for Security Warnings: Sources, Sinks, and Library Models

In untrusted-data analysis, FP/FN labels depend on the **rule**. Consider the rule:

> "Warn when an untrusted string is used to construct **dynamic SQL syntax** at a JDBC sink."

A pair:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

final class SqlFixtures {
    // Negative case for SQL injection rule on parameter binding:
    static void parameterized(String rawId, Connection connection)
            throws SQLException {
        String sql = "SELECT name FROM users WHERE id = ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, rawId);
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getString(1));
                }
            }
        }
    }

    // Positive case: input enters SQL syntax via concatenation.
    static void concatenated(String rawId, Connection connection)
            throws SQLException {
        String sql = "SELECT name FROM users WHERE id = '" + rawId + "'";
        try (Statement statement = connection.createStatement();
             ResultSet rows = statement.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getString(1));
            }
        }
    }
}
```

**Oracle assumption:** `rawId` is untrusted data, e.g., passed from an HTTP request into both methods. If an analyzer scans these two methods as ordinary parameters without marking `rawId` as a source, it may stay silent; that reflects **missing source declarations in the fixture**, not automatically an engine FN.

Expectations for the rule above:

| Case | Expectation | Rationale |
|---|---|---|
| `parameterized` | **Absent** | Value bound to placeholder, not concatenated into SQL syntax here |
| `concatenated` | **Present** | Untrusted data participates in dynamic SQL at sink |

**Do not over-conclude:** `PreparedStatement` does not itself solve authorization; a valid taint finding does not mean a production exploit was proven. Changing the rule to "any query using sensitive data without authorization checks" changes the oracle.

### Want to Test Across Modules?

Put the source in module `api`, forwarding of `rawId` in `service`, and the sink in `repository`. Then the fixture must preserve:

- Module structure and build dependencies.
- Summaries/call graph deep enough across calls.
- Framework and JDBC source/sink models.
- Matching dependencies/JDK.

Never merely pass a variable name across methods assuming the analyzer **infers an untrusted source automatically**. The oracle must define inputs and trust boundaries.

## 13. Regressions for Resource and Exception Bugs

Some FNs appear only on **exceptional paths**, not normal returns:

```java
import java.io.IOException;
import java.io.InputStream;

final class ResourceFixture {
    static int unsafeRead(InputStream input) throws IOException {
        int first = input.read();
        if (first == -1) {
            throw new IOException("empty");
        }
        input.close();
        return first;
    }
}
```

**Ownership contract must be defined:** suppose the method **takes ownership of `input` and must close it on every path**. When `read()` returns `-1`, the throwing path **never reaches `close()`**. Moreover, `read()` itself can throw `IOException` before `close()` is called.

This is a positive fixture for a rule "owned resources must be closed on all exit paths."

Variant illustrating closing on both normal and exceptional paths:

```java
static int safeRead(InputStream input) throws IOException {
    try (InputStream owned = input) {
        int first = owned.read();
        if (first == -1) {
            throw new IOException("empty");
        }
        return first;
    }
}
```

`try-with-resources` closes the resource per Java mechanics even if the body throws, assuming `input` is valid and ownership transferred to the method. Do not confuse "a `close()` call exists" with **successfully closing all resources under every system condition**: `close()` itself can throw, ownership might differ, and rules might be defined differently.

### Regression Value of This Pair

- **Present** on `unsafeRead` under the ownership contract.
- **Absent** on `safeRead` for the matching rule.
- Pair with a runtime/exception test if behavior verification is needed.
- If the tool analyzes only normal completion paths, the positive fixture exposes an engine false negative.

## 14. Concurrency Regressions: Do Not Rely on Scheduler Luck

Concurrency bugs can fail to trigger across hundreds of test runs while code still lacks synchronization.

```java
final class CounterFixture {
    private int count;

    void increment() {
        count++; // Non-atomic read-modify-write.
    }

    int get() {
        return count;
    }
}
```

With multiple threads sharing **the same `CounterFixture`**, this is a positive case for lost-update or shared-field data-race rules when thread models apply.

However, a test:

```text
start two threads
each calls increment()
assert count == 1
```

**is not a reliable runtime regression**: some schedules yield 2, others yield 1. A test failing to observe lost update does not prove the code safe.

### Two Verification Directions

1. **Static regression:** fixture includes entry points spawning threads sharing the object; oracle requires the analyzer to emit the race/lost-update rule.
2. **Schedule-controlled testing:** use `CountDownLatch`, barriers, or a test scheduler to force both threads to read the old value before writing, verifying a lost-update schedule.

A corresponding safe case can use `AtomicInteger.incrementAndGet()`. Still, verifying a single atomic variable **does not prove safety for multi-variable invariants**.

**Concurrency false positives** often arise when a tool thinks a thread-confined object is shared, or misses `join` / monitor / volatile relations. Fixtures must explicitly establish **thread entry points, aliasing, and synchronization**, rather than copying one method into a test.

## 15. Avoiding "Fixing FPs by Disabling Rules" and "Fixing FNs by Warning Everywhere"

Two common flawed remedies:

**Mistake A — Suppressing false positives:**

```text
Before: safeCorrelation flagged, unsafeCorrelation flagged
Fix:    disable NULL_DEREFERENCE entirely
After:  neither case flagged
```

A test suite containing only `safeCorrelation` will **falsely PASS**. Adding `unsafeCorrelation` or `unsafeAlias` makes it **FAIL**, exposing the lost real warning.

**Mistake B — Suppressing false negatives:**

```text
Before: realBug missed
Fix:    flag every .length() as possible NPE
After:  realBug flagged; safeCorrelation also flagged
```

A test suite containing only `realBug` will **falsely PASS**. Adding the safe fixture makes it **FAIL**, exposing degraded precision.

### Required Matrix After a Fix

| Case | Before Hypothetical Fix | After Proper Fix |
|---|---|---|
| Safe case previously FP | False warning | **No warning** |
| Bug previously FN | No warning | **Warning present** |
| Already detected bug | Warning present | **Still warns** |
| Other safe cases | No warning | **Still no warning** |

Comparison must check **relevant rule and location**, not merely total repository finding counts.

## 16. Strengthening Tests with Metamorphic Testing

Often we lack ground truth for every large program. **Metamorphic testing** applies transformations whose effect on a property is predictable.

Useful transformations:

| Transformation | Expectation | Condition to Preserve |
|---|---|---|
| Rename local variable | Rule output unchanged | Does not break binding or name-based reflection |
| Add comments/reformat | Same finding by rule/logical location | Semantics unchanged |
| Rewrite `if (flag) return 0;` to equivalent branch | Safe case still silent | Path conditions preserved |
| Extract logic into helper method | NPE still detected | Contracts, side effects, and entry points preserved |
| Change two separate `new`s into `b=a` | Expected **shift** from no-alias to alias | Same field writes/reads preserved |
| Add guard `if (s==null) return;` before dereference | Expected warning removed | No reassignment of `s` between guard and read |

Not every transformation that looks "equivalent" preserves Java semantics:

- Reordering expressions with **side effects** alters behavior.
- Swapping arithmetic operators alters **overflow**.
- Refactoring method calls alters **dynamic dispatch**.
- Adding `synchronized` alters multithreaded schedules.

Every metamorphic relation must rest on **true semantics**, not syntactic similarity.

### A Metamorphic Test for Aliasing

Start from:

```java
Box a = new Box("ready");
Box b = new Box("other");
b.text = null;
return a.text.length();
```

and change **only** the creation of `b`:

```java
Box b = a;
```

Now `b.text=null` affects `a.text`. If the analyzer's nullness conclusion stays unchanged, the engine likely **fails to distinguish no-alias from must-alias** as required.

## 17. Mutation Testing for the Ruleset Itself

In application testing, *mutation testing* deliberately injects faults to see if tests notice. For static analyzers, we can likewise:

1. Start from a **safe fixture**.
2. Create a variant **deliberately injecting a violation** in a test environment.
3. Verify the analyzer emits the matching finding.
4. Keep the original safe version as a negative control.

Example:

```java
// Safe version:
if (name == null) return 0;
return name.length();

// Intentional mutation:
if (name != null) return 0;
return name.length();
```

The second version **can NPE when `name=null`**. If the analyzer stays silent, the mutant "survived" the rule: either an FN or misconfigured test scope.

**Never ship dangerous mutants into production artifacts.** Keep mutations in isolated test fixtures and make sure jobs clearly separate source code from intentionally faulty mutants.

### Mutation Score Does Not Replace Soundness/Completeness

The rate of killed mutants reflects a **specific** set of transformations. It does not prove the engine catches every Java bug or produces zero false positives. Invalid, uncompilable, or unreachable mutants must be excluded/tracked separately.

## 18. When Tests Need Updating Due to Tool, JDK, or Rule Changes

A regression can fail even when fixture source stays untouched. Before editing the oracle, compare:

- **Commit/snapshot** of fixtures and working tree state.
- **Compile JDK** and analyzer runtime JDK; Java language level.
- **Analyzer engine, plugins, rule packs, annotation models**, and profiles.
- **Resolved dependencies/JARs** and generated code sources.
- **Detection scope:** full/incremental, source/bytecode, modules, entry points.
- **Reporting scope:** findings hidden by baselines, suppressions, or changed-code filters.
- **Time/memory limits**, timeouts, skipped units, and cache state.
- **Security rule/advisory databases** if the scanner pulls updates from a server.

### Why Line-Only Comparisons Create Noise

```text
Run 1: warning at line 40
Run 2: warning at line 42 (two comment lines added)
```

If rule, method, and dangerous expression stayed identical, this is just a **source coordinate shift**. Finding matchers should use symbols/anchors instead of concluding the old warning vanished and a new one appeared.

### When Should an Oracle Be Changed?

**Yes**, when:

1. **Rule specification intentionally changed**, with approval and clear migration notes.
2. Deeper analysis proves the old ground-truth label was wrong.
3. Java version or library contract changes alter the **nature of the test case**.

**Do not** change an oracle merely to turn CI green when:

- The scanner dropped an old warning without explanation.
- A rule was disabled or a file excluded.
- The report is incomplete, timed out, or hit parse errors.
- A new baseline accidentally suppressed the regression finding itself.

A trustworthy test suite records the **reason/issue** whenever expectations change.

## 19. Structuring CI Pipelines for Analyzer Regressions

An illustrative pipeline:

```text
Checkout pinned fixture commit
            |
            v
Resolve JDK + dependencies + build
            |
            v
JUnit: confirm witnesses and safe cases
            |
            v
Static analyzer: FULL scan of fixtures
            |
            v
Parse report + verify run COMPLETE
            |
            v
Assert EXPECT-PRESENT / EXPECT-ABSENT
            |
            v
Store report + manifest + rule versions
            |
        PASS / FAIL
```

If using Gradle, these commands are **illustrative**, not built-in required Gradle tasks:

```bash
# Assumes project configured JUnit and an analyzer task:
./gradlew --no-daemon clean test
./gradlew --no-daemon staticAnalysisRegression
```

Do not run these commands in this lesson. `staticAnalysisRegression` is purely a **hypothetical task name**, which must be configured by the project or replaced by the tool's real CLI.

### Recommended Quality Gate

For a small dedicated fixture suite, a strict gate can require:

1. Every fixture **compiles and is processed by the analyzer**.
2. The analyzer **completes**, with no timeouts/incomplete status.
3. Every **expected-present** appears with matching rule/location.
4. Every **expected-absent** has no corresponding finding.
5. No **disabled rules, hidden suppressions, or filters** distort evaluation.
6. Reports and metadata are archived to explain failures.

**Separate the regression suite from changed-code gate policies:** a negative fixture must never count as "warning-free" merely because its code wasn't modified in the PR. Regression suites must scan **all** fixtures completely.

### Trackable Metrics

| Metric | How to Read It | What Must Not Be Inferred |
|---|---|---|
| Count of PASSing regression fixtures | Oracle-backed scenarios behave as expected | Analyzer is right for all programs |
| FP regression failures | Warnings returned on safe cases | All other warnings are FPs |
| FN regression failures | Findings vanished on real-bug cases | All remaining bugs are detected |
| Rule/scenario coverage | Semantic families covered by tests | Formal soundness/completeness |
| Skipped/UNKNOWN count | Unverified portion | Cannot count as PASS |

## 20. When to Keep an Unfixed Bug as a Known Limitation

In practice, an FN may be hard to fix immediately or an FP may require expensive heap modeling. The key is **never letting it vanish from tracking**.

Distinguish statuses:

| Status | Meaning | Action |
|---|---|---|
| **Active regression** | Behavior fixed; every run must satisfy oracle | CI fails if result regresses |
| **Known false positive** | Verified safe case lacking an engine fix yet | Track issue, model limitation, scope |
| **Known false negative** | Real-bug case currently missed by engine | Track issue and prioritize; avoid claiming full coverage |
| **Expected failure** | Temporarily marked failing test with tracking issue | When unexpectedly PASSing, review and promote to active |
| **Unsupported/incomplete** | Tool lacks semantic support or did not complete | Never count as verified TP/TN |

A known failing test can be stored **outside the main blocking gate**, provided an alert fires if it unexpectedly starts PASSing or lingers without re-evaluation.

### Never Use Suppression to Fake a Fix

A suppression annotation or baseline hides findings without proving the model improved. Specifically, for **FN regressions**, suppression has nothing to do with catching real bugs; for **FP regressions**, suppression makes `expected absent` falsely pass.

Run the suite under suppression-controlled profiles, or state explicitly that a test checks **a suppression mechanism itself**, not detection accuracy.

## 21. Self-Check Exercises

For each scenario, state the **analyzer expectation**, **evidence to archive**, and **regression failure type** if results flip.

### Exercise A — False Warning from a Guard

```java
static int a(boolean flag) {
    String value = flag ? null : "ok";
    if (flag) return 0;
    return value.length();
}
```

The analyzer previously reported NPE at `value.length()`. After fixing the engine, what should the regression require?

### Exercise B — Control for Exercise A

```java
static int b(boolean flag) {
    String value = flag ? null : "ok";
    if (!flag) return 0;
    return value.length();
}
```

Is there an input causing NPE? If the finding disappears after fixing Exercise A, what does that signal?

### Exercise C — Missed Alias

```java
static int c() {
    Box a = new Box("ok");
    Box b = a;
    b.text = null;
    return a.text.length();
}
```

Expect present or absent? Which runtime test confirms ground truth?

### Exercise D — Two Independent Objects

```java
static int d() {
    Box a = new Box("ok");
    Box b = new Box("other");
    b.text = null;
    return a.text.length();
}
```

If the tool emits NPE at `a.text.length()` by merging objects, which direction of regression is that?

### Exercise E — Equal Finding Counts

Two runs both produce exactly 2 findings. Run 1 rightly flags `unsafeAlias` and `unsafeCorrelation`; Run 2 flags `safeCorrelation` and `safeNoAlias`. Does a test comparing totals alone catch the failure?

### Exercise F — Disabled Rule

After a profile update, all positive and negative fixtures have zero warnings. If the suite contains only `expected absent`, what happens? Why is that dangerous?

### Exercise G — Analyzer Timeout

The scanner halts before analyzing `unsafeAlias` and produces an empty report. Can `safeCorrelation expected absent` be considered a complete PASS?

### Exercise H — Overflow

```java
static int h(int x) {
    if (x + 1 < x) return 10 / 0;
    return 1;
}
```

Under Java `int`, which input triggers the error? How can rules using unbounded integers suffer an FN?

### Exercise I — Why Is JUnit Insufficient?

A JUnit test using `assertThrows(NullPointerException.class, AliasRegression::realBug)` passes. Can you conclude the analyzer fixed its FN?

### Exercise J — Prepared Statement

An analyzer reports SQL injection at `PreparedStatement.setString(1, rawId)` on a valid `?` query, whereas the rule defines risk as **concatenating input into SQL syntax**. Determine the regression expectation; which companion case should be added?

### Exercise K — Changing Annotations/Suppressions

A "no warning" test starts PASSing after adding a suppression. Why is this not evidence the analyzer fixed the FP?

### Exercise L — Metamorphic Test

Changing `Box b = new Box("other")` into `Box b = a` while keeping `b.text=null; a.text.length();`. How does the NPE expectation change?

### Exercise M — Changed-Code Gate

CI displays findings only on modified lines, while all fixtures stay unchanged. Why must a changed-code gate be separated from the regression suite?

### Exercise N — Fixed Runtime Bug

After fixing `unsafeAlias` by handling `null`, which test belongs in the application test suite and which in the analyzer test suite?

### Exercise O — "No Errors Found" Is Not an Oracle

A team has no contract docs and does not know whether input can be null, yet labels a warning FP because existing tests do not crash. What step was skipped before creating a regression?

### Answers and Explanations

| Exercise | Answer |
|---|---|
| **A** | **Absent** for the NPE rule at this dereference. Both branches prove `flag=false` upon reaching `length()`, so `value="ok"`. |
| **B** | `flag=true` triggers NPE. Regression expects **present**; if the warning disappears, the engine risks an **FN** or disabled rule. |
| **C** | **Present**. `b==a`; writing null via `b` then reading via `a` triggers NPE. `assertThrows` confirms the runtime witness. |
| **D** | **Absent**. Two independent objects; reporting NPE on `a` from heap merging is an **FP regression**. |
| **E** | **No**. Totals match, yet two TPs vanished and two FPs appeared. Must compare rule/method/anchor. |
| **F** | Negative-only suites **falsely PASS**. Need positive controls and checks that rules are enabled and scope is complete. |
| **G** | **No**. An empty report on an incomplete scan is **INCOMPLETE/FAIL**, not proof of absence. |
| **H** | `Integer.MAX_VALUE`. `x+1` overflows to `Integer.MIN_VALUE`, making the branch true; an `\mathbb Z` model wrongly prunes the branch, causing an FN. |
| **I** | **No**. JUnit proves the code has a bug; only running the **analyzer and asserting findings** verifies the engine fixed the FN. |
| **J** | **Absent** on the parameter-binding case for the defined rule; paired with **present** on raw-input string concatenation into `Statement.executeQuery`. |
| **K** | Suppression merely hides alerts; it does not prove transfer functions/path analysis improved. Run without suppression or test the suppression mechanism separately. |
| **L** | Shifts from **safe** (two objects) to **real NPE** (must-alias). Expectation flips absent→present for the nullness rule. |
| **M** | Gates can hide findings merely because fixtures didn't change. Regressions must scan **all fixtures** and inspect reports prior to changed-line filters. |
| **N** | Application: test **intended post-fix behavior**. Analyzer: keep the intentionally buggy **expected present** fixture alongside the safe **expected absent** fixture. |
| **O** | Missing **ground truth and rule/scope specification**. Not crashing in finite tests does not prove no error path exists. |

## 22. Closing Checklist: What Makes a Regression Truly Trustworthy?

Before merging an analyzer fix, verify:

1. **Is rule `R` precisely defined?** Runtime bug, code smell pattern, or security source–sink?
2. **Does ground truth have independent evidence?** Path proof, small safety proof, reproducible JUnit case, or business spec.
3. **Is there an expected-absent historical FP case?** Preserving the exact mechanism that caused the false warning.
4. **Is there an expected-present historical FN case?** Preserving the exact real error path previously missed.
5. **Are there other positive and negative controls?** Preventing disabled rules or blanket warnings from passing.
6. **Does the oracle specify rule + method + anchor/flow?** Not merely total warning counts or brittle line numbers.
7. **Were fixtures compiled, given proper classpaths, and scanned completely?** Skipped/timed-out/UNKNOWN states separated.
8. **Do annotations, summaries, and source/sink models match the exact tool and version?** Never assume generic names take effect automatically.
9. **Are runtime tests separated from analyzer tests?** `assertThrows` does not replace expected-present in the report.
10. **Are there near-boundary variants isolating the exact cause?** Flipped guards, must-alias/no-alias, bound queries/concatenation.
11. **Are reports normalized while retaining provenance?** Commit, analyzer/rule versions, source/bytecode, JDK, scope.
12. **Does the suite avoid baselines, suppressions, or changed-code filters masking findings?** Check against full analysis output.
13. **Are unfixed cases tracked in separate issues?** Never count known FNs/FPs or incomplete runs as PASS.
14. **Is there a long-lived CI regression?** Re-run on every engine upgrade, rule edit, dependency bump, or config change.
15. **Are oracle edits documented with rationale?** Ground-truth updates require evidence, never editing expectations baselessly to make CI green.

**Key takeaway:** **False positive** regressions require **no matching-rule finding on code proven safe**; **false negative** regressions require **a matching-rule finding on a real error path previously missed**. Both directions must be tested together, alongside Java behavior checks, analyzer completion checks, and CI configuration checks. That prevents a change from being declared successful merely for **reducing warnings** or **increasing warnings**: it protects **warning precision, real-bug detection, and reproducible evidence** simultaneously.
