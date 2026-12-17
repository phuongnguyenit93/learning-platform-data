# SAST Reports Many Findings but the Team Lacks Verification Capacity

## Lesson Objectives and Context

On Monday morning, a Java/Spring development team's pipeline reported **1,286 findings from Semgrep and CodeQL** after expanding its rule pack. The team has only two engineers who can perform deep verification, each dedicating about two hours per day to AppSec. The product manager demands no release delays; engineers want to "turn off the noisy rules"; and the security manager worries a critical vulnerability is buried among thousands of alerts. **How can the team avoid missing high-impact risks without manually inspecting every single alert?**

This is a common operational scenario: **finding volume exceeds verification capacity**. The solution is neither labeling every finding a confirmed vulnerability nor mass-marking alerts as *false positives* just to turn CI green. You need to build an **evidence-backed triage system with measurable coverage and processing capacity, risk-based queues, verification loops, and explicit accountability for unverified items**.

This lesson belongs to the **Real-World Scenarios** chapter of the **DEVSECOPS_SAST_DAST** module. According to the module description, learners must **distinguish SAST from DAST, verify vulnerabilities with Semgrep, CodeQL, and OWASP ZAP, and integrate checks into CI/CD**. The focus here is **designing a response when SAST results exceed triage capacity**: when source analysis is needed, when test/staging DAST is appropriate, when alerts may enter a managed backlog, and when a release must stop.

After this lesson, learners will be able to:

1. Distinguish **raw alert, canonical case, true positive (TP), false positive (FP), unknown, not evaluated**, and **accepted risk**.
2. Preserve **scan result integrity** when rule packs are upgraded or CI uploads fail, avoiding turning scanner errors into "0 issues."
3. Deduplicate and group findings by **root cause/source–sink**, prioritizing by **impact, exposure, exploit path, confidence, and evidence**.
4. Calculate **triage capacity, backlog burn-down, arrival rate, WIP limits, and SLAs** using metrics with proper denominators.
5. Apply **deep review for high-risk groups, stratified sampling for the remainder, and escalation when evidence is insufficient**.
6. Combine **Semgrep and CodeQL** for source/data-flow inspection with **ZAP and integration tests** on authorized staging when runtime evidence is required.
7. Build **CI quality gates, security gates, and waivers** without forcing every legacy unknown to block every PR or letting confirmed critical issues slip through.
8. Write reports stating **what was verified, what was not verified, remaining risk, owner, deadline, and confidence level**.

> **Safety and boundaries:** Service names, codebases, findings, tickets, durations, and figures are **synthetic examples**. Only test authorized repositories, test accounts, and staging targets; never scan third parties, never use real user data, and never enable active ZAP scans outside the Rules of Engagement (ROE). Code/configurations are **illustrative** and must be verified against the actual engine, plan, version, and CI host. No scanners were executed and no STEP 6 QA cycle was run while authoring this lesson.

## 1. Identifying the Problem: 1,286 Alerts Do Not Equal 1,286 Vulnerabilities

### 1.1. Easily Confused Terms

| Term | Practical Meaning | Common Mistake |
| --- | --- | --- |
| **Raw observation** | Detector reports a match on a path/location in a single run | Counting it as a confirmed vulnerability |
| **Canonical case** | Group of observations likely sharing the same root cause | Merging all alerts with the same CWE |
| **Candidate** | Hypothesis requiring verification | Assuming it is TP or FP |
| **Confirmed TP** | Evidence proves the case is a real flaw within scope | Claiming it is exploitable from the Internet |
| **Reviewed FP** | Evidence proves the rule does not represent a real vulnerability | Using FP as a shortcut to meet deadlines |
| **Unknown** | Insufficient evidence or no reviewer yet | Treating it as clean |
| **Not evaluated** | Required scope was not validly analyzed by the scanner | Calling it a true negative |

**Accepted risk** is an approved decision to accept the risk of a real flaw; it **does not turn a flaw into an FP**. Likewise, a scanner failing to evaluate a module is not evidence that the module is secure.

### 1.2. Why Does Alert Count Explode?

- Enabling additional Semgrep rules or upgrading the CodeQL query suite.
- Expanding taint/source/sink models.
- Switching from changed-file scans to full-repo scans.
- Previously skipped modules in CodeQL are now extracted completely.
- An unsafe helper is called at hundreds of call sites.
- Line numbers or fingerprints change, causing old tickets to be counted as new.
- Two tools detect the same source→sink across multiple repeated PRs.
- Generated or vendor code enters the scan scope.
- CI collectors record multiple retries of the same commit.
- Parser or upload errors make two periods non-comparable.

Do not assume an alert spike is a detector bug: **pre-existing flaws may simply be detected for the first time**. Nor assume an alert drop is good news: failed query loads or overly broad ignores can hide risk.

### 1.3. The First Questions to Ask

1. Which **source SHA, tool version, and rule/query revision** produced these results?
2. Were **planned vs. actual files/modules/languages** fully analyzed?
3. Were there any **scanner errors/timeouts/skips/upload failures**?
4. After normalization, how many **canonical root causes** exist?
5. How many alerts are **new on changed code** versus legacy?
6. Are **auth/payment/tenant/PII/secret/shared trust boundaries** involved?
7. Who is the owner, and what are the triage deadline, escalation path, and release decision?

If questions 1–3 cannot be answered, do not make a security verdict based solely on raw alert counts.

### 1.4. Response Workflow Diagram

~~~mermaid
flowchart TD
    A["1,286 SAST observations"] --> B["Validate execution, scope, provenance"]
    B --> C{"Assessment valid?"}
    C -->|No| D["QUALITY_GAP: fix/re-run, retain credible findings"]
    C -->|Yes| E["Normalize and deduplicate cases"]
    E --> F["Risk queue: impact, exposure, evidence, changes"]
    F --> G{"Urgent impact/exploit signal?"}
    G -->|Yes| H["Immediate reviewer and security escalation"]
    G -->|No| I["Managed queue, sampling, due dates"]
    H --> J["Source review and approved regression"]
    I --> J
    J --> K{"Technical verdict"}
    K -->|TP| L["Remediate / approved acceptance / verify"]
    K -->|FP| M["Evidence-backed close + tune rule"]
    K -->|Unknown| N["Keep explicit unverified risk"]
    D --> O["Quality and security release decision"]
    L --> O
    M --> O
    N --> O
~~~

Not every finding needs ZAP. **DAST is a supplementary option when runtime behavior genuinely needs verification and the ROE permits it**.

## 2. Separating Application Flaws from Assessment Process Failures

### 2.1. Tool Failure Does Not Mean Zero Vulnerabilities

CodeQL outputs SARIF with `results: []` while failing to extract the `payments` module: this is a **scan coverage failure**. Conversely, CodeQL may still find a TP in the `api` module even though `payments` was not evaluated. Retain both **valid findings** and **coverage gaps** simultaneously.

| Situation | Assessment | Finding |
| --- | --- | --- |
| Semgrep rules/files complete, 20 matches | Valid scope | 20 candidates |
| Semgrep parse fails on 40/200 files | Partial | Keep candidates, missing coverage |
| CodeQL missing a critical module | Incomplete full | Keep observed findings |
| Local CodeQL analysis valid, SARIF upload 403 | Analysis valid, delivery failed | Findings still exist |
| ZAP only reaches login | Protected DAST incomplete | Do not declare API clean |
| Confirmed SQLi fixed and retested | Valid targeted regression | FIXED_VERIFIED may be appropriate |

### 2.2. Evidence Contract

~~~yaml
# Internal assessment schema, not a native scanner config.
assessment:
  id: "ASSESS-2026-117"
  service: "payment-api"
  source_sha: "synthetic-revision"
  artifact_digest: "synthetic-image-digest"
  tool: "codeql"
  engine_version: "reviewed-version"
  query_revision: "approved-suite-R7"
  planned_modules: ["api", "domain", "payments"]
  evaluated_modules: ["api", "domain", "payments"]
  execution: "COMPLETED"
  diagnostics: "NO_REQUIRED_QUERY_FAILURES"
  report_integrity: "VALID_SARIF"
  report_upload: "COMPLETED"
  assessment_quality: "COMPLETE_FOR_PLANNED_SCOPE"
  raw_alerts: 130
  canonical_cases: "TO_BE_NORMALIZED"
  reviewer_status: "PENDING"
~~~

These fields must be verified from logs, diagnostics, and provenance; **do not hard-code them based on a green CI status**. Never place raw credentials or PII in public artifacts.

### 2.3. A False-Pass Pattern in CI

~~~text
Scanner rule pack download failed
Wrapper ignored exit code
Normalizer wrote empty [] report
Security gate counted 0 issues -> ALLOW
~~~

Or:

~~~text
Required CodeQL modules: api, domain, payments
Observed extraction: api only
SARIF upload accepted
Dashboard: 0 critical alerts
~~~

Neither case satisfies a full assessment. **Execution, coverage/report validity, findings, and release decision** should be four separate outputs.

### 2.4. Two Gates, Two Owners

- **Assessment quality gate:** platform/scanner owner is accountable for source/rules/queries, extraction, completion, and report integrity.
- **Security gate:** AppSec/service owner/risk approver is accountable for confirmed issues, urgent unknowns, waivers, and release decisions.

A job can simultaneously have missing coverage and a confirmed critical vulnerability. The report must preserve **all reasons**, never returning early in a way that hides either problem.

### 2.5. Case Registry States

~~~text
NEW_RAW
DEDUPED_PENDING_TRIAGE
NEEDS_INVESTIGATION
IN_REVIEW
CONFIRMED_OPEN
FALSE_POSITIVE_REVIEWED
FIX_PENDING_VERIFICATION
FIXED_VERIFIED
ACCEPTED_RISK_WITH_EXPIRY
SUPPRESSED_WITH_EVIDENCE
NOT_EVALUATED_OR_QUALITY_GAP
~~~

This is an illustrative taxonomy, not mandatory native statuses in Semgrep/CodeQL. **Unknown does not automatically become FP just because it is old**.

## 3. Distinct Roles of SAST, DAST, and Other Checks

### 3.1. Semgrep/CodeQL Answer Questions About Source Code

Semgrep is useful for **pattern matching and certain data-flow/taint checks depending on rules and engine**, while CodeQL analyzes a **code database/queries/data flow** with build/extraction dependencies. Both help identify untrusted input sources, SQL/OS/file/template sinks, security guards, sanitizers, call paths, and fix locations.

A static match **does not prove exploitability on its own**: the source may be unreachable from untrusted callers, a guard may exist outside the model, or the code may be dead. Business policy and context must be reviewed.

### 3.2. ZAP Observes Runtime, Not a Mandatory Step for Every Alert

OWASP ZAP can observe HTTP headers/cookies/responses, reached routes, and certain runtime security signals on **authorized staging**. However, ZAP does not automatically prove every data flow, nor does a spider automatically test all authorization logic. An authenticated ZAP job whose session expires may only see the login page and be miscounted as a clean API.

### 3.3. Choosing the Right Verification Method

| Candidate | Source Review | Runtime Verification When Needed | Safety |
| --- | --- | --- | --- |
| Unsafe SQL construction | Input→sink, parameter binding | Integration fixture or approved staging | Never test against production data |
| Hardcoded secret-looking value | Origin, usage, exposure, token format | Do not test live credentials directly | Treat active secrets via incident process |
| Missing authorization guard | User/object/tenant policy | A/B owned fixture integration tests | WAF 403 differs from app AuthZ |
| XSS sink | Source/encoding/context | Controlled browser/staging | Never inject payloads affecting real users |
| Dependency advisory | Applicability, affected version/reachability | Authorized targeted check if needed | Advisory alone does not prove exploitability |
| Cookie/header config | Source/edge config | Passive ZAP on the right staging target | Correct target and role |
| Weak random source | Token usage and entropy contract | Isolated generator tests | Never harvest real session tokens |
| CI secret exposure | Workflow trust boundary | Fake secrets/test pipeline | Never log production secrets |

### 3.4. Combining Evidence

~~~mermaid
flowchart LR
    A["Semgrep candidate"] --> C["Source review and rule intent"]
    B["CodeQL source/sink trace"] --> C
    C --> D{"What remains uncertain?"}
    D -->|Framework guard| E["Unit/integration fixture"]
    D -->|Cookie/header| F["Approved staging ZAP passive"]
    D -->|AuthZ behavior| G["Owned A/B fixtures and handler assertion"]
    D -->|Already sufficient| H["Document technical verdict"]
    E --> H
    F --> H
    G --> H
