# Determining Emergency Status with Incomplete Data

In the opening minutes of a service incident, information is routinely **incomplete, delayed, or conflicting**. Dashboards may lose telemetry precisely in the failing region; customers report being unable to pay while HTTP 5xx stays low; a job miswrote several records yet how many users are impacted remains unknown. Waiting for "complete proof" before declaring an emergency risks missing the window to halt damage. Conversely, treating every unclear signal as top-tier crisis misallocates on-call capacity, fuels alert fatigue, and encourages hasty changes.

This lesson belongs to the **Severity and Prioritization** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. Its goal is practicing **responsible decision-making under incomplete information**: early detection and declaration, provisional impact classification, prioritizing verification and mitigation, establishing Incident Command, transparent communication, verifying recovery, and improving runbooks via blameless postmortems.

> **Core Principle:** Missing metrics **do not mean zero impact**; yet a severe hypothesis is **not yet a realized consequence**. Record separately **what is observed**, **what is reasonably inferred**, **what is unknown**, and **what action must happen before it is too late**.

The `SEV1–SEV4` and `P0–P3` scales here illustrate classification reasoning only—they are not mandatory standards. Incident declaration thresholds, decision authority, response deadlines, data handling, and notification obligations must follow organizational policy.

## 1. Why Initial Information Is Never Perfect

### 1.1. Multiple System Layers Observe the Same Incident at Different Times

A user journey may cross devices, networks, CDNs, gateways, APIs, queues, databases, and third parties. Each layer has different telemetry:

| Signal | What Can Be Known | What **Should Not** Be Inferred |
|---|---|---|
| CPU or unhealthy pod count | Technical component has an anomaly | All users lost service |
| HTTP 5xx at API | A batch of requests failed | Unique affected users equals 5xx count |
| Sudden request rate drop | Traffic dropped or measurement failed | Zero failed requests means service is healthy |
| Synthetic checkout failure | One script at one vantage point failed | All customers cannot pay |
| Customer complaints | Signs of real-experience impact | Entire region or all tenants are failing |
| Audit shows permission change | Data access scope may have changed | External parties definitely downloaded data |
| Reconciliation finds balance mismatch | Invariant breach on checked sample | All transactions are wrong, or only those records are wrong |

Information may be **sufficient to start response** while **insufficient to conclude final scope**. Processes must support both: acting in time and continuing to gather evidence.

### 1.2. Distinguishing Four Concepts

| Concept | Primary Question | Example |
|---|---|---|
| **Signal** | What did the system or a person observe? | Alert for rising timeouts or report that one tenant cannot log in |
| **Suspected incident** | Is there credible reason user journeys/data are impacted? | Login synthetic fails concurrently with a customer report |
| **Emergency** | Must we mobilize or contain now to prevent severe harm? | Job overwriting data with uncertain backups; secret access open |
| **Severity (SEV)** | How serious is the incident's impact per policy? | **Provisional** SEV2, to review once affected user count is verified |

An incident **can require urgent action even when severity is still uncertain**. Emergency status is an operational decision driven by risk and remaining time; severity describes assessed impact. Similarly, incidents that were severe earlier may no longer need P0 actions once the harm source is blocked.

### 1.3. Two Opposing Decision Errors

**Underestimating due to missing evidence:** A dashboard loses logs in an outage region; with no fresh error data, on-call concludes "0% errors". Ignoring it turns lost visibility into false proof of safety.

**Overestimating by confusing projection with reality:** A 0.5% canary is failing and about to expand. The team writes "100% of users lost service" even before rollout expands. Accuracy requires logging **0.5% traffic in canary, real harm still measuring**, alongside **spread risk and urgent request to stop rollout**.

Both errors are avoided by keeping **observed impact** and **projected risk** in separate fields.

## 2. Minimum Information Set for Initial Decisions

You do not need root cause to declare an incident. Start with a "minimum record" covering:

1. **Symptom:** What happened, signal source, timestamp, screenshot/correlation ID, or verifiable report.
2. **Journey / asset:** Login, checkout, reconciliation, system of record, permissions, safety component; if unclear, write "identifying".
3. **Plausible consequences:** What users cannot do, where outcomes may be wrong, which data risks loss/exposure.
4. **Known and unknown scope:** Regions, tenants, users, transactions, systems; never put `0` in unmeasured fields.
5. **Decision deadline:** What worsens if delayed 5–15 minutes, when jobs rerun, what business cutoff approaches.
6. **Decision maker and next action:** On-call/IC, hypothesis verifier, safe containment step, next update time.

Internal example:

> "09:06 ICT: Synthetic checkout in East failed 3 times consecutively; Customer A reported incomplete orders. Global dashboard shows no 5xx rise yet, but East telemetry lags 8 minutes. **Known:** at least one journey failing and an observability gap. **Unknown:** user/tenant counts, whether duplicate charges occurred. **Next:** IC declares provisional incident; on-call runs independent end-to-end check, payment owner reconciles orders, review checkpoint 09:11."

From here the team can already act without waiting for complete statistics.

### 2.1. Recording Three Layers of Evidence

| Layer | What to Record | Example Phrasing |
|---|---|---|
| **Observed / confirmed** | Direct measurements or credible proof with source/time | "Synthetic checkout failed at 2 East vantage points at 09:06" |
| **Reasoned hypothesis** | Model linking signal to harm, noting unverified premises | "Possible payment gateway error; requires trace and reconciliation" |
| **Unknown / insufficient visibility** | Denominator, unmeasured cohorts, log limits, checks needed | "Unknown whether transactions were charged or timed out client-side" |

A hypothesis must have **a test that can refute or confirm it**, not merely someone who believes it. "All customers are failing" does not belong in confirmed impact based on one synthetic check.

### 2.2. Use Proper Units—Never Fabricate Precision

Separate:

- **Request-level:** 5xx counts, timeouts, queue depth, failed events.
- **Journey-level:** Eligible user attempts that failed, breached deadline, or returned wrong outcomes.
- **User/customer-level:** Unique users, tenants, partners, regions confirmed affected.
- **Data-level:** Suspected wrong transactions, potentially lost records, sensitive data potentially exposed.

If you only have request counts, say "220 request timeouts", **not** "220 customers cannot use the service". If telemetry dropped, estimates must carry **source, assumptions, range, and error margin**.

## 3. Recognizing When Missing Data Still Demands Urgent Action

### 3.1. Focus on Consequences of Failing to Act in Time

Ask three questions in parallel:

- **Is potential harm large or hard to reverse?** Origin data loss, wrong money, sensitive exposure, safety risk, essential journey outage.
- **How wide is the harm-prevention window?** Job about to rerun, rollout ramping traffic, token still active, ledger closing in minutes, replication about to propagate faults.
- **Is there an authorized, sufficiently safe harm-reduction step?** Halt rollout, isolate corrupt writes, revoke invalid access, shift traffic to a tested backup path.

If potential harm is high and the decision window is short, **escalate early with transparent confidence**. Even so, risky actions must still be reviewed: overwriting production databases or deleting logs to "clean up" can cause worse harm.

### 3.2. Signals Requiring Specialized Escalation

| Initial Signal | Why Urgent Despite Incomplete Numbers | Who Should Join |
|---|---|---|
| Potential **irreversible data loss** with job still writing/deleting | Each run can destroy more recovery sources | IC, data owner, DBA/storage team |
| Potential **sensitive data exposure** or broad-scope token | Revoking access can prevent further exposure | Security team and legal lead where appropriate |
| **Wrong money, wrong permissions, or critical business error** | Harm can spread via events/reconciliation even from a few records | Business owner, data owner, on-call |
| **One region/tenant loses an essential journey** | Global rate can hide near-total outage for that cohort | IC, service owner, customer support |
| **Business deadline imminent** with no safe workaround | Post-deadline recovery may not undo missed obligation | Business owner, IC, execution team |
| **Canary/rollout about to scale** with confirmed errors | Blast radius can balloon rapidly unless halted | Release owner, on-call, IC |
| **Telemetry lost in the failing area** alongside independent evidence | "0 errors" metric may mean "0 data" | Observability owner, on-call, and ingress team |

**Note:** These signals suggest **urgent declaration or escalation**, not that all default to SEV1. Classification depends on policy and grounded evidence at decision time.

### 3.3. Rapid Decision Matrix

| Consequence if Hypothesis Holds | Wide Action Window, Reversible | Short Window, Harm Can Grow / Irreversible |
|---|---|---|
| **Minor consequence, localized impact** | Gather more evidence per on-call schedule, assign owner | Prioritize small action; consider alerting service owner |
| **Significant consequence** | Open provisional incident, boost measurement, prepare mitigation | Mobilize IC/specialists, pick safe harm-reduction step now |
| **Exceptionally severe consequence** | Escalate and classify conservatively; gather evidence in parallel | Urgent escalation; prioritize blocking harm and preserving evidence |

This matrix **does not measure probability** and does not replace safety, data, or security rules. In practice, each organization defines consequences, thresholds, authority, and permitted actions per scenario.

