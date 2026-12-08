# Alert Thresholds, Growth Trends, and Error Budgets in Redis Monitoring

## 1. From Redis Charts to Operational Decisions

In an online learning platform using Redis for content caching, sessions, Redis Streams, counters, and Sorted Sets, dashboards can display hundreds of metrics. Yet on-call engineers still must answer three core questions:

1. **Is immediate action needed?** For instance, the API cannot read cache and is timing out, Stream workers cannot `ACK`, or a Redis primary changed roles.
2. **Is there a future capacity risk?** For example, memory grows steadily by 3 GiB/week, the AOF grows faster than disk provisioning, or job backlogs grow day by day.
3. **How much of our allowed error allowance are we consuming?** A 30-second spike may sit comfortably within the error budget, whereas a small persistent error rate can burn through the entire budget in hours.

An isolated threshold like `used_memory > 80%` says nothing on its own about urgency. A cache with active eviction can operate normally at high RAM usage, while a Redis Stream holding non-droppable tasks can be at risk at 60% RAM if growing rapidly.

**Learning Objectives**

- Define **SLI**, **SLO**, **SLA**, and **error budget**, separating user-facing symptoms from infrastructure signals.
- Design static, dynamic, multi-condition, and **burn-rate** alert thresholds.
- Use Redis commands and Java application metrics to monitor latency, errors, memory, evictions, replication, persistence, and Stream backlogs.
- Analyze daily/weekly growth trends, forecast time-to-threshold, and alert with enough **lead time to act**.
- Reduce alert noise, high cardinality, telemetry blind spots, and duplicate alerts.
- Write alerts with clear owners, runbooks, and recovery conditions, tying thresholds to business impact.
- Practice reading metrics, building dashboards, defining alerts, and reporting error budgets.

Scope: `DATABASE_ENGINE_KEY_VALUE_REDIS` module, English translation. Prometheus exporter parameters and metric names depend on exporter, Redis version, edition, and configuration; illustrative figures **are not universal defaults for every Redis deployment**.

## 2. Separating Infrastructure Monitoring from Business Experience

A Redis node can reply `PONG` while lesson-reading APIs time out. Conversely, 200 ms of replica lag might not affect users if critical APIs read solely from the primary.

```text
Redis process / infrastructure
  |- CPU, RSS, used_memory, maxmemory
  |- clients, input/output buffers
  |- keyspace, hit/miss, eviction
  |- replication lag, links
  |- AOF/RDB, disk, fsync
  |- Cluster/Sentinel states
           |
           v
Java Redis client
  |- pool wait, connect errors, timeout
  |- GET/HGET/ZRANGE/XREADGROUP latency
  |- retries, MOVED/ASK, circuit breaker
           |
           v
Application / business layer
  |- API success / error
  |- p95/p99 by endpoint
  |- lesson content read success rate
  |- job processing time and completion rate
           |
           v
SLI -> SLO -> error budget -> alerts / decisions
```

**Direct symptoms** (*symptom*) mean users cannot study, log in, or get results. **Potential causes** (*cause*) include OOM, Redis role changes, network packet loss, slow fsync, or exhausted Java connection pools.

Good alerting uses **user-facing SLIs to trigger urgent pages**, while Redis infrastructure metrics pinpoint root causes and provide early warnings. Never create dozens of pager alerts for every CPU fluctuation unrelated to actionable risk.

### Examples Across Three Redis Workloads

| Workload | What Users Actually Need | Supporting Redis Signals |
| --- | --- | --- |
| Course catalog cache | Fast, accurate API responses | Hit ratio, `GET` latency, evictions, Redis errors, DB fallback |
| Login sessions | Valid login/session continuity without unexpected logouts | Key expiration, `noeviction`, memory, replication, Java errors |
| Learning notification Streams | Jobs processed on time without loss or duplicate side effects | Stream lag, PEL, pending age, retries/DLQ, worker health |

A single shared SLO across all three hides critical failures: email notifications must measure **completion time and correctness**, not merely `XADD` latency.

## 3. SLI, SLO, SLA, and Error Budgets

**SLI (Service Level Indicator)** measures service quality, such as the ratio of successful API responses or jobs completed within a deadline.

**SLO (Service Level Objective)** is the target set for an SLI over a defined **measurement window**, e.g., at least 99.9% of eligible lesson-reading API calls succeed over a rolling 30-day window.

**SLA (Service Level Agreement)** is a formal service contract carrying business/legal consequences. Never use SLA as a synonym for a technical alert threshold.

**Error budget** is the amount of SLO non-compliance a service is **allowed to consume** within the evaluation window before breaching its objective.

Example:

```text
Service: learning-api
SLI: successful eligible HTTP responses / eligible requests
SLO: >= 99.9% over a rolling 30-day window
Allowed bad fraction = 1 - 0.999 = 0.001 = 0.1%

1,000,000 eligible requests
=> budget = 1,000 bad requests

Observed bad requests = 300
=> remaining budget = 700 requests (70%)
=> consumed = 30%
```

**Mandatory prerequisite:** agree explicitly on what counts as an eligible request, what counts as an error, and how retries, cancellations, client errors, regions, and measurement points are handled. A `400 Bad Request` from invalid user input should generally not count as an API reliability failure, whereas timeouts and HTTP 5xx from the service should count per SLI policy.

### Low Traffic Makes Request Budgets Differ from Time Budgets

For a **time-based availability SLO** of 99.9% over 30 days (assuming 30 × 24 hours):

```text
Total window = 30 × 24 × 60 = 43,200 minutes
Error budget = 0.1% × 43,200 = 43.2 minutes
```

This time budget applies **only to time-sampled SLIs** and cannot be converted arbitrarily into 1,000 bad requests. Both models have distinct denominators and meanings.

| 30-Day SLO | Allowed Error Ratio | Equivalent Time Budget (if sampled continuously) |
| --- | ---: | ---: |
| 99.0% | 1.0% | 7 hours 12 minutes |
| 99.9% | 0.1% | 43 minutes 12 seconds |
| 99.95% | 0.05% | 21 minutes 36 seconds |
| 99.99% | 0.01% | 4 minutes 19.2 seconds |

These figures illustrate the math and **are not Redis default SLOs**.

## 4. Choosing Appropriate SLIs for Redis and Java Applications

A solid SLI defines its **numerator, denominator, window**, and business semantics clearly.

### Request-Based Availability SLI

```text
Good requests = eligible requests completed successfully
Bad requests  = eligible requests not completed successfully

availability SLI =
  good requests / (good requests + bad requests)
```

Bad requests may include Redis timeouts causing API 5xx while excluding valid client 4xx and synthetic test traffic, per contract.

### Threshold-Based Latency SLI

Instead of using a raw windowed p99 as a numerator, define:

```text
Good latency events =
  eligible requests with end-to-end latency <= 200 ms

Latency SLI =
  good latency events / eligible requests
```

For example, targeting **99% of eligible requests finishing under 200 ms** over 30 days. This *threshold-based event SLI* cleanly counts good/bad events for error budgets.

