# Setting Remediation Deadlines by Risk Level and Owner

## 1. Objective: Turning Security Alerts into Time-Bound Accountability

A CI/CD pipeline can generate hundreds of findings from **Semgrep**, **CodeQL**, and **OWASP ZAP**. Yet a report full of alert counts still fails to answer: *which bugs must be fixed first, who holds authority to fix them, by when must they finish, and how do we know the fix actually works?*

In a learning application example: Semgrep flags Java code with potential SQL injection, CodeQL traces user input to the query, and ZAP reports a missing protective header on a public page. If developers simply label all three `High` and dump them into an unowned backlog, debt quickly spirals out of control. Conversely, an alert labeled `Medium` sitting on a public API holding student records and under active exploitation may demand far more **urgent** action than many context-free `High` alerts.

This topic belongs to the **Triage and Prioritization** chapter of the `DEVSECOPS_SAST_DAST` module. Its goal is to distinguish static analysis (SAST) from dynamic testing (DAST), **read and verify findings, reduce false alarms, select appropriate actions**, and bind each finding to a **risk level, remediation deadline, owner, and closure evidence** inside DevSecOps workflows.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **scanner severity**, **real-world risk**, **handling priority**, and **committed deadline**.
2. Assess risk using exploitation evidence, access scope, asset value, impact, and compensating controls.
3. Design risk-tiered SLAs/SLOs, clock-start rules, and overdue conditions.
4. Assign the right **Directly Responsible Individual (DRI)** and **accountable owner**, even when multiple teams participate.
5. Handle duplicates, false positives, recurrences, priority shifts, and approved exceptions without losing history.
6. Verify fixes using SAST/DAST, regression tests, and deployment-version checks before closing findings.
7. Design CI/CD quality gates and meaningful overdue metrics.

## 2. Four Concepts to Keep Separate

| Concept | Question answered | Example | Common mistake |
| --- | --- | --- | --- |
| **Tool severity** | How severe did the rule/scanner rate the symptom? | ZAP: `Medium`; CodeQL: `High` | Treating the tool's label as the final verdict |
| **Contextual risk** | Given this asset, config, exposure, and impact, how could the org suffer? | BOLA on student grade data has major impact | Scoring public production identically to an isolated demo |
| **Priority** | Which item goes first among competing risks? | P0: actively exploited; P1: confirmed public access path | Sorting by ease of fix or alert volume |
| **Deadline / due date** | From which start point to when must completion criteria hold? | P1: fix and verify within 7 calendar days per **sample policy** | Writing "ASAP" or resetting deadlines on owner change |

**Core point:** there is no universal rule that every scanner's `Critical` must be fixed in 24 hours or `Medium` can always wait 30 days. Deadlines are **organizational risk-governance decisions**, further constrained by contracts, regulations, customer commitments, and incident response workflows. Any day counts in this lesson merely **illustrate how to build policy**, not a universal SLA standard.

### 2.1. Finding Lifecycle

```mermaid
flowchart LR
    A["Scanner / test / report"] --> B["Triage and verification"]
    B --> C{"Valid finding?"}
    C -->|"Not applicable / FP"| X["Close with reason + evidence"]
    C -->|"Insufficient info"| H["Needs investigation<br/>owner + triage milestone"]
    C -->|"Valid"| D["Score risk + priority"]
    D --> E["Assign owner + due date<br/>and treatment plan"]
    E --> F["Contain / fix / compensating controls"]
    F --> G["Retest + verify deployment"]
    G --> I{"Closure criteria met?"}
    I -->|"No"| E
    I -->|"Yes"| J["Closed verified<br/>keep audit trail"]
```

Depending on the system, states like `duplicate`, `risk_accepted`, `exception_pending`, `reopened`, or `not_reproducible` also exist. **Define states and transition permissions** clearly so ticket creators cannot self-mark fixed without evidence.

## 3. Inputs for Setting Deadlines: Findings Must Be Trustworthy

### 3.1. Checks Before Prioritizing

| Check | Question | Typical evidence |
| --- | --- | --- |
| **Right asset** | Does the host/repo/module fall in assessment scope? | Service ID, route, repo, commit/build, environment |
| **Right version** | Do scanner and running system match the stated build? | Commit SHA, image digest, deployment ID |
| **Right class** | Is this SQL injection, BOLA, config exposure, or just a heuristic signal? | Source->sink, request/response, code review |
| **Reachable** | Is the bug on a public API, post-login, internal network, or dead code? | Authn/role, reachable route, network boundary |
| **Real impact** | Which data can be read/altered, or which feature disrupted? | Test fixtures, postconditions, trust boundaries |
| **Exploitation prerequisites** | What privileges, user clicks, or special configs are needed? | Verified preconditions |
| **Existing controls** | Do authz, validation, WAF, sandboxing, segmentation actually guard that flow? | Tests and effective configs |
| **Confidence** | Confirmed, suspected, false positive, or coverage gap? | Replay/tests, query support, false-positive rationale |

A finding **lacking sufficient information** must not drift indefinitely. Assign a **triager**, verification deadline, and provisional decision based on potential danger. If active exploitation or sensitive data exposure is suspected, follow corresponding response procedures **even before full triage finishes**.

### 3.2. SAST and DAST Provide Different Evidence

| Source | Proves well | Does NOT prove alone |
| --- | --- | --- |
| **Semgrep** | Code/config patterns matching rules; suspicious paths for review | Code definitely executes without other control layers |
| **CodeQL** | Code dataflows and APIs modeled by active queries | Production routes are truly reachable, or runtime privileges/tenants |
| **ZAP** | HTTP behavior, responses, cookies/headers, select runtime flaws observed | All roles, states, workers, and endpoints were tested |
| **API/integration tests** | Business states, owner/tenant, postconditions on defined fixtures | Every real-world environment variant was covered |
| **Manual review** | Business policy, exception paths, contextual impact | Replacing repeatable CI/CD tests |
| **Operations/telemetry** | Incident evidence, exploit attempts, real access patterns | Logs themselves are always complete and error-free |

**Avoid false inferences:** "ZAP stayed silent" does not prove Semgrep is FP if ZAP missed the route or login; "CodeQL saw taint" does not prove SQL injection if queries genuinely bind parameters safely; "0 findings" from a failed pipeline is not a clean result.

### 3.3. Locking Minimum Facts Before Creating a Deadline

A record ready for the security backlog should specify:

- Stable **Finding ID** and duplicate group (if any).
- **Affected asset**: service, repo, commit, route, package/dependency, environment.
- **Flaw and impact**: data leak, authz bypass, RCE, injection, secret exposure, misconfiguration...
- **Evidence**: code path, rule ID, scan ID, sanitized response/trace.
- **Verification status** and missing assumptions.
- **Assessed risk level**, beyond scanner severity.
- **DRI + accountable owner**, plan, deadline, and verifier.

Never include passwords, cookies, access tokens, real student data, or secret-bearing payloads inside shared tickets. Create redacted evidence documents while keeping sensitive originals in access-controlled incident storage.

## 4. Contextual Risk Assessment: Do Not Score on One Dimension

### 4.1. Deciding Factors

| Factor | Specific question | Example |
| --- | --- | --- |
| **Exposure** | Internet, VPN, VPC, tenant, or local only? | Public API open to unauthenticated guests |
| **Exploitability** | Needs auth, user clicks, high roles, race conditions? | IDOR via client-chosen ID |
| **Impact** | Level of confidentiality/integrity/availability loss or business error? | Altering grades, leaking student profiles |
| **Asset criticality** | Does the asset hold sensitive data or vital services? | Core authentication service |
| **Evidence confidence** | Verified by tests or heuristic only? | A reads B's record on test fixture |
| **Threat activity** | Confirmed exploitation or targeting signals? | Related incident logs |
| **Reachability** | Can the buggy path be reached under deployed config? | Package has CVE, yet code path unused |
| **Controls** | Are defense layers real, reliable, and monitored? | Network segmentation + service authz |
| **Scope/blast radius** | How many users, tenants, records, or services impacted? | All users vs. one test tenant |

A **risk assessment** should document reasoning across key factors, not merely spit out a formula number. CVSS can serve as a technical starting point for applicable vulnerabilities, yet **environment, threats, and business impact** must be weighed before setting deadlines.

### 4.2. CVSS, EPSS, KEV, and Exploitation Evidence

- **CVSS**: system scoring technical vulnerability traits; record rating and version clearly. CVSS is not an SLA clock and cannot replace organizational risk scoring.
- **EPSS**: model-forecasted exploitation probability for supported **CVEs**; probability is neither proof of actual exploitation nor directly applicable to custom business-logic bugs.
- **CISA KEV**: catalog of CVEs with **evidence of real-world exploitation** under program criteria; if a CVE matches your exact version/scope, it is a strong priority signal. KEV does not cover all flaws, especially custom app bugs lacking CVEs.
- **Advisory/vendor guidance**: inspect affected versions, configs, exploit preconditions, and patches. A CVE in an unused or unreachable dependency carries different risk from a public service calling vulnerable code.
- **Threat intelligence/incident evidence**: active exploitation, leaked credentials, or unauthorized data access can trigger response **faster than normal SLAs**.

**Never stack numbers arbitrarily:** `CVSS 9.8 + EPSS 0.8` does not mean "risk = 10.6". Quantitative matrices require calibration and input checks; this lesson uses transparent tiering with approved override authority.

### 4.3. Comparing Two Findings

| Attribute | Finding A | Finding B |
| --- | --- | --- |
| Source | CodeQL/Code review | ZAP passive |
| Observation | Missing object-level permission check on gradebook API | Missing version-hiding header on public page |
| Exposure | Public API post-login | Public page |
| Impact | Student A reads B's grades (verified on fixture) | Discloses web server product name |
| Scanner severity | High or rule-dependent | Medium/Informational per rule |
| Assessment | Severe data risk; fix early | Low priority unless additional impact exists |

Conclusions must rest on evidence. If Finding B actually reveals a **version hit by an actively exploited CVE in use**, investigate that vulnerable software as a separate finding rather than just hiding the header and calling the CVE handled.

## 5. Designing Priority Tiers: Clear P0–P3 Rationale

An internal design can use tiers:

| Tier | Typical conditions in **sample policy** | Action direction |
| --- | --- | --- |
| **P0 – Urgent** | Active exploitation; production secret leak; flaw risking immediate catastrophic impact | Trigger urgent/incident coordination; contain first, fix and verify on dedicated milestones |
| **P1 – High** | Confirmed high risk on exposed/high-impact asset, no active exploitation proof yet | Assign owner immediately; prioritize fix release with progress checkpoints |
| **P2 – Medium** | Meaningful risk constrained by exploit conditions, narrow scope, or effective controls | Schedule in specific sprint/release, track aging |
| **P3 – Low** | Limited impact, heuristics, or hardening after proper triage | Put on improvement schedule with owner and backlog cap |

Some organizations use `Critical/High/Medium/Low` instead of `P0/P1/P2/P3`, or add `P4/Informational`. What matters is a **published mapping table** from risk assessment to handling milestones, plus an audited priority-override mechanism.

### 5.1. Priority Is More Than Severity

For example, a `High`-severity CodeQL finding inside an unbuilt/undeployed test module may need impact verification before getting P1. Meanwhile, a scanner `Medium` authorization bug affecting real student records, Internet-facing, and easy to reproduce may escalate to P1. Record **rationale, approver, and timestamp** whenever adjusting.

### 5.2. Urgency When Exposed Secrets Are Found

If a scanner spots a live credential in a public repository or runtime response, the first reaction may be **immediate revocation/rotation per incident process**. Do not keep a secret live until a code-fix deadline expires. Removing a secret from a commit **does not revoke an exposed secret**; track containment, rotation, scrubbing from sources/artifacts, anomalous-usage checks, and recurrence prevention.

## 6. Setting Remediation SLAs: Sample Risk-Based Deadlines

### 6.1. Separating Response, Containment, and Full Fix Times

Policies often need multiple clocks:

| Milestone | Meaning | Completion proof |
| --- | --- | --- |
| **Acknowledge/ownership** | Owning team acknowledged and named DRI | Assigned ticket, owner confirmed |
| **Triage deadline** | Must verify impact, scope, and risk level | Evidenced triage decision |
| **Containment deadline** | Must cut exploitability/impact ahead of long-term fix | Verified rules/rotation/feature restrictions |
| **Remediation deadline** | Fix or approved solution deployed across required scope | Artifact/build and deployment evidence |
| **Verification deadline** | Retest, regressions, and confirming flawed path gone | SAST/DAST/API test outputs, reviewer |
| **Exception expiry** | When temporary risk acceptance ends | Expiration date, re-evaluation triggers |

