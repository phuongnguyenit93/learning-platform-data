# Distinguishing Report-Only Mode from Build-Blocking Quality Gates

When integrating Java static analysis into CI, a team can receive the exact same report of 15 warnings yet experience two completely different operational outcomes:

- In **report-only mode** (*informational*, *observe mode*), the tool records findings, displays them to developers, and lets the workflow proceed per policy even when warnings remain.
- In **quality gate mode** (*enforcement mode*), analysis results are evaluated against **acceptance criteria**; if violated, the check step or CI status **fails**, causing merges, releases, or deployments to be blocked **if** the branch/release management system is configured to enforce that status.

The difference is not merely “whether warnings are printed”. Both modes can run the **same analyzer, same ruleset, same source/bytecode, and same libraries**. The difference lies in **how decisions are made from the results**. A scan can also fail due to a missing classpath or timeout; that is an **analysis completeness** issue, not a high-severity finding. Ignoring that distinction lets report-only silently hide broken scans, while overly strict gates block every change in legacy projects behind thousands of untriaged defects.

This lesson belongs to the **Reports and CI** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. We connect results from Java static analyses—AST, bytecode, CFG, data flow, abstract interpretation, taint, and bug/security rules—with the **actual behavior of builds, CI, quality gates, baselines, suppressions, and warning triage workflows**.

> **Core message:** A warning is **evidence to evaluate**; deciding **whether to block the workflow** is a **policy**. Design these two parts separately and state explicitly what is guaranteed.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the differences between **emitting findings**, **storing reports**, **evaluating a gate**, **job status**, **build status**, and **mandatory branch/release policies**.
2. State accurately when to use **report-only**, when to use a **blocking gate**, and when to combine both by rule group.
3. Design quality gates based on **code scope, scan completeness, finding category, verification status, baseline, and exceptions**, rather than raw warning counts alone.
4. Understand why a **scanner's exit code** does not always mean “code has bugs”; you must check the contract of the exact tool and version.
5. Distinguish **“no issues detected”** from **“could not scan”**, **“insufficient evidence”**, and **“temporarily accepted finding”**.
6. Read Java examples of NPE, SQL injection, and false positives to decide whether a finding merits blocking a PR.
7. Organize a transition from observation to enforcement using **baselines, new-code policies, owners, and regression tests**.
8. Describe how to structure CI outcomes, report data, and auditable exception approvals.

## 2. Terminology: A Scanner Is Not a Quality Gate

A pipeline may include these components:

| Component | Role | Example output |
| --- | --- | --- |
| **Compiler/build** | Compiles and packages the application | `.class`, JAR, compilation errors |
| **Scanner/analyzer** | Reads source, bytecode, metadata, and runs rules | Findings, traces, analysis errors, coverage stats |
| **Report exporter** | Formats results for human reading or system ingestion | JSON, XML, HTML, SARIF, dashboards |
| **Policy evaluator** | Compares findings and scan health against gate criteria | `PASS`, `BLOCK`, `REVIEW`, `INCOMPLETE` |
| **CI job** | Executes steps and reports platform status | Success, failure, cancelled, skipped |
| **Branch/release protection** | Enforces which statuses are required before merge/deploy | Required checks or approval workflows |
| **Triage workflow** | Human verification and disposition of findings | Confirmed, false positive, accepted risk, open |

**A scanner can also provide a built-in quality gate**, yet conceptually you must still separate **detection** from **decision-making**. One tool may emit 10 findings and return exit code 0 because it was asked only to report; another may return non-zero based on user-configured thresholds. Exit codes must be read according to **specific documentation and settings**, never assuming every non-zero value means “the code has vulnerabilities”.

### 2.1. Findings and failures are two different event kinds

```text
Finding:
    "Data flow from HTTP parameter may reach SQL text sink."

Analysis failure:
    "Classes for payment module not found to resolve calls."

Policy failure:
    "New finding in security blocker group has not been addressed."

Build failure:
    "Java source failed to compile."
```

**Multiple events can occur simultaneously** in a pipeline. Never turn the operational error “scanner did not run” into “no code bugs found”, or turn a style warning into “compilation failed”.

### 2.2. What does blocking the build mean?

In everyday discussion, “quality gate blocks the build” can refer to one of three things:

1. **The build/verify task fails** because a static analysis plugin reports a threshold breach.
2. **The CI job/check enters failed status**, even though bytecode/JARs built successfully.
3. **Merge/deploy/release is blocked** because branch protection or release policy requires the check to pass.

These three **do not automatically imply one another**. For example, a CI job can fail, yet if the repository does not require that check before merging, users can still merge. Conversely, an artifact produced during compilation does not mean it may be deployed when a quality gate is blocking release.

## 3. Two Modes: Report-Only and Blocking Gate

| Criterion | **Report-only** | **Blocking quality gate** |
| --- | --- | --- |
| Primary goal | Observe, learn from findings, establish baseline, pilot rules | Enforce agreed quality criteria |
| Does analyzer run? | Yes, when configured properly | Yes, when configured properly |
| Should report be produced? | Yes, and archived | Yes, even when the gate fails |
| Do warnings fail CI? | **No, per finding thresholds** in observe mode | **Yes**, if configured gate conditions are violated |
| Scan cannot complete? | Must be reported separately; org chooses how to handle operational failures | Should not `PASS` when a required scan is incomplete |
| Is merge/release blocked? | Not by findings in observe scope, unless another policy applies | Blocked only if that status is enforced by the system |
| Best suited when | Onboarding tools, measuring noise, legacy codebases, piloting new rules | Rules are trusted, risk goals are clear, remediation workflows are ready |
| Operational risks | Warnings forgotten, “false green” if scanner errors are hidden | Blocking PRs over FPs, legacy backlog, missing models, or overly broad rules |
| Evidence to retain | Targets, findings, scan health, rule/profile version | All of the above **plus** gate criteria, block reason, waivers |

**Report-only does not mean “unimportant”.** It means findings are **not yet used to enforce a gate**; reviewers may still need to verify serious issues. Conversely, **blocking does not prove every finding is a real defect**; it reflects the organization choosing conservative action or policy-verified rules.

### 3.1. Report-only can still fail for technical reasons

Suppose a scanner fails to launch due to a missing Java runtime. Distinguish two design options:

- **Lenient on findings, strict on scan health:** Findings do not block, but scanner crashes/missing outputs still fail the check or require fixing the pipeline.
- **Lenient even on scanner errors:** The job can report success even if the scanner never ran. This fits only minor pilots and must explicitly report `scan failed`; hiding scan status makes coverage hard to evaluate.

For workflows whose results protect releases, prefer **not equating scanner errors with “no findings”**.

### 3.2. A gate can block on specific findings without blocking every warning

Example policy:

```text
REPORT:
    all Checkstyle/PMD style findings
    all possible-nullness findings awaiting review

BLOCK:
    new verified security issue with critical impact
    new definite resource leak in production

INCOMPLETE:
    required production module not scanned
    required analyzer cannot resolve its input
```

This is an **illustrative policy**, not a built-in configuration of any tool. A pipeline can apply **both modes simultaneously across different rule groups**.

## 4. Architecture Should Separate Three Layers: Analyze → Evaluate → Enforce

```mermaid
flowchart TD
    A["Java source / bytecode / dependency context"] --> B["Static analyzers + rule models"]
    B --> C["Findings + diagnostics + scope evidence"]
    C --> D["Report exporter / dashboard / artifacts"]
    C --> E["Policy evaluator"]
    F["Rule profile + baseline + waivers + gate policy"] --> E
    E --> G{"Decision"}
    G -->|"PASS"| H["CI check success"]
    G -->|"BLOCK"| I["CI check failure"]
    G -->|"INCOMPLETE"| J["Coverage requirements not met"]
    G -->|"REVIEW"| K["Manual approval per policy"]
    H --> L["Merge/release policy evaluates required checks"]
    I --> L
    J --> L
    K --> L
```

This diagram prevents confusion: the report exporter **does not inherently decide the gate**. The same set of findings can be evaluated differently by a **PR profile** and a **release profile**.

### 4.1. Minimum data for a scan run

```text
ScanRun:
  application revision
  tool name + version
  rule profile + rule pack version
  source / bytecode target set
  Java/JDK and resolved classpath
  library models and exclusions
  completion state: complete / partial / failed
  diagnostics: unresolved / skipped / timeout
  findings: rule, location, evidence, severity, status
```

Storing only `"3 issues"` without profile/version/scope makes it very hard to explain why CI changed status when the code did not change.

### 4.2. Three states must not be collapsed into one Boolean

An evaluator should distinguish:

```text
SCAN HEALTH: COMPLETE | PARTIAL | FAILED
POLICY RESULT: PASS | BLOCK | NEEDS_REVIEW | INCOMPLETE
CI RESULT: success | failure | skipped | cancelled | ...
```

`INCOMPLETE` is not an assertion of “a real bug exists”. It states that **there is not yet enough evidence to apply the promised policy**.

## 5. Java Examples: A Finding Worth Blocking vs. a Warning to Review

### 5.1. SQL injection data flow

Suppose a method is called from an HTTP controller where `rawName` comes from a request parameter:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

