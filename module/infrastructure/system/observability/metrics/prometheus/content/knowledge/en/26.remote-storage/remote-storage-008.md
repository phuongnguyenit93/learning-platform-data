# Remote Write Protocol Compatibility, Native Histograms, and Metadata

A Prometheus instance scrapes payment API metrics, writes them to its local TSDB, and forwards them to long-term storage via **Remote Write**. A Grafana dashboard queries that long-term store to compute 30-day SLOs. After switching from classic histograms to native histograms, p95 still renders in local Prometheus, while p95 from the remote backend comes back empty. Another team sees Counter values arrive, yet the backend displays no metric TYPE, HELP, or UNIT. That is not necessarily a network bug: **Remote Write protocol versions, Protobuf schemas, histogram support, metadata policies, and receiver capabilities can all diverge**.

This lesson belongs to the **Remote Storage** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. It connects the data model, scraping, relabeling, PromQL, recording/alerting rules, TSDB, and Grafana to the sample delivery contract. The focus is **compatibility between sender and receiver**, rather than merely plugging in a <code>remote_write</code> URL and assuming data stays in sync.

> **Version scope:** per Prometheus documentation reviewed in December 2026, the Remote Write 1.0 specification was published in April 2023, while Remote Write 2.0 **2.0-rc.7 (October 2026)** remains marked **experimental**. Depending on the deployed Prometheus and remote backend versions, compatibility varies. Always lock down sender version, receiver version, Protobuf message, compression, and feature flags in a test record before modifying production.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Remote Write** from scraping, remote read, federation, OTLP, and TSDB snapshots.
2. Explain the core requirements of Remote Write 1.0: **HTTP POST + Protobuf + Snappy block**, headers, and timestamps.
3. Compare <code>prometheus.WriteRequest</code> with <code>io.prometheus.write.v2.Request</code> without confusing HTTP version headers with Protobuf schemas.
4. State the compatibility implications and experimental status of the current Remote Write 2.0 specification.
5. Understand native histograms and NHCB versus classic histograms, along with feature gates from scrape through sender/receiver/query.
6. Distinguish **metric metadata** (TYPE, HELP, UNIT) from labels/samples, including how v1 metadata uses a separate delivery path.
7. Understand v2's ability to carry metadata, native histograms, and start timestamps inline, and why having a field in the schema does not guarantee receiver persistence.
8. Inspect <code>X-Prometheus-Remote-Write-*-Written</code> response headers to catch receivers that fake success while discarding data.
9. Design backward compatibility and a v1 → v2 migration workflow driven by a capability matrix rather than guessing from HTTP 200.
10. Understand retries, partial writes, 4xx/5xx, asynchronous 202, queues/WAL, and data-loss risks.
11. Configure <code>remote_write</code>, <code>protobuf_message</code>, <code>send_native_histograms</code>, and <code>metadata_config</code> according to version constraints.
12. Build a safe verification lab using Counters, classic histograms, native histograms, exemplars, and metadata, including remote readback.
13. Monitor queue lag and dropped/failed/retried samples, and detect local-vs-remote discrepancies.
14. Prepare an upgrade/rollback checklist while safeguarding credentials, external labels, and cardinality costs.

## 2. Where Does Remote Write Fit in the Architecture?

~~~mermaid
flowchart LR
    APP["App / exporter"] -->|"/metrics, scrape"| P["Prometheus<br/>Local TSDB + WAL"]
    P -->|remote_write| Q["Queue / shards<br/>Protobuf + compression"]
    Q -->|HTTP POST| R["Remote Write receiver<br/>long-term backend"]
    R --> B["Storage / query API"]
    B --> G["Grafana long-term"]
    P -->|PromQL| L["Grafana local / alerts"]
~~~

Different paths obey different contracts:

| Data Path | Initiator | Data Format | Purpose |
|---|---|---|---|
| Scrape <code>/metrics</code> | Prometheus → exporter | Text/OpenMetrics/Protobuf via negotiation | Pull metrics into TSDB |
| Remote Write | Prometheus or agent → receiver | HTTP POST, compressed Protobuf | **Forward samples and related info** to a receiver |
| Remote Read | Prometheus → remote reader | Dedicated remote read API | Read raw series back from a backend |
| Query API | Grafana/client → Prometheus/backend | HTTP/JSON PromQL | Return query evaluation results |
| Federation <code>/federate</code> | Another Prometheus → federation endpoint | Metric exposition | Pull a selected subset of series |
| OTLP | OTel Collector → OTLP receiver | Dedicated OTLP protocol | Receive telemetry, not PRW payloads |
| Snapshot | Administrator → TSDB admin API | Local TSDB copy | Backup, not live streaming |

**Remote Write does not turn every sample into an individual HTTP request.** The sender typically reads the WAL, batches samples across shard queues, and pushes batches to the endpoint. Likewise, do not confuse Remote Write with PromQL queries: **raw samples and histograms are shipped**, whereas recorded metrics created by recording rules are separate generated series.

## 3. Terminology and Contracts to Align On

| Term | Exact Meaning in This Lesson |
|---|---|
| **Sender** | Process constructing and transmitting Remote Write requests |
| **Receiver** | Endpoint accepting, decoding, validating, storing, or forwarding payloads |
| **Time series** | Series identity defined by metric name + label set |
| **Sample** | Numeric value with timestamp; typically <code>float64</code> in v1 |
| **Native histogram sample** | A single sample representing a distribution with count/sum/buckets/schemas |
| **Exemplar** | Attached observation example, optionally carrying a trace ID |
| **Metric metadata** | TYPE, HELP, UNIT; describes the metric family rather than numeric samples |
| **Start timestamp** | Start time of a Counter/cumulative histogram lifecycle when provided by the source |
| **Protobuf message** | Serialized binary schema, **distinct from HTTP version header strings** |
| **Remote write queue** | Buffer/shards reading the WAL and sending batches |
| **Long-term backend** | Receiving store with independent retention, indexing, and query layer—not an extension of local TSDB |

A receiver **accepting an HTTP connection** does not prove it **understands every data type**. Separate four compatibility layers: transport, Protobuf schema, data semantics, and post-ingest readback/queryability.

## 4. Remote Write 1.0: Basic Wire Format

The Remote Write 1.0 specification defines:

~~~http
POST /path-provided-by-receiver HTTP/1.1
Content-Type: application/x-protobuf
Content-Encoding: snappy
X-Prometheus-Remote-Write-Version: 0.1.0
User-Agent: sender-name/version

<Snappy block-compressed protobuf payload>
~~~

Key points to remember:

- The payload is **binary Google Protocol Buffers**, not JSON or Prometheus text exposition format.
- v1 compression is **Snappy block format**, **not** Snappy framed format.
- HTTP method is **POST**, while the URL path is chosen by the receiver; <code>/api/v1/write</code> is Prometheus's receiver path, **not a mandatory path for every backend**.
- Message timestamps are <code>int64</code> **milliseconds since the Unix epoch**, not seconds.
- Float sample values use type <code>double</code> (<code>float64</code>).
- The header <code>X-Prometheus-Remote-Write-Version: 0.1.0</code> is a historical compatibility header for v1, **not** proof of a Protobuf v2 payload.

### Minimal v1 Schema

~~~protobuf
message WriteRequest {
  repeated TimeSeries timeseries = 1;
  reserved 2;
  reserved 3;
}

message TimeSeries {
  repeated Label labels = 1;
  repeated Sample samples = 2;
}

message Label {
  string name = 1;
  string value = 2;
}

message Sample {
  double value = 1;
  int64 timestamp = 2; // Unix milliseconds
}
~~~

This is the **minimal structure in the v1 specification**. Modern implementations may add extensions for native histograms, exemplars, and metadata, but **the core v1 spec does not require every receiver to understand those extensions**.

## 5. What Does Remote Write 2.0 Change?

Remote Write 2.0 introduces a new message:

~~~text
io.prometheus.write.v2.Request
~~~

Replacing the historical message:

~~~text
prometheus.WriteRequest
~~~

Notable capabilities:

1. **Symbol table / string interning:** repeated strings such as label names, label values, and metadata can be referenced by index to shrink payload size.
2. **Metric metadata attached to time series:** type, HELP, and UNIT travel alongside series rather than relying on the older separate metadata push loop.
3. **Native histograms** become a first-class structure sent directly, without exploding into many classic <code>_bucket</code> series.
4. **Exemplars** are represented per series with clearer semantic constraints.
5. **Optional start timestamps** for Counters and cumulative histograms, capturing Counter lifecycle starts when exposed by the source.
6. **Written-count response headers** report how many float samples, histograms, and exemplars the receiver actually persisted.
7. **Content negotiation via <code>Content-Type;proto=...</code>**, plus semantic modes <code>none</code>, <code>stateless</code>, and <code>stateless-st</code> in the current spec.

**Not every sender or receiver version supports all of the capabilities above.** Having `SHOULD` language or optional fields in the spec does not guarantee a backend preserves every piece of metadata. At the time of writing, Remote Write 2.0 remains an **experimental RC spec**, so verify everything on your exact deployed release.

## 6. Comparing v1 and v2 for Compatibility Planning

| Attribute | V1 <code>prometheus.WriteRequest</code> | V2 <code>io.prometheus.write.v2.Request</code> |
|---|---|---|
| Role | Compatibility with legacy receivers | Modern message for updated receivers |
| Primary schema | TimeSeries + Labels + float Samples | Symbol table + label refs + Samples/Histograms/Exemplars/Metadata |
| Common Content-Type | <code>application/x-protobuf</code> | <code>application/x-protobuf;proto=io.prometheus.write.v2.Request</code> |
| Base compression | Snappy block | Snappy block; 2.0-rc.7 also permits gzip/zstd if both sides support it |
| Float samples | Yes | Yes |
| Native histograms | Implementation-dependent extension, often needs <code>send_native_histograms: true</code> | Standard schema member; Prometheus v2 sender does not need a separate send flag |
| Metadata | Core v1 spec ignores metadata fields; Prometheus uses a separate metadata channel | Metadata travels inside v2 TimeSeries |
| Exemplars | Implementation-dependent extension | Official schema field; still requires sender exemplar scraping/config |
| Start timestamp | Not part of core v1 schema | Optional field for Counters/cumulative histograms |
| Written-count headers | Not required by v1 spec | Required by v2 spec for synchronous receivers; async 202 exceptions |
| Maturity | Published 1.0 (2023) | 2.0-rc.7 experimental (Oct 2026) |

