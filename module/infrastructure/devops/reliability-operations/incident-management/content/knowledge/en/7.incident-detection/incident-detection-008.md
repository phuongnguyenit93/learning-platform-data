# Recognizing When the Monitoring System Is Also Impacted

> **Chapter:** Incident Detection  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Focus:** Detecting when observability and alerting systems themselves degrade or fail, especially when a service incident and a monitoring incident coincide. Learn how to verify independently, classify impact, organize Incident Command, mitigate, communicate, and verify recovery without assuming "no alerts means no incident."

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **healthy service**, **failing service**, **failing monitoring**, **both failing**, and **insufficient evidence (unknown)**.
2. Trace the path of telemetry from applications to dashboards, alert rules, and on-call notifications; recognize points prone to data loss or distortion.
3. Design detection for **missing samples, stale samples, wrong data sources, empty query results, non-evaluating rules, unsent alerts**, and severed notification paths.
4. Combine external checks, heartbeats/dead-man's switches, end-to-end tests, and business sources to avoid depending solely on a failing monitoring stack.
5. Build a triage runbook for loss of observability, covering temporary verification methods, uncertainty management, and escalation.
6. Verify recovery of **both observability and user-facing services**, handle telemetry gaps, and drive system improvements via blameless postmortems, runbooks, and drills.

## 2. The Paradox: Green Dashboards While the System Is Actually Down

Suppose a checkout service fails payment confirmations after the API returns HTTP 202. At the same time, the consumer exporter stops emitting metrics due to a bad collector config. Dashboards show old green success graphs or empty series; error-rate rules never fire. Customers file tickets saying "paid, order still pending," while on-call looks at dashboards and thinks everything is fine.

The problem is not just an application bug: **our ability to detect and verify incidents has been compromised**.

Monitoring systems can fail in multiple ways:

- **Total loss:** collectors, metric servers, or query engines stop working.
- **Partial loss:** metrics disappear only for one region, version, tenant group, or pipeline.
- **Stale data:** dashboards stop refreshing, with caches displaying green numbers from 20 minutes ago.
- **Wrong data:** labels changed, counters undercount, clocks drifted, or success definitions broke.
- **Broken alerting path:** rules evaluate correctly, yet Alertmanager/routers, chat, SMS, email, or paging providers fail to deliver notifications.
- **Biased visibility:** broken queries, disabled rules, overly broad silences, revoked permissions, reduced retention, or aggressive sampling.
- **Coincident failure:** the service and monitoring share dependencies, failing together when that network, DNS, or infrastructure zone goes down.

**Operational principle:** "Seeing no errors" is meaningful only when we have verified that **observability data is fresh, covers the required scope, and the alerting pipeline is delivering**.

### 2.1. Four States and One State to Keep Separate

| Service State | Monitoring State | Correct Interpretation | Primary Action |
| --- | --- | --- | --- |
| Healthy | Healthy | Evidence shows service quality met and measurement trustworthy | Routine monitoring |
| Failing | Healthy | Active user impact; telemetry aids investigation | Service incident; use SLIs, logs/traces, synthetics |
| Healthy | Failing | Service appears normal via **independent sources**, yet observability is lost | Repair monitoring; keep external checks running and assess risk |
| Failing | Failing | Service incident compounded by monitoring outage | Run two parallel workstreams; prioritize protecting users and standing up alternate checks |
| **Unknown** | Failing or unverified | Insufficient evidence to call service healthy or failing | Mark **unknown**, verify urgently via independent checks, assign owner |

"Healthy" is never inferred merely from zero active alerts. In the table above, "healthy" must be backed by appropriate checks: outside-in synthetics, business outcomes, user reports, or fresh independent data.

## 3. Diagram of Monitoring System Layers

```mermaid
flowchart TB
    U[Users / Partners] --> S[Application Service]
    S --> I[Instrumentation / Exporter]
    I --> C[Collector / Agent / Scrape]
    C --> T[Telemetry Transport / Queue / Remote Write]
    T --> B[Metrics, Logs, Traces Store]
    B --> Q[Queries / Recording Rules / Dashboards]
    B --> R[Evaluation Rules]
    R --> A[Alert Router / Alertmanager]
    A --> P[Paging / Chat / Email]
    P --> O[On-Call / Incident Commander]

    X[Independent Synthetics or Business Reconciliation] --> E[Out-of-Band Monitoring Path]
    E --> O
    W[Primary Alert-Path Watchdog Heartbeat] --> E
```

This diagram is conceptual: real setups may push instead of scrape, store logs/traces in separate backends, evaluate rules externally, or query multiple datasources. **Every arrow is a failure point requiring verification, not just each box.**

### 3.1. Data Plane and Control Plane

- **Data plane:** generating, collecting, transporting, storing, and querying telemetry. Data can drop, lag, omit a cohort, or carry corrupted labels.
- **Evaluation plane:** rules fetching data, running on schedule, and toggling firing/resolved states. Rules can fail from bad queries, config bugs, overloaded evaluators, or version upgrades.
- **Notification plane:** routers grouping, silencing/inhibiting, sending pages/chats, and ensuring on-call receives them. A firing rule does not guarantee humans get paged.
- **Control plane:** collection configs, permissions, service discovery, secrets, deploys, DNS, certificates, quotas, and on-call schedules. Misconfiguration can blind the entire stack.
- **Independent verification path:** service probes and watchdogs that do not share the exact same failure domain as primary monitoring.

A live dashboard showing numbers proves only **part** of the chain. It does not prove paging providers deliver alerts, rules are enabled, or every service/region is reporting telemetry.

## 4. Failure Modes by Layer

