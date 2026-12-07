# Choosing Server or Agent Based on Local Querying, Rules, and Operations

## Lesson Objectives and Scope

In the **Agent Mode** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, the key system design question is not "is Agent lighter than Server?", but **where must metrics be queried, rules evaluated, and operated independently?** Prometheus Server and Prometheus Agent both use **pull/scrape**, service discovery, and relabeling, yet differ fundamentally in where storage lives, where PromQL runs, where recording/alerting rules evaluate, and how tightly operations depend on remote storage.

This lesson guides choosing based on business requirements, operational capabilities, failure modes, and real costs. Never treat Agent as "a smaller Prometheus Server that still runs everything." When Agent mode is enabled, Prometheus optimizes collection and **forwards via remote write**; it **provides no local PromQL/query API with data**, runs neither recording rules nor alerting rules, and keeps no **TSDB block storage for historical querying**. It still maintains a **dedicated WAL**, status endpoints, and scrape target observability; therefore saying Agent "writes nothing to disk" is also false.

After this lesson, learners can:

1. Distinguish Server and Agent capabilities using a matrix of mandatory requirements.
2. Trace data flows for **Server-only**, **Server + remote_write**, **Agent → remote backend**, and **hybrid** topologies.
3. Decide based on **local querying**, **recording rule evaluation**, **alerting rules**, **retention**, and survivability when central network/backend fails.
4. Understand the Agent WAL's role, retry/retention limits, and differences from Server TSDB blocks.
5. Determine exactly where to place Grafana datasources, query APIs, Alertmanager, remote rule evaluators, and self-monitoring dashboards.
6. Configure `--agent` and `--storage.agent.path` on current Prometheus, distinguishing legacy `--enable-feature=agent` syntax.
7. Run `promtool check config --agent` and inspect targets/SD/`/metrics`/readiness without probing APIs unsupported by Agent.
8. Choose between Kubernetes Operator `Prometheus` vs. `PrometheusAgent` and HA/sharding options.
9. Estimate CPU/RAM/disk/network resources, remote backend costs, high-cardinality warnings, and WAL limits.
10. Plan Server → Agent or Agent → Server migrations without assuming historical data automatically carries over.
11. Investigate network outages, receiver 429/5xx, queue backlog, source self-monitoring, and data gaps.
12. Complete a staging config inspection/validation lab, solve scenarios, and finish the acceptance checklist.

**Scope:** This lesson covers the **Prometheus server binary running in Server mode or Agent mode**. It is distinct from the commercial name "Grafana Agent" (a different product) or arbitrary OpenTelemetry Collectors. On Kubernetes, Prometheus Operator offers the `PrometheusAgent` CRD; that is a way to **manage Agent** via the Operator, not a new PromQL query engine. All commands, URLs, and numbers are examples not executed in the reader's environment. Version differences are noted explicitly, particularly Prometheus 2.x/3.x.

## 1. Quick Decision Summary Before Designing

**Choose Prometheus Server** when any of the following **must run locally on that host/cluster**:
- People or tools call `/api/v1/query`, `/api/v1/query_range` to run PromQL **directly against this instance**.
- Grafana must read metrics from **local Prometheus** even when the central site is unreachable.
- Recording rules must evaluate locally to generate aggregate series or satisfy local dependencies.
- Alerting rules must evaluate and keep firing local alerts via Alertmanager when disconnected from the central backend.
- You need **multi-hour/multi-day local history** with TSDB blocks, retention, and compaction for offline diagnostics.
- Network/remote-receiver incidents must be investigated by inspecting raw metrics in a local query engine.

**Choose Prometheus Agent** when **all** of the following hold:
- Work at the edge/cluster is primarily **service discovery + scrape + remote write**.
- PromQL/Grafana/rules/alerting already run **centrally or on a separate Server**.
- You accept that if the link/remote backend goes down, there is no local historical-query fallback from the Agent.
- A compatible remote-write receiver, security/tenant/retention/HA policies, and clear operational owners exist.
- Budget covers temporary WAL, retries/backpressure, label/series counts, and monitoring sender liveness independently from the destination.

**Choose a hybrid model** when you want both benefits for **separate responsibilities**: run Agents collecting across many edge clusters to a central backend while keeping one or a few **tightly scoped** Servers for mission-critical local metrics/rules. Hybrid does **not** mean automatically running both collectors on every target; if scraping the same target twice, define dedup/identity and cost.

## 2. Server vs. Agent Capability Matrix

| Capability | Server mode | Agent mode |
| --- | --- | --- |
| Scrape `/metrics` from targets | Yes | Yes |
| Static/file/Kubernetes/HTTP service discovery | Yes, per config and permissions | Yes, same SD/scrape engine |
| Target relabeling, metric relabeling | Yes | Yes |
| `remote_write` to compatible receiver | Yes, **optional** | Yes, core outbound data path |
| Local TSDB blocks/chunks/index, compaction | Yes | No full local TSDB blocks serving queries |
| Short-term recovery WAL | Yes, Server Head/TSDB WAL | Yes, Agent-specific WAL |
| Local PromQL instant/range queries | Yes | **No** |
| Local `/api/v1/query`, `/api/v1/query_range` as datasource | Yes | **Not usable for querying local data** |
| Local `rule_files` with recording rules | Yes | **Not executed** |
| Local alerting rules and `for` state | Yes | **Not executed** |
| Alertmanager notifications from local rule evaluator | Yes | **No** |
| Target/SD/status UI, `/metrics`, readiness | Yes | Yes, with query/rules disabled |
| Grafana querying this instance directly | Yes | No; point Grafana to another backend |
| Retain local history when receiver loses network | Yes per local retention | Only temporary WAL to **resend**, not to query |
| Offline troubleshooting via local PromQL | Yes | No |
| Data recovery when remote-write backend fails | Local blocks retain per retention, needs separate backfill process | Bounded by Agent WAL/retention/retries; cannot auto-backfill everything |
| RAM/CPU optimization at pure forwarding edge | Not specialized, though tunable | Usually more efficient without query engine/index |
| Long-term remote retention | Only with backend/remote integration | Only as provided by receiver/backend |

**Reading the "Yes" column in context:** Server can both store locally and remote write; there is no rule saying "if you use remote write, you must switch to Agent." Conversely, placing an Agent ahead of a remote receiver **does not create** querying/rules/retention on the receiver if that backend only ingests without serving those capabilities.

### 2.1. Three Common Misconceptions

1. **"Agent is still Prometheus, so PromQL still works."** No. Agent runs no local query engine. You need a Prometheus Server, Mimir/Cortex/Thanos query service, or compatible PromQL backend.
2. **"Enabling `remote_write` on Server disables local PromQL."** False. Server retains full local TSDB/querying/rules/alerting if configured; `remote_write` is an additional outbound stream.
3. **"Agent needs no disk."** False. Agent needs WAL, state, and a proper volume to survive retries/restarts; omitting a volume risks losing backlog on Pod replacement.

### 2.2. "Alerting" Must Be Split into Two Layers

- **Rule evaluator:** evaluates PromQL conditions per `evaluation_interval` and `for`; Server does this, Agent does not.
- **Alertmanager:** receives, groups, deduplicates, and routes alerts; Alertmanager itself **never replaces the rule evaluator**.

Deploying **only Agent + Alertmanager** will never generate an `up == 0` alert from Agent scrapes. A rule-evaluation engine must exist at the central backend or another Server, and alert delivery paths must be tested during network outages.

## 3. Data Architectures: Three Deployment Patterns

### 3.1. Local Server Only

```mermaid
flowchart LR
    T["Application / exporters"] --> S["Prometheus Server"]
    S --> TS["Local Head + WAL + TSDB blocks"]
    TS --> P["PromQL query engine"]
    P --> G["Grafana (local datasource)"]
    P --> R["Recording/alerting rule manager"]
    R --> AM["Alertmanager"]
```

Suited for a production cluster requiring immediate in-cluster querying and independent alerting. Tradeoff: operating disk retention, TSDB compaction, query engine CPU/RAM, and local high availability.

### 3.2. Server Both Local and Remote Write

```mermaid
flowchart LR
    T["Targets"] --> S["Prometheus Server"]
    S --> L["Local TSDB"]
    L --> Q["Local PromQL + rules"]
    S --> W["Server WAL → remote_write queue"]
    W --> B["Remote backend / long-term retention"]
    B --> C["Global Grafana / ruler (if present)"]
```

Server **does not lose** querying/rules merely by enabling `remote_write`. This often fits when:
- Local alerting and fast local dashboards are required.
- Global view/long-term retention centrally is still desired.
- You accept the resource cost of **both TSDB Server and remote-write sender**.

Avoid writing duplicate recording results if both local rules and central rules output the same metric name/labelset. Define clear source-of-truth/ownership for every rule.

### 3.3. Agent at Edge, Querying/Rules Centrally

```mermaid
flowchart LR
    T["Edge targets / exporters"] --> A["Prometheus Agent"]
    A --> W["Agent WAL + remote_write queues"]
    W --> N["Network / ingress / auth"]
    N --> B["Remote-write-compatible backend"]
    B --> Q["Central query engine / PromQL API"]
    Q --> G["Grafana global dashboard"]
    Q --> R["Central alert/recording rule evaluator"]
    R --> AM["Alertmanager"]
```

**Note:** "central query engine + central rule evaluator" in the diagram is an **architectural requirement that must be deployed separately**. The remote-write receiver may sit inside a full platform like Mimir, Thanos Receive + Query + Ruler, or a cloud service; never assume a `/api/v1/write` URL automatically provides everything.

### 3.4. Hybrid: Keeping a Critical Monitoring Path Near Source

```text
Cluster A:
  Agent → global backend                 [all metrics for global view]
  Local Server (subset of targets) → local rules → local Alertmanager
                                     [critical alerts when WAN is down]

Cluster B:
  Agent → global backend                 [optimize edge footprint]

Central:
  Remote storage + query + ruler + Grafana + Alertmanager
```

Pros: global view receives Agent data when networking is healthy, while subset rules on Cluster A keep running when central fails. Risk: duplicate scrapes/duplicate remote series if designed loosely. Scope target subsets and external labels clearly; never let two collectors scrape and remote-write the same identity without understanding dedup.

## 4. Decision Tree Based on Non-Negotiable Requirements

```mermaid
flowchart TD
    A["Define specific cluster requirements"] --> B{"Is local PromQL querying mandatory?"}
    B -->|Yes| S["Choose Server or add local Server"]
    B -->|No| C{"Are local recording/alerting rules mandatory?"}
    C -->|Yes| S
    C -->|No| D{"Must retain local history if WAN/receiver fails?"}
    D -->|Yes| S
    D -->|No| E{"Do remote backend + query/ruler + alert delivery exist?"}
    E -->|Not yet| F["Do not switch pure Agent; add backend/hybrid"]
    E -->|Yes| H{"Accept WAL-only retry horizon and independent monitoring?"}
    H -->|No| F
    H -->|Yes| AG["Agent suitable for staging/canary trial"]
```

### 4.1. Categorizing Criteria

| Criterion | Suggested weight | Server wins when | Agent wins when |
| --- | --- | --- | --- |
| Emergency querying directly inside cluster | Mandatory if SLO requires | Always has local query over TSDB retention | Cannot satisfy alone |
| Alerting alive during WAN outage | Mandatory if safety-critical | Local rule evaluator | Requires alternate alert path/hybrid |
| Local recording rules/preaggregation | Mandatory if local dependency | Evaluates in place | Must move elsewhere |
| Global dashboards and centralized retention | Important | Server + `remote_write` still works | Natural fit |
| Edge CPU/RAM budget | Budget-dependent | Query/index usually heavier | Smaller footprint when only scraping/shipping |
| Disk/local data recovery | Important | Stored per configured retention/backups | Temporary WAL, no local history |
| Resilience in long outages | Important | Local data can survive; separate remote catch-up/backfill needed | WAL may not suffice for replay |
| Multi-cluster K8s operations | Important | Multiple TSDBs/rules to manage | Centralizes query/rules, requires reliable backend |
| Tenant/HA/dedup | Important | Must design if using `remote_write` | Also must design, not automatic |

