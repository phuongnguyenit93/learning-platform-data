# Evaluating Queryability, Retention, and Deduplication of the Receiving System

## 1. Problem Statement: A Working Remote Write Endpoint Is Not Enough for Sign-Off

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus collects time-series metrics via scraping, service discovery, and relabeling, stores them in its TSDB, and powers PromQL, recording/alerting rules, and Grafana. When data must be retained longer, centralized across clusters, or served through a shared platform, teams typically use **remote write** to ship samples to a receiving system (*receiver*).

Consider a production setup with two Prometheus instances:

```text
prometheus-a ──remote_write──┐
                             ├──> metrics receiver / long-term backend
prometheus-b ──remote_write──┘
                                      │
                                      └──> Query API ──> Grafana / rules / clients
```

Both senders report successful remote write. Yet that alone **leaves three core questions unanswered**:

1. **Queryability:** Can ingested metrics actually be read via PromQL, through which endpoint, and do they preserve labels, timestamps, metric types, and latency distributions accurately across recent and historical ranges?
2. **Retention / Durability:** How long does data stay queryable across hot and long-term storage tiers? When a sender stops, a receiver restarts, object storage blips, or the compactor fails, does data survive per policy?
3. **Deduplication:** When two Prometheus replicas **scrape the same workload**, is traffic double-counted? And if one replica dies, does querying fail over cleanly without dropping or stitching series incorrectly?

A receiver can **accept bytes over HTTP without exposing a PromQL query API**; a query tier may render fresh data while falling short of 90-day retention; and a durable store may report **2× QPS** without configured replica deduplication. All three dimensions must be tested independently rather than signing off on Remote Write HTTP 2xx alone.

### 1.1. Learning Outcomes

After completing this lesson in the **Remote Storage** chapter, you will be able to:

- Distinguish **sender**, **receiver**, **ingestion**, **query frontend/querier**, **TSDB/blocks/object storage**, **compactor**, **HA replica**, and **tenant**.
- Trace Remote Write from WAL/queues across the network to the backend, **without confusing HTTP ACKs with queryability or retention**.
- Build practical PromQL checks covering **instant/range queries, metric labels, counters, classic/native histograms, exemplars, staleness, and downsampling**.
- Distinguish **HA ingestion deduplication** (electing one leader stream) from **query-time deduplication** (merging replica streams on read).
- Verify local and long-term retention, compaction health, bucket/object lifecycles, recovery behavior, and storage replication boundaries.
- Read lag, failed-sample, and retry metrics, and build runbooks for missing, skewed, duplicated, or prematurely aged data.
- Write an acceptance report backed by **evidence, pass/fail verdicts, SLOs, constraints, and product caveats**.

**Boundary:** This lesson focuses on evaluating remote storage receiving systems without assuming every vendor shares identical APIs or flags. Commands use synthetic URLs and tenants; never transmit test Remote Write batches, delete data, change retention, or toggle HA features in production without authorization.

## 2. Architecture Model: Ingest, Storage, and Querying Are Separate Paths

```mermaid
flowchart LR
    S1["Prometheus A<br/>scrape + WAL"] --> Q1["remote_write<br/>queue/shards"]
    S2["Prometheus B<br/>scrape + WAL"] --> Q2["remote_write<br/>queue/shards"]
    Q1 --> W["Receiver / Distributor<br/>validate, rate limit, tenant"]
    Q2 --> W
    W --> I["Ingesters / local TSDB<br/>hot data"]
    I --> C["Block upload / compactor"]
    C --> O["Object storage<br/>long-term blocks"]
    I --> R["Query service<br/>querier/frontend"]
    O --> R
    R --> G["Grafana, API clients<br/>recording/alerting"]
    D["HA dedup policy"] -.-> W
    D -.-> R
    T["Retention policy"] -.-> I
    T -.-> O
```

This is a **functional diagram**, not an exact topology for every product. Grafana Mimir uses distributor, ingester, query-frontend, querier, store-gateway, and compactor components; Thanos Receive pairs a receiver with hashrings/object storage while Thanos Querier reads multiple StoreAPIs. **Never assume every receiver matches every component box here.**

### 2.1. Frequently Confused Terms

| Term | Function | What Must Not Be Inferred |
| --- | --- | --- |
| **Sender** | Prometheus or agent pushing Remote Write | Sender does not govern receiver retention |
| **Receiver / Ingest API** | Receives, authenticates, validates, and buffers/stores data | An ingest endpoint does not guarantee a PromQL read API exists |
| **HTTP ACK** | Receiver responds 2xx to an inbound write | Does not confirm data reached object storage or persists forever |
| **Query frontend / querier** | Accepts PromQL, locates data tiers, and evaluates queries | Blocks in storage aren't guaranteed queryable if StoreAPI/metadata fails |
| **Hot storage / ingester** | Recent telemetry stored for fast reads | Does not imply 90-day history exists |
| **Object storage** | Long-term block repository | Objects sitting in buckets aren't automatically visible to queriers |
| **Compactor** | Merges blocks, enforces retention, optionally downsamples | Compaction does not deduplicate two HA senders |
| **HA replicas** | Two+ Prometheus servers scraping identical targets for redundancy | Doubling raw samples breaks totals without deduplication |
| **Tenant** | Identity, isolation, and quota boundary | A raw `tenant` metric label is no substitute for authenticated tenant identity |

### 2.2. Three Paths to Verify

**Write path:**

```text
scrape → Prometheus WAL → remote-write shards → HTTPS → receiver → ACK
```

**Read path:**

```text
Grafana/PromQL → query API → recent ingesters / historical blocks → result
```

**History lifecycle path:**

```text
block creation/upload → compaction/downsampling → retention → deletion
```

Bottlenecks on one path do not always surface symmetrically elsewhere. For instance, local scraping and local Prometheus stay spotless while receiver ingestion lags 20 minutes; or writes return 2xx for weeks while a broken compactor fails to prune expired blocks.

### 2.3. Pre-Selection Vendor Questions

Ask your backend provider:

1. Which **Remote Write v1 / v2** contracts are ingested? How are floats, classic/native histograms, exemplars, metric metadata, and created timestamps supported?
2. Is a **Prometheus-compatible HTTP query API** exposed directly, or through a separate querier/read gateway?
3. What is typical **read-after-write lag** near real time, and what consistency guarantees exist?
4. How are hot/local and object-store retention configured, does the compactor enforce them reliably, and how are errors monitored?
5. Does deduplication happen at **ingest time** or **query time**? Which labels identify HA replicas?
6. What rules govern cluster/tenant limits, partial responses, data residency, encryption, and backups?
7. What metrics/logs reconcile samples sent vs. accepted vs. returned, 4xx/429/5xx rejections, queue lag, and cost?

If a vendor only proves `/api/v1/write` returns HTTP 2xx, **acceptance criteria remain unmet**.

## 3. Evaluation Framework: One Capability Table and Three Acceptance Gates

Define three gates:

| Gate | Minimum Criterion | Evidence |
| --- | --- | --- |
| **Q — Queryable** | Canary series query accurately with exact scope, labels, and timestamps via required APIs & expressions | PromQL outputs, HTTP codes, local-vs-remote parity |
| **R — Retained** | Retention window and resolutions hold across recent and historical tiers, with tested block-fault/restore workflows | Queries across data ages, retention configs, compactor/storage metrics, restore checks |
| **D — Deduplicated** | HA replicas never double-count; failover avoids unbudgeted gaps | Dedup on/off checks where supported, label audits, controlled replica failover |

**Approve overall acceptance only when Q, R, and D all PASS per system requirements.** If a setup has no HA pair because each sender monitors **distinct workloads**, Gate D becomes **N/A with written justification**, never auto-PASS.

### 3.1. Prioritizing Requirements

| Priority | Requirement Tier | Examples |
| --- | --- | --- |
| **P0 — Mandatory** | Zero silent data loss/corruption, tenant isolation, accurate Counters, contracted retention, zero HA double-counting | Production SLO dashboards and paging alerts |
| **P1 — Important** | Query p95 latency, read-after-write lag, native histograms/exemplars if utilized | Incident triage and capacity planning |
| **P2 — Optional** | Multi-resolution downsampling, extended APIs, convenience UI tools | Multi-year trends and exploratory queries |

Never accept a backend failing a P0 gate ("HA QPS must not double") simply because panels load fast. Conversely, never demand multi-year downsampling on a lightweight 7-day float-only setup.

### 3.2. Concrete Metrics for Acceptance Testing

- **Freshness lag**: gap between newest source sample timestamp and newest receiver-queryable timestamp.
- **Read availability**: share of valid queries returning successfully within defined scenarios/windows.
- **Query correctness**: do labels, Counter values, rates, histograms, and service totals match baselines within error budgets?
- **Retention coverage**: oldest queryable data age, separating raw vs. downsampled tiers.
- **HA dedup factor**: deduplicated aggregate output versus a single-source/counter baseline.
- **Failure recovery**: time for fresh data visibility to recover after sender/receiver restarts or replica failover.
- **Cost & capacity**: active series counts, stored bytes, read/write QPS, query p95, egress, and cardinality limits.

Anchor every numerical threshold to approved SLOs and business requirements rather than copying arbitrary defaults across backends.

## 4. Comparing Common Receiver Deployment Models

Never evaluate a "remote write receiver" by brand name without checking **which components are actually deployed**. A full suite supports rich capabilities, whereas a standalone ingest component may expose zero query APIs.

| Deployment Model | Accepts Remote Write | Query Path | Retention | HA Dedup to Verify |
| --- | --- | --- | --- | --- |
| **Prometheus server with receiver enabled** | Yes when config/flag enabled | That Prometheus's HTTP API | Local TSDB retention | Do not assume automatic HA dedup between two senders |
| **Thanos Receive + Thanos Query/Store** | Thanos Receive ingests (optionally via hashring) | Thanos Querier fans out across Receive/Store/Sidecar StoreAPIs | Receive local TSDB + long-term bucket via Compactor | Thanos Querier deduplicates on configured replica labels—verify config |
| **Full Grafana Mimir stack** | Distributors / ingest tier accept writes | Query-frontend / queriers over ingesters & store-gateways | Object store enforced by Compactor | Distributor HA tracker when enabled with matching cluster/replica labels |
| **Other Prometheus-compatible managed/custom backends** | Per provider ingest contract | Per provider query API / adapter docs | Per plan, tenant, and storage policy | Per vendor dedup mechanism—always test explicitly |

### 4.1. Prometheus Server as Receiver: Special Case

While Prometheus exposes a Remote Write receiver when flagged on, official docs caution that it **is not an efficient ingestion method for heavy workloads**; deploy cautiously. Pushing metrics into another Prometheus **never turns it into a distributed, multi-tenant, HA-deduplicating archive**.

