# Scheduling Post-Incident Analysis by Severity

After a service incident, responders may have restored checkout, lowered API errors, reconciled necessary transactions, and prepared to close Incident Command. However, if everyone returns to daily tasks without **a confirmed post-incident review schedule**, telemetry retention soon expires, decisions made under pressure are forgotten, responders rotate off shift, and lessons stop at "be more careful next time". Conversely, demanding a lengthy meeting for every minor alert exhausts engineering teams and turns learning into bureaucratic ritual.

**Scheduling post-incident analysis by severity** is the process of choosing the *review format and priority*, determining *completion deadlines*, assigning *facilitator and outcome owner*, ensuring *required attendees join*, preparing *traceable evidence*, and locking an *executable calendar schedule*. Decisions depend on **SEV, actual impact, data and security risk, recurrence, obligations, and organizational policy**—not merely HTTP error counts.

This skill belongs to the **Incident Closure** chapter of the `DEVOPS_INCIDENT_MANAGEMENT` module. It bridges detection, impact classification, Incident Command, investigation, mitigation, and recovery verification to **blameless postmortems**, runbook improvements, verifiable action items, and response drills. A proper review schedule is **the handoff point from response to accountable learning**; it does not replace closure gates around user recovery and data safety.

## Learning Objectives

After this lesson, learners can:

1. Distinguish *incident closure*, *short hotwash/debrief*, *full postmortem*, *specialized security/data reviews*, and *action-effectiveness reviews*.
2. Determine which incidents require review based on **severity and exception triggers**, including near misses or recurring errors.
3. Select the deadline anchor, time window, priority, and handling for holidays, timezones, on-call staff, or absences per **real policy**.
4. Assign **facilitator, scribe, accountable owner**, required participants, and outcome approvers.
5. Prepare evidence, investigation questions, and a **blameless** meeting structure separating facts from hypotheses.
6. Complete scheduling via **calendar invites, acknowledgments, agenda, evidence links, deadlines, escalation, and trackers**, not merely promising "we'll meet".
7. Evaluate rescheduling, SEV changes, related incidents, and post-review actions so obligations are not missed.

## 1. Why Schedule Before Ending Coordination?

Once the system stabilizes, teams easily run into four problems:

- **Lost evidence:** metrics have short retention, dashboards use rolling windows, chat scrolls away, logs are sampled, and callbacks arrive late.
- **Lost context:** responders forget why rollback beat failover, or mistake an unproven hypothesis for fact.
- **Lost accountability:** everyone agrees "we need a postmortem" yet nobody organizes it, sets a deadline, or invites key people.
- **Lost learning capacity:** findings fail to become verified fixes, alerts, runbook updates, or drills.

Scheduling while Incident Command still has full context **preserves focus, priority, evidence, and ownership**. Still, **do not drag out active response solely because the postmortem document is unfinished**, unless a specialized policy mandates it. Active response can close once *closure gates* pass and the review is validly handed off.

### Three Milestones to Record Separately

| Milestone | Meaning | What Must Not Be Inferred |
|---|---|---|
| **Recovery verified** | User journeys/data meet verification criteria within measured scope | Root cause permanently fixed |
| **Incident closed** | IC or authorized role ends coordination per policy, with owners for residuals and follow-ups | Postmortem completed |
| **Postmortem completed/approved** | Analysis and action plan reviewed to organizational standard | Every action item deployed/accepted |

A confirmed postmortem schedule is **not** a completed postmortem. Track lifecycle states such as `SCHEDULED → HELD → DRAFTED → REVIEWED/APPROVED → ACTIONS_TRACKED` or map to your real workflow.

## 2. What Formats Can "Post-Incident Analysis" Take?

Not every incident needs the same meeting or document.

| Format | When Useful | Expected Output | Limitations |
|---|---|---|---|
| **Hotwash / immediate debrief** | Right after major response while handling steps are fresh | Summary of discoveries, unknowns, risks, and evidence to preserve | Does not replace systemic postmortem |
| **Lightweight incident review** | Minor incident, low impact, yet worth capturing learning | Brief timeline, evidenced findings, a few clear actions | Never skips data/security triggers |
| **Full blameless postmortem** | High SEV, wide/prolonged/recurring impact, or policy trigger | Evidenced timeline and impact, condition analysis, contributing factors, actions with DRI/DoD | Never a hunt for personal blame |
| **Technical deep dive** | Complex failure mechanism, multi-dependency, needs reproduction tests | Hypotheses, experiments, failure-mechanism verification | Can follow initial review; must not delay user protection |
| **Data/payment reconciliation review** | Uncertain transactions, lost/duplicate events, correctness or consistency | Reconciliation results, invariants, compensating/preventive actions | Bound by domain permissions and authority |
| **Security/privacy investigation** | Suspected unauthorized access, leaks, specialized duties | Conclusions and actions via specialist workflow | Never replaced by wide postmortem; may require confidentiality |
| **Cross-incident trend review** | Repeated low SEVs, near-miss clusters, weak-alert patterns | Systemic themes, shared changes, owners | Does not erase individual incident records |
| **Action-effectiveness review** | After fixes/runbooks are applied | Evidence that preventive controls actually work | Never just count Done tickets |

Formats can combine: **early hotwash → full postmortem → fix-progress review**. These are milestones with distinct goals—do not book three meetings with the same agenda and call it "process complete".

## 3. Using SEV to Determine Priority and Review Format

**SEV (severity)** typically reflects incident impact and urgency. However, **whether SEV-1 outranks SEV-2, whether SEV-0 exists, who assigns SEV, and exact thresholds** all depend on your organization's scale. Never assume numeric ordering without checking policy.

When scheduling, read **the SEV definition and evidence**, not just the label. Identical 5xx volume carries very different risk if it hits a recommendations panel vs. account authentication, payments, or data writes.

### 3.1. Factors to Weigh

1. **User impact:** core journeys broken, completed wrongly, severe latency, or impacted customer cohorts.
2. **Duration and blast radius:** brief one-off vs. prolonged; spread across regions/tenants/dependencies?
3. **Data and safety:** lost/duplicate transactions, broken permissions, split-brain, stale data beyond commitments, unknown states?
4. **Business obligations:** SLAs, entitlements, customer commitments, financial, or industry requirements.
5. **Detection and recovery:** delayed detection, misleading dashboards, insufficient runbooks, risky mitigations.
6. **Recurrence:** recurring similar incidents or frequent near misses.
7. **New evidence:** late consequences that shift SEV or risk assessment post-closure.

### 3.2. Illustrative Selection Matrix

The table below **only illustrates a hypothetical policy**, not an industry standard, SLA commitment, or real company rule.

| Impact Tier | Example Conditions | Appropriate Review | Schedule Priority |
|---|---|---|---|
| **Critical** (highest policy SEV) | Widespread core service outage, data loss, severe safety risk | Early brief hotwash, full blameless postmortem, specialist review if needed | Very high; follow policy deadlines per step |
| **Severe** | Core flow lost or severely degraded, many customers, notable recurrence risk | Full review or full postmortem per policy | High; do not slip across multiple work cycles |
| **Moderate** | Bounded yet clear impact, prolonged, mitigation needs improvement | Lightweight/full per triggers | Per published schedule and deadlines |
| **Low** | Minor bug, low impact, no data/safety signs | Async review or trend review log if policy allows | Per team learning cycle and improvement value |
| **Near miss / zero SLO breach yet hazardous** | Failover nearly split-brained, retries nearly double-charged, alert caught major risk pre-impact | Review by risk, potentially matching high SEV | Never auto-skip just because 5xx = 0 |
| **Repeated minor incidents** | Repeated alerts/rollbacks or same guardrail failing | Cross-incident review linking individual incidents | Escalate priority by pattern to avoid unowned loops |

