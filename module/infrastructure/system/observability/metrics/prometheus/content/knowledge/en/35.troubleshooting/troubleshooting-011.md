# `remote_write` Backlog and Distinguishing Sender vs Receiver Errors

## 1. Scenario: Local Prometheus Is Healthy Yet Central Grafana Shows Gaps

In module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus relies on scraping, service discovery, and relabeling to collect time-series metrics, writes them into TSDB/WAL, evaluates PromQL and recording/alerting rules, and can ship samples via `remote_write` to a central backend for long-term storage or multi-cluster queries. Having **complete local data** never guarantees **remote backends received, persisted, and indexed it in time**.

Suppose at 09:00, central Grafana panels begin showing gaps. Edge Prometheus still shows `up=1`, normal CPU, and fresh local `rate(http_requests_total[5m])` results. However:

```promql
prometheus_remote_storage_samples_pending
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

show climbing backlog counts and rising age of the latest successfully shipped sample. Immediately cranking `max_shards` up to 200 can **make things worse** if the receiver is already saturated or the sender risks OOMing from bloated buffers.

**Lesson goal:** pinpoint the **exact failing link** before tweaking tuning knobs: did the sender scrape samples, enqueue them into the remote queue, clear network/proxies, earn receiver acceptance, and make them **queryable** downstream?

### Learning Outcomes

After this lesson, you can:

1. Understand `remote_write` architecture across WAL, queue manager, shards, backoff, and HTTP.
2. Distinguish **backlog, lag, retry, drop, error, receiver ACK, and remote query visibility**.
3. Build a triage decision tree from PromQL signals, logs, and HTTP status codes to pinpoint faults.
4. Audit the sender: scraping, TSDB, WAL, write relabeling, queue memory, CPU, networking, and shutdowns.
5. Audit transport: DNS, TLS/mTLS, auth, proxies, URL paths, HTTP 429/5xx, and connection timeouts.
6. Audit the receiver: ingestion quotas, cardinality, timestamp validation, out-of-order rules, capacity, storage, and tenant routing.
7. Tune `queue_config` from throughput math, RAM headroom, and receiver capacity rather than guesswork.
8. Design dashboards, SLOs, alerts, synthetic canaries, and safe recovery/rollback workflows.

> **Safety scope:** URLs, credentials, and thresholds in this lesson are illustrative examples for **authorized lab/staging environments**. Favor **read-only inspection**; never wipe WAL/TSDB, force receivers to swallow bad timestamps, disable TLS verification, bypass auth, or raise production concurrency without change approval.

## 2. Five Boundaries to Separate During Investigation

```mermaid
flowchart LR
  A["Exporters / SD"] -->|"scrape"| S["Prometheus local TSDB"]
  S -->|"WAL reader"| Q["Remote queue manager"]
  Q -->|"shards/batch/retry"| T["DNS/TLS/Proxy/Network"]
  T -->|"Remote Write POST"| R["Receiver ingest/API"]
  R -->|"Index/store/cache"| V["Remote query visibility"]
  V -->|"PromQL"| G["Grafana"]
```

| Boundary | Observable signals | If broken |
| --- | --- | --- |
| Source → local TSDB | `up`, appended samples/s, metric families | Nothing enters to send |
| Local WAL → queue | WAL reader progress, pending/enqueued | Sender stalled or reading slowly |
| Queue → HTTP | Shards, sent/retried/failed rates, request duration | Sender, transport, or rate limiting |
| HTTP → receiver ingest | HTTP status, ingest counters/rejections | Receiver overloaded, rejecting, or bad request |
| Receiver ingest → query | Accepted vs persisted/queryable age | Indexing, tenancy, caching, or retention |

**Never blame one side from a single metric.** Climbing `samples_pending` does not prove "sender bug"—it often reflects a **slow receiver**. Conversely, `HTTP 2xx` never guarantees series are visible in remote queries yet.

## 3. Remote Write Is Not Scraping, Remote Read, or OTLP

| Mechanism | Initiator | Endpoint / data path | Scope |
| --- | --- | --- | --- |
| Prometheus scrape | Prometheus → exporter | GET `/metrics` | Collect raw target metrics |
| Remote Write | Sender → receiver | HTTP POST Remote Write | Push samples/metadata/exemplars/histograms per config |
| Remote Read | Querying Prometheus → remote | Remote Read API | Fetch raw series for querying |
| OTLP/HTTP | OpenTelemetry SDK/Collector → receiver | `/v1/metrics` or custom route | Ship OTel metrics (distinct wire protocol) |
| Federation | Parent Prometheus → leaf | GET `/federate` | Scrape selected instant series |

When a **Prometheus server** enables `--web.enable-remote-write-receiver`, its endpoint is `POST /api/v1/write`; Prometheus docs explicitly advise **against replacing large-scale scraping** with this built-in receiver. Backends like Mimir, Thanos Receive, or managed SaaS use their own routes, tenancy, quotas, and behavior ([HTTP API docs](https://prometheus.io/docs/prometheus/latest/querying/api/#remote-write-receiver)).

**Never POST JSON PromQL or OTLP payloads** to a Remote Write URL to "test"—Remote Write uses Snappy-compressed protobuf with strict HTTP headers. HTTP 400/415 often points to **payload/protocol mismatches**, not network drops.

## 4. How WAL Flows Into Shards and Interacts Across Destinations

Per [Prometheus Remote Write tuning docs](https://prometheus.io/docs/practices/remote_write/), each configured destination gets **its own queue manager**: reading from WAL, resolving series IDs to labelsets, hashing into shard queues, and shipping parallel HTTP batches.

```text
Prometheus TSDB WAL
   |
   +--> Remote A queue: shard 1 / shard 2 / ... -> Endpoint A
   |
   +--> Remote B queue: shard 1 / shard 2 / ... -> Endpoint B
```

A full shard queue blocks further WAL reading inside **that destination's queue manager**. Receiver A slowing down does not automatically fail Receiver B, though shared CPU, RAM, WAL I/O, and network contention still connect them indirectly.

### Queue Manager RAM Consumers

- Cache mapping WAL series references to full labelsets.
- Per-shard ring buffers sized by `capacity` plus active batch buffers sized up to `max_samples_per_send`.
- HTTP connections, compression buffers, and retry state.
- Independent TSDB head/label indexes and PromQL query allocations.

An **approximate proportionality** (not an exact RSS formula):

\[
\text{Queue buffer footprint} \propto \text{shards}\times
(\text{capacity}+\text{max samples per send})
\]

Raising `capacity` and `max_shards` together during an outage easily triggers OOM right when draining backlogs matters most.

## 5. Splitting "Backlog" Into Three Distinct Concepts

| Signal | Meaning | What it does NOT prove |
| --- | --- | --- |
| `samples_pending` | Samples buffered inside in-memory shard queues | Does not count unread WAL or confirm remote visibility |
| Highest enqueued − highest sent timestamp | Timestamp span by which queues trail | Does not measure queue bytes or remote query indexing |
| `time() - highest sent timestamp` | Age of newest sample successfully shipped | Climbs naturally whenever sources sit **idle** |

Metric names and labels vary slightly by version/build. Never read `pending=0` as "zero WAL backlog" when queues stalled reading WAL, input stopped, or self-metrics went stale.

### Concrete Example

```text
Time now:                   12:00:00
WAL newest sample:          11:59:55
Highest enqueued:           11:58:40
Highest successfully sent:  11:57:00
Remote query canary:        11:54:00

Queue gap:          100s (enqueued vs sent)
Sender sample age:  180s
Remote visibility:  360s
```

Diverging gaps point to **two distinct slowdowns**: sender shipping lags behind WAL, and receiver indexing/queries lag behind shipping. No single flag solves both.

## 6. Ordered Investigation to Preserve Evidence

1. Record onset timestamp, impacted clusters/replicas/remote destinations, and last-known-good sample.
2. Verify Prometheus process health and local `up`/metric freshness.
3. Verify each `remote_write` queue exists and actively runs.
4. Capture pending counts, highest queued/sent timestamps, sent rates, retries, failures, and drops.
5. Check HTTP status codes, timeouts, and TLS logs across sender, gateway, and receiver.
6. Check receiver accepted/rejected/throttled/queued ingest counters and tenant quotas.
7. Query a **canary metric on the remote backend** and compare identity/timestamp against local TSDB.
8. Audit relabeling, tenancy, and series labels if queries stay empty despite HTTP 2xx.
9. Capture full baseline numbers before editing anything, acting strictly on the proven failure domain.
10. Track drain recovery until backlogs clear and data freshness/coverage meets SLOs.

**Never delete WAL, wipe PVCs, or disable `remote_write` solely to force pending graphs down to 0.** That erases evidence and breaks recovery.

## 7. One-Page On-Call Decision Tree

```mermaid
flowchart TD
  A["Global Grafana missing/old data"] --> B{"Local Prometheus has fresh samples?"}
  B -->|No| C["Troubleshoot scrape/SD/TSDB/source first"]
  B -->|Yes| D{"Remote queue active and sending?"}
  D -->|No| E["Check config, write_relabel, WAL, queue state"]
  D -->|Yes, lagging| F{"HTTP status / error?"}
  F -->|"Timeout / DNS / TLS"| G["Transport: routing, proxy, certs, auth"]
  F -->|"401/403/404/415/400"| H["Request/auth/path/protocol/sample validation"]
  F -->|"429 / 5xx"| I["Receiver quota/capacity, retry/backoff"]
  F -->|"2xx"| J{"Remote query sees fresh canary?"}
  J -->|No| K["Receiver index/storage/tenant/cache/filters"]
  J -->|Yes| L["Grafana datasource, selectors, or time range"]
```

Do not test "local has data" merely with `up`. Query the **actual application metric family**, since targets stay `up=1` even when metric relabeling drops or renames a family.

## 8. Symptom Lookup Matrix: Sender, Network, Receiver, Query

| Symptom | Top suspects | Verify |
| --- | --- | --- |
| Both local and remote empty | Source/scrape/TSDB | Targets, SD, relabeling, local query |
| Local fresh, sent rate=0, zero HTTP errors | Remote config inactive, `write_relabel`, stalled WAL reader/queue | Runtime config, metrics, logs |
| Pending ↑, retries ↑, receiver 5xx | Receiver or gateway outage/saturation | Server logs, readiness, saturation |
| Pending ↑, 429 | Rate/quota throttling | Sender policy, receiver quotas, `Retry-After` |
| 401/403 | Token, tenant routing, permissions | Identity, scope, gateway auth logs |
| 404 | Wrong path, rewrite, disabled receiver | URL rewrite rules and API path |
| 400/415 | Protocol, protobuf version, invalid samples/headers | `protobuf_message`, labels/timestamps, headers |
| TLS `x509` | CA/SAN/expiry/mTLS mismatch | Cert chains and client identity |
| 2xx yet remote query empty | Receiver indexing, tenant mismatch, `write_relabel` | Canary identity and direct remote query |
| One destination fails, sibling succeeds | Destination-specific bottleneck/quota | Compare queues per `remote_name` |
| All destinations stall alongside CPU/OOM | Sender/host/network bottleneck | RSS, TSDB head, node/egress |

Treat this as **triage priority**, not blind certainty: an HTTP 5xx can originate at an ingress proxy rather than TSDB ingesters; HTTP 400 can come from proxy schema guards or receiver validation.

## 9. Capture Baseline Metrics Before Touching `queue_config`

Per remote destination and Prometheus replica, record:

| Field | Example measurement |
| --- | --- |
| Identity | `cluster, replica, remote_name, url` (redact secrets) |
| Local append rate | local samples/s over 5–15m |
| Remote sent rate | HTTP-2xx samples/s |
| Pending & timestamp gap | pending count, enqueued − sent seconds |
| Failed / retried / dropped rates | samples/s split by reason |
| Actual / desired / max shards | shard counts |
| HTTP status, latency, bytes | proxy/sender/receiver metrics per destination |
| RSS / CPU / WAL / PVC | bytes, %, free disk headroom |
| Receiver accepted / rejected | receiver-side metrics |
| Canary remote visibility age | seconds lag end-to-end |

Before/after snapshots prove whether raising `max_shards` actually lifted throughput or just generated more 429s/5xx.

## 10. Verify Local Freshness and Real Input Rates

```promql
# Scrape target health.
up{job=~"checkout|node-exporter"}

