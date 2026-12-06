# Recording Detection Time and Initial Information Sources

> **Chapter:** Incident Detection  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Focus:** Recording promptly and verifiably **when the organization became aware of an incident**, **which signal triggered that awareness**, **who received it**, and **where evidence came from**. Practice separating incident start time from alert, report, acknowledgment, and declaration timestamps; use these records for triage, Incident Command, urgent communications, recovery verification, and blameless postmortems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **impact start time**, **event occurrence time**, **measurement observation time**, **alert emit/receive time**, **actionable detection time**, **acknowledgment time**, **incident declaration time**, and **recovery verification time**.
2. Select and log the **initial information source** across SLIs, metrics, logs, traces, synthetics, RUM, business outcomes, customer support, partners, or manual checks without over-claiming.
3. Normalize timestamps to **UTC/ISO 8601**, preserving original timezones, clock provenance, ingestion lag, confidence levels, and unknown intervals.
4. Design a **minimal intake record** and **append-only event timeline**: who reported what, what was observed, which scope is affected, and which hypotheses remain unverified.
5. Evaluate evidence and link duplicate reports while preserving the **first detection milestone** and all independent sources.
6. Compute, interpret, and state limitations of **detection latency, acknowledgment latency, MTTD, and MTTA** when impact start time is only an estimate.
7. Translate detection records into severity/Incident Command decisions, calibrated communications, shift handoffs, and postmortem data.
8. Drill logging incidents with delayed alerts, skewed clocks, a silently broken cohort, and lost monitoring signals.

## 2. Why Must the First Few Minutes Be Recorded Accurately?

A checkout service returns HTTP 202 and all pods stay `Ready`. Some payment transactions miss confirmation deadlines. The first customer sees a stuck order at 09:06; the SLI system fires an alert at 09:12; on-call receives the page at 09:13 and acknowledges at 09:17; the Incident Commander declares an incident at 09:21. At 10:10, reconciliation reveals failures actually began at 09:03.

If you record only "Incident started 09:21," you erase the impact window before declaration. If you retroactively log "Detected 09:03" post-mortem, you **conflate impact start with when the organization actually knew**, distorting detection evaluation. If you write "Root cause known at 09:12," you turn an early hypothesis into false fact.

A solid detection record answers:

- **When did the signal appear?** By which system's clock, with what lag?
- **When did operations learn of it?** Who or which alert path received it and could act?
- **What was the first source?** SLI alert, synthetic, support, partner, or manual check?
- **What did the signal actually say?** Symptom and affected cohort—not necessarily root cause.
- **What evidence accompanies it?** Dashboards, event IDs, tickets, traces/logs, versions, windows.
- **What remains unknown?** Exact impact start, user count, correctness, or spread.

These facts power **immediate response** while enabling fair post-incident evaluation of detection pipelines.

## 3. From Technical Event to Incident Awareness: Key Timestamps

An incident has more than one timestamp. Establish a shared vocabulary so responders, coordination tools, and postmortems never use one label for different events.

| Suggested Field | Operational Definition | Typical Evidence Sources |
| --- | --- | --- |
| `impact_started_at` | Earliest verified or estimated time users began experiencing impact | Domain events, SLIs, RUM, synthetics, support history, reconciliation |
| `signal_occurred_at` | When the event described by a source actually happened per source clock | Request timestamps, browser events, partner events |
| `signal_observed_at` | When a probe/agent/app observed the symptom | Probe runs, metric samples, log events |
| `signal_emitted_at` | When the source system sent an alert/report/event outward | Alert state transitions, webhooks, submitted tickets |
| `signal_received_at` | When the organization's intake system received it | Alert gateways, helpdesk APIs, incident ingestion |
| `detected_at` | When a credible signal enabled the org/coordination flow to **recognize an actionable suspicion**, per agreed policy | Incident event ingested, alert routed to on-call, triage intake |
| `acknowledged_at` | When an accountable responder confirmed receipt and took ownership | Pager ACK, helpdesk assignment, on-call handoff |
| `incident_declared_at` | When authorized decision maker opened/classified the incident | Incident Commander log, incident management tool |
| `impact_confirmed_at` | When user impact was sufficiently verified | Synthetic/domain reconciliation, RUM, corroborated tickets |
| `mitigation_started_at` | When mitigation execution began | Change/audit logs, incident timeline |
| `impact_ended_at` | When new user impact stopped per evidence | SLIs, synthetics, business states |
| `residual_cleared_at` | When backlogs/pending transactions/wrong data finished clearing or transferred per policy | Reconciliation, recovery checklists |
| `incident_closed_at` | When the incident formally closed in coordination tooling | Incident tool, IC decision |

Not every incident captures all timestamps, especially in the first minutes. **Leaving fields blank with "unknown" beats inventing timestamps.** Past impact bounds can be refined later alongside evidence sources and edit timestamps.

### 3.1. Illustrative Timeline

```mermaid
timeline
    title Example: Impact Begins Before On-Call Awareness
    09:03 : Checkout impact starts (verified later)
    09:06 : First user observes error
    09:12 : SLI alert fires
    09:13 : Pager receives notification
    09:17 : On-call ACK
    09:21 : IC declares incident
    09:33 : Mitigation begins
    10:10 : New impact confirmed ended
    10:35 : Backlogged transactions cleared
```

All timestamps above are **hypothetical**. In production, attach timezones and confidence to each entry. Never replace original source records with post-hoc rewritten narratives.

### 3.2. "Detection" Requires a Consistent Convention

Organizations use "detect" in at least three ways:

1. **Machine observation:** a rule first evaluates an anomalous condition.
2. **System receives actionable alert:** an alert enters the paging/coordination path or a support ticket meets intake escalation rules.
3. **Human awareness:** on-call reads, verifies, and assumes ownership.

Pick one **standard definition for `detected_at`** while storing the others under distinct fields. For instance, this lesson defines `detected_at` as **when incident intake/on-call receives a signal sufficiently actionable to respond**, even before confirming root cause. `acknowledged_at` is when the accountable person confirms receipt. Teams using another convention must document it in their data contract before comparing MTTD.