| Layer | Failure Mechanism | Typical Symptoms | Appropriate Check |
| --- | --- | --- | --- |
| **Instrumentation** | Dead exporter, renamed metric, dropped label, frozen counter | One version's SLI vanishes while requests continue | Instrumentation contract checks, metric inventory, heartbeats, independent traffic |
| **Service discovery / scrape** | Target dropped from discovery or scrape timeout | `up=0` for existing target; or `up` series disappears completely | Compare expected targets, `up`, scrape logs, expected service list |
| **Agent / collector** | Full buffer, CPU throttling, bad config, failing exporter pipeline | Telemetry vanishes across multiple services sharing one collector | Queue/backpressure, drop counters, collector logs, independent backend |
| **Network / transport** | DNS, TLS, firewall, jammed remote-write queue | Data arrives late regionally, backlog grows | Transport lag, pending queues, network path, sample timestamps |
| **Storage / ingest** | Full disk, cardinality explosion, replication or retention bugs | New samples unqueryable, partial query results | Ingestion health, storage quota, ingest rates, retention rules |
| **Query / dashboard** | Wrong label filter, caching, broken datasource, mismatched time range | Empty or false-green dashboards, conflicting team panels | Inspect raw queries, sample timestamps, compare backends/datasources |
| **Rules** | Disabled rule, evaluation error, missing recording rule, missing series | Zero pages despite real data breaching thresholds | Rule evaluation health and timestamps, test rules with test inputs, inspect config |
| **Routing / silence** | Alertmanager/router fault, overly broad silence, bad inhibition | Alert firing yet zero notifications | Active alerts view, routing tree, silences, delivery logs |
| **Paging provider / recipient** | Expired token, quota, API failure, wrong on-call schedule | Data and alerts healthy, yet nobody gets notified | Real notification canary, check acknowledgment and backup paths |
| **Permissions / clocks / config** | Revoked IAM read rights, expired certs, clock skew, broken config rollout | Single group/dashboard impacted; skewed timelines | Change audits, clock sync, secrets/certs, test with real permissions |

A fault in one layer produces symptoms in another. Overloaded collectors stop metrics from reaching the backend; checking only backend `/health` misses it completely. You must **verify both data quality and notification delivery**, not just monitoring stack `/health` endpoints.

## 5. Three Foundational Properties of Healthy Telemetry

### 5.1. Presence — Is the Data Source Appearing?

An expected metric from a critical service must emit series whenever exporters and scrapes are meant to run. If a region expects 5 targets yet the dashboard sees only 4, averages across those 4 can look healthier than reality.

Maintain an **expected inventory**: services, regions, instances, pipelines, and synthetic vantages **expected to exist**. Compare "currently discovered" against "must exist," including targets dropped from service discovery.

### 5.2. Freshness — Are the Latest Samples Recent Enough?

A live exporter emitting stale values still creates false-green dashboards. For a source expected to heartbeat every minute, a last heartbeat 15 minutes old is abnormal.

Know:

- Expected scrape/export interval.
- Sample generation time versus ingestion time.
- Backend lag and dashboard/cache refresh effects.
- **Legitimately flat data:** a counter staying flat when zero requests arrive does not mean a broken exporter.
- How your backend handles stale markers or disappeared series in queries.

Never confuse **unchanged values** with **stale samples**. A queue gauge reading 0 scraped freshly every 15 seconds can be perfectly normal; a 0 frozen on a dashboard from 30 minutes ago is not.

### 5.3. Completeness — Does Data Cover the Full Scope?

An error-rate rule for `region-a` is valid only if:

- Both numerator and denominator are measured accurately for that region.
- `good` and `bad` series follow consistent emission contracts.
- No shard, endpoint, version, or client silently stops emitting without alerting.
- Failures happening **before reaching the server** are caught by other sources (RUM/synthetics).
- Sampling, filters, and retention do not introduce unannounced gaps.

Example: 9/10 consumers emit metrics while the 10th fails 100% of requests and crashes its exporter. Aggregating the remaining 9 shows a low error rate. Verify **completeness against expected targets and cohorts** before trusting SLIs.

## 6. Separating Monitoring Faults from Real Service Incidents

An alert about lost telemetry signals **degraded observability**; it does not automatically prove a customer outage. Procedures must distinguish at least four hypotheses.

| Observation | Plausible Hypotheses | Tests to Distinguish |
| --- | --- | --- |
| `up=0` for a target | Service/exporter unresponsive, scrape network fault, misconfigured target | Reach service from another vantage, check synthetics, health, network path, logs |
| `up` series for a region vanishes | Target dropped from discovery, Prometheus missing target, changed selector | Compare expected inventory vs. discovery; check other regions |
| No fresh checkout metrics | Zero traffic, broken exporter/collector, users blocked from server | E2E synthetics, CDN/gateway request counts, business events, telemetry health |
| Dashboard shows 100% success | Service truly healthy, or only succeeding requests are logged | Inspect denominators, client timeouts, overdue pending ops, timestamps, cohorts |
| Synthetics fail while server SLI looks fine | Client/CDN/DNS fault, broken probe, or small-cohort server bug | Probe from second vantage, RUM, regional requests, fixture validity |
| Rule firing yet zero pages | Broken routing, silence, notification provider, or schedule | Trace evaluation → router → delivery → ack; test backup channel |

**Never use "found a monitoring outage" as an excuse to close a service incident.** If users are impacted, sustain response even while dashboards are blind; establish temporary visibility and keep timelines of what remains known.

## 7. Using PromQL to Detect Loss of Observability

