# Time synchronization — Specifying time synchronization requirements for monitoring and detection

## 1. Why is time synchronization a security requirement?

A system may record plenty of logs yet still fail to detect attacks if machines record timestamps differently. Time synchronization establishes a reference frame to reconcile logins, privilege changes, data accesses, and incident responses. In security requirements design, the goal is turning timing risks into measurable conditions and concrete test criteria.

Within module `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS`, requirements do not stop at "machines must sync NTP." Specify which components must sync, which sources are trusted, how much skew is acceptable, how loss of sync is detected, and behavior when a component's time cannot be trusted.

For example, an attack proceeds in real sequence:

1. Attacker logs into an employee account.
2. That account receives additional privileges.
3. Large numbers of records are exported externally.

If the privilege-granting host runs four minutes ahead of the data-export host, investigation screens may show records exported before privileges were granted. A rule correlating events within a two-minute window may miss the chain entirely.

After this lesson, learners should be able to:

- Link clock-skew risks to authentication, logging, detection, and recovery requirements.
- Distinguish event time, ingestion time, and duration-measuring clocks.
- Write requirements specifying scope, thresholds, measurement freshness, owners, and acceptance evidence.
- Construct tests for clock skew, lost time sources, clock adjustments, and recovery.

Numeric values in this lesson are assumptions for an illustrative system, not mandatory thresholds for every product or standard.

## 2. Concepts to align on

### 2.1. Wall clock and monotonic clock

**Wall clock** expresses calendar time, such as `2026-11-27T08:15:30.250Z`. This value can shift during sync, admin clock adjustments, or virtualization clock adjustments. It suits timestamping events and cross-system correlation.

**Monotonic clock** measures elapsed duration within platform-guaranteed bounds. It usually suits timeouts, processing durations, and backoffs because calendar adjustments do not alter it. Verify behavior across suspend, resume, or reboots per platform; never compare raw monotonic values across two hosts or across reboots.

A requirement might state:

> Audit events must carry UTC timestamps for cross-system reconciliation. Internal duration measurements must use a platform-appropriate time source that is neither stretched nor shortened beyond design by calendar clock adjustments.

### 2.2. Offset, drift, and uncertainty

In this lesson, **offset** is the difference between a machine's clock and reference time at the same instant:

```text
offset = machine_time - reference_time
```

Positive offset means the machine runs ahead; negative offset means behind. If the machine displays `08:15:33` when reference is `08:15:30`, offset is `+3 seconds`.

**Drift** describes how a clock diverges further over time. A freshly synced machine gradually drifts once its reference disappears. If drift rate is estimated at 40 parts per million and assumed steady, after two hours additional skew reaches approximately:

```text
40 × 10^-6 × 7,200 seconds = 0.288 seconds
```

This is an illustrative estimate, not a hardware guarantee. Reboots, environmental shifts, or clock steps can invalidate the model.

Offset measurements carry **uncertainty** from network latency, path asymmetry, and reference quality. A conservative acceptance condition may be:

```text
|estimated_offset| + uncertainty_bound ≤ skew_budget
```

Use this condition only when the measurement method provides a meaningfully defined error bound. Statistical dispersion alone does not automatically become a guaranteed error bound. If tools supply only estimates, requirements must record confidence levels and evidence limits.

### 2.3. Resolution differs from accuracy

| Concept | Question | Example |
|---|---|---|
| Resolution | To what precision is the timestamp represented? | Has three fractional-second digits |
| Accuracy | How close is the timestamp to reference time? | Within a 1-second skew budget |
| Format and timezone | Do both sides interpret the same instant? | UTC string ending in `Z` |

Millisecond-formatted timestamps can still be off by minutes. The `Z` suffix shows UTC representation, not that the machine is synchronized.

Storing UTC avoids timezone confusion in pipelines. UIs can convert to local time while clearly labeling time zones and retaining raw values for reconciliation. Format normalization cannot fix a wrong clock.

## 3. From threat model to requirements

Assets to protect include timeline accuracy, validity of time-based controls, attack detection capability, and reliability of incident evidence.

