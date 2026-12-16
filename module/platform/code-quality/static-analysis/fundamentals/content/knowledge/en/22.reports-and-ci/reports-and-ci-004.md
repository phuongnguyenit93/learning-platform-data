# Designing Blocking Conditions by Risk and New Violations

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we learn how to statically analyze Java source code and bytecode: building control-flow graphs (CFGs), tracking data flow, applying abstract interpretation, and detecting defects and security risks; as well as reading warnings, identifying false positives, and integrating tools into **IDEs, builds, and CI**. Analyzing code is only part of the workflow. For a warning to drive merge or release decisions accurately, engineering teams must design explicit **blocking conditions (quality gates)**.

The **Reports and CI** chapter focuses on **“Designing Blocking Conditions by Risk and New Violations”**: which rules merit failing CI, when to warn only, how to distinguish **pre-existing technical debt** from **new violations**, and how to prevent a “green pipeline” caused by skipped scanners, narrowed scopes, or hidden findings.

A useful quality gate must answer at least three separate questions:

1. **Did the analysis run completely and reliably for the required scope?** If not, the status is **unverified**, not automatically passing.
2. **Does any finding violate the risk policy for this run?** For example, a new SQL injection path can block a PR.
3. **How are non-blocking findings tracked and addressed?** They do not disappear simply because they are excluded from CI failure criteria.

**Core message:** A quality gate is a **decision policy over analysis results with a defined scope**, not a formal proof that the application is bug-free.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **finding**, **rule**, **severity**, **confidence**, **actual risk**, **baseline**, **new finding**, and **CI gate**.
2. Propose blocking policies based on defect type, impact level, exploitability, and application context rather than total warning counts alone.
3. Define “new violation” against a reproducible comparison point, identifying issues with matching, renames, rule versions, and suppressions.
4. Design three states—**PASS / FAIL / INCOMPLETE**—along with dedicated rules for scanner failures, timeouts, missing artifacts, or incomplete scan scopes.
5. Separate **new-code gates** in pull requests from **full-scan gates** and legacy technical debt management.
6. Write a conceptual policy configuration and describe a gate evaluation algorithm with input validation.
7. Analyze Java examples of SQL injection, null dereference, resource leaks, and Checkstyle violations to determine appropriate enforcement levels.
8. Explain why false positives, accepted risks, duplicates, and suppressions require distinct classification and governance mechanisms.
9. Design positive/negative test cases for policies and track metrics without equating warning counts with true defect counts.
10. Read Gradle/Maven/CI reports and interpret status accurately with respect to scope, tools, and Java semantics.

## 2. What Is—and Is Not—a Quality Gate?

A **quality gate** is a set of criteria evaluated automatically or semi-automatically before an action, such as:

- Approving a pull request.
- Merging into the main branch.
- Packaging a release.
- Deploying to a given environment.
- Publishing a technical policy compliance report.

In static analysis, gate inputs may include **scanner status**, **finding sets**, **rule metadata**, **severity levels**, **analysis scope**, **baseline reference**, and **approved exceptions**.

Example policy:

~~~text
If a new SQL injection finding appears, belonging to the blocking group,
in a production module, and without a valid exception:
  FAIL pull request.

If only an old style warning in the baseline remains:
  Do not block over that legacy finding alone; continue tracking technical debt.

If the scanner skips the module containing HTTP entry points:
  INCOMPLETE, do not treat as PASS.
~~~

These are **illustrative operational rules**. An organization may pick different thresholds, but they must be documented in writing and verifiable.

### 2.1. Three layers that must not be mixed

| Layer | Question | Example |
| --- | --- | --- |
| **Detection** | Did the engine identify a suspicious path/context? | Data flow from HTTP input to SQL sink |
| **Risk assessment** | What is the severity, exposure, and confidence in this application? | Public endpoint, sensitive database |
| **Policy enforcement** | Does this finding block PRs, block releases, or only open a ticket? | Block on new high-risk findings |

A finding can be **true** yet not block merge because its risk was temporarily accepted. Conversely, a finding **lacking a complete error witness** may still be blocked by policy to mandate review. Blocking policy **does not magically turn** a “possible” warning into a “confirmed exploit”.

### 2.2. Quality gating does not replace tests and builds

~~~text
Compile/test gate           -> Code compiles and tests pass
Style gate                  -> Source conventions meet policy
Bug/security static gate    -> No findings violate defined thresholds
Completeness gate           -> Scanners and scan scope meet requirements
Release approval            -> Release decision under organizational criteria
~~~

The first four conditions can support the final decision, yet **no single condition alone** proves the absence of all defect classes.

## 3. Input Set of a Trustworthy Gate

A gate should never accept just an integer `warningCount`. At minimum, the logic design requires:

| Field | Purpose | Risk if missing |
| --- | --- | --- |
| **revision/commit** | Ties the scan to the code under review | Evaluating artifacts from an old commit |
| **scanner/version** | Identifies analysis capabilities and finding format | Incompatible comparisons |
| **rule profile** | Identifies which rules are enabled/disabled | `0 findings` because rules did not run |
| **scope** | Identifies scanned modules, source sets, and classes | Missing workers or generated code |
| **scan status** | Completed, partial, failed, skipped | Mistaking missing results for zero bugs |
| **findings** | Rule ID, location, flow, severity, status | Cannot apply thresholds accurately |
| **baseline reference** | Comparison anchor for identifying new violations | Miscounting old vs. new issues |
| **suppression/waiver** | Which exceptions are approved | Real findings masked or ignored indefinitely |
| **gate policy version** | Records thresholds applied at decision time | Cannot reproduce CI outcome |

A system might **not supply every field**. When so, the gate must surface the missing assumptions explicitly; never fabricate data just to return `PASS`.

### 3.1. Distinguishing raw, displayed, and blocking findings

~~~text
Raw findings       : results emitted by the engine or exporter
Suppressed findings: findings excluded by engine/policy exception mechanisms
Visible findings   : findings displayed in UI after filtering/baselining
Blocking findings  : findings matching the gate's FAIL criteria
~~~

These sets **do not necessarily follow simple count arithmetic** across all tools; some engines apply suppressions before emitting reports. Therefore, use the exact data provided by the tool when reporting metrics and document the processing layer. **`0 visible findings` is insufficient to prove `blocking findings` or `raw findings` equal 0** if the two layers apply different policies.

## 4. Rule Severity Is Not Identical to Application Risk