The examples below assume Prometheus or compatible PromQL; real metrics and labels vary by setup. Production rules must be tested against real data, regions, targets, and expected evaluation intervals.

### 7.1. Target Present in Discovery Yet Scrape Failing

```promql
# Target still discovered, but scrape fails.
up{job="checkout-api"} == 0
```

`up=0` can stem from an exporter or scrape-path issue; it does not prove the checkout journey itself is down. If the target **disappears from service discovery**, the `up` series vanishes and this expression misses it. Add separate expected-inventory alerts.

### 7.2. An Expected Series Has Zero Samples

```promql
# Check that the up series for an expected target/region
# does not appear at all over 5 minutes.
absent_over_time(
  up{job="checkout-api",region="region-c"}[5m]
)
```

This query fires only when **zero series** match the filter. If `region-c` expects 4 targets and drops to 3, it will not fire because data still exists. Compare live target counts against an independent **target inventory** list/metric, or create per-expected-group rules. When `up=0` exists, `absent_over_time` does **not** treat the series as missing: use both checks.

### 7.3. Age Since Last Successful Heartbeat

Assume an exporter emits gauge `telemetry_heartbeat_timestamp_seconds` containing a **Unix timestamp refreshed every minute by the process**, not the timestamp of the last business transaction:

```promql
# Heartbeat has not been updated by the process for over 5 minutes.
(
  time() -
  telemetry_heartbeat_timestamp_seconds{
    service="checkout-worker"
  }
) > 300
```

Key points:

- The gauge value **must genuinely update** each heartbeat cycle, not re-export a stale timestamp.
- The query relies on process clocks; enforce time sync and handle clock skew.
- If the metric vanishes completely, subtraction returns empty results; pair with absent/expected-inventory checks.
- A valid exporter heartbeat does not prove consumer **business events** are emitting completely. Pair with journey and impact checks.

### 7.4. Detecting Stale Sample Timestamps

For a metric continuously scraped and refreshed when healthy, `timestamp(metric)` returns the timestamp of the latest sample selected by PromQL; it can detect stalled data while the backend still selects an older sample:

```promql
# Illustrative only when an old series is still selected by the query.
time() - timestamp(
  telemetry_heartbeat_timestamp_seconds{
    service="checkout-worker"
  }
)
```

However, Prometheus lookback and staleness mechanics can cause **samples that are too old to stop being selected**, making the expression return nothing instead of a large age. Never build your entire missing-data plan on `timestamp()` subtraction alone. Combine `absent_over_time`, `up`, contracted heartbeats, and ingestion/retention monitoring.

### 7.5. Complete Series Disappearance Over a Window

```promql
absent_over_time(
  telemetry_heartbeat_timestamp_seconds{
    service="checkout-worker",
    region="region-c"
  }[10m]
)
```

The rule assumes **`region-c` is actually expected to exist**. With dozens of dynamic regions/tenants, manage an explicit inventory and use group matching or inventory-driven recording rules; never rely on a single global `absent` query to catch regional data loss.

### 7.6. Self-Monitoring Metrics for the Observability Stack

Useful metric groups depending on backend:

| Group | What to Monitor | Failure Modes Caught |
| --- | --- | --- |
| Scrape / target health | `up`, scrape failure rate, current vs. expected targets | Broken targets or lost discovery |
| Collector / exporter | Queue depth, dropped telemetry, failed sends, aged buffers | Backpressure and pre-backend drops |
| Remote write / ingestion | Queued sends, ingest lag, rejects/quotas, sample ingest rate | Backend dropping or lagging writes |
| Query / rule evaluation | Rule eval failures, duration > interval, skipped rule groups | Alerts failing to evaluate properly |
| Alert router | Alerts received, silences, notification errors, retries, queues | Swallowed or undelivered alerts |
| Synthetic scheduler | Probe completions, probe age, results per region | Halted probes or regional vantage failure |
| Access / storage | Auth failures, quotas, disk/retention | Unqueryable dashboards, truncated history |

Exact metric names vary by version and vendor. Never copy a "plausible-looking" metric name into production rules without verifying your exporter actually emits it with the expected labels.

## 8. Watchdogs, Heartbeats, and Dead-Man's Switches

### 8.1. Why a "Monitoring Down" Rule Inside Monitoring Is Not Enough

If Prometheus/Alertmanager dies completely, rules inside it **stop running**. An alert configured inside Prometheus to report "Prometheus is down" loses its chance to send precisely when needed.

A common pattern against this blind spot is a **dead-man's switch**: the primary alerting system sends a periodic signal through its notification pipeline to a **more independent** receiver; if the heartbeat misses its deadline, the external service fires an alert.

```mermaid
flowchart LR
    A[Primary Monitoring] --> B[Periodic Watchdog Alert]
    B --> C[Primary Alert Router]
    C --> D[External Receiver Endpoint]
    D --> E{Heartbeat Arrived on Time?}
    E -- No --> F[Backup Paging Channel / On-Call]
    E -- Yes --> G[Continue Monitoring]
```

Two important caveats:

1. If the watchdog rule keeps firing while the **primary service collector died**, heartbeats still arrive and the external watchdog stays green. Thus a watchdog checks the **alerting path**, not full telemetry quality.
2. If the external check shares DNS, cloud region, credentials, network, or paging provider with the primary path, both can **fail together**. True failure-domain independence matters more than merely owning two tools.

### 8.2. Example Watchdog Alert in Prometheus

```yaml
groups:
  - name: monitoring-watchdog
    rules:
      - alert: Watchdog
        expr: vector(1)
        labels:
          severity: none
        annotations:
          summary: "Heartbeat for primary alerting pipeline"
```

