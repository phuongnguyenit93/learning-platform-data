# Triaging Initial Results and Establishing a Reviewed Backlog

## 1. The First Scan Is Not an Immediate Fix-Everything To-Do List

When introducing static analysis into a Java project that has existed for many years, the initial scan often produces a long list: null dereference alerts, SQL injection, resource leaks, deprecated APIs, code smells, high complexity, along with many findings that may overlap or depend on runtime configuration. Some are real bugs; some are conservative warnings; some belong to libraries, generated code, or modules no longer deployed. Treating every line in the report as a brand-new bug to fix immediately can overwhelm the team and erode trust in the tool.

The goal of the first scan is to **build a verifiable inventory**, classify each result based on evidence, and establish a **reviewed backlog** (reviewed baseline/backlog). Only then does the team decide which issues must be fixed, which are accepted for a bounded period, which are false positives, which need more information, and which are out of scope.

The lesson **Triaging Initial Results and Establishing a Reviewed Backlog** belongs to the **Legacy Project Adoption** chapter in the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. It focuses on applying static analysis principles for Java source/bytecode to a legacy codebase: freezing scan configuration, normalizing findings, distinguishing findings from root causes, verifying nullness/taint/CFG/call paths, managing false positives and unknowns, assigning ownership, assessing risk, establishing a baseline, and tracking backlog across IDE, build, and CI.

After this lesson, you will be able to:

- Prepare an initial scan with reproducible scope, revision, and configuration.
- Normalize findings from source/bytecode analyzers and distinguish raw findings from actionable issues.
- Classify `CONFIRMED`, `FALSE_POSITIVE`, `DUPLICATE`, `OUT_OF_SCOPE`, `UNKNOWN`, and `INCOMPLETE` based on evidence.
- Evaluate null dereference, SQL taint, resource lifecycle, and interprocedural warnings in legacy code.
- Record accepted or deferred issues without turning them into false positives.
- Establish a baseline with version, owner, rationale, expiration, and change policy.
- Track legacy debt, new findings, and triage quality without obscuring risk.

> **Principle:** A baseline is a record of reviewed results at a specific revision and under a specific configuration. It is not a certificate that the baselined code is safe.

## 2. Things to Agree Upon Before the First Scan

A report can only be interpreted if you know precisely **what was scanned, with which tool, and under which assumptions**. Before running, record at minimum:

| Category | Information to Lock Down |
| --- | --- |
| Source revision | Commit SHA, branch, dirty working tree, and snapshot timestamp. |
| Build | Maven/Gradle wrapper, profiles, tasks, compiler flags, generated source phase. |
| Java toolchain | JDK, source/release level, bytecode target, and annotation processors. |
| Scope | Modules, source roots, test roots, generated code, exclusions, and entry points. |
| Dependencies | Resolved classpath/module path, JAR versions, and repository settings. |
| Analyzer | Engine name/version, plugins, rule packs, and rule configurations. |
| Models | Frameworks, sources/sinks, sanitizers, nullness, and library summaries. |
| Execution | Local/CI image, OS, memory/time budget, parallelism, and cache state. |
| Output | Format, dedup policy, severity mapping, suppressions, and baseline behavior. |

If two scans differ in JDK, classpath, profiles, or rule versions, differences in findings may stem from the **analysis environment** rather than the code. Do not call every new finding a regression before ruling out those configuration changes.

### 2.1. Choosing a Representative Revision

Choose a stable, buildable commit that represents the code to be deployed. If the working tree contains uncommitted changes, record them explicitly or create a dedicated snapshot. A scan on an undefined code state is very hard to reproduce when triaging weeks later.

### 2.2. Choosing the Right Artifacts and Phase

Java source analyzers may require generated sources and symbol resolution. Bytecode analyzers require class files built from the right sources, compiler options, and dependencies. Running a scanner before annotation processing/code generation may cause the report to miss auto-generated implementations or mappers.

A successful build does not automatically prove the scanner analyzed every module. Check that the scanner receives the right artifacts, module graph, and entry points; record skipped files, parser errors, and unresolved targets.

### 2.3. Distinguishing Production Code, Test, and Generated Code

Do not exclude test/generated code out of habit alone. Define the objective:

- If assessing production risk, test fixtures may be out of scope yet still must be recorded explicitly.
- If a test harness or migration tool is used in CI/release, it can affect supply chain or build integrity.
- Generated code may contain bugs from templates/configuration; sometimes fixing the template is the right remediation.
- Vendor/third-party source may sit outside ownership yet still must be recorded if packaged and deployed.

### 2.4. Do Not Turn an Incomplete Scan into a Clean Baseline

If the build fails, the parser does not support the source level, JARs are missing, calls are unresolved, or the analyzer times out, the result must carry the corresponding **incomplete/failed** status. Never store a `0 findings` snapshot as a complete baseline when part of the scope was not scanned.

## 3. Pipeline from Raw Report to Reviewed Backlog

A controllable process can be divided into layers:

```mermaid
flowchart TD
    A["Lock revision, JDK, build, and scope"] --> B["Run analyzer and store raw report"]
    B --> C["Check completeness and coverage"]
    C --> D["Normalize rule, location, path, and fingerprint"]
    D --> E["Group duplicates by root cause"]
    E --> F["Triage evidence and classify"]
    F --> G["Assess severity, owner, actionability"]
    G --> H["Establish reviewed baseline"]
    H --> I["Create backlog with deadlines and policy"]
    I --> J["CI tracks new issues and changes to old issues"]
    C --> K["Incomplete: add models or re-scan"]
    K --> B
```

Each layer has a distinct responsibility:

1. **Raw report:** store what the analyzer emitted without overwriting it with filtered data.
2. **Completeness:** verify the scanner actually ran the full committed scope/rules.
3. **Normalization:** standardize identifiers, severity, locations, paths, and metadata across versions.
4. **Deduplication:** group findings sharing the same cause per policy.
5. **Triage:** verify true/false/unknown using evidence.
6. **Risk and ownership:** determine severity, accountable owner, and action.
7. **Reviewed baseline:** save decided states at a specific revision.
8. **Backlog:** track fixes, risk acceptances, exceptions, and due dates.

Do not collapse all of this into a single "import findings and mark as baseline" operation. Doing so makes it impossible to know whether an issue was retained because it was verified, ignored, or never reached by the scanner.

## 4. Finding, Issue, Root Cause, and Action Item Are Different Units