**Never backdate `detected_at` to `impact_started_at` after a postmortem** just to make metrics look prettier. Impact start and organizational awareness are distinct events.

## 4. Initial Information Sources: Classification and Meaning

The first source recognized by the organization may not be the earliest physical measurement. It is simply the **first channel delivering an actionable signal** into coordination workflows.

| Initial Source | Signal Example | Advantages | What Must Still Be Verified |
| --- | --- | --- | --- |
| **SLI/SLO alert** | Checkout completion below SLO, high burn rate | Quantifies impact by journey | `good/bad` definitions, denominators, sample size, lag, cohorts |
| **Infrastructure metrics** | Full disk, saturation, high queue age | Early risk detection | Does not prove users are failing yet |
| **Logs** | Schema mismatch or exception spike | Rich technical context | May reflect internal retries; lag or multiple lines per op |
| **Traces** | Dependency timeouts, failing spans | Exposes execution paths and mechanisms | Sampling, split async traces, cannot measure total scale |
| **Synthetic E2E** | Login/checkout failing in region A | Proactive outside-in checks | Test fixture/token/probe bugs; narrow coverage |
| **RUM / client** | Crashes, JS errors, v5.4 login loop | Close to real user experience | Missing telemetry when clients fail to load |
| **Domain / reconciliation** | Accepted payments past deadline | Reflects real business outcomes | Requires cutoffs and sync-delay awareness |
| **Customer support** | Tickets: "paid, no order" | Catches issues invisible to metrics | Lag, duplicate tickets, user-estimated timestamps |
| **Partners** | Failing callbacks, batch settlement mismatches | Observes across service boundaries | Different clocks/state rules; notices may arrive late |
| **Operations staff / manual check** | Spotting blank dashboards, failing manual test | Flexible blind-spot coverage | Preserve repro steps and objective timestamps |

### 4.1. "Initial Source" Is Not "Root Cause"

A customer ticket can be the **first detection source** for an incident whose root cause later turns out to be a schema deploy bug. Likewise, `DatabaseConnectionsHigh` may be the initial alert while the true failure lies in networking rather than the database itself.

Records must separate:

- `initial_source_type`: category of first awareness source.
- `initial_source_reference`: pointer to original record.
- `initial_symptom`: reported symptom without speculation.
- `root_cause_hypothesis`: technical hypothesis, subject to revision.
- `root_cause_confirmed`: filled only after investigation yields sufficient proof.

Even when the first source turns out misleading yet triggers investigation of a real incident, preserve it as the **historical record of how the org detected the incident**, noting its limits or accuracy.

### 4.2. Support or Partners Can Be the First Source

Never privilege "automated alerts" over human reports by default. Bugs hitting a single tenant or small client version often surface via customers before monitoring accumulates enough samples to alert. Operationally:

1. Record **when support received the ticket** (server timestamp).
2. Record **when the user says the error happened** as a separate observation with confidence metadata.
3. Log **symptoms and affected cohorts** without turning user narratives into root-cause conclusions.
4. Escalate by risk instead of waiting for a second metric alert if correctness, data loss, or authorization risks are high.
5. When automated alerts arrive later, add them to the evidence table and confirm whether they share the incident or represent a second outage.

### 4.3. When Multiple Sources Arrive Close Together

Suppose synthetics fail at 10:04:30, an alert hits the pager at 10:05:10, and a support ticket arrives at 10:05:25:

- `initial_detection_source = "synthetic"` **if** the synthetic pushed actionable notice into coordination channels at 10:04:30.
- `first_alert_received_at = 10:05:10` if the pager was the first truly actionable trigger.
- `first_support_report_received_at = 10:05:25` serves as corroborating evidence.

Attribution depends on the **actual awareness channel**, not an unmonitored backend timestamp nobody saw. Keep all helpful sources and per-type first timestamps rather than overwriting history with newer arrivals.

## 5. Provenance and Verifiability of Evidence

A source record must answer: **who or which system stated what, at what time, when did we receive it, and where is the raw original stored?**

### 5.1. Minimum Fields for an Observation

| Field | Meaning | Example |
| --- | --- | --- |
| `observation_id` | Unique observation ID in incident log | `OBS-0042` |
| `incident_id` | Linked incident; may be null at intake | `INC-2026-018` |
| `source_type` | Alert, RUM, synthetic, support, partner, domain, etc. | `support_ticket` |
| `source_system` | Originating system | `helpdesk` |
| `source_record_id` | Original record ID for dedup | `TICKET-1048` |
| `occurred_at` | When source claims event occurred | `2026-12-01T02:06:00Z` |
| `observed_at` | When source actually observed it | `2026-12-01T02:07:00Z` |
| `received_at` | When intake logged it by server clock | `2026-12-01T02:10:16Z` |
| `time_source` | Originating clock / timezone | `customer_local_time_UTC+07` |
| `time_confidence` | Certainty or error margin | `approximate ±5m` |
| `symptom` | Symptom without root-cause guessing | "Checkout pending past 2 minutes" |
| `scope` | Service, environment, region, provider, app version | `checkout / prod / provider-b` |
| `evidence_ref` | Permissioned link to source | `ticket://TICKET-1048` |
| `recorded_by` | Recorder system/person and role | `support-oncall` |
| `recorded_at` | When observation entered incident timeline | `2026-12-01T02:11:00Z` |

Not every tool captures every field at intake. At minimum, record **source, symptom, receipt timestamp, preliminary scope, and verification owner**.

### 5.2. Illustrative JSON Example

```json
{
  "observation_id": "OBS-0042",
  "incident_id": "INC-2026-018",
  "source_type": "support_ticket",
  "source_system": "helpdesk",
  "source_record_id": "TICKET-1048",
  "occurred_at": "2026-12-01T02:06:00Z",
  "observed_at": null,
  "received_at": "2026-12-01T02:10:16Z",
  "time_provenance": "customer_reported_local_time",
  "time_confidence": "approximate_5_minutes",
  "symptom": "Checkout remains pending past 2 minutes",
  "scope": {
    "service": "checkout",
    "environment": "production",
    "region": "region-a",
    "provider": "provider-b"
  },
  "evidence_ref": "ticket://TICKET-1048",
  "triage_status": "needs_verification",
  "recorded_by": "support-oncall",
  "recorded_at": "2026-12-01T02:11:00Z"
}
```