| Risk or scenario | Consequence | Specification direction |
|---|---|---|
| App host skewed vs. auth host | Inconsistent credential expiration checks | Skew budgets for expiration-deciding components |
| Log sources skewed relative to each other | Correlation rules miss or mis-join events | Skew thresholds tied to detection windows |
| Unauthorized actor alters clock or source | Manipulated timelines, weakened time controls | Restricted permissions, auditing, and change alerts |
| Reference source wrong or tampered | Multiple hosts sync to one wrong time | Protect sources and sufficiently independent cross-checks |
| Lost connectivity to time source | Skew grows while status stays green | Measurement age limits, sync age limits, and degraded states |
| Reboot, resume, or snapshot restore | Timestamps jump, old data reappears | Time health checks prior to sensitive operations |
| Monitoring pipeline drops metrics | Cannot tell healthy from unobservable | Data TTLs and out-of-pipeline loss checks |

**Hosts agreeing with each other does not prove time is accurate.** If all depend on one faulty source, internal spread remains tiny. Architecture must identify trusted origins and real independence across references; multiple server addresses do not guarantee independent failure domains.

Time sync also does not prove a log is authentic. Write permissions, transport, storage, and tamper detection still need separate requirements.

## 4. Architectural scope and responsibilities

Before selecting thresholds, identify components whose security decisions depend on time:

- Identity services, gateways, and applications checking credential validity periods.
- Application hosts, databases, and queues emitting audit events.
- Log collectors, pipelines, storage, and correlation engines.
- Management hosts, virtualization layers, and workload time-delivery layers.
- Investigation tools, schedulers, and recovery systems relying on timestamps.

A responsibility model can be depicted as:

```text
Approved time source
          |
          v
Platform distribution / synchronization mechanism
          |
          v
Host or workload runtime environment
          |
          +--> Applications log event_time and source ID
          |
          +--> Measure offset, freshness, and source status
                              |
                              v
                    Time health monitoring
                              |
                              v
                    Alerting + handling + recovery
```

This is a logical architecture rather than mandating internal time servers. On managed infrastructure, clarify what providers guarantee vs. what application teams observe independently.

Containers usually inherit time from hosts or platforms. Running an extra daemon inside every container does not automatically yield a more trustworthy independent clock. Confirm actual mechanisms and assign accountability to the right layer.

| Entity | Primary responsibility |
|---|---|
| Platform team | Time sources, sync configuration, host health, and clock-adjustment permissions |
| Application team | Selecting clock types, recording timestamps/correlation IDs, handling degraded states |
| Detection/SOC team | Rules accounting for skew and lateness, quality alerts, timeline investigation |
| Security requirement owner | Approving skew budgets, exceptions, and acceptance criteria |

Requirements need a single acceptance lead even when multiple teams collaborate on implementation.

## 5. Selecting skew budgets by risk

### 5.1. Tying to detection windows

Suppose a rule links privilege escalation with data export within two minutes. If clock skew between the two sources spans minutes, the rule stops working as intended.

If A and B each hold a max error bound of 1 second against the same trusted reference, skew between the two hosts can reach 2 seconds:

```text
skew_bound_between_A_and_B ≤ bound_A + bound_B
```

Never apply a single-host bound as the bound between every pair of hosts. Beyond clock skew, account for log generation, transport, processing, and late-arrival policies. These quantities differ in nature and require separate observation.

### 5.2. Tying to authentication and replay protection

Tolerances on credential expiration checks must derive from skew budgets and business needs. Widening tolerances extends acceptance windows past nominal expirations; it does not fix clock-skew root causes.

Requirements must name who approves tolerances, where they apply, and exact boundary behavior. Never automatically widen tolerances when time sources vanish.

Accurate clocks aid time-based anti-replay controls. Depending on protocols, nonces, unique identifiers, or used-state tracking may still be necessary; time synchronization does not replace them.

### 5.3. Distinguishing operational percentages from safety conditions

"99.9% of samples within 1 second" does not equal "all sensitive components are always within 1 second." If using percentages, specify denominators: measured samples, operational minutes, or workloads.

Missing samples must be reported separately rather than dropped to claim system-wide health. For tightly bounded operations, define execution preconditions and violation behaviors. Periodic checks prove state only at measurement moments, not that clocks stayed unchanged between samples.

## 6. Illustrative verifiable requirement set

### 6.1. Context and healthy-state definitions

Consider an admin portal with logins, privilege changes, and record exports. Correlation rules use two-minute windows. Hosts running authentication, the admin portal, and audit pipelines belong to the critical tier.

Design assumptions:

