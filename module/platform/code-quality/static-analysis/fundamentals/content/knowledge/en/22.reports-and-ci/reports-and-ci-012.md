# Keeping Replay Commands and Evidence Readable for Developers

## Learning Objectives

After this lesson, you can:

- Explain why a Java static analysis warning is **not actionable enough** if developers cannot tell how to rerun it and trace the path to the defect.
- Structure a finding with **rule, location, impact, evidence path, feasibility conditions, verification method, remediation direction, and status**.
- Record the **exact command actually executed by CI** alongside commit, JDK, build tool, dependencies/classpath, analyzer config, rule profile, scan scope, and artifacts so others can reproduce it.
- Distinguish **reproducing the analyzer warning**, **reproducing the Java runtime failure**, and **assessing deployment-environment impact**.
- Recognize why a “0 findings” log can be untrustworthy when modules were skipped, classpaths were missing, scanners timed out, or baselines/suppressions hid results.
- Organize searchable CI reports and artifacts: PR summaries, links to logs/reports, SARIF where suitable, quality gate status, and exception rationales.
- Retain sufficient evidence for traceability **without leaking secrets, tokens, personal data, or internal info beyond authorized access**.
- Write a finding report, investigation workflow, and regression test for an NPE warning or untrusted data flow to SQL.

This lesson belongs to the **Reports and CI** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module covers static analysis principles for Java source and bytecode: control flow, data flow, abstract interpretation, defect and security rules; reading warnings, identifying false positives, and using tools in IDEs, builds, and CI. This lesson aims to turn technical findings into **information developers can act on to verify and fix defects**, rather than just adding another number to a dashboard.

> **Principle:** A good finding answers three questions: **“What can go wrong?”, “Why does the tool think so?”, and “How do I rerun/verify it?”**. A trustworthy CI report must also specify **“exactly what was analyzed, with which version and config, and whether the scan completed?”**.

## 1. Why Is “File + Line + Severity” Not Enough?

Suppose CI prints:

```text
HIGH   Possible null dereference
src/main/java/demo/CustomerFormatter.java:27
```

This is an initial pointer, yet insufficient to fix:

- **Which receiver** may be null?
- Does the null value originate from a **caller or another method**?
- Are there **branch conditions** ruling out the null path?
- Is this a **feasible runtime path** or an artifact of abstract over-approximation?
- Did the warning come from a **source analyzer or bytecode analyzer**?
- Can it be rerun on the exact **commit, Java version, and rule profile**?
- Is this a **new finding** or already baselined/suppressed?
- Once fixed, **which behavior test** proves the issue is resolved?

**Severity** conveys a tool or policy prioritization tier; it **does not prove** actual impact, path reachability, or exploitability.

### Comparing two styles of reporting

| Less useful report | Actionable report |
|---|---|
| “NPE at line 27” | “`name` can be null when `lookupName(id)` finds no record; `name.length()` dereferences without a guard” |
| “Run static analysis” | Records **exact CLI command from CI**, working directory, and needed dependencies |
| “High severity” | Rule ID, scope, rationale, and expected impact |
| Missing logs | Links to reports, build logs, incomplete statuses, and artifact hashes |
| “Fix required” | Suggests appropriate guard/contract and a JUnit regression case |
| “No findings” | “Scan COMPLETE; scanned 3 modules, 0 findings under profile R” |

**Readability** does not mean cutting details until evidence disappears. A good pattern provides a **concise PR summary** plus **expandable detailed technical evidence**.

## 2. Structure of an Actionable Finding for Developers

A finding record can be split into three layers.

### Layer A — One-minute readable summary

1. **Rule and short title:** e.g., `POSSIBLE_NULL_DEREFERENCE`.
2. **Address:** repository-relative path, symbol/method, source region.
3. **Problem:** receiver may be null; resource may stay open; untrusted source reaches sink.
4. **Evidence level:** possible / confirmed / spurious / needs investigation.
5. **Suggested action:** verify contract, fix null handling, or use parameter binding.

### Layer B — Technical path

- Entry point/caller or source.
- Branch conditions and relevant abstract states.
- Interprocedural calls and library methods.
- Heap objects, aliases, or receiver info.
- Sink/violation site plus why it qualifies as a sink.
- Modeling assumptions or limits: missing callees, reflection, dependencies, concurrency, configuration.

### Layer C — Reproducibility and auditability

- Actual analyzer command and working directory.
- Commit/snapshot and working-tree status.
- Analyzed source or bytecode/JAR.
- JDK, build tool, dependency versions, classpath.
- Analyzer engine, rule profile, query pack, baseline, suppressions.
- Scan scope/mode, timeouts, exit code, and COMPLETED/INCOMPLETE status.
- Traceable links to reports/logs and checksums when needed.

**You do not need to cram all three layers into one PR comment.** Display Layer A, link Layer B to reports/SARIF, and link Layer C to the CI manifest.

## 3. Java Example: Null Dereference Warning Across Two Methods

Consider a self-contained program:

```java
package demo;

public final class CustomerFormatter {
    private CustomerFormatter() {}

    static String lookupName(boolean found) {
        return found ? "Mai" : null;
    }

    public static int unsafeLength(boolean found) {
        String name = lookupName(found);
        return name.length(); // NPE when found == false.
    }

    public static int safeLength(boolean found) {
        String name = lookupName(found);
        return name == null ? 0 : name.length();
    }
}
```

In `unsafeLength(false)`:

```text
CustomerFormatter.unsafeLength(false)
            |
            v
      lookupName(false)
            |
            v
         return null
            |
            v
     name.length()
            |
            v
 NullPointerException
```

This is a **concrete Java counterexample**: `found=false` makes `lookupName` return null, then `unsafeLength` dereferences it. An interprocedural analyzer can detect this path if it tracks callee return values.

In `safeLength`, `name == null` eliminates the null-receiver path before `length()`. An NPE warning in `safeLength` merely because the callee can return null is a **false-positive candidate** requiring feasibility inspection.

### Informative finding card

