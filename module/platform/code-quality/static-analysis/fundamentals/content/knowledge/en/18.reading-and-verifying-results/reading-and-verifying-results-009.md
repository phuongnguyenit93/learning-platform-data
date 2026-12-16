# Compiling, Testing, and Re-Running Analysis After a Fix

A Java static analysis tool reports a potential `NullPointerException`, resource leak, or untrusted data reaching a SQL sink. A developer edits the code, the warning vanishes in the IDE, and the task is marked complete. Yet **a disappearing warning is not proof the fix is right**: the code may fail to compile, business behavior may have altered, the tool may be scanning the wrong module, or a rule may have been disabled.

A trustworthy workflow must combine three distinct activities with different goals:

1. **Compiling** to confirm code and dependencies produce a valid artifact for the chosen Java configuration.
2. **Testing** to verify expected behavior, reproduce the pre-fix bug, and prevent post-fix regressions.
3. **Re-running static analysis** on the exact inputs/ruleset to verify the finding was addressed and no new issues emerged, while confirming the run **completed across full scope**.

This lesson belongs to the **Reading and Verifying Results** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. It focuses on turning warnings into **verifiable evidence**, spanning Java source and bytecode fixes, control–data flow checks, distinguishing false positives, and implementing verification workflows in IDEs, Maven/Gradle, and CI.

## Learning Objectives

After this lesson, you will be able to:

- Record **pre-fix** state in enough detail to compare against **post-fix** outcomes.
- Distinguish evidence from compilers, unit tests, integration tests, and static analyzers without conflating them.
- Write regression tests for nullness, resources, access-control logic, or taint aligned with the right contracts.
- Re-run analyzers with the **exact module, source set, artifact, classpath, rule set**, and version under review.
- Interpret `RESOLVED`, `PERSISTENT`, `NEW`, `SUPPRESSED`, and `UNKNOWN/INCOMPLETE` findings.
- Check timeouts, skipped files, parser errors, or stale reports before concluding a fix passed a quality gate.
- Compile a concise verification report auditable by reviewers or CI pipelines.

## 1. What Is a Verified Fix?

“Fixed” can carry at least four meanings:

| Claim | Required Evidence | What It Does **Not** Prove |
|---|---|---|
| **Code compiles** | Compiler/build finishes for the target | Does not prove right behavior or absence of vulnerabilities |
| **Tested behavior is right** | Tests with sound oracles pass | Does not cover all inputs/execution paths |
| **Finding addressed** | Same rule re-run at full scope; trace and new code cross-checked | Does not prove all similar bugs elsewhere are gone |
| **Integrable/releasable per policy** | Valid build, tests, analyzer, and quality gate; approved waivers | Not equivalent to proving zero remaining system risk |

A reliable fix should solve the **root cause** of the warning, not merely make the message vanish. Changing `x.length()` to `x == null ? 0 : x.length()` requires confirming that returning `0` on null **matches the business contract**. If null is invalid input that must be rejected, substituting default `0` introduces a new logic bug even though the NPE is gone.

### 1.1. Verification Lifecycle

```text
[Read finding and context]
             |
             v
[Check feasibility / reproduce or prove]
             |
             v
[Define expected behavior and success criteria]
             |
             v
[Write fix + regression tests]
             |
             v
[Compile exact module/artifact]
             |
             v
[Run unit, integration, and relevant tests]
             |
             v
[Re-run static analyzer with same scope/ruleset]
             |
             v
[Compare old findings, new findings, completion status]
             |
             v
[Review evidence and decide PASS / FAIL / INCOMPLETE]
```

If one step fails, never use success in another step to “compensate” misleadingly. For example, green unit tests **do not turn** a timed-out taint rule into a clean result.

## 2. Record the Original Finding Before Fixing

Do not begin by wiping the warning from code or the dashboard. First understand **which property** the tool is checking and **which path** it inferred.

A minimal triage record:

| Field | Illustrative Example | Why Needed |
|---|---|---|
| Rule ID and version | `NP_POSSIBLE_NULL_DEREFERENCE`, tool X vN | Re-run the exact check |
| File/class/method | `CustomerLabel.format` | Pin finding to exact location |
| Source/bytecode location | Dereference line or corresponding instruction | Warnings can shift lines during refactoring |
| Severity, confidence | `HIGH`, `MEDIUM` per tool | Guides policy handling |
| Source/trace | Nullable input → assignment → dereference | Verify path and root cause |
| Analysis assumptions | Entry points, classpath, contracts, nullness model | Helps identify false positives |
| Commit and build | Commit SHA, module, JDK/toolchain | Match exact inputs |
| Scan status | Complete, skipped, timeout, error | Avoid comparing against incomplete reports |
| Expected contract | Is null accepted or rejected? | Pick business-accurate fix |

If the tool gives only a red line without a trace, inspect **data flow and branch conditions** around that line. For nullness warnings, ask where the variable comes from and whether guards exist. For resource leaks, ask who owns the resource and whether exception paths skip `close()`. For SQL injection, locate source, propagation, sink, and query parameterization.

### 2.1. Classify Before Changing

- **Real bug:** feasible execution path or defined contract violation exists.
- **Evidence-backed false positive:** the path kept by the tool is infeasible; e.g., guards, summaries, or variable correlations rule out the danger.
- **Undetermined:** missing classpath, contract, input, entry point, or trace to conclude.
- **Incomplete scan:** analyzer did not run fully, timed out, or skipped files; nothing can be inferred from absence of findings.

Workflows for fixing real bugs, tuning models for false positives, and fixing configuration for incomplete scans **are not identical**. Never lump them together under blanket suppression.

## 3. Reproduce Before Fixing: Establishing the Benchmark

A regression test is far more valuable when we know it **fails on the old code for the exact reason being fixed**, then **passes on the new code**.

