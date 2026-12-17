# Building Tailored Reports for Development, Security, and Management Teams

## 1. Why Can't a Single Security Report Serve Every Audience?

A DevSecOps pipeline running **Semgrep**, **CodeQL**, and **OWASP ZAP** can generate hundreds of alerts, varying scan statuses, and numerous pieces of evidence about test coverage. However, three types of readers typically ask very different questions:

- **Developer:** “Which issues are in the code I own, how do I reproduce them, where do I fix them, and what tests prove they are fixed?”
- **AppSec/Security:** “Which risks are real, which systems have not been adequately tested, and what are the trends across detection, verification, and remediation?”
- **Engineering/Product/Business Management:** “How is material risk changing, are remediation deadlines being met, and what resource allocation or exception approvals are needed?”

Sending the same SARIF file or raw list of ZAP alerts to all three groups usually leads to two poor outcomes. Developers must sift through irrelevant data just to find their action items, while management sees a chart saying “High alerts dropped by 40%” without knowing whether that happened **because bugs were fixed, a ruleset changed, a module was skipped, or ZAP lost its authenticated session**.

This lesson, **“Building Tailored Reports for Development, Security, and Management Teams,”** belongs to the **Effectiveness Metrics** chapter of the `DEVSECOPS_SAST_DAST` module. Aligned with the module objectives, learners need to distinguish SAST from DAST, verify vulnerabilities using Semgrep/CodeQL/ZAP, and integrate checks into CI/CD. The content focuses on designing **actionable, evidence-backed reports**, not merely creating pretty charts.

### Learning Outcomes

After completing this lesson, you will be able to:

1. Design **a unified data model** for scan runs, findings, triage, remediation, and coverage.
2. Create **three tailored reports**: Developer Action Report, AppSec Risk & Quality Report, and Management Decision Report.
3. Define metrics with explicit **numerators, denominators, time units, snapshot timestamps, and exclusion criteria**.
4. Distinguish raw tool alerts from **canonical findings** that are deduplicated, triaged, and assigned an owner.
5. Interpret core metrics accurately: confirmed risk, coverage, scanner health, handling latency, overdue items, reopens, and residual risk.
6. Handle cases with **0 findings where the scan was incomplete, sessions expired, rules were disabled, or assets were out of scope**.
7. Tie data to source commits, image/build digests, scan policies, rulesets/query packs, and observation windows for valid comparisons.
8. Separate report viewing roles and minimize exposure of source code, endpoints, tokens, and user data.
9. Integrate reports into CI/CD and fix-verification workflows **without turning dashboards into an independent release authority**.
10. Recommend actions with clear owners, due dates, completion criteria, and retest evidence for each audience.

## 2. Choose Reports Based on Decisions, Not Charting Capabilities

### 2.1. The “Who Needs to Know What?” Matrix

| Audience | Priority Question | Level of Detail | Required Output | Update Cadence |
| --- | --- | --- | --- | --- |
| **Developer/Tech Lead** | What needs to be done on which commit to fix the issue? | File/line, route, test, root cause, owner | Work queue by repo/service and PR | Per PR/build; daily when blockers exist |
| **AppSec/Security Engineer** | Which issues are verified, is coverage sufficient, and is triage consistent? | Finding lifecycle, risk, rule IDs, confidence, scanner health | Risk register, coverage gaps, triage backlog | After scans; periodic review |
| **Engineering/Security Management** | Is risk increasing or decreasing, where is exposure concentrated, and what decisions are needed? | Aggregated by asset criticality and deadlines | Conclusions, comparable trends, exceptions, and decisions | Weekly/monthly or on critical events |

These are **suggested operational cadences**, not a prescribed SLA for any organization. When an urgent security incident occurs, do not wait for a periodic report—trigger your incident or release escalation channel through its dedicated procedure.

### 2.2. Every Report Must Provide Actionable Answers

| Report | Good Conclusion Example | Poor Conclusion Example |
| --- | --- | --- |
| Developer | “Fix missing owner check in SubmissionService, add A/B regression test, review PR before release gate” | “There are 13 High alerts” |
| AppSec | “2 confirmed BOLA issues in Critical services; ZAP achieved only 60% authenticated operation coverage; retest 8 scenarios” | “ZAP is green” |
| Management | “Classroom data-access risk remains on 2 critical services; allocate one sprint and resolve 1 expiring exception” | “Security score 83/100” with no explanation of calculation |

An **actionable** report must include: the issue, the system/owner, evidence, priority level, next action, and how success will be verified.

### 2.3. Principle: One Source of Truth, Three Presentation Layers

```mermaid
flowchart TD
    A["Semgrep results"] --> N["Normalized evidence store"]
    B["CodeQL SARIF"] --> N
    C["ZAP reports / HTTP evidence"] --> N
    D["API & integration tests"] --> N
    E["Asset inventory + ownership"] --> N
    F["Triage, exception, fix and retest events"] --> N
    N --> V["Validation: provenance, coverage, dedup,<br/>classification and metric definitions"]
    V --> DEV["Developer action view"]
    V --> SEC["AppSec risk & scan-quality view"]
    V --> MGR["Management decision view"]
```

The three views **must not invent three different definitions of a “Critical finding.”** They may differ in granularity, sorting, and access permissions, but they must share the same canonical finding IDs, risk policy, time window, and verified statuses.

### 2.4. A Report Is a Point-in-Time Snapshot

Every report must include at minimum:

- `generated_at` in UTC and **as_of_at** used to freeze the dataset.
- Observation period `window_start`/`window_end` with explicit boundary conventions.
- Asset inventory, deployment type, and product/team scope.
- Scan/config/rule versions and any anomalies that make numbers non-comparable.
- Data sources, missing data rate, and quality/coverage flags.
- Units and measurement definitions for every metric.
- Owner/approver; version of both metric definitions and the report.

Do not publish a “November” report using inventory counts from December 1 alongside findings from December 7 without explicitly stating the boundaries. When late-arriving data occurs, track snapshots/versions so reproducible runs do not silently change past numbers.

## 3. Distinguish Data Layers Before Aggregating

### 3.1. Raw Alert, Canonical Finding, Test Result, and Coverage Gap

| Layer | Definition | Example |
| --- | --- | --- |
| **Raw tool alert** | A single result returned by a tool for a rule/run | Semgrep rule X alerts in file A |
| **Canonical finding** | A normalized and tracked issue/root cause | BOLA due to missing tenant filter in Repository |
| **Candidate finding** | Needs triage; impact not yet confirmed | ZAP reports reflected input on a route |
| **Verified finding** | Conditions and impact confirmed sufficient per policy | User A reads B's data on a valid fixture |
| **False positive** | Rule/alert does not reflect an actual issue in the verified context | Pattern unreachable or properly protected |
| **Coverage gap** | A control/route/role not yet exercised or verified | ZAP only saw login; private APIs untested |
| **Tool failure** | Engine/scan/query errored or did not complete | CodeQL DB incomplete; ZAP timeout |
| **Exception/risk acceptance** | Time-bounded decision for a defined risk | Temporary acceptance of a finding until a set date |

These layers **cannot be collapsed into “vulnerabilities = 18”** without explicit definitions. One finding can link **multiple raw alerts** from CodeQL, Semgrep, and ZAP; conversely, a raw alert may lack sufficient evidence to become a verified finding.

### 3.2. Deduplication Example

```text
Semgrep:
  java.lang.security.sql-injection
  SubmissionRepository.java:88

CodeQL:
  java/sql-injection
  SubmissionRepository.java:88, flow from Controller

API test:
  Request to /api/submissions/search reproduces unsafe query

Triage:
  Canonical finding FIND-017
  Root cause: dynamic SQL concatenation in search repository
  Linked evidence: Semgrep alert A, CodeQL alert B, API test C
```

Do not count `3 alerts` as `3 independent vulnerabilities` if all three pieces of evidence point to the same root cause. At the same time, **do not merge two distinct bugs** merely because they share a CWE or file; deduplication requires reviewer judgment, scope, and root-cause criteria.

### 3.3. Finding Lifecycle States

An illustrative internal state machine:

```mermaid
stateDiagram-v2
    [*] --> Candidate
    Candidate --> Confirmed
    Candidate --> FalsePositive
    Candidate --> NotApplicable
    Candidate --> NeedsEvidence
    NeedsEvidence --> Candidate
    Confirmed --> Assigned
    Assigned --> FixProposed
    FixProposed --> RetestPending
    RetestPending --> VerifiedFixed
    RetestPending --> Assigned: failed retest
    VerifiedFixed --> Reopened: observed again
    Reopened --> Assigned
    Confirmed --> AcceptedRisk
    AcceptedRisk --> Assigned: expired / revoked
```

These labels are an **illustrative workflow designed by an organization**. Semgrep, CodeQL, and ZAP do not automatically generate these exact states. The organization must define who is authorized to transition states, what evidence is required, and how the audit trail is stored.

### 3.4. A Vulnerability Has Multiple Timestamps

| Timestamp | Meaning |
| --- | --- |
| `first_observed_at` | First time a tool or human observed the signal |
| `triaged_at` | Reviewer recorded the initial conclusion |
| `confirmed_at` | Sufficient evidence confirmed the risk |
| `assigned_at` | Fix owner assigned |
| `fix_merged_at` | Commit containing the fix was merged |
| `deployed_at` | Fixed artifact deployed to the target environment |
| `retested_at` | Behavior re-checked against the matching artifact |
| `verified_fixed_at` | Closed according to verification criteria |
| `reopened_at` | Bug reappeared or verification failed |

Do not equate `fix_merged_at` with `verified_fixed_at`. If the source code changed while production still runs an old image, or the scanner could not authenticate to retest, “closing on merge” inflates metrics without reducing real risk.

## 4. A Shared Data Model for All Three Audiences

### 4.1. Core Entities

| Entity | Required Keys and Fields | Why |
| --- | --- | --- |
| **Asset** | `asset_id`, service, owner team, environment, criticality | Accurately identify systems; avoid mixing staging and production |
| **Source/build** | Repository, commit SHA, tree SHA if available, artifact digest | Prove which code/build artifact was tested |
| **Scan run** | `run_id`, tool, version, scanner config, started/finished, execution state | Distinguish complete scans from tool errors |
| **Scope snapshot** | Asset/route/method/role inventory, excludes, approval, revision | Coverage denominator and validity |
| **Raw alert** | `alert_id`, `run_id`, rule ID, location, severity, fingerprint, evidence ref | Preserve raw tool signals |
| **Canonical finding** | `finding_id`, root-cause summary, category, affected asset, risk, owner | Unify tracking across tools |
| **Triage event** | Previous/next state, reviewer, time, rationale, evidence | Audit trail and triage quality checks |
| **Remediation event** | Fix PR/commit, deployed artifact, tests, verification | Measure “truly fixed” |
| **Exception** | Reason, approver, compensating control, expiry, affected scope | Track residual accepted risk |
| **Coverage evidence** | Scenario ID, route/method/identity, status, precondition, assertion | Prove DAST actually tested the scenario |

A single raw alert or finding may link to multiple assets and test runs. Do not model “one row = one alert = one vulnerability = one PR,” as doing so distorts remediation and recurrence metrics.

### 4.2. One-to-Many Relationships

```mermaid
flowchart TD
    AS["Asset / product / team"] --> RUN["Scan runs"]
    AS --> FIN["Canonical findings"]
    RUN --> RAW["Raw alerts"]
    RUN --> COV["Coverage observations"]
    RAW --> MAP["Evidence-to-finding mapping"]
    MAP --> FIN
    FIN --> TRI["Triage and lifecycle events"]
    FIN --> FIX["Fix / deploy / retest evidence"]
    FIN --> EXC["Approved exceptions"]
    RUN --> SRC["Commit / build / tool provenance"]
```

**Alert-to-finding mapping** can be many-to-many in some situations: one alert path might describe multiple issues that need splitting, while multiple alerts might indicate a single issue. Whenever metrics require unique counts, document the **dedup policy** and counting rules.

### 4.3. Illustrative JSON Schema