### 3.3. Exception Triggers Must Be Explicit

Even for a low-SEV incident, policy may mandate a **required review** when involving:

- Personal data, security, authorization, or potential exposure.
- Payments, refunds, invoices, uncertain transaction outcomes, or data correctness errors.
- Breaches of contract clauses, SLO/SLAs, or sector reporting rules.
- Lost DR capability, uncertain writer fencing, overdue backups/replication.
- Repeated incidents, dangerous near misses, silent alerts, or customer-detected outages.
- High-risk emergency interventions, e.g., manual data edits or disabling a safety guardrail.
- Requests from the IC, service owner, or Security/Privacy/Data/Business per authority.

**Never use low SEV to bypass obligations carrying separate triggers.** Conversely, do not inflate SEV artificially just to hold a meeting if policy already supports risk-triggered reviews.

## 4. Designing Deadline Policies Without Hardcoding One Number for Every Service

Rules like "postmortem within 24 hours" or "SEV-2 review in three days" **are not universal**. Distributed timezone teams, sensitive security events, late data reconciliations, or public holidays need nuanced rules.

A sound policy should specify **at least**:

| Element | Question Policy Must Answer |
|---|---|
| **Trigger** | Which SEVs/near misses/impact types mandate review, and in which format? |
| **Anchor time** | Do deadlines count from declared, impact end, recovered, closed, or another milestone? |
| **Clock** | Elapsed hours or business days? Which timezone and holiday calendar? |
| **Scheduling deadline** | Latest time to confirm owner, calendar slot, and invitations? |
| **Meeting deadline** | Latest time to hold the review? |
| **Draft/review deadline** | When document and feedback round are due? |
| **Approval/evidence** | Who approves outcomes, and what constitutes completion evidence? |
| **Exceptions** | What if vendor is silent, key person absent, legal hold active, or data still pending? |
| **Escalation** | Who may extend deadlines and what must be logged? |
| **Action tracking** | Post-review, when must DRIs, acceptance, and fix tracking cadence exist? |

### Illustrative Priority Configuration — Hypothetical

Suppose an organization **chooses** these milestones in internal policy:

| Review Type | Illustrative Scheduling Rule | Illustrative Session Timing | Deliverable |
|---|---|---|---|
| Full review for highest severity | Facilitator and tentative slot before coordination ends if safe | Early debrief; main postmortem within short business window per policy | Evidenced timeline, risk review, action register |
| Full review for severe SEV | Slot and participants confirmed at closure or handoff | Review within a few business days per policy | Contributing factors and fixes with DoD |
| Lightweight for moderate SEV | Owner and deadline confirmed | Short/async review within policy window | Findings/action checklist |
| Low-severity trend review | Record owner and periodic batch | Team cadence review | Pattern analysis, guardrail fixes |
| Security/data incident | Engage specialist owner immediately on trigger | Separate schedule and authority, alongside general review if permitted | Specialist outcome and obligation handling |

**These are not mandatory deadlines** and must not be enforced operationally without process-owner approval. This lesson prioritizes **justified deadline definition, storage, and tracking** over inventing SLAs.

## 5. Distinguishing "Scheduled", "Held", "Published", and "Actions Closed"

A review milestone passes through multiple states:

```mermaid
stateDiagram-v2
    [*] --> TriggerIdentified
    TriggerIdentified --> OwnerPending
    OwnerPending --> OwnerAccepted: Facilitator accepts accountability
    OwnerPending --> Reassign: Lacks authority/capacity
    Reassign --> OwnerPending
    OwnerAccepted --> Tentative: Propose time and scope
    Tentative --> Scheduled: Slot, agenda, required people confirmed
    Scheduled --> Prepared: Evidence gathered and pre-read ready
    Prepared --> Held: Review session conducted
    Held --> Drafted: Draft conclusions written
    Drafted --> Reviewed: Domain owners review
    Reviewed --> Approved: Approved per policy
    Approved --> ActionsTracked: Action items have DRI, deadline, DoD
    Scheduled --> RescheduleNeeded: Blocker emerges
    RescheduleNeeded --> Scheduled: Rescheduled with rationale and notice
```

State names are an **illustrative model** mappable to internal tools. Crucially, never switch `Tentative` to `Scheduled` merely because a calendar invite went out while required attendees haven't confirmed or lack pre-read access.

### Minimum Criteria for `Scheduled`

- **Incident ID**, severity/trigger, and review type.
- **Accepted facilitator/DRI** and assigned scribe.
- Date and time **with timezone**, duration, room/link, or async format.
- **Required vs. optional** attendees, plus substitutes for absences.
- Agenda, objectives, and evidence-prep deadline.
- Pre-read sources with **appropriate access permissions**.
- Policy deadline, confirmation status, and **escalation path** if the session cannot proceed.

Sending a calendar invite is **action evidence**, not automatic proof attendees can join and prerequisites are ready.

## 6. Choosing Timing Based on Urgency and Information Quality

### 6.1. Do Not Schedule While Teams Are Still Fighting Active Danger

While payments risk duplicate charges or database writers risk split-brain, **prioritize containment, safety verification, and impact reduction**. You can log a placeholder or owner in the tracker, yet never pull a technical lead off active containment for a retrospective.

A short debrief can follow once **core flow and safety are controlled**; a full postmortem needs time to gather evidence and should not run while every conclusion remains unverified.

### 6.2. Balancing Fresh Memory Against Sufficient Evidence

**Meeting too early** breeds false "root cause" stories before late callbacks/ledgers arrive and traces are reconciled. **Meeting too late** loses decision memory, expires evidence, and leaves recurrence risks exposed. Instead:

1. **Immediately capture** timeline, decisions, hypotheses, and evidence links.
2. Hold a **short hotwash** if impact was large and context needs preserving.
3. Identify **which late-arriving data sources** exist and who will supplement them.
4. Schedule the full review within policy limits, sending pre-reads on time.
5. If key data is still missing, hold a **Phase 1 review with explicit uncertainty**, followed by a deep dive, rather than postponing indefinitely.

### 6.3. Business Days, Shifts, and Holidays

Distinguish **elapsed time** from **business time**. If policy states "three business days from closure": closing Friday afternoon yields a different deadline than "72 continuous hours". Calculate using the work calendar, holidays, and timezone **selected by policy**.

Across multi-country teams, lock:

- One standard timezone for records, e.g., UTC via ISO 8601 with offset.
- Local-time rendering on participants' calendars.
- Holidays/working hours of the authoritative team, without assuming the whole world shares one calendar.
- Participants notified of **local time and potentially shifted date** near midnight boundaries.
- Coverage or rescheduling if the slot overlaps primary on-call duty without compromising service safety.

## 7. Selecting Participants for System Analysis, Not Personal Blame

Neither invite the whole company for "visibility" nor invite only managers unfamiliar with the system. Attendees must supply **expertise, context, decision authority, and psychological safety**.