~~~

**Do not send every SAST candidate to an active ZAP scan.** Source review combined with unit tests is often more accurate, faster, and safer for many cases.

## 4. First 24–48 Hours: Regain Control Before Changing Rules

### 4.1. Freeze the Evidence

Store in an ACL-protected repository:

- Repository, branch, source commit, and build ID.
- Semgrep/CodeQL engine and rule/query revisions.
- Raw JSON/SARIF reports along with tool diagnostics.
- Actual vs. expected files/modules/languages and scan modes.
- Raw count, normalized candidates, extraction/parse/upload gaps.
- Trigger: rule pack upgrade, exclusion change, source expansion, or code churn.
- Assigned AppSec lead, service team, security approver, and review capacity.

If you disable rules or change severities immediately, you lose the baseline needed to explain why findings disappeared. **Record the current state first, then adjust detectors through an approval process**.

### 4.2. Health Checks Before Triage

~~~text
[ ] Correct source SHA and CI run
[ ] Required languages/modules/files evaluated
[ ] Semgrep rules / CodeQL queries all loaded and executed
[ ] No unreported parser, extraction, query errors
[ ] Report integrity/schema and current-run identity valid
[ ] Normalizer does not drop results or invent empties
[ ] No duplicate retry/branch alerts counted as new
[ ] Required CI jobs not skipped or ignored
~~~

If the scanner run is invalid, **keep visible findings** and open an issue to fix coverage/quality. Never collapse a scanner failure into "0 vulnerabilities."

### 4.3. First-Pass High-Risk Signals

Prioritize:

- New changed-code findings in a release candidate.
- Authentication, authorization, session/token, tenant, admin, payment, and PII paths.
- Untrusted input with a plausible source→high-impact sink.
- Public endpoints, shared security libraries, and cross-trust boundaries.
- Regression of a previously fixed confirmed vulnerability.
- Exploited advisories with verified component applicability.
- Critical modules not evaluated due to tool failure.
- Cases quickly verifiable against known positive fixtures.

These are **signals requiring review**, not yet confirmed TPs. Scanner-assigned severity labels may not reflect the service's business impact.

### 4.4. Illustrative Queues

| Queue | Characteristics | Handling |
| --- | --- | --- |
| **Q0 – Urgent** | High-impact plausible path, incident, regression | Immediate review by an experienced reviewer |
| **Q1 – High** | New critical flow, public/auth/payment/tenant | Assigned owner, early SLA, escalation |
| **Q2 – Standard** | Moderate risk, sufficient context | Batching and team routing |
| **Q3 – Low/legacy** | Lower urgency, stable code, weak evidence | Managed backlog, stratified sampling |
| **QX – Quality gap** | Scanner incomplete, wrong SHA, missing report | Tool owner fixes/reruns; not security clean |

Q3 **is not a reviewed false positive**. QX does not discard TPs already found in validly scanned source code.

### 4.5. CI During a Large Backlog

Policy must distinguish:

- **Block** confirmed blocking issues or required scan quality failures.
- **Review required** for high-impact new candidates not yet verified by a reviewer.
- Legacy unknowns do not necessarily block every PR if an approved baseline, owners/due dates, and appropriate release policy exist.
- **Never silently allow** when a tool is skipped, waivers expire, or a collector fails.
- Risk acceptance / assessment waivers are allowed only with an approver, controls, scope, expiry, and audit trail.

Do not turn 1,286 raw observations into 1,286 mandatory blocking errors, nor silently convert them to FP just to ship.

### 4.6. Roles in a Short Triage Sync

~~~text
AppSec lead: quality and urgent-risk overview
Tool owner: extraction, normalizer and rule pack issues
Service owner: impact, reachability, source/business controls
Risk approver: release blocks and authorized exceptions
Reviewers: prioritized canonical cases, evidence and triage
~~~

Keep meetings brief: every Q0 case must have a named reviewer. One person cannot simultaneously deep-dive all 1,286 observations.

## 5. Normalize and Deduplicate Before Assigning Work

### 5.1. Levels of Duplication

1. A single detector observation repeated due to retries.
2. The same finding across multiple PRs or branches.
3. Semgrep and CodeQL reporting the same root cause.
4. An unsafe helper called from many call sites.
5. Same CWE across different sinks: **do not auto-merge**.

Raw reports must be preserved alongside the mapping from canonical cases back to observations, without erasing affected-revision history.

### 5.2. Canonical Case Record

~~~yaml
# Internal case schema, not a scanner native output.
case:
  id: "APPSEC-CASE-042"
  service: "checkout-api"
  owner: "checkout-team"
  component: "payment-repository"
  class: "potential-sql-injection"
  semantic_identity:
    root_cause: "unsafe-sql-builder"
    source_kind: "http-request-field"
    sink_kind: "sql-execute"
    path_context: "order-search"
  observations:
    - {tool: "semgrep", rule: "sql-flow-example", run: "SG-101"}
    - {tool: "codeql", rule: "sql-query-example", run: "QL-102"}
  affected_revisions: ["commit-A", "commit-B"]
  technical_verdict: "NEEDS_INVESTIGATION"
  risk_queue: "Q1"
  reviewer_due: "example-SLA"
  evidence_ref: "restricted/APPSEC-CASE-042"
~~~

Preserve original rule IDs, severities, locations, and tool messages. Canonical identity is an **evidence-backed decision**, not merely matching rule names.

### 5.3. Different Matching Signals

| Signal | Reliability | Limitation |
| --- | --- | --- |
| Same fingerprint + same source | Usually high | Fingerprint changes across versions |
| Same source→sink semantic path | High after review | Models may change |
| Same unsafe shared helper | Possibly one root cause | Caller guards differ |
| Same file/sink symbol | Fairly strong | Source moved/renamed |
| Same CWE and severity | Low | Multiple distinct issues share a CWE |
| Same line number | Low | Refactoring shifts lines |
| Same message text | Low | One rule can report many locations |

**A false merge can hide a distinct vulnerability.** When uncertain, keep two separate cases and flag `POSSIBLE_DUPLICATE` for the reviewer.

### 5.4. Deduplication Example

~~~text
Raw detector observations:              1,286
Repeated retry/PR observations:           -236
Cross-branch duplicate observations:      -210
Cross-tool overlapping root causes:       -120
Remaining canonical candidates:            720
~~~

Arithmetic: `1286−236−210−120=720`. In this example, these groups are **non-overlapping**; in a real implementation, ensure you do not subtract twice. **The 720 items are still unverified candidates**, not confirmed bugs.

### 5.5. Retain First/Last Seen and Affected Releases

One root cause appearing across 20 commits is not 20 vulnerabilities, but you must record **first observed, last observed, affected releases, fix attempts, query revision, and reopened status**. Never close a finding simply because a scanner rule changed or a critical module was excluded.

### 5.6. Root-Cause Fixes and Call Sites

If 100 alerts stem from one unsafe SQL wrapper, inspect the wrapper and caller trust boundaries, fix at the right layer, add regression fixtures for risky callers, and rerun across the full intended scope. Do not assume **every caller** is safe if one caller bypasses the wrapper or has different authorization logic.

## 6. Multi-Dimensional Prioritization, Not Just Scanner Severity

### 6.1. Seven Signals to Evaluate

| Dimension | Verification Question |
| --- | --- |
| **Impact** | Does it involve payments, authentication, PII, integrity, or admin privileges? |
| **Exposure** | Public API, partner edge, internal privileged service, or offline task? |
| **Reachability** | Can untrusted input reach the sink past guards? |
| **Confidence** | How trustworthy are the evidence and detector model? |
| **Changed-code relevance** | Is it new in the release, a shared library, legacy, or a regression? |
| **Exploit/advisory signals** | Is it relevant with a verified affected component? |
| **Urgency** | Incident, release gate, mandatory SLA, or critical unknown? |

**Low confidence does not mean low risk.** A candidate lacking evidence inside a shared auth flow can still be Q0 because the consequence if true is severe.

### 6.2. Heuristic Scoring Is Only for Queue Ordering

Internal example:

\[
S_{\mathrm{queue}} = 3I+2E+2R+C+N,
\]

where `I` = impact (1–4), `E` = exposure (1–4), `R` = reachability estimate (1–4), `C` = confidence (1–4), and `N` = changed-code/release bonus (0–3). This is **not CVSS, EPSS, or exploit probability**. Missing dimensions must be flagged **UNKNOWN/review** rather than defaulted to 1 to lower the score.

You may **override to Q0** when a verified affected exploited advisory, confirmed critical regression, or incident signal applies. Scoring must have rationale/ownership and a versioned policy for auditing.

### 6.3. Queue Assignment Examples

| Candidate | Raw Severity | Context | Example Queue |
| --- | --- | --- | --- |
| SQL concatenation in public checkout API | High | Untrusted field to SQL sink | Q0/Q1 |
| Secret-looking literal `test123` in unit fixture | High | Likely just a dummy string | Q3 for quick review |
| Missing tenant guard in shared service | Medium | Cross-tenant data possible | **Q0** |
| Missing low-impact response header on docs | Low | Static, limited data | Q3 |
| Token signing misuse | Medium | Auth trust core | Q0/Q1 |
| CodeQL missing `payments` module | N/A | Critical source not evaluated | **QX urgent** |

A queue represents **review priority**, not a TP technical verdict or final release decision.

### 6.4. CVSS, EPSS, and CWE Do Not Replace Triage

**CWE** describes a weakness category, not confirmation of a finding. **CVSS** is a framework for rating the severity of a described vulnerability, not an automatic score for every raw SAST match. **EPSS** applies to CVEs within its predictive model scope and cannot be automatically applied to a private source-code alert with no CVE. When an advisory affects a dependency, verify **version, component, deployment, and applicability** rather than running active ZAP against production.

### 6.5. New Code vs. Legacy Backlog

A balanced policy:

- New critical changed-code cases must be reviewed/gated per policy.
- Legacy cases have a baseline, owners, due dates, and risk-based burn-down.
- Confirmed legacy critical issues are never exempted for "having existed a long time."
- Changing a shared helper can turn a legacy case into relevant changed-code.
- Accepted-risk legacy items still require expiry dates and periodic re-review.

**Legacy is a way to manage discovery timing, not an exemption pass.**

### 6.6. Do Not Use Review Time to Starve Hard Cases

Case A might take 10 minutes to verify; Case B might take hours inspecting a custom framework. You may clear A first to reduce queue size, but critical Case B must have **escalation, a skilled reviewer, and a due date**; never starve it because it is hard.

## 7. Calculating Verification Capacity and Backlog Burn-Down

### 7.1. Capacity Includes Overhead

Suppose **2 reviewers × 2 hours/day × 5 days = 20 hours/week** for AppSec. These hours include reading source, dedup review, verification, coordinating with service teams, documenting evidence, FP triage, retesting, and interruptions. Measure time-per-case distributions **by rule family and tier**, rather than relying on a single average.

### 7.2. Theoretical and Effective Throughput

At **30 minutes/canonical case**, theoretical throughput is:

\[
\frac{20\times60}{30}=40\ \text{cases/week}.
\]

If 25% of time goes to coordination, training, and incidents, effective reviewing time is:

\[
20\times0{,}75=15\ \text{hours/week};
\qquad
\frac{15\times60}{30}=30\ \text{cases/week}.
\]

This is a **planning assumption**, not a commitment. Deep data-flow cases take much longer and cannot be mechanically budgeted at 30 minutes.

### 7.3. The Backlog Equation

Let `B_t` = untriaged canonical candidates at the start of week `t`; `λ_t` = new candidates/week; `μ_t` = triaged cases completed/week:

\[
B_{t+1}=\max(0,B_t+\lambda_t-\mu_t).
\]

With `B_0=720`, `λ=45`, `μ=30`:

\[
\Delta B = 45-30=+15\ \text{cases/week}.
\]

**The backlog still grows even when reviewers work at full capacity.** You cannot solve this merely by demanding overtime or rearranging a dashboard.

### 7.4. Scenario: Reducing Arrival Rate and Increasing Throughput

After verified deduplication/rule tuning and distributing review to service owners: `λ=20`, `μ=40`:

\[
\Delta B=20-40=-20\ \text{cases/week}.
\]

With a backlog of 720 and steady rates:

\[
T\approx 720/20 = 36\ \text{weeks}.
\]