```text
Finding ID: EXAMPLE-NPE-001
Rule: POSSIBLE_NULL_DEREFERENCE (illustrative rule name)
Primary location:
  src/main/java/demo/CustomerFormatter.java
  CustomerFormatter.unsafeLength(boolean)
  expression: name.length()
Potential defect:
  name can be null when lookupName(found) returns null.
Witness:
  found = false
Interprocedural flow:
  unsafeLength(false) -> lookupName(false)
  -> return null -> name.length()
Java outcome:
  NullPointerException
Confidence:
  Confirmed for the teaching example by direct reasoning.
Remediation:
  Establish the intended null contract, guard or use a
  domain-appropriate fallback; add runtime regression test.
Reproduction:
  See the recorded CI command and test instructions below.
```

**This is a hand-authored template**, not output from a real scanner run. Actual rule IDs and trace layouts must come from the tool in use.

## 4. Distinguishing Three Tasks Often Grouped Under “Reproduce”

| Goal | What must be recreated? | Evidence |
|---|---|---|
| **Reproduce the analysis** | Same scanner, rule, source/bytecode, scope, and config | Finding appears/disappears consistently in report |
| **Reproduce the runtime bug** | An input and Java execution triggering the actual failure | Observable test/exception/output |
| **Verify deployment impact** | Endpoints, feature flags, permissions, DB, network, or services in target env | Integration tests, audits/logs, and verified config |

A static analysis warning may **reproduce consistently** yet be a **false positive** from an over-broad model. A race bug may be real even if hundreds of test runs never hit that schedule. And an untrusted flow to a sink in source can carry **different impact** depending on runtime authorization.

### Recommended phrasing when reporting

**Prefer:** “Source–sink path exists under current model; verify config and feasibility.”

**Avoid:** “Exploited successfully” when only a static path exists.

**Prefer:** “Reproduced NPE with `found=false` on the stated build.”

**Avoid:** “Every call crashes” when only one input triggers failure.

**Prefer:** “Analyzer completed on three modules with zero findings for rule R.”

**Avoid:** “The app has no remaining bugs” merely because the report is empty.

## 5. Save the Exact Command Executed: Never Write Just “Gradle Scan”

The replay command is **part of the evidence**. Writing “ran static analysis with Gradle” omits:

- Root/working directory.
- Java/compiler version and build wrapper.
- Specific module/task.
- CLI flags and profile selection.
- Timeout parameters and full/incremental mode.
- Dependencies or artifacts built before the scanner.
- **Non-sensitive** configuration variables.
- Loaded ruleset/profile version.

Example for a project that **already configured** the SpotBugs plugin and task `:app:spotbugsMain`:

```bash
# Run from repository root in an environment with Gradle Wrapper.
./gradlew --no-daemon clean :app:classes :app:spotbugsMain
```

This command is **illustrative**, not executed in this lesson. `spotbugsMain` **exists only if the matching plugin/task is configured**; if your project uses another tool, record the exact project invocation. `clean` reduces stale-bytecode risk, though it does not pin dependencies or tool versions.

### “Suggested command” differs from “actually executed command”

In CI reports, distinguish:

```text
Command executed by CI:
  ./gradlew --no-daemon clean :app:classes :app:spotbugsMain

Command suggested to developer:
  ./gradlew --no-daemon :app:spotbugsMain

Difference:
  The developer's shorter command may reuse build output.
  If results differ, rerun the exact CI command.
```

**Convenient shorter commands may not reproduce fully.** When discrepancies arise, defer to the **verbatim CI invocation** with controlled working tree and artifacts.

## 6. Replay Recipes Must Record Pre-Command Conditions Too

Example developer instruction card:

```text
REPLAY RECIPE — hypothetical Gradle project example

Repository: example-java-service
Commit: EXAMPLE_FULL_COMMIT_SHA
Working tree: clean
Working directory: repository root
OS/shell: Linux + bash
Build wrapper: repository gradlew
JDK: EXAMPLE_VENDOR / EXAMPLE_JDK_BUILD
Tool: SpotBugs via configured Gradle plugin
Rule/profile: EXAMPLE_PROFILE_REVISION
Scope: :app main classes
Dependencies: pinned via lock/checksums (if configured)
Command:
  ./gradlew --no-daemon clean :app:classes :app:spotbugsMain
Expected artifacts:
  reports under configured build report directory
Success criteria:
  analyzer completed; report preserved; target finding checked
```

**All `EXAMPLE_*` values are placeholders.** Real incident recipes must replace them with CI-observed values—never leave placeholders while claiming “reproducible”.

### Never substitute branch names for commits

`main`, `feature/cleanup`, and tags can move to other commits. Record the exact **Git SHA**:

```bash
git rev-parse HEAD
git status --porcelain=v1 --untracked-files=all
git submodule status
```

If the working tree has **uncommitted edits**, matching `HEAD` does not guarantee matching source. When local edits must be analyzed, retain a **patch/snapshot with proper access control**, not just `dirty: true`.

With generated sources, LFS files, submodules, or external artifacts, one commit alone **may still be insufficient** to recreate build inputs.

## 7. Command Paths and Cross-Environment Portability

A pipeline may run on Linux while developers work on Windows. Record **both the original environment and valid adaptations**.

PowerShell example:

```powershell
# Run from repository root on Windows.
.\gradlew.bat --no-daemon clean :app:classes :app:spotbugsMain

# Record active JDK info.
java -version

# Record commit and working tree status.
git rev-parse HEAD
git status --porcelain=v1 --untracked-files=all
```

Differences that alter outcomes:

| Factor | Impact |
|---|---|
| `./gradlew` vs `.\gradlew.bat` | Different wrapper/shell syntax |
| Paths with spaces | Must quote properly in CLI args |
| Path separators and case sensitivity | Globs/excludes and file fingerprints may differ |
| JDK vendor and build | Bytecode/libraries/Java models may differ |
| Locale/encoding | Source/metadata and messages may differ |
| Environment variables | Profiles, network, and configs can be overridden |
| Network/repository mirrors | Fetched dependency versions can differ if unlocked |

**Do not blindly search-and-replace slashes** when writing runbooks. Verify the target shell command keeps identical meaning and referenced files exist.

## 8. JDK, Dependencies, and Bytecode: What Snapshot Info Is Needed?

A scanner command reproduces well only when **analysis inputs** stay equivalent.

