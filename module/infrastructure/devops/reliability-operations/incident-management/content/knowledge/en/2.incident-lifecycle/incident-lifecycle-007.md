# Managing Related, Duplicate, and Secondary Incidents

A production outage does not necessarily correspond to exactly one ticket, one alert, or one service. A payment gateway failure can cause checkout API errors, back up the order queue, and delay receipt delivery. Amid the chaos, the checkout and payments teams might **open two incidents for the same impact wave**. Conversely, a checkout remediation step might accidentally introduce **a new data bug**, requiring treatment as its own incident despite being causally tied to the first.

Those three scenarios require three distinct management patterns:

- **Duplicate incident:** two or more records describe the same incident wave requiring unified management. Pick a canonical record, consolidate details, and preserve history.
- **Related incident:** two incidents share a connection worth tracking, yet are not necessarily the same wave or under the same coordination mechanism. Capture relationship type, evidence, and owners.
- **Secondary incident:** a new incident triggered by cascading effects of the first incident—or by actions taken to mitigate it—with sufficient distinct impact, scope, or coordination needs to be managed as an incident. Link directionally and track causal certainty.

Within the **Incident Lifecycle** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, these distinctions prevent double-counting, keep cascading impacts from slipping through the cracks, and keep Incident Commander (IC) ownership crisp. They connect directly to detection, impact severity grading, investigation, mitigation, recovery confirmation, emergency communication, blameless postmortems, runbook improvements, and drills.

**After this lesson, you can** classify incident records as duplicate, related, secondary, or independent; decide when to **merge, link, keep separate, or open a new incident**; structure parent–child links without eroding coordination authority; record evidence and timestamps; and build runbooks for multi-team responses and cascading failures.

## 1. Why Ticket Counts Cannot Measure Incident Counts

Consider four records created within 15 minutes:

| Record | Created By | Initial Summary | Conclusion After Triage |
|---|---|---|---|
| **INC-101** | Checkout on-call | Many users unable to complete checkout in region A. | Primary checkout incident. |
| **INC-102** | Payments on-call | Checkout failing; payment-gateway timing out in region A at the same time. | Likely **duplicate** of INC-101 if same wave and recovery goal. |
| **INC-103** | Fulfillment on-call | Paid orders not receiving receipts; queue growing due to payment failures. | Likely **secondary incident** if distinct impact needs separate recovery. |
| **INC-104** | Search on-call | Search index lagging after an unrelated deploy. | **Independent** incident despite same day and cluster. |

Four tickets do not necessarily mean four incidents. Yet merging all four into one ticket loses dedicated tracking for receipt delivery and risks hiding the independent search outage.

**The goal of relationship management is not minimizing incident counts at all costs.** The true goal is giving every impact wave **clear scope, ownership, and recovery criteria**, while links aid coordination and post-incident learning.

### Objects That Must Stay Distinct

| Object | Meaning | Example |
|---|---|---|
| **Alert** | Violated monitoring signal with its own rule and timestamps. | High 5xx rate or growing queue lag. |
| **Incident record** | Coordination record with ID, severity, state, and IC. | INC-101. |
| **Workstream/task** | Sub-track of work within one incident, without necessarily having separate impact. | One engineer checks DB while another rolls back. |
| **Related incident link** | Connection between two separate incident records. | INC-101 related to INC-103. |
| **Duplicate reference** | Duplicate record pointing to the canonical record while retaining audit history. | INC-102 → canonical INC-101. |
| **Impact episode** | Specific interval of impact, helpful upon recurrence. | Checkout errors 10:02–10:45, then recurrence at 11:00. |

**Duplicate alerts** and **duplicate incidents** are not the same either: an alert re-firing 20 times requires alert-layer deduplication; two separate INC records for the same impact wave require incident-record handling. Two alerts from different rules describing one incident are not "two duplicate incidents."

## 2. Classifying Relationships: Duplicate, Related, Secondary, and Independent

### 2.1. Duplicate Incidents

Two records qualify as duplicates when they **describe the same operational event needing coordination**, even if one calls it "checkout 5xx" and the other "payment timeouts." Indicators:

- Same impact window and same affected user cohort or primary business flow.
- Alerts and symptoms describe one shared disruption wave.
- Same resolution path, or one IC can coordinate everything under one recovery criterion.
- Keeping two tickets adds no coordination value, instead creating split authority and duplicate notices.

You do not need the **final root cause** to recognize a duplicate. Still, document the supporting evidence and confidence level.

### 2.2. Related Incidents

Two incidents share a connection worth tracking without auto-merging. Examples:

- Two services share a degraded third-party provider, yet each has distinct customer scope, severity, and fallback steps.
- Two incidents stem from the same deployment yet show different failure modes emerging at different times.
- An incident recurs after the original closed, receiving a new linked ID per policy.
- Two concurrent investigations merely **suspect** a common dependency.

**Related** is a broad label; specify *how* they relate rather than letting everyone assume "related = same root cause."

### 2.3. Secondary Incidents

A secondary incident is **an incident with distinct impact caused by another incident or its mitigation actions**. Two common sources:

1. **Dependency propagation:** payment timeouts push users to retry; retries overload the order-worker queue; receipt issuance stops completing accepted orders.
2. **Consequence of mitigation:** the team rolls back checkout, but the older version breaks on newly migrated schema; transactions get written missing required fields.

Distinguish **symptoms/fallout inside the original incident's scope** from a **true secondary incident**. A growing queue is a key metric of the checkout incident itself and does **not automatically** spawn a new incident. Split only when separate impact and coordination needs cross policy thresholds.

### 2.4. Independent Incidents

Two incidents can fire in the same minute on the same cluster with **no credible link**. Inventing false relationships sends engineers chasing wrong hypotheses, applying wrong mitigations, or closing both prematurely. Once verified independent, keep two IDs; optionally note that a link was evaluated and ruled out.

### Quick Comparison Table