If your organization defines "remediation SLA" as **fixed and verified**, merging a PR is insufficient. If separate deployment and retest milestones exist, surface both and calculate overdue status using the **approved definition**.

### 6.2. Illustrative Deadline Table

| Level | Pickup/triage | Containment (if needed) | Max fix and verify* | Monitoring |
| --- | --- | --- | --- | --- |
| **P0** | Immediate via on-call | Target 4 hours | Target 72 hours, or incident-commander approved plan | Continuous monitoring |
| **P1** | 1 calendar day | Per risk review | 7 calendar days | At least daily progress updates |
| **P2** | 3 calendar days | When added controls needed | 30 calendar days | Weekly tracking |
| **P3** | 5 business days | Usually none separately | 90 calendar days | Track in improvement plan |
| **Informational** | Per triage cycle | Not applicable | Per approved backlog/roadmap | Keep owner intact |

*Numbers **strictly illustrate** an internal policy for learning operations; they are not mandates from OpenAI, OWASP, CVSS, ZAP, or law. Real SLAs must be approved by system owners and risk governance, and may be stricter due to contracts, regulators, or active exploitation.*

For P0, **containment** can mean disabling a risky feature, blocking access paths, rotating secrets, or revoking permissions, provided the control actually holds without creating new risks. Containment **is not necessarily permanent remediation**; retain a root-cause fix and regression due date.

### 6.3. What Every Solid Policy Must Clarify

- Are deadlines measured in **calendar hours/days** or **business hours/days**?
- Which **timezone** and regional holiday calendar apply?
- Does the clock start at **detection**, **verification**, or **risk acceptance**?
- For unverified urgent signals, what response window applies?
- Do weekends, holidays, and after-hours count?
- While waiting on third parties, does the clock keep ticking or may it pause?
- Who can modify deadlines when risk levels shift?
- What marks completion: merge, deploy, clean scan, or retest + sign-off?
- Do temporary exceptions require expiration and senior approval?

Without these written in policy, two teams will compute "on time" differently even from the same day-count table.

## 7. SLA Clocks and Due-Date Rules

### 7.1. Minimum Timestamps

```text
detected_at       = when system first recorded finding
reported_at       = when ticket entered tracking system
triaged_at        = when verification and risk decision finalized
accepted_at       = when owner acknowledged accountability
sla_start_at      = policy-defined SLA clock start
due_at            = computed deadline for risk tier/SLA rule
mitigated_at      = when interim control became active and verified
fixed_at          = when fix deployed across required scope
verified_at       = when retest passed sign-off
closed_at         = when finding closed per process
```

Some cases need `exception_approved_at`, `exception_expires_at`, `reopened_at`, and `last_seen_at`. **Never overwrite `detected_at` when the same finding reappears**; retain audit history to measure backlog age.

### 7.2. Calendar-Day Example with Vietnam Timezone

Suppose an illustrative policy states:

- P1 must be **fixed and verified within 7 calendar days** from finding confirmation.
- `triaged_at = 2026-12-07T09:00:00+07:00`.
- `sla_start_at = triaged_at`; no approved exception.

Then:

```text
SLA duration = 7 * 24 hours
start        = 2026-12-07 09:00 (Asia/Ho_Chi_Minh)
due_at       = 2026-12-14 09:00 (Asia/Ho_Chi_Minh)
```

If deployment and retest are confirmed at **2026-12-14 10:00**, the finding is **1 hour late** under this policy. Merging a PR on `2026-12-13` without deploying still fails closure criteria.

### 7.3. If Using Business Days

Suppose P2 has a **10 business day** target starting Monday morning `2026-12-07`, with a Monday–Friday workweek and **excluding holidays** for illustration. Counting from the **next business day** after intake:

```text
Intake day:      Monday 2026-12-07
Business day 1:  Tuesday 2026-12-08
...
Business day 10: Monday 2026-12-21
```

If an organization counts intake day as day 1, the result differs. Thus define **inclusive/exclusive start**, cutoff hours, and holiday calendars. Dates above are calculation examples; real policies may have specific holidays, timezones, or shift schedules.

### 7.4. Overdue Reporting Formulas

For unclosed findings:

\[
\mathrm{overdueDuration} = \max(0,\mathrm{now}-\mathrm{dueAt})
\]

For closed findings meeting criteria:

\[
\mathrm{remediationTime} = \mathrm{verifiedAt}-\mathrm{slaStartAt}
\]

If valid pauses exist, compute per approved rules while **still storing gross elapsed time** so total asset exposure isn't masked. Switching a ticket to `Waiting for vendor` does not automatically freeze the clock.

### 7.5. Never Reset Deadlines to "Improve Metrics"

Never reset SLA clocks when:

- Transferring owner from backend to platform/SRE.
- Switching tools from Semgrep to CodeQL or ZAP proving the same flaw.
- Splitting a finding into subtasks while the underlying flaw remains.
- Opening a new PR to replace a failed PR.
- Re-detecting the same bug on the next scan.
- Moving a ticket to the next sprint or changing labels.

If severity changes due to **new evidence**, preserve `original_due_at`, `revised_due_at`, rationale, approver, and effective timestamp. Policy should accelerate handling when risk rises—never reclassify without basis to stretch a bug's lifespan.

## 8. Assigning the Right Owner: Who Fixes, Who Is Accountable, Who Verifies?

### 8.1. Roles

| Role | Responsibility | Example |
| --- | --- | --- |
| **Finding triager / AppSec** | Verify, score risk, advise remediation and retesting | AppSec engineer |
| **Directly Responsible Individual (DRI)** | Plan and coordinate daily remediation work | Backend engineer owning the API |
| **Accountable owner** | Final accountability for timely outcome and priority/resource decisions | Engineering manager or service owner |
| **Remediation contributors** | Execute dependent work | SRE, frontend, database, platform |
| **Verifier** | Verify fix and closure evidence | Independent AppSec/QA per policy |
| **Risk acceptance authority** | Approve exceptions, compensating controls, and expiries | Organizationally empowered person/committee |
| **Incident response** | Handle signs of active exploitation | Security operations/on-call |

A ticket may have **multiple contributors yet should have one clear DRI** at a time. The accountable service manager is not necessarily the person editing the code.

### 8.2. Sample RACI

