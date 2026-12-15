# Ignoring Residual Risk: An Anti-Pattern in Security Assurance

## 1. Nature of the Anti-Pattern

Security Assurance is the process of building and examining **evidence** that a system meets security objectives—spanning requirements, threat modeling, risk assessment, security control design, testing, auditing, and remediation. A passing test result or completed fix action is only part of the evidence. The organization must also determine **which risk scenarios remain possible after treatment measures are applied**.

**Residual risk** is the portion of risk that remains after accounting for security controls and risk treatments currently in effect. This risk may be low enough to be accepted on a reasoned basis, or still exceed acceptable thresholds and require further treatment.

The **“Ignoring Residual Risk”** anti-pattern occurs when a team applies a security measure, marks an item remediated, or approves a release, yet **fails to assess, disclose, assign ownership for, or monitor the risk that still remains**. It can appear during design, release, operations, finding handling, or auditing.

Example: a public API has an authorization flaw. Operations deploys a WAF rule blocking the observed exploit request pattern and marks the finding “fixed.” The WAF may reduce exploitability for the known pattern, yet the authorization defect in source code persists; request variants, internal access, or accidental rule disablement can re-expose the risk. If the finding closes without residual risk assessment and a root-cause fix plan, assurance records create **a sense of safety unsupported by evidence**.

The right question during review is: **“After the measure just deployed, which threat scenarios remain feasible, what is their impact, who is accountable, and what evidence supports the conclusion?”**

### 1.1. Why Is This Anti-Pattern Dangerous?

- **Obscured risk:** dashboards read “resolved,” yet weaknesses or attack paths remain present.
- **Misguided decisions:** release approvers or service owners do not know the actual risk still borne.
- **Incomplete remediation:** temporary workarounds harden into permanent states without accountability.
- **Overestimated compensating controls:** one defensive layer is treated as proof every exploit path is eliminated.
- **Unsubstantiated audits:** inability to reconstruct assumptions, test results, exceptions, and risk acceptance decisions at closure time.
- **Accumulating drift:** runtime, config, access, or threat-landscape changes degrade control effectiveness over time while nobody reassesses.

## 2. Distinguishing Risk States and Treatment Outcomes

| Concept | Question | Key Items to Record |
| --- | --- | --- |
| **Inherent risk** | How dangerous is the scenario before counting the controls under assessment? | Asset context, threat, likelihood, impact, and model assumptions |
| **Current risk** | Given controls currently operating, what is the risk level? | Actual control state and effectiveness evidence |
| **Residual risk** | After completed or proposed treatments, what risk remains? | Must distinguish **projected estimate** from **verified** |
| **Target risk** | How far does the organization want to reduce risk? | Thresholds/rules approved by the risk owner |
| **Accepted risk** | Which portion of risk has an authorized party agreed to bear, in what scope and timeframe? | Decision, conditions, review date, and accountable owner |
| **Risk exception** | Which deviation is conditionally permitted? | Scope, rationale, expiry, compensating controls, exit plan |
| **Unknown/unassessed risk** | Is there enough data to estimate yet? | Evidence gaps and verification plan |

Each organization may define specific statuses under its risk management policy. Regardless of terminology, preserve the distinction between **deployed measures**, **measures proven effective**, **assessed residual risk**, and **governance decisions**.

### 2.1. Misconceptions to Avoid

**“Control enabled” does not mean “risk eliminated.”** Enabling MFA reduces many account-takeover scenarios, yet does not automatically resolve overly broad permissions, session theft, or non-MFA paths.

**“Clean vulnerability scanner” does not mean “zero risk.”** Scanners depend on scope, signatures, configuration, and timing. Design risks, operational flaws, unscanned assets, and emerging threats can still exist.

**“No exploitation observed” does not mean “unexploitable.”** Missing logs, insufficient monitoring, or short observation windows make negative proof weak.

**“Risk acceptance exists” does not mean “remediated.”** Risk acceptance is a governance decision, typically scoped and time-bound; it does not alter the technical state of a weakness.

**“Implementation ticket closed” does not mean “finding closed.”** Completing technical tasks, verifying effectiveness, updating the risk register, and approving closure can be distinct steps.

## 3. Signs of This Anti-Pattern