"Weight" is a decision classification, not a universal point-scoring system. If a **mandatory** criterion cannot be met by Agent, never use resource-savings points to override it.

### 4.2. Mandatory Questions to Ask Owners Before Deploying

- When central WAN drops for **30 minutes / 4 hours / one day**, who must still view dashboards and receive alerts?
- Which recording rules feed SLOs, autoscaling, or tables with hard dependencies?
- How many days of data must be queryable locally? Are backups/RPO/RTO defined for local TSDB?
- Does the central backend **actually** run PromQL/rules or merely ingest remote writes?
- Within how many seconds after scrape must a sample appear on central dashboards?
- Does the infrastructure isolate blast radius if one tenant/batch overloads the receiver?
- Who owns certificates, secrets, quotas, logs, error budgets, and runbooks?
- Should edge producers be isolated from central governance, and is cross-region traffic permitted?

**The output of mode selection must be a capability contract.** Never write only "chose Agent because it is lightweight" in architecture docs.

## 5. Deciding Based on Local Querying and Grafana Needs

### 5.1. PromQL Querying Is a Server Capability, Not the Targets UI Page

In Server mode, learners can run:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up'

curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=rate(process_cpu_seconds_total[5m])' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=1m'
```

Server returns an Instant vector or Range matrix when the expression is valid and data exists. The query engine uses local TSDB, optionally combining `remote_read` if configured per version/system.

In **Agent mode**, these query APIs **are not provided as a local PromQL datasource**. Status/UI routes for config, targets, SD, and build status remain; never confuse "web page opens" with "instance has a query engine."

### 5.2. Grafana Must Point to Where the Query Engine Lives

| Grafana need | Where to point datasource |
| --- | --- |
| Emergency dashboard inside a site without WAN | Local Prometheus Server |
| Multi-cluster aggregate dashboard over historical data | Central PromQL-compatible backend |
| SLO dashboard needing post-scrape rules/remote data | Backend with query/rules/retention |
| Inspect scrape targets near source | Agent `/targets` or status UI (not a PromQL dashboard) |
| Compare local vs. remote to check lag | Local Server plus remote backend; Agent has no local query history |

With only Agent + an ingestion-only `remote_write` receiver, Grafana **cannot** fetch history from Agent via `/api/v1/query_range`. You must add a matching query service.

### 5.3. Querying Current State During a Network Incident

Suppose the `checkout` service stays up while the WAN link to central drops:
- Server with local TSDB: on-call can run `up`, `rate(http_requests_total[5m])`, `histogram_quantile(...)` over recent locally scraped data.
- Agent: can keep scraping and buffering temporarily in WAL within config/disk limits, yet gives on-call zero ability to query those metrics via local PromQL.
- When WAN recovers, the remote-write queue can catch up within WAL and receiver limits; outside those limits, data gaps occur.

If the organization requires "even when the central backend crashes, on-call must inspect local CPU/latency and receive alerts," **Server/hybrid** fits better than standalone Agent.

### 5.4. Where Is an Expression Evaluated?

Example:

```promql
100 * sum by (cluster,service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (cluster,service) (
  rate(http_requests_total[5m])
)
```

With local Server, this evaluates over **local TSDB samples** at the corresponding timestamps. With Agent, the same expression must move to the **central rule/query engine** reading receiver data post-remote-write, inheriting that backend's ingestion delay, retention, dedup, and tenant rules.

The two locations can return different numbers if:
- Remote data has not arrived yet.
- Write relabeling dropped a metric/labelset.
- HA replicas deduplicate differently from local.
- Backend has ingestion/retention gaps.
- Query time/rate window, labels, or lookback differ.

Never treat "identical PromQL text" as proof both modes always yield identical numbers across every failure mode.

### 5.5. Agent Serves Status Requests, Not `remote_read` as a Local Query Engine

`remote_read` lets a Server query engine **fetch remote series to serve Server queries**, not a backdoor to turn on PromQL in Agent. Never add `remote_read` to Agent config expecting Grafana to query the Agent directly. Check version schema/config validation; to query remote data, point datasources directly at the **remote query backend**.

## 6. Recording Rules and Alerting Rules Strongly Drive Mode Selection

### 6.1. Where Do Recording Rules Write Their Results?

Example Server rule:

```yaml
groups:
  - name: checkout-rates
    interval: 30s
    rules:
      - record: cluster_service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total[5m])
          )
```

Server has a rule manager evaluating periodically and writing new series into local TSDB. If Server uses `remote_write`, recorded series can also be forwarded downstream per labels and policy.

Agent **does not** evaluate `rule_files`. If central dashboards rely on `cluster_service:http_requests:rate5m` after switching edge to Agent:
- Either the central backend/ruler runs an equivalent rule over ingested data.
- Or a separate Server keeps evaluating the rule where data resides.
- Or dashboards compute the raw expression on demand (trading query cost).

**Never** copy a Server config with `rule_files` to Agent assuming recorded series will keep appearing.

### 6.2. Alerting Rules Also Need a Query Engine

Example Server rule:

```yaml
groups:
  - name: checkout-availability
    interval: 30s
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: 'Checkout target down: {{ $labels.instance }}'
```

Server evaluates `up==0` on schedule, maintains `for` state, and sends alerts to Alertmanager per config. Agent **does none of this**. When moving to Agent, ensure a remote query/ruler executes the rule and has a valid alert delivery channel.

### 6.3. Alertmanager Only Dispatches Alerts

```text
Server:
  samples → PromQL rule evaluator → alert event → Alertmanager → notification

Agent:
  samples → remote_write → remote query/ruler → alert event → Alertmanager
```

An Alertmanager running inside the same cluster **will not evaluate `up==0` itself** if only an Agent is collecting. Furthermore, central alert rules depend on freshness of remote samples, so a network outage can cause "loss of signal" right when alerts matter most.

### 6.4. Rule `for` Duration and Data Transport Latency

Suppose:
- Agent scrapes every 15 seconds.
- `remote_write` and backend indexing add 45 seconds of latency.
- Central ruler evaluates every 30 seconds.
- Alert rule specifies `for: 5m`.

Time until an alert reaches on-call depends on:
1. When the target changes state and a scrape observes it.
2. When the sample arrives and becomes query-visible centrally.
3. When the ruler evaluates to true.
4. When `for` accumulates across evaluation cycles.
5. When Alertmanager routes/notifies.

**Never** rigidly add "45s + 5m" claiming that is exact latency; evaluation alignment, missing samples/staleness, routing, and retries alter it. Still, remote-write latency is clearly a **risk** local Server rules do not experience in the same way.

### 6.5. Separating Rule Expression Freshness from Rule Ownership

In architecture reviews, document for every rule:
- **Owner** and purpose (SLO, infra alert, capacity, billing).
- **Data source** / tenant / labels.
- **Evaluation engine**: local Server, central ruler, managed service, etc.
- **Interval**, `for`, lookback/rule query offset if any.
- **Impact when WAN/backend drops**.
- **Where output recorded series live** and who consumes them.
- **Duplicate rule policy** if rules exist both locally and remotely.

During migration, a rule with no assigned new evaluator is a **blocker**, not an item to "sync automatically later."

### 6.6. Rules Best Kept Local in a Hybrid Setup

Alerts reasonable to keep on a local Server:
- Prometheus/sender or network path to remote interrupted.
- Critical local databases where on-call must react even if WAN drops.
- OS/node/critical storage resource exhaustion or availability.
- Service availability alarms depending solely on local reachability.

Rules better suited centrally:
- Cross-cluster SLA/SLO aggregations.
- Global fleet-wide burn rates.
- Long-term trends, forecasting, and multi-site comparisons.
- Rules not required to fire independently during inter-region disconnects.

This is requirement-driven design, not an absolute law. Some organizations need both **local rules** and **global rules**, with explicit labels/Alertmanager dedup to prevent duplicate pages.

## 7. Local Storage, WAL, and Retention: Core Differences

### 7.1. Server Retains Data for **Historical Querying**

Server uses:
- Head for actively ingesting samples.
- WAL and head chunks to recover uncompacted data.
- Blocks with `chunks/`, `index`, `meta.json`, and tombstones when needed.
- Background compaction to merge blocks.
- Time/size retention to prune old blocks.

Local TSDB data serves PromQL even when the remote receiver is down, provided the server/volume stays healthy and samples remain within retention. Local TSDB **is not a self-replicating HA database/backup**; design HA/snapshots/restores if required.

### 7.2. Agent Has a **Dedicated WAL**, No Local Query Block Store

Agent optimizes the write path:
- Scrapes and ingests samples.
- Persists in Agent WAL + series state needed for forwarding.
- WAL watcher/queue managers read and ship via `remote_write`.
- WAL entries are pruned once served per mechanism/retention.

Agent **does not** build full TSDB blocks/indexes for historical querying like Server, typically lowering RAM/CPU/disk footprint when forwarding only. Still, Agent incurs:
- RAM for series state, relabeling, scrape buffers, and remote-write queues.
- Disk for WAL/agent data.
- Network/TLS/CPU compression.
- Exposure to high cardinality, churn, and receiver overload.

**Do not** assume "the more targets Agent has, the less capacity planning needed." Agent is pressured by series counts, and every destination maintains its own queue.

### 7.3. Flags in Current Versions

**Current Prometheus** CLI docs describe:

| Flag | Applies to | Default on current CLI page |
| --- | --- | --- |
| `--storage.tsdb.path` | Server only | `data/` |
| `--storage.agent.path` | Agent only | `data-agent/` |
| `--storage.agent.wal-compression` | Agent only | `true` |
| `--storage.agent.retention.min-time` | Agent only | `5m` |
| `--storage.agent.retention.max-time` | Agent only | `4h` |
| `--storage.remote.flush-deadline` | Shared across both | `1m` |
| `--storage.tsdb.retention.time` | Server only; flag currently marked deprecated | If unconfigured, Server typically defaults to `15d` |
| `--agent` | Enables Agent mode | Defaults to Server |

**Note an important discrepancy across docs:** The long-standing Agent guide still mentions a "roughly two-hour" WAL buffer, whereas the current CLI reference specifies `retention.max-time=4h` default. Never treat those two statements as identical guarantees. Real replayability depends on version, WAL checkpoint/truncation cadence, queue/backpressure, disk, and config; 4 hours is a **maximum age bound under current defaults**, **not an SLA guaranteeing zero loss in a 4-hour outage**. When architectures require surviving long outages, verify behavior **on the deployed version** with authorized tests and add replay/backfill mechanisms beyond WAL if needed.

### 7.4. Server Size and Retention Do Not Control Agent WAL

A Server can configure retention in YAML under newer schemas:

```yaml
storage:
  tsdb:
    retention:
      time: 15d
      size: 50GB
