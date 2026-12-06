# Determining Conditions to Reopen or Create a Related Incident

Marking an incident closed does not guarantee the system will never see similar symptoms again. Hours later, a cohort of customers may still experience checkout timeouts; a late payment callback may reveal that transactions presumed failed were actually captured; a paused worker from the prior incident may still be disabled; or a dependent service may hit a new fault impacting the same user journey. At that moment, the team must decide whether to **reopen the old incident, create a new incident, or create a related incident**.

This decision affects many things: who holds the Incident Commander role, which SEV level applies, how impact windows and recovery durations are calculated, which audiences must be notified, whether the old postmortem needs updates, and whether merging two events distorts operational metrics. Reopening casually corrupts historical records; filing a brand-new incident for an impact that never stopped can split accountability and mask true outage duration.

**Determining conditions to reopen or create a related incident** is the capability to evaluate impact continuity, causal relationships, and current response needs based on evidence. The goal is preserving **one honest history**, one clear coordination point, and links sufficient to learn from both the initial incident and subsequent developments.

This lesson belongs to the **Incident Closure** chapter of the `DEVOPS_INCIDENT_MANAGEMENT` module. Module capabilities include detection, impact classification, Incident Command organization, investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvements, and response drills. This material focuses on **post-closure lifecycle decisions**, rather than replacing technical troubleshooting during active harm.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **reopen incident**, **new incident**, **related incident**, **amendment**, and **follow-up action**.
2. Use user impact, event continuity, causal evidence, scope, and coordination needs to pick the right recording path.
3. Identify who has authority to reopen or create incidents, how to re-evaluate SEV, and how to hand off IC/on-call roles.
4. Preserve old timelines, closure snapshots, metrics, and postmortems while logging new developments in a controlled manner.
5. Link incidents by meaningful relationships—recurrence, dependency, same change, same pattern, or cascading impact—without wrongly merging independent events.
6. Update notifications, residual risks, action trackers, and review plans upon new impact or late evidence.
7. Use decision trees, runbooks, and checklists to handle post-closure events consistently per policy.

## 1. Three Distinct Decisions Often Confused

### 1.1. Reopen the Old Incident

**Reopening** fits when evidence shows the prior incident **did not genuinely meet closure conditions**, or a portion of impact thought resolved is still ongoing within the same episode. Examples:

- Checkout only stabilized for a brief window; afterward the same request cohort resumed timing out because the mitigation never took full effect.
- A region/tenant was omitted from measurement scope, and impact from the initial episode never actually stopped.
- Jobs accepted during the prior incident remain stuck, risk of data loss/retention breach persists, and the closure gate was misjudged.
- New evidence shows a measure marked as having restored service never actually worked or was never verified.

Reopening means **resuming management of the original episode**, preserving the earlier closure record while clearly logging a reopen event. It never means editing away or deleting historical trails.

### 1.2. Create a New Incident

**A new incident** fits when there is a new impact episode with an independent onset and response need, even on the same service, with the same symptoms, or potentially the same technical bug. Examples:

- Checkout recovered stably, mitigations were removed per preconditions, then a different release triggers timeouts the next day.
- Database is healthy, and an independent network fault drops connectivity in another region.
- Another service suffers a new outage impacting the same journey yet needing its own IC, SEV, and timeline.

Creating a new incident measures the **new event** accurately and assigns distinct IC and actions, while still allowing links to the prior incident when technically or operationally related.

### 1.3. Create a Related Incident

"Related" describes **a relationship between records**, not an alternative status replacing reopen/new. Usually a new or open incident exists and links to an older incident via meaningful relations:

- **recurrence-of:** same impact pattern recurs after the previous episode ended.
- **reopened-from:** record reopened because the old episode had not genuinely ended.
- **caused-by / triggered-by:** evidence shows this event stemmed from a change or condition logged in the other incident.
- **dependency-impact:** a fault in a dependent service impacts another service.
- **follow-on:** downstream/subsequent consequence needing separate management.
- **same-change / same-pattern:** shared change or pattern, while causality remains a hypothesis.
- **duplicate-of:** two records describe the exact same episode due to duplicate filing; merge per policy while keeping audit trails.
- **supersedes:** new record replaces an inaccurate/improper record per procedure.

### 1.4. Amendments and Follow-Ups Are Not Reopens

- **Amendment:** adding to or correcting a closed record when late historical facts surface, without active impact needing emergency response. E.g., updating transaction counts once reconciliation completes.
- **Follow-up action:** post-incident remediation/prevention work with DRI, deadline, and acceptance. An unfinished fix ticket does not automatically require reopening an incident.

If active harm is detected, **activate response first**, then classify the record. Never delay containment to debate ticket labels.

## 2. First Question: Is There Ongoing Impact or Risk Needing Response?

Before choosing reopen vs. new, establish actual reality:

1. Are users still impacted right now?
2. Is there corrupted data, uncertain transactions, unauthorized access, or background work at risk of loss?
3. Which mitigations remain active? Were any removed, expired, or ineffective?
4. Did the system truly stabilize over a representative window, or merely show a few green minutes?
5. Is this a fresh independent episode, or did the old impact never stop?
6. Are IC, SEV assignment, on-call, a bridge, and notices needed immediately?

**Never wait for record classification before acting.** If signs show data loss, duplicate charges, data leaks, or failing core flows, page on-call/IC per active process and begin containment.

### Quick Decision Matrix

| Observed Situation | Usually Appropriate Recording | Conditions to Verify |
|---|---|---|
| Initial impact never ceased; false green metrics due to blocked traffic | Reopen old incident | Episode continuity and prior closure gates |
| Old impact ended; a new wave of errors begins after stability window | New incident, link `recurrence` if appropriate | New onset, scope, change, and distinct IC/SEV |
| Another incident in a dependency impacts your service | New incident for your episode, link `dependency-impact` | Which service owns response and each side's impact |
| Only historical consequences discovered, zero ongoing impact | Amendment and follow-up; consider specialist review | Whether new notices/reconciliation/authority are needed |
| Two people opened two records for the same event | Pick canonical incident, link `duplicate-of` per policy | Preserve timelines, creators, decisions, and history of both |
| Long-term fix unfinished, workaround safe and monitored | Keep incident closed, continue follow-up | Residual risk has owner, guardrails, deadline, approval |
| Mitigation lifted, same impact immediately returns in same episode | Reopen or declare new per continuity policy | Did episode truly end with verified stability? |
| Only a recurring alert without user impact or response risk | Alert/event/ticket per policy; don't auto-create SEV incident | Alert thresholds, trends, and near-miss triggers |

