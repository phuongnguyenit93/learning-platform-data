# Designing Actionable Alerts and Reducing Alert Fatigue in NoSQL

## 1. Opening Scenario: 2,000 Alerts and Nobody Knows What to Do

A Java ordering service uses MongoDB for orders, Redis for caching, Cassandra for events, and a CDC pipeline updating search read models. During a 10-minute network glitch, monitoring fires:

```text
09:01  CRITICAL mongo_connection_error pod-01
09:01  CRITICAL mongo_connection_error pod-02
09:01  CRITICAL mongo_connection_error pod-03
09:02  CRITICAL api_500_rate pod-01
09:02  CRITICAL api_500_rate pod-02
09:02  WARNING  redis_cache_miss_high pod-03
09:02  CRITICAL cdc_consumer_lag partition-00
09:02  CRITICAL cdc_consumer_lag partition-01
...
09:10  > 2,000 notifications across 30 pods
```

High notification volume does not prove good observability. On-call engineers cannot tell **which signal is the cause, which signals are downstream symptoms, who owns the incident, or what action to take first**. By the time they isolate the network issue, critical response minutes have been lost.

A cleaner alerting setup would emit:

```text
[PAGE] orders-write-path: write availability SLO burning rapidly
   affected: prod / ap-southeast / orders
   impact: 35% write attempts failing for 8 minutes
   suspects: MongoDB primary connectivity / node routing
   owner: Orders On-call
   runbook: /runbooks/orders-write-unavailable
   related: 19 child symptoms grouped under this incident
```

Not **every database error** deserves a 3 AM wake-up call. An urgent page is valuable only when the responder **needs to act promptly, can verify real impact, and has the authority and tools to mitigate**.

This lesson belongs to the **Observability and Diagnosis** chapter in the **NoSQL Database** module. It focuses on designing **actionable alerts**, routing to the right owner, and cutting noise and duplicate pages **without hiding independent outages or suppressing critical data-loss warnings**.

## 2. Learning Objectives

After this lesson, you should be able to:

1. Distinguish metrics, logs, traces, events, dashboards, and **alerts**.
2. Author alerts anchored on **user-impacting symptoms** rather than bare infrastructure thresholds alone.
3. Define **SLIs, SLOs, and error budgets** tailored to NoSQL flows: reads/writes, caching, replication, and CDC.
4. Classify **page-now, ticket, and informational** signals by impact, urgency, and actionability.
5. Pick appropriate evaluation expressions, time windows, thresholds, `for` durations, hysteresis, and low-traffic guards.
6. Design **grouping, deduplication, inhibition, routing, silences**, and causal correlation.
7. Keep high-cardinality values like `userId`, `orderId`, and raw keys out of metric and alert identity labels.
8. Include runbooks, owners, dashboards, queries, and safety guardrails inside every alert.
9. Apply NoSQL-specific alerting patterns for MongoDB elections, Redis evictions, Cassandra tombstones/compaction, DynamoDB throttling, CDC backlogs, and search index lag.
10. Test alert rules under failovers, telemetry outages, deployments, overlapping incidents, and recovery verification.

## 3. An Alert Is Not a Dashboard with a Siren

Seeing a single metric:

```text
mongodb_connections_current = 300
```

is merely an observation. Turning it into an alert requires answering:

- **Is 300 abnormal for this pool/server?** What are its cap and baseline?
- **Who is impacted?** Are request failures or pool wait queues climbing?
- **What happens if nobody acts for 10 minutes?**
- **Who owns it?** Database, application, networking, or platform?
- **What is step one?** Check pool leaks, slow queries, recent deploys, or scale?
- **If it resolves cleanly in a few seconds, should anyone be woken up?**

### Distinguishing Observability Tools

| Tool | Answers Well | Cannot Replace Alone |
|---|---|---|
| Metric | Magnitude, trend, rate, saturation | Per-request root cause |
| Log | Specific events/errors with structured context | Whether overall traffic meets SLO |
| Trace | Where a request spent/waited time across hops | System-wide SLO across all traffic |
| Dashboard | Exploring and correlating multiple signals | Deciding whether to wake on-call |
| Audit/event log | Who changed config, failed over, or migrated | Live customer impact state |
| Alert | When human or automated intervention is needed | Full diagnostic details |

**A strong dashboard can hold hundreds of charts. A healthy paging policy keeps a small, crisp set of actionable triggers.**

## 4. Defining an Actionable Alert

An actionable alert clearly provides:

```text
Condition    : Write success rate below SLO / error budget rapidly burning
Scope        : prod, region, service, tenant class (when justified)
Impact       : 24% writes failed for 5m
Severity     : page
Owner        : Orders on-call
Next action  : Check write route, driver pool, DB primary/topology, recent changes
Runbook      : Link with diagnosis, mitigation and rollback
Evidence     : Dashboard, logs/traces exemplar, query labels
Escalation   : If unresolved after policy-defined time
Resolution   : Recovery condition and closure behavior
```

### A Simple Litmus Test

Ask: *"If this fires at 02:00 AM, must and can the responder do something immediately?"* If the answer is **no**, it likely belongs as:

- A dashboard panel.
- A structured log or event timeline annotation.
- A daytime ticket with an owner and due date.
- Supporting context inside a higher-level incident.

Demoting low-urgency alerts is not ignoring issues; **changing the delivery channel** differs completely from deleting telemetry.

## 5. Alert on User Impact First, Infrastructure Signals Second

Compare two notifications:

> "Redis disk usage is 80%."

> "Cache read p99 tripled and origin fallback traffic is pushing DB write latency past SLO."

The second makes **impact** unmistakable. Still, an 80% storage metric remains vital if linear exhaustion forecasts filling the disk before daytime business hours.

### Two Complementary Alert Tiers

| Tier | Question | Examples |
|---|---|---|
| **Symptom / SLO** | Are users or critical pipelines visibly degraded right now? | Write error ratio, read p99, CDC freshness lag |
| **Cause / capacity** | What is driving—or about to drive—degradation? | Imminent disk exhaustion, pool waits, Redis evictions, replica lag |

Symptom alerts typically **page the owning service**. Cause/capacity signals drive **triage, preventive planning, and accurate escalation**—and capacity alerts can also page independently when imminent exhaustion demands action before user SLOs break.

### Never Equate HTTP Availability with All Data Guarantees

An API returning HTTP 200 while serving 30-minute-stale cache entries is a **freshness incident**. Broken CDC pipelines alongside healthy MongoDB writes mean search projections are drifting silently. Track **correctness and freshness contracts explicitly**.

## 6. SLIs, SLOs, and Error Budgets in NoSQL

An **SLI** (*Service Level Indicator*) measures service quality; an **SLO** (*Service Level Objective*) sets the target; the **error budget** defines tolerable unreliability.

### Example Read Availability SLI

\[
\mathrm{ReadSuccessRatio} =
\frac{\mathrm{successful\ valid\ reads}}
{\mathrm{eligible\ read\ requests}}
\]

Define "eligible" and "successful" unambiguously:

- Do caller 400 validation errors enter the denominator?
- Do deadline timeouts count as failures?
- Does returning another tenant's document count as a success? **Never rely on HTTP 200 alone.**
- Does a valid 404 count as API success?
- Does reading beyond allowed staleness from a lagging replica count as a valid read?

### Example Latency SLI

```text
99% successful order reads complete within 200 ms
```

Measure over properly bucketed histograms within clear scope. Expressing latency SLOs as "share of requests under a threshold" makes error budgets far easier to compute cleanly than mis-aggregated global p99 estimates.

### Example Freshness SLI

```text
99.9% committed order changes appear in search within 60 seconds
```

Measure end-to-end from source commit/revision to **search-visible**, not merely to Kafka consumer poll time.

### Error Budget

For a 99.9% 30-day availability SLO, the equivalent time budget under uniform load is:

\[
30\text{ days}\times(1-0.999)=0.03\text{ days}
=43.2\text{ minutes}
\]

This time equivalence holds **when every time slice carries equal request weight**. Request-based SLOs spend request-count error budgets rather than converting mechanically into minutes across diurnal peaks and troughs.

## 7. Burn Rate: Alerting When Error Budgets Drain Rapidly

At a 99.9% SLO, the allowable error ratio is:

\[
e_{\mathrm{budget}}=1-0.999=0.001
\]

If a 5-minute window suffers 1% errors:

\[
\mathrm{BurnRate} = \frac{0.01}{0.001}=10
\]

The budget is draining **10x faster than sustainable average** during that window.

### Why Burn Rate Beats a Flat 5xx Count

```text
Service A: 10 errors / 100 requests   = 10%
Service B: 10 errors / 100000 requests = 0.01%
```

Alerting on `"10 errors"` treats massive outage impact identically to tiny background noise. Ratios mirror user impact accurately, though low traffic causes sharp ratio swings—requiring **minimum volume guards** and matched windows.

### Multi-Window Burn-Rate Alerts

To filter brief blips, alerts can require **both a short and a longer window** to breach threshold; for example over a 30-day SLO:

- Fast burn: elevated burn across **5 minutes and 1 hour**.
- Slow burn: sustained burn across **30 minutes and 6 hours**.
- Route fast vs. slow burn to distinct channels matching urgency and response time.

Common multipliers like 14.4x or 6x are useful SRE benchmarks, **not rigid constants for every SLO**. Tune windows, multipliers, and ticket vs. page routing to your real budget, traffic volume, and history.

## 8. Define the Measurement Denominator Before Writing Thresholds

Saying `"timeout rate spiked"` is ambiguous if:

- One retried request timing out three times counts as three failed user requests.
- Cache hits bypass the DB yet remain inside DB attempt denominators.
- HTTP 200 responses wrap application-level error payloads.
- Heavy background exports share buckets with interactive API calls.
- Deliberate rate-limit 429s get lumped into database 5xx errors.

### Separating Metric Levels

| Metric | Intended Meaning |
|---|---|
| `http_requests_total` | Logical HTTP requests when cleanly instrumented |
| `db_attempts_total` | Every driver/handler dispatch to DB, including retries |
| `db_logical_operations_total` | Logical business DB operations |
| `db_retries_total` | Retry attempts labeled by bounded reason |
| `db_failures_total` | Failures by taxonomy class |
| `db_pool_wait_seconds` | Connection acquisition wait prior to DB dispatch |
| `db_command_duration_seconds` | Executed command duration per instrumentation boundary |

**Never divide attempt-level errors by logical request counts** if you want a coherent ratio. User-facing SLOs start from logical requests / business outcomes.

## 9. Multiple NoSQL Failure Modes Require Separate Signals

A cluster can report `"UP"` while business flows fail:

```text
Database TCP reachable?                  YES
Read requests successful?                YES
Write quorum available?                  NO
Critical orders fresh enough?            NO
Search read model caught up?             NO
CDC consumer offset advancing?           YES
User can complete checkout?              NO
```

Dimensions worth measuring:

1. **Availability:** can clients run valid reads and writes?
2. **Latency:** are p95/p99 exceeding budgets?
3. **Durability / acknowledgment:** are write concerns, quorums, and commits satisfied?
4. **Freshness:** are replicas or derived views lagging past contracts?
5. **Correctness:** checksums, reconciliation parity, and invariant assertions.
6. **Capacity:** disk, memory, IOPS, pool saturation, and throttling.
7. **Recoverability:** backups/PITR and replication/rebuild readiness.

Green CPU dashboards guarantee none of the other dimensions.

## 10. Setting Severity Around Actionability

Illustrative severity policy:

| Level | Criteria | Recipients | Expectation |
|---|---|---|---|
| **P1 / Page** | Major ongoing impact needing immediate action | On-call + escalation | Acknowledge and triage at once |
| **P2 / Page** | Critical path rapidly degrading or resource near exhaustion soon | Owning on-call | Intervene before severe SLO breach |
| **P3 / Ticket** | Issue safely handled during work hours | Team backlog | Tracked owner and resolution SLA |
| **Informational** | Noteworthy change/event needing no intervention | Event timeline / dashboard | Correlation aid, never wakes anyone |

This is an **illustrative policy**, not a universal standard. Some teams score SEV1/SEV2 by blast radius or use an impact × urgency matrix.

### Guiding Rule

**Severity follows impact and required response time**, not how dramatic a metric sounds. `"Disk 80%"` belongs in a ticket; `"disk forecast full in 5 minutes leaving zero compaction headroom"` merits a page.

## 11. Alert Titles: Say More Than "High Redis Memory"

Compare:

**Unhelpful:**

```text
ALERT: Redis memory high
```

**Actionable:**

```text
[P2] prod/checkout: Redis eviction rate rising while
cache hit ratio falls; MongoDB read p99 above 400 ms

Impact: checkout reads degraded
Owner: checkout-oncall
Runbook: /runbooks/cache-eviction
Dashboard: /dashboards/checkout-cache
```

Good titles state **what is affected**, the **key symptom**, and the **brief scope**. Keep lengthy diagnostic payloads in annotations and runbooks rather than cramming paragraphs into alert subjects.

### Essential Alert Fields

- Stable alert name/ID.
- Service/system and environment.
- Cluster/region/shard scope where relevant.
- Severity, owning team, and escalation policy.
- Action-oriented summary and description.
- Dashboard links, runbook link, and deploy/change timeline hints.
- Threshold, observed value, and evaluation window.
- Correlation key or incident ID if generated.
- Sensitive tokens/PII strictly redacted.

## 12. Clear Ownership Makes Alerts Useful

An unowned `"Cassandra compaction backlog high"` bounces across teams:

```text
App team:  "DB team has to look at it"
DB team:   "App's new query caused the load"
Platform:  "Host metrics are all green"
```

### Clarifying Ownership

| Signal Type | Illustrative First Responder | Supporting Teams |
|---|---|---|
| Orders write SLO | Orders on-call | DBA / SRE |
| MongoDB primary unavailable | Database platform on-call | Orders / infra |
| Degraded Redis cache dependency | Cache platform or owning service per contract | App team |
| Cassandra disk/compaction saturation | Cassandra platform | Ingest owners |
| DynamoDB write throttles | Table / workload owner | Cloud platform |
| CDC backlog and stale search | Pipeline / search owner | Source DB owners |
| Backup verification failure | Data protection owner | DBA / security |

These mappings are illustrative; **true owners must live in the service catalog or incident policy** and stay updated as teams reorganize.

### Orphan Alerts

If no owner exists yet, never leave silent blind spots—establish ownership and routing before promoting any rule to a paging channel.

## 13. Runbooks Are Part of the Alert Contract

A solid runbook answers:

1. **What is this signal?** PromQL/query, labels, telemetry source.
2. **When does it fire?** Thresholds, windows, common false-positive traps.
3. **What is the business impact?** Endpoints, tenants, consistency/freshness impact.
4. **How to verify?** Dashboards, queries, logs, traces, safe probes.
5. **Common causes?** Disk, topology, recent deploys, quotas, missing indexes.
6. **How to mitigate safely?** Rate limits, approved fallbacks, rollbacks, controlled failovers.
7. **What must NOT be done?** Deleting data, cluster-wide `FLUSHALL`, dropping durability just to force latency green.
8. **When to escalate?** Time bounds, widening symptoms, missing privileges.
9. **What proves recovery?** Stable SLOs, drained backlogs, verified data/replica parity.
10. **Post-incident follow-up?** Root-cause tickets, alert tuning, postmortem.

### Runbooks Must Work Even When Control Planes Fail

If dashboards or SSO depend on the very infrastructure failing, runbooks relying exclusively on dashboard screenshots stall. Keep fallback access instructions, safe CLI read commands, out-of-band communication channels, and audited break-glass paths.

## 14. Evaluation Windows and Pending Durations

Metrics spike briefly during 3-second GC pauses, quick elections, or short batches. Instant alerts:

```text
query latency > 300ms for one sample => PAGE
```

flood channels with false positives.

### Sustained Conditions

```text
latency p99 > threshold for 5 minutes
```

or multi-window burn rates smooth transient spikes cleanly. Conversely, if a checkout endpoint stops succeeding outright, waiting too long delays recovery needlessly.

### Balancing Sensitivity

- **Critical user-facing SLOs:** fast detection when burn rate is severe.
- **Capacity warnings:** longer windows and consumption forecasts rather than twitchy point thresholds.
- **Routine brief failovers/elections:** wait past normal driver recovery windows.
- **Data corruption / security breaches:** page immediately off a single high-confidence signal.

**Never slap `for: 5m` mechanically onto every signal** without weighing the cost of delay.

## 15. Hysteresis, Debouncing, and Flapping

When a metric oscillates right across a flat line:

```text
Time:    00 01 02 03 04 05 06
Value:   79 81 79 82 78 81 79
Alarm threshold: 80
```

every crossing triggers noisy `FIRING` / `RESOLVED` ping-pong.

### Hysteresis

Example:

```text
Enter alert: usage > 85% for 10m
Resolve:     usage < 75% for 15m
```

Separate enter and resolve thresholds curb flapping. Implement hysteresis via recording/rule logic or stateful alert engines—noting Prometheus Alertmanager itself does not expose one built-in `resolveThreshold` field across all rules.

### Debouncing

Require conditions to persist continuously via Prometheus `for`, and where supported by your stack version use mechanisms like `keep_firing_for` to keep transient metric blips from resolving alerts prematurely.

### Never Hide Genuine Recurrences

Once an alert resolves cleanly and **a fresh outage begins afterward**, it must page again reliably. Anti-flap controls must never silence alerts permanently.

## 16. Low Traffic: Error Ratios Mislead Easily

With 1 request over 5 minutes that happens to fail:

\[
\mathrm{errorRatio}=1/1=100\%
\]

That single failure might be real or a stray client flake—often insufficient alone to wake an engineer unless critical probes say otherwise.

### Minimum-Volume Guards

Combine ratios with traffic floors:

```text
errorRatio(5m) > 2%
AND requests(5m) >= 100
```

Crucial caveat: during a **total blackout where routing breaks and `requests = 0`**, the volume guard hides the outage! Pair low-traffic guards with **synthetic canary probes** or missing-expected-traffic alerts.

### `rate()` vs. `increase()`

Prometheus `rate()` smooths counters across scrapes and handles resets; `increase()` estimates total increments over the range window. At low volume, inspect both **raw error counts** and **ratios** rather than trusting noisy fractions alone.

### Over-Segmented Alerts

Per-tenant alerts for tiny customers flip between 0% and 100%. Aggregate by service, region, or tenant tier for alerts while retaining mechanisms (such as top-N tiering or trace logs) to detect **single giant tenants failing** without exploding metric cardinality.

## 17. Three Questions Before Suppressing Notifications

An alert flood usually stems from three distinct sources:

1. **One alert repeating:** identical target and condition paging repeatedly while already active.
2. **Many alerts from one root incident:** one broken DB cluster triggering connection errors across 100 pods.
3. **Independent outages overlapping:** Region A losing networking while Region B runs out of disk.

Handle each differently:

| Scenario | Right Mechanism | Risk If Misapplied |
|---|---|---|
| One alert repeating | Deduplication + repeat intervals | Repeated wake-up spam |
| Many symptoms of one incident | Scoped grouping / correlation / inhibition | Notification floods |
| Independent incidents | Keep separate incidents/pages | Over-grouping masks unrelated breaks |

**The goal is never fewer pages at any cost.** The goal is ensuring **every page carries new information or demands a new action** without missing real failures.

## 18. Deduplication: One Active Instance Per Alert Identity

Alerts are keyed by their **identifying label set**:

```text
alertname  = OrdersWriteSLOBurn
service    = orders
environment= prod
region     = ap-southeast
severity   = critical
```

Subsequent evaluations matching the same label set stay attached to the **same open alert instance** rather than firing brand-new pages every scrape cycle.

### Keep Identity Labels Stable

Never place volatile metrics inside **identifying labels**:

```text
current_latency=487ms
error_count=172
timestamp=2026-11-14T10:01:23Z
request_id=...
```

Changing label values every minute creates **brand-new alert instances**, resets `for` timers, and breaks deduplication.

### Labels vs. Annotations

| Keep in Stable Labels | Put in Annotations / Context |
|---|---|
| `service=orders` | `observed_error_ratio=8.2%` |
| `environment=prod` | `runbook_url=...` |
| `region=...` | `diagnostic_query=...` |
| `cluster=orders-mongo` | `observed_pool_wait=...` |
| `severity=critical` | `first_observed_time=...` |

Dynamic values belong in **annotations**, dashboards, and logs—still keeping alert notification update policies bounded so volatile annotations do not spam edits either.

### Watch Out for Severity Label Fingerprints

Many alert routers compute fingerprints across *all* labels. Escalating `severity=warning` to `severity=critical` produces a second fingerprint/instance; correlation rules should recognize **severity escalation on the same incident** rather than treating it as two separate bugs.

## 19. Grouping: Combining Child Alerts Into One Clear Notice

When 30 pods emit connection errors simultaneously:

```text
MongoClientConnectionErrors{service=orders,pod=app-01}
MongoClientConnectionErrors{service=orders,pod=app-02}
...
MongoClientConnectionErrors{service=orders,pod=app-30}
```

Grouping by:

```text
environment + service + region + incident class
```

delivers **one crisp notification**:

```text
orders/prod/ap-southeast: 30 pods affected by DB connection errors
```

### Never Group Too Broadly

```text
group_by: [environment]
```

lumps together:

- MongoDB primary unavailable in Orders.
- Redis evictions in Recommendations.
- Cassandra full disks in Analytics.

into one unreadable giant digest with tangled owners.

### Never Group Too Narrowly

```text
group_by: [alertname, pod, container, endpoint, shard, tenantId]
```

splits almost every pod or key into its own notification—solving zero spam.

### Selecting Group Keys

Group signals that **the same responder handles within one workflow**, keeping distinct owners and independent failure domains apart.