### Three layers that can diverge

```text
Java source at commit C
        |
        v
Build with JDK A, compiler flags, dependencies D
        |
        v
Class files/JAR artifact H
        |
        v
Analyze with Tool T, Rule Pack R, Config K
        |
        v
Report F
```

With the same commit C yet different JDK/compiler or dependencies D, artifact H changes. Even when a scanner reads **source** instead of **bytecode**, inputs still include Java language level, generated code, annotation processors, and classpath.

### Details worth saving

- `java -version` and `javac -version` when relevant.
- `./gradlew --version` or `./mvnw --version` per build tool.
- Java source/target/release and Gradle/Maven-selected toolchain.
- Commit, clean/dirty state, source tree, and generated sources.
- **Resolved dependency graph** after conflict resolution, not just direct declarations.
- Runtime/compile/test/analyzer classpaths if they differ.
- JAR or build-output directory hashes, plus retrievable artifact locations.
- Versions of analyzer CLI, build plugins, rule packs, and custom models.

### Hashes verify integrity; they do not materialize missing files

On systems with `sha256sum`:

```bash
# Illustrative command on an actual artifact.
sha256sum build/libs/app.jar
```

PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "build\libs\app.jar"
```

Hashes verify whether two artifacts match bit-for-bit. Yet **if the artifact was deleted and cannot be rebuilt**, a hash string alone cannot rerun the scanner on that binary. Reproducibility needs **retrievable artifact storage or deterministic build recipes**.

## 9. Effective Analyzer Configuration Must Be Recorded

Configuration can come from multiple layers:

```text
Config file in Git
        |
        v
Build plugin defaults
        |
        v
CLI flags / CI variables
        |
        v
Server-side rule profile
        |
        v
Effective scanner configuration
```

Precedence depends on the product. Saving only the **committed config file** can be insufficient if CI overrides flags or server profiles shift.

### Config changes that can make findings vanish

| Change | Possible effect |
|---|---|
| Disabling `NULL_DEREFERENCE` | Stops reporting even while bug remains |
| Excluding `:repository` module | Loses repository SQL source→sink paths |
| Changing nullness defaults | Misses or adds NPE paths |
| Reducing interprocedural depth | Breaks caller-to-callee links |
| Switching to incremental mode | Depends on caches/summaries and touched regions |
| Adding suppressions | Raw finding may exist while report filters it |
| Updating baseline | New finding becomes “existing” for the gate |
| Shortening timeouts | Parts of analysis get skipped |
| Upgrading engine/models | Warning set shifts even on unchanged source |

**A missing finding** can be a true fix or a policy change. When comparing two runs, inspect **effective config + raw report + completion status**.

## 10. Distinguishing Detection Scope from Reporting Scope

Two layers can differ:

1. **Detection scope:** which modules, files, entry points, and methods did the scanner actually analyze?
2. **Reporting/gating scope:** which warnings surface/block in PRs, such as new-code-only findings?

Example:

```text
Full analysis:
  scans :api, :service, :repository

PR changed-code gate:
  shows only findings attributable to changed lines

Raw report:
  one NPE finding in :service

PR summary:
  "No new blocking findings" because its line is unchanged
```

**“PR has zero new blocking findings per gate”** differs completely from **“scanner found no bugs”**.

### Why interprocedural analysis sharpens this distinction

A library `:common` changes a return contract from **non-null** to **nullable**. The caller in `:service` was untouched, yet its dereference is now risky.

If the gate watches only lines in `:common`, the finding in `:service` may stay hidden. To verify, determine:

- Did the analyzer recompute affected summaries/call graphs?
- Was the raw finding generated?
- Did baselines and fingerprints map properly across the change?
- Is the gate designed to guard **new code** or **newly introduced defects across the dependency graph**?

**In reports, state both “scan coverage” and “display filter”.**

## 11. Run Logs, Exit Codes, and Completion Status

A command exiting 0 **does not automatically prove all modules were scanned**. Some tools finish whatever they can analyze while logging warnings:

- Module skipped due to missing classpath.
- Bytecode absent because incremental build skipped compilation.
- Parser unsupported Java syntax construct.
- Solver timed out on a group of paths.
- Rule engine disabled a rule on error.
- Report filtered before saving.

Distinguish statuses:

| Status | Meaning | Suggested CI action |
|---|---|---|
| **COMPLETE** | Promised analysis ran and produced reports | Evaluate findings and quality gate |
| **INCOMPLETE** | Important files/rules/paths went unprocessed | Block or require dedicated review; do not mark safe |
| **FAILED** | Build/scanner failed to run validly | Fix infra or config; never log “0 findings” |
| **UNKNOWN** | Cannot verify scope/completion | Gather logs; never PASS on detection |
| **SKIPPED_BY_POLICY** | Intentionally omitted per policy | Document excluded rules/modules and approval |

**Status names here are runbook conventions**, not universal product enums.

### In Bash, never let pipes mask exit status

When using `tee` to print and save logs:

```bash
# Example Bash environment with configured Gradle task.
set -o pipefail
./gradlew --no-daemon :app:spotbugsMain 2>&1 | tee scan.log
status=$?
printf 'scan_exit_code=%s\n' "$status"
exit "$status"
```

`set -o pipefail` lets the pipeline return failure when the analysis command fails instead of taking `tee`'s exit code. Still, this **does not replace** checking logs for “skipped/incomplete” warnings, nor guarantee plugins emitted reports if tasks misbehave.

**Do not copy pipeline snippets into Windows PowerShell assuming identical `pipefail` behavior:** exit-code propagation differs per shell; implement according to your actual shell semantics.

## 12. Recording Exact Commands Without Leaking Secrets

Real commands may include:

```text
--token=<sensitive>
--password=<sensitive>
--repository-url=https://user:secret@host/...
```

**Never store literal credentials in issues, PR logs, or public artifacts** just for reproducibility.

### Two layers for recording commands

**Developer-safe trace:**

```text
Command:
  ./gradlew --no-daemon :app:spotbugsMain
Scanner profile:
  quality-profile-2026-12
Secret sources:
  CI secret manager key reference (name only, no value)