Many scanners label findings `Critical`, `High`, `Medium`, `Low`, or `Info`. Those labels are a **starting point**, not a complete risk measurement.

Actual risk can depend on:

- **Impact:** if the defect occurs in reality, what happens to data, funds, availability, and users?
- **Exposure:** does the path enter via public APIs, message queues, admin tools, or test-only code?
- **Reachability:** is there a feasible input path and call chain to the sink?
- **Exploitability:** have exploit conditions been verified?
- **Confidence:** does the warning have a witness or is it a may-analysis across an unmodeled library?
- **Asset/data sensitivity:** does it affect a payment system or demo logging?
- **Existing controls:** are there verified compensating controls, not merely vague assertions?
- **Rule/category:** SQL injection differs from non-conforming method naming.

**Do not equate low confidence with low risk.** A high-impact security finding lacking full context may require **mandatory review** rather than automatic dismissal.

### 4.1. Illustrative risk decision matrix

| Finding kind | Context | Suggested PR policy | What to check |
| --- | --- | --- | --- |
| New SQL injection on public endpoint | Untrusted data reaches concatenated SQL | **Block for fix or approved review** | Source-to-sink, feasibility, parameterization |
| New null dereference in payment flow | Valid input path leads to NPE | **Block or require fix before merge** | Guards, contracts, call chain |
| New resource leak in low-frequency batch | Resource risk; impact depends on frequency | Per threshold/owning team; may block release | Ownership, exceptional exits |
| New naming/whitespace | Handwritten production code | Style gate per team policy | Checkstyle config, generated code |
| Old style warning in baseline | Not introduced by current PR | Do not block `new-code gate`; continue tracking | Baseline still valid |
| Finding marked accepted risk | Has decision, owner, expiry, and scope | Apply approved exception policy | Never convert into false positive |
| Analyzer failed to run | No trustworthy results | **INCOMPLETE**; handle per fail-on-incomplete policy | Logs, artifacts, source sets |

This table is a **design example**, not a fixed risk standard for every project.

## 5. Two Main Axes: Risk Level and Newness

A practical gate usually requires two independent checks:

1. **Risk threshold:** which findings are severe enough to block?
2. **New violation condition:** is the finding new relative to the chosen baseline, or pre-existing?

Example:

~~~text
newHighRisk = new findings
              ∩ production scope
              ∩ blocking rule categories
              ∩ policy severity/risk threshold
              − valid, reviewed exceptions
~~~

This notation is a **set model**, not subtraction syntax used directly in scanner configs.

A very dangerous old warning might **not block a PR** under a “do not add new debt” policy, yet still **block a release** under a “do not ship with unaddressed legacy risk” policy. The two gates have **different goals** and should be named distinctly.

### 5.1. Why not require “total warnings == 0” immediately?

In legacy codebases, thousands of warnings may already exist. A quality gate requiring `totalWarnings == 0` overnight can:

- Fail every PR even when it introduces no defects.
- Incentivize disabling rules or excluding sources to turn CI green.
- Cause developers to ignore all signals due to noise fatigue.
- Block safe fixes simply due to unrelated legacy debt.

A **“no new violations”** policy enables incremental rollout. Yet there must be an **independent process for burning down legacy debt**, not turning the baseline into permanent risk storage.

### 5.2. When is a total-risk gate needed instead of new-violations only?

Examples:

- Release checks for systems handling sensitive data.
- Assurance upgrades for audit requirements.
- A new critical rule uncovering severe flaws in legacy code.
- A legacy warning reaching its remediation deadline.
- An approved exception expiring.

In such cases, policy may block based on **total unresolved risk**, not only issues introduced by the PR.

## 6. Defining “New Violation” Precisely

A **new finding** does not always mean “on a newly added line”. Different definitions exist:

| Concept | Meaning | Common confusion |
| --- | --- | --- |
| **New finding** | Issue present in current results without matching baseline | Can be caused by rule ID change, rename, or line drift |
| **New-code finding** | Issue tied to new/modified code per tool rules | Data flow from an old line to a new sink can be hard to attribute |
| **Newly introduced defect** | Real bug created by this change | Requires root-cause proof, not just line comparison |
| **Newly detected issue** | Newly flagged by scanner even if bug existed earlier | May stem from rule/model/version upgrades |
| **Reintroduced issue** | Previously fixed defect that reappears | Should not auto-classify as legacy debt |

A gate must **choose a definition** and document its matching strategy. Dashboards often say “new” while applying specific time-window, branch, or cycle policies; never conflate them.

### 6.1. Example: an old line becomes a bug after editing a call site

~~~java
// Pre-existing in repository:
static int getValue(java.util.List<Integer> values, int index) {
    return values.get(index);
}
~~~

Suppose previously all callers checked `0 <= index < values.size()`. A new PR adds a caller passing `index = values.size()`. `get(index)` sits on an **old line**, yet a **new executable defect path** was introduced by the PR.

If policy blocks only warnings whose primary location is on added lines, it can **miss this situation**. When designing for data-flow/interprocedural findings, check whether the tool matches by **flow, call-site, commit, and ownership**, not solely line numbers.

### 6.2. Example: a new rule uncovers legacy debt

Today a new resource-leak rule is enabled; the scanner flags a defect in code untouched for two years.

- **Newly detected**: yes.
- **Newly introduced by this PR**: no.
- **Real defect needing action**: potentially yes, pending verification.
- **Should it block the current PR?** Depends on rollout policy and risk thresholds.

This is why **improving scanner capability** should be separated from **blaming a specific PR**.

## 7. Baselines: A Comparison Anchor, Not a Safety Certificate

A **baseline** is the set of findings or states recorded at a chosen reference point. For example, a team can use scan results from the main branch at the PR's base commit as the baseline.

~~~text
Baseline at reference revision:
  B = {finding A, finding B, finding C}

Candidate revision:
  C = {finding A, finding C, finding D}

Potential new finding:
  C - B = {finding D}

Potential resolved finding:
  B - C = {finding B}
~~~

Set subtraction is **illustrative once reliable matching exists**. Never compare raw warning counts or filenames alone and assume you can distinguish A/B/C/D.

### 7.1. Baselines must be pinned and reproducible

Store:

- Baseline commit or revision.
- Scanner version.
- Rule profile and policy version.
- Source modules/source sets/artifacts covered.
- JDK, dependency context, and key library models.
- Applied suppression/filter conditions.
- Timestamp, rationale, and owner of the baseline snapshot.

