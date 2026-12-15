# Detecting and Managing Findings

> **Chapter:** Assessment and Audits  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy across the entire personal data lifecycle, from purpose specification, collection minimization, transparent notice, and exercising data subject rights to Privacy by Design, sharing governance, retention, data deletion, and privacy impact assessments.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain what a **finding** is in a privacy audit/assessment, distinguishing findings from observations, risks, hypotheses, technical vulnerabilities, incidents, and improvement recommendations.
2. Identify issues based on **evaluation criteria, actual condition, evidence, and impact** rather than subjective impressions.
3. Design checks for key domains: processing purpose, collection minimization, subject rights, sharing, access control, retention, deletion, processors, and DPIA/PIA.
4. Write **specific, verifiable, actionable** findings detailing breach conditions, scope, suspected root cause, risk level, and expected actions.
5. Manage the lifecycle **record → verify → triage → assign owner → remediate → retest → close or reopen**, with milestones and approval trails.
6. Verify the effectiveness of fixes and recurrence prevention; never close a finding merely because a patch was shipped or a policy updated.
7. Protect personal data throughout audits and reporting so evidence repositories do not become new leak sources.

## 2. What is a finding and why must it be managed?

In auditing, a **finding** is an issue discovered when comparing **evidenced reality** against **defined requirement criteria or control expectations**. A finding may represent a **nonconformity**, a control gap, or a risk-bearing condition needing action.

Example:

- **Criterion:** detailed location records used for delivery routing must be deleted per approved retention schedules once no longer needed.
- **Actual condition:** at sampling time, numerous location records from completed trips remained queryable in the analytics warehouse past the retention deadline.
- **Evidence:** queries in an authorized environment, TTL configs, synthetic ID samples or aggregate counts, and retention decision records.
- **Effect:** data persisting beyond purpose can heighten tracking risks or expose movement histories.
- **Finding:** location deletion controls are not consistently enforced in the analytics store; scope, root cause, and remediation must be determined.

**Note:** an observation lacking sufficient evidence or criterion mapping must not automatically be labeled a "legal violation." Auditors must separate **verified facts**, **suspected leads**, and **legal conclusions** according to their role.

### 2.1. Distinguishing nearby concepts

| Term | Meaning | Privacy example |
|---|---|---|
| **Observation** | Notable info, not necessarily wrong | An SDK is embedded on a new page |
| **Audit evidence** | Verifiable info supporting conclusions | Network request log captured before analytics choice |
| **Audit criterion** | Requirement/policy/condition used for comparison | Optional SDKs must not fire before usage conditions are met |
| **Finding** | Confirmed gap or issue from reconciliation | SDK transmitted device ID prior to required preference check |
| **Nonconformity** | Failure to meet a specific requirement | Service lacks deletion mechanics required by mandatory policy |
| **Risk** | Likelihood and impact on goals or individual rights | Excess data increases behavioral profiling exposure |
| **Incident** | Actual event harming or threatening data security | Compromised token used to download customer profiles |
| **Recommendation** | Proposed course of action | Isolate analytics flow and enforce pre-send condition checks |
| **Corrective action** | Fixing the underlying cause to prevent recurrence | Add gate in SDK loader and protective tests in CI |

A finding may relate to an incident, yet **audit workflows never replace incident response**. If active data exposure or unauthorized access is spotted mid-audit, trigger the appropriate response process immediately rather than waiting for report review cycles.

### 2.2. Why a finding management system matters

When findings live only in emails or slide decks, organizations suffer:

- Identical bugs across multiple services without an accountable coordinator.
- Subjective severity ratings.
- Fixes addressing symptoms while leaving root causes intact.
- Findings marked "done" while excess data lingers in caches, logs, or partners.
- Missed deadlines invisible to decision-makers.
- Repeat audits unable to tell which changes actually worked.
- Evidence stores accidentally holding unprotected screenshots, real profiles, and sensitive exports.

Finding management is the **feedback loop of Privacy by Design**: feeding test evidence back into design changes, operations, and continuous monitoring.

## 3. Starting from scope and evaluation criteria

Before hunting for findings, assessors must know **the target, timeframe, systems, data recipients, and applicable requirements**. Never declare a "system non-compliant" after checking one endpoint without clarifying scope.

### 3.1. Defining scope

A privacy audit plan typically states:

- **Objective:** checking deletion effectiveness, subject rights execution, collection minimization, sharing, or another control set.
- **Units / systems:** web apps, mobile, APIs, microservices, data warehouses, support tools, partners.
- **Data types:** accounts, identifiers, behaviors, location, biometrics, health, payments, inferred data.
- **Review period:** processing window, product releases, audit cycle, and configuration baseline.
- **Roles:** controllers, contracted processors, service owners, data stewards, and auditors.
- **Limitations:** inaccessible systems, missing logs, unextractable vendor details; explicitly stated to prevent false assurance.
- **Evidence handling rules:** how sample data is requested, authorized, stored, shared, and deleted.

### 3.2. Sources of criteria

| Source | Example criterion | Handling during reconciliation |
|---|---|---|
| Applicable law | Processing conditions, notices, rights, retention, role duties | Check active versions, jurisdictions, subjects, and competent authority advice |
| Approved internal policy | Sensitive logs must follow specific TTLs and access rules | Verify effective dates, owners, and approved exceptions |
| Processor contracts | Data used solely for specified purposes, supporting deletion/export | Inspect obligations, scope, and enforcement evidence |
| Product design / DPIA / PIA | Analytics minimized; SDK fires only when conditions are met | Compare reality against assumptions, controls, and accepted residual risks |
| API contracts & data inventory | Each service receives only fields serving its purpose | Reconcile schemas, events, logs, and actual received data |
| Adopted standards or frameworks | Controls, accountability, risk management, improvement | Never assume every standard is law; evaluate adopted organizational scope |

