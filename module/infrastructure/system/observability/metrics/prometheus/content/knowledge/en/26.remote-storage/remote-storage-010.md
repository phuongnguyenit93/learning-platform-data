# How `remote_read` Fetches Raw Samples vs. Offloading Full PromQL Evaluation

## 1. Scenario: A Single Chart Line Consuming Gigabytes of RAM

A team configures Prometheus with 15-day local TSDB retention while shipping metrics to a 90-day long-term storage backend. To query older history from a single Prometheus endpoint, they enable `remote_read`. Later, a Grafana dashboard runs:

```promql
sum by(service) (
  rate(http_requests_total{
    cluster="prod-east",
    service="checkout"
  }[5m])
)
```

Although the panel draws just one requests/second line, the querying Prometheus node burns gigabytes of memory and massive network bandwidth across 30–90-day ranges. Why can't `remote_read` just ship the entire `sum(rate(...))` expression to the backend and receive a few hundred precomputed points?

**Key takeaway:** Prometheus's **Remote Read** protocol fetches *raw time series samples or chunks* matching **label matchers and time bounds**. The querying Prometheus instance's PromQL engine still evaluates `rate`, `sum`, `histogram_quantile`, and all other PromQL operators locally. Remote Read is **not** an API for pushing full PromQL expressions down to a backend for remote evaluation.

This topic belongs to the **Remote Storage** chapter, matching the title **"How `remote_read` fetches raw samples vs. offloading full PromQL evaluation"** in module `OBSERVABILITY_METRICS_PROMETHEUS`. It ties directly into scraping, service discovery, target/metric relabeling, label design, PromQL, recording/alerting rules, TSDB, Grafana, and cardinality/performance tuning.

### Objectives

After this lesson, you will be able to:

- Distinguish the Remote Read protocol, Prometheus HTTP Query API, Remote Write, and query frontends.
- Explain why Remote Read returns raw series/chunks instead of aggregated PromQL results.
- Describe `ReadRequest`, `Query`, label matchers, time bounds, `ReadHints`, `SAMPLES`, and `STREAMED_XOR_CHUNKS`.
- Configure `remote_read.url`, `read_recent`, `required_matchers`, `filter_external_labels`, `remote_timeout`, and authentication.
- Align external labels across Remote Read clients and servers to avoid empty query results from mismatches.
- Quantify network, CPU, and RAM trade-offs when pulling millions of raw samples to plot a small result.
- Run a two-Prometheus lab to verify raw data transfer over `/api/v1/read`.
- Compare Remote Read against querying a backend directly with full PromQL via `/api/v1/query` or `/api/v1/query_range`.
- Analyze `read_recent`, data overlap, staleness, HA replicas, retention, timeouts, and query performance.
- Choose between raw remote fetching and backend-side PromQL evaluation using a structured checklist and runbook.

## 2. Two Architecture Diagrams Showing Where PromQL Executes

### 2.1. Grafana Queries a Prometheus Configured With `remote_read`

```mermaid
flowchart LR
    G["Grafana / API client"] -->|"Full PromQL expression"| A["Prometheus A<br/>/api/v1/query(_range)"]
    A --> E["PromQL engine on A"]
    E --> S["Storage selector<br/>label matchers + time"]
    S --> L["Local TSDB on A"]
    S --> RC["Remote Read client A"]
    RC -->|"Protobuf ReadRequest"| B["Remote server B<br/>/api/v1/read"]
    B -->|"Raw series/chunks"| RC
    RC --> E
    L --> E
    E -->|"Final evaluated result"| G
```

Grafana sends the **entire PromQL expression** to Prometheus A. Yet Prometheus A **only requests raw matching series** from remote server B. Every `rate`, `sum by`, `histogram_quantile`, arithmetic step, and vector match runs inside **A**'s query engine.

### 2.2. Grafana Queries the Backend's Query API Directly

```mermaid
flowchart LR
    G["Grafana / client"] -->|"Full PromQL expression<br/>/api/v1/query_range"| Q["Remote backend query API"]
    Q --> QE["Query engine / frontend"]
    QE --> S["Backend storage/shards"]
    S --> QE
    QE -->|"Evaluated result"| G
```

Here, assuming the backend implements a **compatible PromQL query engine**, the backend evaluates the expression itself and returns final values. It can distribute, cache, split, and downsample queries according to its own design. This is **remote expression evaluation**, fundamentally distinct from the pure Prometheus Remote Read protocol.

### 2.3. Comparison Table

| Dimension | `remote_read` | Sending PromQL to Backend Query API |
| --- | --- | --- |
| Outbound request | Label matchers, start/end timestamps, optional hints | Full PromQL expression + evaluation time or start/end/step |
| Typical endpoint | `POST /api/v1/read` | `GET/POST /api/v1/query` or `/api/v1/query_range` |
| Wire format | Protobuf + Snappy; returns raw samples or streamed chunks | Prometheus HTTP Query API JSON or backend extensions |
| Where `sum(rate(...))` runs | **Querying** Prometheus | **Receiving** backend query engine |
| Network payload | All raw series/samples/chunks matching selectors | Typically the aggregated result—often orders of magnitude smaller |
| Distributed PromQL | Not part of Remote Read's design | Possible when backend query layer supports it |
| Local TSDB integration | Merges seamlessly at Prometheus's storage layer | Depends on backend/query frontend; not automatic |
| Primary risks | Wire transfer volume, RAM, local CPU, overlap | Engine compatibility, backend query limits, tenancy, backend CPU |
| Protocol stability | Documented by Prometheus as **not stable** | Prometheus/backend HTTP APIs have their own stability contracts |

Not every backend exposing `/api/v1/read` provides `/api/v1/query_range`, and vice versa. Check each product's documentation.

## 3. Exact Execution Steps for `sum(rate(counter[5m]))`

For:

```promql
sum by(service) (
  rate(http_requests_total{
    service="checkout",
    cluster="prod-east"
  }[5m])
)
```

Prometheus A executes logically as follows:

1. Parse PromQL into an expression tree and identify needed series.
2. Extract label matchers: `__name__="http_requests_total"`, `service="checkout"`, `cluster="prod-east"`.
3. Compute time bounds covering all samples required by `rate(...[5m])`, extending prior to evaluation timestamps.
4. Read from local TSDB and qualifying `remote_read` endpoints.
5. Remote B applies selectors/time bounds and ships back raw Counter samples or chunks.
6. Prometheus A decodes samples and computes `rate` **per series individually** to handle Counter resets accurately.
7. Prometheus A computes `sum by(service)`, aggregating across `instance`, status, and route labels.
8. Prometheus A serializes the final result into Query API JSON for Grafana.

### 3.1. Remote Read Carries No `promql` Field

A standard Remote Read `ReadRequest` never contains:

```text
promql = "sum by(service) (rate(http_requests_total[5m]))"
```

It passes only label matchers and time bounds. Consequently, the backend is not asked to compute `rate` or `sum` and return an aggregated scalar or vector in this protocol.

### 3.2. `ReadHints` Are Not Full Expression Pushdown

The protocol includes `ReadHints` (`func`, `step_ms`, `range_ms`, `grouping`), which backends may inspect to optimize storage reads.

Even so, `hints.func="rate"` does not guarantee the backend computes `rate`, and `hints.grouping=["service"]` does not convert the call into PromQL `sum by(service)`. **`ReadHints` never replace the full expression tree.** While specialized storage layers can optimize retrieval, standard Remote Read semantics strictly return raw samples or chunks.

### 3.3. `query_range` Fetches More Than Visible Output Points

`rate(metric[5m])` at each step needs samples spanning the trailing 5-minute window. Across a 24-hour `query_range`, stepping repeatedly means raw fetches must cover all windows plus the pre-`start` lookback buffer. Panel width or step count in Grafana **does not cap the volume of raw samples pulled**.

## 4. Structure of the Remote Read Protocol

Prometheus defines `ReadRequest` in `remote.proto` (simplified for study):

```proto
message ReadRequest {
  repeated Query queries = 1;
  repeated ResponseType accepted_response_types = 2;
}
message Query {
  int64 start_timestamp_ms = 1;
  int64 end_timestamp_ms = 2;
  repeated LabelMatcher matchers = 3;
  ReadHints hints = 4;
}
```