## 4. Assigning Provisional Severity Without Turning Guesses into Fact

### 4.1. What Is Provisional Severity?

**Provisional severity** is a classification made from credible evidence and risk **at a point in time**, with an accountable owner and re-evaluation criteria. It enables mobilizing resources before investigation finishes.

A record should include:

| Field | Meaning | Example |
|---|---|---|
| `severity_provisional` | Current level per policy | `SEV2` |
| `confidence` | Certainty of impact assessment | `low/medium/high` |
| `confirmed_impact` | Proven occurrences | 3 synthetic requests failed, 1 verified complaint |
| `potential_impact` | Harm possible if hypothesis holds | One region/tenant may be unable to use checkout |
| `open_questions` | Gaps affecting decisions | User count unknown; whether funds were captured unknown |
| `decision_owner` | Authorized confirmer | Incident Commander |
| `next_review_at` | Revisit time when new evidence arrives | 09:15 ICT |
| `escalation_condition` | Trigger forcing upgrade or specialist invite | Wrong money, data loss, or cross-region spread |

`confidence` should attach to **the type of conclusion**. For example: "high confidence on misconfigured permissions" yet "low confidence on count of accessors"—never lump all uncertainty into one bucket and treat all parts equally.

### 4.2. Do Not Fix Severity via an Averaging Formula

A formula like "30% availability + 30% latency + 40% user count" misleads because a single exposed sensitive record already carries severe consequences. Instead:

1. Find **the most serious consequence with reasonable evidence** per organizational criteria.
2. Flag **unconfirmed** items and data gaps preventing conclusions.
3. Open **exception** paths for data loss/corruption/exposure, safety, obligations, and critical cohorts.
4. Have **the authorized person** set provisional severity with **rationale**—never pick the highest level just to get attention.
5. Define **when** to upgrade/downgrade and preserve history alongside peak severity.

This differs from assuming every worst-case scenario is happening right now. You can simultaneously say: "Provisional SEV2 from journey disruption evidence" and "financial data risk not ruled out; will upgrade/escalate if reconciliation confirms."

### 4.3. Severity Differs from Priority Under Incomplete Data

**Action priority** typically hinges on the hazard of **delay**, whereas severity reflects incident impact. Examples:

- Canary at 1% traffic, confirmed errors not yet spread: severity matches current impact; **P0 stop rollout** if about to go global.
- Suspected corrupt writes in a small group, job about to rerun: provisional severity per consequence, **P0 priority to inspect and safely block job**.
- High CPU alert with no user or data impact yet: may not qualify as high-severity incident, yet still warrants checking ahead of peak load.

Never infer SLA response times from `P0` or `SEV2` labels; organizational policy sets them.

### 4.4. Evidence-Based Upgrade/Downgrade Rules

**Upgrade** when wider scope, data/safety harm, workaround failure, loss of containment, or shorter business deadlines emerge.

**Downgrade** when reliable evidence shows scope/consequences are lower than feared and the harm path is contained; never downgrade simply because a dashboard stopped updating or a rollback started.

**Preserve peak severity** once stabilized. Never rewrite the timeline to make initial calls look "always right"; postmortems need to know what information existed at each moment.

## 5. Time-Boxed Triage

### 5.1. Structuring Iterative Assessments Instead of Waiting for One Big Verdict

Illustrative cadence for high-risk journeys (not a universal time commitment):

| Phase | Target to Achieve | Do Not Wait For |
|---|---|---|
| **Upon credible signal** | On-call verifies signal, spots potentially large consequence types, alerts IC/specialists as needed | Root cause, complete denominators, all customer reports |
| **Initial triage round** | Log minimum incident record, assign owners, provisional severity, safe action, update time | Perfect numbers or detailed cause report |
| **Next verification round** | Raise coverage with independent sources, check impact/data, assess mitigation effectiveness | Postmortem or long-term design fixes |
| **After stabilization** | Check residual consequences, verify recovery criteria, hand off improvements | Keeping emergency incident open indefinitely once urgent harm stops |

Specific milestones must be set by service runbooks; for data loss or safety risks, **stopping harm may need to happen immediately** without waiting for a timer.

### 5.2. Parallelizing Work in Incident Command

One person should not simultaneously hunt logs, decide rollbacks, draft communications, and investigate data.