For easily triggered runtime errors, create a concrete test case:

1. Identify the input or state leading to failure.
2. Define the right post-fix observation (*test oracle*).
3. Create a test failing on the old version if reasonable and safe.
4. Apply the fix.
5. Re-run the same test; confirm the old failure is gone.
6. Run normal and boundary cases to prevent semantic regressions.

**Not every static finding can be reproduced with a small test.** Resource leaks on rare exception paths, race conditions, or interprocedural taint may require fake resources, fault injection, integration tests, or CFG-based reasoning. Failing to find a test case immediately **is insufficient to conclude** the warning is false.

### 3.1. Distinguishing a Test Oracle from “Did Not Throw”

A test like:

```java
service.process(input); // No assertions.
```

provides only a weak signal that the call finished without throwing an unexpected exception. It verifies neither return values, heap state, database effects, resource ownership, nor authorization policies.

Tests should assert **what users/contracts actually require**, such as normalized return values, closed streams, rejected unauthorized users, or SQL treating input as data rather than syntax.

## 4. End-to-End Example: Fixing a Nullness Warning per Contract

Suppose API `CustomerLabel.format` produces display labels. The accepted business contract is: **null or whitespace-only input is represented as an empty string**, while normal strings have leading/trailing whitespace trimmed.

### 4.1. Pre-Fix Code

```java
package com.example.customer;

public final class CustomerLabel {
    private CustomerLabel() {}

    public static String format(String raw) {
        return raw.trim(); // Possible NPE if raw == null.
    }
}
```

Here `raw.trim()` throws `NullPointerException` if callers pass null. Because the stated contract allows null, this is a real bug. For `raw = "  Linh  "`, code returns `"Linh"`; only null input fails.

### 4.2. Post-Fix Code

```java
package com.example.customer;

public final class CustomerLabel {
    private CustomerLabel() {}

    public static String format(String raw) {
        if (raw == null) {
            return "";
        }
        return raw.trim();
    }
}
```

The guard creates two paths:

```text
             [raw == null?]
              /         \
            true        false
             |            |
         [return ""]   [raw.trim()]
                          |
                      [return trimmed]
```

On the branch calling `trim()`, local `raw` is definitely non-null. No reassignment to `raw` occurs between guard and dereference, so the fix eliminates this NPE in the snippet's single-threaded model.

**Note:** if the contract were “null must be rejected with a clear message”, another fix could use `Objects.requireNonNull(raw, "raw")` and handle inputs at the boundary. That makes the precondition explicit—**it does not turn null into valid input**. The choice must follow business rules, not a desire to silence warnings.

### 4.3. Regression Tests with JUnit 5

Example for a project configured with JUnit Jupiter:

```java
package com.example.customer;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

final class CustomerLabelTest {

    @Test
    void nullInputBecomesEmptyLabel() {
        assertEquals("", CustomerLabel.format(null));
    }

    @Test
    void surroundingWhitespaceIsRemoved() {
        assertEquals("Linh", CustomerLabel.format("  Linh  "));
    }

    @Test
    void emptyOrWhitespaceInputStaysEmpty() {
        assertEquals("", CustomerLabel.format(""));
        assertEquals("", CustomerLabel.format("   "));
    }
}
```

Running `nullInputBecomesEmptyLabel` on the old version fails with NPE; after the fix, it passes. The other two tests guard against unintended changes to normal behavior.

**Yet passing tests are still not enough:** you must also compile the right module, re-run the analyzer, and check other call sites in case `format` is used in contexts expecting a different contract.

## 5. Compiling After Fixing: What the Compiler Checks vs. What It Does Not

The Java compiler can catch:

- Syntax errors, incompatible types, or nonexistent methods.
- Visibility violations, abstract/override contracts, unhandled checked exceptions.
- Generic type errors or broken callers from refactoring public signatures.
- Certain annotation-processing or configured compiler-plugin issues.

The compiler **does not prove**:

- Absence of `NullPointerException` across all execution paths.
- Resources always closing per ownership rules.
- Untrusted input never reaching SQL sinks.
- Absence of business bugs or race conditions.
- Zero new findings in the static analyzer's rule set.

### 5.1. Compile the Right Artifact

With Maven:

```bash
mvn -B -ntp clean verify
```

With Gradle:

```bash
./gradlew --no-daemon clean check
```

These are **example commands** applicable when the project has Maven/Gradle, corresponding plugins, and a configured environment. `verify` and `check` only run steps the build **actually binds to its lifecycle**; they do not guarantee every analyzer executes. `clean` commands can also be slow; in real CI, reliable incremental/cached builds may be used when inputs and provenance are controlled.

For a single module in a multi-project Gradle build:

```bash
./gradlew --no-daemon :customer:compileJava :customer:test
```

The `customer` module and tasks are illustrative: replace them with actual project names. In multi-module Maven, you can target a module and required dependencies via reactor flags, yet never assume running one module verified all downstream callers affected by a public API change.

### 5.2. Source Code Differs from Bytecode

A tool like SpotBugs typically analyzes compiled bytecode. If you edit `CustomerLabel.java` yet the analyzer still reads stale `CustomerLabel.class`, the finding may:

- **Persist** because the tool sees un-updated bytecode.
- **Vanish falsely** if the scanner reads the wrong artifact or misses classes.
- **Shift lines** because compiler changes altered bytecode and line-number metadata.

Therefore, for bytecode analysis:

```text
edited source
   -> compile exact source set
   -> produce matching class/JAR
   -> analyzer reads exact new artifact
   -> report linked to right commit/build
```

Do not rely solely on file timestamps in the IDE. For classes produced by annotation processors or code generators, verify **code-generation and compilation tasks** ran in the right order.