**This describes a Protobuf schema, not a JSON payload.** `/api/v1/read` expects Snappy-compressed binary Protobuf per spec; you cannot test it with plain JSON via `curl -d`.

| Field | Meaning |
| --- | --- |
| `queries` | One or more series retrieval specifications |
| `start_timestamp_ms` | Range start in Unix **milliseconds** |
| `end_timestamp_ms` | Range end in Unix **milliseconds** |
| `matchers` | Label equality, inequality, regex, or negative regex filters |
| `hints` | Query hints usable for storage optimization |
| `accepted_response_types` | Response formats accepted by client in preference order |

### 4.1. Conceptual Representation of a Request

```json
{
  "queries": [
    {
      "start_timestamp_ms": 1796520000000,
      "end_timestamp_ms": 1796523600000,
      "matchers": [
        {"name": "__name__", "type": "EQ", "value": "http_requests_total"},
        {"name": "cluster", "type": "EQ", "value": "prod-east"},
        {"name": "service", "type": "RE", "value": "checkout|payments"}
      ]
    }
  ],
  "accepted_response_types": ["STREAMED_XOR_CHUNKS", "SAMPLES"]
}
```

This JSON is **conceptual only**, not valid wire syntax, with synthetic labels and timestamps.

### 4.2. How the HTTP Query API Differs

The HTTP Query API accepts parameters such as:

```http
GET /api/v1/query?query=up%7Bjob%3D%22prometheus%22%7D
```

or:

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum(rate(http_requests_total[5m]))' \
  --data-urlencode 'start=2026-12-06T01:00:00Z' \
  --data-urlencode 'end=2026-12-06T02:00:00Z' \
  --data-urlencode 'step=60s'
```

Here, the **target server's query engine** evaluates the entire PromQL string and returns `resultType` and `result` in JSON.

## 5. Remote Read Response Types

Remote Read defines at least two response payload types:

| ResponseType | Payload | Significance |
| --- | --- | --- |
| `SAMPLES` | `ReadResponse` holding `QueryResult` / `TimeSeries` / raw samples | Easy compatibility, though large payloads consume high RAM |
| `STREAMED_XOR_CHUNKS` | Streamed `ChunkedReadResponse` carrying compressed chunks | Reduces buffering/overhead for large raw reads |

### 5.1. `SAMPLES` Response

Under `SAMPLES`, the server returns data shaped like:

```text
QueryResult[0]
  TimeSeries labels:
    __name__="up", job="checkout", instance="node-a"
  samples:
    (timestamp_ms, 1)
    (timestamp_ms, 1)
    ...
```

These are raw samples—not evaluated `avg_over_time`, `rate`, or `sum` outputs.

### 5.2. `STREAMED_XOR_CHUNKS` Response

Streaming ships encoded chunks to reduce memory spikes and bandwidth overhead, adding message framing and CRC checksums. Chunks may hold float samples or histogram representations depending on version/schema.

**Streaming raw chunks ≠ remote expression evaluation.** The querying engine still decodes and scans them to compute PromQL.

### 5.3. Negotiation and Compatibility

Clients can prefer `STREAMED_XOR_CHUNKS` over `SAMPLES`. If `accepted_response_types` is omitted, legacy servers default to `SAMPLES`. If the server supports none of the requested types, a protocol error occurs.

Never assume a backend supporting **Remote Write 2.0** automatically supports every **Remote Read** response mode—they are **independent protocols**.

### 5.4. The Remote Read API Is Not Yet Stable

Prometheus documentation explicitly states Remote Read is **not a stable API** and may change across non-major releases. Pin and test binary/backend releases, validate compatibility, and plan rollbacks during upgrades.

## 6. Raw Data Scale and Query Cost

Suppose 10,000 matching series scraped every 15 seconds are queried across 24 hours:

\[
10\,000 \times \frac{24\times 3600}{15} \approx 57\,600\,000
\]

That totals **57.6 million raw samples**. Aggregating down to one series at a 60-second step returns only:

\[
\frac{24\times 3600}{60}+1=1\,441\ \text{points}.
\]

This estimates raw point volume; real queries also pull `rate` lookback margins and vary with staleness, caching, downsampling, relabeling, and chunk alignment.

### 6.1. Why Does a Few-Kilobyte Response Still Burn Query-Node RAM?

- Prometheus A must receive, decode, and iterate through millions of raw series samples.
- XOR chunk streaming shrinks wire size without reducing the sample count entering PromQL operators.
- `rate` evaluates per individual series to process Counter resets before `sum`.
- Classic `histogram_quantile` needs every distinct `le` bucket series first.
- Intermediate PromQL vectors allocate working memory prior to final aggregation.
- `--query.max-samples` and `--query.timeout` can abort oversized queries.

### 6.2. Query Cost Does Not Scale With Panel Count

A dashboard with only two panels can crush a cluster if each scans 90 days across a million-series metric. Conversely, a 20-panel dashboard tightly scoped by `service` and backed by recording rules can be lightweight.

Cost drivers:

| Factor | Increasing It Typically Increases... |
| --- | --- |
| Matched series count | CPU, RAM, and network bytes |
| Time range | Raw samples scanned |
| Scrape frequency | Sample density per window |
| `query_range` steps | Evaluation iterations |
| Histogram bucket series | Cardinality |
| Multiple `remote_read` endpoints | Fan-out and potential duplicate pulls |
| Compression / chunk reuse | Cuts transfer bytes, not computation |
| Concurrent dashboard viewers | Query-engine and backend pressure |

Never promise fixed latencies or RAM footprints for Remote Read; benchmark realistic workloads and pick the right architecture.

## 7. Two Ways to Query Long-Term Data From Grafana

### 7.1. Option A: Grafana → Prometheus → `remote_read`

```text
Grafana --full PromQL--> Prometheus query engine
                          ├── local TSDB
                          └── remote_read --raw samples--> remote storage
                          └── evaluate PromQL locally here
```

Pros: minimal Grafana datasource changes; queries span local and remote storage transparently. Cons: the querying Prometheus node absorbs all raw sample transfer and compute load.

### 7.2. Option B: Grafana → Remote Backend Query API

```text
Grafana --full PromQL--> remote query frontend/backend
                           ├── locate blocks/shards
                           ├── evaluate PromQL
                           └── return final vector/matrix
```

Pros where supported: evaluation runs close to storage with distributed sharding, caching, query splitting, HA deduplication, and downsampling. Cons: requires backend datasource, tenant, role alignment, and verified PromQL semantics, potentially splitting local vs. remote views.

### 7.3. Never Confuse the URLs

| URL | Use For | Do Not Use For |
| --- | --- | --- |
| `/api/v1/read` | Protobuf Remote Read raw series | Default Grafana Prometheus HTTP datasource |
| `/api/v1/write` | Remote Write ingest receiver | `remote_read.url` |
| `/api/v1/query` | Instant PromQL evaluation | Remote Read transport |
| `/api/v1/query_range` | Range PromQL evaluation | Remote Read transport |
| `/metrics` | Exporter exposition text | Remote query or write APIs |

Backends frequently expose custom paths or dedicated ingest/query gateways. **Use provider-documented URLs rather than guessing host paths.**

## 8. Minimal `remote_read` Configuration

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-east

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]

remote_read:
  - name: archive-read
    url: "https://remote-storage.example.net/api/v1/read"
    remote_timeout: 30s
    read_recent: false
    filter_external_labels: true
```

`example.net` is a placeholder, and `/api/v1/read` only applies when the backend serves Remote Read at that path.

### 8.1. Key Configuration Fields

| Option | Meaning |
| --- | --- |
| `url` | Remote Read endpoint |
| `name` | Identifier in logs/metrics; keep unique |
| `remote_timeout` | HTTP request timeout; defaults to `1m` per docs |
| `read_recent` | Query remote even for ranges local TSDB supposedly covers? Default `false` |
| `filter_external_labels` | Attach external labels as remote selectors? Default `true` |
| `required_matchers` | Equality matchers required in a query before contacting this remote endpoint |
| `headers` | Custom HTTP headers allowed by contract; never override Prometheus-managed headers |
| `basic_auth` / `authorization` / `oauth2` / `tls_config` | Transport security matching auth policy |