This is a thinking framework, not one rigid rule for every organization. **Incident policy must define states, reopen authority, record links, and duplicate handling.**

## 3. Determining Continuity of an Episode

A critical question is: **did the old incident truly end, or did the team merely stop coordinating when impact temporarily dipped?**

### 3.1. Evaluation Factors

| Factor | Points Toward Reopen | Points Toward New Incident |
|---|---|---|
| **Impact continuity** | Same cohort/requests/jobs still affected, never passed recovery gate | Old impact ended and a fresh onset is observed |
| **Stability gap** | Prior stability window too short or unrepresentative of load | Sufficient stability window per policy/SLIs before new episode |
| **Mitigation** | Initial mitigation ineffective, unremoved, or holding same condition | Mitigation safely removed and baseline state verified |
| **Cause** | Same unaddressed fault condition merely hidden temporarily | New trigger/change/dependency, maybe same pattern but distinct episode |
| **Scope** | User cohort/region missed from the start | New cohort or region impacted at a new timestamp |
| **Coordination need** | Needs same goals, incident context, and IC handoff | Needs distinct IC, SEV, timeline, bridge, and decisions |
| **Data** | Consequences from old episode uncontained/unreconciled per closure gate | Fresh batch of transactions or dataset impacted by new episode |

There is no universal "30-minute" or "24-hour" continuity window. A daily batch service needs a longer window than a continuous-traffic API. Policy should select **stability windows by SLI type, workload cycle, and risk level**, allowing the IC to document justified exceptions.

### 3.2. Signs of "False Green"

A dashboard can appear green while impact persists:

- Load shedding rejects requests pre-app so backend errors drop while users go unserved.
- Traffic shifting drops an entire region/tenant from measurement.
- Circuit breaker OPEN stops downstream timeouts while the feature remains disabled.
- Paused workers freeze queue growth in some metrics while oldest age and TTL worsen.
- Client requests fail to reach the edge and vanish from dashboards.
- Measuring only successful requests while ignoring pending/unknown or committed-yet-lost-response transactions.

Therefore, before deciding reopen vs. recurrence, inspect **business outcomes, original-demand denominators, excluded scopes, data, and workaround states**—not just one latency line.

### 3.3. Stability Windows Must Have Evidence

A recovery gate may require:

- User-journey SLIs meeting thresholds across representative load cycles.
- No anomalous spikes in errors/retries/timeouts.
- Downstream having headroom without overloading from shifted traffic.
- Queue age, DLQ, retention, and data reconciled within required scope.
- Disabled/throttled features clearly described; never called fully restored while degraded.
- Monitoring and on-call routing active without unintended silences.

**A stability window holds only within measured scope.** If peak traffic has not occurred yet, record untested conditions and residual risk.

## 4. When Should You Reopen an Old Incident?

### 4.1. Conditions Generally Supporting Reopen

1. **Closure gate proven unmet:** user outcome unrecovered, data unsafe, or severe risk missed.
2. **Episode never ended:** impact persisted or dropped temporarily under an active guard, yet remains the same episode per organizational definition.
3. **Mitigation failed:** an action logged as effective actually failed or regenerated part of the old impact.
4. **Initial scope underestimated:** cohorts/regions/clients suffered from the same onset yet were discovered post-closure.
5. **Action presumed complete was actually incomplete**, leaving original recovery targets unmet.
6. **Authorized role mandates continuing the same incident** per policy, e.g., new findings show the same risk unfolding.

### 4.2. Examples

A checkout incident closed at 10:20 after rolling back to v1. At 10:45, long-lived sessions keep hitting v2 and timing out; those users belong to the same cohort impacted since 09:02. Because the initial recovery gate missed long-lived sessions and impact never stopped for them, **reopening the old incident** may fit. The timeline logs late detection and adjusts impact—never alter onset to shorten duration.

Another example: report workers were paused, queue depth stabilized, so the IC assumed recovery. Post-closure, oldest message age exceeded retention and jobs expired. Because this stems from the same episode and the data-safety closure gate failed, immediately evaluate reopening/dedicated incident response while preserving the old closure snapshot.

### 4.3. Reopening Never Erases Closure Trails

The record should preserve:

- Timestamp and approver of the initial closure.
- Status, evidence, and residual risks at closure time.
- Timestamp when reopen criteria surfaced, source, and reporter.
- Rationale: ongoing impact, unmet recovery gate, missed scope, or failed mitigation.
- Authorized role approving reopen and the new/reassigned IC.
- Current SEV, expanded scope, action log, and communication updates.
- Subsequent closure timestamp and new snapshot, once criteria pass.

**Never overwrite the old `closed_at` with a new time.** Keep closure/reopen history as separate events so reporting and postmortems can reconstruct truth.

## 5. When Should You Create a New Incident?

Create a new record when **a fresh impact episode needs independent coordination**. Common indicators:

- Previous impact ended per recovery criteria with a sufficient stability window.
- A distinct new onset is verified via metrics, audits, customer reports, or business data.
- A new change, dependency failure, load condition, or trigger occurred.
- Scope/SEV/owning teams differ enough to need a distinct IC, timeline, and decisions.
- Merging with the old incident would distort duration, impacted user counts, or ownership.

### Example

Checkout v2 was isolated; v1 served stably across representative load cycles, payment reconciliation finished within scope, and mitigations lifted safely. Next day, a new certificate rotation breaks Inventory connectivity, causing Checkout timeouts. This is a **new episode**. Link `recurrence-of` or `same-service-pattern` to the prior incident if helpful for learning, without stretching the old incident's `closed_at` into the next day.

### Same Root Cause Does Not Automatically Mean Same Incident

A retry design flaw can trigger incidents days apart. If the first ended and the second has its own onset, impact, and IC response, create a new incident linked to the unfinished finding/fix. This helps:

- Measure recurrence frequency and severity per episode.
- Expose that earlier actions remained unimplemented/unverified.
- Separate timelines and notices for the new event.
- Analyze why prior controls failed to prevent recurrence.

Never merge two incidents simply to shrink ticket volume or hide an overdue fix.