**p99 and threshold-event SLIs aggregate differently:** p99 over a few minutes is a distribution quantile, whereas event-based SLOs sum exact good/bad counters validly across time and instances.

### Freshness/Processing SLI for Redis Streams

```text
Good jobs =
  eligible jobs completed with expected effect within 60 seconds

Stream processing SLI =
  good jobs / eligible jobs
```

Define handling for newly queued jobs under 60 seconds old, duplicates, DLQs, pending recovery, and sources of truth. Successful `XREADGROUP` or `XACK` returning `1` **does not prove** an email reached the learner.

### SLIs from Synthetic Probes

Synthetic checks continuously call lesson APIs or write/read test keys across network zones, measuring availability and latency. Label these clearly as **synthetic availability**, never equating them directly with real user request ratios.

## 5. Selecting Alert Thresholds by Risk and Actionability

Every good alert communicates: **what failed, what is impacted, severity, who owns it, how fast to respond, and how to confirm recovery**.

### Three Threshold Tiers

| Tier | When to Use | Example |
| --- | --- | --- |
| **Informational / dashboard** | Trends to watch, no immediate action | Redis `used_memory` rises after dataset warm-up |
| **Warning / ticket** | Risk with hours or days of lead time | Capacity forecast hits threshold in 7 days |
| **Critical / page** | Active or imminent user impact requiring immediate response | Fast API SLO burn, primary cannot accept writes, jobs missing deadlines |

Never make `used_memory > 80%` critical across all servers. An `allkeys-lru` cache may run high intentionally, while a `noeviction` job queue hitting memory pressure and rejecting writes is an immediate outage.

### Static, Dynamic, and Composite Thresholds

**Static threshold:** `API p99 > 200 ms` for at least 10 minutes; simple yet blind to workload shifts.

**Baseline-relative threshold:** current error rate exceeds multiples of the normal baseline for that hour. Helpful for secondary alerts, though prolonged degradation can poison adaptive baselines.

**Multi-condition threshold:** memory > 85% **and** high growth rate **and** low RSS headroom; or Stream pending age > 5 minutes **and** processing rate dropping.

**Error-budget threshold:** page if error budget is burning fast enough to exhaust the SLO before engineers can intervene.

Prefer **symptom + evidence** when deciding to page; use causal infrastructure metrics for root-cause isolation and capacity planning.

## 6. Composite Thresholds and Noise Reduction

A bare static rule:

```text
Redis memory use > 85%
```

will flap continuously if usage hovers around 85%. Noise-reduction techniques:

1. **For / sustained duration:** fire only if the condition persists for 5–10 minutes as required.
2. **Hysteresis:** trigger at 90%, resolve only below 80%, if supported by the alerting engine.
3. **Traffic gating:** alert on p99 or error ratios only when sample volume is sufficient.
4. **Multi-window:** pair long and short windows to separate sustained issues from transient blips.
5. **Grouping / deduplication:** if one primary causes 30 Java instances to fail, never send 30 separate pages for the same incident.
6. **Maintenance context:** annotate planned failovers/reshards, yet never mute all user-facing SLO alerts if real users are broken.

Prometheus `for: 5m` requires the expression to evaluate true continuously over that duration; it is not a Redis command or connection timeout.

**An alert without clear resolution criteria is incomplete.** Define explicit recovery checks (e.g., burn rate drops back below threshold, Stream age drops, API p99 recovers), not just an open-ended notification.

## 7. Calculating Error Budgets and Consumption

Suppose a request-based 30-day SLO is 99.9%. With `N` eligible requests and `B` bad requests:

```text
AllowedBadRatio = 1 - 0.999 = 0.001
BudgetCount = N × AllowedBadRatio
ConsumedFraction = B / BudgetCount
RemainingFraction = max(0, 1 - ConsumedFraction)
```

Example:

```text
N = 2,000,000 eligible requests
B = 1,400 bad requests

BudgetCount = 2,000
Consumed = 1,400 / 2,000 = 70%
Remaining = 600 requests = 30%
```

In a **rolling 30-day window**, both `N` and `B` shift continuously as new traffic arrives and old traffic ages out. Total `BudgetCount` is not fixed monthly when volume changes; dashboards must compute it from live window data.

### Negative Remaining Budget

If `B > BudgetCount`, arithmetic remaining budget turns negative, meaning the SLO is already breached. Dashboards can display **remaining = 0%** alongside **overspend = 20%** so teams do not mistakenly think "it's already negative, no action needed."

### One Global Budget or Multiple Budgets?

A learning platform may enforce separate SLOs for login, reading APIs, Stream job freshness, and payments. **Never lump them into one budget** where healthy caching hides broken payments. Each SLO needs its own owner, eligible population, window, and operational policy.

## 8. Burn Rate: How Fast the Error Budget Is Consuming

Burn rate compares the **observed error ratio** to the **SLO-allowed error ratio**:

```text
BurnRate = ObservedBadEventRatio / AllowedBadEventRatio

SLO = 99.9%
AllowedBadEventRatio = 0.001

Actual bad ratio 0.001 = 0.1% -> burn = 1×
Actual bad ratio 0.006 = 0.6% -> burn = 6×
Actual bad ratio 0.0144 = 1.44% -> burn = 14.4×
```

A `1×` burn rate means errors are consuming the budget **at the exact steady pace that exhausts 100% by the end of the 30-day window**—not that the SLO has failed already. A `14.4×` burn exhausts budget far faster if sustained.

### Estimating Budget Burned in a Window

When traffic is relatively steady and time-based (or arrival rate is nearly uniform), approximate:

```text
BudgetConsumedFraction ≈
  BurnRate × WindowDuration / SLOEvaluationDuration

Example rolling 30 days = 720 hours
Burn 14.4× for 1 hour:
  14.4 × 1 / 720 = 0.02 = 2% budget

Burn 6× for 6 hours:
  6 × 6 / 720 = 0.05 = 5% budget
```

**Important caveat:** for **request-based** SLOs with spiky traffic, time-fraction approximations are **rough estimates only**. Exact accounting divides observed bad events by total budget count across the relevant window. Never assume "14.4× burn for 1h = exactly 2% bad-request budget" when hourly traffic varies 100× between day and night.

## 9. Multi-Window Burn-Rate Alerts: Catching Both Fast and Slow Failures

A common 30-day SLO alerting strategy pairs a **long window** with a **short window** to catch real outages without paging on brief spikes.

Initial design example:

| Alert Tier | Burn Rate | Long + Short Windows | Purpose |
| --- | ---: | --- | --- |
| Critical fast burn | > 14.4× | 1 hour and 5 minutes | Catch rapid budget-draining outages |
| Critical sustained burn | > 6× | 6 hours and 30 minutes | Catch multi-hour degradation |
| Warning slow burn | > 3× | 1 day and 2 hours | Open tickets before budget runs out |
| Warning chronic | > 1× | 3 days and 6 hours | Catch small persistent errors |

