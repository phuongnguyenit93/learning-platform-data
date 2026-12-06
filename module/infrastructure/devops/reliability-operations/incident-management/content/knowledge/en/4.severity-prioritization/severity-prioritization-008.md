# Adjusting Severity as New Evidence Emerges

During an incident, impact assessment does not stand still. The opening minutes may show only a `5xx` alert, followed by discovering an entire region cannot pay; or an incident initially thought severe turns out to be a broken metric. Once rollback finishes, technical metrics may return to normal while transactions still need reconciliation. If **severity** is not re-evaluated against new evidence, the response team risks under-mobilizing, maintaining unnecessary alarm, misstating scope, or closing the incident before actual consequences are handled.

Within the **Severity and Prioritization** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, this lesson focuses on **traceable severity adjustment**. This skill connects directly to Incident Command, investigation and mitigation, recovery verification, urgent communication, blameless postmortems, runbook updates, and drills.

> **Core Principle:** Every severity change must tie to **new evidence, reassessed impact, an authorized owner, effective timestamp, and rationale**. Upgrade early enough when signs of serious harm appear; downgrade only with positive evidence that consequences are bounded or recovered—not merely because charts look cleaner.

The `SEV1–SEV4`, `P0–P3` labels and figures in this lesson are **illustrative examples**, not universal scales or mandatory thresholds. Some organizations allow current severity to rise or fall while an incident is open; others **keep the incident's severity label fixed after an upgrade** and track current impact in a separate field. Both approaches work if policy defines them clearly, preserves **peak severity**, and retains full history.

## 1. When Must Severity Be Re-Evaluated?

### 1.1. Severity Is a Point-in-Time Conclusion, Not an Alert's Permanent Nature

An initial assessment often rests on incomplete data. Example:

- **09:02:** One synthetic point reports checkout failure; no user figures yet. IC declares the incident and assigns provisional severity from available evidence.
- **09:08:** 36% of eligible checkout attempts in Region A are found failing over 10 minutes; evidence of broader scope prompts considering an **upgrade**.
- **09:19:** Rollback stops new errors, yet pending transactions and potential double charges remain unreconciled; **HTTP 200 alone is insufficient to downgrade**.
- **09:42:** Checkout rates return to expected levels across channels, and transactions needing reconciliation are verified; grounds exist to move to monitoring or reassess current impact per policy.
- **After closure:** Delayed reconciliation reveals data was wrong during the incident. Append the event, assess impact, and decide whether to reopen or declare a linked follow-up incident; never silently alter history.

Therefore, every re-evaluation checkpoint must answer: **What new facts are known? How do they change consequences or certainty? Do actions and notification audiences need to change?**

### 1.2. Five Event Categories That Trigger Reassessment

| New Event Category | Example | Questions to Answer |
|---|---|---|
| **Scope expansion** | From one tenant to many; from canary to production; from one region to others | How many users/journeys **already** suffered impact; is any group in total outage? |
| **Change in consequence nature** | Started as timeouts, later found duplicate transactions or exposed data | Is the verified consequence more severe than initial availability metrics? |
| **Change in duration / trajectory** | Errors cross sustained thresholds, backlog grows, or recovery is intermittent | Do cumulative loss and recoverability differ from earlier assessment? |
| **Evidence reducing or refuting impact** | Alert discovered due to exporter bug; end-to-end checks show journey working | Which condition was proven false? Does an independent source confirm? |
| **Verified containment / recovery** | Rollback, failover, data reconciliation, permission revocation succeeded | Can users actually use it, is data accurate, and how are residual harms handled? |

A configuration change, a meeting, or clicking rollback **is not by itself** enough to change severity. Those are only actions; you must observe **impact outcomes**.

### 1.3. Do Not Equate Severity with Priority or State

| Field | Question | When Can It Change? |
|---|---|---|
| **Incident severity** | How serious is the incident given known scope/consequences? | When impact evidence changes per policy |
| **Action priority** | What must be done first to reduce harm? | When deadlines, spread risk, or containment feasibility change |
| **Incident state** | Investigating, mitigating, monitoring, or resolved? | When response workflow and state transition criteria are met |
| **Confidence** | How reliable is each conclusion? | When measurement sources, checks, or coverage improve |
| **Peak severity** | Highest severity recorded across the incident lifecycle? | When a higher severity is confirmed/recorded per policy |

For example, a canary hits 0.3% of traffic yet is about to roll out globally: halting rollout can be **P0**, even if current impact does not fit SEV1. Once halted, **P0 priority** may be done, yet the severity of impact **already realized** does not vanish from history.

## 2. Standardizing Evidence Before Changing Levels

### 2.1. Evidence Must Have Source, Scope, and Time

Instead of "errors have spread", write:

> "In the 09:05–09:15 ICT window, 1,800/5,000 eligible checkout attempts in East failed due to service errors (36%); business events and independent synthetics both confirm. West shows no signs of impact in data through 09:15, though mobile logs lag 4 minutes."

Minimum evidence components:

1. **Observation:** Specific measurement or event; absolute count and denominator for rates.
2. **Source:** Dashboard, business-event query, audit, synthetic, verified customer report, data owner.
3. **Scope:** Journey, users/tenants/regions/services, channels, and data objects.
4. **Event time:** When impact actually occurred; separate from when the response team received word.
5. **Quality:** Is telemetry fresh, what sampling applies, are retries deduplicated, is measurement data missing?
6. **Conclusion:** Which severity criteria the evidence supports or refutes; what stays undetermined?
7. **Verifier:** Who owns verification and when the next update arrives.

### 2.2. Classifying Information: Confirmed, Projected, and Unknown

| Category | Meaning | Application to Decisions |
|---|---|---|
| **Confirmed impact** | Evidence shows users/data suffered consequences within a defined scope | Directly evaluate against severity criteria |
| **Credible suspected impact** | Credible indicators of consequences yet lacking full verification | Can trigger escalation, conservative provisional classification, and priority checks |
| **Projected risk** | What could happen without intervention: rollout ramping, job rerunning, backlog swelling | Sets containment priority and exception review; never report as realized harm |
| **Verified unaffected** | Cohort excluded by a sufficiently reliable check | Can narrow scope if test method covers the right subjects |
| **Unknown** | Missing telemetry, unchecked, truncated logs, or unreliable IDs | Never convert to 0; assign owner and checkpoint to shrink uncertainty |

Never equate **"seeing no errors"** with **"proving zero errors"**. For instance, when an exporter drops in Region A, `0% 5xx` is meaningless if observed requests also equal 0.

### 2.3. Occurrence Time Differs from Detection Time

Delayed data can trigger severity reassessment **for a past window**. For example, at 10:00 reconciliation confirms transactions were miswritten between 09:10 and 09:20.

Store separately:

- `event_time`: when data shows impact occurred;
- `observed_at`: when the signal arrived or was checked;
- `decision_at`: when the IC made the reclassification decision;
- `decision_effective_at` if policy carries a separate effective timestamp.

Never backdate decision time to 09:10 to create the impression the team knew earlier. Honest timelines help postmortems separate **detection lag** from **decision lag**.

### 2.4. Conflicting Sources Must Be Investigated, Not Averaged

Synthetic checkout failing 100% in Region A while the server dashboard reports 99.9% success can occur because:

- Backend is not receiving requests from devices;
- Synthetics use a different channel/tenant than production traffic;
- Dashboards measure only requests reaching the server, missing edge timeouts;
- One source lags or drops samples;
- Operations return HTTP 200 yet business outcomes fail to finish.

Never average `100%` and `0.1%` to infer the true error rate. Define the subject, window, path, and method of each measurement, prioritizing **end-to-end user outcome** checks.

## 3. Rules for Upgrading Severity When Evidence Shows Worse Impact

### 3.1. Common Upgrade Signals

| New Evidence | Impact on Assessment | Immediate Action |
|---|---|---|
| Critical journey failure rate rises clearly with sufficient sample and crosses policy threshold | More severe unavailability than initially thought | Check criteria, notify IC, and scale resources per new level |
| One region/tenant near-totally blocked despite low global errors | Concentrated scope with major consequences | Compute absolutes and **within-group** rate; check obligations |
| Confirmed wrong money, duplicate transactions, data loss, or irreversible outcomes | Consequence shifts from availability to correctness/data | Escalate data/business owners, preserve evidence, block corrupt write path |
| Unauthorized read path discovered to sensitive data | Potential secret exposure even if accessors unclear | Escalate security workflow, contain, and preserve access-controlled audits |
| Mitigation fails, errors spread after failover, or backlog misses cutoff | Duration/breadth and cumulative harm grow | Re-verify impact, prepare plan, and communicate |
| Confirmed business deadline about to be missed or missed | Consequences can be large despite very few users | Invite business owner, prioritize timely action, check severity exceptions |

**Do not wait for percentage thresholds** when signs of exceptionally severe data/safety harm appear. Still, unconfirmed risk **does not automatically mean SEV1** in every organization; apply policy, record confidence, and name the decision maker.

### 3.2. Example of Upgrading Based on New Evidence

Suppose an organization uses an illustrative scale:

- `SEV3`: narrow degradation of one journey, limited consequences.
- `SEV2`: significant disruption of a critical journey for a customer group/region.
- `SEV1`: broad core outage or exceptionally severe data consequences.