## 6. Post-Fix Testing: Choosing Evidence Matching the Property

Different test types verify different facets:

| Test | Primary Question | Example |
|---|---|---|
| **Unit test** | Does a method/class obey its contract? | `format(null)` returns empty string |
| **Boundary test** | Do boundary values trigger failures? | Null, empty, max length, 0, `Integer.MAX_VALUE` |
| **Integration test** | Do classes, frameworks, and external resources interact rightly? | JDBC, REST controllers, file I/O, transactions |
| **Negative/security test** | Are invalid inputs or unauthorized callers rejected? | Unprivileged role blocked from endpoint |
| **Exception-path test** | When a callee throws, are resources/locks/rollbacks handled rightly? | Failed `read()` still closes stream |
| **Property/metamorphic test** | Does a property hold across many inputs? | Normalizing twice yields same result |
| **Regression test** | Does the previously seen bug stay gone? | Test fails before fix, passes after fix |

Not every rule requires every test type. Choose based on **bug pattern, risk level, and execution path**. A utility-class bug may be strongly tested with unit tests; SQL injection in a persistence layer usually requires integration tests against a driver/database or a model verifying query binding.

### 6.1. Tests Usually Prove Only a Finite Set of Cases

Suppose `format("Linh")` succeeds. We cannot infer `format(null)` succeeds. Likewise, a test that fails to trigger a deadlock does not prove all thread interleavings are safe.

When a static analyzer warns of a rare path un-reproduced by tests, inspect **CFG, summaries, aliases, branch conditions, and runtime models**. Never dismiss a warning solely because “the test suite is green”.

### 6.2. Do Not Write Tests Merely to Match the Current Bug

If business requires rejecting null, a test `assertEquals("", format(null))` would legitimize a wrong change. Before writing an oracle, ask:

1. Which inputs are valid per API?
2. Which outputs and side effects are promised?
3. On error, does the API return a default, return an error status, or throw an exception?
4. Which callers depend on the old behavior?
5. Is there a security risk in turning invalid input into a default value?

This separates **fixing the bug** from **hiding the symptom**.

## 7. Second Example: Fixing a Resource Leak and Testing Exception Paths

Consider a method **receiving ownership** of a passed-in `InputStream` and reading the first byte.

### 7.1. Pre-Fix: Closing at the End Is Insufficient

```java
import java.io.IOException;
import java.io.InputStream;

final class ByteReader {
    static int firstByte(InputStream owned) throws IOException {
        int value = owned.read(); // May throw IOException.
        owned.close();            // Skipped on exception path.
        return value;
    }
}
```

Because `read()` can throw, one exit path bypasses `close()`. If the contract specifies `ByteReader` owns the resource upon call and must close it even on failure, this is a violation.

### 7.2. Post-Fix: Try-with-Resources

```java
import java.io.IOException;
import java.io.InputStream;

final class ByteReader {
    static int firstByte(InputStream owned) throws IOException {
        try (InputStream in = owned) {
            return in.read();
        }
    }
}
```

Java invokes `close()` upon leaving the `try` block on return or exception paths (for resources successfully initialized and managed in the header). If `close()` throws, exception handling also follows Java rules, including **suppressed exceptions** where appropriate.

**Never apply this pattern blindly to borrowed inputs.** If the method merely *borrows* the stream and the caller remains responsible for closing, closing inside the callee breaks the contract. A fix that syntactically “eliminates the resource leak” yet closes the wrong owner's resource still creates bugs.

### 7.3. Testing Resource Closing When Reading Fails

JUnit 5 test example with a fake resource able to observe close state:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.io.InputStream;

import org.junit.jupiter.api.Test;

final class ByteReaderTest {
    static final class FailingStream extends InputStream {
        boolean closed;

        @Override
        public int read() throws IOException {
            throw new IOException("simulated read failure");
        }

        @Override
        public void close() {
            closed = true;
        }
    }