CI environment:
  JDK/build image digest, non-sensitive variables
```

**Replayable setup:** Reconstruct invocations via versioned runner/scripts, injecting credentials **through a secret manager with proper access control** when needed. If a secret value alters analysis behavior, document how to verify **secret version/identity** per policy without exposing values.

### Risk of dumping the full environment

Running `env`, `printenv`, dumping process arguments, or printing all CI variables leaks tokens/passwords into artifacts. Log only an **allowlist of non-sensitive metadata**:

- JDK version.
- Analyzer version.
- Profile ID/revision.
- OS/image digest.
- Locale/timezone when relevant.
- Names of allowed config variables—never secret values.

**Do not publish hashes of weak or low-entropy secrets** thinking “a hash is not a secret”; hashes can allow guessing values.

## 13. Path Evidence: CFG, Data Flow, and Feasibility Conditions

An analyzer trace might look like:

```text
1. Controller.handle(request)
2. id = request.getParameter("id")        [source]
3. Service.lookup(id)
4. normalized = normalize(id)
5. Repository.buildQuery(normalized)
6. Statement.executeQuery(sql)           [sink]
```

Such a call path **explains** the data relationship, yet still needs verification:

1. Is request data genuinely **externally controlled**?
2. Does `normalize` merely transform strings, or properly neutralize for the sink?
3. Does `buildQuery` actually concatenate data into **SQL syntax**?
4. Can every branch and caller in the trace happen in **one execution**?
5. Are JDBC libraries, wrappers, dependencies, and profiles modeled accurately?

**Data flow** tracks values; **taint tracking** tracks dependency from untrusted data, including across operations like string concatenation.

### Do not jump from abstract paths to reproduced bugs

Let:

\[
PC = \text{branch conditions that must hold},
\]

\[
Error = \text{property-violation condition}.
\]

To prove a defect path feasible within the model:

\[
PC \land Error
\]

must have a **consistent solution** under Java semantics and the assumed environment.

`SAT` in an **over-approximated model** proves only that the encoded constraints have a solution—**not necessarily a real Java input**. `UNSAT` rules out only the modeled conditions; `UNKNOWN` never means safe.

### Example spurious path from correlated variables

```java
static int safeDivide(boolean flag) {
    int x = flag ? 0 : 1;
    int y = flag ? 1 : 0;
    return 10 / (x + y);
}
```

For both `flag=true` and `flag=false`, `x+y=1`. A non-relational interval domain can infer `x,y∈[0,1]` and think `x=y=0` is possible. Reporting “possible division by zero” is a **spurious path needing verification**, not a real bug.

When documenting such findings, record **which correlation was lost at the join** if that explains the false positive.

## 14. Interprocedural Evidence: Which Method Transfers Data?

In Java, a warning in one method may originate in another:

```java
final class NameRepository {
    static String find(boolean found) {
        return found ? "Mai" : null;
    }
}

final class NameService {
    static int displayLength(boolean found) {
        String name = NameRepository.find(found);
        return name.length();
    }
}
```

A useful evidence chain:

```text
NameService.displayLength(false)
  -> NameRepository.find(false)
  -> return null
  -> name.length()
  -> NullPointerException
```

**Do not list only method names.** Explain **which value** flows via arguments/returns/fields and **which conditions** trigger the dangerous value.

### Limits to note on long paths

- Is dynamic dispatch involved via interfaces/overrides?
- Can callers supply alternative implementations?
- Are library callees unanalyzed or represented only by summaries?
- Can heap aliasing mutate the same field via another reference?
- Do exceptional/`finally` paths change state before the sink?
- Are framework/reflection entry points uncaptured?

An honest report discloses unverified assumptions rather than claiming one path definitely runs.

## 15. Runtime Evidence with JUnit: Reproducing an NPE

For `demo.CustomerFormatter` in section 3, you can write a JUnit 5 test:

```java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class CustomerFormatterTest {
    @Test
    void nullResultCausesTheExistingBug() {
        assertThrows(
            NullPointerException.class,
            () -> CustomerFormatter.unsafeLength(false)
        );
    }

    @Test
    void guardedImplementationIsSafe() {
        assertEquals(0, CustomerFormatter.safeLength(false));
        assertEquals(3, CustomerFormatter.safeLength(true));
    }
}
```

**This test proves the bug currently exists**, not the desired post-fix product behavior.

If business rules dictate “missing customer returns 0”, fix `unsafeLength` with a guard and assert the intended contract:

```java
@Test
void noCustomerReturnsZeroAfterFix() {
    assertEquals(0, CustomerFormatter.safeLength(false));
}
```

In real projects, a domain exception may be right instead of 0; determine the **contract before fixing**. Never pick a fallback just to quiet a warning.

### Recording test commands

When a project **uses Gradle and JUnit Jupiter**:

```bash
# Illustrative command from repository root, assuming module :app exists.
./gradlew --no-daemon :app:test \
  --tests "demo.CustomerFormatterTest"
```

In real runbooks, record the **actually executed command**, test reports, and JDK. **Never claim illustrative commands were run here.**

## 16. Security Example: From Request to SQL Sink

Consider:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;

final class CustomerRepository {
    static void unsafeLookup(String customerId, Connection conn)
            throws SQLException {
        String query =
            "SELECT name FROM customers WHERE id = '" + customerId + "'";
        try (Statement statement = conn.createStatement()) {
            statement.executeQuery(query).close();
        }
    }

    static void parameterizedLookup(String customerId, Connection conn)
            throws SQLException {
        String query = "SELECT name FROM customers WHERE id = ?";
        try (PreparedStatement statement = conn.prepareStatement(query)) {
            statement.setString(1, customerId);
            statement.executeQuery().close();
        }
    }
}
```

Suppose `customerId` arrives from an untrusted HTTP request. In `unsafeLookup`, data enters **dynamic SQL syntax** via concatenation. In `parameterizedLookup`, binding parameters at `?` separates **values** from **SQL syntax** at that slot.

### An actionable SQL finding

