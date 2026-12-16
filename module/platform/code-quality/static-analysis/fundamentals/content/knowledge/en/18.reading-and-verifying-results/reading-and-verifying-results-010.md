# Recording Conclusions with Sufficient Evidence for Independent Verification

## Learning Objectives

A static analysis warning is truly useful to a development team only when others can understand **what was concluded, based on what evidence, and within what scope that conclusion holds**. Saying “checked, no bugs” lacks information on property, code revision, tool configuration, and coverage. Saying “false positive because already validated” is also insufficient: you must specify which validation condition, which value it protects, and whether it applies along every path reaching the warned site.

This lesson belongs to the **Reading and Verifying Results** chapter of **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Its practices apply when reading Java warnings from source/bytecode analysis, control- and data-flow analysis, abstract interpretation, symbolic execution, and security rules, as well as when integrating tools into IDEs, Maven/Gradle, and CI.

After this lesson, you will be able to:

- Write a **scoped conclusion** rather than generic “PASS/FAIL” labels.
- Select and store **minimal yet sufficient evidence** for confirmed bugs, potential warnings, false positives, and inconclusive results.
- Record **source revision, tool/rule, build, configuration, JDK, dependencies, and environment assumptions** so others can re-verify.
- Distinguish **traces reported by the analyzer** from **execution paths reproducible on a real JVM**.
- Use Java examples, regression tests, and analysis results to explain a finding without over-extrapolating.
- Read a simple SARIF report and know what details must be added during data normalization.
- Write short, concrete triage notes usable in pull requests, tickets, or CI reports.

This lesson focuses on the **verifiability of conclusions**, not on running a particular tool. Tool outputs in examples are explicitly marked **illustrative**, not actual project scan outputs.

## 1. Why Is “Tool Warned” Not Yet a Complete Conclusion?

Suppose an analyzer displays:

```text
Possible null dereference
OrderService.java:42
```

This information does not yet tell you:

- Which **commit, branch, and module** does line 42 belong to?
- Does the potentially `null` value originate from a **parameter, field, or return value**?
- Is the warning based on CFG/data flow, annotation contracts, or a simple pattern rule?
- Which callers were considered? Are there other entrypoints the analysis missed?
- Is there a guard condition the analyzer failed to understand?
- Which tool and rule version ran, under which configuration and JDK?
- Has a runtime test reproduced it yet?
- Is this a **confirmed bug**, a **warning needing investigation**, or an **overly broad model**?

When those details are missing, two engineers can interpret the same warning differently and make contradictory fix/suppression decisions.

### 1.1. A Conclusion Is a Refutable or Confirmable Statement

Instead of:

> “NPE handled.”

Write:

> “At commit `abc1234`, in method `OrderService.formatOrder(String)`, along all paths reaching `trim()` within the analyzed method scope, reference `orderCode` is non-`null` thanks to the guard at the start of the method. The `NULL_DEREFERENCE` rule warning is classified as a false positive **within this scope**; re-check if the guard or call flow changes.”

This is an **illustrative sentence template**; replace commit and rule IDs with actual data when writing reports. The statement specifies property, scope, conditions, and rationale. Reviewers can inspect the guard, paths, and future changes.

### 1.2. Three Levels of Evidence

| Level | What Exists? | What Can Be Concluded? |
| --- | --- | --- |
| **Signal** | Rule flags a line or AST/bytecode pattern | Something suspicious needs inspection |
| **Reasoned argument** | Data path, preconditions, states, source/sink, model, and limits | Can explain why a bug is feasible or infeasible **in scope** |
| **Empirical/proof confirmation** | Reproducing test; or complete proof under model and assumptions; or both | Strong evidence for a specific property, not automatically the entire program |

A **reproducing test** proves at least one execution path exhibits that behavior in the test environment. It does not prove every path fails. An **UNSAT proof** only rules out violating conditions for the solved formula; evaluate model coverage and fidelity before generalizing the conclusion.

## 2. Structure of a Verifiable Conclusion

A result record should answer six questions:

1. **What:** which property, rule, or requirement is being evaluated?
2. **Where:** which source location, method, module, entrypoint, or call path?
3. **Under what conditions:** which input conditions, assumptions, environment, and scope?
4. **How:** which tool, method, configuration, and version?
5. **Evidence:** which path, input data, test case, log, formula, or invariant supports it?
6. **Decision:** confirmed, false positive, inconclusive, or accepted risk; who decided and what follows?

### 2.1. Minimum Finding Record

```text
FINDING_ID:
PROPERTY_OR_RULE:
SOURCE_REVISION:
LOCATION_AND_SYMBOL:
TOOL_AND_RULE_VERSION:
ANALYSIS_CONFIGURATION:
CLAIM:
SCOPE:
ASSUMPTIONS:
EVIDENCE:
LIMITATIONS:
DISPOSITION:
REVIEWER_AND_DATE:
FOLLOW_UP:
```

Not every field needs to sit in a lengthy form in every comment; depending on the system, some details can link to a build manifest or CI report. What matters is **traceability** when someone else inspects it.

### 2.2. Separating Claim from Evidence

```text
CLAIM:
  An execution path exists causing divide(12, 0)
  to throw ArithmeticException.

EVIDENCE:
  Code guard rejects only count < 0.
  JUnit test with count = 0 confirms ArithmeticException.
  Entry point and preconditions were reviewed.

LIMITATION:
  This test confirms one specific input.
  Division accuracy for non-zero counts was not evaluated.
```

The claim is **what is asserted**. The evidence is **why others can trust or re-check it**. Limitations state **what the evidence does not cover**.

### 2.3. Putting Certainty in Its Proper Place