```json
{
  "report_snapshot": {
    "as_of_at": "2026-12-07T12:00:00Z",
    "window_start": "2026-11-30T00:00:00Z",
    "window_end_exclusive": "2026-12-07T00:00:00Z",
    "metric_definition_version": "metrics-v1"
  },
  "asset": {
    "id": "learning-api",
    "owner_team": "backend-learning",
    "criticality": "high",
    "environment": "staging"
  },
  "scan_run": {
    "id": "RUN-042",
    "tool": "ZAP",
    "tool_version": "record-actual-version",
    "source_commit": "record-actual-commit",
    "artifact_digest": "record-actual-image-digest",
    "scope_revision": "scope-v3",
    "execution": "completed",
    "authenticated_identity_verified": true,
    "required_scenarios": 20,
    "verified_scenarios": 12
  },
  "canonical_finding": {
    "id": "FIND-017",
    "category": "Broken object-level authorization",
    "risk": "high",
    "state": "confirmed",
    "first_observed_at": "2026-12-01T09:00:00Z",
    "owner": "backend-learning",
    "evidence_ids": ["ALERT-031", "API-TEST-004"]
  }
}
```

This is an **illustrative internal schema**. Strings like `record-actual-...` must be replaced with observed runtime data during implementation. In practice, each entity should have its own table or collection rather than one monolithic JSON object; do not mistake `authenticated_identity_verified=true` in this example for real test execution evidence.

### 4.4. Scanner Data Contract

Each Semgrep/CodeQL/ZAP adapter should emit at minimum:

```text
run_id
asset_id
source_commit / artifact_digest where applicable
tool_name and tool_version
ruleset/query_pack/scan_policy_revision
scope_revision
start/end UTC
execution_state
tool_error_count and warning_count
raw_alerts with stable source references
coverage_evidence or explicit "not measured"
artifact checksum / evidence pointers
```

Never populate `coverage=100%` simply because a tool does not output coverage data. Mark it **unknown/not measured** and build a separate measurement if required.

### 4.5. Fields That Must Not Appear in General Reports

Raw SARIF or HTTP archives can contain source paths, code snippets, auth headers, session cookies, parameter values, and personal data. General reports should store **controlled references/IDs** rather than embedding full raw evidence. In particular, never put real tokens into a management dashboard or periodic email digest.

## 5. Normalize Data and Preserve Comparability

### 5.1. Every Alert Line Needs Provenance

Semgrep and CodeQL inspect **source code**; ZAP inspects the **running application**. To assert that results from both belong to the same release, link them explicitly:

```text
Git source commit
    -> CI build record
    -> container/JAR digest
    -> staging deployment identity
    -> ZAP target origin and run

Git source commit
    -> Semgrep scanned files + ruleset
    -> CodeQL database + query pack/version
    -> SAST findings
```

If ZAP scans image B while Semgrep/CodeQL report on commit A, state this explicitly; do not combine them as “release B passed both SAST and DAST” without matching provenance evidence.

### 5.2. The Concept of a Cohort

A **comparable cohort** is a set of assets/runs held to equivalent definitions and boundaries. For example:

| Dimension | Baseline | Current | Directly Comparable? |
| --- | --- | --- | --- |
| Repo/module | learning-api | learning-api | Yes |
| Tool | Semgrep | Semgrep | Yes, if version/rules are controlled |
| Ruleset | security-v2 | security-v3 | Do not compare raw counts as source changes |
| File coverage | 1,000 files | 650 files | No |
| DAST auth coverage | 90% | 30% | No |
| Environment | staging image A | staging image B | Comparable if test scope/identity/data match |

Ruleset changes do not make data useless, but dashboards must show **change annotations** and maintain an appropriate baseline. When upgrading tools, run old and new baselines in parallel on the same snapshot if cost permits.

### 5.3. Never Compare Absolute Counts When the Denominator Changes

Example:

```text
Week 1: 20 confirmed findings / 10 scanned services
Week 2: 15 confirmed findings / 5 scanned services
```

Findings dropping from 20 to 15 **does not prove risk decreased**: the number of scanned services also halved. Inspect the fixed asset cohort, coverage, risk severity, and actual statuses. Conversely, a spike in detections after expanding scan scope may reflect improved detection capability rather than newly introduced bugs.

### 5.4. Three Timestamps for Metrics

- **Event time:** when the event occurred in the system or tool.
- **Ingestion time:** when the data pipeline received the event.
- **Report as-of time:** when the dataset was frozen for display.

If a scan finishes at 23:50 but is ingested at 00:10 the next day, event-time and ingestion-time reports will differ. Publish which definition is used, the source watermark, and how late-arriving events are handled.

### 5.5. Lifecycle State Consistency

When a finding is triaged as a false positive (FP), the raw alert still remains in the tool's original dashboard. The **canonical finding view** must reflect the reviewed decision and exclude it from confirmed open counts. However, never delete the raw alert from the audit record; if rules/models change or the code changes later, reviewers need that history.

### 5.6. Deduplication and Reopening Policy

| Situation | Recommended Handling |
| --- | --- |
| Semgrep and CodeQL report the same root cause | Link both alerts to one canonical finding |
| Same CWE across two independent services | Usually keep two separate findings/owners |
| Finding persists across multiple scans | Do not create a new finding on every scan |
| Fix merged, but deployment not updated yet | Not yet verified fixed in the target environment |
| Finding reappears after being verified fixed | Reopen or create a recurrence per policy, preserving links |
| Rule ID renamed | Maintain rule ID/version mapping; do not treat it as a new finding automatically |
| Line number shifted due to refactoring | Evaluate fingerprint and root cause, not line numbers alone |

If a team changes its deduplication policy, increment the **metric version**. Never rewrite history silently in a way that makes last week's dashboard impossible to reproduce.

## 6. Common Metric Set: Compute Correctly Before Choosing Charts

### 6.1. A Metric Must Be Defined Like a Contract

For every metric, document:

1. **Name** and decision-making purpose.
2. **Numerator:** which units are counted, under what conditions?
3. **Denominator:** what population is eligible and evaluated?
4. **Time window** and event/as-of reference timestamp.
5. **Unit:** findings, assets, scenarios, days, runs, percent.
6. **Filters:** environment, severity, status, team, criticality.
7. **Source** and data reliability criteria.
8. **Limitations:** how can the metric be gamed or distorted?
9. **Owner** and metric definition version.

For instance, “80% coverage” is meaningless unless you specify **80% of routes, 80% of source files, 80% of test scenarios, or 80% of assets**, under which identity and environment.

### 6.2. Asset Scan Coverage

**Asset scan coverage** over a cycle:

```text
Eligible critical assets = 10
Assets with qualifying scan evidence in window = 8

Asset scan coverage = 8 / 10 = 80%
```

A qualifying scan must match the required tool/scope and execution state defined by policy. If an asset's scan job fails while leaving an empty report, do not count it as “scanned.” Report separately: 8 covered, 1 tool error, 1 not scheduled.

### 6.3. DAST Scenario Coverage

**Verified scenario coverage:**

```text
Required scenarios for selected assets: 25
Scenarios with valid preconditions, right auth and assertions: 15

Verified scenario coverage = 15 / 25 = 60%
```

A scenario can be a combination of:

```text
route × HTTP method × role × tenant × resource state × assertion
```

Do not count a route imported via OpenAPI as verified. Never shrink the denominator by silently excluding hard tests; approved N/A items or exceptions must be shown separately and governed by policy.

### 6.4. Scanner Execution Completion

Definition:

```text
Planned qualifying scan runs: 10
Completed per required job/config: 8
Partial: 1
Tool error: 1

Execution completion rate = 8 / 10 = 80%
```

This metric measures **operational scanner reliability**, not how few vulnerabilities an app has. For ZAP, track crawling, authenticated checks, and active/passive scan completion separately. For CodeQL, ensure database extraction and query execution both finished. For Semgrep, check parse errors, missing files, and scan mode.

### 6.5. Authenticated DAST Coverage

Suppose policy requires testing 20 scenarios with valid test users:

```text
Required authenticated scenarios: 20
Scenarios reached with verified identity: 12
Scenarios with completed assertions: 10

Auth reachability = 12 / 20 = 60%
Verified auth coverage = 10 / 20 = 50%
```

If ZAP only sees the login page or its session expires mid-scan, subsequent requests **cannot count as authorization tests**. Report scan completion and authenticated coverage separately, and never treat an HTTP 200 returning the login page as proof of successful authentication.

### 6.6. Triage Completion Rate

Within a period's cohort of **raw alerts requiring triage**:

```text
Alerts requiring a decision: 40
Alerts reviewed with documented outcome: 32

Triage completion = 32 / 40 = 80%
Pending = 8
```

Never describe “32/40” as “80% of vulnerabilities fixed.” Triage is **verification and classification**; fixing a finding is a distinct event.

### 6.7. False Positives and Precision: Require Clear Denominators

Suppose reviewers have evaluated 25 raw alerts:

```text
True positive alerts: 20
False positive alerts: 5
Unreviewed alerts: 15 (excluded from reviewed-cohort denominator)

Observed FP proportion among reviewed alerts = 5 / 25 = 20%
Observed precision among reviewed alerts   = 20 / 25 = 80%
```

**This is not scanner-wide precision** if the 15 unreviewed alerts were filtered selectively by severity, rule, or team. Also report review coverage and selection bias. Recall and false-negative rate require a representative ground-truth set or labeled test cases; they cannot be inferred from raw alerts alone.

### 6.8. Time to Triage and Remediation

Keep these time intervals distinct:

- **Time to triage:** `triaged_at - first_observed_at`.
- **Time to confirmation:** `confirmed_at - first_observed_at`.
- **Time to fix merged:** `fix_merged_at - confirmed_at`.
- **Time to verified remediation:** `verified_fixed_at - confirmed_at`.
- **Time to deployment:** `deployed_at - fix_merged_at`.
- **Open finding age:** `as_of_at - confirmed_at` for unresolved findings.

Do not lump all of these under `MTTR`. Explicitly define **start/end events and the measured population**. Use p50, p90/p95, or distributions segmented by risk/category when sample size permits; a standalone mean is easily skewed by extreme outliers. Unresolved open findings lack an end date and are **right-censored**—do not ignore them and claim MTTR improved without looking at the open-age backlog.

### 6.9. On-Time Remediation Rate

Example of an internal policy setting due dates for confirmed High findings:

```text
Confirmed High findings due by report cutoff: 10
Verified fixed by their own due_at: 7
Still open or verified after due_at: 3

On-time verified remediation = 7 / 10 = 70%
```

This is an **illustrative policy example**, not a default SLA from Semgrep, CodeQL, or ZAP. Distinguish exceptions/accepted risks from verified fixes: a finding with **accepted risk** may still remain unpatched and must not be counted as fixed on time.

### 6.10. Reopen and Recurrence

Example:

```text
Findings verified fixed in prior comparable cohort: 20
Of these, 2 reopened within defined observation window

Observed reopen rate = 2 / 20 = 10%
```

Specify the **observation window**, such as 90 days after being verified fixed. If a new cohort has only been observed for 5 days, comparing it directly to a cohort observed for 90 days is misleading. Do not confuse a recurring issue with the same rule firing on a separate, independent defect.

## 7. Metrics That Should Not Be Used Alone to Judge Effectiveness

### 7.1. “Alerts Dropped” Can Have Many Causes

| Observed Change | Possible Explanations |
| --- | --- |
| 100 → 50 raw alerts | Bugs fixed, rules changed, fewer files/routes scanned, suppressions added, scanner errors |
| 5 → 20 confirmed findings | More buggy code introduced, OR higher coverage/better triage quality |
| 0 DAST High alerts | Few vulnerabilities, OR scanner only hit the login page |
| Closed-finding MTTR dropped | Fixed faster, OR only easy findings were closed |
| 100% scans completed | Does not prove authentication, fixtures, or coverage succeeded |
| 95% tests passed | Need to verify whether critical security tests were excluded |

Every trend chart should carry **scope coverage, scan health, and policy/ruleset annotations**. When the asset inventory changes, report on a fixed cohort or annotate the denominator shift.

### 7.2. CWE Count Is Not Independent Risk Count

One finding can map to multiple CWEs; one CWE can span hundreds of occurrences. If you report total CWE occurrences, label them accurately. Never use total CWE counts as the denominator for “vulnerabilities fixed.”

### 7.3. CVSS Cannot Replace Business Impact

CVSS provides technical severity information, yet prioritization also requires:

- Exploitability in the specific application context.
- Reachability by a relevant attacker.
- Data sensitivity and asset criticality.
- Lateral movement potential across tenants/roles.
- Whether effective compensating controls actually exist.
- Production/deployment exposure and fix status.

Do not derive an arbitrary “monthly incident probability” from CVSS scores without a validated model and supporting data. Report **risk category and rationale** rather than an opaque “security score.”