| Role | Duties Under Incomplete Data |
|---|---|
| **Incident Commander (IC)** | Maintain big picture; log provisional calls, update cadence, owners, escalation triggers, recovery criteria |
| **Technical lead / on-call** | Isolate fault, propose safe containment, verify deployments and technical impact |
| **Observability / impact lead** | Define denominators, slice regions/tenants, check missing telemetry, aggregate user evidence |
| **Data / business lead** | Verify consequences, business deadlines, transaction invariants, residual impact |
| **Security / privacy lead** | Handle suspected exposure and sensitive evidence per dedicated workflow when needed |
| **Communications / scribe** | Log timeline, decisions, unknowns, and audience-appropriate updates |

A small team can combine roles, yet must name **who decides** and who gathers evidence. The IC coordinates, rather than executing every command personally.

### 5.3. Tie Verification Deadlines to Cost of Delay

Instead of "check again in 30 minutes" out of habit, ask:

- If the job reruns in 4 minutes, can safe blocking/cancellation finish **before then**?
- If a partner obligation expires in 10 minutes, who confirms the fallback path and receipt **before cutoff**?
- If faulty permissions may still be open, who revokes/narrows access and preserves audits per process **right now**?
- If a network fault drops telemetry, which independent check verifies in minutes instead of waiting for exporters to return?

Verification windows must follow **the business and risk clock**, not merely dashboard refresh cycles.

## 6. When Observability Fails: Adding Independent Evidence

### 6.1. Check the Health of Measurement Itself

Before concluding "no impact", verify:

- **Freshness:** When did the newest metric/log/event arrive?
- **Volume:** Did sample counts drop due to real traffic drop or broken exporters/collectors?
- **Coverage:** Which regions, tenants, mobile/web, canaries, and edge paths are measured?
- **Sampling:** Is it recording only successes, 1% traces, or dropping timeouts?
- **Definition:** Does the metric count HTTP requests, business actions, sessions, or unique users?
- **Clock alignment:** Do clocks/windows differ in timezone, timestamps, or ingestion lag?

For instance, East region metrics show `0 errors` while `request_count` is also 0, yet synthetic access fails. You cannot infer a 0% error rate; error rate is **undefined due to zero denominator**. Record "insufficient data to compute" and switch to independent sources.

### 6.2. Verification Pairs for Common Suspicions

| Suspicion | Primary Evidence | Independent Evidence to Seek |
|---|---|---|
| Login unavailable | Gateway timeouts / 5xx | Synthetic login, client RUM, customer support |
| Checkout incomplete | API errors or rising latency | Business events, order confirmation rate, payment reconciliation |
| Queue backed up | Queue depth rising | Backlog age, last job status, and downstream logs |
| Data lost | Records missing from database | Event logs, pre-error backups, ID checks in another system of record |
| Data corrupt | Invariant and reconciliation checks | Independent vouchers/sources, transaction ID sets |
| Potential exposure | Improper permission config | Controlled permission test, access audits, open-window verification |
| Canary may spread | Flag / rollout plan | Live traffic samples, release controller, alerts in new cohorts |

Two dashboards reading from **the same broken exporter** are not truly two independent sources. Prefer cross-checking user-side measurements, business sources, and infrastructure with distinct collection paths.

### 6.3. Prioritizing Checks: Pick Ones That Change Decisions

When data is scarce, do not test every hypothesis at equal priority. Pick checks answering one of three questions:

1. **Must we stop harm now?** e.g., Is the job really corrupting production data or only alerting in staging?
2. **Must we bring in more roles?** e.g., Does the file hold sensitive info and is the misconfigured path actually readable?
3. **Must we upgrade/downgrade severity?** e.g., Is an entire region down or one minor endpoint; is money wrong or just client retries?

Checks need **an owner, deadline, and pass/fail criteria**. Checks that only trace distant root causes without altering urgent choices can wait until safe mitigation is in place.

### 6.4. Pseudocode for Checking Metric Completeness

```text
if newest_sample_age > freshness_limit:
    observation_status = "stale"
else if eligible_sample_count == 0:
    observation_status = "no_sample"
else if coverage_missing_critical_region:
    observation_status = "partial"
else:
    observation_status = "usable"

if observation_status != "usable":
    do_not_infer_zero_user_impact()
    request_independent_business_and_synthetic_checks()
    record_unknown_scope_and_next_review()
```

This pseudocode illustrates **classifying observation quality before trusting error rates**—not a severity formula or production configuration.

## 7. Choosing Early Containment Without Causing a Second Incident

### 7.1. Balancing Risk of Inaction Against Risk of Wrong Action