This structure is **educational**, not a mandatory schema. In live records, omit card numbers, tokens, emails, raw transaction payloads, and sensitive data from public description fields. Evidence links must enforce proper access controls.

### 5.3. Separate Source Confidence from Severity

A user claiming "I was charged twice" does not yet prove two settled charges; however, it poses a **severe risk needing urgent checks**. Record:

- **Observed:** user reports seeing two entries in banking app.
- **Hypothesis:** checkout retries lack idempotency.
- **Unknown:** whether one entry is a temporary hold or two settled charges.
- **Next verification:** reconcile payment intent/charge with provider via business key.

Never use an `unverified` tag to automatically ignore a signal carrying high potential harm.

## 6. Normalizing Time, Timezones, and Error Margins

### 6.1. Use UTC as the Shared Exchange Standard

Every machine timestamp should use **ISO 8601 with offset** or normalized UTC:

```text
2026-12-01T09:13:00+07:00  # local time UTC+07
2026-12-01T02:13:00Z       # identical instant in UTC
```

UIs can render local timezones for distributed responders while storing canonical UTC/offset values. Never store bare strings like "09:13" lacking dates, timezones, and provenance. Avoid assuming countries keep fixed offsets year-round due to daylight saving rules.

### 6.2. Separate Event Time from Intake Time

A log timestamped `02:00Z` reaches the backend at `02:08Z` due to a backed-up queue. If on-call first sees it at 02:08, you cannot claim the team "detected it at 02:00" just because the log carries an older timestamp.

Keep all four distinct:

- `occurred_at`: event occurred at source clock.
- `received_at`: trusted receiver ingested it.
- `detected_at`: actionable signal entered awareness per policy.
- `recorded_at`: observation logged in incident record.

Use collection lag to diagnose **detection pipeline slowness**, never to falsify timestamps.

### 6.3. Clock Skew and Uncertainty

Distributed systems encounter:

- Wrong client clocks or local timezones.
- Partner timestamps lacking explicit offsets.
- Unsynchronized NTP or drifting server clocks.
- Batched logs uploaded post-hoc.
- Sampled traces and async spans lacking context.
- User recollections of "when it started" being approximate.

When impact is known only to have started **between 09:00 and 09:05**, record an **estimated interval** or `earliest_possible_at / latest_possible_at` instead of fabricating second-level precision. Include `confidence` and basis.

Example:

```yaml
impact_start_estimate:
  earliest: "2026-12-01T02:00:00Z"
  latest: "2026-12-01T02:05:00Z"
  confidence: moderate
  basis: "02:00 synthetic passed; RUM started reporting errors at 02:05"
```

An estimated interval does not mean every instant inside it was broken; it captures **the limits of available evidence**.

### 6.4. Measuring Durations with Trustworthy Clocks

When subtracting timestamps across **two different machines**, check clock synchronization or account for drift margins. For elapsed durations **within one process**, use monotonic clocks where supported; avoid wall clocks shifted by NTP adjustments for strict timeouts.

In multi-system incident timelines, designate one reliable intake clock as the reference timeline while preserving source timestamps for debugging; never silently overwrite source clocks without audit history.

## 7. Incident Intake Form: Capture Minimal Yet Actionable Facts

Early minutes are hectic; bloated forms slow response. Minimal intake should take a few lines and allow enrichment later.

### 7.1. Minimal Intake Template

```text
Incident candidate: [ID or un-declared status]
Detected at (UTC/offset): [when team/system received signal]
Initial source: [source type + permissioned ID/link]
Observed symptom: [what users cannot do; do not assert root cause]
Affected scope: [service / environment / region / cohort; confidence]
Evidence: [SLI, sample size, probe, ticket, partner event]
Impact start: [known / estimated interval / unknown]
Risk: [data loss, correctness, security, financial, availability...]
Owner: [on-call or triage team]
Next action/check: [verification step + due time]
Incident declaration/severity: [pending or decision maker + timestamp]
```

This form **does not replace** the full post-declaration incident ticket. It ensures shift handoffs or cross-team escalations never have to re-ask "when was it first seen, who reported it, and what was checked?"

### 7.2. What to Record Immediately vs. Enrich Later

**Immediately at intake:**

- **Receiver** timestamp (automated if possible), source ID, symptom, preliminary scope.
- Available evidence and freshness: sample count, region, version, synthetic vantage.
- Recipient, owner, next verification step, escalation triggers.

**As time and evidence accumulate:**

- Verified or estimated impact start time.
- Full affected user/transaction scope and formal severity.
- Root cause, mitigation, recovery, residual impact.
- Lessons learned and action items.

Avoid forcing responders to fill **root cause** or **exact start time** while blind; that pressures people into writing guesses as facts.

## 8. Timelines Must Preserve History Instead of Overwriting with Later Findings

### 8.1. Three Information Layers

1. **Raw events:** alerts, tickets, logs, webhooks, decisions, transactions, deploys captured from sources.
2. **Incident timeline:** normalized sequence linked to raw events and coordinator notes.
3. **Reconstructed timeline:** post-reconciliation/postmortem view adding earlier impact bounds or revising hypotheses.

Never erase the fact that on-call **first received the signal at 09:13** simply because postmortem digging found an earlier log at 09:02.

### 8.2. Append-Only Logging Model

```text
09:13Z OBSERVED:
  Pager received CheckoutCompletionDegraded (alert ID A-210).
  detected_at per policy = 09:13Z.
  impact_started_at undetermined.

09:17Z ACKNOWLEDGED:
  On-call took ownership, checking provider B.

09:21Z DECLARED:
  Incident Commander opened INC-018, preliminary severity assigned.

10:10Z RECOVERY_VERIFIED:
  No new overdue checkouts per SLI and representative synthetics.

10:35Z RESIDUAL_CLEARED:
  Pending transactions reconciled.

11:20Z RECONSTRUCTED:
  Domain outcomes estimate impact_started_at around 09:03Z.
  Evidence: reconciliation batch X and permissioned trace.
  Preserve detected_at = 09:13Z unchanged.
```