### 8.2. Run `promtool` on the Target Release

```bash
promtool check config ./prometheus.yml
```

Config checking catches schema errors without validating that the remote endpoint actually speaks Remote Read, trusts TLS/creds, or holds data. Never modify production endpoints without authorization, backups, and a reload/rollback plan.

### 8.3. Do Not Confuse With `--web.enable-remote-write-receiver`

`remote_read` is a reading **client**. `--web.enable-remote-write-receiver` enables **receiving Remote Write** at `/api/v1/write` and is completely unrelated to Prometheus acting as a `remote_read` client (and separate from serving `/api/v1/read`).

## 9. `read_recent`: Avoiding Redundant Reads of Recent Data

Per official docs:

`read_recent` governs whether Prometheus queries the remote store across time windows where **local storage is considered complete**.

```yaml
remote_read:
  - url: "https://remote-storage.example.net/api/v1/read"
    read_recent: false
```

With the default `false`, Prometheus satisfies recent queries locally and hits remote storage only for history outside local coverage. This **does not hardcode X days** or alter remote retention.

### 9.1. When Enabled (`true`)

```yaml
remote_read:
  - url: "https://remote-storage.example.net/api/v1/read"
    read_recent: true
```

Now even recent queries contact the remote endpoint alongside local TSDB. This increases bandwidth/latency and creates overlap zones where the remote backend may still lag several minutes behind live scraping.

**Never flip `read_recent=true` hoping to "guarantee zero lost data."** It will not cure ingestion lag, gaps, label mismatches, or duplicates.

### 9.2. Retention Example

Local retention is 15 days; remote storage holds 90 days. Querying 45 days back hits remote storage once past local coverage. Pulling 45 days of raw data across the wire can overwhelm the query node—consider querying the backend's direct PromQL API for wide/long-horizon queries.

## 10. `required_matchers`: Scoping Remote Reads by Selector

`required_matchers` enforces equality matchers that must appear in a query before Prometheus contacts a given `remote_read` endpoint.

```yaml
remote_read:
  - name: archive-prod-east
    url: "https://remote-storage.example.net/api/v1/read"
    required_matchers:
      cluster: prod-east
      environment: production
```

A qualifying selector:

```promql
http_requests_total{
  cluster="prod-east",
  environment="production",
  service="checkout"
}
```

An overly broad selector:

```promql
http_requests_total{service="checkout"}
```

skips that remote endpoint while still reading local TSDB, misleading users into thinking remote coverage is working because graphs still render recent points.

### 10.1. Equality Differs From Regex

`cluster=~"prod-.*"` does not satisfy an equality requirement `cluster="prod-east"`. Plan multi-cluster routing explicitly rather than assuming regex matchers work in `required_matchers`.

### 10.2. `required_matchers` Is Not Access Control

It is purely **client-side endpoint selection**, not server-side authorization. Any user with direct network reachability to the remote endpoint bypasses client filters; enforce multi-tenant auth at the backend or gateway.

## 11. `filter_external_labels` and Bidirectional External Label Behavior

`global.external_labels` identifies a Prometheus instance externally without mutating series inside its local TSDB.

Query-side example:

```yaml
global:
  external_labels:
    cluster: prod-east
    replica: query-a

remote_read:
  - url: "https://remote-storage.example.net/api/v1/read"
    filter_external_labels: true
```

The Remote Read API specifies two complementary behaviors:

- When **serving Remote Read** via `/api/v1/read`, Prometheus appends its own external labels to returned series and rewrites incoming equality matchers targeting those external labels so its local TSDB (which lacks them) still matches.
- When **issuing Remote Read**, a querying Prometheus attaches its own external labels as equality matchers and strips them from returned series when merging into local query evaluation.

### 11.1. Empty Queries Due to Label Mismatch

Suppose the remote store holds:

```text
up{job="api",cluster="prod-west",replica="b"} 1
```

yet the querying Prometheus sets `cluster="prod-east"` in `external_labels`. With `filter_external_labels: true`, the client automatically adds `cluster="prod-east"` to its `ReadRequest`, returning zero series even though `prod-west` data exists.

### 11.2. `filter_external_labels: false`

```yaml
remote_read:
  - url: "https://remote-storage.example.net/api/v1/read"
    filter_external_labels: false
```

Useful when a central querying Prometheus must read clusters whose external labels differ from its own. Be careful with label merging, overlaps, and backend tenant enforcement—never toggle this to circumvent security boundaries.

### 11.3. Local vs. Remote Labels

A local query:

```promql
up{cluster="prod-east"}
```

returns empty if `cluster` exists solely in `external_labels`, whereas a Remote Read client querying `/api/v1/read` receives series decorated with it. **Never assume a label visible via Remote Read resides inside local TSDB.**

### 11.4. HA Replicas and Series Duplication

Two HA Prometheus instances scraping identical targets with `replica=a` and `replica=b` keep distinct writer identities. Remote Read performs **no automatic HA deduplication** across replicas. Stripping `replica`/`cluster` blindly before remote write or read causes collisions or double counting.

## 12. Three Levels of "Remote" Processing

| Level | Example | What Travels / Where Compute Runs |
| --- | --- | --- |
| Raw fetch | Prometheus `remote_read` | Label matchers + time bounds → raw samples/chunks |
| Storage hints | Client `ReadHints` | Hints optimize storage retrieval; never mandate full PromQL execution |
| Full expression evaluation | Grafana calling remote `/api/v1/query_range` | Full PromQL expression → backend computes and returns result |
| Distributed execution | Backend query frontend / queriers | AST parsed, split, sharded, and aggregated per backend design |

Do not assume a multi-node backend automatically parallelizes PromQL across Remote Read. Check simply: does the endpoint accept a **full PromQL expression** or solely **matchers and time bounds**?

## 13. Securing `remote_read`: TLS, Auth, and Sensitive Labels

Remote Read can expose **raw metrics** carrying internal IPs, topology labels, service/tenant names, and business volumes. Secure it like any sensitive telemetry API.

### 13.1. Basic Auth via Credentials File

```yaml
remote_read:
  - name: archive-basic
    url: "https://metrics-read.example.net/api/v1/read"
    basic_auth:
      username: "prometheus-reader"
      password_file: "/etc/prometheus/secrets/remote-read-password"
```

Keep `password_file` on the **Prometheus server's filesystem**, not an operator's laptop or Grafana host, and avoid committing plaintext passwords in Git.

### 13.2. Bearer Token via `authorization`

```yaml
remote_read:
  - name: archive-bearer
    url: "https://metrics-read.example.net/api/v1/read"
    authorization:
      type: Bearer
      credentials_file: "/etc/prometheus/secrets/remote-read-token"
```

Scope tokens strictly to **read-only** permissions for the allowed tenant/scope—never grant write or admin. Never put tokens in URLs or logs.

### 13.3. TLS With Private CA / mTLS

```yaml
remote_read:
  - name: archive-mtls
    url: "https://metrics-read.internal.example.net/api/v1/read"
    tls_config:
      ca_file: "/etc/prometheus/pki/remote-ca.pem"
      server_name: "metrics-read.internal.example.net"
      cert_file: "/etc/prometheus/pki/client.crt"
      key_file: "/etc/prometheus/pki/client.key"
```

This illustrates **mTLS**, requiring gateway/server trust and authorization for client certs. For server-auth-only TLS, omit `cert_file` and `key_file`. Never mask CA or SAN mistakes with `insecure_skip_verify: true` in production.

### 13.4. OAuth2 When Supported by Backend

```yaml
remote_read:
  - name: archive-oauth2
    url: "https://metrics-read.example.net/api/v1/read"
    oauth2:
      client_id: "prometheus-query-prod"
      client_secret_file: "/etc/prometheus/secrets/oauth-client-secret"
      token_url: "https://auth.example.net/oauth2/token"
      scopes: ["metrics.read"]
```

`metrics.read` is purely **illustrative**; follow your identity provider's actual scopes/audiences. `basic_auth`, `authorization`, and `oauth2` are mutually exclusive in a single HTTP client block.