Starting baseline:

```text
group_by = [service, environment, region, alertname]
```

Cluster-wide outages sharing one database owner can group on `cluster` rather than `pod`.

## 20. Inhibition: Quieting Downstream Symptoms When Cause Is Active

Dependency cascade:

```text
MongoDB primary unavailable
    |
    +--> Mongo connection errors on 30 pods
    |
    +--> Orders write 5xx / latency
    |
    +--> CDC source read failures
```

Once the root-cause alert fires reliably, you can **suppress separate notifications for low-level child warnings** linked to that same cluster incident.

### Safe Inhibition Guidelines

- Inhibit **downstream child warnings matching exact scope and confident causality**.
- **Never auto-inhibit user-facing SLO pages** if they are the sole alert notifying the service owner.
- Never suppress alerts across unrelated regions or clusters.
- Trigger inhibition only when the source alert is actively firing reliably.
- Re-surface lingering child alerts automatically if the root resolves while children stay broken.
- Keep suppressed alerts visible on timelines/dashboards for forensic clarity.

### Sensible Example

`MongoPrimaryUnavailable` in `prod/cluster-A` cleanly inhibits warning-level `MongoClientConnectionErrors` on `cluster-A`. It must **never** inhibit `OrdersDataDivergenceDetected` or `CriticalBackupFailed` just for sharing `cluster-A`—those carry independent safety risk.

### Beware Missing Labels in Equality Matchers

Some alert routers treat two *missing* labels as equal. Using `equal: [cluster]` when both rules omit `cluster` can accidentally silence cluster-wide rules globally. Ensure rules **always emit required matcher labels**.

## 21. Silences and Maintenance: Bounded Muting, Never Blind Deletion

Planned maintenance such as replacing a replica node calls for a **tightly scoped silence**:

```text
Scope      prod / cluster-A / node-03
Reason     planned node replacement
Owner      DBA on-call
Start      approved maintenance window
End        bounded expiration
Ticket     change-123
```

### Good Silences

- Carry an owner, change ticket, and strict expiration timestamp.
- Match narrowly by service, cluster, node, and specific alert name.
- Do not blindly silence user-facing SLOs if live customers remain vulnerable.
- Remain inspectable inside incident tooling.
- Require post-maintenance checks on data parity, replication, and headroom.

### Dangerous Silences

```text
environment=prod, severity=critical, duration=30 days
```

effectively disables production alerting. Never silence alerts just to make dashboards look green or sweep lingering problems under the rug.

### Acknowledge vs. Silence vs. Resolve

- **Acknowledge:** responder saw the page and owns triage.
- **Silence:** temporarily suppress notifications for a narrow scope/window.
- **Inhibit:** conditionally suppress noisy child notices while a parent root alert fires.
- **Resolved:** rule expression cleared back to healthy.
- **Closed incident:** human confirmation that recovery, backlogs, and correctness finished—not identical to metric resolution.

Never treat an acknowledgment as permission to discard subsequent escalation paths indefinitely.

## 22. Routing: Sending Signals to the Right Team and Channel

```text
Alert firing
      |
      v
Match service/environment/severity
      |
      +--> Production critical -> On-call pager
      |
      +--> Production warning -> Team ticket/channel
      |
      +--> Staging issues     -> Dev environment channel
      |
      +--> Information        -> Event timeline only
```

### Route by Service Ownership

Never dump every alert into a giant `#database-alerts` catch-all forcing responders to guess ownership. Map explicitly:

```text
service ownership -> response team -> escalation policy
```

Both service owners and DBAs may need visibility during major DB incidents, yet keep **one clear first responder / incident commander** to prevent diffusion of responsibility.

### Handling Ownership Transfers

Whenever services move between teams, migrate alert routing and runbooks alongside code ownership. Paging an old team reflects **service-catalog drift** that should be tracked and fixed as operational debt.

## 23. Prometheus Alertmanager: Grouping and Inhibition Example

**Illustrative** Alertmanager config. Replace placeholder receivers, URLs, and labels with authenticated production secrets and schema before deploying.

```yaml
route:
  receiver: team-ticket
  group_by:
    - alertname
    - service
    - environment
    - region
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - environment="prod"
        - severity="critical"
      receiver: service-pager
      group_wait: 10s
      repeat_interval: 2h

receivers:
  - name: service-pager
    webhook_configs:
      - url: "https://pager.internal.invalid/alerts"
        send_resolved: true
  - name: team-ticket
    webhook_configs:
      - url: "https://tickets.internal.invalid/alerts"
        send_resolved: true

inhibit_rules:
  - source_matchers:
      - alertname="MongoPrimaryUnavailable"
      - severity="critical"
    target_matchers:
      - alertname="MongoClientConnectionErrors"
      - severity="warning"
    equal:
      - environment
      - cluster
```

`.invalid` URLs are intentional non-routable placeholders. Real setups require valid webhook auth, managed secrets, retry controls, and integrated escalation tools.

### Three Timing Parameters

- `group_wait`: brief initial wait when a new group opens so sibling alerts coalesce before first send.
- `group_interval`: minimum spacing between notifications updating an **already open group**.
- `repeat_interval`: re-notification spacing if an alert stays firing persistently.

Avoid huge `group_wait` delays on P1 user outages—saving one notification isn't worth minutes of silent write failures.

### Keep `pod` Out of Receiver Routing Keys

Keep `pod`/`instance` labels on metrics/traces for debugging, while routing/grouping at the **actionable ownership boundary**. Summarize affected pod counts in notifications with links to drill-down lists rather than blasting 30 stack traces in chat.

### Caveats in the Example

Inhibition above suppresses only one specific warning child rule—**never** critical SLO pages. Normalize labels so `cluster` never goes missing and causes accidental global suppression.

## 24. PromQL: Alerting on Business Operations Rather Than CPU Alone

Suppose a Java service exports:

```text
nosql_business_operations_total{
  service="orders",
  environment="prod",
  operation="write",
  outcome="success|error"
}
```

5-minute logical write error ratio:

```promql
sum by (service, environment) (
  rate(nosql_business_operations_total{
    service="orders",
    environment="prod",
    operation="write",
    outcome="error"
  }[5m])
)
/
clamp_min(
  sum by (service, environment) (
    rate(nosql_business_operations_total{
      service="orders",
      environment="prod",
      operation="write"
    }[5m])
  ),
  1e-9
)
```

Ensure consistent instrumentation: `success`/`error` counters must reflect **completed logical business operations**, not raw driver retry attempts.

### Adding a Minimum-Volume Guard

```promql
(
  sum by (service, environment) (
    rate(nosql_business_operations_total{
      service="orders", environment="prod",
      operation="write", outcome="error"
    }[5m])
  )
  /
  clamp_min(
    sum by (service, environment) (
      rate(nosql_business_operations_total{
        service="orders", environment="prod",
        operation="write"
      }[5m])
    ),
    1e-9
  )
) > 0.02
and
sum by (service, environment) (
  increase(nosql_business_operations_total{
    service="orders", environment="prod",
    operation="write"
  }[5m])
) >= 100
```

**2% and 100 requests are illustrative numbers**, not universal SLO defaults. Cover zero-traffic blackouts separately via expected-traffic alerts or synthetic blackbox probes.

## 25. PromQL: Computing Latency Semantically from Histograms

Given `nosql_operation_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.99,
  sum by (le, service, environment) (
    rate(nosql_operation_duration_seconds_bucket{
      service="orders",
      environment="prod",
      operation="write"
    }[5m])
  )
)
```

Applies to **classic histograms** carrying `le` buckets with consistent boundary alignment (native histograms use distinct syntax). Outputs are **interpolated quantile estimates**, not exact per-request rank percentiles. For threshold SLOs like "99% under 200 ms," dividing the `le="0.2"` bucket rate by total count measures budget compliance directly.

### Why Never Average Per-Pod p99s?

Averaging each pod's individual p99 **does not equal traffic-weighted service p99**. Always aggregate `le` histogram buckets across pods first before calling `histogram_quantile()`, or use supported native distribution merging.

### Measure Beyond Raw DB Time

Slow endpoints often stem from **pool waits**, serialization, retries, or external calls. Track across layers:

```text
HTTP end-to-end latency
  + connection pool wait
  + DB command execution
  + network/driver response
  + business processing
```

`"DB p99 is low while HTTP p99 is high"` directs diagnosis **upstream of the database** rather than scaling DB nodes unnecessarily.

## 26. Burn-Rate PromQL: Dual Windows to Dampen Spikes

Using pre-computed recording rules:

```text
orders:write_error_ratio:rate5m
orders:write_error_ratio:rate1h
```

against a 99.9% availability SLO:

```promql
(
  orders:write_error_ratio:rate5m > (14.4 * 0.001)
)
and on (service, environment)
(
  orders:write_error_ratio:rate1h > (14.4 * 0.001)
)
```

This illustrates **fast burn** for one specific SLI/SLO. Recording rules must share matching identifying labels and enough sample volume; add low-volume guards alongside independent blackbox/no-data monitoring.

### Why Require Both Windows?

The short window speeds detection; the longer window filters short 30-second blips. Requiring both can slightly delay tiny ultra-intense blackouts—validate against historical outages and SLO budgets.

### Availability Burn Rate Misses Silent Data Loss

If 100% of HTTP calls return 200 yet CDC drops critical change events, HTTP error ratios read zero. Pair availability SLOs with **data reconciliation and invariant alerts**.

## 27. PromQL Alert Rules with Actionable Annotations

Illustrative rule structure:

```yaml
groups:
  - name: orders-nosql-slo
    interval: 30s
    rules:
      - alert: OrdersWriteErrorRatioHigh
        expr: |
          (
            sum by (service, environment) (
              rate(nosql_business_operations_total{
                service="orders",
                environment="prod",
                operation="write",
                outcome="error"
              }[5m])
            )
            /
            clamp_min(
              sum by (service, environment) (
                rate(nosql_business_operations_total{
                  service="orders",
                  environment="prod",
                  operation="write"
                }[5m])
              ),
              1e-9
            )
          ) > 0.02
        for: 5m
        labels:
          severity: critical
          team: orders
          service: orders
          environment: prod
        annotations:
          summary: "Order writes are failing above threshold"
          description: "Validate write SLO impact and database path"
          runbook_url: "https://runbooks.internal.invalid/orders-write"
```

This is a **sample template** using synthetic metric names and placeholder `.invalid` URLs. Production deployments need volume guards, calibrated thresholds, verified instrumentation, rule unit tests, and wired routing.

### Annotations Are Not a Full Runbook

A broken link or vague `"check database"` wastes precious incident minutes. Real runbooks include concrete safe verification commands, expected readings, safety bans, escalation rules, and explicit owners.

## 28. High-Cardinality Labels Inflate Both Cost and Alert Noise

Anti-pattern:

```text
nosql_timeout_total{
  tenantId="T001",
  userId="U123456",
  orderId="O998877",
  queryHash="a-different-value-for-every-request",
  pod="..."
}
```