| Activity | AppSec | Technical DRI | Service owner | Risk authority |
| --- | --- | --- | --- | --- |
| Verify finding | **R** | C | I | I |
| Score risk and propose priority | **R** | C | A/C | I |
| Assign DRI/due date | C | R | **A** | I |
| Design and implement fix | C | **R** | **A** | I |
| Verify fix | **R** | C | A | I |
| Approve time-bounded exception | C | C | R | **A** |
| Coordinate P0/incident | R by expertise | R by service | A by org | Per incident policy |

`R` = Responsible, `A` = Accountable, `C` = Consulted, `I` = Informed. This is a **sample RACI**, not imposed identically on every organization; its purpose is avoiding "everyone owns it" becoming "nobody is accountable".

### 8.3. Picking Owners When a Finding Spans Components

Example TLS header flaw at a platform-managed reverse proxy:

- **DRI:** platform engineer fixing config.
- **Accountable owner:** affected service owner committing to timely resolution.
- **AppSec:** verifies policy, retests external response.
- **SRE:** assists rollout, checks instance drift.

Example BOLA in `GET /api/reports/{id}`:

- **DRI:** backend engineer owning Service/Repository.
- **Accountable owner:** service team lead or engineering manager.
- **AppSec:** verifies A/B accounts, exact policy, and post-fix testing.

Never default-assign **every** finding to AppSec just because AppSec discovered it. Those **owning code, config, or deployment capability** must hold practical accountability.

### 8.4. When Owner Is Unknown

An `unassigned` ticket is an operational risk. Good practice:

1. Use the service catalog/repo ownership/on-call map **if available**.
2. Appoint a temporary triager and ownership-resolution deadline.
3. Escalate to service owner/engineering leadership if no DRI emerges.
4. Never pause the SLA clock just because an owner isn't found yet.
5. Log all owner transfers and reasons while keeping timeline/due date intact.

If an asset is abandoned yet still public, notify operational leadership or risk governance to cut exposure; never close a finding simply because ownership is unclear.

## 9. Ticket Template: Sufficient Data for Owners to Act

### 9.1. Required Fields

| Group | Fields | Purpose |
| --- | --- | --- |
| Identity | `finding_id`, `canonical_id`, `source_refs` | Link scanners and duplicates |
| Context | `service`, `asset`, `environment`, `commit` | Target exact fix spot |
| Risk | `classification`, `risk_tier`, `impact`, `reachability` | Explain priority |
| Ownership | `dri`, `accountable_owner`, `verifier` | Name executor and verifier |
| Timeline | `detected_at`, `triaged_at`, `sla_start_at`, `due_at` | Measure age and overdue status |
| Action | `remediation_plan`, `containment`, `dependencies` | Concrete plan |
| Verification | `acceptance_criteria`, `test_refs`, `deployment` | Evidence-based closure |
| Governance | `exception`, `risk_approval`, `history` | Audit edits and exceptions |

### 9.2. System-Agnostic Ticket YAML Example

```yaml
finding_id: "SEC-EXAMPLE-1207"
canonical_id: "SEC-EXAMPLE-1207"
sources:
  - type: "CodeQL"
    rule_id: "example-authorization-review"
    run_id: "codeql-run-042"
  - type: "DAST"
    tool: "ZAP"
    run_id: "zap-run-073"
asset:
  service: "learning-report-api-example"
  environment: "staging"
  repository: "learning-report-api"
  commit: "commit-under-test"
  endpoint: "GET /api/reports/{id}"
finding:
  category: "object-level authorization"
  classification: "confirmed"
  risk_tier: "P1"
  rationale: >-
    Student A can read report belonging to Student B
    in a controlled staging fixture; release exposure
    must be assessed before promotion.
ownership:
  dri: "backend-report-team-assignee"
  accountable_owner: "report-service-owner"
  verifier: "appsec-reviewer"
timeline:
  detected_at: "2026-12-07T08:45:00+07:00"
  triaged_at: "2026-12-07T09:00:00+07:00"
  sla_start_at: "2026-12-07T09:00:00+07:00"
  due_at: "2026-12-14T09:00:00+07:00"
  original_due_at: "2026-12-14T09:00:00+07:00"
remediation:
  plan: "Enforce ownership and tenant constraints in service/repository"
  containment: "Restrict exposure until remediation is verified"
  target_build: "next-approved-release"
acceptance:
  - "Student A cannot read Student B report"
  - "Student A can still read own report"
  - "Correct tenant and role checks run at service layer"
  - "Fix deployed to the affected environment"
  - "Authorized retest and regression tests pass"
status: "in_progress"
exception:
  approved: false
  expires_at: null
evidence:
  request_response: "redacted-evidence-reference"
  real_credentials_in_ticket: false
```

**Entire example is hypothetical.** Never assign `confirmed` or `P1` to a real system without proof. The `due_at` field reflects the illustrative "7 calendar days from `triaged_at`" policy with no overriding legal/emergency incident duties.

### 9.3. Assigned Tasks Must Have Verifiable Outcomes

A ticket saying only "fix security issue" is inadequate. The DRI needs:

- **Safe reproduction inputs:** test user, test object, endpoint, preconditions.
- **Fix path:** which code/config/package, which missing control.
- **Postconditions:** unauthorized user's data never leaks; headers appear properly; scan configs leak no secrets.
- **Non-regression:** authorized users keep working access; latency and business workflows remain stable.
- **Verification site:** commit, build, deployment, and confirmer.

Setting closure criteria before coding avoids arguments like "fixed because PR merged" while production still runs buggy code.

## 10. Deduplicating and Linking Multiple Finding Sources

One flaw can appear from:

- Semgrep matching a Java pattern.
- CodeQL tracing the same data flow.
- ZAP verifying the same API over HTTP.
- Manual tester documenting an authorization scenario.
- A later CI scan flagging the same rule at a shifted line number.

Creating five separate tickets risks **five deadlines and five owners for one root cause**, inflating backlog stats. Yet merging too broadly risks overlooking distinct bugs.

### 10.1. Criteria to Evaluate Merging

| Attribute | Must reconcile |
| --- | --- |
| Asset/service | Same service, environment, deployment path? |
| Root cause | Same buggy function/policy/config? |
| Affected behavior | Same endpoint/operation/data type? |
| Remediation | Does one change eliminate all flawed paths? |
| Verification | Can every observed path be retested under one plan? |
| Timeline | Old finding still open or verified then regressed? |

**Do not merge solely by shared CWE or severity.** Two APIs with BOLA across different services usually need separate owners, fixes, and tests; conversely, a shared library flaw affecting multiple services can share an **initiative** with **individual rollout subtasks**.