If an entry is wrong, append a **correction** referencing the old entry, reason, editor, and proof. Tools allowing inline edits should retain **audit logs/version history** exposing original entries.

### 8.3. Handling Late-Arriving Sources

Suppose a partner sends a webhook at 09:40 stating errors began at 09:01. On-call already received an SLI alert at 09:13.

- `partner_event_occurred_at = 09:01` per partner claim.
- `partner_report_received_at = 09:40` per intake server.
- `detected_at = 09:13` remains unchanged if that was the first actionable signal.
- `impact_started_at` may be updated after verification—never blindly set to 09:01 solely on partner claim.
- `initial_source` stays SLI alert, while the partner report joins **scope-reconstruction evidence**.

The "earliest timestamp inside a payload" is not when your organization knew.

## 9. Deduplicating Reports Without Losing the First Detection Source

One incident can produce 50 tickets, 12 alerts, 3 partner notices, and 20 synthetic failures. Logging each as a separate incident fragments history; collapsing everything into one "Alert storm" entry erases the first source and confidence details.

### 9.1. Two Distinct Key Types

- **`source_event_key`:** identifies an exact source record, e.g., `helpdesk:TICKET-1048` or `alertmanager:fingerprint+startsAt` to prevent duplicate ingestion.
- **`incident_correlation_key`:** links observations sharing a journey, timeframe, failure domain, and evidenced symptom; often needs human review.

An email forwarded three times by support may carry three message IDs yet remain **one original report**; preserve pointers to the original. Two independent tickets from different users reporting the same bug should never be deleted as "useless duplicates"—they strengthen scope evidence.

### 9.2. Example Event Processing Flow

```mermaid
flowchart TD
    A[Alert / Ticket / Partner Webhook / Synthetic] --> B[Receiver Stamps received_at]
    B --> C[Normalize Timestamps, Source ID, Scope]
    C --> D{Same Source Event Already Seen?}
    D -- Yes --> E[Link Duplicate, Skip Creating New Observation]
    D -- No --> F[Create Observation, Preserve Original]
    F --> G{Matching Incident Candidate?}
    G -- Yes --> H[Link with Evidence, Keep Source Timestamps]
    G -- No --> I[Create Candidate or Escalate by Risk]
    H --> J[Evaluate Earliest Actionable Detection]
    I --> J
    J --> K[Triage Owner / IC / Timeline]
```

Correlating solely by time window merges unrelated failures: at 09:10, a `region-a` network fault and an independent `region-b` correctness bug can coincide. Preserve the ability to split incidents, keeping all observations and link-edit reasons.

### 9.3. Merging Two Incidents into One

When two teams open separate incidents that later prove to share one impact:

1. Preserve both original incident IDs and each team's awareness timestamp.
2. Designate one primary coordination incident per process without deleting history.
3. For merged `detected_at`, use the **earliest actionable timestamp proven to belong to the same impact** per policy.
4. Log the merge, decision maker, and rationale.
5. Never treat a vague "resource warning" from hours earlier as detection of the outage if it lacked actionable linkage or coordination intake at the time.

Conversely, when splitting one incident into two, reallocate sources and impacts accurately rather than attributing both detections to the initial alert.

## 10. Automating Timestamps from Alerts and Helpdesk Intake

### 10.1. Receivers Should Stamp Independently

When receiving webhooks or events, intake receivers can store:

```json
{
  "event_id": "alert-210",
  "source": "alertmanager",
  "source_fingerprint": "checkout-region-a-completion",
  "source_started_at": "2026-12-01T02:12:00Z",
  "transport_received_at": "2026-12-01T02:13:04Z",
  "intake_recorded_at": "2026-12-01T02:13:05Z",
  "owner_route": "payments-oncall",
  "delivery_status": "accepted",
  "alert_state": "firing",
  "labels": {
    "service": "checkout",
    "region": "region-a",
    "severity": "critical"
  },
  "evidence_ref": "alert://alert-210"
}
```

`source_started_at` is when the alert source reports firing began, **not** service `impact_started_at`. `transport_received_at`, stamped near the coordination boundary, measures delivery lag. `delivery_status="accepted"` proves intake receipt only; **it does not prove on-call read or acknowledged it**.

### 10.2. Breaking Down Alerting Pipeline Delays

```mermaid
sequenceDiagram
    participant U as User
    participant S as Service / SLI
    participant R as Rule Evaluator
    participant A as Alert Router
    participant P as Paging Provider
    participant O as On-Call
    participant IC as Incident Commander
    U->>S: Impact begins
    S->>R: Telemetry collected
    R->>A: Alert firing
    A->>P: Notification sent
    P->>O: Page delivered
    O-->>P: ACK
    O->>IC: Report impact and evidence
    IC-->>O: Incident declared
```

Different lag segments require different fixes:

- **Impact → telemetry:** instrumentation, sampling, scrape interval, client coverage.
- **Telemetry → alert firing:** rule thresholds, windows, `for`, evaluation interval.
- **Alert firing → notification received:** `group_wait`, routes, silences/inhibitions, network, paging provider.
- **Notified → ACK:** on-call schedules, page delivery, process, human response.
- **ACK → incident declared:** evidence clarity, ownership, coordination channels.

Never use a single "20 minutes to detect" metric to blame individuals when most of that time was lost inside telemetry or notification delivery.

### 10.3. Silenced or Undelivered Alerts

Suppose a rule fires at 09:10 yet stays unintentionally silenced until 09:40. If on-call first gets a support ticket at 09:22, under an **actionable detection** policy, the initial source is **support**, not the silenced alert. Still retain the rule firing event to analyze blind spots and improve alerting.

To answer accurately, record separately:

- `alert_firing_at` — rule state.
- `notification_attempted_at` — whether delivery was attempted.
- `notification_delivered_at` — receiver/pager receipt.
- `acknowledged_at` — responder confirmation.
- `silence/inhibition_state` — why notification was suppressed.