| Trait | Duplicate | Related | Secondary | Independent |
|---|---|---|---|---|
| Same wave needing coordination? | **Yes**, per evidence. | Not necessarily. | Usually a second impact linked to the first wave. | No. |
| Causal relationship? | Not required for classification. | May be timing or shared dependency only. | Evidence supports **source → consequence** direction. | No basis for link. |
| Preferred action | **Merge/mark duplicate** into canonical record. | **Link** with typed relationship. | **Directed link**, coordinate separate impact if threshold met. | Keep separate; avoid false merges. |
| One or multiple active IDs? | One canonical ID. | Usually multiple IDs. | Multiple IDs if secondary criteria pass. | Multiple IDs. |
| Recovery and severity | Single set after merge. | Each incident evaluated independently. | Independent once split; track dependencies. | Independent. |

## 3. Decide at the Incident Level, Not the Alert Level

A cluster of alerts is not enough to open a secondary incident or mark a duplicate. Triage should answer these questions in order:

1. **Is there impact or risk meeting incident criteria?** If not, keep as alert/event and watch rather than fabricating unnecessary INC tickets.
2. **Does a record already manage this exact impact wave?** If yes, attach alerts/workstreams or resolve the duplicate record.
3. **Is there distinct impact demanding its own recovery target, on-call team, or accountability?** If yes, consider a second incident.
4. **How do the two waves relate?** Shared dependency, shared change, shared impact, fallout from mitigation, or unclear?
5. **What is the evidence and certainty level?** Start with `related-suspected` and upgrade to `confirmed` later; never wait for full investigation before responding.
6. **Is the decision safe for recovery and communication?** Merging affects notifications and status across paged teams.

**Never pause urgent impact reduction to finish classifying records.** Under data risk or broad outages, the IC activates coordination right away; relationship classification and ID cleanup can be refined afterward with an audit trail.

### General Decision Flow

~~~mermaid
flowchart TD
    A["New alert / report / record"] --> B{"Impact or risk meets incident criteria?"}
    B -->|"No"| C["Triage and keep alert/event; do not create false INC"]
    B -->|"Yes"| D{"Existing incident managing same wave?"}
    D -->|"Yes, same record"| E["Add evidence or workstream"]
    D -->|"Yes, second ticket created"| F["Assess duplicate and pick canonical"]
    D -->|"Unsure / different scope"| G{"Independent impact needing separate coordination?"}
    G -->|"Yes"| H["Create/keep separate incident, evaluate relation"]
    G -->|"No"| I["Inspect further, provisionally link suspected"]
    F --> J["Merge or mark duplicate with audit"]
    H --> K{"Evidence source caused secondary impact?"}
    K -->|"Yes"| L["Directed link source → secondary"]
    K -->|"Unclear"| M["Link related/suspected or keep independent"]
    J --> N["Update IC, severity, timeline, communications"]
    L --> N
    M --> N
    E --> N
~~~

This diagram is a **decision model** and does not override organizational severity or authority rules. Reversibility must be supported: a suspected link can be confirmed, reclassified, or unlinked as new evidence emerges.

## 4. Criteria for Choosing Merge, Link, Workstream, or New Incident

### 4.1. When Should Two Incidents Be Merged?

Merging fits when these conditions hold at acceptable confidence:

- Both records represent **the same impact wave** and recovery objective.
- No legal, security, or access-control constraint mandates separate handling.
- Operations aligns on **one IC and primary coordination channel**, preserving technical workstreams.
- A **canonical record** is picked, keeping the old ID as an alias/redirect so paged responders find the source of truth.
- Severity, scope, timeline, change records, alerts, tasks, and notices from both records are reconciled before merging.

**Never merge just because two tickets mention the same service name.** Checkout can suffer an independent payment error and shipping-fee bug simultaneously. When two flows need different fixes, merging obscures progress on one of them.

### 4.2. When to Use One Incident with Multiple Workstreams?

Use one incident if impacts belong to **the same wave** and the IC can manage them under one recovery target, even across multiple teams. For example:

- Workstream A: checkout inspects API 5xx.
- Workstream B: payments inspects timeouts and retry config.
- Workstream C: order-worker reconciles orders needing replay.

Each workstream has its own owner, tasks, status, and evidence. **A workstream does not need its own incident ID** without an operational reason to split.

### 4.3. When to Keep Two Linked Incidents?

Criteria favoring linking over merging:

| Criterion | Example | Handling Approach |
|---|---|---|
| **Different customer groups and scopes** | Checkout fails in region A; invoicing slows in region B due to a shared dependency. | Two IDs linked via shared dependency. |
| **Different severity levels** | Payment gateway has mild latency while order processing writes wrong amounts. | Grade severity and recovery separately; escalate data integrity independently. |
| **Independent mitigation paths** | Checkout rolls back immediately; order-worker needs hours of safe queue replay. | Track separate remediation progress and recovery states. |
| **Different ICs/communication channels** | Two business units have distinct customer-notice policies. | Link technically while preserving appropriate coordination ownership. |
| **Separate impact timestamps** | Fault recurs after prior incident CLOSED. | Open new linked incident per policy. |
| **Relationship is only a hypothesis** | Two services show elevated 5xx without confirmed shared dependency. | Keep separate, add suspected link and review checkpoint. |

Avoid creating a "parent incident" merely to get a single summary number if the parent serves no coordination purpose. Parent–child is a **way to model relationships**, not a universal hammer.

## 5. Handling Duplicate Incidents: Selecting Canonical and Preserving History

### 5.1. Why Duplicates Are Dangerous

Duplicate incidents can spawn **two ICs making conflicting decisions**, two status pages publishing contradictory recovery times, scattered logs, and duplicate pages. Counting the same wave twice also corrupts frequency/MTTR metrics and operational reporting.

Conversely, simply deleting a duplicate ticket to "clean up" destroys the earliest alert, customer tickets, rollback decisions, and evidence of when impact began.

### 5.2. Choosing the Canonical Record

Usually prefer the record that:

1. Has a clear IC and serves as the coordination channel already used by most teams.
2. Holds complete, accessible scope and timeline events.
3. Has been cited in internal/customer notices or wired to paging workflows.
4. Can absorb extra evidence, workstreams, and links without breaking history.