| Sign in Team or System | What Is Commonly Overlooked | How to Check |
| --- | --- | --- |
| Tickets closed immediately on code merge | Whether the fix reached the target environment and closed all exploit paths | Release/deployment digest, retesting in target environment |
| WAF or firewall enabled and labeled “risk eliminated” | Bypasses, alternate paths, rule state, and failure modes | Variant testing, path architecture, control health |
| Adding monitoring and declaring the issue solved | Monitoring only detects; blocking or response depends on process | Alert rules, drill results, actual response |
| Closing a finding via one compensating control | Whether the control has sufficient scope, reliability, and operational owner | Threat-control-evidence mapping, failure testing |
| Reports showing only “Open/Closed” | Accepted risks, pending verification, temporary mitigations, overdue items | Compare technical state against risk treatment register |
| Risk rating lowered without rationale | Which evidence reduced likelihood/impact | Review model, assumptions, and per-control basis |
| Exceptions lacking expiration dates | Indefinite exposure extension | Check risk owner, scope, expiry, review triggers |
| Overdue remediation still labeled “compliant” | Residual risk remains ungoverned | Cross-check SLAs, exceptions, and control evidence |
| Same finding recurs after a release | Treated symptom rather than root cause | Root-cause analysis, regression, and drift |
| Audit “pass” not tied to assets/timestamps | Evidence no longer reflects live reality | Asset ID, scope, snapshot, timestamp, control version |

These signs are **signals to investigate**, not automatic proof a team acted improperly. Establish policy scope, acceptance criteria, and actual evidence before judging.

## 4. Causes Leading to Ignoring Residual Risk

### 4.1. Misaligned Measurement Incentives

If performance is judged by closed ticket counts, mean time to close, or gate pass rates, teams may prioritize changing ticket statuses over reducing real risk. Temporary rules or exception approvals get confused with “fixed,” making completion metrics look better.

The remedy is separating metrics for **implementation**, **verification**, **risk acceptance**, and **open residual risk**; never erase lineage when statuses change.

### 4.2. Checklist Mentality

Teams check off steps: pentest done, SAST ran, WAF enabled, approval form filled. Yet a checklist is strong only when backed by **test criteria, scope, evidence quality, and linkage to risk scenarios**.

For example, “penetration test passed” on an API does not reveal whether testing covered admin routes, tenant isolation, production parity, or subsequent changes.

### 4.3. Unclear Separation of Duties

Developers fix code; service owners run operations; risk owners hold authority to evaluate and accept risk. Without defining who decides residual risk, someone can inadvertently “close the risk” simply upon finishing their technical subtask.

### 4.4. Lack of Scenario-Based Risk Representation

A single number like “CVSS 8.1” helps characterize vulnerability traits, yet is not a full service risk assessment. Threat scenarios must bind **assets, attack surfaces, exploit conditions, affected parties, active controls, and business consequences**.

### 4.5. Assuming Controls Always Work

WAFs, SIEMs, MFA, DLP, backups, network segmentation, or IAM policies can fail, lose coverage, or drift. Assessing risk based on a control requires examining **failure likelihood, health monitoring, detection latency, and recoverability**.

## 5. Scenario-Based Method for Determining Residual Risk

Never compute residual risk with a naive formula like “initial risk score minus control count.” A control matters only if it has a mechanism reducing likelihood or impact for the **exact scenario** and is proven operating within the claimed scope.

Practical process:

1. **Write the scenario:** threat actor, target, asset, entry point, conditions, action, and consequence.
2. **Choose assessment method:** qualitative (Low/Medium/High/Critical) or quantitative approved by policy; publish assumptions, criteria, and scope.
3. **Assess pre-treatment:** identify threat level and existing controls without double-counting the benefit of a single control.
4. **List treatment changes:** patching, privilege restriction, network segmentation, exposure reduction, monitoring, backups, or alternatives.
5. **Evaluate effectiveness:** test results, deployment status, coverage, check frequency, failure modes, bypasses, and observation timestamps.
6. **Identify remaining risk paths:** uneliminated exploit conditions, out-of-scope cases, third-party dependencies, remaining impact.
7. **Compare against risk appetite/threshold:** if above threshold, require further treatment or authorized decision; if within threshold, still record outcome and review schedule.
8. **Assign accountability and revisit:** update risk register, evidence sources, decision status, triggers, and due dates.

### 5.1. Illustrative Qualitative Analysis Table

The table below uses qualitative terms to **explain reasoning**, not impose universal thresholds across organizations:

| Scenario | Pre-Measure | New Measure | Residual Risk to Examine |
| --- | --- | --- | --- |
| Cross-tenant data access from authorization flaw | High due to public endpoint and sensitive data | WAF rule blocking known request | Bypass variants/other endpoints, rule disablement risk; must still fix app authorization |
| Account takeover via leaked password | High without MFA | Enable MFA for user group | Technical accounts, recovery flows, session hijack, incomplete coverage |
| Loss of security logs on cluster | High for detection and investigation | Install extra log agent | Agent disconnect, source loss, queue backlog, retention, tamper/deletion capability |
| Data loss from ransomware | High when backups unverified | Schedule daily backups | Backups may be deleted, restore unrehearsed, RPO/RTO unmet |

Note: **detection measures can cut detection time and impact if response workflows work**, yet do not necessarily lower attack likelihood. Interpret benefits according to each control's true function.

### 5.2. Quantitative Assessment and Limits

Organizations may use likelihood × impact models or expected-loss analysis, provided inputs are clear and consistent. State independence assumptions, event frequencies, loss distributions, control effectiveness, and uncertainty. Ordinal ratings like Low/Medium/High are not arithmetic values to subtract arbitrarily.

When data is scarce, use estimation ranges, best/worst-case scenarios, or low confidence levels while requesting additional evidence. Statuses **UNKNOWN** or **NOT_ASSESSED** must be shown openly rather than defaulting to “low risk.”

## 6. What Evidence Suffices to Conclude Risk Has Decreased?

An assurance case can follow the **Claim – Argument – Evidence** structure:

- **Claim:** risk from scenario X has decreased to a defined level within scope Y at time Z.
- **Argument:** how control C reduces attack paths/likelihood/impact, along with conditions, assumptions, and limits.
- **Evidence:** live configurations, scoped test results, scoped scans, operational data, logs, approvals, and change history.

| Overbroad Claim | Available Evidence | Defensible Claim |
| --- | --- | --- |
| “Authorization can no longer be bypassed” | WAF blocks one request pattern | “Exploit pattern A is blocked via gateway B; underlying logic flaw and variants still require assessment” |
| “Entire system has MFA” | MFA screenshot in admin console | “User group U using login flow L verified with MFA; service accounts and break-glass evaluated separately” |
| “All data is encrypted” | Default storage encryption enabled | “Data at rest in bucket X has passing encryption config and checks; data in transit/backups/key policies need extra evidence” |
| “System has no Critical flaws” | One passing container scan | “Artifact digest D scanned by tool T at time Z with database V; out-of-scope risk sources logged separately” |
| “Service recovery always guaranteed” | Backup job returned success | “Backup of dataset S completed; ability to recover to target RTO/RPO requires restore drill results” |

### 6.1. Evidence Quality Criteria

A credible evidence bundle needs **exact subject, version, environment, timestamp, sufficient scope, reliable source, and reproducibility**.

For example, a patch merged in Git does not prove production updated; deployment artifact/digest and retesting in the target environment are required. Likewise, passing in staging cannot prove production is fixed when configs or dependencies differ.

Missing evidence must be flagged `EVIDENCE_GAP` with an owner and due date. Never conclude “resolved” when evidence covers only part of the scenario.

## 7. Compensating Controls and the Risk of False Security

A **compensating control** is an alternative or supplementary measure used to reduce risk when the standard required control cannot yet be deployed. Before relying on one for governance, verify:

1. **Right threat:** which scenario step does the control block/detect/mitigate?
2. **Right scope:** does it apply to every asset, endpoint, user, and environment, or only a subset?
3. **Right enforcement point:** can the control be bypassed via internal paths, backdoors, secondary APIs, or unproxied routes?
4. **Right effectiveness:** has it been tested in the proper environment, with health/heartbeats and failure alerts?
5. **Right lifecycle:** who operates it, what is incident priority, review expiry, drift signals, and replacement plan?
6. **Right approval authority:** has the risk owner approved the residual risk level and exception scope?

For example, a legacy environment cannot yet upgrade TLS. Placing a reverse proxy supporting modern TLS reduces client-to-proxy exposure, yet the **proxy → backend link** may still use weak ciphers. Explicitly document network segmentation, internal eavesdropping risk, proxy/backend authentication, monitoring, and the sunset deadline for weak settings.

### 7.1. Failure Modes Must Be Part of the Assessment