Never use a standalone Prometheus receiver test to assume every "Prometheus-compatible write endpoint" offers identical PromQL, retention, or deduplication behavior.

### 4.2. Thanos Receive: Write and Read Are Distinct Services

Thanos Receive accepts batches, routes across hashrings, writes to local TSDBs, and ships blocks to object storage, while Thanos Querier exposes a Prometheus-compatible Query API across StoreAPIs.

- **Receiver hashring replication** improves write resilience—not HA **scrape** deduplication between two Prometheus scrapers.
- **Query-time deduplication** requires configuring matching replica labels on Thanos Querier.
- **Thanos Compactor bucket retention** operates independently from Thanos Receive's local TSDB retention.
- Querying hot Receive TSDBs versus historical object-store blocks differs in latency, path, and downsampled resolution.

### 4.3. Grafana Mimir: HA Tracker Is Conditional

Grafana Mimir supports ingest-time HA deduplication at the **distributor** using an HA tracker keyed on **cluster label + replica label** plus leader election:

- Both HA replicas within a tenant must share the **same cluster label** and carry **distinct replica labels**.
- Samples from the elected leader ingest cleanly; samples from non-leader replicas are intentionally discarded.
- If the leader stops reporting past the failover timeout, Mimir elects the healthy replica.
- The HA tracker strips the replica label at ingestion while keeping the cluster label intact.
- Missing or mismatched HA labels silently bypass deduplication.

**Notable detail:** Mimir docs describe returning HTTP `202 Accepted` when dropping samples from a non-elected replica as **expected intentional deduplication**, not data loss. Never equate "all 2xx requests" with "all samples stored" when HA deduplication is active.

### 4.4. Preliminary Selection Matrix

| Use Case | Mandatory Checks |
| --- | --- |
| Low-volume lab | Prometheus receiver suffices if query/retention match—don't extrapolate to high scale |
| Two HA scrape replicas | Validate backend-specific HA tracker or query-time dedup |
| Multi-tenant production | Auth, tenant routing, quotas, and isolation across both write and read tiers |
| 6–24 months retention | Object store health, compactor retention, long-range reads, and cost |
| 30-day queries across millions of series | Query frontend caching/splitting/sharding; evaluate p95 and partial-response behavior |
| Native histograms / metadata | Validate v1/v2 negotiation and readback on both write and query paths |

This table defines **required test scenarios**, never claiming one product universally beats another.

## 5. Verify the Remote Write Contract Before Testing Queries

A Prometheus sender reads the WAL, enqueues samples into shards, and pushes HTTP requests to the configured destination. Remote Write is an **outbound sample stream** with its own wire format—not PromQL.

### 5.1. Illustrative Sender Configuration

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-east
    replica: a

remote_write:
  - url: https://metrics-receiver.example.org/api/v1/push
    remote_timeout: 30s
    queue_config:
      min_shards: 1
      max_shards: 10
      capacity: 10000
      max_samples_per_send: 2000
```

This is **purely illustrative**—actual paths vary by product (`/api/v1/push`, `/api/v1/write`, etc.). Verify exact **provider documentation and release notes**.

The snippet also omits TLS, authorization, proxies, tenant headers, and secret references; production configs must include valid security controls and secret management.

### 5.2. How `external_labels` Shape Outbound Data

Prometheus attaches `global.external_labels` on outbound communications like Remote Write to distinguish clusters and replicas:

```text
Sender A: cluster="prod-east", replica="a"
Sender B: cluster="prod-east", replica="b"
```

This creates two distinct labelsets for the same workload. Local Prometheus queries may omit external labels on raw series while remote storage stores them—always inspect **labelsets at the receiver**, not solely locally.

**Never drop `cluster` carelessly**: if two clusters share identical `job`/`instance` names, deduplicating strictly by replica risks merging completely separate clusters together. Preserve cluster and tenant identity labels, dropping/merging only the designated **replica label**.

### 5.3. Write Relabeling Runs Before the Receiver

Prometheus executes `write_relabel_configs` per destination **after external labels are attached**. Example forwarding only job `checkout`:

```yaml
remote_write:
  - url: https://metrics-receiver.example.org/api/v1/push
    write_relabel_configs:
      - source_labels: [job]
        regex: checkout
        action: keep
```

Consequently:

- Local Prometheus keeps other jobs.
- The receiver **cannot query dropped jobs** because they were never shipped.
- An empty remote query may reflect **sender policy**, not receiver loss.

Never expect 1:1 local-to-remote sample parity while write relabeling, HA deduplication, ingest quotas, or drop filters are active.

### 5.4. Remote Write 1.0 vs. 2.0

| Criterion | Remote Write 1.0 | Remote Write 2.0 |
| --- | --- | --- |
| Goal | Ship samples via HTTP / Protobuf / Snappy | Updated wire contract for richer types & efficiency |
| Base message | `prometheus.WriteRequest` | `io.prometheus.write.v2.Request` |
| Float samples | Yes | Yes |
| Native histograms | Implementation & extension dependent | First-class protocol representation |
| Metadata, created timestamps, exemplars | Not guaranteed in core v1 spec | Designed to travel consistently with TimeSeries when available |
| Receiver support | Broad, still requires sender/receiver testing | Must verify receiver parses v2 explicitly |

**Version notice:** in reviewed Prometheus documentation, Remote Write 2.0 remains **experimental**; defaults and behaviors shift across versions. Never switch `protobuf_message` to v2 in production until receiver compatibility is confirmed.

Furthermore, a receiver returning 2xx may **still omit read-path support** for native histogram PromQL or exemplars; writing metadata in Protobuf means little unless the query path preserves and returns it.

### 5.5. Never Confuse HTTP 2xx With "All Samples Durably Saved"

Under Remote Write:

- HTTP 2xx confirms acceptance per receiver contract; actual durability hinges on backend commits/replication.
- HA deduplication backends intentionally **drop non-leader replica samples** while returning success statuses.
- Backends enforcing **partial ingestion** or series caps signal drops via headers, responses, or backend metrics.
- HTTP 400 indicates bad payloads, auth/tenant mismatches, or invalid labels—endless retries will not help.
- HTTP 429/5xx follow **sender retry/backoff policy** rather than guaranteeing zero data loss.

Under Remote Write 2.0, response headers count written samples, histograms, and exemplars so clients can reconcile delivery—check exact protocol and backend support before assuming v1 exposes similar feedback.

## 6. Write Path Durability: WAL, Queues, and Receiver Outages

Prometheus reads samples from its **WAL** into sharded `remote_write` queues for HTTP batching. Slow or down receivers cause backlogs to accumulate.

```mermaid
flowchart LR
    W["Prometheus WAL"] --> Q["Remote-write queues<br/>shards + retry"]
    Q -->|HTTP requests| R["Receiver"]
    R -->|ACK / errors| Q
    R --> S["Ingest / durable storage"]
    L["Queue lag / pending"] -.-> Q
    X["Outage longer than<br/>WAL replay horizon"] -.-> W
```

### 6.1. Backpressure and Data-Loss Exposure

Prometheus remote write tuning docs explain that when a queue shard fills, WAL reading blocks; once the receiver recovers, retries drain the backlog. However, the WAL does not retain records indefinitely for Remote Write.

Under typical settings, if a destination stays down **longer than roughly two hours**, WAL compaction/truncation may delete unsent records before replay. Never promise **"2 hours is always safe"**—the real replay window depends on ingest rates, WAL sizing, sender release, and config.

Separate three distinct timers cleanly:

1. **Local sender retention** — TSDB blocks retained on the sender.
2. **Remote-write replay window** — unsent samples still buffered in active WAL segments.
3. **Receiver storage retention** — how long ingested data persists remotely.

None of these three substitutes for the others.

### 6.2. Key Metrics on the Sender

Verify exact names/labels against `/metrics` on your Prometheus release. Common metrics include:

```promql
prometheus_remote_storage_samples_pending
```

Tracks float samples queued in shards; persistent growth flags a backlog without alone proving sample loss.

```promql
prometheus_remote_storage_samples_failed_total
```

Tracks non-recoverable send failures; inspect alongside `retried_samples_total`/logs to distinguish permanent rejections from transient retries.

```promql
prometheus_remote_storage_highest_timestamp_in_seconds
```

or the destination's `queue_highest_*_timestamp_seconds` gauges to gauge progress lag. **Never hardcode unverified timestamp metrics**—verify exposed metric names and labels per version.

### 6.3. Freshness Lag: What Are We Measuring?

Simple model:

```text
sender newest sample timestamp = Ts
receiver newest queryable sample timestamp = Tr

observable freshness lag ≈ Ts - Tr
```

When querying two APIs asynchronously, record **exact evaluation times** to avoid negative lag artifacts from clock skew or timing races. Timestamp differences also omit Grafana dashboard refresh intervals and query caches.

**Simulated example:** sender holds 10:03:00 while receiver queries reach only 10:01:30 (`lag ≈ 90 s`). Investigate queues, networking, receiver ingest throughput, and read visibility—slow receiver ACKs stall sender queues while local Prometheus continues plotting fresh samples.

### 6.4. Outage Window Boundaries in Acceptance Tests

Structure outage tests cleanly:

| Stage | Scenario | Evidence |
| --- | --- | --- |
| T0 | Healthy baseline | Lag baseline, failed/retried rates, query parity |
| T1 | Controlled receiver slowness / downtime in **lab** | Pending climbs, retries/errors appear |
| T2 | Receiver recovers | Pending drains, newest samples and gap window checked |
| T3 | Post-catch-up baseline check | Zero unexplained loss inside budgeted window |

Never sever production network links for lab exercises. Any destructive outage beyond the WAL horizon must run **only on disposable test clusters**, also verifying local recovery/backfill paths.

## 7. Queryability Acceptance: From One Canary Sample to Real PromQL

Never sign off because "Grafana drew a line." Validate the **read path's Query API** and verify result accuracy.

### 7.1. Locate the Actual Query Endpoints

Standard Prometheus-compatible HTTP read routes include:

```http
GET /api/v1/query
GET /api/v1/query_range
GET /api/v1/labels
GET /api/v1/label/<label_name>/values
GET /api/v1/series
```

These often sit on a **query frontend** or **querier** separate from the write receiver's host/port/path—never append `/api/v1/query` onto a `/api/v1/push` write URL without confirming.

**Step one:** obtain both distinct endpoints from your provider:

```text
write_endpoint = https://write.example.org/api/v1/push
read_endpoint  = https://query.example.org
```

These domains are **illustrative placeholders**. Mimir typically serves queries from a query-frontend/gateway; Thanos routes via Thanos Querier; Prometheus receiver uses its own HTTP Query API.

### 7.2. Test 1 — Scoped Instant Query With a Canary

Suppose a test fixture exports gauge:

```text
remote_receiver_canary{
  test_id="rw012-lab",
  cluster="test-east",
  service="checkout",
  instance="checkout-a:8080"
}
```

Ensure a test exporter genuinely produces this metric rather than assuming it exists by default.

Read-only example:

```bash
curl -fsS -G \
  'https://query.example.org/api/v1/query' \
  --data-urlencode 'query=remote_receiver_canary{test_id="rw012-lab",cluster="test-east"}' \
  | jq '{status: .status, resultType: .data.resultType, result: .data.result}'