At **08:02**, only 30 users are confirmed hitting checkout errors; eligible total is unknown, so IC declares `provisional SEV3`.

At **08:09**, business metrics show 3,600/12,000 checkout attempts in East failing (30%) over 10 minutes, with 1,800 unique users failing and no verified workaround. Per illustrative policy, this may reach **SEV2** or **SEV1** depending on criticality, duration, and approved thresholds. The IC records explicitly why the new level fits, **not merely "traffic rose so bumped SEV"**.

At **08:12**, additional reconciliation spots transactions at risk of duplicate charges. This forces opening a correctness investigation track and may require immediate escalation; **do not state double charging happened** while only suspect signals exist.

### 3.3. Separating Urgent Decisions from Full Verification

Some actions must happen **before** enough evidence exists to finalize SEV:

- Block a rollout about to expand scope when canary already fails.
- Safely halt write flows showing signs of data loss.
- Revoke misconfigured permissions or potentially exposed tokens per security runbook.
- Switch to a verified backup channel before business cutoff.

These tasks receive **high priority based on cost of delay**. Severity still tracks verified impact and provisional classification rules. You should not need an unsubstantiated SEV upgrade just to obtain permission for authorized safety steps.

### 3.4. When Upgrading, What Changes Beyond the Label?

Depending on policy, the new level may bring:

- IC or incident management at the appropriate tier;
- Additional specialists in database, infrastructure, payments, security, business, or communications;
- Adjusted update cadence and stakeholder distribution;
- Resource prioritization and decision deadlines;
- Review of obligation/security exception conditions;
- Timeline update, impact report, and next verification checkpoint.

Describe **concrete actions** following the upgrade—do not stop at editing a ticket field.

## 4. Rules for Downgrading: Positive Evidence Needed, Not Mere Absence of Errors

### 4.1. Three Grounds That Can Support a Downgrade

1. **Refuting speculated scope or consequences:** An alert came from a test environment or a misconfigured dashboard; independent checks prove production was not affected as feared.
2. **Reliable containment/isolation:** After checking tenants, regions, and journeys, errors sit solely in a secondary feature; no signs of wrong data or special consequences within verified scope.
3. **Verified recovery and consequence handling:** Error path halted, users in affected cohorts complete tasks, and data/backlogs are reconciled or covered by policy-approved residual handling.

For the third case, **check your organization's lifecycle rules**: some do not downgrade a SEV1 ticket to SEV3 after recovery, instead transitioning state to `monitoring` and storing `current_impact=low`. Never force every company to use "relabel on recovery".

### 4.2. Signals Insufficient for Downgrading

| Signal | Why Insufficient | Additional Verification Needed |
|---|---|---|
| `5xx` drops to 0 | Errors may happen before API; traffic or telemetry may have vanished | Traffic volume, edge data, synthetics, user journeys |
| CPU/pods return to normal | Infra health does not prove final transactions are accurate | Business SLIs, backlog, data invariants |
| Rollback "succeeded" | Code reverted yet previously miswritten data remains | End-to-end outcomes, data reconciliation, downstream checks |
| Partner stopped reporting errors | Lack of new reports does not prove recovery | Proactive business checks, independent sources |
| Traffic failed over to backup region | Target region may lack data, time out, or keep failing | Availability, latency, correctness in target region |
| No unauthorized access seen in audit | Audits may lack windows, channels, or be sampled | Log coverage, access paths, security review process |
| Only one tenant left | One tenant may still face total outage or critical obligations | Within-tenant consequences and recovery plan |

**Rule:** Downgrades rest on **proven outcomes**. If a data or security branch remains inconclusive, state it explicitly as residual scope; downgrading or holding severity requires an authorized role per policy.

### 4.3. Preventing Severity Flapping

An error rate hovering near a threshold can flip back and forth due to short windows, small samples, retries, or ingestion lag. Dropping at 4.9% and bumping at 5.1% whipsaws the response cadence.

Policies can employ:

- **Hysteresis (different thresholds/windows for upgrading vs. downgrading)** where appropriate: easy to upgrade early on severe risk, requiring stable recovery before downgrading.
- **Minimum sample sizes and freshness checks**: never treat 1/1 failure as system-wide certainty.
- **Multi-source verification:** Journey SLI, synthetics, business events, reconciliation.
- **Bounded stability criteria:** e.g., consecutive windows meeting SLO/baseline per runbook.
- **Authorized human judgment** at boundaries involving special consequences, data, or safety.

**Never add cooldowns that delay upgrading when serious harm is evidenced.** Anti-flapping controls are mainly useful for **downgrading or declaring stability**; signs of data loss, exposure, or safety demand immediate workflow action.

### 4.4. Verifying Recovery Duration and Cumulative Impact