**Never cite an unverified statutory clause** in a finding just to inflate severity. Where legal obligations are unclear, state "Legal/Privacy confirmation of criterion needed" and ground the finding in active internal criteria where appropriate.

### 3.3. Criteria must be testable

"The app must protect privacy well" is too vague to produce a closable finding. Better criteria:

- "Endpoint `GET /orders/{id}` must verify caller object authorization before returning data."
- "Optional analytics SDK emits zero events when current choice disallows processing."
- "Records no longer needed for purpose and past approved limits must be processed in both source and analytics stores."
- "Rectification requests synchronize to relevant read models or maintain transparent pending states."

Good criteria describe **expected behavior/conditions**, with an owner, authoritative source, and verification method.

## 4. Which evidence layers yield findings?

Interviewing product teams alone cannot prove controls work. **Multiple evidence types** are required, especially in distributed systems.

| Source | Audit question | Low-intrusion evidence examples |
|---|---|---|
| Data inventory / flow diagrams | Where does data go, for what purpose? | Diagrams, schemas, recipient lists containing no real profiles |
| API / application configs | Are object/tenant/purpose checks enforced? | Contracts, unit/integration tests, policy decisions |
| Storage / DB / object store | Are copies and TTLs accurate? | Age-based count queries, object stats, retention configs |
| Identity / IAM | Who has read access and are privileges reviewed? | Role matrices, redacted permission change logs |
| Cookies / SDK / network | Is data sent outbound before choice conditions? | Synthetic-account traces, endpoints, field names |
| Subject rights | Do export/rectification/deletion run end-to-end? | Synthetic request statuses, per-service outcomes, isolated tests |
| DPIA / PIA | Were committed risks and controls implemented? | Approved assessments and deployment evidence |
| Logging / tracing | Are unneeded PII/tokens logged? | Log schemas, filter configs, redacted synthetic samples |
| Vendors / processors | How do partners use and retain data? | Contracts, processing confirmations, scoped test results |
| Backups / restores | Does modified/deleted data resurrect on restore? | Drill records using synthetic fixtures and reconciliation outputs |

**Evidence ≠ data-heavy screenshots.** Redacted error captures or aggregate test summaries often suffice alongside restricted audit traces. Collect real records only when genuinely needed and properly approved.

## 5. Reproducible methods for detecting findings

### 5.1. Combining inquiry, design review, and live testing

Effective audits combine:

1. **Inquiry:** interviewing owners on workflows, timelines, choices, and exceptions.
2. **Inspection:** reading approved criteria, configs, contracts, schemas, and decision logs.
3. **Observation:** watching operators execute tasks or UI rights flows.
4. **Reperformance:** auditors re-running checks in authorized environments.
5. **Sampling:** selecting transaction/request samples using justified methods and verifying results.
6. **Cross-checking:** tracing one event across APIs, DBs, logs, caches, and partner responses.

Interviews show "how processes are described"; configs show "how systems are designed"; testing and post-conditions prove **how they actually operated** within the review scope.

### 5.2. A cross-source verification test

Suppose policy states: all approved deletion requests must execute across primary stores, read models, and analytics warehouses per scope decisions.

Auditors can:

- Select **synthetic requests or approved samples** marked complete.
- Trace `requestId` through orchestrators, per-service statuses, and analytics warehouse counts.
- Verify whether a failing consumer retries or remains stuck in a DLQ.
- Check whether old events or backup restores resurrect processed data.
- Compare the "completed" timestamp against when post-conditions were truly satisfied.

If Service A finished while the analytics warehouse still holds overdue copies, find the root cause before issuing a finding. Never assume every record bearing the same ID must vanish: separate retention duties or managed de-identification may apply; evaluate **request scope, purpose, and basis**.

### 5.3. Illustrative SQL for detecting overdue data

Suppose an event table includes `expires_at` computed per policy and `retention_exception_id` for approved holds. In an authorized environment, run a count-only query:

```sql
SELECT
    data_purpose,
    COUNT(*) AS overdue_records
FROM personal_event_store
WHERE expires_at < CURRENT_TIMESTAMP
  AND retained_at IS NOT NULL
  AND retention_exception_id IS NULL
GROUP BY data_purpose
ORDER BY overdue_records DESC;
```

This SQL condition **uses fictional data and schema**. Concluding a finding requires:

- Verifying `expires_at` is computed accurately from purpose, end events, and active policies.
- Checking clocks, TTLs, cleanup jobs, and permitted latency.
- Confirming `retention_exception_id` carries genuine approval proof, not a self-assigned flag.
- Avoiding reading individual records when aggregate counts suffice to prove the gap.
- Assessing impact of remaining copies and identifying owners.

For sensitive data, assessors should never export entire tables merely to count overdue rows.

### 5.4. Findings from object-level authorization tests

Suppose a support agent may view profiles tied to assigned tickets but not unrelated profiles. Test using **two synthetic users**:

```http
GET /internal/support/profiles/profile_demo_B
Authorization: Bearer <test-support-token-assigned-only-to-A>
```

Expected responses might be `403` or `404` per design. If the API returns `200` and profile B in test, that is technical proof of an object-authorization defect. Evaluate **live authorization conditions**, risk level, and whether the flaw exists in production.

Never probe real user data outside authorized scope. Authorization or sensitive-export tests require synthetic fixtures and proper approval.

## 6. Sampling: representative without over-generalizing

Audits can rarely inspect every record or event. **Sampling** must match goals, follow documented methods, and state limits clearly.

### 6.1. Sampling approaches