| Measure to Consider | Suitable When | Risks to Control |
|---|---|---|
| **Halt rollout / feature flag** | New version causing errors, blast radius about to grow | Flag may affect other flows; verify traffic state after halting |
| **Isolate job or pause writes** | Signs of ongoing wrong writes / deletion | Stopping at the wrong place can drop active transactions or build backlog |
| **Fail over to backup region/channel** | Primary unusable, backup tested and data consistent | Failover can cause split-brain, duplicate transactions, or lose latest changes |
| **Narrow permissions / revoke secrets** | Risk of unauthorized data access | May disrupt services using tokens; requires security plan |
| **Roll back application** | Credibly linked to recent deploy | Code rollback does not fix already corrupt data; migrations may be incompatible |
| **Heightened observation** | Signal ambiguous, current risk low, ample verification window | Unsuitable when facing hard-to-reverse harm |

**Never overwrite production databases from backups simply on suspicion of wrong data**, nor delete logs/audits to "clean up" errors. Actions with data or security consequences require runbook compliance and proper approvals.

### 7.2. Defining Safety Conditions Before Acting

A mitigation decision should record:

- **Purpose:** What ongoing occurrence are we stopping?
- **Trigger condition:** Which evidence or credible suspicion justifies acting?
- **Authorized executor:** On-call / IC / data owner / security?
- **Side effects:** Will it disrupt users, drop writes, alter permissions, or create duplicates?
- **Rollback / recovery plan:** How to revert if the step fails?
- **Post-action verification:** Which metric, synthetic, transaction ID, or audit proves harm fell?
- **Re-evaluation checkpoint:** If results stay unclear after a suitable window, who decides next?

A command succeeding **does not equal effective mitigation**. Verify at user and business-data boundaries.

## 8. Communicating Before Conclusions Are Possible

### 8.1. Good Communication Does Not Require Every Answer

In an emergency, stakeholders need **what is confirmed, what is unknown, and what the team is doing**. Avoid two extremes: staying silent waiting for full data, or publishing hypotheses as fact.

An internal update should include:

1. **State and time:** Investigating / mitigating / verifying recovery.
2. **Confirmed impact:** Phrased in user terms, not just hosts/services.
3. **Scope under investigation:** Separate risk from fact; state missing data.
4. **Provisional classification and confidence:** Decision maker, re-evaluation criteria.
5. **Actions and owners:** What harm is being stopped or checked.
6. **Next update checkpoint:** Per agreed incident cadence or nearest decision point.

### 8.2. Internal Update Example

> **09:12 ICT — Investigating East Region Checkout Incident**
>
> - **Confirmed:** 2 checkout synthetic points failing; one verified customer report.
> - **Unknown:** Affected user/tenant count; East telemetry lagging 8 minutes; payment state of timed-out transactions.
> - **Credible risk:** Critical payment journey may be disrupted; no evidence of duplicate charges yet.
> - **Severity:** **Provisional** SEV2 per illustrative criteria; IC will reassess once impact is verified.
> - **Actions:** On-call blocking new rollout and checking payment path; payment owner reconciling suspect transactions.
> - **Next checkpoint:** 09:17 ICT or sooner if wrong money, regional spread, or loss of containment is found.

The `SEV2` label here is an **illustrative assumption**. Do not copy it blindly to every similar incident; your organization's criteria may differ.

### 8.3. External Update Example

> "We are investigating an issue where some customers may experience difficulties completing checkout. We have confirmed failed attempts and are determining the affected scope. Engineering is applying mitigation measures and verifying transaction statuses. We will provide another update once verified information is available."

Never say "all transactions are safe" before reconciling; nor declare "data was exposed" from an unverified permission change. When sensitive data or legal obligations may be involved, use authorized channels and approval workflows.

### 8.4. Wording Rules to Express Certainty Accurately

| Instead of | Write |
|---|---|
| "No customers affected" when telemetry is lost | "Affected customer count undetermined; checking independent sources" |
| "Data was stolen" when public permissions are first spotted | "Unauthorized access capability detected; investigating evidence of actual access" |
| "Incident resolved" right after hitting rollback | "Rollback executed; verifying user journeys and data after the change" |
| "100% of users will fail" because canary has issues | "Confirmed errors on canary; if rollout continues, scope risks expanding" |
| "Only one customer so impact is low" | "Assessing actual consequences and journey criticality for this customer" |

## 9. Decision Workflow and Continuous Re-Evaluation