**36 weeks is not an SLA**, only an average simulation. Q0/Q1 must not wait in the same 36-week line as low-risk items; they require priority lanes and separate deadlines.

### 7.5. Closing Tickets Is Different from Reducing Vulnerabilities

Suppose 40 cases complete triage in a week:

~~~text
22 reviewed FP
8 confirmed vulnerabilities (still open)
6 duplicate cases merged
4 remediation fixes verified
~~~

That is **40 workflow completions**, of which only 4 have verified fix evidence. Never report "40 vulnerabilities fixed" or treat 22 FPs as 22 code fixes.

### 7.6. WIP, Aging, and Escalation

- Q0: immediate expert review, named security decision owner, and incident escalation when warranted.
- Q1: bounded WIP, clear due date, and daily overdue notifications.
- Q2: batching by rule family/component to reduce context switching.
- Q3: sampling, periodic reassessment, and no infinite deferral.
- Cases lacking an owner/context: assign/escalate instead of leaving them in `IN_REVIEW` forever.
- Tool-quality gaps: dedicated platform owner, and deadlines must not auto-reset.

A sustainably small backlog requires an arrival rate **lower than effective throughput**, or controlled increases in reviewers/automation plus noise reduction without losing TPs.

### 7.7. Little's Law Under Steady-State Conditions

\[
L=\lambda W.
\]

`L` is the average number of cases in the system, `λ` is steady throughput/arrival rate, and `W` is average lead time. Do not use this formula to promise turnaround times when `λ>μ` or when the backlog is volatile. Dashboards need P90/P95 age and Q0/Q1 overdue counts, not just averages.

### 7.8. Do Not Optimize Ticket-Closure Volume KPIs

A target of "100 tickets/day" incentivizes:

- Marking FP without evidence.
- Merging two distinct root causes.
- Suppressing an entire critical directory.
- Skipping cases that require deep expertise.

Measure alongside **confirmed TPs retained, wrong-dismiss/reopen rate, unknown aging, time-to-verified-fix, and quality audit sampling**. Increasing productivity must not mask false-negative risk.

## 8. Building a Three-Depth Triage Workflow

### 8.1. Level 0 — Automated Normalization, Never Auto-FP

Automation can:

- Parse Semgrep JSON and CodeQL SARIF with schema validation.
- Verify source SHA, actual file/query scope, and rule revision.
- Map owner, category, affected component, and known critical paths.
- Link repeated observations to canonical case IDs.
- Tag change category and new-on-PR vs. legacy.
- Attach prior-reviewed dispositions **only when the same-semantic evidence remains valid**.
- Assign Q0/Q1/Q2/Q3/QX and reason codes.

Never auto-mark `CONFIRMED_FP` solely because a confidence score is low; never copy raw tokens/credentials into a public tracker.

### 8.2. Level 1 — Quick Source Review

Reviewers answer:

1. Which pattern/path did the rule detect?
2. Are there an untrusted source, a sensitive sink, and a guarded path?
3. Is the code reachable under the current framework?
4. Does this group belong to the same root cause or a separate issue?
5. Is there an expected security behavior/fixture serving as ground truth?
6. Can TP/FP be concluded from existing evidence?
7. If not, what additional test or source context is needed?

The goal is to classify **clear cases** rapidly and escalate hard questions to Level 2, not to force a two-minute verdict on every finding.

### 8.3. Level 2 — Focused Deep Investigation

Appropriate for Q0/Q1, unclear source→sink paths, auth/tenant logic, complex deserialization, and custom sanitizers:

- Inspect call graphs / CodeQL paths and actual application constraints.
- Use integration test fixtures or policy unit tests.
- Optionally stand up isolated staging with known accounts/objects.
- If valuable, run passive ZAP or authorized API tests under ROE.
- Have the component owner confirm domain invariants.
- Document reviewer verdict, evidence, confidence, and remediation plan.

Never send attack queries against other users or bypass rate limits to "prove" a candidate.

### 8.4. Escalation Triggers Between Levels

| Condition | From | To |
| --- | --- | --- |
| Obvious test fixture string with evidence | Level 1 | Reviewed FP |
| Unclear SQL taint across helper | Level 1 | Level 2 |
| Public auth guard missing | Level 0/1 | Q0/Level 2 |
| Source file excluded unexpectedly | Level 0 | QX platform fix |
| Known true vulnerability fixed | Level 1/2 | Targeted retest |
| Reviewer lacks domain knowledge | Level 1 | Service/security specialist |
| Same root cause alerts across modules | Level 0 | Dedup review, grouped remediation |

### 8.5. Do Not Overconstrain with Simple Labels

An alert can simultaneously be a **high-impact candidate** and part of a **partially invalid assessment**. Keep **risk queue**, **technical verdict**, **assessment quality**, and **workflow state** as independent axes.

### 8.6. Decision Authority

| Role | Allowed Actions | Must Not Do Unilaterally |
| --- | --- | --- |
| Detection engineer | Tune rules, fixtures, quality diagnostics | Auto-accept critical risks |
| Service owner | Assess business reachability, write fixes/regressions | Disable required independent gates |
| AppSec reviewer | Issue evidence-backed TP/FP/Unknown verdicts | Alter compliance policy without review |
| Risk approver | Approve scoped/expiring risk acceptance | Turn unknown into FP without verification |
| CI platform owner | Fix scanner extraction/report/upload | Mark code clean after scan failure |
| Incident response | Escalate/contain when warranted | Test production outside authority/ROE |

**Separation of duties** preserves triage integrity under heavy release pressure.

## 9. Verifying Individual Findings

### 9.1. Java Example in an Isolated Fixture

~~~java
// Unsafe query construction for an owned test fixture only.
public List<Order> findOrders(String customerFilter) throws SQLException {
    String sql = "SELECT id FROM orders WHERE customer_name = '"
        + customerFilter + "'";
    try (Statement stmt = connection.createStatement();
         ResultSet rs = stmt.executeQuery(sql)) {
        return mapOrders(rs);
    }
}
~~~

If `customerFilter` originates from a user request and reaches SQL execution, this is a candidate requiring verification. Reviewers must check **controller→service→repository**, validation, reachable paths, and authorization context; a regex match alone does not prove Internet exploitability.

### 9.2. Verification Questions

| Question | Evidence |
| --- | --- |
| Does input come from an untrusted source? | Controller request binding/DTO path |
| Where are validation/sanitizers? | Guard implementation and exact contract |
| Does a path reach SQL execution? | Call graph/CodeQL source→sink trace |
| Is the data sensitive? | Business owner and tenant/access scope |
| Is there a verification fixture? | Owned synthetic database and known inputs |
| Is there an independent AuthZ flaw? | Principal/object/tenant policy |
| Where is the fix site? | Query builder/repository |

Never pull real customer data or test SQL payloads on production. Source review and isolated integration tests usually suffice to confirm unsafe construction; exploitability and impact require separate context.

### 9.3. A Safer Fix

~~~java
// Example parameter binding in a simple equality query.
public List<Order> findOrders(String customerFilter) throws SQLException {
    String sql = "SELECT id FROM orders WHERE customer_name = ?";
    try (PreparedStatement stmt = connection.prepareStatement(sql)) {
        stmt.setString(1, customerFilter);
        try (ResultSet rs = stmt.executeQuery()) {
            return mapOrders(rs);
        }
    }
}
~~~

Query parameterization prevents this class of SQL injection; it **does not automatically enforce object or tenant authorization**. Regression tests for business security assertions are still required.

### 9.4. When to Assign TP, FP, or Unknown?

- **TP**: reviewer has evidence that an untrusted source actually reaches an unsafe sink on a reachable path and violates the security contract.
- **FP**: reviewer proves the input is a trusted constant, a proper guard/sanitizer exists, or the code is unreachable within the evaluated scope.
- **Unknown**: entry-point, guard, or actual-deployment evidence is missing, the service owner has not responded, or extraction is incomplete.
- **Quality gap**: module/query was not evaluated; retain observed technical candidates separately.

Never mark FP because "tests usually don't fail," and never claim guaranteed exploitability from a source path alone.

### 9.5. Fix Verification Is a Separate Assessment

1. Record the affected SHA, source→sink path, and technical verdict.
2. Developer fixes the root cause and adds a regression fixture.
3. Rerun relevant Semgrep/CodeQL checks on the fix SHA.
4. Verify the rule/query remained loaded and the file/module was scanned.
5. For runtime behavior, verify the correct staging artifact if required by policy.
6. Reviewer records `FIXED_VERIFIED` with evidence, not merely disappearance from a dashboard.

If a finding disappears because the query was disabled or the module was excluded, mark `VERIFICATION_INVALID`, not `FIXED_VERIFIED`.

### 9.6. Avoid Overstating PoCs

The best test is **the smallest check that verifies the hypothesis**. For SQL construction, source inspection and a deterministic fixture may suffice; there is no need to attack the public application. Having a domain owner confirm input/authorization contracts often saves more effort than blind active DAST.

## 10. Semgrep: Evidence-Backed Noise Reduction Instead of Disabling Rules

### 10.1. Data Supporting Triage

Semgrep can provide rule ID, severity, file/location, message, and metadata/taint traces **depending on engine, version, and configuration**. Results can be grouped by rule family, owner, changed source files, and source/sink contexts. However, **severity is not a technical verdict**, and a pattern accurate on one fixture does not automatically hold across another framework.

### 10.2. Heuristic Rules Can Generate Many Candidates

~~~yaml
# Illustrative Semgrep-like rule; validate in pinned environment.
rules:
  - id: example-java-dynamic-sql
    languages: [java]
    severity: WARNING
    message: "Review dynamic SQL construction and trust boundary."
    patterns:
      - pattern: $STMT.executeQuery($QUERY)
      - pattern-inside: |
          ...
          Statement $STMT = $CONN.createStatement();
          ...
~~~

The pattern above **lacks full awareness of untrusted sources or guards/sanitizers**—it only matches syntax. Do not enable it as a mandatory security gate before validating positive/negative fixtures and supported syntax.

### 10.3. Positive/Negative Test Matrix

| Fixture | Ground Truth | Expected |
| --- | --- | --- |
| User input concatenated directly into SQL | Vulnerable | TP detect |
| Untrusted input through helper chain | Vulnerable | Detect if engine/rule supports |
| Prepared statement binding parameters | Safe for this SQLi class | Do not alert |
| Constant SQL with no untrusted input | Safe | Do not alert |
| Allowlisted column identifier | Context-dependent | Reviewer verify |
| Custom sanitizer library | Contract-dependent | Tested case |
| Excluded generated source | Not evaluated | Coverage gap, not TN |
| Sink line moved, same root cause | Same canonical | Retained case |

Tuning is valuable when it **retains old critical known positives** while reducing verified FPs. Never judge by total alert count alone.

### 10.4. Suppression Requires Evidence

Only suppress after:

1. The reviewer provides a reason and ground truth.
2. Suppression scope is narrow and has an owner.
3. Audit/review/expiry exists if required by policy.
4. Known vulnerable positive controls are still detected.
5. Dashboards retain pre- and post-suppression counts.
6. The security owner approves the policy/rule change.

An ignore rule covering `src/main/java/**` to erase 300 alerts is **shrinking coverage**, not remediation.

### 10.5. Precision on a Reviewed Sample

A rule fires 100 alerts; a reviewer inspects 20, finding 5 TPs and 15 FPs: **25% precision applies only to the 20 reviewed alerts**. Do not extrapolate that all 80 unreviewed alerts are FPs, especially if the sample was drawn from High findings. Use stratified random review or document selection bias.

### 10.6. Paired R1/R2 Comparison, Not Single-Run Counts

~~~text
R1 on source SHA X
R2 on same source SHA X
same engine version where supported
same file scope and allowed excludes
positive/negative ground-truth cases
→ retained/new/lost TP and resolved/introduced FP
~~~

If R2 reports fewer alerts yet drops an old confirmed critical TP, **hold, tune, or roll back**—never auto-approve simply because review effort dropped.

## 11. CodeQL: Data Flow, Extraction, Query Packs, and SARIF

### 11.1. CodeQL Helps Ask the Right Questions

A data-flow trace can reveal the request source, intermediate calls, possible sanitizers, and SQL/OS/file sink. A request to a component owner should be specific:

~~~text
Does user-controlled orderFilter reach Repository.execute
through OrdersController.search -> OrderService.find
without parameter binding or a trusted allowlist?
Source: fixed commit SHA
Query: pinned CodeQL pack revision
~~~