**The earliest-created ID does not have to be canonical.** However, if the older ID already circulated widely, picking the newer ID requires an alias/redirect and an explicit notice to prevent confusion.

### 5.3. Audited Merge Procedure

| Step | Action | Outcome Check |
|---|---|---|
| **1. Verify duplication** | Compare impact, timing, scope, recovery goal, and owners. | Concrete rationale, not just similar titles. |
| **2. Align on one IC** | Both teams agree on one IC and technical owner; migrate info from the other channel. | No two teams issuing conflicting production changes. |
| **3. Pick canonical** | Keep the primary record; designate the other as duplicate. | Explicit `duplicate-of` or `merged-into` link. |
| **4. Consolidate evidence** | Transfer/link alerts, logs/traces, tickets, timestamps, hypotheses, and action items. | Earliest detection timestamp intact; distinct evidence preserved. |
| **5. Reconcile severity/state** | Set from combined impact and current recovery criteria. | Do not blindly pick highest severity or mark "Resolved" from one record ignoring the rest. |
| **6. Update paging and notices** | One coordination anchor; announce the canonical tracking place. | Responders from the old ticket know the canonical ID. |
| **7. Mark duplicate record** | Close as duplicate/merged, preserving timestamps and redirect. | Actor, reason, `effective_at`, and audit trail saved. |
| **8. Post-merge check** | Verify dashboards, incident timeline, communications, and owners. | No duplicate ticket still driving parallel decisions. |

**Closing a duplicate record is not confirming service recovery.** Duplicate closures need a distinct status (e.g., **DUPLICATE/MERGED**); never mark **RESOLVED** as though impact was remediated. If tooling only offers a generic closed state, record **resolution_reason=duplicate**, the canonical ID, and the explanation.

### 5.4. What If Two Different Notices Already Went Out?

The Communications Lead should issue a unified update naming **the primary incident ID, combined scope, and update cadence**, while cross-referencing or correcting prior notices as needed. Never silently delete a customer-facing notice. Explain that merging two internal tracking records does not mean impact has been resolved.

## 6. Managing Related Incidents That Should Not Merge

**Related** should specify an explicit relationship type without assuming causation:

| Relationship | Meaning | Link Direction |
|---|---|---|
| **shares_dependency_with** | Both depend on the same system or vendor. | Usually symmetric. |
| **same_change_as** | Associated with the same change, without proving the change caused the fault. | Usually symmetric. |
| **suspected_common_cause** | Hypothesis of a shared cause, unverified. | Usually symmetric, low confidence. |
| **duplicate_of** | Duplicate record pointing to canonical incident. | **Directed**, duplicate → canonical. |
| **caused_by / caused** | Evidence shows one incident triggered another. | **Directed**, source → consequence. |
| **recurrence_of** | New impact episode tied to a prior incident. | **Directed**, new → old. |
| **parent_of / child_of** | Umbrella coordination or impact-tree structure per policy. | Directed with accountability rules. |

These names are **illustrative schemas**; real systems may differ. A `shares_dependency_with` link must never automatically turn into `caused_by` merely because both incidents cleared when the vendor recovered. Proving causation requires evidence of the connecting mechanism.

### Avoiding Overuse of Parent–Child Relationships

Parent–child helps when an umbrella coordination record oversees multiple component incidents. However, define:

- To what extent does the **Parent IC** drive overall coordination and aggregate communication?
- What decision authority does each **Child IC** retain inside their own scope?
- How does parent severity reflect combined impact, and should it auto-inherit child severity?
- **When the parent recovers**, do children auto-close? Default should be **no**, unless each child's own guards pass and policy explicitly allows it.
- Are there safeguards against **cycles** and multiple parents (e.g., preventing A parent of B and B parent of A)?
- If a link is later disproven, can teams **unlink/reparent** with an audit trail?

An umbrella view for **visibility** must never strip ownership from an incident still requiring its own recovery.

## 7. When Does Fallout Become a Secondary Incident?

A downstream alert does not automatically warrant a secondary incident. Decision criteria should check:

1. **Is there distinct, significant impact?** E.g., users can pay, yet paid orders fail to generate receipts, or wrong business states require urgent intervention.
2. **Will impact persist after the primary source recovers?** E.g., checkout returns to normal while queue replay takes several more hours.
3. **Are remediation steps and owners distinct?** Fulfillment needs safe replay and reconciliation—unlike rolling back a payment gateway config.
4. **Are severity or notification obligations distinct?** Data corruption may trigger separate policies even at low request error counts.
5. **Does splitting improve decision-making?** If adding another ID leaves the same IC, goal, and closure criteria, a workstream works better.

### Symptoms vs. Secondary Incidents

| Situation | Suggested Handling | Why |
|---|---|---|
| Checkout 5xx and latency rise together. | **One incident**, two alerts. | Same affected user experience, no independent impact. |
| Order-worker queue backs up during checkout errors and drains completely on rollback. | **Workstream inside main incident**. | Covered by shared scope and recovery criteria. |
| Checkout is healthy, yet receipt issuance for paid orders stays stuck, needing separate replay/reconciliation and hurting users. | **Consider secondary incident**, causally linked. | Separate recovery progress, owner, and impact scope. |
| Checkout rollback causes a schema error leaving orders written with missing fields. | **Usually declare separate data incident** if threshold met; link to the response action. | Data risks often carry distinct severity and recovery rules. |
| Post-incident tasks include adding unit tests and updating runbooks. | **Follow-up tasks**, not a secondary incident. | Not new production impact needing emergency coordination. |

### Causal Links Require Confidence Levels

For example, "queue failed after checkout timed out" is only **correlation and temporal order**. Concluding the primary source **caused** the secondary fault requires trace, message-flow, retry, dependency, or controlled test evidence. During response, note:

> "INC-103 **suspected consequence** of retry surge in INC-101; verifying message flow. Both incidents hold separate owners and recovery targets."

After investigation, if an unrelated cron job caused it, switch the link to **independent** or unlink with an audit trail. Updating based on evidence is good engineering, not personal blame.