```text
Rule: SQL_TAINT_FLOW (example ID)
Source:
  HTTP request parameter "customerId"
Interprocedural path:
  Controller -> Service -> CustomerRepository.unsafeLookup
Sink:
  Statement.executeQuery(query)
Evidence:
  customerId is concatenated into the SQL statement.
Recommended code-level fix:
  Use PreparedStatement and bind the value.
Verification:
  Run analyzer fixture on both unsafe and parameterized variants.
  Add DB integration test for intended query behavior.
Deployment impact:
  Not yet assessed; DB privileges and endpoint access required.
```

**Never write “data exploited”** merely because a static analyzer found a taint path. Nor treat `PreparedStatement` as an **authorization** fix: users can still access unauthorized records if access checks are missing.

### Two-way regression verification

| Fixture | Condition | Expectation under SQL-syntax rule |
|---|---|---|
| `unsafeLookup` | Untrusted input concatenated directly into SQL | **Finding emitted** |
| `parameterizedLookup` | Value bound to matching placeholder | **No finding** for this rule |

Ensure the analyzer **knows the untrusted source**: scanning a standalone method taking `String` without modeling the parameter as a source or having an HTTP caller proves nothing if no taint path appears.

## 17. Using SARIF or Structured Reports to Preserve Traces

**SARIF (Static Analysis Results Interchange Format)** is an interchange format for static analysis results. A record links rule, location, message, and flow/path details.

An **illustrative structurally valid condensed SARIF** example, not real tool output:

```json
{
  "version": "2.1.0",
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "EXAMPLE_ANALYZER",
          "rules": [
            {
              "id": "POSSIBLE_NULL_DEREFERENCE",
              "shortDescription": {
                "text": "Possible null dereference"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "POSSIBLE_NULL_DEREFERENCE",
          "message": {
            "text": "name may be null before name.length()"
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/demo/CustomerFormatter.java"
                },
                "region": {
                  "startLine": 12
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

`startLine` here is an **illustrative value**, not measured from any external workspace file. This JSON shows only **rule, message, and location**; representing full dataflow traces requires SARIF fields like `codeFlows`/`threadFlows` when emitted by the tool.

**Not all analyzers export SARIF or identical detail.** When tools output custom JSON/XML, keep raw outputs and convert to a team-supported format without losing evidence or scanner status.

### Do not let the UI viewer become the sole data source

A CI platform UI may show only findings remaining after baselines/suppressions. Keep **raw reports** (under proper access control) and log downstream filter steps for root-cause audits.

## 18. Designing PR Summaries Without Overloading Reviewers

A 500-line comment in a PR is unreadable. Split it:

**Summary section:**

```text
Java static analysis — PR #EXAMPLE
Scan: COMPLETE (3 modules)
New blocking findings: 1
Existing findings: 8
Suppressed by approved policy: 2
Changed-code gate: FAIL
Rule affected: POSSIBLE_NULL_DEREFERENCE
Finding: demo.CustomerFormatter.unsafeLength
Evidence: lookupName(false) returns null; name.length() dereferences
Action: establish null contract and add regression test
Replay: link to runbook + exact recorded CI command
Report: link to SARIF/JSON artifact
```

**Drill-down section:** links to reports, call chains/flows, source context, tests, manifests, and logs.

A good summary:

- States **scanner status** before finding counts.
- Surfaces **actionable findings** first instead of dumping full history.
- Links to **code lines and flows**, not just rule names.
- Keeps secrets out of PR messages.
- Never reports “fixed” when merely **suppressed**.

### Zero-new-findings scenario

**Prefer writing:**

```text
Scan COMPLETE; policy revision R; 0 new blocking findings;
raw report available; baseline and scope recorded.
```

**Avoid writing:**

```text
Everything is secure. No bugs exist.
```

## 19. One-Page Report Template for Developers

A finding can follow this template:

```markdown
## [POSSIBLE_NULL_DEREFERENCE] Null return can reach length()

**File:** src/main/java/demo/CustomerFormatter.java
**Symbol:** demo.CustomerFormatter.unsafeLength(boolean)
**Status:** Confirmed in teaching example; needs application triage
**Scan:** COMPLETE, policy EXAMPLE_PROFILE_REVISION

### Why was it reported?
lookupName(false) returns null; name.length() dereferences it.

### Evidence path
unsafeLength(false) -> lookupName(false) -> null -> length()

### Rerun scanner
From repository root on commit EXAMPLE_FULL_COMMIT_SHA:
./gradlew --no-daemon clean :app:classes :app:spotbugsMain
(Only if task/plugin configured; otherwise use exact CI invocation.)

### Verify on JVM
Run demo.CustomerFormatterTest; witness: found=false.

### Remediation
Define null contract; guard before dereference;
add regression for expected business behavior.

### Supporting evidence
CI job ID, report artifact, log, tool/JDK versions,
rule profile digest and analysis manifest.
```

This is a **Markdown template inside a code block** with synthetic task/commit names. In real PRs, substitute observed facts and authorized links to logs/reports.

### Why use repository-relative paths?

Runner absolute paths like `/home/runner/work/build123/...` differ from developer machines. Repository-relative paths align consistently, yet **locations are meaningful only when tied to the exact commit/source snapshot**.

## 20. Reproducibility Manifest Accompanying Reports

A structured manifest explains **why two scans differ**:

```yaml
# ILLUSTRATIVE TEMPLATE; not data from an executed job.
run:
  id: "EXAMPLE_CI_RUN_1042"
  status: "COMPLETE"
  timestamp_utc: "2026-12-14T04:00:00Z"
  exit_code: 0

source:
  repository: "example-java-service"
  commit: "EXAMPLE_FULL_COMMIT_SHA"
  working_tree_clean: true
  source_tree_digest: "EXAMPLE_TREE_SHA256"

build:
  os: "EXAMPLE_OS_VERSION"
  shell: "bash"
  jdk: "EXAMPLE_VENDOR_JDK_BUILD"
  wrapper: "gradlew"
  wrapper_version: "EXAMPLE_GRADLE_VERSION"
  resolved_dependencies_digest: "EXAMPLE_DEPS_SHA256"
  bytecode_artifact_digest: "EXAMPLE_JAR_SHA256"