**Do not think v2 is merely changing a header from <code>0.1.0</code> to <code>2.0.0</code>.** It alters the **Protobuf schema**, metadata semantics, and write acknowledgments. A receiver decoding the wrong schema may interpret it as an **empty message**, creating a dangerous compatibility failure if you only look at HTTP status codes.

## 7. Four-Layer Compatibility: Never Stop at HTTP 200

Verify in sequence:

~~~mermaid
flowchart TD
    A["Sender configures remote_write"] --> B{"Endpoint + TLS/auth + HTTP POST?"}
    B -->|No| C["Fix URL/network/permissions"]
    B -->|Yes| D{"Content-Type/Encoding/Protobuf valid?"}
    D -->|No| E["415/400 or risk of empty decode"]
    D -->|Yes| F{"Receiver accepts each data type?"}
    F -->|No| G["Native histograms/metadata/exemplars rejected or dropped"]
    F -->|Yes| H{"Receiver writes and queries read back?"}
    H -->|No| I["Check response counts, backend logs, query path"]
    H -->|Yes| J["Compatibility canary PASS"]
~~~

| Layer | Evidence Required | Failure Examples |
|---|---|---|
| **Transport** | TLS/auth, DNS, HTTP 2xx/4xx/5xx, request path | 401, 403, 404, timeout |
| **Wire protocol** | Compression + <code>Content-Type;proto=</code> + version | 415; misdecoded message |
| **Data semantics** | Histograms, metadata, exemplars, start timestamps | Float Counter arrives but histogram is missing |
| **Storage / query** | Written-counts and backend readback of raw hist/TYPE/HELP/UNIT | Receiver accepts batch but backend query returns wrong data |

A system can **PASS transport while FAILING at the data layer**. Running only <code>curl -I https://remote.example/...</code> does not prove Remote Write works: HEAD sends no valid Protobuf batch, and a reverse proxy may return 200 even when the backend fails to parse payloads.

## 8. Content-Type Disambiguates the Schema

Per Remote Write 2.0-rc.7, v1 and v2 are distinguished via the <code>proto</code> parameter in <code>Content-Type</code>:

~~~http
# Legacy-compatible form:
Content-Type: application/x-protobuf

# Explicit v1 declaration:
Content-Type: application/x-protobuf;proto=prometheus.WriteRequest

# V2:
Content-Type: application/x-protobuf;proto=io.prometheus.write.v2.Request
~~~

A v2-capable receiver must inspect Content-Type to pick the **right decoder**. An older v1 receiver might check only the base media type and decode every request as <code>prometheus.WriteRequest</code>; for v2 payloads, because fields 2 and 3 were reserved specifically for safety, the message can parse like an **empty payload**, causing the server to return false success while silently losing samples.

**Guardrail:** when sending sync v2 batches, require the receiver to return the corresponding written-count headers; if a 2xx response other than <code>202 Accepted</code> lacks **all written-count headers**, treat it as a serious compatibility red flag rather than marking migration PASS.

### Do Not Override Reserved Headers

<code>Content-Type</code>, <code>Content-Encoding</code>, <code>X-Prometheus-Remote-Write-Version</code>, and <code>User-Agent</code> are managed by the Remote Write client. Never spoof them inside <code>remote_write.headers</code> to trick a receiver; set **<code>protobuf_message</code>** and compression options supported by your Prometheus release.

## 9. Content-Encoding: Version Boundaries for Snappy, gzip, and zstd

Remote Write 1.0 requires:

~~~http
Content-Encoding: snappy
~~~

And must use **Snappy block format**. Never send text exposition, JSON, or a Snappy framed stream to an endpoint expecting Protobuf/Snappy block.

**Remote Write 2.0-rc.7** currently permits:

| Encoding | V1 <code>prometheus.WriteRequest</code> | V2 <code>io.prometheus.write.v2.Request</code> |
|---|---|---|
| <code>snappy</code> | **Required**, block format | **Mandatory to support** on both sender and receiver |
| <code>gzip</code> | **Invalid** for legacy message | Allowed if both endpoints support it |
| <code>zstd</code> | **Invalid** for legacy message | Allowed if both endpoints support it |

Permitting gzip/zstd in the spec **does not imply** your current Prometheus binary exposes flags to pick them, or that your backend implements them. Unless negotiated and verified, keep Snappy for interoperability and benchmark compression only with concrete evidence. V2 receivers must support Snappy; gzip/zstd support is optional.

If a receiver rejects Content-Type or Content-Encoding, v2 specifies **415 Unsupported Media Type**. Older receivers may return 400 on unrecognized payloads. Avoid auto-probing encodings continuously in production without a tested fallback mechanism.

## 10. Version Header Is Not the Protobuf Selector

~~~http
X-Prometheus-Remote-Write-Version: 0.1.0
~~~

This historical header was used with 1.x receivers. Under spec 2.0, a v2 sender may send:

~~~http
X-Prometheus-Remote-Write-Version: 2.0.0
~~~

However, decoding depends on **Content-Type and message schema**, not solely the version header. Therefore:

- Do not manually overwrite this header to "upgrade" a v1 payload.
- Do not assume a receiver supports native histograms just because it returns a version string.
- Do not assume <code>/api/v1/write</code> implies Protobuf v1 or that a path containing <code>/v2/</code> guarantees v2; **endpoint paths are chosen per receiver**.
- Verify the sender's <code>protobuf_message</code> alongside the backend's actual API compatibility matrix.

## 11. V2 Written-Count Response Headers

The v2 spec adds three non-negative integer headers:

~~~http
X-Prometheus-Remote-Write-Samples-Written: 120
X-Prometheus-Remote-Write-Histograms-Written: 7
X-Prometheus-Remote-Write-Exemplars-Written: 3
~~~

**These are example response headers**, not live output from a server. Each counts:

| Header | Counts |
|---|---|
| <code>Samples-Written</code> | Number of float samples successfully written |
| <code>Histograms-Written</code> | Number of histogram samples successfully written |
| <code>Exemplars-Written</code> | Number of exemplars successfully written |

In a synchronous v2-compliant receiver, headers reflect per-type acceptance. Sending a v2 request containing **7 histogram samples** and receiving <code>Histograms-Written: 0</code> indicates an error or rejection; never close a change ticket solely on HTTP 2xx.

### Crucial Exception: <code>202 Accepted</code>

An asynchronous receiver may return **202 Accepted**: the request has been queued for deferred processing, which **does not yet mean all samples are persisted and queryable**. In that case, **written-count headers may be absent** because writing has not completed.

For v1 messages or older receivers, these headers may also be absent under the legacy spec; **never interpret missing headers uniformly as zero across all versions**. For synchronous v2 responses, however, missing all written-count headers signals a compatibility or decoding issue needing investigation.

## 12. Partial Writes Are Not Whole-Batch Success

Consider a batch containing:

~~~text
125 valid float samples
  5 float samples with invalid timestamps
  7 native histogram samples
  3 exemplars
~~~

A receiver might persist part of the batch and reject the rest. Under the v2 spec:

- Never report synchronous 2xx success if any portion is known **not to have been written completely**.
- Receivers may return **4xx** for invalid or unsupported items while still reporting accepted counts via written-count headers.
- Specific retryable codes behave differently: **429** (overload, sender retry policy) and **5xx** (server error, retry with backoff).
- For **4xx other than exceptions like 429/415**, do not retry endlessly; fix the source data, schema, or limits.
- For **415**, senders may renegotiate Content-Type/Encoding if a safe, lossless fallback is implemented.

Never assume "retrying the whole batch" is harmless after a partial write. Receivers may deduplicate or reject duplicate/out-of-order writes depending on version and policy; senders must obey protocol retry semantics and track error counters.

## 13. Sender Configuration: Selecting the Message Explicitly

Prometheus exposes <code>remote_write[].protobuf_message</code>. Per current config docs, the default remains **<code>prometheus.WriteRequest</code>** to maintain compatibility with older receivers.

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-vn
    replica: prometheus-a

remote_write:
  - name: longterm-legacy
    url: https://receiver.example.internal/api/v1/write
    protobuf_message: prometheus.WriteRequest
    remote_timeout: 30s
    send_native_histograms: false
    send_exemplars: false
    metadata_config:
      send: true
      send_interval: 1m
~~~

**Illustrative YAML only—do not apply directly to production.** Before deploying, add proper TLS/auth, real endpoints, secret management, and verify the backend accepts v1. <code>external_labels</code> identify clusters and replicas in long-term storage, though misconfiguration can cause series collisions or break HA deduplication.

### Switching to v2 After Receiver Verification

~~~yaml
remote_write:
  - name: longterm-v2-canary
    url: https://v2-receiver.example.internal/api/v1/write
    protobuf_message: io.prometheus.write.v2.Request
    remote_timeout: 30s
~~~

On a **v2-capable Prometheus sender**, the v2 message carries metadata and native histograms under the v2 contract. **Do not** rely on <code>send_native_histograms: true</code> for v2 messages; per current docs, that flag is a no-op with v2.

Never point two `remote_write` destinations into the **same tenant/ingest pipeline** solely to compare v1 vs. v2 without controlling duplicate samples, ingestion costs, and HA deduplication. Canaries work best against an isolated tenant/backend or synthetic series with dedicated labels.

## 14. Prerequisites for Native Histograms From Scrape to Remote