final class CustomerRepository {
    static void find(Connection connection, String rawName)
            throws SQLException {
        String sql =
                "SELECT id FROM customer WHERE name = '" + rawName + "'";

        try (Statement stmt = connection.createStatement();
             ResultSet rows = stmt.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

If `rawName` is client-controlled, its value can affect the **syntax of the SQL string**, not just a data parameter. This is a **SQL injection candidate** with potentially high impact, especially if the endpoint is public and the database holds sensitive data.

```text
HTTP request [source]
    -> rawName
    -> String concatenation
    -> sql
    -> Statement.executeQuery(sql) [sink]
```

A taint rule can detect this flow. **Report-only** can save this trace for assessment, while given high risk and solid evidence, the team has reason to build a **gate blocking new, substantiated findings** of this kind.

Do not block merely because the keyword `executeQuery` appears; the scanner must identify the **untrusted source flow and how the SQL is constructed**, or have an appropriate verification step.

### 5.2. Fixing with the appropriate API

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

final class SafeCustomerRepository {
    static void find(Connection connection, String rawName)
            throws SQLException {
        String sql = "SELECT id FROM customer WHERE name = ?";

        try (PreparedStatement stmt = connection.prepareStatement(sql)) {
            stmt.setString(1, rawName);
            try (ResultSet rows = stmt.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong("id"));
                }
            }
        }
    }
}
```

Here `rawName` still originates externally, but it is **bound** to a value slot inside static SQL. The path “input alters SQL syntax via string concatenation” no longer exists in this example. This does not by itself guarantee authorization or business correctness. A scanner reporting injection merely because `rawName` enters `setString` should have its **sink model** and evidence checked.

### 5.3. Real NPE whose severity and priority depend on context

```java
static int labelLength(String label, boolean reset) {
    if (label == null) {
        return 0;
    }
    if (reset) {
        label = null;
    }
    return label.length();
}
```

With `label="abc"`, `reset=true`, `length()` throws `NullPointerException`. If this method lies on a critical payment flow, blocking new defects makes sense. If it is only experimental sample code unused in production, operational priority differs.

**Severity** (impact), **confidence** (evidence), **priority** (work ordering), and **gate rules** are not the same field.

### 5.4. One false positive should not lock down the whole team

```java
static int safeByCondition(boolean enabled) {
    String value = null;
    if (enabled) {
        value = "ok";
    }
    if (enabled) {
        return value.length();
    }
    return 0;
}
```

On paths reaching `value.length()`, the condition `enabled` is definitely true and the earlier `if` assigned the non-null string `"ok"`. An analyzer that merges branch states too early may report `MAYBE_NULL`, producing a **false positive**.

For this proven case, the right fix is correcting the rule/model or applying a **narrow** suppression with reason and evidence. Do not disable the entire nullness check category or assume all NPE warnings are untrustworthy.

## 6. From Finding to Gate Decision: What Data Is Required?

Suppose a report contains these findings:

| Illustrative ID | Characteristics | Available evidence | Policy approach |
| --- | --- | --- | --- |
| `SEC-SQL-01` | Request concatenated into SQL text | Clear taint source–sink; public endpoint | Block verified new finding; fast-track investigation if incomplete |
| `COR-NPE-02` | Null receiver after null assignment | Concrete input triggering NPE | Can block new defect in production |
| `COR-NPE-03` | NPE from losing branch correlation on merge | Null path proven infeasible | FP; fix model or narrow suppression |
| `STYLE-NAME-04` | Non-conforming variable name | Clear AST pattern | Report-only or light team style gate |
| `LIB-UNKNOWN-05` | External call lacking body | Unknown effect/nullability | Do not auto-mark FP; add model or require review |
| `SCAN-ERROR-06` | Missing payment module bytecode | Operational diagnostic, not a code finding | Scan incomplete; gate must consider completeness |

These IDs are **purely hypothetical** to illustrate policy structure—not official rule IDs of SpotBugs, SonarQube, CodeQL, or any specific tool.

### 6.1. Do not decide by count alone

Two scan runs:

```text
Run A:
  50 style findings, 0 security paths, scan complete.

Run B:
  0 style findings, 1 confirmed SQL injection, scan complete.
```

If a gate relies on “total findings ≤ 10”, Run A is blocked while Run B can pass if thresholds are overly coarse. That policy is hard to justify in terms of risk.

Instead, use **attribute categories** and explicit conditions on defect kind, impact level, verification status, new-code scope, and scan health.

### 6.2. Do not compare severity directly across tools

SpotBugs has its own priority/rank conventions; PMD, Checkstyle, CodeQL, SonarQube, Semgrep, or SARIF use fields and scales that are not identical. `High` or `rank 3` in one product does not automatically equal `Critical` or `priority 1` in another.

When aggregating multiple tools, preserve:

```text
original tool
original rule ID
original severity/priority/rank/confidence (if any)
tool and rule versions
normalized organization decision + mapping version
```

**Missing confidence does not mean low confidence.** Nor does high confidence replace severity or prove runtime reachability for every path.

## 7. How Is a Quality Gate Specified Precisely?

A policy can be specified with distinct conditions:

1. **Completeness condition:** Required analyzers finished without skipping critical modules, and required classpaths/models were present.
2. **Finding condition:** No unresolved/unwaived new findings in blocking categories.
3. **Review condition:** High-impact findings lacking full evidence are routed to accountable owners.
4. **Exception condition:** Waivers are valid, properly scoped, matched to the right finding/rule, and approved per policy.
5. **Timing condition:** Executed on the exact commit/branch/artifact intended for merge/deploy.

### 7.1. An illustrative logical model

Notation:

- `H`: required scan **completed with sufficient scope**;
- `B`: at least one **blocker** finding exists without valid resolution/waiver;
- `R`: findings remain requiring mandatory **review** per policy;
- `W`: all applied waivers are valid.

For a policy requiring completed review:

\[
\operatorname{PASS}=H\land\neg B\land\neg R\land W.
\]

This is an **illustrative policy formula**, not a claim that CI platforms natively evaluate these four variables. If `H` fails, the proper status is **INCOMPLETE** or **BLOCK per policy**, never `PASS` merely because `B=0`.

### 7.2. A three-state decision table

| Scan health | Findings against gate | Policy outcome |
| --- | --- | --- |
| Complete | No blocking findings; reviews/waivers valid | **PASS** |
| Complete | Unresolved blocking finding exists | **BLOCK** |
| Complete | Finding requiring mandatory review remains | **NEEDS_REVIEW** |
| Partial | Even with zero findings | **INCOMPLETE**, supplemental analysis required |
| Failed | No valid report produced | **INCOMPLETE/FAILED**, cannot be treated as clean |

Report-only mode may **avoid using findings to produce `BLOCK`**, yet must still record scan health. A team may choose not to block PRs on scanner errors during a pilot; if so, name it accurately as **allowing progression with missing evidence**, rather than reporting the tool proved no bugs exist.

### 7.3. Java illustrating separating policy from scanner

The example below is **decision-model code**, not an adapter for a specific analyzer:

```java
import java.util.List;

final class GatePolicy {
    enum ScanHealth { COMPLETE, PARTIAL, FAILED }
    enum Decision { PASS, BLOCK, NEEDS_REVIEW, INCOMPLETE }
    enum Impact { LOW, MEDIUM, HIGH, CRITICAL }

    record Finding(
            String ruleId,
            Impact impact,
            boolean newFinding,
            boolean confirmed,
            boolean waiverValid,
            boolean reviewRequired) {}