If a baseline auto-updates whenever warnings are added without review, new violations instantly become “legacy debt” and the gate loses meaning.

### 7.2. Which base branch should PR results compare against?

Options carry different meanings:

- **Merge base:** compares against the common ancestor of the feature branch and main branch.
- **Latest default branch:** compares against the latest state of the default branch.
- **Fixed per rollout wave:** compares against an org-chosen anchor to control debt.
- **Previous successful scan:** can be a useful reference, provided version/scope compatibility is checked.

No single choice fits every workflow. For PRs, ensure baseline and candidate are scanned under **comparable configurations**, while handling default-branch changes that happened after branching.

### 7.3. Matching by fingerprint instead of lines alone

A finding may carry:

~~~text
rule_id
qualified_method_or_symbol
primary_location
message_or_normalized_issue_kind
data_flow_origin_and_sink
fingerprint_from_tool
~~~

Line numbers shift when adding imports, renaming files, or reformatting code. Hence, using only `file:line` as a key causes **false new** or **false resolved** findings.

Yet fingerprints are **not perfect identities either**: major refactorings can alter fingerprints while the old bug persists; two similar bugs can collide if a fingerprint is too coarse. Best practice is using verified matching capabilities of the tool/exporter and reviewing edge cases.

## 8. Pitfalls When Comparing Findings Across Runs

| Change | Symptom | How to handle |
| --- | --- | --- |
| **File rename/move** | Same issue counted as new | Match by symbol/flow when supported |
| **Lines added above** | Primary line drift | Do not rely solely on line numbers |
| **Rule ID or version change** | Old warning appears as new finding | Migration mapping and separate reporting category |
| **Severity change** | Old finding crosses new threshold | Define whether gate blocks increased risk or only newly introduced |
| **Scanner scope expansion** | Many findings appear in previously unscanned module | Classify as **newly covered**, do not blame PR |
| **Source/sink summary change** | Data linked via new path | Verify model and real path feasibility |
| **Baseline updated** | Warning disappears from new set | Audit baseline modification permissions |
| **New suppression** | Finding disappears from report | Check rationale, owner, expiry |
| **Scanner timeout on one revision** | Artificially low warnings | Never compare counts when analysis is incomplete |
| **Java/JDK/compiler change** | Different parser/IR/paths | Pin toolchain or classify drift |

Any comparison claiming “the PR introduced no new issues” must be **able to account for these shifts**.

## 9. Three Gate States: PASS, FAIL, and INCOMPLETE

A common mistake is using a single Boolean:

~~~text
passed = (warningCount == 0)
~~~

It ignores input quality. A trustworthy design should have three outcomes:

| Status | Condition | Typically appropriate action |
| --- | --- | --- |
| **PASS** | Scanner completed with required minimum scope and violated no policy thresholds | Allow progression per policy |
| **FAIL** | Analysis yielded valid results with blocking findings or other policy violations | Block; provide fix/review path |
| **INCOMPLETE** | Scanner failed, skipped, timed out, lost critical target, lacked needed model, or lacked comparable baseline data | Do not declare safe; fix scanner or require operational exception approval |

**INCOMPLETE is not PASS**. Whether the pipeline blocks or proceeds on INCOMPLETE is a separate fail-open/fail-closed policy decision, yet the reported status **must never be renamed to pass**.

### 9.1. Fail-open and fail-closed

- **Fail-closed:** if the gate cannot be evaluated, disallow merge/release until the scanner works or approval is granted.
- **Controlled fail-open:** permit progression in defined operational scenarios while explicitly recording **analysis incomplete**, owner, reason, and follow-up remediation.

For critical security gates in sensitive products, fail-closed prevents “break the scanner to merge”. For a minor style check or during a scanner outage, an organization might choose temporary fail-open with proper controls.

**Absolute rule:** never turn scanner errors/timeouts into “0 findings” and report quality passed.

### 9.2. Two independent gates

~~~text
Completeness gate:
  Did the scanner run?
  Is scope complete?
  Are artifact and classpath appropriate?
  Was the scan partial or timed out?

Risk gate:
  Do new findings exceed thresholds?
  Are there unreleasable legacy findings?
  Which exceptions are valid?
~~~

**Passing the risk gate gives no assurance** if the completeness gate failed or lacked sufficient evidence.

## 10. Designing a Multi-Dimensional Blocking Policy

Rather than severity alone, define a gate across:

~~~text
GatePolicy = (
  included modules and source sets,
  required scanner/rule profiles,
  severity or risk thresholds,
  rule/category overrides,
  new-vs-total baseline semantics,
  exception/waiver rules,
  completeness requirements,
  rollout phase
)
~~~

Example semantics:

- For **production code**, block **new security findings** in high-risk groups requiring verification.
- For **style**, block new violations of selected mandatory checks; non-mandatory checks warn only.
- For **test sources**, use tailored thresholds and do not treat test-only warnings as production runtime security risks.
- For **releases**, also account for unapproved critical legacy risks.
- For **scanners**, block or report INCOMPLETE if required modules could not be analyzed.

### 10.1. Policy by category

| Category | Example | Illustrative PR gate | Notes |
| --- | --- | --- | --- |
| **Security injection** | SQL injection, command injection | Block when new finding meets defined threshold | Inspect source-to-sink and models |
| **Critical correctness** | Null dereference, out-of-bounds on critical paths | Block by risk, reachability, and confidence | Not every NPE has equal impact |
| **Resource/availability** | Resource leaks, unbounded loops | Warn or block by threshold/execution path | Check ownership and exceptional paths |
| **Code quality/style** | Checkstyle naming, imports, braces | Block new violations on selected handwritten sources | Policy convention, not security proof |
| **Architectural constraints** | Forbidden module dependencies | Block on new forbidden dependency | Verify import/call path |
| **Dependency inventory** | Artifact version flagged with advisory | Dedicated dependency gate if team chooses | Do not confuse with source static analysis |

Never compare raw severity labels across two tools directly without verified mappings and rules. A `High` label on a naming check may merely be a **code-style blocking level**, carrying nowhere near the same meaning as a SQL injection vulnerability.

### 10.2. Confidence and human review requirements

A policy can split into:

- **Auto-block:** new high-risk finding meeting clear rule conditions.
- **Review-required:** potentially severe finding lacking full context; reviewer must confirm or classify.
- **Warn-only:** below threshold; create tickets or periodic reports.
- **Suppressed with approval:** evaluated finding with a valid active exception.

These are **handling dispositions**, not truth classifications `TP`/`FP`. A warning can be a TP yet sit in controlled warn-only mode.

## 11. Java Example: How Should New SQL Injection Be Handled?

Suppose a PR adds a method:

~~~java
final class CustomerRepository {
    void searchByName(java.sql.Statement statement, String inputName)
            throws java.sql.SQLException {

        String sql = "SELECT id FROM customers WHERE name = '" +
                inputName + "'";

        try (java.sql.ResultSet rows = statement.executeQuery(sql)) {
            while (rows.next()) {
                // Read data.
            }
        }
    }
}
~~~

If `inputName` arrives from an untrusted request or message queue, data enters the SQL statement via concatenation. A taint analyzer with appropriate models can report a **new source-to-sink path**.

### 11.1. Reading the gate and finding

1. **What kind of finding is it?** Does the injection rule describe untrusted data reaching a raw SQL sink?
2. **Is it new?** Was the method/call chain added by the PR, or did the scanner just enable the rule?
3. **Is it in scope?** Were the module holding `CustomerRepository` and the entry point scanned?
4. **Is the path feasible?** Can callers supply unconstrained data to `searchByName`?
5. **Is there a context-appropriate barrier?** Calling `trim()` does not make a string safe for SQL concatenation.
6. **What does policy require?** Auto-block or pre-merge review?

A finding considered critical by policy **can block a PR before a full exploit test exists**. Yet never interpret it as “an active exploit incident occurred”.

### 11.2. Fixing with parameterized APIs

~~~java
final class CustomerRepository {
    void searchByName(java.sql.Connection connection, String inputName)
            throws java.sql.SQLException {

        String sql = "SELECT id FROM customers WHERE name = ?";

        try (java.sql.PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setString(1, inputName);

            try (java.sql.ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    // Read data.
                }
            }
        }
    }
}
~~~

`PreparedStatement` separates **values** from SQL syntax in this case. That does not automatically solve authorization, dynamic table/column names, or other vulnerability classes.

After fixing, verify that:

- The runtime call site actually invokes the safe version.
- Regression tests confirm queries work with special characters.
- The scanner reruns with the **same scope**, rules, and models.
- The finding disappears **because the sink flow was properly handled**, not because rules/sources were excluded.

## 12. Java Example: Nullness, Feasibility, and Blocking Threshold

~~~java
static int lengthOfDisplayName(String displayName) {
    return displayName.length();
}
~~~

A nullness checker may report `possible-null-dereference`. Severity depends on:

- Can `displayName` receive `null` on valid call paths?
- Do callers check for null or enforce guaranteed preconditions?
- Is this in an experimental worker or a critical production flow?
- Does an NPE cause a normal error response, transaction failure, or wider outage?

If callers can indeed pass `null`, the finding requires fixing per contract:

~~~java
static int lengthOfDisplayName(String displayName) {
    if (displayName == null) {
        return 0;
    }
    return displayName.length();
}
~~~

Returning `0` is an **illustrative policy**, not automatically right for business logic. Another option is requiring explicit non-null and validating at boundaries.

### 12.1. A warning can be a false positive