## 8. Distinguishing Dependency Propagation from Mitigation-Induced Secondary Incidents

### 8.1. Dependency Propagation

For example, checkout timeouts push users to retry; unbounded retries in apps and workers flood downstream queues, stalling receipt issuance. Runbooks should establish:

- **Propagation mechanism:** which requests retry, which queues receive them, how data writes duplicate?
- **Isolation controls:** retry caps/circuit breakers, throttling faulty paths, prioritizing critical traffic.
- **Fallout remediation:** safe message replay, idempotency verification, business reconciliation.
- **Recovery evidence:** not just checkout API health, but users receiving accurate results and consistent data.

While a secondary incident remains active, restoring the original dependency does **not mark all impact complete**.

### 8.2. Incidents Caused by Response Actions

Suppose a rollback fixes timeouts, yet the older version cannot parse new schema fields, breaking order synchronization. Then:

1. Halt or reverse the step if safe and needed; prioritize stopping bad data spread.
2. Assess the new fault's impact and declare a separate incident if criteria pass.
3. Log **change/action ID, timestamp, approver, executor, and fallout data**—without turning a `caused_by_mitigation` link into personal blame.
4. Clarify IC authority: one overall coordinator may help, yet a data fault may need its own owner.
5. Establish recovery measures and appropriate notices for the new impact.
6. In the postmortem, examine rollback guards, schema compatibility tests, canary coverage, and decisions under pressure.

**A mitigation-induced secondary incident** does not imply responders "should have known upfront"; analyze system conditions, tooling, and information available at decision time.

## 9. End-to-End Scenario: One Duplicate, One Secondary, and One Independent Incident

Assume region A checkout involves payment-gateway, order-worker, and a receipt-issuance service. Times are in UTC+07:00; figures illustrate the method only.

| Time | Event / Evidence | Management Decision |
|---|---|---|
| **10:02** | Checkout starts timing out; transaction failure rate hits 18%. | Primary impact starts, estimated from telemetry. |
| **10:05** | Checkout success-rate and payment timeout alerts fire together. | On-call triages signals of one impact wave. |
| **10:07** | Checkout team declares **INC-101**, SEV2; IC assigned. | Primary checkout incident. |
| **10:09** | Payments team, unaware of INC-101, opens **INC-102** for timeouts on the same transactions. | **Duplicate candidate**; do not delete before reconciling. |
| **10:11** | Both ICs compare region, user journey, timing, and sample requests; confirm same wave. | Designate **INC-101 canonical**; INC-102 → duplicate-of INC-101. |
| **10:13** | Alerts, logs, and tickets move from INC-102; teams pointed to primary channel. | Keep alias and history; eliminate duplicate coordination. |
| **10:16** | Receipt queue for **paid orders** backs up and order confirmations lag. | Log downstream impact start; start relationship investigation. |
| **10:20** | Fulfillment confirms many paid orders lack receipts, needing dedicated safe replay. | Significant impact and distinct recovery target from checkout API. |
| **10:23** | Fulfillment declares **INC-103**, graded by its own scope; links **suspected_secondary_of INC-101**. | Two linked incidents; each team keeps owner and recovery checklist. |
| **10:28** | Message traces prove payment-error retries flooded the receipt queue. | Upgrade relation to **confirmed secondary**, attach evidence. |
| **10:30** | Payment config rolled back; checkout begins recovering. | INC-101 enters Monitoring after checks. |
| **10:35** | A `search-index` lag alert fires after an unrelated search deploy. | **Do not merge** into INC-101/103; triage independently, declare INC-104 if threshold met. |
| **10:45** | Checkout success rate, E2E checkout, and failed segments stabilize to criteria. | **INC-101 RESOLVED** for checkout scope; INC-103 stays active. |
| **11:05** | INC-103 replays queue, reconciles orders, verifies no duplicate receipts. | **INC-103 remains RESPONDING/MONITORING**; does not auto-close with INC-101. |
| **11:20** | Remaining backlog cleared; reconciliation and receipt flow pass criteria. | **INC-103 RESOLVED**; notice specifies secondary impact recovered. |

### Organizing Coordination in This Scenario

- **Checkout IC (INC-101):** owns checkout impact, payment-path rollback, and verifying new transactions; collaborates with payments.
- **Fulfillment IC (INC-103):** owns issuing receipts for paid orders, safe replay, and reconciliation; does not rely on checkout IC to close it.
- **Communications Lead:** can serve as a unified comms hub so customers do not receive conflicting messages, while reflecting **distinct states for each function**.
- **Scribe or incident analyst:** captures all duplicate/secondary decisions, timestamps, and evidence; preserves original alerts.
- **Search on-call:** triages search lag independently so it is not ignored while attention focuses on checkout.

### Why Is INC-102 a Duplicate While INC-103 Is Not?

INC-102 initially described **the exact same checkout timeout wave** with an overlapping recovery target. Teams could unify under one IC, severity, and primary channel.

INC-103 describes **a distinct business-outcome impact on already-paid orders**, needing its own replay and reconciliation path. Although triggered by payment errors, it did not resolve automatically once checkout API recovered. Splitting as a linked incident keeps progress and accountability crystal clear.

**Note:** If organizational policy defines INC-101's scope to cover both checkout *and order issuance*, and one IC can effectively oversee both, keeping the queue as a workstream inside the main incident without creating INC-103 is also valid. Base the choice on scope criteria and coordination capacity, **not rigid dogma**.

### Calculating Impact Duration Without Double-Counting

Assume two verified impact intervals:

| Incident | Impact Interval | Duration |
|---|---|---|
| INC-101 — checkout | 10:02–10:45 | **43 minutes** |
| INC-103 — receipt issuance | 10:16–11:20 | **64 minutes** |
| Overlap between the two impacts | 10:16–10:45 | **29 minutes** |
| Interval with at least one impact | 10:02–11:20 | **78 minutes** |

The service-level sum is **43 + 64 = 107 service-minutes of impact**. Never report this as **107 minutes of continuous platform-wide downtime**, because 29 minutes are double-counted on a shared timeline. For "duration where the platform suffered at least one impact," the union is **43 + 64 − 29 = 78 minutes**.