analysis:
  tool: "EXAMPLE_ANALYZER"
  tool_version: "EXAMPLE_TOOL_VERSION"
  rule_profile_digest: "EXAMPLE_PROFILE_SHA256"
  effective_config_digest: "EXAMPLE_CONFIG_SHA256"
  baseline_digest: "EXAMPLE_BASELINE_SHA256"
  mode: "full"
  modules: [":app", ":common"]
  excluded_globs: ["**/generated/**"]
  timeout_seconds: 600
  completed_modules: [":app", ":common"]
  incomplete_reasons: []

replay:
  working_directory: "repository-root"
  command: "./gradlew --no-daemon clean :app:classes :app:spotbugsMain"
  command_source: "CI pipeline revision EXAMPLE_PIPELINE_COMMIT"

outputs:
  report_format: "SARIF"
  report_digest: "EXAMPLE_REPORT_SHA256"
  log_digest: "EXAMPLE_LOG_SHA256"
  total_raw_findings: 9
  new_blocking_findings: 1
```

Template values are **synthetic**, not measured results from a real scan. Fields like `timeout_seconds` or `completed_modules` must come from real tools/CI when available; **never invent parameters unsupported by the analyzer**.

### Which evidence is mandatory?

| Group | Required record | Purpose |
|---|---|---|
| Code snapshot | Commit + dirty state + code generation | Know what was analyzed |
| Build | JDK, wrapper, dependency locks, binary hashes | Recreate artifacts/classpath |
| Analyzer | Tool/rule versions, resolved config | Reproduce semantics and rule selection |
| Scope | Include/exclude, modules, full/incremental | Distinguish narrow vs. full scans |
| Command | Working directory, shell, invocation, exit status | Rerun exact analysis |
| Output | Reports, logs, completion state, hashes | Cross-check and audit |
| Governance | Baseline, suppressions, waivers, gate policy | Understand why findings show/hide/block |

Hashes verify **integrity**, yet rerunning requires **retrievable real artifacts**. Never save a SHA while deleting JARs/query packs and claiming reproducibility.

## 21. Comparing Two Reports: Go Beyond Warning Counts

Suppose two runs:

| Attribute | Run A | Run B |
|---|---|---|
| Commit | `C1` | `C1` |
| Raw findings | 12 | 12 |
| Rule pack | `R1` | `R2` |
| Classpath | `D1` | `D2` |
| Baseline | `B1` | `B1` |
| Scan completion | COMPLETE | COMPLETE |

Identical counts of 12 **do not prove identical warning sets**. Four old findings could have vanished while four different findings appeared.

### Sound comparison steps

1. Compare **source/artifacts**: commit, dirty state, bytecode hash.
2. Compare **engine/rules/query packs**.
3. Compare **classpath/dependencies and JDK**.
4. Compare **scope, entry points, mode, caching, and completion**.
5. Compare **raw findings by rule + symbol + evidence path**, not count alone.
6. Compare **baselines/suppressions/gate decisions** separately from raw findings.

### Fingerprints resistant to line-shift noise

A conceptual key:

```text
(rule_id, repository_relative_path, method_symbol,
 semantic_location, dataflow_signature)
```

No fingerprint survives all refactors. Line additions, file renames, or AST restructurings can shift mappings. When scanners support stable fingerprints, record the **fingerprint logic version** and check collisions/mismatches.

### Bitwise reports vs. finding-set equivalence

Two raw reports can have different file hashes because:

- Timestamps and run IDs differ.
- JSON element ordering shifts.
- Absolute paths differ.
- Exporter format versions changed.

Yet normalized finding sets may remain equivalent. Clarify beforehand whether you check:

- **Bitwise identical**: byte-for-byte identical reports.
- **Finding set identical**: matching rules/locations/flows after normalization.
- **Same gate decision**: identical PASS/FAIL under policy.

**Identical gate decisions do not prove two finding sets are identical.**

## 22. Protecting Information When Saving Logs and Reports

Static analysis can embed source context, parameter names, and sensitive data flows into reports. CI logs can also hold:

- URLs carrying query tokens.
- Environment variables.
- Private source code or internal paths.
- Internal service names, API endpoints, and usernames.
- Sample payloads or exceptions containing PII.

Enforce storage policies covering **access controls and retention periods**.

### Practical rules

1. Never embed **direct secrets** in command strings, PR comments, or issues.
2. Reference **secret-manager key names/identities** per policy for secret settings.
3. Redact sensitive data in broadly shared reports while retaining originals in restricted stores if policy permits.
4. Bind artifacts to **CI jobs and commits** rather than just `report.sarif`.
5. Define retention windows balancing debugging, audits, and legal/internal rules.
6. Check whether reporters dump full environments or command arguments.
7. Never place real customer data inside public Java test fixtures.
8. When testing security findings, use **authorized** test endpoints/DBs; never probe third-party services without authorization.

### Readability does not mean publishing all evidence publicly

PR comments need only **rule, code path, and action**. Infrastructure/secret details belong in access-controlled artifacts with appropriate links and permission notes.

## 23. Triaging a Spurious-Path Finding: Document Why It Was Rejected

Take `safeDivide` from section 13. A checker flags division by zero because the post-join interval includes 0.

Instead of writing “tool bug, ignore”, document:

```text
Finding: EXAMPLE-DIVZERO-07
Rule: POSSIBLE_DIVIDE_BY_ZERO
Code: safeDivide(boolean flag)
Candidate abstract state: x in [0,1], y in [0,1]
Suggested error: x=0, y=0

Concrete branch relations:
  flag=true  => x=0, y=1
  flag=false => x=1, y=0
Therefore x+y=1 for all valid inputs.

Feasibility:
  No Java boolean input realizes x=0,y=0.

Classification:
  Verified false positive for reachable /0 in this method.

Follow-up:
  Add negative fixture to analyzer regression suite.
  Track abstraction refinement or suppression with scope/reason.
```

This rationale is **independently auditable**. When a new analyzer version arrives, rerun the fixture to confirm whether the FP is resolved.

### Never apply the FP label to other cases

- **Not reproduced in a few tests**: insufficient to confirm false positive.
- **Real bug with accepted risk**: accepted risk, not FP.
- **Scanner lacks Java feature support**: unsupported/incomplete, not true negative.
- **Excluded module**: no result exists for that module.
- **External control reduces impact**: mitigation; does not necessarily make the code path false.

## 24. CI Gates: Readable Reports Must State Decisions and Reasons

A pipeline may follow:

```text
Checkout commit
      |
      v