~~~java
static int safeLength(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
~~~

Here the `input == null` branch exits before dereferencing. If a scanner still warns at `length()`, inspect its CFG, path conditions, source artifact, and rule. A proven **FP** can be handled via model/rule fixes or narrow suppression.

**Do not disable the whole nullness rule** because of one FP; doing so hides new NPEs and undermines the gate's purpose.

## 13. Java Example: Resource Leak on an Exception Path

~~~java
static int firstByte(java.nio.file.Path path) throws java.io.IOException {
    java.io.InputStream stream =
            java.nio.file.Files.newInputStream(path);

    int value = stream.read();
    stream.close();
    return value;
}
~~~

If `read()` throws `IOException`, the subsequent `close()` call does not run. A resource analyzer may report a leak path via the exceptional exit.

### 13.1. Assessing risk and gate

- Is this path called frequently per request/worker?
- Does the method own the stream? With `Files.newInputStream`, the caller is responsible for closing it.
- Is there a risk of file-descriptor exhaustion or availability impact?
- Was the finding introduced by the PR or is it legacy code?

If policy classifies new production resource leaks as mandatory fixes, the gate can block. If impact is lower, still record and track it rather than turning it into “no defect”.

### 13.2. Fixing the root cause

~~~java
static int firstByte(java.nio.file.Path path) throws java.io.IOException {
    try (java.io.InputStream stream =
                 java.nio.file.Files.newInputStream(path)) {
        return stream.read();
    }
}
~~~

`try-with-resources` guarantees closing the stream upon exiting the block per Java semantics, including on exception paths after opening succeeds.

In CI, confirm the finding disappears due to structural resource handling, not because the resource-leak rule was disabled.

## 14. Checkstyle Example: New Violations Whose Risk Differs from Runtime Bugs

~~~java
final class customer_service {
    static void print( int count ){
        if(count>0)
            System.out.println(count);
    }
}
~~~

If Checkstyle enables `TypeName`, `NeedBraces`, `WhitespaceAround`, and related checks, this code violates class naming conventions, missing braces, and spacing.

### 14.1. Appropriate blocking conditions

Under a policy of **“do not introduce new style violations into handwritten production code”**, a new `NeedBraces` warning can fail a PR. This is a **maintainability/consistency policy**, not a claim that the code is a security vulnerability.

A more conforming version:

~~~java
final class CustomerService {
    static void print(int count) {
        if (count > 0) {
            System.out.println(count);
        }
    }
}
~~~

When refactoring public classes or methods invoked via reflection, verify API compatibility and run tests. Fixing names and braces does not prove business logic is correct.

### 14.2. Do not confuse style severity with security severity

A Checkstyle violation may carry severity `error` to fail CI. Here “error” is a **team-configured blocking level**, not equivalent to a critical security finding.

To aggregate risk across scanners, use **deliberate category/metadata mapping** instead of matching strings like `ERROR`, `High`, or `Critical`.

## 15. Illustrative Gate Policy Design

A policy table is easier to review than a generic warning-count formula:

| Context | Condition | Outcome |
| --- | --- | --- |
| PR, production Java | **New critical/high injection** without valid waiver | FAIL |
| PR, production Java | **New high correctness** under approved rule | FAIL or mandatory review |
| PR, code style | **New violation** of mandatory check on handwritten source | FAIL |
| PR, legacy warnings | Only existing findings matching baseline | PASS new-code gate; keep managing debt |
| Release | Unwaived legacy critical issue **without risk approval** | FAIL release gate |
| Any gate | Scanner skipped, failed, or missing required module | INCOMPLETE |
| Any gate | New finding has **valid, properly scoped** waiver | Handle per exception policy; still record |
| Any gate | Results cannot match baseline due to engine/config change | INCOMPLETE or approved migration workflow |

### 15.1. **Conceptual** YAML configuration

The following **is not runnable syntax for Gradle, Maven, SonarQube, CodeQL, or any specific scanner**. It illustrates fields a custom policy evaluator might need:

~~~yaml
policy_version: "example-v1"

scope:
  required_modules: [api, core, worker]
  required_source_sets: [main]
  require_completed_scan: true
  require_baseline_comparable: true

pull_request:
  baseline: reviewed_reference_revision
  block_on_new:
    - category: injection
      min_risk: high
    - category: correctness
      min_risk: high
    - category: style
      selected_rules: [NeedBraces, AvoidStarImport]
  legacy_findings:
    mode: track_not_block

release:
  block_on_unwaived_total:
    - category: security
      min_risk: critical

exceptions:
  require_owner: true
  require_reason: true
  require_review_or_expiry: true

on_scanner_incomplete: INCOMPLETE
~~~

**Do not copy this config into a tool and assume it will be parsed.** In production, use your engine/platform's native policy mechanism, or build a custom evaluation step with schema and source-data validation.

### 15.2. Decisions config alone cannot make

A machine-readable policy still requires defining:

- Which rule IDs and versions map to `category: injection`?
- Is `min_risk: high` derived from scanner severity or contextual assessment?
- Does `new` rely on fingerprints, line diffs, or issue matching?
- Are `waiver` exceptions permitted for critical security groups?
- When an engine lacks confidence, does the gate require review or block?
- When a new rule is unmapped in config, is it silently skipped? **Never silently ignore unmapped rules**; define an explicit fallback policy.

## 16. Conceptual Gate Evaluation Algorithm

A policy evaluator can proceed in order:

~~~text
1. Read scan metadata, revision, source scope, and rule profile.
2. Check scanner health and scope completeness.
   If required results are missing: INCOMPLETE.
3. Load baseline and verify compatibility.
   If not reliably comparable: INCOMPLETE
   or switch to an approved migration workflow.
4. Normalize findings by rule, category, scope, and identity.
5. Match current findings against baseline; mark new/existing/resolved.
6. Assess risk from rule + context; do not rely solely on raw severity.
7. Validate waivers/suppressions by identity, owner, and expiry.
8. Apply distinct policies for PR, main, and release.
9. If blocking violations exist: FAIL.
   Otherwise: PASS.
10. Write report with decision rationale, scope, and evidence.
~~~

### 16.1. Scanner-agnostic Python pseudocode illustrating logic

~~~python
from enum import Enum

class GateResult(Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    INCOMPLETE = "INCOMPLETE"

def evaluate_gate(scan, baseline, policy):
    if not scan.completed or not scan.required_scope_covered:
        return GateResult.INCOMPLETE

    if baseline is None or not baseline.comparable_with(scan):
        return GateResult.INCOMPLETE

    findings = normalize_and_match(scan.findings, baseline)
    blocking = []

    for finding in findings:
        if not finding.in_required_scope:
            continue

        if valid_reviewed_waiver(finding, policy):
            continue

        if policy.blocks(finding):
            blocking.append(finding)

    return GateResult.FAIL if blocking else GateResult.PASS
~~~

`normalize_and_match`, `valid_reviewed_waiver`, and `policy.blocks` are **unimplemented conceptual functions**. This is not a ready-to-run script. A real implementation must validate input schemas, handle parse failures, rule version shifts, duplicates, concurrency, and guard configs against unauthorized tampering.

### 16.2. Why check completeness before finding counts?

If the scanner fails to read `worker`, all findings in `worker` vanish. If the gate checks only `blocking.length == 0`, this failure causes a **false PASS**.

A three-state policy forces the pipeline to recognize **“no trustworthy information”** as distinct from **“analyzed and found zero blocking violations”**.

## 17. CI Flow and Verification Checkpoints

~~~mermaid
flowchart TD
    A["Checkout revision under review"] --> B["Build/generate with pinned toolchain"]
    B --> C["Run required source + bytecode + security scanners"]
    C --> D{"Scan and required scope complete?"}
    D -->|No| X["INCOMPLETE: report error or approval workflow"]
    D -->|Yes| E["Read findings, metadata, rule profile"]
    E --> F{"Baseline comparable?"}
    F -->|No| X
    F -->|Yes| G["Match findings, classify new/legacy"]
    G --> H["Apply risk policy and reviewed waivers"]
    H --> I{"Any blocking findings?"}
    I -->|Yes| J["FAIL: fix or process approved exception"]
    I -->|No| K["PASS policy, continue pipeline"]
    J --> L["Archive report, evidence, and audit trail"]
    K --> L
    X --> L
~~~

This diagram applies to a baseline-based policy. For a release gate relying purely on **total unresolved findings**, a baseline may be **optional**; in that case, the baseline-compatibility branch is replaced with appropriate release-data checks. Crucially, **do not assume every gate requires a baseline**.

### 17.1. Separating build failures from finding violations

| Situation | Classification to record |
| --- | --- |
| Compiler error | BUILD FAILED; scan may lack sufficient input |
| Test failure | TEST FAILED; distinct from static findings |
| Scanner fails to load config | ANALYSIS FAILED/INCOMPLETE |
| Scanner timeout | ANALYSIS PARTIAL/INCOMPLETE |
| Scanner completes, new blocking finding present | QUALITY GATE FAIL |
| Scanner completes, no blocking findings | QUALITY GATE PASS within scope/policy |
| Scanner completes, only low legacy issues found | May PASS PR gate; backlog remains |

Never call a `SKIPPED` scanner step “no bugs” merely because the CI UI shows a green icon for the overall job.

## 18. Gradle and Maven: Integrating with Blocking Conditions

In Java projects, first run the **right scanners** with exact source roots, compiled artifacts, and classpaths. Risk/new-finding evaluation can live in the scanner platform or a dedicated CI step.

### 18.1. Gradle: distinguishing task execution from decision rules

**Illustrative** commands:

~~~bash
# If the project applies the Gradle Checkstyle plugin:
./gradlew checkstyleMain

# If the check task is wired to the appropriate verification tasks:
./gradlew check
~~~

`checkstyleMain` checks the main source set when that task exists. It does **not** automatically replace scanners detecting SQL injection or NPEs.

For a bug/security gate, integrate the appropriate tools and verify:

- The plugin or CLI scanner is actually enabled.
- Which projects/modules/source sets are selected.
- Whether input bytecode was compiled from the exact revision.
- Whether classpath and external models suffice for the checked rules.
- Whether results carry sufficient rule metadata and locations for baseline comparison.

**There is no single universal Gradle task name for every SAST engine.** Follow each tool's documentation when configuring.

### 18.2. Maven: plugin goals and lifecycles differ

**Illustrative** commands:

~~~bash
# Only when the POM configures the appropriate plugins:
mvn verify

# If the Maven Checkstyle Plugin is configured in the project:
mvn checkstyle:check
~~~

`mvn verify` executes only goals actually bound to the lifecycle. Declaring a plugin dependency **does not prove** the plugin executed, and generating HTML/XML reports **does not mean a blocking gate exists**.

In multi-module Maven builds, flags like `-pl`/`-am` can restrict which modules build/scan. Compare the expected module list against the **log of actually analyzed modules**, not just the exit code.

### 18.3. Do not lock the gate to an assumed output format

Scanners may emit SARIF, XML, JSON, or API payloads. Exporting SARIF does not guarantee policy fields like **calibrated risk**, **waiver expiration**, or **scope completeness** appear in standardized fields.

When building an external gate:

1. Select vendor-supported output data.
2. Verify schema and parser.
3. Normalize rule IDs, locations, and fingerprints with tests.
4. Store scan metadata alongside the artifact.
5. Define behavior when critical fields are missing: **UNKNOWN/INCOMPLETE** or an approval workflow, never defaulting to safe.

## 19. Three Policy Tiers: Pull Request, Main Branch, and Release

Different development stages can apply different thresholds:

| Stage | Goal | Appropriate gate |
| --- | --- | --- |
| **IDE/local build** | Fast developer feedback | Warn and optionally fail basic selected rules |
| **Pull request** | Introduce no new high-risk violations | Block new blocking findings; verify completeness |
| **Default branch/nightly** | Assess whole codebase and technical debt | Full scan; track total risk and aging/coverage |
| **Release** | Do not ship with unapproved critical risk | Full-scope release gate; verify waivers/expiries |
| **Post-release** | Track issues discovered later | Triage, remediation SLA; never rewrite history |

### 19.1. PR gates should not blindly ignore legacy code

A PR can edit a new call site that turns an old method into a bug path. Even though the primary location sits in legacy code, the issue may have been **introduced by the new change**.

If a tool reports only on changed lines, clarify whether that is a **reporting policy** or an **analysis engine limitation**. A “0 new issues” report does not prove there are no interprocedural impacts on legacy lines.

### 19.2. Full scans answer a different question

Full scans uncover pre-existing issues skipped by new-code gates. To prevent infinite accumulation:

- Assign owners and priorities to the backlog.
- Track finding age in days.
- Review critical/high debt against published policies.
- Enforce waiver expiration or re-approval.
- Track trends while keeping matching consistent across tool upgrades.

Do not use full-scan total warning counts to **directly penalize** an unrelated PR if policy guarantees only no new debt.

## 20. Rolling Out Gates in Phases Instead of Disabling Scanners

A rollout strategy is easier to adopt with a clear roadmap:

### Phase 0 — Observe

- Run scanners in **non-blocking** mode for baseline data.
- Verify scope, classpath, rule profiles, and stability of finding IDs.
- Categorize FP clusters and identify missing library models.
- Define rule/category/risk mappings and baseline anchor.
- Establish scan completeness as an independent metric.

### Phase 1 — Block obvious new risks

- Enable the gate for **new blocking security findings** per approved policy.
- Establish review workflows for high-risk findings with unclear feasibility.
- Ensure scanner failures/skips cannot turn into PASS.
- Create an exception process with approvals and expiry.

### Phase 2 — Expand correctness and conventions

- Add team-verified nullness/resource/architecture rules.
- Enforce new style rules on owned sources; limit overly broad exceptions.
- Track precision/triage effort so developers do not ignore the scanner.

### Phase 3 — Address total debt and release risk

- Set dedicated SLAs for high-risk backlogs.
- Control unwaived legacy findings at the release gate.
- Audit old suppressions and uncovered modules.
- Report trends by risk category and status rather than raw totals.

Announce rollout version changes clearly so reviewers understand why the same finding blocks merge this week when it previously only warned.

## 21. Triage, False Positives, and Exceptions Inside the Gate

A trustworthy gate requires finding dispositions beyond just “fix” or “disable rule”.

### 21.1. Statuses to distinguish

| Classification | Truth about the finding | Appropriate action |
| --- | --- | --- |
| **True positive** | Real issue exists | Fix, or accept risk with approval |
| **Proven false positive** | Path infeasible or rule misapplied | Fix model/rule or narrow suppression |
| **Unverified / needs investigation** | Insufficient evidence | Add analysis, tests, or contracts |
| **Accepted risk** | Real issue temporarily tolerated | Owner, rationale, scope, expiry, and audit |
| **Duplicate** | Multiple findings for same root cause | Merge per policy; do not call FP |
| **Out of scan scope** | Outside current targets/rules | Document limit; do not interpret as eliminated bug |

A suppressed warning is not necessarily an FP; an **accepted-risk TP remains a TP**.

### 21.2. Sample exception record

~~~text
Waiver ID:
Rule ID / category:
Exact module / location / issue identity:
Reason: confirmed FP / accepted risk / other approved reason
Evidence:
Owner:
Approver:
Created at:
Expires or must-review-at:
Risk impact / compensating control:
Reference issue / PR:
Review triggers: code change, tool/model upgrade
~~~

This is a **governance template**, not a mandatory suppression format of any scanner. Having an exception does not guarantee the engine still emits suppressed raw findings; understand how your tool behaves.

### 21.3. Preventing bypasses via suppressions or baselines

A policy can mandate:

- New suppressions on security rules require an authorized reviewer.
- Baseline updates must log justification and the list of findings moved to legacy.
- Exceptions must **match exact rule/issue/location**, disallowing arbitrary wildcards.
- Expired waivers do not continue auto-passing.
- Changes to rule profiles and file exclusions are reviewed as **changes to detection capability**, not merely “CI tuning”.
- Critical exceptions may require re-verification at the release gate.

**Strictly avoid the shortcut**: “scanner reported High → ignore the entire module to turn PR green”.

## 22. Measuring Gate Effectiveness Without Fooling Yourself

Metrics worth tracking:

| Group | Metric | Meaning |
| --- | --- | --- |
| **Coverage** | Expected vs. analyzed modules/files/classes | Is scope sufficient? |
| **Reliability** | Scanner completed, failed, timed out, skipped | Does the gate have trustworthy data? |
| **Risk** | New blocking findings by category | Quality of new changes |
| **Debt** | Total open, aging, backlog by impact | Accumulated risk |
| **Exceptions** | Waiver count, expired/unreviewed | Exception governance debt |
| **Triage** | Confirmed TP/FP, unresolved findings | Signal-handling capacity |
| **Throughput** | CI duration and rerun frequency | Cost of operating the gate |
| **Effectiveness** | Post-merge escaped bugs and regression cases | Signals of remaining blind spots |

### 22.1. Precision and recall require ground truth

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
~~~

Neither metric can be inferred from total warning counts alone. Measuring recall requires a **method to discover missed real bugs**, such as benchmarks, tests, independent audits, or reliably labeled incident data.

If you review only findings emitted by the scanner, you can estimate precision on the reviewed sample, yet **have no idea how many FNs exist** without examining unreported code.

### 22.2. Falling warning counts can be a bad sign

Before config edit:

~~~text
Scanned modules: api, core, worker
Enabled security rules: 12
Visible warnings: 45
~~~

After config edit:

~~~text
Scanned modules: api
Enabled security rules: 3
Visible warnings: 2
~~~

Warnings dropping from 45 to 2 **does not prove risk fell**. The config lost modules and rules. Compare **scope, scanner status, rule profile, raw/visible findings, and code revision** together.

### 22.3. Avoid incentivizing metric gaming

If teams are judged solely on low warning counts, they are incentivized to suppress or exclude broadly. Metrics should reward:

- Real defects fixed with tests.
- Clear, complete analysis scope.
- Exceptions backed by evidence, review, and expiration.
- Scan stability and reproducibility.
- Genuine risk-debt reduction over time.

## 23. Designing Tests for Gate Policies

Like static analysis rules, blocking policies require **positive tests, negative tests, and infrastructure-failure tests**. Never deploy with only one happy-path check.

| Test | Policy input data | Expected outcome |
| --- | --- | --- |
| **New high injection** | New finding, production scope, unwaived | **FAIL** |
| **Existing high in baseline** | Old finding matches baseline; PR gate checks new only | **PASS new-code gate**, debt still visible |
| **New low style** | Non-blocking rule | **PASS** or warn, per policy |
| **New NeedBraces** | Mandatory style rule on handwritten main | **FAIL** |
| **Valid waiver** | Exact rule/location, owner, unexpired | Follow waiver policy; record evidence |
| **Expired waiver** | Blocking finding with expired exception | **FAIL** or review required per policy |
| **Scanner skipped** | No findings, status skipped | **INCOMPLETE** |
| **Missing module** | Required `worker` not analyzed | **INCOMPLETE** |
| **Incompatible baseline** | Different scanner/rule versions without migration | **INCOMPLETE** or approved re-baseline flow |
| **Shifted code lines** | Same issue with changed line number | Do not count as new if matching supports it |
| **Rule severity upgraded** | Old finding upgraded from Medium to High | Apply defined risk/reclassification rule |
| **Duplicate findings** | Two reports pointing to same root cause | Match/deduplicate per policy |
| **Fixed issue returns** | Previously resolved finding re-added by PR | Treat as reintroduced per policy; usually block |
| **Class-wide suppress** | Hides new warnings beyond intended exception | Tests must catch overly broad suppression |

### 23.1. End-to-end testing

A pilot pipeline should maintain a small Java test module with:

- An intentional Checkstyle rule violation to verify the style gate runs.
- A nullness or security test fixture with a clear defect path for the target scanner.
- A fixed version confirming the finding clears.
- An intentionally omitted required source set or module to test the completeness gate.
- One valid waiver and one expired waiver to test exception governance.

**Do not** embed intentional vulnerabilities inside production applications. Use dedicated test fixtures or isolated repositories with appropriate scope and access controls.

## 24. Checklist for Deploying a Gate in CI

Before enabling blocking criteria on a Java project, verify:

1. **What is the gate's goal?** PR new issues, full release risk, or style conventions?
2. **Required scan scope** covers which modules, source sets, generated sources, and bytecode?
3. **Commit, JDK, dependencies, and scanner versions** are pinned/recorded?
4. **Rule profiles** sufficiently cover the risks being protected against?
5. **Baseline source** is defined with explicit revision/scope and reviewed on updates?
6. **New-finding matching** handles line drift, renames, duplicates, and scanner upgrades?
7. **Severity/risk mapping** distinguishes injection, correctness, resources, and style?
8. **Waivers** include evidence, narrow scope, approver, and review expiration?
9. **Suppressions and report filters** are never confused with bug fixes?
10. **Scanner fail/timeout/skip** classifies as INCOMPLETE instead of 0 warnings?
11. **Classpath, generated code, and external models** suit interprocedural rules?
12. **PR and release CI gates** have distinct documented objectives?
13. **Raw/visible/blocking findings** are distinguished per tool capabilities?
14. **Test cases** cover PASS/FAIL/INCOMPLETE and exceptions?
15. **Responders when a gate fails** know how to read reports and request reviews?
16. **Final report** states explicitly what went unchecked and the assurance level?

## 25. Practice Exercises with Answers

### Exercise A — Total warnings vs. new warnings

A repository has 220 findings in its baseline. A PR introduces three new findings: one High SQL injection, one new `NeedBraces`, and one other Low finding. Policy blocks new High injection and `NeedBraces` on main.

**Question:** What does the gate conclude if the scanner finished, scope is complete, and no waivers exist?

**Answer:** **FAIL**, because at least two findings belong to blocking categories. The 220 legacy findings do not block the PR under this new-code policy, though they must still be managed; the new Low finding may warn only.

### Exercise B — Scanner did not run

A job reports `Findings: 0`, yet status shows `Scanner: SKIPPED` and module `worker` was unscanned.

**Question:** May it return PASS?

**Answer:** No. The outcome is **INCOMPLETE** under the three-state model; operational policy dictates whether to block merge or grant an infrastructure exception, yet it cannot declare safety verified.

### Exercise C — Baseline line drift

A developer adds 20 import lines. An existing warning at line 50 moves to line 70 without changing symbol or cause.

**Question:** Should it count as a new warning solely because the line number changed?

**Answer:** No. Match by rule, symbol, code flow/fingerprint, or verified tool matching. Using `file:line` alone falsely reports “new”.

### Exercise D — Newly enabled rule

No source changed, yet CI upgrades the scanner version and enables a new resource-leak rule, uncovering 10 findings in old code.

**Question:** Are these “newly introduced bugs” or “newly detected findings”?

**Answer:** These are **newly detected findings**; there is no evidence the PR introduced those 10 bugs. They still require triage and risk management, handled via a scanner-upgrade/baseline workflow rather than blaming the PR.

### Exercise E — Non-uniform severity

A Checkstyle rule `NeedBraces` emits `ERROR`, and a taint rule emits `High SQL injection`.

**Question:** Can you say they carry equal security impact?

**Answer:** No. Checkstyle `ERROR` can mean build-fail severity under style conventions, whereas High injection classifies a security risk. Policy needs distinct category/rule mappings.

### Exercise F — Accepted risk vs. false positive

A real resource leak exists, yet the owner approves deferring the fix for 30 days.

**Question:** May it be marked FP, and what should the gate do when 30 days expire?

**Answer:** No; it remains a **true positive with accepted risk**. Record owner, approval, impact, scope, and expiry. Upon expiration, the gate or review workflow must require remediation or re-approval rather than auto-passing on the stale waiver.

### Exercise G — Old line gains a new defect path

A PR adds a caller passing `index = list.size()` to old method `list.get(index)`. The primary finding sits in the old method and not on changed lines.

**Question:** What can reporting only findings on changed lines miss?

**Answer:** It can miss a **defect path introduced by the PR** whose sink happens to sit on an old line. Define “new” with respect to data flow/call sites or use suitable checks rather than equating changed-line reporting with full new-defect analysis.

### Exercise H — Disabling rules to pass the gate

A scanner emits many nullness FPs, and the team proposes disabling nullness checks project-wide to keep CI green.

**Question:** Why is this dangerous? What is better?

**Answer:** Disabling the rule removes detection of real NPEs. Cluster FPs, inspect library contracts/flows, improve models, add rule tests, and apply narrow evidence-backed suppressions. If a rule is intentionally disabled, record the coverage loss with formal approval.

### Exercise I — Raw, visible, and blocking

An engine has 30 raw findings, the dashboard shows 8 High findings, and policy blocks 2 new findings among those 8.

**Question:** Is calculating “fixed bugs” as `30 - 8 = 22` valid?

**Answer:** No. Those 22 findings may simply be **filtered from view**, not fixed. Nor does blocking only **two findings by policy** mean the remaining 6 High findings carry zero risk.

### Exercise J — Writing a Java gate rule

A project has modules `api`, `domain`, and `worker`. Goal: block PRs introducing new SQL injection or high-confidence null dereferences on main; style warnings do not block; missing modules cannot PASS.

**Suggested answer:**

~~~text
Required scope: api/main, domain/main, worker/main
Required status: all selected scanners completed
PR baseline: reviewed reference revision with compatible configuration

FAIL if:
  new, unwaived SQL injection finding in required scope; or
  new, unwaived high-confidence null dereference above risk threshold.

INCOMPLETE if:
  scanner failed/skipped/timed out; or
  required module missing; or
  baseline cannot be compared.

PASS otherwise:
  still include nonblocking style/debt findings in report.
~~~

These are **policy semantics**; map exact rule IDs and metadata sources for your scanner before automating.

### Exercise K — Distinguishing two gate types

A release has a Critical finding from 6 months ago, unfixed and unwaived. A new PR introduces zero findings.

**Question:** What might the PR new-code gate and the release full-risk gate return?

**Answer:** The PR gate can **PASS** because there are no new blocking findings (assuming full scan and new-code policy). The release gate can **FAIL** because an unaccepted Critical remains. Both outcomes are consistent; they enforce different policies.

### Exercise L — Reading an untrustworthy report

~~~text
Commit: abc123
Scanner: success
Expected modules: 5
Analyzed modules: 3
Rule profile: unknown
Baseline revision: unknown
Visible new issues: 0
~~~

**Question:** Can you claim “proven free of new issues”?

**Answer:** No. Two modules are unscanned, and rule profile and baseline are unknown. Report **INCOMPLETE**, complete scope/config/baseline, and then evaluate new violations.

## 26. Key Takeaways to Remember

- **A quality gate is a decision policy**, not a proof that Java code is completely safe. A non-blocking finding can still be a real defect.
- **Risk thresholds and new-violation conditions are two separate axes**. Use them to avoid blocking PRs on legacy debt while still tracking and reducing existing risks.
- **“New” must be defined**: newly introduced differs from newly detected; changed-line findings differ from new data-flow issues; baselines need reliable anchors, rules/profiles, and matching.
- **PASS, FAIL, and INCOMPLETE differ**. Skipped/timed-out scanners, missing modules, missing classpaths, or incompatible baselines **must never silently turn into PASS**.
- **Severity, confidence, impact, and exposure are not equivalent**. A High injection and a Checkstyle error must be evaluated under appropriate category/rule policies.
- **Suppressions, accepted risks, duplicates, and false positives** carry distinct meanings. Exceptions need evidence, narrow scope, owners, reviewers, and expirations.
- **CI must verify sufficient inputs**: right commit, source sets, compiled artifacts, JDK, dependencies, rule profiles, source/sink models, and executed tasks.
- **Do not measure success solely by shrinking warning counts**; also track coverage, completeness, new blocking findings, backlog, waiver debt, and evidence of real fixes.
- **New-code PR gates and full-risk release gates can yield different valid decisions** because their objectives and scopes differ.
- Across **IDE, build, and CI**, the responsible conclusion is: **“Analysis completed within the stated scope and found no violations of this gate policy”**, never **“0 defects across the entire system”**.