```mermaid
flowchart TD
    A["Receive abnormal signal"] --> B["Verify source, journey, and timestamp"]
    B --> C{"Signs of major harm or short harm-prevention window?"}
    C -->|"Yes / credible suspicion"| D["Escalate IC and specialized roles"]
    C -->|"Not substantiated"| E["Time-boxed triage with owner"]
    D --> F["Declare provisional SEV; choose safe containment"]
    E --> F
    F --> G["Record confirmed / potential / unknown"]
    G --> H["Check telemetry and independent sources"]
    H --> I["Mitigate; verify user journey and data"]
    I --> J{"New evidence or rising risk?"}
    J -->|"Yes"| K["IC updates severity, priority, comms"]
    K --> G
    J -->|"No"| L{"Recovery criteria verified?"}
    L -->|"No"| G
    L -->|"Met"| M["Confirm state, preserve peak severity, hand off to postmortem"]
```

The crucial element is **the re-evaluation loop**: never assign severity once and forget it, nor leave provisional status open indefinitely once new evidence arrives.

### 9.1. Minimum Decision Log

Example across three timestamps in an incident:

| Time | New Evidence | Decision | Unknowns |
|---|---|---|---|
| 09:05 | Synthetic failed; East exporter lagging | Declare provisional incident, assign on-call check, invite IC | User scope, payment status |
| 09:11 | Confirmed 20% of regional checkout attempts failing; rollback started | IC confirms SEV per policy, announces regional scope, continues mitigation | Whether any transactions had wrong amounts |
| 09:21 | Checkout succeeding again; reconciliation spots pending orders | Shift to verifying business recovery; preserve peak severity history | Whether pending orders were charged |

This table illustrates sequence only—it does not prescribe fixed minute intervals or SEV levels. Every decision must tie to **evidence available at that timestamp**, never retroactively edited to fit the final conclusion.

## 10. Six Practice Scenarios When Initial Data Is Insufficient

### Scenario A — Blank Dashboard, Customers Report Outage

Region A suddenly shows zero new requests on the dashboard, making chart error rate `0%`. Two Region A customers report unable to log in; synthetics also fail.

**Known:** Measurement source may be lost; independent evidence of login journey failure exists.

**Unknown:** User and tenant counts; whether the app fails before requests reach backend.

**Initial decision:** Do not use `0%` to lower severity; open incident based on credible consequences, record provisional level, inspect ingress/edge and Region A network. If Region A serves critical groups, assess escalation per policy.

**Next verification:** Multi-point synthetics, edge metrics, RUM, support channels; when traffic returns, measure login success **inside Region A**, not just globally.

### Scenario B — Job Deleting Data, Unknown if Backups Restore

A cleanup job starts deleting records out of scope. Only 9 lost records have been spotted; the job keeps running, and backups have never been restore-tested.

**Known:** Signs of erroneous deletion and active harm path.

**Unknown:** Total records, recoverability, downstream impact.

**Initial decision:** **Urgent data escalation**; IC/DBA assess safe job halt, protect copies and logs usable for recovery. Provisional severity per risk and data type—do not auto-lower because "only 9 records".

**Next verification:** Deleted IDs, job scope, pre-incident origins/backups, isolated restore test, and reconciliation. Never overwrite production without a plan.

### Scenario C — Canary Failing While Auto-Rollout Is About to Expand

Canary takes only 0.5% traffic with rising timeouts, yet the controller will ramp to 100% in 4 minutes.

**Known:** Errors on canary and imminent rollout expansion schedule.

**Unknown:** Whether errors reproduce across all regions/devices upon expansion.

**Initial decision:** Current impact measured on canary; **urgent rollout-halt priority** can be very high. Never report "100% of users lost service". Assign release owner to verify traffic expansion actually stopped.

**Next verification:** Canary journey outcome after rollback or isolation, affected users, safe criteria to redeploy.

### Scenario D — One Partner Misses Report Before Cutoff

System serves hundreds of partners; only one partner reports not receiving its reconciliation file. Business deadline is in 12 minutes, confirmed by business owner. Export API returned `202 Accepted`.

**Known:** Recipient has not confirmed file, while API only proves request ingestion.

**Unknown:** Whether job finished, file is accurate, or delivery channel failed.

**Initial decision:** Open urgent triage based on **deadline-miss consequence**, prioritizing proving receipt or switching to an approved backup path; IC classifies per policy rather than small partner count.

**Next verification:** Async processing outcome, checksum/record count, partner receipt, duplicate-send risk, and accuracy.

### Scenario E — Wrong Read Permissions, Audits Show No Access Yet

An object containing sensitive info was publicly readable due to misconfiguration for 15 minutes. Audit logs cover only the last 10 minutes, recording zero downloads in that window.

**Known:** Unauthorized read path existed; logs do not cover the full window.

**Unknown:** Whether anyone accessed it in the first 5 minutes, or whether copies exist on CDNs/proxies.

