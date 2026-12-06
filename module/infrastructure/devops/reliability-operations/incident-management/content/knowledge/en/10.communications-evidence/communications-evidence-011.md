# Documenting Unknowns and Follow-Up Information After Recovery

During a service incident, the Incident Commander (IC) may decide to roll back or fail over before **knowing the exact root cause**. The system recovers, error rates drop, and users complete transactions again. Yet the team may still not know how many orders were processed twice, which version actually received traffic during the first few minutes, whether logs were lost when nodes were replaced, or why the canary failed to catch the bug. If the incident document simply says `"recovered, closed,"` those questions easily vanish during shift handoffs and task switches.

Conversely, a team might try investigating every question to achieve `"guaranteed root cause"` before mitigating. While customers suffer impact, that approach unnecessarily prolongs downtime. **Safe recovery does not always require complete knowledge of cause, yet every critical gap must be identified, tracked, and addressed responsibly.**

This lesson belongs to the **Communications and Evidence** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact classification, and Incident Command to investigation, mitigation, and recovery verification—alongside emergency communications, blameless postmortems, runbook improvements, and response drills. Here the focus is **documenting unknowns and follow-up information needed after service recovery**, enabling teams to decide promptly, communicate accurate certainty levels, and never drop post-incident work.

> **Principle:** `"Unknown"` is a valid evidentiary state, not a flaw to hide. Every sufficiently important gap should have **a concrete question, why it matters, current evidence, needed evidence, an owner, priority, review milestone, and closure criteria**. Never turn hypotheses into facts just to make a document look complete.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish verified facts, bounded observations, hypotheses, conflicting data, unknowns, and unrecoverable gaps given current sources.
2. Maintain an *Unknowns & Follow-ups Register* with IDs, clear questions, decision impact, needed evidence, owners, priorities, and statuses.
3. Identify which unknowns **must be clarified before confirming recovery** vs. which can move to post-incident review after impact is mitigated.
4. Locate surviving evidence sources or those nearing retention expiry after rollbacks, restarts, failovers, node replacements, or config edits.
5. Link Unknown IDs with Incident IDs, Evidence IDs, timelines, hypotheses, decisions, actions, and postmortem/action items.
6. Coordinate handoffs across on-call shifts, technical teams, business owners, Security/Privacy, and postmortem owners without unowned questions.
7. Write stakeholder updates with accurate certainty: SLI recovery achieved, impact reconciliation ongoing, root cause unconfirmed.
8. Close gaps with evidence, or log *accepted uncertainty* with an authorized owner and rationale—never deleting questions simply because data is missing.
9. Turn knowledge gaps into telemetry, SLO, runbook, and drill improvements rather than blaming responders.

## 2. Why Maintain an Explicit "Unknowns" Register?

Incident documents usually have **Status**, **Timeline**, **Evidence**, **Decisions**, and **Actions** sections. They answer what happened, what was observed, and what the team chose. Yet unresolved questions often stay scattered across chat messages, comments, or investigators' heads.

A centralized register helps:

- **Transparent decisions:** IC sees unverified risks when locking rollback, failover, `MONITORING`, or `RESOLVED`.
- **Rightful assignment:** transaction consistency goes to Payments SME; clock skew goes to SRE/Platform; personal data goes to Privacy/Security.
- **Preventing data loss:** some logs/traces expire quickly; early tracking identifies which questions need pre-TTL snapshots.
- **Reducing duplicate debate:** incoming shifts see which sources already checked a question, what was found, and why it remains open.
- **Grounded postmortems:** root cause may remain unknown during response; post-incident review retains both supporting hypotheses and refuting evidence.
- **Honest communication:** `"Checkout confirmed operational again; transaction reconciliation still ongoing"` beats declaring `"everything is 100% back to normal"` without evidence.
- **Measurable improvements:** missing telemetry spawns concrete action items with owners and acceptance criteria.

### 2.1. Not Every Question Deserves Its Own Entry

An effective register is not a dump of every passing war-room thought. Add a question when it impacts at least one of these areas:

| Factor | Illustrative question |
| --- | --- |
| **User / data safety** | Are any transactions duplicated, lost, corrupted, or stuck in inconsistent states? |
| **Impact scope & severity** | Which regions, tenants, or cohorts actually experienced errors? |
| **Mitigation / rollback decision** | Did the measure reach all instances, and is there immediate recurrence risk? |
| **Recovery criteria** | Have payment flows and backlogs truly stabilized? |
| **Facts needed for comms** | Within what window did impact start; what can safely be stated to customers? |
| **Cause & recurrence prevention** | Which changes contributed; which guardrails were missing? |
| **Evidence quality** | Are logs/traces complete; are timestamps and version labels trustworthy? |
| **Security & compliance** | Was sensitive data exposed or mis-shared requiring assessment? |

Tangential ideas unrelated to symptoms, lacking material impact, or already in general backlogs can be noted briefly under `"not pursuing"` with rationale. Never let an unbounded list drown out critical safety questions.

## 3. Status Language: Known, Suspected, Unverified, and Unknowable

A common error is dumping everything under `"TBD"` or `"investigating."` That stops readers from separating **nobody checked yet** from **checked but sources conflict**, and **unverifiable because data vanished**.

| Working label | Meaning | Proper phrasing example |
| --- | --- | --- |
| **CONFIRMED_OBSERVATION** | Checked observation within stated source scope and window | "Checkout 5xx in prod/sg rose in 10:04–10:05 UTC bucket, per E04" |
| **PARTIALLY_VERIFIED** | Part of scope checked; remainder unverified | "Synthetic checkout passed in sg; no results yet for eu" |
| **HYPOTHESIS** | Explanation needing test; not yet a cause | "H02: timeouts rose due to new config revision" |
| **UNVERIFIED_REPORT** | Human report or log reference lacking independent check | "Support reports a customer saw double charge; awaiting reconciliation" |
| **UNKNOWN** | Insufficient data to answer yet | "Unknown whether any requests hit old image post-cutover" |
| **CONFLICTING_EVIDENCE** | Sources disagree and need reconciliation | "CD complete 10:03 yet runtime telemetry shows old pod at 10:06" |
| **NOT_OBSERVED** | Searched a source/scope without finding the event | "No 5xx seen in sampled traces E12"; does not mean zero errors existed |
| **NOT_COLLECTED** | Data was not captured when available | "No pre-restart thread dump due to recovery priority" |
| **UNRECOVERABLE_GAP** | Specific data can no longer be obtained from valid checked sources | "Previous container logs gone post-pod replacement and un-ingested by log backend" |
| **NOT_APPLICABLE** | Question inapplicable, with concrete reason | "Schema rollback N/A since release had no migration per manifest E08" |

These labels are **lesson conventions**, not mandatory software standards. Organizations may choose different names while preserving these semantic distinctions.

### 3.1. Unknown Differs from No Problem

- **"No duplicate transactions seen yet"**: maybe only a sample was checked or queues haven't drained.
- **"Unable to determine yet whether duplicates exist"**: reconciliation hasn't finished or data is missing; never infer yes or no.
- **"Zero duplicates found in reconciled set"**: a scoped claim; record dataset, window, and matching rule.
- **"Checked full transaction set in impact scope, zero duplicates found per reconciliation rule X"**: higher confidence, still requires defining `"full"` and source.

Similarly, `"no error logs"` may reflect disabled telemetry, sampling, collector lag, clock skew, or retention—never automatically `"zero errors."`

### 3.2. A Hypothesis Can Survive After Service Recovery

For example, the team disables a feature flag and errors fall. That is **evidence the action reduced impact**, insufficient alone to prove the flag itself was root cause; code behind the flag might have failed, a dependency might have recovered concurrently, or routing changed. Keep:

> "H02: `new-payment-routing` branch relates to timeouts. Supporting: E12 flag-on traces, E17 post-disable metrics. Limits: flag-on cohort carried different traffic; not yet reproduced in controlled environment. Status: OPEN_FOR_POSTMORTEM."

There isn't always a **single root cause**. A postmortem can confirm multiple contributing conditions alongside remaining uncertainties.

## 4. Building an Unknowns & Follow-Ups Register

This holds decision-relevant questions and follow-up information. It should live inside the **canonical incident document** or link clearly to the organization's tracking board. Each question must be narrow enough that whoever takes it knows what to check.

### 4.1. Core Fields

| Field | What to record | Why |
| --- | --- | --- |
| `incident_id` / `unknown_id` | Stable ID, e.g., `INC-20261014-093` / `U03` | Preserves linkage if moved to external tickets |
| `question` | One verifiable question | Avoids vague `"check system more"` |
| `why_it_matters` | Ties to safety, scope, recovery, comms, or root cause | Helps IC prioritize |
| `current_status` | UNKNOWN, PARTIALLY_VERIFIED, CONFLICTING… | Shows progress level |
| `known_facts` | Verified facts with Evidence IDs and scope | Prevents incoming owners from repeating work |
| `hypotheses_or_options` | Possible answers, clearly tagged as hypotheses | Prevents investigation bias |
| `evidence_needed` | Sources, queries, methods, or extra checks needed | Converts questions into concrete tasks |
| `collection_risk_and_ttl` | Expiring data, risky actions, or needed permissions | Prevents missing evidence |
| `priority` | P0/P1/P2 by context and impact | Focuses resources |
| `owner` | One primary accountable person/role | Prevents unowned items |
| `review_at_utc` | Next review/update milestone, not a guaranteed ETA | Sets coordination cadence |
| `closure_criteria` | Verification conditions or how limits are accepted | Stops premature closure on `"looks fine"` |
| `linked_ids` | Evidence, Timeline, Decision, Action, Hypothesis, Ticket | Maintains full audit trail |
| `updated_at_utc` / `resolution` | Change history and sourced outcome | Preserves postmortem context |

Not every item needs a predicted finish date. For external dependencies, set a **next review milestone** and prerequisites to proceed. Forcing ungrounded ETAs breeds false promises and premature closures.

### 4.2. Compact Table for Immediate War-Room Use

| ID | Unresolved question | Why it matters | Status / current evidence | Next step / owner | Review |
| --- | --- | --- | --- | --- | --- |
| U01 | Were any checkout transactions double-created in 10:04–10:24? | Data integrity; may require customer remediation | UNKNOWN; E04 elevated errors, unreconciled | Payments SME reconciles ledger/queue; 11:30Z | 11:30Z |
| U02 | Which version received first failing requests? | Bounds release hypotheses | PARTIALLY_VERIFIED; E06 confirms 80% on v2, missing 20% | Deployment Owner checks runtime logs; 11:15Z | 11:15Z |
| U03 | Were container logs lost during node replacement? | Evidence completeness | NOT_COLLECTED; pod UID E08, log backend unchecked | SRE checks ingestion/retention; 12:00Z | 12:00Z |
| U04 | Why didn't canary alert earlier? | Prevent recurrence | UNKNOWN; E10 had canary gate lacking context | Reliability Lead reviews guardrails post-recovery; next day | 2026-10-15 |

Timestamps in this table are **hypothetical**. Organizations set cadences by severity, risk, shift schedules, and policy. For U01, if ongoing data corruption or financial loss risks remain, the IC may promote it to a **blocker on confirming resolution** rather than deferring to postmortem.

### 4.3. YAML Example of an Unknown Record

~~~yaml
incident_id: INC-20261014-093
unknown_id: U01
question: "Were any checkout transactions processed twice during the impact window?"
why_it_matters:
  - "DATA_INTEGRITY"
  - "CUSTOMER_IMPACT"
current_status: UNKNOWN
known_facts:
  - "E04: checkout 5xx elevated in 10:04-10:24Z"
  - "E09: error rate returned within runbook threshold"
working_hypotheses:
  - id: H03
    statement: "Retries could create duplicate records if idempotency was unstable"
    status: UNVERIFIED
evidence_needed:
  - "Ledger reconciliation by payment idempotency key"
  - "Queue retries/dead-letter in impact window"
  - "Cross-check request IDs and transaction outcomes"
scope:
  service: checkout-api
  environment: prod
  region: sg
  event_window_utc:
    from: "2026-10-14T10:04:00Z"
    to: "2026-10-14T10:24:00Z"
priority: P0
owner_role: Payments SME
review_at_utc: "2026-10-14T11:30:00Z"
collection_constraints:
  security: "Raw financial data viewable only in authorized storage"
  retention: "Check per-source policy; do not export raw ad hoc"
closure_criteria:
  - "Transactions in scope reconciled per approved rules"
  - "Discrepancies logged with owner and remediation plan"
linked:
  evidence_ids: [E04, E09]
  decision_ids: [D05]
  action_ids: [A03]
  followup_ticket: "TICKET-EXAMPLE-093"
updated_at_utc: "2026-10-14T10:40:00Z"
~~~

This is **illustrative data**. Never assume from `priority: P0` that every organization mandates the exact same P0/P1/P2 definitions. What matters is explaining priority by **risk and impact**.

## 5. Prioritizing Investigation: Must Know Now vs. Can Wait

A high-SEV incident can spawn dozens of questions. Classifying by when answers are needed stops investigation from bottlenecking recovery while catching risks after dashboards turn green.

### 5.1. Priority Matrix by Decision Need

| Working level | Characteristics | Example | Handling |
| --- | --- | --- | --- |
| **P0 — safety / recovery** | Unknown directly impacts safety decisions, data loss, ongoing user harm, or severe security | Duplicate transactions, errors spreading to other regions, rollback schema compatibility | IC assigns immediately, tracks in war room; may block incident closure |
| **P1 — key verification** | Needed to describe impact/recovery honestly or complete next steps, without blocking safe mitigation | Affected tenant scope, whether queues drained, which version carries most traffic | Clear owner and review milestone; runs in parallel and continues post-mitigation |
| **P2 — post-incident analysis** | Primarily serves root cause, prevention, or observability quality once service stabilizes | Why canary gate missed signal, why alert lagged two minutes | Moves to postmortem/action tracker with completion criteria |
| **OUT_OF_SCOPE / DEFERRED** | Unrelated to this incident or investigation cost disproportionate | Latency optimization idea unrelated to symptom | Record reason; move to general backlog if useful |

**P0/P1/P2 are illustrative labels.** If payments receive unverified severe impact reports, an item formerly P2 may escalate to P0. Priorities **update with evidence and impact**, never stay fixed by who asked.

### 5.2. Rule: "Never Defer Dangerous Unknowns Into Postmortem"

Questions touching data, security, or recovery can **block** confirming `RESOLVED` or demand dedicated monitoring:

- Could **transactions have been duplicated** or ledgers left inconsistent?
- Is an unchecked region/cohort still suffering impact?
- Did failover restore the primary path while stranding queues/backlogs?
- Did mitigation introduce a new risk needing an active on-call owner?
- Is it unknown whether exposed credentials remain live or who accessed them?
- Do SLIs look `"clean"` only because traffic shifted away or request count dropped near zero?

The IC must check approved recovery criteria and organizational risk appetite. Not every open question blocks `RESOLVED`: for instance, an unresolved root-cause nuance can move into the postmortem once recovery and customer data integrity pass verification.

### 5.3. Investigations Carry Cost and Risk