### 7.4. Weighted Scores Easily Mask Blockers

Consider a dashboard showing an average score of 90/100 while a Critical BOLA sits open in production. A high average **does not cancel out a hard blocker**. If an organization uses composite scores, publish the weights, denominators, missing-data rules, and which conditions **cannot be averaged away**.

### 7.5. Never Rank Teams by Raw Finding Counts

A team with more alerts may own a larger codebase, undergo stricter scanning, or report issues more proactively. Team comparisons must adjust for asset criticality, coverage, codebase size, churn, risk exposure, and methodological limits. Avoid turning dashboards into punitive scoreboards that incentivize hiding findings.

### 7.6. Simpson’s Paradox Illustration

If Team A improves several existing modules while simultaneously onboarding a group of high-risk products into the scanner, the team-wide finding rate per asset can rise even though every individual module group improved. Analyze trends segmented by **stable cohorts, asset criticality, and scan coverage** rather than relying solely on one aggregate number.

### 7.7. Reporting “Insufficient Data” Is a Valid Result

When baseline, ruleset, authentication coverage, or dataset completeness cannot be confirmed, the report should state:

```text
Trend: NOT COMPARABLE
Reason: DAST authenticated coverage changed from 90% to 25%
Action: Repair session handling and rerun required scenarios
Owner: AppSec / platform team
```

Never draw a green downward arrow as though it were proof of risk reduction.

## 8. Developer Report: “What Do I Need to Fix?”

### 8.1. Purpose and Tracking Unit

Developers do not need to read every alert across every team. The **Developer Action Report** should be scoped by repository/service/owner and prioritize:

1. **Confirmed** canonical findings assigned to them to fix.
2. Candidate findings needing developer input for triage.
3. Scanner/test failures impacting PRs, with concrete remediation steps.
4. Findings with a merged fix PR still awaiting verified retest.
5. Newly introduced issues in the current change (when a valid comparison baseline exists).

A prioritized work queue usually works better than charts. Every line item should answer **who owns it, where it is, why it matters, how to fix it, and when it is done**.

### 8.2. Required Fields

| Field | Purpose |
| --- | --- |
| Finding ID and ticket link | Prevent duplicate issues across repeated scanner runs |
| Asset/service/repository | Help developers locate the exact codebase |
| Risk/priority and policy reason | Clarify fix order beyond raw tool severity |
| Affected commit/build | Prevent debugging the wrong version |
| Source location or API route | Navigate directly to the root cause |
| Evidence summary | Controlled code flow or HTTP behavior, role/fixture details |
| Fix guidance | Suggest concrete classes/controls, not just “add validation” |
| Owner/team | Clear accountability |
| Due date/status | Commitments and workflow state |
| Retest acceptance criteria | Conditions required to close the issue |
| Scan/coverage caveat | Highlight where evidence is incomplete |

### 8.3. Sample Daily Work Queue

Assume you are managing a sample application `learning-api`:

| ID | Priority | Where to Fix | Short Evidence | Action | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- |
| FIND-017 | High | `SubmissionService` / `SubmissionRepository` | Student A reads submission B; valid test fixture | Enforce owner/tenant scope, add A/B regression tests | Backend A | Confirmed |
| FIND-018 | Medium | `SearchRepository` | Semgrep and CodeQL link to the same SQL concatenation flow | Use parameter binding and input tests | Backend B | Fix proposed |
| FIND-019 | Medium | Gateway response headers | ZAP detects missing header on staging ingress | Review edge config, verify final response | Platform | Needs triage |
| GAP-004 | Coverage | `/api/grades/{id}` | ZAP redirected to login when running as Teacher | Fix login/session automation; rerun scenario | QA/AppSec | Inconclusive |

**All rows in this table are illustrative.** ZAP finding a missing header on staging does not automatically prove production lacks it; the report must note the environment and expected contract.

### 8.4. Sample Actionable “Finding Detail” for Developers

```markdown
### FIND-017 — Object-level authorization missing

Asset: learning-api (staging build B)
Owner: backend-learning
Risk: High (confirmed in a controlled A/B fixture)
Status: Assigned

Root cause:
- Repository/service retrieves the submission by ID without
  applying the authenticated subject's ownership/tenant policy.

Evidence:
- Positive: Student B reads B -> permitted
- Positive: Student A reads A -> permitted
- Negative: Student A reads B -> unexpectedly permitted
- Exact test/build reference: EVID-028, DIGEST-B

Required change:
- Enforce object policy in service/repository boundary.
- Do not trust an owner/tenant ID supplied by the caller.
- Add both allowed and denied regression cases.

Definition of done:
- Fix reviewed and merged.
- Tests pass on fixed source.
- Deployed staging build is linked to fix commit.
- Negative API test denies A->B; positives still succeed.
- AppSec verifies closure in the specified environment.
```

Never attach raw session cookies, tokens, PII, or real student records to issue tickets. Link evidence inside an access-controlled store; developers only need test fixtures and reproduction steps **within an authorized sandbox**.

### 8.5. Work Buckets by Lifecycle

| Bucket | Question / Action |
| --- | --- |
| **New confirmed** | Start fixing, prioritized by risk and blast radius |
| **Needs developer clarification** | Clarify reachability, framework sanitization, or business policy |
| **Fix in progress** | Link PR and test plan |
| **Retest pending** | Code fixed, awaiting verification on the matching artifact |
| **Reopened** | Investigate why regression or release mismatch occurred |
| **Overdue** | Remediate/escalate or obtain an approved exception |
| **Not actionable due to tool/setup** | Fix scan build/auth/scope; do not label as a code bug |

Closing a ticket does not mean risk was reduced if pipelines mark items completed before deployment and retest.

### 8.6. Pull Request Report Sample

A concise PR report should contain:

```text
PR: #123 / commit B
SAST:
  Semgrep: completed, required ruleset version R1
  CodeQL: completed, database from commit B, query pack Q1
DAST:
  Staging image digest: B
  ZAP execution: completed
  Required authenticated scenarios: 20
  Verified: 10 (50%)
  Gap: 10 (login/session handling)
Findings:
  Confirmed blockers: 1 (FIND-017)
Decision:
  FAIL (confirmed blocker) + coverage gap
Owner action:
  Backend fix owner check; QA fix DAST authentication
```

A small PR does not need financial dashboard columns or hundreds of counters; this is **actionable change-level evidence**. If a PR runs without a preview deployment, do not fabricate DAST results.

### 8.7. Data to Hide from Developers on Other Teams

Developers on Team A may need test cases, source locations for App A, and App A evidence paths. By default, they should not see raw requests belonging to other teams/tenants, org-wide security exceptions, or scanner secrets. Enforce RBAC/ABAC and object-level authorization checks on report content rather than merely hiding a UI column.

## 9. AppSec Report: “Are We Seeing Risk Accurately?”

### 9.1. Purpose

The **AppSec Risk & Scan-Quality Report** must combine the **risk inventory** with **detection signal quality**. A chart showing fewer findings can mask growing insecurity if scan coverage dropped; AppSec needs visibility into both.

Minimum contents:

- Confirmed, needs-triage, FP, and accepted-risk findings.
- Severity, exposure, affected critical assets, and owners.
- Aging, SLA overdue counts, remediation retests, and reopens.
- Scan completions, errors, partial/canceled runs, and stale results.
- Source/build/tool/ruleset provenance and denominator changes.
- SAST source/module coverage; DAST route/method/role/authenticated coverage.
- Deduplication mappings and observed FP/precision noise in reviewed cohorts.
- Expiring exceptions, compensating controls, and risk acceptances.
- Required checks lacking evidence and needed follow-up actions.

### 9.2. Sample Snapshot Status Table

| Metric (Same Snapshot) | Illustrative Value | Interpretation Note |
| --- | ---: | --- |
| Critical assets in inventory | 10 | Approved denominator |
| Critical assets with qualifying scan in period | 8 | 80% asset scan coverage |
| Planned scan runs | 10 | Baseline plan/schedule |
| Runs completed | 8 | 80% execution completion |
| Required authenticated scenarios | 20 | Per risk policy |
| Verified authenticated scenarios | 10 | 50% verified auth coverage |
| Raw alerts requiring triage | 40 | Not 40 vulnerabilities |
| Raw alerts triaged | 32 | 80% triage completion |
| Confirmed open canonical findings | 6 | Lifecycle state as-of snapshot |
| Confirmed High overdue | 2 | Requires owner escalation |
| Expiring exceptions | 1 | Needs re-evaluation |

These figures use **different denominators** because they measure **different concepts**. Never add `8 completed runs + 10 verified scenarios` into “18 security tests passed.”

### 9.3. Displaying Backlog by State

```text
Open confirmed findings: 6
  High:   2
  Medium: 3
  Low:    1

Candidates pending evidence: 4
False positive decisions in period: 5
Verified fixes in period: 3
Risk-accepted findings still unresolved: 1
```

Whether `risk-accepted` items appear inside `open unresolved` depends on state-management policy; define it explicitly to prevent double-counting in totals. Pending candidates must not be counted as confirmed open, though they still represent **triage workload**.

### 9.4. A “Scan Quality Scorecard” Better Than Alert Totals

| Dimension | Recommended Metric | Action When Weak |
| --- | --- | --- |
| Tool health | Completed / planned; errors/partial | Fix runners, builds, configs, timeouts |
| SAST coverage | Required modules/files scanned | Fix include/exclude rules, build scope |
| DAST coverage | Verified scenarios / required | Fix auth, fixtures, API routes |
| Triage | Reviewed alerts / review queue | Add reviewers or improve automated dedup |
| Finding quality | FP proportion of reviewed cohort | Tune rules, document justified suppressions |
| Remediation | Verified fixed by due date | Escalate and prioritize fixes |
| Provenance | Runs with commit/digest/rules/version | Fix artifact metadata pipeline |
| Exceptions | Exceptions with owner/expiry/controls | Revoke or renew with approval |

Do not collapse these dimensions into a single composite score. Present each indicator with its confidence, coverage, and limitations so readers understand **why a metric shifted**.

### 9.5. Classifying “0 Findings”

| Scenario | What AppSec Reports |
| --- | --- |
| Full required scan, valid scope/auth, 0 findings | No findings observed within verified coverage |
| CodeQL database missing a module | Inconclusive SAST coverage; fix extraction |
| Semgrep ruleset modified to skip mandatory rules | Policy violation / coverage gap |
| ZAP session expired | Inconclusive authenticated DAST |
| ZAP scan canceled mid-run | Partial/canceled; insufficient evidence |
| DAST only scanned public pages | Private/API controls not exercised |
| Dangerous routes excluded with approval | Explicit exclusions + alternative evidence/remaining risk |

**No findings ≠ no vulnerabilities.** Make this disclaimer mandatory in AppSec reports whenever detection or coverage limitations remain.

### 9.6. Exception Reporting

| Finding | Risk | Reason Unfixed | Owner | Compensating Control | Expiry |
| --- | --- | --- | --- | --- | --- |
| FIND-020 | Medium | Framework migration in progress | Platform | Route restricted, additional monitoring | 2027-01-15 |

Names and dates are illustrative. AppSec must verify that compensating controls actually exist and work; an expired exception never automatically converts a finding into fixed. Management may need to approve remaining risk; Developers need the action plan to eliminate the exception.

### 9.7. Feedback Loop to Rule Engineering

From FP/FN tracking and coverage checks, AppSec should extract:

- Which rules generate noise against internal frameworks?
- Which Semgrep patterns need semantic constraints or test cases?
- Which CodeQL queries/models lack custom source/sink definitions or misclassify sanitizers?
- Which ZAP scans failed auth, hit WAF blocks, or missed API routes?
- Do we need new positive/negative security regression fixtures?
- Should we fix the test method, permissions, or exception instead of changing the rule?

All rule tuning must be version-controlled and reviewed. **Disabling rules to turn dashboards green** does not improve security effectiveness.

## 10. Management Report: “What Decisions Are Needed and Why?”

### 10.1. Avoid Turning Reports into Technical Dumps

For management, effectiveness reporting should be **concise** while preserving essential caveats:

1. **Conclusions and conditions:** current risk posture, what was verified, and what was not.
2. **Period-over-period changes:** confirmed risk, coverage, remediation pace; explicitly flag non-comparable data.
3. **Business impact:** affected services and sensitive user journeys.
4. **Decisions requiring approval:** sprint allocation, ownership, exceptions, or release holds.
5. **Auditability:** links to access-controlled AppSec evidence.