Traces speed up review, but **do not replace business reachability or tenant AuthZ verification**.

### 11.2. Database Extraction Is a Prerequisite Before Counting Findings

~~~text
Planned modules: api, domain, payments
Extracted: api, domain
SARIF: valid, results=[]
Verdict: incomplete full assessment
~~~

Do not claim payment code is clean. Fix the Java build/database extraction and rerun the required query pack, or report the gap and compensating review per policy.

### 11.3. When Upgrading a Query Suite

Record the CodeQL CLI/action revision, database/source identity, query pack/model revision, query errors/timeouts, original rule IDs, locations, and `codeFlows`. R1→R2 may catch additional true paths or **lose TPs** if a sanitizer model is broadened improperly. Use same-source paired replay and positive controls to avoid illusory improvements.

### 11.4. SARIF Ingestion Is Not a Scan Pass

SARIF can contain multiple `runs[]` and `results[]`. Collectors must not read only the first run if required results reside in other runs. If local SARIF is valid but host upload fails with 403, preserve the findings, flag `INGESTION_FAILED` separately, and handle the feedback gate per policy.

~~~yaml
# Internal result example.
quality:
  source_sha: "synthetic-sha"
  modules_planned: ["api", "payments"]
  modules_extracted: ["api", "payments"]
  required_queries_executed: "ALL"
  sarif_schema: "VALID"
  relevant_runs_parsed: "ALL"
  upload: "FAILED_RETRYABLE"
  findings: "PRESERVED_IN_RESTRICTED_ARTIFACT"
~~~

### 11.5. Two Tools and One Canonical Root Cause

Semgrep may flag an unsafe SQL builder while CodeQL reports an untrusted source→same sink. A reviewer may combine them into **one canonical case with two observations**. However, two sinks in the same file may be two distinct bugs; never merge purely on matching CWE or severity.

### 11.6. Sanitizer Models Can Hide Real Flaws

If CodeQL treats a custom helper as a sanitizer when the helper only trims whitespace, the query may drop dangerous data flows. Maintain **positive vulnerable fixtures** and model regression tests; zero findings after a model change do not prove a fix.

### 11.7. From Trace to Remediation

Grouping cases by shared source/sink/helper allows fixing one spot and retesting multiple call sites. Always check callers with different trust boundaries; never auto-close an entire group when only one path was verified.

## 12. ZAP and Runtime Verification Only When Truly Needed

### 12.1. Before Enabling DAST

Ask: do we need live HTTP responses/sessions/actual headers, or are source review + tests enough? Is there an approved isolated staging environment running the right build? Are ROE host/path/method/role/rate/duration limits, test identities, data fixtures, and cleanup defined? Only run ZAP when **it answers a specific question**; do not add 1,000 unfocused DAST alerts.

### 12.2. Different Modes

| Mode | Best Fit | Limitation |
| --- | --- | --- |
| Passive | Response headers/cookies/observed traffic | Does not say unvisited routes are clean |
| Traditional Spider | Links/forms in approved HTML | Does not automatically reach protected SPA APIs |
| AJAX/browser | JS routes and UI paths | Clicking can trigger side effects |
| Targeted API journeys | Role/route/tenant assertions | Requires known fixtures/business policy |
| Active scan | Approved deep testing window | Never run unapproved against production |

ZAP modes, the Automation Framework, and browser add-ons **depend on tool/container versions**; capabilities must be verified.

### 12.3. Auth Baseline Before Protected Tests

~~~text
Authorized staging with synthetic identities:
  User A /api/me -> expected fixture A identity
  User B /api/me -> expected fixture B identity
  A GET own order -> expected handler response
  B GET own order -> expected handler response
  B GET A-owned order -> application-denied by contract
~~~

An HTTP `200` login HTML page does not mean a protected API was evaluated. An edge WAF `403` does not prove application authorization. Never test real users or objects.

### 12.4. Cookie Issue Example

SAST reports a session cookie missing `Secure` or `HttpOnly` in config. The reviewer checks source/edge settings, then uses passive ZAP/proxy on the **approved staging image** to observe the actual `Set-Cookie`. If staging differs from the production TLS gateway, document the limitation rather than asserting identical behavior everywhere. Active fuzzing is unnecessary here.

### 12.5. Safe Stop Conditions

~~~text
Repeated 429 -> STOP, notify staging owner
Unexpected 5xx -> STOP and investigate
Out-of-scope redirect -> do not follow
Unplanned data mutation -> STOP, cleanup
Auth expired -> protected scope NOT_EVALUATED
Request/time budget exhausted -> PARTIAL_SAFE_STOP
~~~

Do not increase concurrency or bypass a WAF to hit a sample quota. Retain valid partial findings and report missing coverage separately.

### 12.6. Authorization Often Fits Integration Tests Better

A missing tenant guard requires **positive allowed A→A, B→B and negative forbidden B→A** assertions on synthetic owned fixtures. Use deterministic app handler tests rather than counting spider URLs. SAST + tests may be enough; ZAP is optional when runtime evidence is genuinely needed and authorized.

## 13. Stratified Sampling When You Cannot Verify Everything

### 13.1. Sampling Estimates Quality; It Never Auto-Closes Cases

After deduplication, 720 candidates remain. Review 100% of **Q0/Q1 per policy**, while Q2/Q3 can be sampled to measure quality and guide rule tuning. A sample estimates detector quality **within the sampled population**; it does not turn unreviewed cases into FPs.

### 13.2. Grouping Example

| Queue | Candidate Count | Action |
| --- | ---: | --- |
| Q0 | 12 | Immediate expert review |
| Q1 | 68 | 100% within priority SLA if capacity/plan allows |
| Q2 | 240 | Risk-based triage + representative sampling |
| Q3 | 400 | Random stratified sample + periodic reassessment |
| **Total** | **720** | Explicit scope and overdue gaps |

If Q1 overflows, **escalate capacity and overdue items** rather than claiming 100% completion.

### 13.3. Strata to Avoid Biased Sampling

Stratify by rule family, language, scanner, service criticality, exposure, changed-code vs. legacy, severity/confidence, owner, and root-cause cluster. Draw randomly within strata recording the sampling seed/method, and keep unreviewed items as Unknown. Never review just the first 30 alerts and declare 90% of the backlog FP.

### 13.4. Weighted Estimate Example

Q3 has 300 cases from rule A and 100 cases from rule B. A sample of 30 from A yields 24 reviewed FPs; a sample of 30 from B yields 12 reviewed FPs. Then:

\[
\widehat p_{FP}
= (300/400)\times(24/30)+(100/400)\times(12/30)
=0.70.
\]

This is a **descriptive estimate of roughly 70% FP** for Q3 under sampling assumptions—**it grants no authority to close the 280 unreviewed cases**. Account for uncertainty, correlation, and critical tail risk.

### 13.5. Actions When an FP Pattern Is Clear

1. Analyze the false-positive root cause.
2. Create negative safe fixtures and positive vulnerable controls.
3. Tune the Semgrep/CodeQL rule or model.
4. Run paired old/new comparisons on the same source.
5. Review newly caught and lost critical TPs.
6. Shadow rollout, then approve.
7. Keep unreviewed cases as Unknown, never bulk FP.

### 13.6. Random Audits of Closed Cases

Audit a sample of FP closures, dedup merges, and accepted risks: is there a reviewer and evidence? Is suppression overly broad? Were any TPs missed or cases reopened? Use **quality-review sampling** to counter "close as many as possible" KPIs.

### 13.7. Unknown Differs from FN and Not Evaluated

An unreviewed raw alert is **UNKNOWN**; a known vulnerable fixture missed by a scanner in a **valid benchmark** is an FN; a module CodeQL failed to extract is **NOT_EVALUATED**, not a detector FN or TN.

### 13.8. Confidence Intervals and Cluster Correlation

If sampling is truly random and units are appropriately independent, confidence intervals can be estimated. If 100 alerts all come from one helper, observations are correlated; sample **canonical cases/root-cause clusters** or use cluster-aware methods. Small or biased samples yield descriptive estimates only, never proof.

## 14. Handoffs to Service Owners and Evidence Templates

### 14.1. Every Case Must Have an Owner

Map via repo/CODEOWNERS/asset catalog, recognizing owners can become stale. Unowned critical candidates must go to **triage coordinator escalation**, not an unmonitored mailbox.

### 14.2. Actionable Tickets

~~~yaml
# Internal ticket, no real credentials.
case_id: "APPSEC-CASE-042"
service: "checkout-api"
source_sha: "synthetic-sha"
component_owner: "checkout-team"
reviewer: "security-reviewer"
observations: ["SG-101", "QL-102"]
question: "Can untrusted orderFilter reach SQL execute?"
needed:
  - "entry point -> repository path"
  - "validation/authorization controls"
  - "synthetic regression fixture"
risk_queue: "Q1"
due: "agreed-SLA"
state: "NEEDS_INVESTIGATION"
evidence_ref: "restricted/case-042"
~~~

Instead of "CodeQL reported an error," provide a concrete verification question, source revision, and expected evidence.

### 14.3. FP Technical Verdict Template

~~~text
Verdict: FALSE_POSITIVE_REVIEWED
Tool/rule revision: pinned
Source revision: exact
Reason: value is a trusted constant before relevant sink
Evidence: code path + negative fixture
Reviewer: authorized owner
Scope: exact semantic case only
Reopen when: guard/source/deployment contract changes
~~~

An FP at revision X can become a TP at revision Y when code changes.

### 14.4. Confirmed Issue Template

~~~text
Verdict: CONFIRMED_OPEN
Security invariant violated: explicit
Input/sink or runtime behavior evidence: linked
Impact/exposure: grounded
Affected commits/artifacts: identified
Fix owner/due: assigned
Retest: precise rule/fixture/deployment
Risk acceptance: separate, only if authorized
~~~

Do not claim Internet exploitability from a source trace alone; do not demand a production exploit screenshot.

### 14.5. Unknowns Need Deadlines

~~~text
Verdict: NEEDS_INVESTIGATION
Uncertainty: sanitizer semantics not established
Request to: service/domain owner
Due date: fixed
Interim controls: per approved security policy
Escalation: security lead if overdue
~~~

Unknown does not mean "closed"; if Q0 affects a release, `REVIEW_REQUIRED` may be necessary until an authorized decision is made.

### 14.6. Collaborative Handoff

AppSec frames the trust-boundary question; the service owner writes a focused fixture; the reviewer independently verifies evidence; CI runs on the correct source; the service owner fixes and the reviewer re-verifies. Coordinator accountability **does not vanish just because a ticket is assigned to someone else**.

### 14.7. Reviewer Calibration

Hold brief calibration sessions to review shared positive/negative cases, align on TP/FP/Unknown semantics, shared safe patterns, and evidence standards. Policy can require a second reviewer for Q0/critical decisions, scaling distributed capacity while preserving quality.

## 15. Designing CI/CD Gates When Review Cannot Keep Up

### 15.1. "All Alerts Block" Is Usually Unworkable

In a monorepo with 720 legacy candidates, making every alert a required PR failure will stall all releases. Yet flipping to blanket `continue-on-error` hides scanner failures and confirmed vulnerabilities. You need a policy with **paths for new vs. legacy, confidence, risk, quality, and exceptions**, approved by the security owner.

### 15.2. New vs. Legacy Baseline

| Group | Example Action | Safeguard |
| --- | --- | --- |
| Confirmed critical issue in candidate build | Block per policy | Fix/retest or valid risk acceptance |
| High-risk new code candidate | Review required, time-bound | Do not auto-FP due to reviewer shortage |
| Medium new candidate | Triage deadline/owner, threshold policy | Do not turn scan failure into no issue |
| Legacy confirmed unresolved | Remediation SLA, release risk review | Do not exempt just because old |
| Legacy unknown backlog | Managed due + sampling | Coverage/owner/audit exist |
| Reviewed FP | Do not block exact case | Evidence/scope/reopen trigger |
| Assessment incomplete | Block/review per required control | Do not call zero findings |
| Valid scan, no blocking issues in scope | Allow in evaluated scope | Do not claim app is completely secure |

A **"new findings only" gate** is meaningful only if baseline finding identities are stable, old findings remain visible, asset owners still remediate them, and critical regressions do not get buried as "old." Never reset a baseline using a report missing rules.

### 15.3. Policy Pseudoconfig