Native histograms do not magically appear just by switching the remote write schema:

~~~mermaid
flowchart LR
    A["Client library / exporter<br/>exposes native hist"] --> B{"Scrape config<br/>accepts native hist?"}
    B -->|No| C["Local TSDB lacks native samples"]
    B -->|Yes| D["Local TSDB stores native hist"]
    D --> E{"Remote Write message"}
    E -->|V1 + send_native_histograms| F["Native hist extension"]
    E -->|V2| G["V2 Histogram"]
    F --> H{"Receiver decodes + stores hist?"}
    G --> H
    H -->|No| I["Lost/rejected histograms or mismatch"]
    H -->|Yes| J["Remote query reads histograms"]
~~~

According to Prometheus Native Histograms docs: native histograms arrived experimentally in **v2.40** behind a feature flag and became **stable in v3.8**. Even so, **scraping native histograms** still requires enabling **<code>scrape_native_histograms</code>** in corresponding 3.x releases; starting in **v3.9**, `--enable-feature=native-histograms` is no longer effective and scraping must be configured explicitly. Docs note that **starting in v4**, both scraping and sending native histograms will default to true; never apply future-version expectations to a live 3.x cluster.

### Example Scrape + Histogram-Capable v1 Remote Write

~~~yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    scrape_native_histograms: true
    static_configs:
      - targets: ["checkout:8080"]

remote_write:
  - name: histogram-v1-lab
    url: https://receiver.example.internal/api/v1/write
    protobuf_message: prometheus.WriteRequest
    send_native_histograms: true
~~~

This is a **lab configuration** for releases supporting both flags. The v1 receiver must be **verified** to accept the native-histogram extension. Enabling it toward a float-only receiver can result in silent drops or rejections. If the receiver lacks support, choose an intentional migration path rather than assuming v1 handles histograms everywhere.

## 15. Three Distinct Layers of Native Histogram Compatibility

| Layer | What to Verify | Impact if Missing |
|---|---|---|
| **Instrumentation / exposition** | Library/exporter emits native histograms and scrape negotiation succeeds | Only classic buckets exist, or metric is missing |
| **Local Prometheus ingestion** | Version/flags, <code>scrape_native_histograms</code>, TSDB stores histogram | Local queries lack histogram samples |
| **Remote write + receiver** | V1 extension or v2 message + receiver stores and queries native histograms | Local sees them while remote misses or errors |

Never use <code>up=1</code> as proof that native histograms were ingested: <code>up</code> merely confirms the scrape succeeded. Query the **actual histogram metric** and inspect sample types locally and remotely alongside queue/HTTP telemetry.

## 16. How Classic Histograms Differ From Native Histograms on the Wire

A classic histogram is stored as **multiple float time series**:

~~~text
http_request_duration_seconds_bucket{le="0.1",service="checkout"} 120
http_request_duration_seconds_bucket{le="0.3",service="checkout"} 900
http_request_duration_seconds_bucket{le="+Inf",service="checkout"} 1000
http_request_duration_seconds_sum{service="checkout"} 175.4
http_request_duration_seconds_count{service="checkout"} 1000
~~~

A native histogram represents an **entire distribution observation at a timestamp** in a single histogram sample carrying count/sum, buckets, schema, and reset info. Never treat a native histogram like a simple `float64`; it requires compatible message decoders and storage.

| Attribute | Classic Histogram | Native Histogram |
|---|---|---|
| Data layout | Multiple <code>_bucket</code>, <code>_sum</code>, <code>_count</code> float series | Single histogram sample per metric/labelset |
| Atomicity | Bucket series may be transmitted separately | Histogram sample is more atomic |
| Series count | Scales by buckets × labelsets | One series, though samples can hold many buckets |
| Cost | High label/series and float sample count | Depends on schema/resolution/bucket count—not free |
| PromQL p95 | <code>histogram_quantile(0.95, sum by(le,service)(rate(..._bucket[5m])))</code> | <code>histogram_quantile(0.95, sum by(service)(rate(...[5m])))</code> |
| Remote compatibility | Float samples widely supported | Requires end-to-end histogram support |

### PromQL Examples for Both Types

~~~promql
# Classic hist:
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)

# Native hist (illustrative metric name, no _bucket suffix):
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Do not group by <code>le</code> in native histogram aggregations as if it were a classic bucket series. Conversely, do not query a native metric name directly when the exporter only emits classic histograms.

## 17. Native Histograms with Custom Buckets (NHCB)

**NHCB** is a native histogram using custom bucket boundaries, which can be produced by **converting classic histograms at scrape/ingest time**. It stores histograms natively (fewer series) while sources remain instrumented with classic boundaries. NHCB differs from standard exponential-bucket native histograms; do not assume every receiver or query engine implements NHCB schemas.

Pipeline flow:

~~~text
Exporter: classic histogram _bucket/_sum/_count
  ↓ Prometheus scraper converts classic → NHCB (if config/version supports)
Local TSDB: native histogram custom buckets
  ↓ Remote Write v2 or v1 extension
Receiver: must support NHCB, not just exponential native histograms
~~~

**Compatibility trap:** a backend claiming "native histogram support" tested only with exponential schemas can still fail on NHCB. Test **both variants** if your workload uses both.

### Backward Compatibility for Classic-Only Backends

Current Prometheus releases include an **experimental** option:

~~~yaml
remote_write:
  - name: old-backend
    url: https://receiver.example.internal/api/v1/write
    protobuf_message: prometheus.WriteRequest
    convert_nhcb_to_classic: true
~~~

<code>convert_nhcb_to_classic</code> converts NHCB back into classic float series **after <code>write_relabel_configs</code>**, allowing legacy receivers to ingest them. Keep in mind:

- It is **experimental** and depends on Prometheus version.
- It is **not** a general converter for arbitrary exponential native histograms.
- It can increase series counts, sample rates, and remote ingestion costs.
- If the scraper simultaneously preserves classic series alongside converted NHCB series, you can generate **duplicate data**; filter one path deliberately and verify label identities.
- Label changes, bucket layout updates, or restarts can affect consistent series representation.

**Never enable conversion blindly just because remote p95 is blank.** First confirm local TSDB contains NHCB, verify receiver schema support and whether downstream queries expect classic or native, and validate semantics and cost in staging.

## 18. What Exactly Is Metric Metadata?

Metric exposition may include:

~~~text
# HELP http_requests_total Total number of HTTP requests processed.
# TYPE http_requests_total counter
# UNIT http_request_duration_seconds seconds
~~~

The snippet above illustrates **metadata lines**, not a single valid exposition payload mixing arbitrary metric names. In practice, HELP/TYPE/UNIT must match the **same metric family**. A consistent example:

~~~text
# HELP http_request_duration_seconds HTTP request duration.
# TYPE http_request_duration_seconds histogram
# UNIT http_request_duration_seconds seconds
~~~

| Component | Meaning | What It Is Not |
|---|---|---|
| **TYPE** | Counter, Gauge, Histogram, Summary, etc. | A label value like <code>type="counter"</code> |
| **HELP** | Metric description string | A sample or alert annotation |
| **UNIT** | Standard unit (seconds, bytes, etc.) | A sample value or a label named <code>unit</code> |
| **Start timestamp** | Lifecycle start of a Counter/cumulative histogram when available | Current sample timestamp |
| **Exemplar** | Illustrative observation, optionally carrying a trace ID | HELP/TYPE metadata |

Metadata lets receivers distinguish metric types and powers UI catalogs, validation, and conversions. Losing metadata **does not necessarily lose float samples**, but can leave a receiver unsure whether a metric is a Counter or Gauge. For native histograms, type or schema confusion can break ingestion or queries outright.

### Warning on <code>__type__</code> / <code>__unit__</code>

Prometheus has experimental features around internal labels representing type and unit. Never assume a receiver injecting labels like <code>__type__</code>/<code>__unit__</code> is part of the default Remote Write 1.0 contract. Wire metadata and **series-identifying labels** are distinct concepts; if a backend maps metadata into labels, document it clearly because it affects series cardinality and identity.

## 19. Metadata in v1: Core Spec vs. Prometheus Implementation

In the **Remote Write 1.0 specification**, the core Protobuf <code>WriteRequest</code> **reserves field 3**; metadata is not required in the core v1 message.

However, Prometheus's implementation uses **extension field 3 to carry metadata inside <code>WriteRequest</code>** and typically transmits metadata in **separate batches on their own cadence**, even though that field sits **outside the core 1.0 spec**. This **does not require a separate HTTP endpoint** apart from sample delivery. In current <code>remote_write</code> config with <code>prometheus.WriteRequest</code>:

~~~yaml
remote_write:
  - name: v1-with-metadata
    url: https://receiver.example.internal/api/v1/write
    protobuf_message: prometheus.WriteRequest
    metadata_config:
      send: true
      send_interval: 1m
      max_samples_per_send: 2000
~~~

Here <code>metadata_config</code> tunes **batching and send intervals for Prometheus's legacy v1 metadata mechanism**, which may evolve across releases. If the receiver ignores the extension field or lacks a metadata store/catalog, float samples still succeed while TYPE/HELP/UNIT are missing on the backend.

**Never infer from "v1 core proto omits metadata" that "Prometheus v1 cannot send metadata at all."** Conversely, never assume `send: true` guarantees every backend stores and queries metadata. Verify receiver support and readback directly.

## 20. Metadata in v2: Bundled Inside Series Messages

With <code>io.prometheus.write.v2.Request</code>, each TimeSeries includes a <code>Metadata</code> field carrying type, HELP, and UNIT via the symbol table.

~~~text
Request
 ├─ symbols[]             ← deduplicated strings
 └─ timeseries[]
      ├─ labels_refs[]    ← label names/values via indices
      ├─ samples[] or histograms[]
      ├─ exemplars[]
      └─ metadata         ← TYPE / HELP / UNIT
~~~