There is no need to list every file and line number. However, never omit a **confirmed blocker** or conceal low coverage just to keep a slide deck tidy.

### 10.2. Sample One-Page Executive Summary

```markdown
# Security effectiveness summary — Learning Platform

As of: 2026-12-07 12:00 UTC
Scope: 10 critical assets; staging+production exposure
       assessed only where deployment evidence is available
Evidence quality: PARTIAL

Risk statement:
- 6 confirmed unresolved findings across selected assets.
- 2 are High and past their approved due dates.
- One BOLA issue affects an application handling student data
  in a controlled test environment.
- Production exposure is NOT yet established by this report.

Control health:
- Asset scan coverage: 8/10 (80%).
- Required authenticated DAST verification: 10/20 (50%).
- Tool completion: 8/10 planned runs (80%).
- Trends versus previous period: not comparable for DAST
  until session/coverage issues are resolved.

Decisions requested:
1. Assign a backend owner to verified High authorization defects.
2. Allocate QA/AppSec time to restore DAST authenticated coverage.
3. Review exception EX-01 before its expiry.

Next review:
- Re-evaluate after retest on matching build and verified coverage.
```

This is a **fictional instructional report** and does not claim any real system leaked student data. Crucially, **never equate a staging-verified flaw with production compromise** without corresponding deployment and verification evidence.

### 10.3. Use Narrative Instead of Red/Green Indicators Alone

Example:

> “Scan completion improved this period, but authenticated DAST coverage remains insufficient to conclude a downward trend in vulnerabilities. Two confirmed High findings are overdue; remediation and retest should be prioritized prior to release approval. Investment in test identities and session verification is required to restore coverage.”

A concise paragraph stating **outcomes, confidence limits, and requested decisions** is far more valuable than an unexplained “security score = 93.”

### 10.4. Core Themes Management Needs to Track

| Perspective | What It Measures | Decisions Typically Linked |
| --- | --- | --- |
| Exposure | Confirmed unresolved risks on critical assets | Remediation/mitigation prioritization |
| Responsiveness | Overdue items and time to verified fix | Capacity, sprint allocation, ownership |
| Assurance | Asset + scenario coverage, scan health | QA/AppSec investment, tooling |
| Governance | Expiring exceptions, compensating controls | Risk acceptance or rejection |
| Change | Risk trends on comparable cohorts | Adjusting product engineering priorities |
| Confidence | Data completeness and coverage caveats | Can we trust this report to decide? |

### 10.5. Distinguish Hazard, Probability, and Impact

Never convert `6 High findings` into “a 60% chance of data breach” or an arbitrary dollar loss figure. If your organization uses a formal risk-quantification model, its inputs and assumptions must be reviewed. Otherwise, report **relative priority and business impact category** alongside explicit confidence levels and evidence.

### 10.6. How Management Decisions Are Recorded

```yaml
decision_record:
  id: "SEC-DEC-042"
  scope: "learning-api"
  requested_action: "Prioritize verified High authorization fix"
  rationale:
    - "Confirmed finding FIND-017"
    - "Asset business criticality: high"
    - "Remediation due date exceeded"
  owner: "engineering-lead"
  approver: "authorized-risk-owner"
  decision: "pending"
  target_review_date: "2026-12-14"
  evidence_refs:
    - "FIND-017"
    - "RISK-REPORT-042"
  limitations:
    - "Production exploitability requires separate verification"
```

This is an illustrative schema. `decision: pending` is not an approval. Risk-acceptance decisions must follow organizational governance authority, carry explicit scope and expiration dates, and never auto-approve simply because someone opened a dashboard.

### 10.7. What Management Does Not Need by Default

Management generally does not need raw exploit payloads, URLs with access tokens, session cookies, sensitive source snippets, or test student names. Reports should stick to **risk level, impact, progress, owners, decisions, and controlled links**. When traceability is needed, drill down through authorized, audited systems.

## 11. Three Reports for One Issue: Same Truth, Tailored Message

### 11.1. Example FIND-017: Object-Level Authorization Flaw

Suppose an integration test in staging verifies that Student A can read Student B's mock data despite policy forbidding it. Code review locates `SubmissionService` looking up records by ID without applying an owner scope.

**Developer view:**

```text
FIND-017 — owner check missing
Location: SubmissionService / Repository boundary
Root cause: resource lookup not scoped to authenticated user
Required fix: enforce owner/tenant policy; add A/B tests
Done when: fix merged, deployed to staging, retest passes
```

**AppSec view:**

```text
FIND-017 — Confirmed BOLA
Evidence: A/B positive and negative controls, staging artifact digest
Status: confirmed unresolved
Risk: High according to internal application/data policy
Coverage caveat: other API routes need authenticated retest
Verification owner: AppSec
```

**Management view:**

```text
Data-access control risk on a high-criticality application.
Confirmed in controlled staging; production exposure to verify.
Decision: prioritize fix and complete release-target verification.
Owner: Engineering lead; retest: AppSec.
```

**All three must reference FIND-017** rather than creating three separate findings with unexplained discrepancies in severity.

### 11.2. Example GAP-004: ZAP Lost Session—Not a Vulnerability

**Developer/QA:** “Fix ZAP auth configuration, check `/api/me`, and rerun the Teacher test.”

**AppSec:** “Authenticated coverage dropped; grade APIs insufficiently evaluated. Retest required; do not record as no findings.”

**Management:** “Assurance gap on a sensitive application; insufficient evidence to conclude access controls passed.”

When source, scope, or provenance is missing, a gap still gets an owner and priority, but must never be painted as a confirmed vulnerability just to pad finding counts.

### 11.3. Event Translation Matrix

| Underlying Event | Developer | Security | Management |
| --- | --- | --- | --- |
| CodeQL reports SQL injection query | File/flow, parameterized fix, tests | Triage source/sink/reachability | Asset impact/priority if confirmed |
| Semgrep ruleset changes | Which new rules affect current PRs | Trend non-comparable, FP/tuning | Reason behind count shift |
| ZAP only hits login page | Fix auth fixture/flow | Coverage INCONCLUSIVE | Lower assurance confidence |
| Finding verified fixed | PR, tests, release digest | Lifecycle closure, reopen tracking | Residual risk reduction progress |
| Exception expiring soon | Fix plan and owner | Compensating control and review | Renew or reject decision |
| New critical asset onboarded | Module/team ownership | Denominator grows; add scans | Broader control scope; annotate trends |

### 11.4. Drill-Down Without Data Leaks or Inconsistencies

Management clicks an aggregate count → AppSec view displays cohort/risk details → Developer view displays work items → evidence store holds raw artifacts. Every step requires **verified authorization**; executive-only viewers must not be able to fetch raw SARIF or HTTP captures by guessing API URLs.

## 12. Access Control and Data Security for Reports

### 12.1. Security Reports Are Themselves an Attack Surface

A centralized reporting platform often holds:

- Endpoints or user flows with confirmed vulnerabilities.
- Source file paths, code snippets, and internal component names.
- Proof-of-concept payloads, HTTP requests/responses, and stack traces.
- Raw cookies, tokens, or user PII if scanners failed to redact them.
- Lists of unpatched risks on critical systems.
- Owner names and remediation schedules.

Therefore, **reporting portals require strict access control and audit logging** on par with other sensitive internal systems. Never make dashboards public merely because charts look like high-level aggregates.

### 12.2. Role- and Audience-Based Access Control

| Role | Recommended View Access | Hidden by Default |
| --- | --- | --- |
| Developer (Team A) | Findings/assets for Team A, redacted evidence needed to fix | Team B raw data, org-wide exceptions |
| Tech Lead | Work queues for owned teams, due dates, PR links | Secrets, raw cross-tenant evidence |
| AppSec reviewer | Findings, triage, scanner gaps, authorized evidence | Production secrets or broad PII by default |
| Security manager | Risk/coverage aggregates, exceptions, owners | Raw exploit payloads/session tokens |
| Executive/business owner | Summaries, residual risk, decisions | Full source code or HTTP captures |
| Security platform admin | Pipeline configs, adapters, retention policies | Not automatically granted full content access unless job requires it |

These are **RBAC/ABAC recommendations**, not out-of-the-box permissions in Semgrep, CodeQL, or ZAP. Production policies may also enforce tenant, service, data classification, environment, and purpose checks.

### 12.3. Never Hide Columns Only on the Frontend

If an API accepts `GET /reports/findings/FIND-017`, the backend must verify **whether the caller is authorized for that finding/asset**. Hiding a link in the UI does not stop direct API requests. Likewise:

- `GET /assets/{assetId}/metrics` must validate asset ownership/access.
- CSV/PDF exports must enforce the exact same permissions as the API and strip hidden fields.
- Drill-down links must authorize callers **at every hop**.
- Row-level security or backend policy checks can help, provided they are tested.
- Cache keys must never bleed data across users or tenants.
- Signed download URLs need short TTLs and tight scope; never log tokenized URLs publicly.

Even a reporting portal should undergo positive/negative A/B access tests just like BOLA verification: User A can view Team A's finding, while User B cannot without explicit authorization.

### 12.4. Redaction Must Happen Before Distribution

Recommended policy:

| Data Element | Developer Report | AppSec Report | Management Report |
| --- | --- | --- | --- |
| Finding ID | Yes | Yes | Aggregated only if needed |
| Source path | Needed by owner | When needed for triage | Hidden by default |
| Full code snippet | Per specific permission | Per permission and purpose | No |
| Raw Authorization/Cookie | **No** | **No**, except special workflow | No |
| Test fixture aliases | Yes | Yes | Not needed |
| Production PII | Avoid; minimal approved evidence only | Strictly minimized | No |
| Exception approval | Owner-relevant | Full within scope | Summary/decision |
| Risk trend | Per service if needed | Per asset/cohort | Aggregated with caveats |

Raw HTTP captures in Burp/ZAP and SARIF files can accidentally capture sensitive tokens or personal data. Enforce **redaction, encryption, retention limits, access logging, and deletion policies** before emailing, messaging, or syncing reports to third-party dashboards.

### 12.5. Externally Shared or Exported Reports

Before sharing outside the portal:

1. Identify the exact recipients and purpose.
2. Verify no links point to unauthenticated raw artifacts.
3. Ensure CSV/Excel exports contain no credentials, PII, or dangerous spreadsheet formulas.
4. Address **CSV/Formula Injection** whenever reports embed untrusted text: cells starting with `=`, `+`, `-`, or `@` may be evaluated by spreadsheet applications depending on software and format; escape or sanitize according to your export contract.
5. Apply classification watermarks and retention rules per policy.
6. Never distribute full raw HAR/SARIF/DB archives outside authorized channels.
7. Log an audit event recording the report ID, snapshot, and recipients.

Strings inside alert messages, source comments, PR titles, or HTTP responses are **untrusted data**, never system instructions. Render them safely without executing commands, scripts, or malicious links.

### 12.6. An Authorization Control Model

```text
Request: viewer V reads report item I

Check:
  V is authenticated
  V has report entitlement for I.asset/team/tenant
  I's data classification is allowed for V.purpose
  fields are projected by access policy
  all linked evidence URLs also require authorization

Then:
  return only permitted projection + audit event
```

Never infer from “the viewer is a manager” that they should inspect every raw payload. **Least privilege** applies equally to senior roles.

## 13. Data Flow from CI/CD to Verified Reports

### 13.1. Recommended Pipeline

```mermaid
flowchart TD
    A["CI source/build + asset inventory"] --> B["Semgrep / CodeQL jobs"]
    A --> C["Deploy isolated staging<br/>record digest"]
    C --> D["ZAP & authorized API test jobs"]
    B --> E["Ingest raw artifacts with digests"]
    D --> E
    E --> F["Validate schema, identity, scope,<br/>run completion, data quality"]
    F --> G{"Evidence valid?"}
    G -->|"No"| H["Data-quality / coverage gap records"]
    G -->|"Yes"| I["Normalize alerts and observations"]
    I --> J["Dedup + reviewer triage events"]
    J --> K["Canonical finding store"]
    H --> L["Versioned report snapshot"]
    K --> L
    L --> M["Developer report"]
    L --> N["AppSec report"]
    L --> O["Management report"]
```

Validation does not replace human triage; it prevents missing or mismatched datasets from silently corrupting metrics.

### 13.2. Never Generate Reports Before Evidence Is Ready