Some tools provide *confidence*, *certainty*, or *severity*. These fields are not synonymous:

- **Severity:** how bad consequences could be if the issue occurs.
- **Confidence:** tool's/team's trust in a finding, depending on its definition.
- **Exploitability:** conditions for an actor to exploit a security issue.
- **Proof strength:** kind of evidence and scope over which the conclusion is proved.

A high-severity warning can still be a false positive; a low-severity bug can still reproduce deterministically. Triage records should preserve each field's true meaning.

## 3. Identifying Code and Tools: Letting Others Open the Exact Version

“Line 42” is not a stable identifier. Adding imports, formatting, or refactoring shifts line numbers. Enabling someone else to re-verify requires storing **source revision** and **semantic location**.

| Metadata Kind | Info to Store | Why Needed? |
| --- | --- | --- |
| Source revision | Commit hash or immutable revision | Avoid viewing modified source by mistake |
| Repository/module | Repo name, module, source set | Resolve exact relative paths |
| Location | Source path, line, method/class, symbol | Find exact statement and region |
| Analyzer | Tool name and version | Rules, heuristics, and models change across versions |
| Rule | Rule ID, configuration, and documentation | Distinguish error kinds and trigger conditions |
| Runtime/toolchain | JDK, compiler, build system | Bytecode and semantics depend on toolchain |
| Dependencies | Lockfile, BOM, dependency tree, or artifact manifest | Library versions affect call graphs/models |
| Build invocation | Command/task/CI job and profile | Know analysis actually ran |
| Scan scope | Modules, source sets, exclusions, generated code | Avoid mistaking partial results for the whole system |
| Resource limits | Timeouts, heap, call depth, loop bounds | Separate completion from truncated analysis |
| Output | Raw report, logs, exit status, fingerprint | Enable comparison and investigation |

### 3.1. Distinguishing Paths and Durable Identifiers

```text
Location:
  module: order-service
  path: src/main/java/example/OrderService.java
  symbol: example.OrderService#totalFor(int,int)
  line_at_revision: 42

Source:
  revision: <full commit SHA of analyzed source>
  working_tree: clean / dirty (if relevant)
```

Use **repository-relative paths** in reports so they open on other machines. If the workspace holds uncommitted edits, record that state or archive the matching source artifact; saving only an old commit will fail to reproduce the exact result.

### 3.2. Having Logs Does Not Guarantee Reproducibility

A log like:

```text
Analyze complete: 0 issues
```

is insufficient without knowing which modules were scanned, which rules ran, whether classpath loading failed, and whether the tool ran on the current revision. Good evidence usually bundles **log + config + revision + completion status**.

If source comes from annotation processors or bytecode instrumentation, record the code-generation artifact/configuration. Identical source with different processors or dependencies can produce different effective code.

## 4. Paths and Assumptions: Evidence Must Suffice to Check State

A data-flow finding typically requires at least:

- **Value origin:** parameter, field, callee return, HTTP source, database, or file.
- **Propagations:** assignments, transformations, null checks, sanitizers, aliases, arguments, and returns.
- **Use site:** dereference, division, SQL sink, file access, or method call.
- **Branch conditions:** which guards are needed to reach the error site.
- **Assumptions:** annotations, preconditions, framework config, types, and libraries.
- **State at sink:** e.g., divisor can be 0, receiver can be null, string stays tainted.

### 4.1. A Trace Is More Than a Line List

```mermaid
flowchart TD
    A["Entrypoint receives count"] --> B{"count < 0?"}
    B -->|"Yes"| X["Throws IllegalArgumentException"]
    B -->|"No: count >= 0"| C["Reaches return total / count"]
    C --> D["Error condition: count == 0"]
    D --> E["Query count >= 0 AND count == 0"]
    E --> F["SAT: count = 0"]
    F --> G["Test confirms ArithmeticException"]
```

A useful trace explicitly states **path conditions**, not merely “data from parameter to division”. Without knowing which branches were taken, reviewers cannot tell real bugs apart from state combinations over-approximated by the analyzer.

### 4.2. Distinguishing Three Path Kinds

| Path | Meaning | Sufficient for Runtime Conclusion? |
| --- | --- | --- |
| **Analyzer-reported path** | Path modeled as possible | Not necessarily, because models approximate |
| **Symbolic path with SAT model** | Solution exists for the path formula | Must check Java/library models and valid inputs |
| **Reproduced runtime path** | Behavior observed under specific config and input | Empirical evidence for that specific case |

An effective practice is archiving **all available layers**: analyzer trace, conditions/model, and reproducing test. Missing one layer does not invalidate the others, provided missing evidence limits are explicitly stated.

## 5. End-to-End Example: Division-by-Zero Warning in Java

Initial code:

```java
final class OrderMath {
    static int averageUnits(int totalUnits, int packageCount) {
        if (packageCount < 0) {
            throw new IllegalArgumentException("negative packageCount");
        }
        return totalUnits / packageCount;
    }
}
```

Suppose an analyzer warns “possible division by zero” at `return`. We want a record that others can independently verify.

### 5.1. Analyzing Error Conditions

Let inputs be `T` and `C`:

```text
Branch to division:   C >= 0
Error condition:      C == 0
Query:                (C >= 0) AND (C == 0)
One solution:         C = 0
```

The condition is SAT in Java integers; `T` can be arbitrary. This yields **counterexample candidate**: `averageUnits(12, 0)`.

### 5.2. Confirmation Testing

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

