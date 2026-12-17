# Applying Policy for New Issues and a Backlog Reduction Plan

A team introduces Semgrep into pull requests (PRs) and discovers 180 alerts from legacy source code. If the quality gate is configured as "block on any alert," every PR can be locked down even for a documentation-only edit. If switched to "block on no alerts" to keep shipping, a new SQL injection flaw could enter the main branch with no one held accountable. Both extremes strip SAST/DAST of their value.

The solution is to **separate the policy preventing new issues from the backlog reduction plan**, while sharing finding data, risk tier classification, verification workflows, and the tracking system. A PR can be evaluated against the question **"does this change introduce risk that violates policy?"**; at the same time, the entire product is governed by the question **"when will known risks be remediated, by whom, and are they trending down?"**

This lesson belongs to the **Quality Gates** chapter of the **DEVSECOPS_SAST_DAST** module. It connects **SAST with Semgrep/CodeQL** to **DAST with OWASP ZAP**, reading and verifying findings, handling false positives, managing exceptions, and integrating security gates into CI/CD.

**After this lesson, you will be able to:**

- Distinguish between **issues genuinely introduced by a change**, **findings newly detected by a scanner**, **legacy backlog issues**, and **issues that reappear after being fixed**.
- Design a reproducible baseline keyed by commit, scanner/rule version, scope, roles, and environment.
- Build a **quality check policy** based on severity, confidence, exploitability, verification status, and business impact.
- Prevent **new security debt** without automatically blocking every change due to legacy findings, while not ignoring serious existing vulnerabilities.
- Establish a backlog with owners, remediation deadlines, evidence, and status; track **debt burndown** using phased plans and risk budgets.
- Define a **waiver/risk acceptance** process with approvers, compensating controls, and expiration dates; distinguish it from false positives.
- Implement a gate covering **scan integrity**, **finding policy**, and **publication safety** in CI/CD, without treating scanner errors as "0 findings."
- Verify a fixed finding with SAST/DAST regression tests on the new artifact and monitor metrics so they cannot be gamed by rule/coverage changes.

> **Safety principle:** Only scan authorized source code, services, and environments. With ZAP, smoke/passive scans may run on authorized staging; active scans can cause side effects and require separate approval, isolated staging, synthetic accounts, load limits, and fixture resets. Do not expose raw SARIF, HTTP History, cookies, or bearer tokens in PR comments and dashboards.

## 1. A quality gate is a policy decision, not a "green/red scanner" button

A **quality gate** is a mechanism that makes a decision to **allow, block, or require authorized review** at a point in the development lifecycle. Examples: before PR merge, before staging deployment, before production promotion, or during weekly risk reviews.

A gate typically receives multiple data sources:

```mermaid
flowchart LR
    A["Semgrep / CodeQL SAST"] --> F["Normalize findings + provenance"]
    B["ZAP / API / browser DAST"] --> F
    C["Unit / integration / policy tests"] --> F
    D["Baseline + waivers + backlog"] --> G["Risk policy"]
    E["Scope / scanner health / artifacts"] --> H["Integrity policy"]
    F --> G
    G --> I{"Quality gate"}
    H --> I
    I -->|PASS| J["Proceed per workflow"]
    I -->|BLOCK| K["Fix / rescan"]
    I -->|REVIEW| L["Time-bound owner approval"]
```

**A gate does not evaluate severity alone.** A pipeline might show zero alerts because CodeQL failed to extract a Java module or ZAP received only `401` due to an expired token. Therefore, before evaluating findings, you must verify that **the tool ran properly, the target/scope was right, and the report is trustworthy**.

### Three control layers that should be separated

| Layer | Question | Example decision |
|---|---|---|
| **Integrity gate** | Did the scan actually complete the required scope? | Block if a module is missing, report parsing failed, or ZAP lost auth |
| **Security finding gate** | Are there new, recurring, or overdue legacy issues violating policy? | Block PR on a newly verified SQLi; escalate overdue critical backlog |
| **Publication gate** | Is this evidence/report permitted to be shared? | Block upload of raw HAR containing tokens; publish sanitized summary |

When one layer FAILS, results from the other layers must not be used to mask it. A full SAST run missing modules **provides no basis** to declare the new branch safe, even if the available report contains zero findings.

## 2. Two workstreams: preventing new debt and reducing legacy debt

Suppose an `orders-api` service has 64 recorded findings before a gate is introduced. A new PR adds an unparameterized SQL concatenation from a request into a query.

**Workstream A — New-issue policy:** The PR must fix the new SQLi before merge, or go through a strict exception decision if organizational policy permits. The gate is not disabled just because 64 legacy findings exist.

**Workstream B — Legacy debt reduction plan:** The 64 legacy findings have owners, risk levels, blast radii, remediation deadlines, and verification schedules. Some may be false positives, some need fixing, and some have time-bound accepted risk. Allowing valid PRs to proceed does not mean abandoning those 64 findings.

### Comparing objectives

| Aspect | New-issue gate | Legacy debt plan |
|---|---|---|
| Trigger | PR/commit, release candidate, regression | Scheduled full scans, triage, SLA/risk review |
| Primary question | Does this worsen the security posture? | Is total risk decreasing according to plan? |
| Baseline | Base commit or compatible snapshot | Triaged backlog with owners and deadlines |
| Decision | PASS/BLOCK/REVIEW at delivery checkpoints | Remediate, mitigate, accept, monitor, escalate |
| Accountable party | Developer + code owner/AppSec | Service owner, AppSec, risk owner |
| Success | No new policy violations; coverage met | Decrease in count and age of open findings, verified fixes |
| Common pitfalls | Blocking every PR over legacy debt; missing new bugs outside the diff | Bulk suppression; inflating "fixed" counts by changing rules/excludes |

### A "new code is clean" policy is insufficient when a legacy issue is especially dangerous

A critical flaw reachable from the Internet that exposes customer data may need to **block a release or related changes**, even if the PR did not create it. Legacy debt is not an **automatic immunity pass**. A dedicated policy is needed for verified risks exceeding thresholds, with clear approval authority.

## 3. Defining "new issue" accurately to avoid misattribution

The word "new" can represent several distinct situations:

| Label | Meaning | How to handle |
|---|---|---|
| `NEWLY_INTRODUCED` | Code/config change genuinely introduces a new flaw path | Evaluate PR gate per policy |
| `NEWLY_REACHABLE` | Existing flaw gains a new entry path via route, role, flag, or deploy | Evaluate as newly arising risk, even though the sink is on an old line |
| `NEWLY_DETECTED` | Scanner sees the finding for the first time, cause not yet known | Triage provenance before assigning blame |
| `NEW_BY_RULE` | New rule/query/model catches long-existing code | Route to backlog and risk review; do not automatically blame the PR |
| `NEW_BY_SCOPE` | New scan includes a previously omitted module/role | Identify pre-existing debt that just became visible |
| `REGRESSION` | An issue previously verified as fixed reappears | Gate strictly per policy |
| `PERSISTING` | Still present in a comparable scan | Track owner/SLA |
| `NOT_REOBSERVED` | Not seen in the latest scan | Do not assume fixed |
| `FIXED_VERIFIED` | Root cause fixed; regression and scope verification passed | Close finding with evidence |

**Finding location is not always the cause.** A PR adds a new controller that calls a legacy `unsafeQuery()` helper. The scanner reports on the unchanged helper file, yet the path from input has changed. A gate that only reads "new lines of code" can miss `NEWLY_REACHABLE`.

### Avoid defining "new = inside PR diff"

Some tools analyze the full repository and then only display alerts touching changed lines, whereas other tools only scan changed files. Two concepts must be recorded explicitly:

- **Analysis scope:** Which files, modules, and data paths did the scanner actually read/analyze?
- **Reporting/gating scope:** Which findings are displayed/blocked for the PR?

An engine may have a wide analysis scope while the gate only blocks new alerts. Do not infer that an engine only inspects the diff simply because the UI only shows new issues.

## 4. A reliable baseline requires comparing compatible runs

A baseline is a **technical benchmark for comparison**; it is not a certificate that every issue in the benchmark is accepted.

A finding comparison must record:

- Base commit and head commit of the PR, or pre/post-change snapshots per policy.
- Build/deploy digest, branch, and source modules.
- Scanner/engine version, Semgrep rule pack, CodeQL queries/library model, ZAP scan policy/add-ons.
- Authentication contexts, test fixtures, environment, and which routes/roles were actually exercised.
- Includes/excludes, parser/build/extraction errors, and scan-health status.
- Run timestamp, report ID, and validation status.

### Example of two runs that cannot be compared directly

```text
PR scan:
  commit = A
  tool = Semgrep
  rules = rules-v1
  files analyzed = changed-files

Full scan:
  commit = B
  tool = Semgrep
  rules = rules-v2
  files analyzed = all-approved-modules
```

If the full scan finds 25 more alerts, you cannot say the PR introduced 25 issues. The difference could stem from **code, rules, scope, or artifact**.

### Sound baseline workflow

1. Choose a clear reference point: default branch commit, release snapshot, or latest full scan with health PASS.
2. Scan and **confirm** sufficient scope before saving as baseline.
3. Store fingerprints + minimized metadata; do not commit raw secrets/SARIF/HAR into the repository.
4. When a PR opens, compare across compatible configurations or flag that the comparison has limitations.
5. Classify findings present only on head as **newly detected** first, then inspect paths to distinguish code-introduced from detector-introduced.
6. During refactors or rule updates, use a reviewed **baseline migration** workflow; do not bulk-delete findings from the dashboard.
7. When verifying a fix, run tests on the new artifact and require health/coverage to remain intact.

**Do not mark `FIXED` simply because an alert disappears.** It may be because a file was excluded from scanning, a rule changed, a ZAP session expired, CodeQL extraction missed a module, or a role was no longer tested.

## 5. Stable finding identification, deduplication, and avoiding masking distinct issues

When Semgrep and CodeQL both report the same SQLi, the dashboard should not automatically count **two independent vulnerabilities** if they share the same root cause. However, you also cannot collapse every `CWE-89` alert into one: there may be multiple distinct sources/sinks.

### Data for building fingerprints

| Field | SAST | DAST |
|---|---|---|
| Tool and rule/query ID | Yes | Yes |
| Issue category/CWE | Yes | Yes |
| Service/module | Yes | Yes |
| Location or symbol | File, function, source/sink signature | Route template, method, input class |
| Data scope | Dataflow/call path | Role, tenant, state/operation |
| Unified identifier | Canonical finding ID after triage | Canonical finding ID after triage |
| Drift to monitor | Refactors, line numbers, rule renames | Dynamic URL IDs, session/cursor, deployment |

**Do not use raw URLs, tokens, emails, or direct secret hashes** as fingerprints. Dynamic URLs inflate duplicates; fingerprints containing sensitive data can create leakage or cross-correlation channels.

### Three concepts to separate

- **Tool alert:** An individual warning emitted by a scanner.
- **Canonical finding:** A single security issue after normalization/deduplication, with evidence and an owner.
- **Remediation task:** A unit of fix work, which may resolve multiple findings with the same cause or require multiple tasks for one finding.

A pair of tool alerts can map to one canonical finding. One patch can fix multiple canonical findings. **Counting alerts is neither counting vulnerabilities nor counting hours required to fix.**

### Scenario table

| Observation | Risk of bad deduplication | How to handle |
|---|---|---|
| Semgrep and CodeQL flag the same source→SQL path | Double counting | Link tool evidence to the same finding when root cause matches |
| Two different controllers call the same unsafe SQL helper | Merging hides two exploit paths | Record shared root cause plus each entry path/role |
| ZAP reports XSS on two query values of the same route | Multiple similar alerts | Compare input/sink/context; do not merge by URL alone |
| Semgrep rule ID is renamed | Looks like a wave of new issues | Reviewed rule migration mapping |
| Refactor shifts line numbers | Looks like old bug was fixed and a new one created | Use symbol/dataflow signature and triage |
| Scanner misses a module | Missing alert mistaken for fixed | Keep `SCAN_INCOMPLETE` |

## 6. Triaging findings before applying the gate

A simple `severity >= HIGH` gate is rarely sufficient. **Confidence and actual impact** must be used alongside tool-suggested severity.

### Risk evaluation factors

- **Impact:** Loss of confidentiality, data tampering, privilege escalation, denial of service, multi-tenant blast radius.
- **Exposure:** Public, internal, admin-only, token-gated, or requiring specific business preconditions.
- **Attacker source control:** Direct input, second-order input, or trusted constants only.
- **Path to sink:** Does CodeQL/Semgrep have source-to-sink evidence? Does runtime actually reach the sink?
- **Compensating controls:** WAF, CSP, IP ACL, feature flag—though never automatically treated as a root-cause fix.
- **Confidence:** High-confidence confirmed, needs verification, or heuristic inventory.
- **Scope of impact:** Service, role, tenant, data class, and blast radius.
- **Age:** Newly appeared, overdue, recurring regression.
- **Evidence freshness:** Build/version, deployment state, and scan health.

**A scanner-assigned HIGH finding is not automatically a confirmed vulnerability.** A MEDIUM finding with evidence of cross-tenant object exposure may deserve higher priority under organizational policy. Severity must be assessed in real context, not merely copied from the tool.

### Illustrative triage matrix

| Scenario | Label | Suggested response |
|---|---|---|
| New SQLi from public API into raw SQL, with control test | `CONFIRMED_HIGH_RISK` | Block merge/promotion per policy |
| Semgrep matches `innerHTML` with trusted constant | `NEEDS_REVIEW`, likely FP | Do not auto-block every PR; enforce review SLA |
| ZAP reflects `<` character, but HTML is properly escaped | `NOT_CONFIRMED` | Inspect DOM context before labeling XSS |
| CodeQL finding in an undeployed branch | `NEEDS_VERIFICATION` | Verify code path before concluding runtime impact |
| API returns 403 but already wrote to DB before authz | `CONFIRMED_SIDE_EFFECT` | Block; fix policy/transaction ordering |
| Verified critical open beyond allowed deadline | `OVERDUE_CRITICAL` | Escalate/block release per policy |
| ZAP sees only login page due to token failure | `SCAN_INCOMPLETE` | Fix auth, rescan; do not pass |
| CodeQL failed to extract Java module | `SCAN_FAILED/INCOMPLETE` | Fix build/extraction; do not count zero alerts |

### Findings have lifecycle states

```mermaid
stateDiagram-v2
    [*] --> Detected
    Detected --> NeedsVerification
    NeedsVerification --> Confirmed
    NeedsVerification --> FalsePositive
    Confirmed --> InRemediation
    Confirmed --> AcceptedRisk
    InRemediation --> FixedCandidate
    FixedCandidate --> FixedVerified
    FixedCandidate --> InRemediation: regression fail
    AcceptedRisk --> Confirmed: expired / conditions changed
    FixedVerified --> Reopened: regression
    Reopened --> InRemediation
```

States like `FalsePositive` and `AcceptedRisk` differ fundamentally. **False positive** states that the alert does not demonstrate a vulnerability in the verified context. **Accepted risk** acknowledges a real risk exists but is approved to remain temporarily under time limits/conditions.

## 7. Building an enforceable new-issue policy table

The policy must answer **which cases block, which require review, and which go to backlog**. You should not simply write "all severe issues are rejected" and leave exploitability up to the tool.

### Example policy for PRs

| Condition | PR gate | Notes |
|---|---|---|
| Required tool did not run or scan result fails schema | `BLOCK/SCAN_FAILED` | Does not mean clean |
| SAST scope missed a required module | `BLOCK/SCAN_INCOMPLETE` | Fix build/extraction |
| Newly introduced **confirmed** critical/high violating policy | `BLOCK` | Fix before merge |
| New high-confidence probable injection, unverified | `REVIEW_REQUIRED`; may block per risk policy | Owner must triage within deadline |
| Newly introduced medium lacking sufficient evidence | `TRACK_AND_TRIAGE` or review per policy | Do not silently ignore |
| Reopened previously fixed finding | `BLOCK` if exceeding policy | Regression must be fixed |
| Existing verified critical past SLA | `ESCALATE/BLOCK_RELEASE` | Not exempted by being in baseline |
| Existing medium within SLA and owned | `TRACK`, do not block unrelated PRs | Backlog must still decrease |
| False positive with evidence / active narrow suppression | `PASS_WITH_RECORD` | Monitor when rule/route changes |
| Approved, unexpired waiver matching scope | `PASS_WITH_EXCEPTION` per policy | Do not skip scanning |
| Expired waiver or invalidated owner | `REVIEW/BLOCK` | No auto-renewal |
| Scanner reports 0 but lacks config/coverage | `SCAN_INCOMPLETE` | Do not pass |