| Method | When helpful | Limitations |
|---|---|---|
| **Controlled random** | Estimating common defects in a homogeneous pool | Can miss rare high-impact scenarios |
| **Risk-based** | Focusing on sensitive data, bulk exports, admin access | Not statistically representative of the entire pool |
| **Stratified** | Sampling across services, data types, partners, regions, time | Needs reliable inventory and stratum sizes |
| **Exception-based** | Failed requests, retries, overdue holds, departed accounts | Naturally yields higher error rates due to targeted anomalies |
| **Time-slice / cyclical** | Observing pre/post system changes or across months | May miss seasonality or special operational periods |
| **Full-population aggregate checks** | Counting overdue records, unowned rows, TTL-less policies | Accuracy depends on schemas and source data quality |

An audit pulling 20 overdue records via an error filter must not report "20/20 company records are non-compliant." An accurate conclusion is **"all 20 records sampled under the overdue condition exhibited issue X; overall scope requires further inspection."**

### 6.2. Elements required in a sampling plan

- Population definition and timeframe covered.
- Data sources, inclusion/exclusion criteria.
- Selection method, sample size, and rationale.
- Sampling timestamp and active schema/config versions.
- Known exceptions, failed samples due to missing data, and limitations.
- Reproducibility via authorized commands or procedures.
- **Permitted scope of conclusion**: only the evaluated pool, not every system.

**Never sample solely from lists "pre-selected" by owners without checking source completeness.** That is a classic bias hiding real findings.

## 7. Protecting audit evidence and chain of custody

Privacy audits must never become **a second personal data warehouse**.

### 7.1. Evidence minimization principles

- Prefer **metadata, statistics, configs, and synthetic test fixtures** over copies of real profiles.
- When referencing records, use controlled/pseudonymous IDs with mapping tables in restricted vaults if needed.
- Redact sensitive details in screenshots, logs, and widely circulated reports.
- Never place access tokens, refresh tokens, session cookies, private keys, OTPs, or card details in tickets.
- Where real extracts are unavoidable, enforce access controls, encryption, TTLs, approvals, and access logs.
- Recognize that hashed emails/IDs can **still be linked or brute-forced**; never blindly treat hashes as anonymous.
- Use only tools or external services approved for that data class; never upload sensitive files to unapproved tools for "quick analysis."

### 7.2. Chain of custody and evidence reproducibility

For high-impact findings, record:

| Field | Role |
|---|---|
| `evidence_id` | Unique reference containing no PII in its name |
| Source and collector | Distinguishes system extracts, interview notes, and test results |
| UTC time and config baseline | Reproduces conditions; avoids judging against updated policies |
| Method | Query commands, filters or test cases, tool versions |
| Scope | Systems, strata, sample counts, limitations |
| Results | Observed facts without mixing in hypotheses |
| Storage location | Access-controlled vault, never public links |
| Integrity | Checksums or digital signatures as needed; avoid exposing hashes of low-entropy secrets |
| Retention / viewers | Evidence governance, investigation needs, and deletion lifecycle |

An "internal chat screenshot link" is insufficient long-term evidence if images can be deleted, edited, or viewed by unauthorized people.

### 7.3. Do not destroy evidence while rushing to fix

If a public bucket holding personal data is discovered, trigger **incident response** and containment while preserving minimal forensic traces. Hasty deletion of all logs or records can destroy impact-scoping proof. Finding managers must coordinate with incident responders and privacy leads instead of acting outside authority.

## 8. Anatomy of a high-quality finding

A finding must answer at least: **"What is required — What is reality — What is the evidence — Why — What is the impact — How to fix — Who is accountable?"**

### 8.1. Mandatory record fields

| Component | Meaning | Example |
|---|---|---|
| ID and title | Searchable, non-generic | `PRIV-AUD-2026-017 — Data warehouse retains expired events` |
| Criterion | Active policy/contract/rule | Approved retention schedule for measurement purpose |
| Condition | Verifiable reality | Count query shows expired records still present |
| Evidence | References to tests, configs, metrics | `EVD-017-A` in restricted repository |
| Scope | Service, data, period, recipients | Analytics warehouse, table X, audit period |
| Risk / effect | Potential harm to individuals | Prolonged tracking, higher exposure window |
| Cause | Hypothesis or verified root cause | TTL job omits new partitions |
| Priority | Classification rule and basis | High due to granular data, large scale, long persistence |
| Action / owner | Measures, accountable person, due date | Data Platform fixes job; Privacy reviews retention |
| Status & retest | Closure conditions | Post-condition test and re-run reconciliation |
| Limitations / exceptions | Unchecked items or justified holds | Backups and external processors unconfirmed |

### 8.2. Writing unambiguous finding descriptions

**Weak description:**

> "Data Team isn't protecting privacy well. Needs fixing soon."

No criteria, evidence, scope, impact, or closure gates.

**Better description:**

> "During an inspection on 2026-11-30, a count-only query in analytics store `events_region_demo` found 1,240 test records for `product_analytics` with `expires_at` prior to inspection time still present in the primary table; exception filters showed no approved retention hold. The product's retention policy mandates handling these records at expiration. Potential retention past expiry extends behavioral tracking windows. Data Platform must check all relevant partitions, fix the retention job, and prove deletion/de-identification per policy; Privacy must review exceptions and recipient scopes."

Figures and names in this example are **synthetic**, not real organizational findings. Good writing also **avoids claiming unauthorized access occurred** when only persistence is proven.

### 8.3. Finding record YAML template