final class OrderMathTest {
    @Test
    void zeroPackagesCausesArithmeticException() {
        assertThrows(ArithmeticException.class,
                () -> OrderMath.averageUnits(12, 0));
    }
}
```

This is a test **reproducing the bug in the initial version**. Once fixed, the test should transition to checking expected behavior rather than preserving `ArithmeticException` as a feature.

In the report, distinguish:

- **Observation:** test receives `ArithmeticException` when `packageCount = 0`.
- **Explanation:** guard rejects only `packageCount < 0`, so zero reaches the division.
- **Scope:** this method and call pattern; does not claim every division in the app is buggy.

### 5.3. Fixing and Creating Regression Evidence

```java
final class OrderMath {
    static int averageUnits(int totalUnits, int packageCount) {
        if (packageCount <= 0) {
            throw new IllegalArgumentException(
                    "packageCount must be positive");
        }
        return totalUnits / packageCount;
    }
}
```

Post-fix tests:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

final class OrderMathTest {
    @Test
    void rejectsZeroPackages() {
        assertThrows(IllegalArgumentException.class,
                () -> OrderMath.averageUnits(12, 0));
    }

    @Test
    void computesValidAverage() {
        assertEquals(4, OrderMath.averageUnits(12, 3));
    }
}
```

On the new path to division, `C > 0`. Checking division by zero:

```text
(C > 0) AND (C == 0) = UNSAT
```

Thus we have **static reasoning** that the divisor is non-zero at the division within this scope, plus **regression tests** for zero behavior. Both forms of evidence reinforce each other.

### 5.4. Fuller Finding Note

```text
Finding: ORDER-DIV-001                    [example]
Property: No division by 0 in averageUnits
Code revision: <pre-fix commit>
Location: OrderMath#averageUnits(int,int), return expression
Analyzer: <actual name + version + rule ID>
Initial status: Confirmed issue

Path condition: packageCount >= 0
Bad condition:  packageCount == 0
Witness input:  totalUnits = 12, packageCount = 0
Runtime evidence: OrderMathTest.zeroPackagesCausesArithmeticException

Fix revision: <post-fix commit>
Changed guard: packageCount <= 0
Regression: rejectsZeroPackages; computesValidAverage
Post-fix reasoning: packageCount > 0 AND packageCount == 0 is UNSAT

Scope:
  This method's division under Java int semantics.
Excluded:
  Does not prove rounding policy or business correctness
  of integer division.
```

Never invent a rule ID, commit SHA, or CI outcome; keep explicit placeholders in templates, then replace them with data from actual runs.

## 6. False Positive: Recording Evidence Refuting a Warning

Not every warning is confirmed. Consider:

```java
static int safeRatio(boolean flag) {
    int divisor = flag ? -1 : 1;
    return 100 / divisor;
}
```

Actual divisor values are `{-1, 1}`, never 0. Yet an interval-domain analyzer might join both branches into `[-1, 1]` and report “possible division by zero”.

### 6.1. Writing a Verifiable Refutation Rationale

**Too weak:**

> “False positive; handled.”

**Better note:**

```text
Classification: False positive under current code and scope
Property: Possible zero divisor at safeRatio() return
Evidence:
  flag=true  => divisor=-1
  flag=false => divisor=1
  No other assignment to divisor before return
  Therefore divisor ∈ {-1, 1}, so divisor != 0 at the division.
Possible analyzer limitation:
  Join in interval domain yields [-1, 1], containing spurious zero.
Scope:
  Exact method body and Java conditional expression shown.
Recheck trigger:
  Any change to divisor assignment, branches, or data source.
```

This argument **pinpoints which state the analyzer may be over-approximating**. Reviewers can read both branches and verify it.

### 6.2. Do Not Call False Positive Just Because “Not Reproduced”

Failure to reproduce a warning may result from:

- Not choosing the right input or profile.
- Data rare in tests yet present in production.
- Error paths depending on concurrency, callback ordering, or environment.
- Mocks differing from real implementations.
- The analyzer emitted an infeasible path **or** tests lacked coverage.

Hence **not reproduced** is an observation, while **false positive** is a conclusion requiring grounds excluding the bug within scope.

### 6.3. Handling Suppressions

If suppression is necessary, record:

- Exact rule and narrowest scope.
- Brief explanation of the invariant or exclusion condition.
- Link to ticket/test/review containing the evidence.
- Trigger condition to reopen when code or models change.

Suppression lowers report warning counts yet **does not make runtime behavior safer**. Never disable an entire rule because of one confirmed false positive.

## 7. Security Warnings: Evidence Needed on Source, Sink, and Exploitability

Consider:

```java
String user = request.getParameter("user");
String sql = "SELECT id FROM accounts WHERE username='" + user + "'";

try (Statement statement = connection.createStatement();
     ResultSet rows = statement.executeQuery(sql)) {
    // Process results.
}
```

An analyzer may report the data path:

```text
HTTP parameter "user"
    → variable user
    → SQL string concatenation
    → Statement.executeQuery(sql)
```

**The propagation path is notable evidence**, yet the report should clarify:

- Who can send the request? Is authentication/authorization enforced?
- Are input values transformed or constrained by validation?
- Does the sink genuinely pass a concatenated string to `Statement`?
- Are there missed wrappers or library models?
- Does this path exist in production profiles or only in tests?
- How do database config and privileges affect impact?

### 7.1. Evidence for the Fix

Replace concatenation with parameters:

```java
String user = request.getParameter("user");
String sql = "SELECT id FROM accounts WHERE username = ?";

try (PreparedStatement statement =
             connection.prepareStatement(sql)) {
    statement.setString(1, user);

    try (ResultSet rows = statement.executeQuery()) {
        // Process results.
    }
}
```