- Skew budget: 1 second relative to approved reference, including uncertainty bound.
- Health sampling cadence: 30 seconds; max sample age: 60 seconds.
- Max measurement uncertainty bound: 100 milliseconds.
- Age of last successful sync: no more than 300 seconds.
- Sources and measurement methods must meet approved trust levels.

A host evaluates `healthy` only when all conditions pass simultaneously. `Degraded` indicates evidenced violation. `Unknown` indicates missing or untrustworthy current evidence; it does not qualify as healthy.

Numbers must be confirmed feasible on real infrastructure and adequate for business risk before finalizing formal specs.

### 6.2. Requirements, owners, and evidence

| ID | Illustrative requirement | Owner | Acceptance |
|---|---|---|---|
| TIME-01 | All critical hosts must use approved sources and sync mechanisms; only authorized principals may edit config or adjust clocks. | Platform | Reconcile inventory against active config; unauthorized change attempts are denied and audited. |
| TIME-02 | Every host must emit health samples every 30 seconds, including offset, uncertainty bound, measurement time, reference source, and successful sync age. | Platform | Inspect every host under representative load; evaluate all Section 6.1 conditions, not just daemon liveness. |
| TIME-03 | When a new sample violates healthy criteria, host transitions to degraded within an evaluation cycle ≤ 30 seconds; when sample age exceeds 60 seconds or evidence is untrusted, transition to unknown within the same bound. | Platform | Inject skew, excessive uncertainty, and dropped samples; verify transitions via independent observation. |
| TIME-04 | Two consecutive samples exceeding the 1-second budget must emit an alert within 120 seconds from fault onset. Samples exceeding 5 seconds or signal loss over 60 seconds must alert within 60 seconds from when the condition arises. | Detection | Record fault-injection, sampling, trigger, and alert receipt timestamps using an independent reference. |
| TIME-05 | Auth, privilege-change, and record-export audits must carry UTC `event_time`, `event_id`, source ID, and time-quality reference. Ingestion must append `ingested_at`. | Application | Inspect schemas and samples per type; original timestamps preserved when time issues occur. |
| TIME-06 | Platform-observable source changes, sync config edits, and clock adjustments must emit off-host audits. | Platform | Locate actor, outcome, before/after config where available, and independent receipt time. |
| TIME-07 | Two-minute rules must publish how inter-source skew, late-arrival tolerance, and untrusted-time events are handled rather than silently dropping them. | Detection | Replay reference datasets with skew and lag; verify sequence matching, quality alerts, and late branches. |
| TIME-08 | Sensitive operations must follow approved policies when degraded/unknown; never relax auth lifetimes or disable audits to continue. | Application | Inject each state; verify allow, block, or queue decisions per operation category. |
| TIME-09 | After reboot, resume, snapshot restore, or resync, require three consecutive passing samples to return to healthy; failed or missing samples reset the counter. | Platform | Test each scenario; confirm three fresh passing samples precede restoring time-dependent tasks. |
| TIME-10 | Halts in the monitoring pipeline itself must be detected by liveness checks outside that pipeline's failure domain. | Platform | Stop collection/processing; external mechanism still reports observability loss per TIME-04. |

For TIME-04, "fault onset" in testing means when the independent test harness records threshold breach, not when a dashboard updates. For signal loss, the trigger arises when sample age crosses 60 seconds; alert deadlines run from that point.

Alert latency budgets must cover sample wait, metric transport, evaluation, and notification delivery. These thresholds stay consistent only if real cadences and delays permit meeting end-to-end deadlines. Other health violations—like sync age over 300 seconds or excessive uncertainty—need separate alert policies in formal deployments; this table does not lump them into the offset-breach branch by default.

If platforms cannot observe manual clock steps or provide qualifying measurements, document the design gap. Never mark passing using a similarly named field with different semantics.

### 6.3. Specification template for a requirement

```text
ID: TIME-03
Risk: R-TIME-02 — wrong correlation due to untrusted timestamps
Scope: auth hosts, admin portal, audit pipeline in approved catalog
Healthy:
  - Valid sample, age ≤ 60 seconds
  - |offset| + uncertainty ≤ 1 second
  - uncertainty ≤ 100 milliseconds
  - Last successful sync ≤ 300 seconds ago
Violation:
  - Failing evidence present: degraded
  - Evidence missing or untrusted: unknown
  - Update state within evaluation cycle ≤ 30 seconds
  - Propagate state to detection and sensitive-task policies
  - Retain logs, flag quality, never overwrite original timestamps
Owner: platform team
Collaborators: application and detection teams
Tests: T-TIME-01, T-TIME-02, T-TIME-03, T-TIME-05
Evidence: active configuration, metric series, state transitions, and test outcomes
```