If an incident ran 25 minutes before new errors stopped, still measure:

- How many users/tenants actually complete journeys post-mitigation?
- Are any transactions **pending, duplicate, lost, or wrong** from the error window?
- Have queues/backlogs, caches, replicas, or third parties returned to consistent states?
- Did any users miss unrecoverable deadlines despite functionality returning?
- Did any recurrence appear during the runbook observation window?

"No new errors right now" differs from "all realized consequences handled". If policy allows closing with open remediation, residual items need owners, deadlines, and acceptance criteria.

## 5. Severity Adjustment Decision Workflow

### 5.1. Traceable Decision Loop

```mermaid
flowchart TD
    A["New evidence emerges"] --> B["Verify source, timestamp, scope, confidence"]
    B --> C["Update confirmed / suspected / unknown"]
    C --> D["Check impact criteria and severity exceptions"]
    D --> E{"Are consequences or scope more severe?"}
    E -->|"Yes"| F["Escalate early; propose upgrade with rationale"]
    E -->|"No"| G{"Positive evidence impact dropped or refuted?"}
    G -->|"Not yet"| H["Hold level; continue checks and review checkpoint"]
    G -->|"Yes"| I["Check policy downgrade rules and residual consequences"]
    F --> J["IC or authorized role decides"]
    I --> J
    H --> K["Log hold decision and unknowns"]
    J --> L["Record old/new level, peak severity, evidence, timestamp"]
    L --> M["Adjust resources, priority, and communications"]
    K --> M
    M --> N["Mitigate, verify outcomes, reassess on new evidence"]
    N --> A
```

The diagram is a coordination frame. For security incidents, specialized workflows may prescribe separate deciders, classifications, or notices; technical ICs must cooperate and never overstep authority.

### 5.2. Six Practical Steps in an Update

**Step 1 — Lock evaluation window:** Confirm which window the evidence covers; avoid comparing 5-minute metrics with 24-hour figures unexplained.

**Step 2 — Update impact:** Recount eligible journeys, users/tenants/regions, slowdown/data corruption, reversibility; distinguish fresh figures from previously reported ones.

**Step 3 — Assess confidence:** Are sources lagging or dropping samples? Direct or inferred? Are independent sources and confirming/refuting checks present?

**Step 4 — Apply policy:** Check upgrade/downgrade conditions, special thresholds, roles to invite. If insufficient, hold or adjust provisional level with justification—never force unknowns to 0.

**Step 5 — Decide and execute:** Authorized role selects `upgrade`, `downgrade`, or `no_change`; records purpose, mitigation plan, action priority, and owner.

**Step 6 — Communicate and set next milestone:** Report new level/impact, rationale, remaining unknowns, resource implications, and next update time.

### 5.3. A Hold Decision Still Needs Recording

A `no_change` record has value by proving the team reviewed new evidence. Example:

> "09:18 — Gateway 5xx dropped, yet end-user checkout checks still fail in East and 120 pending transactions remain unreconciled. **Hold SEV2** per ongoing consequences; recheck after verifying journey success and transaction states."

Without `no_change` entries, timeline readers may think responders missed recovery signals or forgot to reassess.

## 6. Authority, Roles, and Re-Evaluation Cadence

### 6.1. Who Proposes, Who Confirms, Who Is Notified?

| Role | Primary Responsibility |
|---|---|
| **On-call / technical lead** | Gather signals, isolate fault, propose severity changes with evidence; execute authorized mitigation |
| **Incident Commander (IC)** | Coordinate severity/priority calls per policy, ensure owners and review times, maintain impact picture |
| **Impact / observability lead** | Verify denominator definitions, telemetry freshness, regional/tenant impact, independent measurement |
| **Business / data owner** | Verify contractual, monetary, data consequences, reversibility, and business recovery criteria |
| **Security / privacy lead** | Assess exposure, security evidence, and decisions per dedicated workflow |
| **Comms / scribe** | Log timeline, decisions, notify stakeholders, and prepare the next update |

Permission to **edit the severity field** does not belong to everyone with ticket-edit access. Runbooks must separate **tool edit permissions** from **classification approval authority**.

### 6.2. Meeting Cadence Does Not Replace Urgent Triggers

A regular update cadence reduces noise, yet evidence like **ongoing data loss, sensitive exposure, or regional spread** must be reported immediately without waiting for the next meeting. A sound setup includes:

- **Periodic review checkpoints** per policy while impact is stable.
- **Off-schedule triggers** for data, safety, scope expansion, mitigation loss, or missed business deadlines.
- Each open hypothesis has an **owner and verification deadline** tied to cost of delay.
- When the level changes, update notification cadence and participant lists accordingly.