~~~yaml
# Internal policy pseudoconfig, not native CI syntax.
security_gate:
  source_revision: "current-PR-or-release-SHA"
  quality_requirements:
    - "all required tools executed"
    - "source/rule/query revisions valid"
    - "planned modules evaluated"
    - "reports parse and match current run"
  security_rules:
    confirmed_blocking_issue: "BLOCK"
    urgent_new_unknown: "REVIEW_REQUIRED"
    reviewed_fp: "DO_NOT_BLOCK_EXACT_CASE"
    legacy_unknown: "MANAGED_BASELINE_WITH_OWNER_AND_DUE"
    accepted_risk: "REQUIRE_VALID_APPROVAL_SCOPE_EXPIRY"
  failure_behavior:
    required_scan_failed: "BLOCK_OR_APPROVED_ASSESSMENT_WAIVER"
    missing_report: "DO_NOT_TREAT_AS_EMPTY"
    expired_waiver: "REVIEW_OR_BLOCK"
~~~

Tool versions and CI host syntax vary; translate into trusted CI implementations with branch protection and permissions—do not paste pseudoconfig into GitHub/GitLab YAML expecting it to run.

### 15.4. Quality Gate Must Be Independent of Security Gate

~~~mermaid
flowchart TD
    A["Required source/build artifact"] --> B{"Scanner execution and coverage valid?"}
    B -->|No| C["QUALITY_BLOCK or approved waiver"]
    B -->|Yes| D["Normalized findings + prior dispositions"]
    D --> E{"Confirmed blocking issue?"}
    E -->|Yes| F["SECURITY_BLOCK or accepted-risk review"]
    E -->|No| G{"Urgent unreviewed high-risk?"}
    G -->|Yes| H["REVIEW_REQUIRED"]
    G -->|No| I{"Baseline obligations and waivers current?"}
    I -->|No| H
    I -->|Yes| J["ALLOW_IN_EVALUATED_SCOPE"]
    C --> K["Record all quality/security reasons"]
    F --> K
    H --> K
    J --> K
~~~

Never return early and drop reasons when quality fails alongside a confirmed TP. Only an authorized risk approver may grant a waiver per policy.

### 15.5. An Exit Code Alone Is Not a Verdict

Semgrep/CodeQL/DAST commands have mode- and config-dependent exit semantics. A successful process does not mean zero vulnerabilities; a nonzero exit might be a config/download failure. Gates must **parse diagnostics, report integrity, planned scope, and findings**, not just read shell exit codes.

### 15.6. PR Trust Boundaries

An untrusted PR may attempt to alter:

- Rule packs and scanner workflows.
- Ignored files.
- Query selection.
- Severity thresholds.
- Scripts turning errors into empty results.
- Code scanning uploads/permissions.

Required checks should use **trusted policies/runners and branch protection**, restrict secrets for forks, and require independent reviewer approval for policy changes. When staffing is thin, automation needs even stronger auditing to prevent false passes.

### 15.7. Event-Driven and Periodic Scans

Fast Semgrep on relevant PRs catches issues early; deep/full CodeQL scans can run on `main`/releases/cadence; protected ZAP DAST should tie to **approved staging deployments**. **A quick PR scan does not replace periodic full SAST**, and a deep CodeQL scan does not prove runtime ZAP coverage.

### 15.8. Developer Experience Must Not Be Detached from Security

PR feedback should state:

~~~text
Scan outcome: VALID
Evaluated scope: changed Java files under approved ruleset
New high-risk candidate: CASE-042, REVIEW_REQUIRED
Legacy backlog: 720 canonical cases managed separately
Full CodeQL: due this week, not claimed to run in this PR
DAST: required after approved staging deploy
Reviewer/owner: assigned with due date
~~~

State clearly **what was checked and what was not**, rather than posting an unscoped "security clean" badge.

## 16. SLAs, Waivers, Risk Acceptance, and Escalation

### 16.1. Separate Three Deadline Types

| Deadline Type | Measures | Owner |
| --- | --- | --- |
| **Triage SLA** | Priority candidate to technical verdict | AppSec/service reviewer |
| **Remediation SLA** | Confirmed issue to fix/mitigation/approval | Service/risk owner |
| **Assessment restoration SLA** | Scanner/coverage failure to valid rerun | CI/platform/tool owner |

Do not mark a remediation SLA as met just because TP triage finished. A confirmed finding remains an active risk until a fix is verified or a valid risk acceptance is approved.

### 16.2. Non-Prescriptive Example Timeframes

~~~text
Q0: urgent same-day review and security escalation
Q1: assigned early review within agreed critical-change window
Q2: scheduled within sprint/approved backlog budget
Q3: periodic sampling and review by explicit due
QX critical module: immediate platform restoration escalation
~~~

Exact timeframes depend on **threat model, compliance, business owner, and team capacity**; do not treat numbers in this lesson as OWASP/NIST mandates.

### 16.3. Accepted Risk Differs from False Positive

**False positive**: technical verdict showing no weakness against the contract within the reviewed scope. **Accepted risk**: a real flaw persists, intentionally accepted by the organization with controls, approval, and expiry. **Assessment waiver**: missing required scanner/coverage evidence—not blanket acceptance of unobserved vulnerabilities.

### 16.4. Risk Acceptance Template

~~~yaml
# Internal governance record.
risk_acceptance:
  case_id: "APPSEC-CASE-123"
  technical_verdict: "CONFIRMED"
  impact: "reviewed business impact"
  affected_source_and_artifact: ["commit-X", "image-Y"]
  decision_owner: "authorized-risk-owner"
  compensating_controls:
    - "temporary restricted exposure"
    - "monitor specific suspicious events"
  expires_at: "reviewed-date-placeholder"
  remediation_plan: "replace unsafe helper and verify"
  evidence_ref: "restricted/risk-123"
~~~

Never auto-generate waivers from failing pipelines; automation must not sign off on behalf of a risk owner. Expiration must trigger re-evaluation/gating per policy, never silent auto-renewal.

### 16.5. When Reviewers Are Unavailable During a Release Window

A release has an unverified Q0 high-impact unknown with insufficient evidence:

1. Identify the proper business/risk owner.
2. Gather all available evidence.
3. Mark **REVIEW_REQUIRED**, not FP.
4. Discuss limiting rollout or disabling the feature via process.
5. If policy permits an exception, approval must be explicit and time-bound.
6. Set a follow-up deadline with non-auto-closing tracking.
7. Preserve the audit scope of the unverified risk.

Never decide based on "the scanner ran green" if questions about a critical flow remain unanswered.

### 16.6. Escalating When the Backlog Keeps Growing

If `λ>μ` for multiple weeks:

- AppSec lead publishes the backlog forecast and critical overdue counts.
- Allocate reviewers from service teams with training and calibration.
- Tune noisy rules using fixtures without losing TPs.
- Increase automation only in normalization, routing, and reporting.
- Use temporary review windows or vetted consultants under governance if truly needed.
- Rebalance PR gates vs. periodic full scopes.
- Never pressure reviewers to bulk-dismiss to hit KPIs.

### 16.7. During an Incident or Exploited Advisory

Verify component applicability, exposure, and confirmed exploit signals, then **override to Q0** and engage incident response per process. Never scan production unapproved to "prove" a CVE is exploitable; targeted source/config review, safe staging fixtures, and approved containment are more appropriate.

## 17. Rule Tuning When Alerts Overwhelm

### 17.1. Diagnose Before Tuning

Break down statistics by rule ID, language, service, severity, confirmed TP/FP samples, source module, trust boundary, and changed-code relevance. A rule producing 60% of alert volume might be **critical detection** on auth paths; never disable it based on volume alone.

### 17.2. Improvement Principles

- Fix the root cause of rule FPs, not service-wide suppressions.
- Add negative cases for safe guards.
- Retain positive known-vulnerable fixtures.
- Pin rule/query/engine versions.
- Run paired replays on identical source.
- Review newly found TPs and lost TPs.
- Shadow rollout before changing required policy.
- Retain original raw results and mappings.
- Enforce owner, approval, and rollback.

### 17.3. Example: Changing a Sanitizer Rule

Rule R1 flags input passing through custom `cleanInput` as SQLi; a reviewer finds the helper **only trims spaces**, not SQL sanitization. If R2 marks the helper as "sanitized," alerts drop but real vulnerabilities get hidden. Verify helper semantics and **known-vulnerable positive fixtures** before declaring R2 better.

### 17.4. Comparing Metrics on a Fixture Suite

Suppose 20 known vulnerable cases and 30 known safe cases:

| Outcome | R1 | R2 |
| --- | ---: | ---: |
| TP | 14 | 17 |
| FN | 6 | 3 |
| FP | 12 | 7 |
| TN | 18 | 23 |

\[
Precision_{R1}=14/(14+12)\approx53{,}85\%,\quad
Recall_{R1}=14/20=70\%.
\]

\[
Precision_{R2}=17/(17+7)\approx70{,}83\%,\quad
Recall_{R2}=17/20=85\%.
\]

R2 improves on the **labeled set**, yet you still must check **which old TPs were lost**. Gaining 3 TPs overall is not enough if a lost case is high-impact auth or payment code.

### 17.5. FP Sampling Does Not Replace Query Tests

A rule with a high estimated FP share in Q3 needs source-aware tuning, but that does not prove safety in Q0/Q1 or other languages. Do not conflate "FP% in a reviewed sample" with "false positive rate across all known negative fixtures."

### 17.6. Suppression Expiry and Reopening

Suppress individual false cases with evidence and a reopen trigger. If code is refactored, a sanitizer changes, the source SHA updates, or queries/models change, you may need to **reopen and re-evaluate**. Dashboards must display both raw pre-suppression counts and displayed counts to explain trend shifts.

### 17.7. Moving a Rule to Monitor/Shadow Mode

If a new rule is useful yet lacks precision for blocking PR checks, the security owner can run it in **monitor/shadow** mode to collect evidence while retaining existing required controls. Never silently disable a required blocking rule; document the change decision and review deadline.

## 18. Metrics and Dashboards Resistant to "Gaming the Numbers"

### 18.1. Measure All Four Layers

| Layer | Metrics | Invalid Inference |
| --- | --- | --- |
| Scanner reliability | Valid/required scans; query/module coverage | "App is secure" |
| Detection quality | TP/FP/Unknown, precision/recall on fixtures | Recall across the whole app |
| Triage operations | Arrivals, throughput, backlog age, time to verdict | "All completed cases fixed" |
| Actual risk | Confirmed open critical, verified fixes, accepted risks | Zero unknown risk |

### 18.2. Report Both Raw and Normalized Counts

~~~text
Raw Semgrep/CodeQL observations: 1,286
Normalized canonical candidates: 720
Q0: 12; Q1: 68; Q2: 240; Q3: 400
Reviewed TP/FP: separately counted
Unknown: all remaining unreviewed
Scanner quality gaps: independent count
Confirmed fixes verified: tracked per artifact
~~~

Any chart showing "alert count decreased" must be annotated with rule pack, scope, source revision, and dedup normalization version.

### 18.3. Difference Between Review Rate and Fix Rate

Suppose in a week:

~~~text
40 cases triage completed
22 reviewed FP
8 confirmed open
6 duplicate merge
4 verified fixes
~~~

Triage completions = 40; **verified fixes = 4**. Do not label a KPI "bugs fixed = 40." Each confirmed open item requires its own remediation SLA and owner.

### 18.4. Backlog Age by Queue

Report Q0/Q1 overdue counts and P50/P90/P95 age distributions. Overall averages can look healthy even while a Q0 sits unreviewed for 30 days. Tickets marked "waiting for owner" need an escalation clock, not an indefinite pause.

### 18.5. Precision Has Selection Bias

\[
Precision=\frac{TP}{TP+FP}
\]

can only be measured within the **reviewed sample** with verdicts. In a real repo where total vulnerable cases are unknown, recall cannot be derived from TP/alerts. On benchmark fixtures with known TP/FN:

\[
Recall=\frac{TP}{TP+FN}.
\]

Never misclassify Unknowns or missing modules as FN or TN.

### 18.6. The True Fix Loop

Track time to detection, time to first review, time to technical verdict, time to fix, and time to **fix verified on the exact source/build/deployment**. Closing a ticket via suppression does not count as remediation.

### 18.7. Do Not Game KPIs

A low-alert KPI encourages overly broad ignore patterns; a tickets-closed KPI encourages bulk FP; a PR-speed KPI encourages skipping scanners. Use a **balanced scorecard**: scope/quality, critical TPs retained, reviewer error audits, overdue unknowns, and risk mitigation.