```yaml
finding_id: "PRIV-AUD-DEMO-017"
title: "Retention job missed a data partition"
audit_scope: "Product analytics data pipeline"
criterion:
  reference: "RETENTION-POLICY-DEMO-v3"
  requirement: "Purge or transform expired records as approved"
condition:
  observed_on: "2026-11-30"
  description: "Expired event records remain queryable"
  affected_scope: "Example analytics partition"
evidence:
  - reference: "EVD-DEMO-017-A"
    type: "aggregate_query_result"
  - reference: "EVD-DEMO-017-B"
    type: "job_configuration"
risk:
  data_class: "personal_events"
  likelihood: "needs_assessment"
  impact: "potential_extended_tracking"
  priority: "high_pending_review"
cause:
  status: "hypothesis"
  description: "New partition not included in retention job"
owner:
  accountable_team: "Data Platform"
  privacy_reviewer: "Privacy Function"
remediation:
  immediate: "Restrict access to overdue data"
  corrective: "Fix retention job and process affected partitions"
  preventive: "Add partition onboarding test and TTL monitoring"
  evidence_of_completion:
    - "Full-scope reconciliation"
    - "Repeatable retention test"
status: "open"
closure_gate: "Independent retest and owner approval"
```

This template illustrates structured management, **not a mandatory schema** of any GRC tool, standard, or law. Never store raw user profiles in `evidence` or `description` fields.

## 9. Severity rating: grounded in risk to people

Finding severity must reflect **impact on the rights and interests of data subjects**, not merely regulatory fines or reputational loss.

### 9.1. Evaluation dimensions

1. **Data sensitivity:** standard account info, transaction history, granular location, health, biometrics, or other sensitive data.
2. **Scale and duration:** potentially affected individuals, detail richness, persistence, frequency.
3. **Accessibility / misuse potential:** openly public, broadly readable internally, or gated behind multiple layers?
4. **Potential harms:** surveillance, discrimination, financial loss, physical safety threats, lost opportunities, impeded rights exercise.
5. **Reversibility:** broadly shared data or adverse decisions are harder to undo than contained internal data.
6. **Compensating controls:** encryption, access scoping, restrictions, monitoring, detection, deletion.
7. **Recurrence risk:** isolated misconfiguration or systemic weakness across every service?
8. **Mandatory obligations:** statutory or contractual mandates requiring dedicated handling; never let internal risk scores erase obligations.

### 9.2. Illustrative prioritization framework

| Level | Corresponding scenarios | Typical required action |
|---|---|---|
| **Critical** | Active wide exposure of sensitive data or proof of ongoing unauthorized access | Trigger incident response, urgent containment and coordination |
| **High** | Authorization flaw exposing others' data, or sensitive data retained/shared broadly against criteria | Senior owner, time-bound plan, fast verification, interim safeguards |
| **Medium** | Inconsistent controls in limited scope without confirmed direct harm | Tracked remediation and recurrence-prevention tests |
| **Low** | Missing documentation or minor improvements with low impact and working controls | Supplement proof/policies; address in improvement cycles |
| **Unrated** | Missing facts on scope, sensitivity, or reachability | Gather evidence and issue interim decisions |

**This is not a fixed legal scale.** Organizations may adopt different terms or scales; clearly publish definitions, approval authorities, handling of missing info, and incident triggers.

### 9.3. Residual risk vs. initial severity

A finding can hold an **initial risk** prior to safeguards and **residual risk** post-remediation. Store evidence for every rating; avoid auto-downgrading findings simply because an owner says "it's encrypted."

For example, a personal-data bucket was public but is now locked:

- **Current state** may be contained.
- **Severity of the historical event** still depends on public exposure duration and access logs.
- **Residual risk** depends on checking logs, permissions, sibling configs, and recurrence likelihood.

Never rewrite historical severity just to make charts look clean; log state transitions with rationale.

## 10. Finding root causes: do not stop at "human error"

Findings usually persist because **design, process, controls, and accountability** drifted out of alignment. Patching symptoms will not stop recurrence.

### 10.1. 5 Whys analysis example

**Finding:** data warehouse retains behavioral events past expiration.

1. **Why did data remain?** Deletion job skipped a new group of partitions.
2. **Why did it skip new partitions?** The partition list is manually configured.
3. **Why wasn't the config updated?** Dataset creation lacks a retention-registration step.
4. **Why does the process lack that step?** Data owners and pipeline owners never aligned on accountability.
5. **Why wasn't it caught early?** No automated checks count overdue records or alert on skipped jobs.

**Suspected systemic cause:** pipeline onboarding lacks policy-as-code, checks, and owner assignment.

**Corresponding actions:** clean up backlogged data, automate retention for new partitions, require metadata at dataset creation, add alerts and tests.

5 Whys is not formal proof. Verify against code, job schedules, config diffs, tickets, and operational context; sometimes **multiple parallel causes** exist rather than a single chain.

### 10.2. Distinguishing three layers of treatment

| Layer | Example | Effect |
|---|---|---|
| **Containment** | Temporarily restrict readers on overdue store | Reduces immediate risk; does not fix cause |
| **Correction** | Delete/de-identify confirmed overdue records | Fixes existing data and present state |
| **Corrective / preventive action** | Redesign retention pipeline and add CI tests/monitoring | Cuts recurrence risk on future data |

Never close a finding after executing only one of the three layers. Depending on risk, apply sufficient measures to cut risk, fix the defect, and prove control operation.

## 11. CAPA plans: owners, milestones, and evidence

**CAPA** (*Corrective and Preventive Action*) structures fixes and recurrence prevention. For privacy findings, CAPA must link directly to **root causes and testable post-conditions**.

### 11.1. Elements of a strong action

| Component | Question |
|---|---|
| Specific action | Which config, API, access control, copy, or process will change? |
| Owners | Who is ultimately accountable, who executes, who verifies independently? |
| Expected outcome | Post-fix, what state must hold and how is it measured? |
| Scope | Single service or entire pipeline/data product family? |
| Milestones | Deadlines aligned with risk/severity and policy, with intermediate checkpoints? |
| Dependencies | Vendors, IAM team, data platform, legal/privacy, migrations? |
| Interim measures | Restricting access or disabling risky flows while fixing? |
| Evidence | Pull requests/configs, tests, post-condition stats, partner confirmations |
| Recurrence checks | Integration tests, monitoring, runbooks, or periodic rechecks? |
| Rollback plan | If the fix breaks business flows, how to revert without reopening risk? |