Separating **alert created** from **organization detected** is essential to measure detection quality honestly.

## 11. Checking Timestamp Reliability Across Sources

| Issue | Effect on Timeline | Handling |
| --- | --- | --- |
| **Wrong client clock** | RUM timestamps earlier/later than reality | Keep client timestamp + server receipt time; flag confidence |
| **Partner local time without offset** | Cannot compare cleanly with server UTC | Request timezone, log ambiguity; never guess offsets |
| **Slow queue ingestion** | Logs/events reach incident minutes late | Store `occurred_at` and `received_at` separately; track lag |
| **NTP / clock skew** | ACK appears "earlier" than firing event | Check clock sync, timestamp source, and drift bounds |
| **Slow dashboard refresh** | Responder assumes alert started when page loaded | Use backend event timestamps, never browser-open time |
| **Alert grouping** | First notification bundles alerts with varied `startsAt` | Keep per-alert `startsAt` alongside group notification time |
| **RUM sampling** | First observed event lags true impact | Treat as lower-confidence bound; add alternate sources |
| **Ticket from forwarded email** | Ticket creation time differs from user send time | Keep original email date and helpdesk receipt; check provenance |
| **Late batch reconciliation** | Impact start reconstructed post-recovery | Audit-update impact estimate; never backdate `detected_at` |
| **Dateless free-text time** | Today's 09:00 collides with yesterday's | Require date, timezone, and source before comparing |

### 11.1. A Pair of Seemingly Conflicting Pieces of Evidence

Synthetics fail at `2026-12-01T02:08:30Z`, while support reports "since about 09:00 Vietnam time"—roughly `02:00Z` if on the same day at UTC+07. These **do not necessarily conflict**: real users may hit issues before periodic probes, or user recollection may be rough.

Never pick the earliest number and mark it "certain." Record:

```text
First precise synthetic failure: 02:08:30Z (source log)
First customer-reported symptom: about 02:00Z ± 10m
First on-call actionable detection: 02:09:10Z (pager receiver)
Impact start: estimated 01:50Z–02:08:30Z, needs verification
```

This range illustrates phrasing only; actual bounds come from **last-known-good**, first-known-bad, and source coverage—not arbitrary guessing.

## 12. Calculating Detection Latency, MTTD, and MTTA

### 12.1. Three Key Delays

Using reconciled UTC timestamps:

\[
\text{Detection latency} = t_{\mathrm{detected}} - t_{\mathrm{impact\ start}}
\]

\[
\text{Acknowledgment latency} =
t_{\mathrm{acknowledged}} - t_{\mathrm{notification\ delivered}}
\]

\[
\text{Time to declare} =
t_{\mathrm{incident\ declared}} - t_{\mathrm{detected}}
\]

These are **illustrative definitions**; organizations may measure MTTA from alert firing or incident creation instead of notification delivery. Dashboards must state exact start/end definitions. Never mix definitions when comparing teams or periods.

Example:

- Impact begins at 09:03.
- Intake receives actionable alert at 09:13.
- Page delivered at 09:14.
- On-call ACKs at 09:17.
- Incident declared at 09:21.

Then **detection latency = 10 minutes**, **acknowledgment latency = 3 minutes** from pager delivery, and **time to declare = 8 minutes** from detection.

### 12.2. When Impact Start Is Uncertain

Suppose impact start is bounded between **09:00 and 09:05**, and `detected_at` is **09:13**. Detection latency lies in:

\[
8\text{ minutes} \leq \text{Detection latency} \leq 13\text{ minutes}
\]

Report the range **8–13 minutes** with confidence and source. Do not round into "10.5 minutes exact" without evidence favoring the midpoint. If impact start cannot be determined at all, record latency as **unknown**, never 0.

### 12.3. MTTD and MTTA Are Statistics Across Incident Sets

Over \(n\) incidents with consistent data:

\[
\mathrm{MTTD}=
\frac{1}{n}\sum_{i=1}^{n}
\bigl(t_{\mathrm{detected},i} - t_{\mathrm{impact\ start},i}\bigr)
\]

Likewise, MTTA averages acknowledgment latencies under a **shared convention**. State eligible incident counts, separate unknown-start incidents, and document missing-data handling.

**Never quietly drop** slow-to-detect incidents just because their timestamps look messy—that artificially flatters metrics. Report the percentage of incidents missing timestamps, median/p90 latencies, and breakdowns by detection source, journey, and severity to expose blind spots.

### 12.4. Low MTTD Alone Does Not Prove a Healthy System

- An early CPU alert does not equal awareness of a **user incident** without actionable linkage.
- An incident detected swiftly yet unacknowledged at paging still drags out.
- Hard-to-pinpoint impact starts can skew MTTD estimates.
- Flaky false pages yield near-zero "detection latency" in alert stats while burning out on-call.
- Quiet failures hitting small customer cohorts go uncounted if only auto-detected incidents are tracked.

Pair MTTD with **detection coverage/recall, actionable page rate, time to first useful action, MTTA, business outcomes, and impact severity**.

## 13. From Initial Record to Incident Command Decisions

Once a credible signal arrives, classify by **impact and risk**, not source type.

### 13.1. Short Triage Matrix

| Recorded Observation | Required Action | What Not to Wait For |
| --- | --- | --- |
| Checkout SLI drops sharply, sufficient samples | Size failed transactions and deadlines, page on-call | Root cause before verifying impact |
| Customer reports duplicate charge | Escalate financial risk, reconcile safely | "Wait for 100 tickets" before checking |
| Synthetic login fails in one region | Test second vantage, cross-check RUM/support, bound scope | Concluding total outage from one probe |
| Partner reports missing data batch | Log source time, cutoff, partner proof; reconcile source–target | Assuming partner clock equals UTC |
| Dashboard empty while support tickets rise | Flag monitoring degraded/unknown, use independent checks | Declaring healthy because error rate is empty |
| High CPU while SLI meets target | Track saturation/capacity risk and route appropriately | Calling user-facing incident without proof |