This is a **conceptual** example: an always-firing rule so an appropriate router/receiver sends repeated ticks to an external endpoint. Configure exact **repeat intervals, grouping/routing, receivers, expected cadence, and timeouts**; slow retries can trigger false watchdog alarms. Never route this rule to wake on-call repeatedly. By itself, `vector(1)` does not verify SLIs, exporters, or on-call page acknowledgment.

### 8.3. A True Heartbeat Is an End-to-End Test

A stronger check than "server alive" is a **telemetry canary**:

1. An independent source emits a synthetic event/metric with a known value and timestamp.
2. Collectors and pipelines ingest the canary data.
3. The backend returns the exact value within the expected window.
4. A rule checking the canary fires the expected state.
5. The alert router delivers the canary to a test receiver/endpoint.
6. An external verifier confirms **value, latency, and notification receipt**.

Canaries must be isolated so they never trigger real pages or real transaction costs. Use test accounts/tenants, rate limits, non-sensitive payloads, and side-effect guards.

## 9. Separating Out-of-Band Monitoring Paths

### 9.1. Monitoring from Multiple Locations

Checks running inside the same data center as the app share internal networking; external checks expose DNS/CDN/TLS failures invisible to server metrics.

Practical corroborating sources:

- Synthetics from **at least one independent network/location** matching user paths.
- Business events from storage/payment gateways off the main metrics pipeline.
- Partner or support reports when a critical workflow breaks.
- Collectors/backends in another region or provider where high reliability is required.
- Paging provider health checks or notification canaries reaching **real receivers**.
- Public-endpoint service tests verifying response content, not just TCP 443 handshakes.

**Multi-region does not automatically mean independent:** two probes sharing an expired account or the same DNS provider can fail together for reasons unrelated to real users. Design explicitly around **failure domains** (region, network, dependency, credential, control plane).

### 9.2. Choosing Appropriate Independence

| Verification Design | Risk Reduced | Remaining Gap |
| --- | --- | --- |
| Two Prometheus instances in one cluster | Single-instance failure | Shared cluster/control plane/network remains a single point of failure |
| Cross-region Prometheus | Single infrastructure region failure | May share IAM, DNS, storage/quotas, or pager |
| Black-box probes outside primary cloud | Scrape/exporter, internal network, frontend bugs | Probes can suffer fixture bugs or cover only one journey |
| Domain reconciliation using independent source | HTTP green while business outcomes fail | Reconciliation may lag; requires cutoffs and versioning |
| External-service watchdog | Primary rule/alert router stall | Misses lost service metrics if watchdog still runs |
| Backup on-call contact channel | Primary paging provider down or schedule wrong | Must be drilled to confirm humans actually receive it |

The goal is not endlessly adding tools, but **eliminating dangerous shared dependencies** across critical journeys, environments, and alerting paths.

## 10. Making Missing Telemetry an Explicit State

### 10.1. Never Force Observations into Green/Red Only

Dashboards should support explicit states:

- **GOOD:** fresh samples, adequate coverage, and SLI meets conditions.
- **BAD:** trustworthy samples and SLI misses conditions.
- **UNKNOWN:** lacking sufficiently fresh/complete data, or measurement pipeline broken.
- **NOT_APPLICABLE:** legitimately zero scope scheduled to measure, e.g., no batch expected today.

Avoid blindly using `coalesce(..., 0)` or "no data = OK" on critical SLIs. Zero-filling turns **lost samples into fake success**. Even with three-state UIs, `UNKNOWN` still requires an owner, escalation triggers, and independent checks.

### 10.2. Losing Metrics Does Not Mean Losing Logs/Traces

If only metrics break, logs, traces, RUM, or business events may still work. Map the failure boundary instead of declaring "all observability is down":

| Surviving Source | What It Can Do | What You Must Not Infer |
| --- | --- | --- |
| Logs | Filter errors, versions, timestamps, retry/DLQ messages | Log volume does not yield service-wide error rates |
| Traces | Inspect slow/failing requests and dependencies | Sampling prevents measuring overall scale |
| Synthetics | Check availability/journeys from the outside | One probe does not represent all clients |
| RUM | Track real client cohorts and page-load bugs | Unloaded pages may send zero telemetry |
| Domain events | Reconcile transactions, final states, backlogs | Events may lag; check cutoffs |
| Support/partners | Gather qualitative symptoms and impact | Tickets are not random samples for SLI math |

During a monitoring outage, temporary dashboards can be built from surviving sources; clearly label **confidence, scope, and measurement window**. Never treat makeshift numbers as official SLO reporting unless definitions match.

## 11. Triage When Dashboards Suddenly Go Blank

```mermaid
flowchart TD
    A[Blank Dashboard / Missing Alerts / Lagging Telemetry] --> B[Check Clocks, Query Range, Login Session]
    B --> C{User Errors Reported or Probes Failing?}
    C -- Yes --> D[Open Service Response Based on Impact]
    C -- Unclear --> E[Run Out-of-Band Tests]
    D --> F[Isolate Affected Monitoring Boundary]
    E --> F
    F --> G{Fault in Collection, Storage, Rules, or Notification?}
    G --> H[Check Inventory, up/absent, Heartbeat, Ingestion]
    G --> I[Check Evaluator, Router, Silences, Delivery, On-Call]
    H --> J[Restore Measurement Path Without Losing Evidence]
    I --> J
    J --> K[End-to-End Test; Reconcile Users and Backlogs]
    K --> L[Verified Recovery / Postmortem]
```

### 11.1. Early Triage Steps