In real projects, team names and host catalogs must link to actual accountable entities.

## 7. Timestamps in logging and detection

### 7.1. Separating event time and ingestion time

Example audit event after ingestion enrichment:

```json
{
  "event_id": "audit-7f6b21",
  "event_type": "role.granted",
  "event_time": "2026-11-27T08:15:30.250Z",
  "ingested_at": "2026-11-27T08:15:31.100Z",
  "source_instance": "admin-api-03",
  "source_boot_id": "boot-c8d2",
  "source_sequence": 18452,
  "actor_id": "user-482",
  "target_id": "user-913",
  "correlation_id": "req-9ab1",
  "time_health_ref": "sample-605",
  "time_health": "healthy",
  "time_offset_estimate_ms": 120,
  "time_uncertainty_bound_ms": 80
}
```

`event_time` is recorded by the emitting component; `ingested_at` is added at ingestion. Referenced health samples must be sufficiently fresh. These fields require emitter validation and edit controls; never trust arbitrary `healthy` labels supplied by clients.

The gap between both timestamps hints at transport lag, yet reflects clock errors of both emitter and receiver. Negative differences do not mean events "arrived before happening"; they can signal clock skew or data bugs.

Never overwrite `event_time` with `ingested_at` to make dashboards look properly ordered. If adjusted timestamps are needed, store them in a separate derived field with method, version, and uncertainty; always preserve original timestamps.

### 7.2. Clock sync does not establish global total order

Two events 200 milliseconds apart cannot be ordered with certainty by timestamps alone if each source may err by up to 1 second. Picture each timestamp as an interval:

```text
Event A: [timestamp_A - bound_A, timestamp_A + bound_A]
Event B: [timestamp_B - bound_B, timestamp_B + bound_B]
```

If both intervals overlap, temporal data alone cannot prove ordering. Combine correlation IDs, request/response causality, transaction IDs, and per-source sequences.

Sequences must pair with source instance and boot/session IDs if they reset on restart; they do not establish ordering across arbitrary machines. Investigative timelines must distinguish display order by timestamp from evidenced causal order.

### 7.3. Specifying late-arriving events

Suppose a rule uses a two-minute behavior window and accepts events delayed in transport up to 60 seconds:

- The behavior window defines which events belong to the target sequence.
- Late-arrival tolerance defines how long the engine waits or updates results.

During a ten-minute network outage, recovered data can exceed tolerance. Requirements must specify whether to reprocess, route to retroactive investigation, or emit quality alerts. Widening behavior windows merely to accommodate slow logs risks false joins.

Ingestion-time rules can help when source clocks are untrusted, yet results represent behavior observed at ingestion—never presented as proven actual event sequences.

## 8. Protecting time sources and clock-edit permissions

Time distribution paths are a security dependency. Designs must include:

1. **Approved sources and paths:** define references, distribution mechanisms, failure domains, and how anomalous sources are detected.
2. **Least privilege:** restrict who can change sources, sync policies, or system clocks; audit edits and outcomes.
3. **Source authenticity protection:** pick mechanisms suited to protocols and platforms. Network-address filtering alone does not prove replies come from trusted sources.
4. **Skew observation:** watch sudden offset jumps, source switches, stepped clocks, and hosts stopping samples.
5. **Sufficiently independent cross-checks:** prevent one source or administrative domain from corrupting both primary sources and checkers.

Multiple sources improve fault tolerance, yet specify source selection, disagreement handling, and behavior when no trusted source can be identified.

An authenticated source can still serve wrong time or become unreachable. Transport protection therefore does not replace accuracy, freshness, and availability monitoring.

Clock-change audits should ship off-host within defined log-delivery bounds. If a host is fully compromised, self-reported logs may be incomplete; platform or independent-source checks help reduce blind spots.

## 9. Degradation and recovery

### 9.1. Losing a source does not immediately make clocks wrong

A machine may stay relatively accurate after losing its time source. That interval is acceptable only if drift models and remaining evidence satisfy required budgets. Never hold `healthy` indefinitely based on stale syncs.