An automated control may **fail-open** or **fail-closed** on error. A fail-open WAF keeps traffic flowing yet reopens attack paths; fail-closed protects ingress yet can trigger business outages. Architectural decisions must balance impact per policy and verify behavior when controls disconnect.

For detective controls, verify whether alerts are received, triaged, and handled fast enough to reduce impact. A log line or SIEM rule alone does not prove an effective response workflow.

## 8. Governing Residual Risk: Owners, Decisions, Exceptions, and Review Deadlines

### 8.1. Separation of Roles

| Role | Responsibility | Required Evidence |
| --- | --- | --- |
| **Finding owner** | Maintain finding record, scope, and verification status | Ticket, test results, and risk link |
| **Remediation owner** | Plan and execute technical changes | Change, deployment, tests, ETA, blockers |
| **Control owner** | Operate, measure effectiveness, and handle control incidents | Health, coverage, configuration, and alerts |
| **Service/asset owner** | Confirm business impact, systems, and dependencies | Asset inventory, business impact |
| **Risk owner** | Accountable for residual risk level and decisions within authority | Risk register, approvals/reviews |
| **Security Assurance/GRC** | Review methodology, evidence, residual risk level, and governance conditions | Independent review, QA/evidence gaps |
| **Authority matrix approver** | Approve, deny, require extra treatment, or revoke decisions | Decision ID, timestamp, scope, conditions |

One person may hold multiple roles depending on company size, yet conflicts of interest must be controlled. The engineer deploying a patch must not unilaterally declare residual risk accepted on behalf of authorized leadership.

### 8.2. Risk Treatment Options

Depending on methodology and authority, an organization may:

- **Reduce risk:** add or improve controls, fix root causes, lower exposure.
- **Avoid risk:** retire features, connections, or activities generating the scenario.
- **Share/transfer part of consequences:** contracts, insurance, or service providers; governance accountability and risk rarely vanish completely.
- **Accept risk on a reasoned basis:** when residual risk sits within authorized thresholds, with expiry, conditions, and review mechanisms.

Never default to “accept” merely because a ticket is overdue or fixing is costly. Decisions must weigh impact, probability, legal/contractual duties, business context, and approved risk tolerance.

### 8.3. Risk Acceptance Decision Record

At minimum include:

- Identifiers `risk_id`, `finding_id`, asset, service, environment, and related control/requirement.
- Threat scenario, assumptions, inherent risk level, existing controls, and **assessed residual risk**.
- Rationale, test evidence, uncovered areas, and operating compensating controls.
- Risk owner, approval level, decision, start date, expiry/re-review date, and revocation conditions.
- Remaining remediation plan, owner, milestones, due dates, and triggers if threat landscape/config changes.
- History of decisions, reviews, risk rating changes, control conditions, and follow-up evidence.

**Risk acceptance and exceptions are related yet distinct.** Exceptions authorize deviation from a requirement/policy within bounds; risk acceptance records agreement to bear residual risk. Internal policies may combine workflows, yet must preserve evidence and authority for both the control deviation and risk level.

## 9. Finding Closure Rules and Transparent Status Reporting

A system with only `OPEN` and `CLOSED` invites improper closures. Separate **technical status**, **risk status**, and **approval status**.

| Suggested Status | What Happened | Cannot Be Inferred |
| --- | --- | --- |
| `OPEN` | Finding confirmed, unremediated | Plan exists or prioritized |
| `MITIGATION_APPLIED` | Temporary mitigating control deployed | Root flaw eliminated |
| `PENDING_VERIFICATION` | Implementer reports done, awaiting verification | Risk reduced as expected |
| `REMEDIATED_VERIFIED` | Treatment and verification criteria passed with evidence | Out-of-scope threat scenarios disappeared |
| `RISK_ACCEPTED` | Residual risk has valid policy-compliant acceptance | Technical weakness fixed |
| `EXCEPTION_APPROVED` | Conditional, time-bound deviation permitted | Technical compliance with original requirement |
| `REOPENED` | Treatment no longer effective or new related discovery | Prior closure and violation history erased |

Exact status names need not match verbatim; what matters is a data model that **preserves distinctions** among fixed, mitigated, accepted, and unassessed states.

### 9.1. Auditable Closure Conditions

For a finding marked “fully remediated,” check:

1. Explicit scope: assets, environments, attack paths, and related requirements.
2. Treatment deployed to **exact target environment**, with version/artifact/setting proof.
3. Original detection criteria retested and passed, plus appropriate regression/negative tests.
4. Equivalent attack paths, dependencies, and major failure modes evaluated within risk scope.
5. Post-fix residual risk recorded; if still above threshold, separate plan or approval exists.
6. Reviewer or authorized party confirmed, with timestamps, evidence refs, and transparent final status.
7. Ongoing monitoring actions (if any) have owners and deadlines.

If only mitigation exists, the **mitigation implementation work item** may close while the finding/risk stays in a status reflecting remaining work. Workflow tools allowing ticket closure do not dictate governance meaning; **closure rules must match record type**.

## 10. Process to Prevent Omitting Residual Risk

```mermaid
flowchart TD
    A["Finding, threat scenario, or control gap"] --> B["Define asset, scope, and risk scenario"]
    B --> C["Assess current risk with evidence"]
    C --> D["Define treatment plan, owner, verification criteria"]
    D --> E["Deploy remediation or mitigation"]
    E --> F["Verify live state and relevant failure modes"]
    F --> G{"Sufficient effectiveness evidence?"}
    G -->|"No"| H["Flag EVIDENCE_GAP and add checks"]
    H --> F
    G -->|"Yes"| I["Re-evaluate residual risk"]
    I --> J{"Residual risk meets threshold?"}
    J -->|"No"| K["Treat further, restrict ops, or seek authorized decision"]
    K --> D
    J -->|"Yes"| L["Record conclusion, scope, and owner"]
    L --> M["Close per record type, retain evidence"]
    M --> N["Monitor changes, review triggers, reassess"]
```

The “does not meet threshold” branch may lead to an **authorized risk acceptance decision when policy allows**; the diagram highlights never auto-closing as fixed. If accepted, separately document scope, expiry, compensating controls, open risks, and review conditions.

### 10.1. Reassessment Triggers

Residual risk evaluations are not permanent conclusions. Re-evaluate when:

- Compensating controls fail, are disabled, or change scope.
- New exploits, vulnerabilities, or attack techniques impact prior scenarios.
- Assets move from internal to Internet-facing, or start handling sensitive data.
- IAM permissions, vendors, networks, architecture, dependencies, or runtimes change.
- New releases alter exploit paths or invalidate prior test results.
- Exceptions/risk acceptances near expiry or reach review dates.
- Incidents, compromise signs, or recurring findings arise.
- Risk appetite/legal obligations change.

## 11. Sample Risk Record for Linking Evidence

A risk register can use these fields:

| Field | Example or Meaning |
| --- | --- |
| `risk_id`, `finding_id` | Links risk and technical finding |
| `scenario` | Who can do what on which asset, with what consequence |
| `asset_id`, `environment` | Exact scope and criticality |
| `inherent_risk_rating` | Pre-treatment rating per organizational methodology |
| `controls` | Existing controls, statuses, coverage, and evidence refs |
| `treatment_plan` | Root-cause fix, mitigation, avoidance, or other treatment |
| `residual_risk_rating` | Post-treatment assessment; records uncertainty |
| `residual_risk_assessment_ref` | Rationale, assumptions, updated evidence |
| `risk_owner`, `treatment_owner` | Separates decision-maker from executor |
| `acceptance_id`, `approved_by` | Authorized decision, when applicable |
| `accepted_from`, `accepted_until` | Effective window and expiry of decision |
| `control_health_ref` | Operating evidence for mitigating controls |
| `next_review_at`, `review_triggers` | Tracks residual risk in operations |
| `verified_at`, `verified_by` | Verifier and timestamp for effectiveness |
| `status`, `change_history` | Non-overwriting status and audit trail |

Illustrative record:

```json
{
  "risk_id": "RISK-028",
  "finding_id": "FIND-118",
  "asset_id": "public-order-api",
  "environment": "production",
  "scenario": "Unauthorized access to another customer's order",
  "inherent_risk_rating": "HIGH",
  "treatment": {
    "type": "TEMPORARY_MITIGATION",
    "control": "gateway-rule",
    "deployment_ref": "DEPLOY-870",
    "control_health_ref": "GATEWAY-MONITOR-028"
  },
  "verification": {
    "verified_at": "2026-11-28T11:15:00+07:00",
    "evidence_ref": "TEST-WAF-118",
    "scope": "Observed attack pattern via public gateway"
  },
  "residual_risk": {
    "rating": "HIGH",
    "assessment_ref": "RISK-ASSESSMENT-028",
    "remaining_paths": [
      "Request variants bypassing the rule",
      "Authorization defect in application code"
    ]
  },
  "risk_owner": "application-risk-owner",
  "treatment_owner": "order-service-team",
  "technical_finding_status": "MITIGATION_APPLIED",
  "risk_decision_status": "TREATMENT_REQUIRED",
  "root_fix_due_at": "2026-12-03T17:00:00+07:00",
  "next_review_at": "2026-11-29T17:00:00+07:00"
}
```