Answering an unknown might require memory dumps, database queries, replays, or production config edits. **Never execute risky production actions merely to clear an UNKNOWN label.** Require an owner, impact evaluation, authorization, safety plan, and sign-off. If a check is safe only in staging or off-peak, record the limit and follow-up milestone instead of forcing execution now.

## 6. Separating Mitigation, Recovery, Incident Closure, and Root Cause Conclusion

These milestones are **different states**. A team can complete one while root-cause questions stay open, yet cannot skip essential recovery conditions.

~~~mermaid
flowchart TD
    A["Symptom detected"] --> B["IC confirms impact and picks measure"]
    B --> C["Mitigation: rollback/failover/flag/traffic control"]
    C --> D["Monitor SLIs, synthetics, data, backlog"]
    D --> E{"Recovery criteria and risk acceptable?"}
    E -- "No" --> F["Continue response, update P0 unknowns"]
    F --> B
    E -- "Yes" --> G["IC logs recovery decision and moves to monitoring/resolved per policy"]
    G --> H["Post-incident: backfill evidence, analyze cause"]
    H --> I["Postmortem, action items, close unknowns/accepted gaps"]
~~~

### 6.1. Four Statements Never to Substitute for One Another

| Statement | What it asserts | What it does **not** assert |
| --- | --- | --- |
| "Mitigation deployed" | Action ran within a scope, job completed | Measure eliminated errors |
| "SLIs back to target" | Metric in measured scope and window met defined criteria | All transactions, data, and cohorts are healthy |
| "IC confirmed recovery" | Recovery criteria verified and accepted under authority | Root cause completely known |
| "Root cause confirmed" | Technical conclusion backed by evidence | All follow-up action items finished |

An incident can sit in `MONITORING` even after service capacity improves, while stability windows and backlogs are verified. Once `RESOLVED`, deep investigation moves to postmortem while customer/data risks remain tracked through proper workflows with explicit owners and statuses.

### 6.2. Recovery Acceptance Checklist Including Unknowns

During status transitions, the IC can require:

1. **SLIs:** error rate/latency/availability within runbook window, retaining traffic count and scope.
2. **Synthetics / business flow:** users complete primary journeys—not just pod/health endpoints returning 200.
3. **Backlog / retries:** queues, jobs, retries, and dead-letter queues healthy, with owners for any remainder.
4. **Data:** required integrity/idempotency/transaction reconciliation checks passed or accepted under authorized risk governance.
5. **Rollout / config:** runtime genuinely on target version/flag/routing; avoid mistaking CD `SUCCESS` for traffic state.
6. **Scope:** key regions/tenants/cohorts verified; unverified spots explicitly noted.
7. **Open risks:** remaining P0 unknowns, who signed off on exceptions, what supplemental monitoring runs.
8. **Communications:** Communications Lead uses only grounded timestamps/scope; next update scheduled.

Never invent a `"10-minute wait"` as a universal standard. Real systems apply approved SLOs, error budgets, transaction criticality, and runbooks.

## 7. Finding and Preserving Evidence After Service Recovery

After rollback, restart, or node replacement, some sources may be **gone**. Hence flag questions needing volatile data **during the incident** and capture safely when feasible. Even after recovery, many sources remain available to backfill.

### 7.1. Post-Incident Source and Question Table

| Question | Usable sources | Caveats |
| --- | --- | --- |
| Where did errors start? | Pre/during/post metrics, request logs/traces, synthetics | Metric buckets give windows only; trace sampling; clock skew |
| Which version actually ran? | CI/CD, artifact digests, pod/`imageID`, ingress traffic split, app version labels | Tags/release jobs do not prove actual serving |
| Were there config changes? | Feature flag/config audits, runtime revisions, IaC applies, cloud events | Publish differs from effective; some audits carry TTLs |
| Were logs lost on pod replacement? | Centralized logs, container runtime events, node/pod UIDs, collector error metrics | Un-ingested logs may be unrecoverable |
| Who or which cohort was impacted? | Business metrics, service logs, permissioned support tickets | PII, sampling, and cohort skew |
| Were transactions duplicated/lost? | Ledgers, idempotency records, queue retries, reconciliation jobs | Needs business owner and safe workflow; never dump sensitive data |
| Why didn't canary alert? | Gate config, canary events/audits, metric labels, traffic volume | Could stem from tiny denominator, selector, or threshold |
| When did it recover? | SLIs/stability windows, synthetics, business owner confirmation | Alert cleared is not automatically impact end |
| Are there security risks? | Access audits, credential usage, Security cases | Restricted workflow; keep raw secrets out of incident doc |
| Why was triage slow? | Alert/delivery/ack timestamps, decision logs, on-call routing, war room | Avoid individual blame when examining workflows |

### 7.2. Expiring Evidence: Prioritize Before It Vanishes

Some log/trace backends hold short hot retention or downsample resolution. Unknown registers should include:

- `data_source`: system holding the evidence.
- `earliest_relevant_time_utc` / `latest_relevant_time_utc`: window to preserve.
- `retention_policy_ref` and **expected expiry time**, if confirmed from policy.
- `collection_owner` and access status.
- `safe_export_or_snapshot_needed`: is a copy genuinely needed?
- `preservation_approval`: authorized approver when required.
- `data_sensitivity` and permitted storage location.
- `limits_if_missing`: if source expires, which conclusions cannot be verified?

Never dump gigabytes of raw logs to personal folders `"to be safe."` Define purpose, narrow scope, strip sensitive data, and set separate copy retention per policy. When sources are gone after valid checks, mark `UNRECOVERABLE_GAP`—never invent numbers from memory.

### 7.3. Caution When Investigating Post-Recovery

Post-incident review does not turn production into an unrestricted lab. Actions like replaying transactions, retrying webhooks, toggling feature flags to reproduce errors, or running database migrations can impact users. Therefore:

- Prefer read-only analysis, observability stores, or staging/sandbox with appropriate data.
- Ensure any replay enforces idempotency and sends zero live transactions/messages without approval.
- Log hypothesis, test, stop conditions, and owner.
- If production actions are needed, follow change management/Incident Command or authorized workflows—never act merely `"to finish the postmortem."`
- Separate simulation findings from production events; reproducing a similar bug does not automatically prove the entire outage shared that exact cause.

## 8. Recording Exact Certainty Levels Without Inventing Numbers

An unknown often takes quantitative form: `"How many requests failed?"`, `"How many customers?"`, or `"How long was it down?"` Answers must reflect **measurement definitions, coverage, and error margins**.

### 8.1. Affected Transaction Count Example

Suppose logs show 120 failed checkout requests in the suspect window, yet the system retries and one customer may send multiple requests.

- **Known:** 120 HTTP requests returned errors under query Q01 filters.
- **Unknown:** how many distinct transactions, how many customers, whether retries eventually succeeded.
- **Must not infer:** `"120 customers lost money"` or `"120 transactions permanently failed."`

Next check correlates request IDs → payment idempotency keys → transaction outcomes in permissioned business sources. Afterwards, record **dataset scope**, deduplication logic, and missing records.

### 8.2. Impact Duration Example

Suppose the first elevated 5xx metric bucket is `10:04–10:05Z`, synthetics passed in `10:26–10:27Z`, and exact intra-bucket boundaries are unknown. Do not assert second-level downtime.

Write instead:

> "Per metric E01 and synthetic E12, impact onset falls within or near bucket 10:04–10:05 UTC; recovery criteria observed in bucket 10:26–10:27 UTC. Estimated duration from bucket bounds is roughly **21–23 minutes**, assuming boundary signals represent full impact scope; exact timestamps remain unverified."