## 6. Related Incidents: Design Relationships Instead of Merging Everything

### 6.1. Useful Relationship Types

| Relationship | Meaning | Example |
|---|---|---|
| `recurrence-of` | New episode shares pattern or recurs from prior incident | Retry storm repeats a week later |
| `reopened-from` | Record reopened because old episode hadn't genuinely ended | Old sessions keep failing post-closure |
| `caused-by` | Evidence proves this event was caused by the other event/condition | Specific change broke dependency |
| `triggered-by` | Evidence of trigger from another change/event | Certificate rotation triggered connection loss |
| `dependency-impact` | Dependency incident impacts downstream service | Inventory outage slows Checkout |
| `follow-on` | Subsequent impact needing separate tracking | Backlog data loss discovered after API incident |
| `same-change` | Two incidents share a deploy/change without causal proof yet | Shared release window across two services |
| `same-pattern` | Similar symptoms/conditions, cause unclear | Multiple timeouts under high connection pools |
| `duplicate-of` | Another record describes the same episode needing a canonical record | Two teams file incidents for one outage |
| `supersedes` | New record replaces an erroneous/improper record per process | Duplicate resolved via canonical record |

Relationship names are an **illustrative model**. Real tools may use other link types; crucially, never attach `caused-by` solely from time correlation.

### 6.2. Parent/Child or Peer Links?

Not every related incident needs parent/child:

- **Parent/child** fits when one large event splits into parallel response/impact tracks with distinct owners, yet needs one umbrella incident for coordination and messaging.
- **Peer/related** fits when two independent episodes need separate ICs and timelines while sharing a change, dependency, or pattern.
- **Duplicate/canonical** fits when multiple records cover one episode; designate one canonical record and link the others preserving history.

Avoid creating a catch-all "parent incident" lacking clear owner, severity, and criteria. Parents need clear rollup goals and coordinators; children still need scoped timelines, impact, ICs, and decisions.

### 6.3. Example Link Graph

```mermaid
flowchart TD
    P["INC-100: Checkout outage, 20/11"] -->|follow-up| A["FIX-RETRY-01: Retry budget"]
    P -->|reopened-from if same episode| R["INC-100 reopened: old sessions keep failing"]
    P -->|recurrence-of if episode ended| N["INC-117: Checkout timeout next day"]
    D["INC-116: Inventory dependency outage"] -->|dependency-impact| N
    N -->|same-pattern, cause unproven| A
    X["INC-118: duplicate record"] -->|duplicate-of| N
```

In this example, only **one actual branch** applies after analysis: `R` or `N`, never both by default. `INC-116` can be the dependency incident while `INC-117` is Checkout's incident; explicit linking helps both ICs coordinate.

## 7. Decision Tree: Reopen, New, or Related?

```mermaid
flowchart TD
    A["New signal or evidence arrives post-closure"] --> B["Assess safety and immediate impact"]
    B --> C{"Ongoing harm / response needed?"}
    C -->|Yes| D["Activate on-call/IC, containment, and current escalation"]
    C -->|Unclear| E["Verify urgently; maintain protective guardrails"]
    C -->|No| F["Classify type of new info"]
    D --> G{"Did old episode genuinely end?"}
    E --> G
    F --> H{"Historical fact / correction only?"}
    H -->|Yes| I["Amendment + follow-up; review notice obligations"]
    H -->|No| G
    G -->|No, ongoing impact / flawed closure gate| J["Reopen old incident per authority"]
    G -->|Yes, new episode with distinct onset| K["Create new incident with own ID/SEV/IC"]
    G -->|No new incident, only open action| L["Keep follow-up/risk tracker; do not auto-reopen"]
    K --> M{"Related to old incident?"}
    M -->|Yes| N["Link recurrence/caused-by/dependency/follow-on"]
    M -->|No| O["Manage as independent incident"]
    J --> P["Preserve old snapshot, log reopen event and notify"]
    N --> Q["Sync owners, timeline, and communications"]
    O --> Q
    I --> Q
    L --> Q
    P --> Q
```

### How to Apply the Decision Tree

1. **Safety first:** if harm is active, open response per workflow before classifying records.
2. **Continuity:** check whether impact ever passed recovery criteria and a representative stability window.
3. **Purpose of new info:** historical data, unended impact, or fresh episode?
4. **Relationships:** attach causal links only with evidence; otherwise use `same-pattern`/`suspected-related` or log a hypothesis.
5. **History:** never erase snapshots, IDs, or initial closure timestamps.

## 8. SEV Classification and IC Roles When Reopening or Creating New

### 8.1. Do Not Automatically Inherit Old SEV

When reopening or opening a new incident, **evaluate severity against current impact and policy**. Never assume:

- Reopen keeps the exact old SEV.
- A new incident on the same service must share the old SEV.
- A high-SEV parent automatically forces every child to the same tier.
- Low severity means no incident record is needed.

Impact may have grown or shrunk: tenants, regions, user journeys, data correctness, recoverability, obligations, and duration all weigh in. If policy mandates **minimum tiers by risk type** (security/data/payment), comply regardless of small request counts.

### 8.2. Who Can Reopen?

Policy may allow on-call/IC to reopen directly, or require an incident manager role. Clarify:

- Who can **declare/reopen** urgently?
- Who can change SEV?
- Who can only file tickets and must page an IC?
- Who can approve subsequent closure?
- If the old IC is unavailable, who serves as new/acting IC?
- Who authorizes risk acceptance and closure?

Never wait for the previous IC to return during hazardous ongoing impact. Record **the active assigned IC**, handoff timestamp, and transfer from the old record.

### 8.3. The Old IC Does Not Automatically Own New Incidents

A new incident needs command under the live on-call rotation. The previous IC may supply context or advise technically, yet should not stay locked into coordinating new episodes after finishing duty. Conversely, on reopen of the same episode, policy can assign a fresh IC to keep continuity without depending on the previous person's availability.

### 8.4. Concurrent Incidents

If a dependency incident and a service incident run simultaneously:

- Each record has its own IC/SEV/impact and goals.
- Designate a **liaison/integration owner** if coordination is needed.
- Sync shared changes, traffic shifts, data consistency, and notices.
- State clearly which service is the fault source and which suffers downstream impact; avoid blame.
- Downstream incidents must not auto-close just because the dependency closed; verify outcomes for downstream users.