These pairs follow **common SRE patterns** and should be tuned to traffic scale, on-call shifts, business impact, evaluation cadence, and response times. For low-traffic services, burn ratios fluctuate widely; require minimum sample counts and add synthetic probes or longer windows.

### Why Two Windows?

- The **long window** confirms sustained impact over a meaningful period.
- The **short window** confirms the outage **is still active**, preventing pages for an issue that already resolved.

For example, if a 100% outage lasted 10 minutes and recovered: the 1-hour window still shows high error rates, while the latest 5-minute window is clean; **do not wake on-call just because the long window still carries history** when nothing remains broken.

### Do Not Rely Only on Burn Rate When Traffic Drops to Zero

A service receiving zero requests produces an undefined `0/0` error ratio even during a total outage. Pair burn-rate rules with **black-box probes**, traffic-drop detectors, and independent availability checks so services cannot silently vanish from dashboards.

## 10. Prometheus Examples: Error Ratios and Burn-Rate Rules

Suppose a Java service exports **standardized, verified** counters:

```text
learning_api_requests_total{service="learning-api", outcome="success"}
learning_api_requests_total{service="learning-api", outcome="error"}
```

These metric names are **illustrative proposals**, not built-in defaults of Spring Boot, Micrometer, or Redis exporters. Applications must define success/error and eligible sets consistently, excluding ineligible traffic from denominators.

Illustrative Prometheus recording and alerting rules:

```yaml
groups:
  - name: learning-api-slo
    interval: 30s
    rules:
      - record: learning_api:bad_ratio:rate5m
        expr: |
          sum(rate(learning_api_requests_total{service="learning-api",outcome="error"}[5m]))
          /
          clamp_min(sum(rate(learning_api_requests_total{service="learning-api"}[5m])), 1e-9)

      - record: learning_api:bad_ratio:rate1h
        expr: |
          sum(rate(learning_api_requests_total{service="learning-api",outcome="error"}[1h]))
          /
          clamp_min(sum(rate(learning_api_requests_total{service="learning-api"}[1h])), 1e-9)

      - alert: LearningApiFastErrorBudgetBurn
        expr: |
          (learning_api:bad_ratio:rate1h > 14.4 * 0.001)
          and
          (learning_api:bad_ratio:rate5m > 14.4 * 0.001)
        for: 2m
        labels:
          severity: critical
          service: learning-api
        annotations:
          summary: "Learning API burning error budget too fast"
          description: "Inspect API SLI and Redis/Java dependencies"
```

**Review carefully before production use:**

- This assumes `success` and `error` cover **all eligible requests**; if exporters also emit `outcome="cancelled"`, align with your SLI contract.
- `clamp_min(..., 1e-9)` prevents division by zero yet creates no valid signal when traffic is zero. Add **total-request volume gating**, health probes, and separate missing-metrics alerts.
- This shows only the **fast-burn branch**; a complete setup includes 6h/30m, 1d/2h, and slow-burn/ticket rules.
- Across multiple regions or tenants, decide whether SLOs must alert per region/tenant or aggregated; one failing region can be masked by healthy high-volume regions.
- Counter resets on JVM restarts must be handled via `rate()`, never raw counter subtraction.
- Test rules against historical data, synthetic faults, and Alertmanager routing before enabling paging.

### Illustrative Volume Gating

You can add a 5-minute request-volume guard:

```promql
sum(increase(learning_api_requests_total{service="learning-api"}[5m])) > 100
```

`100` is an example based on traffic scale. Because `increase` extrapolates across scrape boundaries, it is not an exact integer event count. Ensure gating does not hide total outages in low-volume regions; back those up with black-box probes and low-traffic policies.

## 11. Redis Thresholds: Symptoms, Saturation, and Causes

Redis exposes many key metrics, yet thresholds must derive from business behavior and capacity tests.

| Monitoring Area | Signals | Starting Threshold / Condition Ideas |
| --- | --- | --- |
| Availability | Exporter/probe cannot connect | Page if API SLI also degrades or primary is critical; monitor telemetry loss separately |
| Client latency | Java-side Redis command RTT p95/p99 | Compare against operation baseline/SLO, gated by sample count |
| Memory | `used_memory`/`maxmemory` and RSS/cgroup | Warn as headroom shrinks; critical on OOM/`noeviction` or near hard limit |
| Eviction | Rate of evicted keys | Acceptable for caches; severe for non-droppable state |
| Expiration | Expired keys, TTL patterns | Not an error alone; alert if abnormal expirations drop sessions |
| CPU | Main-thread/host CPU, command rate | Correlate with p99, queuing, and expected load |
| Connections | Connected, blocked, rejected connections | Alert alongside timeouts and pool exhaustion |
| Replication | Replica link/lag, failover state | Tune to RPO/RTO and promotability; vital for queues/state |
| AOF/RDB | `bgsave`/rewrite errors, fsync delays | Alert on durable datasets; inspect disks and backups |
| Streams | Pending count, oldest pending age, consumer lag | Align with processing deadlines and job completion rate |
| Cluster | Slot coverage, `FAIL`/`PFAIL`, `MOVED`/`ASK` | Separate planned resharding from lost availability |

Infrastructure alerts on Redis must never **replace** end-to-end SLIs. If Java waits 500 ms for a pool connection, API p99 jumps while Redis command runtime stays tiny—fix client pooling rather than scaling Redis CPU.

## 12. Memory Thresholds: Use Real Headroom, Not Just % of maxmemory

Redis tracks `used_memory`, `used_memory_rss`, `used_memory_peak`, `maxmemory`, and `mem_not_counted_for_evict`. Alerting must distinguish:

- **maxmemory**: Redis's logical eviction cap, not a hard ceiling on RSS/cgroup memory.
- **used_memory**: Redis allocator accounting, excluding certain non-evictable buffers.
- **RSS/cgroup**: actual resident RAM and container limit subject to fragmentation and CoW.
- **headroom**: spare memory required for traffic spikes, AOF rewrites, replication resyncs, RDB forks, and Java/network load.

```redis
INFO memory
INFO persistence
MEMORY STATS
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

### Two Distinct Thresholds for Two Workloads

**Cache with `allkeys-lru`:** `used_memory` may hover near `maxmemory` in steady state; moderate eviction with healthy hit ratio is fine. Focus alerts on falling hit rate, overloaded DB fallback, or degraded API p99.

**Stream job queue with `noeviction`:** approaching `maxmemory` causes OOM rejections on writes. Page early when growth rate + time-to-limit drops below engineering lead time to expand capacity; prioritize job-processing SLIs and rejected writes.

### When maxmemory Equals 0

In some Redis configurations, `maxmemory=0` means **no Redis-enforced memory cap** (behavior varies on older builds/platforms). Never divide `used_memory / maxmemory` then; monitor RSS against OS/container limits instead.

### Percentages Alone Do Not Tell the Whole Story

```text
Node A: used_memory/maxmemory = 92%
        growing 0.1%/week, good cache hits, normal policy eviction

Node B: used_memory/maxmemory = 65%
        growing 5%/hour, AOF rewrite pending, noeviction