### 10.2. Preserving the Original Finding's Deadline

If ZAP re-detects an already-confirmed CodeQL finding, attach ZAP as **evidence increasing confidence/impact** without creating a fresh deadline to "rejuvenate" the backlog. If a closed flaw **reappears in a new release**, link regression/reopened, preserve the old record, and start a new timeline per recurrence policy without deleting prior lifespan history.

### 10.3. Example Contrast: "One Root Cause" vs. "Two Root Causes"

**One root cause:** Controller and Service share a repository method missing an owner filter; CodeQL and ZAP target the exact same endpoint and A/B test. One canonical ticket with two evidence sources works.

**Two root causes:** detail endpoint lacks an owner filter **and** export endpoint runs a separate SQL query lacking a tenant filter. Despite both being BOLA, maintain **two remediation paths and two tests**; link under one epic if within the same service.

## 11. Selecting Treatments Aligned with Deadlines

### 11.1. Three Action Layers

1. **Urgent containment/mitigation:** block dangerous access, revoke secrets, disable features, tighten networks, reduce exposure.
2. **Durable remediation:** fix validation/authorization, swap dependencies, upgrade libraries, fix configs, redesign trust boundaries, or retire risky features.
3. **Verification and recurrence prevention:** positive/negative tests, SAST/DAST retesting, deployment build checks, monitoring, and owner sign-off.

SQL injection example:

```java
// Illustrative anti-pattern: HTTP data enters SQL string directly.
String sql = "SELECT * FROM reports WHERE owner = '" + owner + "'";
```

Durable remediation uses **parameterized queries**, result authorization checks, and regression tests:

```java
// Illustrative value binding instead of SQL string concatenation.
PreparedStatement ps = connection.prepareStatement(
    "SELECT * FROM reports WHERE owner = ?"
);
ps.setString(1, owner);
```

A WAF blocking some probes can cut exposure **temporarily**, yet never replaces fixing the query or verifying all input paths. Never close a finding as `fixed` solely because a WAF was added if policy mandates root-cause fixes.

### 11.2. Deadlines for Dependency Vulnerabilities