Unique users/orders explode time-series counts into millions, bogging down scraping, storage, and queries.

### Label Hygiene Matrix

| Usually Safe | Require Governance | Keep Out of Metric Labels |
|---|---|---|
| `environment` | `region`/`cluster` | raw `orderId` |
| `service` | bounded workload class | email addresses |
| `operation` | bounded shard/replica | `sessionId` |
| `status`/error category | tenant tier | `requestId` |
| database role | governed top-N tenants | raw cache keys |
| version family | normalized route template | raw query text with PII |

Even "safe" labels explode if unnormalized—for example putting raw URLs with embedded IDs instead of route templates.

### Use Traces and Logs for Per-Request Forensics

Put individual `requestId`s inside **structured logs and trace exemplars** rather than spawning fresh Prometheus time series per request.

### Impact on Alert Deduplication

When alert identity labels carry shifting values like `tenantId`, `podId`, or `requestId`, notification storms amplify wildly even for one shared root cause.

## 29. Missing Metrics Are Not Zero

Suppose an exporter crashes:

```text
DB metric replication_lag_seconds no longer scraped
```

Never interpret this as:

```text
replication_lag_seconds = 0 (healthy)
```

PromQL returns an **empty vector**, keeping `lag > 60` silent even while telemetry broke due to crashed exporters, lost DB permissions, scrape timeouts, or renamed metrics.

### Monitoring Your Observability Pipeline

Track:
- Target `up` health for exporters (where applicable).
- Exporter scrape duration and errors.
- Active time-series counts and staleness.
- `absent()` checks on expected core business signals.
- Independent synthetic probes.
- Prometheus/Alertmanager/storage health.
- Webhook/notification delivery confirmations.

### Two Distinct Alert Layers

```text
Database replication lag high -> data path might be unhealthy
Database replication metrics absent -> visibility lost
```

These mean totally different things; neither should resolve quietly simply because an exporter died.

### What About Zero Organic Traffic?

When zero legitimate requests arrive, `rate()` becomes zero or sparse. Distinguish **quiet hours**, **upstream routing outages**, and **broken instrumentation** using external signals and canaries.

## 30. Telemetry Outages: Never Let Dashboards Turn Falsely Green

Consider the dependency chain:

```text
Prometheus scrape -> exporter -> NoSQL cluster
```

If slow DB queries stall the exporter, telemetry stalls and metrics vanish or freeze.

### Avoid Dangerous Fallbacks on Critical Signals

```promql
some_critical_metric or vector(0)
```

While occasionally handy for optional counters, applying `or vector(0)` blindly to **critical health metrics** masks blind spots as `"0 errors / 0 lag — totally healthy!"`

### Independent Observability Verification

- Run external synthetic read/write probes decoupled from app metrics.
- Monitor the monitoring stack from outside itself.
- Test notification webhooks continuously.
- Measure telemetry ingestion lag.
- Distinguish missing, stale, and true zero cleanly.

### Dead-Man's Switches

If Alertmanager itself goes down, it cannot page about its own outage. Pair critical alerting pipelines with an **external heartbeat / dead-man's switch** commensurate with criticality.

## 31. Dependency Graphs and Incident Correlation

Failure propagation:

```text
                 Network routing issue
                       |
             +---------+----------+
             |                    |
     MongoDB connection      Redis timeout
             |                    |
        Orders write 5xx     Cache misses
             |                    |
             +-----Checkout p99--+
```

Correlation signals:
- **Topology:** which MongoDB/Redis clusters each service depends on.
- **Time:** alerts firing within close proximity.
- **Scope:** shared region, AZ, cluster, or tenant tier.
- **Recent changes:** deploys, configs, failovers, maintenance.
- **Traces:** failing spans converging on the same downstream wait.
- **Impact:** correlated user journeys failing simultaneously.

### Correlation Does Not Guarantee Shared Causation

Two alerts firing at 09:01 **need not share one root cause**; heavy compaction can overlap an unrelated network glitch. Never swallow independent failures based solely on timestamps.

### Express Root-Cause Confidence Explicitly

```text
Suspected root cause: network route to cluster A
Confidence: medium
Evidence: 30 pods timeout to same endpoint; DB process health OK
```

Attach child alerts cleanly once verified. While uncertain, keep **SLO-critical symptom alerts visible** to guard against false suppression.

## 32. Multi-Region and Multi-AZ: Cut Noise Without Losing Blast Radius

A multi-zone NoSQL footprint:

```text
Region A / AZ-1
Region A / AZ-2
Region B / AZ-1
```

If an outage hits only `Region A / AZ-1` yet alerts group globally under `service=orders`, notifications hide **which zone needs failover or which regional users hurt**.

### Local vs. Global Views

**Local signal:**

```text
OrdersWriteErrorRate{region=A, az=1}
```

**Global summary:**

```text
OrdersGlobalAvailabilitySLO
```

Global SLOs measure total experience while regional metrics pinpoint localized breaks. When Region B serves 100x Region A's traffic, global averages **completely hide a 100% outage in Region A**.

### Paging Strategy

- Page user-facing owners whenever critical regional SLOs breach.
- Group node/pod alerts within the same cluster/region.
- Escalate underlying platform/infra teams with matched cluster evidence.
- Keep separate regions in separate incidents when root causes diverge.

## 33. MongoDB: Primary Elections and Write Availability

Replica sets run elections during node failovers. Driver topology discovery, retryable writes, and read preferences determine real user downtime.

### Do Not Page on Brief Healthy Elections

```text
09:00:00 primary stepdown
09:00:05 new primary elected
09:00:08 writes resume
```

If SLO budgets absorb brief blips and retryable writes succeed cleanly, log elections as **timeline annotations** instead of paging DBAs every failover.

### Actionable Write-Availability Alert

```text
OrdersWriteAvailabilityDegraded
Condition: user-facing writes exceed allowed failure budget
Scope: prod/orders/cluster-A
Evidence:
  - no writable primary / election repeated
  - majority write errors or timeouts
  - application retry and pool waits rising
Next:
  - inspect topology and recent failover
  - verify quorum and primary eligibility
  - check client driver discovery/retry behavior
```

### Never Watch Election Counts Alone

Some elections pass with zero user failures thanks to clean retries; conversely, broken app DNS/routing stops writes even while the primary is rock solid. Cross-check SLO symptoms, topology health, and client error breakdowns.

### Unknown Write Outcomes

Write timeouts never guarantee aborted writes. Runbooks must never blindly suggest `"retry every failed order"` without idempotency—require **idempotency ledger / transaction state reconciliation**.

## 34. MongoDB: Replication Lag and Read Preferences

A secondary replica lags by 45 seconds:

```text
Primary order revision 10
Secondary order revision 8
Reader configured secondaryPreferred
```

For historical analytics tolerating minutes of lag, 45 seconds is harmless. For interactive order views promising 5-second freshness, it is a live incident.

### Workload-Aware Thresholds

Never page unconditionally on `replication_lag_seconds > 10` without knowing which reads tolerate what staleness.

Monitor:
- **Data freshness SLO:** do read preferences meet workload freshness bounds?
- **Replication trend:** is lag still climbing or draining cleanly?
- **Oplog capacity:** does the primary oplog hold enough headroom for lagging followers?
- **Topology risk:** quorum exposure, missing secondaries, or rollback risks?

### Metric Semantics Caveats

Lag derived from operation timestamps behaves awkwardly during very idle write periods, and tools compute lag vs. last-applied differently across versions. Understand **exact metric provenance and low-write edge cases** before assuming identical semantics everywhere.

### Correlation

During active elections, related cluster lag warnings may correlate under one incident. Yet a replica lagging **before** an election started may signal independent disk/network trouble requiring its own triage.

## 35. MongoDB: Connection Pool Exhaustion

Numbers:

```text
Pool max connections = 100
Connections in use   = 100
Wait queue           = 500 requests
Pool acquire p99     = 2 seconds
HTTP read p99        = 3 seconds
```

**Saturation** directly creates caller queuing.

### Never Page Merely on `"Pool Usage 100%"`

Briefly filling a pool for 200 ms during a micro-burst is normal. Hundreds of queued requests, rising checkout timeouts, and breached API SLOs demand action.

### Runbook

1. Confirm the app isn't spawning redundant `MongoClient` pools.
2. Check active vs. idle sockets and acquisition wait histograms.
3. Hunt unclosed cursors or long-running open transactions.
4. Check slow queries, missing indexes, locks, and server saturation.
5. Check recent deploys bumping app concurrency or retry limits.
6. Throttle or shed excess ingress temporarily if queues explode.
7. Raise `maxPoolSize` only after verifying server capacity and root cause.

### Never Alert Per Socket

Failures across 100 pooled sockets represent one cluster/route incident. Group by service/cluster while retaining socket telemetry as diagnostic evidence.

## 36. Redis: Memory, Eviction, and Cache Effectiveness

Redis caches evict keys per `maxmemory` policies. Approaching limits:

```text
used_memory increases
evicted_keys increases
cache_hit_ratio decreases
MongoDB read traffic increases
checkout p99 increases
```

**Actionable** alerts tie memory pressure and eviction spikes directly to downstream origin load and SLO degradation.

### Eviction Is Not Always an Outage

Caches are *built* to evict cold entries, whereas Redis holding durable queues or locks suffers catastrophic data loss under eviction. **Differentiate alerts by Redis role**:

| Redis Role | What to Measure |
|---|---|
| Cache with DB fallback | Hit ratio, origin fallback load, p99, evictions |
| Session store | Session misses/expirations/errors, user impact |
| Redis Streams | Pending entries, consumer lag, trim retention, durability |
| Rate limits / locks | Correctness invariants, lock availability, latency |
| Durable-like operational state | Persistence/replication/failover compliance and loss risk |

### Separating Root Indicators from Symptom Pages

`RedisEvictionsHigh` makes a solid warning/diagnostic; `CheckoutReadSLOBurn` is the urgent page. If evictions climb while hit ratios, origin latency, and memory headroom hold steady, plan capacity cleanly during work hours.

### Redis Fragmentation

Divergence between `used_memory_rss` and `used_memory` reflects allocator behavior, client buffers, replica copy-on-write, or accounting. Never jump straight to "memory leak—restart prod Redis!" without verifying version-specific allocator metrics.

## 37. Redis: Cache Stampedes Overloading Origin NoSQL

When millions of keys hit TTL simultaneously:

```text
Cache hit ratio drops
   |
   v
Many misses to MongoDB
   |
   v
Pool wait rises
   |
   v
Read timeout retries
   |
   v
Even more database load
```

Avoid firing 100 separate pages across pods for cache misses, pool waits, and DB timeouts—while never assuming cache misses alone prove the primary root cause. Instead:

- Group along request path and region.
- Page service owners via `CheckoutReadSLOBurn`.
- Attach `CacheHitRatioDrop`, `DbPoolWaitHigh`, and recent TTL/config edits to the incident context.
- Inhibit low-level child warnings **once cause and scope match**.

### Safe Remediation