Never impose a fixed minute count across every environment; timescales depend on SLOs, business context, reversibility, and company procedures.

### 6.3. Debates Over SEV Must Have a Stopping Point

If two groups disagree, the IC can ask for concise answers:

1. **Which evidence and denominator definition is each side using?**
2. **Which policy criterion is or isn't met?**
3. **What fast check can settle it?**
4. **What is the risk of staying at the current level?**
5. **While waiting, which harm-reduction action must not be delayed?**

Provisional calls need an owner and review checkpoint. The goal is not finding a "pretty label", but **mobilizing properly to cut harm and describe the incident honestly**.

## 7. Communicating When Severity Changes

### 7.1. When Upgrading

Updates must explain **why** the level changed—not just send "SEV2 → SEV1".

A good internal update:

> **09:16 ICT — Upgraded SEV2 to SEV1 (illustrative internal policy)**
>
> - **New evidence:** 4,200/10,000 eligible checkout attempts in East failed over 10 minutes, spreading to a critical tenant cohort; business metrics and synthetics confirm.
> - **Consequence:** Many customers cannot complete payment; checking pending transactions.
> - **Decision:** IC upgraded due to wider impact than the 09:08 assessment.
> - **Actions:** Added payment and database teams, advancing controlled rollback, switched to new-tier update cadence.
> - **Unknowns:** Whether duplicate charges or missing orders occurred.
> - **Next update:** After rollback results and initial reconciliation.

Never report projected scope as confirmed fact; note "risk of spread" separately if traffic has not actually expanded.

### 7.2. When Downgrading or Moving to Monitoring

State **recovery evidence in the exact groups that failed**, plus residual consequence status:

> **10:05 ICT — Current Impact Reduced; Moving to Monitoring**
>
> - **New evidence:** East checkout returned to baseline across three runbook observation windows; web/mobile synthetics pass with no new transaction errors.
> - **Data:** Pending transaction list reconciled; two transactions needing customer support have separate owners and deadlines.
> - **Decision:** IC records current impact as low / proposes severity downgrade per policy. **Peak severity for the incident remains SEV1.**
> - **Next:** Monitor for recurrence and send final notice after full observation duration.

If the organization keeps SEV1 fixed for the entire incident, write **"SEV1 (historical), state=monitoring, current impact reduced"**—never set a `current_severity=SEV3` field against policy.

### 7.3. For Customers and External Parties

External notices should focus on **experience and verified impact**: regions, features, timeframe, remediation steps, and next update time. Never require users to decode internal SEV codes; nor announce "major incident over" simply because severity was lowered.

If signs of data exposure, wrong money, contractual obligations, or legal duties exist, messaging must clear authorized review. Never include sensitive data, access details, or unverified investigative details in broad bulletins.

### 7.4. Updating the Right People to Avoid Drift

Upon upgrading/downgrading, check:

- Were **incident channel, timeline, dashboard, ticket**, and status page (if used) all updated?
- Do teams mobilized at the previous level know what changed?
- Does an incoming handoff team understand **peak severity, current impact, open tasks, and re-upgrade triggers**?
- Were users/partners notified per process if impact level or scope shifted significantly?

An incident can be "downgraded on the ticket" while still broadcast as SEV1 in another channel. Inconsistent information confuses command authority and decisions.

## 8. Seven Scenarios Applying Reclassification

### Scenario A — Real Outage Broader Than Initial Chart

**Initially:** 150 users failing login in East; provisionally classified `SEV3` due to narrow scope.

**New evidence:** Edge and RUM show 95% of eligible logins across all of East failed for 12 minutes. Unique users and tenants jumped sharply.

**Decision:** IC evaluates **upgrade** for near-total regional outage; logs regional numerator/denominator and confidence, applying policy. Never report only "global 5xx up 2%".

**Next verification:** Did some traffic reach a backup region? Are errors ongoing? Can East users actually log in post-failover?

### Scenario B — Duplicate Transactions Discovered After Availability Recovers

**Initially:** Checkout timeouts, classified on availability and rolled back.

**New evidence:** Reconciliation from independent payment source confirms 24 orders show signs of double charging; several were recorded twice.

**Decision:** **Do not downgrade just because APIs recovered.** Escalate payment and data owners, evaluate financial/correctness harm, and upgrade or hold high severity per policy.

**Next verification:** Remaining transactions at risk, idempotency, accuracy of compensating actions, and customer impact.

### Scenario C — Initially Suspected Data Exposure, Later Evidence Partially Refutes

**Initially:** Permission-change alert raised suspicion of a public sensitive object store; security mobilized, conservative provisional severity set.

**New evidence:** System owner proves policy blocked external access and controlled tests confirm unauthorized reads are denied; however, an audit gap still exists.