Boundary math: minimum `10:26 − 10:05 = 21 minutes` and maximum `10:27 − 10:04 = 23 minutes`. This is purely a **bucket-based model**, not hard downtime proof if alerts, traffic, or telemetry have gaps. Explicitly note assumptions and any clock-skew/aggregation caveats.

### 8.3. Conflicting Evidence Must Be Preserved

Example:

- Dashboard A shows error rate back under threshold at 10:21 UTC.
- Dashboard B shows gateway retries still elevated until 10:27 UTC.
- Support receives customer tickets until 10:35 UTC.

Never cherry-pick whichever milestone looks prettiest. Sources may measure **different things**: HTTP 5xx, retry rate, and customer ticket submission lag. Unknown U05 asks: `"Which recovery criteria suffice to lock impact end and which cohorts are represented?"` Technical Lead, Verification Owner, and IC resolve it together with explicit sources and timestamps.

## 9. Post-Recovery Workflow for Unknowns

Questions need a **clear lifecycle**. If all items sit in `"OPEN"` until someone deletes them from a table, nobody knows what was checked, what is waiting on permissions, or what cannot proceed due to missing data.

### 9.1. Workflow Status Differs from Knowledge Status

Separate two axes:

**Knowledge status** states what the team knows: `UNKNOWN`, `PARTIALLY_VERIFIED`, `CONFLICTING_EVIDENCE`, `CONFIRMED_OBSERVATION`, `UNRECOVERABLE_GAP`.

**Workflow status** states processing progress:

| Workflow status | When used | Transition condition |
| --- | --- | --- |
| **OPEN** | Newly logged question, no active owner yet | Assign priority, owner, and verification check |
| **IN_PROGRESS** | Owner actively reconciling or running approved check | Add Evidence IDs/findings and `updated_at` |
| **BLOCKED** | Missing permission, source, approval, or safety precondition | Log exact blocker, escalation owner, and review milestone |
| **AWAITING_EXTERNAL** | Waiting on provider, customer, or business team | Record who was asked, request ID, follow-up milestone; no fake ETA |
| **READY_FOR_REVIEW** | Findings and evidence ready for specialist verification | Reviewer checks sources, scope, assumptions, and conclusion |
| **CLOSED_VERIFIED** | Answered sufficiently per closure criteria and sources | Log resolution, Evidence IDs, confirmer, timestamp |
| **CLOSED_ACCEPTED_LIMITATION** | Cannot/should not investigate further and residual risk accepted by authority | Record reason, lost data, impact, approver, and compensating controls |
| **CLOSED_NOT_APPLICABLE** | Question no longer relevant on concrete grounds | Record basis and verifier |

Never have an empty `"DONE"` button just to tidy a dashboard. If logs vanished, it is **not `CLOSED_VERIFIED`**; it may be `CLOSED_ACCEPTED_LIMITATION` once risks are weighed and signed off by authority. Closed questions can **reopen** with new evidence, keeping clear edit history.

### 9.2. Lifecycle Flow

~~~mermaid
flowchart TD
    A["Log question and impact reason"] --> B["Assign owner, priority, needed evidence, review time"]
    B --> C{"Immediate risk to current recovery?"}
    C -- "Yes" --> D["IC handles as P0; do not blindly defer"]
    C -- "No" --> E["Hand off to postmortem or monitoring owner"]
    D --> F["Safely collect/reconcile evidence"]
    E --> F
    F --> G{"Meets closure criteria with evidence?"}
    G -- "Yes" --> H["Reviewer verifies, CLOSED_VERIFIED"]
    G -- "No: paths remain" --> I["BLOCKED / IN_PROGRESS; re-review"]
    I --> F
    G -- "Impossible or not worth pursuing" --> J["Assess risk and uncertainty"]
    J --> K{"Authorized role accepts?"}
    K -- "Yes" --> L["CLOSED_ACCEPTED_LIMITATION with rationale and controls"]
    K -- "No" --> I
    H --> M["Update incident/postmortem/action items"]
    L --> M
~~~

`IN_PROGRESS` requires real progress: sources checked, queries, findings, or blockers. Dragging a card into `"In Progress"` proves no evidence by itself.

### 9.3. One Unknown Can Spawn Multiple Action Types

| Investigation outcome | Converts into what task? | Example |
| --- | --- | --- |
| Needs **one-time answer** | Investigation task | Reconcile 500 transactions inside incident scope |
| Needs **fallout remediation** | Remediation task | Refund/adjust failed transactions per business workflow |
| Needs **permanent system fix** | Corrective/preventive action | Add idempotency guard and retry-failure tests |
| Missing telemetry | Observability improvement | Attach version/flag cohort labels to metrics/traces |
| Missing response step | Runbook/drill action | Add pre-restart snapshot step and drill rollback |
| Acceptable residual risk | Risk acceptance / monitoring record | Keep cohort monitoring until next review cycle |

Never hide concrete work behind one generic `"Investigate root cause"` ticket. Unknown U01 can close once **impact scope is verified**, while action item `"add idempotency tests"` stays OPEN until built and tested. The two carry different closure criteria.

### 9.4. Closure Criteria Must Be Verifiable

Question:

> "Were any payment transactions duplicated?"

Avoid closure criteria like `"team feels okay."` Better criteria:

> "Payments SME reconciled transactions in the affected cohort/window via transaction ID and idempotency key against primary ledger, verified settlement/void/refund states per procedure, recorded checked counts, discrepancies, unresolved items, and evidence IDs; authorized owner accepts residual risk."

If full reconciliation isn't possible yet a sample suffices for decisions, log coverage and rationale. Never turn `"checked 10 samples"` into `"zero duplicates across the entire incident."`

## 10. Running an Immediate Post-Recovery Sync

Once impact subsides and the IC confirms appropriate criteria, hold a brief sync to **lock down what is known and unknown** before disbanding the war room. This is not a full postmortem, but the **handoff bridge between response and learning**.

### 10.1. What the Brief Sync Must Answer

1. **By what criteria did we recover?** SLIs, synthetics, business validation, backlogs, and scope.
2. **Which P0s remain open?** Any customer data, security, or traffic branches with immediate risk?
3. **Which questions rely on expiring TTL sources?** Who can capture them and where do they store per policy?
4. **Which hypotheses were tested and with what outcomes?** Include refuting evidence and ineffective actions.
5. **Who owns each unknown?** Assign one accountable owner, collaborators, and reviewers if needed.
6. **What uncertainties must be communicated?** Impact window, user counts, root-cause confidence.
7. **When is the next review?** Tailored to severity/source/team, without unfounded ETAs.
8. **What are the canonical records?** Incident doc, unknown register, action tracker, and postmortem.

### 10.2. Post-Recovery Handoff Template

~~~markdown
## Recovery-to-follow-up handoff — INC-20261014-093

Recovery confirmed by IC at: <UTC and decision ID>
Scope verified: <service, route, region, traffic cohort>
Evidence: <SLI, synthetic, business checks, backlog, absolute windows>
Remaining active risks: <P0 items or explicit "none identified within checked scope">

### Open unknowns
| U ID | Question | Priority | Evidence needed | Owner | Review at UTC |
| --- | --- | --- | --- | --- | --- |
| U01 | ... | P0 | ... | ... | ... |
| U02 | ... | P1 | ... | ... | ... |
| U03 | ... | P2 | ... | ... | ... |

### Preservation risks
- Logs/traces/events expiring: ...
- Safe export/snapshot approved by: ...
- Restricted evidence and access: ...
- Known missing evidence: ...