An analyzer may emit a finding at every sink, every dereference, every call path, or every line. Development teams, however, typically need to manage **causes** and **fixes**.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Raw finding** | A single result emitted by the analyzer. | Taint path from `request.name` to `Statement.executeQuery`. |
| **Normalized finding** | Finding with standardized rule ID, location, path, and metadata. | Same issue after porting reports across two scanner versions. |
| **Issue** | Unit requiring triage/management. | SQL injection in a repository method. |
| **Root cause** | Underlying cause capable of generating multiple findings. | Shared helper concatenating input into a SQL string. |
| **Action item** | Fix/mitigation work with an owner and deadline. | Replace helper with parameterized query, update callers. |

### 4.1. One Root Cause Can Produce Multiple Findings

```java
static void findByName(Statement statement, String name) throws SQLException {
    statement.executeQuery("SELECT id FROM users WHERE name='" + name + "'");
}

static void findByOwner(Statement statement, String owner) throws SQLException {
    statement.executeQuery("SELECT id FROM projects WHERE owner='" + owner + "'");
}
```

Two methods have two sinks and may represent two distinct exploitation paths. If both were copied from the same flawed template/helper, the root cause may be a copied unsafe query design. Depending on goals, the team may:

- Keep two findings to track each sink/path.
- Merge into one parent issue while linking both locations.
- Create one action item to fix the helper/template and verify both call sites.

**Deduplication must not discard location or path evidence.** When fixing a root cause, verify all related sinks were addressed; closing a grouped issue does not automatically make all child findings safe.

### 4.2. Do Not Group by Message or Rule ID Alone

Two findings under the same `SQL_INJECTION` rule may reside in different methods, have different sources, and require different fixes. Grouping solely by identical message discards information. Fingerprints should consider rule ID, sink/call site, root cause/path, source revision, and stable code identity; line numbers alone easily shift when files are formatted.

### 4.3. Keep Links Across Layers

Each issue should retain references to raw finding IDs, normalized fingerprints, root causes, and action items. When an analyzer changes fingerprints after an upgrade, old issues can be linked to new findings without erasing history.

## 5. Triage Status Taxonomy

A good triage status must state clearly **what is known and what remains unknown**. Using a single "accepted" label for all alerts you do not want to fix mixes false positives with true positives accepted due to cost or risk.

| Status | Meaning | Counts as Real Bug? | Enters Backlog? |
| --- | --- | --- | --- |
| `CONFIRMED` | Evidence of property violation under scope/assumptions. | Yes | Yes, unless fixed and verified. |
| `FALSE_POSITIVE` | Rule concluded wrongly per defined property/oracle. | No | No, yet record reason/model gap. |
| `DUPLICATE` | Same root cause/issue already recorded. | Follows parent issue | Linked; do not create duplicate action item. |
| `OUT_OF_SCOPE` | Outside defined scope/ownership. | Possibly or undetermined | Tracked separately, not silently deleted. |
| `UNKNOWN` | Insufficient evidence to confirm or refute. | Undetermined | Investigation queue. |
| `INCOMPLETE` | Analyzer did not finish or lacked required inputs. | Undetermined | Track coverage/scan gap. |
| `ACCEPTED_RISK` | Real issue intentionally accepted, with approver and expiry. | Yes | Yes, in risk register/backlog. |
| `FIXED_PENDING_VERIFY` | Fixed per code review, pending scan/test confirmation. | Pending fix state | Yes until verified. |
| `RESOLVED` | Fixed and verified per closing criteria. | Previously existed | Retained in history, no longer active backlog. |

### 5.1. CONFIRMED Does Not Mean Critical

`CONFIRMED` means the finding is accurate per the rule. Severity may be Critical, High, Medium, Low, or Informational. Do not inflate severity just because a finding is a true positive; nor lower severity to make baselining easier.

### 5.2. FALSE_POSITIVE Requires Reviewable Rationale

A finding should only be marked false positive when evidence exists such as:

- The path condition is infeasible under a verified model.
- The value cannot originate from an untrusted source across in-scope entry points.
- An API/symbol was misidentified due to missing or wrong classpath.
- A sanitizer/validator genuinely satisfies the context-appropriate contract.
- The target method or framework callback cannot be invoked in the defined deployment.

"Haven't seen bad input," "ran a few tests without error," or "this code is old" are not sufficient evidence to mark FP.

### 5.3. ACCEPTED_RISK Preserves Technical Truth

If a SQL injection is verified yet the team cannot fix it immediately due to a vendor dependency or major migration, the right status is `ACCEPTED_RISK` (or equivalent exception), not `FALSE_POSITIVE`. Record approver, rationale, mitigation, expiration date, and reopening conditions.

### 5.4. UNKNOWN and INCOMPLETE Must Not Count as Clean

Unknown means a specific finding cannot yet be concluded. Incomplete means part of the analysis work failed to finish. Both must remain visible separately from negative/false positive results. Turning them into "no issue" causes backlogs and metrics to underestimate risk.

## 6. Verifying Findings Using Java Semantics, Not Just the Reported Line

An alert becomes a confirmed issue only when the triager understands **what the rule is claiming**, the relevant code path, and the analyzer's assumptions. Read source/bytecode context, callers/callees, exception flow, framework models, and deployment configs whenever they affect the conclusion.

### 6.1. Checking Null Dereference with CFG and Nullness

For example, the analyzer flags `value.length()`:

```java
static int lengthOrZero(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

If the guard and dereference are in the same method, the local variable/parameter is unmodified along the post-guard path, and no side effect alters relevant state, an NPE warning on the return line may be a **false positive**. Still, verify the exact location, alias/field effects, and rule semantics.

Another case:

```java
static int lengthAfterLog(String value) {
    if (value == null) {
        logMissing();
    }
    return value.length();
}
```

Here the null branch still reaches the dereference. The finding may be **confirmed**. Having a null-check statement in a method does not prove every path is guarded; inspect the CFG and data state at the sink.

### 6.2. Checking Interprocedural Contracts

```java
static String findLabel(String key) {
    if (key == null) return null;
    return key.trim();
}