Do not add INC-102 because it is a duplicate. Likewise, do not equate 78 minutes with total **user-minutes**: user-weighted duration requires granular user/cohort data to avoid double-counting the same customer.

## 10. Visualizing the Relationship Network (Incident Graph)

Instead of an unstructured note saying "related," represent relationships as a directed graph:

~~~mermaid
flowchart LR
    A["INC-101<br/>Checkout timeout"] -->|"canonical duplicate target for"| B["INC-102<br/>Duplicate record"]
    A -->|"caused secondary impact (verified)"| C["INC-103<br/>Delayed receipts"]
    D["INC-104<br/>Search lag"] -. "no evidence of relation" .-> A
~~~

Maintain consistent link directions in data: e.g., **INC-102 duplicate_of INC-101**; **INC-103 secondary_of INC-101**. Visualizations may draw arrows in reverse for readability, yet schemas and reports must enforce one convention.

### Avoiding Relationship Pitfalls

- **Shared dependency** does not automatically imply **one incident caused the other**.
- **Same change** does not necessarily mean **duplicate**; two distinct bugs can ship in one deploy.
- **Having a parent** does not authorize the parent to close every child.
- **A duplicated child** must be merged first or have parent links updated consistently.
- **Causal links should avoid unexplained cycles.** If a feedback loop occurs (A slows B, B degrades A), model individual **events and feedback mechanisms** rather than forcing a simple one-way graph.

## 11. Independent Severity, Lifecycle, and Recovery Criteria

### 11.1. Never Inherit Severity Mechanically

INC-101 might be SEV2 for 18% checkout failures, whereas INC-103 may warrant a different severity based on receipt delay rates, duplicate-charge risk, and compliance obligations. **Secondary severity never defaults to primary severity**, nor should it drop automatically just because the primary fault eased.

If two incidents combine into greater user harm than either alone, an umbrella IC assesses **combined** impact—without turning alert summation into a severity formula.

### 11.2. Close by Criteria, Not by Relationship

| Event | INC-101 | INC-103 |
|---|---|---|
| Checkout rollback succeeds | Verifying effectiveness; not yet Resolved. | Still draining queue / reconciling. |
| Checkout confirmed recovered | Can mark **RESOLVED** within checkout scope. | Remains **RESPONDING/MONITORING** while receipt impact continues. |
| Receipts and data pass criteria | No need to reopen if checkout stays healthy. | **RESOLVED** on its own evidence. |
| Close coordination and assign follow-ups | Closed per INC-101 checklist. | Closed per INC-103 checklist, not auto-closed by parent. |

A "resolve parent" button in tooling should only update children if each child's policies and guards pass. Safe default: **update relationship status and prompt child owners to verify; never batch auto-close**.

### 11.3. Recurrence After Recovery

If INC-103 recurs after INC-101 is CLOSED, reopening or declaring a new incident depends on **the impact wave and policy**. Keep the reference to the old source incident without falsely claiming checkout broke again if checkout remains healthy. KPI systems must distinguish a **new secondary episode** from **incomplete initial recovery**.

## 12. Coordination Authority and Communication Across Linked Incidents

### Roles That Should Be Clarified

| Role | Responsibilities |
|---|---|
| **Primary IC** | Coordinates recovery goal of the main incident; keeps update cadence and scope clear. |
| **Secondary/child IC** | Grades severity, drives technical decisions, and confirms recovery for the assigned secondary impact. |
| **Coordination lead / umbrella IC (if any)** | Resolves resource conflicts, action ordering, cross-dependencies, and a unified big-picture update. |
| **Technical Leads** | Verify hypotheses, execute controlled changes, supply evidence for respective recovery guards. |
| **Communications Lead** | Maintains unified messaging without erasing individual component statuses. |
| **Scribe** | Records timeline, merge/link/split decisions, rationales, and effective timestamps. |

An extra umbrella IC is unnecessary when two teams coordinate smoothly. Yet if a primary rollback risks corrupting secondary data, enforce a **pre-change sync and stop-authority rule** per policy.

### Avoiding Contradictory Notices

**Avoid:** "The incident is fully resolved" when checkout is healthy yet receipts remain stuck.

**Prefer:** "New checkout payments recovered at 10:45. Some earlier transactions are still awaiting receipt issuance; fulfillment engineering is processing and reconciling records. We will update on the backlog at 11:10."

That tells customers clearly **what works and what remains affected**. If a status page supports only one overall state, the Communications Lead must pick a status that does not downplay ongoing impact, or use component-level statuses accurately. Internal and public labels may differ by tool, yet notices must never conceal remaining impact.

## 13. Schema Design for Relationships and Decision History

Do not store an unexplained list of **related IDs**. Each link should carry:

- Both incident IDs and **relationship type**.
- **Link direction** if applicable (duplicate → canonical, secondary → source).
- **Verification source**, links to logs/traces/changes/tickets, and confidence level.
- **Human or rule that created the link**, effective time, and tool-recorded time.
- Link state: suspected, confirmed, retracted/corrected.
- Impacts on ownership, severity, communication, and access controls.

### 13.1. Sample Incident Record

~~~yaml
incident_id: INC-103
service: fulfillment
summary: 'Delayed receipt issuance for paid orders'
severity: SEV2   # Illustrative; must be graded from real impact
workflow_state: RESPONDING
incident_commander: 'IC-fulfillment'
impact_started_at: '2026-12-01T10:16:00+07:00'
detected_at: '2026-12-01T10:20:00+07:00'
declared_at: '2026-12-01T10:23:00+07:00'
recovery_criteria:
  - 'Queued receipts issued or safely handled via exceptions'
  - 'No duplicate issuances or corrupted order data'
  - 'Queue lag back within threshold and stable per runbook'
related_incidents:
  - other_incident_id: INC-101
    relation: secondary_of
    confidence: confirmed
    evidence: 'Message-flow traces and retry chart'
    linked_at: '2026-12-01T10:23:00+07:00'
    confirmed_at: '2026-12-01T10:28:00+07:00'