Re-verification evidence should show **fixed query structure** and **separately bound values**. Use integration tests against an isolated database, repository tests able to observe parameter binding, and re-run static analysis.

Do not claim “no SQL injection of any kind remains” from a single fix if the app still has other queries or builds dynamic identifiers from input.

### 7.2. Evidence Must Not Contain Sensitive Information

When archiving traces, models, or inputs:

- Avoid putting real access tokens, cookies, passwords, private keys, customer data, or secret-bearing connection strings in tickets/logs.
- Substitute dummy values or apply methodical redaction.
- If tests use sensitive data in authorized environments, store evidence under proper access controls and retention policies.
- Keep enough structure for others to understand the error path without leaking private data.

A redacted trace must mark **which fields were masked** so reviewers do not think every value was provided verbatim.

## 8. Conclusion Statuses That Must Be Distinguished

Do not use a single boolean “valid/invalid” for all static analysis results. Use clear categories:

| Status | Meaning | Required Evidence |
| --- | --- | --- |
| **Confirmed issue** | Verifiable property violation exists | Feasible path, input/runtime test, or equivalently solid proof |
| **Potential issue** | Suspicious path exists with unconfirmed assumptions | Trace, unclear conditions, and next verification steps |
| **False positive** | Warning does not correspond to a violation in confirmed scope | Infeasible-path argument or context-valid defense |
| **Inconclusive** | Analysis/investigation reached no conclusion | Timeouts, missing models, missing data, depth limits |
| **Fixed and verified** | Code fixed and post-fix evidence matches | Fix commit, regression test, analyzer re-run, and scope |
| **Accepted risk** | Risk remains, accepted by authorized owner per process | Owner, rationale, expiration, compensating controls, review date |

**Accepted risk is not false positive.** A real bug temporarily accepted due to priority/risk does not become spurious. Nor does **Fixed** equal **verified** without re-run evidence or an equivalent check.

### 8.1. Inconclusive Differs from Safe

If a solver returns `UNKNOWN` due to timeout or a symbolic executor stops short of full loops, record:

```text
Status: INCONCLUSIVE
Reason: solver timeout / incomplete path exploration
Analyzed scope: up to configured bound
Not established: absence or presence of violations on unexplored paths
Next evidence: rerun with larger budget, invariant, focused review, or test
```

Never turn `UNKNOWN` into `UNSAT`, and never treat “no findings emitted” after a timeout as proof of zero bugs.

### 8.2. SAT and UNSAT Must Tie to a Specific Formula

For query `PC ∧ bad`:

- **SAT:** solution exists in the model, yielding a counterexample candidate.
- **UNSAT:** no violating solution exists in the encoded formula and semantics.
- **UNKNOWN:** solver reached no conclusion.

If a tool solved all **submitted** queries yet left paths unexplored, a batch of UNSAT results cannot assert the property across the entire program.

## 9. What Evidence to Store for Each Finding Type?

| Issue Kind | Core Evidence | Limitations to State |
| --- | --- | --- |
| **Null dereference** | Input values, nullness source, guards, path to dereference, test | Interprocedural calls, trusted annotations, aliasing |
| **Division by zero** | Path condition, divisor, sample input, test or UNSAT proof | Java `int`/`long` semantics, unexamined branches |
| **Resource leak** | Acquire site, owner, return/throw paths, close/transfer | Exceptional CFG, aliasing, wrappers, API contracts |
| **SQL injection** | Source, propagation, SQL sink, parameterization/validation, DB privileges | Attacker control, runtime config, library models |
| **XSS** | Source, output sink and HTML/attribute/JS context, encoder | Template config, decoding, context switches |
| **Path traversal** | Input path, root policy, canonical/real path, symlink assumptions | TOCTOU, file permissions, filesystem semantics |
| **SSRF** | Input URL, destination allowlist, redirects, DNS/IP, egress | DNS rebinding, network profiles, proxies |
| **Equals/hashCode** | Two equal objects, hashes, collection type, key state | Mutable fields, inheritance, generated methods |
| **Comparator** | Pair/triple breaking contract or boundary overflow | Value domain, tie-breakers, equality semantics |
| **Concurrency** | Thread schedule/trace, shared state, synchronization | Hard to reproduce; scheduler and Java Memory Model |

The goal is not hoarding huge logs, but providing enough for **an independent person to reproduce the argument or failure case** within the stated scope.

## 10. Example from Interprocedural Data Flow

```java
final class FileService {
    static String readName(Map<String, String> metadata) {
        return normalize(metadata.get("name"));
    }

    private static String normalize(String raw) {
        return raw.trim();
    }
}
```

An analyzer may report NPE at `raw.trim()`. Trace:

```text
metadata.get("name")
    → raw argument of normalize(...)
    → raw.trim()
```

Yet what makes `Map.get` return null? At least two cases:

1. Map **does not contain key** `"name"`.
2. Map contains the key mapped to `null` (if the implementation permits it).

When inspecting:

- Can `metadata` itself be `null`? If so, NPE can occur even earlier.
- Do API callers have a contract guaranteeing the key always exists with a non-null value?
- Is that contract enforced in code, trusted via annotation, or merely verbal?
- Can the map be mutated by another thread or alias between reads?
- Which entrypoints call `readName`?

### 10.1. Minimal Reproducing Test

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.Map;
import org.junit.jupiter.api.Test;