static int displayLength(String key) {
    return findLabel(key).length();
}
```

If the analyzer flags `displayLength`, read the summary/body of `findLabel`. The return can be null; the finding cannot be marked FP just because the caller contains no `null` literal. Consider inputs from all entry points and actual method targets.

If a public method is invoked by plugins or framework callbacks, a call graph containing only internal callers may be insufficient. Record unknown targets and deployment assumptions before concluding.

### 6.3. Checking SQL Taint by Source, Sink, and Context

```java
static void search(Statement statement, String name) throws SQLException {
    String sql = "SELECT id FROM users WHERE name='" + name + "'";
    statement.executeQuery(sql);
}
```

A SQL injection finding needs verification of:

1. Does `name` genuinely originate from untrusted input per the source model?
2. Does the value enter SQL text or query structure?
3. Is there parameter binding or context-appropriate validation?
4. Is the sink a real SQL execution API, directly or via a wrapper?
5. Is that path reachable in the deployment/scope?

A variable named `name` is not automatically a source. A method named `sanitize` is not automatically a sanitizer. A call to `execute` is not automatically a SQL sink. Use symbol resolution, taint paths, and library models.

### 6.4. Parameterization Must Be Verified on the Exact Statement

```java
static void safeSearch(Connection connection, String name) throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);
        statement.executeQuery();
    }
}
```

If the analyzer flags SQL injection, verify the query template has placeholders, user input enters the parameter setter, and the setter belongs to **the exact same statement object** being executed. Seeing `setString` on a different statement, or string-concatenating SQL structure prior to `prepareStatement`, does not allow concluding safety.

For dynamic table/column/order clauses, placeholders usually cannot replace identifiers. Such structural values require allowlist mapping; calling `PreparedStatement` does not automatically protect every part of a query.

### 6.5. Resource Leaks: Tracking Lifecycle and Ownership

```java
static void read(Path path) throws IOException {
    InputStream input = Files.newInputStream(path);
    process(input);
}
```

Resource leak findings require determining who owns the stream, whether `process` closes or takes ownership of it, and what happens when exceptions occur. A `close()` in another method does not prove this resource is closed; conversely, a caller may validly transfer ownership to a callee per contract.

Check both normal and exceptional paths, `try-with-resources`, wrapper streams, callbacks, and transfer-of-ownership. If the library contract is unclear, keep `UNKNOWN` rather than arbitrarily marking FP.

### 6.6. Deprecated or Forbidden API Rules Have Different Oracles

A warning about calling a deprecated API is typically verified by symbol/owner/signature and policy version. It can be valid even when the call path is unreachable; policy may forbid the presence of the API. Do not apply path-feasibility criteria from vulnerability rules to a policy rule unless the contract demands it.

## 7. Gathering Evidence and Recording Triage Decisions

A good decision should be readable by someone else months later without remembering the original meeting. Every finding/issue needs **evidence and rationale** attached to its status.

### 7.1. Evidence Checklist for a Finding

- Rule ID, rule version, analyzer version, and original severity.
- File/class/method, source location, and sink location if applicable.
- Commit SHA and sufficient code snippet for context.
- Call path or CFG path, path conditions, and exception behavior.
- Source/sink/sanitizer/library models used.
- Relevant classpath, JDK, framework profile, and entry points.
- Finding fingerprint, raw report reference, and duplicate/root-cause links.
- Rationale for TP, FP, unknown, or out-of-scope conclusion.
- Triager, second reviewer, and decision timestamp.

### 7.2. Decision Record Template

```yaml
finding_review:
  finding_id: "SAST-2026-00421"
  rule_id: "JAVA_SQL_TAINT"
  source_revision: "commit-sha"
  status: "CONFIRMED"
  severity: "HIGH"
  evidence:
    source: "SearchController.handle.name"
    sink: "SearchRepository.query.executeQuery"
    path: "controller -> service -> repository"
    sanitizer: "none applicable"
  rationale: "Untrusted value is concatenated into SQL text."
  owner: "search-service"
  action: "Use parameter binding for values and allowlist identifiers."
  reviewer: "security-reviewer"
  reviewed_at: "2026-12-14"
```

This is an **illustrative schema example**, not a mandatory scanner format. The IDs, owners, and revisions in the example are sample values. Real management systems should use appropriate identifiers, fields, and workflows.

### 7.3. Distinguishing Evidence from Rationale

Evidence is checkable data: call paths, code, resolved symbols, annotations, runtime profiles, library contracts. Rationale explains why that evidence leads to the decision. Writing only "reviewed by team" or "looks safe" is insufficient for re-verification.

### 7.4. FP Decisions Should Point Out Needed Model Fixes

If many false positives stem from the same unmodeled sanitizer/framework callback, record a **model gap**. The team can improve the source/sink/summary model and re-run; avoid creating scattered line-level suppressions when the common cause lies in the model.

If a finding is an FP only under a specific deployment config, record the profile/entry point explicitly. When deployment changes, the exception must be revisited.

## 8. Prioritizing the Backlog: Risk First, Alert Age Second

After triage, the backlog may still be large. Do not sort solely by count, creation date, or analyzer-assigned severity. Combine **impact, exploitability, exposure, evidence confidence, ownership, and fix cost**.

### 8.1. Prioritization Factors

| Factor | Question |
| --- | --- |
| Impact | If triggered, how severely are data, availability, or integrity affected? |
| Exploitability | Is there attacker-controlled input? Are special privileges/conditions required? |
| Exposure | Is the endpoint/service reachable from the network or users? |
| Confidence | Does the finding have clear path/source/sink evidence or unknowns? |
| Scope | Is it in production artifacts and active entry points? |
| Blast radius | How many callers/modules does a shared helper affect? |
| Fix cost | Small edit, major migration, or vendor coordination? |
| Compensating controls | Are verified guards, WAFs, isolation, or monitoring present? |

### 8.2. Example Handling Matrix

| Tier | Example | Action |
| --- | --- | --- |
| **P0 / urgent** | Confirmed SQL injection on a public endpoint, sensitive data. | Escalate, mitigate/fix immediately per incident policy. |
| **P1 / high** | NPE or resource leak causing crashes in critical flows. | Assign owner, short deadline, and verify. |
| **P2 / planned** | Confirmed deprecated API or maintainability issue, low impact. | Schedule in sprint/refactoring plan. |
| **P3 / hygiene** | Style/complexity finding with long-term value. | Group by module/root cause, handle as capacity allows. |
| **Investigation** | Unknown target, missing sanitizer model, or incomplete scan. | Gather evidence/models; do not treat as accepted. |

Tiers P0–P3 are examples only; the organization must map them to its own severity and response policy. Do not use priority to override technical true/false status.

### 8.3. Prioritizing by Blast Radius

A bug in a shared helper may affect 40 modules; fixing the helper can eliminate many findings. Yet you must verify all call sites and compatibility before closing child issues. An issue on an especially exposed endpoint may deserve higher priority than a widespread root cause unreachable in deployment.

### 8.4. Do Not Use Finding Age as a Proxy for Risk

An 8-year-old finding can still be dangerous if the code is still called. A brand-new finding might be a false positive from a rule/model change. Age helps manage backlogs and deadlines, yet **does not prove risk level or correctness**.

## 9. Establishing a Reproducible Reviewed Baseline

A baseline is a snapshot of findings and triage decisions at a defined revision/configuration. A baseline may contain multiple statuses: confirmed backlog, accepted risks, explained false positives, linked duplicates, and unknowns under investigation. **Do not store only a list of fingerprints and treat every item as the same kind.**

### 9.1. Baselines Require Provenance

Each snapshot should record:

- Commit/revision and branch.
- Analyzer/rule/model versions.
- JDK, build profile, dependency graph, and scan scope.
- Run timestamp, completion status, and skipped files/modules.
- Raw report checksum or immutable reference.
- Normalization/dedup policy version.
- Reviewers and triage states at snapshot time.

When a decision needs to be reconstructed, the team can trace which code/config produced the finding and why it was accepted.

### 9.2. A Baseline Is Not a Suppression List

A suppression typically instructs a rule to ignore a finding via configuration or annotation. A baseline is typically used to **compare the current state against a known state** and separate old debt from new findings. Both mechanisms can coexist, yet serve different purposes:

| Mechanism | Purpose | Risk If Misused |
| --- | --- | --- |
| Baseline snapshot | Record findings at a specific revision. | Treated as "all old findings are safe." |
| Suppression/waiver | Exclude or downgrade alerts via reasoned exception. | Ownerless/unexpiring suppressions hide real bugs. |
| Ignore/exclusion | Omit part of scope from analysis per policy. | Modules/files drop out of coverage unnoticed. |
| Accepted risk | Intentionally accept a real issue. | Turns risk acceptance into false positive. |

### 9.3. Snapshots Must Store Per-Finding Status

A baseline might contain records like:

```text
Finding ID: F-104
Fingerprint: rule + sink + stable method identity
Triage: CONFIRMED
Risk: HIGH
Owner: payments-team
Disposition: ACTIVE_BACKLOG
Due: 2027-01-31