```

This is a Server policy for **completed blocks**, not a way to make Agent retain 15 days of queryable history. On Agent, use dedicated `storage.agent.*` flags and remote backend retention; never copy `storage.tsdb.retention.time` to Agent expecting 15-day WAL retention.

### 7.5. Long Receiver Outages: Server Also Faces Remote-Write Backlog Risk

Server can keep raw samples locally for many days, yet **standard `remote_write`** still relies on WAL/queues with bounded replay; prolonged receiver downtime can create remote gaps even while local data survives. When that happens, **backfilling/restoring remote data** needs a separate procedure.

With Agent, there is no multi-day queryable TSDB store aiding investigation or backfill. Here is the recoverability contrast:
- Server: local data remains inspectable/queryable, though it will not automatically resend old samples already pruned from WAL.
- Agent: WAL serves temporary transport only, not archival; once the window expires, data can be missing on both Agent and receiver.

### 7.6. Restarts, Lost Volumes, and Data Bounds

If Agent uses `emptyDir` in Kubernetes or an ephemeral filesystem:
- Pod replacement wipes the entire Agent WAL.
- Remote backend keeps samples already accepted.
- Samples not yet remote-written successfully are lost immediately upon Pod replacement.

If Agent uses a PVC:
- Can recover WAL backlog across restarts within retention and consistency bounds.
- Must verify access modes/lockfiles, disk quotas, pod scheduling, and RTO.
- A PVC **never** turns Agent into a queryable TSDB Server.

For Server, a PVC alone is neither HA nor offsite backup. Volumes, snapshots, replicas/dedup, and disaster recovery must match RPO/RTO.

## 8. Remote Write Is Central to Agent, Yet Not Free

### 8.1. Every Destination Needs a Contract

An Agent can target multiple `remote_write` endpoints. Each queue reads from WAL, shards/batches, and retries per policy. Confirm:
- Receiver supports Remote Write 1.0 or 2.0 messages.
- TLS/auth, tenant headers, and quotas.
- Label policies/external labels/replica identifiers.
- Data retention, query API, and where the ruler runs.
- Backpressure/timeout/429/5xx behavior.
- Acceptable data loss tolerance and backfill support.

A receiver exposing only an HTTP ingestion endpoint **is not enough** to call it a "complete Prometheus platform."

### 8.2. Write Relabeling Alters Central Results

```yaml
remote_write:
  - name: longterm
    url: https://metrics.example.org/api/v1/push
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'http_.*|up'
        action: keep
```

Only metrics matching the regex are forwarded. Agent still scrapes other metrics, yet the receiver never sees them. If a central CPU rule relies on `node_cpu_seconds_total`, it **will not work properly** if write relabeling drops that metric.

**Never** assume a missing metric at the receiver always means a receiver outage; check scrapes, metric relabeling, write relabeling, external labels, remote quotas, and query tenant first.

### 8.3. Queue Metrics Critical to Choosing Agent Safely

```promql
prometheus_remote_storage_samples_pending

rate(prometheus_remote_storage_samples_total[5m])

rate(prometheus_remote_storage_samples_failed_total[5m])

rate(prometheus_remote_storage_samples_retried_total[5m])

sum by (reason) (
  rate(prometheus_remote_storage_samples_dropped_total[5m])
)
```

These metrics are **exposed by the Agent on `/metrics`**, yet because the Agent has no local PromQL engine, those expressions must execute on a **Server or queryable backend holding Agent self-metrics**.

If the Agent only remote-writes metrics to the **exact backend currently failing**, central dashboards lose visibility into the Agent right when needed most. Maintain external monitoring or a local Server/independent monitoring path for exporters and senders.

### 8.4. Lag Differs from Single Batch Request Latency

```promql
clamp_min(
  prometheus_remote_storage_queue_highest_timestamp_seconds
  -
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
  0
)
```

This measures queue progress from enqueue to successful send (in seconds) on versions exposing those metrics. Another metric:

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

measures sent sample timestamp age, **not strictly identical to lag** if scraping stopped or the WAL watcher stalled. Gauges can equal 0 before any sends; guard conditions and sender/destination identities are necessary for alerting.

### 8.5. Permanent Failures, Retries, and Drops Are Not Equivalent

- `samples_failed_total`: non-recoverable errors per sender.
- `samples_retried_total`: errors retried; one sample may retry multiple times.
- `samples_dropped_total{reason="too_old"}`: data dropped due to age policy or backlog.
- `samples_dropped_total{reason="dropped_series"}`: may reflect **intentional** write relabeling.

Seeing `samples_pending=0` does not prove all data arrived: the receiver might be rejecting batches immediately, or write relabeling might drop them. Cross-check canary metrics at sender/receiver, keeping in mind Agent cannot query local raw history like Server.

### 8.6. Agent Saves Local Resources, Shifting System Costs Elsewhere

When switching Server → Agent:
- Eliminates local TSDB block/index, PromQL, compaction, and rule-evaluation work.
- Still spends CPU/RAM on scrape/SD/relabel/WAL/remote write.
- Elevates criticality of network/receiver/backend query/ruler, potentially increasing egress and central storage costs.
- Increases operational dependency on the external query/alert/observability stack.

**Never** claim "Agent reduces CPU/RAM by 80% in every system" without measuring real workloads. Savings depend on series count, churn, remote destination count, data types, batch size, compression, and prior query load.

## 9. Cost and Sizing: Never Choose Mode from One RAM Number

### 9.1. Cost Drivers by Mode

| Cost component | Server | Agent |
| --- | --- | --- |
| Scrape target discovery and HTTP | Yes | Yes |
| Metric relabeling/cardinality | Yes | Yes |
| Head/WAL for ingestion | Yes | Agent WAL and dedicated series state |
| Local TSDB blocks/index/compaction | Yes | No full block/index store |
| Query engine and active PromQL | Yes | Does not run locally |
| Local recording/alert evaluation | Yes if configured | No |
| Remote-write queues/shards | Yes if configured | Yes |
| Remote query/ruler/backend cost | Architecture-dependent | Nearly mandatory if queries/rules needed |
| Network egress and TLS compression | Yes if `remote_write` | Yes, usually primary path |
| Offsite backup/data durability | Must design separately | Must be provided by backend/DR |

**Choosing Agent can shrink edge footprint**, yet does not automatically lower total system cost: central storage/query/ruler, network egress, telemetry pipelines, HA, and operations still consume resources.

### 9.2. Quick Calculation of Samples per Second

Suppose a cluster has **120,000 active float time series**, each scraped every **15 seconds**:

\[
R_\mathrm{ingest} = \frac{120000}{15}
= 8000\ \mathrm{samples/s}
\]

Per day:

\[
N_\mathrm{day} = 8000 \times 86400
= 691\,200\,000\ \mathrm{samples/day}
\]

If some series experience scrape gaps/churn or use native histograms, actual counts differ. This figure must be **measured** using scrape/appended counters and labels, not guessed from target count alone.

### 9.3. Estimating Server Local Blocks

A Prometheus local storage guideline for compressed float samples is roughly **1–2 bytes/sample** depending on metric. Assuming 1.5 bytes/sample over 15 days:

\[
D_\mathrm{block} = 8000 \times 86400 \times 15 \times 1.5
= 15\,552\,000\,000\ \mathrm{bytes}
\]

That is ~15.55 GB (decimal) ≈ 14.48 GiB **for estimated sample blocks alone**. It excludes index overhead/chunk variance, WAL/Head, temporary compaction source+output, filesystem, and snapshots. Never provision an exact 14.48 GiB PVC.

A Server using `remote_write` also pays for queues/series caches; cost can be sizable under high churn.

### 9.4. Agent WAL Sizing Is Completely Different

Never multiply **Server compacted blocks'** 1.5 bytes/sample into `Agent WAL` concluding an Agent volume only needs a few GiB. Agent WAL, checkpoints, metadata, series state, and batch/queue behavior have distinct formats/overheads; to size properly:
- Measure bytes/s written to `storage.agent.path`.
- Measure peaks during receiver 429/5xx when WAL retains extra records.
- Verify retention min/max and truncation cadence for your version.
- Budget disk headroom, pod restarts/evictions, log output, and snapshots if any.
- Test native histogram/exemplar workloads and cardinality churn.

Temporary WAL **does not mean disk can never fill**. Meanwhile, raising `--storage.agent.retention.max-time` raises disk risk without changing data durability or receiver quotas.

### 9.5. Remote Write Network Budget

If sending an average of 8000 float samples/s, and **assuming** compressed wire payload including labels is 15 bytes/sample (illustrative only):

\[
R_\mathrm{wire}=8000\times15
=120\,000\ \mathrm{bytes/s}
\]

Per day:

\[
D_\mathrm{egress}=120\,000\times86400
=10\,368\,000\,000\ \mathrm{bytes/day}
\]

That is ~10.37 GB/day **under the assumption**, excluding TLS/network overhead, retries, native histograms, metadata, and multi-destination replication. Do not use 15 bytes/sample as a standard benchmark; measure via `prometheus_remote_storage_bytes_total` (if supported by your version) and billing/bandwidth counters.

### 9.6. Dynamic Labels Penalize Both Server and Agent

If a metric carries `user_id`/`request_id`/raw URL with millions of values:
- Agent still has to track series state and remote-write labels/queues.
- Receiver must ingest/index/store huge series counts.
- Local Server faces even heavier Head/index/compaction/query load.
- Switching to Agent **does not fix** broken cardinality.

To cut costs, fix at the source: use route templates, bounded-cardinality labels, and trim unnecessary targets/metrics per policy; distinguish `metric_relabel_configs` (post-scrape, pre-local-ingest) from `write_relabel_configs` (filtering on the remote-write path).

### 9.7. Measure Efficiency with Real Workloads

Design tests with:
- Identical targets and `scrape_interval`.
- Identical external labels, remote-write destinations, and batch/shard policies when comparing.
- Identical measurement windows and background load.
- Identical metric types and active/churning series counts.
- Measure RSS/CPU, file descriptors, disk write throughput, WAL bytes, egress, lost/dropped samples, and receiver query visibility.
- For Server, measure local query/rule load separately; if comparing a Server serving 100 queries/s against an Agent serving zero queries, explicitly note **query workload moved elsewhere**.

A benchmark claiming "Agent uses 20% of Server RAM" holds only for the tested workload, never proving every organization saves 80% of total system resources.

## 10. Illustrative Server Config: When Local Querying/Rules Are Needed

### 10.1. `prometheus-server.yml` with Scrape, Rules, and Optional Remote Write

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: prod-a
    prometheus_replica: server-1

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ['127.0.0.1:9090']
  - job_name: checkout
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-1.example.internal:8080
          - checkout-2.example.internal:8080

remote_write:
  - name: longterm
    url: https://metrics-receiver.example.org/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
```

This is an **architectural example**, not a complete production file:
- `static_configs` omits exporter TLS/auth.
- Remote URL and paths must match your real system; Bearer token files require strict permissions via secrets manager/volume.
- If **no long-term backend is needed**, omit `remote_write`; Server still handles scraping/querying/rules locally.
- `rule_files` takes effect on Server because the rule manager is enabled.

### 10.2. Server Launch Command

```bash
prometheus \
  --config.file=/etc/prometheus/prometheus-server.yml \
  --storage.tsdb.path=/var/lib/prometheus/server-tsdb \
  --web.listen-address=127.0.0.1:9090
```

Command illustrates a single-host Linux setup with a local-only listener (`127.0.0.1`). If Grafana/Alertmanager reside on another host, use proper ingress/security instead of leaving localhost; never expose `0.0.0.0` publicly without auth/TLS/firewall.

Validate syntax before startup:

```bash
promtool check config /etc/prometheus/prometheus-server.yml
```

`promtool check config` validates config on hosts with matching `promtool` versions; it **does not** prove the receiver is reachable, rule logic matches business intent, or production runtime permissions allow reading the secret file.

### 10.3. Query and Rule Checks in Server Mode

With Server running and populated:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (job) (up)'

curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=rate(process_cpu_seconds_total[5m])'
```

Inspect `/api/v1/rules`, `/api/v1/alerts` per access rights/server version and UI. If `rule_files` lacks valid rules or has syntax errors, even Server **will not auto-generate alerts**; deploy/validate rules and Alertmanager routes.

### 10.4. Real Rule Files Needed, Not Just a Glob String

If `rule_files: [/etc/prometheus/rules/*.yml]` matches an empty directory, Server evaluates zero rules. For mandatory rules:
1. Record exact rule file paths and owners.
2. Run `promtool check rules` and `promtool test rules` with test fixtures.
3. Verify targets/metrics/labels before enabling.
4. Inspect `/api/v1/rules` post-deployment.
5. Confirm Alertmanager receives and routes properly.

Never treat `evaluation_interval: 30s` in YAML as proof a `for: 5m` rule is active.

## 11. Illustrative Agent Config: Scrape, SD, and Remote Write Only

### 11.1. Minimal `prometheus-agent.yml`

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-a
    prometheus_replica: agent-1

scrape_configs:
  - job_name: prometheus-agent
    metrics_path: /metrics
    static_configs:
      - targets: ['127.0.0.1:9095']
  - job_name: checkout
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-1.example.internal:8080
          - checkout-2.example.internal:8080

remote_write:
  - name: global-metrics
    url: https://metrics-receiver.example.org/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
    queue_config:
      capacity: 10000
      min_shards: 1
      max_shards: 30
      max_samples_per_send: 2000
      batch_send_deadline: 5s
```

**Intentionally omits `rule_files`, `alerting`, `remote_read`, and Server TSDB retention.** Agent retains `scrape_configs` and `remote_write`; self-scrape `job="prometheus-agent"` ships Agent health centrally. However, if the receiver goes down, self-metrics over that same path lag too, requiring an independent monitoring channel.

Port 9095 in `targets` matches **the Agent command with `--web.listen-address=127.0.0.1:9095` below**. Official Agent mode docs show 9095 in UI examples, while current CLI docs state **default listen 9090** for the binary—so never assume `--agent` automatically switches all listeners to 9095. Specify ports **explicitly** per deployment.

### 11.2. Starting with `--agent` in Prometheus 3.x

```bash
prometheus \
  --agent \
  --config.file=/etc/prometheus/prometheus-agent.yml \
  --storage.agent.path=/var/lib/prometheus/agent-wal \
  --web.listen-address=127.0.0.1:9095
```

Distinguish:
- `--agent` **selects mode at process startup**.
- `--storage.agent.path` specifies where Agent stores WAL/state.
- `--storage.tsdb.path` is the **Server mode** local TSDB path, not a substitute for Agent path.
- `--web.listen-address` sets address/port for Agent status/UI/telemetry; it creates no PromQL query engine.

Mode and storage path are startup flags; **you cannot convert Server to Agent simply by reloading YAML** expecting safe in-place TSDB conversion.

### 11.3. Legacy Docs: `--enable-feature=agent`

Blog posts introducing Agent in Prometheus 2.32 show:

```text
--enable-feature=agent
```

In the **Prometheus 3.0 migration guide**, feature flag `agent` was removed and replaced by dedicated `--agent`. Prometheus 3.x may warn if the legacy flag remains; never copy v2 configs into v3 ignoring startup logs. Run `prometheus --version` and `prometheus --help` on the real binary to check supported flags.

### 11.4. Validating Agent Config in Exact Mode

```bash
promtool check config --agent /etc/prometheus/prometheus-agent.yml
```

Per current `promtool` docs, `--agent` validates configs under Agent mode rules. It catches Server-only sections, yet does not test:
- Pod runtime credentials or TLS paths.
- DNS/network/receiver reachability.
- Whether targets actually expose metrics.
- Whether the receiver provides required query/rules, retention, and tenants.

If an older `promtool` lacks `--agent`, check its version/docs; never bypass validation failures by running `check config` as Server and deploying the YAML to Agent.

### 11.5. Agent Self-Scrape and Inspection Endpoints

With Agent running on the illustrative port:

```bash
curl -s 'http://127.0.0.1:9095/-/ready'
curl -s 'http://127.0.0.1:9095/-/healthy'
curl -s 'http://127.0.0.1:9095/metrics'
curl -s 'http://127.0.0.1:9095/api/v1/targets'
```

Verify readiness/health/targets API per deployed version/endpoints. Agent docs confirm status/targets/SD UI without local querying. Calling `/api/v1/query` and `/api/v1/query_range` should only be used as a **negative test**; never interpret a disabled query route error as a broken Agent.

**Note:** healthy `/-/ready` does not guarantee the `remote_write` receiver is receiving all samples. Inspect pending, lag, dropped/failed counters, and perform end-to-end backend checks.

### 11.6. Never Put Secrets in Git or URL Labels

Using `credentials_file` separates tokens from YAML, yet that file still requires proper management:
- Minimal file permissions and rotation.
- Appropriate Kubernetes Secret/Vault/CSI integration.
- TLS/mTLS if supported by the receiver and required by policy.
- Egress policies restricted to valid endpoints.
- Never embed query parameters holding tokens in URLs; endpoint URLs can surface in self-metrics/logs.

**An Agent without a query engine can still leak sensitive metric data** if write relabeling/tenancy is misconfigured. Restrict access to `/config`/`/status` endpoints and secure internal traffic.

## 12. Kubernetes Operator: `Prometheus` vs. `PrometheusAgent`

### 12.1. Use the Right Custom Resource, Do Not Force Legacy Patterns

Prometheus Operator provides two CRDs with distinct responsibilities:
- `kind: Prometheus`: deploys Server with selectors for `ServiceMonitor`/`PodMonitor`/`Probe` and `PrometheusRule`, supporting configurable local storage/rules/Alertmanager.
- `kind: PrometheusAgent`: deploys Agent; still selects targets via `ServiceMonitor`/`PodMonitor`/`Probe`/`ScrapeConfig`, yet **has no local rule evaluator or full local TSDB**.

Operator docs list the Agent CRD as `monitoring.coreos.com/v1alpha1` in the inspected API reference. Operator/CRD versions can evolve; check `kubectl api-resources` and the installed cluster schema before deploying.

### 12.2. Illustrative `PrometheusAgent` CR Example

```yaml
apiVersion: monitoring.coreos.com/v1alpha1
kind: PrometheusAgent
metadata:
  name: edge-collector
  namespace: monitoring
spec:
  replicas: 1
  serviceMonitorSelector:
    matchLabels:
      observability-role: edge
  serviceMonitorNamespaceSelector:
    matchLabels:
      observability-scrape: enabled
  remoteWrite:
    - name: central-metrics
      url: https://metrics-receiver.example.org/api/v1/push
```

**This is a fragment illustrating CRD structure**, not a full production manifest. Production requires:
- CRD version/field support matching your Operator release.
- RBAC/ServiceAccount for Kubernetes discovery.
- Auth/TLS Secrets for `remoteWrite`; never omit on auth-enforcing receivers.
- Volume/WAL storage policies and recovery budgets.
- NetworkPolicy/egress/DNS.
- Liveness/readiness/rollout and size limits.
- Actual `ServiceMonitor`/namespace labels matching selectors.

Never move `PrometheusRule` CRs from Server to Agent expecting the Operator to inject rules into Agent; deploy a separate ruler/Server to evaluate rules alongside.

### 12.3. `ServiceMonitor` and `PodMonitor` Still Work

A `ServiceMonitor` does not "auto-generate PromQL dashboards." It describes how to discover and scrape a set of services. Agent uses `ServiceMonitor`/`PodMonitor` via the Operator because scraping/SD are retained, while querying/rules live on another backend.

When targets do not appear in Agent:
- Check `PrometheusAgent.spec` selectors.
- Check namespace labels and `ServiceMonitor`/`PodMonitor` namespaces.
- Check endpoints/ports, ServiceAccounts/RBAC, TLS, and scrape auth.
- Use Agent targets/SD status UI to view dropped/active targets.
- Check `sample_limit`/`target_limit` per config/version if configured.

### 12.4. DaemonSet vs. StatefulSet Requires Checking Feature Gates

Prometheus Operator supports Agent deployment modes by version. Current API docs note `spec.mode: DaemonSet` is **alpha** requiring feature gate `PrometheusAgentDaemonSet`, whereas StatefulSet may be the default deployment mode.

Never attach `mode: DaemonSet` blindly expecting older Operators to accept it. Verify Operator feature gates and sharding/discovery strategies:
- DaemonSet fits certain node-local scraping models where supported.
- StatefulSet offers stable identity/volume lifecycles suited for WAL persistence and replicas/shards.
- Sharding/replication must be designed to avoid unintended target duplication.

### 12.5. Operator Reconciliation Is the Source of Truth

Under the Operator model, directly editing `prometheus.yml` inside a Pod or container command-line flags gets **overwritten on reconcile**. Changes must flow through CRDs and Secrets/ConfigMaps via GitOps matching Operator version.

When migrating Server → Agent on Kubernetes, avoid hacks like "adding `--agent` to container args on a `Prometheus` resource" to bypass CRDs, because Operator-generated config may still emit `rule_files`/`alerting` rejected by Agent. Prefer the dedicated `PrometheusAgent` CRD with a rollback plan.

## 13. HA, Sharding, External Labels, and Failure Domains

### 13.1. Two Agent Replicas Can Scrape Duplicate Data

If two Agent replicas share a target set and both scrape `up{job="checkout",instance="..."}`:
- They send **the same logical metric** with slightly offset timestamps.
- Without distinct `replica`/`cluster` labels, the backend may hit duplicates/overlaps or merge them into an unwanted single series.
- With distinct replica labels, the backend stores **two series** requiring HA dedup per policy during queries/alerts.

Example:

```yaml
global:
  external_labels:
    cluster: prod-a
    prometheus_replica: a
```

The second replica uses `prometheus_replica: b`. **Never** hardcode identical values for both. Also confirm whether the backend handles HA labels/dedup; adding a label alone does not enable dedup automatically.

### 13.2. HA Senders Do Not Automatically Create an HA Receiver

Two Agents sending to one receiver protect partially against an Agent failure, yet the receiver remains a shared point of failure. You need:
- HA ingress/load balancing or multiple endpoints.
- Data ingestion/replication and object storage durability if backend requires it.
- Appropriate query frontend/ruler HA.
- Alertmanager HA and independent notification routing when needed.

A `remote_write` URL returning 2xx does not guarantee data was replicated to meet RPO; check the receiver contract.

### 13.3. Sharding Differs from Replication

- **Sharding:** splits targets across Agent/Server collectors to reduce per-instance load; each target **is collected by one shard** per policy.
- **Replication/HA:** two collectors scrape the same target set for fault tolerance, increasing ingestion and requiring dedup.

Never describe raising `spec.replicas` as "linearly scaling ingestion" if it makes every replica re-scrape all targets; verify Operator sharding and actual target ownership.

### 13.4. Blast Radius During Network Partitions

| Incident | Local Server | Pure Agent | Hybrid |
| --- | --- | --- | --- |
| WAN to central receiver down | Local PromQL/rules can continue | Local scrape/WAL continues; no local query/rules | Local Server handles critical subset |
| Receiver rejects 429/5xx | Local still queryable while remote write backlogs | Queue/WAL backlogs; central dashboards lag | Local alerts continue if placed locally |
| Edge collector Pod deleted | WAL/TSDB needs PVC/HA recovery | Ephemeral WAL loses backlog | Depends on config of both |
| Central query frontend down | Local dashboards remain (if configured) | No local queries; global dashboards unavailable | Local dashboards survive for subset |
| Central ruler/Alertmanager down | Local rules still evaluate; alert route depends on config | No local rules; central alerts impacted | Can maintain local alert delivery path |
| Edge cluster loses all scrape sources | Local gets no new data either | Agent gets no new data either | No mode "invents" metrics |
| Local disk fails | Local history/WAL at risk | Agent WAL/backlog at risk | Needs backup/HA and durability policy |

### 13.5. Liveness Alerts Must Be Independent of Failure Domain

If all Agent health metrics remote-write exclusively to the same backend, a send-path outage leaves central dashboards stale/No data. Design at least one **out-of-band layer**:
- Local Prometheus Server/secondary monitor scraping Agent `/metrics`.
- Independent synthetic probe measuring endpoints/receiver/WAN.
- External logging/monitoring service in a separate failure domain.
- Alert route that still works even when the central backend loses connectivity.

Never assume Agent `/-/ready` satisfies "end-to-end self-monitoring" if nothing reads that signal during an outage.

## 14. Monitoring Server and Agent According to Each Mode's Capabilities

### 14.1. Separating Three Observation Levels

A "healthy" collector must be checked across multiple layers:

1. **Process/service:** container alive, `/-/healthy`, `/-/ready`, CPU/RSS, disk usage, restarts.
2. **Scrape:** discovery has expected targets, `up` at queryable backend, duration, missed/failed scrapes, limit-dropped samples.
3. **Delivery or local querying/rules:** for Agent check remote-write queues/lag/failures; for Server check query/rule health, TSDB/compaction, plus `remote_write` if enabled.

Never mark a collector "Healthy" solely because port 9095 is open. An Agent can scrape cleanly and return 200 on health checks while the receiver rejects every batch due to an invalid token.

### 14.2. Direct Read-Only Checks on the Collector

With local Agent access on illustrative port 9095:

```bash
curl -sS 'http://127.0.0.1:9095/-/ready'
curl -sS 'http://127.0.0.1:9095/-/healthy'
curl -sS 'http://127.0.0.1:9095/api/v1/targets?state=active'
curl -sS 'http://127.0.0.1:9095/metrics'
```

In `/api/v1/targets`, inspect:
- `health` and `lastError` of each target.
- `lastScrape`/`lastScrapeDuration`.
- `labels` post-relabeling vs. original `discoveredLabels`.
- `job`, `instance`, `cluster`, or designed labels.
- `activeTargets` and `droppedTargets` (may be truncated by config).

These endpoints are for **checking scrape/status**. PromQL queries over targets like `up==0` require a **Server or remote query engine** receiving the data, not the local Agent.

### 14.3. Central Dashboard for Agent

On the central PromQL backend, once the Agent self-scrapes and remote-writes self-metrics:

```promql
up{job="prometheus-agent"}

rate(prometheus_remote_storage_samples_total[5m])

prometheus_remote_storage_samples_pending

rate(prometheus_remote_storage_samples_failed_total[5m])

rate(prometheus_remote_storage_samples_retried_total[5m])

sum by (instance,remote_name,reason) (
  rate(prometheus_remote_storage_samples_dropped_total[5m])
)
```

Keep `cluster`, `instance`, and `remote_name`/`url` labels per destination when plotting if present. A single `sum(rate(samples_total[5m]))` across all Agents can look fine even after an Agent in a critical region stopped sending.

### 14.4. Queue Lag and Freshness Must Be Read Together

```promql
clamp_min(
  prometheus_remote_storage_queue_highest_timestamp_seconds
  -
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
  0
)
```

And:

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

- First formula: **lag from enqueue progress to send** inside that destination's queue.
- Second formula: **age of the sent sample timestamp** relative to evaluation time.
- If the WAL watcher lags or sources emit no new data, these two values can diverge sharply.
- If the timestamp gauge is 0 before any sends, the result is huge/invalid and needs a conditional rule.
- Both only make sense when metrics are actively scraped and source timestamps/clocks are accurate.

Never place both expressions into one Stat panel labeled "remote write latency" and conclude a formula bug when their numbers differ.

### 14.5. Central Alerts Can Go Blind When the Delivery Path Fails

A central rule:

```promql
increase(prometheus_remote_storage_samples_failed_total[15m]) > 0
```

only evaluates when self-metrics actually reach the central backend. If connectivity to the center breaks, the Counter stops arriving and the rule goes No data/stale instead of reporting failures.

To detect lost Agents/WAN drops, use:
- A central health rule checking **missing expected Agent data** with explicit inventory and staleness handling.
- A monitoring path **not sharing the exact `remote_write` destination being monitored**, such as a secondary Server/probe/log telemetry.
- An on-call runbook to query `/metrics` and targets directly over an independent network path when available.

An `absent(up{job="prometheus-agent"})` alert fires only when **all** Agent metrics disappear, failing to catch losing **one replica** among several. Cross-check against expected inventory.

### 14.6. Server Has Different Internal Signals

Beyond scraping and `remote_write`, Server should also be monitored for:

```promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_samples_appended_total[5m])

prometheus_tsdb_blocks_loaded

increase(prometheus_tsdb_compactions_failed_total[1h])

increase(prometheus_rule_group_iterations_missed_total[1h])

prometheus_engine_queries
```

These metrics reflect Head/cardinality, compaction, query engine, and rule scheduling; they **are not metrics for proving Agent operates all those features**. An Agent lacking `prometheus_engine_queries` is not a scrape failure.

### 14.7. Minimum Health Dashboard Matrix

| Panel | Local Server | Edge Agent |
| --- | --- | --- |
| Process health/restarts | Yes | Yes |
| Targets/SD scrape status | Yes | Yes |
| Active series, scraped samples | Yes | Yes, per supported metrics |
| Query latency/queue | Yes | No local query engine |
| Rule evaluation/missed iterations | Yes | No |
| TSDB blocks/compaction | Yes | No full block compaction |
| Agent WAL/queue backpressure | N/A for Agent-only | Yes |
| Remote write pending/failures/drops | When Server uses `remote_write` | Mandatory for delivery assurance |
| Disk usage | Local TSDB + WAL | Agent WAL |
| Remote backend query visibility | When shipping remote data | Essential |
| Central alert delivery | Depends on rule ownership | Must have an external rule evaluator |
| Independent monitor path | Recommended | Especially critical |

## 15. Security, Reliability, and Edge Operations

### 15.1. Access Boundaries and Secrets

Agent sits close to applications and holds privileges to:
- Discover services/pods/nodes.
- Connect to internal endpoints to scrape.
- Read exporter credentials/TLS certificates.
- Ship metrics across WAN to a remote receiver.
- Emit metadata such as `cluster`, `namespace`, and `instance` labels.

Hence, Agent remains a **sensitive component**:
- RBAC scoped strictly to required namespaces/SD.
- NetworkPolicy restricting remote receiver egress and management ingress.
- Proper TLS/mTLS, token auth via secret files/stores.
- Prevent credential leaks via query params, logs, or metric labels.
- Audit changes to `write_relabel_configs` and external labels to prevent cross-tenant leakage.
- Never expose Agent UI or `/metrics` to the Internet without auth/proxy policies.

Lacking a query engine **does not mean zero attack surface**.

### 15.2. Reconciliation and Rollouts on Kubernetes

Every Agent CRD/config change can trigger:
- Config reload or Pod restart.
- Remote-write queue resharding.
- Temporary lag spikes on remote reconnect.
- CPU/disk spikes while draining backlog.
- Sample loss if a Pod is replaced before WAL flushes on an ephemeral volume.

Follow GitOps/change management:
1. Verify CRD/Operator/Prometheus version.
2. Validate config with `promtool check config --agent` against rendered config matching the version where possible.
3. Canary one Agent/target subset/cluster.
4. Observe remote-write queues and remote query visibility.
5. Assess RPO on restarts/evictions.
6. Roll out with pauses/rollback instead of changing all edge clusters simultaneously.

### 15.3. Never Rely on Auto-Restarts to Fix Receiver Errors

If the remote receiver consistently returns 401/403:
- Restarting the Agent usually **never fixes** authorization.
- WAL replays and gets rejected repeatedly, causing churn and disk pressure.
- With ephemeral volumes, every restart also wipes the pending buffer.

Diagnose by HTTP status first; rotate tokens/permissions through approved workflows, test receiver compatibility, and monitor backlog.

### 15.4. Reliability of Central Alertmanager/Ruler

If the Agent depends on a central ruler/Alertmanager, alerting SLOs must check:
- Central metric ingestion delay and data freshness.
- Rule evaluation intervals, missed iterations, and query timeouts.
- Rule offsets/lookback and staleness behavior on late data.
- Alertmanager HA, notification receivers, dedup, and escalation.
- Cross-region/tenant outage scenarios.
- Ability to monitor the central system itself from an independent source.

For applications with very strict safety demands, evaluate a local Server or alternate signal path rather than merely arguing "the central backend is HA so remote alerting never fails."

### 15.5. "Agent" Names in Other Systems Are Not Equivalent

- **Prometheus Agent mode:** same `prometheus` binary with `--agent`, no local queries/rules.
- **Prometheus Operator `PrometheusAgent`:** CRD managing Prometheus Agent mode.
- **Grafana Alloy / legacy Grafana Agent:** distinct collector products supporting multiple pipeline protocols, configs, and metrics; never assume identical flags or WAL semantics.
- **OpenTelemetry Collector:** pipeline of receivers/processors/exporters; can scrape Prometheus via an appropriate receiver, yet does not turn into Prometheus Server.

Whenever docs state "Agent supports X," clarify **which Agent** and **which version**.

## 16. Switching Modes Without Losing Rules or Data

### 16.1. Server → Agent Migration Prerequisites

**Do not change modes in-place on the same process assuming the TSDB migrated.** Before cutover, compile an inventory table:

| Item | Inventory | Where it must move |
| --- | --- | --- |
| `scrape_configs`/file SD/`ServiceMonitor` | Targets, auth, intervals, relabeling | Agent |
| `remote_write` | Endpoint, tenant, TLS, queues | Agent |
| Local `rule_files` | Recording + alerting rules | Central ruler or another local Server |
| Local Grafana datasource | Dashboards/Explore/annotations | Central query endpoint or local Server |
| Local TSDB retention | Time/size, backups, historical needs | Central retention; keep Server until migration completes if needed |
| Alertmanager routes | Labels, silences, notification paths | Matching ruler/Server rule delivery |
| External labels | Cluster, replica, tenant, region | New design preventing duplicates |
| `remote_read` | Query dependencies | Query-capable backend, not Agent |
| Self-monitoring | Remote write and scrape alerts | Independent monitoring path |
| WAL/persistence | PVC/ephemeral policy | Agent WAL path and RPO |
| Rollback | Image/version/config/PVC | Server setup ready for planned revert |

**Migration blocker** if any critical rule loses its evaluator, Grafana datasources lack a replacement query endpoint, or WAN failover breaks mandatory capabilities.

### 16.2. 10-Step Server → Agent Process

1. **Inventory all consumers:** Grafana, rules, federation, API clients, recording outputs, alerts, backfills.
2. **Approve requirements:** do central backend/ruler retention, tenancy, HA, and SLIs qualify?
3. **Preserve local history:** snapshot/back up or keep the Server running per policy; never expect Agent to read old blocks.
4. **Prepare Agent config:** scrape/`remote_write` only, external labels, TLS/auth, WAL path, quotas.
5. **Validate:** `promtool check config --agent`, receiver compatibility, Operator CRDs, and secrets.
6. **Run an isolated canary:** target subset or distinct replica labels to prevent unintended duplicate series.
7. **Compare samples end-to-end:** canary metrics on local Server vs. central backend (matching timestamps/labels/dedup).
8. **Transfer Grafana/rule ownership:** confirm dashboards, remote ruler, and Alertmanager actually work.
9. **Shift scrape traffic from Server to Agent:** prevent duplicate scraping; watch gaps/queues/restarts.
10. **Decommission conditionally:** only after observation window, verified backups/rollback, and approved runbooks.

**Common pitfall:** Running Server and Agent in parallel on the **same target** with identical `cluster,job,instance` labels exposes the receiver to samples from two scrapers. Never declare a dual-run "data unchanged" without handling replica labeling/dedup.

### 16.3. Server Historical Data Is Not Automatically Imported into Agent

TSDB block directories containing `chunks`/`index`/`meta.json` belong to Server. Agent WAL has a different format and role. **Never copy a Server data directory into `storage.agent.path`** expecting Agent to convert it into WAL or ship all history.

To transfer historical data centrally:
- Use snapshots/backups and backend-supported import/backfill tools.
- Verify retention and out-of-order/duplicate semantics.
- Maintain clear provenance/tenant/labels.
- Never run massive production backfills without evaluating quotas and impact.

### 16.4. Agent → Server Migration: Re-enabling Local Capabilities

If new requirements demand local querying/alerting:
1. Prepare `prometheus-server.yml` with `rule_files`, Alertmanager, and local storage.
2. Pick an appropriate `--storage.tsdb.path`/PVC without recklessly reusing the Agent WAL path.
3. Validate rule files and expression semantics.
4. For local dashboards, confirm the TSDB has accumulated enough samples for `rate[5m]`/`avg_over_time` windows.
5. Configure optional `remote_write` to maintain global visibility.
6. Check time series/labels at the central backend to prevent duplication.
7. Test WAN outage: confirm local PromQL/rules/notifications work.
8. Prepare rollback and document ownership of pre-cutover data gaps.

**A new Server does not automatically possess local historical blocks** simply because Agent shipped data remotely for days. Local TSDB accumulates from cutover onward unless supported import/restore is performed.

### 16.5. Never Attempt to Change Modes by Changing Ports or Relabeling

- `--web.listen-address` only changes the interface address; it does not enable a query engine.
- `write_relabel_configs` only filters outbound data; it creates no local rules.
- `--storage.agent.retention.max-time` only adjusts WAL lifecycle; it creates no local TSDB blocks.
- Adding `remote_read` does not turn Agent into Server.
- Placing `rule_files` in Agent YAML is not a way to "lightly enable recording rules."

When requirements exceed Agent limits, use Server or an external rule/query component as designed.

## 17. Design and Staging Verification Lab

### 17.1. Lab Principles

The lab is designed for **learners to execute themselves in staging or an authorized environment**; authoring this lesson executes no host commands and alters no production configs. You do not need to break a real receiver network to prove Agent lacks local queries.

Preparation:
- `prometheus` and `promtool` binaries of the **same version**.
- Two illustrative configs from sections 10 and 11 adapted for local filesystems/targets.
- A remote-write-compatible test receiver if testing delivery.
- Read access to status APIs, metrics, and backend PromQL query APIs.
- Simple `/metrics` targets with labelsets containing no secrets.
- Never share a TSDB/WAL data directory across both modes.

### 17.2. Step 1 — Check Mode Flags

```bash
prometheus --version
prometheus --help | grep -E -- '--agent|--storage.agent.path|--storage.tsdb.path|--web.listen-address'

promtool --version
```

**Expected in Prometheus 3.x:** dedicated `--agent`, `storage.agent.path` for Agent, and `storage.tsdb.path` for Server. If a 2.x release supports only the legacy feature flag, follow docs for that version rather than forcing `latest` commands.

### 17.3. Step 2 — Validate Both Mode Configs

```bash
promtool check config /etc/prometheus/prometheus-server.yml
promtool check config --agent /etc/prometheus/prometheus-agent.yml
```

Read validator logs/errors. Goal is seeing **Agent-specific validation** differs from Server; never silently delete rule/alert configs without updating the migration inventory.

**If no real example files exist at those paths, do not run commands verbatim.** Create staging files per authorized workflows without editing production files.

### 17.4. Step 3 — Inspect Target Status

After launching Server/Agent on the two illustrative ports:

```bash
curl -sS 'http://127.0.0.1:9090/api/v1/targets?state=active'
curl -sS 'http://127.0.0.1:9095/api/v1/targets?state=active'

curl -sS 'http://127.0.0.1:9090/-/ready'
curl -sS 'http://127.0.0.1:9095/-/ready'
```

**Expectation:** Both Server and Agent show active/dropped targets with proper relabeling. If `checkout` does not appear on Agent, debug discovery/RBAC/labels before blaming the remote receiver.

### 17.5. Step 4 — Verify Query Capability

Query Server only:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up'
```

Expect JSON `resultType=vector` after Server scrapes at least one sample. On local Agent, **do not expect PromQL output** and never log HTTP query endpoint errors as Agent failures.

In test reports:
- Server local query: PASS if data present.
- Agent local query: NOT_SUPPORTED_BY_DESIGN.
- Agent `/targets`: PASS when scrape config/targets match.

### 17.6. Step 5 — Verify Rule Ownership

On the staging Server, inspect `/api/v1/rules` and a `cluster_service:http_requests:rate5m` recording rule if deployed. On Agent, expect no local rule evaluator.

If the central backend has a ruler:
1. Deploy a **test rule** on the central rule engine (not merely to Alertmanager).
2. Check rule evaluation interval and output series.
3. Check alert destination.
4. If source data lags, check query offset/lookback/`for` and data gaps.

Never create dangerous rules or page live on-call teams merely for a lab.

### 17.7. Step 6 — Remote Write Self-Metrics and Receiver Visibility

Read Agent directly:

```bash
curl -sS 'http://127.0.0.1:9095/metrics'
```

Verify actual metric names:
- `prometheus_remote_storage_samples_pending`.
- `prometheus_remote_storage_samples_total`.
- `prometheus_remote_storage_samples_failed_total`.
- `prometheus_remote_storage_samples_retried_total`.
- `prometheus_remote_storage_samples_dropped_total`, when supported.
- `prometheus_remote_storage_queue_highest_timestamp_seconds`.
- `prometheus_remote_storage_queue_highest_sent_timestamp_seconds`.

Then query the **central backend** at the same evaluation timestamp for a canary like `up{job="prometheus-agent"}`. If write relabeling/tenant policy drops `up`, pick another suitable metric instead of claiming missing `up` means network failure.

### 17.8. Step 7 — WAN Outage Scenario via Tabletop Analysis

Disabling real networks is optional. Use a hypothetical timeline:

| Time | Local scrape | Remote receiver | Server local query/rules | Agent local query/rules |
| --- | --- | --- | --- | --- |
| 10:00 | Healthy | Healthy | Available | Unavailable, by design |
| 10:05 | Healthy | 503 | Still available | Unavailable |
| 10:20 | Healthy | 503 | Still available, remote write backlogs | Unavailable; Agent WAL/queues fill |
| 10:50 | Healthy | Recovered | Still available | Unavailable; Agent backfills if WAL intact |
| 14:00 | Healthy | Possible data gap | Local history may survive | Unavailable, no automatic local query/backfill |

**Question:** If WAN drops for an hour and local alerting is mandatory, what do you choose? **Server/hybrid.** Agent-only fails; meanwhile, even Server can lose remote-write backlog across very long outages, needing a remote backfill plan.

### 17.9. Step 8 — Decision Record and PASS Criteria

Template:

```text
SCENARIO:
PROMETHEUS_VERSION:
MODE_CHOSEN: Server / Agent / Hybrid
LOCAL_QUERY_REQUIRED: yes/no
LOCAL_RULES_REQUIRED: yes/no
LOCAL_ALERTS_DURING_WAN_OUTAGE: yes/no
LOCAL_RETENTION_REQUIRED: ...
REMOTE_BACKEND_AND_PROMQL_API:
REMOTE_RULER_AND_ALERTMANAGER:
TARGET_DISCOVERY_AND_SCRAPE:
WAL_PATH_AND_PERSISTENCE:
REMOTE_WRITE_RECEIVER_COMPATIBILITY:
REMOTE_WRITE_FAILURE/LAG_METRICS:
BACKUP/DATA_RECOVERY_PLAN:
EXPECTED_LABELS_AND_DEDUP:
RESOURCE_BUDGET_CPU_RAM_DISK_NETWORK:
INDEPENDENT_MONITORING_PATH:
VALIDATION_RESULTS:
VERDICT: PASS / NEEDS_FIX / INSUFFICIENT_DATA
```

If backend/ruler/WAN outage tests are missing or retention is unknown, record **INSUFFICIENT_DATA** instead of "PASS because Agent is lightweight." If any mandatory requirement fails, record **NEEDS_FIX** and do not proceed with that mode choice.

## 18. Runbooks: Wrong Mode, Lost Remote Backend, or Lost Local Visibility

### 18.1. Case A — Grafana "No Data" After Switching Server to Agent

**Symptom:** Agent still shows healthy targets and readiness, yet the old Grafana datasource pointing directly to Agent fails on `up` and `rate(...)` panels.

**Priority diagnosis:** Agent has no local PromQL engine. This is by design, not broken TSDB or expression syntax.

**Procedure:**
1. Check mode/process flag `--agent`, Prometheus version, and Grafana datasource URL.
2. Confirm the remote backend exposes a **PromQL query API**, not just a remote-write ingestion URL.
3. Point Grafana datasource to the central query service or local Server in a hybrid setup.
4. Test queries using matching timestamps, labels, tenants, and units.
5. Check write relabeling, queue lag, and data visibility if metrics are missing at the backend.
6. Inventory recording-rule outputs previously built by the old Server; Agent does not regenerate them.
7. Cut over only once dashboards/alerts work and rollback is ready.

**Never** attempt to enable `/api/v1/query` on Agent with an unsupported flag.

### 18.2. Case B — Alerts Stop Firing After Cutover

**Symptom:** Previously `CheckoutTargetDown` alerted on `up==0`; post-cutover, Agent scrapes and remote-writes yet Alertmanager receives no new alerts.

**Diagnosis:** Alertmanager is a router; Agent evaluates no alerting rules. `rule_files` was dropped during mode switch without a central ruler/Server replacement.

**Procedure:**
1. Locate the rule owner and pre-cutover rule files/expressions.
2. Identify the **new rule evaluator** (Server or remote ruler).
3. Verify expressions have all required metrics/labels/retention.
4. Validate rule syntax and `for`/evaluation intervals in test/staging.
5. Confirm Alertmanager routes and data freshness accounting for remote-write delay.
6. Check WAN outage needs: must any critical alerts run locally?
7. If yes, use Server/hybrid or a local independent evaluator.

**Never** just deploy Alertmanager beside an Agent assuming it evaluates PromQL itself.

### 18.3. Case C — Receiver Returns 503/429, Agent WAL Grows

**Symptom:** `samples_pending` rises; `samples_retried_total`/lag rises; remote queries miss recent data.

**Runbook:**
1. Verify URL/TLS/DNS/proxy/auth and HTTP status codes.
2. Separate retries from non-recoverable failures and `dropped_total{reason=...}`.
3. Read queue lag **and** `time()-highest_sent_timestamp` to catch a stalled WAL watcher.
4. Check `shards`/`shards_desired`/`shards_max`, batch duration, and throughput.
5. Check receiver quotas/backend CPU/RAM/disk, especially on 429s.
6. Preserve disk headroom on `storage.agent.path`; track outage length against **version-specific** WAL recovery bounds.
7. If data loss looms, invoke DR/backfill approvals; never delete WAL.
8. Post-recovery, query the receiver at fixed timestamps to spot gaps rather than just waiting for pending to hit 0.

**Never** raise shards endlessly while the receiver is rate-limiting; it can trigger retry storms.

### 18.4. Case D — WAN Outage When Local Metrics and Alerts Are Needed

**Symptom:** Central query/ruler becomes unreachable; site Agent scrapes targets cleanly yet lacks local querying/rules.

**Conclusion:** If local PromQL/alerts during outages were a requirement, **Agent-only fails to meet it**. This is an architectural capability gap, not a tunable queue parameter.

**Action:** Protect Agent WAL and local scraping, observe via independent channels, and restore WAN/backend; in the postmortem, design a local Server/hybrid for critical subsets and alert routes in matching failure domains. Test losing central Alertmanager connectivity too.

### 18.5. Case E — Pod Replacement Wipes Backlog

**Symptom:** Agent had pending backlog, yet after rescheduling on `emptyDir`, pending drops to 0 and central shows a data gap.

**Explanation:** Agent holds no local history; WAL on ephemeral volumes vanishes with Pod lifecycle. `Pending=0` post-restart does not prove all samples shipped.

**Action:** Inspect Pod UID/volume/WAL path/eviction/OOM, measure the receiver data gap, inspect surviving logs/counters, and deploy RPO-appropriate persistence. To recover missing data, use official backend import/backfill tools—never copy raw Server TSDB files into the Agent path.

### 18.6. Case F — Switching Agent → Server Shows Empty History

**Symptom:** New Server queries current metrics fine, yet querying before cutover returns nothing from local TSDB.

**Explanation:** Server does not auto-import data previously remote-written by Agent. It builds local history only from new samples unless restored/imported via supported mechanisms.

**Action:** Keep the remote datasource for pre-cutover history; if local history is mandatory, plan supported import/restore/retention and check duplicates/labels. Never treat Agent WAL as a TSDB block archive.

### 18.7. Quick Error Lookup Matrix

| Sign | Likelihood | First check |
| --- | --- | --- |
| Agent UI works while PromQL API errors | Local querying unsupported | Mode and datasource |
| Rules stop firing | Agent has no evaluator | Central ruler/local Server |
| Server with `remote_write` still runs local queries | Normal behavior | No mode change needed |
| Agent healthy, receiver lagging | Remote-write path issue | Pending, lag, retries/drops |
| Pending drops to 0 yet receiver has gap | Drops, permanent failure, lost WAL | Query fixed timestamps |
| Agent RAM surges | Cardinality/churn/queue shards | Scrape rates, series, RSS |
| Server disk grows while `remote_write` healthy | Local TSDB/WAL/compaction | TSDB retention/Head metrics |
| Agent config includes `rule_files` | Server → Agent mismatch | `promtool check config --agent` |
| Central dashboard missing one metric | Filter/relabel/tenant/receiver | End-to-end samples |
| One replica dies, aggregate send rate keeps rising | Other replicas mask outage | Per-instance identity |
| Central alerts arrive late | Ingest lag + rule interval | Ruler/query freshness |
| Agent ready yet receiver returns 403 | Readiness skips delivery checks | Token/tenant permissions |
| Agent WAL path differs from Server TSDB path | By design | Never share directory |
| Operator overwrites manual edits | Reconciliation | Edit CRD/GitOps source |

### 18.8. Triage Report Template

```text
INCIDENT_ID:
UTC_START:
BUSINESS_IMPACT:
MODE: Server | Agent | Hybrid
PROMETHEUS_AND_OPERATOR_VERSIONS:
DATASOURCE_AND_REMOTE_BACKEND:
LOCAL_QUERY_REQUIRED / AVAILABLE:
LOCAL_RULES_REQUIRED / EVALUATOR_OWNER:
ALERTMANAGER_ROUTE_AND_FAILURE_DOMAIN:
SCRAPE_TARGETS_STATUS:
REMOTE_WRITE_DESTINATIONS:
QUEUE_PENDING_AND_SENT_LAG:
FAILED / RETRIED / DROPPED_COUNTS:
WAL_PATH / PERSISTENCE / FREE_DISK:
RECEIVER_INGEST_AND_QUERY_VISIBILITY:
CENTRAL_RULER_DATA_FRESHNESS:
HA_REPLICA_LABELS / DEDUP:
LAST_CONFIRMED_SAMPLE_TIMESTAMP:
ROOT_CAUSE:
AUTHORIZED_REMEDIATION:
ROLLBACK:
CONFIRMED_DATA_GAP:
OWNER_AND_FOLLOW_UP:
```

Classify findings as **CONFIGURATION_MISMATCH**, **ARCHITECTURAL_GAP**, **RUNTIME_INCIDENT**, or **INSUFFICIENT_DATA**. Distinguish Agent intentionally lacking querying/rules from an actual broken Server.

## 19. Case-Study Exercises with Answers

All scenarios and numbers below are **hypothetical** for learning mode selection; they do not describe a tested production system.

### Exercise 1 — Local Dashboards When WAN Drops

A plant requires viewing local CPU/request latency even during an 8-hour WAN outage. Someone proposes running Agent-only to save RAM.

**Answer:** Agent-only cannot satisfy local PromQL/history. Choose local Server or hybrid with a Server for critical targets; plan TSDB retention, disk, Alertmanager, and run a WAN isolation drill.

### Exercise 2 — Server Using Remote Write Keeps Rules

A Prometheus Server remote-writes to Mimir and runs `rule_files`. Is switching to Agent mandatory to use Mimir?

**Answer:** No. Server retains local queries/rules, and `remote_write` is optional. Switch to Agent only when ready to move all local querying/rule needs elsewhere.

### Exercise 3 — Agent Shipping to an Ingestion-Only Endpoint

Receiver exposes `/api/v1/write` with no query API/ruler. Grafana points to Agent.

**Answer:** The architecture lacks a query engine. Add a PromQL-compatible query service and ruler if alerting is desired; Agent provides no local PromQL.

### Exercise 4 — Agent Plus Alertmanager

Does deploying Alertmanager beside Agent automatically generate `up==0` alerts?

**Answer:** No. Alertmanager routes alert events; it does not evaluate PromQL rules. You need a Server/remote ruler.

### Exercise 5 — Identical Scrape Configs, Equal Remote Results?

Server and Agent scrape the same targets with the same static discovery.

**Answer:** Not guaranteed. External labels, metric/write relabeling, remote queue loss, receiver dedup/tenancy, scrape timing, and sample types can differ; compare data end-to-end.

### Exercise 6 — Changing Port 9090 to 9095

Does changing `--web.listen-address` turn Server into Agent?

**Answer:** No. Mode is determined by `--agent`/version-specific flags; port only changes the listener/status UI.

### Exercise 7 — Legacy Flag

Prometheus 3.x Helm values still pass `--enable-feature=agent` from 2021.

**Answer:** The 3.0 migration guide switches to `--agent`. Check the binary version and real flags, update Operator/Helm config sources, and validate before rollout.

### Exercise 8 — Agent Has a WAL, So Can It Query Locally?

**Answer:** No. WAL serves forwarding/recovery, not local TSDB queries/indexes/rules.

### Exercise 9 — Agent Retention `max-time` 4h and 3h Outage

Can you guarantee zero sample loss during a three-hour outage?

**Answer:** No. 4h is the current CLI `max-time` retention bound, not a replay guarantee; truncation, queues, disk, restarts, receiver, and version all affect outcome. Agent docs also contain historical 2h buffer descriptions. Testing and a DR plan are required.

### Exercise 10 — Agent Pod Loses `emptyDir`

Pod is replaced while receiver is down. Is there a risk of losing unsent samples?

**Answer:** Yes, because ephemeral WAL vanishes with the Pod. Evaluate PVCs/RPO/termination grace rather than treating post-restart `pending=0` as success.

### Exercise 11 — Long Local Server Retention Guarantees Remote Write Catch-Up?

Server retains blocks for 30 days; receiver goes down for 10 hours. Does Server automatically replay all 10 hours via `remote_write` upon recovery?

**Answer:** Not guaranteed. Remote-write WAL/replay windows have separate limits; local historical data survives, yet backfill requires an official workflow.

### Exercise 12 — `rule_files` in Agent Config

An engineer keeps `rule_files` assuming Agent runs the rules because the YAML syntax looks valid.

**Answer:** Functionally wrong. Agent runs no rule manager; validate with `promtool check config --agent` and move rules to Server/ruler.

### Exercise 13 — Where to Query `up`?

After switching modes, `curl /api/v1/query?query=up` against Agent fails.

**Answer:** Run PromQL against the remote query service holding data, or another Server. Agent status `/targets`/`/metrics` help verify scraping, not replace a query engine.

### Exercise 14 — Missing Remote Queue Metrics

Central query returns nothing for `prometheus_remote_storage_samples_pending`; dashboard fills zero.

**Answer:** Do not fill zero blindly. Agent self-scraping may be missing, `remote_write` itself may be broken, the backend may lack data, or metric names changed by version. Inspect `/metrics` directly and check expected inventory.

### Exercise 15 — Recorded Series Vanished

A rule previously generated `cluster_service:http_requests:rate5m`. Post Server→Agent migration, dashboards querying that series show empty.

**Answer:** Agent evaluates no rules. Move the rule to a central ruler or keep a local Server running it; check data freshness and output names/labels.

### Exercise 16 — Disk-Full Alert Must Survive On-Site

WAN fails, yet on-call still needs local disk-full alerts.

**Answer:** Local Server/hybrid or an independent local alert evaluator, paired with a notification path not dependent on the broken WAN.

### Exercise 17 — Sizing from Active Series

50,000 series scraped every 10s; ideally how many samples/s?

**Answer:** `50,000 / 10 = 5,000 samples/s`. Agent WAL/remote egress capacity cannot be predicted solely from bytes/sample of Server compacted blocks.

### Exercise 18 — Cardinality Spikes After Enabling Agent

A `request_id` label creates millions of series, spiking Agent RAM and receiver cost. Does switching to Agent fix it?

**Answer:** No. Trim cardinality at instrumentation/relabeling per policy, and check queue/series churn and tenant quotas.

### Exercise 19 — Two Replicas Sharing an Identity

Two Agents scrape together both setting `prometheus_replica="a"`.

**Answer:** Risks duplicate/overlapping data or bad dedup. Design distinct identities and policy-aligned backend HA dedup.

### Exercise 20 — Sharding vs. Replication

Two Agents split targets evenly, each target scraped by only one shard. Is that dual-redundancy HA?

**Answer:** No; that is sharding for load distribution. HA replication requires intentional redundant collection and receiver deduplication.

### Exercise 21 — Receiver Queryable Yet Zero Alerts

Agent ships complete data to a query-compatible backend, yet `up==0` alerts never fire.

**Answer:** Check the **ruler/evaluation engine** and Alertmanager routes. Having a query endpoint does not mean a rule evaluator is active.

### Exercise 22 — Float Metrics Healthy Yet Native Histograms Broken

After switching to Agent, CPU Gauges have data while remote p95 latency dashboards are empty.

**Answer:** Check native histogram send config, RW1/RW2 receiver compatibility, histogram error/drop counters, and metric labels; never assume remote write is healthy from float samples alone.

### Exercise 23 — Server-Only Without Remote Write

Can you run PromQL/recording/alerting rules on a standalone Server?

**Answer:** Yes, with rules and Alertmanager properly configured. `remote_write` is not a prerequisite for Server querying/rules.

### Exercise 24 — Need Local Queries Only for Critical Metrics

Must two collectors scrape every target?

**Answer:** No. A local Server can monitor only the critical subset while Agent handles the global fleet, or local Server can scrape everything and remote write; balance duplicate collection, RPO, and cost.

### Exercise 25 — Agent → Server and Needing Seven Days of History

The new Server cannot query last week, while the remote backend still holds it.

**Answer:** Server does not automatically inherit Agent's past history. Keep the remote datasource or perform supported import/restore checking retention/duplicates.

### Exercise 26 — Agent Ready Yet Receiver 403

**Answer:** Ready only confirms lifecycle endpoints are healthy, not delivery. Check tokens/tenants, failure counters, and receiver logs; raising shards never fixes auth.

### Exercise 27 — Central-Only Monitoring, WAN Drops

Central dashboard stops seeing Agent self-metrics, leaving unclear whether Agent is still scraping.

**Answer:** Missing an independent monitoring path. Add local Server/probes/secondary telemetry and an incident workflow reaching Agent status during WAN outages.

### Exercise 28 — Using Server Path for Agent

Automation runs `--agent --storage.tsdb.path=/data` without an Agent WAL path.

**Answer:** Use `--storage.agent.path` for Agent and `--storage.tsdb.path` for Server. Never share a live data directory.

### Exercise 29 — Copying Server Blocks into Agent Path to Replay

**Answer:** Invalid. Agent WAL is not equivalent to TSDB blocks. Use backend-supported historical import/backfill/snapshots under controlled procedures.

### Exercise 30 — When Is Agent-Only Acceptable?

A cluster needs no local querying/rules, central backend has query/ruler/retention/HA, alerts and outage RPO were tested, and Agent has WAL persistence plus independent monitoring.

**Answer:** Agent-only is a valid candidate for canary; still verify remote data visibility, scrape parity, queue lag, cost, and rollback.

### Exercise 31 — Site Survivability Requirement During WAN Outage

"During a 6h external disconnect, on-call must view the last 15 minutes of CPU/latency and receive local alerts."

**Answer:** Agent-only fails. Choose Server/hybrid with local storage, rule evaluator, and matching notification path; prove via an outage drill.

### Exercise 32 — Measuring System-Wide Efficiency

A benchmark shows Agent uses 50% of Server local RAM while remote backend storage/query costs triple.

**Answer:** You cannot claim Agent reduces **total cost** by 50%. Account for local, network egress, central storage/ruler, HA, backups, and operations across identical workloads/SLOs.

## 20. Acceptance Checklist for Choosing Server, Agent, or Hybrid

### 20.1. Business and Architectural Requirements

- [ ] Documented **business requirements**: collection, local querying, rules, alerting, global view, or long-term retention.
- [ ] Confirmed whether users/apps must call **local `/api/v1/query` and `query_range`**.
- [ ] If local queries are mandatory, selected **Server/hybrid**, not Agent-only.
- [ ] Inventoried local recording rules, alerting rules, evaluation intervals, `for`, and dependencies.
- [ ] If local rules are mandatory, retained Server or a real local evaluator.
- [ ] Distinguished **rule evaluator** from **Alertmanager router**, never treating them as one component.
- [ ] Identified where the central PromQL query service and central ruler run.
- [ ] Verified remote-write receiver actually supports querying/retention/rules per architecture, not merely an ingestion URL.
- [ ] Defined local retention, history, and RPO/RTO per site/cluster.
- [ ] Described behavior for 15-minute, multi-hour, and >WAL-horizon WAN outages.
- [ ] Verified critical alerting continues operating within required failure domains.
- [ ] If combining global queries and local alerts, hybrid ownership boundaries are explicit.
- [ ] Not marking Agent "passed" merely for low RAM in a microbenchmark.
- [ ] Compared total cost (local + network + central storage/query/ruler/HA), not just local RSS.

### 20.2. Configuration and Versioning

- [ ] Recorded Prometheus version, mode, flags, and Operator version if applicable.
- [ ] Using **`--agent`** on Prometheus 3.x, not copying legacy `--enable-feature=agent`.
- [ ] Using **`--storage.agent.path`** for Agent; **`--storage.tsdb.path`** for Server.
- [ ] Never reusing one live data directory across both modes.
- [ ] Aware `--web.listen-address` controls port; not assuming Agent defaults to 9095 implicitly.
- [ ] Agent YAML contains scrape/SD and `remote_write`, free of invalid local `rule_files`/alerting/`remote_read`.
- [ ] Executed/defined `promtool check config --agent` and staging startup testing.
- [ ] Server YAML has accurate rule files and Alertmanager config where alerts are needed.
- [ ] Validated recording/alerting rule syntax with unit tests when shifting evaluators.
- [ ] Configured `scrape_interval`, `scrape_timeout`, `metrics_path`, SD/RBAC, and relabeling accurately.
- [ ] External labels `cluster`, `replica`, `tenant` designed to prevent duplicates/cross-tenant leaks.
- [ ] `remote_write` credentials, TLS, tenant headers, and URL sourced from secrets, never hardcoded tokens.
- [ ] `write_relabel_configs` avoids dropping metrics needed for central rules/dashboards.
- [ ] Native histogram/exemplar/metadata compatibility tested with receiver.
- [ ] If using Operator, deploying **`kind: PrometheusAgent`** CRD matching version instead of Pod edits overwritten on reconcile.
- [ ] Aware `PrometheusAgent` CRD is `monitoring.coreos.com/v1alpha1` in reference docs and verified installed cluster schema.
- [ ] Not enabling Agent DaemonSet `spec.mode` if Operator lacks the matching feature gate.
- [ ] `ServiceMonitor`/`PodMonitor`/`Probe` selectors verified in the right namespaces with RBAC.

### 20.3. Reliability and Data Preservation

- [ ] Understood Agent WAL is a **retransmission buffer**, not a queryable local TSDB/history store.
- [ ] Aware Server local TSDB maintains WAL, Head, blocks, compaction, and retention.
- [ ] Distinguished Server block retention from Agent WAL retention min/max flags.
- [ ] Reconciled "~2h in old Agent guide" vs. "4h `max-time` in current CLI"; **no 4h zero-loss promise**.
- [ ] Sized disk headroom for Agent WAL peaks and Server TSDB/compaction.
- [ ] Documented Pod persistence policy (PVC vs. ephemeral), restarts/evictions/termination, and RPO.
- [ ] Dedicated runbook for 429/503 receiver incidents—never blindly increasing shards or deleting WAL.
- [ ] Documented how to distinguish pending, lag, retries, non-recoverable failures, and drops.
- [ ] Sender monitoring does not depend solely on the **exact remote receiver being monitored**.
- [ ] Expected inventory/health checks detect losing a single Agent replica.
- [ ] Verified HA sharding vs. replication and backend dedup semantics.
- [ ] Central receiver/query/ruler/Alertmanager span failure domains and HA matching SLOs.
- [ ] Backups/snapshots/long-term retention placed on appropriate components, never on Agent WAL.
- [ ] Backfill/restore plan exists if remote-write replay horizon is exceeded and valid source data remains.

### 20.4. Migration, Grafana, and Operations

- [ ] Inventoried Grafana datasources pointing to old Server and planned transition to a queryable backend.
- [ ] Recording metrics lost when dropping Server rule manager have replacement/ruler ownership.
- [ ] Local alerts migrated or retained where evaluation is required.
- [ ] Canary dual-running Server/Agent controls duplicate scrapes and external labels.
- [ ] Never copying TSDB blocks to Agent WAL or Agent WAL to Server TSDB as "automatic migration."
- [ ] New Server not assumed to carry historical data previously shipped by Agent.
- [ ] Tested `/targets`/SD/`/metrics` on Agent and local query API on Server/central backend.
- [ ] `/-/ready` treated as process readiness, not proof receiver has complete data.
- [ ] Central dashboards track queue pending, lag, send rate, failed/retried/dropped alongside sender identity.
- [ ] At least one canary metric reconciles sender/receiver data at matching UTC timestamps.
- [ ] If staging Agent/receiver is unreachable, mark **INSUFFICIENT_DATA**, never auto-declare PASS.
- [ ] Assigned owners for `remote_write`, WAL data protection, backend/ruler, Alertmanager, and incident escalation.
- [ ] GitOps/change management, canary, observation window, and rollback ready for mode migrations.
- [ ] Final verdict recorded as **SERVER / AGENT / HYBRID** with rationale, accepted risks, and test evidence.
- [ ] Tested at least one "receiver unavailable" scenario and one "central query/ruler unavailable" scenario in an authorized environment.
- [ ] Never equating finishing documentation with deployment, lab execution, or academic QA.

## 21. Official References

Use the references below to cross-check **your exact running version**. Specifically, Agent mode docs contain legacy buffer/port examples while current CLI references specify different defaults; in real deployments prioritize `prometheus --version`, `--help`, and release-specific docs.

- [Prometheus — Agent Mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/): Agent definition, retained scrape/SD, disabled local query/rules/alerting, dedicated WAL, limits, and startup flags.
- [Prometheus — CLI reference](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--agent`, `--storage.agent.path`, retention min/max, `--storage.tsdb.path`, `--web.listen-address`, and Server-only flags.
- [Prometheus — Migration 3.0](https://prometheus.io/docs/prometheus/latest/migration/): `--enable-feature=agent` moving to dedicated `--agent`; other config/behavior changes between 2.x and 3.x.
- [Prometheus — promtool commands](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check config --agent`, config/rules validators, and testing utilities.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `remote_write`, `write_relabel_configs`, `external_labels`, `rule_files`, and HTTP/TLS/auth parameters.
- [Prometheus — Local storage](https://prometheus.io/docs/prometheus/latest/storage/): Head/WAL/TSDB blocks/compaction, retention, local durability caveats, and remote storage integrations.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL watcher, shard queues, buffer/batching, memory/CPU, backlog when receiver down, and risk limits.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant/range queries and targets/discovery APIs; distinguishing Server query routes from Agent status/targets.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule evaluation, writing series, and missed iterations during slow queries.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`/`for`/labels, Alertmanager relationship, and where alerts evaluate.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): testing recording/alerting rules after migrating evaluators.
- [Prometheus — Metric/label naming](https://prometheus.io/docs/practices/naming/): label design, cardinality, and metric identity.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `PrometheusAgent` CRD, `PrometheusAgentSpec`, `remoteWrite`, selectors, and deployment mode/feature gates.
- [Prometheus Operator — Design](https://prometheus-operator.dev/docs/getting-started/design/): distinct roles of `Prometheus` and `PrometheusAgent` with `ServiceMonitor`/`PodMonitor`.
- [Prometheus Operator — Agent guide](https://prometheus-operator.dev/docs/platform/prometheus-agent/): deploying the Agent CRD and managing config via Operator.
- [Prometheus Operator — Agent support proposal](https://prometheus-operator.dev/docs/proposals/implemented/prometheus-agent/): Operator Agent design context, WAL-only, and differences from Server mode.
- [Prometheus — Agent mode introduction](https://prometheus.io/blog/2021/11/16/agent/): Agent history from Prometheus 2.32 and early experimental flag; **do not use the old blog instead of current CLI docs**.
- [Prometheus — API stability](https://prometheus.io/docs/prometheus/latest/stability/): Agent mode is part of the stable API surface in Prometheus 3.x, while on-disk formats and self-metric labels may change.
- [Prometheus — Remote Write 1.0](https://prometheus.io/docs/specs/remote_write_spec/): wire protocol for sender/receiver.
- [Prometheus — Remote Write 2.0](https://prometheus.io/docs/specs/remote_write_spec_2_0/): messages/metadata/native histograms and receiver acknowledgment semantics; verify backend support.