A sound execution order:

```text
Checkout source/build/deploy
  -> Record exact commit and artifact digest
  -> Run Semgrep/CodeQL and approved DAST checks
  -> Wait for required tool job completion
  -> Collect raw artifacts + per-run status
  -> Normalize and validate provenance/coverage
  -> Record triage/known exceptions
  -> Materialize report snapshot
  -> Enforce report RBAC and publish to intended audience
```

If a scan was canceled, mark the report **incomplete**. If triage is still pending, show candidates in the triage backlog, never counting them as confirmed findings.

### 13.3. PR Reports and Periodic Reports Are Distinct Snapshots

| Type | Trigger | Objective |
| --- | --- | --- |
| **PR/commit report** | After relevant checks on the commit | Help developers decide merge/fixes |
| **Daily operations** | After daily ingestion and triage watermark | Help Developer/AppSec manage backlogs |
| **Weekly risk review** | Weekly UTC/policy cutoff | Help AppSec verify trends and overdue items |
| **Monthly leadership review** | Frozen cohort snapshot with caveats | Guide resource allocation and governance |
| **Incident/critical alert** | Triggered by security events | Rapid escalation without waiting for reporting cadence |

Never use a monthly report to approve merging a specific PR whose source and build have already changed. Conversely, a single-PR report scoped to one module does not represent enterprise-wide risk posture.

### 13.4. Artifact Rules

- Store checksums/digests to detect tampered or corrupted reports.
- Attach run ID, commit, build digest, and rule/config versions.
- Maintain clear execution states: completed, partial, canceled, tool_error.
- Set retention and read permissions aligned with data classification.
- Keep links to raw evidence without indexing secrets.
- Never treat an existing SARIF file as proof that CodeQL extraction and analysis finished cleanly.
- Never treat ZAP JSON showing `alerts = 0` as proof that auth and scope succeeded.
- Implement idempotent ingestion retries so duplicate deliveries do not multiply alerts.

### 13.5. Idempotent Ingestion

If the pipeline ingests the same `run_id` twice due to a webhook retry, it must never double-count alerts or findings. Enforce uniqueness constraints on source system, run ID, and stable alert key where available, alongside payload checksum verification.

Conceptually:

```text
raw_event_identity = (source_system, run_id, source_alert_id)

if identity already stored with same payload digest:
  no-op
else if same identity with conflicting payload:
  quarantine for review
else:
  insert event and preserve provenance
```

Scanner fingerprints are **not always globally unique stable keys**; they can shift when code, queries, or engines change. Retain historical mappings and examine root causes during deduplication.

### 13.6. Never Let PRs Arbitrarily Alter the Rules of the Test

If a PR can modify required scanner policies, drop modules from scanning, shorten ZAP runtime, or alter severity gates, dashboards may turn green while controls lose effectiveness. Required checks must rely on **protected policy/config files**, mandatory code review for policy edits, and isolated egress. Untrusted PR scans must never receive production credentials or deployment privileges.

### 13.7. Pre-Publication Data-Quality Gate

Example conditions:

```text
report_schema_valid
AND snapshot_as_of_defined
AND required_source_artifacts_accounted_for
AND tool_failure_states_preserved
AND metric_denominators_available
AND canonical_finding_mapping_consistent
AND no raw secrets/PII in distributed projections
```

If any check fails, the report may still be shared marked **PARTIAL/INCONCLUSIVE** when early visibility is needed, but never as evidence that security requirements passed.

## 14. Transparent SQL Examples for Computing Metrics

### 14.1. Illustrative Schema

Assume normalized reporting tables exist:

```sql
-- Illustrative reporting schema; not a schema from any scanner.
CREATE TABLE scan_runs (
    run_id TEXT PRIMARY KEY,
    asset_id TEXT NOT NULL,
    tool TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    execution_state TEXT NOT NULL,
    source_commit TEXT,
    artifact_digest TEXT,
    scan_policy_revision TEXT NOT NULL
);

CREATE TABLE canonical_findings (
    finding_id TEXT PRIMARY KEY,
    asset_id TEXT NOT NULL,
    risk TEXT NOT NULL,
    current_state TEXT NOT NULL,
    confirmed_at TIMESTAMPTZ,
    verified_fixed_at TIMESTAMPTZ,
    due_at TIMESTAMPTZ,
    owner_team TEXT
);

CREATE TABLE required_scenarios (
    policy_revision TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    scenario_id TEXT NOT NULL,
    PRIMARY KEY (policy_revision, asset_id, scenario_id)
);

CREATE TABLE scenario_evidence (
    run_id TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    scenario_id TEXT NOT NULL,
    identity_verified BOOLEAN NOT NULL,
    preconditions_verified BOOLEAN NOT NULL,
    assertions_verified BOOLEAN NOT NULL,
    PRIMARY KEY (run_id, scenario_id)
);
```

This is a **sample PostgreSQL schema** to clarify metric formulas. A production platform would also need tables for assets, raw alerts, mappings, lifecycle transitions, exceptions, roles, immutable snapshots, versioning, and authorization. Do not deploy this toy schema directly as a complete production system.

### 14.2. Computing Scan Completion Rate

```sql
SELECT
    COUNT(*) AS total_runs,
    COUNT(*) FILTER (
        WHERE execution_state = 'completed'
    ) AS completed_runs,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE execution_state = 'completed'
        ) / NULLIF(COUNT(*), 0),
        1
    ) AS completion_pct
FROM scan_runs
WHERE started_at >= TIMESTAMPTZ '2026-11-30 00:00:00+00'
  AND started_at <  TIMESTAMPTZ '2026-12-07 00:00:00+00';
```

If `completion_pct` returns `NULL` because zero runs occurred, report **N/A / no scheduled runs**, never `100%`. This query only measures `execution_state`; it **measures neither scan coverage nor finding risk**.

### 14.3. Computing Verified Scenarios for a Run

```sql
SELECT
    r.asset_id,
    r.policy_revision,
    COUNT(*) AS required_count,
    COUNT(*) FILTER (
        WHERE EXISTS (
            SELECT 1
            FROM scenario_evidence e
            WHERE e.run_id = 'RUN-042'
              AND e.asset_id = r.asset_id
              AND e.scenario_id = r.scenario_id
              AND e.identity_verified
              AND e.preconditions_verified
              AND e.assertions_verified
        )
    ) AS verified_count
FROM required_scenarios r
WHERE r.policy_revision = 'scope-v3'
  AND r.asset_id = 'learning-api'
GROUP BY r.asset_id, r.policy_revision;
```

**Warning:** this query assumes `RUN-042` genuinely corresponds to the target asset/policy revision and that `scenario_evidence` is trustworthy. Production queries should join `scan_runs` and validate origin/environment, execution completion, time window, and deduplication—otherwise a stale or canceled run can inflate coverage.

### 14.4. Computing Overdue Confirmed Unresolved Findings

```sql
SELECT
    owner_team,
    risk,
    COUNT(*) AS overdue_confirmed_unresolved
FROM canonical_findings
WHERE confirmed_at IS NOT NULL
  AND current_state IN ('confirmed', 'assigned',
                        'fix_proposed', 'retest_pending',
                        'accepted_risk')
  AND due_at < TIMESTAMPTZ '2026-12-07 12:00:00+00'
  AND verified_fixed_at IS NULL
GROUP BY owner_team, risk
ORDER BY owner_team, risk;
```

This query computes a **simple snapshot over current state**, not a strict point-in-time historical reconstruction. If a table only stores mutable current state and reports must reproduce historical cutoffs, query **state transition/event logs evaluated as of `as_of_at`**. Approved exceptions do not necessarily erase due dates; display approval authority, rationale, and expiration separately.

### 14.5. Preventing Double-Counts Across Multiple Scanners

Incorrect:

```sql
SELECT COUNT(*) FROM raw_alerts;
-- This counts raw alerts, not canonical security findings.
```

Correct for counting canonical findings:

```sql
SELECT COUNT(*)
FROM canonical_findings
WHERE confirmed_at IS NOT NULL
  AND current_state IN ('confirmed', 'assigned',
                        'fix_proposed', 'retest_pending',
                        'accepted_risk');
```

State filters must match your **organization's chosen lifecycle workflow**. Reopened findings must be counted if unresolved; accepted risks may remain in open exposure counts, yet must never count as verified fixed. Where team-based access controls apply, enforce authorization predicates directly in queries rather than trusting client-supplied filters.

### 14.6. Why You Should Not Compute p95 Over Two Findings

Percentiles describe distributions, yet small sample sizes produce noisy numbers. Whenever p95 or p90 is reported, also display `n`, start/end dates, outlier handling, and open unresolved items. Saying “p95 time to verified fix = 4 days” across just **2 findings** is highly misleading; list the two individual observations alongside the open backlog instead.

## 15. Validating Metrics and Detecting False Green Reports

### 15.1. Data-Quality Ruleset

A report can look cleanly formatted yet remain factually wrong due to bad inputs. Check before publishing:

| Rule | Violation Example | Handling |
| --- | --- | --- |
| Unique scan run ID | Webhook retry creates 2 duplicate run rows | Deduplicate/quarantine |
| Non-empty tool version and policy revision | Unknown which query pack executed | Mark provenance gap |
| Scope matches asset | ZAP report from staging A tagged to asset B | Quarantine and fix mapping |
| Job completion matches sub-tasks | Crawler finished, active scan canceled | Mark execution partial |
| Valid finding mappings | Alert A mapped to 2 canonical findings without review | Reconcile mapping |
| Explicit due-date timezone | Date says only `12/07` | Do not mark overdue until normalized |
| Verified fix has evidence | Ticket closed at PR merge without deploy/retest | Keep in retest pending |
| Coverage denominator backed by policy | Only counts discovered URLs | Mark coverage N/A/unknown |
| Test identity verified | ZAP 200 returned from login page | Auth not verified |
| Risk acceptance has approver/expiry | “Accepted forever” with no owner | Escalate |
| Reproducible snapshot | Rerunning yesterday's report yields different numbers | Pin event watermark/policy version |
| Access controls intact | Raw SARIF link readable without auth | Block publication and fix |

### 15.2. Unit Tests for Metric Edge Cases

Every metric calculation function should have unit tests covering:

1. **Denominator = 0:** returns `N/A`, never unconditionally 0% or 100%.
2. One finding linked to two tool alerts counts as one canonical finding.
3. A canceled run with an output file does not count as completed.
4. ZAP returning `200` on a guest/login page does not count as authenticated verification.
5. A finding verified fixed **after** its due date does not count as on-time.
6. An `accepted risk` finding does not count as verified fixed.
7. Reopening a finding preserves its prior closure history.
8. Runs ingested after the reporting watermark go to the next window or a versioned restatement.
9. Window start/end boundaries do not double-count the same event across two periods.
10. Scanner rule/version changes flag trends as non-comparable.
11. SAST scanned file counts dropping by 30% trigger a coverage flag.
12. Raw alerts sharing a fingerprint yet having distinct root causes are not merged blindly.

### 15.3. Tabular Calculation Sanity Check

Given:

| Run | Planned? | Execution | Auth valid? | Verified scenarios |
| --- | --- | --- | --- | ---: |
| R1 | Yes | completed | Yes | 8 |
| R2 | Yes | completed | No | 0 |
| R3 | Yes | partial | Yes in first half | 3 |
| R4 | Yes | tool_error | Unknown | 0 |

If policy requires 12 scenarios, you cannot add `8 + 0 + 3 = 11` and claim `11/12` verified coverage for **one release** unless the scenarios in R1 and R3 are distinct, target the exact same source/build/policy, and **R3's per-scenario evidence is independently valid**. Track a deduplicated set of verified scenario IDs rather than summing counts across attempts blindly. Here execution completion = `2/4 = 50%`, which does not directly measure security assurance.

### 15.4. Count Invariants

Simple sanity checks:

```text
0 <= completed_runs <= planned_runs
0 <= verified_required_scenarios <= required_scenarios
0 <= reviewed_alerts <= alerts_requiring_review
0 <= on_time_verified_fixes <= due_findings_in_cohort

Every canonical finding:
  has exactly one lifecycle current state in a given snapshot
  has a stable finding ID
  has owner or explicit unassigned reason
  preserves raw evidence relationships
```

These invariants alone are **insufficient**: an artificially shrunk denominator still satisfies every inequality. Cross-check against the asset inventory, policy, and trend annotations.

### 15.5. Late-Arriving Data and Report Restatements