Finding ID: F-105
Fingerprint: rule + source + sink
Triage: ACCEPTED_RISK
Approver: service-owner
Mitigation: restricted network path
Expires: 2027-03-31

Finding ID: F-106
Triage: FALSE_POSITIVE
Evidence: sanitizer contract for deployed library version
Review: security-review
```

This illustrates **what content to manage**, not a standard schema. Different systems may use an issue tracker, database, SARIF baseline, or manifest file.

### 9.4. Do Not Put Unreviewed Findings into the Reviewed Set

If the team only had time to triage 200 out of 2,000 findings, the snapshot should distinguish:

- 200 findings reviewed with dispositions.
- 1,800 unreviewed or pending-investigation findings.
- Incomplete/unknown scan parts.

Do not baseline all 2,000 findings as "legacy debt accepted." Doing so turns **unseen** into **decided** and makes unfinished work vanish from the backlog.

### 9.5. Baselines Can Span Multiple Scopes

A monorepo may need baselines per module or per deployment profile. If module A and module B have different JDKs, entry points, or library models, record scopes separately. When aggregating across the repository, avoid double-counting merged issues or overlooking modules where scans were skipped.

## 10. Managing Accepted Risks and Time-Bounded Exceptions

Legacy projects have real findings that cannot be fixed right away: changes may break compatibility, require database migrations, depend on vendors, or demand major releases. Deferral can be reasonable if **accepted under control**.

### 10.1. Required Fields of a Risk Acceptance

| Field | Meaning |
| --- | --- |
| Finding/issue | ID and specific evidence. |
| Risk statement | Asset, threat, impact path, and consequence. |
| Reason | Why it cannot be fixed immediately. |
| Mitigation | Temporary risk-reduction measure, if any. |
| Owner | Person accountable for tracking. |
| Approver | Role authorized to accept risk. |
| Expiry/review date | Expiration date or mandatory re-evaluation date. |
| Exit condition | Condition for closing the exception and fixing permanently. |

### 10.2. Mitigation Does Not Eliminate a Finding

For instance, a verified SQL injection endpoint cannot be fixed immediately by the team and is temporarily accessible only via an internal network. Network restriction may reduce exposure, yet does not make input data safe. The finding remains a true positive; mitigation is recorded as a temporary control and must be verified independently.

### 10.3. Exceptions Must Expire or Be Renewed with Review

An exception without an expiry becomes a permanent suppression. Upon expiration:

- If fixed and verified by scan/tests, transition to `RESOLVED`.
- If still unfixed, the owner must update the risk statement/mitigation and request renewal per policy.
- If deployment/exposure changes, re-evaluate immediately rather than waiting for expiry.
- If the approver/owner leaves the team, transfer ownership.

### 10.4. Do Not Create Exceptions for Every Finding Just to Turn CI Green

Exceptions should apply only to triaged issues with concrete justification. `UNKNOWN` or `INCOMPLETE` findings need investigation; they do not qualify for accepted risk. If a gate must be temporarily bypassed due to a scanner outage, that is a **scan-process exception** requiring a separate incident/operational record, not relabeling findings.

## 11. Backlog: Turning Debt into a Completable Plan

A reviewed backlog is a list of classified issues with next actions. A good backlog gives the team visibility into **risk, owners, deadlines, and progress**, rather than just an alert total.

### 11.1. Recommended Backlog Fields

| Field | Example |
| --- | --- |
| Issue ID | `SEC-421` |
| Rule/category | SQL injection / taint |
| Triage status | `CONFIRMED` |
| Severity/risk | High / public endpoint |
| Root cause | Helper building SQL via concatenation |
| Affected locations | Repository methods and callers |
| Owner/team | Search service |
| Action | Parameter binding, allowlist identifiers |
| Priority | `P1` |
| Target date | Specific sprint/release |
| Exception | ID and expiry if accepted risk |
| Verification | Scan revision, test, or review evidence |

### 11.2. Partitioning the Backlog by Actual Work

- **Quick fixes:** clear issues, localized edits, low regression risk.
- **Root-cause fixes:** shared helpers, libraries, or patterns affecting multiple modules.
- **Migration work:** requires API/schema/architecture changes.
- **Investigation:** unknowns, unresolved models, missing runtime/deployment context.
- **Accepted risks:** real issues with approver, mitigation, and expiry.
- **False-positive/model improvements:** updating analyzer models/rules to cut recurring false alerts.

Do not mix code-fix tasks and scanner-model improvement tasks into one issue; their owners and verification methods differ.

### 11.3. Estimating Volume by Root Cause

Counting raw findings can overstate fix effort when many findings share one root cause. Conversely, counting only root causes can understate the number of sinks needing verification after a fix. Track both numbers:

- **Finding count:** number of locations/paths requiring verification.
- **Action count:** number of independent changes to implement.

Estimate effort by action item, yet do not close related findings until affected call sites/sinks are confirmed.

### 11.4. Realistic Backlog Reduction Commitments

Set goals by **risk and action**: resolve Critical/High first, cut overdue confirmed findings, close accepted risks on expiry, and shrink unknowns by adding models. A goal to "reduce warnings by 30%" can be gamed by disabling rules or broad grouping; it does not prove risk dropped.

### 11.5. Do Not Let the Backlog Become an Unowned Dump

Every active issue must have an owner or accountable queue, a next action, and a review date. If a team/module dissolves, transfer ownership per service ownership; never leave issues sitting in a baseline with no one able to act.

## 12. Integrating the Baseline into CI Without Masking New Bugs

Once a reviewed baseline exists, CI can separate **pre-existing findings** from **new or changed findings**. Comparisons, however, must account for fingerprints, root causes, severity, scope, and analyzer versions.

### 12.1. Comparing Three Change Groups

| Group | Interpretation | Action |
| --- | --- | --- |
| Existing unchanged | Old finding persists with unchanged status. | Maintain backlog/owner/deadline. |
| New finding | New finding per baseline comparison. | Triage and gate per policy. |
| Changed/resurfaced | Old finding shifted location/path/rule version or reappeared after a scan gap. | Re-match identity; review without automatically assuming new or old. |

A finding may reappear because a source file shifted lines, a rule pack upgraded, or the scanner switched from source analysis to bytecode analysis. Use stable identities and provenance to decide.

### 12.2. New-Code Gates Do Not Replace Full-Scope Review

CI may fail only on severe new findings to avoid blocking every pull request on legacy debt. Yet if the gate filters only **changed lines**, a change in a callee can introduce a bug at an unchanged caller/sink and remain invisible. Policy must state whether the gate uses:

- Diff-only detection/reporting.
- Full-scope analysis with diff-based reporting.
- Incremental recomputation with dependency invalidation.
- Scheduled/release full scans.

Do not call all four "scanning changed code" as if they offered identical guarantees.

### 12.3. Inspect Raw Findings Before Baseline Filtering

To keep the baseline from hiding new bugs:

1. Save the raw report of the current run.
2. Normalize findings by rule/model version.
3. Match against the baseline by fingerprint and root cause.
4. Generate lists of new, existing, changed, resolved, and unknown.
5. Apply the gate while preserving traces back to raw findings.

If a new finding is grouped under an old issue, inspect the root cause and affected sinks; do not assume "same helper" means no new exposure.

### 12.4. Gates Must Fail or Report Incomplete When the Scanner Fails to Finish

If a required module is skipped, source/sink models fail to load, or security rules do not run, "0 new findings" is worthless. Policy may block merges or require authorized exceptions, yet must surface **scan incomplete** as a distinct status.

### 12.5. Baselines Must Not Auto-Update on Every Report

If every CI run overwrites the baseline with new results, a new finding can immediately turn into "existing" on its first run and escape triage. Baseline updates require review/approval or a controlled workflow; raw reports and decision histories must remain intact.

## 13. Finding Lifecycle After Establishing a Baseline

A baseline is a milestone, not an immutable state. Findings can be fixed, change locations, reappear, shift root causes, or grow more severe as deployment changes.

### 13.1. Controlled State Transitions

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> TRIAGE
    TRIAGE --> CONFIRMED
    TRIAGE --> FALSE_POSITIVE
    TRIAGE --> UNKNOWN
    TRIAGE --> OUT_OF_SCOPE
    CONFIRMED --> ACTIVE_BACKLOG
    ACTIVE_BACKLOG --> ACCEPTED_RISK
    ACTIVE_BACKLOG --> FIXED_PENDING_VERIFY
    ACCEPTED_RISK --> ACTIVE_BACKLOG: expiry or risk change
    FIXED_PENDING_VERIFY --> RESOLVED: scan/test confirms
    FIXED_PENDING_VERIFY --> ACTIVE_BACKLOG: verification fails
    UNKNOWN --> TRIAGE: new evidence
    OUT_OF_SCOPE --> TRIAGE: scope changes
    FALSE_POSITIVE --> TRIAGE: model or deployment changes
```