# Local TSDB append rate (where exposed).
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Sample age on a representative metric.
time() - timestamp(http_requests_total{job="checkout"})
```

### Common Traps

- `up=1` never proves a custom metric family still exists.
- `samples_appended/s` is not events/s; one Counter increment tracks thousands of requests.
- `time()-timestamp(metric)` returns empty when series disappear; missing data is not 0s freshness.
- Under OTLP/explicit timestamps, sample timestamps can lag far behind local append times.

**Only move on to debugging remote queues after confirming fresh source samples exist inside local TSDB.**

## 11. Minimum Dashboard Separating Every Remote Destination

A sound dashboard separates `cluster`, `replica`, and `remote_name`/`url`—never collapsing all destinations into one aggregate.

```promql
# Pending: samples currently waiting in shard queues.
prometheus_remote_storage_samples_pending

# Timestamps of newest queued vs newest shipped samples.
prometheus_remote_storage_queue_highest_timestamp_seconds
prometheus_remote_storage_queue_highest_sent_timestamp_seconds

# Active, desired, and configured max shards.
prometheus_remote_storage_shards
prometheus_remote_storage_shards_desired
prometheus_remote_storage_shards_max
```

**Version note:** `queue_highest_timestamp_seconds` and metric/label names vary across Prometheus releases/forks. Check `/metrics` on your running binary rather than trusting blank panels.

### Recommended Panel Layout

| Row | Panels | Purpose |
| --- | --- | --- |
| Health | Remote last-sent age, pending, error rates | Is it lagging or failing? |
| Throughput | Samples in/s, sent/s, failed/retried/s | Bottlenecked on ingress or egress? |
| Parallelism | Actual/desired/max shards, queue capacity | Hitting concurrency caps? |
| Infrastructure | Sender CPU/RSS/WAL, receiver CPU/RAM/quotas | Physical resource bottleneck |
| End-to-end | Local canary vs remote query timestamps | Do 2xx ACKs become queryable data? |

## 12. `samples_pending` Is a Point-in-Time Gauge, Not Total Unshipped Data

```promql
prometheus_remote_storage_samples_pending{remote_name="primary"}
```

This gauge measures **samples currently sitting inside shard queues** when scraped. If the WAL reader stalls, queues stop enqueuing new samples so `pending` stays flat or zero despite a growing **unread WAL backlog**.

### Misleading Example

```text
Remote A:
  samples_pending = 0
  sent rate = 0
  highest-sent age = 1200s
  local append rate = 20000/s

Cannot conclude "no backlog."
The remote queue may be stopped/unconfigured, stuck
reading WAL, dropping via write_relabel, or seeing stale inputs.
```

**Never alert solely on `samples_pending > 0`**: normal batching keeps samples pending continuously. Pair growth trends, timestamps, error rates, and receiver visibility SLOs.

## 13. Two Lag Measurements to Understand

```promql
# Gap between newest enqueued and newest shipped sample:
clamp_min(
  prometheus_remote_storage_queue_highest_timestamp_seconds
  -
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
  0
)

# Age of the newest sample shipped cleanly:
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Default vector subtraction matches **exact full labelsets**. If two gauges carry slightly differing labels, output turns empty; match intentionally via `on(...)` or normalized recording rules—never drop `remote_name` with `ignoring(remote_name)`, which mixes Destination A and Destination B.

### When Clusters Emit Zero New Samples

During wholly idle windows, highest-sent age climbs even when everything works fine. Disambiguate using a **periodic heartbeat metric** or checking whether fresh samples genuinely hit WAL rather than assuming traffic never pauses.

### When a Queue Has Never Sent Yet

An uninitialized gauge sitting at `0` makes `time() - 0` look huge (decades!). Guard dashboards with `highest_sent_timestamp > 0` and separate `absent` checks so "never shipped" reads cleanly.

## 14. Legitimate Reasons Input Rates Differ from Sent Rates

Key metrics:

```promql
rate(prometheus_remote_storage_samples_in_total[5m])

rate(prometheus_remote_storage_samples_total[5m])

rate(prometheus_remote_storage_samples_failed_total[5m])

rate(prometheus_remote_storage_samples_retried_total[5m])

rate(prometheus_remote_storage_samples_dropped_total[5m])
```

Confirm exact counter/label names on your release. In Prometheus code, `samples_failed_total` counts **non-recoverable send errors**, `samples_retried_total` counts retryable failures, and `samples_dropped_total` tracks drops from `write_relabel`, age limits, or unknown series refs—three **wholly distinct** outcomes.

### Why `samples_in_total` Differs from `samples_total`

- Batching offsets second-by-second alignment.
- `write_relabel_configs` drops series **by design**.
- Separate data types like exemplars or histograms maintain dedicated counters.
- Backlog catch-up pushes `sent/s` temporarily higher than `input/s`.
- Stalled queues leave `input/s` high while `sent/s` plunges.

**Never calculate "`loss = samples_in - samples_total`" over a 1-minute window** and scream data loss; inspect pending, queue age, dropped/failed counters, and catch-up windows together.

## 15. Recoverable Failures vs True Data Loss Signals

| Signal / response | Likely meaning | Next action |
| --- | --- | --- |
| `samples_retried_total` climbs | Transient failures; backlog may recover | Inspect 429/5xx/timeouts, queues, WAL window |
| `samples_failed_total` climbs | Non-recoverable send failures | Fix root cause immediately; quantify RPO loss |
| `samples_dropped_total{reason=...}` climbs | Samples skipped post-WAL read | Audit `write_relabel`, too-old age, unknown refs |
| Pending climbs while drops stay 0 | Data **waiting in queue**, not yet lost | Track RPO horizon and drain capacity |
| `sent/s` surges post-recovery | Queue draining backlog | Watch receiver CPU and freshness catch-up |
| Receiver accepted climbs while queries stay stale | Ingestion/index/query lag | Check receiver index, cache, and tenant routing |

**Caveat:** "recoverable retries" hold true **only while backlogs remain inside real WAL/retention windows** and senders stay healthy—retention is finite.

## 16. Protocol Retry Semantics and HTTP Status Codes

Per [Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/) and [experimental Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/):

| HTTP status | Common meaning | Expected sender behavior |
| --- | --- | --- |
| 2xx | Request handled cleanly at API layer | Success—no retry needed |
| 400 | Invalid samples/labels/timestamps/payload | Never blindly infinite-retry full request |
| 401 | Missing/invalid authentication | Fix sender credentials |
| 403 | Forbidden tenant/route/quota policy | Fix authorization rather than tuning backoff |
| 404 | Wrong path, rewrite, or disabled receiver | Audit routing and receiver flags |
| 413 | Payload exceeds body-size limit | Tune batch sizes/request caps |
| 415 | Unsupported `Content-Type`/encoding/protobuf | Check protocol negotiation/version |
| 429 | Rate/quota throttling | Retry **depends on sender config/version** and receiver safety |
| 5xx | Receiver/gateway failure (usually retryable) | Exponential backoff while fixing receiver |
| TCP/TLS timeout | Network, proxy, or slow receiver | Audit path, `remote_timeout`, and retries |

### A Major Pitfall

HTTP `400` often stems from **one small slice of invalid samples** inside a 2,000-sample batch. Some receivers execute partial writes; receiver logs and Remote Write 2.0 written-count headers tell how many samples succeeded. Retrying whole 400 batches endlessly multiplies load without helping bad samples succeed.

## 17. HTTP 429: Retry vs Drop Has No Universal Answer

In several Prometheus versions, `queue_config.retry_on_http_429` defaults to `false` (marked experimental), and exact behavior depends on sender/receiver implementations. **Verify live docs and binary behavior** rather than assuming 429 always retries.

```yaml
remote_write:
  - url: https://receive.example.invalid/api/v1/push
    name: primary
    queue_config:
      retry_on_http_429: false
```

### Trade-Off Between Two Policies

**Retry on 429:** preserves samples across brief quota spikes, yet under chronic receiver under-capacity forces unbounded backlog growth until WAL truncation, RAM OOMs, or disk exhaustion hit.

**Do not retry 429:** keeps queues moving forward yet silently loses throttled batches—an explicit **data loss policy**, never a free performance optimization.

Sender honoring of `Retry-After` headers varies across builds; check your binary. Long-term fixes **cut input volume, raise quotas, or scale receiver capacity** rather than flipping one boolean.

## 18. HTTP 5xx: Separate Ingress Proxy Errors from Backend Errors

`503 Service Unavailable` can come from:

- Ingress/gateway finding zero healthy receiver Pods.
- Overloaded receiver distributor/router tier.
- Failing ingesters or full backend disks.
- Exhausted proxy connection pools or max-connections limits.
- Down downstream object stores or metadata stores.

### Triangulate Across Five Signals

1. Sender logs: URL, HTTP code, request duration, and request ID.
2. Gateway logs: downstream status vs upstream target status (pinpoints who generated `503`).
3. Receiver logs: accepted/rejected counts, tenant, and error class.
4. Receiver metrics: CPU/RSS, queue depths, 5xx rates, and throttling.
5. Backend storage/index health: writable disks, quorum, compaction, and object stores.

**Never bump `max_shards` while receivers return overload 5xx.** More concurrent batches accelerate cascading `503` failures.

## 19. HTTP 401/403 and Tenant Routing Mechanics

```yaml
remote_write:
  - name: primary
    url: https://receive.example.invalid/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
```

### Verification List

- Does the token/secret file exist, remain readable, and reflect recent rotations?
- Do token audience and scopes match the target tenant?
- Does the receiver authorize via `Authorization` or custom tenant headers?
- Does a reverse proxy strip or rewrite auth headers?
- Is the sender hitting the right regional/tenant URL?
- For mTLS, do client certificate SANs and issuing CA match expectations?
- Did IAM/proxy authorization policies change near incident onset?

**Never deploy a blanket global admin token to silence `403`s.** Issue least-privilege Remote Write scopes and never leak tokens in tickets or logs.

## 20. HTTP 404/415: Disabled Endpoints vs Wire-Format Mismatches

Prometheus's built-in receiver listens on `/api/v1/write` when `--web.enable-remote-write-receiver` is enabled; Thanos/Mimir/SaaS platforms define vendor routes.

```text
Prometheus receiver:
  /api/v1/write                 Remote Write protocol
  /api/v1/otlp/v1/metrics       OTLP/HTTP metrics (distinct protocol)
```

**404:** check path rewrites, typos, load-balanced backends lacking `--web.enable-remote-write-receiver`, or missing ingress rules before altering Prometheus sender configs.

**415:** receiver rejects `Content-Type`, compression, or protobuf message type. Modern Prometheus lets `protobuf_message` select `prometheus.WriteRequest` (Remote Write 1.0) or `io.prometheus.write.v2.Request` (Remote Write 2.0) per version. Never enable v2 solely "for performance" before verifying receiver compatibility.

**Never curl POST `{}` JSON payloads** to `/api/v1/write` and blame receiver 415 responses on broken servers—the test payload violated the protocol.

## 21. TLS Handshakes, DNS, and Network Timeouts Must Be Debugged in Order

Senders frequently log `context deadline exceeded` or `connection reset by peer` while receivers record zero incoming requests. Run diagnostics **from the sender's network namespace** (or an approved lab diagnostic Pod sharing identical network/security context).

```text
Prometheus Pod
  -> DNS lookup receiver hostname
  -> TCP 443 / outbound proxy
  -> TLS handshake / SNI / client certificate
  -> HTTP POST /write path
  -> Receiver gateway / auth
  -> Backend ingester
```

### Fault Isolation Matrix