```

Real backends require approved TLS, auth, and tenant headers—never put bearer tokens inside URLs or markdown files.

Inspect:

1. `status="success"` with `result=[]` means **no series matched at that evaluation time**—not necessarily a broken receiver.
2. Instant gauge results return `[timestamp, value]` pairs inside vectors rather than bare scalars.
3. Labels (`cluster`, `service`, `instance`, `test_id`) survived intact?
4. Is `replica` preserved or stripped per HA policy?
5. Are sample timestamps reasonable against sender clocks and scrape intervals?

**Note:** instant queries apply lookback/staleness (e.g., picking a 2-minute-old sample), so a returned row **does not prove real-time freshness** without inspecting its timestamp.

### 7.3. Test 2 — Range Query and Sample Coverage

```bash
curl -fsS -G \
  'https://query.example.org/api/v1/query_range' \
  --data-urlencode 'query=remote_receiver_canary{test_id="rw012-lab",cluster="test-east"}' \
  --data-urlencode 'start=2026-12-06T02:00:00Z' \
  --data-urlencode 'end=2026-12-06T03:00:00Z' \
  --data-urlencode 'step=60s' \
  | jq '{status: .status, resultType: .data.resultType, series: (.data.result|length)}'
```

Substitute timestamps matching real test data. Over 1 hour at a 60 s step, `floor(3600/60) + 1 = 61` evaluation points exist ideally, dropping where gaps or staleness appear.

To count **actual raw samples stored inside a window** rather than lookback-sampled step points, use range functions such as:

```promql
count_over_time(
  remote_receiver_canary{test_id="rw012-lab",cluster="test-east"}[10m]
)
```

Empty results when zero samples exist inside the 10-minute window return no vector element (not necessarily `0`).

### 7.4. Test 3 — Counters and Rate Evaluation

Test Counter:

```text
receiver_test_requests_total{
  test_id="rw012-lab",
  cluster="test-east",
  service="checkout",
  instance="checkout-a:8080"
}
```

Compare identical queries at identical evaluation timestamps across sender and backend:

```promql
sum by (cluster, service) (
  rate(receiver_test_requests_total{
    test_id="rw012-lab",
    cluster="test-east"
  }[5m])
)
```

Sources of legitimate mismatch:

- Non-deduplicated HA replicas doubling totals.
- Sender local queries missing `external_labels`.
- Unaligned scrape timestamps or missed scrapes.
- Freshness lag shifting samples across the 5-minute boundary.
- Out-of-order/duplicate acceptance policy differences.

**Always compare identical UTC timestamps, windows, and dedup rules** rather than comparing local at 10:00 against remote at 10:05.

### 7.5. Test 4 — Metadata, Metric Type, and Series Labels

Metadata endpoints check:

```bash
curl -fsS -G 'https://query.example.org/api/v1/series' \
  --data-urlencode 'match[]=receiver_test_requests_total{test_id="rw012-lab"}' \
  | jq '.data'
```

Many backends serve `/series` and `/labels` while omitting `/metadata`—or v1 Remote Write drops metadata completely. **Never equate sample queryability with preserved `TYPE`/`HELP`/`UNIT`.**

Verify metadata, created timestamps, exemplars, and v1/v2 parity separately whenever required rather than assuming `_total` suffixes guarantee metadata integrity.

### 7.6. Test 5 — Classic Histograms and Native Histograms

For classic histograms with uniform buckets:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service, le) (
    rate(http_request_duration_seconds_bucket{
      cluster="test-east",
      service="checkout"
    }[5m])
  )
)
```

Check:

- `_bucket{le=...}`, `_sum`, and `_count` series all ingested cleanly.
- `le` was preserved past write relabeling and receiver validation.
- Buckets sum across instances **before** evaluating p95.
- Non-deduplicated HA replicas can double bucket counts—leaving p95 superficially similar while **corrupting request volume and SLO counts**.

For **native histograms**:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service) (
    rate(http_request_duration_seconds{
      cluster="test-east",
      service="checkout"
    }[5m])
  )
)
```

Test this only when exporter, sender, protocol, receiver, TSDB, and query engine **all support native histograms**—and inspect mixed float/histogram histories, schemas, and query warnings closely.

### 7.7. Test 6 — Staleness, Restarts, Out-of-Order, and Duplicates

Test non-ideal edge cases:

- Targets leaving discovery transition stale instead of looking healthy forever.
- Late WAL replays after sender restarts honor documented out-of-order/duplicate rules.
- Never promise zero loss on restarts without testing backend out-of-order windows.
- Slightly staggered HA replica timestamps deduplicate properly via labels/trackers rather than requiring exact millisecond alignment.
- Counter resets compute cleanly across failovers (`rate()` / `increase()`).

**Gate Q standard:** the receiver serves every **required API, sample type, and PromQL semantic** across fresh and historical ranges with accurate label scoping.

## 8. Query Latency, Consistency, and Partial Responses

### 8.1. Query Latency Spans the Whole Read Path

Long-term queries often traverse:

```text
Grafana → query frontend/querier → ingesters (fresh data)
                               → store gateways/object store (older blocks)
                               → merge/aggregate → JSON response
```

Fast ingestion never guarantees fast historical querying. Benchmark representative tiers:

| Query Class | Range | Focus |
| --- | --- | --- |
| Instant `up` / canary | Near-now | Freshness and baseline latency |
| Service rate | 5m – 1h | Multi-series joins and Counter resets |
| Histogram p95 | 5m – 1h | Classic buckets / native histograms |
| 7-day trend | Moderate step | Multi-block scans and PromQL execution |
| 90d / 180d trend | Resolution-matched step | Store gateways, compaction, downsampling, retention |
| Narrow tenant/cluster | Low series count | Isolation, scoping, and query planner |
| Broad multi-service | High series count (lab-bounded) | Query limits, splitting/caching, warnings |

Hold queries, ranges, and steps fixed while comparing **p50, p95, timeouts, errors, queue times, and completeness**—never inflate steps blindly just to hide outages.

### 8.2. Read-After-Write Is Not Always Immediate Read-Your-Writes

Receivers often ACK batches in ingesters/queues ahead of caches, buffers, replication, or metadata indexers. Check:

1. Delay from HTTP ACK until query visibility?
2. Do read gateways share identical tenant headers/auth scope as writes?
3. Do near-real-time queries pull from ingesters or wait on object-store uploads?
4. Can stale query caches serve outdated responses, and what consistency policies exist?
5. Does visibility delay disrupt recording rules or alerts?

Never assume **linearizable read-after-write consistency** solely because an API speaks Prometheus JSON.

### 8.3. Partial Responses: Availability vs. Completeness

In Thanos Querier, unreachable or slow StoreAPIs may return **partial responses** carrying `warnings` alongside HTTP 200 instead of failing outright:

```text
HTTP 200 + JSON result + warnings
```

returning **subsets from healthy stores only** while silently omitting offline clusters.

For executive SLOs or alerts requiring completeness, a misleading partial sum looks valid while silently undercounting. Enforce policies cleanly:

- Use **fail/abort on incomplete stores** for mandatory SLO/alert workloads where supported.
- Permit partial mode only on exploratory dashboards with visible warning banners.
- Test taking a StoreAPI down in **lab** and inspect status codes, `warnings`, and cluster counts.
- Never equate `status="success"` with completeness without inspecting `warnings`.

Grafana Mimir enforces stricter block-consistency validation with its own failure rules; **never assume Thanos and Mimir handle partial responses identically**.

### 8.4. Query Step and Downsampling Affect Interpretation

Thanos long-term tiers may store raw, 5m, and 1h downsampled blocks, selecting resolutions dynamically. While a 180-day, 1-hour-step chart looks smooth:

- You cannot rule out a **1-minute outage** from a 1h chart.
- Reconstructed quantiles on downsampled aggregates diverge from raw scrapes.
- Comparing raw 15 s local points directly against 1h downsampled blocks is apples-to-oranges.
- Once raw data expires beyond raw retention, historical zoom-ins down to 15 s fail.

**Document exact query resolutions** in acceptance sign-off, not merely metric names and time spans.

### 8.5. Query Cost Extends Beyond Querier CPU

Object-store architectures also incur:

- Object-store API calls and egress bandwidth.
- Index/chunk fetch latencies at store-gateways.
- Query-frontend/querier cache and memory pressure.
- Per-tenant query limits and concurrency queues.
- Compaction/index consistency overhead.

A backend retaining 365 days of buckets whose 30-day queries time out in Grafana **fails historical query acceptance**.

## 9. Retention Acceptance: Duration, Resolution, and Recoverability

"180-day retention" is too vague—specify **what persists, at which resolution, for which tenant, through which query API, and how faults recover**.

### 9.1. Do Not Mix Up Three Retention Tiers

| Tier | Configured On | Meaning |
| --- | --- | --- |
| **Sender local retention** | Prometheus sender | How long raw samples survive inside sender TSDB |
| **Receiver hot / local retention** | Receiver / ingester | How long recent metrics remain queryable from hot nodes |
| **Long-term retention** | Compactor / object store / managed tier | How long blocks persist and stay queryable historically |

Hypothetical example:

```text
Sender local = 15d
Receiver hot = 7d
Object store = 180d
```

Querying 60 days back succeeds if long-term storage works even though sender A pruned day 16; conversely, if block uploads break, 60-day queries fail despite local retention settings. **One config knob never guarantees end-to-end persistence.**

### 9.2. Thanos: Receive Local Retention vs. Bucket Retention

Per Thanos docs:

- Thanos Receive manages local TSDB retention (e.g., `--tsdb.retention`).
- Compactor controls bucket retention per resolution: `--retention.resolution-raw`, `--retention.resolution-5m`, `--retention.resolution-1h`.
- Leaving bucket retention unset can keep object data **indefinitely by default**—watch storage costs and compliance limits.
- Expiration relies on compaction/downsampling health; broken compactors stall block pruning.

Illustrative flags (**not a copy-paste run command**):

```text
thanos compact ...
  --retention.resolution-raw=30d
  --retention.resolution-5m=180d
  --retention.resolution-1h=365d