The diagram shows a sample workflow. Real management systems may use different state names, yet must preserve the principle: **state transitions require rationale and evidence**, not merely a finding disappearing from a report.

### 13.2. A Finding Vanishing from a Report May Not Mean Resolved

There are many causes:

- Code was fixed.
- File/module is no longer in scan scope.
- Rule was disabled or threshold changed.
- Dependencies/models failed to load.
- Finding was hidden by a suppression/baseline filter.
- Fingerprint changed due to refactoring or scanner upgrade.

Transition to `RESOLVED` only after verifying code/behavior per closing criteria, and when the scan/test has sufficient completeness. If a finding vanished because a file was excluded, status must reflect the scope change, not a fix.

### 13.3. Reappearing Findings Need Cause Comparison

An old finding may resurface due to:

- Regression: new code reintroduces the bug.
- Expanded scope: the scanner had not scanned that module initially.
- Improved rule/model: uncovered a previously unknown path.
- Fingerprint migration: same issue yet technical identity changed.
- Deployment change: new targets/callers make a previously unreachable path feasible.

Re-triage by cause. Do not automatically create duplicates or new issues using line-number comparison alone.

### 13.4. Closing an Issue Requires Verifying Child Findings

If one root cause has 6 sink findings, fixing the shared helper may be step one. Next, re-scan all affected callers/sinks, verify no taint paths remain, and confirm regression tests still pass. Close the root cause only once every child finding is addressed or has its own disposition.

## 14. Phased Adoption Strategy

A large legacy codebase does not need its entire backlog solved in a single sprint. You can roll out in phases, yet **must not turn unhandled portions into supposedly safe ones**.

### 14.1. Phase 1 — Inventory and Scanner Verification

- Select a stable commit and build profile.
- Run the analyzer on the intended scope.
- Check parser/build errors, missing dependencies, skipped files, unresolved targets, and rule execution.
- Save raw reports and immutable scan metadata.
- Triage a sample of findings across rules/severities to verify quality.

The goal is knowing how reliable the report is, not closing all alerts immediately.

### 14.2. Phase 2 — Triage High Risks First

- Review Critical/High security findings and source-to-sink paths.
- Verify NPE/resource leaks at critical entry points.
- Assign owners to confirmed issues.
- Create accepted-risk records for real cases approved for deferral.
- Keep unknown/incomplete items in the investigation queue.

Do not triage solely by tool-assigned severity; verify deployment exposure and impact.

### 14.3. Phase 3 — Build the Reviewed Baseline

- Standardize fingerprints and dedup policies.
- Store triage statuses per issue.
- Mark unreviewed items separately.
- Lock the baseline revision and metadata.
- Review accepted risks/exceptions with owners/approvers.

The baseline should reflect **review coverage**: how many findings were reviewed, how many remain unknown, and how many are untriaged.

### 14.4. Phase 4 — Enable Gates for New Findings

Start with rules having:

- Reliable oracles and positive/negative fixtures.
- Diagnostics clear enough for developers to act on.
- Stable scope and models.
- Adequate triage capacity.