    @Test
    void closesOwnedStreamWhenReadThrows() {
        FailingStream stream = new FailingStream();

        assertThrows(IOException.class, () -> ByteReader.firstByte(stream));
        assertTrue(stream.closed, "Owned stream must be closed");
    }
}
```

This test is meaningful because **the pre-fix version will not call `close()`** when `read()` throws; the post-fix version will. It verifies **the method's contract against a fake resource**, without proving every real driver/file/socket completely releases OS resources in all situations.

### 7.4. Testing Normal Paths and Ownership Transfer Too

A fuller test suite should cover:

- Successful read returning a valid byte value.
- `read()` returning `-1` (EOF).
- Exception from `read()` still calling close.
- `close()` throwing an exception: ensuring the method propagates/classifies errors rightly.
- Not closing prematurely if the API actually **transfers ownership back to the caller** rather than owning internally.

Resource fixes frequently demand checking both **reference data flow** and **exceptional control flow**, since `close()` via aliases or wrappers can satisfy the same obligation.

## 8. Security Example: Remove the Taint Path, Not Just the Warning String

Suppose an app executes a JDBC query with external input:

```java
String owner = requestOwner;
String sql = "SELECT id FROM accounts WHERE owner = '" + owner + "'";
try (java.sql.Statement st = connection.createStatement();
     java.sql.ResultSet rs = st.executeQuery(sql)) {
    // Read results.
}
```

If `requestOwner` is untrusted input concatenated into SQL syntax, this is a SQL injection risk pattern.

A right-direction fix is **parameterizing values**:

```java
String sql = "SELECT id FROM accounts WHERE owner = ?";
try (java.sql.PreparedStatement st = connection.prepareStatement(sql)) {
    st.setString(1, requestOwner);
    try (java.sql.ResultSet rs = st.executeQuery()) {
        // Read results.
    }
}
```

### 8.1. What to Verify After Fixing?

1. **Compilation:** right JDBC overload chosen; checked exceptions handled.
2. **Unit/integration tests:** query returns right data for normal inputs, single quotes, empty strings, Unicode; business behavior preserved.
3. **Security tests:** inputs containing SQL-significant characters are treated as **data**, never altering query syntax.
4. **Static analysis:** does the taint rule still find a path from `requestOwner` to a **SQL-string-construction sink**? Is the prepared-statement API recognized?
5. **Exception/resource paths:** are Statement/ResultSet closed properly if querying or reading results fails?
6. **Scope/report:** did the analyzer actually scan the DAO class without exclusions or timeouts?

Never “fix” SQL injection by **renaming variables** or suppressing the rule at the call site; neither changes data flow. Nor should a homemade regex check be equated with prepared statements unless proved safe in every context.

### 8.2. A Fix Can Introduce Other Warnings

Replacing `Statement` with `PreparedStatement` is an API change; if code creates the statement without closing it, a resource-leak finding may appear. Thus, post-fix checks must inspect **all new findings in the affected scope**, not only whether the old SQL injection rule vanished.

## 9. Verification Execution Order: Fast First, Broad Later

For an individual fix, use a cost-effective sequence that still yields sufficient evidence:

1. **Compile the edited module** to catch type/syntax errors early.
2. **Run targeted regression tests** to verify the root cause.
3. **Run unit tests of the module and direct dependents** affected.
4. **Run integration/security tests** if changes touch databases, HTTP, transactions, auth, or resources.
5. **Run the static analyzer over the full required scope**, including relevant classes/modules and full rules.
6. **Run the official CI gate** before confirming release policy compliance.

You do not always need `clean` on every local edit. However, whenever suspecting **stale classfiles, caches, or wrong source sets**, a clean rebuild verifies artifacts. In CI, caching must tie to **reliable input fingerprints**, never sacrificing completion status for speed.

### 9.1. A Gradle Command Example

```bash
# Run targeted test (if module/test exist and JUnit is configured).
./gradlew --no-daemon :customer:test --tests 'com.example.customer.CustomerLabelTest'

# Run checks bound to the build's check lifecycle.
./gradlew --no-daemon clean check

# Run a dedicated SpotBugs task if that plugin and task exist.
./gradlew --no-daemon :customer:spotbugsMain
```

The final command does not exist in every project. Nor does `check` automatically include every plugin. Verify **which analyzer tasks are registered** and whether they actually run against current inputs.

### 9.2. A Maven Command Example

```bash
# Run targeted test if JUnit/Surefire is properly configured.
mvn -B -ntp -Dtest=CustomerLabelTest test

# Run project lifecycle configured up to verify.
mvn -B -ntp clean verify

# Example invoking SpotBugs check if that plugin/goal exists in the project.
mvn -B -ntp spotbugs:check
```

Similarly, `verify` only runs plugin goals bound to the lifecycle. If a tool requires `spotbugs:spotbugs` to generate a report before `spotbugs:check` in a specific setup, or if the goal is unavailable, follow **the documentation for that plugin and version**. These commands are workflow templates, not commands executed within this lesson.

## 10. Re-Running Static Analysis: Reproducing the Exact Check

A vanishing warning is meaningful only when two scans are **comparable**. At minimum, keep constant or record changes to:

| Factor | Why Does It Affect Comparison? |
|---|---|
| **Rule ID and ruleset** | If a rule was disabled or conditions changed, findings can vanish without safer code |
| **Tool/version** | Algorithms and Java/bytecode support change across versions |
| **JDK, compiler, target bytecode** | Affects class format, semantics, and generated methods |
| **Classpath/dependencies** | Missing callees or annotations alter call graphs/summaries |
| **Source set, module, include/exclude** | A file dropped from input emits no findings |
| **Annotations and contracts** | `@Nullable`, `@CheckReturnValue`, `@MustBeClosed` alter assumptions |
| **Entry points and depth/time budget** | Affects reachability and whether analysis completes |
| **Baselines/suppressions/severity filters** | Findings may still exist yet stay hidden |
| **Commit, report timestamp/cache key** | Prevents mistakenly using pre-fix results |

### 10.1. Do Not Treat the Same Tool Name as the Same Analysis

For example, the IDE runs local nullness checks while CI runs interprocedural taint rules on production bytecode. Both may appear under the label “static analysis”, yet they take **different inputs and check different properties**.

After fixing, re-run **the exact rule that produced the finding** plus related rules. A green IDE check does not replace the official CI pipeline report.

### 10.2. Re-Verification Stages

```text
[Source change at commit C2]
           |
           v
[Compile & produce artifact A2]
           |
           v
[Analyzer reads source/bytecode for C2/A2]
           |
           v
[Validate completion and scope]
           |
           v
[Compare findings against C1/A1 baseline]
           |
           v