This is an **illustrative policy**, not a universal enterprise rule. Specific severity thresholds, SLAs, and approval authorities must be set by the organization.

### Distinguishing merge gate from release gate

**Merge gates** typically prioritize not adding new debt to the codebase, blocking known regressions, and keeping tests/rules healthy.

**Release gates** may need to inspect **product-wide state**: open confirmed critical/high issues, overdue exceptions, full-scan coverage, authentication policy, production data exposure, and freshness.

A PR that does not touch a module with legacy bugs may merge per policy, yet the **release is not necessarily permitted** if legacy issues exceed risk thresholds.

## 8. Backlog model for legacy security debt

A backlog is an **actionable risk register**, not a CSV of hundreds of unowned alerts.

Each item should include:

```yaml
finding_id: SEC-ORDER-017
service: orders-api
category: SQL_INJECTION
cwe: CWE-89
source_tool_ids:
  - semgrep:java.sql-concat-review
  - codeql:java/sql-injection
first_detected: "2026-10-05"
last_verified: "2026-11-19"
artifact_ref: "approved-build-digest"
source_sink_ref: "restricted-code-path"
runtime_route: "GET /api/orders/search"
exposure: authenticated-buyer
risk_tier: HIGH
confidence: CONFIRMED
state: IN_REMEDIATION
owner: orders-team
target_date: "2026-12-18"
verification:
  unit_test: pending
  sast: pending
  dast: pending
exception_id: null
restricted_evidence_ref: "EV-RESTRICTED-017"
```

This is **sample mock data**. In a real register, use verified asset IDs, blast radius, and dates. Do not copy raw HTTP credentials, code snippets containing secrets, or PII into the backlog.

### Minimum operational fields

| Field | Why needed |
|---|---|
| Canonical finding ID | Prevent duplicates and track long-term |
| Category/CWE + root cause | Choose fix approach and aggregate metrics |
| Service/module/owner | Assign accountability |
| First seen / last verified | Measure age and freshness |
| Severity/risk + confidence | Prioritize with context |
| Reachability + actor/state | Avoid blind severity ratings |
| Artifact + scanner version | Reproduce exact conditions |
| Target date/SLA | Enforce remediation deadlines |
| Current state | Distinguish detected, in progress, fixed, accepted |
| Suppression/exception info | Verify scope and expiration date |
| Evidence reference | Allow authorized verification without spreading raw secrets |
| Regression tests | Close finding only on genuine fix |

A finding without an owner or deadline easily persists forever. If the team does not yet know the owner, assign someone to **triage and locate the owner** with a short deadline; do not leave `UNKNOWN` indefinitely.

## 9. Debt reduction plan: budgets, burndown, and the "ratchet"

A **ratchet policy** prevents improved posture from sliding backward. If legacy HIGH issues drop from 36 to 27 over months, policy can cap **no increase above 27** across comparable full scans, alongside requiring **zero new HIGH issues**.

### Example three-phase plan

Assuming after triage under the same rule profile and scope, the backlog stands at:

| Group | Initial (mock numbers) | 4-week target | 8-week target | 12-week target |
|---|---:|---:|---:|---:|
| Confirmed Critical | 2 | 0 | 0 | 0 |
| Confirmed High | 36 | 27 | 18 | 9 |
| Confirmed Medium | 72 | 63 | 50 | 36 |
| Needs verification | 25 | 10 | 5 | 0 |
| False positive/accepted risk | Separate register | Review expiry | Review expiry | Review expiry |

These numbers are **governance examples**, not standard SLAs. For a product with an exploitable confirmed critical issue, immediate action without waiting 4 weeks may be required. Reduction targets must reflect **remediation capacity and risk**, not arbitrary KPI pressure.

### Two types of budgets to distinguish

1. **Backlog remediation budget:** The amount or risk-weighted debt permitted to remain along a scheduled burn-down. Not legal/organizational acceptance of individual vulnerabilities.
2. **Risk acceptance:** A specific decision for a finding, with an authorized owner/approver, scope, compensating controls, and expiry.

**Do not say "since HIGH count is below the 27 cap, all HIGHs are accepted."** A budget only tracks progress; it does not legitimize a dangerous vulnerability.

### Example weighted debt metric

An internal metric can help prioritize:

\[
D = \sum_{i \in \text{confirmed open findings}} w(\text{risk tier}_i) \times e_i \times a_i
\]

Where `w` is the risk-tier weight (organization-defined), `e_i` is the exposure factor, and `a_i` is the age/overdue factor. **Do not use this formula as a new CVSS scale or an absolute risk verdict.** Chosen weights must be consistent, explainable, and never allow a small number of criticals to be masked.

Simpler metrics are also useful: count of open confirmed highs, SLA-overdue count, median age, and verified-fix rate over time.

### Reading burndown accurately

```text
Period-end open backlog
  = Period-start open backlog
  + new confirmed findings
  + reopened findings
  + findings transitioned from unverified to confirmed
  - fixed verified
  - findings confirmed as false positive
  - findings closed under separate risk acceptance workflow (if metric defines)
```

**Do not present a "burndown" chart dropping because tools disabled rules, dropped modules, reset baselines, or bulk-moved items to accepted risk without annotation.** Report verified fixes, false-positive closures, accepted risks, and coverage changes together.

## 10. Planning debt remediation by root-cause group

Counting 36 HIGH issues does not tell you how to fix them. Group by **root cause** and **fix leverage**:

| Root-cause group | Example | Priority action |
|---|---|---|
| Query/data access | String-concatenated SQL across repositories | Prepared statements, reviewed shared query helpers |
| Authorization | Missing owner/tenant checks across APIs | Centralized policy + ALLOW/DENY unit/API tests |
| Output handling | Raw HTML/`innerHTML` in multiple places | Safe templating, text APIs, context-specific tests |
| Auth/session | Cookie flags, token scope, logout | Framework/config fixes + browser/API regression |
| Secrets | Hardcoded keys in repos/logs | Rotation, secret manager, commit/history review |
| Configuration | Debug endpoints, proxy headers/cache | Hardening configs, staging and canary checks |
| Dependency/framework | Unsafe library usage or legacy model API | Upgrade/change API, verify compatibility/security behavior |

### Fixing by "multiplier"

If 12 alerts originate from one helper returning raw SQL queries, fixing the helper properly and adding regression tests can eliminate many alerts at once. However, you must verify **every call site** and other query-builder paths—do not bulk-close just because one alert disappears.

### Teams typically involved

- **Feature developers:** Fix logic, DTOs, templates, and code paths.
- **Platform/DevOps:** Standardize pipelines, runners, secrets, proxy/cache, and test environments.
- **AppSec:** Verify findings, design detectors/gates, support triage.
- **Service owner:** Set priorities, commit to timelines, own delivery accountability.
- **Risk approver:** Evaluate time-bound exceptions; does not replace developers fixing bugs.

Security debt work should have **dedicated reserved capacity**, such as a sprint allocation or a remediation milestone before release. Do not treat it as "when we have spare time" when deadlines and risks are known.

## 11. Transitioning findings across states with clear criteria

Marking a finding "fixed" requires more evidence than a single commit.

| State | Entry criteria | Exit criteria |
|---|---|---|
| `DETECTED` | Scanner emits alert | Triaged: source, sink, scope, asset |
| `NEEDS_VERIFICATION` | Insufficient evidence | Test/code review confirms FP or vulnerability |
| `CONFIRMED` | Invariant violation proven | Owner + fix/acceptance plan assigned |
| `IN_REMEDIATION` | Fix task/PR exists | Code/config fix and regression test |
| `FIX_CANDIDATE` | Patch merged/deployed | Verified on right artifact, tool health PASS |
| `FIXED_VERIFIED` | Root cause and regression tests pass | Monitor for recurrence |
| `FALSE_POSITIVE` | Evidence shows alert is not a flaw in scope | Re-review if source/rule/context changes |
| `ACCEPTED_RISK` | Time-bound approval granted | Expires, conditions change, or fixed |
| `REOPENED` | Previously fixed finding reappears | Prioritize as regression, re-triage |