You can gate new confirmed High/Critical findings while tracking Medium/Low to improve the backlog. If a rule still produces many FPs or incomplete runs, prioritize fixing the model before using it as a merge blocker.

### 14.5. Phase 5 — Expand Coverage and Reduce Legacy Debt

- Add modules/frameworks/source/sink models.
- Run full scans on a schedule or pre-release.
- Fix shared root causes.
- Periodically review accepted risks and unknowns.
- Evaluate metrics after every rule/analyzer change.

Do not let incremental PR gates become the only check. Scheduled full-scope scans uncover issues outside diffs or along new dependency paths.

### 14.6. An Example 8-Week Rollout

| Week | Activity | Required Output |
| --- | --- | --- |
| 1 | Lock scope, build, JDK, analyzer, and raw scan. | Scan metadata, raw report, completeness review. |
| 2 | Normalize, dedup, and sample triage. | Rubric, fingerprint policy, reviewer calibration. |
| 3 | Review High/Critical security and assign owners. | Confirmed issues and initial risk register. |
| 4 | Review nullness/resource leaks in critical modules. | Prioritized backlog with due dates. |
| 5 | Finalize reviewed baseline and exceptions. | Snapshot with provenance and review coverage. |
| 6 | Enable narrow PR gate for stable rules. | New-finding policy and positive controls. |
| 7 | Add models for common frameworks/helpers. | Reduced recurring unknowns/FPs. |
| 8 | Full rescan, compare, and adjust. | Progress report and next-phase plan. |

This schedule is solely an example for planning. A smaller system may move faster; a multi-module monorepo or systems needing approvals may take longer. Do not meet rollout deadlines by skipping triage or completeness.

## 15. Measuring Baseline Quality and Backlog Progress

Total finding count is a raw metric. To tell whether the process is improving, measure **review coverage, risk backlog, action throughput, and scan completeness**.

### 15.1. Review Coverage

\[
\text{Review Coverage}=
\frac{\text{Findings with a disposition}}
{\text{In-scope findings needing triage}}
\]

For example, there are 1,000 in-scope findings, 650 have status `CONFIRMED`/`FP`/`DUPLICATE`/`OUT_OF_SCOPE`/`ACCEPTED_RISK`, and 350 are unreviewed. Review coverage is 65%. This is not scan coverage; it measures **human triage progress**.

### 15.2. Backlog by Risk and Age

Track:

- Confirmed findings by severity/risk.
- Overdue issues and median age.
- Accepted risks nearing/past expiration.
- Remaining unknown/incomplete items.
- Root causes and action items.
- Findings resolved after verification.

Do not put FPs into the code-fix backlog; however, you can track FPs/model gaps as an analyzer-improvement backlog.

### 15.3. Triage Throughput and Turnaround Time

You can measure:

- Median/percentile time from new to triaged.
- Median time from confirmed to fixed.
- Findings reviewed per week.
- Action items closed by root cause.
- Rate of findings returning after resolution.

The median reduces skew from an unusually hard issue, yet include percentiles or distributions when workloads are heavily skewed.

### 15.4. Classification Quality

Evaluate a sample of completed triages with a second reviewer:

- Rate of confirmed dispositions.
- Rate of FPs flipped to confirmed and vice versa.
- Rate of unknowns resolved after adding models/context.
- Rate of duplicate groupings split due to incorrect merging.
- Rate of accepted risks lacking owners/expiry.

If reviewer disagreement is high, the problem may lie in the rubric or diagnostics rather than just the analyzer.

### 15.5. Scan Completeness Is a Separate Metric

Record counts of skipped modules/files/rules, unresolved targets, parser errors, timeouts, truncated paths, and stale caches. A baseline with high review coverage yet low scan completeness still fails to represent the codebase adequately.

### 15.6. Do Not Reward Shrinking Alert Counts by Shrinking Scope

A dashboard showing a 40% drop in findings may stem from:

- Fixing real bugs.
- Properly deduplicating items.
- Improving sanitizer/source models to cut FPs.
- Disabling rules or excluding modules.
- Scanner failures failing to detect issues.

Decompose changes into **resolved, new, reclassified FP, duplicate, scope removed, and incomplete**. Only by understanding the cause can you conclude risk dropped.

## 16. End-to-End Example: From Raw Report to Accountable Backlog

A legacy Java application has three modules: `web`, `service`, and `persistence`. The first scan runs on commit `a1b2c3`, JDK 17, Maven profile `production`, resolved classpath, and a security/nullness/resource rule pack. The raw report has 240 findings.

### 16.1. Check Completeness First

| Scan Result | Count |
| --- | ---: |
| Modules in scope | 3/3 |
| Source files parsed | 1,180 |
| Skipped files | 4 (2 generated, 2 unsupported syntax) |
| Unresolved call targets | 7 |
| Rule execution | 38/40 rules |
| Analyzer status | PARTIAL |

Do not declare a complete baseline because of skipped files, unresolved targets, and two unrun rules. The team creates tasks to resolve parser/model gaps and keeps the snapshot status as `PARTIAL`.

### 16.2. Normalize and Classify the 240 Findings

After normalization, the team groups findings by fingerprint and root cause. Example current triage breakdown:

| Disposition | Findings | Notes |
| --- | ---: | --- |
| `CONFIRMED` | 42 | Evidence of property violation exists. |
| `FALSE_POSITIVE` | 58 | Rationale/model evidence recorded. |
| `DUPLICATE` | 36 | Linked to documented root cause. |
| `OUT_OF_SCOPE` | 18 | Vendor/test artifact per scope policy. |
| `UNKNOWN` | 24 | Needs runtime/config/caller context. |
| `INCOMPLETE` | 12 | Insufficient path/model/parser/budget. |
| Unreviewed | 50 | No disposition yet. |
| **Total** | **240** | Findings retain raw references. |

These numbers are **illustrative examples**. `DUPLICATE` is kept as linked child findings; `OUT_OF_SCOPE` does not mean safe; `UNKNOWN` and `INCOMPLETE` are not treated as negatives.

### 16.3. Turn Confirmed Findings into Issues/Actions

Among the 42 confirmed findings:

- 12 SQL injection paths belong to 3 root causes in `persistence`.
- 15 null dereference findings span 9 methods.
- 8 resource lifecycle findings belong to 4 action items.
- 7 API/policy findings span 5 modules or entry points.

The team may create fewer than 42 action items because multiple findings share root causes, yet must still link and verify each location/path after fixing.

### 16.4. Prioritize and Assign Owners