### 13.5. Tenant Headers Must Bind to Authenticated Identity

Multi-tenant backends often require a provider-defined header, e.g.:

```yaml
remote_read:
  - name: example-multitenant
    url: "https://metrics-read.example.net/api/v1/read"
    authorization:
      credentials_file: "/etc/prometheus/secrets/remote-read-token"
    headers:
      X-Scope-OrgID: "payments"
```

`X-Scope-OrgID` is backend-specific, not universal. Where used, the gateway must verify that the authenticated identity owns that tenant—**never** trust arbitrary client headers alone as authorization.

### 13.6. Security Checklist

- Enforce HTTPS, hostname validation, and trusted CA chains.
- Restrict ingress/egress via network policies.
- Use least-privilege **read-only** credentials with rotation and auditing.
- Mount secrets via Kubernetes Secrets/vaults instead of ConfigMaps or Git.
- Redact raw label dumps from public tickets, screenshots, and logs.
- Enforce rate/query budgets on backends to prevent full-tenant scrapes.
- For cross-tenant querying, rely on an authorizing query gateway instead of disabling label guards locally.

## 14. Local vs. Remote Sources: Overlap, Staleness, and HA

A Prometheus instance configured with `remote_read` unifies local TSDB and remote targets—not as automatic redundancy that "improves accuracy by having two copies":

- Local and remote can hold **overlapping series and timestamps**.
- Remote ingestion lags slightly behind local scraping.
- Remote stores may have distinct retention or downsampling tiers.
- HA replicas carry distinct `external_labels`.
- One source may miss ranges or rename recording rules.
- Identical labelsets across sources can collide with duplicate or out-of-order samples.

### 14.1. Overlap Cannot Cure Data Gaps

If local Prometheus records instantaneously while the remote store trails by 60 seconds, setting `read_recent=true` hits both sources—neither improving freshness nor avoiding extra complexity.

When queries return empty or duplicated series, check:

1. Does the time range sit inside local/remote retention?
2. Is `read_recent` true or false?
3. Did `filter_external_labels` inject conflicting matchers?
4. Is the remote store lagging on ingestion?
5. Are multiple senders writing identical labelsets?
6. Where does HA deduplication live (by `replica` or backend engine)?

### 14.2. Staleness and Lookback Semantics

PromQL applies staleness and lookback windows relative to evaluation timestamps. Even when Remote Read retrieves historical raw samples, instant evaluation obeys those semantics.

An instant query at `time=now` will miss yesterday's data despite Remote Read access unless evaluated at yesterday's timestamp or via a range covering those points.

### 14.3. Un-Deduplicated Multi-Replica Raw Series

Suppose remote storage holds:

```text
http_requests_total{service="checkout",cluster="prod",replica="a"}
http_requests_total{service="checkout",cluster="prod",replica="b"}
```

Evaluating:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
```

doubles the true request rate! Never "fix" it by dividing by 2, because one replica may have gaps. Use HA deduplication in the backend/query layer or filter cleanly by source.

### 14.4. `external_labels` Only Fill Missing Labels

If a metric already carries `cluster="staging"`, setting `global.external_labels.cluster="production"` will not overwrite it. Remote Read equality matching inspects the series' actual final labels, so audit ingest relabeling before tweaking query filters.

## 15. `ReadHints`, Native Histograms, and Advanced Query Features

### 15.1. What `ReadHints` Typically Include

In Protobuf, `ReadHints` exposes:

```proto
message ReadHints {
  int64 step_ms = 1;
  string func = 2;
  int64 start_ms = 3;
  int64 end_ms = 4;
  repeated string grouping = 5;
  bool by = 6;
  int64 range_ms = 7;
}
```

Backends can leverage hints to prune blocks or pick optimized read paths, yet hints never act as a full PromQL AST or contract to return pre-aggregated answers.

### 15.2. Native Histograms Require Protocol Alignment

When metrics are **native histograms** rather than float series or classic buckets, verify that both Remote Read client and server exchange compatible chunk encodings across versions. Older clients only handle float XOR chunks or handle histograms differently.

Never assume **Remote Write 2.0** support automatically confers **Remote Read** compatibility for native histograms. Test live PromQL queries end to end.

### 15.3. Exemplars and Metadata Do Not Automatically Ride `remote_read`

While Remote Write carries exemplar and metadata extensions, Remote Read Protobuf focuses primarily on sample and chunk retrieval. Never assume `remote_read` automatically propagates trace exemplars or metric metadata into Grafana—verify dedicated APIs per backend.

### 15.4. PromQL Engine Semantics Follow the Querying Node

A backend may store samples cleanly while a querying Prometheus on a different version applies different subquery, native histogram arithmetic, or function flags. Conversely, querying the backend directly uses the backend's PromQL engine. Document exact binary versions, queries, and timestamps when testing parity.

## 16. Two-Prometheus Isolated Lab: Source Has Data, Client Uses `remote_read` Only

This lab proves: **Prometheus B scrapes zero targets yet evaluates PromQL over Prometheus A's data via Remote Read—and PromQL executes on B.**

These commands run on Linux/WSL/macOS with local Prometheus binaries using fresh paths and loopback-only ports—not inside this repository workspace.

### 16.1. Lab Diagram

```mermaid
flowchart LR
  SRC["Source Prometheus A<br/>127.0.0.1:19090"] -->|"self-scrape"| TS["TSDB A"]
  CLIENT["Prometheus B<br/>127.0.0.1:19091<br/>scrape_configs: []"] -->|"POST /api/v1/read"| SRC
  SRC -->|"raw samples/chunks"| CLIENT
  CURL["curl /api/v1/query"] -->|"PromQL expression"| CLIENT
  CLIENT -->|"vector/matrix JSON"| CURL
```

Data placement:

- A scrapes itself every 15 s, storing `up{job="remote-source-self"}`.
- B configures zero scrape targets, holding nothing locally.
- When B receives a PromQL query and issues Remote Read to A, A's data surfaces in B's query response.

### 16.2. Create Clean Directories

```bash
LAB="/tmp/prometheus-remote-read-lab"

test ! -e "$LAB" || {
  echo "Lab folder already exists; choose a new path" >&2
  exit 1
}

mkdir -p "$LAB/source-data" "$LAB/client-data"
```

**Never** run recursive deletes against live TSDB directories; pick a fresh path instead.

### 16.3. Configure Source Prometheus A

Create `$LAB/source.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: remote-source-self
    static_configs:
      - targets: ["127.0.0.1:19090"]
```

Leave `external_labels` unset initially to simplify label matching; external labels get their own follow-up experiment.

### 16.4. Start Source A

```bash
promtool check config "$LAB/source.yml"

prometheus \
  --config.file="$LAB/source.yml" \
  --storage.tsdb.path="$LAB/source-data" \
  --web.listen-address=127.0.0.1:19090
```

Run in terminal A (pick an alternate port and update both config/target if 19090 is busy).

### 16.5. Confirm Source Has Raw Samples

In a second terminal:

```bash
curl -fsS 'http://127.0.0.1:19090/-/ready'

curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="remote-source-self"}'
```

Wait a couple of scrape intervals; the query should return value `1`.

### 16.6. Configure Client Prometheus B

Create `$LAB/client.yml`:

```yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s

scrape_configs: []

remote_read:
  - name: loopback-source
    url: "http://127.0.0.1:19090/api/v1/read"
    remote_timeout: 15s
    read_recent: true
    filter_external_labels: false
```

**Why these two lab settings:**

- `read_recent: true` forces B to ask A for recent timestamps even without historical blocks.
- `filter_external_labels: false` prevents B from injecting external label matchers unexpectedly.

Plain HTTP without TLS is **strictly for localhost lab testing**—never copy plaintext configs to production remote servers.

### 16.7. Start Client B

```bash
promtool check config "$LAB/client.yml"

prometheus \
  --config.file="$LAB/client.yml" \
  --storage.tsdb.path="$LAB/client-data" \
  --web.listen-address=127.0.0.1:19091
```

**Never** point A and B at the same TSDB folder; each server owns an independent directory and lock file.

### 16.8. Query Raw Samples Through B

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="remote-source-self"}'
```