Node B may require urgent action sooner than Node A.
```

## 13. Connection, Output Buffer, and Blocked Client Thresholds

Redis manages client counts, query buffers, output buffers, and Pub/Sub or replica sockets. Useful read commands:

```redis
INFO clients
CLIENT LIST
INFO memory
CONFIG GET maxclients
CONFIG GET client-output-buffer-limit
```

**Warning/critical signals to watch:**

| Metric / Symptom | Meaning | Action |
| --- | --- | --- |
| `connected_clients` rising fast | Connection leak or traffic surge | Compare app instances, pool configs, reconnects |
| `rejected_connections` rising | Redis rejecting connections at limits | Check `maxclients`, file descriptors, API errors |
| High `blocked_clients` | Blocking calls like `XREADGROUP`/`BLPOP` or waits | Separate **expected** blocking from capacity starvation |
| Client output buffers growing | Slow client, replica, or Pub/Sub consumer | Shrink payloads, add backpressure, fix slow consumer |
| Java pool wait rising | Undersized/shared pool or traffic burst | Measure contention before touching `maxclients` |

**Never alert solely on `blocked_clients > 0`** when 100 workers run `XREADGROUP BLOCK` by design. Alert when counts exceed normal worker baselines, job latency rises, or throughput falls.

Slow Pub/Sub subscribers can be disconnected by `client-output-buffer-limit` and **miss messages while offline**; when guaranteed delivery is required, use Streams with recovery rather than raising buffer limits indefinitely.

## 14. Replication, Failover, and Durability: Alerting by RPO/RTO

Redis replication is asynchronous by default. Replica lag raises the risk of losing ACKed writes if the primary dies. Yet lag metrics alone cannot specify exact write loss; validate RPO through drills.

```redis
INFO replication
INFO persistence
INFO server
```

**Monitor:**

- Replica link up/down, offsets/lag, and count of healthy promotable replicas.
- Primary role flips and Sentinel/Cluster failover events.
- `rdb_last_bgsave_status`, snapshot errors, and last successful snapshot time.
- `aof_enabled`, rewrite status, pending/delayed fsyncs, and disk saturation.
- Backup age, checksum/restore drill status, and offsite copies.
- API reconnects/timeouts, observed business RTO, and reconciliation of ACKed writes.

### Tiering Replication and Durability Alerts

**Page immediately:** API cannot write critical state to Redis; Redis Cluster lacks slots and returns errors; failover fails and breaches API SLO.

**Warning/ticket:** replica lag climbs steadily or backup age exceeds policy while APIs remain healthy, leaving time to respond within RPO/DR plans.

**Do not page just because an RDB save started:** that is normal background work. Page on sustained failures, SLO impact, or RPO exposure.

### Redis Sentinel vs. Cluster

- Sentinel monitors primary–replica groups and elects a new primary via quorum/majority.
- Redis Cluster shards keys by hash slots and runs built-in failover/membership.
- Cluster alerts evaluate `cluster_state` and `cluster_slots_fail`/`pfail`; Sentinel alerts inspect `SENTINEL CKQUORUM` and replica health.
- **Never apply Sentinel metrics to a Cluster without Sentinel**, nor treat a healthy Sentinel as proof the API is serving traffic.

## 15. Stream Backlog, Consumer Groups, and Processing Lag

Redis Streams have two distinct metrics to separate:

1. **Stored entries:** `XLEN` or Stream metadata reports total entries retained in the key.
2. **Entries awaiting consumer-group completion:** `XPENDING` and `XINFO GROUPS`/`CONSUMERS` track delivery, pending counts, and consumers.

```redis
XLEN lab:monitor:jobs
XINFO STREAM lab:monitor:jobs
XINFO GROUPS lab:monitor:jobs
XINFO CONSUMERS lab:monitor:jobs group:worker
XPENDING lab:monitor:jobs group:worker
```

**Commands require existing keys/groups.** These examples illustrate a lab namespace; do not run `XINFO CONSUMERS` or `XPENDING` on nonexistent groups.

### Why XLEN Does Not Equal Unprocessed Backlog

`XLEN` counts **total entries still in the Stream**. Entries already `XACK`ed stay in the Stream until trimmed or deleted, so `XLEN=1,000,000` does not mean 1 million jobs await processing. Conversely, entries trimmed away may still leave pending IDs in consumer groups depending on version/trim policy, complicating payload recovery.

### Useful Alerts for Job Queues

- **Oldest unprocessed job age** exceeds business deadlines (e.g., emails must go out within 2 minutes).
- **Pending idle time** exceeds recovery threshold after a consumer crash.
- **Retry rate**, DLQ volume, handler failures, and job completion ratio.
- **Consumer lag/growth** relative to arrival rate, accounting for Redis version and `XINFO` lag semantics.
- **Retention horizon** remains longer than the slowest consumer lag—never trim blindly just to tidy charts.

If workers are slow downstream, adding more workers can overwhelm the database or email provider. Measure external downstream capacity and enforce concurrency limits, retries/backoff, and idempotency.

## 16. Growth Trends: Don't Look Only at Current Values

A Redis instance running fine today may hit limits in 10 days. Looking only at instantaneous gauges like `used_memory = 70%` fails to show **how much time remains to act**.

Signals to track as time series:

| Resource / State | Current Metric | Trend Needed |
| --- | --- | --- |
| RAM | `used_memory`, RSS, `maxmemory` | Bytes/day growth, hourly peaks, post-deploy jumps |
| Keyspace | Key count, key sizes, TTL distribution | New keys/day, hot keys, tenant growth |
| AOF/RDB | File sizes, fsync delays, backup age | Disk growth/week, restore duration |
| Streams | `XLEN`, pending, oldest job age | Arrival rate minus completion rate, retention horizon |
| Clients | `connected_clients`, output-buffer memory | Connections per instance/tenant and peak concurrency |
| Replication | Lag/offsets, reconnects, full resyncs | Network load growth, shrinking failover margin |
| Redis Cluster | Per-primary memory/CPU, slot distribution | Hot shards or fast-growing segments |
| Java | Pool wait, p95/p99, retries/errors | Latency scaling under traffic and saturation |

### Distinguishing Growth from Seasonality

An e-learning platform may see 5× higher traffic during evening study hours than overnight. Comparing just 09:00 and 21:00 mistakes **diurnal seasonality** for **long-term growth**.

Approach:

1. Measure across multiple full cycles (days/weeks) aligned with workload rhythms.
2. Compare matching hours of the day, or track weekly peak percentiles and rolling medians.
3. Annotate deploys, data backfills, TTL/retention changes, and shard moves.
4. Separate **organic data growth** from memory leaks, exporter resets, or buffer bloat.
5. Never extrapolate linear trends blindly across marketing campaigns or course-launch spikes.

### Illustrative Time Series

```text
Week 1 (same weekday peak):  4.0 GiB
Week 2 (same weekday peak):  4.7 GiB
Week 3 (same weekday peak):  5.4 GiB
Week 4 (same weekday peak):  6.1 GiB