**Decision:** May **narrow hypothesis or downgrade per security workflow** if evidence coverage suffices. Never claim "definitely no access" during the missing-log gap; security lead must approve the conclusion boundary.

**Next verification:** Other access paths, copies/caches, data types, and log limits; record residual risk.

### Scenario D — Broken Dashboard Inflated Failure Rate Artificially

**Initially:** Dashboard showed 60% payment failures; IC set high level suspecting outage.

**New evidence:** Found a collector duplicating failure events while dropping success events. Business-event store, synthetic checkout, and independent reconciliation show no matching impact.

**Decision:** Grounds exist to **downgrade/refute user-impact severity** after verification, while opening work to fix observability. Never maintain high mobilization just to avoid admitting initial measurements were flawed.

**Postmortem:** Why didn't the rule check freshness, denominators, and independent sources?

### Scenario E — Traffic Failover Makes Errors "Disappear"

**Initially:** Region A cluster became unavailable, classified high.

**New evidence:** Post-failover, Region A request count drops to 0 and its error chart shows no red spikes. Region B absorbs traffic, yet 15% of sessions in one tenant cohort still fail due to unsynced data.

**Decision:** **Hold or upgrade per ongoing impact**—never downgrade from `0 errors` in Region A. Verify user journeys in Region B, backlog handling, and data consistency.

**Next verification:** Pending transactions, session state, replication lag, and fallback for critical tenants.

### Scenario F — Canary Isolated Before Traffic Ramp

**Initially:** Canary at 0.5% traffic failing, 8 confirmed affected users. Scheduled to auto-ramp to 100% in 5 minutes.

**New evidence:** Release owner halted rollout and confirmed no non-canary traffic hit the new version; canary journeys normalized after rollback; no data impact in reconciled sample.

**Decision:** **P0 priority completed**; current impact severity and incident state assessed per evidence. Never record that 100% of customers suffered an outage; preserve peak severity and decision history.

**Postmortem:** Were auto-stop canary criteria and pre-ramp telemetry sufficient?

### Scenario G — Delayed Evidence Arrives After Incident Closure

**Initially:** A 7-minute incident was closed, impact logged as narrow display glitch.

**New evidence the next day:** Reconciliation reveals a batch generated wrong invoices during that exact window.

**Decision:** Never silently rewrite all old events and statements. Log **delayed evidence**, pinpoint actual impact window, apply policy on reopening, declaring a linked incident, or updating post-incident classification. Invite data/business owners; send follow-up notices if required.

**Postmortem:** Why did reconciliation wait until the next day? Did `resolved` criteria omit correctness checks?

All scenarios share a principle: **level changes must reflect changes in grounded understanding**, not anxiety or eagerness to close quickly.

## 9. Example Timeline: An Incident Reclassified Multiple Times

Hypothetical example illustrating a policy that tracks both `current_severity` and `peak_severity` while open:

| Time ICT | Evidence at That Moment | Assessment / Decision | Next Steps |
|---|---|---|---|
| **10:02** | 3 synthetic checkout failures; customer impact unknown | `Provisional SEV3`, low confidence; declare investigation | Check business events, edge, and regions |
| **10:09** | 2,100/7,000 East checkout attempts failed over 10 minutes (30%), sufficient cross-check data | IC **upgrades to SEV2** per illustrative policy; peak=SEV2 | Roll back; invite payment owner; announce scope |
| **10:17** | Found 2 critical tenants also suffering total checkout outage; no safe workaround | IC **upgrades to SEV1** per critical-cohort criterion; peak=SEV1 | Scale resources and update cadence |
| **10:26** | Post-rollback, request errors drop yet 140 pending transactions unreconciled | **Hold SEV1**; do not infer recovery from dashboard | Reconcile transaction IDs and check failover |
| **10:44** | Checkout stably succeeding in affected groups; 140 transactions reconciled, no duplicate charges found | Per illustrative policy: `current_severity=SEV3`, `peak=SEV1`, `state=monitoring` | Monitor recurrence; update stakeholders |
| **11:15** | Observation window passed; journeys and data accurate; residual work owned | `state=resolved`; historical record keeps **peak SEV1** | Postmortem, telemetry/runbook improvements |

In an organization that **disallows downgrading severity labels** once SEV1, the 10:44 row logs `severity=SEV1`, `current_impact=low`, `state=monitoring` with full recovery rationale; remaining steps keep their meaning. **Never alter policy just to match an example timeline.**

`2,100 / 7,000 = 30%` must share the same window, journey, and eligibility rules; attempts are not unique users. SEV thresholds here are hypothetical and must be standardized by service owners and Incident Command before live operation.

## 10. Severity Change Decision Record Template

### 10.1. Current Record and Change History