~~~

### 13.2. Duplicate Marker Record

~~~yaml
incident_id: INC-102
workflow_state: DUPLICATE
canonical_incident_id: INC-101
duplicate_decision:
  decided_at: '2026-12-01T10:11:00+07:00'
  decided_by: 'IC-checkout / IC-payment'
  reason: 'Same checkout timeout wave and shared recovery goal'
  evidence:
    - 'Same region A, timing, and user journey'
    - 'Timeout traces match transactions reported in INC-101'
  migrated:
    alerts: true
    timeline_references: true
    tasks: true
    communication_alias: true
~~~

**DUPLICATE** is an illustrative workflow state or resolution reason, not a mandatory keyword in all tools. If the duplicate record held its own severity/state beforehand, preserve that snapshot prior to merge for auditing; never overwrite its impact timestamps with the canonical record's values.

### 13.3. Auditable Relationship Event

~~~yaml
event_id: relation-301
event_type: incident_relation_changed
source_incident_id: INC-103
target_incident_id: INC-101
old_relation: suspected_secondary_of
new_relation: secondary_of
confidence: confirmed
effective_at: '2026-12-01T10:28:00+07:00'
recorded_at: '2026-12-01T10:28:04+07:00'
actor: 'Technical Lead + IC fulfillment'
reason: 'Traces confirm payment retries saturated receipt queue'
evidence:
  - 'Request traces to message broker'
  - 'Retry metric spike matching queue lag'
~~~

These are **educational schemas**, not default formats of PagerDuty, Jira, or ServiceNow. In real environments, every evidence link needs proper access control and must never embed sensitive customer data in public channels. When changing link types, retain before/after values; **never silently delete prior conclusions**.

## 14. Automation Mechanisms: Propose, Confirm, and Keep Reversible

Automation helps surface duplicate and related candidates, yet bad merges mask real impact. Divide authority according to **condition certainty**.

| Case | Appropriate Automated Action | When Is a Human Needed? |
|---|---|---|
| Two identical notifications with the same alert ID. | Deduplicate alert notifications. | When alert signals new impact severity or dedup logic looks unclear. |
| Two incidents share impact fingerprint, scope, and close timing. | **Suggest duplicate** with evidence; throttle repeat pages safely. | Before merging records when two ICs or separate notices already exist. |
| Two incidents share a dependency. | Propose **shares_dependency_with** link. | Before asserting causation/secondary status. |
| Queue grows after checkout timeouts. | Propose **suspected_secondary_of** if separate impact criteria may trigger. | To verify business risk, decide declaration, and confirm causal link. |
| Source incident hits RESOLVED. | Prompt secondary owner to evaluate recovery. | **Never auto-RESOLVE secondary** before its guards pass. |
| Wrong link discovered. | Allow proposing unlink/split. | IC confirms impacts on ownership, severity, and notices. |

### Illustrative Pseudocode

~~~text
triage_incident_record(candidate):
    impact = verify_user_impact_and_risk(candidate)
    if not impact.meets_incident_threshold:
        retain_as_event_or_alert(candidate)
        return

    existing = find_incidents_by_scope_time_and_dependency(impact)
    duplicate = evaluate_same_operational_episode(candidate, existing)

    if duplicate.is_high_confidence:
        request_authorized_merge_review(candidate, duplicate.canonical)
        preserve_alerts_timeline_and_alias(candidate)
        return

    relation = evaluate_relationship(candidate, existing)
    if relation.has_evidence:
        propose_typed_relation_with_confidence(candidate, relation)

    if impact.needs_independent_recovery_and_command:
        declare_or_keep_separate_incident(candidate)
    else if existing.has_one_shared_recovery_goal:
        attach_as_workstream_with_owner(candidate, existing)

    always:
        record_decision_actor_reason_and_evidence()
        reevaluate_severity_and_communication_if_scope_changed()
~~~

This is **conceptual pseudocode**, not production-ready code. Real systems also need permissions, idempotency keys, optimistic concurrency/versioning, and conflict handling when two ICs merge simultaneously. If persisting a link succeeds while sending notifications fails, retry notifications without creating duplicate relation events.

### Invariants to Preserve

1. **Every active incident has a clear owner/IC**, or interim owner pending handoff.
2. **Every duplicate has one unique canonical ID**; duplicate links must never form cycles (A→B→A).
3. **Every merge retains history** from both records, including IDs, notes, timestamps, alerts, and notices.
4. **Related/secondary incidents do not auto-inherit severity, state, or access permissions**.
5. **Resolved/Closed on a source never auto-transitions a secondary**.
6. **Never infer causation solely from time proximity**; links carry confidence and evidence.
7. **Unlink/split is an audited decision**, never deleting prior records.
8. **Never stall urgent response** while waiting for an algorithm to classify relationships.

## 15. Runbook Under Pressure

### When Two Apparently Similar Incidents Appear

1. **Verify impact:** who is affected, same user journey, and same window?
2. **Contact the other IC:** stop two teams from making conflicting production changes.
3. **Compare data:** alert IDs, traces, deploys, regions/tenants, failing requests.
4. **Decide:** duplicate to merge; single incident with multiple workstreams; related to link; or independent.
5. **If merging:** pick canonical, migrate links/evidence, keep old ID redirect, update paging and notices.
6. **If keeping separate:** record relation type, each incident's owner, and sync cadence to avoid conflicts.
7. **Monitor:** review as new data arrives; revise or retract links with an audit trail.

### When Secondary Impact Appears

1. **Do not wait for the primary fix** if secondary impact causes live risk.
2. **Triage severity separately** based on impact, data integrity, and users.
3. **Choose workstream vs. secondary incident:** weigh scope, recovery path, IC, and closure criteria.
4. **If declaring separately:** create ID, add suspected/confirmed link, assign owner/IC.
5. **Coordinate mitigations:** prevent primary fixes from worsening secondary impact (e.g., rollback dropping queues, replay causing double charges).
6. **Verify recovery separately:** check user journeys, data, queues, and stability.
7. **Communicate per function:** never say "all clear" while partial impact continues.
8. **Hand off postmortem and action items:** capture propagation path, missing guards, and preventive tests.