| State | Meaning | Usage in detection |
|---|---|---|
| `healthy` | Fresh evidence meeting all criteria | Use timestamps within specified bounds |
| `degraded` | Evidenced violation exists | Flag timelines, alert, and apply task policies |
| `unknown` | Missing or untrusted evidence | Handle blind spots; never treat as healthy; retain data for investigation |

If the monitoring pipeline dies, it cannot guarantee delivering alerts about itself. Require signal-loss detection outside its failure domain, using channels that remain functional during pipeline fault tests.

### 9.2. Decisions by operation category

Example policy for an admin portal:

- Temporarily block new administrative privilege grants when decision-making components are `degraded` or `unknown`.
- Keep writing audits with quality flags; if undeliverable, buffer under specified mechanics.
- Permit selected low-sensitivity lookups under approved, bounded, monitored exceptions.
- If emergency access exists, specify approvers and audits separately; never silently drop expiration checks.

These are illustrative choices. Real policies must balance security risks against availability impacts per function, then verify as approved.

### 9.3. Recovering while preserving trails

Handling procedures should require:

1. Identify affected hosts, sources, impact scope, and suspected timeframe.
2. Capture configs, metrics, and audits before intervening if conditions allow.
3. Verify sources, select platform-appropriate adjustments; weigh impacts of stepping vs. slewing clocks.
4. Confirm fresh samples satisfy recovery conditions rather than merely checking daemon status.
5. Tag data inside the affected span, rerun detection as needed, and record investigation conclusions.

Stepping clocks backward can repeat timestamps or invert visible ordering. Never use bare timestamps alone as unique audit event IDs. Test impacts on caches, schedulers, timeouts, and expiration controls too.

Systems must also define handling for special time adjustments, such as leap seconds or smearing if platforms use them. Domains applying differing policies must be assessed for temporary divergence; UTC formatting alone does not eliminate this risk.

## 10. Acceptance test matrix

Perform clock-modification tests in isolated environments with synthetic data and proper infrastructure permissions. Test harnesses must have a reference clock independent of the fault-injected clock; measuring alert latency using the broken clock invalidates evidence.

| Test ID | Test condition | Expected outcome | Traceability |
|---|---|---|---|
| T-TIME-01 | Inject positive and negative offsets just below, at, and above 1 second after adding uncertainty bounds. | Enforces `≤ 1s` accurately; threshold breach enters degraded; two consecutive samples alert on time. | TIME-02, 03, 04 |
| T-TIME-02 | Cut time source while keeping metric path; wait for sync age > 300s. | Sync age reflected; exits healthy once condition expires even while offset stays small. | TIME-02, 03 |
| T-TIME-03 | Stop emitting metrics or halt monitoring pipeline in separate runs. | Exceeding sample age turns unknown; external mechanism still notifies within deadline. | TIME-03, 04, 10 |
| T-TIME-04 | Attempt source edits/clock steps via unauthorized then authorized accounts. | Unauthorized denied; valid edits produce off-host audits and complete trails. | TIME-01, 06 |
| T-TIME-05 | Reboot, resume, snapshot restore; inject one failing sample among passing ones. | Passing counter resets; healthy only after three consecutive fresh samples; tasks follow policy. | TIME-03, 08, 09 |
| T-TIME-06 | Emit login → privilege grant → export sequence with permitted skew and transport lag. | Rule detects chain accurately; avoids merging other principals; preserves original timestamps. | TIME-05, 07 |
| T-TIME-07 | Deliver events past late tolerance or from `unknown`-quality sources. | Enters late/retroactive and untrusted-time branches rather than silently dropping. | TIME-05, 07 |
| T-TIME-08 | Inject offset > 5s while alert path remains live. | Alert arrives within 60s from when independent harness logs breach. | TIME-04 |
| T-TIME-09 | Make primary and co-dependent sources report identical wrong time while independent checker stays right. | Detects disagreement or degrades quality; does not report healthy merely because sources agree. | TIME-01, 02, 03 |
| T-TIME-10 | Step calendar clock forward/back during timeout-bound tasks; in another run push uncertainty > 100ms. | Durations behave per platform rules; raw timestamps kept; overly uncertain readings fail healthy check. | TIME-02, 03, 05, 08 |

Each test run must retain configs, component lists, rule versions, fault-injection timestamps, and outcomes. "Logs exist" is insufficient; exact fields, transitions, deadlines, and business behavior must hold.

Boundary tests must consider rounding rules. Dashboards showing `1.0s` do not prove an underlying `1.04s` sample met a `1s` limit.