## 9. Handling Late Evidence Post-Closure

Not all post-closure evidence demands reopening. Classify carefully:

| New Evidence | Current Impact State | Typical Record Handling |
|---|---|---|
| Payment callback confirms late success; zero ongoing risk | Historical impact already settled | Reconciliation amendment/snapshot; follow-up on exceptions |
| Callback reveals duplicate charges and retries continue running | Ongoing financial/data harm | Activate response; reopen/new per continuity, data/payment escalation |
| Client logs show an affected cohort missed from initial onset | Prior episode impact underestimated | Impact amendment and evaluate reopen/review per closure policy |
| New release triggers same symptoms after stability period | New episode | New incident; link `recurrence`/`same-pattern` |
| Fix ticket still open while workaround safe and well-monitored | No new impact | Continue follow-up; do not reopen merely for open ticket |
| Repeated alert with zero user impact and below near-miss trigger | Below incident criteria | Event/alert/trend record per policy |
| Postmortem disproves old cause hypothesis while system stable | No ongoing impact | Amend postmortem, open technical investigation/action |
| Alert/monitor accidentally silenced, no outage yet | Elevated detection risk | Restore monitor, risk/action; incident if policy triggers require |

### 9.1. Historical Consequence vs. Ongoing Impact

For example, 100 report jobs expired by TTL yesterday and can no longer be recovered. That is a serious consequence requiring investigation, notices, and corrective action; **reopening is not strictly required merely due to late discovery** if the episode ended and no active response is needed. However, if the queue is still dropping jobs or new transactions remain wrong, respond immediately.

Distinguish **current system state** from **historical severity**. Never downplay past harm merely because dashboards are green today.

### 9.2. Versioned Impact Counts

Keep old snapshots and append new snapshots:

| Snapshot | As-of | Completed | Failed | Pending/Unknown | Meaning |
|---|---|---:|---:|---:|---|
| Impact v1 | 09:24 UTC | 1,590 | 510 | 300 | Outcome at core recovery |
| Reconciliation v2 | 10:05 UTC | 1,870 | 530 | 0 | Outcome after settling 300 pending |
| Late evidence v3 | Next day | Per new verification | Per new verification | Per new verification | Never overwrite v1/v2 |

Numbers are illustrative. Every snapshot must preserve the same **logical operation definition**, sources, queries/ledgers, cohort scope, timezone, and verifier. If calculation methods change, explain why versions cannot be compared directly.

## 10. Avoiding Duplicate Incidents

Two teams may receive alerts simultaneously and open two incidents for the same outage. Never delete a record without preserving history.

### 10.1. Canonical Record Workflow

1. Verify whether both records share the same onset/impact/episode.
2. Designate one record **canonical** per policy—usually the one held by IC/incident program.
3. Transition the other to duplicate/superseded status per tooling.
4. Link `duplicate-of` to the canonical ID; preserve creators, timestamps, notes, links, and logged actions.
5. Migrate/link valuable evidence and decisions so nothing unique to the duplicate disappears.
6. Notify both teams, on-call, and updated channels so statuses stay aligned.
7. If one record already carried its own IC/SEV or distinct impact, verify carefully before merging; it may be a related service incident rather than a duplicate.

### 10.2. Signs Two Records Are Truly Duplicates

- Identical triggering event, onset window, and scope.
- One record merely echoes the other's alerts/notes without a separate episode.
- Both groups pursue identical recovery goals for the same user impact set.
- No evidence that one service/region faces an independent incident.

**Identical symptoms do not prove duplication.** One shared outage can warrant separate service incidents if each team owns distinct impacts and response paths. In that case, use parent/related links instead of merging.

## 11. Post-Closure States and Monitoring Conditions

A closed incident may still carry **follow-ups, workarounds, or residual risks**. Assign a clear management state:

- **Closed with monitored residual risk:** closed per policy, risk has owner/monitor/expiry.
- **Closed with follow-up actions:** preventive work tracked in issue tracker, zero active harm.
- **Reopened:** old episode continues or closure gate proven invalid.
- **New incident linked:** fresh episode needing independent response.
- **Amended record:** historical or impact update without re-activating response.

Never use `Closed` to hide an unowned workaround, disabled monitor, or uncontained data risk. If a residual risk breaches limits or begins harming users, escalate/reopen/declare per policy.

### What Monitoring Must Answer

| Residual Type | Watch Signal | Trigger to Consider Incident |
|---|---|---|
| Feature flag OFF | Degraded user journey, dependency health, staged enable outcome | Re-enabling breaks core flow or exceeds impact limits |
| Throttled worker concurrency | Oldest age, DLQ, retention, accepted/completed | Imminent job loss or ongoing SLA breach |
| Traffic on standby region | Writer ownership, replication lag, capacity, regional errors | Data safety loss, split-brain, or target region fails |
| Retry fix not in prod | Retry ratio, downstream saturation, canary | Recurrence crosses incident triggers |
| Payment reconciliation | Unknown transactions, duplicate detectors, vendor callbacks | Wrong transactions or duplicate charges persist |
| Modified alerts | Rule health, notification routing, synthetic/business SLIs | Loss of critical risk detection per policy |

### Watch Periods Are Not One Fixed Number

Pick durations by **load cycles, batch schedules, callback lags, retention, risk, and SLOs**. An API can be observed across intraday traffic cycles; a nightly report must wait for the next batch run; payment callbacks may lag per contract terms. Record:

- Window start/end with timezone.
- Representative conditions observed vs. unseen conditions.
- Watcher and shift-rotation backup.
- Dashboards/alerts and escalation thresholds.
- When enhanced watching ends or hands off to BAU.

Never declare "watched 30 minutes so we're safe" before peak load or batch execution occurs.

## 12. End-to-End Scenario: Checkout Recovers Then Errors Reappear

**Hypothetical scenario:** Incident `INC-100` occurred on 11/20. Checkout v2 retried excessively when Inventory slowed. IC rolled back to v1, throttled worker concurrency; checkout recovered, status page updated, and the incident closed after closure gates passed per policy. The long-term retry fix remains in follow-up `FIX-RETRY-01`.

### Case A — Same Episode, Never Truly Ended

Twenty minutes later, old-session requests keep hitting v2 because long-lived connections did not drain; the same user cohort keeps timing out. The aggregate new-traffic dashboard sees only v1 and looks green.