final class FileServiceTest {
    @Test
    void missingNameCausesNpeInOriginalCode() {
        assertThrows(NullPointerException.class,
                () -> FileService.readName(Map.of()));
    }
}
```

This is **runtime evidence for a missing-key case** in the original code. Do not extrapolate that `FileService` always throws NPE; with a map containing non-null `"name"`, execution can complete.

### 10.2. Fixing per Business Contract

If a missing name is invalid data:

```java
final class FileService {
    static String readName(Map<String, String> metadata) {
        Objects.requireNonNull(metadata, "metadata");
        String raw = metadata.get("name");
        if (raw == null) {
            throw new IllegalArgumentException("Missing name");
        }
        return raw.trim();
    }
}
```

Post-fix tests should verify `IllegalArgumentException` and valid values. If business permits missing names, returning a default or `Optional` may be better; **triage does not invent API contracts**.

### 10.3. Interprocedural Summaries May Still Be Insufficient

If the analyzer only sees `normalize(String)` with a nullable parameter, it may warn. If callers guarantee non-null before calling, the tool must track that constraint across method boundaries. A report should indicate whether the tool analyzed the **specific call site** or used a general summary; if overly broad, a warning may be false positive at one call site yet true at another.

## 11. Auditing a “Bug Cannot Happen” Proof

When a team wants to close a finding arguing **no error path exists**, reviewers should check:

1. Does the `bad` specification cover the **exact bug kind** under discussion?
2. Does the input domain accurately reflect accepted data?
3. Were all paths to the use site considered, including exceptions, callbacks, and recursion if relevant?
4. Does arithmetic match Java semantics such as 32/64-bit bit-vectors, overflow, and integer division?
5. Are aliasing, heap, libraries, and virtual dispatch adequately modeled?
6. Did the solver return `UNSAT` for the required queries, and did the executor cover sufficiently?
7. Are there bounds making the conclusion valid only up to `k` loop iterations or a certain call depth?
8. Does the result rely on unverified trusted annotations/libraries?

### 11.1. Overflow Example Changing the Conclusion

```java
static boolean positiveAfterIncrement(int x) {
    int y = x + 1;
    return y > 0;
}
```

Using unbounded mathematical integers, one could conclude `x >= 0 ⇒ y > 0`. Yet at `x = Integer.MAX_VALUE`, Java `int` addition overflows to `Integer.MIN_VALUE` and returns `false`.

An evidence record must specify **semantics**. Never use results from an unbounded integer model to claim a property holds for all Java `int`s if overflow affects that property.

### 11.2. Proof Obligation vs. Test Assertion

A unit test:

```java
assertTrue(positiveAfterIncrement(0));
```

confirms only one value. A general verification query must examine `x` over the **entire specified input domain** or via a valid proof argument. Witness `x = Integer.MAX_VALUE` suffices to refute “for all x >= 0”.

## 12. Storing Regression Tests Linked to the Finding

A finding marked `FIXED_AND_VERIFIED` should have:

- Commit containing the change.
- Pre/post or regression tests at a stable location.
- Executed build/test commands and actual outcomes.
- Analyzer re-run results under **identical scope and version** or explanation of differences.
- Description of side effects: changed guard, changed API contract, changed exception, or changed output?
- Review confirming the warning was not merely “hidden” by suppression.

### 12.1. Before and After Checks Must Ask the Same Question

For example, pre-fix `averageUnits(12, 0)` throws `ArithmeticException`. Post-fix `averageUnits(12, 0)` throws `IllegalArgumentException`. Evidence should state:

- The property **“no division by zero at the division statement”** was addressed.
- The contract **“count must be positive”** is now enforced.
- Behavior for `0` input changed intentionally.
- Correctness of all other business calculations is not yet proved.

Never write “0 vulnerabilities” when only one rule and one method were verified.

### 12.2. Limitations of Snapshots and Test Environments

Tests may run against mock repositories, in-memory databases, or configurations differing from production. If a bug depends on drivers, concurrency, proxies, or native libraries, failing to reproduce in tests **is not enough** to rule it out.

Record environment:

```text
Test environment:
  JDK: <observed version>
  OS: <observed OS/version if relevant>
  DB/driver: <test version or mock>
  Config profile: <test profile>
  Command: <exact invoked command>
  Result: <observed pass/fail and relevant excerpt>
```

Avoid guessing version values. Pull them directly from the executed environment when archiving real records.

## 13. Linking Results to SARIF Without Treating SARIF as Proof

**SARIF** (*Static Analysis Results Interchange Format*) is a standardized JSON format for exchanging analysis results. It provides machine-readable tool, rule, message, location, code flow, and fingerprint fields depending on configuration.

An **illustrative SARIF 2.1.0 sample**:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleAnalyzer",
          "version": "1.0",
          "rules": [
            {
              "id": "DIV_ZERO",
              "shortDescription": {
                "text": "Possible division by zero"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "DIV_ZERO",
          "message": {
            "text": "packageCount may be zero at division"
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/OrderMath.java"
                },
                "region": {
                  "startLine": 7
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
```

This is **illustrative data**, not a report generated by a real tool. `ExampleAnalyzer`, `DIV_ZERO`, and line 7 exist only for this example.

### 13.1. What SARIF Has and Lacks

| Component | SARIF May Contain | Must Add During Review |
| --- | --- | --- |
| Tool and rule | Name, version, rule ID, message | Configuration, plugins, scope, and limits |
| Location | File/region, logical location | Exact commit, working tree, symbol |
| Flow | Code flows/thread flows depending on tool | Branch conditions and feasibility |
| Fingerprint | Partial fingerprints depending on tool | Policy for matching findings across refactors |
| Severity-like metadata | Level/rule properties depending on tool | Distinguishing severity level from real evidence |
| Result | Warning information | Triage classification, reviewer, tests, and decision |