### 13.2. Handing Off to the Incident Commander

A 60–90 second handoff covers:

1. **When the org learned:** `detected_at` and initial source.
2. **Known facts:** symptom, journey, cohort, sample counts or verified reports.
3. **When impact started:** confirmed/estimated/unknown, source and error margin.
4. **Risks to contain:** correctness, data loss, payments, privacy, availability, spread.
5. **Unknowns:** root cause, full scale, exact start, missing telemetry.
6. **Actions taken:** ACK, checks run, recent changes, mitigations.
7. **Proposal:** policy-based severity, owners, next checks, update cadence.

**Note:** the initial detection source never dictates severity on its own. A customer ticket can report a critical flaw; a 5xx alert may just be a staging test.

### 13.3. Decision Authority and Recording Ownership

Separate roles clearly:

- **Detector/source:** generates or emits signals.
- **Intake/on-call:** receives, logs, verifies quickly, routes.
- **Incident Commander:** decides coordination, severity, assignments, update cadence.
- **Investigation lead:** tests hypotheses and logs evidence.
- **Communications lead:** communicates verified facts.
- **Recorder/scribe:** maintains timeline and decisions while responders work.

One person can cover multiple roles on small teams, yet **responsibility for recording detection time and key decisions** must never go unowned.

## 14. Detection and Update Message Templates with Clear Confidence

### 14.1. First Internal Message

```text
Incident candidate: Checkout confirmation delayed
Detected at: 2026-12-01T02:13:04Z
Initial source: SLI completion alert, alert ID A-210
Observed: 180/12,000 valid checkouts overdue in 1 hour
Affected: provider B / region-a (verifying scope)
Impact started: unknown; earliest observed failed completion 02:06Z
Acknowledged: 02:17Z by payments on-call
Root cause: undetermined
Next check: domain outcomes, provider B synthetics, and callback logs
Decision owner: Incident Commander / pending declaration
Next update: [time with timezone]
```

Numbers and timestamps in templates are illustrative; if `180/12,000` spans **one hour**, never cite "earliest failed event 02:06" as proof impact began only at 02:06 while ignoring the rest of the window.

### 14.2. External Message

Users do not need every internal timestamp, yet need to know **which feature is affected, roughly since when per evidence, confidence, safe workarounds, and next update**.

```text
We are investigating an issue where some payment transactions
are not receiving timely order confirmations. Early reports
are concentrated on one payment method; full scope remains under
verification.

Operations is checking transaction statuses and coordinating with
our partner. Please avoid manually retrying pending payments before
checking transaction status per support guidance.

Next update: [timestamp, timezone].
```

Never include customer-identifying `source_record_id` values, PII logs, or sensitive infrastructure details in public notices. Never state impact start times or root causes as facts while still hypotheses.

## 15. Case Study: Support Reports Early, Monitoring Alerts Later

### 15.1. Hypothetical Context

A retail platform uses a checkout API, payment partner B, and a callback consumer. Alerts watch API HTTP 5xx; domain completion SLIs lack per-provider slicing. A config edit stalls some B transactions in pending. Support receives the first report before new SLO alerts fire.

**All timestamps and figures below are hypothetical examples.**

| UTC Time | Event and Source | Safe to Record Immediately | Still Uncertain |
| --- | --- | --- | --- |
| **02:01** | Callback mapping changed | Change marker logged | Does not prove change caused failure |
| **02:03** | First transaction later verified overdue | Added to `impact_started_at` post-review | Nobody knew at 02:03 |
| **02:06** | Customer A sees pending order, saved on device | `signal_occurred_at` if client clock trusted | Client clock may drift |
| **02:09** | Customer submits support request | `report_submitted_at` per client/email | Helpdesk receipt not yet confirmed |
| **02:10** | Helpdesk receives ticket `T-1048` | `signal_received_at` from intake server | Full scale unknown |
| **02:12** | Support triage takes ownership and flags payment risk | `detected_at` per policy if first actionable signal | Root cause and severity |
| **02:14** | Provider B synthetic fails from outside | Additional technical proof | Could synthetic fixture be broken? |
| **02:17** | Per-provider domain completion SLI shows rising overdue rate | Quantifies ongoing impact | Exact start time |
| **02:19** | IC declares incident, assigns payments/support | `incident_declared_at` | Root cause not yet publishable |
| **02:28** | Traces and callback logs support misconfiguration hypothesis | Narrows cause, suggests mitigation | Whether all pending ops are tracked |
| **02:33** | Controlled configuration restore | `mitigation_started/completed` per audit | Unclear if user errors already stopped |
| **02:45** | Synthetics and cohort SLI confirm new failures stopped | `impact_ended_at` per verification window | Stuck transactions may remain |
| **03:05** | Reconciliation finishes processing pending transactions | `residual_cleared_at` | Check support for leftover single cases |
| **04:00** | Post-incident review finds overdue tx from 02:03 | Add `impact_started_at=02:03` with evidence | Keep `detected_at=02:12` intact |

### 15.2. Picking the Initial Detection Source

Here, **helpdesk/support triage** is the first actionable detection source per policy: at **02:12**, support recognized a severe symptom and picked up investigation. The ticket entered helpdesk at **02:10**, yet separate "sitting in inbox" from "active operations awareness" per your definition. Synthetic 02:14 and domain SLI 02:17 serve as **corroborating sources**, never overwriting the initial source.

If organizational policy defines detection **when helpdesk auto-routes urgent tickets into the incident queue**, detection would be **02:10** instead of 02:12. What matters is a **consistent, auditable rule**, not cherry-picking prettier timestamps afterward.

### 15.3. Detection Figures

With `detected_at=02:12` and post-review impact start `02:03`:

\[
\mathrm{Detection\ latency}=9\text{ minutes}
\]

If primary on-call received the page at `02:16` and ACKed at `02:18`, acknowledgment latency from notification delivery is **2 minutes**, while lag from support detection to primary on-call ACK is **6 minutes**. Both intervals mean different things; never lump them under "MTTA" without stating the definition.

### 15.4. Post-Incident Observations