SCA/dependency advisories (though outside the module's three core tools) provide important context. When prioritizing:

- Are the exact package, version, and dependency path present in the **runtime artifact**?
- Is a patch or vendor mitigation available?
- Is the vulnerable code reachable by the application?
- Is there known exploitation or matching exploit preconditions?
- Does upgrading introduce breaking changes, and which regressions are needed?

When no patch exists yet, maintain an owner and deadline for **exposure reduction/compensating controls**, time-bounded exceptions, and replacement plans; never mark a finding "false positive" just because patching is hard.

### 11.3. When Remediation Depends on Multiple Teams

Example: headers are added by a CDN, requiring platform config edits and backend testing:

- One **DRI** coordinates overall progress.
- Split tasks: CDN config, edge test, rollout, regression verification.
- Record dependency owners, interim milestones, and delay risks.
- Escalate early when milestones slip rather than waiting until past due date.

Cross-team dependencies belong in **planning**, not as an automatic SLA reset excuse.

## 12. Exceptions, Risk Acceptance, and Compensating Controls

### 12.1. When Is an Exception Needed?

A confirmed flaw may be unfixable by standard deadlines because a vendor hasn't shipped a patch, architectural rework is needed, or an emergency release poses greater risk than temporarily accepting residual risk. Organizations may evaluate a **time-bounded exception/risk acceptance** if within authority and policy.

**An exception is not a false positive.** The flaw remains real and risk persists; it is strictly a governance decision on handling and re-review dates.

### 12.2. What an Exception Request Needs

| Field | Example content |
| --- | --- |
| Finding/asset | ID, service, environment, owner |
| Impact | Data or features potentially affected |
| Reason for missing deadline | Vendor dependency, migration, outage risk |
| Compensating controls | Reduced exposure, feature restrictions, logging/monitoring, authz |
| Control evidence | Tests or configs proving controls are active |
| Residual risk | Remaining risk post-mitigation |
| Approver | Empowered risk authority, never solely DRI self-signing |
| Expiry | Specific expiration date/time and revocation triggers |
| Durable plan | Patch milestones, testing, rollout, and retest |
| Re-evaluation | When threat intel shifts, exploits emerge, or controls fail |

**Never auto-pause the clock** on submitting an exception request. Change SLA/decision state only after **authorized approval** per process; preserve `original_due_at` and edit history.

### 12.3. Exceptions Must Never Hide Incidents

If credentials are actively abused, personal data leaked, or a flaw is being exploited, follow **incident response** procedures regardless of any existing backlog exception. Prior risk-acceptance decisions must be re-evaluated whenever the threat landscape shifts.

### 12.4. Compensating Controls Can Fail

For instance, "API reachable only via VPN" fails if another endpoint exposes it through a new gateway, or another tenant shares the service with an entry path. "WAF blocks exploits" requires proving rules enforce on the **actual request path** without breaking features. Attach testing/monitoring to compensating controls and mandate retests upon new config deployments.

## 13. Escalation When Overdue Risk Looms

An SLA without escalation quickly becomes decorative. Sample workflow:

| Timing/signal | Sample action |
| --- | --- |
| **On creating confirmed P0/P1** | Notify DRI and service owner, confirm deadline, containment, and verifier |
| **At triage milestone** | If info remains missing, escalate to decision authority; never quietly shelve |
| **Before deadline per policy threshold** | Update progress, blockers, deploy date, retest plan |
| **Past due** | Notify accountable owner and risk governance, document cause/impact |
| **Extended overdue or rising risk** | Consider cutting exposure, incident process, or approved exception |
| **Fix fails retest** | Reopen/keep incomplete; never treat a new PR as done |

P0 typically requires immediate on-call/incident coordination rather than weekly reminder cycles. P3 can use sprint reviews while **still retaining accountable owners and backlog age visibility**.

### 13.1. Ready-to-Use Status Update

A concise update should include:

```text
Finding: SEC-EXAMPLE-1207
Risk: P1 (confirmed BOLA, student report API)
DRI: backend-report-team-assignee
Accountable: report-service-owner
Due: 2026-12-14 09:00 +07:00
Current: remediation in review
Containment: temporary restriction verified in staging
Blocker: awaiting security regression test
Next milestone: deploy approved build + A/B retest
Risk of missing due: elevated
Decision requested: approve additional rollout resources
```

Never place tokens or requests containing personal data inside status updates. Link to authorized evidence instead of pasting raw scanner output.

## 14. CI/CD: Turning Deadlines into Grounded Quality Gates

### 14.1. Separating New Findings, Existing Debt, and Fixed Findings

| Case | Applicable CI/CD policy | What to preserve |
| --- | --- | --- |
| PR introduces confirmed P0/P1 finding | Block merge or require grounded security sign-off | Finding link, false-positive flow, and owner |
| Pre-existing P1, not yet overdue | Fix plan, deadline tracking; avoid blindly blocking unrelated commits | Baseline and drift tracking |
| Overdue P1 | Escalate and gate per release policy | Audit cause/exceptions |
| New P2/P3 | Open ticket and deadline per policy; consider blocking by impact | DRI, accepted risk, scheduled fix |
| Scanner/runner failed | Report `scan_incomplete/tool_error` | Never turn "0 alerts" into PASS |
| Suspected finding | Separate triage deadline; do not auto-conclude true positive | Triager, missing data required |
| Proven false-positive finding | Scoped suppression with reason and review deadline | Never globally disable rules unconditionally |
| Fixed in PR, not yet deployed | `fixed_in_code`, not yet `verified_closed` | Deployment target and retest plan |

Policy gates can vary by branch, service criticality, environment, and risk tier. Avoid letting noisy pattern rules spawn constant blocking errors; separate **review signals** from **confirmed security risks**.

### 14.2. Integrating Deadlines Without Distorting Reality

A sample pipeline flow:

```mermaid
flowchart TD
    A["PR / scheduled scan"] --> B["Semgrep / CodeQL / ZAP"]
    B --> C{"Scanner ran validly?"}
    C -->|"No"| D["Scan incomplete<br/>retry/escalate"]
    C -->|"Yes"| E["Normalize + fingerprint + correlate"]
    E --> F["Triage confidence + asset risk"]
    F --> G["Owner + priority + deadline"]
    G --> H{"Policy gate?"}
    H -->|"Confirmed blocker"| I["Fail gate / require approved exception"]
    H -->|"Non-blocking tracked"| J["Ticket + SLA monitoring"]
    H -->|"Evidenced FP"| K["Scoped suppression + review"]
    I --> L["Fix + deploy + retest"]
    J --> L
    L --> M["Verified closure + metrics"]
```

**Never auto-triage all DAST findings as confirmed.** A ZAP rule might flag a missing header on a 302 login redirect rather than the protected page; inspect coverage, route, browser behavior, and impact. Conversely, if tests prove student A reads B's reports without authorization, never drop priority just for lacking a CVSS score.

### 14.3. Separating "Scanner Succeeded" from "Application Is Safe"

```text
execution_status       = completed | partial | canceled | tool_error
coverage_status        = sufficient | incomplete | blocked | unknown
finding_status         = confirmed | suspected | false_positive | ...
risk_tier              = P0 | P1 | P2 | P3 | informational
ownership_status       = assigned | unassigned | escalated
remediation_status     = open | in_progress | mitigated | fixed_in_code | ...
sla_status             = on_track | due_soon | overdue | approved_exception
security_gate_decision = pass_in_scope | fail | not_evaluated | exception
```

A `completed` run can discover P0 flaws; a `tool_error` run can emit an empty report. **Never use a single scanner wrapper exit code as the sole measure for all fields above**, since exit codes may reflect threshold warnings rather than tool errors alone.

### 14.4. Deadlines Never Lower Proper Fix Standards

When a P1 deadline approaches, never let an empty-rationale suppression turn the pipeline green and auto-close the finding. Only allowed options:

- Fix with tests and deploy.
- Apply evidenced containment while maintaining the permanent remediation deadline.
- Request an exception within policy scope and authority if allowed.
- Re-triage with audited new evidence.

"Lowering severity to avoid overdue" and "disabling rules to shrink backlog" are not security remediation measures.

## 15. Definition of Done: Fix, Deploy, Verify, and Close

### 15.1. Distinct Milestones

| Status | Meaning | Insufficient to close if... |
| --- | --- | --- |
| `in_progress` | Analyzing/fixing | No changes or tests yet |
| `fixed_in_code` | Code/config updated, PR merged | Target deployment still runs buggy build |
| `deployed` | Fix rolled out | Exact build/route/role not yet verified |
| `mitigated` | Exposure-reducing control active | Root cause remains and policy mandates permanent fix |
| `verified` | Retest + regressions meet acceptance criteria | May still need sign-off/audit per process |
| `closed` | Completed per policy | Must store version/time/evidence |
| `risk_accepted` | Time-bounded risk acceptance | Does not equal fixed or FP |

### 15.2. Closure Criteria Examples by Bug Class

**BOLA/IDOR:**

- Under account A, B's resource **is denied**.
- Under account B, B's resource **remains accessible**.
- No unauthorized side effects in DB/events/caches.
- Related detail, list, export, and bulk endpoints checked appropriately.
- Fix deployed and verified on affected environments.

**SQL injection:**

- Untrusted inputs bound with proper types/parameters at all needed points.
- CodeQL/Semgrep or manual review shows dangerous code paths fixed.
- API/integration tests verify valid features and confirm special inputs cannot alter query meaning against policy.
- No SQL errors leaked in responses.

**Debug/stack trace exposure:**

- Public responses contain no stack traces, class names, paths, or secrets.
- Errors still return proper HTTP status and request IDs.
- Sensitive actuator/management endpoints restricted by network/authz.
- Retested through proxy/edge on the released build.

**Dependency CVE:**

- Runtime artifact uses an unaffected version or appropriate vendor mitigation.
- SBOM/dependency graph and tests confirm the change took effect.
- Never conclude solely from editing a version in one file without rebuilding/deploying.

### 15.3. Cannot Verify Immediately Because DAST Missed the Route?

If authenticated scanning failed, never mark `verified` just because SAST stopped alerting. You may use **approved substitute evidence** like integration tests against the exact build while documenting limits and runtime retest plans. Never turn scan-incomplete into false positive.

## 16. Metrics for Tracking SLAs and Backlogs

### 16.1. Meaningful Metrics

| Metric | Interpretation | Misuse warning |
| --- | --- | --- |
| **Open findings** | Unclosed canonical findings | Duplicates inflate numbers |
| **Overdue open findings** | Open findings where `now > due_at` | Do not count missing due dates as "on time" |
| **On-time closure rate** | Ratio of eligible findings verified/closed before due | Counting closed tickets only causes survivorship bias |
| **Median/P90 remediation time** | Elapsed time from SLA start to verified | Do not mix P0 and P3 into one misleading number |
| **Aging by risk tier** | Backlog age across P0–P3 | Include still-open items |
| **Unassigned backlog** | Findings lacking DRI/accountable owner | Governance risk requiring priority |
| **Exception exposure** | Count/age/risk value of active exceptions | Never count exceptions as fixed |
| **Reopen/recurrence rate** | Issues returning post-closure | Separate regressions from scan duplicates |
| **Coverage and scan health** | Services/routes adequately scanned and tools healthy | `0 findings` may mean scanner never ran |

### 16.2. Illustrative Formulas

At reporting time `t`:

\[
\operatorname{overdueOpen}(t)
= \left|\{f \mid f \text{ is still open and } t > dueAt(f)\}\right|
\]

If a cohort consists of findings **whose due date fell on or before** `t`, measure:

\[
\operatorname{onTimeRate}(t)
= \frac{\#\{\text{findings in cohort verified on time}\}}
{\#\{\text{findings in cohort that have fallen due}\}}
\]

This differs from "on-time rate among closed tickets". Measuring over the fallen-due cohort **avoids hiding overdue findings still open**. Define handling clearly for exceptions, decommissioned assets, duplicates, risk acceptances, and deployed-yet-unverified fixes.

### 16.3. Rate Calculation Example

Suppose a period has 10 findings in the fallen-due cohort:

- 6 verified before or on deadline.
- 2 verified after deadline.
- 2 still open and overdue.

Then:

```text
Cohort on-time rate = 6 / 10 = 60%
Overdue open        = 2
Late closed         = 2
```

Computing `6/8` on closed tickets yields 75% and **hides the two open overdue tickets**. Always define denominators before putting numbers on dashboards.

### 16.4. Metrics Must Not Incentivize Bad Behavior

- Teams running better scanners surface more findings; raw totals do not mean worse security.
- Closing tickets via mistaken FPs or blanket suppressions polishes charts without cutting exposure.
- Resetting `detected_at` on owner swaps artificially lowers MTTR.
- Counting only CVEs while ignoring business logic leaves blind spots.
- Measuring fixed counts without tracking **newly introduced** bugs masks creation velocity.

Evaluating alongside **risk tiers, coverage, retest effectiveness, and business impact** gives true insight.

## 17. Case Study: Same Day, Three Findings Needing Three Deadlines

Suppose on **2026-12-07**, a DevSecOps team evaluates a learning service in staging slated for production release.

### 17.1. Finding A – Confirmed BOLA

- **Source:** ZAP/API tests using accounts A and B.
- **Evidence:** A reads grade records belonging to B in fixtures against policy.
- **Environment:** staging; matching API route slated to be public after release.
- **Risk:** student data; exposure must be checked prior to release.
- **Assessment:** rate `P1` per sample policy; escalate/follow incident flow if active production exploitation exists.
- **DRI:** backend owner of the reporting API.
- **Action:** enforce owner/tenant checks in Service/Repository; positive/negative regression tests.
- **Due:** with `triaged_at=2026-12-07 09:00 +07:00` and P1 7 calendar days, `2026-12-14 09:00 +07:00`.
- **Gate:** block promoting the buggy feature to release per policy, even before the backlog clock expires.

**Lesson:** a remediation deadline is not permission to ship a known bug until that date. Release gates can be stricter than backlog SLAs.

### 17.2. Finding B – Unverified SQL Injection Alert

- **Source:** Semgrep pattern flags SQL string concatenated from a variable.
- **Status:** CodeQL query has not proven reachability and no DAST request hit this flow.
- **Classification:** `suspected / needs investigation`, not default true positive.
- **Triage owner:** backend engineer and AppSec with a **short triage milestone**, especially if publicly routed.
- **Escalation triggers:** proof that untrusted input reaches an executed SQL string without parameter binding, plus impact.
- **Hypothetical triage outcomes:** code lives only in undeployed test fixtures or binds parameters in a helper; may be `not_applicable`/FP **with evidence**.

**Lesson:** separate verification milestones prevent delaying real dangers while avoiding punishing teams with confirmed-bug SLAs for unverified tool guesses.

### 17.3. Finding C – Version Fingerprinting via Header

- **Source:** ZAP passive flags `Server: example-server/1.2.3` on a public page.
- **Evidence:** final response header matches scanner output.
- **Known impact:** discloses technology/version; no evidence yet of matching exploitable CVEs.
- **Assessment:** `P3` or informational per sample policy; check patch management separately.
- **DRI:** platform team owning the reverse proxy.
- **Plan:** trim banner where appropriate, verify edge responses, maintain patch hygiene.
- **Due:** follows approved P3 90-calendar-day hardening cycle.

**Lesson:** do not equate fingerprinting with code-execution bugs, yet also do not skip verifying whether underlying software is patched.

### 17.4. Decision Summary Table

| Finding | Confidence | Sample risk | DRI | Next action |
| --- | --- | --- | --- | --- |
| A – BOLA | Confirmed | P1, higher if production impact | Backend API | Block release per policy, fix authz, retest |
| B – SQL string concat | Suspected | Urgent triage by exposure, undecided | Backend + AppSec | Verify source->sink and runtime reachability |
| C – Server version banner | Confirmed observation | P3/Info given low impact | Platform | Hardening + verify patch status |

All priority tiers in this case study are **hypothetical for teaching**, not evaluations of any real system.

## 18. Practice Exercises with Answers

### Exercise 1 – Calculating Deadlines and Overdue Status

Sample policy sets `P2 = 30 calendar days` from `triaged_at`. Finding triaged at **2026-12-07 15:00 +07:00**. When is it due? If verified at **2027-01-07 15:00 +07:00**, is it on time?

**Answer:** due **2027-01-06 15:00 +07:00** because December has 31 days (`30 * 24` hours from Dec 7 lands on Jan 6). Verified `2027-01-07 15:00` is **1 day late**. Business-day policies require a work calendar and distinct counting rules.

### Exercise 2 – Does Owner Change Reset Deadlines?

Backend accepts a P1 finding, then discovers the bug is in the gateway and transfers it to Platform. Two days remain on the original deadline.

**Answer:** Never auto-reset deadlines. Log transfer history, new DRI, accountable owner, and realistic timeline; if unachievable on time, escalate and process exceptions/containment per workflow while preserving the original due date.

### Exercise 3 – PR Merged Yet ZAP Still Reproduces

Dev merges a patch and closes the ticket `fixed`. Staging ZAP still lets user A read B's resource.

**Answer:** Closure criteria failed. Verify whether the deployed build holds the commit, check other APIs sharing the policy, caches/tenants/fixtures, and retest setup. Keep/reopen the finding with audit history; never open a fresh ID to reset SLAs.

### Exercise 4 – Scanner High Yet Route Unreached

CodeQL reports High in Java, while ZAP gets only `302` to login. Can it drop to P3 because "DAST didn't find it"?

**Answer:** No. ZAP suffered a **coverage/authentication gap**. Inspect source->sink, exact build, route/role, and execution conditions. While unclear, assign a triager with an appropriate deadline; high potential risk may demand cautious containment.

### Exercise 5 – Vendor Has No Patch Yet

A CVE applies to a runtime dependency with concerning exploit preconditions, and the vendor has released no patch. The DRI wants to close as `false_positive`.

**Answer:** Never mark FP simply because fixing is hard. Evaluate exposure limits, feature disablement, network isolation, or vendor mitigations; document upgrade plans and request a **time-bounded exception** if policy permits. Monitor threat intel and reassess regularly.

### Exercise 6 – Picking the Right Denominator

Twelve findings have fallen due: 7 verified on time, 3 verified late, 2 still open and overdue. What is the on-time rate?

**Answer:** `7 / 12 ≈ 58.3%` over the fallen-due cohort. Never use `7 / 10 = 70%` because the two open overdue findings still belong to the cohort.

### Exercise 7 – Two Scanners, One Finding

Semgrep and CodeQL flag the same injection path; ZAP confirms that exact endpoint. Open three tickets?

**Answer:** If sharing root cause and remediation, create/maintain **one canonical finding** with three evidence sources, one deadline, and one DRI. If ZAP points to another endpoint with an independent root cause, open a separate ticket or subtask with its own owner/acceptance criteria.

### Exercise 8 – Is Containment Done?

SRE temporarily blocks an endpoint from the Internet, yet the buggy code stays reachable internally and the patch is undeployed.

**Answer:** Mark `mitigated` with proof testing the blocked external path and remaining residual risk; **not yet `verified_fixed`** if policy requires root-cause elimination. Keep remediation due dates active and monitor containment effectiveness.

## 19. Common Operational Pitfalls

| Anti-pattern | Consequence | Replace with |
| --- | --- | --- |
| "Scanner Critical = P0" without context | Wasted effort or wrong priorities | Evidenced risk review with overrides |
| Assigning long deadlines before verifying | Risks missing actively exploited bugs | Short triage milestone + cautious response |
| Tickets without a DRI | Nobody drives the fix | One DRI and one accountable owner |
| Deadline = "next sprint" | Overdue cannot be measured | Exact timestamp, timezone, and calendar rules |
| Resetting SLA on owner transfer/rescan | Fake pretty metrics, lingering risk | Preserve original due date and audit history |
| PR merge = closed | Production may stay vulnerable | Deploy + retest + sign-off |
| Marking FP to shrink backlog | Real bugs lost from tracking | Evidence, reviewer, and scoped suppression |
| Suppressing whole Semgrep/CodeQL rules | Misses future bugs | Narrow suppression, rationale, review deadline |
| Closing "fixed" once WAF is added | Root cause stays dangerous | Track mitigation and remediation separately |
| SLAs lacking time-bounded exceptions | Permanent risk acceptances | Authority, expiry, and re-evaluation |
| Measuring closed tickets only | Hides open overdue bugs | Fallen-due cohorts + backlog aging |
| ZAP "0 alerts" when auth failed | False assurance | Execution/coverage gates ahead of security gates |
| Placing real data in evidence | Widens data exposure | Test fixtures, masking, artifact ACLs |

## 20. Practical Checklist Before Approving Remediation SLAs

- [ ] Finding bound to exact service, asset, commit/build, environment, and tool source.
- [ ] Reviewed Semgrep/CodeQL/ZAP coverage; never treated incomplete scans as bug-free.
- [ ] Evidenced classification of `confirmed / suspected / false_positive / not_applicable / coverage_gap`.
- [ ] Risk assessed via exposure, exploitability, impact, asset criticality, and active controls.
- [ ] Checked CVSS/EPSS/KEV/advisories where relevant without equating them to SLAs.
- [ ] Assigned organizational policy priority tier with recorded overrides and approvers.
- [ ] Assigned specific **DRI**, accountable owner, and verifier; no lingering `unassigned`.
- [ ] SLA defines **start trigger, calendar/business days, timezone, cutoffs, and end criteria**.
- [ ] Suspected findings carry triage milestones; P0/incidents trigger immediate action.
- [ ] Separate containment tracked when risk must drop before durable remediation ships.
- [ ] Due dates stored as timestamps, not vague text like "ASAP" or "next sprint".
- [ ] Original deadlines and audit history preserved across owner/tier edits.
- [ ] Duplicate findings linked via canonical IDs; independent root causes never arbitrarily merged.
- [ ] Remediation plan details root cause, fix approach, dependencies, milestones, and rollback.
- [ ] Exceptions include authorized approval, compensating controls, residual risk, and expiry date.
- [ ] Pre- and post-deadline escalations defined; blockers surfaced early before breaching.
- [ ] CI/CD separates security findings, scan/tool errors, incomplete coverage, and FP suppressions.
- [ ] Never close `fixed` solely on PR merge; verify deployed artifacts and acceptance-criteria retests.
- [ ] Post-fix tests cover positive/valid flows and negative/malicious inputs, asserting postconditions.
- [ ] Dashboards show open overdue counts, backlog age, cohort on-time rates, recurrences, and exceptions.
- [ ] All shared tickets/reports scrubbed of tokens, secrets, cookies, and personal data.
- [ ] Product owners, service owners, and AppSec understand SLAs are not licenses to ship known bugs before deadline.

**Key takeaway:** Security prioritization does not end at sticking `Critical/High/Medium/Low` labels on alerts. A finding is manageable only when **verified within proper scope, scored contextually, assigned to someone genuinely able to fix it, given transparent deadlines, and closed with deployment/verification proof**. SAST reveals code paths, DAST verifies real behavior, and ownership–SLA–CI/CD governance ensures findings never turn into an endless, unowned backlog.