B should return `up` for `remote-source-self` **despite having zero scrape configs**—proving B fetched raw samples from A via `remote_read`.

If empty:

- Verify A is alive and already ingested `up`.
- Verify B loaded the right config.
- Verify URL, port, and loopback networking.
- Ensure evaluation timestamps cover periods where A holds samples.
- Check Remote Read logs/metrics and HTTP codes.

### 16.9. Evaluate PromQL Expressions on B

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=avg_over_time(up{job="remote-source-self"}[1m])'
```

B fetches A's raw `up` samples over the past minute and evaluates `avg_over_time` locally (~1 when self-scrapes succeed).

Try aggregating too:

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=sum by(job) (avg_over_time(up{job="remote-source-self"}[1m]))'
```

**Key insight:** A never receives the expression `sum(avg_over_time(...))` to evaluate; A merely serves raw series over `/api/v1/read`.

### 16.10. Range Query on B

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query_range' \
  --data-urlencode 'query=avg_over_time(up{job="remote-source-self"}[1m])' \
  --data-urlencode 'start=2026-12-06T03:00:00Z' \
  --data-urlencode 'end=2026-12-06T03:10:00Z' \
  --data-urlencode 'step=30s'
```

These timestamps are **illustrative**—substitute timestamps matching when your A instance actually ran; empty results outside your run window are expected.

### 16.11. Contrast With Direct Query API on A

```bash
curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=avg_over_time(up{job="remote-source-self"}[1m])'
```

Querying A directly runs compute on **A** using local TSDB; querying B runs compute on **B** over raw data pulled from A via Remote Read. Identical answers hide totally different execution topologies—inspect `/api/v1/read` traffic on A and Remote Read client metrics on B to confirm.

### 16.12. Stop the Lab

Stop both processes cleanly in their terminals before removing temporary lab folders. Never run cleanup commands against production TSDBs, and never leave unauthenticated `/api/v1/read` listeners exposed publicly.

## 17. Extended Lab: Impact of `external_labels`

### 17.1. Add `external_labels` on A

Update lab A's config:

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: lab-east
```

After reloading A, A attaches `cluster="lab-east"` to series served over `/api/v1/read`, even though A's local raw TSDB omits `cluster`.

### 17.2. Compare Labels Across Both Endpoints

On A (local HTTP query):

```promql
up{job="remote-source-self",cluster="lab-east"}
```

returns empty because `cluster` is an external label, absent from local raw series.

On B (Remote Read from A with `filter_external_labels: false`):

```promql
up{job="remote-source-self",cluster="lab-east"}
```

succeeds because A injects external labels when serving `/api/v1/read`.

### 17.3. Client Filter Mismatch Case

If B sets `external_labels.cluster=lab-west` with `filter_external_labels=true` while A exports `cluster=lab-east`, B attaches an equality matcher `cluster="lab-west"` that matches zero series on A. That illustrates why external labels must be planned intentionally across senders, readers, and backends.

### 17.4. Avoid Overgeneralizing From the Lab

If a target already includes `cluster`, `external_labels` will not overwrite it. Non-Prometheus remote backends may handle external labels differently—verify exact behavior against your real backend version.

## 18. Extended Lab: `required_matchers` and `read_recent`

### 18.1. Testing `required_matchers`

On B, while A exposes `cluster` in Remote Read responses, configure:

```yaml
remote_read:
  - name: loopback-source
    url: "http://127.0.0.1:19090/api/v1/read"
    read_recent: true
    filter_external_labels: false
    required_matchers:
      cluster: lab-east
```

Compare two queries:

```promql
up{job="remote-source-self"}
```

```promql
up{job="remote-source-self",cluster="lab-east"}
```

Typically, only selectors containing the mandatory equality matcher hit the remote source, leaving the first query empty on B (which scrapes nothing locally). Check logs and metrics per version if external label rewriting interacts specially.

### 18.2. Testing `read_recent`

Because B holds no local samples in the lab, `read_recent: true` ensures B contacts A for recent timestamps. Switching to `false` allows Prometheus to skip remote calls across ranges considered locally covered—verify exact time ranges and logs per version rather than assuming universal behavior.

### 18.3. Change One Setting at a Time

Adjust one option, validate with `promtool check config`, reload/restart B cleanly, and record before/after results rather than altering `external_labels`, `required_matchers`, and `read_recent` simultaneously.

## 19. Practical Performance Comparison Plan

Rather than benchmarking localhost, establish a controlled methodology:

| Check | Remote Read Path | Direct Backend Query API |
| --- | --- | --- |
| Query expression | Identical | Identical |
| Evaluation range | Identical timestamps | Identical timestamps |
| Step | Identical step | Identical step |
| Data scope | Identical labels, tenant, retention | Identical labels, tenant, retention |
| Compute node | Prometheus B | Backend query servers |
| Network measured | Between B and Remote Read server | Between Grafana and backend |
| Memory / CPU | B + Remote Read server | Backend query frontend/queriers |
| Result parity | B's PromQL output | Backend's PromQL output |
| Architectural perks | Local + remote merge | Backend sharding, caching, downsampling |

### 19.1. Pick Representative Query Tiers

Test three scopes:

1. **Narrow:** one series (`up{instance="..."}`) over 1 hour.
2. **Medium:** `sum by(job)(rate(http_requests_total[5m]))` for one service over 24 hours.
3. **Wide:** `histogram_quantile(0.95,sum by(service,le)(rate(..._bucket[5m])))` across many services over 30 days.

Never run wide benchmark queries on production during peak hours; use staging, sampled datasets, or quota-isolated environments.

### 19.2. Measurements to Capture

- End-to-end Query API duration and query-engine sample count.
- Peak RSS / Go heap and CPU on querying Prometheus.
- Network ingress/egress between query node and storage.
- Series/chunks returned remotely and response bytes.
- Backend Remote Read / query duration, error rates, and cache hits.
- Concurrency, timeouts, and limit errors.
- Output value/timestamp parity ensuring identical semantics.

### 19.3. Caching Is Not Compute Pushdown

A Remote Read backend caching raw chunks serves reads faster without evaluating `sum(rate(...))` remotely, whereas a direct query API can employ result caching. Always track *where expressions evaluate*, not just low latency.

## 20. Monitoring the Remote Read Client and Query Engine

When Remote Read slows down, instrument **querying Prometheus, network, and backend together**. Self-metric names and labels can differ across Prometheus versions, so verify `/metrics` and `HELP` lines on your running binary.

### 20.1. Remote Read Client Metrics

Common Prometheus Remote Read client families include:

- `prometheus_remote_read_client_queries_total`: total requests sent to Remote Read endpoints, typically labeled with remote name, endpoint, response type, and HTTP code.
- `prometheus_remote_read_client_queries`: currently in-flight Remote Read queries.
- `prometheus_remote_read_client_request_duration_seconds`: request duration histogram; for streamed responses, this may cover only initial request setup rather than **total stream consumption time**, depending on version.

Verify actual labels—never assume every release exposes identical `remote_name`, `code`, or `response_type` labels.

### 20.2. Request Rate Query Pattern

```promql
sum by(code) (
  rate(prometheus_remote_read_client_queries_total[5m])
)
```

Where `code` exists, this tracks Remote Read request rate by HTTP status. Adjust selectors after checking raw `/metrics` if names or labels differ.

### 20.3. In-Flight Remote Queries

```promql
sum(prometheus_remote_read_client_queries)
```

Sustained growth signals a slow backend or high concurrent query demand; correlate with Prometheus engine latency and backend telemetry.

### 20.4. Request Latency Percentile

Where histogram buckets exist under that name:

```promql
histogram_quantile(
  0.95,
  sum by(le) (
    rate(
      prometheus_remote_read_client_request_duration_seconds_bucket[5m]
    )
  )
)
```

**Never equate this p95 with end-to-end stream/PromQL latency.** Prometheus source comments note that for streamed reads, request duration may capture only the initial request phase rather than reading all streamed chunks. Track user-perceived latency from Grafana or the Prometheus HTTP Query API directly.

### 20.5. Query Engine and HTTP Telemetry

Common metrics:

- `prometheus_engine_query_duration_seconds`: query execution stage timings.
- `prometheus_engine_queries`: active concurrent PromQL queries.
- `prometheus_http_requests_total`: HTTP requests by handler and code.
- `process_resident_memory_bytes` and Go runtime metrics: memory pressure.
- Node/container CPU and network stats: resource saturation.

Verify exact names/labels per release instead of hardcoding unverified identifiers.

### 20.6. Telemetry Needed on the Receiver

- Remote Read request rates and status codes.
- Storage/query read latency.
- Returned series, samples/chunks, and response bytes.
- Cache hits/misses, block reads, and object-store I/O.
- Backend CPU, RAM, concurrency, and throttling.
- Tenant quotas, rejected queries, and enforced limits.

An HTTP 200 query pulling millions of samples still spikes query-node CPU and RAM—**success does not equal efficiency**.

## 21. Guarding PromQL Resources on Query Nodes

Key Prometheus query protection flags:

| Flag | Purpose |
| --- | --- |
| `--query.timeout` | Prevent runaway queries |
| `--query.max-samples` | Cap samples loaded into the query engine |
| `--query.max-concurrency` | Limit concurrent query execution |

**Never crank all three limits way up** to "fix slow queries"—you risk OOMing Prometheus and breaking scraping or alerting rules. Fix in order:

1. Tighten selectors (`job`, `cluster`, `service`, tenant).
2. Narrow time ranges and increase query step where appropriate.
3. Precompute hot patterns via recording rules.
4. Route long/wide scans to a backend direct query API.
5. Inspect backend indexing, caching, and downsampling.
6. Only adjust concurrency/sample caps after measuring real load safely.

### 21.1. Recording Rules Cut Query Compute—Without Backfilling Past Data

For frequent RPS queries:

```yaml
groups:
  - name: example-precompute
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by(cluster, service) (
            rate(http_requests_total[5m])
          )
```

Recording rules write forward from **evaluation time onward**—they do not retroactively compute 90 days of history when you enable `remote_read`. Historical pre-aggregations require pre-existing series or approved backfill procedures.

### 21.2. Querying Raw Classic Histograms Costs More Than Counters

Classic histograms fan out across dozens of `_bucket{le="..."}` series:

```promql
histogram_quantile(
  0.95,
  sum by(service, le) (
    rate(http_request_duration_seconds_bucket{
      cluster="prod-east"
    }[5m])
  )
)
```

Evaluating 90 days cluster-wide fetches every raw bucket series first. Dropping `le` before `histogram_quantile` is invalid and corrupts distributions.

### 21.3. Avoid High-Cardinality Dynamic Labels

Series carrying `request_id`, `user_id`, or unnormalized URLs force Remote Read to fetch vast numbers of series. Fix cardinality at instrumentation/relabeling and retention rather than wrapping queries in `topk`—`topk` only prunes **outputs after reading and evaluating all matching inputs**.

## 22. Troubleshooting: Empty Results Despite Remote Data Existing

Ordered checklist:

1. Query the metric **directly on the source** at a timestamp known to hold samples.
2. Verify `remote_read.url` points to the Remote Read endpoint, not `/api/v1/query`.
3. Confirm Prometheus loaded the updated config and passed `promtool check config`.
4. Check `read_recent` and whether the time range sits inside local TSDB coverage.
5. Check whether `required_matchers` skipped contacting the remote store.
6. Check `filter_external_labels` and external label values for mismatches.
7. Verify network connectivity, TLS, auth, and tenant headers.
8. Inspect Remote Read client metrics and logs for HTTP codes/payload errors.
9. Verify labels, time bounds, retention, and sample types directly on the backend.
10. Re-run the **exact same expression and timestamp** against Prometheus and the backend's direct query API (if present).

### 22.1. Remote Read Cannot Fix Metrics Never Exported

If the backend receives data via `remote_write` from a Prometheus whose `write_relabel_configs` dropped the metric, Remote Read cannot recover dropped history. Audit the ingest pipeline before tuning read settings.

### 22.2. Empty Results Due to Evaluation Timestamp

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="remote-source-self"}' \
  --data-urlencode 'time=2026-12-06T03:05:00Z'
```

Queries only succeed when samples exist near that timestamp within lookback semantics. Always pin timestamps to real data windows—querying `now` will not return last year's archive.

### 22.3. Empty Results Due to Label Filters

If `required_matchers` demands `cluster="prod-east"` while metrics carry `cluster="prod-west"`, queries skip the remote store or return nothing. Distinguish scoping mistakes from TSDB corruption.

### 22.4. Empty Results Due to Renamed Metrics

Exporters (Micrometer, Node Exporter, `kube-state-metrics`, etc.) evolve metric and label names across releases. Confirm exact series names at the source before blaming Remote Read.

## 23. HTTP and Protocol Errors Reference

| Symptom | Likely Cause | Next Step |
| --- | --- | --- |
| HTTP **401** | Expired/invalid token or missing creds | Check secret files, OAuth2 token, auth gateway |
| HTTP **403** | Unauthorized read or tenant mismatch | Check scopes, IAM, tenant policy |
| HTTP **404** | Wrong URL path or proxy routing | Confirm official `/api/v1/read` endpoint |
| HTTP **405** | GET probe rejected by POST-only endpoint | Remote Read uses POST Protobuf |
| HTTP **400 / 415** | Invalid Protobuf, encoding, or response type | Check versions, protocol compatibility, logs |
| HTTP **429** | Rate limit / query quota exceeded | Reduce concurrency, check backend quotas/backoff |
| HTTP **5xx** | Backend, gateway, or storage failure | Check receiver logs, storage health, retries |
| Context deadline exceeded | Tight `remote_timeout` or heavy scan | Inspect latency, time span, backend CPU |
| TLS `x509` unknown authority | Untrusted CA chain | Provide correct `tls_config.ca_file` |
| TLS hostname mismatch | URL / SAN / SNI mismatch | Fix DNS/cert instead of disabling verification |
| Remote Read never invoked | `required_matchers` / `read_recent` logic | Check time range, selector, config |
| HTTP 200 yet empty result | Label mismatch, retention, lookback, backend rules | Check raw series and timestamps directly |
| Query OOM or `max-samples` | Excessive raw sample fetch | Narrow matchers/range or query backend directly |
| Duplicate / overlapping series | Multiple sources sharing labels | Align external labels and HA deduplication |

### 23.1. Query API JSON Error vs. Remote Read Transport Error

Querying Prometheus B via `/api/v1/query_range` might return JSON like:

```json
{
  "status": "error",
  "errorType": "execution",
  "error": "remote read request failed"
}
```

This is an **illustrative Query API error wrapper**—root causes live in B's logs and Remote Read transport/TLS/HTTP responses. Exact `errorType` strings vary by release.

### 23.2. `GET /api/v1/read` Is Not a Health Check

Running:

```bash
curl -fsS 'http://127.0.0.1:19090/api/v1/read'
```

and getting an error does not mean Remote Read is broken—the endpoint speaks **Snappy-compressed binary Protobuf over POST**, not HTTP GET JSON. Check server health with `/-/ready` or test Remote Read via a real client or Protobuf tool.

### 23.3. Never Raise Timeouts to Paper Over 401/403

Longer `remote_timeout` values will never fix auth, 404, or encoding mismatches. Classify by HTTP status before tuning timeouts.

## 24. When Both Query Paths Disagree, Diagnose Before Blaming Either Side

Comparing:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
```

between (A) Prometheus `remote_read` and (B) the backend's direct query API can legitimately differ due to:

- Different **evaluation timestamps** (always pin `time=...`).
- Differing range `step`, lookback, or `rate` windows.
- Local recent reads vs. lagging remote ingestion.
- Local + remote overlap or modified external labels.
- Backend downsampling, deduplication, partial reads, or caching.
- `required_matchers` omitting series on one path.
- Differing PromQL engine versions, feature flags, or sample types.
- Tenant/permission filtering dropping series on one side.

### 24.1. Protocol Parity ≠ Semantic Equivalence

Matching scalars at one timestamp do not guarantee full query equivalence. Verify:

- Raw series labels and timestamps.
- Simple instant vectors like `up`.
- Range vector sample counts.
- Counter rates and aggregations.
- Classic and native histogram queries where used.
- Staleness, gaps, HA dedup, and external-label filtering.