    static Decision decide(
            ScanHealth health, List<Finding> findings) {
        if (health != ScanHealth.COMPLETE) {
            return Decision.INCOMPLETE;
        }

        boolean blocker = findings.stream().anyMatch(f ->
                f.newFinding()
                && f.confirmed()
                && f.impact() == Impact.CRITICAL
                && !f.waiverValid());

        if (blocker) {
            return Decision.BLOCK;
        }

        boolean pendingReview = findings.stream().anyMatch(f ->
                f.reviewRequired() && !f.waiverValid());

        return pendingReview
                ? Decision.NEEDS_REVIEW
                : Decision.PASS;
    }
}
```

The example assumes Java 17+ (using `record`). It shows that the **same finding set** can be evaluated independently by policy. In production systems you also need checks for **exact targets, profiles, fingerprints, priority, waiver approvals, presence of all required analyzers, and races against the commit being merged**.

**Do not use this snippet verbatim as a security policy**: it blocks only *confirmed* new `CRITICAL` findings; an unconfirmed security warning might still require urgent review or blocking under your threat model. Real workflows must state which risks cannot pass even before full confirmation.

## 8. Designing Report-Only to Deliver Value Instead of Being Forgotten

A useful report-only mode requires more than generating an HTML file that gets ignored.

### 8.1. Minimum items to store

- **Scan identity:** commit, modules, JDK, tool/rule/model versions.
- **Input scope:** source roots, class files, generated code, dependencies, exclusions.
- **Run status:** complete/partial/failed; timeouts, unresolved classes, skipped methods.
- **Findings:** rule ID, category, location, path trace, tool severity/confidence.
- **Trends:** new, resolved, persisting, verified, and suppressed findings.
- **Accountability:** who reviews the report, review cadence, how FP/FN feedback is submitted.

Without this data, it is hard to judge whether to transition from report-only to a gate.

### 8.2. Piloting by rule group

Suppose the team wants to enable a new taint rule for an internal HTTP library. Before blocking PRs:

1. Enable report-only on representative source/bytecode.
2. Check whether source/sink models recognize internal APIs correctly.
3. Sample findings and verify TP/FP using traces.
4. Create tests for **string-concatenated SQL** and **PreparedStatement binding**.
5. Record CPU/RAM cost and timeout rate.
6. Audit missed dangerous paths (FN) if ground truth exists.
7. Choose explainable scope and gate thresholds.

Do not switch to blocking merely because the tool “had few warnings” in one week; the model may simply not be catching the target paths yet.

### 8.3. Report-only and review culture

A high-impact security finding, even in report-only mode, should still have an owner, investigation SLA, or proper escalation path. **“Not automatically blocked by tooling” does not mean “no action needed”.**

## 9. Baselines and New-Code Policies for Legacy Codebases with Debt

A legacy project may hold thousands of warnings. Turning on a `0 findings` gate immediately blocks almost every PR due to defects **not introduced by the PR**.

### 9.1. What is a baseline?

A **baseline** records the set of findings at a point in time to distinguish **new/existing**, typically accompanied by:

```text
baseline revision
tool and rule pack versions
source/bytecode scope
stable rule IDs
finding fingerprints or matching strategy
known exclusions/suppressions
```

A baseline **is not** a certification that all old defects are accepted, nor a block or protection by itself. It is strictly a **reference point**.

### 9.2. Example

```text
Baseline at commit A:
    120 nullability warnings
    30 style findings
    3 high-impact security findings

PR at commit B:
    118 old nullability warnings
    31 style findings (1 new)
    3 old security findings
    1 new confirmed SQL injection
```

A new-code security gate can block the PR over the **new SQL injection finding**, while the new style finding only warns. Meanwhile, the three old security findings **do not become safe**; if risk is high enough, they still need remediation or formal waivers outside the new-code gate.

### 9.3. Matching findings is harder than comparing line numbers

Location `File.java:42` can shift to `File.java:50` when lines are added. If a baseline matches purely by line number, an old finding can be reported as new.

Fingerprints can rely on **tool/rule ID, method, structural location, trace, and context** depending on tool capabilities. When upgrading analyzer or rule-pack versions, verify whether changed fingerprints/IDs skew “new/existing” matching.

### 9.4. Legacy data paths altered by new code

An edit in a shared callee can create a defect path reaching a caller in untouched code. Therefore, “scan only diff lines” is not always sufficient for interprocedural taint or dataflow. A new-code policy can focus **classification on new findings**, yet the **analysis process** still needs legacy code context.

### 9.5. Phased gate rollout plan

| Phase | Policy | Expected outcome |
| --- | --- | --- |
| 1. Inventory | Run report-only; store version/scope | Understand defect groups, noise, and coverage |
| 2. Pilot | Trial-block selected TPs on a test branch | Prove gate conditions behave as intended |
| 3. New-code gate | Block new high-priority defects | Prevent adding new risk |
| 4. Legacy reduction | Assign owners to old bugs; resolve by milestones | Debt actually shrinks rather than staying hidden |
| 5. Release enforcement | Enforce full scan, waivers, and high-impact issues | Release decisions backed by evidence |

No fixed day count fits every project; cadence should align with risk, capacity, and release schedule.

## 10. Scanner Execution Errors Must Be Reported Separately from Policy Failures

### 10.1. Scanner fails to start

```text
scanner launch failed:
    java executable not found
    or unsupported bytecode version
    or missing configuration
```

**Zero findings here is not proof of safety.** For a required scanner, the gate should return `INCOMPLETE/FAILED` instead of success.

### 10.2. Scanner covers only a partial scope

```text
Expected targets:
    api-service
    billing-service
    payment-service

Actual targets:
    api-service
    billing-service

payment-service skipped: class resolution error
```

If payment service is a mandatory module, the scan result has **incomplete scope** even if the other two modules have `0 critical findings`.

### 10.3. Analysis budget exceeded

A taint analyzer may halt path exploration due to timeouts or depth cutoffs, producing `UNKNOWN` or incomplete coverage under policy. Know whether the tool uses **conservative over-approximation** to still warn of potential danger, or **drops** unexplored paths.

Do not equate “solver found no defect path” with “solver proved every path safe”. `SAT`, `UNSAT`, and `UNKNOWN` have different meanings in the checked model.

### 10.4. Situation-handling table

| Event | Findings present? | Correct handling |
| --- | --- | --- |
| Scan complete, no policy violations | Possibly 0 | `PASS` within declared scope |
| Scan complete, blocking finding found | Yes | `BLOCK` per gate |
| Scan complete, advisory findings only | Yes | Report-only or review per profile |
| Scanner crashes before producing report | Uncertain | `FAILED/INCOMPLETE`; do not treat as clean |
| Scanner times out on required module | Possibly partial | `PARTIAL`; apply coverage policy |
| Rule/scope disabled | Possibly fewer findings | Conclude only within enabled scope |
| Report upload fails | Scan may have completed | Separate export failure from scan results; policy may require artifact persistence |

## 11. Exit Codes in Shell and CI: Do Not Blindly Force Green

A shell command can return a non-zero exit code because:

- Findings exceeded a tool-configured threshold;
- The analyzer failed to launch or crashed;
- Inputs/classpath were invalid;
- Report creation failed;
- Network or external service errors occurred in integrated tools;
- Another condition defined by that specific tool.

**There is no universal exit-code table across all SAST tools.** Before using an exit code for CI decisions, verify the contract of your **exact tool and version**.

### 11.1. Dangerous pattern: wiping all errors with `|| true`

```bash
# PSEUDOCODE — the command name scan-tool is illustrative only.
scan-tool --output findings.json || true
```

This causes the shell to treat the step as successful even when `scan-tool` reports a **runtime failure**, unless another mechanism checks it. Without a step capturing the exit code/diagnostics, the pipeline can turn green while producing no findings.

### 11.2. Better pattern: capture execution status and classify

```bash
# PSEUDOCODE — replace according to the real CLI and exit-code contract.
scan_status=0
scan-tool --output findings.json || scan_status=$?

echo "scan_exit_code=$scan_status"

# Logic example only: do not assume exit 1 is threshold
# and exit 2 is tool failure unless the tool documents it.
if [ "$scan_status" -ne 0 ]; then
  echo "Inspect scanner status and report validity."
fi
```

This snippet **does not automatically distinguish** threshold breaches from engine failures. It shows only that you should **preserve the exit code** for downstream handling instead of masking it.

### 11.3. Two CI modes

```text
Report-only:
    run scanner
    verify scan health / report creation
    publish findings
    do not reject commit solely because finding threshold exceeded

Blocking gate:
    run scanner
    verify scan health and required scope
    publish findings even when policy fails
    evaluate threshold/baseline/waivers
    fail required check if policy says BLOCK or required scan incomplete
```

Report publishing should happen even when the gate blocks, because developers need **evidence to fix the issue**. Yet the system must also avoid treating stale or incomplete reports as valid fresh data.

## 12. CI Illustration in YAML: Reporting and Gating Are Separate Concerns

The following is a **vendor-neutral configuration sketch**, not YAML guaranteed to run directly on GitHub Actions, GitLab CI, Jenkins, or any specific tool:

```yaml
pipeline:
  scan:
    inputs:
      - "compiled application classes"
      - "resolved classpath"
    output:
      findings: "analysis/findings.json"
      diagnostics: "analysis/scan-status.json"