### 18.8. What an Executive Summary Should Contain

~~~text
Program status: MIXED (not "all secure")
Required scan quality: 97% valid; gaps explicitly listed
Raw/normalized: 1,286 / 720
Critical Q0: 12; reviewed, pending, overdue numbers
New findings vs legacy: separately tracked
Reviewed TP, FP, Unknown: separate
Confirmed risk remediation: fix/acceptance/mitigation status
Backlog trend: arrival 45 vs capacity 30 -> grows 15/week
Decision: increase effective capacity, tune noisy rule with fixtures,
          preserve required CI controls, owners/dates documented
~~~

All numbers are simulated examples, not real scan outputs. Leadership reports must **state unevaluated exposure and remaining risk**, not merely scanner success percentages.

## 19. 12-Step Runbook When SAST Reports Too Many Findings

### Step 1 — Verify Scope and Ownership

Confirm repositories/services/languages/CI events, security owners, component owners, risk approver, artifact retention, and release window. Never scan unauthorized hosts to boost coverage.

### Step 2 — Check Assessment Quality

Compare source SHA, rule/query/engine versions, planned/actual files/modules, query diagnostics, report integrity, and skipped jobs. Open a **QX quality issue** if Semgrep/CodeQL did not run properly; retain observed findings.

### Step 3 — Freeze Baseline and Separate Raw vs. Canonical

Store raw reports under ACL. Normalize observations and remove retry/branch/cross-tool duplicates with reviewer-safe matching. Report **raw alerts, normalized candidates, and unknowns** separately.

### Step 4 — Identify the Trigger Behind the Alert Spike

Compare against the prior rule/query pack on the same source/engine when feasible. Distinguish newly detected findings from rule updates, actual code changes, scope expansion, and tool/normalizer regressions. Do not treat newly surfaced alerts as newly introduced bugs.

### Step 5 — Establish Risk Queues

Use business impact, exposure, plausible data flow, affected shared trust boundaries, changed-code relevance, and incident signals. Give Q0/Q1 deadlines and escalation; never auto-FP Q3, and assign QX to a platform owner.

### Step 6 — Calculate Capacity and Backlog Forecast

~~~text
Reviewers × review hours/week
− meetings/incident overhead
÷ observed review time per case
= effective weekly triage capacity

Backlog change ≈ canonical arrivals − validated completions
~~~

When arrivals exceed capacity, make **structural changes**: train service owners, automate normalization, tune rules, and protect reviewer time; never promise all 720 cases will finish in one sprint.

### Step 7 — Open Review Lanes

Level 0 auto-normalizes and routes; Level 1 performs quick source review on clear cases; Level 2 deep-dives high-risk, source→sink, custom sanitizer, and auth-policy cases. Enforce reviewer calibration and independent critical-case review per governance.

### Step 8 — Gather Targeted Evidence

For each finding: source SHA, rule/query revision, input→sink path, guard/business policy, owned fixture, and expected behavior. Skip runtime PoCs when source + unit tests suffice; use ZAP only on approved staging under ROE.

### Step 9 — Assign Technical Verdict

Choose **CONFIRMED, REVIEWED_FP, NEEDS_INVESTIGATION, or QUALITY_GAP** with reason and evidence. Never cite "old finding" as a reason for FP; unknowns must carry a due date.

### Step 10 — Define Remediation, Tuning, and Exceptions

Confirmed issues get fix owners, due dates, and retests; FP patterns get rule tuning with positive/negative fixtures; waivers/risk acceptances require proper approvers and expiry. Retain original raw evidence after suppression.

### Step 11 — Enforce Guardrailed CI/CD Policy

Current required scans must be valid; confirmed blocking issues block; urgent high-risk new unknowns require review; legacy backlogs have baseline owners and due dates. Missing reports, wrong SHAs, and skipped required checks must not auto-allow. Never set `continue-on-error` to mask failures.

### Step 12 — Monitor, Review, and Iterate

Measure arrivals/throughput/backlog age, Q0/Q1 overdue, reviewed TP/FP, unknowns, quality gaps, verified fixes, PR latency, and capacity weekly. Hold governance reviews when queues grow, security incidents occur, or rules change; adjust policy under approval and audit.

### 19.1. End-of-Period Handoff Template

~~~text
Period and assets:
Source/build and tool versions:
Required scans valid/failed/partial:
Raw vs canonical findings:
High-impact findings reviewed and pending:
Unknown backlog/age by priority:
Confirmed open, fixed verified, accepted risks:
FP review and rule tuning plan:
Arrival rate vs effective capacity:
CI release blocks, reviews and exceptions:
Owners, due dates and escalation:
Known data limitations:
~~~

The runbook is complete when **obligations are assigned and evidence is complete**, not when every dashboard counter hits zero.

## 20. Case Study: 1,286 Alerts and Two Reviewers

### 20.1. A Synthetic Team

Three services:

- `checkout-api`: public payment API, Java/Spring, owner Checkout.
- `identity-service`: sessions, access tokens, shared auth library, owner Identity.
- `backoffice`: internal operational API, owner Platform.

CI runs Semgrep and CodeQL on source, and ZAP only on approved staging. A ruleset update spikes raw counts. Two AppSec reviewers each have 2 hours/day for triage while a release branch awaits a decision.

### 20.2. Initial Situation

~~~text
Semgrep observations: 850
CodeQL observations: 436
Total raw observations: 1,286

Required scanners: completed
Observed scan execution errors: none; 3 separate ingestion/setup quality issues tracked
Expected source/modules: validated complete
Rule pack changed: yes
New source code in release: some changed auth/payment paths
Normalized canonical candidates: not yet known
~~~

This is **simulated data**, not real tool output. Record reports and tool revisions before triaging.

### 20.3. Deduplicating Down to 720 Cases

| Step | Observations / Cases |
| --- | ---: |
| Raw | 1,286 |
| Retry/PR repeated observations removed | −236 |
| Cross-branch overlapping observations removed | −210 |
| Cross-tool overlapping root cause observations removed | −120 |
| **Canonical cases** | **720** |

The subtracted groups are **non-overlapping in this assumption**. Keep mappings back to raw reports. Do not call 566 deduplicated observations 566 FPs; they are mostly duplicate representations of the same cases.

### 20.4. Grouping by Risk

| Queue | Cases | Example Categories |
| --- | ---: | --- |
| **Q0** | 12 | Auth trust, payment SQL, potential tenant bypass |
| **Q1** | 68 | New changed-code sensitive APIs |
| **Q2** | 240 | Moderate confidence/impact |
| **Q3** | 400 | Lower urgency, mostly legacy |
| **Total** | **720** | All unverified initially |

Do not count all 12 Q0 cases as confirmed critical vulnerabilities; this is **review priority**. Parallel QX quality gaps may exist and must not be subtracted from security candidates.

### 20.5. Two Reviewers Cannot Inspect Everything

~~~text
Two reviewers × 2 hours/day × 5 days/week = 20 hr/week
Overhead allowance = 25%
Effective review time = 15 hr/week
Mean review time assumption = 30 minutes/canonical case
Estimated throughput = 30 cases/week
~~~

With 45 new canonical arrivals/week, the backlog grows **15 cases/week**. Waiting to review all 720 before releasing halts all plans; skipping Q0 to ship invites serious risk.

### 20.6. First-Week Action Plan

1. Tooling owner ensures query packs and CodeQL extraction are valid.
2. Review the 12 Q0 cases first, especially public checkout and auth.
3. Assign due dates/release reviews to Q1 cases on changed release code.
4. Put Q2/Q3 into managed queues with stratified sampling to identify FP rule patterns.
5. Service owners provide call-path and authorization fixtures.
6. Detection engineer tunes noisy rules while preserving confirmed positives.
7. CI policy enforces required quality checks + risk-based release gates under governance.
8. Report true backlog numbers without claiming "1,286 security bugs."

### 20.7. One Q0 Is a Real SQL Injection

Semgrep flags unsafe SQL string building in `checkout-api`; CodeQL shows a source→sink path. The reviewer verifies a request field reaches `Statement` execution; the owner switches to bound parameters and adds regression tests. Rerun Semgrep/CodeQL on the **fix SHA** with expected modules evaluated; if runtime behavior needs verification, test only on owned fixtures or staging.

That root cause produced 18 raw observations yet **one remediation case** (once the reviewer confirmed the corresponding callers). Callers with different guards must be reviewed separately.

### 20.8. One Q1 Is a True False Positive

A Semgrep "hardcoded credential" rule matches literal `"demo-secret"` in a unit test fixture never deployed and not an active credential. The reviewer checks test-only usage, build inclusion, and fixture docs, concluding `REVIEWED_FP` for that **specific semantic case**. Rule tuning reduces this pattern while preserving positive fixtures for active-secret scenarios. Never suppress the entire secrets rule.

### 20.9. Another Q0 Remains Inconclusive

CodeQL flags a missing auth check in `identity-service`, but the framework uses a custom filter. The reviewer has not yet proven the filter runs on that endpoint:

~~~text
State: NEEDS_INVESTIGATION (not FP)
Impact: shared auth and tokens
Question: does middleware enforce required principal/role?
Owner: identity-service + security reviewer
Evidence needed: policy mapping, integration fixture, build
Gate: REVIEW_REQUIRED until authorized decision
~~~

Do not run active ZAP on production for clarity. Isolated integration tests and approved staging journeys are appropriate.

### 20.10. After 4 Weeks: Simulated Outcomes

Assuming verified rule tuning + service-owner triage improve arrivals and throughput:

| Metric | Before | After 4 Weeks | Interpretation |
| --- | ---: | ---: | --- |
| New canonical candidates/week | 45 | 20 | Rule tuning, dedup, and changed sources |
| Effective reviewed cases/week | 30 | 40 | Service owner participation, templates |
| Net backlog change/week | +15 | −20 | Trend rate only |
| Scanner quality issues | 3 | 0 | After platform fixes |
| Q0 overdue | 4 | 0 | Improved escalation |
| Confirmed fixes verified/4 weeks | 2 | 11 | Real risk reduction over closure count |
| Reviewed FP labels | Tracked | Tracked | Evidence-backed |

Figures are **problem assumptions**, not benchmarks. Four weeks does not clear the backlog to zero; at a steady −20/week, 720 cases still take months without additional capacity.

### 20.11. Why Security Cannot Yet Declare "Full PASS"?

Even when Q0 is reviewed, Q2/Q3 still hold unknowns. Urgent Q0 unknowns need explicit decisions, accepted risks carry expiry, and staging DAST does not cover every role unless scheduled. Accurate reporting:

~~~text
Assessment quality: valid for specified SAST source scope
Confirmed critical issues: status and evidence linked
High-risk candidate reviews: progress and overdue reported
Unknown backlog: 720 initially, trend explicitly measured
ZAP runtime assurance: only approved observed routes
Release decision: scoped, with documented risk owner
~~~

Never write "Zero critical findings ⇒ zero risk" while unknowns remain.

### 20.12. Lessons from the Case Study

- You cannot triage raw alerts effectively without validating scope and deduplicating.
- Capacity math prevents impossible SLAs.
- Q0/Q1 need dedicated deadlines and experts rather than waiting behind the whole backlog.
- Sampling and tuning must preserve confirmed positives.
- Security gates must never convert tool failures into clean passes.
- Source review, CodeQL traces, and safe fixtures are often faster than blind DAST.
- Report **verified risks, unknowns, scope gaps, and owners** together.

## 21. 12-Step PoC: Simulating Backlog Triage on Safe Data

The goal of this PoC is to **validate the workflow**, without needing to generate 1,286 real alerts or scan production. Use synthetic source code, exported **sanitized fixture results** matching verified tool schemas, and an authorized CI test environment. Never alter master/global state during the exercise.

### Step 1 — Write Scope and ROE

~~~yaml
# Internal PoC manifest, not tool-specific native config.
poc:
  service: "synthetic-checkout"
  source: "owned-java-fixture-repository"
  appsec_owner: "training-security-reviewer"
  tools: ["semgrep", "codeql"]
  optional_dast: "zap-passive-on-approved-isolated-staging"
  prohibited:
    - "production active scanning"
    - "unapproved third-party endpoints"
    - "customer data or real secrets"
  objectives:
    - "preserve scan quality and provenance"
    - "normalize and triage a realistic alert backlog"
    - "protect CI security gate from false PASS"
    - "measure capacity and unknown risk"
