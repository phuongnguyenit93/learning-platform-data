# Receiving Remote Write When Enabled and Its Usage Limits

## 1. Scenario: Can Prometheus Receive Samples From Another Prometheus?

An operations team runs two Prometheus instances:

- **Sender:** scrapes metrics from a checkout service at `/metrics`.
- **Receiver:** another Prometheus instance asked to receive the collected data to verify connectivity and test centralized querying in a lab.

They configure:

~~~yaml
remote_write:
  - url: http://receiver:9090/api/v1/write
~~~

on the **sender**, yet upon testing they observe HTTP errors or cannot find any series on the **receiver**. One teammate proposes "adding `remote_write` to the receiver"; another thinks opening port 9090 and sending JSON with `curl` is enough. Both conflate the **sender side** with the **receiver side**, the **Remote Write protocol** with the **Prometheus HTTP Query API**, and **the ability to receive data** with **the ability to operate as a distributed storage system**.

Prometheus can receive HTTP Remote Write **when its receiver capability is explicitly enabled**. However, Prometheus's own documentation warns that the built-in receiver **is not an efficient ingestion path to replace scraping**, and **is not suitable for turning Prometheus into a general-purpose, large-scale push-based metrics server**. Use it cautiously for low-volume, testing, or targeted integration cases; for large-scale centralized remote ingestion and retention, choose a backend architected for that workload ([Prometheus HTTP API — Remote Write Receiver](https://prometheus.io/docs/prometheus/latest/querying/api/#remote-write-receiver)).

This lesson belongs to the **Remote Storage** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module: operating Prometheus across time series, scraping, service discovery, relabeling, PromQL, recording/alerting rules, TSDB storage, Grafana, cardinality management, and performance tuning.

**After this lesson, you will be able to:**

1. Accurately explain the **sender → Remote Write protocol → receiver → receiver's local TSDB** pipeline.
2. Enable the receiver via `--web.enable-remote-write-receiver` and identify the `POST /api/v1/write` endpoint.
3. Write a sender `remote_write` configuration with `write_relabel_configs` filtering data and adding source-identifying labels.
4. Distinguish Remote Write v1/v2, Protobuf messages, headers/encoding, and perform compatibility checks.
5. Verify ingestion via PromQL on both Prometheus servers rather than relying solely on HTTP status codes.
6. Monitor sender queues, retries, backlogs, and send errors, and inspect receiver HTTP/TSDB signals.
7. Understand operational limits: timestamps, sample conflicts, HA/deduplication, cardinality, retention, security, networking, and recoverability.
8. Complete a local Docker Compose lab with an exporter, a sender, and a receiver.
9. Decide when to use the built-in receiver versus when a dedicated remote storage backend is mandatory.

## 2. First, Distinguish Five Mechanisms Commonly Lumped Together as "Push"

| Mechanism | Initiator | Where Data Goes | Replaces Traditional Scraping? |
| --- | --- | --- | --- |
| **Prometheus scrape** | Prometheus actively issues GET `/metrics` | Scraping Prometheus's TSDB | **Primary collection mechanism** for most metrics |
| **Remote write sender** | Prometheus or compatible sender POSTs via protocol | Remote write receiver/backend | Does not collect from apps itself; data must have a source |
| **Prometheus remote write receiver** | Prometheus accepting POST when flag is enabled | Receiver's own **local TSDB** | **Should not** serve as a generic push-ingestion backend |
| **Pushgateway** | Batch jobs push metrics to Pushgateway; Prometheus scrapes it | TSDB on next scrape | Intended for certain **short-lived service-level batch jobs**, not every instance |
| **OTLP metrics receiver** | OpenTelemetry sender using OTLP | Receiver's OTLP endpoint | **Different protocol** from Remote Write; requires separate config/flags |

There is also **remote read**, which is not remote write:

- `/api/v1/query` and `/api/v1/query_range`: Prometheus HTTP API **evaluating PromQL results**.
- `/api/v1/read`: **Remote Read** API for clients speaking the Remote Read protocol.
- `/api/v1/write`: **Remote Write receiver endpoint**, accepting protocol-compliant samples only when enabled.
- `/api/v1/otlp/v1/metrics`: OTLP write receiver endpoint when enabled; **never** send Remote Write Protobuf payloads here.