1. **Mark "visibility degraded/unknown"** for SLIs lacking adequate data. Record the last-known-good timestamp and missing regions/flows.
2. **Verify from the user side:** E2E synthetics, business sources, support/partners, and surviving RUM. If real impact or high risk exists, open an appropriate incident even without metrics.
3. **Check queries and UI:** time range, timezone, datasource, permissions, caching, label selectors, dashboard versions, recent edits.
4. **Check target inventory:** which exporters/instances/regions must exist, which show `up=0`, which vanished from service discovery.
5. **Check collectors/transport:** agents, queues, drops, buffers, network/TLS, remote-write lag, ingestion/backpressure, quotas.
6. **Check backend/rules:** is data ingested, are recording rules running, are alert rules erroring, do firing alerts appear in the backend?
7. **Check notifications:** routers, silences/inhibitions, receiver tokens, paging delivery, on-call schedules, delivery acks.
8. **Mitigate:** switch to backup monitoring paths, restore collectors/quotas/configs, lean temporarily on synthetics/domain outcomes, and set manual check cadences.
9. **Log evidence and actions:** config edits, missing-data windows, owners, next verification checks.
10. **Define recovery criteria:** telemetry emitting fresh and complete data; rules and notifications working; service quality re-measured and residual effects addressed.

This is a **conceptual sequence**, not a mandate to finish all 10 steps before waking on-call. Suspected duplicate charges, data loss, or broken permissions trigger urgent policy paths immediately.

### 11.2. When On-Call Faces Restricted Access

IAM or query-tool outages can lock on-call engineers out of dashboards. Ensure runbooks include:

- A read-only backup status channel with minimal required privileges.
- Escalation to someone authorized to inspect backends/logs and an emergency-access approver per policy.
- Contacts for observability infrastructure owners and backup on-call.
- A strict rule **never to share credentials or tokens in incident chats** just to open dashboards.
- Ways to pull synthetics, support/partner updates, and access-controlled reconciliation summaries.

Any break-glass access must be strictly controlled, audited, and revoked afterward.

## 12. Anti-Patterns That Create "False Greens"

| Anti-Pattern | Dangerous Consequence | Remedy |
| --- | --- | --- |
| Dashboard carries last value forward as "current" | SLI looks fine after metrics stopped sending | Display timestamps, freshness, and unknown states |
| Treating empty queries as zero errors | Vanished `bad` series yields 0% error rate | Check series presence, denominators, inventory, and absent rules |
| Alerting only on `up=0` | Targets dropped from discovery go unseen | Compare expected targets and missing series |
| Monitoring Prometheus solely with itself | When Prometheus dies, internal alerts never run | External watchdogs and out-of-band probes |
| Two replicas sharing cluster, network, and pager | One failure domain silences both | Map shared dependencies; separate failure domains for critical flows |
| Always-firing rule silenced by accident | Watchdog shows firing while nobody gets notified | Verify external receiver and full delivery path |
| Synthetics hitting only `/health` | Misses business bugs and stale data | E2E checks verifying final content, fixtures, and deadlines |
| Silent retention/quota cuts | Loses historical data needed to reconstruct incidents | Monitor storage, ingest drops/rejects, and actual retention |
| Renaming metrics/labels without updating rules | Alerts silently lose data | Contract tests and post-deploy rule checks |
| Testing alerts by shutting down live services | Causes avoidable customer disruption | Isolated canaries/rule tests and controlled drills |
| Duplicate alerts after failover | Pager storm buries real signals | Deduplicate, group, and test primary/secondary paths |
| Treating "collector recovered" as "service recovered" | Telemetry backlog and user failures persist | Verify service quality and monitoring separately |

## 13. Designing HA and Protecting the Alerting Pipeline

### 13.1. Choosing Protection Matched to Criticality

A high-reliability setup may include:

- **Redundant collectors** or regionally isolated pipelines with bounded buffering/retries.
- **Backend monitoring** hosted on a separate component or outside the primary failure domain.
- **Independent synthetics** exercising critical user journeys across multiple networks/locations.
- **External watchdogs** confirming rules/alert routers deliver steady heartbeats.
- **Backup paging** and schedules tested in practice, not merely on paper.
- **Business outcome checks** from authoritative sources when metrics drop out.
- **Degraded-mode rollout runbooks:** pause high-risk rollouts whenever observability is impaired.

Redundancy must balance cost, complexity, and system needs. Adding components can sometimes add misconfiguration or duplicate-alert paths; what matters is **end-to-end testing**, not instance counts.

### 13.2. Protecting Detection During Rollouts

Before expanding a canary or risky rollout, verify:

1. Primary SLIs and canary cohorts show **fresh data**.
2. Logs/traces or diagnostic sources remain queryable.
3. Rules and paging routes for critical features remain active.
4. E2E synthetics and user-journey checks distinguish old and new versions.
5. If critical telemetry disappears, **halt rollout per risk rules** instead of reading "no errors" as permission to proceed.

Never disable alerts or endlessly loosen rules just to push a deploy through. Any maintenance silence needs a bounded duration, narrow scope, owner, and alternate check.

## 14. Interim Plan While Observability Is Down

When telemetry cannot be restored immediately, responders need a **minimal grounded picture**:

| Need | Temporary Coverage | Limitation |
| --- | --- | --- |
| Know whether service is reachable | External API/browser synthetics | Does not cover all cohorts |
| Know whether key transactions succeed | Ledger/domain-event reconciliation | Lags behind real time; needs consistent cutoffs |
| Spot failing dependencies | Surviving backend logs, partner status pages/contacts | Does not quantify user impact |
| Spot frontend bugs | Surviving RUM, browser synthetics, support reports | RUM drops if pages fail to load |
| Know when monitoring recovers | End-to-end canary ingest→query→rule→receiver + sample timestamps | One canary does not guarantee every region |
| Keep on-call updated | Scheduled manual checks with explicit owners and backup channels | Unsustainable; replace with automation once restored |