[Explain resolved, persistent, new, and unknown]
```

If the report actually read old artifact `A1`, any differing output cannot evaluate fix `C2`. For source analyzers, also confirm scanned files on the working tree/commit are the updated version.

## 11. Before–After Comparison: Resolved, Persistent, Newly Introduced

A fix should be evaluated via **differential analysis**:

| Status | Meaning | Action Needed |
|---|---|---|
| **RESOLVED candidate** | Old finding no longer in valid new report | Verify root cause was fixed, not rule/file dropped |
| **PERSISTENT** | Old finding still present or equivalent trace exists | Check incomplete fix, stale artifact, or missing tool summary |
| **NEW** | Finding appeared after change | Classify regression, ruleset change, or newly exposed bug |
| **MOVED/RENAMED** | Finding shifted location or fingerprint from refactor | Match by rule/trace/symbol, not line number alone |
| **SUPPRESSED/BASELINED** | Finding hidden per policy | Never treat as root cause fixed |
| **UNKNOWN/INCOMPLETE** | Incomplete report, timed-out rule, skipped file | Never recognize resolved based on absence |

**A fix can resolve an old finding yet introduce a new one.** For instance, adding `close()` on one branch might cause use-after-close on another; adding a guard might bypass a validation step; changing a query might misbehave on null.

### 11.1. Do Not Compare Counts Alone

```text
Before: 5 findings
After:  5 findings
```

Equal numbers **do not prove zero progress**: 2 old findings may have been fixed while 2 new ones appeared. Conversely:

```text
Before: 5 findings
After:  0 findings
```

does not prove all 5 were fixed if the post-fix analyzer was skipped or all rules were disabled.

Match findings by **rule ID, class/method, logical location, trace/fingerprint**, then inspect remaining unmatched findings caused by renames or code moves.

### 11.2. A “Resolved” Warning Still Needs Semantic Evidence

Suppose you add:

```java
if (value == null) {
    return 0;
}
```

The NPE may vanish, yet if the method must throw `IllegalArgumentException` or log an audit entry by contract, this may be a wrong fix. **Clearing a static finding** and **preserving right business behavior** are two independent requirements.

## 12. Verifying Quality Gate Completion: PASS, FAIL, or INCOMPLETE?

A report showing `0 findings` is not enough to call a scan **clean**. A rule might have timed out or a buggy file might have been unintentionally excluded.

Minimal gate model:

| Gate | Condition | Decision |
|---|---|---|
| **PASS** | Analyzer actually ran (or valid cache); right inputs/rules; fully completed; no policy-violating findings | Check can be recognized as passed |
| **FAIL** | Complete analysis with findings violating policy | Requires fix/approved exception |
| **INCOMPLETE** | Did not run, timed out, unexpected skip, invalid classpath/report, or missing scope | Must not be treated as clean; investigate |

When both findings and incompleteness occur, preserve **both dimensions**: e.g., `INCOMPLETE + FINDINGS_PRESENT`. In practice, policy might allow a pipeline to continue in specific situations, yet **never relabel incomplete as clean**.

### 12.1. Defining Mandatory Scope

Let:

- `E` be the set of **mandatory** analysis units for the check (files/classes/methods or `(unit, rule)` pairs).
- `A` be the set of units **successfully analyzed** under the exact tool/ruleset.
- `U = E \setminus A` be the set of units lacking complete results.

Complete coverage condition:

\[
U=\varnothing.
\]

When `|E|>0`, execution coverage is:

\[
C_{\mathrm{execution}} =
\frac{|E\cap A|}{|E|}\times100\%.
\]

If `E` is unexpectedly empty, do not assume 100% coverage. Confirm the right module/source set and that the analyzer actually received inputs.

### 12.2. Example

```text
Expected required units: 100
Successfully analyzed:  92
Timed out:                3
Unexpectedly skipped:     5
Findings in report:       0
```

Coverage is `92%`; status is **INCOMPLETE**. The original bug may be fixed within the 92 checked units, yet full project rule coverage cannot be confirmed complete.

## 13. A “Green” Build May Not Have Run the Static Analyzer

In Maven/Gradle, distinguish:

- **Compile/test tasks** ran and succeeded.
- **Analyzer task** is registered by a plugin yet **not wired into the executed lifecycle**.
- Task reports `SKIPPED` or `NO-SOURCE` due to source-set config.
- Task reports `UP-TO-DATE`/`FROM-CACHE`: valid only if caching is sound and verified.
- Analyzer ran yet only emitted a report, while the build **did not fail on findings** due to missing gate policy.
- CI script allows continuing on error while the dashboard shows the overall job green.

A succeeding `mvn verify` **does not guarantee** SpotBugs/PMD/Error Prone/Checkstyle ran, unless the build integrated those plugins. Likewise, `./gradlew check` does not automatically run custom tasks unless wired as dependencies into the lifecycle.

### 13.1. Task Cross-Check Table

| Task | Valid Evidence to Check |
|---|---|
| Compile Java | Corresponding task/goal ran; classfiles match module/version |
| Unit tests | Test report lists test counts, failures, skips, and relevant test names |
| Integration tests | Phase/task actually includes suite and required environment |
| Static source scan | Input files, rule IDs, parser/analysis status, report |
| Static bytecode scan | Artifact from right commit, classpath, detectors, completion |
| CI gate | Clear severity/baseline policy and explicit INCOMPLETE handling |

If a test suite contains zero tests and the build says `SUCCESS`, that is not evidence regression tests executed.

## 14. Verifying That a Test Actually Ran

Especially for bug fixes, inspect the counts:

```text
Tests discovered:   18
Tests executed:     18
Tests failed:        0
Tests skipped:       0
```

These numbers are just a **report example**. Confirm the **newly added test's name appears in the report**, not merely a large total test count. A disabled test, a test excluded by naming patterns, or a test placed in the wrong source set might never run while the build stays green.

### 14.1. Common Mistakes

- Using JUnit 5 while runner/test engine is misconfigured.
- Test class placed in wrong package/path or task filtering different test names.
- Maven/Gradle running unit tests only without running integration tests.
- Test annotated `@Disabled` or skipped by profile.
- Failures marked ignored or job uploading reports without checking outcomes.
- Test using data/config different from production, missing the error path.
- Test written **after** the fix and never verified to fail on the buggy version.

You do not need to keep buggy code in a release to prove the test. Use the pre-fix commit or an isolated test branch and record evidence that the regression test caught the exact bug.

## 15. Re-Checking Exception Paths and Side Effects After Fixing

A fix can alter **evaluation order** and **heap state**; both static analysis and tests must examine normal and throwing paths.

### 15.1. Example: Assigning the Return Value of an Immutable Method

```java
String code = "  admin  ";
code.trim();          // Return value discarded; code still has whitespace.
useRoleCode(code);
```

The intended fix is usually:

```java
String code = "  admin  ";
code = code.trim();
useRoleCode(code);
```

Yet check whether `useRoleCode` expects the **original string** or the **normalized string**. If whitespace is security-significant or part of an identifier key, this change requires tests and contract review. Never edit purely because `CheckReturnValue` warned.

### 15.2. Example: Reassigning a Reference vs. Mutating an Object

```java
Box original = new Box(1);
Box alias = original;
alias = new Box(2);          // Does not modify original.
```

If a fix changes `alias.value = 2` to `alias = new Box(2)` to dodge a side-effect warning, the program changed **object identity and behavior observed through other aliases**. Tests must check cases where multiple references point to the same object.

### 15.3. Do Not Let Exception-Flow Edits Leak Resources

A patch might add `catch (IOException e) { return 0; }` yet omit `close()` on the failure path. If code previously threw exceptions, the new behavior might also swallow I/O errors. Fixing resources via `try-with-resources` or an equivalent contract-preserving construct maintains closing obligations, while **error interpretation** must still follow business rules.

## 16. False Positives After Fixing: How to Handle Them?

Sometimes code is genuinely safe yet a rule keeps warning. Causes include:

- **Path-insensitive:** tool retains a null path ruled out by a guard.
- **Context-insensitive:** mixes state across safe and unsafe callers.
- **Overly broad alias/heap abstraction:** assumes an object is mutated along an infeasible path.
- **Missing method summary:** fails to recognize validators, sanitizers, or ownership transfers.
- **Dynamic dispatch:** retains an implementation impossible for the call-site receiver.
- **Missing classpath:** fails to resolve callees, annotations, or bytecode.
- **Tool/version lacks Java pattern support:** model misses try-with-resources or compiler-generated code.

### 16.1. Investigation Sequence

1. Confirm the **finding still appears in a valid new report**.
2. Read the source-to-sink trace or state path.
3. Point out the specific condition making the reported path infeasible.
4. Cross-check that condition against Java runtime semantics and the API contract.
5. Check whether the tool/version supports annotations, summaries, models, or precise suppressions.
6. If suppression is necessary, record **rule ID, path, technical rationale, narrowest scope, and reviewer**.
7. Keep regression tests demonstrating desired behavior when possible.

**Never** delete entire rules, exclude entire directories, or insert dummy returns/guards solely to drop finding counts. Such edits can destroy real bug detection elsewhere.

### 16.2. Suppressed Does Not Mean Resolved

```text
Finding still exists under current analyzer model.
Suppression applies to this logical site.
Rationale: path condition x != null dominates dereference.
Reviewed by: code owner
```

This differs from “the tool proved no bug remains after code edits”. If CFG, contracts, or rules change later, re-review the suppression; never assume an exception stays valid forever.

## 17. False Negative Risks from Empty Reports or Disabled Rules

An especially dangerous scenario:

```text
Before:
    Possible NPE found in AuthHandler.java