**Initial decision:** **Immediate security escalation**, revoke permissions per runbook, preserve evidence; assess provisional severity per sensitivity and policy. Never write "stolen", nor write "nobody viewed it".

**Next verification:** Audits across access paths, data classification, tokens/caches, exposure potential, and notification requirements decided by authorized teams.

### Scenario F — CPU Alert Only, No User Consequences Observed Yet

One pod of the recommendation service hits 95% CPU for 2 minutes, while request latency, synthetics, purchase journey performance, and data stay normal; auto-scaling is adding capacity, with no safety threshold about to breach.

**Known:** Resource anomaly exists; no evidence of user-journey degradation yet.

**Unknown:** Whether a low-traffic cohort is masked by averages, or whether scaling works effectively.

**Initial decision:** Check per on-call and set monitoring checkpoint; do not auto-trigger SEV1 solely for high CPU. If cohort errors or near-term resource exhaustion appear, re-evaluate priority and emergency status.

**Next verification:** Capacity, sliced latency, SLO/error budget, scaling state, and appropriate alert thresholds.

These six examples show **missing data is no reason to stop acting**, yet actions must match **evidence, consequences, and harm-prevention windows**—not mere gut urgency.

## 11. Runbook and Provisional Decision Record Template

### 11.1. Fields to Standardize

The YAML example below is a **logging template** for training, not an active config file or mandatory policy:

```yaml
incident_id: INC-UNKNOWN-IMPACT-EXAMPLE
service: checkout
state: investigating
severity:
  current: SEV2
  provisional: true
  peak_observed: SEV2
  decision_owner: incident-commander
  confidence: low
observations:
  - "09:06 ICT: synthetic checkout failed at 2 East points"
  - "09:07 ICT: one verified user report"
telemetry:
  source: regional-checkout-dashboard
  freshness: "8 minutes lag"
  coverage: partial
confirmed_impact:
  journey: checkout
  users_unique: unknown
  tenants: unknown
  regions: ["East - synthetic verified failure"]
potential_impact:
  description: "East region checkout may be degraded"
  evidence: "Synthetic failure and metric gap"
critical_unknowns:
  - "Were transactions charged while orders stayed unconfirmed?"
  - "How many unique users are affected?"
actions:
  - owner: checkout-oncall
    task: "Run end-to-end check and roll back if criteria met"
    verification: "Journey success and rollout state"
  - owner: payment-owner
    task: "Reconcile transaction IDs in suspect window"
    verification: "No unaddressed duplicate charges or lost states"
next_review_at: "09:17 ICT"
escalate_if:
  - "Wrong money or unrecoverable data loss detected"
  - "Errors spread to other regions or tenants"
  - "No safe mitigation options remain"
```

In practice, record **exact timestamps, timezone, evidence IDs, updater, and access permissions**, without putting sensitive data or live tokens into general records. `users_unique: unknown` deliberately avoids `0`.

### 11.2. Success Criteria for the Next Verification Round

Every open hypothesis must pair with **a check method and outcomes that alter decisions**:

| Unknown | Check Method | If Confirmed Harmful | If Refuted with Good Evidence |
|---|---|---|---|
| Did checkout double-charge? | Reconcile transaction IDs from independent source | Escalate data/business owners; contain corrupt write path | Narrow correctness scope, still handle timeouts |
| Is East region in total outage? | Synthetics, RUM, edge, and eligible journeys | Upgrade/hold severity per regional impact | Revisit scope, verify unmeasured parts |
| Was secret used outside authority? | Audits, token validity, controlled behavior check | Security workflow and matching consequences | Never conclude safe beyond checked log scope |
| Could job cause more data loss? | Scheduler state, transactions/replication, data owner confirmation | Prioritize safe block, protect good copies | Continue investigating realized impact without blind blocking |
| Is a CPU alert noise? | Sliced SLI, synthetics, capacity, and trend | Raise response if impact emerges | Monitor, tune alert, and postmortem |

A check finding "no errors" **refutes only within the check's scope and coverage**. Never generalize to "entire system unaffected" while unmeasured regions or time gaps remain.

## 12. Verifying Recovery and Closing the Uncertainty Loop

### 12.1. Do Not Confuse Mitigation with Recovery

- **Mitigation:** Stopping/reducing ongoing impact, e.g., halting rollout or locking access.
- **Recovery:** User journeys and business state return to acceptable conditions, verified with fresh evidence.
- **Resolution:** Incident meets closure criteria per policy; residual consequences may need handling inside the incident or transfer to owned, approved tasks.
- **Postmortem:** Analyzing event chain and system conditions to improve detection, response, and prevention; blameless toward individuals.