Record **source, timestamp, confidence, scope, and owner** in every interim report. Never claim SLO compliance from makeshift metrics lacking identical definitions or complete samples. Instead, state quality is **under verification** and cite the sources used.

### 14.1. Uncertainty Directly Shapes Decisions

When observability is degraded, apply extra caution to actions that can widen blast radius—major deploys, database changes, DLQ purges, payment replays, or bulk failovers. Sound operational choices include:

- Pausing rollouts until trustworthy verification returns.
- Maintaining outside-in service status checks.
- Prioritizing telemetry restoration for critical journeys ahead of low-priority dashboards.
- Slowing high-risk changes without needlessly freezing unrelated work.
- Keeping update cadences and escalation paths clear while blind spots persist.

## 15. Connecting to Incident Command and Communication

### 15.1. When to Open a Monitoring Incident

No single severity threshold fits every organization. Evaluate:

- How many critical services/journeys have **lost observability**?
- Is only dashboards broken, ingestion lost, rules failing, or **pagers failing to deliver**?
- Do reliable out-of-band checks exist?
- How long has the monitoring outage lasted; does it overlap a service incident or risky rollout?
- Is audit data or forensic evidence at risk of loss?
- If a new service outage started now, would on-call detect and respond on time?

Severe observability loss warrants an incident **even before user errors appear**, because detection capability is gone. Policy—not merely percentage of missing metrics—sets severity.

### 15.2. Two Parallel Workstreams When Service and Monitoring Both Fail

| Group | Accountable Deliverables |
| --- | --- |
| **Incident Commander** | Shared coordination objective, severity, owners, decisions, update cadence |
| **Service investigation/mitigation** | Use surviving sources to verify impact and mitigate user-facing failures |
| **Observability restoration** | Restore collection/queries/rules/notifications and verify trustworthy data |
| **SLI/impact owner** | Map what is measured, what is missing, and bounded impact estimates |
| **Support/partner liaison** | Log symptoms, scope, stuck transactions, and user guidance |
| **Communications lead** | Distinguish service status from monitoring status without overclaiming |

Small organizations may combine roles, yet **must prevent every engineer from fixing Prometheus while customer transactions fail**, or fixing the service while leaving pagers broken.

### 15.3. Sample Internal Status Message

```text
Observability status:
- Telemetry metrics for checkout-worker in region-c stopped updating
  around 10:07 UTC; this cohort's SLI dashboard is untrusted.
- Primary alerting path for related metrics is under inspection.

Service impact:
- External checkout synthetics failed at confirmation in 2/3 recent
  attempts in region-c.
- Total affected transactions unknown; investigators are reconciling
  business records and customer support reports.

Actions:
- Checkout on-call handling user symptoms; observability owner inspecting
  collector/remote-write and notifications; IC coordinating.

Next update: [timestamp, timezone].
```

Customer-facing updates should focus on **confirmed symptoms and support guidance**; omit Prometheus architecture details unless reporting commitments are affected. Never declare all services healthy or total outage without evidence.

## 16. Case Study: Checkout Failure Coinciding with Regional Metric Loss

### 16.1. Hypothetical Context

The checkout stack uses a gateway, API, queue, payment consumer, Prometheus/collectors, and Alertmanager. On-call tracks a completion SLI: orders must confirm within 2 minutes. A config change in `region-c` breaks collector telemetry from consumers while provider B also suffers callback errors.

All timestamps, numbers, and region names below are **hypothetical for learning**.

| Time | Symptoms Across Sources | Interpretation and Decision |
| --- | --- | --- |
| **10:00** | Service-wide checkout SLI on target; all regions have fresh samples | Baseline |
| **10:05** | Collector and consumer configs deployed in `region-c` | Change marker; do not assume single cause |
| **10:07** | `checkout-worker` `region-c` metrics freeze; dashboards keep showing prior green graph | Check freshness and expected inventory |
| **10:09** | `up=0` does not fire because targets dropped from discovery; collector stops forwarding | Compound monitoring failure; needs absent/inventory alerts |
| **10:11** | External E2E synthetics: 2/3 fail confirming provider B checkouts | Signs of user impact; verify |
| **10:13** | Support reports 6 customers with pending orders; insufficient for total scale | Confirms real-user symptoms |
| **10:16** | Independent reconciliation finds 120/4,000 valid cohort checkouts overdue: 3% | Business impact confirmed independently |
| **10:18** | IC activated per policy; assigns separate service and observability owners | Protect users first while building interim visibility |
| **10:24** | Bad collector endpoint found in config; consumer logs show callback auth errors | Two separate hypotheses to verify |
| **10:30** | Collector config restored, metrics return; pending checkouts still exist | Monitoring recovering, service not yet done |
| **10:36** | Controlled callback fix/rollback applied; synthetic checkout passes | New errors stop; backlog still needs reconciliation |
| **10:50** | Fresh SLIs and telemetry canary healthy; test rule reaches independent receiver | Primary observability paths verified |
| **11:05** | Pending transactions processed/reconciled; support notified | Business recovery and residual cleanup verified |

### 16.2. Blind-Spot Analysis

**First blind spot:** targets vanished from service discovery, so `up=0` could not tell that those targets **should have existed**. Inventory or expected-series checks are required.

**Second blind spot:** dashboards kept displaying stale green metrics without flagging missing telemetry. Show timestamps and explicit `UNKNOWN` states.