```

Retaining raw metrics shorter than downsampled tiers fails business needs requiring **15-second raw drill-downs 90 days back**, and expiring raw blocks before downsampling finishes loses high-resolution metrics. Test real lifecycles, not flag strings alone.

### 9.3. Mimir: Compactor Enforces Retention

Per Grafana Mimir docs, object-storage blocks persist **indefinitely until retention is configured**, e.g.:

```yaml
limits:
  compactor_blocks_retention_period: 180d
```

Actual overrides and support vary by release and tenant limits.

**Crucial design caveat:** Mimir docs explicitly note it **does not support Prometheus-style per-series deletion or per-series retention via Delete Series API**. Having 180-day global retention never implies you can surgically delete one sensitive series immediately on demand—plan data privacy, tenant purging, and vendor tooling upfront.

### 9.4. Soft Deletes / Tombstones vs. Physical Deletion

Backends often emit **soft-delete markers** first and wait through a grace period before physically deleting bucket objects (Mimir's compactor splits marking and hard deletion).

Therefore:

- Objects don't vanish instantaneously at the exact retention cutoff second.
- Queriers hide logically expired blocks prior to physical bucket cleanup.
- Misaligned cloud object-store lifecycle rules can prematurely wipe live blocks the compactor still expects.
- Storage snapshots or cross-region bucket replicas may retain copies past API visibility.

Separate **logical expiry**, **query visibility**, **physical object deletion**, and **backup retention** in compliance reports.

### 9.5. Verify Retention Coverage Across Age Checkpoints

Instead of testing only "yesterday," build a test matrix:

| Data Age | Expected? | Required Resolution | Verification |
| --- | --- | --- | --- |
| 5 minutes | Yes | Raw / scrape interval | Instant/range query & freshness check |
| 24 hours | Yes | Raw | Timestamp and rate reconciliation |
| 7 days | Yes | Raw or contracted tier | Queries crossing hot/object boundary |
| 30 days | Per SLO | Raw or 5m | Coverage & gap checks |
| 90 days | Per contract | 5m/1h or raw | Query latency & accuracy |
| 180 days | Per contract | Approved resolution | Proven queryable and exportable |
| Beyond retention | Removed per policy | N/A | Verify queries & physical cleanup |

**Note:** proving 90/180-day retention requires **genuine aged datasets** or pre-aged retention/restore test fixtures—never run a 10-minute lab and claim 180-day proof.

### 9.6. Retention Requires Queryability and Recoverability

Complete retention validation proves:

1. **Durability:** what commits before ACK (WAL/replication/quorum/object upload)? Does losing one node drop un-uploaded chunks?
2. **Integrity:** blocks and indexes remain queryable post-compaction and restore.
3. **Availability:** how do brief object-store blips affect reads/writes?
4. **Accessibility:** can tenants query within latency SLOs?
5. **Enforcement:** in-policy data persists while expired data actually deletes.
6. **Cost:** raw/downsampled tiers, block counts, and query egress match budgets.

**Gate R threshold:** concrete multi-age evidence and healthy compactor/storage telemetry—never one YAML line alone.

## 10. HA Replica Deduplication: What Gets Deduplicated, and Where?

HA Prometheus pairs scrape identical targets. Without deduplication, backends persist **two logical streams** differentiated by `replica`.

### 10.1. Labelsets of Two Replicas

```text
prometheus-a:
http_requests_total{
  cluster="prod-east", replica="a",
  job="checkout", instance="checkout-a:8080"
}

prometheus-b:
http_requests_total{
  cluster="prod-east", replica="b",
  job="checkout", instance="checkout-a:8080"
}
```

Prometheus views them as distinct labelsets due to `replica`, even though they represent **two observations of the identical event stream**.

Do not confuse with:

- `checkout-a:8080` and `checkout-b:8080` serving distinct traffic—those are NOT HA duplicates.
- `prod-east` and `prod-west` serving separate regions—never deduplicate across distinct clusters.
- Two differently scoped exporters hitting the same target—analyze metric semantics before dropping.

### 10.2. Why `sum()` Breaks Without Deduplication

Suppose the service actually handles **100 req/s** scraped identically by A and B:

```promql
sum(
  rate(http_requests_total{
    cluster="prod-east",job="checkout"
  }[5m])
)
```

Without dedup, results double to **~200 req/s**. Never apply a crude `/ 2` hack:

```promql
sum(rate(http_requests_total{job="checkout"}[5m])) / 2
```

When one replica drops offline, raw sums fall to 100/s and dividing by 2 yields **50 req/s** (**undercounting**)—and breaks worse with 3 replicas. Implement proper **layer-appropriate deduplication** rather than dividing by constants.

### 10.3. Two Common Deduplication Strategies

**A. Ingest-Time Deduplication (e.g., Mimir HA Tracker)**

```text
Replica A ──┐
            ├─> Distributor / HA tracker ──> accept leader only ──> storage
Replica B ──┘
```

Pros:

- Saves storage space by discarding duplicate samples on ingest.
- Queries read clean single series once `replica` is stripped.
- Leader election fails over automatically on replica outage.

Trade-offs:

- Misconfigured `cluster`/`replica` labels silently break dedup or misdrop data.
- Failovers can leave brief gaps tuned by scrape intervals and tracker timeouts.
- Write HTTP 2xx no longer means both replicas' data persisted.

**B. Query-Time Deduplication (e.g., Thanos Querier)**

```text
Replica A ──> Store A ──┐
                       ├─> Querier dedup by replica label ──> query result
Replica B ──> Store B ──┘
```

Pros:

- Preserves both replica streams for debugging source discrepancies.
- Queries toggle dedup cleanly at read time.
- Querier stitches samples seamlessly across brief single-replica gaps.

Trade-offs:

- Stores duplicate copies, increasing storage costs.
- Misconfigured replica labels leak duplicate lines or mismerge clusters.
- Must validate dedup algorithms against Counter rates and edge gaps.

**Neither strategy applies universally everywhere.** Know definitively whether dedup runs at ingest or before PromQL evaluation.

### 10.4. Configuring Labels for Mimir HA Tracker

Grafana Mimir defaults to:

```text
cluster      = HA Prometheus group identifier
__replica__  = individual replica within group
```

Sender A:

```yaml
global:
  external_labels:
    cluster: prom-prod-east
    __replica__: replica-a
```

Sender B:

```yaml
global:
  external_labels:
    cluster: prom-prod-east
    __replica__: replica-b
```

**Never assume `replica` works by default in Mimir** unless overridden explicitly—default config looks for `__replica__`. Always inspect both sender config and ingested labels/dedup telemetry.

### 10.5. Configuring Labels for Thanos Query-Time Dedup

Thanos Querier accepts replica indicators such as `--query.replica-label=replica`; omitting matching labels silently neutralizes `dedup=true`.

Where supported, Thanos Querier allows toggling:

```text
dedup=true
dedup=false
```

to compare raw vs. deduplicated output. Ensure:

- Replicas differ **only on the replica label**, keeping all workload labels identical.
- Never add `cluster` or `tenant` to replica labels if they distinguish real partitions.
- Do not confuse receiver hashring replication with HA scraper deduplication.
- Dashboards and Query APIs actually hit the configured Thanos Querier.

### 10.6. Deduplication Fails if Boundary Labels Are Stripped

Given:

```text
Cluster A: instance="10.0.0.1:8080", job="app"
Cluster B: instance="10.0.0.1:8080", job="app"
```

Stripping `cluster` reduces both to identical `job`/`instance` pairs, causing **false deduplication** and silently wiping valid traffic. Strip or deduplicate **only proven redundant replica dimensions** while retaining cluster, tenant, environment, job, and instance identifiers.

## 11. Controlled Deduplication Testing

Validate dedup with an **independently known baseline** across steady dual-replica, single-replica failover, and recovery states—never trust a single chart line drawn by `sum(...)`.

### 11.1. Verify Sender Identity First

Verify each Prometheus server:

```text
Sender A:
  cluster = prod-east
  replica = a
  targets = checkout-a, checkout-b

Sender B:
  cluster = prod-east
  replica = b
  targets = checkout-a, checkout-b
```

Both must scrape identical targets; if one replica scrapes unique workloads, **never deduplicate that subset**. Match Mimir (`cluster`, `__replica__`) or Thanos (`replica`) labels precisely.

### 11.2. Use a Clear Unit Business Canary Counter

Suppose a test fixture exposes:

```text
receiver_test_requests_total{service="checkout",cluster="test-east"}
```

incrementing **100 req/s** while both A and B scrape the **same exporter**:

```promql
sum(
  rate(receiver_test_requests_total{
    service="checkout",cluster="test-east"
  }[5m])
)
```

Without dedup, steady state yields ~200/s; with working dedup, ~100/s. Treat numbers as illustrative and compare against a real single-source baseline accounting for scrape jitter and window boundaries.

### 11.3. Testing on Thanos Querier

Where `dedup` query params are supported:

```bash
# Query Thanos-compatible endpoint in lab.
curl -fsS -G 'https://query.example.org/api/v1/query' \
  --data-urlencode 'query=receiver_test_requests_total{cluster="test-east"}' \
  --data-urlencode 'dedup=false' \
  | jq '.data.result | map(.metric)'
```

Versus:

```bash
curl -fsS -G 'https://query.example.org/api/v1/query' \
  --data-urlencode 'query=receiver_test_requests_total{cluster="test-east"}' \
  --data-urlencode 'dedup=true' \
  | jq '.data.result | map(.metric)'