| Action Item | Priority | Owner | Action |
| --- | --- | --- | --- |
| SQL helper concatenating input into query | P0 | persistence team | Parameterize values, allowlist identifiers, re-scan callers. |
| Nullness in search endpoint | P1 | web team | Verify request contract, add guard and tests. |
| Resource transfer in export job | P1 | service team | Finalize ownership, use try-with-resources or close contract. |
| Deprecated API in adapter | P2 | integration team | Plan migration. |

Two of the unknown findings require a runtime profile from operations; the incomplete findings await scanner/model fixes. They must not be put into the baseline as accepted risk merely to finish triage.

### 16.5. Establish Baseline and Gate

The team saves snapshot `a1b2c3` with `PARTIAL` status, 42 confirmed, 58 FPs with rationale, 36 duplicate links, 18 out-of-scope, 24 unknown, 12 incomplete, and 50 unreviewed. After restoring the two rules and closing parser/model gaps, the team re-runs on the same revision to produce a more complete snapshot.

When CI begins:

- Gate new confirmed High/Critical findings for rules with positive controls.
- Keep full raw reports and compare against the baseline.
- Do not gate by changed lines if doing so hides unchanged callers/sinks.
- Surface incomplete scans separately with an exception workflow.
- Re-review accepted risks upon expiry.

This example shows a good baseline is **a set of decisions with provenance and visible unknowns**, rather than the number 240 converted into "legacy issues accepted."

## 17. Common Mistakes When Adopting Static Analysis in Legacy Projects

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Import all findings and baseline immediately | Unreviewed issues become treated as accepted legacy debt. | Separate reviewed, unreviewed, unknown, and incomplete. |
| Mark every hard-to-fix alert as FP | Real risks vanish from the backlog. | Use accepted risk with approver/expiry. |
| Suppress by line number | Refactors shift suppressions or hide new code. | Use fingerprints/annotations with reason, owner, and expiry. |
| Group by rule ID/message | Distinct root causes and sinks are lost. | Dedup by evidence, root cause, and keep child locations. |
| Look only at tool-assigned severity | Exposure/impact may be misprioritized. | Verify deployment and risk context. |
| Treat vanishing findings as fixed | Files may be excluded or rules disabled. | Verify scope, rule execution, and raw reports. |
| Use diff-only as sole security coverage | Bugs in unchanged callers/sinks may go unseen. | Impact-aware scans and periodic/release full scans. |
| Treat 0 findings as pass | Scanner may be failed/partial or rules unrun. | Gate on completeness and positive controls. |
| Auto-update baseline on every CI run | New findings become existing before triage. | Require approval and audit trail for baseline updates. |
| No owner/deadline | Backlog turns into an unowned list. | Every active issue gets a next action and review date. |

### 17.1. Do Not Use a Baseline to Shirk Legacy Debt Remediation

A baseline avoids blocking every change over pre-existing debt, yet does not make debt disappear. You need a plan to reduce confirmed debt, track accepted risks, and review unknowns. Gating only new findings while never revisiting the backlog can leave severe vulnerabilities in place for years.

### 17.2. Do Not Let Suppressions Mask a Common Model Gap

If hundreds of findings are FPs due to an unmodeled framework callback or sanitizer, adding per-finding suppressions creates maintenance burden and risk of misses when code changes. Fix the model/rule at the root, re-run fixtures, and revisit the baseline.

### 17.3. Do Not Batch-Fix Just to Cut Counts

A mass refactor can alter behavior or introduce regressions. Pick a group of root causes, add regression tests, fix under control, re-scan, and verify all sink/call sites. Reduced finding count is only a signal; **evidence that the issue was resolved** is the closing criterion.

## 18. Self-Check Exercises: Triaging Findings and Baselining

For each scenario, determine the **triage status**, **remaining evidence needed**, **whether it enters the backlog**, and the **next action**. Never force an under-informed finding into FP or accepted risk.

### Exercise 1 — First Scan Has Many Findings

A Java project has 600 findings. Nobody has reviewed them yet; the scanner reports complete. Should all 600 findings be saved into a reviewed baseline? Which statuses must be distinguished?

### Exercise 2 — Valid Null Guard

```java
static int length(String value) {
    if (value == null) return 0;
    return value.length();
}
```

The analyzer reports an NPE on the return line. If scope is solely this method and there are no relevant heap/alias effects, how can it be classified? What evidence should be recorded?

### Exercise 3 — Insufficient Null Guard

```java
static int length(String value) {
    if (value == null) {
        logMissing();
    }
    return value.length();
}
```

What status can the finding take? Why is seeing a null branch insufficient to mark FP?

### Exercise 4 — Verified SQL Injection Deferred for Fix

HTTP input is concatenated into SQL text and reaches a JDBC sink. The team cannot fix it before the release due to a major migration. Should it be marked false positive to bypass the gate? What record is required?

### Exercise 5 — Helper with Many Callers

An unsafe SQL-building helper is called from 12 repository methods. The analyzer generates 12 findings. Should they be merged into one issue? Which links must be preserved?

### Exercise 6 — Two Findings Under the Same Rule Yet Different Root Causes

Two `SQL_INJECTION` warnings share the same message, yet one is in the `billing` module and one in `reporting`; sources and fixes differ. Should they be deduplicated by rule ID/message alone? Why?

### Exercise 7 — Unresolved Reflection

A source-to-sink finding passes through `Method.invoke`, yet the target class is loaded from a plugin outside the classpath. Can it be marked FP because no sink appears in the current code? Appropriate status?

### Exercise 8 — Parser Skips Generated Sources

The scan reports 0 findings yet 40 generated mapper files were skipped. Can a clean baseline be created? What must be done first?

### Exercise 9 — Deprecated Method in an Unreachable Branch

Policy forbids all calls to deprecated APIs in source, regardless of reachability. The analyzer reports a call inside an `if (false)` branch. Can the finding be true per policy? Is a CFG required?

### Exercise 10 — Resource Transferred Ownership

The caller opens a stream and passes it to a callee; the callee's contract states it closes the stream along all exit paths. The analyzer inspects only the caller and reports a leak. What must be verified before marking FP?

### Exercise 11 — Finding Vanishes After Excluding a Module

Following a pipeline change, the `persistence` module is excluded from scanning. A SQL injection finding in that module disappears from the report. Can it be transitioned to `RESOLVED`? Why?

### Exercise 12 — Unexpiring Exception

A confirmed SQL injection was accepted as a risk 18 months ago, with no expiry and an approver who has left the company. How should the baseline/backlog handle it?

### Exercise 13 — Duplicates and Action Items

Five findings across five sinks are all produced by one helper. The team fixes the helper. Can the grouped issue be closed immediately? What needs checking?

### Exercise 14 — Scanner Fails to Run Security Rules

CI reports 0 new findings, yet the scanner did not run SQL taint rules due to a missing model. Can the gate pass? What status should be recorded?