According to current Prometheus config documentation, under v2 **metadata is always sent inline via the v2 mechanism**, and <code>metadata_config</code> (meant for v1) does not toggle or control v2 metadata.

However, **always included in the message** does not mean the sender possesses complete TYPE/HELP/UNIT from upstream. If an exporter omits HELP, or a recording rule produces a metric without full metadata, those fields may be empty or unknown depending on mode; receivers must handle this validly per spec and policy.

### Consequences of Inconsistent Metadata

Suppose two exporters expose `queue_depth`, one typed as Gauge and the other as Counter. When labels/metric names converge in a backend, enforcing metadata can expose contract violations or cause the receiver to reject writes.

**Fix:** standardize metric names, types, and units across instrumentation and service owners. Never set `metadata_config.send: false` just to hide a TYPE conflict, because PromQL `rate()` and alert semantics will still misfire on the wrong metric type.

## 21. <code>start_timestamp</code> and Counter Semantics

Remote Write v2 can transmit the <code>start_timestamp</code> of a Counter or cumulative histogram whenever the source exposes or the sender synthesizes a valid start point.

~~~text
Counter starts lifecycle at T0
T1: value = 40
T2: value = 55
T3: value = 70

Sample timestamp = T1, T2, T3
Start timestamp  = T0 (when valid info exists)
~~~

This timestamp is **not equal** to the sample timestamp. It tells backends when a cumulative measurement began, aiding systems that compute resets/rates using start times.

Per the current v2 spec:

- It is **optional in default mode**, though encouraged for Counter-like types.
- A zero value means **not provided**.
- <code>stateless-st</code> mode requires `start_timestamp` on specified Counter/cumulative types, excluding staleness markers.
- Receivers may enforce policies requiring start timestamps and reject requests lacking them rather than accepting everything by default.
- The sender **cannot accurately fabricate** a Counter's start time if the exporter does not publish lifecycle timing.

Notably, <code>start_timestamp</code> **does not invalidate** PromQL `rate()` or sample-based Counter reset handling. Both mechanisms serve related but distinct roles; verify your remote query engine's semantics.

## 22. Exemplars Are Not Metric Family Metadata

An exemplar accompanies an individual observation, often carrying a trace ID:

~~~text
# Conceptual illustration, not a literal Remote Write payload.
service="checkout"
histogram sample: latency distribution at T1
exemplar: trace_id="abcd...", value=0.82, timestamp=T1
~~~

In v2, exemplars reside inside TimeSeries. In v1, exemplars are an extension requiring explicit sender and receiver support. Prometheus exposes <code>send_exemplars</code> (defaulting to false per current docs); if local exemplar storage/scraping is off or instrumentation emits no exemplars, enabling the flag **will not invent trace IDs**.

Verify both paths:

1. **Metric distribution:** histogram samples match expectations.
2. **Exemplar linkage:** exemplar trace IDs, labels, and timestamps reach the remote store and work in queries/UI.

Exemplars can contain sensitive identifiers. Only forward approved trace IDs and labels; never pack raw user IDs, emails, or request payloads into exemplars.

## 23. <code>none</code>, <code>stateless</code>, and <code>stateless-st</code> Modes

The v2-rc.7 specification defines modes that tighten the data contract:

| Mode | Key Requirements | When Useful |
|---|---|---|
| <code>none</code> or omitted <code>mode</code> | Baseline v2 message; several fields are only SHOULD/MAY | Receiver tolerates flexible payloads |
| <code>stateless</code> | `Metadata.type` provided, exemplars paired with samples/histograms, classic histograms represented as NHCB per mode rules | Backend requires self-contained typed metrics |
| <code>stateless-st</code> | Includes all stateless rules **plus `start_timestamp`** on cumulative metrics | Backend relies strictly on start-time semantics |

Corresponding `Content-Type` headers:

~~~http
Content-Type: application/x-protobuf;proto=io.prometheus.write.v2.Request
Content-Type: application/x-protobuf;proto=io.prometheus.write.v2.Request;mode=stateless
Content-Type: application/x-protobuf;proto=io.prometheus.write.v2.Request;mode=stateless-st
~~~

**Note:** these are **experimental specification modes**. Never assume a given Prometheus binary exposes a `mode: stateless-st` YAML key under `remote_write`; verify the exact config schema of your sender or proxy. Receivers requiring a mode may return 415 if unmet.

## 24. Often-Overlooked v2 TimeSeries Constraints

To implement or validate v2 senders and receivers accurately, respect these rules:

- <code>labels_refs</code> encodes label names/values as indices into the Request's symbol table, which must be decoded cleanly.
- A TimeSeries **should not carry only labels + metadata** with no samples, histograms, or exemplars in normal mode; `stateless` mode is stricter.
- A single TimeSeries message must not mix **float samples** and **histogram samples** simultaneously; when a series identity historically spans both types, emit separate TimeSeries messages per spec.
- Exemplars carry timestamps; in `stateless` mode they must accompany a TimeSeries containing a sample or histogram.
- Timestamps are **Unix milliseconds**; passing seconds instead puts data back in 1970, causing backend out-of-range rejections.
- Missing or invalid metric types can trigger rejections on strictly typed receivers; `stateless` mode defines Gauge/Counter inference rules for certain untyped metrics.
- Within the same series, samples must arrive **in timestamp order** for receivers that disallow out-of-order ingestion.

None of these wire/semantic constraints can be verified by hitting a health endpoint with `curl GET`.

## 25. Prometheus Also Has a Remote Write Receiver, Though It Is Not Every Long-Term Backend

Prometheus Server can act as a Remote Write receiver via the flag:

~~~text
--web.enable-remote-write-receiver
~~~

When enabled on supported versions, the default endpoint is typically:

~~~http
POST /api/v1/write
~~~

Per HTTP API documentation, Prometheus's receiver suits **controlled, low-volume use cases** and is **not recommended for turning Prometheus into a distributed push-ingestion cluster replacing scraping**.

Current CLI docs also document:

~~~text
--web.remote-write-receiver.accepted-protobuf-messages
~~~

Supported values include:

~~~text
prometheus.WriteRequest
io.prometheus.write.v2.Request
~~~

In current releases, the default accepted list may include only **<code>prometheus.WriteRequest</code>**. To accept v2 in a lab receiver, check the server version and accepted-messages flag explicitly rather than assuming enabling the receiver covers v2.

### Three Server Roles to Distinguish

| Role | Example | Notes |
|---|---|---|
| Prometheus scrape / remote sender | Prometheus Server or Agent | Reads WAL and pushes batches via queues |
| Prometheus Remote Write receiver | Prometheus Server with receiver flag enabled | Intended for targeted/limited traffic; local TSDB |
| Dedicated long-term backend | Mimir, Cortex, VictoriaMetrics, or compatible cloud service | Dedicated receiver semantics, retention, deduplication, tenancy, query API, and docs |

**Product branding or claiming "Prometheus-compatible" is not enough** to guarantee support for Remote Write v2, NHCB, exemplars, metadata, or written-count headers. Check release docs and verify in an isolated tenant.

## 26. Pre-Upgrade Sender–Receiver Compatibility Matrix

| Sender | Receiver | Initial Assessment | What Must Be Tested |
|---|---|---|---|
| V1 message + float samples | Core v1 receiver | High compatibility likelihood | HTTP, timestamps, labels, query readback |
| V1 + native histogram extension | Float-only v1 receiver | **No guarantee** histograms persist | Histogram counts/errors, remote readback |
| V1 + `metadata_config` | Sample-only v1 receiver | Floats arrive, metadata may drop | TYPE/HELP/UNIT readback |
| V2 message | V1-only decoder | **Incompatible**, false-success risk | Content-Type, 415, written headers, readback |
| V2 message | V2 float receiver without histograms | Subject to receiver limits | Whether native histograms fail or drop |
| V2 message | V2 receiver with native + metadata | Ideal candidate | Written counts, TYPE/HELP/UNIT, p95 |
| V2 <code>stateless-st</code> | Receiver accepting only <code>none</code> | Likely HTTP 415 | Mode negotiation, start timestamp |
| V2 gzip/zstd | Snappy-only receiver | **Incompatible encoding** | 415, tested Snappy fallback |

**Never mark PASS from HTTP status codes alone.** Every row requires final acceptance evidence: **real samples query accurately, histograms preserve distributions, metadata reads back cleanly, and queue monitoring reports zero errors**.

## 27. Questions to Ask Your Remote Storage Provider

Before picking `protobuf_message`, obtain explicit answers to:

1. Does it support **Remote Write 1.0**, **2.0**, or both? Which protocol spec and product release?
2. Does it accept <code>prometheus.WriteRequest</code>, <code>io.prometheus.write.v2.Request</code>, or both?
3. Does it inspect <code>Content-Type;proto=...</code> properly, or blindly decode everything as v1?
4. Does it return <code>X-Prometheus-Remote-Write-*-Written</code> headers for v2?
5. Does it accept **exponential native histograms**, **NHCB**, or classic histograms only?
6. How does it handle **mixed float/native histogram history** on a series?
7. Where is TYPE/HELP/UNIT metadata stored, and what API queries it back?
8. Does it ingest `start_timestamp`? Does it require <code>stateless</code> or <code>stateless-st</code>?
9. Are exemplars stored and queryable, and under what retention?
10. Does it support Snappy block, gzip, or zstd per which spec/release?
11. What are the limits on labels, sample age, out-of-order windows, duplicates, and batch sizes?
12. How does it distinguish invalid sample <code>400</code>, unsupported media <code>415</code>, backpressure <code>429</code>, and server failure <code>5xx</code>?
13. Does <code>202 Accepted</code> guarantee eventual durability/queryability SLA or merely queue acceptance?
14. Does the query API support native histogram PromQL functions, or only raw storage?
15. Which external labels control HA replica deduplication?

"Our backend supports Prometheus metrics" **never replaces** this verification checklist.

## 28. External Labels and Write Relabeling Can Alter Series Identity