Check synchronized TTLs, evictions, cache-key prefix deploys, Redis connectivity, bounded origin fallback, single-flight coalescing, or stale-while-revalidate where freshness rules permit. Never run `FLUSHALL` mid-stampede.

### Track Trade-Offs of Mitigations

Turning on rate limits or stale fallbacks may drop error rates while degrading **freshness or correctness**. Show those trade-offs on dashboards before declaring full recovery.

## 38. Cassandra: Compaction, Tombstones, and Read p99

Cassandra-specific dynamics:

- Compaction queues and SSTable read amplification.
- Tombstones forcing reads to scan deleted markers.
- Large or hot partitions.
- Pending compactions saturating disk I/O.
- Coordinator read/write timeouts.
- Unavailable replicas failing consistency levels.

### Contextual Alert Example

```text
CassandraReadP99Degraded
  Read p99 > agreed SLO for 15 minutes
  Rows scanned per result and tombstone warnings rising
  Affected: analytics report reads
  Owner: analytics + Cassandra on-call
```

Never page blindly on `pending compactions > 100` without baseline, write throughput, and disk/memory pressure context. Temporary pending spikes are normal; **unbounded multi-hour growth alongside shrinking disk headroom** warrants early intervention.

### Consistency Levels

`LOCAL_QUORUM` tolerates single-node failures differently than `ONE` or `ALL`. If one node drops while quorums and user SLOs stay green, notify infra/DBA without falsely paging upstream apps. Once replica losses break required quorums, page affected owners immediately.

### Hazard: Triggering Uncontrolled Repairs or Compactions

Runbooks must never tell on-call to "run full cluster repair right now" during high p99—repairs and major compactions burn massive disk and network I/O. Check version rules, cluster health, disk headroom, and off-peak windows with DBA guidance.

## 39. Cassandra: Disk Headroom and Recovery Exposure

Current node disk usage:

```text
Node A: 78%
Node B: 82%
Node C: 94%
```

When Node C hits 94% and compaction needs temporary working space, risk exceeds what static single thresholds capture.

### Trend-Based Capacity Signals

- Free bytes and burn rate.
- Workload growth forecast.
- Compaction debt and space amplification.
- Replica placement and redundancy.
- Space needed for repairs and snapshots.
- Estimated time-to-full with confidence bounds.

### Exhaustion Forecast

With 50 GiB free shrinking at 10 GiB/h, simple linear time-to-full is:

\[
T_{\mathrm{exhaust}}\approx 50/10=5\text{ hours}
\]

**Linear extrapolation** breaks whenever write bursts or compaction swings occur. Smooth across multiple windows with minimum sample checks so a 2-minute compaction spike never triggers bogus emergency pages.

### Actionable Preventive Page

`DiskCapacityExhaustionImminent` fires when projected time-to-full falls below hardware-expansion lead time, threatening compaction or writes—warranting a legitimate preventive page even while live API SLOs look green.

## 40. DynamoDB: Throttling and Hot Partitions

DynamoDB throttles requests under table/index capacity caps or hot partition limits; SDKs retry transparently with backoff.

### Separate Three Signals

1. **Throttled attempts:** SDK receives `ProvisionedThroughputExceeded` or throttling exceptions.
2. **End-user failures/latency:** logical calls exhausting retry budgets or breaching SLOs.
3. **Capacity telemetry:** consumed RCUs/WCUs, provisioned vs. on-demand ceilings, partition skew, and quotas.

Brief throttles absorbed invisibly within SLO retry budgets fit capacity warnings; once retries push checkout p99 over SLO or cause failed writes, page the table/service owner.

### Helpful Alert Format

```text
[P2] orders/prod: DynamoDB write attempts throttled continuously,
successful write latency approaching SLO, one partition key hot

Check:
  - table/GSI read-write capacity and throttles
  - recent traffic increase / new access pattern
  - hot partition key distribution
  - SDK retry/backoff behavior
  - service's pending work
```

### Never Raise App Concurrency to "Fight Slowness"

When throttling hits, adding app workers or bigger batches triggers retry storms. Respond with rate limiting, bounded backoff, capacity tuning, key redesign, or shifting bulk jobs off-peak.

### Differentiate Base Table vs. GSI Metrics

Separate base table vs. GSI throttling and consumed capacity so healthy base-table metrics never hide lagging or throttled GSIs breaking search/read paths.

## 41. CDC and Event Pipelines: Alerting When Derived Data Goes Stale

Pipeline:

```text
NoSQL source
   -> CDC connector
   -> Kafka/stream
   -> consumer
   -> search / materialized view
```

Kafka consumer offset lag might show 0 while search refreshes fail or events get skipped/filtered. Conversely, large raw offset counts on tiny fast events might stay well inside freshness budgets.

### Layered Lag Signals

| Signal | What It Answers |
|---|---|
| Source connector last committed position | How far source capture has read |
| Connector publish lag/failures | Whether captured changes persisted cleanly into broker |
| Broker consumer offset lag | How many queued records await consumer checkpoint |
| Oldest unprocessed event age | Real wall-clock age of the oldest pending change |
| Projection revision gap | How many source versions behind the view sits |
| End-to-end freshness lag | True delay from source commit until user query visibility |

### Actionable Freshness Alert

```text
[PAGE] order-search: 99th percentile source-to-visible lag > 120s
for 10m, violating freshness SLO

Evidence:
  Kafka consumer lag increasing
  Projection applied revision behind source
  Search refresh status
Owner: search pipeline
```

### Group Partition Lag Under Incidents—Unless Skewed

When 100 partitions lag together during a sink outage, group by pipeline/environment/region. When **one partition hits a poison record or hot key** while 99 stay healthy, surface that specific partition ID cleanly for rapid triage.

### Monitor Source Log Retention Headroom

A halted CDC reader can cause source oplog/WAL/stream retention to expire or pin WAL segments on disk. Fire a **dedicated retention-headroom page** even if consumer lag is grouped elsewhere, because losing source logs forces costly full resnapshots.

## 42. Elasticsearch/OpenSearch: Indexing ACK Differs from Search Visibility

An accepted index write waits for refresh before appearing in search results:

```text
Index write accepted        : YES
Search result visible       : NOT YET
Search service available    : YES
```

### Contract-Driven Signals

- Bulk indexing rejections/throttles.
- Search query p99 and errors.
- Unassigned shards impacting availability/redundancy.
- Refresh and indexing backlogs.
- End-to-end source-to-search visibility lag.
- Synthetic correctness probes where needed.

### Look Beyond Cluster Colors

`green` clusters still suffer bad query p99, broken mappings, wrong aliases, or stale CDC feeds. `yellow` clusters due to unassigned replicas still serve queries with lowered redundancy; base page urgency on fault tolerance and rebuild lead times.

### Deep Pagination Spikes

Queries switching from `search_after`/PIT to deep `from+size` trigger p99 spikes and memory circuit-breaker trips. Group alerts by query class, index, and service owner instead of paging individually per pod timeout.

## 43. Backups, Restores, and Alerts When Zero Users Are Failing Yet

One day backups fail silently while live APIs stay 200 OK:

```text
Last verified successful backup: 9 days ago
Restore verification: failed
PITR window: shrinking
Live traffic: healthy
```

This is a critical operational incident: **losing recoverability** turns any future disaster into catastrophic data loss.

### Actionable Recoverability Alert

```text
[P1/P2 by policy] Verified recoverability below required objective
Evidence:
  age of last verified restore point
  backup job outcome and duration
  replication/PITR window coverage
Owner: data protection
Actions:
  verify backup destination, credentials, storage quotas
  initiate safe retry or alternate backup per runbook
  do not delete remaining valid backup artifacts
```

### "Backup Succeeded" Is Not "Restore Verified"

Track:
- Scheduled job completion and upload status.
- Integrity/checksum verification.
- Periodic test restores validating schemas, decryption keys, and permissions.
- Adherence to RPO/RTO targets and drill currency.
- Off-site replication and KMS key availability.

`backup_job_failed` describes a cause; `no_verified_recovery_point_within_SLO` measures true RPO exposure.

## 44. Data Invariants and Divergence Alerts

Silent NoSQL defects leave zero trace in latency or 5xx charts:

- Search projections drop 10,000 documents.
- Event consumers apply the same `$inc` twice.
- Cache returns Tenant A's record to Tenant B.
- Materialized counters go negative despite domain invariants.
- Soft/privacy-deleted records linger visibly in search views.
- Replicas diverge beyond consistency guarantees.

### Page Immediately on High-Confidence Evidence

```text
[P1] CrossTenantDataExposureDetected
  scope: prod / order-read path
  evidence: verified mismatch between authenticated tenant and record tenant
  action: isolate affected cache path; page security + service owner
```

A single high-confidence privacy or corruption violation demands **immediate paging**, never waiting 5 minutes or 100 samples.

### Never Leak Raw PII to Prove Divergence

Log access-controlled redacted IDs/hashes, trace IDs, incident IDs, and minimal repro references—never dump unredacted PII into public alert chat channels.

### Control False Positives

Reconciliation checkers must filter out:
- Skewed read timestamps between two stores.
- Expected bounded replication lag.
- Confirmed contract-violating divergence.
- Active schema migrations.

Alert on data divergence only when comparison boundaries are sound so faulty checkers do not manufacture phantom incidents.

## 45. Cause-Oriented Runbook Hints Without Overconfident Guessing

Put structured **hypotheses** in runbooks:

```text
Symptom: write timeouts exceed SLO.
Hypotheses:
  A. MongoDB primary election / quorum lost
  B. App connection pool exhaustion
  C. Network route failure
  D. Newly deployed unindexed query
```

Instead of stamping titles like:

```text
CRITICAL: DATABASE PRIMARY IS BROKEN
```

off write-timeout symptoms alone. False certainty invites harmful fixes (restarting healthy DB nodes during an app pool deadlock).

### Triage Progression

1. Verify real user impact.
2. Bound blast radius.
3. Align cross-layer traces and metrics.
4. Check recent deploys and topology changes.
5. Confirm or rule out each hypothesis.
6. Apply low-risk, reversible mitigations first.
7. Verify recovery directly on symptom SLIs.

Good alerts **launch disciplined triage**, never pretending to prove root cause prematurely.

## 46. Dependency Suppression: When Never to Inhibit

Suppose Cluster A hits network issues at the same moment backups fail over expired storage keys. A sweeping `cluster=A` rule:

```text
Inhibit ALL warnings when MongoPrimaryUnavailable
```

silences the unrelated backup outage.

### Never Suppress Purely for Sharing One Cluster

- Critical end-user SLO pages if they are the sole alert to service owners.
- Data corruption or divergence alerts.
- Security/privacy alerts.
- Verified backup/restore failures.
- Imminent disk-full alerts demanding pre-failover action.
- Replication divergence with independent causes.
- Missing telemetry alerts on the monitoring pipeline itself.

### When the Parent Alert Resolves

Any still-failing child alert must immediately fire/surface independently if unmitigated—verify repeat intervals and silence rules do not keep them muted too long.