**Weak CAPA example:** "Remind engineering to follow privacy rules."

**Strong CAPA example:** "Before the approved milestone, Data Platform migrates the retention job from a static partition list to governed metadata queries, processes overdue records in scope X, adds new-partition creation tests and overdue-count alerts; Privacy verifies sample outputs and confirms valid exceptions."

### 11.2. Avoiding vague goals

Criteria like "staff trained," "policy updated," or "deployed" prove only that **an action happened**, not that **controls work**. Expected outcomes should state:

- Overdue data is no longer queryable outside valid scope.
- APIs no longer return cross-tenant profiles.
- Optional cookies/SDKs emit zero events before permitted conditions.
- Deletion requests execute across mandatory services with transparent partial states.
- Authorization or retention rules undergo periodic checks with failure reporting.

## 12. Finding lifecycle from open to closure

```mermaid
flowchart TD
    A["Observation detected"] --> B["Check criteria and evidence"]
    B --> C{"Enough evidence for a finding?"}
    C -- "No" --> D["Gather more proof or log observation"]
    D --> B
    C -- "Yes" --> E["Register finding, scope, severity"]
    E --> F{"Ongoing risk / incident?"}
    F -- "Yes" --> G["Respond / contain per procedure"]
    F -- "No" --> H["Assign owner and analyze root cause"]
    G --> H
    H --> I["CAPA: containment, fix, and prevention"]
    I --> J["Owner submits remediation evidence"]
    J --> K["Auditor / verifier runs independent retest"]
    K --> L{"Post-conditions and scope met?"}
    L -- "No" --> M["Reopen / revise CAPA / escalate"]
    M --> I
    L -- "Yes" --> N["Approve closure, store proof, monitor recurrence"]
    N --> O["Close finding; move into continuous control"]
```

This flow is illustrative. Organizations may distinguish `open`, `validated`, `in_progress`, `ready_for_retest`, `verified`, `closed`, `reopened`, `risk_accepted`. **Define every status clearly** so reports never confuse "planned" with "risk reduced."

### 12.1. Status transition gates

| Transition | Minimum gate |
|---|---|
| Observation → Finding | Criterion, condition, evidence, and validator recorded |
| Finding → Assigned | Interim priority, scope, and owner defined |
| Assigned → Remediation in progress | Plan/deadline set, containment applied where needed |
| In progress → Ready for retest | Owner supplies evidence and confirms full scope executed |
| Ready for retest → Verified | Verifier confirms post-conditions, not merely reading PR notes |
| Verified → Closed | Competent authority approves; zero unresolved scope items remain |
| Retest failed → Reopened | Failed items noted; revised fix plan and deadline required |
| Any status → Escalated | Overdue, rising impact, repeat failure, incident, or missing owner |

**Closure gates must be meaningful:** a high-risk unaddressed finding must never be "closed" by renaming it an observation.

## 13. Retesting and confirming finding closure

An audit closes only when it can answer: **"Did the measures fix the condition and root cause within the defined scope?"**

### 13.1. Retest planning begins when writing the finding

For every finding, define:

- Observable **post-condition**, e.g., zero unexempted overdue records in the check period.
- **Verification sources:** APIs, DBs, policy engines, jobs, brokers, caches, vendor tools.
- **Test set:** not only the initial failing sample, but sibling branches/products and newly generated data.
- **Before/after state:** config versions, change dates, test runs, and data baselines.
- **Sustainability:** what prevents recurrence or alerts if the defect returns.
- **Verifier:** someone distinct from the implementer where governance/resources allow.

### 13.2. Example retest for API authorization

**Finding:** an API allowed tenant A accounts to read tenant B profiles.

Retest steps:

1. Ensure tests hit the exact authorization layer that previously failed.
2. Use synthetic accounts A and B with varied roles, including support roles and any exceptions.
3. Send requests for profile B using credential A; confirm denial.
4. Confirm valid A → profile A requests still succeed.
5. Check sibling endpoints, export/batch endpoints, and caches.
6. Verify enforcement in backend services, not solely UI/gateway.
7. Confirm error logs do not leak B's contents.
8. Verify regression tests sit in CI with a maintaining owner.

Never mark fixed merely because an `if` check was added to one controller while another endpoint still uses a repository returning full profiles.

### 13.3. Example retention retest with SQL

In a test environment or authorized audit store, compare pre/post metrics:

```sql
SELECT
    COUNT(*) AS overdue_without_exception
FROM personal_event_store
WHERE expires_at < CURRENT_TIMESTAMP
  AND retained_at IS NOT NULL
  AND retention_exception_id IS NULL;
```

Zero is **useful proof yet insufficient everywhere**. Check:

- Which partitions and sources are covered; does data sit in archives/backups?
- Does the job process **newly generated data** and new partitions?
- Do downstream copies still hold data?
- Are `expires_at` and exceptions calculated accurately?
- Can deleted data be resurrected via event replay or improper backup restores?

**Never force all counts to zero** if valid retention exceptions exist; reports must classify retained items by legal basis and usage limits.

### 13.4. When to close vs. reopen?

| Retest result | Handling |
|---|---|
| Post-conditions PASS, full scope, recurrence prevention verified | Propose closure with evidence |
| Patch runs yet out-of-scope data or services remain | Keep open; expand CAPA |
| Risk reduced without fixing root cause | Record progress/interim control; do not mark fully remediated |
| Cannot test due to missing access or logs | Log limitations and build evidence path; never default to PASS |
| Defect recurs post-closure | Reopen or link new finding per policy; investigate governance cause |
| Risk accepted under exception workflow | Record approval authority, expiration, and obligations; never rename to "fixed" |