| Role | Responsibility | What to Avoid |
|---|---|---|
| **Facilitator** | Neutral coordination, hold scope and blameless rules, ensure all voices heard | Turning review into an interrogation of on-call |
| **Incident Commander** | Provide decisions, info limits during response, coordination authority, handoffs | Using authority to declare root cause without sufficient evidence |
| **Scribe/record owner** | Log timeline, hypotheses, findings, open questions, decisions, and action IDs | Transcribing unstructured chat verbatim |
| **Technical/Service owner** | Failure paths, deployments, retries, capacity, SLIs, technical options | Pushing blame onto the person who deployed |
| **SRE/On-call/Observability** | Detection, alerts, incident process, mitigations, telemetry limits | Reporting only CPU/pods while ignoring user outcomes |
| **Data/DB/Payment owner** | Correctness, reconciliation, replication, and data obligations | Ignoring unknown states or late callbacks |
| **Product/Business owner** | User journeys, commitments, business impact, and priorities | Measuring severity solely by immediate revenue |
| **Customer Support/Comms** | Customer reports, notice times, guidance, off-telemetry impact | Publishing unverified opinions |
| **Security/Privacy/Legal if needed** | Separate handling for sensitive info, obligations, and risks | Dropping raw security evidence into broad reviews |
| **Action DRI/Approver** | Approve scope, priority, and acceptance of improvements | Assigning actions to absent/unconfirmed people |

Not everyone must sit in a 90-minute meeting. **Required attendees** are those whose absence prevents reaching review goals or approving authorized conclusions; **optional/consulted** contributors can respond async.

### 7.1. Neutrality and Conflicts of Interest

For sensitive incidents, the facilitator can be someone **who did not make the key technical decisions**, reducing bias. This does not exclude responders—their lived experience is vital evidence. The facilitator should establish:

- Goal is **understanding system conditions** and improving prevention.
- Never pressure participants into accepting personal blame for complex system outcomes.
- Separate **observations, hypotheses, and choices made under missing info**.
- Never write "who caused the incident" solely from deploy-to-error sequence.
- HR matters and performance evaluations live in **separate processes**; never disguise disciplinary sessions as blameless postmortems.

## 8. Who Owns Scheduling, Who Owns Completion?

### 8.1. One Accountable Point of Contact

At closure, the IC or policy-designated role must confirm **one accountable owner** for the postmortem outcome—typically the assigned facilitator, SRE/Incident Program Owner, or service owner. This person **must accept the work** and is accountable for rallying contributors, hitting deadlines, escalating blockers, and delivering final outputs.

Contributors to individual pieces may differ:

- **Scheduler/Coordinator:** sends calendar invites, verifies attendees, rooms/links, and permissions.
- **Scribe:** prepares timeline and documents.
- **Evidence owners:** supply metrics, ledgers, audits, SLIs, and uncertainty bounds.
- **Facilitator:** runs an effective, blameless review.
- **Review approvers:** approve findings/action plans per policy.
- **Action item DRIs:** implement and verify improvements post-review.

**The person sending the invite is not automatically accountable for review quality.** And a newly assigned owner name does not equal accepted duty.

### 8.2. Two-Way Handoff

An appropriate confirmation message:

> "I accept the postmortem DRI role for INC-EXAMPLE-2407, prioritized per confirmed SEV and data triggers. I will run the full review within the policy window, gathering timeline/evidence from Checkout, Data, and SRE; the initial analysis will mark unreconciled transactions as UNKNOWN. I have the record link and need Data Owner approval on sharing scope; if evidence nears retention expiry or required authorities are missing, I will escalate ahead of the locked review milestone."

If the proposed person is absent, lacks permissions, or is overloaded, status must remain `OWNER_PENDING` for reassignment—**never silently mark it assigned**.

## 9. Designing an Agenda That Uses Time Well

A good agenda extracts lessons **without drowning in command-by-command storytelling** or jumping to premature conclusions.

### Sample 75-Minute Full Review — Illustrative, Not Mandatory

| Section | Minutes | Questions/Outputs |
|---|---:|---|
| Goals and blameless rules | 5 | Scope, confidentiality, discussion norms |
| User impact and evidenced timeline | 15 | Onset/detect/declare/mitigate/recover; uncertainty |
| Failure mechanism and contributing factors | 20 | Technical/org conditions, monitoring, trade-offs; hypotheses |
| Detection and incident response review | 10 | What helped, what hindered, runbook quality |
| Residual risks and prevention options | 15 | Action candidates, priority, short-term controls |
| Lock actions, owners, and open questions | 10 | DRI, acceptance criteria, deadline/review, and verifiers |
| **Total** | **75** | Draft ready and next steps decided |

Complex data incidents may need separate technical sessions on ledgers/replication. Low SEVs may need only brief lightweight or async reviews. **Duration is a coordination tool, not quality certified by meeting minutes.**

### 9.1. High-Value Blameless Questions

- What did users actually experience, and per which source?
- What did the system and responders know **at decision time**?
- Which alerts fired, which stayed silent, and what slowed detection?
- Why did a change look safe? Which tests/guardrails missed coverage?
- How did retries, timeouts, dependencies, capacity, and data interact?
- Why was rollback/failover/load shedding chosen? What side effects did it create?
- What accelerated recovery, and what amplified risk?
- If this recurs under different load/region/tenant, which guards would hold?
- What evidence is missing, and who can verify it at reasonable cost?
- Which actions have **measurable effectiveness**, instead of "be more careful"?

### 9.2. Do Not Force One Single "Root Cause"

An incident often stems from interacting conditions: deployment, retry policy, connection pool, shared database, delayed alert, promotional traffic. Post-review, record **contributing factors** and hypotheses needing validation if proof is partial; never claim one commit "caused everything" just because rollback coincided with charts turning green.

## 10. Preparing Pre-Reads and Evidence Before the Session

Scheduling must include **a prep milestone** so attendees do not spend the meeting waiting for dashboards to load.

### 10.1. Core Pre-Read Packet

| Document | Content | Supplying Owner |
|---|---|---|
| Incident summary | ID, service, SEV, scope, closure status, risks | IC/Scribe |
| Timeline | Onset, detect, SEV/declare, mitigation applied/effective, recovery, closure | Incident recorder |
| User-impact data | Success/failed/pending/rejected by logical operation/tenant/region | Service/Product/Data owner |
| Detection/response | Alert history, pages, handoffs, communication timestamps | SRE/Comms |
| Technical evidence | Traces, logs, deploy/config revisions, saturation, queues, dependencies | Technical Lead/Observability |
| Data safety | Reconciliation, unknown transactions, replication, writer ownership | Domain/Data owner |
| Mitigation/risk inventory | Active flags/routes/workers, removal preconditions, guardrails | On-call/Operations |
| Existing actions | Fix tickets, owners/DoD, risks, review dates, dependencies | Service/Action DRIs |

**Save absolute time ranges and query versions.** A dashboard link defaulting to "Last 15m" is useless by meeting day. For sensitive logs/transactions, share **aggregates or restricted links** rather than pasting raw exports into a wide calendar invite.

### 10.2. When Data Is Incomplete

Never turn blanks into conclusions:

- `CONFIRMED`: direct trustworthy source with clear scope.
- `ESTIMATED`: derived from buckets/sampling/two bounds; states margin.
- `UNKNOWN`: insufficient data or conflicting sources.
- `HYPOTHESIS`: causal explanation awaiting verification.