### Postmortem and communications
- Root cause status: CONFIRMED / WORKING_HYPOTHESIS / UNKNOWN
- Customer impact statement approved: ...
- Next stakeholder update: ...
- Postmortem owner, review milestone, action tracker: ...
- Next on-call or business owner acceptance: ...
~~~

This template needs no PII/secrets. If a U ID involves sensitive data, general docs state only **risk category and restricted Evidence ID**, never copying raw account/transaction lists.

### 10.3. "No Owner" Is a Real Blocker

For example, an incident spans overnight; Scribe writes `"need to reconcile queue"` with nobody assigned, and the morning responder doesn't know which source to query. U01 must sit in `BLOCKED: OWNER_NOT_ASSIGNED` and be escalated immediately by the IC or coordinating team, not left as a casual footnote.

If an owner goes on leave or rotates off shift, do not leave the old name in the table. Perform an **explicit handoff** confirming the new owner accepted, still holds valid permissions, knows the scope, and sees the next checkpoint. Never use the departing person's personal account to read data.

## 11. Role Responsibilities Across Response, Review, and Stakeholders

| Role | Responsibilities regarding unknowns |
| --- | --- |
| **Incident Commander** | Prioritizes P0s, decides which risks affect recovery/closure, assigns owners, confirms handoff within authority |
| **Scribe** | Records U IDs, sources, UTC timestamps, statuses, links to E/D/A/H, correction history; avoids making specialist conclusions |
| **Technical Lead** | Translates technical questions into hypotheses with predictions, checks, sources, and safety conditions |
| **On-call SRE / Observability Owner** | Pulls logs/metrics/traces, verifies clocks/sampling, flags TTLs and telemetry gaps |
| **Service / Deployment Owner** | Cross-checks commits/builds/artifacts/runtime/configs/flags; confirms effective changes |
| **Business / Data / Payments SME** | Reconciles transactions, data, user impact, and backlog states |
| **Verification Owner** | Confirms unclear SLI/synthetic recovery criteria; never equates `"job green"` with `"service green"` |
| **Communications Lead** | Drafts audience-appropriate updates, separating knowns from unconfirmed claims, logging sent history |
| **Security / Privacy Owner when relevant** | Handles access/sensitive-data unknowns via dedicated channels without broadcasting raw evidence |
| **Postmortem Owner** | Aggregates open U IDs, analyzes contributing conditions, determines where long-term action items live |
| **Action Owner / Reviewer** | Completes evidence gathering, undergoes review, updates outcomes, alerts if closure criteria are unreachable |

Roles can overlap, yet every unknown needs **one single-point accountable owner**. If a question depends on an external vendor, an internal owner still tracks the request, evaluates the vendor's reply, and flags limits—never offloading accountability onto an external partner who hasn't accepted it.

### 11.1. When Ownership Shifts from IC to Postmortem

During active response, the IC sets priorities and executors respond on incident cadence. Once the incident closes per process, the Postmortem Owner or Service Owner usually manages the investigation backlog, yet the IC must still verify a **clean handoff**. Never wait until the postmortem meeting to ask `"who saved the logs?"` if retention expires before that meeting.

Unknown U05 on retention policy may go to Records Owner, while U06 on root cause goes to Technical Lead. Avoid dumping all questions onto one person simply because they acted as Scribe.

## 12. Communicating Knowns, Unknowns, and Update Schedules

Incident communication goes beyond `"investigating"` and `"resolved."` Upon confirming recovery, stakeholders want to know: **impact scope, whether fallout remains, whether cause is clear, and when the next update arrives**. A strong update acknowledges uncertainty without turning into a vague apology.

### 12.1. Phrasing Matched to Evidence Level

| Confirmation level | Recommended phrasing | Phrasing to avoid |
| --- | --- | --- |
| Measured one SLI in scope | "Checkout error rate in prod/sg fell below threshold in monitoring window E17" | "All users globally are back to normal" |
| Ran synthetics on one flow | "Synthetic checkout passed checks in cohort A" | "Every transaction and every account is safe" |
| Impact start undetermined | "First telemetry signal falls in 10:04–10:05 UTC bucket; exact onset under review" | "Incident began at exactly 10:04:00.000 UTC" |
| Root cause unconcluded | "We are examining contributing factors; no final conclusion yet" | "Definitely caused by the new deploy" |
| Transaction reconciliation ongoing | "Service is processing transactions; reconciliation of requests in impact window continues" | "Zero data affected" before checking |
| Source data lost | "Partial logs from replaced nodes unavailable; team using central telemetry and supplemental checks" | "No logs because system had no errors" |
| External dependency | "Awaiting verification from provider; next progress update at…" | "Will have exact answer in 15 minutes" without basis |

### 12.2. Sample Internal Update After Errors Subside

> "10:42 UTC — Error rates and synthetic checkout in sg met initial monitoring criteria after shifting traffic back to the prior payment path. IC maintains `MONITORING` status while Payments SME reconciles retry transactions, SRE verifies live versions and short-TTL log sources. No final root cause conclusion yet. Unknowns U01 (transaction integrity) and U03 (missing logs) have assigned owners and review milestones; verification outcomes will be added to the incident record."

This states **what was achieved**, **what remains unfinished**, and **who acts next**. No customer account IDs or raw logs are needed for stakeholders to understand the picture.

### 12.3. External Update After Recovery Confirmation

> "Payment service has resumed normal operation within monitored scope and we continue observing stability. We are reviewing transactions occurring during the affected window to identify whether any require follow-up handling. We will share further updates via official status channels once verified findings are available."

Tailor exact notices to actual impact scope, policy, and approvals. **Never say `"zero corrupted transactions"` while reconciliation is still running.** If individual customer outreach or regulatory notice is triggered, Communications Lead and authorized units handle it through proper workflows.

### 12.4. Update Schedules Differ from Conclusion ETAs

A question may lack a reliable completion estimate, especially with external dependencies or lost logs. Commit to **when the team will next report progress**, not a promised conclusion without basis:

- Grounded: "We will review U04 at 15:00 UTC and share status/findings."
- Ungrounded: "Root cause will definitely be identified by 15:00 UTC."

In reports, if a U ID sees zero progress, state the blocker and next step—never leave it blank because `"nothing new."`

## 13. End-to-End Scenario: Checkout Recovers Yet Multiple Gaps Remain

The following scenario is **hypothetical for learning**, depicting no real system. On 2026-10-14, `checkout-api` in Singapore suffers elevated HTTP 5xx. Incident ID `INC-20261014-093`. A feature flag was enabled near onset, an app rollout finished, and a node auto-replaced during mitigation.

### 13.1. Milestones and Checked Facts

| UTC 2026-10-14 | Event | ID | Certainty level |
| --- | --- | --- | --- |
| 09:54 | CD deploy job checkout v2.7.1 reports complete | E01 | Job complete; **does not** assume 100% traffic uses new code |
| 10:01 | Audit records rule `new-payment-routing` published | E02 | Publish time; must verify actual variant |
| 10:04–10:05 | 5xx rises on `POST /checkout` in sg | E03 | Metric bucket observation; exact impact start unknown |
| 10:07 | Alert fires; on-call acknowledges | E04 | Monitoring detection milestone |
| 10:09 | IC declares provisional SEV-2, assigns Scribe, Technical Lead | D01 | Coordination established |
| 10:12 | SRE verifies most traffic runs v2.7.1 | E05 | Measured scope; a few instances unverified |
| 10:16 | Sample flag-on traces show timeouts at payment dependency | E06 | Sampled observation; not yet root cause |
| 10:18 | Platform reports old node replaced; previous container logs gone | E07 | Local state gap present |
| 10:20 | IC conditionally approves disabling flag after Payments SME checks in-flight transaction risk | D02 | Impact-reduction decision; cause unconcluded |
| 10:22 | Audit and telemetry confirm new branch disabled in checked scope | E08 | Effective variant in monitored region/window |
| 10:35 | 5xx/latency SLIs meet simulation runbook criteria across observation window | E09 | Service metrics recovered in measured scope |
| 10:40 | Synthetic checkout and dependency health pass | E10 | Test flow succeeded |
| 10:50 | Retry backlog shrinks and ledger reconciliation starts | E11 | Full transaction integrity unverified yet |
| 11:00 | IC moves to monitoring, mandates P0 review | D03 | Does not equate monitoring with resolved |
| 11:20 | Payments SME confirms zero double settlements in reconciled set; 4 pending transactions have owners and approved risk controls. IC decides resolved per hypothetical runbook | E12, D04 | Business and root-cause follow-ups remain; resolved decision valid only if recovery criteria and authority permit |