**SARIF does not prove a finding is real.** It is merely an exchange format for results emitted by a tool. A SARIF file may lack code flows, omit preconditions, or fail to mention whether the analyzer timed out.

### 13.2. When Using Fingerprints

Fingerprints help match a finding when line numbers shift, yet:

- Not every tool provides stable fingerprints.
- Renames/refactors can change fingerprints.
- Two distinct findings can collide if fingerprints are too coarse.
- Never use fingerprints as a replacement for commits, rules, paths, and symbols during deep investigation.

To measure new/old finding counts across commits, verify **how the tool generates and matches fingerprints**.

### 13.3. Do Not Fill in Data Absent from SARIF

If a report omits call paths or model inputs, write “not provided” and consult detailed logs or re-analyze, never guessing from the message. Standardized formats link evidence together, yet **do not manufacture missing evidence**.

## 14. When Should Step-by-Step Trace Paths Be Saved?

For cross-method data flows, a concise trace might include:

```text
Step 1  HTTP parameter "name"                  [source]
Step 2  UserController.search(String)
Step 3  UserService.normalize(String)
Step 4  Repository.query(String)
Step 5  Statement.executeQuery(String)          [sink]
```

A trace with higher verification value adds:

- Which call edges between steps are definite vs. merely **may-call**?
- Was the value transformed or passed through a sanitizer?
- Are any branch guards required?
- Is the source genuinely attacker-controlled?
- Does the sink use the string as **SQL syntax** or merely bind parameters?
- Do library wrapper versions match the model?

### 14.1. Separating Information into Three Layers

```text
Layer A — Provenance:
  Where does data originate and which variables/callees does it traverse?

Layer B — Feasibility:
  Which conditions must hold to reach each step?
  Can they be satisfied simultaneously?

Layer C — Semantics:
  How does the endpoint interpret the data?
  Which defenses are effective in context?
```

With Layer A alone, label it a **suspicious propagation path**, insufficient to conclude exploitability.

### 14.2. Overly Long Evidence Is Problematic Too

A trace spanning thousands of steps is hard to review. Report writers should:

- Archive the tool's raw trace as a controlled attachment/artifact.
- Summarize decisive steps: source, guards, transforms, sanitizers, sink.
- Link critical code locations and matching conditions.
- Avoid copying raw logs containing sensitive data.
- Never prune steps that can **flip the conclusion**, such as guards or sanitizers.

The goal is **verifiability**, not maximizing report line count.

## 15. Comparing Two Results Across Runs

A finding may disappear after:

- Fixing code properly.
- Changing rule profile or disabling the analyzer.
- Changing JDK/dependencies so call paths differ.
- Changing baselines/suppressions.
- Tool failing to complete or excluding the module.
- Shifting source locations/fingerprints.
- Refactoring data flow so the tool loses track.

Thus, **a disappearing finding does not suffice to prove the bug was fixed**.

### 15.1. Comparison Matrix

| Factor | Before | After | Question |
| --- | --- | --- | --- |
| Source revision | Commit A | Commit B | Which code or contracts changed? |
| Analyzer/version | Version X | Version X/Y | Did rule semantics change? |
| Rule config | Rule enabled | Rule enabled? | Was it disabled, excluded, or suppressed? |
| Module coverage | Module M | Module M? | Still analyzing the same source sets? |
| Completion | Complete | Complete? | Any timeouts or classpath errors? |
| Finding | Present | Absent | Caused by a fix or reporting change? |
| Regression test | Failing/reproducer | Passing expected behavior | What does runtime confirm? |

Grounded comparisons control unrelated variables. Whenever identical config cannot be maintained, clearly document differences and temper conclusions accordingly.

### 15.2. Runs Need Not Be Identical to Learn Something

If the tool was upgraded, you can still confirm a fix via code review, tests, and the new analyzer. However, **do not credit the finding's disappearance entirely to the code edit** if rules changed. Explicitly record independent evidence sources.

## 16. Writing a Short Yet Evidence-Sufficient Triage Comment

A pull-request comment should focus on:

1. **Conclusion and scope:** which warning, where, what classification?
2. **Rationale:** decisive path and conditions.
3. **Evidence:** tests, code, formulas, tool reports.
4. **Limitations:** which cases remain unexamined.
5. **Action:** fix, add tests, narrow suppression, open ticket, or investigate further.

### 16.1. Confirmed Issue Example

> **Confirmed — division by zero at `OrderMath.averageUnits`.** Current guard only rejects `packageCount < 0`, so `packageCount = 0` reaches division. Test `zeroPackagesCausesArithmeticException` reproduces `ArithmeticException`. Updated guard to `<= 0` and added `rejectsZeroPackages`. Conclusion applies only to this division; business rounding rules not verified.

### 16.2. False Positive Example

> **False positive in current `safeRatio` method.** Divisor is assigned only `-1` or `1` depending on `flag`; no path produces 0. Interval analysis may merge branches into `[-1, 1]`. Do not suppress rule elsewhere; reopen if assignments or call sites change.

### 16.3. Inconclusive Example

> **Inconclusive — taint path to JDBC.** Analyzer provides source-to-sink trace yet lacks a model for helper `QueryWrapper.bind`; unconfirmed whether parameters are bound or concatenated into SQL. Need to inspect implementation and test repository in isolation. Do not classify false positive until wrapper semantics are evidenced.

These notes can go into tickets with links to source revisions/tests/logs instead of pasting entire logs into comments.

## 17. IDE, Build, and CI: Proving Checks Actually Executed

### 17.1. IDE Is an Investigation Space, Not the Sole Assurance Source

IDEs display dataflow traces and quick fixes, yet results depend on inspection profiles, workspace indices, classpaths, plugin versions, and library support. Know whether a warning came from **current code** or a stale index state.