```

Under `dedup=false`, distinct replica series appear; under `dedup=true` with aligned labels, one merged logical series returns.

**Never treat `dedup=false` as a universal Prometheus API flag**—Mimir does not behave identically, and ingest-time dedup drops non-leader copies before storage.

### 11.4. Testing Mimir HA Tracker

Checklist:

1. Two senders push shared cluster identity with distinct replica identities.
2. HA tracker **enabled for the test tenant** backed by valid KV coordination.
3. Verify both replica labels arrive on outbound batches.
4. Queries return **leader** metrics only without doubling.
5. Metrics/logs confirm intentional non-leader sample drops.
6. Stopping the leader in a controlled test triggers clean election of the peer replica.

Mimir returning HTTP `202` to the non-leader reflects **intentional dedup dropping**—counting 2xx status codes alone misreads those drops as persisted writes.

### 11.5. HA State Matrix to Test

| Scenario | Sender A | Sender B | Expected Result |
| --- | --- | --- | --- |
| Both healthy | Pushing | Pushing | Single logical stream; zero double-counting |
| Replica A stops | Stopped | Pushing | Queries continue via B within budgeted failover gap |
| A recovers | Pushing | Pushing | Zero double-counting upon rejoin |
| Flaky network on A | Unstable | Pushing | Leader flapping doesn't violate QPS SLOs |
| Clock skew on B | Pushing | Skewed timestamps | Gaps/timestamps/resets stay within policy |
| Two clusters sharing `instance` | Cluster X | Cluster Y | **Never deduplicate** separate clusters |
| Missing replica label | Pushing | Pushing | Flag config error—never auto-PASS |

Execute fault injections **solely in controlled labs**—never stop production Prometheus servers for training drills.

### 11.6. Quantifying Failover Impact

Given:

```text
Scrape interval = 15s
HA failover threshold = 30s (illustrative config)
Traffic baseline = 100 requests/s
```

Mimir docs note a leader drop under defaults may miss roughly one scrape during failover—never promise zero gaps. Evaluate `rate()` over adequate windows (e.g., 1–5m for 15 s scrapes) rather than judging loss from a 15-second post-failover window.

### 11.7. Deduplication Covers More Than QPS

Verify across:

- **Counters:** `rate()` / `increase()` never double.
- **Gauges:** single logical curve without duplicate lines.
- **Classic histograms:** `_bucket` counts never double ahead of ratio/SLO math.
- **Native histograms:** handled accurately end to end where supported.
- **Recording/alerting rules:** no duplicate rule series collisions or duplicate notifications.
- **Metadata:** `/series` matches expected HA storage vs. query-time retention.

**Never judge dedup solely by unchanged p95 latency**—doubling every histogram bucket leaves percentiles similar while doubling request totals and storage costs!

## 12. Edge Cases That Can Skew Evaluation

### 12.1. Ingest Storage Replication ≠ HA Scrape Deduplication

Storing 3 copies of blocks for durability is **storage replication**. Two HA Prometheus scrapers create two **distinct metric observation streams**—replication factor 3 never merges those two scraper identities automatically.

### 12.2. Different Targets Sharing Job/Instance Names

Never enable `replica` deduplication when sender A scrapes frontend pods and sender B scrapes worker pods that happen to collide on names—dedup would drop legitimate data. Audit target sets first.

### 12.3. Renaming External Labels Breaks Series Continuity

Changing `cluster="prod1"` to `cluster="production"` splits historical continuity into **two series identities**. Similarly, renaming `replica` to `__replica__` without syncing dedup policies revives double-counting or drops writes. Migrate identifying labels under formal change plans.

### 12.4. Out-of-Order and Duplicate Timestamps

Retries can resend timestamps. Some backends behave idempotently on identical values while rejecting conflicting values or out-of-order writes. Never promise "exactly once" without testing retries, configured out-of-order windows, conflicting replica timestamps, and post-compaction chunks on a **lab fixture**.

### 12.5. Write Relabeling Stripping HA Labels

If a sender configures:

```yaml
write_relabel_configs:
  - action: labeldrop
    regex: replica
```

the backend loses HA distinction or suffers series collisions/out-of-order rejections. **Never drop replica labels before verifying which layer owns deduplication** (remembering Mimir typically uses `__replica__`).

### 12.6. Remote Read Is Not Always Implemented

Many remote-write backends focus on Prometheus HTTP Query API (`/api/v1/query(_range)`) rather than Remote Read (`/api/v1/read`). Test whichever read API your users and dashboards actually call.

### 12.7. Same Metric Name With Divergent Semantics

If one exporter measures inbound `http_requests_total` while another counts post-retry attempts under the same name, `sum(...)` miscounts due to **broken metric contracts**, not technical deduplication bugs. Audit `HELP`/`TYPE`/`UNIT` contracts explicitly.

## 13. Security and Tenant Isolation Are Prerequisites

Multi-tenant backends centralize data from multiple teams; routing bugs leak cross-tenant metrics. **Metric labels never substitute for backend access control.**

### 13.1. Separate Authentication Across Write and Read Paths

```text
Sender ──TLS / auth / tenant header──> write gateway
Client ──TLS / auth / tenant header──> query gateway
                                     │
                                     └─ backend permissions & quotas
```

Verify:

- Valid TLS certs and secret management (zero embedded secrets in Markdown/PromQL).
- Least-privilege write credentials for ingestion endpoints.
- Tenant-scoped, audited read credentials.
- Proxies prevent clients from spoofing tenant headers across boundaries.
- Grafana URLs/logs/dashboards redact credentials and PII.
- Compactor/delete/retention admin APIs stay locked down separately from read endpoints.

### 13.2. Never Treat Metric Labels as Tenant Auth

A series:

```text
http_requests_total{tenant="team-a",service="checkout"}
```

carrying `tenant="team-a"` only proves **this label exists on the data**—not that the sender is authorized to write for `team-a` or that callers are blocked from `team-b`. When backends isolate tenants, tenancy is enforced via auth/headers independently of metric labels.

P0 security testing must verify tenant B **cannot query** tenant A's canary via the query API, and sender B cannot forge writes into A's namespace beyond granted permissions. Perform authorization checks strictly within permitted environments rather than probing live production controls.

### 13.3. Per-Tenant Retention and Data Residency

Retention contracts (180 days for prod vs. 7 days for staging) must be tracked end to end:

```text
tenant → retention policy → storage region → key management
       → backup lifetime → deletion workflow
```

Never claim retention compliance merely because primary objects deleted if snapshots, replicas, or exports survive out of policy.

### 13.4. Cardinality Quotas and Ingestion Abuse Guards

High-cardinality labels (`user_id`, raw URLs) exhaust ingester RAM, indexes, WALs, compaction time, and cross-tenant stability. Validate series limits, samples/s caps, label length bounds, and query concurrency per tenant—never strip unique distinguishing labels blindly to suppress cardinality.

## 14. Required Telemetry for Ongoing Operations

Monitor **writes, reads, storage/compaction, and HA dedup**—never just receiver pod CPU.

### 14.1. Sender Remote Write Metrics

Verify exact metric/label names on `/metrics`:

| Metric | Indicates | Abnormal Condition |
| --- | --- | --- |
| `prometheus_remote_storage_samples_pending` | Queued unsent float samples | Sustained growth signals backlog |
| `prometheus_remote_storage_samples_failed_total` | Non-recoverable send failures | Check HTTP errors, network, auth, receiver |
| `prometheus_remote_storage_samples_retried_total` | Samples retried on transient faults | Unstable receiver or network |
| `prometheus_remote_storage_samples_dropped_total` | Dropped samples on sender | Inspect `reason` for policy vs. loss |
| `prometheus_remote_storage_shards` | Active shard count | Concurrency hitting ceiling or too low |
| `prometheus_remote_storage_shards_desired` | Autoscaler desired shards | Desired stays above max |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Highest sent timestamp | Lag relative to WAL |
| `prometheus_remote_storage_highest_timestamp_in_seconds` | Latest enqueued WAL timestamp | Compare with highest sent |

Sample lag query:

```promql
prometheus_remote_storage_highest_timestamp_in_seconds
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Only subtract series sharing matching queue/destination labels across identical labelsets; verify exact metric names on your Prometheus version.

**Crucial note:** `highest_sent_timestamp` measures sender progress, **not backend durability or query visibility**—keep running read-path canary checks.

### 14.2. Receiver Ingestion Telemetry

Track per product:

- Requests per tenant/source by HTTP 2xx/4xx/429/5xx.
- Samples, native histograms, and exemplars **accepted / received / rejected / deduplicated**.
- Active series and sample ingestion rates.
- WAL/replication/quorum commit latencies where applicable.
- CPU/RAM, OOM/GC, payload sizes, and quota rejections.
- Series conflicts and out-of-order/duplicate timestamp rejects.
- Delay from receiver ACK to query visibility.

**Never paste Mimir metric names onto Thanos Receive dashboards**—verify exact `cortex_*`, `thanos_*`, or vendor metric families per release.

### 14.3. Query Frontend and StoreAPI Telemetry

- Query rates, p50/p95/p99 latencies, errors, and timeouts.
- Queue depth and per-tenant concurrency.
- Cache hits/misses, index/chunk reads, and object-store latencies.
- Partial response `warnings` or missing-block errors.
- Read-path freshness lag vs. ingestion.
- Result completeness, series counts, and bytes returned.

Always alert on partial-response warnings so HTTP 200 masks never hide missing StoreAPIs.

### 14.4. Retention and Compaction Telemetry

- Compactor active status, run duration, errors, and retries.
- Block upload age, backlog, and bucket discovery lag.
- Last successful compaction/retention sweep.
- Block counts and bytes by age, tenant, and resolution.
- Object-store auth/permission errors and pending deletes.
- Compactor scratch disk space for rewriting blocks.

If a compactor stalls silently for a week under a 180-day limit, expired data lingers; conversely, misconfigured bucket rules delete active history prematurely.

### 14.5. HA Deduplication Telemetry

- Active leader identity and time since last leader sample.
- HA clusters/replicas tracked per tenant.
- Intentional non-leader sample drops.
- HA tracker KV store health and leader elections.
- Query-time dedup toggle and pre/post-dedup series counts.
- Failover duration, missed scrapes, QPS jumps, and reset artifacts.

Distinguish **intentional leader-election drops** from **rate-limit or validation drops** in alerts.

## 15. Diagnostic Runbook for Receiving-System Anomalies

```mermaid
flowchart TD
    A["Grafana missing / slow / double-counted metrics"] --> B{"Local sender holds valid samples?"}
    B -->|No| C["Inspect scrape, discovery,<br/>metric relabeling, and exporter"]
    B -->|Yes| D{"Remote-write queue lagging / erroring?"}
    D -->|Yes| E["Inspect WAL lag, pending,<br/>auth/429/5xx, shards/backoff"]
    D -->|No| F{"Receiver accepted under right tenant?"}
    F -->|No| G["Check write relabeling, headers,<br/>rate limits, invalid samples"]
    F -->|Yes| H{"Querying right read endpoint?"}
    H -->|No| I["Inspect frontend/querier,<br/>tenant, TLS, datasource"]
    H -->|Yes| J{"Samples query at right time/labels?"}
    J -->|No| K["Compare native/classic types,<br/>staleness, OOO, block visibility"]
    J -->|Yes| L{"Double-counted or missing history?"}
    L -->|Double-counted| M["Inspect HA labels and<br/>ingest/query deduplication"]
    L -->|Missing history| N["Inspect retention, compaction,<br/>StoreAPI/object store/partial responses"]
```

### 15.1. Case A — Local Has Data, Remote Is Empty

Check in sequence:

1. Target `up` and raw sample presence locally on sender.
2. Correct `remote_write` URL, credentials, and tenant headers.
3. `write_relabel_configs` keeping the metric and needed labels.
4. Queue pending, failed/dropped/retried counters, and highest sent timestamp.
5. Receiver logs for 4xx validation, 429 limits, 5xx errors, or auth/tenant rejections.
6. Read API endpoint, tenant scope, and UTC time range.
7. Indexing delay or object-store visibility lag.

Never raise retention settings before confirming samples ever reached the receiver.

### 15.2. Case B — Remote Data Lags by 10 Minutes

Isolate four stages:

- **Sender lag:** rising pending queues, highest sent trailing local WAL.
- **Receiver ingest lag:** sender gets ACKs yet receiver hasn't committed/indexed data.
- **Read lag:** data ingested yet caches/query frontends/StoreAPIs lag behind.
- **Grafana lag:** dashboard refresh cadence, step sizing, or frontend caching.

Timestamp a canary across all layers before touching sender shard counts.

### 15.3. Case C — QPS Doubled After Enabling HA

Verify:

1. Do both Prometheus nodes scrape the **exact same targets**?
2. Are `cluster` and `replica`/`__replica__` labels present and shipped cleanly?
3. Does the backend deduplicate at **ingest** or **query time**?
4. Is the Mimir HA tracker enabled on the right tenant?
5. Is Thanos Querier configured with matching replica labels and `dedup=true`?
6. Is a dashboard accidentally summing both streams via `sum without(replica)`?

Never "fix" production dashboards permanently by dividing by 2.

### 15.4. Case D — 90-Day Historical Data Is Empty

Inspect:

- Does long-term retention actually span 90 days (not 30)?
- Did 15s raw data expire while 5m/1h downsampled blocks remain?
- Did the compactor upload, compact, and preserve blocks cleanly?
- Do query-frontend/StoreAPI gateways scan object storage cleanly without warnings?
- Does a tenant override enforce shorter retention?
- Did cloud bucket lifecycle rules delete objects ahead of the compactor?
- Were metrics actually shipped via `remote_write` 90 days ago?

An empty query alone cannot separate "expired per policy," "never ingested," and "querier lost block visibility."

### 15.5. Case E — Replica Failover Creates Gaps

Inspect leader election timeouts, scrape intervals, clock skew, `rate` window spans, dedup tracker logs, queue backlogs, and restarts. Account for transition gaps cleanly against SLOs over full timeline spans rather than one `rate()` evaluation point.

### 15.6. Case F — HTTP 2xx Returned Yet Samples Missing

Check:

- Intentional non-leader HA deduplication drops (`202` in Mimir).
- Backend partial ingestion limits (per headers/logs).
- Receiver ACK ahead of query visibility.
- Validation rejections routed silently or misrouted tenant writes.
- Sender `write_relabel_configs` filtering.

Reconcile **sent/accepted/rejected/deduplicated telemetry against canary queries**—never rely on HTTP 2xx alone.

### 15.7. Case G — Query API Correct, Dashboard Wrong

Verify Grafana datasource URL/tenant, interpolated dashboard variables, `sum by(...)` grouping labels, `$__rate_interval`, step sizing, partial warnings, and historical downsampling assumptions before blaming Remote Write.

## 16. Controlled Non-Disruptive Verification Lab

**Goal:** using an authorized test tenant and pre-configured Prometheus Remote Write senders, verify Q/R/D strictly via read queries, sender metrics, and lab-only controlled failover—**without crafting raw Protobuf payloads, wiping data, or disrupting production**.

### 16.1. Prerequisites

Reference placeholder layout:

```text
Sender A: prometheus-a (HA replica a)
Sender B: prometheus-b (HA replica b)
Receiver: provider-supported Remote Write backend
Read API: https://query.example.org
Test tenant: rw012-lab
Test cluster: test-east
Service: checkout
Test fixture: remote_receiver_canary and receiver_test_requests_total
```

Real-world execution requires:

1. An authorized **test tenant** for read/write.
2. Verified write and query URLs for the **same cluster**.
3. Live canary metrics exported by a test fixture.
4. Both HA senders scraping the shared fixture if testing deduplication.
5. Approved **tenant auth/headers**.
6. Retention SLAs and pre-aged datasets if verifying 30/90/180-day bounds.
7. Read telemetry access across receiver, compactor, and query paths.
8. Zero production credentials embedded in documentation.

When live senders/fixtures are unavailable, complete the **read-only analysis and calculations**, marking unexecuted checks **NOT TESTED** rather than faking PASS.

### 16.2. Step 1 — Record Baseline, Policies, and Identity

| Item | Values to Record |
| --- | --- |
| Sender versions | Prometheus A/B versions |
| Backend product / version | Thanos, Mimir, or other |
| Remote Write version | v1/v2 and enabled flags |
| Query API | Host/path, tenant, auth method |
| External labels | Cluster, replica, environment, tenant |
| Dedup policy | Ingest-time / Query-time / None, label names |
| Retention | Sender local, receiver hot, long-term |
| Expected data | Float Counters/Gauges, histograms, exemplars |
| Read targets | Freshness, p95 latency, availability |
| Risk guardrails | Isolated test tenant, disposable data, rollback plan |

**Never pull assumed defaults from old blog posts**—actual deployed config drives result interpretation.

### 16.3. Step 2 — Confirm Samples Locally on Both Senders

On Prometheus A and B:

```promql
remote_receiver_canary{test_id="rw012-lab"}
```

and:

```promql
rate(receiver_test_requests_total{test_id="rw012-lab"}[5m])
```

If A sees the series while B misses it, dual-scraper HA dedup prerequisites fail; if neither sees it, debug the exporter, discovery, or scrape config before evaluating the receiver. Record **exact labelsets and sample timestamps**.

### 16.4. Step 3 — Check Sender Queues Before Querying Remote

Check on each sender:

```promql
prometheus_remote_storage_samples_pending
```

```promql
rate(prometheus_remote_storage_samples_retried_total[5m])
```

```promql
rate(prometheus_remote_storage_samples_failed_total[5m])
```

Filter by target destination if multiple `remote_write` endpoints exist so unrelated queues never mix. Remember **`pending=0` never proves long-term persistence**.

### 16.5. Step 4 — Query the Receiver Read API

Example:

```bash
curl -fsS -G 'https://query.example.org/api/v1/query' \
  --data-urlencode 'query=remote_receiver_canary{test_id="rw012-lab",cluster="test-east"}' \
  | jq '{status: .status, resultType: .data.resultType, result: .data.result, warnings: .warnings}'
```

Attach approved auth/TLS/tenant headers on live multi-tenant clusters.

Gate Q1 criteria:

- Successful HTTP response and expected JSON result type.
- Canary sample carries exact expected labels.
- Zero leakage from other tenants or clusters.
- Timestamp freshness meets SLO.
- Any `warnings` inspected before marking PASS.

### 16.6. Step 5 — Compare Local vs. Remote at Identical Timestamps

Pick a UTC timestamp present on both ends:

```bash
curl -fsS -G 'https://query.example.org/api/v1/query' \
  --data-urlencode 'query=receiver_test_requests_total{test_id="rw012-lab",cluster="test-east"}' \
  --data-urlencode 'time=2026-12-06T02:30:00Z'
```

Compare local A, local B, and remote queries at that identical UTC instant (accounting for `external_labels` omitted locally). Allow small tolerances for staggered replica scrapes while verifying underlying sample alignment.

### 16.7. Step 6 — Range Queries and Data Windows

```bash
curl -fsS -G 'https://query.example.org/api/v1/query_range' \
  --data-urlencode 'query=remote_receiver_canary{test_id="rw012-lab",cluster="test-east"}' \
  --data-urlencode 'start=2026-12-06T02:00:00Z' \
  --data-urlencode 'end=2026-12-06T03:00:00Z' \
  --data-urlencode 'step=1m' \
  | jq '{status: .status, result: .data.result, warnings: .warnings}'
```

Range queries evaluate at step instants rather than counting every raw scrape sample—pair with `count_over_time(...)` to check coverage, gaps, labels, staleness, and query latency.

### 16.8. Step 7 — Validate HA Deduplication

For Mimir:

- Confirm HA tracker enabled for the test tenant with exact HA labels.
- Inspect leader status, non-leader drop counts, and query QPS.
- Benchmark service-level QPS against the **fixture baseline**, not 2xx request counts.

For Thanos:

- Query via Thanos Querier configured with the right replica label.
- Compare `dedup=false` vs. `dedup=true` at identical timestamps where supported.
- Confirm critical dashboard queries use deduplication cleanly.

**Target:** zero double-counting when both replicas live, and zero false deduplication across independent clusters.

### 16.9. Step 8 — Controlled Failover Test (Lab Only)

Where environment and owners authorize:

1. Record a 10–15 minute dual-replica healthy baseline.
2. Stop or isolate **test sender A only** per approved plan.
3. Monitor query QPS/rates, leader failover, and gap timestamps.
4. Restart A and confirm zero double-counting upon rejoin.
5. Repeat symmetrically for B if schedule permits.

Without permission to pause senders, rely strictly on **real historical failover logs/metrics** or mark **NOT TESTED**—never interrupt production scrapers as a drill.

### 16.10. Step 9 — Validate Retention Across Age Tiers

Test age tiers:

```text
recent: 5m, 1h
short:  1d, 7d
long:   30d, 90d, 180d (per retention/SLO)
```

Verify per tier:

- Real aged data exists for that timestamp.
- Canary/business queries return scoped series accurately.
- Exact resolution (raw vs. downsampled) documented.
- Read path exercises querier, store-gateway, and object storage properly.
- Latencies and partial warnings stay within limits.

On a brand-new test tenant created today, **never mark 180-day retention PASS** from empty queries—test pre-aged environments or mark NOT TESTED.

### 16.11. Step 10 — Fault-Tolerant Read Checks (Lab Only)

Verify against product runbooks on isolated environments or historical incidents:

- Unresponsive query worker/StoreAPI: fail cleanly or partial 200?
- Brief object-storage outage: hot vs. cold impact?
- Delayed compactor: retention/downsampling impact?
- Sender backlog: lag vs. catch-up time?
- Ingester/receiver restart: do ACKed samples stay queryable?

Never kill pods unconditionally on user-facing clusters.

### 16.12. Step 11 — Security and Tenant Isolation Checks

Within granted test roles:

- Queries against test tenant never return data from peer tenants.
- Read-only roles cannot mutate retention or ingestion settings.
- TLS/auth enforced on both write and read endpoints.
- Arbitrary sender labels cannot impersonate or pivot tenants.
- Logs redact tokens/sensitive labels, and residency rules match policy.