### Evidence to verify a fix

1. Code/config change directly addresses the root cause.
2. Unit/integration test proves the security invariant holds.
3. For DAST, valid request reaches the exact endpoint and output context; not merely receiving `401/404` due to broken setup.
4. For SAST, the scanner still analyzes the equivalent module/rule and the source-to-sink path is gone, or reviewed rule-FP evidence exists.
5. Staging/deployment digest matches the artifact under test.
6. Legitimate behavior is preserved (e.g., not stripping every `<` character to "fix XSS").
7. Finding ID/backlog is updated with a link to sanitized results and the verifier.

**A finding absent from a report may be `NOT_REOBSERVED`, not yet `FIXED_VERIFIED`.**

## 12. Controlled exceptions, false positives, and suppressions

### Three distinct decisions

**False positive:** The tool matched, but no vulnerability exists in the verified context. For example, Semgrep flags `innerHTML` with static constant markup that was reviewed and receives no untrusted input.

**Accepted risk:** A real flaw/risk exists, approved to remain temporarily for specific reasons and conditions. For example, a library upgrade requires a major migration, while the endpoint is temporarily disabled and network boundaries are controlled; a fix deadline is still required.

**Suppression/ignore:** A technical rule instructing a scanner or dashboard to stop blocking on a specific alert. Suppression **is not** evidence of a false positive or a risk acceptance record. It must reference **the corresponding decision**.

### Minimum exception record

```yaml
exception_id: WAIVER-SEC-017
finding_id: SEC-ORDER-017
service: orders-api
scope:
  code_path: "approved-function-and-route"
  environments: [staging, production]
reason: "Temporary mitigation while replacing legacy data access"
risk_summary: "Known query construction risk; no public exposure under current control"
compensating_controls:
  - "Restricted endpoint access"
  - "Server-side parameter allowlist as temporary control"
requested_by: orders-team
approved_by: authorized-risk-owner
issued_at: "2026-12-01"
expires_at: "2026-12-31"
review_trigger:
  - "New public route"
  - "Authentication or network boundary change"
  - "New evidence of exploitation"
remediation_ticket: SEC-REMEDIATION-017
state: APPROVED_WITH_EXPIRY
```

This is a **mock template**, not an approved exception in a live system. A compensating control like an allowlist **does not replace** prepared statements for root-cause SQLi, and if risk is too severe, a waiver may be denied even with controls.

### Avoid bulk suppression

- Do not disable all of `CWE-79` simply due to noisy false positives.
- When suppressing by rule/file, state the specific reason, narrow scope, and review deadline.
- If the scanner/rule is upgraded or the route becomes public, re-evaluate.
- Do not allow the person who wrote the vulnerability to self-approve a waiver without independent policy control.
- An expired waiver must trigger **REVIEW/BLOCK** per risk level, never auto-renew.
- Retain audit history of who changed a suppression, when, why, and with what evidence.

**Program success is not measured by lowering visible alert counts via ignores.** Measure findings **verified and genuinely remediated**.

## 13. Expressing policy as versioned data (policy-as-code)

A quality gate is fair only when decisions are **explainable, reproducible, and reviewable**. Rather than keeping rules in one reviewer's head, store the **policy schema** and versions in a system with appropriate access controls.

### Illustrative policy example

```yaml
# security-gate-policy.yml - conceptual format,
# not a direct configuration file for Semgrep/CodeQL/ZAP.
version: security-gate-v1
applies_to:
  pr: true
  release: true

integrity:
  require_approved_commit: true
  require_comparable_baseline: true
  require_scanner_success: true
  require_required_modules: true
  require_report_schema_validation: true
  require_safe_report_publication: true
  on_missing_or_unknown: BLOCK

pr:
  new_confirmed:
    CRITICAL: BLOCK
    HIGH: BLOCK
    MEDIUM: REVIEW
    LOW: TRACK
  new_unverified:
    CRITICAL: REVIEW_BLOCK_UNTIL_TRIAGED
    HIGH: REVIEW_BLOCK_UNTIL_TRIAGED
    MEDIUM: TRIAGE_WITH_DEADLINE
    LOW: TRACK
  regression:
    CRITICAL: BLOCK
    HIGH: BLOCK
    MEDIUM: REVIEW
  existing_within_sla: TRACK

release:
  existing_confirmed_critical: BLOCK_OR_RISK_APPROVER_DECISION
  overdue_confirmed_high: ESCALATE
  stale_full_scan: BLOCK_OR_RISK_APPROVER_DECISION
  expired_waiver: BLOCK

exceptions:
  require_finding_id: true
  require_risk_owner_approval: true
  require_scope: true
  require_expiry: true
  validate_on_every_gate_run: true
```

**This is a conceptual specification**, not built-in syntax of a CI platform. Implementers must translate it into appropriate policy code/engines, add risk-level mappings, approval permissions, and branch testing. A status of `BLOCK_OR_RISK_APPROVER_DECISION` **does not mean a developer can click ignore**; approval must pass through a controlled workflow.

### Precedence rules

In a multi-source gate, prioritize in order:

1. **Missing authorization or allowed scope** → do not run out-of-scope tests; BLOCK unready environment.
2. **Integrity failure** → `SCAN_FAILED/INCOMPLETE`; make no claims about finding counts.
3. **Publication safety failure** → do not upload raw reports.
4. **Invalid/expired waiver** → treat the finding as having no exception.
5. **New verified critical/high risk or regression** → enforce security gate.
6. **Review required** → do not auto-convert to PASS.
7. **Legacy findings with owners and within SLA** → allow unrelated work to proceed if policy allows, while maintaining backlog.

**The gate should not silently ignore unknown fields:** when a scanner upgrades or the normalized schema changes, flag `REPORT_UNVERIFIED` or `POLICY_ERROR` and fail closed.

## 14. Example Python gate evaluator on normalized data

The following example uses only the **standard library**, reads a **sanitized** JSON report, and contacts neither scanners nor the network. Its purpose is to demonstrate **scan health before severity**, distinguishing new issues from backlog, checking time-bound waivers, and returning reasons for the decision.

### Minimal JSON schema for the example

```json
{
  "run_id": "pr-security-017",
  "policy_version": "security-gate-v1",
  "mode": "pr",
  "as_of_date": "2026-12-07",
  "source_commit": "approved-test-commit",
  "baseline": "COMPATIBLE",
  "coverage": "PASS",
  "publication": "SANITIZED",
  "required_scanners": ["semgrep", "codeql"],
  "scanner_health": {
    "semgrep": "PASS",
    "codeql": "PASS"
  },
  "findings": [
    {
      "id": "SEC-ORDER-017",
      "classification": "NEWLY_INTRODUCED",
      "verification": "CONFIRMED",
      "risk": "HIGH",
      "exception": null
    },
    {
      "id": "SEC-COMMENT-003",
      "classification": "PERSISTING",
      "verification": "CONFIRMED",
      "risk": "MEDIUM",
      "exception": null
    }
  ]
}
```

This report **uses mock data**. `as_of_date` is shown in the input so policy tests are reproducible; in CI operation, that date must come from a **trusted evaluation clock**, not arbitrarily backdated by a PR author to evade waiver expiration.

### Minimal evaluator