### 24.2. Pin Fixed Timestamps

```bash
T='2026-12-06T03:10:00Z'
Q='sum(rate(http_requests_total{service="checkout"}[5m]))'
```

Evaluate identical `Q` and `T` on both APIs instead of comparing sliding "Last 15m" UI views opened seconds apart.

## 25. When to Choose `remote_read`

### 25.1. Good Fit

- You already rely on a Prometheus query node and occasionally pull older archive ranges.
- Workloads involve **low series cardinality**, tight matchers, and bounded time windows.
- You want local TSDB and remote storage unified under one Prometheus query engine.
- The backend exposes only Remote Read without its own PromQL query service.
- Ops actively monitors and sizes CPU/RAM/network on the querying Prometheus server.
- Team manages `read_recent`, external labels, matchers, and version compatibility cleanly.

### 25.2. Consider Alternatives When

- Aggregating 30–365 days across millions of series.
- Supporting hundreds of concurrent dashboard users.
- Needing HA deduplication, sharding, multi-tenant isolation, and query caching.
- Your backend already offers a strong **Prometheus-compatible HTTP Query API**.
- Pulling raw samples into one Prometheus query node saturates CPU/RAM/network.
- Queries routinely hit `--query.max-samples`, timeouts, or OOMs.
- Heavy analytical queries must stay isolated from critical scraping and rule evaluation.

### 25.3. Selection Matrix

| Requirement | Starting Choice | Mandatory Check |
| --- | --- | --- |
| Read older data for one job | `remote_read` | Required matchers, time bounds, versions |
| Inspect a few recent remote metrics | `remote_read` with tuned `read_recent` | Ingest lag and overlap |
| 90-day service aggregation dashboard | Direct backend query API if supported | Compute location, cost, PromQL parity |
| Multi-replica HA deduplication | HA-aware deduplicating query layer | Zero double-counting, clean replica labels |
| Multi-cluster / multi-tenant data | Authorizing query frontend | Tenant isolation and external-label guards |
| No remote query API—Remote Read only | Prometheus query engine via `remote_read` | Memory and timeout budgets |
| Shipping local metrics outward | `remote_write` | Receiver ingest/retention (**not `remote_read`**) |
| Restoring local TSDB after disk loss | Snapshots / backups / restore | Remote Read **is not local DB backup** |

## 26. On-Call Runbook: 90-Day Dashboard Timing Out

A 90-day `p95 latency` dashboard hits `/api/v1/query_range` on Prometheus B and times out after 1 minute.

### Step 1 — Trace the Query Path

Does Grafana point to Prometheus B or the backend query frontend? If B, check its `remote_read` config—confirming B executes PromQL locally.

### Step 2 — Narrow the Query

From:

```promql
histogram_quantile(
  0.95,
  sum by(service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

test a tighter selector:

```promql
histogram_quantile(
  0.95,
  sum by(service, le) (
    rate(http_request_duration_seconds_bucket{
      cluster="prod-east",
      service="checkout"
    }[5m])
  )
)
```

If narrowing makes it fast, high cardinality / broad selector fan-out—not solely network speed—is the driver.

### Step 3 — Step Down the Time Range Systematically

Test 1 h, 24 h, 7 d, and 30 d with identical selectors while recording duration, CPU, and RAM. Observing how cost scales pinpoints whether recording rules, backend query offloading, or retention limits—not higher timeouts—are required.

### Step 4 — Inspect Remote Read Client & Backend Telemetry

On Prometheus B, check request rates, durations, in-flight reads, errors, and logs. On the backend, inspect returned chunks, bytes per query, read durations, and storage I/O.

### Step 5 — Verify Series Identity & Deduplication

Never combine two HA replicas as identical raw series: inspect `cluster`, `replica`, external labels, and backend deduplication. Never compute `avg` across two replicas' p95 percentiles.

### Step 6 — Benchmark the Backend Direct Query API

If the backend offers `/api/v1/query_range`, run the identical PromQL/start/end/step with proper tenant creds. If distributed backend evaluation performs substantially better, consider switching Grafana datasources while clarifying local-vs-remote visibility boundaries.

### Step 7 — Verify Acceptance Criteria

After remediation:

- Zero timeouts under expected query concurrency.
- Accurate p95 values and scoped labels.
- Data gaps and HA deduplication verified.
- Query CPU/RAM/network on Prometheus B never starve scrapes or rule evaluation.
- Dashboards and alerts have clear ownership, SLOs, and sustainable query budgets.

## 27. Common Conceptual Misconceptions

| False Claim | Reality |
| --- | --- |
| "`remote_read` forwards the full PromQL expression" | It sends label matchers and time bounds, pulling raw samples/chunks |
| "`SAMPLES` returns `sum(rate())` results" | `SAMPLES` carries raw time series values |
| "`STREAMED_XOR_CHUNKS` means remote compute pushdown" | Streaming alters wire transport/encoding, not compute location |
| "`ReadHints.func` forces the backend to compute `rate`" | Hints aid storage optimization; they are not full PromQL ASTs |
| "`/api/v1/read` equals `/api/v1/query_range`" | Two separate protocols and endpoints |
| "Enabling Remote Write implies Remote Read works" | Write and Read are separate protocols each backend must support |
| "Enabling `remote_read` gives Grafana 90 days instantly" | Requires backend retention, matching labels, and aligned selectors |
| "`read_recent=true` always yields more complete data" | Adds overlap/lag risk and cannot recover dropped samples |
| "`required_matchers` enforces tenant security" | It is a client-side filter, not authentication/authorization |
| "`external_labels` overwrite all local labels" | Applied only when missing; never persisted into local TSDB |
| "Summing across two HA replicas stays accurate" | Usually double-counts traffic |
| "Tiny query output guarantees cheap query execution" | Raw input series/chunks scanned can be massive |
| "Empty query output means the remote server is dead" | Often matchers, timestamps, lookback, or retention mismatches |
| "Fix timeouts by raising `--query.max-samples` endlessly" | Invites OOMs and destabilizes Prometheus |
| "Backend chunk caching equals PromQL pushdown" | Caching raw chunks differs from where expressions evaluate |
| "Remote Read API is guaranteed stable across versions" | Official docs explicitly mark it unstable |
| "Point Grafana directly at `/api/v1/read`" | Grafana requires an evaluating PromQL Query API |
| "Remote Read doubles as TSDB backup" | Read transport is no substitute for snapshot/backup/restore workflows |

## 28. `remote_read` Configuration and Acceptance Checklist

### 28.1. Pre-Deployment

- [ ] Confirm backend supports **Remote Read**, not solely Remote Write or HTTP Query API.
- [ ] Obtain official URL/path from provider—never assume from `/api/v1/query_range`.
- [ ] Document sender/backend versions and supported response types.
- [ ] Size expected series counts, time spans, cardinality, and query concurrency.
- [ ] Decide intentionally whether PromQL executes on Prometheus or backend based on workload.
- [ ] Provision least-privilege TLS/read-only auth for the exact tenant without leaking secrets.
- [ ] Define `read_recent`, `required_matchers`, and `filter_external_labels`.
- [ ] Audit `external_labels` and HA replica identities across sender and reader.
- [ ] Capture baseline queries, labels, and timestamps for validation.
- [ ] Prepare a rollback plan to remove `remote_read` without disrupting scrapes or alerts.

### 28.2. Post-Configuration

- [ ] `promtool check config` passes on the target Prometheus version.
- [ ] Reload succeeded with zero startup/runtime config errors.
- [ ] Narrow raw selector queries succeed via the Remote Read client.
- [ ] Confirmed requests hit remote `/api/v1/read` (not solely local TSDB).
- [ ] Both instant and range queries return accurate timestamps.
- [ ] Functions (`avg_over_time`, `rate`, `sum`) evaluate cleanly on the querying Prometheus.
- [ ] External labels cause neither silent empty drops nor cross-tenant leaks.
- [ ] Recent queries exhibit no unexpected overlap or lag spikes.
- [ ] Historical queries beyond local retention return expected archived ranges.
- [ ] Zero recurring HTTP 4xx/5xx, TLS, or timeout failures.
- [ ] Remote Read client request rates, in-flight counts, and durations monitored.
- [ ] Query-node RAM/CPU and `--query.max-samples` remain comfortably within budget.

### 28.3. When Choosing Direct Backend Querying

- [ ] Backend Query API honors PromQL and native/classic histogram semantics.
- [ ] Grafana datasource targets the **query endpoint**, not write or Remote Read paths.
- [ ] Parity tests match time range, step, and labels across outputs.
- [ ] Backend query frontend, deduplication, and downsampling configured appropriately.
- [ ] Tenant auth, caching, and query budgets verified.
- [ ] Strategy handles recent vs. historical continuity cleanly without overlap confusion.

## 29. Exercises With Answers

**Exercise 1.** A dashboard sends `sum(rate(http_requests_total[5m]))` to Prometheus B configured with `remote_read` against A. Where do `rate` and `sum` run?

*Answer:* Inside **Prometheus B's PromQL engine**; A serves raw series/chunks matching label selectors and time bounds.

**Exercise 2.** How can a query returning only 100 points require B to read 5 million raw samples?

*Answer:* The output is aggregated, whereas `rate`, `sum`, or quantiles require reading all underlying raw samples across the window beforehand.

**Exercise 3.** Does `POST /api/v1/read` accept JSON `{"query":"up"}`?

*Answer:* No. Remote Read uses Snappy-compressed binary Protobuf matching its schema, not the JSON HTTP PromQL API.

**Exercise 4.** If a backend supports `/api/v1/query_range`, does it automatically support `/api/v1/read`?

*Answer:* No. They are distinct protocols and endpoints; check backend docs.

**Exercise 5.** Does receiving `STREAMED_XOR_CHUNKS` mean the backend computed p95 remotely?

*Answer:* No; streaming only changes wire encoding and transport of raw chunks.

**Exercise 6.** `ReadHints` help storage optimize reads, yet do they force full PromQL pushdown?

*Answer:* No. Hints are not a full PromQL AST.

**Exercise 7.** Local storage covers recent data and `read_recent=false`. Must Prometheus query remote storage for every recent query?

*Answer:* No. `read_recent: false` skips remote fetches across periods considered locally covered.

**Exercise 8.** Remote storage holds `cluster=prod-west`, client external label is `cluster=prod-east`, and `filter_external_labels=true`. What happens?

*Answer:* The client appends a mismatched `cluster="prod-east"` equality filter, causing empty query results.

**Exercise 9.** Why isn't `required_matchers.cluster=prod-east` valid tenant authorization?

*Answer:* It runs solely on the client and cannot block direct network requests to the backend; authorization must be enforced server-side.

**Exercise 10.** Local `up{job="api"}` returns 1 while historical remote queries return empty. Does that prove Remote Read is broken?

*Answer:* No. Verify time ranges, remote retention, `required_matchers`, external labels, and whether the backend actually contains those series.

**Exercise 11.** Two HA replicas store identical traffic remotely. What goes wrong with raw `sum(rate(...))` without deduplication?

*Answer:* Double counting. Configure HA-aware deduplication or select a single replica.

**Exercise 12.** If `remote_write` succeeded, is `remote_read` guaranteed to return data?

*Answer:* No. The backend must independently support Remote Read, matching scopes, indexing, and retention—verify explicitly.

**Exercise 13.** What is worth evaluating instead of `remote_read` for 90-day queries across millions of series?

*Answer:* A backend Query API / query frontend evaluating full PromQL close to storage with distributed sharding and caching, where supported.

**Exercise 14.** Why shouldn't you simply set `remote_timeout=60m` to stop 90-day query timeouts?

*Answer:* The querying Prometheus can still exhaust RAM/CPU; optimize scope, pre-aggregation, and query architecture first.

**Exercise 15.** In the lab, B scrapes no targets yet returns A's `up`. What does that prove?

*Answer:* B pulls raw samples from A via Remote Read and runs `avg_over_time(up[1m])` locally on those fetched samples.

**Exercise 16.** Does setting `filter_external_labels=false` grant access across all tenants?

*Answer:* No. Backends still enforce independent auth/authz; that flag only adjusts client-side selector rewriting.

**Exercise 17.** How can you tell a backend truly evaluates PromQL remotely?

*Answer:* Clients submit full PromQL expressions to the backend's Query API and receive evaluated vector/matrix results, confirmed by backend docs and metrics.

**Exercise 18.** Why can identical expressions return different outputs across two query paths?

*Answer:* Differences in evaluation timestamp, step, lookback, external labels, remote ingest lag, deduplication, engine version/flags, or source scope—always pin timestamps when comparing.

**Exercise 19.** If Remote Read switches from chunks to `SAMPLES`, does `sum(rate(...))` semantics change?

*Answer:* Not by protocol intent; transport format and memory overhead change while evaluation stays on the querying Prometheus.

**Exercise 20.** Does `read_recent=true` turn local Prometheus into a distributed remote query frontend?

*Answer:* No. It only triggers remote fetches for recent time bounds without pushing full PromQL evaluation downstream.

## 30. Summary

- **`remote_read` never forwards full PromQL.** It sends label matchers, time bounds, and optional hints, retrieving raw samples/chunks so the querying Prometheus computes everything locally.
- **`/api/v1/read` differs from `/api/v1/query(_range)`**: one is binary Protobuf Remote Read; the other is the HTTP Query API evaluating PromQL.
- **`SAMPLES`** and **`STREAMED_XOR_CHUNKS`** carry raw series data; streaming cuts wire/memory overhead without offloading computation.
- **`ReadHints`** help backends optimize storage lookups without serving as an expression-evaluation contract.
- Plotting a few hundred aggregated points can require fetching **millions of raw samples**, straining CPU, RAM, and network on the querying Prometheus node.
- **`read_recent`**, **`required_matchers`**, and **`filter_external_labels`** control coverage, cost, and empty-query behavior—never authentication.
- External labels interact on both server and client sides, so mismatches easily yield empty responses; HA replicas require explicit deduplication.
- Where backends expose capable PromQL Query APIs, shipping **full expressions directly to the backend** avoids raw sample floods and unlocks distributed execution and caching—verify rather than assuming.
- The two-Prometheus lab (one non-scraping client) demonstrates raw data retrieval vs. local PromQL evaluation firsthand.
- Monitor Remote Read client metrics, query engine performance, RAM/CPU, and network; always compare aligned timestamps/labels and classify 4xx/5xx/TLS/timeout failures systematically before tuning.

### Official References

- [Prometheus — Storage: Remote storage integrations](https://prometheus.io/docs/prometheus/latest/storage/): contrasts Remote Write and Remote Read, confirming Prometheus pulls raw series for label selectors/time windows and runs PromQL locally.
- [Prometheus — Remote Read API](https://prometheus.io/docs/prometheus/latest/querying/remote_read_api/): `/api/v1/read`, external labels, samples vs. streamed chunks, and unstable API notice.
- [Prometheus — Configuration: `remote_read`](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `url`, `read_recent`, `required_matchers`, `filter_external_labels`, `remote_timeout`, auth, and TLS.
- [Prometheus — Querying HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/query_range`, and JSON result formats.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, lookback, staleness, and time selectors.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `avg_over_time`, `histogram_quantile`.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregations, vector matching, and math operators.
- [Prometheus — Remote Read meets Streaming](https://prometheus.io/blog/2019/10/10/remote-read-meets-streaming/): why streamed chunks cut overhead, negotiation, and compatibility.
- [Prometheus — Remote protocol schema (`remote.proto`)](https://github.com/prometheus/prometheus/blob/main/prompb/remote.proto): `ReadRequest`, `Query`, `SAMPLES`, `STREAMED_XOR_CHUNKS`.
- [Prometheus — `ReadHints` schema (`types.proto`)](https://github.com/prometheus/prometheus/blob/main/prompb/types.proto): read optimization fields.
- [Prometheus — Storage remote client implementation](https://github.com/prometheus/prometheus/blob/main/storage/remote/client.go): Remote Read client self-metrics and streamed duration caveats.
- [Prometheus — Security](https://prometheus.io/docs/operating/security/): endpoint exposure and credentials.