### Exercise 15 — Automatic Baseline Update

The pipeline automatically overwrites the baseline after every PR. A new finding appears in the first PR; from the next PR onward it is treated as existing and never reviewed. What is wrong? How should the process be fixed?

### Exercise 16 — New Finding in an Unchanged Caller

A change in a callee alters its return from `NonNull` to `MaybeNull`. The caller is unchanged and contains a dereference. The gate displays only changed lines. What is the risk and what strategy is needed?

### Exercise 17 — Triage Coverage

There are 800 in-scope findings; 500 have dispositions with rationale, 100 are unknown, 50 are incomplete, and 150 are unreviewed. Calculate review coverage if only completed dispositions count.

### Exercise 18 — True Finding Outside Ownership

A confirmed SQL injection lies in a vendor library packaged into the application. The team does not edit vendor source. Should it be marked false positive? Where should it be tracked?

### Exercise 19 — Drop in Warning Count

After one month, findings drop by 35%. The scanner also excluded one module and disabled two rules. Can you conclude risk dropped by 35%? How should the data be decomposed?

### Exercise 20 — Designing the Initial Baseline

Propose a minimal checklist to build a reviewed baseline for a Java monorepo with multiple JDKs, Maven/Gradle modules, generated code, framework callbacks, and runtime plugins. State how unknowns are preserved.

<details>
<summary>Answers and Explanations</summary>

1. No. You can store a raw snapshot, yet it is not a **reviewed baseline**. You must separate confirmed, false positive, duplicate, out-of-scope, unknown, incomplete, and unreviewed; each entry needs a disposition or a triage queue.
2. Can be **FALSE_POSITIVE** for NPE at the dereference within the assumed scope. Record the CFG path: the null branch returns early, the branch reaching dereference has `value != null`; save method, revision, analyzer/rule version, and assumptions.
3. **CONFIRMED** if the parameter can be null under entry assumptions. CFG shows the null branch continues to the dereference; requires a path/input witness or summary evidence.
4. No. This is **CONFIRMED + ACCEPTED_RISK** if approved by an approver. Requires risk statement, deferral reason, mitigation, owner, approver, expiry/review date, and exit condition.
5. You can create one root-cause issue to manage fixing the helper, yet must retain all 12 child findings/locations, callers, sink paths, and per-path verification status after fixing.
6. No. Rule ID/message is an insufficient fingerprint. Consider source, sink, root cause, module, and fix; keep separate if causes/actions differ.
7. No. Mark **UNKNOWN** or incomplete per scan status, note the unresolved plugin target, and request runtime artifacts/configs/models. Never treat an unknown target as a no-op.
8. No. The snapshot must be **PARTIAL/INCOMPLETE**. Supply generated artifacts or configure the parser, verify the build phase, and re-run; preserve the original raw report.
9. Yes. The property is a policy forbidding the presence of the API, not a reachable vulnerability. AST/symbol resolution can suffice; CFG is not required unless policy specifies a reachability condition.
10. Read the callee's ownership contract/version, verify the actual implementation closes the stream on normal and exceptional paths, check target sets/deployment, and confirm ownership transfer is valid. If evidence is insufficient, leave `UNKNOWN`.
11. No. The finding vanished due to scope exclusion, not a code fix. Record disposition per scope change and flag changed scan coverage; re-run when the module returns to scope.
12. Re-review immediately. Do not auto-convert to FP. Verify current finding/risk/exposure, assign a new owner/approver, mitigation, and expiry; renew with review or move back to active backlog for fixing.
13. Not yet. Re-scan/re-test all callers/sinks, verify no taint paths remain, check regression tests and compatibility; close the root cause only once every child finding has a valid disposition.
14. Must not count as a security pass. Status is **INCOMPLETE/rule coverage failure**; add the model or record a scan-process exception per policy without producing a clean conclusion.
15. Wrong because the baseline is updated before findings are triaged/approved. Separate raw reports from the baseline, require review/approval, keep history, and promote snapshots only after dispositions are assigned.
16. Risks missing bugs in unchanged callers. Requires interprocedural impact analysis/incremental invalidation or full-scope scans; do not filter solely on changed lines.
17. Review coverage = 500/800 = **62.5%**. Unknown/incomplete/unreviewed items are excluded from the numerator; report the 100 unknown, 50 incomplete, and 150 pending separately so inconclusive items are not masked.
18. No. It remains **CONFIRMED**, while `OUT_OF_SCOPE`/ownership exception may describe fix responsibility. Track in the risk register/vendor issue and assess mitigation/version upgrades; do not mark FP.
19. No. Break down resolved, new, reclassified FP, duplicate, excluded module, disabled rules, and incomplete. Only reductions from fixes or evidence-backed model corrections support concluding reduced risk.
20. Lock revision/JDK/build profiles/module graph; identify source/bytecode/generated artifacts and entry points; record analyzer/rule/model versions; check parser, unresolved reflection/plugins, rule execution, and budgets; store raw reports; normalize/dedup; triage per rubric; separate confirmed/FP/duplicate/out-of-scope/unknown/incomplete/unreviewed; assign owners/risks/deadlines; baseline with provenance and review approval; CI preserves raw findings, periodic full-scope reviews, and gates that do not hide non-diff bugs.

</details>

## 19. Summary: A Baseline Is an Evidence-Backed Decision, Not a Parking Lot for Alerts

Adopting static analysis in a legacy Java project must start with a **reproducible scan checked for completeness**. Raw findings must be normalized, preserve provenance, distinguish findings from issues/root causes/action items, and be triaged using evidence from Java source/bytecode, CFGs, nullness, taint, exception flow, resource ownership, and framework models.

`CONFIRMED`, `FALSE_POSITIVE`, `DUPLICATE`, `OUT_OF_SCOPE`, `UNKNOWN`, `INCOMPLETE`, `ACCEPTED_RISK`, and `RESOLVED` express distinct decisions. Specifically, a real issue with accepted risk remains a real issue; unknown/incomplete are not clean; and a finding vanishing from a report does not by itself prove a fix.

A reviewed baseline requires revision, tool/rule/model versions, scope, raw report references, dispositions, evidence, owners, and review history. The backlog requires root causes, action items, priorities, deadlines, mitigations, and verification. CI can distinguish old debt from new findings, yet must preserve raw findings, avoid auto-promoting baselines, and never rely on diff-only gates as system-wide assurance.

Finally, measure progress through **review coverage, confirmed risk backlog, accepted-risk expiry, action throughput, and scan completeness**. A drop in raw warning count is not enough; only when the team knows what was fixed, what was ruled out with evidence, what remains unknown, and who is accountable will the baseline help a legacy project improve quality sustainably.