  publish:
    runEvenWhenGateFails: true
    artifacts:
      - "analysis/findings.json"
      - "analysis/scan-status.json"

  reportOnlyPolicy:
    enabled: true
    findingsDoNotBlock: true
    missingReport: "signal operational failure"

  releaseGate:
    enabled: true
    requireCompleteScan: true
    requireTargets:
      - "payment-service"
      - "api-service"
    failOn:
      - "new confirmed critical security findings"
      - "expired waiver covering a required issue"
```

The takeaway is not the key names, but **separating the scan stage, publish stage, and decision stage**. A real pipeline needs an adapter translating scanner outputs into meaningful fields, then connecting the gate to required checks/branch protection.

### 12.1. Caution with `continue-on-error` and similar mechanisms

Many CI systems allow a step/job **not to fail the pipeline** even if it returns an error status. That helps in report-only pilots, yet if applied across the **scanner**, **policy evaluator**, and **report upload** without storing real status, the system can hide operational errors.

Preserve both values:

```text
raw scanner outcome: success / failure / partial
gate decision:       pass / block / incomplete / review
```

When no valid scan result exists, never assign `gate=pass` merely because the platform allowed the job to continue.

### 12.2. Connecting the gate to branch protection

To genuinely **prevent merging**, you usually must configure a required check/status in the source hosting platform. If job `quality-gate` fails but is not marked required, PRs can still be merged under current settings.

A practical design should be verified with a test PR:

1. Introduce a known blocker finding.
2. Run the scan and confirm the policy evaluator returns `BLOCK`.
3. Verify check status and merge eligibility.
4. Remove the finding or apply a valid waiver.
5. Verify the expected transition back to `PASS`.

Also test the **scanner failure/missing report** branch to prevent fail-open behavior.

## 13. Maven and Gradle: `verify` and `check` Are Not Automatically Quality Gates

### 13.1. Maven

```text
mvn test
mvn verify
```

These commands invoke Maven phases and their bound plugins. **They do not automatically enable every analyzer**. One plugin may run at `verify` and fail the build on threshold breach, while another may only emit an XML report. Do not infer from `BUILD SUCCESS` that security rules ran.

Before trusting results, verify:

- Is the plugin configured with an execution bound to the right lifecycle phase?
- Does the analyzer receive the right sources/compiled classes/modules and dependency classpath?
- Is report-only/threshold mode configured per product docs?
- Is the report generated and imported into CI?
- Are plugin errors ignored or converted into failures as intended?

### 13.2. Gradle

```text
./gradlew check
```

The `check` task belongs to Gradle's verification lifecycle when configured by plugins, yet it executes only the **actual task graph**. A project may add Checkstyle, PMD, a SpotBugs plugin, Error Prone, or a security scanner in separate tasks; if not wired or invoked, `check` can succeed without running the expected scans.

### 13.3. Separating `compile`, `scan`, and `gate`

```text
compileJava        -> emit production bytecode
generateSources    -> emit auxiliary sources if project requires
scanJava           -> analyze targets per configured plugin/tool
evaluateQuality    -> read valid results, apply policy
verify             -> depends on needed tasks per build system
```

`scanJava` and `evaluateQuality` here are **conceptual names**, not assertions that Maven/Gradle creates these exact tasks out of the box. In real implementations, use the exact APIs/task names of the chosen plugins.

### 13.4. Missing bytecode at scan time

SpotBugs or other bytecode analyzers require valid `.class`/JAR targets. If the job runs before compilation and finds no classes, a “0 issues” result **has no value** for evaluating runtime bugs on that target.

Similarly, a source analyzer running before an annotation processor may not know the generated implementation. You can suppress style findings inside generated code while still needing to preserve **data-flow semantics through generated mappers**.

## 14. What Happens When a Quality Gate Hits a False Positive?

A strict quality gate without a verification workflow can block safe changes. Yet disabling a rule at the first noisy warning risks missing real defects.

### 14.1. Workflow for handling a blocking finding

```mermaid
flowchart TD
    A["Gate reports BLOCK"] --> B["Identify rule, tool/version, location, path"]
    B --> C{"Scan complete and inputs correct?"}
    C -->|"No"| D["Fix scanner/build/classpath; rerun"]
    C -->|"Yes"| E["Verify defect path & runtime environment"]
    E --> F{"Verdict?"}
    F -->|"Real defect"| G["Fix code + regression test"]
    F -->|"Proven false positive"| H["Fix rule/model or narrow suppression"]
    F -->|"Insufficient evidence"| I["Review, enrich model, or investigate"]
    F -->|"Temporarily accepted risk"| J["Waiver with owner, approval, expiry"]
    G --> K["Re-run scan + gate"]
    H --> K
    I --> K
    J --> K
    D --> K
```

### 14.2. Do not call it “false positive” just because it is not immediately reproduced

An NPE may depend on a race, rare data, or an exception path. A SQL injection flow may depend on a taint source reachable only on a public endpoint. Failing to find an input after a few quick tests does not prove the path infeasible.

If a **library model is missing**, you may need to fix the classpath or summary. If a **sanitizer is wrong** (e.g., treating `strip()` as safe for SQL), the tool can miss vulnerabilities rather than merely over-reporting.

### 14.3. Exceptions must carry distinct semantics

| Status | What is known | Action |
| --- | --- | --- |
| **Confirmed FP** | Reported path cannot occur based on evidence | Adjust model or narrow suppression, record reason |
| **Confirmed issue** | Real defect/dangerous path exists | Fix, mitigate, or policy waiver |
| **Accepted risk** | Risk persists, temporarily approved by owner | Waiver with scope, owner, expiry, compensating controls |
| **Unverified** | Insufficient data to conclude | Review/investigate; do not auto-treat as FP |
| **Excluded by policy** | Rule or code region intentionally not applied | Document scope and reason; revisit on system changes |

**FP suppression** differs from a **risk waiver**. A hidden finding does not make the application safer. When a waiver covers a serious security bug, approval governance must match the risk level.

## 15. Report Scope: Application, Tests, Generated Code, and Libraries

A finding-based gate can be misinterpreted if it is unclear which code groups were scanned.

| Code group | Typical role | Gate consideration |
| --- | --- | --- |
| **Production application code** | Runs real business logic | Critical correctness/security findings can block |
| **Test code** | Runs tests, intentionally has bad fixtures | Use test-specific rules and appropriate thresholds |
| **Generated production code** | May run in production artifacts | Can skip style noise while keeping dataflow/correctness context |
| **External libraries/JDK** | Libraries, APIs, call graph, and effects | Use bytecode/summaries; do not assume all are direct targets |
| **Dependency manifests/SBOM** | Identifies components/versions | Pair with SCA to manage known advisories |

### 15.1. Excluding all generated code can hide risk

Example flow:

```text
HttpServletRequest.getParameter
    -> Application Controller
    -> Generated Mapper (copy field)
    -> Repository
    -> SQL sink
```

If an analyzer tracks up to the mapper and stops because its implementation was ignored, it can **lose the taint source**. A `0 security findings` quality gate in this situation provides insufficient evidence.

### 15.2. Libraries on the classpath are not automatically targets

An analyzer may use JARs to resolve types while emitting findings only in application code. For a gate to cover library risks, know whether the tool analyzes bodies/summaries or whether supplemental SCA is needed. Do not use a `PASS` from a source-only linter to claim dependencies have no vulnerabilities.

### 15.3. Tests can trigger false alarms under untailored policies

```java
// Illustrates a test verifying the parser rejects bad input.
@Test
void invalidInputShouldThrow() {
    assertThrows(IllegalArgumentException.class,
            () -> parsePositive("-1"));
}
```

This snippet assumes corresponding JUnit imports and a `parsePositive` method. A naive rule “never pass negative numbers” is inappropriate when tests intentionally exercise error paths. Yet tests can still harbor resource leaks or real secret exposures, so do not turn off all analysis for tests.

## 16. Designing Evidence Quality When Using Multiple Analyzers

Many teams run Checkstyle, PMD, SpotBugs, SonarQube, CodeQL, Semgrep, or equivalent tools together. Each tool has different target/rule semantics.

### 16.1. Preserve source metadata

```json
{
  "tool": "example-static-analyzer",
  "toolVersion": "x.y",
  "ruleId": "EXAMPLE-SQL-TAINT",
  "originalSeverity": "high",
  "originalConfidence": null,
  "location": "src/main/java/.../CustomerRepository.java",
  "analysisScope": "production-classes",
  "review": "unverified",
  "policyAction": "needs-review",
  "mappingVersion": "org-java-policy-v1"
}
```

This is **example JSON of an internal system**, not an official schema of any tool. Original data must be kept so you can explain why the same finding was classified differently after a policy update.

### 16.2. SARIF: standardizing format does not standardize every meaning

SARIF can transport results from multiple tools, yet `level`, `rank`, and extra properties do not turn every severity/priority into one universal scale. When importing into a dashboard, preserve **producer rule ID, version, path, and properties** within format capabilities.

A valid SARIF report must also be bound to the **exact commit and target scope** so old warnings are not displayed as new results.

### 16.3. Duplicate warnings across tools

If two scanners both report an NPE at `value.length()`, the dashboard may display two findings. Do not automatically treat them as **two independent defects** or drop one without review. Compare:

```text
same root cause?
same execution path?
same type of risk?
same code revision and runtime scope?
different evidence or model assumptions?
```

When deduplicating, keep **links to all original reports** so one strong verification source does not discard evidence from another.

## 17. Four Rollout Models and Trade-Offs

### 17.1. Model A — Report-only during evaluation

**Best for:** New tools, new rules, projects with little insight into noise sources.

**Pros:** Does not block PRs, collects real data, provides time to add library models.

**Risks:** Findings lack owners or reports go unread, allowing debt to keep growing.

**Governance requirements:** Pilot timeframe, mode-transition criteria, review schedule, TP/FP test suite.

### 17.2. Model B — Style advisory, selective blocking on correctness/security

**Best for:** Production services with clear security risks that do not want style warnings blocking releases.

**Pros:** Focuses on risk; reduces fatigue over low-impact conventions.

**Risks:** Misclassified rules or missing coverage let real defects slip past the gate.

**Governance requirements:** Reviewed rule → goal mapping; controlled scan health and exceptions.

### 17.3. Model C — Block new defects, manage legacy defects via backlog

**Best for:** Legacy codebases with many findings.

**Pros:** Protects quality of new changes while maintaining productivity.

**Risks:** Baseline mistaken for permanent acceptance; serious old defects forgotten.

**Governance requirements:** Triage critical legacy issues, owners, debt-reduction plan, and baseline review on analyzer upgrades.

### 17.4. Model D — Light PR scan, deep release scan

**Best for:** Expensive interprocedural taint/path-sensitive analyses.

**Pros:** Fast feedback while keeping deep checks before release.

**Risks:** Green PRs have not run deep scans yet; changes may hold defects until the release gate.

**Governance requirements:** Release **must** pass a full-scope deep scan and resolve critical findings before deploy, clearly surfacing `not-yet-analyzed` status.

No single mode is optimal for every project. Choose based on **threat model, code ownership, rule quality, and operational capacity**.

## 18. Metrics to Know Whether a Quality Gate Actually Helps

### 18.1. Do not make `0 findings` the sole target

If a team lowers warning counts by disabling rules or excluding modules, reports look cleaner while real coverage drops.

Track instead:

| Metric group | Examples |
| --- | --- |
| **Coverage** | Required modules/classes scanned; unresolved calls; generated context |
| **Completion** | Scan success/partial/fail, timeouts, parser errors |
| **Detection** | Verified TP/FP, regression findings, known FN cases |
| **Workflow** | Triage speed, blocker fix time, ownership |
| **Policy health** | Expired waivers, unjustified suppressions, baseline growth |
| **Performance** | CPU/RAM, PR/release scan duration, resource-budget failures |
| **Change** | New findings, fixed findings, rule/model updates, reclassified issues |

### 18.2. Precision and recall must be measured properly

Given a labeled defect set:

\[
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

`TP` is true positives, `FP` is false alarms, and `FN` is missed real defects. Reviewing only warnings emitted by the analyzer cannot compute recall; an independent set of real defects is required to know `FN`.

Reducing FPs with accurate summaries makes a gate more trustworthy. Yet if warnings drop because a scanner skips a module or treats every unknown call as safe, **FN may rise**.

### 18.3. Process trustworthiness

A good gate should answer:

```text
1. Why did this PR BLOCK?
2. Which finding triggered the condition?
3. Which rule and policy version applied?
4. Are trace and reproduction steps available?
5. Were there scanner errors, timeouts, or missing modules?
6. Who has authority to approve a waiver, and until when?
7. Once fixed, how do we prove the gate flips to PASS?
```

A gate that repeatedly blocks due to unclear technical errors drives teams to bypass it. **Explainability and clear remediation paths** are part of gate quality.

## 19. Practice Across Three Scenarios

### 19.1. New project with public APIs

**Context:** New Java service, accepts HTTP input, uses JDBC, stores customer data. Small legacy warning count.

**Suggestion:** Enable targeted security/correctness rules early; use report-only for style or unvetted detectors; enforce scan health and block verified new SQL injection findings per policy.

**Verification:** Build two test cases—direct request string concatenation in SQL and parameterized JDBC; verify the rule distinguishes them rather than blocking every `executeQuery`.

### 19.2. Legacy project with 2,000 warnings

**Context:** Large legacy codebase, many style/NPE warnings, some untriaged security issues.

**Suggestion:** Create a baseline, immediately triage high-impact findings, enable a new-code gate, and build a debt-reduction backlog for old bugs. Do not disable the scanner just for green PRs, nor mark all 2,000 findings as “accepted risk”.

**Verification:** A PR introducing a known null/SQL bug must be caught by the rule; a PR editing only comments should not be blocked by hundreds of old style warnings.

### 19.3. Multi-module system with many generated classes

**Context:** Application, tests, generated clients/mappers, and external libraries; CI scans application code while generated code is excluded from context.

**Suggestion:** Separate **reporting target** from **dataflow analysis context**. You can quiet style noise in generated code, while preserving method summaries/bytecode so traces flow from HTTP sources through mappers to sinks.

**Verification:** Use a test where a request source passes through a generated mapper to SQL text. If the path breaks, a `0 security findings` quality gate does not meet that security goal.

## 20. Practice Exercises with Answers

### Exercise 1. Two modes, same scan results

A scanner emits 12 style warnings and 1 NPE warning. In report-only, CI passes; under another profile, the job fails.

**Question:** Did the analyzer necessarily behave differently?

**Answer:** No. The same findings can be processed by **two different policies**. Report-only outputs warnings without blocking on finding thresholds; a blocking gate evaluates warnings against criteria and fails. Still compare tool/version/scope to confirm both runs were equivalent.

### Exercise 2. Scanner crashes yet reports 0 findings

The scanner lacks a classpath and produces no report file; the pipeline uses `|| true` and displays “0 issues”.

**Question:** Can the result be called PASS?

**Answer:** No valid evidence exists. This is **scan failed/incomplete**; `0 findings` from missing output does not equal `0 findings` from a completed analysis. Preserve exit codes, inspect diagnostics, verify artifacts/reports, and apply policy for scanner errors.

### Exercise 3. Build succeeds yet PR is blocked

The JAR compiles and packages cleanly, yet the required CI check from the security quality gate fails.

**Question:** Is there a contradiction?

**Answer:** No. Compile/package and policy approval are separate layers. An artifact can exist while branch protection/release policy prevents merging or deploying when a required check fails.

### Exercise 4. Required check not configured

The CI job `quality-gate` failed, yet the repository still allows merging.

**Question:** Did the gate actually block merges?

**Answer:** Not necessarily. Check branch protection/repository rules and release procedures. A failing CI status does not enforce policy unless linked to merge/deploy permissions.

### Exercise 5. New-code gate with baseline

A baseline holds 100 known NPE findings. A PR introduces one new NPE while 98 old findings remain.

**Question:** Must the 98 old findings be evaluated to decide a gate based on new issues?

**Answer:** Distinguish **new/existing classification** from **legacy-defect governance**. The new-code gate can block on the new finding; the 98 old findings do not block under that policy, yet may still need triage or another release gate. A baseline is not risk acceptance.

### Exercise 6. Finding changes line number

An old NPE shifts from line 60 to line 70 after adding comments. The dashboard marks it “new” solely because it compares line numbers.

**Question:** How do you reduce this confusion?

**Answer:** Use fingerprints/matching strategies based on rule, symbol, structure, and trace where supported by the tool; review when upgrading analyzer versions. A lone line number is not a stable finding identity.

### Exercise 7. Concatenated SQL vs bound SQL

```java
String unsafeSql = "SELECT * FROM t WHERE name = '" + name + "'";

String boundSql = "SELECT * FROM t WHERE name = ?";
try (PreparedStatement ps = conn.prepareStatement(boundSql)) {
    ps.setString(1, name);
    ps.executeQuery();
}
```

**Question:** How should a security gate rule react differently if `name` is untrusted?

**Answer:** Concatenating into SQL syntax should trigger an injection warning when reaching a relevant sink; binding a value via a placeholder inside a SQL literal lacks that syntax-injection path at that position. If a rule flags both identically, inspect the model and evidence before blocking PRs wholesale.

### Exercise 8. High severity, low confidence

A detector warns of sensitive data exposure at high severity, but lacks a model of a library renderer so confidence is unclear.

**Question:** Pass immediately due to weak evidence, or block forever?

**Answer:** Neither is fixed. Policy can require **urgent review** and adding the library model; if impact is severe / the threat model demands it, block until resolved. Never downgrade severity or label it a false positive merely because verification is hard.

### Exercise 9. FP suppression vs real risk waiver

Finding A is proven to have no feasible NPE path. Finding B is a real secret leak, yet the team needs 10 days to fix it.

**Question:** How should the two cases be recorded?

**Answer:** A can be a narrow **FP suppression** with evidence and a proposal to fix the model/rule. B is a **risk waiver** with approval, owner, scope, expiry, and compensating controls—never labeled FP.

### Exercise 10. Scan times out on one module

CI sees 0 critical findings across two modules, yet times out on the mandatory payment module.

**Question:** Can this count as `PASS` under a quality gate requiring a full scan?

**Answer:** No. Coverage is incomplete; status should be `INCOMPLETE` or failure per policy. Rerun, tune analysis budgets/models, or use a formal approval process—do not treat skipped modules as bug-free.

### Exercise 11. Maven verify

A project runs `mvn verify` successfully, yet has no security analyzer execution in its lifecycle.

**Question:** Does “Maven verify passed” prove the security scan passed?

**Answer:** No. The plugin/task must actually run with the right inputs and reports. Build lifecycle and SAST quality gate are separate configurations.

### Exercise 12. Only a SARIF report

A dashboard receives a SARIF file from a tool without knowing the source commit or rule pack version.

**Question:** Is that enough to block PRs based on “new” findings?

**Answer:** Lacks stable provenance and timing evidence. Bind the report to the exact revision, tool/rule version, and matching policy; otherwise old findings re-imported could wrongly block.

### Exercise 13. Calculating pilot precision

The team inspects 40 findings emitted by a new rule: 28 are true and 12 are false alarms. No missed-defect set is available.

**Question:** What can be calculated?

**Answer:** Precision on the **40 verified findings** is `28/(28+12)=70%`. Recall cannot be computed because `FN` is unknown. If the sample is unrepresentative, do not treat 70% as the true rate across all modules.

### Exercise 14. Gate on naming or on vulnerabilities?

One new module has 25 naming warnings; another has a confirmed SQL injection.

**Question:** Is a gate “block if total findings > 10” sound with respect to risk?

**Answer:** Not necessarily. Total count ignores defect kind and impact; use profiles by category/severity/evidence plus dedicated security policies. A single critical security finding may need to block even if it is the only one.

### Exercise 15. Report-only and accountability

A security scanner has been in report-only mode for six months, generating findings on every PR with nobody reviewing them.

**Question:** Is that mode supporting quality governance?

**Answer:** Very little value without owners, review cadence, gate-transition schedules, or remediation plans. Report-only should serve explicit pilot/observation goals and clear actions, not become indefinite ignoring of findings.

### Exercise 16. Report upload fails when gate blocks

The policy evaluator returns `BLOCK`, yet CI saves reports only when all steps succeed. Developers cannot read the trace.

**Question:** What should be adjusted?

**Answer:** Configure artifact publishing to run even when the gate fails, within CI capabilities and security constraints, while preserving the failed gate status. Reports must carry evidence so developers can fix issues—never turn the job green just to keep reports.

### Exercise 17. Excluded generated mapper

An HTTP source passes through a generated mapper to a repository. The scanner excludes generated classes from all analysis because style warnings were noisy.

**Question:** What is the risk to the security gate?

**Answer:** The taint path may break, creating false negatives. Separate **suppressing style findings inside generated code** from **retaining generated bodies/summaries as dataflow context** if the engine supports it.

### Exercise 18. Fast PR scan, deep release scan

PRs run only local checkers; interprocedural taint analysis runs before release.

**Question:** Does a green PR mean the release is ready?

**Answer:** No. It only passed the PR ruleset. Release requires a deep scan per policy, full module coverage, and resolved findings/waivers. Clearly surface what has **not yet been checked** to prevent misunderstandings.

## 21. Checklist Before Enabling Blocking Mode

1. **Goal:** Which business, security, or correctness property does the rule/gate protect?
2. **Rule evidence:** Does the rule have TP/FP cases and enough explanation to fix?
3. **Scope:** Which production/test/generated/library code are targets vs. context?
4. **Classpath:** Do JDK/bytecode, dependency versions, and annotation processors match the real build?
5. **Completeness:** Does the tool report unresolved calls, timeouts, skipped modules, or scan failures?
6. **Thresholds:** Which rules/categories/impacts/evidence block, across the whole codebase or only new code?
7. **Original metadata:** Are severity, confidence, rank, and rule IDs preserved accurately per tool/version?
8. **Baseline:** Are versions, fingerprints, and legacy-remediation plans established?
9. **False positives:** Is there a workflow for proving FPs, fixing models, and applying narrow suppressions?
10. **Waivers:** Are owners, approvers, scope, expiry, and compensating controls defined when real risks are accepted?
11. **Failure semantics:** Do scanner crashes produce `INCOMPLETE`/failure instead of a false `PASS`?
12. **Report availability:** Can developers still inspect findings/traces when the gate blocks?
13. **CI enforcement:** Do required checks/branch protection/release rules actually block?
14. **Cadence:** Do PR, nightly, and release scans balance coverage and cost?
15. **Reproducibility:** Can the exact revision, analyzer, rules, models, JDK, and policy be rerun?
16. **Communication:** Does everyone understand `PASS` means policy compliance, not an absolute proof of safety?

## 22. Summary

1. **Report-only** is a mode for **collecting and surfacing findings** without using finding thresholds to auto-block workflows; it still requires review and scan-health monitoring.
2. **Blocking quality gate** evaluates **results against acceptance criteria** and returns `PASS`/`BLOCK`/`REVIEW`/`INCOMPLETE` depending on design; it may not stop merges automatically without branch/release protection.
3. **Compiler/build failure**, **scanner execution failure**, **finding threshold exceeded**, and **branch protection** are distinct mechanisms and must be reported separately.
4. Finding counts alone cannot build a gate: consider **rule category, impact, confidence/evidence, traces, scope, and scan completeness**.
5. **Partial/failed scans cannot be turned into clean `0 findings`** using `|| true` or mechanisms that mask exit codes without tracking true state.
6. **SQL injection** and **NPE** show findings carry different weight by defect type and context; **FPs** can make gates block wrongly without a verification workflow.
7. **Baselines/new-code gates** enable policy adoption on legacy codebases, yet a **baseline is not risk acceptance**, and interprocedural paths still need full context.
8. **FP suppression**, **real-risk waivers**, and **unknowns lacking evidence** must not be collapsed into one “handled” state.
9. **Maven/Gradle/CI** run only configured analyzers and checks in the right input order; build success does not prove SAST/SCA completed.
10. A trustworthy quality system always produces **investigatable reports**, preserves **tool/rule/model versions**, and tracks **coverage, FP/FN, and policy changes**, whether the gate passes or blocks.

**Conclusion:** Distinguishing report-only mode from build-blocking quality gates means separating **gathering evidence** from **enforcing decisions**. Report-only helps teams understand the codebase, pilot rules, and curb noise; blocking gates protect development branches and releases when clear criteria are met. Effectiveness comes not from flipping a “fail on warning” switch, but from **scanning the right scope, understanding findings, handling incomplete analyses, governing legacy bugs and exceptions responsibly, and wiring gates into truly enforced CI workflows**.