**Classification:** Reopening `INC-100` likely fits because the recovery gate missed old sessions and initial episode impact never ended.

Actions needed:

1. Activate IC/on-call per policy; maintain/restore safety measures.
2. Log `reopened_at`, session evidence source, and missed scope.
3. Preserve original `closed_at` and closure snapshot v1.
4. Assess SEV on current impact; do not blindly inherit old SEV.
5. Update communications/status page if users remain impacted.
6. Investigate why monitoring missed long-lived connections and file a dedicated action.

### Case B — Fresh Episode After Verified Stability

Checkout ran v1 stably across load cycles, v2 sessions drained, payment reconciliation settled within scope, and report backlog became safe. On 11/22, a new certificate rotation breaks Inventory connectivity and checkout times out.

**Classification:** File a new `INC-117`, linking `recurrence-of` or `same-service-pattern` to `INC-100` where justified. Never alter `INC-100`'s `closed_at`.

Actions needed:

1. Create new incident ID, timeline, scope, and independent SEV.
2. Assign live IC/on-call; record service dependency and relevant change.
3. Link `INC-100` and `FIX-RETRY-01` to inspect whether the old fix relates.
4. Do not claim the retry issue caused this outage when the observed trigger is certificate rotation.
5. Update status/communications for the new episode.
6. Postmortem may review both episodes together for pattern analysis, keeping data and decisions separate.

### Case C — Late Historical Facts Only

On 11/23, the vendor confirms 12 pending transactions from `INC-100` actually failed; zero new retries occurred and all cases settled per workflow.

**Classification:** Amend snapshot and update reconciliation/follow-up. No need to reopen solely for historical count changes if no active response is needed and policy allows.

If instead the vendor discovers 3 duplicate charges with retries still running, assess current harm and activate incident response immediately.

## 13. Scenario: One Dependency Incident and One Service Incident

Inventory suffers an independent outage. Checkout times out in cascade, while payment and order services stay healthy. Both teams coordinate:

- `INC-INV-20`: Inventory incident, owned and commanded by Inventory team.
- `INC-CHK-31`: Checkout incident, owned and commanded by Checkout team, linked `dependency-impact` to `INC-INV-20`.

**One record across the whole platform is not mandatory.** Each side may need:

| Item | Inventory Incident | Checkout Incident |
|---|---|---|
| User/system impact | Inventory API unavailable | Users unable to complete checkout |
| IC | Inventory IC | Checkout IC |
| SEV | Per Inventory impact and policy | Per Checkout user impact |
| Mitigation | Failover/cache/quota at Inventory | Fallback/disable optional path/load shedding |
| Recovery gate | Inventory correctness/latency/capacity | Valid checkout completions and payment correctness |
| Communication | Relevant dependency/service status | Checkout journey status |
| Closure | Per Inventory criteria | Only once Checkout independently verifies recovery |

When Inventory closes, Checkout does not auto-close. Measure **end-user outcomes** and ensure Checkout mitigations are lifted/held under control.

## 14. Scenario: Payment Data Issues Discovered Post-Closure

A payment timeout was marked resolved because application errors disappeared. Two days later, ledgers and provider reports show duplicate transactions. The team must:

1. **Assess current hazard:** are new duplicates still charging, are retries still running, or is this purely past fallout?
2. **Protect users:** stop active duplication mechanisms, control retries, and execute authorized compensating actions.
3. **Engage specialist workflows:** Payment/Data/Security/Finance/Support per policy, keeping transaction details out of wide channels.
4. **Choose reopen vs. new:** missed same episode or flawed closure gate → reopen; fresh episode with own onset → new; ceased historical fallout → amendment/follow-up may fit.
5. **Preserve evidence:** ledger/vendor snapshots, `as_of`, queries, idempotency keys, audits, and verifiers.
6. **Re-evaluate SEV/communications:** do not inherit old tier if current impact differs; notify per obligations and provide accurate user guidance.
7. **Update postmortem/actions:** why earlier closure believed zero duplicates existed, which sources were unobserved, and which guardrails to add.

Never mark "reopened" merely to get attention on a ticket if the event is genuinely a new episode. **Record labels never replace protecting data and customer entitlements.**

## 15. YAML Runbook Template: Reopen / New / Related Decision

This template is an **illustrative decision-logging framework**, not a rigid schema or auto-incident creator. Map statuses, authorities, and relationships to your approved platform. `PENDING` fields must be replaced with verified real data.

```yaml
assessment:
  id: "POST-CLOSURE-REVIEW-001"
  observed_at: "2026-11-22T09:15:00Z"
  source_incident:
    id: "INC-100"
    original_closed_at: "2026-11-20T10:20:00Z"
    closure_snapshot: "INC-100-closure-v1"
    original_severity: "Per policy at that time"
  signal:
    summary: "Checkout timeouts reappeared post-closure"
    source_links:
      - "SLI link with absolute time range"
      - "Alert/event link"
      - "Support report link if applicable"
    current_user_impact: "PENDING_VALIDATION"
    data_safety: "PENDING_DOMAIN_CHECK"
    active_mitigation: "Inspect flags, routes, workers, and retry policy"

decision:
  classification: "PENDING"
  allowed_values:
    - "REOPEN_SAME_EPISODE"
    - "CREATE_NEW_INCIDENT"
    - "AMENDMENT_ONLY"
    - "FOLLOW_UP_ONLY"
    - "EVENT_OR_ALERT_ONLY"
    - "DUPLICATE_LINK"
  rationale: "Record evidence on continuity, onset, and scope"
  approved_by: "IC/Incident Manager per policy"
  approved_at: "PENDING"
  policy_reference: "Incident lifecycle policy/version"

reopen:
  source_incident_id: "INC-100"
  reopened_at: "PENDING"
  reason: "PENDING"
  evidence:
    - "Evidence of ongoing impact or flawed closure gate"
  current_severity: "Re-evaluate per current impact"
  incident_commander: "New/reassigned IC"
  original_closed_at_preserved: true
  closure_snapshot_preserved: true

new_incident:
  id: "INC-117"
  declared_at: "PENDING"
  impact_onset: "PENDING"
  current_severity: "Per policy and new episode impact"
  incident_commander: "Current IC"
  parent_or_peer_relation: "PEER_OR_CHILD_AS_JUSTIFIED"
  related_to:
    - id: "INC-100"
      relationship: "RECURRENCE_OF_OR_SAME_PATTERN"
      confidence: "CONFIRMED_OR_HYPOTHESIS"
    - id: "INC-INV-20"
      relationship: "DEPENDENCY_IMPACT"
      confidence: "EVIDENCE_BASED"

amendment:
  required: false
  source_snapshot: "INC-100-closure-v1"
  new_version: "PENDING"
  reason: "PENDING"
  changed_fields: []
  evidence_links: []
  approver: "Per policy"

coordination:
  incident_owner: "Designated IC"
  technical_owner: "Service owner"
  data_owner: "When data impacted"
  communications_owner: "Per incident matrix"
  current_watch:
    - "Business SLI by cohort/region"
    - "Retries/errors and downstream saturation"
    - "Queue age/DLQ/retention if applicable"
    - "Payment reconciliation if applicable"
  escalation_trigger: "Thresholds confirmed by policy/owners"

links:
  previous_incident: "INC-100"
  evidence_manifest: "Access-controlled link"
  mitigation_register: "FIX/MIT/RISK tracker link"
  postmortem: "Related review link"
  communications: "Versioned message links per audience"

audit:
  decision_recorded_by: "Recorder"
  decision_timestamp: "PENDING"
  previous_state_preserved: true
  next_review_at: "Per risk/policy"
  handoff_acknowledged: false
```