A review can still proceed if the agenda states **"payment reconciliation incomplete; Data Owner to report later"**. For missing info that **could alter legal obligations, safety, or SEV level**, follow specialized workflows and obtain authorized decisions on discussion scope.

### 10.3. Preserving Evidence Before Retention Expires

Scheduling three days later when logs expire in one day is a process contradiction. Where policy permits, owners capture **approved metadata and snapshots** right after the incident, including source, query, time range, labels, sampling, export time, and classification. If raw data cannot be saved, store valid query definitions/aggregates and document reconstruction limits.

**Never block containment to craft a pretty record.** During harmful incidents, protect users and data first; delegate safe preservation to the scribe/evidence owner.

## 11. Managing Schedules Across Timezones and Priorities

### 11.1. Timezone Must Be an Explicit Property, Not an Assumption

For example, `2026-11-23T09:30:00Z` corresponds to `2026-11-23T16:30:00+07:00` in Vietnam. Write offset timestamps in records and schedule calendars with proper IANA timezones (e.g., `Asia/Ho_Chi_Minh`), instead of writing just "9:30".

With participants in Daylight Saving Time (DST) regions, **never hardcode year-round hour offsets**. Use proper calendar timezones and verify invitees see the right local slot; a DST switch can shift local time by an hour.

### 11.2. Urgent Yet Cannot Meet Immediately

A high-SEV incident does not mean dragging exhausted overnight responders straight into a review at handoff. **Policy deadlines and responder rest/focus** both matter. Handle by:

1. Preserving evidence and holding a brief hotwash if safe.
2. Confirming facilitator/owner before shift rotation.
3. Scheduling full review within policy bounds with proper rest and on-call coverage.
4. If urgent meetings on active data harm are needed, **that remains response/specialist work**, not a substitute for the full postmortem.

### 11.3. Splitting Sessions for Distributed Participants

If a Data Owner in another timezone cannot attend live, gather comments and evidence async, run a dedicated technical deep dive, and fold results into the main review. The condition is that **the data-invariant owner is consulted/approves** per policy; an empty seat on a calendar invite does not prove they signed off on correctness.

## 12. End-to-End Scenario: Friday Afternoon Checkout Outage

**Hypothetical scenario:** On Friday, 2026-11-20, Checkout v2 deployment causes retry amplification when Inventory slows down. Checkout in region A times out while report workers contend for database connections. IC rolls back and lowers concurrency; core ordering recovers, leaving payment operations awaiting reconciliation and a report backlog.

Milestones below are **learning examples**. Suppose this team's internal policy states:

- Any severe checkout incident or data risk requires a **full blameless review**.
- Review schedule must confirm DRI, required attendees, and slot **before or at closure handoff**.
- Full review is held **within three business days from closure**, excluding weekends, per approved corporate calendar.
- Unsettled payments receive a **separate domain review** if sources remain incomplete at the main review.
- Draft/action plan deadlines are tracked separately in the tracker.

These rules **are not universal standards**; real organizations must use their own policies.

### 12.1. Illustrative Incident Timeline (UTC)

| Milestone | Time | Evidence |
|---|---|---|
| Impact onset | Approx. 09:02–09:04 | Edge SLI, traces; estimated |
| Detection | 09:06 | Alert firing |
| Incident declared | 09:09 | IC/SEV record |
| Rollback approved/applied | 09:12–09:13 | Decision and deployment audit |
| Route effective | 09:18–09:19 | RPS by revision |
| Core recovery verified | 09:24–09:26 | Valid checkout completions, DB guardrails |
| Payment reconciliation snapshot | 10:05 | Scoped ledger/vendor statuses |
| Closure/handoff decision | 10:20 | IC approval across closure gates |

09:24 and 10:20 **are not identical**: users recovered before coordination closed. The review must have access to **point-in-time evidence at actual milestones**, not just the latest dashboard view.

### 12.2. Why Choose Full Review?

Not solely because of the SEV label, but because:

1. Checkout is a critical transactional journey.
2. Retries and shared database spread impact to background jobs.
3. Payment callbacks arrived late, requiring separating timeouts from final outcomes.
4. Mitigations like rollback and worker limits carry recurrence risk.
5. Lessons span detection, runbooks, idempotency, and capacity isolation.

### 12.3. Scheduling per Hypothetical Policy

Assuming **three business days after Friday 2026-11-20 closure** with **no additional holidays**, the next three business days are Monday 11/23, Tuesday 11/24, and Wednesday 11/25. The team books the review for **Tuesday 2026-11-24** at `09:30Z` (`16:30+07:00`), ahead of the hypothetical deadline.

To qualify as scheduled:

- Facilitator designated and **acknowledged**.
- Checkout, SRE, Data/Payment, Reporting, Product/Support attending as required.
- On-call coverage arranged during the meeting hour.
- Scribe prepares timeline, scope, and evidence links ahead of time.
- Payment Owner presents verified results; unknowns logged as separate questions/items.
- Calendar invite includes timezone, agenda, document links, and non-attendance handling.
- Tracker logs policy deadline, verifier, and escalation path.

**Never** wait until Tuesday to start data protection if payment risks continue causing harm; that belongs in active response or earlier specialist tracks.

### 12.4. Scenario-Specific Agenda

| Topic | Questions to Resolve |
|---|---|
| User impact | What was valid checkout completion over original requests? Which regions/tenants affected? |
| Retries | Why did layers retry together? Were deadlines, jitter, budget, and idempotency present? |
| Shared capacity | How did report workers saturate the DB pool? Which bulkheads/quotas were missing? |
| Detection | Which alerts fired early, and why could user experience worsen before alerts? |
| Mitigation | How fast did rollback and worker throttle take effect? Any queue/TTL side effects? |
| Data | Could checkout timeouts commit payments? What do ledgers and webhooks reconcile? |
| Runbooks | Were stop criteria, data validation, and handoff instructions present? |
| Prevention | Which fixes/observability/drills have measurable impact, and who is DRI? |

### 12.5. Expected Post-Review Outputs

Action candidates like these **become committed actions only upon owner acceptance and authorized approval**:

| Item | Outcome | Expected Owner | Acceptance Evidence |
|---|---|---|---|
| FIX-RETRY | Budgeted, bounded retries that do not amplify load | Checkout Technical Owner | Failure injection, attempts/original, and production canary |
| DATA-RECON | Pending payments classified accurately, zero duplicates | Payment Domain Owner | Ledger/vendor reconciliation |
| CAP-ISOLATE | Report work cannot starve checkout pool | DB/Reporting Owners per deliverables | Load tests, DB saturation, and user SLIs |
| OBS-COMPLETE | Alert on business completions and retry amplification | Observability Owner | Firing test, on-call routing, runbook |
| RUNBOOK-ROLLBACK | Rollback includes data validation and guardrails | SRE Operations Owner | Peer review and drill |
| DRILL-CHAOS | Verify retry caps when dependency destabilizes | Reliability Owner | Exercise report, user/data safety |

If an item lacks DRI/DoD, the review missed its action-tracking goal even if the meeting ran on schedule.

## 13. When Severity Is Upgraded or Downgraded Post-Closure

### 13.1. Late Consequences Raise Risk Level

Suppose checkout recovered and a lightweight review was scheduled. Two days later reconciliation uncovers a batch of **duplicate charges**. Right actions:

1. **Assess ongoing harm**; contain/escalate or reopen incident per policy rather than merely editing meeting invites.
2. Have domain owner and IC/authorized role re-evaluate SEV/triggers.
3. **Upgrade review format** or add a dedicated Payment/Data review if policy requires.
4. Update DRI, attendees, evidence scope, and corresponding deadlines; record rationale/version.
5. Adjust customer communications and obligations per workflow.

**Initial severity does not lock learning scope.** Never keep a lightweight review just because the ticket closed at low SEV once new evidence shows severe impact.

### 13.2. Downgrading Severity Does Not Cancel Every Review

An alert initially rated severe turns out post-investigation to have hit almost zero user traffic. A lighter review format may fit **if policy permits and no other triggers apply**. However, if it exposed a disabled backup guardrail, dangerous near miss, or silent alert missing real errors, a review remains valuable and potentially mandatory.

Changes must record **who approved, why, what evidence, and new schedule/format**. Never downgrade SEV to dodge a postmortem or polish metrics.

### 13.3. How Do Deadlines Recalculate If SEV Changes?

**Do not auto-reset deadlines from the relabeling date** unless policy specifies it. Reference:

- Original anchor milestone per policy.
- New level and associated triggers.
- Whether an exception was approved.
- Risk of delaying review.
- Authority to set new deadlines and notify stakeholders.

If rules are unclear, escalate to the incident program owner; record the approved path rather than inventing a convenient due date.

## 14. Near Misses and Recurring Incidents: Never Rely Solely on SEV

### 14.1. Near Misses Warrant Review When Learning Is Valuable

For example, a database failover nearly created dual writers before fencing stopped it; users saw zero errors. Zero outage **does not** mean zero lessons. A review can focus on:

- Which conditions brought split-brain close?
- Did fencing and audits prove they worked properly?
- Which scenarios remain untested?
- Could runbooks mislead someone into flipping routes unsafely at shift change?
- Should automated pre-failback checks/guards be added?

Schedule based on **potential consequences and preventive signals**, not just "0 minutes downtime".

### 14.2. Repeated Low-Severity Incidents

Five minor timeouts in a month can signal one systemic issue. Hold a **trend review** across shared retry, quota, or alert patterns. Still:

- Each incident keeps its own ID/timeline/impact.
- Aggregate review links all incidents and notes differences.
- Never fold unhandled data consequences into a "trend" unless already contained.
- One DRI owns the aggregate review outcome and concrete action owners.

### 14.3. Related Yet Non-Identical Incidents

If a second incident strikes while preparing the first postmortem, do not automatically cancel the first slot. Decide whether to **expand scope** or run two sessions:

- **One joint full review:** when mechanisms, cohorts, and contributors heavily overlap for thorough comparison.
- **Two linked reviews:** when sensitive data, specialist teams, or obligations differ, still synthesizing shared lessons.

Record the decision by ID and evidence, avoiding saying "they look the same" without verification.

## 15. Cases Requiring Specialized Review Without Broad Evidence Sharing

### 15.1. Payments and Data

Transaction states require specialists with ledger/vendor access. Review deadlines may face constraints from **reconciliation, customer impact, and duplicate risk**, not just engineering calendars. Split into:

1. General incident review: detection, mitigations, communications, runbooks, process.
2. Data reconciliation review: per-cohort transaction state, invariants, and audits in restricted channels.
3. Action review: idempotency, retry policy, alerts, and acceptance.

Never use "0 duplicates in app logs" before vendor callbacks finish arriving. Document evidence scope and unknown owners.

### 15.2. Security/Privacy

For unauthorized access or personal data, Security/Privacy/Legal may enforce **separate investigation workflows, timelines, evidence preservation, and notice channels**. Technical postmortems do not replace those duties. Invite only **need-to-know** attendees, store sensitive docs in restricted repositories, and share broad summaries only as approved.

Never assume a universal legal deadline; authorized specialists must confirm applicable laws, contracts, and policies.

### 15.3. Incidents with Unended Operational Risk

If queues near TTL, backup/CDC is stopped, or DR lacks a safe standby, **scheduling a review is not a risk-handling plan**. DRIs must continue monitoring, containment, and escalation per policy. Postmortems drive prevention, never an excuse to delay active data protection.

## 16. Rescheduling, Absences, and Blockers Need Clear Paths

Valid reasons to reschedule exist: exhausted responders need rest, Data Owner is containing harm, vendor lacks data, test env is unready, or holidays.

### 16.1. Responsible Rescheduling Rules

| Situation | Action | Status to Record |
|---|---|---|
| Required approver cannot attend | Collect async input or find authorized substitute | Required attendee/approval pending |
| Facilitator unexpectedly absent | Designate substitute, hand off agenda and evidence | Owner reassignment acknowledged |
| Data reconciliation incomplete | Review evidenced parts, deep dive later; mark unknowns | Split review with follow-up date |
| Vendor silent | Internal DRI keeps tracking, maintains case/escalation | Blocked by vendor, owner, and check milestone |
| Overlaps primary on-call shift | Arrange service coverage or shift slot | New slot + on-call coverage |
| Policy deadline at risk | Flag early, obtain authorized exception approval | Exception reason, approver, revised due |
| Incident recurs | Prioritize response; reassess review scope | Response reactivated; schedule reevaluated |

### 16.2. Do Not Postpone Indefinitely Waiting for "Root Cause"

Postmortems are where teams **learn from both knowns and unknowns**. Hold the initial session to:

- Lock observed timeline and impact.
- List hypotheses and validation methods.
- Review detection/mitigation decisions.
- Assign research/deep dives with owners and deadlines.
- Lock improvements independent of final root cause, like alerts and runbooks.

Only delay if **genuinely necessary** for safety, required authorities, or obligations; record reason and plan.

### 16.3. A Blocker Never Erases the Accountable Owner

If the review waits on a vendor response, the vendor **never** becomes accountable for holding the postmortem. The internal DRI must actively track, update deadlines, review what can proceed earlier, and escalate lagging sources.

## 17. Essential Details for the Calendar Invitation

A **sample invite** can be concise yet unambiguous:

> **Title:** Postmortem — INC-EXAMPLE-2407 — Checkout/Inventory — SEV per policy.
>
> **Time:** 2026-11-24, 09:30–10:45 UTC (16:30–17:45 ICT), online; calendar displays in recipient timezone.
>
> **Goal:** Reconstruct user impact and timeline, analyze retries/shared DB/detection/mitigation, and define preventive changes with DRIs and DoDs. This is a **blameless** review.
>
> **Pre-read:** Incident summary [internal link], timeline [link], evidence manifest [restricted link], mitigation/risk register [link]. Detailed Payment items in appropriate channel only.
>
> **Required:** Facilitator, IC, Checkout, Inventory, SRE, Data/Payment; Product/Support per scope. **Optional/async:** other relevant teams.
>
> **Prep:** Add missing events, hypotheses, and evidence; confirm attendance or send an authorized substitute before pre-read deadline.
>
> **Owner:** Postmortem DRI accepted; **Scribe:** assigned recorder; **Escalation:** Incident Program Owner if required roles missing or deadline threatened.

Real invites should use secure tool URLs without attaching raw secrets or transaction lists. Names and permissions must come from confirmed assignments, never fabricated.

## 18. YAML Runbook Template: Scheduling by Severity and Trigger