An effective approach:

- Open the exact reported file and method.
- Trace backwards to value origins and relevant guards.
- Cross-check caller, callee, and API contracts.
- Record assumptions if the analyzer misses an annotation or framework.
- Use builds/CI for archivable reports, not just IDE screenshots.

### 17.2. Maven and Gradle: Build Commands Do Not Automatically Imply Rules

Maven example:

```bash
mvn -B clean verify
```

This runs plugins/goals configured or bound to the lifecycle. It **does not automatically enable SpotBugs, PMD, SonarJava, or any taint analysis**. Bytecode analyzers require compiled classes; source analyzers may require matching classpaths/JDKs.

A report adequate for re-verification records **plugins, versions, configurations, and lifecycle bindings**. For Gradle projects, record exact executed tasks rather than vaguely writing “Gradle passed”.

### 17.3. CI Should Retain Artifacts and Completion Status

Example job metadata structure:

```text
Job: static-analysis
Revision: <commit SHA>
JDK: <version>
Build: <exact command>
Analyzer: <name/version/rule profile>
Modules: <included list>
Status: COMPLETED / FAILED / INCOMPLETE
Results: <artifact reference>
Duration/resource limit: <if relevant>
```

Never mix **job succeeded** with **property proved**:

- Job succeeded means only the workflow exited per exit policy.
- Analyzer emitting zero findings means none were found under that rule/config/scope.
- Proving a property requires stronger evidence and scope.
- Timeouts, classpath errors, or unexecuted scanners must surface as **incomplete/error**, never silently PASS.

### 17.4. Maintaining Redaction and Retention Policies

Scan outputs sometimes contain internal paths, hostnames, test payloads, customer names, or stack traces. When storing artifacts:

- Restrict access to authorized groups.
- Strip secrets and unnecessary personal data.
- Keep artifact versions/checksums or paths stable during the review window.
- Follow organizational retention policies.
- If data is masked, note clearly which parts were redacted.

Verifiability does not demand publishing raw logs to everyone; it requires **authorized reviewers to access sufficient evidence**.

## 18. Cross-Check Checklist for a Finding Record

An independent reviewer can use this checklist:

- [ ] Conclusion expresses **one clear property**, not “application is safe”.
- [ ] Exact commit/revision and module path included, plus symbol and location.
- [ ] Analyzer name, version, rule ID, and key configs included.
- [ ] Scope states entrypoints, paths, source sets, and relevant environment assumptions.
- [ ] Source, propagation, and sink described if dataflow finding.
- [ ] Key guards and path conditions verified.
- [ ] Abstract paths not confused with reproduced JVM execution paths.
- [ ] SAT/UNSAT/UNKNOWN interpreted accurately for the query and coverage.
- [ ] For false positives, **exclusion evidence** provided, not just “not reproduced”.
- [ ] For confirmed issues, matching evidence like inputs/tests or irrefutable in-scope argument provided.
- [ ] For fixed findings, commit and post-fix regression tests/reruns provided.
- [ ] For accepted risks, owner, rationale, expiration, and re-review conditions included.
- [ ] For inconclusive, cause and next steps stated.
- [ ] Logs and artifacts do not leak secrets or unnecessary data.
- [ ] Conclusion explicitly notes **what was not checked**.

This checklist does not make an unsound proof sound; it prevents missing evidence and ensures consistent reviews.

## 19. Practice Exercises

### Exercise 1 — Fixing an Overly Broad Conclusion

A ticket states: “SpotBugs passed, so there are no NPEs.”

**Task:** rewrite so others can verify it, without fabricating figures.

**Suggested answer:** “At commit [fill], job [fill] ran SpotBugs [version] with rule/profile [fill] on module [fill] and completed. No NPE findings were recorded within that scope. Results do not prove all entrypoints/libraries and all execution paths are free of NPEs.” Attach actual configs and artifacts.

### Exercise 2 — Choosing Evidence for Division by Zero

```java
static int ratio(int a, int b) {
    if (b < 0) {
        return 0;
    }
    return a / b;
}
```

**Task:** state path condition, bad condition, an error-proving input, and how to state scope.

**Suggested answer:** `PC = b >= 0`, `bad = b == 0`; choose `a = 8, b = 0`. Test `assertThrows(ArithmeticException.class, () -> ratio(8, 0))` provides evidence of one error path. Scope is the division inside this method, not every calculation in the system.

### Exercise 3 — False Positive Evidence

```java
int denominator = flag ? -1 : 1;
return 10 / denominator;
```

**Task:** write an argument refuting a division-by-zero warning in this snippet.

**Suggested answer:** both branches produce only `-1` or `1`, with no other assignment before division. Value set `{-1,1}` excludes 0. If an analyzer uses interval `[-1,1]`, it may warn falsely due to correlation-losing joins; record source revision and recheck triggers.

### Exercise 4 — Does Passing a Test Equal Proof?

A unit test confirms `divide(12, 3) == 4`.

**Task:** can we say the method never divides by zero?

**Suggested answer:** no. The test confirms one input. Inspect all paths to division, guards, and the domain of `b`; test `b = 0` or apply appropriate static reasoning.

### Exercise 5 — Finding Vanishes After Tool Upgrade

A finding disappears after upgrading analyzer from version A to B, while code stays identical.

**Task:** can it be marked FIXED?

**Suggested answer:** do not assume so. Rules/models/heuristics may have changed. Check release notes/config, the old reported path, and independent tests/reasoning. Without evidence the code itself was fixed, do not mark FIXED by source change.

### Exercise 6 — UNKNOWN and Coverage