**Note:** never populate both `reopen` and `new_incident` simultaneously as executed decisions. The template shows branches for illustration; real records must commit to the approved branch and mark unused branches inapplicable.

## 16. Classification Helper Pseudocode

The Python snippet below standardizes assessment questions. It **never auto-decides SEV, opens incidents, or replaces IC authority**.

```python
def classify_post_closure_signal(signal):
    """
    signal fields are evidence-backed assessments, not raw alert guesses.
    Returns a recommendation for human review only.
    """
    if signal.get("active_harm") is True:
        if signal.get("same_episode_continuity") is True:
            recommendation = "REOPEN_SAME_EPISODE"
        elif signal.get("new_onset_confirmed") is True:
            recommendation = "CREATE_NEW_INCIDENT"
        else:
            recommendation = "DECLARE_OR_ESCALATE_PENDING_CLASSIFICATION"

    elif signal.get("historical_fact_only") is True:
        recommendation = "AMENDMENT_OR_FOLLOW_UP"

    elif signal.get("duplicate_record_confirmed") is True:
        recommendation = "LINK_TO_CANONICAL_INCIDENT"

    elif signal.get("risk_triggered") is True:
        recommendation = "ASSESS_INCIDENT_TRIGGER_AND_OWNER"

    else:
        recommendation = "MONITOR_OR_TRACK_AS_EVENT"

    return {
        "recommendation": recommendation,
        "requires_human_authority": True,
        "evidence_to_review": signal.get("evidence_ids", []),
        "uncertainties": signal.get("unknowns", []),
    }


# Example only: a continuing impact from the original episode.
example = {
    "active_harm": True,
    "same_episode_continuity": True,
    "new_onset_confirmed": False,
    "evidence_ids": ["EVD-ROUTE-SESSION-01", "EVD-CHECKOUT-02"],
    "unknowns": ["Long-lived client sessions not fully sampled"],
}
print(classify_post_closure_signal(example))
```

### What Must Never Be Automated by Such Logic Alone

- Asserting causality from two simultaneous alerts.
- Deciding risk acceptance, severity, or approval authority.
- Marking data safety before domain-owner ledger verification.
- Merging multi-service/multi-IC incidents solely on matching symptom names.
- Auto-closing incidents on a brief green metric window.

Code can flag **items needing review**, while the IC and domain owners weigh evidence, policy, and impact.

## 17. Communicating When Reopening or Filing a New Incident

When post-closure status shifts, past notice recipients may still assume the incident is over. **Update the right audiences with accurate content and timing**, not just internal records.

### 17.1. When Reopening

Internal notices can read:

> "INC-100 reopened at [timestamp + timezone] after detecting [impact/unmet closure gate] in [cohort/region]. Original closure snapshot remains preserved; team is verifying episode continuity and updating SEV per current impact. On-call/IC assumed coordination; [verified] protective measures remain active pending new decisions."

Customer notices should describe **current impact and required customer actions**, without forcing users to parse internal "reopen" jargon.

### 17.2. When Creating a New Incident

Include the new ID and clarify if helpful that this is a distinct event:

> "We are investigating a new incident affecting [journey/scope] beginning around [time]. This event is tracked separately from the earlier incident for accurate scope and progress updates. [Feature] is currently [status], and updates will continue via [channel]."

Never say "same root cause" before proof exists. "Exhibiting similar symptoms while relationship is under investigation" is safe when accurate.

### 17.3. When Issuing Only an Amendment

Corrigenda should specify **what changed, why, and whether user guidance shifted**. If only internal historical numbers changed with zero customer impact, internal record updates may suffice per policy. Avoid alarmist broad blasts when unneeded, yet never leave misleading info where users still rely on it.

### 17.4. Synchronizing Channels

Verify:

- Incident channel and on-call handoff carry accurate new IC/SEV/ID or reopen status.
- Status page preserves old incident history and posts an update or new incident per policy.
- Support macros/FAQs distinguish old transactions under reconciliation from new requests.
- Leadership/Product/Business receive incident links and follow-up risk updates.
- Vendor cases reopen or spawn linked cases with internal owners if needed.
- Postmortem/tracker maintain bidirectional links without erasing old snapshots.

**Never flip an old incident's status page entry back to "ongoing" solely to reuse a URL** when policy dictates a separate status entry for a new event. Conversely, if the old incident reopened, preserve update history and mark the reopen timestamp.

## 18. Preserving Operational Metrics on Reopen/New

### 18.1. MTTR and Impact Duration

Reopening the same episode may require measuring **continuous or cumulative duration** per internal rules. Creating a new incident measures the new episode separately while linking patterns. No single MTTR definition is universal:

- Some organizations count from impact onset to recovery.
- Some count from declared to resolved.
- Others separate time-to-detect, time-to-mitigate, and time-to-restore.

Explicitly state metric definitions alongside reopen/recovery timestamps; never tweak timestamps to flatter metrics.