The template below is an **illustrative metadata/coordination structure**, not an automated scheduler or company policy. Milestones and `PENDING` fields must match real policy. **Never assume a review is scheduled merely by saving YAML.**

```yaml
incident:
  id: "INC-EXAMPLE-2407"
  module: "DEVOPS_INCIDENT_MANAGEMENT"
  chapter: "Incident Closure"
  subject: "Scheduling post-incident analysis by severity"
  service: "checkout-platform"
  environment: "production"
  severity:
    initial: "SEV per policy at declaration"
    current: "SEV confirmed at scheduling"
    policy_revision: "Actual severity policy ID/version"
    assigned_by: "Incident Commander or authorized role"
    reassessment_needed: false
  closure:
    core_recovered_at: "2026-11-20T09:24:00Z..09:26:00Z"
    decision_at: "2026-11-20T10:20:00Z"
    status: "Per IC decision and closure gates"

review_policy:
  policy_reference: "Link to approved post-incident-review policy"
  trigger:
    severity_required: true
    additional:
      - "Checkout critical user impact"
      - "Payment transactions pending reconciliation"
      - "Retry/capacity coupling and recurrence risk"
  required_review_type: "FULL_BLAMELESS_REVIEW"
  time_anchor: "CLOSURE_APPROVED_AT"
  time_unit: "BUSINESS_DAYS_PER_POLICY"
  review_due: "Actual deadline per policy and holiday calendar"
  schedule_confirmation_due: "Deadline to confirm owner/calendar"
  exceptions_authority: "Incident Program Owner or policy role"

review:
  id: "PM-INC-EXAMPLE-2407"
  state: "SCHEDULED_ONLY_AFTER_CONFIRMATION"
  accountable_owner:
    role: "Postmortem facilitator/DRI"
    name: "Actual assigned person"
    acknowledged: false
    acknowledgment_evidence: "Link to DRI confirmation"
  facilitator: "Accepted assignee"
  scribe: "Assigned recorder"
  approver: "Role authorized to approve findings/action plan"
  planned_session:
    local_time: "2026-11-24T16:30:00+07:00"
    utc_time: "2026-11-24T09:30:00Z"
    timezone: "Asia/Ho_Chi_Minh"
    duration_minutes: 75
    venue_or_meeting_link: "Real calendar meeting link"
    calendar_event_id: "PENDING"
    calendar_invite_sent_at: "PENDING"
    attendee_confirmation: "PENDING"
  attendees:
    required_roles:
      - "Incident Commander"
      - "Checkout/Inventory Technical Owners"
      - "SRE/On-call"
      - "Data/Payment Owner"
    consulted_roles:
      - "Product"
      - "Customer Support/Communications"
    security_privacy: "Per trigger/permissions; never auto-publish data"
  preparation:
    pre_read_due: "Pre-session milestone per policy"
    summary_link: "Incident summary link"
    timeline_link: "Timeline link with timestamps and confidence"
    evidence_manifest_link: "Link with appropriate ACLs"
    impact_query_link: "Saved query link with absolute time range"
    mitigation_risk_link: "FIX/MIT/RISK tracker link"
    unknowns:
      - "Late-arriving payment callbacks possible"
      - "Behavior under peak load requires testing"
  agenda:
    - "Blameless expectations and scope"
    - "User impact, chronology, and uncertainty"
    - "Contributing factors and hypotheses to verify"
    - "Detection/Incident Command/mitigation/communications"
    - "Short-term hazards and actions"
    - "Improvements with DRI, DoD, deadlines, and reviews"

workflow:
  hotwash:
    required: "Per SEV/trigger policy"
    status: "PENDING_OR_NOT_APPLICABLE"
    owner: "IC/Facilitator"
  full_review:
    status: "SCHEDULED_PENDING_INVITE_EVIDENCE"
    result_due: "Per review/publish policy"
    facilitator: "Postmortem DRI"
  technical_deep_dive:
    required: "Per gaps and safety/risk"
    owner: "Technical/Data Owner"
    due: "Per specific conditions/issues"
  action_review:
    scheduled_by: "Postmortem DRI/Action program owner"
    done_definition: "ACTIONS_HAVE_DRI_DUE_ACCEPTANCE_AND_EVIDENCE"
    tracker_link: "Issue tracker link"

scheduling_safety:
  oncall_coverage_verified: false
  timezones_verified: false
  required_attendee_availability_verified: false
  evidence_access_verified: false
  sensitive_sources_restricted: true
  no_active_harm_replaced_by_review: true

delay_or_reschedule:
  reason: "Leave blank until needed"
  approval: "Fill only when authorized person approves"
  previous_slot: "Preserve history if changed"
  new_slot: "Approved milestone"
  people_notified: "Per stakeholder matrix"
  trigger_for_escalation: "Review risks missing deadline or lacks DRI"

validation:
  calendar_invite_link: "PENDING"
  owner_acknowledgment: "PENDING"
  time_and_timezone: "PENDING"
  agenda_and_pre_read: "PENDING"
  required_attendees: "PENDING"
  review_policy_deadline_check: "PENDING"
  closure_handoff_reference: "IC decision link"
  postmortem_status: "NOT_YET_HELD"
  next_review: "Actual update milestone"
```

**Template intent:** `no_active_harm_replaced_by_review` reminds teams that scheduling a postmortem **never replaces containment**; `PENDING` cannot promote to `CONFIRMED` without evidence. Organizations may use varied workflows, yet should preserve **trigger → policy → owner → schedule → pre-read → session → approval → action tracking**.

## 19. Pseudocode for Business-Day Deadlines and Record Checks

Automated deadline math **must not assume** identical weekends/holidays across teams. This Python example takes a holiday set *supplied from policy* and Monday–Friday workdays **strictly as an illustrative model**.

```python
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

def add_business_days(anchor_date, count, holiday_dates):
    """Example: excludes anchor day, skips weekends and declared holidays."""
    if count < 0:
        raise ValueError("count must be non-negative")

    day = anchor_date
    added = 0
    while added < count:
        day += timedelta(days=1)
        if day.weekday() < 5 and day not in holiday_dates:
            added += 1
    return day


def review_deadline_date(closure_iso, days, policy_timezone, holidays):
    closed = datetime.fromisoformat(
        closure_iso.replace("Z", "+00:00")
    )
    if closed.tzinfo is None:
        raise ValueError("closure timestamp needs timezone")

    local_date = closed.astimezone(ZoneInfo(policy_timezone)).date()
    return add_business_days(local_date, days, holidays)


# Assumes policy counts 3 business days AFTER closure date.
# Company holidays must come from real policy, never assumed empty.
example_holidays = set()
due_date = review_deadline_date(
    "2026-11-20T10:20:00Z",
    3,
    "Asia/Ho_Chi_Minh",
    example_holidays,
)
print(due_date)  # 2026-11-25 assuming no additional holidays
```

**Key limits:** this illustrates **dates** only, ignoring hourly cutoffs, shortened workdays, SEV changes, business-hours SLAs, multi-party timezones, or real holiday calendars. Policies counting closure day itself yield different dates. **Never treat example output as a legal deadline or company commitment.**

### Schedule Record Structural Check — Illustrative