**Third blind spot:** the API returned HTTP 202, so HTTP 5xx could not prove checkout completion. Domain-outcome SLIs with independent reconciliation were essential.

**Fourth blind spot:** when metrics recovered at 10:30, transactions remained pending. Never close an incident just because collectors resumed ingesting.

**Fifth blind spot:** a periodic watchdog alert keeps firing if Alertmanager stays healthy, even when collectors fail. Test both **input-to-backend measurement** and **notification delivery** separately.

### 16.3. Post-Incident Actions

A blameless postmortem can create action items:

1. Maintain regional target inventory; alert when targets drop out of discovery.
2. Add data freshness/completeness panels and `UNKNOWN` states; stop rendering stale data as current health.
3. Run a dedicated telemetry canary through collectors, backend queries, and rule evaluation.
4. Validate alert-router watchdogs against an external receiver and backup paging channel.
5. Define checkout SLIs on final outcomes with reconciliation fallback if primary metrics drop out.
6. Gate collector/consumer config changes in canaries with auto-halt on lost observability.
7. Drill "service outage + simultaneous monitoring outage" with owners and due dates.

## 17. Verifying That Monitoring Has Truly Recovered

### 17.1. Do Not Just Check That the Backend Is Up

Post-remediation, prove each layer:

| Recovery Layer | Required Verification |
| --- | --- |
| **Data generation** | Expected service/region exporters emit **fresh** samples |
| **Collection** | Scrapes/collectors succeed, target inventory complete, zero missing branches |
| **Transport** | Backpressure drops, queues/buffers drain, drops/rejects within bounds |
| **Ingest/storage** | Backend stores fresh samples with valid timestamps; cohort queries return complete data |
| **Query/dashboard** | Dashboards display current values, no-data renders properly, no stale green caches |
| **Rule evaluation** | Rules enabled, evaluating, error-free against test data |
| **Routing/notification** | Test alert travels through router to backup/real receiver and receipt is confirmed |
| **User journey** | Affected service synthetics, domain outcomes, and SLIs back at acceptable levels |
| **Residual impact** | Backlogs, DLQs, pending transactions, wrong data resolved or explicitly owned |

**An alert showing "firing" in the UI does not prove notifications reached humans.** Test delivery paths appropriately and check acknowledgment where needed. Never spam real pages solely for testing; use test receivers or controlled ticks.

### 17.2. Data Inside Blind-Spot Windows May Be Unrecoverable

Observability outages leave historical gaps. Distinguish:

- **Delayed data still buffered:** may be backfilled if the backend accepts historical timestamps.
- **Never emitted or dropped data:** cannot be conjured out of thin air.
- **Surviving alternate sources:** logs, business events, synthetics, partner reconciliations can partly reconstruct timelines and impact.
- **Estimates only:** state error margins, methodology, and unobserved gaps.

Never backfill gaps with zeros and report SLOs as met. When SLOs span incomplete data, reports must separate **unknown** from **met/missed** per agreed reporting policy. Reconstructing retroactively from other sources must reconcile definition differences and prevent double-counting.

### 17.3. Key Distinct Timestamps

Record separately:

1. **Visibility restored at:** when measurement, rules, and notifications are re-verified trustworthy.
2. **Service impact ended at:** when user experience genuinely returned to acceptable quality.
3. **Residual impact cleared at:** when backlogs/stuck transactions/bad data finished reconciling, if later than the above.

Never collapse all three into a single "resolved" timestamp when they differ in reality.

## 18. Hands-On Exercise: One Region Loses Monitoring While Payments Degrade

### 18.1. Prompt

A system spans `region-a`, `region-b`, and `region-c`. Each region has checkout workers and collectors feeding a shared metrics backend. A payment partner suffers callback errors in `region-c`. Data from the last 15 minutes:

| Measurement | region-a | region-b | region-c |
| --- | --- | --- | --- |
| Expected checkout worker targets | 4 | 4 | 4 |
| Targets visible in discovery | 4 | 4 | **2** |
| `up=0` among visible targets | 0 | 0 | **0** |
| Age of last telemetry heartbeat | 30s | 25s | **18m** for 2 missing workers |
| Checkout SLI from primary metrics | 99.9% | 99.8% | **Insufficient samples** |
| E2E checkout synthetic | Pass 4/4 | Pass 4/4 | **Fail 3/4** |
| Domain outcome reconciliation | 1 err/2,000 | 3 err/2,000 | **90 err/3,000** |
| Related support tickets | 0 | 1 | **7**, undeduplicated |

On-call sees a dashboard displaying a global SLI of 99.85%, with no expected-target count and no indicator that `region-c` lost samples.

**Tasks:**

1. Why did `up=0` fail to catch the problem in `region-c`, and what query helps fill that gap?
2. Separate evidence of **monitoring failure** from evidence of **service impact** in the given data.
3. Can we conclude the 99.85% global SLI represents the whole system? Why or why not?
4. Propose at least three independent checks to assess `region-c`'s true state.
5. Split responsibilities across service on-call, observability owner, and Incident Commander; state the decision given duplicate-charge risk.
6. Specify safe mitigation steps and incident closure criteria.
7. Write two postmortem action items and one recurring drill scenario.

### 18.2. Suggested Answers

**Question 1:** `up=0` matches only targets still present in service discovery whose scrapes fail. Two workers **vanished from discovery**, leaving no series to evaluate. Use an inventory expecting 4 targets and a rule counting live targets; `absent_over_time` for a specific target or expected series group helps only when exact selectors are known and **the whole group goes empty**. A single global `absent` query will miss 2/4 disappearing targets while 2 remain.