Build + dependency resolution
      |
      v
Analyzer full/incremental scan
      |
      v
Validate completion + preserve raw report
      |
      v
Apply baseline/suppressions/exceptions
      |
      v
Quality gate PASS / FAIL / INCOMPLETE
      |
      v
Post concise PR summary + artifact links
```

**If the quality gate is “zero new high-severity findings”**, reports should state:

- **Raw** high-severity count.
- **Existing** high-severity count in baseline.
- **New** high-severity count.
- Findings covered by valid waivers.
- Any incomplete/skipped modules.
- Which profile the gate logic applied.

Never emit bare `PASS`/`FAIL` without rationale, and never game classification by auto-baselining new warnings.

### Distinguish three sources of changing results

| Cause | Example | How to present |
|---|---|---|
| **Code changed** | Added proper guard, NPE vanished | “Finding fixed; regression test added” |
| **Rule/model changed** | Added source model, previously missed taint flow appears | “Detection capability expanded” |
| **Policy/report changed** | Suppression or baseline hides finding | “Finding persists, governed under exception/baseline” |

A trustworthy reporting system helps developers **see causes** rather than watching trend lines go up and down blindly.

## 25. Runbook: From PR Comment to Local Developer Reproduction

Scenario: CI blocks a PR on a null dereference warning in `CustomerFormatter.unsafeLength`, yet the developer's IDE shows nothing.

### Step 1 — Read rule and evidence path

Identify receiver `name`, null source `lookupName`, and condition `found=false`. Do not fix based on severity alone.

### Step 2 — Check out exact commit and source state

Check `git rev-parse HEAD`, dirty state, and generated sources. Uncommitted local edits in an IDE differ from CI's snapshot.

### Step 3 — Compare JDK, build, and artifacts

Check wrapper, dependency locks, Java version, and bytecode/scanner inputs. CI may have scanned stale `.class` files or local may be uncompiled.

### Step 4 — Run exact recorded scanner command

Do not swap `:app:spotbugsMain` for another command when reproducing initial findings. Use the **manifest-recorded command**, shell, and working directory.

### Step 5 — Rerun and inspect reports

Confirm the file was analyzed, rules enabled, full/incremental mode matched, and logs show no incompleteness. Inspect raw findings and suppressions.

### Step 6 — Reproduce Java runtime failure if feasible

In our fixture, `CustomerFormatter.unsafeLength(false)` throws NPE. Use tests to pin the **exact witnessing input**.

### Step 7 — Fix per contract

If a missing customer is valid, handle null. Otherwise throw an early domain exception or enforce caller invariants. Base decisions on product requirements.

### Step 8 — Verify the fix

Run runtime regressions and the analyzer under an equivalent profile; confirm the specific finding vanished because **code changed properly**, not via suppression.

### Step 9 — Save before-and-after evidence

Link fix commit, test reports, scanner reports, rule versions, build links, and closure rationale.

### Step 10 — If unable to reproduce

Document remaining differences (tool, classpath, profile, scope, cache, source/bytecode) and mark **needs investigation**. Never mark false positive merely because local scans stayed quiet.

## 26. Self-Check Exercises

Each exercise asks for an answer usable in real code reviews. When data is missing, state **which evidence is needed** rather than guessing.

### Exercise A — Warning with only a line number

CI reports “NullPointerException at file X, line 42” with no rule ID or call path. List at least four kinds of details needed for a developer to act.

### Exercise B — Same commit, different source

Local and CI share `git rev-parse HEAD`, yet local has uncommitted Java edits. Can you say both analyses used identical source?

### Exercise C — Imprecise scan command

A runbook says “run Gradle analysis” without naming modules, tasks, tool profiles, or working directory. Why is it insufficient to reproduce?

### Exercise D — Empty output from skipped scanner

A module lacks bytecode so the scanner skips it; the report shows 0 findings and exit code 0. How should CI report this?

### Exercise E — JUnit vs. analyzer

JUnit `assertThrows(NullPointerException.class, () -> unsafeLength(false))` passes. Does that prove the static analyzer detected the NPE?

### Exercise F — Writing short evidence

For `CustomerFormatter.unsafeLength(false)`, state the null source, sink location, and witnessing input.

### Exercise G — Zero new does not mean zero raw

A scanner emits 20 raw findings: 18 in baseline and 2 with approved waivers. The gate sees no new blocking findings. How should results be phrased?

### Exercise H — Taint path to SQL

Suppose a request parameter passes through two methods and concatenates into `Statement.executeQuery(String)`. What does a report saying only “SQL injection risk” omit?

### Exercise I — PreparedStatement

`PreparedStatement` uses `?` and `setString` for an input value. Should it be called SQL injection merely because untrusted data reaches the DB?

### Exercise J — JDK impact

CI compiles on JDK A and a developer compiles on JDK B at the same Git commit. Can artifacts be assumed identical? What must be recorded?

### Exercise K — Finding fingerprints

Adding three comment lines shifts a warning from line 42 to 45. Why can comparing line numbers alone misreport new/resolved findings?

### Exercise L — Command with tokens

A CI job invokes a scanner with `--token=SECRET_VALUE`. How do you keep replayability without leaking the secret into PR reports?

### Exercise M — SAT result

An abstract path has SAT constraints in an interval domain yet no concrete Java input reaches that path. Can you record “confirmed runtime bug”?

### Exercise N — Missing source model

A taint analyzer does not know an HTTP wrapper returns untrusted data. Reports show zero source-to-sink paths. Is that proof the app has no injections?

### Exercise O — Raw vs. gate differences

Code did not change; policy lowered a rule's severity from HIGH to LOW. The gate flipped FAIL to PASS while the raw finding stayed. What is an accurate description?

### Exercise P — Bash pipes and exit codes

Command `analyzer | tee scan.log` omits `pipefail`. Why can the pipeline return 0 even when the analyzer fails?

### Exercise Q — JSON reports with different hashes

Two reports hold identical normalized findings yet differ in timestamps and element ordering. Must you conclude both runs differed semantically?

### Exercise R — Post-fix tests

After fixing an NPE by returning 0 when a customer is missing, what should product regression tests assert? Should the old `assertThrows` remain the final target?

### Exercise S — “Dirty” working tree

A developer analyzes uncommitted local edits and saves only `HEAD`. Is that enough for someone else to rebuild?

### Exercise T — Retrieving artifacts

A manifest records a JAR hash, yet the artifact store deleted the JAR and no dependency lock exists. Can the scanner be re-run on the exact same bytecode?

### Exercise U — Control test suites

An analyzer regression suite has only expected-absent safe cases. What happens if the rule turns off completely?

### Exercise V — PR review plan

A reviewer has 60 seconds to scan CI results and 5 minutes to investigate. Design what information appears at both tiers.

### Answers and explanations

| Exercise | Answer |
|---|---|
| **A** | Needs rule ID, method/receiver, null origin, branch conditions and call chain, analyzer version/config, replay instructions, and evidence level. |
| **B** | **No.** Identical `HEAD` yet different working tree. Use clean checkouts or authorized retrievable patches/snapshots. |
| **C** | Module/task, CLI flags, scope, profile, JDK, working directory, and artifacts change outputs. Record the exact CI command plus preconditions. |
| **D** | **INCOMPLETE/FAIL/ESCALATE** per policy, never “safe”. Record the skipped module and missing-bytecode reason. |
| **E** | **No.** JUnit confirms runtime Java failure; testing the scanner requires running the analyzer and checking the rule's finding at the right location. |
| **F** | Null source: `lookupName(false)`; sink/dereference: `name.length()`; witness: `found=false`; Java outcome: `NullPointerException`. |
| **G** | “Scan COMPLETE; 20 raw findings, 18 baseline, 2 policy waivers; 0 new blocking findings; gate PASS per policy”, plus revision and valid waiver checks. |
| **H** | Omits source, interprocedural propagation, sink, SQL concatenation, execution conditions, and context/versions. |
| **I** | **Not automatically.** Proper parameter binding separates values from SQL syntax; still verify other queries and authorization independently. |
| **J** | **No.** Record JDK vendor/build, compiler flags, bytecode/JAR hashes, dependencies, and selected module toolchains. |
| **K** | Line numbers shift while expressions/rules stay unchanged; use rules, symbols, logical locations, and appropriate flows/fingerprints. |
| **L** | Use an authorized secret manager/runner; log redacted commands, allowed config names/identities, and keep a recipe able to inject secrets securely. |
| **M** | **No.** SAT in an abstract over-approximation does not prove a concrete Java witness; verify feasibility and semantics. |
| **N** | **No.** Missing source models cause false negatives; model the wrapper or verify via real callers. |
| **O** | “The raw finding still exists while policy severity/gate changed; code was not fixed merely because the gate PASSED.” |
| **P** | Without `pipefail`, pipeline exit status usually comes from the last command `tee`; `tee` succeeding masks analyzer failure. |
| **Q** | **No.** Differences may be metadata/ordering only; compare normalized finding sets and define equivalence level. |
| **R** | Assert `safeLength(false)==0` per new contract. `assertThrows` serves only to document the old bug/analyzer fixture, not desired post-fix behavior. |
| **S** | **No.** Keep patches/snapshots and staged/unstaged/untracked states; commit SHA alone does not specify local edits. |
| **T** | **No.** Hashes do not regenerate bytes; retrievable real artifacts or reproducible binary builds are needed. |
| **U** | Can produce **false PASS** when rules disable silently. Maintain expected-present positive controls and verify analyzer completion. |
| **V** | 60 seconds: scan/gate status, top new findings, file/method, one-sentence cause, action, and links. 5 minutes: flow, conditions, repro command, tests, config/JDK/artifact, reports/logs, and model limits. |

## 27. Final Checklist

Before publishing a finding or Java static analysis report to developers:

1. **Rule and property:** Does the title reflect the rule's technical meaning without inflating “possible” into “confirmed”?
2. **Location:** Are repo-relative path, symbol, and problematic expression included?
3. **Evidence path:** Are source/caller, transformations, conditions, and sink/receiver shown?
4. **Feasibility:** Are CFG/abstract traces distinguished from concrete Java inputs?
5. **Java semantics:** Were nullness, overflow, aliasing, dynamic dispatch, exceptional paths, and concurrency considered where relevant?
6. **Replay command:** Are **exact CI invocation**, cwd, shell, and preconditions recorded?
7. **Snapshot:** Are commit, dirty state, generated sources, and binary/artifact versions recorded?
8. **Toolchain:** Are JDK, build wrapper, analyzer version, rule pack, and dependencies recorded?
9. **Scope:** Are modules, includes/excludes, full/incremental mode, detection, and gating scopes explicit?
10. **Completion:** Are logs, statuses, and skip/timeout causes preserved instead of silently returning 0?
11. **Structured report:** Are SARIF/JSON/XML or equivalent machine-readable reports retrievable?
12. **PR summary:** Are gate status, one-sentence rationale, and action stated for every key finding?
13. **Baselines/suppressions:** Are raw findings separated from displayed/blocking findings?
14. **Security:** Are tokens/secrets/PII stripped from commands, logs, and broadly shared reports?
15. **Verification:** Are JUnit tests or concrete witnesses included where possible, plus rule oracles when validating analyzers?
16. **Post-fix:** Are intended-behavior tests, pre/post finding checks, and fix commit links recorded?
17. **Retrieval:** Are reports/artifacts stored with proper access control rather than checksums alone?
18. **Audit:** Can someone else verify **what ran, why CI PASSED/FAILED, and who approved exceptions**?

**Remember:** A useful static analysis result must be **readable for developers and replayable under exact conditions**. Record real CI commands, sources/artifacts, JDK, classpath, rules/configs, scope, and completion status; present **evidence paths and violation conditions** clearly alongside verification steps and fixes. Good reports do more than say “bug on this line”: they empower developers to **verify independently, fix the right root cause, and keep regressions away**, while helping teams distinguish **real bugs, spurious paths, accepted risks, and incomplete scans**.