```python
def validate_review_schedule(record):
    blockers = []

    if not record.get("incident_id"):
        blockers.append("Missing incident ID")
    if not record.get("policy_reference"):
        blockers.append("Missing severity/review policy reference")
    if not record.get("trigger"):
        blockers.append("Missing review trigger")
    if not record.get("time_anchor"):
        blockers.append("Missing deadline anchor")
    if not record.get("review_type"):
        blockers.append("Missing review format")
    if not record.get("review_dri"):
        blockers.append("Missing accountable DRI")
    if not record.get("dri_acknowledged"):
        blockers.append("DRI has not accepted ownership")
    if not record.get("calendar_event_id"):
        blockers.append("Meeting/event is not confirmed")
    if not record.get("start_at_with_timezone"):
        blockers.append("Missing timezone-aware start time")
    if not record.get("agenda"):
        blockers.append("Agenda/pre-read not prepared")
    if not record.get("required_people_covered"):
        blockers.append("Required expertise or approver unavailable")
    if not record.get("oncall_coverage"):
        blockers.append("No safe on-call coverage during review")
    if not record.get("followup_tracking_link"):
        blockers.append("No post-review action tracking")

    return {
        "ready_for_human_check": not blockers,
        "blockers": blockers,
    }
```

Even with `ready_for_human_check=true`, a record may carry the wrong SEV, unsent invites, superficial acceptance, or evidence violating access rules. **Schedule/closure decisions still require authorized human review**, not a script boolean.

## 20. The Review Schedule Is Part of the Closure Record

Before finalizing an incident, a sound record should hold:

| Field | Content to Save |
|---|---|
| Incident/SEV ID | ID and severity/triggers at closure, policy version |
| Required review? | Yes/no, rationale, and exception approver |
| Review type | Hotwash, lightweight, full, specialist, or trend |
| Anchor/due | Deadline anchor, due date, timezone, calendar unit |
| Owner & roles | DRI, facilitator, scribe, required/optional, and approver |
| Calendar | Date/time with offset, duration, link/event ID, confirmation status |
| Pre-read | Evidence manifest, timeline, impact, decisions, and gaps |
| Safety & confidentiality | Access, restricted sensitive sources, on-call coverage |
| Delay/escalation | Who handles scheduling blocks or approaching deadlines |
| Deliverables | Draft, review approval, action items with DRI/DoD and deadline |
| Current state | `SCHEDULED`, `HELD`, `APPROVED`, or `PENDING` as of `as_of` |
| Links | Incident record, postmortem, issue tracker, agenda version |

Save a **closure snapshot** while keeping live tracking for review and action progress. If the meeting moves or owners change, update tracker/calendar with timestamp and rationale; never silently alter history as if the old deadline never existed.

### What Does "Scheduling Completed" Mean?

**Not** just:

> "PM will meet next week."

Instead:

> "Postmortem for INC-EXAMPLE-2407 is required by severity and transaction triggers. DRI confirmed, full review holds calendar event on 2026-11-24 at 09:30 UTC, agenda and evidence pre-read carry access-controlled links, required roles confirmed or arranged substitutes, on-call coverage verified. Review deadline checked against policy, and issue tracker will receive action items."

If incomplete, record `PENDING` with blockers, owner, and escalation milestone instead of marking PASS.

## 21. From Meeting to Verifiable Improvement Actions

A review can run on time and still fail if it concludes only with:

- "Improve communication."
- "Remind team to write tests."
- "Be careful when deploying."
- "Update docs when time permits."

**Blameless** does not mean **accountability-free**: systems, signals, decision authority, and processes must change measurably.

### What Makes a Quality Action Item?

| Field | Example |
|---|---|
| **Finding** | Nested retries between Checkout and Inventory amplified load |
| **Outcome** | Retry budget/deadlines operate safely when downstream slows |
| **Accepted DRI** | Checkout Technical Owner |
| **Collaborators** | Inventory, SRE, Data if side effects exist |
| **DoD** | Failure injection + canary, attempts/original within threshold, valid completions unharmed |
| **Due/review** | Per risk level and approved change plan |
| **Evidence** | Sourced test logs, dashboards, deploy digest, reconciliation |
| **Escalation** | If risk recurs or workaround removal is unsafe |

A report with 15 actions is not automatically better than 3 critical actions executed effectively. Reviews should prioritize by **risk reduction, verifiability, and real capacity**.

### Separate the Milestones

```mermaid
flowchart LR
    A["Review scheduled"] --> B["Review held"]
    B --> C["Findings with evidence and uncertainty"]
    C --> D["Actions with DRI, DoD, deadline, and approval"]
    D --> E["Fix/runbook/alert/drill implemented"]
    E --> F["Production acceptance and guardrails verified"]
    F --> G["Effectiveness evaluated over time"]
    G --> H["Postmortem and lesson library updated"]
```

Never mark `COMPLETE` for the whole process simply because the calendar event ended or the postmortem doc published. While a critical action remains unfinished, the tracker must keep surfacing risk and accountability.

## 22. Common Scheduling Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| **Checking only SEV label, skipping near misses/data** | Misses severe risks producing zero 5xx | Secondary triggers for safety, correctness, recurrence, and policy |
| **Hardcoding "all SEVs meet in 24h"** | Unfeasible schedules misaligned with duties | Use real policy, anchor, and explicit time unit |
| **Closing incident before deciding who leads review** | Nobody executes, memory/evidence lost | Confirmed accepted DRI before or at closure |
| **Invite sent = schedule confirmed** | Required attendees absent or lack read access | Check availability, acknowledgments, backups, and pre-read |
| **Meeting immediately after overnight response** | Exhaustion, rushed conclusions | Appropriate hotwash, full review within safe window |
| **Waiting for 100% root cause before meeting** | Evidence expires, review delayed endlessly | Meet on knowns, mark unknowns, schedule deep dive |
| **Omitting timezones** | Remote participants arrive wrong hour, deadlines misread | ISO 8601 offsets and calendar timezones |
| **Counting 3 business days as 72 hours** | Late or falsely flagged overdue | Record anchor, clock, holidays, and policy |
| **Ignoring on-call coverage** | Meeting leaves service unstaffed | Arrange shifts or substitutes |
| **Inviting everyone to read raw payment logs** | Data leak, access violation | Classified pre-reads, restricted links, summaries |
| **Facilitator turning review into personal blame** | People hide info, lessons lost | Blameless framing, examine conditions/decision context |
| **Publishing "root cause" without evidence** | Fixes wrong thing, risk recurs | Facts, hypotheses, validation plan |
| **Assigning all actions to an entire team** | Nobody drives acceptance | One DRI per deliverable, separate reviewers |
| **Canceling review when downgrading severity** | Misses other triggers or systemic lessons | Check remaining triggers/authority and log decision |
| **Changing SEV then auto-resetting deadline** | Evades policy review obligations | Reference anchor and request new decision |
| **Rescheduling without approval** | Deadlines drift unmanaged, accountability fades | Reason, approver, new due, notice, escalation |
| **Counting meetings held as improvement metric** | Many postmortems yet unverified fixes | Measure action quality, guardrails, and effectiveness |
| **Pushing ongoing harm into postmortem** | Data/users continue suffering impact | Containment/response first, learning review after |

## 23. Scenario Exercises

**Scenario A — Low label, major risk.** A failover error caused zero outage because fencing blocked the second writer in time. The incident received a low SEV based on downtime, yet logs show one wrong command could cause split-brain.