**Question 2:** Stale telemetry heartbeats and missing targets prove **loss of observability**. Failing synthetics (3/4), 90/3,000 failed reconciliation operations, and user tickets prove **active checkout impact**, after checking independence, cutoffs, and deduplication.

**Question 3:** No. With `region-c` missing substantial data without flagging `unknown`, a global SLI computed from remaining regions creates a false green. Report what is measured, what is unmeasured, and what independent sources show in `region-c`.

**Question 4:** External synthetics from outside networks, finalized domain outcomes/ledgers, partner and support updates, surviving backend logs/traces, CDN/gateway request counts, or client RUM. Pay attention to which sources share dependencies versus which are truly independent.

**Question 5:** Service on-call handles checkout, pending ops, retries, and callback mitigation. Observability owner checks collectors/discovery/ingest/rules/notifications. IC aligns impact, urgency, owners, and update cadence. Given double-charge risk, escalate per policy and halt unsafe retries immediately without waiting for complete metrics.

**Question 6:** Roll back configs or shift traffic per runbook after checking capacity, data state, and idempotency; drain pending ops via reconciliation. Close only once worker inventory and telemetry are complete, the ingest–query–alert–notification canary passes, checkout SLIs and synthetics stabilize, and stuck transactions are confirmed safe.

**Question 7:** Action item 1: expected-target inventory and regional missing-worker alerts with owners and tests. Action item 2: `UNKNOWN` states for under-sampled SLIs plus out-of-band watchdogs/telemetry canaries. Drill: simultaneously drop one region from discovery and inject callback timeouts on test accounts, testing whether impact is detected without relying on primary dashboards.

## 19. Sample Runbook: Lost Observability or Suspected Broken Alerting

```text
TRIGGER
- Dashboard missing data, stale data, or empty SLI
- Expected target / region / pipeline stopped emitting telemetry
- Exporter, collector, ingest, evaluation, routing, or notification failure
- External watchdog missed expected heartbeat
- Users/partners report errors while primary monitoring stays green

INITIAL RESPONSE
1. Record last-known-good timestamp and untrusted data scope.
2. Mark affected SLIs = UNKNOWN; never treat no-data as 0 errors.
3. Verify impact via synthetics, domain outcomes, support/partners.
4. Escalate if service impact or high risk exists; assign coordinator.
5. Isolate failure boundary: source -> scrape -> collector -> transport
   -> storage -> query -> rule -> routing -> page acknowledgment.
6. Check target inventory, up=0, expected series absent, heartbeats.
7. Check recent deploys, IAM, DNS, TLS, storage quotas, silences.
8. Assign monitoring owner and impact owner; keep timeline and evidence.

MITIGATION
9. Use out-of-band monitoring paths and backup paging channels.
10. Restore collector/config/network/ingestion via safe changes.
11. For user incidents: mitigate affected features independently.
12. Halt or narrow high-risk rollouts until trustworthy signals return.

RECOVERY
13. Verify expected targets, telemetry freshness, completeness.
14. Run canary ingest -> query -> rule -> notification -> receipt.
15. Verify user-journey SLIs and domain outcomes by cohort.
16. Inspect queues, DLQ, pending ops, dropped or delayed data.
17. Log visibility restored, impact ended, residual cleared separately.

AFTERWARD
18. Review missed alerts, false greens, data gaps, and lag.
19. Blameless postmortem; owned action items with acceptance criteria.
20. Drill isolated monitoring loss and simultaneous monitoring+service loss.
```

## 20. Operational Readiness Checklist

- [ ] Inventory lists critical services, exporters, targets, regions, and synthetics **expected to exist**.
- [ ] Alerts distinguish `up=0`, missing series, stale heartbeats, and legitimately zero traffic.
- [ ] SLI dashboards display freshness, sample counts, and **`UNKNOWN`** states instead of carrying stale values forward as healthy.
- [ ] Self-monitoring covers collectors, backlogs, drops/rejects, remote write/ingestion, rule evaluation, and notifications.
- [ ] External probes and domain outcomes cover critical user journeys.
- [ ] Watchdog / dead-man's switch uses a genuinely independent external receiver and backup contact path.
- [ ] End-to-end **source → collector → backend → rule → router → notification** has been tested.
- [ ] Routing/silence/inhibition rules and on-call schedules, secrets, certs, and permissions are tested.
- [ ] Primary monitoring and backup paths do not share every critical failure domain.
- [ ] Runbooks cover no-data, missing regions/targets, mislabeled data, broken dashboards, and undelivered alerts.
- [ ] Policies curb high-risk changes whenever observability is lost.
- [ ] Incident Command separates observability restoration from protecting user-facing services.
- [ ] Post-recovery audits reconcile **missing-data gaps**, backlogs, and undetermined SLO intervals.
- [ ] Incident closure verifies monitoring, user journeys, and residual effects—not just `/health` endpoints.
- [ ] Blameless postmortems assign owned actions improving expected inventory, canaries, watchdogs, and drills.

## 21. Key Takeaways

**Your monitoring system is a production system that must itself be monitored, tested, and backed up.** When data is missing, stale, missing a cohort, or alerts stop delivering, the honest conclusion is usually **"unknown,"** not "service healthy." Check telemetry *presence, freshness, and completeness*; monitor rule evaluation and notification delivery; and deploy watchdogs and out-of-band checks in independent failure domains. When service and monitoring fail together, Incident Command must restore visibility **in parallel** with mitigating user harm. Confirm recovery only once fresh measurements are trustworthy, alerts traverse the full path to humans, and business outcomes, stuck transactions, and data gaps are resolved or transparently tracked.