This is an **illustrative structure**, not a mandatory schema or verified risk assessment result. `HIGH` in the example represents a hypothetical judgment; real implementations must follow organizational methodology and evidence.

## 12. Detecting Records Showing Signs of Ignoring Residual Risk

Data validation rules can flag:

- Findings marked `CLOSED_VERIFIED` lacking retest evidence or `residual_risk_assessment_ref`.
- `MITIGATION_APPLIED` tickets lacking an owner for root-cause fix or a review deadline.
- Unassessed residual risk (`UNKNOWN`/`UNASSESSED`) alongside `APPROVED` release decisions without appropriate risk decisions.
- Expired risk acceptances, missing approvers, or mismatched scopes.
- Compensating controls reporting `FAIL`/`NO_TELEMETRY` while the risk record still marks the control effective.
- Risk ratings lowered without tests, control changes, or documented rationale.
- Findings reopened repeatedly without root-cause review.
- Critical assets lacking assigned risk owners or required evidence sources.

### 12.1. Illustrative SQL Query to Detect Evidence Gaps

Assume a `risk_findings` table with fields matching the example. The following PostgreSQL query **reviews record completeness only at current state**, without determining risk levels itself:

```sql
SELECT
    f.finding_id,
    f.asset_id,
    f.status,
    f.residual_risk_status,
    f.risk_owner,
    f.residual_risk_assessment_ref,
    f.verification_ref,
    CASE
        WHEN f.status = 'CLOSED_VERIFIED'
         AND (f.verification_ref IS NULL
              OR f.residual_risk_assessment_ref IS NULL)
        THEN 'CLOSED_WITH_EVIDENCE_GAP'
        WHEN f.status = 'MITIGATION_APPLIED'
         AND (f.treatment_owner IS NULL OR f.next_review_at IS NULL)
        THEN 'MITIGATION_WITHOUT_FOLLOWUP'
        WHEN f.residual_risk_status IN ('UNKNOWN', 'UNASSESSED')
         AND f.status IN ('CLOSED_VERIFIED', 'RISK_ACCEPTED')
        THEN 'RESIDUAL_RISK_NOT_ASSESSED'
        WHEN f.status = 'RISK_ACCEPTED'
         AND (
             f.acceptance_approved_by IS NULL
             OR f.accepted_until IS NULL
             OR f.accepted_until <= CURRENT_TIMESTAMP
         )
        THEN 'ACCEPTANCE_MISSING_OR_EXPIRED'
        ELSE 'REVIEW_OTHER_SIGNALS'
    END AS review_flag
FROM risk_findings AS f
WHERE
       (f.status = 'CLOSED_VERIFIED'
         AND (f.verification_ref IS NULL
              OR f.residual_risk_assessment_ref IS NULL))
    OR (f.status = 'MITIGATION_APPLIED'
         AND (f.treatment_owner IS NULL OR f.next_review_at IS NULL))
    OR (f.residual_risk_status IN ('UNKNOWN', 'UNASSESSED')
         AND f.status IN ('CLOSED_VERIFIED', 'RISK_ACCEPTED'))
    OR (f.status = 'RISK_ACCEPTED'
         AND (
             f.acceptance_approved_by IS NULL
             OR f.accepted_until IS NULL
             OR f.accepted_until <= CURRENT_TIMESTAMP
         ))
ORDER BY f.finding_id;
```

**Limitations:** This example focuses on field-completeness checks. Non-`NULL` or populated fields do not prove evidence is valid; inspect referenced contents, asset versions, authority, and evaluation logic. `CURRENT_TIMESTAMP` uses live execution time; when auditing a historical date, query versioned events/snapshots active at that time.

If risk statuses live in a separate table or have multiple acceptance versions, join to the decision active for that scope, time, and risk ID. Never alter historical data to suppress warnings.

## 13. Practical Scenario: WAF Temporarily Blocking an Authorization Flaw