### Sample Internal Coordination Message

> **10:23 — INC-103 (provisional SEV2).** Receipt issuance for paid orders in region A is delayed. Currently suspected to relate to elevated retries in INC-101; full causation unconfirmed. INC-103 is coordinated by fulfillment, focusing on safe replay and reconciliation, syncing with checkout IC before changes affecting queues. Next update at 10:35.

### Sample Duplicate Merge Message

> **10:13 — Coordination record consolidated.** INC-102 is confirmed to describe the same payment failure wave as INC-101. All technical updates and notices will now center on **INC-101**. Merging records **does not mean recovery is confirmed**; all tasks and evidence from INC-102 remain intact.

### Sample Customer Update with Secondary Impact

> **10:50 — Service update.** New checkout payments in region A were confirmed recovered at 10:45. Some previously paid orders are still seeing delayed receipts; engineering is processing and reconciling records to avoid duplicate issuance. We will provide an update on receipts at 11:10.

## 16. Measuring Without Double-Counting

Merging and linking change how incident metrics behave. Keep rules transparent:

| Metric | Proper Interpretation | What to Avoid |
|---|---|---|
| **Unique incident count** | Count canonical incidents; exclude confirmed duplicates. | Counting INC-101 and INC-102 as two separate outages. |
| **Secondary incident count** | Count verified independent consequence incidents under explicit link rules. | Counting every downstream alert as a secondary incident. |
| **Related incident count** | Count pairs/records by relation type; separate suspected from confirmed. | Treating related as always sharing root cause. |
| **Impact duration** | Calculate per incident's intervals and scope; take the union for time at least one function degraded. | Simply summing overlapping intervals and calling it full-system downtime. |
| **Affected user count** | Use deduplicatable user/flow/session telemetry with explicit criteria. | Adding user counts from two incidents sharing the same users. |
| **MTTD/MTTR** | Specify anchor timestamps and sample set; separate single-incident duration from averages. | Counting duplicates as two samples, skewing means. |
| **False merge / false split rate** | Post-hoc audits revealing wrong or missed link decisions. | Chasing "fewest incidents," discouraging teams from opening needed secondaries. |

**Good KPIs reward accurate impact detection and coordination**, never hiding faults to keep ticket counts low.

When two incidents hit the same user cohort, calculating **user-minutes affected** requires precise user/timestamp data rather than multiplying ticket user estimates. Where data lacks precision, report scopes separately and note limitations.

## 17. Blameless Postmortems and Cascading-Scenario Drills

### Questions to Answer

- Why did two teams open duplicates? Was open-incident discovery clunky, alert routing siloed, or coordination channels hard to find?
- What enabled the secondary fault? How were retries, circuit breakers, queue backpressure, schema compatibility, or dependency limits designed?
- When linking, what **evidence and confidence** did responders have? What tooling could confirm sooner?
- Did primary mitigation create or worsen secondary impact? Which safety guards were missing?
- Did merging drop the earliest alert, customer reports, timestamps, or critical workstreams?
- Why did one flow recover while another stayed slow? Did recovery checklists reflect real business outcomes?
- Did communications separate "checkout working" from "receipts backed up," or declare recovery too broadly?
- Were any independent incidents masked by overly broad alert suppression during the major wave?

Postmortem outputs should include **owners, deadlines, and verification criteria**. Example:

| Finding | Improvement Action | Verification Test |
|---|---|---|
| Payments unaware INC-101 already existed. | Surface open incidents by service/user journey inside paging UI. | Drill paging two teams concurrently; verify both recognize canonical ID. |
| Retry queue grew with no alert on paid orders. | Add business SLIs, queue-age, and dead-letter alerts by transaction state. | Simulate retry storm; ensure secondary impact is detected. |
| Rollback triggered schema errors. | Add compatibility checks and rollback guards to runbook. | Drill rollback across two schema versions; verify zero data corruption. |
| Causal links created solely from timing overlap. | Require relation confidence, evidence, and review step. | Inject two independent concurrent faults; tool must not auto-set `caused_by`. |
| Secondary auto-closed when primary resolved. | Decouple state machines and recovery gates per incident. | Drill parent restored while child holds backlog; child must not auto-close. |
| Notice claimed entire platform recovered. | Create per-affected-function notice templates. | Drill drafting status updates with checkout healthy and receipts lagging. |

### Proposed Game-Day Scenario

Run drills in a controlled environment without disrupting live users:

1. Fire checkout 5xx, payment timeouts, and queue lag alerts close together; have two on-call responders create tickets.
2. Require teams to select the canonical incident and merge the duplicate with history intact.
3. Inject an independent search symptom into the same window; verify teams **do not over-merge**.
4. Make receipt-issuance impact persist after checkout recovers; teams decide workstream vs. secondary using stated criteria.
5. Mark primary Resolved while secondary stays active; check states, command authority, and notices.
6. Shift evidence so the causal link downgrades to suspected or is refuted; verify unlink/correction workflow.
7. Measure coordination speed, duplicate pages, missed impacts, and handoff quality.

During drills, an observer should record **decision timestamps, evidence available at the time, and decision consequences**, rather than grading individuals on whether they guessed the cause upfront.

## 18. Common Pitfalls