```python
# security_gate_demo.py
# Educational example: evaluates sanitized normalized JSON only.
# Does not directly invoke scanners or publish raw evidence.

import json
import sys
from datetime import date

RISK_LEVELS = {"CRITICAL", "HIGH", "MEDIUM", "LOW"}
CLASSIFICATIONS = {
    "NEWLY_INTRODUCED", "NEWLY_REACHABLE",
    "NEW_BY_RULE", "NEW_BY_SCOPE",
    "REGRESSION", "PERSISTING",
}
VERIFICATION_STATES = {
    "CONFIRMED", "NEEDS_VERIFICATION",
    "FALSE_POSITIVE", "FIXED_VERIFIED",
    "ACCEPTED_RISK",
}

def valid_exception(finding, today):
    waiver = finding.get("exception")
    if not isinstance(waiver, dict):
        return False

    if waiver.get("finding_id") != finding.get("id"):
        return False
    if waiver.get("approved") is not True:
        return False
    if not waiver.get("authorized_risk_owner"):
        return False
    if not waiver.get("scope_matches"):
        return False

    try:
        expiry = date.fromisoformat(waiver["expires_on"])
    except (KeyError, TypeError, ValueError):
        return False

    return today <= expiry

def evaluate(report, trusted_today):
    reasons = []
    blockers = []

    if report.get("mode") not in {"pr", "release"}:
        return "BLOCK", ["unknown gate mode"]
    if not report.get("source_commit"):
        return "BLOCK", ["missing source commit"]
    if report.get("policy_version") != "security-gate-v1":
        return "BLOCK", ["unknown policy version"]

    if report.get("baseline") != "COMPATIBLE":
        blockers.append("baseline comparison is not trustworthy")
    if report.get("coverage") != "PASS":
        blockers.append("required coverage is incomplete")
    if report.get("publication") != "SANITIZED":
        blockers.append("report is not approved for publication")

    required = report.get("required_scanners")
    health = report.get("scanner_health")
    if not isinstance(required, list) or not required:
        blockers.append("required scanner list missing")
    elif not isinstance(health, dict):
        blockers.append("scanner health missing")
    else:
        for scanner in required:
            if not isinstance(scanner, str):
                blockers.append("invalid scanner name")
            elif health.get(scanner) != "PASS":
                blockers.append("scanner not healthy: " + scanner)

    findings = report.get("findings")
    if not isinstance(findings, list):
        blockers.append("findings list invalid")

    if blockers:
        return "BLOCK", blockers

    needs_review = False
    seen_ids = set()

    for finding in findings:
        if not isinstance(finding, dict):
            return "BLOCK", ["invalid finding structure"]
        finding_id = finding.get("id")
        kind = finding.get("classification")
        state = finding.get("verification")
        risk = finding.get("risk")

        if (
            not isinstance(finding_id, str)
            or not finding_id
            or finding_id in seen_ids
            or kind not in CLASSIFICATIONS
            or state not in VERIFICATION_STATES
            or risk not in RISK_LEVELS
        ):
            return "BLOCK", ["invalid or duplicate finding"]
        seen_ids.add(finding_id)

        if state == "FALSE_POSITIVE" or state == "FIXED_VERIFIED":
            # In a real system, corresponding review evidence is required.
            continue

        if valid_exception(finding, trusted_today):
            reasons.append(finding_id + ": active approved exception")
            continue

        if state == "ACCEPTED_RISK":
            # Label alone is insufficient; block without a valid waiver.
            return "BLOCK", [finding_id + ": invalid or expired waiver"]

        if kind in {"NEWLY_INTRODUCED", "NEWLY_REACHABLE", "REGRESSION"}:
            if risk in {"CRITICAL", "HIGH"}:
                if state == "CONFIRMED":
                    blockers.append(finding_id + ": new high-risk violation")
                else:
                    needs_review = True
                    reasons.append(finding_id + ": triage required before merge")
            elif risk == "MEDIUM":
                needs_review = True
                reasons.append(finding_id + ": medium-risk review")
            else:
                reasons.append(finding_id + ": track as new low-risk finding")

        elif kind in {"NEW_BY_RULE", "NEW_BY_SCOPE"}:
            needs_review = True
            reasons.append(finding_id + ": new detection needs attribution")

        else:
            # Existing findings still require separate owner/SLA evaluation.
            reasons.append(finding_id + ": existing backlog policy applies")

    if blockers:
        return "BLOCK", blockers + reasons
    if needs_review:
        return "REVIEW_REQUIRED", reasons
    return "PASS_WITHIN_SCOPE", reasons

def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: security_gate_demo.py REPORT.json")

    with open(sys.argv[1], encoding="utf-8") as stream:
        report = json.load(stream)

    # Real CI must obtain the date from a trusted source, not the PR payload.
    decision, reasons = evaluate(report, date.today())

    print("decision:", decision)
    for reason in reasons:
        print("reason:", reason)

    # Any non-PASS status must not auto-merge.
    if decision != "PASS_WITHIN_SCOPE":
        raise SystemExit(1)

if __name__ == "__main__":
    main()
```

**Meaning:** Given the illustrative input above and healthy scanners, `SEC-ORDER-017` is a new, confirmed, HIGH finding, so the gate returns `BLOCK`. The legacy MEDIUM finding does not automatically block unrelated PRs.

### Important limitations of the sample code

- Represents only a **subset** of policy. Does not implement SLAs, release-specific critical debt gates, baseline migrations, cryptographic waiver provenance, or security attribution.
- The input report must come from **trusted CI**, never allowing PR authors to edit `scanner_health`, `classification`, `approved`, or `scope_matches`.
- In practice, `FALSE_POSITIVE` and `FIXED_VERIFIED` must have **evidence and signatures/approvals**, not just JSON labels.
- `PERSISTING` not blocking here **does not mean accepted risk**; a real release gate must evaluate confirmed criticals, SLAs, waivers, and freshness.
- Exiting 1 on `REVIEW_REQUIRED` prevents **auto-merge** before triage; CI/branch protection can surface a distinct review state.
- Printed reasons contain only **finding IDs/generic labels**, never printing raw source snippets, tokens, or HTTP exchanges.
- `date.today()` runs in the CI environment; use UTC and consistent timezone semantics if waiver deadlines include hours/minutes.
- The sample code does not perform full JSON Schema validation; production readiness requires schema validation, provenance, signed approvals, and branch testing.

## 15. Testing the policy gate itself, not only the application

A quality gate is also **logic code prone to bugs**. A careless change like `verification != "CONFIRMED" => PASS` can turn every unverified finding green.

### Minimum test matrix

| Case | Input | Expected gate |
|---|---|---|
| `GATE-01` | New, confirmed HIGH, tool health PASS | `BLOCK` |
| `GATE-02` | New, confirmed LOW, policy track | `PASS_WITHIN_SCOPE` and backlog |
| `GATE-03` | New, unverified HIGH | `REVIEW_REQUIRED`, no auto-merge |
| `GATE-04` | Existing MEDIUM within SLA only | PR may PASS, backlog stays open |
| `GATE-05` | `ACCEPTED_RISK` finding without valid waiver | `BLOCK` |
| `GATE-06` | Waiver expired by one day | `BLOCK` or review per policy |
| `GATE-07` | Unexpired waiver for different route/tenant | Must not apply |
| `GATE-08` | Semgrep or CodeQL FAIL | `SCAN_FAILED/BLOCK` |
| `GATE-09` | CodeQL missing a module | `SCAN_INCOMPLETE/BLOCK` |
| `GATE-10` | Report has unknown critical policy enum/field | `POLICY_ERROR/BLOCK` |
| `GATE-11` | Zero findings and coverage PASS | `PASS_WITHIN_SCOPE` |
| `GATE-12` | 0 findings but ZAP only reached login | `SCAN_INCOMPLETE` |
| `GATE-13` | 1 finding with two tool alerts | Deduplicate to canonical finding |
| `GATE-14` | Rule pack change triggers 20 alerts on legacy code | `NEW_BY_RULE`, review attribution |
| `GATE-15` | Finding disappears because rule was disabled | Not `FIXED_VERIFIED` |
| `GATE-16` | Regression of previously fixed finding | Gate per regression policy |
| `GATE-17` | Stale full scan past deadline | Release gate escalate/block |
| `GATE-18` | Sanitizer fails to understand SARIF schema | `REPORT_UNVERIFIED/BLOCK` |

### Testing with mock policy fixtures

You can create illustrative JSON copies for each case (without secrets), run an offline test suite, and assert decisions. For complex policies with owner approvals and SLAs, integration tests across **issue tracker, waiver store, CI status checks, and reporter** are needed—not just unit tests of `evaluate()`.

### Policy invariants that must hold across versions

- Tool version upgrades do not silently turn confirmed HIGH into PASS.
- Disabling a required scanner does not make the gate pass.
- Expired waivers do not auto-renew.
- A single finding with multiple alerts does not inflate debt KPIs.
- Shifting source line numbers does not create a fake "fixed" status.
- PR authors cannot self-grant waivers or alter verified states.
- Failing report sanitizers never fall back to uploading raw artifacts.
- Only reviewed policy changes apply to protected branches.