### AI / Correlation Engines Suggesting Root Cause

Automated incident grouping must surface confidence levels and supporting telemetry, letting responders **ungroup or reopen** suppressed alerts freely. Never let correlation models auto-close security or data-integrity signals just to drive alert counts down.

## 47. Java Application: Instrumenting Logical DB Operation Outcomes

Driver libraries expose command/attempt stats, while services need **logical operation outcomes** aligned closely with user SLOs.

Micrometer-style example:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.Callable;

public final class DbOperationObserver {
    private final MeterRegistry registry;

    public DbOperationObserver(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T observe(
            String service,
            String operation,
            Callable<T> callback) throws Exception {

        Timer.Sample sample = Timer.start(registry);
        String outcome = "error";

        try {
            T result = callback.call();
            outcome = "success";
            return result;
        } finally {
            Counter.builder("nosql.business.operations")
                .tag("service", service)
                .tag("operation", operation)
                .tag("outcome", outcome)
                .register(registry)
                .increment();

            sample.stop(
                Timer.builder("nosql.business.operation.duration")
                    .tag("service", service)
                    .tag("operation", operation)
                    .tag("outcome", outcome)
                    .register(registry)
            );
        }
    }
}
```

### Crucial Caveats

- Illustrative sample only, not a full production error-classification library.
- If `callback` returns an async future before DB commit finishes, this wrapper stops early and miscounts success. Instrument async APIs on durable completion callbacks.
- Exceptions may represent **unknown commit outcomes**. Never equate every timeout with "business action rolled back"; record caller contract failure separately from reconciliation/`unknown` tracking.
- Constrain `service` and `operation` to **bounded enums/constants** in code—never raw queries or user input.
- Never tag `orderId`, `userId`, raw tenant IDs, queries, or `requestId` on metric labels.
- Track client cancellations separately if required by SLIs instead of mislabeling incomplete work.
- Wrap retry loops once at the **logical service boundary** rather than counting each retry as an independent user operation.

### SDK vs. Business Metrics

```text
business request O1
  -> driver attempt 1: timeout
  -> driver attempt 2: success
  -> business outcome: success
```

Produces:

```text
db_attempts_total         += 2
db_attempt_timeouts_total += 1
business_success_total    += 1
```

Computing `1 timeout / 2 attempts = 50%` and paging `"50% of user orders are failing"` confuses infrastructure retries with business failure.

## 48. Async Java: Recording Outcomes When Futures Complete

For asynchronous paths, instrument on `CompletionStage`:

```java
import java.util.concurrent.CompletionStage;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class AsyncDbObserver {
    private final MeterRegistry registry;

    public AsyncDbObserver(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> CompletionStage<T> observe(
            String operation,
            CompletionStage<T> stage) {
        Timer.Sample sample = Timer.start(registry);

        return stage.whenComplete((value, error) -> {
            String outcome = (error == null)
                ? "success"
                : "error";

            registry.counter(
                "nosql.business.operations",
                "operation", operation,
                "outcome", outcome
            ).increment();

            sample.stop(Timer.builder(
                "nosql.business.operation.duration")
                .tag("operation", operation)
                .tag("outcome", outcome)
                .register(registry));
        });
    }
}
```

### Watch Start Boundaries

`Timer.Sample` starts when `observe` runs, so wrap right around dispatch. Starting it long after work already began understates latency; for full end-to-end timing, start the sample **before** initiating the async work.

### `whenComplete` Never Turns Write Timeouts Into Rollbacks

Remote write futures timing out still yield unknown state. Model explicit bounded outcomes:

```text
logical_outcome = success | error | canceled | unknown
```

with documented domain meaning rather than dumping raw exception class names/messages into dynamic labels.

### Event-Loop Safety

Keep callback instrumentation light; never perform blocking network logging or extra DB calls on driver I/O threads, and sample trace exemplars cleanly under load.

## 49. Alert Testing: Valid Syntax Does Not Guarantee Right Behavior

Rules passing syntax checks still frequently:

- Page on harmless 5-second replica failovers.
- Stay silent when total outages cut ingress traffic to zero.
- Go blind silently when exporters crash.
- Merge unrelated regions into one group.
- Fail to coalesce 30 identical pods due to `pod` in group keys.
- Flap endlessly right on threshold lines.
- Route to the wrong team or stale roster.
- Leave maintenance silences active forever.

### Testing Layers

1. **Rule unit tests:** feed synthetic metric timelines verifying `PENDING`, `FIRING`, and `RESOLVED` transitions.
2. **Routing tests:** confirm label matchers deliver to expected receivers.
3. **Grouping tests:** confirm 30 pod alerts coalesce into one summary page.
4. **Inhibition tests:** confirm root + child suppression while sibling independent alerts fire freely.
5. **No-data tests:** kill exporters and confirm visibility alerts fire instead of silent green.
6. **End-to-end delivery tests:** deliver test alerts through to sandbox paging channels.
7. **Chaos / game days:** simulate failovers, network partitions, stampedes, and CDC backlogs.
8. **Historical replay:** replay scrubbed incident metrics to balance missed detections vs. false alarms.

### Never Break Production Just to Test Alerts

Use staging clusters, synthetic metrics, fake labels, and sandbox receivers. Any approved production game day requires strict blast-radius caps, instant abort switches, stakeholder notices, and sign-off.

## 50. Alert States vs. Incident Workflow States

Rule state machine:

```text
INACTIVE
    |
    | expression becomes true
    v
PENDING
    |
    | condition remains true for required duration
    v
FIRING
    |
    | expression becomes false / resolution policy
    v
INACTIVE / RESOLVED notification
```

Human incident workflow:

```text
DETECTED -> ACKNOWLEDGED -> INVESTIGATING
         -> MITIGATING -> MONITORING -> CLOSED
```

**These are two separate state machines.**

An alert may be acknowledged in PagerDuty/incident tools while still firing on metrics. Conversely, an alert may auto-resolve while the human incident remains open to verify CDC catch-up and data reconciliation.

### Multiple Alerts Under One Incident

```text
Incident INC-123
   +-- OrdersWriteSLOBurn (firing -> resolved)
   +-- MongoPrimaryUnavailable (firing -> resolved)
   +-- CDCSourceLagHigh (still firing)
```

Live writes recovered, yet CDC still lags. **Never auto-close the entire incident merely because the primary availability rule resolved.**

## 51. Recovery: Define "Resolved" Carefully Too

Consider a latency rule auto-resolving as p99 drops:

```text
09:00 incident starts
09:05 service rate limits half the traffic
09:06 successful requests p99 drops
09:07 alert auto resolves
```

Half the users are getting 429s—availability is still broken! Verify recovery across:

- Offered vs. received traffic and error status breakdown.
- Business success ratio / SLI.
- Retry rates.
- Queues and backlogs.
- Data freshness.
- Read/write correctness.

### MongoDB Recovery Checklist

1. Stable primary/replica topology.
2. Read/write paths cleanly meeting SLOs.
3. Unknown commit outcomes reconciled by `requestId`.
4. CDC lag and search projections caught up within targets.
5. Noisy child alerts cleared or assigned follow-up owners.

**A green alert metric alone does not prove full operational recovery.**

## 52. Incidents Need Clear Open, Update, and Close Notices

Instead of sending 200 raw alert pages:

```text
09:01 NEW [P1] Orders writes failing in region A.
09:05 UPDATE: primary election confirmed, 3 services affected.
09:12 UPDATE: write path recovered, search index backlog 3 minutes.
09:22 RESOLVED/RECOVERY: SLO healthy, CDC caught up.
```

### Notification Discipline

- Send updates only when material facts, impact, or actions shift (or per status cadence).
- Stop re-posting identical charts or stack traces every minute.
- Keep one stable incident ID linking child symptoms.
- Notify explicitly when blast radius expands across regions or tenants.
- Enforce escalation whenever critical incidents go unacknowledged.

### Repeat Intervals Are Not Unlimited Silences

Unacknowledged P1/P2 pages must escalate cleanly per policy. Cutting spam never means `"page once and forget"`—use **acknowledgment-aware escalation** alongside sensible repeat intervals.

## 53. On-Call Fatigue Is a Real Reliability Hazard

When shifts face 100 noisy alerts where only 1 requires work, responders inevitably:

- Skim past real emergencies.
- Apply sweeping silences to stay sane.
- Run autopilot restarts without verifying impact.
- Suffer sleep deprivation impairing judgment during true P1 outages.

### Measuring Alert Quality

| Metric | Meaning |
|---|---|
| Pages per on-call shift | Responder interruption load |
| Actionable page ratio | Share of pages demanding real action |
| Duplicate pages per incident | Grouping/dedup effectiveness |
| Time to acknowledge | Detection and responder pickup speed |
| Time to engage right owner | Routing accuracy |
| Time to mitigate | Runbook and diagnostic usefulness |
| Missed incident count | Whether noise cuts created blind spots |
| False positive count | Rule precision vs. twitchiness |
| Alert flaps per day | Threshold and hysteresis stability |
| Unowned alerts | Service-catalog routing debt |
| Overdue/sweeping silences | Maintenance governance |

### Never Optimize One Metric Alone

Deleting every alert drops pages/shift to zero while **missed outages skyrocket**. Raise signal-to-noise cleanly rather than gaming notification counts.

## 54. Regular Alert Reviews

Run monthly or quarterly triage reviews classifying every page into:

1. **Actionable hit:** accurately surfaced real impact and the runbook worked.
2. **Duplicate page:** redundant symptom of an active incident → fix grouping/inhibition.
3. **Unactionable page:** move to ticket/dashboard or write a real runbook.
4. **Over-sensitive page:** tune window, hysteresis, or min-volume guard.
5. **Slow detection:** shorten fast-burn window or add synthetic probes.
6. **Misrouted owner:** fix routing and service catalog.
7. **Missed incident:** add missing SLI or data-invariant checks.
8. **Obsolete alert:** retired service/metric → decommission with audit.

### Log Incident-Alert Feedback

Track:

```text
alertname
incidentId
rootCause
userImpact
firstFiredAt
firstActionTakenAt
falsePositive?
duplicateGroup?
runbookHelpful?
ruleChangeProposal
```

Note that **not every non-outage page is wasted noise**: catching an imminent disk-full condition early via capacity alerts is preventive reliability succeeding.

### Replay Before Changing Rules

Re-run proposed threshold, group-key, or inhibition edits against past incidents to verify you did not suppress real historical pages.

## 55. Auto-Remediation Requires Stricter Safety Than Alerting

Some stacks tie alerts to automated runbooks:

```text
Alert fires -> automation validates preconditions
             -> executes approved reversible mitigation
             -> checks user-facing SLI
             -> records audit and notifies owner
```

Safer automations:
- Temporarily throttling background export concurrency via reversible config.
- Restarting a hung worker **only after** verifying checkpoints and idempotency.
- Shifting traffic under rehearsed, fenced failover protocols.

Dangerous automations:
- Running Redis `FLUSHALL` to free RAM.
- Deleting Cassandra SSTables to free disk.
- Forcing MongoDB primary step-up ignoring quorum/split-brain safety.
- Replaying failed payments under brand-new operation IDs.
- Disabling authentication to "cure 403s."

### Automation Guardrails

- Measurable explicit preconditions.
- Strictly bounded blast radius.
- Single-flight locking/rate limits preventing runbook stampedes.
- Clear retry limits and instant rollback.
- Full audit trails and named owners.
- Zero sacrifice of durability or data integrity.
- Auto-abort if signals conflict or user impact worsens.

### Verify Real Recovery Post-Automation

Never report `"fixed"` simply because an automation script exited `0`. Confirm recovery directly on symptom SLIs, queue drain, and data parity.

## 56. Sample NoSQL Alert Catalog by Symptom and Action

Thresholds must never be copied blindly—calibrate to each system's real SLOs, baselines, and capacity.

| Alert | Primary Signal | Illustrative Channel | First Action |
|---|---|---|---|
| `OrdersWriteSLOBurn` | Logical write failures rapidly burning budget | Page service owner | Verify impact, driver errors, DB topology |
| `OrdersReadLatencySLOBurn` | User read latency exceeding SLO | Page on heavy impact | Split pool wait, query exec, network RTT |
| `MongoPrimaryUnavailable` | Writable primary absent longer than failover budget | Page DB/platform | Inspect quorum, elections, node/network health |
| `MongoReplicaFreshnessExceeded` | Replica lag exceeds app contract | Page or ticket | Inspect lag slope, read preference routing |
| `MongoPoolSaturation` | Sustained pool wait p99 and acquire timeouts | Warning/page per SLO | Check leaks, concurrency caps, slow queries |
| `RedisEvictionImpactHigh` | Evictions + misses + origin DB overload | Page service/cache owner | Check TTLs, `maxmemory`, hot keys, fallback caps |
| `RedisStreamPendingAgeHigh` | Pending messages aging past processing SLA | Page pipeline owner | Check dead consumers, retention, claim/replay |
| `CassandraReadP99Degraded` | Read query p99 past SLO | Page app/DB owner | Check compaction, tombstones, partition skew |
| `CassandraDiskHeadroomLow` | Forecast disk exhaustion inside lead time | Capacity page/ticket | Check growth, compaction space, scaling plan |
| `DynamoDBThrottlingImpactsWrites` | Throttling breaking retry budgets / causing failures | Page table owner | Check quotas, hot keys, backoff, capacity |
| `CDCSourceLogRetentionAtRisk` | Connector stall threatening oplog/WAL expiry | Page data platform | Check checkpoint progress and source log headroom |
| `OrderSearchFreshnessSLOBurn` | Source-to-visible search lag violating SLO | Page search owner | Check consumer lag, sink errors, refresh status |
| `NoVerifiedBackupWithinRPO` | No verified restore point inside RPO | Page data protection owner | Check backup failures, KMS/creds, restore tests |
| `NoSQLExporterScrapeLost` | Monitoring blind on critical signals | Page/ticket by criticality | Check exporter, network, scrape auth |
| `CrossTenantMismatchDetected` | Verified cross-tenant leakage / invariant failure | Immediate security incident | Isolate cache/read path, engage security |

### Avoid Both Opposite Extremes

**Too vague:**

```text
NoSQLNotHealthy
```

Hides which database, which failure mode, and who owns triage.

**Over-specific:**

```text
OrdersMongoConnectionTimeoutPod42Socket381Query13OrderIdO12345
```

Spawns endless unique fingerprints, leaks IDs, and defeats grouping. Anchor identity at **the operational decision unit** (`service`, `operation`, `cluster`, `region`, plus `shard` where appropriate), leaving per-socket/query/request context to traces and logs.

## 57. Sample Runbook: Write Availability Degradation

**Alert ID:** `OrdersWriteSLOBurn`

**Owner:** Orders on-call (first responder), database/platform escalation per service catalog.

**Signal:** Write SLI burning error budget across fast/slow windows in production. **Never** rely solely on one exporter's status as proof of app failure.

### First-Minutes Triage

1. Open the SLO dashboard: error ratio, latency, request rate, top failing operations; verify non-zero traffic.
2. Bound scope: affected region/cluster, tenant tiers, writes-only vs. reads too.
3. Check timeline: recent deploys, index/schema edits, DB elections, network routing changes.
4. Inspect traces/redacted logs: pool acquire timeouts, server selection timeouts, write-concern failures, rate limiting.
5. Run a **safe** synthetic write probe on an isolated test namespace (if supported) and clean up cleanly.
6. Distinguish **timeouts with unknown outcome**—never blindly replay non-idempotent writes under fresh IDs.

### Cause-to-Action Mapping

| Verified Signal | Candidate Action |
|---|---|
| Recent app release added unindexed query / connection leak | Roll back release or lower concurrency cap per runbook |
| Repeated MongoDB elections / lost majority | Engage DBA; check topology, quorum, and fault domains |
| Pool waits high while DB CPU stays low | Check per-client pooling, cursor/transaction leaks |
| DB CPU/disk pinned by background or bad queries | Throttle background jobs, tune/disable bad query path |
| Network timeouts isolated to one AZ | Engage network team; shift zone traffic carefully |
| Write quota throttling / hot partition | Tune backoff/rate limits, scale capacity, redesign keys |

### Reflexive Actions Strictly Prohibited

- Rolling-restarting all DB nodes simultaneously.
- Weakening write concern/quorum just to clear red graphs.
- Setting infinite retry loops.
- Deleting request ledgers when seeing duplicate warnings.
- Replaying financial writes before reconciling prior commit state.
- Silencing all production alerts globally.

### Verification of Recovery

1. Write success SLO holds steady across confirmation window.
2. Request queues drain and pool/DB topology stabilizes.
3. Pending `unknown` writes reconcile cleanly by `requestId`.
4. CDC and search projections catch up if delayed.
5. Record timeline and root-cause follow-up items.

## 58. Case Study A: One Root Cause, Hundreds of Child Pages

### Before Improvement

```text
Mongo primary election loop
   -> 20 pods x 2 alerts each
   -> 12 shard/node exporter alerts
   -> 5 services x 3 SLO alerts
   -> 3 paging tools receive repeated alerts
```

Responders suffered dozens of concurrent pages within two minutes.

### After Improvement

- **One user-facing SLO incident** summarizing checkout/orders customer impact.
- **One cluster root-cause alert** routed directly to database on-call.
- Group `MongoClientConnectionErrors` by cluster/environment rather than `pod`.
- Inhibit low-level cluster warnings when `MongoPrimaryUnavailable` is confirmed.
- Attach SLO, topology, retry, and pool-wait dashboards directly onto the incident.
- Retain child alert events inside the timeline for forensics.
- Exclude backup, data-corruption, and cross-region alerts **from inhibition**.

### Evaluation Criteria

Never measure success merely by fewer pages. Verify:
- Did time-to-detect customer impact worsen?
- Did the right owners still get paged cleanly?
- Could any independent failure get hidden?
- Is full root-cause evidence preserved?
- Post-election, are lingering CDC backlogs still tracked cleanly?

## 59. Case Study B: Healthy Latency Metrics Masking Severe Data Risk

A CDC connector stalls on a schema migration:

```text
Orders API success ratio:        99.99% (healthy)
Orders API latency p99:          110 ms (healthy)
CDC oldest unapplied event age:  20 minutes (bad)
Search freshness SLO:            60 seconds
Source log retention left:       45 minutes
```

Alerting only on API 5xx misses the incident entirely. Alerting purely on `"Kafka lag > 10,000"` misses slow low-volume streams.

### Well-Designed Alert Set

1. `OrderSearchFreshnessSLOBurn` pages the search/pipeline owner.
2. `CDCSourceLogRetentionAtRisk` pages the data platform team when log retention headroom runs tight.
3. `KafkaConsumerOffsetLagHigh` stays child context/warning instead of paging per partition.
4. `SchemaDecodeFailures` points straight to the broken schema with redacted sample context.

### Remediation

- Pause or roll back incompatible schema producers if safe under policy.
- Patch consumer decoder logic.
- Prevent checkpoints from skipping poisoned records silently.
- Protect source log retention margin; prepare resnapshot plans if retention lapsed.
- Verify **end-to-end search-visible revision** caught up rather than trusting offset lag = 0 alone.

### Takeaway

**A green API availability graph can still hide catastrophic freshness or durability loss.** Alerts must reflect end-to-end data contracts, not host liveness alone.

## 60. Case Study C: Dynamic Alert Labels Breaking Deduplication

A team places live latency into labels:

```text
alertname=MongoPoolWaitHigh
pod=orders-17
current_wait_ms=180
```

Thirty seconds later:

```text
alertname=MongoPoolWaitHigh
pod=orders-17
current_wait_ms=245
```

Because `current_wait_ms` enters the fingerprint, every evaluation spawns a **new alert**, preventing `for: 5m` from ever completing—or blasting fresh notifications continuously.

### Fix

```text
labels:
  alertname = MongoPoolWaitHigh
  service = orders
  environment = prod
  cluster = mongo-orders

annotations:
  current_wait_ms = ... current query value ...
```

Check whether annotation edits re-notify in your router; keep detailed live telemetry on dashboards rather than overloading alert identity.

### Verification Test

Replay a metric stream rising `180 → 245 → 300` while staying above threshold. Verify alert identity stays constant and only one active firing notification fires.

## 61. Case Study D: Planned Maintenance Overlapping an Unrelated Breakage

DBAs replace a MongoDB replica in AZ-1 with a maintenance silence matching:

```text
environment=prod, cluster=mongo-orders, node=replica-3
alertname=MongoNodeRestarting
```

Mid-window, a search pipeline in another region starts throwing schema decode errors from a faulty deploy.

### Right Outcome

- Scheduled `replica-3` restart warnings stay muted cleanly during the window.
- Orders write SLOs stay active and page if customer traffic degrades unexpectedly.
- The search decoder outage still pages the search pipeline owner right away.
- The silence expires automatically post-window and DBAs verify replica sync health.

### Wrong Outcome

Silencing `environment=prod` wholesale hides both the search outage and any backup failures. Maintenance silences must **mute only predictable maintenance noise**, never blind production monitoring.

## 62. Working Backwards from SLOs and Runbooks

Instead of:

```text
Metric -> arbitrarily choose threshold -> page everyone
```

follow:

```text
Business invariant / SLO
       |
       v
Who owns the impact?
       |
       v
What response is required, and by when?
       |
       v
Which observable signal proves it?
       |
       v
Rule, windows, thresholds, coverage
       |
       v
Runbook and escalation
       |
       v
Test incidents / tune / review
```

### Questions Every Alert Must Answer

- If this waits until next shift without paging, what damage occurs?
- When this pages, what safe, concrete action can on-call execute?
- Do tests prove both true positive firing and false-positive resistance?
- When the underlying metric goes missing, does visibility monitoring catch it?
- When a known root cause fires, are noisy child alerts quieted without hiding SLO impact?
- When an unrelated outage strikes at the exact same minute, does it stay unmasked?
- If an incident stays open all day, do updates and escalations fire sensibly?

### Treat Alerts Like Production Products

Just like APIs or schemas, every alert needs an **owner, contract, change history, test coverage, runbook, and retirement lifecycle**—never accumulate hundreds of unmaintained rules.

## 63. Twenty-Five Practice Exercises

### Exercise 1 — Which Alert Deserves Waking On-Call?

A MongoDB service sees CPU climb from 30% to 60% over 2 minutes with healthy read/write SLOs. Another service suffers 20% failed write attempts for 5 minutes. Assign page, ticket, or dashboard to each and justify via user impact.

### Exercise 2 — Rewriting Into an Actionable Alert

Rewrite `RedisMemoryHigh` into a full actionable notice specifying name, scope, impact, observed readings, owner, runbook, safe verification steps, and resolution criteria—avoiding `"80% memory = outage."`

### Exercise 3 — Error Ratios vs. Traffic Volume

Service A has 2 errors / 2 requests; Service B has 500 errors / 100,000 requests in 5 minutes. Compute both error ratios and list additional data needed before paging.

### Exercise 4 — Error Budgets

Given a 99.95% 30-day availability SLO, compute the equivalent outage minutes assuming uniform traffic. Explain why converting to minutes fails when request-based SLOs encounter sharp peak/off-peak traffic swings.

### Exercise 5 — Burn Rates

SLO is 99.9%, current error rate is 0.5%. Compute burn rate. If that rate lasts only 30 seconds, how do dual windows filter spikes without missing real outages?

### Exercise 6 — Logical Requests vs. Driver Attempts

A checkout request attempts DB write 3 times: two timeouts followed by a compliant success on attempt 3. Count logical requests, driver attempts, attempt timeouts, and user-visible failures. Which feed availability SLOs?

### Exercise 7 — Label Fingerprints

An alert includes a `current_latency_ms` label updating every 30 seconds. Explain why deduplication and `for` timers fail, and move volatile fields to annotations.

### Exercise 8 — Grouping Across Pods

30 pods emit `MongoClientConnectionErrors` when one cluster drops. Design a group key curbing spam while keeping Region B isolated from Region A.

### Exercise 9 — Inhibition

`MongoPrimaryUnavailable` is firing alongside 20 warning-level `MongoClientConnectionErrors`. Draft an inhibition rule scope. Why must it avoid inhibiting `OrdersDataDivergenceDetected` on the same cluster?

### Exercise 10 — Maintenance Silences

DBAs upgrade `replica-3` in a 20-minute window. Design the narrow silence matcher, expiry, ticket reference, and post-checks. Explain why silencing `severity=critical` globally is hazardous.

### Exercise 11 — Routing to the Right Owner

CDC source log retention has 30 minutes remaining while app teams only monitor Kafka consumer lag. Identify first responder vs. supporting teams and explain why generic `#alerts` channels fail.

### Exercise 12 — Missing Metrics

The replication-lag exporter dies and its time series disappears. Why does `lag > 60` stop firing? Write a missing-telemetry rule and outline a companion synthetic probe.

### Exercise 13 — Low Traffic

An API receives 1 request in 5 minutes and returns 500. Pair ratio/volume guards with synthetic no-traffic probes so silent routing blackouts never slip past undetected.

### Exercise 14 — Hysteresis

Disk usage oscillates 79–82% across an 80% line. Propose enter/resolve thresholds and durations—and note when exhaustion forecasting must page sooner.

### Exercise 15 — MongoDB Primary Elections

A 6-second election completes cleanly via app retries without harming write SLOs. Should both app and DBA teams be paged? How should policy shift if 10 back-to-back elections occur with rising write errors?

### Exercise 16 — Redis Evictions

Redis evictions jump while cache p99 and origin p99 initially stay fine; an hour later MongoDB pool waits spike and checkout fails SLO. Separate warning diagnostics from urgent symptom pages and show how to link them.

### Exercise 17 — Cassandra Tombstones

A query returns 20 rows after scanning thousands of tombstones, pushing p99 past SLO. Why do alerts checking only `LIMIT 20` or CPU miss the cause? Sketch diagnostic panels and runbook steps.

### Exercise 18 — DynamoDB Throttling

SDKs retry 5% of attempts yet 99.99% of logical writes succeed within SLO; a week later a retry storm breaks p99. Distinguish capacity warnings from urgent pages.

### Exercise 19 — CDC Backlogs

Kafka consumer offset lag reads 0 while search docs lag 3 minutes behind source writes. Specify metrics and correlations separating consumer offsets from end-to-end search visibility.

### Exercise 20 — Backup Failures

APIs return 200 OK while the last verified restore point is 10 days old against a 24-hour RPO. Why is this an urgent actionable alert? Who owns it, and what should the runbook forbid and verify?

### Exercise 21 — Cross-Tenant Invariants

A checker confirms a Tenant A document leaked to a Tenant B caller. Should you require a 5-minute `for` duration or `requests >= 100` before paging? Why not?

### Exercise 22 — PromQL Histograms

Three pods report p99s of 100 ms, 500 ms, and 50 ms at unequal traffic volumes. Explain why averaging the three p99s misrepresents service latency, and write proper PromQL bucket aggregation.

### Exercise 23 — Historical Alert Replay

Given a mock incident showing 3 minutes of driver timeouts before full SLO burn starts, evaluate paging immediately on driver timeouts vs. waiting for multi-window SLO burn. Recommend a detection-latency vs. noise balance.

### Exercise 24 — Incident Deduplication

An alert transitions `warning → critical`, changing its `severity` label and altering Alertmanager's fingerprint. Design incident correlation around service/cluster/root-cause class and incident ID while still escalating notifications when impact rises.

### Exercise 25 — Designing a Full Multi-NoSQL Alert Catalog

Design an alerting suite for `Java API -> Redis cache -> MongoDB orders -> CDC -> Kafka -> Elasticsearch` including:

- Two user-facing SLO pages.
- One freshness SLO alert.
- Three capacity/diagnostic rules.
- One observability-pipeline / no-data alert.
- One data-invariant / security alert.
- Grouping, inhibition, silence, and routing policies.
- Owners, runbooks, and escalation.
- Verification tests for failover, cache stampede, stuck CDC, low-traffic blackouts, and overlapping independent outages.

State clearly which rules page immediately, which create tickets, and which serve strictly as incident context.

## 64. Pre-Paging Readiness Checklist for NoSQL Alerts

### 64.1. True Impact and Clean Semantics

1. Does the trigger reflect an actionable **business invariant, SLI/SLO, or capacity threat**?
2. Does it identify impacted users, endpoints, or tenant tiers?
3. Are logical business operations kept distinct from driver retry attempts?
4. Are read/write availability, freshness, durability, and correctness separated?
5. How much lead time remains before irreversible impact hits?
6. If telemetry vanishes completely, does the alerting setup fail loud rather than silent?
7. Are traffic volume guards paired with no-traffic/canary probes?
8. Are thresholds and windows calibrated to real SLOs, baselines, and past incidents?

### 64.2. Right Priority and Clear Ownership

9. If this pages at 03:00 AM, must and can on-call act safely right away?
10. Is a clear first responder named in the service catalog?
11. Are supporting teams and escalation paths defined?
12. Do titles clearly state impact, scope, and core symptom?
13. Do annotations link dashboards, runbooks, current readings, and evaluation windows?
14. Do runbooks list safe verification steps plus prohibited actions?
15. Do resolution checks verify backlogs and data parity once latency recovers?

### 64.3. Cutting Duplicates Without Masking Real Outages

16. Are identifying labels **stable** across scrapes?
17. Are dynamic fields (`current_value`, `requestId`, `timestamp`, `orderId`) banned from identity labels?
18. Do group keys match unified responder workflows and scopes?
19. Are independent services and regions kept unmerged?
20. Is inhibition scoped tightly to confirmed causal relationships?
21. Are data-loss, corruption, security, and backup rules protected from accidental inhibition?
22. Do unrecovered child alerts re-fire promptly if parent alerts resolve?
23. Do maintenance silences enforce narrow scopes, tickets, owners, and strict expirations?
24. Do repeat/escalation rules curb spam while still escalating unacknowledged emergencies?

### 64.4. Operability and Testing

25. Do metric labels maintain bounded cardinality with zero PII?
26. Do dashboards align user SLIs, drivers, pools, DB nodes, and CDC layers?
27. Have pending/firing/resolved and anti-flap behaviors been unit tested?
28. Have grouping, routing, and inhibition been tested in a sandbox?
29. Have exporter outages, source lag, quorum losses, and zero-traffic breaks been tested?
30. Have **two simultaneous independent outages** been tested?
31. Are alert policies reviewed after deploys and maintenance windows?
32. Are pages/shift, false positives, duplicates, and missed outages tracked?
33. Is there a regular process to tune or retire stale rules as services evolve?
34. Does the monitoring/notification stack itself have heartbeat checks?
35. Do any auto-remediations enforce strict preconditions, audits, and rollbacks?

## 65. Conclusion

Strong NoSQL observability is not the setup firing the most alerts—it is the setup ensuring responders:

1. **See immediately which incidents hurt users or threaten data integrity.**
2. **Know who owns triage and what safe first action to take.**
3. **Separate symptoms from root-cause hypotheses.**
4. **Never drown under hundreds of duplicate pod notifications.**
5. **Never miss independent failures, blind telemetry, or silent data divergence hidden behind HTTP 200s.**

Key takeaways:

- **Every page must be actionable:** clear owner, impact, urgency, runbook, and resolution verification.
- **Anchor on SLIs, SLOs, and error-budget burn rates,** backed by low-volume guards and zero-traffic probes.
- **Grouping preserves context without deleting telemetry:** coalesce pod/shard symptoms belonging to one responder workflow while retaining raw timelines.
- **Deduplication demands stable identity labels:** keep live values in annotations and dashboards, never `requestId`s or unbounded keys.
- **Inhibit only on high-confidence causality:** never silence SLO-critical pages, data loss, backups, or security incidents for sharing a cluster.
- **Keep maintenance silences tight and time-boxed:** never mask alert fatigue with sweeping production mutes.
- **Cover NoSQL-specific signals:** MongoDB elections/lag, Redis stampedes, Cassandra tombstones/compaction, DynamoDB throttling, CDC freshness/log retention, search visibility, and verified restore points.
- **Missing telemetry is never healthy telemetry:** monitor exporters, scrape freshness, and webhook delivery.
- **Test alerts like production code:** run rule tests, historical replays, fault injection, and regular on-call reviews.

Before promoting any new alert to a paging channel, ask:

> **"What concrete action will on-call take differently because of this notification, what new value does it add beyond open incidents, and could grouping or inhibiting child alerts hide an unrelated failure or silent data risk?"**

When answered clearly with verified signals and safe runbooks, you achieve true **actionable alerting**—delivering fewer pages overall while catching and resolving NoSQL incidents faster and more reliably.