- **What went well:** support routed through the right channel with clear symptoms; IC got early times and evidence.
- **Blind spots:** HTTP 5xx missed post-202 outcomes; domain SLI lacked per-provider alerts or alerted too late.
- **Improvements:** instrument completion SLIs per payment method, link helpdesk→incident workflows, auto-stamp receipt at intake, expand E2E synthetics.
- **Drills:** support receives reports ahead of metrics; on-call records support as initial source, verifies independently, and preserves `detected_at` after reconstructing start times.
- **Blameless postmortem:** inspect measurement gaps and coordination rather than blaming support staff because users saw failures before infrastructure turned red.

## 16. Counter-Case Study: Alert Fired Early Yet Never Reached On-Call

### 16.1. Hypothetical Scenario

At 11:00 UTC, an SLO rule fires for a login service in `region-c`. An accidental Alertmanager silence matches the rule, suppressing pages. At 11:08, support receives a login-loop ticket and escalates to on-call; on-call ACKs at 11:10. At 11:20, investigators find the silence blocked notifications.

Do not record `detected_at=11:00` **if** organizational policy defines detection as when operations channels receive an actionable signal. Instead:

| Field | Timestamp | Source |
| --- | --- | --- |
| `alert_firing_at` | 11:00 | Rule evaluation |
| `notification_delivered_at` | **None** | Alert silenced |
| `support_received_at` | 11:08 | Helpdesk |
| `detected_at` | 11:08 or 11:10 per intake policy | Support system / on-call |
| `acknowledged_at` | 11:10 | On-call |
| `silence_discovered_at` | 11:20 | Alertmanager inspection |

The lesson: **delays happen not only in metrics/rules** but also in notification delivery. Conflating firing time with detection time hides broken paging pipelines from post-incident analysis.

### 16.2. Systemic Actions

1. Log firing, silence, routing, and notification timestamps distinctly on the incident timeline.
2. Audit why the silence was overly broad or un-expired—creator, purpose, matchers, expiry—without blaming individuals.
3. Add a watchdog canary testing the full alert → independent receiver path where appropriate.
4. Enforce scope/expiry guardrails on silences and runbooks for support-first incidents.
5. Drill scenarios where a real technical alert fires **yet fails to reach humans**.

## 17. Security and Governance of Evidence Data

Initial records often touch sensitive data: transaction IDs, emails, phone numbers, tokens, IP addresses, device details, or support transcripts.

### 17.1. Separate Two Information Tiers

**Incident coordination tier (broad yet controlled):**

- Incident ID, source type, timestamps, aggregated symptoms.
- Service/region/cohort, impact scope, links to evidence.
- Owners, severity, decisions, update times.

**Detailed evidence tier (strictly permissioned):**

- Records holding operation/customer IDs, payloads, detailed traces/logs.
- Reconciliation datasets, partner contracts, audit histories.
- Access-control, data-leak, or payment investigations.

Never put tokens, card numbers, or PII into shared alert annotations, chat channel names, metric labels, or public status pages. All evidence links must honor organizational access controls, retention, and data-protection rules.

### 17.2. Preserving Provenance

- Store source links/IDs and receipt timestamps from trusted systems.
- When quoting log snippets, link the original record rather than pasting screenshots lacking timestamps and selectors.
- Record who edited/reclassified an observation, when, and why.
- When merging or splitting incidents, preserve links to original records.
- For legal/security forensics, follow specialized preservation chains without copying sensitive data into unapproved tools.

### 17.3. An Untrusted Source Can Still Be Useful

An unverified social media report is a cue to **check more closely**, not proof of root cause. A partner notice highly accurate about their own platform may still omit how it impacts yours.

Judge **relevance and independence for the question under test** instead of labeling sources "always trusted" or "worthless."

## 18. Hands-On Exercise: Reconstructing Detection Across Four Asynchronous Sources

### 18.1. Hypothetical Input Data

An SSO service serves web and mobile logins. After rolling out app v5.4, some mobile users hit a redirect loop. Timestamps below are UTC and **hypothetical**:

| ID | Source | Source-Reported Time | System Receipt Time | Content |
| --- | --- | --- | --- | --- |
| A | Mobile v5.4 RUM | 07:02 | 07:07 | 30% of cohort sessions incomplete |
| B | Web desktop synthetic | 07:04 | 07:04 | Pass; does not test mobile |
| C | Support ticket T-31 | User says "around 14:00 Vietnam time" | 07:05 | Login loop on Android v5.4 |
| D | Global login SLI alert | Rule fires 07:10 | Pager 07:11 | Success drops to 99.4% |
| E | SSO partner | Callbacks failed 07:01–07:08 | 07:18 | Redirect URI rejected on new client |
| F | On-call ACK | — | 07:13 | Acknowledged page D |
| G | IC declaration | — | 07:16 | Declared login incident |
| H | Support escalates ticket C to on-call | — | 07:06 | Includes symptom and owner |

Assume organizational policy defines `detected_at` as **when the first actionable signal enters the on-call channel and reaches an accountable responder**, including urgent support escalations. Ticket C was flagged by support and routed to the on-call channel at 07:06; RUM A entered the backend at 07:07 only on a dashboard without alerting on-call.

**Tasks:**

1. Pick `detected_at` and the initial source per policy; explain why RUM's 07:02 timestamp is not used.
2. Distinguish `reported`, `received`, `acknowledged`, and `declared` timestamps.
3. Draft a factual symptom summary alongside three unverified unknowns.
4. Explain why passing web synthetics do not refute mobile symptoms.
5. Describe how to log the late partner report and whether it changes `detected_at`.
6. If impact start is verified inside **07:00–07:03**, compute the detection latency range.
7. Write a sample handoff to the IC covering initial source, confidence, owner, and next checks.
8. Propose two detection improvements and one drill scenario.

### 18.2. Suggested Answers

**Question 1:** `detected_at=07:06`, initial source **support ticket T-31** because at 07:06 it actually entered the on-call path. RUM event 07:02 is **client observation time**, ingested by backend only at 07:07 without sending an actionable on-call signal before 07:06.