## 16. Integrating Semgrep into the new-issue and legacy-debt gate

**Semgrep** can use organizational rule packs and produce JSON/SARIF output for normalization. How the engine analyzes changed files, taint propagation, or interfile flows depends on version/edition/configuration; do not lump all modes together as "Semgrep scan diff."

### PR loop

1. Check out the exact PR head and identify the base commit.
2. Run high-signal rules appropriate for the language/service.
3. Confirm the scanner covered the full required scope (or clearly record diff scope).
4. Normalize rule ID, file/symbol, and taint data when available.
5. Classify new findings against a **compatible** baseline.
6. Triage new critical/high findings and evaluate the gate; do not copy raw code snippets into PRs.
7. Create/link backlog tasks for medium/low per policy.

**Illustrative** command example:

```bash
# Project must have an approved ruleset and a pinned CLI version.
semgrep scan --config rules/security --json \
  --output restricted-semgrep-results.json .
```

**Do not treat exit code 0 as "zero vulnerabilities."** The CLI may return different exit statuses depending on flags/commands; read JSON output, tool diagnostics, and design the gate explicitly. The JSON file may contain code snippets with secrets; publish only a **sanitized summary**.

### Full scan loop

- Run across all approved modules and a broader rule profile if appropriate.
- Count parser errors, config errors, and excluded paths; do not let skips grow unseen by the dashboard.
- Deduplicate results across PR and full scans; evaluate `NEW_BY_RULE`.
- Prioritize debt reduction in reusable helpers or internal libraries causing many findings.
- Do not treat alert drops from whole-file ignores as progress.
- If updated Semgrep rules produce 100 new alerts on legacy code, run a **triage/migration wave** rather than blaming the latest PR.

### Common false positives

- `getHeader("X-Forwarded-Host")` used only for non-sensitive metadata after trusted proxy overwrite.
- `innerHTML` receiving fixed markup constants with no user input.
- `findById` guarded by owner/tenant policy in the service layer before returning a response.
- Input passed through a proper sanitizer whose wrapper the rule does not model.

When suppressing, record **reason, scope, and test**; do not disable a rule repository-wide over a few expected matches.

## 17. Integrating CodeQL into the gate via query/dataflow and extraction health

**CodeQL** helps trace more complex data paths than pattern matching, but depends on extraction and modeling. Each language/build requires proper setup.

### Two layers of a CodeQL gate

**Extraction/query health layer:**

- Correct commit and build configuration.
- All required modules/languages extracted.
- No ignored extractor errors or missing critical framework models.
- Query packs/versions and suites recorded in the manifest.
- Valid SARIF and readable diagnostics.
- Raw SARIF snippets/dataflows not exposed to unauthorized audiences.

**Finding policy layer:**

- Normalize results by query ID + source/sink signature.
- Tie new findings to code paths and evidence, not line numbers alone.
- Distinguish new queries catching old code from actual changes creating new reachability.
- When a query finds a real taint path, evaluate validation, context, and runtime.
- Route confirmed high/critical to the gate per policy; legacy debt to backlog/SLA.

### When models change

A newer CodeQL version may interpret a Spring controller annotation or custom sanitizer differently. Results may:

- Add findings without code changes.
- Reduce false positives because the model recognizes a sanitizer.
- Alter codeflow paths while the root cause stays identical.
- Split/merge findings due to query migration.

In that case, **compare with a detector-migration label** instead of using a raw alert diff to judge PR quality.

### Commonly confused states

A CodeQL job producing empty SARIF because **the database lacked the proper source** can look like "0 alerts." Scan integrity must FAIL if modules were not extracted. Similarly, a failed SARIF upload or broken reporter does not mean the engine analyzed safely.

## 18. Integrating ZAP into the gate with DAST evidence by role, state, and route

ZAP generates evidence against a deployed application, so **DAST comparison baselines are not just commits**. You need staging deployment digests, auth identities, fixtures, route discovery, request budgets, and scanner policies.

### Example authorization check on a mock orders API

```text
Baseline ALLOW:
    buyer-A creates test order in tenant T1
    buyer-A GET /api/orders/{id} -> 200

Negative:
    buyer-B, same tenant but different owner
    GET same {id} -> expected DENY

If buyer-B receives object fields -> potential BOLA.
If every request gets 401 -> auth setup failed, not BOLA fixed.
If {id} does not exist -> 404 does not prove policy is correct.
```

A confirmed BOLA finding that reappears after being fixed is a **regression**, and must be treated strictly per policy even without a direct controller diff.

### DAST findings should not be compared by raw URL

For example, `/api/orders/ord-test-101` and `/api/orders/ord-test-202` may share the same route and issue. Use **route template, method, input parameter class, actor/tenant/state, and issue type** when normalizing.

### ZAP alerts requiring manual verification

- Reflected XSS: check browser context, HTML text/attribute/DOM, and auto-escaping; reflection alone is not script execution.
- Cookie flags: verify actual `Set-Cookie`, domain/path, scheme, and policy.
- Missing security headers: confirm response type and whether the application requires the header.
- SQLi: verify using synthetic data and controlled oracles; do not treat a single scanner alert as confirmed.
- Authentication/authorization: generic ZAP does not replace a user/tenant/object permission matrix.

### Splitting DAST schedules

**PR/post-deploy:** Smoke tests, API contract/security regressions, appropriate passive scans.

**Scheduled:** Discovery and broader role/state combinations, with active scans on isolated staging **if approved**.

A quality gate should not demand active scans on production to hit "100%." Items that cannot be tested safely must be recorded as **COVERAGE_GAP** with a compensating plan/control, never turned into a fake pass.

## 19. Merging two scan cycles: new findings, legacy debt, and fix verification

A unified summary table can be produced for a release candidate:

| Canonical finding | Source | Prior state | Current state | Decision |
|---|---|---|---|---|
| `SEC-001` | Semgrep + CodeQL | Absent | Newly introduced, confirmed high | Block PR |
| `SEC-002` | ZAP + API test | Fixed verified | Reopened, confirmed high | Block release/related PR |
| `SEC-003` | Semgrep | Existing | In remediation, medium, within SLA | Track backlog |
| `SEC-004` | CodeQL | Absent in old scan | New by query version | Review attribution |
| `SEC-005` | ZAP | Existing confirmed | Not reobserved, auth scan incomplete | Do not close as fixed |
| `SEC-006` | Semgrep | Existing | False positive with valid evidence | Narrow suppress/re-review on context change |
| `SEC-007` | CodeQL | Existing confirmed | Unexpired approved waiver, scope matches | Pass with exception per policy |
| `SEC-008` | ZAP | Existing confirmed | Waiver expired | Block/escalate |

### Conditions for a release to proceed

A release may contain **remaining legacy debt**, provided it satisfies policy:

- No unwaived newly introduced high/critical issues or prohibited regressions.
- No overdue confirmed critical/high backlog items in release-blocking categories.
- Waivers are active, owned, and match the artifact/route scope.
- SAST/DAST integrity covers required scope and results are fresh.
- Remediation plans are actively executed, not merely parked in the backlog.
- All reports/evidence fragments are shared only through approved channels.

If an emergency fix is needed before full DAST finishes, the organization may have an **emergency release exception workflow** with approval and compensating controls. That is different from editing the gate to always PASS.

## 20. Integrating the gate into CI/CD via three job groups

A transparent pipeline should separate:

```mermaid
flowchart TD
    A["PR / merge / release candidate"] --> B["SAST: Semgrep / CodeQL"]
    A --> C["Tests: unit/integration/security regression"]
    C --> D["Staging with fixtures and scope"]
    D --> E["DAST: ZAP/passive/guided"]
    B --> F["Tool health + normalize findings"]
    E --> F
    F --> G["Baseline + policy + waiver validation"]
    G --> H["Sanitized security summary"]
    H --> I{"Integrity + security + publication gates"}
    I -->|PASS| J["Required status check passed"]
    I -->|BLOCK| K["Do not promote; fix and rescan"]
    I -->|REVIEW| L["Owner and approval workflow"]
```

### Job A — Collect

- Check out exact SHA with read-limited source permissions.
- Run Semgrep/CodeQL with approved versions/rulesets.
- For ZAP, use isolated staging, test identities, and permitted scope.
- Store diagnostics and raw data in restricted storage if justified.
- Record provenance and health, including errors/timeouts.