An e-commerce system exposes `GET /orders/{orderId}`. A pentest report shows user A changing `orderId` can read user B's orders. The finding is rated High because order data contains personal info and the endpoint is Internet-facing.

**Illustrative timeline (Vietnam time):**

| Time | Event | Known Certainty / Unknown |
| --- | --- | --- |
| Nov 28, 09:00 | Pentest confirms Broken Object Level Authorization | Evidence of privilege bypass via one flow |
| Nov 28, 09:30 | SRE deploys WAF rule blocking recorded request pattern | Mitigating control works under tested condition |
| Nov 28, 10:00 | Re-scanned pattern blocked; change ticket closed | Application authorization logic not yet verified |
| Nov 28, 10:20 | Developer proposes closing finding because “exploit stopped” | Conclusion disproportionate to evidence |
| Nov 28, 11:00 | Security Assurance reviews bypasses, scope, root cause, owner | Need root-cause fix plan and residual risk assessment |

### 13.1. Analysis at 10:20

Evidence shows the **observed exploit pattern** is blocked at the gateway. Remaining questions:

- Can URL encoding, HTTP methods, headers, or paths be altered to bypass the rule?
- Do other APIs read the same data without passing through the WAF?
- Does the backend enforce checks verifying **requester ownership of the specific data object**?
- Could another change disable the WAF rule or let it expire?
- Are logs sufficient to detect bypasses and can operations respond promptly?

Appropriate step: keep `FIND-118` in a status reflecting **mitigation applied, root risk still under treatment**; log a risk record with evidence, owner, and due date for the backend fix; monitor the WAF and triage bypass scenarios by risk.

### 13.2. When Can Remediation Be Concluded?

Once the backend implements object-level authorization checks (e.g., queries bound to owner/tenant):

1. Retest security across user A/user B flows, different roles, and similar endpoints in scope.
2. Record commits, artifact digests, deployment records, and test evidence in the target environment.
3. Evaluate access via secondary paths, caches, internal APIs, and key assumptions.
4. Recompute post-fix residual risk; identify out-of-scope scenarios still needing work.
5. Accountable parties confirm results, update finding/risk, and schedule reviews upon new changes.

If the risk owner agrees to retain temporary mitigation for business reasons, require an authorized decision with scope, conditions, expiry, and monitoring. Never mark “authorization fixed” while code still lacks checks.

## 14. Another Example: Successful Backups Without Proving Recoverability

A database system takes daily backups. Dashboards show jobs `SUCCESS`, so the team concludes data-loss risk is solved. However, restores have never been tested, the backup account holds delete rights over source data and copies, no isolated immutable copy exists, and RTO/RPO targets remain unverified.

**Remaining residual risk:**

- Backups could be corrupted, inconsistent, or missing critical data.
- Ransomware could use stolen privileges to delete backups too.
- Actual volume and restore time could exceed RTO/RPO.
- Backup encryption keys could be unavailable during recovery.

Required additional evidence: periodic restore drills, data consistency checks, backup privilege model, appropriate immutability/isolation, actually measured recovery time, and an owned recovery runbook. Backup job `SUCCESS` proves **backup execution reported completion**, not that **disruption and data-loss risk reached target levels**.

## 15. KPIs and Reporting That Do Not Conceal Residual Risk

| Metric | Interpretation | Things to Watch |
| --- | --- | --- |
| **Residual risk coverage** | In-scope findings/risks with evidence-backed residual risk assessment / total needing assessment | Denominator must include open and appropriately closed records |
| **Unknown residual risk** | Count and % of records still lacking sufficient evidence | Never convert unknown to low risk |
| **Mitigation-only backlog** | Findings with temporary controls only, awaiting root fix | Segment by severity, environment, exposure age |
| **Accepted risk exposure** | Count/duration of risks actively accepted under authority | Keep separate from “remediated” metrics |
| **Expired acceptance/exception** | Expired decisions where risk persists | Prioritize review and escalation |
| **Verification completeness** | Share of closed findings with appropriate tests/evidence and verifier | Having an attachment does not ensure accuracy |
| **Control health coverage** | Share of risk-reducing controls with reliable operational signals | Alert on telemetry loss |
| **Reopen/recurrence rate** | Share of closed findings reopened or recurring | Signals unaddressed root cause |
| **Age of untreated residual risk** | Age and trend of untreated or undecided risks | Check P95, High/Critical groups, and critical assets |