After:
    0 findings
    Task status: SKIPPED
```

This is **not** evidence the NPE was fixed. Configuration edits, file exclusions, or skipped analyzer runs can make findings disappear.

Questions to answer:

- Was `AuthHandler.java` discovered and analyzed successfully?
- Was the NPE rule enabled at the same version/scope?
- Were there timeouts, parse errors, unsupported bytecode, unresolved classes, or internal errors?
- Does the report match the new commit, or is it a cached/stale file?
- Did a new baseline/suppression hide the finding?
- Did the analyzer run on `main`, `test`, or the module actually containing the class?

A sound quality gate checks **scope and completion status** first, then finding counts.

## 18. Cross-Checking Results Across IDE, Local Build, and CI

The same patch can yield three different outcomes:

| Place | Typical Strength | Limitation Requiring Verification |
|---|---|---|
| **IDE** | Fast feedback, understands open file, offers quick fixes | May scan only open files, stale index, different profile/rules from CI |
| **Local build** | Compiles and tests module with project-like config | May lack CI environment, profiles, dependencies, or rule gates |
| **CI** | Official process, commit-linked reports, multi-module and tests | Tasks may be skipped, mis-cached, timed out, or report-upload failed |

If the IDE is silent yet CI still warns, check:

1. Which **source/bytecode** is CI analyzing?
2. Do tool and rule versions match?
3. Does CI see **callers or implementations** the IDE did not analyze?
4. Does CI use a different classpath/annotations?
5. Did the finding shift lines due to compiler or code generation?

If CI is silent yet the IDE still warns, check whether CI **actually scanned the file** and ran that rule. Never assume whichever shows green is right.

## 19. Checking Ripple Effects of a Fix

A change to a public method, interface, or contract can affect many callers:

```java
// Before: returns null when not found.
static User findUser(String id);

// After: returns Optional<User> instead of nullable User.
static java.util.Optional<User> findUser(String id);
```

These signatures illustrate API design options; they represent two alternative designs, not simultaneous declarations in the same class.

After changing, the compiler can catch un-updated direct callers, yet you must still verify:

- Do callers using `orElseThrow`, `orElse`, or `ifPresent` obey the contract?
- Are null boundaries and interprocedural wrappers handled?
- Are library annotations still consistent with the API?
- Are serialization, reflection, dependency injection, or generated code affected?
- Have integration tests in consuming modules run?
- Does the static analyzer catch new misuse of `Optional.get()` or ignored returns?

### 19.1. Do Not Check Only One Warning

When fixing resources, watch for use-after-close or double-close. When fixing nullness, watch for silent fallbacks/authorization bypasses. When fixing taint, watch for API parameter binding and resource cleanup. When fixing overflow, check negative ranges and boundary values.

**A good patch can resolve multiple warnings**, yet it can also change the status of other rules. Therefore, after fixing, run **all relevant rules**, not only the original single rule.

## 20. An Auditable Verification Report

A solid handoff record typically includes:

```text
Change:
    CustomerLabel.format guards null according to documented contract.