| Error string | Check first |
| --- | --- |
| `no such host` | DNS resolver, Service name, egress rules |
| `i/o timeout` before connect | Routing, firewalls, `NetworkPolicy`, target IP/port |
| `x509: certificate signed by unknown authority` | CA bundle / trust chain |
| `x509: certificate is valid for X, not Y` | URL hostname / SNI / SAN |
| `tls: bad certificate` | mTLS client identity, cert/key rotation |
| `connection refused` | Listener status, service endpoint, port |
| `EOF` / `connection reset` | Proxy/server closing sockets, timeouts, body limits |
| `context deadline exceeded` during POST | `remote_timeout`, proxy/receiver latency, backpressure |

**Never set `insecure_skip_verify: true` to dodge x509 errors.** Where gateways terminate TLS, verify proxy-to-receiver hops remain properly secured too rather than bypassing direct validation.

## 22. Safe Connectivity Checks Without Faking Protocols via JSON Curl

In authorized labs, verify transport cleanly **without shipping fake payloads**:

```bash
# Verify DNS resolution for the approved hostname.
getent hosts receive.example.invalid

# Verify TLS chain, SNI, and expiry without printing secrets.
openssl s_client \
  -connect receive.example.invalid:443 \
  -servername receive.example.invalid \
  -brief </dev/null
```

`openssl s_client` checks network/TLS reachability only—it **never** tests valid Remote Write payloads, authentication, or receiver ingestion.

### Why Avoid `curl -XPOST /api/v1/write -d '{}'`?

JSON violates Snappy/protobuf exposition, guaranteeing expected 400/415 rejections. Test true end-to-end delivery using a **staging Prometheus sender or OTel Collector remote-write exporter** emitting a synthetic canary metric and querying downstream.

### Protect Secrets

Never pass `curl -v` alongside `Authorization` headers in CI logs; diagnose 401/403 via sanitized gateway logs and verified secret references.

## 23. Audit the Sender Before Blaming the Receiver

### Sender Checklist

1. Did `remote_write` config reload cleanly? Check `prometheus_config_last_reload_successful`.
2. Are `remote_write` `url`/`name` and sender mode configured accurately?
3. Does `write_relabel_configs` accidentally drop the checked metric?
4. Did `external_labels` shift, breaking downstream tenant/query selectors?
5. Are remote queue self-metrics present with advancing timestamps?
6. Does local TSDB hold fresh samples for the expected family?
7. Does WAL still retain unshipped samples cleanly, or do logs report reader/truncation errors?
8. Is sender CPU, RAM, disk I/O, FD count, or socket limit saturated?
9. Did `queue_config` max out `max_shards` and queue buffers?
10. Post-rollout/restart, did queue managers finish starting/resharding?

### Signs Pointing Firmly to the Sender

- Failures occur **pre-HTTP** (zero requests hit proxies/receivers).
- `samples_dropped_total` climbs due to `write_relabel` or sample age.
- Runtime config lacks the destination or queues stopped.
- Sender OOMs, throttles CPU, or exhausts file descriptors while receivers sit idle.

Remember: **"pending metrics exist" does not make the sender the root cause.** Queues build naturally whenever receivers throttle traffic.

## 24. `write_relabel_configs`: Missing Remote Data Can Be Policy by Design

In Prometheus, write relabeling runs **after `external_labels`** right before network transmission.

```yaml
remote_write:
  - name: primary
    url: https://receive.example.invalid/api/v1/push
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "http_requests_total|up"
        action: keep
```

Only matching metric names ship downstream. Local Prometheus queries every metric fine while remote stays empty by **explicit policy**, not transport outages.

### Common Configuration Bug

```yaml
write_relabel_configs:
  - source_labels: [cluster]
    regex: prod-hcm
    action: keep
```

If `cluster` comes from `external_labels` and later shifts to `production-hcm`, **every single series drops**. Never lazily flip `action: keep` to `drop` just to make numbers appear without reviewing filtering intent!

### Verify Precisely

Inspect read-only `/api/v1/status/config` (or rendered Operator CRs), relabeled labels, sender dropped counters, and remote queries. **Empty remote queries paired with healthy queues** frequently trace back to `write_relabel_configs`.

## 25. `sample_age_limit`: Deliberate Dropping of Aging Backlog

```yaml
remote_write:
  - name: primary
    url: https://receive.example.invalid/api/v1/push
    queue_config:
      sample_age_limit: 0s
```

Per config reference, `0s` defaults to **disabling age filtering** here; any positive duration drops queued samples **older than that limit without sending**, even when receivers accept late writes.

### During Extended Outages

If a receiver drops out for 45 minutes while `sample_age_limit: 30m` is active, aging backlog silently drops per policy. Raising `max_shards` post-drop **never recovers lost samples**.

### Trade-Off

- Age limits shield backends from multi-hour catch-up storms and enforce strict RPO cutoffs.
- Setting them too tight converts brief outages into **permanent historical gaps** despite intact WALs.
- Require owner approval, documented RPO, and staging queue-recovery tests before enabling.

## 26. Clocks, Timestamps, and Out-of-Order Samples

Receivers reject batches when:

- Sample timestamps lie too far in the future vs receiver clocks.
- Samples exceed receiver out-of-order acceptance windows or retention.
- Duplicate samples hit identical labelsets/timestamps with differing values.
- Out-of-order samples arrive on a single logical series without OOO enabled.
- Stripped/altered labels collapse multiple senders onto one identity.

### Verification Steps

1. Verify NTP/clock sync across sources, senders, and receivers.
2. Audit exporter/OTel explicit timestamps.
3. Audit `cluster`/`replica`/`instance` post-relabeling and receiver dedup rules.
4. Read receiver rejection logs for metric, tenant, and timestamp classes (without PII).
5. Check whether multiple Prometheus replicas emit **identical labelsets**.
6. Verify queue replay post-restart and receiver idempotency.
7. Before enabling receiver out-of-order windows, record backend/version/resource overhead.

**Never turn on receiver OOO or relax retention to "fix HTTP 400"** when the real cause is label collisions across HA senders.

## 27. HA Replicas Require Clear Identity and Dedup Contracts

```text
Exporter ──scrape──> Prometheus replica 0 ──RW──> Backend
         └─scrape──> Prometheus replica 1 ──RW──> Backend
```

When two replicas transmit **identical labels** and close timestamps, receivers experience:

- Duplicate/out-of-order rejections.
- Corrupted/doubled logical metrics depending on backend storage.
- Failed HA deduplication when expected dedup labels vanish.

### Clean `external_labels` Pattern

```yaml
global:
  external_labels:
    cluster: prod-hcm
    replica: "0"
```

Replica 1 sets `replica: "1"`. Backends expect specific dedup label names/contracts—**never drop `replica` at sender write relabeling** "to save cardinality" if backend HA dedup relies on it.

### When Only One Replica Lags

Compare CPU, WAL/queue stats, egress paths, tokens, and timestamps per individual replica. Summing `sum(samples_pending)` across HA pairs hides when Replica 1 alone is falling behind.

## 28. Remote Write 1.0 vs 2.0: Verify Protocol Compatibility

Modern Prometheus configs select:

```yaml
remote_write:
  - name: primary
    url: https://receive.example.invalid/api/v1/push
    protobuf_message: prometheus.WriteRequest
```

or `protobuf_message: io.prometheus.write.v2.Request` **only when both sender and receiver support v2**.

### Comparison

| Feature | Remote Write 1.0 | Remote Write 2.0 |
| --- | --- | --- |
| Protobuf message | `prometheus.WriteRequest` | `io.prometheus.write.v2.Request` |
| Metadata | Separate legacy mechanism | Integrated metadata and start timestamps |
| Native histograms / exemplars | Version/flag dependent | Expanded first-class wire support |
| Written-count response headers | Not guaranteed on 1.0 receivers | Explicit per-spec confirmation headers |
| Compatibility | Broad legacy ecosystem support | Must verify receiver and proxy versions |

As of December 2026 reference docs, [Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/) carries **experimental** status. Never switch to v2 blindly without full end-to-end validation.

## 29. Remote Write 2.0: HTTP 2xx and Written-Count Headers

The 2.0 spec defines response headers:

```text
X-Prometheus-Remote-Write-Samples-Written: <count>
X-Prometheus-Remote-Write-Histograms-Written: <count>
X-Prometheus-Remote-Write-Exemplars-Written: <count>
```

Under v2, these report **written counts** cleanly across partial writes. Still:

- Proxies and vendor receivers must preserve and implement headers per spec.
- Async `202 Accepted` pipelines may **not yet guarantee** queryability on disk.
- Sender v1 / receiver v1 lack identical header guarantees.
- HTTP 2xx confirms **API acceptance**, not instant query visibility when indexing/caching runs async.

**Caution during protocol changes:** a permissive v1 endpoint skipping strict `Content-Type` checks might return misleading 2xx codes to v2 payloads. Always run staged canaries verifying header semantics and downstream queries before promoting.

## 30. Partial Write Pitfalls: Batches Can Both Accept and Reject

Suppose a 2,000-sample batch holds:

```text
1,900 valid samples
100 invalid timestamps / labels
Receiver persists 1,900, rejects 100
HTTP response: non-2xx per partial-write contract
```

Retrying full batches requires idempotent handling of the already-persisted 1,900 samples. Some receivers reject atomically; others persist valid subsets before returning non-2xx. Retry behavior varies by error code and spec version.

### Diagnostic Steps

1. Preserve request IDs, tenant IDs, and time ranges without logging sensitive raw series labels.
2. Inspect receiver accepted vs rejected counters and rejection reasons.
3. Under v2, verify written-count response headers where implemented.
4. Isolate the single metric family/job generating invalid samples.
5. Fix source timestamps, series identity, or label formatting.
6. Confirm zero non-recoverable failures and clean remote canary queries afterward.

Never treat every `400` as losing all 2,000 samples when partial writes persist 1,900—and never shrug off 100 rejected samples simply because 1,900 succeeded.

## 31. WAL Backlogs and Data-Loss Horizons After Extended Outages