## 14. Risk acceptance, exceptions, and what cannot be "waived"

Some findings cannot be fixed immediately due to vendor dependencies, infrastructure lifecycles, or business changes. An organization may operate an **authorized risk acceptance process**, but:

- **Risk acceptance cannot erase a mandatory statutory duty** or legalize unlawful processing.
- Must state residual risk to **individuals**, not solely business cost.
- Must specify who holds authority, under which policy, and up to what risk level.
- Must include an **expiration date**, compensating controls, owner, and review milestone.
- Must be reassessed if circumstances change or incidents occur.
- Reports must separate "accepted risk" from "fixed finding."

Example: a partner lacks automated deletion APIs. An exception may establish a **verified manual deletion procedure**, deadline, and monitoring until API integration finishes; this **does not waive** deletion/restriction duties required under applicable rules.

### 14.1. Overdue items and escalation

Track findings by **priority, impact, deadline, and real progress**. An escalation flow may:

1. Remind owners ahead of deadlines per policy.
2. When overdue, require root explanation, interim safeguards, and a justified new date.
3. If prolonged or risk grows, escalate to business owners and security/privacy leads.
4. If active data exposure signs appear, trigger incident response.
5. Where legal or contractual mandates apply, consult competent authority on next steps.
6. Log all deadline extensions or risk acceptances with evidence.

**Do not treat illustrative examples as universal legal SLAs:** internal remediation timelines depend on organizational risk governance, while statutory/contractual deadlines depend on specific obligations and context.

## 15. Managing duplicate findings and systemic impact

One defect can appear across multiple teams:

- Analytics cookies firing early in 5 apps sharing an SDK loader.
- Logs holding tokens across 3 microservices using common middleware.
- Data lake holding overdue records across 20 datasets from one TTL-less template.
- Export APIs leaking cross-tenant data across endpoints due to a flawed auth library.

If every instance is an unlinked finding, owners patch locally without **fixing the shared cause**. Merging all into one single finding, meanwhile, hides per-system scope and accountability.

### 15.1. Parent / child findings structure

- **Parent / systemic finding:** states the shared cause, verified scope, and system-wide CAPA program.
- **Child finding:** details specific conditions at a service/product, data, owner, and evidence needed to retest.
- **Linked incident:** if a real incident triggers, link records without dumping incident forensics into general audit stores.
- **Regression record:** if a closed issue recurs, link the prior finding to evaluate prevention efficacy.

When grouping, ensure **every post-condition is verified**. Closing a parent does not mean every child is done if systems remain untested.

## 16. Tracking metrics for governance and improvement

Metrics reveal **whether controls are healthy or weak**; never reward purely "high closed finding counts."

| Metric | Interpretation | Abuse risk |
|---|---|---|
| Total findings by status and priority | Backlog requiring governance | Counts omit magnitude of impact |
| Overdue findings by risk | Spots severe backlogs | Repeatedly shifting due dates invalidates the metric |
| Time from detection → triage | Initial responsiveness | Speed does not guarantee accurate conclusions |
| Time from verification → fix → closure | CAPA speed and efficiency | Incentivizes premature closure without retests |
| Retest failure rate | Fix quality and acceptance rigor | Analyze defect patterns; avoid punishing honest reporting |
| Reopened rate | Durability of fixes | Distinguish true regressions from scope expansions |
| Repeat findings by root cause | Systemic gaps needing investment | Do not just count services and ignore scale |
| Sufficient vs. missing evidence rate | Audit quality and verifiability | Can inflate paperwork without raising safety |
| Data products with retention / owners | Baseline control coverage | On-paper owners do not guarantee working jobs |
| Turnaround for failed rights requests | Subject experience and risk | Never overrides statutory deadlines |
| Expired exceptions pending review | Risk of indefinite unreviewed acceptance | Examine exceptions carrying real impact |

### 16.1. Querying overdue finding statistics

Example fictional schema: table `privacy_findings` holds priority, owner, due date, and status. Query **without pulling evidence contents**:

```sql
SELECT
    severity,
    COUNT(*) AS overdue_findings
FROM privacy_findings
WHERE due_at < CURRENT_TIMESTAMP
  AND status NOT IN ('closed', 'cancelled')
GROUP BY severity
ORDER BY severity;
```

Conditions must fit the live status model. For instance, a `risk_accepted` finding may still need tracking until expiration; do not drop it from reports merely because active engineering work paused. Separate **original due date** from **extensions** so overdue histories aren't masked.

### 16.2. What should a dashboard display?

A useful dashboard may highlight:

- Open **critical/high** findings, owners, and deadlines.
- Top root-cause categories (auth, retention, vendors, excess data, subject rights).
- Overdue findings and residual risks needing escalation.
- Findings with CAPA implemented yet **pending retest**.
- Reopened findings and linked incidents.
- Audit blind spots: systems lacking inventories, logs, or verification access.
- Issues caught early in design before real data was processed.

Never place subject names, sensitive export URLs, or full logs on broad dashboards. Small-group statistics can still single out individuals; apply granularity reduction and proper access controls.

## 17. Role allocation and verification independence

| Role | Primary responsibilities |
|---|---|
| Product / data-purpose owner | Defines purposes, business risks, resources, and change decisions |
| Technical / system owner | Fixes defects in APIs, DBs, pipelines, IAM, caches, logs, or SDKs |
| Data steward / data owner | Reconciles inventory, classification, retention, sources/copies, accuracy |
| Privacy / DPO or equivalent | Guides privacy, obligations, human impact, DPIAs, and exceptions |
| Security / incident response | Assesses technical threats, containment, evidence preservation, investigations |
| Compliance / legal | Verifies regulations, contracts, notices, and risk acceptance conditions |
| Auditor / independent assessor | Checks criteria, evidence, risk ratings, CAPA quality, and retests |
| Authorized management | Allocates resources, resolves priority conflicts, reviews exceptions and escalations |
| Processor / vendor | Provides evidence, remediation, and confirmations within contract scope |