A halted job does not mean data was recovered; successful rollback does not mean pending transactions reconciled; closed access does not mean all copies of exposed data were recalled.

### 12.2. Minimum Verification Criteria Set

| Dimension | Evidence to Inspect | What Not to Use as a Substitute |
|---|---|---|
| Availability | End-to-end journey succeeds for **affected groups** | Ready pods or pretty global HTTP 200 |
| Latency | Operations finish within useful deadline; backlog acceptable | Isolated server p50 |
| Correctness | Transactions accurate, non-duplicate, data consistent, suspect set reconciled | 5xx returning to normal |
| Scope | Failing regions/tenants/versions sufficiently checked | Global average only |
| Security / data | Harm path closed, evidence preserved, residual items owned | No access logs in an unlogged gap |
| Stability | No recurrence over runbook observation window | A single passing synthetic check |
| Communication | Stakeholders receive accurate updates on outcomes and open questions | Auto-closing ticket unexplained |

As new data arrives, **upgrade or downgrade severity with verifiable rationale**, preserving historical peak severity. If the system recovered yet transactions still need repair, log count, owner, handling deadline, and notification status.

## 13. Drills and Postmortems When Starting Info Is Missing

### 13.1. Three Short Drill Exercises

**Exercise 1 — Telemetry lost in one region:** Participants start with only a normal global dashboard and one failing synthetic. They then receive delayed edge metrics and customer reports. Require declaring a provisional incident, separating missing data from proof of no harm, and choosing independent checks.

**Exercise 2 — Data object at risk of destruction:** Backups exist yet were never restore-tested; job is about to rerun. Require picking authorized containment, preserving evidence, provisional classification, and proving accurate recovery.

**Exercise 3 — Canary requiring decision in minutes:** Provide canary error rate, rollout schedule, and baseline. Require separating realized impact from projected risk, deciding whether to halt rollout, and verifying deployment tools actually stopped ramping traffic.

Grade on **evidence clarity, decision timing, action fit to consequences, authority, and update quality**, rather than matching a single fixed SEV label.

### 13.2. Blameless Postmortem Questions

- Why did the team lack **journey SLIs** or regional/tenant metrics when the incident began?
- Did observability alert on **stale telemetry, missing samples, and coverage gaps**?
- Did on-call wait for a large percentage before declaring? Were exception rules clear?
- Were "**deadlines to avoid harm**" visible to on-call/IC?
- Were security, data, and business roles brought in on time?
- Did decision makers log **evidence, uncertainty, actions, owners, and review checkpoints**?
- Did any urgent action cause side effects due to missing scope limits or rollback plans?
- Was "resolved" confirmed by real user and data outcomes, or merely a green dashboard?

Turn conclusions into owned improvements with **owners, due dates, and acceptance criteria**: independent synthetic channels, telemetry completeness metrics, business-journey alerts, data-loss/exposure exception rules, pre-rollback/failover checklists, visibility-loss drill scenarios, and incomplete-evidence update templates.

## 14. First-Minute Decision Checklist

- [ ] Stated **which signal is confirmed**, when, from which source, affecting which journey/asset.
- [ ] Separated **confirmed impact / potential impact / unknown**, never using `unknown = 0`.
- [ ] Asked about **hard-to-reverse harm, sensitive data, wrong money, safety, deadlines, or rollout spread risk**.
- [ ] Checked **telemetry completeness**: freshness, volume, coverage, sampling, denominator definition.
- [ ] Found an **independent source** to verify when dashboards conflict or drop data.
- [ ] Decided whether to **declare an incident and invite IC/specialists** per policy; rationale logged.
- [ ] **Provisional severity** has owner, confidence, basis, upgrade/downgrade triggers, and review checkpoint.
- [ ] **Action priority** connects to cost of delay, time window, and safety conditions.
- [ ] Containment measures have **approval authority, rollback plan, and effectiveness evidence**.
- [ ] Communications separate **confirmed, suspected, unknown, and next update**.
- [ ] Post-mitigation, checked **users, data, backlog, affected regions/tenants, and residual consequences**.
- [ ] Timeline preserves **peak severity and point-in-time decisions**, ready for postmortems and runbook upgrades.

**Key takeaway:** During an incident, it is completely normal to **not know everything yet still know enough to act**. The condition is never equating missing data with safety, never turning projections into fact, and never choosing dangerous actions just to react fast. Record evidence alongside uncertainty, weigh consequences of delay, mobilize authorized roles, contain safely, verify independently, and update severity until users and data truly recover.