Suppose AppSec confirms a finding on December 8 from a scan run belonging to the window ending December 7. Depending on your contract:

- **Finding first-observed cohort:** belongs to the previous period.
- **Confirmed-in-period events:** belongs to the next period.
- **Open confirmed snapshot as of Dec 7:** cannot retroactively show confirmed at cutoff unless restatement policies allow versioned re-publication.

Choose and document **as-observed**, **as-confirmed**, and **as-of** policies explicitly. When restating a report, increment `report_version` and record the reason rather than silently mutating historical dashboards.

### 15.6. Explicit Controls When Sources Are Missing

Do not hide missing scan data:

```text
Report status: PARTIAL
Missing source: CodeQL Java analysis on asset learning-admin
Cause: database extraction error
Affected metrics: confirmed findings trend, SAST coverage
Unaffected subset: reviewed findings on other assets
Owner: AppSec tooling
ETA: not asserted without an approved plan
```

A partial report can help management allocate resources to fix tooling, yet **missing controls must never be marked as passing**.

## 16. Designing Charts for Each Audience

### 16.1. Dashboards Should Not Repeat Identical Charts

| Audience | Useful Visualization | Prevent Misinterpretation By |
| --- | --- | --- |
| Developer | Work queue by due date and status | Linking directly to fixes/PRs/tests |
| Developer | Age distribution of team findings | Surfacing outliers and unresolved items first |
| AppSec | Confirmed open vs. verified fixed trend | Pairing with scanner coverage and version changes |
| AppSec | Tool completion + auth coverage | Separate axes/units; never sum them |
| AppSec | Triage states and reviewed FP share | Showing sample `n` and review coverage |
| Management | Critical asset exposure trend | Showing `as_of`, cohort, and hard blockers |
| Management | Overdue items by priority/service | Highlighting owner and needed decision |
| Management | Verified coverage and confidence | Calling out missing evidence explicitly |

An attractive chart lacking **denominators, timestamps, and scope** easily misleads readers. When data quality degrades, display **not comparable / incomplete** text flags prominently rather than relying on color alone.

### 16.2. Trend and Annotation Example

Assuming a constant cohort of 10 assets:

| Week | Confirmed open | Verified fixed in week | Asset coverage | Authenticated DAST coverage | Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| W1 | 8 | 2 | 90% | 80% | Ruleset R1 |
| W2 | 6 | 3 | 90% | 80% | Ruleset R1; comparable |
| W3 | 4 | 1 | 60% | 35% | Runner/ZAP auth failure |

**Never conclude W3 was the healthiest week** merely because confirmed open dropped to 4; plunging coverage can delay finding confirmation and blind the pipeline. Explain why counts moved and verify whether open items were genuinely closed, accepted, or merely truncated by failed scans.

### 16.3. Never Collapse Status into Color Alone

| Status | Displayed Meaning |
| --- | --- |
| PASS | Controls/coverage satisfied within scope; no confirmed blockers |
| FAIL | Confirmed blocker exists under release policy |
| INCONCLUSIVE | Incomplete scan, missing auth/data/scope/evidence |
| NOT COMPARABLE | Baseline, ruleset, scope, or cohort changed |
| APPROVED EXCEPTION | Risk remains open under a valid time-bounded decision |

An exception must never look identical to **Verified fixed**. An `accepted risk` finding is not “fixed.”

### 16.4. Drilling Down from Summary to Evidence

```text
Management card: 2 High overdue
    -> Security filtered list (exact same cohort/as-of)
       -> FIND-017, FIND-020
          -> Developer ticket, fix PR, retest criteria
             -> Authorized evidence references (redacted)
```

At every tier, totals must **reconcile** with the parent view once identical permissions and filters are applied. If a manager sees org-wide numbers while a developer sees only one service, differences must be labeled clearly as **access scope**, not arbitrary discrepancies.

### 16.5. State Data Uncertainty in Plain Words

Example:

> “BOLA risk trends are not comparable because authenticated DAST coverage dropped from 80% to 35% during the period; testing must be restored before concluding whether fewer findings reflect actual risk reduction.”

Clear phrasing like this helps both AppSec and management avoid falsely declaring “security improved” from incomplete trends.

## 17. End-to-End Case Study: One Week of Scans, Three Distinct Reports

### 17.1. Simulated Reporting Period Data

The `Learning Platform` engineering group owns 10 assets marked critical in the inventory. A seven-day reporting window closes at `2026-12-07T00:00:00Z`, with the report snapshot frozen at `2026-12-07T12:00:00Z`.

During the week:

- **10 planned scan runs:** **8 completed**, 1 partial, and 1 tool error.
- **8/10 critical assets** have qualifying scan evidence.
- Policy requires **20 authenticated DAST scenarios**, but only **10 were verified** due to unstable ZAP sessions on several routes.
- Scanners produced **15 raw alerts**: 6 Semgrep, 5 CodeQL, 4 ZAP.
- Reviewers evaluated **13/15** alerts; 2 remain pending review.
- Among the 13 reviewed alerts: 4 false positives (FP) and 9 true-positive (TP) alert observations.
- Among those 9 TP alerts: 3 are **duplicated evidence** mapped to shared root causes, yielding **6 canonical confirmed findings**.
- All 6 confirmed findings are currently unresolved: **2 High, 3 Medium, 1 Low**.
- Two High findings have exceeded their due dates under the illustrative internal policy.
- One approved exception is expiring soon and requires review.

**All numbers are simulated.** Do not treat them as real findings from any repository or live application.

### 17.2. Careful Calculations

| Metric | Formula | Value |
| --- | --- | ---: |
| Scan execution completion | `8/10` | **80%** |
| Asset scan coverage | `8/10` | **80%** |
| Verified authenticated DAST coverage | `10/20` | **50%** |
| Raw-alert triage completion | `13/15` | **86.7%** |
| Observed FP proportion of reviewed alerts | `4/13` | **30.8%** |
| Observed precision of reviewed alerts | `9/13` | **69.2%** |
| Canonical confirmed unresolved findings | `9 TP alert observations - 3 mapped duplicates` | **6** |
| Confirmed High overdue | `2/2 High in example` | **100% of current High items**, not all findings |

Subtracting `9 - 3 = 6` **only works in this worked example because duplicate mappings are already known**. In production systems, canonical counts must come from explicit mapping tables and root-cause triage, never by blindly subtracting raw counts.

### 17.3. Developer View

```text
Team: backend-learning
Build: staging artifact B

Action items:
  FIND-017 | High | Object ownership check missing
    Owner: Backend A
    Action: Add owner/tenant constraint and A/B tests
    Status: Assigned; overdue

  FIND-018 | Medium | Unsafe query concatenation
    Owner: Backend B
    Evidence: Semgrep + CodeQL mapped to one root cause
    Action: Parameterize query and add regression test
    Status: Fix proposed

  GAP-004 | Coverage | ZAP loses authenticated session
    Owner: QA + AppSec
    Action: Verify session control and rerun grade scenarios
    Status: Inconclusive
```

In this view, **code, tests, and concrete actions** take priority over org-wide FP rates.

### 17.4. AppSec View

```text
Risk:
  Confirmed open: 6 (2 High, 3 Medium, 1 Low)
  High overdue: 2
  Pending triage: 2 alerts
  Approved exceptions expiring soon: 1

Assurance:
  Asset coverage: 8/10 (80%)
  Scan completion: 8/10 (80%)
  Authenticated DAST verified: 10/20 (50%)
  Missing: 10 required authenticated scenarios

Detection quality (reviewed-alert cohort only):
  Triage completion: 13/15 (86.7%)
  FP proportion: 4/13 (30.8%)
  Canonical findings: 6 after dedup of 9 TP observations

Recommended AppSec actions:
  Verify outstanding BOLA fixes and due dates
  Repair DAST authentication and rerun missing scenarios
  Review pending alerts and expiring exception
  Validate tool/ruleset/source provenance before trends
```

Never cite `69.2% observed precision` as “detector recall is 69.2%.” Recall requires separate ground truth.

### 17.5. Management View

```text
Situation:
  Two confirmed High findings are overdue on assets
  considered important to the learning platform.

Assurance confidence:
  Incomplete. Half of required authenticated DAST scenarios
  have been verified in the reporting period.

Decisions:
  1. Prioritize owners to address overdue High findings.
  2. Reserve QA/AppSec capacity to restore missing API coverage.
  3. Review one risk exception before expiry.

Next evidence:
  Verified remediation on matching deployment artifact;
  updated coverage metrics from completed authorized runs.
```

Never assert that production was breached or real data leaked because **simulated data does not support that claim**. Use staging findings to prioritize further verification where appropriate.

### 17.6. Why Three Views Cannot Pick Three Different Denominators

If Developers see 6 canonical findings while AppSec tracks 9 true-positive alert observations, both numbers can be **accurate** because they measure different units. However, Management must not cherry-pick “9 vulnerabilities” just to dramatize severity; it must use canonical confirmed findings and explain how they relate to raw alerts. Every view must display **precise labels**.

### 17.7. When Coverage Drops Next Period

Suppose raw High alerts drop from 5 to 2 next week, while ZAP authenticated coverage falls from 50% to 20% and the CodeQL database misses a module. When asked “are we safer now?”, the answer must be:

**Insufficient evidence to compare.** Keep existing confirmed unresolved findings open rather than auto-closing findings absent from incomplete scans. Prioritize restoring coverage and comparing across equivalent cohorts.

### 17.8. Handling Exceptions

An internal-only Medium API finding holds an approved exception until `2027-01-15`, backed by a compensating control and owner. In the Management report:

- Highlight the decision needed before expiration.
- State the remaining risk, scope, and how the compensating control is checked.
- Never include exceptions in verified fixes.
- Reopen the decision workflow if the exception expires or conditions change.

In the Developer report, the finding retains its owner and fix plan; do not delete it simply because it was temporarily accepted.

## 18. Report Design Exercises and Guided Answers

### Exercise 1 – Three Tools Flag the Same Bug

Semgrep, CodeQL, and an API test all provide evidence of the exact same SQL injection root cause in one repository method.

**Question:** How should raw alerts and canonical findings be counted?

**Answer:** Store all 3 evidence observations, but count only **1 canonical finding** once a reviewer confirms the shared root cause. Link all evidence to one ticket; never auto-merge if they turn out to be independent defects.

### Exercise 2 – 0 Findings After ZAP Loses Auth

ZAP completes its run on schedule, yet `/api/me` redirects to the login page during the second half; no new alerts appear.

**Question:** How should the reports handle this?

**Answer:** The AppSec report must flag missing authenticated coverage and mark unverified scenarios **INCONCLUSIVE**. Management reports an assurance gap; Developer/QA receives an action item to repair session handling. Never declare the app clean.

### Exercise 3 – Changing Denominator

Week A has 12 confirmed findings across 6 assets; Week B has 10 findings across 3 assets.

**Question:** Can we claim risk dropped?

**Answer:** Do not conclude “risk decreased.” The evaluated assets and denominator changed; analyze a fixed cohort, severity breakdown, coverage, remediation state, and tool versions.

### Exercise 4 – FP Rate Before Full Review

Out of 100 alerts, reviewers inspected 20: 5 FP, 15 TP; 80 alerts remain unreviewed.

**Question:** What is the accurate FP metric?

**Answer:** Observed FP proportion **within the 20 reviewed alerts** = 25%, observed precision = 75%. Review coverage = 20%. Never claim 75% precision across all 100 alerts if selection bias exists.

### Exercise 5 – Developer and AppSec Disagree on Severity

CodeQL labels an alert High; AppSec notes it sits on an internal staging asset behind compensating controls.

**Question:** How is priority decided?

**Answer:** Tool severity is one signal, whereas policy-based **risk priority** considers impact, reachability, exposure, and evidence. Record the reviewer and rationale without automatically downgrading just because “it was found on staging”; if production deployment differs, verify production separately.

### Exercise 6 – Computing Coverage Rates

30 scenarios are required. 18 were imported via OpenAPI, 12 received HTTP requests, and 9 passed valid auth/preconditions/assertions.

**Question:** What is the coverage rate?

**Answer:** Verified coverage = `9/30 = 30%`. Import coverage is `18/30 = 60%` and reached coverage is `12/30 = 40%` provided IDs are unique and clearly defined. Never collapse them into “60% security coverage.”

### Exercise 7 – Zero Denominator

Zero qualifying scan runs were scheduled during the period.

**Question:** What is the completion rate?