Criteria and durations in this example are **hypothetical**, not universal rules for all payment services.

### 13.2. Unknown Register at 10:40 UTC

| ID | Question | Status at 10:40 | Priority | Owner and next step |
| --- | --- | --- | --- | --- |
| **U01** | Were any transactions duplicated or inconsistent during error window? | UNKNOWN; E11 awaiting reconciliation results | P0 | Payments SME checks ledger/queues; clarify before locking resolved |
| **U02** | Exactly when did errors start and how many customers were affected? | PARTIALLY_VERIFIED; buckets and request counts only | P1 | Data Analyst + SRE analyze metrics and cohorts |
| **U03** | Did the first failing requests run v2.7.1 and flag-on? | PARTIALLY_VERIFIED; E05/E06 cover subset only | P1 | Deployment Owner + Technical Lead check version/variant per request |
| **U04** | Why did disabling the flag reduce 5xx? | HYPOTHESIS; E06/E08/E09 support yet mechanism unconfirmed | P2 | Technical Lead checks timeouts/retries and dependency state |
| **U05** | Do any valid sources retain container logs from before node replacement? | NOT_COLLECTED; E07 logs local loss | P1 | Platform SRE checks collectors/central logs and retention limits |
| **U06** | Why did canary miss the signal? | UNKNOWN | P2 | Reliability Lead reviews thresholds/sampling/traffic |
| **U07** | Did war-room trace exports contain credentials or PII? | UNVERIFIED_REPORT | P0 if mis-sharing signs appear | Security/Privacy Owner reviews links/ACLs; never paste raw into chat |

These IDs are independent. Never `"close all"` merely because E09 shows errors dropped. Root-cause question U04 can move to postmortem; transaction-data question U01 can directly gate recovery sign-off. U07, if showing leak signs, triggers a dedicated escalation track.

### 13.3. Updates After 11:20 UTC

Suppose the team receives the following **hypothetical** results:

- **U01:** Payments SME reconciles 4,200 payment attempts in the defined window; 32 retry attempts across 18 transaction IDs, yet **zero double settlements found** within reconciled scope per rule R-01. Four pending transactions require tracking; pending resolution is tracked via a dedicated ticket with owner and completion criteria.
- **U02:** Data Analyst estimates impacted cohort from metrics and transaction store; because user-ID telemetry was partially missing, reports **an estimated range** rather than an exact customer count.
- **U03:** App logs by version/flag covered only partial requests, unable to reconstruct exact first-serving; logs limited conclusion and instrumentation improvement item.
- **U04:** Root cause unconcluded; dependency timed out yet why flag-on traffic suffered remains unverified. Moves to postmortem with competing H02/H03.
- **U05:** Central log backend keeps general data and some pod logs, yet lacks previous container logs prior to node replacement; logs gap and impact on conclusions.
- **U06:** Canaries carried too little traffic for the failing payment route; logged as **hypothesis needing verification** via config and request counts, not immediate conclusion.
- **U07:** If Security confirms no mis-sharing within the audited scope, close with scoped finding; if data is insufficient, keep OPEN with owner and next review.

For U01, never write `"no transactions were affected"` since 4 stay pending and reconciliation carries assumptions. Move pending handling to a ticket with an owner; U01 closes only when its own closure criteria pass or residual risk is accepted by authority.

### 13.4. An Entry Still Open Despite Partial Evidence

~~~yaml
incident_id: INC-20261014-093
unknown_id: U01
question: "Were any transactions duplicated or left inconsistent?"
workflow_status: IN_PROGRESS
knowledge_status: PARTIALLY_VERIFIED
resolution:
  verified_scope: "Payment attempts in prod/sg, window 10:04-10:24Z"
  method: "Reconciled idempotency key, ledger, and settlement per rule R-01"
  checked_attempts: 4200
  retry_attempts: 32
  retry_transaction_ids: 18
  double_settlements_found_in_checked_scope: 0
  pending_transactions: 4
  residual_action: "PAYMENTS-TICKET-EXAMPLE-4"
  limitations:
    - "Do not extrapolate result to other regions or periods"
    - "Pending transactions retain an owner for continued reconciliation"
evidence_ids: [E12, E13]
reviewed_by_role: Payments SME
reviewed_at_utc: "2026-10-14T11:18:00Z"
recorded_at_utc: "2026-10-14T11:20:00Z"
~~~

This record **intentionally stops short of absolute claims**: reconciliation confirmed a narrow result within checked attempts while 4 pending transactions remain. Since U01 asked about consistency broadly, U01 stays `IN_PROGRESS / PARTIALLY_VERIFIED` until closure criteria finish or authorized roles accept remaining risk. You can split U01a for double settlements and U01b for pending items while keeping links, history, and owners—**never narrow the question after seeing the results just to mark it done**. Marking an incident resolved is a service-recovery decision, not an automatic closure of open reconciliation work.

### 13.5. Writing the Current Conclusion for a Postmortem

> "Disabling `new-payment-routing` coincided with error rates falling in the monitored region, and telemetry showed higher timeouts in flag-on requests. These observations support the hypothesis that the new routing branch was involved, yet current evidence cannot confirm a single root cause. We continue examining dependency timeouts/retries and rollout guardrails; local state from the replaced node cannot be fully reconstructed. Transaction reconciliation continues via business workflows with dedicated owners for remaining pending cases."

This wording avoids blaming whoever enabled the flag. It documents **impact, facts, limits, safe actions, and improvement direction**.

## 14. When Data Is Gone or Final Conclusions Remain Uncertain

Sometimes an unknown cannot be fully resolved: logs rotated out, sampled traces missed the request, source clocks skewed without sync history, vendors kept no detailed events, or production reproduction is too risky.

### 14.1. What to Write Instead of "Could Not Investigate"

A `CLOSED_ACCEPTED_LIMITATION` entry needs:

1. **What remains unknown:** narrow question and which conclusions it affects.
2. **Which sources were checked:** Evidence IDs, queries/time ranges, tools, and negative results if any.
3. **Why work cannot continue:** data past TTL, no valid permission, unacceptable reproduction risk, or disproportionate cost.
4. **Residual risk:** recurrence likelihood, consequence if hypothesis is wrong, user scope.
5. **Compensating controls:** extra monitoring, guardrails, rollout limits, runbooks, alerts, or safe staging tests.
6. **Accepting authority:** role name, decision ref, UTC timestamp.
7. **Reopen triggers:** new evidence, recurring incident, or rising risk.
8. **Review schedule** if appropriate.

Never delete unknowns from history. A well-documented gap can matter more than an evidence-free root cause: it tells **the team what to instrument next time**.

### 14.2. Never Use "Probable Root Cause" as a Closure Trophy

When multiple hypotheses remain plausible, write:

| Hypothesis | Supporting | Refuting / missing | Status |
| --- | --- | --- | --- |
| H01: Code v2.7.1 caused timeouts | Errors rose after rollout; some traces from new version | Incomplete cohort split; concurrent flag edit | Unconcluded |
| H02: Flag rule enabled payment path intolerant of timeouts | Higher errors in flag-on; dropped after disable | Cohorts differ; dependency also fluctuated | Testing |
| H03: External dependency degraded independently of release | Traces show dependency timeouts | Unchecked callers with unchanged code; no vendor report yet | Awaiting evidence |
| H04: Node pressure caused general errors | Node replacement happened in same window | Errors hit subset of requests; old node logs lost | Insufficient current evidence |

Postmortems can note qualitative confidence and contributing conditions, yet **never invent percentages** without matching models and data. The goal is upgrading decisions and designs, not pinning a neat root-cause badge.

### 14.3. Protecting Safety and Sensitive Data

If an unknown asks `"Which accounts saw duplicate transactions?"`, raw ledgers or traces hold customer data. Put only record IDs, aggregates, and scoped conclusions into the incident document. Raw lists stay in policy-restricted storage—never paste into open war rooms. Credential-exposure unknowns follow dedicated security workflows; never put raw secrets inside the question field.

Never extend retention against policy just because an unknown remains open. If evidence must stay for investigation, ask Records/Security/Data Owner to approve scope, purpose, storage, and duration; otherwise document limits and rely on valid surviving sources.

## 15. Common Pitfalls and Fixes

| Mistake | Impact | Fix |
| --- | --- | --- |
| `"Incident is green so no need to track unknowns"` | Drops reconciliation, hinders learning | Recovery-to-follow-up handoff, owners, and review times |
| Writing `"TBD root cause"` without concrete question | Nobody knows what source to check | Write hypothesis, prediction, needed evidence, and reviewer |
| Turning hypotheses into facts | Wrong rollback, wrong comms, or biased postmortem | Tag HYPOTHESIS with supporting/refuting sources |
| Deleting unknown when logs expire | Hides missing evidence and skips telemetry fixes | `UNRECOVERABLE_GAP` + impact and action item |
| Marking DONE just because a ticket was filed | Ticket sits untouched; question unanswered | Track ticket, owner, closure criteria, and evidence |
| Assigning one owner to dozens of cross-domain questions | Bottleneck, missed risks | Route by service/business/security with one accountable owner per item |
| Missing review milestones | Items forgotten after shift handoff | `review_at` UTC and overdue escalation |
| Promising ungrounded conclusion ETAs | Untrustworthy comms | Promise progress updates; log dependencies/blockers |
| Closing incident without checking business flows | Lingering user harm or bad data | Recovery acceptance criteria and P0 unknown review |
| Conversely, waiting for perfect root cause before mitigating | Prolongs downtime | Restore service safely; keep hypotheses for postmortem |
| Checking only 5xx post-failover without traffic volume | False recovery when source lost traffic | Check RPS, target region, synthetics, backlog |
| Saying `"120 users failed"` from 120 requests | Misjudges impact and messaging | Deduplicate/check idempotency and state scope |
| Treating metric bucket timestamp as exact second | Broken timeline/MTTR | Record intervals and clock/instrumentation limits |
| Saving only evidence backing the first guess | Confirmation bias | Log negative evidence and competing hypotheses |
| Forgetting trace/log TTLs | Vital data purged before postmortem | Preservation priorities, approved snapshots/retention |
| Dumping all raw logs to beat TTL | Leaks PII, adds risk and cost | Minimum export, ACLs, policy/approval |
| Replaying live transactions to verify root cause | Risks creating new production outage | Safe testing, sandbox, and proper approvals |
| Verbal handoffs without U IDs | Incoming shift re-asks and repeats work | Central register, linked evidence, acceptance |
| Mixing preventive action items with investigation tasks | Finishing one misread as finishing all | Separate task types and closure criteria |
| `"Cannot determine"` without rationale | Team unsure whether to reinvestigate | Log checked sources, constraints, risk acceptance, reopen triggers |
| Announcing `"zero data impacted"` prematurely | Untrue, damages trust | State reconciliation status and verified limits |

## 16. Hands-On Exercise: Building a Post-Recovery Unknowns Register

### 16.1. Scenario

You are the Scribe during a login incident in the Singapore region. The facts below are **hypothetical**:

~~~text
09:00 UTC | Git/CI: auth-api image v3.4.1 built.
09:04 UTC | CD: rollout job reports success in prod/sg.
09:06 UTC | Feature service: enabled new-auth-flow for 30% cohort.
09:08-09:09 UTC | Monitoring: /login 5xx increased in 1-minute bucket.
09:10 UTC | Alert fired, on-call paged.
09:12 UTC | IC declared SEV-2, assigned Auth TL to investigate.
09:15 UTC | Sample flag-on trace: timeout at identity dependency.
09:18 UTC | Failing pod replaced by platform; previous container logs gone.
09:20 UTC | IC approved disabling flag per runbook after checking session fallback.
09:22 UTC | Flag audit reports publish OFF; actual evaluation unchecked.
09:30 UTC | Overall 5xx fell, yet RPS also dropped 40%.
09:35 UTC | Synthetic login passed 3 runs from sg probe.
09:40 UTC | IC moved to MONITORING, did not confirm RESOLVED.
09:45 UTC | Support reports users still forced to re-login repeatedly.
10:00 UTC | Auth SME proposes closing incident since "dashboard is green."
~~~

### 16.2. Tasks

1. Create at least **six Unknown IDs** and classify P0/P1/P2 by impact—covering flag effectiveness, actual runtime image, affected user count, session consistency, lost logs, and root cause.
2. Identify which unknowns **must be checked before IC confirms resolved** per login safety/session criteria. Separate them from postmortem research questions.
3. Build an `Unknowns & Follow-ups Register` table with question, current facts/E IDs, needed evidence, owner, review time, and closure criteria.
4. Give three safe checks for the symptom **5xx fell yet RPS also dropped 40%**; avoid concluding users recovered from error rate alone.
5. Draft a five-sentence internal update stating knowns, unknowns, actions, owners, and next update time.
6. Assuming old node logs are unrecoverable: write an `UNRECOVERABLE_GAP` entry and an improvement action item so evidence isn't lost next time.
7. Point out potential **inference biases** when timestamps/canary cohorts remain unverified.

### 16.3. Suggested Answer Key: Unknown Register

| U ID | Question | Priority | Evidence needed | Owner and closure |
| --- | --- | --- | --- | --- |
| **U01** | Have actual flag evaluations in prod/sg reverted to OFF across the entire target cohort? | P0 | Rule revision audit + runtime actual-variant telemetry across instances; error rate by variant | Feature Owner; closes when target variant confirmed and fallback safe |
| **U02** | Did any sessions lose consistency or enter re-login loops after flag rollback? | P0 | Session/auth metrics, multi-session synthetics, ticket cohorts, data owner sign-off | Auth SME; closes per session correctness criteria |
| **U03** | Why did 5xx drop while RPS fell 40%? Was traffic dropped or rerouted? | P0/P1 by scope | Ingress request counts, client success, region splits, login conversion funnel | SRE/Verification Owner; closes once traffic and user success known |
| **U04** | Which image/config/flag ran on the first failing requests? | P1 | Runtime `imageID`, trace/version, deploy audit, cohorts; historical clock uncertainty | Deployment Owner; closes per documented coverage level |
| **U05** | How many real users/accounts were affected? | P1 | Request IDs mapped to users, business metrics, permissioned support data | Data Analyst; state method/uncertainty |
| **U06** | Can previous container logs of the replaced pod be recovered? | P1 | Central log backend, collector health, pod UID, retention | Platform SRE; if not, gap and action |
| **U07** | Why did `new-auth-flow` time out heavily in samples? | P2 | Traces, dependency latency, retry config, canary setup | Auth TL; postmortem |
| **U08** | Why didn't canary/alerts catch this before 30% traffic received the flag? | P2 | Rollout events, canary metric volume, rule thresholds | Reliability Lead; improvement action |