~~~

If ZAP is not authorized, the PoC remains valuable via **SAST + policy replay**; record `DAST_NOT_EVALUATED` rather than hitting an unauthorized target.

### Step 2 — Prepare Synthetic Data

Create 100–200 diverse synthetic raw observations:

- Direct unsafe SQL construction positive.
- Prepared statement negative.
- Missing authorization guard positive.
- Valid authorization control negative.
- Hardcoded fake credential false match.
- Duplicate source/sink across Semgrep/CodeQL.
- Same root cause across multiple commits.
- Missing module / rule load error cases.
- Unknown custom sanitizer needing owner review.
- Critical-case regression fixture.

Ground-truth labels must remain separate from detector output and be recorded beforehand by the fixture author.

### Step 3 — Record Tool and Rule Revisions

For Semgrep: rule IDs, engine, and source scope. For CodeQL: CLI/query version, expected vs. actual database extraction modules, and SARIF validity. Do not assume a language or build mode is supported across all versions; pin the verification environment.

### Step 4 — Run Scanners on Fixtures if Tools Are Available

Use an **approved local test runner/source**; do not log credentials. If tools are not installed or lack licenses/support, use sanitized fixture reports to test the **normalizer/policy layer** and record real execution as `NOT_TESTED`—never claim a complete scanner run.

### Step 5 — Mandatory Validation Before Ingestion

~~~text
expected SHA == observed SHA
required rules/queries actually loaded/executed
expected source modules/files covered
JSON/SARIF schema valid
no source/role mismatch or hidden parser failures
all required runs parsed
report tied to current attempt
~~~

Fault injection: mock a scanner failure producing an empty report; the validator must **FAIL**, not create a clean assessment.

### Step 6 — Normalize into Canonical Cases

Merge duplicate retry/branch/cross-tool observations based on source/sink/root-cause evidence. Preserve traceability:

~~~text
rawObservationId -> canonicalCaseId -> sourceRevision
                -> scannerRuleRevision -> reviewEvidence
~~~

Test for false merges: two distinct vulnerable sinks sharing the same CWE must not be merged.

### Step 7 — Create Risk Queues

From the 100 synthetic cases, tag criticality, exposure, changed-code status, confidence, and owner. Q0/Q1 need reviewers and due dates; Q2/Q3 are scheduled; QX reflects tool errors. High-impact unknowns must not drop to Q3 simply for lacking data.

### Step 8 — Triage Across Three Levels

Level 0 normalizes, Level 1 source-reviews clear cases, Level 2 inspects source→sink/domain/policy fixtures. Run positive/negative Java regression tests on **owned fixtures**; record TP/FP/UNKNOWN and reason codes. Never treat a raw scanner alert as TP ground truth.

### Step 9 — Use DAST Only When Runtime Evidence Is Required

A cookie issue can be checked on authorized staging via passive ZAP. Missing tenant guards are verified with synthetic A/B integration tests, optionally supplemented by approved staging API checks. Enforce request budgets and stop conditions, and record role/route coverage. Never enable active scanning by default.

### Step 10 — Replay the CI Gate

Create labeled cases:

~~~text
A: confirmed critical on changed code -> BLOCK
B: verified FP -> not block exact case
C: urgent unknown in auth -> REVIEW_REQUIRED
D: CodeQL missing module -> QUALITY_BLOCK/WAIVER
E: required job skipped -> NOT_EVALUATED, not ALLOW
F: valid clean scope -> ALLOW_IN_EVALUATED_SCOPE
G: expired risk acceptance -> REVIEW/BLOCK according to policy
~~~

The gate must preserve both **quality and security reasons** when a tool failure and a confirmed TP co-occur.

### Step 11 — Compute Capacity, Sampling, and Metrics

Assume 720 canonical backlog, 45 new/week, 30 reviewed/week; report +15/week. For Q3 sampling, record strata, review counts, descriptive FP estimate, and unknowns. After verified rule tuning, measure new arrivals, critical TP retention, and incorrect dismissal rate.

### Step 12 — Output Report and Action Plan

~~~text
PoC source and fixture revision:
Semgrep / CodeQL versions and actual execution:
ZAP authorization/ROE and runtime test status:
Assessment quality evidence:
Raw observations vs canonical candidates:
TP/FP/UNKNOWN/not evaluated by risk tier:
Reviewer assignment and due dates:
Sampling design and uncertainty:
CI gate replay and false allow/block cases:
Weekly arrival vs capacity and backlog forecast:
Rule tuning TP retention and FP effects:
Fix verification / waiver and approvals:
Known gaps and next actions:
Decision: ADOPT / MODIFY / HOLD / REJECT
~~~

**A PoC succeeds** when the system accurately identifies findings, preserves unknowns, blocks false PASSes, and enables reviewer decisions—not when every raw alert is closed.

### 21.1. Fault-Injection Matrix

| Test ID | Simulated Fault | Expected |
| --- | --- | --- |
| F01 | Semgrep ruleset fails to load | Assessment invalid |
| F02 | CodeQL missing critical module | Full coverage invalid |
| F03 | SARIF parser reads only first run | Parser test fails |
| F04 | Old source SHA report reused | Provenance fails |
| F05 | Retry duplicated report | One canonical observation lineage |
| F06 | Two distinct sinks with same CWE | Do not false merge |
| F07 | R2 rule drops confirmed critical TP | Rule retention guardrail fails |
| F08 | Bulk FP suppression without evidence | Policy review/block |
| F09 | ZAP only reaches login | Protected runtime not evaluated |
| F10 | ZAP hits 429/5xx | Safe stop, partial |
| F11 | Required scan skipped but collector writes `[]` | Quality gate fails |
| F12 | Expired waiver permits release | Wrong gate decision |
| F13 | SQL fixed but query disabled | Not FIXED_VERIFIED |
| F14 | Unknown auth case marked auto-FP | Reviewer policy violation |
| F15 | Q3 starvation for 90 days | Overdue escalation |
| F16 | 1,286 raw counted as 1,286 confirmed | Data normalization/report fails |

Fault injections must use fixtures, mocks, and test runners, **never disrupting live systems**.

## 22. 26 Practice Scenarios A–Z and Guidance

Each case requires identifying **risk, current verdict, owner/queue, verification method, and release/CI action**. All scenarios are synthetic.

### Scenario A — 1,286 Alerts Simultaneously Block PRs

After upgrading Semgrep rules, all results become required failures, halting merges.

**Guidance:** Validate scope, deduplicate, separate new/legacy and TP/FP/unknown. Review Q0/Q1 early; manage legacy with owners/backlog; neither disable the scanner nor auto-bypass confirmed criticals.

### Scenario B — Bulk-Closing 500 Alerts as FP

Two reviewers mark 500 results FP without reading source code.

**Guidance:** Insufficient evidence. FP requires a technical verdict per semantic case. Sampling supports estimation only, never bulk-dismissal of unknowns.

### Scenario C — Semgrep and CodeQL Flag the Same SQL Sink

Two observations share the same source SHA and data-flow root cause.

**Guidance:** Can become one canonical case with two observations, keeping provenance. Never auto-merge distinct sinks merely on matching CWE/severity.

### Scenario D — Empty SARIF Due to Missing CodeQL Module

Expected Java modules include `payments`, yet the database extracted only `api`.

**Guidance:** QX assessment gap; do not conclude 0 bugs. Fix build/extraction, rerun queries, and retain existing findings.

### Scenario E — One Helper Generates 200 Alerts

An unsafe SQL wrapper is called across many APIs.

**Guidance:** Review the root cause and caller trust boundaries; one fix may resolve many sites; test key callers and do not auto-close independent issues.

### Scenario F — "Hardcoded Secret" in a Test Fixture

Semgrep ERROR flags literal `fake-password`, not an active credential.

**Guidance:** Check build inclusion and real exposure; can be reviewed FP for that specific case. Tune rules with a positive active-secret control, without suppressing the entire class.

### Scenario G — Medium Finding in Auth Trust Core

CodeQL flags a missing guard in a shared auth service; business path is unclear.

**Guidance:** High-impact uncertainty Q0/Q1; verify middleware/security policy and safe fixtures—never downgrade to Q3 due to low confidence.

### Scenario H — ZAP Returns 429

A reviewer wants to raise thread counts to "finish the job."

**Guidance:** Safe stop per ROE and report partial; coordinate with staging owner without exceeding request budgets or falling back to production.

### Scenario I — Developer Says an Allowlist Exists

An SQL identifier accepts untrusted input; code uses a custom allowlist.

**Guidance:** Verify exact allowed values, enforcement, and bypass paths; without sufficient evidence, keep Unknown/Level 2 rather than marking FP by method name.

### Scenario J — Missing Tenant Guard Rated Low

A public customer profile endpoint may leak cross-tenant data.

**Guidance:** Q0/Q1 based on business impact, verified with owned A/B fixture assertions; do not let scanner severity dictate priority alone.

### Scenario K — KPI of 100 Tickets Closed per Day

The team mostly merges duplicates and FPs, then reports 100 vulnerabilities fixed.

**Guidance:** Separate workflow completions, confirmed open, reviewed FP, duplicates, and `FIXED_VERIFIED`; audit incorrect dismissals.

### Scenario L — 20 Reviewed Alerts Extrapolated to 90% FP Repo-Wide

The sample contains only low-severity cases in one service.

**Guidance:** Selection bias. Use stratified sampling by rule/service/priority; keep unknowns intact and never merely sample Q0/Q1.

### Scenario M — Scanner Error Converted to `[]`

A wrapper uses `continue-on-error` and the collector writes zero results.

**Guidance:** Quality gate fails. Verify binary/rules/extraction/current SHA/report; prevent false PASS, bound retries, and preserve findings.

### Scenario N — Rule Pack Change Causes Fingerprint Drift

The same SQL sink reappears as "new" because line numbers shifted.

**Guidance:** Semantic root-cause canonical matching; classify as moved/re-detected, preserving first/last seen and raw run evidence.

### Scenario O — Arrival 45, Throughput 30

Backlog is 720 cases; business demands clearing all of them in 1 month.

**Guidance:** `ΔB=+15/week`, target is infeasible. Tune with positive controls, increase reviewer capacity, prioritize, and deliver an honest forecast.

### Scenario P — Confirmed Critical Legacy Issue Unresolved for 2 Years

The team cites "old bug" to skip remediation SLAs.

**Guidance:** Legacy status does not exempt confirmed criticals; risk owner reviews for fix, compensating controls, or time-bound accepted risk.

### Scenario Q — ZAP 200 API Response Is Login HTML

Session expired; crawler receives the login page and counts the protected route as covered.

**Guidance:** Auth baseline failure; verify `/api/me`, response type, and handler. Mark protected scope `NOT_EVALUATED`, not clean.

### Scenario R — WAF 403 Counted as AuthZ PASS

B's request for A's object is blocked by edge WAF before reaching the backend.

**Guidance:** Insufficient proof of application authorization; use owned A/B fixtures and handler-level policy evidence without bypassing WAF outside ROE.

### Scenario S — CodeQL Query Tuning Cuts Alerts by 80%

A model trusts a sanitizer, but the helper only trims whitespace.

**Guidance:** Lost TP risk; test with positive vulnerable fixtures and same-source R1/R2 comparison; hold or roll back if critical detection is lost.

### Scenario T — CVE Advisory Triggers SAST Alerts

Multiple repos report a dependency vulnerability without knowing if the component version is affected.

**Guidance:** Verify CVE applicability, reachability, and exposure; do not attach EPSS to generic raw alerts. Use SCA, source review, and approved tests—never active production scans by default.

### Scenario U — Q3 Goes Unreviewed for a Year

Critical lanes consume all capacity, leaving Q3 overdue.

**Guidance:** Aging priority, reserved capacity, overdue dashboards, and periodic reclassification. Low priority does not mean never review.

### Scenario V — Accepted Risk Turned Into FP

A confirmed issue has an approved 30-day waiver, yet the tracker flips its technical verdict to false positive.

**Guidance:** Keep the `CONFIRMED` verdict and `ACCEPTED_RISK` disposition separate, with scope, controls, expiry, and re-review date.

### Scenario W — Finding Disappears After Fix While Rule Is Also Disabled

Developer parameterizes the query, CI excludes the query pack, and zero results appear.

**Guidance:** Not `FIXED_VERIFIED`. Re-enable the detector and positive fixture, scan the fix SHA with complete source/module coverage, and run regression tests.