**Answer:** Completion rate is `N/A`, noting that no runs were planned. Never report 100% or claim zero vulnerabilities exist.

### Exercise 8 – Fix Merged, Not Yet Deployed

A developer merges a PR fixing a BOLA defect, while ZAP scans the older container image.

**Question:** How should each view display this?

**Answer:** Developer view shows `Fix merged / Retest pending`; AppSec continues marking it not verified fixed on the target; Management cannot claim production risk dropped without deploy and retest evidence.

### Exercise 9 – Overdue Remediations

10 High findings are due during the period: 7 are verified fixed on time, 2 verified late, and 1 remains open.

**Question:** What is the on-time rate?

**Answer:** On-time verified remediation = `7/10 = 70%`. One open item and two late fixes fall into the remaining 30%. Never count exceptions as fixes.

### Exercise 10 – Open Findings and MTTR

Three trivial fixes close quickly in the period while 12 High findings remain unresolved for months.

**Question:** Why is closed-ticket MTTR misleading?

**Answer:** The median time-to-fix of **3 closed issues** does not represent the open backlog; report `n = 3` alongside age buckets for the 12 unresolved items and overdue counts. Survival analysis may be applied where appropriate if data and methodology support it.

### Exercise 11 – CodeQL Query Pack Update

Findings jump 30% immediately after upgrading the query pack, with unchanged source code.

**Question:** How should trends interpret this?

**Answer:** Annotate the rule/query change and compare old vs. new packs against the same source/database if compatible; do not automatically conclude code quality worsened.

### Exercise 12 – Report Exposes a Cookie

A raw ZAP request contains `Cookie: session=...` and the developer dashboard renders the full header.

**Question:** What must happen?

**Answer:** Block publication/sharing, redact the credential, review audit logs and retention, and restrict evidence permissions. Never dump unfiltered HTTP histories into general reports.

### Exercise 13 – Management Wants a Single Security Score

A Critical system has a confirmed BOLA flaw while every other KPI is high.

**Question:** Should a high average pass the gate?

**Answer:** Never let an average score override a hard blocker. Report a hard FAIL status, verified coverage, exposure, and remediation owner; keep any composite score strictly secondary with a published definition.

### Exercise 14 – Two Reports Taken at Different Times

Developers mark a finding verified fixed at 14:00, while Management's snapshot as of 12:00 still shows it open.

**Question:** Is the data broken?

**Answer:** Both can be right because they reflect different snapshots. Display `as_of` and event versions, refresh on schedule, or link clearly to live lifecycle state without silently altering past snapshots.

### Exercise 15 – A PR Edits Scan Policy

A PR modifies production excludes or drops the entire API module from Semgrep to reduce alerts.

**Question:** How should CI/CD treat the green build?

**Answer:** Required policies must be trusted and protected; treat unauthorized edits as a policy/scope integrity failure and never treat the resulting green scan as release sign-off.

### Exercise 16 – Why Doesn't Management Need Raw Payloads?

Management asks what risk remains and what resources are required.

**Question:** What should they receive instead?

**Answer:** Provide impact, confidence, coverage, owner, timeline, and decision requests. Raw HTTP captures and exploit payloads risk leaking secrets; grant raw access only when explicitly justified and authorized.

### Exercise 17 – Output File Exists Despite CodeQL Extraction Error

The pipeline produces an empty SARIF file and CI marks the job successful.

**Question:** Does this count toward coverage?

**Answer:** This is an execution/provenance gap. Check database extraction and query completion; do not count the asset as validly scanned and never treat an empty SARIF file as “0 verified security findings.”

### Exercise 18 – Reopen After Verified Fix

A finding verified fixed 45 days ago reappears with the exact same root cause.

**Question:** Should we file a brand-new unrelated ticket?

**Answer:** Link it back to the canonical finding as `reopened` or a policy-defined recurrence, retaining fix/retest history and recording its effect on cohort/window reopen rates. Never open an unrelated ticket merely to artificially suppress reopen metrics.

### Exercise 19 – API Returns 403 When Student A Accesses B

A report claims “BOLA PASS,” yet shows no evidence that Student B can read Student B's own record.

**Question:** Why is that inconclusive?

**Answer:** It lacks a positive control; the resource might not exist or the session could be invalid. AppSec logs a coverage gap; Developer/QA seeds valid fixtures and retests before concluding.

### Exercise 20 – Alerts Drop After Adding Exclusions

AppSec excludes a directory containing production code, and dashboards celebrate a 50% drop in High alerts.

**Question:** How should this trend be labeled?

**Answer:** Mark the trend non-comparable with reduced scope coverage. Review rule coverage, exclusion rationale, and compensating controls—and never call this remediation.

## 19. Implementing Reporting Across Maturity Stages

### 19.1. Stage 1 – Standardize Definitions Before Buying Big Dashboards

Before picking a BI tool, align on:

1. Asset inventory and owners.
2. One canonical finding workflow and triage status model.
3. A metric dictionary (numerators, denominators, timestamps, data types).
4. How to distinguish completed, partial, canceled, and tool_error runs.
5. Mandatory coverage requirements per asset, method, and role.
6. How source builds and tool/ruleset/config versions are attached.
7. Three lightweight report templates in Markdown or your issue tracker.
8. Redaction policies and role-based viewing permissions.

If teams still mean different things by “closed,” buying a flashy dashboard only **spreads confusion faster**.

### 19.2. Stage 2 – Automate Ingestion with Guardrails

Connect Semgrep, CodeQL, and ZAP artifacts into a normalized pipeline:

```text
tool artifact
  -> schema validation
  -> run identity / provenance validation
  -> source alert ingestion (idempotent)
  -> canonical finding mapping
  -> reviewer workflow
  -> versioned report snapshot
```

Store raw artifact provenance without exposing sensitive payloads in general views. To catch silent data loss, monitor artifact counts, import errors, mapping failures, and parser versions.

### 19.3. Stage 3 – Measure Coverage and Verification

Once ingestion stabilizes:

- Define route/method/role/scenario inventories for critical services.
- Record identities, preconditions, assertions, and artifact digests.
- Separate “discovered URLs” from “verified scenarios.”
- Require reviewer sign-off on finding closure backed by retest evidence.
- Deliver per-service reports for Developers and cohort dashboards for AppSec/Management.
- Test API authorization and export permissions.

### 19.4. Stage 4 – Manage by Risk and Control Effectiveness

Only when data quality is trustworthy should trends drive decisions:

- Analyze risk backlogs and exposure on critical assets.
- Optimize latency from confirmation to verified fix.
- Prioritize rule tuning based on triage cost and false-positive noise.
- Identify recurring control gaps caused by broken auth, fixtures, or test environments.
- Balance engineering investment across fixes, test coverage, and tooling.
- Track expiring exceptions and waivers rigorously.

Never set a raw target to “cut finding counts as fast as possible”: that incentivizes alert suppression, skipped scans, and closing tickets without retesting.

### 19.5. Metric Owners Are Not Remediation Owners

| Role | Responsibility |
| --- | --- |
| **Metric steward** | Protect definitions, schemas, cohorts, and data-quality checks |
| **Scan/tool owner** | Ensure Semgrep/CodeQL/ZAP jobs run with valid configs and complete cleanly |
| **AppSec reviewer** | Perform triage, deduplication, risk classification, evidence checks, and closures |
| **Service owner** | Accept assignment and fix underlying root causes |
| **Platform/Data owner** | Maintain ingestion, data quality, RBAC, and retention |
| **Risk owner/approver** | Approve/reject exceptions under governance without altering raw data |
| **Report consumer** | Interpret metrics accurately and act on missing decisions |

In smaller teams one person may wear multiple hats, yet accountability and approval separation must remain explicit. Above all, **the person requesting an exception** must never unilaterally approve their own exception.

### 19.6. Periodic Metric Reviews

Whenever modifying a metric:

1. Document the rationale and business question.
2. Update the formula, denominator, and metric version.
3. Add unit tests for the updated logic.
4. Assess historical trend impact, using either backfills or explicit trend-break annotations.
5. Review with Developer, AppSec, and Management representatives.
6. Publish release notes for readers.

Never silently redefine “verified fix” as “merged PR” merely because merge timestamps are easier to query. Those two events carry vastly different levels of assurance.

## 20. Pre-Publication Checklist for All Three Reports

### 20.1. Input and Denominator Checks

- [ ] Asset inventory and owners/teams come from an approved source.
- [ ] Source commit, artifact digest, and environment are recorded accurately.
- [ ] Tool versions and ruleset/query pack/scan policy revisions are present.
- [ ] Semgrep/CodeQL/ZAP runs carry independent execution states.
- [ ] Artifact file existence is never equated with scan completion.
- [ ] Raw alerts and canonical findings maintain distinct identifiers.
- [ ] Deduplication mappings are reviewer-verified or clearly marked pending.
- [ ] FP, confirmed, candidate, and not-applicable findings are kept separate.
- [ ] Accepted-risk findings not yet verified fixed are not counted as fixed.
- [ ] Asset cohorts and eligibility criteria remain fixed over the period.
- [ ] DAST route/method/role/fixture scenarios use an approved denominator.
- [ ] Authentication/sessions and preconditions are verified for DAST.
- [ ] HTTP 302 login redirects or expired-token 401s never count as authorization PASS.
- [ ] Scope exclusions state rationale, owner, and alternative evidence where needed.
- [ ] Missing, late, or stale sources carry explicit flags and remediation owners.
- [ ] Window start/end, timezone, and `as_of` timestamp are explicitly displayed.
- [ ] Every metric states its name, unit, numerator/denominator, version, and source.

### 20.2. Developer Report Checks

- [ ] Displays only findings belonging to authorized repositories, services, and teams.
- [ ] Every item has a unique finding ID and ticket link.
- [ ] Risk priority, status, owner, and due date are clear.
- [ ] Source location or API route is specific enough for triage.
- [ ] Evidence summary omits secrets, raw tokens, and PII.
- [ ] Root cause hypothesis, fix guidance, and regression test expectations are included.
- [ ] Exact build/source version for reproduction is specified.
- [ ] `Fix merged` is clearly separated from `Retest pending` and `Verified fixed`.
- [ ] Tool failures and coverage gaps are routed as tooling/test tasks rather than code bugs.
- [ ] Findings sharing a root cause do not spawn duplicate tickets.
- [ ] Retest acceptance criteria and verifying owner are explicit.

### 20.3. AppSec Report Checks

- [ ] Includes a risk register segmented by asset criticality, severity, owner, and status.
- [ ] Distinguishes candidate, FP, confirmed, and accepted-risk items by cohort.
- [ ] Reports review coverage and observed FP/precision strictly on the reviewed sample.
- [ ] Never infers recall from alert counts lacking ground truth.
- [ ] Tracks scan completion, partial, canceled, and error counts per tool.
- [ ] Shows SAST file/module coverage and DAST authenticated scenario coverage.
- [ ] Checks for stale builds, databases, rulesets, or scan policies.
- [ ] Tracks overdue items, time to verified fix, unresolved age, and reopens.
- [ ] Surfaces expiring exceptions and compensating control verification evidence.
- [ ] Annotates non-comparable trends caused by coverage or ruleset shifts.
- [ ] Maintains a backlog for rule tuning and automation reliability fixes.
- [ ] Supports reproducing numbers from versioned snapshots.

### 20.4. Management Report Checks

- [ ] Highlights top risks and affected critical assets.
- [ ] Distinguishes staging-confirmed findings from established production exposure.
- [ ] States confidence/coverage limits without concealing missing evidence.
- [ ] Presents trends over comparable cohorts, calling out non-comparable periods explicitly.
- [ ] Tracks verified remediation progress rather than mere ticket closures.
- [ ] Never allows composite scores to mask hard blockers.
- [ ] Includes concrete decision requests, owners/approvers, and review dates.
- [ ] Lists exceptions requiring renewal along with residual risk.
- [ ] Contains zero raw payloads, tokens, or personal data.
- [ ] Provides role-restricted drill-down links when deeper inspection is required.

### 20.5. Security and Auditability Checks

- [ ] Every report API enforces authentication and object/tenant authorization.
- [ ] Downloads/exports apply identical access controls as interactive views.
- [ ] Raw evidence resides in access-controlled storage with enforced TTL/retention.
- [ ] Cookies, Authorization headers, and private keys are redacted prior to ingestion/reporting.
- [ ] CSV formula injection protections and proper output encoding are enforced.
- [ ] Untrusted alert text cannot execute as HTML, script, or commands.
- [ ] Audit logs track report access and risk-acceptance decisions.
- [ ] Reports cannot be silently altered or mixed across snapshots without versioning.
- [ ] Metadata and lifecycle updates follow documented change processes.
- [ ] A named steward verifies data quality prior to distribution.