### 18.2. Reopening Can Shift Reporting Snapshots

An incident closed on 11/20 then reopened 11/20 at 11:00 due to lingering old sessions can be reported as:

- **One continuous episode** with two closure/reopen markers, if policy defines it so.
- **Two impact intervals** inside one incident if impact dipped yet closure hadn't genuinely finalized.

What matters is clarity in policy and records. Never take only the final `closed_at` and delete the first closure timestamp; separate "time to first recovery" from "time to final closure" if both are tracked.

### 18.3. Related New Incidents Must Not Pool Denominators

If a new incident impacts 500 logical operations, do not add them to the prior incident as one episode when onsets differ. Trend dashboards can aggregate patterns, while **raw per-incident data stays independent**.

### 18.4. Severity Changes

Preserve:

- Severity at declaration.
- Every upgrade/downgrade, timestamp, and approver.
- Evidence and reason for change.
- Severity at closure.
- New severity/review requirement upon reopen or new incident.

Never overwrite old labels to match final severity and lose early decision context.

## 19. Updating Postmortems and Action Items on Recurrence

### 19.1. On Reopening the Same Incident

Draft postmortems can absorb the new timeline, scope, and decisions before approval. If already approved:

- Preserve the old version and record an amendment.
- Review which findings/actions proved insufficient or ineffective.
- Never blame the earlier postmortem writer; examine evidence available then.
- Create new follow-ups/actions or reopen actions failing acceptance.

### 19.2. On Creating a New Same-Pattern Incident

Link the new incident to:

- Prior postmortem and relevant findings.
- Old fix tickets, rollout state, and acceptance evidence.
- Active MITs/residual risks.
- Drill/runbook results.

Review should ask **why controls designed after the prior incident failed to stop the new one**:

1. Was the fix undeployed, scoped too narrowly, or tested improperly?
2. Was a mitigation lifted prematurely or did it cause side effects?
3. Did tests/alerts miss new load, tenants, regions, clients, or dependencies?
4. Were owners/deadlines/authority ambiguous or under-resourced?
5. Is this a distinct failure mode sharing surface symptoms?

### 19.3. Do Not Just Duplicate the Same Action

If `FIX-RETRY-01` is still open, link the new incident to it, assess why it remains unfinished, and evaluate delay risk. Avoid filing an identical `FIX-RETRY-02` leaving both open with nobody driving. If scope genuinely differs, create a distinct item with clear relationships.

## 20. Sample Incident Log Entries for Reopen / New / Amendment

### Reopen Entry Template

> **Incident:** INC-100. **Event:** Reopened. **At:** [timestamp with timezone]. **Authorized by:** [IC/role per policy]. **Reason:** [evidence of unended episode impact or unmet closure gate]. **New evidence:** [EVD IDs, scope, source, confidence]. **Impact now:** [cohort, operations, region, data safety]. **SEV now:** [assessed per policy]. **IC:** [assigned coordinator]. **Original closure snapshot:** [ID/version, preserved]. **Communications:** [channels needing updates and owners]. **Next review:** [milestone, DRI].

### Related New Incident Template

> **New incident:** INC-117. **Declared at:** [timestamp]. **Impact onset:** [estimated time/interval]. **SEV:** [per policy]. **IC:** [designated role]. **Related to:** INC-100 (`recurrence-of`/`same-pattern`/`dependency-impact` — pick evidenced link). **Reason for separate record:** [new episode, separate onset, distinct owner/impact/response]. **Shared evidence/change:** [IDs]. **Independent recovery criteria:** [SLIs/data/guardrails]. **Communication:** [channels and owners].

### Amendment Template

> **Record:** INC-100. **Version:** v2. **Amended at:** [timestamp]. **New evidence:** [source/EVD ID]. **Fields changed:** [impact counts, scope, timeline, confidence]. **Previous snapshot:** [v1]. **Reason:** [late reconciliation/missed cohort discovered]. **Does this require active response?** [yes/no + rationale]. **Approved by:** [role]. **Communication/action:** [if needed].

## 21. Common Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| Reopening on every repeated alert | Distorts episode history and MTTR | Verify continuity, stability window, and impact |
| Opening new incident for unended impact | Splits one episode, blurs IC ownership | Reopen per policy while preserving closure snapshot |
| Reopening just to track an open fix | Misuses incident response as backlog | Track follow-ups with DRI/DoD; reopen only on trigger/impact |
| Merging on matching symptoms as duplicates | Loses independent incidents or per-service impact | Compare onset, scope, change, and ownership |
| Forcing reopen on shared root cause | Cannot measure recurrence rate | Open new incident if prior episode ended |
| Dumping multiple services into one ownerless record | Blurs IC, SEV, and per-service recovery criteria | Use purposeful parent/child or peer links |
| Overwriting old `closed_at` on reopen | Erases initial closure and duration | Log `reopened_at`, keep snapshot and event log |
| Auto-inheriting old SEV | Fails to reflect current impact | Reassess per policy and evidence |
| Calling green metrics recovery | Load shedding/OFF flags mask user failures | Measure logical operations, data, downstream, and scope |
| Tagging `caused-by` just for shared release window | False causal conclusions | Use `same-change`/`suspected-related` until verified |
| Ignoring dependency incident when service turns green | Downstream user impact may persist | Verify each service's own user outcomes |
| Treating past fallout as active incident | Noises response and skews metrics | Amendment/follow-up when no active harm needs response |
| Skipping incident despite corrupt data due to API 200 | Misses severe correctness failures | Rely on data invariants and risk triggers |
| Deleting duplicate records | Destroys audits, notes, and unique evidence | Canonical + `duplicate-of`, preserve history |
| Not updating Support/status page on reopen | Users rely on stale notices | Communications owner and versioned messaging |
| Reopening without assigning live IC | Coordination accountability drifts | Roster-based handoff/acting IC |
| Closing downstream incident when dependency closes | Skips end-to-end journey verification | Affected service's own recovery gate |
| Postmortem ignoring prior fixes | Same bug recurs without systemic learning | Link actions and verify effectiveness |

## 22. Scenario Exercises

**Scenario A — Green dashboard due to OPEN circuit breaker.** Checkout 5xx dropped near zero once the breaker opened. Users still lose recommendations and some checkout paths hit fallback. The incident was closed.