A Remote Write message identifies each series by **metric name + post-relabeling labels**. Prometheus adds <code>global.external_labels</code> to outbound data, and <code>write_relabel_configs</code> filters or rewrites labels **after external labels are applied**.

~~~yaml
global:
  external_labels:
    cluster: prod-vn
    replica: prom-a

remote_write:
  - name: longterm
    url: https://receiver.example.internal/api/v1/write
    protobuf_message: prometheus.WriteRequest
    write_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_temporary_.*"
        action: drop
~~~

Here, only series matching `debug_temporary_.*` are dropped from the **remote write stream** after scraping and local TSDB ingestion. Local TSDB still retains them, and exporters still spend resources collecting them.

### Duplicate or Collision Risk

Suppose two HA Prometheus replicas write to the same tenant:

~~~text
{cluster="prod-vn",replica="prom-a",service="checkout"}
{cluster="prod-vn",replica="prom-b",service="checkout"}
~~~

The backend may rely on `replica` for query-time deduplication. If write relabeling strips `replica` **before ingestion** without appropriate receiver deduplication semantics, both senders write to **identical series identities** with conflicting timestamps, triggering duplicate/out-of-order errors or inflated totals.

Standardize labels according to the **backend's HA contract**—never strip replica labels prematurely assuming it cuts cardinality, and never inject unbounded high-cardinality labels into `external_labels`.

## 29. Metadata vs. Write Relabeling: Scopes Differ

`write_relabel_configs` governs **which series/samples are sent** after external labels. Metric metadata uses its own periodic channel in v1 or accompanies TimeSeries in v2.

Consequently:

- Dropping a metric stream via write relabeling **does not guarantee** every receiver immediately purges its metadata catalog.
- A receiver may still list metric names in metadata cache even after samples expire or get relabel-dropped.
- In v2, metadata travels on sent series; if no matching TimeSeries is exported, do not assume the receiver continues receiving full metadata.
- Backends may store or cache TYPE/HELP/UNIT per metric family with different lifetimes and refresh behavior than raw samples.

Verify **raw samples** and **metric metadata** independently. Never use a metadata API as proof samples arrived, nor assume empty sample results prove metadata was never sent.

## 30. Lab A — Read-Only Compatibility Inventory (No Writes)

Lab A uses **read-only** endpoints on an authorized Prometheus instance without enabling receivers or editing configuration:

~~~bash
# READ-ONLY: version/build.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'

# READ-ONLY: loaded Prometheus YAML, including remote_write.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'

# READ-ONLY: runtime command-line flags.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'

# READ-ONLY: local metadata if version/endpoint supports it.
curl -fsS --get 'http://127.0.0.1:9090/api/v1/metadata' \
  --data-urlencode 'metric=http_requests_total'
~~~

Record findings:

| Field | Observed Lab Value |
|---|---|
| Sender binary version | ... |
| Remote endpoint URL/path/tenant | ... |
| <code>protobuf_message</code> | V1 / V2 / unknown |
| <code>send_native_histograms</code> | Yes/no, if using V1 |
| <code>send_exemplars</code> | Yes/no |
| <code>metadata_config</code> | Active when using V1? |
| Scrape native hist enabled | Yes/no, per job |
| Receiver product/release/compatibility matrix | ... |
| Remote read Query API | ... |

**PASS criteria:** an evidence-backed capability matrix is recorded, **unknowns** are explicitly noted, and zero mutations occurred. Note that `/api/v1/status/config` can expose internal URLs or sensitive config fields; never paste unredacted outputs containing secrets into public tickets.

## 31. Lab B — Canarying v1 and v2 on Two Isolated Tenants

**Goal:** verify a receiver actually ingests and serves queries across both Protobuf formats. **Practice only in an authorized sandbox/staging environment**—never fire synthetic tests into production tenants or critical SLO backends.

### Prerequisites

- A Prometheus sender version supporting `protobuf_message` and v2.
- A receiver release confirmed v2-compatible with valid TLS/auth.
- Two **isolated** tenants or receiver instances to prevent data overlap.
- A synthetic target emitting Counter, Gauge, classic histogram, native histogram, and clean metadata.
- Retention sufficient for readback comparisons plus an approved cleanup procedure afterward.
- CPU, sample-rate, and ingestion log visibility on both sender and receiver.

### Two Controlled Alternative Configurations

**v1 test config:**

~~~yaml
remote_write:
  - name: sandbox-v1
    url: https://v1-sandbox.example.internal/api/v1/write
    protobuf_message: prometheus.WriteRequest
    metadata_config:
      send: true
      send_interval: 1m
    send_native_histograms: true   # only when v1 receiver supports the extension
~~~

**v2 test config:**

~~~yaml
remote_write:
  - name: sandbox-v2
    url: https://v2-sandbox.example.internal/api/v1/write
    protobuf_message: io.prometheus.write.v2.Request
~~~

These are **two controlled test variants**, never intended to write simultaneously into one shared tenant. Never deploy them against a production receiver whose decode behavior is unverified.

### Procedure

1. Confirm sender/receiver versions, flags, and accepted protobuf message lists.
2. Establish a 5–10 minute baseline in local TSDB with the test metrics.
3. Run <code>promtool check config</code> on sandbox configs before reloading.
4. Enable only the matching variant per test tenant and monitor errors and queue lag.
5. Capture HTTP response codes and, for sync v2 receivers, <code>*-Written</code> headers (via authorized logs, proxy traces, or receiver instrumentation).
6. Query **raw float values**, classic buckets, native histograms, TYPE/HELP/UNIT metadata, and exemplars (if enabled) on the remote backend.
7. Cross-check timestamps, labels, and external replica/cluster dimensions.
8. Exercise failure cases **using a lab mock/fixture receiver**, never injecting faults into shared backends.
9. Record PASS/FAIL per data type, then tear down the canary and clean up the sandbox per runbook.

### Acceptance Matrix

| Target | Local | Remote v1 | Remote v2 |
|---|---|---|---|
| Gauge float sample | Present | Must be queryable | Must be queryable |
| Counter float sample | Present | Must be queryable | Must be queryable |
| Classic <code>_bucket/_sum/_count</code> | Present | Query test | Query test |
| Native exponential histogram | Present if enabled | Only if v1 extension supported | Must test native path |
| NHCB histogram | Present if conversion configured | Must test or approved conversion | Must test schema |
| Metadata TYPE/HELP/UNIT | Recorded | Verify v1 metadata channel separately | Verify attached to v2 series |
| Exemplar trace ID | If enabled | Verify separately | Verify separately |
| Written-count headers | N/A locally | Not required for legacy | Verify on sync v2 |

**Final PASS:** zero required data types dropped or semantically altered, zero queue/retry anomalies, and receiver readback honors the contract.

## 32. Lab C — Verifying Native Histograms and Metadata With PromQL

Suppose the test application emits a native histogram named:

~~~text
checkout_request_duration_seconds{service="checkout",environment="lab"}
~~~

Compare in both local Prometheus and the remote backend datasource:

~~~promql
# Rate of observations inside native histogram:
histogram_count(
  rate(checkout_request_duration_seconds{environment="lab"}[5m])
)

# Average latency from native histogram:
histogram_avg(
  rate(checkout_request_duration_seconds{environment="lab"}[5m])
)

# p95 from native histogram, aggregated by service:
histogram_quantile(
  0.95,
  sum by (service) (
    rate(checkout_request_duration_seconds{environment="lab"}[5m])
  )
)
~~~

**Run these only when the metric is genuinely a native histogram**—do not apply them to classic `_bucket` series. For classic histograms, use `_bucket` + `le` as shown in Section 16.

### Distinguishing Failure Causes

| Local Query | Remote Query | Likely Explanation |
|---|---|---|
| No native metric | No native metric | Instrumentation or scraping not emitting/ingesting native histograms |
| Has native metric | Missing remotely | Sender flag, v1 extension, unsupported receiver, or write relabeling |
| Has native metric | Differs on p95 | Bucket schema, resets, query engine differences, labels, or delayed samples |
| Classic exists | Classic exists, native missing | Backend receiving classic only or conversion disabled |
| Native + metadata present | Native present, HELP/UNIT missing | Metadata channel/store/API differs from sample pipeline |

### Metadata Cannot Be Proven by p95 Alone

In Prometheus, the read-only API:

~~~bash
curl -fsS --get 'http://127.0.0.1:9090/api/v1/metadata' \
  --data-urlencode 'metric=checkout_request_duration_seconds'
~~~

inspects **local** metadata where supported. Remote backends may use different APIs or omit metadata from the Prometheus HTTP API; query the backend's native metadata API to prove TYPE/HELP/UNIT traversed Remote Write.

With low-traffic histograms, `rate(histogram[5m])` may lack enough samples; **align test duration and rate windows to your scrape interval** instead of declaring v2 unsupported after seeing `No data` in the first 30 seconds.

## 33. Lab D — Simulating a "False Success" Receiver in Isolation

This is a **thought/harness exercise in an isolated lab**; never push malformed Protobuf into public or production endpoints. An older receiver might misdecode v2 as v1 and return 2xx while writing zero samples.

**Scenario:**

~~~text
Sender transmits:
  Content-Type: application/x-protobuf;proto=io.prometheus.write.v2.Request
  Payload: 100 float samples + 5 histogram samples

Receiver responds:
  HTTP/1.1 204 No Content
  Missing Samples-Written/Histograms-Written/Exemplars-Written
~~~

**Analysis:**

1. This fails expected v2 sync validation because written-count headers are missing.
2. Check whether the receiver binary honors `;proto=` or blindly decodes everything as v1.
3. Query raw samples and histograms on the backend for those timestamps and labels.
4. If no data exists, confirm the compatibility defect—never declare success just because HTTP returned 204.
5. Roll the sender back to v1 **if the receiver truly supports v1** and is verified, or upgrade the receiver.
6. Check queues/backlogs and assess missed time windows for backend-supported backfills.