Before:
    NPE rule R123, CustomerLabel.format, commit C1.
    Regression test nullInputBecomesEmptyLabel fails on C1.

After:
    Commit C2; Java/JDK and dependency versions recorded.
    Module compilation: PASS.
    Target regression tests: PASS (3 executed; 0 skipped).
    Module test suite: PASS.
    Static analyzer rule R123: complete; original finding absent.
    Related rules: no policy-violating NEW findings.
    Coverage: required units/rules fully analyzed.
    Analyzer errors/timeouts: none affecting required scope.

Decision:
    VERIFIED for declared rules, inputs, and release policy.
    Remaining risk: tests and analyzer do not prove all possible behaviors.
```

This is an **illustrative report template**, not output from an actual run. It is valuable because reviewers can verify **exact version, tests, rules, and scope**, instead of merely reading “fixed”.

### 20.1. Which Artifacts to Keep?

- Relevant source diff and rationale for changes.
- New tests, test reports, and executed test counts.
- Compiler/build report and build ID.
- Before/after analyzer reports or provenance-linked artifacts.
- Rule set, tool version, source set/module/classpath.
- Lists of `RESOLVED`, `PERSISTENT`, `NEW` findings.
- `SKIPPED`, `TIMED_OUT`, `ERROR`, baseline/suppression statuses if any.
- Review decision and unresolved risks.

You do not need to archive endless logs indefinitely; retain **enough evidence for re-verification**, especially for security rules and system-boundary changes.

## 21. Comprehensive Scenario: Fixed Bug Yet CI Still Cannot Mark PASS

Suppose a Java service has three modules:

```text
app       : 80 production classes
gateway   : 30 production classes
billing   : 40 production classes
Total     : 150 production classes
```

An NPE warning in `gateway.TokenFilter` is fixed with an appropriate guard. Targeted tests pass; `gateway` compiles cleanly. Yet when CI re-runs static analysis:

```text
app:       80/80 classes analyzed successfully
gateway:   0/30 classes analyzed (task accidentally skipped)
billing:  38/40 classes analyzed; 2 rule executions timed out