A symbolic executor returns UNSAT for generated queries yet halts after hitting a loop-unroll bound of 5 iterations.

**Task:** what is the appropriate conclusion?

**Suggested answer:** “no violations found on paths encoded up to bound 5; paths beyond the bound remain unproved.” Record INCONCLUSIVE or PROVED_WITHIN_BOUND per organizational taxonomy, never claiming safety for arbitrary loops.

### Exercise 7 — Triaging a SQL Warning

An analyzer reports a request parameter reaching `Statement.executeQuery` through a helper. The helper might use `PreparedStatement` or concatenation, yet the helper is a closed library.

**Task:** what evidence is needed before calling false positive?

**Suggested answer:** check documentation and trustworthy implementation, source/artifact version, whether parameters are bound separately at the right sink, call paths, and config. If unverifiable, keep inconclusive/potential rather than false positive.

### Exercise 8 — Missing Revision

A report includes rule ID, line number, and stack trace without a commit hash. A week later the file was refactored.

**Task:** what is the main problem and how do you fix the process?

**Suggested answer:** reviewers do not know which code snapshot the report matches. Store commit hash or matching source artifact, working-tree state, module path, and CI job/report. Line numbers can shift after refactoring, so use proper symbols/fingerprints.

### Exercise 9 — Distinguishing Accepted Risk from False Positive

A team confirms an internal endpoint has an SSRF risk yet temporarily accepts it due to an egress firewall while filing an upgrade ticket.

**Task:** which status should be assigned?

**Suggested answer:** Accepted risk (per approval workflow), not false positive. Record threat model, privileges, egress policy, owner, and review date; compensating controls do not make the risky path disappear.

### Exercise 10 — Writing a Record for a Resource Leak

```java
static String read(Path path) throws IOException {
    InputStream in = Files.newInputStream(path);
    byte[] bytes = in.readAllBytes();
    in.close();
    return new String(bytes, StandardCharsets.UTF_8);
}
```

**Task:** identify the finding, an error path, fix, and evidence to store.

**Suggested answer:** if `readAllBytes` throws `IOException`, `in.close()` is skipped. Fix with `try-with-resources`, write a test with a fake throwing stream tracking `close`, record before/after source revisions, exception path, test, and analyzer rerun. To assert complete release, also check `close` semantics.

### Exercise 11 — Is a SARIF Report Enough?

A SARIF file has only rule ID, message, and location—no code flow, tool config, commit, or tests.

**Task:** can it serve as proof confirming a vulnerability?

**Suggested answer:** it is useful finding report data, yet insufficient to confirm path feasibility, attacker control, or runtime outcomes. Add source revision, rule/profile, trace, environment assumptions, and appropriate verification evidence.

### Exercise 12 — Recording Evidence Limitations

An H2 in-memory test confirms the repository uses parameterized SQL, yet production uses a different driver and also invokes stored procedures.

**Task:** state the appropriate conclusion.

**Suggested answer:** “Repository path tested on H2 binds values as parameters within test scope; stored-procedure paths and production driver remain unverified.” Needs extra integration tests/reviews; do not claim the entire database layer is proved free of SQL injection.

## 20. Reusable Concise Report Template

```text
TITLE:
  [Property + symbol + status]

FINDING:
  ID / rule / tool version:
  Source revision:
  Module / path / method / line:

CLAIM:
  One-sentence conclusion with clear scope.

SCOPE_AND_ASSUMPTIONS:
  Entry points:
  Input domain:
  Java/JDK semantics:
  Dependencies / configuration:
  Excluded behavior:

EVIDENCE:
  Source-to-sink or error path:
  Branch/path constraints:
  Input or model (if any):
  Reproduction test (if any):
  Raw report / CI job reference:

DISPOSITION:
  CONFIRMED / POTENTIAL / FALSE_POSITIVE / INCONCLUSIVE /
  FIXED_VERIFIED / ACCEPTED_RISK

ACTION_AND_VALIDATION:
  Code fix / narrow suppression / mitigation:
  Regression test:
  Rerun result:
  Remaining uncertainty:
  Reviewer / date / reopen trigger:
```

This template can be shortened for simple findings, yet never strip **scope and decisive evidence**. If a field is unverified, write “undetermined” instead of filling speculative data.

## 21. Summary

1. **A static analysis conclusion is valuable when others can re-verify it**, not merely when a tool displays a warning line.
2. State **property, scope, assumptions, method, evidence, decision, and limitations**; avoid claiming “the system is completely correct”.
3. **Revision, tool/rule version, configuration, and environment** are part of the evidence. Line numbers alone fail to reproduce once source changes.
4. **Analyzer traces, SAT models, and runtime reproductions** are distinct evidence tiers. Never conflate them.
5. **False positives require path-exclusion evidence**, not just “I couldn't reproduce it”.
6. **UNKNOWN/incomplete must remain inconclusive**. A green CI job does not automatically mean the property is proved.
7. **Fixed must be re-verified** by tests, reasoning, analyzer reruns, or suitable evidence; a vanishing finding may stem solely from configuration changes.
8. **SARIF aids result exchange**, yet the format itself supplies no evidence the analyzer failed to gather.
9. **Protect data in reports**: keep secrets, sensitive payloads, or user data out of public artifacts.
10. The reviewer's final question is: **“Given this code revision and these stated conditions, with what evidence can I independently verify this conclusion?”**

A quality record does not have to be long, yet it must be **accurate, traceable, and promise no more than the evidence truly warrants**. When teams keep this habit, Java warnings from IDEs, builds, and CI become actionable, auditable engineering data rather than an unclear pile of red and green badges.