**Any Security FAIL automatically blocks production sign-off** regardless of query speed.

### 16.13. Step 12 — Acceptance Evidence Report

Record findings clearly:

```text
Test ID: RW012
Backend/version: ...
Tenant / cluster / query endpoint: ...
Remote write protocol: ...
HA labels and dedup strategy: ...
Retention policies (hot/raw/5m/1h): ...

Q: PASS / FAIL / NOT TESTED
  - query cases and timestamps
  - freshness and latency
  - warnings, labels, native histogram support

R: PASS / FAIL / NOT TESTED
  - tested ages and resolutions
  - compactor / bucket evidence
  - recovery and deletion scope

D: PASS / FAIL / NOT TESTED / N/A
  - replica label identity
  - leader/dedup on/off tests
  - failover gap and double-count check

Blockers and deviations: ...
Owner/reviewer/sign-off: ...
```

This is a **report template**, not live cluster telemetry—never mark PASS without attached proof.

## 17. Scoring Rubric and Receiver Selection Decision

When comparing two candidate backends under equal workloads, a weighted rubric helps structure evaluation:

| Criterion | Illustrative Weight | Score 0 | Score 3 | Score 5 |
| --- | ---: | --- | --- | --- |
| Q1 — PromQL correctness | 20% | Cannot query | Core metrics valid; edge cases weak | Histograms, labels, gaps all accurate |
| Q2 — Read latency & availability | 10% | Frequent timeouts | Meets normal load | Meets SLOs during peaks & node faults |
| R1 — Retention & resolution | 20% | Unreliable retention | Configured, unverified historically | All contracted ages & tiers verified |
| R2 — Durability / recovery | 10% | Data lost on simple fault | Manual recovery works | Meets RPO/RTO automatically/tested |
| D1 — HA correctness | 20% | Double-counts or false dedup | Steady pair works; failover untested | Failover, rejoin, cluster isolation all pass |
| Security / tenant isolation | 10% | Data leak / weak auth | Auth/TLS active; scopes partly tested | Full tenant isolation verified |
| Operations / cost visibility | 10% | Missing telemetry | Dashboards exist; no SLOs | Monitoring, runbooks, cost tracked |

**Illustrative formula:**

```text
Weighted score = sum(weight_i × score_i / 5)
```

For Q1=5, Q2=4, R1=5, R2=3, D1=5, Security=5, Operations=4:

```text
20%×5/5 + 10%×4/5 + 20%×5/5 +
10%×3/5 + 20%×5/5 + 10%×5/5 + 10%×4/5
= 0.92 = 92%
```

Weights and scores are **illustrative**. **Mandatory P0 gates override weighted averages**: a 92% backend failing tenant isolation or HA deduplication **must still fail acceptance**.

### 17.1. PASS / FAIL / N/A Definitions

- **PASS:** tested with captured timestamps, selectors, API outputs, and telemetry meeting SLO.
- **FAIL:** tested and proven to violate mandatory criteria.
- **NOT TESTED:** lacking datasets, environment access, or permissions to verify.
- **N/A:** intentionally out of scope per approved architecture (e.g., single non-HA sender).

Never abuse N/A to skip difficult checks like 365-day retention.

### 17.2. Sample KPI Targets vs. Real Commitments

Illustrative table:

| KPI | Example Target | Measurement Method |
| --- | --- | --- |
| Freshness p95 | Under 2 minutes | Source canary timestamp vs. receiver query |
| Recent query p95 | Under 3 seconds | Instant/range queries over matching workload |
| 30-day query p95 | Under 15 seconds | Long-range query suite at fixed step |
| Retention | At least 180 days | Real aged dataset queries & storage telemetry |
| HA double-count deviation | Under 2% vs. baseline | Steady fixture Counter rate checks |
| HA failover gap | Under 60 seconds | Controlled lab replica stop/rejoin |

Every figure here is a **learning example**, not default promises for Thanos, Mimir, or Prometheus. Define real commitments per workload, scrape interval, cardinality, and budget.

## 18. Practice Exercises With Answers

### Exercise 1 — Is HTTP 2xx Sufficient to Approve a Receiver?

The sender sees HTTP 200/204 on Remote Write. Ops signs off on the receiver as "production ready."

**Answer:** **No.** HTTP 2xx validates only one link in the write path without proving PromQL querying, retention durability, or HA deduplication. Verify Gates Q, R, and D with concrete read-API, compactor/storage, and HA test evidence.

### Exercise 2 — Ingest Endpoint Rejects PromQL Queries

A backend returns 2xx at `https://write.example.org/api/v1/push`, while `GET /api/v1/query` on that host returns 404. Is the backend broken?

**Answer:** Not necessarily. Write receivers and query frontends/queriers often run as **separate services and hosts**. Look up the official read endpoint and auth headers; fail Gate Q only if no working read path exists or the documented query endpoint errors out.

### Exercise 3 — Gap Between Sent and Queryable Samples

Sender shows timestamp `10:03:00` while newest receiver query reaches `10:01:30`.

**Answer:** Observable freshness lag is roughly `90 seconds`. Inspect sender queues, receiver ingest visibility, query caches, and measurement alignment. A single 90-second reading does not prove a `< 2 min` p95 SLO across production load.

### Exercise 4 — Estimating Range Query Output Size

A 2-hour range query at a 30-second step matches 20 steady series.

**Answer:**

```text
K = floor((2×3600)/30)+1 = 241
Returned points ≈ 20×241 = 4,820
```

This approximates output size, not internal scanned samples or stored series count.

### Exercise 5 — Local Has Data While Remote Is Empty

Local Prometheus A shows `up{job="node"}` while remote returns empty. `write_relabel_configs` keeps only `job="checkout"`.

**Answer:** `node` metrics **were never sent to the receiver**, matching sender policy rather than retention failure or broken querying. Adjust collection goals or `write_relabel_configs` through change control if `node` belongs remotely.

### Exercise 6 — Does the WAL Guarantee Zero Loss for a 2-Hour Outage?

A team claims: "Remote write reads the WAL, so a 2-hour network outage is guaranteed lossless."

**Answer:** **No hard guarantee.** Tuning docs highlight sample-loss risk past typical WAL replay limits (around two hours), yet actual duration depends on compaction, WAL config, ingest volume, and Prometheus release. Test explicitly and add backups/backfill plans where strict RPO applies.

### Exercise 7 — Identical Metric, Two Replicas, Doubled QPS

An exporter serves 100 req/s scraped by both Prometheus A and B. Remote query `sum(rate(http_requests_total[5m]))` yields ~200 req/s.

**Answer:** The backend stores both HA streams without query/ingest deduplication. Inspect `cluster`/`replica` labels and Mimir HA tracker or Thanos Querier dedup settings—never divide totals by 2 permanently, as one dead replica cuts reported QPS in half.

### Exercise 8 — Why Does Mimir Return HTTP 202 to Non-Leaders?

Mimir HA tracker is enabled; non-leader sender B receives HTTP 202 on Remote Write.

**Answer:** Per Mimir docs, `202` marks an **intentional deduplication drop** for the non-elected replica, not an error. Inspect HA tracker telemetry, leader failovers, and leader queries rather than counting every 2xx request as stored bytes.

### Exercise 9 — Missing Replica Label

Two Prometheus nodes push `cluster="test-east"`, with `__replica__` present on A but missing on B while Mimir HA tracker runs.

**Answer:** Deduplication fails; Mimir docs note series lacking complete cluster/replica pairs can ingest **without deduplication**. Fix `external_labels` and inspect live series labels rather than trusting `enabled=true` in config.

### Exercise 10 — Thanos Querier Shows Two Lines Under `dedup=false`

Two identical series differing solely on `replica` appear with `dedup=false` and collapse into one logical stream under `dedup=true`.

**Answer:** Expected **query-time deduplication** behavior when Querier configures matching replica labels cleanly. Continue verifying failovers, Counter rates, and cross-cluster isolation before signing off on Gate D.

### Exercise 11 — Dropping `cluster` to Shrink Cardinality?

Clusters `prod-east` and `prod-west` share hostnames, ports, and metric names. Someone proposes dropping `cluster` to trigger dedup.

**Answer:** **Never.** Those represent **two distinct real-world workloads**, not HA clones. Stripping `cluster` triggers collisions and false deduplication, corrupting data. Always keep tenant and cluster identity; deduplicate only verified redundant `replica` dimensions.

### Exercise 12 — Does 3× Storage Replication Eliminate HA Scraper Duplicates?

The backend keeps 3 physical block copies for durability while two HA senders scrape the same targets.

**Answer:** **Not automatically.** Storage replication guards against disk/node failure; HA scraper deduplication resolves logical streams from two writers. Verify both layers independently.

### Exercise 13 — Thanos Retention: Raw 30d, 1h 365d

A team wants 1-minute resolution zoom-ins for an incident 90 days ago.

**Answer:** With 15 s raw retained only 30 days, day-90 data retains only 5m/1h downsampled resolution—1-minute raw precision is gone. Adjust retention tiers upfront if raw deep-history zoom is a P0 requirement, budgeting extra bucket costs.

### Exercise 14 — Mimir Has Retention Without Per-Series Delete

Mimir stores 180 days globally; a team must delete one leaked series carrying customer emails immediately.

**Answer:** Per Mimir docs, Prometheus's Delete Series API and per-series retention aren't supported that way. Strip leaked PII labels at the source, audit tenants/buckets/backups, and follow supported vendor deletion tools rather than probing guessed endpoints.

### Exercise 15 — 180-Day Config Yet Day-90 Queries Return Empty

The compactor has been failing, store-gateways miss blocks, and `remote_write` started only last week.

**Answer:** Setting `retention: 180d` doesn't materialize data. Check whether 90-day history was ever ingested, whether blocks uploaded/compacted, bucket visibility, and tenant config—if `remote_write` began last week, empty day-90 queries are expected.

### Exercise 16 — Thanos HTTP 200 With Warnings

Thanos Querier returns HTTP 200 and partial arrays alongside a warning about an unreachable StoreAPI.

**Answer:** That is a **partial response**. For SLO calculations or cluster totals, missing stores quietly produce invalid answers under HTTP 200. Enable strict abort/fail policies on critical queries and surface warnings prominently on exploratory charts.

### Exercise 17 — Unchanged p95 Proves Deduplication Works?

Enabling two replicas doubles total request count while p95 latency barely shifts.

**Answer:** **False.** Doubling every bucket in an identical distribution preserves quantile shape while doubling total counts, errors, and storage costs. Always audit QPS, counts, and HA labels—not p95 alone.

### Exercise 18 — Query Frontend Serving Stale Cache

Receiver ACKed a canary sample, ingester debug sees it, yet query-frontend queries lag behind.