Total fully analyzed: 118/150
Reported findings:       0
```

If all 150 classes are mandatory units for the checked rule, execution coverage is:

\[
118/150 \times 100\% \approx 78.67\%.
\]

Accurate conclusions:

1. **The fix may be right per compilation and regression tests**, yet remains unverified by the analyzer on `gateway`.
2. `0 findings` only states no findings were reported in the portions yielding results.
3. `gateway` was skipped, including the very class with the original finding, so **the original finding cannot be declared resolved via static analysis**.
4. Two timed-out units in `billing` leave the mandatory inspection scope incomplete.
5. **The final gate is INCOMPLETE**, not PASS.

### 21.1. How to Remediate?

- Fix task/CI wiring so `gateway` is scanned.
- Verify the newly compiled `gateway` artifact reaches the analyzer.
- Investigate the 2 `billing` timeouts or apply an explicit policy exception.
- Re-run on the exact commit and rule set.
- Compare old/new reports, tests, findings, and manifests.
- Only when completion status is valid, issue a quality-gate decision.

This case illustrates why **compilation + green tests + zero-finding dashboard** can still miss a crucial verification step.

## 22. Self-Check Exercises

### Exercise 1 — Three Verification Steps

A developer fixes `name.trim()` causing NPE. `javac` succeeds, a JUnit test with `"abc"` succeeds, and the analyzer has not been re-run. Can the fix be called fully verified? What evidence is missing?

### Exercise 2 — Pre- and Post-Fix Tests

`CustomerLabel.format(null)` throws NPE in the old version, while the new contract specifies returning `""`. Propose two tests: one reproducing the bug and one preserving normal behavior. Why must the contract be established before writing assertions?

### Exercise 3 — Stale Bytecode

A `.class`-analyzing tool still warns after `.java` is edited. State at least three things to check before concluding the patch failed.

### Exercise 4 — Resource Exception Path

```java
InputStream in = Files.newInputStream(path);
int b = in.read();
in.close();
return b;
```

Which path leaves the owned stream unclosed? Write a `try-with-resources` fix and explain how to test with a fake `InputStream` throwing `IOException`.

### Exercise 5 — Discarding Return Value of Immutable API

```java
String code = "  ADMIN  ";
code.trim();
checkRole(code);
```

Why does `checkRole` still receive a string with whitespace? How do you fix it, and what additional business risk should be checked?

### Exercise 6 — SQL Injection Warning

A PR replaces SQL concatenation with `PreparedStatement`. What must be verified in compilation, integration tests, and static analysis? Why is the finding vanishing insufficient?

### Exercise 7 — False Positive

A nullness rule reports NPE at `value.length()`, yet paths reaching here pass through `if (value == null) return;` with no local reassignment. Describe the evidence to record before choosing annotation/suppression.

### Exercise 8 — Comparing Reports

Run 1 had 6 findings; Run 2 still has 6. Can progress have been made? Give a concrete scenario and explain proper comparison.

### Exercise 9 — Skipped Task

After fixing, the tool reports 0 findings yet the analyzer task for the edited module unexpectedly reported `NO-SOURCE`. What is the right quality-gate status? Why is a green build not enough?

### Exercise 10 — Missing Test Report

A CI job reports `Tests: 0, Failures: 0` even though the PR added 3 JUnit tests. Can regression tests be considered passing? Where should you check?

### Exercise 11 — Public API Change

A method changes from returning nullable `User` to `Optional<User>`. Which caller groups must be inspected, and what checks besides compilation are needed?

### Exercise 12 — Coverage

There are 120 mandatory class/rule units: 108 completed, 7 skipped, and 5 timed out. The analyzer reports 0 findings. Compute coverage and state the proper conclusion.

### Exercise 13 — Suppression

A warning disappeared because a targeted suppression was added without changing the implementation. Can you report `RESOLVED_BY_CODE_CHANGE`? Which status should be recorded?

### Exercise 14 — Release Decision

Compiler PASS, unit/integration tests PASS, static analyzer has two critical findings in scanned parts, and one mandatory module was skipped. Which statuses must be preserved in the report, and can the overall quality gate be called PASS?

### Suggested Answers

- **Exercise 1:** Not yet. Tests did not check null input, and there is no evidence the analyzer re-ran across full scope/rules. You need contract-matching tests, a fresh static analysis report, and checks for new findings.
- **Exercise 2:** Test `format(null) == ""` should fail on the old version and pass after fixing; `format("  Lan  ") == "Lan"` preserves normalization. If the contract demanded rejecting null, asserting an empty string would be wrong.
- **Exercise 3:** Check whether new classfiles were compiled, whether module/source set/commit match, whether the analyzer uses an old classpath or cache, and whether the rule/trace still aligns with the new logic.
- **Exercise 4:** `read()` throws `IOException` before `close()`. Use `try (InputStream owned = Files.newInputStream(path)) { return owned.read(); }`; test with a fake stream setting `closed = true` inside `close()` and throwing in `read()`.
- **Exercise 5:** `String` is immutable; `trim()` returns a new string without mutating the receiver. Fix with `code = code.trim();`. Check whether whitespace normalization is allowed under role/authorization contracts.
- **Exercise 6:** Compile JDBC APIs/checked exceptions; integration-test query results and special inputs; verify `PreparedStatement` binds values to placeholders; re-run the taint rule and check resource/exception paths plus full scope.
- **Exercise 7:** Record CFG path, guard dominating dereference, unchanged local state, source/trace, and tool config. Suppress only when the dangerous path is genuinely infeasible under Java semantics.
- **Exercise 8:** Yes. For example, 2 old findings were fixed while 2 new findings appeared. Compare by rule ID, method, trace/fingerprint, and completion status, not total counts alone.
- **Exercise 9:** `INCOMPLETE`; mandatory classes were not analyzed. A green build may reflect only compilation/tests succeeding or a wrapper ignoring scope.
- **Exercise 10:** No. Check JUnit test engine, task, source sets, name filters, profiles, `@Disabled`, and executed test counts in the report.
- **Exercise 11:** Direct callers, wrappers, downstream modules, reflection/DI/serialization, and `Optional` usages; run compilation, behavioral tests, integration tests, and rules for nullness/misuse.
- **Exercise 12:** `108/120 = 90%`. Gate is `INCOMPLETE` because 12 mandatory units did not complete despite reporting 0 findings.
- **Exercise 13:** No. Record `SUPPRESSED` or `ACCEPTED_BY_POLICY`, rationale, and reviewer; the code root cause has not been proved fixed.
- **Exercise 14:** Preserve both `FINDINGS_PRESENT` (2 critical) and `INCOMPLETE` (mandatory module skipped). Never call PASS; address findings and missing scope per release policy.

## 23. Checklist Before Marking a Warning Addressed

- [ ] Recorded **rule ID, trace, location, tool/version, and pre-fix commit**.
- [ ] Understood the error path or false-positive evidence; did not edit solely to erase the message.
- [ ] Confirmed the **behavioral contract** before choosing guards, default values, exceptions, or new APIs.
- [ ] Added regression tests with clear **oracles**; where feasible, tests fail pre-fix and pass post-fix.
- [ ] Compiled the exact **module/source set/artifact** of the patch, including downstream callers when APIs change.
- [ ] Relevant unit and integration/security tests **actually executed**, not skipped.
- [ ] Checked relevant **normal, return, throw, finally, ownership, alias, and side-effect** paths.
- [ ] Bytecode analyzer read **new** classes/JARs; source analyzer read source from the **exact commit**.
- [ ] Re-ran the **exact rule and all related rules** with proper classpath/config.
- [ ] Compared before/after reports by **logical finding/trace**, not counts alone.
- [ ] Classified **RESOLVED, PERSISTENT, NEW, SUPPRESSED, UNKNOWN** explicitly.
- [ ] No timeouts, parser errors, unexpected `NO-SOURCE` tasks, or skipped mandatory modules/rules.
- [ ] Reports/cached results match **commit, artifact, ruleset, and tool version**.
- [ ] Quality gate distinguishes **PASS, FAIL, INCOMPLETE** and retains findings even when part of analysis fails.
- [ ] Archived **concise, auditable evidence** so reviewers and CI can cross-check.

## 24. Summary

**Compilation, testing, and re-running static analysis are three complementary verification layers, not substitutes for one another.** The compiler checks code validity per language and build rules; tests verify behavior on oracle-equipped scenarios; static analyzers reason about possibilities and contracts across many control/data paths under configured models.

A fix should only be considered **verified within its declared scope** once the finding's root cause is resolved, required business behaviors are tested, and the analyzer has re-run on the **exact code, exact artifact, exact rule, and exact scope** with valid completion status. If a warning vanished due to suppression, timeout, skipped modules, or stale reports, that is not evidence of a successful fix.

Best practice is building a reproducible loop: **read finding → confirm contract → write regression test → fix code → compile → run tests → re-run analyzer → compare traces and coverage → review quality gate**. When IDE, build, and CI all deliver consistent evidence, the team reduces real bugs while maintaining sound grounds to handle false positives without masking remaining risks.