**The person who coded a fix should not be the sole person confirming it vanished** for significant-risk findings. Organize cross-checks between engineering and QA, privacy, security, or audit based on size and independence needs.

### 17.1. Avoiding conflicts of interest

Auditors must remain objective: consistent criteria, reproducible evidence, and conclusions free from pressure to reduce finding counts. Where assessors directly designed or built the control under audit, arrange an independent reviewer or clearly document the limitation.

**Never blur accountability:** product owners may own residual risk, yet that does not excuse engineering from fixing defects or force auditors to downgrade findings to suit business wishes.

## 18. Integrating findings into development and operations lifecycles

Audit workflows endure only when outputs feed back into **product backlogs, testing, operations, and policies**.

### 18.1. Integration points

1. **Design review:** examine purpose, minimal data, recipients, retention, subject rights pre-build.
2. **Pull requests / code review:** add privacy checklists for APIs, events, SDKs, logs, and caches.
3. **CI/CD:** embed regression tests for closed findings, especially object authorization and deletion.
4. **Data pipeline onboarding:** require purpose/owner/TTL metadata and new-partition tests.
5. **Operations:** monitor overdue data, unrevoked sessions, improper exports, and stalled rights requests.
6. **Vendor reviews:** feed findings into vendor assessments and control-effectiveness checks.
7. **DPIA / PIA:** update risks and safeguards if findings shift assumptions, scale, or rights fulfillment.
8. **Management review:** inspect trends and systemic gaps, not isolated tickets.

### 18.2. Turning a finding into a regression test

Example finding "cache bug leaks profile A to B post-logout" yields a test:

```text
Given:
  A and B are two synthetic accounts in the same application
  A has loaded synthetic profile details and a sensitive dummy file
When:
  A logs out
  B logs in
  An earlier request from A completes late
Then:
  None of A's profile, images, files, or SDK IDs appear in B's session
  B's cache receives no response from A's session
  Logs contain no sensitive details from A
```

Scenarios that produced findings should become **repeatable tests**, never just memos telling developers to "be more careful."

## 19. Practical scenario: auditing marketing data management

**Context:** an e-commerce firm runs ordering, analytics, and email marketing. Privacy requests an assessment of purpose limitation, user choice enforcement, and data deletion upon expiration.

### 19.1. Initial survey

The audit team gathers:

- Purpose catalog and data-usage conditions.
- Data flow maps from web, apps, and event bus to analytics and email platforms.
- Processor contracts and data storage regions.
- SDK configs and tests using synthetic accounts without optional analytics consent.
- Aggregate metrics on TTLs, opt-out counts, and deletion states.
- Access controls and export logs.

**Observation:** a third-party SDK emits device IDs and test events immediately on page load, prior to the app recording user choices per product policy.

### 19.2. Turning the observation into a finding

**Criterion:** optional measurement flows activate only after meeting processing conditions defined by the organization.

**Condition:** in 8/8 runs using clean browser profiles and synthetic accounts, the analytics endpoint received events prior to choice confirmation.

**Evidence:** redacted network traces, build version, SDK config, and policy docs; test data held no real IDs.

**Risk:** behavioral data may be processed outside applicable conditions, depriving users of collection control per notices. Legal/Privacy must confirm statutory obligations by jurisdiction and real processing scope.

**Undetermined scope:** unclear whether the SDK shares the same config on mobile apps or other pages; expand checks before asserting whole-system non-compliance.

**Priority:** tentatively high if personal/identifying data transmits at notable scale; competent authority confirms post-assessment.

### 19.3. Proposed CAPA

- **Containment:** pause the SDK on risky pages or reconfigure to halt pre-condition collection.
- **Correction:** identify received data IDs, recipients, and handling of relevant records per actual basis/scope.
- **Corrective action:** enforce a policy gate before the SDK loader; split analytics and marketing purposes; govern scripts and event pipelines.
- **Preventive action:** add clean-browser tests covering decline/accept/withdraw states, inspecting network traffic and SDKs pre-release.
- **Owners:** Product owns choice flow, Web Engineering owns the gate, Vendor Management coordinates with vendor, Privacy reviews conditions.
- **Closure gates:** pass tests across listed platforms; zero optional events sent in disallowed states; reconcile collected data and log results.

### 19.4. Retest

Verifiers check:

1. Clean browsers/devices in unchosen and declined states.
2. Zero optional analytics requests before conditions pass.
3. Upon consenting to a specific purpose, only approved SDKs/events run.
4. Upon withdrawal, relevant collection channels halt and copies/partners are handled per workflow.
5. Reloads, new tabs, separate sessions, and supported browsers never wrongly re-trigger the SDK.
6. Monitoring and regression tests handed off with an accountable owner.

**If only the banner UI changed while network traces still show events firing**, the finding **fails closure eligibility**.

### 19.5. A second finding emerges

While expanding checks, auditors find the analytics vendor retains granular records past the approved retention schedule. This is a **separate or linked finding**, because its criterion, cause, owner, and closure criteria differ from the pre-consent SDK trigger bug. Never merge both into "fixed the banner, all done."

## 20. Common pitfalls