Approx weekly growth = 0.7 GiB/week
```

This shows a **roughly linear** trend across four hypothetical points. If Redis jumps 1.5 GiB once after a TTL change and plateaus thereafter, do not fit a straight line across the step jump and forecast endless growth.

## 17. Forecasting Time-to-Threshold: Time-to-Exhaustion

Simple linear forecast formula:

```text
UsedNow = current usage
Limit = threshold to avoid
GrowthPerDay = positive average growth rate after cleaning anomalies

TimeToLimitDays =
  (Limit - UsedNow) / GrowthPerDay
```

Hypothetical example:

```text
UsedNow = 6 GiB
SafeOperationalLimit = 12 GiB
GrowthPerDay = 0.5 GiB/day

Headroom = 12 - 6 = 6 GiB
TimeToLimit = 6 / 0.5 = 12 days
```

If operations need 7 days to provision RAM, reshard, or refactor schemas, **an alert 7 days out is not noise**—it is the minimum lead time needed to act before saturation.

### Formula Pitfalls

- When `GrowthPerDay <= 0`, dividing produces no meaningful exhaustion forecast.
- With strong daily peaks, forecast from **peak baselines** rather than daily averages.
- Under steady cache eviction, `used_memory` stays flat even while key churn and DB fallback climb.
- `maxmemory` is not OS RSS; AOF/RDB CoW and buffers can spike RAM above linear projections.
- When usage sits close to limit and growth is erratic, alert on **current usage + forecast error margin** rather than waiting for smooth regression lines.

### PromQL `predict_linear`

In Prometheus:

```promql
predict_linear(redis_memory_used_bytes{job="redis"}[7d], 14 * 24 * 3600)
```

This forecasts the series **14 days into the future** using linear regression over the trailing 7 days. `redis_memory_used_bytes` is a common example metric name; verify exact names and labels in your setup.

Never wire this forecast directly to **unconditional autoscaling**. Restarts, churn, metric resets, reshards, snapshots, or workload shifts skew regressions. In Redis Cluster, forecast **per primary/shard** rather than summing across shards and masking a hot shard.

## 18. Forecasting Beyond RAM: AOF, Streams, and Connection Pools

### AOF and Disk

Track AOF size (typically from `INFO persistence`) alongside free host/container disk space. AOF files grow before compaction and shrink abruptly after rewrite, causing naive linear file-size forecasts to false-alarm.

Dangerous conditions:

- Free disk shrinks steadily with time-to-full shorter than expansion lead time.
- AOF rewrites fail, leaving files growing uncompacted.
- Fsync delays increase and write p99 degrades alongside disk saturation.
- RDB backups consume disk without leaving headroom for rewrite/temp files.

**Never alert on a single absolute `aof_current_size`** across instances with different dataset sizes. Watch growth, free disk headroom, restore times, and persistence errors.

### Streams and Backlogs

Suppose arrival rate is 8,000 events/minute and worker completion rate is 7,500 events/minute:

```text
Net backlog growth ≈ 8,000 - 7,500 = 500 events/minute
After 60 minutes: 30,000 additional unprocessed events
```

This holds when arrivals and completions count the same logical events without retry/duplicate noise. **Never substitute `XLEN` for unprocessed backlog** if the Stream retains ACKed entries.

Measure:

- Producer arrival rate.
- Worker completion rate **after valid business side effects**.
- Oldest unprocessed age and job deadlines.
- Retry/DLQ rates.
- Stream retention and pending state.
- Downstream system capacity (email provider, SQL, object storage), not just Redis CPU.

### Connection Pools

Track `Java instances × max pool size` against server `connected_clients`. After scaling out, each new pod adds connections; forecast totals from pod/VM counts and pool settings. Never raise `maxclients` blindly when client-buffer RAM or file descriptors are the real limit.

## 19. Prometheus: Illustrative Redis Infrastructure Alert Rules

Below are **conditional examples** using common Redis exporter metric names. Verify your `/metrics` output: metric names, labels, counter/gauge semantics, and exporter behavior may differ.

```yaml
groups:
  - name: redis-capacity
    rules:
      - alert: RedisMemoryHeadroomLow
        expr: |
          (redis_memory_max_bytes{job="redis"} > 0)
          and on(instance)
          (
            redis_memory_used_bytes{job="redis"}
            /
            redis_memory_max_bytes{job="redis"}
            > 0.90
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Redis memory near maxmemory"
          description: "Inspect policy, RSS/CoW, trend, and application SLO"

      - alert: RedisMemoryForecastHigh
        expr: |
          (redis_memory_max_bytes{job="redis"} > 0)
          and on(instance)
          (
            predict_linear(redis_memory_used_bytes{job="redis"}[7d], 7 * 24 * 3600)
            > 0.95 * redis_memory_max_bytes{job="redis"}
          )
        for: 30m
        labels:
          severity: warning
        annotations:
          summary: "Redis forecast to reach 95% maxmemory within 7 days"
          description: "Review growth, workload, headroom, and scaling plan"
```

### Explaining Example Limitations

- These rules are **reference templates**; not every Prometheus/exporter build shares identical labels or guarantees `redis_memory_max_bytes` exists.
- `and on(instance)` assumes matching `instance` labels; if multiple Redis jobs share hosts/ports, include unambiguous `cluster`/`instance`/`role` labels or recording rules.
- When `maxmemory=0`, skip the ratio and alert against RSS and container limits instead.
- A 7-day `predict_linear` needs sufficient history; after only 10 minutes of scraping, a 7-day projection is meaningless.
- `90%`, `95%`, and `7d` are **examples**, not universal safety thresholds.
- Prometheus rules require **syntax validation and unit/integration rule tests** against realistic data before enabling paging.

### Counter Rates vs. Gauge Trends

Use `rate(counter[5m])` for cumulative events like connection rejections, evictions, or API errors; use current value, `avg_over_time`, `max_over_time`, or forecasts for **gauges** like `used_memory` and `connected_clients`.

**Never apply `rate` directly to capacity gauges** assuming counter semantics. For gauge slope, use `deriv`/regression with explicit assumptions; flag resets/reshards so negative drops are never misread as "negative events."

## 20. Exporters Do Not Replace Native Commands or Data-Quality Checks

Direct Redis inspection commands:

```redis
INFO server
INFO stats
INFO memory
INFO clients
INFO persistence
INFO replication
INFO commandstats
LATENCY HISTOGRAM
SLOWLOG GET 10
```

In Redis Cluster:

```redis
CLUSTER INFO
CLUSTER NODES
CLUSTER SHARDS
```

In Redis Sentinel (sent to the **Sentinel port**):

```redis
SENTINEL CKQUORUM mymaster
SENTINEL MASTER mymaster
```

Do not run every command on every scrape if the exporter already gathers what is needed: weigh scrape cost, ACLs, frequency, and version support. Some commands return large payloads and create overhead if polled too aggressively.

### Telemetry Quality Needs Its Own SLO

- Are scrape endpoints healthy? Were samples dropped during Redis or exporter restarts?
- Are clocks synchronized across Java, Redis, Prometheus, and Alertmanager?
- Do target labels stay stable across restarts, failovers, and reshards?
- Does the exporter track primary/replica accurately after role flips?
- Do counters reset or double-count across exporter restarts?
- Are metrics dropped due to cardinality limits, scrape timeouts, or config caps?
- Does `up=0` mean an exporter/network fault or an actual Redis outage?

**Never assume missing metrics equal 0.** When scrapes fail, charts can show zero errors while visibility is completely blind. Maintain dedicated **no-data** alerts and black-box probes.

## 21. Java Micrometer: Connecting Redis to Application SLIs

In Java/Spring services, record business counters and timers using Micrometer (or equivalent instrumentation). Illustrative example:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.TimeUnit;

public class LearningApiTelemetry {
    private final MeterRegistry registry;
    private final Counter successes;
    private final Counter failures;
    private final Timer redisReadTimer;

    public LearningApiTelemetry(MeterRegistry registry) {
        this.registry = registry;
        this.successes = Counter.builder("learning.api.requests")
                .tag("service", "learning-api")
                .tag("outcome", "success")
                .register(registry);
        this.failures = Counter.builder("learning.api.requests")
                .tag("service", "learning-api")
                .tag("outcome", "error")
                .register(registry);

        this.redisReadTimer = Timer.builder("learning.redis.read")
                .description("Client-observed Redis read latency")
                .publishPercentileHistogram()
                .tag("operation", "get_course")
                .register(registry);
    }

    public String readCourse(RedisReadOperation operation) {
        long startNs = System.nanoTime();
        try {
            String result = operation.execute();
            // Only mark request as successful here if the business contract
            // considers this operation a successful eligible request.
            successes.increment();
            return result;
        } catch (RuntimeException ex) {
            failures.increment();
            throw ex;
        } finally {
            redisReadTimer.record(
                    System.nanoTime() - startNs, TimeUnit.NANOSECONDS);
        }
    }

    @FunctionalInterface
    public interface RedisReadOperation {
        String execute();
    }
}
```

### How to Read This Example

- Micrometer's Prometheus registry rewrites names like `learning.api.requests` and `learning.redis.read` according to naming conventions (e.g., `learning_api_requests_total`); inspect actual `/metrics` output rather than guessing from Java strings.
- This is a **demo instrumentation** around a single `GET`. In real systems, measure SLIs at the **HTTP/service boundary**; counting success immediately after a Redis `GET` does not prove the entire API response succeeded.
- In `finally`, the timer records **latency for failed calls too**; on dashboards, separate success/failure outcomes via tags or dedicated timers if needed.
- Never attach `userId`, `sessionId`, `requestId`, or unique `redisKey` values as metric labels: cardinality explodes, costs soar, and sensitive data leaks.
- If your Java framework already auto-instruments the Redis client, avoid **double-counting** a single call across multiple timers and inflating throughput.
- `publishPercentileHistogram()` enables buckets, yet actual bucket boundaries and labels depend on registry configuration; verify bucket counts, boundaries, memory overhead, and p99 precision.

### Timing Pool Wait and API Latency

To diagnose p99 thoroughly, pair Redis command timers with **connection acquisition wait**, client retries/backoff, and end-to-end API duration. Those reveal why users time out even when Redis server latency stays low.

## 22. Limiting High-Cardinality Labels and Monitoring Cost

Redis keys often embed tenants, course IDs, user IDs, session IDs, emails, or UUIDs. Putting full keys into metric labels:

```text
redis_get_duration_seconds{key="session:user:1"}
redis_get_duration_seconds{key="session:user:2"}
...
redis_get_duration_seconds{key="session:user:1000000"}
```

creates a million time series that can overload Prometheus/TSDB, inflating RAM, disk, and query latency. Group by **key class** or operation instead:

```text
key_class="session"
key_class="course_cache"
key_class="leaderboard"
operation="get"
service="learning-api"
cluster="learning-prod"
region="region-a"
```

Keep even these dimensions bounded so total combinations stay modest. Redis Cluster has 16,384 slots, so **avoid tagging every request with `slotId`**; aggregate by primary/shard or monitor specific target slots selectively.

### Where Should Detailed Per-Request Context Live?

- Metrics: low-cardinality aggregates.
- Traces: individual request paths with sanitized Redis spans.
- Logs: errors and safe workflow IDs under strict retention/ACLs—never tokens or sensitive plaintext.
- Profiling: CPU/allocator/GC hotspots when needed.

Never abuse Prometheus labels as a detailed log store. Conversely, aggregate metrics alone cannot pinpoint why one individual message got stuck.

## 23. Seasonal Thresholds, Anomaly Detection, and Lead Time

A static alert like:

```text
Memory > 80% for 5 minutes -> warning
Memory > 90% for 5 minutes -> critical
```

gets noisy if an app predictably peaks at 90% every evening at 20:00 before TTLs expire it back to 50%. Better approaches:

- Use day-of-week / hour-of-day baselines when seasonality is strong.
- Combine **current level**, **slope**, **headroom**, **time-to-limit**, and **SLO symptoms**.
- Account for planned events: backfills, releases, reshards, `BGSAVE`, AOF rewrites.
- Set alerts around **required operational lead time**: 30 minutes for failover, 2 days to tune TTLs, 14 days to procure RAM/cluster nodes.
- Tune false-positive and false-negative rates against incident history.

**However**, continuously updating adaptive baselines can normalize a prolonged failure. Always retain **hard safety guardrails** like minimum free disk, error budget burn, no-data, and job deadlines; adaptive detection should only supplement them.

### Time-to-Action Beats Any Single Pretty Number

```text
TimeToLimit = 5 days
OperationalLeadTime = 7 days
=> Open ticket / escalate NOW, even if used_memory is only 72%.

TimeToLimit = 60 days
OperationalLeadTime = 7 days
=> Monitor growth trend; no page needed yet.
```

When growth is unstable or data is sparse, flag "low forecast confidence" and act on concrete headroom rather than trusting a shaky regression line.

## 24. Error Budget Policy: What Decisions Does the Budget Drive?

Error budgets are not just "40% consumed" dashboard badges. They balance **feature velocity** against **reliability** using pre-agreed rules.

Example organizational policy:

| Budget Status | Appropriate Operational Action |
| --- | --- |
| Ample budget remaining, burn steady | Continue normal releases; invest in reliability items on backlog |
| Burn rising or large share lost rapidly | Investigate root cause; prioritize alerts and hotfixes |
| Budget nearly exhausted before window ends | Tighten change controls on high-risk releases; prioritize SLI fixes |
| Budget exceeded | Incident review; consider freezing risky releases until quality recovers; handle exceptions explicitly |

This is an **example policy**, not a rigid mandate for every team. Security patches, critical bug fixes, and legal/compliance updates still require risk-based review even when budgets are exhausted.

### Avoid "Gaming the Numbers" to Keep SLOs Green

Never strip real failed requests from the denominator post-incident just to make budgets look healthier. Never raise timeouts to 30 seconds just to reduce HTTP 5xx counts while breaking latency SLOs and user experience. Never treat "missing scrape data" as zero errors.

A trustworthy SLI has a **stable, auditable definition** with versioned history for any changes.

## 25. Alertmanager: Routing, Grouping, Inhibition, and Runbooks

Alertmanager receives Prometheus alerts and routes notifications by severity, team, on-call rotation, and active silences.

### Example Routing Logic

```text
Critical burn-rate (learning-api)
        |
        v
Page primary on-call + incident channel
        |
        +-- group by service=learning-api, cluster=redis-learning
        |
        +-- deduplicate across multiple failing pods
        |
        +-- link dashboard, runbook, trace exemplar
        |
        +-- post-recovery: close + incident review

Warning forecast headroom low
        |
        v
Ticket / ops Slack channel; do not page at 2:00 AM
```

**Never page and open separate tickets for 30 independent pods** all failing due to the same Redis primary. Grouping and inhibition suppress duplicates without hiding distinct critical failures.

### Every Alert Needs Actionable Annotations

A useful alert includes:

- Clear impact-focused title, e.g., "Learning API burning error budget at 14.4×".
- Dashboard link pre-filtered by `service`/`cluster`/`region`.
- Runbook link and owning team/person.
- SLI, time window, current value/threshold, and sample count.
- Initial checks and escalation criteria.
- Explicit recovery criteria—never just "restart Redis."

Alerting configuration is **production code**: lint syntax, test rule evaluations, and test notification delivery. Never turn on paging from untested sample YAML.

## 26. Sample Runbook: API Slow Due to Redis, Fast Error-Budget Burn

**Trigger:** `learning-api` error-budget burn exceeds fast-burn threshold; Redis client p99 also rising.

### First Objective

Confirm real user impact, blast radius, active error state, and recovery criteria. Never start by running `FLUSHALL`, restarting all Redis nodes, or arbitrarily bumping `maxmemory`.

### Investigation Steps

1. **SLI:** confirm error ratio, latency, request volume, affected regions, endpoints, and start time.
2. **Java:** check connection pool wait, retries, GC, Redis client reconnects, timeouts, and in-flight counts.
3. **Redis:** check `INFO stats`, `INFO clients`, `INFO memory`, `LATENCY HISTOGRAM`, `SLOWLOG GET 10`.
4. **Storage/persistence:** check `INFO persistence`, AOF fsyncs, snapshots/rewrites, and OS disk latency.
5. **Replication/cluster:** check `INFO replication`; in Cluster check `CLUSTER INFO`, slot coverage/`FAIL`, and `MOVED`/`ASK`; in Sentinel check quorum from Sentinel endpoints.
6. **Workload:** check hot keys, batch sizes, Lua/Functions, large `HGETALL`/`LRANGE`, Stream pending counts, and timeouts.
7. **Safe mitigation:** rate-limit, roll back recent deploy, trim concurrency, fix pooling, fail over per runbook if warranted, or scale capacity with verification.
8. **Verify:** API SLI and burn rate return within bounds, Redis/Java p95/p99 recover, and pending jobs reconcile.
9. **Post-incident:** record budget burned, root cause, timeline, action items, and threshold refinements.

Remember: restarting Redis wipes caches, spikes DB load, disrupts pending job states, and lengthens RTO. Never treat restart as a universal fix for high p99.

## 27. Sample Runbook: Rapid Redis Capacity Growth

**Trigger:** RAM or disk forecast to saturate within 7 days, or current headroom falls below operational lead time.

### Grouped Investigation

```redis
INFO memory
MEMORY STATS
INFO keyspace
INFO clients
INFO replication
INFO persistence
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

Questions to answer:

- Is `used_memory_dataset` growing, or only RSS/fragmentation/buffers?
- Did key counts or sizes shift due to retention, TTLs, or a recent release?
- Are Streams untrimmed, pending un-ACKed, or Pub/Sub subscribers slow?
- Are replica resyncs or AOF rewrites temporarily inflating memory?
- Does one Redis Cluster primary hold more hot slots than others?
- Is eviction normal, or harming hit rate and SLIs?
- Can retention be shortened safely without losing critical jobs?

### Phased Mitigations

| Immediate | Follow-Up | Long-Term |
| --- | --- | --- |
| Trim error-driven backlogs, throttle bursts, verify zero data loss | Optimize encodings/key schemas, TTL/retention, output buffers, and pools | Add RAM/primaries, reshard, separate caches from critical state, formalize capacity reviews |

Never switch a Redis instance holding critical Stream jobs to `allkeys-lru` just to "lower `used_memory`." Evicting unprocessed job keys causes business data loss.

## 28. Weekly Report: Trends, SLOs, and Capacity Risks

A weekly operational summary can cover:

| Area | Metrics to Report | Evaluation |
| --- | --- | --- |
| SLO | Availability SLI, latency SLI, remaining error budget | Met rolling target? Which burn/incidents consumed the most budget? |
| Throughput | API requests/s, Redis ops/s | Week-over-week growth; peak load? |
| Latency | p50/p95/p99 by endpoint / Redis command | Did tails grow with traffic or after a deploy? |
| Reliability | Replica lag/failovers, persistence/backup status | Any RPO/RTO breaches or recovery gaps? |
| Capacity | Memory/RSS/`maxmemory`, disk, connections, CoW | Time-to-limit vs. lead time? |
| Cache | Hit ratio, evictions, downstream DB fallback | Did evictions hurt API SLIs? |
| Streams | Oldest pending age, completion rate, DLQ | Any backlog exceeding deadlines? |
| Alert quality | Actionable pages, false positives, MTTD/MTTR | Do thresholds or runbooks need tuning? |

**Example weekly summary conclusion:**

> Learning API maintained its 99.9% availability SLO, yet consumed 65% of its error budget across two timeout incidents. Redis memory grew by an average of 0.4 GiB/day on primary B; against the chosen operational cap, 9 days of runway remain. The team will prioritize fixing connection-pool contention and reviewing TTL/retention before expanding capacity. This is a hypothetical scenario illustrating report format, not data from a real system.

Every useful report ties **recommendations to owners, deadlines, and evidence**. Avoid dashboards with hundreds of charts that produce zero decisions or assigned actions.

## 29. Hands-On Practice: Designing Evidence-Based Alerts

Use only authorized lab or staging Redis. Never trigger failovers, inject heavy load, alter eviction/persistence, or delete data in shared/production Redis to test alerts.

### Exercise A — Calculating Error Budget

SLO is 99.9% over 30 days across 3 million eligible requests. The window currently has 1,800 bad requests.

1. Compute the total budget count and remaining requests.
2. Compute percentage of budget consumed.
3. If another 1,500 bad requests occur before old requests age out (assuming total eligible requests stay constant), does the SLO still pass?
4. Why can you not substitute 43.2 minutes of downtime for a request-count budget?

**Guided Answer:** budget count 3,000; 60% consumed, 1,200 remaining. Adding 1,500 brings bad requests to 3,300 against 3M, overspending by 300 requests—SLO fails.

### Exercise B — Calculating Burn Rate

SLO is 99.9%. Over 1 hour, 0.6% bad events are observed.

1. What is the allowed bad ratio?
2. What is the burn rate?
3. If workload stays steady and that error rate lasts 6 hours within a 30-day window, estimate the share of budget burned.
4. Why can time-fraction estimates fail when hourly traffic fluctuates sharply?

**Guided Answer:** allowed ratio 0.1%; burn rate 6×; `6 × 6 / 720 = 5%` of budget assuming steady traffic/rate.

### Exercise C — Multi-Window Alert

An API outage returns continuous 5xx for 10 minutes and then recovers. Design alert logic:

- 1-hour long window checking burn > 14.4×.
- 5-minute short window checking burn > 14.4×.
- Include volume gating and a no-data probe.
- Specify severity, owner, and alert-closure verification.

Why does checking only the 1-hour window keep paging after recovery, while checking only 5 minutes is overly sensitive under low volume?

### Exercise D — Memory Forecasting

A Redis primary uses 6 GiB against a 12 GiB operational limit, growing nearly linearly at 0.5 GiB/day.

1. Calculate headroom.
2. Calculate time-to-limit.
3. If scaling takes 7 days, at how many days remaining should the alert open a ticket?
4. List at least three assumptions that could invalidate this forecast.

**Guided Answer:** 6 GiB headroom, 12 days; tickets must open with sufficient lead time—at least 7 days plus risk margin.

### Exercise E — Cache Eviction vs. Stream Backlog

A cache node sits at `used_memory/maxmemory=95%` with rising evictions, yet API p99 and cache hit rate stay steady. Another node holds a Stream queue at 70% RAM, yet job backlog grows by 500/min and oldest pending exceeds its deadline.

Decide which alert should Page and which should open a Ticket. Justify from **user-facing SLIs** and data criticality rather than comparing `95% > 70%`.

### Exercise F — PromQL and No-Data Detection

Diagram an exporter -> Prometheus -> Alertmanager -> on-call pipeline. Write expressions/logic for:

1. 5-minute API 5xx error ratio.
2. 14.4× burn rate using 1h long + 5m short windows.
3. Warning when memory is forecast to exceed 95% within 7 days.
4. Missing Redis scrape alert distinguishing exporter down from Redis down.
5. Bounded `service`, `cluster`, `instance`, and `operation` labels preventing cardinality explosion.

Test rules against simulated data; never deploy untested rules straight to production.

### Exercise G — Incident Review and Budget Policy

Given this hypothetical timeline:

```text
09:00  API 5xx starts rising
09:04  Fast burn alert fires
09:06  On-call confirms Redis pool exhausted
09:14  Release rolled back
09:18  API SLI recovers
09:30  Redis client p99 returns to baseline
```

Calculate MTTD from hypothetical onset, time to mitigation, propose how to store the timeline, and list one preventive control. If this incident burned 40% of the SLO budget, should release policy adjust? Explain in terms of risk.

## 30. Self-Check Questions

1. How do SLI, SLO, SLA, and error budget differ?
2. Why does a successful Redis `PING` not prove the API meets its SLO?
3. For a request-based SLO, should the denominator include every user-caused HTTP 4xx?
4. How does a threshold-based latency SLI differ from a dashboard p99 chart?
5. How many minutes of time-based error budget does a 99.9% 30-day SLO allow?
6. Why is a time-based budget not automatically interchangeable with a request-based budget?
7. What do burn rates of `1×` and `14.4×` mean?
8. Why should burn-rate alerts pair a long window with a short window?
9. If the long window still fails while the short window is healthy, how should paging behave?
10. Why do low-traffic services need volume gating and synthetic probes?
11. How do `used_memory`, RSS, and `maxmemory` differ?
12. Why can 95% `used_memory/maxmemory` sometimes be normal for a cache?
13. Why can 70% memory still be dangerous for a `noeviction` queue?
14. Are rising Redis `expired_keys` always an error?
15. Under which workloads are `blocked_clients` normal?
16. Why does `XLEN` not equal unprocessed Stream jobs?
17. What must be measured beyond `XPENDING` to verify jobs actually completed?
18. When one Redis Cluster primary is hot, why can Cluster-wide total memory mislead you?
19. What does `predict_linear` assume when forecasting time-to-exhaustion?
20. Why do AOF rewrites make linear file-size forecasts inaccurate?
21. Why must failed scrapes never be treated as a 0% error rate?
22. Which metrics separate a dead Redis node from a dead exporter?
23. Why should `userId` or full Redis keys never appear in metric labels?
24. Can global p99 be computed by averaging per-JVM p99 values?
25. Why should Alertmanager group and deduplicate pods failing for the same reason?
26. Why does every alert need a runbook and an owner?
27. When an error budget is nearly spent, how might an organization adjust release policy?
28. Why should failing requests never be dropped from an SLI just to make dashboards look green?
29. When Java p99 degrades while Redis server execution stays fast, where should you look?
30. What must a weekly report include to convert a growth trend into concrete action?

## 31. Summary

**Effective Redis monitoring goes beyond bare CPU, RAM, and connection thresholds.** Start from **user-facing SLIs**, define SLOs with explicit windows and eligible populations, and use **error budgets** and **burn rates** to separate urgent incidents from brief resolved blips. For critical issues, multi-window alerts and volume gating cut false positives while still catching rapid budget drain.

For **growth trends**, track memory/RSS slopes, Stream backlogs, AOF/disk growth, replica lag, and connection growth across business cycles. Forecasting **time-to-limit** against provisioning lead times matters more than any single point-in-time number—yet never trust linear regressions blindly across seasonality, reshards, or workload shifts.

Combine Redis `INFO`, `MEMORY STATS`, `LATENCY HISTOGRAM`, `CLUSTER INFO`, and Stream metrics with Java request/client instrumentation, Prometheus/Alertmanager, and runbooks. Every alert needs **impact, severity, owner, threshold/window, metric source, remediation steps, and recovery criteria**. Optimize for **reliability, data correctness, and actionability**, never just for making dashboards look green.

### References

- Redis Docs — [INFO command](https://redis.io/docs/latest/commands/info/): statistics for server, clients, stats, memory, replication, and persistence.
- Redis Docs — [LATENCY HISTOGRAM](https://redis.io/docs/latest/commands/latency-histogram/) and [Latency monitoring](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/).
- Redis Docs — [Memory optimization](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/) and [Key eviction](https://redis.io/docs/latest/develop/reference/eviction/).
- Redis Docs — [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/) and [XINFO GROUPS](https://redis.io/docs/latest/commands/xinfo-groups/).
- Redis Docs — [Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) and [Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).
- Prometheus documentation — [Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/), [Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/), [Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/).
- Google SRE Workbook — [Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) and [Error Budget Policy](https://sre.google/workbook/error-budget-policy/).
- Micrometer — [Documentation](https://docs.micrometer.io/micrometer/reference/): Java counters, timers, histograms, and exporter instrumentation.