The YAML format below illustrates data structure only, not an active schema or policy:

```yaml
incident_id: INC-SEV-CHANGE-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: mitigating

classification:
  initial_severity: SEV3
  current_severity: SEV1
  peak_severity: SEV1
  policy_version: "severity-policy-example-v1"
  classification_mode: "dynamic-current-and-peak"

current_impact:
  journey: checkout
  region: "East"
  eligible_attempts: 7000
  failed_attempts: 2100
  failure_rate_percent: 30.0
  affected_tenants_confirmed: 2
  correctness_status: "Reconciling"
  evidence_window: "10:00-10:10 ICT"

latest_decision:
  decision_id: "D-003"
  decision_type: upgrade
  from_severity: SEV2
  to_severity: SEV1
  decision_at: "10:17 ICT"
  owner: incident-commander
  evidence:
    - "Total checkout failure for two critical tenants"
    - "No verified safe workaround"
  confidence: medium
  unknowns:
    - "Count of unique users blocked"
    - "Whether pending transactions created duplicates"
  next_review: "After rollback outcome and initial reconciliation"

history:
  - decision_id: "D-001"
    decision_at: "10:02 ICT"
    from_severity: null
    to_severity: SEV3
    reason: "Provisional incident based on synthetic checkout"
  - decision_id: "D-002"
    decision_at: "10:09 ICT"
    from_severity: SEV3
    to_severity: SEV2
    reason: "30% of East checkout attempts failing"
  - decision_id: "D-003"
    decision_at: "10:17 ICT"
    from_severity: SEV2
    to_severity: SEV1
    reason: "Total outage discovered in critical tenant cohort"
```

If operating under **peak-fixed severity**, replace `current_severity` with `incident_severity` and store `current_impact` separately; never unilaterally alter published procedures.

A real record needs evidence source IDs, absolute timestamps with timezone, approver, access-controlled evidence links, communication decisions, and open work items. **Never paste tokens, personal data, or sensitive transaction lists into broad incident channels.**

### 10.2. Re-Evaluation Workflow Pseudocode

```text
evidence = validate_new_evidence(
    source, event_time, observed_at,
    journey, scope, sample_quality, confidence
)

impact = reassess_user_and_business_impact(
    confirmed=evidence.confirmed,
    suspected=evidence.suspected,
    unknowns=evidence.unknowns
)

if impact.indicates_urgent_irreversible_harm:
    escalate_according_to_specialist_policy()
    prioritize_safe_containment()  # Do not wait for full metrics to stop harm

proposal = compare_with_severity_policy(
    impact, current_classification, policy_version
)

if proposal.is_upgrade:
    request_authorized_decision_without_unnecessary_delay()
elif proposal.is_downgrade:
    require_verified_recovery_or_disproved_impact()
    check_residual_data_and_security_risks()
else:
    record_no_change_reason()

record_decision_with_evidence_and_time()
preserve_peak_severity_and_history()
update_owners_priority_communications_next_review()
```

This pseudocode helps design checklists—**it is not an automated severity-scoring program**. Automation can suggest, yet exceptions for data, security, deadlines, and business impact still require appropriate approval mechanisms.

## 11. Common Reclassification Mistakes and Fixes

| Wrong Practice | Consequence | Fix |
|---|---|---|
| Upgrading from a metric without denominator verification | False alarms, wrong mobilization, eroded trust | Verify freshness, slicing, journey, and independent sources |
| Delaying upgrade waiting for scheduled sync | Harm keeps growing, containment window missed | Urgent triggers for data/safety harm and expanding scope |
| Downgrading right after rollback action | Residual harms like duplicate transactions stay unhandled | Verify business outcomes, backlog, correctness, and stability |
| Downgrading when exporter drops logs | Equating loss of visibility with recovery | Check sample volume, edge sources, RUM, and synthetics |
| Changing SEV without updating coordination/comms | Stakeholders and engineers stay on old response cadence | Level-change checklist tied to roles, owners, cadence, notifications |
| Overwriting old level in ticket | Timeline and peak lost; postmortem falsified | Use append-only decision log, peak severity, and rationale |
| Holding high SEV despite strong disproving evidence | Operational noise, dishonest reporting | Downgrade/adjust per policy while keeping initial decision |
| Treating severity and priority as one | Tweaking incident label to rush urgent work; skewed stats | Use separate fields for impact and urgent actions |
| Failing to log "hold" decisions | Hard to tell if team reviewed new evidence | Save `no_change` with evidence, unknowns, and review time |
| Counting users only, ignoring one sensitive record | Severely underestimates major consequence | Exception branches for data, safety, and business |
| Altering history when delayed data arrives | Hides detection lag and distorts postmortem | Separate event time / observation time / decision time |