| Pitfall | Better practice |
|---|---|
| Logging a finding the instant something "looks odd" | Verify criteria, condition, and evidence; log as observation if unclear |
| Writing only "violates GDPR/law" | Specify scope, active requirements, and verify with competent leads |
| Rating severity solely by record count | Weigh sensitivity, harms, reachability, subjects, and persistence |
| Capturing real user profiles as evidence | Use synthetic fixtures, aggregates, redacted proof, and restricted vaults |
| Interviewing owners and granting PASS | Combine inspection, sampling, reperformance, and live reconciliation |
| Sampling only failures and concluding total failure | Document sampling method and permitted inference bounds |
| Assigning findings to "everyone" | Assign accountable owner, implementer, verifier, and deadlines |
| Deleting backlogged data without fixing pipelines | Fix root cause, add tests, and monitor recurrence |
| Marking closed on PR merge | Require post-condition retesting and target-environment proof |
| Calling risk accepted "remediated" | Track exceptions separately with authority, deadlines, compensating controls, residual risk |
| Downgrading severity after partial containment | Preserve historical impact; separate initial vs. residual risk |
| Waiting for audit meetings during severe exposures | Trigger incident response and containment per workflow |
| Checking only one service in deletion flows | Reconcile sources, copies, indexes, logs, backups, and processors in scope |
| Treating "no evidence found" as "no issue" | Record missing telemetry/audit access; treat blind spots as material limits |
| Driving KPIs on closed counts and punishing reporters | Track control quality, recurrence rates, and real risks |
| Forgetting to purge audit evidence | Apply dedicated retention and access limits to evidence stores; avoid permanent PII copies |

## 21. Checklist for auditors and owners

- [ ] Objectives, audit period, systems, data, recipients, and scope limits defined.
- [ ] Criteria carry sources, versions, and confirmations; no unverified legal citations.
- [ ] Inventory and data flow diagrams include copies, SDKs, vendors, logs, and backups.
- [ ] Evidence collected under minimization; real data protected with owners and TTLs.
- [ ] Sampling plans state methods, population, timeframe, and conclusion bounds.
- [ ] Every finding separates criteria, condition, evidence, scope, effect, and verified cause/hypothesis.
- [ ] Priorities weigh harm to individuals, scale, sensitivity, accessibility, and recurrence risk.
- [ ] High-risk ongoing findings routed to incident response or containment as needed.
- [ ] Accountable owner assigned with CAPA covering containment, correction, and corrective/preventive actions.
- [ ] Deadlines, checkpoints, dependencies, interim plans, and overdue escalations defined.
- [ ] Closure gates written before remediation with measurable post-conditions and independent evidence.
- [ ] Retests examine sibling branches, downstream copies, late-arriving events, and recurrence.
- [ ] Failed retests trigger reopening/escalation, never forced closed on "deployed" claims.
- [ ] Exceptions/risk acceptances hold authority, rationale, expiration, and never replace mandatory duties.
- [ ] Duplicate or systemic findings linked parent/child without erasing per-system test scope.
- [ ] Trackers hide personal data and enforce access controls and evidence lifecycles.
- [ ] Conclusions linked back to DPIA/PIA, subject rights, purposes, sharing, and retention updates.
- [ ] Regression tests and continuous monitoring embedded to block recurrence.

## 22. Self-check

**Question 1.** An auditor sees a database with 200 tables and logs a finding "fails collection minimization" solely due to table count. Is that conclusion sufficient?

**Hint:** No. Need criteria, data categories, purposes, scope, retention, recipients, and proof of unneeded fields. Table count alone does not prove over-collection.

**Question 2.** A finding states "improve security" with no evidence or owner. What must be added?

**Hint:** Criteria, actual condition, verifiable evidence, scope, individual risk, root-cause hypothesis, owner, CAPA, milestones, and closure criteria.

**Question 3.** A cross-tenant API bug was patched in a PR, yet the auditor hasn't retested. Should the finding close?

**Hint:** No. Must verify live endpoints/flows, valid and invalid permissions, caches, regression tests, and deployed build proof.

**Question 4.** A personal-data bucket is publicly exposed. Should notification wait until the audit ends to avoid disrupting the schedule?

**Hint:** No. Trigger response/containment per procedure, preserve evidence safely, and coordinate privacy/legal regarding potential personal data breaches.

**Question 5.** An auditor inspects 15 records sampled specifically for being overdue, and all 15 fail. Can they conclude 100% of company data is overdue?

**Hint:** No. That is condition-filtered sampling; define population and sampling design before extrapolating. Report 15/15 sampled cases failed and recommend broader checks.

**Question 6.** An owner deletes 10,000 overdue records and asks to close the finding, while systems still spin up new partitions without TTLs. Should it close?

**Hint:** Not yet. Current state was partially fixed, yet root cause persists; fix the pipeline, add tests, and prove handling on new data.

**Question 7.** Business says "accept risk" to skip fixing a mandatory legal requirement. What is the audit conclusion?

**Hint:** Internal risk acceptance never erases statutory duties. Engage legal/privacy and competent authorities to handle it; never close as remediated.

**Question 8.** A vendor replies "deleted" with no scope confirmation or agreed evidence. Does the finding qualify to close?

**Hint:** Check contracts and risk tier; usually requires scoped confirmation and checks—never treat a generic email as complete proof.

**Question 9.** A closed finding recurs three months later. What should happen?

**Hint:** Reopen or open a linked finding per procedure, investigate systemic causes, review CAPA efficacy, expand scope, and escalate severity by actual risk.

**Question 10.** Why must audit logs and evidence vaults be governed like identifiable data?

**Hint:** They often hold actors, profile IDs, timestamps, and access contexts linkable to individuals. Protect access, purpose, retention, integrity, and justified deletion.

### Key takeaways

**Finding detection and management** is a verification loop: **clear criteria → live observation → minimal evidence → risk assessment → accountable owner → root-cause remediation → independent retest → close or reopen by outcome**. For privacy, good findings go beyond technical defects to clarify **whose data, for what purpose, where, for how long, and what risk faces individuals**. Remediation matters only when **the state is fixed, causes are addressed, and recurrence detectors exist**, all while the audit itself creates zero new privacy risk.