**Answer:** Identify **read visibility delay** across caching, consistency settings, and frontend routing rather than blaming `remote_write` queues. Measure freshness end to end across the real user endpoint against SLO targets.

### Exercise 19 — Weighted Acceptance Calculation

Weights: Q1=20%, Q2=10%, R1=20%, R2=10%, D1=20%, Security=10%, Ops=10%. Scores: 5, 4, 5, 3, 5, 5, 4 out of 5.

**Answer:**

```text
0.20×5/5 + 0.10×4/5 + 0.20×5/5 +
0.10×3/5 + 0.20×5/5 + 0.10×5/5 + 0.10×4/5
= 0.92 = 92%
```

Still, if any P0 gate like Security or HA correctness fails, **reject sign-off regardless of high averages**.

### Exercise 20 — Stopping Replica A Leaves `up=1`—Is HA Passed?

Stopping A in a lab leaves `up` returning `1` briefly from backend queries, so the team marks HA failover PASS.

**Answer:** Incomplete verification. Lookback windows hold stale values briefly; inspect **fresh sample timestamps, transition gap duration, leader election logs, Counter rate continuity, labels**, and **rejoin behavior** to rule out gaps or double-counting.

### Exercise 21 — Deleting Locally on Prometheus vs. Long-Term Backend

An operator runs `delete_series` on local Prometheus expecting long-term backend metrics to disappear too.

**Answer:** **Does not propagate automatically.** Local TSDB tombstones never recall previously shipped Remote Write samples; manage remote deletion separately per backend capabilities.

### Exercise 22 — Retention Expired Yet Object Storage Bytes Remain

Data past 180 days no longer appears in queries, yet objects or snapshots sit in buckets.

**Answer:** Soft-delete grace periods, pending compactor sweeps, object versioning, bucket backups, or replication can keep bytes past query expiry. Audit **query visibility, logical retention, and physical deletion** separately for compliance.

### Exercise 23 — Remote Write v2 Sends Metadata Yet `/metadata` Fails

Sender runs v2 protobuf and gets 2xx ACKs, yet query-frontend `/metadata` omits `HELP`/`TYPE`.

**Answer:** Protocol v2 transports metadata inline, yet the receiver or query layer may drop, omit indexing, or expose different metadata APIs. Verify end-to-end metadata APIs before marking Q PASS on metadata features.

### Exercise 24 — Should Slow Nodes Always Flip Partial Mode On?

A team proposes configuring Thanos Querier to ignore slow StoreAPIs everywhere so dashboards stay snappy.

**Answer:** Unsafe outside explicitly tagged exploratory views. For SLOs, billing, and critical alerts, silently omitting slow clusters produces **plausible-looking wrong numbers**; enforce completeness and sensible query timeouts.

## 19. Production Operational and Acceptance Checklist

| Item | Pass Criterion |
| --- | --- |
| **Write/read architecture clear?** | End-to-end diagram spanning sender → receiver → ingester/object store → query frontend/querier |
| Correct write endpoint? | URL, auth, TLS, tenant, and status codes verified |
| Correct read endpoint? | Grafana/clients hit authorized querier/frontend, never write URL |
| Compatible protocol? | Remote Write v1/v2, `protobuf_message`, and receiver release aligned |
| Sample types validated? | Float Counters/Gauges, classic/native histograms, and exemplars tested as needed |
| Metadata preserved? | `TYPE`/`HELP`/`UNIT`/created timestamps validated independently if required |
| `external_labels` clean? | `cluster`/`environment`/`replica` injected at sender and verified remotely |
| Write relabeling audited? | Essential metrics/labels never dropped inadvertently pre-send |
| Tenant isolation secure? | Metric labels never trusted instead of auth/tenant headers |
| Instant canary healthy? | Fresh sample timestamps, exact labels, within freshness SLO |
| Range coverage healthy? | Expected sample density with zero unexplained gaps |
| Counters/rates exact? | Reconciled at matched timestamps with clean resets and dedup |
| Histogram p95 accurate? | Classic buckets and/or native samples supported and summed accurately |
| Staleness verified? | Stopped targets transition stale instead of staying green indefinitely |
| Partial-response rules defined? | `warnings` surfaced; SLO queries require complete stores |
| Query latency meets SLO? | p50/p95 and error budgets validated for recent and historical queries |
| Caching / consistency clear? | Read-after-write lag and cache TTL policies documented |
| Local/hot retention clear? | Sender TSDB and receiver hot tiers explicitly sized |
| Long-term retention clear? | Bucket/compactor rules and per-tenant overrides documented |
| Resolutions explicit? | Raw, 5m, 1h tiers and transition ages aligned with requirements |
| Historical evidence real? | Verified on genuine aged data—never assumed solely from YAML |
| Compactor monitored? | Last success/errors, bucket discovery, deletions, and backlogs tracked |
| Expired cleanup checked? | Query expiry plus physical object/backup lifecycles verified |
| HA topology proven? | Two replicas truly scrape identical targets with distinct `replica` labels |
| Dedup matches backend? | Mimir HA tracker or Thanos Querier aligned to release expectations |
| Zero double-counting? | Dual-healthy request rates match single-source fixture baselines |
| Zero false deduplication? | Independent clusters/tenants remain isolated |
| Failover/rejoin clean? | Leader switches, gap durations, and post-rejoin parity measured |
| Replication ≠ HA dedup? | Storage copies never mistaken for sender deduplication |
| Sender queues monitored? | Pending, retries, failed, dropped, WAL lag, and sent timestamps alerted |
| Receiver ingest monitored? | Accepted/rejected/deduplicated counts, quotas, and resource health alerted |
| Loss horizon understood? | WAL replay bounds, outage RPO, and backfill plans documented |
| Quotas/cardinality bounded? | Active series, ingest rate, and labels stay safe for cluster stability |
| Auth/TLS hardened? | No leaked credentials; RBAC and audit active |
| Residency/compliance met? | Region, backups, privacy, and deletion policies reviewed |
| Safe test discipline? | Zero destructive mutations in live production |
| Classified verdicts? | Q/R/D each scored PASS / FAIL / NOT TESTED / N/A with rationale |
| P0 overrides averages? | All mandatory P0 checks passed without masking behind scores |
| Ownership & rollback ready? | Sign-off, runbook, alerts, evidence, and versioned configs archived |

## 20. Summary: A Verifiable Decision Methodology

Evaluate any **remote write receiving system** in strict sequence:

```text
1. Did data reach the receiver under the right tenant and labels?
            |
            v
2. Is that data queryable accurately via the real Read API?
            |
            v
3. Is it retained long enough, at required resolution, and recoverable?
            |
            v
4. Across HA replicas, do queries still resolve to one logical source?
            |
            v
5. During network, node, compactor, or store faults, what fails and alerts?
            |
            v
6. Are PASS/FAIL verdicts, SLOs, and runbooks backed by recorded evidence?
```

### 20.1. Five Core Principles

1. **Accepted writes ≠ queryable data.** Remote Write HTTP ACK measures only ingestion acceptance; read paths, visibility delays, API parity, and PromQL correctness demand separate proof.
2. **Retention settings ≠ proven retention.** Verify genuinely aged data across raw/downsampled tiers, object storage, compaction, backups, and physical deletion.
3. **Storage replication ≠ HA deduplication.** Two scrapers monitoring one workload require **semantic replica deduplication**—neither doubling totals nor falsely merging separate clusters.
4. **Ingest dedup differs from query-time dedup.** Mimir's HA tracker filters non-leaders at write time whereas Thanos Querier merges streams on read—each brings unique telemetry, trade-offs, and failover behavior.
5. **Certify strictly on end-to-end evidence.** Combine canary timestamps, local-vs-remote PromQL parity, lab failovers, aged queries, backend metrics, partial warnings, tenant permissions, and honest verdict statuses—never mark PASS off one pretty dashboard chart.

### 20.2. When Is a Receiving System Ready for Sign-Off?

Approve a receiver for its target workload only when:

- **Q:** PromQL APIs satisfy fresh and historical needs with zero missing-label, partial-response, or type errors.
- **R:** Retention, resolution, and restore drills meet contracted SLOs—beyond vague "uploaded to S3" assurances.
- **D:** HA deduplication passes cleanly (or holds valid N/A status) with zero double-counting or false merging.
- **Security:** Authentication, tenant isolation, query/ingest quotas, and deletion/backup rules pass compliance.
- **Operations:** Queue lag, ingest/drops, compactor, StoreAPIs, read latency, and failovers are monitored with clear runbooks, owners, and rollback paths.

A backend passing a 7-day lab without 180-day aged evidence **earns PASS solely on what was actually verified**. Transparency about untested gaps always outweighs an inflated summary score.

### Official References

- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL, shard queues, memory/backpressure, and prolonged-outage data loss risks.
- [Prometheus — Configuration: `remote_write`](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `external_labels`, `queue_config`, `write_relabel_configs`, and `protobuf_message`.
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): baseline sample delivery wire contract.
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): updated messages, metadata/exemplars/native histograms, receiver counts, and retry rules; verify version-specific experimental status.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `query`/`query_range`, `series`/`labels`, timestamps, status/warnings, and real Query API alignment.
- [Prometheus — Native Histograms](https://prometheus.io/docs/specs/native_histograms/): histogram requirements across scraping, Remote Write, and querying.
- [Thanos — Receive](https://thanos.io/tip/components/receive.md/): Receive architecture, hashrings, local retention, tenancy, and ingestion caps.
- [Thanos — Query](https://thanos.io/tip/components/query.md/): Query API, replica labels, `dedup`, and partial-response strategies.
- [Thanos — Compactor](https://thanos.io/tip/components/compact.md/): long-term object storage, compaction, raw/5m/1h retention, and downsampling.
- [Grafana Mimir — Configure HA deduplication](https://grafana.com/docs/mimir/latest/configure/configure-high-availability-deduplication/): cluster/replica labels, HA tracker, leader election, and non-leader handling.
- [Grafana Mimir — Configure metrics storage retention](https://grafana.com/docs/mimir/latest/configure/configure-metrics-storage-retention/): compactor retention, per-tenant overrides, and per-series deletion limits.
- [Grafana Mimir — Query frontend](https://grafana.com/docs/mimir/latest/references/architecture/components/query-frontend/): read path, caching, query splitting, and sharding.
- [Grafana Mimir — Compactor](https://grafana.com/docs/mimir/latest/references/architecture/components/compactor/): soft/hard block deletions, compaction, and storage retention.
- [Grafana Mimir — Runbooks](https://grafana.com/docs/mimir/latest/manage/mimir-runbooks/): query consistency, ingest/read health, and fault remediation.