| Mistake | Consequence | Right Practice |
|---|---|---|
| Treating two alerts with different rules as two incidents. | Alert storms turn into ticket floods, slowing coordination. | Triage by impact wave and user journey. |
| Merging two incidents purely by service or timestamp. | Masks independent outages; skews severity and recovery criteria. | Require shared scope and unified coordination goal evidence. |
| Treating "related" as synonymous with "caused_by." | Unproven causal claims enter official records. | Links carry type, direction, confidence, and evidence. |
| Opening secondary incidents for every queue/CPU alert. | Extra overhead without a distinct recovery goal. | Evaluate independent impact and coordination capacity. |
| Closing duplicates as Resolved as if recovered. | Corrupts KPIs and misleads notices. | Mark DUPLICATE/MERGED with canonical ID and reason. |
| Deleting duplicate tickets outright. | Loses alerts, timeline, and decision trail. | Keep alias, redirect, and audit log. |
| Parent Resolved auto-resolves all children. | Ongoing secondary impact gets buried. | Each incident confirms recovery through its own guards. |
| One IC tries to coordinate everything without domain help. | Decision bottlenecks and unsafe interventions. | Consider secondary IC/technical owners and coordination lead. |
| Pulling independent search alerts in because "a major incident is open." | Second outage goes unhandled. | Preserve triage/escalation paths for new signals. |
| Failing to update links when evidence changes. | Postmortem misreads causal chains. | Audited retraction/correction events with source and reason. |

## 19. Decision Checklist for Incident Commanders

- [ ] Does every record clearly state **impact, scope, timestamps, severity, and owner**?
- [ ] Do suspected duplicate records genuinely share **the same impact wave and recovery goal**?
- [ ] If merging, was a canonical ID chosen while preserving **alerts, timeline, tasks, notices, and alias**?
- [ ] Are duplicates closed with a **duplicate reason** rather than faking recovery?
- [ ] If related, are **relationship type, direction, evidence, and confidence** recorded?
- [ ] For downstream fallout **lacking independent impact**, is a workstream used instead of a new incident?
- [ ] Where a secondary genuinely needs its own incident, are severity, IC, mitigation, and recovery checklist independent?
- [ ] Were risks of primary mitigations harming secondary systems checked, especially data and replay/rollback?
- [ ] When parent/source resolves, is any secondary still impacted? Do notices reflect exact scope?
- [ ] Did alert suppression or broad correlation mask any independent incident?
- [ ] Do all merge/link/unlink/split actions log actor, timestamp, reason, and audit?
- [ ] Do frequency and duration metrics exclude duplicates and account for **overlapping impact intervals**?
- [ ] Do runbook, SLI, and drill follow-ups have **owners, due dates, and verification criteria**?

## 20. Self-Practice Exercises with Answers

### Exercise 1 — Two Tickets, One Fault Wave

API team creates INC-201 for checkout failures since 08:10; payments team creates INC-202 for timeouts on the exact same payment path, region, and transaction cohort. Both roll back the same feature flag with no separate impact. Which relationship and action apply?

**Answer:** Strong **duplicate incident** candidate. Both ICs reconcile evidence and scope; upon confirming the same wave, select canonical, move alerts/timeline/tasks into the primary record, and mark the other **DUPLICATE/MERGED** with a redirect. Grade severity and verify recovery for the combined scope in the canonical incident. Never delete the duplicate record.

### Exercise 2 — Two Incidents Sharing a Provider

Checkout in region A and ticketing in region B both depend on one cloud vendor. Both degrade during a vendor outage, yet on-call teams, customers, and fallbacks differ. Should you merge?

**Answer:** Usually **do not merge**; keep two incidents with separate scope, severity, ICs, and recovery, linked with **shares_dependency_with** or linked to a shared vendor incident. Once vendor causation is verified for both, update causal links to the shared dependency—which still does not turn the two incidents into duplicates.

### Exercise 3 — Queue Grows After Checkout Timeouts

Checkout fails for 20 minutes, backing up the receipt queue. After checkout rolls back, the queue drains completely in 2 minutes, no orders lack receipts, and the same IC monitors everything. Is a secondary incident needed?

**Answer:** Likely not, and in this scenario **unnecessary**. The queue is a **workstream/consequence** of the checkout incident, resolved under the same recovery objective. Log the alert and verification checks in the timeline without minting a second ID just for another metric.

### Exercise 4 — Prolonged Independent Fallout

Checkout recovers at 12:00, yet earlier paid orders still lack receipts and require controlled replay until 15:00. Fulfillment needs its own owner. What should be done?

**Answer:** Strong candidate for a **secondary incident** if business impact meets thresholds and needs separate coordination. Create/maintain the fulfillment incident, linked to checkout as suspected/confirmed based on evidence; severity and `recovered_at` stay independent. Never auto-close fulfillment when checkout recovers. Customer notices must state receipts remain delayed.

### Exercise 5 — Response Action Introduces a New Fault

While mitigating timeouts, the team rolls back checkout. The older version cannot handle a new data field, corrupting writes on some transactions. Should the data bug be marked duplicate of the timeout incident?

**Answer:** **No.** This is likely a **mitigation-induced secondary incident** with its own data impact and remediation. Grade severity by risk, isolate writes, coordinate rollback/schema/reconciliation, and link back to the response action. The postmortem should improve compatibility guards, testing, and approvals rather than blaming individuals.

### Exercise 6 — Suspected Link Refuted

Two incidents were tagged **suspected_common_cause** due to matching timing. Traces later prove one came from an expired TLS certificate and the other from a misconfigured cron job. Should all link traces be wiped?

**Answer:** No. Log a **relation corrected/retracted** event with timestamp, actor, evidence, and independent conclusion. That lets the postmortem reconstruct decision-making and evaluate correlation rule quality.

### Exercise 7 — Avoiding Double-Counting Impact Time

Incident A impacts 10:00 to 10:30 (**30 minutes**); secondary B impacts 10:20 to 11:00 (**40 minutes**). Record C duplicates A. What is the total time with at least one impact?

**Answer:** The union of A and B is **10:00–11:00 = 60 minutes**. On a single timeline, summing 30 + 40 = 70 minutes double-counts the 10-minute overlap; duplicate record C **is never added**. Per-service durations of A = 30 and B = 40 minutes remain meaningful when labeled clearly.

**Key takeaway:** One incident can hold multiple alerts and workstreams; multiple incident records can be **duplicates**; two incidents can be **related** without merging; and one incident can trigger a **secondary incident** with its own impact and recovery timeline. Good management means **keeping impact scope, evidence-backed relationships, single-owner decision authority, and audit history intact**. When partial functions recover, accurately state what remains degraded, verify business outcomes, and turn lessons into stronger runbooks, monitoring, and drills.