*Hint:* Verify user journeys and scope. If closure gates marked this fully restored while scoped features remain degraded, evaluate reopen/correction per policy. If degraded mode was approved and monitored, do not reopen merely because the breaker stays OPEN.

**Scenario B — Errors return after a day of stability.** Checkout v1 ran well through peak, mitigations removed safely. A new certificate rotation times out Inventory.

*Hint:* New incident with separate onset/SEV/IC; link `same-pattern` or `caused-by` once evidenced. Never alter the old incident's closure timestamp.

**Scenario C — Old sessions keep sending failing requests.** New traffic shifted to v1, yet undrained sessions keep calling v2 right after closure.

*Hint:* Reopen same episode since initial impact never ended; keep closure snapshot and record missed scope.

**Scenario D — Fix ticket open while system stays safe.** Retry fix unrolled, rollback held, alerts/monitors and owners active, residual risk approved per authority.

*Hint:* Continue follow-up; do not reopen just because the long-term fix isn't done. Watch workaround removal preconditions and recurrence triggers.

**Scenario E — Payment callback confirms old transaction succeeded.** Post-closure callback settles a pending operation; no fresh retries.

*Hint:* Reconciliation amendment/snapshot and update notices/ledgers if needed. No need to reopen if zero ongoing harm exists and closure gates weren't violated per policy.

**Scenario F — Payment callback reveals duplicate charge.** Provider confirms double capture while retries continue firing.

*Hint:* Immediate containment and domain escalation; determine same vs. new episode, reopen/new per evidence. Never file just a routine action item.

**Scenario G — Two teams file records for one outage.** Edge team and Checkout team open incidents within one minute, sharing onset and cohort.

*Hint:* Check duplicate vs. independent service incidents. If identical episode, pick canonical and link `duplicate-of`; if each owns distinct impact/response, keep both and link.

**Scenario H — Dependency closed while downstream still failing.** Inventory recovered, yet Checkout workers hold stale connection pools unable to process requests.

*Hint:* Checkout incident continues until Checkout user journeys pass recovery gates. Dependency closed never auto-closes downstream; keep `dependency-impact` link.

**Scenario I — Near miss with zero 5xx.** Fencing stopped dual database writers, but only after a manual off-runbook step.

*Hint:* Evaluate near-miss and data-integrity triggers per policy. May warrant an incident/review despite zero user-facing errors; save audits and assign safety actions.

**Scenario J — Missed cohort discovered.** Post-closure client telemetry reveals 5% of tenants in region B suffered from the old onset, not a fresh wave.

*Hint:* Amend impact and consider reopening if initial closure gates/scope failed or response is still needed. Preserve old onset rather than logging a new onset.

**Scenario K — Higher new severity.** Initially low-SEV incident; two days later unauthorized personal-data access is uncovered in the same episode.

*Hint:* Activate Security/Privacy/Legal processes and re-evaluate severity/incident record per policy. Never let the old label constrain response; keep access-controlled evidence channels.

**Scenario L — Repeated alerts without impact.** High CPU alert fires three times, auto-recovering each time with zero SLO breach or near-miss trigger.

*Hint:* Track as event/trend and file capacity action; do not auto-create SEV incidents just to group alerts. If recurrence trips policy triggers, open appropriate review/incident.

**Scenario M — Duplicate incident made independent decisions.** Another team's record executed a separate mitigation and sent separate notices before being recognized as the same outage.

*Hint:* Never delete records or lose executed decisions. Pick canonical per policy, link `duplicate-of`, migrate valuable evidence/actions, communicate, and retain audit trail.

**Scenario N — Postmortem published, then new evidence arrives.** Audit proves an earlier causal hypothesis wrong; service currently unaffected.

*Hint:* Issue new postmortem version/amendment, updating findings and actions as needed. No need to reopen incident if zero active response is required.

## 23. Post-Closure Decision and Update Checklist

**Safety and Impact**

- [ ] Checked for ongoing harm, data/security issues, unknown transactions, or risk triggers.
- [ ] Verified user/business outcomes, denominators, cohorts, regions, and metric-excluded paths.
- [ ] Checked mitigations, workarounds, alert silences, queues/DLQ, and removal preconditions.
- [ ] If ongoing harm exists, on-call/IC/containment activated immediately without waiting on record classification.

**Choosing Record Type**

- [ ] Did the old episode genuinely end per recovery gates and appropriate stability window?
- [ ] Is there a fresh onset and independent coordination need?
- [ ] Is new info solely historical amendment or needing active response?
- [ ] Explicitly chosen reopen, new, related, amendment, follow-up, or event?
- [ ] If multiple records exist, checked duplicate/canonical vs. independent service incidents?

**Authority, SEV, and History**

- [ ] Role authorized to declare/reopen/create/close identified per policy.
- [ ] Active IC, current SEV, and service owners assigned/acknowledged.
- [ ] Never auto-inherited old severity; changes carry timestamps, evidence, and approvers.
- [ ] Preserved original `closed_at`, closure snapshot, incident ID, and audit trail.
- [ ] Meaningful relationships between incidents without claiming causality from mere correlation.

**Evidence, Communications, and Follow-Up**

- [ ] New timelines and impact snapshots carry `as_of`, sources, timezone, and confidence.
- [ ] Evidence manifests/links, permissions, and sensitive data properly controlled.
- [ ] Status page, Support, on-call, leadership, and vendors updated per scope.
- [ ] FIX/MIT/RISK/Postmortem/action items bidirectionally linked with DRI/DoD.
- [ ] Related incidents carry independent recovery criteria and closure; closed dependency never auto-closes downstream.
- [ ] Post-closure monitoring/watch windows, triggers, and owners assigned per policy.
- [ ] Amendments and postmortem versions saved if historical facts changed.

## Takeaways

**Reopen the old incident when the initial episode never truly ended or closure gates proved invalid; create a new incident when a fresh episode requires independent coordination and measurement; link records when they share meaningful technical or operational relationships.** Late historical discoveries may require only an amendment, while an unfinished fix usually needs only follow-up—provided no ongoing harm exists and risks stay controlled.

In all cases, **protect users first, classify records second**. Preserve initial closure milestones, re-evaluate impact/SEV from evidence, assign active IC and owners, link meaningful relationships, update notices, and continue blameless postmortems. This discipline lets organizations react fast when trouble returns while keeping honest operational data to improve runbooks, fixes, and drills next time.