[Remote Write tuning docs](https://prometheus.io/docs/practices/remote_write/) warn that prolonged receiver outages eventually lose unshipped data during **WAL truncation/compaction**, citing a practical threshold near **two hours** for that documented implementation.

### Proper Interpretation

- **WAL is neither an infinite queue nor a strict 2-hour guarantee.**
- Actual loss windows depend on Prometheus version, checkpoint/segment lifecycles, disk pressure, downtime, queue state, and config.
- Drops from `write_relabel_configs` or non-recoverable 400s cause data loss **immediately**, not after 2 hours.
- Once remote lag exceeds one hour, escalate triage immediately rather than relaxing "we still have 60 minutes."
- Historical blocks persist locally past WAL compaction yet Remote Write **does not automatically backfill old TSDB blocks** once receivers recover.

### Never Do

Never delete WAL/chunks, slash retention blindly, or bounce Prometheus repeatedly to "clear backlogs"—all destroy recovery chances and blind local scraping too.

## 32. Estimating Time-to-Drain Using Net Throughput

Define:

- `B` = true unshipped sample backlog (estimated from queues/WAL; remember `samples_pending` tracks **in-shard buffers only**, not full `B`).
- `λ` = average incoming sample rate (samples/s).
- `μ` = sustainable successful send rate during recovery (samples/s).

When `μ > λ`:

\[
T_{\mathrm{drain}}\approx\frac{B}{\mu-\lambda}
\]

When `μ ≤ λ`, **no finite backlog ever drains** without cutting input or lifting throughput.

### Worked Example

```text
Input rate  = 50,000 samples/s
Send rate   = 40,000 samples/s
Backlog grows by 10,000 samples/s

After 20 minutes:
  10,000 × 1,200 = 12,000,000 unshipped samples queued

Once receiver recovers to send rate = 70,000 samples/s:
  Net drain = 70,000 - 50,000 = 20,000 samples/s
  12,000,000 / 20,000 = 600s = 10 minutes
```

This **simplified fluid model** ignores batch size variance, WAL reader blocking, rejections, metadata, histogram/exemplar sizing, and dynamic throttling. Use it for **feasibility sanity checks** before tuning, not exact RPO promises.

## 33. Little's Law Explains Normal Pending Counts Without Replacing End-to-End Checks

In steady-state equilibrium:

\[
L\approx\lambda W
\]

where `L` is average queued items, `λ` is effective throughput, and `W` is mean residence time in the queue/pipeline.

At 30,000 samples/s with 2s queueing/transmission time, holding ~60,000 pending samples is **healthy steady state**, not an incident. Only when both pending and highest-sent age climb together does equilibrium break.

### Practical Application

- Anchor thresholds on **baseline `L` and freshness SLOs**, not raw sample counts alone.
- Watch trend derivatives like `deriv(samples_pending[10m])` (noting reshard resets step gauges discontinuously).
- Scale tolerances by diurnal traffic curves to cut false alerts.
- Evaluate separately per `remote_name`/`url` and HA replica.

## 34. Queue Tuning: Six Settings to Understand Before Editing

```yaml
remote_write:
  - name: primary
    url: https://receive.example.invalid/api/v1/push
    remote_timeout: 30s
    queue_config:
      capacity: 10000
      min_shards: 1
      max_shards: 20
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
      retry_on_http_429: false
```

**Reference illustration only**, not an optimal preset (`max_shards: 20` differs from release defaults—size against real budgets and receiver specs).

| Parameter | Effect | Risk when raised |
| --- | --- | --- |
| `capacity` | Buffered samples per shard before blocking WAL reads | Memory spikes and long reshard drains |
| `max_shards` | Peak concurrent HTTP senders | Connection storms, receiver 429/5xx, sender OOM |
| `min_shards` | Starting shard floor | Idle overhead and startup overload bursts |
| `max_samples_per_send` | Samples packed per batch | HTTP 413, timeouts, receiver CPU spikes |
| `batch_send_deadline` | Max wait before flushing partial batches | Stale dashboards on low-volume streams |
| `min_backoff`/`max_backoff` | Exponential retry delay bounds | Too low: retry storms; too high: sluggish catch-up |

### Safe Change Discipline

Adjust **one group of parameters at a time**, capturing pre/post baselines and explicit rollback triggers. Remember `retry_on_http_429` and `sample_age_limit` alter **data-loss semantics** and need owner approval beyond pure tuning.

## 35. Why Never Bump `max_shards` First?

Suppose a receiver sustains **40,000 samples/s** max due to CPU/storage while the sender produces **60,000/s**. Bumping shards from 10 to 50 never lifts receiver capacity from 40k to 60k.

```text
Sender input:                  60,000/s
Receiver sustainable capacity: 40,000/s

With 10 shards:  backlog grows +20,000/s
With 50 shards:  backlog STILL grows +20,000/s,
                 plus added 429s / 5xx / RAM burn
```

**Raise receiver capacity, cut input cardinality/rate, or shard tenants cleanly.** Higher shard concurrency helps strictly when **sender parallelism** is the bottleneck while receivers hold clear headroom.

### Signals Showing Sender Needs More Shards

- Receiver CPU stays low and accepted rates remain comfortably below quota.
- Sender hits `shards == max_shards` while queue age grows.
- HTTP success latencies stay steady with nearly zero 429/5xx.
- Sender CPU and network retain ample headroom.
- Canary receiver ingest/query paths remain completely healthy.

When all five hold, step `max_shards` upward **gradually** watching receiver CPU/p95 and sender RSS.

## 36. Why Raising `capacity` Can Make Recovery Harder

`capacity` governs only **per-shard buffer memory** and when WAL reads pause—never remote network throughput.

Example math:

```text
capacity = 10,000 samples/shard
max_shards = 20
max_samples_per_send = 2,000

Upper queue+batch buffer slots ~
  20 * (10,000 + 2,000) = 240,000 samples
```

Never mistake 240,000 slots for exact pending counts or RAM bytes; label strings, series reference caches, and Go structs multiply actual RSS.

### Risks

- Multiplying `capacity` 10× scales queue RAM alongside shard counts toward OOM.
- Oversized buffers delay resharding and draining.
- Against a slow receiver, bigger buffers merely **postpone WAL blocking** without fixing throughput.

Monitor `go_memstats_alloc_bytes`, `process_resident_memory_bytes`, and container memory limits whenever testing buffer edits.

## 37. Tuning `max_samples_per_send` to Actual Receiver Limits

Larger batches cut HTTP/TLS/Snappy overhead per sample **when receivers ingest swiftly**. Yet:

- Proxies/receivers may return `413 Request Entity Too Large`.
- Decompressing and validating giant batches spikes receiver CPU.
- Request latencies approach `remote_timeout`.
- One bad sample complicates batch diagnostics under partial-write rules.
- Huge batches × high shards hammer ingester queues simultaneously.

### Canary Sequence

1. Hold `max_shards` steady.
2. Bump batch size modestly in staging.
3. Track HTTP requests/s, samples/s, p95 latency, 413/429/5xx, and RSS.
4. Track receiver accepted/queryable rates rather than sender HTTP 2xx alone.
5. Roll back immediately if latency or 429s surge.

**Bigger is not always better**; optimal batch sizes balance backend CPU, proxy limits, and compression efficiency.

## 38. `batch_send_deadline`: Flushes Low-Volume Streams Cleanly

For a destination generating just 100 samples/s against `max_samples_per_send=2000`, batches sit half-empty. `batch_send_deadline` forces periodic flushes to bound freshness lag.

### When Set Too High

```text
Input:    100 samples/s
Batch:    2,000
Deadline: 60s

Waits ~20s to fill one batch (even ignoring multi-shard splitting);
freshness lags noticeably behind a 5s deadline.
```

Real multi-shard queues amplify splitting delays further. Never sacrifice 15–30s dashboard freshness SLAs merely to shave a handful of HTTP calls/s.

## 39. `min_backoff` and `max_backoff`: Preventing Retry Storms

When receivers emit `503`, senders back off exponentially up to `max_backoff`. Overly tiny `min_backoff` hammers recovering receivers with thousands of immediate retries; oversized `max_backoff` drags recovery out unnecessarily.

### Guidelines

- Align backoff curves with receiver restart/recovery times, never guesses.
- Chart `samples_retried_total` next to receiver 5xx/429 to detect retry amplification.
- Coordinated HA senders failing together sync up into synchronized bursts unless gateways apply jitter/throttling.
- Never brute-force retry non-recoverable 400/401/403 codes.
- Verify whether your sender release honors `Retry-After` headers when receivers emit them.

**When receivers lack sustainable throughput, backoff limits blast radius yet never drains backlogs.**

## 40. Receiver Side: Prove Real Ingest Capacity and Quotas

Remote-write receivers often stack gateway → distributor → ingesters → storage/index (exact architecture varies by vendor). Pinpoint faults at the right tier:

| Tier | Inspect |
| --- | --- |
| Gateway / Ingress | HTTP status/latency, body-size caps, auth, upstream pool |
| Tenant distributor | Request rates, per-tenant quotas, 429/rejections |
| Ingester | CPU/RAM, ingest queues, OOO/duplicate checks, local WAL |
| Storage | Disks/PVCs, object storage, compaction, write quorum |
| Query layer | Index/cache/read consistency, tenant routing, query latency |
| Control plane | Config edits, rollouts, Service endpoints, certificates |

### "Receiver Overloaded" Signatures

- 429 or 503 climb alongside CPU/RSS/queue saturation.
- Receiver accepted rate plateaus well below sender offered rate.
- Sender adds shards up to max yet successful samples/s stops rising.
- Ingest delays and query latencies climb alongside rejections.

### Key Caveat

Ingress `2xx` in async pipelines may mean **queued at gateway**, not persisted/queryable downstream. Validate via end-to-end canaries and receiver SLOs.

## 41. Receiver Reports Success Yet Metrics Never Appear Remotely

**Symptom:** Prometheus `samples_total` climbs, retries/failures sit near 0, HTTP returns 2xx, yet remote Grafana queries find zero `http_requests_total`.

### Common Causes

1. `write_relabel_configs` dropped the family at the sender.
2. `external_labels` or relabeling altered metric names/labels.
3. Sender authenticated under Tenant A while queries check Tenant B.
4. Backend ACKed async while indexing or query caches lag behind.
5. Query frontend queries another region/shard or misconfigured datasource.
6. Query time range, step, or timezone misses shipped timestamps.
7. Receiver retention, OOO window, or sample-age policy rejected samples post-ingress.
8. Native histograms or exemplars lack expected downstream support.
9. Recording rules or instrumentation renamed metrics upstream.
10. Receiver persisted only a **partial batch** while caller misread status/headers.

### Quick Verification

Pin **one synthetic canary metric with explicit identity and timestamp**, comparing local Prometheus against direct remote API reads at the exact same UTC instant and labelset instead of eyeballing two Grafana screenshots.

## 42. Designing an End-to-End Canary

Emit a lightweight canary metric in lab/staging (avoiding direct TSDB hacks):

```text
monitoring_remote_write_heartbeat{
  cluster="lab-a",
  source="rw-canary"
} 1

monitoring_remote_write_event_timestamp_seconds{
  cluster="lab-a",
  source="rw-canary"
} 1790000000
```

`1790000000` is purely **illustrative**; live generators update the gauge value to current Unix seconds each tick—never freeze a static timestamp in production pretending it checks freshness.

### Query Both Layers Together

```promql
# Local Prometheus: does the metric carry fresh samples?
time() - timestamp(monitoring_remote_write_heartbeat{
  cluster="lab-a",source="rw-canary"
})

# Remote backend: how old is the latest visible canary event?
time() - monitoring_remote_write_event_timestamp_seconds{
  cluster="lab-a",source="rw-canary"
})
```

**Note:** the second query gauges freshness of the event timestamp value itself (distinct from sample ingestion age); keep labels/tenants consistent and confirm the generator keeps advancing. When remote data disappears completely, age queries return **empty**—pair with presence alerts so empty never reads as 0s.

## 43. Receiver Query Lag Differs from Receiver Ingest Lag

Async backends return `202 Accepted` upon queueing a batch while indexing takes tens of seconds; synchronous systems flush durably prior to `2xx`. **Never project Vendor A's pipeline model onto Vendor B.**

### Track Three Timestamps

```text
T0 = sample event / observation time
T1 = sender highest successfully sent
T2 = first moment remote query returns the sample

Sender lag:     T1 - T0 (matching sample cohorts)
Visibility lag: T2 - T0
Backend lag:    T2 - T1 (approximate unless correlated per event)
```

Aggregate gauges do not guarantee `T0`, `T1`, and `T2` describe the exact same sample; pinpoint precise end-to-end lag via **canary series identity + advancing event timestamps** rather than subtracting unrelated gauges.

## 44. Multi-Tenancy Boundaries: 200 Into Tenant A, Querying Tenant B

Multi-tenant backends isolate streams via:

- Per-tenant URLs, paths, or subdomains.
- Custom HTTP tenant/org ID headers.
- Bearer token scope-to-tenant mapping.
- mTLS client identities mapped at gateways.

```text
Sender token      -> tenant=lab-a
Query datasource  -> tenant=prod-a

HTTP 2xx accepted into lab-a
Grafana prod-a returns empty
```

Never claim a receiver dropped data before reconciling **write tenant vs read tenant**. Never weaken tenant isolation "just to see everything," risking cross-customer metric leaks.

### Audit Steps

1. Check sender destination name, URL, and headers.
2. Check which tenant gateways map the token/client cert onto.
3. Check receiver accepted counters per tenant.
4. Check Grafana datasource tenant config.
5. Check query selectors for exact `cluster`/`environment` labels.
6. Account for query cache TTLs.

## 45. Receiver Quotas: Series Cardinality and Sample Rate Are Separate Limits

Receivers enforce independent budgets:

| Quota | Symptom | Never "fix" by |
| --- | --- | --- |
| Samples/sec | 429 throttling, plateaued accepted rate | Cranking shards endlessly |
| Active series/tenant | Rejected series, high ingester RAM | Enlarging batch sizes |
| Labels per sample | 400 invalid labels | Raising retries |
| Request size | 413 or gateway 502 | Expanding shard buffer `capacity` |
| Concurrent writes | 429/503, climbing queues | Increasing parallelism |
| Timestamp window | 400 old/future samples | Disabling clock validation |
| Disk / compaction | 500/503, high write latency | Swapping remote URLs randomly |
| Query limits | Write 2xx yet empty/errored queries | Declaring lost ingestion prematurely |

**Series count and throughput diverge sharply:** 100,000 series scraped every 15s send ~6,667 samples/s, whereas 100,000 series scraped every 1s send 100,000 samples/s—while churning labels explodes active series even at modest sample rates.

## 46. Egress and Network Policies: Blocked Before Leaving the Sender

A NetworkPolicy or firewall rollout can stall every Remote Write queue simultaneously:

```text
Prometheus Pod
  -> DNS UDP/TCP 53 (resolver)
  -> HTTPS TCP 443 (receiver gateway/proxy)

Receiver:
  Ingress from approved sender namespace/Pod identity
```

### Checklist

1. Test DNS resolution from the sender network namespace.
2. Check TCP connect and TLS handshake to the exact receiver host.
3. Audit source egress and receiver ingress `NetworkPolicy` objects.
4. Audit cloud firewalls, VPC peering, VPNs, NAT gateways, and outbound proxies.
5. Check gateway listeners, ingress rules, and Service endpoints.
6. Check CNI flow logs for dropped egress packets.

**Zero receiver access logs during an outage** points to network/proxy drops or sender-side stalls (verify logging works too). Never open wide `0.0.0.0/0:443` egress merely to reach one hostname.

## 47. Sender CPU/RAM/WAL: When Prometheus Itself Is the Bottleneck

```promql
process_resident_memory_bytes

rate(process_cpu_seconds_total[5m])

prometheus_tsdb_head_series

prometheus_tsdb_wal_storage_size_bytes

prometheus_remote_storage_shards
```

### Diagnostic Clues

- Heavy series churn → bloats remote-write series ref caches and queue RAM.
- Heavy queries/rules → starves CPU from scraping, WAL readers, and senders.
- OOMKills/restarts → resets queue progress and forces costly metadata cache rebuilds.
- Disk I/O / compaction lag → slows WAL reads alongside local TSDB appends.
- File descriptor/socket caps → drops or throttles outbound HTTP pools.
- Multiple remote destinations compete for host CPU/RAM/network despite separate queues.

**Check receiver headroom simultaneously.** Elevated sender RSS frequently reflects giant retry buffers caused by failing receivers rather than pure sender flaws.

## 48. Validate Receiver Responses at the True Layer, Not Just HTTP Codes

| Verification layer | What it proves | Trust ceiling |
| --- | --- | --- |
| TCP connect | Network path reaches port | Does not prove valid HTTP |
| TLS handshake | Cert trust and encryption work | Does not prove auth scope |
| HTTP 2xx | Request cleared gateway/API validation | Does not guarantee queryability |
| Remote Write 2.0 written counts | Entities accepted per header contract | Depends on spec compliance |
| Receiver ingest counters | Samples/histograms accepted/rejected per tenant | Does not guarantee query visibility |
| Canary query | Fresh sample readable on read path | Proves canary visibility, not every series |
| Full coverage audit | Expected vs actual series/labels match | Confirms full contract integrity |

Reliable pipelines monitor **positive proof** across sender, ingest, and query tiers alongside **negative alerts** if any tier drops out completely.

## 49. One Failing Queue vs System-Wide Failure

With two destinations:

```yaml
remote_write:
  - name: primary
    url: https://primary.example.invalid/api/v1/push
  - name: archive
    url: https://archive.example.invalid/api/v1/push
```

Inspect individually:

```promql
prometheus_remote_storage_samples_pending

time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

If solely `archive` lags, never mirror `queue_config` blindly across both—check `archive` quotas, SLAs, and network routes. If both `primary` and `archive` stall alongside sender CPU throttling, inspect shared host bottlenecks, `NetworkPolicy`, or DNS.

**Never `sum` sent timestamps across queues.** Keep timestamp gauges isolated per destination; taking fleet `max` hides the slowest lagging destination.

## 50. Alerting Principles: Lag, Pending, Errors, and No-Data

No single alert catches every failure mode:

- **Backlog:** pending queues staying elevated continuously.
- **Sender lag:** shipped timestamps falling behind incoming WAL samples.
- **Non-recoverable drops/failures:** immediate data-loss exposure.
- **Receiver 429/5xx:** downstream congestion or outage.
- **Remote visibility lag:** canary freshness breaching read SLOs.
- **No Data:** queue metrics or self-scrapes **disappearing entirely**.

### Illustrative Severity Tiers

| Tier | Illustrative condition | Response |
| --- | --- | --- |
| Info | Pending spikes under 1m and self-drains | Observe |
| Warning | Sent age > 2m while active input continues | Triage queue/backend |
| Critical | Sent age > 15m or climbing non-recoverable drops | Page owner / RPO response |
| Urgent | Approaching WAL truncation window or total remote outage | Major incident + recovery plan |

Thresholds are **strictly illustrative**—tune to scrape cadence, network RTT, tenant SLOs, WAL behavior, and business criticality. Avoid firing bare `sent-age` alerts on genuinely idle clusters.

## 51. Sample Alerting Rules for Remote Write Stalls

```yaml
groups:
  - name: remote-write-health
    interval: 1m
    rules:
      - alert: PrometheusRemoteWriteSamplesFailed
        expr: |
          increase(prometheus_remote_storage_samples_failed_total[5m]) > 0
        for: 2m
        labels:
          severity: critical
          team: observability
        annotations:
          summary: "Remote Write encountering non-recoverable sample failures"

      - alert: PrometheusRemoteWriteSamplesRetried
        expr: |
          rate(prometheus_remote_storage_samples_retried_total[5m]) > 100
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Sustained high Remote Write retry rate"

      - alert: PrometheusRemoteWriteSentSampleLag
        expr: |
          (
            time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
          ) > 300
          and on (instance, remote_name, url)
          (
            rate(prometheus_remote_storage_samples_in_total[5m]) > 0
          )
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Remote Write lagging >5m during active sample input"
```

### Deployment Prerequisites

- Verify exact metric and label names (`instance, remote_name, url`) on your running Prometheus binary, adjusting `on(...)` to match real series identity rather than global sums.
- Since `url` can expose internal addresses, prefer sanitized `remote_name` in annotations without leaking secrets.
- `sent_sample_lag` can trigger on stale input timestamps despite live traffic; cross-check source clocks and canaries.
- Pair `samples_failed_total` with dropped-sample and receiver alerts to cover silent drops.
- **An OOMing Prometheus cannot evaluate its own alerts**—export self-metrics to an **independent** monitor for reliable paging.

### Rule Validation

```bash
promtool check rules remote-write-health.rules.yml
```

Run in a **lab/staging repo** holding rule files; no live production edits required.

## 52. Guarding Against Sender "No Data"

Queue metrics vanishing from instant vectors never mean `pending=0`. On an **independent monitor** scraping target Prometheus instances:

```promql
# Primary Prometheus scraped yet failing:
up{job="prometheus-main"} == 0

# Zero up series present for the job:
absent(up{job="prometheus-main"})
```

`absent(up{job="prometheus-main"})` triggers only when **the entire selector disappears**, missing individual dead HA replicas. Catch per-replica losses with an expected inventory:

```promql
monitoring_expected_prometheus_instance
  unless on (cluster, instance)
up{job="prometheus-main"}
```

**Keep expected inventories wholly decoupled from the failing discovery pipeline**—and add a watchdog alert if the inventory generator metric itself goes stale.

## 53. Incident Severity by RPO and Business Criticality

Remote Write outages hit two distinct tiers:

1. **Local operational monitoring** can keep running intact if Prometheus Server retains TSDB and rules.
2. **Global querying and long-term history** turn stale immediately and suffer permanent gaps once WAL truncates.

### Example Severity Rubric

| State | Impact | Incident handling |
| --- | --- | --- |
| Sender lag <2m, drains rapidly | Brief global panel delay | Warning / monitor |
| Lag >15m, remote freshness SLO missed | Stale cross-cluster observability | High-priority investigation |
| Non-recoverable drops or nearing WAL limit | Permanent RPO data loss | Critical incident |
| Local Prometheus down + remote stale | Complete edge and central blindness | Immediate page + watchdog |
| Archive destination slow while primary healthy | Historical/DR delay | Manage per archive SLO cleanly |

**Separate Remote Write lag from live application outages.** Even while user traffic flows fine, losing observability blinds incident detection and breaches telemetry retention commitments.

## 54. First-15-Minutes Triage Sequence: Preserve Continuity and Evidence

```text
00–02 min: Scope affected remote destinations, replicas, and tenants.
02–04 min: Verify local metric freshness and Prometheus process health.
04–06 min: Capture pending, highest-sent lag, sent/retried/failed/dropped rates.
06–08 min: Audit HTTP codes, network/TLS logs, receiver logs, and quotas.
08–10 min: Compare receiver ingest accepted/rejected vs remote canary query.
10–12 min: Estimate drain feasibility and RPO risk window.
12–15 min: Pick targeted mitigations + owner with explicit stop/rollback rules.
```

Timings illustrate **role coordination**, not a promise complex outages finish in 15 minutes. If **local monitoring is dying or OOMing**, stabilize monitoring safety first rather than mechanically finishing checklists.

### Incident Note Template

```text
Impact:
  Remote destination=primary, clusters=lab-a/lab-b
  Global query freshness lag 18m; local metrics fresh

Evidence:
  Pending rising; sender retry/5xx spike at 10:02 UTC
  Gateway 503 -> receiver ingester pods unavailable
  Receiver query canary age=20m

Mitigation:
  Restore receiver capacity; keep sender queue config unchanged
  Verify accepted rate > input rate and backlog decreasing

Risk:
  WAL window and data gap; assess RPO from oldest unsent sample

Done:
  Receiver canary age <SLO; pending recovers; no new 5xx
```

## 55. Rollback Gates Post Queue Tuning: Track Throughput and Memory Together

Promote a canary bump like `max_shards: 20 → 30` only when:

- Receiver accepted / useful sent samples/s climbs **sustainably**.
- Receiver 429/5xx and p95 latency stay comfortably inside budget.
- Sender RSS, container memory, and CPU retain clear headroom.
- Pending count and queue age **decline** (not merely higher HTTP churn).
- Remote canary query freshness improves.
- Sibling destinations suffer zero collateral regression.

### Stop Conditions

If receiver 503s spike, sender nears OOM, dropped samples climb, or queue age worsens → **roll back immediately to the approved revision** and tackle the receiver bottleneck.

**Config validation passing `max_shards` never proves tuning succeeded.** Real throughput and receiver stability decide.

## 56. Runbook A — Receiver Returns 429 and Backlog Climbs

**Symptom:** `samples_pending` and `samples_retried_total` (or failed/dropped depending on sender settings) rise while gateway logs record HTTP 429.

### Isolate and Remediate

1. Pin the exact affected tenant and remote destination—never aggregate across URLs.
2. Check `retry_on_http_429`, Prometheus version, and `Retry-After` responses.
3. Compare sender input samples/s against receiver tenant quotas and accepted samples/s.
4. Separate **rate limits** from **concurrency limits**.
5. Compare actual/desired/max shards against receiver CPU and ingester queues.
6. Audit recent deployments adding metric families, shorter scrape intervals, or dynamic labels.
7. Track `time()-highest_sent_timestamp` and backlog slope.
8. Check drain feasibility: can receiver sustainable throughput beat input?
9. If not, approve reducing input, filtering noisy labels, or raising receiver quotas/capacity.
10. Never raise `max_shards` while overload drives 429s.
11. Confirm post-fix that 429s fall, sent rates climb, and pending/age drain smoothly.
12. Query remote canaries confirming true **query visibility**, not just gateway 2xx.

### Avoid

Never disable global rate limiting or force endless 429 retries blindly—an unchecked noisy sender can knock over shared receivers for every tenant.

## 57. Runbook B — 503/504 or Remote Timeouts Under Load

**Symptom:** `prometheus_remote_storage_samples_retried_total` climbs; sender logs `503`, `504`, or `context deadline exceeded`.

### Trace the Request

1. Record sender endpoint, affected `remote_name`, and correlation/request IDs.
2. Verify DNS, TCP, and TLS on the sender confirming requests **actually reach the gateway**.
3. At the gateway, separate downstream vs upstream status codes.
4. Check upstream receiver Pod readiness, connection pools, and body limits.
5. Inside receivers, check ingestion queues, CPU/RSS, replicas, and disk health.
6. Compare accepted rates against offered load looking for plateaus.
7. Check whether sender `remote_timeout` sits unrealistically below receiver p95.
8. Check packet drops, proxy timeouts, and recent ingress/mesh edits.
9. Restore receiver/gateway capacity before increasing sender concurrency.
10. Verify retries/5xx drop, backlogs drain, and remote canaries stay fresh.

### Pinpoint Responsibility

Gateway 503 reporting zero healthy upstreams points to **routing/receiver availability**. DNS timeouts with empty gateway logs point to **sender egress/networking**. Clean receiver writes paired with slow remote queries point to **read-path/storage bottlenecks**.

## 58. Runbook C — Stalled WAL Reader Leaving Pending Deceptively Low

**Symptom:** local TSDB keeps appending, remote highest-sent timestamp freezes, while `samples_pending` stays tiny or oscillates oddly.

### Checklist

1. Confirm sender process health and active self-scraping.
2. Confirm the `remote_write` destination sits inside live runtime config.
3. Check last config reload status and queue-manager startup/shutdown logs.
4. Check WAL read errors, checkpoint/truncation issues, and disk I/O/permissions.
5. Check whether one full shard queue or reshard operation blocked WAL reads.
6. Check whether `samples_in_total` actually increments alongside sent/retry rates.
7. Audit `write_relabel` and dropped counters.
8. Check sender CPU, RAM, OOMKills, and FD/socket exhaustion.
9. If config halted the queue, fix source-of-truth rather than blind restarts.
10. Post-recovery, document backlog RPO gaps and verify remote canary queries.

### Caution

Because Remote Write architecture stalls WAL readers behind saturated queues, **`samples_pending == 0` never proves WAL reads kept up**. Never wipe WAL to make graphs look clean.

## 59. Runbook D — HTTP 400/415 and Invalid Samples

**Symptom:** sender non-recoverable failures spike while receivers report malformed protobuf, duplicates/out-of-order, unsupported encoding, or unsupported native histograms.

### Layered Investigation

1. Verify exact Remote Write path (never mix up `/api/v1/write` and OTLP).
2. Check sender `protobuf_message` against receiver v1/v2 support.
3. Inspect `Content-Type`, Snappy compression, and proxy header/body rewrites via sanitized logs.
4. On 415, verify protocol negotiation and compression compatibility.
5. On 400, inspect receiver logs for tenant, metric, timestamp, and exact error reason.
6. Verify NTP/clock sync across sources, senders, and receivers alongside sample ages.
7. Check HA replica label collisions and duplicate timestamps.
8. Check invalid label formatting, label count/length caps, and unsupported metric types.
9. On partial writes, compare receiver accepted/rejected counts and v2 written headers where supported.
10. Fix upstream instrumentation, series identity, or protocol version rather than infinite-retrying 400 batches.
11. Add staging regression tests reproducing the failure.
12. Confirm post-fix that non-recoverable failures stop climbing and canaries query cleanly.

**Never disable timestamp checks or loosen schemas indiscriminately** just to silence 400s—admitting corrupt samples breaks PromQL and alerts platform-wide.

## 60. Runbook E — HTTP 2xx, Healthy Sender, Yet Remote Grafana Shows No Data

**Symptom:** normal sent rates, tiny error counts, fresh local queries, yet remote Grafana panels turn blank or stale.

### Separate Four Causes

1. **Sender filter:** `write_relabel_configs`, `sample_age_limit`, per-series drops.
2. **Tenant mismatch:** sender writes Tenant A while Grafana reads Tenant B.
3. **Receiver read lag:** async indexing, caching, or read-path delays post-ACK.
4. **Query mismatch:** renamed metrics, altered external labels, wrong time ranges, or histogram type shifts.

### Steps

1. Pick one canary metric/cluster/source with stable identity.
2. Query locally recording exact value and timestamp.
3. Confirm `write_relabel_configs` preserves that canary.
4. Reconcile tenant routing across sender, gateway, and receiver.
5. Inspect receiver accepted/rejected ingestion counters for that tenant.
6. Query the remote backend API **directly**, bypassing Grafana first.
7. If direct remote queries succeed while Grafana fails, audit datasource UID, auth, variables, and caches.
8. If direct remote queries fail too, debug backend indexing, storage, and read consistency.
9. Never touch queue tuning while senders ship cleanly—fix the read/tenant layer.

**HTTP 2xx never guarantees remote query visibility**, especially under async ingestion architectures.

## 61. Runbook F — HA Replicas Suffering Duplicate / Out-of-Order Rejections

**Symptom:** receivers log duplicate sample timestamps, OOO errors, or rejected series right after adding a Prometheus replica.

### Audit Steps

1. Inspect live `global.external_labels` on each replica.
2. Verify distinct `replica` values matching backend HA dedup label expectations.
3. Verify consistent `cluster`/`tenant` labels unstripped by `write_relabel_configs`.
4. Confirm whether two replicas intentionally scrape **one HA target** or mistakenly collapse two distinct sources into one labelset.
5. Compare sender clocks, exporter `honor_timestamps`, and restart schedules.
6. Verify backend ingestion protocol supports HA replica dedup as configured.
7. Align Thanos/Mimir/backend dedup rules per vendor version.
8. Validate in a two-replica lab cluster using canary series.
9. Apply reviewed external-label fixes strictly per identity/tenant contracts.
10. Confirm rejections clear and global queries avoid double-counting.

### Avoid

Never enable broad OOO ingestion or strip all `replica` labels merely to silence 400 errors—that corrupts data and hides duplicate writes.

## 62. Runbook G — Specific Metric Families Vanish Remotely After Write Relabeling

**Symptom:** remote queues stay healthy and system metrics query fine while specific SLIs or rule outputs vanish remotely.

### Steps

1. Query a local sample belonging to the missing family.
2. Inspect loaded `write_relabel_configs` in active runtime config.
3. Compare metric name, `external_labels`, and source labels pre/post-relabeling.
4. Check `samples_dropped_total` split by `reason` on your Prometheus release.
5. Query an unfiltered remote metric family to confirm end-to-end transport remains intact.
6. Audit remote datasource tenant and PromQL selectors.
7. If a newly introduced `cluster` filter dropped rows, update regex/label contracts with unit tests.
8. Canary in staging verifying expected families ship while unwanted ones drop.
9. After fixing, **fresh samples** resume shipping while previously dropped history will not auto-backfill.
10. Record the data gap and notify dashboard/alert owners.

**Separate intentional policy drops from receiver outages**—though a misconfigured policy remains a visibility incident.

## 63. Runbook H — Receiver Disk/Ingester Saturation After Cardinality Surge

**Symptom:** receiver 429/5xx rise alongside active series and memory right after OTel attribute promotion or dynamic exporter labels.

### Action Plan

1. Measure receiver per-tenant series, chunks, WAL, ingest rates, and disk headroom.
2. Compare sender `prometheus_tsdb_head_series`, series created/s, and scraped samples.
3. Spot new dynamic labels (`request_id`, `user_id`, Pod UID, raw paths).
4. Inspect histogram bucket counts, native histograms, and exemplar overhead.
5. Review receiver rate/series quotas and node scaling paths.
6. Prioritize fixing **cardinality at source** via SDK views, OTel Collector transforms, or scoped metric relabeling.
7. Protect sibling tenants during recovery with approved quota/capacity controls.
8. Never bump sender concurrency while receivers return 503.
9. Verify accepted rates exceed offered input during catch-up until pending drains and visibility recovers.
10. Never wipe receiver WAL/storage to "free space" outside approved DR procedures.

### Separate Two Distinct Surges

Samples/s jumping 3× with flat active series indicates higher scrape frequency or traffic. Active series jumping 100× on flat samples/s indicates a **label explosion** requiring cardinality fixes.

## 64. Runbook I — TLS / Network Policies Time Out Every Remote Endpoint

**Symptom:** immediately after firewall, CNI, or cert updates, multiple remote destinations fail simultaneously with `context deadline exceeded`, TLS errors, or `no such host`.

### Investigation Steps

1. Timestamp recent `NetworkPolicy`, proxy, and certificate changes.
2. Verify local Prometheus self-scraping and container network namespace health.
3. Test DNS resolution ensuring UDP/TCP 53 flows cleanly.
4. Confirm TCP 443 reaches the right gateway/proxy route.
5. Verify rotated TLS SNI, SANs, CA bundles, and client certs match.
6. Check whether outbound proxies cap body sizes or block HTTP/2 / protobuf headers.
7. Check receiver gateway logs for incoming sender connections.
8. Audit CNI flow logs, cloud security groups, and VPC routes.
9. Restore minimal explicit allowlists/cert chains rather than opening broad Internet egress.
10. Measure backlog drain and document RPO/data gaps post-recovery.

**HTTP 401/403 after TLS handshake proves network connectivity succeeded**—pivot immediately to auth/tenant fixes instead of opening extra firewall ports.

## 65. Runbook J — Remote Write 2.0 Fails to Ingest Properly Post-Upgrade

**Symptom:** switching `protobuf_message` to v2 returns 200 or 415, yet remote metrics disappear or native histograms go missing.

### Sequence

1. Record exact sender/receiver versions, image digests, and protocol flags.
2. Confirm whether receivers genuinely implement `io.prometheus.write.v2.Request`.
3. Inspect sanitized `Content-Type`, `Content-Encoding`, and `X-Prometheus-Remote-Write-*` headers.
4. On 415, consult receiver docs and downgrade `protobuf_message` to compatible protocols.
5. On 200 missing written-count headers, inspect v2 spec compatibility warnings.
6. Verify receiver accepted counters rather than trusting 2xx blindly.
7. Canary-test classic samples, histogram samples, exemplars, and metadata individually.
8. If receivers lack full v2 support, roll back sender `protobuf_message` cleanly to approved v1.
9. Validate resend/retry behavior in staging before re-attempting rollout.
10. Document partial writes/data gaps and verify global queries end-to-end.

**Never turn on v2 solely because your upgraded Prometheus sender lists the option.** Require confirmed receiver compatibility and staged end-to-end validation while v2 evolves.

## 66. Lab A — Read Metrics Tables to Isolate Failure Domains

**Setup:** hypothetical data across lab Prometheus senders/remotes (no live load sent).

| Case | Local sample freshness | Pending | Sent age | HTTP | Receiver query |
| --- | --- | ---: | ---: | --- | --- |
| A | 20s | 0 | 15m | No new requests | Missing |
| B | 10s | 500k | 12m | Rising 429s | Stale |
| C | 12s | 0 | 10s | 2xx | Missing canary |
| D | No series | 0 | 5m | No new requests | Missing |

### Questions

1. Which case points toward receiver quotas?
2. Which case needs sender config/WAL/queue checks rather than receiver checks?
3. Which case points to remote visibility, `write_relabel`, or tenant mismatch?
4. Which case should NOT begin debugging at `remote_write`?

### Answers and Explanations

- **B:** receiver/gateway returns 429s—audit quotas/capacity and retry settings rather than raising shards blindly.
- **A:** local samples stay fresh while queues transmit nothing—check `remote_write` config, `write_relabel_configs`, WAL reader, and sender errors.
- **C:** fast 2xx shipping yet invisible canary—check sender filtering, tenant routing, backend indexing, and query frontend.
- **D:** local data missing completely—debug scraping, SD, TSDB, and instrumentation first.

**No single row gives 100% certainty** without pairing logs, loaded configs, and identity checks.

## 67. Lab B — Computing Lag Without Being Fooled by Idle Clusters

Given:

```text
now                 = 12:00:00
highest enqueued    = 11:59:00
highest sent        = 11:55:00
source last emitted = 11:59:30
```

### Math

```text
Queue timestamp gap            = 4 minutes
Sender highest-sent sample age = 5 minutes
```

Both rise while sources emit actively ⇒ **real sender backlog/lag**. Conversely, if sources stopped emitting at `10:00:00` because no targets were active, a 2-hour highest-sent age **does not prove a backlog**.

### Queries

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds

clamp_min(
  prometheus_remote_storage_queue_highest_timestamp_seconds
  -
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
  0
)
```

### Acceptance Criterion

Charts annotate **active vs idle input** alongside missing-series guards, never paging red on idle fleets solely from `highest_sent` age.

## 68. Lab C — Estimating Drain Time After Receiver Recovery

### Inputs

```text
Sender continuously generates: 25,000 samples/s
Receiver sustainable drain rate: 40,000 samples/s
Estimated backlog:               9,000,000 samples
```

### Calculation

\[
T=\frac{9{,}000{,}000}{40{,}000-25{,}000}
=600\ \mathrm{s}=10\ \mathrm{minutes}
\]

If receivers recover to only `20,000/s`, then `μ < λ`: backlogs **keep expanding** instead of draining.

### Tuning Question

Should you bump `max_shards` if the 40,000/s receiver ceiling comes from maxed-out CPU/quotas?

**Answer:** No. Added shards never expand backend sustainable capacity. Only step concurrency up gradually under canary if receivers retain clear headroom while sender concurrency caps throughput.

### Live Verification

Confirm **accepted sent/s** > **new input/s**, shrinking pending and queue age, and zero new drops.

## 69. Lab D — Comparing Two 429 Retry Configurations

Assume an authorized staging receiver returns controlled 429s:

| Config | Expected outcome |
| --- | --- |
| `retry_on_http_429: false` | Skips 429 retries; logs non-recoverable failures/drops per implementation |
| `retry_on_http_429: true` | Retries 429s; grows queue/WAL backlog, raising RPO risk under long overload |

### Scenario

```text
Sender offers:   60k samples/s
Receiver quota:  30k samples/s
After 10m overload:
  theoretical deficit = 30k/s * 600s
                      = 18 million samples
```

### Question

Why not simply enable retries and enlarge queue capacity to avoid losing data?

**Answer:** Whenever sustained input beats receiver quotas, backlogs grow without bound. Retries merely defer data loss without adding throughput, while oversized buffers burn RAM toward OOM. Either raise receiver quotas/capacity, cut emitted samples, or shard traffic properly.

### Acceptance Criterion

Verify version-specific failed/retried/dropped counters alongside receiver accepted quotas, pending gauges, and remote canaries rather than reading HTTP 429 counts in isolation.

## 70. Lab E — HTTP 2xx While Remote Data Stays Invisible

### Four Scenarios

```text
S1: Sender write_relabel_configs drops the canary.
S2: Sender writes tenant "lab-a"; query datasource reads "lab-b".
S3: Receiver accepts canary; async indexing lags by 2 minutes.
S4: Remote backend holds canary; Grafana filters wrong cluster.
```

### Verification Path

1. Query canary on local Prometheus noting value, timestamp, and labels.
2. Audit `write_relabel_configs` verifying the metric survives.
3. Check sender sent/dropped counters and HTTP status.
4. Query the receiver directly under exact tenant identity over a sufficient time range.
5. If direct remote reads return empty, audit backend ingestion/index/storage metrics.
6. If direct reads return data, fix Grafana datasource UID, permissions, or variables.

### Summary Table

| Case | Failure domain | Key evidence |
| --- | --- | --- |
| S1 | Sender config/policy | Dropped counter/rule + local family present |
| S2 | Auth / tenant routing | Write tenant differs from read tenant |
| S3 | Receiver read / index path | Accepted earlier, visible later |
| S4 | Grafana query layer | Direct remote query already has data |

**Takeaway:** "HTTP 2xx yet remote empty" rarely proves lost receiver writes—verify tenants and exact series identities first.

## 71. Lab F — Distinguishing HA Out-of-Order Errors from Protocol Bugs

### Synthetic Inputs

```text
Prometheus replica-0:
  external_labels: cluster=lab-a, replica=0
  sample: http_requests_total{job=orders} @12:00 = 100

Prometheus replica-1:
  external_labels: cluster=lab-a, replica=1
  sample: http_requests_total{job=orders} @12:00 = 101

Receiver expects two replica streams for HA dedup.
```

### Mutation Test

Test **strictly in staging** dropping `replica` pre-send:

```yaml
write_relabel_configs:
  - action: labeldrop
    regex: replica
```

Both samples now collapse onto identical `cluster=lab-a, job=orders` and timestamp with differing values → receiver throws duplicate/OOO rejections or mixes streams.

### Acceptance Steps

- Restore intact identity contracts.
- Confirm receiver rejection errors subside.
- Verify backend HA dedup works cleanly on global queries.
- Add CI checks blocking accidental `replica` drops in `write_relabel_configs`.

**Never run this `labeldrop` test in production**—it serves purely as a controlled educational mutation.

## 72. Lab G — End-to-End Canary and Idle Sender Checks

### Setup

In staging, emit a synthetic gauge holding **current Unix event seconds** updated every 15s:

```text
monitoring_remote_write_event_timestamp_seconds{
  source="lab-canary",
  cluster="lab-a"
} <current-unix-seconds>
```

### Checkpoints

| Checkpoint | Query / check | Pass target |
| --- | --- | --- |
| Local Prometheus | `time()-metric_value` | `<30s` |
| Sender HTTP | Advancing sent samples, steady queue age | Zero rising lag |
| Receiver | Tenant accepted/rejected counters | Clean accepts |
| Remote query | `time()-metric_value` | `<60s` |
| Grafana | Query matching remote datasource | Fresh curves |

Thresholds are strictly **illustrative**.

### No-Data Test

In staging, stop the authorized **test canary generator**; sample updates halt and age out past lookback. Confirm dashboards transition cleanly to **Stale/No Data** rather than faking green status from old values.

### Idle Source Guard

Never measure `remote_write` freshness via an app that stops emitting metrics when idle. Canaries must **emit steadily**, monitored by an independent watchdog.

## 73. Lab H — Recovery Workflow and RPO Recording After Receiver Outages

**Run strictly against dedicated staging/lab receivers**, never breaking shared production backends.

### Preparation

- Baseline local sample rates, receiver accepted rates, pending counts, and canary age.
- Staging receiver configured to simulate brief controlled 5xx faults.
- Clear RPO budget, observation window, and rollback procedure.
- Independent monitoring if senders might face stress.

### Execution

1. Record UTC `T0` at outage start.
2. Trigger brief controlled receiver unavailability **safely inside budget**.
3. Track sender retries, pending queues, and highest-sent age.
4. Do NOT wipe WAL or bounce senders.
5. Restore receiver at recorded UTC `T1`.
6. Measure sent rates, accepted rates, pending drain slope, and remote canary age.
7. Wait until queues drain and canary freshness meets SLO.
8. Audit remote query timestamps across `[T0, T1]` against local TSDB.
9. Log any data gaps or partial errors honestly without trusting Grafana line interpolation to hide holes.
10. Archive the lab report with sender/receiver versions, sanitized logs, metric snapshots, and rollback notes.

### Completion Criteria

```text
RESULT=RECOVERED_WITH_VERIFIED_DATA
  - Receiver accepted new samples
  - Remote query canary fresh under right tenant
  - Sender queue drained with zero new non-recoverable drops
  - Data gaps explicitly evaluated
```

**Never promise zero loss merely because `pending` returned to 0**—pending also clears via age drops or WAL truncation. Verify accepted counts, drop counters, and query coverage directly.

## 74. Comprehension Quiz (30 Questions with Answers)

### Question 1 — Local Prometheus Has Data, Remote Grafana Is Empty: Is Receiver Definitely Broken?

**Answer:** No. Samples might stall pre-queue, drop in `write_relabel`, fail DNS/TLS/auth/protocol, fail receiver ingestion/indexing, or hit tenant/selector mismatches. Trace every boundary.

### Question 2 — Does `samples_pending=0` Prove Zero Backlog Remains?

**Answer:** No. That gauge reflects shard queues only, missing unread WAL backlogs, disabled queues, halted inputs, or stale self-metrics.

### Question 3 — Does Climbing `highest-sent age` While Idle Mean an Outage?

**Answer:** Not automatically. Idle sources stop advancing timestamps. Separate idle fleets from stalled shipping via heartbeats and input checks.

### Question 4 — What Happens When One Shard Queue Fills?

**Answer:** Per Remote Write design, it blocks WAL reading for that destination's queue manager even while sibling shards have headroom.

### Question 5 — Does Prometheus Always Retry HTTP 429?

**Answer:** No. `retry_on_http_429` behavior varies by config and Prometheus version (optional per spec). Verify quotas and RPO before enabling retries.

### Question 6 — How Do 503 and 429 Differ?

**Answer:** 503 typically signals availability/gateway/ingester failures; 429 signals rate/quota throttling. Both can arise during overloads yet demand verifying exact causes in logs/metrics.

### Question 7 — Should HTTP 403 Be Fixed by Increasing `max_shards`?

**Answer:** No. `403` reflects authorization/tenant/gateway rules—fix credentials, scopes, or headers, never concurrency.

### Question 8 — What Should You Check on HTTP 415?

**Answer:** `Content-Type`, compression, protobuf schema/Remote Write version compatibility—never test endpoints with JSON POSTs.

### Question 9 — Which Path Hosts Prometheus's Own Remote Write Receiver?

**Answer:** `POST /api/v1/write` when `--web.enable-remote-write-receiver` is active (distinct from OTLP paths).

### Question 10 — Is Prometheus's Built-In Receiver Meant for Large-Scale Push Ingestion?

**Answer:** No. Prometheus docs explicitly recommend against using it to replace large-scale scraping; choose purpose-built backends for heavy push loads.

### Question 11 — How Do `samples_failed_total` and `samples_retried_total` Differ?

**Answer:** Failed typically counts **non-recoverable** send errors, whereas retried counts **retried** errors. Check metric help text on your exact version.

### Question 12 — Does `samples_dropped_total` Always Mean Receiver Rejection?

**Answer:** Not necessarily. Drops happen sender-side from `write_relabel_configs`, `sample_age_limit`, or unknown refs; check `reason` labels and loaded config.

### Question 13 — Does WAL Hold Backlogs Forever If Disk Is Huge?

**Answer:** No. WAL truncation/compaction cycles eventually drop unshipped backlog in prolonged outages (tuning docs note ~2h practical ranges per implementation, not a hard SLA).

### Question 14 — What Does `sample_age_limit: 30m` Change?

**Answer:** Samples aging past 30m inside queues drop unshipped rather than hitting the wire—a strict RPO data policy trade-off.

### Question 15 — Does Raising `max_shards` Lift Receiver Quotas from 30k/s to 60k/s?

**Answer:** No. Higher parallelism helps only when sender concurrency bottlenecks against idle receiver capacity.

### Question 16 — What Happens If `capacity` Jumps 10× With Unchanged Shards?

**Answer:** Every shard allocates larger buffers → higher sender RAM usage and longer resharding without boosting backend throughput. Size carefully within RAM headroom.

### Question 17 — What Fails When `max_samples_per_send` Is Oversized?

**Answer:** HTTP 413 body limits, timeouts, receiver CPU spikes, wider partial-write failures, and memory spikes. Canary-test batch edits cleanly.

### Question 18 — Input 50k/s vs Receiver 40k/s: How Fast Does Backlog Grow?

**Answer:** Roughly +10k samples/s assuming steady rates and no drops.

### Question 19 — 12M Backlog, 50k/s Input, 70k/s Send Rate: Drain Time?

**Answer:** `12,000,000 / (70,000 − 50,000) = 600s = 10 minutes`, assuming steady rates.

### Question 20 — Sender Reports 200 Yet Remote Queries Are Empty: First Checks?

**Answer:** Check local canary presence, `write_relabel_configs`, sender vs receiver tenant IDs, and direct remote queries. 200 never proves query visibility.

### Question 21 — Do Remote Write v1 and v2 Share Identical Protobuf Payloads?

**Answer:** No. v1 uses `prometheus.WriteRequest`; v2 uses `io.prometheus.write.v2.Request`, adding written-count headers and new metadata/histogram semantics requiring receiver support.

### Question 22 — With Remote Write 2.0 Partial Writes, What Does 2xx Mean?

**Answer:** Under compliant receivers, 2xx confirms protocol acceptance/writes; async `202` and indexing lag can still delay queryability, so verify written-count headers and remote canaries.

### Question 23 — Risk When HA Replicas Share Identical Labels/Timestamps with Differing Values?

**Answer:** Duplicate/OOO rejections, identity collisions, or double-counting. Enforce distinct `cluster`/`replica` labels matching backend HA dedup contracts.

### Question 24 — Why Can `write_relabel_configs` Drop Metrics Still Queryable Locally?

**Answer:** Write relabeling runs strictly outbound after `external_labels`, leaving local TSDB untouched. Misconfigured keep/drop logic breaks remote visibility alone.

### Question 25 — DNS Timeouts on Sender with Zero Receiver Logs: Investigate Where First?

**Answer:** Sender DNS, egress, NetworkPolicy, firewalls, and proxy paths (while confirming receiver logging works)—no evidence yet implicates receiver app logic.

### Question 26 — Pending Climbs, 429 Fires, Input Exceeds Quota: Does Enabling Retry Fix It?

**Answer:** No. Backlogs continue climbing whenever sustainable accepted throughput sits below offered load; cut input volume or raise capacity/quotas cleanly.

### Question 27 — How Do Prometheus Agent and Server Differ During Investigations?

**Answer:** Agent Mode scrapes and forwards without full local TSDB querying/rules; rely on agent metrics, downstream receivers, and external canaries rather than local PromQL.

### Question 28 — Receiver Tenant A Returns 2xx While Grafana Tenant B Reads Empty: Data Loss?

**Answer:** Unproven—most likely tenant routing mismatch. Reconcile write auth vs read datasource tenant without relaxing isolation.

### Question 29 — Pending Hits 0 Post-Outage: Close the Incident?

**Answer:** Not yet. Check failed/dropped counters, WAL truncation risk, and remote query coverage/freshness—pending also hits 0 by dropping data.

### Question 30 — What Defines Complete `remote_write` Recovery?

**Answer:** Local sender healthy; receiver HTTP accepts cleanly with error/drop rates at baseline; pending and highest-sent lag within SLO; remote canary queries match exact tenant/name/labels/timestamps; gaps/RPO quantified and evidence archived.

## 75. `remote_write` Backlog Investigation Acceptance Checklist (80 Points)

### A. Scope and Data Sources

1. Identified whether sender runs Prometheus server or Agent Mode?
2. Recorded sender version/build and remote receiver vendor/version?
3. Separated Remote Write from Remote Read, scraping, OTLP, and federation?
4. Listed all active `remote_write` destinations and owners?
5. Matched destination URLs/routes/tenants cleanly without exposing tokens?
6. Isolated affected `cluster/replica/remote_name` individually?
7. Recorded UTC incident onset and last-known-good timestamp?
8. Verified local Prometheus `/-/ready` and process health?
9. Verified fresh local TSDB samples for the affected metric family?
10. Refrained from treating `up=1` alone as proof all application metrics exist?
11. Checked actual local append rates and active series counts?
12. Maintained independent expected inventories or canary heartbeats?

### B. Sender Queues, WAL, and Metrics

13. Confirmed `prometheus_remote_storage_samples_pending` exists on live binary?
14. Tracked pending per destination/replica instead of summing carelessly?
15. Checked `queue_highest_sent_timestamp_seconds` per queue?
16. Checked `queue_highest_timestamp_seconds` or WAL reader progress?
17. Computed timestamp gaps and last-sent ages matching exact labelsets?
18. Separated genuinely idle sources from stalled senders?
19. Recognized `highest_sent == 0` means nothing has shipped yet?
20. Compared `samples_in/s` vs `sent/s` over meaningful multi-minute windows?
21. Separated `retried` samples from non-recoverable `failed` samples?
22. Audited `samples_dropped_total` across every `reason`?
23. Audited `write_relabel_configs` and `external_labels`?
24. Audited `sample_age_limit` and potential age-based drops?
25. Checked full shard queues and WAL reader stalls?
26. Audited WAL read/checkpoint/truncation errors and disk headroom?
27. Checked sender OOMs, restarts, CPU throttling, FD caps, and NIC saturation?
28. Verified config reload success and active queue manager state?
29. Distinguished in-shard pending gauges from total unread WAL backlogs?
30. Quantified WAL truncation horizon when receiver outages stretch?

### C. HTTP, Security, and Protocols

31. Inspected HTTP status codes, timeouts, and latencies per destination?
32. Tested DNS resolution from sender namespace/network paths?
33. Audited TCP routes, NetworkPolicies, firewalls, VPCs, and egress proxies?
34. Verified TLS CA trust chains, SANs, SNI, and client certificates?
35. Avoided disabling validation via `insecure_skip_verify`?
36. Verified token/tenant authorization cleanly without leaking secrets?
37. Separated HTTP 401 authentication errors from 403 authorization errors?
38. Separated 404 bad endpoints from dead receivers?
39. Investigated 400 invalid samples/timestamps/labels instead of endless retries?
40. Verified 413 body-size and batch-size limits?
41. Verified 415 `Content-Type` and protobuf compatibility?
42. Confirmed `retry_on_http_429` behavior for live sender version?
43. Separated 429 quota limits from 5xx availability errors?
44. Pinpointed whether gateway or backend originated 5xx responses?
45. Refrained from testing Remote Write endpoints via JSON/empty curls?

### D. Receiver and Query Visibility

46. Measured receiver/gateway accepted, rejected, and throttled rates per tenant?
47. Compared offered load against receiver sustainable throughput?
48. Checked receiver CPU, RAM, ingester queues, and concurrency?
49. Checked receiver WAL, TSDB, object storage, disks, and write quorums?
5. Separated synchronous durability ACKs from async `202 Accepted`?
51. Confirmed both sender and receiver support v2 schemas if using Remote Write 2.0?
52. Checked written-count headers cleanly per spec rather than assuming presence?
53. Audited partial writes and actual rejected sample counts?
54. Audited timestamp validation, OOO windows, duplicates, and label caps?
55. Verified NTP/clock sync across sources, senders, and receivers?
56. Verified HA replica identities and receiver HA dedup rules?
57. Reconciled write tenant IDs against read tenant IDs?
58. Ran canary queries straight against the remote query API?
59. Reconciled remote canary timestamps, values, and labels against local TSDB?
60. Separated backend read/index/cache lag from sender lag?
61. Audited Grafana datasource UIDs, permissions, and query selectors?
62. Verified query visibility across every critical destination, not primary alone?

### E. Tuning and Recovery Decisions

63. Evaluated `max_shards` alongside receiver 429/5xx and CPU headroom?
64. Refrained from bumping shards when receivers sit at quota limits?
65. Sized `capacity` cleanly within sender RAM budgets across shard counts?
66. Canary-tested `max_samples_per_send` against body limits, timeouts, and p95?
67. Aligned `batch_send_deadline` to dashboard freshness SLOs?
68. Tuned backoff bounds preventing retry storms and sluggish recovery?
69. Verified `successful send rate > new input rate` prior to expecting drain?
70. Estimated `T_drain ≈ backlog / (send − input)` noting stated assumptions?
71. Prepared cardinality/volume cuts whenever receiver capacity falls short?
72. Required owner sign-off before altering RPO-critical `sample_age_limit`/429 flags?
73. Defined explicit stop/rollback rules if tuning raises sender RSS or receiver errors?
74. Kept rollbacks anchored in source-of-truth revisions and baseline snapshots?

### F. Closure and Handoff

75. Confirmed pending counts and lag declined post-recovery—not merely rising 2xx?
76. Confirmed non-recoverable failures and drops returned cleanly to zero?
77. Confirmed fresh remote canary queries under right tenant, metric, labels, and timestamps?
78. Documented historical gaps, partial writes, and WAL losses honestly instead of hiding behind interpolation?
79. Archived full incident timeline, root cause, evidence, and regression tests?
80. Closed the ticket only after verifying **local source, sender, transport, receiver ingest, and query visibility** end-to-end?

## 76. Conclusion: Never Tune Queues Before Locating Where Samples Stuck

During `remote_write` backlogs, the first move is never cranking up `max_shards` or `capacity`. First prove the exact breakpoint:

```text
Local metrics fresh?
  no  -> exporter / scrape / SD / local TSDB
  yes -> WAL/queues shipping?
           no  -> sender config, write_relabel, WAL reader, sender resources
           yes -> HTTP failing?
                    DNS/TLS/timeout -> transport / egress / proxy
                    401/403/404/415/400 -> auth / path / protocol / sample validity
                    429/5xx -> quotas, receiver availability/capacity
                    2xx -> visible in remote queries?
                             no -> receiver index, tenant, filters, cache
                             yes -> Grafana selectors/datasource, or healthy
```

Three guiding rules:

1. **Separate signals from causes.** `samples_pending` tracks shard buffers; highest-sent age moves with source activity too. Logs, dual-sided metrics, and live canaries pinpoint whether sender, receiver, or read paths broke.
2. **Tuning never invents capacity.** If receivers accept fewer samples/s than senders emit, backlogs grow inevitably. Extra shards/buffers help only when receiver headroom exists and sender concurrency bottlenecks—otherwise they worsen 429s, 503s, and OOMs.
3. **API ACKs never equal complete, queryable data.** HTTP 2xx, headers, and ingest counters validate individual layers. Close incidents strictly after querying fresh **remote canaries** and accounting honestly for historical gaps, drops, and WAL truncation/RPO.

Strong investigations archive **before/after** baselines per cluster, replica, and destination, exact error responses, sender/receiver rates, drain estimates, labels/protocol versions, canary visibility, timelines, and regression defenses—never letting Grafana line interpolation mask real data loss.

### Version-Matched Official References

- [Prometheus — Remote Write tuning: queue managers, shards, memory, WAL window](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Configuration reference: `remote_write`, `queue_config`, write relabel, protocol](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — HTTP API: Remote Write receiver](https://prometheus.io/docs/prometheus/latest/querying/api/#remote-write-receiver)
- [Prometheus — Storage: TSDB, WAL, Remote Read and Write](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/)
- [Prometheus — Remote Write 2.0 specification (experimental)](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/)
- [Prometheus — Prometheus CLI flags and remote-write options](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus — PromQL basics: selectors, timestamps and staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — PromQL functions: `rate`, `increase`, `timestamp`, `absent`](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Alerting rules and `for` semantics](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Recording rules and `promtool`](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — OpenTelemetry backend: OTLP differs from Remote Write](https://prometheus.io/docs/guides/opentelemetry/)
- [Prometheus — Security model: API and remote endpoints](https://prometheus.io/docs/operating/security/)
- [Prometheus — Remote queue manager instrumentation (source reference)](https://github.com/prometheus/prometheus/blob/main/storage/remote/queue_manager.go)
- [Prometheus Operator — Prometheus/PrometheusAgent CR configuration reference](https://prometheus-operator.dev/docs/api-reference/api/)
- [Kubernetes — NetworkPolicy: ingress and egress semantics](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Grafana — Prometheus data source troubleshooting](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/)