### Job B — Normalize and evaluate

- Parse schema matching exact tool version; reject unknown formats rather than copying raw text.
- Sanitize source snippets, cookies, and HTTP messages.
- Deduplicate by canonical finding ID; compare compatible baselines.
- Read waiver/issue states **from trusted sources**, not JSON submitted by the PR author.
- Evaluate policy version, scan integrity, new/regressions, overdue debt, and publication.
- Emit **a status check with reasons**, not just a raw number.

### Job C — Publish and enforce

- Publish only authorized summaries.
- Branch protection requires mandatory checks to pass.
- For `REVIEW_REQUIRED`, require an authorized approver per policy; do not flip the check to PASS without a decision.
- Before release, run **release-level policy** checking full-scan freshness, debt SLAs, and waiver expiry.
- When a job fails or scope is missing, display `SCAN_FAILED/INCOMPLETE` rather than treating it as zero findings.

### GitHub Actions: illustrative skeleton

```yaml
name: security-quality-gate

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  sast:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - name: Run approved scanners
        run: |
          # Replace with configured and version-pinned
          # Semgrep + CodeQL steps for the project.
          echo "Implement approved SAST steps"

  security-gate:
    needs: [sast]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - name: Evaluate approved normalized report
        run: |
          # Report must come from a trusted scan source with
          # verified schema, provenance, and waiver store.
          # Do not use raw SARIF/HAR directly as PR comments.
          echo "Implement normalized report evaluation"
```

**Important:** This is only a **job-flow skeleton**, not a security-ready workflow. `echo` performs no scan or gate, so running the example verbatim and seeing green **must not be treated as security protection**.

A real implementation must add:

- Actions/tool versions pinned per supply-chain policy.
- Required scanners with proper config and permissions.
- Trusted CI runner generation, transfer, and validation of reports.
- Baseline/waiver service with separated access control and audit.
- Fail-closed gate logic, with status checks enforced by branch protection.
- Restricted artifact storage and sanitized report publication.
- Scheduled full scans/release gating to avoid coverage gaps.
- Unit/integration tests for the policy engine itself.

Do not use `continue-on-error: true` or `if: always()` and treat the scan job as PASSED; if diagnostics must be collected on FAIL, preserve failure states and explicit evaluation conditions.

## 21. Measuring debt reduction without creating incentives to game metrics

If the only KPI is "fewer alerts is better," people may disable rules, drop modules, or bulk-suppress. Measure **both scan quality and remediation quality**.

### Suggested metric set

| Metric | Meaning | Denominator note |
|---|---|---|
| New violations blocked | Confirmed new high/critical prevented by gate | By finding, not by tool alert |
| Existing confirmed open | Open canonical findings in backlog | Deduplicated; report accepted risk separately |
| Fixed verified rate | Verified fixed findings / findings scheduled for fix | Must have matching tests and artifact |
| Overdue count | Open findings past SLA | By risk tier and owner |
| Aging distribution | Age 0–30, 31–60, 61–90, >90 days | Measured from first confirmed/first seen per policy |
| Net new debt | New confirmed + reopened − fixed verified | Never infer from scanner-only diffs |
| Risk-weighted debt | Debt score by risk/exposure/age | Internal metric only, with governance |
| Triage throughput | Findings triaged with evidence / period | Do not turn unverified items into FP |
| False positive rate | Evidenced FP / triaged alerts | High untriaged volume skews the rate |
| Scan integrity | Jobs covering required modules/rules/roles / expected jobs | Separate scan FAIL/INCOMPLETE |
| Coverage drift | Scope additions/removals across repos/routes | Missing findings ≠ fixed |
| Waiver expiry health | Expired/unreviewed waivers | No auto-renewal |
| Regression count | Verified fixed findings that reappear | Gate per policy |
| Release gate freshness | Time since last valid full scan | Do not update on failed scans |

### Annotated burndown charts

```text
Week       0    2    4    6    8
Open High  36   34   30   27   22
Fixed      —    2    4    5    5
New High   —    0    0    2    0
Scope      v1   v1   v1   v1   v1
```

Numbers are **simulated**, and `Fixed` in the table represents verified fixes per interval, which do not sum horizontally to the total change because of reopenings, reclassifications, and triage; a real report requires a **reconciliation table** for all transitions.

If rule versions or module counts change between weeks 6–8, annotate the chart with the detector/scope change marker, or regenerate historical series under the same configuration where feasible. Do not "smooth" the chart by hiding changes.

### Lead indicators and lag indicators

**Lead:** Percentage of PRs with complete checks, age of untriaged findings, coverage, rate of soon-to-expire waivers, review latency.

**Lag:** Open confirmed count, overdue count, regressions, and incidents. Effective governance needs both: a dashboard with dropping alerts alongside rising scanner failures is a bad sign.

## 22. Rule, scope, or baseline changes: require transition management

When enabling new CodeQL queries or Semgrep rules, many new alerts may appear. If the gate immediately blocks all of them as "newly introduced," developers will view the policy as unfair. If all are exempted, the program misses real vulnerabilities.

### Controlled migration workflow

1. **Announce detector changes:** Ruleset version, query pack, model, service/language scope.
2. Run side-by-side/comparison on a **selected commit** if tooling supports it.
3. Label findings surfaced by expanded detection as `NEW_BY_RULE` or `NEW_BY_SCOPE`.
4. Triage by risk rather than assuming all are legacy debt or false positives.
5. For reachable confirmed high/critical issues, remediate urgently per policy even in old code.
6. Create backlog items with owners and deadlines for verified items; plan reduction.
7. Update fingerprints/baseline mappings with audit; do not erase history.
8. After migration, resume strict gating on **newly introduced** under the new profile.
9. Monitor coverage/rule counts to ensure migration did not inadvertently degrade detection.

**Do not force new-by-rule classification before evidence confirms it:** code changes, new routes, or policy changes may happen simultaneously. If data is insufficient, record `ATTRIBUTION_PENDING` and review.

### Moving from report-only to blocking

A team newly adopting SAST may choose:

- **Observation window:** Collect alerts, triage FPs, measure performance and coverage.
- **Warning gate:** Emit statuses/tickets without blocking certain groups under a time-bound policy.
- **Enforced gate:** Block confirmed new high/critical, regressions, and scan integrity failures.
- **Debt ratchet:** Apply declining caps to confirmed backlog once inventory/owners exist.
- **Release risk gate:** Enforce critical/overdue/high-risk waivers and full-scan freshness.

This is a governance roadmap, not a license to ignore dangerous confirmed vulnerabilities during trial periods.

## 23. Practical scenario: applying the gate to a Java/Spring + SPA service

**Hypothetical system:** `orders-api` has a Spring Boot backend, React frontend, 24 REST operations, and three roles: `anonymous`, `buyer`, `support`. DAST uses isolated staging and two synthetic buyers in the same tenant. The repo runs Semgrep on PRs and scheduled full CodeQL; ZAP passive/guided DAST runs post-deploy.

### Initial snapshot

| Backlog state | Mock count |
|---|---:|
| Confirmed Critical | 1 |
| Confirmed High | 18 |
| Confirmed Medium | 42 |
| Needs verification | 11 |
| Approved false positives | 7 |
| Unexpired accepted risk | 2 |

**Task 1 — Define the two-tier policy.** Write the PR gate table: BLOCK new confirmed high/critical, require pre-merge review for unverified high, do not block unrelated PRs for existing medium within SLA. Write the release gate: overdue confirmed critical or expired waivers must escalate/block per policy; stale full scans cannot pass.

**Task 2 — Normalize data and baseline.** Record base/head SHAs, rulesets, modules, tool versions, auth roles/states, and artifacts. Explain why the 11 needs-verification items cannot be called confirmed.

**Task 3 — Handle five events.**

| Event | Expected decision |
|---|---|
| PR adds a controller calling legacy SQL concat | `NEWLY_REACHABLE`, evaluate source-to-sink, block if confirmed high |
| New CodeQL query catches legacy code | `NEW_BY_RULE`, triage and manage in backlog |
| ZAP sees only 401 after token expires | `SCAN_INCOMPLETE`, do not close findings |
| Semgrep `innerHTML` receives reviewed constant | Possible FP; narrow suppression with evidence |
| Previously fixed high finding reappears after refactor | `REGRESSION`, handle per gate |