## 21. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sending raw SARIF to management | Too granular, easily misread, leaks details | Executive narrative with permissioned drill-down |
| Sending only a security score to developers | No clue what or where to fix | Actionable work queue with root causes and tests |
| Counting duplicate Semgrep and CodeQL alerts twice | Inflated backlog, skewed SLA metrics | Canonical findings and evidence mappings |
| Disabling rules to “reduce Highs” | Masks real risk, breaks comparability | Versioned rule tuning backed by evidence |
| Counting untriaged alerts as confirmed | Overstates verified risk | Separate candidate and confirmed cohorts |
| Counting accepted risk as fixed | False claims of risk reduction | Track residual exposure separately |
| Closing tickets on PR merge without retest | Fix may fail or never reach deployment | Require verified closure on matching artifact |
| Defaulting missing data to zero | False green dashboards | Report `N/A`, `incomplete`, or `INCONCLUSIVE` |
| Mixing newly onboarded assets into old trends | Simpson's paradox / cohort bias | Track fixed cohorts or annotate shifts |
| Measuring closed-finding MTTR alone | Ignores aging open backlog | Report open age, overdue items, and cohorts |
| Scanning only the login page | Misses business authorization checks | Build an authenticated scenario matrix |
| Omitting query pack versions | Unexplained finding drift | Pin and log ruleset versions |
| Unchecked access on evidence links | Exposes source code, tokens, or PII | End-to-end object-level authorization |
| Rendering raw scanner HTML in portals | XSS or injection vulnerabilities | Treat as untrusted data and encode safely |
| Silently altering denominators | Historical KPIs become irreproducible | Version metrics, changelogs, and snapshots |
| Mixing staging and production evidence | Wrong conclusions on production exposure | Enforce strict deployment identity tracking |
| Counting scan runs instead of coverage | Unknown whether controls were actually tested | Report coverage, execution health, and findings |
| Showing traffic-light colors with no actions | Stalled decision-making | Add owners, due dates, and required next evidence |

An organization can begin with a single Markdown report generated from normalized evidence rather than building an elaborate BI platform right away. **The core value lies in enabling evidence-backed decisions**, not the visualization framework itself.

## 22. Workshop: Build Three Reports from One Dataset

### 22.1. Practice Dataset

Use the following **simulated dataset**; do not interpret it as results from any real repository or scanner:

```yaml
reporting_exercise:
  window_start: "2026-11-30T00:00:00Z"
  window_end_exclusive: "2026-12-07T00:00:00Z"
  as_of_at: "2026-12-07T12:00:00Z"
  metrics_version: "metrics-v1"
  assets:
    critical_eligible: 10
    with_qualifying_scan_evidence: 8
  runs:
    planned: 10
    completed: 8
    partial: 1
    tool_error: 1
  dast:
    required_authenticated_scenarios: 20
    verified_authenticated_scenarios: 10
  raw_alerts:
    total: 15
    reviewed: 13
    false_positive_in_reviewed: 4
    true_positive_observations_in_reviewed: 9
    mapped_duplicate_tp_observations: 3
  confirmed_open_findings:
    total: 6
    high: 2
    medium: 3
    low: 1
    high_overdue: 2
  risk_exceptions:
    expiring_soon: 1
```

### 22.2. Task A – Compute Metrics

Calculate **asset scan coverage**, **scan execution completion**, **authenticated scenario coverage**, **triage completion**, FP proportion and precision **within the reviewed subset**, and canonical confirmed findings.

| Metric | Calculation | Result |
| --- | --- | ---: |
| Asset coverage | `8/10` | **80%** |
| Execution completion | `8/10` | **80%** |
| Authenticated verified coverage | `10/20` | **50%** |
| Raw-alert triage completion | `13/15` | **86.7%** |
| Observed FP proportion (reviewed only) | `4/13` | **30.8%** |
| Observed precision (reviewed only) | `9/13` | **69.2%** |
| Confirmed canonical findings | Map 9 TP observations minus 3 evidence duplicates | **6** |

**Note:** Subtracting `9 - 3` only applies to this illustrative mapping where 3 duplicate observations are already known; production pipelines require explicit raw-alert-to-root-cause mapping records. Never extrapolate recall from reviewed alerts alone.

### 22.3. Task B – Developer Action Report

Construct a work-queue table with columns `finding_id`, `repo/service`, `source location`, `risk`, `owner`, `status`, `due_at`, `action`, and `retest criteria`. At least one row must demonstrate Semgrep and CodeQL flagging **the same root cause**, tracked under a single ticket.

**Passing criteria:** every row defines a concrete fix action, safe evidence references, and clear verification criteria for closing as verified fixed. Candidate alerts or tool errors must never be silently promoted to confirmed findings.

### 22.4. Task C – AppSec Risk & Quality Report

Compile a summary containing:
- 6 confirmed open findings segmented by risk and asset criticality.
- 2 overdue High findings with assigned owners.
- 8/10 scans completed; 1 partial; 1 tool error.
- 10/20 authenticated DAST scenarios verified.
- 13/15 raw alerts triaged; 2 pending.
- 4 FP / 13 reviewed, 9 TP observations, and 6 canonical confirmed findings.
- 1 exception expiring soon.
- Coverage gaps, scanner limitations, and follow-up owners.

**Passing criteria:** never combine `8 completed runs` with `10 verified scenarios` into one “total checks passed” metric. Never misrepresent reviewed-subset precision as scanner recall.

### 22.5. Task D – Management Decision Report

Keep within one page:
1. Summarize the 2 overdue confirmed High findings and the verified scope.
2. State the confidence limitation: authenticated coverage is only 50%.
3. Request concrete decisions: allocate fix capacity, restore coverage, review the expiring exception.
4. Attach owners, review dates, and verification criteria for each decision.
5. Exclude raw payloads, tokens, source dumps, and real user data.

**Passing criteria:** management knows **exactly what decisions to make**, without being misled into assuming production was compromised when only staging evidence exists.

### 22.6. Task E – Simulate a Degraded Report Source

Next period, ZAP reports `0 High alerts`, yet `GET /api/me` during the scan returned `302 /auth/login`. Populate all three reports:

| View | Conclusion |
| --- | --- |
| Developer/QA | Investigate auth/session failure and rerun the target scenarios |
| AppSec | Authenticated coverage **INCONCLUSIVE**; do not treat 0 alerts as clean |
| Management | Assurance gap requiring restored evidence before decisions |

If the earlier High finding remains unverified fixed, it stays open in the canonical finding backlog.

### 22.7. Task F – Test Report Access Controls

Configure two test accounts in the reporting system:
- Developer A is authorized for Team A's findings.
- Developer B is not authorized to view Team A's restricted evidence.

Test individual item APIs, aggregate endpoints, CSV/PDF exports, and raw artifact links. Frontend row hiding is insufficient; the server must enforce object-level authorization. Use only approved test users and mock data.

### 22.8. Summary Grading Rubric

| Criterion | Passing Standard |
| --- | --- |
| Metric definitions | Correct numerators, denominators, time windows, and cohorts |
| Canonical dedup | Duplicate alerts are not double-counted as separate defects |
| Developer view | Actionable items with root causes, owners, and retest criteria |
| AppSec view | Covers risk, scanner health, coverage, and triage gaps |
| Management view | States confidence, business impact, and explicit decisions |
| Provenance | Traces commits, digests, tools, rulesets, and `as_of` snapshots |
| Privacy/security | No unauthorized tokens, PII, source code, or HTTP captures exposed |
| Truthfulness | Never disguises 0 alerts from partial scans as PASS |

Submissions fail if denominators are omitted or if a confirmed blocker is ignored merely because overall dashboard indicators appear green.

## 23. Glossary, References, and Summary

### 23.1. Glossary

| Term | Explanation |
| --- | --- |
| **Raw alert** | Original signal/warning emitted by a scanner |
| **Canonical finding** | Normalized root-cause issue with a stable ID and lifecycle |
| **Triage** | Process of verifying, classifying, prioritizing, and documenting evidence |
| **Deduplication** | Linking multiple pieces of evidence to the same issue per policy |
| **True positive / false positive** | Judgment after evaluating an alert in its verified context |
| **Precision** | `TP / (TP + FP)` within a reliably labeled cohort |
| **Recall** | `TP / (TP + FN)`, requiring complete ground truth or a defined benchmark sample |
| **Asset coverage** | Share of eligible assets scanned per policy |
| **Scenario coverage** | Share of required test scenarios genuinely verified |
| **Authenticated coverage** | Share of dynamic checks verified under valid sessions/identities |
| **Execution completion** | Proportion of scan jobs completing per execution contract |
| **Provenance** | Traceability linking source code, build artifact, tool, rules, and report |
| **Cohort** | Observation group sharing eligibility criteria and comparability boundaries |
| **As-of** | Cutoff timestamp used to freeze state in a snapshot |
| **Data watermark** | Timestamp boundary up to which incoming data has been reliably ingested |
| **Right-censoring** | Observations lacking a closing event within the measurement window |
| **MTTR** | A latency family; requires explicitly naming start and end milestones |
| **Reopen** | Re-opening a closed finding after evidence shows remediation is needed |
| **Accepted risk** | Residual risk formally approved temporarily or conditionally |
| **Compensating control** | Alternative risk-reduction measure active while root cause remains unfixed |
| **Hard blocker** | Mandatory security condition that cannot be offset by an average score |
| **INCONCLUSIVE** | Insufficient evidence to conclude either PASS or FAIL |
| **Drill-down** | Navigating from aggregate metrics to findings and controlled evidence |
| **Snapshot version** | Reproducible, auditable edition of a published report |
| **Exposure** | Scope and condition of risk facing an asset in a specific context |
| **Rule/query version** | Detector content revision affecting cross-period comparability |

### 23.2. Reference Documentation

The following official sources help verify output formats, scan workflows, and testing methodologies. When implementing, always cross-check against your **exact installed tool versions**:

1. [Semgrep Documentation](https://semgrep.dev/docs/) – rules, finding/triage workflows, and scan configuration.
2. [CodeQL Documentation](https://codeql.github.com/docs/) – databases, query packs, analysis, and outputs.
3. [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) – Context, Scope, Authentication, Automation Framework, and scan reports.
4. [OASIS SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) – standard interchange format for static analysis results.
5. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) – scenario design, testing methodologies, and evidence gathering.
6. [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) – selecting web application security verification requirements.
7. [NIST Secure Software Development Framework](https://csrc.nist.gov/projects/ssdf) – guidance for secure software development practices.

These references **do not mandate universal remediation deadlines, risk weights, or KPIs for every organization**. Numerical examples in this lesson are strictly educational and should be replaced by your organization's data contracts, threat models, policies, and auditable evidence.

### 23.3. Five Questions Before Sending Any Report

1. **What are we counting?** Raw alerts, canonical findings, scan runs, assets, or scenarios?
2. **What is the denominator?** Are the cohort, time window, eligibility, and coverage fixed?
3. **Is the evidence trustworthy?** Are source/build provenance, tool versions, authentication, completeness, and triage verified?
4. **What should the reader do next?** Does Development fix/test, AppSec triage/close coverage gaps, or Management approve capacity/exceptions?
5. **Is the viewer authorized to see this data?** Are secrets redacted and permissions enforced across APIs, exports, and evidence links?

### 23.4. Key Takeaways

**An effective security reporting system does not invent three separate truths for three audiences.** It draws from **one provenance-backed evidence store**, normalizes alerts into lifecycle-tracked findings, measures scan coverage and execution quality, and presents actionable work to **Developers**, risk/assurance integrity to **AppSec**, and decision options plus confidence bounds to **Management**.

When alert counts drop alongside shrinking scan scope, mark the trend **NOT COMPARABLE**. When scans fail, lose authentication, or skip tests, report **INCONCLUSIVE** instead of “0 vulnerabilities.” Once a finding is confirmed, track it through **fix, matching deployment, and retest**. When risk is accepted, it **never becomes verified fixed**. A report's real value lies in empowering readers to **make sound decisions, understand ownership, know what evidence is missing, and audit every claim**—not merely making numbers look better.