Where E04/E05 lack verified sources in the prompt, learners should **assign provisional new Evidence IDs** without pretending real data was already collected. Similarly, note clearly why P0 vs. P1 depends on application risk.

### 16.4. Suggested Answer Key: Recovery Acceptance

`"5xx rate fell"` alongside `"RPS fell 40%"` is insufficient to conclude recovery. Verification Owner must inspect at least:

- Success rate **and actual request counts**, 4xx/5xx, login attempts, and successful sessions.
- Did traffic shift regions/routes, hit rate limits, drop at gateway, or did users give up retrying?
- Synthetic logins across diverse realistic conditions, not just three runs from one probe.
- Actual flag evaluation OFF across instances/cohorts, not just publish status.
- Session correctness, refresh-token/reauth loops, support ticket trends, and end-to-end login ability.
- Backlogs/retries and signs of lingering post-action impact.

If a cohort still suffers reauthentication loops, the IC must not close the incident solely because 5xx dropped. Continued monitoring/investigation, impact-based severity adjustments, or spawning a sub-incident workflow may be required. Decisions must be **approved and recorded with basis**.

### 16.5. Sample Internal Update

> "09:45 UTC — Overall auth-api 5xx in prod/sg dropped after publishing the flag OFF, yet RPS fell ~40% concurrently so user recovery cannot yet be confirmed. Synthetic logins passed at one test probe; Support still reports recurring reauthentication loops currently being verified by Auth SME. Feature Owner is confirming runtime actual flag evaluations while SRE checks traffic splits and cohort business success. The old pod was replaced so part of local logs vanished; Platform SRE is reviewing central logs and documenting evidence limits. IC maintains monitoring and reviews U01–U03 at assigned milestones before deciding next status."

This avoids assuming `publish OFF` took effect on 100% of requests, and avoids calling the rollout root cause.

### 16.6. Sample Gap When Logs Are Gone

~~~yaml
incident_id: INC-EXERCISE-AUTH
unknown_id: U06
question: "Can previous container logs of the replaced pod be recovered?"
knowledge_status: UNRECOVERABLE_GAP
workflow_status: READY_FOR_REVIEW
sources_checked:
  - "Centralized logs filter by old pod UID and absolute UTC window"
  - "Collector status/ingestion lag"
  - "Kubernetes pod/event history within accessible retention"
finding: "Local previous logs gone, central source incomplete"
limitations:
  - "Cannot verify exception path of older requests in this pod"
  - "Do not infer from missing logs that requests had no errors"
compensating_sources:
  - "Aggregated metrics and surviving distributed traces"
action_item:
  type: OBSERVABILITY_IMPROVEMENT
  description: "Review and improve log forwarding prior to pod replacement"
  owner_role: Platform SRE
  acceptance: "Drill shows logs/events reach backend before termination in test scope"
reviewer_role: Reliability Lead
next_review_at_utc: "2026-10-15T10:00:00Z"
~~~

If sources haven't actually been checked yet, **never** mark `UNRECOVERABLE_GAP`; keep `NOT_COLLECTED / IN_PROGRESS` until an owner verifies no valid retrieval path remains.

### 16.7. Self-Assessment Criteria

The solution meets standards when:

- Unknowns carry narrow questions, recovery relevance, priority, and owners.
- Unknown is never equated with did-not-occur.
- Review milestones, sources, verification checks, and closure criteria exist.
- Unconfirmed root cause never blocks safe recovery, yet session correctness is never skipped.
- Never declares `"100% recovered"` from three synthetic checks or falling error rates during a traffic drop.
- Keeps separate evidence for flag publish, actual evaluation, and user success.
- Logs gaps honestly with valid access/retention and clear improvement actions.
- Communications convey accurate certainty without blaming individuals.

## 17. Sample Runbook and End-of-Lesson Checklist

### 17.1. "Unknowns After Recovery" Runbook Template

~~~markdown
## Unknowns and follow-ups — <INCIDENT_ID>

### A. Current recovery state
- Verified impact scope/severity and UTC timestamps:
- Mitigation decisions (D IDs), completed actions (A IDs):
- SLI/synthetic/business/backlog verification evidence (E IDs):
- IC recovery decision, status, and timestamp:
- Remaining P0 risks and active controls:

### B. Unknown register
| U ID | Question | Knowledge status | Priority | Owner | Evidence needed | Review |
| --- | --- | --- | --- | --- | --- | --- |
| U01 | ... | UNKNOWN | P0 | ... | ... | ... |
| U02 | ... | PARTIALLY_VERIFIED | P1 | ... | ... | ... |

### C. Source linkage
- Verified observations, Evidence IDs, queries/time ranges:
- Hypotheses + predicted tests, refuting evidence:
- Conflicting evidence and clock/sampling limitations:
- Volatile/expiring evidence, retention owner, approved snapshots:
- Privacy/security restrictions and raw store:

### D. Closure conditions per question
- Closure criteria / reviewer:
- CLOSED_VERIFIED -> resolution, scope, evidence:
- CLOSED_ACCEPTED_LIMITATION -> risk, authority, compensating controls:
- BLOCKED -> blocker, escalation, review_at:
- Reopen triggers if new facts emerge:

### E. Handoff and postmortem
- Incoming on-call accepted P0s:
- Postmortem owner and ticket/action links:
- Customer-impact / data-reconciliation owner:
- Stakeholder update wording and update time:
- Action items for telemetry, runbooks, and drills:
~~~

### 17.2. Checklist Before Leaving the War Room

- **Impact:** Can we describe scope and current state without inferring from one dashboard?
- **Recovery:** Did IC log verification criteria, traffic counts, synthetics, backlog, and remaining risks?
- **Unknowns:** Do critical questions have stable IDs and verifiable phrasing?
- **Status:** Separated `UNKNOWN`, `PARTIALLY_VERIFIED`, `HYPOTHESIS`, `CONFLICTING`, and `UNRECOVERABLE_GAP`?
- **Priority:** Are active safety, data, security, and recovery items assigned/P0?
- **Owners:** Does each item have one accountable person/role accepted by incoming shifts?
- **Evidence:** Attached E/D/A/H refs, sources, UTC, queries, and sampling/clock/coverage limits?
- **TTL:** Identified expiring data, owners, and valid preservation steps where needed?
- **Operations:** Are risky production checks evaluated/approved, avoiding ad-hoc replays?
- **Review milestones:** Next reviews scheduled for blockers/external dependencies without fake conclusion ETAs?
- **Closure:** Closure criteria/verification defined, or authorized risk acceptance with reopen triggers?
- **Postmortem:** Preserved both supporting/refuting evidence and system factors without blaming humans?
- **Communications:** Updates accurately reflect knowns/unknowns without leaking PII/secrets?
- **Improvements:** Converted telemetry-gap unknowns into measurable action items with owners and acceptance criteria?

**Remember:** an incident can be **safely recovered before root cause is confirmed**, yet must never be `"intellectually closed"` by staying silent about unknowns. An unknowns register with clear questions, sources, owners, priorities, review milestones, and closure criteria lets responders restore service, protect users, keep communication promises, hand off responsibly, and run blameless postmortems. When evidence is gone, recording honest limitations and upgrading observability/runbooks for next time is itself a valuable incident management outcome.