**Compare with 202:** an async receiver may return 202 without immediate written counts because processing is deferred. Monitor internal async queues/errors and verify post-ingest readback rather than conflating async 202 with headerless sync 204.

## 34. Lab E — Testing 400/415/429/5xx With Fixtures

Use a mock receiver or test harness **in lab only** to inject deliberate error responses; never disrupt or send malformed payloads to production backends.

| Test Case | Receiver Response | Expected Sender Behavior |
|---|---|---|
| Wrong protobuf schema or unsupported encoding | 415 | Never treat as success; negotiate/fall back per spec & implementation |
| Invalid timestamp / invalid label | 400 | Do not retry forever; fix source data or policy limits |
| Temporary capacity exceeded | 429 | Retry only if configured and compliant with spec, using backoff |
| Internal receiver error | 5xx | Retry with backoff; track backlog and WAL boundaries |
| Complete synchronous write | 204/2xx + v2 written counts | Reconcile written counts against input and verify readback |
| Async receiver queued batch | 202 | Do not assume immediate durability/query readiness; monitor downstream |

When responses are ambiguous, **never increase concurrency or retry indefinitely**. Distinguish deterministic compatibility faults from transient overload. Raising `max_shards` will never cure a batch rejected for schema mismatch.

## 35. Queues/WAL and Data Loss Risks Under Incompatible Receivers

In Prometheus Remote Write, each destination runs a WAL reader feeding sharded batch queues:

~~~text
Local TSDB/WAL
   ↓ reader
Queue Manager for remote A
   ├── shard 1 ──HTTP POST──> Remote A
   ├── shard 2 ──HTTP POST──> Remote A
   └── shard N ──HTTP POST──> Remote A

Queue Manager for remote B (if configured)
   ├── shard 1 ──HTTP POST──> Remote B
   └── ...
~~~

When a backend slows down or stops accepting writes:

1. Unsent samples queue up in shards.
2. Prometheus scales shards between configured bounds based on throughput and backlog.
3. Once queues saturate, WAL reading for that destination can block and backlog accumulates on disk.
4. Retries and backoff absorb transient outages, **not infinite retention**.
5. Per Prometheus tuning docs, prolonged disconnections (commonly described around **2 hours** under typical WAL settings) allow old WAL segments to compact/truncate, dropping unsent samples from the remote stream.

Exact WAL/queue retention **depends on version and configuration**; never promise "2 hours" as a universal SLA or guarantee full replay after arbitrary outages. Local TSDB may retain blocks per `retention.time`, yet the remote queue will not replay history older than the WAL horizon. Recovering lost windows requires approved backfill tools with duplicate protection.

### Tuning Cannot Fix Schema Mismatches

~~~yaml
remote_write:
  - name: longterm
    url: https://receiver.example.internal/api/v1/write
    protobuf_message: io.prometheus.write.v2.Request
    queue_config:
      capacity: 10000
      max_shards: 20
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
~~~

This snippet illustrates **tuning fields**, not universal defaults. Raising `capacity` and `max_shards` **increases RAM usage**, concurrency, and receiver load. Never tune queues to cure 400/415 rejections caused by Protobuf, metadata, or histogram incompatibilities.

## 36. Self-Metrics for Remote Write Monitoring

Common Prometheus metrics (exact names/labels vary by version):

~~~promql
# Samples currently pending in remote write queues.
prometheus_remote_storage_samples_pending

# Samples permanently failed or rejected.
rate(prometheus_remote_storage_samples_failed_total[5m])

# Samples currently being retried.
rate(prometheus_remote_storage_samples_retried_total[5m])

# Samples dropped (if exposed in your version).
rate(prometheus_remote_storage_samples_dropped_total[5m])

# Highest enqueued vs. successfully sent timestamps
# when the corresponding queue timestamp metrics exist.
prometheus_remote_storage_queue_highest_timestamp_seconds
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Timestamp subtraction is valid only across matching labelsets; with multiple remotes or shards, **group/match cleanly on valid labels** or use version-appropriate dashboards. Subtracting timestamps gives progress lag, not "N seconds of lost data."

### Per-Data-Type Signals

- Float samples/s can succeed completely while **histograms** and **exemplars** fail independently; inspect dedicated metrics, v2 written counts, and backend readback.
- TYPE/HELP/UNIT metadata failures rarely show up in float sample counters; inspect metadata APIs and backend logs separately.
- Queues vanish if `remote_write` config is removed or metrics rename across releases; a missing metric does not prove health.
- High cardinality, series churn, and multiple destinations raise sender memory usage—monitor heap, CPU, WAL, and shard counts.

**Never rely solely on Prometheus `up` to judge Remote Write.** Local scraping can look spotless while Remote Write queues stall or a backend silently drops v2 histograms.

## 37. Observing Written Counts and Verifying Receiver State

For a **sync v2 receiver**, a thorough test captures:

~~~text
Send batch:
  float samples:     200
  histogram samples:  20
  exemplars:           4

Expected receiver response:
  HTTP 204
  Samples-Written: 200
  Histograms-Written: 20
  Exemplars-Written: 4

Readback:
  200 float samples at exact timestamps/labels
  20 decodable histogram samples
  exemplars with trace IDs/timestamps if backend query supports them
  metadata TYPE/HELP/UNIT matching the metric family
~~~

This is an **expected fixture**, not a guarantee every backend exposes identical direct count APIs. If non-2xx responses carry partial counts, follow spec and backend retry/error handling rather than manually replaying histograms in production.

### Why Read Back After Receiver Confirmation?

A receiver may confirm ingestion while Grafana points to a different query path, indexes lag, caches serve stale data, retention cuts history short, label selectors mismatch, or the backend lacks native histogram query functions. Always reconcile **ingest confirmation** with **query correctness**.

With `202 Accepted`, deferred readback and async error monitoring are mandatory for verifying durability; missing synchronous headers is not automatically an error, nor is it a PASS.

## 38. Measuring Native Histograms Beyond Sample Counts

A single native histogram sample carries many buckets and therefore does not match one float sample in **bytes, CPU, network, or indexing cost**. Budget Remote Write resources across:

| Dimension | Classic Histogram | Native Histogram |
|---|---|---|
| Labelsets | Typically one series per bucket | Single series with buckets inside the sample |
| Payload | Many float samples and repeated labels | Histogram encoding with spans/buckets/schemas |
| Cardinality | Scales as buckets × labelsets | Cuts series count, though bucket payload cost remains |
| Sender/receiver CPU | More series and chunks | Histogram encode/decode and schema conversion |
| Remote queries | <code>_bucket</code> + <code>le</code> | Native histogram operators and functions |
| Queue / memory | Depends on series/shard workload | Depends on histogram/bucket density and receiver support |

Claiming "native histograms are always 10× cheaper" is unfounded. While often dramatically more efficient, always benchmark memory, payload bytes, query latency, and bucket resolution—extremely high-resolution native histograms can still be expensive.

### Classic-to-NHCB Changes Query Contracts

Converting local TSDB ingestion from classic to NHCB can break recording rules expecting `_bucket` inputs. Systems needing local native alongside remote classic must plan controlled conversion or dual publishing without duplicate pollution.

Test both classic and native p95 queries in staging and designate **which pipeline is authoritative** for dashboards and SLOs—never quietly edit a dashboard to change what dataset an SLO measures.

## 39. Securing the Remote Write Path

Remote Write traffic carries topology, service, namespace, and region labels, while exemplars can contain trace identifiers—making the stream operationally sensitive.

Illustrative security layout:

~~~yaml
remote_write:
  - name: private-longterm
    url: https://receiver.example.internal/api/v1/write
    protobuf_message: prometheus.WriteRequest
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
    tls_config:
      ca_file: /etc/prometheus/certs/receiver-ca.pem
~~~

**Never hardcode real tokens in docs or Git commits.** Use secret management and strict file permissions; `credentials_file` and `ca_file` must exist inside the filesystem **seen by the Prometheus container/process**. Depending on the receiver, mTLS, tenant headers, or OAuth/AWS SigV4 may be required—still never spoof reserved Remote Write headers.

Checklist:

1. Validate HTTPS/TLS certificates; never enable `insecure_skip_verify` in production to bypass CA errors.
2. Scope credentials to least-privilege **write** access for the intended tenant.
3. Strip URLs, auth headers, and secret paths from public logs and tickets.
4. Keep PII and unapproved tenant IDs out of `external_labels` and trace exemplars.
5. Test rate limits and multi-tenant isolation prior to canarying.
6. Never expose unauthenticated receiver endpoints to the public Internet.

**A 401/403 or 429 is never a reason to turn off TLS or auth.** Fix permissions or quotas with the backend owner.

## 40. Case Study — Local p95 Works While Remote p95 Is Empty

Setup:

~~~text
Prometheus sender: supports native histograms
Local metric: checkout_request_duration_seconds (native)
remote_write protobuf_message: prometheus.WriteRequest
send_native_histograms: false
Remote backend: accepts float samples only
Grafana local: p95 displays data
Grafana long-term: p95 shows No data
~~~

### Analysis

1. The app exports native histograms and Prometheus scrapes/stores them locally, so **local** queries succeed.
2. The sender uses v1 with **native histogram export disabled**, so histogram samples do not ship via `remote_write`.
3. Gauges and Counters keep flowing normally, so high-level remote-write queue charts look clean.
4. Long-term Grafana queries a histogram-less backend and displays No data.
5. Rewriting `histogram_quantile` to classic `_bucket` fails too because the remote backend has **no classic bucket series**.

### Remediation Path

- Confirm local metric type and the receiver's capability matrix.
- If the receiver supports the **v1 histogram extension**, canary `send_native_histograms: true` and verify query readback.
- If the receiver supports **v2**, test `io.prometheus.write.v2.Request`, written headers, metadata, and native p95 queries.
- If the receiver is strictly classic-only, evaluate dual exposition or **NHCB-to-classic conversion** where supported, guarding against duplicates.
- Document the historical gap: enabling histograms today **does not backfill** missing past ranges.
- Monitor SLO dashboards and alerts on both local and remote backends post-rollout.