**Task 4 — Build a debt reduction plan.** For the 18 confirmed highs, propose milestones reducing to 12 after 4 weeks, 6 after 8 weeks, and 0/explicitly approved exceptions after 12 weeks, aligned with real capacity. Group remediation batches by root cause: SQL parameterization, centralized authorization, DOM text sinks. Assign owners, capacity, and regression tests.

**Task 5 — Test policy logic.** Create test cases for new high, existing medium, expired waiver, missing CodeQL module, ZAP auth failure, and parser error. Each case has an expected `PASS/BLOCK/REVIEW` and reason code; do not use reports containing real tokens.

**Task 6 — Exception case.** A secondary service has a verified risk that cannot be fixed immediately. Write a waiver with approving owner, impact, scope, compensating controls, deadline, and review triggers. Explain why clicking "dismiss alert" does not replace a waiver.

**Task 7 — Final report.** Report counts of new, persisting, fixed verified, reopened, accepted risk, scan integrity, coverage, and burndown progress. Publish a sanitized summary via CI; keep raw ZAP/SARIF restricted if needed.

### Sample submission table

```yaml
exercise: QUALITY-GATES-002
service: orders-api
environment: isolated-staging
policy_version: security-gate-v1
baseline:
  commit: approved-base-commit
  scanner_versions: to-be-verified
  scope: approved-modules-and-routes
pr_gate:
  new_confirmed_high: BLOCK
  new_unverified_high: REVIEW_REQUIRED
  existing_medium_within_sla: TRACK
release_gate:
  overdue_confirmed_critical: ESCALATE_OR_BLOCK
  scanner_health_failure: BLOCK
backlog:
  high_initial: 18
  high_target_week4: 12
  high_target_week8: 6
  high_target_week12: 0
  owner: service-and-appsec-owners
validation: DESIGN_ONLY
```

This is a **design exercise**; `DESIGN_ONLY` does not mean the gate has run successfully or that the policy has been approved.

## 24. Self-check questions

1. **Why not block every PR over all 180 legacy alerts?** Because the new-issue gate and backlog management have different goals; legacy debt must be handled via owners/SLAs without paralyzing delivery.
2. **Does "not blocking legacy issues" mean "risk accepted"?** No. Risk acceptance is a distinct authorized decision with scope and expiry.
3. **If a finding appears only after a CodeQL rule pack update, did the PR create it?** Not by default; classify as `NEW_BY_RULE` and triage.
4. **Why are line numbers insufficient for fingerprinting?** Refactors shift lines while root causes remain; there can also be multiple distinct exploit paths.
5. **If both Semgrep and CodeQL flag an SQLi, how many findings are counted?** Depends on root cause and impact paths; canonical deduplication requires evidence, not blindly counting tool alerts.
6. **Is a scanner-reported HIGH severity automatically confirmed?** No. Source, sink, reachability, and verification conditions are required.
7. **If ZAP gets 401 on all protected APIs, does the gate pass for zero alerts?** No; `SCAN_INCOMPLETE`.
8. **If a finding disappears after excluding a file, can it be marked fixed?** No; that is a coverage regression.
9. **Is a false positive the same as accepted risk?** No. An FP is an alert proven wrong in verified scope; accepted risk acknowledges a real remaining risk.
10. **Can we suppress an entire rule to clear debt quickly?** No; suppressions must be narrow, justified, evidenced, and reviewed.
11. **Does an expired waiver auto-renew if unfixed?** No; it requires review/approval per policy.
12. **Are legacy-debt SLAs and the new-issue gate completely independent?** No. Overdue confirmed criticals can block a release even if not introduced by the new PR.
13. **If backlog drops from 36 to 20 solely from a rule change, is that real improvement?** Cannot be concluded when scope/detector changed.
14. **What is a ratchet used for?** To set a ceiling preventing reduced debt metrics from rising again, alongside per-finding risk management.
15. **May a PR author edit `verification=FALSE_POSITIVE` in gate inputs?** No. States/approvals must come from trusted sources with audit.
16. **Why enforce gate integrity before finding counts?** Because tool failure or missing scope can produce a fake 0 alerts.
17. **Does mitigating a critical XSS via CSP count as fixed XSS?** No if the unsafe output sink still exists; fix the root cause.
18. **Can a release pass while medium debt remains?** Possibly under policy if managed within SLA and violating no release thresholds.
19. **Does the number of new findings in a full scan equal the vulnerabilities created that week?** No; rule, scope, or deployment changes may be responsible.
20. **When is `FIXED_VERIFIED` marked?** After fixing the root cause and re-verifying on the proper artifact with full scanner/test coverage.
21. **Is a PR self-declared `scope_matches=true` waiver trustworthy?** No; it must be computed/verified by an authorized system against approved records.
22. **Should a HAR report containing cookies be pasted into a PR comment to convince reviewers?** No; use a sanitized summary and restricted reference.
23. **Does a green quality gate prove an application has zero vulnerabilities?** No; only that policy was met within the tested scope, tools, and time.
24. **How should debt reduction progress be measured?** Open/overdue confirmed counts, verified fixes, debt age, risk tiers, scanner coverage, and change provenance.

## 25. Quality gate and debt plan implementation checklist

- [ ] Separate the PR/new-code gate from the release/full-product risk gate.
- [ ] Clearly define `NEWLY_INTRODUCED`, `NEWLY_REACHABLE`, `NEW_BY_RULE`, `REGRESSION`, and `PERSISTING`.
- [ ] Baseline includes source commit, rule/query versions, tool versions, scope, and scanner health.
- [ ] Distinguish analysis scope from reporting/gating scope.
- [ ] Have a canonical finding schema and reviewed deduplication; do not use tokens/PII as fingerprints.
- [ ] Every finding has risk tier, confidence, root cause, asset, owner, deadline, and evidence reference.
- [ ] Confirmed new critical/high and regressions are gated per policy; unverified highs undergo time-bound review.
- [ ] Existing findings are not automatically treated as accepted risk just for being in the baseline.
- [ ] Overdue confirmed critical/high items escalate and can block releases.
- [ ] False positives have evidence, narrow suppression, and re-check triggers.
- [ ] Waivers have an authorized approver, scope, compensating controls, expiry, and review triggers.
- [ ] Expired waivers do not auto-renew; PR authors cannot self-grant exceptions.
- [ ] Maintain a backlog reduction plan by root cause, capacity, owner, and milestones.
- [ ] Ratchet/burndown does not drop artificially from disabling rules, losing scope, or changing detectors.
- [ ] Semgrep and CodeQL check scan/extraction/query health before gate decisions.
- [ ] ZAP/DAST uses isolated staging, valid auth, route/role/state coverage, and impact limits.
- [ ] Scanner failures, missing modules, bad baselines, or parser errors never turn into PASS.
- [ ] Reports contain only safe metadata; raw SARIF/HAR/credentials stay restricted if retained.
- [ ] Gate policy is versioned and has unit/integration tests for PASS/BLOCK/REVIEW.
- [ ] Branch protection/release pipelines genuinely require the status check, not just a dashboard display.
- [ ] Disappearing findings are not auto-closed without verifying root cause and the new artifact.
- [ ] Track open debt, overdue counts, verified fixes, regressions, false positives, and scan freshness.
- [ ] Rule pack/scope migrations are reviewed and mapped to avoid misattributing new issues.
- [ ] Reports and dashboards explain **why the gate decided as it did**, not merely green/red.
- [ ] Content remains pending separate academic QA; do not treat this document as an approved organizational policy.

**Conclusion:** A valuable DevSecOps quality gate must keep two promises simultaneously: **prevent introducing new risk** and **drive existing risks down through a substantive reduction plan**. A baseline enables comparison rather than granting immunity; false positives differ from accepted risks; and a vanishing finding is not enough to declare a fix. **Semgrep and CodeQL** identify and link source code paths, **ZAP/DAST** verifies behavior in running environments, and CI/CD enforces **scan completeness checks, policy evaluation, exception governance, and remediation evidence**. When every finding has an owner, deadline, and regression test, teams can sustain delivery without using speed as an excuse for unbounded security debt.