### 15.1. Wrong vs. Right Dashboard Example

Suppose a period has 40 findings:

- 20 root-fixed and verified passing.
- 10 with temporary mitigations only, leaving open residual risk.
- 6 with valid risk acceptance decisions, not root-fixed.
- 4 lacking evidence or unassessed.

If a dashboard marks “closed” for 20 + 10 + 6 = **36/40 = 90%**, readers may assume 90% of risk was eliminated. A more meaningful report states separately **20 verified fixed**, **10 mitigation-only**, **6 accepted risk**, and **4 insufficient evidence**, alongside severity and age. Tracking the 10 + 6 + 4 items follows their respective statuses and policies.

Never add overlapping groups in real data models (e.g., a finding having both a mitigation and a risk acceptance). Count by **unique ID and published status-set definitions**.

## 16. Review Checklist Before Closing or Accepting Risk

This checklist works in security code reviews, remediation reviews, CABs, release approvals, or risk owner meetings:

- [ ] Risk scenario describes asset, threat, exploit path, and consequence.
- [ ] Existing controls and new measures map to exact scenario steps.
- [ ] Verified in target environment/version, with explicit evidence and scope.
- [ ] Bypasses, alternate paths, coverage gaps, and control failure modes examined.
- [ ] Residual risk assessed consistently; unknowns explicitly recorded.
- [ ] Results compared against approved risk appetite or thresholds.
- [ ] Risk owner, treatment owner, deadline, root-fix plan, and review triggers assigned.
- [ ] If accepting risk/exceptions, decisions match authority, scope, conditions, and expiry.
- [ ] Finding, mitigation, acceptance, and remediation statuses displayed separately without distortion.
- [ ] Evidence refs, timelines, baseline/artifact versions, and decisions retained for audit.
- [ ] Control monitoring and reassessment mechanisms active for environment or threat shifts.

This checklist supports **completeness checks**, yet final decisions must rest on scenario substance, data, and evidence rather than checked boxes alone.

## 17. Case Exercise

A production customer management system requires MFA for admin accounts. Because a legacy component is incompatible, operations deploys a VPN with IP allowlisting and increased login monitoring. Tests show users outside the VPN cannot reach the admin screen from the Internet. The implementation ticket closes, and the dashboard marks “MFA requirement compliant.” There is no risk acceptance decision, no assessment of compromised accounts from devices inside the VPN, and no deadline to replace the legacy component.

**Questions:**

1. What in the dashboard conclusion indicates an anti-pattern?
2. Which scenario does the new control reduce, and which remain?
3. Who must participate in the decision and what data/evidence is needed?
4. What status and tracking plan are appropriate before MFA is supported?

**Suggested Answers:**

1. Claiming “MFA compliant” exceeds evidence: VPN/allowlists reduce external network access, yet do not themselves implement MFA on admin accounts per the original requirement.
2. Internet-facing access risk is reduced within tested scope. Risks from compromised internal devices/accounts, leaked VPN credentials, excessive admin rights, secondary access paths, and detection control failures still require evaluation.
3. Service/control owner confirms VPN scope and effectiveness; Security Assurance verifies controls and residual risk; risk owner with authorized approvers reviews a time-bound exception/risk acceptance; remediation owner plans MFA support.
4. Keep the MFA deviation explicitly recorded, linked to deployed mitigation, risk assessment, exception if applicable, control-health monitoring, review triggers, component replacement deadline, and final verification once MFA is deployed.

### 17.1. Self-Check Questions

- A finding is marked `RESOLVED` by a scanner. Is that sufficient to close in Security Assurance if production has not been checked?
- If a control reduces exploit likelihood yet impact upon compromise remains very high, what must residual risk describe?
- When a risk owner accepts a time-bound risk, how should dashboards distinguish it from verified remediation?
- If the log source verifying control effectiveness drops out, should status show `PASS` or `UNKNOWN`, and who must be notified?

**Guidance:** always trace from **threat scenario → control → evidence → residual risk → decision-maker → plan and review dates**. When any link is missing, create an investigation or treatment task instead of automatically declaring safety.

---

**Remember:** Security Assurance does not end with a remediation action or a “pass” test result. Residual risk must be **identified, evaluated with evidence, decided under proper authority, monitored, and re-evaluated as context changes**. A program transparent about residual risk helps organizations prioritize work that genuinely reduces danger and avoids turning temporary fixes into unsubstantiated claims of safety.