Never declare migration complete just because `up` or `http_requests_total` Counters show up remotely.

## 41. Case Study — Metadata Lost Despite Synced Float Samples

Suppose the remote backend has:

~~~text
http_requests_total{service="checkout"} 13240
~~~

yet the backend's metric catalog lacks:

~~~text
TYPE: counter
HELP: Total number of HTTP requests.
UNIT: <not applicable>
~~~

Possible causes:

1. Sender uses v1 with `metadata_config.send` disabled.
2. Sender ships separate v1 metadata, but the receiver only parses/ingests float samples.
3. Backend stores TYPE/HELP/UNIT, yet the UI/catalog API hides it or caches remain stale.
4. Metric originated from a recording rule lacking exporter metadata.
5. Conflicting metric types across multiple sources led the backend to drop or flag metadata.
6. Sender switched to v2, while the receiver fails to decode or store the `Metadata` field properly.

Investigation order:

- Inspect `protobuf_message` and `metadata_config` in **runtime config**.
- Query local `/api/v1/metadata` to verify upstream metadata exists.
- For v1, inspect the metadata send path and receiver extension support.
- For v2, confirm the receiver parses `Metadata`, persists TYPE/HELP/UNIT, and returns it via API.
- Match exact timestamps and labels so you do not compare two unrelated sources.
- Never coerce a Counter to Gauge merely to appease a backend; keep metric semantics accurate.

**Missing metadata is distinct from sample loss.** Treat it as a separate acceptance axis and report it explicitly.

## 42. Runbook for Migrating Remote Write v1 to v2

Production migration flow with stop gates:

| Phase | Actions | PASS Gate |
|---|---|---|
| **1. Inventory** | Document sender/receiver versions, Protobuf messages, endpoints, protocol modes | Complete matrix and owners on both sides |
| **2. Baseline** | Record float/histogram/exemplar/metadata coverage, sample rates, lag/error metrics | Expected data baseline documented |
| **3. Capacity** | Review shards, queue memory, WAL replay, bandwidth, backend rate limits | Adequate headroom verified |
| **4. Security** | Verify TLS/auth/tenant isolation, external labels, secrets | Receiver not publicly exposed |
| **5. Canary source** | Synthetic Counter, Gauge, classic, native, NHCB, and exemplar metrics | Isolated test stream ready |
| **6. Backend canary** | Isolated v2 tenant/receiver, explicit accepted schemas | Zero duplicate writes to production |
| **7. Config** | Set `protobuf_message: io.prometheus.write.v2.Request` when both ends support it | `promtool check config` PASS |
| **8. Validate wire** | Verify Content-Type/Encoding and written-count headers (if sync) | No false-success behavior |
| **9. Validate data** | Query samples/histograms, TYPE/HELP/UNIT, exemplars/start timestamps | Zero data loss or semantic drift |
| **10. Fault test** | Test 400/415/429/5xx and async 202 (if used) | Retries/fallbacks verified |
| **11. Staged rollout** | Roll out per remote/tenant group while watching backlogs | Errors and queue lag stay flat |
| **12. Rollback** | Revert to v1 if backend supports it and required features stay intact | Gap-handling plan ready |
| **13. Handover** | Update contracts, dashboards, runbooks, and ownership | Audit sign-off complete |

### Abort Rollout Immediately If

- The backend advertises v2 yet **omits written-count headers on sync responses**.
- Native histogram counts diverge between sender and receiver without an explained reason.
- Metadata TYPE/HELP/UNIT disappears or changes type.
- Persistent 400/415 errors appear, `samples_pending` grows unrecoverably, or remote queries return wrong data.
- Duplicate series appear due to external labels or HA setup.
- Async `202` pipelines lack visibility into downstream errors.

### Rollback Is Not a Magic Backfill

If v2 traffic went to an incompatible receiver for a time and samples dropped, reverting to v1 **stops future loss** without recreating already-discarded batches. Identify the affected timestamps, check whether local retention still holds them, and use an approved backend backfill tool with duplicate/order checks—never assume the remote queue retains days of history.

## 43. Compatibility Troubleshooting by Symptom

| Symptom | Hypothesis | How to Verify |
|---|---|---|
| HTTP 204 yet remote lacks float samples | Receiver misdecoding v2 as v1, or wrong tenant/path | Check v2 written counts and query readback |
| HTTP 415 after enabling v2 | Unsupported Content-Type, schema, mode, or encoding | Check `Accept` headers, backend version/docs |
| HTTP 400 on histograms | Unsupported schema/bucket limit or bad timestamps | Inspect logs, written counts, isolated fixture |
| HTTP 401/403 | Invalid auth or tenant permissions | Inspect TLS/auth config and receiver audit logs |
| HTTP 429, pending rising | Rate limit or backpressure | Inspect quotas, backoff, lag, shard load |
| HTTP 5xx rising | Receiver crashes or overload | Inspect logs, retry queue, recovery capacity |
| 202 returned, query empty | Async ingest pipeline still processing | Monitor internal queues, eventual write, async errors |
| Float Counters work, native p95 missing | Histograms unsent or unsupported | Check `send_native_histograms`, v2, receiver readback |
| Exponential native works, NHCB missing | Receiver implements only one native schema | Test dedicated NHCB fixture and conversions |
| Classic histograms doubled | Sending classic + NHCB-to-classic together | Audit write relabeling and label identities |
| Floats present, TYPE/HELP/UNIT missing | Separate v1 metadata path or v2 receiver ignores metadata | Check local and remote metadata APIs |
| Conflicting metadata TYPE | Upstream sources disagree on metric contract | Audit metric family inventory and ownership |
| Empty start timestamp | Source lacks created timestamp or mode doesn't enforce it | Check wire semantics and receiver requirements |
| Exemplars not arriving | Local exemplar config/scraping off or receiver unsupported | Check exemplar query and sender config |
| Sync v2 missing all written counts | Broken v2 spec compliance or wrong decoder | Compare response against fixture expectations |
| Samples arrive dated 1970 | Seconds passed instead of milliseconds | Inspect protobuf timestamp units |
| Out-of-order errors | Samples sent out of order or HA label collision | Check logs, series identities, timestamp order |
| Query succeeds, Grafana shows No data | Datasource, step, labels, or query engine mismatch | Compare raw local vs. remote query APIs |
| Queue lag climbs despite HTTP 2xx | Slow receiver, huge batches, or async bottleneck | Compare sent timestamps, pending, receiver lag |
| Recent days present locally, missing remotely | WAL replay ceiling exceeded, outage, or relabeling | Review incident timeline, drop metrics, backups |
| High memory after adding remote target | Added queues, series cache, and shards | Profile heap, cardinality, queue config |

Diagnostic rule: **isolate layers in order: transport → Protobuf → data type → metadata → backend query**. Never tweak multiple variables simultaneously, or you will not know which change fixed compatibility.

## 44. Self-Assessment Questions With Answers

**1. Is Remote Write Prometheus's query API?**

**Answer:** no. It is a **sample-pushing** transport to a receiver; the Query API and Remote Read are separate read paths.

**2. Which HTTP method does Remote Write 1.0 core require?**

**Answer:** **POST**, carrying a Snappy block-compressed binary Protobuf body.

**3. Do Remote Write v1/v2 timestamps use seconds or milliseconds?**

**Answer:** **Unix milliseconds** stored as `int64`.

**4. If a receiver exposes <code>/api/v1/write</code>, must we use Protobuf v1?**

**Answer:** no. URL paths are chosen per receiver; the Protobuf schema is signaled via <code>Content-Type;proto=...</code> and actual backend capabilities.

**5. What is the standard v1 message name?**

**Answer:** <code>prometheus.WriteRequest</code>.

**6. What is the standard v2 message name?**

**Answer:** <code>io.prometheus.write.v2.Request</code>.

**7. Does changing only <code>X-Prometheus-Remote-Write-Version: 2.0.0</code> convert a v1 payload into v2?**

**Answer:** no. You must serialize the **v2 schema** with the matching Content-Type; the version header alone does not select the decoder.

**8. Why can an old v1 receiver return HTTP 204 on a v2 payload without writing any data?**

**Answer:** it may ignore <code>Content-Type;proto=</code> and decode v2 bytes as v1; reserved field IDs make the v2 message look empty without throwing a decode error.

**9. How do you spot a synchronous v2 response showing false success?**

**Answer:** any 2xx other than 202 missing **all written-count headers** warrants immediate investigation and raw readback verification.

**10. What do the three <code>*-Written</code> headers count?**

**Answer:** float Samples, Histogram samples, and Exemplars successfully written.

**11. If a response is <code>202 Accepted</code> without written counts, is that always a bug?**

**Answer:** no. Asynchronous receivers may not know final write counts yet; inspect downstream async error channels and eventual readback.

**12. Can Remote Write v1 send native histograms?**

**Answer:** some senders and receivers support an **extension**, e.g. via <code>send_native_histograms: true</code>, though the core v1 spec does not guarantee receiver support.

**13. With v2 messages, do we need <code>send_native_histograms: true</code> in current Prometheus config?**

**Answer:** no. Per config docs, it is a **no-op** for v2: native histograms ship automatically when present and supported by v2 sender/receiver.

**14. Does switching to v2 alone guarantee local TSDB already contains native histograms?**

**Answer:** no. Instrumentation/exporters and <code>scrape_native_histograms</code> (depending on version) must emit and scrape them first.

**15. How many series does a classic histogram create per labelset?**

**Answer:** multiple float series across `_bucket`, `_sum`, and `_count`, scaling with bucket count.

**16. Is a native histogram just a single `float64` sample?**

**Answer:** no. It is a structured histogram sample carrying count, sum, buckets, and schema requiring compatible decoding and storage.