**Question 2:** User reported "around 14:00 Vietnam time" (~07:00 UTC **assuming** same day and UTC+07, an estimate). Ticket hit helpdesk at 07:05, escalated to on-call at 07:06, page D delivered at 07:11, on-call ACKed at 07:13, IC declared at 07:16. Never collapse these into one timestamp.

**Question 3:** Confirmed: Android/mobile v5.4 experiences login loops; cohort RUM incomplete rate climbed and support received matching reports. Unknown: total affected users, exact impact start, whether root cause sits in app redirects or partner/config, and impact outside v5.4.

**Question 4:** Desktop synthetics exercise a different journey; passing web tests prove nothing about mobile SSO redirects. Add mobile synthetics, test on v5.4 devices, and verify final working sessions.

**Question 5:** Partner reported at 07:18 regarding failures during 07:01–07:08: log `partner_event_time_range` and `partner_received_at=07:18` with links. This helps reconstruct impact start and mechanism, **never backdating `detected_at`**.

**Question 6:** With detected 07:06 and impact start in 07:00–07:03, detection latency spans **3–6 minutes**. Without an exact boundary, report the range with sources and confidence instead of picking a tidy midpoint.

**Question 7 — sample handoff:**

```text
Detected: 07:06Z via support ticket T-31 escalated to on-call.
Observed: Login loop on Android app v5.4; cohort RUM shows 30%
incomplete in window. Web synthetics pass on a different flow.
Impact start: roughly 07:00–07:03Z, under verification.
Unknown: absolute scale, root cause, other devices.
Owner: login on-call; IC declared incident at 07:16Z.
Next: mobile synthetic, partner redirect logs, inspect v5.4 rollout.
```

**Question 8:** Add a login completion SLI sliced by `app_version/platform` plus mobile E2E synthetics; route login-loop-tagged helpdesk tickets into on-call channels with canonical timestamps. Drill "RUM lags, support routes ticket early, partner reports late, desktop synthetic stays green" to practice selecting the true detection source.

## 19. Practical Implementation Checklist

- [ ] Organization explicitly defines `detected_at`, `impact_started_at`, `acknowledged_at`, `incident_declared_at`, and recovery timestamps.
- [ ] Alert firing, notification delivery, and ACK timestamps are stored **separately**.
- [ ] Alert/helpdesk/partner receivers stamp `received_at` using trustworthy system clocks.
- [ ] Every exchanged timestamp includes **date, UTC/offset, provenance, and confidence**.
- [ ] `unknown` states or intervals represent unverified impact starts.
- [ ] Initial sources are cleanly classified: SLI, metrics, logs, traces, synthetic, RUM, business event, support, partner, manual.
- [ ] Records capture source IDs, evidence references, symptoms, and preliminary scope.
- [ ] **Observed facts**, root-cause hypotheses, severity/decisions, and unknowns remain separated.
- [ ] Ingestion deduplicates identical source events without erasing useful independent reports.
- [ ] Late-arriving sources enrich timelines with audit trails instead of arbitrarily backdating `detected_at`.
- [ ] Merging/splitting incidents preserves original records, per-stream detection timestamps, and rationale.
- [ ] Support/partner tickets have urgent escalation routes for critical journeys instead of depending solely on metrics.
- [ ] On-call uses concise intake records and structured handoffs for Incident Commanders.
- [ ] When telemetry drops or alerts are silenced, external verification and blind-spot markers apply.
- [ ] MTTD/MTTA dashboards state exact definitions, sample counts, missing data, confidence, and detection sources.
- [ ] Urgent notices separate verified facts from ongoing checks without exposing PII.
- [ ] Incident closure verifies user outcomes, backlogs, correctness, and residual impact.
- [ ] Blameless postmortems review detection pipelines, notification delays, support-first incidents, and runbook updates.
- [ ] Drills cover conflicting timestamps across sources and alerts failing to reach responders.

## 20. Compact Runbook: Recording Detection and Initial Sources

```text
TRIGGER
- SLI/alert, synthetic, RUM, business outcome, or user/partner report
- Risk of data loss, correctness, security, or availability impact
- Monitoring loses signal while another source reports impact

INTAKE
1. Receiver stamps received_at; record source_type + source_record_id.
2. Log symptom, journey, environment, cohort, and evidence ref.
3. Separate occurred_at, observed_at, emitted_at, received_at.
4. Set detected_at per policy on actionable signals;
   never substitute unverified impact_started_at.
5. Assign owner, next check, deadline, and unknowns.

TRIAGE & DECLARE
6. Check freshness, denominators, telemetry health, independent sources.
7. Estimate impact/risk—especially data loss, duplicate charges,
   wrong permissions; escalate per policy even before root cause.
8. On-call ACKs; IC declares incident and severity.
9. Record ACK/declare/mitigation in timeline with source and timestamp.

EVIDENCE MANAGEMENT
10. Keep raw events and linked observations; dedup by source key.
11. For late reports: store occurred_at and received_at separately.
12. When updating impact start: add evidence and audit; never backdate detection.
13. Keep sensitive data in permissioned stores; share safe links only.

RECOVERY
14. Verify user-facing SLIs, synthetics, domain outcomes by cohort.
15. Record impact_ended_at and residual_cleared_at separately.
16. Finalize timeline, initial source, missing bounds, and confidence.
17. Postmortem: detection gaps, notification gaps, ownership, runbooks,
    owned action items with acceptance tests.
```

## 21. Key Takeaways

**Recording detection time means capturing when the organization actually gained actionable awareness—not when the bug first occurred, when an old log turned up later, or when the Incident Commander formally declared an incident.** The initial source is whichever channel brought the symptom into response workflows, whether an SLI alert, synthetic, business data, customer support, or partner. Keep event occurrence, observation, receiver receipt, on-call ACK, and IC declaration timestamps distinct; normalize to UTC/offsets, record error margins, and preserve provenance and edit history. When later investigation reveals earlier evidence, update the **estimated impact start**, never rewriting detection history. Disciplined recording speeds triage, grounds communications, keeps MTTD/MTTA honest, verifies recovery accurately, and strengthens Incident Command through blameless postmortems.