### Scenario X — Requesting Active ZAP on Production for All Alerts

The team lacks staging and wants to "quickly verify" 1,286 findings on the Internet-facing app.

**Guidance:** Refused without explicit ROE/approval. Use source review, owned fixtures, and authorized staging passive/targeted tests. More scans do not create reviewer capacity.

### Scenario Y — Dashboard Shows 80% FP Without a Denominator

Reviewers report a percentage without stating how many cases were reviewed.

**Guidance:** Report `reviewed FP / (reviewed TP + FP)`, sample size, and selection method; do not call it FPR over all safe cases. Unknowns must remain visible.

### Scenario Z — Q0 Auth Case Waiting 10 Days for Owner

The flaw may be critical, the team lacks a domain reviewer, and CI stays green.

**Guidance:** Escalate to service/security/risk owners and keep `NEEDS_INVESTIGATION`/overdue. Enforce `REVIEW_REQUIRED` or restrict rollout per policy; never auto-FP to meet a deadline.

## 23. Response Checklist When Verification Capacity Is Insufficient

### 23.1. SAST Input Quality

- [ ] Scanned the exact source SHA/branch and required CI jobs actually ran.
- [ ] Semgrep rule packs / CodeQL queries include version and execution diagnostics.
- [ ] CodeQL database extracted all planned modules and languages.
- [ ] No hidden parse/query timeouts or report schema corruption.
- [ ] All required SARIF `runs` parsed, not just `runs[0]`.
- [ ] Upload/host ingestion failures distinguished from analysis failures.
- [ ] Rule/config/ignore changes recorded with no silent scope shrinkage.
- [ ] Failed/partial/skipped scans never converted into empty results.
- [ ] Findings observed in validly scanned portions are preserved.
- [ ] Report artifacts are access-controlled and redacted for source/tokens/PII.

### 23.2. Normalization and Prioritization

- [ ] Separate raw observations, canonical cases, TP/FP/Unknown, and not evaluated.
- [ ] Repeated PR/retry observations not counted as separate vulnerabilities.
- [ ] Cross-tool dedup backed by source/sink/root-cause evidence.
- [ ] No false merging of independent sinks solely on matching CWE/severity.
- [ ] Retain per-tool rule ID, source SHA, locations, and first/last seen.
- [ ] Queues Q0–Q3 based on impact, exposure, plausible path, and changed code.
- [ ] Low confidence does not auto-demote high-impact unknowns to Q3.
- [ ] QX quality gaps assigned to a platform owner with escalation.
- [ ] Exploited advisories / incident signals verified for applicability before override.
- [ ] Confirmed legacy critical issues not exempted from remediation.
- [ ] Heuristic tier scores carry rationale and overrides, never impersonating CVSS/EPSS.

### 23.3. Triage and Technical Verdicts

- [ ] Level 0 automation only normalizes/routes; never auto-closes as FP.
- [ ] Level 1 source review captures entry/source/sink/guard context.
- [ ] Level 2 targeted tests have an explicit reason and question.
- [ ] Known positive/negative fixtures support reviewers.
- [ ] Confirmed TPs record violated business invariant, revision, and fix owner.
- [ ] Reviewed FPs record evidence and reopen triggers.
- [ ] Unknowns retain due dates, owners, and escalation without silent closure.
- [ ] `FIXED_VERIFIED` assigned only after valid regression on the exact fix artifact.
- [ ] Suppressions are narrow with owner, justification, and review.
- [ ] Critical technical verdicts receive independent reviewer checks when required by policy.
- [ ] Random audits of FP/dedup/accepted-risk decisions check for wrong dismissals.

### 23.4. Capacity, Backlog, and Sampling

- [ ] Review capacity based on effective hours, accounting for overhead.
- [ ] Review time uses representative time-per-case distributions.
- [ ] Arrival rate counts **new canonical candidates**, not raw duplicate alerts.
- [ ] Backlog equation and forecast reported with explicit assumptions.
- [ ] Q0/Q1 have dedicated SLAs rather than waiting for full Q3 burn-down.
- [ ] WIP limits, aging priority, escalation, and ownership defined.
- [ ] Q2/Q3 sampling stratified by rule/service/priority.
- [ ] Sample size, selection method, unknowns, and uncertainty recorded.
- [ ] Weighted estimates reflect strata populations.
- [ ] Unreviewed cases are never bulk-labeled FP via sampling.
- [ ] Service owner training/calibration increases throughput while preserving quality.
- [ ] Metrics separate triage completions from verified remediation.

### 23.5. Targeted SAST and ZAP

- [ ] Semgrep and CodeQL results reviewed against actual tool capabilities.
- [ ] CodeQL source/sink traces backed by build/database quality evidence.
- [ ] Query/rule tuning preserves known critical TPs without silently dropping recall.
- [ ] DAST used only when runtime evidence is genuinely required, not "scan everything just in case."
- [ ] ZAP target, role/context, ROE, and deployment revision recorded.
- [ ] Passive/baseline distinguished from authenticated/active scans.
- [ ] Active scans run only with dedicated approval, request budgets, stop rules, and cleanup.
- [ ] 200 login HTML / 403 WAF / 429 not counted as covered handlers.
- [ ] Authorization tests use synthetic A/B owned fixtures.
- [ ] Unavailable staging never falls back to production.
- [ ] Secret-like findings never verified by testing live credentials.

### 23.6. CI/CD Security Governance

- [ ] Quality gate independent from security finding gate.
- [ ] New high-risk changed-code candidates have a release review path.
- [ ] Legacy unknowns have baseline, owner, and backlog SLAs.
- [ ] Confirmed blocking issues never ignored because they are legacy.
- [ ] Failed/skipped required scanners never auto-ALLOW.
- [ ] Release decisions state evaluated scope and unresolved gaps explicitly.
- [ ] Accepted risk separated from reviewed FP and assessment waiver.
- [ ] Waivers require approver, scope, controls, expiry, and audit.
- [ ] Expired waivers trigger review/block per policy.
- [ ] Untrusted PRs cannot disable independent required checks.
- [ ] Changes to rules/severity/ignores/normalizers require protected approval.
- [ ] CI status reflects only what was evaluated, never claiming "app secure."

### 23.7. Executive Reporting and Continuous Improvement

- [ ] Raw observations and canonical candidates displayed separately.
- [ ] Q0/Q1 overdue, Unknown counts, and ages not hidden.
- [ ] Confirmed open, reviewed FP, verified fixes, and accepted risks separated.
- [ ] Valid scan completion and coverage gaps broken down by service/language.
- [ ] Arrival/throughput/backlog change computed in consistent canonical units.
- [ ] Precision computed only on reviewed samples with selection caveats.
- [ ] Recall computed only on benchmarks with ground-truth TP/FN.
- [ ] Alert drops from rule/scope drift annotated.
- [ ] Reopened or wrongly dismissed cases undergo quality review.
- [ ] Triage SLA separated from remediation SLA and scanner restoration SLA.
- [ ] Next action, owner, and due date documented for every major gap.
- [ ] Report "insufficient evidence" when evidence is lacking rather than turning green.

## 24. References and Implementation Limitations

The following official sources serve as starting points to **verify against your actual version, CI host, license/plan, and environment**. This lesson did not directly execute commands, Semgrep, CodeQL, ZAP, or Java builds; policies, thresholds, and figures in the scenario are pedagogical examples:

1. [Semgrep Documentation](https://semgrep.dev/docs/) — CLI, rulepacks, scan modes, tuning, and CI behavior.
2. [Semgrep Rule Writing](https://semgrep.dev/docs/writing-rules/overview/) — writing rules, rule tests, positive/negative examples.
3. [Semgrep CI/CD](https://semgrep.dev/docs/semgrep-ci/overview/) — integration, configuration/modes requiring verification.
4. [CodeQL Documentation](https://codeql.github.com/docs/) — code databases, queries, data flow, and findings.
5. [CodeQL CLI Manual](https://docs.github.com/en/code-security/codeql-cli/codeql-cli-manual) — CLI commands, database/query analysis per version.
6. [CodeQL Query Writing](https://codeql.github.com/docs/writing-codeql-queries/about-codeql-queries/) — data-flow models and query semantics.
7. [GitHub Code Scanning](https://docs.github.com/en/code-security/code-scanning) — SARIF upload, code-scanning alerts, and branch/PR integration.
8. [OASIS SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — `runs`, `results`, tool rules, locations, and fingerprints.
9. [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — proxy, passive/active, scripts, scope, and add-ons.
10. [OWASP ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — job plans and capabilities per add-on.
11. [OWASP ZAP Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — packaged baseline scan behavior per image/version.
12. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — auth/session/authorization and runtime verification.
13. [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — expected security controls and business authorization assertions.
14. [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) — manual code review, root cause, and verification.
15. [OWASP Software Assurance Maturity Model](https://owaspsamm.org/) — governance, verification, and continuous improvement.
16. [NIST Secure Software Development Framework SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) — secure development, verification, and remediation.
17. [FIRST Common Vulnerability Scoring System](https://www.first.org/cvss/) — severity assessment; does not replace business criticality.
18. [FIRST Exploit Prediction Scoring System](https://www.first.org/epss/) — CVE exploit-prioritization signal; not for arbitrary raw SAST alerts.
19. [CISA Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) — confirmed exploited CVEs; applicability must be verified for target.
20. [GitHub Actions](https://docs.github.com/en/actions) — CI triggers, permissions, required checks, and artifacts.
21. [GitLab CI/CD](https://docs.gitlab.com/ci/) — jobs/pipelines, artifacts, protected variables, and policies.
22. [Jenkins Pipeline](https://www.jenkins.io/doc/book/pipeline/) — build stages, failure handling, and archived reports.
23. [NIST Engineering Statistics Handbook](https://www.itl.nist.gov/div898/handbook/) — sampling, estimation, and limitations when computing rates.

### 24.1. Verify Capabilities on Actual Runners

Do not assume:

- All Semgrep engines/modes support taint/code paths identically.
- CodeQL auto-extracts all Java modules in every project.
- Every SARIF host/plan ingests and displays findings identically.
- Every ZAP container includes AJAX Spider/browser drivers.
- Baseline passive scans automatically evaluate all authenticated APIs.
- A rule update that reduces alerts represents remediation or higher precision.
- "High severity" means automatically exploitable.
- A reviewed FP sample represents all of Q0–Q3.
- Source test evidence guarantees runtime behavior in another deployment.
- A reviewed FP or accepted risk allows disabling the scanner entirely.

Maintain a `SUPPORTED, NOT_SUPPORTED, NOT_TESTED, CONDITIONAL` matrix per tool, version, and environment.

### 24.2. Privacy and Testing Accountability

SARIF, Semgrep JSON, ZAP HTTP history, and internal tickets may contain source snippets, endpoint paths, test accounts, or PII. Apply restricted artifacts, redaction, retention policies, and access audits. Never send real tokens to LLMs or third-party trackers; when using automation to assist triage, **authorized humans remain accountable for verdicts and risk decisions**. All DAST must stay within ROE, use synthetic accounts/objects, and include stop/cleanup controls.

## 25. Key Takeaways

**When SAST reports many findings and the team lacks verification capacity, the first priority is preserving assessment quality and separating raw observations from canonical security cases—not turning off rules or mass-marking FPs.** Preserve source SHA, rule/query revisions, tool diagnostics, and actual coverage; **Semgrep and CodeQL generate hypotheses about source code**, not automatic proof of exploitability. Normalize and deduplicate with reviewer safeguards, separate **Q0/Q1 urgent, Q2/Q3 backlog with SLAs, and QX tool-quality gaps**, and prioritize by impact, exposure, changed code, and plausibility rather than raw severity alone. Calculate **arrival rate, review throughput, and backlog age** to see whether you need more reviewers, component-owner delegation, or rule tuning backed by positive/negative fixtures. **Sampling provides bounded FP estimates, never permission to close unknowns.** Verify source→sink with code review and deterministic regressions; run **ZAP/DAST only on authorized staging** when runtime evidence is truly required. In CI/CD, decouple the **quality gate from the security gate**, retain confirmed blockers and urgent unknowns, and manage legacy backlogs and waivers with owners and expiry; scanner failures or missing modules must never turn into `0 findings`. Accurate reports must disclose **TP/FP/Unknown, not evaluated, fix verified, owner, due date, remaining risk, and evidence limits**, so release and remediation decisions rest on technical truth rather than ticket closure counts.