**17. How does NHCB differ from exponential native histograms?**

**Answer:** NHCB uses **custom bucket boundaries**; a receiver supporting exponential native histograms may still lack NHCB support and must be tested separately.

**18. Does <code>convert_nhcb_to_classic</code> convert every native histogram to classic buckets?**

**Answer:** no. Per current docs, it is an **experimental** option targeting NHCB, not an arbitrary converter for all native histograms.

**19. What is the risk of retaining classic buckets while also converting NHCB to classic?**

**Answer:** **duplicate series/samples** or identity conflicts; manage `write_relabel_configs` and pipelines carefully.

**20. Are TYPE/HELP/UNIT metadata treated as series-identifying labels?**

**Answer:** no. They describe the **metric family**, separate from label pairs that establish series identity.

**21. Why does core v1 reserve the metadata field while Prometheus still provides <code>metadata_config</code>?**

**Answer:** core v1 does not mandate metadata in the basic request; Prometheus uses an **extension mechanism** to push metadata, and backend support determines whether it is stored.

**22. Does <code>metadata_config.send: false</code> disable metadata in v2 messages?**

**Answer:** no, per current config docs; in v2 metadata is embedded inline per the v2 protocol.

**23. Does having a v2 metadata field guarantee TYPE/HELP/UNIT are always complete and consistent?**

**Answer:** no. Sources may omit fields, recording rules lack upstream metadata, or multiple sources may publish conflicting types.

**24. Is <code>start_timestamp</code> the same as the sample timestamp?**

**Answer:** no. It marks when a cumulative metric lifecycle started (when known), while the sample timestamp marks when the value was observed.

**25. Which v2 mode enforces `start_timestamp` on specified Counter-like types?**

**Answer:** <code>stateless-st</code>; <code>none</code> and <code>stateless</code> carry lighter constraints.

**26. Should you arbitrarily add <code>mode: stateless-st</code> in Prometheus YAML because the spec defines it?**

**Answer:** no. Verify your sender version's **YAML configuration schema**; specs define wire contracts, not guaranteed Prometheus config keys.

**27. Does v2 spec-rc.7 permit gzip and zstd?**

**Answer:** yes, **if both ends support them**; Snappy block remains mandatory. V1 <code>prometheus.WriteRequest</code> strictly mandates Snappy block.

**28. Should you retry HTTP 400 responses for invalid data forever?**

**Answer:** no. These are typically non-recoverable; fix the bad timestamps, labels, schema, or limits.

**29. How do 429 and 5xx differ on retry policy?**

**Answer:** the v2 spec permits retrying 429 per sender policy and requires retrying 5xx with **backoff**, while watching backlogs and WAL limits.

**30. Why doesn't <code>write_relabel_configs</code> reduce exporter collection overhead?**

**Answer:** it executes on the remote write path **after local ingestion and external labels**, so exporters still generate metrics and Prometheus still scrapes them.

**31. Local Prometheus retains 15 days while the backend retains 90 days. Does shrinking local retention purge remote history?**

**Answer:** no. Remote storage retention is independent, and Remote Write is not a deletion API.

**32. Switching v1 → v2 broke p95 for 20 minutes; will rolling back immediately restore those 20 minutes?**

**Answer:** not automatically. Rollback stops further loss if v1 works; filling the missing 20 minutes requires backups or backend-supported backfill with duplicate controls.

**33. When <code>prometheus_remote_storage_samples_pending</code> climbs, does it prove a Protobuf mismatch?**

**Answer:** no. Backlogs also stem from rate limits, networking, CPU, queue sizing, or receiver overload. Inspect HTTP status codes, logs, versions, and readback to isolate the cause.

**34. Why doesn't <code>up=1</code> prove Remote Write succeeded?**

**Answer:** `up` reflects scrape target reachability; Remote Write is an asynchronous WAL/queue pipeline that can stall or fail while local scrapes stay healthy.

**35. Can v2 be treated as completely finalized and stable as of December 2026?**

**Answer:** not per the reference docs reviewed here: **2.0-rc.7 (Oct 2026) remains experimental**. Pin versions and maintain regression tests.

## 45. Protocol and Content Acceptance Checklist

| Verification Area | Acceptance Condition |
|---|---|
| **Versions** | Sender/receiver releases, spec version, and feature flags documented |
| **Schema** | Confirmed whether receiver expects <code>prometheus.WriteRequest</code> or <code>io.prometheus.write.v2.Request</code> |
| **Content-Type** | Proper <code>;proto=</code> parameter for v2; zero cross-schema misdecoding |
| **Encoding** | Snappy block verified; gzip/zstd used on v2 only when both ends support it |
| **Transport** | Correct URL path, POST method, TLS/auth, and tenant isolation |
| **Floats** | Counter/Gauge samples readable with exact timestamps and labels |
| **Native histograms** | Instrumentation, scrape config, sender, and receiver support verified |
| **NHCB** | Custom bucket schema tested against backend |
| **Classic histograms** | <code>_bucket/_count/_sum</code> neither missing nor duplicated |
| **Metadata** | TYPE/HELP/UNIT consistent across sources and queryable on readback |
| **V1 metadata** | Separate metadata mechanism tested and confirmed on backend |
| **V2 metadata** | Receiver parses and serves TimeSeries Metadata fields |
| **Start timestamp** | Cumulative start-time expectations/mode agreed without fabricated timestamps |
| **Exemplars** | Shipped and queryable when needed; trace labels free of PII |
| **Written headers** | Sync v2 returns valid counts; zero false successes |
| **Async 202** | Downstream error tracking and eventual readback verified |
| **Partial writes** | 400/415/429/5xx/retry paths validated via fixtures |
| **WAL/queues** | Pending, failed/retried/dropped, and lag within budget |
| **Labels/HA** | External and replica labels align with deduplication contracts |
| **Performance** | Payload bytes, CPU/RAM, shards, and bandwidth benchmarked |
| **Storage/query** | Remote retention and PromQL support satisfy Grafana/SLOs |
| **Security** | Secrets, TLS, and tenant isolation verified; no open public endpoints |
| **Canary** | Tested on isolated tenant with baseline and expected outcomes |
| **Rollback** | V1 fallback / receiver upgrade and backfill procedures have owners |
| **Change record** | Historical gap notes, alerts, dashboards, and test results archived |

## 46. Official References

Always read documentation **matching your running sender and receiver releases** rather than assuming `latest` matches deployed clusters:

- [Prometheus — Remote-Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): published April 2023 spec covering HTTP POST, <code>prometheus.WriteRequest</code> Protobuf, Snappy block, millisecond timestamps, headers, and compatibility.
- [Prometheus — Remote-Write 2.0 specification (experimental)](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): release candidate 2.0-rc.7 (October 2026) covering <code>io.prometheus.write.v2.Request</code>, symbol tables, metadata, start timestamps, histograms, exemplars, modes, compression, written-count headers, and error/partial-write semantics.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `remote_write`, `protobuf_message`, `send_native_histograms`, `metadata_config`, `send_exemplars`, `convert_nhcb_to_classic`, `queue_config`, `write_relabel_configs`, and external labels.
- [Prometheus — Native Histograms specification](https://prometheus.io/docs/specs/native_histograms/): version support, exponential native histograms, NHCB, scraping, remote write, and PromQL.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): classic vs. native histogram concepts, buckets, and quantile evaluation.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL reader, shard queues, backlogs, memory sizing, capacity, retries, and sample-loss limits.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/write` receiver, `/api/v1/metadata`, query/readback, and status endpoints.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--web.enable-remote-write-receiver`, accepted Protobuf message lists, and related flags.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB WAL, remote write/read, retention, and local-vs-remote boundaries.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `histogram_quantile`, `histogram_avg`, `histogram_count`, and `rate` on native histograms.
- [Prometheus — Metric and Label Naming](https://prometheus.io/docs/practices/naming/): label/metadata design and avoiding cardinality or type conflicts.
- [Prometheus — Security Model](https://prometheus.io/docs/operating/security/): securing endpoints and operational telemetry.
- [Prometheus — Integrations](https://prometheus.io/docs/operating/integrations/): backend/receiver ecosystem; cross-check product docs individually for Remote Write v2 and histogram support.

**Sample counts, `*.example.internal` URLs, tenant/metric names, response headers, and error snippets in this lesson are illustrative fixtures.** No live Remote Write POSTs, receiver flag changes, TLS/auth edits, or production TSDB operations were performed while authoring this material.

## 47. Conclusion

Remote Write compatibility **cannot be judged from a bare HTTP 2xx status**. Remote Write 1.0 uses `prometheus.WriteRequest` with Snappy block compression and enjoys broad receiver support, while native histograms and metadata depend heavily on implementation extensions and auxiliary channels. Remote Write 2.0 defines `io.prometheus.write.v2.Request` with symbol tables, inline metadata, native histograms, exemplars, start timestamps, and written-count response headers, though the October 2026 `2.0-rc.7` spec remains experimental.

A deployment achieves **true compatibility** when sender and receiver agree on Content-Type, encoding, and Protobuf schema, mutually accept every exported data type, enforce valid write semantics, and allow operators to **query back** float samples, histogram distributions, TYPE/HELP/UNIT metadata, and exemplars accurately. Native histograms further depend on every link along **instrumentation → scrape → local TSDB → remote sender → receiver → query engine**; switching to v2 neither turns classic histograms into native ones nor reconstructs missing upstream metadata.

In operations, rely on **isolated tenant canaries, version matrices, written-count headers, queue/WAL metrics, 400/415/429/5xx fixture checks, and backend readback** prior to rollout. Where receivers support only v1 or classic histograms, adopt controlled compatibility or conversion paths rather than spoofing headers or retrying endlessly past schema mismatches. **Rollback stops ongoing failures without backfilling missing historical windows.** Maintaining explicit data contracts and readback evidence protects Grafana dashboards, recording/alerting rules, and long-term SLO reliability.