Prometheus supports remote storage integrations via separate read and write paths, though Remote Read has inherent limitations because raw samples are fetched back to wherever PromQL runs ([Prometheus Storage](https://prometheus.io/docs/prometheus/latest/storage/#remote-storage-integrations)).

### 2.1. Why Not Have Applications POST JSON to `/api/v1/write`?

Remote Write is a **binary protocol** using Protocol Buffers and protocol-required compression—not a REST API accepting JSON like:

~~~json
{"name":"requests_total","value":100}
~~~

Never use that JSON payload as a valid connectivity test. Sending an improperly formatted POST and getting an HTTP error **does not prove the receiver is broken**; it proves the request breaks protocol compatibility.

### 2.2. When Does the "Prometheus A Pushes to B" Pattern Make Sense?

Narrow, well-bounded scenarios fit best:

- Protocol-learning labs demonstrating compatibility and boundaries.
- A **low-volume, tightly controlled** Remote Write bridge after proper risk assessment.
- Receiver canarying and data-contract validation before forwarding to a dedicated remote storage backend.

Never start with the goal "every application across the company will POST directly into one Prometheus" or "use Prometheus's receiver as an unbounded multi-tenant ingestion platform."

## 3. Architecture and the Journey of a Sample

~~~mermaid
flowchart LR
    E["Exporter /metrics"] -->|"GET scrape"| S["Sender Prometheus"]
    S --> H1["Sender local Head / WAL"]
    H1 --> Q["Remote-write queue / shards / retry"]
    Q -->|"HTTP POST protobuf"| R["Receiver: /api/v1/write"]
    R --> V["Validate / append remote samples"]
    V --> H2["Receiver local TSDB Head / WAL / blocks"]
    H2 --> P["PromQL on receiver"]
    P --> G["Grafana / operator"]
    S --> PS["PromQL on sender (local)"]
~~~

**Key point:** the sender and receiver are **two independent Prometheus instances with two separate TSDBs**. Enabling the receiver does not establish bidirectional TSDB replication; the sender must have valid outbound configuration, network access, and credentials, while the receiver must accept and persist writes cleanly.

### 3.1. Timeline of a Newly Scraped Sample

~~~text
10:00:00  Exporter exposes demo_requests_total=100
10:00:00+ Sender scrapes and writes sample into local TSDB
10:00:xx  Sender remote write reads data to ship via WAL/queue
10:00:xx  Sender transmits a compressed protobuf batch to receiver
10:00:xx  Receiver validates request and appends samples to its own TSDB
10:00:xx  Receiver query returns samples after ingestion completes
~~~

The `xx` intervals vary with batching, network latency, queue depth, retries, and receiver load. **Remote Write is generally asynchronous** from scraping: a sample is queryable on the sender before appearing on the receiver. That brief delay does not automatically indicate sample loss.

### 3.2. Not a "TSDB Block Copy"

Remote Write ships **protocol-encoded samples and metadata**; it does not copy ULID block directories, WAL segments, or `chunks_head` files off the sender's disk onto the receiver's disk. The receiver builds its own **local Head/WAL/chunks/blocks** for accepted series.

Consequences:

- Retention on **sender** and **receiver** can differ.
- Recording rules and alerting rules are not copied automatically as rule files.
- Queries targeting the sender vs. receiver in Grafana may differ due to shipping lag, write relabeling, and retention boundaries.
- Remote Write **does not automatically backfill** historical data ingested prior to configuring the endpoint.
- The receiver does not automatically have `up` for the sender's scrape targets if write relabeling drops `up`; even when forwarded, `up` reflects scrape status at the sender at those received timestamps.

### 3.3. Why Does the Sender Have Queues While the Receiver Has a TSDB?

The sender must absorb network or receiver downtime without halting local scraping immediately; queues, batching, and retries enable bounded asynchronous delivery. The receiver's job is to **append valid incoming samples** into its own TSDB.

Bottlenecks can arise on either side:

| Side | Example Bottleneck | Symptom |
| --- | --- | --- |
| Sender scrape | Exporter timeout / huge sample volume | `up=0`, high scrape duration, missing raw samples |
| Sender remote queue | Slow receiver, rising pending | Queue pending, send retries, lag |
| Network | DNS, TLS, proxy, packet loss | Connection errors/timeouts, egress drops |
| Receiver HTTP/API | Route disabled, unauthorized, overload | HTTP 404/405/401/429/5xx depending on setup |
| Receiver TSDB | Out-of-order, duplicates, full disk, series churn | Rejected writes, append errors, Head pressure |
| Receiver query | Expensive queries, short retention | Slow queries, historical `No data` |

Never declare "the receiver is healthy" solely because an HTTP health check returns 200; verify that **series are arriving and persisting cleanly without growing backlogs and query back with expected labels**.

## 4. Enabling Remote Write Reception in the Right Place

### 4.1. Mandatory Startup Flag on the Receiver Process

Prometheus exposes its built-in receiver via a startup command-line flag:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/prometheus \
  --web.enable-remote-write-receiver
~~~

When enabled, the listening endpoint is:

~~~text
POST /api/v1/write
~~~

**This is a process startup flag**, not a `remote_write:` block inside the receiver's YAML config. `remote_write:` only configures Prometheus to **send** data outward. Toggling this flag requires updating process startup arguments and restarting/rolling out the instance; reloading scrape YAML alone will not enable startup flags.

Per official docs, the built-in receiver was introduced in Prometheus 2.33 and is disabled by default. Newer releases also add flags selecting which Protobuf messages are accepted, so **check `prometheus --help` on your exact deployed image/version** ([Prometheus CLI flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/); [HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/#remote-write-receiver)).

### 4.2. Checking Versions and Startup Flags

~~~bash
prometheus --version
prometheus --help
~~~

In Docker:

~~~bash
docker compose exec receiver prometheus --version

docker compose exec receiver prometheus --help
~~~

Look for relevant flags:

~~~text
--web.enable-remote-write-receiver
--web.remote-write-receiver.accepted-protobuf-messages
~~~

The second flag may or may not exist depending on version. **Never** pass a newer flag to an older image if `--help` does not list it; the process may fail to start. When changing between Remote Write v1 and v2, test sender/receiver compatibility explicitly rather than assuming every binary supports every Protobuf message.

### 4.3. The Receiver Must Have Its Own Dedicated TSDB

Minimal `receiver.yml` example for a lab:

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: receiver-self
    static_configs:
      - targets: ["localhost:9090"]
~~~

This performs self-scraping solely to monitor the receiver. **Do not** add a `remote_write:` back to the sender unless specifically required, as it risks feedback loops, duplicate series, and uncontrolled traffic.

The receiver must own a **separate data directory/volume**; never allow sender and receiver to write to the same local TSDB path. Size retention, disk headroom, and resource limits properly even when traffic is light.

### 4.4. An Open Port Does Not Mean the Receiver Is Enabled

A Prometheus instance listening on port 9090 **without** `--web.enable-remote-write-receiver` still serves the query UI and health checks while **refusing Remote Write**. Verify:

1. The container/pod actually passes the startup flag.
2. The sender targets the correct hostname, port, and `/api/v1/write` path.
3. Reverse proxies or ingress controllers do not rewrite paths or block HTTP POST.
4. Protocol message versions match and the receiver can write to its TSDB.
5. Queries against the receiver confirm incoming samples appear.

**Never test production by firing hand-crafted JSON or malformed Protobuf POSTs.** Use a compliant sender with a clearly labeled test metric to verify the full path.

## 5. Remote Write v1/v2: Correct Protobuf Matters More Than the URL Name

### 5.1. An HTTP Protocol, Not PromQL

Remote Write transmits **compressed Protobuf messages**, typically over HTTP POST, accompanied by protocol/message headers. V1 carries `prometheus.WriteRequest`, whereas v2 uses `io.prometheus.write.v2.Request` for a more compact representation alongside inline metadata, native histograms, and start timestamps where implemented. Encoding and negotiation must obey the corresponding spec ([Remote Write v1 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/); [Remote Write v2 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/)).

~~~text
Sender                                    Receiver
  | POST /api/v1/write                     |
  | Content-Type: application/x-protobuf   |
  | Content-Encoding: snappy               |
  | X-Prometheus-Remote-Write-Version: ... |
  | [binary compressed Protobuf body]      |
  +--------------------------------------->|
  |                                        | decode / validate / append
  |<----------- HTTP response ------------|
~~~

This diagram illustrates a typical v1 request; **exact headers differ between v1 and v2**. Remote Write 2.0 introduces response headers and acknowledgment semantics—never infer from a bare HTTP 2xx alone that all intended samples were persisted unless sender and receiver explicitly align on protocol.

### 5.2. Message Format Compatibility

| Message | Protobuf Type | When to Use |
| --- | --- | --- |
| **V1 / legacy** | `prometheus.WriteRequest` | Broad lab compatibility; use when both sides support it |
| **V2** | `io.prometheus.write.v2.Request` | When both sender and receiver are verified compatible and new protocol features are needed |

In Prometheus `remote_write`, modern versions provide:

~~~yaml
remote_write:
  - url: https://receiver.example.invalid/api/v1/write
    protobuf_message: prometheus.WriteRequest
~~~

When evaluating v2:

~~~yaml
# OPTIONAL EXAMPLE; USE ONLY AFTER CONFIRMING RECEIVER SUPPORTS V2.
remote_write:
  - url: https://receiver.example.invalid/api/v1/write
    protobuf_message: io.prometheus.write.v2.Request
~~~

Setting `protobuf_message` changes the **outbound request format** and does not enable Prometheus's receiving endpoint. Per current config docs, senders accept either message name above; cross-check server versions and receiver capabilities ([Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#remote_write)).

### 5.3. Accepted Messages May Be Restricted Separately

Recent Prometheus CLI docs include:

~~~text
--web.remote-write-receiver.accepted-protobuf-messages
~~~

listing allowed incoming message formats. In the reviewed release documentation, the default includes only `prometheus.WriteRequest`. Therefore, **never** assume enabling the receiver automatically accepts `io.prometheus.write.v2.Request` ([Prometheus CLI flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)).

In this lesson's lab, **the sender uses v1** to avoid depending on v2 receiver opt-in. If you plan to use v2 in production, check flag syntax and valid values via `prometheus --help` on your deployed version, configure accepted formats explicitly, validate live request/response exchanges, and only then canary real traffic.

### 5.4. Protocol Misconceptions to Avoid

- **HTTP 200 ≠ all series across all timestamps are in your dashboard**; check labels, time windows, shipping lag, and ingestion counters.
- **HTTP 404/405** commonly points to endpoint/path/method/flag issues, though status codes vary by proxy and release—do not diagnose solely from status.
- **HTTP 4xx** may indicate auth failures, malformed/unsupported schemas, or timestamp/ingestion rejections; read response bodies and logs.
- **HTTP 5xx/timeouts** can stem from receiver, storage, or network faults; senders retry via queues, subject to finite backlog limits.
- **V1/v2 headers** differ; never override `Content-Type` manually when using Prometheus's sender because Prometheus handles serialization itself.
- **Remote Write is neither OpenMetrics exposition text** nor HTTP JSON push.

## 6. Sender Configuration: URL, Write Relabeling, and Label Origins

### 6.1. The Sender Must Have Its Own Data Source

A Prometheus instance **actively scraping an exporter** can ship ingested samples to the receiver:

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: checkout-lab
    replica: sender-a

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-exporter:8000"]

remote_write:
  - name: checkout-receiver
    url: http://receiver:9090/api/v1/write
    protobuf_message: prometheus.WriteRequest
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'checkout_.*'
        action: keep
~~~

Explanation:

- `scrape_configs` remains the sender's **data source**.
- `remote_write.url` points to the **receiver endpoint**; inside Docker Compose, `receiver` resolves via internal DNS.
- `protobuf_message` picks v1 for the lab; verify real compatibility first.
- `write_relabel_configs` runs **just before outbound transmission** and does not delete samples already stored in the sender's local TSDB.
- `external_labels` distinguish data originating from this sender at the remote endpoint; per official docs, they are applied to Remote Write **before write relabeling** (for labels not already present).
- `name` separates metrics and logs per `remote_write` destination where supported.

Prometheus docs describe `write_relabel_configs` as a pre-send filter and note that external labels are attached prior to that filtering step ([Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#remote_write)).

### 6.2. Do Not Confuse the Three Relabeling Points

~~~mermaid
flowchart TD
    T["Service discovery targets"] --> TR["relabel_configs: target relabel"]
    TR --> SCR["Scrape /metrics"]
    SCR --> MR["metric_relabel_configs: before local TSDB"]
    MR --> LOC["Local sender TSDB"]
    LOC --> EL["external_labels for external systems"]
    EL --> WR["write_relabel_configs: before remote send"]
    WR --> REM["Remote write queue → receiver"]
~~~

| Stage | When Applied | Affects Sender Local TSDB? | Can Reduce Remote Egress? |
| --- | --- | --- | --- |
| `relabel_configs` | Pre-scrape, on targets | Can drop targets entirely | Yes, if target dropped |
| `metric_relabel_configs` | Post-scrape, pre-ingest | **Yes**, dropped samples never enter local TSDB | Yes, since no samples enter queue |
| `write_relabel_configs` | Post-ingest, pre-remote send | **Does not delete local samples** | **Yes**, forwards only matching samples |

If the goal is to ship only `checkout_*` metrics to the receiver for a lab, `write_relabel_configs` fits cleanly. If the goal is reducing exporter scrape/parse overhead locally, write relabeling will not help.

### 6.3. External Labels and Preventing Collisions

Suppose both sender A and sender B scrape:

~~~text
requests_total{job="checkout",instance="api:8000"} @ t=100
~~~

and ship to the receiver; **if their final label sets match**, the receiver treats them as **one series**, unaware two distinct writers exist. Overlapping or skewed timestamps then cause sample conflicts or out-of-order rejections.

Establish distinct identity:

~~~yaml
global:
  external_labels:
    cluster: cluster-west
    replica: a
~~~

On the sibling replica, set `replica: b`. **However:** adding `replica` prevents write collisions on the receiver by creating **two separate series**—it does not deduplicate them into one during queries. Global queries avoiding double counting across HA replicas require a query layer/backend with deduplication semantics or explicit source selection.

### 6.4. Never Create Remote Write Loops

Dangerous topology:

~~~text
Sender A --remote_write--> Prometheus B
Prometheus B --remote_write--> Prometheus A
~~~

If both re-forward ingested samples (and write relabeling fails to exclude forwarded sources), traffic and series can loop endlessly, triggering conflicts and queue exhaustion. **Never create bidirectional links** hoping to "sync TSDBs." Maintain clear unidirectional ownership or adopt a dedicated multi-region backend.

## 7. What Does the Receiver Accept—and What Does It Not?

### 7.1. Final Sample Identity at the Receiver

Each remote sample carries:

1. Metric name `__name__`.
2. Label set **after** `external_labels` and `write_relabel_configs`.
3. Timestamp, encoded in epoch milliseconds inside Protobuf.
4. Float value or histogram/sample type per protocol and receiver capabilities.

The receiver indexes series in its TSDB purely by **final metric name + labels**. There is no hidden "sender container ID" outside labels isolating writers automatically.

### 7.2. Timestamp Ordering and Counter Behavior

Example series:

~~~text
t=100s, value=1000
t=115s, value=1020
t=130s, value=15     (application Counter reset)
t=145s, value=44
~~~

Timestamps are strictly increasing, so this is a **valid Counter reset**. The receiver stores raw values and `rate()` handles detected resets properly. The receiver **does not** pre-convert Counters into rates or stitch resets across restarts.

### 7.3. Out-of-Order and Duplicate Samples

Conflict example:

~~~text
Identical series identity:
sender A sends t=100, value=10
sender B sends t=100, value=11      -> duplicate timestamp, conflicting value
sender A sends t=115, value=15
sender B sends t=110, value=12      -> late arrival, out-of-order
~~~

TSDBs enforce timestamp ordering and conflict checks per series identity. Out-of-order ingestion may be **bounded by version-specific config**, meaning late arrivals or duplicate value conflicts are not universally accepted. Depending on protocol and error type, the receiver may reject the batch or fail partial ingestion; senders must classify responses carefully.

Right actions:

- Check if two senders accidentally share identical final labels.
- Audit `external_labels`, `job`/`instance` labels, relabel rules, and HA topology.
- Verify clocks/NTP and exporter-assigned timestamps.
- Check WAL/retry ordering, restarts, and backlogs.
- Never widen an out-of-order window excessively or tamper with timestamps to mask identity collisions.

### 7.4. Timestamps Too Far in the Future or Past

The receiver's local TSDB enforces timestamp bounds tied to Head blocks and write limits. Bad source timestamps or stale backlogs can be rejected. **Setting a 30-day retention does not enable ingesting arbitrary historical timestamps** into the Head. Retention governs when blocks expire, whereas append timestamp rules govern ingest admission.

When expected series are missing on the receiver:

~~~promql
# Check the newest sample timestamp if present.
timestamp(demo_remote_requests_total)

# Check current server time.
time()

# If series exists, sample age at instant query time.
time() - timestamp(demo_remote_requests_total)
~~~

Note that `timestamp(metric)` in an instant query only succeeds while the series stays within lookback/staleness windows; if stale, run a range query and inspect HTTP logs.

### 7.5. Native Histograms, Exemplars, and Metadata

Non-float data types depend on **protocol version, flags, release compatibility, and TSDB/receiver support**:

- Classic histograms are groups of float Counter series (`_bucket`, `_sum`, `_count`).
- Native histograms use the native histogram sample type requiring format and flag alignment on both sender and receiver.
- Exemplars can carry trace references and have independent scraping, storage, and protocol prerequisites.
- Metadata (`TYPE`, `HELP`, `UNIT`) travels according to protocol/message version; accepting samples does not guarantee metadata is stored or queryable.
- Remote Write v2 widens support for inline metadata and native histograms compared to v1, yet **does not** mean every receiver accepts v2 by default.

Test with live sample data on **both sender and receiver** and verify query output before enabling native histograms or exemplars in production.

### 7.6. The Receiver Does Not Run the Sender's Recording Rules

Suppose the sender defines:

~~~yaml
groups:
  - name: checkout-rules
    rules:
      - record: service:checkout_requests:rate5m
        expr: |
          sum by (service) (
            rate(checkout_requests_total[5m])
          )
~~~

If the sender exports `service:checkout_requests:rate5m` over Remote Write, the receiver **stores those precomputed samples as an ordinary metric**. The receiver does not copy or execute `checkout-rules.yml`; to evaluate rules on the receiver itself, configure rule files on the receiver. Running identical rules on both sides and writing to identical series identities risks timestamp conflicts and double writes.

## 8. Queues, WAL, and Limits of "Sent Means Delivered"

### 8.1. Remote Write Is Asynchronous

Prometheus senders use WAL-reading shard queues that buffer samples in RAM, transmit batches, and retry transient errors:

~~~mermaid
flowchart LR
    WAL["Sender WAL"] --> R["Remote-write WAL reader"]
    R --> Q1["Shard queue 1"]
    R --> Q2["Shard queue 2"]
    R --> Q3["Shard queue N"]
    Q1 --> SEND["HTTP batches / retries"]
    Q2 --> SEND
    Q3 --> SEND
    SEND --> RECV["Receiver /api/v1/write"]
~~~

A slow receiver increases queue pending depth; adding shards boosts throughput in **some scenarios** while increasing RAM, concurrency, and downstream receiver load. Never blindly set `max_shards=1000` hoping to eliminate lag.

### 8.2. What Queue Parameters Control

~~~yaml
# ILLUSTRATIVE CONFIG; TUNE ONLY AFTER MEASURING.
remote_write:
  - name: checkout-receiver
    url: https://remote-receiver.example.invalid/api/v1/write
    queue_config:
      min_shards: 1
      max_shards: 8
      capacity: 5000
      max_samples_per_send: 1000
      batch_send_deadline: 5s
      min_backoff: 100ms
      max_backoff: 5s
~~~

| Parameter | Role | Common Mistake |
| --- | --- | --- |
| `min_shards` | Minimum queue send parallelism | Raising needlessly and wasting RAM |
| `max_shards` | Maximum concurrent shards | Exceeding receiver or network capacity |
| `capacity` | Buffered samples per shard before blocking WAL reader | Treating it as an unbounded durable buffer |
| `max_samples_per_send` | Target maximum batch size | Oversized batches hitting receiver/proxy payload limits |
| `batch_send_deadline` | Max wait before flushing partial batch | Setting too low and causing tiny high-overhead HTTP calls |
| `min_backoff` / `max_backoff` | Retry delay bounds | Aggressive retries overwhelming a recovering receiver |

Tuning docs recommend inspecting pending/failed/retried metrics and measuring CPU, RAM, and network rather than copying one fixed template across all backends ([Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/)).

### 8.3. WAL / Retries Have Time Limits—Not an Infinite Spool

Prometheus's tuning guide notes that the sender reads the WAL into queues; during prolonged receiver outages, queues block and unsent data may be dropped once older WAL segments truncate/compact. Docs cite a **roughly two-hour outage risk threshold** under typical behavior. Treat this as a **critical boundary warning**, not an SLA guaranteeing "every version and workload survives exactly two hours with zero loss" ([Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/)).

Implications:

- **Local sender TSDB may remain completely queryable** even while the receiver has gaps.
- Late receiver recovery will not pull historical windows older than the WAL horizon.
- Raising `queue_config.capacity` does not create a durable infinite queue.
- Define SLOs for shipping lag, send errors, and receiver uptime.
- Where strict durability matters, choose backends/architectures with supported backfill/repair paths or ingestion SLAs.

### 8.4. Retryable Status Codes vs. Non-Recoverable Rejections

Transient network and 5xx errors typically retry; HTTP `429` retries depend on `retry_on_http_429` and release behavior. Validation, unsupported format, and bad timestamp rejections require **fixing the source or config**, not infinite retries.

Never assume every 4xx retries or every 5xx avoids loss. Inspect sender logs, queue counters, receiver HTTP/TSDB metrics, and real status codes.

### 8.5. Receiver Acknowledges Writes Yet Dashboard Shows No Data

Troubleshooting sequence:

1. Does the sender actually have the raw series?
2. Does `write_relabel_configs` keep that series?
3. Are sender remote queues backed up or erroring?
4. Are the receiver's endpoint flag and expected Protobuf format aligned?
5. Is the receiver appending incoming samples into its TSDB?
6. Does your receiver query selector include **`external_labels`** and match the right time range?
7. Did staleness, short retention, out-of-order rejections, or cross-source collisions remove points?

Successful HTTP POST counts **do not equal** sample counts: batches carry many series/samples, retries inflate request attempts, and acknowledgment semantics vary by protocol version.

## 9. Security: The Receiver Is a Write Gateway Into Your TSDB

### 9.1. Why `/api/v1/write` Is a High-Risk Endpoint

Any client authorized to POST Remote Write can inject into the receiver TSDB:

- Massive streams of new series with dynamic labels → cardinality explosion.
- Weird timestamps → ingestion failures or polluted datasets.
- Forged values for alert/dashboard metrics → bad operational decisions.
- Labels/metadata exposing PII, tokens, or cross-tenant records.
- Continuous oversized batches exhausting CPU, RAM, disk, or network (DoS).

Therefore, **never expose `/api/v1/write` openly on the public Internet**. Prometheus's built-in receiver does not replace a dedicated API gateway or multi-tenant storage engine with fine-grained auth, authorization, quotas, and rate limiting.

### 9.2. Production Hardening Controls

Defense in depth:

1. **Network:** allow only authorized senders via private networks, firewalls, and network policies/allowlists.
2. **TLS:** require HTTPS with verified server certs; evaluate mTLS per security policy.
3. **Authentication:** enforce sender identity at a reverse proxy/ingress or supported web-auth/TLS config—never rely on hostnames alone.
4. **Authorization:** isolate senders/tenants, restrict HTTP methods/routes, and govern which metrics each sender may write.
5. **Rate & size limits:** cap request body bytes, request rates, concurrency, and series cardinality within backend budgets.
6. **Input hygiene:** scrub PII and secrets prior to shipping; never trust client-supplied labels for access control.
7. **Auditability:** log sender identity, HTTP codes, config/flag changes, rate spikes, and incident ownership.
8. **Isolation:** never let receivers and senders share writable TSDB volumes.

Since Prometheus serves multiple HTTP routes on the same listener, protect the Remote Write route specifically **at the ingress/proxy**, alongside admin endpoints.

### 9.3. Sender Config Using HTTPS and Secret Files

~~~yaml
# Production skeleton; replace host, path, and authorized secrets.
remote_write:
  - name: receiver-secure
    url: https://metrics-receiver.internal.example/api/v1/write
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
~~~

Never commit Bearer tokens to YAML or documentation; mount `credentials_file` read-only from a secret store with minimal file permissions. `tls_config.insecure_skip_verify` **is unacceptable in production** for bypassing certificate issues.

Remember that sender settings only specify **what credentials the sender attaches**; the receiver or proxy must still **actively verify tokens and certificates**. Configuring `authorization` in YAML does not mean the receiver enforces authentication.

### 9.4. Multi-Tenancy and Cardinality Cannot Rely on Self-Declared Labels

An untrusted client can easily send labels like:

~~~text
tenant="other-team"
user_id="123456"
session_token="secret"
~~~

Prometheus treats these strictly as ordinary data labels; **never rely on a self-declared `tenant` label for authorization** unless a trusted proxy authenticates the caller and enforces/rewrites tenant bindings.

If multiple tenants require isolated quotas, independent retention, query isolation, and chargeback, deploy a backend built for multi-tenancy rather than a single built-in Prometheus receiver.

## 10. Capacity Limits and When to Choose a Dedicated Backend

### 10.1. The Receiver Remains a Single Local TSDB

Enabling the Remote Write receiver **does not** turn local TSDB into distributed storage. The receiver still operates:

- One node's Head active series, symbol/label index, chunks, and WAL.
- Single-node compaction, retention, and disk capacity bounds.
- Shared CPU/RAM across ingestion and PromQL/rule evaluation.
- Risk of slowdowns or dropped ingest during overload or disk exhaustion.
- A single process/volume failure domain unless architected for HA.

Even with 10 sender shards and a 16-core receiver, the backend can saturate under heavy cardinality, series churn, or slow disk I/O. **HTTP concurrency does not scale linearly with CPU cores.**

### 10.2. Example Sizing Estimate (Not a Product Spec)

Suppose 20 senders each ingest 5,000 samples/s and write relabeling keeps 60%:

\[
R_\mathrm{remote}\approx20\times5.000\times0{,}6
=60.000\ \text{samples/s}.
\]

If each sender exports 30,000 post-filter active series, nominal receiver series reach 600,000 **assuming distinct identities**, before counting series churn or native histograms. Overlapping identities across senders reduce series counts while raising sample conflict risks.

Benchmark:

- Receiver Head series and active-series growth.
- CPU/RAM versus sample rate and series churn.
- WAL/disk IOPS and compaction headroom.
- Remote Write HTTP latency, error rates, and sender backlogs.
- Retention and backup/restore RTO.
- Query SLOs while ingesting and serving PromQL simultaneously.

**Never approve a Prometheus receiver for production just because a 5-RPS, low-series lab passed.** Official docs explicitly caution against using the built-in receiver to replace scrape-based collection with generic push ingestion ([Prometheus HTTP API — Remote Write Receiver](https://prometheus.io/docs/prometheus/latest/querying/api/#remote-write-receiver)).

### 10.3. Architecture Decision Matrix

| Need | Option to Consider | Rationale |
| --- | --- | --- |
| Long-lived application exposing metrics | **Prometheus scrape** | Discovery, `up`, clear health and lifecycle |
| Very short-lived batch job needing final state | **Pushgateway** within valid scope | Prometheus scrapes gateway; manage stale group cleanup |
| Testing one sender pushing to another Prometheus | **Built-in receiver**, low volume | Controlled learning and compatibility testing |
| OTLP metrics from OTel Collectors | Appropriate **OTLP receiver/gateway/backend** | Separate protocol from Remote Write |
| Millions of series, many teams, long retention | **Dedicated remote storage backend** | Separates ingest/query/storage with auth and quotas |
| Resilience if one Prometheus dies | **HA replicas + deduplication** | Availability rather than just centralized storage |
| Cross-cluster queries over 90 days | **Query layer + long-term backend** | Purpose-built federation or remote storage |

### 10.4. Built-In Receiver Is Not an Arbitrary Backfill Tool

Enabling the receiver today when you want 30 days of sender history will not populate those 30 days merely by adding `remote_write`. Specialized backfill tools exist with specific formats and rules—never assume they work cleanly across every receiver or timestamp range.

When migrating **historical TSDB data**, follow a supported **migration, snapshot/backup, or storage-provider strategy** validating timestamps, retention, and deduplication rather than blasting millions of old samples at a live API.

## 11. End-to-End Lab: Sender Pushing Remote Write to Enabled Receiver

### 11.1. Lab Topology and What It Proves

~~~mermaid
flowchart LR
    EX["Python exporter :8000"] -->|"Scrape 10s"| S["Sender Prometheus :9090"]
    S -->|"POST v1 protobuf"| R["Receiver Prometheus :9090"]
    S --> SD[("Volume sender-data")]
    R --> RD[("Volume receiver-data")]
    R --> Q["Receiver PromQL API"]
    S --> P["Sender PromQL API"]
~~~

Three primary containers:

- `exporter`: Python process exposing Counter `demo_remote_requests_total` and Gauge `demo_remote_queue_depth`.
- `sender`: scrapes `exporter` every 10 s, retains local TSDB, and ships `demo_remote_*` series via Remote Write.
- `receiver`: enables `--web.enable-remote-write-receiver`, stores incoming samples in an **independent volume**, and self-scrapes for observability.

Because there is one sender, HA deduplication is omitted; with minimal series, this is not a production capacity test. For simplicity on an internal Docker network, TLS and auth are omitted—**never copy this insecure setup onto public infrastructure**.

### 11.2. Synthetic Dataset and Expected Values

Every 5 seconds, the exporter increments:

| Series | Increment Every 5s Tick | Unit |
| --- | ---: | --- |
| `demo_remote_requests_total{outcome="ok"}` | 24 | Requests |
| `demo_remote_requests_total{outcome="error"}` | 1 | Requests |
| `demo_remote_queue_depth{shard="s0"}` | Cycles periodically | Gauge |
| `demo_remote_queue_depth{shard="s1"}` | Cycles periodically | Gauge |
| `demo_remote_queue_depth{shard="s2"}` | Cycles periodically | Gauge |

Theoretical total request rate:

\[
\frac{24+1}{5}=5\ \text{requests/s}.
\]

Theoretical error ratio:

\[
\frac{1}{24+1}=0{,}04=4\%.
\]

Prometheus evaluates `rate()` over samples scraped every 10 s, so observed values fluctuate slightly due to tick phase alignment, scrape jitter, and boundary extrapolation—especially right after startup.

### 11.3. File `app.py` — Python Exporter

~~~python
import time

from prometheus_client import Counter, Gauge, start_http_server

requests = Counter(
    "demo_remote_requests",
    "Synthetic request events emitted by the remote-write lab.",
    ["outcome"],
)
queue_depth = Gauge(
    "demo_remote_queue_depth",
    "Synthetic queue depth in the remote-write lab.",
    ["shard"],
)
ok = requests.labels(outcome="ok")
error = requests.labels(outcome="error")
shards = [
    queue_depth.labels(shard=f"s{i}")
    for i in range(3)
]

start_http_server(8000, addr="0.0.0.0")
tick = 0
while True:
    tick += 1
    ok.inc(24)
    error.inc(1)
    for i, gauge in enumerate(shards):
        gauge.set((tick + i * 3) % 11)
    time.sleep(5)
~~~

The Python client automatically appends `_total` to Counters, creating `demo_remote_requests_total`. Both `outcome` and `shard` have strictly bounded label cardinality without user or request IDs.

### 11.4. File `sender.yml` — Scraping and Remote Write

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: remote-write-lab
    replica: sender-a

scrape_configs:
  - job_name: sender-self
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: demo-exporter
    static_configs:
      - targets: ["exporter:8000"]
        labels:
          service: checkout-demo
          environment: lab

remote_write:
  - name: lab-receiver
    url: http://receiver:9090/api/v1/write
    protobuf_message: prometheus.WriteRequest
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'demo_remote_.*'
        action: keep
~~~

**Read closely**:

- `sender-self` captures queue self-metrics locally, while `prometheus_*` metrics **are not shipped** due to write relabeling.
- Only the exporter's `demo_remote_*` metrics are forwarded to the receiver.
- Remote series on the receiver carry extra `cluster="remote-write-lab"` and `replica="sender-a"` labels from `external_labels`, whereas **local raw series on the sender lack them**.
- Data scraped before `remote_write` was configured **does not backfill** automatically.
- `protobuf_message: prometheus.WriteRequest` locks the lab to v1 for predictable compatibility.

### 11.5. File `receiver.yml` — Self-Scraping Prometheus Receiver

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: receiver-self
    static_configs:
      - targets: ["localhost:9090"]
~~~

**There is no `remote_write` block on the receiver.** Reception is activated via the **startup flag** in Compose below, not in this YAML file. `receiver-self` does not scrape `exporter:8000`; when `demo_remote_requests_total` shows up on the receiver, it proves delivery arrived via Remote Write.

### 11.6. File `compose.yaml`

~~~yaml
services:
  exporter:
    image: python:3.12-slim
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  receiver:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/receiver.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
      - --web.enable-remote-write-receiver
    volumes:
      - ./receiver.yml:/etc/prometheus/receiver.yml:ro
      - receiver-data:/prometheus
    ports:
      - "127.0.0.1:19090:9090"

  sender:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/sender.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./sender.yml:/etc/prometheus/sender.yml:ro
      - sender-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - exporter
      - receiver

volumes:
  sender-data:
  receiver-data:
~~~

Separate host ports:

~~~text
Sender local UI/API:   http://127.0.0.1:9090/
Receiver local UI/API: http://127.0.0.1:19090/
Receiver internal URL: http://receiver:9090/api/v1/write
~~~

**Two separate named volumes** are mandatory—never mount `sender-data` and `receiver-data` at the same writable path. Inside Compose networking, the sender reaches `receiver`, **never** `127.0.0.1:19090` (which only maps on the host).

**Production warning:** `latest` tags and runtime `pip install` keep examples compact at the cost of reproducibility; pin image digests and package versions in production, apply resource limits and network policies, and enable TLS/auth. Even though the receiver binds loopback on the host, containers on the shared Docker network can reach it directly—this is not tenant isolation.

### 11.7. Running the Lab and Validating Configs

Inside the directory containing the **four files**:

~~~bash
docker compose up -d
docker compose ps

docker compose logs --tail=50 exporter
docker compose logs --tail=50 sender
docker compose logs --tail=50 receiver

docker compose exec sender \
  promtool check config /etc/prometheus/sender.yml

docker compose exec receiver \
  promtool check config /etc/prometheus/receiver.yml
~~~

While the Python container installs `prometheus-client`, the sender may briefly fail its first scrapes; check container logs and `/targets`. Never tune remote-write queues while the source target isn't `UP` yet.

Open:

~~~text
Sender targets:  http://127.0.0.1:9090/targets
Sender query UI: http://127.0.0.1:9090/
Receiver UI:     http://127.0.0.1:19090/
~~~

### 11.8. Step A — Confirm Sender Has Raw Data

Run on the **sender** (port 9090):

~~~promql
up{job="demo-exporter"}

demo_remote_requests_total{job="demo-exporter"}

sum by (outcome) (
  rate(demo_remote_requests_total{job="demo-exporter"}[2m])
)
~~~

Expected:

- `up{job="demo-exporter"}=1` when scrapes succeed.
- Monotonically increasing Counters for `outcome="ok"` and `outcome="error"`.
- Once enough samples exist, rates hover near 4.8 RPS (`ok`) and 0.2 RPS (`error`).

If raw Counters are absent on the sender, fix **scraping** first—the receiver cannot conjure metrics the sender never ingested.

### 11.9. Step B — Confirm Receiver Stores Remote Series

Run on the **receiver** (port 19090):

~~~promql
demo_remote_requests_total{
  cluster="remote-write-lab",
  replica="sender-a",
  job="demo-exporter"
}

demo_remote_queue_depth{
  cluster="remote-write-lab",
  job="demo-exporter"
}
~~~

The receiver should display matching business series augmented with `external_labels`. If nothing appears immediately, wait for batch delivery, inspect sender queue metrics/logs, and **do not declare data loss over a few seconds of lag**.

Total RPS on the receiver:

~~~promql
sum by (cluster, service) (
  rate(demo_remote_requests_total{
    cluster="remote-write-lab",
    job="demo-exporter"
  }[2m])
)
~~~

Expect roughly **5 requests/s** (varying slightly with scrape jitter, tick alignment, and startup windows). Notice the receiver stores **raw Counter samples** rather than receiving precomputed RPS values unless you separately export a recorded RPS metric.

### 11.10. Step C — Compare Labels on Both Ends

On the sender:

~~~promql
demo_remote_requests_total{job="demo-exporter"}
~~~

On the receiver:

~~~promql
demo_remote_requests_total{
  job="demo-exporter",
  cluster="remote-write-lab",
  replica="sender-a"
}
~~~

**Never assume identical selectors apply on both instances.** `cluster` and `replica` were injected along the Remote Write path; they form part of series identity at the receiver without existing on raw local series.

### 11.11. Step D — Controlled Receiver Stop to Observe Queues

In an **isolated lab**, stop the receiver:

~~~bash
docker compose stop receiver
~~~

The sender keeps scraping the exporter and updating its local TSDB. Check on the **sender**:

~~~promql
up{job="demo-exporter"}

demo_remote_requests_total{job="demo-exporter"}

prometheus_remote_storage_samples_pending

rate(prometheus_remote_storage_samples_failed_total[5m])

rate(prometheus_remote_storage_samples_retried_total[5m])
~~~

Pending and retry metrics will rise in many versions while logs show connection errors. **Exact metric names depend on Prometheus version**; inspect raw `/metrics` if queries return empty.

Keep the lab outage **short**—do not exceed WAL limits or fill your disk. Then restore:

~~~bash
docker compose start receiver
docker compose logs --tail=60 sender
docker compose logs --tail=60 receiver
~~~

Watch pending drain back down and confirm remote series catch up to current timestamps. **Never promise all samples survive outages of arbitrary length**: WAL/queues are finite, and receivers may reject stale or incompatible data.

### 11.12. Step E — Verify Write Relabel Filtering

On the sender:

~~~promql
# Sender self-metrics scraped by job sender-self.
up{job="sender-self"}

# Sender self-monitoring metric.
prometheus_tsdb_head_series{job="sender-self"}
~~~

On the receiver:

~~~promql
# Receiver self-scrape exists, while sender-self is excluded
# when write_relabel_configs keeps only demo_remote_*.
up{job="receiver-self"}

up{job="sender-self"}
~~~

Under the lab config, `up{job="sender-self"}` **returns empty** on the receiver (unless another source pushes colliding metrics). That confirms intentional **outbound filtering**, not broken Remote Write, since only `demo_remote_*` is meant to be shipped.

### 11.13. Step F — Receiver Restart Preserves Both TSDBs

~~~bash
docker compose restart receiver
~~~

When the receiver comes back up, it loads its local TSDB from **receiver-data**. A receiver restart does not restart the exporter, so exporter Counters never reset. Meanwhile, the sender retains **sender-data** and buffers queued samples.

Inspect both endpoints across the same time range. A restart may induce brief shipping lag—do not mistake a gap on the receiver for a Counter reset while the underlying Counter remains monotonic.

### 11.14. Step G — Check Receiver HTTP and TSDB Telemetry

On the receiver's PromQL UI (port 19090):

~~~promql
prometheus_http_requests_total

prometheus_tsdb_head_series

rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

To filter Remote Write HTTP calls, inspect actual `handler`/`code` labels via Table view or `/metrics`, as label schemas vary by version. **Never assume every sample appended on the receiver arrived remotely**, because the receiver also self-scrapes.

If queries confirm samples arrived yet HTTP metrics lack expected endpoint labels, confirm via logs and raw metrics instead of fabricating counters.

### 11.15. Step H — Clean Shutdown

~~~bash
docker compose down
~~~

By default, this **preserves** named volumes `sender-data` and `receiver-data`, keeping lab samples within retention across restarts. Only remove volumes once certain the data is disposable—never run destructive volume deletions on production TSDBs.

## 12. End-to-End Acceptance Criteria

### 12.1. Layer-by-Layer Evidence

| Layer | Check | What It Proves | What It Does NOT Prove |
| --- | --- | --- | --- |
| Exporter | `/metrics` exposes Counter/Gauge | Instrumentation produces metrics | Sender successfully scraped |
| Sender scrape | `up{job="demo-exporter"}=1` | Latest scrape succeeded | Receiver ingested data |
| Sender local TSDB | Raw Counter returns series | Local ingestion works | Remote transfer succeeded |
| Sender queue | Pending/error/retry metrics | Outbound queue state | Samples are queryable on receiver |
| Receiver HTTP | Write handler/HTTP metrics/logs | Endpoint receives requests | Full payloads saved cleanly |
| Receiver TSDB | `demo_remote_requests_total` with expected labels | Series stored in receiver TSDB | Zero coverage gaps |
| Receiver range query | `rate()` / `count_over_time()` matches expected values | Sufficient samples in window | HA dedup or production SLO readiness |
| Outage recovery test | Pending drains, timestamps advance | Lab delivery recovers | Backend guarantees zero loss after long outages |

### 12.2. Checking Receiver Data Freshness

On the receiver:

~~~promql
time() -
timestamp(
  demo_remote_requests_total{
    cluster="remote-write-lab",
    outcome="ok"
  }
)
~~~

Small values in seconds indicate recent samples are arriving. However, **this expression turns empty once samples pass the lookback/staleness window**—so freshness alerts must know expected series and combine independent presence checks (`absent`).

To verify the receiver holds the **expected sample density in a window**:

~~~promql
count_over_time(
  demo_remote_requests_total{
    cluster="remote-write-lab",
    outcome="ok"
  }[5m]
)
~~~

At a steady 10-second scrape interval, one series holds roughly 30 samples per 5 minutes (slight variance at boundaries/jitter). `count_over_time` counts **samples**, not business HTTP requests.

### 12.3. Never Judge Delivery Quality From a Single Latest Point

Seeing a sample at 10:05 on the receiver does not prove 10:00–10:05 has zero gaps caused by lag or transient outages. To verify coverage:

1. Pin a fixed window covered on both ends.
2. Compare samples/timestamps across sender and receiver for matching series identity, accounting for `external_labels`.
3. Confirm `write_relabel_configs` did not drop metrics intentionally.
4. Check error logs and queue retries across that window.
5. Check for Counter resets, staleness, or ingestion rejections.

Never expect "identical live Counter values on two `now` queries" regardless of shipping lag; always compare **identical timestamps across the exact subset configured for export**.

## 13. Monitoring Sender, Receiver, TSDB, and Network

### 13.1. Essential Signals for Operations Dashboards

| Signal Group | Which Side | Question Answered |
| --- | --- | --- |
| Exporter `up` | Sender | Are raw metrics being scraped? |
| `scrape_samples_scraped` and `scrape_samples_post_metric_relabeling` | Sender | How many samples are scraped vs. kept per scrape? |
| `prometheus_tsdb_head_samples_appended_total` | Both | How fast are samples entering each TSDB? |
| `prometheus_tsdb_head_series` | Both | How many active series reside in each Head? |
| `prometheus_remote_storage_samples_pending` | Sender | Is an outbound backlog building? |
| Remote Write failed/retried/dropped | Sender | Are deliveries failing, retrying, or dropping? |
| HTTP requests by handler/status | Receiver | Are POSTs hitting `/api/v1/write`, and with what error rates? |
| Disk free, WAL/compaction errors | Receiver | Does local TSDB have headroom to append and retain data? |
| Freshness and coverage of expected series | Receiver | Is data fresh and gap-free over time? |
| Network ingress/egress, TLS/proxy errors | Both & infra | Are transport or trust boundaries failing? |

No single metric proves end-to-end health. **Full pipeline coverage** matters far more than seeing one `remote_storage_samples_*` counter tick upward.

### 13.2. PromQL Checks on the Sender

~~~promql
# Sender scraping exporter.
up{job="demo-exporter"}

# Pending samples per remote write destination where exposed.
prometheus_remote_storage_samples_pending

# Failed send samples per version/labels.
rate(prometheus_remote_storage_samples_failed_total[5m])

# Retried samples.
rate(prometheus_remote_storage_samples_retried_total[5m])

# Dropped samples where exposed.
rate(prometheus_remote_storage_samples_dropped_total[5m])

# Samples appended to local Head.
rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

**Important note:** self-metric names and labels change across Prometheus releases, and unused paths omit metrics. Verify `/metrics` or Table query `{__name__=~"prometheus_remote_storage_.*"}` rather than taking `rate(guessed_metric)=0` as proof of health.

### 13.3. Rough Backlog Runway Model

Suppose steady rates:

~~~text
Samples to ship:         10,000 samples/s
Receiver capacity:        6,000 samples/s
Net backlog growth:       4,000 samples/s
~~~

With 600,000 pending samples, if post-recovery receiver throughput hits 14,000 samples/s while new ingest continues at 10,000/s:

\[
T_\mathrm{drain}\approx
\frac{600.000}{14.000-10.000}
=150\text{ seconds}.
\]

**This is strictly an idealized math model assuming constant throughput and zero drops.** Queue RAM bounds, WAL truncation, backoff retries, age limits, receiver rejections, and network bandwidth changes alter real catch-up times significantly. If receiver throughput remains ≤ ingest rate, backlogs **never drain on their own**.

### 13.4. Do Not Confuse Rising Pending With Broken Sender TSDB Ingestion

Compare two distinct metrics:

~~~promql
# Sender is actively scraping and storing locally (when populated).
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Sender still has unsent samples waiting for the receiver.
prometheus_remote_storage_samples_pending
~~~

**Healthy local ingestion paired with rising pending** occurs whenever a receiver slows down: local queries stay fine while remote queries lag. That does not mean the receiver holds a synchronized local copy.

### 13.5. The Receiver Lacks Scrape Metrics for Forwarded Targets

Under the lab's `write_relabel_configs`, the sender exports only `demo_remote_*`. The receiver **does not** receive:

~~~text
up{job="demo-exporter"}
scrape_duration_seconds{job="demo-exporter"}
scrape_samples_scraped{job="demo-exporter"}
~~~

unless you adjust filters. If you need remote visibility into sender **scrape quality**, include those metrics deliberately—never infer "all sender targets are UP" solely because `demo_remote_requests_total` exists remotely.

### 13.6. Tracking Receiver HTTP Rates

On the receiver:

~~~promql
rate(prometheus_http_requests_total[5m])

prometheus_tsdb_head_series

rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

Inspect actual `prometheus_http_requests_total` labels before filtering `handler="/api/v1/write"`, since releases vary in handler naming. Remember that HTTP request rates **differ from appended sample rates**: one Remote Write POST can deliver hundreds or thousands of samples.

### 13.7. Thresholds vs. Absent Sources

If an alert checks:

~~~promql
prometheus_remote_storage_samples_pending > 100000
~~~

treat 100,000 strictly as an **example threshold**. On a 50-samples/s sender, 100,000 pending samples represents far deeper trouble than on a 100,000-samples/s sender. Better to relate pending depth to outbound sample rates and real lag:

\[
\text{estimated backlog duration}
\approx\frac{\text{pending samples}}{\text{samples to ship / second}}.
\]

Even so, `samples_pending` omits data backed up behind the WAL reader or already dropped, so this ratio **is not a true shipping-lag metric**. And if the queue metric disappears because `remote_write` isn't initialized, threshold alerts silently evaluate empty—combine with presence checks.

## 14. Common Faults Table: Isolate the Layer First

| Symptom | Suspected Layer | Safe Verification |
| --- | --- | --- |
| Receiver UI loads, `/api/v1/write` fails | Missing startup flag / bad route | Startup args, `prometheus --help`, proxy path |
| Sender gets HTTP 404 | Missing route/flag or proxy rewrite | Exact URL and receiver flag |
| Sender gets HTTP 405 | Method blocked or wrong endpoint | Proxy/ingress config and request method |
| Sender gets HTTP 401/403 | Authentication / authorization | Credentials/secret mount, proxy rules, TLS identity |
| Sender gets HTTP 400 or 415 | Protobuf/encoding mismatch or validation | Sender v1/v2 format, receiver accepted messages, logs |
| Sender gets HTTP 429 | Rate limiting or overloaded backend | Receiver/proxy quotas, `retry_on_http_429` behavior |
| Sender gets 5xx or timeouts | Receiver TSDB, network, disk, or proxy | Receiver logs, disk space, network, queue retries |
| Sender healthy, receiver shows No data | Write relabel drop, lag, or wrong selector | Relabel rules, pending, external labels, raw queries |
| Receiver raw series exists, RPS blank | `rate[W]` window has < 2 samples | `count_over_time`, scrape interval, series age |
| Duplicate timestamp conflicts | Multiple senders sharing identity | External labels, HA topology, relabel chain |
| Out-of-order samples | Old timestamps or skewed arrivals | Sender clocks, retry ordering, NTP, append logs |
| Receiver Head series spikes sharply | Unbounded dynamic labels from a sender | Inspect cardinality/labels and identify writer |
| Receiver disk full | WAL, Head, compaction, or retention | Filesystem free space, TSDB logs, volume sizing |
| Sender queue full | Slow receiver or prolonged outage | Pending/retries, network, receiver throughput |
| Recent data present, older data missing | Remote Write enabled late, retention, lag | Time bounds, WAL window, migration plan |
| Metric double-written | Multiple senders or Remote Write loop | Topology, source labels, duplicate configs |
| Sender local matches differ from receiver | Skewed timestamps, missing points, dedup | Compare raw series at identical timestamps |
| Native histograms failing | Format, flags, or version mismatch | v2 acceptance, histogram support, integration tests |
| Unknown clients POSTing metrics | Unsecured receiver endpoint | Firewall, auth, audit logs, rate limits, incident flow |

**HTTP codes are clues, not conclusions:** proxies, Prometheus versions, middleware, and error causes alter status codes. Check logs and test with a properly configured sender before touching TSDB internals or relaxing security.

## 15. Investigation Runbook: "Sender Pushes, Receiver Has No Data"

### 15.1. Twelve-Step Workflow

1. **Lock series identity:** metric name, expected labels, sender/receiver endpoints, and UTC window.
2. **Verify upstream source:** exporter `/metrics`, target `up`, scrape interval, sender `metric_relabel_configs`.
3. **Query local sender:** does the raw series actually exist in sender TSDB?
4. **Verify outbound config:** `remote_write.url`, exact `/api/v1/write` path, message format, `write_relabel_configs`.
5. **Verify `external_labels`:** confirm injected labels and rule out collisions with source labels.
6. **Check network/auth:** DNS, TLS trust, proxy rewrites, HTTP 401/403/404/429/5xx, and timeouts.
7. **Check receiver flags:** verify `--web.enable-remote-write-receiver`, version, and accepted Protobuf formats.
8. **Inspect sender queues:** pending, failed/retried/dropped, WAL reader lag, sample ages, and sender logs.
9. **Inspect receiver HTTP/TSDB:** request rates/statuses, Head appends, disk headroom, compaction, and out-of-order/duplicate logs.
10. **Query receiver accurately:** query raw series/labels, `count_over_time`, freshness—do not mistake instant lookback misses for historical loss.
11. **Check HA/retention:** check for colliding replicas, write loops, expired retention, or pre-config history.
12. **Canary/rollback:** fix the broken layer, test with a bounded canary metric, and verify end-to-end coverage before scaling traffic.

If raw data is missing on the sender, **never debug the receiver**. If the sender holds data that `write_relabel_configs` drops, **never touch TSDB timeouts**. If the receiver rejects out-of-order samples, **never delete the WAL**. Find the **first layer whose state diverges from expectation**.

### 15.2. Timeline During Receiver Disconnection

Illustrative timeline:

~~~text
10:00 Sender scrapes fine; receiver healthy.
10:05 Receiver goes down or proxy drops traffic.
10:06 Sender pending/retries climb; local sender queries stay healthy.
10:10 Receiver recovers; queues resume delivery.
10:12 Receiver ingests fresh samples; backlog continues draining.
10:15 Pending returns to baseline if receive capacity > new ingest rate.
~~~

This timeline is **illustrative**, not a guarantee. Longer outages or permanent errors can drop slices of history. Reconcile sender vs. receiver query ranges, logs, and lag alerts instead of checking only the newest sample.

### 15.3. Handling Potential Data Loss

If an outage exceeds sender WAL/queue durability, never reassure stakeholders that "Remote Write retries automatically heal everything." Instead:

- Quantify missing time ranges, affected series, and SLO/reporting impact.
- Preserve sender local TSDBs and available snapshots/backups.
- Evaluate **backend-supported** backfill/repair workflows without hacking live receivers.
- Flag data-quality gaps clearly so availability/error ratios aren't misread as complete.
- Establish independent out-of-band monitoring for critical Remote Write pipelines.

### 15.4. Safely Testing Protocol v2

Controlled sequence:

1. Pin sender and receiver versions in a lab.
2. Check `--web.remote-write-receiver.accepted-protobuf-messages` in the receiver's `--help`.
3. Configure `protobuf_message: io.prometheus.write.v2.Request` on the sender **only when supported and enabled on the receiver**.
4. Test first with a small float-sample series set.
5. Verify response headers and accepted sample counts per protocol semantics.
6. Add metadata, native histograms, and exemplars only when needed and supported.
7. Compare query results across both ends, error/lag rates, and resource overhead.
8. Roll back to v1 on mismatches or rejections; never flip fleet-wide before canary validation.

## 16. Comparing Architecture Choices by Use Case

### 16.1. Long-Lived Web Application

**Goal:** measure HTTP RPS, 5xx ratios, p95 latency, DB pools, and JVM runtime.

**Default choice:** expose `/metrics` on the app or sidecar exporter, and let Prometheus scrape via service discovery with bounded labels. This preserves `up`, timestamp freshness, target lifecycle tracking, and rule evaluation.

Never make the application POST every request event via `/api/v1/write`, which induces write amplification and forfeits efficient in-process Counters and histograms.

### 16.2. Short-Lived 10-Second Batch Job

Prometheus scrapes can miss ultra-short jobs. **Pushgateway** fits specific **service-level batch job metrics** as long as stale metric groups are cleaned up appropriately after job completion. Pushgateway is not a Remote Write receiver—Prometheus still pulls via HTTP scrape from Pushgateway.

Never abuse Pushgateway for per-request IDs or long-lived services, where stale metrics linger indefinitely and fake healthy statuses.

### 16.3. Aggregating Multi-Cluster Metrics for 90 Days

For 90-day retention, many concurrent users, org-wide queries, multi-tenancy, and HA, deploy a dedicated remote storage backend or multi-tier design:

- Local Prometheus instances handling cluster scraping and local alerting.
- Remote Write into a storage backend built for scalable ingestion and long-term retention.
- Dedicated query layer/federation enforcing explicit data contracts.
- Precomputed recording rules and HA deduplication with clean source identities.
- Strong auth, tenant quotas, rate limits, backup/restore, and chargeback controls.

The **built-in Prometheus receiver** does not supply distributed clustering out of the box, and load-balancing across standalone receivers introduces thorny series routing, query fan-out, and consistency issues.

### 16.4. Learning Lab for the Protocol

With bounded test series and short duration, pairing a Prometheus sender with a Prometheus receiver cleanly illustrates:

1. Scrape source vs. Remote Write receiver boundaries.
2. How `external_labels` affect series identity in transit.
3. Queue buffering and retries during receiver downtime.
4. Independent local PromQL querying on the receiver.
5. Practical limits of treating Prometheus as a universal push sink.

**Takeaway:** studying an endpoint in a lab does not promote it to a default production architecture.

## 17. Self-Check Questions and Exercises

1. When a Prometheus instance needs to receive Remote Write, do you add a `remote_write` YAML block or pass a startup flag? Which flag?
2. What is the built-in receiver's endpoint path and HTTP method?
3. Does having port 9090 reachable prove the Remote Write receiver is enabled?
4. Is Remote Write an HTTP JSON protocol like `/api/v1/query`?
5. Contrast the sender's and receiver's roles across a sample's lifecycle.
6. Why does the receiver manage its own Head/WAL/chunks instead of sharing the sender's WAL files?
7. Should the built-in receiver replace scraping across an entire organization?
8. How does Remote Write differ from Pushgateway and OTLP receivers?
9. What separate roles do `/api/v1/write`, `/api/v1/read`, and `/api/v1/query_range` serve?
10. Why doesn't enabling `remote_write` today ship 30 days of prior local history automatically?
11. Name the two standard Remote Write Protobuf message types for v1 and v2.
12. Why can a v2 sender fail against an enabled receiver locked to defaults?
13. How do you check which Protobuf formats a specific Prometheus binary accepts?
14. Why shouldn't you test a receiver by POSTing custom JSON?
15. Does `write_relabel_configs` run before or after local sender ingestion?
16. How does `metric_relabel_configs` differ from `write_relabel_configs`?
17. Under the lab config, do the sender's own `prometheus_*` metrics reach the receiver?
18. When are `external_labels` added relative to `write_relabel_configs`?
19. Why can raw series on the sender omit `cluster` while receiver series include it?
20. What failures occur when two senders ship identical metric names, labels, and timestamps?
21. What does adding `replica` solve—and what does it fail to solve?
22. Why won't a single receiver automatically deduplicate two HA replicas during aggregate queries?
23. Does a Counter drop after an app restart automatically constitute an out-of-order error?
24. Which mechanisms let senders retry temporary Remote Write HTTP failures?
25. Can raising `queue_config.capacity` preserve Remote Write backlogs indefinitely?
26. Why can a sender still serve local queries while the receiver is down?
27. After an outage exceeding WAL/queue bounds, can you assume every sample still arrives once recovered?
28. What does `prometheus_remote_storage_samples_pending` measure, and does it cover all unsent WAL samples?
29. Why doesn't an HTTP 200 response from the receiver confirm full daily SLO coverage?
30. Contrast `prometheus_http_requests_total` with `prometheus_tsdb_head_samples_appended_total` on the receiver.
31. Why can receiver Head series exceed the count of forwarded business series?
32. Does `up{job="demo-exporter"}` appear on the lab receiver? Why or why not?
33. In the lab, what are the sender scrape interval and the exporter update tick?
34. Calculate total RPS and error ratio for 24 OK + 1 ERROR every 5 seconds.
35. After stopping the receiver, which three checkpoints distinguish a scrape outage from a shipping outage?
36. List five causes of an empty query response on the receiver.
37. If `rate(metric[10s])` returns empty with a 15 s scrape interval, does that prove zero traffic?
38. Why isn't a client-supplied `tenant` label valid authorization?
39. Name four controls to harden a production Remote Write receiver endpoint.
40. Why doesn't enabling the receiver flag turn local TSDB into distributed storage?
41. With 20 senders × 5,000 samples/s and a filter keeping 60%, how many samples/s are shipped?
42. If the receiver ingests 14,000 samples/s while senders generate 10,000/s with 600,000 pending, estimate drain time under ideal steady rates.
43. When data exists on the sender but disappears on the receiver, at what step should you check `write_relabel_configs`?
44. Why is bidirectional `sender A ↔ receiver B` Remote Write hazardous?
45. Why do 90-day retention and multi-cluster queries typically demand dedicated remote storage or query layers?
46. Name three conditions requiring an immediate **halt and rollback** of a v2 rollout.
47. Distinguish "receiver is alive" from "receiver holds fresh, complete data."
48. When would you pick Pushgateway instead of the built-in Remote Write receiver?
49. After enabling a real receiver, which filesystem and TSDB metrics must be monitored?
50. Outline a compact runbook handling HTTP 401, 400, 429, and 5xx on a Remote Write pipeline.

**Reference Answers:**

- (1) Pass `--web.enable-remote-write-receiver` on the receiver. (2) `POST /api/v1/write`. (3) No; the listener may only serve UI/query/health routes.
- (4) No; compressed binary Protobuf over HTTP. (5) Sender scrapes/ingests and pushes asynchronously; receiver validates and appends to its own TSDB.
- (6) Independent TSDBs and retention lifecycles; Remote Write transfers protocol samples, not raw WAL files. (7) No; reserve for controlled, low-volume cases.
- (8) Pushgateway is scraped; OTLP is a separate protocol; the receiver ingests Remote Write. (9) Sample ingest / remote raw read / evaluated PromQL ranges.
- (10) Configuring `remote_write` does not replay older TSDB blocks. (11) `prometheus.WriteRequest` and `io.prometheus.write.v2.Request`.
- (12) Default receiver settings may accept v1 only. (13) Inspect `prometheus --help` and test.
- (14) JSON is not valid Snappy/Protobuf Remote Write. (15) After local ingest, before remote send. (16) Metric relabel alters local TSDB; write relabel filters outbound remote traffic only.
- (17) No; the lab keeps only `demo_remote_*`. (18) `external_labels` apply before `write_relabel_configs`. (19) `external_labels` are added on the remote stream.
- (20) Duplicate timestamp conflicts or out-of-order rejections. (21) Separates writer identities; does not deduplicate HA queries automatically.
- (22) Summing across differing `replica` labels still counts traffic twice. (23) No; Counter resets drop values while timestamps continue advancing.
- (24) WAL readers, shard queues, batch retries with exponential backoff. (25) No; WAL and RAM capacity remain finite.
- (26) Sender local TSDB operates independently of the receiver. (27) No; older records may truncate or fail validation.
- (28) Samples queued in shard RAM buffers; misses backlog stuck behind the WAL reader. (29) HTTP acks do not verify coverage across all series and timestamps.
- (30) Request count vs. actual appended samples. (31) The receiver also self-scrapes and stores internal metrics.
- (32) No; write relabel keeps only `demo_remote_*`. (33) 10 s scrape, 5 s exporter tick.
- (34) `25/5 = 5 RPS`; `1/25 = 4%`. (35) Sender `up`/Counter, sender remote queues, receiver HTTP/TSDB state.
- (36) Write relabel drops, queue lag, disabled endpoint, Protobuf mismatch, bad timestamp/conflict, or wrong labels/time window/retention.
- (37) No; `rate` needs at least two samples in the window. (38) Senders can spoof arbitrary labels.
- (39) Private networks/firewalls, TLS/mTLS, authn/authz, proxy rate/body limits, secret management.
- (40) It remains a single-node TSDB lacking sharding or distributed queries. (41) `20 × 5,000 × 0.6 = 60,000 samples/s`.
- (42) `600,000 / (14,000 − 10,000) = 150 s`, assuming steady rates and no drops. (43) Immediately after verifying raw data exists locally, before blaming the receiver.
- (44) Causes infinite forwarding loops, sample conflicts, and queue overload. (45) Built-in receivers lack scale-out storage, multi-tenancy, and distributed query engines.
- (46) Unsupported message/4xx errors, missing/mismatched ack headers or gaps, failing native histograms/metadata.
- (47) A 200 health endpoint does not verify ingestion completeness or freshness. (48) Selected short-lived service batch jobs still pulled by scraping.
- (49) Head series, append rates, WAL size, free disk, compaction errors, IOPS, and backups. (50) 401: fix auth; 400: fix payload/timestamps; 429: quotas/backoff; 5xx: receiver/TSDB/network health; cross-check logs and queues before canarying.

## 18. Pre-Production Checklist for Enabling Remote Write Receiver

### 18.1. Purpose and Boundaries

- [ ] Clear justification for using the **built-in Prometheus receiver** over scraping, Pushgateway, OTLP, or a dedicated backend.
- [ ] Confirmed workload is **low volume and strictly bounded**, never an organization-wide push collector.
- [ ] Target rates, sample rates, active series, churn, and retention budgeted—not sized merely by HTTP request counts.
- [ ] Named owners for senders, receiver, TSDB storage, network/proxies, and incident response.
- [ ] No false assumptions of automatic distributed storage, multi-tenancy, deduplication, or historical backfill.

### 18.2. Protocol and Configuration

- [ ] Receiver runs `--web.enable-remote-write-receiver` exposing `/api/v1/write`.
- [ ] Image/binary versions pinned; flags confirmed via `prometheus --help`.
- [ ] Sender Protobuf format matches receiver support; v1/v2 tested explicitly.
- [ ] If using v2, `--web.remote-write-receiver.accepted-protobuf-messages` configured and validated.
- [ ] Sender `remote_write.url`, `remote_timeout`, queue config, and retry settings match requirements.
- [ ] `write_relabel_configs` exports only required series; SLO/dashboard impacts checked.
- [ ] `external_labels` distinguish sources without collisions or high-cardinality explosion.
- [ ] Zero Remote Write loops or accidental duplicate writers outside planned HA.

### 18.3. Security and Data Hygiene

- [ ] Receiver never exposed publicly; firewalls, allowlists, and ingress rules verified.
- [ ] TLS verified properly; secrets managed in secret stores, never hardcoded.
- [ ] Authn, authz, rate limits, and size limits enforced at proxy/ingress/backend per policy.
- [ ] Self-declared tenant labels never trusted for authorization.
- [ ] Labels/metadata contain zero PII, credentials, or disallowed raw identifiers.
- [ ] Other Prometheus HTTP/admin routes secured appropriately.
- [ ] Receiver WAL/Head/blocks reside on an isolated volume with backups and least-privilege filesystem permissions.

### 18.4. Reliability and Observability

- [ ] Dashboards cover sender raw ingestion alongside queue pending, errors, retries, and drops.
- [ ] Dashboards monitor receiver HTTP codes/rates, TSDB appends/Head series, free disk, compaction, and logs.
- [ ] Freshness and coverage checks validate **expected series**, never health endpoints alone.
- [ ] Short outage/restart recovery tested; sender continues local scraping, drains queues, and RPO/RTO limits are documented.
- [ ] Team recognizes finite WAL/queue limits and keeps gap/backfill plans ready.
- [ ] Sample reconciliation compares identical timestamps across sender and receiver accounting for `external_labels`.
- [ ] Counter resets, out-of-order/duplicates, histograms, exemplars, and metadata verified as required.
- [ ] Alerts watch network saturation, CPU/RAM, disk I/O, and series churn.
- [ ] Independent monitoring stays online even if sender or receiver Prometheus fails.

### 18.5. Rollout and Rollback

- [ ] End-to-end tests passed in staging/canary using bounded test labels.
- [ ] Traffic ramped gradually while monitoring sample rates, queue lag, Head series, and errors.
- [ ] Clear rollback procedure exists for sender config, receiver flag, or proxy route.
- [ ] Rollback safeguards live TSDB volumes and WALs without destructive wipes.
- [ ] Docker Compose demos never treated as production readiness proof.
- [ ] Test results and runbook ownership recorded prior to go-live.

## 19. Official References and Conclusion

Always match documentation to your **running Prometheus version**, especially as message formats, flags, queue options, and Remote Write 2.0 evolve:

- [Prometheus — HTTP API, Remote Write Receiver](https://prometheus.io/docs/prometheus/latest/querying/api/#remote-write-receiver) — enabling flag, endpoint, and warning against generic push-based ingestion.
- [Prometheus — Storage integrations](https://prometheus.io/docs/prometheus/latest/storage/#remote-storage-integrations) — remote write/read roles and sender/receiver architecture.
- [Prometheus — Configuration: remote_write](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#remote_write) — URL, write relabeling, `protobuf_message`, queues, auth, and TLS.
- [Prometheus — Server command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/) — `--web.enable-remote-write-receiver` and accepted Protobuf message flags.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/) — WAL readers, shard queues, retries, memory sizing, and outage limits.
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/) — v1 Protobuf, Snappy compression, and HTTP semantics.
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/) — `io.prometheus.write.v2.Request`, compatibility, and acknowledgment headers; verify experimental status per version.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/) — metric + label identity and timestamps.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range vectors, lookback, and staleness.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `count_over_time`, `timestamp`.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — TSDB WAL/chunks/blocks, compaction, and retention.
- [Prometheus — Pushgateway best practices](https://prometheus.io/docs/practices/pushing/) — proper Pushgateway scenarios.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/) — trust boundaries, HTTP endpoints, authentication, and operational risk.

**Conclusion:** Prometheus **can receive Remote Write** when the receiver process runs `--web.enable-remote-write-receiver` and senders post compliant Protobuf/HTTP payloads to **`POST /api/v1/write`**. Even then, the receiver stores data in its own **local TSDB**, never becoming a distributed storage cluster or a replacement for pull scraping. The pipeline remains subject to **WAL/queue/retry bounds, external labels, write relabeling, timestamp rules, and finite backlog horizons**; production deployments must **secure the write endpoint**, observe both **sender and receiver**, verify freshness and coverage, and know when to graduate to a dedicated remote storage backend. **Enabling the endpoint is only the prerequisite; delivering accurately, storing reliably, querying completely, and operating safely define completion.**