## 12. Drills and Quality Checks for the Adjustment Process

### 12.1. Staged Evidence-Reveal Exercise

Have an on-call group and an IC handle a checkout scenario. Do not give all data upfront; split into **evidence-reveal rounds**:

1. **Round A:** One checkout failure complaint, synthetic failing; no denominator yet. Team declares, records provisional severity, verifier, and review time.
2. **Round B:** Business-event metrics show 28% East checkout failure, sufficient sample. Team decides upgrade/hold per policy, sets actions and notification recipients.
3. **Round C:** Rollback succeeded, API shows no 5xx, yet queue holds 200 pending transactions. Team must explain why downgrading/closing is premature.
4. **Round D:** Pending transactions reconciled, per-group journey success returns to threshold, no new errors in runbook window. Team chooses state transition or current-impact downgrade per policy.
5. **Round E:** A delayed record shows wrong financial amounts. Team triggers follow-up investigation/incident while keeping full history.

Assess on **evidence rigor, timely containment, decision rationale, communication cadence, authority, and timeline honesty**—not merely matching one SEV key from an answer sheet.

### 12.2. Improvement Metrics to Track

- **Time from substantiated evidence to upgrade decision:** Measured between `observed_at` and `decision_at`, without mixing with impact duration.
- **Inter-IC consistency:** Given identical data/policy, do two groups pick similar levels and give similar explanations?
- **Rate of level changes lacking source/rationale:** Reveals timeline evidence gaps.
- **Downgrades followed by re-upgrades due to premature recovery calls:** Checks stability-gate quality—never use as a metric pressuring teams to keep levels artificially high.
- **Coverage of user journey and correctness metrics:** Share of incidents with user-experience, reconciliation, and sliced evidence.
- **Timeliness of stakeholder updates:** Are notices sent when classification changes, not only upon closure?
- **Residual handling quality:** Items with owners, due dates, and completion evidence.

Never optimize "fewer SEV upgrades" or "minimum minutes at SEV1" as standalone targets: those incentivize **under-classifying and premature downgrades**. The goal is accurate classification, timely response, and transparency.

### 12.3. Blameless Postmortem

After an incident, ask:

- Why did severe evidence arrive late: telemetry, SLI definitions, sampling, or gaps between engineering and business?
- Were upgrade/downgrade rules clear enough to on-call and IC, or reliant on personal guesswork?
- Was upgrading delayed to avoid mobilizing, or downgrading rushed under reporting pressure?
- When levels changed, did the runbook prompt updating comms, owners, and cadence?
- Did downgrade checks inspect slow-emerging consequences like data corruption, duplicate charges, and backlogs?
- Were `peak_severity` and the decision timeline preserved, including early assessments later disproved?
- Did we test reporting behavior when metrics drop data, regions fail, or permissions change?

Outputs should be improvements **with owners, deadlines, and acceptance criteria**: versioned classification rules, downgrade checklists, journey completion metrics, data reconciliation, telemetry freshness checks, tabletop scenarios, and level-change notice templates.

## 13. Checklist Before Approving a SEV Change Decision

- [ ] **New evidence** has clear source, event time, observation time, journey, and scope.
- [ ] Recorded **numerator/denominator, measurement window, telemetry quality, and confidence**, avoiding undefined percentages.
- [ ] Separated **confirmed impact, suspected impact, projected risk, verified unaffected, and unknown**.
- [ ] Cross-checked **real consequences for users/business/data**, not merely CPU, `5xx`, or alert counts.
- [ ] For **upgrades**, verified policy criteria or hazard exceptions without delaying safe containment.
- [ ] For **downgrades**, confirmed positive evidence of isolation or recovery—not just vanished traffic/logs.
- [ ] Reviewed **backlogs, corrupt/lost/exposed data, residual transactions, critical regions/tenants, and recurrence risk**.
- [ ] Checked policy on **dynamic severity vs. peak-fixed incident labels**.
- [ ] Recorded **decision maker, old/new level or `no_change`, rationale, and timestamp**, with evidence IDs.
- [ ] **Peak severity and full history** preserved without retroactive overwrites.
- [ ] Checked impact of the decision on **action priority, resources, owners, update cadence, and audiences**.
- [ ] Set **review checkpoint** driven by risk and deadlines, not mere meeting habit.
- [ ] When recovery criteria are met, verified **users and data truly returned to an acceptable state**.

**Key takeaway:** Adjusting severity is **the process of learning from evidence while an incident unfolds**. Upgrade promptly when substantiated consequences worsen, downgrade once recovery or disproved impact is evidenced, and always preserve history and peak levels. A sound decision does more than swap a label: it aligns coordination, mitigation, communication, and verification with what the response team actually knows at that moment.