## 11. Traceability across the development lifecycle

Minimum traceability chain:

```text
Security objective
  → Time risk
  → TIME-xx requirement
  → Architectural decision and implementation owner
  → T-TIME-xx test
  → Acceptance evidence
  → Metrics, alerts, and operational procedures
```

| Objective | Risk | Requirements | Design and verification |
|---|---|---|---|
| Detect exports after privilege increase | Skewed timestamps drop two-minute joins | TIME-02, 05, 07 | Host sync; dual timestamps; skew/late-aware rules; T-TIME-01, 06, 07 |
| Uphold expiration controls | Wrong clocks let sensitive tasks proceed | TIME-03, 08, 09 | Health states feed business decisions; T-TIME-01, 05, 10 |
| Preserve investigative capability | Untraced clock edits or source switches | TIME-01, 05, 06 | Restricted rights; off-host audits; raw timestamps and sequences; T-TIME-04, 06 |
| Prevent silent observability loss | Dashboards stay green after metrics stop | TIME-03, 04, 10 | Sample TTL; unknown states; external checks; T-TIME-03 |

When changing detection windows, authentication mechanisms, or deployment regions, re-evaluate time budgets and tests. Time synchronization requires continuous operational maintenance.

Exceptions need scope, rationale, compensating controls, approvers, and expiration dates. Never strip non-compliant hosts from denominators just to raise pass percentages.

## 12. Common specification mistakes

| Phrasing or practice | Issue | Improvement |
|---|---|---|
| "System must use NTP." | Names a mechanism without required outcomes | Add scope, sources, skew budgets, freshness, and tests |
| "UTC logs are enough." | Correct timezone does not prove accurate clocks | Measure health and pass quality into pipelines |
| "Three sources means reliable." | May all depend on one faulty origin | Specify failure domains, cross-checks, and disagreement handling |
| "Daemon running means synced." | Process can stay up without receiving fresh time | Check offsets, uncertainty, and sync age |
| "No metrics means no errors." | Blindness mistaken for health | TTL, unknown states, and out-of-pipeline alerts |
| "Smaller timestamp means happened earlier." | Error intervals may overlap | Combine causality, correlation IDs, and per-source sequences |
| "Widen auth tolerance to stop errors." | Expands acceptance window unintentionally | Fix clock skew causes; approve tolerances by risk |
| "Rewrite old timestamps to fix order." | Destroys original evidence | Retain originals; add derived fields with traceable methods |
| "Alert when anomalous." | Cannot verify objectively | Specify thresholds, end-to-end deadlines, and recovery criteria |

## 13. Applied exercise

A system has login, privilege-grant, and report-export services. A rule must detect users exporting over 1,000 records within two minutes after receiving new privileges. Currently each service logs only one `timestamp` field; several hosts lack sync metrics.

Complete:

1. Identify three time-risk scenarios and map them to detection or auth goals.
2. Choose skew budgets per component tier; explain single-host vs. inter-source skew.
3. Write five numbered requirements with IDs, scope, thresholds, freshness, degraded behavior, owners, and evidence.
4. Propose a schema retaining event time, ingest time, and data needed to investigate skewed hosts.
5. Design tests for positive/negative skew, lost metrics, late arrival, and snapshot restore.
6. Specify which tasks halt when time is untrusted and which continue under exceptions.

Strong answers explain why thresholds match risks, what data proves compliance, and who handles untrusted evidence. Choosing sync tools is only one implementation piece.

## 14. Requirement acceptance checklist

- Are event-emitting, expiration-deciding, and log-correlating components covered?
- Are time sources, trust domains, config permissions, and cross-checks explicit?
- Do thresholds carry units, uncertainty bounds, sample age, and sync age?
- Are wall clock, elapsed duration, and causal ordering distinguished?
- Are original timestamps, ingestion times, and derived values stored separately?
- Do rules handle late arrival, untrusted time, and reprocessing?
- Do missing metrics lead to `unknown` rather than keeping `healthy`?
- Do alerts have thresholds, end-to-end deadlines, and independent test references?
- Are sensitive operations and recovery criteria concretely specified?
- Is there end-to-end traceability: risk → requirement → design → test → evidence → owner?

Time synchronization carries security value when systems prove acceptable skew limits, recognize when evidence loses validity, and handle timing consistently across logging, detection, authentication, and recovery.