*Hint:* Check near-miss triggers and potential consequences. A dedicated DR/fencing review may be mandatory—never rely solely on "0 minutes 5xx". Preserve evidence and involve authorized roles.

**Scenario B — Friday and three business days.** Closure occurs Friday 2026-11-20; hypothetical policy sets three business days post-closure with no extra holidays. Organizer schedules review for Thursday 11/26.

*Hint:* Under that model, Monday 23, Tuesday 24, and Wednesday 25 are the three business days. Thursday 26 exceeds the hypothetical deadline; move earlier or obtain an authorized exception. Never treat 72 hours from Friday as three business days.

**Scenario C — Meeting while payments remain unreconciled.** Checkout recovered while 100 transactions hold unknown status. IC wants to delay the full postmortem one month until the vendor sends final callbacks.

*Hint:* Assess ongoing harm for containment/escalation first. Review on detection, retries, and mitigation can run on schedule per policy with uncertainty noted, assigning Data Owner a timeboxed deep dive rather than postponing everything indefinitely.

**Scenario D — Invite sent, facilitator has not accepted.** Scribe books a meeting for 12 people. The named facilitator is on PTO with no substitute.

*Hint:* Status is still tentative/owner pending, not validly Scheduled. Assign an available DRI/facilitator, capture acknowledgment, and update invite and escalation milestone.

**Scenario E — SEV drops post-analysis.** Initially severe incident turns out upon reconciliation to affect only a handful of requests; a full review invite is out. A manager wants to cancel immediately.

*Hint:* Check remaining triggers: alert failure, near miss, data risk, recurrence, or mandatory policy. If changing format, document evidence, approver, and new slot/format—never cancel just to cut workload.

**Scenario F — Incident recurs before review date.** Full review is booked for Tuesday, yet Monday morning Checkout times out again and reports back up.

*Hint:* Prioritize response and data protection, log new/reopened incident per policy; decide whether to shift or update review scope. Never force a meeting just to hit KPIs while the service actively harms users.

**Scenario G — Timezone confusion.** Invite reads "09:30" with no timezone. Hanoi attendees join at 09:30 ICT, London reads 09:30 local, someone else assumes 09:30 UTC.

*Hint:* Use calendar timezones and offset timestamps showing local equivalents. Here, 09:30 UTC is 16:30 ICT; confirm required attendees align on the exact time.

**Scenario H — Postmortem turns into blame session.** Facilitator asks "Who deployed the broken build? Why didn't you test enough?" and records only the operator's name under findings.

*Hint:* Redirect to system conditions: review workflow, canary signals, rollout guards, test coverage, info available at decision time. Record facts and contributing factors, avoiding inferring root cause from deploy order.

**Scenario I — Dedicated security review needed.** Post-auth incident, engineering wants to invite all Engineering to read raw auth logs and account lists in the postmortem.

*Hint:* Classify data, coordinate Security/Privacy/Legal; general review uses safe aggregates while sensitive investigation lives in restricted channels. Never replace notification obligations with a full postmortem.

**Scenario J — Review on time, zero actions.** Meeting finishes with minutes concluding "need better alert quality" but no DRI, metric, or acceptance criteria.

*Hint:* Insufficient preventive output. Create action "alert on business completion/retries tested to live on-call, with confirmed runbook and noise budget", complete with DRI, deadline, and evidence. Track post-publication.

**Scenario K — Four similar incidents in two weeks.** Each was minor and logged in the tracker; none got reviewed because each fell below individual thresholds.

*Hint:* Recurrence/trend triggers may require a cross-incident review; link individual incidents, separate shared patterns from differences, and assign owners for systemic causes and guardrails.

**Scenario L — Key responder needs rest post-high-SEV.** The person who knows the mitigation best worked all night. Facilitator wants them in a three-hour meeting next morning.

*Hint:* Balance health and information quality: capture brief decisions/hotwash safely or gather async notes, then hold full review within policy bounds with rested participants and proper on-call coverage.

**Scenario M — SEV upgraded post-closure.** Lightweight review already scheduled. A week later TTL-expired jobs surface, creating new customer obligations.

*Hint:* Check ongoing impact to contain, update impact level and triggers, consider upgrading to full/data review, and keep old schedule audit; new deadline must follow policy/authority rather than convenient resets.

**Scenario N — Absent person can review async.** Product Owner cannot join the full review live, yet can supply impact data and approve action priorities in writing beforehand.

*Hint:* Check if policy allows async participation/approval; if so, record evidence and accountable person. If they are a mandatory non-delegable approver, reschedule to a valid slot or secure an approved substitute.

## 24. Checklist Before Leaving the Incident Closure Phase

**Classification and Triggers**

- [ ] SEV confirmed against real scale, with source and approver.
- [ ] Additional triggers checked: data, security, near misses, repeats, SLA/contracts, and DR.
- [ ] Review format (hotwash/lightweight/full/specialist/trend) chosen with rationale.
- [ ] Any waiver or format change approved by proper authority.

**Deadlines and Calendar**

- [ ] Policy ID/version, anchor time, business hour/day units, and timezone recorded.
- [ ] Holidays, weekends, and DST calculated accurately per approved calendar.
- [ ] **Due date for holding the review** recorded, not just document due date.
- [ ] Calendar invite includes offset timestamp, duration, link, agenda, and pre-read.
- [ ] Calendar event sent and verified; required attendees confirmed or substitutes arranged.
- [ ] On-call coverage and post-response rest protected.

**Roles and Preparation**

- [ ] One accountable postmortem DRI accepted the role.
- [ ] Facilitator/scribe assigned with access permissions and blameless framing.
- [ ] Technical, Data, SRE, Product, Support, Security/Privacy invited/consulted per impact.
- [ ] Timeline, user impact, mitigations, decision log, risks, and evidence manifest assigned prep owners.
- [ ] Metrics/queries have absolute time ranges, sampling/denominators, and confidence.
- [ ] Sensitive sources access-controlled; public/internal versions scoped appropriately without secrets.
- [ ] UNKNOWN items have questions, verifiers, and follow-up dates; never disguised as facts.

**Handoff and Tracking**

- [ ] Review/calendar link and tracker entered into the incident closure record.
- [ ] Distinguished postmortem scheduled from postmortem completed and actions verified.
- [ ] Blocked/rescheduled reviews log reason, owner, revised deadline, and authority.
- [ ] Harmful residual risks remain handled by on-call/Incident Command, not "pushed to a meeting".
- [ ] Expected action items will carry one DRI, DoD, deadline, and acceptance evidence.
- [ ] Amendment/update path documented if SEV, impact, or root-cause evidence changes.
- [ ] Someone owns driving review completion after IC disbands.

## Takeaways

**Scheduling post-incident analysis by severity is a constrained operational decision, not finding an open hour on a calendar.** SEV guides priority, yet data, safety, near misses, and recurring incidents can trigger independent review duties. Deadlines must follow **policy, anchor times, timezones, and work calendars**, never a universal arbitrary number.

Before concluding Incident Command, verify **review type → accepted accountable DRI → confirmed slot → required people/sources → evidenced pre-read → deadline/escalation → outputs and action tracker**. Reviews must be **blameless**, keep hypotheses and uncertainties explicit, and convert lessons into verified fixes, alerts, runbooks, and drills. **Closing an incident does not close the obligation to learn**: a more reliable system is built only when lessons learned are actually applied and verified.
